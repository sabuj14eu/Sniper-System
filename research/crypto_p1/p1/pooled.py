"""P1c reading (b): ONE pooled result per study x timeframe over the replication assets (P1C_PROTOCOL.md, section 5).

Every resolved VALIDATE trade of the selected variant of every pooled asset goes into one sample. The interval is a CLUSTER
bootstrap whose cluster is the UTC WEEK ACROSS ALL ASSETS: the week number of a trade is the same integer whatever asset it
came from, so all trades of all assets in one week are resampled together. That is the answer to "crypto pairs move
together": twelve assets in one week count as one draw, not as twelve.

BTC / ETH / SOL can NOT enter a pool: they are the sample the hypothesis came from (`check_pool` raises).
The verdict rule is `stats.verdict`, unchanged. Nothing here reads a price: it reads the per-trade arrays `study.evaluate` saved.
"""
from __future__ import annotations

import numpy as np

from .common import P1C_SYMBOLS, SYMBOLS, TFS
from .stats import boot_mean_ci_cluster, verdict

POOL_SEED = 900          # the seed slot a symbol index has in a per-asset run; no symbol has this index
NEED = ("gross", "net1", "net2", "base_net1", "base_net2", "base_gross", "base_n", "week")


def check_pool(symbols) -> tuple[str, ...]:
    """The assets a pool may hold: replication assets only, each once. Raises for BTC / ETH / SOL and for anything undeclared."""
    symbols = tuple(symbols)
    origin = [s for s in symbols if s in SYMBOLS]
    if origin:
        raise ValueError(f"{', '.join(origin)} cannot be pooled: the hypothesis came from this sample (P1C_PROTOCOL.md, 5b)")
    unknown = [s for s in symbols if s not in P1C_SYMBOLS]
    if unknown:
        raise ValueError(f"{', '.join(unknown)} is not a declared P1c asset")
    if len(set(symbols)) != len(symbols):
        raise ValueError("an asset is in the pool twice")
    return symbols


def _ci(x, weeks, seed, B):
    m, lo, hi = boot_mean_ci_cluster(x, weeks, seed, B)
    return [m, lo, hi]


def pool(trades: dict, study_idx: int, tf: str, cfg: dict) -> dict:
    """`trades`: {symbol: {column: array}} with the columns of NEED (one row per resolved VALIDATE trade; an asset with no
    trade has empty arrays). Returns the pooled numbers, their week-across-assets intervals, the verdict and the sign count."""
    symbols = check_pool(trades.keys())
    B = int(cfg["bootstrap_resamples"])
    seed = [int(cfg["base_seed"]), int(study_idx), POOL_SEED, TFS.index(tf)]
    col = {k: np.concatenate([np.asarray(trades[s][k], dtype=np.float64) for s in symbols]) if symbols else np.zeros(0) for k in NEED}
    n = int(col["gross"].size)
    per = {}
    for s in symbols:
        g = np.asarray(trades[s]["net1"], dtype=np.float64)
        per[s] = {"n": int(g.size), "mean_net1": float(g.mean()) if g.size else None,
                  "mean_gross": float(np.asarray(trades[s]["gross"], dtype=np.float64).mean()) if g.size else None}
    with_trades = [s for s in symbols if per[s]["n"] > 0]
    out = {"assets": list(symbols), "n_assets": len(symbols), "n": n, "per_asset": per,
           "assets_with_a_trade": len(with_trades), "assets_net1_positive": sum(1 for s in with_trades if per[s]["mean_net1"] > 0),
           "assets_n20": sum(1 for s in symbols if per[s]["n"] >= 20),
           "assets_n20_net1_positive": sum(1 for s in symbols if per[s]["n"] >= 20 and per[s]["mean_net1"] > 0),
           "cluster": "UTC week (Monday 00:00) across all pooled assets", "seed": seed, "bootstrap_resamples": B}
    if n == 0:
        nil = [None, None, None]
        out.update({"n_weeks": 0, "n_matched": 0, "gross": nil, "net1": nil, "net2": nil, "diff1": nil, "diff2": nil, "diff_gross": nil, "mean_cost_r1": None})
    else:
        wk = col["week"].astype(np.int64)
        matched = col["base_n"] > 0
        d1, d2 = (col["net1"] - col["base_net1"])[matched], (col["net2"] - col["base_net2"])[matched]
        nil = [None, None, None]
        out.update({
            "n_weeks": int(np.unique(wk).size), "n_matched": int(matched.sum()),
            "gross": _ci(col["gross"], wk, seed + [2], B), "net1": _ci(col["net1"], wk, seed + [3], B), "net2": _ci(col["net2"], wk, seed + [4], B),
            "diff1": _ci(d1, wk[matched], seed + [5], B) if matched.any() else nil,
            "diff2": _ci(d2, wk[matched], seed + [6], B) if matched.any() else nil,
            "diff_gross": _ci((col["gross"] - col["base_gross"])[matched], wk[matched], seed + [8], B) if matched.any() else nil,
            "mean_cost_r1": float((col["gross"] - col["net1"]).mean()),
        })
    out["verdict"] = verdict(n, out["gross"], out["net1"], out["net2"], out["diff1"], int(cfg["min_n_verdict"]), int(cfg["judge_n"]))
    out["candidate_for_holdout"] = out["verdict"]["verdict"].startswith("ROBUST")
    return out
