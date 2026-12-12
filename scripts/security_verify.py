"""🔐 Security and health verification — on the LIVE database, through the REAL routes, leaving nothing behind (v5.225).

WHY THIS EXISTS. On 2026-11-24, after the approval system (5.223) and the registration guard (5.224) went onto the
box, Shyam asked for a complete verification before calling the platform production-ready: pending users reach
nothing, approved users reach only their pages, a suspension takes effect at once, admin powers are enforced on
the server, API keys and old sessions cannot go around approval, the kept accounts are intact, nobody else remains;
and Telegram and Brevo deliver, with failures logged. The test suite proves these on a test database. This proves
them where they matter.

HOW IT LEAVES NOTHING BEHIND. Every account it needs (a pending one, a rejected one, a standard one, a full one,
an admin) is created inside ONE database transaction, used through the application's own routes — the same
middleware, the same dependencies, the same handlers — and that transaction is ROLLED BACK at the end. The last
section counts the rows of seven tables before and after on a separate connection and says so. No real account is
logged into, changed, or read beyond the facts printed.

    docker compose exec -T app python -m scripts.security_verify

With `--deliver` it also does the two things that cannot be proven without leaving the building: it sends ONE real
Telegram message through each bot an account has saved, and ONE real email to the first un-suspended super-admin's
own address through the mail route in service, and asks Brevo for its delivery statistics.

    docker compose exec -T app python -m scripts.security_verify --deliver

Every line is PASS, FAIL, WARN or NOT TESTED with its reason. NOT TESTED is never counted as PASS. A check that
only ever says "denied" proves nothing, so each denial has a CONTROL beside it: the same request from an approved
account, which must succeed. Exit code 1 if anything FAILED.
"""
from __future__ import annotations

import argparse
import os
import secrets
import sys
import time
from collections import Counter
from datetime import timedelta

os.environ.setdefault("BB_SWEEPER_ENABLED", "false")

RESULTS: Counter = Counter()
FAILS: list[str] = []


def say(verdict: str, text: str) -> None:
    RESULTS[verdict] += 1
    if verdict == "FAIL":
        FAILS.append(text)
    print(f"  {verdict:<10} {text}")


def check(ok: bool, text: str, detail: str = "") -> bool:
    say("PASS" if ok else "FAIL", text + (f" — {detail}" if detail and not ok else ""))
    return ok


def head(title: str) -> None:
    print(f"\n== {title}")


# --- the route surface --------------------------------------------------------


def _all_routes(routes):
    for r in routes:
        if hasattr(r, "dependant"):
            yield r
        elif hasattr(r, "original_router"):
            yield from _all_routes(r.original_router.routes)
        else:
            ec = getattr(r, "effective_candidates", None)
            if ec is not None:
                yield from _all_routes(list(ec() if callable(ec) else ec))


def surface(app) -> list[dict]:
    """Every route with the gate its dependencies declare: ADMIN, USER, KEY or NONE."""
    from app import deps

    names = {deps.current_user: "USER", deps.optional_user: "OPT", deps.admin_user: "ADMIN",
             deps.superadmin_user: "SUPER", deps.api_key_auth: "KEY", deps.api_user: "KEY",
             deps.api_user_write: "KEY"}

    def walk(dep, acc):
        for d in dep.dependencies:
            if d.call in names:
                acc.add(names[d.call])
            walk(d, acc)

    out, seen = [], set()
    for r in _all_routes(app.routes):
        acc: set = set()
        walk(r.dependant, acc)
        gate = ("SUPER" if "SUPER" in acc else "ADMIN" if "ADMIN" in acc else "KEY" if "KEY" in acc
                else "USER" if "USER" in acc else "NONE")
        for method in sorted(r.methods - {"HEAD", "OPTIONS"}):
            if (method, r.path) not in seen:
                seen.add((method, r.path))
                out.append({"method": method, "path": r.path, "gate": gate})
    return out


def _fill(path: str) -> str:
    """A concrete path for a route template: every {param} becomes 1."""
    import re

    return re.sub(r"\{[^}]+\}", "1", path)


# Routes with no login dependency, and why each is allowed to have none.
PUBLIC_PREFIXES = {
    "/healthz": "liveness", "/readyz": "readiness", "/metrics": "its own token or an admin session",
    "/login": "sign-in", "/logout": "sign-out", "/register": "registration (the guard judges every post)",
    "/verify": "the emailed code", "/forgot": "password recovery by emailed code",
    "/webhooks/": "the brain's shared secret, checked inside each handler",
    "/api/v1/": "an API key or the brain's secret, checked inside the handler (`api_or_brain`)",
    "/downloads/": "the two agent scripts and their checksums, published on purpose",
}
PUBLIC_EXACT = {"/", "/blog", "/blog/{slug}", "/changelog", "/contact", "/docs-site", "/downloads", "/faq",
                "/features", "/legal/{doc}", "/performance", "/pricing", "/status"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--keep", default="1,2,3,4,14", help="the account ids that must exist and be the only approved ones")
    ap.add_argument("--admins", default="1,4", help="the only ids allowed to hold an admin role")
    ap.add_argument("--full", default="14", help="the non-admin ids expected to have full page access")
    ap.add_argument("--deliver", action="store_true",
                    help="also send ONE real Telegram message per saved bot and ONE real email to the super-admin")
    args = ap.parse_args(argv)
    keep = sorted(int(x) for x in args.keep.split(",") if x.strip())
    admin_ids = sorted(int(x) for x in args.admins.split(",") if x.strip())
    full_ids = sorted(int(x) for x in args.full.split(",") if x.strip())

    from fastapi.testclient import TestClient
    from sqlalchemy import func, text
    from sqlalchemy.orm import Session

    import app as app_pkg
    from app.config import get_settings
    from app.database import engine, get_db
    from app.main import app
    from app.models.platform import ApiKey, Notification, RegistrationAttempt, SystemSetting, TelegramSettings, WebhookLog
    from app.models.user import AuditLog, OTPCode, User, UserSession, utcnow
    from app.security import create_session_token, decrypt_secret, generate_api_key, hash_password, verify_password
    from app.services import access, reg_guard, user_admin
    from app.services import notify as notify_mod

    s = get_settings()
    print(f"SECURITY AND HEALTH VERIFICATION — version {app_pkg.__version__} · environment {s.env} · "
          f"{'WITH real Telegram and email delivery' if args.deliver else 'no outside delivery (add --deliver)'}")

    counted = ("users", "user_sessions", "api_keys", "audit_logs", "registration_attempts", "notifications", "otp_codes")

    def row_counts() -> dict:
        with engine.connect() as c:
            return {t: c.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar() for t in counted}

    before = row_counts()

    # ONE transaction for everything temporary. The application's own routes are handed this session; when a
    # handler commits, it releases a savepoint inside the transaction and nothing reaches the database for good.
    probe_engine = engine
    if engine.dialect.name == "sqlite":
        # The development and test database. Its Python driver starts transactions late and would let the
        # savepoints below commit; the documented remedy is applied to a PRIVATE engine, never the app's own.
        from sqlalchemy import create_engine, event

        probe_engine = create_engine(str(engine.url), connect_args={"check_same_thread": False})

        @event.listens_for(probe_engine, "connect")
        def _manual_transactions(dbapi_connection, record):         # noqa: ANN001
            dbapi_connection.isolation_level = None

        @event.listens_for(probe_engine, "begin")
        def _begin(c):                                              # noqa: ANN001
            c.exec_driver_sql("BEGIN")

    conn = probe_engine.connect()
    outer = conn.begin()
    db = Session(bind=conn, join_transaction_mode="create_savepoint", expire_on_commit=False, autoflush=False)
    app.dependency_overrides[get_db] = lambda: db
    routes = surface(app)

    def client(cookie: str | None = None) -> TestClient:
        c = TestClient(app, client=("203.0.113.250", 50000))
        if cookie:
            c.cookies.set("bb_session", cookie)
        return c

    def temp(tag: str, status: str, access_level: str = "standard", role: str = "user", password: str = "") -> dict:
        u = User(email=f"verify-{tag}-{secrets.token_hex(4)}@signalmesh.invalid", email_verified=True,
                 password_hash=hash_password(password or secrets.token_urlsafe(16)), name=f"verification {tag}",
                 role=role, referral_code=secrets.token_hex(8), approval_status=status, access_level=access_level)
        db.add(u)
        db.flush()
        sid = secrets.token_hex(24)
        db.add(UserSession(session_id=sid, user_id=u.id, device="scripts.security_verify"))
        full, prefix, key_hash = generate_api_key()
        db.add(ApiKey(user_id=u.id, label="verification", prefix=prefix, key_hash=key_hash, permissions=["read", "write"]))
        db.commit()
        return {"user": u, "cookie": create_session_token(u.id, u.role, sid), "key": full, "sid": sid}

    def denied(resp) -> bool:
        return (resp.status_code in (401, 403)
                or (resp.status_code in (302, 303, 307) and "/login" in resp.headers.get("location", "")))

    def sweep(label: str, c: TestClient, wanted, expect: str, headers=None) -> None:
        """GET every route `wanted` selects and require `expect` (DENIED or 403) of each."""
        bad, n = [], 0
        for r in routes:
            if r["method"] != "GET" or not wanted(r):
                continue
            n += 1
            resp = c.get(_fill(r["path"]), follow_redirects=False, headers=headers or {})
            ok = denied(resp) if expect == "DENIED" else resp.status_code == 403
            if not ok:
                bad.append(f"{r['path']} → {resp.status_code}")
        check(not bad and n > 0, f"{label}: {n} routes asked, {n - len(bad)} refused", "; ".join(bad[:8]))

    try:
        maintenance = db.query(SystemSetting).filter_by(key="maintenance_mode").first()
        if maintenance and maintenance.value == "on":
            say("NOT TESTED", "maintenance mode is ON — the user area answers 503 to everyone; the gates below cannot be read")

        # ── the accounts this run uses, all inside the transaction ────────────────────────────────────────
        pw = secrets.token_urlsafe(12)
        P = temp("pending", "PENDING_APPROVAL")
        R = temp("rejected", "REJECTED")
        S_ = temp("standard", "APPROVED", password=pw)
        F = temp("full", "APPROVED", access_level="full")
        A = temp("admin", "APPROVED", role="admin")
        SA = temp("superadmin", "APPROVED", role="superadmin")

        login_gated = lambda r: r["gate"] in ("USER", "ADMIN", "SUPER")           # noqa: E731
        key_gated = lambda r: r["gate"] == "KEY" or (r["gate"] == "NONE" and r["path"].startswith("/api/v1/"))   # noqa: E731

        head("A1 · a PENDING account reaches nothing — with a genuine session cookie and a genuine API key")
        cp = client(P["cookie"])
        sweep("every page and admin route, pending session", cp, login_gated, "DENIED")
        sweep("every API route, pending account's key", client(), key_gated, "DENIED",
              headers={"Authorization": f"Bearer {P['key']}"})
        posts = [("/profile/save", {"name": "x"}), ("/api-access/keys/new", {"label": "x", "permissions": "write"}),
                 ("/telegram/events", {}), ("/notifications/read-all", {}), ("/risk/emergency-stop", {})]
        bad = [p for p, d in posts if not denied(cp.post(p, data=d, follow_redirects=False))]
        check(not bad, f"state-changing posts from a pending session: {len(posts)} sent, {len(posts) - len(bad)} refused", ", ".join(bad))
        r = client().post("/api/v1/heartbeat/candles", headers={"Authorization": f"Bearer {P['key']}"},
                          json={"symbol": "VERIFY", "tf": "15m", "candles": []})
        check(denied(r), "a pending account's WRITE key cannot post candles", f"HTTP {r.status_code}")
        sweep("every page and admin route, REJECTED session", client(R["cookie"]), login_gated, "DENIED")
        r = client().get("/api/v1/me", headers={"Authorization": f"Bearer {R['key']}"})
        check(denied(r), "a rejected account's API key is refused", f"HTTP {r.status_code}")
        # controls: the same requests from approved accounts must SUCCEED, or the denials above prove nothing
        r = client(S_["cookie"]).get("/profile", follow_redirects=False)
        check(r.status_code == 200, "CONTROL: an approved session opens its profile", f"HTTP {r.status_code}")
        r = client().get("/api/v1/me", headers={"Authorization": f"Bearer {F['key']}"})
        check(r.status_code == 200, "CONTROL: an approved account's API key is accepted", f"HTTP {r.status_code}")
        r = client().get("/api/v1/me")
        check(r.status_code == 401, "no key at all is 401", f"HTTP {r.status_code}")
        r = client().get("/api/v1/me", headers={"Authorization": "Bearer bb_" + secrets.token_urlsafe(32)})
        check(r.status_code == 401, "an invented key is 401", f"HTTP {r.status_code}")
        sweep("every page and admin route, no session at all", client(), login_gated, "DENIED")

        head("A2 · an APPROVED standard account reaches its page list and nothing else")
        cs = client(S_["cookie"])
        closed = lambda r: r["gate"] in ("ADMIN", "SUPER") or (r["gate"] == "USER" and not access.standard_allows("GET", _fill(r["path"])))   # noqa: E731
        sweep("every route outside the standard list, standard session", cs, closed, "403")
        light = ["/profile", "/security", "/telegram", "/support", "/chart/levels.json?symbol=GOLD"]
        bad = [f"{p} → {cs.get(p, follow_redirects=False).status_code}" for p in light
               if cs.get(p, follow_redirects=False).status_code != 200]
        check(not bad, f"pages on the list open: {', '.join(light)}", "; ".join(bad))
        heavy = [p for p in ("/desk", "/v7", "/live", "/feed", "/signals", "/chart") if access.standard_allows("GET", p)]
        say("NOT TESTED", f"rendering of {', '.join(heavy)} — on the list and allowed by the gate; not drawn here "
                          "(they are heavy pages; `scripts.page_timing` renders every page)")
        posts = [("/api-access/keys/new", {"label": "x", "permissions": "write"}), ("/mt5/add", {}),
                 ("/risk/emergency-stop", {}), ("/symbols/add", {}), ("/bot/save", {})]
        bad = [p for p, d in posts if cs.post(p, data=d, follow_redirects=False).status_code != 403]
        check(not bad, f"buttons behind closed pages: {len(posts)} posted, {len(posts) - len(bad)} refused with 403", ", ".join(bad))
        check(db.query(ApiKey).filter_by(user_id=S_["user"].id).count() == 1, "no API key was minted by the refused post")
        menu = cs.get("/profile").text
        drawn = [h for h in ('href="/factory"', 'href="/mt5"', 'href="/api-access"', 'href="/journal"', 'href="/admin"') if h in menu]
        check(not drawn and 'href="/desk"' in menu and 'href="/terminal/"' in menu,
              "the menu draws the standard list only (Terminal and Trade Desk present; Factory, MT5, API, Journal, Admin absent)",
              "drawn: " + ", ".join(drawn))
        cf = client(F["cookie"])
        sweep("every admin route, FULL-access non-admin session", cf, lambda r: r["gate"] in ("ADMIN", "SUPER"), "403")
        check(all(access.may_open(F["user"], "GET", _fill(r["path"])) for r in routes if r["gate"] == "USER"),
              "a full-access account is allowed every user page by the gate")

        head("A3 · a SUSPENSION takes effect on the next request")
        check(cs.get("/profile", follow_redirects=False).status_code == 200, "before: the standard session opens its profile")
        msg = user_admin.decide(db, S_["user"], SA["user"], "suspend")
        r = cs.get("/profile", follow_redirects=False)
        check(denied(r), "after the admin's Suspend: the SAME cookie is refused", f"HTTP {r.status_code}")
        r = client().get("/api/v1/me", headers={"Authorization": f"Bearer {S_['key']}"})
        check(denied(r), "after Suspend: the account's API key is refused", f"HTTP {r.status_code}")
        check(db.query(UserSession).filter_by(user_id=S_["user"].id, revoked=False).count() == 0,
              f"its sessions were ended ({msg})")
        r = client().post("/login", data={"phone": S_["user"].email, "password": pw}, follow_redirects=False)
        check(r.status_code == 200 and "bb_session" not in r.headers.get("set-cookie", ""),
              "a suspended account with the correct password gets no session", f"HTTP {r.status_code}")
        check(db.query(AuditLog).filter_by(user_id=S_["user"].id, action="user_suspend").count() == 1,
              "the suspension is in the audit log with its admin")
        user_admin.decide(db, S_["user"], SA["user"], "reactivate")
        check(denied(cs.get("/profile", follow_redirects=False)), "after Reactivate: the old cookie stays dead (a new login is needed)")
        r = client().post("/login", data={"phone": S_["user"].email, "password": pw}, follow_redirects=False)
        cookie_line = r.headers.get("set-cookie", "")
        check(r.status_code == 302 and "bb_session=" in cookie_line, "after Reactivate: the account logs in again", f"HTTP {r.status_code}")
        flags = cookie_line.lower()
        check("httponly" in flags and "samesite=lax" in flags and ("secure" in flags) == bool(s.cookie_secure),
              f"the session cookie is HttpOnly, SameSite=Lax{' and Secure' if s.cookie_secure else ' (Secure is OFF in settings)'}",
              cookie_line.split(";", 1)[-1][:120])

        head("A4 · admin powers are enforced on the server")
        unguarded = [f"{r['method']} {r['path']}" for r in routes if r["path"].startswith("/admin") and r["gate"] not in ("ADMIN", "SUPER")]
        check(not unguarded, f"every /admin route declares the admin gate ({sum(1 for r in routes if r['path'].startswith('/admin'))} routes)",
              ", ".join(unguarded[:6]))
        S2 = temp("standard2", "APPROVED")
        for who, c in (("standard", client(S2["cookie"])), ("full-access", cf)):
            bad = []
            for action in ("approve", "reject", "suspend", "delete", "access_level"):
                resp = c.post(f"/admin/users/{P['user'].id}/action", data={"action": action, "value": "full"}, follow_redirects=False)
                if resp.status_code != 403:
                    bad.append(f"{action} → {resp.status_code}")
            check(not bad, f"a {who} account cannot approve, reject, suspend, delete or change access", ", ".join(bad))
        db.refresh(P["user"])
        check(P["user"].approval_status == "PENDING_APPROVAL" and P["user"].access_level == "standard" and P["user"].role == "user",
              "the pending account is unchanged after those ten attempts")
        r = client(A["cookie"]).get("/admin/system", follow_redirects=False)
        check(r.status_code == 403, "a plain admin is refused the super-admin page", f"HTTP {r.status_code}")
        r = client(A["cookie"]).post("/admin/registrations/switch", data={"state": "bogus"}, follow_redirects=False)
        check(r.status_code == 400, "CONTROL: a plain admin IS let through the admin gate (the route then rejects a bad value)", f"HTTP {r.status_code}")
        try:
            user_admin.decide(db, SA["user"], A["user"], "suspend")
            check(False, "a plain admin cannot suspend a super-admin")
        except user_admin.Refused:
            check(True, "a plain admin cannot suspend a super-admin")
        try:
            user_admin.delete_user(db, A["user"], actor="verification")
            check(False, "an admin account cannot be deleted")
        except user_admin.Refused:
            db.rollback()
            check(True, "an admin account cannot be deleted")
        c = client()
        r = c.post("/register", data={"email": f"esc-{secrets.token_hex(4)}@signalmesh.invalid", "password": "password-123",
                                      "role": "superadmin", "approval_status": "APPROVED", "access_level": "full",
                                      "accept_terms": "1", "accept_risk": "1"}, follow_redirects=False)
        check(r.status_code == 200 and db.query(User).filter(User.email.like("esc-%@signalmesh.invalid")).count() == 0,
              "a registration post asking for role=superadmin creates no account", f"HTTP {r.status_code}")
        client(S2["cookie"]).post("/profile/save", data={"name": "verification standard2", "email": S2["user"].email,
                                                          "role": "superadmin", "approval_status": "REJECTED", "access_level": "full"})
        db.refresh(S2["user"])
        check(S2["user"].role == "user" and S2["user"].access_level == "standard" and S2["user"].approval_status == "APPROVED",
              "a profile post carrying role, approval_status and access_level changes none of them")
        stray = [f"{r['method']} {r['path']}" for r in routes if r["gate"] == "NONE"
                 and r["path"] not in PUBLIC_EXACT and not any(r["path"].startswith(p) for p in PUBLIC_PREFIXES)]
        check(not stray, f"every route without a login gate is on the public list ({sum(1 for r in routes if r['gate'] == 'NONE')} such routes)",
              ", ".join(stray[:8]))
        r = client().post("/webhooks/brain/signal", json={"signal_id": "VERIFY"})
        check(r.status_code == 401, "the brain webhook refuses a post without its secret", f"HTTP {r.status_code}")
        r = client().get("/metrics")
        # No "or not production" escape here. The first production run (2026-11-24) passed this line, the
        # API-documentation line and the HTTPS-only header line BECAUSE the box was in development — three
        # checks that could not say no. The question is what an anonymous reader gets, whatever the mode.
        check(r.status_code in (401, 403) or (r.status_code in (302, 307) and "/login" in r.headers.get("location", "")),
              "/metrics is not open to an anonymous reader",
              f"HTTP {r.status_code} — it serves user, account and ticket counts to anyone; closed by BB_ENV=production or a BB_METRICS_TOKEN")

        head("A6 · the kept accounts are intact  ·  A7 · nobody else is approved")
        users = db.query(User).filter(~User.email.like("verify-%@signalmesh.invalid") | User.email.is_(None)).order_by(User.id).all()
        users = [u for u in users if not (u.name or "").startswith("verification ")]
        by_id = {u.id: u for u in users}
        for i in keep:
            u = by_id.get(i)
            if u is None:
                check(False, f"account #{i} exists")
                continue
            want_role = "superadmin" if i in admin_ids else "user"
            want_pages = "all (admin)" if u.is_admin else ("full" if i in full_ids else "standard")
            pages = "all (admin)" if u.is_admin else u.access_level
            check(u.role == want_role and pages == want_pages,
                  f"#{i} {u.email or u.phone} · {u.role} · {u.account_status} · pages {pages} · verified "
                  f"{'yes' if u.is_verified else 'NO'} · last login {str(u.last_login_at)[:10]}",
                  f"expected role {want_role}, pages {want_pages}")
        approved_extra = [u.id for u in users if u.approval_status == "APPROVED" and u.id not in keep]
        check(not approved_extra, f"no account outside {keep} is approved", f"approved: {approved_extra}")
        admins_extra = [u.id for u in users if u.is_admin and u.id not in admin_ids]
        check(not admins_extra, f"no account outside {admin_ids} holds an admin role", f"admins: {admins_extra}")
        usable = [u.id for u in users if u.has_access]
        say("INFO", f"{len(users)} account(s) in total · able to log in now: {usable} · "
                    f"suspended: {[u.id for u in users if u.account_status == 'SUSPENDED']}")
        waiting = [u for u in users if u.approval_status == "PENDING_APPROVAL"]
        say("INFO", f"pending registrations: {len(waiting)} ({sum(1 for u in waiting if u.is_verified)} with a verified "
                    f"address, {sum(1 for u in waiting if not u.is_verified)} not verified) — none of them has access")
        real_ids = [u.id for u in users]
        bad_keys = [(k.user_id, k.prefix) for k in db.query(ApiKey).filter(ApiKey.active.is_(True), ApiKey.user_id.in_(real_ids)).all()
                    if not by_id[k.user_id].has_access]
        check(not bad_keys, "every active API key belongs to an account that has access", str(bad_keys))
        keys = Counter(k.user_id for k in db.query(ApiKey).filter(ApiKey.active.is_(True), ApiKey.user_id.in_(real_ids)).all())
        say("INFO", f"active API keys by account: {dict(keys)}")
        inert = db.query(UserSession).filter(UserSession.revoked.is_(False), UserSession.user_id.in_(
            [u.id for u in users if not u.has_access] or [0])).count()
        say("INFO", f"un-revoked session rows of accounts without access: {inert} (refused on use, as A1 shows)")

        head("A8 · configuration")
        check(s.is_production, "environment is production", f"BB_ENV={s.env}")
        check(bool(s.cookie_secure), "the session cookie is Secure (HTTPS only)")
        # The box ran with the example address for four months (read on 2026-11-24: base_url 'https://app.yourdomain.com').
        # Every link the platform WRITES is built from it — the login link in the "your account is approved" e-mail,
        # the review link in the registration notice — and the form-origin check ACCEPTS a post that names it.
        from urllib.parse import urlparse as _up

        _host = _up(s.base_url).netloc.split(":")[0].lower()
        check(s.base_url.startswith("https://") and bool(_host) and "yourdomain" not in _host and "example" not in _host
              and _host not in ("localhost", "127.0.0.1"),
              "the platform's own address (BB_BASE_URL) is a real HTTPS address",
              f"{s.base_url} — the approval e-mail's login link and the registration notice's review link point there, "
              f"and a form post naming that host as its origin is accepted")
        check(s.secret_key != "dev-only-secret-change-me" and len(s.secret_key) >= 32, "the platform secret key is set and long", f"{len(s.secret_key)} characters")
        check(s.brain_webhook_secret != "dev-brain-secret", "the brain webhook secret is not the development default")
        seeded = [(i, pwd) for i, phone, pwd in ((1, "+10000000000", "admin1234"), (2, "+10000000001", "demo1234"))
                  if (u := db.query(User).filter_by(phone=phone).first()) and verify_password(pwd, u.password_hash)]
        check(not seeded, "the two seeded default passwords do not work", f"STILL VALID for id(s) {[i for i, _ in seeded]} — change them now")
        r = client().get("/login")
        h = {k.lower(): v for k, v in r.headers.items()}
        check(h.get("x-frame-options") == "DENY" and h.get("x-content-type-options") == "nosniff",
              "security headers on every page: no framing, no content sniffing", str({k: h.get(k) for k in ("x-frame-options", "x-content-type-options")}))
        check("strict-transport-security" in h, "the application sends the HTTPS-only header (Strict-Transport-Security)",
              "absent — the application sends it only when BB_ENV=production; whether the front web server adds one of its own cannot be read from in here")
        served = {p: c for p in ("/api/docs", "/redoc", "/openapi.json", "/docs") if (c := client().get(p).status_code) != 404}
        check(not served, "no map of the platform's routes is served to an anonymous reader (/api/docs, /redoc, /openapi.json)",
              f"SERVED: {served} — every route, the admin's included; all three are off when BB_ENV=production (5.225)")
        r = client().post("/login", data={"phone": "x", "password": "y"}, headers={"Origin": "https://evil.example"})
        check(r.status_code == 403, "a form post from another site is rejected (CSRF origin check)", f"HTTP {r.status_code}")

        head("B · registration guard, notices, Telegram, email, and whether failures are logged")
        say("INFO", f"registration is {'OPEN' if reg_guard.is_open(db) else 'CLOSED (the emergency switch is off)'}")
        n_users = db.query(User).count()
        n_att = db.query(RegistrationAttempt).count()
        n_otp = db.query(OTPCode).count()
        bot_mail = f"bot-{secrets.token_hex(4)}@gmail.com"
        r = client().post("/register", data={"email": bot_mail, "password": "password-123", "name": "qzxv", "country": "wplk",
                                             "accept_terms": "1", "accept_risk": "1"}, follow_redirects=False)
        last = db.query(RegistrationAttempt).order_by(RegistrationAttempt.id.desc()).first()
        ok = (r.status_code == 200 and db.query(User).count() == n_users and db.query(OTPCode).count() == n_otp
              and db.query(RegistrationAttempt).count() == n_att + 1 and last is not None and last.outcome == "rejected")
        check(ok, "a bare form post (what the sixty bots sent) creates no account, sends no code, and IS logged"
                  + (f" as '{last.reason}'" if last is not None else ""), f"HTTP {r.status_code}")
        r = client().post("/verify/resend", data={"dest": f"stranger-{secrets.token_hex(4)}@gmail.com"}, follow_redirects=False)
        check(db.query(OTPCode).count() == n_otp, "the resend route sends no code to an address that is not a waiting account")
        n_fail = db.query(AuditLog).filter_by(action="login_failed").count()
        client().post("/login", data={"phone": F["user"].email, "password": "wrong-" + secrets.token_hex(4)})
        check(db.query(AuditLog).filter_by(action="login_failed").count() == n_fail + 1, "a failed login is written to the audit log")
        n_denied = db.query(AuditLog).filter_by(action="login_denied").count()
        p2 = temp("pending2", "PENDING_APPROVAL", password=pw)
        r = client().post("/login", data={"phone": p2["user"].email, "password": pw}, follow_redirects=False)
        check(r.status_code == 200 and "Waiting for approval" in r.text and "bb_session" not in r.headers.get("set-cookie", "")
              and db.query(AuditLog).filter_by(action="login_denied").count() == n_denied + 1,
              "a pending account with the correct password gets the waiting page, no session, and an audit row", f"HTTP {r.status_code}")

        # the registration notice: who would be told, and (with --deliver) telling them for real
        admins_real = [u for u in users if u.is_admin and u.has_access]
        with_bot = []
        for u in admins_real:
            tg = db.query(TelegramSettings).filter_by(user_id=u.id).first()
            if tg and tg.verified and tg.bot_token_enc and tg.chat_id:
                with_bot.append(u.id)
        captured = []
        real_send = notify_mod.send_telegram
        if not args.deliver:
            notify_mod.send_telegram = lambda token, chat, body: captured.append(chat) or True
        try:
            n_notes = db.query(Notification).filter(Notification.type == "registration", Notification.user_id.in_([u.id for u in admins_real] or [0])).count()
            told = user_admin.announce_registration(db, P["user"])
            got = db.query(Notification).filter(Notification.type == "registration", Notification.user_id.in_([u.id for u in admins_real] or [0])).count() - n_notes
        finally:
            notify_mod.send_telegram = real_send
        check(got == len(admins_real) and len(admins_real) >= 1,
              f"a registration notice is written for every admin with access: {[u.id for u in admins_real]} (in-app)", f"{got} written, {told} told")
        if with_bot:
            say("PASS" if args.deliver else "INFO",
                f"…and goes to Telegram for admin(s) {with_bot}" + (" — a real notice was just sent; look in Telegram" if args.deliver else " (not sent in this run; --deliver sends it)"))
        else:
            say("WARN", "no admin has a CONNECTED Telegram bot — registration notices reach the admin pages only. "
                        "Log in as the admin, /telegram, save the bot token and chat ID, press Send test message")

        stored = db.query(TelegramSettings).filter(TelegramSettings.bot_token_enc != "", TelegramSettings.user_id.in_(real_ids)).all()
        say("INFO", "Telegram bots saved: " + (", ".join(f"#{t.user_id} chat {t.chat_id or 'none'} {'connected' if t.verified else 'not connected'}" for t in stored) or "none"))
        if not args.deliver:
            say("NOT TESTED", "a real Telegram message and a real email — run again with --deliver")
        else:
            for t in stored:
                try:
                    token = decrypt_secret(t.bot_token_enc)
                except ValueError:
                    check(False, f"Telegram #{t.user_id}: the stored token can be read", "the platform key changed; paste the token again")
                    continue
                res = notify_mod.telegram_test(token, t.chat_id, "SignalMesh verification: a real test message from the server.")
                steps = " · ".join(f"{st['step']} {'ok' if st['ok'] else 'FAILED'}: {st['said']} ({st['seconds']} s)" for st in res["steps"])
                check(res["ok"], f"Telegram #{t.user_id} {res['bot']}: a REAL message delivered to chat {t.chat_id} — {steps}", res["hint"])
            if not stored:
                say("NOT TESTED", "Telegram delivery — no bot token is saved on any account")

        from app.services import mailer

        route = mailer.active_route()
        say("INFO", f"mail route in service: {route['provider']} · {route['source']} · key {'present' if route['has_key'] else 'ABSENT'} · from {route['from']}")
        check(route["provider"] in ("brevo", "smtp") and route["has_key"], "a mail provider with a key is in service")
        last_mail = mailer.last_send()
        say("INFO", "last email on record: " + (f"{'ACCEPTED' if last_mail.get('ok') else 'NOT SENT'} {last_mail.get('at')} via {last_mail.get('via')} · "
                                                f"{last_mail.get('subject')} · {last_mail.get('detail')}" if last_mail else "none recorded yet"))
        if args.deliver:
            import httpx

            key = mailer.active_brevo_key()
            if key:
                try:
                    r = httpx.get("https://api.brevo.com/v3/account", headers={"api-key": key}, timeout=12)
                    check(r.status_code == 200, "Brevo accepts the key in service", f"HTTP {r.status_code} {r.text[:120]}")
                except Exception as exc:        # noqa: BLE001
                    check(False, "Brevo was reached", type(exc).__name__)
            boss = next((u for u in admins_real if u.role == "superadmin" and u.email), None)
            if boss is None:
                say("NOT TESTED", "a real email — no un-suspended super-admin has an email address")
            else:
                sent = mailer.send_email(boss.email, "SignalMesh verification email",
                                         "This is the real test email from scripts.security_verify.\n"
                                         "If you are reading it, verification codes and approval mails are delivered.\n")
                rec = mailer.last_send()
                check(sent, f"a REAL email to the super-admin's own address was accepted by the provider — {rec.get('detail')}; "
                            "check that inbox (and spam) to confirm arrival", rec.get("detail", ""))
                if key:
                    try:
                        r = httpx.get("https://api.brevo.com/v3/smtp/statistics/aggregatedReport", params={"days": 7},
                                      headers={"api-key": key}, timeout=15)
                        if r.status_code == 200:
                            j = r.json()
                            say("INFO", "Brevo, last 7 days: " + " · ".join(f"{k} {j.get(k)}" for k in
                                ("requests", "delivered", "hardBounces", "softBounces", "blocked", "invalid", "spamReports") if k in j))
                            if (j.get("hardBounces") or 0) + (j.get("blocked") or 0) + (j.get("invalid") or 0) > (j.get("delivered") or 0):
                                say("WARN", "more mails bounced or were blocked than delivered this week — the bots' fake addresses; "
                                            "the guard stops new ones, and Brevo's own dashboard shows whether the sender is restricted")
                        else:
                            say("NOT TESTED", f"Brevo delivery statistics — HTTP {r.status_code} {r.text[:100]}")
                    except Exception as exc:    # noqa: BLE001
                        say("NOT TESTED", f"Brevo delivery statistics — {type(exc).__name__}")

        head("B4 · what the logs hold (read from the tables, as they stand)")
        week = utcnow() - timedelta(days=7)
        by_reason = dict(db.query(RegistrationAttempt.reason, func.count(RegistrationAttempt.id))
                         .filter(RegistrationAttempt.outcome == "rejected").group_by(RegistrationAttempt.reason).all())
        say("INFO", f"registration posts on record before this run: {before['registration_attempts']} · refused so far, by reason "
                    f"(this run's own probes included; they are rolled back): {by_reason or 'none'}")
        for action in ("login_failed", "login_denied", "login_blocked", "telegram_test", "user_approve", "user_reject",
                       "user_suspend", "user_delete", "registration_switch"):
            n = db.query(AuditLog).filter(AuditLog.action == action, AuditLog.created_at >= week).count()
            say("INFO", f"audit rows in 7 days · {action}: {n}")
        say("INFO", "the audit counts above include this run's own probes, which are rolled back with everything else")
        errs = db.query(WebhookLog).filter(WebhookLog.status_code >= 400, WebhookLog.created_at >= utcnow() - timedelta(days=1)).count()
        say("INFO", f"ingest requests answered with an error in 24 h (webhook log): {errs}")
    except Exception as exc:                    # noqa: BLE001 — a tool that dies half-way must still say so and still roll back
        import traceback

        say("FAIL", f"the verification STOPPED on an error of its own, so everything after this line is NOT TESTED: "
                    f"{type(exc).__name__}: {str(exc)[:200]}")
        traceback.print_exc(limit=4)
    finally:
        app.dependency_overrides.pop(get_db, None)
        try:
            db.close()
        finally:
            outer.rollback()
            conn.close()
            if probe_engine is not engine:
                probe_engine.dispose()

    head("NOTHING LEFT BEHIND")
    time.sleep(0.2)
    after = row_counts()
    delta = {t: after[t] - before[t] for t in counted if after[t] != before[t]}
    check(not delta, "row counts of " + ", ".join(counted) + " are the same after the run as before it"
          + (" (other sessions may add rows while this runs — a busy minute can show a small difference)" if delta else ""),
          f"changed: {delta}")
    with engine.connect() as c:
        left = c.execute(text("SELECT COUNT(*) FROM users WHERE email LIKE 'verify-%@signalmesh.invalid'")).scalar()
    check(left == 0, "no verification account exists in the database")

    print(f"\nRESULT — PASS {RESULTS['PASS']} · FAIL {RESULTS['FAIL']} · WARN {RESULTS['WARN']} · NOT TESTED {RESULTS['NOT TESTED']}")
    for f in FAILS:
        print(f"  FAILED: {f}")
    print("VERDICT: " + ("every check that ran PASSED" + (f"; {RESULTS['WARN']} warning(s) and {RESULTS['NOT TESTED']} not tested are listed above" if RESULTS["WARN"] or RESULTS["NOT TESTED"] else "")
                         if not RESULTS["FAIL"] else f"{RESULTS['FAIL']} CHECK(S) FAILED — read the FAILED lines"))
    return 1 if RESULTS["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
