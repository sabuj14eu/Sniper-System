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


def build(plan: dict, *, symbol: str, market_words: str, hold_days: int, made: datetime, review_at: datetime, grade: str) -> dict:
    """The card of one plan (the dict `investplan.plan.build` returned, or the same dict read back from a saved row)."""
    t = plan.get("target")
    tp = None
    if t:
        share = t.get("reach_share")
        if t.get("source") == "HISTORY":
            how = f"from this asset's own history: in half of {t.get('n')} independent windows of {hold_days} days the price rose at least this far ({t.get('label')})"
        elif share is None:
            how = "your own target; how often history rose that far is NOT KNOWN"
        else:
            how = f"your own target; the stored history rose that far inside {round(share * 100)} % of {t.get('n')} independent windows of {hold_days} days ({t.get('label')})"
        tp = {"price": t["price"], "pct_above": t["pct_above"], "source": t.get("source"), "how": how, "gain_step1": t["gain_step1"], "gain_all": t["gain_all"],
              "ratio": t.get("ratio")}
    return {"symbol": symbol, "market_words": market_words, "grade": grade, "made": made.strftime("%Y-%m-%d %H:%M UTC"),
            "entry": [{"n": s["n"], "price": s["price"], "money": s["money"], "units": s["units"]} for s in plan["steps"]],
            "sl": {"price": plan["wrong_below"], "loss": plan["loss_at_wrong"], "loss_pct": plan["loss_pct_of_amount"]},
            "tp": tp, "duration": {"days": hold_days, "review_day": review_at.strftime("%Y-%m-%d")},
            "amount": plan["amount"], "used": plan["used"], "foot": FOOT}


def lines(c: dict) -> list[tuple[str, str]]:
    """(label, words) rows in the order they are read. One place for the words: the page and the message print these."""
    out = [("ENTRY", " · ".join(f"step {e['n']} at {_n(e['price'])} ({_n(e['money'], 2)})" for e in c["entry"])
            + f" — {_n(c['used'], 2)} of {_n(c['amount'], 2)} if every step fills; step 1 is at the last close")]
    out.append(("SL", f"{_n(c['sl']['price'])} — the plan is wrong at a daily CLOSE under it; loss there with every step filled about "
                      f"{_n(c['sl']['loss'], 2)} ({_n(c['sl']['loss_pct'], 2)} % of the amount), larger on a gap"))
    if c["tp"]:
        tp = c["tp"]
        ratio = "" if tp["ratio"] is None else f"; gain to loss with every step filled {_n(tp['ratio'], 2)} to 1"
        out.append(("TP", f"{_n(tp['price'])} (+{_n(tp['pct_above'], 1)} %) — {tp['how']}; not a forecast. Gain there with step 1 only "
                          f"{_n(tp['gain_step1'], 2)}, with every step filled {_n(tp['gain_all'], 2)}{ratio}"))
    else:
        out.append(("TP", "NOT KNOWN — fewer than 20 independent windows in the stored history and no target of your own: no number is made up"))
    out.append(("DURATION", f"{c['duration']['days']} days — review on {c['duration']['review_day']}"))
    return out


def text(c: dict) -> str:
    head = f"Investment Plan — {c['symbol']} · {c['market_words']} · data {c['grade']} · made {c['made']}"
    return "\n".join([head] + [f"{k}: {v}" for k, v in lines(c)] + [c["foot"]])


def html(c: dict) -> str:
    """The same card for a Telegram message (HTML parse mode): everything it carries is escaped here."""
    head = f"🧭 <b>Investment Plan — {escape(str(c['symbol']))}</b>\n{escape(str(c['market_words']))} · data {escape(str(c['grade']))} · made {escape(c['made'])}"
    return "\n".join([head] + [f"<b>{k}</b>: {escape(v)}" for k, v in lines(c)] + [f"<i>{escape(c['foot'])}</i>"])
