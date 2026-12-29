"""TRADING TERMINAL — from an intent to a command (v5.306).

`place` is the ONE door by which anything becomes a command for the bridge: a manual click (`source="manual"`), a
bulk action, or an authorised strategy's proposal (`services/tt/algo.propose`). It reads the account's newest
picture, lets the risk engine judge, and writes the command either way — REFUSED with its reasons, or QUEUED.

What this module never does: it never marks a command a success (only the bridge's report of the BROKER'S answer
does, in `services/tt/bridge_door.result`), it never retries, and it never sends anything late — a command nobody
took within `COMMAND_TTL_S` becomes EXPIRED.
"""
from __future__ import annotations

import re
import uuid
from datetime import timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.tt import TTAccount, TTCommand, TTState
from app.services.tt import core, risk as risk_mod

_CLIENT_ID = re.compile(r"^[A-Za-z0-9_.:-]{8,64}$")
_SYMBOL = re.compile(r"^[A-Za-z0-9_.#!+\-]{1,32}$")
_FIELDS = ("kind", "symbol", "side", "order_type", "volume", "risk_pct", "price", "stoplimit", "sl", "tp", "expire_minutes", "ticket", "deviation")
BULK = {"cancel_all_pending": "CANCEL ALL", "close_all_positions": "CLOSE ALL"}


def clean(body: dict) -> tuple[dict | None, str]:
    """The order fields of a request, typed. (None, why) when a field is not what it must be."""
    o: dict = {}
    for k in _FIELDS:
        v = body.get(k)
        if v is None or v == "":
            o[k] = None
        elif k in ("kind", "symbol", "side", "order_type"):
            o[k] = str(v).strip()[:32]
        else:
            n = risk_mod._num(v)
            if n is None:
                return None, f"'{k}' is not a number"
            o[k] = n
    o["kind"] = (o["kind"] or "").lower()
    o["side"] = (o["side"] or "").upper() or None
    o["order_type"] = (o["order_type"] or "").upper().replace(" ", "_") or None
    if o["symbol"] is not None and not _SYMBOL.match(o["symbol"]):
        return None, "that is not a symbol name"
    for k in ("expire_minutes", "ticket", "deviation"):
        if o[k] is not None:
            if o[k] != int(o[k]) or o[k] < 0:
                return None, f"'{k}' must be a whole number"
            o[k] = int(o[k])
    if o["kind"] == "open" and o["order_type"] not in (None, "MARKET"):
        o["kind"] = "pending"            # the ticket sends one shape; the type decides
    if o["kind"] == "pending" and o["order_type"] == "MARKET":
        o["kind"] = "open"
    return o, ""


def expire_stale(db: Session, acc_id: int, now) -> int:
    """QUEUED commands older than the time-to-live become EXPIRED. Called before commands are handed out and before
    a state is shown, so an order can never leave late. Returns how many expired."""
    cut = now - timedelta(seconds=core.COMMAND_TTL_S)
    n = 0
    for c in db.query(TTCommand).filter(TTCommand.account_id == acc_id, TTCommand.status == "QUEUED", TTCommand.created_at < cut):
        c.status, c.done_at = "EXPIRED", now
        c.status_detail = f"The execution service did not take it within {core.COMMAND_TTL_S} s. It was never sent and never will be."
        core.journal(db, "command.expired", c.status_detail, account_id=acc_id, command_id=c.id, user_id=c.user_id)
        n += 1
    if n:
        # This platform's sessions do NOT autoflush (app/database.py). Without this line the hand-out query that
        # follows would still find the row QUEUED in the database and send an order that had just expired.
        db.flush()
    return n


def _command(acc: TTAccount, user_id: int | None, client_id: str, o: dict, v: risk_mod.Verdict, source: str, strategy_id: int | None, batch: str) -> TTCommand:
    risk = {"rule": risk_mod.RULE, "verdict": v.verdict, "reasons": v.reasons, "calc": v.calc}
    return TTCommand(account_id=acc.id, user_id=user_id, client_id=client_id, kind=o["kind"], symbol=o.get("symbol") or "", side=risk_mod.side_of(o) or "",
                     order_type=o.get("order_type") or "", volume=o.get("volume"), price=o.get("price"), stoplimit=o.get("stoplimit"), sl=o.get("sl"),
                     tp=o.get("tp"), expire_minutes=o.get("expire_minutes"), deviation=o.get("deviation"), ticket=o.get("ticket"), source=source,
                     strategy_id=strategy_id, batch=batch, risk=risk, status="QUEUED" if v.ok else "REFUSED",
                     status_detail="" if v.ok else "; ".join(r["text"] for r in v.reasons if r["blocks"])[:400])


def _describe(o: dict) -> str:
    k = o.get("kind")
    vol = "" if o.get("volume") is None else f"{o['volume']:g} "
    if k == "open":
        return f"{risk_mod.side_of(o)} {vol}{o.get('symbol')} at market, SL {o.get('sl')}, TP {o.get('tp')}"
    if k == "pending":
        return f"{(o.get('order_type') or '').replace('_', ' ')} {vol}{o.get('symbol')} at {o.get('price')}, SL {o.get('sl')}, TP {o.get('tp')}"
    if k == "close":
        return f"close {('all of' if o.get('volume') is None else vol.strip() + ' of')} position {o.get('ticket')} ({o.get('symbol')})"
    if k == "modify":
        return f"position {o.get('ticket')} ({o.get('symbol')}): SL {o.get('sl')}, TP {o.get('tp')}"
    if k == "cancel":
        return f"cancel pending order {o.get('ticket')} ({o.get('symbol')})"
    return f"pending order {o.get('ticket')} ({o.get('symbol')}): price {o.get('price')}, SL {o.get('sl')}, TP {o.get('tp')}"


def place(db: Session, acc: TTAccount, body: dict, *, user_id: int | None, actor: str, preview: bool = False, source: str = "manual",
          strategy: dict | None = None, strategy_id: int | None = None, batch: str = "", now=None) -> dict:
    """Judge one intent and, unless `preview`, store it. Returns the contract's reply (3.2)."""
    now = now or core.now_utc()
    o, why = clean(body)
    if o is None:
        return {"ok": False, "error": why, "verdict": "REFUSE", "reasons": [{"code": "BAD_FIELD", "text": why, "blocks": True}], "calc": {}, "command": None}
    client_id = str(body.get("client_id") or "")
    if not preview:
        if not _CLIENT_ID.match(client_id):
            return {"ok": False, "error": "client_id is missing", "verdict": "REFUSE", "reasons": [], "calc": {}, "command": None}
        # ONE CLICK, ONE ORDER: the same client_id returns what the first call made and places nothing.
        first = db.query(TTCommand).filter_by(account_id=acc.id, client_id=client_id).first()
        if first is not None:
            return {"ok": first.status != "REFUSED", "verdict": (first.risk or {}).get("verdict", ""), "reasons": (first.risk or {}).get("reasons", []),
                    "calc": (first.risk or {}).get("calc", {}), "command": core.command_dict(first), "repeat": True}
        expire_stale(db, acc.id, now)

    st = db.get(TTState, acc.id)
    if o["kind"] == "modify_order" and st is not None and st.orders:
        od = risk_mod._find(st.orders, o.get("ticket"))
        if od is not None:                      # a field left empty keeps the order's own value; SL / TP are the full new values
            o["price"] = o["price"] if o["price"] is not None else od.get("price_open")
            if o["stoplimit"] is None and str(od.get("type") or "").endswith("STOP_LIMIT"):
                o["stoplimit"] = od.get("price_stoplimit")
    fl = core.flags(db)
    ctx = core.build_ctx(db, acc, st, fl, now, source=source, strategy=strategy)
    v = risk_mod.judge(o, ctx)
    out = {"ok": v.ok, "verdict": v.verdict, "reasons": v.reasons, "calc": v.calc, "command": None}
    if preview:
        return out
    cmd = _command(acc, user_id, client_id, v.order, v, source, strategy_id, batch)
    db.add(cmd)
    try:
        db.flush()
    except IntegrityError:                      # two requests with one client_id in the same instant: the first one stands
        db.rollback()
        first = db.query(TTCommand).filter_by(account_id=acc.id, client_id=client_id).first()
        return {**out, "ok": bool(first and first.status != "REFUSED"), "command": core.command_dict(first) if first else None, "repeat": True}
    words = _describe(v.order)
    if v.ok:
        core.journal(db, "command.queued", f"{words} — accepted by the risk engine, waiting for the execution service", account_id=acc.id,
                     user_id=user_id, actor=actor, command_id=cmd.id, data={"calc": v.calc, "warnings": [r for r in v.reasons if not r["blocks"]]})
    else:
        core.journal(db, "command.refused", f"{words} — REFUSED: {cmd.status_detail}", account_id=acc.id, user_id=user_id, actor=actor,
                     command_id=cmd.id, data={"calc": v.calc, "reasons": v.reasons})
    db.commit()
    out["command"] = core.command_dict(cmd)
    if not v.ok:
        out["error"] = cmd.status_detail
    return out


def bulk(db: Session, acc: TTAccount, action: str, confirm: str, client_id: str, *, user_id: int, actor: str) -> dict:
    """CANCEL ALL pending orders, or CLOSE ALL positions: one command per ticket the broker reported, each through
    `place` like any other. The ONLY caller is the person's own button — no switch calls this."""
    if action not in BULK:
        return {"ok": False, "error": "unknown action"}
    if confirm != BULK[action]:
        return {"ok": False, "error": f"Type {BULK[action]} to confirm."}
    if not _CLIENT_ID.match(client_id or ""):
        return {"ok": False, "error": "client_id is missing"}
    st = db.get(TTState, acc.id)
    rows = (st.orders if action == "cancel_all_pending" else st.positions) if st else None
    if rows is None:
        return {"ok": False, "error": "The broker's list is not known right now, so nothing was sent."}
    batch = f"{action}:{uuid.uuid4().hex[:12]}"
    kind = "cancel" if action == "cancel_all_pending" else "close"
    core.journal(db, f"bulk.{action}", f"{BULK[action]} asked for {len(rows)} ticket(s)", account_id=acc.id, user_id=user_id, actor=actor, data={"batch": batch})
    out = []
    for row in rows:
        t = row.get("ticket")
        res = place(db, acc, {"kind": kind, "ticket": t, "client_id": f"{client_id[:40]}:{t}"}, user_id=user_id, actor=actor, source="bulk", batch=batch)
        if res.get("command"):
            out.append(res["command"])
    db.commit()
    return {"ok": True, "batch": batch, "commands": out}
