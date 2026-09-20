"""v5.38 — a re-posted outcome or reconstruction row is ONE row.

The executor-outcome cron re-sends every 10 minutes; the reconstruction
can be replayed. `/webhooks/brain/decision` appended one row per post.
Now: rows that carry an identity (executor_outcome by signal+ticket,
backfill by signal+status+ts) are stored once and re-posts are counted
as skipped; live gate decisions stay append-only; the soak counts
outcome rows apart and never as duplicate decisions; the dedupe script
removes pre-v5.38 twins with every field in audit_log first.
"""
from datetime import datetime, timedelta, timezone

H = {"X-Brain-Secret": "test-brain-secret"}


def _outcome(client, sid, ticket, **extra):
    body = {"kind": "executor_outcome", "witness": "executor", "system": "v18",
            "symbol": "TWINGOLD", "direction": "SELL", "status": "executed",
            "executor_status": "closed", "signal_id": sid, "ticket": ticket,
            "executor_account": "52901228", "outcome": "TP", "pnl_net": 5.98,
            "exit_reason": "take_profit", "closed_at": "2026-09-11T12:31:08Z",
            "ts": "2026-09-11T10:30:00Z", **extra}
    r = client.post("/webhooks/brain/decision", headers=H, json=body)
    assert r.status_code == 200, r.text
    return r.json()


def _count(sid):
    from app.database import SessionLocal
    from app.models.trading import DecisionEvent

    db = SessionLocal()
    try:
        return db.query(DecisionEvent).filter_by(signal_ref=sid).count()
    finally:
        db.close()


def test_a_re_posted_outcome_is_one_row_and_a_second_ticket_is_another(client):
    assert _outcome(client, "TWIN-O1", "1925764907") == {"ok": True, "stored": 1, "skipped": 0}
    assert _outcome(client, "TWIN-O1", "1925764907") == {"ok": True, "stored": 0, "skipped": 1}
    assert _outcome(client, "TWIN-O1", "1925764907", pnl_net=6.0)["skipped"] == 1   # same identity
    assert _outcome(client, "TWIN-O1", "1925764999")["stored"] == 1                # a second ticket
    assert _count("TWIN-O1") == 2


def test_a_replayed_reconstruction_row_is_one_row_but_live_gates_stay_append_only(client):
    body = {"system": "v18", "symbol": "TWINGOLD", "direction": "BUY", "status": "rejected",
            "signal_id": "TWIN-B1", "backfill": True, "reconstructed": True,
            "reason": "weekly AI budget exhausted", "ts": "2026-09-03T09:00:00Z"}
    assert client.post("/webhooks/brain/decision", headers=H, json=body).json()["stored"] == 1
    assert client.post("/webhooks/brain/decision", headers=H, json=body).json()["skipped"] == 1
    assert _count("TWIN-B1") == 1
    live = {"system": "v7", "symbol": "TWINGOLD", "direction": "BUY", "status": "rejected",
            "signal_id": "TWIN-L1", "reason": "grade D below threshold"}
    for _ in range(2):
        assert client.post("/webhooks/brain/decision", headers=H, json=live).json()["stored"] == 1
    assert _count("TWIN-L1") == 2                    # said twice, stored twice


def test_the_soak_counts_outcome_rows_apart_never_as_duplicate_decisions(client):
    from app.database import SessionLocal
    from app.services.soak import dim_duplicates

    r = client.post("/webhooks/brain/signal", headers=H, json={
        "signal_id": "TWIN-S1", "system": "v18", "symbol": "TWINGOLD", "direction": "SELL",
        "entry": 100.0, "sl": 99.0, "tp1": 103.0, "status": "executed",
        "council": {"approve": 6, "total": 6}})
    assert r.status_code == 200
    _outcome(client, "TWIN-S1", "1925700001")
    now = datetime.now(timezone.utc) + timedelta(seconds=1)
    db = SessionLocal()
    try:
        d = dim_duplicates(db, {"since": now - timedelta(hours=1), "until": now})
        assert not any(f["kind"] == "duplicate_decision" and f["ref"] == "TWIN-S1" for f in d["findings"])
        assert "executor-outcome rows" in d["detail"]
    finally:
        db.close()


def test_the_dedupe_script_removes_pre_538_twins_with_every_field_in_audit_log(client):
    from app.database import SessionLocal
    from app.models.trading import DecisionEvent
    from app.models.user import AuditLog
    from scripts.dedupe_decision_twins import find_twins, run

    db = SessionLocal()
    try:
        # a pre-v5.38 twin, planted directly (the ingest refuses it now)
        src = db.query(DecisionEvent).filter_by(signal_ref="TWIN-O1").order_by(DecisionEvent.id).first()
        twin = DecisionEvent(system=src.system, symbol=src.symbol, direction=src.direction,
                             status=src.status, reason=src.reason, signal_ref=src.signal_ref,
                             raw_payload=dict(src.raw_payload), event_time=src.event_time)
        db.add(twin)
        db.commit()
        twin_id = twin.id
        groups = find_twins(db)
        assert any(twin_id in [r.id for r in g] for g in groups)
        dry = run(db, apply=False)
        assert any(r["id"] == twin_id for r in dry["removed"])
        assert db.get(DecisionEvent, twin_id) is not None            # dry run touched nothing
        applied = run(db, apply=True)
        assert any(r["id"] == twin_id and r["kept_id"] == src.id for r in applied["removed"])
        assert db.get(DecisionEvent, twin_id) is None
        log = (db.query(AuditLog).filter_by(action="decision_twin_removed")
               .order_by(AuditLog.id.desc()).first())
        assert log is not None and f'"kept_id": {src.id}' in log.detail and "1925764907" in log.detail
        assert run(db, apply=True)["removed"] == []                    # idempotent
    finally:
        db.close()
