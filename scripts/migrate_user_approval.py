"""🧱 The 5.223 migration: four columns on `users`, and the accounts that keep their access — named by ID (v5.223).

WHY THIS EXISTS. 5.223 makes registration a request an admin decides. `users` gains `approval_status`,
`approval_by_id`, `approval_at` and `access_level`. The database default for every existing row is
PENDING_APPROVAL: nobody is approved by a default, so on the day of the migration every account is locked out
EXCEPT the ones a human names here. Shyam named his by ID on 2026-11-23.

WHAT IT DOES. Without --apply it only READS and prints: which of the four columns exist, and every account with
the status it would have. With --apply it

  1. adds the columns that are missing (the model's own names and types; nothing is dropped or altered);
  2. sets APPROVED on exactly the ids in --approve, and `full` page access on exactly the ids in --full;
  3. writes one audit row per account it approved, actor `script:migrate_user_approval`.

    docker compose run --rm --no-deps app python -m scripts.migrate_user_approval --approve 1,2,3,4,14 --full 14

IDS, NEVER NAMES; NO DEFAULT. An id that does not exist is a refusal and nothing is written. An id in --full that
is not in --approve is a refusal. Run it BEFORE the new code is started: the old code neither reads nor writes
these columns, so adding them changes nothing for it, and the new code then starts on a schema it recognises
(the startup schema guard answers 503 with the ALTER lines otherwise). It can be run again: an account already
APPROVED is left exactly as it is.
"""
from __future__ import annotations

import argparse

from sqlalchemy import inspect, text

ACTOR = "script:migrate_user_approval"
WHY = "existed before approval was introduced; kept by Shyam's list of 2026-11-23"

# name -> DDL fragment. Postgres and SQLite both accept these as written.
COLUMNS = {
    "approval_status": "VARCHAR(24) NOT NULL DEFAULT 'PENDING_APPROVAL'",
    "approval_by_id": "INTEGER REFERENCES users(id)",
    "approval_at": "TIMESTAMP WITH TIME ZONE",
    "access_level": "VARCHAR(16) NOT NULL DEFAULT 'standard'",
}


def missing_columns(engine) -> list[str]:
    have = {c["name"] for c in inspect(engine).get_columns("users")}
    return [c for c in COLUMNS if c not in have]


def add_columns(engine) -> list[str]:
    added = missing_columns(engine)
    with engine.begin() as conn:
        for name in added:
            conn.execute(text(f"ALTER TABLE users ADD COLUMN {name} {COLUMNS[name]}"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_users_approval_status ON users (approval_status)"))
    return added


def _ids(raw: str) -> list[int]:
    return sorted({int(x) for x in (raw or "").split(",") if x.strip()})


def main(argv=None, engine=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--approve", required=True, help="user IDs that keep their access, comma-separated; there is no default")
    ap.add_argument("--full", default="", help="of those, the IDs that keep every user page (the rest get the standard list)")
    ap.add_argument("--apply", action="store_true", help="write; without it the tool only reads")
    args = ap.parse_args(argv)
    try:
        approve, full = _ids(args.approve), _ids(args.full)
    except ValueError:
        print("REFUSED: --approve and --full want user IDs (numbers), comma-separated. Nothing was written.")
        return 2
    if not approve:
        print("REFUSED: --approve is empty — every account would be locked out. Nothing was written.")
        return 2
    if [i for i in full if i not in approve]:
        print(f"REFUSED: --full names {[i for i in full if i not in approve]}, not in --approve. Nothing was written.")
        return 2

    if engine is None:
        from app.database import engine as app_engine

        engine = app_engine
    missing = missing_columns(engine)
    print(f"`users` columns for 5.223: {'all four present' if not missing else 'MISSING ' + ', '.join(missing)}")

    with engine.connect() as conn:
        rows = conn.execute(text("SELECT id, role, email, phone, name, is_suspended FROM users ORDER BY id")).all()
    known = {r[0] for r in rows}
    absent = [i for i in approve if i not in known]
    print(f"{len(rows)} account(s) · to approve: {approve} · full page access: {full or 'none'}")
    for r in rows:
        if r[0] in approve:
            print(f"  APPROVE  #{r[0]:<4} {r[1]:<10} {'suspended ' if r[5] else ''}{r[2] or r[3] or '-'}  {r[4]!r}"
                  f"  pages: {'all (admin)' if r[1] in ('admin', 'superadmin') else 'full' if r[0] in full else 'standard'}")
    print(f"  PENDING_APPROVAL (no access) for the other {len([r for r in rows if r[0] not in approve])} account(s)")
    if absent:
        print(f"REFUSED: id(s) {absent} do not exist in `users`. The list does not match this database — nothing was written.")
        return 2
    if not any(r[0] in approve and r[1] == "superadmin" and not r[5] for r in rows):
        print("REFUSED: no un-suspended super-admin is on the --approve list — nobody could approve anyone afterwards. "
              "Nothing was written.")
        return 2
    if not args.apply:
        print("READ ONLY — nothing was written. Add --apply to migrate.")
        return 0

    added = add_columns(engine)
    print(f"columns added: {', '.join(added) if added else 'none (already present)'}")
    with engine.begin() as conn:
        newly = [r[0] for r in conn.execute(text(
            "SELECT id FROM users WHERE approval_status <> 'APPROVED' ORDER BY id")).all() if r[0] in approve]
        for uid in newly:
            conn.execute(text("UPDATE users SET approval_status = 'APPROVED', approval_at = CURRENT_TIMESTAMP "
                              "WHERE id = :i"), {"i": uid})
            conn.execute(text(
                "INSERT INTO audit_logs (user_id, actor, action, detail, ip, device, country, created_at) "
                "VALUES (:i, :a, 'user_approve', :d, '', '', '', CURRENT_TIMESTAMP)"),
                {"i": uid, "a": ACTOR, "d": f"PENDING_APPROVAL -> APPROVED · {WHY}"})
        for uid in full:
            conn.execute(text("UPDATE users SET access_level = 'full' WHERE id = :i AND access_level <> 'full'"), {"i": uid})
        after = conn.execute(text(
            "SELECT id, role, approval_status, access_level, is_suspended FROM users ORDER BY id")).all()
    print(f"approved now: {newly or 'none (already approved)'}")
    counts: dict = {}
    for r in after:
        counts[r[2]] = counts.get(r[2], 0) + 1
    print("status counts: " + " · ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    for r in after:
        if r[2] == "APPROVED":
            print(f"  #{r[0]:<4} {r[1]:<10} APPROVED{' + suspended' if r[4] else ''} · pages "
                  f"{'all (admin)' if r[1] in ('admin', 'superadmin') else r[3]}")
    approved = sorted(r[0] for r in after if r[2] == "APPROVED")
    ok = all(i in approved for i in approve)
    extra = [i for i in approved if i not in approve]
    print(f"MIGRATED — every id on the --approve list is APPROVED: {'YES' if ok else 'NO — read the lines above'}"
          + (f" · also approved, by an admin's own decision: {extra}" if extra else " · and nobody else is"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
