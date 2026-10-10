"""🗽 SESSION WINDOW — "today's session" defined exactly once (v5.25, item 7)

WHY THIS EXISTS. Three places defined the New York window on their own:
`mgmt.NY_OPEN_H/NY_CLOSE_H` (13/21, "mirrors market_time.SESSIONS"),
`session_center.SESSION_WINDOWS` (its own copy of the same tuple), and
two templates that printed "last 8 closed 15m bars before 13:00 UTC" as
a literal. Three copies agree today. Nothing makes them agree tomorrow,
and the question "does the 13:00 bar belong to NY or to pre-NY" had no
written answer anywhere — it was whatever `aware(c.ts) < open_dt`
happened to do.

THE DEFINITION (canonical, UTC, derived from market_time.SESSIONS):

  timezone         UTC. `BB_SESSION_SHIFT_HOURS` (market_time._SHIFT)
                   shifts every boundary by the same whole hours — the
                   same knob session_of() already honours.
  session start    13:00 UTC (the "NEW YORK" row of SESSIONS), inclusive
  session end      21:00 UTC, exclusive
  bar inclusion    a 15m bar belongs to the window that contains its OPEN
                   timestamp. The candle table stores the open; a bar is
                   never split and never counted twice.
  boundary         [13:00, 21:00): the bar that OPENS at 13:00 is the
                   first NY bar; the bar that opens at 12:45 (closes at
                   13:00) is the LAST pre-NY bar; the bar that opens at
                   21:00 is outside the session.
  pre-NY range     the PRE_RANGE_BARS (8) fifteen-minute slots
                   immediately before the open — opens 11:00, 11:15, …,
                   12:45 — measured from CLOSED bars only. Fewer than 8
                   stored slots means the range is NOT MEASURABLE, never
                   "the last eight bars we happen to have" (a gap-fill
                   would quietly reach back into Asia).

Every consumer — the NY state machine, the Trade Desk, the chart, the
radar and the session tests — reads THIS module. Nothing here reads the
database or the clock; it is pure arithmetic over timestamps so it can
be tested at the boundary (12:45 / 13:00 / 13:15) without a fixture.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from app.services.market_time import SESSION_CLOCKS, SESSION_RULE, _SHIFT, aware, session_bounds

RULE = "session-window-v2"      # v5.101 — the window follows the exchange clock (session-clock-v2)
TZ = "America/New_York → UTC"
BAR_MIN = 15
PRE_RANGE_BARS = 8


def _ny_hours() -> tuple[int, int]:
    for name, _tz, start, end in SESSION_CLOCKS:
        if name == "NEW YORK":
            return start, end
    raise RuntimeError("market_time.SESSION_CLOCKS carries no NEW YORK row")


NY_OPEN_H, NY_CLOSE_H = _ny_hours()          # New York LOCAL hours (08, 17); UTC moves with DST


def ny_window(now: datetime) -> dict:
    """The canonical New York window for the UTC day of `now`, from the
    exchange clock (08:00–17:00 America/New_York, so 12:00–21:00 UTC in
    summer and 13:00–22:00 UTC in winter). Pure."""
    now = aware(now)
    open_ts, close_ts = session_bounds("NEW YORK", now)
    pre_start = open_ts - timedelta(minutes=BAR_MIN * PRE_RANGE_BARS)
    if now < open_ts:
        phase = "PRE"
    elif now < close_ts:
        phase = "IN"
    else:
        phase = "POST"
    return {
        "rule": RULE, "tz": TZ, "name": "NEW YORK", "clock_rule": SESSION_RULE,
        "open_ts": open_ts, "close_ts": close_ts,
        "pre_start_ts": pre_start, "pre_end_ts": open_ts,
        "bar_minutes": BAR_MIN, "pre_range_bars": PRE_RANGE_BARS,
        "shift_h": _SHIFT, "phase": phase,
        "inclusion": ("a 15m bar belongs to the window that contains its "
                      "OPEN timestamp; windows are [start, end)"),
        "boundary": (f"the bar opening {open_ts:%H:%M} UTC is the first NY "
                     f"bar; the bar opening "
                     f"{(open_ts - timedelta(minutes=BAR_MIN)):%H:%M} UTC "
                     f"(closing {open_ts:%H:%M}) is the last pre-NY bar"),
        "pre_range_def": (f"the {PRE_RANGE_BARS} closed 15m bars opening "
                          f"{pre_start:%H:%M}–"
                          f"{(open_ts - timedelta(minutes=BAR_MIN)):%H:%M} "
                          f"UTC"),
    }


def in_window(ts: datetime, start: datetime, end: datetime) -> bool:
    """Half-open membership on the bar's OPEN timestamp."""
    t = aware(ts)
    return start <= t < end


def pre_range_bars(bars, win: dict) -> list:
    """Closed bars whose OPEN lies in [pre_start, open). Sorted by ts."""
    out = [c for c in bars if in_window(c.ts, win["pre_start_ts"], win["pre_end_ts"])]
    return sorted(out, key=lambda c: aware(c.ts))


def session_bars(bars, win: dict) -> list:
    """Closed bars whose OPEN lies in [open, close). Sorted by ts."""
    out = [c for c in bars if in_window(c.ts, win["open_ts"], win["close_ts"])]
    return sorted(out, key=lambda c: aware(c.ts))


def pre_range(bars, win: dict) -> dict:
    """The pre-NY range from the canonical slots. `complete` is False when
    any slot is missing — then the range is NOT MEASURABLE and no state
    machine may run on it."""
    pre = pre_range_bars(bars, win)
    if not pre:
        return {"rule": RULE, "high": None, "low": None, "bars": 0,
                "expected": PRE_RANGE_BARS, "complete": False,
                "first_ts": None, "last_ts": None,
                "definition": win["pre_range_def"]}
    return {"rule": RULE,
            "high": max(c.high for c in pre), "low": min(c.low for c in pre),
            "bars": len(pre), "expected": PRE_RANGE_BARS,
            "complete": len(pre) >= PRE_RANGE_BARS,
            "first_ts": aware(pre[0].ts), "last_ts": aware(pre[-1].ts),
            "definition": win["pre_range_def"]}


def bars_belong(bars, start: datetime, end: datetime) -> bool:
    """Assertion helper for the invariant checker: every bar's OPEN lies
    inside [start, end)."""
    return all(in_window(c.ts, start, end) for c in bars)
