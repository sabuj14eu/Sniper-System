"""The run: dataset → splits → B0 and the requested variants → cells with uncertainty → Holm across the
registry → verdicts → one `sh_research_runs` row per variant. The holdout is computed only on an explicit
spend, and only for a variant whose recorded validation verdict is CANDIDATE; the spend is a UNIQUE row."""
from __future__ import annotations

import hashlib
import os
import subprocess
from datetime import date, datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from stockhunter.clock import ET, aware
from stockhunter.config import load_thresholds
from stockhunter.models import ShResearchHoldoutSpend, ShResearchRun
from stockhunter.research import RULE
from stockhunter.research.costs import pass_by_name
from stockhunter.research.groups import Row, diagnostics, evaluate
from stockhunter.research.ledger import data_fingerprint, load_records, populations, session_dates, split_sessions
from stockhunter.research.registry import ROOT, find_variant
from stockhunter.research.stats import cell, holm, verdict

DIRECTIONS = ("ALL", "BUY", "SELL")


def git_commit() -> str:
    env = os.environ.get("BB_GIT_COMMIT")
    if env:
        return env
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=5)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    except Exception:  # noqa: BLE001 — the container has no .git; the version then names the code
        pass
    from app.version import VERSION

    return f"unknown-in-container (app version {VERSION})"


def experiment_id(variant_id: str, regime: str, cost_pass: str, population: str = "resolved") -> str:
    return f"{variant_id}|{regime}|{cost_pass}|{population}"


def _slice_cells(rows: list[Row], dates: set[date], cfg: dict) -> dict:
    """Cells per direction for the rows whose session is in the slice; the resolved population only."""
    out = {}
    in_slice = [r for r in rows if r.rec.session_date in dates]
    for d in DIRECTIONS:
        rs = [r for r in in_slice if (d == "ALL" or r.rec.direction == d)]
        kept = [r for r in rs if r.kept]
        res = [r for r in kept if r.sim is not None and r.sim.resolved and r.net_r is not None]
        c = cell([r.net_r for r in res], [r.rec.session_date for r in res], cfg, [r.sim.exit_kind for r in res])
        c.update({"signals": len(rs), "kept": len(kept), "kept_pct": round(len(kept) / len(rs) * 100, 1) if rs else None,
                  "filled": sum(1 for r in kept if r.sim is not None and r.sim.entered),
                  "unfilled": sum(1 for r in kept if r.sim is not None and not r.sim.entered and r.sim.exit_kind != "WAITING"),
                  "ambiguous": sum(1 for r in kept if r.sim is not None and r.sim.exit_kind == "AMBIGUOUS"),
                  "open": sum(1 for r in kept if r.sim is not None and r.sim.exit_kind in ("OPEN", "WAITING"))})
        out[d] = c
    return out


def run(db: Session, reg: dict, variant_ids: list[str], cost_pass_name: str, as_of: datetime, d_from: date | None = None,
        regime: str = "L", spend_holdout: bool = False, note: str = "") -> dict:
    if regime == "H":
        from stockhunter.research.daily import run_h

        bad = [v for v in variant_ids if not (find_variant(reg, v)[0] == "D" and find_variant(reg, v)[1].get("use") == "standalone")]
        if bad or not variant_ids:
            raise NotImplementedError(f"regime H runs the Group D STANDALONE daily plans only (5.259); not runnable here: {bad or 'no variant'} "
                                      "— Groups A and C need the intraday replay over history, not built")
        return run_h(db, reg, variant_ids, cost_pass_name, d_from=d_from, d_to=aware(as_of).astimezone(ET).date(),
                     spend_holdout=spend_holdout, note=note)
    if regime != "L":
        raise NotImplementedError(f"regime {regime!r} is not a regime (L or H)")
    as_of = aware(as_of)
    cfg = reg.get("verdict") or {}
    cost_pass = pass_by_name(reg, cost_pass_name)
    d_to = as_of.astimezone(ET).date()
    records = load_records(db, d_from or date(2026, 10, 20), d_to, as_of)
    dates = session_dates(records)
    splits = split_sessions(dates, reg.get("splits") or {})
    sets = {k: set(splits[k]) for k in ("train", "validation", "holdout")}
    fp = data_fingerprint(db)
    commit = git_commit()
    cfg_version = load_thresholds()["version"]
    stamp = datetime.now(timezone.utc)
    run_id = f"rs-{stamp:%Y%m%d-%H%M%S}-{hashlib.sha1((reg['hash'] + cost_pass_name + ','.join(variant_ids)).encode()).hexdigest()[:6]}"

    b0_rows = evaluate(records, None, None, cost_pass, reg, db)
    b0 = {k: _slice_cells(b0_rows, sets[k], cfg) for k in ("train", "validation")}
    result = {"rule": RULE, "run_id": run_id, "regime": regime, "cost_pass": cost_pass_name, "as_of": as_of.isoformat(),
              "git_commit": commit, "config_version": cfg_version, "registry_hash": reg["hash"], "registry_total": 40,
              "data_fingerprint": fp, "splits": splits["boundaries"], "sessions": splits["sessions"], "embargo_sessions": splits["embargo_sessions"],
              "populations": populations(records), "B0": b0, "diagnostics": diagnostics([r for r in b0_rows if r.rec.session_date in sets["train"] | sets["validation"]], cfg),
              "variants": {}, "holdout_spent": []}

    pvals: dict[str, float | None] = {}
    per_variant: dict[str, dict] = {}
    for vid in variant_ids:
        group, spec = find_variant(reg, vid)
        rows = evaluate(records, group, spec, cost_pass, reg, db)
        cells = {k: _slice_cells(rows, sets[k], cfg) for k in ("train", "validation")}
        per_variant[vid] = {"group": group, "spec": spec, "cells": cells, "rows": rows,
                            "why_not": _why_not_counts(rows)}
        for d in DIRECTIONS:
            pvals[f"{vid}|{d}"] = cells["validation"][d].get("p_one_sided")
    adj = holm(pvals, m_total=40 * len(DIRECTIONS))

    for vid, v in per_variant.items():
        cells = v["cells"]
        deltas = {k: {d: _delta(cells[k][d], b0[k][d]) for d in DIRECTIONS} for k in ("train", "validation")}
        verdicts = {d: verdict(cells["train"][d], cells["validation"][d], b0["validation"][d], adj.get(f"{vid}|{d}"), cfg) for d in DIRECTIONS}
        entry = {"group": v["group"], "spec": v["spec"], "cells": cells, "delta_vs_B0": deltas,
                 "holm_adjusted_p": {d: adj.get(f"{vid}|{d}") for d in DIRECTIONS},
                 "verdict": {d: {"word": verdicts[d][0], "why": verdicts[d][1]} for d in DIRECTIONS},
                 "excluded_by_reason": v["why_not"], "experiment_id": experiment_id(vid, regime, cost_pass_name)}
        if spend_holdout:
            entry["holdout"] = _spend(db, reg, vid, entry, v["rows"], sets["holdout"], b0_rows, cfg, run_id, verdicts["ALL"][0])
            if entry["holdout"].get("spent"):
                result["holdout_spent"].append(vid)
        result["variants"][vid] = entry
        db.add(ShResearchRun(run_id=f"{run_id}-{vid}", experiment_id=entry["experiment_id"], group=v["group"], variant=vid, regime=regime,
                             population="resolved", cost_pass=cost_pass_name, git_commit=commit, config_version=cfg_version,
                             registry_hash=reg["hash"], data_fingerprint=fp, splits=splits["boundaries"], status="COMPLETE",
                             result={k: entry[k] for k in ("cells", "delta_vs_B0", "holm_adjusted_p", "verdict", "excluded_by_reason", "holdout") if k in entry},
                             note=note[:240], written_at=stamp))
    if not variant_ids:
        db.add(ShResearchRun(run_id=f"{run_id}-B0", experiment_id=experiment_id("B0", regime, cost_pass_name), group="B0", variant="B0", regime=regime,
                             population="resolved", cost_pass=cost_pass_name, git_commit=commit, config_version=cfg_version,
                             registry_hash=reg["hash"], data_fingerprint=fp, splits=splits["boundaries"], status="COMPLETE",
                             result={"B0": b0, "diagnostics": result["diagnostics"], "populations": result["populations"]}, note=note[:240], written_at=stamp))
    db.commit()
    for v in result["variants"].values():
        v.pop("rows", None)
    return result


def _why_not_counts(rows: list[Row]) -> dict:
    out: dict[str, int] = {}
    for r in rows:
        if not r.kept:
            why = r.why_not or "?"
            # 5.193: the cost-floor sentence carries the row's own numbers ("R 0.094 < 8 × cost 0.0151"), so every row
            # was its own key and the report printed a list of prices; the KIND of exclusion is the count that means something
            if why.startswith("R ") and "× cost" in why:
                key = "below the cost floor (R < k × cost)"
            elif why.startswith("trend "):
                key = "trend against the direction"
            else:
                key = why.split(" — ")[0].split(" ≠ ")[0][:40]
            out[key] = out.get(key, 0) + 1
    return dict(sorted(out.items(), key=lambda kv: -kv[1])[:12])


def _delta(c: dict, b: dict) -> dict:
    def d(k):
        return round(c[k] - b[k], 3) if (c.get(k) is not None and b.get(k) is not None) else None
    return {"mean_r": d("mean_r"), "win_rate_pct": d("win_rate_pct"), "n": (c.get("n", 0) - b.get("n", 0)),
            "gross_total_r": d("gross_total_r"), "max_drawdown_r": d("max_drawdown_r")}


def _spend(db: Session, reg: dict, vid: str, entry: dict, rows: list[Row], hold: set[date], b0_rows: list[Row], cfg: dict,
           run_id: str, val_word: str) -> dict:
    """The FINAL HOLDOUT: once per experiment id, only for a CANDIDATE, refused by the database the second time."""
    exp = entry["experiment_id"]
    if val_word != "CANDIDATE":
        return {"spent": False, "refused": f"validation verdict is {val_word}, not CANDIDATE — the holdout stays sealed"}
    if not hold:
        return {"spent": False, "refused": "no holdout sessions yet"}
    try:
        db.add(ShResearchHoldoutSpend(experiment_id=exp, run_id=run_id, spent_at=datetime.now(timezone.utc)))
        db.flush()
    except IntegrityError:
        db.rollback()
        return {"spent": False, "refused": f"holdout already spent for {exp} — a second spend is refused by the database"}
    cells = _slice_cells(rows, hold, cfg)
    b0h = _slice_cells(b0_rows, hold, cfg)
    n = cells["ALL"]["n"]
    pf = cells["ALL"].get("profit_factor")
    ok = cells["ALL"].get("ci_lo") is not None and cells["ALL"]["ci_lo"] > 0 and pf is not None and pf > float(cfg.get("pf_min", 1.3))
    word = ("ROBUST" if n >= int(cfg.get("judge_n", 100)) else "PROMISING") if ok else "NO EDGE"
    return {"spent": True, "cells": cells, "B0": b0h, "verdict": word,
            "why": f"holdout n={n}, interval [{cells['ALL'].get('ci_lo')}, {cells['ALL'].get('ci_hi')}], PF {pf}"}
