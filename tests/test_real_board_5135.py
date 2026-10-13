"""v5.135 — every alarm on the admin boards is real, or it is not shown.

Four pages were pasted on 2026-10-13 with alarms that were the platform
arguing with the market (DXY's nightly pause read "slow"), with the
broker's clock (daily bars' weekends counted as gaps), with its own
migrations (a plain index left DEGRADED until a human pasted a CREATE),
with its own history (September's soak records counted as October's days)
and with its own rows (a login "with no writer" that Data Health showed
heartbeated two days ago). Each one is fixed here with the law it broke.
"""
from datetime import datetime, timedelta, timezone

from app.database import SessionLocal
from app.models.user import utcnow

UTC = timezone.utc


# ── helpers ────────────────────────────────────────────────────────────

def _bar(symbol, tf, ts, px=100.0):
    from app.models.trading import Candle

    return Candle(symbol=symbol, tf=tf, ts=ts, open=px, high=px + 1, low=px - 1, close=px, volume=1.0)


def _daily_series(symbol, weeks=3, stamp_hour=21, skip=()):
    """1d bars the way MT5 stamps them: the broker's midnight, which in UTC
    is the evening BEFORE — Monday's bar at Sunday 21:00, Friday's at
    Thursday 21:00. `skip` holds (week, weekday) pairs left out."""
    monday = datetime(2026, 9, 7, tzinfo=UTC)          # a Monday
    out = []
    for w in range(weeks):
        for wd in range(5):                             # Mon..Fri trading days
            if (w, wd) in skip:
                continue
            day = monday + timedelta(weeks=w, days=wd)
            out.append(_bar(symbol, "1d", day - timedelta(hours=24 - stamp_hour)))
    return out


# ── 1. a daily bar's weekend is a weekend ─────────────────────────────

def test_daily_bars_stamped_on_the_broker_midnight_have_no_weekend_gaps():
    from app.services.backtest import validate_candles

    rep = validate_candles(_daily_series("AUDUSD"), "1d", "AUDUSD")
    assert rep["gaps"] == 0 and rep["gaps_recent"] == 0, rep
    # and the same series stamped at 22:00 UTC (winter EET) is also clean
    rep = validate_candles(_daily_series("AUDUSD", stamp_hour=22), "1d", "AUDUSD")
    assert rep["gaps"] == 0, rep


def test_a_missing_friday_daily_bar_is_still_a_gap():
    from app.services.backtest import validate_candles

    rep = validate_candles(_daily_series("AUDUSD", skip={(1, 4)}), "1d", "AUDUSD")
    assert rep["gaps"] == 1, rep
    assert rep["largest_gaps"][0]["missing_bars"] >= 1
    # a missing MID-WEEK bar is a gap too — the weekend rule only excuses the weekend
    rep = validate_candles(_daily_series("AUDUSD", skip={(1, 2)}), "1d", "AUDUSD")
    assert rep["gaps"] == 1, rep


def test_crypto_has_no_weekend_so_a_three_day_hole_is_a_gap():
    from app.services.backtest import validate_candles

    start = datetime(2026, 9, 7, tzinfo=UTC)
    bars = [_bar("BTC", "1d", start + timedelta(days=i)) for i in range(14) if i not in (5, 6)]
    rep = validate_candles(bars, "1d", "BTC")
    assert rep["gaps"] == 1, rep


def test_intraday_weekend_rule_is_unchanged():
    """The v4-era Fri→Sun test still carries every intraday series."""
    from app.services.backtest import validate_candles

    fri = datetime(2026, 9, 11, 21, 45, tzinfo=UTC)
    sun = datetime(2026, 9, 13, 22, 0, tzinfo=UTC)
    bars = [_bar("EURUSD", "15m", fri - timedelta(minutes=15 * i)) for i in range(20)][::-1]
    bars += [_bar("EURUSD", "15m", sun + timedelta(minutes=15 * i)) for i in range(20)]
    rep = validate_candles(bars, "15m", "EURUSD")
    assert rep["gaps"] == 0, rep


# ── 2. the feed clock ─────────────────────────────────────────────────

def _week_with_break(now, days=28, break_hours=(21, 22, 23), weekend=True):
    """15m stamps for `days` days ending at `now`, missing the break hours
    every day and the whole weekend — a DXY-shaped week."""
    out = []
    t = (now - timedelta(days=days)).replace(minute=0, second=0, microsecond=0)
    while t <= now:
        if not (weekend and t.weekday() >= 5) and t.hour not in break_hours:
            out.append(t)
        t += timedelta(minutes=15)
    return out


def test_the_feed_clock_learns_a_daily_break_and_the_weekend_from_the_bars():
    from app.services.feed_clock import learn_from, open_minutes_between, slot_of

    now = datetime(2026, 10, 13, 20, 45, tzinfo=UTC)           # a Tuesday
    clock = learn_from(_week_with_break(now), now, "ZDXY")
    assert clock["valid"] and clock["source"] == "learned"
    assert slot_of(datetime(2026, 10, 13, 22, 0, tzinfo=UTC)) in clock["closed_slots"]   # the pause
    assert slot_of(datetime(2026, 10, 10, 12, 0, tzinfo=UTC)) in clock["closed_slots"]   # Saturday
    assert slot_of(datetime(2026, 10, 13, 15, 0, tzinfo=UTC)) in clock["open_slots"]
    # 20:45 → 22:35 crosses the 21:00 pause: only 15 open minutes have passed
    assert open_minutes_between(now, now + timedelta(minutes=110), clock["open_slots"]) == 15
    # Friday 20:45 → Monday 00:30 is 15 min (Fri) + 30 min (Mon) of open time
    fri = datetime(2026, 10, 9, 20, 45, tzinfo=UTC)
    mon = datetime(2026, 10, 12, 0, 30, tzinfo=UTC)
    assert open_minutes_between(fri, mon, clock["open_slots"]) == 45


def test_a_clock_is_believed_only_with_two_weeks_of_bars():
    from app.services.feed_clock import MIN_HISTORY_DAYS, learn_from

    now = datetime(2026, 10, 13, 20, 45, tzinfo=UTC)
    clock = learn_from(_week_with_break(now, days=5), now, "ZNEW")
    assert not clock["valid"] and clock["source"] == "calendar"
    assert str(MIN_HISTORY_DAYS) in clock["note"]
    assert clock["closed_slots"] == frozenset()


def test_a_dead_feed_learns_nothing_and_cannot_excuse_itself():
    """The feed_diag law: a symbol quiet for the whole lookback is judged on
    the calendar clock — silence never becomes 'nothing was due'."""
    from app.services.feed_clock import learn_from

    now = datetime(2026, 10, 13, 20, 45, tzinfo=UTC)
    old = [t for t in _week_with_break(now, days=60) if t < now - timedelta(days=40)]
    clock = learn_from(old, now, "ZDEAD")
    assert not clock["valid"] and clock["source"] == "calendar"


def test_open_age_on_the_database_reads_learned_breaks_and_dead_feeds_apart(client):
    from app.models.trading import Candle
    from app.services.engineering import CANDLE_DEAD_MIN, CANDLE_STALE_MIN, check_candle_freshness
    from app.services.feed_clock import forget, open_age_minutes

    now = utcnow()
    pause = ((now.hour - 1) % 24, now.hour % 24)          # the break lands on NOW, every day
    db = SessionLocal()
    try:
        for sym in ("ZDXY", "ZGONE", "ZYOUNG"):
            db.query(Candle).filter(Candle.symbol == sym).delete()
        stamps = _week_with_break(now, break_hours=pause, weekend=False)
        db.add_all(_bar("ZDXY", "15m", t) for t in stamps)                                   # in its pause now
        db.add_all(_bar("ZGONE", "15m", t) for t in stamps if t < now - timedelta(days=3))   # dead 3 days
        db.add_all(_bar("ZYOUNG", "15m", t) for t in stamps if t > now - timedelta(days=4))  # 4 days old
        db.commit()
        forget()
        age, clock = open_age_minutes(db, "ZDXY", max(stamps), now)
        assert clock == "learned" and age <= 15, (age, clock)
        age, clock = open_age_minutes(db, "ZGONE", max(t for t in stamps if t < now - timedelta(days=3)), now)
        assert clock == "learned" and age > CANDLE_DEAD_MIN, (age, clock)
        age, clock = open_age_minutes(db, "ZYOUNG", max(stamps), now)
        assert clock == "calendar", (age, clock)
        status, detail, specs = check_candle_freshness(db)
        blob = detail + " ".join(s["evidence"] for s in specs)
        assert "ZGONE" in blob and "feed clock" in blob
        assert "calendar clock" in detail          # ZYOUNG is among the named (list capped at 8)
        # the symbol inside its learned pause is neither slow nor dead
        assert "ZDXY" not in blob
        assert status in ("RED", "AMBER")          # ZGONE is dead: the board must say so
    finally:
        for sym in ("ZDXY", "ZGONE", "ZYOUNG"):
            db.query(Candle).filter(Candle.symbol == sym).delete()
        db.commit()
        db.close()
        forget()


# ── 3. the schema guard heals plain indexes, never unique ones ───────

def test_a_missing_plain_index_is_healed_at_startup_and_a_unique_one_is_not(client):
    from sqlalchemy import text

    from app.database import Base, engine
    from app.services.schema_guard import DEGRADED, MATCH, check_schema, heal_indexes

    geo = Base.metadata.tables["geo_events"]
    plain = next(i for i in geo.indexes if i.name == "ix_geo_events_source_tier")
    trades = Base.metadata.tables["trades"]
    uniq = next(i for i in trades.indexes if i.name == "uq_trade_ticket")
    assert not plain.unique and uniq.unique
    try:
        with engine.begin() as conn:
            conn.execute(text("DROP INDEX IF EXISTS ix_geo_events_source_tier"))
            conn.execute(text("DROP INDEX IF EXISTS uq_trade_ticket"))
        before = check_schema(engine)
        assert before["state"] == DEGRADED
        assert "geo_events.ix_geo_events_source_tier" in before["missing_indexes"]
        assert "trades.uq_trade_ticket" in before["missing_indexes"]
        healed = heal_indexes(engine, before)
        assert healed == ["geo_events.ix_geo_events_source_tier"]       # the unique one is a human's
        after = check_schema(engine)
        assert after["state"] == DEGRADED
        assert after["missing_indexes"] == ["trades.uq_trade_ticket"]
        assert any("CREATE UNIQUE INDEX" in d for d in after["ddl"])
    finally:
        with engine.begin() as conn:
            plain.create(conn, checkfirst=True)
            uniq.create(conn, checkfirst=True)
    assert check_schema(engine)["state"] == MATCH


def test_run_at_startup_reports_what_it_healed_and_readyz_carries_it(client):
    from types import SimpleNamespace

    from sqlalchemy import text

    from app.database import Base, engine
    from app.services.schema_guard import MATCH, run_at_startup

    plain = next(i for i in Base.metadata.tables["geo_events"].indexes
                 if i.name == "ix_geo_events_evidence_polarity")
    fake = SimpleNamespace(state=SimpleNamespace())
    try:
        with engine.begin() as conn:
            conn.execute(text("DROP INDEX IF EXISTS ix_geo_events_evidence_polarity"))
        res = run_at_startup(fake, engine)
        assert res["state"] == MATCH
        assert res["healed"] == ["geo_events.ix_geo_events_evidence_polarity"]
    finally:
        with engine.begin() as conn:
            plain.create(conn, checkfirst=True)
    r = client.get("/readyz")
    assert r.status_code == 200 and "healed" in r.json()


# ── 4. soak history counts days PER SOAK; the sweeper records daily ──

def test_soak_history_counts_only_the_running_soaks_days(client):
    from app.models.platform import SoakSnapshot
    from app.services.soak import history

    sept = datetime(2026, 9, 10, 15, 47, tzinfo=UTC)
    octo = datetime(2026, 10, 10, 21, 32, tzinfo=UTC)
    db = SessionLocal()
    made = []
    try:
        for start, day in ((sept, 2), (sept, 6), (sept, 7), (octo, 4)):
            r = SoakSnapshot(actor="test:5135", soak_state="RUNNING", soak_started_at=start,
                             soak_day=day, window_since=start, summary="", dims=[], identity={})
            db.add(r)
            made.append(r)
        db.commit()
        h = history(db, started_at=octo)
        assert h["days_covered"] == [4]
        assert h["n_this_soak"] == 1 and h["n_earlier"] >= 3
        h = history(db, started_at=sept)
        assert h["days_covered"] == [2, 6, 7]
        h = history(db, started_at=None)             # not started: nothing is "this soak"
        assert h["days_covered"] == [] and h["n_this_soak"] == 0
    finally:
        for r in made:
            db.delete(r)
        db.commit()
        db.close()


def test_the_sweeper_records_one_soak_snapshot_per_soak_day(client, admin_client):
    from app.models.platform import SoakSnapshot
    from app.services.soak import DAILY_ACTOR, maybe_record_daily, soak_window, start_soak

    from app.models.platform import SystemSetting

    db = SessionLocal()
    # whatever the soak clock said before this test, it says after: a
    # later test asserts on the start it makes itself
    before = {k: (db.query(SystemSetting).filter_by(key=k).first() or SystemSetting(key=k)).value
              for k in ("soak_started_at", "soak_started_by")}
    try:
        if soak_window(db)["state"] == "NOT_STARTED":
            start_soak(db, actor="admin:test5135")
            db.commit()
        w = soak_window(db)
        started = w["started_at"]
        # a day far from any hand record: day 5 of this soak
        day5 = started + timedelta(days=4, hours=1)
        db.query(SoakSnapshot).filter(SoakSnapshot.soak_day == 5).delete()
        db.commit()
        rec = maybe_record_daily(db, now=day5)
        assert rec and rec["snapshot_id"]
        row = db.get(SoakSnapshot, rec["snapshot_id"])
        assert row.actor == DAILY_ACTOR and row.soak_day == 5
        # the same day again: nothing is added
        assert maybe_record_daily(db, now=day5 + timedelta(hours=3)) is None
        # completion writes day 7 once
        db.query(SoakSnapshot).filter(SoakSnapshot.soak_day == 7).delete()
        db.commit()
        done = maybe_record_daily(db, now=started + timedelta(days=8))
        assert done and db.get(SoakSnapshot, done["snapshot_id"]).soak_day == 7
        assert maybe_record_daily(db, now=started + timedelta(days=9)) is None
        page = admin_client.get("/admin/soak-history").text
        assert "this soak" in page and DAILY_ACTOR in page
    finally:
        for k, v in before.items():
            row = db.query(SystemSetting).filter_by(key=k).first()
            if row is None:
                row = SystemSetting(key=k)
                db.add(row)
            row.value = v or ""
        db.commit()
        db.close()


def test_a_soak_not_started_records_nothing(client):
    from app.services.soak import maybe_record_daily, soak_window
    from app.models.platform import SystemSetting

    db = SessionLocal()
    try:
        row = db.query(SystemSetting).filter_by(key="soak_started_at").first()
        saved = row.value if row else None
        if row:
            row.value = ""
            db.commit()
        assert soak_window(db)["state"] == "NOT_STARTED"
        assert maybe_record_daily(db) is None
    finally:
        if row is not None:
            row.value = saved
            db.commit()
        db.close()


# ── 5. heartbeats name the terminal; the map reads its own rows ──────

def test_a_sick_heartbeat_names_the_login_it_belongs_to(client):
    from tests.test_engineering import _own_users

    from app.models.trading import MT5Account, VPSStatus
    from app.services.engineering import check_heartbeats

    with _own_users(1) as (db, uids):
        db.add(MT5Account(user_id=uids[0], broker="demo", server="d1", login="77001", status="active"))
        db.add(VPSStatus(user_id=uids[0], updated_at=utcnow(), ea_running=True, mt5_running=False))
        db.commit()
        status, detail, specs = check_heartbeats(db)
        assert status == "RED"
        assert f"user {uids[0]} (MT5 77001) MT5 NOT RUNNING" in detail


def test_the_covered_login_reads_writer_seen_when_its_rows_say_so(admin_client):
    from app.models.trading import MT5Account
    from app.routers.admin import REPORTER_COVERAGE

    login = next(iter(REPORTER_COVERAGE))
    db = SessionLocal()
    try:
        rows = db.query(MT5Account).filter_by(login=login).all()
        assert rows, "the seed registers the covered login"
        saved = [(r.id, r.last_heartbeat_at) for r in rows]
        for r in rows:
            r.last_heartbeat_at = None
        db.commit()
        page = admin_client.get("/admin/services").text
        assert "NOT EXPECTED" in page and "no own reporter" in page
        # a heartbeat from BEFORE the record's date is history it already knew
        rows[-1].last_heartbeat_at = datetime(2026, 8, 1, tzinfo=UTC)
        db.commit()
        page = admin_client.get("/admin/services").text
        assert "NOT EXPECTED" in page and "WRITER SEEN" not in page
        rows[-1].last_heartbeat_at = utcnow() - timedelta(days=2)
        db.commit()
        page = admin_client.get("/admin/services").text
        assert "WRITER SEEN" in page
        assert f"MT5 {login} (recorded as covered by" in page
        assert "not repeated" in page
        assert f"user {rows[-1].user_id}: heartbeat" in page
        if len(rows) > 1:
            assert f"registered {len(rows)}×" in page and "never heartbeated is the stale one" in page
    finally:
        for rid, hb in saved:
            db.get(MT5Account, rid).last_heartbeat_at = hb
        db.commit()
        db.close()
