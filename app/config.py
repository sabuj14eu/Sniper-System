from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BB_", env_file=".env", extra="ignore")

    secret_key: str = "dev-only-secret-change-me"
    # Comma-separated previous secret keys, kept so stored credentials and
    # sessions survive a key rotation (see docs/DEPLOYMENT.md).
    old_secret_keys: str = ""
    # v5.98 (platform security pass) — the session cookie is Secure by default:
    # never sent over plain HTTP. Tests set BB_COOKIE_SECURE=false; a box
    # served without TLS would need the same, and should not exist.
    cookie_secure: bool = True
    database_url: str = "sqlite:///./brotherbot.db"
    base_url: str = "http://127.0.0.1:8000"
    env: str = "development"
    sweeper_enabled: bool = True
    # JOB 4 — the v2 lane engines (auto-v2 / scalp-v2 / session-v2 / swing-v2, services/lanes_v2.py). RECORDING is OFF
    # unless BB_LANES_V2_RECORD=true: the sweeper step is then a no-op (one settings read, no query). It adds
    # lane_observations rows at about the v1 recorder's rate, so it is an explicit decision, never a default.
    lanes_v2_record: bool = False
    # v5.235 — the SignalMesh Terminal's v18 fires are COPIED into terminal_v18_signals once a minute by
    # the sweeper (services.terminal_v18). GET only. BB_TERMINAL_KEY is the terminal's COLLECT key
    # (SMT_V18_COLLECT_KEY on the terminal): it opens GET /api/terminal/v18/signals and NO other terminal
    # route — never the terminal's operator key. Set once on the box, never printed. Empty = the copy does
    # nothing and the page says NOT CONFIGURED.
    terminal_url: str = "http://signalmesh-terminal:8090"
    terminal_key: str = ""
    news_pull_in_app: bool = True      # v5.81 — headline feeds fetched by the app's sweeper every 15 min
    macro_pull_in_app: bool = True     # v5.136 — FRED macro series (actuals behind the calendar), pulled by the sweeper every 6 h
    nowcast_live_in_app: bool = True   # v5.275 — our own number before each release (first prints via the FRED API key), every 6 h
    stress_pull_in_app: bool = True    # v5.268 — the Stress Monitor's own FRED series (VIX, credit spread, SOFR, IORB, Brent), every 6 h
    cot_pull_in_app: bool = True       # v5.109 — the CFTC Commitments of Traders rows, fetched by the sweeper (weekly data, checked every 12 h)
    # v5.26 STARTUP SCHEMA GUARD. "down" (default): a model column the
    # database lacks makes every request 503 with the ALTER to run — code
    # ahead of its migration is DOWN, not degraded. "warn": log only. An
    # explicit choice written in the environment, never the default.
    schema_guard: str = "down"
    # v5.294 — RED ALERTS (services/watcher_alerts.py): a watcher that turns RED is told to every admin with a
    # verified Telegram bot, followed until it recovers. BB_ALERTS_ENABLED=false switches the layer off, and the
    # watcher `alert_delivery` then reads RED and says so: a switched-off alarm is never GREEN.
    alerts_enabled: bool = True
    # BB_ALERT_REMIND_H: a RED that stays RED is told again this often (hours), until acknowledged on the page.
    alert_remind_hours: float = Field(24.0, validation_alias=AliasChoices("BB_ALERT_REMIND_H", "BB_ALERT_REMIND_HOURS"))
    # BB_ALERT_TZ: the local time printed beside UTC when the admin's own profile zone is UTC or empty. The box's
    # own clock is CET/CEST. An IANA name; the message prints the zone's abbreviation, never the city.
    alert_timezone: str = Field("Europe/Berlin", validation_alias=AliasChoices("BB_ALERT_TZ", "BB_ALERT_TIMEZONE"))
    alert_daily: bool = True           # BB_ALERT_DAILY: one "still alive" message per UTC day — silence must mean something
    alert_daily_utc_hour: int = 6      # BB_ALERT_DAILY_UTC_HOUR: at or after this UTC hour
    # v5.295 — THE SERVER'S OWN CHANNEL (Shyam, 23 Dec 2026: "you can take telegram env and can read automatic").
    # Used ONLY while no admin has a verified bot of their own. BB_ALERT_TELEGRAM_BOT_TOKEN and _CHAT_ID name a
    # channel for the RED alerts alone; while they are empty the channel the box already holds for Stock Hunter
    # (BB_STOCKHUNTER_TELEGRAM_BOT_TOKEN / _CHAT_ID) is taken, so nothing is typed twice.
    # BB_ALERT_TELEGRAM_INHERIT=false keeps the two apart. The values are never printed, logged or shown.
    alert_telegram_bot_token: str = ""
    alert_telegram_chat_id: str = ""
    alert_telegram_inherit: bool = True
    # the two NAMES Stock Hunter's own settings read (stockhunter/settings.py); read here, never written
    stockhunter_telegram_bot_token: str = ""
    stockhunter_telegram_chat_id: str = ""
    sentry_dsn: str = ""
    # v5.277 — TRADING ACADEMY (admin menu). The built book is NOT in the
    # image: it is placed on the box and mounted read-only (docker-compose).
    academy_dir: str = "/srv/brotherbot/academy"

    # v5.224 REGISTRATION GUARD (services/reg_guard.py). The DNS check asks
    # whether an email's domain can receive mail at all before a code is sent
    # to it; off only where no resolver exists (tests). The fill time is the
    # least a person needs between opening the form and posting it.
    reg_dns_check: bool = True
    reg_min_fill_s: int = 4
    reg_pow_bits: int = 18         # size of the form's browser proof; tests use a small one

    # Payment providers (empty = provider hidden; wallet stays the ledger).
    stripe_secret_key: str = ""
    paypal_client_id: str = ""
    p24_merchant_id: str = ""

    # Invoice / VAT identity printed on invoices.
    vat_rate: float = 23.0
    company_name: str = "Brother Bot"
    company_address: str = ""
    company_vat_id: str = ""

    sms_provider: str = "console"
    twilio_sid: str = ""
    twilio_token: str = ""
    twilio_from: str = ""

    # Email — the default verification/recovery channel.
    # console (dev) | smtp | brevo (free tier: 300 mails/day)
    email_provider: str = "console"
    email_from: str = "Brother Bot <no-reply@localhost>"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    brevo_api_key: str = ""
    # v4.99 — Prometheus scrape credential. Empty in dev; in production
    # an empty value makes /metrics admin-session-only rather than open.
    metrics_token: str = ""
    fred_api_key: str = ""            # v5.195 — FRED API key (free) for FIRST PRINTS (ALFRED, output_type=4); never logged

    brain_webhook_secret: str = "dev-brain-secret"

    # P2 AI research layer (BB_AI_API_KEY etc.). Empty key = AI lanes show
    # an honest NOT CONFIGURED state; nothing else on the platform changes.
    # The AI is research-only: it can never execute, gate, or create plans.
    ai_api_key: str = ""
    ai_model: str = "claude-sonnet-5"
    ai_prompt_version: str = "sessioncall-v2"
    # v4.5 SPEND GUARD (user decision: "10 dollar week ok because this is
    # demo"). Every outbound AI call is metered in `ai_calls`; when the
    # rolling 7-day estimate reaches this cap the lanes stop calling and
    # degrade honestly (template brief, NOT_CONFIGURED round). 0 disables
    # the cap. Prices below are CONFIG, not authority — the console bills.
    ai_weekly_budget_usd: float = 10.0
    ai_price_in_per_mtok: float = 3.0
    ai_price_out_per_mtok: float = 15.0

    # v4.21 LIVE CHART BRIDGE. The bot box serves candles over plain HTTP;
    # an HTTPS page cannot fetch that (mixed content), so the platform
    # proxies it server-side. READ-ONLY and DISPLAY-ONLY: nothing fetched
    # here is ever stored or counted — see app/services/bridge.py.
    # Empty URL = the feed is honestly NOT CONFIGURED and no call is made.
    bridge_url: str = ""            # e.g. http://<bot-box>:5001
    bridge_key: str = ""            # optional X-Bridge-Key; never logged

    # v4.29: 1m candles exist for EVIDENCE (true MAE/MFE replay — MT5 only
    # serves ~3.5 days of M1, so unstored history is unmeasurable forever).
    # They are also ~1440 rows/symbol/day, so 1m ONLY is pruned beyond this
    # window. 0 disables pruning. Every other timeframe is kept forever.
    candle_1m_retention_days: int = 90
    # v5.303 — webhook_logs: the four-key receipt written beside every TELEMETRY post (three endpoints,
    # app/services/keeping.py) is deleted after this many days. No other endpoint's row is ever deleted:
    # the signal and decision doors are the record. 0 disables.
    webhook_telemetry_receipts_retention_days: int = 30

    session_ttl_hours: int = 24 * 14
    otp_ttl_minutes: int = 10
    otp_max_attempts: int = 5

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    @property
    def all_secret_keys(self) -> list[str]:
        """Current key first, then rotated-out keys (decrypt/verify fallback)."""
        old = [k.strip() for k in self.old_secret_keys.split(",") if k.strip()]
        return [self.secret_key, *old]


@lru_cache
def get_settings() -> Settings:
    return Settings()
