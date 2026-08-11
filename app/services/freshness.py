"""Unified FreshnessStatus — P2 item 10 (v2.6).

ONE vocabulary for every data stream on the platform:
  LIVE     — inside its freshness window, usable
  STALE    — exists but too old; INVALID for decisions, never neutral
  UNKNOWN  — no data at all; proves nothing (missing news ≠ calm)
  INVALID  — present but failed validation

The thresholds are the SAME ones the existing gates already enforce
(BIAS_MAX_AGE_H, STALE_BARS, SIGNAL_FRESH_H) — this service does not
create a second truth system, it names the existing one so every
consumer (pages, research, AI context) speaks identically. Every AI
request receives these states explicitly; AI may never reinterpret
STALE as NEUTRAL.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

LIVE, STALE, UNKNOWN, INVALID = "LIVE", "STALE", "UNKNOWN", "INVALID"


@dataclass(frozen=True)
class FreshnessStatus:
    state: str            # LIVE | STALE | UNKNOWN | INVALID
    age_min: float | None # age on the relevant clock, None when UNKNOWN
    limit_min: float | None
    detail: str = ""

    @property
    def usable(self) -> bool:
        return self.state == LIVE

    def as_dict(self) -> dict:
        return asdict(self)


def from_age(age_min: float | None, limit_min: float, what: str) -> FreshnessStatus:
    """Generic age→state rule shared by candles/bias/plans/session data."""
    if age_min is None:
        return FreshnessStatus(UNKNOWN, None, limit_min, f"no {what} data")
    if age_min > limit_min:
        return FreshnessStatus(STALE, round(age_min, 1), limit_min,
                               f"{what} older than {round(limit_min / 60, 1)}h — INVALID for decisions")
    return FreshnessStatus(LIVE, round(age_min, 1), limit_min, "")


def candle_status(snapshot: dict, tf: str = "15m") -> FreshnessStatus:
    """From a build_snapshot dict — trusts its market-clock computation."""
    from app.services.market_time import TF_MINUTES
    from app.services.scanner import STALE_BARS

    limit = TF_MINUTES.get(tf, 15) * STALE_BARS
    age = snapshot.get("candle_age_min")
    if age is None:
        return FreshnessStatus(UNKNOWN, None, limit, "no candles stored")
    if snapshot.get("candle_fresh"):
        return FreshnessStatus(LIVE, age, limit, "")
    return FreshnessStatus(STALE, age, limit, "closed candles too old on the market clock")


def bias_status(snapshot: dict) -> FreshnessStatus:
    from app.services.scanner import BIAS_MAX_AGE_H

    limit = BIAS_MAX_AGE_H * 60
    if snapshot.get("bias_stale_h"):
        return FreshnessStatus(STALE, snapshot["bias_stale_h"] * 60, limit,
                               "bias INVALID — not neutral, not a zone")
    if snapshot.get("bias_age_min") is not None:
        return FreshnessStatus(LIVE, snapshot["bias_age_min"], limit, "")
    return FreshnessStatus(UNKNOWN, None, limit, "brain has not posted bias")


def news_status(db) -> FreshnessStatus:
    from app.routers.workspace import news_risk

    level, _ = news_risk(db)
    if level == "UNKNOWN":
        return FreshnessStatus(UNKNOWN, None, None,
                               "calendar EMPTY — proves nothing about the world")
    return FreshnessStatus(LIVE, 0, None, f"calendar loaded, risk {level}")


def plan_status(age_h: float | None) -> FreshnessStatus:
    from app.routers.planner import SIGNAL_FRESH_H

    if age_h is None:
        return FreshnessStatus(UNKNOWN, None, SIGNAL_FRESH_H * 60, "no confirmed brain plan")
    return from_age(age_h * 60, SIGNAL_FRESH_H * 60, "plan")
