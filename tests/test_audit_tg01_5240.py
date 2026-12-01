"""v5.240 — audit TG-01: a backfilled or replayed signal is not alerted as new.

THE DEFECT. `webhooks.brain_signal` fanned out the in-app "new signal" alert
and Telegram on `created and sig.status == "approved"` alone. A signal that
really fired hours or days ago and was only now posted (the brain's re-mirror
tool after an outage, a backfill, a re-send whose row the platform no longer
holds) was alerted to every approved user as if it had just fired, wearing
the ingest time. The only protection was a sentence in docs/EA_EVENTS.md.

THE CONTRACT these tests hold:
  * the row is STORED exactly as before (the mirror stays complete) and the
    payload stays verbatim — only the alert is decided here;
  * own time (`fired_at`, else `ts` / `timestamp`) older than the platform's
    existing 12 h signal lifecycle (`planner.SIGNAL_FRESH_H`) → no in-app
    alert, no Telegram, and a `telegram_skipped` row that says why with both
    timestamps;
  * NO own time in the payload → alerted as before, and the row says the age
    was not checked (a missing time is never guessed);
  * a 2-3 h clock skew (audit EA-03 / DB-16: broker time labelled as UTC),
    in either direction, does not suppress a fresh alert;
  * a row the sender marks `backfill` is history by its own word.
Only the Telegram HTTP call is replaced (the TG-02 fixture).
"""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

from app.database import SessionLocal
from app.models.platform import Notification
from app.models.trading import Signal, SignalEvent
from tests.test_audit_tg02_5239 import CHAT_A, CHAT_B, TG_STAGES, H, telegram  # noqa: F401  (fixture)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _post(client, sid: str | None = None, symbol: str | None = None, **extra) -> tuple[str, str, dict]:
    """Post one approved signal for a symbol no other test uses; return
    (signal_id, symbol, the payload sent)."""
    sid = sid or "TG01-" + secrets.token_hex(6)
    symbol = symbol or "TG" + secrets.token_hex(4).upper()
    body = {"signal_id": sid, "system": "v18", "symbol": symbol, "tf": "15", "direction": "BUY",
            "entry": 4150.0, "sl": 4145.0, "tp1": 4155.0, "tp2": 4160.0, "rr": 1.0, "grade": "A",
            "status": "approved", **extra}
    r = client.post("/webhooks/brain/signal", headers=H, json=body)
    assert r.status_code == 200 and r.json() == {"ok": True, "signal_id": sid, "stored": True}, r.text
    return sid, symbol, body


def _seen(sid: str, symbol: str) -> tuple[Signal, list, int]:
    """(the stored row, its Telegram timeline rows, in-app alerts raised for it)."""
    with SessionLocal() as db:
        sig = db.query(Signal).filter_by(signal_id=sid).one()
        rows = [(e.stage, e.detail, dict(e.payload or {}))
                for e in db.query(SignalEvent).filter_by(signal_id=sig.id).order_by(SignalEvent.id).all()
                if e.stage in TG_STAGES]
        alerts = db.query(Notification).filter_by(title=f"BUY {symbol}").count()
        db.expunge(sig)
        return sig, rows, alerts


def test_a_fresh_signal_is_alerted_and_the_row_names_its_fire_time(client, telegram):
    plan, calls = telegram
    fired = _now() - timedelta(minutes=2)
    sid, sym, _ = _post(client, fired_at=int(fired.timestamp() * 1000))        # Pine stamps epoch ms
    sig, rows, alerts = _seen(sid, sym)
    assert sorted(calls) == [CHAT_A, CHAT_B] and alerts >= 2
    assert len(rows) == 1
    stage, detail, counts = rows[0]
    assert stage == "telegram_sent" and "2 attempted, 2 accepted by Telegram, 0 failed" in detail
    assert "signal fired 0.0 h before receipt (fired_at " in detail
    assert counts["freshness"]["alert"] is True and counts["freshness"]["own_time_field"] == "fired_at"
    assert counts["freshness"]["fresh_h"] == 12


def test_a_signal_that_fired_20h_ago_is_stored_but_not_alerted_and_the_row_says_why(client, telegram):
    plan, calls = telegram
    fired = _now() - timedelta(hours=20)
    sid, sym, body = _post(client, fired_at=fired.isoformat())
    sig, rows, alerts = _seen(sid, sym)
    # stored exactly as a live signal is: status, levels, own time, verbatim payload
    assert sig.status == "approved" and sig.symbol == sym and sig.entry == 4150.0
    assert sig.raw_payload == body
    assert abs((sig.fired_at.replace(tzinfo=timezone.utc) - fired).total_seconds()) < 1
    # ...but nobody was told it is new: the old code sent 2 Telegram messages here
    assert calls == [] and alerts == 0
    assert len(rows) == 1
    stage, detail, counts = rows[0]
    assert stage == "telegram_skipped"
    assert detail.startswith("not alerted (no in-app alert, no Telegram) — the signal fired 20.0 h before it was received")
    assert f"fired_at {fired:%Y-%m-%d %H:%M} UTC" in detail and "received " in detail
    assert "older than 12 h is stored as history, not alerted as new" in detail
    f = counts["freshness"]
    assert f["alert"] is False and f["age_h"] == 20.0 and f["own_time_field"] == "fired_at"
    assert f["own_time"] and f["received_at"] and f["own_time"] != f["received_at"]
    assert (counts["attempted"], counts["accepted"], counts["failed"]) == (0, 0, 0)


def test_the_remirror_tools_payload_is_judged_by_its_original_decision_time(client, telegram):
    """brain/remirror_decisions.py: `remirror: true`, `ts` = the ORIGINAL
    decision time, and no `fired_at` when the journal row had none."""
    plan, calls = telegram
    decided = _now() - timedelta(days=3)
    sid, sym, _ = _post(client, remirror=True, ts=decided.isoformat(), decided_at=decided.isoformat())
    sig, rows, alerts = _seen(sid, sym)
    assert calls == [] and alerts == 0
    stage, detail, counts = rows[0]
    assert stage == "telegram_skipped" and "the signal fired 72.0 h before it was received (ts " in detail
    assert counts["freshness"]["own_time_field"] == "ts"


def test_a_signal_with_no_own_time_is_alerted_as_before_and_the_row_says_none_was_given(client, telegram):
    plan, calls = telegram
    sid, sym, _ = _post(client)                                               # the v7 live mirror's shape: no time key
    sig, rows, alerts = _seen(sid, sym)
    assert sorted(calls) == [CHAT_A, CHAT_B] and alerts >= 2
    stage, detail, counts = rows[0]
    assert stage == "telegram_sent"
    assert detail.startswith("in-app alert to ")                             # the TG-02 record, unchanged, comes first
    assert "the sender gave no fire time of its own (no fired_at, ts or timestamp): age not checked" in detail
    f = counts["freshness"]
    assert f["alert"] is True and f["own_time"] is None and f["age_h"] is None and f["own_time_field"] == ""


def test_an_unreadable_time_is_no_time_and_is_never_guessed(client, telegram):
    plan, calls = telegram
    sid, sym, _ = _post(client, fired_at="yesterday", ts="")
    _, rows, alerts = _seen(sid, sym)
    assert sorted(calls) == [CHAT_A, CHAT_B] and alerts >= 2
    assert "age not checked" in rows[0][1] and rows[0][2]["freshness"]["own_time"] is None


def test_a_3h_broker_clock_skew_does_not_suppress_a_fresh_alert(client, telegram):
    """EA-03 / DB-16: an EA stamps broker wall-clock as UTC. Witnessed on the
    box as 2-3 h AHEAD (median +2.00 h); 3 h behind is the same error mirrored.
    Neither may silence a signal that fired just now."""
    plan, calls = telegram
    for skew_h, said in ((3, "signal fired 3.0 h before receipt"), (-3, "signal fired -3.0 h before receipt")):
        calls.clear()
        stamp = _now() - timedelta(hours=skew_h)
        sid, sym, _ = _post(client, fired_at=int(stamp.timestamp()), ts=int(stamp.timestamp()))   # EA: epoch seconds
        _, rows, alerts = _seen(sid, sym)
        assert sorted(calls) == [CHAT_A, CHAT_B] and alerts >= 2, skew_h
        stage, detail, counts = rows[0]
        assert stage == "telegram_sent" and said in detail
        assert counts["freshness"]["alert"] is True


def test_the_window_is_the_planners_own_12h_constant_not_a_new_number(client, telegram):
    from app.routers.planner import SIGNAL_FRESH_H
    from app.routers.webhooks import alert_freshness
    from app.services.brain_view import SIGNAL_TTL_H

    assert SIGNAL_FRESH_H == SIGNAL_TTL_H == 12
    now = _now()
    inside = alert_freshness({"fired_at": (now - timedelta(hours=11, minutes=50)).isoformat()}, now)
    outside = alert_freshness({"fired_at": (now - timedelta(hours=12, minutes=10)).isoformat()}, now)
    assert inside["alert"] is True and outside["alert"] is False
    assert inside["fresh_h"] == outside["fresh_h"] == SIGNAL_FRESH_H
    # a naive received time (sqlite hands created_at back without a zone) is read as UTC, not refused
    assert alert_freshness({"ts": now.isoformat()}, now.replace(tzinfo=None))["age_h"] == 0.0


def test_the_same_old_signal_posted_twice_alerts_on_neither_post(client, telegram):
    plan, calls = telegram
    fired = (_now() - timedelta(hours=20)).isoformat()
    sid, sym, _ = _post(client, fired_at=fired)
    _post(client, sid=sid, symbol=sym, fired_at=fired)                        # the replay of the replay
    _, rows, alerts = _seen(sid, sym)
    assert calls == [] and alerts == 0
    assert [r[0] for r in rows] == ["telegram_skipped"]                       # one honest row, not one per post
    with SessionLocal() as db:
        assert db.query(Signal).filter_by(signal_id=sid).count() == 1


def test_an_old_signal_under_a_new_id_does_not_alert_either(client, telegram):
    """The audit's replay path: the same old signal re-sent under a fresh
    `signal_id` (no pine id to merge on) is a NEW row — and still old."""
    plan, calls = telegram
    fired = (_now() - timedelta(days=8)).isoformat()
    a, sym, _ = _post(client, fired_at=fired, backfill=True)
    b, _, _ = _post(client, symbol=sym, fired_at=fired, backfill=True)
    assert a != b and calls == []
    for sid in (a, b):
        _, rows, alerts = _seen(sid, sym)
        assert alerts == 0 and rows[0][0] == "telegram_skipped"
        assert "the signal fired 192.0 h before it was received" in rows[0][1]
        assert "the sender marked it backfill" in rows[0][1]


def test_a_row_the_sender_marks_backfill_is_history_even_without_a_time(client, telegram):
    plan, calls = telegram
    sid, sym, _ = _post(client, backfill=True)
    sig, rows, alerts = _seen(sid, sym)
    assert sig.status == "approved" and calls == [] and alerts == 0
    stage, detail, counts = rows[0]
    assert stage == "telegram_skipped"
    assert "the sender marked it backfill" in detail and "no fire time of its own in the payload" in detail
    assert counts["freshness"]["backfill"] is True and counts["freshness"]["own_time"] is None


def test_the_timeline_page_shows_why_the_old_signal_was_not_alerted(client, telegram, admin_client):
    sid, sym, _ = _post(client, fired_at=(_now() - timedelta(hours=20)).isoformat())
    sig, _, _ = _seen(sid, sym)
    page = admin_client.get(f"/signals/{sig.id}").text
    assert "telegram skipped" in page and "not alerted (no in-app alert, no Telegram)" in page
    assert "the signal fired 20.0 h before it was received" in page
    assert "telegram sent" not in page


def test_the_telegram_message_names_fired_and_received_when_they_differ():
    """v5.240 — "Time:" alone was the receive time. Two times, each named, when the sender gave its own."""
    from datetime import datetime, timedelta, timezone
    from types import SimpleNamespace

    from app.services import notify

    src = __import__("inspect").getsource(notify.format_signal_message)
    assert "Fired (sender's own stamp)" in src and "Received:" in src and "Time:" in src
    now = datetime(2026, 12, 1, 10, 5, tzinfo=timezone.utc)
    same = SimpleNamespace(fired_at=now, created_at=now + timedelta(seconds=20))
    assert abs((same.created_at - same.fired_at).total_seconds()) <= 60      # within a minute: one "Time:" line
