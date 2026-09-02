"""⏱ BAR CLOCK — one bar, one age, one set of words (v5.17)

WHY THIS EXISTS. Shyam read a desk at 22:21 where the session panel said
the newest 15m bar was "6m since it CLOSED" and the Scalp lane, in the
same snapshot, said "last bar 21m old". Both were true. A 15m bar that
OPENED at 22:00 closed at 22:15: it is 21 minutes old measured from its
open and 6 minutes old measured from its close, and the page was quietly
using both conventions without naming either.

Freshness is a safety gate. Two conventions for the age of the same bar
is exactly the kind of quiet disagreement this system has paid for
before, so there is now one module that computes it and one phrasing
every consumer prints.

THE GATE BASIS DOES NOT MOVE. Every freshness threshold on this platform
(STALE_BARS × the timeframe) has always compared against the bar's OPEN
timestamp, and it still does — `gate_age_min` is that number, unchanged.
Switching the gate to the close anchor would silently shift every
freshness window by one whole bar, which is a risk change wearing a
tidy-up's clothes. What changes is that the age now arrives with the
anchor it was measured from attached, and the display shows both.

REFERENCE TIME, NOT WALL TIME. The caller passes the reference the gate
uses — `market_reference_time(symbol, now)` — so a weekend freeze stays
a weekend freeze here too. This module never reads the clock itself.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from app.services.market_time import TF_MINUTES, aware

RULE = "bar-clock-v1"

# The one anchor every freshness gate on this platform has always used.
# Named here so a reader of any age on any page can see which of the two
# timestamps the threshold is measured from.
GATE_BASIS = "since_open"


def bar_age(ts: datetime | None, tf: str, ref: datetime,
            stale_bars: int | None = None) -> dict:
    """One bar's age, both ways, from ONE timestamp and ONE reference.

    Every branch returns the same keys. `ts` is the bar's OPEN time —
    the convention the candle table stores and every engine here reads.
    """
    dur = TF_MINUTES.get(tf, 15)
    base = {"rule": RULE, "tf": tf, "bar_minutes": dur, "ref": ref,
            "open_ts": None, "close_ts": None,
            "since_open_min": None, "since_close_min": None,
            "gate_basis": GATE_BASIS, "gate_age_min": None,
            "limit_min": (dur * stale_bars) if stale_bars else None,
            "fresh": None, "span": "", "phrase": "no bar"}
    if ts is None:
        return base
    o = aware(ts)
    c = o + timedelta(minutes=dur)
    since_open = int((ref - o).total_seconds() // 60)
    since_close = int((ref - c).total_seconds() // 60)
    gate = since_open                       # unchanged: the historical basis
    limit = (dur * stale_bars) if stale_bars else None
    return {**base, "open_ts": o, "close_ts": c,
            "since_open_min": since_open,
            "since_close_min": since_close,
            "gate_age_min": gate,
            "limit_min": limit,
            "fresh": (gate <= limit) if limit is not None else None,
            "span": f"{o.strftime('%H:%M')}–{c.strftime('%H:%M')} UTC",
            "phrase": phrase(o, c, since_open, since_close)}


def phrase(open_ts: datetime, close_ts: datetime,
           since_open: int, since_close: int) -> str:
    """The ONE sentence every consumer prints for a bar's age.

    Both anchors, always, in the same order — because the fault was
    never a wrong number, it was two right numbers that could not be
    reconciled by a reader looking at them side by side.
    """
    return (f"bar {open_ts.strftime('%H:%M')}–{close_ts.strftime('%H:%M')} UTC · "
            f"{since_open}m since open · {max(since_close, 0)}m since close")
