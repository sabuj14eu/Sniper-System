"""5.269 — a daily bar is dated by the last UTC day it traded in, not by the day it opened.

Found on the box on 9 Dec 2026, on the first live answer of the Stress Monitor: the six volatility readings said
`as_of 2026-12-07 age_d 2` at 11:24 UTC on 9 Dec. The newest daily bar was stamped `2026-12-07 22:00+00` — the
broker's day opens at 22:00 UTC — and had closed at 22:00 UTC on 8 Dec: the reading was 13 hours old and was shown
as two days old. One word (`as_of`) carried two facts: the FRED readings' date is the day the value is OF, the
candle readings' date was the day the bar OPENED. It erred to the stale side only; the fix moves a label and the
age counted from it, never a value, a percentile or a word.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from app.services import stress_monitor as SM

U = timezone.utc
IND = {"key": "T_VOL", "name": "test", "candles": "ASOFTEST", "calc": "return_vol", "side": "high",
       "unit": "% per day", "fresh_days": 6, "added": True}


class TestTheRule:
    def test_a_bar_opened_at_22_utc_is_dated_the_next_day(self):
        assert SM._session_day(datetime(2026, 12, 7, 22, 0, tzinfo=U)) == date(2026, 12, 8)

    def test_a_summer_bar_opened_at_21_utc_is_dated_the_next_day(self):
        assert SM._session_day(datetime(2026, 7, 6, 21, 0, tzinfo=U)) == date(2026, 7, 7)

    def test_a_bar_opened_at_midnight_utc_keeps_its_date(self):
        assert SM._session_day(datetime(2026, 12, 8, 0, 0, tzinfo=U)) == date(2026, 12, 8)

    def test_the_week_opens_on_sunday_evening_and_is_dated_monday(self):
        assert SM._session_day(datetime(2026, 12, 6, 22, 0, tzinfo=U)).isoweekday() == 1

    def test_friday_s_bar_is_dated_friday(self):
        assert SM._session_day(datetime(2026, 12, 3, 22, 0, tzinfo=U)).isoweekday() == 5


@pytest.fixture()
def bars(client):
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    db.query(Candle).filter(Candle.symbol == "ASOFTEST").delete(synchronize_session=False)
    db.commit()

    def put(n, last_open: datetime, source="mt5:test"):
        c = 100.0
        for i in range(n):
            c *= 1.001 if i % 2 else 0.999
            ts = last_open - timedelta(days=n - 1 - i)
            db.add(Candle(symbol="ASOFTEST", tf="1d", ts=ts, open=c, high=c, low=c, close=c, volume=1, source=source))
        db.commit()

    yield db, put
    db.rollback()
    db.query(Candle).filter(Candle.symbol == "ASOFTEST").delete(synchronize_session=False)
    db.commit()
    db.close()


class TestWhatTheBoxShowed:
    """The paste of 9 Dec 2026, 11:24 UTC: newest daily bar `2026-12-07 22:00+00`."""

    NOW = datetime(2026, 12, 9, 11, 24, tzinfo=U)

    def test_the_reading_is_as_of_8_dec_and_one_day_old(self, bars):
        db, put = bars
        put(400, datetime(2026, 12, 7, 22, 0, tzinfo=U))
        ind = SM._indicator(db, IND, self.NOW, {})
        assert ind["state"] == "MEASURED"
        assert ind["as_of"] == "2026-12-08" and ind["age_days"] == 1          # it said 2026-12-07 and 2

    def test_the_value_the_percentile_and_the_count_do_not_move(self, bars, monkeypatch):
        db, put = bars
        put(400, datetime(2026, 12, 7, 22, 0, tzinfo=U))
        after = SM._indicator(db, IND, self.NOW, {})
        monkeypatch.setattr(SM, "_session_day", lambda ts: ts.date())          # the rule of 5.268
        before = SM._indicator(db, IND, self.NOW, {})
        assert before["as_of"] == "2026-12-07" and before["age_days"] == 2      # what the box printed
        for k in ("value", "pct", "n", "word", "state"):
            assert after[k] == before[k], k

    def test_the_bar_still_forming_is_still_not_read(self, bars):
        db, put = bars
        put(400, datetime(2026, 12, 8, 22, 0, tzinfo=U))                        # the newest opened 8 Dec 22:00: forming
        ind = SM._indicator(db, IND, self.NOW, {})
        assert ind["as_of"] == "2026-12-08" and ind["detail"]["forming_bars"] == 1

    def test_stale_is_counted_from_the_day_the_bar_closed(self, bars):
        db, put = bars
        put(400, datetime(2026, 12, 1, 22, 0, tzinfo=U))                        # closed 2 Dec 22:00; 7 days before NOW
        ind = SM._indicator(db, IND, self.NOW, {})
        assert ind["as_of"] == "2026-12-02" and ind["age_days"] == 7 and ind["state"] == "STALE"
        put(1, datetime(2026, 12, 2, 22, 0, tzinfo=U))                          # one more day: dated 3 Dec, 6 days old
        ind = SM._indicator(db, IND, self.NOW, {})
        assert ind["as_of"] == "2026-12-03" and ind["age_days"] == 6 and ind["state"] == "MEASURED"

    def test_a_feed_stamped_at_midnight_is_not_moved(self, bars):
        db, put = bars
        put(400, datetime(2026, 12, 8, 0, 0, tzinfo=U))                         # 8 Dec 00:00 → closed 9 Dec 00:00
        ind = SM._indicator(db, IND, self.NOW, {})
        assert ind["as_of"] == "2026-12-08" and ind["age_days"] == 1


def test_the_fred_readings_are_not_touched():
    """Only the candle path dates a bar; a stored observation keeps the date its source gave it."""
    import inspect

    assert "_session_day" in inspect.getsource(SM._daily_closes)
    assert "_session_day" not in inspect.getsource(SM._history)
