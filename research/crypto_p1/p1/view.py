"""A read-only VIEW of one timeframe's bars for the detectors of studies 4-12 (p1/detectors2.py).

Unlike the first three detectors (one contiguous run, local indices), these need the clock (UTC day, week) and sometimes
volume, so they get the whole series with its `complete` mask and return plans with GLOBAL bar indices.
`head(N)` cuts the series short: the no-look-ahead test runs a detector on head(N) and head(N + M) and compares.
`daily` (UTC-day bars from the minutes that exist, regime.daily_bars) is the same object in every head: a detector may read
a day's row only when that day is COMPLETED before the bar it is working on (tests poison later days to prove it).
"""
from __future__ import annotations

import numpy as np


class View:
    def __init__(self, tf_min: int, t, o, h, l, c, complete, v=None, qv=None, daily: dict | None = None, symbol: str = ""):
        self.tf_min = int(tf_min)
        self.t, self.o, self.h, self.l, self.c, self.complete = t, o, h, l, c, complete
        self.v, self.qv, self.daily, self.symbol = v, qv, daily, symbol
        self.n = len(t)
        self.aux: dict = {}                 # other timeframes of the same market, as callables (a detector may read only bars closed by its own bar)

    def cut(self, a: int, b: int) -> "View":
        g = lambda x: None if x is None else x[a:b]          # noqa: E731
        out = View(self.tf_min, self.t[a:b], self.o[a:b], self.h[a:b], self.l[a:b], self.c[a:b], self.complete[a:b], g(self.v), g(self.qv), self.daily, self.symbol)
        out.aux = self.aux
        return out

    def head(self, n: int) -> "View":
        return self.cut(0, n)


def view_of(bars, daily: dict | None = None, symbol: str = "") -> View:
    return View(bars.tf_min, bars.t, bars.o, bars.h, bars.l, bars.c, bars.complete, getattr(bars, "v", None), getattr(bars, "qv", None), daily, symbol)


def from_arrays(tf_min: int, t0: int, o, h, l, c, v=None, qv=None, daily=None) -> View:
    """For tests: a dense, complete series starting at t0."""
    o, h, l, c = (np.asarray(x, dtype=np.float64) for x in (o, h, l, c))
    t = t0 + 60 * tf_min * np.arange(len(c), dtype=np.int64)
    return View(tf_min, t, o, h, l, c, np.ones(len(c), dtype=bool), v, qv, daily)
