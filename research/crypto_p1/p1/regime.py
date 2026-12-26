"""Regime labels per bar, from the PAST only.

For a bar whose open time lies in UTC day D, every label uses completed UTC days up to D-1:
  trend   = close[D-1] / close[D-31] - 1   -> UP (> +10 %), DOWN (< -10 %), FLAT (between), UNKNOWN (fewer than 31 completed days)
  vol     = dailyATR14%[D-1] vs the median of dailyATR14% over the 365 completed days D-365..D-1
            -> HIGH (above) / LOW (at or below) / UNKNOWN (fewer than 365 valid daily values: NOT guessed)
  wk      = WEEKDAY / WEEKEND from the UTC weekday of the bar's own open time (Saturday, Sunday = WEEKEND)

Daily bars are built from the minutes that EXIST in that UTC day (nothing invented). A day with a hole is still a
daily bar for this CLASSIFICATION only (a few halted hours); a day with no minute at all is missing and breaks the
daily series (labels become UNKNOWN until the history is long enough again). This exception is for labels only:
no study bar is ever built across a missing minute.
"""
from __future__ import annotations

import numpy as np

from .bars import atr_wilder_segment

TREND = ("UP", "FLAT", "DOWN", "UNKNOWN")
VOL = ("HIGH", "LOW", "UNKNOWN")
WK = ("WEEKDAY", "WEEKEND")
TREND_DAYS = 30
TREND_THR = 0.10
VOL_DAYS = 365
ATR_N = 14


def daily_bars(m1) -> dict:
    """UTC-day OHLC from the minutes that exist. Day 0 is the UTC day of m1.t0 (which must be 00:00 UTC)."""
    if m1.t0 % 86400:
        raise ValueError("grid must start at 00:00 UTC")
    nd = -(-m1.n // 1440)                           # a last, partial day is still a day (its label uses earlier days only)
    pad = nd * 1440 - m1.n

    def _days(a):
        return (np.concatenate([a, np.full(pad, np.nan)]) if pad else a).reshape(nd, 1440)
    H, L, C, O = _days(m1.h), _days(m1.l), _days(m1.c), _days(m1.o)
    present = np.isfinite(C)
    cnt = present.sum(axis=1)
    has = cnt > 0
    with np.errstate(all="ignore"):
        h = np.where(has, np.nanmax(np.where(present, H, -np.inf), axis=1), np.nan)
        l = np.where(has, np.nanmin(np.where(present, L, np.inf), axis=1), np.nan)
    first = np.argmax(present, axis=1)
    last = 1439 - np.argmax(present[:, ::-1], axis=1)
    r = np.arange(nd)
    o = np.where(has, O[r, first], np.nan)
    c = np.where(has, C[r, last], np.nan)
    return {"t": m1.t0 + 86400 * r, "o": o, "h": h, "l": l, "c": c, "minutes": cnt, "has": has}


def daily_labels(d: dict) -> dict:
    """Per day D: the labels that apply to bars INSIDE day D (computed from days <= D-1 only)."""
    nd = len(d["c"])
    c, h, l, has = d["c"], d["h"], d["l"], d["has"]
    # daily ATR% through day i (restart after a missing day)
    atr_pct = np.full(nd, np.nan)
    a = 0
    while a < nd:
        if not has[a]:
            a += 1
            continue
        b = a
        while b < nd and has[b]:
            b += 1
        atr = atr_wilder_segment(h[a:b], l[a:b], c[a:b], ATR_N)
        atr_pct[a:b] = atr / c[a:b]
        a = b
    trend = np.full(nd, 3, dtype=np.int8)        # UNKNOWN
    vol = np.full(nd, 2, dtype=np.int8)          # UNKNOWN
    r30 = np.full(nd, np.nan)
    med = np.full(nd, np.nan)
    for D in range(nd):
        if D - 1 - TREND_DAYS >= 0 and np.isfinite(c[D - 1]) and np.isfinite(c[D - 1 - TREND_DAYS]):
            r = c[D - 1] / c[D - 1 - TREND_DAYS] - 1.0
            r30[D] = r
            trend[D] = 0 if r > TREND_THR else 2 if r < -TREND_THR else 1
        if D - VOL_DAYS >= 0:
            w = atr_pct[D - VOL_DAYS:D]
            if np.isfinite(w).all():
                m = float(np.median(w))
                med[D] = m
                vol[D] = 0 if atr_pct[D - 1] > m else 1
    return {"trend": trend, "vol": vol, "r30": r30, "atr_pct": atr_pct, "atr_pct_median": med}


def bar_labels(m1, bar_t: np.ndarray, lab: dict | None = None) -> dict:
    """Labels for bars with open times `bar_t` (epoch s). Returns int8 arrays trend, vol, wk and the combined cell id."""
    lab = lab or daily_labels(daily_bars(m1))
    day = ((np.asarray(bar_t) - m1.t0) // 86400).astype(np.int64)
    trend = lab["trend"][day]
    vol = lab["vol"][day]
    wd = (np.asarray(bar_t) // 86400 + 3) % 7          # 1970-01-01 was a Thursday -> Monday = 0
    wk = (wd >= 5).astype(np.int8)
    cell = (trend.astype(np.int16) * 3 + vol) * 2 + wk
    return {"trend": trend, "vol": vol, "wk": wk, "cell": cell}


def cell_name(cell: int) -> str:
    wk = cell % 2
    vol = (cell // 2) % 3
    trend = cell // 6
    return f"{TREND[trend]}/{VOL[vol]}/{WK[wk]}"
