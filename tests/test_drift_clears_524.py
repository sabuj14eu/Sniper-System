"""v5.24 — the drift banner says WHEN it clears and WHAT sits inside the
move; it stops promising that a reload can clear it."""
import pathlib
from datetime import datetime, timedelta, timezone


def _bars(client, sym, base, last_min_ago):
    import time

    H = {"X-Brain-Secret": "test-brain-secret"}
    end = int(time.time()) - last_min_ago * 60
    rows = [{"ts": end - (30 - i) * 900, "o": base, "h": base + 1, "l": base - 1,
             "c": base, "v": 1} for i in range(30)]
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": sym, "tf": "15m", "candles": rows}).status_code == 200


def test_drift_names_the_next_15m_close_and_a_release_in_the_window(client):
    from app.database import SessionLocal
    from app.models.trading import EconomicEvent
    from app.services.desk import reference_drift

    _bars(client, "ZDRIFT", 4446.0, last_min_ago=2)
    db = SessionLocal()
    try:
        newest = datetime.now(timezone.utc)
        db.add(EconomicEvent(title="ISM Services PMI", impact="high",
                             currency="USD", event_time=newest - timedelta(minutes=5),
                             affected_symbols=["ZDRIFT"]))
        db.commit()
        d = reference_drift(db, "ZDRIFT", ref_price=4426.0, atr_val=8.0)   # 2.5 ATR away
        assert d["state"] == "MOVED"
        assert d["clears_at"] is not None and d["clears_at"].minute % 15 == 0
        assert d["clears_at"] > d["latest_bar_ts"]
        assert d["event_in_window"]["title"] == "ISM Services PMI"
        ok = reference_drift(db, "ZDRIFT", ref_price=4446.0, atr_val=8.0)
        assert ok["state"] == "OK" and "clears_at" in ok
        unk = reference_drift(db, "ZDRIFT", ref_price=None, atr_val=8.0)
        assert unk["state"] == "UNKNOWN" and unk["event_in_window"] is None
    finally:
        db.query(EconomicEvent).filter_by(title="ISM Services PMI").delete()
        db.commit()
        db.close()


def test_the_banner_no_longer_promises_a_reload_can_clear_it():
    src = pathlib.Path("app/templates/dash/desk.html").read_text()
    assert "the page reloads itself; this banner clears" not in src
    assert "REFRESH REQUIRED" not in src
    assert "WAITING FOR THE NEXT 15m CLOSE" in src
    assert "cannot clear before then" in src
    assert "every lane's own verdict below is unchanged by this banner" in src
