"""Symbol-aware display precision — P0.3 (v2.4).

ONE decimals table for the whole platform. The Jinja `px` filter and every
Python-side price formatter import from here, so a level is written the
same way on every page. Presentation only: raw stored values are never
rounded before persistence or calculation.

Decimals mirror instrument tick precision, so two distinct tradable
levels can never collapse into the same displayed string (the bug this
kills: EURUSD 1.1043 and 1.1028 both showing as "1.10").
"""
from __future__ import annotations

# Canonical platform symbols (post canonical_symbol aliasing).
SYMBOL_DECIMALS: dict[str, int] = {
    "GOLD": 2,      # XAUUSD
    "SILVER": 3,    # XAGUSD
    "EURUSD": 5, "GBPUSD": 5, "AUDUSD": 5, "NZDUSD": 5,
    "USDCAD": 5, "USDCHF": 5, "EURGBP": 5,
    "USDJPY": 3, "EURJPY": 3, "GBPJPY": 3,
    "US100": 1, "US30": 1, "US500": 1, "GER40": 1,
    "BTC": 1, "ETH": 2,
    # v4.12 altcoins — decimals mirror tick precision, and too FEW is a
    # lie: XRP at 2dp would collapse 0.5412 and 0.5389 into "0.54".
    "SOL": 3, "ADA": 5, "LINK": 3, "XRP": 5, "LTC": 2,
    "DOGE": 6, "DOT": 3, "BNB": 2,
    "OIL": 2, "DXY": 2,
    # v5.211 — the two single stocks added with their feed: two decimals,
    # the broker's own tick. Set BEFORE the first bar so no lane level is
    # ever rounded under one precision and re-read under another. (NVDA has
    # no entry and keeps the magnitude fallback it has always been recorded
    # under; changing a recorded rounding midway is its own decision.)
    "AAPL": 2, "ANT": 2,
}


def px_decimals(symbol: str | None, value=None) -> int:
    """Display decimals for a symbol; unknown symbols fall back on
    magnitude, erring toward MORE digits — too many decimals is ugly,
    too few is a lie (collapsed levels)."""
    d = SYMBOL_DECIMALS.get((symbol or "").upper())
    if d is not None:
        return d
    try:
        a = abs(float(value))
    except (TypeError, ValueError):
        return 2
    if a < 20:
        return 5
    if a < 1000:
        return 3
    return 2


def px(value, symbol: str | None = None) -> str:
    """Format a price for display. '—' for missing. No thousands
    separators — the string must paste cleanly into an MT5 order ticket."""
    if value is None or value == "":
        return "—"
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value)
    return f"{v:.{px_decimals(symbol, v)}f}"


def px_round(value, symbol: str | None = None):
    """Round a number for phrased sentences (scenario text) using the same
    table — the writing layer may never use coarser precision than the
    display layer."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return value
    return round(v, px_decimals(symbol, v))
