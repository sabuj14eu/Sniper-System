"""v5.187 — the Signal Feed renders every mirrored verdict as a Telegram-shaped card, read-only."""
from app.database import SessionLocal
from app.models.trading import DecisionEvent


def _seed():
    db = SessionLocal()
    try:
        db.query(DecisionEvent).filter(DecisionEvent.signal_ref.like("FEED-%")).delete(synchronize_session=False)
        db.add(DecisionEvent(system="v7", symbol="BITCOIN", tf="15", direction="BUY", status="accepted", reason="",
                             signal_ref="FEED-1", raw_payload={
                                 "sensor_system": "AUTOLIVE", "route": "independent_bot", "stance": "TRADE",
                                 "gate": "PASSED", "entry": 79386.91, "sl": 79146.84643, "tp": 80818.7, "rr": 5.96,
                                 "signal_id": "FEED-1", "executed": True, "order_id": 555001,
                                 "independent_decision_id": "0123456789abcdef"}))
        db.add(DecisionEvent(system="v7", symbol="SILVER", tf="15", direction="SELL", status="blocked",
                             reason="source gate: pine_mirror refused: V7_SOURCE_GATE=council", signal_ref="FEED-2",
                             raw_payload={"sensor_system": "BSv18", "route": "pine_mirror", "stance": "REJECT",
                                          "gate": "GATE-SOURCE", "signal_id": "FEED-2"}))
        db.add(DecisionEvent(system="v7", symbol="GBPUSD", tf="15", direction="BUY", status="rejected",
                             reason="unauthorized", signal_ref="FEED-3",
                             raw_payload={"sensor_system": "AUTOLIVE", "route": "independent_bot", "stance": "ERROR",
                                          "gate": "EXECUTOR-UNAUTHORIZED", "stage": "executor", "executor_http": 403,
                                          "signal_id": "FEED-3"}))
        db.add(DecisionEvent(system="v18", symbol="GOLD", direction="BUY", status="rejected",
                             reason="council: RiskManager veto", signal_ref="FEED-4", raw_payload={"system": "BSv18"}))
        db.commit()
    finally:
        db.close()


def test_feed_shows_sender_door_levels_and_verdict(user_client):
    _seed()
    r = user_client.get("/feed")
    assert r.status_code == 200
    b = r.text
    assert "AUTOLIVE BUY signal" in b and "BITCOIN" in b
    assert "v7 auto-live engine (no Pine)" in b and "v7 found it itself, no alert" in b
    assert "79386.91" in b and "80818.7" in b and "ticket" in b and "555001" in b
    assert "GATE-SOURCE" in b and "nginx mirror of the Pine alert" in b and "Pine (TradingView) BSv18" in b
    assert "the ARM refused" in b and "bridge HTTP 403" in b
    assert "GOLD" in b and "the six-agent council" in b                         # a v18 row: its sensor is Pine BSv18, its door the council
    assert "UNKNOWN" in b                                                        # GOLD row has no levels: UNKNOWN, never 0


def test_feed_filters_by_arm_door_and_sensor(user_client):
    _seed()
    assert "FEED-4" in user_client.get("/feed?arm=v18").text
    assert "FEED-1" not in user_client.get("/feed?arm=v18").text
    r = user_client.get("/feed?door=independent_bot").text
    assert "FEED-1" in r and "FEED-3" in r and "FEED-2" not in r
    r = user_client.get("/feed?sensor=bsv18&arm=v7").text
    assert "FEED-2" in r and "FEED-1" not in r
    assert "FEED-2" in user_client.get("/feed?symbol=silver").text
    assert "No verdict rows match" in user_client.get("/feed?symbol=NOPE").text


def test_feed_needs_a_login(client):
    r = client.get("/feed", follow_redirects=False)
    assert r.status_code in (302, 303, 307, 401, 403)


def test_a_future_stamp_is_named_a_clock_fault_and_the_twin_has_no_door(user_client):
    from datetime import timedelta
    from app.models.user import utcnow
    db = SessionLocal()
    try:
        db.query(DecisionEvent).filter(DecisionEvent.signal_ref == "FEED-FUT").delete(synchronize_session=False)
        db.add(DecisionEvent(system="mt5", symbol="SILVER", tf="15m", direction="BUY", status="executed",
                             reason="", signal_ref="FEED-FUT", event_time=utcnow() + timedelta(minutes=118),
                             raw_payload={"system": "BS-MT5", "signal_id": "FEED-FUT", "entry": 52.748,
                                          "sl": 52.558, "tp": 53.444}))
        db.commit()
    finally:
        db.close()
    b = user_client.get("/feed?arm=mt5&symbol=SILVER").text
    assert "in the FUTURE" in b and "broker time read as UTC" in b and "-118 min ago" not in b
    assert "no door" in b and "EA journal posted straight to the platform" in b and "UNKNOWN (UNKNOWN)" not in b
