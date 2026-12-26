"""Build `cryptohunter/research_p1.json` from the finished research reports (v5.301).

WHY. The terminal's "Tester" tab shows the FINISHED history test (P1 on BTC / ETH / SOL, SPOT and PERP; P1c on twelve
more SPOT pairs) for the pair and timeframe on the chart. The reports live under `research/crypto_p1/reports/`, which
is NOT in the image (the Dockerfile copies `cryptohunter/`, not `research/`), and they weigh 10 MB. This script reads
them and writes ONE small file beside the read model. It COPIES numbers; it computes nothing new except counts.

RULES (Quant Lab Law, kept by construction):
- every number is a report's own number, rounded to 4 decimals; nothing is re-estimated, nothing is ranked;
- the verdict word is the report's word, letter for letter;
- the reports hold no per-trade results and no equity curve, so NO curve is written (`meta.curve` says NOT STORED) —
  one is never rebuilt from summary numbers;
- the output is deterministic: no wall-clock time inside it, sorted keys, fixed order of cells. A test regenerates it
  and compares (`tests/test_crypto_hunter_5301_research.py`).

Run from the repository root:  python scripts/build_research_summary.py          (writes the file)
                               python scripts/build_research_summary.py --check  (exit 1 when the file is stale)
RESEARCH — NON-EXECUTABLE. Reads files, writes one file. No database, no network.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "research" / "crypto_p1" / "reports"
OUT = ROOT / "cryptohunter" / "research_p1.json"
RULE = "crypto_hunter-research-p1-summary-v1"

# The plan's own order (docs/CRYPTO_STUDIES_PLAN.md section 5; 5.11's strategies in the order of its table).
# FIXED: it is the order of the page, and no result ever moves a row.
STUDIES = (
    ("zigzag", "ZigZag pullback", "5.1"),
    ("fib", "Fibonacci plan", "5.2"),
    ("wolfe", "Wolfe wave", "5.5"),
    ("elliott", "Elliott wave", "5.6"),
    ("swing", "Swing setups", "5.7"),
    ("forecast", "Forecast fade", "5.10"),
    ("trend_pullback", "Strategy: trend pullback", "5.11"),
    ("break_retest", "Strategy: break and retest", "5.11"),
    ("smc_ob_v1", "Strategy: order block v1", "5.11"),
    ("smc_ob_v2", "Strategy: order block v2", "5.11"),
    ("asia_sweep", "Strategy: Asia sweep", "5.11"),
    ("range_revert_v2", "Strategy: range revert v2", "5.11"),
)
ORDER = tuple(s[0] for s in STUDIES)
TFS = ("M1", "M5", "M15", "H1", "H4")
MARKETS = ("SPOT", "PERP")
VERDICTS = ("ROBUST", "NOT WORTH THE COST", "NOT ROBUST", "CANNOT SEPARATE")     # the reports' four words
ND = 4
# How a report says its variant was picked (the head of its `selection_reason`), as a code the page puts into words.
PICKED = (("highest TRAIN t-statistic", "TRAIN_T"), ("no variant had a positive t-statistic on TRAIN", "FIRST_DECLARED"))


def _r(v):
    return None if v is None else round(float(v), ND)


def _tri(v):
    """[mean, lower, upper] as the report has it."""
    if not isinstance(v, (list, tuple)) or len(v) != 3:
        raise ValueError(f"expected [mean, lower, upper], got {v!r}")
    return [_r(x) for x in v]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _verdict(v) -> tuple[str, bool, str]:
    if not isinstance(v, dict) or not isinstance(v.get("verdict"), str):
        raise ValueError(f"no verdict in {v!r}")
    return v["verdict"], bool(v.get("thin")), str(v.get("why") or "")


def _cell(group: str, rep: dict, c: dict, src: str) -> dict:
    v = c.get("VALIDATE")
    if not isinstance(v, dict):
        raise ValueError(f"{src}: {c.get('symbol')} {c.get('tf')} has no VALIDATE segment")
    word, thin, why = _verdict(c.get("verdict"))
    if word not in VERDICTS:
        raise ValueError(f"{src}: unknown verdict word {word!r}")
    variants = c.get("variants") or []
    pc = c.get("prefix_check_real_bars") or {}
    look = {k: [int(pc[k + "_compared"]), int(pc[k + "_differ"])] for k in ("plans", "pivots") if (k + "_compared") in pc}
    amb = ((v.get("ambiguous_sensitivity") or {}).get("all_ambiguous_as_stop") or {})
    reason = str(c.get("selection_reason") or "")
    picked = next((code for head, code in PICKED if reason.startswith(head)), None)
    if picked is None:
        raise ValueError(f"{src}: a selection reason this script does not know: {reason!r}")
    idx = c.get("selected_index")
    train = (variants[idx].get("TRAIN") or {}) if isinstance(idx, int) and 0 <= idx < len(variants) else {}
    out = {
        "set": group, "study": c["study"], "version": rep["version"], "market": c["market"], "symbol": c["symbol"], "tf": c["tf"],
        "param": c.get("param"), "variant": c.get("selected_value"), "variants": [x.get("value") for x in variants],
        "picked": picked, "train_t": _r(train.get("t_diff1")), "train_n": train.get("n"),
        "n": int(v["n"]), "n_ambiguous": int(v.get("n_ambiguous") or 0), "n_weeks": int(v.get("n_weeks") or 0),
        "gross": _tri(v["gross"]), "cost_r": _r(v.get("mean_cost_r1")), "net": _tri(v["net1"]), "net2": _tri(v["net2"]),
        "diff": _tri(v["diff1"]), "diff_gross": _tri(v["diff_gross"]),
        "net_if_ambiguous_stop": _r(amb.get("net1")),
        "verdict": word, "thin": thin, "why": why, "lookahead": look,
    }
    if isinstance(v.get("funding"), dict):
        out["funding_r"] = _r(v["funding"].get("mean_funding_r"))
    if out["study"] not in ORDER or out["market"] not in MARKETS or out["tf"] not in TFS:
        raise ValueError(f"{src}: a cell outside the declared studies / markets / timeframes: {out['study']} {out['market']} {out['tf']}")
    return out


def _pooled(c: dict) -> dict:
    word, thin, why = _verdict(c.get("verdict"))
    return {
        "study": c["study"], "version": c["version"], "tf": c["tf"], "market": "SPOT", "n": int(c["n"]), "n_assets": int(c["n_assets"]),
        "assets_net_positive": int(c["assets_net1_positive"]), "n_weeks": int(c["n_weeks"]),
        "gross": _tri(c["gross"]), "cost_r": _r(c.get("mean_cost_r1")), "net": _tri(c["net1"]), "net2": _tri(c["net2"]),
        "diff": _tri(c["diff1"]), "diff_gross": _tri(c["diff_gross"]), "cluster": str(c.get("cluster") or ""),
        "verdict": word, "thin": thin, "why": why, "candidate_for_holdout": bool(c.get("candidate_for_holdout")),
    }


def _key(c: dict) -> tuple:
    return (c.get("set", ""), MARKETS.index(c["market"]), c["symbol"] if "symbol" in c else "", TFS.index(c["tf"]), ORDER.index(c["study"]))


def _count(cells) -> dict:
    out = {w: 0 for w in VERDICTS}
    for c in cells:
        out[c["verdict"]] += 1
    return out


def build(reports: Path = REPORTS) -> dict:
    """The whole summary as one dict. Raises when a report is missing a field: a hole is never filled with a default."""
    files = sorted(p for p in reports.glob("*.json"))
    cells, sources, newest, costs = [], [], "", {}
    for path in files:
        rep = json.loads(path.read_text())
        if path.name == "p1c_summary.json" or not isinstance(rep.get("combos"), list) or not rep["combos"] or "verdict" not in rep["combos"][0]:
            continue                                                    # measurements (volume, gaps, chart read, fib reach) carry no verdict
        group = "P1c" if rep.get("p1c") else "P1"
        for c in rep["combos"]:
            cells.append(_cell(group, rep, c, path.name))
        sources.append({"file": path.name, "sha256": _sha(path), "set": group, "study": rep["study"], "version": rep["version"],
                        "generated_utc": rep.get("generated_utc"), "combinations": len(rep["combos"])})
        newest = max(newest, rep.get("generated_utc") or "")
        cfg = rep.get("config") or {}
        market = rep["combos"][0]["market"]
        mine = {k: cfg.get(k) for k in ("maker_fee_bps", "taker_fee_bps", "slippage_bps_round_trip", "cost_multipliers", "spread_bps")}
        if market == "PERP" and isinstance(cfg.get("perp_costs"), dict):
            mine = {**mine, **{k: v for k, v in cfg["perp_costs"].items() if not k.startswith("_")}}
        prev = costs.setdefault((group, market), mine)
        if prev != mine:
            raise ValueError(f"{path.name}: the cost assumptions differ from another {group} {market} report: {mine} against {prev}")
        for k in ("train", "validate", "holdout", "search_period"):
            costs.setdefault(("period", k), rep.get(k))
            if costs[("period", k)] != rep.get(k):
                raise ValueError(f"{path.name}: {k} differs between reports")
        costs.setdefault(("rule", "x"), {k: cfg.get(k) for k in ("baseline_k", "bootstrap_resamples", "min_n_verdict", "judge_n")})
    cells.sort(key=_key)
    seen = set()
    for c in cells:
        k = (c["set"], c["market"], c["symbol"], c["tf"], c["study"])
        if k in seen:
            raise ValueError(f"the same cell twice: {k}")
        seen.add(k)
    psum_path = reports / "p1c_summary.json"
    psum = json.loads(psum_path.read_text())
    pooled = sorted((_pooled(c) for c in psum["cells"]), key=lambda c: (TFS.index(c["tf"]), ORDER.index(c["study"])))
    sources.append({"file": psum_path.name, "sha256": _sha(psum_path), "set": "P1c", "study": "pooled", "version": "", "generated_utc": psum.get("generated_utc"),
                    "combinations": len(pooled)})
    newest = max(newest, psum.get("generated_utc") or "")
    p1 = [c for c in cells if c["set"] == "P1"]
    p1c = [c for c in cells if c["set"] == "P1c"]
    counts = {"P1": {m: _count(c for c in p1 if c["market"] == m) for m in MARKETS}, "P1c": {"SPOT": _count(p1c)}, "pooled": _count(pooled),
              "combinations": {"P1": len(p1), "P1c": len(p1c), "pooled": len(pooled)},
              "robust": {"P1": sum(1 for c in p1 if c["verdict"] == "ROBUST"), "P1c": sum(1 for c in p1c if c["verdict"] == "ROBUST"),
                         "pooled": sum(1 for c in pooled if c["verdict"] == "ROBUST")}}
    rule = costs[("rule", "x")]
    meta = {
        "train": costs[("period", "train")], "validate": costs[("period", "validate")], "holdout": costs[("period", "holdout")],
        "search_period": costs[("period", "search_period")],
        "provisional": "PROVISIONAL — judged on VALIDATE only; the final holdout is NOT read",
        "selection": "the variant of each row was chosen on TRAIN only, from the declared family (best of N), and judged on VALIDATE; "
                     "every combination that was run is counted here — none is left out, none is ranked",
        "picked": {"TRAIN_T": "highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1",
                   "FIRST_DECLARED": "no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant"},
        "curve": "NOT STORED — the reports hold no per-trade results and no equity curve, and one is never rebuilt from summary numbers",
        "costs": {"P1": {m: costs.get(("P1", m)) for m in MARKETS}, "P1c": {"SPOT": {**(costs.get(("P1c", "SPOT")) or {}), "spread_bps": psum.get("spread_bps_assumed")}}},
        "costs_note": "ASSUMPTIONS: published standard fee rates, the owner's real fee tier is NOT KNOWN; spread and slippage are assumed, not measured",
        "baseline_k": rule.get("baseline_k"), "bootstrap_resamples": rule.get("bootstrap_resamples"), "min_n_verdict": rule.get("min_n_verdict"), "judge_n": rule.get("judge_n"),
        "p1": {"pairs": sorted({c["symbol"] for c in p1}), "markets": list(MARKETS), "timeframes": [t for t in TFS if any(c["tf"] == t for c in p1)]},
        "p1c": {"protocol": psum.get("protocol"), "protocol_written_utc": psum.get("protocol_written_utc"), "pairs": list(psum.get("assets_run") or []),
                "market": psum.get("market"), "timeframes": list(psum.get("timeframes") or []), "candidates_for_holdout": list(psum.get("candidates_for_holdout") or []),
                "expected_false_positives_at_95pct": psum.get("expected_false_positives_at_95pct"),
                "cluster": pooled[0]["cluster"] if pooled else ""},
        "reports_newest_generated_utc": newest,
    }
    for c in pooled:
        c.pop("cluster")
    return {"rule": RULE, "executable": False, "meta": meta, "studies": [{"study": s, "label": lab, "plan": sec} for s, lab, sec in STUDIES],
            "counts": counts, "cells": cells, "pooled": pooled, "sources": sorted(sources, key=lambda s: s["file"])}


def dumps(doc: dict) -> str:
    """Deterministic text: sorted keys, one cell per line (a diff shows which cell moved)."""
    one = lambda o: json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)       # noqa: E731
    parts = []
    for key in sorted(doc):
        val = doc[key]
        if key in ("cells", "pooled", "sources", "studies"):
            parts.append(json.dumps(key) + ":[\n" + ",\n".join(one(x) for x in val) + "\n]")
        else:
            parts.append(json.dumps(key) + ":" + one(val))
    return "{\n" + ",\n".join(parts) + "\n}\n"


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    text = dumps(build())
    if "--check" in argv:
        same = OUT.exists() and OUT.read_text() == text
        print("research_p1.json is current" if same else "research_p1.json is STALE or missing — run scripts/build_research_summary.py")
        return 0 if same else 1
    OUT.write_text(text)
    doc = json.loads(text)
    print(f"wrote {OUT.relative_to(ROOT)} · {len(text.encode())} bytes · cells {len(doc['cells'])} · pooled {len(doc['pooled'])} · counts {doc['counts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
