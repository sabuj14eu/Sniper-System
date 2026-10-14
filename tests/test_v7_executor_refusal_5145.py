"""v5.145 — an executor refusal is a verdict: v7 daab31b posts it with status
"error", gate=EXECUTOR-*, stage=executor and the HTTP code; the platform
files it as rejected, keeps v7's words, and the v7 page shows the gate, the
stage and the code. Before this the bridge's 403s had no row anywhere."""
from app.database import SessionLocal

H = {"X-Brain-Secret": "test-brain-secret"}


def test_an_executor_refusal_becomes_a_rejected_row_with_its_gate_and_code(client, user_client):
    from app.models.trading import DecisionEvent
    from app.services.v7_view import gate_distribution, gate_label, symbol_view

    db = SessionLocal()
    try:
        db.query(DecisionEvent).filter(DecisionEvent.symbol == "US30").delete()
        db.commit()
        r = client.post("/webhooks/brain/decision", headers=H, json={
            "system": "v7", "symbol": "US30", "direction": "BUY", "status": "error",
            "reason": "unauthorized", "gate": "EXECUTOR-UNAUTHORIZED", "stage": "executor",
            "executor_http": 403, "sensor_system": "AUTOLIVE", "_route": "independent_bot",
            "signal_id": "EXR-5145-1"})
        assert r.status_code == 200
        e = db.query(DecisionEvent).filter(DecisionEvent.symbol == "US30").order_by(DecisionEvent.id.desc()).first()
        assert e is not None and e.status == "rejected" and e.reason == "unauthorized"
        assert e.raw_payload["status"] == "error" and e.raw_payload["executor_http"] == 403    # v7's words kept
        assert gate_label(e) == "EXECUTOR-UNAUTHORIZED · executor (HTTP 403)"
        assert any(g["gate"].startswith("EXECUTOR-UNAUTHORIZED") and "US30" in g["symbols"] for g in gate_distribution(db))
        v = symbol_view(db, "US30")
        assert v["stance"] == "NO TRADE" and v["last_gate"] == "EXECUTOR-UNAUTHORIZED"
        assert v["last_stage"] == "executor" and v["last_executor_http"] == 403 and v["last_bot_status"] == "error"
        # v5.147 — a catch-all tag shows the reason's first clause beside it
        r4 = client.post("/webhooks/brain/decision", headers=H, json={
            "system": "v7", "symbol": "US30", "direction": "BUY", "status": "blocked",
            "reason": "source gate: pine_mirror refused: V7_SOURCE_GATE=council", "gate": "GATE-EQUITY-GUARD",
            "stance": "WAIT", "signal_id": "EXR-5145-4"})
        assert r4.status_code == 200
        e4 = db.query(DecisionEvent).filter(DecisionEvent.symbol == "US30").order_by(DecisionEvent.id.desc()).first()
        assert gate_label(e4) == "GATE-EQUITY-GUARD — source gate"
        r5 = client.post("/webhooks/brain/decision", headers=H, json={
            "system": "v7", "symbol": "US30", "direction": "SELL", "status": "rejected",
            "reason": "R:R 0.7 below minimum 1.0.", "gate": "GATE-RR", "signal_id": "EXR-5145-5"})
        assert r5.status_code == 200
        e5 = db.query(DecisionEvent).filter(DecisionEvent.symbol == "US30").order_by(DecisionEvent.id.desc()).first()
        assert gate_label(e5) == "GATE-RR"                                  # a specific tag stands alone
        # an older row without the keys still labels by its reason
        r2 = client.post("/webhooks/brain/decision", headers=H, json={
            "system": "v7", "symbol": "US30", "direction": "SELL", "status": "rejected",
            "reason": "GATE-RR R:R 0.7 below minimum 1.0", "signal_id": "EXR-5145-2"})
        assert r2.status_code == 200
        e2 = db.query(DecisionEvent).filter(DecisionEvent.symbol == "US30").order_by(DecisionEvent.id.desc()).first()
        assert gate_label(e2).startswith("GATE-RR")
    finally:
        db.close()
    page = user_client.get("/v7").text
    assert "EXECUTOR-UNAUTHORIZED" in page and "HTTP 403" in page and "executor" in page
    assert "an EXECUTOR-* gate is the bridge refusing a decided trade" in page
