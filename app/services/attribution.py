"""🔗 ATTRIBUTION — joining a broker row to the decision that caused it
(v5.34, attribution-v1, closes BOT-ATTRIB-1's platform half).

WHY THIS EXISTS. The first soak record (2026-09-05) showed 12 approved
decisions with 0 broker rows and 7 broker rows with no decision. Every
`trades` row came from the MT5 reporter, which posts what the terminal
shows and does not know the signal. The platform refused to attribute
by symbol and direction (the v5.19 forbidden list) and said NOT
MEASURED. The bot side then shipped the MAPPING, append-only, on both
arms:

  v7  — `v7_heartbeat.open_slots.<slot>` carries `signal_id` and
        `comment`; the comment is the `BS_<md5-8>` string the reporter
        already sees on the MT5 position.
  v18 — the decision mirror carries `ticket` and `executor_account`
        from the executor's reply (None until dispatched, never
        invented).

WHAT THIS DOES. `record` stores each mapping once (UNIQUE on source +
key; a different signal_id for a known key is a CONFLICT event, never
an overwrite). `resolve_trade` runs at every trade heartbeat and
`resolve_pending` at every mapping arrival, so the join closes whichever
side arrives first. `trade.signal_id` is SET, never cleared (v4.99), and
every attribution made here writes a SignalEvent naming its source.

NEVER GUESSES. No symbol, no direction, no time window. A row whose key
matches nothing stays unattributed and the soak says so.
"""
from __future__ import annotations

import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.trading import MT5Account, Signal, SignalAttribution, SignalEvent, Trade
from app.models.user import utcnow

RULE = "attribution-v1"
V7_COMMENT, V18_TICKET = "v7_comment", "v18_ticket"

log = logging.getLogger("brotherbot.attribution")


def _find_signal(db: Session, signal_id: str) -> Signal | None:
    """The platform stores v7 backfills as `v7-<id>` and live v7/v18 rows
    verbatim; try the id as sent, then the v7 spelling."""
    sid = (signal_id or "").strip()
    if not sid:
        return None
    return (db.query(Signal).filter(Signal.signal_id == sid).first()
            or db.query(Signal).filter(Signal.signal_id == f"v7-{sid}").first())


def record(db: Session, source: str, key: str, signal_id: str,
           account_login: str = "") -> dict:
    """Store one mapping. Idempotent on (source, key) with the same id;
    a different id is a conflict, recorded and refused."""
    key = (key or "").strip()[:96]
    sid = (signal_id or "").strip()[:64]
    if not key or not sid:
        return {"stored": False, "why": "empty key or signal_id"}
    existing = db.query(SignalAttribution).filter_by(source=source, key=key).first()
    if existing is not None:
        if existing.signal_id == sid:
            return {"stored": False, "why": "already recorded", "id": existing.id}
        # v5.257 — one sender's id can hold several rows (arm + id + symbol). The signal door records a mapping
        # under the ROW it stored, the decision door under the id as sent: the same id said two ways is the same
        # mapping, never a conflict. The first is kept; the row is chosen again at join time.
        if same_sent_id(existing.signal_id, sid):
            return {"stored": False, "why": "already recorded (same sender id)", "id": existing.id}
        sig = _find_signal(db, existing.signal_id)
        if sig is not None:
            db.add(SignalEvent(signal_id=sig.id, stage="attribution_conflict",
                               detail=f"{source} key {key!r} arrived with signal_id {sid!r} "
                                      f"but is recorded as {existing.signal_id!r} — kept the "
                                      f"first, refused the second (append-only)",
                               payload={"source": source, "key": key, "new": sid}))
        return {"stored": False, "why": "conflict", "recorded": existing.signal_id}
    # Audit DB-02 — a SAVEPOINT, never `db.rollback()`. This runs INSIDE the
    # caller's transaction (the signal row, its webhook log and the earlier
    # items of a decision batch are all pending in it). Losing the insert
    # race used to roll the WHOLE session back, and the route then answered
    # "stored: true" for rows it had just discarded. Only this mapping is
    # undone now; the caller's work is untouched.
    try:
        with db.begin_nested():
            db.add(SignalAttribution(source=source, key=key, signal_id=sid,
                                     account_login=(account_login or "")[:32], seen_at=utcnow()))
            db.flush()
    except IntegrityError:
        return {"stored": False, "why": "race — already recorded"}
    return {"stored": True}


# The symbol guard lives in services/link_guard.py, NOT here: this module never reads a symbol or a direction
# (tests/test_attribution_534 holds that structurally). The guard can only REFUSE a link a key would make; it
# never makes one.
from app.services.link_guard import choose_row, link_allowed, same_instrument  # noqa: E402,F401
from app.services.signal_identity import same_sent_id  # noqa: E402


def _attribute(db: Session, trade: Trade, sig: Signal, source: str, key: str) -> bool:
    if trade.signal_id == sig.id:
        return False
    if not link_allowed(db, trade, sig, source, key):
        return False
    if trade.signal_id and trade.signal_id != sig.id:
        db.add(SignalEvent(signal_id=sig.id, stage="attribution_conflict",
                           detail=f"ticket {trade.ticket} already attributed to signal row "
                                  f"{trade.signal_id}; {source} key {key!r} says {sig.signal_id!r} "
                                  f"— kept the first (SET, never cleared)",
                           payload={"source": source, "key": key}))
        return False
    trade.signal_id = sig.id
    db.add(SignalEvent(signal_id=sig.id, stage="attributed",
                       detail=f"ticket {trade.ticket} on {trade.account.login if trade.account else '?'} "
                              f"joined by {source} ({RULE}) — never by symbol or direction",
                       payload={"source": source, "key": key, "ticket": trade.ticket}))
    return True


def resolve_trade(db: Session, trade: Trade, login: str) -> str:
    """At a trade heartbeat: v18 by (account, ticket), then v7 by comment.
    Returns the source used, or ""."""
    if trade.signal_id:
        return ""
    for source, key in ((V18_TICKET, f"{login}:{trade.ticket}" if trade.ticket else ""),
                        (V7_COMMENT, trade.comment or "")):
        if not key:
            continue
        m = db.query(SignalAttribution).filter_by(source=source, key=key).first()
        if m is None:
            continue
        sig = _find_signal(db, m.signal_id)
        if sig is None:
            continue
        if _attribute(db, trade, choose_row(db, trade, sig, source), source, key):
            return source
    return ""


def resolve_pending(db: Session, source: str, key: str, account_login: str = "") -> int:
    """At a mapping arrival: every unattributed broker row this key names."""
    m = db.query(SignalAttribution).filter_by(source=source, key=key).first()
    if m is None:
        return 0
    sig = _find_signal(db, m.signal_id)
    if sig is None:
        return 0
    q = db.query(Trade).filter(Trade.signal_id.is_(None))
    if source == V7_COMMENT:
        q = q.filter(Trade.comment == key)
    else:
        login, _, ticket = key.partition(":")
        accs = [a.id for a in db.query(MT5Account).filter(MT5Account.login == login).all()]
        if not accs or not ticket:
            return 0
        q = q.filter(Trade.ticket == ticket, Trade.account_id.in_(accs))
    n = 0
    for t in q.all():
        if _attribute(db, t, choose_row(db, t, sig, source), source, key):
            n += 1
    return n


def ingest_v7_heartbeat(db: Session, payload: dict) -> int:
    """From one v7 heartbeat: every open slot that names both a signal_id
    and a comment becomes a mapping; pending rows resolve. Returns the
    number of rows attributed."""
    slots = payload.get("open_slots")
    if not isinstance(slots, dict):
        return 0
    login = str(payload.get("account_login") or payload.get("account") or "")
    n = 0
    for slot in slots.values():
        if not isinstance(slot, dict):
            continue
        comment, sid = slot.get("comment"), slot.get("signal_id")
        if not comment or not sid:
            continue
        record(db, V7_COMMENT, str(comment), str(sid), login)
        n += resolve_pending(db, V7_COMMENT, str(comment)[:96], login)
    return n


def ingest_decision(db: Session, item: dict) -> int:
    """From one mirrored decision: ticket + executor_account → mapping;
    pending rows resolve. None until dispatched means nothing recorded."""
    ticket, acct, sid = item.get("ticket"), item.get("executor_account"), item.get("signal_id")
    n = 0
    # v5.74 (V7ATTR01, the platform's half) — since v7 e349749 every v7
    # decision row carries `broker_comment` (BS_<md5-8>) at PLACEMENT. A
    # position that closes before the next heartbeat was never mapped by
    # the slot list; the decision row maps it the moment it is decided.
    comment = item.get("broker_comment")
    if comment and sid:
        login = str(item.get("account_login") or item.get("account") or acct or "")
        record(db, V7_COMMENT, str(comment), str(sid), login)
        n += resolve_pending(db, V7_COMMENT, str(comment)[:96], login)
    if not ticket or not acct or not sid:
        return n
    key = f"{acct}:{ticket}"
    record(db, V18_TICKET, key, str(sid), str(acct))
    return n + resolve_pending(db, V18_TICKET, key, str(acct))


def coverage(db: Session, since=None, until=None) -> dict:
    """For the soak: how many broker rows in the window are attributed,
    and by which source (from the events, never from a guess)."""
    q = db.query(Trade)
    if since is not None:
        q = q.filter(Trade.open_time >= since)
    if until is not None:
        q = q.filter(Trade.open_time <= until)
    rows = q.all()
    attributed = [t for t in rows if t.signal_id]
    by_source = {"v7_comment": 0, "v18_ticket": 0, "reported": 0}
    if attributed:
        ev = (db.query(SignalEvent)
              .filter(SignalEvent.stage == "attributed",
                      SignalEvent.signal_id.in_([t.signal_id for t in attributed])).all())
        seen = {}
        for e in ev:
            seen[(e.payload or {}).get("ticket")] = (e.payload or {}).get("source")
        for t in attributed:
            by_source[seen.get(t.ticket) or "reported"] = by_source.get(seen.get(t.ticket) or "reported", 0) + 1
    return {"rule": RULE, "trades": len(rows), "attributed": len(attributed),
            "with_comment": sum(1 for t in rows if t.comment),
            "mappings": db.query(SignalAttribution).count(), "by_source": by_source}
