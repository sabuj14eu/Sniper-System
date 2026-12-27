"""5.305 — the ZigZag paper plan's lines stay on the terminal chart for 48 hours after the plan ended.

Shyam, 27 Dec 2026: "Zig zag till now did not drow line entry, sl and tp1 or tp2" and, the same day, "just littlet
update ZigZag drew try to advance and after 1/2 days show entry line, sl,tp1 and tp2".

WHAT WAS FOUND FIRST. The study's own code was replayed on real closed 15m Binance bars (41 days): BTCUSDT writes about
1.2 plans a day, ETHUSDT 2.9, SOLUSDT 1.6, and BTCUSDT's first one after the recorder's start qualified at 12:15 UTC on
27 Dec — after his screenshot. So the recorder was not shown to be at fault. But the terminal drew the lines of an OPEN
plan only, and a plan is open for 15 hours at most (most end sooner: unfilled, stopped, invalidated): a chart looked at
between two plans showed no line at all.

THE CHANGE IS ON THE SCREEN ONLY. The engine `zigzag-live-v1`, its rule, the recorder and the stored rows are untouched.
When no plan is open, the newest ENDED plan that became known in the last 48 hours (by the answer's own clock, not the
browser's) is drawn in grey with how it ended. An open plan always wins. Older than 48 hours: nothing, as before.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "app" / "templates" / "dash" / "cryptohunter" / "_terminal_zigzag.js"


def _fn(src: str, name: str) -> str:
    start = src.index("function " + name + "(")
    depth, i = 0, src.index("{", start)
    while True:
        depth += src[i] == "{"
        depth -= src[i] == "}"
        i += 1
        if depth == 0:
            return src[start:i]


def test_the_source_says_what_is_drawn_and_the_engine_is_not_touched():
    src = JS.read_text()
    assert "var ZZ_KEEP_H = 48;" in src and "function zzLast(d)" in src
    last = _fn(src, "zzLast")
    assert "zzPlan(d)" in last and "d.as_of" in last and "known_time" in last and "Date.now" not in last and "new Date()" not in last
    apply = _fn(src, "zzApply")
    assert "zzLast(d)" in apply and "ZZ ended " in apply and "ZZ_OLD" in apply and "ZZ PAPER " in apply
    legend = src[src.index("function zzLegend"):src.index("function zzPaint")]
    assert "newest PAPER plan ENDED" in legend and "not an open plan" in legend
    # display only: one reading, as before, and no rule file of the study changed its numbers
    assert src.count("fetch(") == 1
    from cryptohunter import study_zigzag as zz

    assert (zz.ENGINE, zz.ZZ_HORIZON, zz.ZZ_WARMUP, zz.ZZ_MIN_PIVOTS_BEFORE, zz.ZZ_ZONE, zz.ZZ_SL_ATR) == ("zigzag-live-v1", 60, 150, 4, (0.5, 0.618), 0.5)
    assert zz.VARIANTS == {"BTCUSDT": 3.0, "ETHUSDT": 1.5, "SOLUSDT": 2.5}


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed here")
def test_which_plan_is_drawn_in_each_case():
    src = JS.read_text()
    code = "var ZZ_KEEP_H = 48;\n" + _fn(src, "zzPlan") + "\n" + _fn(src, "zzLast") + """
var t = 1798370100, iso = new Date(t * 1000).toISOString();
function plan(id, age_h, status) { return {plan_id: id, known_time: t - age_h * 3600, status: status, exit_kind: status, entry: 1, sl: 0.9, tp1: 1.1, tp2: 1.2}; }
var cases = {
  open_wins: {as_of: iso, plans_open: [plan('o', 1, 'WAITING_FOR_ENTRY')], plans_recent: [plan('r', 2, 'UNFILLED')]},
  ended_1h: {as_of: iso, plans_open: [], plans_recent: [plan('r', 1, 'UNFILLED'), plan('older', 5, 'SL')]},
  ended_47h: {as_of: iso, plans_open: [], plans_recent: [plan('r', 47, 'SL')]},
  ended_49h: {as_of: iso, plans_open: [], plans_recent: [plan('r', 49, 'SL')]},
  none: {as_of: iso, plans_open: [], plans_recent: []},
  not_recorded: {error: 'NOT RECORDED', plans_open: [], plans_recent: [plan('r', 1, 'SL')]},
  no_clock: {plans_open: [], plans_recent: [plan('r', 1, 'SL')]},
  nothing: null
};
var out = {};
Object.keys(cases).forEach(function (k) { var o = zzPlan(cases[k]), l = zzLast(cases[k]); out[k] = [o ? o.plan_id : null, l ? l.plan_id : null]; });
console.log(JSON.stringify(out));
"""
    got = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True, timeout=30).stdout)
    assert got == {"open_wins": ["o", None],            # an open plan is drawn; the ended one is not drawn beside it
                   "ended_1h": [None, "r"],             # the NEWEST ended plan, not an older one
                   "ended_47h": [None, "r"], "ended_49h": [None, None],
                   "none": [None, None], "not_recorded": [None, None],
                   "no_clock": [None, None],            # no time in the answer: nothing is assumed fresh
                   "nothing": [None, None]}
