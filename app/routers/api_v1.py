"""REST API v1 — API-key authenticated (Authorization: Bearer bb_...).
Read endpoints for account/portfolio/trades/signals; heartbeat write
endpoints for the user's own executor/VPS agent. NO endpoint here can
place, modify, or dispatch a trade or signal (Iron Rule 1)."""
from __future__ import annotations

import hmac

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.config import get_settings
from app.deps import api_key_auth, api_user, api_user_write
from app.models.trading import MT5Account, Signal, Trade, VPSStatus
from app.models.user import User, utcnow
from app.services import analytics

router = APIRouter(prefix="/api/v1", tags=["api"])


@router.get("/me")
def me(user: User = Depends(api_user)):
    return {"id": user.id, "phone": user.phone, "name": user.name, "role": user.role,
            "kyc_status": user.kyc_status}


@router.get("/portfolio")
def portfolio(db: Session = Depends(get_db), user: User = Depends(api_user)):
    return analytics.portfolio_totals(db, user.id)


@router.get("/stats")
def stats(db: Session = Depends(get_db), user: User = Depends(api_user)):
    report = analytics.full_report(db, user.id)
    report.pop("equity_curve", None)
    return report


@router.get("/trades")
def trades(status: str = "", limit: int = 50, db: Session = Depends(get_db), user: User = Depends(api_user)):
    q = db.query(Trade).filter_by(user_id=user.id)
    if status:
        q = q.filter_by(status=status)
    rows = q.order_by(Trade.open_time.desc()).limit(min(limit, 200)).all()
    return [
        {
            "id": t.id, "symbol": t.symbol, "direction": t.direction, "lots": t.lots,
            "entry": t.entry_price, "exit": t.exit_price, "sl": t.sl, "tp": t.tp,
            "status": t.status, "profit": t.net_profit, "session": t.session,
            "open_time": t.open_time.isoformat() if t.open_time else None,
            "close_time": t.close_time.isoformat() if t.close_time else None,
        }
        for t in rows
    ]


@router.get("/signals")
def signals(limit: int = 50, db: Session = Depends(get_db), user: User = Depends(api_user)):
    rows = db.query(Signal).order_by(Signal.created_at.desc()).limit(min(limit, 200)).all()
    return [
        {
            "signal_id": s.signal_id, "system": s.system, "symbol": s.symbol, "tf": s.tf,
            "direction": s.direction, "entry": s.entry, "sl": s.sl, "tp1": s.tp1, "tp2": s.tp2,
            "rr": s.rr, "grade": s.grade, "status": s.status, "confidence": s.confidence,
            "council": s.council_votes, "created_at": s.created_at.isoformat(),
        }
        for s in rows
    ]


# --- executor/VPS agent write-backs (own data only) ------------------------


class AccountHeartbeat(BaseModel):
    account_login: str
    balance: float = 0.0
    equity: float = 0.0
    free_margin: float = 0.0
    floating_pnl: float = 0.0
    status: str = Field("active", pattern="^(active|inactive|error)$")


@router.post("/heartbeat/account")
def account_heartbeat(hb: AccountHeartbeat, db: Session = Depends(get_db), user: User = Depends(api_user_write)):
    acc = db.query(MT5Account).filter_by(user_id=user.id, login=hb.account_login).first()
    if acc is None:
        raise HTTPException(404, "No such MT5 account for this user")
    acc.balance, acc.equity = hb.balance, hb.equity
    acc.free_margin, acc.floating_pnl = hb.free_margin, hb.floating_pnl
    acc.status = hb.status
    acc.last_heartbeat_at = utcnow()
    db.commit()
    return {"ok": True}


class VPSHeartbeat(BaseModel):
    cpu_pct: float = 0.0
    ram_pct: float = 0.0
    disk_pct: float = 0.0
    latency_ms: float = 0.0
    internet_ok: bool = True
    ea_running: bool = False
    mt5_running: bool = False
    # Executor monitor extras (all optional for older agents)
    mt5_version: str = ""
    ea_version: str = ""
    trade_latency_ms: float = 0.0
    queue_length: int = 0
    symbols_synced: bool = False
    auto_reconnect: bool = True
    # v5.00 observability work order #1/#2 — append-only, all optional:
    # a box that does not send them stays UNKNOWN, never "matching".
    git_commit: str = ""
    service_version: str = ""
    pnl_pct_today: float | None = None
    # v5.07 — the sha256 of the reporter file the process is RUNNING.
    # A commit is a label; a digest is a measurement.
    file_sha256: str = ""



@router.post("/heartbeat/vps")
def vps_heartbeat(hb: VPSHeartbeat, db: Session = Depends(get_db), user: User = Depends(api_user_write)):
    vps = db.query(VPSStatus).filter_by(user_id=user.id).first()
    if vps is None:
        vps = VPSStatus(user_id=user.id)
        db.add(vps)
    for field in VPSHeartbeat.model_fields:
        setattr(vps, field, getattr(hb, field))
    vps.updated_at = utcnow()
    # v5.28 (B9) — the append-only identity journal: one row per CHANGE of
    # (service_version, ea_version, git_commit, file_sha256, mt5_version),
    # so "two writers, one row" becomes measurable instead of inferred.
    from app.services.identity_journal import record

    record(db, user.id, hb.model_dump(), vps.updated_at)
    db.commit()
    return {"ok": True}


class TradeReport(BaseModel):
    """Executor reports fills/closes it made — the platform only records them."""

    account_login: str
    ticket: str
    symbol: str
    direction: str = Field(pattern="^(BUY|SELL)$")
    lots: float
    entry_price: float
    exit_price: float | None = None
    sl: float | None = None
    tp: float | None = None
    status: str = Field("open", pattern="^(open|pending|closed|cancelled)$")
    profit: float = 0.0
    commission: float = 0.0
    swap: float = 0.0
    session: str = ""
    signal_id: str | None = None
    execution_ok: bool = True
    execution_error: str = ""
    execution_latency_ms: float = 0.0
    # v5.34 (attribution-v1) — the MT5 position comment, verbatim; the key
    # that joins a reporter row to v7's slot → signal_id. Optional, append-only.
    comment: str = ""


@router.post("/heartbeat/trade")
def trade_report(tr: TradeReport, db: Session = Depends(get_db), user: User = Depends(api_user_write)):
    acc = db.query(MT5Account).filter_by(user_id=user.id, login=tr.account_login).first()
    if acc is None:
        raise HTTPException(404, "No such MT5 account for this user")
    from app.routers.webhooks import canonical_symbol

    sig = db.query(Signal).filter_by(signal_id=tr.signal_id).first() if tr.signal_id else None
    trade = db.query(Trade).filter_by(user_id=user.id, account_id=acc.id, ticket=tr.ticket).first()
    if trade is None:
        trade = Trade(user_id=user.id, account_id=acc.id, ticket=tr.ticket,
                      symbol=canonical_symbol(tr.symbol),
                      direction=tr.direction, lots=tr.lots, entry_price=tr.entry_price)
        db.add(trade)
        # v5.23 — two writers 70 ms apart used to BOTH pass the read above
        # and both insert (rows 155/156, the ghost GOLD position). The
        # partial unique index uq_trade_ticket now makes the second insert
        # collide; the loser adopts the winner's row instead of failing.
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            trade = (db.query(Trade)
                     .filter_by(user_id=user.id, account_id=acc.id, ticket=tr.ticket)
                     .first())
            if trade is None:                       # not the twin case
                raise
            acc = db.query(MT5Account).filter_by(id=acc.id).first()
            sig = (db.query(Signal).filter_by(signal_id=tr.signal_id).first()
                   if tr.signal_id else None)
    trade.exit_price, trade.sl, trade.tp = tr.exit_price, tr.sl, tr.tp
    trade.profit, trade.commission, trade.swap = tr.profit, tr.commission, tr.swap
    trade.session = tr.session
    # v4.99 (#3) — ATTRIBUTION IS SET, NEVER CLEARED. The reporter
    # heartbeat rarely carries signal_id, so this line wiped the
    # trade→signal link on EVERY beat: the join that the funnel, the
    # rejected-vs-traded comparison and the runner replay all read.
    # A heartbeat that does not mention a signal is silent about
    # attribution, not a denial of it.
    if sig is not None:
        trade.signal_id = sig.id
    if tr.status == "closed" and trade.status != "closed":
        trade.close_time = utcnow()
    trade.status = tr.status
    trade.updated_at = utcnow()                 # v5.37 — last touched, measured
    # v5.34 — the comment is SET when reported, never cleared; then the
    # mapping the bot side ships (v18 by account:ticket, v7 by comment)
    # is tried, and a row whose key matches nothing stays unattributed.
    if tr.comment:
        trade.comment = tr.comment[:64]
    from app.services.attribution import resolve_trade

    resolve_trade(db, trade, acc.login)

    # Executor monitor: last order outcome + latency.
    vps = db.query(VPSStatus).filter_by(user_id=user.id).first()
    if vps:
        if tr.execution_ok:
            vps.last_order_ok_at = utcnow()
        else:
            vps.last_order_fail_at = utcnow()
            vps.last_order_fail_reason = tr.execution_error[:250]
        if tr.execution_latency_ms:
            vps.trade_latency_ms = tr.execution_latency_ms

    if sig:  # decision replay: link the MT5 execution to the signal timeline
        from app.models.trading import SignalEvent

        db.add(SignalEvent(
            signal_id=sig.id, stage="mt5_execution",
            detail=f"{tr.status} ticket {tr.ticket} on {tr.account_login}"
                   + ("" if tr.execution_ok else f" FAILED: {tr.execution_error[:120]}"),
            payload={"ticket": tr.ticket, "lots": tr.lots, "entry": tr.entry_price,
                     "exit": tr.exit_price, "profit": tr.profit, "ok": tr.execution_ok,
                     "latency_ms": tr.execution_latency_ms},
        ))
    db.commit()
    return {"ok": True, "trade_id": trade.id}


class CandleBatch(BaseModel):
    """Real OHLC pushed by the reporter agent from a live MT5 terminal."""

    symbol: str
    tf: str = Field(pattern="^(1m|5m|15m|30m|1h|4h|1d)$")
    candles: list[dict]
    source: str = ""  # data provenance, e.g. "mt5:52834417"


class DepthProbe(BaseModel):
    """One symbol/timeframe answer from `mt5_reporter.py depth`."""

    symbol: str
    tf: str
    requested: int = 0
    returned: int = 0
    oldest_ts: float | None = None
    newest_ts: float | None = None
    error: str = ""


class DepthBatch(BaseModel):
    probes: list[DepthProbe]
    source: str = ""


@router.post("/heartbeat/feed-depth")
def feed_depth_ingest(batch: DepthBatch, db: Session = Depends(get_db),
                      user: User = Depends(api_user_write)):
    """v4.44 — how deep MT5 will ACTUALLY serve, per symbol/timeframe.

    THIS GATES A DELETION (`candle_audit.wipe_series`): the platform
    cannot ask MetaTrader anything, so without these rows it refuses to
    wipe history it cannot prove is recoverable.

    v4.43 put this on `/webhooks/brain/*`, which authenticates with
    X-Brain-Secret — a header the reporter does not send, because it
    authenticates with its API key like every other heartbeat. The
    probe's POST 401'd and the audit went on reporting NO_PROBE. Same
    family as always: the endpoint existed, the caller was refused, and
    the only symptom was an absence somewhere else. It lives on the
    agent's own surface now.
    """
    from app.models.trading import FeedDepthProbe
    from app.routers.webhooks import canonical_symbol, parse_event_ts

    stored = []
    for p in batch.probes:
        symbol = canonical_symbol(p.symbol)
        tf = p.tf.lower()
        if not symbol or not tf:
            continue
        db.add(FeedDepthProbe(
            symbol=symbol, tf=tf, requested=p.requested, returned=p.returned,
            oldest_ts=parse_event_ts(p.oldest_ts),
            newest_ts=parse_event_ts(p.newest_ts),
            error=p.error[:200], source=batch.source[:64]))
        stored.append({"symbol": symbol, "tf": tf, "returned": p.returned})
    db.commit()
    return {"ok": True, "stored": len(stored), "probes": stored}


@router.post("/heartbeat/candles")
def candle_ingest(batch: CandleBatch, db: Session = Depends(get_db), user: User = Depends(api_user_write)):
    from app.routers.webhooks import upsert_candles_report

    # v4.41: the reply carries the REJECTION COUNTS, not just "ok". The
    # agent compares them against what it sent and warns — that gap is
    # what hid a one-hour clock error behind clean-looking logs.
    rep = upsert_candles_report(db, batch.symbol, batch.tf,
                                batch.candles[:500], source=batch.source[:64])
    db.commit()
    return {"ok": True, **rep}


# --- news state: a fact feed the bots may ask (v5.43) ----------------------


def api_or_brain(request: Request, db: Session = Depends(get_db),
                 x_brain_secret: str | None = Header(None)) -> str:
    """The bots hold the brain secret, reporters hold API keys; either may
    READ the news state. Nothing here writes."""
    expected = get_settings().brain_webhook_secret
    if x_brain_secret and expected and hmac.compare_digest(x_brain_secret, expected):
        return "brain"
    user, _key = api_key_auth(request, db)
    return f"api_key:{user.id}"


@router.get("/news/state")
def news_state_feed(symbols: str = "", db: Session = Depends(get_db),
                    who: str = Depends(api_or_brain)):
    """CLEAR / BLOCK / UNKNOWN per symbol with the event, the window rule,
    the calendar's fetch age and an expiry. A sensor the bot's gate may
    read to be MORE cautious; it dispatches nothing and gates nothing
    on the platform. UNKNOWN is a state, never an error."""
    from app.services.news_state import as_json, board

    from app.routers.webhooks import canonical_symbol

    syms = [canonical_symbol(s.strip()) for s in symbols.split(",") if s.strip()] or None
    return as_json(board(db, syms))
