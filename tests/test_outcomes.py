"""v1.8.4 Scanner Outcome Tracking: forward returns computed after the fact
from closed candles only; stored permanently; honest sample-size labels."""

import time
from datetime import datetime, timedelta, timezone

H = {"X-Brain-Secret": "test-brain-secret"}


def _demo_uid():
    from app.database import SessionLocal
    from app.models.user import User

    db = SessionLocal()
    uid = db.query(User).filter_by(phone="+10000000001").first().id
    db.close()
    return uid


def _seed_candles(client, symbol, t0_epoch, closes, tf="15m"):
    """closes[i] becomes the close of the bar OPENING at t0 + i*900."""
    candles = [{"ts": t0_epoch + i * 900, "o": c, "h": c + 1, "l": c - 1, "c": c, "v": 100}
               for i, c in enumerate(closes)]
    r = client.post("/webhooks/brain/candles", headers=H,
                    json={"symbol": symbol, "tf": tf, "candles": candles})
    assert r.status_code == 200
    return r.json()["stored"]


def test_outcomes_computed_from_closed_candles_only(client):
    from app.database import SessionLocal
    from app.models.trading import ScanObservation
    from app.services.outcomes import compute_outcomes

    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    t0 = now - timedelta(hours=2)  # observation 2h ago: +15m/+1h answerable, +4h/+1d not
    start = t0 - timedelta(minutes=30)
    # Bars every 15m from t0-30m: baseline 100 at obs time, rising afterwards.
    epoch = int(start.timestamp())
    closes = [100, 100, 101, 102, 103, 104, 105, 106, 107, 108]
    stored = _seed_candles(client, "OBSX", epoch, closes)
    assert stored > 0

    db = SessionLocal()
    uid = _demo_uid()
    obs_buy = ScanObservation(user_id=uid, scan_name="Test Pullback", symbol="OBSX", tf="15m",
                              zone="BUY ZONE", score=80,
                              snapshot={"last_close": 100.0, "atr": 2.0}, created_at=t0)
    obs_sell = ScanObservation(user_id=uid, scan_name="Test Pullback", symbol="OBSX", tf="15m",
                               zone="SELL ZONE", score=70,
                               snapshot={"last_close": 100.0, "atr": 2.0}, created_at=t0)
    db.add_all([obs_buy, obs_sell])
    db.commit()
    ids = (obs_buy.id, obs_sell.id)

    touched = compute_outcomes(db, now=now)
    assert touched >= 2
    b = db.get(ScanObservation, ids[0])
    s = db.get(ScanObservation, ids[1])

    # +1h horizon: price rose 100 -> favorable for BUY, unfavorable for SELL.
    assert b.outcomes["1h"]["pct"] > 0
    assert b.outcomes["1h"]["fav"] > 0
    assert s.outcomes["1h"]["fav"] < 0            # same move, opposite verdict
    assert b.outcomes["1h"]["r"] is not None      # ATR-normalized
    # +4h and +1d horizons have NOT passed -> pending, never guessed.
    assert "4h" not in b.outcomes and "1d" not in b.outcomes
    assert b.outcome_status == "partial"

    # Permanence: outcomes are never recomputed once written.
    frozen = dict(b.outcomes["1h"])
    compute_outcomes(db, now=now + timedelta(minutes=5))
    db.expire_all()
    assert db.get(ScanObservation, ids[0]).outcomes["1h"] == frozen
    db.close()


def test_outcomes_market_closed_uses_frozen_price(client):
    """If no bar covered the horizon (market closed), the last known close IS
    the price — never interpolated, never invented."""
    from app.database import SessionLocal
    from app.models.trading import ScanObservation
    from app.services.outcomes import compute_outcomes

    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    t0 = now - timedelta(days=2)
    epoch = int((t0 - timedelta(minutes=30)).timestamp())
    # Only two bars around the observation; nothing afterwards (market closed).
    _seed_candles(client, "OBSY", epoch, [50, 50])

    db = SessionLocal()
    obs = ScanObservation(user_id=_demo_uid(), scan_name="Closed Mkt", symbol="OBSY", tf="15m",
                          zone="BUY ZONE", snapshot={"last_close": 50.0}, created_at=t0)
    db.add(obs)
    db.commit()
    compute_outcomes(db, now=now)
    db.expire_all()
    obs = db.get(ScanObservation, obs.id)
    assert obs.outcomes["1h"]["pct"] == 0.0  # price frozen at last close
    db.close()


def test_outcomes_page_marks_low_sample(user_client):
    page = user_client.get("/scanner/outcomes")
    assert page.status_code == 200
    assert "Scanner Outcomes" in page.text
    assert "never executes" in page.text
    # The handful of observations above is far below n=20.
    assert "LOW SAMPLE" in page.text
