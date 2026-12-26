"""Run one study on one asset x timeframe: detect -> judge on 1m bars -> matched random baseline -> TRAIN selection ->
VALIDATE verdict. SEARCH period only; the loader refuses anything from 2025-09-01.

Protocol (fixed before any result; plan section 6 and the P1 brief):
  * a plan belongs to the segment in which it became KNOWN (close of its bar). TRAIN = 2020-09-01..2023-08-31,
    VALIDATE = 2023-09-01..2025-08-31. A plan whose horizon runs past its segment's end is CENSORED (no result): a TRAIN
    result never uses VALIDATE prices and a VALIDATE result never needs the holdout.
  * variant selection: TRAIN only, by the t-statistic of (real net R - matched baseline net R) at cost x1; never by return.
    A variant with fewer than 20 matched TRAIN trades cannot be selected on its t (n < 20 is luck). Nothing positive, or a
    tie -> the first declared variant. VALIDATE is computed for the selected variant ONLY.
  * baseline: for each real resolved trade, K random bars of the same asset, timeframe, segment and regime cell
    (trend x volatility x weekday/weekend); the same direction, entry type, horizon and the same entry / stop / target
    distances in ATR units (Wilder ATR14 at the real bar -> at the random bar), judged by the same fill engine and costs.
  * intervals: 95 % percentile CLUSTER bootstrap, clusters = UTC weeks (Monday 00:00) of the setup, seeded.
"""
from __future__ import annotations

import os
import time

import numpy as np

from . import fills
from .bars import aggregate, atr_wilder, segments
from .common import ALL_SYMBOLS, HOLDOUT_END, HOLDOUT_START, SEARCH_START, TFS, TRAIN_END
from .costs import cost_bps, cost_r
from .data import load_1m
from .detectors import DETECTORS
from .detectors2 import VIEW_DETECTORS
from .waves import elliott_plans, wolfe_plans

DETECTORS = {**DETECTORS, "wolfe": lambda o, h, l, c, v: wolfe_plans(o, h, l, c, L=int(v)), "elliott": lambda o, h, l, c, v: elliott_plans(o, h, l, c, L=int(v))}
from .regime import bar_labels, cell_name, daily_bars, daily_labels
from .view import view_of
from .stats import boot_mean_ci_cluster, t_stat, verdict

# HOLDOUT is only reachable from p1/holdout.py: on the SEARCH grid (all load_1m ever returns without allow_holdout=True)
# no bar lies inside it, so evaluating it here finds nothing and reads nothing.
SEG = {"TRAIN": (SEARCH_START, TRAIN_END), "VALIDATE": (TRAIN_END, HOLDOUT_START), "HOLDOUT": (HOLDOUT_START, HOLDOUT_END)}
SEG_IDX = {"TRAIN": 0, "VALIDATE": 1, "HOLDOUT": 2}
STUDY_IDX = {"zigzag": 1, "fib": 2, "swing": 3, "forecast": 4, "wolfe": 6, "elliott": 7, "trend_pullback": 10, "asia_sweep": 11,
             "break_retest": 12, "range_revert_v2": 13, "smc_ob_v1": 14, "smc_ob_v2": 15}
MARKET_LABEL = {"spot": "SPOT", "um": "PERP"}
MARKET_SEED = {"spot": 0, "um": 100}        # added to the study index in every seed: SPOT seeds are exactly those of p1-v1
MIN_SEGMENT_BARS = 300
WEEK0 = 345600           # 1970-01-05 00:00 UTC, a Monday


def load_funding(symbol: str, t0: int, npy_dir: str | None = None):
    """(minute index on the 1m grid, rate) of every USD-M funding settlement of the SEARCH period, at its ACTUAL timestamp
    (the archive's calc_time, floored to the second by build_funding). The holdout guard is the builder's: nothing after
    2025-08 is in the store."""
    from .common import NPY, guard_no_holdout
    d = npy_dir or os.path.join(NPY, "funding", symbol)
    t = np.load(os.path.join(d, "t.npy"), allow_pickle=False)
    rate = np.load(os.path.join(d, "rate.npy"), allow_pickle=False)
    guard_no_holdout(t)
    return ((t - t0) // 60).astype(np.int64), rate.astype(np.float64)


class Ctx:
    def __init__(self, symbol: str, tf: str, m1=None, market: str = "spot", funding=None):
        self.symbol, self.tf, self.market = symbol, tf, market
        self.m1 = m1 if m1 is not None else load_1m(symbol, market)          # allow_holdout is never passed
        self.bars = aggregate(self.m1, tf)
        if self.bars.m1_offset != 0:
            raise ValueError("the grid must start on the timeframe's UTC boundary")
        self.atr = atr_wilder(self.bars)
        self.daily = daily_bars(self.m1)
        self.lab = bar_labels(self.m1, self.bars.t, daily_labels(self.daily))
        self.tf_s = 60 * self.bars.tf_min
        # PERP only: funding is a holding cost charged at its actual settlement timestamps. SPOT has none (None, never 0-filled).
        self.funding = funding if funding is not None else (load_funding(symbol, self.m1.t0) if market == "um" and m1 is None else None)

    def view(self):
        V = view_of(self.bars, self.daily, self.symbol)
        V.aux["h4"] = lambda: view_of(aggregate(self.m1, "H4"))
        return V


def funding_r(ctx: Ctx, direction: int, fill_idx: int, exit_idx: int, risk: float) -> tuple[float, int]:
    """(funding paid by the position in R, number of settlements). A settlement at minute m is paid by a position that was
    filled in an EARLIER minute and left in minute m or later: fill_idx < m <= exit_idx. A long pays rate x notional when the
    rate is positive, a short receives it. Notional = the 1m OPEN at the settlement minute (the archive has no mark price)."""
    if ctx.funding is None:
        return 0.0, 0
    fi, rate = ctx.funding
    a = int(np.searchsorted(fi, fill_idx, side="right"))
    b = int(np.searchsorted(fi, exit_idx, side="right"))
    if b <= a:
        return 0.0, 0
    px = ctx.m1.o[fi[a:b]]
    if not np.isfinite(px).all():
        raise ValueError("a funding settlement falls on a missing minute inside a judged trade")
    return float(direction * (rate[a:b] * px).sum() / risk), b - a


def detect(ctx: Ctx, study: str, value) -> tuple[list[dict], dict]:
    """Detector over every contiguous run of complete bars; plan indices made global."""
    b = ctx.bars
    plans, info = [], {"segments": 0, "detected": 0, "skipped": 0, "not_recordable": 0, "lags": [], "same_bar_pivots": 0}
    if study in VIEW_DETECTORS:                          # studies 4-12: the detector gets the whole series and returns global indices
        res = VIEW_DETECTORS[study](ctx.view(), value)
        info["segments"] = len(segments(b.complete, MIN_SEGMENT_BARS))
        info["extra"] = {k: v for k, v in res.items() if k != "plans" and isinstance(v, (int, float, str))}
        for p in res["plans"]:
            info["detected"] += 1
            if p["skip"]:
                info["skipped"] += 1
            elif not p["recordable"]:
                info["not_recordable"] += 1
            plans.append(dict(p))
        plans.sort(key=lambda p: p["j"])
        return plans, info
    for a, e in segments(b.complete, MIN_SEGMENT_BARS):
        res = DETECTORS[study](b.o[a:e], b.h[a:e], b.l[a:e], b.c[a:e], value)
        info["segments"] += 1
        for p in res["plans"]:
            q = dict(p)
            q["j"] = p["j"] + a
            info["detected"] += 1
            if q["skip"]:
                info["skipped"] += 1
            elif not q["recordable"]:
                info["not_recordable"] += 1
            elif study == "fib" and (q["a_i"] == q["b_i"] or q["b_i"] == q["c_i"]):
                info["same_bar_pivots"] += 1          # two of A, B, C are the high and the low of ONE bar (order inside it unknown)
            plans.append(q)
        if study == "zigzag":
            info["lags"].extend((p["ci"] + a, p["ci"] - p["i"]) for p in res["log"])
    plans.sort(key=lambda p: p["j"])
    return plans, info


def draw_baseline_bars(rng, candidates: np.ndarray, j: int, K: int) -> np.ndarray:
    """K bar indices drawn uniformly WITH replacement from `candidates` (sorted; the bars of the real trade's own segment and
    regime cell), never the real trade's own bar j."""
    pos = int(np.searchsorted(candidates, j))
    if pos < candidates.size and candidates[pos] == j:
        u = rng.integers(0, candidates.size - 1, K)
        u[u >= pos] += 1
    else:
        u = rng.integers(0, candidates.size, K)
    return candidates[u]


def baseline_levels(entry, sl, tp1, tp2, close_real, atr_real, close_rand, atr_rand):
    """The real plan's geometry moved to a random bar: every distance (entry from the bar's close, stop / TP1 / TP2 from the
    entry) is kept in ATR units — ATR at the real bar -> ATR at the random bar."""
    k = atr_rand / atr_real
    e2 = close_rand + (entry - close_real) * k
    return e2, e2 + (sl - entry) * k, e2 + (tp1 - entry) * k, e2 + (tp2 - entry) * k


def _ci(x, weeks, seed, B):
    m, lo, hi = boot_mean_ci_cluster(x, weeks, seed, B)
    return [m, lo, hi]


def evaluate(ctx: Ctx, study: str, variant_idx: int, plans: list[dict], seg_name: str, cfg: dict, save_path: str | None = None) -> dict:
    m1, b = ctx.m1, ctx.bars
    s0, s1 = SEG[seg_name]
    lim_idx = (s1 - m1.t0) // 60
    K = int(cfg["baseline_k"])
    B = int(cfg["bootstrap_resamples"])
    mults = list(cfg["cost_multipliers"])
    sym_i, tf_i = ALL_SYMBOLS.index(ctx.symbol), TFS.index(ctx.tf)      # BTC / ETH / SOL keep 0, 1, 2: the P1 seeds are unchanged
    seed = [int(cfg["base_seed"]), STUDY_IDX[study] + MARKET_SEED[ctx.market], sym_i, tf_i, variant_idx, SEG_IDX[seg_name]]
    if ctx.market == "um":                              # the perpetual's own fee assumptions (declared in config before the first PERP run)
        cfg = {**cfg, **cfg["perp_costs"]}
    rng = np.random.default_rng(seed + [1])
    known_t_all = b.t + ctx.tf_s
    in_seg = (known_t_all >= s0) & (known_t_all < s1) & b.complete & np.isfinite(ctx.atr)
    cells = ctx.lab["cell"]
    cand = {int(cl): np.nonzero(in_seg & (cells == cl))[0] for cl in np.unique(cells[in_seg])}

    counts = {k: 0 for k in fills.ST_CODE}
    counts["NO_ATR"] = 0
    rows = []                                           # resolved real trades
    amb = {"all": [0, 0.0, 0.0], "certain": [0, 0.0, 0.0]}      # n, sum gross R, sum net R x1 of AMBIGUOUS plans read as stop-losses
    base_counts = {k: 0 for k in fills.ST_CODE}
    base_counts["INVALID_LEVEL"] = 0
    n_draws = 0
    base_pool = [0.0, 0.0, 0]                           # sum net1, sum net2, n
    t_sim = time.time()
    for p in plans:
        if p["skip"] or not p["recordable"]:
            continue
        j = p["j"]
        kt = int(known_t_all[j])
        if not (s0 <= kt < s1):
            continue
        aj = float(ctx.atr[j])
        if not np.isfinite(aj) or aj <= 0:
            counts["NO_ATR"] += 1
            continue
        hz = p["horizon"] * b.tf_min
        r = fills.simulate(m1, p["dir"], p["etype"], p["entry"], p["sl"], p["tp1"], p["tp2"], int(b.m1_index_of_close(j)), hz, b.tf_min, p["inval"], lim_idx)
        counts[r["status"]] += 1
        if r["status"] == fills.AMBIGUOUS:
            # DIAGNOSTIC ONLY (REVIEW 2026-12-26; not part of selection or verdict): what the excluded AMBIGUOUS plans would
            # cost if each were the stop-loss it may have been (all of them = the worst case; the CERTAIN_LOSS ones are
            # losses whatever the order inside the minute).
            g_amb = -abs(r["fill"] - p["sl"]) / abs(p["entry"] - p["sl"])
            n_amb = g_amb - cost_r(cost_bps(p["etype"], "SL", ctx.symbol, cfg, mults[0]), p["entry"], p["sl"])
            amb["all"][0] += 1
            amb["all"][1] += g_amb
            amb["all"][2] += n_amb
            if r.get("amb") == "CERTAIN_LOSS":
                amb["certain"][0] += 1
                amb["certain"][1] += g_amb
                amb["certain"][2] += n_amb
        if r["status"] not in fills.RESOLVED:
            continue
        gross = r["gross_r"]
        fr, fn_ = funding_r(ctx, p["dir"], r["fill_idx"], r["exit_idx"], abs(p["entry"] - p["sl"]))       # 0.0 on SPOT
        c1 = cost_r(cost_bps(p["etype"], r["exit"], ctx.symbol, cfg, mults[0]), p["entry"], p["sl"]) + fr
        c2 = cost_r(cost_bps(p["etype"], r["exit"], ctx.symbol, cfg, mults[1]), p["entry"], p["sl"]) + fr
        # ---- matched random baseline
        cl = int(cells[j])
        cd = cand.get(cl)
        bn1, bn2, bg, nb = np.nan, np.nan, np.nan, 0
        if cd is not None and cd.size >= 2:
            draws = draw_baseline_bars(rng, cd, j, K)
            cj = float(b.c[j])
            s1_, s2_, sg_ = 0.0, 0.0, 0.0
            for rj in draws:
                rj = int(rj)
                e2, sl2, t12, t22 = baseline_levels(p["entry"], p["sl"], p["tp1"], p["tp2"], cj, aj, float(b.c[rj]), float(ctx.atr[rj]))
                n_draws += 1
                if min(e2, sl2, t12, t22) <= 0:
                    base_counts["INVALID_LEVEL"] += 1
                    continue
                rr = fills.simulate(m1, p["dir"], p["etype"], e2, sl2, t12, t22, int(b.m1_index_of_close(rj)), hz, b.tf_min,
                                    sl2 if p["inval"] is not None else None, lim_idx)
                base_counts[rr["status"]] += 1
                if rr["status"] in fills.RESOLVED:
                    g2 = rr["gross_r"]
                    fr2, _ = funding_r(ctx, p["dir"], rr["fill_idx"], rr["exit_idx"], abs(e2 - sl2))
                    k1 = g2 - cost_r(cost_bps(p["etype"], rr["exit"], ctx.symbol, cfg, mults[0]), e2, sl2) - fr2
                    k2 = g2 - cost_r(cost_bps(p["etype"], rr["exit"], ctx.symbol, cfg, mults[1]), e2, sl2) - fr2
                    s1_ += k1
                    s2_ += k2
                    sg_ += g2
                    nb += 1
            if nb:
                bn1, bn2, bg = s1_ / nb, s2_ / nb, sg_ / nb
                base_pool[0] += s1_
                base_pool[1] += s2_
                base_pool[2] += nb
        rows.append((j, kt, p["dir"], fills.ST_CODE[r["status"]], gross, gross - c1, gross - c2, 1 if r["tp1"] else 0, cl, (kt - WEEK0) // 604800,
                     c1, abs(p["entry"] - p["sl"]) / aj, bn1, bn2, nb, r["fill_idx"], r["exit_idx"],
                     1 if p.get("with_structure") else 0, p["entry"], p["sl"], p["tp1"], p["tp2"], bg, fr, fn_))
    sim_seconds = time.time() - t_sim
    cols = ("j", "known_t", "dir", "status", "gross", "net1", "net2", "tp1", "cell", "week", "cost_r1", "risk_atr", "base_net1", "base_net2", "base_n",
            "fill_idx", "exit_idx", "with_structure", "entry", "sl", "tp1_px", "tp2_px", "base_gross", "fund_r", "fund_n")
    A = np.array(rows, dtype=np.float64).reshape(len(rows), len(cols))
    T = {c: A[:, i] for i, c in enumerate(cols)}
    if save_path:
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        np.savez_compressed(save_path, **T)
    n = len(rows)
    sum_g, sum_n1 = (float(T["gross"].sum()), float(T["net1"].sum())) if rows else (0.0, 0.0)

    def _with(k):
        m = n + amb[k][0]
        return {"n_added": amb[k][0], "n": m, "gross": (sum_g + amb[k][1]) / m if m else None, "net1": (sum_n1 + amb[k][2]) / m if m else None}
    amb_diag = {"certain_losses_counted": _with("certain"), "all_ambiguous_as_stop": _with("all"),
                "note": "diagnostic only: the verdict and the selection read the resolved trades (AMBIGUOUS excluded), as fixed beforehand"}
    out = {"segment": seg_name, "ambiguous_sensitivity": amb_diag, "n_plans_judged": int(sum(counts.values())), "status_counts": counts, "n": n,
           "n_ambiguous": counts["AMBIGUOUS"], "seed": seed, "baseline_k": K, "sim_seconds": round(sim_seconds, 1)}
    if n == 0:
        out.update({"tp1_rate": None, "exits": {}, "gross": [None, None, None], "net1": [None, None, None], "net2": [None, None, None],
                    "baseline": {"draws": n_draws, "status_counts": base_counts, "resolved": base_pool[2], "mean_net1_matched": None, "mean_net2_matched": None,
                                 "mean_net1_pooled": None}, "n_matched": 0, "diff1": [None, None, None], "diff2": [None, None, None], "t_diff1": None,
                    "cells": {}, "median_cost_r1": None, "median_risk_atr": None, "diff_gross": [None, None, None], "mean_cost_r1": None})
        return out
    wk = T["week"].astype(np.int64)
    matched = T["base_n"] > 0
    d1 = (T["net1"] - T["base_net1"])[matched]
    d2 = (T["net2"] - T["base_net2"])[matched]
    st = T["status"].astype(int)
    out.update({
        "tp1_rate": float(T["tp1"].mean()),
        "exits": {"SL": int((st == fills.ST_CODE["SL"]).sum()), "TP2": int((st == fills.ST_CODE["TP2"]).sum()), "EXPIRED": int((st == fills.ST_CODE["EXPIRED"]).sum())},
        "gross": _ci(T["gross"], wk, seed + [2], B),
        "net1": _ci(T["net1"], wk, seed + [3], B),
        "net2": _ci(T["net2"], wk, seed + [4], B),
        "baseline": {"draws": n_draws, "status_counts": base_counts, "resolved": int(base_pool[2]),
                     "mean_net1_matched": float(T["base_net1"][matched].mean()) if matched.any() else None,
                     "mean_net2_matched": float(T["base_net2"][matched].mean()) if matched.any() else None,
                     "mean_gross_matched": float(T["base_gross"][matched].mean()) if matched.any() else None,
                     "mean_cost_r1_matched": float((T["base_gross"] - T["base_net1"])[matched].mean()) if matched.any() else None,
                     "mean_net1_pooled": base_pool[0] / base_pool[2] if base_pool[2] else None,
                     "mean_net2_pooled": base_pool[1] / base_pool[2] if base_pool[2] else None},
        "n_matched": int(matched.sum()),
        "diff1": _ci(d1, wk[matched], seed + [5], B) if matched.any() else [None, None, None],
        "diff2": _ci(d2, wk[matched], seed + [6], B) if matched.any() else [None, None, None],
        "t_diff1": t_stat(d1),
        # diagnostic only (not part of selection or verdict): the same difference BEFORE costs, and the mean cost in R
        "diff_gross": _ci((T["gross"] - T["base_gross"])[matched], wk[matched], seed + [8], B) if matched.any() else [None, None, None],
        "mean_cost_r1": float((T["gross"] - T["net1"]).mean()),
        "median_cost_r1": float(np.median(T["cost_r1"])),
        "median_risk_atr": float(np.median(T["risk_atr"])),
        "n_weeks": int(np.unique(wk).size),
    })
    if ctx.funding is not None:
        out["funding"] = {"mean_funding_r": float(T["fund_r"].mean()), "mean_settlements_per_trade": float(T["fund_n"].mean()),
                          "share_of_trades_with_a_settlement": float((T["fund_n"] > 0).mean()),
                          "note": "funding is inside net1 and net2 (charged once, not multiplied with the fees)"}
    cells_out = {}
    min_n = int(cfg["min_n_verdict"])
    for cl in np.unique(T["cell"]).astype(int):
        mk = T["cell"] == cl
        k = int(mk.sum())
        row = {"n": k, "mean_gross": float(T["gross"][mk].mean()), "mean_net1": float(T["net1"][mk].mean())}
        mm = mk & matched
        row["mean_diff1"] = float((T["net1"] - T["base_net1"])[mm].mean()) if mm.any() else None
        if k < min_n:
            row["read"] = "CANNOT SEPARATE"
        else:
            _, lo, hi = boot_mean_ci_cluster(T["net1"][mk], wk[mk], seed + [7, int(cl)], B)
            row["net1_ci"] = [lo, hi]
            row["read"] = "n >= 100" if k >= int(cfg["judge_n"]) else "THIN (under 100)"
        cells_out[cell_name(cl)] = row
    out["cells"] = cells_out
    if study in ("swing", "elliott"):          # elliott: with_structure = setup A (wave-3 trigger, with the impulse); against = setup B (five waves done)
        split = {}
        for name, flag in (("with_structure", 1), ("against_structure", 0)):
            mk = T["with_structure"] == flag
            k = int(mk.sum())
            split[name] = {"n": k, "mean_net1": float(T["net1"][mk].mean()) if k else None,
                           "mean_diff1": float((T["net1"] - T["base_net1"])[mk & matched].mean()) if (mk & matched).any() else None,
                           "read": "CANNOT SEPARATE" if k < min_n else ("THIN (under 100)" if k < int(cfg["judge_n"]) else "n >= 100")}
        out["structure_split"] = split
    return out


def select_variant(train: list[dict], min_n: int = 20) -> tuple[int, str]:
    """Index of the selected variant from TRAIN results (declared order), and why."""
    best, best_t = None, None
    for i, r in enumerate(train):
        t = r.get("t_diff1")
        if t is None or r.get("n_matched", 0) < min_n or not (t > 0):
            continue
        if best_t is None or t > best_t:           # strict: a tie keeps the earlier declared variant
            best, best_t = i, t
    if best is None:
        return 0, "no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant"
    return best, f"highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = {best_t:.2f}"


def prefix_check(study: str, value, o, h, l, c, N: int, M: int) -> dict:
    """No-look-ahead: detect on bars[:N] and on bars[:N+M]; every plan known by bar N-1 must be identical."""
    def key(p):
        return tuple((k, (round(v, 10) if isinstance(v, float) else v)) for k, v in sorted(p.items()) if not isinstance(v, dict))
    A = DETECTORS[study](o[:N], h[:N], l[:N], c[:N], value)
    Bv = DETECTORS[study](o[:N + M], h[:N + M], l[:N + M], c[:N + M], value)
    pa = [key(p) for p in A["plans"]]
    pb = [key(p) for p in Bv["plans"] if p["j"] <= N - 1]
    res = {"N": N, "M": M, "plans_compared": len(pa), "plans_differ": sum(1 for x, y in zip(pa, pb) if x != y) + abs(len(pa) - len(pb))}
    if study == "zigzag":
        def lk(p):
            s = p["start"]
            return (p["kind"], p["i"], p["price"], p["ci"], p["label"], p["n_before"], (s["i"], s["kind"]) if s else None)
        la = [lk(p) for p in A["log"]]
        lb = [lk(p) for p in Bv["log"] if p["ci"] <= N - 1]
        res["pivots_compared"] = len(la)
        res["pivots_differ"] = (sum(1 for x, y in zip(la, lb) if x != y) + abs(len(la) - len(lb)))
    return res


def prefix_check_view(study: str, value, V, N: int, M: int) -> dict:
    """No-look-ahead for a View detector: on V.head(N) and V.head(N + M) every plan known by bar N-1 must be identical."""
    def key(p):
        return tuple((k, (round(v, 10) if isinstance(v, float) else v)) for k, v in sorted(p.items()) if not isinstance(v, (dict, list)))
    pa = [key(p) for p in VIEW_DETECTORS[study](V.head(N), value)["plans"]]
    pb = [key(p) for p in VIEW_DETECTORS[study](V.head(N + M), value)["plans"] if p["j"] <= N - 1]
    return {"N": N, "M": M, "plans_compared": len(pa), "plans_differ": sum(1 for x, y in zip(pa, pb) if x != y) + abs(len(pa) - len(pb))}


def run_combo(study: str, symbol: str, tf: str, cfg: dict, raw_dir: str | None = None, ctx: Ctx | None = None, market: str = "spot") -> dict:
    t0 = time.time()
    ctx = ctx or Ctx(symbol, tf, market=market)
    values = cfg["variants"][study]["values"]
    out = {"study": study, "symbol": symbol, "tf": tf, "market": MARKET_LABEL[ctx.market], "venue": "Binance",
           "source": "data.binance.vision spot 1m klines" if ctx.market == "spot" else "data.binance.vision USD-M futures 1m klines + fundingRate",
           "param": cfg["variants"][study]["param"], "variants": [], "bars": int(ctx.bars.n), "bars_incomplete": int((~ctx.bars.complete).sum())}
    all_plans = []
    train = []
    for vi, v in enumerate(values):
        td = time.time()
        plans, info = detect(ctx, study, v)
        det_s = time.time() - td
        all_plans.append(plans)
        sp = os.path.join(raw_dir, f"{study}_{symbol}_{tf}_v{vi}_TRAIN.npz") if raw_dir else None
        tr = evaluate(ctx, study, vi, plans, "TRAIN", cfg, sp)
        train.append(tr)
        vrec = {"value": v, "detect_seconds": round(det_s, 1), "detected": info["detected"], "skipped_passed": info["skipped"],
                "not_recordable": info["not_recordable"], "segments": info["segments"], "same_bar_pivots": info["same_bar_pivots"], "TRAIN": tr}
        if info.get("extra"):
            vrec["detector_counts"] = info["extra"]
        if study == "zigzag" and info["lags"]:
            lg = np.array([x[1] for x in info["lags"] if ctx.bars.t[x[0]] + ctx.tf_s < TRAIN_END], dtype=np.float64)
            if lg.size:
                vrec["pivot_lag_bars_TRAIN"] = {"n_pivots": int(lg.size), "median": float(np.median(lg)), "mean": float(lg.mean()),
                                                "p90": float(np.quantile(lg, 0.9)), "max": float(lg.max())}
        out["variants"].append(vrec)
    sel, why = select_variant(train, int(cfg["min_n_verdict"]))
    out["selected_index"], out["selected_value"], out["selection_reason"] = sel, values[sel], why
    sp = os.path.join(raw_dir, f"{study}_{symbol}_{tf}_v{sel}_VALIDATE.npz") if raw_dir else None
    val = evaluate(ctx, study, sel, all_plans[sel], "VALIDATE", cfg, sp)
    out["VALIDATE"] = val
    out["verdict"] = verdict(val["n"], val["gross"], val["net1"], val["net2"], val["diff1"], int(cfg["min_n_verdict"]), int(cfg["judge_n"]))
    # no-look-ahead on REAL bars, on the longest complete run inside TRAIN (the selected value; VALIDATE bars are not needed for it)
    b = ctx.bars
    train_end_bar = int(np.searchsorted(b.t, TRAIN_END))
    segs = [(a, min(e, train_end_bar)) for a, e in segments(b.complete, MIN_SEGMENT_BARS) if a < train_end_bar]
    a, e = max(segs, key=lambda s: s[1] - s[0])
    span = min(e - a, 60000)
    N = span // 2
    M = min(span - N, 5000)
    if study in VIEW_DETECTORS:
        out["prefix_check_real_bars"] = prefix_check_view(study, values[sel], ctx.view().cut(a, a + span), N, M)
    else:
        out["prefix_check_real_bars"] = prefix_check(study, values[sel], b.o[a:a + span], b.h[a:a + span], b.l[a:a + span], b.c[a:a + span], N, M)
    out["seconds"] = round(time.time() - t0, 1)
    return out
