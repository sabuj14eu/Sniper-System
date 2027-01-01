"""5.321 — the plan is arithmetic on the user's own numbers: every figure here is checked against a hand sum."""
import math

import pytest

from tests.ip_series import series


def _b(**kw):
    from investplan.plan import build

    base = dict(last_close=100.0, amount=1000.0, loss_pct=5.0, steps=1, wrong_below=80.0, cost_pct=0.25)
    base.update(kw)
    return build(**base)


def test_one_step_is_sized_so_the_loss_at_the_wrong_price_is_the_loss_accepted():
    p = _b()
    s = p["steps"][0]
    assert s["price"] == 100.0 and s["units"] == pytest.approx(2.5) and s["money"] == pytest.approx(250.0)
    assert p["used"] == pytest.approx(250.0) and p["kept"] == pytest.approx(750.0)
    assert p["loss_target"] == pytest.approx(50.0) and p["loss_at_wrong"] == pytest.approx(50.0) and p["loss_pct_of_amount"] == pytest.approx(5.0)
    assert p["cost"] == pytest.approx(0.625)            # 250 × 0.25 %, on top of the loss, not inside it


def test_the_plan_never_uses_more_than_the_amount_and_prints_the_smaller_loss():
    p = _b(wrong_below=99.0)
    assert p["used"] == pytest.approx(1000.0) and p["kept"] == pytest.approx(0.0)
    assert p["loss_at_wrong"] == pytest.approx(10.0) and p["loss_pct_of_amount"] == pytest.approx(1.0) and p["capped"] is True


def test_three_steps_are_evenly_spaced_and_stop_above_the_wrong_price():
    p = _b(steps=3, wrong_below=70.0)
    assert [s["price"] for s in p["steps"]] == pytest.approx([100.0, 86.5, 73.0])
    assert p["steps"][0]["money"] == pytest.approx(p["steps"][1]["money"]) == pytest.approx(p["steps"][2]["money"])
    assert sum(s["units"] * (s["price"] - 70.0) for s in p["steps"]) == pytest.approx(50.0, abs=1e-6)
    assert sum(s["share_pct"] for s in p["steps"]) == pytest.approx(100.0 * p["used"] / 1000.0)
    assert p["used"] + p["kept"] == pytest.approx(1000.0) and p["capped"] is False


def test_cost_not_known_is_none_never_zero():
    assert _b(cost_pct=None)["cost"] is None


def test_the_worst_past_fall_repeated_is_priced_on_the_steps_it_would_reach():
    p = _b(steps=3, wrong_below=70.0, worst_fall=-0.20)      # price would go to 80: steps at 100 and 86.5 fill, 73 does not
    u1, u2 = p["steps"][0]["units"], p["steps"][1]["units"]
    assert p["worst_fall_loss"] == pytest.approx(u1 * 20.0 + u2 * 6.5)
    assert p["worst_fall_times"] == pytest.approx(p["worst_fall_loss"] / 50.0)
    assert _b(worst_fall=None)["worst_fall_loss"] is None


@pytest.mark.parametrize("kw", [dict(amount=0), dict(amount=-5), dict(loss_pct=0.4), dict(loss_pct=51), dict(steps=0), dict(steps=6),
                                dict(wrong_below=100.0), dict(wrong_below=120.0), dict(wrong_below=0), dict(wrong_below=-1),
                                dict(amount=math.nan), dict(wrong_below=math.inf), dict(last_close=0), dict(steps=2.5)])
def test_numbers_that_cannot_make_a_plan_are_refused_with_a_sentence(kw):
    from investplan.plan import PlanError

    with pytest.raises(PlanError) as e:
        _b(**kw)
    assert len(str(e.value)) > 10


def test_the_wrong_below_choices_are_all_below_the_last_close_and_say_their_method():
    from investplan.plan import wrong_below_choices

    closes = [200.0 - i * 0.3 for i in range(300)] + [110.0 + i * 0.2 for i in range(300)]     # a V: down to 110, back up to 170
    ch = wrong_below_choices(series(closes), 30)
    assert ch and all(0 < c["price"] < closes[-1] and c["method"] for c in ch)
    assert [c["price"] for c in ch] == sorted({c["price"] for c in ch}, reverse=True)
    assert any("lowest" in c["method"] for c in ch)


def test_no_choices_from_no_bars():
    from investplan.plan import wrong_below_choices

    assert wrong_below_choices([], 30) == []


def test_older_weekly_pivot_lows_under_the_price_are_offered_even_when_the_newest_pivots_are_above_it():
    """A long rise with dips, then a fall under the newest dips: the pivots offered are the newest ones BELOW the price."""
    from investplan.plan import wrong_below_choices

    closes = []
    for k in range(12):                                   # twelve 35-day waves, each higher than the one before
        base = 100.0 + 20.0 * k
        closes += [base + 10.0] * 14 + [base, base - 1, base - 2, base - 3, base - 2, base - 1, base] + [base + 10.0] * 14     # a V: one lowest bar, wherever the blocks fall
    closes += [150.0] * 10                                # now under the dips of the last eight waves, above the first three
    ch = wrong_below_choices(series(closes), 30)
    pivots = [c for c in ch if "7-bar block" in c["method"]]
    assert pivots and all(c["price"] < 150.0 for c in pivots) and len(pivots) <= 4
