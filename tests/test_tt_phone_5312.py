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
    fn = panels[panels.index("  function mview(v) {"):]
    fn = fn[:fn.index("\n  }\n") + 5]
    prog = """
const attrs = {}, closed = [];
const mk = v => ({v, on: false, pressed: null, getAttribute() { return this.v; }, classList: {toggle: function (c, on) { this.o.on = on; }}, setAttribute(k, x) { this.pressed = x; }});
const kids = ['watch', 'chart', 'trade', 'acct'].map(mk); kids.forEach(k => k.classList.o = k);
const document = {body: {setAttribute(k, v) { attrs[k] = v; }, removeAttribute(k) { delete attrs[k]; }}};
const $ = id => ({children: kids}); const popsClose = () => closed.push(1); const wide = {matches: false};
""" + fn + """
const out = {};
mview('trade'); out.trade = [attrs['data-mv'], kids.filter(k => k.on).map(k => k.v), kids.map(k => k.pressed)];
mview('nonsense'); out.unknown = attrs['data-mv'];
mview(undefined); out.none = attrs['data-mv'];
out.pops = closed.length;
wide.matches = true; mview('watch'); out.desktop = ('data-mv' in attrs);
console.log(JSON.stringify(out));
"""
    r = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-600:]
    out = json.loads(r.stdout)
    assert out["trade"] == ["trade", ["trade"], ["false", "false", "true", "false"]]
    assert out["unknown"] == "chart" and out["none"] == "chart", "a view that does not exist is the chart"
    assert out["pops"] == 3, "an open menu is closed when the view changes"
    assert out["desktop"] is False, "on a desktop the page carries no data-mv, so no rule of 5.312 applies"


def test_every_rule_of_5312_needs_the_view_or_the_bar_or_a_card():
    """A rule that needs none of them would reach a narrow DESKTOP window whose script did not run."""
    first, side = _phone_css()
    for sel, _ in _rules(first) + _rules(side):
        assert sel.startswith("body[data-mv") or sel.startswith("#mnav") or sel.startswith(".tb-pos td") or sel.startswith(".tb-ord td"), sel
    # the card's order rules do nothing without the grid, and the grid needs the view
    grid = [s for s, b in _rules(first) if "display: grid" in b and "tb-" in s]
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
