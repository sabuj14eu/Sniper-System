"""plan-compare-v1 (v5.285) — AI plans and lane plans in ONE table shape. READ-ONLY; it decides nothing.

Why (Shyam, 16 Dec 2026): he put one AI plan on SOL beside the Session lane's plan — same side, same target
area, a nearer entry — and asked that the brain "learn" from the AI. One case is not evidence. This is the
table that could become evidence: the same cell, the same words and the same floor for both populations.

What a row is:
- LANE plan = one (engine, symbol, structure, side, entry) of `lane_observations`, read at its FIRST bar —
  the plan as it was born, scored by `lane-resolve-v1` from that bar. (lane-cells-v2 reads the first FILLED
  bar instead, because it measures R; this table measures the fill rate too, so an unfilled birth must count.)
- AI plan = one ACCEPTED row of `ai_plans`, scored by `ai-plan-score-v1`. Per model AND prompt version, never
  pooled.

The laws it keeps: engines are never pooled with each other, models are never pooled; n is in every cell;
under 20 finished plans the word is LUCK and a comparison reads CANNOT SEPARATE (Evidence Authority: a split
sample is a smaller sample); both are PAPER populations — they may PROPOSE a rule, only v7's own filled
trades may justify one. Nothing here writes, routes, dispatches or feeds a gate (Iron Rule 1).
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.services import snapshots as S
from app.services.lane_words import V2_LANE_ENGINES      # v1 readers never read v2-lane rows

RULE = "plan-compare-v1"
TTL_S = 600
DEPTH_UNKNOWN = "DEPTH UNKNOWN"
ALIGNMENTS = ("WITH-TREND", "AGAINST-BIAS", "UNKNOWN")
SIDES = ("BUY", "SELL")
FLOOR = 20                                    # ai_chart.LUCK_BELOW — the Evidence Law floor
# one counter list per cell: plans, waiting, other, no_fill, tp1, sl, held, ΣR(tp1+sl), ΣR(held)
_N = 9
PLANS, WAITING, OTHER, NO_FILL, TP1, SL, HELD, R_SUM, HELD_R = range(_N)

LAW = ("Two PAPER populations, each scored by its own fixed rule. They may PROPOSE a rule; only v7's own filled "
       "trades may justify one. Engines and models are never pooled. Under 20 finished plans (TP1 + SL) in a cell "
       "is luck, about 100 to judge; when either side of a cell is under 20 the verdict is CANNOT SEPARATE, and "
       "that is an answer.")
DIFFERENCES = [
    "Who asks: an AI plan exists only when a person asked a model about one symbol at one moment; a lane writes "
    "for every tracked symbol on every closed bar. The two samples are not drawn the same way.",
    "Fill window: AI plan 48 closed 15m bars (12 h); lane plan its engine's horizon (scalp-v1 12 h, auto-v1 24 h, "
    "session-v1 48 h, swing-v1 120 h).",
    "Held to the end without TP1 or SL: an AI plan is EXPIRED and has NO R; a lane plan is TIMEOUT and carries a "
    "marked-to-market R. So `avg_r` here is over TP1 + SL only on both sides; the lane's own R with TIMEOUT is "
    "the separate key `avg_r_with_held`.",
    "Depth: |entry - last close| / ATR at birth on both sides. For an AI plan it is read from the context stored "
    "with its question; when that is missing the plan is in DEPTH UNKNOWN, never in a guessed bucket.",
    "Alignment: side against the validated bias recorded at birth (desk._alignment) on both sides.",
    "No costs and no spread on either side.",
]


def depth_bucket(dist) -> str:
    """The desk's own distance buckets; a missing or negative distance is UNKNOWN, never bucket one."""
    from app.services.desk import DIST_BUCKETS

    try:
        d = float(dist)
    except (TypeError, ValueError):
        return DEPTH_UNKNOWN
    for lo, hi, label in DIST_BUCKETS:
        if lo <= d < hi:
            return label
    return DEPTH_UNKNOWN


def bucket_labels() -> list[str]:
    from app.services.desk import DIST_BUCKETS

    return [label for _, _, label in DIST_BUCKETS] + [DEPTH_UNKNOWN]


def _key(bucket: str, side: str, align: str) -> str:
    return f"{bucket}|{side}|{align}"


def _count(c: list, kind: int, r: float | None = None) -> None:
    c[PLANS] += 1
    c[kind] += 1
    if kind in (TP1, SL):
        c[R_SUM] += float(r or 0.0)
    elif kind == HELD and r is not None:
        c[HELD_R] += float(r)


# ----------------------------------------------------------------- lane half (a snapshot: the table is big)
_LANE_KIND = {"TP1": TP1, "SL": SL, "TIMEOUT": HELD, "NO-FILL": NO_FILL, "PENDING": WAITING}


def compute_lanes(db: Session) -> dict:
    """{cells: {engine: {bucket|side|align: {symbol: [9 counters]}}}} — every lane plan once, at its first bar."""
    from sqlalchemy import and_, func

    from app.models.trading import LaneObservation as L
    from app.services.desk import _alignment

    is_plan = (L.engine.notin_(V2_LANE_ENGINES), L.decision.in_(SIDES), L.entry.isnot(None))
    plan = (db.query(L.engine.label("engine"), L.symbol.label("symbol"), func.min(L.bar_ts).label("first_ts"))
            .filter(*is_plan).group_by(L.engine, L.symbol, L.structure, L.decision, L.entry).subquery())
    # (symbol, engine, bar_ts) is unique, so this join returns exactly each plan's first bar
    rows = (db.query(L.engine, L.symbol, L.decision, L.bias, L.entry_dist_atr, L.outcome, L.outcome_r)
            .join(plan, and_(L.engine == plan.c.engine, L.symbol == plan.c.symbol, L.bar_ts == plan.c.first_ts))
            .filter(*is_plan).all())
    cells: dict = {}
    total = 0
    for engine, symbol, decision, bias, dist, outcome, r in rows:
        c = (cells.setdefault(engine, {})
             .setdefault(_key(depth_bucket(dist), decision, _alignment(decision, bias or "")), {})
             .setdefault(symbol, [0] * _N))
        kind = _LANE_KIND.get(outcome, OTHER)
        if kind in (TP1, SL) and r is None:          # a result without its R is not a result
            kind = OTHER
        _count(c, kind, r)
        total += 1
    return {"rule": RULE, "cells": cells, "plans": total}


# NOT warmed by the sweeper (the freeze: no new standing load). The first ask starts it in a thread and says
# COMPUTING; the next ask reads it.
LANES = S.get_or_create("plan-compare-lanes-v1", compute_lanes, ttl_s=TTL_S, warm_in_sweep=False)


# ----------------------------------------------------------------- AI half (small: read on request)
_AI_KIND = {"TP1": TP1, "SL": SL, "EXPIRED": HELD, "OPEN": HELD, "NO_FILL": NO_FILL, "WAITING": WAITING}


def ai_depth(entry, market: dict | None):
    """|entry - last close| / ATR from the context stored with the question; None when it cannot be known."""
    try:
        last, atr = float((market or {}).get("last_close")), float((market or {}).get("atr"))
        if atr <= 0:
            return None
        return abs(float(entry) - last) / atr
    except (TypeError, ValueError):
        return None


def compute_ai(db: Session, user_id: int, symbol: str | None = None) -> dict:
    """{model · prompt version: {bucket|side|align: [9 counters]}} over the user's ACCEPTED plans (newest 2000)."""
    from app.models.trading import AIChatTurn, AIPlan
    from app.services import ai_chart as ac
    from app.services.desk import _alignment

    ac.score_open_plans(db, user_id=user_id)
    q = db.query(AIPlan).filter(AIPlan.user_id == user_id, AIPlan.verdict == "ACCEPTED")
    if symbol:
        q = q.filter(AIPlan.symbol == symbol)
    plans = q.order_by(AIPlan.id.desc()).limit(2000).all()
    turn_ids = sorted({p.turn_id for p in plans if p.turn_id})
    market, prompt = {}, {}
    for i in range(0, len(turn_ids), 500):
        for tid, ctx, pv in (db.query(AIChatTurn.id, AIChatTurn.context, AIChatTurn.prompt_version)
                             .filter(AIChatTurn.id.in_(turn_ids[i:i + 500]))):
            market[tid] = (ctx or {}).get("market") if isinstance(ctx, dict) else None
            prompt[tid] = pv
    models: dict = {}
    for p in plans:
        if p.side not in SIDES:
            continue
        bucket = depth_bucket(ai_depth(p.entry, market.get(p.turn_id)))
        # a prompt version is its own population (5.282, 5.286): never pooled with another one
        c = (models.setdefault(f"{p.provider}:{p.model} · prompt {prompt.get(p.turn_id) or 'NOT STAMPED'}", {})
             .setdefault(_key(bucket, p.side, _alignment(p.side, p.bias_at_plan or "")), [0] * _N))
        kind = _AI_KIND.get(p.outcome, OTHER)        # DATA_HOLE and anything unknown: never a result
        if kind in (TP1, SL) and p.r is None:
            kind = OTHER
        _count(c, kind, p.r if kind in (TP1, SL) else None)
    return models


# ----------------------------------------------------------------- one cell, one shape, both populations
def cell(c: list, held_has_r: bool) -> dict:
    from app.services.ai_chart import sample_word

    resolved = c[PLANS] - c[WAITING] - c[OTHER]
    filled = c[TP1] + c[SL] + c[HELD]
    n = c[TP1] + c[SL]
    out = {"plans": c[PLANS], "waiting": c[WAITING], "not_scored": c[OTHER], "resolved": resolved,
           "filled": filled, "no_fill": c[NO_FILL],
           "fill_pct": round(filled / resolved * 100, 1) if resolved else None,
           "tp1": c[TP1], "sl": c[SL], "held": c[HELD], "n": n,
           "tp1_rate": round(c[TP1] / n * 100, 1) if n else None,
           "avg_r": round(c[R_SUM] / n, 3) if n else None,
           "word": sample_word(n)}
    if held_has_r:
        out["avg_r_with_held"] = round((c[R_SUM] + c[HELD_R]) / filled, 3) if filled else None
    return out


def _add(a: list, b: list) -> list:
    return [x + y for x, y in zip(a, b)]


def cuts(flat: dict, held_has_r: bool) -> list[dict]:
    """flat = {bucket|side|align: [9 counters]} -> the desk's cut shape: bucket -> all / by_side / by_alignment."""
    out = []
    for label in bucket_labels():
        tot = [0] * _N
        by_side = {s: [0] * _N for s in SIDES}
        by_align = {a: [0] * _N for a in ALIGNMENTS}
        for k, c in flat.items():
            b, side, align = k.split("|")
            if b != label:
                continue
            tot = _add(tot, c)
            by_side[side] = _add(by_side[side], c)
            by_align[align if align in by_align else "UNKNOWN"] = _add(by_align.get(align, [0] * _N), c)
        out.append({"bucket": label, "all": cell(tot, held_has_r),
                    "by_side": {s: cell(c, held_has_r) for s, c in by_side.items()},
                    "by_alignment": {a: cell(c, held_has_r) for a, c in by_align.items()}})
    return out


def _lane_flat(engine_cells: dict, symbol: str | None) -> dict:
    flat = {}
    for k, per_symbol in engine_cells.items():
        tot = [0] * _N
        for sym, c in per_symbol.items():
            if symbol and sym != symbol:
                continue
            tot = _add(tot, c)
        if tot[PLANS]:
            flat[k] = tot
    return flat


def _total(flat: dict) -> list:
    tot = [0] * _N
    for c in flat.values():
        tot = _add(tot, c)
    return tot


def _pairs(a_name: str, a_cuts: list, b_name: str, b_cuts: list) -> list[dict]:
    """Every cell both sides have plans in, side by side. No winner is named: a number is not a conclusion."""
    out = []
    for ca, cb in zip(a_cuts, b_cuts):
        cells = [("all", ca["all"], cb["all"])]
        cells += [(f"side {s}", ca["by_side"][s], cb["by_side"][s]) for s in SIDES]
        cells += [(f"alignment {x}", ca["by_alignment"][x], cb["by_alignment"][x]) for x in ALIGNMENTS]
        for cut, x, y in cells:
            if not (x["plans"] and y["plans"]):
                continue
            small = [f"{name} n={c['n']}" for name, c in ((a_name, x), (b_name, y)) if c["n"] < FLOOR]
            out.append({"bucket": ca["bucket"], "cut": cut, "ai": x, "lane": y,
                        "verdict": ("CANNOT SEPARATE — " + ", ".join(small) + f" (under {FLOOR})") if small else
                                   "BOTH AT OR OVER THE FLOOR — paper populations: a proposal, not a rule"})
    return out


def compare(db: Session, user_id: int, symbol: str | None = None) -> dict:
    from app.services import ai_chart as ac
    from app.services.collector import HORIZON_H, RULESET

    symbol = (symbol or "").strip().upper() or None
    snap = LANES.cached(db)
    lanes = []
    if snap is not None:
        engines = sorted(snap.get("cells") or {}, key=lambda e: (e != "session-v1", e))
        for e in engines:
            flat = _lane_flat(snap["cells"][e], symbol)
            lanes.append({"engine": e, "horizon_h": HORIZON_H.get(e), "all": cell(_total(flat), True),
                          "cuts": cuts(flat, True)})
    models = []
    for name, flat in sorted(compute_ai(db, user_id, symbol).items()):
        m_cuts = cuts(flat, False)
        models.append({"model": name, "all": cell(_total(flat), False), "cuts": m_cuts,
                       "against": [{"engine": ln["engine"], "cells": _pairs(name, m_cuts, ln["engine"], ln["cuts"])}
                                   for ln in lanes]})
    return {
        "rule": RULE, "label": ac.PLAN_LABEL, "symbol": symbol or "ALL",
        "law": LAW, "differences": DIFFERENCES,
        "cell_keys": ("plans = all plans born; waiting = not resolved yet; not_scored = a hole in the data or no "
                      "result, never counted; resolved = plans - waiting - not_scored; filled = TP1 + SL + held; "
                      "fill_pct = filled / resolved; held = filled and ended without TP1 or SL (AI: EXPIRED or still "
                      "OPEN; lane: TIMEOUT); n = TP1 + SL; tp1_rate = TP1 / n; avg_r = R over n."),
        "scoring": {"ai": ac.SCORE_RULE, "lane": RULESET, "lane_plan": "first bar of (engine, symbol, structure, "
                    "side, entry); lane-cells-v2 reads the first FILLED bar and is a different count"},
        "lanes_state": ({"state": snap["snap_state"], "age_s": snap["snap_age_s"], "plans": snap.get("plans", 0)}
                        if snap is not None else
                        {"state": "COMPUTING", "age_s": None, "plans": None,
                         "note": "the lane half is being computed: it is NOT zero, it is not known yet"}),
        "lanes": lanes,
        "models": models,
    }
