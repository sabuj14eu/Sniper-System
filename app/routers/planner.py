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


def build_plan(db: Session, symbol: str, now: datetime) -> dict:
    """One market's honest plan, derived from stored truth only."""
    snap = scanner.build_snapshot(db, symbol, "15m")
    sig = (db.query(Signal).filter(Signal.symbol == symbol,
                                   Signal.created_at >= now - timedelta(hours=48))
           .order_by(Signal.created_at.desc()).first())

    plan = {"symbol": symbol, "snap": snap, "signal": sig, "why": [], "conflicts": []}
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
        plan["why"].append(f"news {news}")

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
        # Lifecycle vs MT5 truth: is this plan already sitting at the broker?
        mt5 = (db.query(Trade).join(MT5Account, Trade.account_id == MT5Account.id)
               .filter(Trade.symbol == symbol, Trade.direction == sig.direction,
                       Trade.status.in_(("pending", "open")))
               .order_by(Trade.open_time.desc()).first())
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


@router.get("/planner")
def planner(request: Request, db: Session = Depends(get_db),
            user: User = Depends(current_user)):
    now = utcnow()
    plans = [build_plan(db, s, now) for s in CORE_UNIVERSE]
    ready = sorted([p for p in plans if p["status"] == "READY"],
                   key=lambda p: (GRADE_ORDER.get(p.get("grade") or "", 9),
                                  -(p.get("score") or 0)))
    nxt, nxt_min = _next_session(now)
    accounts = (db.query(MT5Account).filter_by(user_id=user.id)
                .order_by(MT5Account.id).all())
    return templates.TemplateResponse(request, "dash/planner.html", {
        "user": user, "active": "planner", "plans": plans, "ready": ready,
        "best": ready[:3], "session": current_session(now),
        "next_session": nxt, "next_min": nxt_min, "accounts": accounts, "now": now,
    })
