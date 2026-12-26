"""CRYPTO HUNTER TERMINAL, v5.301 — an alert on a drawing, and the screen's new parts put together.

Shyam, 26 Dec 2026: "Alerts on a drawing", then "ok keep that and go and finish rest job sir." The alert was built
BROWSER ONLY (no table, no write route, nothing for the server to send): it lives with the drawing in the browser's
own storage and is judged by the page on the STORED CLOSED bars it receives. Its JavaScript has no machine test; it
was run in a headless browser against a stand-in (CHANGELOG 5.301 says what was seen). What a test can hold is held
here: the script sends nothing, judges closed stored bars only, says where its limits are, and the page wires it.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TPL = ROOT / "app" / "templates" / "dash" / "cryptohunter"


def test_an_alert_on_a_drawing_is_the_browsers_own_and_is_judged_on_stored_closed_bars():
    draw = (TPL / "_terminal_draw.js").read_text()
    page = (TPL / "terminal.html").read_text()
    # nothing leaves the browser: no request of any kind in the drawing script, one storage key, one writer
    for word in ("fetch(", "PREFIX", "XMLHttpRequest", "sendBeacon", "new WebSocket(", ".send(", "method:", "'POST'", "http://", "https://", "innerHTML", "document.cookie"):
        assert word not in draw, word
    assert draw.count("localStorage.setItem(DKEY") == 1
    # only a line that has a price at a later bar can carry one; what is read back from storage is rebuilt field by field
    assert "var ALERT_TYPES = {hline: 1, trend: 1, ray: 1};" in draw and draw.index("var ALERT_TYPES") < draw.index("alert: aRead(d)")     # known before storage is read
    assert "if (!a || !ALERT_TYPES[d.type] || !TFSEC[a.tf] || !isFinite(a.from)) return undefined;" in draw
    # judged where the page receives its STORED closed bars, on the bars of the timeframe it was set on, each bar once
    assert page.count("alertCheck(p);") == 1 and page.index("p.bars = c.candles || [];") < page.index("alertCheck(p);") < page.index("p.stream = lastStored === null")
    body = draw[draw.index("function alertCheck(p)"):draw.index("function drawNote()")]
    assert "bars = p.bars" in body and "allBars(" not in body and "p.stream" not in body                    # never the live stream, never a forming bar
    assert "a.tf !== p.tf" in body and "a.from = bars[k].time;" in body and "a.fired || a.ended" in body      # one shot; a bar is not judged twice
    assert "(c0 < v0 && c1 >= v1) || (c0 > v0 && c1 <= v1)" in body                                          # a CLOSE on the other side of the line
    assert "a.gap = true" in body and "NOT CHECKED" in draw                                                  # bars that were never on the screen are said, not assumed
    assert "a.sig !== aSig(d)" in body                                                                        # a moved line is watched afresh
    # refusals say why
    for words in ("NO ALERT — only a horizontal line, a trend line or a ray can carry one", "NO ALERT — this ray runs into the past", "NO ALERT — this line ends before the newest closed bar",
                  "NO ALERT — this chart has no stored closed bar to start from"):
        assert words in draw, words
    # it says what it is and where it stops
    for words in ("only while this page is open in this browser", "your own line, not a signal", "FOUND LATE: this page was not reading when it happened", "ALERT ENDED"):
        assert words in draw, words
    # the line as it is DRAWN: on a logarithmic price scale the straight line is not straight in price
    assert "state.scale.log ? Math.exp(Math.log(a.p) + f * (Math.log(b.p) - Math.log(a.p))) : a.p + f * (b.p - a.p)" in draw
    # the page: a bell on the tool rail (a phone has no right-click), the message box, and the bars still read in a background tab
    assert 'data-draw-act="alert"' in page and ".t-alerts {" in page and "else if (aCount()) load(false);" in page
    assert "add('Alert when a closed ' + p.tf + ' bar crosses this line'" in draw and "add('Remove the alert of this line'" in draw


def test_no_server_part_was_added_for_alerts_on_a_drawing():
    router = (ROOT / "app" / "routers" / "crypto_hunter.py").read_text()
    block = router.split("# ── terminal (v5.297)")[1].split("# ── admin")[0]
    assert "@router.post(" not in block and "@router.put(" not in block and "@router.delete(" not in block and ".commit(" not in block and "audit(" not in block
    assert not re.search(r"drawing|draw_alert", block, re.I)


def test_the_four_tokenized_stock_pairs_found_admitted_are_excluded_by_name():
    """Shyam, 26 Dec 2026, on the finding in his R2 paste: "yes add them to the exclusion list sir". NVDAB, MUB, MSTRB and
    SKHYB had been admitted and had produced 121 paper results. Only the four bases seen on the box; the older eight stay."""
    from cryptohunter.config import load_universe_rule

    listed = load_universe_rule()["exclude_bases_tokenized_stocks"]
    assert {"NVDAB", "MUB", "MSTRB", "SKHYB"} <= set(listed) and {"SPCX", "SPCXB", "SOXL", "SOXLB", "SNDK", "SNDKB", "CRCL", "CRCLB"} <= set(listed)
    assert len(listed) == len(set(listed)) == 12
    src = (ROOT / "cryptohunter" / "universe.py").read_text()
    assert 'ex_tokenized = set(rule.get("exclude_bases_tokenized_stocks") or [])' in src and "elif s.base in ex_tokenized:" in src       # the list is what the rule reads
