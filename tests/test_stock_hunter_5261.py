"""v5.261 — the exchange calendar knows the one-off closure of 2025-01-09, and Juneteenth only from 2022.

Witnessed on the box (manifest bf1d-20261207-225218-7c4f): 2025-01-09 was the 'hole' in 1,639 of 1,733 symbols
and SPY/QQQ have bars on 01-08 and 01-10 only. A day the whole market lacks is a closure, not a data hole."""
from datetime import date

from stockhunter.clock import SPECIAL_CLOSURES, is_trading_day, nyse_holidays, previous_trading_day, trading_days_back


def test_the_carter_day_of_mourning_is_a_closure():
    assert date(2025, 1, 9) in SPECIAL_CLOSURES and date(2025, 1, 9) in nyse_holidays(2025)
    assert not is_trading_day(date(2025, 1, 9))
    assert previous_trading_day(date(2025, 1, 10)) == date(2025, 1, 8)
    assert date(2025, 1, 9) not in trading_days_back(date(2025, 1, 15), 6)


def test_juneteenth_starts_in_2022_and_nothing_else_moved():
    assert is_trading_day(date(2021, 6, 18))                       # NYSE was open; the holiday began in 2022
    assert not is_trading_day(date(2022, 6, 20)) and not is_trading_day(date(2026, 6, 19))
    for y in (2022, 2023, 2024, 2026, 2027):                        # the special list touches only its own year
        assert not (nyse_holidays(y) & set(SPECIAL_CLOSURES))
    assert len(nyse_holidays(2026)) == 10 and len(nyse_holidays(2025)) == 11
