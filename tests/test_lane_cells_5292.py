"""v5.292 — WHO REFRESHES THE HISTORY CELLS. The desk says "history cells computed N min ago off the page
(lane-cells-v1); refreshed about every 10 minutes, fresh for 30".

Witnessed on the box, 22 Dec 2026 about 18:50 UTC (platform 5.291, the Terminal's acceptance run): N was 14 to 20,
and two reads of one symbol seconds apart gave different N, in both directions.

Read in the code, then shown here:

- the cells are a `snapshots.Snapshot`: each process keeps its OWN copy in memory and shares it through ONE
  `system_settings` row. A web worker looks at the row only when its own copy is older than the TTL (600 s), and
  computes for itself when its copy passes twice the TTL (1200 s = the 20 minutes);
- "refreshed about every 10 minutes" is the SWEEPER's schedule (`warm_all`), and `warm_all` warms what is
  REGISTERED in the sweeper's process. `lane_cells` registers itself when it is imported, and since 5.236 (the
  sweep in its own process) nothing in a sweep imported it on purpose — only by the accident of a sweep step
  reaching `desk.lane_history`. The fix is one import in a named list (`sweeper.register_warmed_snapshots`);
- a row written by another code version is never served (5.144). So when `app` and `sweeper` run different
  versions, the web workers cannot read what the sweeper refreshes: the same 20 minutes, with a refresh running.

No number is moved: the TTL is 600 s, a cell is fresh for 1800 s, the rule is `lane-cells-v1`, the sentence is the same.
"""
from __future__ import annotations

import inspect
import json
import os
import pathlib
import subprocess
import sys
import time as real_time
from types import SimpleNamespace

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
WARMED_BY_THE_SWEEP = {"early-move", "evidence-lab", "hits-14", "macro-engine", "lane-cells", "lane-cells-v2"}
# A module that declares a sweep-warmed snapshot and is NOT in the sweep's list, with the reason. `source-cards`
# has the same fault as the cells had (0 computes in the sweeper's log, SW3 paste of 6 Dec 2026); adding it is a
# standing load on the sweeper that nobody has decided — reported on 22 Dec 2026, not built.
NOT_REGISTERED_ON_PURPOSE = {"source_cards": "reported 22 Dec 2026, not decided: a new standing load on the sweeper"}


def test_a_process_that_only_sweeps_registers_the_history_cells():
    """The sweeper's own situation: a fresh interpreter that never imported `app.main`. Before 5.292 its registry
    held four snapshots after the sweep's imports, and neither `lane-cells` nor `lane-cells-v2`."""
    code = ("import json, sys; import app.sweeper_proc; from app.services import sweeper, snapshots as S; "
            "sweeper.register_warmed_snapshots(); "
            "print(json.dumps({'warmed': sorted(s.name for s in S.registered() if s.warm_in_sweep), "
            "'web_app_imported': 'app.main' in sys.modules}))")
    env = {k: v for k, v in os.environ.items() if k != "PYTEST_CURRENT_TEST"}
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, timeout=180)
    assert out.returncode == 0, out.stderr[-600:]
    got = json.loads(out.stdout.strip().splitlines()[-1])
    assert got["web_app_imported"] is False, "this must be the sweeper's situation, not a web worker's"
    assert set(got["warmed"]) >= WARMED_BY_THE_SWEEP, got["warmed"]


def test_the_sweep_registers_before_it_warms_and_the_list_names_every_warmed_snapshot():
    from app.services import sweeper

    sweep = inspect.getsource(sweeper.run_sweep)
    assert 0 < sweep.index("register_warmed_snapshots()") < sweep.index("warm_all(db)")
    listed = inspect.getsource(sweeper.register_warmed_snapshots)
    declared = set()
    for path in sorted((ROOT / "app/services").glob("*.py")):
        text = path.read_text()
        if path.stem not in ("snapshots", "control_checks") and ("warm_in_sweep=True" in text or "warm_in_sweep=(" in text):
            declared.add(path.stem)
    assert {"lane_cells", "early_move", "evidence_lab", "hits_snapshot", "macro_engine_snapshot"} <= declared
    for module in sorted(declared):
        imported = f"import app.services.{module} " in listed or f"from app.services import {module} " in listed
        if module in NOT_REGISTERED_ON_PURPOSE:
            assert not imported, f"{module} is registered now: take it out of NOT_REGISTERED_ON_PURPOSE"
        else:
            assert imported, f"{module} declares a sweep-warmed snapshot the sweeper never registers"


def test_no_number_and_no_word_of_the_sentence_moved():
    from app.services import lane_cells

    assert lane_cells.TTL_S == 600 and lane_cells.FRESH_FOR_S == 1800 and lane_cells.RULE == "lane-cells-v1"
    assert lane_cells.CELLS.ttl_s == lane_cells.PLANS.ttl_s == 600
    assert lane_cells.CELLS.warm_in_sweep is True and lane_cells.PLANS.warm_in_sweep is True
    desk = (ROOT / "app/services/desk.py").read_text()
    assert '" off the page (lane-cells-v1); refreshed about every 10 minutes, fresh for 30")' in desk


# ── the witnessed numbers, from the class itself: one web worker and the sweeper on one row, a clock that is told ──
def _run(monkeypatch, *, sweeper_warms: bool, web_version: str, sweeper_version: str, minutes: int = 90):
    """(the oldest copy the web worker served in seconds, the computes the WEB worker had to do itself)."""
    import app.version as V
    from app.database import SessionLocal
    from app.models.platform import SystemSetting
    from app.services import snapshots as S

    clock = [1_800_000_000.0]
    monkeypatch.setattr(S, "time", SimpleNamespace(time=lambda: clock[0], perf_counter=real_time.perf_counter))
    monkeypatch.setattr(S, "_under_pytest", lambda: False)             # the production read path
    web_computes = []
    web = S.Snapshot("cells-5292", lambda db: web_computes.append(1) or {"n": 1}, ttl_s=600)
    sweeper = S.Snapshot("cells-5292", lambda db: {"n": 1}, ttl_s=600)
    due = []                                       # no thread: a started compute lands right after the call
    web._start_thread, sweeper._start_thread = (lambda: due.append(web)), (lambda: due.append(sweeper))

    def as_process(version, call):
        monkeypatch.setattr(V, "VERSION", version)
        db = SessionLocal()                                             # a request has its own session
        try:
            return call(db)
        finally:
            db.close()
            while due:
                due.pop()._compute_in_thread()                          # stores the row with this version

    oldest = 0
    try:
        if sweeper_warms:
            as_process(sweeper_version, sweeper.warm)
        for step in range(minutes * 4):                                 # a desk request every 15 s
            clock[0] += 15
            if sweeper_warms and step % 4 == 0:                         # a sweep a minute
                as_process(sweeper_version, sweeper.warm)
            got = as_process(web_version, web.cached)
            if got is not None:
                oldest = max(oldest, got["snap_age_s"])
    finally:
        db = SessionLocal()
        db.query(SystemSetting).filter_by(key=web.key).delete()
        db.commit()
        db.close()
    return oldest, len(web_computes)


@pytest.fixture()
def schema(client):
    """The session's database is built by the `client` fixture."""


def test_with_the_sweeper_warming_them_the_cells_are_about_ten_minutes_old_at_most(schema, monkeypatch):
    oldest, web_computes = _run(monkeypatch, sweeper_warms=True, web_version="5.292", sweeper_version="5.292")
    assert oldest <= 600 + 60 + 15 + 15, oldest       # the TTL, one sweep, one look at the row, one request
    assert web_computes == 0, "the web worker serves what the sweeper computed"


def test_with_nobody_warming_them_a_web_worker_waits_twenty_minutes_and_computes_for_itself(schema, monkeypatch):
    """The cells before 5.292, until a sweep happened to import them: the 14 to 20 minutes of 22 Dec."""
    oldest, web_computes = _run(monkeypatch, sweeper_warms=False, web_version="5.292", sweeper_version="5.292")
    assert 1200 <= oldest <= 1200 + 30 and web_computes >= 4, (oldest, web_computes)


def test_a_sweeper_of_another_version_refreshes_a_row_the_web_worker_cannot_read(schema, monkeypatch):
    """The box from 19 to 22 Dec: app 5.291, sweeper 5.290 (the update restarted `app` only). The refresh runs
    every ten minutes and the page is twenty minutes old all the same. NOT changed here: a row of another
    version stays unread (5.144). `app` and `sweeper` are restarted together."""
    oldest, web_computes = _run(monkeypatch, sweeper_warms=True, web_version="5.291", sweeper_version="5.290")
    assert 1200 <= oldest <= 1200 + 30 and web_computes >= 4, (oldest, web_computes)
