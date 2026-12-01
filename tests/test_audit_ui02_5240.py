"""Audit UI-02 (v5.240) — the operator pages say only what a heartbeat
proves.

Before: /admin, /admin/servers and /admin/brokers printed
`ServerNode.status` / `Broker.health` through `status_badge` — stored
words nothing ever updates — so the operator's landing page was all
green from seed rows. They now go through `public_status.judge`, the
rule the public /status page got in 5.239 (UI-01): one truth system,
one window (`engineering.HEARTBEAT_STALE_MIN`).

These tests RENDER the real routes and read the row each claim is about.
"""
import re
from datetime import timedelta

import pytest

from app.services import public_status
from app.services.engineering import HEARTBEAT_STALE_MIN
from app.services.freshness import LIVE, STALE, UNKNOWN

NAMES = ("ui02-fresh", "ui02-stale", "ui02-never", "ui02-fresh-down")
NODE_PAGES = ("/admin", "/admin/servers")


def _row(html: str, attr: str, name: str) -> str:
    """The rendered HTML of ONE row, from its opening tag to the next row."""
    m = re.search(rf'<(?:div|tr)[^>]*data-{attr}="{re.escape(name)}"[^>]*>.*?'
                  rf'(?=<(?:div|tr)[^>]*data-(?:node|broker)=|</table>|<h3|\Z)', html, re.S)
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
    db.add(ServerNode(name="ui02-fresh", role="app", status="ok", metrics={"cpu": 11},
                      last_heartbeat_at=now - timedelta(minutes=2)))
    db.add(ServerNode(name="ui02-stale", role="app", status="ok", metrics={"cpu": 22},
                      last_heartbeat_at=now - timedelta(hours=2, minutes=5)))
    db.add(ServerNode(name="ui02-never", role="app", status="ok", metrics={"cpu": 33},
                      last_heartbeat_at=None))
    db.add(ServerNode(name="ui02-fresh-down", role="app", status="down",
                      last_heartbeat_at=now - timedelta(minutes=1)))
    db.commit()
    yield
    db.query(ServerNode).filter(ServerNode.name.in_(NAMES)).delete(synchronize_session=False)
    db.commit()
    db.close()


@pytest.mark.parametrize("path", NODE_PAGES)
def test_node_that_never_reported_reads_unknown_not_ok(admin_client, rows, path):
    """(a) stored word "ok", no heartbeat — the seed rows and a new one."""
    html = admin_client.get(path).text
    for name in ("redis-1", "ui02-never"):
        row = _row(html, "node", name)
        assert f'data-state="{UNKNOWN}"' in row
        assert ">UNKNOWN<" in row and "no heartbeat reported" in row
        assert ">ok<" not in row and "emerald" not in row


@pytest.mark.parametrize("path", NODE_PAGES)
def test_fresh_heartbeat_shows_the_reported_word(admin_client, rows, path):
    """(b) only a heartbeat inside the window lets the stored word through."""
    html = admin_client.get(path).text
    row = _row(html, "node", "ui02-fresh")
    assert f'data-state="{LIVE}"' in row and ">ok<" in row and "emerald" in row
    assert re.search(r"heartbeat [0-3] min ago", row)

    down = _row(html, "node", "ui02-fresh-down")
    assert f'data-state="{LIVE}"' in down and ">down<" in down and "emerald" not in down


@pytest.mark.parametrize("path", NODE_PAGES)
def test_stale_heartbeat_reads_stale_with_its_age_not_ok(admin_client, rows, path):
    """(c) status='ok', heartbeat 2 h old -> STALE with its age."""
    row = _row(admin_client.get(path).text, "node", "ui02-stale")
    assert f'data-state="{STALE}"' in row and ">STALE<" in row
    assert "last heartbeat 2 h 5 min ago" in row and "UTC" in row and "health unknown" in row
    assert ">ok<" not in row and "emerald" not in row


def test_servers_page_prints_year_and_utc_and_hides_unproven_metrics(admin_client, rows):
    """The audit's "07-25 10:00:00" read as recent: the stamp now carries
    its year and zone. Metrics are stored beside the word, so they follow
    the same rule — shown only with a heartbeat inside the window."""
    html = admin_client.get("/admin/servers").text
    stale = _row(html, "node", "ui02-stale")
    assert re.search(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC", stale)
    assert "cpu=22" not in stale
    assert "cpu=33" not in _row(html, "node", "ui02-never")
    assert "cpu=11" in _row(html, "node", "ui02-fresh")
    assert "Status comes from node heartbeats" not in html
    assert f"in the last {HEARTBEAT_STALE_MIN} minutes" in html
    assert re.search(r"As of \d{4}-\d\d-\d\d \d\d:\d\d UTC", html)


def test_dashboard_summary_is_counted_from_judged_states(admin_client, rows):
    """Every stored word on the page is "ok" except one "down"; the summary
    must count only what a fresh heartbeat proves."""
    from app.database import SessionLocal
    from app.models.platform import ServerNode

    db = SessionLocal()
    nodes = db.query(ServerNode).all()
    judged = public_status.judge_rows(nodes)["summary"]
    stored_ok = sum(1 for n in nodes if n.status == "ok")
    db.close()
    assert stored_ok > judged["healthy"], "the fixture must make the stored words disagree"

    html = admin_client.get("/admin").text
    m = re.search(r"<p[^>]*data-node-summary[^>]*>(.*?)</p>", html, re.S)
    assert m, "the dashboard carries no node summary"
    line = m.group(1)
    assert (f"{judged['healthy']} of {judged['total']} nodes reporting ok on a heartbeat "
            f"in the last {HEARTBEAT_STALE_MIN} min") in line
    assert f"{judged['stale']} STALE" in line and f"{judged['unknown']} UNKNOWN" in line
    assert judged["stale"] >= 1 and judged["unknown"] >= 6     # 5 seed nodes + ui02-never
    assert re.search(r"As of \d{4}-\d\d-\d\d \d\d:\d\d UTC", line)
    assert "emerald" not in line


def test_summary_counts_healthy_only_for_live_ok():
    from datetime import datetime, timezone
    from types import SimpleNamespace as N

    now = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
    ago = lambda **kw: now - timedelta(**kw)
    got = public_status.judge_rows([
        N(id=1, status="ok", last_heartbeat_at=ago(minutes=1)),
        N(id=2, status="down", last_heartbeat_at=ago(minutes=1)),
        N(id=3, status="ok", last_heartbeat_at=ago(minutes=HEARTBEAT_STALE_MIN, seconds=30)),
        N(id=4, status="ok", last_heartbeat_at=None),
        N(id=5, health="ok"),                                   # a Broker: no heartbeat column
    ], now)
    assert got["summary"] == {"total": 5, "healthy": 1, "live": 2, "stale": 1,
                              "unknown": 2, "invalid": 0}
    assert got["by_id"][5]["state"] == UNKNOWN and got["window_min"] == HEARTBEAT_STALE_MIN


def test_every_broker_reads_unknown_on_the_admin_page(admin_client, rows):
    """Broker has no heartbeat column: health='ok' proves nothing, and the
    stored latency is a seed-random number."""
    from app.database import SessionLocal
    from app.models.platform import Broker

    db = SessionLocal()
    brokers = db.query(Broker).all()
    assert brokers and any(b.health == "ok" and b.latency_ms for b in brokers)
    names = [b.name for b in brokers]
    db.close()

    html = admin_client.get("/admin/brokers").text
    for name in names:
        row = _row(html, "broker", name)
        assert f'data-state="{UNKNOWN}"' in row and ">UNKNOWN<" in row
        assert "no heartbeat reported" in row
        assert ">ok<" not in row and "emerald" not in row and " ms<" not in row
    assert "updated by monitoring agents" not in html
    assert "The platform receives no broker heartbeat" in html


@pytest.mark.parametrize("path", NODE_PAGES + ("/admin/brokers",))
def test_no_row_is_green_without_a_fresh_heartbeat(admin_client, rows, path):
    """The invariant, over each whole page: green badge => LIVE row."""
    html = admin_client.get(path).text
    chunks = re.split(r'(?=<(?:div|tr)[^>]*data-(?:node|broker)=")', html)[1:]
    assert len(chunks) >= 3
    for c in chunks:
        if "emerald" in re.split(r"</table>|<h3", c)[0]:
            assert f'data-state="{LIVE}"' in c


def test_pages_agree_with_the_public_status_page(client, admin_client, rows):
    """One truth system: the same node carries the same state everywhere."""
    pub = client.get("/status").text
    for path in NODE_PAGES:
        adm = admin_client.get(path).text
        for name in NAMES + ("redis-1",):
            state = re.search(rf'data-node="{name}" data-state="(\w+)"', pub).group(1)
            assert f'data-node="{name}" data-state="{state}"' in adm
