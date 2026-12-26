"""CRYPTO HUNTER TERMINAL, v5.298 — panes of their own, the crypto studies, Market Watch, the phone layout.

What these hold (his order of 25 Dec 2026: "Need more better indicator ... this hunter special for crypto ... then
update mobile friendly and Market watch should show as like tradingview ... if any error that also need to fix", and
his report the same evening: "eth 1580 but zecusdt 819 so when click eth to zecusdt it is not show in desk"):

- The new studies are ARITHMETIC ON STORED CLOSED BARS and nothing else: Bollinger, MACD (the scanner's own EMA), and the
  buy / sell delta from the exchange's own taker volume, with its running sum that starts again at a hole.
- The perpetual's funding and open interest are read by the BROWSER, from one configured public address, only beside real
  Binance candles; this server opens no connection for them and stores nothing.
- The status strip can be read AGAIN while the screen stays open.
- What a browser does (panes, a tap, the price window after a pair change) cannot be run by pytest. Those were run in a
  real browser against a stand-in stream before the release; here the SOURCE is held where the behaviour lives, and each
  such assertion says it is a source assertion.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from tests.test_crypto_hunter_5297_terminal import NOW, TEMPLATE, _at, scanned  # noqa: F401  (the same synthetic scan)

ROOT = Path(__file__).resolve().parents[1]


def _row(i, close, qv=1000.0, tbq=600.0, step=15, start=datetime(2026, 10, 20, tzinfo=timezone.utc)):
    return SimpleNamespace(open_time=start + timedelta(minutes=step * i), open=close, high=close + 1, low=close - 1, close=close, volume=10.0,
                           quote_volume=qv, taker_buy_quote=tbq, n_trades=5, source="binance")


# ── the arithmetic ──────────────────────────────────────────────────────

def test_bollinger_is_the_sma_and_two_population_deviations_and_nothing_before_n_bars():
    from cryptohunter.terminal import BB_MULT, BB_PERIOD, bollinger_series, sma_series

    assert (BB_PERIOD, BB_MULT) == (20, 2.0)
    mid, up, lo = bollinger_series([1.0, 2.0, 3.0, 4.0, 5.0], 3, 2.0)
    assert mid[:2] == up[:2] == lo[:2] == [None, None]
    sd = (2.0 / 3.0) ** 0.5                                            # population deviation of 1, 2, 3 (and of 2, 3, 4)
    assert mid[2:] == [2.0, 3.0, 4.0]
    assert up[2] == pytest.approx(2.0 + 2 * sd) and lo[4] == pytest.approx(4.0 - 2 * sd)
    closes = [100 + (i * 7) % 13 - 0.3 * i for i in range(80)]
    m20 = bollinger_series(closes)[0]
    assert m20 == pytest.approx(sma_series(closes, 20), nan_ok=False) if all(v is not None for v in m20) else m20[:19] == [None] * 19
    assert [a for a in m20[19:]] == pytest.approx(sma_series(closes, 20)[19:])
    assert bollinger_series([5.0] * 30)[1][-1] == bollinger_series([5.0] * 30)[2][-1] == 5.0        # a flat market has no width


def test_macd_is_the_scanners_own_ema_arithmetic_at_every_bar():
    from cryptohunter.terminal import MACD_FAST, MACD_SIGNAL, MACD_SLOW, ema_series, macd_series

    assert (MACD_FAST, MACD_SLOW, MACD_SIGNAL) == (12, 26, 9)
    closes = [100 + 5 * ((i * 37) % 11) / 11 + 0.1 * i for i in range(120)]
    macd, sig, hist = macd_series(closes)
    e12, e26 = ema_series(closes, 12), ema_series(closes, 26)
    first = next(i for i, v in enumerate(macd) if v is not None)
    assert first == next(i for i, v in enumerate(e26) if v is not None)              # no macd before the slow average exists
    for i in range(first, len(closes)):
        assert macd[i] == pytest.approx(e12[i] - e26[i], abs=1e-12)
    want = ema_series(macd[first:], 9)
    assert sig[:first] == [None] * first and sig[first:] == want
    for m, s, h in zip(macd, sig, hist):
        assert (h is None) == (m is None or s is None)
        if h is not None:
            assert h == pytest.approx(m - s, abs=1e-12)
    assert macd_series([1.0] * 10) == ([None] * 10, [None] * 10, [None] * 10)          # too few bars: nothing, not a zero


def test_the_delta_is_the_exchanges_two_numbers_and_the_running_sum_starts_again_at_a_hole():
    from cryptohunter.terminal import cvd_series, taker_delta

    assert taker_delta(_row(0, 100, qv=1000.0, tbq=600.0)) == 200.0                      # buyers 600, sellers 400
    assert taker_delta(_row(0, 100, qv=1000.0, tbq=None)) is None and taker_delta(_row(0, 100, qv=None, tbq=5.0)) is None
    rows = [_row(i, 100, 1000.0, t) for i, t in enumerate((600.0, 400.0, 500.0, 700.0))]
    assert cvd_series(rows, "15m") == ([200.0, 0.0, 0.0, 400.0], 0)
    # a bar with no taker volume: unknown there, and the sum starts again after it (never carried across)
    rows[1].taker_buy_quote = None
    assert cvd_series(rows, "15m") == ([200.0, None, 0.0, 400.0], 1)
    # a missing bar in the series: the sum starts again at the first bar after the hole
    holed = [_row(0, 100, 1000.0, 600.0), _row(1, 100, 1000.0, 600.0), _row(3, 100, 1000.0, 700.0)]
    assert cvd_series(holed, "15m") == ([200.0, 400.0, 400.0], 1)
    assert cvd_series([], "15m") == ([], 0)


def test_the_chart_answer_carries_the_new_studies_on_its_own_bars_only(scanned):
    from cryptohunter.models import ChCandle
    from cryptohunter.terminal import STUDIES, chart, taker_delta

    assert [s[0] for s in STUDIES] == ["ribbon", "bb", "macd", "delta"] and all(s[3] is False for s in STUDIES)      # off until switched on
    db, _ = scanned
    c = chart(db, "BTCUSDT", "15m", NOW, 300)
    times = [b["time"] for b in c["candles"]]
    for series in (c["bb"]["mid"], c["bb"]["upper"], c["bb"]["lower"], c["macd"]["macd"], c["macd"]["signal"], c["macd"]["hist"], c["delta"], c["cvd"]):
        assert series and all(pt["time"] in set(times) for pt in series) and [pt["time"] for pt in series] == sorted(pt["time"] for pt in series)
    last = db.query(ChCandle).filter_by(symbol="BTCUSDT", tf="15m").filter(ChCandle.open_time <= NOW - timedelta(minutes=15)).order_by(ChCandle.open_time.desc()).first()
    assert c["delta"][-1]["value"] == taker_delta(last) == c["candles"][-1]["delta"] and c["candles"][-1]["trades"] == last.n_trades
    assert c["taker_bars"] == len([b for b in c["candles"] if b["delta"] is not None]) > 0
    assert c["cvd"][0]["value"] == c["delta"][0]["value"]                                # summed from the first bar on the screen
    assert c["cvd"][-1]["value"] == pytest.approx(sum(pt["value"] for pt in c["delta"])) or c["cvd_restarts"] > 0
    up, lo = {p["time"]: p["value"] for p in c["bb"]["upper"]}, {p["time"]: p["value"] for p in c["bb"]["lower"]}
    assert all(up[t] >= lo[t] for t in up)
    empty = chart(db, "NOPEUSDT", "15m", NOW, 300)                                         # an unknown pair: empty series, never a guess
    assert empty["bb"] == {"mid": [], "upper": [], "lower": []} and empty["delta"] == [] and empty["cvd"] == [] and empty["taker_bars"] == 0


def test_the_market_watch_rows_carry_the_scans_own_price_change_and_volume(scanned):
    from cryptohunter.models import ChCandidate
    from cryptohunter.terminal import watchlist

    db, run = scanned
    wl = watchlist(db, NOW)
    for r in wl["rows"]:
        c = db.query(ChCandidate).filter_by(run_id=run.run_id, symbol=r["symbol"], family=r["family"]).first()
        assert (r["price"], r["pct_change_24h"], r["quote_volume_24h"]) == (c.price, c.pct_change_24h, c.quote_volume_24h)
    assert any(r["quote_volume_24h"] for r in wl["rows"])


# ── the perpetual: the browser's reading, one configured address ────────

def test_the_perpetual_address_is_a_setting_and_this_server_never_calls_it():
    from cryptohunter import terminal
    from cryptohunter.settings import CryptoHunterSettings
    from cryptohunter.terminal import perp_address

    assert CryptoHunterSettings().binance_perp_url == "https://fapi.binance.com"
    assert perp_address(SimpleNamespace(binance_perp_url="https://fapi.binance.com/")) == "https://fapi.binance.com"
    for bad in ("http://plain.example", "", "javascript:alert(1)", 'https://a"b', "https://a b", "//x", None):
        assert perp_address(SimpleNamespace(binance_perp_url=bad)) == ""
    assert perp_address(SimpleNamespace()) == ""                                           # no such setting: no address, the page says so
    used = set()
    for f in (ROOT / "cryptohunter").rglob("*.py"):
        if "binance_perp_url" in f.read_text():
            used.add(f.name)
    assert used == {"settings.py", "terminal.py"}                                          # no scanner, provider or loop reads it
    code = Path(terminal.__file__).read_text()
    assert "requests" not in code and "httpx" not in code and "urllib" not in code


def test_the_page_reads_the_perpetual_only_beside_real_candles_and_says_when_it_cannot(scanned, user_client, monkeypatch):
    _at(monkeypatch)
    html = user_client.get("/crypto-hunter/terminal").text
    assert 'data-perp="https://fapi.binance.com"' in html
    for key in ("bb", "macd", "delta", "volume", "rsi", "funding", "oi"):
        assert html.count(f'data-show="{key}"') == 1, key
    assert "another market than these SPOT candles" in html
    src = TEMPLATE.read_text()                                                            # SOURCE assertions from here
    assert "fapi." not in src                                                             # the address is the setting's, never written into the page
    assert "TEST DATA — a synthetic market has no perpetual" in src and "p.c.source !== 'binance'" in src
    assert "'NOT READ (' + err + ') — nothing is drawn'" in src
    assert "SHOW0 = LINES.reduce" in src and "funding: false, oi: false" in src            # off until he switches it on
    assert "/fapi/v1/fundingRate?symbol=" in src and "/futures/data/openInterestHist?symbol=" in src
    # a rate or a reading is drawn on the chart's OWN bars only, and an old rate is not carried beside a later bar
    assert "p.bars.forEach(function (b) { if (map[b.time] !== undefined)" in src and "b.time - cur.t <= FUND_MAX_AGE" in src


# ── the strip, read again ───────────────────────────────────────────────

def test_the_status_strip_can_be_read_again_alone(scanned, user_client, monkeypatch):
    _at(monkeypatch)
    r = user_client.get("/crypto-hunter/terminal/strip")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    assert r.text.count('data-ch-strip="1"') == 1 and "<html" not in r.text and "<script" not in r.text
    page = user_client.get("/crypto-hunter/terminal").text
    strip_of = lambda t: re.sub(r"\s+", " ", t.split('data-ch-strip="1"')[1].split("</div>")[0])        # noqa: E731
    assert strip_of(r.text) == strip_of(page)                                              # the same words the page was given
    src = TEMPLATE.read_text()
    assert "PREFIX + '/terminal/strip'" in src and "STATUS NOT READ AGAIN" in src           # and a failed re-read is said, not hidden


# ── the screen (SOURCE assertions; the behaviour was run in a browser) ──

def test_each_study_under_the_candles_has_a_pane_and_an_axis_of_its_own():
    src = TEMPLATE.read_text()
    assert "var SUBS = [['volume', 1], ['rsi', 2], ['macd', 3], ['delta', 4], ['funding', 5], ['oi', 6]];" in src
    for series, pane in (("p.volume", 1), ("p.volmed", 1), ("p.rsi", 2), ("p.macdH", 3), ("p.macdL", 3), ("p.delta", 4), ("p.cvd", 4), ("p.funding", 5), ("p.oi", 6)):
        assert re.search(re.escape(series) + r" = chart\.addSeries\(LW\.\w+, .*?, %d\);" % pane, src, re.S), series
    assert "ps[d[1]].setVisible(!!state.show[d[0]])" in src
    assert "priceScaleId: 'vol'" not in src and "priceScaleId: 'rsi'" not in src and "t-band" not in src      # the 5.297 overlays on the price pane are gone
    assert "createSeriesMarkers(p.candle" in src and ".setMarkers(marks)" in src


def test_a_new_pair_fits_its_own_prices_again():
    """His report: ETH at 1580, then ZEC at 819 "show very down". A price axis moved by hand kept its window when the pair
    changed. The pair-change branch of fillPane now puts the price axis back to auto, and the button follows the chart."""
    src = TEMPLATE.read_text()
    branch = src.split("if (p.sym !== sym) {")[1].split("p.sym = sym;")[0]
    assert "p.chart.priceScale('right').applyOptions({autoScale: true}); state.scale.auto = true; markControls();" in branch
    assert "function syncAuto()" in src and "syncAuto(); } }, 1000);" in src
    assert "autoScale: state.scale.auto}" not in src                                       # a new chart never starts on a remembered hand-set window


def test_the_phone_layout_is_one_view_at_a_time_and_the_market_watch_is_a_table(scanned, user_client, monkeypatch):
    _at(monkeypatch)
    html = user_client.get("/crypto-hunter/terminal").text
    assert '<meta name="viewport" content="width=device-width, initial-scale=1">' in html
    assert re.findall(r'<button type="button" data-mview="(\w+)"', html) == ["chart", "watch", "plans", "tools"]
    assert re.findall(r'<button type="button" data-sort="(\w+)"', html) == ["symbol", "last", "chg", "vol"]
    assert 'id="cht-wl-live"' in html and 'id="cht-wl-detail"' in html
    src = TEMPLATE.read_text()
    assert "@media (max-width: 1023px)" in src and "window.matchMedia('(max-width: 1023px)')" in src
    for view, panel in (("chart", ".t-center"), ("watch", ".t-watch"), ("plans", ".t-side"), ("tools", ".t-toolbox")):
        assert f'#cht:not([data-mview="{view}"]) {panel}' in src
    # Market Watch: live numbers only for rows that are not test data, and the chip says which numbers are on the screen
    assert "WL.rows.filter(function (r) { return !r.test_data; })" in src and "'SCAN PRICES'" in src and "@miniTicker" in src
    # a plan's four levels each say what happened, read from the signal's stored life
    assert "function levelStates(s)" in src and "from the signal\\'s stored life" in src and "'WAITING'" in src and "'HIT'" in src


# ── a plan on the chart carries its card's verdict, re-read at every reading ──

def test_the_terminal_repeats_the_cards_own_verdict_on_each_signal_and_judges_nothing_itself(scanned, user_client, monkeypatch):
    """His word of 25 Dec: "All indicator entry should refresh ... anytime i see this then can trade mean set pending
    order". Whether a pending order may be set from a signal NOW is the Cards page's judgment (`session_cards`); the
    terminal repeats it, signal by signal, at every reading, and adds no rule of its own."""
    from cryptohunter.readmodel import session_cards
    from cryptohunter.terminal import pending_states

    db, _ = scanned
    cards = session_cards(db, NOW, show_all=True)
    assert cards["all_cards"], "the synthetic scan writes signals"
    sym = cards["all_cards"][0]["symbol"]
    mine = pending_states(db, sym, NOW)
    want = {c["signal_id"]: (bool(c["valid"]), c["pending_block"]) for c in cards["all_cards"] if c["symbol"] == sym}
    assert {k: (v["valid"], v["block"]) for k, v in mine["signals"].items()} == want and mine["run"] == cards["run"]
    assert all(v["valid"] == (v["block"] == "") for v in mine["signals"].values())
    # two hours later on the same rows the scan is old: no signal is a pending card, and the reason is the Cards page's own
    late = pending_states(db, sym, NOW + timedelta(hours=2))
    assert late["run"]["ok"] is False and "min old" in late["run"]["reason"] and not any(v["valid"] for v in late["signals"].values())
    assert pending_states(db, "", NOW)["signals"] == {} and pending_states(db, "NOPEUSDT", NOW)["signals"] == {}
    _at(monkeypatch)
    d = user_client.get(f"/crypto-hunter/terminal/data?symbol={sym}&tfs=15m").json()
    assert d["pending"]["signals"].keys() == want.keys() and d["pending"]["judged_at"].startswith("2026-10-21T12:00")
    src = TEMPLATE.read_text()                                                            # SOURCE: the words on the plan card
    assert "PENDING CARD NOW — every check passed at this reading" in src and "'not a pending card now: ' + pv.block" in src
    assert "NO PENDING CARD NOW — ' + pend.run.reason" in src
    code = (ROOT / "cryptohunter" / "terminal.py").read_text().split("def pending_states")[1].split("\ndef ")[0]
    assert "session_cards(db, now, show_all=True)" in code and "if " in code and ">" not in code.replace("->", "")        # it compares no number of its own


def test_full_screen_always_has_a_way_back_on_the_screen():
    """His report of 25 Dec: "click full-screen then can not have button to old screen". Full screen hides the top bar,
    which held the only button; a phone has no Esc key. The way out is a button in the row full screen KEEPS. (SOURCE.)"""
    src = TEMPLATE.read_text()
    # v5.299: the tool row moved under the chart and the TOP BAR is the row full screen keeps; the button lives there.
    hidden = src.split("#cht.full .t-info,")[1].split("{")[0]
    assert ".t-top" not in hidden and "#cht-unfull" not in hidden                         # the top bar stays in full screen
    bar = src.split('<header class="t-top">')[1].split("</header>")[0]
    assert 'id="cht-unfull"' in bar and "Exit full screen" in bar
    assert "#cht.full .t-onlyfull { display: inline-flex;" in src and ".t-onlyfull { display: none; }" in src
    assert "$('cht-unfull').addEventListener('click', function () { root.classList.remove('full'); markControls(); });" in src


# ── the trend ribbon: a band between two EMAs and a word where it turns. UNTESTED, display only ──

def _wave(n, period=160, amp=40.0):
    import math
    return [_row(i, 1000.0 + amp * math.sin(2 * math.pi * i / period)) for i in range(n)]


def test_the_ribbon_turns_on_the_closed_bar_where_the_fast_average_changes_side_and_a_later_candle_never_moves_it():
    """His word of 25 Dec: "yes sir add ribbon and buy sell label this is just test". A turn is read from bars at or
    before its own bar, so cutting the series short must leave every earlier turn where it was."""
    from cryptohunter.terminal import RIBBON_FAST, RIBBON_SETTLE, RIBBON_SLOW, ema_series, ribbon_series

    assert (RIBBON_FAST, RIBBON_SLOW, RIBBON_SETTLE) == (20, 50, 200)
    rows = _wave(900)
    band, turns = ribbon_series(rows, "15m")
    closes = [r.close for r in rows]
    f, s = ema_series(closes, 20), ema_series(closes, 50)
    assert band[:49] == [None] * 49 and band[49] is not None                              # nothing before the slow average exists
    assert all(b[:2] == (f[i], s[i]) and b[2] == (1 if f[i] > s[i] else -1) for i, b in enumerate(band) if b)
    assert len(turns) >= 8 and [t[1] for t in turns] == [("BUY", "SELL")[k % 2] if turns[0][1] == "BUY" else ("SELL", "BUY")[k % 2] for k in range(len(turns))]
    for i, side, _ in turns:                                                               # each turn IS the bar of the change of side
        assert (band[i][2], band[i - 1][2]) == ((1, -1) if side == "BUY" else (-1, 1))
    assert [ok for i, _, ok in turns] == [i >= 200 for i, _, _ in turns] and any(not ok for _, _, ok in turns)      # no word near the start
    for cut in (260, 431, 600, 899):                                                       # NO REPAINT: a later candle changes no earlier turn
        assert ribbon_series(rows[:cut], "15m")[1] == [t for t in turns if t[0] < cut]
        assert ribbon_series(rows[:cut], "15m")[0] == band[:cut]
    holed = rows[:500] + [_row(i + 7, r.close) for i, r in enumerate(rows[500:], start=500)]            # seven bars missing before bar 500
    hole_turns = ribbon_series(holed, "15m")[1]
    first_after = [t for t in hole_turns if t[0] == 500]
    assert all(t[2] is False for t in first_after)                                         # never a word across a hole
    assert ribbon_series([], "15m") == ([], []) and ribbon_series(rows[:30], "15m") == ([None] * 30, [])


def test_the_chart_carries_the_ribbon_as_untested_and_the_page_draws_it_only_when_switched_on(scanned, user_client, monkeypatch):
    from cryptohunter.terminal import STUDIES, chart

    db, _ = scanned
    c = chart(db, "SOLUSDT", "15m", NOW, bars=120)
    rb = c["ribbon"]
    assert rb["tested"] is False and (rb["fast"], rb["slow"], rb["settle"]) == (20, 50, 200) and rb["state"] in ("UP", "DOWN")
    times = [k["time"] for k in c["candles"]]
    assert rb["band"] and {b["time"] for b in rb["band"]} <= set(times) and all(set(b) == {"time", "fast", "slow", "up"} for b in rb["band"])
    line = {x["time"]: x["value"] for x in c["lines"]["ema20"]}
    assert all(b["fast"] == line[b["time"]] and b["up"] == (b["fast"] > b["slow"]) for b in rb["band"])      # the chart's own EMA 20, not another one
    closes = {k["time"]: k["close"] for k in c["candles"]}
    assert all(t["time"] in closes and t["close"] == closes[t["time"]] and t["side"] in ("BUY", "SELL") for t in rb["turns"])
    assert chart(db, "NOPEUSDT", "15m", NOW)["ribbon"]["band"] == [] and chart(db, "NOPEUSDT", "15m", NOW)["ribbon"]["state"] is None
    row = [d for d in STUDIES if d[0] == "ribbon"][0]
    assert row[2] == "price" and row[3] is False and "UNTESTED" in row[1]                  # off until he switches it on, and named for what it is
    _at(monkeypatch)
    page = user_client.get("/crypto-hunter/terminal?symbol=SOLUSDT").text
    assert 'data-show="ribbon"' in page and "UNTESTED: no test of this rule has been run, no rule reads it, and it is not the scanner's plan" in page
    src = TEMPLATE.read_text()                                                             # SOURCE: what the browser does with it
    draw = src.split("function drawRibbon")[1].split("function ribbonPrimitive")[0]
    assert "if (!state.show.ribbon ||" in draw and "if (b[i].time - b[i - 1].time !== step) continue;" in draw
    marks = src.split("function ribbonMarks")[1].split("function drawRibbon")[0]
    assert "p.ribMarks.setMarkers(!on ? [] : rb.turns.map(" in marks and "text: t.side" in marks
    assert "' · UNTESTED · not the scanner\\'s plan'" in src and "No test of this rule has been run; display only." in src
    code = (ROOT / "cryptohunter" / "terminal.py").read_text().split("def ribbon_series")[1].split("\ndef ")[0]
    assert "ChSignal" not in code and "db." not in code                                    # it writes nothing and reads no plan
