"""What the page prints, assembled from the pure functions. The gate decides first: when the data grade is
NOT USABLE nothing below it is computed, and no plan can be saved on it.

Reads through `investplan.adapters` only. Writes nothing (the router writes the user's own plan rows).
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy.orm import Session

from investplan import adapters, card as card_mod, history, judge as judge_mod, plan as plan_mod, quality
from investplan.models import IpPlan, IpPlanRevision
from investplan.rules import HOLD_PRESETS, HOLD_WORDS, LABEL_WORDS, MARKET_WORDS, MARKETS, RULES, RULES_HASH, RULES_VERSION

CHOICES_MAX = 400      # the list under the asset box; an asset not on it can still be typed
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
    out["rises"] = out["table"]["target"].pop("rises")            # for a target the user types; not part of what is saved
    return out


def target_for(res: dict, typed) -> dict | None:
    """The target of a plan: the user's own price when he typed one, else the one history gives, else none (NOT KNOWN)."""
    t = (res.get("table") or {}).get("target") or {}
    if str(typed or "").strip():
        try:
            price = float(typed)
            share = history.reach_share(res.get("rises") or [], price / res["position"]["last_close"] - 1)
        except (TypeError, ValueError, ZeroDivisionError):
            price, share = typed, None                            # plan.build says why it is not a price
        return {"price": price, "source": "YOURS", "reach_share": share, "n": t.get("n"), "label": t.get("label")}
    if t.get("pct") is None:
        return None
    return {"price": res["position"]["last_close"] * (1 + t["pct"]), "source": "HISTORY", "reach_share": t["reached"] / t["n"], "n": t["n"], "label": t["label"]}


def last_card_age_s(db: Session, plan_id: int, now: datetime) -> float | None:
    """Seconds since this plan's card was last sent (its newest row of kind SEND); None when it never was."""
    row = db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == plan_id, IpPlanRevision.kind == "SEND").order_by(IpPlanRevision.seq.desc()).first()
    return None if row is None else (adapters.aware(now) - adapters.aware(row.created_at)).total_seconds()


def card_of(steps: dict, *, symbol: str, market: str, hold_days: int, made: datetime, review_at: datetime, grade: str, state_line: str = "") -> dict:
    return card_mod.build(steps, symbol=symbol, market_words=MARKET_WORDS.get(market, market), hold_days=hold_days, made=adapters.aware(made),
                          review_at=adapters.aware(review_at), grade=grade, state_line=state_line)


def preview(res: dict, amount, loss_pct, steps, wrong_below, target="") -> tuple[dict | None, str | None]:
    """The plan for the user's numbers on this research, or the sentence that says why there is none."""
    if res["quality"]["stop"] or not res.get("position"):
        return None, "NOT USABLE data — no plan is built on it"
    worst = (res["table"].get("worst_any") or {}).get("fall") if res.get("table") else None     # from EVERY start day, not the grid's own
    try:
        out = plan_mod.build(res["position"]["last_close"], amount, loss_pct, steps, wrong_below, res["cost_pct"], worst_fall=worst,
                             target=target_for(res, target))
        if out["target"] is None:
            out["target_why"] = ((res.get("table") or {}).get("target") or {}).get("why") or ""        # why history gives none: the card says it
        return out, None
    except plan_mod.PlanError as exc:
        return None, str(exc)


def _series_and_fresh(db: Session, market: str, symbol: str, now: datetime, cache: dict | None):
    key = (market, symbol)
    if cache is not None and key in cache:
        return cache[key]
    s = adapters.load(db, market, symbol, now)
    q = quality.grade(s.bars, market, now, expected_days=s.expected_days, sessions_behind=s.sessions_behind, not_witnessed=s.not_witnessed)
    fresh = next((c["grade"] for c in q["checks"] if c["key"] == "last_bar"), "NOT USABLE") != "NOT USABLE"
    if cache is not None:
        cache[key] = (s, fresh)
    return s, fresh


def judge_plan(db: Session, p: IpPlan, first: IpPlanRevision, now: datetime, cache: dict | None = None) -> dict:
    """The plan against the closed bars that came AFTER THE MOMENT IT WAS MADE (not after the bar it was sized on)."""
    s, fresh = _series_and_fresh(db, p.market, p.symbol, now, cache)
    made = adapters.aware(p.created_at)
    due = adapters.aware(now) >= adapters.aware(p.review_at)
    tp = (first.steps.get("target") or {}).get("price")             # a plan saved before 5.322 has none
    return judge_mod.judge(first.steps["steps"], first.steps["wrong_below"], made, adapters.market_day(p.market, made), due, s.bars, fresh,
                           target=float(tp) if tp is not None else None)


def saved_plans(db: Session, user_id: int, now: datetime, limit: int = 50) -> list[dict]:
    """The user's own plans, newest first, each judged against the closed daily bars stored since it was made. One plan
    whose stored row cannot be read says so on its own line; the others are still shown."""
    out, cache = [], {}
    plans = db.query(IpPlan).filter(IpPlan.user_id == user_id).order_by(IpPlan.created_at.desc()).limit(limit).all()
    for p in plans:
        revs = db.query(IpPlanRevision).filter(IpPlanRevision.plan_id == p.id).order_by(IpPlanRevision.seq).all()
        first = revs[0] if revs else None
        row = {"id": p.id, "market": p.market, "market_words": MARKET_WORDS.get(p.market, p.market), "symbol": p.symbol, "hold_days": p.hold_days,
               "created_at": p.created_at, "review_at": p.review_at, "state": p.state, "revisions": revs, "first": first, "judgement": None, "judge_error": None, "card": None,
               "sent": next((r.judgement for r in reversed(revs) if r.kind == "SEND"), None)}
        try:
            if first is None:
                raise ValueError("the plan has no first revision")
            for st in first.steps["steps"]:
                float(st["price"]), float(st["money"]), float(st["units"]), int(st["n"])
            float(first.inputs["amount"]), float(first.inputs["loss_pct"]), float(first.inputs["wrong_below"])
            row["judgement"] = judge_plan(db, p, first, now, cache)
            row["card"] = card_mod.lines(card_of(first.steps, symbol=p.symbol, market=p.market, hold_days=p.hold_days, made=adapters.aware(p.created_at),
                                                 review_at=adapters.aware(p.review_at), grade=first.data_grade))
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            row["judge_error"] = f"this plan cannot be judged: its stored row is not readable ({type(exc).__name__})"
        out.append(row)
    return out


def page_context(db: Session, user_id: int, market: str, symbol: str, hold: str, days: str, now: datetime) -> dict:
    from investplan.rules import hold_days as _hold_days

    market = market if market in MARKETS else "CRYPTO"
    hd = _hold_days(hold or "1m", days)
    lo, hi = RULES["hold_range"]
    ctx = {"market": market, "symbol": symbol, "hold": hold or "1m", "days": days, "hold_days": hd, "markets": [(m, MARKET_WORDS[m]) for m in MARKETS],
           "holds": [(k, HOLD_WORDS[k]) for k in HOLD_PRESETS], "asset_choices": adapters.choices(db, market, CHOICES_MAX), "choices_max": CHOICES_MAX, "rules_hash": RULES_HASH,
           "rules_version": RULES_VERSION, "disclaimer": DISCLAIMER, "research": None, "hold_error": None, "rules": RULES,
           "plans": saved_plans(db, user_id, now), "now": now}
    if hd is None:
        ctx["hold_error"] = f"The holding time must be one of the listed times or a whole number of days from {lo} to {hi}"
    elif symbol:
        ctx["research"] = research(db, market, symbol, hd, now)
    return ctx
