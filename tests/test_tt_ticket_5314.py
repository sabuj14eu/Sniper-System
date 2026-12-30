"""5.314 — the Trading Terminal: the ticket follows the chart, a level as a distance, ZigZag, Fibonacci, a click on a
news circle, Market Watch groups.

Shyam, 30 Dec 2026: "But how to set SL , TP did you have plan update rej, Fib and ZigZag line or swing and elite wave
... News ball come but no news show how in tradingview news ball click. Market Watch can make group." and, with a paste
of a refused ticket: "New Order this order should automatic slect current asset page deffalt is it? i am silver chart
but new order show gold".

THE FAULT (reproduced in a browser on the stand-in before the fix): a ticket left open kept its symbol when the chart
went to another one, so silver's 41 and 43 were typed as the stop and the target of a GOLD order. The server refused it.

What these tests hold:
* an open ticket goes to the chart's symbol and its price fields are emptied; a ticket that is being SENT is not touched;
* the chart's price is never put on another symbol's ticket;
* a level typed as a distance is on the right side of the entry for a BUY and for a SELL, and follows the side;
* a level far from the entry is SAID, never refused by the page (the server's rules decide);
* the ZigZag's points before its last never move; the Fibonacci levels are arithmetic on its last leg;
* a Market Watch group is the broker's own folder: none is invented;
* a click opens a news circle only where one was painted.
Nothing in this file is order code, and nothing it tests sends an order.
"""
from __future__ import annotations

import random
import re

import pytest

from tests.test_tt_plan_5313 import NODE, STUBS, TT, _run, _src

pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")


def _page(js: str) -> object:
    return _run(js, extra=STUBS + _src("_tt_plan.js"))


# ── 1. a level as a distance; a far level ──────────────────────────────────────────────────────────────────
def test_a_distance_is_put_on_the_right_side_of_the_entry():
    out = _page("return [levelAt('BUY', 'sl', 3523.34, 15, 2), levelAt('BUY', 'tp', 3523.34, 30, 2), levelAt('SELL', 'sl', 3523.29, 15, 2), levelAt('SELL', 'tp', 3523.29, 30, 2),"
                " levelAt('BUY', 'sl', 1.08725, 0.0015, 5), levelAt('SELL', 'tp', 40.463, 2.4634, 3)];")
    assert out == [3508.34, 3553.34, 3538.29, 3493.29, 1.08575, 38.0]


@pytest.mark.parametrize("args", ["'BUY', 'sl', null, 15, 2", "'BUY', 'sl', 3523, 0, 2", "'BUY', 'sl', 3523, -5, 2", "'BUY', 'sl', 40, 41, 2", "'', 'sl', 3523, 15, 2",
                                  "'BUY', 'x', 3523, 15, 2", "'SELL', 'tp', 40, 40, 2", "'BUY', 'sl', NaN, 15, 2", "'BUY', 'sl', 3523, NaN, 2", "'BUY', 'sl', 0, 15, 2"])
def test_a_distance_that_cannot_be_a_price_gives_nothing(args):
    assert _page("return levelAt(" + args + ");") is None


def test_a_level_far_from_the_entry_is_named_and_a_near_one_is_not():
    out = _page("return [levelFar(3523.34, 41), levelFar(3523.34, 43), levelFar(3523.34, 3482), levelFar(40.474, 38), levelFar(40.474, 43), levelFar(100, 120), levelFar(100, 120.01),"
                " levelFar(100, 79.99), levelFar(null, 41), levelFar(3523, null), levelFar(0, 41), FAR_SHARE];")
    assert out == [True, True, False, False, False, False, True, True, False, False, False, 0.2]


# ── 2. the ticket itself, run with a stand-in for the page's fields ────────────────────────────────────────
TICKET = """
var F = {}, QUOTES = {XAUUSD: {bid: 3523.29, ask: 3523.34}, XAGUSD: {bid: 40.408, ask: 40.421}}, DIG = {XAUUSD: 2, XAGUSD: 3}, wide = {matches: true}, changed = 0, FLOWS = [];
function box(id) { return F[id] || (F[id] = {id: id, value: '', hidden: false, text: '', dataset: {}, cls: {}, classList: {toggle: function (c, on) { if (c === 'hide') F[id].hidden = !!on; else F[id].cls[c] = !!on; },
  add: function (c) { if (c === 'hide') F[id].hidden = true; else F[id].cls[c] = true; }, remove: function (c) { if (c === 'hide') F[id].hidden = false; else F[id].cls[c] = false; }, contains: function (c) { return c === 'hide' ? F[id].hidden : !!F[id].cls[c]; }},
  closest: function () { return null; }, focus: function () {}}); }
function $(id) { return box(id); } function setText(e, t) { e.text = t; }
function parseNum(s) { s = String(s == null ? '' : s).trim().replace(',', '.'); if (s === '') return null; var v = Number(s); return isFinite(v) ? v : NaN; }
function tradeLines() {} function popsClose() {} function setSymbol(s) { CH.sym = s; ticketFollow(); }
var document = {activeElement: null, hidden: false, querySelectorAll: function () { return []; }, addEventListener: function () {}};
"""
AFTER = """
digitsOf = function (s) { return DIG[s] || 2; }; quote = function (s) { return QUOTES[s] || null; }; fPrice = function (v, d) { return isNum(v) ? v.toFixed(d) : '—'; };
ticketSymbols = function (keep) { if (keep) $('tk-sym').value = keep; }; ticketDefaults = function () {}; ticketOnState = function () {}; ticketLayout = function () {};
TK.flow = {sending: false, frozen: null, changed: function () { changed++; }, reset: function () {}};
function open(sym, side, type) { CH.sym = sym; ticketOpen({symbol: sym, side: side || 'BUY', type: type || 'MARKET'}); }
function snap() { return {sym: $('tk-sym').value, sl: $('tk-sl').value, sld: $('tk-sld').value, tp: $('tk-tp').value, tpd: $('tk-tpd').value, price: $('tk-price').value, far: $('tk-far').hidden ? '' : $('tk-far').text, other: $('tk-other').hidden ? '' : $('tk-other').text}; }
function type(id, v) { $(id).value = v; ticketLevels(id === 'tk-price' || id === 'tk-stl' ? null : id); }
"""


def _ticket(js: str) -> object:
    return _run(js, extra=STUBS + _src("_tt_plan.js") + TICKET + _src("_tt_ticket.js") + AFTER)


def test_an_open_ticket_goes_to_the_charts_symbol_and_its_prices_are_emptied():
    """His report, as it happened: the ticket open on gold, the chart taken to silver, 41 and 43 typed."""
    out = _ticket("open('XAUUSD'); type('tk-sl', '3500'); type('tk-tp', '3560'); $('tk-price').value = '3510'; var before = snap();"
                  "setSymbol('XAGUSD'); var moved = snap(); type('tk-sl', '38'); type('tk-tp', '43'); return {before: before, moved: moved, typed: snap()};")
    assert out["before"]["sym"] == "XAUUSD" and out["before"]["sl"] == "3500"
    assert out["moved"] == {"sym": "XAGUSD", "sl": "", "sld": "", "tp": "", "tpd": "", "price": "", "far": "", "other": ""}, "no price of the old symbol stays on the ticket"
    assert out["typed"]["sym"] == "XAGUSD" and out["typed"]["far"] == "", "38 and 43 are near silver's 40.42: nothing to say"
    assert out["typed"]["sld"] == "2.421" and out["typed"]["tpd"] == "2.579", "the distance of a typed price is shown beside it"


def test_a_ticket_that_is_being_sent_is_not_touched_and_says_which_symbol_it_is_for():
    for state in ("TK.flow.sending = true;", "TK.flow.frozen = {symbol: 'XAUUSD'};"):
        out = _ticket("open('XAUUSD'); type('tk-sl', '3500'); " + state + " setSymbol('XAGUSD'); return snap();")
        assert out["sym"] == "XAUUSD" and out["sl"] == "3500", state
        assert out["other"] == "This ticket is for XAUUSD. The chart shows XAGUSD: its prices are not this ticket\u2019s.", state


def test_the_charts_price_is_never_put_on_another_symbols_ticket():
    out = _ticket("open('XAUUSD'); TK.flow.sending = true; setSymbol('XAGUSD'); TK.flow.sending = false; TK.armed = $('tk-sl'); ticketFill(38.0); var a = snap();"
                  "open('XAGUSD'); TK.armed = $('tk-sl'); ticketFill(38.0); return [a, snap()];")
    assert out[0]["sym"] == "XAUUSD" and out[0]["sl"] == "", "a click on the silver chart fills nothing on a gold ticket"
    assert out[1]["sym"] == "XAGUSD" and out[1]["sl"] == "38.000" and out[1]["sld"] == "2.421"


def test_silvers_prices_on_a_gold_ticket_are_said_aloud():
    out = _ticket("open('XAUUSD'); type('tk-sl', '41'); type('tk-tp', '43'); return snap();")
    assert out["far"] == ("Stop Loss 41.00 is 98.8% away from the entry 3523.34 · Take Profit 43.00 is 98.8% away from the entry 3523.34. "
                          "These fields are PRICES of XAUUSD. For a distance, use the box beside the price.")
    assert out["sl"] == "41" and out["tp"] == "43", "the page says it; it changes nothing the person typed"


def test_a_level_typed_as_a_distance_follows_the_side_and_the_entry():
    out = _ticket("var r = {}; open('XAUUSD', 'BUY'); type('tk-sld', '15'); type('tk-tpd', '30'); r.buy = snap();"
                  "TK.side = 'SELL'; ticketLevels(null); r.sell = snap();"
                  "type('tk-sl', '3600'); r.price = snap(); TK.side = 'BUY'; ticketLevels(null); r.back = snap();"
                  "$('tk-type').value = 'BUY_LIMIT'; ticketLevels(null); r.noentry = snap(); type('tk-price', '3400'); r.limit = snap();"
                  "type('tk-tpd', ''); r.emptied = snap(); type('tk-sld', 'abc'); r.bad = [snap().sl, $('tk-sld').cls.bad]; return r;")
    assert (out["buy"]["sl"], out["buy"]["tp"]) == ("3508.34", "3553.34")
    assert (out["sell"]["sl"], out["sell"]["tp"]) == ("3538.29", "3493.29"), "the stop went above and the target below when the side changed"
    assert (out["price"]["sl"], out["price"]["sld"]) == ("3600", "76.71"), "a typed price is kept; its distance is shown"
    assert (out["back"]["sl"], out["back"]["tp"]) == ("3600", "3553.34"), "a typed PRICE does not move with the side; a distance does"
    assert (out["noentry"]["tp"], out["noentry"]["tpd"]) == ("", "30"), "no entry price yet: no level is worked out from nothing"
    assert (out["limit"]["tp"], out["limit"]["sld"]) == ("3430.00", "200.00")
    assert (out["emptied"]["tp"], out["emptied"]["tpd"]) == ("", ""), "an emptied distance takes the price it gave with it"
    assert out["bad"] == ["", True]


def test_a_new_ticket_starts_empty_and_the_plan_fills_prices_only():
    out = _ticket("open('XAUUSD'); type('tk-sld', '15'); open('XAUUSD'); var a = snap(); dlgClose = function () {}; CH.sym = 'XAUUSD';"
                  "planToTicket({side: 'BUY', entry: 3500, sl: 3485, tp1: 3510}); return [a, snap(), $('tk-type').value];")
    assert out[0]["sl"] == "" and out[0]["sld"] == ""
    assert (out[1]["price"], out[1]["sl"], out[1]["sld"], out[1]["tp"], out[1]["tpd"]) == ("3500.00", "3485.00", "15.00", "3510.00", "10.00") and out[2] == "BUY_LIMIT"


def test_the_page_wires_the_ticket_to_the_chart_both_ways():
    chart, ticket, page = _src("_tt_chart.js"), _src("_tt_ticket.js"), (TT / "terminal.html").read_text(encoding="utf-8")
    body = chart[chart.index("function setSymbol(sym, quiet) {"):]
    assert "ticketFollow();" in body[:body.index("\n  }")], "every change of the chart's symbol reaches an open ticket"
    assert "if ($('tk-sym').value && $('tk-sym').value !== CH.sym) setSymbol($('tk-sym').value);" in ticket, "choosing a symbol in the ticket takes the chart to it"
    for i in ("tk-sld", "tk-tpd", "tk-far", "tk-other"):
        assert page.count('id="' + i + '"') == 1, i
    assert not re.search(r"levelFar\([^)]*\)[^;]*\b(return|disabled)\b", ticket), "a far level is a sentence, never a refusal by the page"


# ── 3. ZigZag and Fibonacci ─────────────────────────────────────────────────────────────────────────────────
def _ta(js: str) -> object:
    return _run(js)


def test_the_zigzag_takes_the_swings_in_turn_and_keeps_the_more_extreme_of_two_of_a_kind():
    out = _ta("var s = [{i: 5, time: 5, hi: true, price: 10}, {i: 9, time: 9, hi: true, price: 12}, {i: 12, time: 12, hi: false, price: 7}, {i: 15, time: 15, hi: false, price: 8},"
              " {i: 20, time: 20, hi: true, price: 11}, {i: 20, time: 20, hi: false, price: 6}, {i: 26, time: 26, hi: false, price: 9}, {i: 30, time: 30, hi: true, price: 9.5}];"
              "return TA.zigzag(s).map(function (p) { return [p.i, p.hi, p.price]; });")
    assert out == [[9, True, 12], [12, False, 7], [20, True, 11], [26, False, 9], [30, True, 9.5]]
    assert _ta("return [TA.zigzag([]), TA.zigzag(null), TA.fib([]), TA.fib([{i: 1, hi: true, price: 5}]), TA.fib([{i: 1, hi: true, price: 5}, {i: 2, hi: false, price: 5}])];") == [[], [], None, None, None]


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_every_zigzag_point_before_the_last_never_moves(seed):
    rnd, px, bars = random.Random(seed), 100.0, []
    for k in range(260):
        o = px; c = o + rnd.uniform(-1, 1); h = max(o, c) + rnd.uniform(0, 0.6); low = min(o, c) - rnd.uniform(0, 0.6); px = c
        bars.append({"time": 900 * (k + 1), "open": round(o, 2), "high": round(h, 2), "low": round(low, 2), "close": round(c, 2)})
    out = _ta("var B = " + __import__("json").dumps(bars) + ", prev = null, bad = [], n = 0;"
              "for (var m = 20; m <= B.length; m++) { var b = B.slice(0, m), z = TA.zigzag(TA.structure(b, 3).swings);"
              "  for (var k = 1; k < z.length; k++) if (z[k].hi === z[k - 1].hi || z[k].i <= z[k - 1].i) bad.push(['order', m, k]);"
              "  z.forEach(function (p) { if (p.price !== (p.hi ? b[p.i].high : b[p.i].low)) bad.push(['price', m]); if (p.i > m - 1 - 3) bad.push(['unconfirmed', m]); });"
              "  if (prev) for (var j = 0; j < prev.length - 1; j++) if (!z[j] || z[j].i !== prev[j].i || z[j].price !== prev[j].price) bad.push(['moved', m, j]);"
              "  prev = z; n = z.length; }"
              "return {bad: bad.slice(0, 5), n: n};")
    assert out["bad"] == [] and out["n"] >= 8, out


def test_the_fibonacci_levels_are_arithmetic_on_the_last_leg():
    out = _ta("var up = TA.fib([{i: 1, hi: true, price: 50}, {i: 5, hi: false, price: 100}, {i: 9, hi: true, price: 200}]), dn = TA.fib([{i: 5, hi: true, price: 200}, {i: 9, hi: false, price: 100}]);"
              "return [up.up, up.levels.map(function (l) { return [l.r, +l.price.toFixed(4)]; }), dn.up, dn.levels.map(function (l) { return +l.price.toFixed(4); })];")
    assert out[0] is True and out[1] == [[0, 200], [0.236, 176.4], [0.382, 161.8], [0.5, 150], [0.618, 138.2], [0.786, 121.4], [1, 100]]
    assert out[2] is False and out[3] == [100, 123.6, 138.2, 150, 161.8, 178.6, 200]


def test_the_two_studies_say_what_they_are_and_start_switched_off():
    ind, chart = _src("_tt_indicators.js"), _src("_tt_chart.js")
    assert "zz: {on: false}, fib: {on: false}" in chart, "a new line on the chart is the person's choice"
    assert "Every point is a CONFIRMED swing" in ind and "nothing here says price will turn at one of them" in ind
    out = _page("CH.fib = {levels: [{r: 0, price: 10}, {r: 0.5, price: 15}]}; IND.fib = {on: true}; var w = [], put = function (k, p, c, s, t) { w.push(t + ' ' + p); };"
                "fibLines(put); var live = w.slice(); w = []; LIVE = false; fibLines(put); var dead = w.slice(); LIVE = true; IND.fib.on = false; fibLines(put); return [live, dead, w];")
    assert out == [["fib 0 10", "fib 0.5 15"], [], []], "no level is drawn while the link to the broker is not live, or when the study is off"


# ── 4. Market Watch groups ──────────────────────────────────────────────────────────────────────────────────
def test_a_group_is_the_brokers_own_folder_and_none_is_invented():
    out = _page(r"return [mwGroup('Forex\\Majors\\EURUSD', 'EURUSD'), mwGroup('Metals\\XAUUSD', 'XAUUSD'), mwGroup('Metals', 'XAUUSD'), mwGroup('XAUUSD', 'XAUUSD'), mwGroup('', 'X'), mwGroup(null, 'X'), mwGroup(7, 'X'), mwGroup('CFD/Indices/US30', 'US30')];")
    assert out == ["Forex › Majors", "Metals", "Metals", "", "", "", "", "CFD › Indices"]


def test_the_rows_keep_their_order_under_the_groups_and_a_closed_group_hides_its_rows():
    paths = r"var P = {XAUUSD: 'Metals\\XAUUSD', EURUSD: 'Forex\\EURUSD', XAGUSD: 'Metals\\XAGUSD', DXY_H7: null}, L = ['XAUUSD', 'EURUSD', 'XAGUSD', 'DXY_H7'], pf = function (s) { return P[s]; };"
    show = "function show(r) { return r.map(function (x) { return x.g ? '[' + x.g + ' ' + x.n + (x.closed ? ' closed' : '') + ']' : x.sym + (x.hide ? ' hidden' : ''); }); }"
    out = _page(paths + show + "return [show(mwOrder(L, pf, true, {})), show(mwOrder(L, pf, true, {Metals: true})), show(mwOrder(L, pf, false, {Metals: true})),"
                               " show(mwOrder(L, function () { return null; }, true, {})), show(mwOrder([], pf, true, {}))];")
    assert out[0] == ["[Metals 2]", "XAUUSD", "XAGUSD", "[Forex 1]", "EURUSD", "[Other 1]", "DXY_H7"]
    assert out[1] == ["[Metals 2 closed]", "XAUUSD hidden", "XAGUSD hidden", "[Forex 1]", "EURUSD", "[Other 1]", "DXY_H7"]
    assert out[2] == ["XAUUSD", "EURUSD", "XAGUSD", "DXY_H7"], "groups off: the list as it is, nothing hidden"
    assert out[3] == ["XAUUSD", "EURUSD", "XAGUSD", "DXY_H7"], "the broker gave no folder at all: no group is drawn"
    assert out[4] == []


# ── 5. a click on a news circle ─────────────────────────────────────────────────────────────────────────────
def test_a_click_opens_a_news_circle_only_where_one_was_painted():
    out = _page("NEWS.hits = [{x: 100, top: 372, bottom: 400, i: 7}, {x: 118, top: 400, bottom: 400, i: 9}];"
                "var r = [newsHit(100, 400), newsHit(100, 365), newsHit(100, 359), newsHit(111, 400), newsHit(131, 400), newsHit(60, 400), newsHit(118, 420)]; NEWS.hits = []; r.push(newsHit(100, 400)); return r;")
    assert out == [7, 7, None, 9, None, None, None, None]
    chart = _src("_tt_chart.js")
    a, b, c = chart.index("if (ticketArmed())"), chart.index("if (newsClick(p.point.x, p.point.y)) return;"), chart.index("drawSelectAt(p.point.x, p.point.y);")
    assert a < b < c, "an armed ticket field takes the click first; then a news circle; then the drawings"
    plan = _src("_tt_plan.js")
    body = plan[plan.index("function newsClick(x, y) {"):plan.index("// 5.314: the Fibonacci levels")]
    assert "fetch(" not in body and "post(" not in body.lower(), "the dialog shows what the page already holds; it asks the server for nothing"
