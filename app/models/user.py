from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy import event as _sa_event
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# v5.223 — REGISTRATION IS A REQUEST, NOT AN ACCOUNT. The approval decision is
# stored (three words); SUSPENDED is not a fourth stored word because the
# suspension already has its own column (`is_suspended`) — one fact, one place.
# `User.account_status` is the four-word reading every page and gate uses.
PENDING_APPROVAL = "PENDING_APPROVAL"
APPROVED = "APPROVED"
REJECTED = "REJECTED"
SUSPENDED = "SUSPENDED"
APPROVAL_STATES = (PENDING_APPROVAL, APPROVED, REJECTED)
ACCOUNT_STATUSES = (PENDING_APPROVAL, APPROVED, REJECTED, SUSPENDED)

# Which pages an APPROVED non-admin may open (services/access.py holds the list).
ACCESS_STANDARD = "standard"
ACCESS_FULL = "full"
ACCESS_LEVELS = (ACCESS_STANDARD, ACCESS_FULL)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Email is the primary identity/verification channel; phone is optional
    # (SMS becomes available once an SMS provider is configured).
    phone: Mapped[str | None] = mapped_column(String(32), unique=True, index=True, nullable=True)
    phone_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    email: Mapped[str | None] = mapped_column(String(255), unique=True, index=True, nullable=True)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    password_hash: Mapped[str] = mapped_column(String(255))

    name: Mapped[str] = mapped_column(String(120), default="")
    photo_url: Mapped[str] = mapped_column(String(500), default="")
    country: Mapped[str] = mapped_column(String(64), default="")
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")
    language: Mapped[str] = mapped_column(String(16), default="en")
    currency: Mapped[str] = mapped_column(String(8), default="USD")
    broker: Mapped[str] = mapped_column(String(120), default="")
    trading_experience: Mapped[str] = mapped_column(String(32), default="")  # none|beginner|intermediate|pro
    risk_profile: Mapped[str] = mapped_column(String(32), default="medium")  # low|medium|high

    role: Mapped[str] = mapped_column(String(16), default="user")  # user|admin|superadmin
    kyc_status: Mapped[str] = mapped_column(String(16), default="none")  # none|pending|approved|rejected
    is_suspended: Mapped[bool] = mapped_column(Boolean, default=False)
    is_banned: Mapped[bool] = mapped_column(Boolean, default=False)

    # v5.223 — nobody is approved by default: not by the model, not by the
    # database (server_default), not by a migration. Only an admin's audited
    # decision writes APPROVED, and it records who and when.
    approval_status: Mapped[str] = mapped_column(
        String(24), default=PENDING_APPROVAL, server_default=PENDING_APPROVAL, index=True)
    approval_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    approval_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # standard = the short page list in services/access.py; full = every user
    # page. Never the admin area: that is `role`, and no page changes a role.
    access_level: Mapped[str] = mapped_column(
        String(16), default=ACCESS_STANDARD, server_default=ACCESS_STANDARD)

    referral_code: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    referred_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)

    totp_secret: Mapped[str] = mapped_column(String(64), default="")
    totp_enabled: Mapped[bool] = mapped_column(Boolean, default=False)

    telegram_connected: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    mt5_accounts = relationship("MT5Account", back_populates="user", cascade="all, delete-orphan")
    subscriptions = relationship("Subscription", back_populates="user", cascade="all, delete-orphan")

    @property
    def display_name(self) -> str:
        return self.name or self.email or self.phone or f"user-{self.id}"

    @property
    def is_verified(self) -> bool:
        return self.email_verified or self.phone_verified

    @property
    def primary_contact(self) -> str:
        return self.email or self.phone or ""

    @property
    def is_admin(self) -> bool:
        return self.role in ("admin", "superadmin")

    @property
    def account_status(self) -> str:
        """PENDING_APPROVAL | APPROVED | REJECTED | SUSPENDED. A suspension
        only shows on an approved account: an account that was never approved
        has nothing to suspend, and its own word is the more exact one."""
        status = self.approval_status if self.approval_status in APPROVAL_STATES else PENDING_APPROVAL
        if status == APPROVED and self.is_suspended:
            return SUSPENDED
        return status

    @property
    def has_access(self) -> bool:
        """THE gate. Every session, API key and alert fan-out asks this one
        question; an unknown word in the column reads as not approved."""
        return self.account_status == APPROVED and not self.is_banned

    @property
    def has_full_access(self) -> bool:
        return self.is_admin or self.access_level == ACCESS_FULL


class OTPCode(Base):
    __tablename__ = "otp_codes"

    id: Mapped[int] = mapped_column(primary_key=True)
    destination: Mapped[str] = mapped_column(String(255), index=True)  # email or phone
    code_hash: Mapped[str] = mapped_column(String(64))
    purpose: Mapped[str] = mapped_column(String(32))  # register|login|reset|2fa|trade_alert
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    used: Mapped[bool] = mapped_column(Boolean, default=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class UserSession(Base):
    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    ip: Mapped[str] = mapped_column(String(64), default="")
    device: Mapped[str] = mapped_column(String(255), default="")
    country: Mapped[str] = mapped_column(String(64), default="")
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class TrustedDevice(Base):
    __tablename__ = "trusted_devices"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    device_hash: Mapped[str] = mapped_column(String(64))
    label: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    """Iron Rule: every login, trade view, setting change, password change and
    MT5 connection is recorded here with actor, IP, device and country."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    actor: Mapped[str] = mapped_column(String(64), default="")  # user|admin:<id>|system
    action: Mapped[str] = mapped_column(String(64), index=True)  # login|setting_change|...
    detail: Mapped[str] = mapped_column(Text, default="")
    ip: Mapped[str] = mapped_column(String(64), default="")
    device: Mapped[str] = mapped_column(String(255), default="")
    country: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class AuditImmutable(Exception):
    """An audit row is written once. The ORM refuses to edit or delete one (the pattern of QuarantineImmutable).

    WHAT THIS DOES NOT STOP, said plainly: a Core / bulk statement (`update(AuditLog)…`, `query.delete()`) and SQL
    typed at the database do not pass through mapper events. `services/user_admin.delete_user` uses exactly one
    such statement on purpose — it clears `user_id` on a deleted user's rows and prefixes the detail with who the
    user was, so the trail outlives its subject. Nothing else in the code base edits or deletes an audit row."""


@_sa_event.listens_for(AuditLog, "before_update")
def _forbid_audit_edits(mapper, connection, target):
    raise AuditImmutable(f"audit_logs is append-only: refusing to edit row {target.id}")


@_sa_event.listens_for(AuditLog, "before_delete")
def _forbid_audit_deletes(mapper, connection, target):
    raise AuditImmutable(f"audit_logs is append-only: refusing to delete row {target.id}")


class ConsentLog(Base):
    __tablename__ = "consent_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    document: Mapped[str] = mapped_column(String(32))  # terms|privacy|risk|cookies|gdpr
    version: Mapped[str] = mapped_column(String(16), default="1.0")
    ip: Mapped[str] = mapped_column(String(64), default="")
    accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
