"""v5.136 — pull the official macro series (FRED) by hand and print the receipt.

Linux box: cd /srv/brotherbot && docker compose exec -T app python -m scripts.macro_pull
"""
from __future__ import annotations

import sys

from app.database import SessionLocal
from app.services.macro_sources import pull_all


def main(argv=None) -> int:
    db = SessionLocal()
    try:
        res = pull_all(db)
    finally:
        db.close()
    rc = res["receipt"]
    print(f"macro sources: {rc['ok']}/{rc['series']} series OK · {rc['new']} new observations · "
          f"{rc['revised']} revisions")
    for k, v in sorted(res["results"].items()):
        print(f"  {k:16s} {v['state']:18s} {v.get('label', '')} — {v['note']}")
    return 0 if rc["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
