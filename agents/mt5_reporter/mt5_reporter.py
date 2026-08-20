"""Brother Bot MT5 Reporter — Windows-side agent.

Attaches READ-ONLY to a running MetaTrader 5 terminal and reports heartbeats
to the Brother Bot platform so the dashboard shows live data:

  - /api/v1/heartbeat/account : balance, equity, free margin, floating P/L
  - /api/v1/heartbeat/vps     : CPU/RAM/disk, latency, MT5 version, queue
  - /api/v1/heartbeat/trade   : open positions, pending orders, closed trades

It NEVER sends orders and never needs a trading password — it only reads the
terminal that is already running on this VPS (Iron Rule 1: the platform is an
observer; executors trade, this script just reports).

Setup (on the Windows VPS that runs the MT5 terminal):
  1. Install Python 3.10+ (python.org, check "Add to PATH").
  2. pip install MetaTrader5 requests psutil
  3. Set environment variables (or edit the CONFIG block below):
       BB_PLATFORM_URL = https://app.yourdomain.com
       BB_API_KEY      = bb_...   (Dashboard -> API -> create key with
                                   "read + heartbeat write" permission)
  4. Test:  python mt5_reporter.py
     You should see "account heartbeat ok" once per interval, and the account
     flips to ONLINE in the platform within a minute.
  5. Install as a service so it survives reboots (with NSSM, same as the
     executors):
       nssm install BrotherBotReporter "C:\\Python312\\python.exe" "C:\\brotherbot\\mt5_reporter.py"
       nssm set BrotherBotReporter AppEnvironmentExtra BB_PLATFORM_URL=https://app.yourdomain.com BB_API_KEY=bb_xxx
       nssm start BrotherBotReporter
"""
from __future__ import annotations

import logging
import os
import time
from datetime import datetime, timedelta, timezone

import requests

try:
    import MetaTrader5 as mt5
except ImportError:  # pragma: no cover - Windows-only dependency
    raise SystemExit("pip install MetaTrader5  (this agent runs on the Windows VPS)")

try:
    import psutil
except ImportError:
    psutil = None

# --- CONFIG (env vars win over these defaults) -----------------------------
PLATFORM_URL = os.environ.get("BB_PLATFORM_URL", "http://127.0.0.1:8000").rstrip("/")
API_KEY = os.environ.get("BB_API_KEY", "")
INTERVAL = int(os.environ.get("BB_INTERVAL_SECONDS", "60"))
HISTORY_DAYS = int(os.environ.get("BB_HISTORY_DAYS", "7"))
MT5_TERMINAL_PATH = os.environ.get("BB_MT5_PATH", "")  # optional terminal64.exe path
# Real market data push: "1" enables OHLC upload for BB_CANDLE_SYMBOLS
# (comma-separated MT5 names, e.g. "XAUUSD,XAGUSD,NAS100") so the platform's
# charts and future backtester run on genuine terminal data.
PUSH_CANDLES = os.environ.get("BB_PUSH_CANDLES", "0") == "1"
CANDLE_SYMBOLS = [s.strip() for s in os.environ.get("BB_CANDLE_SYMBOLS", "").split(",") if s.strip()]
REPORTER_VERSION = "1.3.0"
# ---------------------------------------------------------------------------

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("mt5_reporter")

session_http = requests.Session()
session_http.headers["Authorization"] = f"Bearer {API_KEY}"

# MT5 quirk: candle/deal timestamps are in BROKER SERVER TIME (IC Markets is
# typically UTC+2/UTC+3), not UTC. All times are corrected by this offset
# before leaving the agent. Auto-detected from a fresh tick (crypto works on
# weekends); override with BB_BROKER_UTC_OFFSET=<hours> if detection fails.
BROKER_OFFSET_S = 0


def detect_broker_offset() -> int:
    override = os.environ.get("BB_BROKER_UTC_OFFSET", "")
    if override != "":
        return int(float(override)) * 3600
    now = time.time()
    for sym in (CANDLE_SYMBOLS or []) + ["BTCUSD", "ETHUSD"]:
        tick = mt5.symbol_info_tick(sym)
        if not tick or not getattr(tick, "time", 0):
            continue
        delta_h = (tick.time - now) / 3600
        # A fresh tick sits within minutes of now, offset by a whole-ish hour.
        if -0.25 <= delta_h <= 13 and abs(delta_h - round(delta_h)) < 0.25:
            offset = round(delta_h)
            log.info("broker UTC offset detected: %+dh (via %s)", offset, sym)
            return offset * 3600
    log.warning("broker UTC offset auto-detect failed (market closed?) — "
                "set BB_BROKER_UTC_OFFSET=<hours>. Assuming 0.")
    return 0


def post(path: str, payload: dict) -> tuple[bool, float]:
    start = time.monotonic()
    try:
        resp = session_http.post(PLATFORM_URL + path, json=payload, timeout=20)
        latency = (time.monotonic() - start) * 1000
        if resp.status_code >= 300:
            log.warning("%s -> %s %s", path, resp.status_code, resp.text[:200])
            return False, latency
        return True, latency
    except requests.RequestException as exc:
        log.warning("%s failed: %s", path, exc)
        return False, (time.monotonic() - start) * 1000


def trading_session(ts: datetime) -> str:
    hour = ts.astimezone(timezone.utc).hour
    if ts.weekday() >= 5:
        return "weekend"
    if hour < 7:
        return "asia"
    if hour < 13:
        return "london"
    if hour < 21:
        return "newyork"
    return "asia"


def direction_of(order_type: int) -> str:
    return "BUY" if order_type % 2 == 0 else "SELL"


def report_account(login: str) -> bool:
    info = mt5.account_info()
    if info is None:
        return False
    ok, _ = post("/api/v1/heartbeat/account", {
        "account_login": login,
        "balance": info.balance,
        "equity": info.equity,
        "free_margin": info.margin_free,
        "floating_pnl": info.profit,
        "status": "active",
    })
    return ok


def report_vps(latency_ms: float) -> None:
    term = mt5.terminal_info()
    version = mt5.version()
    payload = {
        "latency_ms": round(latency_ms, 1),
        "internet_ok": bool(term and term.connected),
        "ea_running": True,  # this reporter is alive; executors have their own guards
        "mt5_running": term is not None,
        "mt5_version": f"{version[0]}.{version[1]}" if version else "",
        "ea_version": f"reporter-{REPORTER_VERSION}",
        "queue_length": 0,
        "symbols_synced": True,
        "auto_reconnect": True,
    }
    if psutil:
        payload["cpu_pct"] = psutil.cpu_percent(interval=None)
        payload["ram_pct"] = psutil.virtual_memory().percent
        payload["disk_pct"] = psutil.disk_usage("C:\\" if os.name == "nt" else "/").percent
    post("/api/v1/heartbeat/vps", payload)


def report_open_positions(login: str) -> None:
    for pos in mt5.positions_get() or []:
        post("/api/v1/heartbeat/trade", {
            "account_login": login,
            "ticket": str(pos.ticket),
            "symbol": pos.symbol,
            "direction": direction_of(pos.type),
            "lots": pos.volume,
            "entry_price": pos.price_open,
            "sl": pos.sl or None,
            "tp": pos.tp or None,
            "status": "open",
            "profit": pos.profit,
            "swap": pos.swap,
            "session": trading_session(datetime.fromtimestamp(pos.time - BROKER_OFFSET_S, tz=timezone.utc)),
        })
    for order in mt5.orders_get() or []:
        post("/api/v1/heartbeat/trade", {
            "account_login": login,
            "ticket": str(order.ticket),
            "symbol": order.symbol,
            "direction": direction_of(order.type),
            "lots": order.volume_current,
            "entry_price": order.price_open,
            "sl": order.sl or None,
            "tp": order.tp or None,
            "status": "pending",
        })


def report_closed_trades(login: str) -> None:
    """Rebuild closed positions from deal history (idempotent: the platform
    upserts by ticket, so re-posting the same window is safe)."""
    since = datetime.now(timezone.utc) - timedelta(days=HISTORY_DAYS)
    deals = mt5.history_deals_get(since, datetime.now(timezone.utc)) or []
    positions: dict[int, dict] = {}
    for d in deals:
        if d.position_id == 0:
            continue
        p = positions.setdefault(d.position_id, {
            "symbol": d.symbol, "in": None, "out": None,
            "profit": 0.0, "commission": 0.0, "swap": 0.0, "volume": 0.0,
        })
        p["profit"] += d.profit
        p["commission"] += d.commission
        p["swap"] += d.swap
        if d.entry == mt5.DEAL_ENTRY_IN and p["in"] is None:
            p["in"] = d
            p["volume"] = d.volume
        elif d.entry in (mt5.DEAL_ENTRY_OUT, mt5.DEAL_ENTRY_OUT_BY):
            p["out"] = d

    for pos_id, p in positions.items():
        if p["in"] is None or p["out"] is None:
            continue  # still open, or opened before the history window
        opened = datetime.fromtimestamp(p["in"].time - BROKER_OFFSET_S, tz=timezone.utc)
        post("/api/v1/heartbeat/trade", {
            "account_login": login,
            "ticket": str(pos_id),
            "symbol": p["symbol"],
            "direction": direction_of(p["in"].type),
            "lots": p["volume"],
            "entry_price": p["in"].price,
            "exit_price": p["out"].price,
            "status": "closed",
            "profit": round(p["profit"], 2),
            "commission": round(p["commission"], 2),
            "swap": round(p["swap"], 2),
            "session": trading_session(opened),
        })


# Timeframes pushed per symbol — env-driven since v4.29 so enabling one is
# a config change (registry-level AppEnvironmentExtra + service restart),
# not a redeploy. "1m" matters for evidence: MT5 serves at most ~5000 M1
# bars (~3.5 days), so any closed trade older than that is permanently
# unmeasurable for true MAE/MFE unless M1 was stored as it happened.
# An unknown name in the list is SKIPPED WITH A LOG LINE, never silently
# (an accepted-but-ignored config is how the macro feed stayed dark).
_TF_CONSTS = {"1m": getattr(mt5, "TIMEFRAME_M1", None),
              "5m": getattr(mt5, "TIMEFRAME_M5", None),
              "15m": getattr(mt5, "TIMEFRAME_M15", None),
              "30m": getattr(mt5, "TIMEFRAME_M30", None),
              "1h": getattr(mt5, "TIMEFRAME_H1", None),
              "4h": getattr(mt5, "TIMEFRAME_H4", None),
              "1d": getattr(mt5, "TIMEFRAME_D1", None)}
_TF_NAMES = [t.strip() for t in os.environ.get(
    "BB_CANDLE_TFS", "15m,1h,4h,1d").split(",") if t.strip()]
CANDLE_TFS = []
for _name in _TF_NAMES:
    if _name in _TF_CONSTS and _TF_CONSTS[_name] is not None:
        CANDLE_TFS.append((_name, _TF_CONSTS[_name]))
    else:
        log.warning("BB_CANDLE_TFS entry %r is not a known timeframe "
                    "(known: %s) — SKIPPED", _name, ", ".join(_TF_CONSTS))


def _push_rates(symbol: str, tf_name: str, tf_const, count: int, start_pos: int = 1,
                source: str = "") -> int:
    # v4.29 fix (bot box audit): a symbol absent from Market Watch returns
    # NO rates from copy_rates_from_pos — no error, just emptiness — and
    # this function returned 0 silently. That is how AUDUSD/USDCAD/USDCHF/
    # NZDUSD pushed nothing while 13 other symbols worked and every log
    # looked clean. backfill() always did the select ("ensure history is
    # downloadable"); the live path must too.
    if not mt5.symbol_select(symbol, True):
        log.warning("PUSH %s %s: symbol_select failed — symbol not known "
                    "to this terminal; 0 bars pushed", symbol, tf_name)
        return 0
    # start_pos=1: MT5 position 0 is the CURRENTLY FORMING bar. Research data
    # must contain closed candles only — a partial bar mid-formation is a
    # repainting/look-ahead hazard. Position semantics guarantee closure
    # without any clock arithmetic. (The platform also rejects unclosed bars.)
    rates = mt5.copy_rates_from_pos(symbol, tf_const, max(start_pos, 1), count)
    if rates is None or len(rates) == 0:
        # 0 bars is a SIGNAL, never a silence: this line is what would
        # have made the four dead FX pairs visible on day one.
        log.warning("PUSH %s %s: 0 bars returned (last_error=%s)",
                    symbol, tf_name, mt5.last_error())
        return 0
    candles = [
        {"ts": int(r["time"]) - BROKER_OFFSET_S, "o": float(r["open"]), "h": float(r["high"]),
         "l": float(r["low"]), "c": float(r["close"]),
         "v": float(r["tick_volume"]), "spread": float(r["spread"])}
        for r in rates
    ]
    sent = 0
    for i in range(0, len(candles), 450):  # server caps 500/request
        ok, _ = post("/api/v1/heartbeat/candles",
                     {"symbol": symbol, "tf": tf_name, "candles": candles[i:i + 450],
                      "source": source})
        if ok:
            sent += len(candles[i:i + 450])
    return sent


def report_candles(source: str = "") -> None:
    """Push recent real OHLC per configured symbol/timeframe (idempotent
    upsert server-side). ~100 bars each cycle keeps feeds gap-free."""
    if not (PUSH_CANDLES and CANDLE_SYMBOLS):
        return
    for symbol in CANDLE_SYMBOLS:
        for tf_name, tf_const in CANDLE_TFS:
            if tf_const is None:
                continue
            _push_rates(symbol, tf_name, tf_const, 100, source=source)


def backfill(bars: int) -> None:
    """One-shot historical backfill: request thousands of bars per
    symbol/timeframe from MT5's history and push them (validated and
    deduplicated server-side). Run:  python mt5_reporter.py backfill
    Tune depth with BB_BACKFILL_BARS (default 5000). MT5 serves at most what
    the terminal's Max-bars-in-chart setting allows — raise it in the
    terminal (Tools > Options > Charts) for deeper history."""
    kwargs = {"path": MT5_TERMINAL_PATH} if MT5_TERMINAL_PATH else {}
    if not mt5.initialize(**kwargs):
        raise SystemExit(f"MT5 initialize failed: {mt5.last_error()}")
    global BROKER_OFFSET_S
    BROKER_OFFSET_S = detect_broker_offset()
    login = str(mt5.account_info().login)
    source = f"mt5:{login}"
    symbols = CANDLE_SYMBOLS or [s.name for s in (mt5.symbols_get() or []) if s.visible][:10]
    log.info("backfill: %s bars x %s x %s", bars, symbols, [t for t, _ in CANDLE_TFS])
    total = 0
    for symbol in symbols:
        mt5.symbol_select(symbol, True)  # ensure history is downloadable
        for tf_name, tf_const in CANDLE_TFS:
            if tf_const is None:
                continue
            sent = _push_rates(symbol, tf_name, tf_const, bars, source=source)
            log.info("backfill %s %s: %s candles pushed", symbol, tf_name, sent)
            total += sent
    log.info("backfill complete: %s candles. Check /admin/data for feed status.", total)


def main() -> None:
    import sys

    if not API_KEY:
        raise SystemExit("Set BB_API_KEY (create one in the platform: Dashboard -> API)")
    if len(sys.argv) > 1 and sys.argv[1] == "backfill":
        backfill(int(os.environ.get("BB_BACKFILL_BARS", "5000")))
        return
    kwargs = {"path": MT5_TERMINAL_PATH} if MT5_TERMINAL_PATH else {}
    if not mt5.initialize(**kwargs):
        raise SystemExit(f"MT5 initialize failed: {mt5.last_error()} — is the terminal running?")
    global BROKER_OFFSET_S
    BROKER_OFFSET_S = detect_broker_offset()
    login = str(mt5.account_info().login)
    source = f"mt5:{login}"
    log.info("attached to MT5 account %s; reporting to %s every %ss", login, PLATFORM_URL, INTERVAL)

    while True:
        try:
            start = time.monotonic()
            ok = report_account(login)
            latency = (time.monotonic() - start) * 1000
            report_vps(latency)
            report_open_positions(login)
            report_closed_trades(login)
            report_candles(source)
            log.info("account heartbeat %s (%.0f ms)", "ok" if ok else "FAILED", latency)
        except Exception:
            log.exception("cycle failed; retrying next interval")
            # terminal may have restarted — try to re-attach
            mt5.shutdown()
            mt5.initialize(**kwargs)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
