"""v5.30/v5.31 — the 7-day soak board as terminal text; with --record,
ONE immutable record is appended to soak_snapshots (read at
/admin/soak-history). The page never runs this; the command does.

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
            ident = b.get("identity", {})
            commit = ident.get("git_commit") or ""
            print(f"\nsnapshot #{b.get('snapshot_id')} recorded to soak_snapshots — "
                  f"platform v{ident.get('app_version')} "
                  f"{('commit ' + commit[:8]) if commit else 'commit UNKNOWN (no BB_GIT_COMMIT)'} · schema "
                  f"{ident.get('schema', {}).get('state')} · read it at /admin/soak-history")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
