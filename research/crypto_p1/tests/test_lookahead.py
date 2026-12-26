"""No look-ahead, per detector: run on bars[:N] and on bars[:N+M]; every detection known by bar N-1 must be identical."""
import numpy as np
import pytest

from p1.bars import aggregate, atr_wilder
from p1.detectors import fib_plans, swing_setups, zigzag_plans
from p1.study import prefix_check

from conftest import random_bars, random_walk_m1

CASES = [("zigzag", 2.0), ("zigzag", 1.5), ("zigzag", 2.5), ("zigzag", 3.0), ("fib", 5), ("fib", 3), ("fib", 8), ("swing", 5)]


@pytest.mark.parametrize("study,value", CASES)
@pytest.mark.parametrize("seed", [11, 12])
def test_detector_prefix_identity(study, value, seed):
    o, h, l, c = random_bars(seed, 6000)
    for N, M in ((3000, 1500), (3777, 1), (4500, 1500)):
        res = prefix_check(study, value, o, h, l, c, N, M)
        assert res["plans_compared"] > 5
        assert res["plans_differ"] == 0
        if study == "zigzag":
            assert res["pivots_compared"] > 20 and res["pivots_differ"] == 0


def test_prefix_check_can_fail():
    """The check itself is not blind: a detector that peeks one bar ahead is caught."""
    from p1 import study as st
    o, h, l, c = random_bars(5, 3000)

    def peeking(o, h, l, c, v):
        # 'detects' at bar j a plan that depends on bar j+1 (the last bar has no future, so its answer differs between prefixes)
        n = len(c)
        return {"plans": [{"j": j, "x": float(c[min(j + 1, n - 1)])} for j in range(n - 3, n)]}
    st.DETECTORS["_peek"] = peeking
    try:
        assert prefix_check("_peek", 0, o, h, l, c, 1500, 10)["plans_differ"] > 0
    finally:
        del st.DETECTORS["_peek"]


@pytest.mark.parametrize("zz", [1.5, 2.0, 3.0])
def test_zigzag_confirmed_pivots_and_developing_leg_are_kept_apart(zz):
    o, h, l, c = random_bars(21, 5000)
    res = zigzag_plans(o, h, l, c, zz)
    log, live = res["log"], res["live"]
    assert all(p["ci"] > p["i"] for p in log)                         # a pivot exists only from a LATER confirming bar
    assert [p["ci"] for p in log] == sorted(p["ci"] for p in log)     # the log is in confirmation order (append-only)
    confirmed = {(p["i"], p["kind"]) for p in log}
    for pl in res["plans"]:
        assert pl["j"] >= pl["pivot_i"] + 1 and (pl["pivot_i"], 1 if pl["dir"] == 1 else 0) in confirmed
    assert live is not None and live["status"].startswith("UNCONFIRMED")
    assert live["from_i"] == res["line"][-1]["i"] and live["to_i"] > live["from_i"]
    # the live leg's end is not a confirmed pivot, and no plan was made from it
    assert all(pl["pivot_i"] <= res["line"][-1]["i"] for pl in res["plans"] if pl["j"] >= log[-1]["ci"])


def test_fib_uses_confirmed_swings_only_and_fixed_ratios():
    from p1 import detectors as d
    assert d.FIB_RATIOS == (0.618, 1.0, 1.272, 1.618, 2.0, 2.618) and (d.FIB_TP1, d.FIB_TP2) == (1.0, 1.618)
    o, h, l, c = random_bars(31, 5000)
    for L in (3, 5, 8):
        for p in fib_plans(o, h, l, c, L)["plans"]:
            assert p["j"] == p["c_i"] + L and p["a_i"] <= p["b_i"] <= p["c_i"]          # made at the bar that CONFIRMS C
            # (equal indices: an outside bar that is both a pivot high and a pivot low — the Terminal's list allows it; counted in the report)
            assert p["tp1"] == pytest.approx(p["c"] + 1.0 * (p["b"] - p["a"])) and p["tp2"] == pytest.approx(p["c"] + 1.618 * (p["b"] - p["a"]))
            assert p["entry"] == p["b"] and p["sl"] == p["c"]
            assert min(p["a"], p["b"]) < p["c"] < max(p["a"], p["b"])


def test_swing_setup_levels():
    o, h, l, c = random_bars(41, 5000)
    ps = swing_setups(o, h, l, c)["plans"]
    assert len(ps) > 30
    for p in ps:
        risk = abs(p["entry"] - p["sl"])
        assert p["entry"] == c[p["j"]] and p["tp1"] == pytest.approx(p["entry"] + p["dir"] * risk)
        if p["tp2_rule"] == "2R":
            assert p["tp2"] == pytest.approx(p["entry"] + p["dir"] * 2 * risk)
        else:
            assert p["dir"] * (p["tp2"] - p["tp1"]) > 0


def test_aggregation_and_atr_do_not_see_the_future():
    m1 = random_walk_m1(6000, seed=9)
    cut = 4000
    part = type(m1)("T", "spot", m1.t0, m1.o[:cut], m1.h[:cut], m1.l[:cut], m1.c[:cut])
    for tf in ("M5", "M15", "H1"):
        bf, bp = aggregate(m1, tf), aggregate(part, tf)
        assert np.array_equal(bf.c[:bp.n], bp.c) and np.array_equal(bf.h[:bp.n], bp.h)
        assert np.array_equal(atr_wilder(bf)[:bp.n], atr_wilder(bp), equal_nan=True)
