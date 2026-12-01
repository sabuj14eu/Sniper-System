"""Audit RM-01 (v5.239) — the emergency-stop flag is named as what it is.

The flag is a platform record no executor reads. Until 5.238 the button,
banner, notification, Telegram alert and audit row said "All trading
halted". The fix is a RELABEL: these tests render the real pages, press
the real button and run the real sweeper, and they also pin that the
flag's BEHAVIOUR did not move (still set, still stamped, still audited
with its actor, still cleared by resume).
"""
import re
from datetime import timedelta

import pytest

from tests.conftest import page_content

# Words that claim an effect the flag does not have.
UNTRUE = re.compile(r"[Tt]rading halted|halts all|halts everything|STOP ALL TRADING|STOP TRADING|"
                    r"Resume trading|EMERGENCY STOP IS ACTIVE|🛑 STOPPED|🟢 NORMAL")
PHONE = "+10000000001"


def _db():
    from app.database import SessionLocal

    return SessionLocal()


def _user_id(db):
    from app.models.user import User

    return db.query(User).filter_by(phone=PHONE).first().id


@pytest.fixture()
def flag_off(user_client):
    user_client.post("/risk/resume")
    yield
    user_client.post("/risk/resume")


def test_risk_page_flag_off_says_what_the_button_does_not_do(user_client, flag_off):
    html = page_content(user_client.get("/risk").text)
    assert "Emergency-stop flag (platform record)" in html
    assert "The v18 and v7 executors do not read this flag: it stops no trading by itself." in html
    assert "GLOBAL_STOP" in html and "Set stop flag" in html and "STOP FLAG OFF" in html
    assert "It does NOT stop the executors" in html          # the confirm dialog
    assert not UNTRUE.search(html), UNTRUE.search(html).group(0)


def test_pressing_the_button_relabelled_everywhere_behaviour_unchanged(user_client, flag_off):
    from app.models.platform import Notification
    from app.models.trading import RiskLimits
    from app.models.user import AuditLog

    db = _db()
    uid = _user_id(db)
    last_audit = max([a.id for a in db.query(AuditLog).all()] or [0])
    last_note = max([n.id for n in db.query(Notification).all()] or [0])
    db.close()

    r = user_client.post("/risk/emergency-stop", follow_redirects=True)
    html = page_content(r.text)
    assert "EMERGENCY-STOP FLAG IS ON" in html and "STOP FLAG ON" in html and "Clear flag" in html
    assert "The v18 and v7 executors do not read this flag: it stops no trading by itself." in html
    assert "GLOBAL_STOP" in html
    assert not UNTRUE.search(html), UNTRUE.search(html).group(0)

    db = _db()
    # behaviour: the flag is set and stamped exactly as before
    lim = db.query(RiskLimits).filter_by(user_id=uid).first()
    assert lim.emergency_stop is True and lim.emergency_stop_at is not None
    # the audit row: same action, same actor, honest words
    rows = db.query(AuditLog).filter(AuditLog.id > last_audit, AuditLog.user_id == uid,
                                     AuditLog.action == "risk_change").all()
    assert len(rows) == 1 and rows[0].actor == "user"
    assert rows[0].detail.startswith("EMERGENCY-STOP FLAG set")
    assert "executors do not read it" in rows[0].detail and "no trading stopped" in rows[0].detail
    # the notification (the Telegram text is composed from this title + body)
    notes = db.query(Notification).filter(Notification.id > last_note, Notification.user_id == uid).all()
    assert len(notes) == 1 and notes[0].title == "Emergency-stop flag set"
    assert "do not read it" in notes[0].body and "NO trading has been stopped" in notes[0].body
    assert not UNTRUE.search(notes[0].title + " " + notes[0].body)
    db.close()

    assert "EMERGENCY-STOP FLAG set (platform record only" in user_client.get("/audit").text

    user_client.post("/risk/resume")
    db = _db()
    assert db.query(RiskLimits).filter_by(user_id=uid).first().emergency_stop is False
    cleared = db.query(AuditLog).filter(AuditLog.id > last_audit, AuditLog.user_id == uid,
                                        AuditLog.action == "risk_change").order_by(AuditLog.id.desc()).first()
    assert cleared.actor == "user" and cleared.detail.startswith("emergency-stop flag cleared")
    db.close()


def test_sweeper_auto_flag_tells_the_truth_on_telegram_and_in_the_audit_log(user_client, flag_off, monkeypatch):
    from app.models.platform import Notification, TelegramSettings
    from app.models.trading import MT5Account, RiskLimits, Trade
    from app.models.user import AuditLog, utcnow
    from app.security import encrypt_secret
    from app.services import notify
    from app.services.sweeper import sweep_risk

    sent = []
    monkeypatch.setattr(notify, "send_telegram", lambda token, chat, text, *a, **k: sent.append(text) or True)

    db = _db()
    uid = _user_id(db)
    acc = db.query(MT5Account).filter_by(user_id=uid).first()
    limits = db.query(RiskLimits).filter_by(user_id=uid).first()
    old_limit = limits.daily_loss_limit
    limits.emergency_stop = False
    limits.daily_loss_limit = 1.0
    tg = db.query(TelegramSettings).filter_by(user_id=uid).first()
    made_tg = tg is None
    if made_tg:
        tg = TelegramSettings(user_id=uid)
        db.add(tg)
    was = (tg.bot_token_enc, tg.chat_id, tg.verified)
    tg.bot_token_enc, tg.chat_id, tg.verified = encrypt_secret("rm01-not-a-token"), "1", True
    now = utcnow()
    db.add(Trade(user_id=uid, account_id=acc.id, ticket="RM01-1", symbol="GOLD", direction="BUY",
                 lots=0.5, entry_price=4000, exit_price=3990, status="closed", profit=-500000,
                 open_time=now - timedelta(minutes=2), close_time=now - timedelta(seconds=5)))
    db.commit()
    last_audit = max(a.id for a in db.query(AuditLog).all())
    last_note = max([n.id for n in db.query(Notification).all()] or [0])
    try:
        assert sweep_risk(db) >= 1
        db.refresh(limits)
        assert limits.emergency_stop is True and limits.emergency_stop_at is not None   # behaviour unchanged

        row = db.query(AuditLog).filter(AuditLog.id > last_audit, AuditLog.user_id == uid).one()
        assert row.actor == "system" and row.action == "risk_change"
        assert row.detail.startswith("AUTO EMERGENCY-STOP FLAG set: daily loss limit hit")
        assert "executors do not read it" in row.detail

        note = db.query(Notification).filter(Notification.id > last_note, Notification.user_id == uid).one()
        assert note.title == "🚩 Auto emergency-stop flag set"
        assert "daily loss limit hit" in note.body and "trading has NOT been stopped by it" in note.body

        assert len(sent) == 1, "the Telegram alert must still be sent"
        assert "Auto emergency-stop flag set" in sent[0] and "do not read this flag" in sent[0]
        assert "trading has NOT been stopped by it" in sent[0] and "GLOBAL_STOP" in sent[0]
        assert not UNTRUE.search(sent[0]) and not UNTRUE.search(row.detail)
    finally:
        limits.emergency_stop = False
        limits.daily_loss_limit = old_limit
        db.query(Trade).filter_by(ticket="RM01-1").delete()
        if made_tg:
            db.delete(tg)
        else:
            tg.bot_token_enc, tg.chat_id, tg.verified = was
        db.commit()
        db.close()


def test_public_pages_do_not_sell_a_stop_that_halts(client):
    for path in ("/", "/features"):
        html = client.get(path).text
        assert "emergency-stop flag" in html
        assert "halts everything" not in html and "one-click emergency stop" not in html

