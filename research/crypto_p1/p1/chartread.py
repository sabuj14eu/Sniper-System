"""Study 5.9 — CHART READ (chart-read-v1 of the SignalMesh Terminal, commit ae89d33) as a CALCULATION, and the measurement
plan 5.9 asks for: does its total say anything about what followed? A reading, not a signal: no entry, no plan, no cost.

Ported: the six conditions per side and their hand-set weights (bos 3, choch 3, rejection 3, engulfing 2, swing 2, ema 1 = 14)
with smc-v1's own BOS / CHoCH (external L = 5, internal L = 2). A test compares every condition with the Terminal's
chartread.analyse + smc.analyse on growing windows.

Two things a reader must know (both are the Terminal's behaviour, kept as they are):
  * "the newest BOS / CHoCH" is taken from a list that holds every EXTERNAL event first and every INTERNAL event after it,
    so it is the newest INTERNAL event whenever one exists (an external one only before the first internal).
  * the Terminal reads a window of loaded bars (500); here the window is the whole contiguous run of complete bars, so
    EMA / ATR / structure have a longer memory. Scores are read only after WARMUP bars of a run.
Declared NOT ported: the rows that are not conditions (trend per timeframe, RSI / MACD, volatility, price zone, volume, FVG,
order blocks, liquidity, inducement, forecast, engine bias, Pine signal): they do not enter the total.
"""
from __future__ import annotations

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from .bars import atr_wilder_segment
from .detectors import pivots

SWING_L, L_EXTERNAL, L_INTERNAL = 5, 5, 2
PATTERN_LOOKBACK, PATTERN_RECENT = 10, 8
REJ_WICK_X_BODY, REJ_CLOSE_FRAC, REJ_MIN_ATR, ENG_MIN_ATR = 2.0, 0.4, 0.6, 0.5
EMA_FAST, EMA_SLOW = 20, 50
WEIGHTS = {"bos": 3, "choch": 3, "rejection": 3, "engulfing": 2, "swing": 2, "ema": 1}
CONDS = ("rejection", "engulfing", "swing", "bos", "choch", "ema")
WARMUP = 500
# status codes
NA, WAITING, FAILED, CONFIRMED = -1, 0, 1, 2


def ema(x: np.ndarray, n: int) -> np.ndarray:
    """chartread.ema: seeded with the first value, k = 2 / (n + 1); NaN before index n - 1."""
    out = np.full(len(x), np.nan)
    k = 2.0 / (n + 1)
    e = None
    for i, v in enumerate(x.tolist()):
        e = v if e is None else v * k + e * (1 - k)
        if i >= n - 1:
            out[i] = e
    return out


def _recent(flag: np.ndarray, m: int) -> np.ndarray:
    """True at i when flag was True on any of the bars i-m+1 .. i."""
    cs = np.concatenate(([0], np.cumsum(flag.astype(np.int64))))
    i = np.arange(len(flag))
    return (cs[i + 1] - cs[np.maximum(i + 1 - m, 0)]) > 0


def patterns(o, h, l, c, atr) -> dict:
    """Rejection and engulfing candles per bar (chartread.candle_patterns): four boolean arrays."""
    n = len(c)
    out = {k: np.zeros(n, dtype=bool) for k in ("rej_bear", "rej_bull", "eng_bear", "eng_bull")}
    if n <= PATTERN_LOOKBACK:
        return out
    rng = h - l
    body = np.abs(c - o)
    top, bot = h - np.maximum(o, c), np.minimum(o, c) - l
    wh = np.full(n, np.nan)
    wl = np.full(n, np.nan)
    wh[PATTERN_LOOKBACK - 1:] = sliding_window_view(h, PATTERN_LOOKBACK).max(axis=1)      # max of the 10 bars ending at i
    wl[PATTERN_LOOKBACK - 1:] = sliding_window_view(l, PATTERN_LOOKBACK).min(axis=1)
    idx = np.arange(n)
    with np.errstate(all="ignore"):
        ok = (idx >= PATTERN_LOOKBACK) & np.isfinite(atr) & (atr > 0) & (rng > 0)
        big = ok & (rng >= REJ_MIN_ATR * atr)
        ref = REJ_WICK_X_BODY * np.maximum(body, rng * 0.02)
        out["rej_bear"] = big & (top >= ref) & ((c - l) / rng <= REJ_CLOSE_FRAC) & (h >= wh)
        out["rej_bull"] = big & (bot >= ref) & ((h - c) / rng <= REJ_CLOSE_FRAC) & (l <= wl)
        po, pc = np.concatenate(([np.nan], o[:-1])), np.concatenate(([np.nan], c[:-1]))
        eb = ok & (body >= ENG_MIN_ATR * atr)
        out["eng_bear"] = eb & (pc > po) & (c < o) & (o >= pc) & (c <= po)
        out["eng_bull"] = eb & (pc < po) & (c > o) & (o <= pc) & (c >= po)
    return out


def structure_dirs(c, piv) -> tuple[np.ndarray, np.ndarray]:
    """smc.structure walked forward; per bar the direction (+1 bull, -1 bear, 0 none yet) of the newest BOS and of the newest
    CHoCH of this scope, known at that bar's close."""
    n = len(c)
    bos = np.zeros(n, dtype=np.int8)
    cho = np.zeros(n, dtype=np.int8)
    by_ci: dict[int, list] = {}
    for p in piv:
        by_ci.setdefault(p[0], []).append(p)
    trend = 0
    last = {1: None, 0: None}            # newest confirmed swing of each kind: [price, broken]
    lb = lc = 0
    cl = c.tolist()
    for j in range(n):
        ps = by_ci.get(j)
        if ps:
            for p in ps:
                last[p[1]] = [p[3], False]
        x = cl[j]
        for kind, d in ((1, 1), (0, -1)):
            p = last[kind]
            if p is None or p[1]:
                continue
            if (x > p[0]) if kind == 1 else (x < p[0]):
                if trend == -d:
                    lc = d
                else:
                    lb = d
                trend = d
                p[1] = True
        bos[j], cho[j] = lb, lc
    return bos, cho


def chart_read(o, h, l, c) -> dict:
    """Per bar of ONE contiguous run: status of the six conditions for SELL and BUY, and the two weights (0..14).
    Everything at bar j reads bars 0..j."""
    n = len(c)
    atr = atr_wilder_segment(h, l, c, 14)
    pat = patterns(o, h, l, c, atr)
    st = {side: {k: np.full(n, WAITING, dtype=np.int8) for k in CONDS} for side in ("SELL", "BUY")}
    for side, d in (("SELL", "bear"), ("BUY", "bull")):
        st[side]["rejection"][_recent(pat["rej_" + d], PATTERN_RECENT)] = CONFIRMED
        st[side]["engulfing"][_recent(pat["eng_" + d], PATTERN_RECENT)] = CONFIRMED
    # swing: the newest confirmed swing high must be a LH (SELL); the newest confirmed swing low a HL (BUY)
    for side, kind in (("SELL", 1), ("BUY", 0)):
        a = st[side]["swing"]
        a[:] = NA
        prev = None
        for ci, k, i, price in pivots(h, l, SWING_L):
            if k != kind:
                continue
            if prev is not None:
                good = (price <= prev) if kind == 1 else (price > prev)          # LH = not above the previous high; HL = above the previous low
                a[ci:] = CONFIRMED if good else FAILED
            prev = price
    # BOS / CHoCH: the newest INTERNAL event of the type if there is one, else the newest EXTERNAL one (the Terminal's list order)
    eb, ec = structure_dirs(c, pivots(h, l, L_EXTERNAL))
    ib, ic = structure_dirs(c, pivots(h, l, L_INTERNAL))
    for name, ext, inn in (("bos", eb, ib), ("choch", ec, ic)):
        ev = np.where(inn != 0, inn, ext)
        for side, d in (("SELL", -1), ("BUY", 1)):
            a = st[side][name]
            a[ev == d] = CONFIRMED
            a[ev == -d] = FAILED
            a[:min(29, n)] = NA                                  # smc-v1 needs 30 bars
    ef, es = ema(c, EMA_FAST), ema(c, EMA_SLOW)
    have = np.isfinite(ef) & np.isfinite(es)
    for side, ok in (("SELL", ef < es), ("BUY", ef > es)):
        a = st[side]["ema"]
        a[:] = NA
        a[have & ok] = CONFIRMED
        a[have & ~ok] = FAILED
    w = {side: sum(WEIGHTS[k] * (st[side][k] == CONFIRMED) for k in CONDS).astype(np.int8) for side in ("SELL", "BUY")}
    return {"status": st, "sell": w["SELL"], "buy": w["BUY"]}
