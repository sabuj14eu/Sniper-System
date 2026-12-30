"""5.312 — the Trading Terminal on a phone: one view at a time, chosen by a bar at the bottom.

Shyam, 30 Dec 2026, after the box took 5.311: "this terminal not good for mobile sir. not show like tradingview stule."
Read as: the Trading Terminal PAGE on his phone. Measured in a browser on the stand-in before anything was changed:
on a 390 x 664 screen the toolbar stood 184 px high and the chart was left 150 px; with the phone on its side the
chart was almost off the screen. And an open position's buttons (SL / TP, Close, Partial) stood about 500 px to the
right of the screen: the way out was there, and out of sight.

What 5.312 does, in the page only (four template files; no order code, no route, no table):
* four views on a phone — watchlist · chart · trade · account — set by `mview()` on `body[data-mv]`;
* the account's mode, the link to the broker and EMERGENCY STOP stay on EVERY view;
* nothing is removed: every control is on one of the four views;
* an open position and a pending order are drawn as CARDS, every column under its own name, the buttons on the card.
A desktop is not changed: every rule here sits inside the phone's media rule and needs `body[data-mv]`, which the
script sets only while that rule holds.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

TT = Path(__file__).resolve().parents[1] / "app" / "templates" / "dash" / "tt"
NODE = shutil.which("node")
PHONE = "(max-width: 899px), (max-height: 520px) and (pointer: coarse)"
VIEWS = ["watch", "chart", "trade", "acct"]


def _src(name: str) -> str:
    return (TT / name).read_text(encoding="utf-8").replace("{% raw %}", "").replace("{% endraw %}", "")


def _block(css: str, start: int) -> str:
    """The body of the @media rule that opens at `start` (braces counted)."""
    i = css.index("{", start)
    depth, j = 1, i + 1
    while depth:
        depth += {"{": 1, "}": -1}.get(css[j], 0)
        j += 1
    return css[i + 1:j - 1]


def _fn(src: str, head: str) -> str:
    """One function of the page, from its first line to the closing brace at its own indent."""
    s = src[src.index(head):]
    return s[:s.index("\n  }\n") + 5]


def _phone_css() -> tuple[str, str]:
    """(the 5.312 rules of the phone, the 5.312 rules of a phone on its side)."""
    html = _src("terminal.html")
    mark = html.index("5.312: THE PHONE SHOWS ONE VIEW AT A TIME")
    first = html.index("@media " + PHONE, mark)
    side = html.index("@media (max-height: 520px) and (pointer: coarse), (max-height: 520px) and (max-width: 899px)", first)
    return _block(html, first), _block(html, side)


def _rules(css: str) -> list[tuple[str, str]]:
    """[(one selector, its declarations)] with comments removed."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out = []
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        for one in sel.split(","):
            out.append((" ".join(one.split()), " ".join(body.split())))
    return out


def test_the_style_sheet_and_the_script_call_the_same_screens_a_phone():
    html, core = _src("terminal.html"), _src("_tt_core.js")
    assert html.count("@media " + PHONE + " {") == 2, "the old phone rules and the 5.312 rules open on the same condition"
    assert "window.matchMedia('" + PHONE + "')" in core
    assert "matchMedia('(min-width: 900px)')" not in core, "one definition of a phone, not two"
    # `wide` is still what the rest of the page asks, and it is the opposite of the phone
    assert "Object.defineProperty(wide, 'matches', {get: function () { return !PHONE.matches; }});" in core


def test_the_bar_has_the_four_views_and_the_script_accepts_no_other():
    html, panels = _src("terminal.html"), _src("_tt_panels.js")
    nav = html[html.index('<nav id="mnav"'):html.index("</nav>")]
    assert re.findall(r'<button type="button" data-mv="(\w+)"', nav) == VIEWS
    assert 'id="mnav-n"' in nav, "the Trade tab carries the count of open positions and pending orders"
    assert "['watch', 'chart', 'trade', 'acct'].indexOf(v) < 0) v = 'chart'" in panels
    assert "#mnav { display: none; }" in html, "off a phone the bar is not drawn"


def test_mview_run_by_node():
    if NODE is None:
        pytest.skip("node is not installed here: the page's JavaScript cannot be run")
    panels = _src("_tt_panels.js")
    fn = panels[panels.index("  function emgName(on) {"):]
    fn = fn[:fn.index("  function mview(v) {")] + _fn(panels, "  function mview(v) {")
    prog = """
const attrs = {}, closed = [];
const mk = v => ({v, on: false, pressed: null, getAttribute() { return this.v; }, classList: {toggle: function (c, on) { this.o.on = on; }}, setAttribute(k, x) { this.pressed = x; }});
const kids = ['watch', 'chart', 'trade', 'acct'].map(mk); kids.forEach(k => k.classList.o = k);
const document = {body: {setAttribute(k, v) { attrs[k] = v; }, removeAttribute(k) { delete attrs[k]; }, getAttribute(k) { return k in attrs ? attrs[k] : null; }}};
const eb = {text: null, on: false, classList: {contains: c => c === 'is-on' && eb.on}};
const $ = id => id === 'emg-btn' ? eb : ({children: kids}); const popsClose = () => closed.push(1); const wide = {matches: false};
const setText = (e, s) => { e.text = s; };
""" + fn + """
const out = {};
mview('trade'); out.trade = [attrs['data-mv'], kids.filter(k => k.on).map(k => k.v), kids.map(k => k.pressed)];
mview('nonsense'); out.unknown = attrs['data-mv'];
mview(undefined); out.none = attrs['data-mv'];
out.pops = closed.length;
out.names = ['watch', 'chart', 'trade', 'acct'].map(v => { eb.on = false; mview(v); const a = eb.text; eb.on = true; mview(v); return [a, eb.text]; });
wide.matches = true; mview('watch'); out.desktop = ('data-mv' in attrs); out.deskNames = [emgName(false), emgName(true)];
console.log(JSON.stringify(out));
"""
    r = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-600:]
    out = json.loads(r.stdout)
    assert out["trade"] == ["trade", ["trade"], ["false", "false", "true", "false"]]
    assert out["unknown"] == "chart" and out["none"] == "chart", "a view that does not exist is the chart"
    assert out["pops"] == 3, "an open menu is closed when the view changes"
    # the short name (his question of 30 Dec: "sort name ES what you think"): E-STOP where the phone's top row has no room,
    # the two words in full on the Account view and on a desktop. Never "ES": that is also what traders call a futures contract.
    short, full = ["E-STOP", "E-STOP IS ON"], ["EMERGENCY STOP", "EMERGENCY STOP IS ON"]
    assert out["names"] == [short, short, short, full] and out["deskNames"] == full
    assert out["desktop"] is False, "on a desktop the page carries no data-mv, so no rule of 5.312 applies"


def test_every_rule_of_5312_needs_the_view_or_the_bar_or_a_card():
    """A rule that needs none of them would reach a narrow DESKTOP window whose script did not run."""
    first, side = _phone_css()
    for sel, _ in _rules(first) + _rules(side):
        assert sel.startswith("body[data-mv") or sel.startswith("#mnav") or sel.startswith(".tb-pos td") or sel.startswith(".tb-ord td"), sel
    # the card's order rules do nothing without the grid, and the grid needs the view
    grid = [s for s, b in _rules(first) if "display: grid" in b and "#tabbody table" in s]
    assert grid and all(s.startswith("body[data-mv]") for s in grid)


def test_the_account_mode_the_link_and_the_emergency_stop_are_on_every_view():
    first, side = _phone_css()
    for sel, body in _rules(first) + _rules(side):
        if "display: none" in body:
            for must in ("#emg-btn", "#link-pill", "#acct-mode", "#b-emg", "#statrow", "#b-link", "#b-net", "#tb1", "#mnav"):
                assert sel.split()[-1] != must, f"{must} would be hidden by: {sel}"
            assert sel.split()[-1] != "#tb", sel
    html = _src("terminal.html")
    tb1 = html[html.index('<div class="tb-row" id="tb1">'):html.index('<div class="tb-row" id="tb2">')]
    for must in ('id="acct-mode"', 'id="link-pill"', 'id="emg-btn"'):
        assert must in tb1


def test_nothing_is_removed_every_hidden_control_is_shown_on_another_view():
    first, _ = _phone_css()
    hidden: dict[str, set] = {}
    for sel, body in _rules(first):
        if "display: none" not in body or "thead" in sel or "::before" in sel or "#mnav" in sel:
            continue
        m = re.match(r'body\[data-mv(?:="(\w+)")?\](?::not\(\[data-mv="(\w+)"\]\))? (#[\w-]+)$', sel)
        assert m, f"a hiding rule this test cannot read: {sel}"
        only, but, what = m.groups()
        views = {only} if only else set(VIEWS) - {but} if but else set(VIEWS)
        hidden.setdefault(what, set()).update(views)
    # the two buttons that open and shut the old drawer have no work on a phone with a Watchlist tab
    assert hidden.pop("#mw-toggle") == set(VIEWS) and hidden.pop("#mw-close") == set(VIEWS)
    # #mw is hidden by default and shown again on its own view by a later rule
    assert hidden.pop("#mw") == set(VIEWS) and 'body[data-mv="watch"] #mw { display: flex; }' in first
    for what, views in hidden.items():
        assert views < set(VIEWS), f"{what} is hidden on every view: it would be gone from the phone"
    assert hidden["#acct-sel"] == hidden["#g-algo"] == hidden["#g-links"] == {"watch", "chart", "trade"}
    assert hidden["#g-trade"] == {"watch", "acct"}, "Sell / Buy / New Order: on the chart and on the trade view"
    assert hidden["#tb2"] == {"watch", "trade", "acct"} and hidden["#bottom"] == {"chart"} and hidden["#chartwrap"] == {"trade"}
    assert hidden["#center"] == {"watch"} and hidden["#work"] == {"acct"}
    assert hidden["#acctbar"] == {"watch"}, "the account's figures: one line on chart and trade, all of them on Account"


def test_a_position_and_a_pending_order_are_cards_with_every_column_and_the_buttons():
    tabs = _src("_tt_tabs.js")
    assert "td.setAttribute('data-h', c.h);" in tabs, "a card names each figure by its column"
    assert "TB.table.el.className = 'tb-' + k;" in tabs
    first, _ = _phone_css()
    rules = _rules(first)
    cards = {s for s, _ in rules if "table.tb-" in s}
    assert cards and all("tb-pos" in s or "tb-ord" in s for s in cards), "only the two lists that carry a way out are cards"
    # no column of a card is hidden: the only things not drawn are the header row and the empty label of the buttons
    for sel, body in rules:
        if ("tb-pos" in sel or "tb-ord" in sel) and "display: none" in body:
            assert sel.endswith("thead") or sel.endswith("td.acts::before"), sel
    for key, nxt in (("pos", "ord"), ("ord", "orders")):
        cols = tabs[tabs.index(f"    {key}: ["):tabs.index(f"    {nxt}: [")]
        n = cols.count("{h: '")
        assert n == 13, f"the {key} table has {n} columns: place the new one on the card"
        placed = {int(x) for x in re.findall(rf"\.tb-{key} td:nth-child\((\d+)\) \{{ order:", first)} | {1, 13}
        assert placed == set(range(1, 14)), f"{key}: columns with no place on the card: {sorted(set(range(1, 14)) - placed)}"
    acts = [b for s, b in rules if s.endswith("tr td.acts")]
    assert acts and all("grid-column: 1 / -1" in b and "display: flex" in b for b in acts), "the buttons take the card's width"
    # the buttons themselves are the page's own: Close, Partial, SL / TP, Modify, Cancel are made by actBtns, unchanged
    for name in ("['SL / TP'", "['Close'", "['Partial'", "['Modify'", "['Cancel'"):
        assert name in tabs


def test_every_list_of_the_panel_is_cards_on_a_phone_and_no_figure_is_cut():
    """His point 4 (30 Dec): history and deals on a phone, with no sideways scrolling where possible."""
    first, _ = _phone_css()
    rules = dict(_rules(first))
    assert "display: none" in rules["body[data-mv] #tabbody table thead"]
    row = rules["body[data-mv] #tabbody table tr"]
    assert "display: grid" in row and "repeat(3, minmax(0, 1fr))" in row, "three figures to a line, each no wider than a third"
    cell = rules["body[data-mv] #tabbody table td"]
    assert "white-space: normal" in cell and "overflow-wrap: anywhere" in cell and "min-width: 0" in cell, "a long value goes on to the next line"
    assert "text-overflow" not in cell and "overflow: hidden" not in cell, "a figure of a card is never cut short"
    assert "content: attr(data-h)" in rules["body[data-mv] #tabbody table td::before"], "each figure carries its column's name"
    assert "grid-column: 1 / -1" in rules["body[data-mv] #tabbody table td.wrap"], "a sentence (detail) takes the card's width"
    # no column of ANY list is hidden on a phone
    for sel, body in _rules(first):
        if "#tabbody" in sel and "display: none" in body:
            assert sel.endswith("thead") or sel.endswith("td.acts::before"), sel
    tabs = _src("_tt_tabs.js")
    for key in ("orders", "deals", "account", "exposure", "journal", "cmd"):
        assert f"    {key}: [" in tabs, f"the {key} list is drawn by the same makeTable, so it carries data-h"


def test_sell_and_buy_carry_the_brokers_bid_and_ask_and_an_old_price_is_never_shown_as_of_now():
    """His point 3 (30 Dec). The figures are the quote the bridge reported; nothing is worked out or filled in here."""
    if NODE is None:
        pytest.skip("node is not installed here: the page's JavaScript cannot be run")
    html, panels = _src("terminal.html"), _src("_tt_panels.js")
    for i in ('id="q-sell-px"', 'id="q-buy-px"', 'id="q-spr"'):
        assert html.count(i) == 1
    a, b = html.index('id="q-sell"'), html.index('id="q-buy"')
    assert a < html.index('id="q-sell-px"') < html.index('id="q-spr"') < b < html.index('id="q-buy-px"'), "bid inside Sell, ask inside Buy, the spread between"
    assert "#q-buy b, #q-sell b { font-variant-numeric: tabular-nums; min-width: 8ch;" in html, "a moving price moves nothing: the digits have fixed room"
    code = panels[panels.index("    var q = quote(CH.sym), qd = digitsOf(CH.sym)"):]
    code = code[:code.index("    var eb = $('emg-btn')")]
    assert "q.bid" in code.split("q-sell-px")[1][:30] and "q.ask" in code.split("q-buy-px")[1][:30], "the bid on Sell, the ask on Buy"
    prog = """
const els = {}; const $ = id => els[id] || (els[id] = {text: null, cls: '', old: false, classList: {toggle: function (c, on) { els[id].old = !!on; }}});
const isNum = v => typeof v === 'number' && isFinite(v); const fPrice = (v, d) => isNum(v) ? v.toFixed(d) : '—'; const fInt = v => String(Math.round(v));
const fAge = s => Math.round(s) + ' s'; const setText = (e, s) => { e.text = s; }; const setCls = (e, c) => { e.cls = c; };
let ST, Q, LIVE; const POLL = {okAt: 1000}, now = () => 3000; const quote = () => Q; const digitsOf = () => 2; const linkLive = () => LIVE; const CH = {sym: 'XAUUSD'};
function run(st, q, live) { ST = st; Q = q; LIVE = live;
""" + code + """
  return [$('q-sell-px').text, $('q-buy-px').text, $('q-sell-px').old && $('q-buy-px').old, $('q-spr').text, $('q-spr').cls]; }
const st = {risk: {max_quote_age_s: 5}, quotes_age_s: 9}, q = (age, sp) => ({bid: 2650.25, ask: 2650.37, spread_points: sp, age_s: age});
console.log(JSON.stringify({fresh: run(st, q(1, 12), true), old: run(st, q(9, 12), true), link: run(st, q(1, 12), false), noage: run(st, q(null, 12), true),
  nospread: run(st, q(1, null), true), noquote: run(st, null, true), nostate: run(null, null, false), nolimit: run({risk: {}}, q(400, 12), true)}));
"""
    r = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-600:]
    out = json.loads(r.stdout)
    assert out["fresh"] == ["2650.25", "2650.37", False, "12 pts", "fine"]
    assert out["old"] == ["2650.25", "2650.37", True, "stale 9 s", "fine amber"], "older than the account's own limit: dimmed, with the word and the age"
    assert out["link"] == ["2650.25", "2650.37", True, "stale 12 s", "fine amber"], \
        "the link is not LIVE: the last quote is a price of before, and its age counts the time since the service last reported (1 + 9 + 2 s)"
    assert out["noage"] == ["2650.25", "2650.37", True, "age —", "fine amber"], "an age that is not known is not fresh"
    assert out["nospread"] == ["2650.25", "2650.37", False, "— pts", "fine"], "a spread that was not reported is a dash, never a number worked out here"
    assert out["noquote"] == ["—", "—", False, "no quote", "fine amber"]
    assert out["nostate"] == ["—", "—", False, "", "fine"]
    assert out["nolimit"][2] is False, "no limit set on the account: the page judges by the link alone, as the ticket does"
    # the buttons still only OPEN the ticket: a price on a button sends nothing
    assert "$('q-buy').addEventListener('click', function () { ticketOpen({type: 'MARKET', side: 'BUY'}); });" in panels
    assert "$('q-sell').addEventListener('click', function () { ticketOpen({type: 'MARKET', side: 'SELL'}); });" in panels


def test_picking_a_symbol_in_the_watchlist_brings_the_chart():
    panels = _src("_tt_panels.js")
    assert "if (CH.sym !== sym) setSymbol(sym); if (!wide.matches) { mwShow(false); mview('chart'); }" in panels
    assert "mview('chart');" in panels[panels.index("$('mnav').children"):][:400], "the page opens on the chart"


def test_no_order_code_and_no_address_was_added():
    for name in ("terminal.html", "_tt_panels.js", "_tt_core.js", "_tt_tabs.js"):
        src = _src(name)
        assert "http://" not in src.replace("http://www.w3.org", "") and "https://" not in src, name
    nav = _src("terminal.html")
    nav = nav[nav.index('<nav id="mnav"'):nav.index("</nav>")]
    assert "<svg" in nav and "<img" not in nav and "url(" not in nav, "the four small pictures are drawn in the page itself"
    fn = _src("_tt_panels.js")
    fn = fn[fn.index("  function mview(v) {"):]
    fn = fn[:fn.index("\n  }\n")]
    for word in ("api(", "fetch(", "post", "ticketOpen", "send"):
        assert word not in fn, f"mview only shows and hides; it has no business with `{word}`"
