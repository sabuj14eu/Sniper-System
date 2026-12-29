"""5.306 — two posts under one NEW signal id, at the same moment, on two web workers.

Why: block L1 on the box, 29 Dec 2026 12:18 UTC: nine times in 36 hours the mirror answered a post with an error,
each one `duplicate key value violates unique constraint "ix_signals_signal_id"`. The app runs four workers. Two
posts under an id nobody has stored yet both READ "not there", both INSERT, and the database lets one through. The
other was answered 500 and its payload was kept nowhere (the door-log row is rolled back with it).

The fix: the post that lost reads again and is stored the way it would have been one moment later — as an update of
the same signal, or as its own row when it names another arm or symbol (identity-v1). Nothing is invented, nothing
is dropped. Simulated here by making the first read answer "not there" while the row is.
"""
import pytest
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.models.platform import WebhookLog
from app.models.trading import Signal, SignalEvent
from app.services import signal_identity as SI
from tests.test_identity_5257 import H, wipe

MINE = ("RACE-5306-%",)


@pytest.fixture(scope="module", autouse=True)
def _leave_nothing_behind(client):
    yield
    wipe(MINE)
    db = SessionLocal()
    for r in db.query(WebhookLog).filter(WebhookLog.endpoint == "/webhooks/brain/signal").all():
        if str((r.payload or {}).get("signal_id", "")).startswith("RACE-5306-"):
            db.delete(r)
    db.commit()
    db.close()


def _body(sid, symbol="RACEBTC", system="BSv18", **kw):
    return {"signal_id": sid, "system": system, "symbol": symbol, "direction": "SELL", "entry": 100.0, "sl": 101.0,
            "tp1": 98.0, "status": "approved", "council": {"approve": 6, "total": 6}, "backfill": True, **kw}


@pytest.fixture
def blind_first_read(monkeypatch):
    """The read that came a moment too early: `locate` answers "this id is new" `n` times, then tells the truth."""
    real = SI.locate
    seen = {"calls": 0, "lies": 1}

    def locate(db, sent, payload):
        seen["calls"] += 1
        if seen["calls"] <= seen["lies"]:
            return None, sent, None
        return real(db, sent, payload)

    monkeypatch.setattr(SI, "locate", locate)
    return seen


def _rows(sent):
    db = SessionLocal()
    try:
        return [(r.signal_id, r.system, r.symbol, r.entry) for r in SI.rows_of(db, sent)]
    finally:
        db.close()


def _stages(key):
    db = SessionLocal()
    try:
        sig = db.query(Signal).filter(Signal.signal_id == key).one()
        return [e.stage for e in db.query(SignalEvent).filter(SignalEvent.signal_id == sig.id).order_by(SignalEvent.id)]
    finally:
        db.close()


def _door_rows(sid):
    db = SessionLocal()
    try:
        return sum(1 for r in db.query(WebhookLog).filter(WebhookLog.endpoint == "/webhooks/brain/signal").all()
                   if (r.payload or {}).get("signal_id") == sid)
    finally:
        db.close()


def test_the_post_that_lost_the_insert_is_answered_and_stored_as_the_same_signal(client, blind_first_read):
    sid = "RACE-5306-A"
    blind_first_read["lies"] = 0
    assert client.post("/webhooks/brain/signal", headers=H, json=_body(sid)).status_code == 200
    blind_first_read.update(calls=0, lies=1)

    r = client.post("/webhooks/brain/signal", headers=H, json=_body(sid, entry=100.5))

    assert r.status_code == 200, r.text
    assert r.json() == {"ok": True, "signal_id": sid, "stored": True}       # what a re-post is answered, byte for byte
    assert _rows(sid) == [(sid, "v18", "RACEBTC", 100.5)]                   # one row, never a twin
    assert _stages(sid).count("alert_received") == 1                        # born once
    assert _door_rows(sid) == 2                                             # both posts are in the door log
    assert blind_first_read["calls"] == 2                                   # read again exactly once


def test_a_lost_insert_is_written_where_the_box_can_count_it(client, blind_first_read, caplog):
    """The web workers print nothing below WARNING: an info line would be a line nobody can ever read."""
    import logging

    sid = "RACE-5306-E"
    blind_first_read["lies"] = 0
    client.post("/webhooks/brain/signal", headers=H, json=_body(sid))
    blind_first_read.update(calls=0, lies=1)
    with caplog.at_level(logging.WARNING, logger="app.routers.webhooks"):
        client.post("/webhooks/brain/signal", headers=H, json=_body(sid))
    said = [r for r in caplog.records if "another worker stored this id first" in r.getMessage()]
    assert len(said) == 1 and said[0].levelno == logging.WARNING and sid in said[0].getMessage()
    assert "Traceback" not in said[0].getMessage() and said[0].exc_info is None   # counted, not an error line


def test_the_post_that_lost_the_insert_for_another_symbol_gets_its_own_row(client, blind_first_read):
    sid = "RACE-5306-B"
    blind_first_read["lies"] = 0
    client.post("/webhooks/brain/signal", headers=H, json=_body(sid, symbol="RACEBTC"))
    blind_first_read.update(calls=0, lies=1)

    r = client.post("/webhooks/brain/signal", headers=H, json=_body(sid, symbol="RACEETH", entry=7.0))

    assert r.status_code == 200, r.text
    own = SI.derived_key(sid, "v18", "RACEETH")
    assert r.json() == {"ok": True, "signal_id": sid, "stored": True, "row": own}
    assert _rows(sid) == [(sid, "v18", "RACEBTC", 100.0), (own, "v18", "RACEETH", 7.0)]   # neither overwrote the other
    assert "shared_id" in _stages(sid) and "shared_id" in _stages(own)


def test_a_first_post_is_not_touched_by_any_of_this(client, blind_first_read):
    sid = "RACE-5306-C"
    blind_first_read["lies"] = 0
    r = client.post("/webhooks/brain/signal", headers=H, json=_body(sid))
    assert r.json() == {"ok": True, "signal_id": sid, "stored": True}
    assert blind_first_read["calls"] == 1 and _door_rows(sid) == 1


def test_it_does_not_try_for_ever(client, blind_first_read):
    """A read that is wrong every time is a fault of another kind: it is raised after three tries, never looped on,
    and nothing of the post is left half stored."""
    sid = "RACE-5306-D"
    blind_first_read["lies"] = 0
    client.post("/webhooks/brain/signal", headers=H, json=_body(sid))
    blind_first_read.update(calls=0, lies=99)

    with pytest.raises(IntegrityError):
        client.post("/webhooks/brain/signal", headers=H, json=_body(sid, entry=55.0))

    assert blind_first_read["calls"] == 3
    assert _rows(sid) == [(sid, "v18", "RACEBTC", 100.0)]
    assert _door_rows(sid) == 1
