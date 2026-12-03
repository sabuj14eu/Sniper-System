"""🚧 THE SYMBOL GUARD on the trade → signal link (3 Dec 2026: 14 trades on the box are linked to a signal of
another symbol).

attribution-v1 joins a broker row to a decision by the KEY the bot side ships (account:ticket, or the position
comment) and never BY symbol or direction; that law is unchanged and `services/attribution.py` still reads
neither. This module is the other direction: a VETO. A key that names a signal for a different instrument is a
wrong key (a reused comment, a ticket number seen on another account); the link is refused and written once on
that signal's timeline (`attribution_refused`). It can only make fewer links, never more.

Existing links are not touched; `scripts/integrity_report.py` lists them (read-only).
"""
from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from app.models.trading import Signal, SignalEvent, Trade

log = logging.getLogger("brotherbot.link_guard")


def same_instrument(trade_symbol: str | None, signal_symbol: str | None) -> bool:
    """Do the two names mean one instrument, on CANONICAL names (XAUUSD is GOLD)? A blank side cannot be compared
    (an orphan close is stored with an empty symbol) and is NOT a difference: the guard refuses a contradiction,
    never an unknown."""
    from app.routers.webhooks import canonical_symbol

    a, b = (trade_symbol or "").strip(), (signal_symbol or "").strip()
    if not a or not b:
        return True
    return canonical_symbol(a) == canonical_symbol(b)


def link_allowed(db: Session, trade: Trade, sig: Signal, source: str, key: str = "") -> bool:
    """THE SYMBOL GUARD (3 Dec 2026: 14 trades on the box are linked to a signal of another symbol). The join is
    still made by the shipped key and never BY symbol or direction — but a key that names a signal for a different
    instrument is a wrong key, and the link is refused and written once on that signal's timeline. Existing links
    are not touched by this; `scripts/integrity_report.py` lists them."""
    if same_instrument(trade.symbol, sig.symbol):
        return True
    detail = (f"ticket {trade.ticket or '(blank)'} is a {trade.symbol} position; {source}"
              + (f" key {key!r}" if key else "") + f" names signal {sig.signal_id!r}, which is for {sig.symbol} — "
              "NOT linked (a trade is never linked to a signal of another symbol)")
    seen = (db.query(SignalEvent.id)
            .filter(SignalEvent.signal_id == sig.id, SignalEvent.stage == "attribution_refused",
                    SignalEvent.detail == detail).first())
    if seen is None:
        db.add(SignalEvent(signal_id=sig.id, stage="attribution_refused", detail=detail,
                           payload={"source": source, "key": key, "ticket": trade.ticket,
                                    "trade_symbol": trade.symbol, "signal_symbol": sig.symbol}))
        db.flush()
    log.warning("attribution refused: %s", detail)
    return False
