"""Crypto Hunter tables — every one prefixed ch_, every one new.

No existing table gains a column. `create_all` creates these; the
startup schema guard sees them through app.models (one import line).
Written ONLY by the cryptohunter service, except `ch_subscriptions`,
`ch_controls`, `ch_watchlist` and `ch_thesis_revisions`, which the
user's own pages write (audited).

No table here has a column for an order id, a lot, a ticket, an account
or an exchange key: there is nothing to execute and nothing to route.
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, BigInteger, Boolean, Date, DateTime, Float, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.user import utcnow


class ChCandle(Base):
    """CLOSED candles only, keyed (symbol, tf, open_time). A stored candle is never updated; `source` names
    the provider so a synthetic candle can never be mistaken for the market. Binance's own kline fields are
    kept: base volume, quote volume, trade count, taker-buy base/quote volume."""

    __tablename__ = "ch_candles"
    __table_args__ = (UniqueConstraint("symbol", "tf", "open_time", name="uq_ch_candle"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(24), index=True)
    tf: Mapped[str] = mapped_column(String(4), index=True)          # 5m | 15m | 1h | 4h | 1d
    open_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)   # UTC
    close_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    open: Mapped[float] = mapped_column(Float)
    high: Mapped[float] = mapped_column(Float)
    low: Mapped[float] = mapped_column(Float)
    close: Mapped[float] = mapped_column(Float)
    volume: Mapped[float] = mapped_column(Float, default=0.0)            # BASE asset
    quote_volume: Mapped[float | None] = mapped_column(Float, nullable=True)   # QUOTE asset (USDT)
    n_trades: Mapped[int | None] = mapped_column(Integer, nullable=True)
    taker_buy_base: Mapped[float | None] = mapped_column(Float, nullable=True)
    taker_buy_quote: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String(32), default="")
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ChCoverage(Base):
    """What history is actually stored and validated per (symbol, tf): first/last open, count, expected count
    on the grid, gaps found, duplicates refused. Nothing claims history that is not in this row."""

    __tablename__ = "ch_coverage"
    __table_args__ = (UniqueConstraint("symbol", "tf", name="uq_ch_coverage"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(24), index=True)
    tf: Mapped[str] = mapped_column(String(4))
    first_open: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_open: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    n_candles: Mapped[int] = mapped_column(Integer, default=0)
    expected_n: Mapped[int] = mapped_column(Integer, default=0)
    n_gaps: Mapped[int] = mapped_column(Integer, default=0)
    gaps: Mapped[list] = mapped_column(JSON, default=list)       # [{"after": iso, "missing": n}] first 50
    duplicates_refused: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(16), default="UNVALIDATED")   # VALIDATED | GAPPED | UNVALIDATED | EMPTY
    source: Mapped[str] = mapped_column(String(32), default="")
    validated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ChUniverse(Base):
    """An eligibility SNAPSHOT: every pair considered, with the numbers that admitted or excluded it. The
    snapshot id is written on each scan run so a result can be reproduced against the list it ran on."""

    __tablename__ = "ch_universe"
    __table_args__ = (UniqueConstraint("snapshot_id", "symbol", name="uq_ch_universe"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    snapshot_id: Mapped[str] = mapped_column(String(40), index=True)
    built_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    symbol: Mapped[str] = mapped_column(String(24), index=True)
    base: Mapped[str] = mapped_column(String(16), default="")
    quote: Mapped[str] = mapped_column(String(16), default="")
    market: Mapped[str] = mapped_column(String(16), default="BINANCE_SPOT")
    status: Mapped[str] = mapped_column(String(16), default="")        # exchange status: TRADING | BREAK | HALT | …
    spot_allowed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    tick_size: Mapped[float | None] = mapped_column(Float, nullable=True)
    step_size: Mapped[float | None] = mapped_column(Float, nullable=True)
    min_notional: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    quote_volume_24h: Mapped[float | None] = mapped_column(Float, nullable=True)
    base_volume_24h: Mapped[float | None] = mapped_column(Float, nullable=True)
    n_trades_24h: Mapped[int | None] = mapped_column(Integer, nullable=True)
    spread_bps: Mapped[float | None] = mapped_column(Float, nullable=True)
    volatility_24h_pct: Mapped[float | None] = mapped_column(Float, nullable=True)   # (high-low)/last from the 24h ticker
    history_days: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_data_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    data_quality: Mapped[str] = mapped_column(String(24), default="UNKNOWN")   # OK | STALE | NO_BOOK | NO_TICKER | UNKNOWN
    admitted: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    reason: Mapped[str] = mapped_column(String(200), default="")
    witness: Mapped[bool] = mapped_column(Boolean, default=False)
    rule: Mapped[str] = mapped_column(String(48), default="")
    rule_version: Mapped[str] = mapped_column(String(24), default="")


class ChBookSnapshot(Base):
    """A visible-depth snapshot at a moment (temporary evidence, never a wall). Stored per candidate so the
    card can say what the book looked like when the plan was written and how old that is now."""

    __tablename__ = "ch_book_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(24), index=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    # BIGINT: Binance's lastUpdateId passed 2^31 long ago (BTCUSDT 101,773,543,105 on 2026-10-22). Postgres refused the
    # INSERT and every scan was INCOMPLETE for an hour; sqlite never objects, so the verify script checks the live type.
    last_update_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    best_bid: Mapped[float | None] = mapped_column(Float, nullable=True)
    best_ask: Mapped[float | None] = mapped_column(Float, nullable=True)
    spread_bps: Mapped[float | None] = mapped_column(Float, nullable=True)
    bid_depth_quote: Mapped[float | None] = mapped_column(Float, nullable=True)   # within ±band of mid
    ask_depth_quote: Mapped[float | None] = mapped_column(Float, nullable=True)
    imbalance: Mapped[float | None] = mapped_column(Float, nullable=True)         # (bid-ask)/(bid+ask)
    band_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    levels: Mapped[int] = mapped_column(Integer, default=0)
    source: Mapped[str] = mapped_column(String(32), default="")
    run_id: Mapped[str] = mapped_column(String(48), default="", index=True)


class ChScanRun(Base):
    __tablename__ = "ch_scan_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(String(48), unique=True, index=True)
    job: Mapped[str] = mapped_column(String(24), default="scan")
    session: Mapped[str] = mapped_column(String(16), default="")
    utc_day: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    data_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)   # newest closed 5m close
    # RUNNING | COMPLETE | INCOMPLETE | SKIPPED | STALE
    status: Mapped[str] = mapped_column(String(16), default="RUNNING", index=True)
    reason: Mapped[str] = mapped_column(String(240), default="")
    witness: Mapped[dict] = mapped_column(JSON, default=dict)       # clock + feed witnesses + market context
    counts: Mapped[dict] = mapped_column(JSON, default=dict)
    provider: Mapped[dict] = mapped_column(JSON, default=dict)
    config_version: Mapped[str] = mapped_column(String(24), default="")
    universe_snapshot_id: Mapped[str] = mapped_column(String(40), default="")
    rule: Mapped[str] = mapped_column(String(32), default="")


class ChCandidate(Base):
    """Every symbol × family the cycle evaluated, each condition PASS/FAIL with the value it saw, every gate,
    and the reason it was accepted or rejected. Research rows: no order fields exist."""

    __tablename__ = "ch_candidates"
    __table_args__ = (UniqueConstraint("run_id", "symbol", "family", name="uq_ch_candidate"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(String(48), index=True)
    symbol: Mapped[str] = mapped_column(String(24), index=True)
    family: Mapped[str] = mapped_column(String(32), index=True)
    direction: Mapped[str] = mapped_column(String(4), default="")
    # QUALIFIED | CANDIDATE | MISSED | WAIT_ENTRY | BLOCKED_DATA | WAITING_CONFIRMATION | GATE_FAIL | CONFLICT_REVIEW
    # | DAY_LIMIT | DUPLICATE_SETUP | REJECTED | STALE_DATA
    status: Mapped[str] = mapped_column(String(24), default="", index=True)
    reject_reason: Mapped[str] = mapped_column(String(240), default="")
    session: Mapped[str] = mapped_column(String(16), default="")
    price: Mapped[float | None] = mapped_column(Float, nullable=True)       # last CLOSED 5m close
    data_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)   # that candle's close time
    freshness: Mapped[str] = mapped_column(String(8), default="UNKNOWN")
    age_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    pct_change_24h: Mapped[float | None] = mapped_column(Float, nullable=True)
    rvol: Mapped[float | None] = mapped_column(Float, nullable=True)
    rvol_basis: Mapped[str] = mapped_column(String(32), default="")
    quote_volume_24h: Mapped[float | None] = mapped_column(Float, nullable=True)
    spread_bps: Mapped[float | None] = mapped_column(Float, nullable=True)
    atr_1h: Mapped[float | None] = mapped_column(Float, nullable=True)
    atr_15m: Mapped[float | None] = mapped_column(Float, nullable=True)
    atr_4h: Mapped[float | None] = mapped_column(Float, nullable=True)
    trend_4h: Mapped[str] = mapped_column(String(8), default="")
    trend_1h: Mapped[str] = mapped_column(String(8), default="")
    structure_15m: Mapped[str] = mapped_column(String(8), default="")
    market_regime: Mapped[str] = mapped_column(String(24), default="")
    taker_buy_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    entry: Mapped[float | None] = mapped_column(Float, nullable=True)
    sl: Mapped[float | None] = mapped_column(Float, nullable=True)
    tp1: Mapped[float | None] = mapped_column(Float, nullable=True)
    tp2: Mapped[float | None] = mapped_column(Float, nullable=True)
    rr: Mapped[float | None] = mapped_column(Float, nullable=True)
    rr_net: Mapped[float | None] = mapped_column(Float, nullable=True)
    r_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    order_type: Mapped[str] = mapped_column(String(8), default="")
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    signal_id: Mapped[str | None] = mapped_column(String(96), nullable=True, index=True)
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ChSignal(Base):
    """A qualified setup and its life. The ORIGINAL entry, stop, targets, direction, family and creation time
    never change after writing; a recomputation becomes a REVISION event. `executable` is a column so the
    answer is stored beside the levels, and it is always False."""

    __tablename__ = "ch_signals"

    id: Mapped[int] = mapped_column(primary_key=True)
    signal_id: Mapped[str] = mapped_column(String(96), unique=True, index=True)
    system: Mapped[str] = mapped_column(String(16), default="cryptohunter")
    executable: Mapped[bool] = mapped_column(Boolean, default=False)
    symbol: Mapped[str] = mapped_column(String(24), index=True)
    market: Mapped[str] = mapped_column(String(16), default="BINANCE_SPOT")
    family: Mapped[str] = mapped_column(String(32), index=True)
    direction: Mapped[str] = mapped_column(String(4))
    order_type: Mapped[str] = mapped_column(String(8), default="LIMIT")     # LIMIT | STOP
    utc_day: Mapped[date] = mapped_column(Date, index=True)
    session: Mapped[str] = mapped_column(String(16), default="")
    # NEW | ACTIVE | TRIGGERED | COMPLETED | INVALIDATED | UNFILLED | EXPIRED | AMBIGUOUS
    status: Mapped[str] = mapped_column(String(16), default="NEW", index=True)
    status_reason: Mapped[str] = mapped_column(String(240), default="")
    status_candle_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # entry state: WAITING_FOR_ENTRY | TRIGGERED | UNFILLED
    entry_state: Mapped[str] = mapped_column(String(24), default="WAITING_FOR_ENTRY", index=True)
    entry_state_reason: Mapped[str] = mapped_column(String(240), default="")
    triggered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)   # open of the candle that reached the entry
    fill_price: Mapped[float | None] = mapped_column(Float, nullable=True)                           # simulated
    first_run_id: Mapped[str] = mapped_column(String(48), default="")
    last_run_id: Mapped[str] = mapped_column(String(48), default="")
    qualified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))   # CLOSE time of the trigger 5m candle
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)      # end of the entry window
    max_hold_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)  # after entry: judged EXPIRED_MTM past this
    level: Mapped[float] = mapped_column(Float)                  # the structural level the plan hangs on
    invalidation: Mapped[float] = mapped_column(Float)           # a 5m CLOSE beyond this before entry = INVALIDATED
    entry: Mapped[float] = mapped_column(Float)
    sl: Mapped[float] = mapped_column(Float)
    tp1: Mapped[float] = mapped_column(Float)
    tp2: Mapped[float] = mapped_column(Float)
    rr: Mapped[float] = mapped_column(Float)
    rr_net: Mapped[float | None] = mapped_column(Float, nullable=True)
    r_value: Mapped[float] = mapped_column(Float)
    cost_r: Mapped[float | None] = mapped_column(Float, nullable=True)       # round-trip cost ESTIMATE in R
    tick_size: Mapped[float | None] = mapped_column(Float, nullable=True)
    price_at_qualify: Mapped[float] = mapped_column(Float)
    atr_1h: Mapped[float | None] = mapped_column(Float, nullable=True)
    atr_15m: Mapped[float | None] = mapped_column(Float, nullable=True)
    rvol_at_qualify: Mapped[float | None] = mapped_column(Float, nullable=True)
    spread_bps_at_qualify: Mapped[float | None] = mapped_column(Float, nullable=True)
    market_regime: Mapped[str] = mapped_column(String(24), default="")
    trend_4h: Mapped[str] = mapped_column(String(8), default="")
    trend_1h: Mapped[str] = mapped_column(String(8), default="")
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)
    revisions: Mapped[int] = mapped_column(Integer, default=0)
    tp1_reached: Mapped[bool] = mapped_column(Boolean, default=False)
    result_r: Mapped[float | None] = mapped_column(Float, nullable=True)
    data_source: Mapped[str] = mapped_column(String(64), default="")
    data_label: Mapped[str] = mapped_column(String(24), default="UNKNOWN")   # LIVE | SYNTHETIC | FIXTURE | UNKNOWN
    data_age_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    book_age_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    config_version: Mapped[str] = mapped_column(String(24), default="")
    universe_snapshot_id: Mapped[str] = mapped_column(String(40), default="")
    alert_eligible: Mapped[bool] = mapped_column(Boolean, default=False)
    alert_block_reason: Mapped[str] = mapped_column(String(160), default="")


class ChSignalEvent(Base):
    __tablename__ = "ch_signal_events"
    __table_args__ = (UniqueConstraint("signal_id", "seq", name="uq_ch_signal_event"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    signal_id: Mapped[str] = mapped_column(String(96), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    # NEW | ACTIVE | REVISION | TRIGGERED | TP1 | COMPLETED | INVALIDATED | UNFILLED | EXPIRED | AMBIGUOUS
    kind: Mapped[str] = mapped_column(String(16))
    detail: Mapped[str] = mapped_column(String(240), default="")
    levels: Mapped[dict] = mapped_column(JSON, default=dict)
    candle_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    run_id: Mapped[str] = mapped_column(String(48), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ChAlert(Base):
    """The outbox. One row per (signal_id, event_seq, recipient); the unique key IS the duplicate suppression."""

    __tablename__ = "ch_alerts"
    __table_args__ = (UniqueConstraint("signal_id", "event_seq", "recipient", name="uq_ch_alert"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    signal_id: Mapped[str] = mapped_column(String(96), index=True)
    event_seq: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(16))
    recipient: Mapped[str] = mapped_column(String(32), index=True)   # operator | user:<id>
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    channel: Mapped[str] = mapped_column(String(12), default="telegram")
    text: Mapped[str] = mapped_column(Text, default="")
    # PENDING | SENDING | SENT | FAILED | UNKNOWN | CAPPED | SUPPRESSED
    status: Mapped[str] = mapped_column(String(12), default="PENDING", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str] = mapped_column(String(240), default="")
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sending_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cap_day: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)     # UTC day
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class ChOutcome(Base):
    """What happened after — from closed 5m candles only, measured from the simulated fill."""

    __tablename__ = "ch_outcomes"

    id: Mapped[int] = mapped_column(primary_key=True)
    signal_id: Mapped[str] = mapped_column(String(96), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(12), default="pending", index=True)   # pending | partial | complete | no_data
    horizons: Mapped[dict] = mapped_column(JSON, default=dict)
    first_touch: Mapped[dict] = mapped_column(JSON, default=dict)
    mae_r: Mapped[float | None] = mapped_column(Float, nullable=True)
    mfe_r: Mapped[float | None] = mapped_column(Float, nullable=True)
    result_r: Mapped[float | None] = mapped_column(Float, nullable=True)
    result_kind: Mapped[str] = mapped_column(String(16), default="pending")
    candles_used: Mapped[int] = mapped_column(Integer, default=0)
    computed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ChProviderEvent(Base):
    """The pipe's ledger: a dead feed and a quiet market look the same in an empty table."""

    __tablename__ = "ch_provider_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    provider: Mapped[str] = mapped_column(String(24), default="")
    endpoint: Mapped[str] = mapped_column(String(120), default="")
    # HTTP_ERROR | RATE_LIMIT | BANNED | TIMEOUT | EMPTY | PARSE | CLOCK_SKEW | CLOCK_UNKNOWN | WITNESS_STALE
    # | GAP | DUPLICATE | INTEGRITY | WS_DISAGREE | BOOK_STALE | INVALID_SYMBOL
    kind: Mapped[str] = mapped_column(String(24), index=True)
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    detail: Mapped[str] = mapped_column(String(400), default="")
    run_id: Mapped[str] = mapped_column(String(48), default="")


class ChHeartbeat(Base):
    __tablename__ = "ch_heartbeats"

    id: Mapped[int] = mapped_column(primary_key=True)
    job: Mapped[str] = mapped_column(String(24), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="RUNNING")
    run_id: Mapped[str] = mapped_column(String(48), default="")
    counts: Mapped[dict] = mapped_column(JSON, default=dict)
    note: Mapped[str] = mapped_column(String(240), default="")


class ChSubscription(Base):
    """The single per-user opt-in for CRYPTO alerts — separate from Stock Hunter's row."""

    __tablename__ = "ch_subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    directions: Mapped[list] = mapped_column(JSON, default=lambda: ["BUY", "SELL"])
    families: Mapped[list] = mapped_column(JSON, default=list)
    min_score: Mapped[float] = mapped_column(Float, default=0.0)
    max_per_day: Mapped[int] = mapped_column(Integer, default=5)
    risk_budget_quote: Mapped[float | None] = mapped_column(Float, nullable=True)   # hypothetical, for the research size line
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ChControl(Base):
    """Operator switches (scanner paused, alerts paused) — written by admins with a reason, never by code."""

    __tablename__ = "ch_controls"

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    value: Mapped[str] = mapped_column(String(64), default="")
    reason: Mapped[str] = mapped_column(String(240), default="")
    actor: Mapped[str] = mapped_column(String(64), default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ChConfigVersion(Base):
    __tablename__ = "ch_config_versions"

    id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    loaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    validated_by_run: Mapped[str] = mapped_column(String(48), default="")
    note: Mapped[str] = mapped_column(String(240), default="")


class ChConfigChange(Base):
    """One row per key that moved between two loaded versions: timestamp, previous value, new value, reason, actor."""

    __tablename__ = "ch_config_changes"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    key: Mapped[str] = mapped_column(String(120))
    old_value: Mapped[str] = mapped_column(Text, default="")
    new_value: Mapped[str] = mapped_column(Text, default="")
    reason: Mapped[str] = mapped_column(String(240), default="")
    actor: Mapped[str] = mapped_column(String(64), default="")
    from_version: Mapped[str] = mapped_column(String(24), default="")
    to_version: Mapped[str] = mapped_column(String(24), default="")


class ChWatchlist(Base):
    """Long-term investment research watchlist — NOT the intraday scanner. One row per (user, asset)."""

    __tablename__ = "ch_watchlist"
    __table_args__ = (UniqueConstraint("user_id", "asset", name="uq_ch_watchlist"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    asset: Mapped[str] = mapped_column(String(16), index=True)        # base asset, e.g. BTC
    symbol: Mapped[str] = mapped_column(String(24), default="")        # the Binance spot pair used for prices
    horizon: Mapped[str] = mapped_column(String(16), default="LONG")   # SHORT_WATCH | MEDIUM | LONG
    verdict: Mapped[str] = mapped_column(String(24), default="FURTHER_RESEARCH")   # FURTHER_RESEARCH | WATCHLIST | NOT_RECOMMENDED_NOW
    review_every_days: Mapped[int] = mapped_column(Integer, default=30)
    next_review_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    current_seq: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ChThesisRevision(Base):
    """Append-only: the thesis text, evidence, risks and invalidation at each revision, with the reason it
    changed. The first revision is the original; nothing is ever overwritten."""

    __tablename__ = "ch_thesis_revisions"
    __table_args__ = (UniqueConstraint("watchlist_id", "seq", name="uq_ch_thesis_rev"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    watchlist_id: Mapped[int] = mapped_column(Integer, index=True)
    seq: Mapped[int] = mapped_column(Integer)
    thesis: Mapped[str] = mapped_column(Text, default="")
    evidence: Mapped[str] = mapped_column(Text, default="")
    risks: Mapped[str] = mapped_column(Text, default="")
    invalidation: Mapped[str] = mapped_column(Text, default="")
    horizon: Mapped[str] = mapped_column(String(16), default="LONG")
    verdict: Mapped[str] = mapped_column(String(24), default="FURTHER_RESEARCH")
    reason: Mapped[str] = mapped_column(String(240), default="")
    research: Mapped[dict] = mapped_column(JSON, default=dict)        # the computed research snapshot at that time
    actor: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ChBacktestRun(Base):
    """A closed-candle replay, labelled BACKTEST, never a forward observation and never an alert source."""

    __tablename__ = "ch_backtest_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(String(48), unique=True, index=True)
    kind: Mapped[str] = mapped_column(String(16), default="BACKTEST")       # BACKTEST | SYNTHETIC_TEST
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="RUNNING")
    reason: Mapped[str] = mapped_column(String(240), default="")
    config_version: Mapped[str] = mapped_column(String(24), default="")
    symbols: Mapped[list] = mapped_column(JSON, default=list)
    range_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    range_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    split: Mapped[dict] = mapped_column(JSON, default=dict)              # search / holdout bounds, holdout_spent
    assumptions: Mapped[dict] = mapped_column(JSON, default=dict)
    results: Mapped[dict] = mapped_column(JSON, default=dict)
    trades: Mapped[list] = mapped_column(JSON, default=list)             # first N trades, for inspection


# ── study evidence (v5.301) — his decision D4 of 25 Dec 2026: "Create the separate evidence tables needed to record study
# plans and their outcomes." Three NEW tables; no existing table gains a column. Written only by the cryptohunter service's
# guarded `studies` job. A study plan is paper: no row here is a signal, an alert, or anything an executor could read.
class ChStudyState(Base):
    """Where a study engine stands on one pair: when it first ran (plans exist only for bars that closed after that), the
    first bar of the continuous run it is reading, and the last closed bar it has processed."""

    __tablename__ = "ch_study_state"
    __table_args__ = (UniqueConstraint("study", "version", "symbol", "tf", name="uq_ch_study_state"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    study: Mapped[str] = mapped_column(String(24), index=True)
    version: Mapped[str] = mapped_column(String(32))
    symbol: Mapped[str] = mapped_column(String(24), index=True)
    market: Mapped[str] = mapped_column(String(16), default="BINANCE_SPOT")
    tf: Mapped[str] = mapped_column(String(4))
    first_run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    segment_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))        # open time of the run's first bar
    processed_through: Mapped[datetime] = mapped_column(DateTime(timezone=True))    # open time of the last bar processed
    seeded_bars: Mapped[int] = mapped_column(Integer, default=0)
    seeded_pivots: Mapped[int] = mapped_column(Integer, default=0)
    segments: Mapped[int] = mapped_column(Integer, default=1)                       # continuous runs seen (a hole starts a new one)
    data_source: Mapped[str] = mapped_column(String(32), default="")
    note: Mapped[str] = mapped_column(String(240), default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ChStudyPivot(Base):
    """The study's LOG, INSERT-ONLY: a pivot as it was confirmed (kind H / L), or a structure break (kind E). A stored row is
    never updated and never deleted by the service — a pivot that a later, more extreme one replaces ON THE LINE stays here.
    `seeded` = computed from stored history at the engine's first run on the pair, not seen live."""

    __tablename__ = "ch_study_pivots"
    __table_args__ = (UniqueConstraint("study", "version", "symbol", "tf", "pivot_time", "kind", name="uq_ch_study_pivot"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    study: Mapped[str] = mapped_column(String(24), index=True)
    version: Mapped[str] = mapped_column(String(32))
    symbol: Mapped[str] = mapped_column(String(24), index=True)
    market: Mapped[str] = mapped_column(String(16), default="BINANCE_SPOT")
    tf: Mapped[str] = mapped_column(String(4))
    segment_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    pivot_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)   # open time of the pivot's bar (E: of the breaking bar)
    kind: Mapped[str] = mapped_column(String(1))                                        # H | L | E
    price: Mapped[float] = mapped_column(Float)                                         # the pivot's price (E: the broken swing's)
    confirmed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)  # CLOSE time of the confirming bar
    label: Mapped[str] = mapped_column(String(4), default="")                           # H L HH LH HL LL (E: UP | DOWN)
    event: Mapped[str] = mapped_column(String(8), default="")                           # '' (E: BOS | CHoCH)
    ref_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)   # E: the broken swing's pivot_time
    ref_kind: Mapped[str] = mapped_column(String(1), default="")                        # E: H | L
    atr: Mapped[float | None] = mapped_column(Float, nullable=True)                     # the study's ATR at the confirming bar
    n_before: Mapped[int] = mapped_column(Integer, default=0)                           # pivots of this run confirmed before it
    bar_index: Mapped[int] = mapped_column(Integer, default=0)                          # the confirming bar's place in its run
    seeded: Mapped[bool] = mapped_column(Boolean, default=False)
    data_source: Mapped[str] = mapped_column(String(32), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ChStudyPlan(Base):
    """A study's PAPER plan and its life, judged on stored closed candles only. `executable` is False on every row and
    nothing reads this table to place, size or route anything. `research_verdict` is what the offline test said of this
    study on this pair, written on the plan so that a card can never be read without it."""

    __tablename__ = "ch_study_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[str] = mapped_column(String(96), unique=True, index=True)
    study: Mapped[str] = mapped_column(String(24), index=True)
    version: Mapped[str] = mapped_column(String(32))
    variant: Mapped[dict] = mapped_column(JSON, default=dict)
    symbol: Mapped[str] = mapped_column(String(24), index=True)
    market: Mapped[str] = mapped_column(String(16), default="BINANCE_SPOT")
    tf: Mapped[str] = mapped_column(String(4))
    direction: Mapped[str] = mapped_column(String(4))                       # BUY | SELL
    order_type: Mapped[str] = mapped_column(String(8), default="LIMIT")
    entry: Mapped[float] = mapped_column(Float)
    sl: Mapped[float] = mapped_column(Float)
    tp1: Mapped[float] = mapped_column(Float)
    tp2: Mapped[float] = mapped_column(Float)
    zone_low: Mapped[float | None] = mapped_column(Float, nullable=True)
    zone_high: Mapped[float | None] = mapped_column(Float, nullable=True)
    r_value: Mapped[float] = mapped_column(Float)                           # |entry − SL|
    pivot_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))   # the HH / LL the plan follows
    start_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)   # the HL / LH its leg started at
    created_at_bar: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)         # CLOSE of the confirming bar
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))   # end of the horizon, for entry and result together
    status: Mapped[str] = mapped_column(String(24), default="WAITING_FOR_ENTRY", index=True)
    status_reason: Mapped[str] = mapped_column(String(240), default="")
    exit_kind: Mapped[str] = mapped_column(String(20), default="")          # TP2 SL EXPIRED_MTM UNFILLED INVALIDATED ENTRY_BAR STOP_AND_TARGET BREAK
    entry_hit_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)   # CLOSE of the 5m candle that showed it
    tp1_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fill_price: Mapped[float | None] = mapped_column(Float, nullable=True)                           # simulated
    result_r: Mapped[float | None] = mapped_column(Float, nullable=True)                             # gross, in R
    cost_r: Mapped[float | None] = mapped_column(Float, nullable=True)                               # round-trip ESTIMATE in R
    cost_kind: Mapped[str] = mapped_column(String(12), default="UNKNOWN")                            # ESTIMATE | UNKNOWN
    cost: Mapped[dict] = mapped_column(JSON, default=dict)
    net_r: Mapped[float | None] = mapped_column(Float, nullable=True)
    research_verdict: Mapped[str] = mapped_column(Text, default="")
    executable: Mapped[bool] = mapped_column(Boolean, default=False)
    data_source: Mapped[str] = mapped_column(String(32), default="")
    recorded_late_min: Mapped[float] = mapped_column(Float, default=0.0)    # minutes between the bar's close and the row being written
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


def _study_log_no_update(mapper, connection, target):   # noqa: ARG001
    from sqlalchemy.orm import object_session

    sess = object_session(target)
    if sess is None or sess.is_modified(target, include_collections=False):
        raise RuntimeError("ch_study_pivots is INSERT-ONLY: a stored pivot is never updated (never repainted)")


def _study_log_no_delete(mapper, connection, target):   # noqa: ARG001
    raise RuntimeError("ch_study_pivots is INSERT-ONLY: a stored pivot is never deleted")


from sqlalchemy import event as _sa_event  # noqa: E402

_sa_event.listen(ChStudyPivot, "before_update", _study_log_no_update)
_sa_event.listen(ChStudyPivot, "before_delete", _study_log_no_delete)
