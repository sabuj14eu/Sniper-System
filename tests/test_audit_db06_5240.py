"""v5.240 — audit DB-06: deleting an MT5 account deleted its trade journal.

`MT5Account.trades` is `cascade="all, delete-orphan"` and `/mt5/{id}/delete`
called `db.delete(acc)`: one click on the accounts page removed every trade
under the account — notes, emotion, screenshot and signal attribution with
them. The journal is the system's truth (Iron Rule 5). No schema change: the
route now REFUSES while the account holds a trade or a copier link, says how
many rows it holds, points at Deactivate, and writes the refusal to the audit
log with the actor. An account that holds nothing is deleted as before.
"""
from urllib.parse import unquote

from app.database import SessionLocal
from app.models.trading import CopierLink, MT5Account, Trade
from app.models.user import AuditLog, User, utcnow

DEMO_PHONE = "+10000000001"


def _uid(db) -> int:
    return db.query(User).filter_by(phone=DEMO_PHONE).first().id


def _account(db, login: str, name: str) -> MT5Account:
    acc = MT5Account(user_id=_uid(db), broker="DB06 Broker", server="db06-demo", login=login,
                     account_name=name, status="active")
    db.add(acc)
    db.flush()
    return acc


def _cleanup(logins: tuple[str, ...]) -> None:
    db = SessionLocal()
    try:
        ids = [a.id for a in db.query(MT5Account).filter(MT5Account.login.in_(logins)).all()]
        if ids:
            db.query(CopierLink).filter(CopierLink.master_account_id.in_(ids)
                                        | CopierLink.slave_account_id.in_(ids)).delete(synchronize_session=False)
            db.query(Trade).filter(Trade.account_id.in_(ids)).delete(synchronize_session=False)
            db.query(MT5Account).filter(MT5Account.id.in_(ids)).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def test_account_with_trades_is_not_deleted_and_the_refusal_is_audited(user_client):
    db = SessionLocal()
    try:
        uid = _uid(db)
        acc = _account(db, "DB06A", "db06 journal account")
        db.add(Trade(user_id=uid, account_id=acc.id, symbol="GOLD", direction="BUY", lots=0.07, entry_price=2400.0,
                     status="closed", profit=12.5, ticket="DB06-1", open_time=utcnow(),
                     notes="the note that must survive", emotion="calm"))
        db.add(Trade(user_id=uid, account_id=acc.id, symbol="SILVER", direction="SELL", lots=0.03, entry_price=30.0,
                     status="open", ticket="DB06-2", open_time=utcnow()))
        db.add(Trade(user_id=uid, account_id=acc.id, symbol="GOLD", direction="SELL", lots=0.02, entry_price=2410.0,
                     status="pending", ticket="DB06-3", open_time=utcnow()))
        db.commit()
        aid = acc.id
        audits_before = db.query(AuditLog).filter_by(user_id=uid, action="mt5_connect").count()
    finally:
        db.close()
    try:
        r = user_client.post(f"/mt5/{aid}/delete", follow_redirects=False)
        assert r.status_code == 302 and r.headers["location"].startswith("/mt5?error=")
        said = unquote(r.headers["location"])
        # why, how many, and what to do instead
        assert "NOT DELETED" in said and "db06 journal account (login DB06A)" in said
        assert "3 trade(s) in the journal (2 open or pending)" in said
        assert "press Deactivate" in said

        db = SessionLocal()
        try:
            assert db.get(MT5Account, aid) is not None                       # the account is still there
            kept = db.query(Trade).filter_by(account_id=aid).order_by(Trade.ticket).all()
            assert [t.ticket for t in kept] == ["DB06-1", "DB06-2", "DB06-3"]  # every trade is still there
            assert kept[0].notes == "the note that must survive" and kept[0].emotion == "calm"
            assert [t.status for t in kept] == ["closed", "open", "pending"]   # and untouched
            rows = (db.query(AuditLog).filter_by(user_id=uid, action="mt5_connect")
                    .order_by(AuditLog.id.desc()).all())
            assert len(rows) == audits_before + 1                              # ONE row: the refusal, no "delete" line
            a = rows[0]
            assert a.actor == "user" and a.user_id == uid
            assert a.detail.startswith(f"delete REFUSED account #{aid} DB06 Broker/DB06A (db06 journal account)")
            assert "3 trade(s) in the journal (2 open or pending)" in a.detail and "nothing was deleted" in a.detail
        finally:
            db.close()

        # the page the redirect lands on prints the reason
        page = user_client.get(r.headers["location"])
        assert page.status_code == 200 and "NOT DELETED" in page.text and "3 trade(s) in the journal" in page.text
        assert "db06 journal account" in page.text                             # the account is still listed

        # what is offered instead exists, works and is audited with the account's identity
        r = user_client.post(f"/mt5/{aid}/deactivate", follow_redirects=False)
        assert r.status_code == 302 and r.headers["location"] == "/mt5"
        db = SessionLocal()
        try:
            assert db.get(MT5Account, aid).status == "inactive"
            assert db.query(Trade).filter_by(account_id=aid).count() == 3
            a = db.query(AuditLog).filter_by(user_id=uid, action="mt5_connect").order_by(AuditLog.id.desc()).first()
            assert a.detail == f"deactivate account #{aid} DB06 Broker/DB06A (db06 journal account)" and a.actor == "user"
        finally:
            db.close()
    finally:
        _cleanup(("DB06A",))


def test_account_without_trades_is_deleted_as_before(user_client):
    db = SessionLocal()
    try:
        uid = _uid(db)
        acc = _account(db, "DB06B", "db06 empty account")
        db.commit()
        aid = acc.id
    finally:
        db.close()
    try:
        r = user_client.post(f"/mt5/{aid}/delete", follow_redirects=False)
        assert r.status_code == 302 and r.headers["location"] == "/mt5"
        db = SessionLocal()
        try:
            assert db.get(MT5Account, aid) is None
            a = db.query(AuditLog).filter_by(user_id=uid, action="mt5_connect").order_by(AuditLog.id.desc()).first()
            # the audit row carries the identity of what was removed, not only a row number
            assert a.detail == f"delete account #{aid} DB06 Broker/DB06B (db06 empty account)"
        finally:
            db.close()
    finally:
        _cleanup(("DB06B",))


def test_account_with_a_copier_link_is_refused_cleanly(user_client):
    """The copier link is the other row that hangs off an account (two foreign
    keys, no cascade): Postgres failed the delete with a 500, SQLite left a
    link pointing at nothing. Now it is the same refusal."""
    db = SessionLocal()
    try:
        uid = _uid(db)
        master, slave = _account(db, "DB06C", "db06 master"), _account(db, "DB06D", "db06 slave")
        db.add(CopierLink(user_id=uid, master_account_id=master.id, slave_account_id=slave.id))
        db.commit()
        mid, sid = master.id, slave.id
    finally:
        db.close()
    try:
        for aid in (mid, sid):
            r = user_client.post(f"/mt5/{aid}/delete", follow_redirects=False)
            said = unquote(r.headers["location"])
            assert r.status_code == 302 and "NOT DELETED" in said and "1 copier link(s)" in said
            assert "trade(s)" not in said and "Remove its copier link(s) on the Copier page first" in said
        db = SessionLocal()
        try:
            assert db.get(MT5Account, mid) is not None and db.get(MT5Account, sid) is not None
            assert db.query(CopierLink).filter_by(master_account_id=mid, slave_account_id=sid).count() == 1
        finally:
            db.close()
    finally:
        _cleanup(("DB06C", "DB06D"))


def test_another_users_account_is_still_404(user_client):
    db = SessionLocal()
    try:
        other = db.query(User).filter(User.phone != DEMO_PHONE).order_by(User.id).first()
        acc = MT5Account(user_id=other.id, broker="DB06 Broker", server="db06-demo", login="DB06E",
                         account_name="db06 not yours", status="active")
        db.add(acc)
        db.commit()
        aid = acc.id
    finally:
        db.close()
    try:
        assert user_client.post(f"/mt5/{aid}/delete", follow_redirects=False).status_code == 404
        db = SessionLocal()
        try:
            assert db.get(MT5Account, aid) is not None
        finally:
            db.close()
    finally:
        _cleanup(("DB06E",))
