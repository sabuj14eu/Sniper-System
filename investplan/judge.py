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
- TARGET REACHED (5.322, a plan saved with a target) at the first counted daily HIGH at or above it (for the forming bar:
  its close). The first of the two events in time ends the reading. A day that does both — a high at the target AND a close
  under the wrong-below price — reads PROVEN WRONG: daily bars do not say which came first, and the worse one is taken;
- DUE when the caller's clock has passed the review day; stale bars read NOT KNOWN, never OPEN.

Near a buying step (5.324, his word: the message "should go when price near plan and that time also this plan valid"):
`near` names the steps after the first that the price IS AT in the newest counted bar, and only for a plan that reads
OPEN. REACHED: that bar went to the step. NEAR: its CLOSE is within one ordinary day of the asset above the step
(`day_move`: the median close-to-close change of its newest bars). UNDER: its close is at or under a step that an OLDER
bar had reached. Two things it does not say (review of 5.324): a step that lay within one ordinary day of the plan's own
starting close is not NEAR before it was reached (that message would go "now"); and a touch of an older day is not
news — it is named only beside a newest close that is still near the step or under it. It describes closed bars; the
price at this moment is not read anywhere.
Standard library only.
"""
from __future__ import annotations

from datetime import date, datetime
from statistics import median

from investplan.rules import Bar


def judge(steps: list[dict], wrong_below: float, created_at: datetime, created_day: date, review_due: bool, bars: list[Bar], fresh: bool,
          target: float | None = None) -> dict:
    """`created_day` is the MARKET's day at `created_at` (UTC day for crypto, New York day for stocks, the broker's day for
    MetaTrader): bars dated after it opened after the plan was made."""
    counted = [b for b in bars if b.closed_at > created_at]
    reached = {1}
    first_at: dict[int, tuple[date, float, str]] = {}
    wrong_day = target_day = both_day = None
    mark = mark_day = None
    for b in counted:
        later = b.day > created_day
        touched = b.low if later else b.close
        for s in steps:
            if s["n"] > 1 and touched <= s["price"]:
                reached.add(s["n"])
                first_at.setdefault(s["n"], (b.day, touched, "low" if later else "close"))
        mark, mark_day = b.close, b.day
        hit = target is not None and (b.high if later else b.close) >= target
        if b.close < wrong_below:
            wrong_day = b.day
            both_day = b.day if hit else None
            break
        if hit:
            target_day = b.day
            break
    got = [s for s in steps if s["n"] in reached]
    units = sum(s["units"] for s in got)
    paid = sum(s["money"] for s in got)
    known = counted[-1].day if counted else None
    value = units * mark if mark is not None else None
    result = value - paid if value is not None else None
    state = "PROVEN WRONG" if wrong_day else "TARGET REACHED" if target_day else "DUE" if review_due else "OPEN" if fresh else "NOT KNOWN"
    return {"state": state, "target": target, "target_day": target_day, "both_on_day": both_day, "steps_reached": len(got), "steps_total": len(steps),
            "reached": [{"n": n, "day": first_at[n][0], "at": first_at[n][1], "by": first_at[n][2]} for n in sorted(first_at)], "proven_wrong_day": wrong_day, "units": units, "paid": paid,
            "value": value, "result": result, "result_pct": (result / paid * 100) if (result is not None and paid > 0) else None,
            "known_until": known, "marked_at": mark, "marked_day": mark_day, "stale_words": "" if fresh else f"NOT KNOWN SINCE {known or created_day}"}


def day_move(bars: list[Bar], window: int, least: int) -> float | None:
    """The ORDINARY DAY of an asset: the median of |close / previous close - 1| over its newest `window` closed bars.
    None under `least` changes: no number is made up from a short series."""
    closes = [b.close for b in bars[-(window + 1):]]
    moves = [abs(b / a - 1) for a, b in zip(closes, closes[1:]) if a > 0]
    return median(moves) if len(moves) >= least else None


def near(steps: list[dict], j: dict, move: float | None) -> list[dict]:
    """The steps after the first that the price is at in the NEWEST counted bar, in step order, for a plan that still
    stands. `j` is what `judge` returned: any state but OPEN (NOT KNOWN on old bars, DUE, PROVEN WRONG, TARGET REACHED)
    gives nothing, and so does a plan no bar has counted for yet. `move` is `day_move` of the series; without it NEAR is
    not told.
    - REACHED: the newest counted bar went to the step (`by`: its low, or its close for the bar that was forming).
    - UNDER:   an older bar had reached the step, and the newest close is at or under it.
    - NEAR:    the newest close is within one ordinary day above the step — and the step either was reached on an older
               day (`first_day`), or lay MORE than one ordinary day under the plan's starting close (the price of step 1)."""
    if j.get("state") != "OPEN" or j.get("marked_at") is None:
        return []
    close, day = j["marked_at"], j["marked_day"]
    got = {r["n"]: r for r in j.get("reached") or []}
    start = next((s["price"] for s in steps if s["n"] == 1), None)
    out = []
    for s in sorted(steps, key=lambda x: x["n"]):
        n, price = s["n"], s["price"]
        if n <= 1 or price <= 0:
            continue
        r = got.get(n)
        band = price * (1 + move) if move is not None else None
        if r is not None and r["day"] == day:
            out.append({"n": n, "what": "REACHED", "price": price, "day": day, "at": r["at"], "by": r.get("by", "low")})
        elif r is not None and close <= price:
            out.append({"n": n, "what": "UNDER", "price": price, "day": day, "at": close, "under_pct": (1 - close / price) * 100, "first_day": r["day"]})
        elif band is not None and close <= band and (r is not None or start is None or band < start):
            out.append({"n": n, "what": "NEAR", "price": price, "day": day, "at": close, "above_pct": (close / price - 1) * 100, "move_pct": move * 100,
                        "first_day": r["day"] if r is not None else None})
    return out
