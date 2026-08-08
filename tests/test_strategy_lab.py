"""v1.7+v1.8 Strategy Lab: backtest engine correctness, honesty rules,
walk-forward, Monte Carlo, routes, weekend-aware scanner staleness."""

import time

H = {"X-Brain-Secret": "test-brain-secret"}


def _mk_candles(n=600, base=100.0, tf_sec=900, start=None, wave_amp=1.5, drift=0.05):
    """Deterministic rising zigzag Candle-like objects for engine unit tests."""
    from datetime import datetime, timezone

    class C:
        def __init__(self, ts, o, h, l, c, v):
            self.ts, self.open, self.high, self.low, self.close, self.volume = ts, o, h, l, c, v

    start = start or (int(time.time()) - n * tf_sec)
    wave = [0, 1, 2, 3, 2, 1]
    out = []
    price = base
    for i in range(n):
        target = base + i * drift + wave[i % 6] * wave_amp
        o, c = price, target
        h, l = max(o, c) + 0.3, min(o, c) - 0.3
        out.append(C(datetime.fromtimestamp(start + i * tf_sec, tz=timezone.utc), o, h, l, c, 1000 + (i % 4) * 250))
        price = c
    return out


def test_backtest_refuses_insufficient_data():
    from app.services.backtest import run_backtest

    res = run_backtest(_mk_candles(n=50), [{"field": "rsi", "op": "gte", "value": 0}])
    assert res["ok"] is False and "Insufficient data" in res["error"]


def test_backtest_reports_ignored_conditions():
    from app.services.backtest import run_backtest

    res = run_backtest(_mk_candles(), [
        {"field": "rsi", "op": "gte", "value": 0},
        {"field": "score", "op": "gte", "value": 80},   # not backtestable
        {"field": "news", "value": "LOW"},              # not backtestable
    ])
    assert res["ok"] and set(res["ignored"]) == {"score", "news"}


def test_backtest_produces_consistent_trades():
    from app.services.backtest import run_backtest

    # Strongly trending market: drift dominates the wave noise.
    start = int(time.time()) - 600 * 900
    mk = lambda: _mk_candles(start=start, drift=0.5, wave_amp=0.8)
    res = run_backtest(mk(), [{"field": "rsi", "op": "gte", "value": 30}],
                       direction="long", sl_atr=1.0, tp_atr=1.0)
    assert res["ok"] and res["trades"] > 0
    # R accounting sanity: every win ~= +1R, every loss ~= -1R at 1:1 exits
    for t in res["trade_list"]:
        if t["outcome"] == "win":
            assert 0.9 <= t["r"] <= 1.1
        elif t["outcome"] == "loss":
            assert -1.1 <= t["r"] <= -0.9
    # Long-only in a strong uptrend should profit.
    assert res["net_return_pct"] > 0
    # Determinism: identical input -> identical result.
    res2 = run_backtest(mk(), [{"field": "rsi", "op": "gte", "value": 30}],
                        direction="long", sl_atr=1.0, tp_atr=1.0)
    assert res2["trades"] == res["trades"] and res2["net_return_pct"] == res["net_return_pct"]


def test_walk_forward_segments_and_risk():
    from app.services.backtest import run_backtest, walk_forward

    candles = _mk_candles(n=900)
    conds = [{"field": "rsi", "op": "gte", "value": 30}]
    wf = walk_forward(candles, conds, direction="long", sl_atr=1.0, tp_atr=1.0)
    labels = [s["label"] for s in wf["segments"]]
    assert labels == ["TRAIN", "VALIDATION", "OUT-OF-SAMPLE"]  # 60/20/20 per spec
    assert wf["overfit_risk"]  # some verdict string exists
    assert "overfit_warning" in wf


def test_monte_carlo_deterministic():
    from app.services.backtest import monte_carlo

    trades = [{"r": 1.0 if i % 3 else -1.0} for i in range(60)]
    a = monte_carlo(trades, runs=200)
    b = monte_carlo(trades, runs=200)
    assert a["ok"] and a == b  # seeded -> reproducible
    assert monte_carlo(trades[:5])["ok"] is False  # too few trades


def test_strategy_lab_routes(client, user_client):
    # Feed enough real-format candles through the canonical ingest.
    now = int(time.time())
    candles = []
    price = 4000.0
    wave = [0, 1, 2, 3, 2, 1]
    for i in range(300):
        target = 4000 + i * 0.2 + wave[i % 6] * 2
        candles.append({"ts": now - (300 - i) * 900, "o": price, "h": max(price, target) + 0.5,
                        "l": min(price, target) - 0.5, "c": target, "v": 1200})
        price = target
    r = client.post("/webhooks/brain/candles", headers=H,
                    json={"symbol": "XAUUSD", "tf": "15m", "candles": candles})
    assert r.status_code == 200

    page = user_client.get("/strategy")
    assert page.status_code == 200 and "Strategy Builder" in page.text and "GOLD" in page.text

    r = user_client.post("/strategy/backtest", data={
        "name": "Test London Pullback", "symbol": "GOLD", "tf": "15m",
        "rsi_min": "20", "direction": "long", "sl_atr": "1.0", "tp_atr": "1.5",
        "risk_pct": "1.0", "save_strategy": "1"}, follow_redirects=False)
    assert r.status_code == 302 and "/strategy/runs/" in r.headers["location"]

    detail = user_client.get(r.headers["location"])
    assert detail.status_code == 200
    for section in ("Walk-forward", "Monte Carlo", "Equity curve", "Overfitting risk"):
        assert section in detail.text

    runs = user_client.get("/strategy/runs")
    assert "Test London Pullback" in runs.text

    # Saved strategy re-run works.
    from app.database import SessionLocal
    from app.models.trading import Strategy

    db = SessionLocal()
    sid = db.query(Strategy).filter_by(name="Test London Pullback").first().id
    db.close()
    r = user_client.post(f"/strategy/{sid}/backtest", follow_redirects=False)
    assert r.status_code == 302 and "/strategy/runs/" in r.headers["location"]


def test_weekend_aware_staleness():
    from datetime import datetime, timezone

    from app.services.scanner import market_reference_time

    saturday = datetime(2026, 8, 8, 10, 0, tzinfo=timezone.utc)  # a Saturday
    ref = market_reference_time("GOLD", saturday)
    assert ref.weekday() == 4 and ref.hour == 22  # Friday 22:00 UTC
    # Crypto stays on the wall clock.
    assert market_reference_time("BTC", saturday) == saturday
    monday = datetime(2026, 8, 10, 10, 0, tzinfo=timezone.utc)
    assert market_reference_time("GOLD", monday) == monday
