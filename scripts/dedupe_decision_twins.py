"""v5.38 — remove DUPLICATE decision rows, with every field of each removed
row written to audit_log first (the v5.23 twin pattern).

WHY. `/webhooks/brain/decision` appended one row per post, and two senders
re-post by design: the executor-outcome cron (every 10 minutes, the same
tickets) and the 1–6 Sep reconstruction (replayable). Before v5.38 that
meant one row per re-post. The ingest is now idempotent for rows that
carry an identity; this script cleans what was stored before that.

A twin group is rows sharing the same identity (decision_identity in
webhooks.py): an executor_outcome for one (signal_id, ticket), or a
backfill row for one (signal_id, status, ts). Rows WITHOUT an identity
(live gate decisions) are never touched — a gate that said rejected twice
said it twice, and that is a fact.

Keeps the LOWEST id (first heard). Dry-run by default; `--apply` writes.

Linux box: cd /srv/brotherbot && docker compose exec app python -m scripts.dedupe_decision_twins
"""
from __future__ import annotations

import json
import sys

from app.database import SessionLocal
from app.models.trading import DecisionEvent
from app.models.user import AuditLog
from app.routers.webhooks import decision_identity


def find_twins(db) -> list[list[DecisionEvent]]:
    groups: dict[tuple, list[DecisionEvent]] = {}
    for row in db.query(DecisionEvent).order_by(DecisionEvent.id.asc()).all():
        ident = decision_identity(row.raw_payload or {})
        if ident is None:
            continue
        groups.setdefault(ident, []).append(row)
    return [g for g in groups.values() if len(g) > 1]


def not_covered(db) -> tuple[int, list[str]]:
    """Rows this tool NEVER touches although `scripts/integrity_readonly.sql` (Q03j) counts them: rows with no
    identity that share (signal_ref, status, event_time). By the v5.38 rule a gate that said it twice said it
    twice; whether two such rows with one timestamp are a re-post is not decided here. Read-only: a count of the
    EXTRA rows and a few examples."""
    groups: dict[tuple, list[int]] = {}
    q = (db.query(DecisionEvent).filter(DecisionEvent.signal_ref != "", DecisionEvent.event_time.isnot(None))
         .order_by(DecisionEvent.id.asc()))
    for row in q.all():
        if decision_identity(row.raw_payload or {}) is None:
            groups.setdefault((row.signal_ref, row.status, row.event_time), []).append(row.id)
    twins = [(k, ids) for k, ids in groups.items() if len(ids) > 1]
    return (sum(len(ids) - 1 for _, ids in twins),
            [f"{k[0]} {k[1]} at {k[2]:%Y-%m-%d %H:%M:%S}: rows {ids[:6]}" for k, ids in twins[:8]])


def _facts(row: DecisionEvent) -> dict:
    return {c.name: (getattr(row, c.name).isoformat() if hasattr(getattr(row, c.name), "isoformat")
                     else getattr(row, c.name)) for c in row.__table__.columns}


def run(db, apply: bool = False, actor: str = "decision-twins-v1") -> dict:
    out = {"apply": apply, "groups": 0, "removed": [], "kept": []}
    for group in find_twins(db):
        keep, rest = group[0], group[1:]
        out["groups"] += 1
        out["kept"].append(keep.id)
        for row in rest:
            out["removed"].append({"id": row.id, "kept_id": keep.id, "signal_ref": row.signal_ref,
                                   "identity": list(decision_identity(row.raw_payload or {}))})
            if apply:
                db.add(AuditLog(actor=actor, action="decision_twin_removed",
                                detail=json.dumps({"kept_id": keep.id, "row": _facts(row)}, default=str)[:60000]))
                db.delete(row)
    if apply:
        db.commit()
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    apply = "--apply" in argv
    db = SessionLocal()
    try:
        out = run(db, apply=apply)
    finally:
        db.close()
    tag = "APPLIED" if apply else "DRY RUN"
    print(f"{tag}: {out['groups']} twin group(s), {len(out['removed'])} row(s) "
          f"{'removed' if apply else 'would be removed'}; every removed row's fields are in "
          f"audit_log (decision_twin_removed)")
    for r in out["removed"][:40]:
        print(f"  row {r['id']} → kept {r['kept_id']} · {r['signal_ref']} · {r['identity']}")
    if not apply and out["removed"]:
        print("re-run with --apply to write")
    db = SessionLocal()
    try:
        extra, examples = not_covered(db)
    finally:
        db.close()
    print(f"NOT covered by this tool: {extra} extra row(s) with no identity that share (signal_ref, status, "
          "event_time) with an earlier row — counted, never removed (a gate that said it twice said it twice)")
    for x in examples:
        print(f"  {x}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
