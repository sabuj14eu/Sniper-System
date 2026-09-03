"""v5.23 — one broker ticket, one row.

Rows 155/156: two reporters, 70 ms apart, one ticket, two "open" rows;
the close updated one and the desk managed the other for two days.
"""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.exc import IntegrityError


def _acc():
    from app.database import SessionLocal
    from app.models.trading import MT5Account

    db = SessionLocal()
    try:
        a = db.query(MT5Account).order_by(MT5Account.id).first()
        return a.user_id, a.id, a.login
    finally:
        db.close()


@pytest.fixture
def twins_allowed():
    """Twins predate the index in production (the migration dedupes FIRST,
    then creates it). Reproduce that order: drop the index, seed twins,
    then put it back."""
    from sqlalchemy import text

    from app.database import engine

    with engine.begin() as c:
        c.execute(text("DROP INDEX IF EXISTS uq_trade_ticket"))
    yield
    with engine.begin() as c:
        c.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_trade_ticket ON trades "
                       "(user_id, account_id, ticket) WHERE ticket <> ''"))


def _row(db, uid, aid, ticket, status="open", direction="SELL", symbol="ZTWIN",
         entry=4360.2, sl=4377.69):
    from app.models.trading import Trade

    t = Trade(user_id=uid, account_id=aid, ticket=ticket, symbol=symbol,
              direction=direction, status=status, entry_price=entry, sl=sl,
              open_time=datetime.now(timezone.utc) - timedelta(days=2),
              close_time=(datetime.now(timezone.utc) - timedelta(days=1)
                          if status == "closed" else None))
    db.add(t)
    return t


def test_dedupe_keeps_the_row_that_carries_the_close_and_logs_the_twin(client, twins_allowed):
    """The exact 155/156 case: same key, one closed by history, one never
    touched again. The twin goes, its facts stay in audit_log."""
    from app.database import SessionLocal
    from app.models.user import AuditLog
    from app.models.trading import Trade
    from app.services.trade_twins import dedupe

    uid, aid, _ = _acc()
    db = SessionLocal()
    try:
        keep = _row(db, uid, aid, "1900277473", status="closed")
        twin = _row(db, uid, aid, "1900277473", status="open")
        db.commit()

        dry = dedupe(db, apply=False)
        assert dry["groups"] == 1 and [r["id"] for r in dry["removed"]] == [str(twin.id)]
        assert dry["removed"][0]["kept_id"] == keep.id
        assert db.query(Trade).filter_by(ticket="1900277473", symbol="ZTWIN").count() == 2  # dry run deleted nothing

        rep = dedupe(db, apply=True)
        assert rep["removed"][0]["status"] == "open"
        # symbol-scoped: another test seeds the same real ticket on a different account
        left = db.query(Trade).filter_by(ticket="1900277473", symbol="ZTWIN").all()
        assert [t.id for t in left] == [keep.id] and left[0].status == "closed"
        log = (db.query(AuditLog).filter_by(action="trade_twin_removed")
               .order_by(AuditLog.id.desc()).first())
        assert log is not None and f"trades.id={twin.id}" in log.detail
        assert "4377.69" in log.detail                      # the facts travelled
        # The management panel no longer sees an open position.
        from app.services.mgmt import panel
        assert panel(db, "ZTWIN")["positions"] == []
    finally:
        db.query(Trade).filter_by(symbol="ZTWIN").delete()
        db.commit()
        db.close()


def test_rows_that_disagree_are_refused_not_cleaned(client, twins_allowed):
    from app.database import SessionLocal
    from app.models.trading import Trade
    from app.services.trade_twins import dedupe

    uid, aid, _ = _acc()
    db = SessionLocal()
    try:
        _row(db, uid, aid, "MIS-1", direction="BUY", symbol="ZMIS")
        _row(db, uid, aid, "MIS-1", direction="SELL", symbol="ZMIS")
        db.commit()
        rep = dedupe(db, apply=True)
        assert any(r["ticket"] == "MIS-1" and "not twins" in r["why"] for r in rep["refused"])
        assert db.query(Trade).filter_by(ticket="MIS-1").count() == 2
    finally:
        db.query(Trade).filter_by(symbol="ZMIS").delete()
        db.commit()
        db.close()


def test_the_index_refuses_a_twin_but_not_blank_tickets(client):
    from app.database import SessionLocal
    from app.models.trading import Trade

    uid, aid, _ = _acc()
    db = SessionLocal()
    try:
        _row(db, uid, aid, "UQ-1", symbol="ZUQ"); db.commit()
        _row(db, uid, aid, "UQ-1", symbol="ZUQ")
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        # blank tickets (journal/manual rows) never collide with each other
        _row(db, uid, aid, "", symbol="ZUQ"); _row(db, uid, aid, "", symbol="ZUQ")
        db.commit()
    finally:
        db.rollback()
        db.query(Trade).filter_by(symbol="ZUQ").delete()
        db.commit()
        db.close()


def test_a_losing_concurrent_writer_adopts_the_winners_row(client, monkeypatch):
    """The heartbeat's except branch: flush collides, the loser re-reads
    and updates the row the winner made — no twin, no failed beat."""
    from app.database import SessionLocal
    from app.models.trading import Trade
    from app.models.user import User
    from app.routers.api_v1 import TradeReport, trade_report

    uid, aid, login = _acc()
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(id=uid).one()
        winner = _row(db, uid, aid, "RACE-1", symbol="ZRACE", status="open")
        db.commit()
        real_flush, fired = db.flush, {"n": 0}

        def flush_once():
            if fired["n"] == 0:
                fired["n"] += 1
                db.expunge_all()          # drop the pending twin as a real rollback would
                raise IntegrityError("uq_trade_ticket", None, Exception("twin"))
            return real_flush()

        # make the read miss, as the loser's read did 70 ms early
        real_query = db.query
        monkeypatch.setattr(db, "flush", flush_once)
        tr = TradeReport(account_login=login, ticket="RACE-1", symbol="ZRACE",
                         direction="SELL", lots=0.1, entry_price=4360.2,
                         status="closed", exit_price=4330.18)
        # Simulate the miss: the first lookup must return None once.
        calls = {"n": 0}
        orig_first = None

        class _Q:
            def __init__(self, q): self.q = q
            def filter_by(self, **kw): return _Q(self.q.filter_by(**kw))
            def first(self):
                calls["n"] += 1
                return None if calls["n"] == 2 else self.q.first()   # 2nd .first() is the Trade read
            def __getattr__(self, k): return getattr(self.q, k)

        monkeypatch.setattr(db, "query", lambda *a, **k: _Q(real_query(*a, **k)))
        trade_report(tr, db, user)
        rows = db.query(Trade).filter_by(ticket="RACE-1").all()
        assert len(rows) == 1 and rows[0].id == winner.id
        assert rows[0].status == "closed" and rows[0].exit_price == 4330.18
    finally:
        db.rollback()
        db.query(Trade).filter_by(symbol="ZRACE").delete()
        db.commit()
        db.close()
