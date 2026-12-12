"""User dashboard — everything on one page: account status, portfolio,
trading stats, performance graphs, AI panel, latest signals, economic news,
notifications."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from app.models.platform import Notification
from app.models.trading import EconomicEvent, MarketBias, MT5Account, Signal, Trade, VPSStatus
from app.models.user import User, utcnow
from app.services import analytics
from app.services.billing import current_plan
from app.templating import templates

router = APIRouter(tags=["dashboard"])

BIAS_SYMBOLS = ["GOLD", "SILVER", "US100", "EURUSD", "BTC", "ETH", "DXY", "OIL"]


@router.get("/dashboard")
def dashboard(request: Request, account: int = 0, db: Session = Depends(get_db),
              user: User = Depends(current_user)):
    from app.models.platform import TelegramSettings

    # Account selector: 0 = all accounts, else a specific MT5 account.
    account_id = None
    if account:
        owned = db.get(MT5Account, account)
        if owned and owned.user_id == user.id:
            account_id = owned.id

    report = analytics.full_report(db, user.id, account_id)
    portfolio = analytics.portfolio_totals(db, user.id, account_id)
    trades_q = db.query(Trade).filter_by(user_id=user.id)
    if account_id:
        trades_q = trades_q.filter_by(account_id=account_id)
    open_trades = trades_q.filter_by(status="open").order_by(Trade.open_time.desc()).all()
    pending_orders = trades_q.filter_by(status="pending").all()
    signals = db.query(Signal).order_by(Signal.created_at.desc()).limit(8).all()
    biases = {b.symbol: b for b in db.query(MarketBias).all()}
    news = (
        db.query(EconomicEvent)
        .filter(EconomicEvent.event_time >= utcnow())
        .order_by(EconomicEvent.event_time)
        .limit(6)
        .all()
    )
    notifications = (
        db.query(Notification).filter_by(user_id=user.id).order_by(Notification.id.desc()).limit(10).all()
    )
    unread = db.query(Notification).filter_by(user_id=user.id, read=False).count()
    vps = db.query(VPSStatus).filter_by(user_id=user.id).first()
    tg = db.query(TelegramSettings).filter_by(user_id=user.id).first()
    accounts = db.query(MT5Account).filter_by(user_id=user.id).all()
    plan = current_plan(db, user.id)
    # v5.161 — the kill-switch card per account: shows and counts, never clears
    from app.services.kill_switch import cards as guard_cards_for

    guard_cards = guard_cards_for(db, [a for a in accounts if not account_id or a.id == account_id])

    # Workstation command-center data
    from app.routers.workspace import MACRO_SYMBOLS, current_session, news_risk, radar_rows
    from app.services.market_time import current_session_v3

    from app.services.scanner import bias_freshness

    all_bias = db.query(MarketBias).all()
    tracked = [b.symbol for b in all_bias]
    radar = radar_rows(db, [s for s in tracked if s not in MACRO_SYMBOLS], user.id)[:6]
    # FRESHNESS LAW: stale biases carry no vote in any aggregate — a
    # 16-day-old BULLISH must not tint "Market truth" or the macro chips.
    fresh_bias = [b for b in all_bias if bias_freshness(b, b.symbol)[0] is not None]
    stale_bias_n = len(all_bias) - len(fresh_bias)
    macro_chips = {b.symbol: b for b in fresh_bias if b.symbol in MACRO_SYMBOLS}
    directional = [b for b in fresh_bias if b.trend != "neutral"]
    bulls = sum(1 for b in directional if b.trend == "bullish")
    overall_bias = ("BULLISH" if bulls > len(directional) / 2 else "BEARISH") if directional \
        else ("STALE" if stale_bias_n and not fresh_bias else "NEUTRAL")
    brain_conf = round(sum(b.confidence for b in directional) / len(directional)) if directional else 0
    # Prefer the latest approved signal with a real council vote (v18);
    # v7 signals carry gates, not council votes.
    recent_approved = (
        db.query(Signal).filter(Signal.status.in_(["approved", "executed"]))
        .order_by(Signal.created_at.desc()).limit(10).all()
    )
    latest_approved = next(
        (s for s in recent_approved if (s.council_votes or {}).get("total")),
        recent_approved[0] if recent_approved else None,
    )
    risk_level, next_ev = news_risk(db)

    # Data freshness — the dashboard must say how old its truths are.
    from sqlalchemy import func

    last_heartbeat = db.query(func.max(MT5Account.last_heartbeat_at)).filter(
        MT5Account.user_id == user.id).scalar()
    last_bias = db.query(func.max(MarketBias.updated_at)).scalar()
    bulls = sum(1 for b in directional if b.trend == "bullish")
    bears = sum(1 for b in directional if b.trend == "bearish")
    neutrals = sum(1 for b in fresh_bias if b.trend == "neutral")

    return templates.TemplateResponse(
        request,
        "dash/dashboard.html",
        {
            "user": user,
            "active": "dashboard",
            "report": report,
            "portfolio": portfolio,
            "open_trades": open_trades,
            "pending_orders": pending_orders,
            "signals": signals,
            "bias_symbols": BIAS_SYMBOLS,
            "biases": biases,
            "news": news,
            "notifications": notifications,
            "unread": unread,
            "vps": vps,
            "telegram_ok": bool(tg and tg.verified),
            "accounts": accounts,
            "guard_cards": guard_cards,
            "plan": plan,
            "now": utcnow(),
            "radar": radar,
            "macro_chips": macro_chips,
            "overall_bias": overall_bias,
            "brain_conf": brain_conf,
            "latest_approved": latest_approved,
            "risk_level": risk_level,
            "next_ev": next_ev,
            # v5.248 — a pure display: the badge reads session-clock-v3, so an open Sunday evening no
            # longer says WEEKEND. Recorders keep session-clock-v2 (market_time.session_of).
            "session_name": current_session_v3(),
            "account_id": account_id,
            "last_heartbeat": last_heartbeat,
            "last_bias": last_bias,
            "bulls": bulls,
            "bears": bears,
            "neutrals": neutrals,
            "stale_bias_n": stale_bias_n,
        },
    )


@router.post("/notifications/read-all")
def mark_notifications_read(db: Session = Depends(get_db), user: User = Depends(current_user)):
    db.query(Notification).filter_by(user_id=user.id, read=False).update({"read": True})
    db.commit()
    return RedirectResponse("/dashboard", status_code=302)
