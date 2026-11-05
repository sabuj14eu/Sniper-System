"""Turning-point tables — tp_calls and tp_config, both new, both APPEND-ONLY.

`create_all` creates them; the startup schema guard sees them through app.models
(one import line). A row is never edited except to FILL its outcome once.
No column for lots, an order, a ticket or an account: nothing to execute (Iron Rule 1).
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.user import utcnow


class TpConfig(Base):
    """The frozen question behind a hash, written once so a row can always be read back."""

    __tablename__ = "tp_config"

    hash: Mapped[str] = mapped_column(String(16), primary_key=True)
    question: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class TpCall(Base):
    """One answer to the question at one bar. Population key = (kind, symbol, tf, as_of,
    config_hash, model_revision); cells are never pooled across symbols or timeframes."""

    __tablename__ = "tp_calls"
    __table_args__ = (UniqueConstraint("kind", "symbol", "tf", "as_of", "config_hash", "model_revision",
                                       name="uq_tp_call"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(8), index=True)         # skill | shadow | live
    segment: Mapped[str] = mapped_column(String(8), default="")      # search | holdout | '' (P2+)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    tf: Mapped[str] = mapped_column(String(8), index=True)
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)  # the newest CLOSED bar's ts
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    sampler: Mapped[str] = mapped_column(String(16), default="")     # fake | kronos
    model_repo: Mapped[str] = mapped_column(String(64), default="")
    model_revision: Mapped[str] = mapped_column(String(64), default="")
    config_hash: Mapped[str] = mapped_column(String(16), index=True)
    n_paths: Mapped[int] = mapped_column(Integer)
    horizon: Mapped[int] = mapped_column(Integer)
    atr: Mapped[float] = mapped_column(Float)
    now_close: Mapped[float] = mapped_column(Float)
    p_up: Mapped[float] = mapped_column(Float)
    p_down: Mapped[float] = mapped_column(Float)
    p_range: Mapped[float] = mapped_column(Float)
    word: Mapped[str] = mapped_column(String(16))
    seconds: Mapped[float | None] = mapped_column(Float, nullable=True)   # CPU cost, measured not hoped
    # Filled ONCE from stored closed candles by the same rule; NULL until H bars have closed.
    outcome: Mapped[str | None] = mapped_column(String(8), nullable=True)   # up | down | none
    outcome_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    outcome_filled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    note: Mapped[str] = mapped_column(Text, default="")
