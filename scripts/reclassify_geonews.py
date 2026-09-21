#!/usr/bin/env python3
"""Re-run the geopolitical classifier over stored headlines.

WHY IT EXISTS. `event_type`, `severity`, `status`, `geography`,
`entities`, `asset_map` and `event_key` are all frozen at INGEST. So
adding a symbol to a category, or shipping the structured fields at all,
does nothing for the headlines already in the table — the desk keeps
showing them under the old rules until new ones arrive, which on a quiet
weekend can be a long time and looks exactly like a failed deploy.

It rewrites only what the classifier produces. The headline, source, URL
and timestamps are never touched. The classifier is pure, so running it
twice changes nothing the second time.

CONFIDENCE IS NOT RECOMPUTED DOWNWARD: a row corroborated by a second
publisher earned its confidence from an event this pass cannot see, and
lowering it would quietly delete evidence.

    docker compose exec -T app python scripts/reclassify_geonews.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import inspect                       # noqa: E402

from app.database import SessionLocal, engine        # noqa: E402


def main() -> int:
    # A MISSING TABLE IS A NAMED STATE, NOT A STACK TRACE. The first
    # version of this script answered "no such table: geo_events" with
    # forty lines of SQLAlchemy internals, read at a shell, mid-deploy,
    # by someone who then has to debug our traceback before they can run
    # our instructions. The fix is one sentence and the command.
    missing = [t for t in ("geo_events",)
               if not inspect(engine).has_table(t)]
    if missing:
        print(f"NOT RUNNABLE: table(s) {', '.join(missing)} do not exist in "
              f"this database.")
        print("The app creates them at startup. Start it once, then re-run:")
        print("  docker compose up -d app")
        return 2

    db = SessionLocal()
    try:
        from app.services.geo_news import coverage, reclassify

        out = reclassify(db)
        print(f"reclassified: {out['changed']} changed of {out['seen']} stored")
        print(f"distinct events: {out['events']} "
              f"({out['rows_in_multi_source_events']} rows are one of several "
              f"publishers on one event)")
        print(f"confidence backfilled: {out['confidence_filled']} · "
              f"raised by corroboration: {out['corroborated']}")
        # A TIER THAT WAS NEVER WRITTEN READS AS "unlisted publisher",
        # and those are different facts. v5.72 backfills it here.
        print(f"source tiers backfilled: {out['tiers_filled']} · "
              f"registry: {out['registry']}")

        cov = coverage(db)
        print(f"coverage source: {cov['source']}")
        print(f"covered ({len(cov['covered'])}): {', '.join(cov['covered'])}")
        if cov["not_covered"]:
            # Named, never counted. A number cannot be acted on; a name can.
            print(f"NOT COVERED ({len(cov['not_covered'])}) — no geopolitical "
                  f"headline can reach these:")
            for sym in cov["not_covered"]:
                print(f"  · {sym}: {cov['reasons'][sym]}")
        else:
            print("every tracked symbol is covered")

        # VERIFY THE WRITE, rather than trusting that no exception means
        # correct data. "The script completed" is not evidence.
        from app.models.trading import GeoEvent
        total = db.query(GeoEvent).count()
        typed = db.query(GeoEvent).filter(GeoEvent.event_type != "").count()
        keyed = db.query(GeoEvent).filter(GeoEvent.event_key != "").count()
        mapped = sum(1 for r in db.query(GeoEvent).all() if r.asset_map)
        untiered = db.query(GeoEvent).filter(
            GeoEvent.source_tier.is_(None)).count()
        print(f"VERIFY: {total} rows · {typed} with event_type · {keyed} with "
              f"event_key · {mapped} with an asset map")
        # NOT A WARNING. An unlisted publisher legitimately has no tier
        # (tier UNKNOWN is "we do not know who this is", never tier 5),
        # so this number is reported and never judged here. It is only
        # actionable next to the source names, which /news carries.
        print(f"        {untiered} rows have no source tier — publishers not "
              f"in config/crypto_sources.yaml (unlisted is not tier 5)")
        if total and (typed < total or keyed < total):
            print("WARNING: some rows did not receive structured fields — "
                  "re-run, and if it persists the classifier returned nothing "
                  "for those headlines")
            return 1
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
