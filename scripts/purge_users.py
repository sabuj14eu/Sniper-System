"""👥 Audit every account, and remove the ones not on the keep list (v5.223).

WHY THIS EXISTS. On 2026-11-23 Shyam found about sixty accounts he did not recognise: random-looking emails,
phones and countries. Until 5.222 `/register` wrote an account row for anyone who posted the form, with no
approval. He named the accounts to keep BY ID and ordered the rest removed, with their sessions, tokens and
permissions, after a backup.

WHAT IT DOES. Without flags it only READS: one line per account — status, whether the address was ever
verified, whether anyone ever logged in, live sessions, API keys and when one was last used, what the account
owns, the IP the registration came from — split into KEEP and REMOVE, then the totals.

    docker compose exec -T app python -m scripts.purge_users --keep 1,2,3,4,14

THE KEEP LIST IS IDS, NEVER NAMES. There is no default and no "all": an id that does not exist is a refusal, and
so is an administrator that is not on the list (an admin is never removed, so a list that leaves one out is a
list somebody should read again).

It deletes nothing without ALL of: --apply, --yes, and --dump-file pointing at a database backup the container
can see (./backups on the host is /backups here), written in the last few hours. Then, for each account not on
the list: its sessions, API keys, trusted devices, settings and notifications are deleted with it; its audit
rows are KEPT, by name, with the user reference cleared; one `user_delete` audit row records the removal.

An account that OWNS DATA (an MT5 account, trades, experiments, wallet rows — anything beyond what registration
itself creates), or whose API key was used in the last seven days (something running signs in as it), is LEFT
and named, unless --include-with-data says otherwise. Read the dry run before deciding.
"""
from __future__ import annotations

import argparse
import os
import time
from collections import Counter

from app.database import SessionLocal
from app.models.platform import ApiKey
from app.models.user import AuditLog, User, UserSession
from app.services.user_admin import Refused, data_tables, delete_user, footprint, live_keys

ACTOR = "script:purge_users"


def _d(dt) -> str:
    return dt.strftime("%Y-%m-%d") if dt else "never"


def _line(db, u: User) -> tuple[str, dict]:
    fp = footprint(db, u.id)
    owns = data_tables(fp) + live_keys(db, u.id)
    keys = db.query(ApiKey).filter_by(user_id=u.id, active=True).all()
    key_used = max((k.last_used_at for k in keys if k.last_used_at), default=None)
    reg = (db.query(AuditLog).filter_by(user_id=u.id, action="register").order_by(AuditLog.id.asc()).first())
    facts = {"verified": u.is_verified, "logged_in": u.last_login_at is not None, "owns": owns,
             "reg_ip": (reg.ip if reg else "") or "not recorded",
             "sessions": db.query(UserSession).filter_by(user_id=u.id, revoked=False).count()}
    text = (f"  #{u.id:<4} {u.role:<10} {u.account_status:<16} "
            f"{'verified' if u.is_verified else 'NEVER-VERIFIED':<14} "
            f"login {_d(u.last_login_at):<10} sessions {facts['sessions']:<2} "
            f"keys {len(keys)}{' (used ' + _d(key_used) + ')' if keys else '':<18} "
            f"joined {_d(u.created_at)}  ip {facts['reg_ip']:<15}  "
            f"{(u.email or u.phone or '-')!s:<34} {u.name!r} {u.country!r}"
            + (f"\n        OWNS DATA: {', '.join(owns)}" if owns else ""))
    return text, facts


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--keep", required=True, help="user IDs to keep, comma-separated (e.g. 1,2,3,4,14); there is no default")
    ap.add_argument("--apply", action="store_true", help="remove every account not on --keep (needs --yes and --dump-file)")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--dump-file", default="", help="a database backup, as the container sees it (/backups/…)")
    ap.add_argument("--max-dump-age-h", type=float, default=6.0)
    ap.add_argument("--include-with-data", action="store_true",
                    help="also remove accounts that own data (MT5 accounts, trades, experiments, …) WITH that data")
    args = ap.parse_args(argv)

    try:
        keep = sorted({int(x) for x in args.keep.split(",") if x.strip()})
    except ValueError:
        print("REFUSED: --keep wants user IDs (numbers), comma-separated. Nothing was read or deleted.")
        return 2
    if not keep:
        print("REFUSED: --keep is empty. Nothing was read or deleted.")
        return 2
    if args.apply and not args.yes:
        print("REFUSED: --apply needs --yes. Nothing was deleted.")
        return 2
    applying = args.apply and args.yes

    db = SessionLocal()
    try:
        users = db.query(User).order_by(User.id.asc()).all()
        by_id = {u.id: u for u in users}
        missing = [i for i in keep if i not in by_id]
        admins_out = [u.id for u in users if u.is_admin and u.id not in keep]
        print(f"USER AUDIT — {len(users)} accounts in `users` · keep list {keep} · "
              f"{'APPLY' if applying else 'DRY RUN (nothing changes)'}")

        print("\nKEEP — never touched by this tool:")
        for i in keep:
            if i in by_id:
                print(_line(db, by_id[i])[0])
        doomed = [u for u in users if u.id not in keep]
        print(f"\nREMOVE — {len(doomed)} account(s) not on the keep list:")
        tally: Counter = Counter()
        ips: Counter = Counter()
        with_data = []
        for u in doomed:
            text, facts = _line(db, u)
            print(text)
            tally["never verified" if not facts["verified"] else "verified"] += 1
            tally["ever logged in" if facts["logged_in"] else "never logged in"] += 1
            if facts["sessions"]:
                tally["with a live session"] += 1
            if facts["owns"]:
                with_data.append(u.id)
            ips[facts["reg_ip"]] += 1
        print("\nTOTALS for the accounts to remove: " + (" · ".join(f"{k} {v}" for k, v in sorted(tally.items())) or "none"))
        print(f"  registration IPs: {len(ips)} distinct · most used: "
              + (", ".join(f"{ip} ×{n}" for ip, n in ips.most_common(5)) or "none"))
        print(f"  own data: {len(with_data)} account(s){' — ids ' + str(with_data) if with_data else ''}"
              + ("" if not with_data or args.include_with_data else " — these are LEFT unless --include-with-data"))

        if missing:
            print(f"\nREFUSED: keep id(s) {missing} do not exist in `users`. The list does not match this database — "
                  "nothing was deleted.")
            return 2
        if admins_out:
            print(f"\nREFUSED: administrator id(s) {admins_out} are not on the keep list. An admin is never removed "
                  "by this tool; add them to --keep (or demote them by hand first). Nothing was deleted.")
            return 2
        if not applying:
            print("\nDRY RUN — nothing was changed. To remove: --apply --yes --dump-file /backups/<fresh backup>.")
            return 0

        if not args.dump_file or not os.path.isfile(args.dump_file):
            print(f"\nREFUSED: no backup at {args.dump_file or '(no --dump-file)'} — the container sees the host's "
                  "./backups as /backups. Run scripts/backup.sh first. Nothing was deleted.")
            return 2
        age_h = (time.time() - os.path.getmtime(args.dump_file)) / 3600.0
        size = os.path.getsize(args.dump_file)
        if age_h > args.max_dump_age_h or size < 10_000:
            print(f"\nREFUSED: the backup {args.dump_file} is {age_h:.1f} h old and {size} bytes — it must be newer "
                  f"than {args.max_dump_age_h:g} h and a real dump. Nothing was deleted.")
            return 2
        print(f"\nbackup accepted: {args.dump_file} · {size / 1e6:.1f} MB · {age_h * 60:.0f} min old")

        removed, left = 0, []
        for u in doomed:
            uid = u.id
            try:
                out = delete_user(db, u, actor=ACTOR, allow_data=args.include_with_data)
            except Refused as exc:
                db.rollback()
                left.append(uid)
                print(f"  LEFT   #{uid}: {exc}")
                continue
            removed += 1
            print(f"  REMOVED {out['summary']} · " + ", ".join(f"{k}={v}" for k, v in sorted(out["removed"].items())))

        db.expire_all()
        after = db.query(User).order_by(User.id.asc()).all()
        print(f"\nDONE — removed {removed} account(s); left {len(left)}{' ' + str(left) if left else ''}. "
              f"`users` now holds {len(after)} row(s):")
        for u in after:
            print(_line(db, u)[0])
        kept_ok = all(i in {u.id for u in after} for i in keep)
        print(f"\nkeep list intact: {'YES — ' + str(keep) if kept_ok else 'NO — STOP AND RESTORE THE BACKUP'}")
        return 0 if kept_ok else 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
