"""v5.294 — a watcher that turns RED is told on Telegram, followed until it recovers, and the telling watches itself
(`services/watcher_alerts.py`).

Shyam's acceptance list, and where each is held:
  * simulate a RED watcher and verify Telegram delivery ........ section 1
  * duplicate suppression (and the reminder, and acknowledge) ... section 2
  * recovery notification (GREEN, AMBER, and UNKNOWN is none) ... section 3
  * simulated Telegram delivery failure ......................... section 4
  * timestamps and incident details ............................. sections 1 and 10
  * existing monitoring remains operational ..................... section 8
and the watcher of the alert layer itself (5), the storm (6), the daily message (7), the page (9), escaping (10).

Telegram is replaced by a recorder in every test: nothing here reaches a network. The board rows are written by
the test and the clock is told, so each test says exactly which read came when. Everything this file changes in
the shared test database is put back.
"""
from __future__ import annotations

import ast
import inspect
import logging
import re
import time as real_time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from urllib.parse import unquote

import httpx
import pytest

from app.config import get_settings
from app.database import Base, SessionLocal
from app.models.platform import (AlertMessage, EngineeringCheck, Incident, Notification, NotificationPrefs,
                                 SystemSetting, TelegramSettings, WatcherAlert)
from app.models.user import AuditLog, User
from app.security import encrypt_secret
from app.services import notify
from app.services import watcher_alerts as W

REAL_TELEGRAM_CALL = notify.telegram_call
TOKEN = "8123456789:AAH" + "w" * 32            # the SHAPE of a BotFather token; not a real one
CHAT = "700000294"
BASE = "https://platform.example"
PAGE = BASE + "/admin/engineering"
T0 = datetime(2026, 12, 23, 0, 41, tzinfo=timezone.utc)          # winter: Berlin is CET, UTC+1
SUMMER = datetime(2026, 7, 1, 0, 41, tzinfo=timezone.utc)        # summer: Berlin is CEST, UTC+2
MIN, HOUR = timedelta(minutes=1), timedelta(hours=1)

OK = {"ok": True, "status": 200, "description": "", "result": {"message_id": 1}, "seconds": 0.1, "tries": 1}


def refused(code: int = 403) -> dict:
    return {"ok": False, "status": code, "description": "Forbidden: bot was blocked by the user", "result": None,
            "seconds": 0.1, "tries": 1}


def no_answer(cls: str) -> dict:
    return {"ok": False, "status": None, "result": None, "seconds": 8.0, "tries": 1, "error": cls,
            "description": f"this server got no answer from api.telegram.org ({cls}, 8.0 s, 1 attempt)"}


class Telegram:
    """Stands where `notify.telegram_call` stands. Answers from `plan` (first in, first out), then `default`."""

    def __init__(self):
        self.calls, self.plan, self.default = [], [], OK

    def __call__(self, bot_token, method, payload=None, timeout=15):
        payload = payload or {}
        self.calls.append({"token": bot_token, "method": method, "chat": payload.get("chat_id"),
                           "text": payload.get("text", ""), "payload": payload, "timeout": timeout})
        answer = self.plan.pop(0) if self.plan else self.default
        if isinstance(answer, Exception):
            raise answer
        return answer

    @property
    def texts(self):
        return [c["text"] for c in self.calls]


def _dicts(db, model):
    cols = [c.name for c in model.__table__.columns]
    return [{c: getattr(r, c) for c in cols} for r in db.query(model).all()]


@pytest.fixture()
def w(client, monkeypatch):
    """An empty board, an empty outbox, ONE admin with a verified bot, and a recorder in Telegram's place.
    Put back afterwards: every board row, incident, alert, message, the state row, every Telegram setting."""
    cfg = get_settings()
    for key, value in dict(alerts_enabled=True, alert_remind_hours=24.0, alert_timezone="Europe/Berlin",
                           alert_daily=False, alert_daily_utc_hour=6, base_url=BASE).items():
        monkeypatch.setattr(cfg, key, value)
    tg = Telegram()
    monkeypatch.setattr(notify, "telegram_call", tg)
    # no test here may reach a mail provider either: whatever another test file left configured, this file's
    # route is the development console ("not configured") unless the test itself says otherwise
    from app.services import mailer

    monkeypatch.setattr(mailer, "active_route", lambda: {"provider": "console", "source": "nothing configured"})
    monkeypatch.setattr(mailer, "send_email", lambda *a, **k: pytest.fail("an e-mail was sent by a test that set no route"))
    db = SessionLocal()
    kept = {m: _dicts(db, m) for m in (EngineeringCheck, Incident, WatcherAlert, AlertMessage)}
    for m in kept:
        db.query(m).delete()
    state_row = db.query(SystemSetting).filter_by(key=W.STATE_KEY).first()
    kept_state = state_row.value if state_row is not None else None
    if state_row is not None:
        db.delete(state_row)
    admin = db.query(User).filter_by(phone="+10000000000").one()
    kept_admin = (admin.approval_status, admin.is_suspended, admin.is_banned, admin.timezone, admin.email)
    admin.approval_status, admin.is_suspended, admin.is_banned, admin.timezone = "APPROVED", False, False, "UTC"
    kept_tg = {t.id: (t.bot_token_enc, t.chat_id, t.verified) for t in db.query(TelegramSettings).all()}
    for t in db.query(TelegramSettings).all():
        t.verified = False
    row = db.query(TelegramSettings).filter_by(user_id=admin.id).first()
    made_tg = row is None
    if made_tg:
        row = TelegramSettings(user_id=admin.id)
        db.add(row)
    row.bot_token_enc, row.chat_id, row.verified = encrypt_secret(TOKEN), CHAT, True
    prefs = db.query(NotificationPrefs).filter_by(user_id=admin.id).first()
    kept_prefs = prefs.telegram_enabled if prefs is not None else None
    if prefs is not None:
        prefs.telegram_enabled = True
    last_notice = max([i for (i,) in db.query(Notification.id).all()] or [0])
    db.commit()
    yield SimpleNamespace(db=db, admin=admin, tg=tg, cfg=cfg, tgrow=row)
    db.rollback()
    db.expire_all()
    for m, rows in kept.items():
        db.query(m).delete()
        for r in rows:
            db.add(m(**r))
    now_state = db.query(SystemSetting).filter_by(key=W.STATE_KEY).first()
    if now_state is not None:
        db.delete(now_state)
    db.flush()
    if kept_state is not None:
        db.add(SystemSetting(key=W.STATE_KEY, value=kept_state))
    db.query(Notification).filter(Notification.id > last_notice, Notification.user_id == admin.id).delete(
        synchronize_session=False)
    for t in db.query(TelegramSettings).all():
        if t.id in kept_tg:
            t.bot_token_enc, t.chat_id, t.verified = kept_tg[t.id]
        elif made_tg and t.user_id == admin.id:
            db.delete(t)
    admin = db.query(User).filter_by(phone="+10000000000").one()
    admin.approval_status, admin.is_suspended, admin.is_banned, admin.timezone, admin.email = kept_admin
    prefs = db.query(NotificationPrefs).filter_by(user_id=admin.id).first()
    if prefs is not None and kept_prefs is not None:
        prefs.telegram_enabled = kept_prefs
    db.commit()
    db.close()


def put(db, at, **rows):
    """Write board rows the way `run_checks` does: name=STATUS or name=(STATUS, detail). Every row on the board
    is stamped `at` — the watchers all ran in this sweep."""
    for name, v in rows.items():
        status, detail = v if isinstance(v, tuple) else (v, f"{name} reads {v}")
        row = db.query(EngineeringCheck).filter_by(name=name).first()
        if row is None:
            row = EngineeringCheck(name=name)
            db.add(row)
        row.status, row.detail, row.duration_ms = status, detail, 1
    db.flush()
    for row in db.query(EngineeringCheck).all():
        row.last_run_at = at
    db.commit()


def step(w, at, **rows) -> dict:
    """One sweep: the watchers wrote their rows, then the alert step ran."""
    put(w.db, at, **rows)
    return W.process(w.db, now=at)


def prime(w, at=None) -> None:
    """One earlier pass with nothing RED, so the test's RED is not the layer's first evaluation ever."""
    step(w, at or (T0 - MIN), sweep_cadence="GREEN")
    assert w.tg.calls == [] and W.state(w.db) is not None


def alerts(db, **kw):
    db.expire_all()
    return db.query(WatcherAlert).filter_by(**kw).order_by(WatcherAlert.id).all()


def messages(db, **kw):
    db.expire_all()
    return db.query(AlertMessage).filter_by(**kw).order_by(AlertMessage.id).all()


@contextmanager
def one_reporter(db, login: str, beat_at):
    """ONE active MT5 account with a heartbeat at `beat_at`; every other account's heartbeat is hidden for the
    test and put back exactly."""
    from app.models.trading import MT5Account

    before = {a.id: a.last_heartbeat_at for a in db.query(MT5Account).all()}
    for a in db.query(MT5Account).all():
        a.last_heartbeat_at = None
    u = User(phone="+19994000294", password_hash="x", name="alert294", referral_code="AL5294")
    db.add(u)
    db.flush()
    acc = MT5Account(user_id=u.id, account_name="alert294", broker="b", server="s", login=login, status="active",
                     last_heartbeat_at=beat_at)
    db.add(acc)
    db.commit()
    try:
        yield
    finally:
        db.rollback()
        db.query(MT5Account).filter(MT5Account.user_id == u.id).delete(synchronize_session=False)
        db.query(User).filter(User.id == u.id).delete(synchronize_session=False)
        db.expire_all()
        for a in db.query(MT5Account).all():
            if a.id in before:
                a.last_heartbeat_at = before[a.id]
        db.commit()


# ── 1. a watcher turned RED: exactly one message, with the six things ────────────────────────────────────────

def test_a_red_watcher_is_told_once_with_watcher_component_reason_times_service_and_action(w):
    prime(w)
    reason = "reporting but NOT TRADING: user 14 (MT5 70000294) MT5 NOT RUNNING (heartbeat 1m fresh)"
    w.db.add(Incident(public_id="INC-9294", check_name="heartbeats", service="executor", status="OPEN",
                      severity="HIGH", title="heartbeat fresh, executor down", detected_at=T0 - timedelta(days=13)))
    w.db.commit()
    with one_reporter(w.db, "70000294", T0 - timedelta(seconds=18)):
        out = step(w, T0, heartbeats=("RED", reason), candle_freshness="GREEN")
    assert out["opened"] == 1 and out["queued"] == 1 and out["delivery"] == {"SENT": 1}
    assert len(w.tg.calls) == 1, "one RED watcher, one admin: one message"
    call = w.tg.calls[0]
    assert (call["method"], call["chat"], call["token"]) == ("sendMessage", CHAT, TOKEN), "the admin's OWN bot and chat"
    assert call["payload"]["parse_mode"] == "HTML" and call["payload"]["disable_web_page_preview"] is True
    what, _probe, action = W.COMPONENTS["heartbeats"]
    assert call["text"].split("\n") == [
        "🔴 <b>RED — heartbeats</b>",
        f"Component: {what}",
        f"Reason: {reason}",
        "Detected: 2026-12-23 00:41 UTC · 01:41 CET",
        "Incident: INC-9294, open 13 d",
        "Still running: MT5 70000294 reporter heartbeat 18 s ago",
        f"What to do: {action}",
        "Occurrence: 1st RED episode of this watcher in 7 days",
        f"Page: {PAGE}"]
    (a,) = alerts(w.db)
    assert (a.watcher, a.state, a.incident_public_id, a.last_status) == ("heartbeats", "OPEN", "INC-9294", "RED")
    assert W._aw(a.opened_at) == T0 and a.detail_at_open == reason
    (m,) = messages(w.db)
    assert (m.kind, m.state, m.attempts, m.user_id, m.alert_id, m.last_error) == ("OPEN", "SENT", 1, w.admin.id, a.id, "")
    assert W._aw(m.sent_at) == T0
    notes = w.db.query(Notification).filter_by(user_id=w.admin.id, title="🔴 RED — heartbeats").all()
    assert len(notes) == 1 and notes[0].type == "system", "one in-app row beside the Telegram message"


def test_summer_time_a_watcher_without_an_incident_and_a_silent_reporter(w):
    prime(w, SUMMER - MIN)
    with one_reporter(w.db, "70000294", SUMMER - timedelta(minutes=14)):
        step(w, SUMMER, trade_links=("RED", "2 of 9 linked trade(s) are joined to a signal of ANOTHER instrument"),
             identity_flapping=("RED", "FLAPPING on 1 row(s)"))
    by = {t.split("\n")[0]: t for t in w.tg.texts}
    links, flap = by["🔴 <b>RED — trade_links</b>"], by["🔴 <b>RED — identity_flapping</b>"]
    assert "Detected: 2026-07-01 00:41 UTC · 02:41 CEST" in links, "the same instant in summer is two hours ahead"
    assert "Incident: none (this watcher opens no incident)" in links
    assert "Still running: not a service: this watcher counts stored rows · sweeper: yes (it sent this)" in links
    assert "Still running: MT5 70000294 reporter SILENT 14 min" in flap, "an old heartbeat is said as silence, with its age"
    assert all(f"Page: {PAGE}" in t for t in w.tg.texts)


@pytest.mark.parametrize("at,zone,said", [
    (T0, "Europe/Berlin", "2026-12-23 00:41 UTC · 01:41 CET"),
    (SUMMER, "Europe/Berlin", "2026-07-01 00:41 UTC · 02:41 CEST"),
    (datetime(2026, 12, 23, 23, 30, tzinfo=timezone.utc), "Europe/Berlin", "2026-12-23 23:30 UTC · 00:30 CET on 24 Dec"),
    (T0, "Asia/Dhaka", "2026-12-23 00:41 UTC · 06:41 UTC+06"),
    (T0, "UTC", "2026-12-23 00:41 UTC"),
    (T0, "", "2026-12-23 00:41 UTC"),
    (T0, "Mars/Olympus_Mons", "2026-12-23 00:41 UTC · local time: NOT KNOWN (zone name not recognised)"),
    (T0, "../../etc/passwd", "2026-12-23 00:41 UTC · local time: NOT KNOWN (zone name not recognised)"),
    (T0.replace(tzinfo=None), "Europe/Berlin", "2026-12-23 00:41 UTC · 01:41 CET"),      # sqlite hands stamps back naive
])
def test_the_stamp_is_utc_and_local_with_the_zones_abbreviation_never_a_city(at, zone, said):
    assert W.stamp(at, zone) == said
    assert "Berlin" not in said and "Dhaka" not in said


def test_the_local_time_is_the_recipients_own_zone_when_the_profile_has_one(w):
    prime(w)
    w.admin.timezone = "Asia/Dhaka"
    w.db.commit()
    step(w, T0, payload_contract=("RED", "3 malformed"))
    assert "Detected: 2026-12-23 00:41 UTC · 06:41 UTC+06" in w.tg.texts[0]
    w.admin.timezone = "Not/AZone"
    w.db.commit()
    step(w, T0 + MIN, payload_contract="RED", signal_volume=("RED", "0 today vs 40.0/day baseline"))
    assert "Detected: 2026-12-23 00:42 UTC · local time: NOT KNOWN (zone name not recognised)" in w.tg.texts[1]


def test_what_the_platform_cannot_see_is_said_as_not_known_and_no_health_endpoint_is_asked(w, monkeypatch):
    def no_network(*a, **k):
        raise AssertionError("an alert asked the network whether something is running")

    for name in ("get", "post", "request", "head"):
        monkeypatch.setattr(httpx, name, no_network)
    for probe in (W.SWEEPER, W.REPORTER, W.CANDLES, W.SIGNALS, W.BIAS, W.WITNESS, W.HOST, W.BRAIN, W.ROWS, "new-kind"):
        line = W.still_running(w.db, probe, T0)
        assert line and "\n" not in line
    assert W.still_running(w.db, W.HOST, T0).startswith("NOT KNOWN from the platform")
    assert W.still_running(w.db, W.BRAIN, T0).startswith("NOT KNOWN from the platform")
    assert W.still_running(w.db, W.WITNESS, T0).startswith("the Windows task: NOT KNOWN from the platform")
    assert W.still_running(w.db, "new-kind", T0) == "NOT KNOWN from the platform"
    assert W.still_running(w.db, W.SWEEPER, T0) == "sweeper: yes (it sent this)"


# ── 2. the same RED is told once; a reminder after the interval; acknowledged = no reminder ──────────────────

def test_the_same_red_over_many_passes_is_one_message_and_a_changed_detail_is_not_a_change(w):
    prime(w)
    for i in range(40):
        step(w, T0 + i * MIN, news_feed_age=("RED", f"calendar last posted {181 + i} min ago (limit 180)"))
    assert len(w.tg.calls) == 1, "forty RED reads with forty different details: one message"
    (a,) = alerts(w.db)
    assert a.state == "OPEN" and a.reminders == 0 and "220 min ago" in a.last_detail, "the newest detail is kept, not sent"
    assert len(messages(w.db)) == 1


def test_a_reminder_exactly_once_after_the_interval_and_again_after_the_next(w):
    prime(w)
    red = dict(mt5_outside_witness=("RED", "DIFFERENCES FOUND: 27 of 310 series differ"))
    step(w, T0, **red)
    step(w, T0 + 23 * HOUR + 59 * MIN, **red)
    assert len(w.tg.calls) == 1, "not before the interval"
    step(w, T0 + 24 * HOUR, **red)
    assert len(w.tg.calls) == 2
    first = w.tg.texts[1]
    assert first.startswith("🔴 <b>STILL RED — mt5_outside_witness (1 d)</b>\n")
    assert "Reason now: DIFFERENCES FOUND: 27 of 310 series differ" in first and "Reminder 1. The next one in 24 h" in first
    assert "Detected: 2026-12-23 00:41 UTC · 01:41 CET" in first and f"Page: {PAGE}" in first
    for extra in (1, 2, 600):
        step(w, T0 + 24 * HOUR + extra * MIN, **red)
    assert len(w.tg.calls) == 2, "once per interval, not once per sweep"
    step(w, T0 + 48 * HOUR + 4 * HOUR, **red)
    assert len(w.tg.calls) == 3 and w.tg.texts[2].startswith("🔴 <b>STILL RED — mt5_outside_witness (2 d 4 h)</b>\n")
    assert "Reminder 2." in w.tg.texts[2]
    (a,) = alerts(w.db)
    assert a.reminders == 2 and [m.kind for m in messages(w.db)] == ["OPEN", "REMINDER", "REMINDER"]


def test_the_reminder_interval_is_the_setting(w, monkeypatch):
    prime(w)
    monkeypatch.setattr(w.cfg, "alert_remind_hours", 6.0)
    step(w, T0, bias_coverage="RED")
    step(w, T0 + 6 * HOUR, bias_coverage="RED")
    assert len(w.tg.calls) == 2 and "The next one in 6 h" in w.tg.texts[1]


def test_an_acknowledged_alert_gets_no_reminder_and_its_recovery_is_still_told(w):
    prime(w)
    step(w, T0, bias_coverage="RED")
    (a,) = alerts(w.db)
    assert W.acknowledge(w.db, a.id, w.admin, now=T0 + HOUR) is not None
    w.db.commit()
    for h in (24, 48, 72):
        step(w, T0 + h * HOUR, bias_coverage="RED")
    assert len(w.tg.calls) == 1, "acknowledged: reminders stop"
    step(w, T0 + 73 * HOUR, bias_coverage="GREEN")
    step(w, T0 + 73 * HOUR + MIN, bias_coverage="GREEN")
    assert len(w.tg.calls) == 2 and w.tg.texts[1].startswith("🟢 <b>RECOVERED — bias_coverage</b>")
    step(w, T0 + 80 * HOUR, bias_coverage="RED")
    (old, new) = alerts(w.db)
    assert new.acked_at is None and len(w.tg.calls) == 3, "the acknowledgement was for that episode only"
    assert "Occurrence: 2nd RED episode of this watcher in 7 days" in w.tg.texts[2]


# ── 3. recovery ──────────────────────────────────────────────────────────────────────────────────────────────

def test_recovery_is_told_on_the_second_green_read_not_the_first(w):
    prime(w)
    w.db.add(Incident(public_id="INC-9295", check_name="candle_freshness", service="feed", status="OPEN",
                      severity="HIGH", title="feed dead", detected_at=T0))
    w.db.commit()
    step(w, T0, candle_freshness=("RED", "dead: GOLD 260m"))
    step(w, T0 + 3 * HOUR + 11 * MIN, candle_freshness=("GREEN", "31 symbols fresh"))
    assert len(w.tg.calls) == 1, "one GREEN read is not a recovery yet"
    (a,) = alerts(w.db)
    assert (a.state, a.clear_streak) == ("OPEN", 1)
    inc = w.db.query(Incident).filter_by(public_id="INC-9295").one()
    inc.status = "RESOLVED"                                   # what `run_checks` does on GREEN
    w.db.commit()
    out = step(w, T0 + 3 * HOUR + 12 * MIN, candle_freshness=("GREEN", "31 symbols fresh"))
    assert out["recovered"] == 1 and len(w.tg.calls) == 2
    assert w.tg.texts[1].split("\n") == [
        "🟢 <b>RECOVERED — candle_freshness</b>",
        "RED → GREEN after 3 h 12 min",
        f"Component: {W.COMPONENTS['candle_freshness'][0]}",
        "The watcher says now: 31 symbols fresh",
        "Was RED since: 2026-12-23 00:41 UTC · 01:41 CET",
        "Seen not RED on 2 checks in a row, the second at: 2026-12-23 03:53 UTC · 04:53 CET",
        "Incident: INC-9295 is now RESOLVED",
        f"Page: {PAGE}"]
    (a,) = alerts(w.db)
    assert (a.state, a.recovered_to) == ("RECOVERED", "GREEN") and W._aw(a.recovered_at) == T0 + 3 * HOUR + 12 * MIN
    for i in range(5):
        step(w, T0 + 4 * HOUR + i * MIN, candle_freshness="GREEN")
    assert len(w.tg.calls) == 2, "recovered once"


def test_red_green_red_inside_the_streak_is_neither_a_recovery_nor_a_new_alert(w):
    prime(w)
    for i, colour in enumerate(["RED", "GREEN", "RED", "GREEN", "RED", "AMBER", "RED"]):
        step(w, T0 + i * MIN, signal_volume=colour)
    assert len(w.tg.calls) == 1 and len(alerts(w.db)) == 1, "one flapping minute sends nothing"
    assert alerts(w.db)[0].clear_streak == 0
    step(w, T0 + 10 * MIN, signal_volume="GREEN")
    step(w, T0 + 11 * MIN, signal_volume="GREEN")
    assert [t.split("\n")[0] for t in w.tg.texts] == ["🔴 <b>RED — signal_volume</b>", "🟢 <b>RECOVERED — signal_volume</b>"]


def test_red_to_amber_says_no_longer_red_and_not_healthy_yet(w):
    prime(w)
    step(w, T0, news_feed_age="RED")
    step(w, T0 + 40 * MIN, news_feed_age=("AMBER", "calendar last posted 95 min ago"))
    step(w, T0 + 41 * MIN, news_feed_age=("AMBER", "calendar last posted 96 min ago"))
    text = w.tg.texts[1]
    assert text.startswith("🟡 <b>NO LONGER RED — news_feed_age</b>\n"
                           "NO LONGER RED: now AMBER — not healthy yet (RED → AMBER after 41 min)\n")
    assert "RECOVERED" not in text and "🟢" not in text
    assert alerts(w.db)[0].recovered_to == "AMBER"
    step(w, T0 + 42 * MIN, news_feed_age="GREEN")
    assert len(w.tg.calls) == 2, "the episode is closed: AMBER to GREEN is not told"


def test_unknown_is_not_a_recovery_one_change_message_and_the_alert_stays_open(w):
    prime(w)
    step(w, T0, heartbeats="RED")
    for i in range(1, 6):
        step(w, T0 + i * MIN, heartbeats=("UNKNOWN", "no reporter is currently posting a VPS heartbeat"))
    assert len(w.tg.calls) == 2, "five UNKNOWN reads: one message"
    text = w.tg.texts[1]
    assert text.startswith("⚪ <b>CAN NO LONGER SEE — heartbeats</b>\n")
    assert "This is NOT a recovery, and the alert stays open." in text
    assert "The watcher says: no reporter is currently posting a VPS heartbeat" in text
    (a,) = alerts(w.db)
    assert (a.state, a.last_status, a.unknown_told, a.clear_streak) == ("OPEN", "UNKNOWN", True, 0)
    assert [m.kind for m in messages(w.db)] == ["OPEN", "CHANGE"]
    step(w, T0 + 10 * MIN, heartbeats="GREEN")
    step(w, T0 + 11 * MIN, heartbeats="UNKNOWN")              # UNKNOWN between two GREEN reads resets the count
    step(w, T0 + 12 * MIN, heartbeats="GREEN")
    assert alerts(w.db)[0].state == "OPEN" and len(w.tg.calls) == 2
    step(w, T0 + 13 * MIN, heartbeats="GREEN")
    assert alerts(w.db)[0].state == "RECOVERED" and w.tg.texts[2].startswith("🟢 <b>RECOVERED — heartbeats</b>")


def test_a_watcher_that_stopped_running_is_not_read_as_red_or_as_recovered(w):
    prime(w)
    step(w, T0, fallback_id="RED")
    later = T0 + timedelta(seconds=W.WATCHER_SILENT_S + 60)
    out = W.process(w.db, now=later)                          # the alert step runs; no watcher has written since T0
    assert out.get("recovered") is None and len(w.tg.calls) == 2
    assert w.tg.texts[1].startswith("⚪ <b>CAN NO LONGER SEE — fallback_id</b>")
    assert "this watcher has not run for 16 min; its last word was RED" in w.tg.texts[1]
    assert alerts(w.db)[0].state == "OPEN"
    # … and a row nobody rewrites is not a NEW alert either: its RED is not a reading
    w.db.add(EngineeringCheck(name="retired_watcher", status="RED", detail="left over", last_run_at=T0 - timedelta(days=30)))
    w.db.commit()
    W.process(w.db, now=later + MIN)
    assert [a.watcher for a in alerts(w.db)] == ["fallback_id"] and len(w.tg.calls) == 2


def test_the_first_evaluation_ever_says_the_watcher_was_already_red(w):
    out = step(w, T0, mt5_outside_witness=("RED", "DIFFERENCES FOUND"))
    assert out["opened"] == 1
    assert w.tg.texts[0].split("\n")[1].startswith("Already RED when alerts were switched on: this is the first evaluation")
    step(w, T0 + MIN, mt5_outside_witness="RED", trade_links="RED")
    assert "Already RED" not in w.tg.texts[1], "a RED that begins later is a RED that began then"


def test_a_red_nobody_could_be_told_is_told_when_a_recipient_appears_and_reminded_from_then(w):
    prime(w)
    w.tgrow.verified = False
    w.db.commit()
    step(w, T0, signal_volume=("RED", "0 today"))
    assert w.tg.calls == [] and alerts(w.db)[0].state == "OPEN" and messages(w.db) == []
    w.tgrow.verified = True
    w.db.commit()
    step(w, T0 + 30 * HOUR, signal_volume=("RED", "0 today"))
    assert len(w.tg.calls) == 1
    assert "RED since 2026-12-23 00:41 UTC: nobody could be told then (no recipient)." in w.tg.texts[0]
    assert "Detected: 2026-12-23 00:41 UTC · 01:41 CET" in w.tg.texts[0]
    step(w, T0 + 30 * HOUR + MIN, signal_volume=("RED", "0 today"))
    assert len(w.tg.calls) == 1, "told a minute ago: the reminder interval runs from the telling"
    step(w, T0 + 54 * HOUR, signal_volume=("RED", "0 today"))
    assert len(w.tg.calls) == 2 and w.tg.texts[1].startswith("🔴 <b>STILL RED — signal_volume")


# ── 4. Telegram does not deliver ─────────────────────────────────────────────────────────────────────────────

def _no_secret(texts):
    for t in texts:
        assert TOKEN not in t and TOKEN.split(":")[1] not in t and CHAT not in t, t


def test_a_refused_send_is_retried_with_the_backoff_and_failed_at_max_tries(w, caplog):
    prime(w)
    w.tg.default = refused(403)
    seen = []                                                 # (minute, calls so far) at each pass
    with caplog.at_level(logging.DEBUG):
        for half_min in range(0, 80):
            at = T0 + half_min * timedelta(seconds=30)
            step(w, at, heartbeats=("RED", "stale: user 14 2h"))
            seen.append((half_min / 2, len([c for c in w.tg.calls if "RED — heartbeats" in c["text"]])))
    first_seen = {}
    for minute, n in seen:
        first_seen.setdefault(n, minute)
    assert first_seen == {1: 0, 2: 1, 3: 3, 4: 7, 5: 15}, "tries at +0, +1, +3, +7, +15 min: a backoff of 1, 2, 4, 8"
    assert W.MAX_TRIES == 5 and max(n for _, n in seen) == W.MAX_TRIES, "never more than MAX_TRIES sends"
    m = messages(w.db, kind="OPEN", alert_id=alerts(w.db, watcher="heartbeats")[0].id)[0]
    assert (m.state, m.attempts, m.sent_at) == ("FAILED", 5, None)
    assert m.last_error == "HTTP 403 · e-mail fallback: not configured"
    said = [r.getMessage() for r in caplog.records if r.name == "brotherbot.alerts"]
    assert sum("not delivered (try" in s and "HTTP 403" in s for s in said) >= 4
    assert any(f"alert message {m.id} (OPEN) FAILED after 5 send(s): HTTP 403" in s for s in said)
    assert all(r.levelno >= logging.WARNING for r in caplog.records if r.name == "brotherbot.alerts")
    _no_secret([r.getMessage() for r in caplog.records] + [x.last_error for x in messages(w.db)])


def test_a_send_that_works_on_the_third_try_is_sent_once(w):
    prime(w)
    w.tg.plan = [refused(429), refused(502)]
    step(w, T0, heartbeats="RED")
    step(w, T0 + MIN, heartbeats="RED")
    step(w, T0 + 3 * MIN, heartbeats="RED")
    for i in range(4, 30):
        step(w, T0 + i * MIN, heartbeats="RED")
    (m,) = messages(w.db)
    assert (m.state, m.attempts, m.last_error) == ("SENT", 3, "") and len(w.tg.calls) == 3
    assert not any(c["text"].startswith(W.REPEAT_LINE) for c in w.tg.calls), "a refused send did not arrive: no repeat warning"


def test_a_connect_failure_never_left_so_it_is_retried_like_a_refusal(w):
    prime(w)
    w.tg.plan = [no_answer("ConnectError"), no_answer("ConnectTimeout")]
    step(w, T0, heartbeats="RED")
    (m,) = messages(w.db)
    assert (m.state, m.attempts, m.last_error) == ("PENDING", 1, "no answer (ConnectError)")
    step(w, T0 + MIN, heartbeats="RED")
    assert messages(w.db)[0].state == "PENDING" and messages(w.db)[0].last_error == "no answer (ConnectTimeout)"
    step(w, T0 + 3 * MIN, heartbeats="RED")
    (m,) = messages(w.db)
    assert (m.state, m.attempts) == ("SENT", 3) and not w.tg.texts[2].startswith(W.REPEAT_LINE)


def test_no_answer_after_the_request_left_is_uncertain_and_repeated_exactly_once(w, caplog):
    prime(w)
    w.tg.plan = [no_answer("ReadTimeout")]
    with caplog.at_level(logging.DEBUG):
        step(w, T0, heartbeats="RED")
        (m,) = messages(w.db)
        assert (m.state, m.attempts, m.last_error) == ("UNCERTAIN", 1, "no answer (ReadTimeout)")
        step(w, T0 + timedelta(seconds=30), heartbeats="RED")
        assert len(w.tg.calls) == 1, "not before a minute"
        step(w, T0 + MIN, heartbeats="RED")
        for i in range(2, 30):
            step(w, T0 + i * MIN, heartbeats="RED")
    assert len(w.tg.calls) == 2, "exactly one repeat"
    assert w.tg.texts[1] == W.REPEAT_LINE + "\n" + w.tg.texts[0]
    assert w.tg.texts[1].startswith("⚠️ POSSIBLE REPEAT — the first send got no answer\n🔴 <b>RED — heartbeats</b>")
    (m,) = messages(w.db)
    assert (m.state, m.attempts, m.last_error) == ("SENT", 2, "repeat sent after: no answer (ReadTimeout)")
    assert any("it may have arrived; ONE repeat follows" in r.getMessage() for r in caplog.records)
    _no_secret([r.getMessage() for r in caplog.records])


@pytest.mark.parametrize("second", [no_answer("ReadTimeout"), refused(400), no_answer("ConnectError")])
def test_when_the_one_repeat_also_fails_the_message_is_failed_after_two_sends(w, second):
    prime(w)
    w.tg.plan = [no_answer("ReadTimeout"), second]
    w.tg.default = refused(500)
    for i in range(0, 30):
        step(w, T0 + i * MIN, bias_coverage="RED")
    ours = [c for c in w.tg.calls if "RED — bias_coverage" in c["text"]]
    assert len(ours) == 2, "the first send and its one repeat: never a third"
    m = messages(w.db, kind="OPEN")[0]
    assert (m.state, m.attempts) == ("FAILED", 2) and "also after the one repeat" in m.last_error


def test_through_the_real_telegram_call_a_read_timeout_is_one_request_and_a_connect_error_is_never_a_repeat(w, monkeypatch, caplog):
    """Only `httpx.post` is replaced here: `notify.telegram_call` runs as on the box."""
    prime(w)
    monkeypatch.setattr(notify, "telegram_call", REAL_TELEGRAM_CALL)
    posts, plan = [], [httpx.ReadTimeout("read timed out")]

    def fake_post(url, json=None, timeout=None, **kw):
        assert url == f"https://api.telegram.org/bot{TOKEN}/sendMessage"
        posts.append(json["text"])
        answer = plan.pop(0) if plan else None
        if isinstance(answer, Exception):
            raise answer
        return SimpleNamespace(status_code=200, json=lambda: {"ok": True, "result": {"message_id": 7}})

    monkeypatch.setattr(httpx, "post", fake_post)
    with caplog.at_level(logging.DEBUG):
        step(w, T0, heartbeats="RED")
        assert len(posts) == 1 and messages(w.db)[0].state == "UNCERTAIN", "a read timeout is not sent again blindly (5.224)"
        step(w, T0 + MIN, heartbeats="RED")
        assert len(posts) == 2 and posts[1].startswith(W.REPEAT_LINE) and messages(w.db)[0].state == "SENT"
        plan += [httpx.ConnectError("no route"), httpx.ConnectError("no route")]
        step(w, T0 + 2 * MIN, heartbeats="RED", trade_links="RED")
        m = messages(w.db, kind="OPEN")[-1]
        assert (m.state, m.attempts, m.last_error) == ("PENDING", 1, "no answer (ConnectError)")
        step(w, T0 + 3 * MIN, heartbeats="RED", trade_links="RED")
    m = messages(w.db, kind="OPEN")[-1]
    assert m.state == "SENT" and not posts[-1].startswith(W.REPEAT_LINE)
    _no_secret([r.getMessage() for r in caplog.records])


def test_a_failing_send_never_raises_out_of_the_alert_step_and_leaks_nothing(w, caplog):
    prime(w)
    w.tg.default = RuntimeError(f"boom https://api.telegram.org/bot{TOKEN}/sendMessage chat {CHAT}")
    with caplog.at_level(logging.DEBUG):
        out = step(w, T0, heartbeats="RED", trade_links="RED")
    assert out["opened"] == 2 and "fault" not in out, out
    assert {m.state for m in messages(w.db)} == {"UNCERTAIN"}
    assert {m.last_error for m in messages(w.db)} == {"no answer (RuntimeError)"}
    _no_secret([r.getMessage() for r in caplog.records] + [str(r.exc_info) for r in caplog.records])
    # a token that cannot be decrypted is a failure with a class, not an exception and not a quote of the value
    w.tg.default = OK
    w.tgrow.bot_token_enc = "not-a-ciphertext"
    w.db.commit()
    out = step(w, T0 + 2 * MIN, heartbeats="RED", trade_links="RED", bias_coverage="RED")
    assert "fault" not in out
    assert messages(w.db, kind="OPEN")[-1].last_error == "token undecryptable"


def test_at_most_four_sends_in_one_pass(w):
    prime(w)
    reds = {n: "RED" for n in ("heartbeats", "trade_links", "bias_coverage")}
    step(w, T0, **reds)
    assert len(w.tg.calls) == 3
    w.tg.calls.clear()
    for a in alerts(w.db):                                    # six more messages become due at once
        for kind in ("REMINDER", "REMINDER"):
            w.db.add(AlertMessage(alert_id=a.id, kind=kind, user_id=w.admin.id, text=f"x {a.watcher}", created_at=T0,
                                  state="PENDING", attempts=0, next_try_at=T0))
    w.db.commit()
    step(w, T0 + MIN, **reds)
    assert len(w.tg.calls) == W.MAX_SENDS_PER_PASS == 4, "the sweep must not stall on a queue"
    step(w, T0 + 2 * MIN, **reds)
    assert len(w.tg.calls) == 6 and all(c["timeout"] == W.SEND_TIMEOUT_S for c in w.tg.calls)


def test_a_fault_inside_the_evaluation_does_not_raise_and_is_reported_red(w, monkeypatch):
    prime(w)

    def boom(*a, **k):
        raise KeyError("evaluation broke")

    monkeypatch.setattr(W, "evaluate", boom)
    out = W.process(w.db, now=T0)
    assert out["fault"] == "evaluate: KeyError"
    st = W.state(w.db)
    assert st["fault"] == "evaluate: KeyError" and st["at"] == T0, "the step still reports, and says it failed"
    status, detail, specs = W.check_alert_delivery(w.db, now=T0 + MIN, started_at=real_time.time() - 86400)
    assert status == "RED" and "the alert step FAILED inside its last pass (evaluate: KeyError)" in detail and specs == []


def test_the_sweep_survives_an_alert_step_that_raises_and_says_what_was_queued(w, monkeypatch, caplog):
    from app.services import sweeper

    monkeypatch.setattr(w.cfg, "news_pull_in_app", False)    # this file starts no headline fetch

    def boom(db, now=None):
        raise RuntimeError("the alert step broke")

    monkeypatch.setattr(W, "process", boom)
    with caplog.at_level(logging.ERROR, logger="brotherbot.sweeper"):
        result = sweeper.run_sweep(w.db)
    assert isinstance(result, dict) and "alerts" not in result and "news_pull" in result, "every later stage still ran"
    assert any(r.getMessage() == "alert step failed" for r in caplog.records)
    monkeypatch.setattr(W, "process", lambda db, now=None: {"evaluated": 20})
    assert "alerts" not in sweeper.run_sweep(w.db), "nothing queued, nothing failed: nothing in the sweep's line"
    monkeypatch.setattr(W, "process", lambda db, now=None: {"evaluated": 20, "opened": 1, "queued": 1, "delivery": {"SENT": 1}})
    assert sweeper.run_sweep(w.db)["alerts"] == "opened 1 · queued 1 · sent 1"
    monkeypatch.setattr(W, "process", lambda db, now=None: {"evaluated": 20, "delivery": {"FAILED": 1}})
    assert sweeper.run_sweep(w.db)["alerts"] == "failed 1"


def test_the_sweep_runs_the_real_alert_step_after_the_watchers(w, monkeypatch):
    """The real step inside a real sweep: a watcher made RED for the sweep is told by the same sweep."""
    from app.services import engineering, sweeper

    monkeypatch.setattr(w.cfg, "news_pull_in_app", False)
    monkeypatch.setitem(engineering.CHECKS, "fallback_id", lambda db: ("RED", "88% joined by guess (22/25)", []))
    for name in list(engineering.CHECKS):
        if name != "fallback_id":
            monkeypatch.setitem(engineering.CHECKS, name, lambda db: ("GREEN", "fine", []))
    result = sweeper.run_sweep(w.db)
    assert result["engineering"] == "fallback_id"
    assert "opened 1" in result["alerts"] and "queued 1" in result["alerts"]
    ours = [t for t in w.tg.texts if t.startswith("🔴 <b>RED — fallback_id</b>")]
    assert len(ours) == 1 and "Reason: 88% joined by guess (22/25)" in ours[0]
    assert W.state(w.db)["evaluated"] == len(engineering.CHECKS)


def test_a_failed_message_gets_one_email_to_that_admin_when_a_mail_route_exists(w, monkeypatch):
    from app.services import mailer

    prime(w)
    mails, answer = [], {"ok": True}
    monkeypatch.setattr(mailer, "active_route", lambda: {"provider": "smtp", "source": "test"})
    monkeypatch.setattr(mailer, "send_email", lambda to, subject, body: mails.append((to, subject, body)) or answer["ok"])
    w.admin.email = w.admin.email or "admin294@platform.example"
    w.db.commit()
    w.tg.default = refused(403)
    for i in range(0, 17):
        step(w, T0 + i * MIN, heartbeats=("RED", "stale: user 14 <2h> & more"))
    (m,) = messages(w.db)
    assert m.state == "FAILED" and m.last_error == "HTTP 403 · e-mail fallback: sent"
    assert len(mails) == 1, "one e-mail for one failed message, not one per try"
    to, subject, body = mails[0]
    assert to == w.admin.email and subject == "SignalMesh alert NOT delivered by Telegram — 🔴 RED — heartbeats"
    assert "Reason: stale: user 14 <2h> & more" in body and "<b>" not in body and "&lt;" not in body, "plain text in the mail"
    assert "could not be delivered after 5 tries" in body and PAGE in body
    _no_secret([subject, body])
    answer["ok"] = False                                      # the mail route refuses too: said, not hidden
    for i in range(20, 37):
        step(w, T0 + i * MIN, heartbeats="RED", trade_links="RED")
    assert messages(w.db)[-1].last_error == "HTTP 403 · e-mail fallback: failed" and len(mails) == 2
    r = W.send_test(w.db, w.admin, now=T0 + HOUR)             # a TEST that fails is not mailed
    for i in range(61, 80):
        W.deliver(w.db, T0 + i * MIN)
    assert messages(w.db, kind="TEST")[0].state == "FAILED" and len(mails) == 2 and r["state"] == "PENDING"


# ── 5. the alert layer watches itself ────────────────────────────────────────────────────────────────────────

LONG_UP = dict(started_at=real_time.time() - 86400)


def test_healthy_is_green_and_says_its_counts(w):
    prime(w)
    step(w, T0, heartbeats="RED")
    status, detail, specs = W.check_alert_delivery(w.db, now=T0 + timedelta(seconds=58), **LONG_UP)
    assert (status, specs) == ("GREEN", [])
    assert detail == "1 recipient(s) · alert step ran 58 s ago · 24 h: 1 sent, 0 failed, 0 pending · open alerts 1"


def test_no_recipient_is_red(w):
    prime(w)
    w.tgrow.verified = False
    w.db.commit()
    step(w, T0, sweep_cadence="GREEN")
    status, detail, _ = W.check_alert_delivery(w.db, now=T0 + MIN, **LONG_UP)
    assert status == "RED" and "NO RECIPIENT" in detail and "none has a verified Telegram bot" in detail
    assert "0 recipient(s)" in detail
    w.tgrow.verified, w.tgrow.chat_id = True, ""              # a verified bot with no chat id reaches nobody
    w.db.commit()
    assert W.check_alert_delivery(w.db, now=T0 + MIN, **LONG_UP)[0] == "RED"
    w.tgrow.chat_id = CHAT
    w.admin.is_suspended = True                               # an admin who may not open the platform is not told
    w.db.commit()
    assert W.check_alert_delivery(w.db, now=T0 + MIN, **LONG_UP)[0] == "RED"
    w.admin.is_suspended = False
    w.db.commit()
    assert W.check_alert_delivery(w.db, now=T0 + MIN, **LONG_UP)[0] == "GREEN"


def test_a_failed_message_of_the_last_24_hours_is_red_and_names_the_watcher(w):
    prime(w)
    w.tg.default = refused(403)
    for i in range(0, 17):
        step(w, T0 + i * MIN, heartbeats="RED")
    assert messages(w.db)[0].state == "FAILED"
    status, detail, _ = W.check_alert_delivery(w.db, now=T0 + 17 * MIN, **LONG_UP)
    assert status == "RED"
    assert "1 message(s) of the last 24 h FAILED — every retry is spent: OPEN for heartbeats (HTTP 403 · e-mail fallback: not configured)" in detail
    assert "24 h: 0 sent, 1 failed, 0 pending" in detail
    _no_secret([detail])


def test_a_silent_or_missing_alert_step_is_red_but_not_while_the_process_is_starting(w):
    young = dict(started_at=real_time.time() - 30)
    status, detail, _ = W.check_alert_delivery(w.db, now=T0, **young)
    assert status == "UNKNOWN" and "the alert step has never reported" in detail and "first pass is still to come" in detail
    status, detail, _ = W.check_alert_delivery(w.db, now=T0, **LONG_UP)
    assert status == "RED" and "THE ALERT STEP IS NOT RUNNING: the alert step has never reported" in detail
    prime(w, T0)
    assert W.check_alert_delivery(w.db, now=T0 + 5 * MIN, **LONG_UP)[0] == "GREEN"
    status, detail, _ = W.check_alert_delivery(w.db, now=T0 + 5 * MIN + timedelta(seconds=1), **LONG_UP)
    assert status == "RED" and "THE ALERT STEP IS NOT RUNNING: the alert step last reported 5 min ago (over 5 min)" in detail
    assert "no Telegram message is sent for any of them" in detail
    status, detail, _ = W.check_alert_delivery(w.db, now=T0 + 6 * MIN, **young)
    assert status == "UNKNOWN", "an update restarts the sweeper: its first pass has not come yet, and that is said"


def test_a_slow_sweep_is_not_read_as_a_dead_alert_step(w):
    prime(w, T0)
    step(w, T0 + 7 * MIN, sweep_cadence="GREEN")              # the sweep itself takes seven minutes a round
    assert W.state(w.db)["interval_s"] == 420.0
    assert W.check_alert_delivery(w.db, now=T0 + 14 * MIN, **LONG_UP)[0] == "GREEN"
    status, detail, _ = W.check_alert_delivery(w.db, now=T0 + 29 * MIN, **LONG_UP)
    assert status == "RED" and "(over 21 min)" in detail, "three of its own intervals, then it is not running"


def test_switched_off_is_red_and_says_exactly_that_and_nothing_is_sent(w, monkeypatch):
    prime(w)
    monkeypatch.setattr(w.cfg, "alerts_enabled", False)
    out = step(w, T0, heartbeats="RED", trade_links="RED")
    assert out == {"enabled": False} and w.tg.calls == [] and alerts(w.db) == [] and messages(w.db) == []
    status, detail, _ = W.check_alert_delivery(w.db, now=T0, **LONG_UP)
    assert status == "RED" and detail.startswith("RED alerts are SWITCHED OFF by config (BB_ALERTS_ENABLED=false)")
    assert "A switched-off alarm is not a healthy one." in detail


def test_a_message_waiting_more_than_five_minutes_or_an_unanswered_send_is_amber(w):
    prime(w)
    w.tg.default = refused(500)
    step(w, T0, heartbeats="RED")
    assert W.check_alert_delivery(w.db, now=T0 + 5 * MIN, **LONG_UP)[0] == "GREEN", "retrying for five minutes is not said yet"
    step(w, T0 + 5 * MIN + timedelta(seconds=30), heartbeats="RED")
    status, detail, _ = W.check_alert_delivery(w.db, now=T0 + 6 * MIN, **LONG_UP)
    assert status == "AMBER" and "1 message(s) waiting for more than 5 min (the oldest 6 min): being retried" in detail
    # an unanswered send: AMBER while it waits for its repeat, and still said after the repeat went out
    w.db.query(AlertMessage).delete()
    w.db.commit()
    w.tg.default, w.tg.plan = OK, [no_answer("ReadTimeout")]
    step(w, T0 + 10 * MIN, heartbeats="RED", trade_links="RED")
    status, detail, _ = W.check_alert_delivery(w.db, now=T0 + 10 * MIN, **LONG_UP)
    assert status == "AMBER" and "1 send(s) of the last 24 h got no answer from Telegram" in detail
    step(w, T0 + 11 * MIN, heartbeats="RED", trade_links="RED")
    assert messages(w.db, kind="OPEN")[0].state == "SENT"
    assert W.check_alert_delivery(w.db, now=T0 + 11 * MIN, **LONG_UP)[0] == "AMBER"
    assert W.check_alert_delivery(w.db, now=T0 + 35 * HOUR, started_at=real_time.time() - 30)[0] == "UNKNOWN"


def test_its_own_alerts_failures_do_not_keep_it_red(w):
    """Telegram is down for a quarter of an hour. The alert for `heartbeats` FAILS, so `alert_delivery` is RED, so
    its OWN alert is queued, and that fails too. A day later the first failure has aged out; the failures of the
    alert about the alert layer are still inside 24 h and must not hold it RED by themselves."""
    from app.services.engineering import run_checks

    prime(w)
    w.tg.default = refused(403)
    for i in range(0, 17):
        step(w, T0 + i * MIN, heartbeats="RED")
    hb = alerts(w.db, watcher="heartbeats")[0]
    assert messages(w.db, alert_id=hb.id)[0].state == "FAILED"
    W.acknowledge(w.db, hb.id, w.admin, now=T0 + 17 * MIN)     # no reminder for heartbeats: nothing new fails for it
    w.db.commit()
    status, detail, _ = W.check_alert_delivery(w.db, now=T0 + 17 * MIN, **LONG_UP)
    assert status == "RED"
    late = T0 + 20 * HOUR
    for i in range(0, 17):                                    # the board says alert_delivery RED; its own alert fails too
        step(w, late + i * MIN, heartbeats="RED", alert_delivery=("RED", detail))
    own = alerts(w.db, watcher=W.NAME)[0]
    assert [m.state for m in messages(w.db, alert_id=own.id)] == ["FAILED"]
    assert "🔴 <b>RED — alert_delivery</b>" in w.tg.texts[-1], "its RED is alerted like any other watcher's"
    still = W.check_alert_delivery(w.db, now=T0 + 23 * HOUR, **LONG_UP)
    assert still[0] == "RED" and "OPEN for heartbeats" in still[1] and "alert_delivery" not in still[1].split("·")[0]
    after = T0 + 24 * HOUR + 30 * MIN                         # the heartbeats failure is now older than 24 h
    put(w.db, after, heartbeats="RED")
    W._write_state(w.db, after, 2, 1, "")
    status, detail, _ = W.check_alert_delivery(w.db, now=after + MIN, **LONG_UP)
    assert status == "GREEN", detail
    assert "0 failed" in detail and "1 failed message(s) about this watcher itself are not counted" in detail
    # the real path writes that verdict on the board, and the board is all it writes
    n_inc = w.db.query(Incident).count()
    out = run_checks(w.db, only=W.NAME)[W.NAME]
    assert out["status"] in ("GREEN", "UNKNOWN", "RED") and "check raised" not in out["detail"]
    assert w.db.query(Incident).count() == n_inc, "report-only: it opens no incident"


# ── 6. a storm is one message ────────────────────────────────────────────────────────────────────────────────

def test_four_watchers_turning_red_at_once_are_one_message_and_each_is_followed_alone(w):
    prime(w)
    reds = {n: ("RED", f"{n} is broken") for n in ("bias_coverage", "candle_freshness", "heartbeats", "news_feed_age")}
    out = step(w, T0, **reds)
    assert out["opened"] == 4 and out["storm"] == 1 and len(w.tg.calls) == 1
    text = w.tg.texts[0]
    assert text.startswith("🔴 <b>RED — 4 watchers at once</b>\nDetected: 2026-12-23 00:41 UTC · 01:41 CET\n")
    for i, name in enumerate(sorted(reds), 1):
        assert f"{i}. <b>{name}</b> — {W.COMPONENTS[name][0]}" in text
        assert f"   Reason: {name} is broken" in text and f"   What to do: {W.COMPONENTS[name][2]}" in text
    assert "One message instead of 4." in text and text.endswith(f"Page: {PAGE}") and len(text) < 4096
    rows = alerts(w.db)
    assert len(rows) == 4 and {a.state for a in rows} == {"OPEN"} and {a.storm_of for a in rows} == {rows[0].id}
    assert [(m.kind, m.state) for m in messages(w.db)] == [("STORM", "SENT")]
    assert w.db.query(Notification).filter_by(user_id=w.admin.id, title="🔴 RED — 4 watchers at once").count() == 1
    for i in range(1, 5):
        step(w, T0 + i * MIN, **reds)
    assert len(w.tg.calls) == 1, "told: no second message, and no OPEN each"
    reds["heartbeats"] = "GREEN"
    step(w, T0 + 10 * MIN, **reds)
    step(w, T0 + 11 * MIN, **reds)
    assert len(w.tg.calls) == 2 and w.tg.texts[1].startswith("🟢 <b>RECOVERED — heartbeats</b>")
    step(w, T0 + 24 * HOUR, **reds)
    heads = sorted(t.split("\n")[0] for t in w.tg.texts[2:])
    assert heads == [f"🔴 <b>STILL RED — {n} (1 d)</b>" for n in ("bias_coverage", "candle_freshness", "news_feed_age")]


def test_three_at_once_are_three_messages_and_alert_delivery_is_never_folded_into_a_storm(w):
    prime(w)
    step(w, T0, bias_coverage="RED", heartbeats="RED", trade_links="RED")
    assert len(w.tg.calls) == 3 and all(t.startswith("🔴 <b>RED — ") and "watchers at once" not in t for t in w.tg.texts)
    w.tg.calls.clear()
    step(w, T0 + MIN, bias_coverage="RED", heartbeats="RED", trade_links="RED", alert_delivery="RED",
         candle_freshness="RED", fallback_id="RED", payload_contract="RED", signal_volume="RED")
    heads = sorted(t.split("\n")[0] for t in w.tg.texts)
    assert heads == ["🔴 <b>RED — 4 watchers at once</b>", "🔴 <b>RED — alert_delivery</b>"]
    own = alerts(w.db, watcher=W.NAME)[0]
    assert own.storm_of is None and [m.kind for m in messages(w.db, alert_id=own.id)] == ["OPEN"]


def test_a_storm_of_twenty_long_reasons_still_fits_in_one_telegram_message(w):
    prime(w)
    reds = {f"watcher_{i:02d}": ("RED", ("& <long> reason " * 80)) for i in range(20)}
    step(w, T0, **reds)
    assert len(w.tg.calls) == 1 and len(w.tg.texts[0]) <= 4096
    assert all(f"watcher_{i:02d}" in w.tg.texts[0] for i in range(20)), "every one is at least named"
    assert set(re.findall(r"<[^>]+>", w.tg.texts[0])) == {"<b>", "</b>"}


# ── 7. the daily message ─────────────────────────────────────────────────────────────────────────────────────

def test_the_daily_message_goes_once_per_utc_day_at_or_after_its_hour(w, monkeypatch):
    monkeypatch.setattr(w.cfg, "alert_daily", True)
    day = datetime(2026, 12, 23, tzinfo=timezone.utc)
    prime(w, day + HOUR)
    board = dict(heartbeats="GREEN", sweep_cadence="GREEN", mt5_outside_witness=("RED", "DIFFERENCES FOUND"),
                 signal_arms="UNKNOWN")
    step(w, day + 2 * HOUR, **board)
    w.tg.calls.clear()
    step(w, day + 5 * HOUR + 59 * MIN, **board)
    assert w.tg.calls == [], "not before its hour"
    out = step(w, day + 6 * HOUR, **board)
    assert out["daily"] == 1 and len(w.tg.calls) == 1
    text = w.tg.texts[0]
    assert text.split("\n")[:4] == [
        "🔴 <b>Daily check — the alert layer is alive</b>",
        "2026-12-23 06:00 UTC · 07:00 CET",
        "Watchers: 2 GREEN · 0 AMBER · 1 RED · 1 UNKNOWN (newest watcher run 0 s ago)",
        "Open RED alerts: 1"]
    assert "• mt5_outside_witness — RED now, opened 4 h ago" in text
    assert "Alert messages in 24 h: 1 sent · 0 failed · 0 waiting" in text, "counted from the outbox, before this message joined it"
    assert "If this message does not come tomorrow, the sweeper or the whole box is down" in text
    for at in (day + 6 * HOUR + MIN, day + 12 * HOUR, day + 23 * HOUR + 59 * MIN):
        step(w, at, **board)
    assert len([t for t in w.tg.texts if "Daily check" in t]) == 1, "once a day"
    step(w, day + timedelta(days=1) + 3 * HOUR, **board)
    assert len([t for t in w.tg.texts if "Daily check" in t]) == 1
    step(w, day + timedelta(days=1) + 6 * HOUR + 5 * MIN, **board)
    assert len([t for t in w.tg.texts if "Daily check" in t]) == 2
    assert [m.kind for m in messages(w.db, kind="DAILY")] == ["DAILY", "DAILY"]


def test_the_daily_message_is_off_by_its_switch_and_follows_its_hour(w, monkeypatch):
    day = datetime(2026, 12, 23, tzinfo=timezone.utc)
    prime(w, day)
    step(w, day + 12 * HOUR, heartbeats="GREEN")
    assert w.tg.calls == [], "BB_ALERT_DAILY=false: none"
    monkeypatch.setattr(w.cfg, "alert_daily", True)
    monkeypatch.setattr(w.cfg, "alert_daily_utc_hour", 15)
    step(w, day + 14 * HOUR, heartbeats="GREEN")
    assert w.tg.calls == []
    step(w, day + 15 * HOUR, heartbeats="GREEN")
    assert len(w.tg.calls) == 1 and w.tg.texts[0].startswith("🟢 <b>Daily check — the alert layer is alive</b>")


def test_the_daily_message_says_when_the_watchers_themselves_stopped(w, monkeypatch):
    monkeypatch.setattr(w.cfg, "alert_daily", True)
    day = datetime(2026, 12, 23, tzinfo=timezone.utc)
    prime(w, day + HOUR)
    W.process(w.db, now=day + 7 * HOUR)                       # no watcher has written a row for six hours
    assert "WATCHERS NOT RUNNING: the newest run was 6 h ago" in w.tg.texts[0]
    assert "Watchers: 0 GREEN · 0 AMBER · 0 RED · 1 UNKNOWN" in w.tg.texts[0], "a row six hours old is not a GREEN"


# ── 8. the existing monitoring is untouched ──────────────────────────────────────────────────────────────────

_PROCESS_STATE = {"sweep_cadence", "snapshot_cadence", "sweeper_memory", "snapshot_writers"}


def _board_words(out: dict) -> dict:
    """Each OTHER watcher's status and its detail with the numbers masked (ages move by themselves between two
    runs). The four watchers that read this process's own threads and memory are compared by name only."""
    return {k: (v["status"], re.sub(r"\d+(?:\.\d+)?", "#", v["detail"])) if k not in _PROCESS_STATE else ("-", "-")
            for k, v in out.items() if k != W.NAME}


def test_the_watchers_say_the_same_with_the_alert_layer_on_running_and_off(w, monkeypatch):
    from app.models.user import utcnow
    from app.services.engineering import CHECKS, run_checks

    monkeypatch.setattr(w.cfg, "alerts_enabled", False)
    off = run_checks(w.db)
    monkeypatch.setattr(w.cfg, "alerts_enabled", True)
    on = run_checks(w.db)
    res = W.process(w.db, now=utcnow())                       # the layer evaluates the real board and delivers
    assert "fault" not in res and res["evaluated"] == len(CHECKS)
    after = run_checks(w.db)
    assert set(off) == set(on) == set(after) == set(CHECKS)
    assert _board_words(off) == _board_words(on) == _board_words(after)
    assert off[W.NAME]["status"] == "RED" and "SWITCHED OFF" in off[W.NAME]["detail"]
    reds = sorted(k for k, v in on.items() if v["status"] == "RED")
    assert sorted(a.watcher for a in alerts(w.db, state="OPEN")) == reds, "every RED row has its episode, and only those"


def _fingerprint(db) -> dict:
    """(row count, highest id) of every table except the alert layer's own two and the notifications."""
    from sqlalchemy import func, select

    out = {}
    for t in Base.metadata.sorted_tables:
        if t.name in ("watcher_alerts", "alert_messages", "notifications", "system_settings") or "id" not in t.c:
            continue
        out[t.name] = tuple(db.execute(select(func.count(), func.max(t.c.id)).select_from(t)).one())
    # a snapshot row may be written at any moment by a compute thread an earlier sweep started: not this layer's
    out["system_settings"] = sorted(k for (k,) in db.query(SystemSetting.key).all() if not k.startswith("snapshot:"))
    return out


def test_the_alert_step_writes_its_own_tables_and_one_state_row_and_nothing_else(w):
    prime(w)
    w.db.add(Incident(public_id="INC-9296", check_name="heartbeats", service="executor", status="OPEN",
                      severity="HIGH", title="t", evidence="e", detected_at=T0))
    w.db.commit()
    inc_before = _dicts(w.db, Incident)
    w.tg.plan = [refused(500), no_answer("ReadTimeout")]
    reds = dict(heartbeats=("RED", "stale"), bias_coverage="RED", trade_links="RED", candle_freshness="RED",
                signal_volume="RED")
    put(w.db, T0, **reds)
    board_before, before = _dicts(w.db, EngineeringCheck), _fingerprint(w.db)
    for i in range(0, 20):                                    # a storm opens, a refusal is retried, a timeout repeated
        W.process(w.db, now=T0 + i * MIN)
        for row in w.db.query(EngineeringCheck).all():        # the watchers keep running; the test stamps their rows
            row.last_run_at = T0 + i * MIN
        w.db.commit()
    W.acknowledge(w.db, alerts(w.db)[0].id, w.admin)
    w.db.commit()
    assert len(w.tg.calls) >= 3
    w.db.expire_all()
    assert _fingerprint(w.db) == before, "no row added to or removed from any other table"
    strip = lambda rows: [{k: v for k, v in r.items() if k != "last_run_at"} for r in rows]
    assert strip(_dicts(w.db, EngineeringCheck)) == strip(board_before), "no watcher's status or detail is changed"
    assert _dicts(w.db, Incident) == inc_before, "no incident is opened, edited or resolved"
    assert w.db.query(SystemSetting).filter(SystemSetting.key.like("watcher-alerts:%")).count() == 1
    assert sorted({m.kind for m in messages(w.db)}) == ["STORM"] and messages(w.db)[0].state == "SENT"


def test_incidents_open_and_resolve_as_before_and_the_alert_follows_them(w, monkeypatch):
    from app.services import engineering

    prime(w)
    verdict = {"now": ("RED", "SILVER 7d", [{"service": "brain", "symbol": "", "title": "bias gap", "evidence": "SILVER 7d"}])}
    monkeypatch.setitem(engineering.CHECKS, "bias_coverage", lambda db: verdict["now"])
    engineering.run_checks(w.db, only="bias_coverage")
    inc = w.db.query(Incident).filter_by(check_name="bias_coverage").one()
    assert (inc.status, inc.severity) == ("OPEN", "HIGH")
    from app.models.user import utcnow

    W.process(w.db, now=utcnow())
    assert f"Incident: {inc.public_id}, open " in w.tg.texts[0]
    assert alerts(w.db)[0].incident_public_id == inc.public_id
    engineering.run_checks(w.db, only="bias_coverage")
    w.db.expire_all()
    assert w.db.query(Incident).filter_by(check_name="bias_coverage").count() == 1, "still one incident, updated"
    verdict["now"] = ("GREEN", "all symbols covered", [])
    for _ in range(2):
        engineering.run_checks(w.db, only="bias_coverage")
        W.process(w.db, now=utcnow())
    w.db.expire_all()
    inc = w.db.query(Incident).filter_by(check_name="bias_coverage").one()
    assert inc.status == "RESOLVED" and inc.resolved_at is not None, "the watcher resolved it, as before"
    assert w.tg.texts[-1].startswith("🟢 <b>RECOVERED — bias_coverage</b>")
    assert f"Incident: {inc.public_id} is now RESOLVED" in w.tg.texts[-1]


def test_the_module_reports_and_notifies_and_imports_nothing_that_trades_restarts_or_reaches_a_box():
    tree = ast.parse(open(W.__file__, encoding="utf-8").read())
    allowed = {"app.config", "app.models.platform", "app.models.user", "app.models.trading", "app.security",
               "app.services", "app.version"}
    stdlib = {"__future__", "html", "json", "logging", "re", "time", "collections", "datetime", "zoneinfo",
              "sqlalchemy", "sqlalchemy.orm"}
    seen, from_trading = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            seen |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            seen.add(node.module)
            if node.module == "app.services":
                assert {a.name for a in node.names} <= {"notify", "mailer"}, "of the services: the two senders only"
            if node.module == "app.models.trading":
                from_trading |= {a.name for a in node.names}
    assert seen <= allowed | stdlib, f"an import the notification layer has no business with: {sorted(seen - allowed - stdlib)}"
    assert from_trading == {"MT5Account", "Candle", "Signal", "MarketBias"}, "each read for the age of its newest row"
    # what the code NAMES and CALLS (its comments and its advice to a person may say `docker compose logs`)
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    for word in ("subprocess", "os", "docker", "httpx", "requests", "socket", "system", "Popen", "popen", "kill",
                 "restart", "run_checks", "_open_or_update", "_resolve_open", "_annotate_open", "engineering",
                 "post", "put", "patch", "urlopen", "Trade", "order_send"):
        assert word not in names, f"the alert layer does not use `{word}`"
    built = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    models = {m.class_.__name__ for m in Base.registry.mappers}
    assert built & models == {"AlertMessage", "WatcherAlert", "Notification", "SystemSetting"}, \
        "the only rows it builds: its own two tables, the in-app notice, its one state row"
    deleted = [n for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr == "delete"]
    assert deleted == [], "it deletes nothing"


def test_engineering_py_gained_one_checks_update_block_and_nothing_else():
    from app.services import engineering

    src = open(engineering.__file__, encoding="utf-8").read()
    lines = src.split("\n")
    mine = [i for i, line in enumerate(lines) if "watcher_alerts" in line or "_ALERT_CHECKS" in line or "alert_delivery" in line]
    block = "\n".join(lines[mine[0]:mine[-1] + 1])
    assert block == (
        "# v5.294 — `alert_delivery` (services/watcher_alerts.py): can a RED watcher's Telegram alert reach an admin, and did\n"
        "# the last ones. Report-only. The alert layer READS this board after `run_checks`; nothing above is changed by it.\n"
        "from app.services.watcher_alerts import CHECKS as _ALERT_CHECKS  # noqa: E402\n"
        "\n"
        "CHECKS.update(_ALERT_CHECKS)"), "the block is contiguous: nothing else in the file names the alert layer"
    assert lines[mine[0] - 1] == "CHECKS.update(_VERSION_CHECKS)" and src.count("CHECKS.update(") == 3
    for fn in (engineering.run_checks, engineering._open_or_update, engineering._resolve_open,
               engineering._annotate_open, engineering.board):
        assert "alert" not in inspect.getsource(fn).lower(), f"{fn.__name__} does not know the alert layer exists"
    assert engineering.CHECKS[W.NAME] is W.check_alert_delivery and list(engineering.CHECKS)[-1] == W.NAME


def test_every_watcher_has_its_own_component_probe_and_advice():
    from app.services.engineering import CHECKS

    assert set(CHECKS) <= set(W.COMPONENTS), f"a watcher without an entry: {sorted(set(CHECKS) - set(W.COMPONENTS))}"
    assert set(W.COMPONENTS) <= set(CHECKS), "an entry for a watcher that does not exist"
    probes = {W.SWEEPER, W.REPORTER, W.CANDLES, W.SIGNALS, W.BIAS, W.WITNESS, W.HOST, W.BRAIN, W.ROWS}
    for name in CHECKS:
        what, probe, action = W.COMPONENTS[name]
        assert W.component(name) != W.GENERIC and probe in probes, name
        assert len(what) > 20 and len(action) > 40 and len(action) < 320, name
        low = action.lower()
        for word in ("we restart", "is restarted automatically", "will restart", "place an order", "close the position",
                     "open a position", "change the lot", "move the stop", "disable the", "password", "token:"):
            assert word not in low, f"{name}: advice is something a person reads and decides, never `{word}`"
    assert len({v[0] for v in W.COMPONENTS.values()}) == len(W.COMPONENTS), "no two watchers share a description"
    assert W.component("a_watcher_from_the_future") == W.GENERIC


def test_the_two_tables_are_new_tables_and_the_schema_guard_counts_them(client):
    from sqlalchemy import inspect as sa_inspect

    from app.database import engine
    from app.services.schema_guard import check_schema

    assert {"watcher_alerts", "alert_messages"} <= set(Base.metadata.tables)
    assert {"watcher_alerts", "alert_messages"} <= set(sa_inspect(engine).get_table_names()), "create_all made them"
    r = check_schema(engine)
    lacking = [x for x in r.get("missing_tables", []) + r.get("missing_columns", []) if "alert" in x]
    assert lacking == [], r
    cols = {c.name for c in WatcherAlert.__table__.columns}
    assert {"watcher", "state", "opened_at", "detail_at_open", "incident_public_id", "last_status", "last_detail",
            "last_seen_at", "clear_streak", "unknown_told", "reminders", "last_reminder_at", "acked_at", "acked_by",
            "recovered_at", "recovered_to"} <= cols
    assert {c.name for c in AlertMessage.__table__.columns} == {
        "id", "alert_id", "kind", "user_id", "text", "created_at", "state", "attempts", "next_try_at", "last_error", "sent_at"}


def test_the_settings_have_the_defaults_and_the_environment_names_written_down(monkeypatch):
    from app.config import Settings

    for name in ("BB_ALERTS_ENABLED", "BB_ALERT_REMIND_H", "BB_ALERT_TZ", "BB_ALERT_DAILY", "BB_ALERT_DAILY_UTC_HOUR"):
        monkeypatch.delenv(name, raising=False)
    s = Settings(_env_file=None)
    assert (s.alerts_enabled, s.alert_remind_hours, s.alert_timezone, s.alert_daily, s.alert_daily_utc_hour) == (
        True, 24.0, "Europe/Berlin", True, 6)
    monkeypatch.setenv("BB_ALERTS_ENABLED", "false")
    monkeypatch.setenv("BB_ALERT_REMIND_H", "6")
    monkeypatch.setenv("BB_ALERT_TZ", "Europe/Warsaw")
    monkeypatch.setenv("BB_ALERT_DAILY", "false")
    monkeypatch.setenv("BB_ALERT_DAILY_UTC_HOUR", "9")
    s = Settings(_env_file=None)
    assert (s.alerts_enabled, s.alert_remind_hours, s.alert_timezone, s.alert_daily, s.alert_daily_utc_hour) == (
        False, 6.0, "Europe/Warsaw", False, 9)
    assert (W.MAX_TRIES, W.CLEAR_STREAK, W.MAX_SENDS_PER_PASS, W.STORM_AT) == (5, 2, 4, 4)


# ── 9. the page ──────────────────────────────────────────────────────────────────────────────────────────────

def _audits(db, action):
    db.expire_all()
    return db.query(AuditLog).filter_by(action=action).order_by(AuditLog.id).all()


def test_the_page_shows_the_panel_with_the_open_alert_and_its_messages(w, admin_client):
    prime(w)
    w.db.add(Incident(public_id="INC-9297", check_name="heartbeats", service="executor", status="OPEN",
                      severity="HIGH", title="t", evidence="e", detected_at=T0))
    w.db.commit()
    step(w, T0, heartbeats=("RED", "stale: user 14 2h"), alert_delivery=("GREEN", "1 recipient(s) · alert step ran 58 s ago"))
    (a,) = alerts(w.db)
    page = admin_client.get("/admin/engineering")
    assert page.status_code == 200
    m = re.search(r'<div id="red-alerts".*?</table>.*?</table>', page.text, re.S)
    assert m, "the panel is on the page, with its two tables"
    panel = m.group(0)
    assert "RED alerts (Telegram)" in panel and 'data-alert-verdict="GREEN"' in panel and 'data-alert-recipients="1"' in panel
    assert "alert_delivery GREEN" in panel and "1 recipient(s) · alert step ran 58 s ago" in panel
    row = re.search(rf'<tr data-alert-row="{a.id}">.*?</tr>', panel, re.S).group(0)
    assert "heartbeats" in row and "2026-12-23 00:41 UTC" in row and "INC-9297" in row
    assert "23 Dec 00:41 UTC" in row and re.search(r"OPEN\s*<span[^>]*>SENT</span>", row), "told at, and the last message's state"
    assert f'action="/admin/engineering/alerts/{a.id}/ack"' in row and "Acknowledge" in row
    assert 'action="/admin/engineering/alerts/test"' in panel
    assert re.search(r"<td>OPEN</td>\s*<td[^>]*>heartbeats</td>\s*<td[^>]*>SENT</td>\s*<td>1 of 5</td>", panel), "the last messages"
    assert CHAT not in page.text and TOKEN not in page.text and TOKEN.split(":")[1] not in page.text, "a count of recipients; no chat id, no token"


def test_the_page_says_nobody_told_when_there_is_no_recipient_and_never_run_before_the_first_check(w, admin_client):
    w.tgrow.verified = False
    w.db.commit()
    step(w, T0, trade_links="RED")
    page = admin_client.get("/admin/engineering")
    assert page.status_code == 200
    assert 'data-alert-verdict="NEVER RUN"' in page.text and 'data-alert-recipients="0"' in page.text
    assert "NOBODY TOLD (no recipient)" in page.text and "No message has been queued yet." in page.text


def test_the_test_button_sends_one_message_to_the_admin_who_pressed_it_and_is_audited(w, admin_client):
    before = len(_audits(w.db, "admin_alert_test"))
    r = admin_client.post("/admin/engineering/alerts/test", follow_redirects=False)
    assert r.status_code == 302
    where = unquote(r.headers["location"])
    assert where.startswith("/admin/engineering?msg=Test message SENT to your Telegram")
    assert len(w.tg.calls) == 1 and (w.tg.calls[0]["chat"], w.tg.calls[0]["token"]) == (CHAT, TOKEN)
    assert w.tg.texts[0].startswith("🧪 <b>TEST — RED-alert delivery</b>\n") and f"Page: {PAGE}" in w.tg.texts[0]
    (m,) = messages(w.db)
    assert (m.kind, m.state, m.attempts, m.user_id, m.alert_id) == ("TEST", "SENT", 1, w.admin.id, None)
    rows = _audits(w.db, "admin_alert_test")
    assert len(rows) == before + 1 and rows[-1].actor == f"admin:{w.admin.id}" and rows[-1].detail == "TEST message: SENT"
    assert admin_client.get(r.headers["location"]).status_code == 200
    W.process(w.db, now=W._aw(m.created_at) + 5 * MIN)
    assert len(w.tg.calls) == 1, "sent: the sweeper does not send it again"


def test_the_test_button_says_the_failure_class_and_the_retry_goes_through_the_outbox(w, admin_client):
    w.tg.plan = [refused(403)]
    r = admin_client.post("/admin/engineering/alerts/test", follow_redirects=False)
    where = unquote(r.headers["location"])
    assert "Test message PENDING: HTTP 403 — it is retried 4 more time(s) by the sweeper" in where
    assert _audits(w.db, "admin_alert_test")[-1].detail.startswith("TEST message: PENDING (HTTP 403")
    (m,) = messages(w.db)
    assert (m.state, m.attempts) == ("PENDING", 1)
    W.process(w.db, now=W._aw(m.next_try_at))
    assert messages(w.db)[0].state == "SENT" and len(w.tg.calls) == 2
    # an admin without a bot is told why nothing was sent, and no row is queued
    w.tgrow.verified = False
    w.db.commit()
    r = admin_client.post("/admin/engineering/alerts/test", follow_redirects=False)
    assert "Test message NOT SENT: this admin account has no verified Telegram bot" in unquote(r.headers["location"])
    assert len(messages(w.db)) == 1 and len(w.tg.calls) == 2


def test_acknowledge_stops_the_reminders_of_that_episode_and_is_audited(w, admin_client):
    prime(w)
    step(w, T0, heartbeats="RED", trade_links="RED")
    hb, links = alerts(w.db, watcher="heartbeats")[0], alerts(w.db, watcher="trade_links")[0]
    before = len(_audits(w.db, "admin_alert_ack"))
    r = admin_client.post(f"/admin/engineering/alerts/{hb.id}/ack", follow_redirects=False)
    assert r.status_code == 302 and "Alert for heartbeats acknowledged" in unquote(r.headers["location"])
    hb = alerts(w.db, watcher="heartbeats")[0]
    assert hb.acked_by == w.admin.id and hb.acked_at is not None and hb.state == "OPEN"
    assert alerts(w.db, watcher="trade_links")[0].acked_at is None, "that episode only"
    rows = _audits(w.db, "admin_alert_ack")
    assert len(rows) == before + 1 and rows[-1].actor == f"admin:{w.admin.id}"
    assert f"alert {hb.id} (heartbeats, RED since 2026-12-23 00:41 UTC) acknowledged" in rows[-1].detail
    page = admin_client.get("/admin/engineering").text
    assert f'action="/admin/engineering/alerts/{hb.id}/ack"' not in page, "no button on an acknowledged row"
    assert f'action="/admin/engineering/alerts/{links.id}/ack"' in page
    row = re.search(rf'<tr data-alert-row="{hb.id}">.*?</tr>', page, re.S).group(0)
    assert w.admin.display_name in row
    w.tg.calls.clear()
    step(w, T0 + 24 * HOUR, heartbeats="RED", trade_links="RED")
    assert [t.split("\n")[0] for t in w.tg.texts] == ["🔴 <b>STILL RED — trade_links (1 d)</b>"]
    assert admin_client.post("/admin/engineering/alerts/99999999/ack", follow_redirects=False).status_code == 404
    again = admin_client.post(f"/admin/engineering/alerts/{hb.id}/ack", follow_redirects=False)
    assert again.status_code == 302 and W._aw(alerts(w.db, watcher="heartbeats")[0].acked_at) == W._aw(hb.acked_at)


def test_both_buttons_are_refused_for_a_non_admin_a_stranger_and_another_origin(w, user_client, admin_client):
    from app.main import app
    from fastapi.testclient import TestClient

    prime(w)
    step(w, T0, heartbeats="RED")
    (a,) = alerts(w.db)
    w.tg.calls.clear()
    n_test, n_ack = len(_audits(w.db, "admin_alert_test")), len(_audits(w.db, "admin_alert_ack"))
    for path in ("/admin/engineering/alerts/test", f"/admin/engineering/alerts/{a.id}/ack"):
        assert user_client.post(path, follow_redirects=False).status_code == 403, "a logged-in user who is not an admin"
        stranger = TestClient(app).post(path, follow_redirects=False)
        assert stranger.status_code == 302 and stranger.headers["location"].startswith("/login"), "nobody logged in"
        cross = admin_client.post(path, headers={"Origin": "https://elsewhere.example"}, follow_redirects=False)
        assert cross.status_code == 403, "the same origin check as every admin form (`engineering_run`)"
    assert w.tg.calls == [] and alerts(w.db)[0].acked_at is None and len(messages(w.db)) == 1
    assert (len(_audits(w.db, "admin_alert_test")), len(_audits(w.db, "admin_alert_ack"))) == (n_test, n_ack)
    assert user_client.get("/admin/engineering", follow_redirects=False).status_code == 403


# ── 10. a watcher's words cannot break the message ───────────────────────────────────────────────────────────

def test_a_detail_with_angle_brackets_and_ampersands_is_escaped(w):
    prime(w)
    nasty = 'a < b & c > d <script>alert(1)</script> <b>bold</b> "quoted" &amp; R&D'
    step(w, T0, payload_contract=("RED", nasty))
    text = w.tg.texts[0]
    assert ("Reason: a &lt; b &amp; c &gt; d &lt;script&gt;alert(1)&lt;/script&gt; &lt;b&gt;bold&lt;/b&gt; "
            '"quoted" &amp;amp; R&amp;D') in text
    assert "<script>" not in text and set(re.findall(r"<[^>]+>", text)) == {"<b>", "</b>"}, "the only tags are the layer's own"
    step(w, T0 + HOUR, payload_contract=("GREEN", nasty))
    step(w, T0 + HOUR + MIN, payload_contract=("GREEN", nasty))
    for t in w.tg.texts:
        assert set(re.findall(r"<[^>]+>", t)) == {"<b>", "</b>"} and "&lt;script&gt;" in t
        assert not re.search(r"&(?!amp;|lt;|gt;)", t), "every ampersand is an entity Telegram knows"
    note = w.db.query(Notification).filter_by(user_id=w.admin.id, title="🔴 RED — payload_contract").one()
    assert "<script>" in note.body, "the in-app row keeps the raw words; the page template escapes them"


def test_a_long_reason_is_cut_before_it_is_escaped_so_no_entity_is_cut_in_half(w):
    prime(w)
    step(w, T0, signal_arms=("RED", "&" * 5000), a_watcher_from_the_future=("RED", "x\n\ny   z" + "<" * 700))
    for text in w.tg.texts:
        assert len(text) < 4096 and not re.search(r"&(?!amp;|lt;|gt;)", text)
        reason = next(line for line in text.split("\n") if line.startswith("Reason: "))
        assert reason.endswith(" …") and "\n" not in reason
    future = next(t for t in w.tg.texts if "a_watcher_from_the_future" in t)
    assert f"Component: {W.GENERIC[0]}" in future and "Reason: x y z&lt;" in future, "an unknown watcher is still told"
