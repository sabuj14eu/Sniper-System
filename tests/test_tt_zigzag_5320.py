"""5.320 — the Trading Terminal: the ZigZag as MetaTrader draws it, on this chart's own bars.

Shyam, 31 Dec 2026, with a picture of his MetaTrader chart (his NRTR QML EA and MetaTrader's "ZigZag Color" line, blue
up and red down, the turns circled by hand): "HH and HH this ZigZag line not work as like mt5 - zigzag colour line
because this one is my lovely indicator jus look. this picture sould be addtional so alwasyy show trade . this all
indicator should this terminal wishe not store candel sir."

What these tests hold:
* the rule is MetaTrader's (Depth, Deviation in points, Backstep), step for step: the page's code and a second writing of
  the same rule in Python agree on every point of many series;
* a point is always a bar's OWN high or low, highs and lows alternate, and on a clean wave the points are the turns;
* the LAST point is never called final, anywhere it is shown; how often an earlier point changed is the measured number
  the page prints, not a nicer one;
* it is calculated in the browser from the bars on the chart: it reads nothing, stores nothing, and is not order code;
* the older ZigZag (through the swing points) is as it was and still starts switched off.
Nothing in this file is order code.
"""
from __future__ import annotations

import pytest

from tests.test_tt_plan_5313 import NODE, STUBS, TT, _run, _src

pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")

# the same made-up series in node and in Python: one generator, written twice
GEN = """
function rnd(seed) { var s = seed >>> 0; return function () { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; return s / 4294967296; }; }
function series(seed, n, vol) { var r = rnd(seed), px = 2000, out = []; for (var k = 0; k < n; k++) { var o = px, c = o + (r() * 2 - 1) * vol, h = Math.max(o, c) + r() * 0.6 * vol, l = Math.min(o, c) - r() * 0.6 * vol; px = c;
  out.push({time: 900 * (k + 1), open: +o.toFixed(2), high: +h.toFixed(2), low: +l.toFixed(2), close: +c.toFixed(2)}); } return out; }
"""


def _ref(b: list[dict], depth: int, dev: float, back: int, point: float) -> list[tuple]:
    """MetaTrader's rule written a second time, in its own shape: four buffers and a search mode."""
    n = len(b)
    if n < 100:
        return []
    high, low = [k["high"] for k in b], [k["low"] for k in b]
    high_map, low_map, peak, bottom = [0.0] * n, [0.0] * n, [0.0] * n, [0.0] * n
    last_low = last_high = 0.0
    for shift in range(depth - 1, n):
        val = min(low[max(0, shift - depth + 1): shift + 1])
        if val == last_low:
            val = 0.0
        else:
            last_low = val
            if low[shift] - val > dev * point:
                val = 0.0
            else:
                for k in range(back, 0, -1):
                    if low_map[shift - k] != 0 and low_map[shift - k] > val:
                        low_map[shift - k] = 0.0
        low_map[shift] = val if low[shift] == val else 0.0
        val = max(high[max(0, shift - depth + 1): shift + 1])
        if val == last_high:
            val = 0.0
        else:
            last_high = val
            if val - high[shift] > dev * point:
                val = 0.0
            else:
                for k in range(back, 0, -1):
                    if high_map[shift - k] != 0 and high_map[shift - k] < val:
                        high_map[shift - k] = 0.0
        high_map[shift] = val if high[shift] == val else 0.0
    search, last_high, last_low, hp, lp = "first", 0.0, 0.0, 0, 0
    for shift in range(depth - 1, n):
        if search == "first":
            if high_map[shift] != 0:
                last_high, hp, search = high[shift], shift, "bottom"
                peak[shift] = last_high
            if low_map[shift] != 0:
                last_low, lp, search = low[shift], shift, "peak"
                bottom[shift] = last_low
        elif search == "peak":
            if low_map[shift] != 0 and low_map[shift] < last_low and high_map[shift] == 0:
                bottom[lp] = 0.0
                lp, last_low = shift, low_map[shift]
                bottom[shift] = last_low
            if high_map[shift] != 0 and low_map[shift] == 0:
                last_high, hp = high_map[shift], shift
                peak[shift] = last_high
                search = "bottom"
        else:
            if high_map[shift] != 0 and high_map[shift] > last_high and low_map[shift] == 0:
                peak[hp] = 0.0
                hp, last_high = shift, high_map[shift]
                peak[shift] = last_high
            if low_map[shift] != 0 and high_map[shift] == 0:
                last_low, lp = low_map[shift], shift
                bottom[shift] = last_low
                search = "peak"
    out = []
    for i in range(n):
        if bottom[i] != 0:
            out.append((i, False, bottom[i]))
        elif peak[i] != 0:
            out.append((i, True, peak[i]))
    return out


# ── 1. the rule ───────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("depth,dev,back", [(12, 5, 3), (5, 3, 2), (20, 10, 5), (12, 0, 1), (8, 500, 7)])
def test_the_pages_code_and_a_second_writing_of_metatraders_rule_agree_on_every_point(depth, dev, back):
    out = _run("var o = []; for (var s = 1; s <= 12; s++) { var b = series(s, 360, 1 + s % 4); o.push({b: b, z: TA.zigzagMT(b, DEPTH, DEV, BACK, 0.01)}); } return o;"
               .replace("DEPTH", str(depth)).replace("DEV", str(dev)).replace("BACK", str(back)), extra=GEN)
    total = 0
    for case in out:
        want = _ref(case["b"], depth, dev, back, 0.01)
        got = [(p["i"], p["hi"], p["price"]) for p in case["z"]]
        assert got == want
        total += len(got)
    assert total > 100, "the comparison is of real lines, not of empty ones"


def test_a_point_is_a_bars_own_high_or_low_and_highs_and_lows_take_turns():
    out = _run("var o = []; for (var s = 21; s <= 40; s++) { var b = series(s, 300, 2); o.push({b: b, z: TA.zigzagMT(b, 12, 5, 3, 0.01)}); } return o;", extra=GEN)
    for case in out:
        z, b = case["z"], case["b"]
        assert len(z) >= 4
        for q, p in enumerate(z):
            assert p["price"] == (b[p["i"]]["high"] if p["hi"] else b[p["i"]]["low"]) and p["time"] == b[p["i"]]["time"]
            if q:
                assert p["hi"] != z[q - 1]["hi"] and p["i"] > z[q - 1]["i"]
        assert [bool(p.get("moves")) for p in z] == [False] * (len(z) - 1) + [True], "only the last point is said to move"


def test_on_a_clean_wave_the_points_are_the_turns():
    # 20 bars up, 20 bars down, a step of 1; the high of a bar is its level + 0.5 and its low its level - 0.5
    bars, level = [], 100.0
    for k in range(200):
        up = (k // 20) % 2 == 0
        level += 1 if up else -1
        bars.append({"time": 900 * (k + 1), "open": level, "high": level + 0.5, "low": level - 0.5, "close": level})
    z = _run("return TA.zigzagMT(bars, 12, 5, 3, 0.01);", bars=bars)
    tops = [k for k in range(200) if k % 40 == 19]            # the last bar of each rise
    bottoms = [k for k in range(200) if k % 40 == 39]         # the last bar of each fall
    highs, lows = [p["i"] for p in z if p["hi"]], [p["i"] for p in z if not p["hi"]]
    assert highs == tops and lows[-len(bottoms):] == bottoms, (highs, lows)
    assert [p["label"] for p in z if p["hi"]][1:] == ["LH"] * (len(tops) - 1), "equal highs are not HIGHER highs"
    assert [p["label"] for p in z if not p["hi"]][-3:] == ["HL"] * 3


def test_hh_lh_hl_ll_compare_a_point_with_the_point_of_its_own_kind_before_it():
    out = _run("var b = series(7, 400, 3); return TA.zigzagMT(b, 12, 5, 3, 0.01);", extra=GEN)
    prev = {True: None, False: None}
    for p in out:
        before = prev[p["hi"]]
        if before is None:
            assert p["label"] == ("H" if p["hi"] else "L")
        elif p["hi"]:
            assert p["label"] == ("HH" if p["price"] > before else "LH")
        else:
            assert p["label"] == ("LL" if p["price"] < before else "HL")
        prev[p["hi"]] = p["price"]
    assert {"HH", "LH", "HL", "LL"} <= {p["label"] for p in out}


def test_it_needs_a_hundred_bars_as_metatrader_does_and_bad_settings_do_not_break_it():
    out = _run("var b = series(3, 300, 2); return [TA.zigzagMT(b.slice(0, 99), 12, 5, 3, 0.01).length, TA.zigzagMT(b.slice(0, 100), 12, 5, 3, 0.01).length, TA.zigzagMT([], 12, 5, 3, 0.01).length,"
               " TA.zigzagMT(b, 12, 5, 50, 0.01).length, TA.zigzagMT(b, 0, -4, 0, 0).length, TA.zigzagMT(b, 12, 5, 3, undefined).length];", extra=GEN)
    assert out[0] == 0 and out[1] > 0 and out[2] == 0
    assert out[3] > 0 and out[4] > 0 and out[5] > 0, "a Backstep above the Depth, a Depth of 0 and a missing point size are held to a rule that can run"


# ── 2. the last point is not final, and the number printed about it is the measured one ───────────────────────────
def test_what_an_added_bar_changes_is_what_the_page_says():
    out = _run("""
      var hist = {}, cases = 0;
      for (var seed = 1; seed <= 60; seed++) {
        var b = series(seed, 420, 1 + (seed % 5)), prev = null;
        for (var n = 100; n <= b.length; n++) {
          var z = TA.zigzagMT(b.slice(0, n), 12, 5, 3, 0.01);
          if (prev) { var have = {}; z.forEach(function (p) { have[p.i + ':' + p.hi + ':' + p.price] = 1; });
            var gone = 0; for (var q = 0; q < prev.length; q++) if (!have[prev[q].i + ':' + prev[q].hi + ':' + prev[q].price]) gone = Math.max(gone, prev.length - q);
            hist[gone] = (hist[gone] || 0) + 1; cases++; }
          prev = z;
        }
      }
      return {cases: cases, hist: hist};""", extra=GEN)
    hist = {int(k): v for k, v in out["hist"].items()}
    assert out["cases"] == 19200
    deeper = sum(v for k, v in hist.items() if k >= 2)
    assert hist[1] > 1000, "the last point does move: often"
    assert deeper == 4 and max(hist) == 3, hist
    words = _src("_tt_indicators.js")
    assert "the point before the last changed too in 4 of 19,200 added bars" in words, "the page prints the measured number"


def test_the_words_say_what_it_is_and_what_was_not_checked():
    d = _run("return STUDY_DEFS.zzm;")
    for must in ("MetaTrader 5's own \"ZigZag Color\" indicator", "Depth {d}, Deviation {v} points and Backstep {s}", "the bars of THIS chart", "the forming bar too",
                 "THE LAST POINT IS NOT FINAL", "a low is never known at the moment it is made", "looks better in the past than it could have been traded",
                 "NOT compared with a MetaTrader chart", "needs 100 bars"):
        assert must in d, must


def _page(js: str) -> object:
    return _run(js, extra="var REAL_DEFS = STUDY_DEFS;" + STUBS + "STUDY_DEFS.zzm = REAL_DEFS.zzm;" + _src("_tt_plan.js"))


def test_the_legend_never_calls_the_newest_turn_confirmed():
    out = _page("IND.zzm = {on: true, d: 12, v: 5, s: 3}; CH.bars = new Array(140);"
                "CH.zzm = {d: 12, v: 5, s: 3, points: [{i: 90, hi: false, price: 95, label: 'HL'}, {i: 120, hi: true, price: 104, label: 'HH', moves: true}]};"
                "var a = zzmLegend(); CH.zzm.points[1].i = 139; var b = zzmLegend(); CH.zzm.points = []; var c = zzmLegend(); CH.bars = new Array(40); var d = zzmLegend();"
                "IND.zzm.on = false; return [a, b, c, d, zzmLegend(), zzmDef()];")
    a, b, c, d, off, words = out
    assert "ZIGZAG MT 12 / 5 / 3" in a and "newest turn HH 104.00 19 bars ago: NOT final, it moves" in a and "before it HL 95.00" in a
    assert "on the forming bar: NOT final, it moves" in b
    assert "no turn in the loaded bars" in c and "needs 100 bars, 40 are loaded" in d and off == ""
    assert "confirmed" not in (a + b + c + d).lower()
    assert "Depth 12, Deviation 5 points and Backstep 3" in words and "{d}" not in words


# ── 3. where it is drawn, and what it is not ─────────────────────────────────────────────────────────────────
def test_it_is_drawn_from_the_charts_own_bars_in_metatraders_colours_and_the_older_line_is_as_it_was():
    chart, ind, plan = _src("_tt_chart.js"), _src("_tt_indicators.js"), _src("_tt_plan.js")
    assert "zzm: {on: true, d: 12, v: 5, s: 3}" in chart, "MetaTrader's own three numbers; shown until switched off (his word: always show)"
    assert "zz: {on: false}, fib: {on: false}" in chart, "the older ZigZag still starts switched off"
    assert "function zzmPoints(b) { return TA.zigzagMT(b, IND.zzm.d, IND.zzm.v, IND.zzm.s, Math.pow(10, -digitsOf(CH.sym))); }" in chart, "the deviation is in points of THIS symbol"
    assert "var ZZ_UP = '#1e90ff', ZZ_DOWN = '#ff3b30';" in chart
    assert "function zzmLeg(z, i) { for (var q = 0; q < z.length - 1; q++) if (z[q].i === i) return z[q + 1].hi ? ZZ_UP : ZZ_DOWN; return ZZ_UP; }" in chart
    assert "lineOpt(ZZ_UP, {lineWidth: 2, lineStyle: 2})" in chart and "zm(x).slice(-2)" in chart and "zm(x).slice(0, -1)" in chart, "the leg to the last point is dashed and apart"
    assert "text: p.label + (p.moves ? ' ?' : '')" in chart and "color: p.moves ? AMBER" in chart
    assert "'ZigZag as MetaTrader draws it (ZigZag Color)'" in chart and "its last point moves; display only" in chart
    assert "zzLegend() + zzmLegend()" in chart
    old = ind[ind.index("    zigzag: function (swings) {"):ind.index("    // FIBONACCI (5.314)")]
    assert "out[out.length - 1] = p; return; }" in old and "zigzagMT" not in old
    assert "TA.fib(zz)" in chart and "TA.zigzagMT" not in plan, "the Fibonacci study and the setups still stand on the older line: nothing of theirs was moved"


def test_it_reads_nothing_stores_nothing_and_is_not_order_code():
    ind = _src("_tt_indicators.js")
    body = ind[ind.index("    zigzagMT: function (b, depth, dev, back, point) {"):ind.index("    // THE WALK (5.315)")]
    for word in ("fetch(", "XMLHttpRequest", "localStorage", "post(", "document.", "window.", "Date.now", "Math.random"):
        assert word not in body, word
    named = sorted(p.name for p in TT.glob("*") if p.is_file() and ("zzm" in p.read_text(encoding="utf-8") or "zigzagMT" in p.read_text(encoding="utf-8")))
    assert named == ["_tt_chart.js", "_tt_indicators.js", "_tt_plan.js"], named
    root = TT.parents[3]
    for path in list((root / "app" / "services" / "tt").glob("*.py")) + [root / "app" / "routers" / "trade_terminal.py", root / "app" / "models" / "tt.py"] + list((root / "agents" / "terminal_bridge").glob("*.py")):
        text = path.read_text(encoding="utf-8")
        assert "zzm" not in text and "zigzagMT" not in text, path.name


def test_the_served_page_carries_it(client, admin_client):
    from tests._tt_fake import HDR, PREFIX, add_account, enrol, switch_on

    switch_on(admin_client, execution=False)
    try:
        fb, bid = enrol(admin_client, "zigzag bridge 5320")
        fp = next(b for b in admin_client.get(PREFIX + "/accounts.json").json()["bridges"] if b["id"] == bid)["fingerprint"]
        add_account(admin_client, bid, fp, login="75420")                      # 75420: a login of this file alone
        page = admin_client.get(PREFIX)
        assert page.status_code == 200
        assert "zigzagMT: function (b, depth, dev, back, point) {" in page.text and "function zzmLegend()" in page.text and "zzm: {on: true, d: 12, v: 5, s: 3}" in page.text
    finally:
        admin_client.post(PREFIX + "/flags", json={"key": "trading_terminal", "on": False}, headers=HDR)
