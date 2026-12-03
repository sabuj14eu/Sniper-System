"""Audit DB-07 (c) — `scripts/dedupe_account_twins.py`: one broker deal stored under two account rows of the same
(server, login). A dry run by default; an apply archives the copy under the row that is NOT live into
`quarantined_rows` (reversible with `scripts.quarantine_seed --restore`), and the unique index is a separate,
last, explicit step.
"""
from __future__ import annotations

import os
from datetime import timedelta

import pytest
from sqlalchemy import select, text

from app.database import SessionLocal, engine
from app.models.platform import QuarantinedRow
from app.models.trading import MT5Account, Trade
from app.models.user import AuditLog, User, utcnow

LOGIN, SERVER = "DB07TOOL", "DB07-Tool"
ACTOR = "pytest-owner"


@pytest.fixture
def dump(tmp_path):
    p = tmp_path / "backup.sql.gz"
    p.write_bytes(os.urandom(20_000))
    return str(p)


def _clean():
    db = SessionLocal()
    try:
        ids = [a.id for a in db.query(MT5Account).filter(MT5Account.login == LOGIN).all()]
        if ids:
            db.query(Trade).filter(Trade.account_id.in_(ids)).delete(synchronize_session=False)
            db.query(MT5Account).filter(MT5Account.id.in_(ids)).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()
    with engine.begin() as c:
        c.execute(text("DROP INDEX IF EXISTS uq_mt5_account_user_server_login"))
        c.execute(text("DROP INDEX IF EXISTS uq_mt5_account_server_login"))


@pytest.fixture
def twins(client):
    """Production's shape: the OLD row under one user (heartbeat long ago), the LIVE row under another."""
    _clean()
    db = SessionLocal()
    try:
        u_old = db.query(User).filter_by(phone="+10000000000").first().id
        u_live = db.query(User).filter_by(phone="+10000000001").first().id
        old = MT5Account(user_id=u_old, broker="DB07", server=SERVER, login=LOGIN, account_name="V18-AI old",
                         status="active", last_heartbeat_at=utcnow() - timedelta(days=78))
        live = MT5Account(user_id=u_live, broker="DB07", server=SERVER.upper(), login=LOGIN, account_name="copy",
                          status="active", last_heartbeat_at=utcnow())
        db.add_all([old, live])
        db.flush()

        def t(acc, ticket, status="closed", symbol="GOLD", direction="BUY", profit=5.0, **kw):
            row = Trade(user_id=acc.user_id, account_id=acc.id, ticket=ticket, symbol=symbol, direction=direction,
                        lots=0.1, entry_price=100.0, status=status, profit=profit,
                        open_time=utcnow() - timedelta(days=80), **kw)
            db.add(row)
            db.flush()
            return row.id

        ids = {
            "twin_old": t(old, "T-1"), "twin_live": t(live, "T-1"),                       # a plain twin
            "ghost_old": t(old, "T-2", status="open"), "ghost_live": t(live, "T-2"),       # the old copy never saw the close
            "mismatch_old": t(old, "T-3", symbol="SILVER"), "mismatch_live": t(live, "T-3"),   # not twins: a finding
            "noted_old": t(old, "T-4", notes="the note"), "noted_live": t(live, "T-4"),    # the copy holds what the kept row lacks
            "only_old": t(old, "T-5"),                                                    # history only the old row has
            "only_live": t(live, "T-6"),
            "open_old": t(old, "T-7", status="open"),                                     # a ghost with no twin: reported, left
        }
        db.commit()
        yield {"old": old.id, "live": live.id, **ids}
    finally:
        db.close()
        _clean()


def _run(*argv):
    from scripts import dedupe_account_twins

    return dedupe_account_twins.main(["--login", LOGIN, *argv])


def _trade_ids():
    db = SessionLocal()
    try:
        return {r.id for r in db.query(Trade.id).join(MT5Account, MT5Account.id == Trade.account_id)
                .filter(MT5Account.login == LOGIN)}
    finally:
        db.close()


def test_the_dry_run_names_the_live_row_and_changes_nothing(twins, capsys):
    before = _trade_ids()
    assert _run() == 0
    out = capsys.readouterr().out
    assert "DRY RUN" in out and "nothing was changed" in out.lower()
    assert f"LIVE row #{twins['live']}" in out and f"#{twins['old']}" in out
    assert "tickets under BOTH rows: 4" in out
    assert "would be archived: 2" in out                       # T-1 and T-2
    assert "T-3" in out and "SILVER" in out                    # the mismatch is named and left
    assert "T-4" in out and "notes" in out                     # the copy that holds more than the kept row is left
    assert "T-7" in out                                        # the ghost with no twin is reported
    assert _trade_ids() == before
    db = SessionLocal()
    try:
        assert db.query(QuarantinedRow).filter(QuarantinedRow.batch.like("account-twins-%")).count() == 0
    finally:
        db.close()


def test_apply_needs_every_flag_and_the_dry_runs_own_number(twins, dump, capsys):
    before = _trade_ids()
    assert _run("--apply") == 2
    assert _run("--apply", "--yes") == 2
    assert _run("--apply", "--yes", "--actor", ACTOR) == 2                                   # no --expect
    assert _run("--apply", "--yes", "--actor", ACTOR, "--expect", "2") == 2                   # no backup
    assert _run("--apply", "--yes", "--actor", ACTOR, "--expect", "3", "--backup-file", dump) == 2   # wrong number
    assert "REFUSED" in capsys.readouterr().out
    assert _trade_ids() == before


def test_apply_archives_the_copies_under_the_dead_row_and_the_batch_restores(twins, dump, capsys):
    before = _trade_ids()
    assert _run("--apply", "--yes", "--actor", ACTOR, "--expect", "2", "--backup-file", dump) == 0
    out = capsys.readouterr().out
    batch = out.split("batch ")[1].split()[0].rstrip(":·,.")
    assert batch.startswith("account-twins-")
    assert _trade_ids() == before - {twins["twin_old"], twins["ghost_old"]}
    db = SessionLocal()
    try:
        held = db.query(QuarantinedRow).filter_by(batch=batch).all()
        assert {(q.source_table, q.source_pk) for q in held} == {("trades", twins["twin_old"]), ("trades", twins["ghost_old"])}
        assert all(q.actor == ACTOR and q.row["ticket"] in ("T-1", "T-2") for q in held)
        note = db.query(AuditLog).filter_by(action="account_twins_quarantine").order_by(AuditLog.id.desc()).first()
        assert note.actor == ACTOR and batch in note.detail
        assert db.query(MT5Account).filter_by(login=LOGIN).count() == 2          # no account row is touched
    finally:
        db.close()
    assert _run() == 0
    assert "would be archived: 0" in capsys.readouterr().out               # a second run finds nothing to do

    from scripts import quarantine_seed

    assert quarantine_seed.main(["--restore", batch, "--apply", "--yes", "--actor", ACTOR, "--dump-file", dump]) == 0
    assert _trade_ids() == before


def test_the_snapshot_is_the_shape_the_restore_tool_reads(twins):
    from app.services import twin_archive
    from scripts import quarantine_seed

    db = SessionLocal()
    try:
        row = dict(db.execute(select(Trade.__table__).where(Trade.__table__.c.id == twins["twin_old"])).mappings().one())
        assert twin_archive.snapshot(Trade.__table__, row) == quarantine_seed.snapshot(Trade.__table__, row)
    finally:
        db.close()


def test_the_index_is_its_own_last_step_and_is_refused_while_a_double_exists(twins, dump, capsys):
    """Per user: the two rows are under two users, so the per-user index is possible; the platform-wide one is not."""
    base = ["--apply", "--yes", "--actor", ACTOR, "--backup-file", dump]
    assert _run("--create-index", "global") == 0
    assert "WOULD BE REFUSED" in capsys.readouterr().out
    assert _run("--create-index", "global", *base, "--expect", "2") == 2     # the double rows still exist: refused
    out = capsys.readouterr().out
    assert "REFUSED" in out and "uq_mt5_account_server_login" in out
    with engine.connect() as c:
        names = {r[0] for r in c.execute(text("SELECT name FROM sqlite_master WHERE type = 'index'"))}
    assert "uq_mt5_account_server_login" not in names
    assert _run("--create-index", "user", *base, "--expect", "0") == 0       # the copies went in the run above
    assert "CREATED" in capsys.readouterr().out
    with engine.connect() as c:
        names = {r[0] for r in c.execute(text("SELECT name FROM sqlite_master WHERE type = 'index'"))}
    assert "uq_mt5_account_user_server_login" in names
    db = SessionLocal()
    try:
        live = db.get(MT5Account, twins["live"])
        db.add(MT5Account(user_id=live.user_id, broker="x", server=f" {SERVER.lower()} ", login=LOGIN))
        with pytest.raises(Exception) as exc:
            db.commit()
        assert "UNIQUE" in str(exc.value).upper()
        db.rollback()
    finally:
        db.close()
