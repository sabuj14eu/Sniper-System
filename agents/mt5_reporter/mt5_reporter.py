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
import re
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
REPORTER_VERSION = "1.13.0"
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
# v1.12.1 — A TICK IS A WITNESS ONLY IF IT MOVES. The last tick time seen
# per symbol, kept between reads; and how long the very first read of a
# process waits before it reads again to see whether anything advanced.
_LAST_TICKS: dict = {}
TICK_RESAMPLE_S = float(os.environ.get("BB_TICK_RESAMPLE_S", "5"))
TICK_RESAMPLES = 3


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

    THE 2026-11-20 FINDING (bot side, from this file's own log), and rule 4.
    Rule 2 calls a tick stale only AGAINST THE NEWEST TICK ON THE BOX. On
    Friday at the weekly close every market stopped together — crypto
    paused too — so no tick was stale relative to another. Forty-five
    minutes later three crypto ticks, all equally old, "agreed" on +1h
    where the truth was +2h, and the V18 reporter stopped its candle
    pushes for seventeen hours. Staleness that is shared is invisible to a
    comparison between witnesses.

    Four rules now, each aimed at a failure that happened:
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
    4. A TICK IS A WITNESS ONLY IF IT ADVANCED BETWEEN TWO READS. A
       symbol whose newest tick is the same one seen at the previous
       read is not trading, whatever its age relative to the others. If
       nothing advanced, the clock CANNOT BE MEASURED right now — which
       is "undetectable", never a disagreement with the calendar.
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

    def _read() -> dict:
        out = {}
        for sym in candidates:
            tick = mt5.symbol_info_tick(sym)
            if tick and getattr(tick, "time", 0):
                out[sym] = int(tick.time)
        return out

    ticks = _read()
    if not ticks:
        raise OffsetUndetectable(
            "no symbol returned a tick, so the broker clock cannot be read")
    # Rule 4. Compare with the previous read; the first read of a process
    # has none, so it reads again after a short wait (a live 24/7 symbol
    # ticks many times a second).
    prev = {s: t for s, t in _LAST_TICKS.items() if s in ticks}
    moving = {s for s, t in ticks.items() if s in prev and t > prev[s]}
    tries = 0
    while not moving and not prev and tries < TICK_RESAMPLES:
        tries += 1
        time.sleep(TICK_RESAMPLE_S)
        again = _read()
        moving = {s for s, t in again.items() if s in ticks and t > ticks[s]}
        if moving:
            ticks = again
    _LAST_TICKS.update(ticks)
    if not moving:
        raise OffsetUndetectable(
            f"no symbol's tick advanced between two reads ({len(ticks)} "
            f"answered) — every market that answered is shut or paused, so "
            f"the broker clock cannot be measured right now")

    newest = max(ticks.values())
    fresh, stale = {}, {}
    for sym, t in ticks.items():
        if sym not in moving:
            continue                # answered, but did not move: not a witness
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


# ── PER-BAR CONVERSION (v1.5.0; the calendar corrected in v1.12.0) ─────
# A SCALAR OFFSET CANNOT CONVERT A MULTI-YEAR SERIES. MT5 returns history
# in server WALL-CLOCK time, so the seasonal hour is inside the data.
# Subtracting one number from a 5000-bar backfill is an hour wrong for
# every bar of the opposite season EVEN WHEN DETECTION SUCCEEDS — which is
# how a database full of tidy, self-consistent, half-wrong candles was
# built without anyone seeing an error. So each bar is converted through
# the broker's own DST calendar, and the detected offset is demoted to
# what it should always have been: a VALIDATOR that the configured
# calendar matches reality.
#
# v1.12.0 — THE CALENDAR WAS THE WRONG ONE. v1.5.0 to v1.11.0 converted
# through Europe/Athens (EET/EEST). The broker's server keeps NEW YORK +
# 7 HOURS: its day ends at 17:00 New York, and it changes on the US
# dates. This file's own log proved it on the box: on 2026-11-01 the last
# "offset detected: +3h" line is 06:22:48 UTC and the first "CHANGED …
# now reads +2h" is 06:55:13 UTC — the morning of the US change, a week
# after Europe's. For that week, and for about three weeks every March,
# Athens says +2h while the server is at +3h, so every bar and every
# trade time was stamped ONE HOUR LATE — live, and again in every
# back-fill, in every year. Uniform inside those weeks, so nothing that
# checks a series against itself could see it.
#   The rule: server wall clock − BROKER_SHIFT_H hours IS the reference
#   zone's wall clock, and the reference zone's calendar gives UTC.
#   BB_BROKER_TZ names the reference zone (default America/New_York) and
#   BB_BROKER_TZ_SHIFT_H the shift (default 7 for New York, 0 for any
#   other zone — so a broker truly on Eastern European time is
#   BB_BROKER_TZ=Europe/Athens and nothing else).
# The platform holds the same rule in app/services/broker_clock.py; a
# platform test keeps the two copies equal.
BROKER_REF_TZ_NAME = os.environ.get("BB_BROKER_TZ", "America/New_York")
BROKER_SHIFT_H = int(os.environ.get(
    "BB_BROKER_TZ_SHIFT_H",
    "7" if BROKER_REF_TZ_NAME == "America/New_York" else "0"))
BROKER_TZ_NAME = (f"{BROKER_REF_TZ_NAME}{BROKER_SHIFT_H:+d}h" if BROKER_SHIFT_H
                  else BROKER_REF_TZ_NAME)
try:
    from zoneinfo import ZoneInfo

    BROKER_TZ = ZoneInfo(BROKER_REF_TZ_NAME)
except Exception as _tz_exc:                    # pragma: no cover
    raise SystemExit(
        f"cannot load timezone {BROKER_REF_TZ_NAME!r}: {_tz_exc}. On Windows "
        f"the tz database is not part of the OS — run  pip install tzdata  "
        f"and start again. Do NOT fall back to a fixed offset: that is the "
        f"bug this version exists to remove.")


def server_epoch_to_utc(mt5_time: int) -> int:
    """One MT5 timestamp -> true UTC epoch, through the broker's DST
    calendar.

    MT5 hands back a Unix value whose UTC rendering IS the server's wall
    clock. BROKER_SHIFT_H hours earlier is the reference zone's wall
    clock, and that zone's calendar converts it properly. A June bar
    moves by 3h and a January bar by 2h, which a single subtraction can
    never do — and a bar of late October moves by 3h too, which the
    European calendar got wrong.

    Ambiguity at the autumn fall-back (one wall-clock hour occurs twice)
    resolves to the FIRST occurrence, matching MT5's own ordering."""
    from datetime import datetime, timedelta, timezone

    wall = datetime.fromtimestamp(int(mt5_time), tz=timezone.utc).replace(tzinfo=None)
    local = (wall - timedelta(hours=BROKER_SHIFT_H)).replace(tzinfo=BROKER_TZ, fold=0)
    return int(local.timestamp())


def calendar_offset_s(at_epoch: float | None = None) -> int:
    """What the configured calendar says the server's UTC offset is, in
    seconds, at a UTC instant (default: now)."""
    from datetime import datetime, timezone

    at = datetime.fromtimestamp(time.time() if at_epoch is None else at_epoch,
                                tz=timezone.utc)
    return (int(at.astimezone(BROKER_TZ).utcoffset().total_seconds())
            + BROKER_SHIFT_H * 3600)


def validate_broker_tz(detected_offset_s: int) -> None:
    """Does the configured calendar agree with the clock we just measured?
    If not, every converted bar would be wrong by the difference, so the
    agent refuses rather than writing them."""
    expected_s = calendar_offset_s()
    if expected_s != detected_offset_s:
        raise SystemExit(
            f"REFUSING TO RUN: the calendar {BROKER_TZ_NAME!r} says the broker "
            f"is {expected_s // 3600:+d}h right now, but this terminal's "
            f"clock measures {detected_offset_s // 3600:+d}h. One of them is "
            f"wrong, and converting bars with the wrong calendar mis-stamps "
            f"history by the difference. Set BB_BROKER_TZ (and, for a zone "
            f"other than New York, BB_BROKER_TZ_SHIFT_H) to the broker's "
            f"actual rule: a server whose day ends at 17:00 New York is the "
            f"default, America/New_York with a shift of 7; a server on "
            f"Eastern European time is BB_BROKER_TZ=Europe/Athens.")
    log.info("broker calendar %s validated against a measured %+dh offset",
             BROKER_TZ_NAME, detected_offset_s // 3600)


# Set when the calendar and the measured clock DISAGREE. Candle pushes
# stop; heartbeats continue. Cleared only by a restart, on purpose: a
# clock the calendar cannot explain needs a human to look, not an agent
# that quietly re-stamps.
CANDLE_PUSH_PAUSED = ""
# Set for ONE cycle at a time around a calendar change, while the
# terminal has not followed yet or cannot be measured. Not sticky: the
# next cycle decides again.
CANDLE_PUSH_HELD = ""
# THE SERVER DOES NOT CHANGE ON THE STROKE. On 2026-11-01 New York fell
# back at 06:00 UTC; this terminal still measured +3h at 06:22:48 and
# first read +2h at 06:55:13. So for this long either side of a calendar
# change a disagreement is EXPECTED and candles are held, not condemned.
# Past it, a disagreement is a fault.
CLOCK_CHANGE_WINDOW_S = int(float(os.environ.get("BB_CLOCK_CHANGE_WINDOW_H", "6")) * 3600)


def calendar_change_near(now_epoch: float | None = None) -> bool:
    """Does the calendar change its offset within CLOCK_CHANGE_WINDOW_S
    of now, before or after?"""
    now = time.time() if now_epoch is None else now_epoch
    return (calendar_offset_s(now - CLOCK_CHANGE_WINDOW_S)
            != calendar_offset_s(now + CLOCK_CHANGE_WINDOW_S))


def verify_broker_offset() -> None:
    """Re-check the clock every cycle — AGAINST THE CALENDAR, which is
    the check v1.5.0 to v1.11.0 made only at start.

    What that cost (2026-10-25 to 2026-11-01): the process had been
    running since before Europe changed its clocks. The old every-cycle
    check compared the fresh measurement with the offset IN USE (+3h,
    still true) and found nothing wrong, while the conversion asked a
    calendar that had silently moved to +2h. A week of bars went out an
    hour late with a green log.

    Every cycle now, one of:
    - the measurement and the calendar AGREE. If that is a new offset,
      the clock moved WITH its calendar: two witnesses, so it is adopted
      and said loudly. (Before v1.12.0 this case stopped pushes until a
      human restarted — four days without candles in November 2026 —
      because the measurement was then the only witness of a change.)
    - they DISAGREE within CLOCK_CHANGE_WINDOW_S of a calendar change:
      the server has not followed yet (it took 55 minutes on 2026-11-01).
      This cycle's candles are HELD and the next cycle asks again.
    - they DISAGREE with no calendar change near: candle pushes STOP,
      sticky. That is a wrong calendar or a wrong clock.
    - nothing can be measured (quiet market, no consensus): if the
      calendar still says the offset in use, carry on; if the calendar
      has MOVED and nobody has confirmed it, hold this cycle's candles.
    Bars whose own time falls inside the hours around a change are the
    one thing no rule here can stamp for certain (the server's wall
    clock repeats or skips an hour at a moment only the broker knows);
    only 24/7 symbols trade then, and the platform's audit leaves those
    bars undecided.
    A human pin (BB_BROKER_UTC_OFFSET) replaces the measurement, never
    the calendar: a pin the calendar has left stops pushes too."""
    global CANDLE_PUSH_PAUSED, CANDLE_PUSH_HELD, BROKER_OFFSET_S
    if CANDLE_PUSH_PAUSED:
        return                      # already halted
    CANDLE_PUSH_HELD = ""
    cal = calendar_offset_s()
    if os.environ.get("BB_BROKER_UTC_OFFSET", ""):
        if cal != BROKER_OFFSET_S:
            CANDLE_PUSH_PAUSED = (
                f"the pinned broker offset is {BROKER_OFFSET_S // 3600:+d}h but "
                f"the calendar {BROKER_TZ_NAME} now says {cal // 3600:+d}h. "
                f"Candle pushes are STOPPED. Bars are converted through the "
                f"calendar, so a pin it has left validates nothing: check the "
                f"terminal clock, then remove or correct BB_BROKER_UTC_OFFSET "
                f"and restart.")
            log.error("%s", CANDLE_PUSH_PAUSED)
        return
    try:
        fresh = detect_broker_offset()
    except OffsetUndetectable:
        if cal != BROKER_OFFSET_S:
            CANDLE_PUSH_HELD = (
                f"the calendar {BROKER_TZ_NAME} moved to {cal // 3600:+d}h "
                f"(was {BROKER_OFFSET_S // 3600:+d}h) and the terminal cannot "
                f"be measured right now — holding candles until a measurement "
                f"confirms it")
            log.warning("%s", CANDLE_PUSH_HELD)
        return                      # cannot re-check now
    if fresh != cal and calendar_change_near():
        CANDLE_PUSH_HELD = (
            f"the calendar {BROKER_TZ_NAME} says {cal // 3600:+d}h and the "
            f"terminal measures {fresh // 3600:+d}h, within "
            f"{CLOCK_CHANGE_WINDOW_S // 3600}h of a calendar change — the "
            f"server has not followed yet; holding candles until they agree")
        log.warning("%s", CANDLE_PUSH_HELD)
        return
    if fresh != cal:
        CANDLE_PUSH_PAUSED = (
            f"broker clock and calendar DISAGREE: the terminal measures "
            f"{fresh // 3600:+d}h, the calendar {BROKER_TZ_NAME} says "
            f"{cal // 3600:+d}h (offset in use was "
            f"{BROKER_OFFSET_S // 3600:+d}h). Candle pushes are STOPPED so "
            f"nothing is stamped on a clock nobody confirmed. Heartbeats "
            f"continue. Check the terminal clock and the broker's DST rule "
            f"(BB_BROKER_TZ, BB_BROKER_TZ_SHIFT_H), restart, then audit "
            f"anything pushed since the two parted.")
        log.error("%s", CANDLE_PUSH_PAUSED)
        return
    if fresh != BROKER_OFFSET_S:
        log.warning("broker clock MOVED WITH ITS CALENDAR: was %+dh, now %+dh — "
                    "the terminal's measurement and the calendar %s agree, so "
                    "candle pushes continue (bars are converted one by one "
                    "through the calendar)", BROKER_OFFSET_S // 3600,
                    fresh // 3600, BROKER_TZ_NAME)
        BROKER_OFFSET_S = fresh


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
        # v1.12.0 (the Terminal's change B, approved 2026-11-21) —
        # append-only: three values the terminal already reports and the
        # platform could only mark NOT AVAILABLE. Read, never derived:
        # used margin is NOT equity minus free margin. trade_mode is the
        # broker's own word for the account: 0 demo, 1 contest, 2 real.
        **account_extras(info),
    })
    return ok


def account_extras(info) -> dict:
    """margin, margin_level and trade_mode off `mt5.account_info()`. A
    field the terminal does not offer is LEFT OUT, so the platform keeps
    saying NOT AVAILABLE instead of receiving an invented zero."""
    out = {}
    for key, attr, cast in (("margin", "margin", float),
                            ("margin_level", "margin_level", float),
                            ("trade_mode", "trade_mode", int)):
        val = getattr(info, attr, None)
        if val is None:
            continue
        try:
            out[key] = cast(val)
        except (TypeError, ValueError):
            continue
    return out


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
_TF_SECONDS = {"1m": 60, "5m": 300, "15m": 900, "30m": 1800,
               "1h": 3600, "4h": 14400, "1d": 86400}
# v1.12.0: how long after a bar's own end it may be sent from position 0.
LAST_BAR_GRACE_S = int(os.environ.get("BB_LAST_BAR_GRACE_S", "5"))
CANDLE_TFS = []
for _name in _TF_NAMES:
    if _name in _TF_CONSTS and _TF_CONSTS[_name] is not None:
        CANDLE_TFS.append((_name, _TF_CONSTS[_name]))
    else:
        log.warning("BB_CANDLE_TFS entry %r is not a known timeframe "
                    "(known: %s) — SKIPPED", _name, ", ".join(_TF_CONSTS))


# ── CONTRACT ROLL (v1.13.0) ─────────────────────────────────────────────
# A DATED CONTRACT DIES AND THE SETTING DOES NOT KNOW. BB_CANDLE_SYMBOLS
# names `DXY_Z6`, `VIX_Z6`: one contract of a chain. When the broker moves
# on, the terminal either keeps the old name with its last quote frozen
# (DXY_Z6, 2026-12-11: this reporter pushed Friday's bars for four days
# and every log line looked clean) or drops the name (VIX_Z6, 2026-12-14:
# "symbol_select failed", 0 bars). Both times a person had to notice and
# edit a registry value by hand, and that returns every month.
#
# So a configured name that ends in a contract code (`_H7`: month letter,
# year digits — the same pattern the platform strips at its door, so
# `DXY_H7` and `DXY_M7` both arrive as DXY) is a STARTING POINT, and this
# reporter moves FORWARD along the chain when the terminal proves the
# contract dead. The setting is never rewritten.
#
# THE RULE, and what each part is for:
# 1. TWO WITNESSES, COMPARED WITH EACH OTHER. A contract is dead only when
#    BOTH its last tick AND its newest 1m bar are at least ROLL_LAG_S older
#    than a LATER contract's. Both stamps are the terminal's own server
#    clock, so no offset is involved; and two contracts of one product
#    share their trading hours, so across a daily break or a weekend they
#    stop together and the lag is zero — a closed market is never a roll.
#    One witness alone, or the two disagreeing, decides nothing.
# 2. A NAME THE TERMINAL REFUSES is dead when a later contract gives a
#    tick and a 1m bar. (That refusal already pushed 0 bars before 1.13.0.)
# 3. TWICE IN A ROW. A verdict counts only after the same answer on
#    ROLL_CONFIRM consecutive cycles; until the first one a dated symbol is
#    HELD (no bars), so a restart never pushes a dead contract's bars over
#    the live one's for a minute.
# 4. FORWARD ONLY. Never an earlier contract than the one in the setting,
#    never back from a confirmed one.
# 5. NO PROOF, NO MOVE. With nothing to compare against, the configured
#    (or last confirmed) name is pushed exactly as before 1.13.0 and the
#    log says the contract is ASSUMED. Worst case = the old behaviour.
# A wrong pick would write another contract's prices under the same name;
# that is why every doubt above resolves to "stay".
# WHAT A ROLL DOES TO THE SERIES (unchanged from a hand edit): the newest
# 100 bars of each timeframe are re-sent from the new contract, so the
# price step between the two contracts sits 100 bars back on each
# timeframe. Every roll is written to contract_rolls.log beside this file.
# Off switch: BB_ROLL_AUTO=0.
CONTRACT_RE = re.compile(r"^(.+)_([FGHJKMNQUVXZ])(\d{1,2})$")
_MONTH_CODES = "FGHJKMNQUVXZ"
ROLL_AUTO = os.environ.get("BB_ROLL_AUTO", "1") == "1"
ROLL_LAG_S = int(os.environ.get("BB_ROLL_LAG_S", "3600"))
ROLL_BAR_SLACK_S = 120          # a 1m bar opens up to a minute before its last tick
ROLL_LOOKAHEAD = 3              # later contracts asked per symbol
ROLL_CONFIRM = 2                # equal verdicts in a row before a proven answer counts
ROLL_CONFIRM_ASSUMED = 3        # ... before an unproven "stay" counts (a just-added contract needs a moment to quote)
ROLL_START_HOLD = 5             # cycles a dated symbol may stay unconfirmed before its configured name is pushed as before
ROLL_LOG = os.environ.get("BB_ROLL_LOG", "") or os.path.join(os.path.dirname(SCRIPT_PATH), "contract_rolls.log")
LIVE, ASSUMED, UNDECIDED = "LIVE", "ASSUMED", "UNDECIDED"
_CONTRACT: dict = {}            # configured name -> confirmed name
_CONTRACT_PENDING: dict = {}    # configured name -> [status, name, times seen in a row]
_CONTRACT_CYCLES: dict = {}     # configured name -> cycles since this process started
_CONTRACT_SAID: dict = {}       # configured name -> the last line logged about it


def contract_key(name: str, now_year: int | None = None):
    """(root, year, month 0-11) of a dated contract name, or None. One year
    digit means the year nearest to now that ends in it."""
    m = CONTRACT_RE.match(str(name or ""))
    if not m:
        return None
    root, code, digits = m.group(1), m.group(2), m.group(3)
    if now_year is None:
        now_year = datetime.now(timezone.utc).year
    if len(digits) == 2:
        year = 2000 + int(digits)
    else:
        base = now_year - now_year % 10 + int(digits)
        year = min((base - 10, base, base + 10), key=lambda y: abs(y - now_year))
    return root, year, _MONTH_CODES.index(code)


def choose_contract(configured: str, listed, ticks: dict, bars: dict,
                    lag_s: int | None = None, now_year: int | None = None) -> tuple:
    """PURE. Which contract of `configured`'s chain is live, from what the
    terminal said: `listed` = the names it agreed to select, `ticks` = last
    tick time per name, `bars` = newest 1m bar time per name (0 = none; all
    in the terminal's own server clock). Returns (status, name, why):
    LIVE = proven by comparison; ASSUMED = nothing to compare with, the
    configured name stands; UNDECIDED = the witnesses do not allow an
    answer (name is None)."""
    lag = ROLL_LAG_S if lag_s is None else lag_s
    key = contract_key(configured, now_year)
    if key is None:
        return LIVE, configured, "not a dated contract"
    have = set(listed or [])
    later = []
    for n in have:
        k = contract_key(n, now_year)
        if k and k[0] == key[0] and k[1:] > key[1:]:
            later.append((k[1:], n))
    chain = [n for _k, n in sorted(later)][:ROLL_LOOKAHEAD]
    if not chain:
        return ASSUMED, configured, f"the terminal offers no later contract of {key[0]}"
    cur, moved = configured, []
    for nxt in chain:
        tn, bn = int(ticks.get(nxt) or 0), int(bars.get(nxt) or 0)
        answers = tn > 0 and bn > 0
        if cur not in have:
            if not answers:
                return UNDECIDED, None, (f"the terminal refuses {cur} and {nxt} gives "
                                         f"no tick or no 1m bar yet")
            moved.append(f"the terminal refuses {cur}; {nxt} gives a tick and a 1m bar")
            cur = nxt
            continue
        if not answers:
            why = f"{nxt} gives no tick or no 1m bar, so {cur} cannot be compared"
            return (LIVE if moved else ASSUMED), cur, "; ".join(moved + [why])
        tc, bc = int(ticks.get(cur) or 0), int(bars.get(cur) or 0)
        tick_dead = tc <= 0 or tn - tc >= lag
        bar_dead = bc <= 0 or bn - bc >= lag - ROLL_BAR_SLACK_S
        if tick_dead and bar_dead:
            moved.append(f"{cur} is behind {nxt} by "
                         f"{'no tick at all' if tc <= 0 else str(tn - tc) + 's of ticks'} and "
                         f"{'no 1m bar at all' if bc <= 0 else str(bn - bc) + 's of 1m bars'}")
            cur = nxt
            continue
        if tick_dead or bar_dead:
            return UNDECIDED, None, (
                f"the two witnesses disagree about {cur} against {nxt}: ticks "
                f"{'none' if tc <= 0 else str(tn - tc) + 's'} behind, 1m bars "
                f"{'none' if bc <= 0 else str(bn - bc) + 's'} behind")
        return LIVE, cur, "; ".join(moved + [f"{cur} and {nxt} both trade "
                                             f"(ticks {tn - tc}s apart)"])
    return LIVE, cur, "; ".join(moved)


def contract_witnesses(configured: str) -> tuple:
    """Ask the terminal about `configured` and the next contracts of its
    chain: (listed, ticks, bars) for choose_contract. Reads only — except
    that asking for a quote puts the later contracts into Market Watch."""
    key = contract_key(configured)
    root = key[0]
    names = set()
    try:
        for s in (mt5.symbols_get(group=f"{root}_*") or []):
            names.add(str(getattr(s, "name", "")))
    except Exception as exc:  # noqa: BLE001 — a terminal that cannot list is a fact, not a crash
        log.warning("contract %s: the terminal could not list %s_* (%s)", configured, root, exc)
    if not names:
        # No list (an older terminal, or a filter it does not take): ask
        # for the next 18 monthly names one by one instead.
        year, month = key[1], key[2]
        for _ in range(18):
            month += 1
            if month == 12:
                year, month = year + 1, 0
            for digits in (str(year % 10), f"{year % 100:02d}"):
                name = f"{root}_{_MONTH_CODES[month]}{digits}"
                if mt5.symbol_info(name) is not None:
                    names.add(name)
    later = []
    for n in names:
        k = contract_key(n)
        if k and k[0] == root and k[1:] > key[1:]:
            later.append((k[1:], n))
    asked = [configured] + [n for _k, n in sorted(later)][:ROLL_LOOKAHEAD]
    listed, ticks, bars = [], {}, {}
    for n in asked:
        if not mt5.symbol_select(n, True):
            continue
        listed.append(n)
        tick = mt5.symbol_info_tick(n)
        ticks[n] = int(getattr(tick, "time", 0) or 0) if tick else 0
        rates = mt5.copy_rates_from_pos(n, _TF_CONSTS.get("1m"), 0, 1)
        bars[n] = int(rates[-1]["time"]) if rates is not None and len(rates) else 0
    return listed, ticks, bars


def _server_clock(t: int) -> str:
    return (datetime.fromtimestamp(int(t), timezone.utc).strftime("%m-%d %H:%M:%S")
            if t else "none")


def _record_roll(configured: str, was: str, now_name: str, why: str) -> None:
    line = "\t".join((datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
                      configured, was, now_name, why))
    try:
        with open(ROLL_LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError as exc:
        log.warning("contract roll could not be written to %s (%s)", ROLL_LOG, exc)


def resolve_contracts() -> None:
    """One look per cycle at every dated symbol in BB_CANDLE_SYMBOLS. Moves
    the confirmed contract forward only on the same proven answer twice."""
    for sym in CANDLE_SYMBOLS:
        key = contract_key(sym)
        if key is None:
            continue
        _CONTRACT_CYCLES[sym] = _CONTRACT_CYCLES.get(sym, 0) + 1
        seen = ""
        try:
            listed, ticks, bars = contract_witnesses(sym)
            status, name, why = choose_contract(sym, listed, ticks, bars)
            seen = " | ".join(f"{n}: tick {_server_clock(ticks.get(n, 0))}, 1m bar "
                              f"{_server_clock(bars.get(n, 0))}" for n in listed)
        except Exception as exc:  # noqa: BLE001 — never let a look at the chain stop the heartbeat
            status, name, why = UNDECIDED, None, f"the terminal could not be asked ({type(exc).__name__}: {exc})"
        if status == UNDECIDED:
            _CONTRACT_PENDING.pop(sym, None)
        else:
            pend = _CONTRACT_PENDING.get(sym)
            if pend and pend[0] == status and pend[1] == name:
                pend[2] += 1
            else:
                _CONTRACT_PENDING[sym] = [status, name, 1]
        confirmed = _CONTRACT.get(sym)
        pend = _CONTRACT_PENDING.get(sym)
        if pend and name != confirmed and pend[2] >= (
                ROLL_CONFIRM if status == LIVE else ROLL_CONFIRM_ASSUMED):
            back = confirmed and contract_key(name)[1:] < contract_key(confirmed)[1:]
            if not back:
                _CONTRACT[sym] = name
                if confirmed:
                    log.warning("CONTRACT ROLL %s: %s -> %s — %s", key[0], confirmed, name, why)
                    _record_roll(sym, confirmed, name, why)
                elif name != sym:
                    log.warning("CONTRACT %s: the setting says %s, the live contract is %s — %s "
                                "(the setting is not changed)", key[0], sym, name, why)
                    _record_roll(sym, sym, name, "at start: " + why)
                else:
                    log.info("contract %s: %s confirmed (%s) — %s", key[0], name, status, why)
                confirmed = name
        # One line when the answer CHANGES (the seconds inside `why` move every
        # cycle and are not a change), and every 30 cycles while unconfirmed.
        said = f"{status} {name or '-'} pushing {live_contract(sym) or 'NOTHING YET'}"
        cycles = _CONTRACT_CYCLES[sym]
        if said != _CONTRACT_SAID.get(sym) or (not confirmed and cycles % 30 == 0):
            _CONTRACT_SAID[sym] = said
            level = logging.WARNING if status == UNDECIDED else logging.INFO
            log.log(level, "contract %s (setting %s, pushing %s): %s %s — %s%s", key[0], sym,
                    live_contract(sym) or "NOTHING YET", status, name or "-", why,
                    f" [{seen}]" if seen else "")


def live_contract(sym: str):
    """The MT5 name to push for a configured symbol; None = held this cycle
    (a dated symbol whose contract is not confirmed yet, at start only)."""
    if not ROLL_AUTO or contract_key(sym) is None:
        return sym
    got = _CONTRACT.get(sym)
    if got:
        return got
    if _CONTRACT_CYCLES.get(sym, 0) >= ROLL_START_HOLD:
        return sym              # no proof either way after the hold: as before 1.13.0
    return None


def live_symbols_now(symbols=None, wait_s: float | None = None) -> list:
    """For the one-shot tools (backfill, the comparison): the configured
    list with each dated name replaced by its PROVEN live contract — two
    equal LIVE readings `wait_s` apart — and left as configured otherwise."""
    out = []
    pause = TICK_RESAMPLE_S if wait_s is None else wait_s
    for sym in list(CANDLE_SYMBOLS if symbols is None else symbols):
        if not ROLL_AUTO or contract_key(sym) is None:
            out.append(sym)
            continue
        try:
            first = choose_contract(sym, *contract_witnesses(sym))
            if first[0] == LIVE and first[1] != sym:
                time.sleep(pause)
                second = choose_contract(sym, *contract_witnesses(sym))
                if second[0] == LIVE and second[1] == first[1]:
                    log.warning("contract %s: the setting says %s, using %s — %s",
                                contract_key(sym)[0], sym, first[1], first[2])
                    out.append(first[1])
                    continue
        except Exception as exc:  # noqa: BLE001
            log.warning("contract %s: could not be checked (%s); using the configured name", sym, exc)
        out.append(sym)
    return out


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
    # Research data must contain CLOSED candles only — a partial bar
    # mid-formation is a repainting/look-ahead hazard.
    #
    # Until v1.11.0 this read from position 1 and never looked at position
    # 0, "the currently forming bar". That is true while a market trades.
    # ACROSS A BREAK IT IS NOT: no new bar is created, so position 0 is the
    # last bar BEFORE the break — a bar whose period is over — and it was
    # held back until the first bar after the reopen pushed it to position
    # 1. Seen on 2026-11-11 and 2026-11-18 (gold's 21:45 bar arriving at
    # 23:00) and over a weekend on 2026-11-21 (every symbol one bar short).
    #
    # v1.12.0: read from position 0 and keep that one bar only when it is
    # CLOSED BY THE CLOCK — its own end, converted through the broker
    # calendar, is at least LAST_BAR_GRACE_S behind this box's UTC clock.
    # The end is computed in SERVER time and then converted, so the
    # 25-hour day of the autumn change is not called closed an hour early.
    # Two witnesses: this check, and the platform, which refuses any bar
    # with ts + tf > now on ITS clock and reports it as rejected_forming.
    # Not a tick's time: a tick stops at the start of the break, the exact
    # moment the answer is needed (that was the 2026-08-20 incident).
    if start_pos <= 1:
        rates = mt5.copy_rates_from_pos(symbol, tf_const, 0, count + 1)
        if rates is not None and len(rates):
            if bar_is_closed(int(rates[-1]["time"]), tf_name):
                rates = rates[-count:]          # the newest bar is a closed fact
            else:
                rates = rates[:-1]              # still forming: as before
    else:
        rates = mt5.copy_rates_from_pos(symbol, tf_const, start_pos, count)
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


def bar_is_closed(server_time: int, tf_name: str, now_utc: float | None = None) -> bool:
    """Is the bar that opened at `server_time` (MT5's server wall clock)
    over? Its end is the next boundary in SERVER time, converted through
    the calendar — never `utc + period`, which is an hour short on the
    25-hour day. An unknown timeframe is never called closed."""
    period = _TF_SECONDS.get(tf_name)
    if not period:
        return False
    end_utc = server_epoch_to_utc(int(server_time) + period)
    now = time.time() if now_utc is None else now_utc
    return end_utc + LAST_BAR_GRACE_S <= now


def report_candles(source: str = "") -> None:
    """Push recent real OHLC per configured symbol/timeframe (idempotent
    upsert server-side). ~100 bars each cycle keeps feeds gap-free."""
    if not (PUSH_CANDLES and CANDLE_SYMBOLS):
        return
    if CANDLE_PUSH_PAUSED:
        log.error("candle push SKIPPED — %s", CANDLE_PUSH_PAUSED)
        return
    if CANDLE_PUSH_HELD:
        log.warning("candle push HELD this cycle — %s", CANDLE_PUSH_HELD)
        return
    if ROLL_AUTO:
        resolve_contracts()
    for configured in CANDLE_SYMBOLS:
        symbol = live_contract(configured)
        if symbol is None:
            log.warning("candle push HELD for %s this cycle — its live contract "
                        "is not confirmed yet", configured)
            continue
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
    symbols = live_symbols_now() or [s.name for s in (mt5.symbols_get() or []) if s.visible][:10]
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
