"""v4.8 — SPREAD AT DECISION TIME: the last Phase-1 dataset field.

The bot box now samples the live MT5 tick at decision time and ships it on
the bias heartbeat (`spread`, `spread_points`, `spread_source`). This file
locks the platform half:

  - it is INGESTED with its own timestamp (a spread ages in minutes, so it
    may not inherit the bias clock);
  - it is RECORDED on lane observations while fresh;
  - a STALE or MISSING sample records as UNKNOWN — never 0.0, never the
    last known value carried forward (Freshness Law: an old spread is not
    a tight spread);
  - the Phase-1 coverage panel tells the truth about which state we're in.
"""
from datetime import timedelta

H = {"X-Brain-Secret": "test-brain-secret"}


def _post_bias(client, symbol, **extra):
    body = {"symbol": symbol, "trend": "bullish", "confidence": 70, **extra}
    r = client.post("/webhooks/brain/bias", headers=H, json=[body])
    assert r.status_code == 200, r.text


def test_the_spread_is_ingested_with_its_own_provenance(client):
    from app.database import SessionLocal
    from app.models.trading import MarketBias

    _post_bias(client, "SPRDSYM", spread=0.1, spread_points=10,
               spread_source="mt5_tick_at_decision")
    db = SessionLocal()
    b = db.query(MarketBias).filter_by(symbol="SPRDSYM").one()
    assert b.spread == 0.1 and b.spread_points == 10
    assert b.spread_source == "mt5_tick_at_decision"
    assert b.spread_at is not None            # its OWN clock, not the bias one
    db.close()


def test_a_heartbeat_without_spread_leaves_it_absent_not_zero(client):
    """The single most dangerous rounding in this whole feature: 0.0 spread
    means 'free to trade', UNKNOWN means 'we do not know'."""
    from app.database import SessionLocal
    from app.models.trading import MarketBias

    _post_bias(client, "SPRDNONE")
    db = SessionLocal()
    b = db.query(MarketBias).filter_by(symbol="SPRDNONE").one()
    assert b.spread is None and b.spread_points is None
    assert b.spread_at is None
    db.close()


def test_a_fresh_spread_is_offered_and_a_stale_one_is_unknown(client):
    from app.database import SessionLocal
    from app.models.trading import MarketBias
    from app.models.user import utcnow
    from app.services.collector import SPREAD_MAX_AGE_MIN, current_spread

    _post_bias(client, "SPRDAGE", spread=0.25, spread_points=25,
               spread_source="mt5_tick_at_decision")
    db = SessionLocal()
    fresh = current_spread(db, "SPRDAGE")
    assert fresh["state"] == "LIVE" and fresh["spread"] == 0.25
    assert fresh["source"] == "mt5_tick_at_decision"

    b = db.query(MarketBias).filter_by(symbol="SPRDAGE").one()
    b.spread_at = utcnow() - timedelta(minutes=SPREAD_MAX_AGE_MIN + 5)
    db.commit()
    old = current_spread(db, "SPRDAGE")
    assert old["state"] == "STALE"
    assert old["spread"] is None               # NOT the last known value
    assert str(SPREAD_MAX_AGE_MIN) in old["note"]

    missing = current_spread(db, "NOSUCHSYMBOL")
    assert missing["state"] == "UNKNOWN" and missing["spread"] is None
    db.close()


def test_a_recorded_observation_carries_the_live_spread(client):
    """End to end: heartbeat → lane_observations.spread. This is the field
    that closes Phase 1 §3."""
    import time

    from app.database import SessionLocal
    from app.models.trading import LaneObservation
    from app.services.collector import observe

    end = int(time.time())
    candles, price = [], 300.0
    for i in range(220):
        target = 300.0 + i * 0.6 + (i % 5) * 0.1
        candles.append({"ts": end - (221 - i) * 900, "o": price,
                        "h": max(price, target) * 1.001,
                        "l": min(price, target) * 0.999, "c": target, "v": 200})
        price = target
    client.post("/webhooks/brain/candles", headers=H,
                json={"symbol": "SPRDOBS", "tf": "15m", "candles": candles})
    _post_bias(client, "SPRDOBS", spread=0.4, spread_points=40,
               spread_source="mt5_tick_at_decision")

    db = SessionLocal()
    db.query(LaneObservation).filter_by(symbol="SPRDOBS").delete()
    db.commit()
    observe(db, "SPRDOBS", {"tf": "15m", "lookback": 12, "engine": "scalp-v1"})
    db.commit()
    row = db.query(LaneObservation).filter_by(symbol="SPRDOBS").one()
    assert row.spread == 0.4
    db.query(LaneObservation).filter_by(symbol="SPRDOBS").delete()
    db.commit()
    db.close()


def test_the_coverage_panel_reports_which_spread_state_we_are_in(client):
    from app.database import SessionLocal
    from app.services.collector import coverage

    db = SessionLocal()
    gap = {g["field"]: g for g in coverage(db)["gaps"]}["spread"]
    assert "never" in gap["note"]              # never guessed / back-filled
    assert ("recorded on" in gap["note"]) == bool(gap["ok"])
    db.close()


def test_a_spread_only_push_never_refreshes_the_bias_clock(client):
    """v4.55 — the periodic-sampler guard. A post carrying ONLY spread
    fields updates the spread and ITS clock but must not move
    `updated_at`: stamping the bias clock from a spread sample would
    dress a days-old bias as fresh — the exact Freshness Law lie. A
    post carrying bias content still refreshes it."""
    from app.database import SessionLocal
    from app.models.trading import MarketBias

    _post_bias(client, "SPRDONLY")             # establish the bias row
    db = SessionLocal()
    before = db.query(MarketBias).filter_by(symbol="SPRDONLY").one()
    bias_clock = before.updated_at
    db.close()

    # Spread-only item, exactly per the OPEN_ITEMS sampler spec.
    r = client.post("/webhooks/brain/bias", headers=H, json=[{
        "symbol": "SPRDONLY", "spread": 0.5, "spread_points": 50,
        "spread_source": "mt5_tick_sampler",
        "spread_at": "2026-08-22T09:00:00Z"}])
    assert r.status_code == 200, r.text

    db = SessionLocal()
    after = db.query(MarketBias).filter_by(symbol="SPRDONLY").one()
    assert after.spread == 0.5                  # the sample landed…
    assert after.updated_at == bias_clock       # …the bias clock did not move
    db.close()

    _post_bias(client, "SPRDONLY")              # real bias content…
    db = SessionLocal()
    again = db.query(MarketBias).filter_by(symbol="SPRDONLY").one()
    assert again.updated_at != bias_clock       # …still moves the clock
    db.close()
