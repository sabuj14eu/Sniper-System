"""P1c — replication of the frozen P1 study versions on twelve more SPOT assets, H1 and H4 only (P1C_PROTOCOL.md).

  python -m p1.p1c build                       verify the receipt, build the 1m grids of the assets whose archive is complete
  python -m p1.p1c run [--procs N] [--studies a,b] [--assets A,B]
                                               per asset x timeframe: run_combo UNCHANGED (variant chosen on TRAIN per asset)
  python -m p1.p1c pool                        the pooled reading and reports/p1c_summary.{json,md}

SEARCH period only: the downloader's month list ends at 2025-08 and the loader refuses a grid that reaches 2025-09.
The study code, the fills, the costs, the baseline, the bootstrap and the verdict rule are the P1 ones. The only assumption
added is the spread of the new symbols (declared in the protocol before any result). BTC / ETH / SOL are not run here and
cannot be pooled.
"""
from __future__ import annotations

import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

from .common import NPY, P1C_SYMBOLS, RAW, REPORTS, ROOT, TFS, load_config
from .detectors2 import STUDY_TFS
from .pooled import NEED, check_pool, pool
from .run_study import VERSIONS
from .study import STUDY_IDX, run_combo

PROTOCOL = "P1C_PROTOCOL.md"
P1C_TFS = ("H1", "H4")
STUDIES = ("zigzag", "fib", "swing", "forecast", "wolfe", "elliott", "trend_pullback", "asia_sweep", "break_retest", "smc_ob_v1", "smc_ob_v2", "range_revert_v2")
SPREAD_BPS = {s: 2 for s in P1C_SYMBOLS}          # ASSUMPTION declared in the protocol: the value P1 uses for SOLUSDT
RESULTS = os.path.join(ROOT, "results", "p1c")
BUILD = os.path.join(NPY, "spot", "build_p1c.json")
VERIFY = os.path.join(RAW, "spot", "verify_p1c.json")


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def protocol_stamp() -> str:
    with open(os.path.join(ROOT, PROTOCOL)) as f:
        for line in f:
            if line.startswith("**Written "):
                return line.split()[1]
    raise RuntimeError("the protocol has no time stamp")


def p1c_config() -> dict:
    cfg = load_config()
    clash = set(cfg["spread_bps"]) & set(SPREAD_BPS)
    if clash:
        raise RuntimeError(f"spread already declared for {sorted(clash)}")
    return {**cfg, "spread_bps": {**cfg["spread_bps"], **SPREAD_BPS}}


def study_tfs(study: str) -> list[str]:
    return [tf for tf in P1C_TFS if tf in STUDY_TFS.get(study, TFS)]


def cells() -> list[tuple[str, str]]:
    return [(s, tf) for s in STUDIES for tf in study_tfs(s)]


def complete_assets(verify: dict, months: list[str]) -> tuple[list[str], dict]:
    """An asset is kept only when EVERY month of the search period is there and matched its checksum. Others are dropped, named."""
    by = {}
    for r in verify["files"]:
        by.setdefault(r["symbol"], {})[r["month"]] = r["status"]
    kept, dropped = [], {}
    for s in P1C_SYMBOLS:
        got = by.get(s, {})
        bad = [m for m in months if got.get(m) != "OK"]
        if bad:
            dropped[s] = f"{len(bad)} of {len(months)} monthly files missing or not matching their checksum (first: {bad[0]} {got.get(bad[0], 'NOT IN THE RECEIPT')})"
        else:
            kept.append(s)
    return kept, dropped


def built_assets() -> list[str]:
    with open(BUILD) as f:
        b = json.load(f)
    return [s for s in P1C_SYMBOLS if s in b["built"]]


def cmd_build() -> int:
    from .data import build_symbol
    from .download import month_list
    with open(VERIFY) as f:
        ver = json.load(f)
    ml = month_list()
    kept, dropped = complete_assets(ver, [f"{y:04d}-{m:02d}" for (y, m) in ml])
    out = {"generated_utc": now(), "protocol": protocol_stamp(), "receipt": os.path.relpath(VERIFY, ROOT), "receipt_generated_utc": ver["generated_utc"],
           "declared": list(P1C_SYMBOLS), "dropped": dropped, "built": {}}
    for s in kept:
        t0 = time.time()
        facts = build_symbol("spot", s, ml)
        print(s, "bars", facts["bars"], "missing", facts["missing_between_first_and_last"], "holes", len(facts["holes"]), "before first bar", facts["minutes_before_first_bar"],
              f"{time.time() - t0:.0f}s", flush=True)
        out["built"][s] = facts
    for s, why in dropped.items():
        print("DROPPED", s, why, flush=True)
    with open(BUILD, "w") as f:
        json.dump(out, f, indent=1)
    return 0


def _job(args):
    study, sym, tf = args
    d = os.path.join(RESULTS, study)
    keep = os.path.join(d, f"combo_{sym}_{tf}.json")
    if os.path.exists(keep):                      # a finished combination is not run twice (same code, same seed, same data)
        with open(keep) as f:
            return json.load(f)
    try:
        r = run_combo(study, sym, tf, p1c_config(), raw_dir=d, market="spot")
    except Exception as exc:                      # a failed combination is reported as failed, never silently dropped
        import traceback
        return {"study": study, "symbol": sym, "tf": tf, "error": f"{type(exc).__name__}: {exc}", "traceback": traceback.format_exc()[-2000:]}
    os.makedirs(d, exist_ok=True)
    with open(keep + ".part", "w") as f:
        json.dump(r, f)
    os.replace(keep + ".part", keep)
    return r


def f3(x, nd=3):
    return "—" if x is None else f"{x:+.{nd}f}"


def ci(t, nd=3):
    if not t or t[0] is None:
        return "—"
    return f"{t[0]:+.{nd}f}" + (f" ({t[1]:+.{nd}f} .. {t[2]:+.{nd}f})" if t[1] is not None else " (no interval)")


def write_study_md(rep: dict, path: str) -> None:
    L = [f"# P1c — {rep['study']} on the replication assets, per asset x timeframe (reading a)\n",
         f"Generated {rep['generated_utc']} · study version `{rep['version']}` (code unchanged) · protocol `{PROTOCOL}` written {rep['protocol']} · market SPOT · venue Binance · "
         "source data.binance.vision 1m klines.",
         f"TRAIN {rep['train']} · VALIDATE {rep['validate']}. **{rep['holdout']}.**",
         f"RESEARCH — NON-EXECUTABLE. PROVISIONAL. Every number below was read from `reports/{rep['name']}.json`.\n",
         f"Assets run, in the declared order: {', '.join(rep['symbols'])}. Timeframes: {', '.join(rep['timeframes'])}. "
         f"Variant family `{rep['config']['variants'][rep['study']]['param']}` = {rep['config']['variants'][rep['study']]['values']}, chosen per asset on TRAIN only.",
         f"Costs: maker {rep['config']['maker_fee_bps']} bps, taker {rep['config']['taker_fee_bps']} bps, slippage {rep['config']['slippage_bps_round_trip']} bps a round trip, "
         "spread 2 bps (an ASSUMPTION, declared in the protocol; not measured). Intervals: 95 % cluster bootstrap, cluster = UTC week of the setup.\n",
         "| asset | tf | chosen | n | gross R | net R x1 (95 %) | net R x2 | real − random, net x1 (95 %) | median cost R | verdict | look-ahead check: plans compared / differ |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    verd = {}
    for c in rep["combos"]:
        if c.get("error"):
            L.append(f"| {c['symbol']} | {c['tf']} | FAILED TO RUN: {c['error'][:120]} | | | | | | | | |")
            continue
        v = c["VALIDATE"]
        vd = c["verdict"]["verdict"] + (" · THIN (n < 100)" if c["verdict"].get("thin") else "")
        verd[c["verdict"]["verdict"]] = verd.get(c["verdict"]["verdict"], 0) + 1
        pc = c.get("prefix_check_real_bars") or {}
        L.append(f"| {c['symbol']} | {c['tf']} | {c['selected_value']} | {v['n']} | {f3(v['gross'][0])} | {ci(v['net1'])} | {f3(v['net2'][0])} | {ci(v['diff1'])} | "
                 f"{'—' if v.get('median_cost_r1') is None else format(v['median_cost_r1'], '.3f')} | {vd} | {pc.get('plans_compared', '—')} / {pc.get('plans_differ', '—')} |")
    L.append("")
    L.append("Verdict counts: " + (", ".join(f"{k}: {n}" for k, n in sorted(verd.items())) or "none") + f". Combinations: {len(rep['combos'])}, "
             f"failed to run: {sum(1 for c in rep['combos'] if c.get('error'))}.")
    L.append("These twelve assets are not twelve independent samples (crypto pairs move together) and they are survivors of 2020–2025; the pooled reading "
             "with the week-across-assets cluster is in `reports/p1c_summary.md`.")
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")


def cmd_run(argv) -> int:
    procs = int(argv[argv.index("--procs") + 1]) if "--procs" in argv else 3
    studies = argv[argv.index("--studies") + 1].split(",") if "--studies" in argv else list(STUDIES)
    assets = built_assets()
    if "--assets" in argv:
        want = argv[argv.index("--assets") + 1].split(",")
        assets = [s for s in assets if s in want]
    check_pool(assets)
    cfg = p1c_config()
    rc = 0
    for study in studies:
        tfs = study_tfs(study)
        jobs = [(study, s, tf) for s in assets for tf in tfs]
        t0, started = time.time(), now()
        res = []
        with Pool(procs) as pl:
            for r in pl.imap_unordered(_job, jobs):
                print(time.strftime("%H:%M:%SZ", time.gmtime()), study, r["symbol"], r["tf"], r.get("error") or f"{r['seconds']}s n={r['VALIDATE']['n']} verdict={r['verdict']['verdict']}", flush=True)
                res.append(r)
        res.sort(key=lambda r: (P1C_SYMBOLS.index(r["symbol"]), TFS.index(r["tf"])))
        name = "p1c_" + study
        rep = {"study": study, "version": VERSIONS.get(study, "p1-v1"), "market": "SPOT", "name": name, "p1c": True, "protocol": protocol_stamp(), "generated_utc": now(),
               "started_utc": started, "wall_seconds": round(time.time() - t0, 1), "config": cfg, "timeframes": tfs, "symbols": assets,
               "search_period": "2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC", "train": "2020-09-01 .. 2023-08-31", "validate": "2023-09-01 .. 2025-08-31",
               "holdout": "FINAL HOLDOUT 2025-09..2026-11 NOT READ", "combos": res}
        os.makedirs(REPORTS, exist_ok=True)
        with open(os.path.join(REPORTS, name + ".json"), "w") as f:
            json.dump(rep, f, indent=1)
        write_study_md(rep, os.path.join(REPORTS, name + ".md"))
        errs = [r for r in res if r.get("error")]
        print(f"{study}: {len(res)} combos, {len(errs)} failed, {rep['wall_seconds']}s", flush=True)
        rc |= 1 if errs else 0
    return rc


def load_trades(study: str, combo: dict) -> dict:
    p = os.path.join(RESULTS, study, f"{study}_{combo['symbol']}_{combo['tf']}_v{combo['selected_index']}_VALIDATE.npz")
    with np.load(p, allow_pickle=False) as z:
        t = {k: z[k] for k in NEED}
    if len(t["gross"]) != combo["VALIDATE"]["n"]:
        raise RuntimeError(f"{p}: {len(t['gross'])} trades on disk, the report says {combo['VALIDATE']['n']}")
    return t


def cmd_pool() -> int:
    cfg = p1c_config()
    with open(BUILD) as f:
        build = json.load(f)
    rows, per_asset_verdicts, failed, missing = [], {}, [], []
    assets_seen = None
    for study in STUDIES:
        path = os.path.join(REPORTS, f"p1c_{study}.json")
        if not os.path.exists(path):
            missing.append(study)
            continue
        with open(path) as f:
            rep = json.load(f)
        assets_seen = rep["symbols"] if assets_seen is None else assets_seen
        if rep["symbols"] != assets_seen:
            raise RuntimeError(f"{study} ran on other assets than the studies before it: no pooled table across different asset lists")
        for tf in rep["timeframes"]:
            combos = [c for c in rep["combos"] if c["tf"] == tf]
            failed += [f"{study} {c['symbol']} {tf}: {c['error'][:160]}" for c in combos if c.get("error")]
            ok = [c for c in combos if not c.get("error")]
            for c in ok:
                per_asset_verdicts[c["verdict"]["verdict"]] = per_asset_verdicts.get(c["verdict"]["verdict"], 0) + 1
            pl = pool({c["symbol"]: load_trades(study, c) for c in ok}, STUDY_IDX[study], tf, cfg)
            if pl["n"] != sum(c["VALIDATE"]["n"] for c in ok):
                raise RuntimeError("pooled n differs from the sum of the per-asset n")
            rows.append({"study": study, "version": rep["version"], "tf": tf, "assets_failed": [c["symbol"] for c in combos if c.get("error")],
                         "selected": {c["symbol"]: c["selected_value"] for c in ok}, **pl})
    n_cells = len(rows)
    out = {"name": "p1c_summary", "generated_utc": now(), "protocol": PROTOCOL, "protocol_written_utc": protocol_stamp(),
           "market": "SPOT", "venue": "Binance", "source": "data.binance.vision spot 1m klines",
           "train": "2020-09-01 .. 2023-08-31", "validate": "2023-09-01 .. 2025-08-31", "holdout": "FINAL HOLDOUT 2025-09..2026-11 NOT READ",
           "declared_assets": list(P1C_SYMBOLS), "dropped": build["dropped"], "assets_run": assets_seen or [], "studies_declared": list(STUDIES),
           "studies_not_run": missing, "combinations_failed": failed, "timeframes": list(P1C_TFS),
           "costs": {k: cfg[k] for k in ("maker_fee_bps", "taker_fee_bps", "slippage_bps_round_trip", "cost_multipliers")}, "spread_bps_assumed": SPREAD_BPS,
           "pooled_cells_read": n_cells, "expected_false_positives_at_95pct": round(n_cells * 0.025, 2),
           "per_asset_verdict_counts": per_asset_verdicts, "per_asset_combinations": sum(per_asset_verdicts.values()),
           "candidates_for_holdout": [f"{r['study']} {r['tf']}" for r in rows if r["candidate_for_holdout"]], "cells": rows}
    with open(os.path.join(REPORTS, "p1c_summary.json"), "w") as f:
        json.dump(out, f, indent=1)
    write_summary_md(out, os.path.join(REPORTS, "p1c_summary.md"))
    print(f"pooled cells {n_cells}; candidates {out['candidates_for_holdout'] or 'NONE'}; per-asset verdicts {per_asset_verdicts}; failed {len(failed)}; studies not run {missing}")
    return 0


def write_summary_md(s: dict, path: str) -> None:
    na = len(s["assets_run"])
    L = ["# P1c — the frozen P1 studies on more assets, H1 and H4: summary and POOLED reading\n",
         f"Generated {s['generated_utc']} · protocol `{s['protocol']}` written {s['protocol_written_utc']} (before any P1c file was downloaded) · market {s['market']} · "
         f"venue {s['venue']} · source {s['source']}.",
         f"TRAIN {s['train']} · VALIDATE {s['validate']}. **{s['holdout']}.**",
         "RESEARCH — NON-EXECUTABLE. PROVISIONAL (VALIDATE only). Every number below was read from `reports/p1c_summary.json`.\n",
         "## 1. What ran\n",
         f"- Declared assets ({len(s['declared_assets'])}): {', '.join(s['declared_assets'])}.",
         f"- **Run ({na}):** {', '.join(s['assets_run']) or 'NONE'}.",
         "- Dropped: " + ("; ".join(f"{k} — {v}" for k, v in s["dropped"].items()) or "none") + ".",
         "- Studies not run: " + (", ".join(s["studies_not_run"]) or "none") + ". Combinations that failed to run: " + (str(len(s["combinations_failed"])) if s["combinations_failed"] else "none") + ".",
         f"- Costs: maker {s['costs']['maker_fee_bps']} bps, taker {s['costs']['taker_fee_bps']} bps, slippage {s['costs']['slippage_bps_round_trip']} bps a round trip; "
         "spread 2 bps for every asset here — an ASSUMPTION declared in the protocol, not measured. The owner's real fee tier is NOT KNOWN.",
         "- The study code, the variant families, the fills, the random baseline, the bootstrap and the verdict rule are P1's, unchanged. A variant is chosen per asset on TRAIN only.\n",
         "## 2. POOLED per study x timeframe (reading b)\n",
         "One sample per cell: every resolved VALIDATE trade of every asset run. **BTC / ETH / SOL are not in it** (the hypothesis came from them). "
         "Interval: 95 % cluster bootstrap, **cluster = the UTC week across all assets** (all trades of all assets in one week are resampled together). "
         "The verdict is P1's rule on the pooled numbers. `assets +` = assets whose own net mean R is above zero, of those with a trade: a sign count, no verdict comes from it.\n",
         "| study | tf | n | weeks | gross R | net R x1 (95 %) | net R x2 | real − random, net x1 (95 %) | verdict | assets + |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for r in s["cells"]:
        vd = r["verdict"]["verdict"] + (" · THIN (n < 100)" if r["verdict"].get("thin") else "")
        L.append(f"| {r['study']} | {r['tf']} | {r['n']} | {r['n_weeks']} | {ci(r['gross'])} | {ci(r['net1'])} | {f3(r['net2'][0])} | {ci(r['diff1'])} | {vd} | "
                 f"{r['assets_net1_positive']} of {r['assets_with_a_trade']} |")
    L += ["",
          f"**Pooled cells read: {s['pooled_cells_read']}.** With nothing there, a 95 % interval lies wholly above zero by chance in about 1 cell of 40 "
          f"(here about {s['expected_false_positives_at_95pct']} cells); the verdict rule asks for more than one interval, but the cells are not independent of each other either.",
          "**CANDIDATES for the one-time holdout read: " + (", ".join(s["candidates_for_holdout"]) if s["candidates_for_holdout"] else "NONE")
          + ".** A candidate is not a strategy: nothing is activated, nothing reaches the platform, and the holdout is read once, on Shyam's word.\n",
          "## 3. Per asset x timeframe (reading a)\n",
          f"{s['per_asset_combinations']} combinations: " + (", ".join(f"{k}: {n}" for k, n in sorted(s["per_asset_verdict_counts"].items())) or "none")
          + ". The tables are in `reports/p1c_<study>.md`.\n",
          "## 4. Limits, declared before the run\n",
          "- **Survivorship:** these assets are pairs that lived from 2020 to 2025 and stayed liquid; dead and delisted pairs are not in the sample.",
          "- **Correlation:** the assets are not independent samples; the week-across-assets cluster is the correction, and the number that carries the evidence is `weeks`, not `n`.",
          "- **The question was chosen after seeing P1's VALIDATE on BTC / ETH / SOL** (H1 and H4 because of the cost in R). These assets' VALIDATE is new by asset, not by time.",
          "- H4 dependence longer than a week makes an H4 interval somewhat too narrow (as in P1).",
          "- The harness is the P1 code, reviewed by the window that wrote it and by nobody else."]
    if s["combinations_failed"]:
        L += ["", "## 5. Combinations that failed to run\n"] + [f"- {x}" for x in s["combinations_failed"]]
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")


def main(argv) -> int:
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "build":
        return cmd_build()
    if cmd == "run":
        return cmd_run(argv)
    if cmd == "pool":
        return cmd_pool()
    raise SystemExit("usage: python -m p1.p1c build | run [--procs N] [--studies a,b] [--assets A,B] | pool")


if __name__ == "__main__":
    sys.exit(main(sys.argv))
