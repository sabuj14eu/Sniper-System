"""The lane-resolve-v2 migration: five nullable columns on `lane_observations`. Nothing else.

WHY. The frozen outcome resolver (lane-resolve-v1) may credit a take-profit on the bar that fills the limit.
The correction is a NEW ruleset stored BESIDE the old one (app/services/resolve_v2.py, collector_v2.py): no
stored v1 value is touched, so the new reading needs its own columns.

WHAT IT DOES. Without --apply it only READS and prints which of the five columns exist. With --apply it adds
the ones that are missing -- all nullable, no default, no index, no constraint -- and reads the table back.
It updates no row, drops nothing and alters no existing column: every `outcome`, `outcome_r`, `ruleset` and
`evaluated_at` is byte-for-byte what it was. It can be run again: a column already present is left alone.

    docker compose run --rm --no-deps app python -m scripts.migrate_resolve_v2 --apply

ORDER (as 5.223): backup -> build -> THIS -> restart -> verify. The old code neither reads nor writes these
columns, so adding them changes nothing for it; the new code then starts on a schema the startup guard
recognises. Started without it, the web app answers 503 with the five ALTER lines (schema guard), and the
sweeper keeps recording and scoring v1 and skips the v2 step (the columns are deferred in the model).
"""
from __future__ import annotations

import argparse

from sqlalchemy import inspect, text

TABLE = "lane_observations"
# name -> DDL type. Postgres and SQLite both accept these as written.
COLUMNS = {
    "outcome_v2": "VARCHAR(16)",
    "outcome_r_v2": "DOUBLE PRECISION",
    "fill_bar_v2": "VARCHAR(32)",
    "v2_detail": "JSON",
    "evaluated_v2_at": "TIMESTAMP WITH TIME ZONE",
}


def missing_columns(engine) -> list[str]:
    have = {c["name"] for c in inspect(engine).get_columns(TABLE)}
    return [c for c in COLUMNS if c not in have]


def add_columns(engine) -> list[str]:
    added = missing_columns(engine)
    with engine.begin() as conn:
        for name in added:
            conn.execute(text(f"ALTER TABLE {TABLE} ADD COLUMN {name} {COLUMNS[name]}"))
    return added


def main(argv=None, engine=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true", help="write; without it the tool only reads")
    args = ap.parse_args(argv)
    if engine is None:
        from app.database import engine as app_engine

        engine = app_engine
    if TABLE not in inspect(engine).get_table_names():
        print(f"`{TABLE}` does not exist in this database: a first start creates it WITH the columns. Nothing to do.")
        return 0
    missing = missing_columns(engine)
    print(f"`{TABLE}` columns for lane-resolve-v2: "
          f"{'all five present' if not missing else 'MISSING ' + ', '.join(missing)}")
    if not args.apply:
        for name in missing:
            print(f"  would run: ALTER TABLE {TABLE} ADD COLUMN {name} {COLUMNS[name]};")
        print("READ ONLY -- nothing was written. Add --apply to migrate.")
        return 0
    added = add_columns(engine)
    still = missing_columns(engine)
    print(f"columns added: {', '.join(added) if added else 'none (already present)'}")
    with engine.connect() as conn:
        total = conn.execute(text(f"SELECT COUNT(*) FROM {TABLE}")).scalar()
        read = conn.execute(text(f"SELECT COUNT(*) FROM {TABLE} WHERE evaluated_v2_at IS NOT NULL")).scalar()
    print(f"{total} row(s) in `{TABLE}`; {read} already read under v2; no row was updated by this script.")
    print("MIGRATED -- all five columns present: " + ("YES" if not still else "NO -- still missing " + ", ".join(still)))
    return 0 if not still else 1


if __name__ == "__main__":
    raise SystemExit(main())
