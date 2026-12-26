"""Zip -> numpy for Binance 1m klines, with the HOLDOUT GUARD.

The store is a DENSE one-minute grid from SEARCH_START to HOLDOUT_START (exclusive). A minute the exchange
did not publish is NaN on the grid and is listed as a hole (start, length). A hole is NEVER filled with an
invented bar: every consumer treats NaN as a break.

Raw files are untrusted data: they are only parsed as numbers (np.loadtxt), never executed.
"""
from __future__ import annotations

import io
import json
import os
import zipfile

import numpy as np

from .common import HOLDOUT_START, N_MINUTES, NPY, RAW, SEARCH_START, HoldoutError, guard_no_holdout

COLS = ("o", "h", "l", "c", "v", "qv", "nt", "tbb", "tbq")


def normalise_ts(t_raw: np.ndarray) -> np.ndarray:
    """Binance kline open_time: milliseconds, but MICROSECONDS from 2025-01 on. Detect by magnitude, return epoch SECONDS (int64)."""
    t = np.asarray(t_raw, dtype=np.float64)
    out = np.empty(t.shape, dtype=np.int64)
    micro = t >= 1e14                    # 1e14 ms would be the year 5138; 1e14 us is 1973: no real kline is ambiguous
    milli = ~micro
    if np.any(t[milli] < 1e11) or np.any(t[micro] >= 1e17):
        raise ValueError("timestamp magnitude is neither milliseconds nor microseconds")
    tm = np.round(t).astype(np.int64)
    if np.any(tm[milli] % 1000) or np.any(tm[micro] % 1_000_000):
        raise ValueError("open_time is not on a whole second")
    out[milli] = tm[milli] // 1000
    out[micro] = tm[micro] // 1_000_000
    return out


def parse_kline_csv(fh, allow_holdout: bool = False) -> dict:
    """Parse one kline CSV (bytes file handle). Skips a header row when present. Applies the holdout guard."""
    raw = fh.read()
    first = raw[:1]
    skip = 0 if first.isdigit() else 1
    arr = np.loadtxt(io.StringIO(raw.decode("ascii")), delimiter=",", skiprows=skip, usecols=range(11), dtype=np.float64, ndmin=2)
    t = normalise_ts(arr[:, 0])
    guard_no_holdout(t, allow_holdout)
    return {"t": t, "o": arr[:, 1], "h": arr[:, 2], "l": arr[:, 3], "c": arr[:, 4], "v": arr[:, 5], "qv": arr[:, 7], "nt": arr[:, 8],
            "tbb": arr[:, 9], "tbq": arr[:, 10]}


def read_zip(path: str, allow_holdout: bool = False) -> dict:
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if len(names) != 1 or not names[0].endswith(".csv"):
            raise ValueError(f"{path}: expected exactly one csv, found {names}")
        with z.open(names[0]) as fh:
            return parse_kline_csv(fh, allow_holdout)


def check_series(t: np.ndarray, o, h, l, c) -> None:
    """Assert: strictly increasing, on the 60 s grid, OHLC sane. Raises on the first violation."""
    if t.size == 0:
        raise ValueError("empty series")
    if np.any(np.diff(t) <= 0):
        k = int(np.argmax(np.diff(t) <= 0))
        raise ValueError(f"timestamps not strictly increasing at row {k}: {t[k]} -> {t[k + 1]}")
    if np.any(t % 60):
        raise ValueError("timestamp off the 60 s grid")
    bad = ~((h >= np.maximum(o, c)) & (l <= np.minimum(o, c)) & (l > 0) & (h >= l) & np.isfinite(o) & np.isfinite(h) & np.isfinite(l) & np.isfinite(c))
    if np.any(bad):
        k = int(np.argmax(bad))
        raise ValueError(f"OHLC not sane at row {k} (t={t[k]}): o={o[k]} h={h[k]} l={l[k]} c={c[k]}")


def find_holes(t: np.ndarray) -> list[tuple[int, int]]:
    """Missing minutes BETWEEN the first and last bar present: [(start_epoch_s, length_minutes)]."""
    d = np.diff(t)
    idx = np.nonzero(d > 60)[0]
    return [(int(t[k] + 60), int(d[k] // 60 - 1)) for k in idx]


def to_grid(series: dict, start: int = SEARCH_START, n: int = N_MINUTES) -> dict:
    """Place the bars on the dense minute grid [start, start + n*60). Missing minutes stay NaN. Nothing is invented."""
    t = series["t"]
    pos = (t - start) // 60
    if np.any(pos < 0) or np.any(pos >= n):
        raise ValueError("bar outside the grid")
    out = {"t0": int(start), "n": int(n)}
    for k in COLS:
        a = np.full(n, np.nan, dtype=np.float64)
        a[pos] = series[k]
        out[k] = a
    return out


def build_symbol(market: str, symbol: str, months: list[tuple[int, int]], raw_dir: str | None = None, out_dir: str | None = None,
                 paths: list[str] | None = None, grid_end: int = HOLDOUT_START, allow_holdout: bool = False) -> dict:
    """Read every monthly zip, check, grid, save .npy, return the facts for the manifest. By default the SEARCH period
    only: `grid_end` beyond HOLDOUT_START and `allow_holdout=True` are passed by the one-shot holdout runner and by nothing else."""
    if grid_end > HOLDOUT_START and not allow_holdout:
        raise HoldoutError("a grid that reaches into the FINAL HOLDOUT needs allow_holdout=True")
    raw_dir = raw_dir or os.path.join(RAW, market, symbol)
    out_dir = out_dir or os.path.join(NPY, market, symbol)
    paths = paths or [os.path.join(raw_dir, f"{symbol}-1m-{y:04d}-{m:02d}.zip") for (y, m) in months]
    parts = [read_zip(p, allow_holdout) for p in paths]          # the guard is on unless the holdout runner turned it off
    series = {k: np.concatenate([p[k] for p in parts]) for k in ("t",) + COLS}
    check_series(series["t"], series["o"], series["h"], series["l"], series["c"])
    t = series["t"]
    if t[0] < SEARCH_START or t[-1] >= grid_end:
        raise HoldoutError("series leaves the allowed period")
    holes = find_holes(t)
    n_grid = (grid_end - SEARCH_START) // 60
    grid = to_grid(series, SEARCH_START, n_grid)
    os.makedirs(out_dir, exist_ok=True)
    for k in COLS:
        np.save(os.path.join(out_dir, f"{k}.npy"), grid[k])
    lead = int((t[0] - SEARCH_START) // 60)
    trail = int((grid_end - 60 - t[-1]) // 60)
    facts = {"market": market, "symbol": symbol, "t0": SEARCH_START, "n_grid": int(n_grid), "first_bar": int(t[0]), "last_bar": int(t[-1]),
             "bars": int(t.size), "expected_first_to_last": int((t[-1] - t[0]) // 60 + 1), "expected_full_search_period": int(n_grid),
             "missing_between_first_and_last": int(sum(n for _, n in holes)), "minutes_before_first_bar": lead, "minutes_after_last_bar": trail,
             "holes": holes}
    with open(os.path.join(out_dir, "meta.json"), "w") as f:
        json.dump(facts, f)
    return facts


class M1:
    """Dense 1m arrays of one symbol. `t0` epoch seconds of index 0; NaN = missing minute."""

    def __init__(self, symbol, market, t0, o, h, l, c, v=None, qv=None):
        self.symbol, self.market, self.t0 = symbol, market, int(t0)
        self.o, self.h, self.l, self.c, self.v, self.qv = o, h, l, c, v, qv
        self.n = len(c)
        self.present = np.isfinite(c)
        # next_missing[i] = smallest j >= i with a missing minute (n when none): O(1) break lookup for the fill engine
        idx = np.where(~self.present, np.arange(self.n), self.n)
        self.next_missing = np.minimum.accumulate(idx[::-1])[::-1]

    def time_of(self, i):
        return self.t0 + 60 * np.asarray(i)


def load_1m(symbol: str, market: str = "spot", allow_holdout: bool = False, npy_dir: str | None = None) -> M1:
    """Load the stored grid. REFUSES (raises HoldoutError) when the stored range reaches 2025-09-01 unless allow_holdout=True."""
    d = npy_dir or os.path.join(NPY, market, symbol)
    with open(os.path.join(d, "meta.json")) as f:
        meta = json.load(f)
    t0, n = int(meta["t0"]), int(meta["n_grid"])
    last_minute = t0 + 60 * (n - 1)
    guard_no_holdout(np.array([last_minute]), allow_holdout)
    arrs = {k: np.load(os.path.join(d, f"{k}.npy"), allow_pickle=False) for k in ("o", "h", "l", "c", "v", "qv")}
    if len(arrs["c"]) != n:
        raise ValueError("stored grid length differs from its meta")
    return M1(symbol, market, t0, **arrs)
