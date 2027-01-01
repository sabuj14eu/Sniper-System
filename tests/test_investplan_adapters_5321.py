"""5.321 — the only place the Investment Plan reads tables: stored CLOSED daily bars of three sources."""
from datetime import date, datetime, timedelta, timezone

UTC = timezone.utc


def _db():
    from app.database import SessionLocal

    return SessionLocal()


def _wipe(db):
    from app.models.trading import Candle
    from cryptohunter.models import ChCandle
    from stockhunter.models import ShBar

    db.query(ChCandle).filter(ChCandle.symbol.like("IPT%")).delete(synchronize_session=False)
    db.query(ShBar).filter(ShBar.symbol.like("IPT%")).delete(synchronize_session=False)
    db.query(Candle).filter(Candle.symbol.like("IPT%")).delete(synchronize_session=False)
    db.commit()


def _ch(db, symbol, day, close, qv=9e8):
    from cryptohunter.models import ChCandle

    o = datetime(day.year, day.month, day.day, tzinfo=UTC)
    db.add(ChCandle(symbol=symbol, tf="1d", open_time=o, close_time=o + timedelta(days=1) - timedelta(milliseconds=1), open=close, high=close * 1.01,
                    low=close * 0.99, close=close, volume=10.0, quote_volume=qv, source="binance"))


def _sh(db, symbol, day, close, volume=1_000_000.0):
    from stockhunter.models import ShBar

    db.add(ShBar(symbol=symbol, tf="1d", ts=datetime(day.year, day.month, day.day, 5, 0, tzinfo=UTC), open=close, high=close * 1.01, low=close * 0.99,
                 close=close, volume=volume, source="alpaca"))


def test_the_two_tables_exist(client):
    from sqlalchemy import inspect

    from app.database import engine

    names = set(inspect(engine).get_table_names())
    assert {"ip_plans", "ip_plan_revisions"} <= names


def test_crypto_bars_come_back_closed_only_with_their_money(client):
    from investplan.adapters import load

    db = _db()
    _wipe(db)
    for i in range(5):
        _ch(db, "IPTAUSDT", date(2026, 12, 1) + timedelta(days=i), 100.0 + i)
    db.commit()
    now = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)                 # the bar of 5 Dec is still forming
    s = load(db, "CRYPTO", "IPTAUSDT", now)
    assert [b.day for b in s.bars] == [date(2026, 12, 1) + timedelta(days=i) for i in range(4)]
    assert s.bars[-1].close == 103.0 and s.bars[-1].money == 9e8 and s.source == "binance" and s.market == "CRYPTO"
    assert s.expected_days[0] == date(2026, 12, 1) and s.expected_days[-1] == date(2026, 12, 4) and s.hist_bars == s.bars
    assert s.periods_per_year == 365.0 and s.not_witnessed is False
    db.close()


def test_an_unknown_asset_is_an_empty_series_not_an_error(client):
    from investplan.adapters import load

    db = _db()
    for m in ("CRYPTO", "STOCK", "MT5"):
        s = load(db, m, "IPTNOPE", datetime(2026, 12, 5, tzinfo=UTC))
        assert s.bars == [] and s.hist_bars == []
    assert load(db, "NONSENSE", "IPTNOPE", datetime(2026, 12, 5, tzinfo=UTC)).bars == []
    db.close()


def test_stock_bars_are_dated_by_the_new_york_session_and_counted_against_the_calendar(client):
    from investplan.adapters import load

    db = _db()
    _wipe(db)
    for d in (date(2026, 11, 16), date(2026, 11, 17), date(2026, 11, 18), date(2026, 11, 19), date(2026, 11, 20)):   # Monday to Friday
        _sh(db, "IPTS", d, 50.0)
    db.commit()
    sat = load(db, "STOCK", "IPTS", datetime(2026, 11, 21, 15, 0, tzinfo=UTC))
    assert sat.bars[-1].day == date(2026, 11, 20) and sat.sessions_behind == 0                 # Saturday: Friday IS the last completed session
    assert sat.bars[-1].money == 50.0 * 1_000_000.0 and sat.periods_per_year == 252.0
    assert date(2026, 11, 21) not in sat.expected_days and len(sat.expected_days) == 5
    mon_evening = load(db, "STOCK", "IPTS", datetime(2026, 11, 23, 23, 0, tzinfo=UTC))       # Monday's session closed; its bar is stored tomorrow
    assert mon_evening.sessions_behind == 1
    wed = load(db, "STOCK", "IPTS", datetime(2026, 11, 25, 23, 0, tzinfo=UTC))
    assert wed.sessions_behind == 3
    fri_midday = load(db, "STOCK", "IPTS", datetime(2026, 11, 20, 17, 0, tzinfo=UTC))        # Friday's session is still open: its bar is not read
    assert fri_midday.bars[-1].day == date(2026, 11, 19) and fri_midday.sessions_behind == 0
    db.close()


def test_stock_history_stops_at_the_cap_and_a_later_last_bar_is_not_witnessed(client):
    from investplan.adapters import load

    db = _db()
    _wipe(db)
    for d in (date(2026, 12, 2), date(2026, 12, 3), date(2026, 12, 4), date(2026, 12, 7), date(2026, 12, 8)):
        _sh(db, "IPTW", d, 20.0)
    db.commit()
    s = load(db, "STOCK", "IPTW", datetime(2026, 12, 9, 12, 0, tzinfo=UTC))
    assert s.bars[-1].day == date(2026, 12, 8) and s.not_witnessed is True
    assert s.hist_bars[-1].day == date(2026, 12, 4) and len(s.hist_bars) == 3
    assert any("2026-12-04" in n for n in s.notes)
    early = load(db, "STOCK", "IPTW", datetime(2026, 12, 5, 12, 0, tzinfo=UTC))
    assert early.not_witnessed is False
    db.close()


def test_an_mt5_bar_is_dated_by_the_brokers_day(client):
    from app.models.trading import Candle
    from investplan.adapters import load

    db = _db()
    _wipe(db)
    # The broker's Monday 2026-11-23 begins Sunday 17:00 New York = 22:00 UTC (US winter time: the server is UTC+2).
    db.add(Candle(symbol="IPTMT", tf="1d", ts=datetime(2026, 11, 22, 22, 0, tzinfo=UTC), open=10, high=11, low=9, close=10.5, volume=123, source="mt5:icmarkets"))
    db.add(Candle(symbol="IPTMT", tf="1d", ts=datetime(2026, 11, 23, 22, 0, tzinfo=UTC), open=10.5, high=11, low=10, close=10.8, volume=99, source="mt5:icmarkets"))
    db.add(Candle(symbol="IPTMT", tf="1h", ts=datetime(2026, 11, 23, 22, 0, tzinfo=UTC), open=1, high=1, low=1, close=1, volume=1, source="mt5:icmarkets"))
    db.commit()
    s = load(db, "MT5", "IPTMT", datetime(2026, 11, 24, 12, 0, tzinfo=UTC))       # the second bar closes at 22:00 UTC: still forming
    assert [b.day for b in s.bars] == [date(2026, 11, 23)] and s.bars[0].money is None and s.expected_days is None
    assert s.source == "mt5:icmarkets" and s.periods_per_year == 252.0
    assert [b.day for b in load(db, "MT5", "IPTMT", datetime(2026, 11, 24, 22, 0, tzinfo=UTC)).bars] == [date(2026, 11, 23), date(2026, 11, 24)]
    db.close()


def test_the_choices_list_only_assets_that_have_daily_bars(client):
    from investplan.adapters import choices

    db = _db()
    _wipe(db)
    _ch(db, "IPTAUSDT", date(2026, 12, 1), 1.0)
    _sh(db, "IPTS", date(2026, 11, 16), 1.0)
    db.commit()
    assert "IPTAUSDT" in choices(db, "CRYPTO") and "IPTS" in choices(db, "STOCK") and "IPTAUSDT" not in choices(db, "STOCK")
    assert choices(db, "NONSENSE") == []
    _wipe(db)
    db.close()


def test_the_metatrader_reader_takes_the_brokers_rows_only_and_one_feed_only(client):
    """F2 (review of 1 Jan): the `candles` table also holds daily rows that are not the broker's (a Treasury yield series,
    a TradingView feed). Read as "MT5" they made 2 bars a day, graded GOOD, and a "200-day" average of 100 days."""
    from app.models.trading import Candle
    from investplan.adapters import choices, load

    db = _db()
    _wipe(db)
    for i in range(6):
        ts = datetime(2026, 11, 15 + i, 22, 0, tzinfo=UTC)
        db.add(Candle(symbol="IPTMIX", tf="1d", ts=ts, open=10, high=11, low=9, close=10.0 + i, volume=1, source="mt5:52834417"))
        db.add(Candle(symbol="IPTMIX", tf="1d", ts=ts + timedelta(hours=2), open=50, high=51, low=49, close=50.0, volume=1, source="tradingview"))
    for i in range(3):                                                                  # an OLDER broker feed of the same symbol
        db.add(Candle(symbol="IPTMIX", tf="1d", ts=datetime(2026, 11, 1 + i, 22, 0, tzinfo=UTC), open=7, high=8, low=6, close=7.0, volume=1, source="mt5:52901228"))
    db.add(Candle(symbol="IPTYLD", tf="1d", ts=datetime(2026, 11, 20, 0, 0, tzinfo=UTC), open=4, high=4, low=4, close=4.0, volume=0, source="us-treasury-par-yield-v1"))
    db.commit()
    s = load(db, "MT5", "IPTMIX", datetime(2026, 11, 25, 12, 0, tzinfo=UTC))
    assert s.source == "mt5:52834417" and [b.close for b in s.bars] == [10.0, 11.0, 12.0, 13.0, 14.0, 15.0]
    assert len({b.day for b in s.bars}) == len(s.bars) == 6
    assert any("9 daily rows of this symbol from other feeds are not read" in n for n in s.notes), s.notes
    assert load(db, "MT5", "IPTYLD", datetime(2026, 11, 25, 12, 0, tzinfo=UTC)).bars == []      # not the broker's: nothing to plan on
    listed = choices(db, "MT5")
    assert "IPTMIX" in listed and "IPTYLD" not in listed
    _wipe(db)
    db.close()


def test_the_markets_day_at_a_moment():
    """F1: which bars opened after a plan was made is a question about the MARKET's day, not the UTC day."""
    from investplan.adapters import market_day

    late = datetime(2027, 1, 5, 2, 0, tzinfo=UTC)                   # 02:00 UTC = 21:00 New York the evening before
    assert market_day("CRYPTO", late) == date(2027, 1, 5)
    assert market_day("STOCK", late) == date(2027, 1, 4)
    assert market_day("MT5", datetime(2027, 1, 5, 21, 0, tzinfo=UTC)) == date(2027, 1, 5)     # the broker is UTC+2 in the US winter
    assert market_day("MT5", datetime(2027, 1, 5, 22, 30, tzinfo=UTC)) == date(2027, 1, 6)
    assert market_day("CRYPTO", datetime(2027, 1, 5, 2, 0)) == date(2027, 1, 5)               # a naive time from SQLite is UTC
