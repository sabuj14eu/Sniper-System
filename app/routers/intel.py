"""P1 Intelligence — Session Playbook, Transition Analysis, Performance
Matrix, Event Impact Matrix (v2.5).

CONSTITUTIONAL RULE: every number on these pages comes from the SAME
validated truth layer as Session Command / Planner / Funnel — stored
closed candles, the freshness-gated snapshot, the live calendar and real
closed trades. Nothing here invents market expectations; historical
characteristics are computed from stored candles, sample sizes are always
shown, and stale/empty data renders as an honest note, never as a claim.
"""
from __future__ import annotations

import logging
from collections import defaultdict
from datetime import timedelta, timezone

from fastapi import APIRouter, Depends, Form, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import admin_user, current_user
from app.models.trading import Candle, EconomicEvent, Trade
from app.models.user import User, utcnow
from app.routers.scanner_page import CORE_UNIVERSE
from app.routers.session_center import build_session_view, session_windows
from app.services.market_time import aware, closed_only, current_session, market_status, session_of
from app.services.stats import fmt_edge, sample_verdict, trade_stats
from app.templating import templates

router = APIRouter(tags=["intel"])
log = logging.getLogger("brotherbot.intel")


def brain_liveness(db: Session) -> dict:
    """v4.9: is the council actually voting? A budget-paused council makes
    no signals, which looks exactly like a calm market unless we say so."""
    from app.services.brain_status import latest_status

    return latest_status(db)


def _ai_budget(db: Session) -> dict:
    """v4.5: what THIS platform spent on AI in the last 7 days, and how
    much of the weekly cap remains. Never the provider's total — only our
    own metered share, which is the number this repo can prove."""
    from app.services.ai_ledger import budget_state

    return budget_state(db)


CHARACTER_LOOKBACK_D = 10  # weekdays of stored candles behind "typical range"


def _day_candles(db: Session, symbol: str, since_days: int) -> list:
    day0 = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    rows = (db.query(Candle)
            .filter(Candle.symbol == symbol, Candle.tf == "15m",
                    Candle.ts >= day0 - timedelta(days=since_days))
            .order_by(Candle.ts.asc()).all())
    return closed_only(rows, "15m")


def session_character(db: Session, symbols: list[str]) -> dict:
    """Typical per-session range % per symbol, computed from the last
    CHARACTER_LOOKBACK_D days of stored 15m candles. Computed history,
    never an invented 'expectation'; n (session-days) is always carried."""
    out: dict[str, dict] = {name: {} for name, _, _ in session_windows()}
    for sym in symbols:
        rows = _day_candles(db, sym, CHARACTER_LOOKBACK_D + 1)
        buckets: dict[tuple, list] = defaultdict(list)
        wins_by_day: dict = {}
        for c in rows:
            ts = aware(c.ts)
            if ts.weekday() >= 5:
                continue
            wins = wins_by_day.get(ts.date()) or wins_by_day.setdefault(ts.date(), session_windows(ts))
            for name, h0, h1 in wins:                    # v5.101 — that day's exchange-clock hours
                if h0 <= ts.hour < h1:
                    buckets[(name, ts.date())].append(c)
                    break
        per_session: dict[str, list[float]] = defaultdict(list)
        for (name, _day), cs in buckets.items():
            lo, hi = min(c.low for c in cs), max(c.high for c in cs)
            if lo > 0:
                per_session[name].append((hi - lo) / lo * 100)
        for name, ranges in per_session.items():
            out[name][sym] = {"avg_range_pct": round(sum(ranges) / len(ranges), 2),
                              "n_days": len(ranges)}
    return out


def _norm_session(t: Trade) -> str:
    s = (t.session or "").lower().replace(" ", "")
    if s in ("asia",):
        return "ASIA"
    if s in ("london",):
        return "LONDON"
    if s in ("newyork", "ny"):
        return "NEW YORK"
    return session_of(t.open_time)  # deterministic fallback from open time


def build_transition(db: Session, symbol: str, prev_win: tuple, new_win: tuple) -> dict | None:
    """Facts of one session hand-over TODAY for one market — computed from
    stored closed candles only. None when the data doesn't exist yet."""
    name_p, p0, p1 = prev_win
    name_n, n0, _ = new_win
    now = utcnow()
    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if now.hour < n0:          # the new session hasn't opened yet today
        return None
    rows = _day_candles(db, symbol, 0)
    prev = [c for c in rows if p0 <= aware(c.ts).hour < p1]
    first_hour = [c for c in rows if n0 <= aware(c.ts).hour < n0 + 1]
    if not prev or not first_hour:
        return None
    p_open, p_close = prev[0].open, prev[-1].close
    p_high, p_low = max(c.high for c in prev), min(c.low for c in prev)
    move_pct = round((p_close - p_open) / p_open * 100, 2) if p_open else None
    f_close = first_hour[-1].close
    behavior = ("ACCEPTING prev range" if p_low <= f_close <= p_high
                else "BREAKING ABOVE prev high" if f_close > p_high
                else "BREAKING BELOW prev low")
    prev_hours = max((p1 - p0), 1)
    prev_hr_range = (p_high - p_low) / prev_hours
    f_range = max(c.high for c in first_hour) - min(c.low for c in first_hour)
    vol_ratio = round(f_range / prev_hr_range, 2) if prev_hr_range > 0 else None
    events = (db.query(EconomicEvent)
              .filter(EconomicEvent.event_time >= day0 + timedelta(hours=n0 - 1),
                      EconomicEvent.event_time < day0 + timedelta(hours=n0 + 1)).all())
    return {"symbol": symbol, "from": name_p, "to": name_n,
            "prev_high": p_high, "prev_low": p_low, "prev_move_pct": move_pct,
            "behavior": behavior, "vol_ratio": vol_ratio,
            "events": [e for e in events if symbol in (e.affected_symbols or [])]}


@router.get("/playbook")
def playbook(request: Request, db: Session = Depends(get_db),
             user: User = Depends(current_user)):
    """Deterministic Session Playbook: per session — live state, scheduled
    events, computed movers/volatility, READY setups, historical edge and
    warnings. Historical behavior and today's live facts are labelled apart."""
    from app.routers.planner import GRADE_ORDER, build_plan, build_session_call
    from app.services.exchange_clock import exchange_states

    now = utcnow()
    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
    sess = current_session(now)
    views = {v["symbol"]: v for v in (build_session_view(db, s) for s in CORE_UNIVERSE)}
    character = session_character(db, CORE_UNIVERSE)
    plans = [build_plan(db, s, now, user_id=user.id) for s in CORE_UNIVERSE]
    ready = sorted([p for p in plans if p["status"] == "READY"],
                   key=lambda p: (GRADE_ORDER.get(p.get("grade") or "", 9),
                                  -(p.get("score") or 0)))
    closed_trades = (db.query(Trade)
                     .filter(Trade.user_id == user.id, Trade.status == "closed").all())
    stale_syms = [s for s, v in views.items() if not v["snap"].get("candle_fresh")]

    sessions = []
    day_windows = session_windows(day0)
    for win in day_windows:
        name, h0, h1 = win
        evs = (db.query(EconomicEvent)
               .filter(EconomicEvent.event_time >= day0 + timedelta(hours=h0),
                       EconomicEvent.event_time < day0 + timedelta(hours=h1))
               .order_by(EconomicEvent.event_time).all())
        high_evs = [e for e in evs if e.impact == "high"]
        edge = trade_stats([t for t in closed_trades if _norm_session(t) == name])
        # Warnings: live facts only — never an invented market opinion.
        warnings = []
        if high_evs:
            warnings.append(f"{len(high_evs)} HIGH-impact event(s) in this window — expect spread/volatility spikes")
        if db.query(EconomicEvent).count() == 0:
            warnings.append("Calendar feed EMPTY — news risk UNKNOWN, verify manually")
        if name == sess and stale_syms:
            warnings.append(f"stale market data: {', '.join(stale_syms)} — no scenarios for these")
        if now.weekday() >= 5:
            warnings.append("weekend — non-crypto markets closed")
        # Typical range = computed history, top-3 movers of this session.
        char = sorted(character[name].items(),
                      key=lambda kv: -kv[1]["avg_range_pct"])[:3]
        sessions.append({
            "name": name, "active": name == sess, "events": evs,
            "high_events": high_evs, "edge": edge, "edge_line": fmt_edge(edge),
            "character": char, "warnings": warnings,
        })

    # Transitions that already happened today, most liquid markets first.
    transitions = []
    for prev_win, new_win in zip(day_windows, day_windows[1:]):
        rows = [t for s in CORE_UNIVERSE if (t := build_transition(db, s, prev_win, new_win))]
        if rows:
            transitions.append({"from": prev_win[0], "to": new_win[0], "rows": rows})

    from app.routers.planner import _ai_round

    return templates.TemplateResponse(request, "dash/playbook.html", {
        "user": user, "active": "playbook", "sessions": sessions,
        "transitions": transitions, "session": sess,
        "ready": ready[:3], "call": build_session_call(plans, ready, sess),
        "ai_round": _ai_round(db),
        "exchanges": exchange_states(db, now),
        "lookback_d": CHARACTER_LOOKBACK_D, "now": now,
    })


@router.get("/matrix")
def performance_matrix(request: Request, db: Session = Depends(get_db),
                       user: User = Depends(current_user)):
    """ASSET × SESSION matrix of YOUR closed trades — full honest stats per
    cell (WR+CI, PF, expectancy, avg win/loss, net, n) with Evidence-Law
    labels. A cell is never called 'good' from a tiny sample."""
    closed = (db.query(Trade)
              .filter(Trade.user_id == user.id, Trade.status == "closed").all())
    names = [w[0] for w in session_windows()]
    by_symbol: dict[str, list] = defaultdict(list)
    for t in closed:
        by_symbol[t.symbol].append(t)
    rows = []
    for sym in sorted(by_symbol, key=lambda s: -len(by_symbol[s])):
        cells = {}
        for name in names:
            cells[name] = trade_stats([t for t in by_symbol[sym]
                                       if _norm_session(t) == name])
        cells["TOTAL"] = trade_stats(by_symbol[sym])
        rows.append({"symbol": sym, "cells": cells})
    totals = {name: trade_stats([t for t in closed if _norm_session(t) == name])
              for name in names}
    totals["TOTAL"] = trade_stats(closed)
    import math

    return templates.TemplateResponse(request, "dash/matrix.html", {
        "user": user, "active": "matrix", "rows": rows, "names": names,
        "totals": totals, "n_closed": len(closed), "inf": math.inf,
        "now": utcnow(),
    })


# --- Event Impact Matrix ----------------------------------------------------

EVENT_WINDOW_BARS = 4          # 4×15m = 1h before / after the event
MAX_PAST_EVENTS = 200


def _family(title: str) -> str:
    """Deterministic event family: lowercase, digits stripped — so 'CPI y/y
    3.2%' and 'CPI y/y 2.9%' aggregate together. No model guessing."""
    return " ".join("".join(ch for ch in (title or "").lower()
                            if not ch.isdigit() and ch not in "%().,:").split())


def event_impact(db: Session) -> list[dict]:
    """Historical Event × Asset impact, computed strictly from stored
    closed candles around PAST events (uses the deterministic news→asset
    mapping). Tiny history renders as LOW SAMPLE / INSUFFICIENT — the
    matrix earns confidence only as the live feed accumulates."""
    now = utcnow()
    past = (db.query(EconomicEvent)
            .filter(EconomicEvent.event_time < now)
            .order_by(EconomicEvent.event_time.desc())
            .limit(MAX_PAST_EVENTS).all())
    samples: dict[tuple, list[dict]] = defaultdict(list)
    impacts: dict[tuple, str] = {}
    for e in past:
        for sym in (e.affected_symbols or []):
            ts = aware(e.event_time)
            rows = (db.query(Candle)
                    .filter(Candle.symbol == sym, Candle.tf == "15m",
                            Candle.ts >= ts - timedelta(minutes=15 * (EVENT_WINDOW_BARS + 1)),
                            Candle.ts <= ts + timedelta(minutes=15 * (EVENT_WINDOW_BARS + 1)))
                    .order_by(Candle.ts.asc()).all())
            rows = closed_only(rows, "15m")
            pre = [c for c in rows if aware(c.ts) < ts][-EVENT_WINDOW_BARS:]
            post = [c for c in rows if aware(c.ts) >= ts][:EVENT_WINDOW_BARS]
            if len(pre) < EVENT_WINDOW_BARS or len(post) < EVENT_WINDOW_BARS:
                continue  # no candle coverage -> no claim
            base = pre[-1].close
            move = (post[-1].close - base) / base * 100 if base else None
            pre_rng = sum(c.high - c.low for c in pre) / len(pre)
            post_rng = sum(c.high - c.low for c in post) / len(post)
            key = (_family(e.title), sym)
            impacts[key] = e.impact
            samples[key].append({
                "move_pct": move,
                "vol_ratio": post_rng / pre_rng if pre_rng > 0 else None,
            })
    out = []
    for (family, sym), obs in samples.items():
        moves = [o["move_pct"] for o in obs if o["move_pct"] is not None]
        vols = [o["vol_ratio"] for o in obs if o["vol_ratio"] is not None]
        n = len(obs)
        out.append({
            "family": family, "symbol": sym, "impact": impacts.get((family, sym)),
            "n": n, "verdict": sample_verdict(n),
            "avg_abs_move": round(sum(abs(m) for m in moves) / len(moves), 3) if moves else None,
            "avg_move": round(sum(moves) / len(moves), 3) if moves else None,
            "avg_vol_ratio": round(sum(vols) / len(vols), 2) if vols else None,
        })
    out.sort(key=lambda r: (-r["n"], -(r["avg_abs_move"] or 0)))
    return out


@router.get("/event-impact")
def event_impact_page(request: Request, db: Session = Depends(get_db),
                      user: User = Depends(current_user)):
    rows = event_impact(db)
    n_past = (db.query(EconomicEvent)
              .filter(EconomicEvent.event_time < utcnow()).count())
    return templates.TemplateResponse(request, "dash/event_impact.html", {
        "user": user, "active": "event_impact", "rows": rows,
        "n_past": n_past, "window_bars": EVENT_WINDOW_BARS, "now": utcnow(),
    })


# --- P2: Grade Calibration --------------------------------------------------


@router.get("/grades")
def grade_calibration(request: Request, db: Session = Depends(get_db),
                      user: User = Depends(current_user)):
    """Does A+ > A > B actually hold in realized performance? Grades are
    compared only through real linked trades + decided signal outcomes,
    with CI overlap logic — never manually forced calibration."""
    from app.models.trading import Signal
    from app.services.stats import fmt_edge, sample_verdict, wilson_ci

    # v3.0.1: count canonical OPPORTUNITIES, not raw rows — v18+v7
    # responses to one Pine signal must not double a grade's sample.
    from app.services.opportunity import group_signals

    opps = group_signals(db.query(Signal).all())
    by_grade: dict[str, dict] = {}
    for o in opps:
        grade = next((m.grade for m in o["members"] if m.grade), "")
        if not grade:
            continue
        g = by_grade.setdefault(grade, {"signals": 0, "decided": 0, "wins": 0,
                                        "trades": []})
        g["signals"] += 1
        outcome = next((m.outcome for m in o["members"]
                        if m.outcome in ("win", "loss")), "")
        if outcome:
            g["decided"] += 1
            g["wins"] += 1 if outcome == "win" else 0
    linked = (db.query(Trade, Signal).join(Signal, Trade.signal_id == Signal.id)
              .filter(Trade.status == "closed", Signal.grade != "").all())
    for t, s in linked:
        if s.grade in by_grade:
            by_grade[s.grade]["trades"].append(t)
    rows = []
    for grade in sorted(by_grade, key=lambda g: ("A+", "A", "B", "C").index(g)
                        if g in ("A+", "A", "B", "C") else 9):
        g = by_grade[grade]
        ts = trade_stats(g["trades"])
        rows.append({
            "grade": grade, "signals": g["signals"], "decided": g["decided"],
            "sig_wr": round(g["wins"] / g["decided"] * 100, 1) if g["decided"] else None,
            "sig_ci": wilson_ci(g["wins"], g["decided"]),
            "sig_verdict": sample_verdict(g["decided"]),
            "tstats": ts, "edge_line": fmt_edge(ts),
        })
    # Honest ordering check: only claim separation when CIs do not overlap.
    verdict = "INSUFFICIENT DATA — no grade has enough decided outcomes to compare"
    graded = [r for r in rows if r["sig_ci"] and r["decided"] >= 20]
    if len(graded) >= 2:
        a, b = graded[0], graded[1]
        if a["sig_ci"][0] > b["sig_ci"][1]:
            verdict = f"{a['grade']} outperforms {b['grade']} (non-overlapping 95% CIs)"
        elif b["sig_ci"][0] > a["sig_ci"][1]:
            verdict = (f"⚠ {b['grade']} outperforms {a['grade']} — the grade ladder "
                       "does NOT hold on current evidence")
        else:
            verdict = (f"{a['grade']} and {b['grade']} are statistically "
                       "indistinguishable on current sample (overlapping CIs)")
    return templates.TemplateResponse(request, "dash/grades.html", {
        "user": user, "active": "grades", "rows": rows, "verdict": verdict,
        "now": utcnow(),
    })


# --- P2: AI Comparison Lab --------------------------------------------------


@router.get("/research-test")
def research_test(request: Request, db: Session = Depends(get_db),
                  user: User = Depends(current_user)):
    from app.config import get_settings
    from app.models.trading import DecisionRecord
    from app.services.ai_analyst import MIN_COMPARABLE_N, evaluate_records, head_to_head

    evaluate_records(db)   # fixed-rule scoring of matured rounds, idempotent
    records = (db.query(DecisionRecord)
               .order_by(DecisionRecord.created_at.desc()).limit(200).all())
    return templates.TemplateResponse(request, "dash/research_test.html", {
        "user": user, "active": "research_test", "records": records[:30],
        "h2h": head_to_head(records), "symbols": CORE_UNIVERSE,
        "ai_configured": bool(get_settings().ai_api_key),
        "min_n": MIN_COMPARABLE_N, "now": utcnow(),
        "spend": _ai_budget(db),
    })


@router.post("/research-test/run")
def research_test_run(request: Request, symbol: str = Form("GOLD"),
                      db: Session = Depends(get_db),
                      user: User = Depends(current_user)):
    """One blind round for one asset. AI sees Snapshot A only; Bot call is
    recorded beside it; both immutable. Research only — nothing executes."""
    from fastapi.responses import RedirectResponse

    from app.services.ai_analyst import run_round

    if symbol.upper() in CORE_UNIVERSE:
        run_round(db, symbol.upper())
    return RedirectResponse("/research-test", status_code=303)


# --- P2: AI Research Analyst ------------------------------------------------


@router.get("/analyst")
def analyst(request: Request, db: Session = Depends(get_db),
            user: User = Depends(current_user)):
    """Research-only AI page over the verified P1/P2 evidence bundle. The
    bundle is shown verbatim; the AI lane summarizes it (grounding-checked)
    or honestly reports NOT CONFIGURED. AI adds phrasing, never facts."""
    import json as _json
    import re as _re

    from app.config import get_settings
    from app.models.trading import DecisionRecord
    from app.services.ai_analyst import analyst_narrative, ground_check
    from app.services.freshness import news_status
    from app.services.stats import fmt_edge

    closed = (db.query(Trade)
              .filter(Trade.user_id == user.id, Trade.status == "closed").all())
    session_edges = {name: fmt_edge(trade_stats(
        [t for t in closed if _norm_session(t) == name]))
        for name in [w[0] for w in session_windows()]}
    ev_rows = event_impact(db)[:8]
    n_records = db.query(DecisionRecord).count()
    bundle = {
        "generated": utcnow().isoformat(),
        "session_edges (closed trades)": session_edges,
        "event_impact_top": [{k: r[k] for k in ("family", "symbol", "n",
                                                "avg_abs_move", "verdict")}
                             for r in ev_rows],
        "news_freshness": news_status(db).as_dict(),
        "ai_experiment_rounds": n_records,
        "note": "all values computed from stored truth; samples labelled",
    }
    ai_summary, grounding = None, None
    if get_settings().ai_api_key:
        # Isolated like every AI lane: any failure leaves the verified
        # bundle untouched and simply shows no narrative.
        try:
            raw = analyst_narrative(bundle)
            m = _re.search(r"\{.*\}", raw, _re.DOTALL)
            facts = _json.loads(m.group(0)).get("facts", []) if m else []
            ai_summary = raw[:m.start()].strip() if m else raw.strip()
            grounding = ground_check(bundle, {"status": "OK", "facts": facts,
                                              "rationale": ai_summary})
        except Exception as exc:
            ai_summary, grounding = None, {"checked": False,
                                           "note": f"AI lane error: {str(exc)[:120]}"}
    return templates.TemplateResponse(request, "dash/analyst.html", {
        "user": user, "active": "analyst", "bundle": bundle,
        "bundle_json": _json.dumps(bundle, indent=2, default=str),
        "ai_summary": ai_summary, "grounding": grounding,
        "ai_configured": bool(get_settings().ai_api_key), "now": utcnow(),
    })


# --- P2: Cross-asset correlation -------------------------------------------

CORR_SYMBOLS = ["GOLD", "SILVER", "US100", "US30", "EURUSD", "USDJPY",
                "BTC", "ETH", "DXY", "OIL"]
CORR_LOOKBACKS = {"5d": 5, "20d": 20}


def _returns(db: Session, symbol: str, days: int) -> dict:
    rows = _day_candles(db, symbol, days)
    out = {}
    for a, b in zip(rows, rows[1:]):
        if a.close:
            out[aware(b.ts)] = (b.close - a.close) / a.close
    return out


def _pearson(xs: list[float], ys: list[float]) -> float | None:
    n = len(xs)
    if n < 30:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    vx = sum((x - mx) ** 2 for x in xs)
    vy = sum((y - my) ** 2 for y in ys)
    if vx <= 0 or vy <= 0:
        return None
    return round(cov / (vx * vy) ** 0.5, 2)


@router.get("/correlation")
def correlation(request: Request, db: Session = Depends(get_db),
                user: User = Depends(current_user)):
    """Rolling cross-asset correlation from stored 15m closes — research
    context only, never a trade input. correlation ≠ causation; every cell
    carries its sample size, and thin data renders as '—'."""
    series = {d: {s: _returns(db, s, days) for s in CORR_SYMBOLS}
              for d, days in CORR_LOOKBACKS.items()}
    tracked = [s for s in CORR_SYMBOLS if len(series["20d"][s]) >= 30]
    matrices, samples = {}, {}
    for label in CORR_LOOKBACKS:
        mat = {}
        for i, a in enumerate(tracked):
            for b in tracked[i + 1:]:
                sa, sb = series[label][a], series[label][b]
                common = sorted(set(sa) & set(sb))
                mat[(a, b)] = _pearson([sa[t] for t in common],
                                       [sb[t] for t in common])
                samples[(label, a, b)] = len(common)
        matrices[label] = mat
    # Divergence: pairs whose 5d correlation moved most vs their 20d norm.
    moves = []
    for pair, c5 in matrices.get("5d", {}).items():
        c20 = matrices.get("20d", {}).get(pair)
        if c5 is not None and c20 is not None:
            moves.append({"pair": pair, "c5": c5, "c20": c20,
                          "shift": round(c5 - c20, 2),
                          "n5": samples.get(("5d", *pair)),
                          "n20": samples.get(("20d", *pair))})
    moves.sort(key=lambda m: -abs(m["shift"]))
    return templates.TemplateResponse(request, "dash/correlation.html", {
        "user": user, "active": "correlation", "tracked": tracked,
        "matrices": matrices, "samples": samples, "moves": moves[:8],
        "missing": [s for s in CORR_SYMBOLS if s not in tracked],
        "now": utcnow(),
    })


# --- v3.0: Three-Lane Trade Command ----------------------------------------


@router.get("/three-lane")
def three_lane(request: Request, db: Session = Depends(get_db),
               user: User = Depends(current_user)):
    """🎯 Pine vs Autonomous Bot vs AI — three independent sources over ONE
    DecisionSnapshot per asset, competing with evidence. Research/command
    page: Pine production stays unchanged, the Autonomous Bot is paper-
    only, the AI never executes; the user places every order in MT5."""
    from app.models.trading import DecisionRecord, MT5Account
    from app.routers.planner import _ai_round
    from app.services.ai_analyst import evaluate_records, head_to_head
    from app.services.autonomous import ENGINE_VERSION, autonomous_candidate
    from app.services.decision_snapshot import build_decision_snapshot

    now = utcnow()
    evaluate_records(db)

    # ONE snapshot per asset feeds BOTH live lanes (§3: same frozen truth).
    snapshots = {s: build_decision_snapshot(db, s, user_id=user.id)
                 for s in CORE_UNIVERSE}

    # 🟦 PINE: every currently valid pending-order candidate — no cap, no
    # invention. The decision section IS planner.build_plan verbatim.
    pine = []
    for s, ds in snapshots.items():
        d = ds["decision"]
        if d.get("entry") and d.get("sl") and d.get("tp1"):
            pine.append({"symbol": s, **d, "fingerprint": ds["fingerprint"],
                         "freshness": {k: ds["freshness"][k]["state"]
                                       for k in ds["freshness"]},
                         "news": ds["news"]["risk"],
                         "structure": ds["market"].get("structure")})
    pine.sort(key=lambda p: (p.get("status") != "READY", -(p.get("score") or 0)))

    # v3.9: a brain signal that did NOT become a candidate must still be
    # visible with the gate that stopped it. Silence here read as "the
    # brain sent nothing" while the user was holding the Telegram alert in
    # his hand. Never manufactured, never hidden — the plan stays blocked.
    pine_blocked = []
    for s, ds in snapshots.items():
        plan = ds.get("_plan") or {}
        sig, d = plan.get("signal"), ds["decision"]
        if sig is None or (d.get("entry") and d.get("sl") and d.get("tp1")):
            continue
        fb = next((g for g in (plan.get("gates") or []) if g.get("first_block")), None)
        pine_blocked.append({
            "symbol": s, "direction": sig.direction, "grade": sig.grade or "—",
            "system": sig.system, "sig_status": sig.status,
            "entry": sig.entry, "sl": sig.sl, "tp1": sig.tp1,
            "age_min": (int((now - aware(sig.created_at)).total_seconds() // 60)
                        if sig.created_at else None),
            "gate": fb["gate"] if fb else "—",
            "detail": ((fb["detail"] if fb else plan.get("reason")) or "")[:110],
            "plan_status": d.get("status")})
    pine_blocked.sort(key=lambda r: (r["age_min"] is None, r["age_min"] or 0))

    # 🟩 AUTONOMOUS BOT: independent candidates, ranked, never capped.
    auto_all = [autonomous_candidate(ds) for ds in snapshots.values()]
    auto = sorted([a for a in auto_all if a.get("decision") in ("BUY", "SELL")],
                  key=lambda a: -(a.get("score") or 0))
    auto_waits = [a for a in auto_all if a.get("decision") == "WAIT"]

    # 🟨 AI: latest recorded blind rounds of the current session (stored
    # research truth — never a live opinion invented at page load).
    ai_rounds = (db.query(DecisionRecord)
                 .order_by(DecisionRecord.created_at.desc()).limit(8).all())
    seen_sym, ai_lane = set(), []
    for r in ai_rounds:
        if r.symbol not in seen_sym:
            seen_sym.add(r.symbol)
            ai_lane.append(r)

    # 📌 LIVE PENDING ORDERS — MT5 heartbeat truth, with source matching
    # (symbol + direction + entry within 0.1%: attribution, not invention).
    accounts = db.query(MT5Account).filter_by(user_id=user.id).all()
    acc_ids = [a.id for a in accounts]
    mt5_pending = (db.query(Trade)
                   .filter(Trade.account_id.in_(acc_ids),
                           Trade.status.in_(("pending", "open")))
                   .order_by(Trade.open_time.desc()).all()) if acc_ids else []

    def _matches(t, entry, direction):
        try:
            return (t.direction == direction and entry
                    and abs(t.entry_price - entry) <= abs(entry) * 0.001)
        except TypeError:
            return False

    pending_rows = []
    for t in mt5_pending:
        sources = []
        for p in pine:
            if p["symbol"] == t.symbol and _matches(t, p.get("entry"), p.get("direction")):
                sources.append("Pine")
        for a in auto:
            if a["symbol"] == t.symbol and _matches(t, a.get("entry"), a.get("decision")):
                sources.append("Bot")
        for r in ai_lane:
            ac = r.ai_call or {}
            if r.symbol == t.symbol and _matches(t, ac.get("entry"), ac.get("decision")):
                sources.append("AI")
        pending_rows.append({"t": t, "sources": sorted(set(sources)) or ["manual/unmatched"]})

    # 🧠 Agreement table + ⚡ divergences (not voting — observation).
    agreement, divergences = [], []
    ai_by_sym = {r.symbol: (r.ai_call or {}).get("decision", "WAIT") for r in ai_lane}
    for s, ds in snapshots.items():
        p_dir = ds["decision"].get("order_type") or ("WAIT" if ds["decision"].get("status") != "READY" else "?")
        if ds["decision"].get("status") != "READY":
            p_dir = "WAIT"
        a_cand = next((a for a in auto if a["symbol"] == s), None)
        a_dir = a_cand["order_type"] if a_cand else "WAIT"
        i_dir = ai_by_sym.get(s, "—")
        agreement.append({"symbol": s, "pine": p_dir, "auto": a_dir, "ai": i_dir})
        verdicts = {("Pine", p_dir), ("Bot", a_dir), ("AI", i_dir)}
        active = [(src, v) for src, v in verdicts if v not in ("WAIT", "—")]
        quiet = [src for src, v in verdicts if v in ("WAIT", "—")]
        if active and quiet:
            divergences.append(
                f"{' + '.join(src for src, _ in active)} found "
                f"{' / '.join(f'{v} {s}' for _, v in active)} — "
                f"{' + '.join(quiet)} WAIT")

    records = (db.query(DecisionRecord)
               .order_by(DecisionRecord.created_at.desc()).limit(400).all())

    # v3.1: LIVE MARKET OPPORTUNITIES grouped BY ASSET — one table per
    # symbol with the three lanes as rows, disagreement at a glance.
    pine_by_sym = {p["symbol"]: p for p in pine}
    auto_by_sym = {a["symbol"]: a for a in auto}
    auto_hist = auto_setup_history(db)
    asset_lanes = []
    for s in CORE_UNIVERSE:
        p, a = pine_by_sym.get(s), auto_by_sym.get(s)
        i_dir = ai_by_sym.get(s, "—")
        hist_key = f"{a['structure']}-{a['decision']}" if a else None
        ai_rec = next((r for r in ai_lane if r.symbol == s), None)
        # v4.78 FRESHNESS LAW — "STALE SIGNAL is not a current
        # opportunity": the latest AI round has no age gate (it is a
        # 3x-daily paper round), so in a table titled LIVE it must carry
        # its age, and past the 12h signal lifecycle it renders EXPIRED
        # with levels as history. It also stops holding an otherwise
        # all-quiet asset on the board.
        ai_age_h = (round((utcnow() - aware(ai_rec.created_at))
                          .total_seconds() / 3600, 1) if ai_rec else None)
        ai_expired = bool(ai_age_h is not None and ai_age_h > 12)
        if p is None and a is None and (i_dir in ("—", "WAIT") or ai_expired):
            continue
        hsym = (auto_hist.get(hist_key, {}).get("by_symbol", {}).get(s)
                if hist_key else None)
        asset_lanes.append({
            "symbol": s, "pine": p, "auto": a, "ai": i_dir,
            "ai_rec": ai_rec, "ai_age_h": ai_age_h, "ai_expired": ai_expired,
            "auto_hist": auto_hist.get(hist_key) if hist_key else None,
            "hist_key": hist_key,
            "hist_sym": ({"scored": len(hsym),
                          "expectancy": round(sum(hsym) / len(hsym), 2)}
                         if hsym else None),
        })

    from app.services.evidence_integrity import round_snapshot_proof
    from app.services.live_opps import board as live_board, user_exposure

    return templates.TemplateResponse(request, "dash/three_lane.html", {
        "user": user, "active": "three_lane", "pine": pine, "auto": auto,
        # v5.82 — ⚡ LIVE OPPORTUNITIES from the SAME snapshots as the lanes
        # below (one build, one truth); the render never sends an alert.
        "live": live_board(snapshots, {r.symbol: r for r in ai_lane}, now,
                           # v5.240 (audit RM-05): the signed-in user's own accounts only
                           user_exposure(db, user.id, list(snapshots), now)),
        # v4.52 (order item 8): per-round PROOF that Pine/Bot/AI reference
        # one immutable snapshot — verified from stored JSON, not asserted.
        "snapshot_proof": round_snapshot_proof(records[:50]),
        "auto_waits": auto_waits, "ai_lane": ai_lane,
        "pine_blocked": pine_blocked,
        "asset_lanes": asset_lanes,
        "pending_rows": pending_rows, "agreement": agreement,
        "divergences": divergences, "h2h": head_to_head(records),
        "spend": _ai_budget(db), "brain": brain_liveness(db),
        "rounds": head_to_head_rounds(records),
        "triple": triple_check_rows(pine, auto, ai_by_sym),
        "engine_version": ENGINE_VERSION, "session": current_session(now),
        "snapshots_fp": {s: ds["fingerprint"] for s, ds in snapshots.items()},
        "now": now,
    })


# --- v3.1 helpers for the Three-Lane page ----------------------------------


def triple_check_rows(pine: list, auto: list, ai_by_sym: dict) -> list[dict]:
    """🏆 TRIPLE-CHECK shortlist: assets where the PRODUCTION plan is
    READY and the other lanes agree. Pine's validated levels are the ONLY
    executable numbers — Bot/AI agreement is recorded evidence for the
    human decision, never a gate and never a substitute plan."""
    rows = []
    for p in pine:
        if p.get("status") != "READY":
            continue
        direction = ("BUY" if "BUY" in (p.get("order_type") or "")
                     else "SELL" if "SELL" in (p.get("order_type") or "") else None)
        if direction is None:
            continue
        bot_c = next((a for a in auto if a["symbol"] == p["symbol"]), None)
        bot_dir = bot_c["decision"] if bot_c else "WAIT"
        ai_dir = ai_by_sym.get(p["symbol"], "—")
        agree = 1 + (bot_dir == direction) + (ai_dir == direction)
        conflict = (bot_dir in ("BUY", "SELL") and bot_dir != direction) or \
                   (ai_dir in ("BUY", "SELL") and ai_dir != direction)
        rows.append({"p": p, "direction": direction, "bot": bot_dir,
                     "ai": ai_dir, "agree": agree, "conflict": conflict,
                     "label": f"{agree}/3"})
    rows.sort(key=lambda r: (-r["agree"], r["conflict"]))
    return rows


def _lane_chip(outcome: str, r) -> str:
    if outcome in ("TP1", "TIMEOUT") and r is not None and r > 0:
        return "🟢 right"
    if outcome in ("SL", "TIMEOUT") and r is not None and r < 0:
        return "🔴 wrong"
    if outcome == "WAIT":
        return "⚪ waited"
    if outcome == "NO-FILL":
        return "⚪ no-fill"
    if outcome == "NO_DATA":
        return "⚫ no data"
    return "…"


def head_to_head_rounds(records: list, limit: int = 10) -> list[dict]:
    """🧪 Per-round scoreboard: the three generated calls, their outcomes,
    and 'correctly avoided' when a WAIT lane sat out a losing trade."""
    from app.services.ai_analyst import _lane_call

    out = []
    for r in [x for x in records if x.evaluated_at is not None][:limit]:
        lanes = {}
        losers = []
        for key, o_attr, r_attr in (("pine", "bot_outcome", "bot_r"),
                                    ("auto", "auto_outcome", "auto_r"),
                                    ("ai", "ai_outcome", "ai_r")):
            call = _lane_call(r, "bot" if key == "pine" else key)
            outcome, rr = getattr(r, o_attr), getattr(r, r_attr)
            lanes[key] = {"call": call, "outcome": outcome, "r": rr,
                          "chip": _lane_chip(outcome, rr)}
            if rr is not None and rr < 0:
                losers.append(key)
        if losers:
            for key in lanes:
                if lanes[key]["outcome"] == "WAIT":
                    lanes[key]["chip"] = "✅ correctly avoided"
        out.append({"rec": r, "lanes": lanes})
    return out


def auto_setup_history(db: Session) -> dict:
    """Historical evidence per autonomous setup class (structure ×
    direction), from evaluated auto-lane rounds — honest UNKNOWN under
    Evidence-Law sample sizes."""
    from app.models.trading import DecisionRecord
    from app.services.stats import sample_verdict

    ev = (db.query(DecisionRecord)
          .filter(DecisionRecord.evaluated_at.isnot(None)).all())
    hist: dict[str, dict] = {}
    for r in ev:
        a = r.auto_call or {}
        if a.get("decision") not in ("BUY", "SELL"):
            continue
        key = f"{a.get('structure')}-{a['decision']}"
        h = hist.setdefault(key, {"n": 0, "rs": [], "by_symbol": {}})
        h["n"] += 1
        if r.auto_r is not None:
            h["rs"].append(r.auto_r)
            # v4.78 — A SPLIT SAMPLE IS A SMALLER SAMPLE (constitution):
            # the pooled cell was rendering beside a specific symbol and
            # reading as that symbol's own history. Keep the pool (the
            # samples are tiny), but carry the per-symbol cut so the page
            # can say both numbers instead of implying one is the other.
            h["by_symbol"].setdefault(r.symbol, []).append(r.auto_r)
    for key, h in hist.items():
        scored = len(h["rs"])
        h["expectancy"] = round(sum(h["rs"]) / scored, 2) if scored else None
        h["scored"] = scored
        h["verdict"] = sample_verdict(scored)
    return hist


@router.get("/evidence")
def evidence_lab(request: Request, db: Session = Depends(get_db),
                 user: User = Depends(current_user)):
    """🧪 Evidence Lab (v5.11) — "does this rule actually work?"

    Everything that used to run on /desk, moved WHOLE. Same functions,
    same denominators, same floors: a data-path change, never a
    re-derivation. Each section is timed so a slow panel can be named
    instead of the page being called slow.

    NOT A GATE. Nothing here approves, rejects or colours a signal, and
    no engine reads this route.
    """
    from app.services.evidence_lab import LAB_TTL_S, lab_cached, lab_status

    # v5.125 — served from the snapshot; a cold read says COMPUTING instead
    # of timing out at the gateway (thirteen scans over 78k rows > 60 s).
    # v5.126 — a compute that threw says FAILED with its error, never
    # COMPUTING forever (a page that cannot be wrong is a page that lies).
    snap = lab_cached(db)
    if snap is None:
        st = lab_status()
        return templates.TemplateResponse(request, "dash/evidence.html", {
            "user": user, "active": "evidence", "now": utcnow(),
            "lab_state": "FAILED" if st["state"] == "FAILED" else "COMPUTING",
            "lab_error": st.get("error", ""), "lab_failed_ago_s": st.get("failed_ago_s"),
            "lab_ttl_s": LAB_TTL_S})
    return templates.TemplateResponse(request, "dash/evidence.html", {
        "user": user, "active": "evidence", "now": utcnow(), "lab_ttl_s": LAB_TTL_S,
        **snap})


@router.get("/news")
def news_page(request: Request, symbol: str = "",
              db: Session = Depends(get_db),
              user: User = Depends(current_user)):
    """📰 News — the geopolitical evidence page (v5.58).

    All of this used to render on the Trade Desk, which pushed levels and
    the production plan below the fold. A trading page that scrolls
    through news is a news page, so the evidence moved here in full and
    the desk kept a summary and a link.

    It is also the AUDIT SURFACE: it lists what was suppressed as well as
    what was kept. Read-only, and nothing on it can reach an executor.
    """
    from app.services.news_facts import board

    return templates.TemplateResponse(request, "dash/news.html", {
        "user": user, "active": "news",
        "news": board(db, (symbol or "").upper()),
        "now": utcnow(),
    })


@router.get("/external")
def external_page(request: Request, symbol: str = "",
                  db: Session = Depends(get_db),
                  user: User = Depends(current_user)):
    """🧭 External views — KOG and whatever follows it (v5.63).

    The data model, the horizon-relative freshness rule and the display
    were built ahead of the source (v5.63); the ingest door followed
    (v5.76, `POST /webhooks/brain/external`) and the bot box holds a
    poster for it (2026-09-24). Still open: where the publisher's views
    are read from. Nothing is posted until a real view is.

    Read-only. Nothing on it reaches an executor.
    """
    from app.services.cot import board as cot_board
    from app.services.external import board

    return templates.TemplateResponse(request, "dash/external.html", {
        "user": user, "active": "external",
        "ext": board(db, (symbol or "").upper()),
        "cot": cot_board(db, (symbol or "").upper(), utcnow()),
        "now": utcnow(), "msg": request.query_params.get("msg", ""),
    })


@router.post("/external/cot/pull")
def external_cot_pull_now(db: Session = Depends(get_db), user: User = Depends(admin_user)):
    """📊 v5.111 — pull the CFTC rows NOW, synchronously, and show the result
    on the page. The sweeper does the same every 12 h; this exists so a
    fresh deploy does not have to wait and a failure can be read at once.
    Nothing is typed by hand; the parser and store are the pull's."""
    from urllib.parse import quote

    from fastapi.responses import RedirectResponse

    from app.services.cot import pull_all

    try:
        res = pull_all(db, trigger=f"admin {user.id}")
        msg = (f"COT pull: fetched {res['raw_rows']} · matched {res['rows']} · stored {res['stored']} · duplicate {res['duplicate']}"
               + (" · failed: " + " | ".join(res["failed"]) if res["failed"] else "")
               + (" · " + " | ".join(res["notes"]) if res["notes"] else "")
               + (f" · FAULT {res['fault']}" if res.get("fault") else ""))[:900]
    except Exception as exc:                     # noqa: BLE001
        db.rollback()
        msg = f"COT pull failed to run: {type(exc).__name__}"
    return RedirectResponse(f"/external?msg={quote(msg)}", status_code=303)


@router.post("/external/cot")
def external_cot_paste(dataset: str = Form("disagg"), rows_json: str = Form(""),
                       db: Session = Depends(get_db), user: User = Depends(admin_user)):
    """📊 v5.109 — paste CFTC API rows by hand (the JSON the public API
    returns) when the app's own pull cannot reach cftc.gov. Same parser,
    same store, append-only per week; `ingest` records who typed it.
    POSITIONING DATA, never a view: nothing here reaches a plan or a gate."""
    import json
    from urllib.parse import quote

    from fastapi.responses import RedirectResponse

    from app.services.cot import DATASETS, parse_rows, store

    ds = dataset if dataset in DATASETS else "disagg"
    try:
        rows = json.loads(rows_json or "[]")
        if isinstance(rows, dict):
            rows = [rows]
        parsed, notes = parse_rows(ds, rows)
        res = store(db, parsed, ingest=f"typed by user {user.id}")
        msg = f"COT {ds}: parsed {len(parsed)} · stored {res['stored']} · duplicate {res['duplicate']}" +               (" · " + " | ".join(notes)[:300] if notes else "")
    except Exception as exc:                     # noqa: BLE001
        db.rollback()
        msg = f"COT not stored: {type(exc).__name__}"
    return RedirectResponse(f"/external?msg={quote(msg)}", status_code=303)


@router.get("/metal")
def metal_page(request: Request, symbol: str = "",
               db: Session = Depends(get_db),
               user: User = Depends(current_user)):
    """🥇 METAL ANALYSIS (v5.105) — the NRTR Gold/Silver EA's own observed
    state, displayed. ANALYSIS ONLY — NOT A TRADE SIGNAL (DEMO or LIVE is the
    EA's own `account_mode`, 5.264). The page
    reads `services/metal_analysis` and nothing else reads it: no lane,
    council, planner, slot or executor. Renders with telemetry absent
    (every row UNKNOWN) rather than inventing a value."""
    from app.services.metal_analysis import board

    return templates.TemplateResponse(request, "dash/metal.html", {
        "user": user, "active": "metal",
        "b": board(db, (symbol or "").upper(), utcnow()),
    })


@router.get("/crypto")
def crypto_page(request: Request, symbol: str = "",
                db: Session = Depends(get_db),
                user: User = Depends(current_user)):
    """🪙 CRYPTO ANALYSIS (v5.107) — the NRTR crypto EA's own observed
    state, one tab per coin that reports (BTC / ETH / LTC always, every
    altcoin that has spoken). ANALYSIS ONLY — NOT A TRADE SIGNAL; the
    account (DEMO or LIVE) is the EA's own `account_mode` (5.264).
    Reads `services/crypto_analysis` and nothing else reads it. Renders
    with telemetry absent (every row UNKNOWN) rather than inventing a
    value."""
    from app.services.crypto_analysis import board

    return templates.TemplateResponse(request, "dash/metal.html", {
        "user": user, "active": "crypto",
        "b": board(db, (symbol or "").upper(), utcnow()),
    })


@router.get("/forex")
def forex_page(request: Request, symbol: str = "",
               db: Session = Depends(get_db),
               user: User = Depends(current_user)):
    """💱 FOREX ANALYSIS (v5.115) — the NRTR forex EA's own observed
    state, one tab per pair that reports (the seven USD majors always,
    every cross or exotic that has spoken). ANALYSIS ONLY — NOT A TRADE
    SIGNAL; the account (DEMO or LIVE) is the EA's own `account_mode`
    (5.264). Reads `services/forex_analysis` and nothing else reads
    it. Renders with telemetry absent (every row UNKNOWN) rather than
    inventing a value."""
    from app.services.forex_analysis import board

    return templates.TemplateResponse(request, "dash/metal.html", {
        "user": user, "active": "forex",
        "b": board(db, (symbol or "").upper(), utcnow()),
    })



def _position_card(db, symbol):
    from app.services.position_card import card

    return card(db, symbol)

# v5.255 — THE DESK IS THREE PAGES. Which sections each one builds and draws. `full` is the page as it was
# until 5.254 (every section, one request), kept so nothing is lost and so the two can be compared.
DESK_VIEWS = {
    "first":    {"first": True,  "context": False, "evidence": False},
    "context":  {"first": False, "context": True,  "evidence": False},
    "evidence": {"first": False, "context": False, "evidence": True},
    "full":     {"first": True,  "context": True,  "evidence": True},
}
DESK_PATHS = {"first": "/desk", "context": "/desk/context", "evidence": "/desk/evidence", "full": "/desk"}


@router.get("/desk")
def trade_desk(request: Request, symbol: str = "", brief_error: str = "", view: str = "",
               db: Session = Depends(get_db),
               user: User = Depends(current_user)):
    """🎛️ Trade Desk (v5.11) — LIVE FIRST. Pick any tracked asset and get
    its nearest levels on demand: the validated production plan, the paper
    candidates, the lanes, the news regime and the management state.

    v5.11 SPLIT: this route used to run THIRTEEN historical aggregations
    on every request — contamination, funnels, the >3 ATR microscope,
    MAE/MFE, sensor populations — whether or not the reader ever scrolled
    to them. A page read while a market is moving must not summarise
    47,000 observations before it can print the price, so the research
    moved WHOLE to /evidence. Nothing was deleted and no number was
    re-derived; only the data path changed. Research/command page:
    nothing here executes, and the paper lanes are never production
    plans.

    v5.255 SPLIT (Shyam, 6 Dec 2026: "this website super slow so may be
    trade desk can splite some data to other page"). Measured on the box
    that day: /desk 23.4 s, GOLD 14.1 s, LTC 22.1 s, BTC 62.2 s — past the
    gateway's 60. The profile named no single read: about twenty-five read
    models were built for every load, most of them for the context cards
    above the lanes. This page now builds what is acted on — the price
    line, the production plan with its state, the New York lane and the
    four paper lanes — and `/desk/context` and `/desk/evidence` build the
    rest when they are opened. No section was deleted and no number is
    computed differently; `?view=full` is the old single page."""
    return _desk_page(request, db, user, symbol, "full" if view == "full" else "first", brief_error)


@router.get("/desk/context")
def trade_desk_context(request: Request, symbol: str = "", brief_error: str = "",
                       db: Session = Depends(get_db),
                       user: User = Depends(current_user)):
    """🧭 The desk's CONTEXT cards for one asset (v5.255): alignment, combined
    context, structural panel, market state, bias and next event, news, the
    fact pack, trend context, the weekly / monthly outlooks and their
    scorecard, the Daily Market Brief and the long-term position. The same
    builders and the same markup as the single page had; built only when
    this page is opened. Display only."""
    return _desk_page(request, db, user, symbol, "context", brief_error)


@router.get("/desk/evidence")
def trade_desk_evidence(request: Request, symbol: str = "",
                        db: Session = Depends(get_db),
                        user: User = Depends(current_user)):
    """🧪 The desk's EVIDENCE for one asset (v5.255): the lanes again, each
    with its decision chain, the V1-beside-V2 verdict board, the v2 lane
    rows and the compact evidence line. Paper lanes are a hypothesis
    generator, never a gate authority; nothing reads this page."""
    return _desk_page(request, db, user, symbol, "evidence")


def _desk_page(request: Request, db: Session, user: User, symbol: str, view_name: str,
               brief_error: str = ""):
    """One builder for the three desk pages and the old single page. A read model is built only when a
    section that draws it is shown; the template guards the same sections with the same flags, so a hidden
    section is neither computed nor rendered. Under `full` the calls and their order are those of 5.254."""
    from app.services.brief import last_failure as brief_last_failure
    from app.services.brief import latest as latest_brief
    from app.services.collector import current_spread as spread_now
    from app.services.desk import desk_view
    from app.services.evidence_lab import desk_summary
    from app.services.feed_diag import feed_diagnosis
    from app.services import bias_card, news_facts
    from app.services.crypto_news import CRYPTO_SYMBOLS
    from app.services.news_lens import headline_for, news_lens

    show = DESK_VIEWS[view_name]
    ctx_page, ev_page = show["context"], show["evidence"]
    heavy = ctx_page or ev_page                  # the fact pack and the combined context feed both
    symbols = _desk_symbols(db)
    if symbol:
        symbol = symbol.upper()
    if symbol not in symbols:
        symbol = "GOLD" if "GOLD" in symbols else (symbols[0] if symbols else "")
    view = desk_view(db, symbol, user_id=user.id) if symbol else None
    brief_row = latest_brief(db, symbol) if symbol and ctx_page else None
    mgmt = _desk_mgmt(db, symbol)
    trend = _desk_trend(db, symbol) if heavy else None
    # v5.25 — 📦 the Market Fact Pack: assembled from the SAME view/mgmt/
    # trend objects this page renders, then checked for contradictions.
    facts = _desk_facts(db, symbol, view, mgmt, trend) if heavy and symbol and view else None
    combined = _desk_combined(db, symbol, facts, view, user.id) if heavy and symbol else None
    panel = _desk_panel(db, symbol, view, user.id) if heavy and symbol and view else None
    if view and ev_page:
        _attach_lane_chains(db, symbol, view, combined, panel)

    return templates.TemplateResponse(request, "dash/desk.html", {
        "user": user, "active": "desk", "symbols": symbols,
        "symbol": symbol, "v": view, "now": utcnow(),
        # v5.255 — which page this is, what it draws, and where the other two are.
        "show": show, "desk_view_name": view_name, "desk_path": DESK_PATHS[view_name],
        "facts": facts,
        # v5.203 — the verdict board under the lanes: v1 beside v2 for every
        # engine and setup class, whether or not a lane holds a setup now.
        "vboard": _desk_verdict_board(db, symbol, view) if ev_page and symbol and view else None,
        # ONE cheap read model in place of thirteen aggregations.
        "ev_summary": desk_summary(db) if ev_page else None,
        "brief": brief_row,
        # v5.16 — a brief's AGE, computed here because `generated_at`
        # comes back naive from the DB and an aware/naive subtraction in
        # a template is a 500 (v5.14 shipped exactly that shape).
        "brief_age": _brief_age(brief_row),
        "mkt": market_status(symbol) if symbol else None,
        # v5.233 — the long-term position card (context, not a forecast). `card` never raises.
        "position": _position_card(db, symbol) if symbol and ctx_page else None,
        "open_symbols": [s for s in symbols if market_status(s)["open"]],
        "spread": spread_now(db, symbol) if symbol else None,
        # v5.29 (A5) — the sample history, bucketed at the sample moment.
        "spread_hist": _desk_spread_hist(db, symbol),
        "brief_error": brief_error[:300],
        "brief_last_fail": brief_last_failure() if ctx_page else None,
        # v4.34 — the NY lane belongs HERE, beside the four horizons.
        # v4.29 built it only on /chart: right engine, wrong page. The
        # desk is where the market is watched; /chart is where one
        # position is inspected.
        "mgmt": mgmt,
        # v4.60 — the budget card beside the brief, so a BUDGET_STOPPED
        # narrative comes with the reset button instead of a grep.
        "ai_budget": _desk_ai_budget(db) if ctx_page else None,
        # v4.38 — EMA200 + MTF trend, measurement only (trend-ctx-v1).
        "trend": trend,
        # v4.39 — Row 2: weekly/monthly outlook + scenario map, with
        # counted context beside it (the arithmetic, never an adjective).
        # (v5.255: the first page draws the two outlook CHIPS from it.)
        "outlook": _desk_outlook(db, symbol) if show["first"] or ctx_page else None,
        # v4.53 — expired outlooks graded against their own window's
        # closed 1d candles: a measured record, not a remembered one.
        "outlook_score": _desk_outlook_score(db, symbol) if ctx_page else None,
        "ctx_counts": _desk_ctx_counts(db, symbol) if ctx_page else None,
        # v5.16 — WHY the newest bar is old, decided against the cohort
        # of every other tracked feed instead of left as "STALE".
        "feed": feed_diagnosis(db, symbol) if symbol and (show["first"] or ctx_page) else None,
        # v5.16 — three news dimensions, each carrying its question, so
        # LOW here and HIGH there stop reading as a contradiction.
        "news_lens": news_lens(db, symbol) if symbol else None,
        # v5.49 — one headline for THIS asset, beside its name. Per-symbol by
        # construction: no fallback to a global event, because a fallback is
        # how one headline ends up printed beside all twenty markets.
        "headline": headline_for(db, symbol) if symbol and ctx_page else None,
        # v5.58 — the COMPACT contract. The desk gets counts and states
        # and no headline text: hand a page a headline and sooner or
        # later something on that page will read it, and then there are
        # two classifiers whose answers can differ.
        "news": news_facts.summary(db, symbol) if symbol and ctx_page else None,
        # v5.64 — the SYSTEM monthly lane, built HERE because context is
        # display-side only (see `_system_monthly`). Never merged with
        # the AUTHORED lane in `outlook`.
        "system_monthly": _system_monthly(db, symbol) if symbol and ctx_page else None,
        # v5.60 — the two cards, kept apart on purpose: CURRENT BIAS is
        # what the evidence supports NOW, NEXT EVENT is what is scheduled
        # and has not happened. Mixing them is how a speech due in
        # nineteen hours came to read "bias UNKNOWN".
        "bias": bias_card.current_bias(db, symbol) if symbol and ctx_page else None,
        # v5.75 — build order 1: the alignment read model, fed the SAME fact
        # pack this render already built, so two cards cannot disagree.
        "alignment": (_desk_alignment(db, symbol, facts) if symbol and ctx_page else None),
        # v5.86 — the combined market context, composed from the same rows
        "combined": combined,
        # v5.89 — the SAME structural panel component as /live, so the two pages show one set of numbers
        "panel": panel,
        "news_now": (_desk_news_now(db, symbol) if symbol and ctx_page else None),
        "market_state": (_desk_market_state(db, symbol) if symbol and ctx_page else None),
        # v5.63 — an EXTERNAL author's view, displayed as a quotation and
        # never as evidence. It reaches no engine.
        "external": None,   # v5.110 — KOG retired from the desk by explicit decision; the record stays on /external
        # v5.67 — the crypto evidence card, shown only for the assets the
        # crypto layer understands. It reads the SAME summary contract as
        # the geopolitical block: one classifier, one answer.
        "crypto_news": (news_facts.summary(db, symbol)
                        if symbol in CRYPTO_SYMBOLS and ctx_page else None),
        "next_event": bias_card.next_event(db, symbol) if symbol and ctx_page else None,
    })


def _desk_spread_hist(db: Session, symbol: str) -> dict | None:
    """FAULT-not-raise: a broken history read is a named state."""
    if not symbol:
        return None
    try:
        from app.services.spread_history import spread_history

        return spread_history(db, symbol)
    except Exception as exc:                     # noqa: BLE001
        log.exception("spread history failed for %s", symbol)
        return {"rule": "spread-history-v1", "days": 7, "state": "FAULT",
                "note": f"{type(exc).__name__}: {str(exc)[:140]}"}


from app.services.read_cache import ttl_cache as _ttl_cache  # noqa: E402 — beside its one user


@_ttl_cache(300)
def _desk_symbols(db: Session) -> list[str]:
    """The desk page's symbol list, read at most once in five minutes per
    worker (v5.206). `tracked_symbols` is one DISTINCT over the whole candle
    table — 3.0 s of every desk load on the box (2026-11-20 profile). The
    cache is HERE, on the page, and not on `tracked_symbols` itself: the
    lane recorder walks that list every sweep, and a recorder that learns
    of a new symbol five minutes late is a change to what gets recorded."""
    from app.services.desk import tracked_symbols

    return tracked_symbols(db)


def _desk_verdict_board(db: Session, symbol: str, view) -> dict:
    """FAULT-not-raise in production; strict under test. A board that cannot
    be built is a named state on the page, never a missing box."""
    from app.services.desk import VERDICT_BOARD_RULE, verdict_board
    from app.services.invariants import strict

    try:
        board = verdict_board(db, symbol, (view or {}).get("lanes"))
        # JOB 4 -- the v2 lane engines as their own rows, beside (never inside) the v1 rows. Added HERE, not in
        # verdict_board, which must not read lane_observations (lane-cells); the read is cached for 5 minutes.
        from app.services.lanes_v2 import lane_board_cached

        try:
            board["v2_lanes"] = lane_board_cached(db, symbol)
        except Exception as exc:                 # noqa: BLE001 -- a v2 fault never blanks the v1 board
            board["v2_lanes"] = {"state": "FAULT", "fault": f"{type(exc).__name__}: {str(exc)[:140]}", "rows": [],
                                 "pooled_with_v1": False, "not_migrated": False}
        return board
    except Exception as exc:                     # noqa: BLE001
        if strict():
            raise
        log.exception("verdict board failed for %s", symbol)
        return {"rule": VERDICT_BOARD_RULE, "symbol": symbol, "rows": [],
                "fault": f"{type(exc).__name__}: {str(exc)[:140]}"}


def _desk_facts(db: Session, symbol: str, view, mgmt, trend) -> dict:
    """FAULT-not-raise in production; strict under test."""
    from app.services.invariants import strict
    from app.services.market_facts import fact_pack

    try:
        return fact_pack(db, symbol, view=view, mgmt=mgmt, trend=trend,
                         user_id=None)
    except Exception as exc:                     # noqa: BLE001
        if strict():
            raise
        log.exception("fact pack failed for %s", symbol)
        return {"fault": f"{type(exc).__name__}: {str(exc)[:160]}",
                "invariants": {"state": "FAULT", "failed": [str(exc)[:160]]}}


def _brief_age(brief) -> dict:
    """How old is this brief, and is it still speaking for NOW?

    A brief is written once per asset per session block, so by design it
    spends most of its life historical — the 13:00 NEWYORK brief is
    still the newest one at 21:46. Age is therefore a normal fact about
    a brief, not a defect, and the only bug was rendering a
    written-at-13:00 state in the present tense.

    The threshold is NOT invented here. A brief stops speaking for now
    at exactly the moment the platform's own candle-freshness window
    closes (STALE_BARS × the 15m bar) — past that, the "data LIVE" the
    brief recorded can no longer be assumed to still hold, because the
    desk would not call its own candles live either. Same law, one
    number, no second truth system.
    """
    from app.services.market_time import TF_MINUTES
    from app.services.scanner import STALE_BARS

    limit = TF_MINUTES["15m"] * STALE_BARS
    base = {"age_min": None, "historical": False, "limit_min": limit}
    ts = getattr(brief, "generated_at", None)
    if ts is None:
        return base
    ts = ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
    age = int((utcnow() - ts).total_seconds() // 60)
    age = max(age, 0)
    return {**base, "age_min": age, "historical": age > limit}


def _desk_outlook(db: Session, symbol: str) -> dict:
    """Outlook board for Row 2. Renders the reason, never the absence."""
    from app.services.outlook import RULE

    if not symbol:
        return {"rule": RULE, "fault": "no symbol selected"}
    try:
        from app.services.outlook import board

        return board(db, symbol)
    except Exception as exc:                     # noqa: BLE001
        log.exception("outlook board failed for %s", symbol)
        return {"rule": RULE,
                "fault": f"could not read the outlook board: "
                         f"{type(exc).__name__}: {str(exc)[:140]}"}


def _system_monthly(db: Session, symbol: str, now=None) -> dict:
    """📅 MONTHLY OUTLOOK — SYSTEM. Deterministic, and UNKNOWN today.

    WHAT IT IS. A read model over evidence that already exists, computed
    on each request. **It writes nothing and has no table**: the System
    Outlook data model is tomorrow's architecture decision, and inventing
    one now would make that decision for it.

    WHY IT IS UNKNOWN, AND WHY THAT IS THE ANSWER RATHER THAN A GAP.
    `news_facts.VALIDATED_DIRECTIONS` is empty, so no measured
    out-of-sample relationship exists between any structure reading and a
    monthly direction. Turning "3 of 4 timeframes agree UP" into MONTHLY
    BULLISH would be exactly the inference this system refuses everywhere
    else — agreement between indicators is not evidence about an outcome
    until somebody has measured the two together.

    NO CONFIDENCE ADJECTIVE. `trend_context.context_counts` refuses HIGH/MEDIUM/
    LOW on principle — "a probability wearing an adjective" — and this
    lane inherits that refusal rather than quietly reintroducing it one
    card over. The reader gets counts they can check.

    FOUR CONCEPTS, KEPT APART:
      KNOWN      a timeframe has enough valid data to have a label
      AGREEMENT  labels independently point the same way
      VALIDATED  a measured relationship supports a direction (none)
      CONTEXT    explains the environment; DXY and US10Y live here and
                 are never the asset's direction

    NOT A TRADING INSTRUCTION, and not the production plan. It describes
    the broader evidence horizon; the plan describes the currently
    validated executable setup, and the two may legitimately disagree.

    IT LIVES IN THE ROUTER, not in `services/outlook.py`, because
    `tests/test_trend_context.py` asserts that nothing under
    app/services imports `trend_context`: "context can never quietly
    become a gate; routers (display) are the only consumers." This is
    display code and belongs on the display side of that line.
    """
    from app.services.market_time import aware
    from app.services.outlook import RULE
    from app.services.trend_context import context_counts

    now = aware(now) if now else utcnow()
    out = {
        "rule": RULE, "lane": "SYSTEM", "horizon": "monthly",
        "symbol": symbol, "as_of": now,
        "direction": "UNKNOWN",
        "reason": ("No validated monthly directional relationship is "
                   "currently established."),
        "validated": False, "validated_n": 0,
        "tf_known": 0, "tf_total": 0, "tf_agree": 0, "tf_agree_dir": "",
        "macro_known": 0, "macro_total": 0, "macro_known_legs": [],
        "news_direction": "UNKNOWN", "news_coverage": "UNKNOWN",
        "authority": ("an information display over evidence that already "
                      "exists — it is not a trade instruction, and the "
                      "validated production plan remains the only "
                      "executable decision"),
        "fault": "",
    }
    try:
        out.update({k: v for k, v in context_counts(db, symbol).items()
                    if k != "rule"})
    except Exception as exc:                     # noqa: BLE001 — state, not crash
        out["fault"] = f"context counts unavailable: {type(exc).__name__}"

    # NEWS IS CONTEXT AND STAYS CONTEXT. Its direction is read and
    # displayed; it cannot move `direction` above, which only a validated
    # relationship may set.
    try:
        from app.services.news_facts import summary as news_summary

        n = news_summary(db, symbol, now=now)
        out["news_direction"] = n["direction"]
        out["news_coverage"] = n["news_coverage"]
    except Exception:                            # noqa: BLE001
        pass

    # The validated gate, read directly so the lane cannot drift from it.
    try:
        from app.services.news_facts import VALIDATED_DIRECTIONS

        out["validated_n"] = len(VALIDATED_DIRECTIONS)
    except Exception:                            # noqa: BLE001
        pass
    return out


def _desk_ai_budget(db: Session) -> dict:
    """AI budget state for the desk (v4.60). FAULT-not-raise."""
    try:
        from app.services.ai_ledger import budget_state

        return budget_state(db)
    except Exception as exc:                     # noqa: BLE001
        log.exception("ai budget state failed")
        return {"over": False,
                "fault": f"could not read the AI budget: "
                         f"{type(exc).__name__}: {str(exc)[:140]}"}


def _desk_outlook_score(db: Session, symbol: str) -> dict:
    """Outlook scorecard (v4.53). A broken grader is a named FAULT —
    never a panel that silently vanishes."""
    from app.services.outlook import SCORE_RULE

    if not symbol:
        return {"rule": SCORE_RULE, "n": 0, "graded": [],
                "fault": "no symbol selected"}
    try:
        from app.services.outlook import scorecard

        return scorecard(db, symbol)
    except Exception as exc:                     # noqa: BLE001
        log.exception("outlook scorecard failed for %s", symbol)
        return {"rule": SCORE_RULE, "n": 0, "graded": [],
                "fault": f"could not grade expired outlooks: "
                         f"{type(exc).__name__}: {str(exc)[:140]}"}


def _desk_ctx_counts(db: Session, symbol: str) -> dict:
    """Counted context beside the outlooks. A broken counter is a named
    fault — never a silently-missing number that reads as zero."""
    if not symbol:
        return {"fault": "no symbol selected"}
    try:
        from app.services.trend_context import context_counts

        return context_counts(db, symbol)
    except Exception as exc:                     # noqa: BLE001
        log.exception("context counts failed for %s", symbol)
        return {"fault": f"could not count context: "
                         f"{type(exc).__name__}: {str(exc)[:140]}"}


def _desk_trend(db: Session, symbol: str) -> dict:
    """Trend context for the desk strip. Renders the reason, never the
    absence: no symbol and a broken read model are both named states."""
    from app.services.trend_context import RULE

    if not symbol:
        return {"rule": RULE, "tfs": [], "fault": "no symbol selected"}
    try:
        from app.services.trend_context import mtf_context

        return mtf_context(db, symbol)
    except Exception as exc:                     # noqa: BLE001
        log.exception("trend context failed for %s", symbol)
        return {"rule": RULE, "tfs": [],
                "fault": f"could not read trend context: "
                         f"{type(exc).__name__}: {str(exc)[:140]}"}


def _desk_mgmt(db: Session, symbol: str) -> dict:
    """NY state + the live management judgement for the desk lane.

    Never raises and never returns nothing — v4.33's rule, carried onto
    this page: a lane that vanishes reads as "nothing to report" when it
    means "I broke"."""
    if not symbol:
        return {"positions": [], "journal_n": 0,
                "ny": {"state": "FAULT", "detail": "no symbol selected",
                       "rule": "ny-v2", "evidence": "UNVALIDATED",
                       "range_high": None, "range_low": None,
                       "expired": False}}
    from app.services.mgmt import panel

    try:
        return panel(db, symbol)
    except Exception as exc:                     # noqa: BLE001
        log.exception("desk NY lane failed for %s", symbol)
        return {"positions": [], "journal_n": 0,
                "ny": {"state": "FAULT", "rule": "ny-v2",
                       "evidence": "UNVALIDATED", "range_high": None,
                       "range_low": None, "expired": False,
                       "detail": f"could not build the NY lane: "
                                 f"{type(exc).__name__}: {str(exc)[:140]}"}}


@router.get("/v7")
def v7_desk(request: Request, db: Session = Depends(get_db),
            user: User = Depends(current_user)):
    """🤖 v7 Desk (v4.14) — a read-only mirror of v7's OWN verdicts, gates
    and heartbeat. The platform computes nothing here: a field v7 did not
    send renders UNKNOWN, and no code path on this page can reach the bot
    (Iron Rule 1). Deliberately NOT blended with the Trade Desk lanes —
    those are our engines competing against v7 in a measured experiment."""
    from app.services.v7_view import desk as v7_view_desk
    from app.services.decision_log import rejected_vs_traded

    # v4.79 (bot-session queue #3) — the DECISION LOG comparison for
    # Friday 2026-08-29: GOLD rejected vs actually-traded. FAULT-not-raise.
    try:
        rvt = rejected_vs_traded(db, "GOLD")
    except Exception as exc:                     # noqa: BLE001
        rvt = {"fault": f"{type(exc).__name__}: {str(exc)[:140]}"}
    # v4.89 — runner evidence collection (A: fixed ladder vs B: trail).
    try:
        from app.services.decision_log import runner_replay

        rrep = runner_replay(db)
    except Exception as exc:                     # noqa: BLE001
        rrep = {"fault": f"{type(exc).__name__}: {str(exc)[:140]}"}
    # v5.119 — EXIT REPLAY C (regime flip + time stop), counterfactual,
    # per arm / route / symbol. FAULT-not-raise.
    try:
        from app.services.exit_replay import report as exit_replay_report

        xrep = exit_replay_report(db)
    except Exception as exc:                     # noqa: BLE001
        xrep = {"fault": f"{type(exc).__name__}: {str(exc)[:140]}"}
    # v5.122 — the SECOND population (v7's journal, ASK-ROUTE-3 b) and the
    # per-symbol agreement. FAULT-not-raise.
    try:
        from app.services.exit_replay import agreement, journal_report

        xjour = journal_report(db)
        xagree = agreement(xrep, xjour) if not xrep.get("fault") else {"rows": [], "law": "", "floor": 20}
    except Exception as exc:                     # noqa: BLE001
        xjour = {"fault": f"{type(exc).__name__}: {str(exc)[:140]}"}
        xagree = {"rows": [], "law": "", "floor": 20}
    # v5.154 — the five explicit source states per symbol (Pine alert / EA18 /
    # v7 analysis / parity / primary). FAULT-not-raise.
    try:
        from app.services.evidence_sources import report as evidence_report

        evid = evidence_report(db)
    except Exception as exc:                     # noqa: BLE001
        evid = {"fault": f"{type(exc).__name__}: {str(exc)[:140]}", "symbols": {}}
    return templates.TemplateResponse(request, "dash/v7.html", {
        "user": user, "active": "v7_desk", "now": utcnow(),
        "v": v7_view_desk(db, user_id=user.id),
        "evid": evid,
        "rvt": rvt,
        "rrep": rrep,
        "xrep": xrep,
        "xjour": xjour,
        "xagree": xagree,
    })


@router.get("/readiness")
def readiness(request: Request, db: Session = Depends(get_db),
              user: User = Depends(current_user)):
    """🛫 v4.83 — the weekly autonomy-readiness report as a page.
    Rendered verbatim from the pushed doc artifact; authors nothing."""
    from app.services.readiness import board as readiness_board
    from app.services.readiness import scorecards

    return templates.TemplateResponse(request, "dash/readiness.html", {
        "user": user, "active": "readiness", "now": utcnow(),
        "r": readiness_board(db),
        "sc": scorecards(db),
    })


@router.get("/brain-view")
def brain_view_page(request: Request, symbol: str = "GOLD",
                    db: Session = Depends(get_db),
                    user: User = Depends(current_user)):
    """👁 v5.00 Part 2 — the Live Trading Brain, one symbol at a time.
    Assembles EXISTING read models; computes no verdict of its own."""
    from app.services.brain_view import brain_view
    from app.services.desk import tracked_symbols
    # The MTF context reader is imported HERE, in the display layer, and
    # handed down: nothing under app/services may import trend_context
    # (its own guard test), so context cannot become a gate in an engine.
    from app.services.trend_context import mtf_context

    symbols = tracked_symbols(db)
    sym = (symbol or "GOLD").strip().upper()
    # A symbol nobody tracks gets no page of its own: rendering one would
    # print an entirely empty brain under a name the desk never heard of,
    # which reads as "we know nothing about GOLD" rather than "there is no
    # such symbol". Fall back, and never echo the unknown name back.
    if sym not in symbols:
        sym = "GOLD" if "GOLD" in symbols else (symbols[0] if symbols else "GOLD")
    # v5.25 — the SAME fact pack the desk and the chart render (item 21):
    # this page is eyes-only, so it shows the pack rather than a fourth
    # reading of the same candles.
    try:
        trend = mtf_context(db, sym)
    except Exception as exc:                     # noqa: BLE001
        trend = {"fault": f"{type(exc).__name__}: {str(exc)[:120]}", "tfs": []}
    facts = _desk_facts(db, sym, None, None, trend) if symbols else None
    return templates.TemplateResponse(request, "dash/brain_view.html", {
        "facts": facts,
        "user": user, "active": "brain_view", "now": utcnow(),
        "symbol": sym, "symbols": symbols,
        "v": brain_view(db, sym, user_id=user.id, trend=mtf_context),
    })


@router.get("/brain-docs")
def brain_docs(request: Request, doc: str = "", db: Session = Depends(get_db),
               user: User = Depends(current_user)):
    """📄 Work orders and specs the bot box pushes as `kind:"doc"` (v4.20).

    They already arrive and store verbatim on the generic artifact
    endpoint — this makes them readable, so a spec never has to be pasted
    into chat again. Rendered as PLAIN TEXT: no markdown dependency
    (Phase-3 tooling rule) and no HTML interpretation, so a document
    cannot inject markup into the dashboard. Only the newest push of each
    `doc_id` is shown as current; older ones are marked superseded rather
    than deleted."""
    from app.models.trading import BrainArtifact

    rows = (db.query(BrainArtifact).filter(BrainArtifact.kind == "doc")
            .order_by(BrainArtifact.created_at.desc()).limit(200).all())
    docs, seen = [], set()
    for r in rows:
        p = r.payload or {}
        did = str(p.get("doc_id") or p.get("path") or r.id)
        docs.append({
            "doc_id": did, "row_id": r.id,
            "title": str(p.get("title") or p.get("path") or "untitled")[:160],
            "repo": str(p.get("repo") or ""), "path": str(p.get("path") or ""),
            "commit": str(p.get("commit") or ""),
            "format": str(p.get("format") or "text"),
            "bytes": p.get("bytes"),
            "at": aware(r.generated_at or r.created_at),
            "superseded": did in seen,
            "markdown": p.get("markdown") or p.get("text") or "",
        })
        seen.add(did)
    current = None
    pick = next((d for d in docs if not d["superseded"]
                 and (not doc or d["doc_id"] == doc)), None)
    if pick:
        body = str(pick["markdown"])
        limit = 200_000
        current = {**pick, "text": body[:limit],
                   "shown": min(len(body), limit),
                   "truncated": len(body) > limit}
    return templates.TemplateResponse(request, "dash/brain_docs.html", {
        "user": user, "active": "brain_docs", "now": utcnow(),
        "docs": docs, "current": current,
    })


@router.get("/event-reaction")
def event_reaction_page(request: Request, asset: str = "",
                        db: Session = Depends(get_db),
                        user: User = Depends(current_user)):
    """📐 What the dollar and the 10-year did around each closed event,
    next to what the asset did (v4.24). EVIDENCE ONLY — this page reads a
    recorded table and computes no decision. The yield leg is optional by
    construction: absent, it is UNKNOWN and the row is still written."""
    from app.services.reaction import reaction_stats

    return templates.TemplateResponse(request, "dash/event_reaction.html", {
        "user": user, "active": "event_reaction", "now": utcnow(),
        "stats": reaction_stats(db, (asset or "").upper()),
        "asset": (asset or "").upper(),
    })


@router.post("/event-reaction/record")
def event_reaction_record(db: Session = Depends(get_db),
                          user: User = Depends(current_user)):
    """Measure any windows that have closed since the last sweep. Runs
    automatically every minute anyway; this exists so a fresh deploy does
    not have to wait. Idempotent — recorded events are skipped, never
    re-measured, because re-measuring is rewriting history."""
    from fastapi.responses import RedirectResponse

    from app.services.reaction import record_reactions

    try:
        record_reactions(db)
    except Exception:
        db.rollback()
        log.exception("manual event reaction recording failed")
    return RedirectResponse("/event-reaction", status_code=303)


@router.get("/soak")
def soak_page(request: Request, db: Session = Depends(get_db),
              user: User = Depends(current_user)):
    """⏳ THE 7-DAY SHADOW SOAK (v5.30) — seven questions, measured from
    stored rows, every finding listed by name. Computes no verdict about
    real money and has no button that could."""
    from app.services.soak import board

    return templates.TemplateResponse(request, "dash/soak.html", {
        "user": user, "active": "soak", "now": utcnow(), "b": board(db),
        "msg": request.query_params.get("msg", "")})


@router.post("/soak/start")
def soak_start(request: Request, db: Session = Depends(get_db),
               user: User = Depends(current_user)):
    """A logged human action (admin): opens the 7-day window and writes
    who did to audit_log. Restarting is allowed and logged too."""
    from fastapi import HTTPException
    from fastapi.responses import RedirectResponse

    from app.services.soak import start_soak

    if not user.is_admin:
        raise HTTPException(403)
    w = start_soak(db, actor=f"admin:{user.id}")
    return RedirectResponse(f"/soak?msg=soak+window+opened+{w['started_at'].strftime('%d+%b+%H:%M')}+UTC",
                            status_code=302)


@router.get("/desk/legend")
def desk_legend(request: Request, db: Session = Depends(get_db),
                user: User = Depends(current_user)):
    """📖 THE DESK LEGEND, RENDERED (v5.25). Every state the Trade Desk
    can show, once, through the SAME macros the live desk uses — so the
    legend is a rendered spec instead of prose nothing tests. The audit
    strip at the top says whether every literal the desk compares
    against is documented here. Display only; no engine reads this."""
    from app.services.legend import audit, registry

    return templates.TemplateResponse(request, "dash/desk_legend.html", {
        "user": user, "active": "desk", "now": utcnow(),
        "legend_groups": registry(), "audit": audit(), "symbol": "GOLD"})


@router.post("/desk/brief")
def desk_brief_refresh(symbol: str = Form(""), db: Session = Depends(get_db),
                       user: User = Depends(current_user)):
    """Generate the Market Brief for one asset on demand (v4.1). Research
    only: it writes a MarketBrief row and nothing else — no order, no plan,
    no gate. AI failure is not an error here, it is a fallback."""
    from fastapi.responses import RedirectResponse

    from app.services.brief import store_brief

    from urllib.parse import quote

    symbol = (symbol or "").upper()
    err = ""
    if symbol:
        try:
            store_brief(db, symbol, kind=_brief_kind())
        except Exception as exc:
            # v4.4: NEVER swallow this. A button that silently does nothing
            # sent the user hunting an API bill for a database error.
            db.rollback()
            log.exception("brief generation failed for %s", symbol)
            err = f"{type(exc).__name__}: {exc}"[:300]
    # v5.255 — the Brief card lives on /desk/context; the button returns to the page it is on.
    return RedirectResponse(
        f"/desk/context?symbol={symbol}" + (f"&brief_error={quote(err)}" if err else ""),
        status_code=303)


def _brief_kind() -> str:
    return {"ASIA": "DAILY", "LONDON": "LONDON",
            "NEW YORK": "NEWYORK"}.get(current_session(utcnow()), "DAILY")


@router.post("/desk/ai-budget-reset")
def desk_ai_budget_reset(symbol: str = Form(""), db: Session = Depends(get_db),
                         user: User = Depends(current_user)):
    """v4.60 — explicit human reset of the AI budget ACCOUNTING WINDOW.
    The cap does not change, no history is deleted: a BUDGET_RESET row
    is appended to the ledger with its actor, and spend counting
    restarts from it. Touches nothing but the AI narrative lane — the
    deterministic pipeline never depended on the budget."""
    from fastapi.responses import RedirectResponse

    from app.services.ai_ledger import reset_budget

    reset_budget(db, actor=f"user #{user.id}")
    return RedirectResponse(f"/desk/context?symbol={(symbol or '').upper()}",
                            status_code=303)


@router.get("/desk/news-state")
def desk_news_state(request: Request, db: Session = Depends(get_db),
                    user: User = Depends(current_user)):
    """📰 NEWS STATE (v5.43) — the same reading the bots can ask at
    GET /api/v1/news/state, rendered per symbol with its provenance.
    Display only; the platform gates nothing on it."""
    from app.services.macro_readings import macro_readings
    from app.services.news_state import board

    return templates.TemplateResponse(request, "dash/news_state.html", {
        "user": user, "active": "desk", "now": utcnow(), "b": board(db), "m": macro_readings(db)})


@router.get("/desk/macro")
def desk_macro(user: User = Depends(current_user)):
    """📊 MACRO SCORECARD — moved to /macro (Macro & News) in v5.48.

    A redirect rather than a deletion: this URL is in the nav history, in
    the owner's browser and in at least one handoff document, and a 404 is
    a worse answer than the page they wanted.
    """
    from fastapi.responses import RedirectResponse

    return RedirectResponse("/macro", status_code=308)


def _desk_alignment(db, symbol, facts):
    from app.services.alignment import evidence_alignment

    fp = facts if isinstance(facts, dict) and not facts.get("fault") else None
    try:
        return evidence_alignment(db, symbol, fp=fp)
    except Exception as exc:                     # noqa: BLE001 — a card, never a blank page
        return {"rule": "alignment-v1", "symbol": symbol, "lane": "intraday", "tf": "1h",
                "state": "UNKNOWN", "direction": "UNKNOWN", "reason": f"fault: {str(exc)[:120]}",
                "sources": [], "words": {"measured_bias": "UNKNOWN", "news_direction": "UNKNOWN",
                                         "current_plan": "UNKNOWN"},
                "authority": "explains, never decides"}


@router.get("/live")
def live_page(request: Request, db: Session = Depends(get_db),
              user: User = Depends(current_user), focus: str = ""):
    """⚡ LIVE (v5.82 board · v5.86 trade page) — Pine-style structural
    panels re-read every minute, the scalp watch and the live-opportunity
    count. History lives on /live/journal. Proximity, never a
    recommendation; the page never sends, never places.

    v5.97 — the board still reads EVERY tracked asset (the opportunity
    count must not shrink), but the panels render for PANEL_CORE plus one
    chosen asset (?focus=SYM) or all of them (?focus=all). The page prints
    how long each stage took: a slow page is a fact to read, not to guess."""
    import time

    from app.services.combined_context import combined_context, compact
    from app.services.live_opps import build_board
    from app.services.scalp_watch import SCALP_SYMBOLS
    from app.services.structural_panel import PANEL_CORE, panels

    now = utcnow()
    t0 = time.perf_counter()
    board = build_board(db, now, user_id=user.id)
    t1 = time.perf_counter()
    snaps = board.get("_snapshots") or {}
    focus = (focus or "").strip().upper()
    others = [s for s in snaps if s not in PANEL_CORE]
    if focus == "ALL":
        order = [s for s in PANEL_CORE if s in snaps] + others
    else:
        order = [s for s in PANEL_CORE if s in snaps] + ([focus] if focus in others else [])
    pnl = panels(db, snaps, now, user_id=user.id, symbols=order, exposure=board.get("_exposure"))
    # the scalp watch already computed the combined context for GOLD/SILVER from this build — reuse it
    scalp_combined = {r["symbol"]: r.get("combined") for r in (board.get("scalp") or [])}
    for p in pnl:
        if p["symbol"] in SCALP_SYMBOLS:
            p["combined"] = scalp_combined.get(p["symbol"])
            if p["combined"] is None:
                try:
                    p["combined"] = compact(combined_context(db, p["symbol"], now, ds=snaps.get(p["symbol"]),
                                                             exposure=board.get("_exposure")))
                except Exception:  # noqa: BLE001
                    p["combined"] = None
    t2 = time.perf_counter()
    timing = {"board": round(t1 - t0, 2), "panels": round(t2 - t1, 2), "total": round(t2 - t0, 2)}
    log.info("live page: board %.2fs panels %.2fs (%d panels, focus=%s) total %.2fs",
             timing["board"], timing["panels"], len(pnl), focus or "-", timing["total"])
    from app.services.session_cards import current as _current_card

    try:
        cards = _current_card(db, now)                        # v5.154 — the open session's quick-look card only
    except Exception:  # noqa: BLE001
        cards = None
    return templates.TemplateResponse(request, "dash/live.html", {
        "user": user, "active": "live", "now": now, "live": board,
        "brain": brain_liveness(db), "panels": pnl, "focus": focus,
        "others": others, "timing": timing, "cards": cards})


@router.get("/live/journal")
def live_journal_page(request: Request, db: Session = Depends(get_db),
                      user: User = Depends(current_user)):
    """📜 (v5.86) history and diagnostics off the trade page: the full
    board, the setup journal, the news pipeline traces."""
    from app.services.live_opps import build_board, history
    from app.services.news_trace import trace
    from app.services.scalp_watch import SCALP_SYMBOLS

    now = utcnow()
    return templates.TemplateResponse(request, "dash/live_journal.html", {
        "user": user, "active": "live_journal", "now": now,
        "live": build_board(db, now, user_id=user.id),
        "brain": brain_liveness(db),
        "news_traces": [trace(db, s, now) for s in SCALP_SYMBOLS],
        "history": history(db)})


@router.get("/hits")
def hits_page(request: Request, days: int = 14, db: Session = Depends(get_db),
              user: User = Depends(current_user)):
    """🎯 HIT CHECK (v5.77) — scripts.signal_hit_check as a page: did the
    printed entry, SL and TP1 really get hit, per print and per family.
    Research evidence; it gates nothing and sends nothing."""
    from app.services import snapshots as S
    from app.services.hits_snapshot import hits_snapshot

    days = max(1, min(int(days), 60))
    # v5.128 — a snapshot, not a request: thousands of candle/trade reads per
    # page used to pass the gateway's 60 s. The sweeper warms the 14-day
    # default; another `days` computes once on first ask and is then served.
    snap = hits_snapshot(days)
    rep = snap.cached(db)
    ctx = S.page_context(rep, snap.status(), snap.ttl_s)
    return templates.TemplateResponse(request, "dash/hits.html", {
        "user": user, "active": "hits", "now": utcnow(), "days": days, "rep": rep, **ctx})


def _attach_lane_chains(db, symbol, view, combined, panel) -> None:
    """v5.104 — every desk lane carries its decision chain (decision-chain-v1):
    what counted, quoted from the lane's own gates; what was read and not
    counted, from the combined context. Never raises: a chain that cannot
    be built is a FAULT line, not a blank."""
    from app.services.combined_context import compact
    from app.services.decision_chain import lane_chain
    from app.services.market_behaviour import behaviour, evidence

    try:
        bhv = behaviour(db, symbol, utcnow())
    except Exception as exc:  # noqa: BLE001
        bhv = {"state": "UNKNOWN", "model": f"fault: {type(exc).__name__}"}
    try:
        cc = compact(combined) if combined and "inputs" in combined else (combined or None)
    except Exception:  # noqa: BLE001
        cc = None
    mt5 = ((panel or {}).get("mt5") or {}).get("state") if isinstance(panel, dict) else None
    for lane in view.get("lanes") or []:
        try:
            ev = evidence(db, symbol, bhv.get("state", "UNKNOWN"), engine=(lane.get("c") or {}).get("engine"))
        except Exception:  # noqa: BLE001
            ev = {}
        try:
            lane["chain"] = lane_chain(lane, view, bhv, ev, mt5, cc)
        except Exception as exc:  # noqa: BLE001
            lane["chain"] = {"rule": "decision-chain-v1", "counted": [f"FAULT: {type(exc).__name__}"], "not_counted": []}


def _desk_combined(db, symbol, facts, view=None, user_id=None):
    from app.services.combined_context import combined_context, compact
    from app.services.live_opps import user_exposure

    fp = facts if isinstance(facts, dict) and not facts.get("fault") else None
    plan_ready = None
    if isinstance(view, dict) and isinstance(view.get("plan"), dict):
        plan_ready = view["plan"].get("status") == "READY"          # the planner's own word
    try:
        # v5.240 (audit RM-05) — the card's MT5 row is the reader's own accounts; left to
        # itself combined_context reads the platform-wide exposure (the sweeper's read)
        now = utcnow()
        c = combined_context(db, symbol, now, fp=fp, plan_ready=plan_ready,
                             exposure=user_exposure(db, user_id, [symbol], now))
        c["short"] = compact(c)
        return c
    except Exception as exc:                     # noqa: BLE001 — a card, never a blank page
        return None


def _desk_panel(db, symbol, view, user_id):
    from app.services.live_opps import user_exposure
    from app.services.structural_panel import panels

    try:
        ds = view.get("snapshot") if isinstance(view, dict) else None
        now = utcnow()
        return panels(db, {symbol: ds} if ds else {}, now, user_id=user_id, symbols=[symbol],
                      exposure=user_exposure(db, user_id, [symbol], now))[0]   # v5.240 (RM-05): own accounts
    except Exception:                            # noqa: BLE001 — a card, never a blank page
        return None


def _desk_news_now(db, symbol):
    from app.services.news_now import current_news_state

    try:
        return current_news_state(db, symbol)
    except Exception as exc:                     # noqa: BLE001
        return {"line": f"NEWS STATE: UNKNOWN — {str(exc)[:80]}", "state": "UNKNOWN", "authority": ""}


def _desk_market_state(db, symbol):
    from app.services.market_state import market_state

    try:
        return market_state(db, symbol)
    except Exception as exc:                     # noqa: BLE001
        return {"rule": "market-state-v1", "symbol": symbol, "tf": "15m", "state": "UNKNOWN",
                "reason": f"fault: {str(exc)[:100]}", "measures": {}, "baseline_bars": 0,
                "impulse": None, "extending": None, "authority": "a measurement, never a gate",
                "thresholds": {"p_high": 80, "p_disp": 90, "p_extreme": 97, "late_bars": 8, "late_atr": 1.0}}
