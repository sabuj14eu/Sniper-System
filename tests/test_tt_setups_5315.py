"""5.315 — the Trading Terminal: a SETUP for each study that is switched on, the ZigZag's forming leg, multiples per symbol.

Shyam, 30 Dec 2026: "All those indicator when select then should show entry (Valid, waiting,) sl, tp sir other wishe
this will nothing help me also need zigzag line confirmation every line try to advance if possible" and "I think rule
should different as different asset is it sir."

What these tests hold:
* ONE rule shape for four studies, and it is the Plan's own walk: a setup's numbers are fixed at the bar its level
  was formed on, its state only moves forward, the forming bar changes nothing;
* VALID means "the entry was reached and neither the stop nor TP1 since" and nothing more;
* a setup is shown only for a study that is switched on, and only from bars that are current;
* "Ticket" is offered only while the entry has not been reached, fills the ordinary ticket, and sends nothing;
* the ZigZag's forming leg is drawn apart from its confirmed points and never among them;
* the three ATR multiples can be a symbol's own; no number per asset is invented by the page.
Nothing in this file is order code.
"""
from __future__ import annotations

import json
import random

import pytest

from tests.test_tt_plan_5313 import NODE, STUBS, TT, _run, _src

pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")
K = "{sl: 1.5, tp1: 1, tp2: 1.8}"


def _bars(seed: int, count: int = 300, vol: float = 1.0) -> list:
    rnd, px, out = random.Random(seed), 100.0, []
    for k in range(count):
        o = px; c = o + rnd.uniform(-vol, vol); h = max(o, c) + rnd.uniform(0, 0.6 * vol); low = min(o, c) - rnd.uniform(0, 0.6 * vol); px = c
        out.append({"time": 900 * (k + 1), "open": round(o, 2), "high": round(h, 2), "low": round(low, 2), "close": round(c, 2)})
    return out


def _page(js: str, bars=None) -> object:
    # the older test's stand-ins name two definitions only: the real words of the setups and of the ZigZag are kept
    return _run(js, bars=bars, extra="var REAL_DEFS = STUDY_DEFS;" + STUBS + "STUDY_DEFS.setups = REAL_DEFS.setups; STUDY_DEFS.zz = REAL_DEFS.zz;" + _src("_tt_plan.js"))


# ── 1. the walk ─────────────────────────────────────────────────────────────────────────────────────────────
def _bar(t, high, low):
    return {"time": t, "open": (high + low) / 2, "high": high, "low": low, "close": (high + low) / 2}


BUY = "{dir: 1, entry: 100, sl: 98.5, tp1: 101, tp2: 101.8}"
PATHS = [
    ("never reached", [(100.9, 100.4), (100.8, 100.2)], "WAITING", None, None),
    ("reached", [(100.9, 100.5), (100.6, 99.8)], "VALID", 2, None),
    ("a target in the bar of the retest is not counted", [(101.5, 99.9)], "VALID", 1, None),
    ("TP1 after the retest", [(100.6, 99.8), (101.2, 100.1)], "TP1", 1, None),
    ("TP2 after the retest", [(100.6, 99.8), (101.9, 100.1)], "TP2", 1, 2),
    ("TP1 then the stop", [(100.6, 99.8), (101.2, 100.1), (100.3, 98.4)], "STOPPED", 1, 3),
    ("the stop in the bar of the retest", [(100.2, 98.4)], "STOPPED", 1, 1),
    ("stop and target in one bar: the stop", [(100.6, 99.8), (102, 98.4)], "STOPPED", 1, 2),
    ("TP1 with no retest", [(101.1, 100.3)], "MISSED", None, 1),
    ("nothing after a finished setup changes it", [(100.6, 99.8), (101.9, 100.1), (100, 90)], "TP2", 1, 2),
]


@pytest.mark.parametrize("name,path,state,touched,over", PATHS, ids=[p[0] for p in PATHS])
def test_the_walk_of_a_buy_and_its_mirror(name, path, state, touched, over):
    bars = [_bar(k + 1, h, low) for k, (h, low) in enumerate(path)] + [_bar(99, 100, 100)]          # the last bar is the forming one
    out = _run("var p = TA.walk(bars, 0, bars.length - 1, " + BUY + ", true); return [p.state, p.touched, p.over];", bars=bars)
    assert out == [state, touched, over], name
    mirror = [_bar(k + 1, 200 - low, 200 - h) for k, (h, low) in enumerate(path)] + [_bar(99, 100, 100)]
    out = _run("var p = TA.walk(bars, 0, bars.length - 1, {dir: -1, entry: 100, sl: 101.5, tp1: 99, tp2: 98.2}, true); return [p.state, p.touched, p.over];", bars=mirror)
    assert out == [state, touched, over], name + " (SELL)"


def test_a_setup_is_not_missed_it_waits_for_the_level():
    """A level price has left starts beyond TP1 more often than not: without the Plan's rule for a break it WAITS, and the retest later counts."""
    bars = [_bar(1, 104, 102), _bar(2, 103, 101.2), _bar(3, 100.6, 99.8), _bar(4, 101.2, 100.1), _bar(99, 100, 100)]
    out = _run("var a = TA.walk(bars.slice(0, 2).concat(bars.slice(4)), 0, 2, " + BUY + ", false), b = TA.walk(bars, 0, 4, " + BUY + ", false), c = TA.walk(bars, 0, 4, " + BUY + ", true);"
               "return [a.state, a.over, b.state, b.touched, c.state, c.over];", bars=bars)
    assert out == ["WAITING", None, "TP1", 3, "MISSED", 1], out


def test_the_forming_bar_is_not_read_by_the_walk():
    bars = [_bar(1, 100.9, 100.4), _bar(2, 100.6, 90)]                      # the forming bar would reach the entry and the stop
    assert _run("return TA.walk(bars, 0, bars.length - 1, " + BUY + ", true).state;", bars=bars) == "WAITING"


@pytest.mark.parametrize("seed", [11, 12, 13, 14, 15, 16])
def test_the_walk_is_the_plans_own_rule(seed):
    """The Plan's confirmed side, walked by TA.walk, ends in the Plan's own state (CONFIRMED is WAITING, IN PLAY is VALID)."""
    out = _run("var n = 3, k = " + K + ", bad = [], seen = {};"
               "for (var m = 40; m <= bars.length; m++) { var b = bars.slice(0, m), pl = TA.plan(b, n, k), br = pl && pl.lastBreak; if (!br) continue;"
               "  var a = TA.atr(b.slice(0, m - 1), 14)[br.i]; if (!(a > 0)) continue;"
               "  var p = TA.walk(b, br.i + 1, m - 1, {dir: br.dir, entry: br.level, sl: br.level - br.dir * k.sl * a, tp1: br.level + br.dir * k.tp1 * a, tp2: br.level + br.dir * k.tp2 * a}, true);"
               "  var side = br.dir === 1 ? pl.buy : pl.sell, map = {WAITING: 'CONFIRMED', VALID: 'IN PLAY'}, mine = map[p.state] || p.state, theirs = side.type ? side.state : side.before;"
               "  seen[mine] = 1; if (mine !== theirs) bad.push([m, mine, theirs]); }"
               "return {bad: bad.slice(0, 4), seen: Object.keys(seen).sort()};", bars=_bars(seed))
    assert out["bad"] == [], out
    assert len(out["seen"]) >= 4, out["seen"]


# ── 2. the setups ───────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("seed", [21, 22, 23, 24])
def test_a_setups_numbers_never_change_and_its_state_only_moves_forward(seed):
    out = _run("var n = 3, k = " + K + ", prev = {}, bad = [], count = {}, states = {};"
               "var next = {WAITING: {WAITING: 1, VALID: 1, STOPPED: 1, TP1: 1, TP2: 1}, VALID: {VALID: 1, TP1: 1, TP2: 1, STOPPED: 1}, TP1: {TP1: 1, TP2: 1, STOPPED: 1}, TP2: {TP2: 1}, STOPPED: {STOPPED: 1}};"
               "for (var m = 30; m <= bars.length; m++) { var b = bars.slice(0, m), su = TA.setups(b, n, k); if (!su) continue;"
               "  su.list.forEach(function (p) { count[p.src] = (count[p.src] || 0) + 1; states[p.state] = 1; if (!next[p.state]) bad.push(['a state the setups do not have', m, p.src, p.state]);"
               "    if (p.since >= b[m - 1].time) bad.push(['formed on the forming bar', m, p.src]);"
               "    if (!(p.atr > 0) || Math.abs(p.sl - (p.entry - p.dir * k.sl * p.atr)) > 1e-9 || Math.abs(p.tp1 - (p.entry + p.dir * k.tp1 * p.atr)) > 1e-9 || Math.abs(p.tp2 - (p.entry + p.dir * k.tp2 * p.atr)) > 1e-9) bad.push(['numbers', m, p.src]);"
               "    var o = prev[p.src]; if (o && !p.moves && o.since === p.since && o.entry === p.entry) {"
               "      if (o.sl !== p.sl || o.tp1 !== p.tp1 || o.tp2 !== p.tp2 || o.side !== p.side) bad.push(['changed', m, p.src]);"
               "      if (!next[o.state][p.state]) bad.push(['went back', m, p.src, o.state, p.state]);"
               "      if (o.touched !== null && o.touched !== p.touched) bad.push(['touched moved', m, p.src]); if (o.over !== null && o.over !== p.over) bad.push(['over moved', m, p.src]); }"
               "    prev[p.src] = p; });"
               "  var c = b.slice(); c[m - 1] = {time: b[m - 1].time, open: b[m - 1].open, high: b[m - 1].high + 50, low: b[m - 1].low - 50, close: b[m - 1].close + 20};"
               "  if (JSON.stringify(TA.setups(c, n, k).list) !== JSON.stringify(su.list)) bad.push(['the forming bar changed a setup', m]); }"
               "return {bad: bad.slice(0, 5), count: count, states: Object.keys(states).sort()};", bars=_bars(seed))
    assert out["bad"] == [], out
    assert set(out["count"]) == {"fvg", "ob", "lq", "fib"} and min(out["count"].values()) > 50, out["count"]
    assert out["states"] == ["STOPPED", "TP1", "TP2", "VALID", "WAITING"], out["states"]


@pytest.mark.parametrize("seed", [31, 32, 33])
def test_each_setup_stands_on_its_own_studys_newest_level(seed):
    out = _run("var n = 3, k = " + K + ", bad = [], seen = {}, gone = 0;"
               "for (var m = 60; m <= bars.length; m += 7) { var b = bars.slice(0, m), s = TA.structure(b, n), su = TA.setups(b, n, k, s), by = {}; su.list.forEach(function (p) { by[p.src] = p; seen[p.src + p.side] = 1; });"
               "  var z = s.fvg[s.fvg.length - 1]; if (z && by.fvg && (by.fvg.dir !== z.dir || by.fvg.entry !== (z.dir === 1 ? z.top : z.bottom) || by.fvg.top !== z.top || by.fvg.bottom !== z.bottom || by.fvg.gone !== z.filled)) bad.push(['fvg', m]);"
               "  if (!!z !== !!by.fvg) bad.push(['fvg missing', m]);"
               "  var o = s.ob[s.ob.length - 1]; if (o && by.ob && (by.ob.dir !== o.dir || by.ob.top !== o.top || by.ob.bottom !== o.bottom || by.ob.zoneTime !== o.time || by.ob.entry !== (o.dir === 1 ? o.top : o.bottom) || by.ob.gone !== o.broken)) bad.push(['ob', m]);"
               "  su.list.forEach(function (p) { if (p.gone) { gone++; if (p.state === 'WAITING') bad.push(['gone and still waiting', m, p.src]); } });"
               "  if (!!o !== !!by.ob) bad.push(['ob missing', m]);"
               "  var w = s.sweeps[s.sweeps.length - 1]; if (w && by.lq && (by.lq.dir !== -w.dir || by.lq.entry !== w.level || by.lq.since !== w.time)) bad.push(['lq', m]);"
               "  var f = TA.fib(TA.zigzag(s.swings)); if (f && by.fib && (by.fib.dir !== (f.up ? 1 : -1) || Math.abs(by.fib.entry - f.levels[4].price) > 1e-9 || f.levels[4].r !== 0.618 || !by.fib.moves || by.fib.since !== f.to.time)) bad.push(['fib', m]);"
               "  if (by.fib && by.fib.late !== (by.fib.touched !== null && by.fib.touched < by.fib.known)) bad.push(['late', m]);"
               "  su.list.forEach(function (p) { if (['fvg', 'ob', 'lq', 'fib'].indexOf(p.src) < 0) bad.push(['a study that gives no setup', p.src]); }); }"
               "return {bad: bad.slice(0, 5), seen: Object.keys(seen).sort(), gone: gone};", bars=_bars(seed))
    assert out["bad"] == [], out
    assert len(out["seen"]) >= 6 and out["gone"] > 0, out


def test_too_few_bars_give_no_setup_and_the_words_say_what_valid_is():
    assert _run("return [TA.setups(bars, 3, " + K + "), TA.setups(bars.slice(0, 22), 3, " + K + ")];", bars=_bars(1, 23))[1] is None
    d = _run("return STUDY_DEFS.setups;")
    for words in ("never an order", "ONE rule", "RETEST", "{sl} x ATR(14)", "VALID: it was reached, and neither the stop nor TP1 has been reached since",
                  "it does NOT say the trade wins", "UNTESTED", "Support / resistance gives no setup", "NEWEST level of its study"):
        assert words in d, words


# ── 3. the ZigZag's forming leg ─────────────────────────────────────────────────────────────────────────────
def test_the_forming_leg_runs_from_the_last_confirmed_point_and_reads_closed_bars_only():
    bars = [_bar(k + 1, 10, 9) for k in range(4)] + [_bar(5, 11, 9.5), _bar(6, 10.4, 8), _bar(7, 10.8, 8.6), _bar(8, 30, 1)]
    out = _run("var zz = [{i: 1, hi: false, price: 9}, {i: 4, hi: true, price: 11}], lv = TA.zigzagLive(bars, zz);"
               "var b2 = bars.slice(); b2[6] = {time: 7, open: 10, high: 11.5, low: 8.6, close: 10}; var lv2 = TA.zigzagLive(b2, zz);"
               "return [lv.from.i, lv.to.i, lv.to.price, lv.to.hi, lv.beyond, lv2.beyond, TA.zigzagLive(bars, []), TA.zigzagLive(bars.slice(0, 6), zz), TA.zigzagLive(bars, [{i: 1, hi: false, price: 9}]).to.price];", bars=bars)
    assert out == [4, 5, 8, False, False, True, None, None, 11], out


@pytest.mark.parametrize("seed", [41, 42])
def test_the_forming_leg_is_never_one_of_the_confirmed_points(seed):
    out = _run("var bad = [], n = 0; for (var m = 30; m <= bars.length; m++) { var b = bars.slice(0, m), zz = TA.zigzag(TA.structure(b, 3).swings), lv = TA.zigzagLive(b, zz); if (!lv) continue; n++;"
               "  var last = zz[zz.length - 1]; if (lv.from !== last || lv.to.i <= last.i || lv.to.i > m - 2 || lv.to.hi === last.hi) bad.push(m);"
               "  if (lv.to.price !== (lv.to.hi ? b[lv.to.i].high : b[lv.to.i].low)) bad.push(['price', m]); }"
               "return {bad: bad.slice(0, 4), n: n};", bars=_bars(seed))
    assert out["bad"] == [] and out["n"] > 200, out


# ── 4. the page: rows, lines, legend, the symbol's own multiples ───────────────────────────────────────────
SETUP = ("CH.setups = {close: 101, list: [{src: 'fvg', side: 'BUY', dir: 1, state: 'WAITING', entry: 100, sl: 98.5, tp1: 101, tp2: 101.8, since: 900},"
         " {src: 'ob', side: 'SELL', dir: -1, state: 'VALID', entry: 104, sl: 105.5, tp1: 103, tp2: 102.2, since: 1800, gone: true},"
         " {src: 'fib', side: 'BUY', dir: 1, state: 'TP1', entry: 99, sl: 97.5, tp1: 100, tp2: 100.8, since: 2700, moves: true, late: true}]};"
         "IND.fvg = {on: true}; IND.ob = {on: true}; IND.lq = {on: true}; IND.fib = {on: true}; IND.plan.on = false; T = 1000;")


def test_a_row_is_shown_only_for_a_study_that_is_switched_on():
    out = _page(SETUP + "var all = setupRows().map(function (r) { return [r.key, r.side, r.state, r.entry, r.note]; }); IND.ob.on = false; IND.fib.on = false;"
                "var some = setupRows().map(function (r) { return r.key; }); CH.setups = null; return [all, some, setupRows()];")
    assert out[0] == [["fvg", "BUY", "WAITING", 100, ""], ["ob", "SELL", "VALID", 104, "a bar has closed through the block: the chart no longer draws it"],
                      ["fib", "BUY", "TP1", 99, "moves when the last ZigZag point moves; the entry was reached BEFORE the swing was confirmed"]]
    assert out[1] == ["fvg"] and out[2] == []


def test_the_plans_two_sides_stand_in_the_same_words():
    plan = ("CH.plan = {close: 99, buy: {side: 'BUY', dir: 1, state: '%s', level: 102, entry: 102, sl: 100.5, tp1: 103, tp2: 103.8, since: 900}, sell: {side: 'SELL', dir: -1, state: 'NO LEVEL'}};"
            "IND.plan.on = true; return setupRows().map(function (r) { return [r.key, r.state, r.note]; });")
    assert _page(plan % "WAIT") == [["planBUY", "NOT CONFIRMED", "only after a bar CLOSES above 102.00; a preview until then"]]
    assert _page(plan % "CONFIRMED") == [["planBUY", "WAITING", ""]]
    assert _page(plan % "IN PLAY") == [["planBUY", "VALID", ""]]
    assert _page(plan % "STOPPED") == [["planBUY", "STOPPED", ""]]


def test_setups_are_drawn_and_named_only_from_bars_that_are_current():
    out = _page(SETUP + "var r = {}, lines = function () { var w = []; setupLines(function (k, price, c, st, title) { w.push(title + ' ' + price); }); return w; };"
                "r.none = lines(); CH.shown = 'ob'; r.shown = lines(); r.leg = setupsLegend(); CH.setups.list[0].state = 'STOPPED'; r.leg2 = setupsLegend(); CH.setups.list[0].state = 'WAITING'; CH.shown = 'planBUY'; r.plan = lines(); CH.shown = 'ob';"
                "T = 70000; r.old = [setupsCurrent(), lines(), setupsLegend()]; T = 1000; LIVE = false; r.link = [setupsCurrent(), lines(), setupsLegend()];"
                "LIVE = true; IND.ob.on = false; r.off = lines(); return r;")
    assert out["none"] == [] and out["plan"] == [] and out["off"] == []
    assert out["shown"] == ["OB SELL entry 104", "OB SL 105.5", "OB TP1 103", "OB TP2 102.2"]
    assert "FVG BUY WAITING 100.00" in out["leg"] and "OB SELL VALID 104.00" in out["leg"] and "FIB BUY TP1 99.00" in out["leg"] and "untested" in out["leg"]
    assert "FVG" not in out["leg2"] and "1 over" in out["leg2"] and "OB SELL VALID" in out["leg2"], "a setup that is over is counted on the chart and read in the tab"
    for key, words in (("old", "the bars are 71 s old"), ("link", "the link to the broker is not live")):
        cur, lines, leg = out[key]
        assert cur is False and lines == [] and "NOT CURRENT" in leg and words in leg and "WAITING" not in leg, key


def test_the_three_multiples_can_be_a_symbols_own_and_no_number_is_made_up():
    out = _page("var r = {}; r.def = planK(); UI.pk = {XAGUSD: {sl: 2, tp1: 1.2, tp2: 2.4}}; r.other = planK(); CH.sym = 'XAGUSD'; r.own = planK(); r.words = defOf('setups').slice(0, 2000);"
                "UI.pk.XAGUSD = {sl: 2}; r.broken = planK(); return r;")
    assert out["def"] == {"sl": 1.5, "tp1": 1, "tp2": 1.8, "own": False} and out["other"] == out["def"]
    assert out["own"] == {"sl": 2, "tp1": 1.2, "tp2": 2.4, "own": True}
    assert "the stop is 2 x ATR(14)" in out["words"] and "1.2 and 2.4 x ATR(14)" in out["words"]
    assert out["broken"] == out["def"], "a half-stored choice is not used: the default is"
    page = _src("_tt_plan.js")
    assert "XAUUSD" not in page and "XAGUSD" not in page and "US100" not in page, "no asset is named in the page's rules: a number per asset comes from the person or from evidence"


def test_the_zigzag_says_what_is_confirmed_and_what_is_not():
    out = _page("IND.zz = {on: true}; CH.bars = new Array(40); CH.zz = {points: [{i: 10, hi: false, price: 95}, {i: 30, hi: true, price: 104}], live: {to: {hi: false, price: 99.5}, beyond: true}};"
                "var a = zzLegend(); CH.zz.live = null; var b = zzLegend(); IND.zz.on = false; return [a, b, zzLegend()];")
    assert "last HIGH 104.00 confirmed (8 bars ago) · forming down to 99.50, NOT confirmed · price is past the last point: it will move" in out[0]
    assert "NOT confirmed" not in out[1].split("</span>")[1] and "last HIGH 104.00 confirmed" in out[1] and out[2] == ""


def test_the_tab_offers_the_ticket_only_while_the_entry_is_not_reached_and_sends_nothing():
    tabs, chart, plan = _src("_tt_tabs.js"), _src("_tt_chart.js"), _src("_tt_plan.js")
    assert "['setups', 'Setups']" in tabs
    assert "if (r && r.state === 'WAITING' && setupsCurrent()) planToTicket({side: r.side, entry: r.entry, sl: r.sl, tp1: r.tp1});" in tabs
    assert "var can = r.state === 'WAITING'; td._t.disabled = !can;" in tabs
    assert "var srows = setupsCurrent() ? setupRows() : [];" in tabs, "no row from bars that are not current"
    assert "it does not say the trade wins" in tabs and "UNTESTED" in tabs and "body.insertBefore(TB.bar.words, TB.table.el)" in tabs, "the words stand above the rows, where a phone shows them whole"
    body = tabs[tabs.index("COLS.setups = ["):tabs.index("function tabsInit() {")]
    for word in ("postJSON", "fetch(", "TK.flow.submit", "sendOrder", "/order"):
        assert word not in body, word
    assert chart.count("CH.shown = null;") == 2, "a setup shown on one symbol or timeframe is not shown on the next: both places that empty the bars forget it"
    assert "CH.setups = TA.setups(b, n, planK(), s);" in chart and "lineOpt('#22d3ee', {lineStyle: 2})" in chart
    fill = plan[plan.index("function planToTicket(p) {"):plan.index("// ── the calendar's events")]
    assert "submit" not in fill and "post" not in fill.lower(), "the ticket is filled; its own Send button is the only way out"
