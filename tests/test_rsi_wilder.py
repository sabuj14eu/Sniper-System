"""Item 8 (FIVE_CHECKS 2026-12-02): scanner.rsi is not Wilder's, and a flat series reads 100.0.

`scanner.rsi` is READ BY GATES AND STORED: scan conditions (rsi_min / rsi_max, saved scans), every
ScanObservation.snapshot['rsi'], and the same arithmetic is the backtest / Strategy Factory / Model Lab feature.
So it is NOT changed in place. `rsi_wilder` stands BESIDE it and the page says which is which."""
from __future__ import annotations

import pytest


def _reference_wilder(closes, n):
    """An independent, deliberately naive Wilder RSI: explicit lists, no shared code with the platform."""
    ch = [b - a for a, b in zip(closes, closes[1:])]
    g = [max(x, 0.0) for x in ch]
    l = [max(-x, 0.0) for x in ch]
    ag, al = sum(g[:n]) / n, sum(l[:n]) / n
    for i in range(n, len(ch)):
        ag, al = (ag * (n - 1) + g[i]) / n, (al * (n - 1) + l[i]) / n
    return 100.0 - 100.0 / (1.0 + ag / al)


def test_rsi_wilder_known_answer_by_hand():
    """period 3, closes 10, 11, 10, 12, 13, 12 (changes +1, -1, +2, +1, -1):
        seed on the first 3 changes: avg gain = (1 + 2) / 3 = 1, avg loss = 1 / 3
        +1: gain = (1 * 2 + 1) / 3 = 1        loss = (1/3 * 2 + 0) / 3 = 2/9
        -1: gain = (1 * 2 + 0) / 3 = 2/3      loss = (2/9 * 2 + 1) / 3 = 13/27
        RS = (2/3) / (13/27) = 18/13;  RSI = 100 - 100 / (31/13) = 100 - 41.935 = 58.06 -> 58.1
    The simple-average `rsi` gives 75.0 on the same closes: the two are different measurements."""
    from app.services.scanner import rsi, rsi_wilder

    closes = [10.0, 11.0, 10.0, 12.0, 13.0, 12.0]
    assert rsi_wilder(closes, period=3) == 58.1
    assert rsi(closes, period=3) == 75.0                                    # unchanged, beside it
    assert rsi_wilder(closes[:4], period=3) == 75.0                         # seed only: the two agree on n + 1 closes
    assert rsi_wilder(closes[:3], period=3) is None                         # under period + 1 closes


def test_rsi_wilder_matches_the_published_14_period_worked_example():
    """The widely published 14-period worked example (closes 44.34 … 46.28): the first RSI, at the 15th close, is
    70.5 (avg gain 0.2386, avg loss 0.1000 -> RS 2.39 -> 70.46 on these rounded closes), and the next ones follow
    by Wilder smoothing. Each value is also checked against an independent naive implementation in this file."""
    from app.services.scanner import rsi_wilder

    c = [44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.10, 45.42, 45.84, 46.08, 45.89, 46.03, 45.61, 46.28,
         46.28, 46.00, 46.03, 46.41, 46.22, 45.64]
    first = rsi_wilder(c[:15])
    assert first == round(_reference_wilder(c[:15], 14), 1) and 70.0 < first < 71.0
    for end in range(15, len(c) + 1):
        assert rsi_wilder(c[:end]) == round(_reference_wilder(c[:end], 14), 1)
    assert rsi_wilder(c) == pytest.approx(57.9, abs=0.2)


def test_rsi_wilder_edges_are_defined_and_a_flat_series_is_none_not_100():
    """all up -> 100.0, all down -> 0.0. A FLAT series has no gain and no loss: RS is 0 / 0, which is not a
    reading — rsi_wilder returns None (UNKNOWN), where the simple `rsi` returns 100.0."""
    from app.services.scanner import rsi, rsi_wilder

    assert rsi_wilder([float(i) for i in range(30)]) == 100.0
    assert rsi_wilder([float(-i) for i in range(30)]) == 0.0
    assert rsi_wilder([7.0] * 30) is None and rsi([7.0] * 30) == 100.0


def test_the_snapshot_carries_both_and_the_gate_still_reads_the_simple_one(client):
    """Append-only: `rsi` keeps its value, `rsi_wilder` is added beside it. FIELDS (what a scan condition may
    read) does not know `rsi_wilder`: no gate was moved onto the new number."""
    import time as _t

    from app.database import SessionLocal
    from app.services import scanner

    start = int(_t.time()) - 80 * 900
    candles, price = [], 30.0
    for i in range(80):
        o = price
        price = round(price + (0.07 if i % 3 else -0.05), 3)
        candles.append({"ts": start + i * 900, "o": o, "h": max(o, price) + 0.1, "l": min(o, price) - 0.1,
                        "c": price, "v": 900 + i})
    r = client.post("/webhooks/brain/candles", headers={"X-Brain-Secret": "test-brain-secret"},
                    json={"symbol": "XAGUSD", "tf": "15m", "candles": candles})
    assert r.status_code == 200
    with SessionLocal() as db:
        snap = scanner.build_snapshot(db, "SILVER", "15m")
    assert snap["candle_fresh"] and snap["rsi"] is not None and snap["rsi_wilder"] is not None
    assert snap["rsi_rule"] == "simple average of the last 14 changes (not Wilder's)"
    assert "rsi_wilder" not in scanner.FIELDS and scanner.FIELDS["rsi"][0].startswith("RSI")


def test_the_scanner_page_labels_the_simple_rsi_and_prints_wilders_beside_it(client, user_client):
    """Render the branch: a scan that matches draws the results table."""
    test_the_snapshot_carries_both_and_the_gate_still_reads_the_simple_one(client)
    page = user_client.get("/scanner?run=1&trend=bullish&min_score=70&tf=15m")
    assert page.status_code == 200 and "match(es)" in page.text
    assert "RSI simple" in page.text and "RSI Wilder" in page.text
    assert "simple-average RSI, not Wilder" in page.text
