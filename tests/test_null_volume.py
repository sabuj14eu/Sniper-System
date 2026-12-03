"""Item 6 (FIVE_CHECKS 2026-12-02): `volume_ratio` / `precompute` raise on a NULL volume.

CAN INGEST WRITE ONE? Read on 2026-12-02: the model column is `volume: Mapped[float] = mapped_column(Float,
default=0.0)` -> NOT NULL in the metadata (asserted below); every writer coerces — webhooks._apply_candle and
webhooks._bar_fault `float(c.get("v", c.get("volume", 0)) or 0)`, candle_repair._parse_bars `float(b.get("v", 0)
or 0)`. So no door in this repository writes NULL. NOT KNOWN: whether the table on the box carries the NOT NULL
constraint (create_all never alters an existing column), and candle_repair's revert re-inserts archived rows as
they were. The functions must therefore not crash on one: a NULL is UNKNOWN (None) — never a fabricated ratio.

precompute is the backtest engine (2.1.0) the Strategy Factory and the Model Lab read. The fix must not move one
number for any non-NULL input: the pre-change functions are kept below, verbatim, and compared over random series."""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from statistics import pstdev
from types import SimpleNamespace

T0 = datetime(2026, 3, 3, tzinfo=timezone.utc)


def _bars(vols, seed=1):
    rnd = random.Random(seed)
    out, p = [], 100.0
    for i, v in enumerate(vols):
        o = p
        p = max(1.0, p + rnd.uniform(-1.5, 1.5))
        out.append(SimpleNamespace(ts=T0 + timedelta(minutes=15 * i), open=o, high=max(o, p) + rnd.uniform(0, 1),
                                   low=min(o, p) - rnd.uniform(0, 0.9), close=p, volume=v))
    return out


# ── the PRE-CHANGE functions, verbatim (scanner.py and backtest.py at 46f9617) ──────────────────────────────

def _old_volume_ratio(candles, lookback: int = 20):
    if len(candles) < lookback + 1 or not any(c.volume for c in candles[-lookback - 1:-1]):
        return None
    avg = sum(c.volume for c in candles[-lookback - 1:-1]) / lookback
    return round(candles[-1].volume / avg, 2) if avg else None


def _old_precompute(candles):
    from app.services.backtest import SWING, _ema_series, aware, session_of

    n = len(candles)
    closes = [c.close for c in candles]

    atr = [None] * n
    trs: list[float] = []
    for i in range(1, n):
        c, p = candles[i], candles[i - 1]
        trs.append(max(c.high - c.low, abs(c.high - p.close), abs(c.low - p.close)))
        if len(trs) >= 14:
            atr[i] = sum(trs[-14:]) / 14

    rsi = [None] * n
    for i in range(15, n):
        diffs = [closes[j] - closes[j - 1] for j in range(i - 13, i + 1)]
        gains = sum(d for d in diffs if d > 0) / 14
        losses = sum(-d for d in diffs if d < 0) / 14
        rsi[i] = 100.0 if losses == 0 else round(100 - 100 / (1 + gains / losses), 1)

    vwap = [None] * n
    num = den = 0.0
    day = None
    for i, c in enumerate(candles):
        d = aware(c.ts).date()
        if d != day:
            day, num, den = d, 0.0, 0.0
        vol = c.volume or 1.0
        num += (c.high + c.low + c.close) / 3 * vol
        den += vol
        vwap[i] = num / den if den else None

    volr = [None] * n
    for i in range(21, n):
        avg = sum(c.volume for c in candles[i - 20:i]) / 20
        volr[i] = round(candles[i].volume / avg, 2) if avg else None

    comp = [None] * n
    for i in range(20, n):
        window = closes[i - 19:i + 1]
        mean = sum(window) / 20
        comp[i] = round(pstdev(window) / mean * 100, 3) if mean else None

    ema20, ema50, ema200 = (_ema_series(closes, p) for p in (20, 50, 200))
    ema_align = [None] * n
    for i in range(n):
        a, b, c200 = ema20[i], ema50[i], ema200[i]
        if a is None or b is None:
            continue
        if c200 is not None:
            ema_align[i] = "bullish" if a > b > c200 else "bearish" if a < b < c200 else "mixed"
        else:
            ema_align[i] = "bullish" if a > b else "bearish" if a < b else "mixed"

    pivots: list[tuple[int, float, str]] = []
    for p in range(SWING, n - SWING):
        window = candles[p - SWING:p + SWING + 1]
        if candles[p].high == max(c.high for c in window):
            pivots.append((p, candles[p].high, "H"))
        if candles[p].low == min(c.low for c in window):
            pivots.append((p, candles[p].low, "L"))

    structure = [None] * n
    hi: list[float] = []
    lo: list[float] = []
    pi = 0
    max_pivot_lag_ok = True
    for i in range(n):
        while pi < len(pivots) and pivots[pi][0] <= i - SWING:
            _, price, kind = pivots[pi]
            (hi if kind == "H" else lo).append(price)
            pi += 1
        if pi > 0 and pivots[pi - 1][0] + SWING > i:
            max_pivot_lag_ok = False
        if len(hi) >= 2 and len(lo) >= 2:
            if hi[-1] > hi[-2] and lo[-1] > lo[-2]:
                structure[i] = "HH/HL"
            elif hi[-1] < hi[-2] and lo[-1] < lo[-2]:
                structure[i] = "LH/LL"
            else:
                structure[i] = "MIXED"

    session = [session_of(c.ts) for c in candles]
    return {"atr": atr, "rsi": rsi, "vwap": vwap, "volr": volr, "comp": comp,
            "structure": structure, "session": session, "ema_align": ema_align,
            "_pivot_causality_ok": max_pivot_lag_ok}


# ── the model: no door writes NULL ──────────────────────────────────────────────────────────────────────────

def test_the_model_column_is_not_null_and_the_doors_coerce():
    from pathlib import Path

    from app.models.trading import Candle

    col = Candle.__table__.c.volume
    assert col.nullable is False and col.default.arg == 0.0
    root = Path(__file__).resolve().parents[1] / "app"
    assert (root / "routers/webhooks.py").read_text().count('float(c.get("v", c.get("volume", 0)) or 0)') == 2
    assert 'float(b.get("v", 0) or 0)' in (root / "services/candle_repair.py").read_text()


# ── NULL is UNKNOWN: no crash, no fabricated ratio ──────────────────────────────────────────────────────────

def test_scanner_volume_ratio_with_a_null_volume_is_none_not_a_crash():
    from app.services.scanner import volume_ratio

    vols = [100.0 + i for i in range(21)]
    for hole in (0, 10, 19, 20):                       # in the history, and the newest bar itself
        v = list(vols)
        v[hole] = None
        assert volume_ratio(_bars(v)) is None, hole
    assert volume_ratio(_bars([None] * 21)) is None
    assert volume_ratio(_bars([None] + vols)) == _old_volume_ratio(_bars(vols))      # a NULL outside the window


def test_precompute_with_a_null_volume_gives_none_only_where_the_null_is_read():
    """volr[i] reads volumes i-20 .. i. A NULL at index 30 makes volr[30..50] None and leaves every other bar
    exactly what it is without the NULL. No other series reads volume except the VWAP weight, which treats a
    missing volume as it always treated a zero one (weight 1.0) and is not changed here."""
    from app.services.backtest import precompute

    vols = [100.0 + (i * 37) % 90 for i in range(80)]
    clean = precompute(_bars(vols))
    holed = list(vols)
    holed[30] = None
    s = precompute(_bars(holed))                       # raised TypeError before the fix
    for i in range(80):
        if 30 <= i <= 50:
            assert s["volr"][i] is None, i
        else:
            assert s["volr"][i] == clean["volr"][i], i
    for k in ("atr", "rsi", "comp", "structure", "session", "ema_align"):
        assert s[k] == clean[k]


# ── and not one number moves for a non-NULL input ───────────────────────────────────────────────────────────

def test_property_non_null_series_are_bit_identical_to_the_pre_change_functions():
    from app.services.backtest import precompute
    from app.services.scanner import volume_ratio

    rnd = random.Random(20261202)
    for case in range(300):
        n = rnd.randint(0, 120)
        kind = case % 4
        if kind == 0:
            vols = [rnd.uniform(0.0, 5000.0) for _ in range(n)]
        elif kind == 1:
            vols = [float(rnd.choice([0, 0, 0, 1, 250, 9000])) for _ in range(n)]      # many zero-volume bars
        elif kind == 2:
            vols = [0.0] * n                                                             # a feed with no volume
        else:
            vols = [rnd.randint(0, 3) for _ in range(n)]                                 # ints, as some feeds send
        bars = _bars(vols, seed=case)
        assert precompute(bars) == _old_precompute(bars), case
        for lookback in (20, 5):
            for end in range(0, n + 1, 7):
                assert volume_ratio(bars[:end], lookback) == _old_volume_ratio(bars[:end], lookback), (case, end)
        assert volume_ratio(bars) == _old_volume_ratio(bars), case
