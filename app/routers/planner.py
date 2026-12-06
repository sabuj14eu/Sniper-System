"""Session Trade Planner — what should I prepare for this session?

THE BIG RULE (constitutional): the planner NEVER invents an entry from the
current price. A pending-order plan (entry/SL/TP) appears ONLY when a
confirmed brain plan exists — a stored signal, approved, fresh, with its
own entry/SL/TP from the v18/v7 logic chain. Otherwise the honest answer
is WAIT (zone exists, entry not confirmed) or NO TRADE (with the reason).
Zone ≠ entry. The platform never places orders — you review, you place.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from app.models.trading import MT5Account, Signal, Trade
from app.models.user import User, utcnow
from app.routers.scanner_page import CORE_UNIVERSE
from app.services import scanner
from app.services.market_time import SESSIONS, current_session
from app.services.precision import px
from app.templating import templates

router = APIRouter(tags=["planner"])

GRADE_ORDER = {"A+": 0, "A": 1, "B": 2, "C": 3, "": 9}
SIGNAL_FRESH_H = 12   # approved older than this = EXPIRED (lifecycle rule)


def _next_session(now: datetime) -> tuple[str, int]:
    """(label, minutes until it starts) — weekend-aware."""
    if now.weekday() >= 5:  # weekend -> next is Monday ASIA 00:00 UTC
        days = 7 - now.weekday()
        nxt = (now + timedelta(days=days)).replace(hour=0, minute=0, second=0, microsecond=0)
        return "ASIA (Monday)", int((nxt - now).total_seconds() // 60)
    for name, start, _ in SESSIONS:
        if start > now.hour:
            nxt = now.replace(hour=start, minute=0, second=0, microsecond=0)
            return name, int((nxt - now).total_seconds() // 60)
    nxt = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return "ASIA", int((nxt - now).total_seconds() // 60)


def gate_trace(snap: dict, sig, now: datetime) -> list[dict]:
    """v2.9.3 audit: EVERY production gate evaluated independently, in the
    same order build_plan applies them — so a rejection shows its first
    block AND the state of every other gate, not just 'NO TRADE'. Pure
    read-model: this list never influences the decision itself."""
    news, trend = snap.get("news"), snap.get("trend")
    sig_age_h = None
    if sig is not None and sig.created_at is not None:
        ts = sig.created_at if sig.created_at.tzinfo else sig.created_at.replace(tzinfo=timezone.utc)
        sig_age_h = (now - ts).total_seconds() / 3600
    t = [
        {"gate": "DATA", "ok": bool(snap.get("candle_fresh")),
         "detail": f"newest closed candle {snap.get('candle_age_min')}min old"},
        {"gate": "NEWS", "ok": news != "HIGH",
         "detail": f"symbol news {news} (HIGH = within 60min of a high-impact event affecting this symbol)"},
        {"gate": "BRAIN_PLAN", "ok": sig is not None,
         "detail": (f"{sig.system} {sig.status}, {round(sig_age_h, 1)}h old" if sig is not None
                    else "no brain signal in 48h — the brain sent nothing to plan from")},
        {"gate": "APPROVED", "ok": sig is not None and sig.status == "approved",
         "detail": (sig.status if sig is not None else "n/a")
         + ("" if sig is None or sig.status != "rejected" else
            f" ({(sig.raw_payload or {}).get('rejected_by') or (sig.reason or 'gate fail')[:60]})")},
        {"gate": "LEVELS", "ok": bool(sig is not None and sig.entry and sig.sl and sig.tp1),
         "detail": "entry/SL/TP present" if sig is not None and sig.entry and sig.sl and sig.tp1
         else "signal carries no complete levels" if sig is not None else "n/a"},
        {"gate": "PLAN_FRESH", "ok": sig_age_h is not None and sig_age_h <= SIGNAL_FRESH_H,
         "detail": f"{round(sig_age_h, 1)}h old vs {SIGNAL_FRESH_H}h TTL" if sig_age_h is not None else "n/a"},
        {"gate": "BIAS_CONFLICT",
         "ok": not (sig is not None and trend
                    and ((sig.direction == "BUY" and trend == "bearish")
                         or (sig.direction == "SELL" and trend == "bullish"))),
         "detail": (f"bias {trend or ('STALE — unused' if snap.get('bias_stale_h') else 'UNKNOWN')}"
                    + (f" vs plan {sig.direction}" if sig is not None else ""))},
    ]
    first = next((g["gate"] for g in t if not g["ok"]), None)
    for g in t:
        g["first_block"] = (g["gate"] == first)
    return t


# What the round recorder has always stored of a plan (ai_analyst.bot_snapshot).
RECORDED_KEYS = ("status", "color", "order_type", "entry", "sl", "tp1", "tp2",
                 "rr1", "rr2", "grade", "score", "reason", "why", "lifecycle",
                 "distance_atr", "conflicts")
LEVEL_KEYS = ("order_type", "entry", "sl", "tp1", "tp2", "rr1", "rr2",
              "distance_atr", "lifecycle")


def _standing(db: Session, plan: dict, sig, symbol: str, now: datetime) -> dict:
    """v5.240 (audit SE-01) — the last word on a plan that passed every
    gate: is it still standing? READY used to survive its own stop being
    hit, for up to 12 h, and its order type flipped LIMIT ↔ STOP with the
    newest close. Now (see services/plan_validity):
      · the order type is the one the plan was BORN with, never re-derived;
      · a stored closed 15m bar that reached the stop since the plan was
        made → INVALIDATED, with the bar that did it;
      · the bars of that window not all stored → WAIT, stop state UNKNOWN
        (Freshness Law: missing candles never keep a plan READY).

    THE RECORDERS DO NOT MOVE. `_as_recorded` keeps the plan exactly as it
    was computed before this step — the values `ai_analyst.bot_snapshot`
    stores in DecisionRecord.bot_call and `maybe_auto_rounds` samples by.
    Whether the recorded bot lane should follow the truthful status is an
    evidence decision (it would change a recorded population), not a
    display fix; until it is taken, displays read the plan and the
    recorder reads `_as_recorded`. No other reader may use `_as_recorded`.
    """
    from app.services import plan_validity as pv

    plan["_as_recorded"] = {"symbol": symbol,
                            **{k: (list(plan[k]) if isinstance(plan.get(k), list) else plan.get(k))
                               for k in RECORDED_KEYS}}
    chk = pv.stop_check(db, symbol, sig, now)
    plan["validity"] = chk
    plan["gates"].append({"gate": "STOP_INTACT", "ok": chk["state"] == pv.INTACT,
                          "detail": chk["detail"], "first_block": chk["state"] != pv.INTACT})
    if chk["state"] == pv.INTACT:
        plan["order_type"] = pv.birth_order_type(db, symbol, sig)
        return plan
    # Not standing: the levels leave the card (no consumer may read an
    # entry off a plan that is not READY); the reason carries them.
    was = (f"{sig.direction} entry {px(sig.entry, symbol)} / SL {px(sig.sl, symbol)} "
           f"/ TP1 {px(sig.tp1, symbol)}")
    for k in LEVEL_KEYS:
        plan.pop(k, None)
    if chk["state"] == pv.INVALIDATED:
        plan.update(status="INVALIDATED", color="red",
                    reason=(f"{chk['detail']}. The {sig.system} plan ({was}) "
                            f"is over; wait for a fresh brain plan"))
    else:
        plan.update(status="WAIT", color="yellow",
                    reason=(f"stop state UNKNOWN — {chk['detail']}. The {sig.system} plan ({was}) "
                            f"is not shown READY on missing candles"))
    return plan


def build_plan(db: Session, symbol: str, now: datetime,
               snap: dict | None = None, user_id: int | None = None) -> dict:
    """One market's honest plan, derived from stored truth only.

    v3.2 (audit PLAT-P0-2/P0-3): pass `snap` to share ONE market read with
    other consumers of the same instant; pass `user_id` to scope the MT5
    lifecycle match — without it the plan never claims broker state."""
    if snap is None:
        snap = scanner.build_snapshot(db, symbol, "15m")
    # v5.254 — WHOSE PLAN IS IT. Until 3 Dec 2026 this took the newest row of ANY sender, so an NQ-EA row (the
    # EAs write hundreds a day) hid the brain's standing plan the moment it arrived (box, 3 Dec: BTC `v18 approved
    # 17:48` under one `NQ-EA pending` row). brain_view fixed the same fault on 25 Nov (v5.234). The plan is the
    # BRAIN's newest row; another sender's newest row rides beside it under its own name, never in its place.
    # v5.255 — WHICH ROWS ARE THE BRAIN'S (brain-door-v1). "system == v18" was the whole answer while
    # TradingView was the only sender the brain judged. The brain judges an EA18 (BSmt5) alert the same way and
    # mirrors it under the arm `mt5`, where 5.254's filter would have filed it as "another sender" and left
    # every symbol with no plan on the day EA18 becomes the sender. The brain's row is now read from what the
    # row carries; the EA's OWN journal lines under the same arm stay another sender's. `plan_sender` names
    # whose alert the brain decided, so an EA18 plan is never read as a TradingView one.
    from app.services.brain_door import newest_brain_signal, newest_other_signal
    from app.services.brain_view import sender_name

    recent = (Signal.created_at >= now - timedelta(hours=48),)
    sig = newest_brain_signal(db, symbol, *recent)
    other = newest_other_signal(db, symbol, *recent)

    plan = {"symbol": symbol, "snap": snap, "signal": sig, "why": [], "conflicts": [],
            "signal_rule": "brain-rows-only-v2",
            "plan_sender": (sender_name(sig.system, sig.signal_id, sig.raw_payload) if sig is not None else None),
            "other_sender_newest": ({"system": other.system, "status": other.status, "created_at": other.created_at}
                                    if other is not None else None),
            "gates": gate_trace(snap, sig, now)}
    trend, zone, news = snap.get("trend"), snap.get("zone"), snap.get("news")

    # Why-panel facts (always shown, whatever the verdict).
    if trend:
        plan["why"].append(f"bias {trend}")
    if snap.get("regime"):
        plan["why"].append(f"regime {snap['regime']}")
    if snap.get("structure"):
        plan["why"].append(f"structure {snap['structure']}")
    if snap.get("vwap_dist_atr") is not None:
        plan["why"].append(f"VWAP dist {snap['vwap_dist_atr']} ATR")
    if news:
        plan["why"].append(f"news {news}" + (" — feed missing, verify manually"
                                             if news == "UNKNOWN" else ""))
    if snap.get("bias_stale_h"):
        plan["why"].append(f"bias STALE ({snap['bias_stale_h']}h) — NOT used")

    # Hard gates first — no entry may survive them.
    if not snap.get("candle_fresh"):
        plan.update(status="NO TRADE", color="red",
                    reason="stale market data — plan nothing on old candles")
        return plan
    if news == "HIGH":
        plan.update(status="NO TRADE", color="red", reason="high-impact news window")
        return plan

    sig_age_h = None
    if sig is not None:
        ts = sig.created_at if sig.created_at.tzinfo else sig.created_at.replace(tzinfo=timezone.utc)
        sig_age_h = (now - ts).total_seconds() / 3600

    if sig is not None and sig.status == "approved" and sig.entry and sig.sl and sig.tp1:
        if sig_age_h is not None and sig_age_h > SIGNAL_FRESH_H:
            plan.update(status="WAIT", color="yellow",
                        reason=f"last approved plan is {int(sig_age_h)}h old — EXPIRED, wait for a fresh one")
            return plan
        # Conflict check: brain direction vs current bias. Conflict => WAIT,
        # never pretend everything agrees.
        if trend and ((sig.direction == "BUY" and trend == "bearish")
                      or (sig.direction == "SELL" and trend == "bullish")):
            plan["conflicts"].append(f"brain says {sig.direction} but current bias is {trend}")
            plan.update(status="WAIT", color="yellow",
                        reason=f"conflict: {plan['conflicts'][0]}")
            return plan
        last = snap.get("last_close")
        atr = snap.get("atr")
        if last:
            if sig.direction == "BUY":
                order_type = "BUY LIMIT" if sig.entry < last else "BUY STOP"
            else:
                order_type = "SELL LIMIT" if sig.entry > last else "SELL STOP"
        else:
            order_type = f"{sig.direction} (pending)"
        risk = abs(sig.entry - sig.sl)
        plan.update(
            status="READY", color="green", order_type=order_type,
            entry=sig.entry, sl=sig.sl, tp1=sig.tp1, tp2=sig.tp2,
            rr1=round(abs(sig.tp1 - sig.entry) / risk, 2) if risk else None,
            rr2=round(abs(sig.tp2 - sig.entry) / risk, 2) if risk and sig.tp2 else None,
            distance_atr=round(abs(sig.entry - last) / atr, 2) if last and atr else None,
            grade=sig.grade, score=snap.get("score"),
            # v4.9 (bot box `rr_in_grade`): SMART_SCALP grades through an
            # R:R veto; PULLBACK and SESSION_CALL grade on HTF alignment
            # only. A grade-A at 1:0.85 is not a contradiction — it means
            # the grade never looked at R:R, and the card must say so.
            rr_in_grade=sig.rr_in_grade,
            reason=f"confirmed brain plan ({sig.system}), {int(sig_age_h)}h old",
        )
        if sig.council_votes and sig.council_votes.get("total"):
            plan["why"].append(f"council {sig.council_votes.get('approve')}/{sig.council_votes.get('total')}")
        # Lifecycle vs MT5 truth: is this plan already sitting at the
        # broker? v3.2 (audit PLAT-P0-3): scoped to THIS user's accounts —
        # another tenant's trade must never mark a plan as placed — and
        # matched on entry within 0.1% so a manual trade at a different
        # price doesn't claim the plan.
        if user_id is None:
            plan["lifecycle"] = "READY — MT5 placement unknown (no user scope)"
        else:
            candidates = (db.query(Trade)
                          .join(MT5Account, Trade.account_id == MT5Account.id)
                          .filter(MT5Account.user_id == user_id,
                                  Trade.symbol == symbol,
                                  Trade.direction == sig.direction,
                                  Trade.status.in_(("pending", "open")))
                          .order_by(Trade.open_time.desc()).all())
            mt5 = next((t for t in candidates
                        if not t.entry_price or not sig.entry
                        or abs(t.entry_price - sig.entry) <= abs(sig.entry) * 0.001),
                       None)
            if mt5 is not None:
                plan["lifecycle"] = "TRIGGERED (position open)" if mt5.status == "open" \
                    else "PENDING in MT5 ✓"
            else:
                plan["lifecycle"] = "READY — not yet placed"
        # v5.18 — an approval the council never saw is named on the only
        # executable card. Same read model as every other page.
        from app.services.fail_soft import fail_soft_of

        fs = fail_soft_of(sig)
        plan["fail_soft"] = fs
        if fs["used"]:
            plan["lifecycle"] = f"{plan.get('lifecycle', '')} · ⚠ {fs['label']}".strip(" ·")
        return _standing(db, plan, sig, symbol, now)

    if sig is not None and sig.status == "rejected":
        plan.update(status="NO TRADE", color="red",
                    reason=f"brain rejected ({(sig.reason or 'gate fail')[:80]})")
        return plan

    if zone in ("BUY ZONE", "SELL ZONE"):
        plan.update(status="WAIT", color="yellow",
                    reason=f"{zone.lower()} — no confirmed brain entry yet (zone ≠ entry)")
        return plan

    plan.update(status="NO TRADE", color="red",
                reason="no setup — conditions not met this session")
    return plan


def _news_scenarios(db: Session, plans: list[dict] | None = None) -> dict:
    """News Scenario Planner section data (v2.9): record any missing
    upcoming sets, score matured ones, return the event-state card,
    records and the edge aggregate. Read-model only — never READY."""
    from app.services.news_scenarios import (active_records, aggregate,
                                             evaluate, event_state,
                                             hidden_legacy_count,
                                             maybe_record, phase_of)

    try:
        maybe_record(db)
        evaluate(db)
        return {"records": active_records(db), "agg": aggregate(db),
                "state": event_state(db, plans), "phase_of": phase_of,
                "legacy": hidden_legacy_count(db)}
    except Exception:
        return {"records": [], "agg": None, "state": None,
                "phase_of": phase_of, "legacy": 0}


def _ai_round(db: Session):
    """Latest recorded blind AI round for the SESSION CALL card's AI line.
    Read-only display of stored research — never a live AI call, never a
    gate on the bot call."""
    from app.services.ai_analyst import latest_round_view

    try:
        return latest_round_view(db)
    except Exception:
        return None



def _candidate_lane(db: Session) -> tuple[dict | None, dict | None]:
    """🟪 PRE-COUNCIL card + funnel stats (v3.6). Kept SEPARATE from the
    production Session Call on purpose: two events, two cards, both shown
    whenever both exist — merging them would erase the conversion
    measurement. Failures here never touch the production call."""
    try:
        from app.services.candidates import funnel_stats, latest_card, refresh

        refresh(db)
        return latest_card(db), funnel_stats(db)
    except Exception:
        # v3.6.1: a missing migration or a broken feed must be DIAGNOSABLE,
        # not silent — an absent card would otherwise look identical to a
        # quiet candidate layer. Log loudly; the production call is
        # unaffected either way.
        import logging

        logging.getLogger("app.candidates").exception(
            "PRE-COUNCIL candidate lane unavailable — card hidden "
            "(check the session_candidates migration)")
        db.rollback()
        return None, None


def build_session_call(plans: list[dict], ready: list[dict], session: str) -> dict:
    """📌 SESSION CALL — the one-glance card (the message that keeps you
    from buying the top). Strictly the #1 READY plan: a confirmed brain
    entry that survived every gate, labelled best-of-N so selection is
    disclosed. No READY plan ⇒ the call is WAIT — never invented."""
    if ready:
        return {"status": "CALL", "p": ready[0], "scanned": len(plans),
                "session": session}
    # v3.15: a WAIT that never explains itself reads as a broken page. The
    # box now carries the FIRST BLOCK per market, counted — the same gate
    # trace the funnel uses. Nothing is loosened; the silence is explained.
    from collections import Counter

    words = {"DATA": "stale data", "NEWS": "high-impact news",
             "BRAIN_PLAN": "no brain signal", "APPROVED": "council rejected",
             "LEVELS": "signal carries no levels", "PLAN_FRESH": "plan expired",
             "BIAS_CONFLICT": "bias conflict",
             "STOP_INTACT": "stop touched or unverifiable"}
    counts = Counter()
    for p in plans:
        gate = next((g["gate"] for g in (p.get("gates") or [])
                     if g.get("first_block")), None)
        counts[words.get(gate, gate or "other")] += 1
    return {"status": "WAIT", "scanned": len(plans), "session": session,
            "blocks": counts.most_common()}


def _session_candidate(db: Session) -> dict | None:
    """🟪 Latest PRE-COUNCIL session candidate posted by the bot box
    (session_caller) as a BrainArtifact, ≤12h old. Display-only research:
    clearly labelled NOT APPROVED, never a gate, never READY."""
    from datetime import timedelta as _td

    from app.models.trading import BrainArtifact

    row = (db.query(BrainArtifact)
           .filter(BrainArtifact.kind.in_(("session_call", "session_candidate")),
                   BrainArtifact.created_at >= utcnow() - _td(hours=12))
           .order_by(BrainArtifact.created_at.desc()).first())
    if row is None:
        return None
    p = row.payload or {}
    direction = str(p.get("side") or p.get("direction") or "").upper()
    if direction not in ("BUY", "SELL"):
        return None
    return {"symbol": str(p.get("display_symbol") or p.get("symbol") or "?"),
            "direction": direction, "entry": p.get("entry"), "sl": p.get("sl"),
            "tp1": p.get("tp") or p.get("tp1"), "rr": p.get("rr"),
            "session": p.get("session"), "note": (p.get("note") or "")[:160],
            "prev": p.get("prev_result"),
            "age_min": int((utcnow() - row.created_at.replace(
                tzinfo=row.created_at.tzinfo or timezone.utc)).total_seconds() // 60)}


def build_session_command(db: Session, now: datetime,
                          user_id: int | None = None) -> dict:
    """🎯 SESSION COMMAND — v3.3 (user architecture decision): the session
    card is a COMPARISON of independent sources over the same frozen
    DecisionSnapshot per asset, not a Pine-only verdict.

    Lanes (none votes on, gates, or suppresses another — observation only):
      🟦 PINE   production plan (planner.build_plan verbatim) — READY/WAIT
      🟩 BOT    autonomous paper candidate from the SAME snapshot — PAPER
      🟨 AI     latest recorded blind round this session — RESEARCH
      🟪 SC     bot-box session candidate artifact — PRE-COUNCIL

    Decision ≠ outcome ≠ execution: rows here are recommendations/paper
    candidates only; the platform never places orders. All valid candidates
    are kept (no artificial cap); ranking is the engine's own score, never
    bare R:R. A lane with nothing says WAIT with its FIRST BLOCK — quiet is
    a valid state, never filled artificially."""
    from app.services.ai_analyst import _session_start
    from app.services.autonomous import autonomous_candidate
    from app.services.decision_snapshot import build_decision_snapshot
    from app.models.trading import DecisionRecord

    snapshots = {s: build_decision_snapshot(db, s, user_id=user_id)
                 for s in CORE_UNIVERSE}
    plans = [snapshots[s]["_plan"] for s in CORE_UNIVERSE]
    ready = sorted([p for p in plans if p["status"] == "READY"],
                   key=lambda p: (GRADE_ORDER.get(p.get("grade") or "", 9),
                                  -(p.get("score") or 0)))

    autos = {s: autonomous_candidate(snapshots[s]) for s in CORE_UNIVERSE}
    auto_cands = sorted([a for a in autos.values()
                         if a.get("decision") in ("BUY", "SELL")],
                        key=lambda a: -(a.get("score") or 0))
    auto_waits = [{"symbol": a["symbol"], "reasons": a.get("reasons") or [],
                   "first_block": (a.get("reasons") or ["?"])[0]}
                  for a in autos.values() if a.get("decision") == "WAIT"]

    # 🟨 AI: recorded rounds of the CURRENT session, newest per symbol —
    # stored research truth, never a live opinion invented at page load.
    start = _session_start(now)
    ai_rows = []
    if start is not None:
        recs = (db.query(DecisionRecord)
                .filter(DecisionRecord.created_at >= start)
                .order_by(DecisionRecord.created_at.desc()).all())
        seen = set()
        for r in recs:
            if r.symbol in seen:
                continue
            seen.add(r.symbol)
            ac = r.ai_call or {}
            ai_rows.append({"symbol": r.symbol,
                            "decision": ac.get("decision") or "WAIT",
                            "entry": ac.get("entry"), "sl": ac.get("sl"),
                            "tp1": ac.get("tp1"),
                            "rationale": (ac.get("rationale") or "")[:120],
                            "grounding": (r.grounding or {}).get("verdict")})

    # Unified pending-order table: Source|Symbol|Dir|Order|Entry|SL|TP|Score|Status.
    rows = []
    for p in ready:
        rows.append({"source": "Pine", "symbol": p["symbol"],
                     "direction": (p.get("order_type") or "").split(" ")[0],
                     "order_type": p.get("order_type"), "entry": p.get("entry"),
                     "sl": p.get("sl"), "tp1": p.get("tp1"),
                     "score": p.get("grade") or p.get("score"),
                     "status": "READY", "why": p.get("reason")})
    for a in auto_cands:
        rows.append({"source": "Bot", "symbol": a["symbol"],
                     "direction": a["decision"], "order_type": a["order_type"],
                     "entry": a["entry"], "sl": a["sl"], "tp1": a["tp1"],
                     "score": a.get("score"), "status": "PAPER",
                     "why": a.get("why")})
    for r in ai_rows:
        if r["decision"] in ("BUY", "SELL") and r["entry"]:
            rows.append({"source": "AI", "symbol": r["symbol"],
                         "direction": r["decision"], "order_type": r["decision"],
                         "entry": r["entry"], "sl": r["sl"], "tp1": r["tp1"],
                         "score": None, "status": "RESEARCH",
                         "why": r["rationale"]})
    sc = _session_candidate(db)
    if sc is not None:
        rows.append({"source": "SessionCaller", "symbol": sc["symbol"],
                     "direction": sc["direction"],
                     "order_type": f"{sc['direction']} LIMIT",
                     "entry": sc["entry"], "sl": sc["sl"], "tp1": sc["tp1"],
                     "score": None, "status": "PRE-COUNCIL", "why": sc["note"]})

    # Per-symbol consensus — disclosure, NEVER a vote or a gate.
    ai_by_sym = {r["symbol"]: r["decision"] for r in ai_rows}
    pine_by_sym = {p["symbol"]: p for p in ready}
    auto_by_sym = {a["symbol"]: a for a in auto_cands}
    consensus = []
    for s in CORE_UNIVERSE:
        p = pine_by_sym.get(s)
        a = auto_by_sym.get(s)
        i = ai_by_sym.get(s, "—")
        lanes = {"pine": (p.get("order_type") if p else "WAIT"),
                 "auto": (a["order_type"] if a else "WAIT"),
                 "ai": i}
        active = sum(1 for v in (lanes["pine"], lanes["auto"], lanes["ai"])
                     if v not in ("WAIT", "—"))
        if active:
            consensus.append({"symbol": s, **lanes, "active": active,
                              "of": 3 if start is not None else 2})
    return {"rows": rows, "ready": ready, "auto": auto_cands,
            "auto_waits": auto_waits, "ai_rows": ai_rows, "sc": sc,
            "consensus": consensus, "plans": plans,
            "fingerprints": {s: snapshots[s]["fingerprint"]
                             for s in CORE_UNIVERSE},
            "snapshots": snapshots}


@router.get("/planner")
def planner(request: Request, db: Session = Depends(get_db),
            user: User = Depends(current_user)):
    now = utcnow()
    _cand, _cfun = _candidate_lane(db)
    # v3.3: ONE decision-snapshot build per symbol feeds the plans, the
    # Session Command lanes and the card — never a second market read.
    cmd = build_session_command(db, now, user_id=user.id)
    plans, ready = cmd["plans"], cmd["ready"]
    nxt, nxt_min = _next_session(now)
    accounts = (db.query(MT5Account).filter_by(user_id=user.id)
                .order_by(MT5Account.id).all())
    return templates.TemplateResponse(request, "dash/planner.html", {
        "user": user, "active": "planner", "plans": plans, "ready": ready,
        "best": ready[:3], "session": current_session(now),
        "call": build_session_call(plans, ready, current_session(now)),
        "cmd": cmd, "ai_round": _ai_round(db),
        "candidate": _cand, "cand_funnel": _cfun,
        "news_scn": _news_scenarios(db, plans),
        "next_session": nxt, "next_min": nxt_min, "accounts": accounts, "now": now,
    })


def assess_thesis(db: Session, trade) -> dict:
    """Thesis engine for a live position/pending order. NEVER auto-acts:
    the platform may only recommend REVIEW — KEEP / CLOSE / MODIFY are
    human decisions made in MT5. BUY→SELL never happens automatically."""
    snap = scanner.build_snapshot(db, trade.symbol, "15m")
    trend, struct = snap.get("trend"), snap.get("structure")
    if not snap.get("candle_fresh"):
        return {"verdict": "⚪ DATA STALE", "color": "slate",
                "note": "no assessment on old candles", "snap": snap}
    with_pos = "bullish" if trade.direction == "BUY" else "bearish"
    against = "bearish" if trade.direction == "BUY" else "bullish"
    good_struct = "HH/HL" if trade.direction == "BUY" else "LH/LL"
    bad_struct = "LH/LL" if trade.direction == "BUY" else "HH/HL"
    if trend == against:
        return {"verdict": "🔴 TREND FLIP", "color": "red",
                "note": f"was {with_pos}-thesis {trade.direction}, market now {against} — "
                        "thesis invalidated. Your decision: KEEP / CLOSE / MODIFY SL-TP. "
                        "The platform never reverses a position.", "snap": snap}
    if struct == bad_struct:
        return {"verdict": "🟠 REVIEW", "color": "orange",
                "note": f"structure turned {bad_struct} against the position — watch it",
                "snap": snap}
    if trend == with_pos and struct == good_struct:
        return {"verdict": "🟢 HOLD", "color": "green",
                "note": "thesis intact — trend and structure aligned", "snap": snap}
    return {"verdict": "🟡 PROTECT", "color": "yellow",
            "note": f"trend {trend or 'neutral'}, structure {struct or 'mixed'} — "
                    "thesis weakening, consider protecting the position", "snap": snap}


@router.get("/ai-trading")
def ai_trading(request: Request, account: int = 0, db: Session = Depends(get_db),
               user: User = Depends(current_user)):
    """AI Trading Command — the daily decision workspace. Gathers every
    truth the platform holds into one screen. Recommendations only; the
    human places, modifies, and closes every order."""
    now = utcnow()
    _cand, _cfun = _candidate_lane(db)
    accounts = (db.query(MT5Account).filter_by(user_id=user.id)
                .order_by(MT5Account.id).all())
    acc = next((a for a in accounts if a.id == account), None) or \
        next((a for a in accounts if a.is_online), None) or (accounts[0] if accounts else None)

    # v3.3: one decision-snapshot build per symbol feeds plans + all lanes.
    cmd = build_session_command(db, now, user_id=user.id)
    plans, ready = cmd["plans"], cmd["ready"]
    fresh = sum(1 for p in plans if p["snap"].get("candle_fresh"))

    open_pos, pending, alerts = [], [], []
    if acc:
        rows = (db.query(Trade).filter(Trade.account_id == acc.id,
                                       Trade.status.in_(("open", "pending")))
                .order_by(Trade.open_time.desc()).limit(30).all())
        for t in rows:
            a = assess_thesis(db, t)
            item = {"t": t, "assess": a}
            (open_pos if t.status == "open" else pending).append(item)
            if a["color"] in ("red", "orange"):
                alerts.append(f"{t.symbol} {t.direction} ({t.status}): {a['verdict']} — {a['note']}")
    for p in plans:
        if p.get("conflicts"):
            alerts.append(f"{p['symbol']} plan: ⚠ {p['conflicts'][0]} → WAIT")

    # v18/v7 producing? (market-clock honesty, same as Service Map)
    from app.models.trading import DecisionEvent, Signal as Sig

    last_sig = db.query(func.max(Sig.created_at)).scalar()
    last_v7 = (db.query(func.max(DecisionEvent.created_at))
               .filter(DecisionEvent.system.in_(("v7", "BSv7"))).scalar())

    def h_age(ts):
        if ts is None:
            return None
        t = ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
        return round((now - t).total_seconds() / 3600, 1)

    nxt, nxt_min = _next_session(now)
    return templates.TemplateResponse(request, "dash/ai_trading.html", {
        "user": user, "active": "ai_trading", "accounts": accounts, "acc": acc,
        "plans": plans, "best": ready[:3], "open_pos": open_pos, "pending": pending,
        "call": build_session_call(plans, ready, current_session(now)),
        "cmd": cmd,
        "ai_round": _ai_round(db),
        "candidate": _cand, "cand_funnel": _cfun,
        "alerts": alerts, "session": current_session(now), "next_session": nxt,
        "next_min": nxt_min, "fresh": fresh, "total_symbols": len(plans),
        "v18_age_h": h_age(last_sig), "v7_age_h": h_age(last_v7), "now": now,
    })
