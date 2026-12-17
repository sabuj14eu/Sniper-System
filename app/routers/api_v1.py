"""REST API v1 — API-key authenticated (Authorization: Bearer bb_...).
Read endpoints for account/portfolio/trades/signals; heartbeat write
endpoints for the user's own executor/VPS agent. NO endpoint here can
place, modify, or dispatch a trade or signal (Iron Rule 1).

v5.46 — the MARKET MIRROR (four GETs under /market plus /outlook; written
against v5.24 as commit 572e0c3 on claude/epic-euler-4k1gl1, cherry-picked here).

These exist because AI Helper needed to read what this platform already
knows, and could not: `/chart/candles.json` and `/chart/levels.json`
authenticate with a browser session, so an API key could not read a single
candle. That is all they fix — a missing door, not a missing calculation.

Three properties, each deliberate:

* **They compute nothing new.** Every one calls a service the dashboard
  already calls on every page load, so a reader and the dashboard can never
  disagree about the same instant. A second computation here would be a
  second truth.
* **They are read-only twice over.** GET, and `api_user` — which is the
  read scope; `api_user_write` is the one that demands the write
  permission, so this is least privilege by construction.
* **They never invent.** No bid, no ask, no tick: this platform has never
  stored one, so the quote block says UNAVAILABLE and says why. A stale
  feed yields the same refusal the desk gives (Freshness Law) rather than
  a level with a warning beside it.

They add no authority. Nothing here decides, dispatches or routes."""
from __future__ import annotations

import hmac
from datetime import datetime
from math import isfinite

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.config import get_settings
from app.deps import api_key_auth, api_user, api_user_write
from app.models.trading import Candle, MT5Account, Signal, SignalEvent, Trade, VPSStatus
from app.models.user import User, utcnow
from app.services import analytics
from app.services.market_time import aware

router = APIRouter(prefix="/api/v1", tags=["api"])

# The market mirror's own constants. Bounds, not policy: the calculations
# and the thresholds all live in the services these endpoints call.
MAX_CANDLES = 1000
DEFAULT_CANDLES = 300

# Where every price in this mirror comes from. Named on every response
# because AI Helper mirrors Pine's METHOD while reading the platform's
# DATA, and Pine reads TradingView — so the same arithmetic on two feeds
# can differ slightly, and a reader has to be able to tell which it holds.
PRICE_SOURCE = "MT5 via mt5_reporter (broker feed), stored as closed candles"

# US10Y is two different numbers depending on who is speaking. Pine reads
# TVC:US10Y, a YIELD PERCENTAGE. This platform's US10Y is a DATED FUTURES
# CONTRACT price (UST10Y_U6 today). They move in opposite directions and
# share a name, so the mirror always says which one it is handing over.
_INSTRUMENT_KIND = {
    "US10Y": {
        "kind": "futures_price",
        "note": ("this platform's US10Y is a DATED FUTURES CONTRACT price, "
                 "not the 10-year yield percentage. Pine's TVC:US10Y is the "
                 "yield. They move oppositely — never label this a yield"),
    },
}


def _instrument_kind(symbol: str) -> dict:
    return _INSTRUMENT_KIND.get(symbol.upper(), {"kind": "price", "note": ""})


def _quote_block() -> dict:
    """The quote side, stated as absent rather than omitted.

    This platform stores per-bar `spread` and has never stored a bid, an
    ask or a tick. Leaving the keys out would let a consumer read the
    absence as "not reported this time"; saying UNAVAILABLE says it is
    never reported, which is a different and more useful fact.
    """
    return {
        "state": "UNAVAILABLE",
        "bid": None,
        "ask": None,
        "note": ("no bid/ask/tick exists anywhere in this system — the "
                 "authoritative price is the last CLOSED bar's close with "
                 "its age. Per-bar spread is on each candle"),
    }


def _feed_display(symbol: str, state) -> dict:
    """v5.216 — THE WORD A SCREEN SHOULD PRINT FOR A FEED (append-only).

    `freshness.state` is the FEED's word: LIVE means the newest closed bar is
    inside its limit on the MARKET clock, and that clock stands still while
    the market is shut (so Friday's last bar is not called stale on
    Saturday). It never said "this market is trading" — but LIVE reads that
    way, and on Saturday 2026-11-21 the Terminal copied it onto US100, US30,
    VIX and DXY. One word was carrying two facts.

    `state` is NOT changed: the lane engines gate on it, and what they
    record must stay comparable. `display_state` is CLOSED whenever
    `market_status` says the market is shut, and the feed's word otherwise."""
    from app.services.market_time import market_status

    ms = market_status(symbol)
    is_open = bool(ms.get("open"))
    word = str(state or "UNKNOWN")
    return {"state": word, "market_open": is_open,
            "display_state": word if is_open else "CLOSED",
            "state_means": ("the FEED's word: is the newest closed bar inside its limit on the market clock, "
                            "which stands still while the market is shut. It does not say the market is "
                            "trading — read display_state or market_status for that")}


def _retired_block(symbol: str) -> dict | None:
    from app.services.engineering import is_retired

    rec = is_retired(symbol)
    return {"since": rec[0], "reason": rec[1]} if rec else None


def _market_meta(symbol: str) -> dict:
    """What every market response carries, whatever else it carries."""
    from app.services.market_time import SESSIONS, current_session, market_status

    return {
        "symbol": symbol,
        "as_of": utcnow().isoformat(),
        # v5.214 — IS THIS MARKET OPEN NOW, in the platform's own words (append-only). The desk
        # page has always printed it; no read route carried it, so a reader had to guess "live"
        # from a heartbeat or a fresh upsert — and on Saturday 2026-11-21 the Terminal showed
        # US100, US30, VIX and DXY as live. `open` is the approximate global week (Friday 22:00
        # UTC to Sunday 22:00 UTC; crypto 24/7); `why` says so, and names the reopen time.
        # It is the calendar's word, not the broker's session table.
        "market_status": market_status(symbol),
        # v5.232 — RETIRED IS A FACT, NOT AN INFERENCE (append-only; asked by the Terminal, 25 Nov). A retired
        # symbol has no writer by a person's decision (`engineering.RETIRED_SYMBOLS`); a reader that sees only
        # a stale series guesses "market quiet" or prints a reopen time for it — the Terminal did, for US10Y.
        # null when the symbol is not retired; otherwise the record's own date and words, unchanged.
        "retired": _retired_block(symbol),
        "price_source": PRICE_SOURCE,
        "instrument": _instrument_kind(symbol),
        "quote": _quote_block(),
        "session": {
            "now": current_session(),
            "convention": "fixed UTC hours, no DST adjustment",
            "windows": [{"name": n, "from_h": a, "to_h": b} for n, a, b in SESSIONS],
        },
        "read_only": True,
    }


@router.get("/me")
def me(user: User = Depends(api_user)):
    return {"id": user.id, "phone": user.phone, "name": user.name, "role": user.role,
            "kyc_status": user.kyc_status}


@router.get("/portfolio")
def portfolio(db: Session = Depends(get_db), user: User = Depends(api_user)):
    return analytics.portfolio_totals(db, user.id)


@router.get("/accounts")
def accounts(db: Session = Depends(get_db), user: User = Depends(api_user)):
    """v5.201 — ONE ROW PER MT5 ACCOUNT, as the reporter heartbeats left it.

    `/portfolio` is a SUM over these rows, which is the right number for a
    total and the wrong one for a reader that must not mix a demo account
    with a live one. This returns the rows themselves. It computes nothing
    and never sums: every value is the column the account heartbeat wrote,
    and `online` is `MT5Account.is_online` — a fresh heartbeat, never "the
    endpoint answered" (Iron Rule 5).

    Read-only (GET, `api_user`). No credential leaves here: not the
    password, not its kind.

    v5.213 (change B) — `margin`, `margin_level` and `trade_mode` are the
    values reporter 1.12.0 reads off the terminal. Each is `null` until a
    reporter has sent it, and a reader shows NOT AVAILABLE for null: none
    is derived here. `trade_mode` is the broker's own number (0 demo,
    1 contest, 2 real); this route does not turn it into a word."""
    rows = db.query(MT5Account).filter_by(user_id=user.id).order_by(MT5Account.id).all()
    return [
        {
            "login": a.login, "broker": a.broker, "server": a.server, "platform": "mt5",
            "currency": a.currency, "status": a.status, "online": a.is_online,
            "last_heartbeat": a.last_heartbeat_at.isoformat() if a.last_heartbeat_at else None,
            "balance": a.balance, "equity": a.equity,
            "free_margin": a.free_margin, "floating_pnl": a.floating_pnl,
            "margin": a.used_margin, "margin_level": a.margin_level,
            "trade_mode": a.trade_mode,
        }
        for a in rows
    ]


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
    # v5.201 — append-only: WHICH broker row this is and WHICH decision it is
    # attributed to. All four already sit on the row; `signal_id` is the
    # signal's public id through the link attribution-v1 set (v5.34) and is
    # None for a row nothing was ever attributed to — never inferred here.
    ids = {t.signal_id for t in rows if t.signal_id}
    sig_ids = dict(db.query(Signal.id, Signal.signal_id).filter(Signal.id.in_(ids)).all()) if ids else {}
    logins = dict(db.query(MT5Account.id, MT5Account.login).filter_by(user_id=user.id).all())
    # v5.220 — append-only: WHO SENT IT, for a v7 trade. `sender` is what v7's own decision row says of the
    # trade whose ticket it carries (rule v7-ticket-join-v1, the read-time join of /sources — nothing is
    # stored and `signal_id` above is untouched); `sender_state` says which of four facts a null `sender`
    # is (JOINED | NOT_JOINED | NOT_COVERED | NOT_LOADED — see source_cards.sender_lookup).
    from app.services.source_cards import sender_lookup

    sender_of = sender_lookup(db)
    out = []
    for t in rows:
        sender, sender_state = sender_of(logins.get(t.account_id), t.ticket)
        out.append({
            "id": t.id, "symbol": t.symbol, "direction": t.direction, "lots": t.lots,
            "entry": t.entry_price, "exit": t.exit_price, "sl": t.sl, "tp": t.tp,
            "status": t.status, "profit": t.net_profit, "session": t.session,
            "open_time": t.open_time.isoformat() if t.open_time else None,
            "close_time": t.close_time.isoformat() if t.close_time else None,
            "ticket": t.ticket or None,
            "account_login": logins.get(t.account_id),
            "signal_id": sig_ids.get(t.signal_id),
            "comment": t.comment or None,
            "sender": sender, "sender_state": sender_state,
        })
    return out


DOOR_SCAN = 2000     # newest candidate rows read for a `door=` filter (the EA journal writes several per signal)


@router.get("/signals")
def signals(response: Response, limit: int = 50, system: str | None = None, door: str | None = None,
            db: Session = Depends(get_db), user: User = Depends(api_user)):
    # v5.234 — `system` (optional, exact: v18, mt5, NQ-EA …). Without it the newest rows of EVERY sender come back
    # as before, and the NRTR EAs' several hundred plans a day fill the page: a reader that wants the brain's
    # signals asks for `system=v18` instead of taking whatever is newest and calling it the brain's.
    #
    # v5.255 — `door` (optional: brain | self_posted | unknown | other_sender; rule brain-door-v1). `system=v18`
    # answers "the brain's signals" only while TradingView is the sender: the brain's decision on an EA18 alert
    # is stored under the arm `mt5` (label `BSmt5`), beside the EA's own journal lines. A reader that wants
    # every signal the brain decided, whoever sent the alert, asks `door=brain`; each row then says which
    # calculator sent it (`sender`) and is never to be pooled with the other one. The door is read from each
    # row's stored payload, so the filter runs over at most `DOOR_SCAN` of the newest candidate rows; the header
    # `X-Door-Scan` says `complete` or `cut` (cut = older matching rows may exist beyond the rows read).
    from app.services import brain_door as _bd
    from app.services.brain_view import sender_tag as _sender_tag

    limit = min(limit, 200)                      # as before; 0 still answers []
    q = db.query(Signal)
    if system:
        q = q.filter(Signal.system == system)
    want = (door or "").strip().upper()
    if want:
        if want not in (_bd.BRAIN, _bd.SELF_POSTED, _bd.UNKNOWN, _bd.OTHER_SENDER):
            raise HTTPException(400, "door must be one of: brain, self_posted, unknown, other_sender")
        arms = (_bd.BRAIN_SYSTEM, _bd.EA_SYSTEM)
        if want == _bd.BRAIN:
            q = q.filter(Signal.system.in_(arms))
        elif want == _bd.OTHER_SENDER:
            q = q.filter(Signal.system.notin_(arms))
        else:
            q = q.filter(Signal.system == _bd.EA_SYSTEM)
        rows, read = [], 0
        for s in (q.order_by(Signal.created_at.desc()).limit(DOOR_SCAN) if limit > 0 else ()):
            read += 1
            if _bd.door(s.system, s.raw_payload) == want:
                rows.append(s)
                if len(rows) >= limit:
                    break
        response.headers["X-Door-Scan"] = "cut" if read >= DOOR_SCAN and len(rows) < limit else "complete"
    else:
        rows = q.order_by(Signal.created_at.desc()).limit(limit).all()
    from app.services import signal_identity as _si
    from app.services.signal_integrity import flags as _flags

    _ids = [s.id for s in rows]
    _shared = ({i for (i,) in db.query(SignalEvent.signal_id).filter(SignalEvent.signal_id.in_(_ids),
                                                                     SignalEvent.stage == "shared_id")}
               if _ids else set())

    def _label(s):
        rp = s.raw_payload if isinstance(s.raw_payload, dict) else {}
        return str(rp["system"])[:40] if rp.get("system") not in (None, "") else None

    return [
        {
            "signal_id": s.signal_id, "system": s.system, "symbol": s.symbol, "tf": s.tf,
            # v5.257 (identity-v1) — append-only. `signal_id` is the ROW's key and is unique; `sent_signal_id` is
            # the id the sender wrote, verbatim. They differ only when one sender's id named two signals (another
            # symbol or another arm on the same bar): each then has its own row and `shared_id` is true on both.
            "sent_signal_id": _si.sent_id(s), "shared_id": s.id in _shared, "identity_rule": _si.RULE,
            "direction": s.direction, "entry": s.entry, "sl": s.sl, "tp1": s.tp1, "tp2": s.tp2,
            "rr": s.rr, "grade": s.grade, "status": s.status, "confidence": s.confidence,
            "council": s.council_votes, "created_at": s.created_at.isoformat(),
            # v5.201 — append-only, verbatim columns: why the brain decided, the
            # structure word it stored, and the recorded outcome ("" = none yet).
            "reason": s.reason, "market_structure": s.market_structure, "outcome": s.outcome,
            # append-only, derived at read time, never stored: FUTURE_DATED, SENDER_CLOCK_SKEW, STOP_WRONG_SIDE,
            # BLANK_SYMBOL, BLANK_DIRECTION (services/signal_integrity). [] = none found; the row is as sent.
            "integrity_flags": _flags(s),
            # v5.255 — append-only, read at request time from the row itself (brain-door-v1), never stored:
            # `door` BRAIN | SELF_POSTED | UNKNOWN | OTHER_SENDER; `sender` names the calculator whose alert
            # this is (TradingView Pine v18 / session caller / EA18 on MT5 (BSmt5) / MT5 EA journal / ...);
            # `sender_label` is the `system` word the sender wrote, verbatim (null = the row stored none).
            "door": _bd.door(s.system, s.raw_payload), "door_rule": _bd.RULE,
            "sender": _sender_tag(s.system, s.signal_id, s.raw_payload), "sender_label": _label(s),
            # v5.256 — append-only, read from the row: `decision_path` is the brain's own word for who decided
            # (council / grade_path / manage / gate:<Name> / unknown), verbatim, null when the row carries none —
            # never inferred from the council object (a 0 / 0 council is not "the council said no"). `shadow`
            # true = the brain only WITNESSED this alert (shadow-v1): not a refusal on merit, never a plan; count
            # it apart from `rejected`.
            "decision_path": _bd.decision_path(s.raw_payload), "shadow": _bd.is_shadow(s.raw_payload),
            "shadow_rule": _bd.SHADOW_RULE,
        }
        for s in rows
    ]


@router.get("/ea/performance")
def ea_performance(days: int = 30, symbol: str | None = None, db: Session = Depends(get_db),
                   user: User = Depends(api_user)):
    """v5.106 — the NQ-EA performance matrix (read-only). Per plan kind:
    armed, placed, filled, win, loss, false_break, no_fill, running,
    win_rate over closed fills, fill_rate, avg_rr, and the Evidence Law
    label. Computed by app.services.ea_performance from the EA's own
    journal events; nothing here re-derives an outcome from prices."""
    from app.services.ea_performance import performance_matrix

    return performance_matrix(db, days=max(1, min(days, 365)), symbol=symbol)


# --- executor/VPS agent write-backs (own data only) ------------------------


class SpecItem(BaseModel):
    """v5.98 — one `symbol_info` read from the terminal, as the broker names it."""

    symbol: str
    contract_size: float
    volume_min: float | None = None
    volume_step: float | None = None
    digits: int | None = None
    quote_ccy: str = ""


class AccountHeartbeat(BaseModel):
    account_login: str
    balance: float = 0.0
    equity: float = 0.0
    free_margin: float = 0.0
    floating_pnl: float = 0.0
    status: str = Field("active", pattern="^(active|inactive|error)$")
    # v5.98 — append-only, optional: the terminal's server name and its
    # instrument specifications. An older reporter sends neither and
    # changes nothing.
    server: str = ""
    specs: list[SpecItem] | None = None
    # v5.213 (change B) — append-only, optional: reporter 1.12.0 sends
    # them; an older reporter sends none and the stored values are left
    # as they are (NULL until first reported).
    margin: float | None = None
    margin_level: float | None = None
    trade_mode: int | None = None


@router.post("/heartbeat/account")
def account_heartbeat(hb: AccountHeartbeat, db: Session = Depends(get_db), user: User = Depends(api_user_write)):
    # Audit DB-07 — a login registered twice attaches by a written rule, never by the database's row order.
    from app.services.account_resolve import resolve_account

    acc = resolve_account(db, user.id, hb.account_login, server=hb.server, door="heartbeat/account")
    if acc is None:
        raise HTTPException(404, "No such MT5 account for this user")
    acc.balance, acc.equity = hb.balance, hb.equity
    acc.free_margin, acc.floating_pnl = hb.free_margin, hb.floating_pnl
    acc.status = hb.status
    acc.last_heartbeat_at = utcnow()
    if hb.margin is not None:
        acc.used_margin = hb.margin
    if hb.margin_level is not None:
        acc.margin_level = hb.margin_level
    if hb.trade_mode is not None:
        acc.trade_mode = hb.trade_mode
    stored = 0
    if hb.specs:
        from app.routers.webhooks import canonical_symbol
        from app.services.instrument_specs import upsert as spec_upsert

        server = (hb.server or acc.server or "").strip()
        for it in hb.specs[:64]:
            if not it.contract_size or it.contract_size <= 0:
                continue
            spec_upsert(db, canonical_symbol(it.symbol), it.contract_size, server=server,
                        broker_symbol=it.symbol, volume_min=it.volume_min, volume_step=it.volume_step,
                        digits=it.digits, quote_ccy=it.quote_ccy,
                        source=f"mt5:{hb.account_login} heartbeat ({server or 'server unnamed'})")
            stored += 1
    db.commit()
    return {"ok": True, "specs_stored": stored}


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
    # v5.161 — the v18 executor's /health as the reporter beside it read it
    # (reporter 1.10.0, BB_EXECUTOR_HEALTH_URL). Optional, append-only; a box
    # that does not send it stays UNKNOWN on the kill-switch card.
    executor_health: dict | None = None
    executor_health_error: str = ""



@router.post("/heartbeat/vps")
def vps_heartbeat(hb: VPSHeartbeat, db: Session = Depends(get_db), user: User = Depends(api_user_write)):
    vps = db.query(VPSStatus).filter_by(user_id=user.id).first()
    if vps is None:
        vps = VPSStatus(user_id=user.id)
        db.add(vps)
    for field in VPSHeartbeat.model_fields:
        if field in ("executor_health", "executor_health_error"):
            continue                       # v5.161 — kept in executor_states, not on the status row
        setattr(vps, field, getattr(hb, field))
    vps.updated_at = utcnow()
    # v5.161 — the executor's guard state, one row per change (the trip ledger)
    if hb.executor_health or hb.executor_health_error:
        from app.services.kill_switch import record_health

        record_health(db, user.id, hb.executor_health, hb.executor_health_error, vps.updated_at)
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
    from app.services.account_resolve import resolve_account          # audit DB-07: one rule, both doors

    acc = resolve_account(db, user.id, tr.account_login, door="heartbeat/trade")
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
        # A report that names a signal for ANOTHER symbol is not linked and not written on that signal's
        # timeline (attribution.link_allowed: canonical names; refused once, visibly).
        from app.services.attribution import choose_row, link_allowed

        sig = choose_row(db, trade, sig, "reported signal_id")     # v5.257: one id can hold several rows
        if link_allowed(db, trade, sig, "reported signal_id"):
            trade.signal_id = sig.id
        else:
            sig = None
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
    # v5.284 — the fill tool: store a bar ONLY where no row is held at its time; a held row is never touched.
    only_missing: bool = False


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
                                batch.candles[:500], source=batch.source[:64],
                                only_missing=batch.only_missing)
    if batch.only_missing and rep["stored"]:
        # the platform's own record of a fill: who, which series, how many. The live push writes none
        # (one a minute per series); a fill is rare and adds history, so it is written down.
        from app.services.audit import audit

        audit(db, "candles.fill",
              "%s %s: %d missing bar(s) stored, %d already held and left as they were, source %s"
              % (batch.symbol[:32], batch.tf, rep["stored"], rep["skipped_existing"], batch.source[:64] or "(none)"),
              user_id=user.id, actor="api:mt5_fill", commit=False)
    db.commit()
    return {"ok": True, **rep}


# --- news state: a fact feed the bots may ask (v5.43) ----------------------


class CandleRepair(BaseModel):
    """v5.244 — the AUTHORITATIVE bars of one closed past window (`services/candle_repair.py`)."""

    symbol: str
    tf: str
    from_ts: int
    to_ts: int
    bars: list[dict]
    dry_run: bool = True
    actor: str = ""
    batch: str = ""
    backup_file: str = ""
    source: str = ""


@router.post("/market/candles/repair")
def candle_repair_window(body: CandleRepair, db: Session = Depends(get_db),
                         user: User = Depends(api_user_write)):
    """Set one symbol/timeframe window to the sender's bars. DRY RUN unless `dry_run` is false.

    The reply always carries the plan: platform_rows, identical, would_overwrite, would_insert, would_remove
    and up to five examples of each. An apply archives every row it changes or removes into
    `quarantined_rows`, writes, reads the window back, and answers what is STORED — a push is not delivered
    until the receiver says what it holds. A refusal is HTTP 200 with ok false and the sentence in
    `refused`, and nothing changed: the tool reads the body, and a status code carries no sentence."""
    from sqlalchemy.exc import SQLAlchemyError

    from app.services import candle_repair as cr

    applying = not body.dry_run
    nothing = {"ok": False, "applied": False, "dry_run": body.dry_run, "rule": cr.RULE}
    actor = (body.actor or "").strip()
    batch = (body.batch or "").strip()
    if applying and not user.is_admin:
        return {**nothing, "refused": "an apply needs an admin's key: this key's owner is not an admin, and a "
                                      "repair rewrites shared history"}
    if applying and not actor:
        return {**nothing, "refused": "an apply needs an actor: the audit log and the archive record who did this"}
    if len(actor) > 64:
        return {**nothing, "refused": "actor is longer than the 64 characters the audit log holds"}
    if batch and not cr.BATCH_RE.fullmatch(batch):
        return {**nothing, "refused": "batch is not a candle-repair batch id (candle-repair-<UTC>-<6 hex>)"}
    try:
        plan = cr.build_plan(db, body.symbol, body.tf, body.from_ts, body.to_ts, body.bars, lock=applying)
    except cr.Refused as exc:
        db.rollback()
        return {**nothing, "refused": str(exc)}
    reply = {"ok": True, "applied": False, "dry_run": body.dry_run, "apply_allowed_for_this_key": bool(user.is_admin),
             **cr.public(plan)}
    if not applying:
        db.rollback()
        return reply
    changes = plan["would_overwrite"] + plan["would_insert"] + plan["would_remove"]
    if not changes:
        db.rollback()
        return {**reply, "note": "the window already equals the set; nothing was written"}
    accepted, said = cr.check_backup(body.backup_file)
    if not accepted:
        db.rollback()
        return {**reply, "ok": False, "refused": said + " Nothing was changed."}
    try:
        done = cr.apply(db, plan, actor=actor, source=body.source[:64], batch=batch, backup=said)
        db.commit()
    except (cr.Failed, SQLAlchemyError) as exc:
        db.rollback()
        return {**reply, "ok": False, "refused": f"FAILED AND ROLLED BACK: {str(exc)[:300]}. Nothing was changed."}
    return {**reply, "applied": True, "backup": said, "key_owner_user_id": user.id, **done}


# --- the outside witness's word: one summary per run of mt5_compare --report ---

COMPARE_TOOL_FILE = "agents/mt5_reporter/mt5_compare.py"


class CompareReportIn(BaseModel):
    """The SUMMARY of one `mt5_compare.py --report` run. Counts, labels and a verdict. There is no field
    for a bar, and anything a sender adds beyond these fields is not kept."""

    tool: str = Field(pattern="^mt5_compare$")
    tool_version: str = Field(default="", max_length=16)
    tool_sha256: str = Field(default="", max_length=64)
    reporter_version: str = Field(default="", max_length=16)
    reporter_sha256: str = Field(default="", max_length=64)
    mt5_login: str = Field(default="", max_length=32)
    windows: list[str] = Field(default_factory=list, max_length=40)
    symbols: list[str] = Field(default_factory=list, max_length=200)
    tfs: list[str] = Field(default_factory=list, max_length=20)
    bars_asked: int = Field(default=0, ge=0)
    tolerance_points: float = Field(default=0.5, ge=0)
    series: int = Field(default=0, ge=0)
    match: int = Field(default=0, ge=0)
    differences: int = Field(default=0, ge=0)
    not_compared: int = Field(default=0, ge=0)
    bars_compared: int = Field(default=0, ge=0)
    identical: int = Field(default=0, ge=0)
    missing: int = Field(default=0, ge=0)
    extra: int = Field(default=0, ge=0)
    different: int = Field(default=0, ge=0)
    shifted: int = Field(default=0, ge=0)
    clock_status: str = Field(default="", max_length=24)
    verdict: str = Field(default="", max_length=48)
    verdict_text: str = Field(default="", max_length=2000)
    exit_code: int | None = None
    started_utc: str = Field(default="", max_length=40)
    finished_utc: str = Field(default="", max_length=40)


@router.post("/heartbeat/compare-report")
def compare_report_ingest(body: CompareReportIn, db: Session = Depends(get_db),
                          user: User = Depends(api_user_write)):
    """Store one summary of a run of the MT5 comparison (the standing outside witness).

    Same door as every other write-back of the Windows box: the reporter's own key, write scope
    (`api_user_write`). It INSERTS one row and nothing else: no candle, no signal, no setting is touched,
    and nothing leaves this platform. The reply says what was STORED (a push is not delivered until the
    receiver says so), whether the sender's tool is the file this deployment serves, and whether the
    Engineering board will judge the row: it judges only rows sent with an ADMIN's key, because every
    registered user may hold a write key and a fleet check must not turn on one of theirs."""
    from app.models.platform import CompareReport
    from app.routers.webhooks import parse_event_ts
    from app.services.engineering import shipped_sha256

    served = shipped_sha256(COMPARE_TOOL_FILE) or ""
    sha = body.tool_sha256.strip().lower()
    row = CompareReport(
        user_id=user.id, by_admin=bool(user.is_admin), tool_version=body.tool_version, tool_sha256=sha,
        served_sha256=served, reporter_version=body.reporter_version,
        reporter_sha256=body.reporter_sha256.strip().lower(), mt5_login=body.mt5_login.strip(),
        windows=[w[:120] for w in body.windows],
        scope={"symbols": [x[:32] for x in body.symbols], "tfs": [x[:8] for x in body.tfs], "bars_asked": body.bars_asked,
               "tolerance_points": body.tolerance_points},
        series=body.series, n_match=body.match, n_differences=body.differences, n_not_compared=body.not_compared,
        bars_compared=body.bars_compared, identical=body.identical, missing=body.missing, extra=body.extra,
        different=body.different, shifted=body.shifted, clock_status=body.clock_status.strip().upper(),
        verdict=body.verdict.strip().upper(), verdict_text=body.verdict_text, exit_code=body.exit_code,
        started_at=parse_event_ts(body.started_utc), finished_at=parse_event_ts(body.finished_utc))
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"ok": True, "stored": row.id, "received_at": aware(row.received_at).isoformat(),
            "verdict": row.verdict, "series": row.series, "bars_compared": row.bars_compared,
            "tool_sha256_is_served": bool(served) and sha == served, "served_sha256": served,
            "judged_by_the_board": row.by_admin}


class Mt5CalendarIn(BaseModel):
    """The CSV of the MQL5 service, row for row, as strings (an empty cell is an absent value, never zero)."""
    tool: str = Field(default="mt5_calendar_push", pattern=r"^mt5_calendar_push$")
    tool_version: str = Field(default="", max_length=16)
    rows: list[dict] = Field(default_factory=list, max_length=5000)


@router.post("/calendar/mt5-actuals")
def mt5_calendar_actuals(body: Mt5CalendarIn, db: Session = Depends(get_db),
                         user: User = Depends(api_user_write)):
    """Store the MT5 economic-calendar values (actual / forecast / previous / revised previous) beside the feed.

    Same door as the other write-backs of the Windows box: the reporter's key, write scope. APPEND-ONLY: it
    inserts rows that are new or changed and says what it STORED, what was UNCHANGED, what it REJECTED (with
    reasons) and how many rows have an UNVERIFIED clock. A push is not delivered until this reply says so.
    Display and evidence only: no gate reads these rows, nothing is dispatched."""
    from app.services import mt5_calendar

    return mt5_calendar.ingest(db, user.id, {"rows": body.rows, "tool_version": body.tool_version})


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


@router.get("/macro/readings")
def macro_readings_feed(db: Session = Depends(get_db), who: str = Depends(api_or_brain)):
    """5.271 — what stands behind the macro symbols (`macro-readings-v1`): per symbol the bias row's state
    (NO_ROW said aloud; a stale trend not shown), the official daily series the platform stores (FRED DGS10,
    VIXCLS) with its date and age, and the platform's own bars beside a fresh bias stamp. DISPLAY ONLY: not a
    signal, a gate, a grade or a vote; nothing on the platform reads it for a decision. Read-only."""
    from app.services.macro_readings import macro_readings

    return _jsonable(macro_readings(db))


@router.get("/macro/yield-history")
def macro_yield_history(symbol: str = "US10Y", days: int = 90, db: Session = Depends(get_db),
                        who: str = Depends(api_or_brain)):
    """5.282 — the stored OFFICIAL daily Treasury yield, one row per observation date (`yield-history-v1`): date,
    value in percent, source, when first stored and last confirmed. A weekday without an observation is listed and
    never filled; weekends are never expected. The YIELD only: the note's PRICE (`UST10Y`) is never served here.
    DISPLAY ONLY: not a signal, a gate, a grade or a vote. Read-only."""
    from app.services.yield_history import MAX_DAYS, SERIES, yield_history

    sym = (symbol or "").strip().upper()
    if sym not in SERIES:
        raise HTTPException(400, f"no official yield history under '{sym[:20]}'; known: {', '.join(sorted(SERIES))}")
    if not 1 <= days <= MAX_DAYS:
        raise HTTPException(400, f"days must be 1 to {MAX_DAYS}")
    return _jsonable(yield_history(db, sym, days))


@router.get("/news/calendar")
def news_calendar_feed(hours_back: int = 24, hours_ahead: int = 72, impact: str = "",
                       db: Session = Depends(get_db), who: str = Depends(api_or_brain)):
    """v5.236 — the ECONOMIC CALENDAR as stored: one row an event with its time, currency, impact and the
    feed's own forecast / previous / actual. For a reader that draws event marks on a chart's time axis.

    Read-only; nothing here gates or dispatches. THE CONTRACT: `forecast`, `previous` and `actual` are the
    feed's strings, verbatim; null is UNKNOWN (not zero, and for `actual` before the release: not yet).
    `calendar.state` is the FETCH clock: STALE or EMPTY means the list below may be incomplete, and an empty
    list is then UNKNOWN — never "no news" (Freshness Law). It says nothing about market direction."""
    from datetime import timedelta

    from app.models.trading import EconomicEvent
    from app.services.market_time import aware
    from app.services.news_state import FEED_MAX_AGE_H, calendar_facts

    now = utcnow()
    back, ahead = max(0, min(int(hours_back), 24 * 14)), max(1, min(int(hours_ahead), 24 * 14))
    q = (db.query(EconomicEvent)
         .filter(EconomicEvent.event_time >= now - timedelta(hours=back),
                 EconomicEvent.event_time <= now + timedelta(hours=ahead)))
    want = (impact or "").strip().lower()
    if want:
        q = q.filter(EconomicEvent.impact == want)
    rows = q.order_by(EconomicEvent.event_time.asc()).limit(500).all()
    facts = calendar_facts(db, now)
    age = facts.get("age_min")
    state = "EMPTY" if not facts.get("rows_total") else "UNKNOWN" if age is None else (
        "STALE" if age > FEED_MAX_AGE_H * 60 else "FRESH")
    from app.services.news_official import official_actuals, policy_rate_actual

    official = official_actuals(db)
    events = []
    for e in rows:
        ts = aware(e.event_time)
        row = {"id": e.id, "title": e.title, "currency": e.currency, "impact": e.impact,
               "event_time": ts.isoformat(), "epoch": int(ts.timestamp()),
               "minutes_to": round((ts - now).total_seconds() / 60),
               "forecast": e.expected, "previous": e.previous, "actual": e.actual,
               "released": ts <= now, "affected_symbols": list(e.affected_symbols or [])}
        # v5.244, append-only: the macro engine's own actual for THIS release, from the official
        # series, beside the feed's `actual` and never in place of it. Absent = the engine has none.
        if ts <= now:
            hit = official["by_release"].get((e.title, int(ts.timestamp())))
            if not hit:                    # v5.272: the rate decision, from the stored target series
                hit = policy_rate_actual(db, e.title, e.currency, ts, e.previous)
            if hit:
                row["official_actual"] = hit
        events.append(row)
    # append-only: MT5's own calendar values (source "mt5") beside the feed's, never in place of them.
    from app.services import mt5_calendar

    ov = mt5_calendar.overlay(db, now, rows, now - timedelta(hours=back), now + timedelta(hours=ahead), want)
    for ev, e in zip(events, rows):
        if e.id in ov["by_event"]:
            ev["mt5_actual"] = ov["by_event"][e.id]
    return {"rule": "news-calendar-v1", "as_of": now.isoformat(), "from": (now - timedelta(hours=back)).isoformat(),
            "to": (now + timedelta(hours=ahead)).isoformat(), "count": len(events), "events": events,
            "calendar": {"state": state, "age_min": age, "max_age_min": FEED_MAX_AGE_H * 60,
                         "last_post_at": facts["last_post_at"].isoformat() if facts.get("last_post_at") else None,
                         "source": facts.get("source")},
            "mt5": ov["block"], "mt5_events": ov["own"],
            "official": {k: official[k] for k in ("rule", "state", "as_of", "age_s", "indicators", "with_actual", "note") if k in official},
            "note": ("forecast / previous / actual are the feed's own strings; null is UNKNOWN. When calendar.state "
                     "is not FRESH an empty list is UNKNOWN, not 'no news'. Not a direction; gates nothing.")}


# ─────────────────────────────────────────────────────────────────────────
# MARKET MIRROR — four read-only GETs. See the module docstring.
# ─────────────────────────────────────────────────────────────────────────


@router.get("/market/candles")
def market_candles(symbol: str, tf: str = "15m", n: int = DEFAULT_CANDLES, before: str = "",
                   db: Session = Depends(get_db), user: User = Depends(api_user)):
    """Closed candles for one symbol and timeframe, oldest first.

    CLOSED only: a forming bar is not a fact yet, and every engine in this
    platform reads `closed_only`. A consumer that got the forming bar would
    compute a different structure from the same request one minute later.

    `before` (append-only, optional): an ISO time or a Unix epoch, read as UTC.
    The newest `n` closed bars that OPEN before it — so a reader can page back
    past the newest MAX_CANDLES (`agents/mt5_reporter/mt5_compare.py` judges
    past weeks against the terminal with it). The reply then carries `before`,
    so the reader KNOWS it was applied: a build without the parameter ignores
    it and answers the newest bars, and silence must not be read as a window.
    `freshness` still describes the rows returned, which with `before` are old
    by request.
    """
    from datetime import timezone as _tz

    from app.services.bar_clock import bar_age
    from app.services.market_time import (TF_MINUTES, aware, closed_only,
                                          market_reference_time)
    from app.services.scanner import STALE_BARS

    symbol = (symbol or "").strip().upper()
    tf = (tf or "").strip().lower()
    if not symbol:
        raise HTTPException(400, "symbol is required")
    if tf not in TF_MINUTES:
        # Named rather than silently empty: an unknown timeframe returning
        # [] is indistinguishable from "this symbol has no history", and the
        # two have completely different fixes.
        raise HTTPException(400, f"unknown timeframe '{tf}'; known: "
                                 f"{','.join(sorted(TF_MINUTES))}")
    n = max(1, min(int(n), MAX_CANDLES))
    before_at = None
    if (before or "").strip():
        raw = before.strip()
        try:
            before_at = (datetime.fromtimestamp(float(raw), tz=_tz.utc)
                         if raw.replace(".", "", 1).isdigit()
                         else aware(datetime.fromisoformat(raw.replace("Z", "+00:00"))))
        except (ValueError, OverflowError, OSError):
            raise HTTPException(400, f"unreadable before '{raw[:40]}'; send an ISO time or a Unix epoch (UTC)")

    q = db.query(Candle).filter(Candle.symbol == symbol, Candle.tf == tf)
    if before_at is not None:
        q = q.filter(Candle.ts < before_at)
    rows = q.order_by(Candle.ts.desc()).limit(n + 2).all()
    rows.reverse()
    rows = closed_only(rows, tf)[-n:]

    meta = _market_meta(symbol)
    if before_at is not None:
        meta["before"] = before_at.isoformat()
    if not rows:
        # Explicit absence. "No rows" is a real answer and must not look
        # like an empty success.
        show = _feed_display(symbol, "UNKNOWN")
        return {**meta, "tf": tf, "count": 0, "candles": [],
                "freshness": {"state": "UNKNOWN", "age_min": None,
                              "limit_min": TF_MINUTES[tf] * STALE_BARS,
                              "note": f"no closed {tf} candles stored for {symbol}",
                              "market_open": show["market_open"], "display_state": show["display_state"],
                              "state_means": show["state_means"]}}

    last = rows[-1]
    clock = bar_age(last.ts, tf, market_reference_time(symbol, utcnow()),
                    stale_bars=STALE_BARS)
    return {
        **meta,
        "tf": tf,
        "count": len(rows),
        "freshness": {
            "state": "LIVE" if clock["fresh"] else "STALE",
            "age_min": clock["gate_age_min"],
            "limit_min": clock["limit_min"],
            "rule": clock["rule"],
            "basis": clock["gate_basis"],
            "newest_bar": clock["span"],
            "note": "" if clock["fresh"] else
                    "closed candles too old on the market clock — treat as no data",
            # v5.216 — append-only: what a screen should print (see _feed_display)
            **{k: v for k, v in _feed_display(symbol, "LIVE" if clock["fresh"] else "STALE").items()
               if k != "state"},
        },
        "candles": [
            # `aware()` before `isoformat()`, always. The column is
            # timezone-aware in PostgreSQL but SQLite hands back a naive
            # datetime, and an ISO string with no offset is read as LOCAL
            # time by every consumer that parses it. That is the clock
            # incident's lesson in miniature: a shifted bar is not degraded
            # data, it is a second parallel series. Every stamp leaves here
            # with its +00:00 on it.
            {"ts": aware(c.ts).isoformat(), "open": c.open, "high": c.high,
             "low": c.low, "close": c.close,
             # MT5 tick volume, not traded volume. Named so nobody reads it
             # as size.
             "tick_volume": c.volume, "spread": c.spread, "source": c.source}
            for c in rows
        ],
    }


def caller_scope(who: str) -> tuple[int | None, dict]:
    """(user_id, the block that SAYS what this caller can and cannot see).

    v5.202 — the desk and the snapshot opened to the read secret the bots
    already hold (Shyam, 2026-11-18: no new key). That secret names no
    user, and two blocks of the snapshot are user-scoped: `exposure` (the
    user's open and pending trades) and `history` (their closed trades in
    this session). For a brain caller they are therefore UNKNOWN — the
    snapshot builder's own word for "no user scope", not a guess made here
    — and UNKNOWN IS NOT FLAT: it must never be read as "no position".
    The block travels on the payload so a reader does not have to infer
    which of the two callers it was."""
    if who == "brain":
        return None, {
            "caller": "brain", "user_scope": False,
            "exposure": "UNKNOWN", "history": "UNKNOWN",
            "note": ("read with the brain secret, which names no user: `exposure`, `history` and the "
                     "plan's MT5 placement are UNKNOWN in this payload — not flat, not empty, not "
                     "'no position'. Everything else is the same object the dashboard renders."),
        }
    uid = int(who.split(":", 1)[1])
    return uid, {"caller": "api_key", "user_scope": True, "exposure": "SCOPED", "history": "SCOPED",
                 "note": "read with a user's API key: `exposure` and `history` are that user's own."}


def _public_snapshot(ds: dict, who: str) -> dict:
    """The snapshot as it leaves the process for THIS caller.

    `build_decision_snapshot` adds a private `_plan` handle after the
    fingerprint — the ORM Signal and the raw scan — and its docstring says
    "never serialized". This router has in fact serialised it to API-key
    readers since v5.46 (found while opening the route, v5.202). Removing
    a key an existing reader may hold is its own decision under the
    append-only law, so that payload is left exactly as it was and the
    question is in docs/OPEN_ITEMS.md. The brain caller is NEW, so it
    starts without the leak: no underscore-private key is handed to it."""
    if who != "brain":
        return ds
    return {k: v for k, v in ds.items() if not str(k).startswith("_")}


@router.get("/market/instruments")
def market_instruments(names: str | None = None, db: Session = Depends(get_db),
                       who: str = Depends(api_or_brain)):
    """v5.266 — the names this platform holds a series for (`services/instruments`).

    Asked by the Terminal window, 8 Dec 2026: it listed NAS100, DOGE, LINK and US30Y and found no
    bar for any of them, and no route said why. The list is the candle table grouped; a name absent
    from it has no series here; an alias is answered with the name it is stored under; a retired
    name carries its record. `names=A,B,C` answers the reader's own list name by name. Read-only.
    """
    from app.services import instruments

    asked = [n.strip() for n in (names or "").split(",") if n.strip()]
    if len(asked) > instruments.MAX_NAMES:
        raise HTTPException(400, f"at most {instruments.MAX_NAMES} names in one request")
    return _jsonable({
        "as_of": utcnow().isoformat(),
        "price_source": PRICE_SOURCE,
        "read_only": True,
        **instruments.answer(db, asked or None, _instrument_kind),
    })


@router.get("/market/stress")
def market_stress(symbols: str | None = None, db: Session = Depends(get_db),
                  who: str = Depends(api_or_brain)):
    """v5.268 — the Global Stress Monitor (`services/stress_monitor`): one word per market module —
    NORMAL, ELEVATED, CRITICAL, or UNKNOWN when nothing is measured — with every indicator's named
    source, value, date and percentile behind it. `symbols=A,B,C` answers the word each asked name
    reads. DISPLAY ONLY: not a signal, not a gate; no bot reads it for a trade. Read-only.
    """
    from app.services import stress_monitor

    asked = [n.strip() for n in (symbols or "").split(",") if n.strip()]
    if len(asked) > stress_monitor.MAX_SYMBOLS:
        raise HTTPException(400, f"at most {stress_monitor.MAX_SYMBOLS} symbols in one request")
    return _jsonable({
        "as_of": utcnow().isoformat(),
        "read_only": True,
        **stress_monitor.answer(db, asked or None),
    })


@router.get("/market/snapshot")
def market_snapshot(symbol: str, db: Session = Depends(get_db),
                    who: str = Depends(api_or_brain)):
    """The canonical decision snapshot, plus the level ladder behind it.

    `build_decision_snapshot` is described in its own file as ONE market
    read shared by every consumer, *"so two lanes can never disagree about
    the same instant"*. This hands that same object out unchanged; the
    ladder comes from `brief`, which calls itself the one level engine.
    Neither is recomputed here.

    v5.202 — `api_or_brain` (was `api_user`): see `caller_scope`.
    """
    from app.services.brief import level_ladder
    from app.services.decision_snapshot import build_decision_snapshot

    symbol = (symbol or "").strip().upper()
    if not symbol:
        raise HTTPException(400, "symbol is required")
    user_id, scope = caller_scope(who)

    ds = _public_snapshot(build_decision_snapshot(db, symbol, user_id=user_id), who)
    try:
        ladder = level_ladder(db, symbol)
    except Exception:
        # A ladder that cannot be built is reported as absent, not as an
        # empty ladder — an empty list reads as "no levels near price".
        ladder = None
    return _jsonable({
        **_market_meta(symbol),
        "caller_scope": scope,
        # v5.216 — the screen word for the snapshot's candle feed (the snapshot itself is untouched)
        "feed_display": _feed_display(symbol, ((ds.get("freshness") or {}).get("candles") or {}).get("state")),
        "snapshot": ds,
        "levels": {
            "state": "OK" if ladder else "UNKNOWN",
            "ladder": ladder or [],
            "engine": "brief.level_ladder (the platform's one level engine)",
            "note": "" if ladder else "the level ladder could not be built",
        },
        "methodology": {
            "swing": "platform scanner swing=3 (Pine uses 5 — see "
                     "AIHELPER docs/METHODOLOGY_MAPPING.md row C1)",
            "atr": "platform scanner.atr = 14-period SIMPLE mean "
                   "(Pine uses Wilder/RMA — row C2)",
            "note": "these are the PLATFORM's values. A consumer mirroring "
                    "Pine must not relabel them as Pine's.",
        },
    })


@router.get("/market/early-move")
def market_early_move(db: Session = Depends(get_db), who: str = Depends(api_or_brain)):
    """v5.289 — the Asset Radar (`early-move-v1`), read-only: per asset its state (QUIET / EARLY WATCH /
    PREPARING / BREAKOUT WATCH / MOVING), the six kinds of evidence with what was measured, the assets the
    radar could NOT measure (UNKNOWN, with the reason), and the transition feed.

    It is the sweeper's snapshot with its age (`snap_age_s`, `radar_state` LIVE / STALE / COLD …); a radar older
    than twice its TTL lists no attention. The same object for every caller: it holds no account, user or order
    fact. ATTENTION ONLY — not a signal; nothing reads it to decide anything.
    """
    from app.services import early_move

    return _jsonable(early_move.view(db))


@router.get("/market/desk")
def market_desk(symbol: str, db: Session = Depends(get_db),
                who: str = Depends(api_or_brain)):
    """The Trade Desk's lanes for one symbol, exactly as the page shows them.

    PAPER RESEARCH, and it stays labelled as such here: these lanes never
    become READY and never reach an executor. Handing them to a reader does
    not change that, and the label travels with them so it cannot be lost.

    v5.202 — `api_or_brain` (was `api_user`): see `caller_scope`.
    """
    from app.services.desk import desk_view

    symbol = (symbol or "").strip().upper()
    if not symbol:
        raise HTTPException(400, "symbol is required")
    user_id, scope = caller_scope(who)
    view = desk_view(db, symbol, user_id=user_id)
    if isinstance(view.get("snapshot"), dict):
        view = {**view, "snapshot": _public_snapshot(view["snapshot"], who)}
    # v5.203 — the verdict board the desk page shows under the lanes, handed
    # out beside them so a reader (the Terminal recalculates nothing) can show
    # the same box. Built from the SAME lanes list, so a lane's live setup is
    # the very cell its WHY row printed. A board that cannot be built is a
    # named fault on the payload, never a missing key and never a 500.
    try:
        from app.services.desk import verdict_board

        board = verdict_board(db, symbol, view.get("lanes"))
    except Exception as exc:                     # noqa: BLE001
        from app.services.invariants import strict

        if strict():
            raise
        board = {"rule": "verdict-board-v1", "symbol": symbol, "rows": [],
                 "fault": f"{type(exc).__name__}: {str(exc)[:140]}"}
    _snap = view.get("snapshot") if isinstance(view.get("snapshot"), dict) else {}
    return _jsonable({
        **_market_meta(symbol),
        "caller_scope": scope,
        "feed_display": _feed_display(symbol, ((_snap.get("freshness") or {}).get("candles") or {}).get("state")),
        "desk": view,
        "verdict_board": board,
        "authority": {
            "lanes": "PAPER RESEARCH — never READY, never sent to an executor",
            "production_plan": "the `plan` key is the validated planner output",
            "consumer_note": "a reader may explain these; it may not act on them",
        },
    })


@router.get("/outlook")
def outlook_board(symbol: str, db: Session = Depends(get_db),
                  user: User = Depends(api_user)):
    """The posted weekly and monthly outlook for one symbol (AIH-6).

    `outlook.board` renders both horizons against ONE measured price so the
    two can never disagree about "now", and it refuses outright — rather
    than falling back to another asset — if storage hands back a different
    symbol than was asked for.
    """
    from app.services.outlook import board

    symbol = (symbol or "").strip().upper()
    if not symbol:
        raise HTTPException(400, "symbol is required")
    return {**_market_meta(symbol), "outlook": board(db, symbol)}


@router.get("/news/facts")
def news_facts_feed(symbol: str, db: Session = Depends(get_db),
                    who: str = Depends(api_or_brain)):
    """v5.57 — structured geopolitical news facts for ONE asset.

    THE CONTRACT, stated because a consumer will otherwise infer it:

    * `impact_class` (LOW/MEDIUM/HIGH/CRITICAL) says how big the EVENT
      is. It is NOT a market direction and must never be rendered as one.
    * `for_symbol.direction` is the market direction and **is always
      UNKNOWN today**, because no geopolitical rule here has been
      validated out of sample (Evidence Law). A client that treats
      UNKNOWN as neutral, or falls back to `implication`, is defeating
      the only safeguard in this payload.
    * `for_symbol.implication` is what the STATED convention would imply.
      It is asserted, unvalidated, and labelled as such.
    * `covered: false` means no headline can reach this asset AT ALL —
      which is a gap in the rules, not a quiet day. It is not the same as
      an empty `facts` list.

    Read-only, and nothing downstream may act on it: this payload is
    evidence for a human and for read models. It reaches no planner, no
    council and no executor (Iron Rule 1).
    """
    from app.services.news_facts import for_symbol

    out = for_symbol(db, (symbol or "").upper())
    return _jsonable(out)


def _jsonable(obj):
    """Datetimes out as AWARE ISO strings, always.

    An ISO timestamp with no offset is read as LOCAL time by the
    receiver, and a series shifted by the reader's timezone is the clock
    incident again: not degraded data, a second parallel series.
    """
    if isinstance(obj, dict):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_jsonable(v) for v in obj]
    if isinstance(obj, datetime):
        return aware(obj).isoformat()
    # ── JSON HAS NO NaN ────────────────────────────────────────────────
    # A non-finite float serialises to the literal `NaN`, which is not
    # valid JSON: every strict client rejects the whole response, so one
    # unguarded division costs the entire payload rather than one field.
    # `None` is the honest replacement — it reads as UNKNOWN, which is
    # what a value that could not be computed actually is.
    if isinstance(obj, float) and not isfinite(obj):
        return None
    return obj


@router.get("/macro/scorecard")
def macro_scorecard_feed(db: Session = Depends(get_db), who: str = Depends(api_or_brain)):
    """v5.47 — key USD data, latest vs previous vs expected, with the fixed
    direction rule disclosed. A display/fact feed; no engine reads it."""
    from app.services.macro_scorecard import as_json, board

    return as_json(board(db))


@router.get("/macro/reactions")
def macro_reactions_feed(asset: str = "GOLD", db: Session = Depends(get_db), who: str = Depends(api_or_brain)):
    """v5.139 — economic-event reactions v2 for one asset: per family × surprise
    sign, time-ordered search/holdout, means at 5/15/30/60/240 min, hit-rate vs
    the convention, continuation, adverse-first, DXY/US10Y confirmation and the
    ladder word with its n. Read-only."""
    from app.services.macro_engine import as_json
    from app.services.macro_reactions import ASSETS, analysis, summary

    a = asset.upper()
    if a not in ASSETS:
        raise HTTPException(404, f"asset must be one of {', '.join(ASSETS)}")
    return as_json({"summary": summary(db), "analysis": analysis(db, a)})


@router.get("/sources/parity")
def sources_parity_feed(days: int = 60, db: Session = Depends(get_db), who: str = Depends(api_or_brain)):
    """v5.154 — Pine V18 vs the MT5 EA per bar over stored rows, classified
    A–F; read-only, changes nothing."""
    from datetime import timedelta, timezone

    from app.services.macro_engine import as_json
    from app.services.source_parity import audit

    return as_json(audit(db, since=datetime.now(timezone.utc) - timedelta(days=max(1, min(days, 400)))))


@router.get("/sources/evidence")
def sources_evidence_feed(db: Session = Depends(get_db), who: str = Depends(api_or_brain)):
    """v5.154 — the five explicit source states per symbol (Pine alert /
    EA18 / v7 analysis / parity / primary). Read-only."""
    from app.services.evidence_sources import report
    from app.services.macro_engine import as_json

    return as_json(report(db))


@router.get("/sources/senders")
def sources_senders_feed(db: Session = Depends(get_db), who: str = Depends(api_or_brain)):
    """v5.233 — GROUP S of `/sources`, the signal-sender cards, exactly as the page draws them (Shyam's yes of
    25 Nov; asked for the Terminal's Performance tab). Read-only. There is NO pooled figure in it to quote: the
    rates are per signal type or plan kind. `loaded: false` means the cards are still being counted — never an
    empty list that reads as "no sender has posted"."""
    from app.services.macro_engine import as_json
    from app.services.source_cards import EVIDENCE_LAW, page

    p = page(db, utcnow())
    return as_json({"rule": p["senders_rule"], "as_of": utcnow().isoformat(), "loaded": bool(p["senders_loaded"]),
                    "fault": p["senders_fault"], "computed": p.get("snap_age"), "snap_state": p.get("snap_state"),
                    "evidence_law": EVIDENCE_LAW, "cards": p["group_s"],
                    "reading": ("no headline win rate exists per sender — quote a line of a table, with its n and its "
                                "Evidence word; the break-even is the PLANNED one; no line is a verdict"),
                    "read_only": True})


@router.get("/market/position")
def market_position(symbol: str, db: Session = Depends(get_db), who: str = Depends(api_or_brain)):
    """v5.233 — the long-term position card of one asset (`position-card-v1`): where its price stands against its
    own stored daily history. Context, NOT a forecast; no rule reads it."""
    from app.services.position_card import card

    symbol = (symbol or "").strip().upper()
    if not symbol:
        raise HTTPException(400, "symbol is required")
    return _jsonable({**_market_meta(symbol), "position": card(db, symbol)})


@router.get("/market/positions")
def market_positions(db: Session = Depends(get_db), who: str = Depends(api_or_brain)):
    """v5.233 — the same card for every asset with a stored daily series (retired ones left out), for a reader that
    shows them side by side. Context, NOT a forecast."""
    from app.services.position_card import NOT_A_FORECAST, ONE_WITNESS, RULE, cards

    return _jsonable({"rule": RULE, "as_of": utcnow().isoformat(), "not_a_forecast": NOT_A_FORECAST,
                      "one_witness": ONE_WITNESS, "cards": cards(db), "read_only": True})


@router.get("/macro/engine")
def macro_engine_feed(db: Session = Depends(get_db), who: str = Depends(api_or_brain)):
    """v5.136 — MACRO ENGINE V1: components, asset contexts, the five
    confidence layers and every contribution, from the shared snapshot
    (COMPUTING when none exists yet). Read-only; reaches no executor."""
    from app.services.macro_engine_snapshot import engine_context

    return engine_context(db)
