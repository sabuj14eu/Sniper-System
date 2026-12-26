"""CRYPTO HUNTER, v5.303 — the keeping rules. Shyam, 26 Dec 2026: "i want this system can run without hand minimum
1 year sir"; and, asked whether the Stock Hunter rule should be built for Crypto Hunter's candidates: "Do Both if no
error happend."

What is deleted by the service itself: candidate rows of scan runs older than 60 days that never became a signal, and
heartbeats older than 30 days (never a job's newest). What these tests hold is the other side: a row with a signal_id,
a young row, every other table, and everything that is not Crypto Hunter's, stay.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 28, 2, 30, tzinfo=timezone.utc)


def _db():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    import cryptohunter.models  # noqa: F401
    from app.database import Base

    eng = create_engine("sqlite://")
    Base.metadata.create_all(eng, tables=[t for t in Base.metadata.sorted_tables if t.name.startswith("ch_")])
    return sessionmaker(bind=eng)()


def _fill(db, days_old: list[int], per_run: int = 6):
    """One scan run per entry of `days_old`; in each run `per_run` candidates, the first of which became a signal."""
    from cryptohunter.models import ChCandidate, ChScanRun, ChSignal

    for k, age in enumerate(days_old):
        at = NOW - timedelta(days=age)
        rid = "run-%03d" % k
        db.add(ChScanRun(run_id=rid, job="scan", started_at=at, status="COMPLETE"))
        for j in range(per_run):
            sid = "sig-%03d" % k if j == 0 else None
            db.add(ChCandidate(run_id=rid, symbol="S%02d" % j, family="PULLBACK_LIMIT", status="QUALIFIED" if j == 0 else "REJECTED", signal_id=sid, created_at=at))
    db.commit()
    return ChCandidate, ChScanRun, ChSignal


def test_old_rows_that_never_became_a_signal_go_and_everything_else_stays():
    from cryptohunter.retention import prune_candidates

    db = _db()
    C, R, _ = _fill(db, [200, 90, 61, 59, 30, 0])
    out = prune_candidates(db, 60, NOW)
    assert out["deleted"] == 3 * 5 and out["runs"] == 3 and out["more"] is False
    left = {(c.run_id, c.symbol) for c in db.query(C).all()}
    # the three old runs keep only the row that carries a signal; the three young runs keep all six
    assert {r for r, _ in left} == {"run-%03d" % k for k in range(6)}
    for k in (0, 1, 2):
        assert [s for r, s in left if r == "run-%03d" % k] == ["S00"]
    for k in (3, 4, 5):
        assert len([1 for r, _ in left if r == "run-%03d" % k]) == 6
    assert db.query(C).filter(C.signal_id.isnot(None)).count() == 6          # every row that became a signal is still there
    assert db.query(R).count() == 6                                           # no scan run is deleted
    # a second pass finds nothing: the kept signal rows of old runs are not "old rows" to it
    again = prune_candidates(db, 60, NOW)
    assert again["deleted"] == 0 and again["runs"] == 0 and "note" not in again


def test_zero_days_keeps_everything_and_the_daily_limit_leaves_the_rest_for_tomorrow():
    from cryptohunter.models import ChCandidate
    from cryptohunter.retention import RUNS_PER_STEP, prune_candidates

    db = _db()
    _fill(db, [100 + k for k in range(RUNS_PER_STEP * 2 + 5)], per_run=4)
    n0 = db.query(ChCandidate).count()
    assert prune_candidates(db, 0, NOW)["deleted"] == 0 and db.query(ChCandidate).count() == n0
    out = prune_candidates(db, 60, NOW, max_rows=10)                           # one step of runs, then the limit is passed
    assert out["deleted"] == RUNS_PER_STEP * 3 and out["more"] is True
    # the OLDEST runs went first
    oldest_left = db.query(ChCandidate).filter(ChCandidate.signal_id.is_(None)).order_by(ChCandidate.created_at).first()
    assert (NOW - oldest_left.created_at.replace(tzinfo=timezone.utc)).days == 100 + RUNS_PER_STEP + 4
    rest = prune_candidates(db, 60, NOW)
    assert rest["more"] is False and db.query(ChCandidate).filter(ChCandidate.signal_id.is_(None)).count() == 0


def test_heartbeats_older_than_the_limit_go_but_never_the_newest_of_a_job():
    from cryptohunter.models import ChHeartbeat
    from cryptohunter.retention import prune_heartbeats

    db = _db()
    for age in (400, 100, 31, 29, 1):
        db.add(ChHeartbeat(job="deliver", started_at=NOW - timedelta(days=age), status="COMPLETE"))
    db.add(ChHeartbeat(job="universe", started_at=NOW - timedelta(days=300), status="COMPLETE"))       # a job that last ran long ago
    db.add(ChHeartbeat(job="universe", started_at=NOW - timedelta(days=350), status="COMPLETE"))
    db.commit()
    out = prune_heartbeats(db, 30, NOW)
    assert out["deleted"] == 4
    left = sorted((h.job, (NOW - h.started_at.replace(tzinfo=timezone.utc)).days) for h in db.query(ChHeartbeat).all())
    assert left == [("deliver", 1), ("deliver", 29), ("universe", 300)]           # the health page still has a newest row to age
    assert prune_heartbeats(db, 0, NOW)["deleted"] == 0


def test_a_fault_in_one_rule_is_said_and_the_other_still_runs(monkeypatch):
    import cryptohunter.retention as ret

    db = _db()
    _fill(db, [100])

    def boom(db, days, now):
        raise RuntimeError("disk")
    monkeypatch.setattr(ret, "prune_heartbeats", boom)
    out = ret.run_retention(db, NOW, SimpleNamespace(candidates_retention_days=60, heartbeats_retention_days=30))
    assert out["candidates"]["deleted"] == 5 and out["heartbeats"] == {"fault": "RuntimeError: disk"}


def test_the_module_can_touch_only_the_two_tables_it_names_and_the_loop_runs_it_once_a_day():
    src = (ROOT / "cryptohunter" / "retention.py").read_text()
    code = src.split('"""', 2)[2]
    assert "from cryptohunter.models import ChCandidate, ChHeartbeat, ChScanRun" in code
    assert code.count("import") == 6 and "from app" not in code and "stockhunter" not in code and "text(" not in code and "execute(" not in code
    # two deletes, each on one named model; scan runs are only read
    assert code.count(".delete(") == 2 and "db.query(ChCandidate).filter(" in code and "db.query(ChHeartbeat).filter(" in code
    assert code.count("ChCandidate.signal_id.is_(None)") == 2                  # in the search and in the delete itself
    for word in ("ChSignal", "ChOutcome", "ChCandle", "ChAlert", "ChUniverse", "ChStudy", "DROP", "TRUNCATE", "VACUUM"):
        assert word not in code, word
    run = (ROOT / "cryptohunter" / "run.py").read_text()
    block = run[run.index("if last_prune_day != now.date() and now.hour >= 2:"):]
    assert block.index('prune(db, "15m"') < block.index("last_prune_day = now.date()") < block.index("job_retention(db, now, s)")
    assert run.count("job_retention(db, now, s)") == 2 and block.count("job_retention(db, now, s)") == 1     # its definition, and one call in the loop
    from cryptohunter.settings import CryptoHunterSettings

    s = CryptoHunterSettings()
    assert s.candidates_retention_days == 60 and s.heartbeats_retention_days == 30
    assert s.candles_5m_retention_days == 60 and s.candles_15m_retention_days == 180       # the candle rules are not changed


def test_the_job_writes_a_heartbeat_that_says_what_was_deleted():
    from cryptohunter.models import ChHeartbeat
    from cryptohunter.run import job_retention

    db = _db()
    _fill(db, [100, 10])
    out = job_retention(db, NOW, SimpleNamespace(candidates_retention_days=60, heartbeats_retention_days=30))
    assert out["candidates"]["deleted"] == 5
    hb = db.query(ChHeartbeat).filter_by(job="retention").one()
    assert hb.status == "COMPLETE" and hb.counts["candidates"]["deleted"] == 5 and hb.counts["heartbeats"]["deleted"] == 0
