"""`audit_logs` — nothing made them immutable. The ORM now refuses to edit or delete an audit row, in the pattern
of `QuarantineImmutable` / `TerminalSignalImmutable`.

ONE legitimate writer exists and is NOT broken: `user_admin.delete_user` clears `user_id` on a deleted user's
rows (the foreign key would otherwise block the delete) and prefixes the detail with who the user was. It is a
single Core UPDATE statement, which mapper events do not see — the same limit the other three guards have.
"""
import pytest

from app.database import SessionLocal
from app.models.user import AuditLog


def _row(db, detail="immutable test"):
    a = AuditLog(actor="pytest", action="immutable_test", detail=detail)
    db.add(a)
    db.commit()
    return a


def test_an_audit_row_cannot_be_edited_or_deleted_through_the_orm(client):
    from app.models.user import AuditImmutable

    db = SessionLocal()
    try:
        a = _row(db)
        a.detail = "rewritten"
        with pytest.raises(AuditImmutable):
            db.commit()
        db.rollback()
        a = db.get(AuditLog, a.id)
        assert a.detail == "immutable test"
        db.delete(a)
        with pytest.raises(AuditImmutable):
            db.commit()
        db.rollback()
        assert db.get(AuditLog, a.id) is not None
    finally:
        db.close()


def test_writing_new_audit_rows_still_works(client):
    from app.services.audit import audit

    db = SessionLocal()
    try:
        before = db.query(AuditLog).filter_by(action="immutable_test_new").count()
        audit(db, "immutable_test_new", "one", actor="pytest")
        audit(db, "immutable_test_new", "two", actor="pytest")
        assert db.query(AuditLog).filter_by(action="immutable_test_new").count() == before + 2
    finally:
        db.close()
