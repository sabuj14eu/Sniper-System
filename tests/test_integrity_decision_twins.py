"""`decision_events` — 213 exact twins in 90 days on the box (3 Dec 2026), long after the v5.38 idempotent ingest.

The identity check (`_decision_seen`) asks the DATABASE, and the session does not autoflush: two items with the
same identity inside ONE posted batch were both stored, because the first was still pending when the second
asked. The executor-outcome cron posts batches.
"""
H = {"X-Brain-Secret": "test-brain-secret"}


def _count(sid):
    from app.database import SessionLocal
    from app.models.trading import DecisionEvent

    db = SessionLocal()
    try:
        return db.query(DecisionEvent).filter_by(signal_ref=sid).count()
    finally:
        db.close()


def _outcome(sid, ticket):
    return {"kind": "executor_outcome", "witness": "executor", "system": "v18", "symbol": "TWINGOLD",
            "direction": "SELL", "status": "executed", "executor_status": "closed", "signal_id": sid, "ticket": ticket,
            "executor_account": "52901228", "outcome": "TP", "pnl_net": 5.98, "ts": "2026-09-11T10:30:00Z"}


def test_the_same_identity_twice_in_one_batch_is_one_row(client):
    batch = [_outcome("TWIN-BATCH-1", "777001"), _outcome("TWIN-BATCH-1", "777001"), _outcome("TWIN-BATCH-1", "777002")]
    r = client.post("/webhooks/brain/decision", headers=H, json=batch)
    assert r.json() == {"ok": True, "stored": 2, "skipped": 1}, r.text
    assert _count("TWIN-BATCH-1") == 2


def test_a_v7_decision_id_twice_in_one_batch_is_one_row_and_live_gates_stay_append_only(client):
    v7 = {"system": "v7", "symbol": "TWINGOLD", "direction": "BUY", "status": "rejected", "signal_id": "TWIN-BATCH-2",
          "decision_id": "0123456789abcdef", "reason": "grade D", "ts": "2026-09-11T10:30:00Z"}
    live = {"system": "v7", "symbol": "TWINGOLD", "direction": "BUY", "status": "rejected", "signal_id": "TWIN-BATCH-3",
            "reason": "grade D below threshold"}
    r = client.post("/webhooks/brain/decision", headers=H, json=[v7, dict(v7), live, dict(live)])
    assert r.json() == {"ok": True, "stored": 3, "skipped": 1}, r.text
    assert _count("TWIN-BATCH-2") == 1
    assert _count("TWIN-BATCH-3") == 2            # no identity: said twice, stored twice (v5.38, unchanged)


def test_the_existing_tool_says_what_it_does_not_cover(client, capsys):
    """Rows with no identity that share (signal_ref, status, event_time) are what the integrity query counts and
    what `dedupe_decision_twins` never touches. Its dry run now prints that number instead of staying silent."""
    live = {"system": "v7", "symbol": "TWINGOLD", "direction": "BUY", "status": "rejected", "signal_id": "TWIN-BATCH-4",
            "reason": "grade D below threshold", "ts": "2026-09-11T10:30:00Z"}
    for _ in range(2):
        client.post("/webhooks/brain/decision", headers=H, json=live)
    from scripts import dedupe_decision_twins as tool

    assert tool.main([]) == 0
    out = capsys.readouterr().out
    assert "NOT covered" in out and "no identity" in out
    assert _count("TWIN-BATCH-4") == 2
