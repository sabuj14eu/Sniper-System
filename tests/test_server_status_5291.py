"""v5.291 — the admin dashboard's "Server status" panel lists the services that really run.

Shyam, 19 Dec 2026, reading the panel on the box: "0 of 5 nodes reporting ok on a heartbeat … 5 STALE … but system
maybe working". The five rows were the development seeder's (run once on 2026-07-25 17:51 UTC); no code path writes
a node heartbeat. What is held here: the panel reads the Service Map's own rows (one truth, two pages), it counts a
row by what its evidence says and never calls a row without a health signal "up", a stale sweeper or hunter is not
green, and the registered node rows are still on the page, judged as the audit correction UI-02 left them.
"""
from __future__ import annotations

import re
from datetime import timedelta

import pytest

from app.routers import admin as A


@pytest.fixture()
def db(client):
    from app.database import SessionLocal

    s = SessionLocal()
    yield s
    s.rollback()
    s.close()


def _panel_row(html: str, name: str) -> str:
    m = re.search(rf'<div[^>]*data-service="{re.escape(name)}"[^>]*>.*?</div>', html, re.S)
    assert m, f"the panel carries no row for {name}"
    return m.group(0)


def test_the_panel_lists_the_service_maps_rows_and_counts_them(admin_client, db):
    panel = A._services_panel(db)
    names = [r["name"] for r in panel["rows"]]
    for must in ("app (FastAPI)", "db (Postgres 16)", "redis", "sweeper (own process)", "cryptohunter (own process)",
                 "stockhunter (own process)", "sniper-bot.service (v7)", "v18 council brain"):
        assert must in names
    assert panel["read"] and panel["total"] == len(names) == panel["up"] + panel["no_signal"] + panel["bad"]
    html = admin_client.get("/admin").text
    line = re.search(r"<p[^>]*data-service-summary[^>]*>(.*?)</p>", html, re.S).group(1)
    assert re.search(r"\d+ of %d services show a live signal now" % panel["total"], line)
    assert re.search(r"As of \d{4}-\d\d-\d\d \d\d:\d\d UTC", line)
    for name in names:
        assert f'data-service="{name}"' in html
    assert 'href="/admin/services"' in html
    # one truth, two pages: the map itself carries the same names
    page = admin_client.get("/admin/services").text
    for name in ("cryptohunter (own process)", "stockhunter (own process)", "sweeper (own process)"):
        assert name in page


def test_a_row_without_a_health_signal_is_never_counted_or_painted_as_up(admin_client, db):
    rows = {r["name"]: r for r in A._services_panel(db)["rows"]}
    assert rows["redis"]["status"] == "NOT CONSUMED" and rows["redis"]["kind"] == "no_signal"
    assert rows["nginx (host)"]["kind"] == "no_signal"
    assert rows["app (FastAPI)"]["kind"] == "up" and rows["db (Postgres 16)"]["kind"] == "up"
    intended = rows["NSSM service BrotherBotReporter"]
    assert intended["color"] == "green" and intended["kind"] == "no_signal", "a dated record is not a signal read now"
    html = admin_client.get("/admin").text
    for name in ("redis", "nginx (host)", "NSSM service BrotherBotReporter"):
        assert "emerald" not in _panel_row(html, name)
    assert "emerald" in _panel_row(html, "app (FastAPI)")
    for name, r in rows.items():           # the invariant over the whole panel: green on the page => kind "up"
        assert ("emerald" in _panel_row(html, name)) == (r["kind"] == "up"), name


def test_the_sweeper_is_judged_by_its_own_last_report(db):
    from app.models.platform import EngineeringCheck
    from app.models.user import utcnow
    from app.services.sweeper import SWEEP_STALE_MIN

    row = db.query(EngineeringCheck).filter_by(name="sweep_cadence").first()
    if row is None:
        row = EngineeringCheck(name="sweep_cadence")
        db.add(row)
    row.last_run_at = utcnow() - timedelta(minutes=1)
    db.flush()
    s = {r["name"]: r for r in A._services_panel(db)["rows"]}["sweeper (own process)"]
    assert s["status"] == "UP" and s["kind"] == "up"
    row.last_run_at = utcnow() - timedelta(minutes=SWEEP_STALE_MIN + 5)
    db.flush()
    s = {r["name"]: r for r in A._services_panel(db)["rows"]}["sweeper (own process)"]
    assert s["status"] == "STALE" and s["kind"] == "bad" and "min ago" in s["why"]


def test_a_hunter_is_judged_by_the_heartbeat_rows_it_writes(db):
    from cryptohunter.models import ChHeartbeat
    from app.models.user import utcnow

    db.query(ChHeartbeat).delete()
    db.flush()
    word, colour, why = A._hunter_line(db, "crypto")
    assert word == "STALE" or word == "UNKNOWN"
    assert colour == "red" and ("never wrote a heartbeat" in why)
    now = utcnow()
    db.add(ChHeartbeat(job="scan", started_at=now - timedelta(minutes=2), finished_at=now - timedelta(minutes=1), status="COMPLETE"))
    db.flush()
    word, colour, why = A._hunter_line(db, "crypto")
    assert (word, colour) == ("LIVE", "green") and "last scan heartbeat 1 min ago (COMPLETE)" in why
    db.query(ChHeartbeat).delete()
    db.add(ChHeartbeat(job="scan", started_at=now - timedelta(hours=5), finished_at=now - timedelta(hours=5), status="COMPLETE"))
    db.flush()
    word, colour, why = A._hunter_line(db, "crypto")
    assert (word, colour) == ("STALE", "red") and "300 min ago" in why
    assert A._hunter_line(db, "stock")[0] in ("LIVE", "IDLE", "STALE", "UNKNOWN")


def test_a_stale_reporter_is_stale_on_the_panel_whatever_colour_the_map_gives_it(monkeypatch, db):
    def fake(_db):
        row = lambda name, status, color: {"name": name, "owner": "", "purpose": "", "depends": "", "status": status, "color": color, "why": "w", "action": "keep"}
        return {"platform_rows": [row("a", "UP", "green")], "bots_rows": [row("b", "QUIET", "yellow"), row("c", "NEVER SEEN", "red")],
                "vps_rows": [row("d", "STALE", "yellow"), row("e", "INTENDED", "green"), row("f", "NOT EXPECTED", "slate")], "conflicts": [], "guarantees": []}
    monkeypatch.setattr(A, "_service_map", fake)
    p = A._services_panel(db)
    assert {r["name"]: r["kind"] for r in p["rows"]} == {"a": "up", "b": "no_signal", "c": "bad", "d": "bad", "e": "no_signal", "f": "no_signal"}
    assert (p["up"], p["no_signal"], p["bad"], p["total"]) == (1, 3, 2, 6)
    assert [r["box"] for r in p["rows"]] == ["platform stack", "trading brains", "trading brains", "Windows VPS", "Windows VPS", "Windows VPS"]


def test_a_panel_that_cannot_be_read_says_so_and_claims_nothing(monkeypatch, admin_client, db):
    def boom(_db):
        raise RuntimeError("no")
    monkeypatch.setattr(A, "_service_map", boom)
    p = A._services_panel(db)
    assert p["read"] is False and p["rows"] == [] and p["up"] == 0 and "RuntimeError" in p["why"]
    html = admin_client.get("/admin")
    assert html.status_code == 200
    line = re.search(r"<p[^>]*data-service-summary[^>]*>(.*?)</p>", html.text, re.S).group(1)
    assert "NOT READ" in line and "Nothing is claimed" in line and "data-service=" not in html.text


def test_the_registered_node_rows_are_still_there_named_for_what_they_are(admin_client):
    html = admin_client.get("/admin").text
    fold = re.search(r"<details.*?</details>", html, re.S).group(0)
    assert "a list, not a status" in fold and "Nothing on the platform writes a node heartbeat" in fold
    assert "data-node-summary" in fold and 'data-node="redis-1"' in fold and 'href="/admin/servers"' in fold
    assert html.index("data-service-summary") < html.index("data-node-summary")
