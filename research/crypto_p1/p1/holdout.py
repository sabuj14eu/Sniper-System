"""THE ONE-SHOT FINAL HOLDOUT RUNNER.  WRITTEN IN P1, **NOT RUN IN P1**.

The FINAL HOLDOUT is 2025-09-01 .. 2026-11-30. It is read ONCE per (study, version) and never again:

  * `holdout_ledger.jsonl` is append-only (this module only ever opens it with mode "a" or "r"). One line = one read.
  * `spend()` REFUSES (HoldoutAlreadyRead) when the same study + version is already in the ledger.
  * the ledger line is written and fsync'ed BEFORE any holdout byte is downloaded or opened: a run that crashes after that
    line has still spent the holdout for that version. A new attempt needs a NEW version, i.e. a new declared method.
  * the variant judged is the one frozen by TRAIN selection in reports/<study>.json; nothing is selected on the holdout.
  * the caller must pass the exact confirmation sentence. Nothing in the harness, the tests or any script calls run_holdout.

To run it (the owner's decision, after P1 is accepted):
    python -I -m p1.holdout <study> <version> "READ THE FINAL HOLDOUT ONCE FOR <study> <version>"
"""
from __future__ import annotations

import json
import os
import sys
import time

from .common import HOLDOUT_END, REPORTS, ROOT, SYMBOLS, TFS, load_config

LEDGER = os.path.join(ROOT, "holdout_ledger.jsonl")
HOLDOUT_FIRST, HOLDOUT_LAST = (2025, 9), (2026, 11)


class HoldoutAlreadyRead(RuntimeError):
    pass


class HoldoutNotConfirmed(RuntimeError):
    pass


def ledger_entries(path: str = LEDGER) -> list[dict]:
    if not os.path.exists(path):
        return []
    with open(path, "r") as f:
        return [json.loads(line) for line in f if line.strip()]


def already_read(study: str, version: str, path: str = LEDGER) -> bool:
    return any(e.get("study") == study and e.get("version") == version for e in ledger_entries(path))


def spend(study: str, version: str, path: str = LEDGER, frozen: dict | None = None) -> dict:
    """Record the read. Refuses a second read of the same study + version. Append-only."""
    if already_read(study, version, path):
        raise HoldoutAlreadyRead(f"the FINAL HOLDOUT was already read for {study} {version}; it is never read twice — a new read needs a new version")
    entry = {"study": study, "version": version, "spent_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "frozen": frozen or {}}
    with open(path, "a") as f:
        f.write(json.dumps(entry, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())
    return entry


def confirmation_sentence(study: str, version: str) -> str:
    return f"READ THE FINAL HOLDOUT ONCE FOR {study} {version}"


def frozen_selection(study: str, reports_dir: str = REPORTS) -> dict:
    """The variant each asset x timeframe froze on TRAIN, read from the study's P1 report."""
    with open(os.path.join(reports_dir, f"{study}.json")) as f:
        rep = json.load(f)
    return {f"{c['symbol']}|{c['tf']}": {"index": c["selected_index"], "value": c["selected_value"]} for c in rep["combos"]}


def _read_holdout(study: str, version: str, frozen: dict) -> dict:      # pragma: no cover  (NOT RUN in P1)
    """Download + verify the holdout months, build a grid 2020-09 .. 2026-11, judge the frozen variant on HOLDOUT only."""
    from .common import DATA, NPY, RAW
    from .data import build_symbol, load_1m
    from .download import fetch_one, month_list
    from .stats import verdict
    from .study import Ctx, detect, evaluate

    cfg = load_config()
    raw_h = os.path.join(DATA, "raw_holdout")
    months_h = month_list(HOLDOUT_FIRST, HOLDOUT_LAST, allow_holdout=True)
    months_s = month_list()
    out = {"study": study, "version": version, "combos": []}
    for sym in SYMBOLS:
        recs = [fetch_one("spot", sym, y, m, None, raw_root=raw_h, allow_holdout=True) for (y, m) in months_h]
        bad = [r for r in recs if r["status"] != "OK"]
        if bad:
            raise RuntimeError(f"holdout file(s) did not verify: {[(r['file'], r['status']) for r in bad]} — the holdout is SPENT for this version all the same")
        paths = ([os.path.join(RAW, "spot", sym, f"{sym}-1m-{y:04d}-{m:02d}.zip") for (y, m) in months_s]
                 + [os.path.join(raw_h, "spot", sym, f"{sym}-1m-{y:04d}-{m:02d}.zip") for (y, m) in months_h])
        npy_h = os.path.join(DATA, "npy_holdout", "spot", sym)
        build_symbol("spot", sym, [], out_dir=npy_h, paths=paths, grid_end=HOLDOUT_END, allow_holdout=True)
        m1 = load_1m(sym, "spot", allow_holdout=True, npy_dir=npy_h)
        for tf in TFS:
            fz = frozen.get(f"{sym}|{tf}")
            if fz is None:
                continue
            ctx = Ctx(sym, tf, m1=m1)
            plans, _ = detect(ctx, study, fz["value"])
            res = evaluate(ctx, study, fz["index"], plans, "HOLDOUT", cfg)
            out["combos"].append({"symbol": sym, "tf": tf, "value": fz["value"], "HOLDOUT": res,
                                  "verdict": verdict(res["n"], res["gross"], res["net1"], res["net2"], res["diff1"], int(cfg["min_n_verdict"]), int(cfg["judge_n"]))})
    with open(os.path.join(REPORTS, f"{study}_{version}_HOLDOUT.json"), "w") as f:
        json.dump(out, f, indent=1)
    return out


def run_holdout(study: str, version: str, confirm: str, reader=None, ledger_path: str = LEDGER, frozen: dict | None = None) -> dict:
    """Spend the holdout for (study, version), then read it. `reader` is injectable so the LEDGER logic can be tested without data."""
    if confirm != confirmation_sentence(study, version):
        raise HoldoutNotConfirmed("the confirmation sentence does not match; nothing was read and nothing was spent")
    if already_read(study, version, ledger_path):
        raise HoldoutAlreadyRead(f"the FINAL HOLDOUT was already read for {study} {version}")
    frozen = frozen if frozen is not None else frozen_selection(study)
    spend(study, version, ledger_path, frozen)           # BEFORE any holdout byte is touched
    return (reader or _read_holdout)(study, version, frozen)


if __name__ == "__main__":                               # pragma: no cover
    if len(sys.argv) != 4:
        print(__doc__)
        sys.exit(2)
    print(json.dumps(run_holdout(sys.argv[1], sys.argv[2], sys.argv[3]), indent=1)[:4000])
