"""v5.223 — REGISTRATION IS A REQUEST AN ADMIN DECIDES; A USER OPENS A SHORT LIST OF PAGES.

Why this file exists. On 2026-11-23 Shyam found about sixty accounts he did not recognise. `/register` had been
writing an account for anyone who posted the form; the emailed code was the only step before a session, every
account could open every user page (and mint a write-scope API key), and every account was a recipient of every
signal fan-out. His order, row by row, is the table these tests walk:

    new registration ........... PENDING_APPROVAL          pending login / dashboard URL .. denied
    registration notice ........ every admin, in-app + their own Telegram bot
    admin approves / rejects / suspends ................... granted / denied / revoked, each audited
    normal user on an admin route ........................ denied
    the accounts on the keep list ........................ never touched by the purge tool
    Telegram test ............... a real sendMessage, Telegram's own words on failure

Every gate is asserted on the SERVER: with a forged-but-valid session cookie, with an API key, and by direct
POSTs — never by what a menu shows.
"""
import json
import os
import secrets

import pytest
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.models.platform import ApiKey, Notification, TelegramSettings
from app.models.user import AuditLog, User, UserSession
from app.security import create_session_token, encrypt_secret, generate_api_key, hash_password

PW = "correct-horse-9"
GOOD_TOKEN = "8123456789:AAH" + "x" * 32          # the SHAPE of a BotFather token; not a real one


def _mk(email: str, status: str = "PENDING_APPROVAL", access: str = "standard", role: str = "user", **kw) -> int:
    db = SessionLocal()
    try:
        u = db.query(User).filter_by(email=email).first()
        if u is None:
            u = User(email=email, email_verified=True, password_hash=hash_password(PW), name=kw.pop("name", "T"),
                     role=role, referral_code=secrets.token_hex(6), approval_status=status, access_level=access, **kw)
            db.add(u)
        else:
            u.approval_status, u.access_level, u.is_suspended = status, access, False
        db.commit()
        return u.id
    finally:
        db.close()


def _login(email: str) -> tuple[TestClient, object]:
    from app.main import app
    from app.services import ratelimit

    ratelimit.reset_all()
    c = TestClient(app)
    r = c.post("/login", data={"phone": email, "password": PW}, follow_redirects=False)
    return c, r


def _user(uid: int) -> User:
    db = SessionLocal()
    try:
        return db.get(User, uid)
    finally:
        db.close()


def _act(admin_client, uid: int, action: str, value: str = ""):
    return admin_client.post(f"/admin/users/{uid}/action", data={"action": action, "value": value},
                             follow_redirects=False)


def _admin_id() -> int:
    db = SessionLocal()
    try:
        return db.query(User).filter_by(phone="+10000000000").first().id
    finally:
        db.close()


# ── the model: nobody is approved by default ─────────────────────────────────────────────────────────────


def test_a_new_row_is_pending_and_an_unknown_word_is_not_access(client):
    db = SessionLocal()
    try:
        u = User(email="default@approval.test", password_hash="x", referral_code=secrets.token_hex(6))
        db.add(u)
        db.commit()
        assert u.approval_status == "PENDING_APPROVAL" and u.access_level == "standard"
        assert u.account_status == "PENDING_APPROVAL" and not u.has_access
        u.approval_status = "approved"            # not the word: lower case is not APPROVED
        assert not u.has_access and u.account_status == "PENDING_APPROVAL"
        u.approval_status, u.is_suspended = "APPROVED", True
        assert u.account_status == "SUSPENDED" and not u.has_access
        u.is_suspended, u.is_banned = False, True
        assert u.account_status == "APPROVED" and not u.has_access
        db.delete(u)
        db.commit()
    finally:
        db.close()


def test_the_seeded_accounts_are_approved_explicitly(admin_client, user_client):
    assert admin_client.get("/admin", follow_redirects=False).status_code == 200
    assert user_client.get("/dashboard", follow_redirects=False).status_code == 200


# ── registration: a request, a notice to every admin, no session ─────────────────────────────────────────


def test_registration_is_pending_notifies_admins_and_opens_nothing(client, monkeypatch):
    import app.services.notify as notify
    import app.services.otp as otp_module
    from app.main import app
    from app.services import ratelimit

    ratelimit.reset_all()
    monkeypatch.setattr(otp_module, "generate_otp", lambda: "515151")
    sent = []
    monkeypatch.setattr(notify, "send_telegram", lambda token, chat, text: sent.append((token, chat, text)) or True)
    admin_id = _admin_id()
    db = SessionLocal()
    tg = db.query(TelegramSettings).filter_by(user_id=admin_id).first()
    tg.bot_token_enc, tg.chat_id, tg.verified = encrypt_secret(GOOD_TOKEN), "6662202325", True
    db.commit()
    db.close()

    from tests.conftest import clear_registration_log, registration_fields

    clear_registration_log()
    db = SessionLocal()
    notes_before = db.query(Notification).filter_by(user_id=admin_id, type="registration").count()
    db.close()
    c = TestClient(app)
    # the form cannot ask for a role, a status or an access level: no public admin registration
    r = c.post("/register", data={"email": "stranger@approval-test.org", "phone": "+48500600700", "password": PW,
                                  "name": "Eve <b>& Co", "country": "Poland", "role": "superadmin",
                                  "approval_status": "APPROVED", "access_level": "full", "is_admin": "1",
                                  "accept_terms": "1", "accept_risk": "1", **registration_fields()},
               follow_redirects=False)
    assert r.status_code == 302 and "/verify" in r.headers["location"]

    db = SessionLocal()
    u = db.query(User).filter_by(email="stranger@approval-test.org").first()
    assert u.approval_status == "PENDING_APPROVAL" and u.approval_by_id is None and not u.has_access
    assert u.role == "user" and u.access_level == "standard" and not u.is_admin
    # v5.224 — until the emailed code comes back this is a form post from an unproven mailbox:
    # no admin notice, no Telegram message, and it is not in the "decide now" panel.
    assert db.query(Notification).filter_by(user_id=admin_id, type="registration").count() == notes_before
    assert sent == []
    db.close()

    # the emailed code proves the mailbox and nothing else: no cookie, no page — and NOW the admins are told
    r = c.post("/verify", data={"dest": "stranger@approval-test.org", "code": "515151"}, follow_redirects=False)
    assert r.status_code == 200 and "Waiting for approval" in r.text and "bb_session" not in r.cookies
    assert "bb_session" not in c.cookies

    db = SessionLocal()
    note = db.query(Notification).filter_by(user_id=admin_id, type="registration").order_by(Notification.id.desc()).first()
    assert note is not None, "the admin was not told"
    assert db.query(Notification).filter_by(user_id=admin_id, type="registration").count() == notes_before + 1
    for piece in ("Eve <b>& Co", "stranger@approval-test.org", "+48500600700", "Poland", "PENDING_APPROVAL",
                  f"/admin/users/{u.id}", "UTC"):
        assert piece in note.body, piece
    assert db.query(Notification).filter_by(user_id=u.id).count() == 0     # the registrant is not an admin
    db.close()

    # the admin's OWN bot carries it — no new bot — and a stranger's "<" cannot break Telegram's HTML
    assert len(sent) == 1 and sent[0][0] == GOOD_TOKEN and sent[0][1] == "6662202325"
    assert "Eve &lt;b&gt;&amp; Co" in sent[0][2] and "<b>&" not in sent[0][2] and "stranger@approval-test.org" in sent[0][2]

    for path in ("/dashboard", "/desk", "/chart/levels.json?symbol=GOLD", "/signals"):
        g = c.get(path, follow_redirects=False)
        assert g.status_code == 302 and "/login" in g.headers["location"], path

    # a correct password is still not a session, and the attempt is on record
    r = c.post("/login", data={"phone": "stranger@approval-test.org", "password": PW}, follow_redirects=False)
    assert r.status_code == 200 and "Waiting for approval" in r.text and "bb_session" not in c.cookies
    db = SessionLocal()
    assert db.query(AuditLog).filter_by(user_id=u.id, action="login_denied").count() == 1
    assert db.query(AuditLog).filter_by(user_id=u.id, action="register").count() == 1
    db.close()

    # the wrong password learns nothing about the account's status
    r = c.post("/login", data={"phone": "stranger@approval-test.org", "password": "wrong-one"})
    assert "Invalid email/phone or password" in r.text and "approval" not in r.text.lower()


def test_a_valid_cookie_and_an_api_key_are_refused_while_pending(client):
    """Backend, not menu: the session row and the JWT are both genuine."""
    from app.main import app

    uid = _mk("forged@approval.test")
    db = SessionLocal()
    sid = secrets.token_hex(24)
    db.add(UserSession(session_id=sid, user_id=uid))
    full, prefix, key_hash = generate_api_key()
    db.add(ApiKey(user_id=uid, label="k", prefix=prefix, key_hash=key_hash, permissions=["read", "write"]))
    db.commit()
    db.close()
    c = TestClient(app)
    c.cookies.set("bb_session", create_session_token(uid, "user", sid))
    for path in ("/dashboard", "/desk", "/v7", "/chart/levels.json?symbol=GOLD", "/telegram", "/admin"):
        g = c.get(path, follow_redirects=False)
        assert g.status_code == 302 and "/login" in g.headers["location"], path
    assert c.post("/risk/emergency-stop", follow_redirects=False).status_code == 302
    assert c.get("/api/v1/me", headers={"Authorization": f"Bearer {full}"}).status_code == 403
    assert c.post("/api/v1/heartbeat/candles", headers={"Authorization": f"Bearer {full}"},
                  json={"symbol": "GOLD", "tf": "15m", "candles": []}).status_code == 403


# ── the admin decides; every decision is audited with admin, user, action, time ──────────────────────────


def test_approve_grants_access_and_records_who_and_when(client, admin_client, monkeypatch):
    import app.services.mailer as mailer

    mails = []
    monkeypatch.setattr(mailer, "send_email", lambda to, subject, body: mails.append((to, subject, body)) or True)
    uid = _mk("approved@approval.test")
    c, r = _login("approved@approval.test")
    assert r.status_code == 200 and "Waiting for approval" in r.text

    r = _act(admin_client, uid, "approve")
    assert r.status_code == 302 and "APPROVED" in r.headers["location"]
    u = _user(uid)
    assert u.approval_status == "APPROVED" and u.approval_by_id == _admin_id() and u.approval_at is not None
    db = SessionLocal()
    row = db.query(AuditLog).filter_by(user_id=uid, action="user_approve").one()
    assert row.actor == f"admin:{_admin_id()}" and row.created_at is not None and "PENDING_APPROVAL -> APPROVED" in row.detail
    db.close()
    assert mails and mails[0][0] == "approved@approval.test" and "approved" in mails[0][1].lower() and "/login" in mails[0][2]

    c, r = _login("approved@approval.test")
    assert r.status_code == 302 and r.headers["location"] == "/desk"
    assert "approved@approval.test" in admin_client.get("/admin/users?status=APPROVED").text
    page = admin_client.get(f"/admin/users/{uid}").text
    assert "Approved" in page and f"(#{_admin_id()})" in page                     # who approved, on the user page
    assert "user_approve" in admin_client.get("/admin/users/history").text
    # approving twice is refused, not silently repeated
    assert "REFUSED" in _act(admin_client, uid, "approve").headers["location"]


def test_a_standard_user_opens_the_short_list_and_nothing_else(client, admin_client):
    _mk("standard@approval.test", status="APPROVED")
    c, r = _login("standard@approval.test")
    assert r.headers["location"] == "/desk"
    for path in ("/desk", "/desk/legend", "/v7", "/live", "/feed", "/signals", "/chart", "/profile", "/security",
                 "/telegram", "/support", "/chart/levels.json?symbol=GOLD"):
        assert c.get(path, follow_redirects=False).status_code == 200, path
    for path in ("/dashboard", "/journal", "/mt5", "/api-access", "/factory", "/modellab", "/soak", "/risk", "/bot",
                 "/wallet", "/audit", "/evidence", "/strategy", "/stocks", "/crypto-hunter", "/analytics"):
        g = c.get(path, follow_redirects=False)
        assert g.status_code == 403 and "not part of your access" in g.text, path
    # the buttons behind those pages are closed too — a POST needs no menu
    for path, data in (("/api-access/keys/new", {"label": "x", "permissions": "write"}), ("/soak/start", {}),
                       ("/desk/brief", {}), ("/desk/ai-budget-reset", {}), ("/factory/run", {}),
                       ("/modellab/train", {}), ("/risk/emergency-stop", {}), ("/mt5/add", {}),
                       ("/analyst-ledger/record", {})):
        assert c.post(path, data=data, follow_redirects=False).status_code == 403, path
    db = SessionLocal()
    uid = db.query(User).filter_by(email="standard@approval.test").first().id
    assert db.query(ApiKey).filter_by(user_id=uid).count() == 0
    db.close()
    # the admin area: denied by role, whatever the access level
    assert c.get("/admin", follow_redirects=False).status_code == 403
    assert c.get("/admin/users", follow_redirects=False).status_code == 403
    assert c.post(f"/admin/users/{uid}/action", data={"action": "approve"}, follow_redirects=False).status_code == 403
    assert c.post("/admin/email/check", follow_redirects=False).status_code == 403
    # a JSON route answers JSON
    j = c.get("/asset/GOLD/candles.json", follow_redirects=False)
    assert j.status_code == 403 and j.json()["detail"]

    # the menu is the same list: what is refused is not drawn, what is open is
    menu = c.get("/desk").text
    assert 'action="/desk/brief"' not in menu and 'action="/desk/ai-budget-reset"' not in menu   # no button to a 403
    for href in ('href="/terminal/"', 'href="/desk"', 'href="/v7"', 'href="/live"', 'href="/feed"', 'href="/telegram"'):
        assert href in menu, href
    for href in ('href="/factory"', 'href="/mt5"', 'href="/api-access"', 'href="/journal"', 'href="/soak"',
                 'href="/admin"', "STRATEGY LAB", "CRYPTO HUNTER", "EXECUTION"):
        assert href not in menu, href


def test_menu_and_gate_are_one_list(client):
    """Every menu entry is either open to a standard user on the server or absent for them — and the reverse."""
    import re
    from pathlib import Path

    from app.services.access import nav_allows, standard_allows

    class U:
        has_full_access = False

    src = Path("app/templates/dash/_base.html").read_text()
    hrefs = re.findall(r"\('[a-z0-9_]+','(/[^']*)','", src)
    assert len(hrefs) > 80
    for href in hrefs:
        if href == "/terminal/":
            assert nav_allows(U(), href)
            continue
        assert nav_allows(U(), href) == standard_allows("GET", href), href
    assert not standard_allows("POST", "/desk") and not standard_allows("DELETE", "/profile")
    assert not standard_allows("GET", "/deskmate") and not standard_allows("GET", "/admin")


def test_full_access_is_every_user_page_and_never_the_admin_area(client, admin_client):
    uid = _mk("full@approval.test", status="APPROVED")
    r = _act(admin_client, uid, "access_level", "full")
    assert "FULL" in r.headers["location"]
    c, r = _login("full@approval.test")
    assert r.headers["location"] in ("/welcome", "/dashboard")
    for path in ("/dashboard", "/journal", "/mt5", "/factory", "/desk"):
        assert c.get(path, follow_redirects=False).status_code == 200, path
    assert c.get("/admin", follow_redirects=False).status_code == 403
    db = SessionLocal()
    assert db.query(AuditLog).filter_by(user_id=uid, action="user_access_level").one().actor == f"admin:{_admin_id()}"
    db.close()
    assert "REFUSED" in _act(admin_client, uid, "access_level", "superadmin").headers["location"]
    assert _user(uid).access_level == "full" and _user(uid).role == "user"


def test_suspend_revokes_now_and_reactivate_restores(client, admin_client):
    uid = _mk("suspended@approval.test", status="APPROVED")
    c, r = _login("suspended@approval.test")
    assert c.get("/desk", follow_redirects=False).status_code == 200
    r = _act(admin_client, uid, "suspend")
    assert "SUSPENDED" in r.headers["location"]
    assert _user(uid).account_status == "SUSPENDED"
    g = c.get("/desk", follow_redirects=False)                 # the cookie the user still holds
    assert g.status_code == 302 and "/login" in g.headers["location"]
    db = SessionLocal()
    assert db.query(UserSession).filter_by(user_id=uid, revoked=False).count() == 0
    assert db.query(AuditLog).filter_by(user_id=uid, action="user_suspend").count() == 1
    db.close()
    _, r = _login("suspended@approval.test")
    assert r.status_code == 200 and "suspended" in r.text.lower()
    assert "suspended@approval.test" in admin_client.get("/admin/users?status=SUSPENDED").text

    assert "REACTIVATED" in _act(admin_client, uid, "reactivate").headers["location"]
    c, r = _login("suspended@approval.test")
    assert r.status_code == 302 and c.get("/desk", follow_redirects=False).status_code == 200
    db = SessionLocal()
    assert db.query(AuditLog).filter_by(user_id=uid, action="user_reactivate").count() == 1
    db.close()


def test_reject_denies_and_is_audited(client, admin_client):
    uid = _mk("rejected@approval.test")
    r = _act(admin_client, uid, "reject", "from_list")
    assert "REJECTED" in r.headers["location"] and "status=PENDING_APPROVAL" in r.headers["location"]
    u = _user(uid)
    assert u.account_status == "REJECTED" and u.approval_by_id == _admin_id()
    c, r = _login("rejected@approval.test")
    assert r.status_code == 200 and "not approved" in r.text.lower() and "bb_session" not in c.cookies
    assert c.get("/desk", follow_redirects=False).status_code == 302
    db = SessionLocal()
    assert db.query(AuditLog).filter_by(user_id=uid, action="user_reject").one().actor == f"admin:{_admin_id()}"
    db.close()
    assert "rejected@approval.test" in admin_client.get("/admin/users?status=REJECTED").text


def test_an_admin_cannot_decide_on_their_own_account_and_admins_are_not_rejectable(client, admin_client):
    me = _admin_id()
    for action in ("suspend", "reject", "delete"):
        assert "REFUSED" in _act(admin_client, me, action).headers["location"], action
    u = _user(me)
    assert u.has_access and u.role == "superadmin"
    assert admin_client.get("/admin", follow_redirects=False).status_code == 200


def test_pending_registrations_are_on_the_admin_pages_with_both_buttons(client, admin_client):
    uid = _mk("waiting@approval.test", name="Waiting Person", country="Poland")
    for path in ("/admin", "/admin/users", "/admin/notify", "/admin/users?status=PENDING_APPROVAL"):
        page = admin_client.get(path).text
        assert "waiting@approval.test" in page and "Waiting Person" in page, path
        assert f'action="/admin/users/{uid}/action"' in page and 'value="approve"' in page and 'value="reject"' in page
    assert 'title="registrations waiting for approval"' in admin_client.get("/admin/brokers").text   # the menu badge
    _act(admin_client, uid, "reject")


# ── alerts leave the platform for approved accounts only ─────────────────────────────────────────────────


def test_a_signal_fan_out_skips_accounts_without_access(client):
    pending = _mk("nofanout@approval.test")
    ok = _mk("fanout@approval.test", status="APPROVED")
    sid = "APPROVAL-FANOUT-" + secrets.token_hex(4)
    r = client.post("/webhooks/brain/signal", headers={"X-Brain-Secret": "test-brain-secret"}, json={
        "system": "v18", "signal": "BUY", "direction": "BUY", "signal_id": sid, "symbol": "GOLD", "tf": "M15",
        "entry": 4125.4, "sl": 4118.0, "tp": 4132.0, "tp1": 4132.0, "rr": 1.4, "grade": "A", "status": "approved"})
    assert r.status_code == 200
    db = SessionLocal()
    assert db.query(Notification).filter_by(user_id=ok, type="trade_opened").count() >= 1
    assert db.query(Notification).filter_by(user_id=pending).count() == 0
    db.close()


def test_notify_user_sends_no_telegram_to_an_account_without_access(client, monkeypatch):
    import app.services.notify as notify

    sent = []
    monkeypatch.setattr(notify, "send_telegram", lambda *a: sent.append(a) or True)
    uid = _mk("mute@approval.test", status="APPROVED")
    db = SessionLocal()
    db.add(TelegramSettings(user_id=uid, bot_token_enc=encrypt_secret(GOOD_TOKEN), chat_id="1234567", verified=True))
    db.commit()
    notify.notify_user(db, uid, "system", "one", "body")
    assert len(sent) == 1
    u = db.get(User, uid)
    u.is_suspended = True
    db.commit()
    notify.notify_user(db, uid, "system", "two", "body")
    assert len(sent) == 1
    db.close()


# ── deletion: the account goes, its audit trail stays, an admin and a data owner are refused ─────────────


def test_delete_removes_the_account_and_keeps_its_audit_trail(client, admin_client):
    from app.models.trading import MT5Account

    uid = _mk("spam@approval.test", name="xqzv", country="Wkrpt")
    db = SessionLocal()
    db.add(UserSession(session_id=secrets.token_hex(24), user_id=uid))
    full, prefix, key_hash = generate_api_key()
    db.add(ApiKey(user_id=uid, label="k", prefix=prefix, key_hash=key_hash, permissions=["read"]))
    db.add(TelegramSettings(user_id=uid))
    db.add(Notification(user_id=uid, type="system", title="t"))
    db.add(AuditLog(user_id=uid, actor="user", action="register", detail="email=spam@approval.test"))
    from cryptohunter.models import ChSubscription
    from stockhunter.models import ShSubscription

    db.add(ShSubscription(user_id=uid))          # settings rows with a bare user_id (no foreign key)
    db.add(ChSubscription(user_id=uid))
    db.commit()
    db.close()

    r = _act(admin_client, uid, "delete")
    assert r.status_code == 302 and "DELETED" in r.headers["location"]
    db = SessionLocal()
    assert db.get(User, uid) is None
    assert db.query(ShSubscription).filter_by(user_id=uid).count() == 0
    assert db.query(ChSubscription).filter_by(user_id=uid).count() == 0
    for model in (UserSession, ApiKey, TelegramSettings, Notification):
        assert db.query(model).filter_by(user_id=uid).count() == 0, model.__name__
    kept = db.query(AuditLog).filter(AuditLog.detail.like(f"[deleted user {uid} spam@approval.test]%")).all()
    assert kept and all(k.user_id is None for k in kept) and any(k.action == "register" for k in kept)
    gone = db.query(AuditLog).filter_by(action="user_delete").order_by(AuditLog.id.desc()).first()
    assert gone.actor == f"admin:{_admin_id()}" and f"user {uid}" in gone.detail and "spam@approval.test" in gone.detail
    db.close()
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {full}"}).status_code == 401
    assert "spam@approval.test" in admin_client.get("/admin/users/history").text     # the history names the deleted

    # an account that owns trading data is refused, and says what it owns
    owner = _mk("owner@approval.test", status="APPROVED")
    db = SessionLocal()
    db.add(MT5Account(user_id=owner, account_name="a", broker="b", server="s", login="99000111"))
    db.commit()
    db.close()
    r = _act(admin_client, owner, "delete")
    assert "REFUSED" in r.headers["location"] and "mt5_accounts" in r.headers["location"]
    assert _user(owner) is not None

    # so is one whose API key was used this week: something running signs in as it
    live = _mk("livekey@approval.test", status="APPROVED")
    db = SessionLocal()
    full, prefix, key_hash = generate_api_key()
    db.add(ApiKey(user_id=live, label="reporter", prefix=prefix, key_hash=key_hash, permissions=["read", "write"]))
    db.commit()
    db.close()
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {full}"}).status_code == 200   # stamps last_used_at
    r = _act(admin_client, live, "delete")
    assert "REFUSED" in r.headers["location"] and "API%20key" in r.headers["location"]
    assert _user(live) is not None


def test_what_a_stranger_typed_never_reaches_a_script_on_an_admin_page(client, admin_client):
    """The email field only requires an "@". On the admin's pages it is text, never part of an inline handler."""
    evil = "a'+alert(1)+'@x.test"
    uid = _mk(evil, name="<script>alert(2)</script>", country="'\"><img src=x onerror=alert(3)>")
    for path in (f"/admin/users/{uid}", "/admin/users?status=PENDING_APPROVAL", "/admin", "/admin/users/history"):
        page = admin_client.get(path).text
        assert "<script>alert(2)</script>" not in page and "<img src=x" not in page, path
        for handler in __import__("re").findall(r'on(?:submit|click)="([^"]*)"', page):
            assert "alert(1)" not in handler and "x.test" not in handler, (path, handler)
    r = _act(admin_client, uid, "delete")
    assert "DELETED" in r.headers["location"]


def test_a_stored_text_that_is_not_a_url_cannot_break_a_fan_out(monkeypatch):
    import httpx

    import app.services.notify as notify

    def post(url, json=None, timeout=None):
        raise httpx.InvalidURL("Invalid non-printable ASCII character in URL")

    monkeypatch.setattr(notify.httpx, "post", post)
    assert notify.send_telegram("line\nbreak", "1", "x") is False          # never raises
    assert notify.telegram_call("x", "getMe")["status"] is None


def test_only_an_admin_can_delete_and_an_admin_is_never_deleted(client, admin_client):
    from app.services.user_admin import Refused, delete_user

    victim = _mk("victim@approval.test", status="APPROVED")
    _mk("attacker@approval.test", status="APPROVED", access="full")
    c, _ = _login("attacker@approval.test")
    for action in ("delete", "approve", "suspend", "access_level"):
        assert c.post(f"/admin/users/{victim}/action", data={"action": action, "value": "full"},
                      follow_redirects=False).status_code == 403, action
    assert _user(victim) is not None and _user(victim).access_level == "standard"
    db = SessionLocal()
    admin = db.get(User, _admin_id())
    with pytest.raises(Refused):
        delete_user(db, admin, actor="test", allow_data=True)
    db.close()
    assert _user(_admin_id()) is not None


def test_profile_save_cannot_change_role_status_or_access(client):
    uid = _mk("escalate@approval.test", status="APPROVED")
    c, _ = _login("escalate@approval.test")
    c.post("/profile/save", data={"name": "E", "email": "escalate@approval.test", "role": "superadmin",
                                  "approval_status": "APPROVED", "access_level": "full", "is_suspended": "false"})
    u = _user(uid)
    assert u.role == "user" and u.access_level == "standard"


# ── the purge tool ───────────────────────────────────────────────────────────────────────────────────────


def test_purge_tool_reads_first_refuses_without_a_backup_and_never_touches_the_keep_list(client, tmp_path, capsys):
    from app.models.trading import MT5Account
    from scripts import purge_users

    doomed = [_mk(f"purge{i}@approval.test", name="zzqx") for i in range(3)]
    data_owner = _mk("purge-owner@approval.test")
    db = SessionLocal()
    db.add(MT5Account(user_id=data_owner, account_name="a", broker="b", server="s", login="99000222"))
    db.add(UserSession(session_id=secrets.token_hex(24), user_id=doomed[0]))
    db.commit()
    everyone = [u.id for u in db.query(User).all()]
    db.close()
    keep = [i for i in everyone if i not in doomed and i != data_owner]
    keep_arg = ",".join(map(str, keep))

    # dry run: reads, changes nothing
    assert purge_users.main(["--keep", keep_arg]) == 0
    out = capsys.readouterr().out
    assert "DRY RUN" in out and f"REMOVE — {len(doomed) + 1} account(s)" in out and "OWNS DATA: mt5_accounts" in out
    assert all(_user(i) is not None for i in doomed)
    # a keep id that does not exist, an admin left off the list, --apply without --yes or without a backup: refused
    assert purge_users.main(["--keep", keep_arg + ",99999999"]) == 2
    assert purge_users.main(["--keep", ",".join(str(i) for i in keep if i != _admin_id())]) == 2
    assert purge_users.main(["--keep", keep_arg, "--apply"]) == 2
    assert purge_users.main(["--keep", keep_arg, "--apply", "--yes"]) == 2
    assert purge_users.main(["--keep", keep_arg, "--apply", "--yes", "--dump-file", str(tmp_path / "missing.dump")]) == 2
    stale = tmp_path / "old.dump"
    stale.write_bytes(b"x" * 20_000)
    os.utime(stale, (1, 1))
    assert purge_users.main(["--keep", keep_arg, "--apply", "--yes", "--dump-file", str(stale)]) == 2
    assert purge_users.main(["--keep", "one,two"]) == 2
    capsys.readouterr()
    assert all(_user(i) is not None for i in doomed + [data_owner])

    dump = tmp_path / "brotherbot-now.dump"
    dump.write_bytes(b"x" * 20_000)
    assert purge_users.main(["--keep", keep_arg, "--apply", "--yes", "--dump-file", str(dump)]) == 0
    out = capsys.readouterr().out
    assert "removed 3 account(s); left 1" in out and "keep list intact: YES" in out
    assert all(_user(i) is None for i in doomed)
    assert _user(data_owner) is not None                       # owns data: left, and named
    assert all(_user(i) is not None for i in keep)
    db = SessionLocal()
    assert db.query(UserSession).filter(UserSession.user_id.in_(doomed)).count() == 0
    assert db.query(AuditLog).filter_by(action="user_delete", actor="script:purge_users").count() >= 3
    db.close()
    # the deliberate path takes the data owner too
    assert purge_users.main(["--keep", keep_arg, "--apply", "--yes", "--include-with-data", "--dump-file", str(dump)]) == 0
    assert _user(data_owner) is None


def test_the_migration_locks_everyone_out_except_the_ids_named(tmp_path, capsys):
    """An old-shape `users` table (as on the box before 5.223): the columns are added, every row defaults to
    PENDING_APPROVAL, and only the ids a human named are approved — with an audit row each."""
    from sqlalchemy import create_engine, text

    from scripts import migrate_user_approval as mig

    eng = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with eng.begin() as conn:
        conn.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY, role VARCHAR(16), email VARCHAR(255), "
                          "phone VARCHAR(32), name VARCHAR(120), is_suspended BOOLEAN DEFAULT 0)"))
        conn.execute(text("CREATE TABLE audit_logs (id INTEGER PRIMARY KEY, user_id INTEGER, actor VARCHAR(64), "
                          "action VARCHAR(64), detail TEXT, ip VARCHAR(64), device VARCHAR(255), country VARCHAR(64), "
                          "created_at DATETIME)"))
        for uid, role, susp in ((1, "superadmin", 1), (2, "user", 0), (3, "user", 0), (4, "superadmin", 0),
                                (14, "user", 0), (20, "user", 0), (21, "user", 0), (22, "user", 0)):
            conn.execute(text("INSERT INTO users (id, role, email, name, is_suspended) VALUES (:i, :r, :e, 'n', :s)"),
                         {"i": uid, "r": role, "e": f"u{uid}@x.test", "s": susp})

    # reads first; an id that is not there, an empty list, a --full outside --approve, no usable super-admin: refused
    assert mig.main(["--approve", "1,2,3,4,14", "--full", "14"], engine=eng) == 0
    assert "READ ONLY" in capsys.readouterr().out and len(mig.missing_columns(eng)) == 4
    assert mig.main(["--approve", "1,2,3,4,14,99", "--apply"], engine=eng) == 2
    assert mig.main(["--approve", "", "--apply"], engine=eng) == 2
    assert mig.main(["--approve", "2,3", "--full", "14", "--apply"], engine=eng) == 2
    assert mig.main(["--approve", "1,2,3,14", "--apply"], engine=eng) == 2       # #1 is suspended: nobody could approve
    assert len(mig.missing_columns(eng)) == 4

    assert mig.main(["--approve", "1,2,3,4,14", "--full", "14", "--apply"], engine=eng) == 0
    out = capsys.readouterr().out
    assert "every id on the --approve list is APPROVED: YES" in out and "nobody else is" in out
    with eng.connect() as conn:
        rows = {r[0]: (r[1], r[2]) for r in conn.execute(text("SELECT id, approval_status, access_level FROM users"))}
        audits = conn.execute(text("SELECT user_id, actor, action FROM audit_logs ORDER BY user_id")).all()
        susp = conn.execute(text("SELECT is_suspended FROM users WHERE id = 1")).scalar()
    assert {i for i, v in rows.items() if v[0] == "APPROVED"} == {1, 2, 3, 4, 14}
    assert all(rows[i][0] == "PENDING_APPROVAL" for i in (20, 21, 22))
    assert rows[14][1] == "full" and all(rows[i][1] == "standard" for i in (2, 3, 20))
    assert [a[0] for a in audits] == [1, 2, 3, 4, 14] and {a[1] for a in audits} == {"script:migrate_user_approval"}
    assert susp == 1                                    # approving does not lift a suspension
    # a second run writes nothing more
    assert mig.main(["--approve", "1,2,3,4,14", "--full", "14", "--apply"], engine=eng) == 0
    with eng.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM audit_logs")).scalar() == 5
    eng.dispose()


def test_the_migration_adds_exactly_the_columns_the_model_declares(client):
    """The tool's column list and the model cannot drift: the guard would answer 503 on the box if they did."""
    from scripts.migrate_user_approval import COLUMNS

    cols = User.__table__.c
    assert set(COLUMNS) == {"approval_status", "approval_by_id", "approval_at", "access_level"}
    assert all(name in cols for name in COLUMNS)
    assert cols.approval_status.server_default.arg == "PENDING_APPROVAL" and "PENDING_APPROVAL" in COLUMNS["approval_status"]
    assert cols.access_level.server_default.arg == "standard" and "'standard'" in COLUMNS["access_level"]
    from app.database import engine
    from scripts.migrate_user_approval import missing_columns

    assert missing_columns(engine) == []


# ── Telegram: Telegram's own answer, a real message, the token never shown ───────────────────────────────


class _Resp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        return self._body


def _fake_telegram(monkeypatch, answers: dict, calls: list):
    import app.services.notify as notify

    def post(url, json=None, timeout=None):
        method = url.rsplit("/", 1)[1]
        calls.append((method, json, url))
        return answers[method]

    monkeypatch.setattr(notify.httpx, "post", post)


def test_token_shape_and_cleaning():
    from app.services.notify import clean_token, token_problem

    assert clean_token(f"  {GOOD_TOKEN}\n") == GOOD_TOKEN
    assert clean_token(f"bot{GOOD_TOKEN}") == GOOD_TOKEN and clean_token(f'"{GOOD_TOKEN[:20]} {GOOD_TOKEN[20:]}"') == GOOD_TOKEN
    assert token_problem(GOOD_TOKEN) is None
    assert "saved password" in token_problem("MySitePassword!23")       # what a browser autofill leaves
    assert "shape" in token_problem("12:short") and token_problem("")


def test_telegram_test_reports_telegrams_own_words_at_each_stage(monkeypatch):
    from app.services.notify import telegram_test

    calls = []
    _fake_telegram(monkeypatch, {"getMe": _Resp(401, {"ok": False, "error_code": 401, "description": "Unauthorized"})}, calls)
    out = telegram_test(GOOD_TOKEN, "6662202325", "hi")
    assert not out["ok"] and out["stage"] == "token" and out["detail"] == "Unauthorized" and "BotFather" in out["hint"]
    assert [c[0] for c in calls] == ["getMe"]

    calls.clear()
    _fake_telegram(monkeypatch, {
        "getMe": _Resp(200, {"ok": True, "result": {"username": "BEMIKbot"}}),
        "getChat": _Resp(400, {"ok": False, "description": "Bad Request: chat not found"})}, calls)
    out = telegram_test(GOOD_TOKEN, "6662202325", "hi")
    assert not out["ok"] and out["stage"] == "chat" and out["bot"] == "@BEMIKbot"
    assert out["detail"] == "Bad Request: chat not found" and "START" in out["hint"] and "6662202325" in out["hint"]
    assert [c[0] for c in calls] == ["getMe", "getChat"]                 # no message is attempted to an unknown chat
    assert [(s["step"], s["ok"]) for s in out["steps"]] == [("token", True), ("chat", False)]

    calls.clear()
    _fake_telegram(monkeypatch, {
        "getMe": _Resp(200, {"ok": True, "result": {"username": "BEMIKbot"}}),
        "getChat": _Resp(200, {"ok": True, "result": {"id": 6662202325, "type": "private"}}),
        "sendMessage": _Resp(200, {"ok": True, "result": {"message_id": 1}})}, calls)
    out = telegram_test(GOOD_TOKEN, "6662202325", "hi")
    assert out["ok"] and out["asked"] and out["stage"] == "sent"
    assert [c[0] for c in calls] == ["getMe", "getChat", "sendMessage"]
    assert calls[2][1]["chat_id"] == "6662202325" and calls[2][1]["text"] == "hi"      # a real message, to that chat
    assert [(s["step"], s["ok"]) for s in out["steps"]] == [("token", True), ("chat", True), ("message", True)]
    assert all(isinstance(s["seconds"], float) for s in out["steps"])
    assert GOOD_TOKEN not in json.dumps(out)

    # a wrong shape is never sent anywhere
    calls.clear()
    out = telegram_test("MySitePassword!23", "6662202325", "hi")
    assert not out["ok"] and out["stage"] == "token" and calls == [] and out["asked"] is False


def test_telegram_unreachable_is_named_and_the_token_is_not_logged(monkeypatch, caplog):
    import httpx

    import app.services.notify as notify

    def boom(url, json=None, timeout=None):
        raise httpx.ConnectError(f"cannot connect to {url}")

    monkeypatch.setattr(notify.httpx, "post", boom)
    with caplog.at_level("DEBUG"):
        out = notify.telegram_test(GOOD_TOKEN, "1234567", "hi")
    assert out["stage"] == "network" and out["asked"] is False and "api.telegram.org" in out["detail"]
    assert GOOD_TOKEN not in json.dumps(out)
    assert GOOD_TOKEN not in caplog.text


def test_the_telegram_page_saves_what_is_typed_tests_for_real_and_never_shows_the_token(client, monkeypatch):
    uid = _mk("tg@approval.test", status="APPROVED")
    c, _ = _login("tg@approval.test")
    page = c.get("/telegram").text
    assert 'name="bot_token"' in page and 'type="password"' not in page and "no token stored" in page
    assert 'formaction="/telegram/test"' in page                    # one form: the test carries what is typed

    calls = []
    _fake_telegram(monkeypatch, {
        "getMe": _Resp(200, {"ok": True, "result": {"username": "BEMIKbot"}}),
        "getChat": _Resp(200, {"ok": True, "result": {"id": 6662202325, "type": "private"}}),
        "sendMessage": _Resp(200, {"ok": True, "result": {"message_id": 7}})}, calls)
    r = c.post("/telegram/test", data={"bot_token": f"  {GOOD_TOKEN} ", "chat_id": " 6662202325 "},
               headers={"X-Requested-With": "fetch"})
    j = r.json()
    assert j["ok"] and j["stage"] == "sent" and j["bot"] == "@BEMIKbot" and j["chat_id"] == "6662202325"
    # v5.239 (audit RC-10): not even the last four characters of the token are shown
    assert GOOD_TOKEN not in r.text and GOOD_TOKEN[-4:] not in j["stored"] and "token stored · bot id" in j["stored"]
    assert calls[-1][0] == "sendMessage" and calls[-1][1]["chat_id"] == "6662202325"
    db = SessionLocal()
    tg = db.query(TelegramSettings).filter_by(user_id=uid).first()
    assert tg.verified and tg.chat_id == "6662202325" and GOOD_TOKEN not in tg.bot_token_enc
    assert db.query(AuditLog).filter_by(user_id=uid, action="telegram_test").count() == 1
    db.close()
    page = c.get("/telegram").text
    assert GOOD_TOKEN not in page and "bot id 8123456789" in page and "connected" in page

    # a browser-filled password is refused and does NOT replace the working token
    r = c.post("/telegram/test", data={"bot_token": "MySitePassword!23", "chat_id": "6662202325"},
               headers={"X-Requested-With": "fetch"})
    assert not r.json()["ok"] and "saved password" in r.json()["hint"]
    r = c.post("/telegram/save", data={"bot_token": "MySitePassword!23", "chat_id": "6662202325"}, follow_redirects=False)
    assert "err=" in r.headers["location"] and "NOT%20SAVED" in r.headers["location"]
    db = SessionLocal()
    from app.security import decrypt_secret

    assert decrypt_secret(db.query(TelegramSettings).filter_by(user_id=uid).first().bot_token_enc) == GOOD_TOKEN
    db.close()

    # Telegram refuses the chat: the page gets Telegram's sentence, and "connected" is withdrawn
    _fake_telegram(monkeypatch, {
        "getMe": _Resp(200, {"ok": True, "result": {"username": "BEMIKbot"}}),
        "getChat": _Resp(200, {"ok": True, "result": {"id": 6662202325, "type": "private"}}),
        "sendMessage": _Resp(403, {"ok": False, "description": "Forbidden: bot can't initiate conversation with a user"})}, calls)
    r = c.post("/telegram/test", data={"bot_token": "", "chat_id": "6662202325"}, follow_redirects=False)
    assert r.status_code == 302 and "err=" in r.headers["location"]
    assert "initiate%20conversation" in r.headers["location"] and "START" in r.headers["location"]
    db = SessionLocal()
    assert not db.query(TelegramSettings).filter_by(user_id=uid).first().verified
    db.close()
    r = c.post("/telegram/save", data={"bot_token": "", "chat_id": "not a chat"}, follow_redirects=False)
    assert "err=" in r.headers["location"]


# ── Brevo: which key is in service, what the last send did ───────────────────────────────────────────────


def test_the_email_page_names_the_route_in_use_and_the_last_send(client, admin_client, monkeypatch):
    import app.services.mailer as mailer

    key = "xkeysib-" + "a" * 40
    monkeypatch.setattr("app.routers.admin._brevo_check", lambda k: (k == key, "ops@example.org"))
    r = admin_client.post("/admin/email/save", data={"provider": "brevo", "email_from": "SignalMesh <ops@example.org>",
                                                     "api_key": key}, follow_redirects=False)
    assert "VERIFIED" in r.headers["location"]
    try:
        route = mailer.active_route()
        assert route == {"provider": "brevo", "source": "admin form (database)", "has_key": True,
                         "from": "SignalMesh <ops@example.org>"}
        assert mailer.active_brevo_key() == key

        seen = {}

        def fake_post(url, headers=None, json=None, timeout=None):
            seen["key"], seen["to"] = headers["api-key"], json["to"][0]["email"]

            class R:
                status_code, text = 401, '{"message":"Key not found","code":"unauthorized"}'
            return R()

        monkeypatch.setattr(mailer.httpx, "post", fake_post)
        assert mailer.send_email("someone@example.org", "Your code", "123456") is False
        assert seen == {"key": key, "to": "someone@example.org"}          # the configured key IS the one used
        last = mailer.last_send()
        assert last["ok"] is False and last["via"] == "brevo · admin form (database)" and "401" in last["detail"]
        assert last["to"] == "so…@example.org" and key not in json.dumps(last)

        page = admin_client.get("/admin/email").text
        assert "Mail route in use" in page and "admin form (database)" in page and "NOT SENT" in page
        assert "Key not found" in page and key not in page

        r = admin_client.post("/admin/email/check", follow_redirects=False)
        assert "BREVO%20KEY%20IS%20ACTIVE" in r.headers["location"] and key not in r.headers["location"]
        monkeypatch.setattr("app.routers.admin._brevo_check", lambda k: (False, "HTTP 401 Key not found"))
        r = admin_client.post("/admin/email/check", follow_redirects=False)
        assert "REFUSED" in r.headers["location"] and "401" in r.headers["location"]
    finally:
        admin_client.post("/admin/email/save", data={"provider": "", "email_from": ""})
    assert mailer.active_route()["provider"] in ("console", "none")
    r = admin_client.post("/admin/email/check", follow_redirects=False)
    assert "NOT%20CHECKED" in r.headers["location"]
