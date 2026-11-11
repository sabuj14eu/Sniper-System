"""Freshness Law for candles: stale → UNKNOWN with the reason, never a direction."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.services.market_time import TF_SECONDS, aware, closed_only
from turning_point.config import QUESTION

OK, STALE, TOO_FEW, NO_TF = "OK", "STALE", "TOO_FEW", "NO_TF"


def candle_state(candles, tf: str, now: datetime | None = None) -> dict:
    """candles: stored bars oldest first (any, the forming bar is dropped here).
    Returns {state, reason, closed, newest_age_min, bars}."""
    now = aware(now) if now else datetime.now(timezone.utc)
    secs = TF_SECONDS.get(tf)
    if not secs:
        return {"state": NO_TF, "reason": f"unknown timeframe {tf!r}", "closed": 0, "newest_age_min": None, "bars": []}
    bars = closed_only(candles, tf, now)
    if len(bars) < QUESTION["min_bars"]:
        return {"state": TOO_FEW, "reason": f"{len(bars)} closed bars, floor {QUESTION['min_bars']}",
                "closed": len(bars), "newest_age_min": None, "bars": bars}
    newest_close = aware(bars[-1].ts) + timedelta(seconds=secs)
    age = (now - newest_close).total_seconds()
    if age < 0:
        return {"state": STALE, "reason": "newest bar closes in the future — a clock fault, not a market fact",
                "closed": len(bars), "newest_age_min": round(age / 60), "bars": bars}
    if age > QUESTION["stale_bars"] * secs:
        return {"state": STALE, "reason": f"newest closed bar is {round(age / 60)} min old (limit {QUESTION['stale_bars']} bars)",
                "closed": len(bars), "newest_age_min": round(age / 60), "bars": bars}
    return {"state": OK, "reason": "", "closed": len(bars), "newest_age_min": round(age / 60), "bars": bars}
