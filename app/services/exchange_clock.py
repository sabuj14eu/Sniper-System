"""Real exchange session clock — DST-correct via zoneinfo, holiday-aware
via the live news feed (impact="holiday" events).

This clock powers DISPLAY (Session Command Center / Session Analysis).
Research bucketing (backtests, Factory session families) intentionally
keeps the fixed UTC partition in market_time.py so historical results stay
reproducible — two clocks, two jobs, both honest about which they are.

States: PRE-OPEN (within 2h of cash open) -> OPEN -> ACTIVE -> CLOSING
(last 30m) -> CLOSED. Weekend/holiday -> CLOSED with the reason.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.models.trading import EconomicEvent
from app.models.user import utcnow

# name, tz, open (h,m), close (h,m), label
MARKETS = [
    ("TOKYO", "Asia/Tokyo", (9, 0), (15, 0), "Asia cash"),
    ("LONDON", "Europe/London", (8, 0), (16, 30), "London cash"),
    ("NEW YORK", "America/New_York", (9, 30), (16, 0), "US cash"),
]
PRE_OPEN_H = 2
CLOSING_M = 30


def market_state(name: str, tz: str, o: tuple, c: tuple, now_utc: datetime) -> dict:
    z = ZoneInfo(tz)
    local = now_utc.astimezone(z)
    open_t = local.replace(hour=o[0], minute=o[1], second=0, microsecond=0)
    close_t = local.replace(hour=c[0], minute=c[1], second=0, microsecond=0)
    weekend = local.weekday() >= 5

    def mins(delta):
        return int(delta.total_seconds() // 60)

    if weekend:
        days = 7 - local.weekday()
        nxt = (open_t + timedelta(days=days))
        return {"name": name, "state": "CLOSED", "why": "weekend",
                "next_open_min": mins(nxt - local)}
    if local < open_t - timedelta(hours=PRE_OPEN_H):
        return {"name": name, "state": "CLOSED", "why": "before pre-open",
                "next_open_min": mins(open_t - local)}
    if local < open_t:
        return {"name": name, "state": "PRE-OPEN", "why": "scenarios only — no active-session claim",
                "next_open_min": mins(open_t - local)}
    if local < close_t - timedelta(minutes=CLOSING_M):
        total = mins(close_t - open_t)
        return {"name": name, "state": "ACTIVE",
                "elapsed_pct": round(mins(local - open_t) / total * 100),
                "close_in_min": mins(close_t - local)}
    if local < close_t:
        return {"name": name, "state": "CLOSING", "close_in_min": mins(close_t - local)}
    nxt = open_t + timedelta(days=3 if local.weekday() == 4 else 1)
    return {"name": name, "state": "CLOSED", "why": "after close",
            "next_open_min": mins(nxt - local)}


def exchange_states(db, now_utc: datetime | None = None) -> list[dict]:
    now_utc = now_utc or utcnow()
    # Holiday awareness from the LIVE feed: impact="holiday" events today.
    day0 = now_utc.replace(hour=0, minute=0, second=0, microsecond=0)
    holidays = (db.query(EconomicEvent)
                .filter(EconomicEvent.impact == "holiday",
                        EconomicEvent.event_time >= day0,
                        EconomicEvent.event_time < day0 + timedelta(days=1)).all())
    out = []
    for name, tz, o, c, label in MARKETS:
        st = market_state(name, tz, o, c, now_utc)
        st["label"] = label
        hol = [h.title for h in holidays if name.split()[0].lower() in (h.title or "").lower()
               or any(cur in (h.title or "") for cur in ("USD",) if name == "NEW YORK")]
        if hol and st["state"] not in ("CLOSED",):
            st["holiday_note"] = f"⚠ holiday event today: {hol[0]} — expect thin liquidity"
        out.append(st)
    return out
