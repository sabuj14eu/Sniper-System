"""Session Command Center — what should we expect during this session?

Architecture rule (locked): HARD DATA (candles, VWAP, ATR, structure,
session clock, calendar) -> ANALYSIS ENGINE (computed levels, scenarios,
tradeability) -> WRITING LAYER (phrases the numbers). The AI never invents
a level: every price on this page is derived from stored closed candles.
Freshness Law applies: stale data produces NO scenarios, missing calendar
is UNKNOWN news, and neither ever becomes a positive signal.
"""
from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from datetime import timedelta as _td
from app.models.trading import Candle, EconomicEvent
from app.models.user import User, utcnow
from app.routers.planner import _next_session
from app.routers.scanner_page import CORE_UNIVERSE
from app.services import scanner
from app.services.market_time import SESSIONS, aware, closed_only, current_session
from app.services.precision import px_round
from app.templating import templates

router = APIRouter(tags=["session"])


def build_session_view(db: Session, symbol: str, snap: dict | None = None) -> dict:
    """Computed facts + phrased scenarios for one market. Numbers first.
    Pass `snap` to reuse one market read across composed views (v3.2,
    audit PLAT-P0-2: one snapshot = one instant, never two reads)."""
    if snap is None:
        snap = scanner.build_snapshot(db, symbol, "15m")
    now = utcnow()
    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
    rows = closed_only(
        db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == "15m",
                                Candle.ts >= day0 - timedelta(days=3))
        .order_by(Candle.ts.asc()).all(), "15m")
    view = {"symbol": symbol, "snap": snap, "scenarios": None, "levels": {},
            "tradeability": None, "t_parts": [], "session_stats": None}
    if not rows:
        view["note"] = "no candles"
        return view

    today = [c for c in rows if aware(c.ts) >= day0]
    last = rows[-1].close
    atr = snap.get("atr")
    if today:
        s_open, s_high = today[0].open, max(c.high for c in today)
        s_low = min(c.low for c in today)
        view["session_stats"] = {
            "change_pct": round((last - s_open) / s_open * 100, 2) if s_open else None,
            "high": px_round(s_high, symbol), "low": px_round(s_low, symbol),
            "vwap_side": ("above" if snap.get("vwap_dist_atr") is not None and last >= (s_open or last)
                          else "below") if today else None,
            "range_used_pct": round((s_high - s_low) / atr / 6 * 100) if atr else None,
            # v5.248 — `vwap_side` above never compared anything with VWAP: it is the last close against the
            # day's FIRST OPEN (and reads "below" whenever no VWAP distance exists). It keeps its exact value
            # (append-only); the same comparison is named for what it is here. No template prints either.
            "day_open_side": (("above" if last >= s_open else "below") if s_open else None),
            "vwap_side_note": ("vwap_side compares the last close with the day's first open, NOT with VWAP; "
                               "it is 'below' whenever no VWAP distance exists. Read day_open_side."),
        }
    recent_high = px_round(max(c.high for c in rows[-40:]), symbol)
    recent_low = px_round(min(c.low for c in rows[-40:]), symbol)
    view["levels"] = {"recent_high": recent_high, "recent_low": recent_low,
                      "last": px_round(last, symbol),
                      "atr": round(atr, 4) if atr else None}

    # Scenarios ONLY from fresh data + computed levels (Freshness Law).
    if snap.get("candle_fresh") and atr:
        up1, up2 = recent_high, px_round(recent_high + atr, symbol)
        dn1, dn2 = recent_low, px_round(recent_low - atr, symbol)
        struct = snap.get("structure") or "UNKNOWN"  # v5.25: None is UNKNOWN, never MIXED
        view["scenarios"] = {
            "bull": f"Holding above {dn1} keeps the upside path open toward {up1}; "
                    f"acceptance above {up1} extends the move toward {up2}.",
            "range": f"Between {dn1} and {up1} expect rotation; mean-reversion "
                     f"behaviour dominates while neither level breaks.",
            "bear": f"Losing {dn1} weakens the structure and opens {dn2}; "
                    f"reclaiming it quickly would neutralise the break.",
            # Meaning fix (v2.7.2): the number IS one ATR in price units —
            # "~5.58 ATR per move" read as 5.58×ATR, overstating moves.
            "context": f"structure {struct}; one scenario leg ≈ 1 ATR = {px_round(atr, symbol)} pts",
        }
    else:
        view["note"] = "data stale — no scenarios (Freshness Law)"

    # Tradeability 0-100, every component measurable and shown.
    pts = []
    pts.append(("fresh data", 30 if snap.get("candle_fresh") else 0, 30))
    pts.append(("structure clear", 20 if snap.get("structure") in ("HH/HL", "LH/LL") else 0, 20))
    pts.append(("bias valid", 15 if snap.get("trend") else 0, 15))
    news = snap.get("news")
    pts.append(("news known & calm", 15 if news == "LOW" else 7 if news == "ELEVATED" else 0, 15))
    vd = snap.get("vwap_dist_atr")
    pts.append(("near value (VWAP<2ATR)", 10 if vd is not None and vd < 2 else 0, 10))
    vr = snap.get("volume_ratio")
    pts.append(("volume present", 10 if vr is not None and vr >= 0.8 else 0, 10))
    view["tradeability"] = sum(p[1] for p in pts)
    view["t_parts"] = pts
    return view


@router.get("/session")
def session_command(request: Request, db: Session = Depends(get_db),
                    user: User = Depends(current_user)):
    now = utcnow()
    views = [build_session_view(db, s) for s in CORE_UNIVERSE]
    ranked = sorted([v for v in views if v["tradeability"] is not None],
                    key=lambda v: -v["tradeability"])
    events = (db.query(EconomicEvent).filter(EconomicEvent.event_time >= now)
              .order_by(EconomicEvent.event_time).limit(6).all())
    calendar_loaded = db.query(EconomicEvent).count()
    sess = current_session(now)
    nxt, nxt_min = _next_session(now)
    hour = now.hour
    states = []
    for name, start, end in [("ASIA", 0, 7), ("LONDON", 7, 13), ("NEW YORK", 13, 21)]:
        st = ("ACTIVE" if start <= hour < end and now.weekday() < 5
              else "COMPLETE" if hour >= end else "PREPARE")
        states.append({"name": name, "state": st})
    fresh = sum(1 for v in views if v["snap"].get("candle_fresh"))
    top = ranked[0] if ranked else None
    brief = (f"{sess} session. {fresh}/{len(views)} markets on live data. "
             + (f"Most tradeable now: {top['symbol']} ({top['tradeability']}/100). "
                if top and top['tradeability'] >= 50 else
                "No market currently scores tradeable conditions — patience is the position. ")
             + ("Calendar feed EMPTY — news risk UNKNOWN, verify manually before the session."
                if calendar_loaded == 0 else
                f"{len(events)} upcoming events loaded."))
    # SESSION CALL card (bot line from the planner engine + latest blind
    # AI round) rides on Session Command too, by user request.
    from app.routers.planner import (GRADE_ORDER, _ai_round, _candidate_lane,
                                     build_plan, build_session_call)
    from app.routers.scanner_page import CORE_UNIVERSE as _CU

    _cand, _cfun = _candidate_lane(db)
    plans = [build_plan(db, s, now, user_id=user.id) for s in _CU]
    ready = sorted([p for p in plans if p["status"] == "READY"],
                   key=lambda p: (GRADE_ORDER.get(p.get("grade") or "", 9),
                                  -(p.get("score") or 0)))
    return templates.TemplateResponse(request, "dash/session_center.html", {
        "user": user, "active": "session", "views": views, "ranked": ranked,
        "best": [v for v in ranked[:3] if v["tradeability"] and v["tradeability"] >= 50],
        "avoid": [v for v in ranked[-3:] if v["tradeability"] is not None and v["tradeability"] < 40],
        "call": build_session_call(plans, ready, sess), "ai_round": _ai_round(db),
        "candidate": _cand, "cand_funnel": _cfun,
        "events": events, "calendar_loaded": calendar_loaded, "session": sess,
        "next_session": nxt, "next_min": nxt_min, "states": states,
        "brief": brief, "now": now,
    })


# --- Session Analysis + Decision Funnel (P1 close-out) ----------------------

SESSION_NAMES = ["ASIA", "LONDON", "NEW YORK"]      # v5.101 — bounds come from market_time.session_bounds


def session_windows(day=None) -> list[tuple[str, int, int]]:
    """v5.101 — the day's session windows as UTC hours [h0, h1), from the
    exchange clocks with the overlap rule (Asia ends when London opens,
    London ends when New York opens). Replaces the fixed tuple that was
    an hour late for New York all summer. Whole hours: every clock here
    sits on a whole-hour UTC offset."""
    from app.models.user import utcnow
    from app.services.market_time import session_bounds

    day = day or utcnow()
    lo_o, _ = session_bounds("LONDON", day)
    ny_o, ny_c = session_bounds("NEW YORK", day)
    return [("ASIA", 0, lo_o.hour), ("LONDON", lo_o.hour, ny_o.hour), ("NEW YORK", ny_o.hour, ny_c.hour)]

PLAN_CODES = [("stale market data", "DATA_STALE"), ("high-impact news", "NEWS_HIGH"),
              ("EXPIRED", "PLAN_EXPIRED"), ("conflict:", "BIAS_CONFLICT"),
              ("brain rejected", "BRAIN_REJECTED"), ("no confirmed brain entry", "NO_CONFIRMED_PLAN"),
              ("no setup", "NO_SETUP")]
BRAIN_CODES = [("news", "NEWS_GATE"), ("structure", "STRUCTURE_GATE"), ("location", "STRUCTURE_GATE"),
               ("risk", "RISK_GATE"), ("margin", "RISK_GATE"), ("council", "COUNCIL_THRESHOLD"),
               ("vote", "COUNCIL_THRESHOLD"), ("threshold", "COUNCIL_THRESHOLD"),
               ("session", "SESSION_GATE"), ("spread", "SPREAD_GATE"), ("quota", "RISK_GATE")]


# P1 item 4: every reason code carries a fixed human explanation —
# derived from the code itself, never AI-guessed.
CODE_EXPLANATIONS = {
    "READY": "Every gate passed: fresh data, acceptable news risk, a confirmed fresh brain plan with levels, no bias conflict.",
    "DATA_STALE": "Market data freshness gate failed — the newest closed candle is too old for this market's clock.",
    "NEWS_HIGH": "HIGH-impact event within the configured risk window — plans pause until it passes.",
    "BIAS_CONFLICT": "The plan's direction conflicts with the validated directional condition — conflicts produce WAIT, never a forced agreement.",
    "BRAIN_REJECTED": "The brain itself rejected the latest decision for this market.",
    "PLAN_EXPIRED": "The approved plan exceeded its 12h lifecycle TTL — a stale plan is not READY.",
    "NO_CONFIRMED_PLAN": "Price is in a zone, but no confirmed brain entry exists — zone ≠ entry, the planner never invents one.",
    "NO_SETUP": "Required setup conditions are not currently satisfied.",
    "OTHER": "Rejection reason stored verbatim but matches no known keyword — read the raw text in Decision Lab.",
    "NEWS_GATE": "Brain gate: news filter blocked the signal.",
    "STRUCTURE_GATE": "Brain gate: market structure / location check failed.",
    "RISK_GATE": "Brain gate: risk, margin or quota limit blocked the signal.",
    "COUNCIL_THRESHOLD": "Brain gate: the AI council vote fell below the approval threshold.",
    "SESSION_GATE": "Brain gate: outside the allowed trading session.",
    "SPREAD_GATE": "Brain gate: spread too wide at decision time.",
    "SLOT": "Bot gate: symbol slot occupied, or executor unreachable (fail-closed).",
    "MARGIN": "Bot gate: free margin unreachable or below the floor.",
    "GRADE-GATE": "Bot gate: C/D grade rejected pre-council (data-collection policy).",
    "COST": "Bot gate: manage-lane cooldown or per-ticket cost cap.",
    "PINE-TRUST": "Bot gate: grade not tradable or missing entry/SL/TP (AI-OFF path).",
    "AGENT-ERROR": "Council failure — fail-closed, no trade on error.",
    "COUNCIL-VETO": "Council veto (LLM explanation) — raw text verbatim in Decision Lab.",
    "COUNCIL:Scout": "Council veto by Scout.", "COUNCIL:Researcher": "Council veto by Researcher.",
    "COUNCIL:Quant": "Council veto by Quant.", "COUNCIL:DevilsAdvocate": "Council veto by Devil's Advocate.",
    "COUNCIL:RiskManager": "Council veto by Risk Manager.", "COUNCIL:ExecutorPrep": "Council veto by Executor Prep.",
}


def plan_code(plan: dict) -> str:
    if plan.get("status") == "READY":
        return "READY"
    if plan.get("status") == "WAIT" and "zone" in (plan.get("reason") or ""):
        return "NO_CONFIRMED_PLAN"
    reason = plan.get("reason") or ""
    for needle, code in PLAN_CODES:
        if needle in reason:
            return code
    return "OTHER"


def brain_code(reason: str) -> str:
    r = (reason or "").lower()
    for needle, code in BRAIN_CODES:
        if needle in r:
            return code
    return "OTHER"


# v3.0.2: the brain now posts structured `rejected_by` (exact gate/agent)
# — bucket by the FIELD for new rows; decode historical free text by the
# bot team's substring map; long-form leftovers are council LLM vetoes.
REJECTED_BY_MAP = {
    "slotgate": "SLOT", "margingate": "MARGIN", "gradegate": "GRADE-GATE",
    "costgate": "COST", "pinetrust": "PINE-TRUST", "agenterror": "AGENT-ERROR",
}
COUNCIL_AGENTS = {"scout", "researcher", "quant", "devilsadvocate",
                  "riskmanager", "executorprep"}
LEGACY_SUBSTRINGS = [
    ("already has an open position", "SLOT"), ("unreachable (fail-closed", "SLOT"),
    ("margin_free", "MARGIN"), ("margin unreachable", "MARGIN"),
    ("below council bar", "GRADE-GATE"),
    ("not tradable", "PINE-TRUST"), ("missing entry/sl/tp", "PINE-TRUST"),
    ("cooldown", "COST"), ("manage cap", "COST"),
    ("budget exhausted", "AGENT-ERROR"),
]


def brain_bucket(event) -> str:
    """Rejection bucket for one DecisionEvent: structured field first,
    historical substrings second, long-form = council veto, else OTHER."""
    raw = event.raw_payload or {}
    by = str(raw.get("rejected_by", "")).strip()
    if by:
        key = by.lower().replace(" ", "").replace("_", "")
        if key in REJECTED_BY_MAP:
            return REJECTED_BY_MAP[key]
        if key in COUNCIL_AGENTS:
            return f"COUNCIL:{by}"
        return by.upper()[:24]          # future gates surface verbatim
    reason = (event.reason or "").lower()
    for needle, code in LEGACY_SUBSTRINGS:
        if needle in reason:
            return code
    if len(event.reason or "") > 80:    # LLM explanation text = council veto
        return "COUNCIL-VETO"
    return brain_code(event.reason)


@router.get("/session-analysis")
def session_analysis(request: Request, db: Session = Depends(get_db),
                     user: User = Depends(current_user)):
    """Per-session: today's scheduled events (LIVE calendar), Brother Bot's
    historical session edge (real outcomes), and today's movers."""
    from app.models.trading import Signal
    from app.services.exchange_clock import exchange_states
    from app.services.market_time import session_of

    now = utcnow()
    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
    views = [build_session_view(db, s) for s in CORE_UNIVERSE]
    movers = sorted([v for v in views if v.get("session_stats")
                     and v["session_stats"].get("change_pct") is not None],
                    key=lambda v: -abs(v["session_stats"]["change_pct"]))[:3]

    decided = (db.query(Signal)
               .filter(Signal.outcome.in_(("win", "loss"))).all())
    # P1 item 6: WR alone is never "edge" — full stats from real closed
    # trades (P&L magnitudes), signal WR kept as a secondary line.
    from app.models.trading import Trade
    from app.routers.intel import _norm_session
    from app.services.stats import fmt_edge, trade_stats

    closed_trades = (db.query(Trade)
                     .filter(Trade.user_id == user.id, Trade.status == "closed").all())
    sessions = []
    from app.services.market_time import session_bounds

    for name in SESSION_NAMES:
        o, c = session_bounds(name, day0)
        if name == "LONDON":                       # London ends when New York opens (overlap rule)
            c = min(c, session_bounds("NEW YORK", day0)[0])
        if name == "ASIA":                         # Asia ends when London opens
            c = min(c, session_bounds("LONDON", day0)[0])
        evs = (db.query(EconomicEvent)
               .filter(EconomicEvent.event_time >= o, EconomicEvent.event_time < c)
               .order_by(EconomicEvent.event_time).all())
        bucket = [s for s in decided if session_of(s.created_at) == name]
        wins = sum(1 for s in bucket if s.outcome == "win")
        n = len(bucket)
        tstats = trade_stats([t for t in closed_trades if _norm_session(t) == name])
        sessions.append({
            "name": name, "events": evs,
            "trade_edge": fmt_edge(tstats),
            "trade_verdict": tstats["verdict"],
            "edge": {"n": n, "wr": round(wins / n * 100) if n else None,
                     "note": ("LOW SAMPLE" if 0 < n < 20 else
                              "no decided signals yet" if n == 0 else "")},
        })
    return templates.TemplateResponse(request, "dash/session_analysis.html", {
        "user": user, "active": "session_analysis", "sessions": sessions,
        "movers": movers, "exchanges": exchange_states(db, now),
        "calendar_loaded": db.query(EconomicEvent).count(), "now": now,
    })


@router.get("/funnel")
def decision_funnel(request: Request, db: Session = Depends(get_db),
                    user: User = Depends(current_user)):
    """Which gate kills the trades? Live planner funnel (this moment, 8
    markets) + 7-day brain rejection breakdown with reason codes."""
    from collections import Counter

    from app.models.trading import DecisionEvent
    from app.routers.planner import build_plan

    now = utcnow()
    plans = [build_plan(db, s, now, user_id=user.id) for s in CORE_UNIVERSE]
    live = Counter(plan_code(p) for p in plans)
    order = ["DATA_STALE", "NEWS_HIGH", "BIAS_CONFLICT", "BRAIN_REJECTED",
             "PLAN_EXPIRED", "NO_CONFIRMED_PLAN", "NO_SETUP", "OTHER", "READY"]
    live_rows = [{"code": c, "n": live.get(c, 0)} for c in order if live.get(c, 0)]

    week = now - timedelta(days=7)
    events = (db.query(DecisionEvent)
              .filter(DecisionEvent.created_at >= week).all())
    total = len(events)
    approved = sum(1 for e in events if e.status in ("approved", "accepted", "executed"))
    rejected = [e for e in events if e.status in
                ("rejected", "blocked", "filtered", "skipped")]
    codes = Counter(brain_bucket(e) for e in rejected)
    # v3.16: OTHER is a MEASUREMENT HOLE, not a category. When it dominates
    # (67 of 79 in the field), the bucket map is blind and the page must say
    # what it failed to read — the raw texts, counted — so the map can be
    # extended from evidence instead of guesswork.
    other_raw = Counter()
    for e in rejected:
        if brain_bucket(e) == "OTHER":
            txt = (e.reason or "").strip() or "(empty reason field)"
            other_raw[txt[:110]] += 1
    from app.services.gate_audit import gate_stats

    return templates.TemplateResponse(request, "dash/funnel.html", {
        "user": user, "active": "funnel", "live_rows": live_rows, "plans": plans,
        "total": total, "approved": approved, "rejected_n": len(rejected),
        "codes": codes.most_common(), "plan_code": plan_code,
        "other_raw": other_raw.most_common(8), "other_n": sum(other_raw.values()),
        "explain": CODE_EXPLANATIONS, "audit": gate_stats(db, days=7),
        "now": now,
    })
