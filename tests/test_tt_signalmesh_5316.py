"""5.316 — the Trading Terminal: SIGNALMESH, the one indicator with this name (rule `signalmesh-pb-v1`).

Shyam, 31 Dec 2026: "No need build counter if possible you can build smc indicator ... you should read all apps and
main terminal indicator performance then make new one indicator with only signalmash name indicator sir".

What the record said (read on 31 Dec 2026, in the 5.316 entry of docs/CHANGELOG.md): no order-block or sweep rule
has a measured edge in this system's own tests; the with-trend PULLBACK is the one signal type whose direction was
right more often than not, and it lost by being entered late with a market order. So the indicator is that rule,
shown as a LIMIT plan from the bar it arms on. These tests hold the rule to its words:
* with the trend only, and the H1 trend read from COMPLETED H1 bars;
* armed once, every number frozen; the forming bar changes nothing; a state never goes back;
* the Asia target, the room rule, the 24-bar level, the 90-bar life, the cancel on a trend that is gone;
* no clock, no plan; a timeframe the rule is not defined on, no plan;
* display only: its row offers a ticket only while WAITING, and nothing in it sends.
Nothing in this file is order code, and no result of the rule is counted anywhere: it is UNTESTED.
"""
from __future__ import annotations

import random

import pytest

from tests.test_tt_plan_5313 import NODE, STUBS, _run, _src

pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")
OFF = 7200            # the broker's clock two hours ahead of UTC, as a stand-in


def _walk(seed: int, count: int = 500, drift: float = 0.0, step: int = 900, t0: int = 1_800_000_000) -> list:
    rnd, px, out = random.Random(seed), 100.0, []
    for k in range(count):
        o = px; c = o + rnd.uniform(-1, 1) + drift; h = max(o, c) + rnd.uniform(0, 0.6); low = min(o, c) - rnd.uniform(0, 0.6); px = c
        out.append({"time": t0 + step * k, "open": round(o, 2), "high": round(h, 2), "low": round(low, 2), "close": round(c, 2)})
    return out


def _said(html: str) -> str:
    """What the legend line SAYS: the text after the chip (the chip's title is the definition, with every word of the rule)."""
    return html.split("SIGNALMESH</span>", 1)[1] if "SIGNALMESH</span>" in html else html


def _page(js: str, bars=None) -> object:
    return _run(js, bars=bars, extra="var REAL_DEFS = STUDY_DEFS;" + STUBS + "STUDY_DEFS.sm = REAL_DEFS.sm; STUDY_DEFS.setups = REAL_DEFS.setups; IND.sm = {on: true}; var NEWS;" + _src("_tt_plan.js"))


# ── 1. when it gives no plan at all ─────────────────────────────────────────────────────────────────────────
def test_no_clock_no_timeframe_no_bars_give_no_plan_and_say_why():
    out = _run("var r = {}; r.clock = TA.signalmesh(bars, 900, null); r.nan = TA.signalmesh(bars, 900, NaN); r.empty = TA.signalmesh(bars, 900, []); r.rows = TA.signalmesh(bars, 900, [[null, 'x']]); r.m5 = TA.signalmesh(bars, 300, 7200); r.h4 = TA.signalmesh(bars, 14400, 7200);"
               "r.few = TA.signalmesh(bars.slice(0, 50), 900, 7200); r.short = TA.signalmesh(bars.slice(0, 120), 900, 7200); return r;", bars=_walk(1))
    for key, why in (("clock", "NO CLOCK"), ("nan", "NO CLOCK"), ("empty", "NO CLOCK"), ("rows", "NO CLOCK"), ("m5", "TIMEFRAME"), ("h4", "TIMEFRAME"), ("few", "FEW BARS"), ("short", "FEW BARS")):
        assert out[key]["plan"] is None and out[key]["last"] is None and out[key]["why"] == why, (key, out[key])
    assert out["clock"]["rule"] == "signalmesh-pb-v1"


# ── 2. the rule, bar by bar, on every prefix of random walks ───────────────────────────────────────────────
CHECK = ("var bad = [], seen = {}, prev = null, armed = 0, took = 0, room = 0, K = {WAITING: {WAITING: 1, VALID: 1, STOPPED: 1, CANCELLED: 1, EXPIRED: 1}, VALID: {VALID: 1, TP1: 1, TP2: 1, STOPPED: 1}, TP1: {TP1: 1, TP2: 1, STOPPED: 1}};"
         "for (var m = 230; m <= bars.length; m++) { var b = bars.slice(0, m), r = TA.signalmesh(b, TF, 7200), p = r.plan;"
         "  var c = b.slice(); c[m - 1] = {time: b[m - 1].time, open: b[m - 1].open, high: b[m - 1].high + 80, low: b[m - 1].low - 80, close: b[m - 1].close - 30};"
         "  if (JSON.stringify(TA.signalmesh(c, TF, 7200)) !== JSON.stringify(r)) bad.push(['the forming bar changed it', m]);"
         "  if (r.last) seen[r.last.state] = 1;"
         "  if (p) { seen[p.state] = 1;"
         "    if (p.armed >= b[m - 1].time) bad.push(['armed on the forming bar', m]);"
         "    var at = null; for (var i = 0; i < m - 1; i++) if (b[i].time === p.armed) at = i; var a = TA.atr(b.slice(0, m - 1), 14)[at], lv = null;"
         "    for (var q = at - 23; q <= at; q++) { var v = p.dir === 1 ? b[q].low : b[q].high; if (lv === null || (p.dir === 1 ? v < lv : v > lv)) lv = v; }"
         "    var hour = Math.floor((p.armed - 7200) / 3600) % 24, mult = hour < 9 ? 1.0 : 1.8, e = lv + p.dir * 0.15 * a, eps = 1e-9;"
         "    if (p.level !== lv || Math.abs(p.entry - e) > eps || Math.abs(p.sl - (lv - p.dir * 1.5 * a)) > eps || Math.abs(p.tp1 - (e + p.dir * mult * a)) > eps || Math.abs(p.tp2 - (e + p.dir * mult * 1.8 * a)) > eps || p.asia !== (hour < 9)) bad.push(['numbers', m]);"
         "    if (p.dir * (b[at].close - e) < 0.4 * a - eps) bad.push(['armed with no room', m]);"
         "    if (Math.abs(p.need - 1.65 / (1.65 + mult) * 100) > 1e-6) bad.push(['need', m, p.need]);"
         "    if (prev && prev.armed === p.armed) { if (JSON.stringify([prev.entry, prev.sl, prev.tp1, prev.tp2, prev.side]) !== JSON.stringify([p.entry, p.sl, p.tp1, p.tp2, p.side])) bad.push(['numbers moved', m]);"
         "      if (!K[prev.state][p.state]) bad.push(['went back', m, prev.state, p.state]); if (prev.touched !== null && prev.touched !== p.touched) bad.push(['touch moved', m]); }"
         "    else { armed++; if (prev && (!r.last || r.last.armed !== prev.armed)) bad.push(['a plan vanished without an end', m]);"
         "      if (prev) { if (prev.state !== 'TP1' || r.last.state !== 'TP1') bad.push(['a plan gave its place before TP1', m, prev.state]); took++; } }"
         "    if (p.state === 'WAITING' && ((p.dir === 1 && (r.h1 !== 'UP' || r.swing !== 'UP')) || (p.dir === -1 && (r.h1 !== 'DOWN' || r.swing !== 'DOWN')))) bad.push(['a plan waits against the trend', m, r.h1, r.swing]);"
         "    if (p.state === 'WAITING' && m - 2 - at > 90) bad.push(['waits past 90 bars', m]); }"
         "  else { if (['NO H1 TREND', 'SWINGS DISAGREE', 'NO ROOM'].indexOf(r.why) < 0) bad.push(['no plan and no reason', m, r.why]); if (r.why === 'NO ROOM') room++; }"
         "  prev = p; }"
         "return {bad: bad.slice(0, 5), seen: Object.keys(seen).sort(), armed: armed, took: took, room: room};")


@pytest.mark.parametrize("seed,drift,tf", [(3, 0.06, 900), (4, -0.06, 900), (5, 0.03, 1800), (6, -0.04, 3600), (7, 0.0, 900), (8, 0.08, 900)])
def test_the_rule_bar_by_bar(seed, drift, tf):
    out = _run(CHECK.replace("TF", str(tf)), bars=_walk(seed, drift=drift, step=tf))
    assert out["bad"] == [], out
    if drift:
        assert out["armed"] >= 3, out


def test_across_the_walks_every_state_is_met():
    seen, took, room = set(), 0, 0
    for seed, drift in ((3, 0.06), (4, -0.06), (8, 0.08), (9, 0.1), (10, -0.09), (11, 0.05), (12, 0.02)):
        out = _run(CHECK.replace("TF", "900"), bars=_walk(seed, drift=drift)); seen |= set(out["seen"]); took += out["took"]; room += out["room"]
        assert out["bad"] == [], (seed, out)
    assert room > 0, "the room rule is met at least once: with the trend, and price already on the level, there is no plan"
    assert seen == {"WAITING", "VALID", "TP1", "TP2", "STOPPED", "CANCELLED", "EXPIRED"}, seen
    assert took > 0, "a plan that reached TP1 gives its place to the next one: met at least once"


def test_each_bar_is_converted_by_its_own_season():
    """One number cannot convert a series that crosses a season change. The rows are looked up PER BAR: with the change
    put in the middle of the bars, every plan's session is the one of ITS side of the change."""
    bars = _walk(8, drift=0.08); mid = bars[350]["time"]
    out = _run("var rows = [[null, 7200], [%d, 28800]], bad = [], n = [0, 0], same = TA.signalmesh(bars, 900, [[null, 7200]]), one = TA.signalmesh(bars, 900, 7200);"
               "for (var m = 230; m <= bars.length; m++) { var r = TA.signalmesh(bars.slice(0, m), 900, rows); [r.plan, r.last].forEach(function (p) { if (!p) return; var late = p.armed >= %d, h = Math.floor((p.armed - (late ? 28800 : 7200)) / 3600) %% 24;"
               "  n[late ? 1 : 0]++; if (p.asia !== (h < 9)) bad.push([m, p.armed]); }); }"
               "return {bad: bad.slice(0, 3), n: n, same: JSON.stringify(same) === JSON.stringify(one)};" % (mid, mid), bars=bars)
    assert out["bad"] == [] and out["n"][0] > 0 and out["n"][1] > 0 and out["same"] is True, out


def test_the_server_gives_the_clock_per_season_and_only_for_the_measured_broker():
    from datetime import datetime, timezone

    from app.services import broker_clock
    from app.services.tt import news

    winter = news.clock_offsets(datetime(2026, 12, 31, 0, 30, tzinfo=timezone.utc))
    assert winter == [[None, 7200]], "no change in the 45 days before 31 Dec 2026: one row"
    autumn = news.clock_offsets(datetime(2026, 11, 20, tzinfo=timezone.utc))
    assert [r[1] for r in autumn] == [10800, 7200] and autumn[0][0] is None
    change = datetime(2026, 11, 1, 6, 0, tzinfo=timezone.utc)                    # the US change of 1 Nov 2026, 06:00 UTC
    assert autumn[1][0] == int(change.timestamp()) + 10800, "the hour that occurs twice belongs to the season before, as wall_to_utc has it"

    def looked_up(rows, wall):
        got = rows[0][1]
        for frm, s in rows[1:]:
            if wall >= frm:
                got = s
        return got
    first = int(datetime(2026, 10, 10, tzinfo=timezone.utc).timestamp())
    for wall in range(first, first + 40 * 86400, 900):                           # every M15 stamp of forty days across the change
        assert looked_up(autumn, wall) == wall - broker_clock.wall_to_utc(wall), wall
    spring = news.clock_offsets(datetime(2026, 3, 20, tzinfo=timezone.utc))
    assert [r[1] for r in spring] == [7200, 10800]
    first = int(datetime(2026, 2, 10, tzinfo=timezone.utc).timestamp())
    gap = int(datetime(2026, 3, 8, 9, 0, tzinfo=timezone.utc).timestamp())      # 09:00 to 10:00 on the broker's clock that day does not exist
    for wall in range(first, first + 38 * 86400, 900):
        if not gap <= wall < gap + 3600:
            assert looked_up(spring, wall) == wall - broker_clock.wall_to_utc(wall), wall
    import inspect
    src = inspect.getsource(news.for_symbol)
    assert '"offsets": clock_offsets(now) if known else None,' in src, "a broker whose clock was not measured gets no offsets: NOT KNOWN"


HAND = ("var m = MM, r0 = TA.signalmesh(bars.slice(0, m), 900, 7200), p = r0.plan, d = p.dir, E = p.entry, S = p.sl, T1 = p.tp1, T2 = p.tp2, t0 = bars[m - 2].time;"
        "function run(seq) { var b = bars.slice(0, m - 1), k = 1; seq.concat([[E, E]]).forEach(function (x) { var adv = x[0], fav = x[1]; b.push({time: t0 + 900 * k++, open: E, high: d === 1 ? fav : adv, low: d === 1 ? adv : fav, close: E}); });"
        "  var r = TA.signalmesh(b, 900, 7200), q = r.plan && r.plan.armed === p.armed ? r.plan : r.last && r.last.armed === p.armed ? r.last : null; return q ? q.state : 'GONE'; }"
        "var tiny = Math.abs(E - S) / 100, touch = [E, E + d * tiny];"
        "return {start: p.state, side: p.side, short: run([[E + d * tiny, E + d * 2 * tiny]]), touch: run([touch]),"
        " touchAndStop: run([[S - d * tiny, T2 + d * tiny]]), touchAndTarget: run([[E, T1 + d * tiny]]), bothLater: run([touch, [S - d * tiny, T2 + d * tiny]]),"
        " tp1: run([touch, [E, T1 + d * tiny]]), tp2: run([touch, [E, T1 + d * tiny], [E, T2 + d * tiny]]), straightTp2: run([touch, [E, T2 + d * tiny]]),"
        " tp1ThenStop: run([touch, [E, T1 + d * tiny], [S - d * tiny, E]]), stop: run([touch, [S, E]])};")


@pytest.mark.parametrize("seed,drift,m,side", [(3, 0.06, 241, "BUY"), (4, -0.06, 239, "SELL")])
def test_the_walk_of_one_plan_by_hand(seed, drift, m, side):
    """A plan that WAITS at the end of a walk, then bars made by hand. The stop is read before any target; the bar of
    the touch counts the stop and no target; the forming bar (the last one given) counts nothing."""
    out = _run(HAND.replace("MM", str(m)), bars=_walk(seed, drift=drift))
    assert out == {"start": "WAITING", "side": side, "short": "WAITING", "touch": "VALID", "touchAndStop": "STOPPED", "touchAndTarget": "VALID", "bothLater": "STOPPED",
                   "tp1": "TP1", "tp2": "TP2", "straightTp2": "TP2", "tp1ThenStop": "STOPPED", "stop": "STOPPED"}, out


def test_the_h1_trend_is_read_from_completed_h1_bars_only():
    """The bars of the hour the newest closed bar is in are changed (their closes far away): the H1 trend the rule read
    for that bar is the same, because it comes from the H1 bar BEFORE. The audit found this very look-ahead in the old backtest."""
    out = _run("var n = 0, bad = []; for (var m = 300; m <= bars.length; m += 3) { var b = bars.slice(0, m), last = b[m - 2], key = Math.floor(last.time / 3600), c = b.map(function (x) { return x; }), touched = 0;"
               "  for (var i = 0; i < m - 2; i++) if (Math.floor(c[i].time / 3600) === key) { c[i] = {time: c[i].time, open: c[i].open, high: c[i].high, low: c[i].low, close: c[i].low}; touched++; }"
               "  if (!touched) continue; n++; if (TA.signalmesh(c, 900, 7200).h1 !== TA.signalmesh(b, 900, 7200).h1) bad.push(m); }"
               "return {n: n, bad: bad.slice(0, 5)};", bars=_walk(3, drift=0.06))
    assert out["bad"] == [] and out["n"] > 30, out


def test_a_plan_is_with_the_trend_and_both_readings_are_needed():
    up, down = _run("return TA.signalmesh(bars, 900, 7200);", bars=_walk(8, drift=0.08)), _run("return TA.signalmesh(bars, 900, 7200);", bars=_walk(10, drift=-0.09))
    assert up["h1"] == "UP" and down["h1"] == "DOWN"
    for r, side in ((up, "BUY"), (down, "SELL")):
        for p in (r["plan"], r["last"]):
            assert p is None or p["side"] == side, (side, p)
    assert (up["plan"] or up["last"]) is not None and (down["plan"] or down["last"]) is not None


def test_the_asia_target_is_the_small_one():
    out = _run("var asia = 0, other = 0, bad = []; for (var m = 230; m <= bars.length; m++) { var r = TA.signalmesh(bars.slice(0, m), 900, 7200); [r.plan, r.last].forEach(function (p) { if (!p) return;"
               "  var h = Math.floor((p.armed - 7200) / 3600) % 24, d = Math.abs(p.tp1 - p.entry) / p.atr; if (h < 9) { asia++; if (Math.abs(d - 1.0) > 1e-6 || !p.asia) bad.push(m); } else { other++; if (Math.abs(d - 1.8) > 1e-6 || p.asia) bad.push(m); } }); }"
               "return {asia: asia, other: other, bad: bad.slice(0, 3)};", bars=_walk(8, drift=0.08))
    assert out["bad"] == [] and out["asia"] > 0 and out["other"] > 0, out


# ── 3. the page ─────────────────────────────────────────────────────────────────────────────────────────────
SM = ("CH.sm = {rule: 'signalmesh-pb-v1', h1: 'UP', swing: 'UP', why: '', close: 101, last: null, plan: {side: 'BUY', dir: 1, state: 'WAITING', level: 99.85, entry: 100, sl: 98.35, tp1: 101.8, tp2: 103.24,"
      " atr: 1, mult: 1.8, asia: false, armed: 900, need: 47.83, touched: null, over: null}}; T = 1000;")


def test_the_legend_says_the_plan_its_payoff_and_that_it_is_untested():
    out = _page(SM + "var r = {}; r.wait = smLegend(); CH.sm.plan.state = 'VALID'; r.valid = smLegend(); CH.sm.last = {side: 'SELL', state: 'STOPPED'}; CH.sm.plan = null; CH.sm.why = 'SWINGS DISAGREE'; CH.sm.swing = 'DOWN'; r.none = smLegend();"
                "CH.sm.why = 'NO CLOCK'; NEWS.data = {clock: null}; r.clock = smLegend(); NEWS.data = null; NEWS.err = ''; r.reading = smLegend(); NEWS.err = 'HTTP 500'; r.err = smLegend(); NEWS.err = ''; CH.sm.why = 'TIMEFRAME'; r.tf = smLegend(); CH.sm = null; r.nul = smLegend(); IND.sm.on = false; r.off = smLegend(); return r;")
    assert "SIGNALMESH" in out["wait"] and "BUY WAITING · entry 100.00 · SL 98.35 · TP1 101.80 · TP2 103.24 · needs 48 % wins" in out["wait"] and "now H1 UP · swings UP" in out["wait"] and "untested" in out["wait"]
    assert "BUY VALID" in out["valid"]
    assert "NO PLAN · now H1 UP · swings DOWN · the chart’s swings are not with the H1 trend · the last plan: SELL STOPPED" in out["none"] and "untested" in out["none"]
    assert "clock against UTC is NOT KNOWN" in out["clock"] and "amber" in out["clock"] and "BUY" not in _said(out["clock"])
    assert "reading the broker’s clock" in _said(out["reading"]) and "NOT KNOWN" not in _said(out["reading"]) and "was not read: HTTP 500" in out["err"]
    assert "shown on M15, M30 and H1" in out["tf"] and "too few closed bars" in out["nul"] and out["off"] == ""


def test_nothing_of_it_is_shown_from_bars_that_are_not_current():
    out = _page(SM + "var lines = function () { var w = []; smLines(function (k, price, c, st, title) { w.push(title + ' ' + price); }); return w; }, r = {};"
                "r.cur = [lines(), setupRows().map(function (x) { return [x.key, x.side, x.state, x.entry, x.note]; })]; T = 70000; r.old = [lines(), smLegend()]; T = 1000; LIVE = false; r.link = [lines(), smLegend()];"
                "LIVE = true; CH.sm.plan.state = 'VALID'; r.valid = lines(); IND.sm.on = false; r.off = [lines(), setupRows().length]; return r;")
    assert out["cur"][0] == ["SignalMesh BUY limit 100", "SignalMesh SL 98.35", "SignalMesh TP1 101.8", "SignalMesh TP2 103.24"]
    assert out["cur"][1] == [["sm", "BUY", "WAITING", 100, "now H1 UP, swings UP; needs 48 % wins at TP1"]]
    for key, words in (("old", "the bars are 71 s old"), ("link", "the link to the broker is not live")):
        assert out[key][0] == [] and "NOT CURRENT" in out[key][1] and words in out[key][1] and "WAITING" not in _said(out[key][1]) and "100" not in _said(out[key][1]), key
    assert out["valid"][0] == "SignalMesh BUY entry 100" and out["off"] == [[], 0]


def test_the_clock_comes_from_the_calendars_answer_or_is_not_known():
    out = _page("var r = []; NEWS.data = null; r.push(smOffset()); NEWS.data = {clock: 'America/New_York+7h', offsets: [[null, 7200]], server_now: 1000 + 7200, now_utc: 1000}; r.push(smOffset());"
                "NEWS.data = {clock: null, offsets: null, now_utc: 1000}; r.push(smOffset()); NEWS.data = {clock: 'x', server_now: 8200, now_utc: 1000}; r.push(smOffset()); NEWS.data = {clock: 'x', offsets: []}; r.push(smOffset()); return r;")
    assert out == [None, [[None, 7200]], None, None, None], "no rows, no clock: one number of now is never stretched over the bars"


def test_the_words_of_the_rule_and_the_wiring():
    d, chart, plan, tabs, ind = _run("return STUDY_DEFS.sm;"), _src("_tt_chart.js"), _src("_tt_plan.js"), _src("_tt_tabs.js"), _src("_tt_indicators.js")
    for words in ("signalmesh-pb-v1", "none of its numbers is a setting", "with the trend only", "completed H1 bars", "the next one may take its place", "the trend NOW", "about 125 H1 bars", "0.15 x ATR(14)", "0.4 x ATR", "1.5 x ATR beyond the level",
                  "00:00 to 09:00 UTC", "CANCELLED", "EXPIRED after 90 bars", "before costs", "entered late with a market order", "NOT measured", "UNTESTED", "never an order"):
        assert words in d, words
    assert "sm: {on: false}" in chart, "OFF until he switches it on, as every study he did not have before"
    assert "CH.sm = IND.sm.on && b.length > 2 ? TA.signalmesh(b, TF_SEC[CH.tf], smOffset()) : null;" in chart, "it reads no setting of the menu: not the swing width, not the Plan's multiples"
    assert "row('SignalMesh: with-trend pullback, entry / SL / TP', IND.sm, '#e2e8f0', null, STUDY_DEFS.sm);" in chart, "no number of it can be typed"
    assert "if (!IND.news.on && !NOTE.open && !IND.sm.on) return;" in plan and "if (IND.sm.on) { indCompute(); tradeLines(); }" in plan
    body = ind[ind.index("    signalmesh: function (b, tfSec, off) {"):ind.index("    // THE PLAN (5.313), on CLOSED bars only:")]
    for word in ("IND.", "UI.", "CH.", "fetch", "Date.now", "Math.random"):
        assert word not in body, "the rule is a pure function of the bars, the timeframe and the clock: " + word
    for name in ("_tt_plan.js", "_tt_tabs.js"):
        src = _src(name); cut = src[src.index("5.316"):] if name == "_tt_plan.js" else src[src.index("COLS.setups = ["):src.index("function tabsInit() {")]
        for word in ("postJSON", "TK.flow.submit", "sendOrder"):
            assert word not in cut[:6000] if name == "_tt_plan.js" else word not in cut, (name, word)
    assert "var plan = r.src === 'plan' || r.src === 'sm';" in tabs and "var can = r.state === 'WAITING'; td._t.disabled = !can;" in tabs
