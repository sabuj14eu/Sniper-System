from app.models.user import (  # noqa: F401
    AuditLog,
    ConsentLog,
    OTPCode,
    TrustedDevice,
    User,
    UserSession,
)
from app.models.trading import (  # noqa: F401
    TerminalV18Signal,
    BacktestRun,
    BotSettings,
    BrainArtifact,
    Candle,
    CopierLink,
    CotReport,
    DecisionEvent,
    EconomicEvent,
    InstrumentSpec,
    MarketBias,
    MetalTelemetry,
    MT5Account,
    RiskLimits,
    SavedScan,
    ScanObservation,
    Signal,
    SignalEvent,
    Strategy,
    SymbolSetting,
    Trade,
    VPSStatus,
)
from app.models.billing import (  # noqa: F401
    Coupon,
    Invoice,
    Plan,
    ReferralClick,
    Subscription,
    WalletTransaction,
)
from app.models.platform import (  # noqa: F401
    AlertMessage,
    ApiKey,
    Broker,
    CMSPost,
    CompareReport,
    Mt5CalendarValue,
    ExecutorState,
    FeatureFlag,
    LiveOppState,
    Notification,
    NotificationPrefs,
    QuarantinedRow,
    ServerNode,
    SystemSetting,
    TelegramSettings,
    Ticket,
    TicketMessage,
    WatcherAlert,
    WebhookLog,
)
# v5.162 — STOCK HUNTER tables (sh_*). Imported here so create_all and the
# startup schema guard see them; the platform only READS them (the
# stockhunter service writes). Nothing in app/ imports anything else
# from the package: see docs/STOCK_HUNTER_PLAN.md §15.1.
import stockhunter.models  # noqa: E402,F401
# v5.185 — CRYPTO HUNTER tables (ch_*). Same contract as Stock Hunter's line
# above: imported so create_all and the schema guard see them; the platform
# only READS them (the cryptohunter service writes). See docs/CRYPTO_HUNTER_PLAN.md.
import cryptohunter.models  # noqa: E402,F401
# v5.188 — TURNING POINT tables (tp_calls, tp_config): created here, written by the turning_point
# service (its own container; torch never enters this image). The app only READS them.
import turning_point.models  # noqa: E402,F401
# v5.306 — TRADING TERMINAL tables (tt_*): written by the app itself (the browser's intents, the bridge's reports).
import app.models.tt  # noqa: E402,F401
# v5.321 — INVESTMENT PLAN tables (ip_plans, ip_plan_revisions): written by the user's own page, each write audited.
import investplan.models  # noqa: E402,F401
