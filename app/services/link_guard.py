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


# v5.257 (identity-v1) — which arms a mapping source can speak for. The v18 account executes what the brain
# decided, and the brain decides Pine alerts (arm v18) and EA18 alerts (arm mt5) alike; a v7 position comment is
# v7's. Used ONLY to pick between rows of ONE sender's id on ONE instrument, never to make a link by itself.
SOURCE_ARMS = {"v18_ticket": ("v18", "mt5"), "v7_comment": ("v7",)}


def choose_row(db: Session, trade: Trade, sig: Signal, source: str) -> Signal:
    """One sender's id can hold several rows since v5.257 (arm + id + symbol). The key still names the ID and
    nothing else; this picks, among the rows of THAT id only, the row the trade belongs to:

      1. the row of the trade's own instrument (canonical names) — the same test the veto below applies;
      2. if two arms hold that instrument: the row whose own post carried this ticket, then the mapping's arm.

    No row of the trade's instrument, or no single answer → the row the key named, exactly as before (the veto
    then refuses another instrument, visibly). It never looks outside the id, so it can never make a link the key
    did not name. Written once on the chosen row's timeline (`shared_id_join`)."""
    from app.services import signal_identity as si

    if not (trade.symbol or "").strip():
        return sig
    rows = si.rows_of(db, si.sent_id(sig))
    if len(rows) < 2:
        return sig
    same = [r for r in rows if (r.symbol or "").strip() and same_instrument(trade.symbol, r.symbol)]
    chosen, how = None, ""
    if len(same) == 1:
        chosen, how = same[0], "the only row of this id for the trade's instrument"
    elif len(same) > 1:
        tk = str(trade.ticket or "")
        named = [r for r in same if tk and isinstance(r.raw_payload, dict)
                 and str(r.raw_payload.get("ticket") or "") == tk]
        arms = SOURCE_ARMS.get(source, ())
        by_arm = [r for r in same if si._arm(r.system) in arms]
        if len(named) == 1:
            chosen, how = named[0], "the row whose own post carries this ticket"
        elif any(r.id == sig.id for r in same) and si.is_derived(sig):
            chosen, how = sig, "the row the mapping names"
        elif len(by_arm) == 1:
            chosen, how = by_arm[0], f"the only {'/'.join(arms)} row of this id for the instrument"
    if chosen is None or chosen.id == sig.id:
        return sig
    detail = (f"ticket {trade.ticket or '(blank)'} is a {trade.symbol} position; {source} names the id "
              f"{si.sent_id(sig)!r}, which holds {len(rows)} rows — joined to this one: {how} "
              f"({si.RULE}; the key names the id, the row is the trade's own instrument)")
    if (db.query(SignalEvent.id).filter(SignalEvent.signal_id == chosen.id, SignalEvent.stage == "shared_id_join",
                                        SignalEvent.detail == detail).first()) is None:
        db.add(SignalEvent(signal_id=chosen.id, stage="shared_id_join", detail=detail,
                           payload={"source": source, "ticket": trade.ticket, "rows": [r.signal_id for r in rows]}))
        db.flush()
    return chosen
