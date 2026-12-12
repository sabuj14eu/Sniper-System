"""📦 The archive step every twin clean-up shares: copy the row whole into `quarantined_rows`, delete it from its live
table, and prove both before the caller commits. Nothing here selects a row — the caller's plan does — and
nothing here commits.

The snapshot is the SAME shape `scripts/quarantine_seed.py` writes (every column, datetimes as ISO text), so a
batch written here is put back by the tool that already exists:

    python -m scripts.quarantine_seed --restore BATCH                       (dry run)
    python -m scripts.quarantine_seed --restore BATCH --apply --yes --actor NAME --dump-file /backups/FILE

(`tests/test_integrity_twin_archive.py` holds the two snapshot functions equal and runs the round trip.)
"""
from __future__ import annotations

import secrets
from datetime import date, datetime

from sqlalchemy import delete, select

from app.models.platform import QuarantinedRow
from app.models.user import utcnow


class Failed(Exception):
    """A check inside the transaction did not hold: the caller rolls back and prints this."""


def new_batch(prefix: str) -> str:
    return f"{prefix}-{utcnow():%Y%m%dT%H%M%SZ}-{secrets.token_hex(3)}"


def snapshot(table, row: dict) -> dict:
    out = {}
    for c in table.columns:
        v = row[c.name]
        out[c.name] = v.isoformat() if isinstance(v, (datetime, date)) else v
    return out


def rows_by_id(db, table, ids, lock: bool = False) -> list[dict]:
    out: list[dict] = []
    ids = sorted(set(ids))
    for i in range(0, len(ids), 500):
        q = select(table).where(table.c.id.in_(ids[i:i + 500])).order_by(table.c.id)
        if lock:
            q = q.with_for_update()
        out += [dict(r) for r in db.execute(q).mappings()]
    return out


def archive_and_delete(db, table, ids, batch: str, reason: str, actor: str) -> int:
    """Move these rows of `table` into the archive, inside the caller's transaction. Raises `Failed` when the
    archive does not hold exactly what was read or a row is still live afterwards."""
    ids = sorted(set(ids))
    rows = rows_by_id(db, table, ids, lock=True)
    if [r["id"] for r in rows] != ids:
        raise Failed(f"{table.name}: {len(ids)} row(s) were selected and {len(rows)} could be read — a row changed "
                     "or went away between the plan and the apply")
    snaps = {r["id"]: snapshot(table, r) for r in rows}
    now = utcnow()
    for pk, snap in snaps.items():
        db.add(QuarantinedRow(batch=batch, source_table=table.name, source_pk=pk, row=snap, reason=reason,
                              quarantined_at=now, actor=actor))
    db.flush()
    gone = 0
    for i in range(0, len(ids), 500):
        gone += db.execute(delete(table).where(table.c.id.in_(ids[i:i + 500]))).rowcount
    if gone != len(ids):
        raise Failed(f"deleting from {table.name} removed {gone} row(s), expected {len(ids)}")
    qt = QuarantinedRow.__table__
    kept = {q.source_pk: q.row for q in db.execute(
        select(qt.c.source_pk, qt.c.row).where(qt.c.batch == batch, qt.c.source_table == table.name))}
    if kept != snaps:
        raise Failed(f"the archive holds {len(kept)} {table.name} row(s) for batch {batch}, the selection is "
                     f"{len(snaps)} — or a snapshot differs from the row that was read")
    if rows_by_id(db, table, ids):
        raise Failed(f"selected row(s) are still in {table.name}")
    return gone
