"""The written reports: the seven sections, the holdout sentence, and numbers that agree with their JSON. Skipped before a run."""
import json
import os

import pytest

from p1.common import REPORTS
from p1.report import HOLDOUT_SENTENCE

SECTIONS = ["Suitable for crypto?", "Required data source", "Calculation method", "Recommended starting values (from TRAIN selection only)",
            "Historical results", "Known limits", "PROVISIONAL verdict per asset × timeframe"]


@pytest.mark.parametrize("study", ["zigzag", "fib", "swing"])
def test_report_has_the_sections_and_agrees_with_its_json(study):
    md_path, js_path = os.path.join(REPORTS, f"{study}.md"), os.path.join(REPORTS, f"{study}.json")
    if not (os.path.exists(md_path) and os.path.exists(js_path)):
        pytest.skip("study not run yet")
    md = open(md_path).read()
    heads = [line[3:].split(". ", 1)[1] for line in md.splitlines() if line.startswith("## ")]
    assert heads == SECTIONS
    assert md.rstrip().endswith(f"**{HOLDOUT_SENTENCE}**") and HOLDOUT_SENTENCE == "FINAL HOLDOUT 2025-09..2026-11 NOT READ"
    assert "ASSUMPTION" in md and "seed" in md
    rep = json.load(open(js_path))
    assert len(rep["combos"]) == 15 and not any(c.get("error") for c in rep["combos"])
    for c in rep["combos"]:
        v, val = c["verdict"], c["VALIDATE"]
        # the verdict in the JSON follows from the VALIDATE numbers in the JSON
        from p1.stats import verdict
        assert verdict(val["n"], val["gross"], val["net1"], val["net2"], val["diff1"]) == v
        assert f"| {c['symbol'][:3]} | {c['tf']} | {c['selected_value']} | {val['n']} | **{v['verdict']}**" in md
        # VALIDATE exists for the selected variant only
        assert all("VALIDATE" not in x for x in c["variants"])
        assert c["prefix_check_real_bars"]["plans_differ"] == 0
        sc = val["status_counts"]
        assert val["n"] == sc["SL"] + sc["TP2"] + sc["EXPIRED"]
