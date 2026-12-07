"""v5.258 — correct the trades joined to a signal of another instrument (`services/trade_link_repair`).

READS ONLY unless `--apply <digest>` is given, and then does exactly the plan with that digest or nothing.

Linux box:  cd /srv/brotherbot && docker compose exec -T app python -m scripts.repair_trade_links
            cd /srv/brotherbot && docker compose exec -T app python -m scripts.repair_trade_links --apply <digest> --actor shyam
"""
from __future__ import annotations

import sys

from app.database import SessionLocal
from app.services import trade_link_repair as R


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    db = SessionLocal()
    try:
        if "--apply" not in argv:
            p = R.plan(db)
            print(R.as_text(p))
            print("READ-ONLY: nothing was changed." + (f" To do exactly this: --apply {p['digest']} --actor <who said so>" if p["items"] else ""))
            return 0
        digest = argv[argv.index("--apply") + 1] if len(argv) > argv.index("--apply") + 1 else ""
        actor = argv[argv.index("--actor") + 1] if "--actor" in argv and len(argv) > argv.index("--actor") + 1 else ""
        if not digest or not actor:
            print("REFUSED: --apply needs the plan digest and --actor <who said so>. Nothing was changed.")
            return 2
        out = R.apply(db, digest, f"{actor} (owner's word, scripts.repair_trade_links)"[:64])
        if out["refused"]:
            print("REFUSED: " + out["refused"])
            print(R.as_text(out["plan"]))
            return 2
        print(f"DONE: {out['done']} trade link(s) corrected, each written on its signal's timeline and in the audit log.")
        if out["done"]:
            print("AFTER — " + R.as_text(out["after"]))
        return 0
    finally:
        db.rollback()
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
