"""TRADING TERMINAL — the shared reads (v5.306): the two switches of the module, what an account looks like to a
browser, how fresh its picture is, the journal writer and the picture the risk engine judges against.

THE MODULE HAS TWO SWITCHES, both rows of the existing `feature_flags` table, both OFF until an admin turns them on
(each turn is written to the audit log with his name):
  trading_terminal            the pages and the bridge's doors answer at all
  trading_terminal_execution  an order intent may be queued for the bridge
With the second one off the terminal is a monitor: prices, positions, history, and a preview of every risk number.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.platform import FeatureFlag
from app.models.tt import TTAccount, TTBridge, TTCommand, TTDeal, TTEvent, TTState
from app.services.tt import risk as risk_mod

FLAG_MODULE = "trading_terminal"
FLAG_EXECUTION = "trading_terminal_execution"
FLAG_WORDS = {
    FLAG_MODULE: "Trading Terminal: the pages and the execution service's doors",
    FLAG_EXECUTION: "Trading Terminal: order sending (DEMO accounts only)",
}
PREFIX = "/trading-terminal"

LINK_LIVE_S = risk_mod.LINK_LIVE_S
LINK_OFFLINE_S = 60.0
BRIDGE_ONLINE_S = 30.0
VIEW_FAST_S = 20.0             # a browser asked this long ago or less: the bridge reports every second
COMMAND_TTL_S = 10             # a command nobody took within this is EXPIRED and never sent
DEFAULT_WATCH = ["XAUUSD", "XAGUSD", "EURUSD", "GBPUSD", "USDJPY", "US100", "US500", "US30", "ETHUSD"]
TIMEFRAMES = ("M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1")
MODE_WORD = {0: "DEMO", 1: "CONTEST", 2: "REAL"}
FINAL = ("CONFIRMED", "PARTIAL", "REJECTED", "REFUSED", "EXPIRED", "NOT_EXECUTED")
MAGIC_BASE = 5306000


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def aware(ts: datetime | None) -> datetime | None:
    """SQLite gives naive datetimes back; Postgres gives aware ones. Both mean UTC here."""
    if ts is None:
        return None
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def age_s(ts: datetime | None, now: datetime) -> float | None:
    ts = aware(ts)
    return None if ts is None else max(0.0, round((now - ts).total_seconds(), 1))


def iso(ts: datetime | None) -> str | None:
    ts = aware(ts)
    return ts.isoformat(timespec="seconds") if ts else None


def flags(db: Session) -> dict:
    rows = {f.key: bool(f.enabled) for f in db.query(FeatureFlag).filter(FeatureFlag.key.in_((FLAG_MODULE, FLAG_EXECUTION)))}
    module = rows.get(FLAG_MODULE, False)
    return {"module": module, "execution": module and rows.get(FLAG_EXECUTION, False)}


def set_flag(db: Session, key: str, on: bool) -> None:
    row = db.query(FeatureFlag).filter_by(key=key).first()
    if row is None:
        row = FeatureFlag(key=key, description=FLAG_WORDS[key])
        db.add(row)
    row.enabled = bool(on)


def journal(db: Session, kind: str, detail: str = "", *, account_id: int | None = None, user_id: int | None = None,
            actor: str = "system", command_id: int | None = None, data: dict | None = None) -> None:
    """One line of the terminal's journal. The caller commits."""
    db.add(TTEvent(kind=kind[:40], detail=(detail or "")[:600], account_id=account_id, user_id=user_id, actor=actor[:40],
                   command_id=command_id, data=data or {}))


def mode_of(acc: TTAccount) -> str:
    return MODE_WORD.get(acc.broker_trade_mode, "NOT KNOWN") if acc.broker_trade_mode is not None else "NOT KNOWN"


def link_of(acc: TTAccount, now: datetime) -> tuple[str, float | None]:
    """How alive the picture of this account is, from when its state last ARRIVED (never from a status word)."""
    a = age_s(acc.last_sync_at, now)
    if acc.desired != "connected":
        return "DISCONNECTED", a
    if a is None:
        return "NEVER", None
    if acc.conn_status != "connected":
        return ("OFFLINE" if a > LINK_OFFLINE_S else "STALE"), a
    if a <= LINK_LIVE_S:
        return "LIVE", a
    return ("OFFLINE" if a > LINK_OFFLINE_S else "STALE"), a


def bridge_online(b: TTBridge | None, now: datetime) -> bool:
    a = age_s(b.last_seen_at, now) if b else None
    return bool(b and not b.revoked and a is not None and a <= BRIDGE_ONLINE_S)


def why_not_trade(acc: TTAccount, fl: dict, link: str) -> str:
    if not fl["execution"]:
        return "Order sending is switched off on this server."
    m = mode_of(acc)
    if m == "NOT KNOWN":
        return "The broker has not said whether this account is demo or real."
    if m != "DEMO":
        return f"The broker says this account is {m}. Orders on a real account are not built in this version."
    if link != "LIVE":
        return {"DISCONNECTED": "The account is disconnected.", "NEVER": "The account has never connected.",
                "OFFLINE": "No word from the execution service for over a minute.", "STALE": "The link to the broker is not live."}.get(link, "The link is not live.")
    return ""


def account_dict(acc: TTAccount, fl: dict, now: datetime, bridge: TTBridge | None = None) -> dict:
    link, a = link_of(acc, now)
    why = why_not_trade(acc, fl, link)
    return {
        "id": acc.id, "label": acc.label or f"{acc.broker} {acc.login}", "broker": acc.broker, "server": acc.server, "login": acc.login,
        "claimed_type": acc.claimed_type, "desired": acc.desired, "conn_status": acc.conn_status, "conn_detail": acc.conn_detail,
        "link": link, "link_age_s": a, "mode": mode_of(acc), "can_trade": why == "", "cannot_trade_reason": why,
        "algo_on": bool(acc.algo_on), "emergency_stop": bool(acc.emergency_stop), "emergency_reason": acc.emergency_reason or "",
        "needs_reconcile": bool(acc.needs_reconcile), "has_secret": bool(acc.secret_sealed),
        "bridge_id": acc.bridge_id, "bridge_name": bridge.name if bridge else None, "bridge_online": bridge_online(bridge, now),
        "simulated": bool(acc.simulated), "currency": acc.currency or None, "last_sync_at": iso(acc.last_sync_at),
    }


def bridge_dict(b: TTBridge, now: datetime, n_accounts: int = 0) -> dict:
    # The key is given to a browser ONLY while a password may be sealed to it: confirmed, not revoked, and no other
    # key waiting to be confirmed in its place.
    usable = bool(b.public_key and b.key_confirmed and not b.pending_public_key and not b.revoked)
    return {"id": b.id, "name": b.name, "public_key": b.public_key if usable else "", "fingerprint": b.key_fingerprint,
            "key_confirmed": bool(b.key_confirmed), "pending_fingerprint": b.pending_fingerprint or "", "online": bridge_online(b, now),
            "last_seen_at": iso(b.last_seen_at), "version": b.version, "host": b.host, "simulated": bool(b.simulated), "revoked": bool(b.revoked),
            "accounts": n_accounts}


def command_dict(c: TTCommand, strategy_names: dict | None = None) -> dict:
    return {"id": c.id, "client_id": c.client_id, "kind": c.kind, "symbol": c.symbol, "side": c.side, "order_type": c.order_type, "volume": c.volume,
            "price": c.price, "stoplimit": c.stoplimit, "sl": c.sl, "tp": c.tp, "expire_minutes": c.expire_minutes, "ticket": c.ticket,
            "source": c.source, "strategy": (strategy_names or {}).get(c.strategy_id) if c.strategy_id else None, "status": c.status,
            "status_detail": c.status_detail, "broker_retcode": c.broker_retcode, "broker_order": c.broker_order, "broker_deal": c.broker_deal,
            "fill_price": c.fill_price, "fill_volume": c.fill_volume, "created_at": iso(c.created_at), "sent_at": iso(c.sent_at),
            "done_at": iso(c.done_at), "risk": c.risk or {}}


def user_account(db: Session, user, account_id) -> TTAccount | None:
    """The account, only when it is this user's own. An admin gets no pass: a broker account is its owner's."""
    try:
        aid = int(account_id)
    except (TypeError, ValueError):
        return None
    acc = db.get(TTAccount, aid)
    if acc is None or acc.archived or acc.user_id != user.id:
        return None
    return acc


def server_day(server_now: int | None) -> int | None:
    """The broker's day as a number (server seconds // 86400). No timezone is applied: the day is the broker's own."""
    return None if server_now is None else int(server_now) // 86400


def day_numbers(db: Session, acc: TTAccount, st: TTState | None) -> dict:
    """Today's closed result and trade count from the BROKER'S deals. `None` when the history has not arrived or the
    broker's clock is not known — the risk engine refuses on None."""
    out = {"server_day": None, "closed_pnl": None, "floating_pnl": None, "total_pnl": None, "trades": None}
    if st is None:
        return out
    if st.account:
        out["floating_pnl"] = st.account.get("profit")
    day = server_day(st.server_now)
    if day is None or st.history_at is None:
        return out
    out["server_day"] = datetime.fromtimestamp(day * 86400, tz=timezone.utc).strftime("%Y-%m-%d")
    lo, hi = day * 86400, (day + 1) * 86400
    closed, trades = 0.0, 0
    for d in db.query(TTDeal).filter(TTDeal.account_id == acc.id, TTDeal.time >= lo, TTDeal.time < hi, TTDeal.type.in_(("BUY", "SELL"))):
        closed += (d.profit or 0.0) + (d.commission or 0.0) + (d.swap or 0.0) + (d.fee or 0.0)
        if d.entry in ("IN", "INOUT"):
            trades += 1
    out["closed_pnl"] = round(closed, 2)
    out["trades"] = trades
    if out["floating_pnl"] is not None:
        out["total_pnl"] = round(closed + float(out["floating_pnl"]), 2)
    return out


def build_ctx(db: Session, acc: TTAccount, st: TTState | None, fl: dict, now: datetime, source: str = "manual", strategy: dict | None = None) -> risk_mod.Ctx:
    """The picture of `acc` at `now` for the risk engine."""
    link, _ = link_of(acc, now)
    day = day_numbers(db, acc, st)
    recent, pending_opens, busy = [], 0, {}
    q = (db.query(TTCommand).filter(TTCommand.account_id == acc.id, TTCommand.status.in_(("QUEUED", "SENT", "UNKNOWN", "CONFIRMED", "PARTIAL")))
         .order_by(TTCommand.id.desc()).limit(40))
    for c in q:
        a = age_s(c.created_at, now)
        if a is not None and a <= 60:
            recent.append({"kind": c.kind, "symbol": c.symbol, "side": c.side, "order_type": c.order_type, "volume": c.volume, "price": c.price, "age_s": a})
        # An order on its way is not in the broker's positions yet: count it, so two quick clicks cannot both pass a limit.
        if c.kind in risk_mod.NEW_EXPOSURE and c.status in ("QUEUED", "SENT", "UNKNOWN"):
            pending_opens += 1
        elif c.ticket is not None and c.status in ("QUEUED", "SENT", "UNKNOWN"):
            busy[int(c.ticket)] = c.kind
    return risk_mod.Ctx(
        execution=fl["execution"], link=link, mode=mode_of(acc), emergency_stop=bool(acc.emergency_stop), algo_on=bool(acc.algo_on),
        needs_reconcile=bool(acc.needs_reconcile),
        info=(st.account if st else None), info_age_s=age_s(st.account_at, now) if st else None,
        positions=(st.positions if st else None), positions_age_s=age_s(st.positions_at, now) if st else None,
        orders=(st.orders if st else None), quotes=(st.quotes or {}) if st else {}, quotes_age_s=age_s(st.quotes_at, now) if st else None,
        symbols=(st.symbols or {}) if st else {}, day_closed_pnl=day["closed_pnl"], day_trades=day["trades"], pending_opens=pending_opens,
        recent=recent, busy_tickets=busy, settings=acc.risk or {}, source=source, strategy=strategy)
