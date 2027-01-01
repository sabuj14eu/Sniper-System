"""A saved plan against the CLOSED daily bars that came after it. Derived on read; nothing here predicts.

Which bars are evidence about a plan (review of 1 Jan 2027: the first build counted every bar dated after the bar the
plan was SIZED on, so a bar that closed before the plan existed could "prove it wrong"):
- a bar that CLOSED at or before the moment the plan was made says nothing about it and is not read;
- the bar that was still FORMING when the plan was made counts by its CLOSE only: the close came after the plan, the low
  may have come before it;
- every later bar counts in full.
Then:
- step 1 is taken as bought when the plan is made; a later step is reached when a counted daily LOW (or, for the forming
  bar, its close) is at or below its price;
- the plan is PROVEN WRONG at the first counted daily CLOSE below its wrong-below price (a low below it is not enough:
  that is the rule the plan was saved with); steps first touched after that day do not count;
- DUE when the caller's clock has passed the review day; stale bars read NOT KNOWN, never OPEN.
Standard library only.
"""
from __future__ import annotations

from datetime import date, datetime

from investplan.rules import Bar


def judge(steps: list[dict], wrong_below: float, created_at: datetime, created_day: date, review_due: bool, bars: list[Bar], fresh: bool) -> dict:
    """`created_day` is the MARKET's day at `created_at` (UTC day for crypto, New York day for stocks, the broker's day for
    MetaTrader): bars dated after it opened after the plan was made."""
    counted = [b for b in bars if b.closed_at > created_at]
    reached = {1}
    wrong_day = None
    mark = mark_day = None
    for b in counted:
        touched = b.low if b.day > created_day else b.close
        for s in steps:
            if s["n"] > 1 and touched <= s["price"]:
                reached.add(s["n"])
        mark, mark_day = b.close, b.day
        if b.close < wrong_below:
            wrong_day = b.day
            break
    got = [s for s in steps if s["n"] in reached]
    units = sum(s["units"] for s in got)
    paid = sum(s["money"] for s in got)
    known = counted[-1].day if counted else None
    value = units * mark if mark is not None else None
    result = value - paid if value is not None else None
    state = "PROVEN WRONG" if wrong_day else "DUE" if review_due else "OPEN" if fresh else "NOT KNOWN"
    return {"state": state, "steps_reached": len(got), "steps_total": len(steps), "proven_wrong_day": wrong_day, "units": units, "paid": paid,
            "value": value, "result": result, "result_pct": (result / paid * 100) if (result is not None and paid > 0) else None,
            "known_until": known, "marked_at": mark, "marked_day": mark_day, "stale_words": "" if fresh else f"NOT KNOWN SINCE {known or created_day}"}
