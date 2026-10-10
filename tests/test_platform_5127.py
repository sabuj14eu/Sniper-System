"""v5.127 — the Evidence Lab snapshot is SHARED through one settings row.

Deploying 5.125/5.126 showed /evidence reading COMPUTING on refresh after
refresh: four uvicorn workers, each with its own in-process snapshot, each
starting its own compute on its first cold request. One compute now serves
every worker, a restart serves the previous snapshot with its age printed,
and only the sweeper (or a truly cold / abandoned snapshot) scans.
"""
import json
import threading
import time


def _reset(EL):
    with EL._LAB_LOCK:
        EL._LAB.update({"at": None, "value": None, "running": False, "error": "", "db_checked": 0.0})
        EL._LAB.pop("failed_at", None)


def _drop_row(db, EL):
    from app.models.platform import SystemSetting

    db.query(SystemSetting).filter_by(key=EL.KEY_LAB_SNAPSHOT).delete(synchronize_session=False)
    db.commit()


def _no_lab_thread():
    return not [t for t in threading.enumerate() if t.name == "evidence-lab"]


def _join_lab_thread():
    for t in [x for x in threading.enumerate() if x.name == "evidence-lab"]:
        t.join(timeout=120)
        assert not t.is_alive()


def test_the_snapshot_has_one_shape_and_the_inline_read_wears_it(user_client):
    from app.database import SessionLocal
    from app.services import evidence_lab as EL

    db = SessionLocal()
    try:
        snap = EL.lab_cached(db)                 # inline under pytest, round-tripped like the row
        json.dumps({k: v for k, v in snap.items()})   # no datetime, no tuple, no object survives
        assert snap["lab_state"] == "FRESH"
    finally:
        db.close()
    assert user_client.get("/evidence").status_code == 200


def test_one_compute_serves_every_worker_and_a_restart_is_not_cold(client, monkeypatch):
    from app.database import SessionLocal
    from app.services import evidence_lab as EL

    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    _reset(EL)
    db = SessionLocal()
    try:
        # worker A computed and stored 30 s ago (simulated by writing the row directly)
        EL._store_snapshot(db, {"marker": "from-worker-A", "total_ms": 1}, time.time() - 30)
        # worker B, cold in-process: adopts the row, starts NO thread, says FRESH with the row's age
        got = EL.lab_cached(db)
        assert got is not None and got["marker"] == "from-worker-A" and got["lab_state"] == "FRESH"
        assert 25 <= got["lab_age_s"] <= 60 and _no_lab_thread()
        # a restart (every in-process copy gone): the previous snapshot is served at once, age printed
        _reset(EL)
        got = EL.lab_cached(db)
        assert got is not None and got["marker"] == "from-worker-A" and _no_lab_thread()
        # the sweeper on a restarted worker adopts rather than scans
        _reset(EL)
        assert EL.warm_lab(db) == "adopted" and _no_lab_thread()
        assert EL.warm_lab(db) == "fresh"
        # the row is older than the TTL but younger than twice it: a request serves it STALE and
        # leaves the compute to the sweeper (four workers must not run four scans)
        _reset(EL)
        EL._store_snapshot(db, {"marker": "ageing", "total_ms": 1}, time.time() - EL.LAB_TTL_S - 60)
        got = EL.lab_cached(db)
        assert got["marker"] == "ageing" and got["lab_state"] == "STALE" and _no_lab_thread()
        # the sweeper sees the same row and starts the one compute; its result lands in the row
        with EL._LAB_LOCK:
            EL._LAB["db_checked"] = 0.0
        assert EL.warm_lab(db) == "started"
        _join_lab_thread()
        at, value = EL._load_snapshot(db)
        assert time.time() - at < 120 and "total_ms" in value and "marker" not in value
        # another worker, stale in-process, adopts the new row on its next read
        with EL._LAB_LOCK:
            EL._LAB.update({"at": time.time() - EL.LAB_TTL_S - 1, "value": {"marker": "old-copy"}, "db_checked": 0.0})
        got = EL.lab_cached(db)
        assert "marker" not in got and got["lab_state"] == "FRESH"
        # a snapshot older than twice the TTL is abandoned: a request may scan it itself
        _reset(EL)
        EL._store_snapshot(db, {"marker": "abandoned", "total_ms": 1}, time.time() - 3 * EL.LAB_TTL_S)
        got = EL.lab_cached(db)
        assert got["marker"] == "abandoned" and got["lab_state"] == "RECOMPUTING"
        _join_lab_thread()
    finally:
        _drop_row(db, EL)
        db.close()
        _reset(EL)


def test_the_admin_settings_table_does_not_render_the_snapshot_row(client, admin_client):
    from app.database import SessionLocal
    from app.services import evidence_lab as EL

    db = SessionLocal()
    try:
        EL._store_snapshot(db, {"marker": "NOT-A-SETTING-5127", "total_ms": 1}, time.time())
    finally:
        db.close()
    page = admin_client.get("/admin/system")
    assert page.status_code == 200 and "NOT-A-SETTING-5127" not in page.text
    db = SessionLocal()
    try:
        _drop_row(db, EL)
    finally:
        db.close()
