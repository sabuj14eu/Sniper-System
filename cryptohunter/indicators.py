"""Pure arithmetic over closed candles. Nothing here knows a threshold."""
from __future__ import annotations

import math
import statistics


def ema(values: list[float], n: int) -> float | None:
    if len(values) < n or n <= 0:
        return None
    k = 2.0 / (n + 1)
    e = sum(values[:n]) / n
    for v in values[n:]:
        e = v * k + e * (1 - k)
    return e


def true_range(c, prev) -> float:
    if prev is None:
        return c.high - c.low
    return max(c.high - c.low, abs(c.high - prev.close), abs(c.low - prev.close))


def atr(candles: list, n: int = 14) -> float | None:
    """Wilder-smoothed ATR over the last candles; None with fewer than n+1 candles."""
    if len(candles) < n + 1:
        return None
    trs = [true_range(candles[i], candles[i - 1]) for i in range(1, len(candles))]
    a = sum(trs[:n]) / n
    for tr in trs[n:]:
        a = (a * (n - 1) + tr) / n
    return a


def median_quote_volume(candles: list, n: int) -> float | None:
    vals = [c.quote_volume for c in candles[-n:] if c.quote_volume is not None]
    return statistics.median(vals) if len(vals) >= max(5, n // 2) else None


def highest(candles: list, n: int, attr: str = "high") -> float | None:
    seq = candles[-n:]
    return max(getattr(c, attr) for c in seq) if seq else None


def lowest(candles: list, n: int, attr: str = "low") -> float | None:
    seq = candles[-n:]
    return min(getattr(c, attr) for c in seq) if seq else None


def swings(candles: list, left: int = 3, right: int = 3) -> tuple[list[tuple[int, float]], list[tuple[int, float]]]:
    """Pivot highs and lows confirmed by `right` closed candles after them (no look-ahead beyond the
    candles given). Returns ([(index, high)], [(index, low)]) oldest first."""
    highs, lows = [], []
    for i in range(left, len(candles) - right):
        h = candles[i].high
        l = candles[i].low
        if all(candles[j].high < h for j in range(i - left, i)) and all(candles[j].high <= h for j in range(i + 1, i + right + 1)):
            highs.append((i, h))
        if all(candles[j].low > l for j in range(i - left, i)) and all(candles[j].low >= l for j in range(i + 1, i + right + 1)):
            lows.append((i, l))
    return highs, lows


def structure(candles: list, left: int = 3, right: int = 3) -> str:
    """HL (higher lows + higher highs), LH (lower highs + lower lows) or MIXED from the last two confirmed pivots."""
    highs, lows = swings(candles, left, right)
    if len(highs) < 2 or len(lows) < 2:
        return "UNKNOWN"
    hh = highs[-1][1] > highs[-2][1]
    hl = lows[-1][1] > lows[-2][1]
    lh = highs[-1][1] < highs[-2][1]
    ll = lows[-1][1] < lows[-2][1]
    if hh and hl:
        return "HL"
    if lh and ll:
        return "LH"
    return "MIXED"


def close_location(c) -> float | None:
    rng = c.high - c.low
    return (c.close - c.low) / rng * 100 if rng > 0 else None


def taker_buy_ratio(candles: list) -> float | None:
    """Share of quote volume where the BUYER was the aggressor (Binance kline field; 0.5 = balanced)."""
    tot = sum(c.quote_volume for c in candles if c.quote_volume)
    buy = sum(c.taker_buy_quote for c in candles if c.taker_buy_quote is not None)
    return round(buy / tot, 4) if tot else None


def realized_vol_annualized(closes: list[float], periods_per_year: float = 365.0) -> float | None:
    if len(closes) < 20:
        return None
    rets = [math.log(closes[i] / closes[i - 1]) for i in range(1, len(closes)) if closes[i - 1] > 0 and closes[i] > 0]
    if len(rets) < 19:
        return None
    return statistics.pstdev(rets) * math.sqrt(periods_per_year)


def max_drawdown(closes: list[float]) -> dict:
    peak = closes[0] if closes else None
    mdd = 0.0
    trough_i = peak_i = 0
    cur_peak_i = 0
    for i, c in enumerate(closes):
        if c > peak:
            peak, cur_peak_i = c, i
        dd = (c - peak) / peak if peak else 0.0
        if dd < mdd:
            mdd, trough_i, peak_i = dd, i, cur_peak_i
    current = (closes[-1] - max(closes)) / max(closes) if closes else None
    return {"max_drawdown_pct": round(mdd * 100, 2) if closes else None, "peak_index": peak_i, "trough_index": trough_i,
            "current_drawdown_pct": round(current * 100, 2) if current is not None else None}


def zscores(values: list[float | None]) -> list[float | None]:
    xs = [v for v in values if v is not None]
    if len(xs) < 2:
        return [0.0 if v is not None else None for v in values]
    mu = sum(xs) / len(xs)
    sd = (sum((x - mu) ** 2 for x in xs) / (len(xs) - 1)) ** 0.5
    if sd == 0:
        return [0.0 if v is not None else None for v in values]
    return [((v - mu) / sd) if v is not None else None for v in values]
