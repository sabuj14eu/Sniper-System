"""5.305 — the Any Asset Chart finds the price of the next pair by itself, and the two screens lead to each other.

Shyam, 27 Dec 2026: "All Asset page problem is price action mean btc price 49000 but eth 1500 so display not go
automatic and another one button need crypto termina to come any asset terminal."

THE FAULT, seen in a browser on real bars before anything was changed: after the price axis was moved by hand (on a
phone a thumb on the right edge does it), the chart library switches its automatic price scale OFF and keeps the range.
The page reset only the TIME range for a new pair, so the next pair (60 after 1,600) was drawn far outside the kept
range: an empty chart. The page had no way back either.

What is held here, in the page's own source (the browser run is in the release note):
- a new pair or timeframe puts every price scale back on automatic, BEFORE the time range is set;
- a button brings the automatic scale back at any time;
- the Crypto Terminal has a button to this page that carries its pair and timeframe; this page has one back, on a
  phone too;
- none of it reads, stores or asks anything new: templates only.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VIEWER = ROOT / "app" / "templates" / "dash" / "cryptohunter" / "viewer.html"
TERMINAL = ROOT / "app" / "templates" / "dash" / "cryptohunter" / "terminal.html"


def test_a_new_pair_puts_the_price_scale_back_on_automatic():
    src = VIEWER.read_text()
    assert "function autoPrice()" in src and "applyOptions({autoScale: true})" in src
    fit = src[src.index("if (C.fit) {"):]
    fit = fit[:fit.index("C.fit = false")]
    assert "autoPrice();" in fit and fit.index("autoPrice();") < fit.index("setVisibleLogicalRange")        # price first, then time
    assert "if (fresh) { D = null; C.fit = true;" in src                 # a new pair and a new timeframe are both a fresh reading
    # the scales of the lower panes too: a study drawn after a hand-moved scale would stay lost otherwise
    body = src[src.index("function autoPrice()"):][:400]
    for name in ("C.candle", "C.rsi", "C.macdH", "C.delta", "C.cvd", "C.study"):
        assert name in body, name


def test_a_button_brings_the_automatic_scale_back():
    src = VIEWER.read_text()
    assert 'id="auto"' in src and "$('auto').addEventListener('click'" in src
    handler = src[src.index("$('auto').addEventListener('click'"):][:200]
    assert "C.fit = true" in handler and "paint(D)" in handler           # the bars already read are drawn again: nothing is asked
    assert "fetch(" not in handler and "load(" not in handler


def test_the_two_screens_lead_to_each_other():
    term, view = TERMINAL.read_text(), VIEWER.read_text()
    assert 'id="cht-any"' in term and 'href="{{ prefix }}/viewer"' in term
    js = term[term.index("getElementById('cht-any')"):][:420]
    assert "state.symbol" in js and "state.tf" in js and "/viewer?symbol=" in js       # it opens the pair and timeframe on the screen
    assert view.count('href="/crypto-hunter/terminal"') == 2            # in the bar, and at the foot where a phone shows it
    back = view[view.index('id="to-terminal"'):][:260]
    assert "only-wide" not in back

