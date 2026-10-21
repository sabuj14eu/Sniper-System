"""STOCK HUNTER — the dashboard pages (session auth). READ-ONLY over the
sh_* tables the stockhunter service writes, except two audited writes:
the user's own subscription row and the admin's config reload.

There is no POST here that touches a scan, a signal, an alert's
delivery, an executor or an account. The platform observes; the
service scans; nobody trades (Iron Rule 1, plan §2.4).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import admin_user, current_user
from app.models.user import User
from app.services.audit import audit
from app.templating import templates

router = APIRouter(tags=["stocks"])

FAMILIES = ("BREAKOUT_RVOL", "BREAKDOWN_RVOL", "GAP_CONTINUATION", "VOLATILITY_EXPANSION")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _strip(db: Session, now: datetime) -> dict:
    """The header strip every Stock Hunter page carries."""
    from stockhunter.config import ConfigError
    from stockhunter.health import service_health
    from stockhunter.readmodel import config_effective, latest_complete_run, latest_run, run_dict
    from stockhunter.settings import get_sh_settings

    s = get_sh_settings()
    try:
        cfg = config_effective()
    except ConfigError as exc:
        cfg = {"version": "—", "validated": False, "families": {}, "error": str(exc)}
    run = latest_complete_run(db)
    newest = latest_run(db)
    return {"health": service_health(db, now, s), "cfg": cfg, "sh": s,
            "run": run_dict(run) if run else None, "newest_run": run_dict(newest) if newest else None,
            "families": FAMILIES, "now": now}


def _page(request: Request, db: Session, user: User, name: str, active: str, **ctx) -> HTMLResponse:
    now = _now()
    return templates.TemplateResponse(request, f"dash/stocks/{name}.html",
                                      {"user": user, "active": active, **_strip(db, now), **ctx})


def _f(v: str | None) -> float | None:
    try:
        return float(v) if v not in (None, "") else None
    except ValueError:
        return None


@router.get("/stocks", response_class=HTMLResponse)
def screener(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from stockhunter.readmodel import candidates, dashboard_counts, top_reject_reasons

    p = request.query_params
    now = _now()
    sort = p.get("sort", "score")
    order = "asc" if p.get("order") == "asc" else "desc"
    status = p.get("status", "QUALIFIED,MISSED,CANDIDATE")
    rows, total, run = candidates(
        db, now, run_id=p.get("run") or None, direction=p.get("direction", ""), family=p.get("family", ""),
        status=status, min_score=_f(p.get("min_score")), min_rvol=_f(p.get("min_rvol")), min_pct=_f(p.get("min_pct")),
        min_dollar=(_f(p.get("min_dollar_m")) or 0) * 1e6 if p.get("min_dollar_m") else None, min_rr=_f(p.get("min_rr")),
        tier=p.get("tier", ""), confirmed_only=p.get("confirmed") == "1", q=p.get("q", ""), sort=sort, order=order,
        limit=int(p.get("limit", 200) or 200), offset=int(p.get("offset", 0) or 0))
    params = {k: v for k, v in p.items() if v not in ("", None) and k not in ("sort", "order")}
    return _page(request, db, user, "index", "stocks", rows=rows, total=total, params=params, sort=sort, order=order,
                 status=status, counts=dashboard_counts(db, run), reject_reasons=top_reject_reasons(db, run))


@router.get("/stocks/candidate/{run_id}/{symbol}/{family}", response_class=HTMLResponse)
def candidate_page(run_id: str, symbol: str, family: str, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(current_user)):
    from stockhunter.readmodel import candidate_detail

    d = candidate_detail(db, run_id, symbol.upper(), family, _now())
    return _page(request, db, user, "candidate", "stocks", cand=d, symbol=symbol.upper(), family=family, run_id=run_id)


@router.get("/stocks/signals", response_class=HTMLResponse)
def signals_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from stockhunter.readmodel import signals

    p = request.query_params
    since = None
    if p.get("days"):
        since = _now() - timedelta(days=int(p["days"]))
    rows, total = signals(db, _now(), status=p.get("status", ""), since=since, direction=p.get("direction", ""),
                          family=p.get("family", ""), q=p.get("q", ""), limit=int(p.get("limit", 200) or 200),
                          offset=int(p.get("offset", 0) or 0))
    return _page(request, db, user, "signals", "stocks_signals", rows=rows, total=total,
                 params={k: v for k, v in p.items() if v})


@router.get("/stocks/signal/{signal_id}", response_class=HTMLResponse)
def signal_page(signal_id: str, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from stockhunter.readmodel import signal_detail

    d = signal_detail(db, signal_id, _now(), viewer_user_id=user.id, is_admin=bool(user.is_admin))
    return _page(request, db, user, "signal", "stocks_signals", sig=d, signal_id=signal_id)


@router.get("/stocks/signal/{signal_id}/card", response_class=HTMLResponse)
def signal_card(signal_id: str, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """The pending-order CARD (5.176): one page, information only, read from the signal's own record."""
    from stockhunter.readmodel import trade_card

    d = trade_card(db, signal_id, _now())
    return _page(request, db, user, "card", "stocks_signals", sig=d, signal_id=signal_id)


@router.get("/stocks/cards", response_class=HTMLResponse)
def cards_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """The session's pending-order cards on one page (5.177). Information only."""
    from stockhunter.readmodel import session_cards

    return _page(request, db, user, "cards", "stocks_cards",
                 page=session_cards(db, _now(), show_all=request.query_params.get("all") == "1"))


@router.get("/stocks/alerts", response_class=HTMLResponse)
def alerts_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from stockhunter.readmodel import alerts_for, cap_usage
    from stockhunter.settings import get_sh_settings

    p = request.query_params
    recipient = p.get("recipient", "me")
    rows, total = alerts_for(db, user.id, bool(user.is_admin), status=p.get("status", ""), recipient=recipient,
                             limit=int(p.get("limit", 200) or 200), offset=int(p.get("offset", 0) or 0))
    return _page(request, db, user, "alerts", "stocks_alerts", rows=rows, total=total,
                 cap=cap_usage(db, user.id, _now(), get_sh_settings().daily_cap), recipient=recipient,
                 status=p.get("status", ""), msg=p.get("msg"))


@router.get("/stocks/settings", response_class=HTMLResponse)
def settings_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from app.models.platform import TelegramSettings
    from app.models.user import AuditLog
    from stockhunter.models import ShSubscription
    from stockhunter.readmodel import cap_usage
    from stockhunter.settings import get_sh_settings

    sub = db.query(ShSubscription).filter_by(user_id=user.id).first()
    tg = db.query(TelegramSettings).filter_by(user_id=user.id).first()
    audits = (db.query(AuditLog).filter(AuditLog.user_id == user.id, AuditLog.action == "stock_hunter_subscription")
              .order_by(AuditLog.created_at.desc()).limit(10).all())
    return _page(request, db, user, "settings", "stocks_settings", sub=sub, tg=tg, audits=audits,
                 cap=cap_usage(db, user.id, _now(), get_sh_settings().daily_cap), msg=request.query_params.get("msg"))


@router.post("/stocks/settings")
async def settings_save(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from stockhunter.models import ShSubscription
    from stockhunter.settings import get_sh_settings

    form = await request.form()
    ceiling = int(get_sh_settings().daily_cap)
    sub = db.query(ShSubscription).filter_by(user_id=user.id).first()
    if sub is None:
        sub = ShSubscription(user_id=user.id)
        db.add(sub)
    sub.enabled = form.get("enabled") == "on"
    sub.directions = [d for d in ("BUY", "SELL") if form.get(f"dir_{d}") == "on"] or ["BUY", "SELL"]
    sub.families = [f for f in FAMILIES if form.get(f"fam_{f}") == "on"]
    if len(sub.families) == len(FAMILIES):
        sub.families = []
    try:
        sub.min_score = max(0.0, min(100.0, float(form.get("min_score") or 0)))
    except ValueError:
        sub.min_score = 0.0
    try:
        wanted = int(form.get("max_per_day") or ceiling)
    except ValueError:
        wanted = ceiling
    # Decision 5: the ceiling can be lowered by the user, never raised.
    sub.max_per_day = max(1, min(wanted, ceiling))
    sub.updated_at = _now()
    audit(db, "stock_hunter_subscription",
          f"enabled={sub.enabled} directions={sub.directions} families={sub.families or 'all'} "
          f"min_score={sub.min_score} max_per_day={sub.max_per_day} (ceiling {ceiling})",
          user_id=user.id, request=request, commit=False)
    db.commit()
    return RedirectResponse("/stocks/settings?msg=Saved", status_code=302)


@router.post("/stocks/settings/test")
def settings_test(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """A clearly labelled TEST message to the user's OWN Telegram — the
    one write the alerts page allows. Not an alert, not a signal."""
    from app.models.platform import TelegramSettings
    from app.security import decrypt_secret
    from app.services.notify import send_telegram

    tg = db.query(TelegramSettings).filter_by(user_id=user.id).first()
    if not tg or not tg.bot_token_enc or not tg.chat_id:
        return RedirectResponse("/stocks/settings?msg=Connect Telegram first (Settings → Telegram).", status_code=302)
    ok = send_telegram(decrypt_secret(tg.bot_token_enc), tg.chat_id,
                       "🔎 <b>STOCK HUNTER — TEST MESSAGE</b>\nThis is a connectivity test, not an alert. "
                       "Stock Hunter alerts are RESEARCH / NON-EXECUTABLE.")
    audit(db, "stock_hunter_test_message", "sent" if ok else "failed", user_id=user.id, request=request)
    return RedirectResponse(f"/stocks/settings?msg={'Test message sent ✅' if ok else 'Send failed — check your Telegram settings.'}",
                            status_code=302)


@router.get("/stocks/performance", response_class=HTMLResponse)
def performance_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from stockhunter.readmodel import performance

    p = request.query_params
    d_from = date.fromisoformat(p["from"]) if p.get("from") else None
    d_to = date.fromisoformat(p["to"]) if p.get("to") else None
    from stockhunter.readmodel import performance_7d, report_as_of

    r7_now = report_as_of(d_to) if d_to else _now()      # 5.184: the seven-day block ends on ?to= when given (the day-eight reading)
    return _page(request, db, user, "performance", "stocks_performance", perf=performance(db, d_from, d_to), r7=performance_7d(db, r7_now),
                 d_from=p.get("from", ""), d_to=p.get("to", ""))


@router.get("/stocks/universe", response_class=HTMLResponse)
def universe_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from stockhunter.config import load_universe_rule
    from stockhunter.readmodel import universe_dates, universe_rows, universe_summary

    p = request.query_params
    d = date.fromisoformat(p["date"]) if p.get("date") else None
    rows, total, d = universe_rows(db, d, admitted=p.get("admitted", ""), q=p.get("q", ""),
                                   limit=int(p.get("limit", 500) or 500), offset=int(p.get("offset", 0) or 0))
    try:
        rule = load_universe_rule()
    except Exception as exc:  # noqa: BLE001 — the page says the rule is unreadable
        rule = {"error": str(exc)}
    return _page(request, db, user, "universe", "stocks_universe", rows=rows, total=total, session_date=d,
                 dates=universe_dates(db), summary=universe_summary(db, d) if d else None, rule=rule,
                 admitted=p.get("admitted", ""), q=p.get("q", ""))


@router.get("/stocks/runs", response_class=HTMLResponse)
def runs_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from stockhunter.readmodel import runs

    return _page(request, db, user, "runs", "stocks", runs=runs(db, int(request.query_params.get("limit", 100) or 100)))


# ── admin ───────────────────────────────────────────────────────────────

@router.get("/admin/stocks", response_class=HTMLResponse)
def admin_stocks(request: Request, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    from stockhunter.alerts import outbox_counts
    from stockhunter.models import ShConfigVersion, ShHeartbeat, ShProviderEvent
    from stockhunter.readmodel import alerts_for, runs

    now = _now()
    strip = _strip(db, now)
    events = db.query(ShProviderEvent).order_by(ShProviderEvent.ts.desc()).limit(50).all()
    beats = db.query(ShHeartbeat).order_by(ShHeartbeat.started_at.desc()).limit(40).all()
    versions = db.query(ShConfigVersion).order_by(ShConfigVersion.loaded_at.desc()).limit(10).all()
    op_alerts, _ = alerts_for(db, None, True, recipient="operator", limit=30)
    return templates.TemplateResponse(request, "admin/stocks.html", {
        "user": user, "active": "stocks", **strip, "events": events, "beats": beats, "versions": versions,
        "outbox": outbox_counts(db), "runs": runs(db, 20), "op_alerts": op_alerts,
        "msg": request.query_params.get("msg")})


@router.post("/admin/stocks/config/reload")
def admin_config_reload(request: Request, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    """Load the tracked YAML as a NEW version row. Never edits a family in
    place; never flips `validated` (the loader refuses that)."""
    from stockhunter.config import ConfigError, ensure_config_version, load_thresholds

    try:
        cfg = load_thresholds()
        version = ensure_config_version(db, cfg, note=f"reloaded by admin {user.id}")
        audit(db, "stock_hunter_config_reload", f"version {version}", user_id=user.id, actor="admin", request=request)
        msg = f"Config version {version} loaded"
    except ConfigError as exc:
        audit(db, "stock_hunter_config_reload", f"REFUSED: {exc}", user_id=user.id, actor="admin", request=request)
        msg = f"Refused: {exc}"
    return RedirectResponse(f"/admin/stocks?msg={msg}", status_code=302)
