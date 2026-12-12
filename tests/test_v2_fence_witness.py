"""The box witness for the v2-lane fence (scripts/v2_fence_witness.py), tested on SQLite.

Proves: it reports SAME for every fenced reader and FENCE HOLDS; the v2 rows are STILL THERE afterwards (nothing
committed); a deliberately unfenced reader is reported DIFFERENT (LEAK); it says NOTHING TO TEST with 0 v2 rows;
it refuses an autocommit session; a reader that commits cannot make the delete permanent."""
from __future__ import annotations

import importlib.util
import pathlib

import pytest

from app.models.trading import LaneObservation as L
from app.services.lane_words import V2_LANE_ENGINES


def _fence():
    p = pathlib.Path(__file__).with_name("test_lane_readers_fence.py")
    spec = importlib.util.spec_from_file_location("fence_for_witness", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture()
def fx(client):
    f = _fence()
    from app.database import SessionLocal

    s = SessionLocal()
    f._clean(s)
    yield f, s
    f._clean(s)
    s.close()


def _v2_count(s):
    s.rollback()
    return s.query(L).filter(L.symbol == "FENCETEST", L.engine.in_(V2_LANE_ENGINES)).count()


def _run(**kw):
    from scripts import v2_fence_witness as w

    lines = []
    code = w.main(["--symbol", "FENCETEST"], out=lines.append, **kw)
    return code, lines


def _total_v2():
    from app.database import SessionLocal

    s = SessionLocal()
    try:
        return s.query(L).filter(L.engine.in_(V2_LANE_ENGINES)).count()
    finally:
        s.close()


def test_fence_holds_and_nothing_is_changed(fx):
    f, s = fx
    f._rows(s, f.V1)
    f._rows(s, f.V2, v2=True)
    before_all = _total_v2()
    n = _v2_count(s)
    assert n > 0
    code, lines = _run()
    text = "\n".join(lines)
    assert code == 0, text
    assert "VERDICT: FENCE HOLDS — 21 readers identical with and without" in text
    assert "NOTHING WAS CHANGED (rolled back; v2 rows before" in text and "unchanged" in text
    assert text.count(" SAME ") == 21 and "DIFFERENT" not in text
    assert _v2_count(s) == n and _total_v2() == before_all          # the rows are still there


def test_an_unfenced_reader_is_reported_different(fx):
    from scripts import v2_fence_witness as w

    f, s = fx
    f._rows(s, f.V1)
    f._rows(s, f.V2, v2=True)

    def leaky(db, sym):
        r = w.build_readers(db, sym)
        r["FAKE.unfenced_count"] = lambda: db.query(L).filter(L.symbol == sym).count()   # no engine filter
        return r

    n = _v2_count(s)
    code, lines = _run(readers_factory=leaky)
    text = "\n".join(lines)
    assert code == 1, text
    assert "FAKE.unfenced_count" in text and "DIFFERENT" in text
    assert "VERDICT: LEAK in FAKE.unfenced_count" in text
    assert _v2_count(s) == n                                         # even the leak run changed nothing


def test_zero_v2_rows_is_nothing_to_test(fx):
    f, s = fx
    f._rows(s, f.V1)
    if _total_v2():
        pytest.skip("other tests left v2 rows in the shared test database")
    code, lines = _run()
    assert code == 0 and lines[-1].startswith("VERDICT: NOTHING TO TEST — 0 v2 rows (is BB_LANES_V2_RECORD on")


def test_a_reader_that_commits_cannot_make_the_delete_permanent(fx):
    from scripts import v2_fence_witness as w

    f, s = fx
    f._rows(s, f.V1)
    f._rows(s, f.V2, v2=True)
    n = _v2_count(s)

    def committing(db, sym):
        r = w.build_readers(db, sym)
        r["FAKE.commits"] = lambda: (db.commit(), 1)[1]
        return r

    code, lines = _run(readers_factory=committing)
    assert code in (1, 3), "\n".join(lines)
    assert _v2_count(s) == n


def test_it_refuses_an_autocommit_session(fx):
    from sqlalchemy.orm import sessionmaker

    from app.database import engine

    f, s = fx
    f._rows(s, f.V2, v2=True)
    n = _v2_count(s)
    ac = sessionmaker(bind=engine.execution_options(isolation_level="AUTOCOMMIT"), autoflush=False,
                      expire_on_commit=False)
    code, lines = _run(session_factory=ac)
    assert code == 2 and lines[-1].startswith("REFUSED: the session is in AUTOCOMMIT mode")
    assert _v2_count(s) == n


def test_the_witness_and_the_fence_test_list_the_same_readers(fx):
    from scripts import v2_fence_witness as w

    f, s = fx
    assert set(w.build_readers(s, "FENCETEST")) == set(f._readers(s))


def test_savepoint_release_is_not_refused_but_a_readers_commit_still_is():
    """Box run of 3 Dec: on PostgreSQL every reader ran inside a savepoint, and RELEASING a savepoint fires
    before_commit, so the guard refused all 21. The savepoint's own release must pass; a reader's commit must not."""
    import pytest
    from sqlalchemy import event

    from app.database import SessionLocal
    from scripts import v2_fence_witness as w

    db = SessionLocal()
    try:
        db.connection()

        def guard(_s):
            if w._SAVEPOINT_RELEASE["on"]:
                return
            raise RuntimeError("COMMIT refused")

        event.listen(db, "before_commit", guard)
        assert w._call(db, lambda: {"a": 1}, True) == w._call(db, lambda: {"a": 1}, False)   # the savepoint path works

        def committing_reader():
            db.commit()
            return {}

        with pytest.raises(RuntimeError, match="COMMIT refused"):
            w._call(db, committing_reader, True)
        assert w._SAVEPOINT_RELEASE["on"] is False
    finally:
        db.rollback()
        db.close()


def test_rows_recorded_during_the_run_are_not_a_failed_rollback():
    """Box run of 3 Dec: the sweeper wrote 14 v2 rows while the witness ran, and 440 -> 454 read ROLLBACK CHECK
    FAILED. The rollback is judged on the rows that existed at the start (id <= the newest id seen then)."""
    import inspect

    from scripts import v2_fence_witness as w

    src = inspect.getsource(w.main)
    assert "count_v2(fresh, upto=max_id_before)" in src and "n_new" in src
    assert "L.id <= upto" in src
