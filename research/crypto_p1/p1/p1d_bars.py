"""P1d step 1 (P1D_PROTOCOL.md): the P1 one-minute SPOT grid -> the candles the Crypto Hunter engine reads (5m, 15m, 1h, 4h, 1d).

The engine was written for the EXCHANGE's own klines, so the candles here follow the exchange's rule, not P1's:
- a candle exists when AT LEAST ONE of its minutes was published; its open is the first published minute's open, its close the
  last one's close, its high / low the extremes, and every volume field the sum of the published minutes. That is what the
  exchange's own 5m ... 1d kline is over an interval in which it was partly halted;
- a candle NONE of whose minutes was published does not exist. It is a GAP, it is written nowhere and nothing is put in its place.
  (P1's own bars mark a partly published bucket INCOMPLETE and refuse it; the engine's coverage rule decides here instead:
  a stored series with a gap is GAPPED and its replay is NOT RUNNABLE.)

Nothing at or after 2025-09-01 00:00 UTC can come out: the grid P1 stored ends there and `rows` checks it again.
The output is plain CSV (one file per pair and timeframe) because the engine's environment has no numpy.
"""
from __future__ import annotations

import csv
import json
import os

import numpy as np

from .common import DATA, HOLDOUT_START, NPY, SEARCH_START, SYMBOLS, guard_no_holdout

TF_SEC = {"5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}
OUT = os.path.join(DATA, "p1d", "bars")
FIELDS = ("t", "o", "h", "l", "c", "v", "qv", "nt", "tbb", "tbq", "minutes")


def aggregate(t0: int, cols: dict, tf: str) -> dict:
    """`cols`: dense one-minute arrays (NaN = the minute was not published) starting at epoch second `t0`.
    Returns the candles of `tf` on the UTC grid that have at least one published minute, oldest first."""
    step = TF_SEC[tf]
    k = step // 60
    n = len(cols["c"])
    first = ((-t0) % step) // 60
    nb = (n - first) // k
    sl = slice(first, first + nb * k)
    present = np.isfinite(cols["c"][sl]).reshape(nb, k)
    cnt = present.sum(axis=1)
    keep = cnt > 0
    O, H, L, C = (cols[x][sl].reshape(nb, k) for x in ("o", "h", "l", "c"))
    i_first = np.argmax(present, axis=1)
    i_last = k - 1 - np.argmax(present[:, ::-1], axis=1)
    rows = np.arange(nb)
    with np.errstate(invalid="ignore", all="ignore"):
        h = np.where(keep, np.nanmax(np.where(present, H, -np.inf), axis=1), np.nan)
        l = np.where(keep, np.nanmin(np.where(present, L, np.inf), axis=1), np.nan)
    out = {"t": (t0 + 60 * (first + k * rows)).astype(np.int64)[keep], "o": O[rows, i_first][keep], "h": h[keep], "l": l[keep],
           "c": C[rows, i_last][keep], "minutes": cnt[keep].astype(np.int64)}
    for x in ("v", "qv", "nt", "tbb", "tbq"):
        out[x] = np.nansum(np.where(present, cols[x][sl].reshape(nb, k), 0.0), axis=1)[keep]
    return out


def load_grid(symbol: str, market: str = "spot") -> tuple[int, dict]:
    d = os.path.join(NPY, market, symbol)
    with open(os.path.join(d, "meta.json")) as f:
        meta = json.load(f)
    t0, n = int(meta["t0"]), int(meta["n_grid"])
    if t0 != SEARCH_START or t0 + 60 * n > HOLDOUT_START:
        raise ValueError(f"{symbol}: the stored grid leaves the SEARCH period")
    cols = {x: np.load(os.path.join(d, f"{x}.npy")) for x in ("o", "h", "l", "c", "v", "qv", "nt", "tbb", "tbq")}
    if any(len(a) != n for a in cols.values()):
        raise ValueError(f"{symbol}: column length differs from the grid")
    return t0, cols


def write_csv(path: str, bars: dict) -> None:
    guard_no_holdout(bars["t"])
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        for i in range(len(bars["t"])):
            w.writerow([int(bars["t"][i]), repr(float(bars["o"][i])), repr(float(bars["h"][i])), repr(float(bars["l"][i])), repr(float(bars["c"][i])),
                        repr(float(bars["v"][i])), repr(float(bars["qv"][i])), int(bars["nt"][i]), repr(float(bars["tbb"][i])),
                        repr(float(bars["tbq"][i])), int(bars["minutes"][i])])


def facts(bars: dict, tf: str) -> dict:
    step = TF_SEC[tf]
    t = bars["t"]
    d = np.diff(t)
    gaps = [(int(t[i] + step), int(d[i] // step - 1)) for i in np.nonzero(d > step)[0]]
    return {"candles": int(len(t)), "first": int(t[0]), "last": int(t[-1]), "missing_candles": int(sum(n for _, n in gaps)), "gaps": gaps,
            "partly_published": int((bars["minutes"] < step // 60).sum()), "zero_volume": int((bars["v"] <= 0).sum())}


def build(symbols=SYMBOLS, out_dir: str = OUT) -> dict:
    os.makedirs(out_dir, exist_ok=True)
    report = {}
    for s in symbols:
        t0, cols = load_grid(s)
        for tf in TF_SEC:
            bars = aggregate(t0, cols, tf)
            write_csv(os.path.join(out_dir, f"{s}_{tf}.csv"), bars)
            report[f"{s}:{tf}"] = facts(bars, tf)
    with open(os.path.join(out_dir, "build.json"), "w") as f:
        json.dump(report, f, indent=1)
    return report


def rolling_quote_volume(symbol: str, at_epoch: list[int], minutes: int = 1440) -> list:
    """Quote volume of the `minutes` one-minute bars that closed at or before each time (the exchange's rolling 24h figure, from the
    stored minutes). Returns (sum, missing_minutes) per time; a window that begins before the grid is (None, None)."""
    t0, cols = load_grid(symbol)
    qv = cols["qv"]
    miss = ~np.isfinite(qv)
    cs = np.concatenate(([0.0], np.cumsum(np.where(miss, 0.0, qv))))
    cm = np.concatenate(([0], np.cumsum(miss)))
    out = []
    for t in at_epoch:
        j = (int(t) - t0) // 60          # index of the first minute NOT yet closed at t
        i = j - minutes
        if i < 0 or j > len(qv):
            out.append((None, None))
        else:
            out.append((float(cs[j] - cs[i]), int(cm[j] - cm[i])))
    return out


if __name__ == "__main__":
    import sys

    rep = build()
    for k, v in rep.items():
        sys.stdout.write(f"{k} candles {v['candles']} missing {v['missing_candles']} gaps {len(v['gaps'])} partly {v['partly_published']} zero-volume {v['zero_volume']}\n")
