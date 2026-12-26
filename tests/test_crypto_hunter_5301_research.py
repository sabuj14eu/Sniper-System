"""CRYPTO HUNTER TERMINAL, v5.301 — the "Tester" tab: the finished history test on the screen.

Shyam, 26 Dec 2026: "A strategy tester on the screen." Under his Quant Lab Law that is the research that was already
run, shown for the pair and timeframe on the chart — not a machine that searches. What these tests hold:
- `cryptohunter/research_p1.json` IS the reports: a fresh build from `research/crypto_p1/reports` gives the same text,
  and every number in it is a report's own number (rounded), with the report's own verdict word;
- the known result is what the file says: 0 ROBUST in 246 + 240 combinations and in 20 pooled cells;
- the read model never ranks: the rows are in the plan's order of studies and stay there when the numbers change;
- SPOT and PERP are never one table; what was not tested says NOT TESTED and names what was; a file that cannot be
  read says so and shows nothing;
- the read model adds no number of its own to a row;
- nothing here writes, calls out or reaches an executor; the script of the tab sends nothing but one GET.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "research" / "crypto_p1" / "reports"
FILE = ROOT / "cryptohunter" / "research_p1.json"
JS = ROOT / "app" / "templates" / "dash" / "cryptohunter" / "_terminal_research.js"
VERDICTS = ("ROBUST", "NOT WORTH THE COST", "NOT ROBUST", "CANNOT SEPARATE")
ORDER = ["zigzag", "fib", "wolfe", "elliott", "swing", "forecast", "trend_pullback", "break_retest", "smc_ob_v1", "smc_ob_v2", "asia_sweep", "range_revert_v2"]


def _builder():
    spec = importlib.util.spec_from_file_location("build_research_summary", ROOT / "scripts" / "build_research_summary.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _doc() -> dict:
    return json.loads(FILE.read_text())


def _tally(cells) -> tuple:
    cells = list(cells)
    return tuple(sum(1 for c in cells if c["verdict"] == w) for w in VERDICTS)


@pytest.fixture()
def fresh():
    """The read model with an empty cache, and its file path put back afterwards."""
    import cryptohunter.terminal_research as tr

    keep = tr.FILE
    tr._cache.update(key=None, doc=None)
    yield tr
    tr.FILE = keep
    tr._cache.update(key=None, doc=None)


# ── the file is the reports ─────────────────────────────────────────────

def test_the_shipped_file_is_a_fresh_build_of_the_reports():
    if not REPORTS.is_dir():
        pytest.skip("research/crypto_p1/reports is not in this checkout")
    b = _builder()
    assert b.dumps(b.build()) == FILE.read_text(), "run scripts/build_research_summary.py: the summary is not what the reports say"
    assert b.dumps(b.build()) == b.dumps(b.build())                     # deterministic: no clock inside
    assert FILE.stat().st_size < 400_000


def test_every_number_of_a_cell_is_the_reports_own_number_and_the_verdict_is_its_own_word():
    if not REPORTS.is_dir():
        pytest.skip("research/crypto_p1/reports is not in this checkout")
    doc = _doc()
    by = {(c["set"], c["market"], c["symbol"], c["tf"], c["study"]): c for c in doc["cells"]}
    assert len(by) == len(doc["cells"])                                 # no cell twice
    seen = 0
    for src in doc["sources"]:
        rep = json.loads((REPORTS / src["file"]).read_text())
        if src["study"] == "pooled":
            pooled = {(c["study"], c["tf"]): c for c in doc["pooled"]}
            for c in rep["cells"]:
                mine = pooled[(c["study"], c["tf"])]
                assert mine["verdict"] == c["verdict"]["verdict"] and mine["n"] == c["n"] and mine["net"] == [round(x, 4) for x in c["net1"]]
                assert mine["gross"] == [round(x, 4) for x in c["gross"]] and mine["diff"] == [round(x, 4) for x in c["diff1"]] and mine["cost_r"] == round(c["mean_cost_r1"], 4)
            continue
        for c in rep["combos"]:
            mine, v = by[(src["set"], c["market"], c["symbol"], c["tf"], c["study"])], c["VALIDATE"]
            assert mine["verdict"] == c["verdict"]["verdict"] and mine["why"] == c["verdict"]["why"] and mine["thin"] is bool(c["verdict"]["thin"])
            assert mine["n"] == v["n"] and mine["n_ambiguous"] == v["n_ambiguous"] and mine["cost_r"] == round(v["mean_cost_r1"], 4)
            for a, b in (("gross", "gross"), ("net", "net1"), ("net2", "net2"), ("diff", "diff1"), ("diff_gross", "diff_gross")):
                assert mine[a] == [round(x, 4) for x in v[b]], (src["file"], a)
            assert mine["variant"] == c["selected_value"] and mine["variants"] == [x["value"] for x in c["variants"]] and mine["version"] == rep["version"]
            assert (mine["picked"] == "TRAIN_T") == c["selection_reason"].startswith("highest TRAIN t-statistic")
            assert mine["lookahead"]["plans"] == [c["prefix_check_real_bars"]["plans_compared"], c["prefix_check_real_bars"]["plans_differ"]]
            seen += 1
    assert seen == len(doc["cells"]) == 486
    import hashlib
    assert all(hashlib.sha256((REPORTS / s["file"]).read_bytes()).hexdigest() == s["sha256"] for s in doc["sources"])


def test_the_file_says_what_the_research_found_zero_robust_and_no_curve():
    doc = _doc()
    cells, pooled, c = doc["cells"], doc["pooled"], doc["counts"]
    p1 = [x for x in cells if x["set"] == "P1"]
    p1c = [x for x in cells if x["set"] == "P1c"]
    assert _tally(x for x in p1 if x["market"] == "SPOT") == (0, 12, 107, 4)          # ROBUST / NOT WORTH THE COST / NOT ROBUST / CANNOT SEPARATE
    assert _tally(x for x in p1 if x["market"] == "PERP") == (0, 7, 112, 4)
    assert _tally(p1c) == (0, 1, 216, 23) and {x["market"] for x in p1c} == {"SPOT"} and {x["tf"] for x in p1c} == {"H1", "H4"}
    assert _tally(pooled) == (0, 0, 20, 0) and not any(x["candidate_for_holdout"] for x in pooled)
    # the counts in the file are these same tallies, not typed a second time
    assert tuple(c["P1"]["SPOT"][w] for w in VERDICTS) == _tally(x for x in p1 if x["market"] == "SPOT")
    assert tuple(c["P1"]["PERP"][w] for w in VERDICTS) == _tally(x for x in p1 if x["market"] == "PERP")
    assert tuple(c["P1c"]["SPOT"][w] for w in VERDICTS) == _tally(p1c) and tuple(c["pooled"][w] for w in VERDICTS) == _tally(pooled)
    assert c["combinations"] == {"P1": len(p1), "P1c": len(p1c), "pooled": len(pooled)} == {"P1": 246, "P1c": 240, "pooled": 20}
    assert c["robust"] == {"P1": 0, "P1c": 0, "pooled": 0}
    m = doc["meta"]
    assert "NOT READ" in m["holdout"] and m["provisional"].startswith("PROVISIONAL") and m["curve"].startswith("NOT STORED") and m["p1c"]["candidates_for_holdout"] == []
    assert m["p1"]["pairs"] == ["BTCUSDT", "ETHUSDT", "SOLUSDT"] and len(m["p1c"]["pairs"]) == 12 and "NOT KNOWN" in m["costs_note"]
    assert doc["executable"] is False and [s["study"] for s in doc["studies"]] == ORDER
    for x in cells + pooled:                                            # no curve, no trade list, nothing that could be read as an order
        for word in ("curve", "trades", "equity", "entry", "sl", "tp1", "tp2", "signal", "score", "rank"):
            assert word not in x, word
    assert all(isinstance(x["variants"], list) and len(x["variants"]) >= 1 and x["variant"] in x["variants"] for x in cells)      # best of N is on every row


# ── the read model ──────────────────────────────────────────────────────

def test_rows_are_in_the_plans_order_and_stay_there_when_the_results_change(fresh, tmp_path):
    d = fresh.research("BTCUSDT", "1h")
    assert d.get("error") is None and d["tested"] is True and d["set"] == "P1" and d["research_tf"] == "H1" and d["executable"] is False and d["provisional"] is True
    for market in ("SPOT", "PERP"):
        assert [r["study"] for r in d["markets"][market]["rows"]] == ORDER
    assert [r["study"] for r in d["pooled"]["rows"]] == ORDER             # all twelve were pooled on H1
    order_h4 = [r["study"] for r in fresh.research("BTCUSDT", "4h")["pooled"]["rows"]]
    assert order_h4 == [s for s in ORDER if s in order_h4] and len(order_h4) == 8
    # make the LAST study the best by far and the first the worst: the order does not move
    doc = copy.deepcopy(_doc())
    for c in doc["cells"]:
        if c["symbol"] == "BTCUSDT" and c["tf"] == "H1":
            best = c["study"] == ORDER[-1]
            c["net"] = [9.0, 8.0, 10.0] if best else [-9.0, -10.0, -8.0]
            c["verdict"] = "ROBUST" if best else "NOT ROBUST"
    alt = tmp_path / "research_p1.json"
    alt.write_text(json.dumps(doc))
    fresh.FILE = alt
    fresh._cache.update(key=None, doc=None)
    d2 = fresh.research("BTCUSDT", "1h")
    assert [r["study"] for r in d2["markets"]["SPOT"]["rows"]] == ORDER and d2["markets"]["SPOT"]["rows"][-1]["verdict"] == "ROBUST"
    assert d2["markets"]["SPOT"]["counts"]["ROBUST"] == 1                  # it is counted, and still not moved up
    src = (ROOT / "cryptohunter" / "terminal_research.py").read_text()
    assert "sorted(" not in src and ".sort(" not in src and "max(" not in src and "min(" not in src      # nothing in the read model orders or picks by a number


def test_spot_and_perp_are_two_tables_and_a_row_carries_only_the_files_numbers(fresh):
    doc = _doc()
    by = {(c["set"], c["market"], c["symbol"], c["tf"], c["study"]): c for c in doc["cells"]}
    added = {"label", "plan", "tested", "evidence", "best_of"}
    for sym, tf, rtf, group in (("ETHUSDT", "15m", "M15", "P1"), ("SOLUSDT", "4h", "H4", "P1"), ("BTCUSDT", "5m", "M5", "P1"), ("XRPUSDT", "1h", "H1", "P1c")):
        d = fresh.research(sym, tf)
        assert set(d["markets"]) == {"SPOT", "PERP"}
        for market, block in d["markets"].items():
            for r in block["rows"]:
                if not r["tested"]:
                    assert r["note"].startswith("NOT TESTED on " + rtf) and "verdict" not in r and "net" not in r
                    continue
                cell = by[(group, market, sym, rtf, r["study"])]
                assert r["market"] == market and r["symbol"] == sym and r["tf"] == rtf
                assert {k: v for k, v in r.items() if k not in added} == cell          # the file's cell, untouched
                assert r["best_of"] == len(cell["variants"]) and r["evidence"] in ("LUCK — n<20", "EARLY — judge at ~100", "SAMPLE OK")
                assert (r["n"] < 20) == r["evidence"].startswith("LUCK") and (r["n"] >= 100) == (r["evidence"] == "SAMPLE OK")
        spot, perp = d["markets"]["SPOT"], d["markets"]["PERP"]
        if group == "P1":
            assert spot["tested"] and perp["tested"] and all(r["market"] == "PERP" for r in perp["rows"] if r["tested"]) and all(r["market"] == "SPOT" for r in spot["rows"] if r["tested"])
            assert any(a.get("net") != b.get("net") for a, b in zip(spot["rows"], perp["rows"]) if a["tested"] and b["tested"])     # two markets, two sets of numbers
        else:
            assert spot["tested"] and not perp["tested"] and perp["rows"] == [] and "PERP was not run for this pair" in perp["note"]
    pooled = {(c["study"], c["tf"]): c for c in doc["pooled"]}
    for r in fresh.research("XRPUSDT", "1h")["pooled"]["rows"]:
        assert {k: v for k, v in r.items() if k not in ("label", "plan", "evidence")} == pooled[(r["study"], "H1")]


def test_what_was_not_tested_says_so_and_names_what_was(fresh):
    d = fresh.research("ZECUSDT", "1h")                                    # admitted on the box, never in the research
    assert d["tested"] is False and "markets" not in d and d["error"].startswith("NOT TESTED on this pair") and "BTCUSDT" in d["error"] and "XRPUSDT" in d["error"]
    assert d["pairs"]["P1"] == ["BTCUSDT", "ETHUSDT", "SOLUSDT"] and len(d["pairs"]["P1c"]) == 12 and len(d["pooled"]["rows"]) == 12
    d = fresh.research("BTCUSDT", "1d")
    assert d["tested"] is False and d["research_tf"] is None and d["error"].startswith("NOT TESTED") and "5m, 15m, 1h, 4h" in d["error"] and d["pooled"]["rows"] == []
    assert fresh.research("BTCUSDT", "1w")["error"].startswith("NOT TESTED") and fresh.research("", "1h")["error"].startswith("NOT TESTED")
    d = fresh.research("ADAUSDT", "15m")                                   # a P1c pair: H1 and H4 only
    assert d["tested"] is False and d["error"] == "NOT TESTED — ADAUSDT was not tested on M15; it was tested on H1, H4 (SPOT)"
    assert d["markets"]["SPOT"]["rows"] == [] and d["pooled"]["rows"] == [] and "H1 and H4 only" in d["pooled"]["note"]
    d = fresh.research("BTCUSDT", "4h")                                    # a study that has no H4 test is a row that says so
    row = [r for r in d["markets"]["SPOT"]["rows"] if r["study"] == "asia_sweep"][0]
    assert row["tested"] is False and row["note"] == "NOT TESTED on H4 — this study was tested on M15, H1"
    for sym, tf in (("BTCUSDT", "1h"), ("ZECUSDT", "1h"), ("BTCUSDT", "1d"), ("ADAUSDT", "15m")):
        d = fresh.research(sym, tf)
        assert d["executable"] is False and d["provisional"] is True and "NOT read" in d["note"] and "Nothing here was run on the bars of this chart" in d["note"]
        assert d["counts"]["robust"] == {"P1": 0, "P1c": 0, "pooled": 0} and "NOT READ" in d["meta"]["holdout"]


def test_a_file_that_cannot_be_read_is_an_error_never_an_empty_all_fine(fresh, tmp_path):
    fresh.FILE = tmp_path / "missing.json"
    d = fresh.research("BTCUSDT", "1h")
    assert d["error"].startswith("NOT AVAILABLE") and "missing" in d["error"] and "not a result" in d["error"] and d["tested"] is False
    assert "markets" not in d and "pooled" not in d and "counts" not in d and "meta" not in d
    for text in ("{ not json", "[]", json.dumps({"cells": [], "studies": [], "pooled": [], "counts": {}, "meta": {}})):
        bad = tmp_path / "bad.json"
        bad.write_text(text)
        fresh.FILE = bad
        fresh._cache.update(key=None, doc=None)
        d = fresh.research("BTCUSDT", "1h")
        assert d["error"].startswith("NOT AVAILABLE") and "markets" not in d and "counts" not in d, text


def test_the_read_model_and_the_builder_only_read_and_no_engine_module_reads_them():
    src = (ROOT / "cryptohunter" / "terminal_research.py").read_text().split('"""', 2)[2]          # the code, after the module's own description
    for word in ("db.add(", ".commit(", ".delete(", ".flush(", ".merge(", "Session", "requests", "httpx", "urlopen", "socket", "subprocess", "write_text", "open(", "executor", "dispatch"):
        assert word not in src, word
    build = (ROOT / "scripts" / "build_research_summary.py").read_text().split('"""', 2)[2]
    for word in ("requests", "httpx", "urlopen", "socket", "subprocess", "sqlalchemy", "app.", "cryptohunter.", "executor", "dispatch"):
        assert word not in build, word
    assert build.count("write_text(") == 1                               # one file written: the summary
    users = sorted(str(p.relative_to(ROOT)) for base in ("cryptohunter", "app", "agents") for p in (ROOT / base).rglob("*.py")
                   if "terminal_research" in p.read_text() and p.name != "terminal_research.py")
    assert users in ([], ["app/routers/crypto_hunter.py"])                # the route, once it is added — and nothing else


def test_the_tabs_script_sends_one_get_and_nothing_else_and_types_no_result():
    src = JS.read_text()
    assert src.lstrip().startswith("{% raw %}") and src.rstrip().endswith("{% endraw %}") and src.count("{%") == 2
    for word in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function", ".send(", "new WebSocket(", "XMLHttpRequest", "sendBeacon",
                 "binance", "Binance", "http://", "https://", "method:", "'POST'", '"POST"', "document.cookie", "localStorage"):
        assert word not in src, word
    assert re.findall(r"fetch\(([^,]+),", src) == ["PREFIX + '/terminal/research?symbol=' + encodeURIComponent(sym) + '&tf=' + encodeURIComponent(tf)"]
    assert "credentials: 'same-origin'" in src and "cache: 'no-store'" in src
    assert "notRead(host, 'TESTER', e)" in src and "clear(host)" in src                 # an old table is not left on the screen
    assert "'PROVISIONAL'" in src and "'RESEARCH — NON-EXECUTABLE'" in src and "d.note" in src and "d.error" in src
    for typed in ("246", "240", "of 20 ", "0 ROBUST"):                     # the totals come from the answer's counts, never from the script
        assert typed not in src, typed
    assert "c.robust.P1 + c.robust.P1c" in src and "c.combinations.P1" in src and "c.combinations.P1c" in src
    assert ".sort(" not in src                                            # the page keeps the server's order
    assert "['SPOT', 'PERP'].forEach" in src                               # two tables
