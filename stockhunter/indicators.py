"""Indicators over closed bars. Plain arithmetic, no library, so a value
on the page can be recomputed by hand from the bars the detail view
shows. Every function returns None when it has too few bars — never a
number from an empty list.
"""
from __future__ import annotations

from statistics import median as _median


def ema(values: list[float], n: int) -> float | None:
    if len(values) < n or n <= 0:
        return None
    k = 2.0 / (n + 1)
    e = sum(values[:n]) / n
    for v in values[n:]:
        e = v * k + e * (1 - k)
    return e


def true_range(bar, prev) -> float:
    if prev is None:
        return bar.high - bar.low
    return max(bar.high - bar.low, abs(bar.high - prev.close), abs(bar.low - prev.close))


def atr(bars: list, n: int = 14) -> float | None:
    if len(bars) < n + 1:
        return None
    trs = [true_range(bars[i], bars[i - 1]) for i in range(len(bars) - n, len(bars))]
    return sum(trs) / n


def median_tr(bars: list) -> float | None:
    if len(bars) < 2:
        return None
    return _median(true_range(bars[i], bars[i - 1]) for i in range(1, len(bars)))


def vwap(bars: list) -> float | None:
    vol = sum(b.volume for b in bars)
    if vol <= 0:
        return None
    return sum(((b.vwap if b.vwap else (b.high + b.low + b.close) / 3) * b.volume) for b in bars) / vol


def highest(bars: list, n: int, attr: str = "high") -> float | None:
    if len(bars) < n or n <= 0:
        return None
    return max(getattr(b, attr) for b in bars[-n:])


def lowest(bars: list, n: int, attr: str = "low") -> float | None:
    if len(bars) < n or n <= 0:
        return None
    return min(getattr(b, attr) for b in bars[-n:])


def default_cum_fraction(slot: int, slots_total: int) -> float:
    """A U-shaped default intraday volume curve, cumulative to the END of
    `slot`. Used only when a symbol has no 20-day profile — and then the
    row says so (`rvol_basis: default-curve`)."""
    if slots_total <= 0:
        return 1.0
    weights = []
    for s in range(slots_total):
        x = (s - (slots_total - 1) / 2) / max((slots_total - 1) / 2, 1)
        weights.append(1.0 + 2.0 * x * x)
    total = sum(weights)
    upto = min(max(slot, 0), slots_total - 1)
    return sum(weights[: upto + 1]) / total


def zscores(values: list[float | None]) -> list[float | None]:
    xs = [v for v in values if v is not None]
    if len(xs) < 2:
        return [0.0 if v is not None else None for v in values]
    mean = sum(xs) / len(xs)
    var = sum((v - mean) ** 2 for v in xs) / len(xs)
    sd = var ** 0.5
    if sd == 0:
        return [0.0 if v is not None else None for v in values]
    return [((v - mean) / sd) if v is not None else None for v in values]
