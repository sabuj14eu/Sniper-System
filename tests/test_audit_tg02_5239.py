"""v5.239 — audit TG-02: the fan-out record says what Telegram answered.

THE DEFECT. `webhooks.brain_signal` wrote `SignalEvent(stage="telegram_sent",
detail="alert fan-out to N users")` after every approved signal, where N was
the number of APPROVED ACCOUNTS — not of sends, and not of deliveries.
`notify_user` threw away `send_telegram`'s answer, so a 403 (bot blocked), a
400, a 429 and a timeout all produced the same "sent" row; so did a fan-out
in which nobody had a bot at all.

THE CONTRACT these tests hold:
  * the row counts attempted / accepted by Telegram / failed, with the
    failure class (`HTTP 403`, `no answer (ReadTimeout)`);
  * the stage is `telegram_sent` only when every attempted send was accepted;
    otherwise `telegram_partial`, `telegram_failed` or `telegram_skipped`;
  * no token in the row, its payload or a log line; a timeout is not re-sent.
Only the HTTP call is replaced — `telegram_call`, `send_telegram` and
`notify_user` run as they do on the box.
"""
from __future__ import annotations

import logging
import secrets

import httpx
import pytest

from app.database import SessionLocal
from app.models.platform import NotificationPrefs, TelegramSettings
from app.models.trading import Signal, SignalEvent
from app.models.user import User
from app.security import encrypt_secret

H = {"X-Brain-Secret": "test-brain-secret"}
TOKEN_A = "8123456789:AAH" + "a" * 32          # the SHAPE of a BotFather token; not a real one
TOKEN_B = "8123456780:AAH" + "b" * 32
CHAT_A, CHAT_B = "700000001", "700000002"
TG_STAGES = ("telegram_sent", "telegram_partial", "telegram_failed", "telegram_skipped")


class _Answer:
    def __init__(self, status: int, body: dict):
        self.status_code, self._body = status, body

    def json(self):
        return self._body


ANSWERS = {
    200: {"ok": True, "result": {"message_id": 1}},
    400: {"ok": False, "error_code": 400, "description": "Bad Request: can't parse entities"},
    403: {"ok": False, "error_code": 403, "description": "Forbidden: bot was blocked by the user"},
    429: {"ok": False, "error_code": 429, "description": "Too Many Requests: retry after 31"},
}


@pytest.fixture
def telegram(client, monkeypatch):
    """Two approved accounts with a verified bot (chats A and B), everyone
    else's Telegram off for the test, and `httpx.post` answered from a plan
    {chat_id: status code | exception}. Yields (plan, calls)."""
    db = SessionLocal()
    before = {t.id: (t.bot_token_enc, t.chat_id, t.verified, dict(t.events or {}))
              for t in db.query(TelegramSettings).all()}
    prefs_before = {p.id: p.telegram_enabled for p in db.query(NotificationPrefs).all()}
    for t in db.query(TelegramSettings).all():
        t.verified = False
    made = []
    for phone, token, chat in (("+10000000000", TOKEN_A, CHAT_A), ("+10000000001", TOKEN_B, CHAT_B)):
        u = db.query(User).filter_by(phone=phone).one()
        assert u.has_access
        t = db.query(TelegramSettings).filter_by(user_id=u.id).first()
        if t is None:
            t = TelegramSettings(user_id=u.id)
            db.add(t)
            db.flush()
            made.append(t.id)
        t.bot_token_enc, t.chat_id, t.verified = encrypt_secret(token), chat, True
        t.events = {**(t.events or {}), "buy": True, "sell": True}
        p = db.query(NotificationPrefs).filter_by(user_id=u.id).first()
        if p is not None:
            p.telegram_enabled = True
    db.commit()
    db.close()

    plan: dict = {CHAT_A: 200, CHAT_B: 200}
    calls: list = []

    def fake_post(url, json=None, timeout=None, **kw):
        assert url.startswith("https://api.telegram.org/bot") and url.endswith("/sendMessage"), "unexpected call"
        chat = (json or {}).get("chat_id")
        calls.append(chat)
        answer = plan[chat]
        if isinstance(answer, Exception):
            raise answer
        return _Answer(answer, ANSWERS[answer])

    monkeypatch.setattr(httpx, "post", fake_post)
    yield plan, calls

    db = SessionLocal()
    for t in db.query(TelegramSettings).all():
        if t.id in made:
            db.delete(t)
        elif t.id in before:
            t.bot_token_enc, t.chat_id, t.verified, t.events = before[t.id]
    for p in db.query(NotificationPrefs).all():
        if p.id in prefs_before:
            p.telegram_enabled = prefs_before[p.id]
    db.commit()
    db.close()


def _approved_signal(client) -> tuple[int, list]:
    """Post one new approved signal; return (signal row id, its Telegram rows)."""
    sid = "TG02-" + secrets.token_hex(6)
    r = client.post("/webhooks/brain/signal", headers=H, json={
        "signal_id": sid, "system": "v18", "symbol": "XAUUSD", "tf": "15", "direction": "BUY",
        "entry": 4150.0, "sl": 4145.0, "tp1": 4155.0, "tp2": 4160.0, "rr": 1.0, "grade": "A",
        "status": "approved"})
    assert r.status_code == 200 and r.json()["stored"] is True, r.text
    with SessionLocal() as db:
        sig = db.query(Signal).filter_by(signal_id=sid).one()
        rows = [(e.stage, e.detail, dict(e.payload or {}))
                for e in db.query(SignalEvent).filter_by(signal_id=sig.id).all() if e.stage in TG_STAGES]
        return sig.id, rows


def test_every_send_accepted_is_the_only_case_recorded_as_sent(client, telegram):
    plan, calls = telegram
    _, rows = _approved_signal(client)
    assert sorted(calls) == [CHAT_A, CHAT_B]
    assert len(rows) == 1
    stage, detail, counts = rows[0]
    assert stage == "telegram_sent"
    assert "Telegram: 2 attempted, 2 accepted by Telegram, 0 failed" in detail
    assert (counts["attempted"], counts["accepted"], counts["failed"], counts["failures"]) == (2, 2, 0, {})
    assert counts["recipients"] >= 2 and counts["not_attempted"] == counts["recipients"] - 2


def test_403_for_everyone_is_recorded_as_failed_with_its_class_never_as_sent(client, telegram):
    plan, calls = telegram
    plan[CHAT_A] = plan[CHAT_B] = 403
    _, rows = _approved_signal(client)
    assert len(calls) == 2 and len(rows) == 1
    stage, detail, counts = rows[0]
    assert stage == "telegram_failed"                       # the old code wrote "telegram_sent" here
    assert "2 attempted, 0 accepted by Telegram, 2 failed (HTTP 403 ×2)" in detail
    assert counts["accepted"] == 0 and counts["failures"] == {"HTTP 403": 2}
    assert "fan-out to" not in detail


def test_429_for_one_of_two_is_partial_and_counts_each(client, telegram):
    plan, calls = telegram
    plan[CHAT_B] = 429
    _, rows = _approved_signal(client)
    stage, detail, counts = rows[0]
    assert stage == "telegram_partial"
    assert "2 attempted, 1 accepted by Telegram, 1 failed (HTTP 429 ×1)" in detail
    assert (counts["attempted"], counts["accepted"], counts["failed"]) == (2, 1, 1)


def test_two_failure_classes_are_listed_separately(client, telegram):
    plan, _ = telegram
    plan[CHAT_A], plan[CHAT_B] = 400, 403
    _, rows = _approved_signal(client)
    stage, detail, counts = rows[0]
    assert stage == "telegram_failed"
    assert "(HTTP 400 ×1, HTTP 403 ×1)" in detail
    assert counts["failures"] == {"HTTP 400": 1, "HTTP 403": 1}


def test_a_timeout_is_failed_not_sent_and_is_not_resent(client, telegram):
    plan, calls = telegram
    plan[CHAT_A] = httpx.ReadTimeout("timed out")
    plan[CHAT_B] = httpx.ReadTimeout("timed out")
    _, rows = _approved_signal(client)
    assert sorted(calls) == [CHAT_A, CHAT_B]                # one request each: Telegram may have delivered it
    stage, detail, counts = rows[0]
    assert stage == "telegram_failed"
    assert "0 accepted by Telegram, 2 failed (no answer (ReadTimeout) ×2)" in detail
    assert counts["failures"] == {"no answer (ReadTimeout)": 2}


def test_nobody_with_a_bot_is_recorded_as_skipped_not_as_a_fan_out(client, telegram):
    plan, calls = telegram
    with SessionLocal() as db:
        for t in db.query(TelegramSettings).all():
            t.verified = False
        db.commit()
    _, rows = _approved_signal(client)
    assert calls == []
    stage, detail, counts = rows[0]
    assert stage == "telegram_skipped"                      # the old code wrote "telegram_sent … to N users"
    assert "Telegram: 0 attempted" in detail
    assert (counts["attempted"], counts["accepted"], counts["failed"]) == (0, 0, 0)


def test_an_alert_switched_off_by_the_user_is_not_an_attempt(client, telegram):
    plan, calls = telegram
    with SessionLocal() as db:
        t = db.query(TelegramSettings).filter_by(chat_id=CHAT_B).one()
        t.events = {**t.events, "buy": False}
        db.commit()
    _, rows = _approved_signal(client)
    assert calls == [CHAT_A]
    stage, detail, counts = rows[0]
    assert stage == "telegram_sent" and "1 attempted, 1 accepted by Telegram, 0 failed" in detail


def test_no_token_in_the_row_its_payload_or_the_log(client, telegram, caplog):
    plan, _ = telegram
    plan[CHAT_A], plan[CHAT_B] = 403, httpx.ReadTimeout("timed out")
    with caplog.at_level(logging.DEBUG):
        _, rows = _approved_signal(client)
    stage, detail, counts = rows[0]
    said = detail + repr(counts) + caplog.text
    for secret in (TOKEN_A, TOKEN_B, TOKEN_A.split(":")[1], TOKEN_B.split(":")[1]):
        assert secret not in said
    # the failure is no longer anonymous in the log: it names the user and the class
    assert "not delivered: HTTP 403" in caplog.text and "not delivered: no answer (ReadTimeout)" in caplog.text


def test_the_timeline_page_shows_the_failed_stage_and_never_the_word_sent(client, telegram, admin_client):
    plan, _ = telegram
    plan[CHAT_A] = plan[CHAT_B] = 403
    sig_id, _ = _approved_signal(client)
    page = admin_client.get(f"/signals/{sig_id}").text
    assert "telegram failed" in page and "2 failed (HTTP 403 ×2)" in page
    assert "telegram sent" not in page and "fan-out to" not in page


def test_notify_user_reports_each_outcome_and_a_replaced_sender_still_counts(client, telegram, monkeypatch):
    import app.services.notify as notify

    plan, calls = telegram
    with SessionLocal() as db:
        admin = db.query(User).filter_by(phone="+10000000000").one()
        assert notify.notify_user(db, admin.id, "system", "t", "b") == {"telegram": "sent", "why": ""}
        plan[CHAT_A] = 403
        assert notify.notify_user(db, admin.id, "system", "t", "b") == {"telegram": "failed", "why": "HTTP 403"}
        plan[CHAT_A] = httpx.ConnectError("no route")
        n = len(calls)
        assert notify.notify_user(db, admin.id, "system", "t", "b") == {
            "telegram": "failed", "why": "no answer (ConnectError)"}
        assert len(calls) == n + 2                           # a request that never left IS retried once (v5.224)
        # scripts and older tests replace `send_telegram` with a bare bool: no stale reason may leak in
        monkeypatch.setattr(notify, "send_telegram", lambda token, chat, text: True)
        assert notify.notify_user(db, admin.id, "system", "t", "b") == {"telegram": "sent", "why": ""}
        monkeypatch.setattr(notify, "send_telegram", lambda token, chat, text: False)
        assert notify.notify_user(db, admin.id, "system", "t", "b") == {"telegram": "failed", "why": "refused"}
        assert notify.notify_user(db, 10 ** 9, "system", "t", "b", commit=False)["telegram"] == "skipped"
        db.rollback()


def test_the_record_builder_never_calls_a_missing_answer_sent():
    from app.routers.webhooks import telegram_fanout_record

    stage, detail, counts = telegram_fanout_record(3, [None, None, None])
    assert stage == "telegram_skipped" and counts["accepted"] == 0 and counts["not_attempted"] == 3
    stage, detail, _ = telegram_fanout_record(1, [{"telegram": "sent", "why": ""}])
    assert stage == "telegram_sent" and detail.startswith("in-app alert to 1 approved user · Telegram: 1 attempted")
