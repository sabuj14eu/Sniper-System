"""v5.72 — `source_tier` is BACKFILLED, and tier 5 cannot corroborate
in the backfill either.

THE FAULT. `source_tier` shipped in v5.67 and was written in exactly one
place: `store()`. Every row that arrived before that release kept NULL
for ever, and the ingest audit read 181 of them as `unknown` — the same
word the registry uses for "this publisher is not listed". Two different
facts, one label:

    "we have never looked up this publisher"  (never written)
    "we looked, and it is not in the registry" (looked up, absent)

This is the confidence backfill's fault repeated: A FIELD ONLY FILLED
WHERE IT IS ALSO CHANGED IS A FIELD THAT STAYS EMPTY. `reclassify()`
short-circuits on `before == after`, so a row whose classification was
already correct — which is every old row, the classifier being pure —
never reached the write at all.

THE SECOND HALF. Once tiers exist on old rows, the backfill's own
corroboration pass becomes reachable with them, and it did NOT check
`may_carry_evidence`: `store()` has barred social posts from raising
confidence since v5.67, this pass never did. Two routes to one
confidence value that disagree are one of them being wrong, and the
loose one wins whenever a backfill runs.
"""
from datetime import datetime, timedelta, timezone

import pytest

MARK = "tier572"


@pytest.fixture
def db(client):
    from app.database import SessionLocal
    from app.models.trading import GeoEvent

    def purge():
        s = SessionLocal()
        try:
            s.query(GeoEvent).filter(GeoEvent.url.contains(MARK)).delete(
                synchronize_session=False)
            s.commit()
        finally:
            s.close()

    purge()
    s = SessionLocal()
    yield s
    s.close()
    purge()


def _row(db, source, host, headline, **over):
    """A row written the way v5.66 wrote them: no tier."""
    from app.models.trading import GeoEvent

    now = datetime.now(timezone.utc)
    row = GeoEvent(
        headline=headline, source=source,
        url=f"https://{host}/{MARK}/{abs(hash(headline + source))}",
        published_at=now - timedelta(minutes=20), fetched_at=now,
        category="", severity="LOW", direction=None,
        affected_symbols=[], mapping_note="", event_type="",
        geography=[], entities=[], status="", confidence="",
        asset_map=[], event_key="", updated_at=now,
        themes=[], evidence_polarity="UNKNOWN", source_tier=None)
    for k, v in over.items():
        setattr(row, k, v)
    db.add(row)
    db.commit()
    return row


# ── 1. THE BACKFILL ────────────────────────────────────────────────────

def test_reclassify_fills_a_missing_source_tier(db):
    """The 181 rows. A listed publisher, stored before tiers existed."""
    from app.services.geo_news import reclassify

    row = _row(db, "Al Jazeera", "aljazeera.com",
               "Israeli strikes hit southern Lebanon overnight")
    assert row.source_tier is None

    out = reclassify(db)
    db.refresh(row)
    assert row.source_tier == 3, "a listed publisher must receive its tier"
    assert out["tiers_filled"] >= 1
    assert out["registry"] == "OK"


def test_backfill_reaches_rows_the_classifier_does_not_change(db):
    """THE SHORT-CIRCUIT IS THE WHOLE BUG. Run twice: the second pass
    changes no classification at all, so if the tier write sat after
    `continue` the row below would still be NULL."""
    from app.services.geo_news import reclassify

    row = _row(db, "BBC World", "bbc.co.uk",
               "Russia and Ukraine trade drone attacks near Kharkiv")
    reclassify(db)                       # classification settles here
    row.source_tier = None               # simulate the pre-v5.67 row
    db.commit()

    reclassify(db)                       # nothing left to classify
    db.refresh(row)
    assert row.source_tier == 3, "the tier must be written past the short-circuit"


def test_backfill_is_idempotent(db):
    from app.services.geo_news import reclassify

    _row(db, "Al Jazeera", "aljazeera.com", "Gaza ceasefire talks resume")
    reclassify(db)
    second = reclassify(db)
    assert second["tiers_filled"] == 0, "a settled tier is not rewritten"


def test_an_unlisted_publisher_keeps_no_tier(db):
    """UNLISTED IS NOT TIER 5, and it is not tier 4 either. A publisher
    the registry has never heard of stays NULL — the honest answer — and
    is never demoted to make the audit tidy."""
    from app.services.geo_news import reclassify

    row = _row(db, "Nowhere Times", "nowhere-times.example",
               "Local council approves a bridge repair")
    reclassify(db)
    db.refresh(row)
    assert row.source_tier is None


def test_a_faulted_registry_does_not_erase_recorded_tiers(db, monkeypatch):
    """A MISSING REGISTRY ANSWERS None FOR EVERYONE. Written over a
    recorded 5 that would re-admit social posts to corroboration — the
    safety gate switched off by a maintenance script. So the backfill
    stands down instead, and says so."""
    from app.services import geo_news

    row = _row(db, "CryptoWhale", "x.com", "BTC to 200k incoming",
               source_tier=5)
    monkeypatch.setattr("app.services.crypto_sources.registry_fault",
                        lambda: "source-tier registry not found")
    out = geo_news.reclassify(db)
    db.refresh(row)
    assert row.source_tier == 5
    assert out["tiers_filled"] == 0
    assert "registry" in out and out["registry"] != "OK"


# ── 2. THE CORROBORATION PASS OBEYS THE SAME GATE AS store() ───────────

def test_two_social_posts_do_not_corroborate_in_the_backfill(db):
    """Five influencers repeating a claim are one unverified claim."""
    from app.services.geo_news import CONF_HIGH, reclassify

    a = _row(db, "CryptoWhale", "x.com",
             "Breaking: SEC approves a spot Litecoin ETF today",
             event_key="k-" + MARK, confidence="MEDIUM", source_tier=5)
    b = _row(db, "MoonBoy", "t.me",
             "Breaking: SEC approves a spot Litecoin ETF today",
             event_key="k-" + MARK, confidence="MEDIUM", source_tier=5)
    reclassify(db)
    db.refresh(a)
    db.refresh(b)
    assert a.confidence != CONF_HIGH
    assert b.confidence != CONF_HIGH


def test_two_press_sources_still_corroborate_in_the_backfill(db):
    """The gate narrows the pass; it must not close it. Regression for
    the v5.57 capability this change sits on top of."""
    from app.services.geo_news import CONF_HIGH, reclassify

    a = _row(db, "Reuters", "reuters.com", "Fed holds rates steady",
             event_key="p-" + MARK, confidence="MEDIUM", source_tier=3)
    b = _row(db, "CNBC", "cnbc.com", "Fed holds rates steady",
             event_key="p-" + MARK, confidence="MEDIUM", source_tier=3)
    reclassify(db)
    db.refresh(a)
    db.refresh(b)
    assert a.confidence == CONF_HIGH
    assert b.confidence == CONF_HIGH


def test_a_social_row_does_not_ride_a_press_event_up(db):
    """The event is corroborated by two publishers; the SOCIAL row in it
    is still one unverified claim, and confidence is carried by the row."""
    from app.services.geo_news import CONF_HIGH, reclassify

    press_a = _row(db, "Reuters", "reuters.com", "ECB signals a pause",
                   event_key="m-" + MARK, confidence="MEDIUM", source_tier=3)
    press_b = _row(db, "Bloomberg", "bloomberg.com", "ECB signals a pause",
                   event_key="m-" + MARK, confidence="MEDIUM", source_tier=3)
    social = _row(db, "MoonBoy", "t.me", "ECB signals a pause",
                  event_key="m-" + MARK, confidence="MEDIUM", source_tier=5)
    reclassify(db)
    for r in (press_a, press_b, social):
        db.refresh(r)
    assert press_a.confidence == CONF_HIGH
    assert press_b.confidence == CONF_HIGH
    assert social.confidence != CONF_HIGH
