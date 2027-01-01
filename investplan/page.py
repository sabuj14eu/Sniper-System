"""What the page prints, assembled from the pure functions. The gate decides first: when the data grade is
NOT USABLE nothing below it is computed, and no plan can be saved on it.

Reads through `investplan.adapters` only. Writes nothing (the router writes the user's own plan rows).
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy.orm import Session

from investplan import adapters, history, judge as judge_mod, plan as plan_mod, quality
from investplan.models import IpPlan, IpPlanRevision
from investplan.rules import HOLD_PRESETS, HOLD_WORDS, LABEL_WORDS, MARKET_WORDS, MARKETS, RULES, RULES_HASH, RULES_VERSION

DISCLAIMER = ("research support only — not advice, not a recommendation; a description of stored past prices and the arithmetic of your own numbers; "
              "this page sends no order: you place every order yourself")


def jsonable(v):
    """Dates and datetimes as ISO text, so a research snapshot can be stored as JSON."""
    if isinstance(v, dict):
        return {str(k): jsonable(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [jsonable(x) for x in v]
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    return v


def research(db: Session, market: str, symbol: str, hold_days: int, now: datetime) -> dict:
    """Everything sections 1 to 3 of the page print for one asset and one holding time."""
    s = adapters.load(db, market, symbol, now)
    q = quality.grade(s.bars, market, now, expected_days=s.expected_days, sessions_behind=s.sessions_behind, not_witnessed=s.not_witnessed)
    out = {"market": market, "market_words": MARKET_WORDS.get(market, market), "symbol": symbol, "hold_days": hold_days, "source": s.source or "—",
           "as_of": now, "quality": q, "notes": s.notes, "rules_hash": RULES_HASH, "rules_version": RULES_VERSION, "position": None, "table": None,
           "choices": [], "cost_pct": RULES["cost_pct"].get(market), "label_words": LABEL_WORDS}
    if q["stop"]:
        return out
    today = history.states(s.bars)[-1]
    out["position"] = history.position(s.bars, s.periods_per_year)
    out["table"] = history.table(s.hist_bars, hold_days, today_state=today)
    out["table"]["state_words"] = history.state_words(today)
    out["choices"] = plan_mod.wrong_below_choices(s.bars, hold_days)
    return out


def preview(res: dict, amount, loss_pct, steps, wrong_below) -> tuple[dict | None, str | None]:
    """The plan for the user's numbers on this research, or the sentence that says why there is none."""
    if res["quality"]["stop"] or not res.get("position"):
        return None, "NOT USABLE data — no plan is built on it"
    worst = (res["table"]["all"] or {}).get("worst_fall") if res.get("table") else None
    try:
        return plan_mod.build(res["position"]["last_close"], amount, loss_pct, steps, wrong_below, res["cost_pct"], worst_fall=worst), None
    except plan_mod.PlanError as exc:
        return None, str(exc)


def saved_plans(db: Session, user_id: int, now: datetime, limit: int = 50) -> list[dict]:
    """The user's own plans, newest first, each judged against the closed daily bars stored since it was made."""
    out = []
    plans = db.query(IpPlan).filter(IpPlan.user_id == user_id).order_by(IpPlan.created_at.desc()).limit(limit).all()
    for p in plans:
        revs = db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == p.id).order_by(IpPlanRevision.seq).all()
        first = revs[0] if revs else None
        row = {"id": p.id, "market": p.market, "market_words": MARKET_WORDS.get(p.market, p.market), "symbol": p.symbol, "hold_days": p.hold_days,
               "created_at": p.created_at, "review_at": p.review_at, "state": p.state, "revisions": revs, "first": first, "judgement": None}
        if first and first.steps.get("steps"):
            row["judgement"] = judge_plan(db, p, first, now)
        out.append(row)
    return out


def judge_plan(db: Session, p: IpPlan, first: IpPlanRevision, now: datetime) -> dict:
    s = adapters.load(db, p.market, p.symbol, now)
    q = quality.grade(s.bars, p.market, now, expected_days=s.expected_days, sessions_behind=s.sessions_behind, not_witnessed=s.not_witnessed)
    fresh = next((c["grade"] for c in q["checks"] if c["key"] == "last_bar"), "NOT USABLE") != "NOT USABLE"
    made = date.fromisoformat(first.research["position"]["last_day"])          # the day of the close the plan was sized on
    return judge_mod.judge(first.steps["steps"], first.steps["wrong_below"], made, p.review_at.date(), s.bars, fresh)


def page_context(db: Session, user_id: int, market: str, symbol: str, hold: str, days: str, now: datetime) -> dict:
    from investplan.rules import hold_days as _hold_days

    market = market if market in MARKETS else "CRYPTO"
    hd = _hold_days(hold or "1m", days)
    lo, hi = RULES["hold_range"]
    ctx = {"market": market, "symbol": symbol, "hold": hold or "1m", "days": days, "hold_days": hd, "markets": [(m, MARKET_WORDS[m]) for m in MARKETS],
           "holds": [(k, HOLD_WORDS[k]) for k in HOLD_PRESETS], "asset_choices": adapters.choices(db, market), "rules_hash": RULES_HASH,
           "rules_version": RULES_VERSION, "disclaimer": DISCLAIMER, "research": None, "hold_error": None, "rules": RULES,
           "plans": saved_plans(db, user_id, now), "now": now}
    if hd is None:
        ctx["hold_error"] = f"The holding time must be one of the listed times or a whole number of days from {lo} to {hi}"
    elif symbol:
        ctx["research"] = research(db, market, symbol, hd, now)
    return ctx
