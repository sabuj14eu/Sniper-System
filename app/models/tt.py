"""TRADING TERMINAL tables (tt_*), v5.306 — the platform's own trading workspace.

WHAT THIS IS. Shyam, 28 Dec 2026: a terminal inside SignalMesh, like MetaTrader 5 — connect a broker account, see
live prices and positions, place and manage manual orders, and a master Algo switch with per-strategy permissions.
"do not worry about old rules sir": until this release NOTHING in this repository could send an order (CLAUDE.md,
Iron Rule 1). That rule now has ONE named exception, and these tables are all of it.

WHO WRITES WHAT.
- The BROWSER never reaches a broker. It writes an INTENT (`tt_commands`), after the risk engine has judged it.
- The BRIDGE (`agents/terminal_bridge/`, a Windows service beside MetaTrader 5) is the only thing that speaks to a
  broker. It asks this platform for work, does it, and reports what the BROKER answered.
- A command is CONFIRMED only by the broker's own return code, carried here by the bridge. Nothing on this side
  ever assumes an execution.

THE PASSWORD. `tt_accounts.secret_sealed` is locked IN THE USER'S BROWSER to the bridge's public key (ECDH P-256,
HKDF-SHA256, AES-256-GCM). This platform stores it and cannot open it: no key that opens it exists on the Linux box,
in `.env`, in a backup or in a log.

TIMES. `*_at` columns are this platform's clock (UTC). Columns named `time` / `time_msc` / `server_now` are the
BROKER'S SERVER TIME exactly as MetaTrader gives it (seconds on the broker's own wall clock). They are shown as
"server time" and are never converted here: one number cannot separate "the clock is +3h" from "this is an hour old"
(CLAUDE.md, A CLOCK NEEDS TWO WITNESSES). Staleness is measured by the bridge's own stopwatch, never from these.

MIGRATION: new tables only (`create_all` makes them at the first start). No column is added to an existing table.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, BigInteger, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.user import utcnow

# One name for the SQLite test database and Postgres: a broker ticket does not fit 32 bits.
_Big = BigInteger().with_variant(Integer, "sqlite")


class TTBridge(Base):
    """An execution service: one Windows process that owns MetaTrader terminals. Enrolled by an admin."""
    __tablename__ = "tt_bridges"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)       # sha256 of the token; the token is shown once
    token_prefix: Mapped[str] = mapped_column(String(16), default="")
    # The key passwords are sealed to. `public_key` is used ONLY after an admin has compared its fingerprint with the
    # one the bridge printed on its own screen (`key_confirmed`). A different key arriving later is held in
    # `pending_*` and seals nothing until it is confirmed the same way: two witnesses, not one.
    public_key: Mapped[str] = mapped_column(String(200), default="")
    key_fingerprint: Mapped[str] = mapped_column(String(64), default="")
    key_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    pending_public_key: Mapped[str] = mapped_column(String(200), default="")
    pending_fingerprint: Mapped[str] = mapped_column(String(64), default="")
    version: Mapped[str] = mapped_column(String(32), default="")
    host: Mapped[str] = mapped_column(String(120), default="")
    simulated: Mapped[bool] = mapped_column(Boolean, default=False)        # a made-up broker (tests, a developer's desk)
    info: Mapped[dict] = mapped_column(JSON, default=dict)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class TTAccount(Base):
    """A broker account a user connected. Balance and positions are NOT here: see `tt_state`."""
    __tablename__ = "tt_accounts"
    __table_args__ = (Index("ix_tt_accounts_user", "user_id"), Index("ix_tt_accounts_bridge", "bridge_id"))

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    bridge_id: Mapped[int | None] = mapped_column(ForeignKey("tt_bridges.id"), nullable=True)
    label: Mapped[str] = mapped_column(String(80), default="")
    broker: Mapped[str] = mapped_column(String(80), default="")
    platform: Mapped[str] = mapped_column(String(8), default="MT5")
    server: Mapped[str] = mapped_column(String(80), default="")
    login: Mapped[str] = mapped_column(String(32), default="")
    claimed_type: Mapped[str] = mapped_column(String(8), default="demo")   # what the USER said: demo|live. Decides nothing.

    secret_sealed: Mapped[str] = mapped_column(Text, default="")           # '' = no credential held
    secret_fp: Mapped[str] = mapped_column(String(64), default="")         # fingerprint of the bridge key it is sealed to
    secret_set_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cred_revision: Mapped[int] = mapped_column(Integer, default=0)         # moves on every change, so the bridge forgets the old one

    desired: Mapped[str] = mapped_column(String(16), default="disconnected")   # connected|disconnected (the user's wish)
    # What the BRIDGE says: never|connecting|connected|login_failed|lost|disconnected|no_terminal|error
    conn_status: Mapped[str] = mapped_column(String(16), default="never")
    conn_detail: Mapped[str] = mapped_column(String(300), default="")
    # What the BROKER says (account_info): 0 demo, 1 contest, 2 real. NULL = never reported = NOT KNOWN.
    broker_trade_mode: Mapped[int | None] = mapped_column(Integer, nullable=True)
    broker_company: Mapped[str] = mapped_column(String(120), default="")
    broker_server: Mapped[str] = mapped_column(String(80), default="")
    broker_name: Mapped[str] = mapped_column(String(120), default="")
    currency: Mapped[str] = mapped_column(String(8), default="")
    leverage: Mapped[int | None] = mapped_column(Integer, nullable=True)
    simulated: Mapped[bool] = mapped_column(Boolean, default=False)

    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)      # newest state push
    last_connected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    viewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)         # a browser is looking

    # The two switches. Neither one ever closes, cancels or changes anything at the broker.
    algo_on: Mapped[bool] = mapped_column(Boolean, default=False)
    emergency_stop: Mapped[bool] = mapped_column(Boolean, default=False)
    emergency_reason: Mapped[str] = mapped_column(String(200), default="")
    # After a lost link, automated orders stay blocked until one full state (account + positions + orders) has
    # arrived again. Set when the link is found lost, cleared by that state.
    needs_reconcile: Mapped[bool] = mapped_column(Boolean, default=True)

    risk: Mapped[dict] = mapped_column(JSON, default=dict)                 # see services/tt/risk.py DEFAULTS
    watch: Mapped[list] = mapped_column(JSON, default=list)                # market watch symbols, in the user's order
    chart: Mapped[dict] = mapped_column(JSON, default=dict)                # {"symbol":..,"tf":..,"at":iso}: what the chart shows now
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class TTState(Base):
    """The newest picture of one account, overwritten by the bridge. Each part has the time it ARRIVED here."""
    __tablename__ = "tt_state"

    account_id: Mapped[int] = mapped_column(ForeignKey("tt_accounts.id"), primary_key=True)
    seq: Mapped[int] = mapped_column(_Big, default=0)
    account: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    account_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    positions: Mapped[list | None] = mapped_column(JSON, nullable=True)
    positions_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    orders: Mapped[list | None] = mapped_column(JSON, nullable=True)
    orders_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    quotes: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    quotes_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    symbols: Mapped[dict | None] = mapped_column(JSON, nullable=True)      # broker's contract rules per symbol
    symbols_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    all_symbols: Mapped[list | None] = mapped_column(JSON, nullable=True)  # every name the broker offers (for "add symbol")
    server_now: Mapped[int | None] = mapped_column(_Big, nullable=True)    # broker server seconds: the newest quote's time
    terminal: Mapped[dict | None] = mapped_column(JSON, nullable=True)     # terminal_info: connected, trade_allowed, ping
    # When the broker's deal history last ARRIVED (an empty list counts). NULL = today's loss is NOT KNOWN,
    # and a limit that cannot be checked refuses.
    history_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TTBars(Base):
    """The chart's bars for one (account, symbol, timeframe), as the broker gives them. A display cache: nothing
    reads it but the chart, and it is never copied into `candles`."""
    __tablename__ = "tt_bars"
    __table_args__ = (UniqueConstraint("account_id", "symbol", "tf", name="uq_tt_bars"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("tt_accounts.id"))
    symbol: Mapped[str] = mapped_column(String(32))
    tf: Mapped[str] = mapped_column(String(4))
    bars: Mapped[list] = mapped_column(JSON, default=list)                 # [[server_time, o, h, l, c, tick_volume], ...]
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TTLive(Base):
    """5.317 — the newest end of the chart a person has open: the forming bar (and the one before it) with the quote
    they were read beside, sent by the service a few times a second between two state messages. ONE row per account,
    overwritten. A display cache like `tt_bars`: only the chart reads it; no check, no limit and no order ever does,
    and it does not keep the link LIVE (only a state message can)."""
    __tablename__ = "tt_live"

    account_id: Mapped[int] = mapped_column(ForeignKey("tt_accounts.id"), primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), default="")
    tf: Mapped[str] = mapped_column(String(4), default="")
    bars: Mapped[list] = mapped_column(JSON, default=list)                 # the newest rows of the chart, at most 3
    tick: Mapped[dict | None] = mapped_column(JSON, nullable=True)         # {bid, ask, last, time, time_msc}: broker's own
    book: Mapped[list | None] = mapped_column(JSON, nullable=True)         # depth of market: [[side, price, volume], ...]
    book_state: Mapped[str] = mapped_column(String(16), default="")        # "" not asked · ok · none (the broker gave no book)
    book_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    n: Mapped[int] = mapped_column(_Big, default=0)                        # the service's own count of these messages
    at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)   # when it ARRIVED here


class TTCommand(Base):
    """One order intent and everything that happened to it. Rows are never deleted.

    status:  REFUSED   the risk engine said no (never left this platform)
             QUEUED    accepted here, waiting for the bridge
             SENT      the bridge took it (handed out exactly once)
             CONFIRMED the broker answered DONE / PLACED
             PARTIAL   the broker filled part of it (`fill_volume` says how much)
             REJECTED  the broker refused (`broker_retcode`, `status_detail`)
             EXPIRED   nobody took it in time; it will never be sent
             NOT_EXECUTED  the bridge refused it on its own guards, or proved the broker never received it
             UNKNOWN   the bridge took it and the answer was lost; it stays UNKNOWN until the broker's own
                       history settles it. Never shown as a success.
    """
    __tablename__ = "tt_commands"
    __table_args__ = (UniqueConstraint("account_id", "client_id", name="uq_tt_commands_client"),
                      Index("ix_tt_commands_account_status", "account_id", "status"),
                      Index("ix_tt_commands_account_created", "account_id", "created_at"))

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("tt_accounts.id"))
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    client_id: Mapped[str] = mapped_column(String(64))                     # the browser's own id: one click, one order
    # open | pending | modify | close | cancel | modify_order
    kind: Mapped[str] = mapped_column(String(16))
    symbol: Mapped[str] = mapped_column(String(32), default="")
    side: Mapped[str] = mapped_column(String(4), default="")               # BUY|SELL
    order_type: Mapped[str] = mapped_column(String(20), default="")        # MARKET|BUY_LIMIT|...|SELL_STOP_LIMIT
    volume: Mapped[float | None] = mapped_column(Float, nullable=True)
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    stoplimit: Mapped[float | None] = mapped_column(Float, nullable=True)
    sl: Mapped[float | None] = mapped_column(Float, nullable=True)
    tp: Mapped[float | None] = mapped_column(Float, nullable=True)
    expire_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)   # NULL = good till cancelled
    deviation: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ticket: Mapped[int | None] = mapped_column(_Big, nullable=True)        # the position / order it acts on
    source: Mapped[str] = mapped_column(String(16), default="manual")      # manual|strategy|bulk
    strategy_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    batch: Mapped[str] = mapped_column(String(40), default="")             # a close-all / cancel-all shares one batch id
    risk: Mapped[dict] = mapped_column(JSON, default=dict)                 # the numbers and the verdict AT DECISION TIME
    status: Mapped[str] = mapped_column(String(16), default="QUEUED")
    status_detail: Mapped[str] = mapped_column(String(400), default="")
    broker_retcode: Mapped[int | None] = mapped_column(Integer, nullable=True)
    broker_order: Mapped[int | None] = mapped_column(_Big, nullable=True)
    broker_deal: Mapped[int | None] = mapped_column(_Big, nullable=True)
    fill_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    fill_volume: Mapped[float | None] = mapped_column(Float, nullable=True)
    broker: Mapped[dict] = mapped_column(JSON, default=dict)               # the bridge's whole answer
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TTDeal(Base):
    """The broker's own deal history, one row per deal ticket. Written only from what the broker returned."""
    __tablename__ = "tt_deals"
    __table_args__ = (UniqueConstraint("account_id", "ticket", name="uq_tt_deals"), Index("ix_tt_deals_account_time", "account_id", "time"))

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("tt_accounts.id"))
    ticket: Mapped[int] = mapped_column(_Big)
    order: Mapped[int | None] = mapped_column(_Big, nullable=True)
    position_id: Mapped[int | None] = mapped_column(_Big, nullable=True)
    time: Mapped[int] = mapped_column(_Big, default=0)                     # broker server seconds
    time_msc: Mapped[int | None] = mapped_column(_Big, nullable=True)
    type: Mapped[str] = mapped_column(String(16), default="")              # BUY|SELL|BALANCE|CREDIT|...
    entry: Mapped[str] = mapped_column(String(8), default="")              # IN|OUT|INOUT|OUT_BY|''
    symbol: Mapped[str] = mapped_column(String(32), default="")
    volume: Mapped[float] = mapped_column(Float, default=0.0)
    price: Mapped[float] = mapped_column(Float, default=0.0)
    profit: Mapped[float] = mapped_column(Float, default=0.0)
    commission: Mapped[float] = mapped_column(Float, default=0.0)
    swap: Mapped[float] = mapped_column(Float, default=0.0)
    fee: Mapped[float] = mapped_column(Float, default=0.0)
    magic: Mapped[int | None] = mapped_column(_Big, nullable=True)
    comment: Mapped[str] = mapped_column(String(64), default="")
    reason: Mapped[str] = mapped_column(String(16), default="")
    command_id: Mapped[int | None] = mapped_column(Integer, nullable=True) # from the order comment this terminal wrote
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class TTHistOrder(Base):
    """The broker's own order history (filled, cancelled, expired, rejected), one row per order ticket."""
    __tablename__ = "tt_hist_orders"
    __table_args__ = (UniqueConstraint("account_id", "ticket", name="uq_tt_hist_orders"), Index("ix_tt_hist_orders_account_time", "account_id", "time_done"))

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("tt_accounts.id"))
    ticket: Mapped[int] = mapped_column(_Big)
    position_id: Mapped[int | None] = mapped_column(_Big, nullable=True)
    time_setup: Mapped[int] = mapped_column(_Big, default=0)
    time_done: Mapped[int] = mapped_column(_Big, default=0)
    type: Mapped[str] = mapped_column(String(20), default="")
    state: Mapped[str] = mapped_column(String(16), default="")
    symbol: Mapped[str] = mapped_column(String(32), default="")
    volume_initial: Mapped[float] = mapped_column(Float, default=0.0)
    volume_current: Mapped[float] = mapped_column(Float, default=0.0)
    price_open: Mapped[float] = mapped_column(Float, default=0.0)
    price_stoplimit: Mapped[float] = mapped_column(Float, default=0.0)
    sl: Mapped[float] = mapped_column(Float, default=0.0)
    tp: Mapped[float] = mapped_column(Float, default=0.0)
    magic: Mapped[int | None] = mapped_column(_Big, nullable=True)
    comment: Mapped[str] = mapped_column(String(64), default="")
    command_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class TTStrategy(Base):
    """A strategy module's PERMISSIONS for one user. A row here authorises nothing by existing: `mode` starts as
    `analysis` and every permission starts off."""
    __tablename__ = "tt_strategies"
    __table_args__ = (UniqueConstraint("user_id", "key", name="uq_tt_strategies"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    key: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(80), default="")
    version: Mapped[str] = mapped_column(String(24), default="")
    description: Mapped[str] = mapped_column(String(300), default="")
    kind: Mapped[str] = mapped_column(String(16), default="strategy")      # strategy|rule|ai (an indicator is never a row here)
    symbols: Mapped[list] = mapped_column(JSON, default=list)
    timeframes: Mapped[list] = mapped_column(JSON, default=list)
    account_ids: Mapped[list] = mapped_column(JSON, default=list)          # the accounts it may trade; empty = none
    mode: Mapped[str] = mapped_column(String(12), default="analysis")      # analysis|trade
    algo_on: Mapped[bool] = mapped_column(Boolean, default=False)
    allow_buy: Mapped[bool] = mapped_column(Boolean, default=False)
    allow_sell: Mapped[bool] = mapped_column(Boolean, default=False)
    allow_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    allow_live: Mapped[bool] = mapped_column(Boolean, default=False)       # recorded; no live order can exist in this version
    max_risk_pct: Mapped[float] = mapped_column(Float, default=0.5)
    max_daily_trades: Mapped[int] = mapped_column(Integer, default=3)
    max_open_positions: Mapped[int] = mapped_column(Integer, default=1)
    max_daily_loss_pct: Mapped[float] = mapped_column(Float, default=1.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class TTEvent(Base):
    """THE JOURNAL: every decision and every execution event, in the order it happened. Append-only."""
    __tablename__ = "tt_events"
    __table_args__ = (Index("ix_tt_events_account_id", "account_id", "id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    account_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    actor: Mapped[str] = mapped_column(String(40), default="system")       # user:7 | bridge:2 | strategy:asia-sweep | system
    kind: Mapped[str] = mapped_column(String(40))
    command_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    detail: Mapped[str] = mapped_column(String(600), default="")
    data: Mapped[dict] = mapped_column(JSON, default=dict)
