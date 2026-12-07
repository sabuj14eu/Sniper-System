"""The exchange clock — DST-correct in America/New_York, holiday-aware by
built-in NYSE rules, and NEVER the only witness.

A CLOCK NEEDS TWO WITNESSES (CLAUDE.md). Here the first witness is this
calendar; the second is the provider's market-status endpoint. The two
must agree before a cycle may alert; a disagreement (an unscheduled
halt, an early close the rules missed, a calendar a year out of date)
is UNKNOWN and recorded, never resolved by trusting one side.

The rules are reviewed yearly (calendar-v1, holidays through the
standard NYSE list). A rule here is INTENT; what the exchange actually
did on a given day is the provider's word.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
CALENDAR_RULE = "calendar-v1"

CLOSED, PRE_MARKET, REGULAR, AFTER_MARKET, UNKNOWN = "CLOSED", "PRE_MARKET", "REGULAR", "AFTER_MARKET", "UNKNOWN"
SLOT_MIN = 5
RTH_OPEN = (9, 30)
RTH_CLOSE = (16, 0)
EARLY_CLOSE = (13, 0)
PRE_OPEN = (4, 0)
AFTER_CLOSE = (20, 0)
SLOTS_FULL = 78     # 09:30-16:00 in 5-minute slots
SLOTS_EARLY = 42    # 09:30-13:00


def _easter(year: int) -> date:
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = (h + l - 7 * m + 114) % 31 + 1
    return date(year, month, day)


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    d = date(year, month, 1)
    d += timedelta(days=(weekday - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


def _last_weekday(year: int, month: int, weekday: int) -> date:
    d = date(year + (month == 12), (month % 12) + 1, 1) - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - weekday) % 7)


def _observed(d: date, new_year: bool = False) -> date | None:
    if d.weekday() == 5:
        # Saturday: observed Friday — except New Year's, which NYSE does not move back.
        return None if new_year else d - timedelta(days=1)
    if d.weekday() == 6:
        return d + timedelta(days=1)
    return d


# One-off full-day closures, by exchange notice, that no yearly rule produces. A day the provider has no bar for
# across the whole market is a closure, not 1,639 data holes (5.261: 2025-01-09 read as a hole in every symbol
# listed before it, and the R2 universe would have dropped ~20 sessions after it). Add a date only on the
# exchange's own notice, with its reason.
SPECIAL_CLOSURES: dict[date, str] = {
    date(2025, 1, 9): "National Day of Mourning, President Jimmy Carter (NYSE + Nasdaq closed)",
}


def nyse_holidays(year: int) -> set[date]:
    days = {
        _observed(date(year, 1, 1), new_year=True),
        _nth_weekday(year, 1, 0, 3),           # MLK
        _nth_weekday(year, 2, 0, 3),           # Presidents
        _easter(year) - timedelta(days=2),     # Good Friday
        _last_weekday(year, 5, 0),             # Memorial
        _observed(date(year, 6, 19)) if year >= 2022 else None,   # Juneteenth: first NYSE holiday in 2022 (open 2021-06-18)
        _observed(date(year, 7, 4)),           # Independence
        _nth_weekday(year, 9, 0, 1),           # Labor
        _nth_weekday(year, 11, 3, 4),          # Thanksgiving
        _observed(date(year, 12, 25)),         # Christmas
    }
    days |= {d for d in SPECIAL_CLOSURES if d.year == year}
    return {d for d in days if d is not None}


def is_early_close(d: date) -> bool:
    if d == _nth_weekday(d.year, 11, 3, 4) + timedelta(days=1):
        return True
    if d.month == 12 and d.day == 24 and d.weekday() < 5 and d not in nyse_holidays(d.year):
        return True
    if d.month == 7 and d.day == 3 and d.weekday() < 5 and d not in nyse_holidays(d.year):
        return True
    return False


def is_trading_day(d: date) -> bool:
    return d.weekday() < 5 and d not in nyse_holidays(d.year)


def previous_trading_day(d: date, n: int = 1) -> date:
    while n > 0:
        d -= timedelta(days=1)
        if is_trading_day(d):
            n -= 1
    return d


def trading_days_back(d: date, n: int) -> list[date]:
    """The n trading days strictly before d, oldest first."""
    out: list[date] = []
    cur = d
    while len(out) < n:
        cur = previous_trading_day(cur)
        out.append(cur)
    return list(reversed(out))


def aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def to_et(dt: datetime) -> datetime:
    return aware(dt).astimezone(ET)


def session_bounds(d: date) -> tuple[datetime, datetime]:
    """Regular session (open, close) of trading day d, UTC."""
    o = datetime(d.year, d.month, d.day, *RTH_OPEN, tzinfo=ET)
    c_h, c_m = EARLY_CLOSE if is_early_close(d) else RTH_CLOSE
    c = datetime(d.year, d.month, d.day, c_h, c_m, tzinfo=ET)
    return o.astimezone(timezone.utc), c.astimezone(timezone.utc)


def slots_of(d: date) -> int:
    return SLOTS_EARLY if is_early_close(d) else SLOTS_FULL


@dataclass(frozen=True)
class CalendarState:
    state: str              # CLOSED | PRE_MARKET | REGULAR | AFTER_MARKET
    session_date: date      # the trading day this instant belongs to (last one, when closed)
    local: datetime
    reason: str = ""
    early_close: bool = False

    def as_dict(self) -> dict:
        return {"rule": CALENDAR_RULE, "state": self.state, "session_date": self.session_date.isoformat(),
                "local": self.local.isoformat(), "reason": self.reason, "early_close": self.early_close}


def calendar_state(now: datetime) -> CalendarState:
    local = to_et(now)
    d = local.date()
    if not is_trading_day(d):
        why = "weekend" if d.weekday() >= 5 else "NYSE holiday"
        return CalendarState(CLOSED, previous_trading_day(d), local, why)
    mins = local.hour * 60 + local.minute
    open_m = RTH_OPEN[0] * 60 + RTH_OPEN[1]
    early = is_early_close(d)
    close_m = (EARLY_CLOSE if early else RTH_CLOSE)[0] * 60 + (EARLY_CLOSE if early else RTH_CLOSE)[1]
    pre_m = PRE_OPEN[0] * 60
    after_m = AFTER_CLOSE[0] * 60
    if mins < pre_m:
        return CalendarState(CLOSED, previous_trading_day(d), local, "before pre-market", early)
    if mins < open_m:
        return CalendarState(PRE_MARKET, d, local, "04:00-09:30 New York", early)
    if mins < close_m:
        return CalendarState(REGULAR, d, local, "09:30-13:00 New York (early close)" if early else "09:30-16:00 New York", early)
    if mins < after_m:
        return CalendarState(AFTER_MARKET, d, local, "after the close, until 20:00 New York", early)
    return CalendarState(CLOSED, d, local, "after 20:00 New York", early)


def slot_of(ts: datetime, d: date | None = None) -> int | None:
    """5-minute slot index of a bar START inside the regular session, else None."""
    local = to_et(ts)
    d = d or local.date()
    o, c = session_bounds(d)
    t = aware(ts)
    if t < o or t >= c:
        return None
    return int((t - o).total_seconds() // (SLOT_MIN * 60))


def bar_end(ts: datetime, tf: str) -> datetime:
    t = aware(ts)
    if tf == "5m":
        return t + timedelta(minutes=5)
    if tf == "1h":
        return t + timedelta(hours=1)
    if tf == "1d":
        d = to_et(t).date()
        return session_bounds(d)[1]
    raise ValueError(tf)


def is_closed(ts: datetime, tf: str, now: datetime) -> bool:
    return bar_end(ts, tf) <= aware(now)


# ── two witnesses ────────────────────────────────────────────────────────

PROVIDER_MAP = {"open": REGULAR, "closed": CLOSED, "extended-hours": "EXTENDED",
                # a clock that knows only open/closed (Alpaca): it confirms "not
                # regular" and lets the calendar name CLOSED / PRE / AFTER
                "closed-or-extended": "NOT_REGULAR"}


def two_witnesses(cal: CalendarState, provider_market: str | None, provider_early: bool | None = None,
                  provider_after: bool | None = None) -> dict:
    """Agree, or UNKNOWN. The provider says open / closed / extended-hours;
    the calendar says which extended tier it is."""
    if provider_market is None:
        return {"state": UNKNOWN, "agree": False, "calendar": cal.state, "provider": None,
                "reason": "provider market status unavailable — one witness is not a clock"}
    p = PROVIDER_MAP.get(provider_market, UNKNOWN)
    if p == "EXTENDED":
        if provider_early is True:
            p = PRE_MARKET
        elif provider_after is True:
            p = AFTER_MARKET
        else:
            p = PRE_MARKET if cal.state == PRE_MARKET else AFTER_MARKET if cal.state == AFTER_MARKET else "EXTENDED"
    agree = (p == cal.state) or (p == "EXTENDED" and cal.state in (PRE_MARKET, AFTER_MARKET)) \
        or (p == "NOT_REGULAR" and cal.state in (CLOSED, PRE_MARKET, AFTER_MARKET))
    if not agree:
        return {"state": UNKNOWN, "agree": False, "calendar": cal.state, "provider": p,
                "reason": f"witnesses disagree: calendar says {cal.state}, provider says {p}"}
    return {"state": cal.state, "agree": True, "calendar": cal.state, "provider": p, "reason": ""}
