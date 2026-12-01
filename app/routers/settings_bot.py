"""Bot settings, symbol management, risk manager (with the emergency-stop
flag — a platform record no executor reads, see services/stop_flag). Every
change is audited — risk is never widened silently (Iron Rule 3)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from app.models.trading import BotSettings, RiskLimits, SymbolSetting
from app.models.user import User, utcnow
from app.services.audit import audit
from app.services import stop_flag
from app.services.notify import notify_user
from app.templating import templates

router = APIRouter(tags=["bot-settings"])


def _page(request: Request, name: str, user: User, active: str, **ctx):
    return templates.TemplateResponse(request, f"dash/{name}.html", {"user": user, "active": active, **ctx})


BOTS = {"v18": "v18 Brain (council)", "v7": "v7 Bot (mechanical)"}


@router.get("/bot")
def bot_page(request: Request, bot: str = "v18", db: Session = Depends(get_db),
             user: User = Depends(current_user)):
    bot = bot if bot in BOTS else "v18"
    settings = db.query(BotSettings).filter_by(user_id=user.id, bot=bot).first()
    if settings is None:
        settings = BotSettings(user_id=user.id, bot=bot)
        db.add(settings)
        db.commit()
    return _page(request, "bot", user, "bot", s=settings, bots=BOTS, bot=bot)


@router.post("/bot/save")
async def bot_save(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    form = await request.form()
    bot = form.get("bot", "v18")
    bot = bot if bot in BOTS else "v18"
    s = (db.query(BotSettings).filter_by(user_id=user.id, bot=bot).first()
         or BotSettings(user_id=user.id, bot=bot))
    db.add(s)

    changes = []

    def set_field(field, value):
        old = getattr(s, field)
        if old != value:
            changes.append(f"{field}: {old} -> {value}")
            setattr(s, field, value)

    set_field("trading_mode", form.get("trading_mode", "demo"))
    set_field("risk_level", form.get("risk_level", "low"))
    set_field("lot_size", float(form.get("lot_size", 0.01) or 0.01))
    set_field("max_trades", int(form.get("max_trades", 5) or 5))
    set_field("max_daily_loss", float(form.get("max_daily_loss", 3) or 3))
    set_field("max_daily_profit", float(form.get("max_daily_profit", 0) or 0))
    set_field("max_drawdown", float(form.get("max_drawdown", 10) or 10))
    set_field("max_open_positions", int(form.get("max_open_positions", 3) or 3))
    set_field("max_slippage", float(form.get("max_slippage", 2) or 2))
    set_field("sessions", {
        "asia": "session_asia" in form,
        "london": "session_london" in form,
        "newyork": "session_newyork" in form,
        "weekend_crypto": "session_weekend" in form,
    })
    for flag in ("news_filter", "spread_filter", "auto_close_friday", "trailing_stop", "break_even", "partial_close"):
        set_field(flag, flag in form)

    if changes:
        audit(db, "setting_change", f"bot[{bot}]: " + "; ".join(changes),
              user_id=user.id, request=request, commit=False)
    db.commit()
    return RedirectResponse(f"/bot?bot={bot}", status_code=302)


# --- symbols ---------------------------------------------------------------


@router.get("/symbols")
def symbols_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    symbols = db.query(SymbolSetting).filter_by(user_id=user.id).order_by(SymbolSetting.is_custom, SymbolSetting.id).all()
    return _page(request, "symbols", user, "symbols", symbols=symbols)


@router.post("/symbols/save")
async def symbols_save(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    form = await request.form()
    for row in db.query(SymbolSetting).filter_by(user_id=user.id).all():
        row.enabled = f"sym_{row.id}" in form
    audit(db, "setting_change", "symbol toggles", user_id=user.id, request=request, commit=False)
    db.commit()
    return RedirectResponse("/symbols", status_code=302)


@router.post("/symbols/add")
def symbols_add(request: Request, symbol: str = Form(...), db: Session = Depends(get_db),
                user: User = Depends(current_user)):
    sym = symbol.strip().upper()[:20]
    if sym and not db.query(SymbolSetting).filter_by(user_id=user.id, symbol=sym).first():
        db.add(SymbolSetting(user_id=user.id, symbol=sym, is_custom=True))
        audit(db, "setting_change", f"custom symbol {sym}", user_id=user.id, request=request, commit=False)
        db.commit()
    return RedirectResponse("/symbols", status_code=302)


@router.post("/symbols/{sid}/delete")
def symbols_delete(sid: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    row = db.get(SymbolSetting, sid)
    if row and row.user_id == user.id and row.is_custom:
        db.delete(row)
        db.commit()
    return RedirectResponse("/symbols", status_code=302)


# --- risk manager ----------------------------------------------------------


@router.get("/risk")
def risk_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    limits = db.query(RiskLimits).filter_by(user_id=user.id).first()
    if limits is None:
        limits = RiskLimits(user_id=user.id)
        db.add(limits)
        db.commit()

    # Live gauges
    from app.models.trading import MT5Account, Trade
    from app.services import analytics

    today = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    closed_today = (
        db.query(Trade)
        .filter(Trade.user_id == user.id, Trade.status == "closed", Trade.close_time >= today)
        .order_by(Trade.close_time).all()
    )
    balance = sum(a.balance for a in db.query(MT5Account).filter_by(user_id=user.id).all())
    day_pnl = sum(t.net_profit for t in closed_today)
    day_loss_pct = round(max(0.0, -day_pnl) / balance * 100, 2) if balance else 0.0
    streak = 0
    for t in reversed(closed_today):
        if t.net_profit < 0:
            streak += 1
        else:
            break
    all_closed = analytics.closed_trades(db, user.id)
    baseline = round(balance - sum(t.net_profit for t in all_closed), 2) if balance > 0 else 0.0
    dd = analytics.current_drawdown(all_closed, baseline)
    gauges = {
        "day_loss_pct": day_loss_pct,
        "day_pnl": round(day_pnl, 2),
        "drawdown": dd[0] if dd else 0.0,
        "exposure_lots": round(sum(t.lots for t in db.query(Trade).filter_by(user_id=user.id, status="open").all()), 2),
        "streak": streak,
    }
    return _page(request, "risk", user, "risk", r=limits, g=gauges,
                 stop_flag_truth=stop_flag.TRUTH, stop_flag_real_stop=stop_flag.REAL_STOP)


@router.post("/risk/save")
def risk_save(
    request: Request,
    daily_loss_limit: float = Form(...),
    weekly_loss_limit: float = Form(...),
    monthly_loss_limit: float = Form(...),
    max_consecutive_losses: int = Form(...),
    max_exposure: float = Form(...),
    max_lots: float = Form(...),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    r = db.query(RiskLimits).filter_by(user_id=user.id).first() or RiskLimits(user_id=user.id)
    db.add(r)
    changes = []
    for field, value in [
        ("daily_loss_limit", daily_loss_limit), ("weekly_loss_limit", weekly_loss_limit),
        ("monthly_loss_limit", monthly_loss_limit), ("max_consecutive_losses", max_consecutive_losses),
        ("max_exposure", max_exposure), ("max_lots", max_lots),
    ]:
        old = getattr(r, field)
        if old != value:
            changes.append(f"{field}: {old} -> {value}")
            setattr(r, field, value)
    if changes:
        audit(db, "risk_change", "; ".join(changes), user_id=user.id, request=request, commit=False)
    db.commit()
    return RedirectResponse("/risk", status_code=302)


@router.post("/risk/emergency-stop")
def emergency_stop(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    r = db.query(RiskLimits).filter_by(user_id=user.id).first() or RiskLimits(user_id=user.id)
    db.add(r)
    r.emergency_stop = True
    r.emergency_stop_at = utcnow()
    # RM-01 (v5.239): the words say what the flag is. Behaviour unchanged.
    audit(db, "risk_change", stop_flag.AUDIT_SET, user_id=user.id, request=request, commit=False)
    notify_user(db, user.id, "system", stop_flag.NOTIFY_SET_TITLE,
                stop_flag.NOTIFY_SET_BODY, commit=False)
    db.commit()
    return RedirectResponse("/risk", status_code=302)


@router.post("/risk/resume")
def risk_resume(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    r = db.query(RiskLimits).filter_by(user_id=user.id).first()
    if r:
        r.emergency_stop = False
        audit(db, "risk_change", stop_flag.AUDIT_CLEARED, user_id=user.id, request=request, commit=False)
        db.commit()
    return RedirectResponse("/risk", status_code=302)
