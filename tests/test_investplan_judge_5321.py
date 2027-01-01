"""5.321 — a saved plan is judged later on CLOSED daily bars: steps reached, proven wrong, due for review."""
from datetime import date, timedelta

import pytest

from tests.ip_series import bar

C = date(2026, 6, 1)
STEPS = [{"n": 1, "price": 100.0, "money": 100.0, "units": 1.0}, {"n": 2, "price": 90.0, "money": 90.0, "units": 1.0},
         {"n": 3, "price": 80.0, "money": 80.0, "units": 1.0}]


def _j(bars, fresh=True, review=C + timedelta(days=30)):
    from investplan.judge import judge

    return judge(STEPS, 70.0, C, review, bars, fresh)


def _d(n):
    return C + timedelta(days=n)


def test_no_bar_since_the_plan_was_made():
    r = _j([])
    assert r["state"] == "OPEN" and r["steps_reached"] == 1 and r["steps_total"] == 3
    assert r["paid"] == 100.0 and r["value"] is None and r["result"] is None and r["known_until"] is None


def test_a_low_that_touches_step_two_reaches_it():
    r = _j([bar(_d(1), 98.0, low=95.0), bar(_d(2), 92.0, low=89.5, high=99.0)])
    assert r["steps_reached"] == 2 and r["paid"] == 190.0 and r["units"] == 2.0
    assert r["value"] == pytest.approx(184.0) and r["result"] == pytest.approx(-6.0) and r["result_pct"] == pytest.approx(-6.0 / 190.0 * 100)
    assert r["state"] == "OPEN" and r["known_until"] == _d(2)


def test_a_close_below_the_wrong_price_proves_the_plan_wrong_and_later_steps_do_not_count():
    bars = [bar(_d(1), 92.0, low=89.0, high=99.0), bar(_d(5), 69.0, low=81.0, high=92.0), bar(_d(7), 75.0, low=60.0, high=80.0)]
    r = _j(bars)
    assert r["state"] == "PROVEN WRONG" and r["proven_wrong_day"] == _d(5)
    assert r["steps_reached"] == 2                       # step 3 (80) was first touched on day 7, after the plan was already wrong
    assert r["value"] == pytest.approx(2 * 69.0) and r["result"] == pytest.approx(138.0 - 190.0)


def test_a_low_below_the_wrong_price_is_not_a_close_below_it():
    r = _j([bar(_d(1), 85.0, low=65.0, high=99.0)])
    assert r["state"] == "OPEN" and r["steps_reached"] == 3


def test_past_the_review_day_the_plan_is_due():
    r = _j([bar(_d(1), 101.0), bar(_d(31), 110.0)])
    assert r["state"] == "DUE" and r["result"] == pytest.approx(10.0)


def test_stale_bars_say_not_known_since_and_never_look_fine():
    r = _j([bar(_d(1), 101.0)], fresh=False)
    assert r["stale_words"] == f"NOT KNOWN SINCE {_d(1)}" and r["state"] == "OPEN"
    assert _j([], fresh=False)["stale_words"] == f"NOT KNOWN SINCE {C}"
    assert _j([bar(_d(1), 101.0)])["stale_words"] == ""


def test_bars_on_or_before_the_day_of_creation_are_ignored():
    r = _j([bar(C - timedelta(days=1), 50.0, low=40.0, high=60.0), bar(C, 60.0, low=50.0, high=70.0)])
    assert r["state"] == "OPEN" and r["steps_reached"] == 1 and r["known_until"] is None
