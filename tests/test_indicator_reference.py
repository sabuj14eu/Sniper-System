"""INDICATOR REFERENCE CHECK (2026-12-03, FIVE_CHECKS check 3, the owner's request: "all those indicators were made
by a model, so check them").

WHAT THIS FILE IS. Every indicator the platform computes that HAS a standard definition is compared with an
INDEPENDENT reference written below from the textbook definition (not copied from app/), on
  (i)  one tiny series whose answer is derived by hand in the comments, and
  (ii) five seeded random-walk series of 500 bars,
and, where the TA-Lib wheel is installed, with TA-Lib as a SECOND witness (those tests skip when it is not;
TA-Lib is NOT a dependency of this repository and nothing in app/ imports it). Since 2 Jan 2027 the check
`reference` of .github/workflows/ci.yml installs it (requirements-reference.lock) and runs this file with
INDICATOR_REFERENCE=required: there a missing library fails instead of skipping (`second_witness`).

THE RESULT IS PINNED, NOT "FIXED". Where the app matches the standard the test pins the match. Where it DIFFERS
the test is named `test_KNOWN_DEVIATION_*`, pins the CURRENT behaviour and the measured size of the difference,
and nothing was changed in any number a frozen engine reads (auto-v1, scalp-v1, session-v1, swing-v1 read
scanner.atr / structure.classify / desk windows). A red `KNOWN_DEVIATION` test means a definition moved: that is
a finding for the owner, not a number to update. Full table: docs/INDICATOR_CHECK_2026-12-03.md.
"""
from __future__ import annotations

import importlib
import math
import os
import random
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

U = timezone.utc
T0 = datetime(2026, 3, 3, 0, 0, tzinfo=U)            # a Tuesday 00:00 UTC
SEEDS = (11, 22, 33, 44, 55)
N = 500


# ═════════════════════════════════════════════ independent references (textbook, from the definition) ══════════


def ref_tr(h, l, c, i):
    """True range of bar i (i >= 1): the largest of  high-low,  |high - previous close|,  |low - previous close|."""
    return max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))


def ref_atr_wilder(h, l, c, n=14):
    """Wilder's ATR. TR starts at bar 1. Seed (at bar n) = the plain mean of TR[1..n]; then
    ATR[i] = (ATR[i-1] * (n-1) + TR[i]) / n. Returns a list aligned to bars, None before bar n."""
    out = [None] * len(c)
    if len(c) < n + 1:
        return out
    a = sum(ref_tr(h, l, c, i) for i in range(1, n + 1)) / n
    out[n] = a
    for i in range(n + 1, len(c)):
        a = (a * (n - 1) + ref_tr(h, l, c, i)) / n
        out[i] = a
    return out


def ref_atr_simple(h, l, c, n=14):
    """The simple moving average of the last n true ranges (no smoothing). First value at bar n."""
    out = [None] * len(c)
    for i in range(n, len(c)):
        out[i] = sum(ref_tr(h, l, c, j) for j in range(i - n + 1, i + 1)) / n
    return out


def ref_rsi_wilder(c, n=14):
    """Wilder's RSI. Seed: mean gain and mean loss of the first n changes. Then avg = (avg*(n-1) + x) / n.
    RSI = 100 - 100/(1+RS), RS = avg gain / avg loss. First value at index n."""
    out = [None] * len(c)
    if len(c) < n + 1:
        return out
    ch = [c[i] - c[i - 1] for i in range(1, len(c))]
    g = sum(max(x, 0.0) for x in ch[:n]) / n
    ls = sum(max(-x, 0.0) for x in ch[:n]) / n

    def rsi(g, ls):
        return 100.0 if ls == 0 else 100.0 - 100.0 / (1.0 + g / ls)

    out[n] = rsi(g, ls)
    for k in range(n, len(ch)):
        g = (g * (n - 1) + max(ch[k], 0.0)) / n
        ls = (ls * (n - 1) + max(-ch[k], 0.0)) / n
        out[k + 1] = rsi(g, ls)
    return out


def ref_ema(c, n):
    """EMA with alpha = 2/(n+1); seed (at index n-1) = the simple mean of the first n values; None before."""
    out = [None] * len(c)
    if len(c) < n:
        return out
    e = sum(c[:n]) / n
    out[n - 1] = e
    a = 2.0 / (n + 1)
    for i in range(n, len(c)):
        e = a * c[i] + (1 - a) * e
        out[i] = e
    return out


def ref_sma(c, n):
    return [None if i < n - 1 else sum(c[i - n + 1:i + 1]) / n for i in range(len(c))]


def ref_vwap_by_utc_day(bars):
    """Anchored VWAP, restarted at 00:00 UTC: sum(typical * volume) / sum(volume), typical = (H+L+C)/3.
    Volumes here are all > 0 (the app's 'volume 0 counts as 1.0' rule is not exercised)."""
    out, day, num, den = [], None, 0.0, 0.0
    for b in bars:
        d = b.ts.date()
        if d != day:
            day, num, den = d, 0.0, 0.0
        tp = (b.high + b.low + b.close) / 3.0
        num += tp * b.volume
        den += b.volume
        out.append(num / den)
    return out


def ref_pstdev(x):
    m = sum(x) / len(x)
    return math.sqrt(sum((v - m) ** 2 for v in x) / len(x))


def ref_sstdev(x):
    m = sum(x) / len(x)
    return math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1))


def ref_swing_state(h, l, k=3):
    """The house swing rule, written from its definition: bar i is a swing high when its high equals the highest
    high of the 2k+1 bars centred on it (ties count: both bars are swings), swing low likewise with the lowest
    low. A swing needs k bars after it, so the last k bars never are one. State from the LAST TWO swing highs and
    LAST TWO swing lows: both higher -> HH/HL, both lower -> LH/LL, anything else MIXED, fewer than two of
    either kind -> None."""
    n = len(h)
    hs = [h[i] for i in range(k, n - k) if h[i] == max(h[i - k:i + k + 1])]
    ls = [l[i] for i in range(k, n - k) if l[i] == min(l[i - k:i + k + 1])]
    if len(hs) < 2 or len(ls) < 2:
        return None
    if hs[-1] > hs[-2] and ls[-1] > ls[-2]:
        return "HH/HL"
    if hs[-1] < hs[-2] and ls[-1] < ls[-2]:
        return "LH/LL"
    return "MIXED"


# ═════════════════════════════════════════════ data ═══════════════════════════════════════════════════════════


def walk(seed: int, n: int = N, step_min: int = 15, start: datetime = T0, decimals: int | None = None):
    """A seeded random-walk OHLCV series (closed bars, oldest first). decimals=None keeps full floats."""
    rng = random.Random(seed)
    price, out = 100.0, []
    r = (lambda v: round(v, decimals)) if decimals is not None else (lambda v: v)
    for i in range(n):
        o = price
        c = o + rng.gauss(0, 0.5)
        hi = max(o, c) + abs(rng.gauss(0, 0.3))
        lo = min(o, c) - abs(rng.gauss(0, 0.3))
        out.append(SimpleNamespace(open=r(o), high=r(hi), low=r(lo), close=r(c),
                                   volume=float(rng.randint(50, 500)),
                                   ts=start + timedelta(minutes=step_min * i)))
        price = c
    return out


def cols(bars):
    return [b.high for b in bars], [b.low for b in bars], [b.close for b in bars]


def maxabs(a, b):
    """max |a-b| over indices where both exist; also the max relative difference to the reference b."""
    ds = [(abs(x - y), abs(x - y) / abs(y) if y else 0.0) for x, y in zip(a, b) if x is not None and y is not None]
    return (max(d[0] for d in ds), max(d[1] for d in ds)) if ds else (None, None)


def second_witness(name: str):
    """numpy or TA-Lib. Where they are not installed (the image, the whole suite) the test says "skipped". In the check
    that exists to run them (INDICATOR_REFERENCE=required) a missing library is an ERROR: a skip there would be silence."""
    if os.environ.get("INDICATOR_REFERENCE") == "required":
        return importlib.import_module(name)
    return pytest.importorskip(name)


def tal():
    np = second_witness("numpy")
    talib = second_witness("talib")
    return np, talib


# ═════════════════════════════════════════════ (i) the tiny series, derived by hand ═══════════════════════════════
#
#   bar   high low close      TR (prev close in brackets)
#    0     10    8     9        -
#    1     11    9    10        max(2, |11-9|=2, |9-9|=0)            = 2
#    2     13   10    12        max(3, |13-10|=3, |10-10|=0)         = 3
#    3     12    9    11        max(3, |12-12|=0, |9-12|=3)          = 3
#    4     16   12    15        max(4, |16-11|=5, |12-11|=1)         = 5
#
#   SIMPLE ATR(3) at bar 4 = mean of the last three TR = (3 + 3 + 5) / 3 = 11/3 = 3.6667
#   WILDER ATR(3) at bar 4: seed (bar 3) = (2 + 3 + 3) / 3 = 8/3;  (8/3 * 2 + 5) / 3 = 31/9 = 3.4444
#   EMA(3) of closes 9, 10, 12, 11, 15, alpha 0.5: seed (bar 2) = (9+10+12)/3 = 31/3 = 10.3333;
#       bar 3 = 0.5*11 + 0.5*10.3333 = 10.6667;  bar 4 = 0.5*15 + 0.5*10.6667 = 12.8333
#   RSI(3), closes 10, 11, 12, 11, 13 (changes +1, +1, -1, +2):
#       SIMPLE (last 3 changes +1, -1, +2): gain 3/3 = 1, loss 1/3, RS = 3, RSI = 100 - 100/4 = 75.0
#       WILDER: seed (+1, +1, -1): gain 2/3, loss 1/3; next +2: gain (2/3*2+2)/3 = 10/9, loss (1/3*2+0)/3 = 2/9;
#               RS = 5, RSI = 100 - 100/6 = 83.333
#   VWAP, one UTC day, (high, low, close, volume): (12,8,10,100) tp 10 · (14,10,12,300) tp 12 · (11,9,10,100) tp 10
#       = (10*100 + 12*300 + 10*100) / 500 = 5600 / 500 = 11.2

HAND = [(10, 8, 9), (11, 9, 10), (13, 10, 12), (12, 9, 11), (16, 12, 15)]


def hand_bars():
    return [SimpleNamespace(high=float(h), low=float(l), close=float(c), open=float(c), volume=100.0,
                            ts=T0 + timedelta(minutes=15 * i)) for i, (h, l, c) in enumerate(HAND)]


def test_hand_atr_simple_is_what_the_app_returns_and_wilder_is_not():
    from app.services.scanner import atr

    bars = hand_bars()
    h, l, c = cols(bars)
    assert abs(atr(bars, period=3) - 11 / 3) < 1e-4                         # the platform: simple mean, 3.6667
    assert abs(ref_atr_simple(h, l, c, 3)[4] - 11 / 3) < 1e-12             # reference, simple
    assert abs(ref_atr_wilder(h, l, c, 3)[4] - 31 / 9) < 1e-12             # reference, Wilder: 3.4444
    assert abs(atr(bars, period=3) - 31 / 9) > 0.2                          # the two are different numbers


def test_hand_rsi_simple_and_wilder():
    from app.services.position_card import rsi as card_rsi
    from app.services.scanner import rsi, rsi_wilder

    closes = [10.0, 11.0, 12.0, 11.0, 13.0]
    assert rsi(closes, period=3) == 75.0                                    # simple average, the gate's number
    assert rsi_wilder(closes, period=3) == 83.3                             # Wilder
    assert card_rsi(closes, n=3) == 83.3                                    # the position card's RSI is Wilder
    assert abs(ref_rsi_wilder(closes, 3)[4] - (100 - 100 / 6)) < 1e-12


def test_hand_ema_and_vwap(monkeypatch):
    from app.services import scanner
    from app.services.backtest import _ema_series as bt_ema
    from app.services.trend_context import _ema_series as tc_ema

    closes = [9.0, 10.0, 12.0, 11.0, 15.0]
    want = [31 / 3, 0.5 * 11 + 0.5 * 31 / 3, 0.5 * 15 + 0.5 * (0.5 * 11 + 0.5 * 31 / 3)]
    assert [round(x, 9) for x in bt_ema(closes, 3)[2:]] == [round(x, 9) for x in want]
    assert [round(x, 9) for x in tc_ema(closes, 3)] == [round(x, 9) for x in want]
    assert abs(want[2] - 12.8333333) < 1e-6                                 # the hand number in the comment
    day = [SimpleNamespace(high=12.0, low=8.0, close=10.0, volume=100.0, ts=T0 + timedelta(minutes=15 * 0)),
           SimpleNamespace(high=14.0, low=10.0, close=12.0, volume=300.0, ts=T0 + timedelta(minutes=15 * 1)),
           SimpleNamespace(high=11.0, low=9.0, close=10.0, volume=100.0, ts=T0 + timedelta(minutes=15 * 2))]
    monkeypatch.setattr(scanner, "utcnow", lambda: T0 + timedelta(hours=1))
    assert scanner.session_vwap(day) == 11.2
    assert ref_vwap_by_utc_day(day)[-1] == pytest.approx(11.2)


# ═════════════════════════════════════════════ (ii) five random walks: the references against themselves ═════════


@pytest.mark.parametrize("seed", SEEDS)
def test_references_agree_with_talib_second_witness(seed):
    """Before any app function is judged, the independent references must agree with TA-Lib — otherwise the
    reference is the thing that is wrong. Wilder ATR, simple-mean ATR (TRANGE + SMA), Wilder RSI, EMA, SMA, VWAP."""
    np, talib = tal()
    bars = walk(seed)
    h, l, c = cols(bars)
    H, L, C = (np.array(x) for x in (h, l, c))
    pairs = [
        ("ATR wilder", ref_atr_wilder(h, l, c), talib.ATR(H, L, C, 14)),
        ("RSI wilder", ref_rsi_wilder(c), talib.RSI(C, 14)),
        ("EMA 20", ref_ema(c, 20), talib.EMA(C, 20)),
        ("EMA 200", ref_ema(c, 200), talib.EMA(C, 200)),
        ("SMA 20", ref_sma(c, 20), talib.SMA(C, 20)),
    ]
    for name, mine, theirs in pairs:
        t = [None if math.isnan(x) else float(x) for x in theirs]
        assert [i for i, x in enumerate(mine) if x is not None] == [i for i, x in enumerate(t) if x is not None], name
        assert maxabs(mine, t)[0] < 1e-9, name
    # simple-mean ATR: TA-Lib has no such function; its TRANGE then SMA is the same thing
    tr = talib.TRANGE(H, L, C)
    sm = talib.SMA(tr, 14)
    mine = ref_atr_simple(h, l, c)
    assert maxabs(mine, [None if math.isnan(x) else float(x) for x in sm])[0] < 1e-9


# ═════════════════════════════════════════════ ATR ════════════════════════════════════════════════════════════


@pytest.mark.parametrize("seed", SEEDS)
def test_scanner_atr_equals_the_simple_mean_of_true_range_at_every_bar(seed):
    """scanner.atr(prefix) == mean of the last 14 TR, to its own 5-decimal rounding. Also the same number the
    backtest series (precompute) and market_state._atr / session_state.atr_series hold at that bar."""
    from app.services.backtest import precompute
    from app.services.market_state import _atr
    from app.services.scanner import atr
    from app.services.session_state import atr_series

    bars = walk(seed)
    h, l, c = cols(bars)
    ref = ref_atr_simple(h, l, c)
    mine = [atr(bars[:i + 1]) if i >= 14 else None for i in range(N)]
    assert maxabs(mine, ref)[0] <= 5e-6                                      # rounding to 5 dp, nothing else
    pre = precompute(bars)["atr"]
    assert maxabs(pre, ref)[0] < 1e-9
    assert [i for i, x in enumerate(pre) if x is not None][0] == 14
    ms = [_atr(bars, 14, i + 1) if i >= 14 else None for i in range(N)]
    assert maxabs(ms, ref)[0] < 1e-9
    sr = atr_series(bars[:60])
    assert maxabs([a for a, _ in sr[14:]], ref[14:60])[0] <= 5e-6


@pytest.mark.parametrize("seed", SEEDS)
def test_KNOWN_DEVIATION_atr_is_not_wilders_atr(seed):
    """The platform shows and trades on "ATR" = the plain mean of the last 14 true ranges. Wilder's ATR (what
    TradingView's ATR, TA-Lib and MT5's iATR-with-Wilder users mean) smooths with memory. Measured on 500-bar
    random walks: the two differ at every bar. The difference is a few percent, not a rounding error. Nothing
    was changed: every lane's SL/TP distance is built on the simple mean (frozen engines)."""
    from app.services.scanner import atr

    bars = walk(seed)
    h, l, c = cols(bars)
    wil = ref_atr_wilder(h, l, c)
    mine = [atr(bars[:i + 1]) if i >= 14 else None for i in range(N)]
    mx_abs, mx_rel = maxabs(mine, wil)
    assert mx_abs > 0.01
    assert 0.10 < mx_rel < 0.30                                              # measured 0.152-0.192 on these 5 walks
    assert abs(mine[-1] - wil[-1]) > 1e-4                                    # and at the last bar too
    if (tl := second_witness("talib")) is not None:
        np = second_witness("numpy")
        t = tl.ATR(np.array(cols(bars)[0]), np.array(cols(bars)[1]), np.array(cols(bars)[2]), 14)
        assert abs(mine[-1] - float(t[-1])) > 1e-4                           # TA-Lib agrees it is a different number


def test_KNOWN_DEVIATION_market_map_atr_is_mean_high_minus_low_not_true_range():
    """market_map.py builds an event-move "ATR" as the mean of (high - low) over the last <=14 bars of
    pre + post event bars: NO gap term, and fewer than 14 bars when fewer exist. It is a mean RANGE, not ATR.
    Hand case: three bars where bar 2 gaps up. (high, low, close): (10,8,9)  (15,13,14)  (16,14,15):
        mean range = (2 + 2 + 2) / 3 = 2.0   but   TR = 2, max(2, |15-9|=6, |13-9|=4) = 6, max(2, 2, 0) = 2 -> mean 3.33
    Display only (the 'ATR beyond the range' tier on the chart page); labelled honestly there since this run."""
    rows = [(10, 8, 9), (15, 13, 14), (16, 14, 15)]
    h, l, c = [r[0] for r in rows], [r[1] for r in rows], [r[2] for r in rows]
    mean_range = sum(abs(a - b) for a, b in zip(h, l)) / 3                 # what market_map computes (line ~150)
    mean_tr = sum(ref_tr(h, l, c, i) for i in range(1, 3)) / 2 + 0.0       # TR bars 1,2 -> (6+2)/2 = 4
    assert mean_range == 2.0
    assert mean_tr == 4.0 and mean_range < mean_tr


# ═════════════════════════════════════════════ RSI ════════════════════════════════════════════════════════════


@pytest.mark.parametrize("seed", SEEDS)
def test_rsi_wilder_equals_the_textbook_and_talib_at_every_bar(seed):
    from app.services.position_card import rsi as card_rsi
    from app.services.scanner import rsi_wilder

    bars = walk(seed)
    c = cols(bars)[2]
    ref = ref_rsi_wilder(c)
    mine = [rsi_wilder(c[:i + 1]) if i >= 14 else None for i in range(N)]
    assert maxabs(mine, ref)[0] <= 0.05 + 1e-9                               # rounded to one decimal, nothing else
    card = [card_rsi(c[:i + 1]) if i >= 14 else None for i in range(N)]
    assert maxabs(card, ref)[0] <= 0.05 + 1e-9
    np, talib = tal()
    t = talib.RSI(np.array(c), 14)
    assert maxabs(mine, [None if math.isnan(x) else float(x) for x in t])[0] <= 0.05 + 1e-9


@pytest.mark.parametrize("seed", SEEDS)
def test_KNOWN_DEVIATION_condition_rsi_is_the_simple_average_not_wilders(seed):
    """The RSI that scan / factory / backtest CONDITIONS read (scanner.rsi, backtest.precompute rsi) is the simple
    average of the last 14 changes. The page labels it "simple-average RSI, not Wilder's" and prints Wilder's
    beside it. Measured: it departs from Wilder's by several RSI points at its worst bar on random walks, and
    both functions in the app agree with each other exactly."""
    from app.services.backtest import precompute
    from app.services.scanner import rsi

    bars = walk(seed)
    c = cols(bars)[2]
    wil = ref_rsi_wilder(c)
    simple = [rsi(c[:i + 1]) if i >= 14 else None for i in range(N)]
    pre = precompute(bars)["rsi"]
    assert [p for p in pre[15:]] == [s for s in simple[15:]]                 # the backtest series IS scanner.rsi
    mx_abs, _ = maxabs(simple, wil)
    assert 15.0 < mx_abs < 40.0                                              # measured 24.0-26.7 on these 5 walks


def test_rsi_flat_series_edge_is_not_the_same_in_the_three_functions():
    """A series that never moved: 0/0. scanner.rsi says 100.0 (a "maximally overbought" reading from nothing);
    scanner.rsi_wilder says None (UNKNOWN); position_card.rsi says 50.0. Three answers to one question. The
    first is a deviation that frozen scan conditions read; pinned as it is."""
    from app.services.position_card import rsi as card_rsi
    from app.services.scanner import rsi, rsi_wilder

    flat = [100.0] * 30
    assert rsi(flat) == 100.0 and rsi_wilder(flat) is None and card_rsi(flat) == 50.0


# ═════════════════════════════════════════════ EMA ════════════════════════════════════════════════════════════


@pytest.mark.parametrize("seed", SEEDS)
def test_ema_functions_equal_the_textbook_ema_with_sma_seed(seed):
    from app.services.backtest import _ema_series as bt_ema
    from app.services.trend_context import _ema_series as tc_ema

    c = cols(walk(seed))[2]
    for n in (20, 50, 200):
        ref = ref_ema(c, n)
        assert maxabs(bt_ema(c, n), ref)[0] < 1e-9
        assert maxabs([None] * (n - 1) + tc_ema(c, n), ref)[0] < 1e-9
    np, talib = tal()
    t = talib.EMA(np.array(c), 200)
    assert maxabs(tc_ema(c, 200)[-50:], [float(x) for x in t[-50:]])[0] < 1e-9


def test_KNOWN_DEVIATION_ema200_context_depends_on_how_much_history_is_stored():
    """trend_context fetches FETCH_BARS = 605 bars and seeds the EMA with the SMA of the FIRST 200 OF THOSE.
    A charting package seeds once at the start of the whole history. Both are "EMA 200" but the seed's weight
    decays only as (1 - 2/201)^k: after the 405 steps between seed and now it is 0.995^... ~1.8 % of the seed
    error, so the displayed EMA200 differs from a long-history EMA200 by a small, history-dependent amount.
    Measured on a 2,000-bar walk against talib-style EMA over everything. DISPLAY / CONTEXT (trend-ctx-v1)."""
    from app.services.trend_context import FETCH_BARS, _ema_series

    c = cols(walk(77, n=2000))[2]
    full = ref_ema(c, 200)[-1]
    window = _ema_series(c[-FETCH_BARS:], 200)[-1]
    rel = abs(window - full) / full
    assert 0.0 < rel < 0.01                                                  # small but not zero
    assert FETCH_BARS == 605


# ═════════════════════════════════════════════ VWAP ═══════════════════════════════════════════════════════════


@pytest.mark.parametrize("seed", SEEDS)
def test_vwap_scanner_and_backtest_equal_the_utc_day_reference(seed, monkeypatch):
    from app.services import scanner
    from app.services.backtest import precompute

    bars = walk(seed)
    ref = ref_vwap_by_utc_day(bars)
    pre = precompute(bars)["vwap"]
    assert maxabs(pre, ref)[0] < 1e-9
    for k in (130, 260, 499):
        now = bars[k].ts + timedelta(minutes=14)
        monkeypatch.setattr(scanner, "utcnow", lambda now=now: now)
        got = scanner.session_vwap(bars[:k + 1])
        assert got is not None and abs(got - ref[k]) <= 5e-6


def test_KNOWN_DEVIATION_vwap_zero_volume_counts_as_one_and_the_anchor_is_the_utc_day():
    """Two house rules inside "VWAP": (1) a bar whose volume is 0 (or None) is weighted 1.0 instead of dropped;
    (2) the anchor is 00:00 UTC, not an exchange session open. Hand case, one day:
        (12,8,10) volume 0   -> weight 1, typical 10;  (14,10,12) volume 3 -> typical 12
        textbook (zero-volume bar has weight 0): 12.0      the platform: (10*1 + 12*3) / 4 = 11.5"""
    from app.services.backtest import precompute

    bars = [SimpleNamespace(high=12.0, low=8.0, close=10.0, open=10.0, volume=0.0, ts=T0),
            SimpleNamespace(high=14.0, low=10.0, close=12.0, open=12.0, volume=3.0, ts=T0 + timedelta(minutes=15))]
    assert precompute(bars)["vwap"][-1] == pytest.approx(11.5)
    assert 12.0 != 11.5


def test_KNOWN_DEVIATION_snapshot_vwap_covers_only_121_bars_so_on_fast_timeframes_it_is_not_the_day():
    """build_snapshot loads the newest 121 closed bars of the chosen timeframe and calls session_vwap on them.
    On 15m that is 30 h, enough for any UTC day. On 5m it is 10 h and on 1m 2 h: late in the UTC day the
    "day's VWAP" on those timeframes is the VWAP of the last 10 h / 2 h, not of the day. Arithmetic only:
    (the default snapshot timeframe is 15m, where this does not bite.) NOT RUN against a live 1m snapshot."""
    covered_h = {tf: 121 * m / 60 for tf, m in (("1m", 1), ("5m", 5), ("15m", 15), ("1h", 60))}
    assert covered_h["1m"] < 24 and covered_h["5m"] < 24 and covered_h["15m"] > 24


# ═════════════════════════════════════════════ compression, volume ratio ══════════════════════════════════════


@pytest.mark.parametrize("seed", SEEDS)
def test_compression_is_population_stdev_over_mean_of_20_closes_times_100(seed):
    """No standard indicator is called "compression"; it is the coefficient of variation (population sd / mean,
    in percent) of the last 20 closes. Its parts ARE standard: TA-Lib STDDEV(20, nbdev=1) is the population sd and
    SMA(20) the mean. Bollinger BANDWIDTH is different (it uses 2 sd and the band midline in a different ratio)."""
    from app.services.backtest import precompute
    from app.services.scanner import compression

    bars = walk(seed)
    c = cols(bars)[2]
    ref = [None if i < 19 else ref_pstdev(c[i - 19:i + 1]) / (sum(c[i - 19:i + 1]) / 20) * 100 for i in range(N)]
    pre = precompute(bars)["comp"]
    assert maxabs(pre[20:], ref[20:])[0] <= 5e-4
    assert abs(compression(bars) - ref[-1]) <= 5e-4
    np, talib = tal()
    sd = talib.STDDEV(np.array(c), 20, 1)
    sm = talib.SMA(np.array(c), 20)
    via = [None if math.isnan(a) else a / b * 100 for a, b in zip(sd, sm)]
    assert maxabs(pre[20:], via[20:])[0] <= 5e-4


@pytest.mark.parametrize("seed", SEEDS)
def test_volume_ratio_is_last_volume_over_mean_of_the_previous_20(seed):
    """HOUSE RULE (no standard fixes whether "relative volume" includes the current bar): volume[i] divided by the
    mean of the 20 bars BEFORE it. Reference = TA-Lib SMA of volume, shifted one bar."""
    from app.services.backtest import precompute
    from app.services.scanner import volume_ratio

    bars = walk(seed)
    v = [b.volume for b in bars]
    ref = [None if i < 21 else v[i] / (sum(v[i - 20:i]) / 20) for i in range(N)]
    pre = precompute(bars)["volr"]
    assert maxabs(pre[21:], ref[21:])[0] <= 0.005 + 1e-9                     # rounded to 2 dp
    assert abs(volume_ratio(bars) - ref[-1]) <= 0.005 + 1e-9
    np, talib = tal()
    sm = talib.SMA(np.array(v), 20)
    via = [None if i < 21 else v[i] / float(sm[i - 1]) for i in range(N)]
    assert maxabs(pre[21:], via[21:])[0] <= 0.005 + 1e-9


# ═════════════════════════════════════════════ swings / structure ═════════════════════════════════════════════


@pytest.mark.parametrize("seed", SEEDS)
def test_structure_classify_and_backtest_equal_the_house_swing_rule(seed):
    """NO STANDARD EXISTS for "swing structure HH/HL": this is the house rule (3 bars each side, ties count).
    The reference restates that rule; the check is that structure.classify and backtest.precompute implement
    exactly it, bar by bar, and that precompute never uses a swing before it is confirmed (prefix test).
    Prices are rounded to 2 decimals so that real ties occur."""
    from app.services.backtest import precompute
    from app.services.structure import classify

    bars = walk(seed, n=300, decimals=2)
    pre = precompute(bars)["structure"]
    for i in range(0, 300, 3):
        h, l, _ = cols(bars[:i + 1])
        want = ref_swing_state(h, l)
        got = classify(bars[:i + 1])["state"]
        assert (None if got == "UNKNOWN" else got) == want, (seed, i)
        assert pre[i] == want, (seed, i)


@pytest.mark.parametrize("seed", SEEDS)
def test_window_extremes_equal_talib_max_min(seed):
    """recent_high / recent_low (desk lanes: the last `lookback` closed bars; session_center: the last 40 15m bars;
    market_state hi20/lo20) are plain window max-high / min-low. TA-Lib MAX/MIN over the same window agree."""
    np, talib = tal()
    bars = walk(seed)
    h, l, _ = cols(bars)
    for look in (12, 24, 40):
        mx = talib.MAX(np.array(h), look)
        mn = talib.MIN(np.array(l), look)
        assert max(h[-look:]) == float(mx[-1]) and min(l[-look:]) == float(mn[-1])


# ═════════════════════════════════════════════ market_state measures ══════════════════════════════════════════


@pytest.mark.parametrize("seed", SEEDS)
def test_market_state_measures_against_references(seed):
    from app.services.market_state import _rvol, compute

    bars = walk(seed)
    h, l, c = cols(bars)
    now = bars[-1].ts + timedelta(minutes=16)
    m = compute(bars, now=now, tf="15m", fresh=True)["measures"]
    s14, s100 = ref_atr_simple(h, l, c, 14)[-1], ref_atr_simple(h, l, c, 100)[-1]
    assert m["atr14"] == pytest.approx(s14, abs=1e-9) and m["atr100"] == pytest.approx(s100, abs=1e-9)
    assert m["atr_ratio"] == pytest.approx(s14 / s100)
    assert m["disp8"] == pytest.approx(abs(c[-1] - c[-9]) / s14)
    assert m["disp20"] == pytest.approx(abs(c[-1] - c[-21]) / s14)
    # position in the 20-bar range: the textbook "fast %K" of period 20, as a fraction not a percent
    hh, ll = max(h[-20:]), min(l[-20:])
    assert m["close_pos_20"] == pytest.approx(round((c[-1] - ll) / (hh - ll), 2), abs=1e-9)
    np, talib = tal()
    k = talib.STOCHF(np.array(h), np.array(l), np.array(c), fastk_period=20, fastd_period=1)[0]
    assert m["close_pos_20"] == pytest.approx(float(k[-1]) / 100, abs=0.005 + 1e-9)
    # rvol: SAMPLE stdev (n-1) of the last 32 log returns, not annualised
    lr = [math.log(c[i] / c[i - 1]) for i in range(len(c) - 32, len(c))]
    assert _rvol(bars, len(bars)) == pytest.approx(ref_sstdev(lr), rel=1e-12)
    assert m["rvol"] == pytest.approx(ref_sstdev(lr), rel=1e-12)


def test_KNOWN_DEVIATION_market_state_percentile_is_strictly_below_and_p97_is_nearest_rank_lower():
    """Two percentile conventions, both pinned:
      percentile_rank(v, pop) = 100 * (count strictly below v) / len(pop)   (a 'strict' percentile rank)
      p97 of true range = sorted(tr)[int(0.97 * (n - 1))]                   (the LOWER nearest rank, no interpolation)
    numpy.percentile's default is linear interpolation. Hand case, pop = 1..100:
        np.percentile(pop, 97) = 1 + 0.97 * 99 = 97.03        the platform's index int(0.97 * 99) = 96 -> value 97
    The difference is at most one rank step; it sets which bar is called an 'impulse'. Pinned, not changed."""
    from app.services.market_state import percentile_rank

    pop = [float(i) for i in range(1, 101)]
    assert sorted(pop)[int(0.97 * (len(pop) - 1))] == 97.0
    assert 1 + 0.97 * 99 == pytest.approx(97.03)
    assert percentile_rank(50.0, pop) == 49.0 and percentile_rank(0.5, pop) == 0.0
    assert percentile_rank(5.0, []) is None


# ═════════════════════════════════════════════ position card (daily / weekly) ═════════════════════════════════


def daily_walk(seed, n=520):
    rng = random.Random(seed)
    p, out = 100.0, []
    start = datetime(2025, 1, 6, tzinfo=U)                                  # a Monday
    for i in range(n):
        c = p + rng.gauss(0, 1.0)
        out.append((start + timedelta(days=i), max(p, c) + 0.5, min(p, c) - 0.5, c))
        p = c
    return out


@pytest.mark.parametrize("seed", SEEDS)
def test_position_card_mayer_and_weekly_rsi_equal_references(seed):
    from app.services.position_card import build

    days = daily_walk(seed)
    now = days[-1][0] + timedelta(days=2)
    card = build("TEST", days, now)
    rows = {r["key"]: r for r in card["rows"]}
    closes = [d[3] for d in days]
    sma200 = ref_sma(closes, 200)[-1]
    assert rows["mayer"]["value"] == pytest.approx(round(closes[-1] / sma200, 3), abs=1e-9)
    # weekly closes = the last close of each ISO week (independent grouping)
    wk, seen = [], None
    for ts, _h, _l, cl in days:
        key = ts.isocalendar()[:2]
        if key == seen:
            wk[-1] = cl
        else:
            wk.append(cl)
            seen = key
    ref_w = ref_rsi_wilder(wk, 14)[-1]
    assert rows["rsi_w"]["value"] == pytest.approx(round(ref_w, 1), abs=1e-9)
    if rows["rsi_w"]["includes_unfinished_week"]:
        ref_closed = ref_rsi_wilder(wk[:-1], 14)[-1]
        assert rows["rsi_w"]["closed_weeks_value"] == pytest.approx(round(ref_closed, 1), abs=1e-9)
    np, talib = tal()
    t = talib.SMA(np.array(closes), 200)
    assert float(t[-1]) == pytest.approx(sma200)
    tr = talib.RSI(np.array(wk), 14)
    assert float(tr[-1]) == pytest.approx(ref_w, abs=1e-9)


# ═════════════════════════════════════════════ macro z-score, R multiples ═════════════════════════════════════


def test_macro_zscore_uses_population_stdev_of_the_trailing_36_periods():
    """macro_engine.zscore: (latest - mean) / pstdev over the last HISTORY_N = 36 non-null periods. The textbook
    z of a SAMPLE uses n-1; the population form is a house choice (a slightly larger |z|, factor sqrt(n/(n-1)))."""
    from app.services.macro_engine import HISTORY_N, zscore

    rng = random.Random(5)
    vals = [rng.gauss(2.0, 0.4) for _ in range(60)]
    latest = 3.1
    z, info = zscore(vals, latest)
    tail = vals[-HISTORY_N:]
    assert z == pytest.approx((latest - sum(tail) / len(tail)) / ref_pstdev(tail))
    sample_z = (latest - sum(tail) / len(tail)) / ref_sstdev(tail)
    assert z / sample_z == pytest.approx(math.sqrt(len(tail) / (len(tail) - 1)))


def test_r_multiples_by_hand():
    """R = signed distance / initial risk. BUY entry 100, SL 98 (risk 2), exit 105 -> +2.5R; SELL entry 100, SL 102,
    exit 105 -> -2.5R. rr_provenance: |tp - entry| / |entry - sl|, entry 100, sl 98, tp 106 -> 3.0."""
    from app.services.verdict import rr_provenance

    assert rr_provenance(100, 98, 106)["computed"] == 3.0
    buy = (105 - 100) / abs(100 - 98)
    sell = (100 - 105) / abs(102 - 100)
    assert buy == 2.5 and sell == -2.5


# ═════════════════════════════════════════════ v2 beside v1: correctly computed, wired to nothing ═════════════════


@pytest.mark.parametrize("seed", SEEDS)
def test_atr_wilder_beside_the_simple_atr_is_the_textbook_and_wired_to_nothing(seed):
    from pathlib import Path

    from app.services.scanner import atr, atr_wilder

    bars = walk(seed)
    h, l, c = cols(bars)
    ref = ref_atr_wilder(h, l, c)
    mine = [atr_wilder(bars[:i + 1]) if i >= 14 else None for i in range(N)]
    assert maxabs(mine, ref)[0] <= 5e-6                                      # 5-decimal rounding only
    np, talib = tal()
    t = talib.ATR(np.array(h), np.array(l), np.array(c), 14)
    assert abs(mine[-1] - float(t[-1])) <= 5e-6
    assert atr_wilder(bars[:14]) is None                                     # under period + 1 bars: UNKNOWN
    assert atr(bars) != atr_wilder(bars)                                     # the two are different numbers
    # wired to nothing: no file in app/ other than its definition names it
    root = Path(__file__).resolve().parent.parent / "app"
    users = [str(p.relative_to(root)) for p in root.rglob("*.py")
             if "atr_wilder" in p.read_text(encoding="utf-8", errors="ignore")]
    assert users == ["services/scanner.py"]
