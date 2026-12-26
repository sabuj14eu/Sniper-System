import numpy as np
import pytest

from p1.bars import aggregate, atr_sma_segment, atr_wilder, atr_wilder_segment, segments, true_range
from p1.common import SEARCH_START

from conftest import make_m1


def test_aggregation_with_a_hole_hand_computed():
    # 15 minutes; minute 7 is missing (NaN)
    c = np.array([10, 11, 12, 13, 14, 15, 16, np.nan, 18, 19, 20, 21, 22, 23, 24], dtype=float)
    o = c - 0.5
    h = c + 1.0
    l = c - 1.0
    m1 = make_m1(o, h, l, c)
    b = aggregate(m1, "M5")
    assert b.n == 3 and b.t.tolist() == [SEARCH_START, SEARCH_START + 300, SEARCH_START + 600]
    assert b.complete.tolist() == [True, False, True]
    assert (b.o[0], b.h[0], b.l[0], b.c[0]) == (9.5, 15.0, 9.0, 14.0)
    assert all(np.isnan(x[1]) for x in (b.o, b.h, b.l, b.c))            # the incomplete bar has NO invented values
    assert (b.o[2], b.h[2], b.l[2], b.c[2]) == (19.5, 25.0, 19.0, 24.0)
    assert segments(b.complete) == [(0, 1), (2, 3)]
    assert b.m1_index_of_close(0) == 5 and b.m1_index_of_close(2) == 15


def test_h4_is_on_the_utc_grid_and_m1_is_itself():
    n = 600
    c = np.arange(n, dtype=float) + 100
    m1 = make_m1(c, c + 1, c - 1, c, t0=SEARCH_START + 3600)          # grid starts at 01:00 UTC
    b = aggregate(m1, "H4")
    assert b.t[0] % 14400 == 0 and b.t[0] == SEARCH_START + 14400 and b.m1_offset == 180
    assert b.o[0] == c[180] and b.c[0] == c[180 + 239] and b.n == 1
    b1 = aggregate(m1, "M1")
    assert b1.n == n and b1.c.tolist() == c.tolist()


def test_atr_wilder_hand_computed_and_causal():
    h = np.array([10.0, 12, 11, 15, 14, 13])
    l = np.array([9.0, 10, 9, 11, 12, 10])
    c = np.array([9.5, 11, 10, 14, 13, 11])
    # TR: 1, max(2,|12-9.5|,|10-9.5|)=2.5, max(2,0,2)=2, max(4,5,1)=5, max(2,0,2)=2, max(3,0,3)=3
    assert true_range(h, l, c).tolist() == [1.0, 2.5, 2.0, 5.0, 2.0, 3.0]
    a = atr_wilder_segment(h, l, c, 3)
    assert np.isnan(a[:2]).all()
    assert a[2] == (1 + 2.5 + 2) / 3
    assert a[3] == pytest.approx((a[2] * 2 + 5) / 3) and a[4] == pytest.approx((a[3] * 2 + 2) / 3) and a[5] == pytest.approx((a[4] * 2 + 3) / 3)
    assert a[5] == pytest.approx(2.728395061728395)          # ((1+2.5+2)/3 -> 2.8889 -> 2.5926 -> 2.7284)
    # causal: the value at i does not change when later bars are added
    assert np.array_equal(atr_wilder_segment(h[:5], l[:5], c[:5], 3), a[:5], equal_nan=True)
    s = atr_sma_segment(h, l, c, 3)
    assert np.isnan(s[:3]).all() and s[3] == pytest.approx((2.5 + 2 + 5) / 3) and s[5] == pytest.approx((5 + 2 + 3) / 3)


def test_atr_restarts_after_a_break():
    n = 100
    c = np.full(n, 50.0)
    c[40:45] = np.nan
    m1 = make_m1(c, c + 1, c - 1, c)
    b = aggregate(m1, "M5")
    a = atr_wilder(b, 3)
    assert b.complete.tolist() == [True] * 8 + [False] + [True] * 11
    assert np.isnan(a[8]) and np.isnan(a[9]) and np.isnan(a[10]) and np.isfinite(a[11])     # warm-up again after the break
