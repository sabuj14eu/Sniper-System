"""Remove twin trade rows (same user, account, ticket) — DRY-RUN unless --apply.

    docker compose exec app python -m scripts.dedupe_trade_twins           # show
    docker compose exec app python -m scripts.dedupe_trade_twins --apply   # do it

Keeps the row that carries the close, else the first written; logs every
removal to audit_log with the row's facts; refuses groups that disagree
on symbol/direction. Run BEFORE creating the unique index (v5.23).
"""
from __future__ import annotations

import json
import sys

from app.database import SessionLocal
from app.services.trade_twins import dedupe


def main() -> int:
    apply = "--apply" in sys.argv
    db = SessionLocal()
    try:
        rep = dedupe(db, apply=apply)
    finally:
        db.close()
    print(json.dumps(rep, indent=2, default=str))
    print(f"\n{'APPLIED' if apply else 'DRY RUN'}: {rep['groups']} twin group(s), "
          f"{len(rep['removed'])} row(s) {'removed' if apply else 'would be removed'}, "
          f"{len(rep['refused'])} refused.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
