"""Quant Lab full-spec hardening: next-candle-open entries, costs,
ambiguous bars, look-ahead audit, data validation tiers, strategy
versioning/hash, candle provenance, Monte Carlo percentiles."""

import time
from datetime import datetime, timezone

H = {"X-Brain-Secret": "test-brain-secret"}


class C:
    def __init__(self, ts, o, h, l, c, v=1000.0):
        self.ts, self.open, self.high, self.low, self.close, self.volume = ts, o, h, l, c, v


def _trend_candles(n=400, base=100.0, drift=0.5, wave_amp=0.8, tf_sec=900, start=None, wick=0.3):
    start = start or (int(time.time()) - n * tf_sec)
    wave = [0, 1, 2, 3, 2, 1]
    out, price = [], base
    for i in range(n):
        target = base + i * drift + wave[i % 6] * wave_amp
        o, c = price, target
        out.append(C(datetime.fromtimestamp(start + i * tf_sec, tz=timezone.utc),
                     o, max(o, c) + wick, min(o, c) - wick, c, 1000 + (i % 4) * 250))
        price = c
    return out


CONDS = [{"field": "rsi", "op": "gte", "value": 30}]


def test_entries_fill_at_next_candle_open():
    from app.services.backtest import run_backtest

    candles = _trend_candles()
    res = run_backtest(candles, CONDS, direction="long", sl_atr=1.0, tp_atr=1.0)
    assert res["ok"]
    for t in res["trade_list"]:
        assert t["entry_i"] == t["signal_i"] + 1        # decided at close, filled next open
        assert abs(t["entry"] - candles[t["entry_i"]].open) < 1e-9  # zero-cost fill = exact open
        assert t["atr_at_entry"] > 0                    # ATR stored at entry, never recomputed
    assert res["audit"]["passed"]
    names = [c["name"] for c in res["audit"]["checks"]]
    assert any("AFTER the signal" in n for n in names)


def test_costs_worsen_fills_and_reduce_r():
    from app.services.backtest import run_backtest

    candles = _trend_candles()
    free = run_backtest(candles, CONDS, direction="long", sl_atr=1.0, tp_atr=1.0)
    costly = run_backtest(candles, CONDS, direction="long", sl_atr=1.0, tp_atr=1.0,
                          spread=0.05, slippage=0.02, commission_r=0.05)
    assert free["ok"] and costly["ok"]
    # Same fills happen at worse prices + commission -> strictly worse economics.
    assert costly["net_return_pct"] < free["net_return_pct"]
    for t in costly["trade_list"][:5]:
        assert t["entry"] > candles[t["entry_i"]].open  # long fill worsened by friction


def test_ambiguous_bars_resolve_conservatively():
    from app.services.backtest import run_backtest

    # Long two-sided wicks: bars span both SL and TP at tight 0.2-ATR exits.
    candles = _trend_candles(wave_amp=0.5, drift=0.0, wick=2.0)
    res = run_backtest(candles, CONDS, direction="long", sl_atr=0.2, tp_atr=0.2)
    assert res["ok"]
    amb = [t for t in res["trade_list"] if t["ambiguous"]]
    assert amb, "expected ambiguous bars in wide-range data"
    assert all(t["outcome"] == "loss" for t in amb)  # never the favorable outcome
    assert res["ambiguous_trades"] >= len(amb)


def test_validation_report_tiers_and_gaps():
    from app.services.backtest import quality_tier, validate_candles

    assert quality_tier(100)["tier"] == "INSUFFICIENT"
    assert quality_tier(200)["tier"] == "MINIMUM"
    assert quality_tier(1500)["tier"] == "USABLE"
    assert quality_tier(6000)["tier"] == "STRONG"

    candles = _trend_candles(n=300)
    clean = validate_candles(candles, "15m", "GOLD")
    assert clean["status"] == "CLEAN" and clean["gaps"] == 0

    gapped = candles[:100] + candles[140:]  # 40-bar hole mid-week
    rep = validate_candles(gapped, "15m", "GOLD")
    assert rep["gaps"] >= 1 and "GAPS" in rep["status"]

    bad = candles[:250]
    bad[10].high = bad[10].low - 1  # impossible OHLC
    rep = validate_candles(bad, "15m", "GOLD")
    assert rep["invalid_ohlc"] >= 1


def test_strategy_hash_and_versioning(user_client, client):
    from app.services.backtest import strategy_hash

    h1 = strategy_hash("GOLD", "15m", CONDS, {"sl_atr": 1.5})
    h2 = strategy_hash("GOLD", "15m", CONDS, {"sl_atr": 1.5})
    h3 = strategy_hash("GOLD", "15m", [{"field": "rsi", "op": "gte", "value": 55}], {"sl_atr": 1.5})
    assert h1 == h2 and h1 != h3  # change one condition -> different strategy

    # Same name saved twice with different params -> version 2, never overwrite.
    now = int(time.time())
    candles = [{"ts": now - (300 - i) * 900, "o": 4000 + i * 0.2, "h": 4000 + i * 0.2 + 1,
                "l": 4000 + i * 0.2 - 1, "c": 4000 + (i + 1) * 0.2, "v": 1200} for i in range(300)]
    client.post("/webhooks/brain/candles", headers=H,
                json={"symbol": "XAUUSD", "tf": "15m", "candles": candles, "source": "mt5:52834417"})
    for rsi_min in ("20", "40"):
        user_client.post("/strategy/backtest", data={
            "name": "Version Test", "symbol": "GOLD", "tf": "15m", "rsi_min": rsi_min,
            "direction": "long", "sl_atr": "1.0", "tp_atr": "1.0", "risk_pct": "1.0",
            "save_strategy": "1"}, follow_redirects=False)

    from app.database import SessionLocal
    from app.models.trading import Candle, Strategy

    db = SessionLocal()
    versions = sorted(s.version for s in db.query(Strategy).filter_by(name="Version Test").all())
    assert versions == [1, 2]
    # Candle provenance recorded, never silently merged away.
    sourced = db.query(Candle).filter_by(symbol="GOLD", tf="15m", source="mt5:52834417").count()
    db.close()
    assert sourced > 0


def test_reproducibility_block_on_run_page(user_client):
    from app.database import SessionLocal
    from app.models.trading import BacktestRun

    db = SessionLocal()
    run = db.query(BacktestRun).order_by(BacktestRun.id.desc()).first()
    db.close()
    page = user_client.get(f"/strategy/runs/{run.id}")
    assert page.status_code == 200
    for token in ("No-look-ahead audit", "Reproducibility", "strategy hash", "Drawdown curve"):
        assert token in page.text
    assert run.params.get("strategy_hash") and run.params.get("engine_version")
    assert run.params.get("validation", {}).get("count", 0) >= 200


def test_monte_carlo_percentiles_and_streaks():
    from app.services.backtest import monte_carlo

    trades = [{"r": 1.5 if i % 3 else -1.0} for i in range(60)]
    mc = monte_carlo(trades, runs=300)
    assert mc["ok"]
    assert mc["p5_return_pct"] <= mc["p25_return_pct"] <= mc["median_return_pct"] \
           <= mc["p75_return_pct"] <= mc["p95_return_pct"]
    assert mc["median_loss_streak"] <= mc["p95_loss_streak"]
    assert monte_carlo(trades, runs=300) == mc  # seeded


def test_future_dated_candles_rejected(client):
    """Broker-server-time bug guard: candles stamped in the future never enter
    the canonical store — the agent must fix its clock offset instead."""
    now = int(time.time())
    future = [{"ts": now + 3 * 3600 + i * 900, "o": 50, "h": 51, "l": 49, "c": 50.5, "v": 100}
              for i in range(5)]
    ok = [{"ts": now - (10 - i) * 900, "o": 50, "h": 51, "l": 49, "c": 50.5, "v": 100}
          for i in range(5)]
    r = client.post("/webhooks/brain/candles", headers=H,
                    json={"symbol": "XPTUSD", "tf": "15m", "candles": future + ok})
    assert r.status_code == 200 and r.json()["stored"] == 5  # only the past ones

    from app.database import SessionLocal
    from app.models.trading import Candle
    from app.models.user import utcnow

    db = SessionLocal()
    rows = db.query(Candle).filter_by(symbol="XPTUSD").all()
    db.close()
    assert len(rows) == 5
    assert all((c.ts if c.ts.tzinfo else c.ts.replace(tzinfo=__import__("datetime").timezone.utc)) <= utcnow()
               for c in rows)
