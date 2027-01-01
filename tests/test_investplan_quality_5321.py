"""5.321 — the data-quality gate decides first: GOOD / THIN / NOT USABLE, the worst single check."""
from datetime import timedelta

from tests.ip_series import bar, calendar, now_after, series


def _g(bars, market="CRYPTO", hours=1.0, **kw):
    from investplan.quality import grade

    now = now_after(bars, hours) if bars else None
    if "expected_days" not in kw and market != "MT5" and bars:
        kw["expected_days"] = calendar(bars)
    return grade(bars, market, now, **kw)


def _check(res, key):
    return next(c for c in res["checks"] if c["key"] == key)


def test_three_clean_years_of_fresh_liquid_bars_are_good():
    res = _g(series([100.0] * 1200))
    assert res["grade"] == "GOOD" and res["stop"] is False
    assert {c["key"] for c in res["checks"]} == {"last_bar", "history", "gaps", "bad_bars", "liquidity", "jump"}


def test_between_one_and_three_years_is_thin():
    res = _g(series([100.0] * 500))
    assert res["grade"] == "THIN" and _check(res, "history")["grade"] == "THIN" and res["stop"] is False


def test_under_one_year_is_not_usable():
    res = _g(series([100.0] * 200))
    assert res["grade"] == "NOT USABLE" and res["stop"] is True and _check(res, "history")["grade"] == "NOT USABLE"


def test_a_stale_crypto_bar_is_not_usable_never_fine():
    res = _g(series([100.0] * 1200), hours=60)
    assert res["grade"] == "NOT USABLE" and _check(res, "last_bar")["grade"] == "NOT USABLE"
    assert _g(series([100.0] * 1200), hours=47)["grade"] == "GOOD"


def test_a_stock_bar_one_session_behind_is_good_two_is_not():
    bars = series([100.0] * 1200)
    assert _g(bars, "STOCK", sessions_behind=0)["grade"] == "GOOD"
    assert _g(bars, "STOCK", sessions_behind=1)["grade"] == "GOOD"
    res = _g(bars, "STOCK", sessions_behind=2)
    assert res["grade"] == "NOT USABLE" and _check(res, "last_bar")["grade"] == "NOT USABLE"
    assert _check(_g(bars, "STOCK", sessions_behind=None), "last_bar")["grade"] == "NOT USABLE"


def test_a_stock_bar_whose_meaning_is_not_witnessed_caps_the_grade_at_thin():
    res = _g(series([100.0] * 1200), "STOCK", sessions_behind=0, not_witnessed=True)
    assert res["grade"] == "THIN" and "NOT WITNESSED" in _check(res, "last_bar")["note"]


def test_one_missing_day_in_the_newest_400_is_thin():
    res = _g(series([100.0] * 1200, skip={1100}), expected_days=calendar(series([100.0] * 1200)))
    assert res["grade"] == "THIN" and _check(res, "gaps")["grade"] == "THIN"


def test_more_than_five_percent_missing_is_not_usable():
    full = series([100.0] * 1200)
    res = _g(series([100.0] * 1200, skip=set(range(100, 200))), expected_days=calendar(full))
    assert _check(res, "gaps")["grade"] == "NOT USABLE"


def test_a_bar_with_high_below_low_is_not_usable():
    bars = series([100.0] * 1200)
    bars[600] = bar(bars[600].day, 100.0, low=101.0, high=99.0)
    res = _g(bars)
    assert res["grade"] == "NOT USABLE" and _check(res, "bad_bars")["grade"] == "NOT USABLE"


def test_a_one_day_halving_stops_a_stock_and_names_the_day_but_not_binance_crypto():
    closes = [100.0] * 600 + [50.0] * 600
    bars = series(closes)
    res = _g(bars, "STOCK", sessions_behind=0)
    j = _check(res, "jump")
    assert res["grade"] == "NOT USABLE" and j["grade"] == "NOT USABLE" and str(bars[600].day) in j["note"]
    assert _check(_g(bars, "CRYPTO"), "jump")["grade"] == "GOOD"
    assert _check(_g(bars, "MT5"), "jump")["grade"] == "NOT USABLE"


def test_money_below_the_floor_or_not_measured_is_not_usable_for_crypto():
    assert _check(_g(series([100.0] * 1200, money=1e6)), "liquidity")["grade"] == "NOT USABLE"
    assert _check(_g(series([100.0] * 1200, money=None)), "liquidity")["grade"] == "NOT USABLE"
    assert _check(_g(series([100.0] * 1200, money=6e7)), "liquidity")["grade"] == "THIN"
    assert _check(_g(series([100.0] * 1200, money=6e8)), "liquidity")["grade"] == "GOOD"


def test_mt5_liquidity_is_not_measured_and_neither_lowers_nor_passes():
    res = _g(series([100.0] * 1200, money=None), "MT5")
    liq = _check(res, "liquidity")
    assert liq["grade"] == "NOT MEASURED" and res["grade"] == "GOOD" and "tick volume" in liq["note"]


def test_mt5_weekends_and_one_holiday_are_not_gaps_and_two_missing_weekdays_are():
    closes = [100.0] * 1700
    weekdays = [b for b in series(closes) if b.day.weekday() < 5]
    assert _check(_g(weekdays, "MT5", hours=1), "gaps")["grade"] == "GOOD"
    one = [b for i, b in enumerate(weekdays) if i != len(weekdays) - 500]                # one weekday missing, long ago: a holiday
    assert _check(_g(one, "MT5", hours=1), "gaps")["value"] == 0
    holed = [b for b in weekdays if not (weekdays[-50].day <= b.day <= weekdays[-44].day)]
    c = _check(_g(holed, "MT5"), "gaps")
    assert c["grade"] == "THIN" and c["value"] == 7                                    # seven weekdays missing, counted as seven


def test_mt5_bars_on_mondays_and_fridays_only_are_not_good():
    """F3 (review of 1 Jan): Tuesday, Wednesday and Thursday missing every week passed the old rule (no 5-day hole) as GOOD."""
    mon_fri = [b for b in series([100.0] * 1900) if b.day.weekday() in (0, 4)]
    c = _check(_g(mon_fri, "MT5", hours=1), "gaps")
    assert c["grade"] == "NOT USABLE" and c["value"] > 700
    assert _g(mon_fri, "MT5", hours=1)["grade"] == "NOT USABLE" and _g(mon_fri, "MT5", hours=1)["stop"] is True


def test_two_bars_on_one_day_are_not_usable():
    """F2: a series that mixes two feeds has two bars on a day; every average and window would be wrong."""
    bars = series([100.0] * 1200)
    doubled = sorted(bars + [bars[-10]], key=lambda b: b.day)
    c = _check(_g(doubled, "CRYPTO"), "bad_bars")
    assert c["grade"] == "NOT USABLE" and "two bars on one day" in c["note"]


def test_mt5_bar_is_fresh_over_a_weekend_and_stale_after_100_hours():
    bars = series([100.0] * 1200, money=None)
    assert _check(_g(bars, "MT5", hours=72), "last_bar")["grade"] == "GOOD"
    assert _check(_g(bars, "MT5", hours=101), "last_bar")["grade"] == "NOT USABLE"


def test_no_bars_is_not_usable_and_raises_nothing():
    from datetime import datetime, timezone

    from investplan.quality import grade

    res = grade([], "CRYPTO", datetime(2027, 1, 1, tzinfo=timezone.utc))
    assert res["grade"] == "NOT USABLE" and res["stop"] is True and res["checks"]


def test_every_check_prints_its_value_and_its_limit():
    res = _g(series([100.0] * 1200))
    assert all(c["label"] and c["limit"] and c["note"] is not None and "value" in c for c in res["checks"])
