"""v1.8.5 trust pass: heartbeat dedupe by login, gap classification
(recent vs historical), gap-aware SL fills, raw-candle cross-check."""

import time
from datetime import datetime, timedelta, timezone

H = {"X-Brain-Secret": "test-brain-secret"}


class C:
    def __init__(self, ts, o, h, l, c, v=1000.0):
        self.ts, self.open, self.high, self.low, self.close, self.volume = ts, o, h, l, c, v


def test_duplicate_login_shows_one_fresh_heartbeat(admin_client):
    """Two registrations of one MT5 login (seed does this for 52901228) must
    render as ONE liveness tile on the freshest heartbeat, with the
    duplication disclosed — not as a scary stale twin."""
    from app.database import SessionLocal
    from app.models.trading import MT5Account
    from app.models.user import utcnow

    db = SessionLocal()
    rows = db.query(MT5Account).filter_by(login="52901228").all()
    assert len(rows) >= 2  # the seed registers it under demo AND admin
    rows[0].last_heartbeat_at = utcnow() - timedelta(days=13)
    rows[1].last_heartbeat_at = utcnow()
    db.commit()
    db.close()

    page = admin_client.get("/admin/data")
    assert page.status_code == 200
    assert page.text.count("MT5 52901228") == 1          # one tile per login
    assert "registrations of this login, freshest shown" in page.text


def test_gap_classification_recent_vs_historical():
    """501 gaps in 2011-era broker history must not read the same as a hole
    in last week's feed. Recent-window gaps gate readiness; totals stay."""
    from app.services.backtest import RECENT_WINDOW, validate_candles

    tf_sec = 900
    start = int(time.time()) - 3000 * tf_sec
    candles, t = [], start
    for i in range(2500):
        if i == 100:
            t += 40 * tf_sec  # ancient hole, far outside the recent window
        ts = datetime.fromtimestamp(t, tz=timezone.utc)
        candles.append(C(ts, 100, 101, 99, 100.5))
        t += tf_sec
    rep = validate_candles(candles, "15m", "BTC")
    assert rep["gaps"] == 1 and rep["gaps_recent"] == 0
    assert rep["largest_gaps"][0]["missing_bars"] == 40
    assert rep["largest_gaps"][0]["recent"] is False

    # Same hole inside the recent window -> counted as recent.
    candles2, t = [], start
    for i in range(2500):
        if i == 2500 - RECENT_WINDOW + 50:
            t += 10 * tf_sec
        ts = datetime.fromtimestamp(t, tz=timezone.utc)
        candles2.append(C(ts, 100, 101, 99, 100.5))
        t += tf_sec
    rep2 = validate_candles(candles2, "15m", "BTC")
    assert rep2["gaps_recent"] == 1


def test_gap_through_sl_fills_at_open_not_stop():
    """A bar that OPENS beyond the stop fills at the open — the engine may
    never credit a better exit than the market offered."""
    from app.services.backtest import run_backtest

    tf_sec = 900
    start = int(time.time()) - 400 * tf_sec
    candles = []
    price = 100.0
    for i in range(400):
        ts = datetime.fromtimestamp(start + i * tf_sec, tz=timezone.utc)
        if i == 260:
            # Overnight-style crash: opens far below any plausible stop.
            candles.append(C(ts, price - 30, price - 29, price - 31, price - 30))
            price = price - 30
        else:
            nxt = price + 0.3  # steady uptrend so a long entry exists
            candles.append(C(ts, price, max(price, nxt) + 0.4, min(price, nxt) - 0.4, nxt))
            price = nxt
    res = run_backtest(candles, [{"field": "rsi", "op": "gte", "value": 1}],
                       direction="long", sl_atr=1.0, tp_atr=50.0)  # TP unreachable
    assert res["ok"]
    crash_losses = [t for t in res["trade_list"]
                    if t["outcome"] == "loss" and t["r"] < -2.0]
    assert crash_losses, "expected a gap-through-SL loss worse than -1R"
    t = crash_losses[0]
    assert t["exit"] < t["sl"]  # filled at the gap open, not the stop price


def test_trade_audit_crosscheck_renders(client, user_client):
    now = int(time.time())
    candles, price, wave = [], 700.0, [0, 1, 2, 3, 2, 1]
    for i in range(300):
        target = 700 + i * 0.3 + wave[i % 6] * 2
        candles.append({"ts": now - (301 - i) * 900, "o": price, "h": max(price, target) + 0.5,
                        "l": min(price, target) - 0.5, "c": target, "v": 1200})
        price = target
    r = client.post("/webhooks/brain/candles", headers=H,
                    json={"symbol": "XNIUSD", "tf": "15m", "candles": candles})
    assert r.status_code == 200
    r = user_client.post("/strategy/backtest", data={
        "name": "Crosscheck Proof", "symbol": "XNIUSD", "tf": "15m", "rsi_min": "20",
        "direction": "long", "sl_atr": "1.0", "tp_atr": "1.0", "risk_pct": "1.0"},
        follow_redirects=False)
    assert r.status_code == 302

    from app.database import SessionLocal
    from app.models.trading import BacktestRun

    db = SessionLocal()
    run = (db.query(BacktestRun).filter(BacktestRun.name == "Crosscheck Proof")
           .order_by(BacktestRun.id.desc()).first())
    db.close()
    n = len(run.result["trade_list"])
    assert n > 0
    page = user_client.get(f"/strategy/runs/{run.id}/trades/{n - 1}")
    assert page.status_code == 200
    assert "Raw-candle cross-check" in page.text
    assert "✗" not in page.text  # every check re-derives to the same price


def test_service_map_page(admin_client):
    """Master service map: real topology, live truths, honest NOT MONITORED,
    computed conflicts, design guarantees."""
    page = admin_client.get("/admin/services")
    assert page.status_code == 200
    # v5.13 — "never reinstall" was replaced, not lost. That token
    # encoded the 2026-08-08 note saying the NSSM service was removed for
    # good; the box now runs the reporter AS that service, so the map was
    # corrected from the machine and this test follows the machine too.
    # The old lesson survives as dated history (2026-08-08 below).
    for token in ("Master Service Map", "sniper-bot.service (v7)", "v18 council brain",
                  "BrotherBotReporter", "NOT MONITORED", "never a fake green",
                  "Design guarantees", "ONE WAY",
                  "NSSM service BrotherBotReporter", "INTENDED", "2026-08-08"):
        assert token in page.text
    # The seeded duplicate 52901228 registration surfaces as a computed conflict.
    assert "registered 2" in page.text or "registrations of this login" in page.text


def test_mt5_credentials_update_in_place(admin_client):
    """Investor-password migration path: update credentials without
    delete/re-add, so history and heartbeats stay attached."""
    from app.database import SessionLocal
    from app.models.trading import MT5Account

    db = SessionLocal()
    acc = db.query(MT5Account).filter_by(login="52834417").first()
    old_enc, acc_id = acc.password_enc, acc.id
    db.close()

    r = admin_client.post(f"/mt5/{acc_id}/credentials",
                          data={"password": "new-investor-pass", "password_kind": "investor"},
                          follow_redirects=False)
    assert r.status_code == 302

    db = SessionLocal()
    acc = db.get(MT5Account, acc_id)
    assert acc.password_kind == "investor"
    assert acc.password_enc != old_enc and acc.password_enc  # re-encrypted, never plaintext
    assert "new-investor-pass" not in acc.password_enc
    db.close()


def test_trading_page_shows_orders_positions_and_plans(admin_client, client):
    """/trading: one screen — pending orders, open positions, brain plans
    with entry/SL/TP, honest heartbeat freshness. Available to all users."""
    # A pending order and an open position via the real reporter API path
    # would need an API key; write directly as the reporter would store them.
    from app.database import SessionLocal
    from app.models.trading import MT5Account, Signal, Trade
    from app.models.user import utcnow

    db = SessionLocal()
    acc = db.query(MT5Account).filter_by(login="52834417").first()
    db.add(Trade(user_id=acc.user_id, account_id=acc.id, ticket="T-PEND-1",
                 symbol="SILVER", direction="BUY", lots=0.05, entry_price=63.42,
                 sl=62.85, tp=64.56, status="pending"))
    db.add(Trade(user_id=acc.user_id, account_id=acc.id, ticket="T-OPEN-1",
                 symbol="US30", direction="SELL", lots=0.1, entry_price=54040.8,
                 sl=54172.82, tp=53980.73, status="open", profit=5.96))
    db.add(Signal(signal_id="plan-test-1", system="v18", symbol="SILVER", tf="15m",
                  direction="BUY", entry=63.42, sl=62.85, tp1=64.56, rr=2.0,
                  grade="A+", status="approved",
                  council_votes={"approve": 6, "total": 6}))
    acc_id = acc.id
    db.commit()
    db.close()

    page = admin_client.get(f"/trading?account={acc_id}")
    assert page.status_code == 200
    for token in ("Pending orders", "Open positions", "Latest brain plans",
                  "SILVER", "62.85", "64.56", "PENDING", "US30",
                  "as of heartbeat", "never from here"):
        assert token in page.text
    assert "1 : 2" in page.text  # R:R computed from entry/SL/TP


def test_session_planner_never_invents_entries(admin_client, client):
    """The Big Rule: entry/SL/TP appear ONLY from a confirmed brain plan;
    everything else is WAIT or NO TRADE with a written reason."""
    from app.database import SessionLocal
    from app.models.trading import Signal
    from app.models.user import utcnow

    # Fresh candles so the data-freshness gate passes for US100.
    now_e = int(time.time())
    candles, price, wave = [], 1400.0, [0, 1, 2, 3, 2, 1]
    for i in range(200):
        target = 1400 + i * 0.1 + wave[i % 6]
        candles.append({"ts": now_e - (201 - i) * 900, "o": price,
                        "h": max(price, target) + 0.5, "l": min(price, target) - 0.5,
                        "c": target, "v": 1200})
        price = target
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": "USTEC", "tf": "15m", "candles": candles}).status_code == 200

    db = SessionLocal()
    db.add(Signal(signal_id="planner-ready-1", system="v18", symbol="US100", tf="15m",
                  direction="BUY", entry=1400.0, sl=1390.0, tp1=1420.0, grade="A+",
                  status="approved", council_votes={"approve": 5, "total": 6},
                  created_at=utcnow()))
    db.commit()
    db.close()

    page = admin_client.get("/planner")
    assert page.status_code == 200
    for token in ("Session Trade Planner", "never invents an entry", "zone ≠ entry",
                  "Current session", "Risk calculator", "No automatic execution",
                  "US100", "1400.0", "1390.0"):
        assert token in page.text
    # US100 has fresh candles + approved plan -> READY with an order type.
    assert "READY" in page.text and ("BUY LIMIT" in page.text or "BUY STOP" in page.text)
    # Markets without a confirmed plan never show an invented entry.
    assert "WAIT" in page.text or "NO TRADE" in page.text
