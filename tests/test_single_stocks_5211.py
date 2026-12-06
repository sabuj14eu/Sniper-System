"""v5.211 — Apple and Anthropic beside NVDA: the alias before the feed, one writer and one series.

Bot side, on Shyam's instruction, 2026-11-20. Pinned: the two 24/5 broker names fold onto AAPL and ANT
and the regular-hours name does NOT; the read the Windows block makes before it sends a single bar
answers rows named AAPL and ANT; both are single stocks on the New York clock with two decimals; a
single stock's history cell is never pooled with other assets; the desk and the chart render for both,
through the single-stock branch, and a seventeen-day series says NO_HISTORY with its count instead of
borrowing anything.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

import pytest

from tests.test_routes_5115 import H


def _bars(client, symbol, tf, base, bars):
    step = {"15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}[tf]
    end = int(time.time())
    candles = []
    for i in range(bars):
        wave = (i % 16) if (i % 16) <= 8 else 16 - (i % 16)
        px = base * (1 + 0.0015 * i + 0.004 * wave)
        candles.append({"ts": end - (bars + 1 - i) * step, "o": px, "h": px * 1.0005, "l": px * 0.9995, "c": px, "v": 300})
    r = client.post("/webhooks/brain/candles", headers=H, json={"symbol": symbol, "tf": tf, "candles": candles})
    assert r.status_code == 200, r.text
    return r.json()


def test_the_24_5_names_fold_and_the_regular_hours_name_does_not():
    from app.routers.webhooks import canonical_symbol

    assert canonical_symbol("AAPL.NAS-24") == "AAPL" and canonical_symbol("ANT.NAS-24") == "ANT"
    assert canonical_symbol("aapl.nas-24") == "AAPL" and canonical_symbol("ICM:ANT.NAS-24") == "ANT"
    assert canonical_symbol("NASDAQ:AAPL") == "AAPL" and canonical_symbol("AAPL") == "AAPL"   # Pine's own spelling
    # ONE WRITER, ONE SERIES: the regular-hours CFD stays under its own raw name, never merged into AAPL
    assert canonical_symbol("AAPL.NAS") == "AAPL.NAS" and canonical_symbol("ANT.NAS") == "ANT.NAS"
    assert canonical_symbol("NVDA.NAS-24") == "NVDA", "NVDA is untouched"


def test_the_read_the_reporter_makes_before_sending_answers_the_canonical_names(client):
    """The bot side's order: nothing is sent until this read answers rows named AAPL and ANT."""
    r = client.get("/api/v1/news/state?symbols=AAPL.NAS-24,ANT.NAS-24", headers=H)
    assert r.status_code == 200, r.text
    rows = r.json()["rows"]
    assert [row["symbol"] for row in rows] == ["AAPL", "ANT"]
    assert all(row["state"] in ("CLEAR", "BLOCK", "UNKNOWN") for row in rows)


def test_candles_sent_under_the_broker_name_land_on_the_canonical_series(client):
    from app.database import SessionLocal
    from app.models.trading import Candle

    rep = _bars(client, "AAPL.NAS-24", "15m", 230.0, 80)
    assert rep["stored"] >= 78
    db = SessionLocal()
    try:
        assert db.query(Candle).filter(Candle.symbol == "AAPL", Candle.tf == "15m").count() >= 78
        assert db.query(Candle).filter(Candle.symbol == "AAPL.NAS-24").count() == 0, "no raw-name series"
    finally:
        db.close()


def test_both_are_single_stocks_on_the_new_york_clock_with_two_decimals():
    from app.services.market_time import SINGLE_STOCKS, is_single_stock, liquidity_tier
    from app.services.precision import SYMBOL_DECIMALS, px

    assert {"NVDA", "AAPL", "ANT"} <= SINGLE_STOCKS
    for sym in ("AAPL", "ANT"):
        assert is_single_stock(sym) and is_single_stock(sym.lower())
        assert SYMBOL_DECIMALS[sym] == 2 and px(231.4567, sym) == "231.46"
        # Tuesday 15:00 UTC is inside the New York session in both seasons; Sunday is the weekend
        assert liquidity_tier(sym, datetime(2026, 11, 17, 15, 0, tzinfo=timezone.utc))["tier"] == "REGULAR"
        assert liquidity_tier(sym, datetime(2026, 7, 14, 15, 0, tzinfo=timezone.utc))["tier"] == "REGULAR"
        assert liquidity_tier(sym, datetime(2026, 11, 22, 15, 0, tzinfo=timezone.utc))["tier"] == "WEEKEND"
    assert liquidity_tier("GOLD", datetime(2026, 11, 17, 15, 0, tzinfo=timezone.utc))["tier"] == "NOT_APPLICABLE"
    assert "NVDA" not in SYMBOL_DECIMALS, "NVDA's recorded rounding is not changed as a side effect"


def test_a_single_stocks_history_is_never_pooled_with_other_assets(client):
    from app.database import SessionLocal
    from app.models.trading import LaneObservation
    from app.services.desk import LANE_HISTORY_RULE, lane_history

    db = SessionLocal()
    syms = ("ANT", "POOL5211")
    db.query(LaneObservation).filter(LaneObservation.symbol.in_(syms)).delete(synchronize_session=False)
    now = datetime.now(timezone.utc)

    def fill(symbol, i, r):
        db.add(LaneObservation(symbol=symbol, engine="session-v1", tf="1h", lookback=24,
                               bar_ts=now - timedelta(days=30) + timedelta(hours=i), decision="BUY",
                               order_type="BUY LIMIT", entry=100.0, sl=99.0, tp1=102.0, structure="HH/HL",
                               atr=1.0, last_close=100.5, outcome="TP1" if r > 0 else "SL", outcome_r=r,
                               evaluated_at=now))
    for i in range(40):
        fill("POOL5211", i, 1.0 if i % 2 else -1.0)        # a deep cell on another asset
    for i in range(3):
        fill("ANT", 100 + i, 2.0)                          # three fills on the single stock
    db.commit()
    try:
        ant = lane_history(db, "session-v1", "ANT", "HH/HL", "BUY")
        assert LANE_HISTORY_RULE == ant["rule"] == "lane-history-v2"
        assert ant["n"] == 3 and ant["symbol_n"] == 3 and ant["backed_off"] is False
        assert "never pooled" in ant["level"] and "under 20" in ant["level"]
        none = lane_history(db, "session-v1", "AAPL", "HH/HL", "BUY")
        assert none["n"] == 0 and none["backed_off"] is False and none["expectancy_r"] is None
        # an asset with sessions still backs off, exactly as before
        other = lane_history(db, "session-v1", "THIN5211", "HH/HL", "BUY")
        assert other["backed_off"] is True and other["n"] >= 43 and "all symbols" in other["level"]
    finally:
        db.query(LaneObservation).filter(LaneObservation.symbol.in_(syms)).delete(synchronize_session=False)
        db.commit()
        db.close()


@pytest.mark.parametrize("symbol,base", [("AAPL", 230.0), ("ANT", 410.0)])
def test_the_desk_and_the_chart_render_for_each_through_the_single_stock_branch(user_client, client, symbol, base):
    """Render the branch: v5.14 shipped a 500 on a single stock's page because every test rendered GOLD."""
    for tf in ("15m", "1h", "4h"):
        _bars(client, f"{symbol}.NAS-24", tf, base, 200)
    desk = user_client.get(f"/desk?view=full&view=full&symbol={symbol}")
    assert desk.status_code == 200, desk.text[:300]
    assert f"Evidence verdict — V1 beside V2 · {symbol}" in desk.text
    for lane in ("⚡ Scalp", "🟩 Intraday", "🕐 Session", "🟪 Swing"):
        assert lane in desk.text
    chart = user_client.get(f"/chart?symbol={symbol}")
    assert chart.status_code == 200, chart.text[:300]
    j = client.get(f"/api/v1/market/desk?view=full&view=full&symbol={symbol}", headers=H).json()
    assert j["symbol"] == symbol and [ln["c"]["engine"] for ln in j["desk"]["lanes"]] == \
        ["scalp-v1", "auto-v1", "session-v1", "swing-v1"]
    assert all(not r["backed_off"] for r in j["verdict_board"]["rows"]), "no cell borrows another asset's depth"
    snap = client.get(f"/api/v1/market/snapshot?symbol={symbol}", headers=H).json()
    assert isinstance(snap["snapshot"]["market"]["last_close"], (int, float))


def test_a_seventeen_day_series_says_no_history_with_its_count(client):
    """ANT.NAS-24 began on 2026-11-04. A lane without 60 closed bars says so, with the number it has."""
    from app.database import SessionLocal
    from app.services.desk import tf_candidate

    _bars(client, "SHORT5211", "4h", 400.0, 17)
    db = SessionLocal()
    try:
        c = tf_candidate(db, "SHORT5211", "4h", 40, "swing-v1")
    finally:
        db.close()
    assert c["decision"] == "WAIT" and c["reasons"] == ["NO_HISTORY"]
    assert "closed 4h bars stored" in c["note"] and "60 needed" in c["note"]
