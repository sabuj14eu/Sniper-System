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

WEEKEND_247 = {"BTC", "ETH"}  # markets that trade through the weekend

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
    if symbol in WEEKEND_247 or now.weekday() < 5:
        return now
    days_back = now.weekday() - 4  # Sat=1, Sun=2
    friday = (now - timedelta(days=days_back)).replace(hour=22, minute=0, second=0, microsecond=0)
    return min(now, friday) if friday < now else friday
