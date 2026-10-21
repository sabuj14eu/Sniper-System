"""Market-wide context from the witness pairs (BTCUSDT, ETHUSDT): regime,
volatility state and sudden moves. A candidate's direction is checked
against it in gate B. No altcoin is assumed to follow Bitcoin perfectly:
the regime FLAGS a conflict for review; it never reverses a setup.
"""
from __future__ import annotations

from datetime import datetime

from cryptohunter.clock import aware
from cryptohunter.indicators import atr, ema

TRENDING_UP, TRENDING_DOWN, RANGE, UNKNOWN = "TRENDING_UP", "TRENDING_DOWN", "RANGE", "UNKNOWN"


def _trend(c4h: list, c1h: list) -> str:
    if len(c4h) < 51 or len(c1h) < 21:
        return UNKNOWN
    closes = [c.close for c in c4h]
    e20, e50 = ema(closes, 20), ema(closes, 50)
    h1 = [c.close for c in c1h]
    e20_1h = ema(h1, 20)
    if e20 > e50 and closes[-1] > e50 and h1[-1] >= e20_1h:
        return TRENDING_UP
    if e20 < e50 and closes[-1] < e50 and h1[-1] <= e20_1h:
        return TRENDING_DOWN
    return RANGE


def context(witness_candles: dict, now: datetime, ccfg: dict) -> dict:
    """witness_candles: {symbol: {"4h": [...], "1h": [...], "5m": [...]}} of CLOSED candles."""
    per = {}
    for sym, tfs in witness_candles.items():
        c4h, c1h, c5 = tfs.get("4h") or [], tfs.get("1h") or [], tfs.get("5m") or []
        trend = _trend(c4h, c1h)
        a1h = atr(c1h, 14) if c1h else None
        ret_1h = None
        sudden = None
        if len(c5) >= 13 and a1h:
            ret_1h = c5[-1].close - c5[-13].close
            sudden = round(ret_1h / a1h, 3)
        vol_state = None
        if a1h and c1h:
            long_atr = atr(c1h[-120:], 100) if len(c1h) >= 101 else None
            if long_atr:
                vol_state = round(a1h / long_atr, 3)
        per[sym] = {"trend": trend, "atr_1h": a1h, "move_1h_atr": sudden, "atr_ratio_1h_vs_100": vol_state,
                    "n": {"4h": len(c4h), "1h": len(c1h), "5m": len(c5)},
                    "last_close_5m": aware(c5[-1].open_time).isoformat() if c5 else None}
    trends = [v["trend"] for v in per.values()]
    if not trends or any(t == UNKNOWN for t in trends):
        regime = UNKNOWN
    elif all(t == TRENDING_UP for t in trends):
        regime = TRENDING_UP
    elif all(t == TRENDING_DOWN for t in trends):
        regime = TRENDING_DOWN
    else:
        regime = RANGE
    k = float(ccfg.get("sudden_move_atr1h", 2.0))
    moves = [v["move_1h_atr"] for v in per.values() if v["move_1h_atr"] is not None]
    sudden = ""
    if moves and all(mv >= k for mv in moves):
        sudden = "SUDDEN_MOVE_UP"
    elif moves and all(mv <= -k for mv in moves):
        sudden = "SUDDEN_MOVE_DOWN"
    vr = [v["atr_ratio_1h_vs_100"] for v in per.values() if v["atr_ratio_1h_vs_100"] is not None]
    high_vol = bool(vr) and all(x >= float(ccfg.get("high_vol_atr_ratio", 1.8)) for x in vr)
    return {"rule": "market-context-v1", "as_of": aware(now).isoformat(), "regime": regime, "sudden": sudden,
            "high_volatility": high_vol, "witnesses": per}


def conflict(direction: str, ctx: dict, ccfg: dict) -> tuple[str, str]:
    """PASS / FLAG / BLOCK / UNKNOWN for a direction against the market context, per documented rules."""
    regime, sudden = ctx.get("regime"), ctx.get("sudden")
    if regime == UNKNOWN:
        return "UNKNOWN", "market regime UNKNOWN (witness candles missing) — never assumed"
    if sudden == "SUDDEN_MOVE_DOWN" and direction == "BUY":
        return "BLOCK", "a sudden market-wide drop is in progress — a BUY is blocked"
    if sudden == "SUDDEN_MOVE_UP" and direction == "SELL":
        return "BLOCK", "a sudden market-wide rally is in progress — a SELL is blocked"
    against = (direction == "BUY" and regime == TRENDING_DOWN) or (direction == "SELL" and regime == TRENDING_UP)
    if against:
        action = str(ccfg.get("on_regime_conflict", "FLAG")).upper()
        return action, f"{direction} against the market regime {regime} — {action}"
    if ctx.get("high_volatility") and str(ccfg.get("on_high_volatility", "FLAG")).upper() == "FLAG":
        return "FLAG", "market-wide volatility unusually high — flagged for review"
    return "PASS", f"market regime {regime}{' · ' + sudden if sudden else ''} does not conflict with {direction}"
