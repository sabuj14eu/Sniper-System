"""The platform's LIVE ZigZag engine (`cryptohunter/study_zigzag.py`, v5.301, pure Python) against this harness's own frozen
functions, on seeded synthetic bars: `p1.detectors.zz_candidates / zz_walk / zigzag_plans` for the pivots, the labels and
the pullback plan, and `p1.fills.simulate` for the plan's life.

The live engine judges a plan on 5-minute candles where the harness uses 1-minute bars. The RULES are compared here at the
same grain: `simulate` is given the candles as its "minutes" (3 of them to a study bar, 180 to the horizon), so any
difference would be a difference of rule, not of data. What the rougher grain costs on real prices is NOT measured here.
Skipped when the platform package is not importable from this checkout. Nothing here reads market data."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from conftest import make_m1, random_bars

REPO = Path(__file__).resolve().parents[3]
if (REPO / "cryptohunter" / "study_zigzag.py").exists() and str(REPO) not in sys.path:
    sys.path.append(str(REPO))                       # appended, never first: nothing of this harness is shadowed
live = pytest.importorskip("cryptohunter.study_zigzag")

T = datetime(2026, 1, 5, tzinfo=timezone.utc)
M5 = timedelta(minutes=5)


def test_the_constants_are_the_harness_constants():
    from p1 import detectors as d

    assert (live.ZZ_LOOKBACK, live.ZZ_MAX_SCAN, live.ZZ_ZONE, live.ZZ_SL_ATR, live.ZZ_TP2_EXT, live.ZZ_HORIZON, live.ZZ_WARMUP, live.ZZ_MIN_PIVOTS_BEFORE) == \
        (d.ZZ_LOOKBACK, d.ZZ_MAX_SCAN, d.ZZ_ZONE, d.ZZ_SL_ATR, d.ZZ_TP2_EXT, d.ZZ_HORIZON, d.ZZ_WARMUP, d.ZZ_MIN_PIVOTS_BEFORE)


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
@pytest.mark.parametrize("zz", [3.0, 1.5, 2.5, 2.0])
def test_live_pivots_labels_and_plans_equal_the_harness(seed, zz):
    from p1.bars import atr_sma_segment
    from p1.detectors import zigzag_plans, zz_candidates

    o, h, l, c = random_bars(seed, n=5000)
    H, L, C = h.tolist(), l.tolist(), c.tolist()
    ref_c = zz_candidates(h, l, atr_sma_segment(h, l, c, 14), zz)
    mine_c = live.candidates(H, L, live.atr_sma(H, L, C), zz)
    assert [(x[0], x[1], x[2], x[3]) for x in mine_c] == [(int(x[0]), int(x[1]), int(x[2]), float(x[3])) for x in ref_c] and len(mine_c) > 60
    assert [x[4] for x in mine_c] == pytest.approx([float(x[4]) for x in ref_c], rel=1e-10)
    ref = zigzag_plans(o, h, l, c, zz)
    line, log = live.walk_all(H, L, C, zz)
    key = lambda p: (int(p["kind"]), int(p["i"]), int(p["ci"]), p["label"], int(p["n_before"]), int(p["start"]["i"]) if p["start"] else None)   # noqa: E731
    assert [key(p) for p in log] == [key(p) for p in ref["log"]] and len(log) > 30
    assert [p["price"] for p in log] == [float(p["price"]) for p in ref["log"]]
    mine = [(p, live.plan_of(p, C[p["ci"]], p["ci"])) for p in log]
    mine = [(p, pl) for p, pl in mine if pl is not None]
    assert len(mine) == len(ref["plans"]) > 5
    for (p, pl), r in zip(mine, ref["plans"]):
        assert (p["ci"], p["i"], pl["dir"], pl["etype"], pl["horizon"], pl["skip"], pl["recordable"], pl["after"]) == \
            (r["j"], r["pivot_i"], r["dir"], r["etype"], r["horizon"], r["skip"], r["recordable"], r["after"])
        for k in ("entry", "sl", "tp1", "tp2", "inval", "zone_low", "zone_high"):
            assert pl[k] == pytest.approx(r[k], rel=1e-10)
    assert any(pl["recordable"] for _, pl in mine) and any(not pl["recordable"] for _, pl in mine)


@pytest.mark.parametrize("seed", [11, 12, 13])
def test_live_plan_life_equals_the_harness_fill_engine_at_the_same_grain(seed):
    from p1.fills import simulate

    rng = np.random.default_rng(seed)
    n = 3000
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.002, n)))
    o = np.concatenate(([100.0], c[:-1]))
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.001, n)))
    l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.001, n)))
    for k in rng.choice(np.arange(50, n - 50), size=25, replace=False):      # holes: a candle that was never stored
        o[k] = h[k] = l[k] = c[k] = np.nan
    m1 = make_m1(o, h, l, c)
    bars = [SimpleNamespace(open_time=T + int(k) * M5, open=float(o[k]), high=float(h[k]), low=float(l[k]), close=float(c[k])) for k in range(n) if np.isfinite(c[k])]
    newest = bars[-1].open_time
    seen: dict = {}
    for trial in range(900):
        known = int(rng.integers(5, (n - 200) // 3)) * 3                     # the close of a study bar: every third candle
        px = c[known - 1] if np.isfinite(c[known - 1]) else 100.0
        d = 1 if rng.random() < 0.5 else -1
        risk = px * rng.uniform(0.001, 0.02)
        entry = px - d * px * rng.uniform(0.0, 0.01)
        sl = entry - d * risk
        tp1, tp2 = entry + d * risk * rng.uniform(0.3, 1.5), entry + d * risk * rng.uniform(1.6, 4.0)
        inval = sl if trial % 3 else entry + d * risk * rng.uniform(0.1, 1.5)   # a third of the plans: a level a 15m close can cross before the entry
        ref = simulate(m1, d, "LIMIT", entry, sl, tp1, tp2, known, 180, 3, inval)
        t0 = T + known * M5
        got = live.judge(d, entry, sl, tp1, tp2, inval, [b for b in bars if t0 <= b.open_time < t0 + 180 * M5], t0, data_through=newest)
        assert got["status"] == ref["status"], (trial, got, ref)
        seen[ref["status"]] = seen.get(ref["status"], 0) + 1
        assert got["fill"] == ref["fill"]
        assert (got["gross_r"] is None) == (ref["gross_r"] is None)
        if ref["gross_r"] is not None:
            assert got["gross_r"] == pytest.approx(ref["gross_r"], rel=1e-12) and got["exit"] == ref["exit"] and got["tp1"] == ref["tp1"]
        if ref["status"] == "AMBIGUOUS":
            assert (got["exit"], got["amb"]) == (ref["exit"], ref["amb"])
        if ref.get("fill_idx") is not None:
            assert got["entry_ts"] == T + (ref["fill_idx"] + 1) * M5         # the live engine stamps the candle's CLOSE
        if ref.get("exit_idx") is not None:
            assert got["exit_ts"] == T + (ref["exit_idx"] + 1) * M5
    assert set(seen) == {"UNFILLED", "INVALIDATED", "AMBIGUOUS", "SL", "TP2", "EXPIRED", "BREAK"} and min(seen.values()) >= 5, seen
