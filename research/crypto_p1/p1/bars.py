"""1m -> M5 / M15 / H1 / H4 on the UTC grid, Wilder ATR, contiguous segments. Closed bars only.

A bucket that contains a missing minute is INCOMPLETE: its OHLC is NaN and `complete` is False. No study may
detect on it or trade through it; detectors run on each contiguous run of complete bars separately.
"""
from __future__ import annotations

import numpy as np

from .common import TF_MIN


class Bars:
    def __init__(self, tf: str, tf_min: int, t: np.ndarray, o, h, l, c, complete, m1_offset: int = 0):
        self.tf, self.tf_min = tf, tf_min
        self.t, self.o, self.h, self.l, self.c, self.complete = t, o, h, l, c, complete
        self.n = len(t)
        self.m1_offset = m1_offset          # 1m index of the first minute of bar 0
        self.v = self.qv = None             # base / quote exchange volume per bar (set by aggregate)

    def m1_index_of_close(self, j):
        """1m index of the first minute AFTER bar j closed (= the first minute a plan made at bar j may act on)."""
        return self.m1_offset + (np.asarray(j) + 1) * self.tf_min


def aggregate(m1, tf: str) -> Bars:
    """Aggregate a dense 1m grid (NaN = missing) to `tf` on the UTC grid (epoch-aligned: H4 opens 00, 04, 08 ... UTC)."""
    k = TF_MIN[tf]
    step = 60 * k
    first = (-m1.t0) % step // 60                       # minutes to skip so that bar 0 opens on the UTC grid
    nb = (m1.n - first) // k
    sl = slice(first, first + nb * k)
    t = m1.t0 + 60 * (first + k * np.arange(nb, dtype=np.int64))
    if k == 1:
        comp = m1.present[sl].copy()
        out = Bars(tf, 1, t, m1.o[sl].copy(), m1.h[sl].copy(), m1.l[sl].copy(), m1.c[sl].copy(), comp, first)
        out.v = m1.v[sl].copy() if getattr(m1, "v", None) is not None else None
        out.qv = m1.qv[sl].copy() if getattr(m1, "qv", None) is not None else None
        return out
    O = m1.o[sl].reshape(nb, k)
    H = m1.h[sl].reshape(nb, k)
    L = m1.l[sl].reshape(nb, k)
    C = m1.c[sl].reshape(nb, k)
    comp = np.isfinite(C).all(axis=1)
    o = np.where(comp, O[:, 0], np.nan)
    c = np.where(comp, C[:, -1], np.nan)
    with np.errstate(invalid="ignore"):
        h = np.where(comp, H.max(axis=1), np.nan)       # max of a row with NaN is NaN anyway; the where makes it explicit
        l = np.where(comp, L.min(axis=1), np.nan)
    out = Bars(tf, k, t, o, h, l, c, comp, first)
    # exchange volume of the bar (base and quote), the sum of its minutes; NaN on an incomplete bar. None when the 1m store has none.
    for name in ("v", "qv"):
        src = getattr(m1, name, None)
        setattr(out, name, None if src is None else np.where(comp, src[sl].reshape(nb, k).sum(axis=1), np.nan))
    return out


def segments(complete: np.ndarray, min_len: int = 1) -> list[tuple[int, int]]:
    """Contiguous runs [a, b) of complete bars."""
    c = np.concatenate(([False], complete.astype(bool), [False]))
    d = np.diff(c.astype(np.int8))
    starts = np.nonzero(d == 1)[0]
    ends = np.nonzero(d == -1)[0]
    return [(int(a), int(b)) for a, b in zip(starts, ends) if b - a >= min_len]


def true_range(h, l, c) -> np.ndarray:
    tr = h - l
    if len(h) > 1:
        pc = c[:-1]
        tr = tr.copy()
        tr[1:] = np.maximum(tr[1:], np.maximum(np.abs(h[1:] - pc), np.abs(l[1:] - pc)))
    return tr


def atr_wilder_segment(h, l, c, n: int = 14) -> np.ndarray:
    """Wilder ATR as Pine's ta.atr / the Terminal's atr_rma: mean of the first n true ranges (TR[0] = h - l) at index n-1,
    then a = (a*(n-1) + tr)/n. NaN before index n-1. Uses bars 0..i only for the value at i."""
    m = len(h)
    out = np.full(m, np.nan)
    if m < n:
        return out
    tr = true_range(h, l, c)
    a = tr[:n].sum() / n
    out[n - 1] = a
    w = (n - 1) / n
    for i in range(n, m):
        a = a * w + tr[i] / n
        out[i] = a
    return out


def atr_sma_segment(h, l, c, n: int = 14) -> np.ndarray:
    """The Terminal's zigzag ATR (zigzag.atr_sma): plain n-bar mean of true range at i (bars i-n+1..i), NaN for i < n."""
    m = len(h)
    out = np.full(m, np.nan)
    if m <= n:
        return out
    tr = true_range(h, l, c)
    cs = np.concatenate(([0.0], np.cumsum(tr)))
    i = np.arange(n, m)
    out[n:] = (cs[i + 1] - cs[i + 1 - n]) / n
    return out


def atr_wilder(bars: Bars, n: int = 14) -> np.ndarray:
    """Wilder ATR per contiguous segment of complete bars (restarts after every break; NaN on incomplete bars and warm-up)."""
    out = np.full(bars.n, np.nan)
    for a, b in segments(bars.complete):
        out[a:b] = atr_wilder_segment(bars.h[a:b], bars.l[a:b], bars.c[a:b], n)
    return out
