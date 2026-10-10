"""v5.125 — the Evidence Lab is a snapshot, not a request; the sensor is a
now-fact and an EA row is never Pine.
"""
from datetime import datetime, timedelta, timezone

from tests.test_routes_5115 import H


def test_an_ea_row_is_never_the_pine_sensor_and_a_future_stamp_is_a_clock_fault(client):
    from app.database import SessionLocal
    from app.models.trading import Signal
    from app.models.user import utcnow
    from app.services import routes as R

    assert R._is_pine({"fired_at": 1790000000000}, "NQ-EA") is False          # the metal/crypto EA
    assert R._is_pine({"fired_at": 1790000000000, "system": "NQ-EA"}) is False
    assert R._is_pine({"pine_ver": "18.13.1"}, "BSv18") is True
    assert R._is_pine({"fired_at": 1790000000000}, "v7") is True
    assert R._is_pine({"pine_ver": "session_caller", "origin": "session_caller"}, "BSv18") is False
    db = SessionLocal()
    try:
        # an EA row posted a minute ago with a server-time stamp must not make the sensor HEARD
        r = client.post("/webhooks/brain/signal", headers=H, json={
            "signal_id": "NQ:SOLUSD:NQ-S-5125", "system": "NQ-EA", "symbol": "SOL", "direction": "SELL",
            "entry": 100.0, "sl": 101.0, "tp1": 98.0, "status": "pending",
            "fired_at": int((utcnow() + timedelta(hours=3)).timestamp() * 1000)})
        assert r.status_code == 200
        sn = R.sensors(db)
        assert sn["pine"]["signal_id"] != "NQ:SOLUSD:NQ-S-5125"
        # a Pine-arm row stamped in the future reads CLOCK AHEAD, never HEARD
        db.add(Signal(signal_id="PINE-AHEAD-5125", system="BSv18", symbol="GOLD", direction="BUY",
                      status="approved", raw_payload={"pine_ver": "18.13.1"},
                      created_at=utcnow() + timedelta(hours=2)))
        db.commit()
        sn = R.sensors(db)
        assert sn["pine"]["signal_id"] == "PINE-AHEAD-5125" and sn["pine"]["state"] == "CLOCK AHEAD"
        assert "AHEAD" in sn["pine"]["note"]
        db.query(Signal).filter(Signal.signal_id == "PINE-AHEAD-5125").delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def test_who_spoke_last_is_a_now_fact_whatever_window_the_board_measures(client):
    from app.database import SessionLocal
    from app.services import routes as R

    old = datetime(2026, 9, 10, tzinfo=timezone.utc)
    db = SessionLocal()
    try:
        b = R.board(db, since=old, until=old + timedelta(days=7))      # the completed September window
    finally:
        db.close()
    sn = b["sensors"]
    assert sn["pine"]["age_h"] is None or sn["pine"]["age_h"] >= 0      # never -553.8h
    assert sn["alerts"]["state"] != "UNKNOWN" or sn["alerts"]["days_left"] is None
    if sn["alerts"]["days_left"] is not None:
        assert sn["alerts"]["days_left"] <= 70                           # counted from now, not from September


def test_the_evidence_lab_is_served_from_a_snapshot(user_client, monkeypatch):
    import threading

    from app.database import SessionLocal
    from app.services import evidence_lab as EL

    # under pytest the lab computes inline and the page renders with its age line
    page = user_client.get("/evidence")
    assert page.status_code == 200 and 'id="evidence-snapshot"' in page.text and "snapshot computed" in page.text
    # outside pytest a cold read returns None at once and starts the thread; the warmed snapshot is served after
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    with EL._LAB_LOCK:
        EL._LAB.update({"at": None, "value": None, "running": False, "error": ""})
    db = SessionLocal()
    try:
        from app.models.platform import SystemSetting

        db.query(SystemSetting).filter_by(key=EL.KEY_LAB_SNAPSHOT).delete(synchronize_session=False)   # v5.127: cold means no shared row either
        db.commit()
        assert EL.lab_cached(db) is None
        for t in [x for x in threading.enumerate() if x.name == "evidence-lab"]:
            t.join(timeout=120)                   # never leave a scanning thread behind for the next test
            assert not t.is_alive()
        snap = EL.lab_cached(db)
        assert snap is not None and snap["lab_state"] == "FRESH" and snap["lab_age_s"] >= 0
        assert EL.warm_lab() == "fresh"
        monkeypatch.setenv("PYTEST_CURRENT_TEST", "x")
        assert EL.warm_lab() == "inline"         # the sweeper never starts a thread under pytest
    finally:
        db.close()
        with EL._LAB_LOCK:
            EL._LAB.update({"at": None, "value": None, "running": False, "error": ""})
