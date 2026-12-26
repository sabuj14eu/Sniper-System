"""Hand-computed cases for the fill engine. Flat minutes at 100.0; each test edits single 1m bars (o, h, l, c)."""
import numpy as np
import pytest

from p1 import fills
from p1.fills import simulate

from conftest import flat_m1, setbar

LONG, SHORT = 1, -1


def sim(m1, d, et, entry, sl, tp1, tp2, known=10, hz=30, tf=5, inval=None, limit=None):
    return simulate(m1, d, et, entry, sl, tp1, tp2, known, hz, tf, inval, limit)


# ------------------------------------------------------------------ LIMIT: through, not touch
def test_limit_touch_only_is_not_a_fill():
    m1 = flat_m1(60)
    setbar(m1, 12, 100, 100, 99.0, 99.5)                    # low == the limit exactly: a touch
    r = sim(m1, LONG, "LIMIT", 99.0, 98.0, 100.5, 101.0)
    assert r["status"] == fills.UNFILLED and r["fill"] is None and r["gross_r"] is None


def test_limit_through_fills_at_the_limit_then_tp2():
    m1 = flat_m1(60)
    setbar(m1, 12, 100, 100, 98.9, 99.5)                    # trades THROUGH 99.0
    setbar(m1, 14, 99.5, 100.6, 99.4, 100.6)                # TP1 100.5 reached
    setbar(m1, 16, 100.6, 101.2, 100.5, 101.0)              # TP2 101.0 reached
    r = sim(m1, LONG, "LIMIT", 99.0, 98.0, 100.5, 101.0)
    assert r["status"] == fills.TP2 and r["fill"] == 99.0 and r["fill_idx"] == 12 and r["exit_idx"] == 16 and r["tp1"] is True
    assert r["gross_r"] == pytest.approx((101.0 - 99.0) / 1.0)          # full position to TP2: +2R (TP1 is a marker only)


def test_limit_short_mirror_and_stop_loss():
    m1 = flat_m1(60)
    setbar(m1, 11, 100, 101.0, 100, 100.5)                  # touch of a SELL limit at 101.0: not a fill
    setbar(m1, 13, 100, 101.1, 100, 100.8)                  # through
    setbar(m1, 15, 100.8, 102.0, 100.8, 101.9)              # stop 102.0 touched
    r = sim(m1, SHORT, "LIMIT", 101.0, 102.0, 99.5, 99.0)
    assert r["status"] == fills.SL and r["fill"] == 101.0 and r["fill_idx"] == 13 and r["gross_r"] == pytest.approx(-1.0) and r["tp1"] is False


# ------------------------------------------------------------------ STOP: fills on touch; gapped open -> at the open
def test_stop_entry_fills_on_touch():
    m1 = flat_m1(60)
    setbar(m1, 12, 100, 101.0, 100, 100.9)                  # high == entry: a touch IS a fill for a stop order
    setbar(m1, 20, 100.9, 103.0, 100.9, 103.0)
    r = sim(m1, LONG, "STOP", 101.0, 99.0, 102.0, 103.0)
    assert r["status"] == fills.TP2 and r["fill"] == 101.0 and r["fill_idx"] == 12 and r["gross_r"] == pytest.approx(1.0)   # (103-101)/(101-99)
    m0 = flat_m1(60)
    setbar(m0, 12, 100, 100.99, 100, 100.9)                 # one cent short of the stop entry: no fill
    assert sim(m0, LONG, "STOP", 101.0, 99.0, 102.0, 103.0)["status"] == fills.UNFILLED


def test_stop_entry_gapped_open_fills_at_the_open_worse():
    m1 = flat_m1(60)
    setbar(m1, 12, 101.4, 101.6, 101.2, 101.5)              # opened beyond the stop entry 101.0
    setbar(m1, 13, 101.5, 101.5, 100.0, 100.2)              # stop 100.0 touched
    r = sim(m1, LONG, "STOP", 101.0, 100.0, 102.0, 103.0)
    assert r["status"] == fills.SL and r["fill"] == 101.4
    assert r["gross_r"] == pytest.approx(-1.4)              # -|fill - SL| / planned R = -(101.4-100)/1


# ------------------------------------------------------------------ same-bar ambiguity
def test_entry_bar_that_also_reaches_the_stop_is_ambiguous():
    m1 = flat_m1(60)
    setbar(m1, 12, 100, 100, 97.9, 98.5)                    # through the limit 99 AND at/through the stop 98
    r = sim(m1, LONG, "LIMIT", 99.0, 98.0, 100.5, 101.0)
    assert r["status"] == fills.AMBIGUOUS and r["gross_r"] is None and r["exit"] == "ENTRY_BAR"


def test_stop_and_tp1_in_one_bar_after_the_fill_is_ambiguous():
    m1 = flat_m1(60)
    setbar(m1, 12, 100, 100, 98.9, 99.5)
    setbar(m1, 14, 99.5, 100.5, 98.0, 99.0)                 # TP1 100.5 and stop 98.0 inside one minute
    r = sim(m1, LONG, "LIMIT", 99.0, 98.0, 100.5, 101.0)
    assert r["status"] == fills.AMBIGUOUS and r["gross_r"] is None and r["exit"] == "STOP_AND_TARGET"


def test_stop_and_tp2_in_one_bar_after_tp1_is_ambiguous_but_stop_with_old_tp1_is_a_loss():
    m1 = flat_m1(60)
    setbar(m1, 12, 100, 100, 98.9, 99.5)
    setbar(m1, 14, 99.5, 100.6, 99.4, 100.0)                # TP1 reached earlier
    setbar(m1, 16, 100.0, 101.0, 98.0, 99.0)                # TP2 and stop in one bar
    r = sim(m1, LONG, "LIMIT", 99.0, 98.0, 100.5, 101.0)
    assert r["status"] == fills.AMBIGUOUS
    m2 = flat_m1(60)
    setbar(m2, 12, 100, 100, 98.9, 99.5)
    setbar(m2, 14, 99.5, 100.6, 99.4, 100.0)                # TP1 reached earlier
    setbar(m2, 16, 100.0, 100.7, 98.0, 99.0)                # TP1 again (already reached) and the stop: the stop stands
    r2 = sim(m2, LONG, "LIMIT", 99.0, 98.0, 100.5, 101.0)
    assert r2["status"] == fills.SL and r2["tp1"] is True and r2["gross_r"] == pytest.approx(-1.0)   # no partial at TP1, no stop move


def test_target_in_the_entry_bar_does_not_count():
    m1 = flat_m1(60)
    setbar(m1, 12, 100, 101.5, 98.9, 99.5)                  # through the limit and above TP2 in the same minute: only the entry counts
    r = sim(m1, LONG, "LIMIT", 99.0, 98.0, 100.5, 101.0, hz=20)
    assert r["status"] == fills.EXPIRED and r["tp1"] is False


# ------------------------------------------------------------------ expiry
def test_expiry_unfilled_and_expired_marked_to_close():
    m1 = flat_m1(60)
    r = sim(m1, LONG, "LIMIT", 99.0, 98.0, 100.5, 101.0)
    assert r["status"] == fills.UNFILLED
    setbar(m1, 40, 100, 100, 98.9, 99.5)                    # the cross comes exactly when the 30-minute window (10..39) is over
    assert sim(m1, LONG, "LIMIT", 99.0, 98.0, 100.5, 101.0)["status"] == fills.UNFILLED
    m2 = flat_m1(60)
    setbar(m2, 12, 100, 100, 98.9, 99.5)
    for i in range(13, 40):
        setbar(m2, i, 99.6, 99.7, 99.5, 99.6)
    setbar(m2, 39, 99.6, 99.9, 99.5, 99.8)                  # last minute of the horizon closes at 99.8
    r2 = sim(m2, LONG, "LIMIT", 99.0, 98.0, 100.5, 101.0)
    assert r2["status"] == fills.EXPIRED and r2["exit"] == "EXPIRED_MTM" and r2["exit_idx"] == 39
    assert r2["gross_r"] == pytest.approx((99.8 - 99.0) / 1.0)


# ------------------------------------------------------------------ entry never on the setup bar
def test_entry_is_not_possible_on_or_before_the_setup_bar():
    m1 = flat_m1(60)
    setbar(m1, 9, 100, 100, 98.5, 99.5)                     # the last minute of the setup's own bar trades through the limit
    r = sim(m1, LONG, "LIMIT", 99.0, 98.0, 100.5, 101.0, known=10)
    assert r["status"] == fills.UNFILLED                    # index 9 < known_idx: never read
    setbar(m1, 10, 100, 100, 98.5, 99.5)                    # the first minute AFTER the setup bar closed may fill
    assert sim(m1, LONG, "LIMIT", 99.0, 98.0, 100.5, 101.0, known=10)["fill_idx"] == 10


# ------------------------------------------------------------------ invalidation before the fill (study-timeframe close)
def test_close_beyond_invalidation_before_entry_cancels_and_entry_first_in_one_bar_wins():
    m1 = flat_m1(60)
    setbar(m1, 13, 100, 100, 99.5, 99.5)
    setbar(m1, 14, 99.5, 99.6, 99.2, 99.4)                  # minute 14 ends the M5 bar 10..14: close 99.4 < invalidation 99.5
    setbar(m1, 20, 100, 101.0, 100, 101.0)                  # the stop entry would be touched later
    r = sim(m1, LONG, "STOP", 101.0, 99.5, 102.0, 103.0, inval=99.5)
    assert r["status"] == fills.INVALIDATED and r["exit_idx"] == 14
    # a 1m close below the level INSIDE the tf bar does not invalidate (only the tf close is judged)
    m2 = flat_m1(60)
    setbar(m2, 12, 100, 100, 99.0, 99.2)
    setbar(m2, 20, 100, 101.0, 100, 101.0)
    assert sim(m2, LONG, "STOP", 101.0, 99.5, 102.0, 103.0, inval=99.5)["fill_idx"] == 20
    # the minute that fills also closes the tf bar beyond the level: the entry is checked first (scanner rule) -> entry bar reaches the stop -> AMBIGUOUS
    m3 = flat_m1(60)
    setbar(m3, 14, 100, 101.0, 99.4, 99.4)
    assert sim(m3, LONG, "STOP", 101.0, 99.5, 102.0, 103.0, inval=99.5)["status"] == fills.AMBIGUOUS


# ------------------------------------------------------------------ holes and the end of the data
def test_missing_minute_is_a_break_and_the_horizon_past_the_data_is_censored():
    m1 = flat_m1(60)
    for a in (m1.o, m1.h, m1.l, m1.c):
        a[15] = np.nan
    m1 = type(m1)("T", "spot", m1.t0, m1.o, m1.h, m1.l, m1.c)          # rebuild next_missing
    assert sim(m1, LONG, "LIMIT", 99.0, 98.0, 100.5, 101.0)["status"] == fills.BREAK          # hole while waiting
    setbar(m1, 12, 100, 100, 98.9, 99.5)
    assert sim(m1, LONG, "LIMIT", 99.0, 98.0, 100.5, 101.0)["status"] == fills.BREAK          # hole while the trade is open
    setbar(m1, 13, 99.5, 101.2, 99.4, 101.0)
    setbar(m1, 14, 101.0, 101.2, 100.9, 101.0)
    r = sim(m1, LONG, "LIMIT", 99.0, 98.0, 100.5, 101.0)
    assert r["status"] == fills.TP2 and r["exit_idx"] == 13                                      # decided before the hole: stands
    m2 = flat_m1(60)
    assert sim(m2, LONG, "LIMIT", 99.0, 98.0, 100.5, 101.0, known=40, hz=30)["status"] == fills.CENSORED
    assert sim(m2, LONG, "LIMIT", 99.0, 98.0, 100.5, 101.0, known=10, hz=30, limit=39)["status"] == fills.CENSORED
    assert sim(m2, LONG, "LIMIT", 99.0, 98.0, 100.5, 101.0, known=10, hz=30, limit=40)["status"] == fills.UNFILLED


# ------------------------------------------------------------------ MARKET ("at the close of the confirming bar")
def test_market_fills_at_the_next_open_and_its_first_minute_counts():
    m1 = flat_m1(60)
    setbar(m1, 10, 100.2, 100.3, 98.9, 99.5)                # planned entry 100.0, stop 99.0: stop touched in the first minute
    r = sim(m1, LONG, "MARKET", 100.0, 99.0, 101.0, 102.0)
    assert r["status"] == fills.SL and r["fill"] == 100.2 and r["fill_idx"] == 10
    assert r["gross_r"] == pytest.approx(-(100.2 - 99.0) / 1.0)
    m2 = flat_m1(60)
    setbar(m2, 10, 100.0, 101.1, 98.9, 100.0)               # stop and TP1 in the first minute after a market fill
    assert sim(m2, LONG, "MARKET", 100.0, 99.0, 101.0, 102.0)["status"] == fills.AMBIGUOUS
    m3 = flat_m1(60)
    setbar(m3, 11, 100.0, 100.0, 97.9, 98.0)
    r3 = sim(m3, SHORT, "MARKET", 100.0, 101.0, 99.0, 98.0)
    assert r3["status"] == fills.TP2 and r3["gross_r"] == pytest.approx(2.0)


def test_plan_without_risk_is_refused():
    with pytest.raises(ValueError):
        sim(flat_m1(60), LONG, "LIMIT", 99.0, 99.0, 100.5, 101.0)
