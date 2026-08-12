"""Gate audit — measure the gates before changing them (v2.9.3).

Two lanes, strictly separated:
  PRODUCTION LANE — only validated READY plans (unchanged, untouched).
  RESEARCH LANE   — for every brain signal that carried levels but never
                    became an executed production plan, compute the
                    HYPOTHETICAL outcome under the SAME fixed rules the
                    AI-vs-Bot lab uses (24h horizon, pending-order
                    trigger, same-bar SL-first, R units). Recorded so
                    "blocked by X" carries "and it would have done Y".

Nothing here loosens a gate, executes anything, or feeds production.
It answers: which gate is actually killing the flow, and was it right?
"""
from __future__ import annotations

from collections import Counter
from datetime import timedelta

from sqlalchemy.orm import Session

from app.models.trading import Candle, DecisionRecord, Signal
from app.models.user import utcnow
from app.services.market_time import aware, closed_only

GATE_ORDER = ["DATA_STALE", "NEWS_HIGH", "BIAS_CONFLICT", "BRAIN_REJECTED",
              "PLAN_EXPIRED", "NO_CONFIRMED_PLAN", "NO_SETUP", "OTHER", "READY"]


def shadow_outcome(db: Session, sig) -> tuple[str, float | None]:
    """Hypothetical result of one signal's levels under the lab's fixed
    rules — research only, identical assumptions for every signal so the
    comparison is fair. PENDING until 24h of candles exist."""
    from app.services.ai_analyst import EVAL_HORIZON_H, _resolve

    if not (sig.entry and sig.sl and sig.tp1 and sig.direction in ("BUY", "SELL")):
        return "NO-LEVELS", None
    start = aware(sig.created_at)
    if utcnow() < start + timedelta(hours=EVAL_HORIZON_H):
        return "PENDING", None
    candles = (db.query(Candle)
               .filter(Candle.symbol == sig.symbol, Candle.tf == "15m",
                       Candle.ts >= start,
                       Candle.ts <= start + timedelta(hours=EVAL_HORIZON_H))
               .order_by(Candle.ts.asc()).all())
    candles = closed_only(candles, "15m")
    if not candles:
        return "NO-DATA", None
    return _resolve({"status": "OK", "direction": sig.direction,
                     "entry": sig.entry, "sl": sig.sl, "tp1": sig.tp1}, candles)


def gate_stats(db: Session, days: int = 7) -> dict:
    """Machine-generated gate statistics over the recorded production
    decisions (DecisionRecord bot lane — sampled every session batch) +
    the research lane over every brain signal of the window."""
    from app.routers.session_center import plan_code
    from app.services.stats import sample_verdict

    since = utcnow() - timedelta(days=days)

    # 1) Which gate blocked, how often — from RECORDED bot decisions.
    records = (db.query(DecisionRecord)
               .filter(DecisionRecord.created_at >= since).all())
    codes = Counter(plan_code(r.bot_call or {}) for r in records)
    total = sum(codes.values())
    gate_rows = [{"code": c, "n": codes.get(c, 0),
                  "pct": round(codes.get(c, 0) / total * 100, 1) if total else None}
                 for c in GATE_ORDER if codes.get(c, 0)]

    # 2) Research lane: every leveled brain signal of the window, its
    #    production classification, and its hypothetical outcome.
    sigs = (db.query(Signal)
            .filter(Signal.created_at >= since,
                    Signal.entry.isnot(None), Signal.sl.isnot(None),
                    Signal.tp1.isnot(None))
            .order_by(Signal.created_at.desc()).all())
    shadows = []
    for s in sigs:
        klass = ("BRAIN_REJECTED" if s.status in ("rejected", "cancelled")
                 else "APPROVED" if s.status in ("approved", "executed")
                 else s.status.upper())
        outcome, r = shadow_outcome(db, s)
        shadows.append({"symbol": s.symbol, "system": s.system,
                        "direction": s.direction, "grade": s.grade,
                        "created_at": s.created_at, "klass": klass,
                        "entry": s.entry, "sl": s.sl, "tp1": s.tp1,
                        "outcome": outcome, "r": r, "signal_id": s.id})

    # 3) Aggregate hypothetical performance per class — the honest answer
    #    to "was the gate right?", Evidence-Law labelled.
    by_class: dict[str, dict] = {}
    for sh in shadows:
        g = by_class.setdefault(sh["klass"], {"n": 0, "tp": 0, "sl": 0,
                                              "nofill": 0, "timeout": 0,
                                              "pending": 0, "net_r": 0.0,
                                              "scored": 0})
        g["n"] += 1
        if sh["outcome"] == "TP1":
            g["tp"] += 1
        elif sh["outcome"] == "SL":
            g["sl"] += 1
        elif sh["outcome"] == "NO-FILL":
            g["nofill"] += 1
        elif sh["outcome"] == "TIMEOUT":
            g["timeout"] += 1
        else:
            g["pending"] += 1
        if sh["r"] is not None:
            g["net_r"] = round(g["net_r"] + sh["r"], 2)
            g["scored"] += 1
    for g in by_class.values():
        g["verdict"] = sample_verdict(g["scored"])

    return {"days": days, "decisions_sampled": total, "gate_rows": gate_rows,
            "shadows": shadows[:40], "by_class": by_class,
            "note": ("Research lane only — hypothetical results use the "
                     "lab's fixed rules (24h, pending-order trigger, "
                     "same-bar SL-first, R units, no costs). Nothing here "
                     "feeds or loosens production gates.")}
