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
from app.templating import templates

router = APIRouter(tags=["session"])


def _rnd(x: float, ref: float) -> float:
    digits = 2 if ref < 100 else 1 if ref < 5000 else 0
    return round(x, digits)


def build_session_view(db: Session, symbol: str) -> dict:
    """Computed facts + phrased scenarios for one market. Numbers first."""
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
            "high": _rnd(s_high, last), "low": _rnd(s_low, last),
            "vwap_side": ("above" if snap.get("vwap_dist_atr") is not None and last >= (s_open or last)
                          else "below") if today else None,
            "range_used_pct": round((s_high - s_low) / atr / 6 * 100) if atr else None,
        }
    recent_high = _rnd(max(c.high for c in rows[-40:]), last)
    recent_low = _rnd(min(c.low for c in rows[-40:]), last)
    view["levels"] = {"recent_high": recent_high, "recent_low": recent_low,
                      "last": _rnd(last, last),
                      "atr": round(atr, 4) if atr else None}

    # Scenarios ONLY from fresh data + computed levels (Freshness Law).
    if snap.get("candle_fresh") and atr:
        up1, up2 = recent_high, _rnd(recent_high + atr, last)
        dn1, dn2 = recent_low, _rnd(recent_low - atr, last)
        struct = snap.get("structure") or "MIXED"
        view["scenarios"] = {
            "bull": f"Holding above {dn1} keeps the upside path open toward {up1}; "
                    f"acceptance above {up1} extends the move toward {up2}.",
            "range": f"Between {dn1} and {up1} expect rotation; mean-reversion "
                     f"behaviour dominates while neither level breaks.",
            "bear": f"Losing {dn1} weakens the structure and opens {dn2}; "
                    f"reclaiming it quickly would neutralise the break.",
            "context": f"structure {struct}; ~{view['levels']['atr']} ATR per move",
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
    return templates.TemplateResponse(request, "dash/session_center.html", {
        "user": user, "active": "session", "views": views, "ranked": ranked,
        "best": [v for v in ranked[:3] if v["tradeability"] and v["tradeability"] >= 50],
        "avoid": [v for v in ranked[-3:] if v["tradeability"] is not None and v["tradeability"] < 40],
        "events": events, "calendar_loaded": calendar_loaded, "session": sess,
        "next_session": nxt, "next_min": nxt_min, "states": states,
        "brief": brief, "now": now,
    })


# --- Session Analysis + Decision Funnel (P1 close-out) ----------------------

SESSION_WINDOWS = [("ASIA", 0, 7), ("LONDON", 7, 13), ("NEW YORK", 13, 21)]

PLAN_CODES = [("stale market data", "DATA_STALE"), ("high-impact news", "NEWS_HIGH"),
              ("EXPIRED", "PLAN_EXPIRED"), ("conflict:", "BIAS_CONFLICT"),
              ("brain rejected", "BRAIN_REJECTED"), ("no confirmed brain entry", "NO_CONFIRMED_PLAN"),
              ("no setup", "NO_SETUP")]
BRAIN_CODES = [("news", "NEWS_GATE"), ("structure", "STRUCTURE_GATE"), ("location", "STRUCTURE_GATE"),
               ("risk", "RISK_GATE"), ("margin", "RISK_GATE"), ("council", "COUNCIL_THRESHOLD"),
               ("vote", "COUNCIL_THRESHOLD"), ("threshold", "COUNCIL_THRESHOLD"),
               ("session", "SESSION_GATE"), ("spread", "SPREAD_GATE"), ("quota", "RISK_GATE")]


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
    sessions = []
    for name, h0, h1 in SESSION_WINDOWS:
        evs = (db.query(EconomicEvent)
               .filter(EconomicEvent.event_time >= day0 + timedelta(hours=h0),
                       EconomicEvent.event_time < day0 + timedelta(hours=h1))
               .order_by(EconomicEvent.event_time).all())
        bucket = [s for s in decided if session_of(s.created_at) == name]
        wins = sum(1 for s in bucket if s.outcome == "win")
        n = len(bucket)
        sessions.append({
            "name": name, "events": evs,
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
    plans = [build_plan(db, s, now) for s in CORE_UNIVERSE]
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
    codes = Counter(brain_code(e.reason) for e in rejected)
    return templates.TemplateResponse(request, "dash/funnel.html", {
        "user": user, "active": "funnel", "live_rows": live_rows, "plans": plans,
        "total": total, "approved": approved, "rejected_n": len(rejected),
        "codes": codes.most_common(), "plan_code": plan_code, "now": now,
    })
