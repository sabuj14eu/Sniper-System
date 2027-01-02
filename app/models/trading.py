from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Index, text, JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy import event as _sa_event
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.user import utcnow

DEFAULT_SYMBOLS = [
    "GOLD", "SILVER", "US100", "US30", "NAS100",
    "EURUSD", "GBPUSD", "USDJPY", "BTC", "ETH", "LINK", "OIL",
]


class MT5Account(Base):
    __tablename__ = "mt5_accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    account_name: Mapped[str] = mapped_column(String(120), default="")
    broker: Mapped[str] = mapped_column(String(120))
    server: Mapped[str] = mapped_column(String(120))
    login: Mapped[str] = mapped_column(String(32))
    # Investor (read-only) password recommended; encrypted at rest either way.
    password_enc: Mapped[str] = mapped_column(String(500), default="")
    password_kind: Mapped[str] = mapped_column(String(16), default="investor")  # investor|trading
    status: Mapped[str] = mapped_column(String(16), default="inactive")  # active|inactive|error
    is_master: Mapped[bool] = mapped_column(Boolean, default=False)

    balance: Mapped[float] = mapped_column(Float, default=0.0)
    equity: Mapped[float] = mapped_column(Float, default=0.0)
    free_margin: Mapped[float] = mapped_column(Float, default=0.0)
    floating_pnl: Mapped[float] = mapped_column(Float, default=0.0)
    # v5.213 (the Terminal's change B, approved by Shyam 2026-11-21) — three
    # values the reporter reads off `mt5.account_info()` and, from reporter
    # 1.12.0, sends. NULL means "never reported", and a reader shows NOT
    # AVAILABLE: nothing here is derived (used margin is NOT equity minus
    # free margin) and DEMO / LIVE comes only from the broker's own
    # trade_mode (0 demo, 1 contest, 2 real).
    # MIGRATION: ALTER TABLE mt5_accounts ADD COLUMN IF NOT EXISTS used_margin DOUBLE PRECISION;
    #            ALTER TABLE mt5_accounts ADD COLUMN IF NOT EXISTS margin_level DOUBLE PRECISION;
    #            ALTER TABLE mt5_accounts ADD COLUMN IF NOT EXISTS trade_mode INTEGER;
    used_margin: Mapped[float | None] = mapped_column(Float, nullable=True)
    margin_level: Mapped[float | None] = mapped_column(Float, nullable=True)
    trade_mode: Mapped[int | None] = mapped_column(Integer, nullable=True)
    currency: Mapped[str] = mapped_column(String(8), default="USD")
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Sweeper flag: one bot-offline notification per outage, not one per minute.
    offline_notified: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user = relationship("User", back_populates="mt5_accounts")
    trades = relationship("Trade", back_populates="account", cascade="all, delete-orphan")

    @property
    def is_online(self) -> bool:
        """Iron Rule 5: online means a *fresh heartbeat*, never a 200 response."""
        if not self.last_heartbeat_at:
            return False
        ts = self.last_heartbeat_at
        if ts.tzinfo is None:
            from datetime import timezone as _tz
            ts = ts.replace(tzinfo=_tz.utc)
        return (utcnow() - ts).total_seconds() < 300


class Signal(Base):
    """Read-only mirror of brain decisions. APPEND-ONLY payload contract:
    raw_payload keeps every field the brain sent, verbatim."""

    __tablename__ = "signals"

    id: Mapped[int] = mapped_column(primary_key=True)
    signal_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    system: Mapped[str] = mapped_column(String(16), default="v18")  # v18|v7
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    tf: Mapped[str] = mapped_column(String(16), default="")
    direction: Mapped[str] = mapped_column(String(8))  # BUY|SELL
    entry: Mapped[float | None] = mapped_column(Float, nullable=True)
    sl: Mapped[float | None] = mapped_column(Float, nullable=True)
    tp1: Mapped[float | None] = mapped_column(Float, nullable=True)
    tp2: Mapped[float | None] = mapped_column(Float, nullable=True)
    rr: Mapped[float | None] = mapped_column(Float, nullable=True)
    grade: Mapped[str] = mapped_column(String(8), default="")
    ai_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    council_votes: Mapped[dict] = mapped_column(JSON, default=dict)  # {"approve": 6, "total": 6, "members": {...}}
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    # pending|approved|rejected|cancelled|executed
    reason: Mapped[str] = mapped_column(Text, default="")
    market_structure: Mapped[str] = mapped_column(Text, default="")
    screenshot_url: Mapped[str] = mapped_column(String(500), default="")
    outcome: Mapped[str] = mapped_column(String(16), default="")  # win|loss|be|open|
    raw_payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    # v5.00 (PLAT-MIRROR-1) — when the SENSOR fired, as forwarded by the
    # mirror. created_at stays when the platform heard it; the two are
    # different facts and neither is allowed to stand in for the other.
    fired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    @property
    def pine_system(self) -> str:
        """v4.12: which Pine system a v7 verdict was passing judgement ON.

        The bot box caught a real trap here: `normalize_system` collapses
        anything containing "18" onto the v18 lane, so a v7 verdict that
        labelled itself with the Pine system name ("BSv18ULTIMATE") would
        have been filed as a v18 decision and quietly corrupted the
        head-to-head. v7 now sends `system:"v7"` and carries the Pine name
        separately. Read from the verbatim payload — no schema change."""
        return str((self.raw_payload or {}).get("pine_system") or "")

    @property
    def rr_in_grade(self) -> bool | None:
        """v4.9 (bot box): did THIS family's grade consult R:R at all?

        SMART_SCALP grades through a `v4_rr` veto, so its A means R:R was
        checked. PULLBACK and SESSION_CALL grade on HTF alignment only —
        their A says nothing about reward-to-risk, which is why a grade-A
        plan can arrive at 1:0.85. Read from the verbatim payload (Iron
        Rule 2 — no schema change needed); None means the sender did not
        state it, and UNKNOWN is never rendered as `true`."""
        v = (self.raw_payload or {}).get("rr_in_grade")
        return v if isinstance(v, bool) else None


class SignalEvent(Base):
    """AI Decision Replay: append-only timeline of everything that happened to
    a signal — original alert, council decision, executions, notifications."""

    __tablename__ = "signal_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    signal_id: Mapped[int] = mapped_column(ForeignKey("signals.id"), index=True)
    stage: Mapped[str] = mapped_column(String(32))
    # alert_received|council_decision|status_change|mt5_execution|outcome|
    # telegram_sent|telegram_partial|telegram_failed|telegram_skipped (v5.239: what Telegram answered)
    detail: Mapped[str] = mapped_column(Text, default="")
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class DecisionEvent(Base):
    """Normalized decision stream from BOTH systems (v18 council + v7 gates),
    including rejections and blocks — so the platform can answer "why didn't
    Brother Bot trade here?". Raw payloads are preserved verbatim; the
    normalized columns exist purely for querying (append-only contract)."""

    __tablename__ = "decision_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    system: Mapped[str] = mapped_column(String(16), index=True)  # v18|v7
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    tf: Mapped[str] = mapped_column(String(16), default="")
    direction: Mapped[str] = mapped_column(String(8), default="")
    status: Mapped[str] = mapped_column(String(24), index=True)
    # accepted|executed|rejected|blocked|filtered|skipped|paused|ignored|approved|cancelled
    reason: Mapped[str] = mapped_column(Text, default="")
    session: Mapped[str] = mapped_column(String(24), default="")
    regime: Mapped[str] = mapped_column(String(24), default="")
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    gates: Mapped[dict] = mapped_column(JSON, default=dict)   # per-gate votes/breakdown
    signal_ref: Mapped[str] = mapped_column(String(64), default="", index=True)
    raw_payload: Mapped[dict] = mapped_column(JSON, default=dict)
    event_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class Candle(Base):
    """Historical market data, ingested from real feeds only (MT5 reporter or
    the brain). The chart layer renders nothing unless rows exist here."""

    __tablename__ = "candles"
    __table_args__ = (UniqueConstraint("symbol", "tf", "ts", name="uq_candle"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    tf: Mapped[str] = mapped_column(String(8), index=True)  # 1m|5m|15m|30m|1h|4h|1d
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    open: Mapped[float] = mapped_column(Float)
    high: Mapped[float] = mapped_column(Float)
    low: Mapped[float] = mapped_column(Float)
    close: Mapped[float] = mapped_column(Float)
    volume: Mapped[float] = mapped_column(Float, default=0.0)
    spread: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Data provenance: broker feeds are never silently merged — canonical
    # symbol is shared, but each row remembers where it came from.
    source: Mapped[str] = mapped_column(String(64), default="")


class Strategy(Base):
    """Research artifact: entry conditions + exits. NOT deployable to
    execution from the platform — the brain/harness is the only live path."""

    __tablename__ = "strategies"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    version: Mapped[int] = mapped_column(Integer, default=1)
    hash: Mapped[str] = mapped_column(String(16), default="", index=True)
    symbol: Mapped[str] = mapped_column(String(32))
    tf: Mapped[str] = mapped_column(String(8), default="15m")
    conditions: Mapped[list] = mapped_column(JSON, default=list)
    direction: Mapped[str] = mapped_column(String(8), default="auto")  # auto|long|short
    sl_atr: Mapped[float] = mapped_column(Float, default=1.5)
    tp_atr: Mapped[float] = mapped_column(Float, default=2.0)
    risk_pct: Mapped[float] = mapped_column(Float, default=1.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class BacktestRun(Base):
    __tablename__ = "backtest_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    strategy_id: Mapped[int | None] = mapped_column(ForeignKey("strategies.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(160))
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    tf: Mapped[str] = mapped_column(String(8))
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    result: Mapped[dict] = mapped_column(JSON, default=dict)       # backtest stats
    walkforward: Mapped[dict] = mapped_column(JSON, default=dict)  # segment stability
    montecarlo: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class SavedScan(Base):
    __tablename__ = "saved_scans"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    conditions: Mapped[list] = mapped_column(JSON, default=list)
    tf: Mapped[str] = mapped_column(String(8), default="15m")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ScanObservation(Base):
    """Research dataset: every scan MATCH is recorded so we can later ask
    'what happened after the scanner found it?'. Observations only — the
    scanner never executes (constitutional rule, same as the Radar)."""

    __tablename__ = "scan_observations"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    scan_name: Mapped[str] = mapped_column(String(120), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    tf: Mapped[str] = mapped_column(String(8), default="15m")
    zone: Mapped[str] = mapped_column(String(16), default="")
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    # Forward outcomes, computed AFTER the fact from closed candles only:
    # {"baseline": px, "15m": {"pct", "fav", "r", "price"}, "1h": ..., ...}.
    # Research evidence, never an execution signal.
    outcomes: Mapped[dict] = mapped_column(JSON, default=dict)
    outcome_status: Mapped[str] = mapped_column(String(12), default="pending", index=True)
    # pending | partial | complete | no_data
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class Experiment(Base):
    """Strategy Factory experiment: ONE predefined variant family tested
    against ONE dataset's SEARCH SLICE (first 80%). The most recent 20% is
    the FINAL HOLDOUT — never touched during search, spent exactly once to
    confirm (or kill) the champion. Primary objective per the constitution:
    find statistically robust, reproducible out-of-sample edges, with
    NO ROBUST STRATEGY as a first-class outcome."""

    __tablename__ = "experiments"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    family: Mapped[str] = mapped_column(String(32))  # sessions|exits|scan_seed
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    tf: Mapped[str] = mapped_column(String(8), default="15m")
    base_conditions: Mapped[list] = mapped_column(JSON, default=list)
    base_params: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(16), default="done")  # running|done|failed
    variants: Mapped[list] = mapped_column(JSON, default=list)   # full matrix rows
    verdict: Mapped[str] = mapped_column(String(32), default="")  # CHAMPION|NO ROBUST STRATEGY
    champion: Mapped[dict] = mapped_column(JSON, default=dict)
    holdout: Mapped[dict] = mapped_column(JSON, default=dict)    # {"used": bool, ...} one shot
    crossmarket: Mapped[dict] = mapped_column(JSON, default=dict)
    ablation: Mapped[dict] = mapped_column(JSON, default=dict)
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)   # scanner forward-return seed
    dataset: Mapped[dict] = mapped_column(JSON, default=dict)    # counts, range, engine version
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class ResearchBrief(Base):
    """Nightly automated research run — the morning answer to "did the
    machine find anything?". NO NEW ROBUST STRATEGY is the expected,
    honest, most common verdict. Candidates are RESEARCH CANDIDATES only:
    holdout confirmation stays a manual one-shot; nothing auto-promotes,
    nothing touches v18/v7."""

    __tablename__ = "research_briefs"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_date: Mapped[str] = mapped_column(String(10), index=True)  # YYYY-MM-DD
    summary: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class MLModel(Base):
    """Model Lab registry. Research artifacts ONLY — a model here can never
    emit a signal, reach an executor, or gate a trade (no such path exists).
    Every row is reproducible: dataset fingerprint + seeded training."""

    __tablename__ = "ml_models"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    tf: Mapped[str] = mapped_column(String(8), default="15m")
    horizon_bars: Mapped[int] = mapped_column(Integer, default=8)
    dataset_fingerprint: Mapped[str] = mapped_column(String(64), default="")
    features: Mapped[list] = mapped_column(JSON, default=list)
    weights: Mapped[dict] = mapped_column(JSON, default=dict)
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)    # train/val/test + calibration
    drift: Mapped[dict] = mapped_column(JSON, default=dict)
    engine_version: Mapped[str] = mapped_column(String(16), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class HoldoutSpend(Base):
    """v5.27 (PLAT-HOLDOUT-1) — THE ONE SHOT, AS A ROW.

    QUANT LAB LAW: the newest slice is the FINAL HOLDOUT, spent exactly
    once per experiment and never re-armed. Before this table the Model
    Lab evaluated its test slice on EVERY training run, so a retrain was
    a free second look — the breach the bot session's audit named (#7).

    An EXPERIMENT is a hypothesis: (symbol, tf, horizon, engine version,
    feature set). The dataset's date range is deliberately NOT part of
    the key — if it were, every day's new bars would re-arm the holdout,
    which is the loophole this row exists to close. UNIQUE on the key
    makes a second spend impossible at the database, not by convention.
    """

    __tablename__ = "holdout_spends"

    id: Mapped[int] = mapped_column(primary_key=True)
    experiment_key: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    model_id: Mapped[int | None] = mapped_column(ForeignKey("ml_models.id"), nullable=True, index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    tf: Mapped[str] = mapped_column(String(8), default="15m")
    horizon_bars: Mapped[int] = mapped_column(Integer, default=8)
    engine_version: Mapped[str] = mapped_column(String(16), default="")
    features_hash: Mapped[str] = mapped_column(String(16), default="")
    actor: Mapped[str] = mapped_column(String(64), default="")
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    spent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class BrainArtifact(Base):
    """Research artifacts pushed by the brain: scorecards, edge reports,
    backtest results, weekly reports. Stored verbatim, displayed read-only."""

    __tablename__ = "brain_artifacts"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(32), index=True)  # scorecard|edge_report|backtest|weekly_report|other
    title: Mapped[str] = mapped_column(String(255), default="")
    system: Mapped[str] = mapped_column(String(16), default="")
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class Trade(Base):
    __tablename__ = "trades"
    # v5.23 — ONE ROW PER BROKER TICKET. Measured by the bot side: rows
    # 155 and 156 were the same (user 4, account 3, ticket 1900277473),
    # created 70 ms apart by two reporter processes, because the
    # heartbeat's read-then-insert had no uniqueness to collide with.
    # The close from history updated 155; 156 stayed "open" for two days
    # and the desk managed a ghost. PARTIAL on purpose: journal and
    # manual rows carry ticket "" and must not collide with each other.
    # MIGRATION: run scripts/dedupe_trade_twins.py --apply FIRST, then
    # CREATE UNIQUE INDEX uq_trade_ticket ON trades (user_id, account_id,
    # ticket) WHERE ticket <> ''  (create_all does not add indexes to an
    # existing table).
    __table_args__ = (
        Index("uq_trade_ticket", "user_id", "account_id", "ticket", unique=True,
              postgresql_where=text("ticket <> ''"),
              sqlite_where=text("ticket <> ''")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    account_id: Mapped[int | None] = mapped_column(ForeignKey("mt5_accounts.id"), nullable=True, index=True)
    signal_id: Mapped[int | None] = mapped_column(ForeignKey("signals.id"), nullable=True)
    ticket: Mapped[str] = mapped_column(String(32), default="")
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    direction: Mapped[str] = mapped_column(String(8))  # BUY|SELL
    lots: Mapped[float] = mapped_column(Float, default=0.01)
    entry_price: Mapped[float] = mapped_column(Float, default=0.0)
    exit_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    sl: Mapped[float | None] = mapped_column(Float, nullable=True)
    tp: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="open", index=True)  # open|pending|closed|cancelled
    profit: Mapped[float] = mapped_column(Float, default=0.0)
    commission: Mapped[float] = mapped_column(Float, default=0.0)
    swap: Mapped[float] = mapped_column(Float, default=0.0)
    rr: Mapped[float | None] = mapped_column(Float, nullable=True)
    session: Mapped[str] = mapped_column(String(16), default="")  # asia|london|newyork|weekend
    open_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    close_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # v5.37 — "when was this row last touched", unanswerable through the
    # whole v5.23 twin investigation. Set on every heartbeat write.
    # MIGRATION: ALTER TABLE trades ADD COLUMN updated_at TIMESTAMPTZ;
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Journal fields
    notes: Mapped[str] = mapped_column(Text, default="")
    emotion: Mapped[str] = mapped_column(String(32), default="")
    screenshot_url: Mapped[str] = mapped_column(String(500), default="")
    # v5.34 (attribution-v1) — the broker position COMMENT, verbatim, as
    # the reporter read it off MT5 ("BS_<md5-8>" on v7 positions). It is
    # the key that joins a reporter row to v7's own slot → signal_id.
    # SET when a report carries one, never cleared. MIGRATION:
    # ALTER TABLE trades ADD COLUMN comment VARCHAR(64) DEFAULT '';
    comment: Mapped[str] = mapped_column(String(64), default="")

    account = relationship("MT5Account", back_populates="trades")

    @property
    def duration_minutes(self) -> int | None:
        if self.close_time and self.open_time:
            return int((self.close_time - self.open_time).total_seconds() // 60)
        return None

    @property
    def net_profit(self) -> float:
        return round(self.profit + self.commission + self.swap, 2)


class BotSettings(Base):
    """Per-bot settings: each user configures v18 and v7 separately —
    'Bot Settings' is meaningless without saying WHICH bot."""

    __tablename__ = "bot_settings"
    __table_args__ = (UniqueConstraint("user_id", "bot", name="uq_bot_settings_user_bot"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    bot: Mapped[str] = mapped_column(String(8), default="v18")  # v18|v7
    trading_mode: Mapped[str] = mapped_column(String(16), default="demo")  # demo|live|paper
    risk_level: Mapped[str] = mapped_column(String(16), default="low")  # low|medium|high|custom
    lot_size: Mapped[float] = mapped_column(Float, default=0.01)
    max_trades: Mapped[int] = mapped_column(Integer, default=5)
    max_daily_loss: Mapped[float] = mapped_column(Float, default=3.0)  # percent
    max_daily_profit: Mapped[float] = mapped_column(Float, default=0.0)  # 0 = unlimited
    max_drawdown: Mapped[float] = mapped_column(Float, default=10.0)
    max_open_positions: Mapped[int] = mapped_column(Integer, default=3)
    sessions: Mapped[dict] = mapped_column(JSON, default=lambda: {"asia": True, "london": True, "newyork": True, "weekend_crypto": False})
    news_filter: Mapped[bool] = mapped_column(Boolean, default=True)
    spread_filter: Mapped[bool] = mapped_column(Boolean, default=True)
    max_slippage: Mapped[float] = mapped_column(Float, default=2.0)
    auto_close_friday: Mapped[bool] = mapped_column(Boolean, default=True)
    trailing_stop: Mapped[bool] = mapped_column(Boolean, default=False)
    break_even: Mapped[bool] = mapped_column(Boolean, default=True)
    partial_close: Mapped[bool] = mapped_column(Boolean, default=True)


class SymbolSetting(Base):
    __tablename__ = "symbol_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    symbol: Mapped[str] = mapped_column(String(32))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    is_custom: Mapped[bool] = mapped_column(Boolean, default=False)


class RiskLimits(Base):
    """Iron Rule 3: changes here are always audited; emergency stop is one click."""

    __tablename__ = "risk_limits"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    daily_loss_limit: Mapped[float] = mapped_column(Float, default=3.0)
    weekly_loss_limit: Mapped[float] = mapped_column(Float, default=6.0)
    monthly_loss_limit: Mapped[float] = mapped_column(Float, default=10.0)
    max_consecutive_losses: Mapped[int] = mapped_column(Integer, default=4)
    max_exposure: Mapped[float] = mapped_column(Float, default=10.0)  # percent of equity
    max_lots: Mapped[float] = mapped_column(Float, default=1.0)
    emergency_stop: Mapped[bool] = mapped_column(Boolean, default=False)
    emergency_stop_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CopierLink(Base):
    __tablename__ = "copier_links"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    master_account_id: Mapped[int] = mapped_column(ForeignKey("mt5_accounts.id"))
    slave_account_id: Mapped[int] = mapped_column(ForeignKey("mt5_accounts.id"))
    copy_ratio: Mapped[float] = mapped_column(Float, default=1.0)
    reverse_copy: Mapped[bool] = mapped_column(Boolean, default=False)
    risk_multiplier: Mapped[float] = mapped_column(Float, default=1.0)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class VPSStatus(Base):
    __tablename__ = "vps_status"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    cpu_pct: Mapped[float] = mapped_column(Float, default=0.0)
    ram_pct: Mapped[float] = mapped_column(Float, default=0.0)
    disk_pct: Mapped[float] = mapped_column(Float, default=0.0)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    internet_ok: Mapped[bool] = mapped_column(Boolean, default=False)
    ea_running: Mapped[bool] = mapped_column(Boolean, default=False)
    mt5_running: Mapped[bool] = mapped_column(Boolean, default=False)
    # Executor monitor extras
    mt5_version: Mapped[str] = mapped_column(String(32), default="")
    ea_version: Mapped[str] = mapped_column(String(32), default="")
    trade_latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    queue_length: Mapped[int] = mapped_column(Integer, default=0)
    symbols_synced: Mapped[bool] = mapped_column(Boolean, default=False)
    auto_reconnect: Mapped[bool] = mapped_column(Boolean, default=True)
    last_order_ok_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_order_fail_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_order_fail_reason: Mapped[str] = mapped_column(String(255), default="")
    # v5.00 — BUILD IDENTITY (observability work order #1). Each service
    # reports the commit it is RUNNING, read once at start. This is the
    # only honest answer to "is production the code we think it is" — a
    # repo HEAD proves what was pushed, never what is executing.
    # APPEND-ONLY: absent stays absent, and an absent commit is UNKNOWN,
    # never "matching".
    git_commit: Mapped[str] = mapped_column(String(64), default="")
    service_version: Mapped[str] = mapped_column(String(32), default="")
    # v5.07 — the DIGEST OF THE BYTES ACTUALLY RUNNING. A commit string is
    # a LABEL: it says what someone believes was deployed. A sha256 of the
    # file on disk is a MEASUREMENT, and it is the only one of the two that
    # can be checked against anything.
    file_sha256: Mapped[str] = mapped_column(String(64), default="")
    # v5.00 (#2/B6) — today's realised P&L percent, so the watchdog's
    # daily-loss alert has a number to fire on. None = not reported.
    pnl_pct_today: Mapped[float | None] = mapped_column(Float, nullable=True)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SpreadSample(Base):
    """v5.29 (A5) — SPREAD HISTORY, one row per sample.

    `market_bias.spread` holds only the NEWEST sample, so "0.02 in the
    regular session" and "0.02 overnight" could never be shown side by
    side — v5.09 labelled the one reading that existed with its tier and
    said the rest needed a schema. This is that schema. Append-only;
    UNIQUE on (symbol, spread_at) so a re-posted sample is one row. The
    tier (single stocks) and the session (everything else) are stamped
    AT THE SAMPLE MOMENT, from `spread_at`, never from the post time.
    """

    __tablename__ = "spread_samples"
    __table_args__ = (
        Index("uq_spread_sample", "symbol", "spread_at", unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    spread: Mapped[float] = mapped_column(Float)
    spread_points: Mapped[float | None] = mapped_column(Float, nullable=True)
    spread_source: Mapped[str] = mapped_column(String(32), default="")
    spread_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    tier: Mapped[str] = mapped_column(String(16), default="NOT_APPLICABLE")
    session: Mapped[str] = mapped_column(String(12), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SignalAttribution(Base):
    """v5.34 (attribution-v1, BOT-ATTRIB-1) — the MAPPING the bot side ships,
    append-only, so a reporter row can be joined to the decision that
    caused it without anyone guessing from symbol and direction.

    Two sources, two keys:
      v7_comment  — v7's heartbeat lists every open slot with `signal_id`
                    and `comment` (the BS_<md5-8> string on the MT5
                    position). key = comment.
      v18_ticket  — the brain's decision mirror carries `ticket` and
                    `executor_account` from the executor's reply. key =
                    "<executor_account>:<ticket>".
    UNIQUE on (source, key): a key that arrives with a DIFFERENT signal_id
    later is a conflict, recorded as an event, never an overwrite.
    """

    __tablename__ = "signal_attributions"
    __table_args__ = (Index("uq_signal_attribution", "source", "key", unique=True),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(16), index=True)
    key: Mapped[str] = mapped_column(String(96), index=True)
    signal_id: Mapped[str] = mapped_column(String(64), index=True)
    account_login: Mapped[str] = mapped_column(String(32), default="")
    seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class VPSIdentityJournal(Base):
    """v5.28 (B9) — APPEND-ONLY journal of WHO is writing a VPS row.

    `vps_status` is one mutable row per user, overwritten every beat. Two
    reporters posting to the same row (the v5.23 twins were five of them)
    look, from that row, like ONE reporter whose version keeps changing —
    and "keeps changing" is unmeasurable from a row that only holds the
    last value. The bot side asked (B9) for "identity flapping" to be
    named as a fault of its own; the platform refused to infer it from a
    single mutable row, and this table is the measurement instead.

    One row per CHANGE of identity per user (service_version, ea_version,
    git_commit, file_sha256, mt5_version), never one per beat. A→B is a
    deploy. A→B→A inside a window is two writers, one row. Rows are
    never updated or deleted.
    """

    __tablename__ = "vps_identity_journal"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    service_version: Mapped[str] = mapped_column(String(32), default="")
    ea_version: Mapped[str] = mapped_column(String(32), default="")
    git_commit: Mapped[str] = mapped_column(String(64), default="")
    file_sha256: Mapped[str] = mapped_column(String(64), default="")
    mt5_version: Mapped[str] = mapped_column(String(32), default="")
    seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    @property
    def identity(self) -> tuple:
        return (self.service_version, self.ea_version, self.git_commit,
                self.file_sha256, self.mt5_version)

    @property
    def label(self) -> str:
        """The shortest honest name for this identity."""
        v = self.service_version or self.ea_version or "unversioned"
        tail = (self.file_sha256[:8] if self.file_sha256 else
                self.git_commit[:8] if self.git_commit else "no digest")
        return f"{v} ({tail})"


class MarketBias(Base):
    __tablename__ = "market_bias"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    trend: Mapped[str] = mapped_column(String(16), default="neutral")  # bullish|bearish|neutral
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    council_decision: Mapped[str] = mapped_column(String(120), default="")
    risk_level: Mapped[str] = mapped_column(String(16), default="medium")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # v3.11: the brain's market engine recomputes trend from closed-bar UTC
    # candles and ships its own strength + provenance. The council verdict
    # rides in the same row but keeps its OWN timestamp — a freshly computed
    # trend must never make a 6-day-old veto look new.
    trend_strength: Mapped[float | None] = mapped_column(Float, nullable=True)
    council_as_of: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source: Mapped[str] = mapped_column(String(32), default="")
    # v4.8: SPREAD AT DECISION TIME — the last open field of the Phase-1
    # dataset (docs/V7_SELF_DEPENDENCE_PLAN.md §3). Sampled bot-side from
    # the live MT5 tick and shipped on the bias heartbeat. It carries its
    # OWN timestamp because a spread is only meaningful for minutes: an
    # old one is UNKNOWN, never reused (Freshness Law).
    spread: Mapped[float | None] = mapped_column(Float, nullable=True)
    spread_points: Mapped[float | None] = mapped_column(Float, nullable=True)
    spread_source: Mapped[str] = mapped_column(String(32), default="")
    spread_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class EconomicEvent(Base):
    __tablename__ = "economic_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    impact: Mapped[str] = mapped_column(String(16), default="medium")  # low|medium|high
    currency: Mapped[str] = mapped_column(String(8), default="USD")
    affected_symbols: Mapped[list] = mapped_column(JSON, default=list)
    # P0.1 provenance: WHY these symbols — "from feed" or the deterministic
    # rule that derived them (services/news_map.py). Auditable, never guessed.
    mapping_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # v2.9 economic result fields (feed-provided; actual arrives via the
    # hourly re-post after release). Missing stays NULL = UNKNOWN.
    expected: Mapped[str | None] = mapped_column(String(32), nullable=True)
    previous: Mapped[str | None] = mapped_column(String(32), nullable=True)
    actual: Mapped[str | None] = mapped_column(String(32), nullable=True)
    event_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class DecisionRecord(Base):
    """P2 AI Comparison Lab — one blind experiment round for one asset.

    IMMUTABLE by contract: context/bot/ai JSON snapshots are written once
    at creation and never edited (no code path updates them; tests enforce
    it). Only the outcome fields fill in later, from fixed deterministic
    rules over stored candles — history is never rewritten when the
    market moves. Research only: nothing here executes or gates anything.
    """

    __tablename__ = "decision_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    session: Mapped[str] = mapped_column(String(16), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    # Snapshot A — verified market context (the ONLY thing the AI saw).
    context: Mapped[dict] = mapped_column(JSON, default=dict)
    context_fingerprint: Mapped[str] = mapped_column(String(32), default="")
    # Snapshot B — the production Bot decision at the same instant.
    bot_call: Mapped[dict] = mapped_column(JSON, default=dict)
    # Snapshot C — the independent AI decision (blind: produced from A only).
    ai_call: Mapped[dict] = mapped_column(JSON, default=dict)
    ai_model: Mapped[str] = mapped_column(String(64), default="")
    ai_prompt_version: Mapped[str] = mapped_column(String(32), default="")
    grounding: Mapped[dict] = mapped_column(JSON, default=dict)
    # Outcomes — fixed rules, same horizon and assumptions for both lanes.
    bot_outcome: Mapped[str] = mapped_column(String(16), default="PENDING")
    ai_outcome: Mapped[str] = mapped_column(String(16), default="PENDING")
    bot_r: Mapped[float | None] = mapped_column(Float, nullable=True)
    ai_r: Mapped[float | None] = mapped_column(Float, nullable=True)
    # v3.0 third lane — Autonomous Bot (paper-only), computed from the
    # SAME snapshot as the other two lanes in the same round.
    auto_call: Mapped[dict] = mapped_column(JSON, default=dict)
    auto_outcome: Mapped[str] = mapped_column(String(16), default="PENDING")
    auto_r: Mapped[float | None] = mapped_column(Float, nullable=True)
    evaluated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class NewsScenario(Base):
    """News Scenario Planner record — one event × one asset (v2.8).

    IMMUTABLE at creation: the levels/ATR context and the three
    conditional scenarios (HOT / IN-LINE / SOFT) are frozen PRE-EVENT.
    Outcome fields fill in once, later, from fixed rules over stored
    closed candles — so we can measure whether the news-plan adds edge.
    Scenarios are conditional paths, never entries; only the validated
    Planner produces READY.
    """

    __tablename__ = "news_scenarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    event_title: Mapped[str] = mapped_column(String(255))
    event_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    event_impact: Mapped[str] = mapped_column(String(16), default="high")
    session: Mapped[str] = mapped_column(String(16), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # Frozen decision context: levels, ATR, snapshot fingerprint.
    context: Mapped[dict] = mapped_column(JSON, default=dict)
    # The three deterministic conditional scenarios.
    scenarios: Mapped[dict] = mapped_column(JSON, default=dict)
    # Outcome (fixed rules, written once): PENDING until horizon passes.
    outcome_class: Mapped[str] = mapped_column(String(16), default="PENDING")
    outcome: Mapped[dict] = mapped_column(JSON, default=dict)
    evaluated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SessionCandidate(Base):
    """🟪 PRE-COUNCIL session candidate (v3.6, explicit user decision).

    The candidate-generation layer (session_caller on the bot box) proposes
    a setup BEFORE the v18 council votes. That proposal is a research event
    in its own right and is recorded here so the whole funnel is countable:

        CANDIDATE -> v18 COUNCIL -> PRODUCTION CALL -> MT5 -> OUTCOME

    Kept SEPARATE from Signal on purpose. Merging the two would destroy the
    measurements this table exists for: how many candidates are generated,
    how often the council approves them, how many REJECTED candidates would
    have worked, and the candidate -> triggered -> TP/SL performance.

    IMMUTABLE by contract: the proposal columns are written once at capture.
    Only council linkage and outcome fill in later, from fixed rules.
    A candidate is NEVER a production order and is never counted as one.
    """

    __tablename__ = "session_candidates"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Source artifact — one candidate per artifact, idempotent capture.
    artifact_id: Mapped[int | None] = mapped_column(ForeignKey("brain_artifacts.id"),
                                                    nullable=True, unique=True, index=True)
    source: Mapped[str] = mapped_column(String(32), default="session_caller")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    session: Mapped[str] = mapped_column(String(16), default="")
    # The proposal, verbatim (write-once).
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    direction: Mapped[str] = mapped_column(String(8))            # BUY|SELL
    entry: Mapped[float | None] = mapped_column(Float, nullable=True)
    sl: Mapped[float | None] = mapped_column(Float, nullable=True)
    tp1: Mapped[float | None] = mapped_column(Float, nullable=True)
    rr: Mapped[float | None] = mapped_column(Float, nullable=True)
    note: Mapped[str] = mapped_column(String(500), default="")
    payload: Mapped[dict] = mapped_column(JSON, default=dict)     # raw, append-only
    # Council linkage — PENDING until a matching brain decision appears.
    council_status: Mapped[str] = mapped_column(String(16), default="PENDING", index=True)
    council_signal_id: Mapped[int | None] = mapped_column(ForeignKey("signals.id"), nullable=True)
    council_reason: Mapped[str] = mapped_column(String(255), default="")
    council_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Hypothetical outcome of the CANDIDATE'S OWN levels, same fixed rules
    # as the lab — this is what answers "would the rejected one have won?".
    outcome: Mapped[str] = mapped_column(String(16), default="PENDING")
    outcome_r: Mapped[float | None] = mapped_column(Float, nullable=True)
    evaluated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class LaneObservation(Base):
    """📊 PHASE 1 DATASET — the memory the learning layer will be built on
    (v4.0, docs/V7_SELF_DEPENDENCE_PLAN.md).

    ONE ROW PER (symbol, engine, closed bar). Every deterministic lane is
    recorded at every bar — including its WAITs, so the dataset has no
    survivorship bias — with the full context it was born in and, later,
    what actually happened to it under fixed rules.

    IMMUTABLE by contract: the proposal + context columns are written once
    at birth and never edited. Only the outcome block fills in later, from
    `collector.resolve_detailed` (ruleset stamped on the row). History is
    never rewritten when the market moves.

    This table NEVER drives a decision. It is the sensor's tape: Phase 2
    reads it for conditional statistics, Phase 3 trains on it, Phase 4
    shadows with it. Nothing here executes.
    """

    __tablename__ = "lane_observations"
    __table_args__ = (
        UniqueConstraint("symbol", "engine", "bar_ts", name="uq_lane_obs_bar"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # --- identity ---------------------------------------------------------
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    engine: Mapped[str] = mapped_column(String(24), index=True)   # auto-v1|scalp-v1|session-v1|swing-v1
    tf: Mapped[str] = mapped_column(String(8))
    lookback: Mapped[int] = mapped_column(Integer, default=0)
    bar_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    session: Mapped[str] = mapped_column(String(16), default="")
    # --- the decision (write-once) ---------------------------------------
    decision: Mapped[str] = mapped_column(String(8), default="WAIT", index=True)  # BUY|SELL|WAIT
    order_type: Mapped[str] = mapped_column(String(16), default="")
    entry: Mapped[float | None] = mapped_column(Float, nullable=True)
    sl: Mapped[float | None] = mapped_column(Float, nullable=True)
    tp1: Mapped[float | None] = mapped_column(Float, nullable=True)
    tp2: Mapped[float | None] = mapped_column(Float, nullable=True)
    rr1: Mapped[float | None] = mapped_column(Float, nullable=True)
    wait_reasons: Mapped[list] = mapped_column(JSON, default=list)
    # --- context at birth (write-once) -----------------------------------
    structure: Mapped[str] = mapped_column(String(16), default="")
    atr: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_close: Mapped[float | None] = mapped_column(Float, nullable=True)
    entry_dist_atr: Mapped[float | None] = mapped_column(Float, nullable=True)
    vol_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)   # ATR vs its own average
    bias: Mapped[str] = mapped_column(String(16), default="")
    news: Mapped[str] = mapped_column(String(16), default="")
    regime: Mapped[str] = mapped_column(String(16), default="")
    spread: Mapped[float | None] = mapped_column(Float, nullable=True)      # None = UNKNOWN, never guessed
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    macro: Mapped[dict] = mapped_column(JSON, default=dict)
    snapshot_fingerprint: Mapped[str] = mapped_column(String(32), default="")
    context: Mapped[dict] = mapped_column(JSON, default=dict)               # raw, append-only
    # --- outcome (fills in later, write-once) -----------------------------
    ruleset: Mapped[str] = mapped_column(String(24), default="lane-resolve-v1")
    outcome: Mapped[str] = mapped_column(String(16), default="PENDING", index=True)
    outcome_r: Mapped[float | None] = mapped_column(Float, nullable=True)
    time_to_fill_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    mae_r: Mapped[float | None] = mapped_column(Float, nullable=True)       # worst excursion after fill
    mfe_r: Mapped[float | None] = mapped_column(Float, nullable=True)       # best excursion after fill
    invalidated_before_fill: Mapped[bool] = mapped_column(Boolean, default=False)
    evaluated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # --- the SECOND reading, lane-resolve-v2 (BESIDE v1, never instead) ---
    # v1 may credit a take-profit on the bar that fills the limit; v2 does not (app/services/resolve_v2.py).
    # Filled only by `collector_v2.resolve_all_v2`, write-once. NULL = not read under v2 (yet, or a WAIT).
    # Nothing above this line is touched by v2.
    # CODE AHEAD OF ITS MIGRATION (scripts/migrate_resolve_v2.py) must not stop the recorder, whose rows are
    # one per closed bar and are never back-filled. So these five are kept OUT of the statements the frozen
    # paths issue: `deferred` leaves them out of every ordinary SELECT; `server_default NULL` (with
    # eager_defaults off, below) leaves them out of the INSERT instead of sending an explicit NULL; an UPDATE
    # only ever names the columns it changed. tests/test_resolve_v2.py runs all three on an un-migrated table.
    outcome_v2: Mapped[str | None] = mapped_column(String(16), nullable=True, deferred=True,
                                                   server_default=text("NULL"))
    outcome_r_v2: Mapped[float | None] = mapped_column(Float, nullable=True, deferred=True,
                                                       server_default=text("NULL"))
    fill_bar_v2: Mapped[str | None] = mapped_column(String(32), nullable=True, deferred=True,   # WHY, see resolve_v2
                                                    server_default=text("NULL"))
    v2_detail: Mapped[dict | None] = mapped_column(JSON, nullable=True, deferred=True, server_default=text("NULL"))
    evaluated_v2_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, deferred=True,
                                                             server_default=text("NULL"))
    # never RETURNING / re-SELECT the server defaults after an INSERT: that would name the v2 columns again
    __mapper_args__ = {"eager_defaults": False}


class MarketBrief(Base):
    """🧠 DAILY MARKET BRIEF — context and scenarios, never permission
    (v4.1, user + advisor specification).

    Explains what the market is doing and what would change the thesis. It
    sits BESIDE the trading pipeline and has NO write path into it: it
    cannot place, modify or cancel an order, cannot override v7 or the
    council, and can never become a hidden second brain.

    Every scenario is decided by the DETERMINISTIC engine from stored
    levels; AI (when available) only turns already-validated facts into
    prose, and its narrative is rejected if it contains a number that is
    not in the supplied facts. Fully reproducible: the snapshot
    fingerprint, the levels used, the news rows cited, the model and the
    prompt version are all stored on the row.
    """

    __tablename__ = "market_briefs"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    kind: Mapped[str] = mapped_column(String(16), default="DAILY", index=True)  # DAILY|LONDON|NEWYORK
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    session: Mapped[str] = mapped_column(String(16), default="")
    # provenance / reproducibility
    snapshot_fingerprint: Mapped[str] = mapped_column(String(32), default="")
    data_state: Mapped[str] = mapped_column(String(16), default="LIVE")   # LIVE|STALE|UNKNOWN
    ai_model: Mapped[str] = mapped_column(String(64), default="")
    prompt_version: Mapped[str] = mapped_column(String(32), default="")
    narrative_source: Mapped[str] = mapped_column(String(16), default="DETERMINISTIC")  # AI|DETERMINISTIC
    # the deterministic content (write-once)
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    facts: Mapped[dict] = mapped_column(JSON, default=dict)        # levels, structure, bias, ATR…
    scenarios: Mapped[dict] = mapped_column(JSON, default=dict)    # bull/bear/neutral + invalidation
    news: Mapped[list] = mapped_column(JSON, default=list)         # cited rows with source + time
    # v4.6: 48, not 24. "RANGE / WAIT FOR CONFIRMATION" is 29 characters and
    # every RANGE brief was rejected by Postgres for six days while SQLite
    # (which ignores VARCHAR limits) let the tests pass. Sized for the
    # longest value the engine can emit, with margin, and pinned by test.
    current_scenario: Mapped[str] = mapped_column(String(48), default="RANGE")
    # the prose (may be empty — the brief works without AI)
    narrative: Mapped[str] = mapped_column(Text, default="")
    grounding: Mapped[dict] = mapped_column(JSON, default=dict)    # verdict + any rejected numbers
    # v4.2: the TEMPLATE brief — fixed sentences, values from the tables.
    # Always written, so a dead/unfunded AI key changes the WORDING only,
    # never whether the structure and the prices are shown.
    template_narrative: Mapped[str] = mapped_column(Text, default="")
    # change tracking against the previous brief of the same day
    previous_id: Mapped[int | None] = mapped_column(ForeignKey("market_briefs.id"), nullable=True)
    changed: Mapped[list] = mapped_column(JSON, default=list)      # human-readable diffs


class AICall(Base):
    """🧾 AI SPEND LEDGER (v4.5) — one row per OUTBOUND model call.

    Written by `services/ai_ledger.py`, which is the only place in this
    repo allowed to reach the model API. Born from a real investigation:
    an unexplained bill took four rounds of source-reading to attribute,
    because the paying paths recorded nothing. Now the platform can prove
    its own share instead of reconstructing it.

    Records the attempt, not just the success — a refused, failed or
    budget-stopped call is exactly what you need to see when a lane goes
    quiet. Costs are ESTIMATES from configured prices; the provider's
    console remains the authority (Iron Rule 5's spirit: our number is a
    measurement, never the truth of someone else's ledger).
    """

    __tablename__ = "ai_calls"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    lane: Mapped[str] = mapped_column(String(24), index=True)   # SESSION_ROUND|ANALYST|BRIEF
    symbol: Mapped[str] = mapped_column(String(32), default="")
    model: Mapped[str] = mapped_column(String(64), default="", index=True)
    prompt_version: Mapped[str] = mapped_column(String(32), default="")
    # OK | ERROR | BUDGET_STOPPED | NOT_CONFIGURED
    status: Mapped[str] = mapped_column(String(16), default="OK", index=True)
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str] = mapped_column(String(300), default="")
    tokens_in: Mapped[int] = mapped_column(Integer, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0)
    cache_read: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    est_cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    price_note: Mapped[str] = mapped_column(String(64), default="")


class MarketSnapshot(Base):
    """📦 STRUCTURED MARKET-STATE MEMORY (v4.2, user specification).

    One machine-readable row per Daily Brief generation, holding ONLY what
    was known at that instant. This — not the AI prose — is the training
    data for the future learning layer (docs/V7_SELF_DEPENDENCE_PLAN.md).

    IMMUTABLE BY CONSTRUCTION. The information-state columns are frozen at
    insert and a SQLAlchemy guard (`services/market_memory.py`) raises if
    any code path tries to edit one. A 19:00 snapshot that said
    `news=LOW, scenario=RANGE, price=4390` must still say exactly that
    after 20:00 turns out differently — otherwise every future statistic
    is contaminated by look-ahead.

    Only the OUTCOME columns fill in, once, after the observation window
    has closed. They are not predictions and not labels invented now: they
    record what price actually did, by fixed rules, later.
    """

    __tablename__ = "market_snapshots"

    # --- identity ---------------------------------------------------------
    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    timestamp_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    session: Mapped[str] = mapped_column(String(16), default="")
    brief_type: Mapped[str] = mapped_column(String(16), default="DAILY", index=True)
    previous_snapshot_id: Mapped[int | None] = mapped_column(ForeignKey("market_snapshots.id"), nullable=True)
    brief_id: Mapped[int | None] = mapped_column(ForeignKey("market_briefs.id"), nullable=True)
    ruleset: Mapped[str] = mapped_column(String(24), default="snapshot-v1")
    snapshot_fingerprint: Mapped[str] = mapped_column(String(32), default="")
    # --- market state -----------------------------------------------------
    current_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    price_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    atr_by_tf: Mapped[dict] = mapped_column(JSON, default=dict)      # {"15m":…, "1h":…, "4h":…}
    structure_15m: Mapped[str] = mapped_column(String(16), default="")
    structure_1h: Mapped[str] = mapped_column(String(16), default="")
    structure_4h: Mapped[str] = mapped_column(String(16), default="")
    bias: Mapped[str] = mapped_column(String(16), default="")
    news_state: Mapped[str] = mapped_column(String(16), default="")
    data_freshness: Mapped[str] = mapped_column(String(16), default="")
    macro: Mapped[dict] = mapped_column(JSON, default=dict)
    news_events: Mapped[list] = mapped_column(JSON, default=list)    # rows as cited, with times
    # --- levels (each with its own provenance and distance) ---------------
    levels: Mapped[list] = mapped_column(JSON, default=list)
    # --- deterministic scenario (stored apart from any prose) -------------
    scenario: Mapped[str] = mapped_column(String(48), default="UNKNOWN", index=True)
    bullish_trigger: Mapped[float | None] = mapped_column(Float, nullable=True)
    bearish_trigger: Mapped[float | None] = mapped_column(Float, nullable=True)
    bullish_targets: Mapped[list] = mapped_column(JSON, default=list)
    bearish_targets: Mapped[list] = mapped_column(JSON, default=list)
    bullish_invalidation: Mapped[str] = mapped_column(String(160), default="")
    bearish_invalidation: Mapped[str] = mapped_column(String(160), default="")
    # --- AI accounting (never the AI's words — only whether it passed) ----
    ai_model: Mapped[str] = mapped_column(String(64), default="")
    prompt_version: Mapped[str] = mapped_column(String(32), default="")
    ai_validation: Mapped[str] = mapped_column(String(16), default="NOT_CONFIGURED")  # PASSED|FAILED|…
    narrative_source: Mapped[str] = mapped_column(String(16), default="TEMPLATE")
    # --- outcome: NULL until the observation window has CLOSED ------------
    observation_h: Mapped[int] = mapped_column(Integer, default=24)
    outcome: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    outcome_detail: Mapped[dict] = mapped_column(JSON, default=dict)
    mfe_atr: Mapped[float | None] = mapped_column(Float, nullable=True)
    mae_atr: Mapped[float | None] = mapped_column(Float, nullable=True)
    time_to_event_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    outcome_ruleset: Mapped[str] = mapped_column(String(24), default="snapshot-outcome-v1")


# Everything a snapshot asserts about the past. Editing any of these after
# the fact is look-ahead contamination — the guard below refuses it at the
# ORM level, so no future code path can quietly rewrite history.
FROZEN_SNAPSHOT_FIELDS = {
    "symbol", "timestamp_utc", "session", "brief_type", "previous_snapshot_id",
    "brief_id", "ruleset", "snapshot_fingerprint", "current_price",
    "price_timestamp", "atr_by_tf", "structure_15m", "structure_1h",
    "structure_4h", "bias", "news_state", "data_freshness", "macro",
    "news_events", "levels", "scenario", "bullish_trigger", "bearish_trigger",
    "bullish_targets", "bearish_targets", "bullish_invalidation",
    "bearish_invalidation", "ai_model", "prompt_version", "ai_validation",
    "narrative_source", "observation_h",
}
# The only columns that may ever fill in later — and only from the
# resolver, only after the observation window has closed.
OUTCOME_SNAPSHOT_FIELDS = {"outcome", "outcome_detail", "mfe_atr", "mae_atr",
                           "time_to_event_min", "resolved_at", "outcome_ruleset"}


class SnapshotImmutable(RuntimeError):
    """Raised when code tries to rewrite recorded market history."""


@_sa_event.listens_for(MarketSnapshot, "before_update")
def _forbid_snapshot_history_edits(mapper, connection, target):
    changed = [a.key for a in sa_inspect(target).attrs
               if a.key in FROZEN_SNAPSHOT_FIELDS and a.history.has_changes()]
    if changed:
        raise SnapshotImmutable(
            "market_snapshots is append-only: refusing to rewrite recorded "
            f"market state {sorted(changed)} on snapshot {target.id}. "
            "Record a NEW snapshot instead.")


class EventReaction(Base):
    """📐 EVENT → MACRO → ASSET REACTION RECORDER (v4.24).

    One immutable row per (economic event × asset), written only AFTER the
    measurement window has fully closed. It answers the question today's
    gold session raised and nobody could settle: when the dollar and the
    yield curve move after a macro event, does the asset follow the
    channel we assume it follows — and which channel actually explains
    the move?

    THIS ROW NEVER DECIDES ANYTHING. It is evidence, recorded so the
    hypothesis can be tested later against n>=20-30 and a validation
    split (V7 plan, Phases 1-2). No FREEZE / HOLD / FLIP rule reads it,
    and none may be built from it until the Evidence Law is satisfied.

    THE YIELD LEG IS OPTIONAL BY DESIGN (bot box's condition, and the
    right one): if the feed answers, it is recorded; if it does not, the
    columns are NULL and `y10_state` says why. It never blocks the
    recorder, is never inferred from the dollar, and never becomes a
    dependency of anything.

    ROLL HAZARD: the macro instruments are DATED contracts (`UST10Y_U6`
    is September 2026). A rolled contract stops printing bars and raises
    nothing — a dead feed looks exactly like a quiet market. So a leg with
    no bars in its window is recorded as UNKNOWN with a roll note, NEVER
    as "flat".
    """

    __tablename__ = "event_reactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    # What happened, denormalized so history survives the event row.
    event_id: Mapped[int] = mapped_column(Integer, index=True)
    event_title: Mapped[str] = mapped_column(String(255), default="")
    event_impact: Mapped[str] = mapped_column(String(16), default="")
    event_currency: Mapped[str] = mapped_column(String(8), default="")
    event_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    # actual vs expected, as the feed gave them. HIGHER / LOWER / INLINE /
    # UNKNOWN — deliberately NOT "hawkish": whether a higher number is
    # hawkish depends on the indicator (higher claims are dovish), and
    # inventing that mapping would be a guess wearing a label.
    surprise: Mapped[str] = mapped_column(String(16), default="UNKNOWN")
    surprise_note: Mapped[str] = mapped_column(String(120), default="")

    asset: Mapped[str] = mapped_column(String(24), index=True)
    tf_used: Mapped[str] = mapped_column(String(8), default="")
    # Horizons actually measurable with the stored timeframe, in minutes.
    h1_min: Mapped[int] = mapped_column(Integer, default=0)
    h2_min: Mapped[int] = mapped_column(Integer, default=0)
    h3_min: Mapped[int] = mapped_column(Integer, default=0)

    asset_base: Mapped[float | None] = mapped_column(Float, nullable=True)
    asset_h1: Mapped[float | None] = mapped_column(Float, nullable=True)
    asset_h2: Mapped[float | None] = mapped_column(Float, nullable=True)
    asset_h3: Mapped[float | None] = mapped_column(Float, nullable=True)
    asset_atr: Mapped[float | None] = mapped_column(Float, nullable=True)
    asset_dir: Mapped[str] = mapped_column(String(8), default="UNKNOWN")

    dxy_base: Mapped[float | None] = mapped_column(Float, nullable=True)
    dxy_h2: Mapped[float | None] = mapped_column(Float, nullable=True)
    dxy_dir: Mapped[str] = mapped_column(String(8), default="UNKNOWN")
    dxy_state: Mapped[str] = mapped_column(String(16), default="UNKNOWN")
    dxy_note: Mapped[str] = mapped_column(String(160), default="")

    y10_base: Mapped[float | None] = mapped_column(Float, nullable=True)
    y10_h2: Mapped[float | None] = mapped_column(Float, nullable=True)
    y10_dir: Mapped[str] = mapped_column(String(8), default="UNKNOWN")
    y10_state: Mapped[str] = mapped_column(String(16), default="UNKNOWN")
    y10_note: Mapped[str] = mapped_column(String(160), default="")

    # Which channel explains the asset move, from the legs that were
    # actually present. "UNEXPLAINED" means neither the dollar nor the
    # yield channel accounts for it — NOT "geopolitical", which would be
    # naming a cause we cannot observe.
    channel: Mapped[str] = mapped_column(String(24), default="UNKNOWN")
    verdict: Mapped[str] = mapped_column(String(16), default="UNKNOWN")
    legs_used: Mapped[str] = mapped_column(String(48), default="")
    ruleset: Mapped[str] = mapped_column(String(24), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# Recorded history is not editable. The whole value of this table is that
# nobody can quietly improve a past measurement once the hypothesis it
# tests becomes inconvenient — the same law as market_snapshots.
FROZEN_REACTION_FIELDS = {
    "event_id", "event_title", "event_impact", "event_currency", "event_time",
    "surprise", "surprise_note", "asset", "tf_used", "h1_min", "h2_min",
    "h3_min", "asset_base", "asset_h1", "asset_h2", "asset_h3", "asset_atr",
    "asset_dir", "dxy_base", "dxy_h2", "dxy_dir", "dxy_state", "dxy_note",
    "y10_base", "y10_h2", "y10_dir", "y10_state", "y10_note", "channel",
    "verdict", "legs_used", "ruleset",
}


@_sa_event.listens_for(EventReaction, "before_update")
def _forbid_reaction_history_edits(mapper, connection, target):
    changed = [a.key for a in sa_inspect(target).attrs
               if a.key in FROZEN_REACTION_FIELDS and a.history.has_changes()]
    if changed:
        raise SnapshotImmutable(
            "event_reactions is append-only: refusing to rewrite recorded "
            f"measurements {sorted(changed)} on reaction {target.id}. A new "
            "ruleset records NEW rows; it never edits old ones.")


class DeskMessage(Base):
    """🧾 MANAGEMENT-MESSAGE JOURNAL (v4.29, bot box envelope spec).

    One row per EMITTED management message, per position. This journal is
    the deliverable, not a byproduct: every management rule ships
    `evidence: UNVALIDATED`, and the only way any rule ever earns a better
    label is this table being replayed against outcomes in Phase 2. A
    panel that renders suggestions without journaling them is a panel
    whose advice can never be audited.

    APPEND-ONLY under the same guard as market_snapshots: an emitted
    message is history. A newer judgement is a NEW row with `changed`
    naming what moved; editing an old one would be revising what the desk
    said after knowing how it turned out.

    NO EXECUTION PATH. Rows here never reach MT5, the bridge, or any
    sender — suggested SL moves stay suggestions and a human's hand moves
    the stop (the bot box's Iron Rule 7; this platform's Iron Rule 1).
    """

    __tablename__ = "desk_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket: Mapped[str] = mapped_column(String(32), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    origin: Mapped[str] = mapped_column(String(8), default="ORPHAN")   # V7|ORPHAN|V18
    state: Mapped[str] = mapped_column(String(24), default="")
    action: Mapped[str] = mapped_column(String(16), default="")
    why: Mapped[list] = mapped_column(JSON, default=list)
    invalidation: Mapped[dict] = mapped_column(JSON, default=dict)
    next_level: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    levels: Mapped[dict] = mapped_column(JSON, default=dict)
    position: Mapped[dict] = mapped_column(JSON, default=dict)
    changed: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    source: Mapped[str] = mapped_column(String(24), default="desk")
    rule: Mapped[str] = mapped_column(String(24), default="")
    evidence: Mapped[str] = mapped_column(String(16), default="UNVALIDATED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True))


FROZEN_DESK_MESSAGE_FIELDS = {
    "ticket", "symbol", "origin", "state", "action", "why", "invalidation",
    "next_level", "levels", "position", "changed", "source", "rule",
    "evidence", "valid_until",
}


@_sa_event.listens_for(DeskMessage, "before_update")
def _forbid_desk_message_edits(mapper, connection, target):
    changed = [a.key for a in sa_inspect(target).attrs
               if a.key in FROZEN_DESK_MESSAGE_FIELDS and a.history.has_changes()]
    if changed:
        raise SnapshotImmutable(
            "desk_messages is append-only: refusing to rewrite emitted "
            f"message fields {sorted(changed)} on row {target.id}. A newer "
            "judgement is a NEW row with `changed` naming what moved.")


class Outlook(Base):
    """🗺️ WEEKLY / MONTHLY OUTLOOK + SCENARIO MAP (v4.39 — Row 2 of the
    measurement-layer spec, with both sides' sharpenings built in).

    A human-authored thesis with MEASURABLE scenarios: a level, a side,
    and what crossing it would MEAN. The platform renders it against
    live price and says LOUDLY when it lapses. Two deliberate absences:

    NO CONFIDENCE COLUMN EXISTS. "Confidence: High" is a probability
    wearing an adjective, and if an AI writes the word the no-invented-
    probabilities rule is bypassed by vocabulary. The ingest refuses the
    key by name; what renders beside an outlook is COUNTED context —
    timeframes agreeing, macro legs known/unknown — with the arithmetic
    shown (the trend module's `context_counts`, wired in by the router).

    NO UPDATE PATH EXISTS. Append-only under the same guard as
    market_snapshots: a changed mind is a NEW row, and the old row stays
    as what was believed at the time — that is what makes the outlooks
    auditable against what actually happened (Phase 2 replay).

    THE ENVELOPE IS MANDATORY: created_at, valid_until, source,
    evidence. A weekly outlook written Monday must not read as current
    on Friday — that is the stale NY breakout one horizon up, and the
    most dangerous version, because a weekly view reads as slow-moving
    and therefore still valid. EXPIRED renders loudly, never silently.

    Scenario, not forecast: readings describe what a crossing would
    mean. Nothing here predicts, decides, gates or executes.
    """

    __tablename__ = "outlooks"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    horizon: Mapped[str] = mapped_column(String(8), index=True)  # weekly|monthly
    thesis: Mapped[str] = mapped_column(Text, default="")
    # [{"when": "above"|"below", "level": float, "reading": str}, ...]
    scenarios: Mapped[list] = mapped_column(JSON, default=list)
    source: Mapped[str] = mapped_column(String(48), default="")  # an author, never "AI"
    rule: Mapped[str] = mapped_column(String(24), default="outlook-v1")
    # ── NOT_RECORDED, NOT "UNVALIDATED" (v5.64) ────────────────────────
    # This defaulted to "UNVALIDATED", and **nothing has ever written
    # it**: the ingest at /webhooks/brain/outlook does not accept the
    # field and no code path assigns it. So every outlook that has ever
    # existed wore a badge reading UNVALIDATED — which a reader takes as
    # "the system evaluated this thesis and could not validate it", when
    # the truth is that no evaluation was ever attempted.
    #
    # A COLUMN DEFAULT MAY NOT BE A VALUE THE DOMAIN ALSO USES. This is
    # the fourth time in this schema: `GeoEvent.direction` defaulted to
    # UNCLEAR (a verdict), `GeoEvent.event_type` to OTHER (a type), and
    # this to UNVALIDATED (a judgement). NOT_RECORDED cannot be mistaken
    # for one, because nothing in the domain means it.
    #
    # UNVALIDATED keeps its meaning and stays available — it is what a
    # real evaluation writes when it finds no validation. What changed
    # is that silence no longer speaks it.
    evidence: Mapped[str] = mapped_column(String(16), default="NOT_RECORDED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True))


FROZEN_OUTLOOK_FIELDS = {
    "symbol", "horizon", "thesis", "scenarios", "source", "rule",
    "evidence", "valid_until",
}


@_sa_event.listens_for(Outlook, "before_update")
def _forbid_outlook_edits(mapper, connection, target):
    changed = [a.key for a in sa_inspect(target).attrs
               if a.key in FROZEN_OUTLOOK_FIELDS and a.history.has_changes()]
    if changed:
        raise SnapshotImmutable(
            "outlooks is append-only: refusing to rewrite fields "
            f"{sorted(changed)} on row {target.id}. A changed mind is a "
            "NEW outlook; the old one stays as what was believed then.")


class FeedDepthProbe(Base):
    """📏 HOW DEEP CAN MT5 ACTUALLY GO? (v4.43)

    Recorded because the platform cannot ask: MetaTrader lives on the
    Windows box, and the terminal's Max-bars-in-chart setting is the
    real ceiling — we already hit it when XAUUSD 1d answered 0 bars
    with `Terminal: Call failed` on a 5000-bar request.

    THIS ROW GATES A DELETION. Before `candle_audit.wipe_series` may
    remove a series so it can be rebuilt, a probe must prove MT5 will
    return AT LEAST as many bars as the table currently holds. SILVER
    has 11,375 stored dailies; if the terminal serves 5,000, wiping
    would destroy six thousand bars of history permanently — and unlike
    a wrong timestamp, that has no fix. A measurement, not an
    assumption: raising Max bars may lift the ceiling, and this is how
    we verify it rather than believing it.
    """

    __tablename__ = "feed_depth_probes"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    tf: Mapped[str] = mapped_column(String(8), index=True)
    requested: Mapped[int] = mapped_column(Integer, default=0)
    returned: Mapped[int] = mapped_column(Integer, default=0)
    oldest_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    newest_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error: Mapped[str] = mapped_column(String(200), default="")
    source: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


FROZEN_DEPTH_PROBE_FIELDS = {
    "symbol", "tf", "requested", "returned", "oldest_ts", "newest_ts",
    "error", "source",
}


@_sa_event.listens_for(FeedDepthProbe, "before_update")
def _forbid_depth_probe_edits(mapper, connection, target):
    changed = [a.key for a in sa_inspect(target).attrs
               if a.key in FROZEN_DEPTH_PROBE_FIELDS and a.history.has_changes()]
    if changed:
        raise SnapshotImmutable(
            "feed_depth_probes is append-only: refusing to rewrite "
            f"{sorted(changed)} on row {target.id}. A probe gates a "
            "deletion — editing one after the fact would let a wipe be "
            "justified by a measurement that never happened.")


class MacroPrediction(Base):
    """🔮 MACRO PREDICTION — a dated, falsifiable call, recorded BEFORE its
    horizon closes and scored afterwards from stored candles (v5.48).

    WHY A TABLE AND NOT A LINE ON A PAGE. A prediction that is only ever
    displayed is an opinion: it is re-read after the fact, remembered when
    it was right, and forgotten when it was not. This system already has a
    word for that — a number without its sample is not a conclusion. So the
    call is written down at the moment it is made, with the inputs it was
    made from, and scored later by a rule fixed in advance. Being wrong has
    to be as visible as being right, or the accuracy figure means nothing.

    IT DECIDES NOTHING. No engine reads it, no gate consults it, it reaches
    no executor, and it may not become a filter until the Evidence Law is
    satisfied out of sample (n>=20 is the floor at which the question stops
    being noise; ~100 to judge). It is display and evidence, exactly like
    EventReaction, and it is written by the same discipline.

    UNKNOWN IS A FIRST-CLASS OUTCOME, at both ends. A call made on too few
    categories is UNKNOWN rather than a coin-flip dressed as a forecast,
    and a call that cannot be scored because DXY has no stored candle is
    UNKNOWN rather than scored against an inferred price. Neither counts
    toward accuracy. Refusing to score is not a gap in the record; it IS
    the record.

    IMMUTABLE INPUTS. `direction`, `confidence`, `inputs` and `made_at` are
    written once. Only the outcome fields fill in later — history is never
    rewritten when the answer arrives, which is the same contract
    DecisionRecord holds.
    """

    __tablename__ = "macro_predictions"

    id: Mapped[int] = mapped_column(primary_key=True)
    rule: Mapped[str] = mapped_column(String(32), default="", index=True)
    made_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    resolves_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

    # The call. USD_UP | USD_DOWN | NEUTRAL | UNKNOWN.
    direction: Mapped[str] = mapped_column(String(16), default="UNKNOWN", index=True)
    # Evidence COMPLETENESS, never certainty: the share of categories that
    # carried a released figure. A confident-sounding number from two
    # categories is the failure this field exists to prevent.
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    basis: Mapped[str] = mapped_column(String(255), default="")
    # The board as it stood, so the call can be re-derived and audited.
    inputs: Mapped[dict] = mapped_column(JSON, default=dict)

    # Scored later, from stored candles only.
    outcome: Mapped[str] = mapped_column(String(16), default="PENDING", index=True)
    outcome_note: Mapped[str] = mapped_column(String(255), default="")
    ref_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    settle_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    scored_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CotReport(Base):
    """📊 CFTC COMMITMENTS OF TRADERS — one weekly positioning row per
    contract (v5.109). Shyam, 2026-10-03: the external page should carry
    the COT report. POSITIONING IS DATA, NOT A VIEW: the row records how
    many contracts each trader class held on the report date (Tuesday),
    published by the CFTC on Friday. It states no direction. Any "net
    long = bullish" reading is a convention that has never been measured
    on this system's data, so it is rendered as the numbers and judged
    by nobody here — the same law that keeps `stated_bias` and the
    geopolitical conventions out of CURRENT BIAS. No engine reads it.
    Append-only per (dataset, contract, report_date); the raw API row is
    kept verbatim so a later reader can re-derive every figure."""

    __tablename__ = "cot_reports"
    __table_args__ = (UniqueConstraint("dataset", "contract_code", "report_date", name="uq_cot_contract_week"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dataset: Mapped[str] = mapped_column(String(16), index=True)          # disagg | tff
    instrument: Mapped[str] = mapped_column(String(16), index=True)       # GOLD | SILVER | BTC | ETH
    market_name: Mapped[str] = mapped_column(String(120), default="")     # as the CFTC names it
    contract_code: Mapped[str] = mapped_column(String(16), default="")
    report_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)   # the Tuesday the positions are as of
    open_interest: Mapped[int | None] = mapped_column(Integer, nullable=True)
    spec_long: Mapped[int | None] = mapped_column(Integer, nullable=True)      # managed money (disagg) / leveraged funds (tff)
    spec_short: Mapped[int | None] = mapped_column(Integer, nullable=True)
    comm_long: Mapped[int | None] = mapped_column(Integer, nullable=True)      # producer/merchant (disagg) / asset manager (tff)
    comm_short: Mapped[int | None] = mapped_column(Integer, nullable=True)
    spec_class: Mapped[str] = mapped_column(String(32), default="")           # the class name the numbers belong to
    comm_class: Mapped[str] = mapped_column(String(32), default="")
    source_url: Mapped[str] = mapped_column(String(300), default="")
    ingest: Mapped[str] = mapped_column(String(32), default="app pull")       # app pull | typed by user <id>
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    raw: Mapped[dict] = mapped_column(JSON, default=dict)
    rule: Mapped[str] = mapped_column(String(24), default="cot-v1")


class ExternalReport(Base):
    """🧭 AN EXTERNAL TECHNICAL VIEW — stored, dated, and inert (v5.63).

    KOG is the first, and the table is named for the CLASS rather than
    the publisher because a second one will arrive and a column called
    `kog_bias` would have to be renamed on the day it did.

    WHAT IT IS. Somebody else's published technical opinion, recorded
    with when it was written, what horizon it was written for, and what
    it said. That is all. It is not a measurement of this system's own
    data, it has never been scored against a filled trade, and it has
    exactly the authority of a magazine column that happens to be
    timestamped.

    WHAT IT IS NOT, AND THIS IS THE WHOLE POINT. It is not a signal. No
    engine reads it. It cannot create a BUY or a SELL, cannot produce an
    entry, a stop or a target, cannot modify the production plan, cannot
    reach the council, the planner, the risk engine or MT5. Those are
    tested, not asserted in prose.

    ITS BIAS FIELD IS THE AUTHOR'S, NOT OURS. `stated_bias` records what
    the report said. It is never rendered as the desk's bias, never fed
    to `bias_card`, and never counted as evidence — the same rule that
    keeps `geo_news`'s stated conventions out of CURRENT BIAS, applied
    to a human author instead of a keyword table.

    FRESHNESS IS RELATIVE TO ITS OWN HORIZON. A three-day-old intraday
    call is STALE FOR INTRADAY; a three-day-old monthly one is still
    STRUCTURAL. Judging both by a single 24-hour window would throw away
    the useful one and keep neither honest — see `services/external.py`.

    ONE ASSET, NEVER EXTRAPOLATED. A report about gold is a report about
    gold. The `symbol` column is what it names, and nothing widens it.
    """

    __tablename__ = "external_reports"
    __table_args__ = (UniqueConstraint("source", "external_id",
                                       name="uq_external_source_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    # The publisher. "KOG" today; the column exists so the next one needs
    # no migration.
    source: Mapped[str] = mapped_column(String(32), default="KOG", index=True)
    # The publisher's own id for the report, or a hash of its content.
    # Dedup key: the same report ingested twice is one row.
    external_id: Mapped[str] = mapped_column(String(128), default="")
    title: Mapped[str] = mapped_column(String(300), default="")
    url: Mapped[str] = mapped_column(String(500), default="")

    symbol: Mapped[str] = mapped_column(String(32), default="", index=True)
    # The horizon the author wrote FOR — this is what freshness is judged
    # against, and getting it wrong is how a weekly view gets thrown away
    # at 24 hours or a scalp gets carried for a week.
    horizon: Mapped[str] = mapped_column(String(16), default="UNKNOWN", index=True)
    # BULLISH / BEARISH / NEUTRAL / UNKNOWN — THE AUTHOR'S, not ours.
    stated_bias: Mapped[str] = mapped_column(String(16), default="UNKNOWN")
    # Levels the report names, each {price, kind, note}. Stored verbatim
    # and rendered as the author's numbers — never merged into the
    # platform's own ladder, where they would become indistinguishable
    # from levels this system measured.
    levels: Mapped[list] = mapped_column(JSON, default=list)
    summary: Mapped[str] = mapped_column(String(1000), default="")

    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # Free-form provenance: who entered it, from where, how.
    ingest_note: Mapped[str] = mapped_column(String(300), default="")


class GeoEvent(Base):
    """🌍 GEOPOLITICAL HEADLINE — the news the economic calendar cannot carry.

    WHY THIS EXISTS. On 2026-09-20 Shyam pasted a wall of breaking news —
    an Iranian alert, a cancelled Camp David trip, State Department
    warnings — and asked why none of it reached the desk. It could not:
    the only feed behind the desk was `ff_calendar_thisweek.json`, which
    carries scheduled economic releases and nothing else. A war is not a
    data release. So a calm headline line on the most dangerous day of the
    year was, structurally, the best that page could do.

    WHAT IT IS AND IS NOT. A stored copy of a headline from a fixed,
    operator-configured list of publishers, with a deterministic
    keyword classification and a STATED convention for which markets it
    touches and which way. It is display and evidence. No engine reads
    it, it gates nothing, it reaches no executor, and it may not become a
    filter until the Evidence Law is satisfied out of sample.

    ITS AUTHORITY IS LOWER THAN A NUMBER'S, AND SAYS SO. A released
    economic figure compared against its own previous is ARITHMETIC. A
    headline matched on keywords is an INFERENCE — it cannot read a
    sentence, only spot a word, and "Israel and Iran agree ceasefire"
    contains the same word as "Israel strikes Iran". So where both exist
    for one asset the calendar's figure wins, and this row is rendered
    saying which kind of claim it is. Objective findings may veto;
    inferences may not.

    DEDUPED BY URL. Three publishers covering one event are three rows;
    the same publisher re-posting is one. Counting a story twice would
    make one event look like a pattern.
    """

    __tablename__ = "geo_events"
    __table_args__ = (UniqueConstraint("url", name="uq_geo_url"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    headline: Mapped[str] = mapped_column(String(300))
    source: Mapped[str] = mapped_column(String(64), index=True)
    url: Mapped[str] = mapped_column(String(500))
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

    # Deterministic classification, from the rules in services/geo_news.py.
    # EMPTY, NOT "OTHER" — the fifth instance of this fault, and it was
    # found by the test written to stop the fourth. `category` is the
    # legacy column `event_type_of` falls back to, so a default of OTHER
    # impersonates a classification there exactly as it did on
    # `event_type`. OTHER means "the classifier looked and found no
    # rule"; empty means "never written".
    category: Mapped[str] = mapped_column(String(24), default="", index=True)
    severity: Mapped[str] = mapped_column(String(16), default="LOW", index=True)
    # RISK_OFF / RISK_ON / UNCLEAR. A COLUMN because it was a verdict the
    # reader recovered by searching `mapping_note` for the string "RISK_ON"
    # — grepping prose for the words instead of rendering the branch, and
    # structurally unable to represent a third state: UNCLEAR could not
    # survive the round trip and came back RISK_OFF, which is the one
    # outcome an unreadable headline must never produce.
    #
    # **NULL BY DEFAULT, AND DELIBERATELY SO.** The first version defaulted
    # to "UNCLEAR", which made *no verdict was ever stored* and *the
    # classifier read this and could not tell* the same word — one word
    # carrying two facts, and the second is a real finding while the first
    # is an absence. Every row this platform writes goes through
    # `geo_news.store`, which always sets it; a NULL therefore means the
    # row predates the column, and the reader says so rather than treating
    # a missing verdict as a reached one.
    #
    # IT IS THE EVENT'S RISK POLARITY, NEVER A TRADE DIRECTION (v5.57).
    # RISK_OFF says the world got more dangerous, not that any instrument
    # should be sold. The per-asset direction lives in `news_facts` and is
    # UNKNOWN until the Evidence Law is satisfied out of sample.
    direction: Mapped[str | None] = mapped_column(
        String(16), nullable=True, default=None, index=True)
    affected_symbols: Mapped[list] = mapped_column(JSON, default=list)
    # WHY those symbols and that severity — the matched words, recorded so
    # the mapping is auditable rather than trusted.
    mapping_note: Mapped[str] = mapped_column(String(300), default="")

    # ── STRUCTURED FIELDS (v5.57) ──────────────────────────────────────
    # "attacked → CONFLICT/HIGH → BTC BEARISH" was one chain doing four
    # jobs: spotting an event, rating it, mapping it to a market, and
    # calling a direction. Each is a separate claim with its own evidence
    # and its own right to be UNKNOWN, so each gets a field.
    #
    # EMPTY BY DEFAULT, NOT "OTHER". This is the third time a non-empty
    # default has impersonated a classification in this table: `direction`
    # defaulted to UNCLEAR (a verdict), and this one defaulted to OTHER (a
    # type). Both read as answers. A row written before the column existed
    # then rendered "HIGH OTHER" above the words "matched attack →
    # CONFLICT/HIGH" — the display contradicting its own evidence,
    # because `row.event_type or row.category` cannot fall through a
    # truthy default. **A column default may not be a value the domain
    # also uses to mean something.** Empty means "never written"; OTHER
    # means "the classifier looked and found no rule".
    event_type: Mapped[str] = mapped_column(String(32), default="", index=True)
    # Where, and who. Extracted from a disclosed table; [] when the
    # headline names nobody, which is a fact and not an empty default.
    geography: Mapped[list] = mapped_column(JSON, default=list)
    entities: Mapped[list] = mapped_column(JSON, default=list)
    # NEW / ONGOING / RESOLVED / UNKNOWN — the life-cycle of the EVENT,
    # not of the row. A ceasefire RESOLVES a conflict; a second report of
    # the same strike is ONGOING.
    status: Mapped[str] = mapped_column(String(16), default="UNKNOWN", index=True)
    # How sure we are THE EVENT HAPPENED — never how sure we are about a
    # price. Corroboration by independent publishers raises it.
    confidence: Mapped[str] = mapped_column(String(16), default="UNKNOWN")
    # The sentence a human reads to decide whether to believe the row.
    evidence: Mapped[str] = mapped_column(String(500), default="")
    # Per-asset mapping, each entry carrying its OWN reason and relevance
    # class (DIRECT / CONTEXT). A list of symbols cannot say why.
    asset_map: Mapped[list] = mapped_column(JSON, default=list)
    # Dedup ACROSS PUBLISHERS. `url` dedups one publisher re-posting; this
    # groups five outlets covering one strike into one event, because five
    # copies of one fact read as five facts.
    event_key: Mapped[str] = mapped_column(String(64), default="", index=True)

    # ── CRYPTO NEWS INTELLIGENCE (v5.67) ───────────────────────────────
    # A SECOND DIMENSION, not a second category list. An event has ONE
    # `event_type` and may carry several themes: a stablecoin bill is
    # REGULATION by type and [REGULATION, STABLECOINS] by theme, and a
    # reader filtering for stablecoin exposure needs the second.
    themes: Mapped[list] = mapped_column(JSON, default=list)
    # Whether the event is FAVOURABLE to the asset's fundamental case, as
    # its category asserts. **IT IS NOT A MARKET DIRECTION**, and the two
    # are separate columns for that reason: "an ETF inflow is positive
    # evidence for BTC" is a defensible claim about the event; "therefore
    # BTC rises" is not, and is not made here. Per-asset direction lives
    # in `news_facts.market_direction` and stays UNKNOWN until the
    # Evidence Law is satisfied.
    #
    # DEFAULT UNKNOWN, NEVER NEUTRAL. NEUTRAL is a reading; UNKNOWN is an
    # absence. A default of NEUTRAL would report calm on every asset the
    # classifier has never looked at — the fault this schema has now made
    # four times (direction→UNCLEAR, event_type→OTHER, evidence→
    # UNVALIDATED, and a template's own 'UNVALIDATED' fallback).
    evidence_polarity: Mapped[str] = mapped_column(
        String(16), default="UNKNOWN", index=True)
    # 1 (primary/official) … 5 (social). NULL when the publisher is not
    # in the registry — which is "we do not know who this is", not tier 5.
    source_tier: Mapped[int | None] = mapped_column(
        Integer, nullable=True, default=None, index=True)
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, default=None)


class InstrumentSpec(Base):
    """v5.98 — A CONTRACT SIZE IS WITNESSED, NEVER REMEMBERED. One row per
    (canonical symbol, broker server): contract size, lot floor and step,
    digits, profit currency — with WHO said so and WHEN. The MT5 reporter
    pushes them from `symbol_info` on the account heartbeat (append-only
    optional key); a human-relayed probe is recorded by
    `scripts/instrument_specs.py` with its source spelled out. The trade
    page's Lots (real) reads this table and refuses to size a symbol with
    no row — a lot size from memory is the SILVER 5000-vs-1000 mistake."""

    __tablename__ = "instrument_specs"
    __table_args__ = (UniqueConstraint("symbol", "server", name="uq_instrument_spec"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)          # canonical (GOLD, US100 …)
    broker_symbol: Mapped[str] = mapped_column(String(32), default="")   # as the terminal names it (XAUUSD, USTEC …)
    server: Mapped[str] = mapped_column(String(120), default="")         # MT5 server, e.g. ICMarketsEU-Demo
    contract_size: Mapped[float] = mapped_column(Float)
    volume_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    volume_step: Mapped[float | None] = mapped_column(Float, nullable=True)
    digits: Mapped[int | None] = mapped_column(Integer, nullable=True)
    quote_ccy: Mapped[str] = mapped_column(String(8), default="")        # profit currency, e.g. USD / JPY
    source: Mapped[str] = mapped_column(String(160), default="")         # who witnessed it
    witnessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MetalTelemetry(Base):
    """v5.105 — 🥇 METAL ANALYSIS: one heartbeat snapshot from the NRTR
    Gold/Silver EA (`NRTR_QML_MetalScalper`, a data witness on the
    Windows box; DEMO or LIVE is what its `account_mode` says, 5.264). The payload is stored VERBATIM, append-only, under the
    platform's own receipt clock; every field the page shows is read from
    it and labelled OBSERVED. ANALYSIS ONLY — NOT A TRADE SIGNAL:
    no reader of this table is a planner, a council, a lane, a slot or an
    executor (tests over the import graph), and nothing here is ever a
    level, a gate or a threshold of the platform's own."""

    __tablename__ = "metal_telemetry"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)          # canonical: GOLD | SILVER
    broker_symbol: Mapped[str] = mapped_column(String(32), default="")   # as the terminal names it (XAUUSD …)
    source: Mapped[str] = mapped_column(String(64), default="")          # NRTR_QML_MetalScalper
    ea_version: Mapped[str] = mapped_column(String(16), default="")
    account_mode: Mapped[str] = mapped_column(String(8), default="")     # demo | real (as the EA reports it)
    mode: Mapped[str] = mapped_column(String(16), default="ANALYSIS_ONLY")
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    ts_server: Mapped[int | None] = mapped_column(Integer, nullable=True)   # EA's broker clock, epoch seconds, raw
    ts_gmt: Mapped[int | None] = mapped_column(Integer, nullable=True)      # EA's GMT clock, epoch seconds, raw
    ea_fresh: Mapped[bool | None] = mapped_column(Boolean, nullable=True)   # the EA's own candle-freshness word
    payload: Mapped[dict] = mapped_column(JSON, default=dict)               # verbatim, append-only
    rule: Mapped[str] = mapped_column(String(24), default="metal-analysis-v1")


class MacroObservation(Base):
    """📚 ONE OFFICIAL OBSERVATION of a macro series (v5.136, macro-sources-v1).

    `series` is the FRED id (PAYEMS, UNRATE, CPIAUCSL …), `period` the
    observation date FRED stamps (the month, week or day the figure is
    FOR), `value` as FRED publishes it (its own unit; `macro_sources.SERIES`
    carries the transform to the calendar's quote). APPEND-ONLY: a later
    fetch that shows a different value for the same period adds a row
    with `revision_of` pointing at the one it supersedes — revision history
    as seen HERE, dated by `first_seen_at`, never edited. `last_seen_at`
    is the last fetch that confirmed this value (the source's freshness).
    """

    __tablename__ = "macro_observations"
    __table_args__ = (Index("ix_macro_obs_series_period", "series", "period"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    series: Mapped[str] = mapped_column(String(32), index=True)
    period: Mapped[date] = mapped_column(Date)
    value: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(32), default="FRED")
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    revision_of: Mapped[int | None] = mapped_column(Integer, nullable=True)


class MacroReaction(Base):
    """📐 ONE ECONOMIC RELEASE × ONE ASSET, measured after the fact (v5.139,
    macro-reactions-v2). The historical evidence behind "when CPI is hotter
    than consensus, what does gold do?" — recorded from CLOSED candles only,
    after the 240-minute window has closed, never edited. Returns are in
    percent of the pre-release close; excursions are the highest high and
    lowest low inside the window (favourable / adverse is resolved at read
    time against the stated convention, never stored as a verdict).
    `validated` says whether the surprise rests on a VALIDATED actual (feed
    or official series); an UNVERIFIED (lagged) actual is stored with
    validated=False and excluded from every statistic. `overlap_n` counts
    other USD releases inside ±240 min — such rows are excluded from family
    statistics so one afternoon cannot count as five observations.
    """

    __tablename__ = "macro_reactions"
    __table_args__ = (UniqueConstraint("event_id", "asset", "ruleset", name="uq_macro_reaction"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    ruleset: Mapped[str] = mapped_column(String(32), default="macro-reactions-v2", index=True)
    event_id: Mapped[int] = mapped_column(Integer, index=True)
    event_title: Mapped[str] = mapped_column(String(255), default="")
    family: Mapped[str] = mapped_column(String(24), index=True)
    measure: Mapped[str] = mapped_column(String(120), default="")
    period_kind: Mapped[str] = mapped_column(String(8), default="")
    impact: Mapped[str] = mapped_column(String(16), default="")
    release_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    session: Mapped[str] = mapped_column(String(16), default="")
    # the release as known at measurement time
    actual: Mapped[float | None] = mapped_column(Float, nullable=True)
    consensus: Mapped[float | None] = mapped_column(Float, nullable=True)
    previous: Mapped[float | None] = mapped_column(Float, nullable=True)
    actual_source: Mapped[str] = mapped_column(String(160), default="")
    validated: Mapped[bool] = mapped_column(Boolean, default=False)
    surprise: Mapped[float | None] = mapped_column(Float, nullable=True)
    surprise_z: Mapped[float | None] = mapped_column(Float, nullable=True)
    surprise_sign: Mapped[str] = mapped_column(String(8), default="UNKNOWN")   # HIGHER | LOWER | INLINE | UNKNOWN
    # the asset's window
    asset: Mapped[str] = mapped_column(String(24), index=True)
    tf_used: Mapped[str] = mapped_column(String(8), default="")
    base_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    base_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    ret_5: Mapped[float | None] = mapped_column(Float, nullable=True)
    ret_15: Mapped[float | None] = mapped_column(Float, nullable=True)
    ret_30: Mapped[float | None] = mapped_column(Float, nullable=True)
    ret_60: Mapped[float | None] = mapped_column(Float, nullable=True)
    ret_240: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_up_240: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_down_240: Mapped[float | None] = mapped_column(Float, nullable=True)
    atr_pre_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    spread_pre: Mapped[float | None] = mapped_column(Float, nullable=True)
    bars_in_window: Mapped[int] = mapped_column(Integer, default=0)
    coverage: Mapped[str] = mapped_column(String(16), default="")          # FULL | PARTIAL
    missing: Mapped[list] = mapped_column(JSON, default=list)               # horizons / fields not measurable
    overlap_n: Mapped[int] = mapped_column(Integer, default=0)
    overlap_ids: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MacroFirstPrint(Base):
    """📜 ONE FIRST PRINT of a macro series (v5.195, macro-nowcast-v1): the value as FIRST
    published for `period`, and the day it was published (`released_on`), from ALFRED through the
    FRED API (`output_type=4`, initial release only). The point-in-time truth a nowcast is tested
    against and built from: a revised value is never used as either. APPEND-ONLY; a re-fetch that
    disagrees for the same period adds nothing and logs the disagreement (first prints do not
    change — a change means the source or the period key is wrong)."""

    __tablename__ = "macro_first_prints"
    __table_args__ = (UniqueConstraint("series", "period", name="uq_macro_first_print"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    series: Mapped[str] = mapped_column(String(32), index=True)
    period: Mapped[date] = mapped_column(Date, index=True)
    value: Mapped[float] = mapped_column(Float)
    released_on: Mapped[date] = mapped_column(Date, index=True)
    source: Mapped[str] = mapped_column(String(32), default="ALFRED")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MacroNowcast(Base):
    """🔭 ONE NOWCAST of one release (v5.195, macro-nowcast-v1): what OUR rule expected indicator
    `indicator` to print for `for_period`, made from inputs known before `release_at`, stored before the
    print (kind=live) or in the offline test (kind=backtest, segment search|holdout). IMMUTABLE except the
    outcome fields, filled once from the FIRST print. Nothing reads it: display and evidence only
    (Iron Rule 1; tested). UNKNOWN is a row too (value NULL, note says why)."""

    __tablename__ = "macro_nowcasts"
    __table_args__ = (UniqueConstraint("kind", "indicator", "variant", "for_period", "config_hash",
                                       name="uq_macro_nowcast"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(8), index=True)            # backtest | live
    segment: Mapped[str] = mapped_column(String(8), default="")         # search | holdout | ''
    indicator: Mapped[str] = mapped_column(String(64), index=True)
    variant: Mapped[str] = mapped_column(String(16), default="leading")  # leading | persist
    config_hash: Mapped[str] = mapped_column(String(16), index=True)
    for_period: Mapped[date] = mapped_column(Date, index=True)
    release_at: Mapped[date] = mapped_column(Date)                      # the day the print is due
    made_as_of: Mapped[date] = mapped_column(Date)                      # inputs known on or before this day
    made_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    inputs: Mapped[dict] = mapped_column(JSON, default=dict)            # series → {period, value, released_on}
    n_fit: Mapped[int] = mapped_column(Integer, default=0)
    value: Mapped[float | None] = mapped_column(Float, nullable=True)   # our number, calendar unit
    consensus: Mapped[float | None] = mapped_column(Float, nullable=True)
    side: Mapped[str] = mapped_column(String(8), default="UNKNOWN")     # ABOVE | BELOW | NO CALL | UNKNOWN
    baselines: Mapped[dict] = mapped_column(JSON, default=dict)         # persistence, trailing12
    note: Mapped[str] = mapped_column(String(255), default="")
    # filled once, from the first print
    actual: Mapped[float | None] = mapped_column(Float, nullable=True)
    error: Mapped[float | None] = mapped_column(Float, nullable=True)
    side_hit: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    scored_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AnalystCall(Base):
    """📒 ANALYST LEDGER (v5.208) — one outside analyst's call, written BEFORE its outcome is known.

    APPEND-ONLY. The row is stamped by the server (`recorded_at`) and carries a reference price the recorder
    cannot type (`ref_price`, the newest closed 1h candle's close at that moment). Nothing on it is edited
    afterwards except: the outcome, filled ONCE from closed candles that opened after `recorded_at`; and a
    VOID stamp with its reason, allowed only while the call is still pending (a typing mistake), audit-logged.
    A voided row stays visible and is counted nowhere.

    No lot, ticket, order or account column: there is nothing to execute (Iron Rule 1). No confidence column:
    the scoreboard is counts and R, with n (see `services/analyst_ledger`, rule `analyst-ledger-v1`).
    """

    __tablename__ = "analyst_calls"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)      # whose ledger
    analyst: Mapped[str] = mapped_column(String(64), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    direction: Mapped[str] = mapped_column(String(8))                            # BULLISH | BEARISH
    target: Mapped[float] = mapped_column(Float)
    invalidation: Mapped[float | None] = mapped_column(Float, nullable=True)      # None: the analyst gave none
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    said_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)  # when it was posted
    source_url: Mapped[str] = mapped_column(String(500), default="")
    quote: Mapped[str] = mapped_column(Text, default="")
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    ref_price: Mapped[float] = mapped_column(Float)
    ref_bar_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    rule: Mapped[str] = mapped_column(String(32), default="analyst-ledger-v1")
    # Filled ONCE; NULL while pending.
    outcome: Mapped[str | None] = mapped_column(String(16), nullable=True, index=True)
    outcome_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    outcome_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    outcome_r: Mapped[float | None] = mapped_column(Float, nullable=True)
    outcome_filled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    void_reason: Mapped[str] = mapped_column(Text, default="")


class AssetReading(Base):
    """🧪 ASSET READING — THE TEST RECORD (v5.325, rule `asset-reading-v1`): one row per asset per CLOSED daily bar.

    Shyam, 2 Jan 2027: "all come to Quick view … signalmash should understand trade with this so maybe you can make
    another test engine". The row is the reading as it stood when that daily bar had closed: the score (-2 to +2, or
    NULL = UNKNOWN), its two witnesses, and every input with its own time. APPEND-ONLY: nothing on it is edited
    afterwards except the two outcomes, each filled ONCE from closed daily bars that opened after `bar_ts`.

    IT DECIDES NOTHING. No lot, ticket, order or account column; no plan, gate, lane, engine or executor reads it
    (Iron Rule 1; tested). It exists so that the reading can be WRONG in public before anybody trusts it.
    """

    __tablename__ = "asset_readings"
    __table_args__ = (UniqueConstraint("rule", "asset", "bar_ts", name="uq_asset_reading_bar"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    rule: Mapped[str] = mapped_column(String(32), default="asset-reading-v1", index=True)
    asset: Mapped[str] = mapped_column(String(16), index=True)          # the name on the page (USD, EURUSD, GOLD ...)
    symbol: Mapped[str] = mapped_column(String(32))                     # the stored daily series it is scored on
    bar_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)   # OPEN time of the closed bar
    made_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    late: Mapped[bool] = mapped_column(Boolean, default=False)          # written long after the bar closed: not counted
    score: Mapped[int | None] = mapped_column(Integer, nullable=True)   # -2..+2; NULL = UNKNOWN (no witness measured)
    word: Mapped[str] = mapped_column(String(64), default="")
    macro: Mapped[int | None] = mapped_column(Integer, nullable=True)   # the macro witness: +1 / 0 / -1 / NULL
    price: Mapped[int | None] = mapped_column(Integer, nullable=True)   # the price witness: +1 / 0 / -1 / NULL
    inputs: Mapped[dict] = mapped_column(JSON, default=dict)
    ref_close: Mapped[float] = mapped_column(Float)
    atr_pct: Mapped[float] = mapped_column(Float)                       # 14-bar ATR of that bar, in % of its close
    # Filled ONCE each; NULL while the bar it waits for has not closed.
    h1_bar_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    h1_close: Mapped[float | None] = mapped_column(Float, nullable=True)
    h1_move_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    h1_outcome: Mapped[str | None] = mapped_column(String(16), nullable=True)
    h5_bar_ts: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    h5_close: Mapped[float | None] = mapped_column(Float, nullable=True)
    h5_move_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    h5_outcome: Mapped[str | None] = mapped_column(String(16), nullable=True)
    scored_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ProvingUnit(Base):
    """🧭 PROVING GROUND (v5.326; rule `proving-v3` since 5.328) — where ONE strategy on ONE asset stands, by its own record.

    Shyam, 2 Jan 2027: "automatic validation, automatic strategy selection … automatically suspend a strategy when
    its validation or risk conditions deteriorate. It must never silently resume". One row per (source, strategy,
    symbol). The sweeper rewrites `state`, `n`, `metrics` and `reasons` from the stored record; every change of
    state is ALSO a row of `proving_events`, so nothing moves without a trace.

    This table holds a VERDICT about a record. It holds no entry, stop, size, account or ticket, and nothing that
    plans, gates or sends an order reads it (`tests/test_proving_5326.py` fails when something does).
    """

    __tablename__ = "proving_units"
    __table_args__ = (
        UniqueConstraint("rule", "source", "strategy", "symbol", name="uq_proving_unit"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    rule: Mapped[str] = mapped_column(String(24), default="proving-v3", index=True)
    source: Mapped[str] = mapped_column(String(24), index=True)          # which record: paper-lane-r2 | paper-lane
    strategy: Mapped[str] = mapped_column(String(32), index=True)        # the engine, e.g. auto-v1
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    state: Mapped[str] = mapped_column(String(32), default="INSUFFICIENT EVIDENCE", index=True)
    state_since: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    n: Mapped[int] = mapped_column(Integer, default=0)                   # scored observations (plans)
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    reasons: Mapped[list] = mapped_column(JSON, default=list)            # why it is not further, in words
    reviews: Mapped[int] = mapped_column(Integer, default=0)             # times judged at 100 or more: looking again is said
    # a suspension is remembered with the count it happened at: recovery is judged on what came AFTER it
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    suspended_n: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # the administrator's hold: set and lifted by a person, each time in the audit log with the actor
    hold: Mapped[bool] = mapped_column(Boolean, default=False)
    hold_by: Mapped[str] = mapped_column(String(64), default="")
    hold_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    hold_note: Mapped[str] = mapped_column(String(255), default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ProvingEvent(Base):
    """Every change of a unit's state, append-only: from, to, why, with the numbers it was decided on."""

    __tablename__ = "proving_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    unit_id: Mapped[int] = mapped_column(Integer, index=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    actor: Mapped[str] = mapped_column(String(64), default="sweeper")
    from_state: Mapped[str] = mapped_column(String(32), default="")
    to_state: Mapped[str] = mapped_column(String(32), default="")
    reason: Mapped[str] = mapped_column(String(500), default="")
    numbers: Mapped[dict] = mapped_column(JSON, default=dict)


class TerminalV18Signal(Base):
    """v5.235 — the SignalMesh Terminal's v18 engine fires (the Pine v18.12 recalculated by the terminal on
    SignalMesh's own closed bars), COPIED here once a minute by `services.terminal_v18.pull`.

    A SEPARATE population, never the `signals` mirror: these did not come from TradingView or the brain, no
    council judged them and no executor ever sees them (Iron Rule 1 — nothing here dispatches). Kept apart
    so the two can be COMPARED, never pooled (Evidence Authority). APPEND-ONLY: a row is written once with
    the terminal's alert string verbatim (payload contract) and never edited; outcomes are computed at read
    time from the platform's own stored candles, never stored here."""

    __tablename__ = "terminal_v18_signals"

    id: Mapped[int] = mapped_column(primary_key=True)
    terminal_id: Mapped[str] = mapped_column(String(160), unique=True, index=True)   # the terminal's own row id
    signal_id: Mapped[str] = mapped_column(String(64), index=True)                  # the Pine-format id, e.g. PB-BUY-20261128131500
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    tf: Mapped[str] = mapped_column(String(8))
    kind: Mapped[str] = mapped_column(String(16), index=True)                       # PULLBACK | SMART_SCALP
    direction: Mapped[str] = mapped_column(String(8))
    bar_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True) # the fire bar's OPEN (UTC)
    bar_close: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    mode: Mapped[str] = mapped_column(String(10))                                   # LIVE | BACKFILL, as the terminal recorded it
    engine: Mapped[str] = mapped_column(String(40))
    entry: Mapped[float | None] = mapped_column(Float, nullable=True)
    sl: Mapped[float | None] = mapped_column(Float, nullable=True)
    tp1: Mapped[float | None] = mapped_column(Float, nullable=True)
    tp2: Mapped[float | None] = mapped_column(Float, nullable=True)
    rr: Mapped[float | None] = mapped_column(Float, nullable=True)
    grade: Mapped[str] = mapped_column(String(8), default="")
    alert: Mapped[str] = mapped_column(Text)                                         # the alert string, verbatim
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class TerminalSignalImmutable(Exception):
    pass


@_sa_event.listens_for(TerminalV18Signal, "before_update")
def _forbid_terminal_signal_edits(mapper, connection, target):
    raise TerminalSignalImmutable(f"terminal_v18_signals is append-only: refusing to edit row {target.id}")


@_sa_event.listens_for(TerminalV18Signal, "before_delete")
def _forbid_terminal_signal_deletes(mapper, connection, target):
    raise TerminalSignalImmutable(f"terminal_v18_signals is append-only: refusing to delete row {target.id}")


# ---------------------------------------------------------------- v5.238 AI CHART WINDOW
# Shyam, 2026-12-01: "one page so I can add any model with an API key … it can read the chart … when I ask entry SL
# TP for gold it analyses and gives entry". Agreed with the bot window the same day: THE AI READS AND EXPLAINS, IT
# NEVER TRADES. Nothing here is a signal: no lane, gate, desk, executor, Telegram path, v7 or the brain reads these
# tables (Iron Rule 1). The key is encrypted at rest (security.encrypt_secret) and never leaves this server.


class AIModelKey(Base):
    """One model a user added: provider, model name and their own API key (encrypted). Deleting a model wipes the
    key and keeps the row, so the plans it wrote keep their author."""

    __tablename__ = "ai_model_keys"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    provider: Mapped[str] = mapped_column(String(24))
    model: Mapped[str] = mapped_column(String(96))
    label: Mapped[str] = mapped_column(String(64), default="")
    base_url: Mapped[str] = mapped_column(String(200), default="")        # only for provider "custom"
    key_enc: Mapped[str] = mapped_column(Text, default="")                # encrypt_secret(); "" once deleted
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    daily_limit: Mapped[int] = mapped_column(Integer, default=50)         # calls per UTC day, set by the user
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_test: Mapped[str] = mapped_column(String(120), default="")       # "OK 12:03 UTC" / "HTTP 401 12:03 UTC"
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AIChatTurn(Base):
    """One question and its answer, with EXACTLY what was sent (the context) — an AI opinion, not a signal."""

    __tablename__ = "ai_chat_turns"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    thread_id: Mapped[str] = mapped_column(String(40), index=True)
    model_key_id: Mapped[int] = mapped_column(Integer, index=True)
    provider: Mapped[str] = mapped_column(String(24))
    model: Mapped[str] = mapped_column(String(96))
    symbol: Mapped[str] = mapped_column(String(32), default="")
    tf: Mapped[str] = mapped_column(String(8), default="")
    question: Mapped[str] = mapped_column(Text)
    context: Mapped[dict] = mapped_column(JSON, default=dict)             # what was sent, with source/time/freshness
    answer: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="OK")         # OK | ERROR | LIMIT | DISABLED
    error: Mapped[str] = mapped_column(String(200), default="")
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    prompt_version: Mapped[str] = mapped_column(String(32), default="")


AI_PLAN_LEVEL_FIELDS = ("side", "entry", "sl", "tp1", "tp2", "symbol", "created_at", "provider", "model", "stamps")


class AIPlan(Base):
    """An entry / SL / TP the model gave — "AI plan - not validated, not a signal". Its levels and the stamps of
    the data it was built on are written once and never edited (ORM guard below); only the outcome fills in, from
    the platform's stored CLOSED candles by fixed rules (services.ai_chart.score_plan)."""

    __tablename__ = "ai_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    turn_id: Mapped[int] = mapped_column(Integer, index=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    model_key_id: Mapped[int] = mapped_column(Integer, index=True)
    provider: Mapped[str] = mapped_column(String(24))
    model: Mapped[str] = mapped_column(String(96), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    tf: Mapped[str] = mapped_column(String(8), default="")
    side: Mapped[str] = mapped_column(String(8))
    entry: Mapped[float | None] = mapped_column(Float, nullable=True)
    sl: Mapped[float | None] = mapped_column(Float, nullable=True)
    tp1: Mapped[float | None] = mapped_column(Float, nullable=True)
    tp2: Mapped[float | None] = mapped_column(Float, nullable=True)
    # ACCEPTED (scored) | REFUSED_STALE (data not LIVE: never scored) | INVALID (levels failed the checks)
    verdict: Mapped[str] = mapped_column(String(16), index=True)
    verdict_reason: Mapped[str] = mapped_column(String(200), default="")
    bias_at_plan: Mapped[str] = mapped_column(String(24), default="")    # validated bias when the plan was made
    stamps: Mapped[dict] = mapped_column(JSON, default=dict)             # last closed bar per tf, bias + freshness, news
    outcome: Mapped[str] = mapped_column(String(24), default="WAITING")  # WAITING | OPEN | TP1 | SL | NO_FILL | EXPIRED | DATA_HOLE
    r: Mapped[float | None] = mapped_column(Float, nullable=True)
    entered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    scored_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AIPlanImmutable(Exception):
    pass


@_sa_event.listens_for(AIPlan, "before_update")
def _forbid_ai_plan_level_edits(mapper, connection, target):
    state = sa_inspect(target)
    for f in AI_PLAN_LEVEL_FIELDS:
        if state.attrs[f].history.has_changes():
            raise AIPlanImmutable(f"ai_plans.{f} is written once: refusing to edit plan {target.id}")


@_sa_event.listens_for(AIPlan, "before_delete")
def _forbid_ai_plan_deletes(mapper, connection, target):
    raise AIPlanImmutable(f"ai_plans is append-only: refusing to delete plan {target.id}")
