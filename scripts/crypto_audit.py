#!/usr/bin/env python3
"""CRYPTO INGEST AUDIT — what actually arrived, and what it became.

    docker compose exec -T app python scripts/crypto_audit.py

Reads only. It answers the question a verifier cannot: the feeds said
they delivered 200 items — **what did the classifier make of them, and
which of them can a trader actually see?**

Those are different numbers and the gap between them is the point. An
item stored is not an item shown: an SEC release from four days ago is
real, correctly ingested, and HISTORICAL — so it sits on /news and never
on the desk until that publisher posts something newer. A feed can be
healthy and contribute nothing to today's desk, and that is not a fault
in either of them.
"""
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import SessionLocal                      # noqa: E402
from app.models.trading import GeoEvent                    # noqa: E402
from app.services import feed_registry, news_facts         # noqa: E402
from app.services.crypto_news import CRYPTO_SYMBOLS        # noqa: E402
from app.services.market_time import aware                 # noqa: E402


def main() -> int:
    now = datetime.now(timezone.utc)
    db = SessionLocal()
    try:
        health = feed_registry.health(now)
        print("CRYPTO INGEST AUDIT")
        print("=" * 62)

        per_asset = {}
        for sym in CRYPTO_SYMBOLS:
            feeds = feed_registry.scopes(sym, now)
            out = news_facts.for_symbol(db, sym, now=now, limit=50)
            per_asset[sym] = (feeds, out)
            print(f"{sym + ':':10} {len(feeds):2} verified source(s) in scope · "
                  f"{out['total']} live event(s) · "
                  f"{out['historical_suppressed']} historical withheld")

        print()
        print(f"Healthy:   {health['healthy']}")
        print(f"Failed:    {health['failed']}"
              + (f"  ({'; '.join(health['failed_sources'][:4])})"
                 if health['failed_sources'] else ""))
        print(f"Coverage:  {health['coverage']}")
        # THE CAUSE IS PRINTED UNCONDITIONALLY, AND FIRST AMONG THE
        # THINGS THAT EXPLAIN A ZERO. `health()` has always carried
        # `fault`; this script computed it and did not show it, so
        # "Healthy: 0 · Failed: 0 · NO_COVERAGE" was read as a feed
        # problem when it means NO FEED HAS EVER BEEN VERIFIED HERE —
        # nothing failed, because nothing was tried. A diagnostic that
        # is computed and withheld is a diagnostic that does not exist.
        if health.get("fault"):
            print(f"FAULT:     {health['fault']}")
        elif health["coverage"] == "NO_COVERAGE":
            print(f"           {health['note']}")

        print("\nLast item per asset:")
        for sym in CRYPTO_SYMBOLS:
            facts = per_asset[sym][1]["facts"]
            if not facts:
                print(f"  {sym:6} — none live")
                continue
            f = facts[0]
            print(f"  {sym:6} {f['freshness']['age_min']:>5}m ago · "
                  f"{f['event_type']} · evidence {f['for_symbol']['evidence_polarity']}"
                  f" · direction {f['for_symbol']['direction']}")
            print(f"         {f['headline'][:64]}")

        rows = db.query(GeoEvent).all()
        print(f"\nStored rows: {len(rows)}")
        types = Counter(r.event_type or r.category or "?" for r in rows)
        crypto_types = {k: v for k, v in types.items()
                        if k.startswith(("BTC_", "ETH_", "LINK_", "LTC_", "CRYPTO_"))}
        print(f"  classified as crypto: {sum(crypto_types.values())}")
        for name, n in sorted(crypto_types.items(), key=lambda kv: -kv[1])[:12]:
            print(f"    {name:24} {n}")
        if not crypto_types:
            print("    NONE — the feeds delivered, and no headline matched a "
                  "crypto rule. That is a classifier gap, not a feed gap.")

        # "unlisted", NOT "unknown". Since v5.72 every row has been
        # looked up — `reclassify` backfills the tier — so a NULL here
        # means the registry does not carry this publisher, which is a
        # finding you can act on (add the domain, or decide not to).
        # It used to also mean "written before tiers existed", and one
        # word covering both is the fault this repository keeps finding.
        tiers = Counter(r.source_tier for r in rows)
        print("  by source tier: " + " · ".join(
            f"{'unlisted' if t is None else t}={n}" for t, n in sorted(
                tiers.items(), key=lambda kv: (kv[0] is None, kv[0]))))
        unlisted = sorted({(r.source or "?") for r in rows
                           if r.source_tier is None})
        if unlisted:
            # Named, never counted: a number cannot be acted on.
            print("    unlisted publishers: " + ", ".join(unlisted[:12])
                  + (f" (+{len(unlisted) - 12} more)"
                     if len(unlisted) > 12 else ""))

        pol = Counter(r.evidence_polarity or "UNKNOWN" for r in rows)
        print("  evidence polarity: " + " · ".join(
            f"{k}={v}" for k, v in pol.most_common()))

        # THE INVARIANT, CHECKED AGAINST REAL DATA rather than asserted.
        bad = [r for r in rows if (r.evidence_polarity or "") == "NEUTRAL"
               and not (r.event_type or "").strip()]
        print(f"\n  unclassified rows claiming NEUTRAL: {len(bad)} "
              f"(must be 0 — UNKNOWN is the absence, NEUTRAL is a reading)")
        return 0 if not bad else 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
