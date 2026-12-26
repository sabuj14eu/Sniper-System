"""FILL-ENGINE NULL CHECK on a synthetic, driftless random walk with a real tick path (no market data is read).

Why: on real bars the stop-entry studies showed a positive GROSS mean R on M1 for real plans AND for their random twins.
A random walk has no edge by construction, so whatever gross R the harness reports here is a property of the fill model
(an order filled at exactly its trigger price while the path has already stepped beyond it), not of any pattern.
Usage: python -I -m p1.null_check        -> reports/fill_engine_null_check.json + .md
"""
from __future__ import annotations

import json
import os
import time

import numpy as np

from .common import REPORTS, SEARCH_START, load_config
from .data import M1
from .study import Ctx, detect, evaluate

N_MIN = 300_000
VOL_MIN = 0.0008
SEED = 20261225


def synth(nmin: int, ticks: int, seed: int) -> M1:
    rng = np.random.default_rng([seed, ticks])
    p = 100.0 * np.exp(np.cumsum(rng.normal(0, VOL_MIN / np.sqrt(ticks), nmin * ticks))).reshape(nmin, ticks)
    c = p[:, -1].copy()
    o = np.concatenate(([100.0], c[:-1]))
    h = np.maximum(p.max(axis=1), o)
    l = np.minimum(p.min(axis=1), o)
    return M1("SYNTH", "spot", SEARCH_START, o, h, l, c)


def main() -> int:
    cfg = load_config()
    rows = []
    t0 = time.time()
    for ticks in (30, 240):
        m1 = synth(N_MIN, ticks, SEED)
        for tf in ("M1", "M5", "M15"):
            ctx = Ctx("BTCUSDT", tf, m1=m1)          # the symbol only picks the cost assumption; gross R does not depend on it
            for study in ("zigzag", "fib", "swing"):
                v = cfg["variants"][study]["values"][0]
                plans, _ = detect(ctx, study, v)
                r = evaluate(ctx, study, 0, plans, "TRAIN", cfg)
                rows.append({"ticks_per_minute": ticks, "tf": tf, "study": study, "value": v, "entry_type": plans[0]["etype"] if plans else None, "n": r["n"],
                             "ambiguous": r["n_ambiguous"], "gross": r["gross"], "baseline_gross": r["baseline"]["mean_gross_matched"], "diff_gross": r["diff_gross"],
                             "median_risk_atr": r["median_risk_atr"]})
                print(rows[-1], flush=True)
    # Part 2: in part 1 two swing M15 rows came out below zero. More paths, to tell a harness bias from chance.
    multi = []
    for seed in range(100, 108):
        m1 = synth(N_MIN, 30, seed)
        for tf in ("M15", "H1"):
            ctx = Ctx("BTCUSDT", tf, m1=m1)
            plans, _ = detect(ctx, "swing", 5)
            r = evaluate(ctx, "swing", 0, plans, "TRAIN", cfg)
            multi.append({"seed": seed, "tf": tf, "n": r["n"], "gross": r["gross"], "baseline_gross": r["baseline"]["mean_gross_matched"]})
            print(multi[-1], flush=True)
    pooled = {}
    for tf in ("M15", "H1"):
        x = [m for m in multi if m["tf"] == tf]
        n = sum(m["n"] for m in x)
        pooled[tf] = {"paths": len(x), "n": n, "real_gross": sum(m["n"] * m["gross"][0] for m in x) / n, "twins_gross": sum(m["n"] * m["baseline_gross"] for m in x) / n,
                      "paths_with_interval_excluding_zero": sum(1 for m in x if m["gross"][1] is not None and (m["gross"][1] > 0 or m["gross"][2] < 0))}
    # Part 3: H1 and H4, all three studies, 60 paths (10 ticks/minute, K = 1 twin: only the real plans' gross R is read here)
    cfg3 = dict(cfg)
    cfg3["baseline_k"], cfg3["bootstrap_resamples"] = 1, 10
    acc = {}
    for seed in range(200, 260):
        m1 = synth(N_MIN, 10, seed)
        for tf in ("H1", "H4"):
            ctx = Ctx("BTCUSDT", tf, m1=m1)
            for study in ("zigzag", "fib", "swing"):
                plans, _ = detect(ctx, study, cfg["variants"][study]["values"][0])
                r = evaluate(ctx, study, 0, plans, "TRAIN", cfg3)
                if r["n"]:
                    acc.setdefault(f"{tf}|{study}", []).append((r["n"], r["gross"][0]))
    part3 = {}
    for k, x in sorted(acc.items()):
        n = sum(a for a, _ in x)
        pm = np.array([g for _, g in x])
        part3[k] = {"paths": len(x), "n": int(n), "pooled_gross": float(sum(a * g for a, g in x) / n), "mean_of_path_means": float(pm.mean()),
                    "se_of_path_means": float(pm.std(ddof=1) / np.sqrt(len(pm)))}
    print(part3, flush=True)
    out = {"generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "minutes": N_MIN, "vol_per_minute": VOL_MIN, "seed": SEED,
           "wall_seconds": round(time.time() - t0, 1), "rows": rows, "swing_multi_seed": multi, "swing_multi_seed_pooled": pooled, "h1_h4_60_paths": part3}
    os.makedirs(REPORTS, exist_ok=True)
    with open(os.path.join(REPORTS, "fill_engine_null_check.json"), "w") as f:
        json.dump(out, f, indent=1)

    def ci(t):
        return "—" if t[0] is None else f"{t[0]:+.3f} [{t[1]:+.3f}, {t[2]:+.3f}]"
    L = ["# Fill-engine null check (synthetic random walk — NOT market data)\n",
         f"Generated {out['generated_utc']} by `p1/null_check.py` in {out['wall_seconds']} s. {N_MIN:,} synthetic minutes, driftless Gaussian log-returns "
         f"({VOL_MIN} per minute), built from 30 or 240 ticks per minute, seed {SEED}. Each study's first declared variant, the same detect → fill → baseline code as the real runs.\n",
         "A random walk has no edge. A gross mean R away from zero here is the fill model: the order is filled at exactly its trigger price although the path has already "
         "stepped past it (favourable for a STOP entry and for a stop-loss exit, unfavourable for a LIMIT entry and a target). The step shrinks as the path gets finer.\n",
         "| ticks / minute | tf | study | entry | n | AMBIGUOUS | gross mean R [95 %] | random twins' gross R | real − twins GROSS [95 %] |\n|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['ticks_per_minute']} | {r['tf']} | {r['study']} {r['value']} | {r['entry_type']} | {r['n']} | {r['ambiguous']} | {ci(r['gross'])} | "
                 f"{r['baseline_gross']:+.3f} | {ci(r['diff_gross'])} |")
    def row(ticks, tf, study):
        return next(r for r in rows if r["ticks_per_minute"] == ticks and r["tf"] == tf and r["study"] == study)
    s30, s240, z30, z240 = row(30, "M1", "fib"), row(240, "M1", "fib"), row(30, "M1", "zigzag"), row(240, "M1", "zigzag")
    L.append(f"\nWhat this run shows, and what it does not: STOP entry on M1 — gross {s30['gross'][0]:+.3f} at 30 ticks/minute and {s240['gross'][0]:+.3f} at 240 "
             f"(twins {s30['baseline_gross']:+.3f} and {s240['baseline_gross']:+.3f}). LIMIT entry on M1 — real plans {z30['gross'][0]:+.3f} and {z240['gross'][0]:+.3f}, "
             f"twins {z30['baseline_gross']:+.3f} and {z240['baseline_gross']:+.3f}. One path per row: it shows the SIGN of the fill-model step for each entry type; it does not measure its size.\n")
    L.append("## Part 2 — swing setups on more paths (is a below-zero row a harness bias or chance?)\n")
    L.append("On a random walk no row may differ from zero except by chance. Eight more paths (seeds 100–107, 30 ticks/minute), swing setups:\n")
    L.append("| tf | paths | trades pooled | real gross R (pooled) | twins' gross R (pooled) | paths whose own 95 % interval excluded zero |\n|---|---|---|---|---|---|")
    for tf, q in pooled.items():
        L.append(f"| {tf} | {q['paths']} | {q['n']} | {q['real_gross']:+.4f} | {q['twins_gross']:+.4f} | {q['paths_with_interval_excluding_zero']} |")
    L.append("\nA path here is about 30 UTC weeks, so its cluster-bootstrap interval rests on about 30 clusters and is rough; the pooled row is the better read.\n")
    L.append("## Part 3 — H1 and H4, every study, 60 independent paths (seeds 200–259, 10 ticks/minute)\n")
    L.append("| tf | study | paths | trades pooled | gross R pooled | mean of the 60 path means | its standard error |\n|---|---|---|---|---|---|---|")
    for k, q in part3.items():
        tf, study = k.split("|")
        L.append(f"| {tf} | {study} | {q['paths']} | {q['n']} | {q['pooled_gross']:+.4f} | {q['mean_of_path_means']:+.4f} | {q['se_of_path_means']:.4f} |")
    L.append("\nThe standard error here comes from independent paths, not from a bootstrap. A mean within about two standard errors of zero is what no bias looks like.\n")
    L.append("\nReading: the sign and size of the gross R of real plans and of their twins on REAL bars (reports, table 5.3b) must be read against this table. "
             "What the real market's own step past a trigger is, is NOT KNOWN from 1m bars; the cost model charges 5 bps slippage for it.\n")
    with open(os.path.join(REPORTS, "fill_engine_null_check.md"), "w") as f:
        f.write("\n".join(L))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
