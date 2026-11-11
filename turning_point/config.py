"""The frozen question. Change a number here and it is a NEW population (new hash),
never a re-reading of the old rows — the Stock Hunter freeze pattern (spec §2)."""
from __future__ import annotations

import hashlib
import json

QUESTION = {
    "lookback_bars": 400,     # newest CLOSED bars fed to the model
    "min_bars": 200,          # fewer → UNKNOWN (the 200-candle floor never lowers)
    "horizon_bars": 24,       # H: 15m → 6h, 1h → 24h
    "atr_period": 14,
    "atr_mult": 1.0,          # the touch distance: now ± 1.0·ATR
    "paths": 32,              # N sampled paths per call
    "temperature": 1.0,
    "top_p": 0.9,
    "top_k": 0,
    "threshold": 0.60,        # word only at P ≥ 0.60; the number is always shown
    "stale_bars": 2,          # newest closed bar older than 2 bar-lengths → UNKNOWN
    "touch_on": "close",      # paths AND outcomes judged on CLOSE, the same rule both sides
    "holdout_share": 0.20,    # newest 20% of history: spent once per (symbol, tf, hash, revision)
}

TIMEFRAMES = ("15m", "1h")


def config_hash(q: dict | None = None) -> str:
    """sha256 of the canonical JSON; the first 16 hex chars travel on every row."""
    payload = json.dumps(q or QUESTION, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


# Pinned by tests/test_turning_point_5188.py: a change here must be deliberate.
FROZEN_HASH = config_hash()
