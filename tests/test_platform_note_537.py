"""v5.37 — the bot side's platform note of 2026-09-15, the four asks that
were code: a symbol-less reconstruction row is stored EMPTY, never as a
market called UNKNOWN; the v7 EXCHANGE:SYMBOL:PINE_ID prefix joins and
dedupes as the same Pine signal; the executor's outcome rides on the
ONE WITNESS finding with closed_at labelled as sent; budget refusals
are a cost fact counted apart; the volume watcher ignores backfill;
trades.updated_at is set on every heartbeat write.
"""
from datetime import datetime, timedelta, timezone

H = {"X-Brain-Secret": "test-brain-secret"}


def _post(client, **kw):
    body = {"system": "v18", "direction": "BUY", "entry": 100.0, "sl": 99.0, "tp1": 103.0,
            "status": "approved", "council": {"approve": 6, "total": 6}}
    body.update(kw)
    r = client.post("/webhooks/brain/signal", headers=H, json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_unknown_symbol_is_stored_empty_and_flagged_never_a_market(client):
    from app.database import SessionLocal
    from app.models.trading import Signal, SignalEvent

    _post(client, signal_id="NOTE-UNK-1", symbol="UNKNOWN", backfill=True,
          ts=(datetime.now(timezone.utc) - timedelta(days=10)).isoformat())
    db = SessionLocal()
    try:
        s = db.query(Signal).filter_by(signal_id="NOTE-UNK-1").one()
        assert s.symbol == ""
        ev = db.query(SignalEvent).filter_by(signal_id=s.id, stage="symbol_missing").first()
        assert ev is not None and "UNKNOWN" in ev.detail
        assert db.query(Signal).filter_by(symbol="UNKNOWN").count() == 0
    finally:
        db.close()


def test_the_prefixed_pine_id_is_the_same_pine_signal_for_join_and_dedupe(client):
    from app.database import SessionLocal
    from app.models.trading import Signal, SignalEvent
    from app.services.fingerprint import pine_id, pine_key
    from app.services.opportunity import group_signals

    assert pine_key("OANDA:XAUUSD:abc123") == "abc123" == pine_key("abc123")
    assert pine_key(None) is None and pine_key("") is None
    # two arms, two spellings, one opportunity
    _post(client, signal_id="NOTE-P-V18", symbol="NOTEGOLD", pine_signal_id="pine777")
    _post(client, signal_id="NOTE-P-V7", symbol="NOTEGOLD", system="v7",
          pine_signal_id="OANDA:XAUUSD:pine777")
    # and a re-delivery of the v7 row under a new id merges (dedupe)
    out = _post(client, signal_id="NOTE-P-V7-AGAIN", symbol="NOTEGOLD", system="v7",
                pine_signal_id="pine777")
    assert out["signal_id"] == "NOTE-P-V7"
    db = SessionLocal()
    try:
        rows = db.query(Signal).filter(Signal.symbol == "NOTEGOLD").all()
        assert {r.signal_id for r in rows} == {"NOTE-P-V18", "NOTE-P-V7"}
        v7 = next(r for r in rows if r.signal_id == "NOTE-P-V7")
        # the row's payload is the NEWEST delivery (existing contract); the
        # first spelling is untouched on the timeline, verbatim
        assert pine_id(v7) == "pine777"
        first = db.query(SignalEvent).filter_by(signal_id=v7.id, stage="alert_received").first()
        assert first.payload["pine_signal_id"] == "OANDA:XAUUSD:pine777"
        assert db.query(SignalEvent).filter_by(signal_id=v7.id, stage="duplicate_ingest").count() == 1
        opps = group_signals(rows)
        assert len(opps) == 1 and opps[0]["pine_id"] == "pine777"
    finally:
        db.close()


def test_the_executors_outcome_rides_on_the_one_witness_finding(client):
    from app.database import SessionLocal
    from app.services.soak import dim_agreement

    _post(client, signal_id="NOTE-OUT-1", symbol="NOTESILVER", direction="SELL")
    r = client.post("/webhooks/brain/decision", headers=H, json={
        "system": "v18", "symbol": "NOTESILVER", "direction": "SELL", "status": "executed",
        "signal_id": "NOTE-OUT-1", "ticket": "1925764907", "executor_account": "52901228",
        "executor_status": "closed", "outcome": "TP", "pnl_net": 5.98,
        "exit_reason": "take_profit", "closed_at": "2026-09-11T12:31:08Z"})
    assert r.status_code == 200
    now = datetime.now(timezone.utc) + timedelta(seconds=1)
    db = SessionLocal()
    try:
        d = dim_agreement(db, {"since": now - timedelta(hours=1), "until": now})
        f = next(f for f in d["findings"] if "NOTE-OUT-1" in f["ref"])
        assert f["kind"] == "executor_attested"
        for token in ("outcome TP", "pnl_net 5.98", "exit take_profit",
                      "closed_at 2026-09-11T12:31:08Z (as sent — clock unverified)"):
            assert token in f["detail"], token
    finally:
        db.close()


def test_budget_refusals_are_a_cost_fact_counted_apart(client):
    from app.database import SessionLocal
    from app.services.soak import dim_rejects

    _post(client, signal_id="NOTE-COST-1", symbol="NOTEBTC", status="rejected",
          reason="agent failed: weekly AI budget exhausted ($10.33/$10.00)")
    _post(client, signal_id="NOTE-GATE-1", symbol="NOTEBTC", status="rejected", system="v7",
          reason="BSV18 grade D below threshold")
    now = datetime.now(timezone.utc) + timedelta(seconds=1)
    db = SessionLocal()
    try:
        d = dim_rejects(db, {"since": now - timedelta(hours=1), "until": now})
        assert "cost refusals (council could not run: AI budget)" in d["detail"]
        assert "a cost fact, not a market signal" in d["detail"]
        assert "budget" not in d["detail"].split("top reasons:")[-1]     # never in the gate histogram
    finally:
        db.close()


def test_the_volume_watcher_ignores_reconstruction_rows(client):
    from app.database import SessionLocal
    from app.services.engineering import check_signal_volume

    db = SessionLocal()
    try:
        _, before_detail, _ = check_signal_volume(db)
        for i in range(30):
            _post(client, signal_id=f"NOTE-BF-{i}", symbol="NOTEBF", backfill=True,
                  ts=(datetime.now(timezone.utc) - timedelta(days=9)).isoformat())
        _, after_detail, _ = check_signal_volume(db)
        assert after_detail == before_detail          # thirty replayed rows moved nothing
    finally:
        db.close()


def test_updated_at_is_set_on_every_heartbeat_write(client, user_client):
    from app.database import SessionLocal
    from app.models.trading import Trade

    r = user_client.post("/api-access/keys/new", data={"label": "note", "permissions": "write"},
                         follow_redirects=False)
    key = r.text.split("data-new-key>")[1].split("<")[0]
    body = {"account_login": "52901228", "ticket": "NOTE-UPD-1", "symbol": "NOTEGOLD",
            "direction": "BUY", "lots": 0.1, "entry_price": 100.0}
    h = {"Authorization": f"Bearer {key}"}
    assert user_client.post("/api/v1/heartbeat/trade", headers=h, json=body).status_code == 200
    db = SessionLocal()
    t = db.query(Trade).filter_by(ticket="NOTE-UPD-1").one()
    first = t.updated_at
    db.close()
    assert first is not None
    assert user_client.post("/api/v1/heartbeat/trade", headers=h, json={**body, "sl": 99.0}).status_code == 200
    db = SessionLocal()
    t = db.query(Trade).filter_by(ticket="NOTE-UPD-1").one()
    assert t.updated_at >= first and t.sl == 99.0
    db.close()
