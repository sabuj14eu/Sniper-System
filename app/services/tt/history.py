"""TRADING TERMINAL — the bottom tabs and the performance row (v5.306). Read-only: every number here is built from
the BROKER'S own deals as the bridge delivered them (`tt_deals`), the newest positions picture, and the journal.

A ratio that cannot be computed is None, never 0: a profit factor with no losing trade is not "infinite" and not 0.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta

from sqlalchemy.orm import Session

from app.models.tt import TTAccount, TTCommand, TTDeal, TTEvent, TTHistOrder, TTState, TTStrategy
from app.services.tt import core

TABS = ("deals", "orders", "account", "journal", "exposure")
MAX_ROWS = 1000


def evidence_label(n: int) -> str:
    """CLAUDE.md, Evidence Law: n<20 is luck, about 100 to judge."""
    if n == 0:
        return "no closed trade yet"
    if n < 20:
        return f"n = {n}: under 20 closed trades is luck, not a result"
    if n < 100:
        return f"n = {n}: enough to look at, not to judge (about 100 to judge)"
    return f"n = {n}"


def _from_time(st: TTState | None, days: int) -> int:
    """The window's start in BROKER SERVER seconds. Without the broker's clock there is no window: everything."""
    if st is None or st.server_now is None:
        return 0
    return int(st.server_now) - max(1, days) * 86400


def _strategy_names(db: Session, user_id: int) -> dict:
    return {s.id: (s.name or s.key) for s in db.query(TTStrategy).filter_by(user_id=user_id)}


def closed_positions(db: Session, acc: TTAccount, since: int) -> tuple[list, list]:
    """(closed positions, balance operations) from the deals at or after `since`, oldest first.

    A position is the deals that share a position_id. It is CLOSED here when it has an OUT deal in the window; its
    IN deals are read whenever they happened, so a trade opened last month and closed today has its entry price."""
    outs = db.query(TTDeal).filter(TTDeal.account_id == acc.id, TTDeal.time >= since, TTDeal.type.in_(("BUY", "SELL")),
                                   TTDeal.entry.in_(("OUT", "INOUT", "OUT_BY"))).all()
    pids = sorted({d.position_id for d in outs if d.position_id is not None})
    by_pos: dict = defaultdict(list)
    for i in range(0, len(pids), 500):
        for d in db.query(TTDeal).filter(TTDeal.account_id == acc.id, TTDeal.position_id.in_(pids[i:i + 500])):
            by_pos[d.position_id].append(d)
    cmd_ids = {d.command_id for ds in by_pos.values() for d in ds if d.command_id}
    cmds = {c.id: c for c in db.query(TTCommand).filter(TTCommand.id.in_(cmd_ids))} if cmd_ids else {}
    names = _strategy_names(db, acc.user_id)
    rows = []
    for pid, ds in by_pos.items():
        ds.sort(key=lambda d: (d.time, d.ticket))
        ins = [d for d in ds if d.entry in ("IN", "INOUT")]
        out = [d for d in ds if d.entry in ("OUT", "INOUT", "OUT_BY") and d.time >= since]
        if not out:
            continue
        vin, vout = sum(d.volume for d in ins), sum(d.volume for d in out)
        opener = next((cmds[d.command_id] for d in ins if d.command_id in cmds), None)
        net = sum((d.profit or 0) + (d.commission or 0) + (d.swap or 0) + (d.fee or 0) for d in ds if d.time >= since or d.entry == "IN")
        risk_money = ((opener.risk or {}).get("calc") or {}).get("risk_money") if opener else None
        rows.append({
            "time": out[-1].time, "kind": "position", "symbol": ds[0].symbol, "side": ins[0].type if ins else None, "volume": round(vout, 8),
            "price_in": round(sum(d.price * d.volume for d in ins) / vin, 8) if vin else None,
            "price_out": round(sum(d.price * d.volume for d in out) / vout, 8) if vout else None,
            "profit": round(sum(d.profit or 0 for d in out), 2), "commission": round(sum(d.commission or 0 for d in ds), 2),
            "swap": round(sum(d.swap or 0 for d in ds), 2), "net": round(net, 2), "balance_after": None, "position_id": pid,
            "strategy": (names.get(opener.strategy_id) if opener and opener.strategy_id else ("manual" if opener else "outside the terminal")),
            "r": round(net / risk_money, 2) if isinstance(risk_money, (int, float)) and risk_money > 0 else None,
        })
    ops = [{"time": d.time, "kind": d.type.lower(), "symbol": "", "side": None, "volume": None, "price_in": None, "price_out": None, "profit": round(d.profit or 0, 2),
            "commission": 0.0, "swap": 0.0, "net": round(d.profit or 0, 2), "balance_after": None, "position_id": None, "strategy": None, "r": None}
           for d in db.query(TTDeal).filter(TTDeal.account_id == acc.id, TTDeal.time >= since, TTDeal.type.in_(("BALANCE", "CREDIT")))]
    rows.sort(key=lambda r: r["time"])
    ops.sort(key=lambda r: r["time"])
    return rows, ops


def tab(db: Session, acc: TTAccount, name: str, days: int, now) -> dict:
    st = db.get(TTState, acc.id)
    since = _from_time(st, days)
    if name == "deals":
        q = db.query(TTDeal).filter(TTDeal.account_id == acc.id, TTDeal.time >= since).order_by(TTDeal.time.desc(), TTDeal.ticket.desc()).limit(MAX_ROWS)
        rows = [{k: getattr(d, k) for k in ("ticket", "order", "position_id", "time", "type", "entry", "symbol", "volume", "price", "profit", "commission",
                                            "swap", "fee", "magic", "comment", "reason", "command_id")} for d in q]
        note = "The broker's own deals, in broker server time."
    elif name == "orders":
        q = db.query(TTHistOrder).filter(TTHistOrder.account_id == acc.id, TTHistOrder.time_done >= since).order_by(TTHistOrder.time_done.desc()).limit(MAX_ROWS)
        rows = [{k: getattr(o, k) for k in ("ticket", "position_id", "time_setup", "time_done", "type", "state", "symbol", "volume_initial", "volume_current",
                                            "price_open", "price_stoplimit", "sl", "tp", "magic", "comment", "command_id")} for o in q]
        note = "The broker's own order history (filled, cancelled, expired, rejected), in broker server time."
    elif name == "account":
        pos, ops = closed_positions(db, acc, since)
        rows = sorted(pos + ops, key=lambda r: r["time"])
        bal = (st.account or {}).get("balance") if st and st.account else None
        if isinstance(bal, (int, float)):
            running = float(bal)                       # backwards from the broker's balance now
            for r in reversed(rows):
                r["balance_after"] = round(running, 2)
                running -= r["net"]
        rows.reverse()
        note = "Closed positions and balance operations. 'Balance after' is counted back from the broker's balance now; it is exact only if no deal in between is missing here."
    elif name == "journal":
        cut = now - timedelta(days=max(1, days))
        q = db.query(TTEvent).filter(TTEvent.account_id == acc.id, TTEvent.at >= cut).order_by(TTEvent.id.desc()).limit(MAX_ROWS)
        rows = [{"id": e.id, "at": core.iso(e.at), "actor": e.actor, "kind": e.kind, "command_id": e.command_id, "detail": e.detail} for e in q]
        note = "Every decision and every execution event of this account on this terminal, newest first (platform clock, UTC)."
    elif name == "exposure":
        agg: dict = {}
        specs = (st.symbols or {}) if st else {}
        for p in (st.positions or []) if st else []:
            a = agg.setdefault(p.get("symbol"), {"symbol": p.get("symbol"), "buy_volume": 0.0, "sell_volume": 0.0, "net_volume": 0.0, "positions": 0, "floating": 0.0, "margin_est": None})
            v = float(p.get("volume") or 0)
            a["buy_volume" if p.get("type") == "BUY" else "sell_volume"] += v
            a["positions"] += 1
            a["floating"] += float(p.get("profit") or 0)
        for a in agg.values():
            a["net_volume"] = round(a["buy_volume"] - a["sell_volume"], 8)
            sp = specs.get(a["symbol"]) or {}
            m = sp.get("margin_1lot_buy" if a["net_volume"] >= 0 else "margin_1lot_sell")
            a["margin_est"] = round(abs(a["net_volume"]) * m, 2) if isinstance(m, (int, float)) else None
            a["floating"] = round(a["floating"], 2)
        rows = sorted(agg.values(), key=lambda a: a["symbol"] or "")
        note = ("Open positions by symbol, as the broker last reported them. 'Margin est.' is the broker's one-lot margin times the net volume: an estimate, "
                "the account bar shows the broker's own margin in use.") if st and st.positions is not None else "The open positions are not known."
    else:
        return {"tab": name, "rows": [], "note": "no such tab"}
    return {"tab": name, "rows": rows, "note": note}


def stats(db: Session, acc: TTAccount, days: int) -> dict:
    st = db.get(TTState, acc.id)
    pos, ops = closed_positions(db, acc, _from_time(st, days))
    n = len(pos)
    wins = [p for p in pos if p["net"] > 0]
    losses = [p for p in pos if p["net"] < 0]
    gp, gl = round(sum(p["net"] for p in wins), 2), round(sum(p["net"] for p in losses), 2)
    rs = [p["r"] for p in pos if p["r"] is not None]
    # drawdown of the closed-trade curve, largest peak-to-trough
    bal = (st.account or {}).get("balance") if st and st.account else None
    net_all = sum(p["net"] for p in pos) + sum(o["net"] for o in ops)
    start = float(bal) - net_all if isinstance(bal, (int, float)) else None
    curve, peak, dd, dd_pct = 0.0, 0.0, 0.0, None
    for p in pos:
        curve += p["net"]
        peak = max(peak, curve)
        if peak - curve > dd:
            dd = peak - curve
            dd_pct = round(dd / (start + peak) * 100, 2) if start is not None and start + peak > 0 else None
    by: dict = defaultdict(list)
    for p in pos:
        by[p["strategy"] or "manual"].append(p)
    by_strategy = []
    for name, ps in sorted(by.items()):
        w = sum(1 for p in ps if p["net"] > 0)
        g, l_ = sum(p["net"] for p in ps if p["net"] > 0), sum(p["net"] for p in ps if p["net"] < 0)
        by_strategy.append({"strategy": name, "closed": len(ps), "win_rate": round(w / len(ps) * 100, 1), "profit_factor": round(g / -l_, 2) if l_ < 0 else None,
                            "net": round(g + l_, 2)})
    return {"closed": n, "wins": len(wins), "losses": len(losses), "win_rate": round(len(wins) / n * 100, 1) if n else None,
            "profit_factor": round(gp / -gl, 2) if gl < 0 else None, "net": round(gp + gl, 2) if n else None, "gross_profit": gp if n else None,
            "gross_loss": gl if n else None, "avg_r": round(sum(rs) / len(rs), 2) if rs else None, "r_n": len(rs),
            "max_drawdown": round(dd, 2) if n else None, "max_drawdown_pct": dd_pct, "label": evidence_label(n), "by_strategy": by_strategy}
