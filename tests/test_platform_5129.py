"""v5.129 — the candle push is ONE read and only the needed writes; the
race recovery survives; page_timing can profile one page.
"""
import time as _time


def _bars(base, n, **kw):
    return [{"ts": base + i * 900, "o": 1.0, "h": 2.0, "l": 0.5, "c": 1.5, "v": 10, **kw} for i in range(n)]


def test_a_batch_is_one_read_and_an_identical_repush_writes_nothing(client):
    from sqlalchemy import event

    from app.database import SessionLocal, engine
    from app.models.trading import Candle
    from app.routers import webhooks as wh

    base = int(_time.time()) // 900 * 900 - 900 * 600
    stmts: list[str] = []

    def _spy(conn, cursor, statement, parameters, context, executemany):
        stmts.append(statement.split()[0].upper())

    event.listen(engine, "before_cursor_execute", _spy)
    db = SessionLocal()
    try:
        rep = wh.upsert_candles_report(db, "BATCH29", "15m", _bars(base, 400), source="reporter")
        db.commit()
        assert rep["stored"] == 400 and rep["received"] == 400
        selects = stmts.count("SELECT")
        assert selects <= 2, f"a 400-bar batch must be ONE read, not one per bar (saw {selects} SELECTs)"
        assert db.query(Candle).filter_by(symbol="BATCH29", tf="15m").count() == 400
        # the live cycle re-sends the same closed bars every minute: present with these values, no UPDATE
        stmts.clear()
        rep = wh.upsert_candles_report(db, "BATCH29", "15m", _bars(base, 400), source="reporter")
        db.commit()
        assert rep["stored"] == 400 and stmts.count("UPDATE") == 0 and stmts.count("INSERT") == 0
        # one changed close: exactly that row is written
        stmts.clear()
        bars = _bars(base, 400)
        bars[7]["c"] = 1.75
        rep = wh.upsert_candles_report(db, "BATCH29", "15m", bars, source="reporter")
        db.commit()
        assert rep["stored"] == 400 and stmts.count("UPDATE") == 1
        row = db.query(Candle).filter_by(symbol="BATCH29", tf="15m").order_by(Candle.ts.asc()).all()[7]
        assert row.close == 1.75
        # the report's rejections are unchanged: future, forming, malformed, each counted
        now = int(_time.time())
        rep = wh.upsert_candles_report(db, "BATCH29", "15m", [
            {"ts": now + 3600, "o": 1, "h": 2, "l": 0.5, "c": 1},            # future -> clock bug
            {"ts": now // 900 * 900, "o": 1, "h": 2, "l": 0.5, "c": 1},      # forming
            {"ts": "garbage", "o": 1, "h": 2, "l": 0.5, "c": 1},             # malformed
        ])
        assert (rep["stored"], rep["rejected_future"], rep["rejected_forming"], rep["rejected_malformed"]) == (0, 1, 1, 1)
    finally:
        event.remove(engine, "before_cursor_execute", _spy)
        db.query(Candle).filter_by(symbol="BATCH29").delete(synchronize_session=False)
        db.commit()
        db.close()


def test_losing_the_batch_insert_race_recovers_row_by_row(client, monkeypatch):
    """The 2026-08-21 race on the batch path: the one read misses a bar a
    concurrent writer inserted after it; the bulk insert loses; the batch
    survives and the loser's values land on the winner's row."""
    from app.database import SessionLocal
    from app.models.trading import Candle
    from app.routers import webhooks as wh

    base = int(_time.time()) // 900 * 900 - 900 * 700
    bars = _bars(base, 5)
    db = SessionLocal()
    try:
        wh.upsert_candles_report(db, "RACE29", "15m", [dict(bars[2], c=9.9)], source="winner")
        db.commit()
        real = wh._find_candles

        def blind_read(dbs, symbol, tf, ts_list):
            out = real(dbs, symbol, tf, ts_list)
            out.pop(wh._ts_key(bars[2]["ts"] and __import__("datetime").datetime.fromtimestamp(bars[2]["ts"], tz=__import__("datetime").timezone.utc)), None)
            return out                           # the read happened before the winner's insert

        monkeypatch.setattr(wh, "_find_candles", blind_read)
        rep = wh.upsert_candles_report(db, "RACE29", "15m", bars, source="backfill")
        db.commit()
        assert rep["stored"] == 5, "the batch must survive the lost race"
        rows = db.query(Candle).filter_by(symbol="RACE29", tf="15m").order_by(Candle.ts.asc()).all()
        assert len(rows) == 5 and rows[2].close == 1.5 and rows[2].source == "backfill"
    finally:
        db.query(Candle).filter_by(symbol="RACE29").delete(synchronize_session=False)
        db.commit()
        db.close()


def test_page_timing_can_profile_one_page(client, capsys):
    from scripts.page_timing import main

    assert main(["--profile", "/soak", "--top", "10"]) == 0
    out = capsys.readouterr().out
    assert "/soak -> 200" in out and "hottest repository functions" in out and "read it top-down" in out
