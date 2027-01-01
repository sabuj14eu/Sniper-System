"""Investment Plan tables — two, both new, both prefixed ip_. No existing table gains a column.

`create_all` creates them; the startup schema guard sees them through `app.models` (one import line).
Written by the user's own page (`app/routers/investment.py`) and, since 5.323, by the sweeper's job that appends rows of
kind STATE (`app/services/investplan_watch.py`); each write with an audit row.
A revision is never updated: a change, and a review, is a NEW revision (append-only).

No column here holds an order id, a ticket, a lot, an account or a key: a plan is a note of the user's own
numbers and what the stored bars said that day. There is nothing to execute and nothing to route.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.user import utcnow


class IpPlan(Base):
    __tablename__ = "ip_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    market: Mapped[str] = mapped_column(String(8))                 # CRYPTO | STOCK | MT5
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    hold_days: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    review_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    state: Mapped[str] = mapped_column(String(12), default="OPEN")   # OPEN | REVIEWED (what the bars say is derived on read)
    current_seq: Mapped[int] = mapped_column(Integer, default=0)


class IpPlanRevision(Base):
    __tablename__ = "ip_plan_revisions"
    __table_args__ = (UniqueConstraint("plan_id", "seq", name="uq_ip_plan_revision"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(Integer, index=True)
    seq: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(8))                    # CREATE | REVISE | REVIEW | SEND (5.322: the card) | STATE (5.323: the plan turned) | NEAR (5.324: the price came to a buying step)
    inputs: Mapped[dict] = mapped_column(JSON, default=dict)        # the user's own numbers
    steps: Mapped[dict] = mapped_column(JSON, default=dict)         # the computed plan (investplan.plan.build)
    research: Mapped[dict] = mapped_column(JSON, default=dict)      # quality, position and the table AS SHOWN that day
    judgement: Mapped[dict] = mapped_column(JSON, default=dict)     # for REVIEW: investplan.judge.judge of that moment
    rules_hash: Mapped[str] = mapped_column(String(16), default="")
    data_grade: Mapped[str] = mapped_column(String(12), default="")
    note: Mapped[str] = mapped_column(Text, default="")
    reason: Mapped[str] = mapped_column(String(240), default="")
    actor: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
