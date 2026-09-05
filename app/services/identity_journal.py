"""🪪 IDENTITY JOURNAL — who is writing this VPS row, over time (v5.28, B9).

WHY THIS EXISTS. The bot side's UI work order (B9, 2026-09-02): "if a
VPS row's ea_version alternates between two values, name it as a fault
of its own — two writers, one row". The platform refused to build that
from `vps_status`, because that table holds ONE mutable row per user
and a single mutable row cannot show alternation: it shows the last
writer, full stop. An inferred fault is exactly what the week before
had been spent removing. This module is the measurement instead.

WHAT IT MEASURES. `record` appends a journal row whenever the identity
a heartbeat carries (service_version, ea_version, git_commit,
file_sha256, mt5_version) differs from the last journaled one — one row
per CHANGE, never per beat, so a year of steady beats is one row.
`flapping` then reads a window and names ONE of four facts:

  UNKNOWN   no journal rows for this user (the journal starts at the
            first heartbeat after v5.28; before that nothing is known)
  STABLE    one identity held the whole window
  CHANGED   the identity changed and did not come back — a deploy
  FLAPPING  an identity RETURNED after being replaced inside the
            window — two writers, one row; a fault of its own

NOT A GATE. Nothing here approves, rejects or colours a signal.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.models.trading import VPSIdentityJournal
from app.models.user import utcnow

RULE = "identity-journal-v1"
IDENTITY_FIELDS = ("service_version", "ea_version", "git_commit",
                   "file_sha256", "mt5_version")
WINDOW_H = 24
UNKNOWN, STABLE, CHANGED, FLAPPING = "UNKNOWN", "STABLE", "CHANGED", "FLAPPING"


def _identity(hb: dict) -> tuple:
    return tuple(str(hb.get(f) or "")[:64] for f in IDENTITY_FIELDS)


def latest(db: Session, user_id: int) -> VPSIdentityJournal | None:
    return (db.query(VPSIdentityJournal).filter_by(user_id=user_id)
            .order_by(VPSIdentityJournal.seen_at.desc(), VPSIdentityJournal.id.desc())
            .first())


def record(db: Session, user_id: int, hb: dict, now: datetime | None = None) -> bool:
    """Append a row iff the identity differs from the last journaled one.
    Returns True when a row was written. Never raises on a bad payload
    field — an unparseable identity is journaled as the empty string,
    which is itself a fact (an unversioned writer)."""
    ident = _identity(hb)
    last = latest(db, user_id)
    if last is not None and last.identity == ident:
        return False
    db.add(VPSIdentityJournal(user_id=user_id, seen_at=now or utcnow(),
                              **dict(zip(IDENTITY_FIELDS, ident))))
    db.flush()          # sessions here run autoflush=False; the next read must see it
    return True


def flapping(db: Session, user_id: int, window_h: int = WINDOW_H,
             now: datetime | None = None) -> dict:
    """One user's identity history over the window, named."""
    now = now or utcnow()
    since = now - timedelta(hours=window_h)
    rows = (db.query(VPSIdentityJournal).filter_by(user_id=user_id)
            .order_by(VPSIdentityJournal.seen_at.asc(), VPSIdentityJournal.id.asc()).all())
    base = {"rule": RULE, "user_id": user_id, "window_h": window_h,
            "state": UNKNOWN, "transitions": 0, "identities": 0,
            "sequence": [], "current": None, "note": ""}
    if not rows:
        return {**base, "note": "no identity journal rows — nothing is known "
                                "about this row's writers yet (the journal "
                                "starts at the first heartbeat after v5.28)"}
    in_window = [r for r in rows if r.seen_at and _aware(r.seen_at) >= since]
    # the identity that HELD at the window's start is the last row before it
    before = [r for r in rows if r not in in_window]
    seq = ([before[-1]] if before else []) + in_window
    labels = [r.label for r in seq]
    transitions = max(len(seq) - 1, 0)
    distinct = len(set(r.identity for r in seq))
    # an identity that comes back after being replaced = two writers
    seen, returned = set(), False
    prev = None
    for r in seq:
        if r.identity != prev and r.identity in seen:
            returned = True
        seen.add(r.identity)
        prev = r.identity
    if transitions == 0:
        state, note = STABLE, f"one identity held the whole {window_h}h window"
    elif returned:
        state = FLAPPING
        note = (f"an identity RETURNED after being replaced inside {window_h}h — "
                f"two writers, one row: {' → '.join(labels)}")
    else:
        state = CHANGED
        note = (f"{transitions} change(s) in {window_h}h and none came back — "
                f"a deploy, not a fault: {' → '.join(labels)}")
    return {**base, "state": state, "transitions": transitions,
            "identities": distinct, "current": rows[-1].label,
            "sequence": [{"label": r.label, "seen_at": _aware(r.seen_at)} for r in seq],
            "note": note}


def board(db: Session, window_h: int = WINDOW_H, now: datetime | None = None) -> dict:
    """Every user with journal rows, named."""
    users = [u for (u,) in db.query(VPSIdentityJournal.user_id).distinct().all()]
    rows = [flapping(db, u, window_h, now) for u in sorted(users)]
    return {"rule": RULE, "window_h": window_h, "rows": rows,
            "flapping": [r for r in rows if r["state"] == FLAPPING],
            "changed": [r for r in rows if r["state"] == CHANGED],
            "note": ("one row per identity CHANGE per user, never per beat; "
                     "A→B is a deploy, A→B→A inside the window is two writers "
                     "on one row")}


def _aware(ts: datetime) -> datetime:
    from datetime import timezone

    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
