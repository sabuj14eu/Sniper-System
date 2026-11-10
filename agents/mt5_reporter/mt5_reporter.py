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

import hashlib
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
# v1.4.0: 20s was not enough for 450-candle batches under backfill load —
# several batches per symbol timed out. Not data loss (the upsert is
# idempotent, a re-run fills them) but it turned one clean backfill into
# several passes. One retry, because a timed-out POST may well have
# succeeded server-side and re-sending the same bars is harmless.
POST_TIMEOUT = int(os.environ.get("BB_POST_TIMEOUT", "60"))
POST_RETRIES = int(os.environ.get("BB_POST_RETRIES", "3"))
# v1.6.0 — statuses worth trying again. A 502/503/504 is the proxy
# saying "nothing is listening right now", which on 2026-08-21 meant
# the app container was mid-restart during a deploy: ~15 seconds of
# gateway errors cost 30,750 bars of a 60,000-bar backfill. That is
# every bit as transient as a socket timeout, which was already
# retried, so the two are treated alike. 4xx is NOT retried — a bad
# key or a malformed payload will be just as bad the second time.
# Backoff 2s/4s/8s spans a container restart.
RETRY_STATUSES = (429, 500, 502, 503, 504)
CANDLE_SYMBOLS = [s.strip() for s in os.environ.get("BB_CANDLE_SYMBOLS", "").split(",") if s.strip()]
REPORTER_VERSION = "1.11.0"
SCRIPT_PATH = os.path.abspath(__file__)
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


# Symbols that trade 24/7. Their ticks are the only ones that can be
# trusted to be FRESH at 3am on a Sunday or during the metals rollover
# break — which is exactly when offset detection gets asked the question.
ALWAYS_ON = ("BTCUSD", "ETHUSD", "LTCUSD", "XRPUSD", "SOLUSD")
# A tick this far behind the newest tick on the box is STALE and is not
# evidence of anything except its own market being closed.
TICK_STALE_S = 120
# How many independent symbols must agree before an offset is believed.
MIN_AGREE = 2


class OffsetUndetectable(RuntimeError):
    """Raised instead of guessing. See detect_broker_offset."""


def detect_broker_offset() -> int:
    """Broker-server UTC offset, in seconds, or REFUSE.

    THE 2026-08-20 INCIDENT, and why this function looks like this now.
    The old version walked CANDLE_SYMBOLS in order, so XAUUSD was asked
    first, and it accepted any tick whose delta from now was close to a
    whole number of hours. During the 21:00-22:00 metals rollover break
    gold's last tick was an hour old. One hour of staleness is
    indistinguishable from one hour of offset IN A SINGLE TICK: the
    function computed +2h, the truth was +3h, and every bar pushed for
    the next 25 minutes was stamped an hour late. Because the unique key
    is (symbol, tf, ts), those rows did not overwrite the correct ones —
    they became a second parallel series, and on the fine timeframes
    they silently overwrote real bars with other bars' prices.

    Three rules now, each aimed at that failure:
    1. ASK THE 24/7 MARKETS FIRST. Crypto ticks when metals do not.
    2. STALENESS IS MEASURED, NOT ASSUMED. One tick cannot separate
       offset from age — but several can. Any symbol whose last tick
       trails the newest tick on the box by more than TICK_STALE_S is
       excluded as stale, and said so in the log.
    3. CONSENSUS OR NOTHING. At least MIN_AGREE fresh symbols must agree
       on the same whole-hour offset, and at least one must be a 24/7
       market. Otherwise this RAISES. Refusing to run beats poisoning
       the database: a wrong offset is not a degraded backfill, it is a
       corrupted one, and it took a purge tool to find.
    """
    override = os.environ.get("BB_BROKER_UTC_OFFSET", "")
    if override != "":
        offset = int(float(override)) * 3600
        log.info("broker UTC offset PINNED by BB_BROKER_UTC_OFFSET: %+dh",
                 offset // 3600)
        return offset

    # 24/7 markets first, then whatever else is configured.
    candidates, seen = [], set()
    for sym in list(ALWAYS_ON) + list(CANDLE_SYMBOLS or []):
        if sym not in seen:
            seen.add(sym)
            candidates.append(sym)

    ticks = {}
    for sym in candidates:
        tick = mt5.symbol_info_tick(sym)
        if tick and getattr(tick, "time", 0):
            ticks[sym] = int(tick.time)
    if not ticks:
        raise OffsetUndetectable(
            "no symbol returned a tick, so the broker clock cannot be read")

    newest = max(ticks.values())
    fresh, stale = {}, {}
    for sym, t in ticks.items():
        (fresh if newest - t <= TICK_STALE_S else stale)[sym] = t
    for sym, t in sorted(stale.items()):
        log.warning("offset detect: %s tick is %ds behind the newest tick "
                    "on this box — STALE, excluded (this is the trap that "
                    "produced a one-hour error on 2026-08-20)",
                    sym, newest - t)

    now = time.time()
    votes = {}
    for sym, t in fresh.items():
        delta_h = (t - now) / 3600
        if not (-1.0 <= delta_h <= 14.0):
            log.warning("offset detect: %s implies %+.2fh — outside any real "
                        "broker offset, ignored", sym, delta_h)
            continue
        if abs(delta_h - round(delta_h)) > 0.25:
            log.warning("offset detect: %s implies %+.2fh — not a whole hour, "
                        "ignored", sym, delta_h)
            continue
        votes.setdefault(int(round(delta_h)), []).append(sym)

    if not votes:
        raise OffsetUndetectable(
            "no fresh symbol produced a whole-hour offset "
            f"(checked {len(ticks)}, {len(stale)} stale)")
    best = max(votes, key=lambda k: len(votes[k]))
    backers = votes[best]
    if len(votes) > 1:
        raise OffsetUndetectable(
            "symbols DISAGREE about the broker offset: "
            + "; ".join(f"{off:+d}h from {','.join(syms)}"
                        for off, syms in sorted(votes.items()))
            + " — refusing to pick one")
    if len(backers) < MIN_AGREE:
        raise OffsetUndetectable(
            f"only {len(backers)} symbol ({backers[0]}) offered an offset; "
            f"{MIN_AGREE} must agree before it is believed")
    if not any(s in ALWAYS_ON for s in backers):
        raise OffsetUndetectable(
            f"offset {best:+d}h is backed only by markets that can close "
            f"({','.join(backers)}); at least one 24/7 symbol must agree")
    log.info("broker UTC offset detected: %+dh (agreed by %s)",
             best, ", ".join(sorted(backers)))
    return best * 3600


# ── PER-BAR CONVERSION (v1.5.0) ────────────────────────────────────────
# A SCALAR OFFSET CANNOT CONVERT A MULTI-YEAR SERIES. The broker runs
# EET/EEST and MT5 returns history in server WALL-CLOCK time, so the
# seasonal hour is inside the data. Subtracting one number from a
# 5000-bar backfill is an hour wrong for every bar of the opposite
# season EVEN WHEN DETECTION SUCCEEDS — which is how a database full of
# tidy, self-consistent, half-wrong candles was built without anyone
# seeing an error. So each bar is converted through the broker's own DST
# calendar, and the detected offset is demoted to what it should always
# have been: a VALIDATOR that the configured timezone matches reality.
BROKER_TZ_NAME = os.environ.get("BB_BROKER_TZ", "Europe/Athens")
try:
    from zoneinfo import ZoneInfo

    BROKER_TZ = ZoneInfo(BROKER_TZ_NAME)
except Exception as _tz_exc:                    # pragma: no cover
    raise SystemExit(
        f"cannot load timezone {BROKER_TZ_NAME!r}: {_tz_exc}. On Windows "
        f"the tz database is not part of the OS — run  pip install tzdata  "
        f"and start again. Do NOT fall back to a fixed offset: that is the "
        f"bug this version exists to remove.")


def server_epoch_to_utc(mt5_time: int) -> int:
    """One MT5 timestamp -> true UTC epoch, through the broker's DST
    calendar.

    MT5 hands back a Unix value whose UTC rendering IS the server's wall
    clock, so the value is re-read as broker-local time and converted
    properly. A June bar moves by 3h and a January bar by 2h, which a
    single subtraction can never do.

    Ambiguity at the autumn fall-back (one wall-clock hour occurs twice)
    resolves to the FIRST occurrence, matching MT5's own ordering."""
    from datetime import datetime, timezone

    wall = datetime.fromtimestamp(int(mt5_time), tz=timezone.utc)
    local = wall.replace(tzinfo=BROKER_TZ, fold=0)
    return int(local.timestamp())


def validate_broker_tz(detected_offset_s: int) -> None:
    """Does the configured timezone agree with the clock we just measured?
    If not, every converted bar would be wrong by the difference, so the
    agent refuses rather than writing them."""
    from datetime import datetime, timezone

    expected = BROKER_TZ.utcoffset(datetime.now(timezone.utc).replace(tzinfo=None))
    expected_s = int(expected.total_seconds())
    if expected_s != detected_offset_s:
        raise SystemExit(
            f"REFUSING TO RUN: timezone {BROKER_TZ_NAME!r} says the broker "
            f"is {expected_s // 3600:+d}h right now, but this terminal's "
            f"clock measures {detected_offset_s // 3600:+d}h. One of them is "
            f"wrong, and converting bars with the wrong calendar mis-stamps "
            f"history by the difference. Set BB_BROKER_TZ to the broker's "
            f"actual timezone (IC Markets and most MT5 brokers are "
            f"Europe/Athens = EET/EEST) and start again.")
    log.info("broker timezone %s validated against a measured %+dh offset",
             BROKER_TZ_NAME, detected_offset_s // 3600)


# Set when a re-validation disagrees with the offset in use. Candle
# pushes stop; heartbeats continue. Cleared only by a restart, on
# purpose: a clock that moved under a running process needs a human to
# look, not an agent that quietly re-stamps.
CANDLE_PUSH_PAUSED = ""


def verify_broker_offset() -> None:
    """Re-check the clock every cycle. The offset used to be detected
    ONCE at startup and trusted forever.

    Two ways that bites, and the second is the quiet one:
    - a restart that lands inside a market break fixes a bad guess in
      place for the whole run (the bot box's point);
    - the broker server observes DST. Twice a year the offset changes
      under a process that has been running for months, and every bar
      pushed after the change is stamped an hour wrong — the same
      corruption as the incident, from a cause no restart is involved
      in at all.

    So: re-validate, and if the answer CHANGED, stop pushing candles
    and say so loudly. Adopting the new offset silently would be the
    same sin in the other direction — nobody would ever learn the
    clock moved. A failed re-validation (quiet market, no consensus)
    is NOT a reason to stop: the offset in use was established by
    consensus and nothing has contradicted it."""
    global CANDLE_PUSH_PAUSED
    if CANDLE_PUSH_PAUSED or os.environ.get("BB_BROKER_UTC_OFFSET", ""):
        return                      # already halted, or pinned by a human
    try:
        fresh = detect_broker_offset()
    except OffsetUndetectable:
        return                      # cannot re-check now; keep consensus
    if fresh != BROKER_OFFSET_S:
        CANDLE_PUSH_PAUSED = (
            f"broker offset CHANGED under a running process: was "
            f"{BROKER_OFFSET_S // 3600:+d}h, now reads {fresh // 3600:+d}h "
            f"(broker DST change?). Candle pushes are STOPPED so nothing "
            f"is stamped on a clock nobody confirmed. Heartbeats continue. "
            f"Pin BB_BROKER_UTC_OFFSET={fresh // 3600} and restart once you "
            f"have checked the terminal clock, then audit anything pushed "
            f"since the change.")
        log.error("%s", CANDLE_PUSH_PAUSED)


def resolve_broker_offset() -> int:
    """detect_broker_offset, but turning a refusal into an actionable
    exit instead of a traceback. Every caller stops here rather than
    running with a guessed clock."""
    try:
        return detect_broker_offset()
    except OffsetUndetectable as exc:
        raise SystemExit(
            f"REFUSING TO RUN: {exc}.\n"
            f"A wrong broker offset does not degrade the data, it corrupts "
            f"it — bars get stamped on the wrong hour and, because the key "
            f"is (symbol, tf, ts), they do not overwrite the correct rows.\n"
            f"Fix: read the offset off the terminal (Market Watch clock vs "
            f"your UTC clock) and pin it, e.g.  set BB_BROKER_UTC_OFFSET=3  "
            f"then re-run.") from exc


def post(path: str, payload: dict) -> tuple[bool, float, dict]:
    """Returns (ok, latency_ms, body). The BODY matters: since platform
    v4.41 the candle endpoint reports how many bars it actually stored
    and how many it rejected, and the caller compares that against what
    it sent. 'Pushed' used to mean 'handed to requests'."""
    start = time.monotonic()
    for attempt in range(POST_RETRIES + 1):
        try:
            resp = session_http.post(PLATFORM_URL + path, json=payload,
                                     timeout=POST_TIMEOUT)
            latency = (time.monotonic() - start) * 1000
            if resp.status_code >= 300:
                retryable = resp.status_code in RETRY_STATUSES
                if retryable and attempt < POST_RETRIES:
                    log.warning("%s -> %s (transient) — retry %s/%s",
                                path, resp.status_code, attempt + 1,
                                POST_RETRIES)
                    time.sleep(2 * (2 ** attempt))
                    continue
                log.warning("%s -> %s %s", path, resp.status_code,
                            resp.text[:200])
                return False, latency, {}
            try:
                body = resp.json()
            except ValueError:
                body = {}
            return True, latency, body if isinstance(body, dict) else {}
        except requests.RequestException as exc:
            if attempt < POST_RETRIES:
                log.warning("%s failed (%s) — retry %s/%s",
                            path, exc, attempt + 1, POST_RETRIES)
                time.sleep(2 * (2 ** attempt))
                continue
            log.warning("%s failed after %s attempt(s): %s",
                        path, POST_RETRIES + 1, exc)
            return False, (time.monotonic() - start) * 1000, {}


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


def instrument_specs() -> list[dict]:
    """v1.9.0 — the broker's OWN symbol specification for every candle
    symbol: contract size, lot floor/step, digits, profit currency. Read
    from the terminal, never typed. The platform sizes Lots (real) from
    these and refuses to size a symbol it has not been told about."""
    out = []
    for sym in CANDLE_SYMBOLS:
        try:
            si = mt5.symbol_info(sym)
            if si is None or not getattr(si, "trade_contract_size", 0):
                continue
            out.append({"symbol": sym, "contract_size": float(si.trade_contract_size),
                        "volume_min": float(si.volume_min), "volume_step": float(si.volume_step),
                        "digits": int(si.digits), "quote_ccy": str(getattr(si, "currency_profit", "") or "")})
        except Exception as exc:  # noqa: BLE001 — a spec read never stops the heartbeat
            log.warning("spec %s: %s", sym, exc)
    return out


def report_account(login: str) -> bool:
    info = mt5.account_info()
    if info is None:
        return False
    ok, _, _body = post("/api/v1/heartbeat/account", {
        "account_login": login,
        "balance": info.balance,
        "equity": info.equity,
        "free_margin": info.margin_free,
        "floating_pnl": info.profit,
        "status": "active",
        # v1.9.0 — append-only: the server name and the instrument specs
        "server": str(getattr(info, "server", "") or ""),
        "specs": instrument_specs(),
    })
    return ok


# ── IDENTITY (v1.7.0) ───────────────────────────────────────────────────────
# Platform v5.00+ runs a git_production_match check that reads git_commit
# and service_version off this heartbeat. Until 2026-09-02 the live row
# carried neither, so the check sat UNKNOWN by construction while the box
# ran a reporter FIVE versions behind the repo (1.1.0 vs 1.6.0) and nobody
# could see it. The commit comes from the deploy step, never from a guess:
# env BB_GIT_COMMIT wins, else a DEPLOYED_COMMIT sidecar next to this file,
# else "" — an absent commit is UNKNOWN on the board, which is the truth.
# The sha256 of this file's own bytes travels alongside as a second witness
# that no typed label can fake (append-only extra key; the platform may
# adopt it, older platforms ignore it).
def deployed_commit(script_dir: str | None = None) -> str:
    env = os.environ.get("BB_GIT_COMMIT", "").strip()
    if env:
        return env[:40]
    sidecar = os.path.join(script_dir or os.path.dirname(SCRIPT_PATH), "DEPLOYED_COMMIT")
    try:
        with open(sidecar, encoding="utf-8") as f:
            parts = f.read().strip().split()
        return parts[0][:40] if parts else ""
    except OSError:
        return ""


def self_sha256(path: str | None = None) -> str:
    try:
        with open(path or SCRIPT_PATH, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return ""


def identity() -> dict:
    return {"service_version": f"reporter-{REPORTER_VERSION}",
            "git_commit": deployed_commit(),
            "file_sha256": self_sha256()}


def report_vps(latency_ms: float) -> None:
    term = mt5.terminal_info()
    version = mt5.version()
    if term is None:
        # v1.7.0: the board reads mt5_running=false as "reporting but NOT
        # TRADING" (platform 5.06) and holds RED on it. Say WHY here, so the
        # log explains the board instead of leaving a silent false.
        log.warning("MT5 terminal_info() is None — reporting mt5_running=false; "
                    "this process is not attached to a live terminal (BB_MT5_PATH=%s)",
                    MT5_TERMINAL_PATH or "<default>")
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
        **identity(),
    }
    if psutil:
        payload["cpu_pct"] = psutil.cpu_percent(interval=None)
        payload["ram_pct"] = psutil.virtual_memory().percent
        payload["disk_pct"] = psutil.disk_usage("C:\\" if os.name == "nt" else "/").percent
    # v1.10.0 (platform 5.161) — the v18 executor's own guard state, read from
    # its /health on this box and forwarded as data. Set BB_EXECUTOR_HEALTH_URL
    # (http://127.0.0.1:8080/health) on the reporter that runs beside the
    # executor; unset = not reported, and the platform says UNKNOWN, never LIVE.
    # Nothing is sent TO the executor; this is a read.
    health_url = os.environ.get("BB_EXECUTOR_HEALTH_URL", "").strip()
    if health_url:
        try:
            h = requests.get(health_url, timeout=3).json()
            keep = {k: h.get(k) for k in (
                "kill_switch", "kill_reason", "kill_kind", "kill_tripped_at", "kill_rearmed_at", "kill_rearms_at",
                "global_stop", "trades_today", "pnl_pct_today", "account_login", "trade_mode_name",
                "git_commit", "service_version", "guards_flag_present", "mt5_connected") if k in h}
            keep["fetched_at"] = datetime.now(timezone.utc).isoformat()
            payload["executor_health"] = keep
        except Exception as exc:  # noqa: BLE001 — an unreadable executor is a reported fact
            payload["executor_health_error"] = f"{health_url}: {exc}"[:255]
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
            "session": trading_session(datetime.fromtimestamp(server_epoch_to_utc(pos.time), tz=timezone.utc)),
            # 1.8.0 — the position comment, verbatim. v7 stamps BS_<md5-8>
            # on its orders and lists the same string beside signal_id in
            # its heartbeat, so the platform can join this row to the
            # decision without this agent knowing anything about signals.
            "comment": getattr(pos, "comment", "") or "",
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
            "comment": "",
        })
        if d.entry == mt5.DEAL_ENTRY_IN and not p["comment"]:
            p["comment"] = getattr(d, "comment", "") or ""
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
        opened = datetime.fromtimestamp(server_epoch_to_utc(p["in"].time), tz=timezone.utc)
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
            "comment": p["comment"],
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
        {"ts": server_epoch_to_utc(r["time"]), "o": float(r["open"]), "h": float(r["high"]),
         "l": float(r["low"]), "c": float(r["close"]),
         "v": float(r["tick_volume"]), "spread": float(r["spread"])}
        for r in rates
    ]
    sent = stored = 0
    rejected = {"future": 0, "forming": 0, "malformed": 0}
    for i in range(0, len(candles), 450):  # server caps 500/request
        batch = candles[i:i + 450]
        ok, _, body = post("/api/v1/heartbeat/candles",
                           {"symbol": symbol, "tf": tf_name,
                            "candles": batch, "source": source})
        if not ok:
            continue
        sent += len(batch)
        stored += int(body.get("stored", len(batch)))
        rejected["future"] += int(body.get("rejected_future", 0))
        rejected["forming"] += int(body.get("rejected_forming", 0))
        rejected["malformed"] += int(body.get("rejected_malformed", 0))
    # v1.4.0: "pushed" must mean "stored". A silent gap between the two is
    # how a one-hour clock error looked healthy in this very log file.
    if stored != sent:
        log.warning("PUSH %s %s: sent %s bars but the platform stored %s "
                    "(rejected: %s future-dated, %s still forming, %s "
                    "malformed)", symbol, tf_name, sent, stored,
                    rejected["future"], rejected["forming"],
                    rejected["malformed"])
    if rejected["future"]:
        log.error("PUSH %s %s: %s FUTURE-DATED bars rejected — this box's "
                  "broker-time offset is WRONG. Stop, pin "
                  "BB_BROKER_UTC_OFFSET, and audit what was already "
                  "stored (scripts/audit_candle_offsets.py on the "
                  "platform).", symbol, tf_name, rejected["future"])
    return stored


def report_candles(source: str = "") -> None:
    """Push recent real OHLC per configured symbol/timeframe (idempotent
    upsert server-side). ~100 bars each cycle keeps feeds gap-free."""
    if not (PUSH_CANDLES and CANDLE_SYMBOLS):
        return
    if CANDLE_PUSH_PAUSED:
        log.error("candle push SKIPPED — %s", CANDLE_PUSH_PAUSED)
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
    BROKER_OFFSET_S = resolve_broker_offset()
    validate_broker_tz(BROKER_OFFSET_S)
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
            # v1.11.0: the number is the PLATFORM's stored count (_push_rates sums
            # "stored" from each reply and warns on sent != stored), so the word
            # says so. "pushed" read as the sender's count and was misread twice.
            log.info("backfill %s %s: %s candles stored by the platform", symbol, tf_name, sent)
            total += sent
    log.info("backfill complete: %s candles stored by the platform. Check /admin/data for feed status.", total)


def probe_depth(bars: int) -> None:
    """Ask MT5 how far back it will ACTUALLY serve, per symbol and
    timeframe, and report it to the platform.

    Run:  python mt5_reporter.py depth

    THIS GATES A DELETION. The platform holds 11,375 SILVER dailies and
    8,960 BTC dailies going back to 2011; MT5's Max-bars-in-chart
    setting is the real ceiling and we have already hit it (XAUUSD 1d
    answered 0 bars with `Terminal: Call failed` at 5000). If a rebuild
    wipes a series the terminal cannot re-serve, that history is gone
    permanently — unlike a wrong timestamp, it has no fix. So the
    platform refuses to wipe anything until this measurement says the
    bars are recoverable. Raising Max bars may lift the ceiling; this
    is how it gets VERIFIED rather than assumed."""
    kwargs = {"path": MT5_TERMINAL_PATH} if MT5_TERMINAL_PATH else {}
    if not mt5.initialize(**kwargs):
        raise SystemExit(f"MT5 initialize failed: {mt5.last_error()}")
    symbols = CANDLE_SYMBOLS or [s.name for s in (mt5.symbols_get() or [])
                                 if s.visible][:10]
    log.info("depth probe: asking for %s bars x %s x %s", bars, symbols,
             [t for t, _ in CANDLE_TFS])
    probes = []
    for symbol in symbols:
        if not mt5.symbol_select(symbol, True):
            log.warning("depth %s: symbol_select failed", symbol)
            probes.append({"symbol": symbol, "tf": "*", "requested": bars,
                           "returned": 0,
                           "error": "symbol not known to this terminal"})
            continue
        for tf_name, tf_const in CANDLE_TFS:
            if tf_const is None:
                continue
            rates = mt5.copy_rates_from_pos(symbol, tf_const, 1, bars)
            n = 0 if rates is None else len(rates)
            entry = {"symbol": symbol, "tf": tf_name, "requested": bars,
                     "returned": n, "error": ""}
            if n:
                entry["oldest_ts"] = server_epoch_to_utc(rates[0]["time"])
                entry["newest_ts"] = server_epoch_to_utc(rates[-1]["time"])
                log.info("depth %s %s: %s bars, oldest %s", symbol, tf_name, n,
                         entry["oldest_ts"])
            else:
                entry["error"] = f"0 bars (last_error={mt5.last_error()})"
                log.warning("depth %s %s: %s — the terminal will NOT serve "
                            "this depth; raise Tools > Options > Charts > "
                            "Max bars in chart", symbol, tf_name,
                            entry["error"])
            probes.append(entry)
    login = str(mt5.account_info().login)
    ok, _, body = post("/api/v1/heartbeat/feed-depth",
                       {"source": f"mt5:{login}", "probes": probes})
    log.info("depth probe reported: %s (%s)", "ok" if ok else "FAILED",
             body.get("stored", 0))


def main() -> None:
    import sys

    if not API_KEY:
        raise SystemExit("Set BB_API_KEY (create one in the platform: Dashboard -> API)")
    if len(sys.argv) > 1 and sys.argv[1] == "depth":
        probe_depth(int(os.environ.get("BB_DEPTH_PROBE_BARS", "20000")))
        return
    if len(sys.argv) > 1 and sys.argv[1] == "backfill":
        backfill(int(os.environ.get("BB_BACKFILL_BARS", "5000")))
        return
    kwargs = {"path": MT5_TERMINAL_PATH} if MT5_TERMINAL_PATH else {}
    if not mt5.initialize(**kwargs):
        raise SystemExit(f"MT5 initialize failed: {mt5.last_error()} — is the terminal running?")
    global BROKER_OFFSET_S
    BROKER_OFFSET_S = resolve_broker_offset()
    validate_broker_tz(BROKER_OFFSET_S)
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
            verify_broker_offset()      # the clock can move under us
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
