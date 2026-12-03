"""Plan-state explanation — the REASON behind the planner's one word. READ MODEL ONLY.

`planner.build_plan` returns a status (READY / WAIT / NO TRADE / INVALIDATED) and a
free-text `reason`. Several different facts end in the same word — above all
"NO TRADE": no bias at all, a stale bias, a neutral bias, stale candles, a news
window and a brain rejection all read the same on a list. This module names which
fact it is, with a stable CODE, a plain sentence, the time that fact began where
the data says so, and what the next plan depends on.

It re-reads nothing and decides nothing: it derives the cause from the plan dict
`build_plan` already produced (+ one read of the bias row for its timestamp). It
never changes a status, a threshold, a gate or a level, and it never turns an
unknown into a positive word. Appended to the snapshot's `decision` block as NEW
keys only (append-only law): plan_state_code, plan_state_reason, plan_state_since,
plan_state_since_basis, next_plan_at, next_plan_note.
"""
from __future__ import annotations

from datetime import datetime, timezone

# What creates a plan, stated once. The planner owns no schedule: it builds nothing on a timer.
NEXT_PLAN_NOTE = ("no schedule: the planner builds no plans. A plan exists only while the brain's latest "
                  "approved signal for this symbol is standing (inside 12h, stop untouched, no bias conflict); "
                  "the next one is the next approved brain signal — its time is NOT KNOWN")


def _iso(ts) -> str | None:
    if ts is None:
        return None
    if getattr(ts, "tzinfo", None) is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return ts.isoformat()


def _bias_row(db, symbol: str):
    from app.models.trading import MarketBias
    try:
        return db.query(MarketBias).filter_by(symbol=symbol).first()
    except Exception:
        return None


def explain(db, plan: dict, now: datetime | None = None) -> dict:
    from app.services.scanner import BIAS_MAX_AGE_H

    snap = plan.get("snap") or {}
    sig = plan.get("signal")
    status = plan.get("status")
    symbol = plan.get("symbol") or snap.get("symbol") or ""
    code, text, since, basis = "UNKNOWN", f"plan state not explained ({status})", None, None
    sig_since = _iso(getattr(sig, "created_at", None)) if sig is not None else None

    def bias_since():
        b = _bias_row(db, symbol)
        return _iso(b.updated_at) if b is not None and b.updated_at is not None else None

    if status == "READY":
        code, text, since, basis = "READY", "a confirmed, fresh brain plan is standing", sig_since, "plan made"
    elif status == "INVALIDATED":
        v = plan.get("validity") or {}
        code, text = "STOP_TOUCHED", f"price went through the stop — {v.get('detail') or plan.get('reason') or ''}".strip(" —")
        since, basis = _iso(v.get("bar_ts")), "closed 15m bar that touched the stop"
    elif status == "WAIT" and (plan.get("validity") or {}).get("state") == "UNKNOWN":
        code, text = "STOP_UNKNOWN", f"stop state UNKNOWN — {(plan['validity'] or {}).get('detail', '')}; not shown READY on missing candles"
        since, basis = sig_since, "plan made"
    elif status == "WAIT" and plan.get("conflicts"):
        code, text = "BIAS_CONFLICT", f"the brain's plan disagrees with the current bias — {plan['conflicts'][0]}"
        since, basis = sig_since, "plan made"
    elif status == "WAIT" and sig is not None and "EXPIRED" in str(plan.get("reason") or ""):
        code, text = "PLAN_EXPIRED", f"the last approved brain plan is past its 12h life — {plan.get('reason')}"
        since, basis = sig_since, "plan made"
    elif status == "WAIT":
        code, text = "ZONE_NO_ENTRY", (f"{snap.get('trend')} bias gives a {str(snap.get('zone') or '').lower()}, but the brain has sent "
                                       "no confirmed entry — a zone is not an entry")
        since, basis = bias_since(), "bias last set"
    elif status == "NO TRADE":
        if not snap.get("candle_fresh"):
            if not snap.get("candle_count"):
                code, text = "NO_CANDLES", "no closed candles stored for this symbol — nothing to plan on"
            else:
                code, text = "DATA_STALE", f"newest closed 15m candle is {snap.get('candle_age_min')} min old — plan nothing on old candles"
            since, basis = _iso(snap.get("last_bar_ts")), "newest closed candle"
        elif snap.get("news") == "HIGH":
            code, text = "NEWS_HIGH", "inside a high-impact news window for this symbol"
        elif sig is not None and sig.status == "rejected":
            code, text = "BRAIN_REJECTED", f"the brain's newest signal for this symbol was rejected — {plan.get('reason')}"
            since, basis = sig_since, "signal received"
        elif snap.get("bias_stale_h"):
            code = "BIAS_STALE"
            text = (f"bias expired — last set {snap['bias_stale_h']}h ago (limit {BIAS_MAX_AGE_H}h, market clock); "
                    "not used, no zone, no plan until a fresh bias arrives")
            since, basis = bias_since(), "bias last set"
        elif snap.get("trend") is None:
            code, text = "BIAS_UNKNOWN", "bias unknown — the platform holds no bias for this symbol, so no zone and no plan can form until one arrives"
        elif snap.get("trend") == "neutral":
            code, text = "BIAS_NEUTRAL", "bias is neutral — no buy or sell zone, and no standing brain plan"
            since, basis = bias_since(), "bias last set"
        else:
            code, text = "NO_SETUP", str(plan.get("reason") or "no setup")
    return {"plan_state_code": code, "plan_state_reason": text, "plan_state_since": since,
            "plan_state_since_basis": basis, "next_plan_at": None, "next_plan_note": NEXT_PLAN_NOTE}
