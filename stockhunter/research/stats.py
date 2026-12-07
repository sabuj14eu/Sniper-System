"""Cell statistics with their uncertainty, the multiple-testing correction, and the verdict rules of
design §7. Deterministic: the bootstrap is seeded from the registry."""
from __future__ import annotations

import random
import statistics
from datetime import date

ZERO_EPS = 1e-9          # a resample mean this close to 0 IS 0 (floating-point order must not decide a p-value)
LUCK, EARLY, OK = "LUCK — n<20", "EARLY — judge at ~100", "SAMPLE OK"


def label(n: int, cfg: dict) -> str:
    return LUCK if n < int(cfg.get("min_n", 20)) else EARLY if n < int(cfg.get("judge_n", 100)) else OK


def block_bootstrap(values: list[float], blocks: list[date], resamples: int, seed: int) -> tuple[float | None, float | None, float | None]:
    """95 % interval of the mean and a one-sided p (mean ≤ 0), resampling whole SESSIONS (blocks), so trades
    of one day — which share the market's mood — are never treated as independent. Returns (lo, hi, p)."""
    if not values:
        return None, None, None
    by_block: dict[date, list[float]] = {}
    for v, b in zip(values, blocks):
        by_block.setdefault(b, []).append(v)
    keys = sorted(by_block)
    if len(keys) < 2:
        return None, None, None
    rng = random.Random(seed)
    # 5.259: a resample's pooled mean is (sum of the picked blocks' sums) / (sum of their counts) — the same
    # draws as pooling the values, without building the pool (regime H cells carry 10^4-10^5 trades). NOT bit-equal:
    # adding in another order moves a mean by ~1e-17, which used to decide whether an exactly-zero mean counted as
    # "<= 0" (review, 2026-12-07: 7 of 400 cases moved p). So a mean within ZERO_EPS of 0 now counts as 0 —
    # an order-independent rule — and the interval is rounded after the same tolerance.
    sums = [sum(by_block[k]) for k in keys]
    counts = [len(by_block[k]) for k in keys]
    means = []
    for _ in range(resamples):
        tot = cnt = 0
        for _k in keys:
            j = rng.randrange(len(keys))
            tot += sums[j]
            cnt += counts[j]
        m = tot / cnt
        means.append(0.0 if abs(m) < ZERO_EPS else m)
    means.sort()
    lo = means[int(0.025 * (len(means) - 1))]
    hi = means[int(0.975 * (len(means) - 1))]
    p = max(sum(1 for m in means if m <= 0) / len(means), 1.0 / (len(means) + 1))
    return round(lo, 3), round(hi, 3), round(p, 4)


def profit_factor(values: list[float]) -> float | None:
    g = sum(v for v in values if v > 0)
    l = -sum(v for v in values if v < 0)
    if l <= 0:
        return None
    return round(g / l, 2)


def max_drawdown(values: list[float]) -> float:
    peak = cum = dd = 0.0
    for v in values:
        cum += v
        peak = max(peak, cum)
        dd = min(dd, cum - peak)
    return round(dd, 2)


def cell(net: list[float], blocks: list[date], cfg: dict, exits: list[str] | None = None) -> dict:
    """One cell: n, wins/losses/BE, win rate, mean, median, 95 % CI, one-sided p, PF and drawdown only at
    n ≥ the floor, exits by kind, label."""
    n = len(net)
    thr = float(cfg.get("win_threshold_r", 0.05))
    wins = sum(1 for v in net if v > thr)
    losses = sum(1 for v in net if v < -thr)
    lo, hi, p = block_bootstrap(net, blocks, int(cfg.get("bootstrap_resamples", 2000)), int(cfg.get("bootstrap_seed", 0))) if n else (None, None, None)
    floor = int(cfg.get("min_n", 20))
    by_exit: dict[str, int] = {}
    for k in exits or []:
        by_exit[k] = by_exit.get(k, 0) + 1
    return {"n": n, "wins": wins, "losses": losses, "breakeven": n - wins - losses,
            "win_rate_pct": round(wins / n * 100, 1) if n else None,
            "mean_r": round(sum(net) / n, 3) if n else None, "median_r": round(statistics.median(net), 3) if n else None,
            "ci_lo": lo, "ci_hi": hi, "p_one_sided": p,
            "profit_factor": profit_factor(net) if n >= floor else None,
            "max_drawdown_r": max_drawdown(net) if n >= floor else None,
            "gross_total_r": round(sum(net), 2) if n else None, "by_exit": dict(sorted(by_exit.items())), "label": label(n, cfg)}


def holm(pvals: dict[str, float | None], m_total: int) -> dict[str, float | None]:
    """Holm step-down with the FULL registry as the family size (m_total), so running a subset never
    buys a looser correction. None stays None."""
    items = [(k, p) for k, p in pvals.items() if p is not None]
    items.sort(key=lambda kv: kv[1])
    out: dict[str, float | None] = {k: None for k in pvals}
    running = 0.0
    for i, (k, p) in enumerate(items):
        adj = min(1.0, (max(m_total, len(items)) - i) * p)
        running = max(running, adj)
        out[k] = round(running, 4)
    return out


def verdict(train: dict, val: dict, b0_val: dict | None, adj_p: float | None, cfg: dict) -> tuple[str, str]:
    """INCONCLUSIVE · NO EDGE · CANDIDATE, with the sentence that decided it (design §7). Only a CANDIDATE
    may spend the holdout; ROBUST / PROMISING are said only after that spend."""
    floor = int(cfg.get("min_n", 20))
    n_v, n_t = val.get("n", 0), train.get("n", 0)
    if n_v < floor or n_t < floor:
        return "INCONCLUSIVE", f"n below the floor (train {n_t}, validation {n_v} < {floor})"
    if val.get("ci_lo") is None or train.get("ci_lo") is None:
        return "INCONCLUSIVE", "too few sessions for a bootstrap interval"
    if (train.get("mean_r") or 0) * (val.get("mean_r") or 0) < 0:
        return "INCONCLUSIVE", f"train and validation disagree in sign ({train.get('mean_r')} vs {val.get('mean_r')})"
    if val["ci_lo"] <= 0 or train["ci_lo"] <= 0:
        return "NO EDGE", f"the 95 % interval of net expectancy reaches 0 (validation [{val['ci_lo']}, {val['ci_hi']}])"
    pf = val.get("profit_factor")
    if pf is None or pf < float(cfg.get("pf_min", 1.3)):
        return "NO EDGE", f"profit factor {pf} below {cfg.get('pf_min', 1.3)} after costs"
    if b0_val and b0_val.get("max_drawdown_r") is not None and val.get("max_drawdown_r") is not None:
        tol = 1.0 + float(cfg.get("drawdown_tolerance", 0.2))
        if val["max_drawdown_r"] < b0_val["max_drawdown_r"] * tol:
            return "NO EDGE", f"drawdown {val['max_drawdown_r']} R worse than B0's {b0_val['max_drawdown_r']} R by more than {int((tol - 1) * 100)} %"
    if adj_p is None or adj_p >= float(cfg.get("alpha", 0.05)):
        return "NO EDGE", f"Holm-adjusted p {adj_p} ≥ {cfg.get('alpha', 0.05)} across the registry"
    return "CANDIDATE", f"interval above 0 on train and validation, PF {pf}, Holm p {adj_p} — may spend the holdout once"
