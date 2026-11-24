"""v5.225 — what the first PRODUCTION run of the verification tools found, each as a test.

Shyam ran `scripts.security_verify`, `scripts.health_report` and `scripts.candle_report` on the box on 2026-11-24
and pasted every line. The pastes showed two kinds of thing:

  real faults .... the box runs BB_ENV=development; FastAPI's /redoc and /openapi.json answered 200 in production
                   too (only Swagger was ever switched off); four workers raced each other creating the new table;
                   both hunter containers print "unhealthy" from a healthcheck they cannot answer.
  the tools' own . three security checks that passed BECAUSE the box was in development (`or not is_production`);
                   eleven correct BUY signals called wrong because tp2 = 0.0 was read as a price; "the sweep loop is
                   stopped" said on ONE reading of eight minutes.

A verification tool that passes for the wrong reason, or fails for the wrong reason, is worse than none: it is
read as evidence. Each of the seven is pinned here. (The candle report's four are in test_candle_report_5225.)
"""
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.database import SessionLocal

ROOT = Path(__file__).resolve().parent.parent


def _health(capsys):
    from scripts import health_report as hr

    hr.RESULTS.clear()
    hr.FAILS.clear()
    code = hr.main([])
    return code, capsys.readouterr().out, list(hr.FAILS)


# ── the three checks that could not say no ────────────────────────────────────────────────────────────

def test_the_three_environment_checks_fail_in_a_development_environment(client, capsys):
    """This test suite IS a development environment, exactly as the box was. On the box these three lines read
    PASS. They must read FAIL here, by what an anonymous reader is actually served."""
    from scripts import security_verify as sv

    sv.RESULTS.clear()
    sv.FAILS.clear()
    sv.main([])
    out = capsys.readouterr().out
    assert re.search(r"FAIL\s+/metrics is not open to an anonymous reader — HTTP 200", out)
    assert re.search(r"FAIL\s+the application sends the HTTPS-only header", out)
    served = re.search(r"FAIL\s+no map of the platform's routes is served .* SERVED: (\{.*?\})", out)
    assert served and all(p in served.group(1) for p in ("/api/docs", "/redoc", "/openapi.json"))
    assert "or not s.is_production" not in (ROOT / "scripts" / "security_verify.py").read_text()


def test_production_serves_no_map_of_itself_and_closes_metrics(tmp_path):
    """Asked of the app itself, in a process of its own (the settings are read once per process): with
    BB_ENV=production none of the three documents exists, /metrics refuses a stranger and the HTTPS-only header is
    sent. Before 5.225 the second and third answered 200 with every route of the platform."""
    code = (
        "from fastapi.testclient import TestClient\n"
        "from app.main import app\n"
        "c = TestClient(app, base_url='https://testserver')\n"
        "print({p: c.get(p, follow_redirects=False).status_code for p in ('/api/docs', '/redoc', '/openapi.json', '/metrics')})\n"
        "print('hsts', 'strict-transport-security' in {k.lower() for k in c.get('/login').headers})\n"
    )
    out = {}
    for env in ("production", "development"):
        r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=180, env={
            **os.environ, "BB_ENV": env, "BB_SECRET_KEY": "k" * 48, "BB_SWEEPER_ENABLED": "false",
            "BB_DATABASE_URL": f"sqlite:///{tmp_path / (env + '.db')}"})
        assert r.returncode == 0, r.stderr[-800:]
        out[env] = r.stdout
    assert "{'/api/docs': 404, '/redoc': 404, '/openapi.json': 404, '/metrics': 401}" in out["production"]
    assert "hsts True" in out["production"]
    assert "'/openapi.json': 200" in out["development"]                 # the control: it is the mode that closes them


# ── the health report's own two false verdicts ────────────────────────────────────────────────────────

def test_a_second_target_stored_as_zero_is_no_target_not_a_wrong_one(client, capsys):
    """The brain sends tp2 0.0 for a single-target signal. Production: "11 do NOT" — every one a BUY with its stop
    below and its target above. A stop on the wrong side must still be counted (test_security_verify_5225)."""
    from app.models.trading import Signal

    def wrong(out):
        m = re.search(r"(\d+) signals carry all three levels; (\d+) have the stop", out)
        return int(m.group(1)) - int(m.group(2))

    before = wrong(_health(capsys)[1])
    db = SessionLocal()
    rows = [Signal(signal_id="FINAL-TP2-ZERO-B", system="v18", symbol="GOLD", direction="BUY", entry=100.0, sl=99.0, tp1=101.5,
                   tp2=0.0, status="approved", created_at=datetime.now(timezone.utc)),
            Signal(signal_id="FINAL-TP2-ZERO-S", system="v18", symbol="GOLD", direction="SELL", entry=100.0, sl=101.0, tp1=98.5,
                   tp2=0.0, status="approved", created_at=datetime.now(timezone.utc)),
            Signal(signal_id="FINAL-TP2-BEHIND", system="v18", symbol="GOLD", direction="BUY", entry=100.0, sl=99.0, tp1=102.0,
                   tp2=101.0, status="approved", created_at=datetime.now(timezone.utc))]
    db.add_all(rows)
    db.commit()
    try:
        out = _health(capsys)[1]
        assert wrong(out) == before + 1                                  # only the real one: a second target BEHIND the first
        assert "FINAL-TP2-BEHIND" in out and "FINAL-TP2-ZERO" not in out
    finally:
        for r in rows:
            db.delete(r)
        db.commit()
        db.close()


@pytest.mark.parametrize("minutes, verdict, words", [
    (2, "PASS", None),
    (8, "WARN", "ONE reading cannot say which"),                         # what production read: a slow sweep or a stopped one
    (45, "FAIL", "the sweep loop is stopped"),
])
def test_one_reading_of_the_sweeper_is_not_called_a_stopped_loop(client, capsys, minutes, verdict, words):
    from app.models.platform import EngineeringCheck

    db = SessionLocal()
    rows = db.query(EngineeringCheck).all()
    made = None
    if not rows:
        made = EngineeringCheck(name="final-check-probe", status="GREEN", detail="probe")
        db.add(made)
        rows = [made]
    saved = {c.id: c.last_run_at for c in rows if c.id}
    try:
        for c in rows:
            c.last_run_at = datetime.now(timezone.utc) - timedelta(minutes=minutes)
        db.commit()
        _, out, fails = _health(capsys)
        line = next(ln for ln in out.splitlines() if "the sweeper's watchers last recorded" in ln)
        assert line.split()[0] == verdict, line
        assert (words is None) or words in line
        assert any("sweeper's watchers" in f for f in fails) == (verdict == "FAIL")
    finally:
        for c in rows:
            if made is not None and c is made:
                db.delete(c)
            else:
                c.last_run_at = saved.get(c.id)
        db.commit()
        db.close()


def test_a_hunter_is_judged_by_its_own_heartbeats(client, capsys):
    """`docker compose ps` said "unhealthy" for both hunters; that label is an HTTP question put to a process with no
    HTTP. The report reads what each one wrote: a completed job in 24 h passes, a newest job that failed does not."""
    from cryptohunter.models import ChHeartbeat

    db = SessionLocal()
    db.query(ChHeartbeat).delete()
    db.commit()
    now = datetime.now(timezone.utc)
    try:
        assert re.search(r"NOT TESTED Crypto Hunter: no heartbeat was ever written .*BB_CRYPTOHUNTER_ENABLED", _health(capsys)[1])
        db.add(ChHeartbeat(job="scan", status="COMPLETE", started_at=now - timedelta(minutes=20), finished_at=now - timedelta(minutes=19)))
        db.commit()
        assert re.search(r"PASS\s+Crypto Hunter: newest job scan COMPLETE 20 min ago", _health(capsys)[1])
        db.add(ChHeartbeat(job="scan", status="FAILED", started_at=now - timedelta(minutes=3), note="provider timeout: api down"))
        db.commit()
        out = _health(capsys)[1]
        assert re.search(r"WARN\s+Crypto Hunter: newest job scan FAILED 3 min ago \(provider timeout: api down\)", out)
        assert "last COMPLETE 20 min ago" in out
    finally:
        db.query(ChHeartbeat).delete()
        db.commit()
        db.close()


# ── the start-up race, the hunters' label, the Caddyfile ──────────────────────────────────────────────

def test_a_worker_that_loses_the_table_creation_race_asks_again(monkeypatch):
    """Four workers, one new table (5.224): PostgreSQL refused the slower CREATE on its own catalogue and that worker
    died at import. The loser now asks again — the table is there, the second pass creates nothing. A SECOND failure
    is not a race and is raised."""
    from sqlalchemy.exc import IntegrityError

    from app import database

    calls = []

    def lose_once(bind=None, **kw):
        calls.append(1)
        if len(calls) == 1:
            raise IntegrityError("CREATE TABLE", {}, Exception('duplicate key value violates unique constraint "pg_type_typname_nsp_index"'))

    monkeypatch.setattr(database.Base.metadata, "create_all", lose_once)
    database.init_db()
    assert len(calls) == 2

    def lose_always(bind=None, **kw):
        raise IntegrityError("CREATE TABLE", {}, Exception("not a race"))

    monkeypatch.setattr(database.Base.metadata, "create_all", lose_always)
    with pytest.raises(IntegrityError):
        database.init_db()


def test_the_hunters_carry_no_healthcheck_they_cannot_answer():
    import yaml

    services = yaml.safe_load((ROOT / "docker-compose.yml").read_text())["services"]
    assert "/readyz" in (ROOT / "Dockerfile").read_text()               # the image's question is an HTTP one …
    for name in ("stockhunter", "cryptohunter"):
        assert services[name]["command"][-1].endswith(".run")           # … and these serve none
        assert services[name]["healthcheck"] == {"disable": True}, name
    assert "healthcheck" not in services["app"]                          # the app keeps the image's own: it does serve /readyz


def test_the_caddyfile_in_the_repository_is_the_one_on_the_box():
    """`git status` on the box showed the Caddyfile modified since 6 Nov: the Terminal's setup script had inserted its
    route. The repository now holds those five lines, byte for byte (tabs), so the checkout is clean and a later
    change to the file cannot be refused or silently lost. Blob efd83f8 is what the box's `git diff` printed."""
    text = (ROOT / "Caddyfile").read_text()
    block = ('\tredir /terminal /terminal/ 301\n\thandle_path /terminal/* {\n\t\treverse_proxy signalmesh-terminal:8090\n'
             '\t\theader Cache-Control "no-store"\n\t}\n')
    assert block in text and text.index(block) < text.index("\treverse_proxy app:8000")
    ignored = (ROOT / ".gitignore").read_text()
    assert ".env.bak*" in ignored and "*.bak.[0-9]*" in ignored          # the box's two stray copies are never added by accident
