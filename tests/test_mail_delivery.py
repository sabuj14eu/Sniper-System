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
    assert h and "DROPPED" in h["warn"] and "BB_EMAIL_PROVIDER" in h["warn"]
    monkeypatch.setattr(s, "email_provider", "brevo", raising=False)
    monkeypatch.setattr(s, "brevo_api_key", "k", raising=False)
    assert _mail_health() is None
