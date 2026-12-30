"""5.311 — the Trading Terminal's chart: the screen stands still, Support / Resistance, three clocks, and proof of the
structure studies.

Shyam, 30 Dec 2026, with a screenshot of the page: verify the times, BOS / CHoCH, swings without repainting, FVG,
liquidity sweeps; "need to final also here not show supoort registent indicator"; "Also screen sometime dancing".

* DANCING. Reproduced in a browser on the stand-in: when the link went STALE the notice came in as a new line and
  pushed everything below it down by 27 pixels (the chart was resized with it), and the link pill changed its width.
  The two passing notices are now drawn OVER the statistics line, in its place.
* SUPPORT / RESISTANCE was not on this page at all. It is a study of its own now, and its words say it can change.
* THE CLOCK. The time axis is the broker's clock (as in MetaTrader). Three clocks are printed side by side; no offset
  is inferred (one tick cannot tell a clock from an old quote: CLAUDE.md, "a clock needs two witnesses").
* The structure code is run HERE, by node, on bars with known answers and on every prefix of a random walk.
Nothing in this file is order code.
"""
from __future__ import annotations

import json
import random
import re
import shutil
import subprocess
from pathlib import Path

import pytest

TT = Path(__file__).resolve().parents[1] / "app" / "templates" / "dash" / "tt"
NODE = shutil.which("node")


def _src(name: str) -> str:
    return (TT / name).read_text(encoding="utf-8").replace("{% raw %}", "").replace("{% endraw %}", "")


def _run(js: str, bars: list[dict]) -> object:
    """The page's own indicator file, unchanged, with `bars` and a snippet that prints JSON."""
    if NODE is None:
        pytest.skip("node is not installed here: the page's JavaScript cannot be run")
    prog = "const bars = " + json.dumps(bars) + ";\n" + _src("_tt_indicators.js") + "\nconsole.log(JSON.stringify((function () { " + js + " })()));"
    out = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-800:]
    return json.loads(out.stdout)


def _bar(t: int, o: float, h: float, low: float, c: float) -> dict:
    return {"time": t * 300, "open": o, "high": h, "low": low, "close": c, "volume": 100}


def _flat(n: int, start: int = 0, at: float = 100.0) -> list[dict]:
    return [_bar(start + i, at, at + 1, at - 1, at) for i in range(n)]


def _walk(seed: int, n: int = 260) -> list[dict]:
    rnd = random.Random(seed)
    out, p = [], 100.0
    for i in range(n):
        o = p
        c = o + rnd.uniform(-1.2, 1.2)
        out.append(_bar(i, round(o, 2), round(max(o, c) + rnd.uniform(0, 0.8), 2), round(min(o, c) - rnd.uniform(0, 0.8), 2), round(c, 2)))
        p = c
    return out


# ---------------------------------------------------------------- the screen stands still

def test_a_passing_notice_takes_the_place_of_the_statistics_line_and_pushes_nothing():
    html = (TT / "terminal.html").read_text(encoding="utf-8")
    row = re.search(r'<div id="statrow">(.*?)</div></div>', html, re.S)
    assert row, "the statistics line and the passing notices share one place"
    assert 'id="stats"' in row.group(1) and 'id="b-net"' in row.group(1) and 'id="b-link"' in row.group(1)
    assert html.count('id="b-net"') == 1 and html.count('id="b-link"') == 1
    css = re.search(r"#statrow > \.bn \{([^}]*)\}", html)
    assert css and "position: absolute" in css.group(1) and "inset: 0" in css.group(1), "drawn over the line, not as a new line"
    assert re.search(r"#statrow \{[^}]*position: relative", html)
    # the pill keeps its room whether it says LIVE or STALE 12 s
    assert re.search(r"#link-pill \{ min-width: 1\d\dpx; \}", html)
    # one line can cut a long sentence: the whole sentence is in the tooltip
    panels = (TT / "_tt_panels.js").read_text(encoding="utf-8")
    assert "bl.title = lt" in panels and "bn.title = " in panels


def test_the_states_that_last_keep_their_own_lines():
    """Emergency stop, SIMULATED and "order sending is off" change on a decision, not by themselves: they stay lines."""
    html = (TT / "terminal.html").read_text(encoding="utf-8")
    row = re.search(r'<div id="statrow">(.*?)</div></div>', html, re.S).group(1)
    for ident in ("b-emg", "b-sim", "b-exec"):
        assert f'id="{ident}"' in html and f'id="{ident}"' not in row


# ---------------------------------------------------------------- the clock

def test_three_clocks_are_printed_and_no_offset_is_inferred():
    chart = (TT / "_tt_chart.js").read_text(encoding="utf-8")
    body = chart[chart.index("function clocks()"):chart.index("function chartInfo()")]
    assert "newest quote" in body and "UTC" in body and "this computer" in body
    assert "getTimezoneOffset" not in chart, "the broker's clock is never rebuilt from this computer's zone"
    assert not re.search(r"\b(7200|10800|3600)\b", body), "no hour offset is written into the clock line"
    assert "t += clocks();" in chart and "'server time'" in chart


# ---------------------------------------------------------------- the structure studies, run for real

def test_known_answers_a_close_breaks_and_a_wick_sweeps():
    b = _flat(8)
    b[4] = _bar(4, 100, 105, 99, 100)                 # swing high 105, known at bar 7 (width 3)
    b += [_bar(8, 100, 106, 99, 101)]                 # wick above 105, close back inside: a SWEEP, not a break
    b += [_bar(9, 101, 107, 100, 106)]                # close above 105: the break (first one: BOS)
    b += _flat(2, 10, 106.0)                          # one more closed bar and the forming bar
    s = _run("return TA.structure(bars, 3);", b)
    assert [(w["time"], w["hi"], w["price"]) for w in s["swings"] if w["hi"]] == [(4 * 300, True, 105)]
    assert [(k["time"], k["dir"], k["level"]) for k in s["sweeps"]] == [(8 * 300, 1, 105)]
    assert [(k["time"], k["dir"], k["type"], k["level"]) for k in s["breaks"]] == [(9 * 300, 1, "BOS", 105)]


def test_known_answers_a_gap_is_made_by_three_bars_and_is_filled_only_when_traded_through():
    b = _flat(4)
    b += [_bar(4, 100, 104, 100, 104), _bar(5, 104, 108, 103, 108), _bar(6, 108, 110, 106, 109)]      # low 106 > high 104
    b += [_bar(7, 109, 110, 105, 109)]                # into the gap (105), not through it (104)
    b += _flat(2, 8, 109.0)
    s = _run("return TA.structure(bars, 3);", b)
    z = [g for g in s["fvg"] if g["dir"] == 1 and g["bottom"] == 104]
    assert len(z) == 1 and z[0]["top"] == 106 and z[0]["time"] == 5 * 300 and z[0]["filled"] is False
    b2 = b[:-2] + [_bar(8, 109, 109, 103.5, 108)] + _flat(2, 9, 108.0)       # through the whole gap
    z2 = [g for g in _run("return TA.structure(bars, 3);", b2)["fvg"] if g["dir"] == 1 and g["bottom"] == 104]
    assert z2[0]["filled"] is True


@pytest.mark.parametrize("seed", [1, 7, 23])
def test_nothing_drawn_is_ever_changed_and_the_forming_bar_changes_nothing(seed):
    """Every prefix of a random walk = the chart as it stood then. What was drawn stays, as it was, for ever."""
    res = _run("""
      var n = 3, prev = null, bad = [], key = {swings: function (x) { return [x.time, x.hi, x.price, x.label].join('|'); },
        breaks: function (x) { return [x.time, x.dir, x.type, x.level].join('|'); }, sweeps: function (x) { return [x.time, x.dir, x.level].join('|'); },
        fvg: function (x) { return [x.time, x.dir, x.top, x.bottom].join('|'); }, ob: function (x) { return [x.time, x.dir, x.top, x.bottom].join('|'); }};
      for (var k = 12; k <= bars.length; k++) {
        var pre = bars.slice(0, k), s = TA.structure(pre, n), wild = pre.slice(), l = wild[k - 1];
        wild[k - 1] = {time: l.time, open: l.open, high: l.high * 2, low: l.low / 2, close: l.high * 1.9, volume: 1};
        if (JSON.stringify(TA.structure(wild, n)) !== JSON.stringify(s)) bad.push(['forming bar mattered', k]);
        if (JSON.stringify(TA.sr(wild, n)) !== JSON.stringify(TA.sr(pre, n))) bad.push(['forming bar moved a level', k]);
        if (prev) Object.keys(key).forEach(function (part) {
          var now = {}; s[part].forEach(function (x) { now[key[part](x)] = x; });
          prev[part].forEach(function (x) { var y = now[key[part](x)]; if (!y) bad.push(['vanished', part, k]); else if ((x.filled && !y.filled) || (x.broken && !y.broken)) bad.push(['went back', part, k]); });
        });
        prev = s;
      }
      return {bad: bad.slice(0, 5), swings: prev.swings.length, breaks: prev.breaks.length, fvg: prev.fvg.length};
    """, _walk(seed))
    assert res["bad"] == []
    assert res["swings"] > 10 and res["breaks"] > 5, "the walk must really exercise the code"


# ---------------------------------------------------------------- support / resistance

def test_support_and_resistance_are_groups_of_swings_on_the_right_side_of_the_last_close():
    b = _flat(40)
    for i, price in ((5, 110.0), (14, 110.2), (23, 109.9)):          # three swing highs close together
        b[i] = _bar(i, 100, price, 99, 100)
    b[31] = _bar(31, 100, 101, 90.0, 100)                             # one swing low alone
    out = _run("return TA.sr(bars, 3);", b)
    res = [z for z in out if z["kind"] == "resistance" and z["touches"] == 3]
    assert len(res) == 1 and res[0]["strength"] == "strong" and res[0]["low"] == 109.9 and res[0]["high"] == 110.2 and res[0]["time"] == 5 * 300
    sup = [z for z in out if z["kind"] == "support"]
    assert [(z["level"], z["touches"], z["strength"]) for z in sup] == [(90.0, 1, "weak")]


def test_a_level_changes_side_when_price_closes_through_it_and_the_words_say_it_can_change():
    b = _flat(40)
    for i, price in ((5, 110.0), (14, 110.2)):
        b[i] = _bar(i, 100, price, 99, 100)
    assert [z["kind"] for z in _run("return TA.sr(bars, 3);", b) if z["touches"] == 2] == ["resistance"]
    b2 = b[:-1] + [_bar(39, 100, 121, 100, 120), _bar(40, 120, 121, 119, 120)]        # a closed bar far above the level
    assert [z["kind"] for z in _run("return TA.sr(bars, 3);", b2) if z["touches"] == 2] == ["support"]
    ind = (TT / "_tt_indicators.js").read_text(encoding="utf-8")
    words = re.search(r"\n    sr: '([^\n]*)'\n", ind).group(1)
    assert "CAN CHANGE LATER" in words and "0.3 x ATR(14)" in words and "last closed bar" in words
    chart = (TT / "_tt_chart.js").read_text(encoding="utf-8")
    assert "can change'" in chart and "row('Support / Resistance', IND.sr" in chart and "sr: {on: false}" in chart


def test_too_few_bars_draw_no_level_rather_than_a_guess():
    assert _run("return TA.sr(bars, 3);", _flat(10)) == []
