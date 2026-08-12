"""Signal history (council votes, AI score, reasons), trade journal
(notes/emotion/screenshots), analytics page."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from app.models.trading import Signal, SignalEvent, Trade
from app.models.user import User
from app.services import analytics
from app.templating import templates

router = APIRouter(tags=["trading"])
PAGE_SIZE = 25


def _page(request: Request, name: str, user: User, active: str, **ctx):
    return templates.TemplateResponse(request, f"dash/{name}.html", {"user": user, "active": active, **ctx})


@router.get("/signals")
def signals_page(
    request: Request,
    page: int = 1,
    status: str = "",
    symbol: str = "",
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    q = db.query(Signal)
    if status:
        q = q.filter(Signal.status == status)
    if symbol:
        q = q.filter(Signal.symbol == symbol.upper())
    total = q.count()
    rows = q.order_by(Signal.created_at.desc()).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE).all()
    return _page(request, "signals", user, "signals", signals=rows, page=page, total=total,
                 pages=max(1, -(-total // PAGE_SIZE)), status=status, symbol=symbol)


@router.get("/signals/{sig_id}")
def signal_detail(sig_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    sig = db.get(Signal, sig_id)
    if sig is None:
        raise HTTPException(404)
    events = db.query(SignalEvent).filter_by(signal_id=sig.id).order_by(SignalEvent.created_at).all()
    import json

    raw_alert = json.dumps(sig.raw_payload, indent=2) if sig.raw_payload else ""
    return _page(request, "signal_detail", user, "signals", sig=sig, events=events, raw_alert=raw_alert)


@router.get("/journal")
def journal_page(request: Request, page: int = 1, db: Session = Depends(get_db), user: User = Depends(current_user)):
    q = db.query(Trade).filter_by(user_id=user.id)
    total = q.count()
    trades = q.order_by(Trade.open_time.desc()).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE).all()
    return _page(request, "journal", user, "journal", trades=trades, page=page, total=total,
                 pages=max(1, -(-total // PAGE_SIZE)))


@router.get("/journal/{trade_id}")
def journal_detail(trade_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    trade = db.get(Trade, trade_id)
    if trade is None or trade.user_id != user.id:
        raise HTTPException(404)
    return _page(request, "journal_detail", user, "journal", t=trade)


@router.post("/journal/{trade_id}/notes")
def journal_notes(
    trade_id: int,
    notes: str = Form(""),
    emotion: str = Form(""),
    screenshot_url: str = Form(""),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    trade = db.get(Trade, trade_id)
    if trade is None or trade.user_id != user.id:
        raise HTTPException(404)
    trade.notes = notes
    trade.emotion = emotion
    trade.screenshot_url = screenshot_url
    db.commit()
    return RedirectResponse(f"/journal/{trade_id}", status_code=302)


@router.get("/analytics")
def analytics_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    report = analytics.full_report(db, user.id)
    return _page(request, "analytics", user, "analytics", report=report)


@router.get("/trading")
def trading_live(request: Request, account: int = 0,
                 db: Session = Depends(get_db), user: User = Depends(current_user)):
    """The trading weapon: ONE screen answering only — what is pending,
    where is entry / SL / TP, what happened. Every number is reported MT5
    truth (heartbeats) or the permanently stored brain plan; a Pine alert
    can vanish from the chart, but never from here."""
    from app.models.trading import MT5Account

    accounts = (db.query(MT5Account).filter_by(user_id=user.id)
                .order_by(MT5Account.id).all())
    acc = next((a for a in accounts if a.id == account), None) or \
        next((a for a in accounts if a.is_online), None) or (accounts[0] if accounts else None)

    pending = open_pos = []
    if acc:
        rows = (db.query(Trade).filter(Trade.account_id == acc.id,
                                       Trade.status.in_(("pending", "open")))
                .order_by(Trade.open_time.desc()).limit(40).all())
        pending = [t for t in rows if t.status == "pending"]
        open_pos = [t for t in rows if t.status == "open"]

    def rr(t):
        try:
            risk = abs(t.entry_price - t.sl)
            reward = abs(t.tp - t.entry_price)
            return round(reward / risk, 2) if risk > 0 else None
        except (TypeError, ZeroDivisionError):
            return None

    from datetime import timedelta

    from app.models.user import utcnow

    cutoff = utcnow() - timedelta(hours=48)
    raw_plans = (db.query(Signal).filter(Signal.created_at >= cutoff)
                 .order_by(Signal.created_at.desc()).limit(16).all())
    # v3.0.1: one card per OPPORTUNITY — v18+v7 are two responses to one
    # Pine signal, shown as lanes on one card, never as two plans.
    from app.services.opportunity import group_signals

    opportunities = group_signals(raw_plans)[:8]
    plans = [o["canonical"] for o in opportunities if o["canonical"] is not None]

    # P0.2 provenance rule: every displayed number comes from ONE server-side
    # calc — templates never re-derive. R:R per plan computed here only.
    def plan_rr(s):
        try:
            risk = abs(s.entry - s.sl)
            return round(abs(s.tp1 - s.entry) / risk, 2) if risk > 0 else s.rr
        except TypeError:
            return s.rr
    plan_rrs = {s.id: plan_rr(s) for s in plans}

    return templates.TemplateResponse(request, "dash/trading_live.html", {
        "user": user, "active": "trading", "accounts": accounts, "acc": acc,
        "pending": pending, "open_pos": open_pos, "plans": plans, "rr": rr,
        "plan_rrs": plan_rrs, "opportunities": opportunities, "now": utcnow(),
    })
