#!/usr/bin/env python3
"""Re-run the geopolitical classifier over stored headlines.

WHY IT EXISTS. `category`, `severity`, `direction` and `affected_symbols`
are frozen at INGEST. So adding ETH, NAS100 or DXY to a category does
nothing for the headlines already in the table: the desk keeps showing
them blind until new ones arrive, which on a quiet weekend can be a long
time — and looks exactly like the new rules not having been deployed.

It rewrites only what the classifier produces. The headline, source, URL
and timestamps are never touched, and the classifier is pure, so running
it twice changes nothing the second time.

    docker compose exec -T app python scripts/reclassify_geonews.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import SessionLocal          # noqa: E402
from app.services.geo_news import coverage, reclassify   # noqa: E402


def main() -> int:
    db = SessionLocal()
    try:
        out = reclassify(db)
        print(f"reclassified: {out['changed']} changed of {out['seen']} stored")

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
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
