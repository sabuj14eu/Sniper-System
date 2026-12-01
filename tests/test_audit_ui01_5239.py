"""Audit UI-01 (v5.239) — the public /status page says only what a
heartbeat proves.

Before: the page printed `ServerNode.status` / `Broker.health`, stored
words nothing ever updates, so seed rows read "ok" forever under "driven
by service heartbeats". These tests RENDER the real route and read the
row each claim is about — a grep for a word would pass on the legend.
"""
import re
from datetime import datetime, timedelta, timezone

import pytest

from app.services import public_status
from app.services.engineering import HEARTBEAT_STALE_MIN
from app.services.freshness import INVALID, LIVE, STALE, UNKNOWN

NAMES = ("ui01-fresh", "ui01-stale", "ui01-never", "ui01-fresh-down")


def _row(html: str, attr: str, name: str) -> str:
    """The rendered HTML of ONE row, from its opening tag to the next row."""
    m = re.search(rf'<div[^>]*data-{attr}="{re.escape(name)}"[^>]*>(.*?)(?=<div[^>]*data-(?:node|broker)=|<h2|\Z)',
                  html, re.S)
    assert m, f"row {name!r} is not on the page"
    return m.group(0)


@pytest.fixture()
def rows(client):
    from app.database import SessionLocal
    from app.models.platform import ServerNode
    from app.models.user import utcnow

    db = SessionLocal()
    db.query(ServerNode).filter(ServerNode.name.in_(NAMES)).delete(synchronize_session=False)
    now = utcnow()
    db.add(ServerNode(name="ui01-fresh", role="app", status="ok",
                      last_heartbeat_at=now - timedelta(minutes=2)))
    db.add(ServerNode(name="ui01-stale", role="app", status="ok",
                      last_heartbeat_at=now - timedelta(hours=2, minutes=5)))
    db.add(ServerNode(name="ui01-never", role="app", status="ok", last_heartbeat_at=None))
    db.add(ServerNode(name="ui01-fresh-down", role="app", status="down",
                      last_heartbeat_at=now - timedelta(minutes=1)))
    db.commit()
    yield
    db.query(ServerNode).filter(ServerNode.name.in_(NAMES)).delete(synchronize_session=False)
    db.commit()
    db.close()


def test_seed_row_that_never_reported_reads_unknown_not_ok(client, rows):
    """(a) The seed node carries the stored word "ok" and no heartbeat."""
    from app.database import SessionLocal
    from app.models.platform import ServerNode

    db = SessionLocal()
    seed = db.query(ServerNode).filter_by(name="redis-1").first()
    assert seed is not None and seed.status == "ok" and seed.last_heartbeat_at is None, \
        "the seeder must not stamp a heartbeat nobody sent"
    db.close()

    html = client.get("/status").text
    for name in ("redis-1", "ui01-never"):
        row = _row(html, "node", name)
        assert f'data-state="{UNKNOWN}"' in row
        assert "no heartbeat reported" in row and ">UNKNOWN<" in row
        assert ">ok<" not in row and "emerald" not in row


def test_fresh_heartbeat_shows_the_reported_word(client, rows):
    """(b) Only a heartbeat inside the window lets the stored word through."""
    html = client.get("/status").text
    row = _row(html, "node", "ui01-fresh")
    assert f'data-state="{LIVE}"' in row and ">ok<" in row and "emerald" in row
    assert re.search(r"heartbeat [0-3] min ago", row)

    down = _row(html, "node", "ui01-fresh-down")
    assert f'data-state="{LIVE}"' in down and ">down<" in down and "emerald" not in down


def test_stale_heartbeat_reads_stale_with_its_age_not_ok(client, rows):
    """(c) status='ok', heartbeat 2 h old -> STALE (the audit's own test)."""
    row = _row(client.get("/status").text, "node", "ui01-stale")
    assert f'data-state="{STALE}"' in row and ">STALE<" in row
    assert "last heartbeat 2 h 5 min ago" in row and "UTC" in row and "health unknown" in row
    assert ">ok<" not in row and "emerald" not in row


def test_every_broker_reads_unknown(client, rows):
    """Broker has no heartbeat column: health='ok' proves nothing."""
    from app.database import SessionLocal
    from app.models.platform import Broker

    db = SessionLocal()
    brokers = db.query(Broker).filter_by(active=True).all()
    assert brokers and any(b.health == "ok" for b in brokers)
    names = [b.name for b in brokers]
    db.close()

    html = client.get("/status").text
    for name in names:
        row = _row(html, "broker", name)
        assert f'data-state="{UNKNOWN}"' in row and "no heartbeat reported" in row
        assert ">ok<" not in row and "emerald" not in row and " ms<" not in row


def test_page_states_its_window_and_time_and_drops_the_old_claim(client, rows):
    html = client.get("/status").text
    assert "Status is driven by service heartbeats" not in html
    assert f"in the last {HEARTBEAT_STALE_MIN} minutes" in html
    assert re.search(r"As of \d{4}-\d\d-\d\d \d\d:\d\d UTC", html)


def test_no_row_is_green_without_a_fresh_heartbeat(client, rows):
    """The invariant, over the whole page: green badge => LIVE row."""
    html = client.get("/status").text
    chunks = re.split(r'(?=<div[^>]*data-(?:node|broker)=")', html)[1:]
    assert len(chunks) >= 8
    for c in chunks:
        if "emerald" in c.split("<h2")[0]:
            assert f'data-state="{LIVE}"' in c


def test_judge_boundaries():
    now = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
    at = lambda **kw: now - timedelta(**kw)
    assert public_status.judge("ok", None, now)["state"] == UNKNOWN
    assert public_status.judge("ok", at(minutes=HEARTBEAT_STALE_MIN), now)["state"] == LIVE
    assert public_status.judge("ok", at(minutes=HEARTBEAT_STALE_MIN, seconds=30), now)["state"] == STALE
    # a naive stamp (sqlite hands them back naive) is read as UTC
    assert public_status.judge("ok", at(minutes=1).replace(tzinfo=None), now)["healthy"] is True
    # a clock in the future is not a fresh report
    fut = public_status.judge("ok", now + timedelta(hours=1), now)
    assert fut["state"] == INVALID and fut["healthy"] is False and fut["label"] != "ok"
    # a fresh heartbeat with no word is not "ok"
    assert public_status.judge(None, at(minutes=1), now)["label"] == "unknown"
    # 129 days old — production's seed rows
    old = public_status.judge("ok", at(days=129, hours=3), now)
    assert old["state"] == STALE and "129 d 3 h ago" in old["detail"] and old["healthy"] is False
