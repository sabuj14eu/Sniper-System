"""v5.26 — code ahead of its migration is DOWN, not degraded.

`create_all` creates missing tables and never adds a column to an
existing one, so a deploy without its ALTER starts clean, serves 200s
and fails below the fold. The guard measures the live schema against the
models at startup; a missing column makes every request 503 WITH the
table.column and the ALTER; /healthz stays 200; a missing index is
DEGRADED (rows answer, a guarantee is absent).
"""
import os
import tempfile

from sqlalchemy import create_engine, text


def _fresh_engine():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    eng = create_engine(f"sqlite:///{path}")
    from app.database import Base
    from app import models  # noqa: F401

    Base.metadata.create_all(eng)
    return eng, path


def test_a_complete_schema_reads_match_and_is_measured_not_assumed():
    from app.services.schema_guard import MATCH, check_schema

    eng, path = _fresh_engine()
    try:
        r = check_schema(eng)
        assert r["state"] == MATCH, r
        assert r["checked_tables"] > 40 and r["checked_columns"] > 400
        assert r["missing_columns"] == [] and r["ddl"] == []
    finally:
        eng.dispose()
        os.remove(path)


def test_a_missing_column_is_down_and_names_the_alter():
    """The v5.00 shape: `signals.fired_at` shipped in code before the
    Postgres ALTER ran. Reproduced by dropping the column."""
    from app.services.schema_guard import DOWN, check_schema

    eng, path = _fresh_engine()
    try:
        with eng.begin() as cx:
            cx.execute(text("ALTER TABLE signals DROP COLUMN fired_at"))
        r = check_schema(eng)
        assert r["state"] == DOWN
        assert r["missing_columns"] == ["signals.fired_at"]
        assert any(d.startswith("ALTER TABLE signals ADD COLUMN fired_at") for d in r["ddl"]), r["ddl"]
    finally:
        eng.dispose()
        os.remove(path)


def test_a_missing_index_is_degraded_not_down():
    """v5.23's partial unique index: create_all does not add it to an
    existing table. Rows answer; the guarantee is absent — DEGRADED,
    with the CREATE to run, never a 503."""
    from app.services.schema_guard import DEGRADED, check_schema

    eng, path = _fresh_engine()
    try:
        with eng.begin() as cx:
            cx.execute(text("DROP INDEX uq_trade_ticket"))
        r = check_schema(eng)
        assert r["state"] == DEGRADED
        assert r["missing_indexes"] == ["trades.uq_trade_ticket"]
        ddl = " ".join(r["ddl"])
        assert "CREATE UNIQUE INDEX IF NOT EXISTS uq_trade_ticket" in ddl
        assert "WHERE ticket <> ''" in ddl
    finally:
        eng.dispose()
        os.remove(path)


def test_the_guard_never_raises_on_a_dead_engine():
    from app.services.schema_guard import UNCHECKED, check_schema

    eng = create_engine("sqlite:////nonexistent-dir/x.db")
    r = check_schema(eng)
    assert r["state"] == UNCHECKED and r["error"]


def test_startup_ran_the_guard_and_readyz_reports_match(client):
    from app.main import app
    from app.services.schema_guard import MATCH

    assert getattr(app.state, "schema", {}).get("state") == MATCH
    r = client.get("/readyz")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True and body["schema"] == MATCH and body["missing"] == []


def test_down_blocks_every_page_with_the_reason_but_liveness_stays_up(client, user_client):
    """Every path but /healthz, /readyz and /static answers 503 naming the
    column and the ALTER — the reason, never the absence."""
    from app.main import app
    from app.services.schema_guard import DOWN

    keep = app.state.schema
    app.state.schema = {"rule": "schema-guard-v1", "state": DOWN, "mode": "down",
                        "missing_tables": [], "missing_columns": ["signals.fired_at"],
                        "missing_indexes": [],
                        "ddl": ["ALTER TABLE signals ADD COLUMN fired_at DATETIME;"]}
    try:
        for path in ("/desk", "/", "/login", "/admin", "/api/v1/me", "/webhooks/brain/signal"):
            r = user_client.get(path)
            assert r.status_code == 503, path
            assert "signals.fired_at" in r.text and "ALTER TABLE signals" in r.text
            assert "docs/CHANGELOG.md" in r.text
        assert client.get("/healthz").status_code == 200
        rz = client.get("/readyz")
        assert rz.status_code == 503
        assert rz.json()["ok"] is False and rz.json()["missing"] == ["signals.fired_at"]
    finally:
        app.state.schema = keep
    assert user_client.get("/desk").status_code == 200


def test_warn_mode_serves_and_says_so_on_the_board(client, admin_client):
    """BB_SCHEMA_GUARD=warn is an explicit choice: pages serve, and the
    engineering board still shows SCHEMA DOWN with the ALTER."""
    from app.main import app
    from app.services.schema_guard import DOWN

    keep = app.state.schema
    app.state.schema = {**keep, "state": DOWN, "mode": "warn",
                        "missing_columns": ["signals.fired_at"],
                        "ddl": ["ALTER TABLE signals ADD COLUMN fired_at DATETIME;"]}
    try:
        assert client.get("/healthz").status_code == 200
        page = admin_client.get("/admin/engineering")
        assert page.status_code == 200
        assert "SCHEMA DOWN" in page.text and "signals.fired_at" in page.text
        assert "serving anyway" in page.text
        assert client.get("/readyz").status_code == 503     # readiness still says no
    finally:
        app.state.schema = keep
    page = admin_client.get("/admin/engineering")
    assert "SCHEMA MATCH" in page.text and "measured at startup" in page.text
