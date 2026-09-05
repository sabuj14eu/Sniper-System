"""v5.30 — the 7-day soak board as terminal text (and, with --record,
appended to audit_log so the evidence outlives the page).

Linux box: cd /srv/brotherbot && docker compose exec app python -m scripts.soak_report --record
"""
from __future__ import annotations

import sys

from app.database import SessionLocal
from app.services.soak import as_text, board, record_snapshot


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    db = SessionLocal()
    try:
        b = record_snapshot(db, actor="scripts.soak_report") if "--record" in argv else board(db)
        print(as_text(b))
        if "--record" in argv:
            print("\nsnapshot recorded to audit_log (action soak_snapshot)")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
