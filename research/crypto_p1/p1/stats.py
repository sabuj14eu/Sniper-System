"""Seeded bootstrap intervals and the verdict rule (fixed before any result was seen: plan section 6 + the P1 brief)."""
from __future__ import annotations

import math

import numpy as np


def boot_mean_ci(x, seed, B: int = 2000, alpha: float = 0.05):
    """Mean and the percentile bootstrap (1-alpha) interval of the mean. Returns (mean, lo, hi); (None, None, None) for n = 0;
    (mean, None, None) for n = 1."""
    x = np.asarray(x, dtype=np.float64)
    n = x.size
    if n == 0:
        return None, None, None
    m = float(x.mean())
    if n < 2:
        return m, None, None
    rng = np.random.default_rng(seed)
    means = np.empty(B)
    chunk = max(1, min(B, 4_000_000 // n))
    k = 0
    while k < B:
        b = min(chunk, B - k)
        idx = rng.integers(0, n, size=(b, n))
        means[k:k + b] = x[idx].mean(axis=1)
        k += b
    lo, hi = np.quantile(means, [alpha / 2, 1 - alpha / 2])
    return m, float(lo), float(hi)


def boot_mean_ci_cluster(x, clusters, seed, B: int = 2000, alpha: float = 0.05):
    """Mean of x and a CLUSTER bootstrap interval: whole clusters (here: UTC weeks of the setup) are resampled with
    replacement, so trades that overlap in time inside a week stay together. The statistic is sum(x)/count over the drawn
    clusters. Returns (mean, lo, hi); the interval is None with fewer than 2 clusters."""
    x = np.asarray(x, dtype=np.float64)
    if x.size == 0:
        return None, None, None
    m = float(x.mean())
    _, inv = np.unique(np.asarray(clusters), return_inverse=True)
    W = int(inv.max()) + 1
    if W < 2:
        return m, None, None
    S = np.bincount(inv, weights=x, minlength=W)
    N = np.bincount(inv, minlength=W).astype(np.float64)
    rng = np.random.default_rng(seed)
    means = np.empty(B)
    chunk = max(1, min(B, 4_000_000 // W))
    k = 0
    while k < B:
        b = min(chunk, B - k)
        idx = rng.integers(0, W, size=(b, W))
        means[k:k + b] = S[idx].sum(axis=1) / N[idx].sum(axis=1)
        k += b
    lo, hi = np.quantile(means, [alpha / 2, 1 - alpha / 2])
    return m, float(lo), float(hi)


def t_stat(d) -> float | None:
    """t-statistic of the mean of d against zero. None when n < 2 or the spread is zero."""
    d = np.asarray(d, dtype=np.float64)
    if d.size < 2:
        return None
    sd = float(d.std(ddof=1))
    if sd == 0:
        return None
    return float(d.mean() / (sd / math.sqrt(d.size)))


def verdict(n: int, gross, net1, net2, diff, min_n: int = 20, judge_n: int = 100) -> dict:
    """PROVISIONAL verdict from VALIDATE for the selected variant.
    gross, net1, diff = (mean, lo, hi); net2 = (mean, lo, hi) at double cost.
      n < 20                         -> CANNOT SEPARATE
      ROBUST (provisional) only if ALL: net1 mean > 0 and its 95 % lower bound > 0; net2 mean > 0; diff lower bound > 0
      NOT WORTH THE COST             : gross lower bound > 0 but net1 mean <= 0
      otherwise                      -> NOT ROBUST
      20 <= n < 100                  -> the verdict carries THIN ("under 100, not enough to judge")."""
    if n < min_n:
        return {"verdict": "CANNOT SEPARATE", "thin": False, "why": f"n = {n} < {min_n}"}
    thin = n < judge_n
    g_lo, n1, n1_lo, n2, d_lo = gross[1], net1[0], net1[1], net2[0], diff[1]
    robust = (n1 is not None and n1 > 0 and n1_lo is not None and n1_lo > 0 and n2 is not None and n2 > 0 and d_lo is not None and d_lo > 0)
    if robust:
        v, why = "ROBUST (provisional)", "net > 0 with lower bound > 0 at cost x1, net > 0 at cost x2, beats the baseline (difference lower bound > 0)"
    elif g_lo is not None and g_lo > 0 and n1 is not None and n1 <= 0:
        v, why = "NOT WORTH THE COST", "gross mean R lower bound > 0 but net mean R at cost x1 <= 0"
    else:
        fails = []
        if not (n1 is not None and n1 > 0):
            fails.append("net mean R at cost x1 <= 0")
        elif not (n1_lo is not None and n1_lo > 0):
            fails.append("net x1 lower bound <= 0")
        if not (n2 is not None and n2 > 0):
            fails.append("net mean R at cost x2 <= 0")
        if not (d_lo is not None and d_lo > 0):
            fails.append("does not beat the random baseline (difference lower bound <= 0)")
        v, why = "NOT ROBUST", "; ".join(fails)
    return {"verdict": v, "thin": thin, "why": why}
