"""5.313 — the Trading Terminal: the broker's DATED contract names, the PLAN study, the note, the news circles.

Shyam, 30 Dec 2026: "will you update DXY_H7, VIX _F7 but you did not update what i wrote last massage for helping note
and if possible to make one SMC indicator buy or sell all time show with sl , tp and entry and it should update every
time so anytime possble to trade" and "Also do not see tradingview style News circle."

What these tests hold:
* a dated contract is named only when the BROKER'S OWN list holds it, and nothing is made up;
* the plan is two CONDITIONAL plans by fixed rules on CLOSED bars: a confirmed plan's numbers never change, its state
  only moves forward, the forming bar changes nothing, and "buy or sell at every moment" is NOT what it says
  (with no confirmed break it says WAIT);
* a plan is shown as current only while its bars are current;
* a calendar event gets a place on the broker's time axis only through the measured clock rule, only for a broker
  that rule was measured on, and not when a live quote disagrees with it;
* nothing in the page's new file sends an order.
Nothing in this file is order code.
"""
from __future__ import annotations

import json
import random
import shutil
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services.tt import news as N
from app.services.tt import watch as W
from tests._tt_fake import HDR, PREFIX, add_account, enrol, switch_on

ROOT = Path(__file__).resolve().parents[1]
TT = ROOT / "app" / "templates" / "dash" / "tt"
NODE = shutil.which("node")
TODAY = date(2026, 12, 30)
OFFERED = {"XAUUSD", "USTEC", "US30", "EURUSD", "DXY_H7", "VIX_F7", "UST10Y_H7"}


# ── 1. the broker's dated contract names ────────────────────────────────────────────────────────────────────
def test_his_two_names_are_found_in_the_brokers_own_list():
    assert W.broker_name("DXY", OFFERED, TODAY) == "DXY_H7"
    assert W.broker_name("VIX", OFFERED, TODAY) == "VIX_F7"
    assert W.broker_name("UST10Y", OFFERED, TODAY) == "UST10Y_H7"


def test_a_plain_name_the_broker_offers_wins_over_a_dated_one():
    assert W.broker_name("US30", OFFERED | {"US30_H7"}, TODAY) == "US30"
    assert W.broker_name("US100", OFFERED | {"USTEC_H7"}, TODAY) == "USTEC", "a known alias is asked before a contract"


def test_nothing_is_made_up_for_an_asset_the_broker_has_no_contract_of():
    assert W.broker_name("US10Y", OFFERED, TODAY) is None, "the T-note PRICE (UST10Y_H7) is not the YIELD (US10Y)"
    assert W.broker_name("US02Y", OFFERED, TODAY) is None
    assert W.broker_name("DXY", {"DXYZ_H7", "XDXY_H7", "DXY_H", "DXY_7", "DXY-H7"}, TODAY) is None, "only <asset>_<month letter><year>"
    assert W.dated_name("DXY", set(), TODAY) is None


def test_with_several_months_on_the_list_the_nearest_not_yet_past_is_named():
    have = {"DXY_Z6", "DXY_H7", "VIX_F7", "VIX_G7"}
    assert W.broker_name("DXY", have, date(2026, 12, 10)) == "DXY_Z6", "its own month, before the 15th"
    assert W.broker_name("DXY", have, date(2026, 12, 15)) == "DXY_H7", "from the 15th the later contract"
    assert W.broker_name("VIX", have, date(2027, 1, 10)) == "VIX_F7"
    assert W.broker_name("VIX", have, date(2027, 1, 20)) == "VIX_G7"
    assert W.broker_name("VIX", {"VIX_F7"}, date(2027, 1, 20)) == "VIX_F7", "no later contract on the list: the current one stays"
    assert W.broker_name("DXY", have, date(2027, 5, 1)) == "DXY_H7", "only contracts of months gone: the newest, never nothing"


def test_the_month_and_year_a_dated_name_stands_for():
    assert W.contract_month("H", "7", TODAY) == (2027, 3)
    assert W.contract_month("Z", "6", TODAY) == (2026, 12)
    assert W.contract_month("F", "27", TODAY) == (2027, 1)
    assert W.contract_month("H", "0", date(2029, 11, 1)) == (2030, 3), "one digit turns over with the decade"
    assert W.contract_month("Z", "6", date(2027, 2, 1)) == (2026, 12), "last year's December is not 2036"


def test_the_month_rule_is_the_ingests_own_and_no_second_one_is_kept():
    from app.routers.webhooks import _FUTURES_SUFFIX, canonical_symbol
    src = (ROOT / "app" / "services" / "tt" / "watch.py").read_text(encoding="utf-8")
    assert "from app.routers.webhooks import _FUTURES_SUFFIX" in src and "re.compile" not in src
    for name in ("DXY_H7", "VIX_F7"):
        assert _FUTURES_SUFFIX.search(name) and canonical_symbol(name) == name.split("_")[0]
    assert set(W._MONTHS) == set("FGHJKMNQUVXZ") and len(W._MONTHS) == 12


def test_an_unedited_market_watch_gets_the_contract_and_stops_naming_the_asset_as_missing(monkeypatch):
    monkeypatch.setattr(W, "platform_assets", lambda db: ["DXY", "US02Y", "VIX"])
    st = SimpleNamespace(all_symbols=sorted(OFFERED | {"XAGUSD", "GBPUSD", "USDJPY", "US500", "ETHUSD"}))
    out = W.watch_for(None, SimpleNamespace(watch=[]), st)
    assert out["auto"] is True
    assert {"DXY_H7", "VIX_F7"} & set(out["watch"]) or date.today() >= date(2027, 4, 1), "by today's date, on this list"
    assert "US02Y" in out["not_offered"], "an asset with no contract is still NAMED"
    assert "DXY" not in out["watch"] and "VIX" not in out["watch"], "a name with no quote is never put on the list"


def test_an_edited_list_is_the_users_and_a_contract_is_not_swapped_under_it():
    st = SimpleNamespace(all_symbols=["DXY_Z6", "DXY_H7", "XAUUSD"])
    out = W.watch_for(None, SimpleNamespace(watch=["XAUUSD", "DXY_Z6"]), st)
    assert out == {"watch": ["XAUUSD", "DXY_Z6"], "auto": False, "not_offered": [], "known": True}


# ── 2. the plan: the page's own code, run by node ───────────────────────────────────────────────────────────
def _src(name: str) -> str:
    return (TT / name).read_text(encoding="utf-8").replace("{% raw %}", "").replace("{% endraw %}", "")


def _run(js: str, bars: list[dict] | None = None, extra: str = "") -> object:
    if NODE is None:
        pytest.skip("node is not installed here: the page's JavaScript cannot be run")
    prog = ("const bars = " + json.dumps(bars or []) + ";\n" + _src("_tt_indicators.js") + "\n" + extra
            + "\nconsole.log(JSON.stringify((function () { " + js + " })()));")
    out = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=180)
    assert out.returncode == 0, out.stderr[-1200:]
    return json.loads(out.stdout)


def _bar(t: int, o: float, h: float, low: float, c: float) -> dict:
    return {"time": t * 900, "open": o, "high": h, "low": low, "close": c, "volume": 100}


def _base() -> list[dict]:
    """25 closed bars: flat at 100 (no swing can form in a flat run), with ONE swing high of 102 at bar 10."""
    out = [_bar(i, 100, 100.5, 99.5, 100) for i in range(25)]
    out[10] = _bar(10, 100, 102, 99.5, 100)
    return out


K = "{sl: 1.5, tp1: 1, tp2: 1.8}"
BREAK = "b.push({time: 25 * 900, open: 100, high: 103.2, low: 99.8, close: 103, volume: 1});"
# helpers of the scenarios: `add` appends one closed bar, `plan` adds the forming bar and reads the plan
SCEN = ("var b = bars.slice(), t = 26;"
        "function add(h, l, c) { b.push({time: t * 900, open: c, high: h, low: l, close: c, volume: 1}); t++; }"
        "function plan() { var x = b.concat([{time: t * 900, open: 1, high: 999, low: 0.01, close: 500, volume: 1}]); return TA.plan(x, 2, " + K + "); }")


def test_before_any_break_both_sides_wait_and_the_plan_does_not_say_buy_or_sell():
    p = _run("var b = bars.concat([{time: 25 * 900, open: 100, high: 100.5, low: 99.5, close: 100, volume: 1}]); return TA.plan(b, 2, " + K + ");", _base())
    assert p["head"] == "WAIT" and p["lastBreak"] is None
    assert p["buy"]["state"] == "WAIT" and p["buy"]["level"] == 102 and p["buy"]["preview"] is True
    assert p["sell"]["state"] == "NO LEVEL", "a flat run has no swing low: no level is invented"
    assert "entry" not in p["sell"]


def test_a_wick_above_the_level_confirms_nothing_a_close_does():
    wick = _run("var b = bars.slice(); b.push({time: 25 * 900, open: 100, high: 103.2, low: 99.8, close: 101.9, volume: 1});"
                "b.push({time: 26 * 900, open: 1, high: 2, low: 1, close: 1, volume: 1}); return TA.plan(b, 2, " + K + ");", _base())
    assert wick["head"] == "WAIT" and wick["buy"]["state"] == "WAIT"
    p = _run(SCEN + BREAK + "var p = plan(); p.want = TA.atr(b, 14)[25]; return p;", _base())
    buy = p["buy"]
    assert p["head"] == "BUY" and buy["state"] == "CONFIRMED" and buy["preview"] is False
    assert buy["entry"] == 102 and buy["level"] == 102 and buy["since"] == 25 * 900 and buy["type"] == "BOS"
    assert buy["atr"] == pytest.approx(p["want"]), "the ATR of the BREAKING bar"
    assert buy["sl"] == pytest.approx(102 - 1.5 * buy["atr"]) and buy["tp1"] == pytest.approx(102 + buy["atr"]) and buy["tp2"] == pytest.approx(102 + 1.8 * buy["atr"])
    assert buy["touched"] is None and buy["over"] is None


@pytest.mark.parametrize("steps,state", [
    ("add(p.entry + 0.3, p.entry + 0.1, p.entry + 0.2);", "CONFIRMED"),                                    # stays above the entry
    ("add(p.entry + 0.1, p.entry - 0.01, p.entry + 0.05);", "IN PLAY"),                                    # came back to the entry
    ("add(p.tp1 + 0.01, p.entry - 0.01, p.entry + 0.05);", "IN PLAY"),                                     # target in the bar of the retest: not counted
    ("add(p.entry + 0.1, p.entry - 0.01, p.entry + 0.05); add(p.tp1 + 0.01, p.entry + 0.02, p.entry + 0.1);", "TP1"),
    ("add(p.entry + 0.1, p.entry - 0.01, p.entry + 0.05); add(p.tp1 + 0.01, p.entry + 0.02, p.entry + 0.1); add(p.tp2, p.entry + 0.02, p.entry + 0.1);", "TP2"),
    ("add(p.entry + 0.1, p.entry - 0.01, p.entry + 0.05); add(p.tp2 + 1, p.entry + 0.02, p.entry + 0.1);", "TP2"),
    ("add(p.tp1, p.entry + 0.05, p.entry + 0.1);", "MISSED"),                                              # ran away with no retest
    ("add(p.entry + 0.1, p.sl, p.entry + 0.05);", "STOPPED"),                                              # retest and stop in one bar
    ("add(p.entry + 0.1, p.entry - 0.01, p.entry + 0.05); add(p.tp2 + 1, p.sl - 0.01, p.entry + 0.1);", "STOPPED"),   # stop and target in one bar: the stop
    ("add(p.entry + 0.1, p.entry - 0.01, p.entry + 0.05); add(p.tp1 + 0.01, p.entry + 0.02, p.entry + 0.1); add(p.entry + 0.1, p.sl, p.entry + 0.05);", "STOPPED"),
])
def test_the_bars_after_the_break_move_the_state_and_never_the_numbers(steps, state):
    out = _run(SCEN + BREAK + "var p = plan().buy, first = JSON.stringify([p.entry, p.sl, p.tp1, p.tp2, p.atr, p.since]);" + steps +
               "var q = plan(), c = TA.structure(b.concat([b[b.length - 1]]), 2).breaks.length;"
               "var same = q.lastBreak && q.lastBreak.time === 25 * 900 && c === 1;"
               "var x = q.buy.state === 'WAIT' || q.buy.state === 'NO LEVEL' ? null : JSON.stringify([q.buy.entry, q.buy.sl, q.buy.tp1, q.buy.tp2, q.buy.atr, q.buy.since]);"
               "return {state: q.buy.state, head: q.head, same: same, first: first, now: x, over: q.buy.over, before: q.buy.before || null};", _base())
    assert out["same"] is True, "the scenario itself made no second break"
    assert out["state"] == state
    assert out["now"] == out["first"], "a confirmed plan's entry, stop and targets are the breaking bar's, for ever"
    assert out["head"] == ("BUY" if state in ("CONFIRMED", "IN PLAY", "TP1") else "WAIT"), "a plan that is over is not offered as a trade"
    assert (out["over"] is not None) == (state in ("TP2", "MISSED", "STOPPED"))


def test_the_sell_side_is_the_mirror():
    bars = [_bar(i, 100, 100.5, 99.5, 100) for i in range(25)]
    bars[10] = _bar(10, 100, 100.5, 98, 100)
    p = _run(SCEN + "b.push({time: 25 * 900, open: 100, high: 100.2, low: 96.8, close: 97, volume: 1}); var p = plan().sell;"
             "add(p.entry + 0.01, p.entry - 0.1, p.entry - 0.05); add(p.entry - 0.02, p.tp1 - 0.01, p.entry - 0.1); return plan();", bars)
    s = p["sell"]
    assert p["head"] == "SELL" and s["state"] == "TP1" and s["entry"] == 98
    assert s["tp2"] < s["tp1"] < s["entry"] < s["sl"]
    assert p["buy"]["state"] == "NO LEVEL"


def _walk(seed: int, n: int = 320) -> list[dict]:
    rnd = random.Random(seed)
    out, p = [], 100.0
    for i in range(n):
        o = p
        c = o + rnd.uniform(-1.2, 1.2)
        out.append(_bar(i, round(o, 2), round(max(o, c) + rnd.uniform(0, 0.8), 2), round(min(o, c) - rnd.uniform(0, 0.8), 2), round(c, 2)))
        p = c
    return out


@pytest.mark.parametrize("seed", [3, 11, 29, 47])
def test_on_every_prefix_of_a_random_walk_the_plan_keeps_its_word(seed):
    """Bar by bar, as the page would see it: (1) a forming bar changes nothing; (2) while the last break is the same
    one, the confirmed side's numbers are the same and its state never goes back; (3) the geometry and the head agree
    with the states; (4) a waiting level is one no closed bar has closed beyond."""
    out = _run("""
      var bad = [], prev = null, order = {CONFIRMED: 0, 'IN PLAY': 1, TP1: 2, TP2: 3, STOPPED: 3, MISSED: 3}, seen = {}, n = 0;
      for (var len = 40; len <= bars.length; len++) {
        var b = bars.slice(0, len), p = TA.plan(b, 3, {sl: 1.5, tp1: 1, tp2: 1.8});
        if (!p) { bad.push('no plan at ' + len); continue; }
        var alt = b.slice(); alt[len - 1] = {time: b[len - 1].time, open: 5, high: 9999, low: 0.01, close: 7777, volume: 9};
        if (JSON.stringify(TA.plan(alt, 3, {sl: 1.5, tp1: 1, tp2: 1.8})) !== JSON.stringify(p)) bad.push('the forming bar changed the plan at ' + len);
        var live = {CONFIRMED: 1, 'IN PLAY': 1, TP1: 1};
        if (p.head !== (live[p.buy.state] ? 'BUY' : live[p.sell.state] ? 'SELL' : 'WAIT')) bad.push('head at ' + len);
        if (live[p.buy.state] && live[p.sell.state]) bad.push('both sides live at ' + len);
        [p.buy, p.sell].forEach(function (x) {
          seen[x.state] = 1;
          if (x.state === 'NO LEVEL') return;
          var d = x.dir;
          if (!(d * (x.tp2 - x.tp1) > 0 && d * (x.tp1 - x.entry) > 0 && d * (x.entry - x.sl) > 0)) bad.push('geometry at ' + len);
          if (Math.abs(Math.abs(x.entry - x.sl) - 1.5 * x.atr) > 1e-9) bad.push('stop distance at ' + len);
          if (x.state === 'WAIT') {
            n++;
            for (var j = 0; j < len - 1; j++) if (b[j].time > x.levelTime && d * (b[j].close - x.level) > 0) { bad.push('a bar had already closed beyond the waiting level at ' + len); break; }
            if (d * (b[len - 2].close - x.level) > 0) bad.push('the last close is beyond the waiting level at ' + len);
          } else if (!p.lastBreak || p.lastBreak.dir !== d || x.since !== p.lastBreak.time || x.entry !== p.lastBreak.level) bad.push('a confirmed plan is not the last break at ' + len);
        });
        var cur = p.lastBreak && p[p.lastBreak.dir === 1 ? 'buy' : 'sell'];
        if (prev && cur && prev.since === cur.since && cur.since != null && prev.dir === cur.dir && cur.state !== 'WAIT' && cur.state !== 'NO LEVEL') {
          if (JSON.stringify([prev.entry, prev.sl, prev.tp1, prev.tp2]) !== JSON.stringify([cur.entry, cur.sl, cur.tp1, cur.tp2])) bad.push('numbers moved at ' + len);
          if (order[cur.state] < order[prev.state]) bad.push('state went back at ' + len + ': ' + prev.state + ' -> ' + cur.state);
          if (prev.over !== null && (cur.state !== prev.state || cur.over !== prev.over)) bad.push('a finished plan changed at ' + len);
        }
        prev = cur && cur.state !== 'WAIT' && cur.state !== 'NO LEVEL' ? cur : (cur && prev && cur.before ? null : prev && cur && prev.dir === cur.dir && prev.since === (p.lastBreak && p.lastBreak.time) ? prev : null);
      }
      return {bad: bad.slice(0, 6), seen: Object.keys(seen).sort(), waits: n};
    """, _walk(seed))
    assert out["bad"] == [], out["bad"]
    assert out["waits"] > 50 and "WAIT" in out["seen"] and len(out["seen"]) >= 4, out["seen"]


def test_too_few_bars_give_no_plan_rather_than_a_guess():
    assert _run("return TA.plan(bars, 3, " + K + ");", _walk(5, 21)) is None


def test_the_words_of_the_plan_say_what_the_code_does_and_that_it_is_untested():
    ind = (TT / "_tt_indicators.js").read_text(encoding="utf-8")
    d = ind[ind.index("    plan: 'Plan:"):].split("\n")[0]
    for w in ("never an order", "CLOSE beyond", "a wick is not enough", "{sl} x ATR(14)", "{tp1} and {tp2} x ATR(14)", "fixed at the breaking bar",
              "counts as the stop", "in the bar of the retest no target is counted", "MISSED", "preview", "no AI", "UNTESTED"):
        assert w in d, w
    chart = (TT / "_tt_chart.js").read_text(encoding="utf-8")
    assert "plan: {on: true, sl: 1.5, tp1: 1, tp2: 1.8}, news: {on: true}" in chart
    assert "TA.plan(b, n, planK(), s)" in chart, "the plan reads the same structure the marks are drawn from (5.315: its three multiples come from planK, the symbol's own or the default)"


# ── 3. the page's new file: current or not, the lines, the clock's second witness, and no order ─────────────
STUBS = """
var STUDY_DEFS = {plan: 'x {sl} {tp1} {tp2}', news: 'n'}, IND = {plan: {on: true, sl: 1.5, tp1: 1, tp2: 1.8}, news: {on: true}, sw: {n: 3}, sm: {on: false}};
var CH = {sym: 'XAUUSD', tf: 'M15', bars: [], plan: null, age: 1, gotAt: 0, chart: null, redraw: function () {}}, ST = {quotes: {}}, A = {id: 1}, P = '', T = 0, LIVE = true, UI = {};
var UP = 'up', DOWN = 'down', GREY = 'grey';
function now() { return T; } function linkLive() { return LIVE; } function isNum(v) { return typeof v === 'number' && isFinite(v); }
function digitsOf() { return 2; } function fPrice(v) { return isNum(v) ? v.toFixed(2) : '—'; } function fSrv(t) { return 't' + t; } function fAge(s) { return Math.round(s) + ' s'; }
function esc(s) { return String(s); } function barIndex(t) { return t / 900; } function quote() { return null; }
"""
WAITING = "{head: 'WAIT', atr: 1, buy: {side: 'BUY', dir: 1, state: 'WAIT', level: 102, entry: 102, sl: 100.5, tp1: 103, tp2: 103.8, preview: true}, sell: {side: 'SELL', dir: -1, state: 'NO LEVEL'}}"
ACTIVE = ("{head: 'SELL', atr: 1, buy: {side: 'BUY', dir: 1, state: 'WAIT', level: 102, entry: 102, sl: 100.5, tp1: 103, tp2: 103.8, preview: true},"
          " sell: {side: 'SELL', dir: -1, state: 'IN PLAY', level: 98, entry: 98, sl: 99.5, tp1: 97, tp2: 96.2, since: 9, touched: 18, type: 'CHoCH', over: null}}")


def _page(js: str) -> object:
    return _run(js, extra=STUBS + _src("_tt_plan.js"))


def test_a_plan_is_shown_as_current_only_while_its_bars_are():
    out = _page("CH.plan = " + ACTIVE + "; var r = {}, lines = function () { var w = []; planLines(function (k, price, c, st, title) { w.push(title + ' ' + price); }); return w; };"
                "T = 1000; r.fresh = [planCurrent(), planLegend(), lines()];"
                "T = 70000; r.old = [planCurrent(), planLegend(), lines()];"
                "T = 1000; LIVE = false; r.link = [planCurrent(), planLegend(), lines()];"
                "LIVE = true; CH.age = null; r.noage = [planCurrent(), planLegend(), lines()];"
                "CH.age = 1; CH.plan = null; r.none = [planCurrent(), planLegend(), lines()]; return r;")
    cur, leg, lines = out["fresh"]
    assert cur is True and "SELL IN PLAY · entry 98.00 · SL 99.50 · TP1 97.00 · TP2 96.20" in leg and "untested" in leg
    assert lines == ["BUY if close above 102", "plan SELL entry 98", "plan SL 99.5", "plan TP1 97", "plan TP2 96.2"]
    for key, words in (("old", "the bars are 71 s old"), ("link", "the link to the broker is not live"), ("noage", "the bars are of unknown age")):
        cur, leg, lines = out[key]
        assert cur is False and "NOT CURRENT" in leg and words in leg and "entry" not in leg, key
        assert lines == [], "no plan line is drawn from bars that are not current"
    assert out["none"][0] is False and "too few closed bars" in out["none"][1] and out["none"][2] == []


def test_with_no_confirmed_break_the_line_says_wait_and_draws_only_the_level_to_close_beyond():
    out = _page("CH.plan = " + WAITING + "; T = 1000; var w = []; planLines(function (k, price, c, st, title) { w.push([title, price, st]); });"
                "return {leg: planLegend(), w: w, words: planWords(CH.plan.buy, 'M15', 2), none: planWords(CH.plan.sell, 'M15', 2)};")
    assert "WAIT · BUY if a bar closes above 102.00 · SELL: no level" in out["leg"]
    assert out["w"] == [["BUY if close above", 102, 1]], "one dotted line; no entry, stop or target is drawn for a plan that is not confirmed"
    assert "Only after a M15 bar CLOSES above 102.00 (a wick is not enough)" in out["words"] and "preview: fixed only at the break" in out["words"]
    assert "NO LEVEL" in out["none"] and "wait for a new swing" in out["none"]


def test_a_news_circle_needs_a_known_clock_and_a_live_quote_must_not_disagree():
    ev = "[{title: 'a', impact: 'high', utc: 1000, server: 8200}, {title: 'b', impact: 'low', utc: 2000, server: null}]"
    out = _page("var r = {}; NEWS.at = 0; T = 0;"
                "NEWS.data = {clock: null, server_now: null, events: " + ev + "}; r.unknown = [newsClock(), newsDrawn().length];"
                "NEWS.data = {clock: 'c', server_now: 50000, events: " + ev + "}; r.rule = [newsClock(), newsDrawn().length];"
                "ST.quotes = {X: {age_s: 2, time: 50100}}; r.agree = [newsClock(), newsDrawn().length];"
                "ST.quotes = {X: {age_s: 2, time: 53700}}; r.disagree = [newsClock(), newsDrawn().length];"
                "ST.quotes = {X: {age_s: 900, time: 53700}}; r.oldquote = [newsClock(), newsDrawn().length];"
                "ST.quotes = {X: {age_s: 2, time: 50100}}; IND.news.on = false; r.off = newsDrawn().length; IND.news.on = true;"
                "r.bar = [newsAt(9).length, newsAt(8).length]; return r;")
    assert out["unknown"] == ["unknown", 0], "a broker whose clock is not known: no circle"
    assert out["rule"] == ["rule", 1], "the event with no place on the axis is never drawn"
    assert out["agree"] == ["agree", 1]
    assert out["disagree"] == ["disagree", 0], "one hour apart: the circles are withheld, not moved"
    assert out["oldquote"] == ["rule", 1], "a quote that has not changed for minutes is no witness"
    assert out["off"] == 0 and out["bar"] == [1, 0]


def test_the_new_page_file_sends_nothing_and_a_ticket_is_only_filled():
    src = (TT / "_tt_plan.js").read_text(encoding="utf-8")
    for bad in ("postJSON", "'/order", "'/bulk", "X-TT", "ticketSend", "method:", "fetch("):
        assert bad not in src, bad
    assert src.count("getJSON(") == 1 and "getJSON(P + '/news.json?account='" in src
    fill = src[src.index("function planToTicket"):src.index("// ── the calendar's events")]
    assert "ticketOpen({symbol: CH.sym, type: p.side + '_LIMIT', side: p.side})" in fill
    assert "tk-vol" not in fill and "tk-risk" not in fill, "the volume is never set from a plan"
    assert "if (x.state === 'CONFIRMED' && planCurrent())" in src, "only a confirmed, current plan can be put in a ticket"
    page = (TT / "terminal.html").read_text(encoding="utf-8")
    assert page.index('"dash/tt/_tt_chart.js"') < page.index('"dash/tt/_tt_plan.js"') < page.index('"dash/tt/_tt_draw.js"')
    for name in ("news.py", "watch.py"):
        code = (ROOT / "app" / "services" / "tt" / name).read_text(encoding="utf-8")
        assert "orders" not in code.split('"""', 2)[2] and "algo" not in code.split('"""', 2)[2], name


# ── 4. the calendar's events, by the broker's clock ─────────────────────────────────────────────────────────
@pytest.fixture()
def events(client):
    from app.database import SessionLocal
    from app.models.trading import EconomicEvent
    db = SessionLocal()
    made = []

    def add(title, at, symbols, impact="high", **kw):
        e = EconomicEvent(title=title, impact=impact, currency="USD", affected_symbols=symbols, event_time=at, **kw)
        db.add(e); db.commit(); made.append(e.id)

    yield db, add
    db.query(EconomicEvent).filter(EconomicEvent.id.in_(made)).delete(synchronize_session=False)
    db.commit(); db.close()


IC = SimpleNamespace(broker_server="ICMarketsEU-Demo", server="typed by hand")
OTHER = SimpleNamespace(broker_server="SomeBroker-Live", server="ICMarketsEU-Demo")


def test_an_event_is_placed_by_new_york_plus_seven_hours_in_each_season(events):
    db, add = events
    winter = datetime(2026, 12, 30, 13, 30, tzinfo=timezone.utc)
    add("T5313 winter", winter, ["US100", "GOLD"], actual="1", expected="2", previous="3")
    add("T5313 other asset", winter, ["EURUSD"])
    out = N.for_symbol(db, IC, "USTEC", now=winter + timedelta(hours=1))
    mine = [e for e in out["events"] if e["title"].startswith("T5313")]
    assert out["asset"] == "US100" and out["clock"] == "America/New_York+7h"
    assert [e["title"] for e in mine] == ["T5313 winter"], "the broker's name is folded onto the platform's asset; another asset's event is not shown"
    e = mine[0]
    assert e["server"] - e["utc"] == 2 * 3600 and (e["actual"], e["expected"], e["previous"]) == ("1", "2", "3")
    assert out["server_now"] - out["now_utc"] == 2 * 3600
    # the weeks when the US is on summer time and Europe is not: +3h, where a European calendar would say +2h
    march = datetime(2027, 3, 18, 12, 30, tzinfo=timezone.utc)
    add("T5313 march", march, ["DXY"])
    out = N.for_symbol(db, IC, "DXY_H7", now=march)
    e = next(x for x in out["events"] if x["title"] == "T5313 march")
    assert out["asset"] == "DXY" and e["server"] - e["utc"] == 3 * 3600
    july = datetime(2027, 7, 8, 12, 30, tzinfo=timezone.utc)
    add("T5313 july", july, ["GOLD"])
    e = next(x for x in N.for_symbol(db, IC, "XAUUSD", now=july)["events"] if x["title"] == "T5313 july")
    assert e["server"] - e["utc"] == 3 * 3600


def test_for_a_broker_the_rule_was_not_measured_on_the_clock_is_not_known(events):
    db, add = events
    at = datetime(2026, 12, 30, 13, 30, tzinfo=timezone.utc)
    add("T5313 unknown clock", at, ["GOLD"])
    out = N.for_symbol(db, OTHER, "XAUUSD", now=at)
    e = next(x for x in out["events"] if x["title"] == "T5313 unknown clock")
    assert out["clock"] is None and out["server_now"] is None and e["server"] is None and e["utc"] == int(at.timestamp())
    assert N.clock_known(OTHER) is False, "the server the BROKER reports decides, not the name typed on the page"
    assert N.clock_known(IC) is True and N.clock_known(SimpleNamespace(broker_server="", server="")) is False


def test_the_window_and_what_the_calendar_reaches_to(events):
    db, add = events
    now = datetime(2031, 5, 5, 12, 0, tzinfo=timezone.utc)                 # a year the table holds nothing of
    empty = N.for_symbol(db, IC, "XAUUSD", now=now)
    assert empty["events"] == [] and (empty["stored_until"] is None or empty["stored_until"] < empty["now_utc"]), "nothing after now: the page says UNKNOWN"
    add("T5313 in", now + timedelta(days=N.AHEAD_DAYS - 1), ["GOLD"])
    add("T5313 too far", now + timedelta(days=N.AHEAD_DAYS + 1), ["GOLD"])
    add("T5313 too old", now - timedelta(days=N.BACK_DAYS + 1), ["GOLD"])
    out = N.for_symbol(db, IC, "XAUUSD", now=now)
    assert [e["title"] for e in out["events"]] == ["T5313 in"]
    assert out["stored_until"] == int((now + timedelta(days=N.AHEAD_DAYS + 1)).timestamp()) and out["stored_until"] > out["now_utc"]


@pytest.fixture(scope="module")
def tt(client, admin_client):
    switch_on(admin_client)
    fb, bid = enrol(admin_client, "plan bridge")
    fp = next(b for b in admin_client.get(PREFIX + "/accounts.json").json()["bridges"] if b["id"] == bid)["fingerprint"]
    yield {"aid": add_account(admin_client, bid, fp, login="531301")["id"]}
    for key in ("trading_terminal_execution", "trading_terminal"):
        admin_client.post(PREFIX + "/flags", json={"key": key, "on": False}, headers=HDR)


def test_the_route_is_read_only_and_answers_only_for_an_account_of_the_user(tt, admin_client, client):
    r = admin_client.get(PREFIX + "/news.json?account=%s&symbol=XAUUSD" % tt["aid"])
    assert r.status_code == 200
    body = r.json()
    assert body["asset"] == "GOLD" and body["clock"] is None, "the test server is not one whose clock was measured"
    assert set(body) >= {"events", "stored_until", "now_utc", "server_now", "back_days", "ahead_days", "dropped"}
    assert admin_client.get(PREFIX + "/news.json?account=%s" % tt["aid"]).status_code == 400
    assert admin_client.get(PREFIX + "/news.json?account=99999999&symbol=XAUUSD").status_code == 403
    assert admin_client.post(PREFIX + "/news.json?account=%s&symbol=XAUUSD" % tt["aid"], headers=HDR).status_code == 405
    assert client.get(PREFIX + "/news.json?account=%s&symbol=XAUUSD" % tt["aid"], follow_redirects=False).status_code in (302, 303, 401, 403)


def test_the_page_carries_the_plan_file(tt, admin_client):
    html = admin_client.get(PREFIX).text
    for w in ("function planLegend()", "function noteOpen()", "function newsPaint(ctx, w, h)", "plan: function (b, n, k, s)", "Plan and news — display only, untested, never an order"):
        assert w in html, w
    assert "{% raw %}" not in html and "{% endraw %}" not in html
