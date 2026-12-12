"""v5.236 — the sweep leaves the web workers (the 504s of 1 Dec 2026).

Witnessed on the box (runbook X1, X2): the worker that ran the sweep was at 100 % CPU and 2.3 GB after 26 minutes;
uvicorn's supervisor killed it for missing a 5 s health ping about eight times in six hours ("Waiting for child
process" / "Child process died"), and every kill dropped the requests it held. Laws under test:

- the sweep has a process of its own, whose loop survives a failed sweep and stops when told;
- the web service is configured NOT to sweep; the sweeper service is, with a memory limit and an init;
- both services name the same status file on the shared volume (the page reads what the sweep writes);
- a worker is not killed for a 5 s pause any more (the flag is in the image's command);
- the sweep notes its memory with its time, and the watcher prints which step gained it;
- the admin page's sweeper line comes from the sweep's own last report, never from a switch (Iron Rule 5).
"""
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml

from app import sweeper_proc as P
from app.database import SessionLocal
from app.models.platform import EngineeringCheck
from app.services import engineering, sweeper

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _schema(client):
    """The session's database is built by the `client` fixture."""


def test_the_loop_sweeps_survives_a_failed_sweep_and_stops_when_told():
    stop, calls = threading.Event(), []

    def once():
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("one bad sweep")
        if len(calls) == 3:
            stop.set()

    assert P.loop(stop, pause_s=0.01, once=once) == 3 and len(calls) == 3


def test_a_process_told_not_to_sweep_does_nothing():
    assert P.main() == 0                                   # conftest sets BB_SWEEPER_ENABLED=false


def test_compose_gives_the_sweep_its_own_bounded_service_and_the_web_workers_none():
    services = yaml.safe_load((ROOT / "docker-compose.yml").read_text())["services"]
    app, sw = services["app"], services["sweeper"]
    assert app["environment"]["BB_SWEEPER_ENABLED"] == "false" and sw["environment"]["BB_SWEEPER_ENABLED"] == "true"
    assert sw["command"] == ["python", "-m", "app.sweeper_proc"] and sw["init"] is True and sw["restart"] == "unless-stopped"
    assert sw["mem_limit"] == "3g" and "expose" not in sw and "ports" not in sw
    assert sw["environment"]["BB_DATABASE_URL"] == app["environment"]["BB_DATABASE_URL"]
    assert sw["environment"]["BB_FEED_STATE"] == app["environment"]["BB_FEED_STATE"]
    same = app["environment"]["BB_TERMINAL_STATUS_PATH"]
    assert sw["environment"]["BB_TERMINAL_STATUS_PATH"] == same and same.startswith("/srv/brotherbot/state/")
    assert "feedstate:/srv/brotherbot/state" in app["volumes"] and "feedstate:/srv/brotherbot/state" in sw["volumes"]


def test_the_image_no_longer_kills_a_worker_for_a_five_second_pause():
    cmd = [ln for ln in (ROOT / "Dockerfile").read_text().splitlines() if ln.startswith("CMD ")][-1]
    assert '"--timeout-worker-healthcheck", "30"' in cmd and '"--workers", "4"' in cmd


def test_the_sweep_notes_its_memory_and_the_watcher_prints_it():
    assert sweeper.rss_mb() > 1                              # Linux: this process's own resident memory, in MB
    with sweeper.timed(sample_s=0.01):
        blob = [bytearray(1024) for _ in range(20000)]       # about 20 MB, held while the sampler looks
        threading.Event().wait(0.08)
    last = dict(sweeper.LAST_SWEEP)
    assert last["rss_start_mb"] > 1 and last["rss_end_mb"] > 1 and isinstance(last["grew"], list)
    del blob
    db = SessionLocal()
    try:
        status, detail, _ = engineering.check_sweep_cadence(db)
    finally:
        db.close()
    assert status in ("GREEN", "AMBER") and "memory of the sweeping process" in detail and "gained while running" in detail


def test_the_admin_line_is_the_sweeps_own_report_never_a_switch():
    db = SessionLocal()
    row = db.query(EngineeringCheck).filter_by(name="sweep_cadence").first()
    made = row is None
    if made:
        row = EngineeringCheck(name="sweep_cadence", status="GREEN")
        db.add(row)
    keep = row.last_run_at
    now = datetime(2026, 12, 1, 13, 0, tzinfo=timezone.utc)
    try:
        row.last_run_at = None
        db.commit()
        assert sweeper.process_status(db, now)[0] == "UNKNOWN"
        row.last_run_at = now - timedelta(minutes=2)
        db.commit()
        word, colour, why = sweeper.process_status(db, now)
        assert (word, colour) == ("UP", "green") and "own process" in why
        row.last_run_at = now - timedelta(minutes=45)
        db.commit()
        word, colour, why = sweeper.process_status(db, now)
        assert (word, colour) == ("STALE", "red") and "45 min" in why
    finally:
        if made:
            db.delete(row)
        else:
            row.last_run_at = keep
        db.commit()
        db.close()
