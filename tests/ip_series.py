"""Hand-made daily series for the Investment Plan tests (5.321). Test helper only."""
from datetime import date, datetime, time, timedelta, timezone

from investplan.rules import Bar

D0 = date(2020, 1, 1)


def bar(day: date, close: float, *, low: float | None = None, high: float | None = None, money: float | None = 1e9) -> Bar:
    lo = close * 0.99 if low is None else low
    hi = close * 1.01 if high is None else high
    return Bar(day, datetime.combine(day + timedelta(days=1), time(0), tzinfo=timezone.utc), close, hi, lo, close, money)


def series(closes: list[float], start: date = D0, money: float | None = 1e9, skip: set[int] | None = None) -> list[Bar]:
    """One bar per calendar day from `start`; indexes in `skip` are left out (a gap)."""
    return [bar(start + timedelta(days=i), c, money=money) for i, c in enumerate(closes) if not (skip and i in skip)]


def now_after(bars: list[Bar], hours: float = 1.0) -> datetime:
    return bars[-1].closed_at + timedelta(hours=hours)


def calendar(bars: list[Bar]) -> list[date]:
    d, out = bars[0].day, []
    while d <= bars[-1].day:
        out.append(d)
        d += timedelta(days=1)
    return out
