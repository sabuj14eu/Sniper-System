"""Run one study over every asset x timeframe (SEARCH period only) and write reports/<study>.json + .md.
Usage: python -m p1.run_study <study> [--tfs M5,M15,H1,H4] [--procs 4] [--market spot|um]   (from research/crypto_p1)
"""
from __future__ import annotations

import json
import os
import sys
import time
from multiprocessing import Pool

from .common import REPORTS, ROOT, SYMBOLS, TFS, load_config
from .report import write_report
from .study import run_combo

RAW_TRADES = os.path.join(ROOT, "results")
# a study version names its METHOD. zigzag / fib / swing on SPOT stay p1-v1 (the diagnostics added on 2026-12-26 changed no
# pre-existing field). The perpetual pass is its own version: other prices, other fees, funding.
VERSIONS = {"wolfe": "p1-wolfe-v1", "wolfe_perp": "p1-wolfe-perp-v1", "elliott": "p1-elliott-v1", "elliott_perp": "p1-elliott-perp-v1",
            **{k: "p1-strat-v1" for k in ("trend_pullback", "asia_sweep", "break_retest", "smc_ob_v1", "smc_ob_v2", "range_revert_v2")},
            **{k + "_perp": "p1-strat-perp-v1" for k in ("trend_pullback", "asia_sweep", "break_retest", "smc_ob_v1", "smc_ob_v2", "range_revert_v2")},
            "zigzag_perp": "p1-perp-v1", "fib_perp": "p1-perp-v1", "swing_perp": "p1-perp-v1", "forecast": "p1-forecast-v1", "forecast_perp": "p1-forecast-perp-v1"}


def _job(args):
    study, sym, tf, market = args
    cfg = load_config()
    try:
        return run_combo(study, sym, tf, cfg, raw_dir=os.path.join(RAW_TRADES, study + ("_perp" if market == "um" else "")), market=market)
    except Exception as exc:                      # a failed combo is reported as failed, never silently dropped
        import traceback
        return {"study": study, "symbol": sym, "tf": tf, "error": f"{type(exc).__name__}: {exc}", "traceback": traceback.format_exc()[-2000:]}


def main(argv) -> int:
    study = argv[1]
    from .detectors2 import STUDY_TFS
    tfs = argv[argv.index("--tfs") + 1].split(",") if "--tfs" in argv else list(STUDY_TFS.get(study, TFS))      # a strategy runs on the Terminal's own timeframes
    procs = int(argv[argv.index("--procs") + 1]) if "--procs" in argv else 4
    cfg = load_config()
    market = argv[argv.index("--market") + 1] if "--market" in argv else "spot"
    if market not in ("spot", "um"):
        raise SystemExit("--market spot|um")
    name = study + ("_perp" if market == "um" else "")
    jobs = sorted(((study, s, tf, market) for tf in tfs for s in SYMBOLS), key=lambda j: TFS.index(j[2]))      # M1 first: the longest jobs start at once
    t0 = time.time()
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with Pool(procs) as pool:
        res = []
        for r in pool.imap_unordered(_job, jobs):
            print(time.strftime("%H:%M:%SZ", time.gmtime()), r["symbol"], r["tf"], r.get("error") or f"{r['seconds']}s verdict={r['verdict']['verdict']}", flush=True)
            res.append(r)
    res.sort(key=lambda r: (SYMBOLS.index(r["symbol"]), TFS.index(r["tf"])))
    rep = {"study": study, "version": VERSIONS.get(name, "p1-v1"), "market": "PERP" if market == "um" else "SPOT", "name": name, "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "started_utc": started,
           "wall_seconds": round(time.time() - t0, 1), "config": cfg, "timeframes": tfs, "symbols": list(SYMBOLS),
           "search_period": "2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC", "train": "2020-09-01 .. 2023-08-31", "validate": "2023-09-01 .. 2025-08-31",
           "holdout": "FINAL HOLDOUT 2025-09..2026-11 NOT READ", "combos": res}
    os.makedirs(REPORTS, exist_ok=True)
    with open(os.path.join(REPORTS, f"{name}.json"), "w") as f:
        json.dump(rep, f, indent=1)
    write_report(rep, os.path.join(REPORTS, f"{name}.md"))
    errs = [r for r in res if r.get("error")]
    print(f"{study}: {len(res)} combos, {len(errs)} failed, {rep['wall_seconds']}s")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
