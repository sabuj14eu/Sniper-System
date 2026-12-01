"""Audit API-02 (v5.239) — a one-time secret never travels in a URL.

A new API key, a TOTP seed and an admin-issued temporary password used to
ride a 302 as `?new_key=`, `?totp_setup=` and `?msg=Temporary password: …`.
uvicorn's access log records path + query, so each one was written to
`docker compose logs app`. They are now the BODY of the POST that minted
them: shown once, in no Location header, in no later page, in no audit row.

No real secret is in this file — every value is minted by the route under
test in the throwaway test database.
"""
import re
import secrets
from pathlib import Path

from app.database import SessionLocal
from app.models.user import AuditLog, User
from app.security import hash_api_key, verify_password, verify_totp

ROUTERS = Path(__file__).resolve().parents[1] / "app" / "routers"


def _no_url(r):
    """The response is a page, not a redirect, and its own URL is bare."""
    assert r.status_code == 200, r.status_code
    assert "location" not in r.headers
    assert not r.url.query, r.url
    assert r.headers.get("cache-control") == "no-store"


def _audit_details() -> str:
    db = SessionLocal()
    try:
        return "\n".join(f"{a.action} {a.detail}" for a in db.query(AuditLog).order_by(AuditLog.id.desc()).limit(200))
    finally:
        db.close()


def test_new_api_key_is_in_the_body_once_and_in_no_url(user_client):
    r = user_client.post("/api-access/keys/new", data={"label": "api02", "permissions": "read"},
                         follow_redirects=False)
    _no_url(r)
    assert r.text.count("data-new-key>") == 1
    key = r.text.split("data-new-key>")[1].split("<")[0]
    assert re.fullmatch(r"bb_[A-Za-z0-9_-]{20,}", key)
    assert r.text.count(key) == 1                      # shown exactly once on the page
    # it is the real key
    assert user_client.get("/api/v1/me", headers={"Authorization": f"Bearer {key}"}).status_code == 200
    # a second view does not have it — and the old query transport is dead
    again = user_client.get("/api-access")
    assert again.status_code == 200 and key not in again.text and "data-new-key" not in again.text
    planted = user_client.get("/api-access?new_key=bb_PLANTED-NOT-A-KEY")
    assert "PLANTED" not in planted.text and "data-new-key" not in planted.text
    # only the hash is stored; no audit row carries the key
    assert key not in _audit_details()
    from app.models.platform import ApiKey

    db = SessionLocal()
    try:
        row = db.query(ApiKey).filter_by(key_hash=hash_api_key(key)).one()
        assert row.label == "api02" and key not in (row.prefix + row.label)
    finally:
        db.close()


def _pending_secret(text: str) -> str:
    m = re.search(r'name="secret" value="([A-Z2-7]+)"', text)
    assert m, "no pending TOTP secret on the page"
    return m.group(1)


def test_totp_seed_is_in_the_body_and_in_no_url(user_client):
    r = user_client.post("/security/2fa/start", follow_redirects=False)
    _no_url(r)
    seed = _pending_secret(r.text)
    assert f"secret={seed}" in r.text                  # the otpauth line is still shown, in the body

    # a plain view of the page has no seed, and the old query transport is dead
    again = user_client.get("/security")
    assert seed not in again.text and 'name="secret"' not in again.text
    planted = user_client.get("/security?totp_setup=PLANTEDSEEDAAAA")
    assert "PLANTEDSEEDAAAA" not in planted.text and 'name="secret"' not in planted.text

    # a wrong code re-renders the SAME seed in the body — still no redirect
    wrong = next(c for c in ("000000", "111111", "222222", "333333") if not verify_totp(seed, c))
    r2 = user_client.post("/security/2fa/confirm", data={"secret": seed, "code": wrong}, follow_redirects=False)
    _no_url(r2)
    assert _pending_secret(r2.text) == seed and "Wrong code, try again" in r2.text
    assert seed not in _audit_details()
    db = SessionLocal()
    try:
        assert not db.query(User).filter_by(phone="+10000000001").one().totp_enabled   # nothing was enabled
    finally:
        db.close()


def test_admin_temporary_password_is_in_the_body_once_and_in_no_url(admin_client):
    db = SessionLocal()
    try:
        target = User(email=f"api02-{secrets.token_hex(4)}@example.test", password_hash="x",
                      referral_code=secrets.token_hex(6))
        db.add(target)
        db.commit()
        uid = target.id
    finally:
        db.close()

    r = admin_client.post(f"/admin/users/{uid}/action", data={"action": "reset_password"}, follow_redirects=False)
    _no_url(r)
    assert r.text.count("data-temp-password>") == 1
    temp = r.text.split("data-temp-password>")[1].split("<")[0]
    assert len(temp) >= 8 and r.text.count(temp) == 1
    db = SessionLocal()
    try:
        assert verify_password(temp, db.get(User, uid).password_hash)      # it is the real one
        rows = db.query(AuditLog).filter_by(user_id=uid, action="admin_user_action").all()
        assert [a.detail for a in rows] == ["reset_password"]              # audited, without the value
    finally:
        db.close()
    again = admin_client.get(f"/admin/users/{uid}")
    assert again.status_code == 200 and temp not in again.text and "data-temp-password" not in again.text
    assert temp not in _audit_details()

    # an action with nothing secret to show still answers with its ordinary redirect
    r2 = admin_client.post(f"/admin/users/{uid}/action", data={"action": "reset_2fa"}, follow_redirects=False)
    assert r2.status_code == 302 and r2.headers["location"] == f"/admin/users/{uid}?msg=Done"


def test_no_router_builds_a_redirect_around_a_secret():
    """The audit's own test, on the source: no redirect is built from a key,
    a TOTP seed or a temporary password, and no page reads one from the query."""
    for path in sorted(ROUTERS.glob("*.py")):
        src = path.read_text()
        for line in src.splitlines():
            if "RedirectResponse(" in line:
                assert not re.search(r"new_key|totp_setup|\{full\}|\{secret\}|\{temp\}|Temporary password|generate_", line), \
                    f"{path.name}: {line.strip()}"
        assert not re.search(r"query_params\.get\(\s*[\"'](new_key|totp_setup)", src), path.name
