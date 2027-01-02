import asyncio
import hmac
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from starlette.requests import ClientDisconnect

from app import __version__
from app.config import get_settings
from app.database import SessionLocal, init_db
from app.deps import LoginRequired, PageForbidden, login_redirect_handler, page_forbidden_handler
from app.routers import (
    academy,
    account_misc,
    accounts,
    admin,
    api_evidence,
    api_outlook,
    analyst_ledger,
    api_v1,
    auth,
    billing,
    chart,
    crypto_hunter,
    crypto_hunter_api,
    investment,
    crypto_viewer,
    trade_terminal,
    dashboard,
    public,
    factory_page,
    feed,
    terminal_signals,
    evidence_board,
    intel,
    market_outlook,
    planner,
    session_center,
    scanner_page,
    settings_bot,
    source_cards,
    stress_page,
    proving_page,
    ai_chart,
    stocks,
    stocks_api,
    strategy_lab,
    trading,
    turning_points,
    webhooks,
    workspace,
)
from app.templating import templates

def _run_sweep_once():
    """One synchronous sweep on its own DB session — called via
    asyncio.to_thread so the event loop keeps serving requests."""
    from app.services import sweeper

    db = SessionLocal()
    try:
        with sweeper.timed():                    # v5.226 — how long this sweep took and where (reads a stack; changes no step)
            sweeper.run_sweep(db)
    finally:
        db.close()


async def _sweeper_loop():
    # v4.82 (bot-session perf order #2/#3). Two fixes in one:
    # - run_sweep is SYNCHRONOUS and ran directly on the asyncio event
    #   loop — while it swept (collector over every symbol × lane,
    #   resolver, management emit, retention delete), EVERY request on
    #   the site queued behind it. That is the measured symptom:
    #   timeouts at 0.35% CPU. It now runs in a worker thread.
    # - with uvicorn --workers N, every worker would start its own loop
    #   and sweep in parallel. A non-blocking flock elects exactly one:
    #   the winner sweeps for the life of the process, the others serve
    #   requests only. If the winner dies, its lock dies with it and a
    #   restart re-elects.
    import fcntl

    lock_file = open("/tmp/brotherbot-sweeper.lock", "a+")
    try:
        fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        logging.getLogger("brotherbot.sweeper").info(
            "another worker holds the sweeper lock — this worker serves "
            "requests only")
        return
    logging.getLogger("brotherbot.sweeper").info(
        "sweeper lock acquired — this worker runs the sweep loop")
    while True:
        await asyncio.sleep(60)
        try:
            await asyncio.to_thread(_run_sweep_once)
        except Exception:  # never let the watchdog die
            logging.getLogger("brotherbot.sweeper").exception("sweep failed")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if settings.sentry_dsn:
        try:
            import sentry_sdk

            sentry_sdk.init(dsn=settings.sentry_dsn, environment=settings.env)
        except ImportError:
            logging.getLogger("brotherbot").warning("BB_SENTRY_DSN set but sentry-sdk not installed")
    # v2.4.1: repair pre-v2.4 calendar events that stored an empty
    # affected_symbols list — deterministic mapping + recorded reason.
    # Idempotent (only rows with mapping_note IS NULL are touched).
    try:
        from app.services.news_map import backfill_mappings

        db = SessionLocal()
        try:
            n = backfill_mappings(db)
            if n:
                logging.getLogger("brotherbot").info("news mapping backfilled for %d events", n)
        finally:
            db.close()
    except Exception:
        logging.getLogger("brotherbot").exception("news mapping backfill failed")
    # v4.18: repair Signal rows whose status arrived before its word was in
    # the vocabulary (the 202 backfilled v7 trades). Idempotent — reads the
    # verbatim raw_payload, touches only rows that disagree with it.
    try:
        from app.routers.webhooks import repair_signal_statuses

        db = SessionLocal()
        try:
            n = repair_signal_statuses(db)
            if n:
                logging.getLogger("brotherbot").info(
                    "signal status repaired from raw_payload for %d rows", n)
        finally:
            db.close()
    except Exception:
        logging.getLogger("brotherbot").exception("signal status repair failed")
    # v5.26 — the schema guard runs AFTER create_all (init_db at import)
    # so a missing TABLE is already created; what remains missing is a
    # column or an index on an existing table, which create_all never
    # adds. DOWN blocks every request through maintenance_gate below.
    try:
        from app.database import engine
        from app.services.schema_guard import run_at_startup

        run_at_startup(app, engine)
    except Exception:
        logging.getLogger("brotherbot.schema").exception("schema guard failed to run")
    task = asyncio.create_task(_sweeper_loop()) if settings.sweeper_enabled else None
    yield
    if task:
        task.cancel()


# v5.225 — production serves NO machine-readable map of itself. `docs_url=None` alone only removed
# Swagger: FastAPI's two other defaults, /redoc and /openapi.json, kept answering 200 to anyone with
# every route of the platform, the admin's included (read on 2026-11-24 by asking the app, not the code).
_MAP_OFF = get_settings().is_production
app = FastAPI(
    title="Brother Bot Platform",
    version=__version__,
    docs_url=None if _MAP_OFF else "/api/docs",
    redoc_url=None if _MAP_OFF else "/redoc",
    openapi_url=None if _MAP_OFF else "/openapi.json",
    lifespan=lifespan,
)

init_db()

app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")
app.add_exception_handler(LoginRequired, login_redirect_handler)
app.add_exception_handler(PageForbidden, page_forbidden_handler)


async def sender_hangup_handler(request: Request, exc: Exception):
    """v5.289 — THE SENDER HUNG UP BEFORE ITS BODY ARRIVED. Read on the box on 17 Dec 2026, 15:17:10 UTC: the metal
    EA's and the crypto EA's posts were each cut by their sender while `await request.json()` was still reading,
    and the log said "Exception in ASGI application" with a Traceback for each — six "Traceback" lines for a fault
    that was not the platform's. A hang-up is named in ONE warning with its method and path; the request ends there
    (no reader is left to answer). ONLY this exception is renamed: any other still leaves the app as a fault."""
    logging.getLogger("brotherbot.hangup").warning(
        "SENDER HUNG UP before its body arrived: %s %s — the request ended there", request.method, request.url.path)
    return PlainTextResponse("", status_code=499)


app.add_exception_handler(ClientDisconnect, sender_hangup_handler)


SLOW_PAGE_S = 10.0


@app.middleware("http")
async def slow_page_witness(request: Request, call_next):
    """v5.128 — a page that takes long is LOGGED with its path and seconds
    (the gateway cuts at 60 s and says only 504). The log is the witness
    that names the page; scripts/page_timing.py measures them all."""
    import time as _t

    t0 = _t.perf_counter()
    response = await call_next(request)
    secs = _t.perf_counter() - t0
    if secs >= SLOW_PAGE_S:
        logging.getLogger("brotherbot.slow_page").warning(
            "SLOW PAGE %.1fs %s %s -> %s", secs, request.method, request.url.path, response.status_code)
    response.headers.setdefault("X-Page-Ms", str(int(secs * 1000)))
    return response


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    if get_settings().is_production:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


@app.middleware("http")
async def csrf_origin_check(request: Request, call_next):
    """Browser form CSRF defence: state-changing requests must come from our
    own origin. Cookies are SameSite=Lax as the first line; this catches the
    rest. API and webhook clients (no Origin header, token-authenticated)
    are unaffected."""
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and not request.url.path.startswith(("/api/", "/webhooks/")):
        origin = request.headers.get("origin") or request.headers.get("referer")
        if origin:
            from urllib.parse import urlparse

            origin_host = urlparse(origin).netloc.split(":")[0]
            our_hosts = {request.url.hostname, urlparse(get_settings().base_url).netloc.split(":")[0]}
            if origin_host not in our_hosts:
                return HTMLResponse("Cross-origin request rejected", status_code=403)
    return await call_next(request)


def _maintenance_is_on() -> bool:
    """The `maintenance_mode` flag, read now. Synchronous on purpose: the gate calls it in a worker thread."""
    from app.models.platform import SystemSetting

    db = SessionLocal()
    try:
        row = db.query(SystemSetting).filter_by(key="maintenance_mode").first()
        return bool(row and row.value == "on")
    finally:
        db.close()


@app.middleware("http")
async def maintenance_gate(request: Request, call_next):
    """Super-admin maintenance mode: public + admin + webhooks stay reachable."""
    path = request.url.path
    # v5.26 — a half-migrated schema outranks everything: every path but
    # liveness, readiness and static assets answers 503 WITH THE REASON.
    if not path.startswith(("/healthz", "/readyz", "/static")):
        from app.services.schema_guard import blocks, down_page

        down = blocks(request.app)
        if down is not None:
            return HTMLResponse(down_page(down), status_code=503)
    exempt = path.startswith(("/admin", "/login", "/logout", "/static", "/webhooks", "/api/"))
    if not exempt:
        # v5.267 — THE FLAG IS READ IN A WORKER THREAD, NEVER ON THE EVENT LOOP. This middleware is `async`; a query
        # made right here waits, when the worker's pool is empty, for a connection that only a request's teardown
        # gives back — and the teardown is scheduled by the loop this call would be blocking. The wait could end
        # only at the pool's 30 s timeout, with the whole worker silent meanwhile (8 Dec 2026, 18:20–18:27 UTC:
        # 1,073 QueuePool lines, /readyz 500 eighteen times; reproduced, see docs/CHANGELOG.md 5.267). Same query,
        # same answer, same moment — only the thread differs.
        from starlette.concurrency import run_in_threadpool

        if await run_in_threadpool(_maintenance_is_on):
            return HTMLResponse(
                "<h1 style='font-family:sans-serif;text-align:center;margin-top:20vh'>"
                "🔧 Brother Bot is under maintenance</h1>"
                "<p style='text-align:center;font-family:sans-serif'>We'll be back shortly.</p>",
                status_code=503,
            )
    return await call_next(request)


for module in (public, auth, dashboard, workspace, scanner_page, strategy_lab, factory_page, planner, session_center, intel, chart, accounts,
               settings_bot, trading, billing, account_misc, admin, api_v1, webhooks,
               stocks, stocks_api,    # v5.162 STOCK HUNTER pages + read-only API
               crypto_hunter, crypto_hunter_api,   # v5.185 CRYPTO HUNTER pages + read-only API (own namespace)
               investment,                         # v5.321 INVESTMENT PLAN: research + the user's own plan rows; sends no order
               crypto_viewer,                      # v5.304 any-asset viewer: display only, nothing stored
               trade_terminal,                     # v5.306 Trading Terminal (own switch, off until an admin turns it on)
               feed,                 # v5.186 Signal Feed (read-only)
               terminal_signals,     # v5.235 Terminal v18 signals + performance (read-only)
               evidence_board,       # v5.197 Evidence Board (read-only; macro + geo evidence, kept apart)
               api_evidence,         # v5.202 evidence read routes (GET only; the research layer's doors)
               turning_points,       # v5.204 Turning Point test record (read-only; no forecast, no card)
               analyst_ledger,       # v5.208 Analyst Ledger (outside calls, recorded before their outcome)
               market_outlook,       # v5.209 Market Outlook (three questions from closed daily candles; read-only)
               api_outlook,          # v5.210 outlook read routes (GET only; the Terminal's doors to three pages)
               source_cards,         # v5.217 Source Cards (read-only; one card per trade source, never pooled)
               stress_page,          # v5.268 Stress Monitor (read-only display; one word per market module)
               proving_page,         # v5.326 Proving Ground (where each strategy stands by its record; no order)
               ai_chart,             # v5.238 AI chart window (the Terminal's Ask-AI doors; an opinion, never a signal)
               academy):             # v5.277 Trading Academy (admin menu; read-only files)
    app.include_router(module.router)


@app.exception_handler(404)
async def not_found(request: Request, exc):
    if request.url.path.startswith(("/api/", "/webhooks/")):
        from fastapi.responses import JSONResponse

        # Preserve endpoint error details ("No such MT5 account for this
        # user"), don't flatten them to a generic "Not found".
        detail = getattr(exc, "detail", None) or "Not found"
        return JSONResponse({"detail": detail}, status_code=404)
    return templates.TemplateResponse(request, "public/404.html", {"user": None}, status_code=404)


@app.get("/healthz")
def healthz():
    # Liveness only. Iron Rule 5: a 200 here proves the process is up, nothing more.
    return {"ok": True}


@app.get("/readyz")
def readyz(request: Request):
    """Readiness: proves the database answers, not just that we're running.
    v5.26: and that it has the schema this code expects — a missing
    column is 503 here, with the table.column and the ALTER to run."""
    from fastapi.responses import JSONResponse
    from sqlalchemy import text

    from app.services.schema_guard import DOWN, UNCHECKED

    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
    finally:
        db.close()
    schema = getattr(request.app.state, "schema", None) or {"state": UNCHECKED}
    body = {"ok": schema.get("state") != DOWN, "db": True,
            "schema": schema.get("state"),
            "missing": (schema.get("missing_tables", [])
                        + schema.get("missing_columns", [])),
            "missing_indexes": schema.get("missing_indexes", []),
            "healed": schema.get("healed", []),
            "ddl": schema.get("ddl", []), "mode": schema.get("mode", "down")}
    return JSONResponse(body, status_code=503 if schema.get("state") == DOWN else 200)


@app.get("/metrics", response_class=PlainTextResponse)
def metrics(request: Request):
    """Prometheus text exposition — scrape with prometheus/grafana.

    v4.99 (#6) — this served user counts, account counts and ticket
    counts to anyone who asked. Now: a scraper presents
    BB_METRICS_TOKEN (Bearer header or ?token=), and when no token is
    configured the endpoint is admin-session-only in production. Dev is
    untouched so nothing local breaks.
    """
    from fastapi import HTTPException as _HTTP

    s_ = get_settings()
    token = getattr(s_, "metrics_token", "") or ""
    if token:
        got = (request.headers.get("authorization", "").removeprefix("Bearer ").strip()
               or request.query_params.get("token", ""))
        if not hmac.compare_digest(got, token):
            raise _HTTP(401, "metrics token required")
    elif s_.is_production:
        from app.deps import optional_user

        who = optional_user(request, SessionLocal())
        if who is None or getattr(who, "role", "") not in ("admin", "superadmin"):
            raise _HTTP(401, "metrics require BB_METRICS_TOKEN or an admin session")
    from datetime import timedelta

    from app.models.platform import Ticket, WebhookLog
    from app.models.trading import MT5Account, Signal, Trade
    from app.models.user import User, UserSession, utcnow

    db = SessionLocal()
    try:
        cutoff = utcnow() - timedelta(minutes=5)
        values = {
            "brotherbot_users_total": db.query(User).count(),
            "brotherbot_sessions_active": db.query(UserSession)
                .filter(UserSession.last_seen_at >= cutoff, UserSession.revoked.is_(False)).count(),
            "brotherbot_mt5_accounts_total": db.query(MT5Account).count(),
            "brotherbot_mt5_accounts_online": db.query(MT5Account)
                .filter(MT5Account.last_heartbeat_at >= cutoff).count(),
            "brotherbot_signals_total": db.query(Signal).count(),
            "brotherbot_trades_open": db.query(Trade).filter_by(status="open").count(),
            "brotherbot_tickets_open": db.query(Ticket).filter_by(status="open").count(),
            "brotherbot_webhook_errors_total": db.query(WebhookLog)
                .filter(WebhookLog.status_code >= 400).count(),
        }
        return "\n".join(f"{k} {v}" for k, v in values.items()) + "\n"
    finally:
        db.close()
