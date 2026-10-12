"""v5.132 — the MT5 sensor (BSmt5) is the THIRD arm and the third sensor:
its own population, its own clock, never pooled with Pine (Shyam's
decision 2026-10-11; contract §8).
"""
from datetime import timedelta

from tests.test_routes_5115 import H


def test_bsmt5_is_its_own_arm_and_never_the_pine_sensor(client, user_client):
    from app.database import SessionLocal
    from app.models.trading import Signal
    from app.models.user import utcnow
    from app.routers.webhooks import normalize_system
    from app.services import routes as R
    from app.services.soak import as_text, board

    for spelling in ("BSmt5", "bsmt5", "BSMT5", "mt5-sensor"):
        assert normalize_system(spelling) == "mt5"
    assert normalize_system("BSv18ULTIMATE") == "v18" and normalize_system("BSv7") == "v7"
    db = SessionLocal()
    try:
        before = R.sensors(db)
        assert before["mt5"]["state"] == "NEVER HEARD" and "not a finding" in before["mt5"]["note"]
        assert all(f["kind"] not in ("mt5_silent", "mt5_clock_ahead") for f in R.sensor_findings(before))
        pine_before = before["pine"]["signal_id"]
        # the first MT5-sensor row through the brain's door, the Pine contract plus its own name
        body = {"signal_id": "MT5-GOLD-15-1791700200000-BUY", "system": "BSmt5", "signal": "SMART_SCALP",
                "direction": "BUY", "symbol": "GOLD", "tf": "15", "entry": 2650.0, "sl": 2645.0, "tp": 2660.0,
                "tp1": 2655.0, "tp2": 2660.0, "rr": 2.0, "grade": "A", "pine_ver": "mt5-sensor-0.1",
                "payload_schema": 2, "account": "53081172", "bar_ts": 1791700200000,
                "fired_at": int(utcnow().timestamp() * 1000), "status": "pending"}
        r = client.post("/webhooks/brain/signal", headers=H, json=body)
        assert r.status_code == 200, r.text
        row = db.query(Signal).filter_by(signal_id="MT5-GOLD-15-1791700200000-BUY").first()
        assert row is not None and row.system == "mt5"                      # the third arm, by the ingest's normaliser
        assert row.raw_payload["payload_schema"] == 2 and row.raw_payload["bar_ts"] == 1791700200000   # unknown keys pass through
        assert R._is_pine(row.raw_payload, row.system) is False             # an MT5 row is never a Pine alert
        sn = R.sensors(db)
        assert sn["mt5"]["state"] == "HEARD" and sn["mt5"]["pine_ver"] == "mt5-sensor-0.1" and sn["mt5"]["account"] == "53081172"
        assert sn["pine"]["signal_id"] == pine_before                       # Pine's own clock did not move
        # both pages name it; the soak text carries it
        page = user_client.get("/v7").text
        assert 'data-mt5-sensor="HEARD"' in page and "mt5-sensor-0.1" in page
        assert 'data-mt5-sensor="HEARD"' in user_client.get("/soak").text
        assert "MT5 HEARD" in as_text(board(db))
        # the sensor-version table sees the third instrument (MIXED by design, never pooled)
        from app.services.evidence_integrity import sensor_versions
        vers = {v["version"]: v for v in sensor_versions(db)["versions"]}
        assert "mt5 · mt5-sensor-0.1" in vers and vers["mt5 · mt5-sensor-0.1"]["arm"] == "mt5"
        # v5.134 — the box's first MT5 row said pine_ver "18.12": it must NOT merge into Pine's 18.12 bucket
        pine_1812 = vers.get("18.12", {}).get("n", 0)
        r2 = client.post("/webhooks/brain/signal", headers=H, json={**body, "signal_id": "PB-BUY-91565200-MT5TEST",
                                                                      "pine_ver": "18.12", "symbol": "US30"})
        assert r2.status_code == 200
        vers2 = {v["version"]: v for v in sensor_versions(db)["versions"]}
        assert vers2["mt5 · 18.12"]["n"] >= 1 and vers2["mt5 · 18.12"]["arm"] == "mt5"
        assert vers2.get("18.12", {}).get("n", 0) == pine_1812            # Pine's own bucket did not grow
        db.query(Signal).filter(Signal.signal_id == "PB-BUY-91565200-MT5TEST").delete(synchronize_session=False)
        db.commit()
        # silence on the third clock is its own finding; a future stamp is a clock fault, said as such
        later = R.sensors(db, now=utcnow() + timedelta(hours=R.MT5_SILENT_AFTER_H + 1))
        assert later["mt5"]["state"] == "SILENT" and any(f["kind"] == "mt5_silent" for f in R.sensor_findings(later))
        row.created_at = utcnow() + timedelta(hours=2)
        db.commit()
        ahead = R.sensors(db)
        assert ahead["mt5"]["state"] == "CLOCK AHEAD" and "TimeGMT" in ahead["mt5"]["note"]
        assert any(f["kind"] == "mt5_clock_ahead" for f in R.sensor_findings(ahead))
    finally:
        db.query(Signal).filter(Signal.signal_id == "MT5-GOLD-15-1791700200000-BUY").delete(synchronize_session=False)
        db.commit()
        db.close()
