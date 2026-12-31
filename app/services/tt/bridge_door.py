"""TRADING TERMINAL — the bridge's four doors (v5.306): hello, sync, state, result.

The bridge is the Windows service beside MetaTrader 5 (`agents/terminal_bridge/`). It CALLS; this platform never
calls it. Everything the terminal shows of a broker account arrived through `state`, and the only way a command is
ever called a success is `result` carrying the broker's own return code.

What these doors guarantee:
- A command leaves ONCE: QUEUED -> SENT is one conditional UPDATE, so two polls cannot both receive it.
- A command never leaves LATE: anything QUEUED past its time-to-live is EXPIRED before the hand-out.
- A command whose answer was lost is UNKNOWN until the broker's own history settles it; it is offered back to the
  bridge as `unresolved`, never re-sent.
- A sealed password goes only to the key an admin confirmed, and only while the account is wanted connected.
- After a lost link, `needs_reconcile` stays set until ONE message brings account, positions and orders together.
"""
from __future__ import annotations

import base64
import hashlib
import re
import secrets
from datetime import datetime

from sqlalchemy import func, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.tt import TTAccount, TTBars, TTBridge, TTCommand, TTDeal, TTHistOrder, TTState
from app.services.tt import core, orders
from app.services.tt import live as live_mod
from app.services.tt import watch as watch_mod

TOKEN_PREFIX = "ttb_"
POLL_S = 5
UNRESOLVED_AFTER_S = 15
_TAG = re.compile(r"^SM(\d+)")
OUTCOME_STATUS = {"done": "CONFIRMED", "partial": "PARTIAL", "rejected": "REJECTED", "not_executed": "NOT_EXECUTED", "unknown": "UNKNOWN"}
_DEAL_FIELDS = ("order", "position_id", "time", "time_msc", "type", "entry", "symbol", "volume", "price", "profit", "commission", "swap", "fee", "magic", "comment", "reason")
_ORDER_FIELDS = ("position_id", "time_setup", "time_done", "type", "state", "symbol", "volume_initial", "volume_current", "price_open", "price_stoplimit", "sl", "tp", "magic", "comment")
MAX_ROWS = 5000            # one message may not carry more history rows than this


def new_token() -> tuple[str, str, str]:
    """(token, prefix, sha256). Only the hash is stored; the token is shown once."""
    tok = TOKEN_PREFIX + secrets.token_urlsafe(32)
    return tok, tok[:10], hashlib.sha256(tok.encode()).hexdigest()


def bridge_for_token(db: Session, authorization: str | None) -> TTBridge | None:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    tok = authorization[7:].strip()
    if not tok.startswith(TOKEN_PREFIX):
        return None
    b = db.query(TTBridge).filter_by(token_hash=hashlib.sha256(tok.encode()).hexdigest()).first()
    return None if b is None or b.revoked else b


def key_fingerprint(public_key_b64: str) -> str | None:
    """The fingerprint of a P-256 public key given as base64 of its 65-byte uncompressed point; None when it is not one."""
    try:
        raw = base64.b64decode(public_key_b64, validate=True)
    except Exception:
        return None
    if len(raw) != 65 or raw[0] != 4:
        return None
    return hashlib.sha256(raw).hexdigest()


def usable_key(b: TTBridge) -> bool:
    """May a browser seal a password to this bridge now?"""
    return bool(b.public_key and b.key_confirmed and not b.pending_public_key and not b.revoked)


def hello(db: Session, b: TTBridge, body: dict, now: datetime) -> tuple[int, dict]:
    simulated = bool(body.get("simulated"))
    if simulated and get_settings().is_production:
        # A made-up broker on the real platform would put made-up prices on a trading screen.
        return 403, {"ok": False, "error": "a simulated bridge is refused by a production platform"}
    fp = key_fingerprint(str(body.get("public_key") or ""))
    if fp is None:
        return 400, {"ok": False, "error": "public_key is not a P-256 point (base64 of 65 bytes)"}
    pk = str(body["public_key"])
    if not b.public_key or (not b.key_confirmed and b.public_key != pk):
        b.public_key, b.key_fingerprint, b.key_confirmed = pk, fp, False
        b.pending_public_key = b.pending_fingerprint = ""
        core.journal(db, "bridge.key_presented", f"execution service '{b.name}' presented key {fp[:32]}; it waits for an admin to confirm it", actor=f"bridge:{b.id}")
    elif b.public_key != pk:
        if b.pending_public_key != pk:
            b.pending_public_key, b.pending_fingerprint = pk, fp
            core.journal(db, "bridge.key_changed", f"execution service '{b.name}' presented a DIFFERENT key {fp[:32]} than the confirmed {b.key_fingerprint[:32]}; "
                                                   "nothing is sealed to it until an admin confirms", actor=f"bridge:{b.id}")
    elif b.pending_public_key:
        b.pending_public_key = b.pending_fingerprint = ""      # the confirmed key is back
    b.version, b.host, b.simulated = str(body.get("version") or "")[:32], str(body.get("host") or "")[:120], simulated
    b.info = {"python": str(body.get("python") or "")[:40], "mt5_package": str(body.get("mt5_package") or "")[:40]}
    b.last_seen_at = now
    db.commit()
    status = "changed_awaiting_confirmation" if b.pending_public_key else ("confirmed" if b.key_confirmed else "awaiting_confirmation")
    return 200, {"ok": True, "bridge_id": b.id, "name": b.name, "key_status": status, "fingerprint": fp, "poll_s": POLL_S, "now": core.iso(now)}


def note_lost(db: Session, acc: TTAccount, now: datetime) -> None:
    """A wanted-connected account with no state for a minute has LOST its link: automated orders wait for a full
    re-read. Called wherever the account is looked at, so the flag does not depend on the bridge coming back."""
    if acc.desired == "connected" and not acc.needs_reconcile:
        a = core.age_s(acc.last_sync_at, now)
        if a is not None and a > core.LINK_OFFLINE_S:
            acc.needs_reconcile = True
            core.journal(db, "link.lost", f"no state from the execution service for {a:.0f} s; automated orders are blocked until the account is read again",
                         account_id=acc.id)


def sync(db: Session, b: TTBridge, body: dict, now: datetime) -> dict:
    b.last_seen_at = now
    workers = body.get("workers") if isinstance(body.get("workers"), dict) else {}
    out = []
    can_open = b.key_confirmed and not b.pending_public_key
    for acc in db.query(TTAccount).filter_by(bridge_id=b.id, archived=False).order_by(TTAccount.id):
        note_lost(db, acc, now)
        w = workers.get(str(acc.id)) or {}
        if w and not w.get("alive") and w.get("status"):
            # No worker is reporting state for it; the supervisor's own word is all there is.
            st, detail = str(w["status"])[:16], str(w.get("detail") or "")[:300]
            if (st, detail) != (acc.conn_status, acc.conn_detail):
                acc.conn_status, acc.conn_detail = st, detail
                core.journal(db, f"link.{st}", detail, account_id=acc.id, actor=f"bridge:{b.id}")
        sealed = ""
        if acc.desired == "connected":
            if not acc.secret_sealed:
                acc.conn_status, acc.conn_detail = "no_credential", "No password is stored for this account."
            elif not can_open or acc.secret_fp != b.key_fingerprint:
                acc.conn_status, acc.conn_detail = "seal_mismatch", "The stored password was locked to another key. Enter it again."
            else:
                sealed = acc.secret_sealed
        out.append({"id": acc.id, "login": acc.login, "server": acc.server, "broker": acc.broker, "desired": acc.desired,
                    "cred_revision": acc.cred_revision, "sealed": sealed})
    db.commit()
    return {"ok": True, "now": core.iso(now), "accounts": out}


def _f(v) -> float:
    try:
        return float(v or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _i(v) -> int | None:
    try:
        return None if v is None else int(v)
    except (TypeError, ValueError):
        return None


def _store_history(db: Session, acc_id: int, deals, hist_orders, now: datetime) -> None:
    for rows, model, fields in ((deals, TTDeal, _DEAL_FIELDS), (hist_orders, TTHistOrder, _ORDER_FIELDS)):
        if not isinstance(rows, list) or not rows:
            continue
        rows = [r for r in rows[:MAX_ROWS] if isinstance(r, dict) and _i(r.get("ticket")) is not None]
        tickets = [int(r["ticket"]) for r in rows]
        have = {t for (t,) in db.query(model.ticket).filter(model.account_id == acc_id, model.ticket.in_(tickets))} if tickets else set()
        for r in rows:
            t = int(r["ticket"])
            if t in have:
                continue                       # the broker's history does not change; the first sight stands
            have.add(t)
            row = model(account_id=acc_id, ticket=t, first_seen_at=now)
            for k in fields:
                v = r.get(k)
                if k in ("order", "position_id", "time", "time_msc", "time_setup", "time_done", "magic"):
                    setattr(row, k, _i(v) if k in ("order", "position_id", "time_msc", "magic") else (_i(v) or 0))
                elif k in ("type", "entry", "symbol", "comment", "reason", "state"):
                    setattr(row, k, str(v or "")[:64 if k == "comment" else 32])
                else:
                    setattr(row, k, _f(v))
            m = _TAG.match(row.comment or "")
            if m:
                row.command_id = int(m.group(1))
            db.add(row)


def state(db: Session, b: TTBridge, body: dict, now: datetime) -> tuple[int, dict]:
    b.last_seen_at = now
    acc = db.get(TTAccount, _i(body.get("account_id")) or 0)
    if acc is None or acc.bridge_id != b.id or acc.archived:
        db.commit()
        return 200, {"ok": False, "desired": "disconnected", "cred_revision": -1, "error": "not an account of this bridge"}
    if acc.desired != "connected" or _i(body.get("cred_revision")) != acc.cred_revision:
        if acc.desired != "connected" and acc.conn_status != "disconnected":
            acc.conn_status, acc.conn_detail = "disconnected", ""
            core.journal(db, "link.disconnected", "the execution service logged out", account_id=acc.id, actor=f"bridge:{b.id}")
        db.commit()
        return 200, {"ok": True, "now": core.iso(now), "desired": acc.desired, "cred_revision": acc.cred_revision, "fast": False, "watch": [],
                     "chart": None, "history_from": 0, "commands": [], "unresolved": []}

    note_lost(db, acc, now)
    st = db.get(TTState, acc.id)
    if st is None:
        st = TTState(account_id=acc.id, seq=0)
        db.add(st)
    conn = body.get("conn") if isinstance(body.get("conn"), dict) else {}
    cstatus = str(conn.get("status") or "error")[:16]
    cdetail = str(conn.get("detail") or "")[:300]
    was_connected = acc.conn_status == "connected"
    if (cstatus, cdetail) != (acc.conn_status, acc.conn_detail):
        core.journal(db, f"link.{cstatus}", cdetail, account_id=acc.id, actor=f"bridge:{b.id}")
        acc.conn_status, acc.conn_detail = cstatus, cdetail
    live = cstatus == "connected" and conn.get("terminal_connected") is not False
    st.terminal = {"terminal_connected": conn.get("terminal_connected"), "trade_allowed": conn.get("trade_allowed"), "ping_ms": conn.get("ping_ms")}
    st.seq = _i(body.get("seq")) or 0
    acc.simulated = bool(b.simulated)

    if live:
        if acc.last_connected_at is None or not was_connected:
            acc.last_connected_at = now
        acc.last_sync_at = now
        a = body.get("account")
        if isinstance(a, dict):
            st.account, st.account_at = a, now
            tm = _i(a.get("trade_mode"))
            if tm != acc.broker_trade_mode:
                core.journal(db, "account.mode", f"the broker says this account is {core.MODE_WORD.get(tm, 'NOT KNOWN')}", account_id=acc.id, actor=f"bridge:{b.id}")
            acc.broker_trade_mode = tm
            acc.broker_company, acc.broker_server = str(a.get("company") or "")[:120], str(a.get("server") or "")[:80]
            acc.broker_name, acc.currency, acc.leverage = str(a.get("name") or "")[:120], str(a.get("currency") or "")[:8], _i(a.get("leverage"))
        if isinstance(body.get("positions"), list):
            st.positions, st.positions_at = body["positions"], now
        if isinstance(body.get("orders"), list):
            st.orders, st.orders_at = body["orders"], now
        if isinstance(body.get("quotes"), dict):
            st.quotes, st.quotes_at = body["quotes"], now
        if isinstance(body.get("symbols"), dict):
            merged = dict(st.symbols or {})
            merged.update(body["symbols"])
            st.symbols, st.symbols_at = merged, now
        if isinstance(body.get("all_symbols"), list):
            st.all_symbols = [str(s)[:32] for s in body["all_symbols"][:20000]]
        if body.get("server_now") is not None:
            st.server_now = _i(body.get("server_now"))
        if isinstance(body.get("deals"), list):
            st.history_at = now
        _store_history(db, acc.id, body.get("deals"), body.get("hist_orders"), now)
        for item in (body.get("bars") if isinstance(body.get("bars"), list) else [])[:4]:
            sym, tf, bars = str(item.get("symbol") or "")[:32], str(item.get("tf") or "")[:4], item.get("bars")
            if not sym or tf not in core.TIMEFRAMES or not isinstance(bars, list):
                continue
            row = db.query(TTBars).filter_by(account_id=acc.id, symbol=sym, tf=tf).first()
            if row is None:
                row = TTBars(account_id=acc.id, symbol=sym, tf=tf)
                db.add(row)
            row.bars, row.updated_at = bars[-1000:], now
            db.flush()                         # sessions here do not autoflush: the same chart twice in one message must find its row
        if acc.needs_reconcile and body.get("full") and all(isinstance(body.get(k), t) for k, t in (("account", dict), ("positions", list), ("orders", list))):
            acc.needs_reconcile = False
            core.journal(db, "link.reconciled", f"account, {len(body['positions'])} position(s) and {len(body['orders'])} pending order(s) read together from the broker",
                         account_id=acc.id, actor=f"bridge:{b.id}")
    db.flush()

    # work for the bridge
    orders.expire_stale(db, acc.id, now)
    fl = core.flags(db)
    handed = []
    if live:
        for c in db.query(TTCommand).filter_by(account_id=acc.id, status="QUEUED").order_by(TTCommand.id).limit(20):
            if not fl["execution"]:
                c.status, c.done_at, c.status_detail = "EXPIRED", now, "Order sending was switched off before the execution service took it. It was never sent."
                core.journal(db, "command.expired", c.status_detail, account_id=acc.id, command_id=c.id)
                db.flush()
                continue
            if acc.emergency_stop and c.kind in ("open", "pending", "modify_order"):
                # 5.306 (29 Dec) — the stop was pressed in the seconds between the click and this hand-out. "No new
                # order from the moment it is pressed" has to be true here too; a close, a cancel and a stop change
                # still go out (nothing blocks a way out).
                c.status, c.done_at, c.status_detail = "EXPIRED", now, "The emergency stop was pressed before the execution service took it. It was never sent."
                core.journal(db, "command.expired", c.status_detail, account_id=acc.id, command_id=c.id)
                db.flush()
                continue
            took = db.execute(update(TTCommand).where(TTCommand.id == c.id, TTCommand.status == "QUEUED").values(status="SENT", sent_at=now)).rowcount
            if took != 1:
                continue                       # another poll took it in the same instant
            tag = f"SM{c.id}"
            handed.append({"id": c.id, "tag": tag, "kind": c.kind, "symbol": c.symbol, "side": c.side, "order_type": c.order_type, "volume": c.volume,
                           "price": c.price, "stoplimit": c.stoplimit, "sl": c.sl, "tp": c.tp, "expire_minutes": c.expire_minutes, "deviation": c.deviation,
                           "ticket": c.ticket, "magic": core.MAGIC_BASE + (c.strategy_id or 0), "comment": tag, "ttl_s": core.COMMAND_TTL_S})
            core.journal(db, "command.sent", "handed to the execution service", account_id=acc.id, command_id=c.id, actor=f"bridge:{b.id}")
    unresolved = []
    for c in db.query(TTCommand).filter(TTCommand.account_id == acc.id, TTCommand.status.in_(("SENT", "UNKNOWN"))).order_by(TTCommand.id).limit(50):
        a = core.age_s(c.sent_at, now)
        if c.status == "UNKNOWN" or (a is not None and a > UNRESOLVED_AFTER_S and c.id not in {h["id"] for h in handed}):
            unresolved.append({"id": c.id, "tag": f"SM{c.id}", "kind": c.kind, "symbol": c.symbol, "ticket": c.ticket, "sent_at": core.iso(c.sent_at)})

    watch = list(watch_mod.watch_for(db, acc, st)["watch"])      # 5.310: by the broker's names (`tt/watch.py`)
    for row in (st.positions or []) + (st.orders or []):      # an open position's symbol is always quoted
        s = row.get("symbol")
        if s and s not in watch:
            watch.append(s)
    chart = None
    ch = live_mod.chart_wanted(acc, now)
    if ch is not None:
        chart = {"symbol": ch["symbol"], "tf": ch["tf"], "count": 500}
        if ch["symbol"] not in watch:
            watch.append(ch["symbol"])
    viewed = core.age_s(acc.viewed_at, now)
    busy = bool(handed or unresolved) or db.query(TTCommand.id).filter(TTCommand.account_id == acc.id, TTCommand.status.in_(("QUEUED", "SENT", "UNKNOWN"))).first() is not None
    newest = db.query(func.max(TTDeal.time)).filter(TTDeal.account_id == acc.id).scalar()
    db.commit()
    return 200, {"ok": True, "now": core.iso(now), "desired": acc.desired, "cred_revision": acc.cred_revision,
                 "fast": bool(busy or chart is not None or (viewed is not None and viewed <= core.VIEW_FAST_S)), "watch": watch[:60], "chart": chart,
                 "history_from": max(0, int(newest) - 3600) if newest else 0, "commands": handed, "unresolved": unresolved,
                 # 5.317, two keys an older service does not read: the pace of the small chart messages (door `tick`), and whether
                 # the page has the depth-of-market panel open for that chart
                 "tick_s": live_mod.TICK_S if chart is not None else None, "book": bool(ch and ch["book"])}


_WORDS = {"CONFIRMED": "CONFIRMED by the broker", "PARTIAL": "PARTLY FILLED by the broker", "REJECTED": "REJECTED by the broker",
          "NOT_EXECUTED": "NOT EXECUTED", "UNKNOWN": "sent, and the broker's answer is NOT KNOWN yet"}


def result(db: Session, b: TTBridge, body: dict, now: datetime) -> tuple[int, dict]:
    b.last_seen_at = now
    c = db.get(TTCommand, _i(body.get("command_id")) or 0)
    acc = db.get(TTAccount, c.account_id) if c else None
    if c is None or acc is None or acc.bridge_id != b.id or _i(body.get("account_id")) != acc.id:
        db.commit()
        # 200 and not 404: on this wire 404 means "the module is off, ask again later" (contract, section 2), and a
        # service that read it so would offer this result for ever. The answer is final: this command is not its own.
        return 200, {"ok": False, "final": True, "error": "no such command for this bridge; nothing was stored"}
    status = OUTCOME_STATUS.get(str(body.get("outcome") or ""))
    if status is None:
        return 400, {"ok": False, "error": "unknown outcome"}
    if c.status not in ("SENT", "UNKNOWN"):
        db.commit()
        return 200, {"ok": True, "status": c.status, "note": "already settled; nothing changed"}
    if status == "UNKNOWN" and c.status == "UNKNOWN":
        db.commit()
        return 200, {"ok": True, "status": c.status}
    retcode = _i(body.get("retcode"))
    c.status = status
    c.broker_retcode, c.broker_order, c.broker_deal = retcode, _i(body.get("order")), _i(body.get("deal"))
    price, vol = body.get("price"), body.get("volume")
    c.fill_price = float(price) if isinstance(price, (int, float)) and price else None
    c.fill_volume = float(vol) if isinstance(vol, (int, float)) and vol else None
    c.broker = {k: body.get(k) for k in ("outcome", "retcode", "retcode_name", "comment", "order", "deal", "price", "volume", "bid", "ask", "guard", "latency_ms", "request")}
    guard, rname, comment = str(body.get("guard") or ""), str(body.get("retcode_name") or ""), str(body.get("comment") or "")
    parts = [_WORDS[status]]
    if status in ("CONFIRMED", "PARTIAL"):
        if c.broker_order:
            parts.append(f"order {c.broker_order}")
        if c.broker_deal:
            parts.append(f"deal {c.broker_deal}")
        if c.fill_volume is not None and c.fill_price is not None:
            parts.append(f"{c.fill_volume:g} at {c.fill_price:g}")
        entry = ((c.risk or {}).get("calc") or {}).get("entry")
        if c.kind == "open" and c.fill_price is not None and isinstance(entry, (int, float)):
            slip = (c.fill_price - entry) if c.side == "BUY" else (entry - c.fill_price)
            parts.append(f"slippage {slip:+g} against the price you saw" if abs(slip) > 1e-12 else "no slippage against the price you saw")
        if status == "PARTIAL" and c.volume and c.fill_volume is not None:
            parts.append(f"{c.volume - c.fill_volume:g} of {c.volume:g} was NOT filled")
    elif status == "REJECTED":
        parts.append(f"{rname or 'retcode'} {retcode if retcode is not None else ''}".strip())
        if comment:
            parts.append(comment)
    elif status == "NOT_EXECUTED":
        parts.append(f"guard {guard}" if guard else "never sent")
        if comment:
            parts.append(comment)
    else:
        parts.append("it will be settled from the broker's own history; do not send it again")
    c.status_detail = " · ".join(parts)[:400]
    if status != "UNKNOWN":
        c.done_at = now
    core.journal(db, f"command.{status.lower()}", c.status_detail, account_id=acc.id, command_id=c.id, user_id=c.user_id, actor=f"bridge:{b.id}",
                 data={"retcode": retcode, "retcode_name": rname, "guard": guard, "latency_ms": body.get("latency_ms")})
    db.commit()
    return 200, {"ok": True, "status": c.status}
