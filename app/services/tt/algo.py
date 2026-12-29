"""TRADING TERMINAL — strategy permissions and the gate an automated order must pass (v5.306).

WHAT IS BUILT. The Strategy Manager's rows (`tt_strategies`): for each strategy module, per user — which symbols,
which timeframes, which accounts, BUY and SELL apart, demo and live apart, its own risk caps, analysis-only or
may-trade. And `propose`: the ONE function by which a strategy's signal could become an order. It checks that the
proposal is complete and fresh, then sends it through `orders.place` with `source="strategy"`, where the risk engine
applies the account's Algo switch, the reconciliation flag, the strategy's permissions and caps, and then every
check a manual order gets.

WHAT IS NOT BUILT, AND IS NOT HIDDEN. Nothing in this repository CALLS `propose`: no signal, no indicator, no AI
answer and no existing engine is connected to it (`tests/test_tt_terminal_5306.py` holds that). So in this version an
automated order cannot exist, whatever the switches say. Connecting a module is its own release, after manual
execution has been seen working on a demo account — and each module then needs the evidence the Quant Lab Law asks
for before its row may leave "analysis". The seven rows offered to a new user are the examples of his brief; they
are permission rows with every permission off, not strategies that were tested.

An INDICATOR is never a row here. It draws; it cannot be given a permission to trade.
"""
from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.tt import TTAccount, TTDeal, TTState, TTStrategy
from app.services.tt import core, orders

NOTE = ("No strategy module is connected to order sending in this version. The rows below hold the permissions each one will need; "
        "until a module is connected in a later release, an automated order cannot exist, whatever is switched on here.")
KINDS = ("strategy", "rule", "ai")
SIGNAL_MAX_AGE_S = 60
DATA_MAX_AGE_S = 120
_KEY = re.compile(r"^[a-z0-9][a-z0-9-]{1,38}$")
EXAMPLES = (
    ("break-retest", "Break and Retest"), ("asia-sweep", "Asia Sweep"), ("liquidity-sweep", "Liquidity Sweep"), ("order-block", "Order Block"),
    ("fvg", "FVG"), ("us-index-open", "US Index Open"), ("sweep-ifvg", "Sweep + iFVG"),
)
_EDITABLE_BOOL = ("algo_on", "allow_buy", "allow_sell", "allow_demo", "allow_live")
_BOUNDS = {"max_risk_pct": (0.01, 5.0), "max_daily_trades": (0, 100), "max_open_positions": (0, 50), "max_daily_loss_pct": (0.1, 20.0)}


def ensure_examples(db: Session, user_id: int) -> None:
    """A user's first visit gets the seven example rows — analysis only, nothing permitted."""
    if db.query(TTStrategy.id).filter_by(user_id=user_id).first() is not None:
        return
    for key, name in EXAMPLES:
        db.add(TTStrategy(user_id=user_id, key=key, name=name, version="0", kind="strategy",
                          description="Example module from the brief. Not connected to order sending; not a tested strategy."))
    db.commit()


def _magic(s: TTStrategy) -> int:
    return core.MAGIC_BASE + s.id


def own_numbers(db: Session, s: TTStrategy, acc: TTAccount, st: TTState | None) -> dict:
    """What this strategy itself did today on this account, from the broker's deals and positions that carry its
    magic number. None = not known (the risk engine refuses on None)."""
    out = {"day_trades": None, "open_positions": None, "day_pnl_pct": None}
    if st is None or st.positions is None or st.history_at is None or st.server_now is None or not st.account:
        return out
    magic = _magic(s)
    mine = [p for p in st.positions if p.get("magic") == magic]
    out["open_positions"] = len(mine)
    day = core.server_day(st.server_now)
    closed, trades = 0.0, 0
    for d in db.query(TTDeal).filter(TTDeal.account_id == acc.id, TTDeal.magic == magic, TTDeal.time >= day * 86400, TTDeal.time < (day + 1) * 86400):
        closed += (d.profit or 0) + (d.commission or 0) + (d.swap or 0) + (d.fee or 0)
        trades += 1 if d.entry in ("IN", "INOUT") else 0
    out["day_trades"] = trades
    bal = st.account.get("balance")
    if isinstance(bal, (int, float)) and bal > 0:
        out["day_pnl_pct"] = round((closed + sum(float(p.get("profit") or 0) for p in mine)) / bal * 100, 3)
    return out


def strategy_dict(db: Session, s: TTStrategy, with_stats: bool = True) -> dict:
    d = {k: getattr(s, k) for k in ("id", "key", "name", "version", "description", "kind", "mode", "algo_on", "allow_buy", "allow_sell", "allow_demo",
                                    "allow_live", "max_risk_pct", "max_daily_trades", "max_open_positions", "max_daily_loss_pct")}
    d["symbols"], d["timeframes"], d["account_ids"] = list(s.symbols or []), list(s.timeframes or []), list(s.account_ids or [])
    if s.mode != "trade":
        d["status"] = "ANALYSIS ONLY — cannot trade"
    elif not s.algo_on:
        d["status"] = "MAY TRADE, switched OFF"
    else:
        d["status"] = "PERMITTED — and not connected to order sending in this version"
    d["stats"] = {"closed": None, "win_rate": None, "profit_factor": None, "net": None, "label": None}
    if with_stats:
        magic = _magic(s)
        by_pos: dict = {}
        for dl in db.query(TTDeal).filter(TTDeal.magic == magic, TTDeal.account_id.in_(d["account_ids"] or [-1]), TTDeal.entry.in_(("OUT", "INOUT", "OUT_BY"))):
            by_pos[dl.position_id] = by_pos.get(dl.position_id, 0.0) + (dl.profit or 0) + (dl.commission or 0) + (dl.swap or 0) + (dl.fee or 0)
        n = len(by_pos)
        if n:
            from app.services.tt.history import evidence_label

            g, l_ = sum(v for v in by_pos.values() if v > 0), sum(v for v in by_pos.values() if v < 0)
            d["stats"] = {"closed": n, "win_rate": round(sum(1 for v in by_pos.values() if v > 0) / n * 100, 1),
                          "profit_factor": round(g / -l_, 2) if l_ < 0 else None, "net": round(g + l_, 2), "label": evidence_label(n)}
        else:
            d["stats"]["closed"] = 0
            d["stats"]["label"] = "no closed trade yet"
    return d


def save(db: Session, user_id: int, body: dict) -> tuple[TTStrategy | None, str, list]:
    """Create or change one row. Returns (row, "", [changes as words]) or (None, why, [])."""
    sid = body.get("id")
    if sid:
        s = db.get(TTStrategy, int(sid))
        if s is None or s.user_id != user_id:
            return None, "no such strategy", []
    else:
        key = str(body.get("key") or "").strip().lower()
        if not _KEY.match(key):
            return None, "the key is 2 to 39 small letters, digits or dashes", []
        if db.query(TTStrategy.id).filter_by(user_id=user_id, key=key).first():
            return None, "a strategy with this key exists", []
        s = TTStrategy(user_id=user_id, key=key)
        db.add(s)
    changes: list = []

    def put(field: str, new):
        old = getattr(s, field)
        if old != new:
            changes.append(f"{field}: {old!r} -> {new!r}")
            setattr(s, field, new)

    for f, n in (("name", 80), ("version", 24), ("description", 300)):
        if f in body:
            put(f, str(body[f] or "")[:n])
    if "kind" in body:
        if body["kind"] not in KINDS:
            return None, "kind is strategy, rule or ai", []
        put("kind", body["kind"])
    if "mode" in body:
        if body["mode"] not in ("analysis", "trade"):
            return None, "mode is analysis or trade", []
        put("mode", body["mode"])
    for f in _EDITABLE_BOOL:
        if f in body:
            if not isinstance(body[f], bool):
                return None, f"{f} is yes or no", []
            put(f, body[f])
    for f, (lo, hi) in _BOUNDS.items():
        if f in body:
            try:
                v = float(body[f])
            except (TypeError, ValueError):
                return None, f"{f} is not a number", []
            if not (lo <= v <= hi):
                return None, f"{f} must be between {lo} and {hi}", []
            put(f, int(v) if f in ("max_daily_trades", "max_open_positions") else v)
    for f in ("symbols", "timeframes"):
        if f in body:
            if not isinstance(body[f], list):
                return None, f"{f} is a list", []
            vals = [str(x).strip()[:32] for x in body[f] if str(x).strip()][:60]
            if f == "timeframes" and any(v not in core.TIMEFRAMES for v in vals):
                return None, f"timeframes are among {' '.join(core.TIMEFRAMES)}", []
            put(f, vals)
    if "account_ids" in body:
        if not isinstance(body["account_ids"], list):
            return None, "account_ids is a list", []
        mine = {a.id for a in db.query(TTAccount).filter_by(user_id=user_id, archived=False)}
        try:
            ids = sorted({int(x) for x in body["account_ids"]})
        except (TypeError, ValueError):
            return None, "account_ids are numbers", []
        if any(i not in mine for i in ids):
            return None, "that is not one of your accounts", []
        put("account_ids", ids)
    s.updated_at = core.now_utc()
    return s, "", changes


def propose(db: Session, strategy_key: str, user_id: int, account_id: int, proposal: dict, now: datetime | None = None) -> dict:
    """An authorised strategy's signal -> an order intent. NOTHING CALLS THIS IN v5.306 (see the module's header).

    A proposal must carry everything a person would want to see before trusting it: direction, entry, SL, TP, the
    strategy, when the signal was made, how old its data was, and whether it is confirmed. Anything missing, old or
    unconfirmed is refused here, before the risk engine is asked."""
    now = now or core.now_utc()
    s = db.query(TTStrategy).filter_by(user_id=user_id, key=strategy_key).first()
    acc = core.user_account(db, type("U", (), {"id": user_id})(), account_id)
    if s is None or acc is None:
        return {"ok": False, "error": "no such strategy or account"}

    def refuse(code: str, text: str) -> dict:
        core.journal(db, "proposal.refused", f"{s.name or s.key}: {text}", account_id=acc.id, user_id=user_id, actor=f"strategy:{s.key}", data={"code": code, "proposal": proposal})
        db.commit()
        return {"ok": False, "verdict": "REFUSE", "reasons": [{"code": code, "text": text, "blocks": True}], "calc": {}, "command": None, "error": text}

    need = ("direction", "symbol", "entry", "sl", "tp", "rr", "signal_at", "data_age_s", "confirmed", "client_id")
    missing = [k for k in need if proposal.get(k) in (None, "")]
    if missing:
        return refuse("PROPOSAL_INCOMPLETE", "the proposal lacks: " + ", ".join(missing))
    if proposal["confirmed"] is not True:
        return refuse("PROPOSAL_UNCONFIRMED", "the proposal is not confirmed")
    try:
        sig_age = (now - core.aware(datetime.fromisoformat(str(proposal["signal_at"])))).total_seconds()
        data_age = float(proposal["data_age_s"])
    except (TypeError, ValueError):
        return refuse("PROPOSAL_BAD_TIME", "the proposal's times cannot be read")
    if sig_age < -5 or sig_age > SIGNAL_MAX_AGE_S:
        return refuse("STALE_SIGNAL", f"the signal is {sig_age:.0f} s old; an old signal is not a current opportunity (limit {SIGNAL_MAX_AGE_S} s)")
    if data_age > DATA_MAX_AGE_S:
        return refuse("STALE_DATA", f"the signal was made on data {data_age:.0f} s old (limit {DATA_MAX_AGE_S} s)")
    side = str(proposal["direction"]).upper()
    if side not in ("BUY", "SELL"):
        return refuse("NO_TRADE", "the proposal's direction is not BUY or SELL")
    st = db.get(TTState, acc.id)
    perms = {k: getattr(s, k) for k in ("key", "name", "mode", "algo_on", "allow_buy", "allow_sell", "allow_demo", "allow_live", "max_risk_pct",
                                        "max_daily_trades", "max_open_positions", "max_daily_loss_pct")}
    perms.update({"symbols": list(s.symbols or []), "account_ids": list(s.account_ids or []), "account_id": acc.id}, **own_numbers(db, s, acc, st))
    body = {"client_id": str(proposal["client_id"]), "kind": "open" if proposal.get("order_type") in (None, "", "MARKET") else "pending",
            "symbol": proposal["symbol"], "side": side, "order_type": proposal.get("order_type") or "MARKET", "price": proposal.get("price"),
            "sl": proposal["sl"], "tp": proposal["tp"], "volume": proposal.get("volume"),
            "risk_pct": None if proposal.get("volume") is not None else min(float(s.max_risk_pct), float(proposal.get("risk_pct") or s.max_risk_pct))}
    return orders.place(db, acc, body, user_id=user_id, actor=f"strategy:{s.key}", source="strategy", strategy=perms, strategy_id=s.id, now=now)
