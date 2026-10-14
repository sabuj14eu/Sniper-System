"""v5.146 — the EA as it is (bot side read the source, 18.12-mt5.2): it posts to
THIS platform's /webhooks/brain/signal as system "BS-MT5", kind "event",
pine_ver "18.12", header X-Brain-Secret. Pinned here: any spelling that
carries "mt5" is the MT5 arm and the sensor line hears it; a secret that
arrives in a body is stored as *** and never verbatim; signal_id stays
required (422 without it, the row never silently vanishes)."""
from app.database import SessionLocal
from app.models.user import utcnow

H = {"X-Brain-Secret": "test-brain-secret"}


def test_bs_mt5_event_is_heard_as_the_mt5_arm_and_a_body_secret_is_redacted(client, user_client):
    from app.models.platform import WebhookLog
    from app.models.trading import Signal
    from app.routers.webhooks import normalize_system
    from app.services import routes as R

    for spelling in ("BS-MT5", "bs_mt5", "BSmt5"):
        assert normalize_system(spelling) == "mt5"
    db = SessionLocal()
    try:
        body = {"signal_id": "BSMT5-EV-5146-1", "system": "BS-MT5", "kind": "event", "event": "fired",
                "pine_ver": "18.12", "signal": "SMART_SCALP", "direction": "BUY", "symbol": "XAUUSD",
                "tf": "15", "entry": 2650.0, "sl": 2645.0, "tp": 2660.0, "grade": "A",
                "gate": "ALGO TRADING OFF", "account": "53081172",
                "fired_at": int(utcnow().timestamp() * 1000), "status": "pending",
                "secret": "the-ea-put-it-in-the-body"}
        r = client.post("/webhooks/brain/signal", headers=H, json=body)
        assert r.status_code == 200, r.text
        row = db.query(Signal).filter_by(signal_id="BSMT5-EV-5146-1").first()
        assert row is not None and row.system == "mt5" and row.symbol == "GOLD"
        assert row.raw_payload["system"] == "BS-MT5" and row.raw_payload["kind"] == "event"   # verbatim label kept
        assert row.raw_payload["secret"] == "***"                                              # never the value
        log = db.query(WebhookLog).filter_by(endpoint="/webhooks/brain/signal").order_by(WebhookLog.id.desc()).first()
        assert log is not None and log.payload.get("secret") == "***"
        sn = R.sensors(db)
        assert sn["mt5"]["state"] == "HEARD" and sn["mt5"]["signal_id"] == "BSMT5-EV-5146-1"
        assert sn["mt5"]["pine_ver"] == "18.12" and sn["mt5"]["account"] == "53081172"
        # without signal_id the platform refuses loudly, it never stores a nameless row
        r2 = client.post("/webhooks/brain/signal", headers=H, json={"system": "BS-MT5", "symbol": "XAUUSD"})
        assert r2.status_code == 422
        # the secret belongs in the header: a body secret alone is not authentication
        r3 = client.post("/webhooks/brain/signal", json={"signal_id": "BSMT5-EV-5146-2", "system": "BS-MT5",
                                                         "symbol": "XAUUSD", "secret": "test-brain-secret"})
        assert r3.status_code == 401
        page = user_client.get("/v7").text
        assert 'data-mt5-sensor="HEARD"' in page
    finally:
        # leave the shared test database as found: the 5132 test expects NEVER HEARD first
        from app.models.trading import SignalEvent
        ids = [x.id for x in db.query(Signal).filter(Signal.signal_id.in_(("BSMT5-EV-5146-1", "BSMT5-EV-5146-2"))).all()]
        if ids:
            db.query(SignalEvent).filter(SignalEvent.signal_id.in_(ids)).delete(synchronize_session=False)
            db.query(Signal).filter(Signal.id.in_(ids)).delete(synchronize_session=False)
            db.commit()
        db.close()
