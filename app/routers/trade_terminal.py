"""TRADING TERMINAL — the pages, the browser's JSON doors and the bridge's doors (v5.306).

Shyam, 28 Dec 2026: a trading workspace inside SignalMesh, like MetaTrader 5. The contract of every route here is
`docs/TRADING_TERMINAL_CONTRACT.md`; the decisions behind it are `docs/TRADING_TERMINAL_FEASIBILITY.md`.

TWO SETS OF DOORS, TWO KINDS OF CALLER.
- `/trading-terminal/...`  a signed-in PERSON (session cookie). Every account is its owner's only; an admin is not
  an exception. A POST must carry the header `X-TT: 1`, which a form on another site cannot set.
- `/webhooks/tt/bridge/...` the BRIDGE, the Windows service beside MetaTrader 5 (bearer token, stored hashed).

The module answers only while its switch is on (`feature_flags.trading_terminal`): pages then say "switched off" and
every data door is 404. Nothing in this file talks to a broker: a person's order becomes a row, and the bridge
comes for it.
"""
from __future__ import annotations

import re
from datetime import datetime

from fastapi import APIRouter, Body, Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import current_user
from app.models.tt import TTAccount, TTBars, TTBridge, TTCommand, TTState, TTStrategy
from app.models.user import User
from app.services.audit import audit
from app.services.tt import algo, bridge_door, core, history, live, news as tt_news, orders, risk as risk_mod, watch as watch_mod
from app.templating import templates
from app.version import VERSION

router = APIRouter(tags=["trading-terminal"])
PREFIX = core.PREFIX
BRIDGE = "/webhooks/tt/bridge"
NO_STORE = {"Cache-Control": "no-store"}
_SEALED = re.compile(r"^tt1\.[A-Za-z0-9+/]{86,88}={0,2}\.[A-Za-z0-9+/]{16}\.[A-Za-z0-9+/=]{24,4000}$")
_LOGIN = re.compile(r"^[0-9]{3,20}$")
_SERVER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._\-]{1,78}$")
# Names this record already holds for IC Markets EU. Not a list of what the broker offers.
KNOWN_SERVERS = {"IC Markets EU": ["ICMarketsEU-Demo", "ICMarketsEU-MT5-5"]}
SERVERS_NOTE = ("MetaTrader 5 has no way for a program to list a broker's servers, so these are only the names this platform has seen. "
                "Type the server exactly as your broker's e-mail gives it. A server name is proven by a login that succeeds: a wrong one shows as 'login failed' with the terminal's own words.")


def _j(payload: dict, status: int = 200) -> JSONResponse:
    return JSONResponse(payload, status_code=status, headers=NO_STORE)


def _off() -> JSONResponse:
    return _j({"detail": "The Trading Terminal is switched off on this server."}, 404)


def _post_ok(request: Request) -> bool:
    return request.headers.get("x-tt") == "1"


def _refuse(text: str, status: int = 200) -> JSONResponse:
    return _j({"ok": False, "error": text}, status)


def _bridges(db: Session, now: datetime) -> list:
    counts: dict = {}
    for (bid,) in db.query(TTAccount.bridge_id).filter_by(archived=False):
        counts[bid] = counts.get(bid, 0) + 1
    return [core.bridge_dict(b, now, counts.get(b.id, 0)) for b in db.query(TTBridge).order_by(TTBridge.id)]


def _accounts(db: Session, user: User, fl: dict, now: datetime) -> list:
    bridges = {b.id: b for b in db.query(TTBridge)}
    out = []
    for acc in db.query(TTAccount).filter_by(user_id=user.id, archived=False).order_by(TTAccount.id):
        bridge_door.note_lost(db, acc, now)
        out.append(core.account_dict(acc, fl, now, bridges.get(acc.bridge_id)))
    db.commit()
    return out


def _simulated(db: Session) -> bool:
    return db.query(TTBridge.id).filter_by(simulated=True, revoked=False).first() is not None


# ── pages ───────────────────────────────────────────────────────────────────────────────────────────────────────

def _page(request: Request, db: Session, user: User, template: str, active: str, extra: dict | None = None):
    now = core.now_utc()
    fl = core.flags(db)
    fl["simulated"] = _simulated(db) if fl["module"] else False
    accounts = _accounts(db, user, fl, now) if fl["module"] else []
    try:
        wanted = int(request.query_params.get("account") or 0)
    except ValueError:
        wanted = 0
    ids = [a["id"] for a in accounts]
    ctx = {"user": user, "active": active, "prefix": PREFIX, "flags": fl, "is_admin": bool(user.is_admin), "accounts": accounts,
           "account_id": wanted if wanted in ids else (ids[0] if ids else None), "version": VERSION}
    ctx.update(extra or {})
    return templates.TemplateResponse(request, template, ctx, headers=NO_STORE)


@router.get(PREFIX, response_class=HTMLResponse)
def terminal_page(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _page(request, db, user, "dash/tt/terminal.html", "tt")


@router.get(PREFIX + "/accounts", response_class=HTMLResponse)
def accounts_page(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _page(request, db, user, "dash/tt/accounts.html", "tt_accounts")


@router.get(PREFIX + "/strategies", response_class=HTMLResponse)
def strategies_page(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _page(request, db, user, "dash/tt/strategies.html", "tt_strategies")


# ── reads ───────────────────────────────────────────────────────────────────────────────────────────────────────

@router.get(PREFIX + "/accounts.json")
def accounts_json(user: User = Depends(current_user), db: Session = Depends(get_db)):
    fl = core.flags(db)
    if not fl["module"]:
        return _off()
    now = core.now_utc()
    fl["simulated"] = _simulated(db)
    return _j({"accounts": _accounts(db, user, fl, now), "flags": fl, "bridges": _bridges(db, now), "is_admin": bool(user.is_admin)})


@router.get(PREFIX + "/state.json")
def state_json(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    fl = core.flags(db)
    if not fl["module"]:
        return _off()
    acc = core.user_account(db, user, request.query_params.get("account"))
    if acc is None:
        return _j({"detail": "not your account"}, 403)
    now = core.now_utc()
    bridge_door.note_lost(db, acc, now)
    orders.expire_stale(db, acc.id, now)
    if core.age_s(acc.viewed_at, now) is None or core.age_s(acc.viewed_at, now) > 5:
        acc.viewed_at = now                     # tells the bridge a person is looking, so it reports every second
    db.commit()
    st = db.get(TTState, acc.id)
    bridge = db.get(TTBridge, acc.bridge_id) if acc.bridge_id else None
    fl["simulated"] = bool(acc.simulated)
    info = None
    if st and st.account:
        a = st.account
        info = {k: a.get(k) for k in ("balance", "equity", "margin", "margin_free", "margin_level", "profit", "credit", "leverage", "currency")}
        if not info.get("margin"):
            # MetaTrader reports margin level 0.0 while no margin is in use. Shown as "0.0%" it reads as a margin call;
            # with no margin there is no level, so none is given and the page draws "—".
            info["margin_level"] = None
        info["age_s"] = core.age_s(st.account_at, now)
    seen = watch_mod.watch_for(db, acc, st)                      # 5.310: by the broker's names (`tt/watch.py`)
    watch = list(seen["watch"])
    quotes = {}
    specs = (st.symbols or {}) if st else {}
    for sym, q in ((st.quotes or {}) if st else {}).items():
        quotes[sym] = {"bid": q.get("bid"), "ask": q.get("ask"), "spread_points": q.get("spread_points"), "age_s": q.get("age_s"), "time": q.get("time"),
                       "digits": (specs.get(sym) or {}).get("digits")}
    names = {s.id: (s.name or s.key) for s in db.query(TTStrategy).filter_by(user_id=user.id)}
    cmds = db.query(TTCommand).filter_by(account_id=acc.id).order_by(TTCommand.id.desc()).limit(30).all()
    return _j({
        "now": core.iso(now), "flags": fl, "account": core.account_dict(acc, fl, now, bridge), "info": info, "day": core.day_numbers(db, acc, st),
        "positions": st.positions if st else None, "positions_age_s": core.age_s(st.positions_at, now) if st else None,
        "orders": st.orders if st else None, "orders_age_s": core.age_s(st.orders_at, now) if st else None,
        "quotes": quotes, "quotes_age_s": core.age_s(st.quotes_at, now) if st else None, "symbols": specs, "watch": watch,
        "watch_auto": seen["auto"], "watch_not_offered": seen["not_offered"],
        "all_symbols_n": len(st.all_symbols) if st and st.all_symbols else None, "server_now": st.server_now if st else None,
        "commands": [core.command_dict(c, names) for c in cmds], "risk": risk_mod.settings(acc.risk),
    })


@router.get(PREFIX + "/symbols.json")
def symbols_json(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not core.flags(db)["module"]:
        return _off()
    acc = core.user_account(db, user, request.query_params.get("account"))
    if acc is None:
        return _j({"detail": "not your account"}, 403)
    st = db.get(TTState, acc.id)
    q = (request.query_params.get("q") or "").strip().upper()[:32]
    names = [s for s in ((st.all_symbols or []) if st else []) if q in s.upper()]
    names.sort(key=lambda s: (not s.upper().startswith(q), s))
    return _j({"symbols": names[:60]})


@router.get(PREFIX + "/bars.json")
def bars_json(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not core.flags(db)["module"]:
        return _off()
    p = request.query_params
    acc = core.user_account(db, user, p.get("account"))
    if acc is None:
        return _j({"detail": "not your account"}, 403)
    symbol, tf = (p.get("symbol") or "")[:32], (p.get("tf") or "")[:4]
    if not orders._SYMBOL.match(symbol) or tf not in core.TIMEFRAMES:
        return _refuse("unknown symbol or timeframe", 400)
    now = core.now_utc()
    if live.note_chart(acc, symbol, tf, None, now):      # the bridge sends bars for the chart a person has open
        db.commit()
    row = db.query(TTBars).filter_by(account_id=acc.id, symbol=symbol, tf=tf).first()
    return _j({"symbol": symbol, "tf": tf, "bars": row.bars if row else [], "age_s": core.age_s(row.updated_at, now) if row else None,
               "waiting": row is None, "time_is": "broker server time"})


@router.get(PREFIX + "/live.json")
def live_json(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """5.317 — the newest end of the chart, read a few times a second: the forming bar, the quote read beside it and,
    with `book=1`, the broker's depth of market. Display only (`app/services/tt/live.py`)."""
    if not core.flags(db)["module"]:
        return _off()
    p = request.query_params
    acc = core.user_account(db, user, p.get("account"))
    if acc is None:
        return _j({"detail": "not your account"}, 403)
    symbol, tf = (p.get("symbol") or "")[:32], (p.get("tf") or "")[:4]
    if not orders._SYMBOL.match(symbol) or tf not in core.TIMEFRAMES:
        return _refuse("unknown symbol or timeframe", 400)
    now = core.now_utc()
    if live.note_chart(acc, symbol, tf, p.get("book") == "1", now):
        db.commit()
    return _j(live.read(db, acc, symbol, tf, now))


@router.get(PREFIX + "/history.json")
def history_json(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not core.flags(db)["module"]:
        return _off()
    p = request.query_params
    acc = core.user_account(db, user, p.get("account"))
    if acc is None:
        return _j({"detail": "not your account"}, 403)
    name = p.get("tab") or ""
    if name not in history.TABS:
        return _refuse("unknown tab", 400)
    return _j(history.tab(db, acc, name, _days(p.get("days")), core.now_utc()))


def _days(v) -> int:
    try:
        return min(365, max(1, int(v or 30)))
    except ValueError:
        return 30


@router.get(PREFIX + "/stats.json")
def stats_json(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not core.flags(db)["module"]:
        return _off()
    acc = core.user_account(db, user, request.query_params.get("account"))
    if acc is None:
        return _j({"detail": "not your account"}, 403)
    return _j(history.stats(db, acc, _days(request.query_params.get("days") or 90)))


@router.get(PREFIX + "/news.json")
def news_json(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """5.313 — the calendar's events for the symbol on the chart. Read-only: the platform's own table."""
    if not core.flags(db)["module"]:
        return _off()
    acc = core.user_account(db, user, request.query_params.get("account"))
    if acc is None:
        return _j({"detail": "not your account"}, 403)
    symbol = (request.query_params.get("symbol") or "").strip()[:32]
    if not symbol:
        return _j({"detail": "no symbol"}, 400)
    return _j(tt_news.for_symbol(db, acc, symbol))


@router.get(PREFIX + "/servers.json")
def servers_json(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not core.flags(db)["module"]:
        return _off()
    broker = (request.query_params.get("broker") or "").strip()[:80]
    seen = list(KNOWN_SERVERS.get(broker, []))
    for (srv,) in db.query(TTAccount.server).filter_by(user_id=user.id, broker=broker, archived=False).distinct():
        if srv and srv not in seen:
            seen.append(srv)
    return _j({"servers": seen, "note": SERVERS_NOTE})


@router.get(PREFIX + "/strategies.json")
def strategies_json(user: User = Depends(current_user), db: Session = Depends(get_db)):
    fl = core.flags(db)
    if not fl["module"]:
        return _off()
    algo.ensure_examples(db, user.id)
    now = core.now_utc()
    accounts = [{"id": a["id"], "label": a["label"], "mode": a["mode"]} for a in _accounts(db, user, fl, now)]
    rows = db.query(TTStrategy).filter_by(user_id=user.id).order_by(TTStrategy.id).all()
    return _j({"strategies": [algo.strategy_dict(db, s) for s in rows], "accounts": accounts, "note": algo.NOTE})


# ── orders ──────────────────────────────────────────────────────────────────────────────────────────────────────

def _order(request: Request, body: dict, user: User, db: Session, preview: bool):
    if not core.flags(db)["module"]:
        return _off()
    if not _post_ok(request):
        return _refuse("missing X-TT header", 403)
    acc = core.user_account(db, user, body.get("account"))
    if acc is None:
        return _j({"ok": False, "error": "not your account"}, 403)
    return _j(orders.place(db, acc, body, user_id=user.id, actor=f"user:{user.id}", preview=preview))


@router.post(PREFIX + "/order/preview")
def order_preview(request: Request, body: dict = Body(default={}), user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _order(request, body, user, db, preview=True)


@router.post(PREFIX + "/order")
def order_place(request: Request, body: dict = Body(default={}), user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _order(request, body, user, db, preview=False)


@router.post(PREFIX + "/bulk")
def order_bulk(request: Request, body: dict = Body(default={}), user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not core.flags(db)["module"]:
        return _off()
    if not _post_ok(request):
        return _refuse("missing X-TT header", 403)
    acc = core.user_account(db, user, body.get("account"))
    if acc is None:
        return _j({"ok": False, "error": "not your account"}, 403)
    return _j(orders.bulk(db, acc, str(body.get("action") or ""), str(body.get("confirm") or ""), str(body.get("client_id") or ""),
                          user_id=user.id, actor=f"user:{user.id}"))


# ── account manager ─────────────────────────────────────────────────────────────────────────────────────────────

def _check_seal(db: Session, bridge_id, sealed, fp) -> tuple[TTBridge | None, str]:
    try:
        b = db.get(TTBridge, int(bridge_id))
    except (TypeError, ValueError):
        b = None
    if b is None or not bridge_door.usable_key(b):
        return None, "That execution service is not enrolled and confirmed, so nothing can hold a password yet."
    if not isinstance(sealed, str) or not _SEALED.match(sealed):
        return None, "The password did not arrive in its locked form. Nothing was stored."
    if fp != b.key_fingerprint:
        return None, "The password was locked to a different key than this execution service's. Reload the page and try again."
    return b, ""


@router.post(PREFIX + "/accounts/add")
def account_add(request: Request, body: dict = Body(default={}), user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not core.flags(db)["module"]:
        return _off()
    if not _post_ok(request):
        return _refuse("missing X-TT header", 403)
    if "password" in body:
        # The plain password must never reach this server. A client that sends one is refused, and told so.
        return _refuse("A plain password was sent. It was not stored; the page must lock it first.", 400)
    login, server = str(body.get("login") or "").strip(), str(body.get("server") or "").strip()
    broker = str(body.get("broker") or "").strip()[:80]
    if not _LOGIN.match(login):
        return _refuse("The account ID is the broker's number (digits only).")
    if not _SERVER.match(server):
        return _refuse("The server name is missing or not a server name.")
    if not broker:
        return _refuse("The broker's name is missing.")
    claimed = str(body.get("claimed_type") or "demo").lower()
    if claimed not in ("demo", "live"):
        return _refuse("The account type is demo or live.")
    if db.query(TTAccount.id).filter_by(user_id=user.id, login=login, server=server, archived=False).first():
        return _refuse("This account is already connected here.")
    b, why = _check_seal(db, body.get("bridge_id"), body.get("sealed"), body.get("fp"))
    if b is None:
        return _refuse(why)
    now = core.now_utc()
    acc = TTAccount(user_id=user.id, bridge_id=b.id, label=str(body.get("label") or "").strip()[:80], broker=broker, server=server, login=login,
                    claimed_type=claimed, secret_sealed=body["sealed"], secret_fp=b.key_fingerprint, secret_set_at=now, cred_revision=1,
                    desired="connected", risk={}, watch=list(core.DEFAULT_WATCH), chart={})
    db.add(acc)
    db.flush()
    core.journal(db, "account.added", f"{broker} {login} on {server}, said to be {claimed}; the password is stored locked to execution service '{b.name}'",
                 account_id=acc.id, user_id=user.id, actor=f"user:{user.id}")
    audit(db, "tt.account.add", f"account {acc.id}: {broker} {login} @ {server} (claimed {claimed}), bridge {b.id}", user_id=user.id, request=request)
    return _j({"ok": True, "account": core.account_dict(acc, core.flags(db), now, b)})


def _acc_post(request: Request, account_id: int, user: User, db: Session):
    """(account, None) or (None, the refusal to return)."""
    if not core.flags(db)["module"]:
        return None, _off()
    if not _post_ok(request):
        return None, _refuse("missing X-TT header", 403)
    acc = core.user_account(db, user, account_id)
    if acc is None:
        return None, _j({"ok": False, "error": "not your account"}, 403)
    return acc, None


def _acc_reply(db: Session, acc: TTAccount, **extra) -> JSONResponse:
    bridge = db.get(TTBridge, acc.bridge_id) if acc.bridge_id else None
    return _j({"ok": True, "account": core.account_dict(acc, core.flags(db), core.now_utc(), bridge), **extra})


@router.post(PREFIX + "/account/{account_id}/connect")
def account_connect(account_id: int, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    acc, no = _acc_post(request, account_id, user, db)
    if no:
        return no
    if not acc.secret_sealed:
        return _refuse("No password is stored for this account. Enter it again first.")
    acc.desired, acc.needs_reconcile = "connected", True
    acc.conn_status, acc.conn_detail = "connecting", ""
    core.journal(db, "account.connect", "connect asked", account_id=acc.id, user_id=user.id, actor=f"user:{user.id}")
    db.commit()
    return _acc_reply(db, acc)


@router.post(PREFIX + "/account/{account_id}/disconnect")
def account_disconnect(account_id: int, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    acc, no = _acc_post(request, account_id, user, db)
    if no:
        return no
    acc.desired = "disconnected"
    core.journal(db, "account.disconnect", "disconnect asked; open positions and pending orders at the broker are not touched", account_id=acc.id,
                 user_id=user.id, actor=f"user:{user.id}")
    db.commit()
    return _acc_reply(db, acc)


@router.post(PREFIX + "/account/{account_id}/secret")
def account_secret(account_id: int, request: Request, body: dict = Body(default={}), user: User = Depends(current_user), db: Session = Depends(get_db)):
    acc, no = _acc_post(request, account_id, user, db)
    if no:
        return no
    if "password" in body:
        return _refuse("A plain password was sent. It was not stored; the page must lock it first.", 400)
    b, why = _check_seal(db, acc.bridge_id, body.get("sealed"), body.get("fp"))
    if b is None:
        return _refuse(why)
    acc.secret_sealed, acc.secret_fp, acc.secret_set_at = body["sealed"], b.key_fingerprint, core.now_utc()
    acc.cred_revision = (acc.cred_revision or 0) + 1
    core.journal(db, "account.secret", "a new password was stored, locked to the execution service's key", account_id=acc.id, user_id=user.id, actor=f"user:{user.id}")
    audit(db, "tt.account.secret", f"account {acc.id}: credential replaced", user_id=user.id, request=request)
    return _acc_reply(db, acc)


@router.post(PREFIX + "/account/{account_id}/revoke")
def account_revoke(account_id: int, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    acc, no = _acc_post(request, account_id, user, db)
    if no:
        return no
    acc.secret_sealed, acc.secret_fp, acc.secret_set_at = "", "", None
    acc.cred_revision = (acc.cred_revision or 0) + 1          # the bridge's worker holds the old revision: it logs out and forgets
    acc.desired = "disconnected"
    core.journal(db, "account.revoked", "the stored password was deleted and the execution service told to forget it; nothing at the broker was touched",
                 account_id=acc.id, user_id=user.id, actor=f"user:{user.id}")
    audit(db, "tt.account.revoke", f"account {acc.id}: credential deleted", user_id=user.id, request=request)
    return _acc_reply(db, acc)


@router.post(PREFIX + "/account/{account_id}/archive")
def account_archive(account_id: int, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    acc, no = _acc_post(request, account_id, user, db)
    if no:
        return no
    acc.secret_sealed, acc.secret_fp, acc.secret_set_at = "", "", None
    acc.cred_revision = (acc.cred_revision or 0) + 1
    acc.desired, acc.archived, acc.algo_on = "disconnected", True, False
    core.journal(db, "account.removed", "removed from the terminal; its history rows are kept; nothing at the broker was touched", account_id=acc.id,
                 user_id=user.id, actor=f"user:{user.id}")
    audit(db, "tt.account.archive", f"account {acc.id} removed from the terminal", user_id=user.id, request=request)
    return _j({"ok": True})


@router.post(PREFIX + "/account/{account_id}/watch")
def account_watch(account_id: int, request: Request, body: dict = Body(default={}), user: User = Depends(current_user), db: Session = Depends(get_db)):
    acc, no = _acc_post(request, account_id, user, db)
    if no:
        return no
    syms = body.get("symbols")
    if not isinstance(syms, list) or len(syms) > 40:
        return _refuse("Market Watch holds at most 40 symbols.")
    clean = []
    for s in syms:
        s = str(s).strip()[:32]
        if not orders._SYMBOL.match(s):
            return _refuse(f"'{s}' is not a symbol name.")
        if s not in clean:
            clean.append(s)
    acc.watch = clean
    db.commit()
    return _j({"ok": True, "watch": clean})


@router.post(PREFIX + "/account/{account_id}/risk")
def account_risk(account_id: int, request: Request, body: dict = Body(default={}), user: User = Depends(current_user), db: Session = Depends(get_db)):
    acc, no = _acc_post(request, account_id, user, db)
    if no:
        return no
    clean, why = risk_mod.validate_settings(body)
    if clean is None:
        return _refuse(why)
    before = risk_mod.settings(acc.risk)
    merged = dict(acc.risk or {})
    merged.update(clean)
    after = risk_mod.settings(merged)
    changes = [f"{k}: {before[k]!r} -> {after[k]!r}" for k in sorted(after) if before[k] != after[k]]
    if changes:
        acc.risk = merged
        core.journal(db, "risk.changed", "; ".join(changes), account_id=acc.id, user_id=user.id, actor=f"user:{user.id}", data={"before": before, "after": after})
        audit(db, "tt.risk.change", f"account {acc.id}: " + "; ".join(changes), user_id=user.id, request=request)      # CLAUDE.md rule 3
    return _j({"ok": True, "risk": after, "changes": changes})


@router.post(PREFIX + "/account/{account_id}/algo")
def account_algo(account_id: int, request: Request, body: dict = Body(default={}), user: User = Depends(current_user), db: Session = Depends(get_db)):
    """ALGO ON / OFF. This writes ONE flag on the account and two lines of record. It queues no command: no position
    is closed, no order cancelled, no stop moved, no setting or history changed. Cancelling and closing are
    `/bulk`, a separate button a person presses himself."""
    acc, no = _acc_post(request, account_id, user, db)
    if no:
        return no
    on = body.get("on")
    if not isinstance(on, bool):
        return _refuse("on is true or false")
    if on != bool(acc.algo_on):
        acc.algo_on = on
        words = ("Algo Trading ON: authorised strategies may place orders, each through the risk engine" if on else
                 "Algo Trading OFF: no new automated order. Nothing was closed, cancelled or changed.")
        core.journal(db, "algo.on" if on else "algo.off", words, account_id=acc.id, user_id=user.id, actor=f"user:{user.id}")
        audit(db, "tt.algo", f"account {acc.id}: algo {'ON' if on else 'OFF'}", user_id=user.id, request=request)
    return _j({"ok": True, "algo_on": bool(acc.algo_on)})


@router.post(PREFIX + "/account/{account_id}/emergency")
def account_emergency(account_id: int, request: Request, body: dict = Body(default={}), user: User = Depends(current_user), db: Session = Depends(get_db)):
    """THE EMERGENCY STOP, its own switch: while on, no NEW order can be queued for this account — manual or
    automated. Like Algo OFF it touches nothing at the broker, and it never blocks a close, a cancel or a stop change."""
    acc, no = _acc_post(request, account_id, user, db)
    if no:
        return no
    on = body.get("on")
    if not isinstance(on, bool):
        return _refuse("on is true or false")
    if on != bool(acc.emergency_stop):
        acc.emergency_stop = on
        acc.emergency_reason = str(body.get("reason") or "")[:200] if on else ""
        words = (f"EMERGENCY STOP ON ({acc.emergency_reason or 'no reason given'}): no new order. Nothing was closed, cancelled or changed." if on else
                 "Emergency stop released.")
        core.journal(db, "emergency.on" if on else "emergency.off", words, account_id=acc.id, user_id=user.id, actor=f"user:{user.id}")
        audit(db, "tt.emergency", f"account {acc.id}: emergency stop {'ON' if on else 'OFF'} {acc.emergency_reason}".strip(), user_id=user.id, request=request)
    return _j({"ok": True, "emergency_stop": bool(acc.emergency_stop)})


@router.post(PREFIX + "/strategies/save")
def strategies_save(request: Request, body: dict = Body(default={}), user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not core.flags(db)["module"]:
        return _off()
    if not _post_ok(request):
        return _refuse("missing X-TT header", 403)
    s, why, changes = algo.save(db, user.id, body)
    if s is None:
        db.rollback()
        return _refuse(why)
    db.flush()
    if changes:
        core.journal(db, "strategy.changed", f"{s.name or s.key}: " + "; ".join(changes), user_id=user.id, actor=f"user:{user.id}")
        audit(db, "tt.strategy.change", f"strategy {s.key}: " + "; ".join(changes)[:900], user_id=user.id, request=request)
    else:
        db.commit()
    return _j({"ok": True, "strategy": algo.strategy_dict(db, s), "changes": changes})


# ── admin: bridges and the module's two switches ────────────────────────────────────────────────────────────────

def _admin_post(request: Request, user: User):
    if not _post_ok(request):
        return _refuse("missing X-TT header", 403)
    if not user.is_admin:
        return _j({"ok": False, "error": "Admin access required"}, 403)
    return None


@router.post(PREFIX + "/flags")
def flags_set(request: Request, body: dict = Body(default={}), user: User = Depends(current_user), db: Session = Depends(get_db)):
    no = _admin_post(request, user)
    if no:
        return no
    key, on = body.get("key"), body.get("on")
    if key not in (core.FLAG_MODULE, core.FLAG_EXECUTION) or not isinstance(on, bool):
        return _refuse("key is trading_terminal or trading_terminal_execution; on is true or false")
    core.set_flag(db, key, on)
    core.journal(db, "flag." + key, f"{core.FLAG_WORDS[key]}: {'ON' if on else 'OFF'}", user_id=user.id, actor=f"user:{user.id}")
    audit(db, "tt.flag", f"{key} = {'on' if on else 'off'}", user_id=user.id, actor="admin", request=request)
    return _j({"ok": True, "flags": core.flags(db)})


@router.post(PREFIX + "/bridges/new")
def bridge_new(request: Request, body: dict = Body(default={}), user: User = Depends(current_user), db: Session = Depends(get_db)):
    no = _admin_post(request, user)
    if no:
        return no
    if not core.flags(db)["module"]:
        return _off()
    name = str(body.get("name") or "").strip()[:80]
    if len(name) < 2:
        return _refuse("Give the execution service a name.")
    token, prefix, digest = bridge_door.new_token()
    b = TTBridge(name=name, token_hash=digest, token_prefix=prefix, created_by=user.id, info={})
    db.add(b)
    db.flush()
    core.journal(db, "bridge.enrolled", f"execution service '{name}' enrolled; its token was shown once", user_id=user.id, actor=f"user:{user.id}")
    audit(db, "tt.bridge.new", f"bridge {b.id} '{name}' enrolled", user_id=user.id, actor="admin", request=request)
    return _j({"ok": True, "bridge": core.bridge_dict(b, core.now_utc()), "token": token})


@router.post(PREFIX + "/bridges/{bridge_id}/confirm")
def bridge_confirm(bridge_id: int, request: Request, body: dict = Body(default={}), user: User = Depends(current_user), db: Session = Depends(get_db)):
    """An admin types the fingerprint the bridge printed on ITS OWN screen. Only when it equals the key that arrived
    here is that key used. Two witnesses: this server's copy and the Windows box's own word."""
    no = _admin_post(request, user)
    if no:
        return no
    b = db.get(TTBridge, bridge_id)
    if b is None or b.revoked:
        return _refuse("no such execution service")
    typed = re.sub(r"[^0-9a-f]", "", str(body.get("fingerprint") or "").lower())
    pending = bool(b.pending_public_key)
    want = b.pending_fingerprint if pending else b.key_fingerprint
    if not want:
        return _refuse("This execution service has not presented a key yet. Start it first.")
    if len(typed) < 32 or not want.startswith(typed):
        core.journal(db, "bridge.confirm_failed", f"a fingerprint typed for '{b.name}' did not match the key that arrived", user_id=user.id, actor=f"user:{user.id}")
        db.commit()
        return _refuse("That is not the fingerprint of the key that arrived here. Nothing was confirmed. Read it again from the execution service's own screen.")
    if pending:
        b.public_key, b.key_fingerprint = b.pending_public_key, b.pending_fingerprint
        b.pending_public_key = b.pending_fingerprint = ""
    b.key_confirmed = True
    core.journal(db, "bridge.key_confirmed", f"key {b.key_fingerprint[:32]} of '{b.name}' confirmed" + (" (it replaces the earlier key; passwords locked to that one must be entered again)" if pending else ""),
                 user_id=user.id, actor=f"user:{user.id}")
    audit(db, "tt.bridge.confirm", f"bridge {b.id}: key {b.key_fingerprint[:32]} confirmed", user_id=user.id, actor="admin", request=request)
    return _j({"ok": True, "bridge": core.bridge_dict(b, core.now_utc())})


@router.post(PREFIX + "/bridges/{bridge_id}/revoke")
def bridge_revoke(bridge_id: int, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    no = _admin_post(request, user)
    if no:
        return no
    b = db.get(TTBridge, bridge_id)
    if b is None:
        return _refuse("no such execution service")
    b.revoked = True
    core.journal(db, "bridge.revoked", f"execution service '{b.name}' revoked: its token no longer opens any door, and it forgets every password at its next call",
                 user_id=user.id, actor=f"user:{user.id}")
    audit(db, "tt.bridge.revoke", f"bridge {b.id} revoked", user_id=user.id, actor="admin", request=request)
    return _j({"ok": True})


# ── the bridge's doors ──────────────────────────────────────────────────────────────────────────────────────────

def _bridge(request: Request, db: Session):
    """(bridge, None) or (None, the refusal). The module's switch is read first: off = 404, the bridge waits."""
    if not core.flags(db)["module"]:
        return None, _off()
    b = bridge_door.bridge_for_token(db, request.headers.get("authorization"))
    if b is None:
        return None, _j({"ok": False, "error": "unknown or revoked token"}, 401)
    return b, None


@router.post(BRIDGE + "/hello")
def bridge_hello(request: Request, body: dict = Body(default={}), db: Session = Depends(get_db)):
    b, no = _bridge(request, db)
    if no:
        return no
    status, out = bridge_door.hello(db, b, body, core.now_utc())
    return _j(out, status)


@router.post(BRIDGE + "/sync")
def bridge_sync(request: Request, body: dict = Body(default={}), db: Session = Depends(get_db)):
    b, no = _bridge(request, db)
    if no:
        return no
    return _j(bridge_door.sync(db, b, body, core.now_utc()))


@router.post(BRIDGE + "/state")
def bridge_state(request: Request, body: dict = Body(default={}), db: Session = Depends(get_db)):
    b, no = _bridge(request, db)
    if no:
        return no
    status, out = bridge_door.state(db, b, body, core.now_utc())
    return _j(out, status)


@router.post(BRIDGE + "/tick")
def bridge_tick(request: Request, body: dict = Body(default={}), db: Session = Depends(get_db)):
    """5.317 — the chart's newest end between two state messages. It hands out nothing (`app/services/tt/live.py`)."""
    b, no = _bridge(request, db)
    if no:
        return no
    status, out = live.tick(db, b, body, core.now_utc())
    return _j(out, status)


@router.post(BRIDGE + "/result")
def bridge_result(request: Request, body: dict = Body(default={}), db: Session = Depends(get_db)):
    b, no = _bridge(request, db)
    if no:
        return no
    status, out = bridge_door.result(db, b, body, core.now_utc())
    return _j(out, status)
