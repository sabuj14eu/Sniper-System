"""lane-resolve-v2 -- the resolver BESIDE the frozen one (docs/FIVE_CHECKS_2026-12-02.md, 3+4, findings 1 and 4).

The first test was committed FAILING, before the ruleset existed: the hand case of the five checks must not
read TP1 when one bar's open/high/low/close is all there is to say which came first."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

T0 = datetime(2026, 6, 1, tzinfo=timezone.utc)


def _bar(i, o, h, l, c, step=900):
    return SimpleNamespace(ts=T0 + timedelta(seconds=step * i), open=o, high=h, low=l, close=c)


def test_the_hand_case_is_not_a_take_profit_under_v2():
    # BUY entry 100, SL 99, TP 103; one bar O 103.5 H 104 L 100 C 100.2. The frozen rule says TP1 +3.0R.
    from app.services.collector import resolve_detailed
    from app.services.resolve_v2 import resolve_v2

    bars = [_bar(0, 103.5, 104.0, 100.0, 100.2)]
    frozen = resolve_detailed("BUY", 100.0, 99.0, 103.0, bars)
    assert (frozen["outcome"], frozen["r"]) == ("TP1", 3.0)          # v1 is unchanged and still says so
    got = resolve_v2("BUY", 100.0, 99.0, 103.0, bars)
    assert got["outcome"] != "TP1"
    assert (got["outcome"], got["r"]) == ("TIMEOUT", 0.2)            # filled; marked at the last close
    assert got["fill_bar"] == "CONSERVATIVE_NO_1M"


# ---------------------------------------------------------------- the pure rule

def _random_series(rng, n=40):
    out, price = [], 100.0
    for i in range(n):
        o = price
        c = o + rng.uniform(-1.5, 1.5)
        out.append(_bar(i, o, max(o, c) + rng.uniform(0, 1.2), min(o, c) - rng.uniform(0, 1.2), c))
        price = c
    return out


def test_v2_is_v1_whenever_v1_did_not_take_profit_on_the_fill_bar():
    """Property, random series. The oracle is the FROZEN function itself, twice: once on the series as it is,
    and once with the fill bar's favourable extreme clipped under the target (the fill bar may not take
    profit; nothing else about it changes). No v2 helper is used to decide which case a series is."""
    import random

    from app.services.collector import resolve_detailed
    from app.services.resolve_v2 import CONSERVATIVE_NO_1M, NO_TP_CONFLICT, resolve_v2

    rng = random.Random(20261202)
    conflicts = same = 0
    seen = set()
    for _ in range(4000):
        bars = _random_series(rng)
        buy = rng.random() < 0.5
        direction = "BUY" if buy else "SELL"
        entry = 100.0 + rng.uniform(-3, 3)
        risk, reward = rng.uniform(0.3, 2.5), rng.uniform(0.3, 4.0)
        sl = entry - risk if buy else entry + risk
        tp = entry + reward if buy else entry - reward
        v1 = resolve_detailed(direction, entry, sl, tp, bars)
        v2 = resolve_v2(direction, entry, sl, tp, bars)
        assert (v2["v1"], v2["v1_r"]) == (v1["outcome"], v1["r"])        # the row carries v1 on the same candles
        fill = next((i for i, b in enumerate(bars) if (b.low <= entry if buy else b.high >= entry)), None)
        on_fill_bar = (fill is not None and v1["outcome"] == "TP1"
                       and resolve_detailed(direction, entry, sl, tp, bars[:fill + 1])["outcome"] == "TP1")
        seen.add(v2["outcome"])
        if not on_fill_bar:
            same += 1
            assert (v2["outcome"], v2["r"]) == (v1["outcome"], v1["r"])
            assert v2["fill_bar"] == (None if fill is None else NO_TP_CONFLICT)
            assert v2["time_to_fill_min"] == v1["time_to_fill_min"]
            continue
        conflicts += 1
        clipped = list(bars)
        b = bars[fill]
        clipped[fill] = (SimpleNamespace(ts=b.ts, open=b.open, high=min(b.high, tp - 1e-9), low=b.low, close=b.close)
                         if buy else
                         SimpleNamespace(ts=b.ts, open=b.open, high=b.high, low=max(b.low, tp + 1e-9), close=b.close))
        want = resolve_detailed(direction, entry, sl, tp, clipped)
        assert (v2["outcome"], v2["r"]) == (want["outcome"], want["r"])
        assert v2["fill_bar"] == CONSERVATIVE_NO_1M
    assert conflicts > 50 and same > 1000                                # both branches were really entered
    assert seen == {"TP1", "SL", "TIMEOUT", "NO-FILL"}


def _m(i, o, h, l, c):
    return _bar(i, o, h, l, c, step=60)


def test_the_four_answers_of_the_1m_candles_inside_the_fill_bar():
    from app.services import resolve_v2 as V

    # the 15m fill bar reaches the target (104 >= 103) and not the stop; the next bar goes nowhere
    bars = [_bar(0, 101.0, 104.0, 99.9, 100.3), _bar(1, 100.3, 100.6, 100.1, 100.4)]
    asked = []

    def of(minutes):
        def minutes_of(bar):
            asked.append(bar.ts)
            return minutes
        return minutes_of

    # 1. the fall first, then the rise: the target came AFTER the fill -> a true take-profit, on the fill bar
    got = V.resolve_v2("BUY", 100, 99, 103, bars, of([_m(0, 101, 101, 99.9, 100.4), _m(1, 100.4, 104, 100.3, 103.1)]))
    assert (got["outcome"], got["r"], got["fill_bar"], got["minutes_seen"]) == ("TP1", 3.0, V.TP_AFTER_FILL_1M, 2)
    # 2. the high first, then the fall to the entry: NOT after the fill -> the walk goes on, here to TIMEOUT
    got = V.resolve_v2("BUY", 100, 99, 103, bars, of([_m(0, 101, 104, 102.8, 102.9), _m(1, 102.9, 102.9, 99.9, 100.3)]))
    assert (got["outcome"], got["fill_bar"]) == ("TIMEOUT", V.NO_TP_AFTER_FILL_1M) and got["r"] == 0.4
    # 3. one minute holds the fill and the target: 1m cannot separate -> conservative, and it says so
    got = V.resolve_v2("BUY", 100, 99, 103, bars, of([_m(0, 101, 104, 99.9, 100.3)]))
    assert (got["outcome"], got["fill_bar"]) == ("TIMEOUT", V.CONSERVATIVE_CANNOT_SEPARATE)
    # 4. no 1m candles at all (empty list, and no reader given) -> conservative, and it says so
    for reader in (of([]), None):
        got = V.resolve_v2("BUY", 100, 99, 103, bars, reader)
        assert (got["outcome"], got["fill_bar"]) == ("TIMEOUT", V.CONSERVATIVE_NO_1M)
    assert asked == [bars[0].ts] * 4                 # asked once per conflict, always about the fill bar
    # in every case the row carries what the frozen rule says on the same candles
    assert (got["v1"], got["v1_r"]) == ("TP1", 3.0)
    # the conservative reading still takes the target from the NEXT bar on
    later = bars + [_bar(2, 100.4, 103.2, 100.2, 103.0)]
    got = V.resolve_v2("BUY", 100, 99, 103, later)
    assert (got["outcome"], got["r"], got["fill_bar"]) == ("TP1", 3.0, V.CONSERVATIVE_NO_1M)
    # the mirror: SELL at 100, stop 101, target 97; the low came first -> not after the fill
    sbars = [_bar(0, 96.5, 100.1, 96.0, 99.8), _bar(1, 99.8, 99.9, 99.5, 99.7)]
    got = V.resolve_v2("SELL", 100, 101, 97, sbars, of([_m(0, 96.5, 97.2, 96, 97.2), _m(1, 97.2, 100.1, 97.1, 99.8)]))
    assert (got["outcome"], got["fill_bar"], got["v1"]) == ("TIMEOUT", V.NO_TP_AFTER_FILL_1M, "TP1")
    assert set(V.FILL_BAR_WORDS) >= {got["fill_bar"]}


def test_the_fill_bar_may_still_stop_out_and_the_1m_bars_are_not_asked():
    from app.services import resolve_v2 as V

    def never(bar):
        raise AssertionError("no conflict: the 1m candles must not be read")

    # stop and target on the fill bar: SL first, as in v1
    got = V.resolve_v2("BUY", 100, 99, 103, [_bar(0, 103.5, 104.0, 98.9, 99.2)], never)
    assert (got["outcome"], got["r"], got["fill_bar"], got["v1"]) == ("SL", -1.0, V.NO_TP_CONFLICT, "SL")
    # nothing filled: there is no fill bar to speak of
    got = V.resolve_v2("BUY", 100, 99, 103, [_bar(0, 103.5, 104.0, 101.0, 102.0)], never)
    assert (got["outcome"], got["fill_bar"], got["time_to_fill_min"]) == ("NO-FILL", None, None)
    assert V.resolve_v2("WAIT", 100, 99, 103, [_bar(0, 1, 2, 0, 1)], never)["outcome"] == "WAIT"
    assert V.resolve_v2("BUY", 100, 100, 103, [_bar(0, 1, 2, 0, 1)], never)["outcome"] == "INVALIDATED"


# ---------------------------------------------------------------- frozen stays frozen

FROZEN_SHA256 = {
    "collector.resolve_detailed": "c993d3908f10ebcdcffaec40b4b9b46dd0f13b638b296e43a703a198a5cc22ac",
    "collector.resolve_all": "e5cb905a504950123ee3c8fe6cefacc34069f9f6d4f40f14eb0dda8f0a320429",
    "ai_analyst._resolve": "c84e60440ffd29b024ca2eeeac15e01d836a63874ffd5a0d2d07025bf7ab615d",
}


def test_the_frozen_functions_are_byte_for_byte_what_they_were():
    """The text of the v1 resolver, its sweep and its lab twin, hashed on 2 Dec 2026 BEFORE v2 was written.
    A change to any of them is a change to recorded evidence's definition: make a new ruleset instead."""
    import hashlib
    import inspect

    from app.services import ai_analyst, collector

    got = {"collector.resolve_detailed": collector.resolve_detailed, "collector.resolve_all": collector.resolve_all,
           "ai_analyst._resolve": ai_analyst._resolve}
    for name, fn in got.items():
        assert hashlib.sha256(inspect.getsource(fn).encode()).hexdigest() == FROZEN_SHA256[name], name
    assert collector.RULESET == "lane-resolve-v1"


def test_the_v2_sweep_cannot_write_a_v1_column_by_construction():
    """Parsed, not grepped: every attribute collector_v2 assigns on a row is a v2 column; nothing that scores
    v1 is imported; nothing that could reach an executor is named."""
    import ast
    from pathlib import Path

    from app.services import collector_v2, resolve_v2

    tree = ast.parse(Path(collector_v2.__file__).read_text())
    assigned = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in targets:
                for el in (t.elts if isinstance(t, ast.Tuple) else [t]):
                    if isinstance(el, ast.Attribute):
                        assigned.add(el.attr)
    assert assigned and assigned <= set(collector_v2.V2_COLUMNS)
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
    assert not imported & {"resolve_all", "resolve_detailed", "_resolve", "observe", "record_all"}
    pure = ast.parse(Path(resolve_v2.__file__).read_text())
    assert not [n for n in ast.walk(pure) if isinstance(n, (ast.Import, ast.ImportFrom))
                and getattr(n, "module", "") != "__future__"]          # the ruleset imports nothing at all
    for src in (Path(collector_v2.__file__).read_text(), Path(resolve_v2.__file__).read_text()):
        for forbidden in ("place_order", "dispatch", "send_order", "requests", "httpx"):
            assert forbidden not in src


def test_the_sweep_runs_v2_in_its_own_step_after_v1():
    import inspect

    from app.services import sweeper

    src = inspect.getsource(sweeper)
    assert src.index("resolve_all(db)") < src.index("resolve_all_v2(db)")
    assert 'log.exception("lane-resolve-v2 failed")' in src


# ---------------------------------------------------------------- the sweep, on a database

SYM = "RSLV2TEST"
B0 = datetime(2026, 6, 1, 10, 0, tzinfo=timezone.utc)      # the observation's bar; a Monday


def _candle(db, k, o, h, l, c, tf="15m", ts=None):
    from app.models.trading import Candle

    db.add(Candle(symbol=SYM, tf=tf, ts=ts or B0 + timedelta(minutes=15 * k), open=o, high=h, low=l, close=c, volume=1))


def _obs(db, engine="auto-v1", decision="BUY", bar_ts=B0, **kw):
    from app.models.trading import LaneObservation

    row = LaneObservation(symbol=SYM, engine=engine, tf="15m", bar_ts=bar_ts, decision=decision,
                          entry=100.0 if decision != "WAIT" else None, sl=99.0, tp1=103.0,
                          outcome="PENDING" if decision != "WAIT" else "WAIT", **kw)
    db.add(row)
    return row


def _clean(db):
    from app.models.trading import Candle, LaneObservation

    db.rollback()
    db.query(LaneObservation).filter_by(symbol=SYM).delete()
    db.query(Candle).filter_by(symbol=SYM).delete()
    db.commit()


def _v1(o):
    return (o.ruleset, o.outcome, o.outcome_r, o.evaluated_at, o.time_to_fill_min, o.mae_r, o.mfe_r,
            o.invalidated_before_fill)


def _drain(db, now):
    from app.services.collector_v2 import resolve_all_v2

    total = 0
    for _ in range(200):
        n = resolve_all_v2(db, now=now)
        total += n
        if not n:
            break
    return total


def test_the_sweep_fills_only_the_v2_columns_and_waits_for_the_window_to_close(client):
    from app.database import SessionLocal
    from app.models.trading import LaneObservation
    from app.services.collector_v2 import V2_SETTLE_GRACE, compare

    db = SessionLocal()
    try:
        _clean(db)
        # the hand case as the first bar of the window, then a quiet bar. v1 already scored it TP1 +3.0R.
        _candle(db, 1, 103.5, 104.0, 100.0, 100.2)
        _candle(db, 2, 100.2, 100.4, 99.5, 99.8)
        scored = B0 + timedelta(hours=24, minutes=1)
        _obs(db, outcome_r=3.0, evaluated_at=scored, time_to_fill_min=0, mae_r=0.0, mfe_r=4.0).outcome = "TP1"
        _obs(db, engine="scalp-v1", decision="WAIT")
        db.commit()
        row = db.query(LaneObservation).filter_by(symbol=SYM, engine="auto-v1").one()
        before = _v1(row)
        end = B0 + timedelta(hours=24)                       # auto-v1: 24 h
        closed = end + timedelta(minutes=15)                 # the bar that opens at `end` closes here
        # not yet: horizon passed (v1 scores here) / last bar closed but not settled / one second short
        for too_early in (end + timedelta(minutes=1), closed, closed + V2_SETTLE_GRACE - timedelta(seconds=1)):
            assert _drain(db, too_early) == 0
            db.refresh(row)
            assert row.outcome_v2 is None and row.evaluated_v2_at is None
        now = closed + V2_SETTLE_GRACE
        assert _drain(db, now) >= 1
        db.expire_all()
        row = db.query(LaneObservation).filter_by(symbol=SYM, engine="auto-v1").one()
        assert _v1(row) == before                            # v1: byte for byte
        assert (row.outcome, row.outcome_r, row.ruleset) == ("TP1", 3.0, "lane-resolve-v1")
        assert (row.outcome_v2, row.outcome_r_v2, row.fill_bar_v2) == ("TIMEOUT", -0.2, "CONSERVATIVE_NO_1M")
        d = row.v2_detail
        assert d["ruleset"] == "lane-resolve-v2" and d["bars"] == 2 and d["settle_grace_min"] == 120
        assert (d["v1_same_candles"], d["v1_same_candles_r"], d["minutes_seen"]) == ("TP1", 3.0, 0)
        # a WAIT is not a trade: v2 leaves it alone
        wait = db.query(LaneObservation).filter_by(symbol=SYM, engine="scalp-v1").one()
        assert wait.outcome_v2 is None and wait.evaluated_v2_at is None and wait.outcome == "WAIT"
        # write-once: a bar that arrives after v2 has read the row changes nothing
        first = (row.outcome_v2, row.outcome_r_v2, row.evaluated_v2_at)
        _candle(db, 3, 99.8, 103.5, 99.7, 103.2)
        db.commit()
        assert _drain(db, now + timedelta(days=1)) == 0
        db.expire_all()
        row = db.query(LaneObservation).filter_by(symbol=SYM, engine="auto-v1").one()
        assert (row.outcome_v2, row.outcome_r_v2, row.evaluated_v2_at) == first
        # the read model: v1 beside v2 on the same row, the fill-bar take-profit named
        lane = next(l for l in compare(db)["lanes"] if l["engine"] == "auto-v1")
        assert lane["fill_bar_tp_not_kept"] >= 1 and lane["v1"]["tp1"] > lane["v2"]["tp1"]
    finally:
        _clean(db)
        db.close()


def test_a_bar_that_arrives_inside_the_window_after_v1_scored_is_seen_by_v2(client):
    """Finding 4. v1 scores at the first sweep after the horizon, on the closed candles held at that moment,
    and never again. Here the last hours of the window reach the platform late (a reporter that was down):
    v1 has already written TIMEOUT; v2 waits for the window to close and settle, and reads the stop."""
    from app.database import SessionLocal
    from app.models.trading import LaneObservation
    from app.services.collector import resolve_all
    from app.services.collector_v2 import V2_SETTLE_GRACE

    db = SessionLocal()
    try:
        _clean(db)
        import app.services.collector as collector

        start = collector.utcnow().replace(second=0, microsecond=0) - timedelta(hours=12, minutes=5)
        start -= timedelta(minutes=start.minute % 15)        # scalp-v1: 12 h horizon, matured a few minutes ago
        _obs(db, engine="scalp-v1", bar_ts=start)
        _candle(db, 0, 100.5, 100.6, 99.9, 100.2, ts=start + timedelta(minutes=15))     # fills; no stop, no target
        db.commit()
        assert resolve_all(db) >= 1                          # the FROZEN sweep, as the sweeper calls it
        row = db.query(LaneObservation).filter_by(symbol=SYM).one()
        assert (row.outcome, row.outcome_r) == ("TIMEOUT", 0.2)
        stored = _v1(row)
        # the late bar: inside the window (11 h after the start), stored only now
        _candle(db, 0, 100.2, 100.3, 98.8, 99.0, ts=start + timedelta(hours=11))
        db.commit()
        assert resolve_all(db) == 0                          # v1 is write-once: it never looks again
        now = start + timedelta(hours=12, minutes=15) + V2_SETTLE_GRACE
        assert _drain(db, now) >= 1
        db.expire_all()
        row = db.query(LaneObservation).filter_by(symbol=SYM).one()
        assert _v1(row) == stored
        assert (row.outcome_v2, row.outcome_r_v2, row.fill_bar_v2) == ("SL", -1.0, "NO_TP_CONFLICT")
        assert row.v2_detail["bars"] == 2 and row.v2_detail["v1_same_candles"] == "SL"   # the candles changed, not the rule
    finally:
        _clean(db)
        db.close()


def test_an_empty_window_is_never_scored_and_gives_up_as_no_data(client):
    from app.database import SessionLocal
    from app.models.trading import LaneObservation
    from app.services.collector import GIVE_UP_AFTER
    from app.services.collector_v2 import compare

    db = SessionLocal()
    try:
        _clean(db)
        _obs(db)
        db.commit()
        assert _drain(db, B0 + timedelta(days=3)) == 0       # matured, settled, no candles: not guessed
        row = db.query(LaneObservation).filter_by(symbol=SYM).one()
        assert row.outcome_v2 is None
        assert _drain(db, B0 + GIVE_UP_AFTER + timedelta(minutes=1)) >= 1
        db.expire_all()
        row = db.query(LaneObservation).filter_by(symbol=SYM).one()
        assert (row.outcome_v2, row.outcome_r_v2, row.fill_bar_v2) == ("NO_DATA", None, None)
        assert (row.outcome, row.evaluated_at) == ("PENDING", None)      # v1's own state is v1's business
        # a NO_DATA row is not a reading: the read model does not count it
        counted = sum(l["rows"] for l in compare(db)["lanes"])
        row.outcome_v2 = "TIMEOUT"
        db.flush()
        assert sum(l["rows"] for l in compare(db)["lanes"]) == counted + 1
        db.rollback()
    finally:
        _clean(db)
        db.close()


def test_the_sweep_reads_the_1m_candles_inside_the_fill_bar(client):
    from app.database import SessionLocal
    from app.models.trading import LaneObservation

    db = SessionLocal()
    try:
        _clean(db)
        _candle(db, 1, 101.0, 104.0, 99.9, 100.3)            # the fill bar: target reached, stop not
        _candle(db, 2, 100.3, 100.6, 100.1, 100.4)
        t = B0 + timedelta(minutes=15)
        _candle(db, 0, 101.0, 101.0, 99.9, 100.4, tf="1m", ts=t)                             # the fall: the fill
        _candle(db, 0, 100.4, 104.0, 100.3, 103.1, tf="1m", ts=t + timedelta(minutes=1))     # then the target
        _candle(db, 0, 90.0, 90.0, 90.0, 90.0, tf="1m", ts=t + timedelta(minutes=15))        # the NEXT bar's minute
        _obs(db)
        db.commit()
        assert _drain(db, B0 + timedelta(days=2)) >= 1
        row = db.query(LaneObservation).filter_by(symbol=SYM).one()
        assert (row.outcome_v2, row.outcome_r_v2, row.fill_bar_v2) == ("TP1", 3.0, "TP_AFTER_FILL_1M")
        assert row.v2_detail["minutes_seen"] == 2            # the 1m bar of the next 15m bar was not read
    finally:
        _clean(db)
        db.close()


# ---------------------------------------------------------------- code ahead of its migration

def test_code_ahead_of_the_migration_is_named_not_crashed_and_the_migration_heals_it(tmp_path, capsys):
    """A database as production is BEFORE the migration: `lane_observations` without the five columns.
    The guard names them with their ALTERs (web: 503); the frozen recorder and scorer keep working; the v2
    step and the read model do nothing and say so; the migration adds exactly five columns and can be re-run."""
    from sqlalchemy import create_engine, inspect, text
    from sqlalchemy.orm import sessionmaker

    from app import models  # noqa: F401
    from app.database import Base
    from app.models.trading import Candle, LaneObservation
    from app.services import collector, collector_v2
    from app.services.schema_guard import DOWN, check_schema
    from scripts import migrate_resolve_v2 as M

    engine = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    Base.metadata.create_all(engine)
    with engine.begin() as conn:
        for col in M.COLUMNS:
            conn.execute(text(f"ALTER TABLE lane_observations DROP COLUMN {col}"))
    assert set(M.COLUMNS) == set(collector_v2.V2_COLUMNS)
    assert M.missing_columns(engine) == list(M.COLUMNS)

    verdict = check_schema(engine)
    assert verdict["state"] == DOWN
    assert verdict["missing_columns"] == [f"lane_observations.{c}" for c in M.COLUMNS]
    assert all(any(d.startswith(f"ALTER TABLE lane_observations ADD COLUMN {c} ") for d in verdict["ddl"])
               for c in M.COLUMNS)

    db = sessionmaker(bind=engine)()
    try:
        start = collector.utcnow().replace(second=0, microsecond=0) - timedelta(hours=30)
        # the frozen path: insert, select, score -- on the un-migrated table
        db.add(LaneObservation(symbol=SYM, engine="auto-v1", tf="15m", bar_ts=start, decision="BUY", entry=100.0,
                               sl=99.0, tp1=103.0, outcome="PENDING"))
        db.add(Candle(symbol=SYM, tf="15m", ts=start + timedelta(minutes=15), open=103.5, high=104.0, low=100.0,
                      close=100.2, volume=1))
        db.commit()
        assert collector.resolve_all(db) == 1
        row = db.query(LaneObservation).one()
        assert (row.outcome, row.outcome_r) == ("TP1", 3.0)
        assert collector.coverage(db)["resolved_trades"] == 1
        # v2 on the un-migrated table: nothing, quietly
        assert collector_v2.v2_columns_present(db) is False
        assert collector_v2.resolve_all_v2(db) == 0
        assert collector_v2.compare(db)["state"] == "NOT_MIGRATED"
        db.rollback()

        assert M.main([], engine=engine) == 0                # read-only: prints, writes nothing
        assert "READ ONLY" in capsys.readouterr().out and M.missing_columns(engine) == list(M.COLUMNS)
        assert M.main(["--apply"], engine=engine) == 0
        assert "all five columns present: YES" in capsys.readouterr().out
        assert M.missing_columns(engine) == []
        assert check_schema(engine)["missing_columns"] == []
        cols = {c["name"]: c for c in inspect(engine).get_columns("lane_observations")}
        assert all(cols[c]["nullable"] for c in M.COLUMNS)
        assert M.main(["--apply"], engine=engine) == 0       # again: nothing to add, nothing broken
        assert "none (already present)" in capsys.readouterr().out
        # the stored v1 value went through the migration untouched, and v2 now reads the row
        db.expire_all()
        row = db.query(LaneObservation).one()
        assert (row.outcome, row.outcome_r, row.ruleset) == ("TP1", 3.0, "lane-resolve-v1")
        assert collector_v2.v2_columns_present(db) is True
        assert collector_v2.resolve_all_v2(db, now=start + timedelta(days=2)) == 1
        db.expire_all()
        row = db.query(LaneObservation).one()
        assert (row.outcome, row.outcome_r, row.outcome_v2, row.fill_bar_v2) == ("TP1", 3.0, "TIMEOUT", "CONSERVATIVE_NO_1M")
    finally:
        db.close()
        engine.dispose()


# ---------------------------------------------------------------- the second figure on /evidence

def test_the_evidence_page_shows_v2_beside_v1_and_keeps_the_v1_figure(client, admin_client):
    from app.database import SessionLocal
    from app.services.collector_v2 import V2_LABEL

    db = SessionLocal()
    try:
        _clean(db)
        _candle(db, 1, 103.5, 104.0, 100.0, 100.2)
        _candle(db, 2, 100.2, 100.4, 99.5, 99.8)
        _obs(db, engine="v2-page-test", outcome_r=3.0, evaluated_at=B0 + timedelta(days=1)).outcome = "TP1"
        db.commit()
        assert _drain(db, B0 + timedelta(days=3)) >= 1
        page = admin_client.get("/evidence")
        assert page.status_code == 200
        assert V2_LABEL in page.text and "ruleset v2 (target not counted on the fill bar)" == V2_LABEL
        block = page.text[page.text.index('id="ruleset-v2"'):]
        block = block[:block.index("EVIDENCE INTEGRITY") if "EVIDENCE INTEGRITY" in block else 6000]
        row = block[block.index("v2-page-test"):][:900]
        assert "100.0%" in row and "+3.00R" in row           # v1, as stored: one take-profit
        assert "-0.20R" in row                               # v2: filled, never reached the target after
        assert "lane-resolve-v1" in page.text                # the Phase-1 panel above is unchanged
    finally:
        _clean(db)
        db.close()


def test_the_evidence_page_says_not_read_when_the_columns_are_missing(client, admin_client, monkeypatch):
    from app.services import collector_v2

    monkeypatch.setattr(collector_v2, "v2_columns_present", lambda db: False)
    page = admin_client.get("/evidence")
    assert page.status_code == 200
    assert "NOT READ" in page.text and "scripts.migrate_resolve_v2" in page.text
