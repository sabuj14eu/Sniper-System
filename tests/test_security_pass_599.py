"""v5.99 — the security pass as one script: G-1 reads and rotates seeded
defaults, keys rotate without an outage (old keys revoked only after the
new one is seen in use), the brain secret is fingerprinted never printed."""
from datetime import timedelta

from app.models.user import utcnow
from scripts import security_pass as sp


def test_g1_reads_then_rotates_only_defaults(client):
    from app.database import SessionLocal
    from app.models.user import User
    from app.security import hash_password, verify_password

    db = SessionLocal()
    try:
        rows = sp.g1(db)
        assert {r["phone"] for r in rows} == {"+10000000000", "+10000000001"}
        assert all(r["exists"] and r["default_valid"] and not r["rotated"] for r in rows)   # the seed is the default
        fixed = sp.g1(db, fix=True)
        assert all(r["rotated"] and r["new_password"] and len(r["new_password"]) >= 12 for r in fixed)
        u = db.query(User).filter_by(phone="+10000000000").first()
        assert not verify_password("admin1234", u.password_hash)
        assert verify_password(fixed[0]["new_password"], u.password_hash)
        assert all(not r["default_valid"] and not r["rotated"] for r in sp.g1(db, fix=True))   # idempotent
    finally:
        for phone, pw in sp.SEEDED:                      # restore the seed for the rest of the suite
            u = db.query(User).filter_by(phone=phone).first(); u.password_hash = hash_password(pw)
        db.commit(); db.close()


def test_keys_rotate_without_an_outage(client, user_client):
    from app.database import SessionLocal
    from app.models.platform import ApiKey

    r = user_client.post("/api-access/keys/new", data={"label": "old reporter", "permissions": "write"}, follow_redirects=False)
    old_key = r.text.split("data-new-key>")[1].split("<")[0]
    db = SessionLocal()
    try:
        issued = [x for x in sp.keys_issue(db) if x.get("issued")]
        assert issued and issued[0]["key"].startswith("bb_") and issued[0]["prefix"] == issued[0]["key"][:11]
        assert all(not x.get("issued") for x in sp.keys_issue(db))            # second run issues nothing
        # not used yet → nothing revoked, old key still works
        rv = sp.keys_revoke_old(db)
        assert all(x["revoked"] == [] for x in rv) and "not used" in rv[0]["why"]
        assert user_client.get("/api/v1/me", headers={"Authorization": f"Bearer {old_key}"}).status_code == 200
        # the reporter speaks on the new key → old write keys revoked
        assert user_client.get("/api/v1/me", headers={"Authorization": f"Bearer {issued[0]['key']}"}).status_code == 200
        rv = sp.keys_revoke_old(db)
        assert any(x["revoked"] for x in rv)
        assert user_client.get("/api/v1/me", headers={"Authorization": f"Bearer {old_key}"}).status_code == 401
        assert user_client.get("/api/v1/me", headers={"Authorization": f"Bearer {issued[0]['key']}"}).status_code == 200
        st = sp.status(db)
        assert len(st["brain_secret_fp"]) == 12 and "test-brain-secret" not in str(st)
        assert st["cookie_secure"] is False                                     # the suite's http://testserver setting
    finally:
        db.query(ApiKey).filter(ApiKey.label.in_(["old reporter", sp.ROTATION_LABEL])).delete(synchronize_session=False)
        db.commit(); db.close()


def test_fingerprint_never_reveals_the_value():
    assert sp.fingerprint("abc") == sp.fingerprint("abc") and len(sp.fingerprint("x")) == 12 and "abc" not in sp.fingerprint("abc")
