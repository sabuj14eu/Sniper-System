"""v1.8.4 forming-candle guard: research uses CLOSED candles only.

A candle's ts is its OPEN time; the bar is closed once ts + tf has passed.
MT5's position 0 is the currently forming bar — the reporter no longer pushes
it, but the platform must stay safe even against a misbehaving agent:
  layer 1: ingest refuses unclosed bars,
  layer 2: backtester/scanner filter them out even if one reaches storage.
"""

import time
from datetime import datetime, timedelta, timezone

H = {"X-Brain-Secret": "test-brain-secret"}


def test_ingest_rejects_forming_candle(client):
    now = int(time.time())
    forming = {"ts": now - 300, "o": 50, "h": 51, "l": 49, "c": 50.5, "v": 10}   # 15m bar, 10m left
    closed = {"ts": now - 1800, "o": 50, "h": 51, "l": 49, "c": 50.2, "v": 10}   # closed 15m ago
    r = client.post("/webhooks/brain/candles", headers=H,
                    json={"symbol": "XPDUSD", "tf": "15m", "candles": [forming, closed]})
    assert r.status_code == 200 and r.json()["stored"] == 1  # only the closed bar

    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    rows = db.query(Candle).filter_by(symbol="XPDUSD", tf="15m").all()
    db.close()
    assert len(rows) == 1
    # And once the same bar has closed, the idempotent re-push is accepted.
    r = client.post("/webhooks/brain/candles", headers=H,
                    json={"symbol": "XPDUSD", "tf": "15m",
                          "candles": [{**forming, "ts": now - 1000}]})  # now closed (>900s old)
    assert r.json()["stored"] == 1


def test_closed_only_filter_drops_forming_bar():
    from app.services.market_time import closed_only

    class C:
        def __init__(self, ts):
            self.ts = ts

    now = datetime.now(timezone.utc)
    closed = C(now - timedelta(minutes=30))
    boundary = C(now - timedelta(minutes=15))   # closes exactly now -> closed
    forming = C(now - timedelta(minutes=5))     # 10 minutes still to run
    out = closed_only([closed, boundary, forming], "15m", now)
    assert closed in out and boundary in out and forming not in out


def test_backtest_route_never_sees_forming_candle(client, user_client):
    """Even a forming bar planted directly in the DB (bypassing the ingest
    guard) must be invisible to the backtester."""
    now = int(time.time())
    candles = []
    price = 900.0
    wave = [0, 1, 2, 3, 2, 1]
    for i in range(300):
        target = 900 + i * 0.2 + wave[i % 6] * 2
        candles.append({"ts": now - (301 - i) * 900, "o": price, "h": max(price, target) + 0.5,
                        "l": min(price, target) - 0.5, "c": target, "v": 1200})
        price = target
    r = client.post("/webhooks/brain/candles", headers=H,
                    json={"symbol": "XCUUSD", "tf": "15m", "candles": candles})
    assert r.status_code == 200

    from app.database import SessionLocal
    from app.models.trading import BacktestRun, Candle

    db = SessionLocal()
    forming_ts = datetime.fromtimestamp(now - 60, tz=timezone.utc)  # opened 1 min ago
    db.add(Candle(symbol="XCUUSD", tf="15m", ts=forming_ts,
                  open=999, high=99999, low=1, close=50000, volume=1))  # absurd partial bar
    db.commit()
    db.close()

    r = user_client.post("/strategy/backtest", data={
        "name": "Closed Only Proof", "symbol": "XCUUSD", "tf": "15m", "rsi_min": "20",
        "direction": "long", "sl_atr": "1.0", "tp_atr": "1.0", "risk_pct": "1.0"},
        follow_redirects=False)
    assert r.status_code == 302 and "/strategy/runs/" in r.headers["location"]

    db = SessionLocal()
    run = db.query(BacktestRun).order_by(BacktestRun.id.desc()).first()
    db.close()
    assert run.name == "Closed Only Proof"
    # Dataset ends at the last CLOSED bar — the planted forming bar is invisible.
    end = run.params["validation"]["end"]
    end_dt = datetime.fromisoformat(str(end))
    if end_dt.tzinfo is None:
        end_dt = end_dt.replace(tzinfo=timezone.utc)
    # sanity: same era. Until 1 Jan 2027 this compared the two YEARS, and failed in the first half hour of that year
    # (the newest closed bar was of 31 Dec 2026, the forming one of 2027). The product was right; the test was not.
    assert forming_ts - end_dt <= timedelta(days=2)
    assert end_dt < forming_ts                      # the strict check


def test_scanner_snapshot_ignores_forming_candle(user_client):
    """The scanner's last-close/indicators must come from closed bars only."""
    from app.database import SessionLocal
    from app.models.trading import Candle
    from app.services.scanner import build_snapshot

    db = SessionLocal()
    snap_with = build_snapshot(db, "XCUUSD", "15m")
    assert snap_with["last_close"] is not None
    assert snap_with["last_close"] != 50000  # never the planted forming close
    db.close()


def test_data_health_research_ready_and_liveness(admin_client):
    """Data Health separates alive-vs-producing and grades datasets with the
    same validator the backtester uses."""
    page = admin_client.get("/admin/data")
    assert page.status_code == 200
    for token in ("Liveness", "Event streams", "Research", "Next close", "expected:"):
        assert token in page.text
    # The 300-candle XCUUSD feed from the tests above: enough for MINIMUM
    # (>=200) but a small sample -> honest LIMITED, never a fake READY.
    assert "LIMITED" in page.text


def test_trade_audit_page(user_client):
    """Click-through audit of a single backtest trade: conditions, prices,
    reproducibility block, historical candle window by timestamp."""
    from app.database import SessionLocal
    from app.models.trading import BacktestRun

    db = SessionLocal()
    run = (db.query(BacktestRun).order_by(BacktestRun.id.desc())
           .filter(BacktestRun.name == "Closed Only Proof").first())
    db.close()
    trades = run.result["trade_list"]
    assert trades, "backtest produced no trades to audit"
    t = trades[-1]
    assert t["signal_ts"] and t["exit_ts"] and "sl" in t and "tp" in t

    page = user_client.get(f"/strategy/runs/{run.id}/trades/{len(trades) - 1}")
    assert page.status_code == 200
    for token in ("Trade Audit", "Entry conditions at signal bar", "no future information",
                  "Reproducibility", "next candle open", "Historical candle window"):
        assert token.lower() in page.text.lower()
    # Out-of-range trade index is a 404, never a crash.
    assert user_client.get(f"/strategy/runs/{run.id}/trades/9999").status_code == 404


def test_research_leaderboard_ranks_by_robustness(user_client):
    page = user_client.get("/research")
    assert page.status_code == 200
    for token in ("Strategy leaderboard", "OOS PF", "Robustness", "never by raw return"):
        assert token in page.text
    # Runs exist from the strategy tests; small samples must be flagged, and
    # nothing may be presented as ROBUST on <100 trades.
    assert ("LOW SAMPLE" in page.text or "NO EDGE" in page.text
            or "OVERFIT?" in page.text or "MARGINAL" in page.text or "NO OOS" in page.text)
    assert "ROBUST<" not in page.text.replace("🟢 ROBUST", "")  # no unearned green
