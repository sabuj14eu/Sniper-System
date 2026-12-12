"""v5.241 (audit DB-17) — `scripts/quarantine_seed.py`: the seeder's fabricated signals and trades leave the live
tables for `quarantined_rows`, and nothing real can go with them.

The fixture is built here: six seed-shaped signals and four seed-ticket trades on one account, with dependents,
plus the decoys that must survive every run — the same id shape created AFTER the cutoff, an old seed-shaped
signal whose trade has a REAL ticket, a real trade on the same account, a seed ticket on a real signal.
The witnessed constants (80 / 53 / 1583.97 / account 4) belong to production; the tests pass the fixture's own
totals through --expect-*, exactly as the operator passes his dry run's.
"""
from __future__ import annotations

import os
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select, text

from app.database import SessionLocal
from app.models.platform import QuarantinedRow, QuarantineImmutable
from app.models.trading import (
    DecisionEvent,
    DeskMessage,
    EconomicEvent,
    EventReaction,
    MT5Account,
    SessionCandidate,
    Signal,
    SignalAttribution,
    SignalEvent,
    Trade,
)
from app.models.user import AuditLog, User

UTC = timezone.utc
ACTOR = "pytest-owner"
EXPECT = ["--expect-signals", "6", "--expect-trades", "4", "--expect-profit", "95.30"]
WATCHED = (Signal, Trade, SignalEvent, DecisionEvent, SignalAttribution, DeskMessage, EconomicEvent, EventReaction,
           SessionCandidate)


def _tables() -> dict:
    """Every row of every table the tool can touch, read through the table (column for column)."""
    db = SessionLocal()
    try:
        return {m.__tablename__: {r["id"]: dict(r) for r in db.execute(select(m.__table__)).mappings()} for m in WATCHED}
    finally:
        db.close()


def _sql_nulls() -> list:
    """JSON columns: a SQL NULL and a JSON 'null' both read back as None — only the database can tell them apart."""
    db = SessionLocal()
    try:
        return [db.execute(text(q)).all() for q in (
            "SELECT id FROM desk_messages WHERE next_level IS NULL ORDER BY id",
            "SELECT id FROM desk_messages WHERE changed IS NULL ORDER BY id")]
    finally:
        db.close()


def _count(model, **by) -> int:
    db = SessionLocal()
    try:
        return db.query(model).filter_by(**by).count()
    finally:
        db.close()


def _sig(db, sid, created, system="v18", status="approved") -> Signal:
    s = Signal(signal_id=sid, system=system, symbol="GOLD", tf="M15", direction="BUY", entry=2400.5, sl=2390.0,
               tp1=2410.0, tp2=2420.0, rr=1.5, grade="A", status=status, outcome="win" if status == "approved" else "",
               council_votes={"approve": 6, "total": 6}, raw_payload={"nested": {"k": [1, 2.5, "x"]}}, created_at=created)
    db.add(s)
    db.flush()
    return s


def _trade(db, user_id, account_id, sig, ticket, profit) -> Trade:
    opened = (sig.created_at if sig else datetime(2026, 9, 2, 10, 0, tzinfo=UTC)) + timedelta(minutes=2)
    t = Trade(user_id=user_id, account_id=account_id, signal_id=sig.id if sig else None, ticket=ticket, symbol="GOLD",
              direction="BUY", lots=0.1, entry_price=2400.5, exit_price=2410.0, status="closed", profit=profit,
              commission=-0.7, open_time=opened, close_time=opened + timedelta(minutes=33, microseconds=123456))
    db.add(t)
    db.flush()
    return t


@pytest.fixture(scope="module")
def world(client):
    """Returns the ids of what must move and what must stay."""
    db = SessionLocal()
    uid = db.query(User).filter_by(phone="+10000000001").first().id
    acct = MT5Account(user_id=uid, account_name="QS-FIXTURE", broker="b", server="s", login="77000241")
    db.add(acct)
    db.flush()
    june = datetime(2026, 6, 1, 9, 30, 15, 323091, tzinfo=UTC)
    # a seed-shaped ticket that ANOTHER account's trade already carries (conftest ran the seeder: this year's rows)
    shared = db.query(Trade.ticket).filter(Trade.ticket.like("900000%")).order_by(Trade.id).first()[0]

    seed = [_sig(db, f"SIG-202606{1 + i:02d}-900{i}", june + timedelta(days=i), system, status)
            for i, (system, status) in enumerate([("v18", "approved"), ("v18", "approved"), ("v18", "rejected"),
                                                  ("v7", "approved"), ("v7", "approved"), ("v7", "rejected")])]
    seed_trades = [_trade(db, uid, acct.id, seed[0], "90000081", 100.10), _trade(db, uid, acct.id, seed[1], "90000082", -40.05),
                   _trade(db, uid, acct.id, seed[3], "90000083", 55.50), _trade(db, uid, acct.id, seed[4], shared, -20.25)]
    deps = [SignalEvent(signal_id=seed[0].id, stage="alert_received", detail="d", payload={"a": 1}),
            SignalEvent(signal_id=seed[0].id, stage="attributed", detail="t"),
            SignalEvent(signal_id=seed[3].id, stage="council_decision"),
            DecisionEvent(system="v18", symbol="GOLD", status="approved", signal_ref=seed[0].signal_id, gates={"g": True}),
            SignalAttribution(source="v18_ticket", key=f"77000241:90000081-{secrets.token_hex(3)}", signal_id=seed[0].signal_id),
            DeskMessage(ticket="90000081", symbol="GOLD", valid_until=june + timedelta(hours=1), why=["x"])]
    db.add_all(deps)

    # ---- decoys -----------------------------------------------------------------------------------------
    late = _sig(db, "SIG-20260901-9100", datetime(2026, 9, 1, 8, 0, tzinfo=UTC))            # the shape, AFTER the cutoff
    real_ticket = _sig(db, "SIG-20260610-9200", datetime(2026, 6, 10, 8, 0, tzinfo=UTC))    # old + shape, REAL ticket
    real_sig = _sig(db, "PB-BUY-20260615101500", datetime(2026, 6, 15, 10, 15, tzinfo=UTC))  # a real signal
    decoys = [late, real_ticket, real_sig,
              _trade(db, uid, acct.id, late, "90000090", 11.11),
              _trade(db, uid, acct.id, real_ticket, "1900277473", -30.00),
              _trade(db, uid, acct.id, real_ticket, "90000091", 7.00),        # seed ticket, but its signal is not selected
              _trade(db, uid, acct.id, None, "1900277999", -12.34),           # a real trade on the same account
              _trade(db, uid, acct.id, real_sig, "90000092", 9.99),           # seed ticket on a real signal
              SignalEvent(signal_id=late.id, stage="alert_received"),
              SignalEvent(signal_id=real_ticket.id, stage="alert_received"),
              DecisionEvent(system="v18", symbol="GOLD", status="approved", signal_ref=late.signal_id),
              SignalAttribution(source="v18_ticket", key=f"77000241:1900277473-{secrets.token_hex(3)}", signal_id=real_ticket.signal_id),
              DeskMessage(ticket="90000092", symbol="GOLD", valid_until=june + timedelta(hours=1)),
              # `shared` is ALSO on a trade that is not selected: a desk message under it could be about either — it stays
              DeskMessage(ticket=shared, symbol="GOLD", valid_until=june + timedelta(hours=1))]
    db.add_all([d for d in decoys if d not in db])

    # ---- the seeder's calendar: four rows at the seed second + 26/50/74/120 h, and one real CPI -----------
    run = datetime(2026, 7, 25, 17, 51, 23, 412345, tzinfo=UTC)
    events = [EconomicEvent(title=t, impact=i, currency=c, affected_symbols=["GOLD"], event_time=run + timedelta(hours=h))
              for t, h, i, c in [("US CPI", 26, "high", "USD"), ("FOMC Statement", 50, "high", "USD"),
                                 ("ECB Rate Decision", 74, "medium", "EUR"), ("US NFP", 120, "high", "USD")]]
    real_cpi = EconomicEvent(title="US CPI", impact="high", currency="USD", affected_symbols=["GOLD"],
                             event_time=datetime(2026, 8, 12, 12, 30, tzinfo=UTC))
    db.add_all(events + [real_cpi])
    db.flush()
    reaction = EventReaction(event_id=events[0].id, event_title="US CPI", event_time=events[0].event_time, asset="GOLD")
    real_reaction = EventReaction(event_id=real_cpi.id, event_title="US CPI", event_time=real_cpi.event_time, asset="GOLD")
    db.add_all([reaction, real_reaction])
    db.commit()
    out = {
        "account": acct.id, "user": uid, "shared_ticket": shared,
        "signals": [s.id for s in seed], "signal_ids": [s.signal_id for s in seed], "trades": [t.id for t in seed_trades],
        "signal_events": [d.id for d in deps[:3]], "decision_events": [deps[3].id], "signal_attributions": [deps[4].id],
        "desk_messages": [deps[5].id],
        "economic_events": [e.id for e in events], "event_reactions": [reaction.id],
        "decoys": {"signals": [late.id, real_ticket.id, real_sig.id], "trades": [d.id for d in decoys[3:8]],
                   "signal_events": [decoys[8].id, decoys[9].id], "decision_events": [decoys[10].id],
                   "signal_attributions": [decoys[11].id], "desk_messages": [decoys[12].id, decoys[13].id],
                   "economic_events": [real_cpi.id], "event_reactions": [real_reaction.id]},
    }
    db.close()
    return out


@pytest.fixture()
def dump(tmp_path):
    f = tmp_path / "brotherbot-now.dump"
    f.write_bytes(b"x" * 20_000)
    return str(f)


def _apply(dump, *extra):
    from scripts import quarantine_seed as qs
    return qs.main(["--apply", "--yes", "--actor", ACTOR, "--dump-file", dump, *extra])


MOVED = ("signals", "trades", "signal_events", "decision_events", "signal_attributions", "desk_messages")


def _assert_gone_and_decoys_stay(world, before, after, also=()):
    for name in MOVED + tuple(also):
        assert not set(world[name]) & set(after[name]), name                      # every selected row left
        assert set(before[name]) - set(after[name]) == set(world[name]), name     # and ONLY the selected rows left
    for name, ids in world["decoys"].items():
        for pk in ids:
            assert after[name][pk] == before[name][pk], (name, pk)                # every decoy is there, unchanged


def test_the_dry_run_changes_nothing_and_reports_the_fixture(world, capsys):
    from scripts import quarantine_seed as qs

    before, held, audits = _tables(), _count(QuarantinedRow), _count(AuditLog)
    assert qs.main([]) == 0
    out = capsys.readouterr().out
    assert "DRY RUN (nothing changes)" in out and "DRY RUN — nothing was changed" in out
    assert "^SIG-[0-9]{8}-[0-9]{4}$" in out and "created_at < 2026-07-26" in out and "^900000[0-9]{2}$" in out
    assert "SIGNALS selected: 6" in out
    for line in ("v18   approved   2", "v18   rejected   1", "v7    approved   2", "v7    rejected   1"):
        assert line in out
    assert "TRADES selected: 4 · profit sum +95.30" in out
    assert "'QS-FIXTURE'" in out and "v18    2 trades · 1 wins · profit +60.05 · tickets 90000081…90000082" in out
    assert f"v7     2 trades · 1 wins · profit +35.25 · tickets {world['shared_ticket']}…90000083" in out
    # the five trades that stay: 11.11 − 30.00 + 7.00 − 12.34 + 9.99
    assert f"account #{world['account']}: the 5 trade(s) that STAY sum to -14.24" in out
    for line in ("signal_events           3", "decision_events         1", "signal_attributions     1", "desk_messages           1"):
        assert line in out
    assert f"desk_messages under ticket(s) ['{world['shared_ticket']}'] are LEFT" in out
    # conftest's 80 (this year's) + the two decoys = 82 when this file runs alone; other test files add seed-shaped
    # signals of their own to the shared database, so only the two decoys of this file are a certain floor
    import re as _re
    left = _re.search(r"signals with the seed id shape that are NOT selected: (\d+)", out)
    assert left and int(left.group(1)) >= 2          # the two decoys at least; other files add and remove seed-shaped rows
    assert "economic_events stamped at the seed second (2026-07-25 17:51 UTC + 26/50/74/120 h): 4" in out
    assert "NOT moved" in out and "event_reactions 1" in out and "(move them with --with-events)" in out
    assert "server_nodes with the seeder's names: 5 of 5 — never touched here" in out
    assert "brokers with the seeder's names: 3 of 3 — never touched here" in out
    assert "TOTALS: signals 6 · trades 4 · signal_events 3 · decision_events 1 · signal_attributions 1 · desk_messages 1 · 16 rows in all" in out
    assert "80 signals (v18 31 approved / 21 rejected, v7 22 / 6) · 53 trades · profit +1583.97 · all on account #4" in out
    # the witnessed totals are production's: on this database the default guard says no, and says why
    assert "an apply would be REFUSED" in out and "6 signals selected, expected 80" in out
    assert qs.main(EXPECT) == 0
    assert "GUARD: the totals match — an apply would be allowed." in capsys.readouterr().out
    assert _tables() == before and _count(QuarantinedRow) == held and _count(AuditLog) == audits


def test_apply_refuses_without_every_key_and_changes_nothing(world, dump, tmp_path, capsys):
    from scripts import quarantine_seed as qs

    before, held, audits = _tables(), _count(QuarantinedRow), _count(AuditLog)
    stale = tmp_path / "old.dump"
    stale.write_bytes(b"x" * 20_000)
    os.utime(stale, (1, 1))
    tiny = tmp_path / "tiny.dump"
    tiny.write_bytes(b"x" * 50)
    refused = {
        "no --yes": ["--apply", "--actor", ACTOR, "--dump-file", dump, *EXPECT],
        "no --actor": ["--apply", "--yes", "--dump-file", dump, *EXPECT],
        "no backup": ["--apply", "--yes", "--actor", ACTOR, *EXPECT],
        "missing backup": ["--apply", "--yes", "--actor", ACTOR, "--dump-file", str(tmp_path / "missing.dump"), *EXPECT],
        "stale backup": ["--apply", "--yes", "--actor", ACTOR, "--dump-file", str(stale), *EXPECT],
        "truncated backup": ["--apply", "--yes", "--actor", ACTOR, "--dump-file", str(tiny), *EXPECT],
        "the witnessed totals are not this database's": ["--apply", "--yes", "--actor", ACTOR, "--dump-file", dump],
        "wrong signals": ["--apply", "--yes", "--actor", ACTOR, "--dump-file", dump,
                          "--expect-signals", "7", "--expect-trades", "4", "--expect-profit", "95.30"],
        "wrong trades": ["--apply", "--yes", "--actor", ACTOR, "--dump-file", dump,
                         "--expect-signals", "6", "--expect-trades", "5", "--expect-profit", "95.30"],
        "profit off by a cent": ["--apply", "--yes", "--actor", ACTOR, "--dump-file", dump,
                                 "--expect-signals", "6", "--expect-trades", "4", "--expect-profit", "95.31"],
        "two of the three totals": ["--apply", "--yes", "--actor", ACTOR, "--dump-file", dump,
                                    "--expect-signals", "6", "--expect-trades", "4"],
        "profit not to the cent": ["--apply", "--yes", "--actor", ACTOR, "--dump-file", dump,
                                   "--expect-signals", "6", "--expect-trades", "4", "--expect-profit", "95.301"],
    }
    for why, argv in refused.items():
        assert qs.main(argv) == 2, why
        assert "REFUSED" in capsys.readouterr().out, why
    assert _tables() == before and _count(QuarantinedRow) == held and _count(AuditLog) == audits


def test_a_real_row_pointing_at_a_selected_signal_is_a_refusal_not_an_edit(world, dump, capsys):
    db = SessionLocal()
    cand = SessionCandidate(symbol="GOLD", direction="BUY", council_signal_id=world["signals"][0])
    db.add(cand)
    db.commit()
    before = _tables()
    try:
        assert _apply(dump, *EXPECT) == 2
        out = capsys.readouterr().out
        assert "session_candidates row(s)" in out and "council_signal_id" in out and "Nothing was changed" in out
        assert _tables() == before and _count(QuarantinedRow, source_table="signals", source_pk=world["signals"][0]) == 0
    finally:
        db.delete(cand)
        db.commit()
        db.close()


def test_a_failed_check_rolls_the_whole_move_back(world, dump, capsys, monkeypatch):
    from scripts import quarantine_seed as qs

    before, held, audits = _tables(), _count(QuarantinedRow), _count(AuditLog)
    honest = qs.real_trades
    monkeypatch.setattr(qs, "real_trades", lambda db, acct, sel: honest(db, acct, sel) if sel else (4, Decimal("-1.00")))
    assert _apply(dump, *EXPECT) == 1
    out = capsys.readouterr().out
    assert "FAILED AND ROLLED BACK: check (c)" in out and "Nothing was changed" in out
    assert _tables() == before and _count(QuarantinedRow) == held and _count(AuditLog) == audits


def test_apply_moves_exactly_the_selection_archives_it_whole_audits_once_and_is_a_noop_twice(world, dump, capsys):
    from scripts import quarantine_seed as qs

    before, audits = _tables(), _count(AuditLog)
    world["original"], world["sql_nulls"] = before, _sql_nulls()
    assert world["desk_messages"][0] in [r[0] for r in world["sql_nulls"][0]]     # the fixture row holds a SQL NULL
    assert _apply(dump, *EXPECT) == 0
    out = capsys.readouterr().out
    assert "backup accepted" in out and "DONE — batch seed-" in out and "all three checks passed" in out
    assert f"account #{world['account']} now holds 5 trade(s) summing -14.24" in out
    batch = out.split("DONE — batch ")[1].split(":")[0]
    world["batch"] = batch
    after = _tables()
    _assert_gone_and_decoys_stay(world, before, after)
    assert after["economic_events"] == before["economic_events"] and after["event_reactions"] == before["event_reactions"]

    db = SessionLocal()
    held = db.query(QuarantinedRow).filter_by(batch=batch).all()
    assert len(held) == 16
    assert {(q.source_table, q.source_pk) for q in held} == {(name, pk) for name in MOVED for pk in world[name]}
    for q in held:
        was = before[q.source_table][q.source_pk]
        assert set(q.row) == set(was)                                             # every column of the row
        assert q.row == qs.snapshot(qs.TABLES[q.source_table], was)               # and every value
        assert q.actor == ACTOR and "DB-17" in q.reason and q.quarantined_at is not None
    a_signal = next(q for q in held if q.source_table == "signals" and q.source_pk == world["signals"][0])
    assert a_signal.row["signal_id"] == "SIG-20260601-9000" and a_signal.row["raw_payload"] == {"nested": {"k": [1, 2.5, "x"]}}
    assert a_signal.row["created_at"].startswith("2026-06-01T09:30:15.323091")
    a_trade = next(q for q in held if q.source_table == "trades" and q.row["ticket"] == "90000082")
    assert a_trade.row["profit"] == -40.05 and a_trade.row["account_id"] == world["account"]

    rows = db.query(AuditLog).filter(AuditLog.id > 0, AuditLog.action == "seed_quarantine", AuditLog.detail.like(f"%{batch}%")).all()
    assert len(rows) == 1 and _count(AuditLog) == audits + 1
    assert rows[0].actor == ACTOR and "signals=6 trades=4 signal_events=3" in rows[0].detail and "+95.30" in rows[0].detail
    db.close()

    # twice: nothing matches any more, nothing is written, and it says so
    state, n_held, n_audit = _tables(), _count(QuarantinedRow), _count(AuditLog)
    assert _apply(dump, *EXPECT) == 0
    out = capsys.readouterr().out
    assert "NOTHING TO QUARANTINE" in out and batch in out
    assert _apply(dump) == 0 and qs.main([]) == 0
    assert _tables() == state and _count(QuarantinedRow) == n_held and _count(AuditLog) == n_audit


def test_the_archive_refuses_update_and_delete(world):
    db = SessionLocal()
    row = db.query(QuarantinedRow).filter_by(batch=world["batch"]).first()
    row.reason = "rewritten"
    with pytest.raises(QuarantineImmutable):
        db.commit()
    db.rollback()
    row = db.query(QuarantinedRow).filter_by(batch=world["batch"]).first()
    db.delete(row)
    with pytest.raises(QuarantineImmutable):
        db.commit()
    db.rollback()
    db.close()
    assert _count(QuarantinedRow, batch=world["batch"]) == 16


def test_restore_puts_every_row_back_equal_keeps_the_archive_and_audits_again(world, dump, capsys, request):
    from scripts import quarantine_seed as qs

    batch = world["batch"]
    quarantined = _tables()
    assert qs.main(["--restore", "seed-no-such-batch"]) == 2
    assert qs.main(["--restore", batch]) == 0                                     # dry run
    out = capsys.readouterr().out
    assert "ROWS to put back: signals 6 · trades 4" in out and "16 in all" in out and "DRY RUN — nothing was changed" in out
    assert qs.main(["--restore", batch, "--apply", "--yes", "--actor", ACTOR]) == 2            # no backup
    assert qs.main(["--restore", batch, "--apply", "--actor", ACTOR, "--dump-file", dump]) == 2  # no --yes
    assert qs.main(["--restore", batch, "--apply", "--yes", "--dump-file", dump]) == 2          # no --actor
    assert qs.main(["--restore", batch, "--with-events"]) == 2
    assert _tables() == quarantined
    capsys.readouterr()

    assert qs.main(["--restore", batch, "--apply", "--yes", "--actor", ACTOR, "--dump-file", dump]) == 0
    assert f"DONE — batch {batch} is back in the live tables" in capsys.readouterr().out
    restored = _tables()
    assert restored == world["original"]                                          # every table, every row, every column
    assert _sql_nulls() == world["sql_nulls"]                                     # and NULL came back as NULL
    assert _count(QuarantinedRow, batch=batch) == 16                              # the archive is kept
    assert _count(AuditLog, action="seed_quarantine_restore", actor=ACTOR) >= 1
    db = SessionLocal()
    assert db.query(AuditLog).filter(AuditLog.action == "seed_quarantine_restore", AuditLog.detail.like(f"%{batch}%")).count() == 1
    db.close()

    # a second restore of the same batch finds the keys taken
    assert qs.main(["--restore", batch, "--apply", "--yes", "--actor", ACTOR, "--dump-file", dump]) == 2
    assert "primary key(s) already present" in capsys.readouterr().out
    assert _tables() == restored
    world["restored"] = restored


def test_restored_rows_equal_the_rows_that_were_taken_column_for_column(world, dump, capsys):
    """Byte-equal: quarantine again from the restored state — the new snapshots are the old snapshots."""
    restored = world["restored"]
    assert _apply(dump, *EXPECT) == 0
    second = capsys.readouterr().out.split("DONE — batch ")[1].split(":")[0]
    assert second != world["batch"]
    db = SessionLocal()
    first_rows = {(q.source_table, q.source_pk): q.row for q in db.query(QuarantinedRow).filter_by(batch=world["batch"])}
    second_rows = {(q.source_table, q.source_pk): q.row for q in db.query(QuarantinedRow).filter_by(batch=second)}
    db.close()
    assert first_rows == second_rows and len(first_rows) == 16
    from scripts import quarantine_seed as qs
    assert qs.main(["--restore", second, "--apply", "--yes", "--actor", ACTOR, "--dump-file", dump]) == 0
    assert _tables() == restored                                                  # the same tables, row for row
    world["batch2"] = second


def test_with_events_moves_the_four_seeded_calendar_rows_and_their_reactions_only(world, dump, capsys):
    from scripts import quarantine_seed as qs

    before = _tables()
    db = SessionLocal()
    nodes_brokers = (db.execute(select(qs.ServerNode.__table__)).all(), db.execute(select(qs.Broker.__table__)).all())
    db.close()
    assert _apply(dump, "--with-events", *EXPECT) == 0
    out = capsys.readouterr().out
    assert "calendar events MOVE (--with-events)" in out and "economic_events 4 · event_reactions 1" in out
    batch = out.split("DONE — batch ")[1].split(":")[0]
    after = _tables()
    _assert_gone_and_decoys_stay(world, before, after, also=("economic_events", "event_reactions"))
    assert _count(QuarantinedRow, batch=batch) == 21
    db = SessionLocal()
    assert (db.execute(select(qs.ServerNode.__table__)).all(), db.execute(select(qs.Broker.__table__)).all()) == nodes_brokers
    db.close()
    # and back, so the shared test database is as this module found it
    assert qs.main(["--restore", batch, "--apply", "--yes", "--actor", ACTOR, "--dump-file", dump]) == 0
    assert _tables() == before


def test_the_seed_shapes_are_whole_string_matches():
    from scripts import quarantine_seed as qs

    for good in ("SIG-20260527-0065", "SIG-20260722-0033"):
        assert qs.SEED_SIGNAL_ID.fullmatch(good)
    for bad in ("SIG-20260527-00650", "XSIG-20260527-0065", "SIG-2026052-0065", "SIG-20260527-0065\n", "PB-BUY-20261128131500"):
        assert not qs.SEED_SIGNAL_ID.fullmatch(bad)
    for good in ("90000000", "90000079", "90000099"):
        assert qs.SEED_TICKET.fullmatch(good)
    for bad in ("900000001", "9000000", "1900000012", "90000100", "90000092 ", ""):
        assert not qs.SEED_TICKET.fullmatch(bad)
    assert (qs.WITNESSED_SIGNALS, qs.WITNESSED_TRADES, qs.WITNESSED_PROFIT, qs.WITNESSED_ACCOUNT_ID) == (80, 53, Decimal("1583.97"), 4)
    assert sum(qs.WITNESSED_BY_SYSTEM_STATUS.values()) == 80 and qs.WITNESSED_ON == "2026-12-01"


def test_the_calendar_events_can_be_moved_alone_after_the_signals_are_already_gone(world, dump, capsys):
    """The order it happened on the box (1 Dec): the signals and trades first, the four calendar events in a second
    run of their own — with no signal left to select and no --expect totals."""
    from scripts import quarantine_seed as qs

    before = _tables()
    assert _apply(dump, *EXPECT) == 0
    first = capsys.readouterr().out.split("DONE — batch ")[1].split(":")[0]
    middle = _tables()
    assert qs.main(["--with-events"]) == 0                      # the dry run: allowed, changes nothing
    assert "GUARD: the totals match" in capsys.readouterr().out and _tables() == middle
    assert qs.main(["--apply", "--yes", "--actor", ACTOR, "--dump-file", dump, "--with-events"]) == 0
    out = capsys.readouterr().out
    second = out.split("DONE — batch ")[1].split(":")[0]
    assert second != first and "economic_events 4" in out
    after = _tables()
    assert len(after["economic_events"]) == len(middle["economic_events"]) - 4
    assert after["signals"] == middle["signals"] and after["trades"] == middle["trades"]
    # back, events first, then the signals — the shared test database is as this module found it
    assert qs.main(["--restore", second, "--apply", "--yes", "--actor", ACTOR, "--dump-file", dump]) == 0
    assert qs.main(["--restore", first, "--apply", "--yes", "--actor", ACTOR, "--dump-file", dump]) == 0
    assert _tables() == before
