"""5.321 — where the price stands and what history did over a holding time, on INDEPENDENT windows only."""
import random

import pytest

from tests.ip_series import bar, series


def _walk(n=3000, seed=7):
    rnd, p, out = random.Random(seed), 100.0, []
    for _ in range(n):
        p *= 1 + rnd.gauss(0.0003, 0.03)
        out.append(p)
    return series(out)


def test_a_steady_rise_gives_equal_independent_windows_that_share_no_day():
    from investplan.history import grid

    bars = series([100 * 1.01 ** i for i in range(400)])
    g = grid(bars, 30)
    assert len(g) == 13 and g[0]["end_i"] == 399 and g[0]["start_i"] == 369
    assert all(w["ret"] == pytest.approx(1.01 ** 30 - 1) for w in g)
    assert all(a["start_i"] == b["end_i"] for a, b in zip(g, g[1:]))          # newest first; they only meet at a boundary bar
    assert all(w["fall"] == pytest.approx(1.01 * 0.99 - 1) for w in g)        # lowest LOW after the start bar / start close


def test_the_table_of_a_steady_rise():
    from investplan.history import table

    t = table(series([100 * 1.01 ** i for i in range(400)]), 30)
    a = t["all"]
    assert a["n"] == 13 and a["label"] == "LUCK" and a["share_up"] == 1.0
    assert a["median"] == pytest.approx(1.01 ** 30 - 1) and a["p10"] == pytest.approx(a["p90"])
    assert t["diff"]["verdict"] == "CANNOT SEPARATE" and t["hold_days"] == 30


def test_the_past_never_changes_when_later_bars_arrive():
    from investplan.history import grid, states

    bars = _walk(800)
    assert states(bars[:300]) == states(bars)[:300]
    for w in grid(bars[:300], 30):
        assert w["ret"] == pytest.approx(bars[w["end_i"]].close / bars[w["start_i"]].close - 1)
        assert w["end_i"] <= 299


def test_a_state_is_unknown_before_200_bars_and_the_table_says_why():
    from investplan.history import states, table

    bars = series([100.0 + i for i in range(150)])
    assert all(s is None for s in states(bars))
    t = table(bars, 30)
    assert t["state"] is None and any("200" in n for n in t["notes"])


def test_the_drawdown_bucket_and_the_side_of_the_200_day_average():
    from investplan.history import states

    up = states(series([100.0 + i for i in range(260)]))
    assert up[-1] == (0, True) and up[198] is None and up[199] is not None
    s = states(series([100.0] * 250 + [95.0, 80.0, 60.0, 40.0]))
    assert [x[0] for x in s[-4:]] == [0, 1, 2, 3] and all(x[1] is False for x in s[-4:])


def test_a_flat_series_divides_nothing_by_zero():
    from investplan.history import position, table

    bars = series([50.0] * 600)
    t = table(bars, 30)
    assert t["all"]["median"] == 0.0 and t["all"]["share_up"] == 0.0
    p = position(bars, 365.0)
    assert p["below_high_pct"] == 0.0 and p["vs_sma200_pct"] == 0.0 and p["vol_30d"] == 0.0


def test_a_holding_time_longer_than_the_history_is_zero_windows_and_luck():
    from investplan.history import table

    t = table(series([100.0 + i for i in range(400)]), 500)
    assert t["all"]["n"] == 0 and t["all"]["label"] == "LUCK" and t["all"]["median"] is None
    assert t["diff"]["verdict"] == "CANNOT SEPARATE"


def test_tiny_series_raise_nothing():
    from investplan.history import position, table

    for n in (0, 1, 2):
        bars = series([100.0] * n)
        assert table(bars, 30)["all"]["n"] == 0
        assert isinstance(position(bars, 365.0), dict)


def test_the_state_row_is_a_subset_and_the_interval_is_the_same_twice():
    from investplan.history import table

    bars = _walk()
    a, b = table(bars, 30), table(bars, 30)
    assert a["diff"] == b["diff"] and a["state"] is not None
    assert a["state"]["n"] <= a["all"]["n"] and a["all"]["n"] == 99
    assert a["diff"]["verdict"] in ("CANNOT SEPARATE", "DIFFERENT")
    if a["state"]["label"] == "LUCK":
        assert a["diff"]["verdict"] == "CANNOT SEPARATE"


def test_a_state_that_truly_differs_is_reported_as_different_and_never_as_an_edge():
    """Eight long stretches deep below the high in which price always creeps up, between flat stretches near
    the high: windows that begin deep and below the average rise; the rest do not."""
    from investplan.history import table

    closes = [100.0] * 210
    for _ in range(8):
        closes += [95.0] * 300 + [40.0 * 1.001 ** k for k in range(300)]
    t = table(series(closes), 30, today_state=(3, False))
    assert t["state"]["n"] >= 20 and t["state"]["median"] > t["all"]["median"]
    assert t["diff"]["verdict"] == "DIFFERENT" and t["diff"]["lo"] > 0
    assert "edge" not in str(t).lower()


def test_where_the_price_stands():
    from investplan.history import position

    bars = series([100.0] * 300 + [200.0] + [150.0])
    p = position(bars, 365.0)
    assert p["last_close"] == 150.0 and p["below_high_pct"] == pytest.approx(-25.0)
    assert p["range_pos"] == pytest.approx(100.0 * 301 / 302, abs=0.01)
    assert p["vs_sma200_pct"] is not None and p["vol_1y"] is not None


def test_the_words_for_a_state_read_as_a_sentence():
    from investplan.history import state_words

    assert state_words((3, False)) == "the close is more than 50 % under the highest stored close, and below the 200-day average"
    assert state_words((0, True)) == "the close is 0 to 10 % under the highest stored close, and at or above the 200-day average"
    assert "NOT KNOWN" in state_words(None)


def test_a_window_is_never_longer_than_the_holding_time():
    """The design, section 5.2: a window ends at the last closed bar at or before start + H days. On a weekday series the
    first build made windows of H to H + 2 days while the page said H (review of 1 Jan)."""
    from investplan.history import grid

    weekdays = [b for b in series([100.0 + i * 0.01 for i in range(900)]) if b.day.weekday() < 5]
    for hold in (5, 7, 30):
        g = grid(weekdays, hold)
        assert g and all(0 < (w["end_day"] - w["start_day"]).days <= hold for w in g), hold
        assert all(a["start_i"] >= b["end_i"] for a, b in zip(g, g[1:]))               # still independent, newest first
    daily = series([100.0 + i for i in range(100)])
    assert all((w["end_day"] - w["start_day"]).days == 7 for w in grid(daily, 7))       # a daily series: exactly H, as before


def test_the_worst_fall_is_looked_for_from_every_start_day_not_only_on_the_grid():
    """F4: a fall that straddles two grid windows is invisible to the grid. The sentence "if the worst fall came again" must
    use the worst fall of ANY stretch of H days: a maximum needs no independence."""
    from investplan.history import grid, table, worst_fall_any

    bars = series([100.0] * 300)
    crash = [bar(b.day, 100.0, low=100.0, high=100.0) for b in bars]
    for i in range(255, 285):                                                          # 30 days down, across the grid's border at 269
        crash[i] = bar(bars[i].day, 100.0 - (i - 254) * 1.5, low=100.0 - (i - 254) * 1.5 - 0.5)
    for i in range(285, 300):
        crash[i] = bar(bars[i].day, 100.0, low=100.0, high=100.0)
    on_grid = min(w["fall"] for w in grid(crash, 30))
    w = worst_fall_any(crash, 30)
    assert w["fall"] == pytest.approx(54.5 / 100.0 - 1) and w["start_day"] == bars[254].day and w["low_day"] == bars[284].day
    assert w["fall"] < on_grid - 0.05                                                  # the grid saw a smaller fall
    t = table(crash, 30)
    assert t["worst_any"] == w and t["all"]["worst_fall"] == pytest.approx(on_grid)
    assert worst_fall_any([], 30) is None and worst_fall_any(bars[:1], 30) is None
    assert worst_fall_any(series([100.0] * 10), 400)["fall"] == pytest.approx(-0.01)      # shorter than H: what there is
