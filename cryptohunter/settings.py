"""Crypto Hunter settings — its own prefix (BB_CRYPTOHUNTER_*), the same .env.

Nothing here is shared with Stock Hunter: a different Telegram channel,
a different cap, a different provider. Public market data only — no
Binance account key is read here, and none is asked for.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]


class _StockHunterChannel(BaseSettings):
    """Only the two names of the Telegram channel Stock Hunter already has on the box — read here so that
    Crypto Hunter never imports Stock Hunter code (the isolation test) and never asks for a value twice."""

    model_config = SettingsConfigDict(env_prefix="BB_STOCKHUNTER_", env_file=".env", extra="ignore")
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""


class CryptoHunterSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BB_CRYPTOHUNTER_", env_file=".env", extra="ignore")

    # The container runs the loop only when this is true. The app never starts the loop; it reads the tables.
    enabled: bool = False
    # synthetic (deterministic TEST DATA, no network) | fixture (recorded JSON) | binance (public REST)
    provider: str = "synthetic"
    # Public market-data host (no key). data-api.binance.vision serves ONLY public market data and is the host
    # Binance names for that purpose; api.binance.com is the general host. Both are configurable.
    binance_base_url: str = "https://data-api.binance.vision"
    binance_fallback_url: str = "https://api.binance.com"
    binance_ws_url: str = "wss://data-stream.binance.vision"
    # USD-M PERPETUAL public data (funding rate, open interest), read by the terminal page's BROWSER only (v5.298):
    # this service never calls it and stores nothing of it. Empty = the terminal shows no perpetual pane.
    binance_perp_url: str = "https://fapi.binance.com"
    # Soft budget of REQUEST_WEIGHT per minute this process allows itself (Binance's hard limit is 6000 per IP
    # per minute as published in exchangeInfo; a 429 is backed off, a 418 is a ban and the loop sleeps).
    weight_budget_per_min: int = 3000
    http_timeout_s: float = 10.0
    # WebSocket accelerator: OFF by default. REST is the source of truth; WS candles are reconciled against it.
    websocket_enabled: bool = False
    fixture_dir: str = ""

    # The operator channel: receives EVERY qualified alert (subject to the global cap). Values live in .env.
    # 2026-10-22 (Shyam): when BB_CRYPTOHUNTER_TELEGRAM_* are empty, the channel Stock Hunter already has on the
    # box (BB_STOCKHUNTER_TELEGRAM_*) is used, so nothing is typed twice; set telegram_inherit=false to keep them apart.
    # Every Crypto Hunter message is prefixed CRYPTO HUNTER, so the two systems stay distinguishable in one chat.
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    telegram_inherit: bool = True
    telegram_source: str = ""          # set at load: which env names supplied the channel ("" = no channel)
    # Independent kill switch for every Crypto Hunter alert (Stock Hunter's is untouched by it).
    alerts_enabled: bool = True
    # Global cap: NEW-setup alerts per UTC calendar day across the WHOLE scanner (operator included).
    new_per_day_scanner: int = 5
    # Hard ceiling a subscriber can never raise.
    daily_cap: int = 5
    # Synthetic prices are fabricated and never alerted (tests set this true).
    alert_on_synthetic: bool = False

    config_path: str = str(ROOT / "config" / "crypto_hunter.yaml")
    universe_path: str = str(ROOT / "config" / "crypto_universe.yaml")

    # Cadences
    scan_every_min: int = 5            # on a NEW closed 5m candle
    universe_every_h: int = 6          # eligibility snapshot rebuilt this often (and at first scan)
    outcomes_every_min: int = 15
    deliver_every_s: int = 30
    candles_5m_retention_days: int = 60
    candles_15m_retention_days: int = 180
    # v5.303 — the keeping rules (cryptohunter/retention.py). A candidate row that never became a signal is deleted
    # after this many days; a row with a signal_id never is. Heartbeats: never a job's newest row. 0 = keep everything.
    candidates_retention_days: int = 60
    heartbeats_retention_days: int = 30


    @model_validator(mode="after")
    def _operator_channel(self):
        if self.telegram_bot_token and self.telegram_chat_id:
            self.telegram_source = self.telegram_source or "BB_CRYPTOHUNTER_TELEGRAM_*"
            return self
        if self.telegram_inherit:
            try:
                sh = _StockHunterChannel()   # the two ENV NAMES only; no Stock Hunter code is imported (isolation test)
            except Exception:                # unreadable: no channel, never a guess
                sh = None
            if sh is not None and sh.telegram_bot_token and sh.telegram_chat_id:
                self.telegram_bot_token, self.telegram_chat_id = sh.telegram_bot_token, sh.telegram_chat_id
                self.telegram_source = "inherited from BB_STOCKHUNTER_TELEGRAM_* (same chat as Stock Hunter)"
                return self
        self.telegram_bot_token, self.telegram_chat_id, self.telegram_source = "", "", ""
        return self


@lru_cache
def get_ch_settings() -> CryptoHunterSettings:
    return CryptoHunterSettings()
