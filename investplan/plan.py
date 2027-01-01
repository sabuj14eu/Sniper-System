"""The buying plan: ARITHMETIC ONLY, on the user's own numbers. Nothing here forecasts anything.

He gives the amount, the loss he accepts, the number of buying steps and the price below which the plan is
wrong. The plan sizes the steps so that, if every step fills and price then reaches that price, the loss is
the loss he accepted — and it never uses more than the amount. Standard library only.
"""
from __future__ import annotations

import math
from datetime import timedelta

from investplan.rules import RULES, Bar

FORMULA = ("step 1 at the last close, the others evenly spaced down to 10 % of the way above the wrong-below price; equal money per step; "
           "the money is scaled so that Σ units × (step price − wrong-below price) = amount × accepted loss, and never above the amount")
GAP_WORDS = ("the loss above is at exactly the wrong-below price; the plan counts as wrong only at a daily CLOSE below it, so with every step "
             "filled the loss at that close is larger than the figure above, and a gap makes it larger still")


TARGET_MAX_TIMES = 1000.0
TARGET_WORDS = ("a target is a price, not a forecast: the count beside it says in how many windows of the stored history the price rose that far inside the "
                "holding time. How often the price first closed under the wrong-below price is not counted here. If the price rises without falling "
                "first, only step 1 is bought, so the gain at the target is the smaller figure")


class PlanError(ValueError):
    """The numbers cannot make a plan. The message is the sentence shown to the user."""


def _num(v, name: str) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        raise PlanError(f"{name} is not a number") from None
    if not math.isfinite(f):
        raise PlanError(f"{name} is not a number")
    return f


def wrong_below_choices(bars: list[Bar], hold_days: int) -> list[dict]:
    """ESTIMATES the user may pick the wrong-below price from — none is preselected. Highest first."""
    if not bars:
        return []
    last = bars[-1]
    found: list[tuple[float, str]] = []
    for mult in (1, 2, 4):
        span = hold_days * mult
        lows = [b.low for b in bars if b.day > last.day - timedelta(days=span)]
        if lows:
            found.append((min(lows), f"lowest stored low of the last {span} days"))
    n_sma = RULES["sma_days"]
    if len(bars) >= n_sma:
        found.append((sum(b.close for b in bars[-n_sma:]) / n_sma, f"{n_sma}-day average"))
    off = len(bars) % 7                                   # blocks of 7 bars counted back from the NEWEST bar: older history added later moves none
    blocks = [bars[i:i + 7] for i in range(off, len(bars), 7)]
    bl = [min(b.low for b in w) for w in blocks]
    pivots = [(bl[i], blocks[i][0].day) for i in range(2, len(bl) - 2) if bl[i] < min(bl[i - 2], bl[i - 1]) and bl[i] < min(bl[i + 1], bl[i + 2])]
    found += [(lv, f"lowest low of a 7-bar block that is lower than the two blocks before it and the two after it (block from {d})")
              for lv, d in [x for x in pivots if x[0] < last.close][-4:]]                   # the newest four UNDER the price
    out, seen = [], set()
    for price, method in sorted(found, key=lambda x: -x[0]):
        key = float(f"{price:.8g}")
        if 0 < price < last.close and key not in seen:
            seen.add(key)
            out.append({"price": key, "method": method, "pct_below": round((price / last.close - 1) * 100, 1), "status": "ESTIMATE"})
    return out


def build(last_close, amount, loss_pct, steps, wrong_below, cost_pct, worst_fall=None, target: dict | None = None) -> dict:
    """Size a buying plan. Raises PlanError with a plain sentence when the numbers cannot make one."""
    last = _num(last_close, "The last close")
    a = _num(amount, "The amount")
    lp = _num(loss_pct, "The loss you accept")
    k_f = _num(steps, "The number of steps")
    w = _num(wrong_below, "The wrong-below price")
    lo_l, hi_l = RULES["loss_pct_range"]
    lo_s, hi_s = RULES["steps_range"]
    if last <= 0:
        raise PlanError("The last close is not above 0: no plan can be sized on it")
    if a <= 0:
        raise PlanError("The amount must be above 0")
    if not lo_l <= lp <= hi_l:
        raise PlanError(f"The loss you accept must be between {lo_l} % and {hi_l} % of the amount")
    if k_f != int(k_f) or not lo_s <= int(k_f) <= hi_s:
        raise PlanError(f"The number of steps must be a whole number from {lo_s} to {hi_s}")
    if w <= 0:
        raise PlanError("The wrong-below price must be above 0")
    if w >= last:
        raise PlanError(f"The wrong-below price must be below the last close ({last:g}); this page makes buying plans only")
    tp, tgt = None, target                       # `target` is reused below for the loss the user accepts
    if tgt is not None:
        tp = _num(tgt.get("price"), "The target price")
        if tp <= last:
            raise PlanError(f"The target price must be above the last close ({last:g}); this page makes buying plans only")
        if tp > last * TARGET_MAX_TIMES:
            raise PlanError(f"The target price is more than {TARGET_MAX_TIMES:g} times the last close ({last:g}): not a target this page can count")
    k = int(k_f)
    floor = w + RULES["last_step_above_wrong"] * (last - w)
    prices = [last] if k == 1 else [last - (last - floor) * i / (k - 1) for i in range(k)]
    per = a / k
    full_loss = sum(per / p * (p - w) for p in prices)
    target = a * lp / 100.0
    scale = min(1.0, target / full_loss)
    rows = [{"n": i + 1, "price": p, "money": per * scale, "units": per * scale / p, "share_pct": 100.0 * per * scale / a} for i, p in enumerate(prices)]
    used = sum(r["money"] for r in rows)
    loss = sum(r["units"] * (r["price"] - w) for r in rows)
    out = {"steps": rows, "used": used, "kept": a - used, "loss_target": target, "loss_at_wrong": loss, "loss_pct_of_amount": 100.0 * loss / a,
           "capped": scale >= 1.0 and loss < target - 1e-9, "cost": None if cost_pct is None else used * float(cost_pct) / 100.0, "cost_pct": cost_pct,
           "wrong_below": w, "last_close": last, "amount": a, "loss_pct": lp, "worst_fall": worst_fall, "worst_fall_loss": None, "worst_fall_times": None,
           "worst_fall_price": None, "formula": FORMULA, "gap_words": GAP_WORDS, "target": None}
    if tp is not None:
        gain_all = sum(r["units"] * (tp - r["price"]) for r in rows)
        out["target"] = {"price": tp, "pct_above": (tp / last - 1) * 100, "source": tgt.get("source"), "reach_share": tgt.get("reach_share"),
                         "n": tgt.get("n"), "label": tgt.get("label"), "gain_step1": rows[0]["units"] * (tp - rows[0]["price"]), "gain_all": gain_all,
                         "ratio": gain_all / loss if loss > 0 else None, "words": TARGET_WORDS}
    if worst_fall is not None and math.isfinite(worst_fall) and worst_fall < 0:
        px = last * (1 + worst_fall)
        wf = sum(r["units"] * (r["price"] - px) for r in rows if r["price"] >= px)
        out.update({"worst_fall_price": px, "worst_fall_loss": wf, "worst_fall_times": wf / target if target > 0 else None})
    return out
