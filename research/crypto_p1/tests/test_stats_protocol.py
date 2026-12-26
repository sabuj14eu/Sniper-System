import numpy as np
import pytest

from p1.stats import boot_mean_ci, boot_mean_ci_cluster, t_stat, verdict
from p1.study import baseline_levels, draw_baseline_bars, select_variant


def test_bootstrap_is_seeded_and_sane():
    rng = np.random.default_rng(0)
    x = rng.normal(0.3, 1.0, 400)
    a = boot_mean_ci(x, [1, 2, 3], 1000)
    b = boot_mean_ci(x, [1, 2, 3], 1000)
    assert a == b and a[1] < a[0] < a[2]
    assert a[0] == pytest.approx(float(x.mean()))
    se = x.std(ddof=1) / 20
    assert a[1] == pytest.approx(x.mean() - 1.96 * se, abs=0.03) and a[2] == pytest.approx(x.mean() + 1.96 * se, abs=0.03)
    assert boot_mean_ci([], 1) == (None, None, None) and boot_mean_ci([2.0], 1) == (2.0, None, None)


def test_cluster_bootstrap_is_wider_when_trades_inside_a_week_move_together():
    rng = np.random.default_rng(1)
    weeks = np.repeat(np.arange(50), 10)
    shock = np.repeat(rng.normal(0, 1, 50), 10)                # one shock per week shared by its 10 trades
    x = shock + rng.normal(0, 0.1, 500)
    iid = boot_mean_ci(x, [5], 1000)
    cl = boot_mean_ci_cluster(x, weeks, [5], 1000)
    assert cl[0] == pytest.approx(iid[0]) and (cl[2] - cl[1]) > 2 * (iid[2] - iid[1])
    assert boot_mean_ci_cluster(x, weeks, [5], 500) == boot_mean_ci_cluster(x, weeks, [5], 500)
    assert boot_mean_ci_cluster([1.0, 2.0], [7, 7], [5]) == (1.5, None, None)     # one cluster: no interval is claimed


def test_t_stat_hand():
    assert t_stat([1.0, 2.0, 3.0]) == pytest.approx(2.0 / (1.0 / np.sqrt(3)))
    assert t_stat([1.0]) is None and t_stat([2.0, 2.0]) is None


def test_verdict_rule():
    G = (0.30, 0.10, 0.50)
    assert verdict(19, G, (0.2, 0.1, 0.3), (0.1, 0.0, 0.2), (0.2, 0.1, 0.3))["verdict"] == "CANNOT SEPARATE"
    v = verdict(60, G, (0.2, 0.1, 0.3), (0.1, -0.05, 0.2), (0.2, 0.05, 0.3))
    assert v["verdict"] == "ROBUST (provisional)" and v["thin"] is True
    assert verdict(150, G, (0.2, 0.1, 0.3), (0.1, -0.05, 0.2), (0.2, 0.05, 0.3))["thin"] is False
    # every single condition is necessary
    assert verdict(150, G, (0.2, -0.01, 0.3), (0.1, 0, 0.2), (0.2, 0.05, 0.3))["verdict"] == "NOT ROBUST"      # net x1 lower bound <= 0
    assert verdict(150, G, (0.2, 0.1, 0.3), (-0.01, -0.1, 0.1), (0.2, 0.05, 0.3))["verdict"] == "NOT ROBUST"   # net at double cost <= 0
    assert verdict(150, G, (0.2, 0.1, 0.3), (0.1, 0, 0.2), (0.2, -0.01, 0.3))["verdict"] == "NOT ROBUST"       # does not beat the baseline
    # gross edge that the cost eats
    assert verdict(150, G, (-0.05, -0.2, 0.1), (-0.3, -0.5, -0.1), (0.2, 0.05, 0.3))["verdict"] == "NOT WORTH THE COST"
    assert verdict(150, (0.05, -0.1, 0.2), (-0.05, -0.2, 0.1), (-0.3, -0.5, -0.1), (0.0, -0.1, 0.1))["verdict"] == "NOT ROBUST"
    assert verdict(25, (None, None, None), (None, None, None), (None, None, None), (None, None, None))["verdict"] == "NOT ROBUST"


def test_selection_uses_train_t_only_and_falls_back_to_the_first_declared():
    T = lambda t, n: {"t_diff1": t, "n_matched": n, "net1": [9.9, 0, 0]}        # noqa: E731  raw return is never read
    assert select_variant([T(-1.0, 200), T(-0.2, 200), T(None, 0)])[0] == 0     # nothing positive
    assert select_variant([T(0.5, 200), T(2.1, 200), T(1.0, 200)])[0] == 1
    assert select_variant([T(0.5, 200), T(9.0, 19), T(0.4, 200)])[0] == 0       # n < 20 is luck: its t cannot select it
    assert select_variant([T(1.5, 200), T(1.5, 200)])[0] == 0                   # tie -> the earlier declared
    # a variant with a huge raw return and a lower t loses
    a = {"t_diff1": 1.0, "n_matched": 100, "net1": [5.0, 0, 0]}
    b = {"t_diff1": 2.0, "n_matched": 100, "net1": [0.1, 0, 0]}
    assert select_variant([a, b])[0] == 1


def test_baseline_levels_keep_distances_in_atr_units():
    # real: close 100, ATR 2; LIMIT buy 99 (0.5 ATR below the close), stop 96 (1.5 ATR below entry), TP1 101, TP2 104
    e, sl, t1, t2 = baseline_levels(99.0, 96.0, 101.0, 104.0, 100.0, 2.0, 50.0, 0.5)
    assert (e, sl, t1, t2) == (50.0 - 0.25, 49.75 - 0.75, 49.75 + 0.5, 49.75 + 1.25)
    # same ATR and close -> the same plan
    assert baseline_levels(99.0, 96.0, 101.0, 104.0, 100.0, 2.0, 100.0, 2.0) == (99.0, 96.0, 101.0, 104.0)


def test_baseline_draws_are_seeded_in_cell_and_never_the_trade_itself():
    cand = np.array([3, 8, 9, 20, 31, 44])
    a = draw_baseline_bars(np.random.default_rng([1, 2]), cand, 9, 2000)
    b = draw_baseline_bars(np.random.default_rng([1, 2]), cand, 9, 2000)
    assert np.array_equal(a, b)
    assert set(a.tolist()) == {3, 8, 20, 31, 44}              # every other bar of the cell, never bar 9
    c = draw_baseline_bars(np.random.default_rng([1, 2]), cand, 10, 2000)       # a bar that is not a candidate: nothing to exclude
    assert set(c.tolist()) == set(cand.tolist())
