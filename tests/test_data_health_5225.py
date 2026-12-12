"""v5.225 — /admin/data answered 504: the dataset table is a snapshot, its clock is read live.

Why this file exists. On 2026-11-24 Shyam reported `https://app.signalmesh.dev/admin/data — 504 Gateway Time-out`.
The page had been "23 s, unprofiled" since 10 Oct; the candle table then gained nine instruments and several
back-fills. Every request scanned the whole table three times and loaded the newest 5,000 bars of each of ~250
datasets as ORM objects. Measured before the change on a local PostgreSQL with 4.1 million bars in 238 datasets:
18.5 s a view; after: 0.2 s for the first view (it says COMPUTING), 4.4 s for the scan in the background, then
0.1–0.8 s a view.

What must stay true: the integrity numbers are the SAME validator's numbers (never a second, softer check); the
schedule columns are read NOW and never from the snapshot; the page says how old the scan is, and says COMPUTING or
FAILED rather than a blank.
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import event

from app.database import SessionLocal, engine
from app.models.trading import Candle
from app.services import data_health
from app.services.backtest import validate_candles

SYM = "DHTEST"


def _seed(n=400, tf="15m", symbol=SYM, hole_at=None, source="mt5-reporter-1"):
    db = SessionLocal()
    db.query(Candle).filter_by(symbol=symbol, tf=tf).delete()
    start = (datetime.now(timezone.utc) - timedelta(minutes=15 * (n + 40))).replace(second=0, microsecond=0)
    start -= timedelta(minutes=start.minute % 15)
    if hole_at:
        # v5.255 — THIS TEST'S OWN CLOCK. The hole sat 30 hours before the wall clock, so on a Sunday it was
        # Saturday morning, where the validator (rightly) counts no gap while the market is shut: the same commit
        # was green in CI on Thu 3 Dec and red on Sun 6 Dec. The series is moved back by whole days until the
        # hole lies inside Tuesday-Thursday UTC. Same bars, same hour of day; only the weekday is pinned.
        while not all((start + timedelta(minutes=15 * i)).weekday() in (1, 2, 3) for i in (hole_at, hole_at + 29)):
            start -= timedelta(days=1)
    k = 0
    for i in range(n + (30 if hole_at else 0)):
        if hole_at and hole_at <= i < hole_at + 30:
            continue
        ts = start + timedelta(minutes=15 * i)
        db.add(Candle(symbol=symbol, tf=tf, ts=ts, open=100 + k % 7, high=103 + k % 7, low=99 + k % 7,
                      close=101 + k % 7, volume=5, source=source if k % 50 else "mt5-reporter-2"))
        k += 1
    db.commit()
    db.close()


def _clean(symbol=SYM):
    db = SessionLocal()
    db.query(Candle).filter_by(symbol=symbol).delete()
    db.commit()
    db.close()


def test_the_snapshot_holds_the_same_validators_numbers_as_the_orm_read(client):
    _seed(400, hole_at=320)
    try:
        db = SessionLocal()
        snap = data_health.compute(db)
        row = next(s for s in snap["series"] if s["symbol"] == SYM and s["tf"] == "15m")
        orm = db.query(Candle).filter_by(symbol=SYM, tf="15m").order_by(Candle.ts.asc()).all()
        want = validate_candles(orm, "15m", SYM)                    # what the page computed until 5.224
        got = row["integrity"]
        for key in ("count", "duplicates", "invalid_ohlc", "gaps", "gaps_recent", "out_of_order", "abnormal",
                    "start", "end", "status", "issues", "largest_gaps"):
            assert got[key] == want[key], key
        assert got["gaps"] >= 1 and row["count"] == len(orm) == 400 and got["scanned"] == 400
        assert got["sources"] == ["mt5-reporter-1", "mt5-reporter-2"]
        assert got["ready"] == "GAPS - LIMITED" and "gaps inside the recent 1000 bars" in got["ready_why"]
        assert snap["datasets"] == len(snap["series"]) and snap["rows"] >= 400 and snap["rule"] == "data-health-v2"
        assert data_health.S.one_shape(snap) == data_health.S.one_shape(data_health.S.one_shape(snap))   # JSON-safe
        db.close()
    finally:
        _clean()


def test_the_verdict_words_and_thresholds_did_not_move():
    from app.services.backtest import MIN_CANDLES

    v = data_health._verdict
    assert v({"gaps": 0}, MIN_CANDLES - 1)["ready"] == "NOT READY"
    assert v({"gaps": 0, "duplicates": 2, "issues": ["2 duplicate timestamps"]}, 5000) == {
        "ready": "NOT READY", "ready_color": "red", "ready_why": "2 duplicate timestamps"}
    assert v({"gaps": 3, "gaps_recent": 1}, 5000)["ready"] == "GAPS - LIMITED"
    assert v({"gaps": 0, "gaps_recent": 0}, max(MIN_CANDLES, 500))["ready"] == "LIMITED"
    assert v({"gaps": 4, "gaps_recent": 0}, 5000)["ready"] == "READY" and "historical gaps" in v({"gaps": 4, "gaps_recent": 0}, 5000)["ready_why"]
    assert v({"gaps": 0, "gaps_recent": 0}, 5000) == {"ready": "READY", "ready_color": "green", "ready_why": "clean, sufficient sample"}


def test_the_live_half_is_one_indexed_lookup_per_dataset_and_judges_now(client):
    """No pass over the table on a request: the statements the live half sends are counted."""
    _seed(300)
    try:
        db = SessionLocal()
        series = [s for s in data_health.compute(db)["series"] if s["symbol"] == SYM]
        seen = []

        def spy(conn, cursor, statement, parameters, context, executemany):
            seen.append(" ".join(statement.split()).lower())

        event.listen(engine, "before_cursor_execute", spy)
        try:
            now = datetime.now(timezone.utc)
            feeds = data_health.live_rows(db, series, now)
        finally:
            event.remove(engine, "before_cursor_execute", spy)
        candle_sql = [s for s in seen if "from candles" in s]
        maxes = [s for s in candle_sql if "max(candles.ts)" in s]
        assert len(maxes) == len(series) == 1 and all("candles.symbol = ?" in s and "candles.tf = ?" in s for s in maxes)
        assert not any("distinct" in s or "count(" in s for s in candle_sql)       # no table pass, no per-dataset count
        f = feeds[0]
        assert f["symbol"] == SYM and f["count"] == 300 and f["integrity"] is series[0]["integrity"]
        assert f["age"] is not None and f["sched"] in ("ON SCHEDULE", "DELAYED", "STALE") and f["sched_why"]

        # the schedule verdict is NOW's, not the scan's: the same snapshot row, read a day later, is no longer on schedule
        later = data_health.live_rows(db, series, now + timedelta(days=9))[0]
        assert later["age"] >= f["age"] + 9 * 1440 - 1 and later["sched"] == "STALE"
        # a dataset the scan named that has since been emptied says NO DATA, it does not vanish
        db.query(Candle).filter_by(symbol=SYM).delete()
        db.commit()
        gone = data_health.live_rows(db, series, now)[0]
        assert gone["age"] is None and gone["sched"] == "NO DATA"
        db.close()
    finally:
        _clean()


def test_the_page_says_how_old_the_scan_is_and_never_blanks(client, admin_client, monkeypatch):
    _seed(250)
    try:
        page = admin_client.get("/admin/data")
        assert page.status_code == 200 and SYM in page.text
        assert "Schedule columns: live, read on this request" in page.text and "scanned 0 min ago over" in page.text

        # no snapshot anywhere yet (the first view after a deploy): COMPUTING, the live cards still drawn
        monkeypatch.setattr(data_health.SNAP, "cached", lambda db, max_age_s=None: None)
        monkeypatch.setattr(data_health.SNAP, "status", lambda: {"state": "COMPUTING", "error": ""})
        page = admin_client.get("/admin/data")
        assert page.status_code == 200 and "COMPUTING for the first time" in page.text and "Server clock" in page.text
        assert "The table appears when the scan above has finished" in page.text and SYM not in page.text
        svc = admin_client.get("/admin/services")
        assert svc.status_code == 200 and "NOT CHECKED on this view" in svc.text      # said, not silently skipped

        # the scan threw: FAILED with its error, never COMPUTING forever
        monkeypatch.setattr(data_health.SNAP, "status", lambda: {"state": "FAILED", "error": "OperationalError: boom", "failed_ago_s": 12})
        page = admin_client.get("/admin/data")
        assert page.status_code == 200 and "scan FAILED" in page.text and "OperationalError: boom" in page.text

        # an old snapshot is served with its age while a new scan runs
        old = {**data_health.S.one_shape(data_health.compute(SessionLocal())), "snap_as_of": 0, "snap_age_s": 5400, "snap_state": "RECOMPUTING"}
        monkeypatch.setattr(data_health.SNAP, "cached", lambda db, max_age_s=None: old)
        page = admin_client.get("/admin/data")
        assert "scanned 90 min ago" in page.text and "a new scan is running now" in page.text and SYM in page.text
    finally:
        _clean()


def test_the_scan_is_not_run_by_the_sweeper_and_the_service_map_reads_it(client, admin_client):
    assert data_health.SNAP.warm_in_sweep is False and data_health.S.get("data-health") is data_health.SNAP
    _seed(250)
    try:
        svc = admin_client.get("/admin/services")
        assert svc.status_code == 200 and "NOT CHECKED on this view" not in svc.text
        assert "carry candles from multiple sources" in svc.text and "mt5-reporter-2" in svc.text
    finally:
        _clean()


def test_the_page_handlers_no_longer_scan_the_table_themselves():
    """The two passes lived in the route functions. They may not come back there."""
    import inspect

    from app.routers import admin

    for fn in (admin.data_health, admin.service_map):
        src = inspect.getsource(fn)
        assert ".distinct()" not in src and "func.distinct" not in src and "func.count()" not in src, fn.__name__
    assert not hasattr(admin, "_feed_integrity") and not hasattr(admin, "_INTEGRITY_CACHE")
