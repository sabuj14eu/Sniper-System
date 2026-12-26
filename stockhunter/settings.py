"""Stock Hunter settings — its own prefix (BB_STOCKHUNTER_*), the same .env.

The DELAY IS A PROVIDER PROPERTY (decision 1, 2026-10-20). Every
freshness window in the scanner reads `provider.delay_min`; upgrading to
real-time data is the vendor's plan change plus `BB_STOCKHUNTER_PROVIDER_DELAY_MIN=0`,
and nothing in the scanner is rebuilt.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]


class StockHunterSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BB_STOCKHUNTER_", env_file=".env", extra="ignore")

    # The container runs the loop only when this is true. The app never
    # starts the loop; it only reads the tables.
    enabled: bool = False
    # synthetic (deterministic TEST DATA, no network) | fixture (recorded JSON)
    # | alpaca (FREE Basic plan, the default real provider) | massive (paid)
    provider: str = "synthetic"
    # Alpaca Basic (free): key + secret from the paper dashboard; feed
    # sip = the consolidated tape with the last 15 minutes withheld (the
    # adapter clips every request to now − 16 min), iex = real time but
    # IEX-only volume. The delay follows the feed.
    alpaca_key: str = ""
    alpaca_secret: str = ""
    alpaca_feed: str = "sip"
    alpaca_data_url: str = "https://data.alpaca.markets"
    alpaca_trading_url: str = "https://paper-api.alpaca.markets"
    massive_api_key: str = ""
    massive_base_url: str = "https://api.polygon.io"
    # Starter tier = 15. Real-time tier = 0. Printed on every row and alert.
    provider_delay_min: int = 15
    fixture_dir: str = ""

    # The operator channel (decision 4): receives EVERY qualified alert,
    # exempt from every subscriber cap. Values live in .env, never here.
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # Decision 5: the hard ceiling a subscriber can never raise.
    daily_cap: int = 15
    new_per_day_scanner: int = 3     # 5.175 (Shyam, 2026-10-21): NEW-setup alerts per New York day across the WHOLE
                                     # scanner — operator included; lifecycle updates of an alerted setup never count
    # Decision 3: alerts only in the regular US session.
    alerts_regular_session_only: bool = True
    # The synthetic market is FABRICATED prices. They are shown (every row
    # says `source: synthetic`) and never alerted: the first deploy ran
    # synthetic against the real operator channel. Tests set this true.
    alert_on_synthetic: bool = False

    # 5.179 — SEC EDGAR fair-access policy: a User-Agent naming a person/company AND a contact e-mail is REQUIRED.
    # Set in .env ("Brother Bot you@example.com"); empty = EDGAR NOT CONFIGURED and filings read UNAVAILABLE.
    sec_user_agent: str = ""
    config_path: str = str(ROOT / "config" / "stock_hunter.yaml")
    universe_path: str = str(ROOT / "config" / "stock_universe.yaml")

    # Survivors of the coarse filter that get full bars per cycle.
    max_survivors: int = 200
    # 5m bars are evidence for outcomes AND, since 5.192, the research ledger's bars. 90 → 400 on Shyam's
    # approval (2026-11-05, decision 2: "preserve the original data and its provenance"): the pruner would have
    # deleted October's bars from 2027-01-18. Raising never deletes; the verify script reports the table's size.
    bars_5m_retention_days: int = 400
    # 5.302 — Shyam, 26 Dec 2026: "auto delete only for stockhunter other wise server will full". Candidate rows that
    # never became a signal are deleted after 60 days (sh_candidates had no keeping rule: 2.3 GB, 15 GB a year); a
    # row with a signal_id is kept for good. Heartbeats: 30 days, never a job's newest row. 0 = keep everything.
    candidates_retention_days: int = 60
    heartbeats_retention_days: int = 30
    # Cadences (minutes). RTH scans on closed 5m bars; extended every 15.
    scan_every_min_regular: int = 5
    scan_every_min_extended: int = 15
    outcomes_every_min: int = 15
    deliver_every_s: int = 30


@lru_cache
def get_sh_settings() -> StockHunterSettings:
    return StockHunterSettings()
