"""Study 5.9 — does the Chart Read total say anything about what followed? A MEASUREMENT (no entry, no cost, no plan).

Fixed before the first run (RUNLOG 2026-12-26, config.json `chartread_study`):
  * at every closed bar (after 500 bars of a contiguous run): net = BUY weight − SELL weight (−14 .. +14), chart-read-v1 as ported.
  * what followed: the move over the next H bars in ATR(14) units, (close[j + H] − close[j]) / ATR[j]; H = 4, 12, 48 (all
    three printed; H = 12 is the one the reading uses). The H bars must lie in the same contiguous run and the same segment.
  * excess = sign(net) x (move − the mean move of ALL bars of the same segment and regime cell): what the reading adds over
    "any bar of this regime, same direction". Bars with net = 0 give no direction and are counted only.
  * buckets, fixed: |net| 1..5 and |net| >= 6. Per condition: the same excess for the bars where that one condition is
    CONFIRMED on exactly one side.
  * intervals: 95 % cluster bootstrap by UTC week (the forward windows overlap).
  * reading, on VALIDATE, H = 12, |net| >= 6: SAYS SOMETHING = lower bound > 0, n >= 100, and its mean above the 1..5 bucket's;
    SAYS THE OPPOSITE = upper bound < 0; n < 20 = CANNOT SEPARATE; else NO INFORMATION FOUND. TRAIN is printed beside it: no
    variant is selected in this study, so TRAIN is a second sample, and both agreeing is the stronger reading.
Usage: python -m p1.chartread_study [--market spot|um] [--procs 3] -> reports/chartread[_perp].json + .md
"""
from __future__ import annotations

import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

from .bars import segments
from .chartread import CONDS, CONFIRMED, WARMUP, WEIGHTS, chart_read
from .common import REPORTS, SYMBOLS, TFS, load_config
from .stats import boot_mean_ci_cluster
from .study import MIN_SEGMENT_BARS, SEG, WEEK0, Ctx

HORIZONS = (4, 12, 48)
READ_H = 12
BUCKETS = (("1-5", 1, 5), ("6-14", 6, 14))


def reading(strong: dict, weak: dict) -> str:
    n, ci = strong["n"], strong["excess"]
    if n < 20 or ci[1] is None:
        return "CANNOT SEPARATE"
    if ci[1] > 0 and n >= 100 and weak["excess"][0] is not None and ci[0] > weak["excess"][0]:
        return "SAYS SOMETHING"
    if ci[2] < 0:
        return "SAYS THE OPPOSITE"
    return "NO INFORMATION FOUND"


def run_combo(args) -> dict:
    market, symbol, tf = args
    cfg = load_config()
    B = int(cfg["bootstrap_resamples"])
    t0 = time.time()
    ctx = Ctx(symbol, tf, market=market)
    b = ctx.bars
    n = b.n
    net = np.zeros(n, dtype=np.int8)
    valid = np.zeros(n, dtype=bool)
    cond = {k: np.zeros(n, dtype=np.int8) for k in CONDS}
    run_end = np.zeros(n, dtype=np.int64)
    for a, e in segments(b.complete, MIN_SEGMENT_BARS):
        r = chart_read(b.o[a:e], b.h[a:e], b.l[a:e], b.c[a:e])
        net[a:e] = r["buy"].astype(np.int16) - r["sell"]
        for k in CONDS:
            cond[k][a:e] = (r["status"]["BUY"][k] == CONFIRMED).astype(np.int8) - (r["status"]["SELL"][k] == CONFIRMED)
        valid[a + WARMUP:e] = True
        run_end[a:e] = e
    known_t = b.t + ctx.tf_s
    atr = ctx.atr
    valid &= np.isfinite(atr) & (atr > 0)
    cells = ctx.lab["cell"]
    weeks = (known_t - WEEK0) // 604800
    out = {"symbol": symbol, "tf": tf, "bars_scored": int(valid.sum()), "net_distribution": {str(v): int(((net == v) & valid).sum()) for v in range(-14, 15) if ((net == v) & valid).any()}}
    with np.errstate(all="ignore"):
        out["median_25bps_in_atr"] = float(np.nanmedian(25e-4 * b.c[valid] / atr[valid])) if valid.any() else None
    seedb = [int(cfg["base_seed"]), 40 + (100 if market == "um" else 0), SYMBOLS.index(symbol), TFS.index(tf)]
    idx = np.arange(n)
    for si, seg in enumerate(("TRAIN", "VALIDATE")):
        s0, s1 = SEG[seg]
        res = {}
        for hi_, H in enumerate(HORIZONS):
            j2 = np.minimum(idx + H, n - 1)
            ok = valid & (idx + H < run_end) & (known_t >= s0) & (known_t < s1) & (b.t[j2] + ctx.tf_s <= s1)
            with np.errstate(all="ignore"):
                fwd = (b.c[j2] - b.c) / atr
            dem = np.full(n, np.nan)
            for cl in np.unique(cells[ok]):
                k = ok & (cells == cl)
                dem[k] = fwd[k] - fwd[k].mean()
            row = {"bars": int(ok.sum()), "net_zero": int((ok & (net == 0)).sum()), "mean_move_all_bars": float(fwd[ok].mean()) if ok.any() else None, "buckets": {}}
            sg = np.sign(net).astype(np.float64)
            for bi, (name, lo, hi) in enumerate(BUCKETS):
                k = ok & (np.abs(net) >= lo) & (np.abs(net) <= hi)
                x = sg[k] * dem[k]
                raw = sg[k] * fwd[k]
                ci = boot_mean_ci_cluster(x, weeks[k], seedb + [si, hi_, bi], B) if k.any() else (None, None, None)
                row["buckets"][name] = {"n": int(k.sum()), "weeks": int(np.unique(weeks[k]).size), "excess": list(ci), "raw_signed_move": float(raw.mean()) if k.any() else None,
                                        "share_right_side": float((raw > 0).mean()) if k.any() else None}
            if H == READ_H:
                row["conditions"] = {}
                for ki, cname in enumerate(CONDS):
                    d = cond[cname].astype(np.float64)
                    k = ok & (d != 0)
                    ci = boot_mean_ci_cluster(d[k] * dem[k], weeks[k], seedb + [si, 9, ki], B) if k.any() else (None, None, None)
                    row["conditions"][cname] = {"n": int(k.sum()), "excess": list(ci)}
                row["reading"] = reading(row["buckets"]["6-14"], row["buckets"]["1-5"])
            res[str(H)] = row
        out[seg] = res
    out["seconds"] = round(time.time() - t0, 1)
    print(time.strftime("%H:%M:%SZ", time.gmtime()), symbol, tf, out["seconds"], "s", out["VALIDATE"][str(READ_H)]["reading"], flush=True)
    return out


def main(argv) -> int:
    market = argv[argv.index("--market") + 1] if "--market" in argv else "spot"
    procs = int(argv[argv.index("--procs") + 1]) if "--procs" in argv else 3
    name = "chartread" + ("_perp" if market == "um" else "")
    jobs = [(market, s, tf) for tf in TFS for s in SYMBOLS]
    t = time.time()
    with Pool(procs) as pool:
        combos = pool.map(run_combo, jobs, chunksize=1)
    rep = {"study": "chartread", "name": name, "version": "p1-chartread-v1", "market": "PERP" if market == "um" else "SPOT",
           "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "horizons": list(HORIZONS), "read_h": READ_H, "weights": WEIGHTS, "warmup_bars": WARMUP,
           "holdout": "FINAL HOLDOUT 2025-09..2026-11 NOT READ", "combos": combos, "wall_seconds": round(time.time() - t, 1)}
    with open(os.path.join(REPORTS, name + ".json"), "w") as f:
        json.dump(rep, f, indent=1)
    write_md(rep, os.path.join(REPORTS, name + ".md"))
    print(name, "written", rep["wall_seconds"], "s")
    return 0


def write_md(rep: dict, path: str) -> None:
    L = []
    A = L.append
    f3 = lambda x: "—" if x is None else f"{x:+.3f}"          # noqa: E731
    ci = lambda c: "—" if c[0] is None else (f"{c[0]:+.3f}" + (f" [{c[1]:+.3f}, {c[2]:+.3f}]" if c[1] is not None else ""))      # noqa: E731
    H = str(rep["read_h"])
    A(f"# Chart Read (plan 5.9): does the total say anything about what followed? — P1 offline report — {rep['market']}\n")
    A(f"Generated {rep['generated_utc']} · version `{rep['version']}` · run wall-clock {rep['wall_seconds']} s · market {rep['market']} · venue Binance · source data.binance.vision 1m klines. **{rep['holdout']}.**")
    A(f"RESEARCH — NON-EXECUTABLE. A MEASUREMENT: no entry, no cost, no plan. Every number is read from `reports/{rep['name']}.json`.\n")
    A("## 1. Suitable for crypto?\n")
    A("**As a reading: yes** (closed OHLC only; nothing in the six conditions depends on a session, a broker day or a symbol table). **As a total to act on: see the verdict.**\n")
    A("## 2. Required data source\n")
    A("Closed OHLC of the timeframe (aggregated here from 1m bars on the UTC grid; a bar with a missing minute ends a run).\n")
    A("## 3. Method\n")
    A("The Terminal's `chart-read-v1` conditions and hand-set weights, ported and compared with the Terminal's own code by a test: "
      + ", ".join(f"{k} {v}" for k, v in rep["weights"].items()) + " (14 a side). **net = BUY weight − SELL weight.** "
      f"What followed = the move over the next H bars in ATR(14) units. **excess** = sign(net) x (move − the mean move of all bars of the same segment and regime cell), so a drift "
      "that every bar of that regime shares is not counted as information. 95 % intervals: cluster bootstrap by UTC week. Scores are read after "
      f"{rep['warmup_bars']} bars of a contiguous run.\n")
    A("Two things kept exactly as the Terminal has them: (1) its \"newest BOS / CHoCH\" is the newest INTERNAL (strength 2) event whenever one exists, because of the order of its list; "
      "(2) rejection and engulfing can be CONFIRMED on both sides at once. One thing differs and is declared: the Terminal reads the 500 loaded bars, this reads the whole contiguous run.\n")
    A("**Reading rule, fixed before the run:** on VALIDATE, H = " + H + ", bucket |net| >= 6: SAYS SOMETHING = lower bound > 0 with n >= 100 and a mean above the 1..5 bucket's; "
      "SAYS THE OPPOSITE = upper bound < 0; n < 20 = CANNOT SEPARATE; otherwise NO INFORMATION FOUND.\n")
    A("## 4. Results\n")
    cnt = {}
    for c in rep["combos"]:
        r = c["VALIDATE"][H]["reading"]
        cnt[r] = cnt.get(r, 0) + 1
    A("**Selection bias disclosed:** no variant was selected; 15 combinations x 2 buckets x 3 horizons x 2 segments were computed, and the reading uses one cell per combination. "
      "With no information anywhere, a 5 % one-sided test over 15 combinations still passes about 0.4 of them by chance (and 0.4 the opposite way).\n")
    A("**Readings on VALIDATE (H = " + H + ", |net| >= 6):** " + " · ".join(f"{v} {k}" for k, v in sorted(cnt.items())) + ".\n")
    for seg in ("VALIDATE", "TRAIN"):
        A(f"### 4.{1 if seg == 'VALIDATE' else 2} {seg} ({'2023-09-01 .. 2025-08-31' if seg == 'VALIDATE' else '2020-09-01 .. 2023-08-31'}), H = {H} bars\n")
        A("| asset | tf | bars | net = 0 | \\|net\\| 1..5: n | excess ATR [95 %] | \\|net\\| >= 6: n (weeks) | excess ATR [95 %] | on the right side | reading | 25 bps in ATR (median) |\n|---|---|---|---|---|---|---|---|---|---|---|")
        for c in rep["combos"]:
            r = c[seg][H]
            w, s = r["buckets"]["1-5"], r["buckets"]["6-14"]
            A(f"| {c['symbol'][:3]} | {c['tf']} | {r['bars']} | {r['net_zero']} | {w['n']} | {ci(w['excess'])} | {s['n']} ({s['weeks']}) | {ci(s['excess'])} | "
              + ("—" if s["share_right_side"] is None else f"{100 * s['share_right_side']:.1f} %") + f" | {r['reading']} | {c['median_25bps_in_atr']:.2f} |")
        A("")
    A("### 4.3 The other horizons, VALIDATE, |net| >= 6 (printed, not used by the reading)\n")
    A("| asset | tf | H = 4: n | excess [95 %] | H = 48: n | excess [95 %] |\n|---|---|---|---|---|---|")
    for c in rep["combos"]:
        a, b = c["VALIDATE"]["4"]["buckets"]["6-14"], c["VALIDATE"]["48"]["buckets"]["6-14"]
        A(f"| {c['symbol'][:3]} | {c['tf']} | {a['n']} | {ci(a['excess'])} | {b['n']} | {ci(b['excess'])} |")
    A("")
    A("### 4.4 Each condition alone, VALIDATE, H = " + H + " (excess in ATR where the condition is CONFIRMED on exactly one side)\n")
    A("| asset | tf | " + " | ".join(CONDS) + " |\n|---|---|" + "---|" * len(CONDS))
    for c in rep["combos"]:
        cd = c["VALIDATE"][H]["conditions"]
        A(f"| {c['symbol'][:3]} | {c['tf']} | " + " | ".join(f"{ci(cd[k]['excess'])} n={cd[k]['n']}" for k in CONDS) + " |")
    A("")
    A("## 5. Known limits\n")
    A("- **No entry and no cost are in these numbers.** The last column of 4.1 says how many ATR a 25 bps round trip is on that timeframe: an excess below it could not pay for a trade even if it were real.\n"
      "- The weights are hand-set (the Terminal says so); this tests the total as it is and re-weights nothing.\n"
      "- Forward windows overlap; the weekly cluster bootstrap removes dependence inside a week only, so H4 (H = 48 bars is eight days) intervals are too narrow by an unknown amount.\n"
      "- Six conditions x fifteen combinations in 4.4: about 4 or 5 cells would differ from zero at 95 % by chance alone.\n"
      "- The Terminal's window is 500 bars; here the run is longer, so a BOS / CHoCH older than 500 bars still counts. The non-condition rows of the table (trend per timeframe, RSI, MACD, volume, zones) were not tested: they do not enter the total.\n"
      "- One venue, three assets. 2025-09 onward was not read.\n")
    A("## 6. Verdict\n")
    said = cnt.get("SAYS SOMETHING", 0)
    opp = cnt.get("SAYS THE OPPOSITE", 0)
    A(f"**{said} of {len(rep['combos'])} combinations: SAYS SOMETHING · {opp}: SAYS THE OPPOSITE · {cnt.get('NO INFORMATION FOUND', 0)}: NO INFORMATION FOUND · {cnt.get('CANNOT SEPARATE', 0)}: CANNOT SEPARATE** "
      "(VALIDATE, H = " + H + ", |net| >= 6). Plan 5.9: where the total says nothing, the conditions are shown without a total.\n")
    A(f"**{rep['holdout']}**\n")
    with open(path, "w") as fh:
        fh.write("\n".join(L))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
