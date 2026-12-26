import numpy as np

from p1.common import SEARCH_START, utc
from p1.regime import TREND, VOL, bar_labels, cell_name, daily_bars, daily_labels

from conftest import make_m1, random_walk_m1


def _m1_days(nd, seed=3):
    return random_walk_m1(nd * 1440, seed=seed, vol=0.001)


def test_labels_use_only_the_past():
    full = _m1_days(420)
    lab_full = daily_labels(daily_bars(full))
    cut = 400 * 1440
    part = make_m1(full.o[:cut], full.h[:cut], full.l[:cut], full.c[:cut])
    lab_part = daily_labels(daily_bars(part))
    for k in ("trend", "vol"):
        assert np.array_equal(lab_full[k][:400], lab_part[k])
    # changing the FUTURE (and even the current day) leaves the labels of day D unchanged
    D = 390
    mod = make_m1(full.o.copy(), full.h.copy(), full.l.copy(), full.c.copy())
    for a in (mod.o, mod.h, mod.l, mod.c):
        a[D * 1440:] *= 3.0
    lab_mod = daily_labels(daily_bars(mod))
    assert lab_mod["trend"][:D + 1].tolist() == lab_full["trend"][:D + 1].tolist()
    assert lab_mod["vol"][:D + 1].tolist() == lab_full["vol"][:D + 1].tolist()
    assert lab_mod["trend"][D + 1] == 0                      # the day AFTER sees the jump (UP)


def test_trend_thresholds_and_unknown_hand_case():
    nd = 40
    c = np.full(nd * 1440, 100.0)
    c[31 * 1440:] = 111.0                                    # day 31 closes at 111: +11 % against day 1
    c[35 * 1440:] = 89.0
    m1 = make_m1(c, c, c, c)
    lab = daily_labels(daily_bars(m1))
    t = [TREND[i] for i in lab["trend"]]
    assert t[:31] == ["UNKNOWN"] * 31                        # fewer than 31 completed days
    assert t[31] == "FLAT"                                   # day 31 itself is not yet known inside day 31
    assert t[32] == "UP" and t[35] == "UP" and t[36] == "DOWN"
    assert all(VOL[i] == "UNKNOWN" for i in lab["vol"])      # under a year of history: UNKNOWN, never guessed


def test_volatility_needs_365_days_then_compares_with_its_own_median():
    m1 = _m1_days(400, seed=5)
    d = daily_bars(m1)
    lab = daily_labels(d)
    first_known = int(np.argmax(lab["vol"] != 2))
    assert first_known == 365 + 13                           # 14 daily bars for the first ATR, then 365 values
    D = first_known + 5
    w = lab["atr_pct"][D - 365:D]
    assert (lab["vol"][D] == 0) == (lab["atr_pct"][D - 1] > np.median(w))


def test_weekday_weekend_and_cell_names():
    m1 = _m1_days(8)
    t = np.array([utc(2020, 9, 4, 23, 0), utc(2020, 9, 5, 0, 0), utc(2020, 9, 6, 23, 59), utc(2020, 9, 7, 0, 0)])   # Fri, Sat, Sun, Mon
    lab = bar_labels(m1, t)
    assert lab["wk"].tolist() == [0, 1, 1, 0]
    assert cell_name(int(lab["cell"][1])) == "UNKNOWN/UNKNOWN/WEEKEND"
    assert cell_name((0 * 3 + 1) * 2 + 0) == "UP/LOW/WEEKDAY"
