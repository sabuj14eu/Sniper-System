"""CRYPTO HUNTER TERMINAL — the "Tester" tab: the FINISHED history test, for the pair and timeframe on the chart (v5.301).

Shyam, 26 Dec 2026: "A strategy tester on the screen." What his Quant Lab Law allows of that, and what this is:
- it shows the research that was already run and reviewed — P1 (BTC / ETH / SOL, SPOT and PERP, M1 to H4) and P1c
  (twelve more SPOT pairs, H1 / H4) — from `cryptohunter/research_p1.json`, which `scripts/build_research_summary.py`
  copies out of the report files. NOTHING is computed here and nothing is run on the bars of the chart: those bars lie
  inside or after the FINAL HOLDOUT (2025-09..2026-11), which is NOT read;
- no free parameter: the variant of each row is the one chosen on TRAIN from its declared family, and the row says
  out of how many ("best of N");
- NEVER RANKED: the rows come in the plan's own order of studies (`ORDER`), whatever their numbers are;
- SPOT and PERP are two markets and two tables, never one;
- a pair, a timeframe or a study that was not tested says NOT TESTED and names what was; a summary file that cannot be
  read says so — an empty answer never looks like "nothing failed";
- every verdict is PROVISIONAL (judged on VALIDATE only) and the answer says so.

RESEARCH — NON-EXECUTABLE. No database, no network, no write; nothing here reaches a signal, an alert or an executor.
"""
from __future__ import annotations

import json
from pathlib import Path

from cryptohunter.readmodel import evidence_label

RULE = "crypto_hunter-terminal-research-v1"
FILE = Path(__file__).with_name("research_p1.json")
TF_MAP = {"5m": "M5", "15m": "M15", "1h": "H1", "4h": "H4"}          # the terminal's timeframes that the research tested
MARKETS = ("SPOT", "PERP")
VERDICTS = ("ROBUST", "NOT WORTH THE COST", "NOT ROBUST", "CANNOT SEPARATE")
NOTE = ("History test, search period 2020-09 to 2025-08: the variant was chosen on TRAIN (2020-09 to 2023-08) and judged on VALIDATE "
        "(2023-09 to 2025-08). The final holdout (2025-09 to 2026-11) is NOT read. Nothing here was run on the bars of this chart. "
        "PROVISIONAL. Research only: no row is a signal and nothing here can be switched on.")

_cache: dict = {"key": None, "doc": None}


def load() -> dict:
    """The summary file, read again only when the file changed. Raises ValueError with the reason when it cannot be used."""
    try:
        st = FILE.stat()
    except OSError as exc:
        raise ValueError(f"the research summary file is missing ({FILE.name}: {exc.__class__.__name__})") from exc
    key = (str(FILE), st.st_mtime_ns, st.st_size)
    if _cache["key"] != key:
        try:
            doc = json.loads(FILE.read_text())
        except (OSError, ValueError) as exc:
            raise ValueError(f"the research summary file cannot be read ({FILE.name}: {exc.__class__.__name__})") from exc
        if not isinstance(doc, dict) or not isinstance(doc.get("cells"), list) or not doc["cells"] or not isinstance(doc.get("studies"), list) \
                or not isinstance(doc.get("pooled"), list) or not isinstance(doc.get("counts"), dict) or not isinstance(doc.get("meta"), dict):
            raise ValueError(f"the research summary file is not a summary ({FILE.name})")
        _cache.update(key=key, doc=doc)
    return _cache["doc"]


def _count(rows) -> dict:
    out = {w: 0 for w in VERDICTS}
    for r in rows:
        if r.get("tested"):
            out[r["verdict"]] = out.get(r["verdict"], 0) + 1
    return out


def _rows(doc: dict, cells: list[dict], rtf: str) -> list[dict]:
    """One row per study, in the plan's order. A study without a cell on this timeframe is a row that says NOT TESTED."""
    by = {c["study"]: c for c in cells if c["tf"] == rtf}
    out = []
    for s in doc["studies"]:
        c = by.get(s["study"])
        if c is None:
            had = [t for t in ("M1", "M5", "M15", "H1", "H4") if any(x["study"] == s["study"] and x["tf"] == t for x in cells)]
            out.append({"study": s["study"], "label": s["label"], "plan": s["plan"], "tested": False,
                        "note": "NOT TESTED on %s — %s" % (rtf, ("this study was tested on " + ", ".join(had)) if had else "this study was not run for this pair")})
        else:
            out.append({**c, "label": s["label"], "plan": s["plan"], "tested": True, "evidence": evidence_label(c["n"]), "best_of": len(c["variants"])})
    return out


def research(symbol: str, tf: str) -> dict:
    """What the finished research says about `symbol` on `tf`. Reads one file; computes counts and nothing else."""
    base = {"rule": RULE, "symbol": symbol, "tf": tf, "executable": False, "tested": False, "provisional": True, "note": NOTE}
    try:
        doc = load()
    except ValueError as exc:
        return {**base, "error": "NOT AVAILABLE — %s. Nothing is shown; this is not a result." % exc}
    meta, counts = doc["meta"], doc["counts"]
    p1_pairs, p1c_pairs = list(meta["p1"]["pairs"]), list(meta["p1c"]["pairs"])
    base.update(meta=meta, counts=counts, studies=doc["studies"], pairs={"P1": p1_pairs, "P1c": p1c_pairs},
                tfs={"P1": [k for k, v in TF_MAP.items() if v in meta["p1"]["timeframes"]], "P1c": [k for k, v in TF_MAP.items() if v in meta["p1c"]["timeframes"]]})
    rtf = TF_MAP.get(tf)
    pooled_by = {c["study"]: c for c in doc["pooled"] if c["tf"] == rtf}
    base["pooled"] = {"pairs": p1c_pairs, "market": meta["p1c"]["market"], "cluster": meta["p1c"]["cluster"],
                      "rows": [{**pooled_by[s["study"]], "label": s["label"], "plan": s["plan"], "evidence": evidence_label(pooled_by[s["study"]]["n"])}
                               for s in doc["studies"] if s["study"] in pooled_by],
                      "note": "" if pooled_by else "the pooled test was run on %s only" % " and ".join(meta["p1c"]["timeframes"])}
    if not symbol:
        return {**base, "error": "NOT TESTED — no pair was given"}
    if rtf is None:
        return {**base, "research_tf": None, "error": "NOT TESTED — the research has no test on %s. Tested: %s (and M1, which this screen does not chart)."
                % (tf or "this timeframe", ", ".join(k for k in TF_MAP))}
    base["research_tf"] = rtf
    group = "P1" if symbol in p1_pairs else "P1c" if symbol in p1c_pairs else None
    if group is None:
        return {**base, "error": "NOT TESTED on this pair — the research ran on %s (SPOT and PERP, M1 to H4) and on %s (SPOT, %s). A result on other pairs says nothing certain about %s."
                % (", ".join(p1_pairs), ", ".join(p1c_pairs), " and ".join(meta["p1c"]["timeframes"]), symbol)}
    mine = [c for c in doc["cells"] if c["set"] == group and c["symbol"] == symbol]
    markets = {}
    for m in MARKETS:
        cells = [c for c in mine if c["market"] == m]
        if not cells:
            markets[m] = {"tested": False, "rows": [], "note": "NOT TESTED — %s was not run for this pair (it was run for %s only)" % (m, ", ".join(p1_pairs))}
            continue
        rows = _rows(doc, cells, rtf)
        any_row = any(r["tested"] for r in rows)
        markets[m] = {"tested": any_row, "rows": rows if any_row else [], "counts": _count(rows),
                      "note": "" if any_row else "NOT TESTED on %s — for this pair %s was tested on %s" % (rtf, m, ", ".join(t for t in ("M1", "M5", "M15", "H1", "H4") if any(c["tf"] == t for c in cells)))}
    out = {**base, "set": group, "markets": markets, "tested": any(v["tested"] for v in markets.values())}
    if not out["tested"]:
        had = [t for t in ("M1", "M5", "M15", "H1", "H4") if any(c["tf"] == t for c in mine)]
        out["error"] = "NOT TESTED — %s was not tested on %s; it was tested on %s (%s)" % (symbol, rtf, ", ".join(had), ", ".join(m for m in MARKETS if any(c["market"] == m for c in mine)))
    return out
