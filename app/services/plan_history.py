"""📜 PLAN → POSITION → JOURNAL → OUTCOME (v5.25, item 10)

WHY THIS EXISTS. The GOLD chart said the 53h-old v18 plan was EXPIRED,
historical only — correct. The management journal on the same page had
already recorded STOP_THROUGH and EXIT for the position that plan
produced — also correct. Nothing connected the two: a reader had to
know that the ticket in the journal came from that plan, and had to
look elsewhere to learn the position eventually closed.

This read model walks the chain the platform already stores:

    expired brain plan (Signal)
        ↓ Trade.signal_id
    historical broker position(s) (Trade)
        ↓ DeskMessage.ticket
    management journal (desk_messages)
        ↓ last state / action
    final outcome, with timestamps

READ-ONLY. It rewrites nothing: the old plan stays historical, the
position stays what the broker reported, the journal stays append-only.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.trading import DeskMessage, Signal, Trade
from app.models.user import utcnow
from app.services.market_time import aware

RULE = "plan-history-v1"
SIGNAL_TTL_H = 12


def plan_outcome(db: Session, symbol: str, sig: Signal | None = None) -> dict:
    """The chain for the latest mirrored plan on `symbol` (or the one
    given). Every branch returns the same keys; never raises."""
    base = {"rule": RULE, "symbol": symbol, "plan": None, "positions": [],
            "chain": "", "note": ""}
    try:
        if sig is None:
            sig = (db.query(Signal)
                   .filter(Signal.symbol == symbol,
                           Signal.status.in_(("pending", "approved", "executed")))
                   .order_by(Signal.created_at.desc()).first())
        if sig is None:
            return {**base, "note": "no mirrored plan for this symbol"}
        born = aware(sig.fired_at or sig.created_at)
        age_h = (utcnow() - born).total_seconds() / 3600
        plan = {"signal_id": sig.signal_id, "system": sig.system,
                "direction": sig.direction, "born": born,
                "age_h": round(age_h, 1),
                "state": "EXPIRED" if age_h > SIGNAL_TTL_H else "ACTIVE"}
        rows = (db.query(Trade).filter(Trade.signal_id == sig.id)
                .order_by(Trade.open_time.asc()).all())
        positions = []
        for t in rows:
            tk = t.ticket or str(t.id)
            msgs = (db.query(DeskMessage).filter(DeskMessage.ticket == tk)
                    .order_by(DeskMessage.created_at.asc()).all())
            last = msgs[-1] if msgs else None
            terminal = next((m for m in msgs
                             if m.state in ("STOP_THROUGH", "EXIT", "CLOSED")
                             or m.action in ("EXIT", "EXIT_RUNNER")), None)
            positions.append({
                "ticket": tk, "side": t.direction, "status": t.status.upper(),
                "opened": aware(t.open_time) if t.open_time else None,
                "closed": aware(t.close_time) if t.close_time else None,
                "entry": t.entry_price, "exit": t.exit_price,
                "profit": t.net_profit if t.status == "closed" else None,
                "journal_n": len(msgs),
                "outcome": (terminal.state if terminal else
                            (last.state if last else "NO JOURNAL")),
                "outcome_action": (terminal.action if terminal else
                                   (last.action if last else "")),
                "outcome_at": (aware(terminal.created_at) if terminal else
                               (aware(last.created_at) if last else None)),
                "position_state": ("CLOSED" if t.status == "closed" else
                                   "OPEN" if t.status == "open" else t.status.upper()),
            })
        chain = f"PLAN: {plan['state']}"
        if positions:
            p = positions[-1]
            chain += (f" → POSITION: {p['position_state']}"
                      + (f" ({p['closed']:%d %b %H:%M} UTC)" if p.get("closed") else "")
                      + f" → OUTCOME: {p['outcome']}"
                      + (f" / {p['outcome_action']}" if p.get("outcome_action") else "")
                      + (f" ({p['outcome_at']:%d %b %H:%M} UTC)" if p.get("outcome_at") else ""))
        else:
            chain += " → POSITION: NONE recorded from this plan"
        return {**base, "plan": plan, "positions": positions, "chain": chain,
                "note": ("the plan stays historical; the position and journal "
                         "rows are the broker's and the desk's records, joined "
                         "by signal_id and ticket, never rewritten")}
    except Exception as exc:                     # noqa: BLE001 — a fact, not a crash
        return {**base, "note": f"FAULT {type(exc).__name__}: {str(exc)[:120]}"}
