"""v1.6 Scanner Engine: indicators, explainable evaluation, stale exclusion,
presets, saved scans, observations, per-bot settings."""

H = {"X-Brain-Secret": "test-brain-secret"}


def _post_candles(client, symbol="XAGUSD", tf="15m", n=60, start=None, base=48.0, rising=True):
    import time as _t

    start = start or (int(_t.time()) - n * 900)
    candles = []
    price = base
    for i in range(n):
        step = 0.05 if rising else -0.05
        o = price
        price = round(price + step, 3)
        candles.append({"ts": start + i * 900, "o": o, "h": max(o, price) + 0.1,
                        "l": min(o, price) - 0.1, "c": price, "v": 1000 + (i % 5) * 200})
    return client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": symbol, "tf": tf, "candles": candles})


def test_indicators_from_candles():
    from app.services.scanner import rsi, structure_state

    closes = [100 + i * 0.5 for i in range(30)]
    assert rsi(closes) == 100.0  # monotonic rise
    closes = [100 - i * 0.5 for i in range(30)]
    assert rsi(closes) == 0.0

    class C:
        def __init__(self, h, l, c):
            self.high, self.low, self.close = h, l, c

    # Rising zigzag: higher swing highs and higher swing lows -> HH/HL.
    wave = [0, 1.5, 3, 4.5, 3, 1.5]
    ups = []
    for i in range(36):
        c = 100 + i * 0.4 + wave[i % 6]
        ups.append(C(c + 0.2, c - 0.2, c))
    assert structure_state(ups) == "HH/HL"

    # Falling zigzag -> LH/LL.
    downs = []
    for i in range(36):
        c = 100 - i * 0.4 - wave[i % 6]
        downs.append(C(c + 0.2, c - 0.2, c))
    assert structure_state(downs) == "LH/LL"


def test_scan_matches_and_explains(client, user_client):
    assert _post_candles(client).status_code == 200
    r = user_client.get("/scanner?run=1&trend=bullish&min_score=70&tf=15m")
    assert r.status_code == 200
    # SILVER is seeded bullish 81 and now has fresh candles -> should match.
    assert "SILVER" in r.text and "match(es)" in r.text
    # Explainability: per-condition checks are rendered.
    assert "Brother score" in r.text and "✓" in r.text
    # No entry instructions, ever.
    assert "ENTER" not in r.text and "Execute" not in r.text


def test_stale_data_excluded_not_silent(client, user_client):
    import time as _t

    # BTC candles that are ~6 hours old on a 15m scan -> stale.
    old_start = int(_t.time()) - 6 * 3600 - 60 * 900
    _post_candles(client, symbol="BTCUSD", start=old_start)
    r = user_client.get("/scanner?run=1&max_vwap=5&tf=15m")
    assert r.status_code == 200
    assert "Excluded" in r.text and "stale market data" in r.text
    assert "BTC" in r.text


def test_preset_and_observations(client, user_client):
    _post_candles(client)
    r = user_client.get("/scanner?preset=strong_trend")
    assert r.status_code == 200 and "Strong Trend" in r.text

    from app.database import SessionLocal
    from app.models.trading import ScanObservation

    db = SessionLocal()
    obs = db.query(ScanObservation).filter(ScanObservation.scan_name.like("%Strong Trend%")).count()
    db.close()
    assert obs >= 1  # matches recorded for research

    r = user_client.get("/scanner/history")
    assert r.status_code == 200 and "Strong Trend" in r.text


def test_save_and_run_saved_scan(user_client):
    r = user_client.post("/scanner/save", data={"name": "My London Pullback", "run": "1",
                                                "trend": "bullish", "min_score": "60", "tf": "15m"},
                         follow_redirects=False)
    assert r.status_code == 302
    r = user_client.get("/scanner")
    assert "My London Pullback" in r.text

    from app.database import SessionLocal
    from app.models.trading import SavedScan

    db = SessionLocal()
    saved = db.query(SavedScan).filter_by(name="My London Pullback").first()
    assert saved and any(c["field"] == "trend" for c in saved.conditions)
    sid = saved.id
    db.close()
    r = user_client.get(f"/scanner?saved={sid}")
    assert r.status_code == 200 and "My London Pullback" in r.text


def test_per_bot_settings(user_client):
    r = user_client.get("/bot?bot=v7")
    assert r.status_code == 200 and "v7 Bot" in r.text
    # Saving v7 settings must not touch v18 settings.
    r = user_client.post("/bot/save", data={"bot": "v7", "trading_mode": "paper", "risk_level": "low",
                                            "lot_size": "0.02", "max_trades": "3", "max_daily_loss": "2",
                                            "max_daily_profit": "0", "max_drawdown": "8",
                                            "max_open_positions": "2", "max_slippage": "2"},
                         follow_redirects=False)
    assert "/bot?bot=v7" in r.headers["location"]

    from app.database import SessionLocal
    from app.models.trading import BotSettings
    from app.models.user import User

    db = SessionLocal()
    demo = db.query(User).filter_by(phone="+10000000001").first()
    v7 = db.query(BotSettings).filter_by(user_id=demo.id, bot="v7").first()
    v18 = db.query(BotSettings).filter_by(user_id=demo.id, bot="v18").first()
    db.close()
    assert v7.trading_mode == "paper" and v7.lot_size == 0.02
    assert v18.trading_mode == "demo"  # untouched
