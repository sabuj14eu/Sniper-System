from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy import event as _sa_event
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.user import utcnow

# Per-user Telegram notification toggles, all on by default.
TELEGRAM_EVENTS = [
    "buy", "sell", "pending", "close", "partial_close", "tp", "sl",
    "daily_report", "weekly_report", "monthly_report",
    "news_alert", "system_alert", "subscription_reminder",
    "live_opportunity",   # v5.82 — proximity alerts from the live board (append-only)
    "session_cards",      # v5.102 — the session's 1–3 pending-order cards (append-only)
    "sensor_watch",       # v5.257 — WATCH ONLY: a new MT5 sensor EA signal, traded by nobody here (append-only)
    "early_move",         # v5.289 — Asset Radar: an asset entered PREPARING / BREAKOUT WATCH / MOVING (append-only)
    "investment_plan",    # v5.322 — the card of the user's OWN saved Investment Plan (entry, SL, TP, duration); not a signal (append-only)
]

NOTIFICATION_TYPES = [
    "trade_opened", "trade_closed", "sl_hit", "tp_hit", "margin_warning",
    "bot_offline", "server_restart", "subscription_expiry", "security", "system",
    "live_opportunity", "session_cards",
    "registration",       # v5.223 — a new registration awaits an admin's decision (append-only)
    "early_move",         # v5.289 — Asset Radar attention (append-only)
]


class TelegramSettings(Base):
    __tablename__ = "telegram_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    bot_token_enc: Mapped[str] = mapped_column(String(500), default="")
    chat_id: Mapped[str] = mapped_column(String(64), default="")
    events: Mapped[dict] = mapped_column(JSON, default=lambda: {e: True for e in TELEGRAM_EVENTS})
    verified: Mapped[bool] = mapped_column(Boolean, default=False)


class NotificationPrefs(Base):
    __tablename__ = "notification_prefs"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    email_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    sms_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    telegram_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    push_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    sms_trade_alerts: Mapped[bool] = mapped_column(Boolean, default=False)
    sms_security_alerts: Mapped[bool] = mapped_column(Boolean, default=True)
    sms_login_alerts: Mapped[bool] = mapped_column(Boolean, default=False)
    sms_subscription_reminders: Mapped[bool] = mapped_column(Boolean, default=True)


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    type: Mapped[str] = mapped_column(String(32))  # one of NOTIFICATION_TYPES
    title: Mapped[str] = mapped_column(String(255))
    body: Mapped[str] = mapped_column(Text, default="")
    read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class Ticket(Base):
    __tablename__ = "tickets"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    subject: Mapped[str] = mapped_column(String(255))
    category: Mapped[str] = mapped_column(String(32), default="support")
    # support|bug|feature|billing|remote_assistance
    status: Mapped[str] = mapped_column(String(16), default="open", index=True)  # open|answered|closed
    priority: Mapped[str] = mapped_column(String(16), default="normal")  # low|normal|high|urgent
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    messages = relationship("TicketMessage", back_populates="ticket", cascade="all, delete-orphan")


class TicketMessage(Base):
    __tablename__ = "ticket_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id"), index=True)
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    is_staff: Mapped[bool] = mapped_column(Boolean, default=False)
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    ticket = relationship("Ticket", back_populates="messages")


class CMSPost(Base):
    __tablename__ = "cms_posts"

    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(String(24), index=True)
    # blog|news|tutorial|faq|documentation|changelog|announcement|banner
    title: Mapped[str] = mapped_column(String(255))
    slug: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    body: Mapped[str] = mapped_column(Text, default="")
    published: Mapped[bool] = mapped_column(Boolean, default=False)
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ApiKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    label: Mapped[str] = mapped_column(String(120), default="")
    prefix: Mapped[str] = mapped_column(String(16))
    key_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    permissions: Mapped[list] = mapped_column(JSON, default=lambda: ["read"])  # read|write
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class WebhookLog(Base):
    __tablename__ = "webhook_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(32))  # brain|tradingview|user
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    endpoint: Mapped[str] = mapped_column(String(255), default="")
    status_code: Mapped[int] = mapped_column(Integer, default=200)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class Broker(Base):
    __tablename__ = "brokers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    servers: Mapped[list] = mapped_column(JSON, default=list)
    supported_symbols: Mapped[list] = mapped_column(JSON, default=list)
    health: Mapped[str] = mapped_column(String(16), default="unknown")  # ok|degraded|down|unknown
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class ServerNode(Base):
    __tablename__ = "server_nodes"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    role: Mapped[str] = mapped_column(String(24))  # app|trading|redis|database|storage|queue|worker|cron
    status: Mapped[str] = mapped_column(String(16), default="unknown")  # ok|degraded|down|unknown
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class FeatureFlag(Base):
    __tablename__ = "feature_flags"

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(64), unique=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    description: Mapped[str] = mapped_column(String(255), default="")


class SystemSetting(Base):
    __tablename__ = "system_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(64), unique=True)
    value: Mapped[str] = mapped_column(Text, default="")


class RegistrationAttempt(Base):
    """v5.224 — one row per registration form post the guard judged
    (services/reg_guard.py): the accepted ones and every refusal with its
    reason. This is the admin's witness of who is knocking; it grants nothing.
    `user_id` is a plain number, not a foreign key: the log outlives a deleted
    account. A refused post writes this row and NOTHING else — no user, no
    email, no notice."""

    __tablename__ = "registration_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    ip: Mapped[str] = mapped_column(String(64), default="", index=True)
    email: Mapped[str] = mapped_column(String(255), default="")
    email_domain: Mapped[str] = mapped_column(String(255), default="")
    outcome: Mapped[str] = mapped_column(String(16), default="rejected")   # accepted | rejected
    reason: Mapped[str] = mapped_column(String(32), default="", index=True)
    nonce: Mapped[str] = mapped_column(String(40), default="", index=True)
    user_agent: Mapped[str] = mapped_column(String(255), default="")
    detail: Mapped[str] = mapped_column(String(255), default="")
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Incident(Base):
    """🛠 ENGINEERING INCIDENT (v5.00, observability milestone Part 1).

    Opened by a deterministic WATCHER, never by a human guess and never
    by AI. One incident per (check, service) while a fault persists —
    the watcher updates it rather than opening a second — and the same
    watcher RESOLVES it when the condition recovers, stamping when.

    The bot-side agent fills root_cause / fix_ref / tests_summary through
    an authenticated ingest route, so the UI shows what was found, what
    changed and what the tests said. APPROVE/REJECT here flips STATUS
    ONLY: this platform has no deploy path, no SSH and no call into the
    boxes — the bot-side ceremony stays the only way code reaches
    production (Iron Rule 1).
    """

    __tablename__ = "incidents"

    id: Mapped[int] = mapped_column(primary_key=True)
    public_id: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    severity: Mapped[str] = mapped_column(String(8), default="MED")      # LOW|MED|HIGH
    status: Mapped[str] = mapped_column(String(20), default="OPEN", index=True)
    check_name: Mapped[str] = mapped_column(String(64), index=True)
    service: Mapped[str] = mapped_column(String(32), default="", index=True)
    symbol: Mapped[str] = mapped_column(String(32), default="")
    tf: Mapped[str] = mapped_column(String(8), default="")
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    title: Mapped[str] = mapped_column(String(255), default="")
    evidence: Mapped[str] = mapped_column(Text, default="")
    root_cause: Mapped[str] = mapped_column(Text, default="")
    fix_ref: Mapped[str] = mapped_column(String(255), default="")
    tests_summary: Mapped[str] = mapped_column(Text, default="")
    approved_by: Mapped[str] = mapped_column(String(64), default="")
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SoakSnapshot(Base):
    """v5.31 — ONE IMMUTABLE RECORD of the soak board, per `--record`.

    Shyam's architecture (2026-09-05): `/soak` is the live view;
    `scripts.soak_report --record` creates a historical snapshot;
    `/admin/soak-history` reads them. Each record carries when, which
    soak period and day, every one of the seven questions with its
    state and findings, and the identity of the system that produced it
    (platform version + commit, schema verdict, reporter identities,
    council state). APPEND-ONLY: no route updates or deletes a row, and
    a test asserts none exists. Evidence that can be edited is not
    evidence.
    """

    __tablename__ = "soak_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    actor: Mapped[str] = mapped_column(String(64), default="")
    soak_state: Mapped[str] = mapped_column(String(16), default="")      # NOT_STARTED|RUNNING|COMPLETE
    soak_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    soak_day: Mapped[int | None] = mapped_column(Integer, nullable=True)
    window_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    window_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    app_version: Mapped[str] = mapped_column(String(16), default="")
    git_commit: Mapped[str] = mapped_column(String(64), default="")
    schema_state: Mapped[str] = mapped_column(String(16), default="")
    identity: Mapped[dict] = mapped_column(JSON, default=dict)   # reporters, council, schema detail
    summary: Mapped[str] = mapped_column(String(255), default="")
    counts: Mapped[dict] = mapped_column(JSON, default=dict)
    dims: Mapped[list] = mapped_column(JSON, default=list)       # the seven questions, verbatim
    rule: Mapped[str] = mapped_column(String(24), default="soak-v1")


class EngineeringCheck(Base):
    """The health board's rows. One per watcher; last run wins.

    GREEN/AMBER/RED is the watcher's own deterministic verdict. A check
    that has never run renders as such — never GREEN by default, because
    a board that is green before it has looked is the health-endpoint lie
    this system was built against (Iron Rule 5).
    """

    __tablename__ = "engineering_checks"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(8), default="UNKNOWN")     # GREEN|AMBER|RED|UNKNOWN
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    detail: Mapped[str] = mapped_column(Text, default="")
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)


class WatcherAlert(Base):
    """v5.294 — ONE RED EPISODE of one watcher, followed until it recovers (`services/watcher_alerts.py`).

    Opened when a watcher's board row reads RED and no episode is open for it; closed (state RECOVERED) after
    CLEAR_STREAK consecutive GREEN/AMBER reads. UNKNOWN never closes one. This is the notification layer's own
    memory: it holds what the watcher SAID and what the admin was TOLD, never a verdict of its own, and nothing
    here feeds back into a watcher, an incident or a trading decision. `storm_of` is the id of the episode whose
    STORM message also named this one (4 or more opened in the same evaluation are told in one message).
    New TABLE (create_all); no column is added to an existing table."""

    __tablename__ = "watcher_alerts"

    id: Mapped[int] = mapped_column(primary_key=True)
    watcher: Mapped[str] = mapped_column(String(64), index=True)
    state: Mapped[str] = mapped_column(String(12), default="OPEN", index=True)      # OPEN | RECOVERED
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    detail_at_open: Mapped[str] = mapped_column(Text, default="")
    incident_public_id: Mapped[str] = mapped_column(String(16), default="")         # "" = the watcher opened no incident
    last_status: Mapped[str] = mapped_column(String(8), default="RED")
    last_detail: Mapped[str] = mapped_column(Text, default="")
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    clear_streak: Mapped[int] = mapped_column(Integer, default=0)
    unknown_told: Mapped[bool] = mapped_column(Boolean, default=False)
    reminders: Mapped[int] = mapped_column(Integer, default=0)
    last_reminder_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    acked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    acked_by: Mapped[int | None] = mapped_column(Integer, nullable=True)            # a user id; a number, not a foreign key
    recovered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    recovered_to: Mapped[str] = mapped_column(String(8), default="")
    storm_of: Mapped[int | None] = mapped_column(Integer, nullable=True)


class AlertMessage(Base):
    """v5.294 — THE OUTBOX of the RED alerts: one row per message per recipient, with what happened to it.

    PENDING until Telegram answered ok (SENT) or the bounded retries are spent (FAILED). UNCERTAIN = the request
    left and no answer came: it may have arrived, so it is repeated exactly once and says so in its first line.
    `last_error` holds a failure CLASS (`HTTP 403`, `no answer (ReadTimeout)`): never a token, never a chat id.
    New TABLE (create_all); no column is added to an existing table."""

    __tablename__ = "alert_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    alert_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String(12), default="OPEN")    # OPEN|REMINDER|UPDATE|CHANGE|RECOVERED|STORM|DAILY|TEST
    user_id: Mapped[int] = mapped_column(Integer, index=True)        # the recipient
    text: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    state: Mapped[str] = mapped_column(String(12), default="PENDING", index=True)   # PENDING|SENT|UNCERTAIN|FAILED
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_try_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str] = mapped_column(String(160), default="")
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CompareReport(Base):
    """ONE SUMMARY of one run of `agents/mt5_reporter/mt5_compare.py --report`: the outside witness's
    word, as it sent it (`POST /api/v1/heartbeat/compare-report`). Counts and a verdict; NO BARS, and no
    column that could hold one. APPEND-ONLY: one route inserts, no route updates or deletes, and the
    Engineering check `mt5_outside_witness` reads the newest row per MT5 login.

    Two clocks, kept apart: `received_at` is THIS platform's clock when the row was stored and is the one
    staleness is measured on; `started_at` / `finished_at` are the Windows box's own. `by_admin` is whether
    the key's owner was an admin at receipt: the board judges only those rows, because every registered
    user may hold a write key and one of them must not be able to turn a fleet check green or red.
    `served_sha256` is the hash of the tool file this deployment served at receipt (history); the check
    compares `tool_sha256` with what the deployment serves when it LOOKS.
    New TABLE (create_all); no column is added to an existing table."""

    __tablename__ = "compare_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    by_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    tool_version: Mapped[str] = mapped_column(String(16), default="")
    tool_sha256: Mapped[str] = mapped_column(String(64), default="")
    served_sha256: Mapped[str] = mapped_column(String(64), default="")
    reporter_version: Mapped[str] = mapped_column(String(16), default="")
    reporter_sha256: Mapped[str] = mapped_column(String(64), default="")
    mt5_login: Mapped[str] = mapped_column(String(32), default="", index=True)
    windows: Mapped[list] = mapped_column(JSON, default=list)       # labels only: "newest", "past 7 days A..B"
    scope: Mapped[dict] = mapped_column(JSON, default=dict)         # symbols, tfs, bars_asked, tolerance_points as run
    series: Mapped[int] = mapped_column(Integer, default=0)
    n_match: Mapped[int] = mapped_column(Integer, default=0)
    n_differences: Mapped[int] = mapped_column(Integer, default=0)
    n_not_compared: Mapped[int] = mapped_column(Integer, default=0)
    bars_compared: Mapped[int] = mapped_column(Integer, default=0)
    identical: Mapped[int] = mapped_column(Integer, default=0)
    missing: Mapped[int] = mapped_column(Integer, default=0)
    extra: Mapped[int] = mapped_column(Integer, default=0)
    different: Mapped[int] = mapped_column(Integer, default=0)
    shifted: Mapped[int] = mapped_column(Integer, default=0)
    clock_status: Mapped[str] = mapped_column(String(24), default="")   # AGREE | DISAGREE | CANNOT MEASURE
    verdict: Mapped[str] = mapped_column(String(48), default="")        # MATCH | DIFFERENCES FOUND | NOT COMPARABLE | ...
    verdict_text: Mapped[str] = mapped_column(Text, default="")
    exit_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ExecutorState(Base):
    """v5.161 — the v18 executor's own guard state as its /health reports it,
    carried by the Windows reporter on the VPS heartbeat (`executor_health`).
    APPEND-ONLY: one row per CHANGE of (kill_switch, kill_kind, kill_reason,
    global_stop, git_commit, fetch_error); the standing row's last_seen_at is
    bumped while nothing changed. This is the trip ledger behind the
    kill-switch card. The platform never clears a switch (Iron Rule 1).
    New TABLE (create_all); no column is added to an existing table."""

    __tablename__ = "executor_states"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    account_login: Mapped[str] = mapped_column(String(32), default="", index=True)
    kill_switch: Mapped[bool] = mapped_column(Boolean, default=False)
    kill_kind: Mapped[str] = mapped_column(String(24), default="")      # daily_loss | drift | admin | account | ""
    kill_reason: Mapped[str] = mapped_column(String(255), default="")
    kill_tripped_at: Mapped[str] = mapped_column(String(40), default="")   # as the executor stamped it
    kill_rearmed_at: Mapped[str] = mapped_column(String(40), default="")
    global_stop: Mapped[str] = mapped_column(String(16), default="")
    trades_today: Mapped[int] = mapped_column(Integer, default=0)
    pnl_pct_today: Mapped[float | None] = mapped_column(Float, nullable=True)
    git_commit: Mapped[str] = mapped_column(String(64), default="")
    service_version: Mapped[str] = mapped_column(String(64), default="")
    fetch_error: Mapped[str] = mapped_column(String(255), default="")
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LiveOppState(Base):
    """v5.82 — one row per SETUP the live board has seen (services/live_opps).
    The key is (symbol, source, order type, entry) so a moved level is a new
    setup. The row is the ONLY memory behind the Telegram transition rule:
    a page render never writes here and never sends — only the sweeper
    reconciles, so refreshing a page can never duplicate an alert."""
    __tablename__ = "live_opp_states"

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    source: Mapped[str] = mapped_column(String(16))          # PINE | BOT | AI
    order_type: Mapped[str] = mapped_column(String(16), default="")
    entry: Mapped[float | None] = mapped_column(Float, nullable=True)
    sl: Mapped[float | None] = mapped_column(Float, nullable=True)
    tp1: Mapped[float | None] = mapped_column(Float, nullable=True)
    tp2: Mapped[float | None] = mapped_column(Float, nullable=True)
    state: Mapped[str] = mapped_column(String(16), default="")   # FAR|APPROACHING|NEAR|AT ZONE
    alive: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    first_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_alert_state: Mapped[str] = mapped_column(String(16), default="")
    last_alert_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    death_alerted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    invalid_reason: Mapped[str] = mapped_column(String(240), default="")
    fingerprint: Mapped[str] = mapped_column(String(32), default="")
    transitions: Mapped[list] = mapped_column(JSON, default=list)


class QuarantinedRow(Base):
    """v5.241 (audit DB-17) — the ARCHIVE a maintenance tool moves a row into instead of deleting it.

    One generic table: `source_table` + `source_pk` say where the row lived, `row` is the WHOLE row as it was
    read (every column, datetimes as ISO text), `batch` groups one run so it can be put back as a unit
    (`scripts/quarantine_seed.py --restore BATCH`), `reason` and `actor` say why and who.

    APPEND-ONLY: a row here is the only remaining copy of something taken out of a live table, so the ORM
    refuses to edit or delete it. A restore copies the rows back and LEAVES them here — the archive is the
    record that the quarantine happened. NO PAGE READS THIS TABLE: quarantined rows are out of every
    statistic by construction. New TABLE (create_all); no column is added to an existing table."""

    __tablename__ = "quarantined_rows"
    __table_args__ = (UniqueConstraint("batch", "source_table", "source_pk", name="uq_quarantined_row"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    batch: Mapped[str] = mapped_column(String(64), index=True)
    source_table: Mapped[str] = mapped_column(String(64), index=True)
    source_pk: Mapped[int] = mapped_column(Integer, index=True)
    row: Mapped[dict] = mapped_column(JSON)
    reason: Mapped[str] = mapped_column(Text, default="")
    quarantined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    actor: Mapped[str] = mapped_column(String(64), default="")


class QuarantineImmutable(Exception):
    pass


@_sa_event.listens_for(QuarantinedRow, "before_update")
def _forbid_quarantine_edits(mapper, connection, target):
    raise QuarantineImmutable(f"quarantined_rows is append-only: refusing to edit row {target.id}")


@_sa_event.listens_for(QuarantinedRow, "before_delete")
def _forbid_quarantine_deletes(mapper, connection, target):
    raise QuarantineImmutable(f"quarantined_rows is append-only: refusing to delete row {target.id}")


class Mt5CalendarValue(Base):
    """MT5 ECONOMIC-CALENDAR VALUES as the MQL5 service `BBCalendarExport` wrote them and
    `mt5_calendar_push.py` posted them (`POST /api/v1/calendar/mt5-actuals`). Stored BESIDE the news feed
    (`economic_events`), never in it: the feed's own `actual` is untouched and nothing here is read by any
    gate or decision (news_state, news_lens) -- display and evidence only.

    APPEND-ONLY: one route inserts, none updates or deletes. A value that CHANGES (the actual arrives, a
    previous is revised) is a NEW row; an identical re-push stores nothing. The newest row of a `value_id` is
    the current reading; older rows are the history of what MT5 said and when we heard it.

    ABSENT IS NOT ZERO: `actual` / `forecast` / `previous` / `revised_previous` are strings, NULL when MT5
    had no value (MqlCalendarValue LONG_MIN), "0" when MT5 said zero.

    A CLOCK NEEDS TWO WITNESSES: `server_epoch` is MT5's raw trade-server stamp (wall clock rendered as a
    Unix value) and `gmt_offset_s` is TimeGMT-TimeTradeServer at write time, both kept as sent. `time_utc` is
    derived here and is NULL (clock_status UNVERIFIED) when the row's own offset and the platform's broker
    calendar disagree, or the stamp sits inside a clock-change window: never guessed.
    `received_at` is THIS platform's clock when the row was stored; `written_gmt` is the Windows box's.
    New TABLE (create_all); no column is added to an existing table."""

    __tablename__ = "mt5_calendar_values"

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(8), default="mt5")
    value_id: Mapped[str] = mapped_column(String(24), index=True)
    event_id: Mapped[str] = mapped_column(String(24), default="")
    server_epoch: Mapped[int] = mapped_column(Integer)
    gmt_offset_s: Mapped[int] = mapped_column(Integer)
    written_gmt: Mapped[int] = mapped_column(Integer)
    time_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    clock_status: Mapped[str] = mapped_column(String(24), default="")      # AGREE | CONVERTED_BY_CALENDAR | UNVERIFIED
    clock_note: Mapped[str] = mapped_column(String(160), default="")
    country: Mapped[str] = mapped_column(String(8), default="")
    currency: Mapped[str] = mapped_column(String(8), default="", index=True)
    title: Mapped[str] = mapped_column(String(255), default="")
    importance: Mapped[str] = mapped_column(String(12), default="")        # NONE | LOW | MODERATE | HIGH
    unit: Mapped[str] = mapped_column(String(16), default="")
    multiplier: Mapped[str] = mapped_column(String(8), default="")
    actual: Mapped[str | None] = mapped_column(String(32), nullable=True)
    forecast: Mapped[str | None] = mapped_column(String(32), nullable=True)
    previous: Mapped[str | None] = mapped_column(String(32), nullable=True)
    revised_previous: Mapped[str | None] = mapped_column(String(32), nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    tool_version: Mapped[str] = mapped_column(String(16), default="")
