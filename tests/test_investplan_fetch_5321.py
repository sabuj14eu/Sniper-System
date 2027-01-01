"""5.321 — the full-daily-history tool for crypto: a dry run by default, insert-only, and it says what was stored."""
from datetime import datetime, timedelta, timezone

UTC = timezone.utc
NOW = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)          # the candle of 10 Dec is still forming
START = datetime(2026, 12, 1, tzinfo=UTC)


class FakeProvider:
    name = "binance"

    def __init__(self, fail: set[str] | None = None):
        self.fail = fail or set()
        self.calls = 0

    def klines(self, symbol, tf, start=None, end=None, limit=1000):
        from cryptohunter.provider.base import Candle, ProviderError

        self.calls += 1
        if symbol in self.fail:
            raise ProviderError("HTTP", "HTTP 503 from the exchange", "/api/v3/klines", 503)
        out, d = [], START
        while d <= NOW:                                   # 1 Dec .. 10 Dec: ten candles, the last one forming
            if (start is None or d >= start) and (end is None or d <= end):
                px = 100.0 + (d - START).days
                out.append(Candle(symbol=symbol, tf="1d", open_time=d, close_time=d + timedelta(days=1), open=px, high=px + 1, low=px - 1, close=px,
                                  volume=5.0, quote_volume=5.0 * px))
            d += timedelta(days=1)
        return out[:limit]


def _db():
    from app.database import SessionLocal

    return SessionLocal()


def _wipe(db):
    from cryptohunter.models import ChCandle, ChCoverage

    db.query(ChCandle).filter(ChCandle.symbol.like("IPTF%")).delete(synchronize_session=False)
    db.query(ChCoverage).filter(ChCoverage.symbol.like("IPTF%")).delete(synchronize_session=False)
    db.commit()


def _count(db, sym):
    from cryptohunter.models import ChCandle

    return db.query(ChCandle).filter(ChCandle.symbol == sym, ChCandle.tf == "1d").count()


def test_a_dry_run_writes_nothing_and_says_what_it_would_add(client):
    from scripts.investplan_fetch_daily import run

    db = _db()
    _wipe(db)
    rep = run(db, FakeProvider(), ["IPTFAUSDT"], NOW, write=False, start=START)
    r = rep["symbols"]["IPTFAUSDT"]
    assert rep["write"] is False and r["served_closed"] == 9 and r["stored_before"] == 0 and r["would_add"] == 9 and r["forming_dropped"] == 1
    assert r["first_day"] == "2026-12-01" and r["last_day"] == "2026-12-09" and "inserted" not in r
    assert _count(db, "IPTFAUSDT") == 0
    db.close()


def test_a_write_adds_only_the_missing_days_and_never_touches_a_stored_candle(client):
    from cryptohunter.models import ChCandle
    from scripts.investplan_fetch_daily import run

    db = _db()
    _wipe(db)
    d = START + timedelta(days=3)
    db.add(ChCandle(symbol="IPTFAUSDT", tf="1d", open_time=d, close_time=d + timedelta(days=1), open=1.0, high=2.0, low=0.5, close=1.5, volume=1.0,
                    quote_volume=1.5, source="binance"))
    db.commit()
    rep = run(db, FakeProvider(), ["IPTFAUSDT"], NOW, write=True, start=START)
    r = rep["symbols"]["IPTFAUSDT"]
    assert r["stored_before"] == 1 and r["would_add"] == 8 and r["inserted"] == 8 and r["stored_after"] == 9 and r["matches"] is True
    kept = db.query(ChCandle).filter(ChCandle.symbol == "IPTFAUSDT", ChCandle.open_time == d).one()
    assert kept.close == 1.5 and kept.open == 1.0                       # the candle that was there is as it was
    assert _count(db, "IPTFAUSDT") == 9                                 # the forming day of 10 Dec was never stored
    again = run(db, FakeProvider(), ["IPTFAUSDT"], NOW, write=True, start=START)["symbols"]["IPTFAUSDT"]
    assert again["would_add"] == 0 and again["inserted"] == 0 and again["stored_after"] == 9 and again["matches"] is True
    db.close()


def test_one_failing_asset_is_reported_and_the_others_still_run(client):
    from scripts.investplan_fetch_daily import run

    db = _db()
    _wipe(db)
    rep = run(db, FakeProvider(fail={"IPTFBUSDT"}), ["IPTFBUSDT", "IPTFCUSDT"], NOW, write=True, start=START)
    assert "503" in rep["symbols"]["IPTFBUSDT"]["failed"] and rep["symbols"]["IPTFCUSDT"]["inserted"] == 9
    assert _count(db, "IPTFBUSDT") == 0 and rep["ok"] is False
    _wipe(db)
    db.close()


def test_the_command_line_is_a_dry_run_unless_write_is_given(client, capsys, monkeypatch):
    import scripts.investplan_fetch_daily as tool

    db = _db()
    _wipe(db)
    monkeypatch.setattr(tool, "_provider", lambda: FakeProvider())
    monkeypatch.setattr(tool, "_now", lambda: NOW)
    assert tool.main(["--symbols", "iptfausdt", "--from", "2026-12-01"]) == 0
    out = capsys.readouterr().out
    assert out.strip().splitlines()[-1] == "DRY RUN — nothing written" and "would add 9" in out
    assert _count(db, "IPTFAUSDT") == 0
    assert tool.main(["--symbols", "IPTFAUSDT", "--from", "2026-12-01", "--write"]) == 0
    out = capsys.readouterr().out
    assert "inserted 9" in out and "stored now 9" in out and "DRY RUN" not in out
    assert tool.main(["--symbols", "bad symbol!"]) == 2
    _wipe(db)
    db.close()
