"""Audit DB-02 — a helper's rollback must not discard the request, and the
reply must be true.

`attribution.record` and `spread_history.record_sample` run INSIDE the
ingest route's transaction. On losing an insert race (IntegrityError on
their UNIQUE key) they called `db.rollback()` — the whole session — so
the request's own Signal row, its WebhookLog and every earlier item of a
batch were discarded, and the route still answered `stored: true`.
"A push is not delivered until the receiver says what it stored."

THE RACE IS EMULATED, as in the audit: a `before_flush` hook inserts the
contested key through the same connection just before the helper's own
INSERT reaches the database, which is what a concurrent worker winning
the race looks like from inside this transaction (the lookup saw nothing,
the insert collides). Every test compares the REPLY with what a fresh
session then reads back.
"""
from contextlib import contextmanager

from sqlalchemy import event, insert

H = {"X-Brain-Secret": "test-brain-secret"}


@contextmanager
def _lose_the_race(model, match, values):
    """While active: the first flush that carries a pending `model` row for
    which `match(row)` is true finds the same unique key already taken."""
    from app.database import SessionLocal
    from app.models.user import utcnow

    fired = {"n": 0}

    def hook(session, flush_context, instances):
        if fired["n"]:
            return
        for obj in list(session.new):
            if isinstance(obj, model) and match(obj):
                fired["n"] += 1
                session.connection().execute(insert(model.__table__).values(**values(obj, utcnow())))
                return

    event.listen(SessionLocal, "before_flush", hook)
    try:
        yield fired
    finally:
        event.remove(SessionLocal, "before_flush", hook)


def _attribution_race(key):
    from app.models.trading import SignalAttribution

    return _lose_the_race(
        SignalAttribution, lambda o: o.key == key,
        lambda o, now: {"source": o.source, "key": o.key, "signal_id": o.signal_id,
                        "account_login": o.account_login, "seen_at": now})


def test_a_lost_mapping_race_does_not_discard_the_signal(client):
    from app.database import SessionLocal
    from app.models.platform import WebhookLog
    from app.models.trading import Signal, SignalEvent

    sid, acct, ticket = "DB02-SIG-1", "52901228", "990201"
    with _attribution_race(f"{acct}:{ticket}") as fired:
        r = client.post("/webhooks/brain/signal", headers=H, json={
            "signal_id": sid, "system": "v18", "symbol": "DB02GOLD", "direction": "BUY",
            "entry": 100.0, "sl": 99.0, "tp1": 103.0, "status": "rejected",
            "council": {"approve": 2, "total": 6},
            "ticket": ticket, "executor_account": acct})
    assert fired["n"] == 1, "the emulated race never ran — the test proves nothing"
    assert r.status_code == 200, r.text
    assert r.json()["stored"] is True
    db = SessionLocal()
    try:
        sig = db.query(Signal).filter_by(signal_id=sid).first()
        assert sig is not None, "the reply said stored:true for a signal the mirror does not hold"
        # only THIS signal's row: an earlier test in the suite leaves orphan events behind, and sqlite hands a
        # deleted signal's row id out again (Postgres sequences do not), so count from this signal's own creation
        assert (db.query(SignalEvent).filter_by(signal_id=sig.id, stage="alert_received")
                .filter(SignalEvent.created_at >= sig.created_at).count()) == 1
        logs = [w for w in db.query(WebhookLog).filter_by(endpoint="/webhooks/brain/signal").all()
                if (w.payload or {}).get("signal_id") == sid]
        assert len(logs) == 1, "the request's own webhook log was discarded"
    finally:
        db.close()


def test_a_lost_mapping_race_does_not_discard_earlier_items_of_a_decision_batch(client):
    from app.database import SessionLocal
    from app.models.trading import DecisionEvent

    acct = "52901228"
    items = [{"signal_id": f"DB02-DEC-{i}", "system": "v18", "symbol": "DB02SILVER",
              "direction": "BUY", "status": "accepted", "reason": "db02",
              "ticket": f"99030{i}", "executor_account": acct} for i in range(3)]
    with _attribution_race(f"{acct}:990301") as fired:      # item 2 of 3 loses the race
        r = client.post("/webhooks/brain/decision", headers=H, json=items)
    assert fired["n"] == 1
    assert r.status_code == 200, r.text
    db = SessionLocal()
    try:
        held = (db.query(DecisionEvent)
                .filter(DecisionEvent.signal_ref.in_([i["signal_id"] for i in items])).count())
    finally:
        db.close()
    assert r.json()["stored"] == held == 3, (
        f"reply says {r.json()['stored']} stored, the table holds {held}")


def test_a_lost_mapping_race_does_not_discard_the_heartbeat_artifact(client):
    from app.database import SessionLocal
    from app.models.trading import BrainArtifact

    r0 = None
    with _attribution_race("BS_db02race") as fired:
        r0 = client.post("/webhooks/brain/artifact", headers=H, json={
            "kind": "v7_heartbeat", "title": "DB02 heartbeat", "system": "v7",
            "account_login": "52834417",
            "open_slots": {"1": {"comment": "BS_db02race", "signal_id": "DB02-HB-1"}}})
    assert fired["n"] == 1
    assert r0.status_code == 200, r0.text
    db = SessionLocal()
    try:
        assert db.query(BrainArtifact).filter_by(title="DB02 heartbeat").count() == 1, (
            "the reply said ok for an artifact the rollback discarded")
    finally:
        db.close()


def test_a_lost_spread_sample_race_does_not_discard_the_rest_of_the_bias_batch(client):
    from app.database import SessionLocal
    from app.models.trading import MarketBias, SpreadSample

    syms = ["DB02AAA", "DB02BBB", "DB02CCC"]
    items = [{"symbol": s, "trend": "bullish", "confidence": 60,
              "spread": 0.2 + i, "spread_source": "db02",
              "spread_at": "2026-11-20T10:00:00+00:00"} for i, s in enumerate(syms)]
    race = _lose_the_race(
        SpreadSample, lambda o: o.symbol == "DB02BBB",
        lambda o, now: {"symbol": o.symbol, "spread": o.spread, "spread_points": o.spread_points,
                        "spread_source": o.spread_source, "spread_at": o.spread_at,
                        "tier": o.tier, "session": o.session})
    with race as fired:
        r = client.post("/webhooks/brain/bias", headers=H, json=items)
    assert fired["n"] == 1
    assert r.status_code == 200, r.text
    db = SessionLocal()
    try:
        rows = {b.symbol: b for b in db.query(MarketBias).filter(MarketBias.symbol.in_(syms)).all()}
        samples = {s.symbol for s in db.query(SpreadSample).filter(SpreadSample.symbol.in_(syms)).all()}
        # fixture symbols must not linger as markets on the shared test database
        db.query(SpreadSample).filter(SpreadSample.symbol.in_(syms)).delete(synchronize_session=False)
        db.query(MarketBias).filter(MarketBias.symbol.in_(syms)).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()
    assert r.json()["updated"] == len(rows) == 3, (
        f"reply says {r.json()['updated']} updated, the table holds {sorted(rows)}")
    assert all(rows[s].trend == "bullish" and rows[s].spread is not None for s in syms)
    # the earlier and later symbols keep their own history rows; only the contested sample is the winner's
    assert {"DB02AAA", "DB02CCC"} <= samples


def test_the_helpers_never_roll_the_callers_session_back():
    """The cause, pinned at the source: a helper that runs inside someone
    else's transaction owns a savepoint, never the session."""
    import inspect

    from app.services import attribution, spread_history

    for fn in (attribution.record, spread_history.record_sample):
        src = inspect.getsource(fn)
        code = "\n".join(line.split("#")[0] for line in src.splitlines())
        assert "db.rollback()" not in code and "begin_nested()" in code, fn.__name__
