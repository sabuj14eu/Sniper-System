"""5.267 — THE MAINTENANCE GATE NEVER ASKS THE DATABASE ON THE EVENT LOOP.

8 Dec 2026, 18:20–18:27 UTC: 1,073 `QueuePool limit of size 5 overflow 10 reached` lines, `/readyz` answering 500
eighteen times, the app's throughput falling from about 600 requests a minute to 48 with four workers (blocks W13,
W14, W15). Reproduced on a throwaway Postgres: sixty ordinary requests take 2.1 s; the same sixty with ONE `/readyz`
in the middle take 31.9 s, and seventeen are refused.

The cause: `maintenance_gate` is an `async` middleware and it opened a session and ran a query right there — on the
event loop. When every connection of the worker's pool is checked out, that call waits for one; but a connection is
given back by a request's teardown, and the teardown is scheduled BY THE LOOP THE CALL IS BLOCKING. So the wait can
only end at the pool's 30 s timeout, and for those 30 s the whole worker answers nobody.

The test is the property, not the incident: whatever thread reads the flag, it is not the thread that runs the loop.
"""
from __future__ import annotations

import asyncio

import pytest


@pytest.fixture()
def where_the_flag_is_read(monkeypatch):
    """Wrap `app.main.SessionLocal`: each call records whether an event loop is running in the calling thread."""
    import app.main as main

    seen: list[bool] = []
    real = main.SessionLocal

    def spy(*a, **kw):
        try:
            asyncio.get_running_loop()
            seen.append(True)              # on the event loop
        except RuntimeError:
            seen.append(False)             # in a worker thread
        return real(*a, **kw)

    monkeypatch.setattr(main, "SessionLocal", spy)
    return seen


def test_the_gate_reads_the_flag_in_a_worker_thread(client, where_the_flag_is_read):
    r = client.get("/readyz")
    assert r.status_code == 200
    assert where_the_flag_is_read, "the gate (or /readyz itself) must have opened a session"
    assert not any(where_the_flag_is_read), "a session was opened on the event loop"


def test_an_ordinary_page_reads_the_flag_in_a_worker_thread(client, where_the_flag_is_read):
    client.get("/")
    assert where_the_flag_is_read and not any(where_the_flag_is_read)


def test_an_exempt_path_still_does_not_read_the_flag(client, where_the_flag_is_read):
    client.get("/api/v1/market/instruments")          # 401 without a key; `/api/` is exempt from the gate
    assert where_the_flag_is_read == []


def test_maintenance_mode_still_closes_the_site_and_keeps_admin_open(client):
    """The behaviour the gate exists for is unchanged: on -> 503 for a page at once, never for /admin or /api/."""
    from app.database import SessionLocal
    from app.models.platform import SystemSetting

    db = SessionLocal()
    row = db.query(SystemSetting).filter_by(key="maintenance_mode").first()
    before = row.value if row else None
    if row is None:
        row = SystemSetting(key="maintenance_mode", value="on")
        db.add(row)
    else:
        row.value = "on"
    db.commit()
    try:
        r = client.get("/")
        assert r.status_code == 503 and "under maintenance" in r.text
        assert client.get("/login").status_code != 503
        assert client.get("/api/v1/market/instruments").status_code == 401
    finally:
        if before is None:
            db.delete(row)
        else:
            row.value = before
        db.commit()
        db.close()
    assert client.get("/").status_code != 503
