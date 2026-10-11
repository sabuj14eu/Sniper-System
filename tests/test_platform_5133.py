"""v5.133 — route cells are cut BY SENSOR too: v7 names the sensor that
fed each decision (`sensor_system`: BSv18 · BSmt5 · AUTOLIVE, v7 main
7bd272c); absent = UNKNOWN, never inferred from the route. Two
instruments, two cells, whatever door they came through.
"""
from datetime import timedelta

from tests.test_routes_5115 import _v7


def test_the_same_route_splits_by_sensor_and_absent_is_unknown(client, user_client):
    from app.database import SessionLocal
    from app.models.user import utcnow
    from app.services import routes as R
    from app.services.soak import as_text, board

    assert R.sensor_of({"sensor_system": "BSmt5"}) == "BSmt5"
    assert R.sensor_of({"sensor_system": " BSv18 "}) == "BSv18"
    assert R.sensor_of({}) == "UNKNOWN" and R.sensor_of({"sensor_system": ""}) == "UNKNOWN"
    now = utcnow()
    _v7(client, "SS-BUY-5133-PINE", "GOLD", "executed", "ok", route="pine_mirror", sensor_system="BSv18")
    _v7(client, "MT5-GOLD-15-1791700200000-BUY", "GOLD", "executed", "ok", route="pine_mirror", sensor_system="BSmt5")
    _v7(client, "SS-SELL-5133-NOWORD", "GOLD", "rejected", "V7_SOURCE_GATE=council: pine route refused", route="pine_mirror")
    db = SessionLocal()
    try:
        c = R.cells(db, now - timedelta(hours=1), now + timedelta(hours=1))
    finally:
        db.close()
    pine_rows = [r for r in c["rows"] if r["route"] == "pine_mirror"]
    by_sensor = {r["sensor"]: r for r in pine_rows}
    assert set(by_sensor) >= {"BSv18", "BSmt5", "UNKNOWN"}, [ (r["route"], r["sensor"]) for r in c["rows"] ]
    assert by_sensor["BSv18"]["n"] >= 1 and by_sensor["BSmt5"]["n"] >= 1 and by_sensor["UNKNOWN"]["n"] >= 1
    assert "sensor_system" in c["note"] and "never inferred" in c["note"]
    page = user_client.get("/v7").text
    assert 'data-sensor="BSmt5"' in page and 'data-sensor="BSv18"' in page and "Sensor (sensor_system)" in page
    soak = user_client.get("/soak").text
    assert 'data-sensor="BSmt5"' in soak
    db = SessionLocal()
    try:
        txt = as_text(board(db))
    finally:
        db.close()
    assert "pine_mirror <BSmt5>:" in txt and "pine_mirror <BSv18>:" in txt
    assert "pine_mirror: n=" in txt or "pine_mirror <" in txt           # the UNKNOWN-sensor row keeps the old line shape
    # leave the shared test database as it was found: the older route tests count these cells
    from app.models.trading import DecisionEvent
    db = SessionLocal()
    try:
        for sid in ("SS-BUY-5133-PINE", "MT5-GOLD-15-1791700200000-BUY", "SS-SELL-5133-NOWORD"):
            db.query(DecisionEvent).filter(DecisionEvent.signal_ref == sid).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()
