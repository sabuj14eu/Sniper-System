"""v4.92 — the BEMgers case: signed up, never got a code, sat
'active unverified' for days while every page looked fine.

Root cause chain, each link now guarded:
- send_email() in production with no provider DROPS the mail (by
  design, best-effort) — but issue_otp() discarded the bool, so the
  signup flow could not know. issue_otp now returns delivery truth.
- No admin remedy existed. Two now do: resend_code (which REPORTS
  whether the mail actually left the box) and verify_email (the honest
  manual fallback), both audited.
- The drop itself is loud: in production with no provider, the admin
  users pages carry the 📪 banner naming the .env fix.
"""
from app.database import SessionLocal
from app.models.user import User


def test_issue_otp_reports_delivery_truth(client, monkeypatch):
    from app.services import otp as otp_mod

    db = SessionLocal()
    try:
        monkeypatch.setattr(otp_mod, "send_email", lambda *a: False)
        assert otp_mod.issue_otp(db, "x@y.z", "verify_email", "email") is False
        monkeypatch.setattr(otp_mod, "send_email", lambda *a: True)
        assert otp_mod.issue_otp(db, "x@y.z", "verify_email", "email") is True
    finally:
        db.close()


def test_admin_can_verify_and_resend_with_honest_result(admin_client, monkeypatch):
    from app.services import otp as otp_mod

    db = SessionLocal()
    try:
        u = User(phone="", email="bem@test.pl", name="BEM", country="PL",
                 password_hash="x", role="user", referral_code="BEMTEST1")
        db.add(u)
        db.commit()
        uid = u.id
        # resend while delivery fails -> the admin is TOLD, not fooled
        monkeypatch.setattr(otp_mod, "send_email", lambda *a: False)
        r = admin_client.post(f"/admin/users/{uid}/action",
                              data={"action": "resend_code"},
                              follow_redirects=False)
        assert r.status_code == 302
        assert "NOT%20DELIVERED" in r.headers["location"] or \
               "NOT DELIVERED" in r.headers["location"]
        # manual verify unblocks the user, audited like every action
        r = admin_client.post(f"/admin/users/{uid}/action",
                              data={"action": "verify_email"},
                              follow_redirects=False)
        assert r.status_code == 302
        db.expire_all()
        assert db.get(User, uid).email_verified is True
        # the detail page renders (buttons + banner logic don't crash)
        page = admin_client.get(f"/admin/users/{uid}")
        assert page.status_code == 200
    finally:
        db.query(User).filter_by(email="bem@test.pl").delete()
        db.commit()
        db.close()


def test_mail_health_warns_only_when_production_drops(monkeypatch):
    from app.routers.admin import _mail_health
    from app.config import get_settings

    s = get_settings()
    monkeypatch.setattr(type(s), "is_production", property(lambda self: True))
    monkeypatch.setattr(s, "email_provider", "console", raising=False)
    h = _mail_health()
    # v4.94: the warning now points at the admin page, not at .env —
    # the terminal is no longer the cure.
    assert h and "DROPPED" in h["warn"] and "Email delivery" in h["warn"]
    monkeypatch.setattr(s, "email_provider", "brevo", raising=False)
    monkeypatch.setattr(s, "brevo_api_key", "k", raising=False)
    assert _mail_health() is None


def test_v493_key_stored_encrypted_never_rendered_and_blank_keeps_it(admin_client):
    """The BEMgers case ended with a live key pasted into a chat window
    because configuring mail needed a terminal. The admin form removes
    that need — and must never leak or lose the secret."""
    from app.database import SessionLocal
    from app.models.platform import SystemSetting
    from app.services.mailer import db_config

    db = SessionLocal()
    try:
        db.query(SystemSetting).filter(
            SystemSetting.key.like("email_%")).delete(synchronize_session=False)
        db.commit()
        secret = "xkeysib-TEST-abc123"
        r = admin_client.post("/admin/email/save", data={
            "provider": "brevo", "email_from": "Bot <a@b.c>",
            "api_key": secret}, follow_redirects=False)
        assert r.status_code == 302
        # stored ENCRYPTED, never in the clear
        row = db.query(SystemSetting).filter_by(key="email_api_key_enc").one()
        assert secret not in row.value
        # readable back only through the decrypting config reader
        assert db_config()["api_key"] == secret
        # the page never renders the key back
        page = admin_client.get("/admin/email").text
        assert secret not in page
        assert "key stored (encrypted)" in page
        # saving with a BLANK key keeps the stored one (never wipes it)
        admin_client.post("/admin/email/save", data={
            "provider": "brevo", "email_from": "Bot <a@b.c>", "api_key": ""},
            follow_redirects=False)
        assert db_config()["api_key"] == secret
    finally:
        db.query(SystemSetting).filter(
            SystemSetting.key.like("email_%")).delete(synchronize_session=False)
        db.commit()
        db.close()


def test_v493_db_config_overrides_env_and_test_button_reports_truth(admin_client, monkeypatch):
    from app.database import SessionLocal
    from app.models.platform import SystemSetting
    from app.services import mailer

    db = SessionLocal()
    try:
        db.query(SystemSetting).filter(
            SystemSetting.key.like("email_%")).delete(synchronize_session=False)
        db.commit()
        seen = {}

        def fake_brevo(to, subject, body, cfg=None):
            seen["cfg"] = cfg
            return True

        monkeypatch.setattr(mailer, "_send_brevo", fake_brevo)
        from app.security import encrypt_secret

        for k, v in (("email_provider", "brevo"),
                     ("email_from", "Bot <a@b.c>"),
                     ("email_api_key_enc", encrypt_secret("K"))):
            db.add(SystemSetting(key=k, value=v))
        db.commit()
        assert mailer.send_email("x@y.z", "s", "b") is True
        assert seen["cfg"]["api_key"] == "K"      # DB config won, not .env

        r = admin_client.post("/admin/email/test", data={"to": "x@y.z"},
                              follow_redirects=False)
        assert "SENT" in r.headers["location"]
        monkeypatch.setattr(mailer, "_send_brevo",
                            lambda *a, **k: (_ for _ in ()).throw(RuntimeError("refused")))
        r = admin_client.post("/admin/email/test", data={"to": "x@y.z"},
                              follow_redirects=False)
        assert "NOT" in r.headers["location"]
    finally:
        db.query(SystemSetting).filter(
            SystemSetting.key.like("email_%")).delete(synchronize_session=False)
        db.commit()
        db.close()


def test_v494_health_reads_db_config_and_page_proves_key_state(admin_client, monkeypatch):
    """Two v4.93 bugs, from Shyam's live screen: the banner only read
    .env (so it cried wolf after the form was used), and the password
    field showed browser-autofilled dots beside 'no key stored yet' —
    one screen making two opposite claims."""
    from app.database import SessionLocal
    from app.models.platform import SystemSetting
    from app.routers.admin import _mail_health
    from app.config import get_settings
    from app.security import encrypt_secret

    db = SessionLocal()
    s = get_settings()
    try:
        db.query(SystemSetting).filter(
            SystemSetting.key.like("email_%")).delete(synchronize_session=False)
        db.commit()
        monkeypatch.setattr(type(s), "is_production", property(lambda self: True))
        monkeypatch.setattr(s, "email_provider", "console", raising=False)
        assert _mail_health() is not None            # nothing configured
        assert "Email delivery" in _mail_health()["warn"]   # points at the page

        for k, v in (("email_provider", "brevo"),
                     ("email_api_key_enc", encrypt_secret("K-abcd")),
                     ("email_api_key_tail", "abcd")):
            db.add(SystemSetting(key=k, value=v))
        db.commit()
        assert _mail_health() is None                # DB config counts now

        page = admin_client.get("/admin/email").text
        assert "key stored (encrypted)" in page
        assert "…abcd" in page                       # provable, non-secret
        assert "K-abcd" not in page                  # never the key itself
    finally:
        db.query(SystemSetting).filter(
            SystemSetting.key.like("email_%")).delete(synchronize_session=False)
        db.commit()
        db.close()


def test_v494_saving_a_provider_with_no_key_refuses_quietly_no_more(admin_client):
    from app.database import SessionLocal
    from app.models.platform import SystemSetting

    db = SessionLocal()
    try:
        db.query(SystemSetting).filter(
            SystemSetting.key.like("email_%")).delete(synchronize_session=False)
        db.commit()
        r = admin_client.post("/admin/email/save", data={
            "provider": "brevo", "email_from": "a@b.c", "api_key": ""},
            follow_redirects=False)
        assert "NO%20KEY%20IS%20STORED" in r.headers["location"] or \
               "NO KEY IS STORED" in r.headers["location"]
    finally:
        db.query(SystemSetting).filter(
            SystemSetting.key.like("email_%")).delete(synchronize_session=False)
        db.commit()
        db.close()
