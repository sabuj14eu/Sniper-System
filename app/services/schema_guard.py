"""🧱 STARTUP SCHEMA GUARD — code ahead of its migration is DOWN, not
degraded (v5.26).

WHY THIS EXISTS. `create_all` creates MISSING TABLES and nothing else:
it never adds a column to an existing table and never creates an index
on one (v5.23 said so in its migration note). So a deploy that ships a
model change without its ALTER starts cleanly, serves 200s, and then
fails on the first query that touches the new column — a 500 on one
page, a silent blank on another (the v4.33 shape), a brief writer that
"last failed" with a message only visible on /desk. That is a platform
running a schema it does not have, which is the health-endpoint lie
(Iron Rule 5) told by the platform about itself.

WHAT IT DOES. At startup, compares every column and every named index
in `Base.metadata` against the live database. A missing column or
table makes the app DOWN: `/readyz` answers 503 naming the exact
`table.column` and the ALTER to run, and every other request gets the
same page instead of a page that will 500 somewhere below the fold.
`/healthz` stays 200 — the process IS up; it is the schema that is not.
A missing index is DEGRADED, not DOWN: the rows are all there and every
query answers, only a guarantee (uniqueness, speed) is absent — named,
with the CREATE to run, and shown on /admin/engineering.

`BB_SCHEMA_GUARD=warn` logs instead of blocking. That is an explicit
choice written in the environment, never the default: the default is
that a half-migrated platform says so on every page.

NOT A GATE ON ANYTHING TRADING. Nothing here reads a signal or a level.
"""
from __future__ import annotations

import logging

from sqlalchemy import UniqueConstraint, inspect

RULE = "schema-guard-v1"
MATCH, DEGRADED, DOWN, UNCHECKED = "MATCH", "DEGRADED", "DOWN", "UNCHECKED"

log = logging.getLogger("brotherbot.schema")


def _ddl_type(col, dialect) -> str:
    try:
        return col.type.compile(dialect=dialect)
    except Exception:                            # noqa: BLE001 — a hint, never a crash
        return str(col.type)


def _model_unique_sets(table) -> set[tuple]:
    """Every column set the MODEL declares unique: primary key, unique
    constraints, unique indexes, `unique=True` columns."""
    sets = {tuple(sorted(c.name for c in table.primary_key.columns))}
    for con in table.constraints:
        if isinstance(con, UniqueConstraint):
            sets.add(tuple(sorted(c.name for c in con.columns)))
    for idx in table.indexes:
        if idx.unique:
            sets.add(tuple(sorted(c.name for c in idx.columns)))
    for col in table.columns:
        if col.unique:
            sets.add((col.name,))
    return sets


def _stray_unique(insp, table) -> list[dict]:
    """UNIQUE indexes/constraints the database enforces that the model does
    not declare, by column set. Partial (WHERE) indexes are the model's own
    v5.23 shape and are matched by name instead."""
    declared = _model_unique_sets(table)
    found = []
    try:
        db_idx = [{"name": i.get("name"), "cols": i.get("column_names") or [],
                   "unique": bool(i.get("unique")), "kind": "index"}
                  for i in insp.get_indexes(table.name)]
        db_idx += [{"name": u.get("name"), "cols": u.get("column_names") or [],
                    "unique": True, "kind": "constraint"}
                   for u in insp.get_unique_constraints(table.name)]
    except Exception:                            # noqa: BLE001 — some dialects lack one
        return found
    for i in db_idx:
        if not i["unique"] or not i["name"]:
            continue                             # by column set, never by name: production's
                                                 # stray carried the model's own index name
        if str(i["name"]).startswith("sqlite_autoindex"):
            continue
        cols = tuple(sorted(c for c in i["cols"] if c))
        if cols and cols not in declared:
            found.append({"name": i["name"], "cols": ", ".join(cols), "kind": i["kind"]})
    return found


def check_schema(engine) -> dict:
    """Never raises. Every branch returns the same keys."""
    from app.database import Base
    from app import models  # noqa: F401 — metadata must be complete

    out = {"rule": RULE, "state": UNCHECKED, "missing_tables": [],
           "missing_columns": [], "missing_indexes": [], "stray_unique": [], "ddl": [],
           "checked_tables": 0, "checked_columns": 0, "error": ""}
    try:
        insp = inspect(engine)
        tables = set(insp.get_table_names())
        dialect = engine.dialect
        for table in Base.metadata.sorted_tables:
            if table.name not in tables:
                out["missing_tables"].append(table.name)
                out["ddl"].append(f"-- table {table.name} is missing: restart "
                                  f"runs create_all, which creates it")
                continue
            out["checked_tables"] += 1
            have = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                out["checked_columns"] += 1
                if col.name in have:
                    continue
                typ = _ddl_type(col, dialect)
                out["missing_columns"].append(f"{table.name}.{col.name}")
                out["ddl"].append(f"ALTER TABLE {table.name} ADD COLUMN "
                                  f"{col.name} {typ};")
            try:
                have_idx = {i.get("name") for i in insp.get_indexes(table.name)}
                have_idx |= {u.get("name") for u in insp.get_unique_constraints(table.name)}
            except Exception:                    # noqa: BLE001 — some dialects lack one
                have_idx = set()
            # v5.41 (PLAT01) — a UNIQUE index the models do NOT declare is
            # not "extra", it is a write the code will make and the database
            # will refuse: /register 500'd for every new user because
            # ix_bot_settings_user_id (unique, from before per-bot rows)
            # survived the migration whose DROP named a constraint instead.
            # Compared by COLUMN SET, never by name.
            for stray in _stray_unique(insp, table):
                out["stray_unique"].append(f"{table.name}.{stray['name']} ({stray['cols']})")
                out["ddl"].append(
                    f"ALTER TABLE {table.name} DROP CONSTRAINT IF EXISTS {stray['name']};"
                    if stray["kind"] == "constraint" else
                    f"DROP INDEX IF EXISTS {stray['name']};")
            for idx in table.indexes:
                if not idx.name or idx.name in have_idx:
                    continue
                cols = ", ".join(c.name for c in idx.columns)
                where = idx.dialect_options.get(dialect.name, {}).get("where") \
                    if dialect.name in idx.dialect_options else None
                out["missing_indexes"].append(f"{table.name}.{idx.name}")
                out["ddl"].append(
                    f"CREATE {'UNIQUE ' if idx.unique else ''}INDEX IF NOT EXISTS "
                    f"{idx.name} ON {table.name} ({cols})"
                    + (f" WHERE {where}" if where is not None else "") + ";")
    except Exception as exc:                     # noqa: BLE001 — a state, never a crash
        out["error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
        out["state"] = UNCHECKED
        return out
    if out["missing_columns"] or out["missing_tables"] or out["stray_unique"]:
        out["state"] = DOWN
    elif out["missing_indexes"]:
        out["state"] = DEGRADED
    else:
        out["state"] = MATCH
    return out


def heal_indexes(engine, result: dict) -> list[str]:
    """v5.135 — the one migration that can never refuse data is run by the
    platform itself: `CREATE INDEX IF NOT EXISTS` for every NON-unique index
    the models declare and the database lacks.

    WHY. `create_all` never adds an index to an existing table, so every
    release that adds a plain index to a table that already exists leaves
    the box DEGRADED until a human pastes the CREATE the guard printed.
    geo_events did it on 2026-10-13 (two indexes, two sweeps of amber on
    /admin/engineering). A plain index has no failure mode on data — it
    cannot collide, cannot refuse a row, cannot widen anything — and the
    guard already knows its exact DDL. Running it is the "migrate" step of
    backup → migrate → restart → verify for the one class of change where
    the migration is mechanical.

    WHAT IS NEVER HEALED HERE: a UNIQUE index (duplicates make it fail —
    the v5.23 twin story), a column, a table, a stray constraint. Those
    stay DOWN/DEGRADED with their DDL, for a human and a backup.
    Returns the names created; never raises (a failed heal is logged and
    the guard's next read says DEGRADED exactly as before)."""
    from sqlalchemy import text

    from app.database import Base

    missing = set(result.get("missing_indexes") or [])
    attempted: list[str] = []
    if not missing:
        return []
    for table in Base.metadata.sorted_tables:
        for idx in table.indexes:
            key = f"{table.name}.{idx.name}"
            if key not in missing or idx.unique or not idx.name:
                continue
            # The guard's own DDL carries IF NOT EXISTS: four uvicorn workers
            # start together and each runs this, so the statement must be
            # one that a second runner can issue after the first.
            ddl = next((d for d in result.get("ddl", [])
                        if d.startswith(f"CREATE INDEX IF NOT EXISTS {idx.name} ")), None)
            try:
                with engine.begin() as conn:
                    if ddl:
                        conn.execute(text(ddl))
                    else:
                        idx.create(conn, checkfirst=True)
                log.warning("SCHEMA HEALED — created missing index %s", key)
            except Exception as exc:                 # noqa: BLE001 — a state, never a crash
                # a sibling worker may have won the race; the re-check below decides
                log.error("SCHEMA heal of %s: %s: %s — measured again below",
                          key, type(exc).__name__, str(exc)[:200])
            attempted.append(key)
    if not attempted:
        return []
    after = check_schema(engine)                     # measured, never assumed
    still = set(after.get("missing_indexes") or [])
    return [k for k in attempted if k not in still]


def run_at_startup(app, engine) -> dict:
    """Store the verdict on app.state and say it in the log, loudly when
    it matters. The middleware and /readyz read app.state.schema."""
    from app.config import get_settings

    result = check_schema(engine)
    mode = (getattr(get_settings(), "schema_guard", "down") or "down").lower()
    healed: list[str] = []
    if result["state"] == DEGRADED and mode != "off":
        healed = heal_indexes(engine, result)
        result = check_schema(engine)            # every worker converges on the measurement
    result["mode"] = mode
    result["healed"] = healed
    app.state.schema = result
    if result["state"] == DOWN:
        log.critical("SCHEMA %s — code is ahead of its migration: missing %s. "
                     "Run, then restart:\n  %s\n(BB_SCHEMA_GUARD=%s: %s)",
                     DOWN, ", ".join(result["missing_tables"] + result["missing_columns"]),
                     "\n  ".join(result["ddl"]), mode,
                     "every request answers 503 until the migration runs"
                     if mode == "down" else "serving anyway — WARN mode")
    elif result["state"] == DEGRADED:
        log.warning("SCHEMA %s — missing index(es) %s. Run:\n  %s", DEGRADED,
                    ", ".join(result["missing_indexes"]), "\n  ".join(result["ddl"]))
    elif result["state"] == UNCHECKED:
        log.error("SCHEMA %s — the guard could not read the database: %s",
                  UNCHECKED, result["error"])
    else:
        log.info("SCHEMA %s — %d tables, %d columns match the models%s",
                 MATCH, result["checked_tables"], result["checked_columns"],
                 f" (healed at startup: {', '.join(healed)})" if healed else "")
    return result


def blocks(app) -> dict | None:
    """The verdict that should stop a request, or None. DOWN in `down`
    mode blocks; everything else serves."""
    result = getattr(app.state, "schema", None)
    if not result or result.get("state") != DOWN:
        return None
    if result.get("mode", "down") != "down":
        return None
    return result


def down_page(result: dict) -> str:
    """The reason, never the absence: which columns, which ALTERs, where
    the migration note lives."""
    from html import escape

    missing = result.get("missing_tables", []) + result.get("missing_columns", [])
    ddl = "\n".join(result.get("ddl", []))
    return (
        "<h1 style='font-family:sans-serif;text-align:center;margin-top:15vh'>"
        "🧱 Brother Bot is DOWN: the database is behind the code</h1>"
        "<p style='text-align:center;font-family:sans-serif'>This build expects "
        f"<b>{escape(', '.join(missing))}</b> and the database does not have it. "
        "Nothing is served until the migration runs — a page that renders "
        "with a missing column fails somewhere below the fold instead, and "
        "that is worse.</p>"
        "<pre style='margin:1em auto;max-width:60em;background:#111;color:#eee;"
        f"padding:1em;border-radius:8px'>{escape(ddl)}</pre>"
        "<p style='text-align:center;font-family:sans-serif;color:#888'>"
        "See the MIGRATION block of the current version in docs/CHANGELOG.md, "
        "then restart. /healthz stays 200 (the process is up); /readyz says "
        f"503 with this list. {escape(RULE)}</p>")
