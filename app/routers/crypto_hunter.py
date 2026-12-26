"""CRYPTO HUNTER — the dashboard pages (session auth), at /crypto-hunter/*
(the /crypto path belongs to the existing Crypto Analysis page). READ-ONLY
over the ch_* tables the cryptohunter service writes, except the audited
writes a user may make to their OWN rows: the alert subscription, the
investment watchlist and its thesis revisions, and the admin's config
reload and operator switches.

There is no POST here that touches a scan, a signal, an alert's delivery,
an exchange, an executor or an account. The platform observes; the
service scans; nobody trades.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import admin_user, current_user
from app.models.user import User
from app.services.audit import audit
from app.templating import templates

router = APIRouter(tags=["crypto-hunter"])
PREFIX = "/crypto-hunter"
FAMILIES = ("PULLBACK_LIMIT", "BREAKOUT_STOP", "RANGE_EDGE_LIMIT")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _cfg():
    from cryptohunter.config import ConfigError
    from cryptohunter.readmodel import config_effective

    try:
        return config_effective()
    except ConfigError as exc:
        return {"version": "—", "validated": False, "families": {}, "error": str(exc), "limits": {}, "sessions": None}


def _strip(db: Session, now: datetime) -> dict:
    from cryptohunter.health import service_health
    from cryptohunter.readmodel import latest_complete_run, latest_run, run_dict
    from cryptohunter.settings import get_ch_settings

    s = get_ch_settings()
    cfg = _cfg()
    run = latest_complete_run(db)
    newest = latest_run(db)
    return {"health": service_health(db, now, s, cfg), "cfg": cfg, "ch": s, "run": run_dict(run) if run else None,
            "newest_run": run_dict(newest) if newest else None, "families": FAMILIES, "now": now, "prefix": PREFIX}


def _page(request: Request, db: Session, user: User, name: str, active: str, **ctx) -> HTMLResponse:
    now = _now()
    return templates.TemplateResponse(request, f"dash/cryptohunter/{name}.html", {"user": user, "active": active, **_strip(db, now), **ctx})


def _f(v):
    try:
        return float(v) if v not in (None, "") else None
    except ValueError:
        return None


@router.get(PREFIX, response_class=HTMLResponse)
def screener(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from cryptohunter.readmodel import candidates, dashboard_counts, top_reject_reasons

    p = request.query_params
    sort = p.get("sort", "score")
    order = "asc" if p.get("order") == "asc" else "desc"
    status = p.get("status", "QUALIFIED,CONFLICT_REVIEW,WAITING_CONFIRMATION,GATE_FAIL,MISSED,WAIT_ENTRY,DAY_LIMIT")
    rows, total, run = candidates(db, _now(), run_id=p.get("run") or None, direction=p.get("direction", ""), family=p.get("family", ""), status=status,
                                  min_score=_f(p.get("min_score")), min_rvol=_f(p.get("min_rvol")), min_rr_net=_f(p.get("min_rr_net")), q=p.get("q", ""),
                                  sort=sort, order=order, limit=int(p.get("limit", 200) or 200), offset=int(p.get("offset", 0) or 0))
    params = {k: v for k, v in p.items() if v not in ("", None) and k not in ("sort", "order")}
    return _page(request, db, user, "index", "ch", rows=rows, total=total, params=params, sort=sort, order=order, status=status,
                 counts=dashboard_counts(db, run), reject_reasons=top_reject_reasons(db, run))


@router.get(PREFIX + "/candidate/{run_id}/{symbol}/{family}", response_class=HTMLResponse)
def candidate_page(run_id: str, symbol: str, family: str, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from cryptohunter.readmodel import candidate_detail

    return _page(request, db, user, "candidate", "ch", cand=candidate_detail(db, run_id, symbol.upper(), family, _now()), symbol=symbol.upper(),
                 family=family, run_id=run_id)


@router.get(PREFIX + "/cards", response_class=HTMLResponse)
def cards_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from cryptohunter.readmodel import session_cards

    return _page(request, db, user, "cards", "ch_cards", page=session_cards(db, _now(), show_all=request.query_params.get("all") == "1"))


@router.get(PREFIX + "/signals", response_class=HTMLResponse)
def signals_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from cryptohunter.readmodel import signals

    p = request.query_params
    since = until = None
    if p.get("from"):
        since = datetime.fromisoformat(p["from"]).replace(tzinfo=timezone.utc)
    if p.get("to"):
        until = datetime.fromisoformat(p["to"]).replace(tzinfo=timezone.utc) + timedelta(days=1)
    if p.get("days") and not since:
        since = _now() - timedelta(days=int(p["days"]))
    rows, total = signals(db, _now(), status=p.get("status", ""), since=since, until=until, direction=p.get("direction", ""), family=p.get("family", ""),
                          session=p.get("session", ""), data_label=p.get("data_label", ""), regime=p.get("regime", ""), q=p.get("q", ""),
                          include_synthetic=p.get("synthetic", "1") != "0", limit=int(p.get("limit", 200) or 200), offset=int(p.get("offset", 0) or 0))
    return _page(request, db, user, "signals", "ch_signals", rows=rows, total=total, params={k: v for k, v in p.items() if v})


@router.get(PREFIX + "/signal/{signal_id}", response_class=HTMLResponse)
def signal_page(signal_id: str, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from cryptohunter.readmodel import signal_detail

    return _page(request, db, user, "signal", "ch_signals", sig=signal_detail(db, signal_id, _now(), viewer_user_id=user.id, is_admin=bool(user.is_admin)),
                 signal_id=signal_id)


@router.get(PREFIX + "/signal/{signal_id}/card", response_class=HTMLResponse)
def signal_card(signal_id: str, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from cryptohunter.readmodel import trade_card

    return _page(request, db, user, "card", "ch_cards", sig=trade_card(db, signal_id, _now()), signal_id=signal_id)


@router.get(PREFIX + "/alerts", response_class=HTMLResponse)
def alerts_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from cryptohunter.readmodel import alerts_for, cap_usage
    from cryptohunter.settings import get_ch_settings

    p = request.query_params
    s = get_ch_settings()
    recipient = p.get("recipient", "me")
    rows, total = alerts_for(db, user.id, bool(user.is_admin), status=p.get("status", ""), recipient=recipient, limit=int(p.get("limit", 200) or 200),
                             offset=int(p.get("offset", 0) or 0))
    return _page(request, db, user, "alerts", "ch_alerts", rows=rows, total=total, cap=cap_usage(db, user.id, _now(), s.daily_cap, s.new_per_day_scanner),
                 recipient=recipient, status=p.get("status", ""), msg=p.get("msg"))


@router.get(PREFIX + "/performance", response_class=HTMLResponse)
def performance_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from cryptohunter.readmodel import performance, performance_7d, report_as_of

    p = request.query_params
    d_from = date.fromisoformat(p["from"]) if p.get("from") else None
    d_to = date.fromisoformat(p["to"]) if p.get("to") else None
    r7_now = report_as_of(d_to) if d_to else _now()
    return _page(request, db, user, "performance", "ch_performance", perf=performance(db, d_from, d_to), r7=performance_7d(db, r7_now),
                 d_from=p.get("from", ""), d_to=p.get("to", ""))


@router.get(PREFIX + "/universe", response_class=HTMLResponse)
def universe_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from cryptohunter.config import load_universe_rule
    from cryptohunter.history import coverage_rows
    from cryptohunter.readmodel import universe_rows, universe_snapshots, universe_summary

    p = request.query_params
    rows, total, sid = universe_rows(db, p.get("snapshot") or None, admitted=p.get("admitted", ""), q=p.get("q", ""), limit=int(p.get("limit", 500) or 500),
                                     offset=int(p.get("offset", 0) or 0))
    try:
        rule = load_universe_rule()
    except Exception as exc:  # noqa: BLE001
        rule = {"error": str(exc)}
    return _page(request, db, user, "universe", "ch_universe", rows=rows, total=total, snapshot_id=sid, snapshots=universe_snapshots(db),
                 summary=universe_summary(db, sid) if sid else None, rule=rule, admitted=p.get("admitted", ""), q=p.get("q", ""),
                 coverage=coverage_rows(db) if p.get("coverage") == "1" else None)


@router.get(PREFIX + "/settings", response_class=HTMLResponse)
def settings_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from app.models.platform import TelegramSettings
    from app.models.user import AuditLog
    from cryptohunter.models import ChSubscription
    from cryptohunter.readmodel import cap_usage, config_changes, config_versions
    from cryptohunter.settings import get_ch_settings

    s = get_ch_settings()
    sub = db.query(ChSubscription).filter_by(user_id=user.id).first()
    tg = db.query(TelegramSettings).filter_by(user_id=user.id).first()
    audits = (db.query(AuditLog).filter(AuditLog.user_id == user.id, AuditLog.action == "crypto_hunter_subscription").order_by(AuditLog.created_at.desc()).limit(10).all())
    return _page(request, db, user, "settings", "ch_settings", sub=sub, tg=tg, audits=audits, cap=cap_usage(db, user.id, _now(), s.daily_cap, s.new_per_day_scanner),
                 changes=config_changes(db), versions=config_versions(db), msg=request.query_params.get("msg"))


@router.post(PREFIX + "/settings")
async def settings_save(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from cryptohunter.models import ChSubscription
    from cryptohunter.settings import get_ch_settings

    form = await request.form()
    ceiling = int(get_ch_settings().daily_cap)
    sub = db.query(ChSubscription).filter_by(user_id=user.id).first()
    if sub is None:
        sub = ChSubscription(user_id=user.id)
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
    sub.max_per_day = max(1, min(wanted, ceiling))      # the ceiling can be lowered, never raised
    rb = _f(form.get("risk_budget_quote"))
    sub.risk_budget_quote = max(0.0, rb) if rb is not None else None
    sub.updated_at = _now()
    audit(db, "crypto_hunter_subscription", f"enabled={sub.enabled} directions={sub.directions} families={sub.families or 'all'} min_score={sub.min_score} "
                                            f"max_per_day={sub.max_per_day} (ceiling {ceiling}) risk_budget={sub.risk_budget_quote}", user_id=user.id, request=request, commit=False)
    db.commit()
    return RedirectResponse(PREFIX + "/settings?msg=Saved", status_code=302)


@router.post(PREFIX + "/settings/test")
def settings_test(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """A clearly labelled TEST message to the user's OWN Telegram. Not an alert, not a signal."""
    from app.models.platform import TelegramSettings
    from app.security import decrypt_secret
    from app.services.notify import send_telegram

    tg = db.query(TelegramSettings).filter_by(user_id=user.id).first()
    if not tg or not tg.bot_token_enc or not tg.chat_id:
        return RedirectResponse(PREFIX + "/settings?msg=Connect Telegram first (Settings → Telegram).", status_code=302)
    ok = send_telegram(decrypt_secret(tg.bot_token_enc), tg.chat_id, "🪙 <b>CRYPTO HUNTER — TEST MESSAGE</b>\nThis is a connectivity test, not an alert. "
                                                                   "Crypto Hunter alerts are RESEARCH / NON-EXECUTABLE.")
    audit(db, "crypto_hunter_test_message", "sent" if ok else "failed", user_id=user.id, request=request)
    return RedirectResponse(PREFIX + f"/settings?msg={'Test message sent ✅' if ok else 'Send failed — check your Telegram settings.'}", status_code=302)


@router.get(PREFIX + "/investment", response_class=HTMLResponse)
def investment_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from cryptohunter.config import load_thresholds
    from cryptohunter.investment import research
    from cryptohunter.models import ChUniverse
    from cryptohunter.readmodel import universe_snapshots, watchlist_rows

    p = request.query_params
    symbol = (p.get("symbol") or "").upper().strip()
    cfg = load_thresholds()
    snaps = universe_snapshots(db, 1)
    choices = []
    if snaps:
        choices = [u.symbol for u in db.query(ChUniverse).filter(ChUniverse.snapshot_id == snaps[0]["snapshot_id"], ChUniverse.admitted.is_(True))
                   .order_by(ChUniverse.quote_volume_24h.desc().nulls_last()).all()]
    return _page(request, db, user, "investment", "ch_investment", symbol=symbol, research=research(db, symbol, _now(), cfg) if symbol else None,
                 watchlist=watchlist_rows(db, user.id, _now()), choices=choices, horizons=(cfg.get("investment") or {}).get("horizons") or {},
                 msg=p.get("msg"))


@router.post(PREFIX + "/investment/watch")
async def investment_watch(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from cryptohunter.config import load_thresholds
    from cryptohunter.investment import add_or_revise, research

    form = await request.form()
    symbol = (form.get("symbol") or "").upper().strip()
    if not symbol:
        return RedirectResponse(PREFIX + "/investment?msg=Pick a pair first", status_code=302)
    cfg = load_thresholds()
    snap = research(db, symbol, _now(), cfg)
    asset = snap["asset"]
    item, rev = add_or_revise(db, user.id, asset, symbol, form.get("horizon") or "LONG", form.get("thesis") or "", form.get("evidence") or "",
                              form.get("risks") or "", form.get("invalidation") or "", form.get("verdict") or snap.get("verdict", "FURTHER_RESEARCH"),
                              form.get("reason") or "", f"user:{user.id}", _now(), {k: snap.get(k) for k in ("data_confidence", "verdict", "verdict_reason", "liquidity_class",
                                                                                                             "volatility_class", "history_days", "zones", "as_of")}, cfg)
    audit(db, "crypto_hunter_thesis", f"{asset} rev {rev.seq} horizon={item.horizon} verdict={item.verdict} reason={rev.reason[:80]}", user_id=user.id, request=request, commit=False)
    db.commit()
    return RedirectResponse(PREFIX + f"/investment?symbol={symbol}&msg=Thesis revision {rev.seq} saved", status_code=302)


@router.get(PREFIX + "/runs", response_class=HTMLResponse)
def runs_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from cryptohunter.readmodel import runs

    return _page(request, db, user, "runs", "ch", runs=runs(db, int(request.query_params.get("limit", 100) or 100)))


# ── terminal (v5.297) ───────────────────────────────────────────────────
# A VIEW over what the pages above already show: one screen with a candle chart of the stored CLOSED candles, the
# scanner's own plans drawn on it, and every existing Crypto Hunter page opened as a tab (the SAME route, so a number
# in the terminal is the number on its page). Three GETs, no POST, no write, no second price source.

TERMINAL_TABS = (("screener", "Screener", ""), ("cards", "Cards", "/cards"), ("signals", "Signals", "/signals"),
                 ("performance", "Performance", "/performance"), ("alerts", "Alerts", "/alerts"), ("universe", "Universe", "/universe"),
                 ("investment", "Investment", "/investment"), ("runs", "Runs", "/runs"), ("settings", "Settings", "/settings"))


@router.get(PREFIX + "/terminal", response_class=HTMLResponse)
def terminal_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from cryptohunter import WITNESSES
    from cryptohunter.terminal import ATR_PERIOD, INDICATORS, RSI_PERIOD, RVOL_BASE, SMC_STUDIES, STUDIES, TIMEFRAMES, clean_symbol, perp_address, symbol_of_signal, watchlist

    p = request.query_params
    wl = watchlist(db, _now())
    signal_id = (p.get("signal") or "")[:96]
    symbol = clean_symbol(p.get("symbol", "")) or (symbol_of_signal(db, signal_id) if signal_id else "") or (wl["rows"][0]["symbol"] if wl["rows"] else WITNESSES[0])
    tf = p.get("tf") if p.get("tf") in TIMEFRAMES else "15m"
    from cryptohunter.terminal import live_addresses
    from cryptohunter.terminal_studies import MAX_ITEMS, catalogue

    ws_url, rest_url = live_addresses()
    return _page(request, db, user, "terminal", "ch_terminal", wl=wl, symbol=symbol, tf=tf, signal_id=signal_id, timeframes=TIMEFRAMES, tabs=TERMINAL_TABS,
                 indicators=INDICATORS, atr_period=ATR_PERIOD, ws_url=ws_url, rest_url=rest_url, smc_studies=SMC_STUDIES, rsi_period=RSI_PERIOD, rvol_base=RVOL_BASE,
                 studies=STUDIES, perp_url=perp_address(), study_kinds=catalogue(), study_max=MAX_ITEMS)


@router.get(PREFIX + "/terminal/strip", response_class=HTMLResponse)
def terminal_strip(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """The status strip alone (service · scan · market data · book · config), so the terminal can read it AGAIN while it
    stays open: a status read once at page load is not a statement about now (v5.298). Read-only."""
    return templates.TemplateResponse(request, "dash/cryptohunter/_terminal_strip.html", {"user": user, **_strip(db, _now())}, headers={"Cache-Control": "no-store"})


@router.get(PREFIX + "/terminal/data")
def terminal_data(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """The stored closed candles of ONE pair on up to five timeframes, with the scanner's plans for it. Read-only."""
    from cryptohunter.terminal import DEFAULT_BARS, TIMEFRAMES, chart, clean_symbol, grace_min, pending_states, plans, symbol_of_signal

    p = request.query_params
    now = _now()
    symbol = clean_symbol(p.get("symbol", "")) or (symbol_of_signal(db, p["signal"][:96]) if p.get("signal") else "")
    tfs = [t for t in dict.fromkeys((p.get("tfs") or "15m").split(",")) if t in TIMEFRAMES][:len(TIMEFRAMES)]
    try:
        bars = int(p.get("bars") or DEFAULT_BARS)
    except ValueError:
        bars = DEFAULT_BARS
    cfg = {"freshness": {"candle_grace_min": grace_min()}}          # the YAML is read once per request, not once per pane
    return JSONResponse({"symbol": symbol, "as_of": now.isoformat(), "executable": False, "charts": {t: chart(db, symbol, t, now, bars, cfg) for t in tfs},
                         "plans": plans(db, symbol, now), "pending": pending_states(db, symbol, now)}, headers={"Cache-Control": "no-store"})


@router.get(PREFIX + "/terminal/smc")
def terminal_smc(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """The Smart Money studies (smc-v1, copied from the SignalMesh Terminal) of ONE pair on ONE timeframe, computed from
    the stored closed bars when asked. Read-only, display only: nothing is stored and no rule reads the answer."""
    from cryptohunter.terminal import DEFAULT_BARS, clean_symbol, smc

    p = request.query_params
    try:
        bars = int(p.get("bars") or DEFAULT_BARS)
    except ValueError:
        bars = DEFAULT_BARS
    return JSONResponse(smc(db, clean_symbol(p.get("symbol", "")), p.get("tf") or "15m", _now(), bars), headers={"Cache-Control": "no-store"})


@router.get(PREFIX + "/terminal/watchlist")
def terminal_watchlist(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from cryptohunter.terminal import watchlist

    return JSONResponse({"as_of": _now().isoformat(), "executable": False, **watchlist(db, _now())}, headers={"Cache-Control": "no-store"})


# v5.299 — three more readings for the terminal. GET only, read-only, display only: nothing is stored and no rule reads an answer.

@router.get(PREFIX + "/terminal/studies")
def terminal_studies(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """The studies a person added himself (a moving average of his own length, Supertrend, Ichimoku, ADX ...), computed
    on the stored closed bars the chart draws. The request is bounded and an item that cannot be read answers with its
    own error (`terminal_studies.parse_spec`)."""
    from cryptohunter.terminal import DEFAULT_BARS, clean_symbol
    from cryptohunter.terminal_studies import studies

    p = request.query_params
    try:
        bars = int(p.get("bars") or DEFAULT_BARS)
    except ValueError:
        bars = DEFAULT_BARS
    return JSONResponse(studies(db, clean_symbol(p.get("symbol", "")), p.get("tf") or "15m", _now(), bars, (p.get("spec") or "")[:800]),
                        headers={"Cache-Control": "no-store"})


@router.get(PREFIX + "/terminal/overview")
def terminal_overview(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """One pair on every stored timeframe at once, and its moves over fixed spans of stored closed bars. No total, no verdict."""
    from cryptohunter.terminal import clean_symbol
    from cryptohunter.terminal_panels import overview

    return JSONResponse(overview(db, clean_symbol(request.query_params.get("symbol", "")), _now()), headers={"Cache-Control": "no-store"})


@router.get(PREFIX + "/terminal/performance")
def terminal_performance(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """The Performance page's own numbers and the running sum of R of the resolved paper signals. Evidence, not a ranking."""
    from cryptohunter.terminal import clean_symbol
    from cryptohunter.terminal_panels import performance_panel

    return JSONResponse(performance_panel(db, _now(), clean_symbol(request.query_params.get("symbol", ""))), headers={"Cache-Control": "no-store"})


@router.get(PREFIX + "/terminal/volume")
def terminal_volume(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """v5.300 — Volume Profile and Anchored VWAP of one pair, from stored closed bars. MEASUREMENTS (plan 5.3, 5.4):
    levels, no entry, no verdict. GET only, read-only; an anchor or a window that cannot be computed says NOT AVAILABLE."""
    from cryptohunter.terminal import DEFAULT_BARS, clean_symbol
    from cryptohunter.terminal_volume import volume

    p = request.query_params
    try:
        bars = int(p.get("bars") or DEFAULT_BARS)
    except ValueError:
        bars = DEFAULT_BARS
    return JSONResponse(volume(db, clean_symbol(p.get("symbol", "")), p.get("tf") or "15m", _now(), bars, (p.get("profile") or "")[:16], (p.get("anchors") or "")[:120]),
                        headers={"Cache-Control": "no-store"})


@router.get(PREFIX + "/terminal/zigzag")
def terminal_zigzag(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """v5.301 — the ZigZag study as the service RECORDED it (stored pivots, labels, breaks, paper plans). RESEARCH —
    NON-EXECUTABLE. GET only, read-only; nothing is computed from candles; what was not recorded says NOT RECORDED."""
    from cryptohunter.terminal import DEFAULT_BARS, clean_symbol
    from cryptohunter.terminal_zigzag import zigzag

    p = request.query_params
    try:
        bars = int(p.get("bars") or DEFAULT_BARS)
    except ValueError:
        bars = DEFAULT_BARS
    return JSONResponse(zigzag(db, clean_symbol(p.get("symbol", "")), p.get("tf") or "15m", _now(), bars), headers={"Cache-Control": "no-store"})


@router.get(PREFIX + "/terminal/research")
def terminal_research(request: Request, user: User = Depends(current_user)):
    """v5.301 — the "Tester" tab: what the FINISHED history test (P1, P1c) says about one pair and timeframe. It reads
    one file made from the research reports; it runs nothing, has no parameter, and touches no database. Never ranked."""
    from cryptohunter.terminal import clean_symbol
    from cryptohunter.terminal_research import research

    p = request.query_params
    return JSONResponse(research(clean_symbol(p.get("symbol", "")), (p.get("tf") or "15m")[:8]), headers={"Cache-Control": "no-store"})


@router.get(PREFIX + "/terminal/market")
def terminal_market(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """v5.301 — the market overview: every pair of the scanner's NEWEST stored eligibility list with its layer (CORE and
    ACTIVE are labels, not gates) and its measurements against the pair's own earlier lists. It reads `ch_universe` only:
    no request to the exchange, no write. GET only. `view=tags` is the small answer for Market Watch's row tags."""
    from cryptohunter.settings import get_ch_settings
    from cryptohunter.terminal_market import LIST_ROWS_DEFAULT, layers, market

    p, every = request.query_params, float(get_ch_settings().universe_every_h)
    if (p.get("view") or "") == "tags":
        return JSONResponse(layers(db, _now(), every), headers={"Cache-Control": "no-store"})
    try:
        limit = int(p.get("limit") or 1000)
    except ValueError:
        limit = 1000
    return JSONResponse(market(db, _now(), limit, (p.get("layer") or "")[:16], (p.get("q") or "")[:24], p.get("rows") or LIST_ROWS_DEFAULT, every),
                        headers={"Cache-Control": "no-store"})


# ── admin ───────────────────────────────────────────────────────────────

@router.get("/admin/crypto-hunter", response_class=HTMLResponse)
def admin_crypto(request: Request, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    from cryptohunter.alerts import outbox_counts
    from cryptohunter.history import coverage_rows
    from cryptohunter.models import ChBacktestRun, ChControl, ChHeartbeat, ChProviderEvent
    from cryptohunter.readmodel import alerts_for, config_changes, config_versions, runs

    now = _now()
    strip = _strip(db, now)
    events = db.query(ChProviderEvent).order_by(ChProviderEvent.ts.desc()).limit(50).all()
    beats = db.query(ChHeartbeat).order_by(ChHeartbeat.started_at.desc()).limit(40).all()
    op_alerts, _ = alerts_for(db, None, True, recipient="operator", limit=30)
    return templates.TemplateResponse(request, "admin/crypto_hunter.html", {
        "user": user, "active": "crypto_hunter", **strip, "events": events, "beats": beats, "versions": config_versions(db), "changes": config_changes(db, 20),
        "outbox": outbox_counts(db), "runs": runs(db, 20), "op_alerts": op_alerts, "controls": {c.key: c for c in db.query(ChControl).all()},
        "backtests": db.query(ChBacktestRun).order_by(ChBacktestRun.started_at.desc()).limit(10).all(), "coverage": coverage_rows(db)[:60],
        "msg": request.query_params.get("msg")})


@router.post("/admin/crypto-hunter/config/reload")
def admin_config_reload(request: Request, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    from cryptohunter.config import ConfigError, ensure_config_version, load_thresholds

    try:
        cfg = load_thresholds()
        version = ensure_config_version(db, cfg, note=f"reloaded by admin {user.id}", actor=f"admin:{user.id}", reason="tracked YAML reloaded by an admin")
        audit(db, "crypto_hunter_config_reload", f"version {version}", user_id=user.id, actor="admin", request=request)
        msg = f"Config version {version} loaded"
    except ConfigError as exc:
        audit(db, "crypto_hunter_config_reload", f"REFUSED: {exc}", user_id=user.id, actor="admin", request=request)
        msg = f"Refused: {exc}"
    return RedirectResponse(f"/admin/crypto-hunter?msg={msg}", status_code=302)


@router.post("/admin/crypto-hunter/control")
async def admin_control(request: Request, db: Session = Depends(get_db), user: User = Depends(admin_user)):
    """Operator switches: scanner_paused / alerts_paused = on|off, with a reason. Never a threshold, never a signal."""
    from cryptohunter.models import ChControl

    form = await request.form()
    key = form.get("key") or ""
    value = "on" if form.get("value") == "on" else "off"
    reason = (form.get("reason") or "").strip()
    if key not in ("scanner_paused", "alerts_paused"):
        return RedirectResponse("/admin/crypto-hunter?msg=unknown switch", status_code=302)
    if not reason:
        return RedirectResponse("/admin/crypto-hunter?msg=a reason is required", status_code=302)
    row = db.query(ChControl).filter_by(key=key).first()
    if row is None:
        row = ChControl(key=key)
        db.add(row)
    row.value, row.reason, row.actor, row.updated_at = value, reason[:240], f"admin:{user.id}", _now()
    audit(db, "crypto_hunter_control", f"{key}={value}: {reason[:120]}", user_id=user.id, actor="admin", request=request, commit=False)
    db.commit()
    return RedirectResponse(f"/admin/crypto-hunter?msg={key} is now {value}", status_code=302)
