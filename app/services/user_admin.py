"""👥 USER ADMINISTRATION — registration is a request an admin decides (v5.223).

WHY THIS EXISTS. Until 5.222 `/register` wrote an account row the moment the
form was posted, and the emailed code was the only thing between that row and
a session. Nobody decided anything; about sixty rows nobody recognised sat in
`users`, every one of them a recipient of every signal fan-out. Shyam,
2026-11-23: registration must not give access; an admin approves or rejects.

WHAT IS HERE.
- `announce_registration` — every admin is told, in the notification table
  and on their own Telegram bot if they connected one. No new bot.
- `decide` — approve / reject / suspend / reactivate / access level. Each one
  writes an audit row naming the admin, the user, the action and the time,
  and the user row records who decided and when.
- `footprint` / `delete_user` — what a user owns, and the removal of an
  account with its sessions, keys and settings. The audit trail of a deleted
  user is KEPT (its rows lose the foreign key and gain the user's name);
  admins are never deletable; an account that owns trading or research rows
  is refused unless the caller says so explicitly.

NOT HERE: any role change. No page and no function in this platform turns a
user into an admin; `role` changes in the database, by hand, or not at all.
"""
from __future__ import annotations

import html
import logging
from collections import Counter

from sqlalchemy import delete, func, literal, select, update
from sqlalchemy.orm import Session

from app.models.user import (
    ACCESS_LEVELS,
    APPROVED,
    PENDING_APPROVAL,
    REJECTED,
    AuditLog,
    OTPCode,
    User,
    UserSession,
    utcnow,
)

log = logging.getLogger("brotherbot.user_admin")

RULE = "user-approval-v1"

# Audit action names — the registration history is these rows, read back.
HISTORY_ACTIONS = ("register", "email_verified", "phone_verified", "user_approve", "user_reject",
                   "user_suspend", "user_reactivate", "user_access_level", "user_delete")

# Rows every account gets at registration or by merely existing. Anything a
# user owns OUTSIDE these tables is data, and data is not deleted by default.
_PROVISIONED = {"bot_settings", "risk_limits", "telegram_settings", "notification_prefs", "vps_status",
                "symbol_settings", "consent_logs", "user_sessions", "trusted_devices", "notifications",
                "audit_logs",
                "api_keys"}     # a credential, removed with its account — but see LIVE_KEY_DAYS below

# An API key that was USED recently means something running signs in as this
# account (a reporter, the Terminal). Removing the account would stop it, so
# such an account is treated like one that owns data: left, and named.
LIVE_KEY_DAYS = 7


class Refused(Exception):
    """An action the rules do not allow; the message is for the admin's screen."""


# --- registration notice ---------------------------------------------------


def announce_registration(db: Session, user: User, commit: bool = True) -> int:
    """Tell every admin about a new registration. Returns how many were told."""
    from app.config import get_settings
    from app.services.notify import notify_user

    when = (user.created_at or utcnow()).strftime("%Y-%m-%d %H:%M UTC")
    review = f"{get_settings().base_url.rstrip('/')}/admin/users/{user.id}"
    rows = [("Name", user.name or "—"), ("Email", user.email or "—"), ("Phone", user.phone or "—"),
            ("Country", user.country or "—"), ("Registered", when), ("Status", user.account_status)]
    title = "🆕 New registration — awaiting approval"
    body = "\n".join(f"{k}: {v}" for k, v in rows) + f"\nApprove or reject: {review}"
    # Telegram parses HTML: what a stranger typed into the form is escaped,
    # or one "<" in a name makes Telegram refuse the whole message.
    tg = (f"<b>{html.escape(title)}</b>\n"
          + "\n".join(f"{k}: {html.escape(str(v))}" for k, v in rows)
          + f"\nApprove or reject: {html.escape(review)}")
    told = 0
    for admin in db.query(User).filter(User.role.in_(("admin", "superadmin"))).all():
        if not admin.has_access:
            continue
        notify_user(db, admin.id, "registration", title, body,
                    telegram_event="system_alert", commit=False, telegram_text=tg)
        told += 1
    if commit:
        db.commit()
    return told


def _verified():
    return (User.email_verified.is_(True)) | (User.phone_verified.is_(True))


def pending_count(db: Session) -> int:
    """Registrations an admin can decide NOW: pending, with a proven address.
    (v5.224: a row whose address was never verified is a form post waiting
    for its owner, counted apart — `unverified_pending`.)"""
    return db.query(User).filter(User.approval_status == PENDING_APPROVAL, _verified()).count()


def pending_rows(db: Session, limit: int = 100) -> list[User]:
    return (db.query(User).filter(User.approval_status == PENDING_APPROVAL, _verified())
            .order_by(User.id.asc()).limit(limit).all())


def unverified_pending(db: Session, older_than_days: float = 0, limit: int = 200) -> list[User]:
    """Pending rows whose address was never verified, oldest first."""
    q = db.query(User).filter(User.approval_status == PENDING_APPROVAL, ~_verified(),
                              User.role == "user", User.last_login_at.is_(None))
    if older_than_days:
        from datetime import timedelta

        q = q.filter(User.created_at < utcnow() - timedelta(days=older_than_days))
    return q.order_by(User.id.asc()).limit(limit).all()


def clear_unverified(db: Session, admin: User, older_than_days: float, request=None) -> dict:
    """An admin's one-press clean-up: remove pending registrations that never
    verified their address and are older than N days. Each goes through
    `delete_user` — its own audit row, its audit trail kept, and an account
    that owns anything is LEFT. Never runs by itself."""
    removed, left = 0, []
    for u in unverified_pending(db, older_than_days=older_than_days, limit=500):
        uid = u.id
        try:
            delete_user(db, u, actor=f"admin:{admin.id}", request=request)
            removed += 1
        except Refused:
            db.rollback()
            left.append(uid)
    return {"removed": removed, "left": left}


def status_counts(db: Session) -> dict:
    """Rows per account status, counted from the two columns the status is made of."""
    out = {PENDING_APPROVAL: 0, APPROVED: 0, REJECTED: 0, "SUSPENDED": 0, "all": 0}
    for status, suspended, n in (db.query(User.approval_status, User.is_suspended, func.count(User.id))
                                 .group_by(User.approval_status, User.is_suspended).all()):
        out["all"] += n
        key = "SUSPENDED" if (status == APPROVED and suspended) else (status if status in out else PENDING_APPROVAL)
        out[key] += n
    return out


# --- decisions -------------------------------------------------------------

_MAIL = {
    "approve": ("Your SignalMesh account is approved",
                "Your registration was approved by an administrator. You can log in now:\n{login}\n"),
    "reject": ("Your SignalMesh registration",
               "Your registration was reviewed and was not approved. No account access was created.\n"),
}


def _revoke_sessions(db: Session, user_id: int) -> int:
    return (db.query(UserSession).filter_by(user_id=user_id, revoked=False)
            .update({"revoked": True}, synchronize_session=False))


def _mail(user: User, action: str) -> bool | None:
    """Tell the person. None = no address to tell; True/False = the provider's answer."""
    if action not in _MAIL or not user.email:
        return None
    from app.config import get_settings
    from app.services.mailer import send_email

    subject, text = _MAIL[action]
    return send_email(user.email, subject, text.format(login=get_settings().base_url.rstrip("/") + "/login"))


def decide(db: Session, target: User, admin: User, action: str, value: str = "", request=None) -> str:
    """One admin decision on one account. Raises `Refused`; returns the line
    for the admin's screen. Commits."""
    from app.services.audit import audit

    if not admin.is_admin:
        raise Refused("Only an administrator decides on accounts.")
    if target.id == admin.id:
        raise Refused("You cannot change your own account's status.")
    if target.role == "superadmin" and admin.role != "superadmin":
        raise Refused("Only a super-admin may change a super-admin.")

    before = target.account_status
    mail_action = None
    if action == "approve":
        if target.approval_status == APPROVED:
            raise Refused("This account is already approved.")
        target.approval_status = APPROVED
        target.approval_by_id, target.approval_at = admin.id, utcnow()
        mail_action = "approve"
        msg = f"APPROVED — {target.display_name} may log in"
    elif action == "reject":
        if target.is_admin:
            raise Refused("An administrator account cannot be rejected.")
        target.approval_status = REJECTED
        target.approval_by_id, target.approval_at = admin.id, utcnow()
        _revoke_sessions(db, target.id)
        mail_action = "reject"
        msg = f"REJECTED — {target.display_name} has no access"
    elif action == "suspend":
        target.is_suspended = True
        n = _revoke_sessions(db, target.id)
        msg = f"SUSPENDED — access revoked ({n} session(s) ended)"
    elif action == "reactivate":
        target.is_suspended = False
        msg = ("REACTIVATED" if target.approval_status == APPROVED else
               f"Suspension lifted — the account is still {target.approval_status} and has no access")
    elif action == "access_level":
        if value not in ACCESS_LEVELS:
            raise Refused("Unknown access level.")
        if target.is_admin:
            raise Refused("An administrator already opens every page.")
        target.access_level = value
        msg = f"Page access is now {value.upper()}"
    else:
        raise Refused("Unknown action.")

    audit(db, f"user_{action}", f"{before} -> {target.account_status}" + (f" · {value}" if value else ""),
          user_id=target.id, actor=f"admin:{admin.id}", request=request, commit=False)
    db.commit()
    # The decision is saved before the person is told: a mail provider that
    # refuses must not undo, delay or hide an admin's decision.
    mailed = _mail(target, mail_action) if mail_action else None
    if mailed is True:
        msg += f" · email sent to {target.email}"
    elif mailed is False:
        msg += (" · EMAIL NOT DELIVERED (the provider refused or is unset — see Admin, Email delivery); "
                "the decision itself is saved")
    return msg


# --- what an account owns, and its removal ---------------------------------


# Per-user SETTINGS rows in tables that carry a bare `user_id` (no foreign key,
# so the walk below cannot find them): the hunters' alert subscriptions and the
# crypto watch list. Removed with their account. The hunters' alert LEDGERS
# (`sh_alerts`, `ch_alerts`) are evidence and are never touched.
_UNLINKED_SETTINGS = ("sh_subscriptions", "ch_subscriptions", "ch_watchlist")


def _children(table):
    from app import models  # noqa: F401 — the metadata must be complete, or a child table is missed
    from app.database import Base

    for child in Base.metadata.sorted_tables:
        for fk in child.foreign_keys:
            if fk.column.table is table and fk.column.primary_key:
                yield child, fk.parent


def footprint(db: Session, user_id: int) -> dict:
    """Rows that name this user, per `table.column`. Read-only."""
    from app.database import Base

    out = {}
    for child, col in _children(User.__table__):
        n = db.execute(select(func.count()).select_from(child).where(col == user_id)).scalar() or 0
        if n:
            out[f"{child.name}.{col.name}"] = n
    for name in _UNLINKED_SETTINGS:
        t = Base.metadata.tables.get(name)
        if t is not None:
            n = db.execute(select(func.count()).select_from(t).where(t.c.user_id == user_id)).scalar() or 0
            if n:
                out[f"{name}.user_id"] = n
    return out


def live_keys(db: Session, user_id: int) -> list[str]:
    """Active API keys of this account that were used in the last LIVE_KEY_DAYS days."""
    from datetime import timedelta, timezone

    from app.models.platform import ApiKey

    out = []
    for k in db.query(ApiKey).filter_by(user_id=user_id, active=True).all():
        used = k.last_used_at
        if used is None:
            continue
        if used.tzinfo is None:
            used = used.replace(tzinfo=timezone.utc)
        if used >= utcnow() - timedelta(days=LIVE_KEY_DAYS):
            out.append(f"API key {k.prefix}… used {used:%Y-%m-%d %H:%M} UTC")
    return out


def data_tables(fp: dict) -> list[str]:
    """The part of a footprint that is the user's own work or money: anything
    outside the rows every account is provisioned with, and outside the
    nullable references that survive the user (they are kept, not deleted)."""
    from app.database import Base

    out = []
    for key, n in sorted(fp.items()):
        table, col = key.split(".")
        if table in _PROVISIONED or table in _UNLINKED_SETTINGS or table == "users":
            continue
        if Base.metadata.tables[table].c[col].nullable:
            continue
        out.append(f"{key} ({n})")
    return out


def _chunks(ids: list, size: int = 500):
    for i in range(0, len(ids), size):
        yield ids[i:i + size]


def _remove_rows(db: Session, table, ids: list, report: Counter) -> None:
    """Delete `ids` from `table` after everything that points at them: a
    nullable reference is cleared (the row outlives the user), a required one
    takes its row with it."""
    if not ids:
        return
    for child, col in _children(table):
        for chunk in _chunks(ids):
            if col.nullable:
                n = db.execute(update(child).where(col.in_(chunk)).values({col.name: None})).rowcount
                if n:
                    report[f"{child.name}.{col.name} cleared"] += n
            elif any(True for _ in _children(child)):
                kids = [r[0] for r in db.execute(select(child.c.id).where(col.in_(chunk))).all()]
                _remove_rows(db, child, kids, report)
            else:
                n = db.execute(delete(child).where(col.in_(chunk))).rowcount
                if n:
                    report[child.name] += n
    for chunk in _chunks(ids):
        n = db.execute(delete(table).where(table.c.id.in_(chunk))).rowcount
        if n:
            report[table.name] += n


def delete_user(db: Session, target: User, actor: str, allow_data: bool = False,
                request=None, commit: bool = True) -> dict:
    """Remove one account. Raises `Refused` for an admin, or for an account
    that owns data unless `allow_data`. Returns {"removed": {...}, "data": [...]}."""
    from app.services.audit import audit

    if target.is_admin:
        raise Refused(f"User {target.id} is an administrator ({target.role}) — admin accounts are never deleted here.")
    fp = footprint(db, target.id)
    owns = data_tables(fp) + live_keys(db, target.id)
    if owns and not allow_data:
        raise Refused(f"User {target.id} owns data: {', '.join(owns)}. Not deleted — "
                      "scripts.purge_users --include-with-data is the deliberate path.")
    uid, label = target.id, (target.email or target.phone or f"user-{target.id}")
    summary = (f"user {uid} · {label} · name={target.name!r} · country={target.country!r} · "
               f"status={target.account_status} · joined={target.created_at:%Y-%m-%d}")
    report: Counter = Counter()
    # The audit trail outlives its subject: the rows keep their text and gain
    # the name, and lose only the foreign key.
    n = db.execute(update(AuditLog).where(AuditLog.user_id == uid)
                   .values(user_id=None, detail=literal(f"[deleted user {uid} {label}] ") + AuditLog.detail)).rowcount
    if n:
        report["audit_logs kept (user reference cleared)"] += n
    for dest in filter(None, (target.email, target.phone)):
        n = db.execute(delete(OTPCode).where(OTPCode.destination == dest)).rowcount
        if n:
            report["otp_codes"] += n
    from app.database import Base

    for name in _UNLINKED_SETTINGS:
        t = Base.metadata.tables.get(name)
        if t is not None:
            n = db.execute(delete(t).where(t.c.user_id == uid)).rowcount
            if n:
                report[name] += n
    db.expunge(target)
    _remove_rows(db, User.__table__, [uid], report)
    audit(db, "user_delete", summary + " · removed: " + ", ".join(f"{k}={v}" for k, v in sorted(report.items())),
          actor=actor, request=request, commit=False)
    if commit:
        db.commit()
    return {"removed": dict(report), "data": owns, "summary": summary}
