"""The CARD of a plan: entry, SL, TP, duration — the plan's own numbers laid out to be read at a glance and to be sent
to the user's own Telegram (5.322; Shyam's word of 1 Jan 2027: "make card entry, sl, tp duration time maybe").

Nothing here decides anything and nothing here forecasts. ENTRY is the buying steps, SL is the price below which the user
said the plan is wrong (a daily CLOSE under it, not a resting stop), TP is either a price of the asset's own stored history
or the user's own, DURATION is the holding time he chose. Standard library only; the sending is not here.
"""
from __future__ import annotations

from datetime import datetime
from html import escape

FOOT = "research support only, not advice: this page sends no order; you place every order yourself"


def _n(v, d: int | None = None) -> str:
    if v is None:
        return "—"
    f = float(v)
    return f"{f:,.{d}f}" if d is not None else f"{f:,.8g}"


def build(plan: dict, *, symbol: str, market_words: str, hold_days: int, made: datetime, review_at: datetime, grade: str, state_line: str = "") -> dict:
    """The card of one plan (the dict `investplan.plan.build` returned, or the same dict read back from a saved row).
    `state_line` is for a card sent again later: when, and what the plan reads that day."""
    t = plan.get("target")
    tp, tp_none = None, ""
    if t:
        share, n, lab = t.get("reach_share"), t.get("n"), t.get("label")
        k = None if share is None or not n else round(share * n)
        if t.get("source") == "HISTORY":
            how = f"from this asset's own history: in {k} of {n} independent windows of {hold_days} days the price rose at least this far ({lab})"
        elif k is None:
            how = "your own target; how often history rose that far is NOT KNOWN"
        elif lab == "LUCK":
            how = f"your own target; only {n} independent windows of {hold_days} days are stored: too few to say how often history rose that far"
        else:
            how = f"your own target; the stored history rose that far inside {k} of {n} independent windows of {hold_days} days ({round(share * 100)} %, {lab})"
        tp = {"price": t["price"], "pct_above": t["pct_above"], "source": t.get("source"), "how": how, "gain_step1": t["gain_step1"], "gain_all": t["gain_all"],
              "ratio": t.get("ratio")}
    elif "target" not in plan:
        tp_none = "none — this plan was saved before targets existed (5.321)"
    else:
        tp_none = f"NOT KNOWN — {plan.get('target_why') or 'the stored history gives no target'}, and no target of your own: no number is made up"
    return {"symbol": symbol, "market_words": market_words, "grade": grade, "made": made.strftime("%Y-%m-%d %H:%M UTC"),
            "entry": [{"n": s["n"], "price": s["price"], "money": s["money"], "units": s["units"]} for s in plan["steps"]],
            "sl": {"price": plan["wrong_below"], "loss": plan["loss_at_wrong"], "loss_pct": plan["loss_pct_of_amount"], "how": plan.get("wrong_how") or ""},
            "tp": tp, "tp_none": tp_none, "duration": {"days": hold_days, "review_day": review_at.strftime("%Y-%m-%d")},
            "amount": plan["amount"], "used": plan["used"], "state_line": state_line, "foot": FOOT}


def lines(c: dict) -> list[tuple[str, str]]:
    """(label, words) rows in the order they are read. One place for the words: the page and the message print these."""
    out = [("ENTRY", " · ".join(f"step {e['n']} at {_n(e['price'])} ({_n(e['money'], 2)})" for e in c["entry"])
            + f" — {_n(c['used'], 2)} of {_n(c['amount'], 2)} if every step fills; step 1 is at the close the plan was sized on")]
    out.append(("SL", f"{_n(c['sl']['price'])} — the plan is wrong at a daily CLOSE under it; loss there with every step filled about "
                      f"{_n(c['sl']['loss'], 2)} ({_n(c['sl']['loss_pct'], 2)} % of the amount), larger on a gap"
                      + (f". This price is a DEFAULT from history: {c['sl']['how']}" if c["sl"].get("how") else "")))
    if c["tp"]:
        tp = c["tp"]
        ratio = "" if tp["ratio"] is None else f"; gain to loss with every step filled {_n(tp['ratio'], 2)} to 1"
        out.append(("TP", f"{_n(tp['price'])} (+{_n(tp['pct_above'], 1)} %) — {tp['how']}; not a forecast. Gain there with step 1 only "
                          f"{_n(tp['gain_step1'], 2)}, with every step filled {_n(tp['gain_all'], 2)}{ratio}"))
    else:
        out.append(("TP", c["tp_none"]))
    out.append(("DURATION", f"{c['duration']['days']} days — review on {c['duration']['review_day']}"))
    return out


def state_words(j: dict, *, wrong_below, review_day: str) -> str:
    """The first line of the message a saved plan gets when it turns (5.323): what happened, on which day, and what the
    steps reached were worth there. Empty for a state nobody is told about. `j` is what `investplan.judge.judge` returned."""
    state = j.get("state")
    got = f"steps reached {j.get('steps_reached')} of {j.get('steps_total')}"
    if j.get("result") is not None:
        got += f"; marked at the close of {j.get('marked_day')}: result {_n(j['result'], 2)}" + (f" ({float(j['result_pct']):+.1f} %)" if j.get("result_pct") is not None else "")
    if state == "PROVEN WRONG":
        both = " On that day the price also touched the target; a daily bar does not say which came first, so the worse reading is taken." if j.get("both_on_day") else ""
        return f"PROVEN WRONG on {j.get('proven_wrong_day')}: a daily close under {_n(wrong_below)}, the plan's wrong-below price. {got}.{both} Nothing was sold for you."
    if state == "TARGET REACHED":
        return f"TARGET REACHED on {j.get('target_day')}: a daily high at or above the target {_n(j.get('target'))}. {got}. Whether you sold there is yours to know; nothing was sent anywhere."
    if state == "DUE":
        stale = f" The newest stored bar is too old to say where the plan stands today ({j['stale_words']})." if j.get("stale_words") else ""
        return f"DUE: the review day {review_day} has passed. {got}.{stale} Open the page, look at the plan again and record your review."
    return ""


NEAR_TITLES = {"REACHED": "STEP {} REACHED", "NEAR": "NEAR STEP {}", "UNDER": "UNDER STEP {}"}


def near_title(events: list[dict]) -> str:
    return " · ".join(NEAR_TITLES[e["what"]].format(e["n"]) for e in events)


def near_words(events: list[dict], *, wrong_below, target, review_day: str, window: int) -> str:
    """The first line of the message a saved plan gets when the price comes to a buying step after the first (5.324).
    `events` is what `investplan.judge.near` returned, so the plan reads OPEN: the line says why it still stands, what was
    read, and that the price at this moment is not known here."""
    if not events:
        return ""
    parts = []
    for e in events:
        n, price = e["n"], _n(e["price"])
        first = f" The step was first reached on {e['first_day']}." if e.get("first_day") else ""
        if e["what"] == "REACHED" and e.get("by") == "close":
            parts.append(f"STEP {n} REACHED on {e['day']}: the daily close, {_n(e['at'])}, was at or under step {n} at {price} (the plan was made while that bar was "
                         "forming, so only its close counts).")
        elif e["what"] == "REACHED":
            parts.append(f"STEP {n} REACHED on {e['day']}: the daily low, {_n(e['at'])}, was at or under step {n} at {price}.")
        elif e["what"] == "UNDER":
            parts.append(f"UNDER STEP {n}: the daily close of {e['day']}, {_n(e['at'])}, is {float(e['under_pct']):.1f} % under step {n} at {price}.{first}")
        else:
            parts.append(f"NEAR STEP {n}: the daily close of {e['day']}, {_n(e['at'])}, is {float(e['above_pct']):.1f} % above step {n} at {price} — within one ordinary day "
                         f"of this asset ({float(e['move_pct']):.1f} %, the median daily change of its newest closed bars, {window} at most).{first}")
    tp = f", the target {_n(target)} is not reached" if target is not None else ""
    return (" ".join(parts) + f" The plan still stands: no daily close under {_n(wrong_below)}{tp}, the review day {review_day} has not passed. "
            "Read from CLOSED daily bars only: the price at this moment is NOT KNOWN here. Nothing was bought for you; whether you buy is yours to decide.")


def _tail(c: dict) -> list[str]:
    return ([c["state_line"]] if c.get("state_line") else []) + [c["foot"]]


def text(c: dict) -> str:
    head = f"Investment Plan — {c['symbol']} · {c['market_words']} · data {c['grade']} · made {c['made']}"
    return "\n".join([head] + ([c["lead"]] if c.get("lead") else []) + [f"{k}: {v}" for k, v in lines(c)] + _tail(c))


def html(c: dict) -> str:
    """The same card for a Telegram message (HTML parse mode): everything it carries is escaped here (&, < and >; a quote
    needs no entity in a message's text)."""
    e = lambda v: escape(str(v), quote=False)  # noqa: E731
    head = f"🧭 <b>Investment Plan — {e(c['symbol'])}</b>\n{e(c['market_words'])} · data {e(c['grade'])} · made {e(c['made'])}"
    return "\n".join([head] + ([f"<b>{e(c['lead'])}</b>"] if c.get("lead") else []) + [f"<b>{k}</b>: {e(v)}" for k, v in lines(c)] + [f"<i>{e(v)}</i>" for v in _tail(c)])
