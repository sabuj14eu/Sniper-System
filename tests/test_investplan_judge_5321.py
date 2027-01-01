"""5.321 — a saved plan is judged later on CLOSED daily bars: steps reached, proven wrong, due for review."""
from datetime import date, datetime, time, timedelta, timezone

import pytest

from tests.ip_series import bar

C = date(2026, 6, 1)
STEPS = [{"n": 1, "price": 100.0, "money": 100.0, "units": 1.0}, {"n": 2, "price": 90.0, "money": 90.0, "units": 1.0},
         {"n": 3, "price": 80.0, "money": 80.0, "units": 1.0}]


def _j(bars, fresh=True, due=False, made=None):
    """A plan made at 12:00 UTC on day C (so the bar of C is still forming when it is made), unless `made` says otherwise."""
    from investplan.judge import judge

    made = made or datetime.combine(C, time(12), tzinfo=timezone.utc)
    return judge(STEPS, 70.0, made, made.date(), due, bars, fresh)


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


def test_due_comes_from_the_clock_and_not_from_the_bars():
    """F6: with stale bars the review day still passes. DUE is told by the caller's clock."""
    assert _j([bar(_d(1), 101.0)], due=True)["state"] == "DUE"
    assert _j([], due=True, fresh=False)["state"] == "DUE"
    assert _j([bar(_d(1), 101.0), bar(_d(31), 110.0)], due=False)["state"] == "OPEN"
    assert _j([bar(_d(1), 101.0), bar(_d(31), 110.0)], due=True)["result"] == pytest.approx(10.0)


def test_stale_bars_never_read_open():
    """F6: a plan whose bars stopped coming is NOT KNOWN, not OPEN."""
    r = _j([bar(_d(1), 101.0)], fresh=False)
    assert r["stale_words"] == f"NOT KNOWN SINCE {_d(1)}" and r["state"] == "NOT KNOWN"
    assert _j([], fresh=False)["stale_words"] == f"NOT KNOWN SINCE {C}" and _j([], fresh=False)["state"] == "NOT KNOWN"
    assert _j([bar(_d(1), 101.0)])["stale_words"] == "" and _j([bar(_d(1), 101.0)])["state"] == "OPEN"
    wrong = _j([bar(_d(1), 60.0, low=55.0, high=99.0)], fresh=False)
    assert wrong["state"] == "PROVEN WRONG"                 # what the stored bars already proved stays proved


def test_a_bar_that_closed_before_the_plan_was_made_is_not_evidence_about_it():
    """F1: the plan is sized on the last stored close, which can be two days old. A bar that arrives later but CLOSED before
    the plan was made says nothing about the plan: no step reached by it, not proven wrong by it."""
    made = datetime.combine(_d(2), time(20), tzinfo=timezone.utc)                    # made on day 2 at 20:00 UTC
    before = bar(_d(1), 60.0, low=50.0, high=99.0)                                   # day 1: closed at day 2 00:00, before the plan
    r = _j([bar(C, 100.0), before], made=made)
    assert r["state"] == "OPEN" and r["steps_reached"] == 1 and r["proven_wrong_day"] is None and r["value"] is None and r["known_until"] is None


def test_the_bar_that_was_forming_when_the_plan_was_made_counts_by_its_close_only():
    """F1: its low may have come before the plan. Its close came after: that one price is known."""
    forming = bar(C, 95.0, low=75.0, high=101.0)                                     # low 75 (under steps 2 and 3): when? not known
    r = _j([forming])
    assert r["steps_reached"] == 1 and r["state"] == "OPEN" and r["marked_at"] == 95.0 and r["marked_day"] == C
    r = _j([bar(C, 88.0, low=75.0, high=101.0)])                                     # it CLOSED at 88: step 2 (90) was reachable after the plan
    assert r["steps_reached"] == 2
    r = _j([bar(C, 69.0, low=65.0, high=101.0)])                                     # it closed under the wrong-below price
    assert r["state"] == "PROVEN WRONG" and r["proven_wrong_day"] == C and r["steps_reached"] == 3
    full = _j([bar(C, 95.0, low=75.0, high=101.0), bar(_d(1), 95.0, low=85.0, high=96.0)])
    assert full["steps_reached"] == 2                                                # the next day is after the plan: its low counts


def test_the_mark_names_its_own_day():
    """F6: a plan proven wrong is marked at the close of THAT day, and the result says which day."""
    bars = [bar(_d(1), 92.0, low=89.0, high=99.0), bar(_d(5), 69.0, low=81.0, high=92.0), bar(_d(7), 120.0, low=60.0, high=125.0)]
    r = _j(bars)
    assert r["marked_at"] == 69.0 and r["marked_day"] == _d(5) and r["known_until"] == _d(7)
    assert _j([bar(_d(1), 98.0)])["marked_day"] == _d(1) and _j([])["marked_day"] is None
