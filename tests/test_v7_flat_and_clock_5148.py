"""v5.148 — absent is UNKNOWN, empty is FLAT; broker truth names whose broker;
the MT5 sensor's own stamp ahead of the platform's receipt is CLOCK AHEAD."""
from datetime import timedelta

from app.database import SessionLocal
from app.models.user import utcnow

H = {"X-Brain-Secret": "test-brain-secret"}


def _post_hb(client, **payload):
    assert client.post("/webhooks/brain/artifact", headers=H, json={
        "kind": "v7_heartbeat", "generated_at": utcnow().isoformat(), **payload}).status_code == 200


def test_an_empty_reconciliation_with_the_bridge_ok_is_flat_measured(client, user_client):
    from app.services.v7_view import reconciliation, status

    db = SessionLocal()
    try:
        _post_hb(client, balance=1000.0, bridge_ok=True, account_login="52834417", reconciliation=[])
        rc = reconciliation(status(db))
        assert rc["state"] == "FLAT" and rc["rows"] == [] and "52834417 is FLAT, MEASURED" in rc["note"]
        page = user_client.get("/v7").text
        assert "FLAT · MEASURED" in page and "zero positions" in page
        # the same empty list while the bridge is DOWN is not a measurement
        _post_hb(client, balance=1000.0, bridge_ok=False, account_login="52834417", reconciliation=[])
        rc = reconciliation(status(db))
        assert rc["state"] == "UNKNOWN" and "not flat" in rc["note"]
        # and no key at all stays UNKNOWN, never all clear
        _post_hb(client, balance=1000.0, bridge_ok=True)
        rc = reconciliation(status(db))
        assert rc["state"] == "UNKNOWN" and "NOT the same as all clear" in rc["note"]
    finally:
        db.close()


def test_mt5_rows_stamped_ahead_of_receipt_read_clock_ahead(client):
    from app.models.trading import Signal, SignalEvent
    from app.services import routes as R

    db = SessionLocal()
    sid = "BSMT5-CLOCK-5148"
    try:
        ahead = int((utcnow() + timedelta(hours=3)).timestamp())          # TimeCurrent(): broker server time, UTC+3
        r = client.post("/webhooks/brain/signal", headers=H, json={
            "signal_id": sid, "system": "BS-MT5", "kind": "event", "event": "fired", "symbol": "XAUUSD",
            "direction": "BUY", "tf": "15", "entry": 2650.0, "sl": 2645.0, "tp": 2660.0, "pine_ver": "18.12",
            "fired_at": ahead, "ts": ahead, "status": "pending"})
        assert r.status_code == 200, r.text
        sn = R.sensors(db)["mt5"]
        assert sn["state"] == "CLOCK AHEAD" and sn["skew_h"] is not None and 2.9 <= sn["skew_h"] <= 3.1
        assert "TimeCurrent()" in sn["note"]
        assert any(f["kind"] == "mt5_clock_ahead" for f in R.sensor_findings(R.sensors(db)))
    finally:
        ids = [x.id for x in db.query(Signal).filter(Signal.signal_id == sid).all()]
        if ids:
            db.query(SignalEvent).filter(SignalEvent.signal_id.in_(ids)).delete(synchronize_session=False)
            db.query(Signal).filter(Signal.id.in_(ids)).delete(synchronize_session=False)
            db.commit()
        db.close()
