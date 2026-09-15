"""v5.41 (PLAT01) — every user gets its v7 bot_settings row.

WHY. The per-bot migration (release 2.x) ended with an INSERT that copied
each user's v18 row as a v7 row. On production the stale unique index
ix_bot_settings_user_id (one row per user, from before per-bot settings)
was never dropped — the note's DROP named a CONSTRAINT, and the index
survived — so that INSERT was refused, silently, along with every later
registration. Shyam dropped the index on 2026-09-15; this script writes
the rows the INSERT never did, through the ORM so every default applies.

Dry-run by default; `--apply` writes. Idempotent: a user with a v7 row is
left alone. Nothing here touches a v18 row.

Linux box: cd /srv/brotherbot && docker compose exec app python -m scripts.backfill_v7_settings
"""
from __future__ import annotations

import sys
from collections import Counter

from app.database import SessionLocal
from app.models.trading import BotSettings
from app.models.user import User


def counts(db) -> dict:
    return dict(Counter(b.bot for b in db.query(BotSettings).all()))


def missing(db) -> list[User]:
    have = {b.user_id for b in db.query(BotSettings).filter(BotSettings.bot == "v7").all()}
    return [u for u in db.query(User).order_by(User.id.asc()).all() if u.id not in have]


def run(db, apply: bool = False) -> dict:
    before = counts(db)
    users = missing(db)
    if apply:
        for u in users:
            db.add(BotSettings(user_id=u.id, bot="v7"))
        db.commit()
    return {"apply": apply, "before": before, "missing": [u.id for u in users],
            "after": counts(db) if apply else None}


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    apply = "--apply" in argv
    db = SessionLocal()
    try:
        out = run(db, apply=apply)
    finally:
        db.close()
    tag = "APPLIED" if apply else "DRY RUN"
    print(f"{tag}: bot_settings per bot before: {out['before']} · users without a v7 row: "
          f"{len(out['missing'])} {out['missing'][:30]}")
    if apply:
        print(f"after: {out['after']}")
    elif out["missing"]:
        print("re-run with --apply to write")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
