"""5.318 — the Trading Terminal's SignalMesh tab SHOWS Asset Radar, Market Outlook and Decision. Display only.

Shyam, 31 Dec 2026, about the tab of links of 5.317: "So this not possible to show here? you have permittion take
data from terminl window or platform".

What is held here:

* the three parts are READ from the main Terminal's own data doors (GET, the same site and login) and PRINTED with the
  answer's own words: nothing is calculated in the page, so nothing exists twice;
* the symbol asked for is the platform's name of the chart's symbol (`asset` of news.json), never the broker's name;
* nothing is asked while the tab is not on the screen;
* an answer that did not come reads NOT READ and the older answer is REMOVED, never left standing as if it were now;
* an answer for another symbol is NOT SHOWN; a radar that is not LIVE lists nothing; an old read says STALE;
* nothing of the tab reaches the ticket, Algo or an order, and the platform itself still asks the main Terminal nothing.

The answers used are real ones: the main Terminal's data service was run on a test stand with its own recorded
platform answers and what it gave is `tests/fixtures/tt_sm_5318_main_terminal_answers.json`. Recorded, not the market.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TT = ROOT / "app" / "templates" / "dash" / "tt"
FIX = ROOT / "tests" / "fixtures" / "tt_sm_5318_main_terminal_answers.json"
NODE = shutil.which("node")

LINKS = {"sm-radar": "/early-move", "sm-outlook": "/market-outlook", "sm-decision": "/terminal/",
         "sm-news": "/news", "sm-toolbox": "/terminal/", "sm-ai": "/terminal/"}


def _src(name: str) -> str:
    return (TT / name).read_text(encoding="utf-8").replace("{% raw %}", "").replace("{% endraw %}", "")


def _helpers() -> str:
    """The page's OWN helpers, cut out of _tt_core.js line by line, so the test prints with the real ones."""
    core, out = _src("_tt_core.js"), []
    for name in ("el", "btn", "setText", "setCls", "isNum", "fPrice", "fAge"):
        m = re.search(r"^  function " + name + r"\(.*$", core, re.M)
        assert m, name
        out.append(m.group(0))
    return "\n".join(out)


_STUBS = r"""
var T = 1000000, ASKED = [], TIMERS = [], NET = {}, SHOWN = true, IDS = {};
function now() { return T; }
function mk(tag) {
  var e = {tag: tag, children: [], className: '', title: '', dataset: {}, style: {}, _t: '', _c: {},
    appendChild: function (c) { this.children.push(c); return c; }, setAttribute: function () {}, addEventListener: function () {}};
  e.classList = {toggle: function (c, on) { if (on === undefined ? !e._c[c] : on) e._c[c] = 1; else delete e._c[c]; }, contains: function (c) { return !!e._c[c]; }};
  Object.defineProperty(e, 'textContent', {get: function () { return this._t + this.children.map(function (c) { return c.textContent; }).join(''); },
                                           set: function (v) { this._t = String(v); this.children = []; }});
  return e;
}
var document = {createElement: mk, createTextNode: function (t) { return {textContent: String(t), children: []}; }, querySelectorAll: function () { return []; }, hidden: false};
function $(id) { if (!IDS[id]) IDS[id] = mk('div'); return IDS[id]; }
var UI = {side: true, sideTab: 'sm'}, wide = {matches: true}, A = {id: 7}, CH = {sym: 'XAUUSD', tf: 'M15', bars: []}, LV = {}, ST = null, POLL = {};
var NEWS = {data: {asset: 'GOLD'}, key: '7|XAUUSD', err: '', at: 0};
function keepUI() {} function newsLoad() {} function ticketIsOpen() { return false; } function ticketOpen() { throw new Error('the ticket was opened'); }
function setTimeout(fn, ms) { TIMERS.push({fn: fn, ms: ms}); return TIMERS.length; } function clearTimeout() {}
function fetch(url, opt) {
  ASKED.push({url: url, method: (opt && opt.method) || 'GET', body: opt && opt.body, cred: opt && opt.credentials});
  var a = NET[url.split('?')[0].replace('/terminal/api/terminal', '')];
  if (a === undefined || a === 'down') return Promise.reject(new Error('net'));
  var status = typeof a === 'number' ? a : 200, text = typeof a === 'number' ? '<html>no</html>' : typeof a === 'string' ? a : JSON.stringify(a);
  return Promise.resolve({ok: status >= 200 && status < 300, status: status, text: function () { return Promise.resolve(text); }});
}
function lines(id) { return $(id).children.map(function (c) { return c.textContent; }); }
function text(id) { return lines(id).join('\n'); }
function settle() { return new Promise(function (r) { setImmediate(function () { setImmediate(function () { setImmediate(r); }); }); }); }
"""


def _run(js: str) -> object:
    if NODE is None:
        pytest.skip("node is not installed here: the page's JavaScript cannot be run")
    fx = json.loads(FIX.read_text(encoding="utf-8"))
    prog = (_STUBS + _helpers() + "\nvar FX = " + json.dumps({k: fx[k] for k in ("radar", "outlook", "decision")}) + ";\n"
            + "function good() { NET = {'/early-move': FX.radar, '/outlook': FX.outlook, '/decision': FX.decision}; }\n"
            + "function copy(o) { return JSON.parse(JSON.stringify(o)); }\n"
            + _src("_tt_side.js")
            + "\n(async function () { " + js + " })().then(function (r) { console.log(JSON.stringify(r)); }, function (e) { console.error(e && e.stack || e); process.exit(1); });")
    out = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


# ---------------------------------------------------------------- what is asked, and when

def test_three_reads_of_the_main_terminals_own_doors_for_the_platforms_name_of_the_chart_symbol():
    r = _run("good(); smLoad(false); await settle(); return ASKED;")
    assert [a["url"] for a in r] == ["/terminal/api/terminal/early-move", "/terminal/api/terminal/outlook?symbol=GOLD",
                                    "/terminal/api/terminal/decision?symbol=GOLD"]          # GOLD: the platform's name, never XAUUSD
    assert all(a["method"] == "GET" and a.get("body") is None and a["cred"] == "same-origin" for a in r)


def test_nothing_is_asked_while_the_tab_is_not_on_the_screen_or_the_asset_is_not_named():
    r = _run("""good(); var o = {};
      SD.tab = 'cal'; smLoad(true); await settle(); o.other_tab = ASKED.length;
      SD.tab = 'sm'; UI.side = false; smLoad(true); await settle(); o.panel_closed = ASKED.length;
      UI.side = true; wide.matches = false; smLoad(true); await settle(); o.phone = ASKED.length;
      wide.matches = true; NEWS.data = null; smLoad(true); await settle(); o.no_asset = ASKED.length; o.waits = TIMERS[TIMERS.length - 1].ms;
      NEWS.data = {asset: 'GOLD'}; NEWS.key = '7|EURUSD'; smLoad(true); await settle(); o.news_of_another_symbol = ASKED.length;
      return o;""")
    assert r == {"other_tab": 0, "panel_closed": 0, "phone": 0, "no_asset": 0, "waits": 2000, "news_of_another_symbol": 0}


def test_one_read_a_minute_and_a_second_call_inside_it_asks_nothing():
    r = _run("""good(); smLoad(false); await settle(); var n = ASKED.length, wait = TIMERS[TIMERS.length - 1].ms;
      T += 20000; smLoad(false); await settle(); var same = ASKED.length;
      T += 41000; smLoad(false); await settle(); return {first: n, wait: wait, inside: same, after: ASKED.length};""")
    assert r == {"first": 3, "wait": 60000, "inside": 3, "after": 6}


def test_opening_the_tab_reads_and_the_once_a_second_redraw_does_not():
    r = _run("""good(); SD.tab = 'sm'; sideRender(true); await settle(); var n = ASKED.length;
      for (var i = 0; i < 30; i++) { T += 1000; sideRender(); } await settle(); return {open: n, after_30_redraws: ASKED.length};""")
    assert r == {"open": 3, "after_30_redraws": 3}


# ---------------------------------------------------------------- what is printed: the answers' own words

def test_the_three_parts_print_the_answers_own_words_and_mark_the_chart_asset():
    fx = json.loads(FIX.read_text(encoding="utf-8"))
    r = _run("""good(); smLoad(false); await settle();
      var me = $('sm-radar-box').children.filter(function (c) { return /\\bme\\b/.test(c.className); }).map(function (c) { return c.textContent; });
      return {head: $('sm-head').textContent, radar: text('sm-radar-box'), outlook: text('sm-outlook-box'), decision: text('sm-decision-box'), me: me};""")
    assert r["head"].startswith("SignalMesh for GOLD (this chart: XAUUSD) \u00b7 the main Terminal was asked 0 s ago")
    assert r["head"].endswith("Display only.")
    for row in fx["radar"]["rows"]:                                           # every attention row, state and summary as given
        assert row["symbol"] in r["radar"] and row["state"] in r["radar"] and row["summary"] in r["radar"]
    assert len(r["me"]) == 1 and r["me"][0].startswith("GOLD")
    assert fx["radar"]["authority"] in r["radar"]                             # "thresholds are hand-set and not validated", word for word
    read = fx["outlook"]["read"]
    assert read["heading"]["word"] in r["outlook"] and read["heading"]["why"] in r["outlook"]
    assert all(i["text"] in r["outlook"] for i in read["interesting"][:3]) and read["wrong"]["text"] in r["outlook"]
    assert "4866.00" in r["outlook"] and fx["outlook"]["track"]["here"]["verdict"] in r["outlook"]
    assert fx["outlook"]["authority"] in r["outlook"]
    d = fx["decision"]
    assert r["decision"].startswith("PLAN " + d["summary_label"]) and "Why: " + d["plan_reason"] in r["decision"]
    assert "BUY " + d["sides"]["BUY"]["state"] in r["decision"] and "SELL " + d["sides"]["SELL"]["state"] in r["decision"]
    blocked = [g["gate"] for g in d["gates"] if g["ok"] is False]
    assert f"Gates: {len(d['gates']) - len(blocked)} of {len(d['gates'])} pass" in r["decision"] and all(b in r["decision"] for b in blocked)
    assert "RECORDED TEST DATA, not the market" in r["decision"] and "RECORDED TEST DATA, not the market" in r["outlook"]


def test_a_ready_plans_levels_are_printed_as_signalmeshs_and_never_reach_the_ticket():
    r = _run("""good(); var d = copy(FX.decision); d.summary = 'READY'; d.summary_label = 'READY'; d.order_type = 'SELL LIMIT';
      d.entry = 4250.5; d.sl = 4262; d.tp1 = 4238.25; d.tp2 = null; d.rr1 = 1.07; NET['/decision'] = d;
      smLoad(false); await settle(); return text('sm-decision-box');""")
    assert "SELL LIMIT \u00b7 entry 4250.50 \u00b7 SL 4262.00 \u00b7 TP1 4238.25 \u00b7 RR 1.07" in r and "TP2" not in r
    assert "on SignalMesh\u2019s candles, not on this broker\u2019s prices. They are not put into the ticket." in r
    side = _src("_tt_side.js")
    part = side[side.index("the SignalMesh tab (5.318)"):]
    for word in ("ticketOpen", "postJSON", "method:", "T.", "TK.", "algo", "Algo(", "order/", "/bulk", "localStorage", "lsSet"):
        assert word not in part, word                                         # the part reads and prints; it sends and keeps nothing
    for name in sorted(p.name for p in TT.glob("_tt_*.js")):                  # and no other script of the page reads what it holds
        if name != "_tt_side.js":
            text = _src(name)
            assert not re.search(r"\bSM\.", text) and "SM_BASE" not in text and "/terminal/api" not in text, name


def test_a_plan_that_is_not_ready_prints_no_level():
    r = _run("""good(); var d = copy(FX.decision); d.entry = 4250.5; d.sl = 4262; d.tp1 = 4238.25; NET['/decision'] = d;   // WAIT with numbers left in
      smLoad(false); await settle(); return text('sm-decision-box');""")
    assert "entry" not in r and "4250.50" not in r


# ---------------------------------------------------------------- what is NOT printed

@pytest.mark.parametrize("net,words", [
    ("'down'", "NOT READ: the main Terminal did not answer. Nothing is shown in its place."),
    ("404", "NOT READ: the main Terminal has no such answer on this server (404). Nothing is shown in its place."),
    ("401", "NOT READ: the main Terminal did not accept this login (401). Nothing is shown in its place."),
    ("'<html>the site</html>'", "NOT READ: the main Terminal answered, but not with data. Nothing is shown in its place."),
    ("'[1, 2]'", "NOT READ: the main Terminal answered, but not with data. Nothing is shown in its place."),
])
def test_an_answer_that_did_not_come_reads_not_read_and_the_older_answer_is_removed(net, words):
    r = _run("""good(); smLoad(false); await settle(); var before = text('sm-decision-box') + text('sm-radar-box') + text('sm-outlook-box');
      NET = {'/early-move': %s, '/outlook': %s, '/decision': %s}; T += 61000; smLoad(false); await settle();
      return {before: before, radar: lines('sm-radar-box'), outlook: lines('sm-outlook-box'), decision: lines('sm-decision-box'), head: $('sm-head').textContent};""" % (net, net, net))
    assert "PLAN WAIT" in r["before"] and "DOWN so far" in r["before"]
    assert r["radar"] == [words] and r["outlook"] == [words] and r["decision"] == [words]
    assert "was asked 0 s ago" in r["head"] and "read" not in r["head"]        # asked, which is true; never "read"


def test_one_part_failing_leaves_the_other_two_and_a_502_carries_the_main_terminals_own_reason():
    r = _run("""good(); fetch = (function (f) { return function (u, o) { if (u.indexOf('/decision') > 0) { ASKED.push({url: u});
        return Promise.resolve({ok: false, status: 502, text: function () { return Promise.resolve(JSON.stringify({detail: 'SignalMesh gave no snapshot for GOLD: timeout'})); }}); } return f(u, o); }; })(fetch);
      smLoad(false); await settle(); return {radar: text('sm-radar-box'), outlook: text('sm-outlook-box'), decision: lines('sm-decision-box')};""")
    assert "SILVER" in r["radar"] and "DOWN so far" in r["outlook"]
    assert r["decision"] == ["NOT READ: the main Terminal answered 502: SignalMesh gave no snapshot for GOLD: timeout. Nothing is shown in its place."]


def test_an_answer_for_another_symbol_is_not_shown():
    r = _run("""good(); var d = copy(FX.decision); d.symbol = 'SILVER'; var o = copy(FX.outlook); o.read.symbol = 'SILVER'; NET['/decision'] = d; NET['/outlook'] = o;
      smLoad(false); await settle(); return {outlook: lines('sm-outlook-box'), decision: lines('sm-decision-box')};""")
    assert r == {"outlook": ["NOT SHOWN: the answer is for SILVER, not for GOLD."], "decision": ["NOT SHOWN: the answer is for SILVER, not for GOLD."]}


def test_a_radar_that_is_not_live_or_did_not_answer_lists_no_asset():
    r = _run("""good(); var o = {}, a = copy(FX.radar); a.radar_state = 'STALE'; a.why = 'SignalMesh\\'s radar reads STALE \u2014 nothing is listed'; NET['/early-move'] = a;
      smLoad(false); await settle(); o.stale = text('sm-radar-box');
      a = copy(FX.radar); a.state = 'NO_ANSWER'; a.why = 'SignalMesh gave no radar answer: timeout'; a.rows = FX.radar.rows; NET['/early-move'] = a; T += 61000; smLoad(false); await settle(); o.none = lines('sm-radar-box');
      a.state = 'OFF'; a.why = 'SMT_RADAR is not on'; T += 61000; smLoad(false); await settle(); o.off = lines('sm-radar-box');
      return o;""")
    assert r["stale"].startswith("Radar STALE") and "SILVER" not in r["stale"] and "nothing is listed" in r["stale"]
    assert r["none"] == ["NO ANSWER: SignalMesh gave no radar answer: timeout"]                # its rows are not drawn although they came
    assert r["off"] == ["The radar row is switched off in the main Terminal: SMT_RADAR is not on"]


def test_an_asset_that_is_not_on_the_radar_is_not_called_quiet():
    r = _run("""good(); NEWS.data = {asset: 'US100'}; CH.sym = 'USTEC'; NEWS.key = '7|USTEC';
      var d = copy(FX.decision); d.symbol = 'US100'; var o = copy(FX.outlook); o.read.symbol = 'US100'; NET['/decision'] = d; NET['/outlook'] = o;
      smLoad(false); await settle(); return {radar: text('sm-radar-box'), asked: ASKED.map(function (a) { return a.url; })};""")
    assert "US100 is not on the attention list now. That is not a reading of US100" in r["radar"] and "quiet" not in r["radar"].lower()
    assert r["asked"][1:] == ["/terminal/api/terminal/outlook?symbol=US100", "/terminal/api/terminal/decision?symbol=US100"]


def test_an_outlook_the_platform_does_not_have_or_cannot_read_says_so():
    r = _run("""good(); var o = {};
      NET['/outlook'] = {state: 'NOT_BUILT', note: 'the platform has no /api/v1/market/outlook route', terminal_rule: 'x'}; smLoad(false); await settle(); o.not_built = lines('sm-outlook-box');
      var u = copy(FX.outlook); u.read = {symbol: 'GOLD', state: 'UNKNOWN', reason: 'only 30 closed daily bars stored \u2014 60 needed before a daily structure is trustworthy', structure: 'UNKNOWN'};
      NET['/outlook'] = u; T += 61000; smLoad(false); await settle(); o.unknown = lines('sm-outlook-box'); return o;""")
    assert r["not_built"] == ["NOT_BUILT: the platform has no /api/v1/market/outlook route"]
    assert r["unknown"][0] == "UNKNOWN" and r["unknown"][1].startswith("only 30 closed daily bars stored")
    assert not any(x.startswith(("WITH THE TREND", "Wrong")) for x in r["unknown"])            # UNKNOWN is not a direction


def test_a_desk_that_was_not_read_is_said_and_is_not_no_setup():
    r = _run("""good(); var d = copy(FX.decision); d.desk_read = {state: 'TIMEOUT', error: 'no answer in 20 s'}; NET['/decision'] = d;
      smLoad(false); await settle(); return text('sm-decision-box');""")
    assert 'The desk was NOT READ (TIMEOUT): no answer in 20 s. This is not "no setup".' in r


def test_a_shape_the_page_does_not_know_is_not_shown_and_breaks_nothing():
    r = _run("""good(); NET['/outlook'] = {state: 'OK', decimals: 2, read: {symbol: 'GOLD', heading: {word: {toString: 1}}, interesting: [{level: 5, text: 7}], wrong: 'x'}};
      NET['/decision'] = {symbol: 'GOLD', sides: 'x', gates: [null, 3], invalidation: [{}], freshness: 4, provenance: 'p'};
      smLoad(false); await settle(); return {outlook: lines('sm-outlook-box'), decision: lines('sm-decision-box'), radar: text('sm-radar-box')};""")
    assert r["decision"] == ["NOT SHOWN: the answer has a shape this page does not know."] and "SILVER" in r["radar"]
    assert r["outlook"][0] == "UNKNOWN" and not any("[object" in x or "undefined" in x for x in r["outlook"])


# ---------------------------------------------------------------- age

def test_a_read_that_grew_old_says_stale_and_is_dimmed_until_the_next_one():
    r = _run("""good(); smLoad(false); await settle(); var o = {};
      T += 170000; smRender(); o.at_170 = [$('sm-head').textContent, $('sm-decision-box').classList.contains('old')];
      T += 20000; smRender(); o.at_190 = [$('sm-head').textContent, $('sm-decision-box').classList.contains('old'), $('sm-radar-box').classList.contains('old'), $('sm-outlook-box').classList.contains('old'), $('sm-head').className];
      smLoad(false); await settle(); o.again = [$('sm-head').textContent, $('sm-decision-box').classList.contains('old')];
      return o;""")
    assert r["at_170"] == ["SignalMesh for GOLD (this chart: XAUUSD) \u00b7 the main Terminal was asked 3 min ago. Display only.", False]
    assert r["at_190"] == ["SignalMesh for GOLD (this chart: XAUUSD) \u00b7 STALE: the main Terminal was asked 3 min ago. Display only.", True, True, True, "fine amber"]
    assert r["again"] == ["SignalMesh for GOLD (this chart: XAUUSD) \u00b7 the main Terminal was asked 0 s ago. Display only.", False]


def test_another_chart_symbol_removes_the_first_symbols_answers_before_the_new_ones_come():
    r = _run("""good(); smLoad(false); await settle(); var o = {first: text('sm-decision-box').slice(0, 9)};
      CH.sym = 'USTEC'; NEWS.key = '7|USTEC'; NEWS.data = null; smRender(); o.between = [lines('sm-radar-box'), lines('sm-outlook-box'), lines('sm-decision-box'), $('sm-head').textContent];
      NEWS.data = {asset: 'US100'}; NET = {}; smLoad(false); smRender(); o.asking = lines('sm-decision-box'); await settle(); o.after = lines('sm-decision-box');
      return o;""")
    assert r["first"] == "PLAN WAIT"
    assert r["between"] == [["\u2014"], ["\u2014"], ["\u2014"], "reading the platform\u2019s name for USTEC\u2026"]
    assert r["asking"] == ["reading\u2026"]
    assert r["after"] == ["NOT READ: the main Terminal did not answer. Nothing is shown in its place."]


# ---------------------------------------------------------------- the page and the platform

def test_the_tab_has_its_three_boxes_its_six_links_and_the_words_that_say_whose_prices_these_are():
    html = (TT / "terminal.html").read_text(encoding="utf-8")
    part = html[html.index('<div class="sd-body hide" id="sd-sm">'):html.index("</aside>", html.index('id="sd-sm"'))]
    found = dict(re.findall(r'<a class="sm-[lo]" id="([a-z-]+)" href="([^"]+)" target="_blank" rel="noopener">', part))
    assert found == LINKS and part.count("<a ") == 6
    for box in ("sm-head", "sm-radar-box", "sm-outlook-box", "sm-decision-box"):
        assert f'id="{box}"' in part
    assert "<script" not in part and "<iframe" not in part and "<form" not in part and "<button" not in part and "<input" not in part
    assert "not about this broker’s prices. Display only: nothing here reaches the ticket or an order." in part
    side = _src("_tt_side.js")
    assert "['sm', 'SignalMesh']" in side and "var SM_BASE = '/terminal/api/terminal', SM_EVERY_MS = 60000, SM_OLD_S = 180, SM_ANSWER_OLD_S = 3600;" in side
    assert side.count("fetch(") == 1 and "fetch(SM_BASE + path, {credentials: 'same-origin', headers: {'Accept': 'application/json'}})" in side


def test_the_platform_itself_asks_the_main_terminal_nothing_and_no_order_code_reads_the_tab():
    """The read is the BROWSER'S, with the user's own login. No Python of the Trading Terminal knows the main Terminal's doors."""
    for path in list((ROOT / "app" / "services" / "tt").glob("*.py")) + [ROOT / "app" / "routers" / "trade_terminal.py", ROOT / "app" / "models" / "tt.py"]:
        text = path.read_text(encoding="utf-8")
        assert "/terminal/api" not in text and "api/terminal" not in text, path.name
    for path in (ROOT / "agents" / "terminal_bridge").glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "early-move" not in text and "api/terminal" not in text, path.name


def test_the_page_served_to_a_signed_in_user_carries_the_tab(client, admin_client):
    from tests._tt_fake import HDR, PREFIX, add_account, enrol, switch_on

    switch_on(admin_client, execution=False)
    try:
        fb, bid = enrol(admin_client, "sm tab bridge 5318")
        fp = next(b for b in admin_client.get(PREFIX + "/accounts.json").json()["bridges"] if b["id"] == bid)["fingerprint"]
        add_account(admin_client, bid, fp, login="75401")                      # 75401: a login of this file alone
        page = admin_client.get(PREFIX)
        assert page.status_code == 200
        for ident, href in LINKS.items():
            assert f'id="{ident}" href="{href}" target="_blank" rel="noopener"' in page.text, ident
        assert "function smLoad(force)" in page.text and 'id="sm-decision-box"' in page.text
    finally:
        admin_client.post(PREFIX + "/flags", json={"key": "trading_terminal", "on": False}, headers=HDR)
