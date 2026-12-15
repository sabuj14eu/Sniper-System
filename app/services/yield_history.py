"""📈 OFFICIAL YIELD HISTORY — the stored daily Treasury yield, one row per observation (5.282, `yield-history-v1`).

WHY THIS EXISTS. The Terminal's v18 reads the ten-year yield from daily bars of `US10Y`; that broker feed was
retired on 27 Aug 2026 and its bars were the T-note's PRICE, not the yield. The platform already stores the
official figure (FRED `DGS10`, pulled by `macro_sources`, percent). `macro-readings-v1` shows the newest value and
the one before it; this gives the daily history, so a reader that needs forty values has them, each with its date.
Shyam, 15 Dec 2026: "APPROVED TO BUILD … Never substitute UST10Y instrument price for the actual Treasury yield."

WHAT IT IS. A read of `macro_observations`, nothing computed:
  rows      one per observation date FRED publishes (oldest first): the date the figure is FOR, the value in
            PERCENT as published, the source, when the platform first stored it and when a fetch last confirmed it
            (the retrieval times), and whether a later fetch revised it.
  weekends  are never expected and never listed. A weekday inside the history with no observation is listed under
            `no_observation_weekdays` (a US market holiday, or a hole in the store: this route cannot tell which)
            and is NEVER filled, carried forward or interpolated. Weekdays after the newest observation are
            `not_published_yet`: FRED posts a day's close on the next business day.
  newest    the last observation with its age and the same freshness words and limit as `macro-readings-v1`.

WHAT IT IS NOT. Not a live quote. Not the note's price: `UST10Y` (the broker contract, about 100-120) lives in the
candle table under its own name and is never read here; a stored value at or above `series_identity.YIELD_MAX`
is refused and counted, never served as a yield. No trend, direction or signal is derived. No engine, lane, desk,
gate, grade or sender reads this module.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

RULE = "yield-history-v1"
AUTHORITY = ("display only — the official daily observations as stored; never a gate, a grade, a vote or a signal, "
             "and no trend is derived from them")
SERIES = {"US10Y": {"series": "DGS10", "unit": "percent",
                    "name": "10-year Treasury yield, constant maturity, daily (FRED DGS10)"}}
DEFAULT_DAYS, MAX_DAYS = 90, 400
MEASURED, NO_DATA, STALE = "MEASURED", "NO_DATA", "STALE"
NOT_THIS = ("this is the YIELD in percent. The 10-year NOTE's PRICE is another instrument (broker contract, candle "
            "symbol UST10Y): it moves opposite to the yield and is never served by this route")


def _iso(dt) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def yield_history(db: Session, symbol: str = "US10Y", days: int = DEFAULT_DAYS, now: datetime | None = None) -> dict:
    from app.models.trading import MacroObservation as O
    from app.services.macro_readings import FRESH, FRESH_AGE_DAYS, AGING, limit_days
    from app.services.series_identity import YIELD_MAX

    spec = SERIES[symbol]
    now = now or datetime.now(timezone.utc)
    today = now.date()
    days = max(1, min(int(days), MAX_DAYS))
    start = today - timedelta(days=days)
    stored = (db.query(O).filter(O.series == spec["series"], O.period >= start, O.period <= today)
              .order_by(O.period.asc(), O.first_seen_at.asc(), O.id.asc()).all())
    by_day: dict[date, list] = {}
    for o in stored:
        by_day.setdefault(o.period, []).append(o)
    rows, refused = [], 0
    for day in sorted(by_day):
        seen = by_day[day]
        o = seen[-1]                                   # the value seen last for that date; earlier ones were revised
        value = float(o.value)
        if not 0 <= value < YIELD_MAX:                 # not a yield by its level: refused, never served as one
            refused += 1
            continue
        rows.append({"date": day.isoformat(), "value": value, "unit": spec["unit"], "source": o.source or "UNKNOWN",
                     "first_seen_at": _iso(o.first_seen_at), "last_seen_at": _iso(o.last_seen_at),
                     "revised": len(seen) > 1})
    limit = limit_days(spec["series"])
    out = {"rule": RULE, "as_of": _iso(now), "authority": AUTHORITY, "symbol": symbol, "series": spec["series"],
           "name": spec["name"], "unit": spec["unit"], "not_this": NOT_THIS,
           "window": {"from": start.isoformat(), "to": today.isoformat(), "days": days},
           "count": len(rows), "rows": rows, "refused_not_a_yield": refused,
           "no_observation_weekdays": [], "not_published_yet": [],
           "gaps_meaning": ("a weekday without an observation is a US market holiday or a hole in the store; it is "
                            "listed, never filled; weekends are never expected"),
           "newest": None, "state": NO_DATA, "limit_days": limit,
           "why": f"no observation of {spec['series']} is stored inside the window"}
    if not rows:
        return out
    have = {r["date"] for r in rows}
    first, last = date.fromisoformat(rows[0]["date"]), date.fromisoformat(rows[-1]["date"])
    d = first
    while d <= today:
        if d.weekday() < 5 and d.isoformat() not in have:
            (out["no_observation_weekdays"] if d < last else out["not_published_yet"]).append(d.isoformat())
        d += timedelta(days=1)
    age = (today - last).days
    stale = limit is None or age > limit
    out["newest"] = {"date": rows[-1]["date"], "value": rows[-1]["value"], "age_days": age,
                     "freshness": STALE if stale else (FRESH if age <= FRESH_AGE_DAYS else AGING)}
    out["state"] = STALE if stale else MEASURED
    out["why"] = (f"the newest observation is {age} days old" + (f" (limit {limit})" if limit is not None else "")
                  + ": shown with its date, not as a current level") if stale else ""
    return out
