"""🪪 ONE SIGNAL = ARM + SIGNAL ID + SYMBOL (v5.257, identity-v1).

WHY THIS EXISTS. A Pine id holds no symbol (audit PINE-01) and the MT5 EA's id holds none either: two symbols
firing on one bar both arrive as `PB-SELL-20260928163000`. The platform kept ONE row per `signal_id` and the later
post overwrote the earlier in place. Counted on the box, 6 Dec 2026 (read-only blocks SI1, SI2): 58 ids carried
more than one symbol, 19 ids were posted by two arms, 60 signals had no row of their own, 43 rows printed a
symbol they were not born with, and three trades were joined to another symbol's row. Since 18:46:44 UTC that day
a v7 trade and a v18 trade can also carry the same `PB-` id on the same symbol.

THE RULE. A post finds its row by the id it sent AND its arm AND its symbol:

  * the FIRST identity to arrive under an id keeps the id as its row key, exactly as before;
  * a post under a known id whose arm or symbol is ANOTHER one gets its OWN row, keyed
    `<sent id>~<arm>~<SYMBOL>`, and both rows say so on their timelines (`shared_id`);
  * a post that names no arm, or no symbol, cannot be told apart: it goes where it went before.

WHAT DOES NOT CHANGE. The sender's id is in `raw_payload["signal_id"]`, verbatim, on every row (append-only): the
row key is the platform's, the id is the sender's. Nothing a sender posts changes. No schema change: the key
column keeps its UNIQUE index, so a deploy needs no migration and cannot half-apply.

NOT IN THIS RELEASE. Rows overwritten before it are not repaired here (the door log holds every post since
31 Jul 2026; rebuilding them is a separate step with Shyam's word). Nothing is deleted or moved.

NOT A GATE. This decides where a mirrored row is STORED. It sends, approves and routes nothing (Iron Rule 1).
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.trading import Signal

RULE = "identity-v1"
SEP = "~"
KEY_MAX = 64                                     # signals.signal_id is String(64)
BLANK = ("", "NONE", "NULL", "UNKNOWN")


def _arm(system) -> str:
    from app.routers.webhooks import normalize_system

    return normalize_system(str(system or ""))


def _sym(symbol) -> str:
    """Canonical name, or "" when the sender named no instrument (an orphan close; `UNKNOWN`)."""
    from app.routers.webhooks import canonical_symbol

    s = str(symbol if symbol is not None else "").strip()
    return "" if s.upper() in BLANK else canonical_symbol(s)


def derived_key(sent_id: str, arm: str, symbol: str) -> str:
    """The row key of the SECOND identity under one id. Deterministic, so a re-post finds it. The sender's id is
    cut only when the whole would pass the column (never seen on the box: the longest id there is 38 characters)."""
    suffix = f"{SEP}{arm}{SEP}{symbol}"
    return f"{sent_id[:max(1, KEY_MAX - len(suffix))]}{suffix}"[:KEY_MAX]


def sent_id(sig: Signal) -> str:
    """The id the SENDER wrote for this row. Its payload says it verbatim; a row with no payload id (seed and
    hand-made rows) is its own key."""
    rp = sig.raw_payload if isinstance(sig.raw_payload, dict) else {}
    v = rp.get("signal_id")
    return str(v) if v not in (None, "") else sig.signal_id


def same_sent_id(a: str, b: str) -> bool:
    """Do two stored keys name ONE sender's id? (`X` and `X~v18~BTCUSD` do.) Used where a mapping may arrive under
    the row key from one door and under the id as sent from the other."""
    a, b = str(a or ""), str(b or "")
    return bool(a and b) and (a == b or a.startswith(b + SEP) or b.startswith(a + SEP))


def is_derived(sig: Signal) -> bool:
    return sig.signal_id != sent_id(sig) and SEP in sig.signal_id


def rows_of(db: Session, sent: str) -> list[Signal]:
    """Every row stored for one SENT id: the row keyed by the id itself, then the rows 5.257 made beside it.
    Exact: a candidate is kept only when its own payload carries this id."""
    sent = str(sent or "")
    if not sent:
        return []
    out = db.query(Signal).filter(Signal.signal_id == sent).all()
    stem = sent[:24].replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    for r in (db.query(Signal).filter(Signal.signal_id.like(f"{stem}%{SEP}%", escape="\\"),
                                      Signal.signal_id != sent).order_by(Signal.id).all()):
        if sent_id(r) == sent:
            out.append(r)
    return out


def _matches(row: Signal, arm: str | None, symbol: str) -> bool:
    """Is `row` the identity this post names? A side the post does not state is not a difference, and a row that
    holds no symbol yet (stored from an orphan close) is not a contradiction."""
    if arm is not None and _arm(row.system) != arm:
        return False
    return not symbol or not _sym(row.symbol) or _sym(row.symbol) == symbol


def locate(db: Session, sent: str, payload: dict) -> tuple[Signal | None, str, Signal | None]:
    """Where a post belongs: (row or None, the key a NEW row must take, the row that already holds the id for
    another identity or None).

    None + key == sent  → the id is new: create it as before.
    None + another key  → the id is known for ANOTHER arm or symbol: create this identity's own row.
    """
    plain = db.query(Signal).filter(Signal.signal_id == sent).first()
    if plain is None:
        return None, sent, None
    arm = _arm(payload.get("system")) if payload.get("system") not in (None, "") else None
    symbol = _sym(payload.get("symbol")) if "symbol" in payload else ""
    if _matches(plain, arm, symbol):
        return plain, sent, None
    if not symbol:
        # an arm that differs and no symbol to name the row by: it cannot be told apart from the row's own posts
        return plain, sent, None
    # a new row is labelled the way the door labels any new row: the post's arm, v18 when it names none
    key = derived_key(sent, arm or _arm("v18"), symbol)
    own = db.query(Signal).filter(Signal.signal_id == key).first()
    if own is not None:
        return own, key, plain
    if arm is None:
        # the post names a symbol and no arm: a row already made for that symbol under this id is its row
        for r in rows_of(db, sent):
            if r is not plain and _sym(r.symbol) == symbol:
                return r, r.signal_id, plain
    return None, key, plain
