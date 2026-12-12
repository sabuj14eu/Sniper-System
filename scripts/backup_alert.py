"""Tell every admin that the nightly backup failed (v5.226). Called by `scripts/backup.sh`, never by a request.

    docker compose exec -T app python -m scripts.backup_alert "Nightly database backup FAILED: <reason>"

One in-app notice per admin who has access, and a Telegram message to each admin who has connected a bot — through
`notify_user`, the same road every other platform notice takes. It writes notification rows and nothing else.

This message is the SECOND line of defence. It cannot be sent when the platform or the database is what failed, and
it is never sent when the job simply does not run. The first line is the watcher `backup_freshness`
(`services/engineering.py`), which judges the newest backup by its age — silence is caught there.
"""
from __future__ import annotations

import html
import os
import sys

os.environ.setdefault("BB_SWEEPER_ENABLED", "false")


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    text = " ".join(argv).strip()[:600]
    if not text:
        print("nothing to send: give the reason as the argument")
        return 2
    from app.database import SessionLocal
    from app.models.user import User
    from app.services.notify import notify_user

    db = SessionLocal()
    try:
        told = 0
        for admin in db.query(User).filter(User.role.in_(("admin", "superadmin"))).all():
            if not admin.has_access:
                continue
            notify_user(db, admin.id, "system", "🔴 Database backup", text, telegram_event="system_alert", commit=False,
                        telegram_text=f"<b>🔴 Database backup</b>\n{html.escape(text)}")
            told += 1
        db.commit()
        print(f"backup notice written for {told} admin(s)")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
