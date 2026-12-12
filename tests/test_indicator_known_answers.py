"""KNOWN-ANSWER TESTS for the platform's indicators (FIVE_CHECKS 2026-12-02, section 3 + 4, last bullet).

Until this file, no test asserted a NUMBER for ATR, RSI, EMA, VWAP, compression, volume ratio or the HH/HL / LH/LL
classifier: the golden hashes pin an engine to its own earlier output, which a uniformly wrong series passes.
Every case here is small enough to compute by hand, and the arithmetic is written in the docstring.

THESE TESTS DOCUMENT. They pin the platform's ACTUAL definitions — where a definition is deliberately not the
textbook one, the docstring says how it differs and the test pins the platform's number, not the textbook's.
None of them asks for a behaviour change. A red test here means a definition moved: a frozen engine reads these
functions, so that is a finding, not a number to update.

Where each definition lives:
  scanner.py       rsi · atr · session_vwap · volume_ratio · compression · structure_state   (live snapshot)
  backtest.py      precompute (atr · rsi · vwap · volr · comp · structure · ema_align) · _ema_series
  structure.py     classify                                                                 (THE classifier)
  market_state.py  _tr · _atr            session_state.py  atr_series            trend_context.py  _ema_series
  collector.py     reads scanner.atr (no definition of its own)        desk.py  reads scanner.atr / structure_state
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

U = timezone.utc
T0 = datetime(2026, 3, 3, 0, 0, tzinfo=U)            # a Tuesday, 00:00 UTC


def bar(h, l, c, v=100.0, ts=None, o=None):
    return SimpleNamespace(high=float(h), low=float(l), close=float(c), open=float(c if o is None else o),
                           volume=v, ts=ts or T0)


def series(rows, step_min=15, start=T0):
    """rows = [(high, low, close[, volume])] -> bars 15 minutes apart from `start`."""
    return [bar(*r[:3], v=(r[3] if len(r) > 3 else 100.0), ts=start + timedelta(minutes=step_min * i))
            for i, r in enumerate(rows)]


# ── ATR ──────────────────────────────────────────────────────────────────────────────────────────────────────

ATR_BARS = [(10, 8, 9), (11, 9, 10), (12, 10, 11), (15, 11, 14), (20, 18, 19)]


def test_scanner_atr_is_a_simple_mean_of_true_range_not_wilders():
    """scanner.atr(period=3) on five bars (high, low, close):

        b0 (10, 8, 9)
        b1 (11, 9,10)  TR = max(11-9, |11-9|, |9-9|)    = max(2, 2, 0) = 2
        b2 (12,10,11)  TR = max(12-10, |12-10|, |10-10|) = max(2, 2, 0) = 2
        b3 (15,11,14)  TR = max(15-11, |15-11|, |11-11|) = max(4, 4, 0) = 4
        b4 (20,18,19)  TR = max(20-18, |20-14|, |18-14|) = max(2, 6, 4) = 6     <- a gap: the range alone says 2

    PLATFORM: the plain mean of the LAST 3 true ranges = (2 + 4 + 6) / 3 = 4.0
    TEXTBOOK (Wilder): seed = mean of the first 3 TR = (2 + 2 + 4) / 3 = 2.6667, then
                       ATR = (2.6667 * 2 + 6) / 3 = 3.7778
    The platform's ATR is the simple mean, with no smoothing and no memory beyond `period` bars. That is
    disclosed (api_v1 says "14-period SIMPLE mean") and every lane's SL/TP distance is built on it."""
    from app.services.scanner import atr

    bars = series(ATR_BARS)
    assert atr(bars, period=3) == 4.0
    wilder = ((2 + 2 + 4) / 3 * 2 + 6) / 3
    assert round(wilder, 4) == 3.7778 and atr(bars, period=3) != round(wilder, 5)
    # period + 1 bars are needed (the first true range needs a previous close): 3 bars cannot give ATR(3)
    assert atr(bars[:3], period=3) is None and atr(bars[:4], period=3) == round((2 + 2 + 4) / 3, 5)


def test_market_state_atr_and_session_state_atr_series_are_the_same_simple_mean():
    """market_state._atr is the same definition, unrounded, with `end` = bars used: _atr(bars, 3) = 4.0, and
    _atr(bars, 3, end=4) = mean(TR b1..b3) = (2 + 2 + 4) / 3 = 2.6667. Its _tr of the FIRST bar is high - low
    (10 - 8 = 2), because there is no previous close. session_state.atr_series applies scanner.atr to every
    prefix: [None, None, None, 2.66667, 4.0] with the bar count beside each."""
    from app.services.market_state import _atr, _tr
    from app.services.session_state import atr_series

    bars = series(ATR_BARS)
    assert _tr(bars, 0) == 2.0 and _tr(bars, 4) == 6.0
    assert _atr(bars, 3) == 4.0 and _atr(bars, 3, end=4) == pytest.approx(8 / 3) and _atr(bars, 3, end=3) is None
    assert atr_series(bars, period=3) == [(None, 1), (None, 2), (None, 3), (2.66667, 4), (4.0, 5)]


def test_backtest_atr_is_the_14_bar_simple_mean_and_first_exists_at_index_14():
    """precompute()['atr']: every bar is (high c+1, low c-1, close c) with c constant at 100, so TR = 2 on every
    bar; bar 16 alone has high 114 (TR = max(114-99, |114-100|, |99-100|) = 15).
        atr[0..13] = None            (13 true ranges at index 13: one short of 14)
        atr[14]    = 14 * 2 / 14 = 2.0
        atr[16]    = (13 * 2 + 15) / 14 = 41 / 14 = 2.928571...
        atr[30]    = 2.0 again       (the 15 left the 14-bar window at index 30: no memory, unlike Wilder's)"""
    from app.services.backtest import precompute

    rows = [(101, 99, 100)] * 31
    rows[16] = (114, 99, 100)
    s = precompute(series(rows))
    assert s["atr"][:14] == [None] * 14 and s["atr"][14] == 2.0
    assert s["atr"][16] == pytest.approx(41 / 14) and s["atr"][29] == pytest.approx(41 / 14)
    assert s["atr"][30] == 2.0


# ── RSI ──────────────────────────────────────────────────────────────────────────────────────────────────────

RSI_CLOSES = [10.0, 11.0, 10.0, 12.0, 13.0, 12.0]          # changes: +1, -1, +2, +1, -1


def test_scanner_rsi_is_a_simple_average_over_the_last_period_changes_not_wilders():
    """scanner.rsi(period=3) on closes 10, 11, 10, 12, 13, 12 (changes +1, -1, +2, +1, -1):

    PLATFORM: only the LAST 3 changes are read (+2, +1, -1):
        avg gain = (2 + 1) / 3 = 1,  avg loss = 1 / 3,  RS = 3,  RSI = 100 - 100 / (1 + 3) = 75.0
    TEXTBOOK (Wilder): seed on the FIRST 3 changes (+1, -1, +2): avg gain = 1, avg loss = 1/3; then smooth:
        +1: gain = (1 * 2 + 1) / 3 = 1        loss = (1/3 * 2 + 0) / 3 = 2/9
        -1: gain = (1 * 2 + 0) / 3 = 2/3      loss = (2/9 * 2 + 1) / 3 = 13/27
        RS = (2/3) / (13/27) = 18/13,  RSI = 100 - 100 / (1 + 18/13) = 58.06
    The platform's `rsi` is the simple-average ("Cutler") form. Scan conditions, saved scans, ScanObservation
    snapshots and the backtest / Model Lab feature all read THIS number, so it is not changed in place; the
    Wilder figure is `scanner.rsi_wilder`, beside it (tests/test_rsi_wilder.py)."""
    from app.services.scanner import rsi

    assert rsi(RSI_CLOSES, period=3) == 75.0
    assert rsi(RSI_CLOSES[:3], period=3) is None                    # period + 1 closes needed
    assert rsi(RSI_CLOSES[:4], period=3) == 75.0                    # +1, -1, +2: gains 1, losses 1/3 -> 75.0


def test_scanner_rsi_edges_all_up_is_100_all_down_is_0_and_a_flat_series_is_100():
    """Edges, pinned as they ARE: with no losing change the function returns 100.0 before it looks at the gains,
    so a FLAT series (no gain and no loss: 0 / 0) reads 100.0 — "as overbought as possible" for a market that
    did not move. That is the platform's actual behaviour and a known finding (FIVE_CHECKS item 8); it is
    documented here, not blessed. `rsi_wilder` returns None for the same series."""
    from app.services.scanner import rsi

    assert rsi([1.0, 2.0, 3.0, 4.0, 5.0], period=3) == 100.0
    assert rsi([5.0, 4.0, 3.0, 2.0, 1.0], period=3) == 0.0
    assert rsi([7.0] * 20) == 100.0


def test_backtest_rsi_is_the_same_simple_average_and_starts_at_index_15():
    """precompute()['rsi'] is the 14-period simple average, the same arithmetic as scanner.rsi. Closes rise by 1
    for 12 bars and fall by 1 on every 4th change, built so the last 14 changes at index 15 are known:
        closes = 100 + cumulative(+1, +1, +1, -1, repeating); the 14 changes ending at index 15 are changes
        2..15 = [+1, +1, -1, +1, +1, +1, -1, +1, +1, +1, -1, +1, +1, +1] -> 11 gains of 1, 3 losses of 1
        avg gain = 11/14, avg loss = 3/14, RS = 11/3, RSI = 100 - 100 / (1 + 11/3) = 78.571 -> 78.6
    ONE DIFFERENCE from scanner.rsi, pinned: scanner.rsi answers from 15 closes (index 14); the backtest's
    first value is at index 15 — index 14 is None although 14 changes exist there."""
    from app.services.backtest import precompute
    from app.services.scanner import rsi

    closes, c = [], 100.0
    for i in range(20):
        closes.append(c)
        c += -1.0 if i % 4 == 3 else 1.0
    s = precompute(series([(x + 1, x - 1, x) for x in closes]))
    assert s["rsi"][14] is None and s["rsi"][15] == 78.6
    assert rsi(closes[:15]) is not None                              # the live function already answers here
    assert all(s["rsi"][i] == rsi(closes[: i + 1]) for i in range(15, 20))


# ── EMA ──────────────────────────────────────────────────────────────────────────────────────────────────────


def test_ema_is_the_standard_one_seeded_with_the_simple_mean():
    """Both EMA functions are the textbook EMA: seed = simple mean of the first `period` closes, k = 2 / (period
    + 1). period 3 on closes 2, 4, 6, 10, 3 (k = 0.5):
        seed (index 2) = (2 + 4 + 6) / 3 = 4
        index 3        = 10 * 0.5 + 4 * 0.5 = 7
        index 4        =  3 * 0.5 + 7 * 0.5 = 5
    backtest._ema_series pads the unseeded bars with None; trend_context._ema_series starts at the seed bar.
    Under `period` closes the backtest returns all None (trend_context is only called with enough bars)."""
    from app.services.backtest import _ema_series as bt_ema
    from app.services.trend_context import _ema_series as tc_ema

    closes = [2.0, 4.0, 6.0, 10.0, 3.0]
    assert bt_ema(closes, 3) == [None, None, 4.0, 7.0, 5.0]
    assert tc_ema(closes, 3) == [4.0, 7.0, 5.0]
    assert bt_ema(closes[:2], 3) == [None, None]


def test_backtest_ema_alignment_words():
    """ema_align needs EMA20 and EMA50 (index 49 onward); EMA200 joins when it exists. A series rising by 1 per
    bar has EMA20 > EMA50 at every bar from 49 (the shorter average sits nearer the newest, higher closes) ->
    'bullish'; the mirror -> 'bearish'; a constant series has EMA20 == EMA50 -> 'mixed' (equal is not above)."""
    from app.services.backtest import precompute

    up = precompute(series([(100 + i + 1, 100 + i - 1, 100 + i) for i in range(60)]))["ema_align"]
    down = precompute(series([(300 - i + 1, 300 - i - 1, 300 - i) for i in range(60)]))["ema_align"]
    flat = precompute(series([(101, 99, 100)] * 60))["ema_align"]
    assert up[48] is None and up[49] == "bullish" and down[59] == "bearish" and flat[59] == "mixed"


# ── VWAP ─────────────────────────────────────────────────────────────────────────────────────────────────────


def test_scanner_session_vwap_is_the_utc_days_typical_price_weighted_by_volume():
    """scanner.session_vwap: typical price (H + L + C) / 3 of every bar of the CURRENT UTC DAY, weighted by its
    volume. Two bars today:
        (12, 9, 9)   typical 10, volume 100
        (22,19,19)   typical 20, volume 300          VWAP = (10 * 100 + 20 * 300) / 400 = 17.5
    A bar from yesterday (typical 1000) is not in it. It is anchored at 00:00 UTC, not at a session open: the
    name says "session", the anchor is the UTC day — pinned as it is.
    NOT THE TEXTBOOK in one respect: a bar with volume 0 is weighted 1.0, not dropped ("vol = c.volume or 1.0").
        add (31, 30, 29) typical 30, volume 0 -> weight 1: (1000 + 6000 + 30) / 401 = 17.5312
    On a feed that reports no volume at all this makes the figure a plain mean of typical prices (a TWAP)."""
    from app.services.scanner import session_vwap

    day0 = datetime.now(U).replace(hour=0, minute=0, second=0, microsecond=0)
    today = [bar(12, 9, 9, v=100.0, ts=day0), bar(22, 19, 19, v=300.0, ts=day0 + timedelta(minutes=15))]
    yesterday = [bar(1001, 999, 1000, v=5000.0, ts=day0 - timedelta(minutes=15))]
    assert session_vwap(yesterday + today) == 17.5
    assert session_vwap(yesterday) is None                                    # nothing today: no VWAP
    zero = today + [bar(31, 30, 29, v=0.0, ts=day0 + timedelta(minutes=30))]
    assert session_vwap(zero) == round((1000 + 6000 + 30) / 401, 5) == 17.53117


def test_backtest_vwap_restarts_at_each_utc_midnight():
    """precompute()['vwap'] is cumulative within a UTC day and restarts at midnight. Bars 15 minutes apart from
    23:30 UTC: two bars before midnight, two after.
        23:30 (12, 9, 9)  typ 10 vol 100 -> 10.0
        23:45 (22,19,19)  typ 20 vol 300 -> 7000 / 400 = 17.5
        00:00 (32,29,29)  typ 30 vol 100 -> 30.0            (new day: the sum starts again)
        00:15 (42,39,39)  typ 40 vol 100 -> (3000 + 4000) / 200 = 35.0"""
    from app.services.backtest import precompute

    rows = [(12, 9, 9, 100.0), (22, 19, 19, 300.0), (32, 29, 29, 100.0), (42, 39, 39, 100.0)]
    s = precompute(series(rows, start=T0 - timedelta(minutes=30)))
    assert s["vwap"] == [10.0, 17.5, 30.0, 35.0]


# ── COMPRESSION ──────────────────────────────────────────────────────────────────────────────────────────────


def test_compression_is_the_population_stdev_of_closes_as_a_percent_of_their_mean():
    """scanner.compression(lookback=8) on closes 2, 4, 4, 4, 5, 5, 7, 9:
        mean = 40 / 8 = 5;  squared deviations 9, 1, 1, 1, 0, 0, 4, 16 = 32;  POPULATION variance 32 / 8 = 4
        stdev = 2;  compression = 2 / 5 * 100 = 40.0
    It is the coefficient of variation of CLOSES (population form, / n not / (n - 1)): not Bollinger-band width
    and not a range measure — highs and lows are not read at all. Under `lookback` bars: None."""
    from app.services.scanner import compression

    closes = [2, 4, 4, 4, 5, 5, 7, 9]
    bars = series([(c + 50, 0.5, c) for c in closes])               # wild highs/lows: they must not matter
    assert compression(bars, lookback=8) == 40.0
    assert compression(bars[:7], lookback=8) is None
    assert compression(series([(c + 1, c - 1, c) for c in closes]), lookback=8) == 40.0


def test_backtest_compression_uses_twenty_closes_and_starts_at_index_20():
    """precompute()['comp']: closes alternate 9, 11 -> any 20-bar window holds ten of each: mean 10, population
    stdev 1, compression 10.0. Pinned as it is: the first value is at index 20, although 20 closes already
    exist at index 19 (scanner.compression answers from 20 bars)."""
    from app.services.backtest import precompute
    from app.services.scanner import compression

    bars = series([((9 if i % 2 == 0 else 11) + 1, 8, 9 if i % 2 == 0 else 11) for i in range(22)])
    s = precompute(bars)
    assert s["comp"][19] is None and s["comp"][20] == 10.0 and s["comp"][21] == 10.0
    assert compression(bars[:20]) == 10.0


# ── VOLUME RATIO ─────────────────────────────────────────────────────────────────────────────────────────────


def test_scanner_volume_ratio_is_the_last_bar_over_the_mean_of_the_bars_before_it():
    """scanner.volume_ratio(lookback=4) on volumes 100, 200, 300, 400 | 500:
        mean of the 4 bars BEFORE the last = 1000 / 4 = 250;  ratio = 500 / 250 = 2.0
    The last bar is not in its own average. All-zero history -> None (no volume reported is UNKNOWN, never
    1.0); a zero last bar on a real history is a measured 0.0."""
    from app.services.scanner import volume_ratio

    def bars(vols):
        return series([(11, 9, 10, v) for v in vols])

    assert volume_ratio(bars([100, 200, 300, 400, 500]), lookback=4) == 2.0
    assert volume_ratio(bars([100, 200, 300, 400]), lookback=4) is None          # lookback + 1 bars needed
    assert volume_ratio(bars([0, 0, 0, 0, 500]), lookback=4) is None
    assert volume_ratio(bars([100, 200, 300, 400, 0]), lookback=4) == 0.0


def test_backtest_volume_ratio_starts_at_index_21():
    """precompute()['volr'][i] = volume[i] / mean(volume[i-20 .. i-1]). 21 bars of volume 100, then 250:
        volr[21] = 250 / 100 = 2.5
    Pinned as it is: index 20 is None although 20 earlier bars exist there (the loop starts at 21);
    scanner.volume_ratio answers from 21 bars (index 20)."""
    from app.services.backtest import precompute
    from app.services.scanner import volume_ratio

    bars = series([(11, 9, 10, 100.0)] * 21 + [(11, 9, 10, 250.0)])
    s = precompute(bars)
    assert s["volr"][20] is None and s["volr"][21] == 2.5
    assert volume_ratio(bars[:21]) == 1.0 and volume_ratio(bars) == 2.5


# ── STRUCTURE: HH/HL · LH/LL · MIXED · UNKNOWN ───────────────────────────────────────────────────────────────

# One price per bar; every bar is (high p + 0.5, low p - 0.5, close p). swing = 3: a bar is a swing high when its
# high is the highest of the 7 bars centred on it, and the newest 3 bars can never be a swing.
#        index: 0   1   2   3    4   5   6     7     8     9   10  11  12    13    14    15
UP = [10, 11, 12, 13, 12, 11, 10.5, 11.5, 12.5, 14, 13, 12, 11.5, 12.5, 13.5, 14.5]


def path(prices):
    return series([(p + 0.5, p - 0.5, p) for p in prices])


def test_structure_hh_hl_from_two_rising_swing_highs_and_two_rising_swing_lows():
    """UP, by hand (highs are p + 0.5, lows p - 0.5):
        index 3  (13):  highest of bars 0..6  -> swing HIGH 13.5
        index 6  (10.5): lowest of bars 3..9  -> swing LOW  10.0
        index 9  (14):  highest of bars 6..12 -> swing HIGH 14.5
        index 12 (11.5): lowest of bars 9..15 -> swing LOW  11.0
        bars 13..15 are the newest three: never a swing (not confirmed)
    highs 13.5 -> 14.5 rising, lows 10.0 -> 11.0 rising: HH/HL."""
    from app.services.scanner import structure_state
    from app.services.structure import classify

    out = classify(path(UP))
    assert out["state"] == "HH/HL" and out["swing_highs"] == [13.5, 14.5] and out["swing_lows"] == [10.0, 11.0]
    assert out["rule"] == "structure-v1" and out["bars"] == 16 and out["min_bars"] == 11
    assert structure_state(path(UP)) == "HH/HL"


def test_structure_lh_ll_is_the_mirror():
    """The mirror series 24 - p: every swing low becomes a swing high and the reverse.
        swing highs: 24 - 10.5 + 0.5 = 14.0 (index 6), then 24 - 11.5 + 0.5 = 13.0 (index 12)   falling
        swing lows:  24 - 13 - 0.5 = 10.5 (index 3),  then 24 - 14 - 0.5 = 9.5 (index 9)       falling  -> LH/LL"""
    from app.services.structure import classify

    out = classify(path([24 - p for p in UP]))
    assert out["state"] == "LH/LL" and out["swing_highs"] == [14.0, 13.0] and out["swing_lows"] == [10.5, 9.5]


def test_structure_mixed_when_highs_rise_and_lows_fall_and_unknown_when_nothing_is_measured():
    """MIXED is MEASURED disagreement: UP with index 12 lowered to 9 -> second swing low 8.5 < 10.0 while the
    highs still rise 13.5 -> 14.5 (index 12 stays the lowest of bars 9..15).
    UNKNOWN is nothing measured: 10 bars (under MIN_BARS = 11), or a straight line (no swing at all: the highest
    of every 7-bar window is its newest bar, never its centre)."""
    from app.services.scanner import structure_state
    from app.services.structure import classify

    broad = list(UP)
    broad[12] = 9
    out = classify(path(broad))
    assert out["state"] == "MIXED" and out["swing_highs"] == [13.5, 14.5] and out["swing_lows"] == [10.0, 8.5]
    short = classify(path(UP[:10]))
    assert short["state"] == "UNKNOWN" and "10 closed bars" in short["reason"]
    line = classify(path([10 + i for i in range(16)]))
    assert line["state"] == "UNKNOWN" and line["swing_highs"] == [] and "two of each needed" in line["reason"]
    assert structure_state(path(UP[:10])) is None                   # the scanner's contract: None means UNKNOWN


def test_backtest_structure_reads_the_same_swings_only_once_they_are_confirmed():
    """precompute()['structure'] is the same rule, per bar, causally: a swing at index p is usable from bar p + 3.
    On UP the fourth swing (the low at index 12) is confirmed at index 15, so:
        structure[14] = None      (two highs known, only one low)
        structure[15] = 'HH/HL'
    and the engine's own causality flag stays true."""
    from app.services.backtest import precompute

    s = precompute(path(UP))
    assert s["structure"][14] is None and s["structure"][15] == "HH/HL" and s["_pivot_causality_ok"] is True
    assert precompute(path([24 - p for p in UP]))["structure"][15] == "LH/LL"
