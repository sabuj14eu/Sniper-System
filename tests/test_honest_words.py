"""Item 9 (FIVE_CHECKS 2026-12-02): two WORDS that named something else.

1. `session_stats.vwap_side` compares the last close with the DAY'S FIRST OPEN, not with VWAP.
2. The lanes' `why` says "at structural swing low"; the entry is the lowest low of a fixed bar window (the window
   minimum), which need not be a confirmed swing.

NO GATE COMPUTES ANYTHING DIFFERENT. `vwap_side` keeps its exact value (append-only) and gets an honestly named
key beside it; the engines' own `why` string is untouched (auto-v1 and the tf lanes are frozen, and collector
stores `why` on every LaneObservation) — the PAGES print a sentence built from the same facts instead."""
from __future__ import annotations

import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
H = {"X-Brain-Secret": "test-brain-secret"}


def _push(client, symbol, closes, n_back=None):
    now = int(time.time())
    n = len(closes)
    candles, prev = [], closes[0]
    for i, c in enumerate(closes):
        candles.append({"ts": now - (n + 1 - i) * 900, "o": prev, "h": max(prev, c) + 0.5,
                        "l": min(prev, c) - 0.5, "c": c, "v": 500})
        prev = c
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": symbol, "tf": "15m", "candles": candles}).status_code == 200


def test_day_open_side_is_named_for_what_it_compares_and_vwap_side_keeps_its_value(client):
    """A day that opens at 100, spends its volume-weighted life near 130, and closes at 110: the close is ABOVE
    the day's open and BELOW any VWAP of that day. The old key says "above" — it never looked at VWAP."""
    from datetime import datetime, timezone

    from app.database import SessionLocal
    from app.routers.session_center import build_session_view
    from app.services.scanner import session_vwap

    bars_today = int((time.time() - datetime.now(timezone.utc).replace(hour=0, minute=0, second=0,
                                                                        microsecond=0).timestamp()) // 900)
    if bars_today < 6:
        import pytest

        pytest.skip("under 90 minutes into the UTC day: too few closed 15m bars today to build the case")
    k = bars_today - 1                                              # closed bars of today in the series
    closes = [100.0] * 60 + [100.0] + [130.0] * (k - 2) + [110.0]
    _push(client, "DOSIDE", closes)
    with SessionLocal() as db:
        view = build_session_view(db, "DOSIDE")
        stats = view["session_stats"]
        from app.models.trading import Candle
        from app.services.market_time import closed_only

        rows = closed_only(db.query(Candle).filter_by(symbol="DOSIDE", tf="15m").order_by(Candle.ts.asc()).all(), "15m")
    vwap = session_vwap(rows)
    last = rows[-1].close
    assert vwap is not None and last < vwap                         # the close IS below today's VWAP …
    assert stats["vwap_side"] == "above"                            # … and the old key still says above (kept)
    assert stats["day_open_side"] == "above"                        # the same comparison, honestly named
    assert "day's first open" in stats["vwap_side_note"] and "NOT" in stats["vwap_side_note"]
    assert set(stats) >= {"change_pct", "high", "low", "vwap_side", "range_used_pct"}      # nothing removed


def test_no_template_prints_vwap_side():
    """The mislabelled key reaches no page: no template names it, so no page calls the day's open "VWAP"."""
    hits = [p.name for p in (ROOT / "app/templates").rglob("*.html") if "vwap_side" in p.read_text()]
    assert hits == []


def test_the_engines_own_why_is_untouched():
    """Frozen engines and recorded context: the string the engines emit is byte-for-byte what it was."""
    auto = (ROOT / "app/services/autonomous.py").read_text()
    assert '"why": (f"{structure} pullback: {order_type} at structural "' in auto
    assert "f\"{'swing low' if direction == 'BUY' else 'swing high'}, \"" in auto
    desk = (ROOT / "app/services/desk.py").read_text()
    assert '"why": f"{structure} pullback on {tf}: {order_type} at the "' in desk
    assert '"why": c.get("why")' in (ROOT / "app/services/collector.py").read_text()


AUTO = {"engine": "auto-v1", "decision": "BUY", "order_type": "BUY LIMIT", "structure": "HH/HL",
        "why": "HH/HL pullback: BUY LIMIT at structural swing low, SL 1.0 ATR beyond it, TP at the opposite structural level"}
SWING = {"engine": "swing-v1", "decision": "SELL", "order_type": "SELL LIMIT", "structure": "LH/LL", "tf": "4h",
         "lookback": 40, "why": "LH/LL pullback on 4h: SELL LIMIT at the 40-bar structural level, SL 1.0 ATR beyond "
                                "it, TP at the opposite structural level"}


def test_entry_words_say_window_minimum_and_never_swing():
    from app.services.lane_words import entry_words

    a = entry_words(AUTO)
    assert "lowest low of the last 40 closed 15m bars" in a and "not a confirmed swing" in a
    assert "structural swing" not in a and "BUY LIMIT" in a and "SL 1.0 ATR" in a and "highest high" in a
    s = entry_words(SWING)
    assert "highest high of the last 40 closed 4h bars" in s and "lowest low" in s and "structural" not in s
    scalp = entry_words({**SWING, "engine": "scalp-v1", "tf": "15m", "lookback": 12})
    assert "last 12 closed 15m bars" in scalp
    # anything that is not one of the four lane engines keeps its own words: this is not a rewriter of other cards
    other = {"engine": "pine", "decision": "BUY", "why": "council approved 5/6"}
    assert entry_words(other) == "council approved 5/6"
    assert entry_words({"engine": "auto-v1", "decision": "WAIT"}) == ""
    assert entry_words({}) == "" and entry_words(None) == ""


def test_the_auto_lanes_window_really_is_the_last_40_closed_15m_bars(client):
    """The sentence states a number; prove it against the code path the lane reads (session view levels): the
    recent low is the lowest low of the last 40 bars, and a lower low on the 41st bar back is NOT it."""
    from app.database import SessionLocal
    from app.routers.session_center import build_session_view
    from app.services.lane_words import AUTO_TF, AUTO_WINDOW

    # 71 bars. Bar 29 closes at 10, so bar 30 OPENS at 10 (low 9.5) and is the 41st bar from the end: outside.
    # Bars 31..70 are the last 40; their lowest low is 50 - 0.5 and their highest high 54 + 0.5.
    closes = [50.0] * 29 + [10.0, 50.0] + [50.0 + (i % 5) for i in range(40)]
    _push(client, "WIN40", closes)
    with SessionLocal() as db:
        lv = build_session_view(db, "WIN40")["levels"]
    assert (AUTO_TF, AUTO_WINDOW) == ("15m", 40)
    assert lv["recent_low"] == 49.5 and lv["recent_high"] == 54.5              # 50 - 0.5 and 54 + 0.5: no 9.5


def test_both_pages_print_the_entry_words_not_the_engines_why():
    """Render the branch: the exact template lines that used to print `why`, with a lane candidate in scope."""
    from app.templating import templates

    for name, var in (("dash/desk.html", "c"), ("dash/three_lane.html", "a")):
        src = (ROOT / "app/templates" / name).read_text()
        lines = [ln for ln in src.splitlines() if "lane_entry_words(" in ln]
        assert len(lines) == 1, name
        assert "{{ " + var + ".why }}" not in src, name
        html = templates.env.from_string(lines[0]).render(**{var: AUTO})
        assert "lowest low of the last 40 closed 15m bars" in html and "structural swing" not in html, name
        assert "council approved 5/6" in templates.env.from_string(lines[0]).render(
            **{var: {"engine": "pine", "decision": "BUY", "why": "council approved 5/6"}}), name
