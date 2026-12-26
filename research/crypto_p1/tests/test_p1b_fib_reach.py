"""Fibonacci reach rates: the reach test on hand-made minutes."""
import numpy as np

from p1 import fills
from p1.common import SEARCH_START
from p1.data import M1
from p1.fib_reach import BEHIND, NOT, REACHED, SAME, reach


def _m1(path):
    """path: list of (o, h, l, c) minutes."""
    a = np.array(path, dtype=float)
    n = len(a)
    return M1("TEST", "spot", SEARCH_START, a[:, 0].copy(), a[:, 1].copy(), a[:, 2].copy(), a[:, 3].copy(), np.ones(n), np.ones(n))


FLAT = (100.0, 100.2, 99.8, 100.0)


def test_level_reached_before_the_stop_and_level_never_reached():
    # long STOP at 101, stop 99. minute 2 fills; minute 4 trades 103; minute 6 stops.
    mins = [FLAT, FLAT, (100, 101.5, 100, 101.2), (101.2, 101.4, 100.9, 101), (101, 103.2, 101, 102), FLAT, (100, 100, 98.5, 99), FLAT, FLAT, FLAT]
    st, codes = reach(_m1(mins), 1, 101.0, 99.0, [100.5, 103.0, 104.0], 0, 10, 1, None, 10)
    assert st == fills.SL and codes == [BEHIND, REACHED, NOT]


def test_level_and_stop_in_one_minute_is_reported_apart():
    mins = [FLAT, (100, 101.5, 100, 101.2), (101.2, 103.5, 98.5, 99), FLAT, FLAT, FLAT]
    st, codes = reach(_m1(mins), 1, 101.0, 99.0, [103.0], 0, 6, 1, None, 6)
    assert st == fills.SL and codes == [SAME]


def test_the_fill_minute_counts_for_no_level_and_expiry_keeps_the_whole_horizon():
    # the fill minute itself trades 103: not counted (as in the fill engine); no stop; a later minute trades 102
    mins = [FLAT, (100, 103.5, 100, 101.2), (101.2, 101.4, 101, 101.2), (101.2, 102.1, 101, 101.5), (101.5, 101.6, 101.2, 101.4), (101.4, 101.5, 101.3, 101.4)]
    st, codes = reach(_m1(mins), 1, 101.0, 99.0, [102.0, 103.0], 0, 6, 1, None, 6)
    assert st == fills.EXPIRED and codes == [REACHED, NOT]


def test_a_short_is_mirrored_and_an_unfilled_plan_has_no_codes():
    mins = [FLAT, (100, 100, 98.5, 98.8), (98.8, 99, 96.9, 97.5), (97.5, 101.5, 97.5, 101), FLAT, FLAT]
    st, codes = reach(_m1(mins), -1, 99.0, 101.0, [97.0, 96.0], 0, 6, 1, None, 6)
    assert st == fills.SL and codes == [REACHED, NOT]
    st, codes = reach(_m1([FLAT] * 6), 1, 105.0, 99.0, [107.0], 0, 6, 1, None, 6)
    assert st == fills.UNFILLED and codes is None
