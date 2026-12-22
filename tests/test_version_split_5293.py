"""v5.293 — the app and the sweeper on two versions cannot go unseen again (`services/version_split.py`).

From 19 to 22 Dec 2026 the app ran 5.291 and the sweeper 5.290. A snapshot row of another version is never served,
so the web workers read none of the sweeper's rows, and nothing on the platform was red for three days. Held here:

- the check `snapshot_writers` reads WHO WROTE each sweep-warmed row from the stored row itself;
- the U4 paste of 22 Dec (four minutes after a correct restart, `hits-14` still written by 5.290, three on-demand
  rows written by 5.267 / 5.289 / 5.291) is GREEN: old rows inside the restart window and on-demand rows are no fault;
- the same old row an hour later is AMBER, unless this process is computing it;
- the incident itself, replayed with the real `Snapshot` class on a told clock, is RED and STAYS red, and its
  sentence says what to do; the same replay with one version is green throughout;
- the admin "Server status" panel says VERSION SPLIT in red from the sweeper's own report — not while the sweeper
  has merely not reported since a restart;
- the check writes its own board row and nothing else: no incident, no restart, no snapshot row.
"""
from __future__ import annotations

import json
import re
import time as real_time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.services import version_split as VS

NOW = 1_800_000_000.0
DAY = 86400.0


@pytest.fixture()
def db(client):
    from app.database import SessionLocal

    VS._witness.clear()
    s = SessionLocal()
    yield s
    s.rollback()
    s.close()
    VS._witness.clear()


def _payload(at, version, value=None):
    d = {"at": at, "value": value or {"n": 1}}
    if version is not None:
        d["version"] = version
    return json.dumps(d)


@contextmanager
def _stored(db, rows: dict):
    """Put {key: text} into system_settings for the test (None = no row under that key) and put back exactly what
    was there before."""
    from app.models.platform import SystemSetting as T

    before = {r.key: r.value for r in db.query(T).filter(T.key.in_(list(rows))).all()}
    try:
        for key, text in rows.items():
            row = db.query(T).filter_by(key=key).first()
            if text is None:
                if row is not None:
                    db.delete(row)
            elif row is None:
                db.add(T(key=key, value=text))
            else:
                row.value = text
        db.commit()
        yield
    finally:
        db.rollback()
        for key in rows:
            row = db.query(T).filter_by(key=key).first()
            if key not in before:
                if row is not None:
                    db.delete(row)
            elif row is None:
                db.add(T(key=key, value=before[key]))
            else:
                row.value = before[key]
        db.commit()


def _warmed():
    from app.services import snapshots, sweeper

    sweeper.register_warmed_snapshots()
    return {s.name: s for s in snapshots.registered() if s.warm_in_sweep}


def _u4_paste(now, hits=("5.290", 851)):
    """The snapshot rows of Shyam's U4 paste (22 Dec 2026, about four minutes after app and sweeper restarted on
    5.292), as (version, age in seconds). `evidence-lab` was not in that paste (its key has another name)."""
    w = _warmed()
    rows = {"early-move": ("5.292", 93), "hits-14": hits, "lane-cells": ("5.292", 223), "lane-cells-v2": ("5.292", 221),
            "macro-engine": ("5.292", 129), "source-cards": ("5.292", 216), "evidence-lab": ("5.292", 150)}
    assert set(rows) == set(w), "the sweep-warmed list changed: say what the new one's row was"
    out = {w[name].key: _payload(now - age, ver) for name, (ver, age) in rows.items()}
    out.update({"snapshot:data-health": _payload(now - 250746, "5.291"), "snapshot:instruments": _payload(now - 1209083, "5.267"),
                "snapshot:plan-compare-lanes-v1": _payload(now - 438265, "5.289")})
    return out


def test_who_wrote_a_row_is_read_from_its_two_ends_without_parsing_it(db):
    big = {"cells": {"x" * 40: list(range(50))}, "version": "a version INSIDE the value is not the writer's", "pad": "y" * 1_200_000}
    rows = {"snapshot:vs5293-big": _payload(NOW - 5, "5.292", big), "snapshot:vs5293-old": _payload(NOW - 9, None),
            "snapshot:vs5293-junk": "not json at all", "vs5293-other-name": _payload(1234.5, "5.100"),
            "vs5293-not-asked": _payload(NOW, "5.292")}
    with _stored(db, rows):
        got = VS.writer_rows(db, ["vs5293-other-name"])
    assert got["snapshot:vs5293-big"] == (NOW - 5, "5.292")
    assert got["snapshot:vs5293-old"] == (NOW - 9, None), "a row from before 5.144 carries no version"
    assert got["snapshot:vs5293-junk"] == (None, None)
    assert got["vs5293-other-name"] == (1234.5, "5.100"), "a snapshot stored under another key is read when it is named"
    assert "vs5293-not-asked" not in got


def test_the_u4_paste_four_minutes_after_a_correct_restart_is_green(db):
    proc = {"role": "sweeper", "started_at": NOW - 240}
    with _stored(db, _u4_paste(NOW)):
        status, detail, specs = VS.check_snapshot_writers(db, NOW, proc, "5.292")
    assert status == "GREEN" and specs == [], detail
    assert detail.startswith("sweeper 5.292 · "), "the row says who ran the check: that is the sweeper's version report"
    assert "hits-14 still the row of 5.290 from before the restart" in detail
    judged, listed = detail.split(" · on demand, listed and NOT judged")
    assert "instruments" not in judged and "plan-compare" not in judged and "data-health" not in judged
    assert "instruments 5.267 14 d" in listed and "plan-compare-lanes-v1 5.289 5 d" in listed and "data-health 5.291 3 d" in listed


def test_the_same_old_row_an_hour_later_is_amber_unless_this_process_is_computing_it(db):
    from app.services import snapshots

    later = NOW + 3600
    proc = {"role": "sweeper", "started_at": NOW - 240}
    rows = _u4_paste(later, hits=("5.290", 851 + 3600))
    hits = snapshots.get("hits-14")
    with _stored(db, rows):
        status, detail, specs = VS.check_snapshot_writers(db, later, proc, "5.292")
        assert status == "AMBER" and specs == [] and "NOT REFRESHED AS PROMISED" in detail, detail
        assert "hits-14 is still the row of 5.290" in detail and "restart app and sweeper together" in detail
        assert "TWO VERSIONS" not in detail, "a row from BEFORE this container started is not a second version running"
        with hits.lock:
            hits.state.update(running=True, started_at=later - 3000)
        try:
            status, detail, _ = VS.check_snapshot_writers(db, later, proc, "5.292")
        finally:
            hits.reset()
        assert status == "GREEN" and "this process has been computing it for 50 min" in detail, detail


def test_a_row_older_than_its_promise_or_never_written_is_amber_and_a_slow_compute_is_allowed_for(db):
    from app.services import snapshots

    proc = {"role": "sweeper", "started_at": NOW - 3 * DAY}
    cells = snapshots.get("lane-cells")
    assert cells.ttl_s == 600
    rows = _u4_paste(NOW, hits=("5.292", 60))
    rows[cells.key] = _payload(NOW - 1500, "5.292")                       # past twice the TTL
    with _stored(db, rows):
        status, detail, _ = VS.check_snapshot_writers(db, NOW, proc, "5.292")
        assert status == "AMBER" and "lane-cells is 25 min old" in detail and "a web worker stops waiting at 20 min" in detail
        with cells.lock:
            cells.state["took_s"] = 400.0                                  # this process knows the compute takes that long
        try:
            status, detail, _ = VS.check_snapshot_writers(db, NOW, proc, "5.292")
        finally:
            cells.reset()
        assert status == "GREEN" and "lane-cells 25 min" in detail, detail
    rows[cells.key] = None                                                 # no row at all
    with _stored(db, rows):
        status, detail, _ = VS.check_snapshot_writers(db, NOW, proc, "5.292")
        assert status == "AMBER" and "lane-cells has no readable row, 3 d after this container started" in detail
        young = {"role": "sweeper", "started_at": NOW - 120}
        status, detail, _ = VS.check_snapshot_writers(db, NOW, young, "5.292")
        assert status == "GREEN" and "lane-cells has no readable row yet" in detail


# ── the incident of 19 to 22 Dec, replayed: one web worker and the sweeper on one row, a clock that is told ──
def _replay(monkeypatch, db, *, web_version: str, sweeper_version: str, minutes: int = 90):
    """The board's word at every sweep, as the SWEEPER's check writes it: [(status, detail), …]."""
    import app.version as V
    from app.database import SessionLocal
    from app.models.platform import SystemSetting
    from app.services import snapshots as S

    clock = [NOW]
    monkeypatch.setattr(S, "time", SimpleNamespace(time=lambda: clock[0], perf_counter=real_time.perf_counter))
    monkeypatch.setattr(S, "_under_pytest", lambda: False)             # the production read path
    web = S.Snapshot("cells-5293", lambda db: {"n": 1}, ttl_s=600)
    sweeper = S.Snapshot("cells-5293", lambda db: {"n": 1}, ttl_s=600)
    monkeypatch.setattr(S, "registered", lambda: [sweeper])            # the sweeper's own registry
    due = []                                       # no thread: a started compute lands right after the call
    web._start_thread, sweeper._start_thread = (lambda: due.append(web)), (lambda: due.append(sweeper))
    proc = {"role": "sweeper", "started_at": NOW - 2 * DAY}            # up since 17 Dec

    def as_process(version, call):
        monkeypatch.setattr(V, "VERSION", version)
        s = SessionLocal()                                              # a request has its own session
        try:
            return call(s)
        finally:
            s.close()
            while due:
                due.pop()._compute_in_thread()                          # stores the row with this version

    board = []
    try:
        for step in range(minutes * 4):                                 # a desk request every 15 s
            clock[0] += 15
            if step % 4 == 0:                                           # a sweep a minute: warm, then the watchers
                as_process(sweeper_version, sweeper.warm)
                board.append(as_process(sweeper_version, lambda s: VS.check_snapshot_writers(s, clock[0], proc)[:2]))
            as_process(web_version, web.cached)
    finally:
        db.query(SystemSetting).filter_by(key=web.key).delete()
        db.commit()
    return board


def test_the_incident_replayed_is_red_stays_red_and_says_what_to_do(db, monkeypatch):
    board = _replay(monkeypatch, db, web_version="5.291", sweeper_version="5.290")
    words = [w for w, _ in board]
    first = words.index("RED")
    assert first <= 3, "the app's first own compute is seen within a few sweeps"
    assert set(words[first:]) == {"RED"}, "it must not flap green each time the sweeper overwrites the row"
    detail = board[-1][1]
    assert detail.startswith("sweeper 5.290 · TWO VERSIONS ARE RUNNING.")
    assert "`cells-5293` was written by version 5.291" in detail
    assert "restart app and sweeper together" in detail and "BOTH" in detail


def test_the_same_replay_on_one_version_is_green_throughout(db, monkeypatch):
    board = _replay(monkeypatch, db, web_version="5.292", sweeper_version="5.292")
    assert {w for w, _ in board} == {"GREEN"}, sorted({d for w, d in board if w != "GREEN"})[:2]


def test_a_split_that_ended_stops_being_red_after_three_quiet_ttls(db):
    """The app alone was restarted onto the sweeper's version: the sweeper's memory of the split must expire."""
    from app.services import snapshots

    proc = {"role": "sweeper", "started_at": NOW - 3 * DAY}
    cells = snapshots.get("lane-cells")
    rows = _u4_paste(NOW, hits=("5.292", 60))
    rows[cells.key] = _payload(NOW - 200, "5.291")                        # written by the OTHER version, while we ran
    with _stored(db, rows):
        assert VS.check_snapshot_writers(db, NOW, proc, "5.292")[0] == "RED"
    for after, word in ((60, "RED"), (3 * 600 - 260, "RED"), (3 * 600 - 140, "GREEN")):
        with _stored(db, _u4_paste(NOW + after, hits=("5.292", 60))):      # every row ours again and fresh
            assert VS.check_snapshot_writers(db, NOW + after, proc, "5.292")[0] == word, after


# ── the page: the sweeper's own report against the app that draws the line ──
@contextmanager
def _reports(db, sweep_age_min, writer_detail, writer_age_s):
    """Board rows as the sweeper would have left them; what was there before is put back."""
    from app.models.platform import EngineeringCheck as E

    now = datetime.now(timezone.utc)
    want = {"sweep_cadence": ("GREEN", "x", now - timedelta(minutes=sweep_age_min))}
    if writer_detail is not None:
        want[VS.NAME] = ("GREEN", writer_detail, now - timedelta(seconds=writer_age_s))
    names = ["sweep_cadence", VS.NAME]
    before = {r.name: (r.status, r.detail, r.last_run_at) for r in db.query(E).filter(E.name.in_(names)).all()}
    try:
        for name in names:
            row = db.query(E).filter_by(name=name).first()
            if name not in want:
                if row is not None:
                    db.delete(row)
                continue
            if row is None:
                row = E(name=name)
                db.add(row)
            row.status, row.detail, row.last_run_at = want[name]
        db.commit()
        yield
    finally:
        db.rollback()
        for name in names:
            row = db.query(E).filter_by(name=name).first()
            if name in before:
                if row is None:
                    row = E(name=name)
                    db.add(row)
                row.status, row.detail, row.last_run_at = before[name]
            elif row is not None:
                db.delete(row)
        db.commit()


def _line(db, monkeypatch, up_s, **kw):
    from app.services import sweeper
    from app.version import VERSION

    monkeypatch.setattr(VS, "process", lambda: {"role": "app", "started_at": real_time.time() - up_s})
    with _reports(db, **kw):
        return sweeper.process_status(db), VERSION


def test_the_sweeper_line_says_version_split_from_the_sweepers_own_report(db, monkeypatch):
    (word, colour, why), mine = _line(db, monkeypatch, 3 * DAY, sweep_age_min=1,
                                      writer_detail="sweeper 0.0.1 · every sweep-warmed row …", writer_age_s=40)
    assert (word, colour) == ("VERSION SPLIT", "red")
    assert f"the sweeper reports version 0.0.1 (40 s ago) and this app runs {mine}" in why and "BOTH" in why
    assert why.startswith("Restart app and sweeper together: ") and "it is sweeping: last report 1 min ago" in why


def test_the_same_version_reads_up_and_says_so(db, monkeypatch):
    from app.version import VERSION

    (word, colour, why), _ = _line(db, monkeypatch, 3 * DAY, sweep_age_min=1,
                                   writer_detail=f"sweeper {VERSION} · every sweep-warmed row …", writer_age_s=40)
    assert (word, colour) == ("UP", "green") and f"version {VERSION}, the same as this app" in why


@pytest.mark.parametrize("up_s,detail,age_s,said", [
    (200, "sweeper 0.0.1 · x", 100, "judged at its next report"),                    # the restart itself: both restarted 200 s ago
    (3 * DAY, "app 0.0.1 · x", 20, "written from a web worker"),                      # "Run checks now" from the page
    (3 * DAY, None, 0, "NOT REPORTED"),                                              # a sweeper without the check
    (3 * DAY, "sweeper 0.0.1 · x", 3600, "NOT REPORTED"),                             # … or one that stopped running it
    (120, None, 0, "not reported yet"),                                              # nothing has reported since the start
])
def test_no_split_is_claimed_without_a_fresh_report_from_the_sweeper_itself(db, monkeypatch, up_s, detail, age_s, said):
    (word, colour, why), _ = _line(db, monkeypatch, up_s, sweep_age_min=1, writer_detail=detail, writer_age_s=age_s)
    assert (word, colour) == ("UP", "green") and said in why, why


def test_a_silent_sweeper_is_stale_before_it_is_anything_else(db, monkeypatch):
    (word, colour, why), _ = _line(db, monkeypatch, 3 * DAY, sweep_age_min=45, writer_detail="sweeper 0.0.1 · x", writer_age_s=40)
    assert (word, colour) == ("STALE", "red") and "45 min ago" in why


def test_the_admin_pages_draw_the_split_in_red_and_count_it_as_bad(admin_client, db, monkeypatch):
    from app.routers import admin as A

    monkeypatch.setattr(VS, "process", lambda: {"role": "app", "started_at": real_time.time() - 3 * DAY})
    with _reports(db, sweep_age_min=1, writer_detail="sweeper 0.0.1 · every sweep-warmed row …", writer_age_s=40):
        row = {r["name"]: r for r in A._services_panel(db)["rows"]}["sweeper (own process)"]
        assert row["status"] == "VERSION SPLIT" and row["kind"] == "bad"
        home = admin_client.get("/admin")
        services = admin_client.get("/admin/services")
    assert home.status_code == 200 and services.status_code == 200
    m = re.search(r'<div[^>]*data-service="sweeper \(own process\)"[^>]*>.*?</div>', home.text, re.S)
    assert m and "VERSION SPLIT" in m.group(0), "the Server status panel carries the word on the sweeper's row"
    assert "Restart app and sweeper together: the sweeper reports version 0.0.1" in m.group(0), "inside the 170 characters it prints"
    assert "VERSION SPLIT" in services.text and "Restart app and sweeper together" in services.text


def test_the_check_is_on_the_board_writes_its_own_row_and_nothing_else(admin_client, db):
    from app.models.platform import EngineeringCheck, Incident, SystemSetting
    from app.services.engineering import CHECKS, run_checks
    from app.version import VERSION

    assert CHECKS[VS.NAME] is VS.check_snapshot_writers
    count = lambda: (db.query(Incident).count(), db.query(SystemSetting).count(), db.query(EngineeringCheck).filter(EngineeringCheck.name != VS.NAME).count())
    before = count()
    out = run_checks(db, only=VS.NAME)[VS.NAME]
    assert out["status"] in ("GREEN", "AMBER") and "check raised" not in out["detail"], out
    assert out["detail"].startswith(f"app {VERSION} · "), "run from a web process it says app, never sweeper"
    assert count() == before, "no incident, no settings row, no other check's row"
    assert VS.reported(db)["role"] == "app" and VS.reported(db)["version"] == VERSION
    page = admin_client.get("/admin/engineering")
    assert page.status_code == 200 and VS.NAME in page.text and f"app {VERSION} · " in page.text
    src = open(VS.__file__, encoding="utf-8").read()
    for word in (".add(", ".delete(", ".commit(", "subprocess", "os.system", "httpx", "requests"):
        assert word not in src, f"the gate reports; it does not {word}"


def test_this_process_is_named_by_how_it_was_started_and_its_container_start_is_read():
    p = VS.process()
    assert p["role"] == "app", "pytest is not `python -m app.sweeper_proc`"
    assert 0 < p["started_at"] <= real_time.time()
    main = SimpleNamespace(__spec__=SimpleNamespace(name="app.sweeper_proc"))
    import sys

    keep = sys.modules["__main__"]
    sys.modules["__main__"] = main
    try:
        assert VS.process()["role"] == "sweeper"
    finally:
        sys.modules["__main__"] = keep
