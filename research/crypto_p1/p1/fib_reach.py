"""Fibonacci REACH RATES (plan 5.2: "reach rates for 0.618 / 1.272 / 2.0 / 2.618") — a MEASUREMENT beside the fib study.

Fixed before the first run (RUNLOG 2026-12-26):
  * the plans are those of the fib study, at the strength the study selected on TRAIN (read from reports/fib.json or
    fib_perp.json; nothing is selected here), recordable and not skipped, entered by the same STOP at B on 1m bars.
  * level r = C + r x (B − A), r in 0.618, 1.0, 1.272, 1.618, 2.0, 2.618. After the fill, before the stop at C, inside the
    plan's 100-bar horizon: was the level traded (high >= level for a long, low <= level for a short)?
      REACHED       in a minute before the stop minute (or any minute when the stop never came)
      SAME MINUTE   level and stop in one minute: order unknown, reported apart (the rate is given as [low, high])
      BEHIND ENTRY  the level is not beyond the fill (0.618 when C retraced more than 61.8 %): no rate for that plan
    As in the fill engine, the fill minute itself counts for neither level nor stop (entry + stop in it = AMBIGUOUS, excluded).
  * baseline: 20 random twins per plan (same segment, same regime cell, same direction, distances scaled by ATR(14)), the same
    reach test; the difference real − twin per plan, 95 % cluster bootstrap by UTC week.
  * no cost, no R, no verdict on an edge: a reach rate is a description. TRAIN and VALIDATE are shown apart.
Usage: python -m p1.fib_reach [--market spot|um] [--procs 3]  -> reports/fib_reach[_perp].json + .md
"""
from __future__ import annotations

import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

from . import fills
from .common import REPORTS, SYMBOLS, TFS, load_config
from .stats import boot_mean_ci_cluster
from .study import SEG, WEEK0, Ctx, detect, draw_baseline_bars

LEVELS = (0.618, 1.0, 1.272, 1.618, 2.0, 2.618)
FAR = 1e300
REACHED, SAME, NOT, BEHIND = 1, 2, 0, -1


def reach(m1, direction: int, entry: float, sl: float, levels, known_idx: int, hz: int, tf_min: int, inval, lim_idx: int):
    """(status, [code per level]). Only SL and EXPIRED plans carry codes."""
    far = FAR if direction > 0 else -FAR
    r = fills.simulate(m1, direction, "STOP", entry, sl, far, far, known_idx, hz, tf_min, inval, lim_idx)
    if r["status"] not in (fills.SL, fills.EXPIRED):
        return r["status"], None
    a, e = r["fill_idx"] + 1, r["exit_idx"]              # minutes after the fill minute, up to and including the exit minute
    H, L = m1.h[a:e + 1], m1.l[a:e + 1]
    stopped = r["status"] == fills.SL
    out = []
    for lv in levels:
        if (lv - r["fill"]) * direction <= 0:
            out.append(BEHIND)
            continue
        hit = np.nonzero(H >= lv)[0] if direction > 0 else np.nonzero(L <= lv)[0]
        if hit.size == 0:
            out.append(NOT)
        elif stopped and int(hit[0]) == e - a:
            out.append(SAME)
        else:
            out.append(REACHED)
    return r["status"], out


def run_combo(args) -> dict:
    market, symbol, tf, value, variant_idx = args
    cfg = load_config()
    ctx = Ctx(symbol, tf, market=market)
    m1, b = ctx.m1, ctx.bars
    plans, _ = detect(ctx, "fib", value)
    known_t = b.t + ctx.tf_s
    out = {"symbol": symbol, "tf": tf, "strength": value}
    K, B = int(cfg["baseline_k"]), int(cfg["bootstrap_resamples"])
    for si, seg in enumerate(("TRAIN", "VALIDATE")):
        s0, s1 = SEG[seg]
        lim_idx = (s1 - m1.t0) // 60
        seed = [int(cfg["base_seed"]), 20 + (100 if market == "um" else 0), SYMBOLS.index(symbol), TFS.index(tf), variant_idx, si]
        rng = np.random.default_rng(seed + [1])
        in_seg = (known_t >= s0) & (known_t < s1) & b.complete & np.isfinite(ctx.atr)
        cells = ctx.lab["cell"]
        cand = {int(cl): np.nonzero(in_seg & (cells == cl))[0] for cl in np.unique(cells[in_seg])}
        counts: dict = {}
        real, base, weeks = [], [], []
        for p in plans:
            if p["skip"] or not p["recordable"]:
                continue
            j = p["j"]
            kt = int(known_t[j])
            aj = float(ctx.atr[j])
            if not (s0 <= kt < s1) or not np.isfinite(aj) or aj <= 0:
                continue
            hz = p["horizon"] * b.tf_min
            lv = [p["c"] + r * p["leg"] for r in LEVELS]
            st, codes = reach(m1, p["dir"], p["entry"], p["sl"], lv, int(b.m1_index_of_close(j)), hz, b.tf_min, p["inval"], lim_idx)
            counts[st] = counts.get(st, 0) + 1
            if codes is None:
                continue
            # twins: reach share per level over the twins that were filled and judged
            tw = np.full((len(LEVELS), 2), 0.0)          # [reached, judged] per level
            cd = cand.get(int(cells[j]))
            if cd is not None and cd.size >= 2:
                cj = float(b.c[j])
                for rj in draw_baseline_bars(rng, cd, j, K):
                    rj = int(rj)
                    k = float(ctx.atr[rj]) / aj
                    e2 = float(b.c[rj]) + (p["entry"] - cj) * k
                    sl2 = e2 + (p["sl"] - p["entry"]) * k
                    lv2 = [e2 + (x - p["entry"]) * k for x in lv]
                    if min(e2, sl2) <= 0:
                        continue
                    st2, c2 = reach(m1, p["dir"], e2, sl2, lv2, int(b.m1_index_of_close(rj)), hz, b.tf_min, sl2, lim_idx)
                    if c2 is None:
                        continue
                    for i, c in enumerate(c2):
                        if c in (REACHED, NOT):          # SAME and BEHIND twins give no answer
                            tw[i, 0] += c == REACHED
                            tw[i, 1] += 1
            real.append(codes)
            base.append(tw)
            weeks.append((kt - WEEK0) // 604800)
        res = {"plans_judged": len(real), "status_counts": {str(k): v for k, v in counts.items()}, "levels": {}}
        if real:
            R = np.array(real)
            Bz = np.array(base)
            W = np.array(weeks, dtype=np.int64)
            for i, r in enumerate(LEVELS):
                c = R[:, i]
                elig = c != BEHIND
                n = int(elig.sum())
                row = {"n": n, "behind_entry": int((~elig).sum()), "reached": int((c == REACHED).sum()), "same_minute_as_stop": int((c == SAME).sum())}
                if n:
                    row["rate_low"] = row["reached"] / n
                    row["rate_high"] = (row["reached"] + row["same_minute_as_stop"]) / n
                    ok = elig & (c != SAME) & (Bz[:, i, 1] > 0)
                    if ok.sum() >= 20:
                        x = (c[ok] == REACHED).astype(float)
                        tb = Bz[ok, i, 0] / Bz[ok, i, 1]
                        row["n_matched"] = int(ok.sum())
                        row["rate_ci"] = list(boot_mean_ci_cluster(x, W[ok], seed + [10 + i], B))
                        row["baseline_rate"] = float(tb.mean())
                        row["diff_ci"] = list(boot_mean_ci_cluster(x - tb, W[ok], seed + [30 + i], B))
                res["levels"][str(r)] = row
        out[seg] = res
    return out


def main(argv) -> int:
    market = argv[argv.index("--market") + 1] if "--market" in argv else "spot"
    procs = int(argv[argv.index("--procs") + 1]) if "--procs" in argv else 3
    name = "fib_reach" + ("_perp" if market == "um" else "")
    src = os.path.join(REPORTS, "fib" + ("_perp" if market == "um" else "") + ".json")
    fib = json.load(open(src))
    cfg = load_config()
    values = cfg["variants"]["fib"]["values"]
    jobs = [(market, c["symbol"], c["tf"], values[c["selected_index"]], c["selected_index"]) for c in fib["combos"] if "selected_index" in c]
    t = time.time()
    with Pool(procs) as pool:
        combos = pool.map(run_combo, jobs, chunksize=1)
    rep = {"study": "fib_reach", "name": name, "version": "p1-fibreach-v1", "market": "PERP" if market == "um" else "SPOT",
           "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "levels": list(LEVELS), "strength_from": os.path.basename(src) + " generated " + fib["generated_utc"],
           "holdout": "FINAL HOLDOUT 2025-09..2026-11 NOT READ", "combos": combos, "wall_seconds": round(time.time() - t, 1)}
    with open(os.path.join(REPORTS, name + ".json"), "w") as f:
        json.dump(rep, f, indent=1)
    write_md(rep, os.path.join(REPORTS, name + ".md"))
    print(name, "written", rep["wall_seconds"], "s")
    return 0


def write_md(rep: dict, path: str) -> None:
    L = []
    A = L.append
    pc = lambda x: "—" if x is None else f"{100 * x:.1f} %"        # noqa: E731
    A(f"# Fibonacci reach rates (plan 5.2) — P1 offline report — {rep['market']}\n")
    A(f"Generated {rep['generated_utc']} · version `{rep['version']}` · market {rep['market']} · venue Binance · strength per combination taken from `{rep['strength_from']}` (selected there on TRAIN). **{rep['holdout']}.**")
    A(f"RESEARCH — NON-EXECUTABLE. A MEASUREMENT: no cost, no R, no verdict on an edge. Every number is read from `reports/{rep['name']}.json`.\n")
    A("## Method\n")
    A("The fib study's own plans (A-B-C on confirmed pivots, C strictly between A and B, STOP entry at B, stop at C, 100-bar horizon), judged on 1m bars. "
      "Level r = C + r x (B − A). **REACHED** = traded after the fill, in a minute before the stop minute (any minute when the stop never came). "
      "**same minute** = level and stop in one 1m bar: the order is unknown, so the rate is a range [reached / n, (reached + same minute) / n]. "
      "**behind entry** = the level is not beyond the fill, so there is no rate for that plan (this is most of 0.618: the entry is at B, the 1.0 extension of the retraced leg is beyond it, 0.618 is beyond it only when C retraced less than 61.8 %). "
      "**baseline** = 20 random twins per plan in the same segment and regime cell, same direction, every distance scaled by ATR(14); **real − baseline** with a 95 % cluster bootstrap by UTC week.\n")
    for seg in ("TRAIN", "VALIDATE"):
        A(f"## {seg} ({'2020-09-01 .. 2023-08-31' if seg == 'TRAIN' else '2023-09-01 .. 2025-08-31'})\n")
        A("| asset | tf | strength | level | n | behind entry | reached | same minute | rate [low, high] | rate 95 % (matched) | baseline | real − baseline [95 %] |\n|---|---|---|---|---|---|---|---|---|---|---|---|")
        for c in rep["combos"]:
            for r in rep["levels"]:
                x = c[seg]["levels"].get(str(r))
                if not x:
                    continue
                if not x["n"]:
                    A(f"| {c['symbol'][:3]} | {c['tf']} | {c['strength']} | {r} | 0 | {x['behind_entry']} | | | | | | |")
                    continue
                ci = x.get("rate_ci")
                d = x.get("diff_ci")
                few = " (n<20: luck)" if x["n"] < 20 else " (THIN)" if x["n"] < 100 else ""
                A(f"| {c['symbol'][:3]} | {c['tf']} | {c['strength']} | {r} | {x['n']}{few} | {x['behind_entry']} | {x['reached']} | {x['same_minute_as_stop']} | [{pc(x['rate_low'])}, {pc(x['rate_high'])}] | "
                  + (f"{pc(ci[0])} [{pc(ci[1])}, {pc(ci[2])}]" if ci else "—") + f" | {pc(x.get('baseline_rate'))} | "
                  + (f"{100 * d[0]:+.1f} [{100 * d[1]:+.1f}, {100 * d[2]:+.1f}] pts" if d else "—") + " |")
        A("")
    A("## Known limits\n")
    A("- A reach rate is not a result in R: a level reached 30 % of the time can pay or lose depending on the stop distance, which differs per plan. The fib study's own report holds the R results.\n"
      "- The strength was selected by the fib study on TRAIN, so the TRAIN table here is in-sample; read VALIDATE.\n"
      "- Six levels x fifteen combinations x two segments: about 9 of 180 rows would differ from their baseline at 95 % by chance alone.\n"
      "- The twin keeps direction, distances in ATR and the regime cell; it does NOT keep the hour of day or the A-B-C shape.\n"
      "- 2025-09 onward was not read.\n")
    A(f"**{rep['holdout']}**\n")
    with open(path, "w") as fh:
        fh.write("\n".join(L))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
