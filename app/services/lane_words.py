"""🗣 LANE WORDS (v5.248, FIVE_CHECKS 2026-12-02 item 9) — what a lane's entry level IS, in words that match the code.

The engines' own `why` says "BUY LIMIT at structural swing low" (auto-v1) and "at the 40-bar structural level"
(the timeframe lanes). The level is the LOWEST LOW (or highest high) of a fixed window of closed bars — the window
minimum. It need not be a confirmed swing: `structure.classify` decides HH/HL from confirmed swings, but the entry
is not one of those swings, it is the extreme of the last N bars whatever made it.

THE ENGINES ARE NOT TOUCHED. auto-v1 and scalp/session/swing-v1 are frozen, and collector stores their `why` in
every LaneObservation.context: the string they emit stays byte-for-byte what it was (a test pins it). This module
is DISPLAY ONLY — the pages print `entry_words(candidate)` built from the same facts. No gate reads it.
"""
from __future__ import annotations

LANE_ENGINES = ("auto-v1", "scalp-v1", "session-v1", "swing-v1")
# JOB 4: the v2 lane engines (services/lanes_v2.V2_ENGINES, pinned equal by tests). v1 readers EXCLUDE these, so
# their behaviour for every other engine name is exactly what it was.
V2_LANE_ENGINES = ("auto-v2", "scalp-v2", "session-v2", "swing-v2")
# auto-v1 reads `levels.recent_high / recent_low` of the session view: `rows[-40:]` of the closed 15m bars
# (routers/session_center.build_session_view). Stated here because the candidate itself does not carry it;
# tests/test_honest_words.py proves the number against that code path.
AUTO_TF = "15m"
AUTO_WINDOW = 40


def window_of(c: dict) -> tuple[int | None, str | None]:
    """(bars, timeframe) of the window a lane candidate's levels come from."""
    if (c or {}).get("engine") == "auto-v1":
        return AUTO_WINDOW, AUTO_TF
    return (c or {}).get("lookback"), (c or {}).get("tf")


def entry_words(c: dict | None) -> str:
    """The sentence a page prints under a lane's setup. For anything that is not a BUY / SELL of one of the four
    lane engines it returns the card's own `why` unchanged ('' when there is none): other cards keep their words."""
    c = c or {}
    if c.get("engine") not in LANE_ENGINES:
        return c.get("why") or ""
    if c.get("decision") not in ("BUY", "SELL"):
        return ""
    from app.services.autonomous import SL_ATR

    bars, tf = window_of(c)
    win = f"the last {bars} closed {tf} bars" if bars and tf else "its bar window"
    buy = c["decision"] == "BUY"
    near, far = ("lowest low", "highest high") if buy else ("highest high", "lowest low")
    order = c.get("order_type") or ("BUY LIMIT" if buy else "SELL LIMIT")
    return (f"{c.get('structure') or 'structure'} pullback: {order} at the {near} of {win} "
            f"(the window {'minimum' if buy else 'maximum'} — not a confirmed swing), "
            f"SL {SL_ATR} ATR beyond it, TP1 at the same window's {far}")
