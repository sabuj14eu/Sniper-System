"""Stock Hunter tables — every one prefixed sh_, every one new.

No existing table gains a column. `create_all` creates these; the
startup schema guard sees them through app.models (one import line).
Written ONLY by the stockhunter service, except `sh_subscriptions`,
which the user's own settings page writes (audited).

No table here has a column for lots, an order, a ticket or an account:
there is nothing to execute and nothing to route (Iron Rule 1).
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.user import utcnow


class ShBar(Base):
    """Closed bars from the equity provider. The key is (symbol, tf, ts);
    `source` names the provider so a synthetic bar can never be mistaken
    for a market bar."""

    __tablename__ = "sh_bars"
    __table_args__ = (UniqueConstraint("symbol", "tf", "ts", name="uq_sh_bar"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True)
    tf: Mapped[str] = mapped_column(String(4), index=True)      # 5m | 1d
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)  # bar START, UTC
    open: Mapped[float] = mapped_column(Float)
    high: Mapped[float] = mapped_column(Float)
    low: Mapped[float] = mapped_column(Float)
    close: Mapped[float] = mapped_column(Float)
    volume: Mapped[float] = mapped_column(Float, default=0.0)
    vwap: Mapped[float | None] = mapped_column(Float, nullable=True)
    n_trades: Mapped[int | None] = mapped_column(Integer, nullable=True)
    session_tier: Mapped[str] = mapped_column(String(16), default="")
    source: Mapped[str] = mapped_column(String(32), default="")
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ShVolumeProfile(Base):
    """Mean CUMULATIVE volume per 5-minute slot of the regular session over
    the last n trading days — so 10:15 is compared with 10:15."""

    __tablename__ = "sh_volume_profiles"
    __table_args__ = (UniqueConstraint("symbol", "slot", name="uq_sh_profile"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True)
    slot: Mapped[int] = mapped_column(Integer)                  # 0..77 from 09:30 ET
    mean_cum_volume: Mapped[float] = mapped_column(Float)
    n_days: Mapped[int] = mapped_column(Integer, default=0)
    built_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    rule: Mapped[str] = mapped_column(String(32), default="profile-v1")


class ShUniverse(Base):
    """The day's list and the numbers that admitted or excluded each symbol."""

    __tablename__ = "sh_universe"
    __table_args__ = (UniqueConstraint("session_date", "symbol", name="uq_sh_universe"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_date: Mapped[date] = mapped_column(Date, index=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True)
    name: Mapped[str] = mapped_column(String(160), default="")
    exchange: Mapped[str] = mapped_column(String(16), default="")
    type: Mapped[str] = mapped_column(String(16), default="")
    last_close: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_dollar_volume_20d: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_shares_20d: Mapped[float | None] = mapped_column(Float, nullable=True)
    n_days: Mapped[int] = mapped_column(Integer, default=0)
    admitted: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    reason: Mapped[str] = mapped_column(String(160), default="")
    witness: Mapped[bool] = mapped_column(Boolean, default=False)
    rule: Mapped[str] = mapped_column(String(32), default="universe-v1")
    built_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ShScanRun(Base):
    __tablename__ = "sh_scan_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(String(48), unique=True, index=True)
    job: Mapped[str] = mapped_column(String(24), default="scan")
    tier: Mapped[str] = mapped_column(String(16), default="")
    session_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    data_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # COMPLETE | INCOMPLETE | SKIPPED | STALE
    status: Mapped[str] = mapped_column(String(16), default="INCOMPLETE", index=True)
    reason: Mapped[str] = mapped_column(String(240), default="")
    witness: Mapped[dict] = mapped_column(JSON, default=dict)
    counts: Mapped[dict] = mapped_column(JSON, default=dict)
    provider: Mapped[dict] = mapped_column(JSON, default=dict)
    config_version: Mapped[str] = mapped_column(String(24), default="")
    rule: Mapped[str] = mapped_column(String(32), default="")


class ShCandidate(Base):
    """Every symbol × family the cycle evaluated, with each condition's
    PASS/FAIL and the value it saw. Research rows: no order fields exist."""

    __tablename__ = "sh_candidates"
    __table_args__ = (UniqueConstraint("run_id", "symbol", "family", name="uq_sh_candidate"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(String(48), index=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True)
    name: Mapped[str] = mapped_column(String(160), default="")
    family: Mapped[str] = mapped_column(String(32), index=True)
    direction: Mapped[str] = mapped_column(String(4), default="")   # BUY | SELL
    # QUALIFIED | CANDIDATE | MISSED | DUPLICATE_SETUP | REJECTED | STALE_DATA
    status: Mapped[str] = mapped_column(String(20), default="", index=True)
    reject_reason: Mapped[str] = mapped_column(String(240), default="")
    session_tier: Mapped[str] = mapped_column(String(16), default="")
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    data_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    freshness: Mapped[str] = mapped_column(String(8), default="UNKNOWN")
    age_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    pct_change: Mapped[float | None] = mapped_column(Float, nullable=True)
    rvol: Mapped[float | None] = mapped_column(Float, nullable=True)
    rvol_basis: Mapped[str] = mapped_column(String(24), default="")
    avg_dollar_volume: Mapped[float | None] = mapped_column(Float, nullable=True)
    dollar_volume_today: Mapped[float | None] = mapped_column(Float, nullable=True)
    atr_5m: Mapped[float | None] = mapped_column(Float, nullable=True)
    atr_1d: Mapped[float | None] = mapped_column(Float, nullable=True)
    day_range_atr: Mapped[float | None] = mapped_column(Float, nullable=True)
    trend_1d: Mapped[str] = mapped_column(String(8), default="")
    confirmed_1h: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    confirmed_1d: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    vwap: Mapped[float | None] = mapped_column(Float, nullable=True)
    entry: Mapped[float | None] = mapped_column(Float, nullable=True)
    sl: Mapped[float | None] = mapped_column(Float, nullable=True)
    tp1: Mapped[float | None] = mapped_column(Float, nullable=True)
    tp2: Mapped[float | None] = mapped_column(Float, nullable=True)
    rr: Mapped[float | None] = mapped_column(Float, nullable=True)
    r_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    signal_id: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    catalyst: Mapped[str] = mapped_column(String(160), default="")
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ShSignal(Base):
    """A qualified setup and its life. `executable` is a column so the
    answer is stored beside the levels, and it is always False."""

    __tablename__ = "sh_signals"

    id: Mapped[int] = mapped_column(primary_key=True)
    signal_id: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    system: Mapped[str] = mapped_column(String(16), default="stockhunter")
    executable: Mapped[bool] = mapped_column(Boolean, default=False)
    symbol: Mapped[str] = mapped_column(String(16), index=True)
    name: Mapped[str] = mapped_column(String(160), default="")
    family: Mapped[str] = mapped_column(String(32), index=True)
    direction: Mapped[str] = mapped_column(String(4))
    session_date: Mapped[date] = mapped_column(Date, index=True)
    session_tier: Mapped[str] = mapped_column(String(16), default="")
    # ACTIVE | INVALIDATED | EXPIRED | COMPLETED
    status: Mapped[str] = mapped_column(String(16), default="ACTIVE", index=True)
    status_reason: Mapped[str] = mapped_column(String(240), default="")
    status_bar_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    first_run_id: Mapped[str] = mapped_column(String(48), default="")
    last_run_id: Mapped[str] = mapped_column(String(48), default="")
    qualified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))   # end of the trigger bar
    trigger_level: Mapped[float] = mapped_column(Float)
    entry: Mapped[float] = mapped_column(Float)
    sl: Mapped[float] = mapped_column(Float)
    tp1: Mapped[float] = mapped_column(Float)
    tp2: Mapped[float] = mapped_column(Float)
    rr: Mapped[float] = mapped_column(Float)
    r_value: Mapped[float] = mapped_column(Float)
    atr_5m: Mapped[float | None] = mapped_column(Float, nullable=True)
    price_at_qualify: Mapped[float] = mapped_column(Float)
    rvol_at_qualify: Mapped[float | None] = mapped_column(Float, nullable=True)
    pct_change_at_qualify: Mapped[float | None] = mapped_column(Float, nullable=True)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    confirmed_1h: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    confirmed_1d: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)
    updates: Mapped[int] = mapped_column(Integer, default=0)
    tp1_reached: Mapped[bool] = mapped_column(Boolean, default=False)
    result_r: Mapped[float | None] = mapped_column(Float, nullable=True)
    data_source: Mapped[str] = mapped_column(String(64), default="")
    provider_delay_min: Mapped[int] = mapped_column(Integer, default=0)
    config_version: Mapped[str] = mapped_column(String(24), default="")
    alert_eligible: Mapped[bool] = mapped_column(Boolean, default=False)
    alert_block_reason: Mapped[str] = mapped_column(String(160), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # 5.175 — the ENTRY state, separate from the signal's life: WAITING_FOR_ENTRY | TRIGGERED | INVALIDATED |
    # EXPIRED | UNFILLED_LEGACY (closed before 5.175 without an entry ever verified). NULL = not classified yet.
    entry_state: Mapped[str | None] = mapped_column(String(24), nullable=True, index=True)
    entry_state_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    entry_state_reason: Mapped[str | None] = mapped_column(String(240), nullable=True)
    triggered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)   # start of the bar that reached the entry
    fill_price: Mapped[float | None] = mapped_column(Float, nullable=True)                           # simulated: entry, or the open on a gap
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)      # end of the entry window
    data_label: Mapped[str | None] = mapped_column(String(24), nullable=True)                        # DELAYED | REAL-TIME (IEX only) | SYNTHETIC | UNKNOWN
    data_age_min: Mapped[float | None] = mapped_column(Float, nullable=True)                         # age of the trigger bar's end when the signal was created


class ShCatalyst(Base):
    """5.179 — every news article and official filing the gate saw, verbatim: the SOURCE's own timestamp
    beside ours, the URL, the raw payload. A FACT ledger; interpretations live on the candidate row."""

    __tablename__ = "sh_catalysts"
    # 5.180: one article names several symbols → one row per (article, symbol); the key carries the symbol
    __table_args__ = (UniqueConstraint("kind", "source", "external_id", "symbol", name="uq_sh_catalyst"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(12), index=True)              # NEWS | FILING
    source: Mapped[str] = mapped_column(String(32), index=True)            # benzinga | fiscal.ai | sec-edgar
    external_id: Mapped[str] = mapped_column(String(80))
    symbol: Mapped[str] = mapped_column(String(16), index=True)
    title: Mapped[str] = mapped_column(String(300), default="")
    url: Mapped[str] = mapped_column(String(400), default="")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)   # the source's clock
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    evidence_kind: Mapped[str] = mapped_column(String(16), default="FACT")
    payload: Mapped[dict] = mapped_column(JSON, default=dict)


class ShSignalEvent(Base):
    __tablename__ = "sh_signal_events"
    __table_args__ = (UniqueConstraint("signal_id", "seq", name="uq_sh_signal_event"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    signal_id: Mapped[str] = mapped_column(String(80), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    # NEW | TP1 | UPDATE | INVALIDATED | EXPIRED | COMPLETED
    kind: Mapped[str] = mapped_column(String(16))
    detail: Mapped[str] = mapped_column(String(240), default="")
    levels: Mapped[dict] = mapped_column(JSON, default=dict)
    bar_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    run_id: Mapped[str] = mapped_column(String(48), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ShAlert(Base):
    """The outbox. One row per (signal_id, event_seq, recipient); the
    unique key IS the duplicate suppression."""

    __tablename__ = "sh_alerts"
    __table_args__ = (UniqueConstraint("signal_id", "event_seq", "recipient", name="uq_sh_alert"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    signal_id: Mapped[str] = mapped_column(String(80), index=True)
    event_seq: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(16))
    recipient: Mapped[str] = mapped_column(String(32), index=True)   # operator | user:<id>
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    channel: Mapped[str] = mapped_column(String(12), default="telegram")
    text: Mapped[str] = mapped_column(Text, default="")
    # PENDING | SENDING | SENT | FAILED | UNKNOWN | CAPPED
    status: Mapped[str] = mapped_column(String(12), default="PENDING", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str] = mapped_column(String(240), default="")
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sending_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cap_day: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class ShOutcome(Base):
    """What happened after — from closed bars only, never from a quote."""

    __tablename__ = "sh_outcomes"

    id: Mapped[int] = mapped_column(primary_key=True)
    signal_id: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    # pending | partial | complete | no_data
    status: Mapped[str] = mapped_column(String(12), default="pending", index=True)
    horizons: Mapped[dict] = mapped_column(JSON, default=dict)
    first_touch: Mapped[dict] = mapped_column(JSON, default=dict)
    mae_r: Mapped[float | None] = mapped_column(Float, nullable=True)
    mfe_r: Mapped[float | None] = mapped_column(Float, nullable=True)
    result_r: Mapped[float | None] = mapped_column(Float, nullable=True)
    result_kind: Mapped[str] = mapped_column(String(16), default="pending")
    bars_used: Mapped[int] = mapped_column(Integer, default=0)
    computed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ShProviderEvent(Base):
    """The pipe's ledger: a dead feed and a quiet market look the same in
    an empty table; only this row tells them apart."""

    __tablename__ = "sh_provider_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    provider: Mapped[str] = mapped_column(String(24), default="")
    endpoint: Mapped[str] = mapped_column(String(120), default="")
    # HTTP_ERROR | RATE_LIMIT | TIMEOUT | EMPTY | PARSE | TIMESTAMP_MISMATCH | WITNESS_DISAGREE | WITNESS_STALE
    kind: Mapped[str] = mapped_column(String(24), index=True)
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    detail: Mapped[str] = mapped_column(String(400), default="")
    run_id: Mapped[str] = mapped_column(String(48), default="")


class ShHeartbeat(Base):
    __tablename__ = "sh_heartbeats"

    id: Mapped[int] = mapped_column(primary_key=True)
    job: Mapped[str] = mapped_column(String(24), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="RUNNING")
    run_id: Mapped[str] = mapped_column(String(48), default="")
    counts: Mapped[dict] = mapped_column(JSON, default=dict)
    note: Mapped[str] = mapped_column(String(240), default="")


class ShSubscription(Base):
    """The single opt-in. Written by the user's own settings page, audited."""

    __tablename__ = "sh_subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    directions: Mapped[list] = mapped_column(JSON, default=lambda: ["BUY", "SELL"])
    families: Mapped[list] = mapped_column(JSON, default=list)   # empty = all
    min_score: Mapped[float] = mapped_column(Float, default=0.0)
    max_per_day: Mapped[int] = mapped_column(Integer, default=15)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ShConfigVersion(Base):
    __tablename__ = "sh_config_versions"

    id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    loaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    validated_by_run: Mapped[str] = mapped_column(String(48), default="")
    note: Mapped[str] = mapped_column(String(240), default="")


# ── research (5.192) — written only by the harness and the backfill; never read by the scanner ──────

class ShResearchRun(Base):
    """One registered variant, one regime, one cost pass, one population: the cells, the deltas, the
    Holm-adjusted p and the verdict, beside the commit, the config hash, the registry hash and the data
    fingerprint that produced them. A result without this row is not a result."""

    __tablename__ = "sh_research_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    experiment_id: Mapped[str] = mapped_column(String(120), index=True)
    group: Mapped[str] = mapped_column(String(8), default="")
    variant: Mapped[str] = mapped_column(String(48), default="")
    regime: Mapped[str] = mapped_column(String(4), default="L")
    population: Mapped[str] = mapped_column(String(16), default="resolved")
    cost_pass: Mapped[str] = mapped_column(String(16), default="")
    git_commit: Mapped[str] = mapped_column(String(80), default="")
    config_version: Mapped[str] = mapped_column(String(24), default="")
    registry_hash: Mapped[str] = mapped_column(String(24), default="")
    data_fingerprint: Mapped[dict] = mapped_column(JSON, default=dict)
    splits: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(16), default="COMPLETE")
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    note: Mapped[str] = mapped_column(String(240), default="")
    written_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ShResearchHoldoutSpend(Base):
    """The FINAL HOLDOUT, spent once per experiment id — the UNIQUE key is the refusal."""

    __tablename__ = "sh_research_holdout_spends"

    id: Mapped[int] = mapped_column(primary_key=True)
    experiment_id: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    run_id: Mapped[str] = mapped_column(String(64), default="")
    spent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ShDataManifest(Base):
    """What a data pull asked for and what it got — gaps named, never filled; the fingerprint a research run
    can cite. Written by the backfill script only."""

    __tablename__ = "sh_data_manifests"

    id: Mapped[int] = mapped_column(primary_key=True)
    manifest_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    kind: Mapped[str] = mapped_column(String(32), default="")
    source: Mapped[str] = mapped_column(String(32), default="")
    feed: Mapped[str] = mapped_column(String(16), default="")
    requested: Mapped[dict] = mapped_column(JSON, default=dict)
    received: Mapped[dict] = mapped_column(JSON, default=dict)
    fingerprint: Mapped[str] = mapped_column(String(24), default="")
    git_commit: Mapped[str] = mapped_column(String(80), default="")
    status: Mapped[str] = mapped_column(String(16), default="RUNNING")
    note: Mapped[str] = mapped_column(String(240), default="")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
