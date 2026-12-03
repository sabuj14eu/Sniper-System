"""🪪 WHICH ROW IS THIS LOGIN? — audit DB-07.

Nothing in the schema stops one MT5 login from sitting on two `mt5_accounts` rows, and until now a heartbeat or a
trade report that named such a login attached to whichever row `.first()` returned: no ORDER BY, so the choice was
the database's and could change with a vacuum. This module is the ONE place a report's `account_login` becomes a
row, and the choice is a written rule.

THE RULE (`RULE`), among the reporting user's rows that carry the login:
  1. if the report names a server and at least one row carries that server (letter case and outer blanks
     ignored), only those rows are considered — (server, login) is the broker's own identity;
  2. the row with the NEWEST heartbeat — the row the reporter has been feeding stays the row it feeds;
     a row that never had a heartbeat comes after every row that had one;
  3. then a row whose status is `active`;
  4. then the lowest id (the first registration).

IT IS VISIBLE. When more than one row matched, a warning is logged on every call and ONE audit row a day
(`mt5_login_ambiguous`, actor `system`) names the login, every row and the row chosen. Nothing is merged, moved or
deactivated here: which row should exist is the owner's decision (`scripts/dedupe_account_twins.py` shows it).

NOT COVERED, said plainly: a trade report carries no server, so two registrations of one login on two DIFFERENT
servers by one user are told apart by rules 2-4 only.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.trading import MT5Account
from app.models.user import AuditLog, utcnow

log = logging.getLogger("brotherbot.account_resolve")

RULE = ("account-resolve-v1: the named server if a row carries it, then the newest heartbeat (never-heard last), "
        "then status active, then the lowest id")
AMBIGUOUS = "mt5_login_ambiguous"
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def server_key(server: str | None) -> str:
    return (server or "").strip().lower()


def _beat(acc: MT5Account) -> datetime:
    ts = acc.last_heartbeat_at
    if ts is None:
        return _EPOCH
    return ts.replace(tzinfo=timezone.utc) if ts.tzinfo is None else ts


def rank(acc: MT5Account) -> tuple:
    """Sort key: the smallest is the row a report attaches to (rules 2-4)."""
    return (acc.last_heartbeat_at is None, -_beat(acc).timestamp(), acc.status != "active", acc.id)


def pick(rows: list[MT5Account], server: str = "") -> MT5Account | None:
    if not rows:
        return None
    want = server_key(server)
    named = [a for a in rows if want and server_key(a.server) == want]
    return min(named or rows, key=rank)


def resolve_account(db: Session, user_id: int, login: str, server: str = "", door: str = "") -> MT5Account | None:
    """The reporting user's row for this login, by RULE. None when the user has no such login."""
    # One plain read first, as the two doors always made it: no row, no rule. (It also keeps the read ORDER of
    # the trade door as tests/test_trade_twins_523 pins it — that test counts the door's `.first()` calls.)
    if db.query(MT5Account).filter_by(user_id=user_id, login=login).first() is None:
        return None
    rows = db.query(MT5Account).filter_by(user_id=user_id, login=login).order_by(MT5Account.id).all()
    chosen = pick(rows, server)
    if len(rows) > 1:
        detail = (f"login {login} is on {len(rows)} rows of this user ("
                  + ", ".join(f"#{a.id} {a.account_name!r} server {a.server!r} last heartbeat "
                              f"{_beat(a):%Y-%m-%d %H:%M}Z" if a.last_heartbeat_at else
                              f"#{a.id} {a.account_name!r} server {a.server!r} never heard" for a in rows)
                  + f"); reports attach to #{chosen.id} — {RULE}")
        log.warning("%s (%s)", detail, door or "report")
        since = utcnow() - timedelta(hours=24)
        said = (db.query(AuditLog.id)
                .filter(AuditLog.user_id == user_id, AuditLog.action == AMBIGUOUS, AuditLog.created_at >= since,
                        AuditLog.detail.like(f"login {login} is on %"), AuditLog.detail.like(f"%attach to #{chosen.id} %"))
                .first())
        if said is None:
            # added to the caller's transaction and committed with the report (no flush here: the caller owns
            # the session's writes, and a report that fails must not leave half of itself behind)
            db.add(AuditLog(user_id=user_id, actor="system", action=AMBIGUOUS, detail=detail[:4000]))
    return chosen
