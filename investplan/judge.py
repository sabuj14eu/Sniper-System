"""A saved plan against the CLOSED daily bars that came after it. Derived on read; nothing here predicts.

- step 1 is reached when the plan is made; a later step when a daily LOW is at or below its price;
- the plan is PROVEN WRONG at the first daily CLOSE below its wrong-below price (a low below it is not
  enough: that is the rule the plan was saved with); steps first touched after that day do not count;
- DUE when the bars have passed the review day; stale bars say NOT KNOWN SINCE, never "fine".
Standard library only.
"""
from __future__ import annotations

from datetime import date

from investplan.rules import Bar


def judge(steps: list[dict], wrong_below: float, created_day: date, review_day: date, bars_since: list[Bar], fresh: bool) -> dict:
    bars = [b for b in bars_since if b.day > created_day]
    reached = {1}
    wrong_day = None
    mark = None
    for b in bars:
        for s in steps:
            if s["n"] > 1 and b.low <= s["price"]:
                reached.add(s["n"])
        mark = b.close
        if b.close < wrong_below:
            wrong_day = b.day
            break
    got = [s for s in steps if s["n"] in reached]
    units = sum(s["units"] for s in got)
    paid = sum(s["money"] for s in got)
    known = bars[-1].day if bars else None
    value = units * mark if mark is not None else None
    result = value - paid if value is not None else None
    state = "PROVEN WRONG" if wrong_day else "DUE" if (known and known >= review_day) else "OPEN"
    return {"state": state, "steps_reached": len(got), "steps_total": len(steps), "proven_wrong_day": wrong_day, "units": units, "paid": paid,
            "value": value, "result": result, "result_pct": (result / paid * 100) if (result is not None and paid > 0) else None,
            "known_until": known, "marked_at": mark, "stale_words": "" if fresh else f"NOT KNOWN SINCE {known or created_day}"}
