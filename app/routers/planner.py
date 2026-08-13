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


def build_plan(db: Session, symbol: str, now: datetime,
               snap: dict | None = None, user_id: int | None = None) -> dict:
    """One market's honest plan, derived from stored truth only.

    v3.2 (audit PLAT-P0-2/P0-3): pass `snap` to share ONE market read with
    other consumers of the same instant; pass `user_id` to scope the MT5
    lifecycle match — without it the plan never claims broker state."""
    if snap is None:
        snap = scanner.build_snapshot(db, symbol, "15m")
    sig = (db.query(Signal).filter(Signal.symbol == symbol,
                                   Signal.created_at >= now - timedelta(hours=48))
           .order_by(Signal.created_at.desc()).first())

    plan = {"symbol": symbol, "snap": snap, "signal": sig, "why": [], "conflicts": [],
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
        return plan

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


def build_session_call(plans: list[dict], ready: list[dict], session: str) -> dict:
    """📌 SESSION CALL — the one-glance card (the message that keeps you
    from buying the top). Strictly the #1 READY plan: a confirmed brain
    entry that survived every gate, labelled best-of-N so selection is
    disclosed. No READY plan ⇒ the call is WAIT — never invented."""
    if ready:
        return {"status": "CALL", "p": ready[0], "scanned": len(plans),
                "session": session}
    return {"status": "WAIT", "scanned": len(plans), "session": session}


@router.get("/planner")
def planner(request: Request, db: Session = Depends(get_db),
            user: User = Depends(current_user)):
    now = utcnow()
    plans = [build_plan(db, s, now, user_id=user.id) for s in CORE_UNIVERSE]
    ready = sorted([p for p in plans if p["status"] == "READY"],
                   key=lambda p: (GRADE_ORDER.get(p.get("grade") or "", 9),
                                  -(p.get("score") or 0)))
    nxt, nxt_min = _next_session(now)
    accounts = (db.query(MT5Account).filter_by(user_id=user.id)
                .order_by(MT5Account.id).all())
    return templates.TemplateResponse(request, "dash/planner.html", {
        "user": user, "active": "planner", "plans": plans, "ready": ready,
        "best": ready[:3], "session": current_session(now),
        "call": build_session_call(plans, ready, current_session(now)),
        "ai_round": _ai_round(db),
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
    accounts = (db.query(MT5Account).filter_by(user_id=user.id)
                .order_by(MT5Account.id).all())
    acc = next((a for a in accounts if a.id == account), None) or \
        next((a for a in accounts if a.is_online), None) or (accounts[0] if accounts else None)

    plans = [build_plan(db, s, now, user_id=user.id) for s in CORE_UNIVERSE]
    ready = sorted([p for p in plans if p["status"] == "READY"],
                   key=lambda p: (GRADE_ORDER.get(p.get("grade") or "", 9),
                                  -(p.get("score") or 0)))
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
        "ai_round": _ai_round(db),
        "alerts": alerts, "session": current_session(now), "next_session": nxt,
        "next_min": nxt_min, "fresh": fresh, "total_symbols": len(plans),
        "v18_age_h": h_age(last_sig), "v7_age_h": h_age(last_v7), "now": now,
    })
