"""Every limit of the Investment Plan, in ONE block. `RULES_HASH` is stored on every saved plan, so a plan
always says which rules made it. Change a number and it is a new rules version: plans made under different
hashes are different populations and are never pooled.

Standard library only. No database, no network.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime

RULES_VERSION = "ip-v4"      # ip-v2 (5.322): the target rule. ip-v3 (5.323): the default numbers. ip-v4 (5.324): the ordinary day. A plan keeps the fingerprint of its rules.
MARKETS = ("CRYPTO", "STOCK", "MT5")
MARKET_WORDS = {"CRYPTO": "Crypto (Binance spot)", "STOCK": "US stocks (Stock Hunter daily bars)", "MT5": "MT5 (IC Markets EU)"}
HOLD_PRESETS = {"1w": 7, "1m": 30, "3m": 90, "6m": 180, "1y": 365}
HOLD_WORDS = {"1w": "1 week", "1m": "1 month", "3m": "3 months", "6m": "6 months", "1y": "1 year"}

RULES: dict = {
    "version": RULES_VERSION,
    # data quality
    "min_days_good": 1095,            # 3 years of stored daily history
    "min_days_thin": 365,             # under 1 year: NOT USABLE
    "gap_recent_days": 400,           # GOOD needs no missing day in this newest stretch
    "gap_good_pct": 0.5,
    "gap_unusable_pct": 5.0,
    "crypto_max_age_h": 48,
    "mt5_max_age_h": 100,             # a weekend plus a day
    "stock_max_sessions_behind": 1,   # the daily bar is stored at the NEXT session's universe build
    "mt5_gap_weekdays": 2,          # MT5: two or more weekdays missing between neighbouring bars are missing days (one is a holiday)
    "liq_floor": {"CRYPTO": 50_000_000, "STOCK": 20_000_000},   # money a day, median of the newest bars
    "liq_good_mult": 10,
    "liq_bars": 30,
    "jump_down": -0.45,               # a one-day close-to-close step beyond these reads as an unadjusted split
    "jump_up": 0.80,
    "jump_markets": ["STOCK", "MT5"],
    # the state of a day
    "dd_buckets": [-0.10, -0.25, -0.50],
    "sma_days": 200,
    # evidence
    "bootstrap_n": 2000,
    "bootstrap_seed": 5321,
    "luck_n": 20,
    "judge_n": 100,
    # the plan
    "cost_pct": {"CRYPTO": 0.25, "STOCK": 0.10, "MT5": None},   # both ways, ASSUMED; MT5 spread and swap NOT KNOWN
    "last_step_above_wrong": 0.10,
    "loss_pct_range": [0.5, 50],
    "steps_range": [1, 5],
    "hold_range": [5, 730],
    "target_reach_share": 0.5,        # the TP from history: the rise reached inside at least this share of the independent windows
    # a field the user leaves empty (5.323, his word "auto card idea with 1000 amount"): defaults, named as defaults on the page
    "auto_amount": 1000.0,
    "auto_loss_pct": 5.0,
    "auto_steps": 3,
    "auto_keep_share": 0.9,           # the default wrong-below price: the fall that at least this share of the independent windows did not go under
    # near a buying step (5.324): within one ORDINARY DAY of the asset above the step
    "near_window": 90,                # the ordinary day: the median close-to-close change of this many newest closed bars
    "near_least": 30,                 # under this many changes there is no ordinary day: NEAR is not told, no number is made up
    # stocks: what a daily bar means after the overnight session began (2026-12-06) is not witnessed
    "stock_history_cap": "2026-12-04",
    "stock_after_23x5_witnessed": False,
}


def rules_hash(rules: dict) -> str:
    return hashlib.sha256(json.dumps(rules, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:12]


RULES_HASH = rules_hash(RULES)


@dataclass(frozen=True)
class Bar:
    """One CLOSED daily bar. `day` is the market's own day (UTC for Binance, New York for stocks, the
    broker's day for MT5). `money` is the day's traded money in the quote currency, None when not measured."""

    day: date
    closed_at: datetime
    open: float
    high: float
    low: float
    close: float
    money: float | None


def label(n: int) -> str:
    """The Evidence Law on a count of INDEPENDENT windows."""
    if n < RULES["luck_n"]:
        return "LUCK"
    return "EARLY" if n < RULES["judge_n"] else "JUDGEABLE"


LABEL_WORDS = {"LUCK": "too few to mean anything", "EARLY": "not enough to judge", "JUDGEABLE": "enough to judge"}


def hold_days(preset: str, custom: str) -> int | None:
    """Days of a holding time: a preset key, or `custom` with a whole number inside `hold_range`."""
    if preset in HOLD_PRESETS:
        return HOLD_PRESETS[preset]
    if preset != "custom":
        return None
    try:
        n = int(str(custom).strip())
    except (TypeError, ValueError):
        return None
    lo, hi = RULES["hold_range"]
    return n if lo <= n <= hi else None
