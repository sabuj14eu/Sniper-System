"""Central market-time rules — sessions and market-hours staleness.

One module, one truth: the scanner, backtester, radar and reporter docs all
use THESE definitions. Sessions are defined in UTC; DST note: London/NY DST
shifts these boundaries by 1h twice a year — a config-level offset is the
supported adjustment point (BB_SESSION_SHIFT_HOURS), never scattered
hardcoded times.
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

# UTC session boundaries (start hour inclusive → end hour exclusive).
SESSIONS = [
    ("ASIA", 0, 7),
    ("LONDON", 7, 13),
    ("NEW YORK", 13, 21),
    ("ASIA", 21, 24),
]

_SHIFT = int(os.environ.get("BB_SESSION_SHIFT_HOURS", "0"))

WEEKEND_247 = {"BTC", "ETH"}  # kept for compatibility — use trades_weekend()

# v4.3: crypto trades through the weekend whatever the broker calls it.
# Prefix match so XRPUSD/BTCUSD/ETHUSD variants are covered; everything
# else (FX, metals, indices, oil) closes Friday ~22:00 UTC.
CRYPTO_247 = ("BTC", "ETH", "XRP", "SOL", "DOGE", "ADA", "LTC", "BNB", "DOT",
              # v4.12: LINK was missing and a test caught it — it would have
              # been treated as a Fri-22:00-closed market, so a stalled LINK
              # feed could never go STALE on a weekend (the exact v4.3 XRP
              # bug). Any coin added bot-side must be added HERE too.
              "LINK", "AVAX", "MATIC", "TRX", "XLM", "ATOM", "UNI")

# Approximate global FX/CFD week (broker-dependent by a few minutes,
# disclosed wherever shown): Friday 22:00 UTC -> Sunday 22:00 UTC.
WEEK_CLOSE_H = 22   # Friday, UTC
WEEK_OPEN_H = 22    # Sunday, UTC


def trades_weekend(symbol: str) -> bool:
    s = (symbol or "").upper()
    return s in WEEKEND_247 or any(s.startswith(c) for c in CRYPTO_247)


def market_status(symbol: str, now: datetime | None = None) -> dict:
    """Is this symbol's market OPEN right now? The desk's weekend truth:
    a plan on a closed market cannot fill, however good it looks. Crypto
    is 24/7; everything else follows the approximate global week."""
    now = aware(now) if now else datetime.now(timezone.utc)
    if trades_weekend(symbol):
        return {"open": True, "kind": "24/7", "why": "crypto — trades through the weekend"}
    wd, h = now.weekday(), now.hour
    closed = (wd == 4 and h >= WEEK_CLOSE_H) or wd == 5 or (wd == 6 and h < WEEK_OPEN_H)
    if not closed:
        return {"open": True, "kind": "24/5",
                "why": f"inside the trading week (closes Fri {WEEK_CLOSE_H}:00 UTC)"}
    days_ahead = 6 - wd if wd < 6 else 0
    nxt = (now + timedelta(days=days_ahead)).replace(
        hour=WEEK_OPEN_H, minute=0, second=0, microsecond=0)
    mins = int((nxt - now).total_seconds() // 60)
    return {"open": False, "kind": "24/5",
            "why": f"weekend — closed Fri {WEEK_CLOSE_H}:00 UTC to Sun {WEEK_OPEN_H}:00 UTC "
                   f"(approximate; exact minutes are broker-dependent)",
            "next_open_utc": nxt.isoformat(),
            "reopens_in_min": mins,
            "reopens_in": f"{mins // 60}h {mins % 60:02d}m"}

# Canonical timeframe durations — every module measures bars with these.
TF_MINUTES = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240, "1d": 1440}
TF_SECONDS = {k: v * 60 for k, v in TF_MINUTES.items()}


def closed_only(candles, tf: str, now: datetime | None = None):
    """Research-grade filter: keep only candles whose bar has CLOSED
    (ts is the bar's open time; closed when ts + tf duration has passed).
    A forming bar mid-formation is a repainting hazard — backtester and
    scanner must never see it, even if one slips into storage."""
    now = aware(now) if now else datetime.now(timezone.utc)
    dur = timedelta(seconds=TF_SECONDS.get(tf, 0))
    if not dur:
        return list(candles)
    return [c for c in candles if aware(c.ts) + dur <= now]


def aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def session_of(ts: datetime) -> str:
    ts = aware(ts)
    if ts.weekday() >= 5:
        return "WEEKEND"
    hour = (ts.hour - _SHIFT) % 24
    for name, start, end in SESSIONS:
        if start <= hour < end:
            return name
    return "ASIA"


def current_session(now: datetime | None = None) -> str:
    return session_of(now or datetime.now(timezone.utc))


def market_reference_time(symbol: str, now: datetime | None = None) -> datetime:
    """Freshness is measured against the market clock, not the wall clock:
    on weekends a Friday-close candle is the freshest a closed market can
    offer, so non-crypto symbols compare against Friday ~22:00 UTC."""
    now = aware(now) if now else datetime.now(timezone.utc)
    if trades_weekend(symbol):
        return now
    # v4.82 (bot-session perf order #6): the old test was weekday>=5,
    # which missed BOTH edges of the weekend — Friday 22:00–24:00 aged
    # every symbol against a running clock while no bar could arrive
    # (the whole site began reading falsely stale two hours before
    # Saturday), and Sunday AFTER the 22:00 reopen stayed frozen at
    # Friday. Use the same closed predicate as market_status, and
    # freeze exactly while closed.
    wd, h = now.weekday(), now.hour
    closed = (wd == 4 and h >= WEEK_CLOSE_H) or wd == 5 or (wd == 6 and h < WEEK_OPEN_H)
    if not closed:
        return now
    days_back = wd - 4  # Fri=0, Sat=1, Sun=2
    friday = (now - timedelta(days=days_back)).replace(
        hour=WEEK_CLOSE_H, minute=0, second=0, microsecond=0)
    return friday
