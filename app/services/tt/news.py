"""Trading Terminal — the calendar's events for the chart (5.313). READ-ONLY: no order is built, checked or sent here.

Shyam, 30 Dec 2026: "Also do not see tradingview style News circle."

What goes out is what the platform's calendar table already holds (`economic_events`, filled by the news feed) for
the asset on the chart. Nothing is added to it and nothing is interpreted.

* **The asset.** The chart speaks the broker's name (`USTEC`, `DXY_H7`); the calendar speaks the platform's (`US100`,
  `DXY`). The fold is `webhooks.canonical_symbol`, the one every ingest uses.
* **The clock.** The chart's time axis is the BROKER'S clock. An event is stored in UTC. It is given a place on the
  axis only through `broker_clock` (New York + 7 hours, the rule measured by two witnesses) and ONLY for a server of
  the broker that rule was measured on (`CLOCK_SERVERS`). For any other server the clock is NOT KNOWN: the events go
  out with their UTC time and with no place on the axis, and the page draws no circle for them.
* **An empty answer is not "no news".** `stored_until` is the latest event the calendar holds for ANY asset. When it
  is in the past, or there is none, what is coming is UNKNOWN (Freshness Law: missing news is not low risk).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from app.services import broker_clock

BACK_DAYS = 14
AHEAD_DAYS = 7
MAX_EVENTS = 300
CLOCK_DAYS = 45                      # 5.316: how far back the clock's offsets are given (500 H1 bars are about a month)
CLOCK_SERVERS = ("ICMARKETS",)       # server names that start so keep `broker_clock.NAME` (CLAUDE.md, measured 21 Nov 2026)


def _utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def clock_known(acc: Any) -> bool:
    server = (getattr(acc, "broker_server", "") or getattr(acc, "server", "") or "").upper().replace(" ", "")
    return bool(server) and server.startswith(CLOCK_SERVERS)


def clock_offsets(now: datetime, days: int = CLOCK_DAYS) -> list:
    """The broker's clock minus UTC over the last `days`, as `[from, seconds]` rows, oldest first (5.316).

    `from` is a time on the BROKER'S clock (what a bar of the chart carries); the first row's is None: it holds from
    the start of the window. A chart of 500 bars can cross a season change, and one number cannot convert a series
    that does (CLAUDE.md, "a scalar offset cannot convert a multi-year series"): the page looks each bar up here.
    Read hour by hour from `broker_clock`, the one rule; nothing is assumed about when a change falls. In autumn one
    hour of the broker's clock occurs twice: it is given to the season BEFORE the change, the first occurrence, as
    `broker_clock.wall_to_utc` resolves it (a test holds the two equal)."""
    start = _utc(now).replace(minute=0, second=0, microsecond=0) - timedelta(days=days)
    out, last = [], None
    for h in range(days * 24 + 2):
        at = start + timedelta(hours=h)
        off = broker_clock.offset_s(at)
        if off != last:
            out.append([None if last is None else int(at.timestamp()) + max(off, last), off])
            last = off
    return out


def for_symbol(db: Any, acc: Any, symbol: str, now: datetime | None = None) -> dict:
    from sqlalchemy import func

    from app.models.trading import EconomicEvent
    from app.routers.webhooks import canonical_symbol

    now = _utc(now) if now is not None else datetime.now(timezone.utc)
    asset = canonical_symbol(symbol or "")
    known = clock_known(acc)
    rows = (db.query(EconomicEvent)
            .filter(EconomicEvent.event_time >= now - timedelta(days=BACK_DAYS),
                    EconomicEvent.event_time <= now + timedelta(days=AHEAD_DAYS))
            .order_by(EconomicEvent.event_time).all())
    events = []
    for e in rows:
        if asset not in (e.affected_symbols or []):
            continue
        at = _utc(e.event_time)
        utc = int(at.timestamp())
        events.append({"title": e.title, "impact": (e.impact or "").lower(), "currency": e.currency or "", "utc": utc,
                       "server": utc + broker_clock.offset_s(at) if known else None,
                       "expected": e.expected, "previous": e.previous, "actual": e.actual})
    dropped = max(0, len(events) - MAX_EVENTS)
    if dropped:                                           # the oldest go first; what is coming is never cut
        events = events[dropped:]
    last = db.query(func.max(EconomicEvent.event_time)).scalar()
    return {"symbol": symbol, "asset": asset, "events": events, "dropped": dropped,
            "clock": broker_clock.NAME if known else None,
            "server_now": int(now.timestamp()) + broker_clock.offset_s(now) if known else None,
            "offsets": clock_offsets(now) if known else None,
            "now_utc": int(now.timestamp()), "back_days": BACK_DAYS, "ahead_days": AHEAD_DAYS,
            "stored_until": int(_utc(last).timestamp()) if last is not None else None}
