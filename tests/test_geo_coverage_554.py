"""v5.54 — NOT COVERED is not NOTHING HAPPENING.

Shyam picked ETH on the desk and saw one calendar line: a scheduled
Goolsbee speech, bias UNKNOWN. Nothing on the page said that no
geopolitical headline COULD have appeared there. ETH was in no category
in `geo_news.CATEGORIES`, so however loud the world got, no headline
could ever attach to it — and the desk rendered that exactly like a quiet
day.

This is the BTC bug again. BTC shipped with a stated convention and in no
category, so a war headline could never reach it; a test caught that one.
This one was caught by a human picking a symbol, which means the test was
asserting the wrong thing: it checked the two TABLES agreed with each
other, not that they covered the assets the platform actually tracks.

ABSENCE IS NOT ZERO, and the two absences here are different facts:
  · the feed was consulted and had nothing → a quiet day
  · the feed cannot see this asset         → a gap in the rules
"""
from datetime import datetime, timezone

H = {"X-Brain-Secret": "test-brain-secret"}


def test_every_tracked_symbol_is_either_covered_or_names_its_reason():
    """The assertion the old consistency test should have been making.

    It compared `CATEGORIES` against `RISK_OFF_BIAS` — two tables in one
    file agreeing with each other, which they did while four of the
    platform's eleven tracked symbols were invisible to the feed.
    """
    from app.models.trading import DEFAULT_SYMBOLS
    from app.services.geo_news import NO_CONVENTION_REASON, covers

    for sym in DEFAULT_SYMBOLS:
        assert covers(sym) or sym in NO_CONVENTION_REASON, (
            f"{sym} is tracked by the platform, reachable by no geopolitical "
            f"headline, and gives no reason — so it will look calm forever. "
            f"Either add it to a category or state why it has no convention.")


def test_the_symbols_shyam_found_are_covered_now():
    from app.services.geo_news import bias_for, covers

    for sym in ("ETH", "NAS100", "GBPUSD"):
        assert covers(sym), sym
        bias, why = bias_for(sym, "RISK_OFF")
        assert bias in ("BULLISH", "BEARISH"), sym
        assert "STATED convention" in why, "it must still say it is asserted, not measured"


def test_usdjpy_is_uncovered_on_purpose_and_says_why():
    """The honest half. Risk-off bids the dollar AND the yen — two safe
    havens on opposite sides of one pair — so the convention that works
    for EURUSD has no defensible sign here. Inventing one to avoid
    printing UNKNOWN is the failure this module guards against."""
    from app.services.geo_news import NO_CONVENTION_REASON, bias_for, covers

    assert not covers("USDJPY")
    assert "USDJPY" in NO_CONVENTION_REASON
    bias, why = bias_for("USDJPY", "RISK_OFF")
    assert bias == "UNKNOWN"
    assert "both the dollar and the yen" in why


def test_the_two_tables_still_agree(client):
    """The original invariant, kept: a convention with no category is
    unreachable, and a category with no convention cannot be read."""
    from app.services.geo_news import CATEGORIES, RISK_OFF_BIAS

    in_cat = {s for _, _, syms, _ in CATEGORIES for s in syms}
    assert not (set(RISK_OFF_BIAS) - in_cat), "convention no headline can reach"
    assert not (in_cat - set(RISK_OFF_BIAS)), "headline lands with nothing to say"


def test_headline_for_reports_coverage(client):
    from app.database import SessionLocal
    from app.services.news_lens import headline_for

    db = SessionLocal()
    try:
        assert headline_for(db, "ETH")["geo_covers"] is True
        out = headline_for(db, "USDJPY")
        assert out["geo_covers"] is False
        assert "dollar and the yen" in out["geo_gap_reason"]
    finally:
        db.close()


def test_the_desk_says_not_covered_rather_than_staying_quiet(client, user_client):
    """The whole point: a reader must be able to tell a blind asset from
    a calm one without reading the source of geo_news.py.

    The desk only offers symbols that have candles, so this makes USDJPY
    a tracked market for the length of the test and takes it away again.
    The cleanup is a `finally` on a symbol nothing else counts — a desk
    test that leaked candles once cost another file's assertion, and that
    is the whole reason this teardown is unconditional.
    """
    from datetime import timedelta

    from app.database import SessionLocal
    from app.models.trading import Candle

    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    db = SessionLocal()
    try:
        # BOTH symbols, because the desk falls back to `symbols[0]` for a
        # symbol it does not track — and a fresh seed tracks none. With
        # only USDJPY inserted, a request for a covered symbol silently
        # rendered USDJPY and the test "proved" the opposite of its name.
        # tf 1h for GOLD: another file counts its 15m bars.
        for i in range(3):
            db.add(Candle(symbol="USDJPY", tf="15m",
                          ts=now - timedelta(minutes=15 * (i + 1)),
                          open=150.0, high=150.5, low=149.5, close=150.2,
                          volume=1, source="t554"))
            db.add(Candle(symbol="GOLD", tf="1h",
                          ts=now - timedelta(hours=i + 1),
                          open=2000.0, high=2005.0, low=1995.0, close=2002.0,
                          volume=1, source="t554"))
        db.commit()

        page = user_client.get("/desk?symbol=USDJPY")
        assert page.status_code == 200
        assert "DOES NOT COVER USDJPY" in page.text
        assert "dollar and the yen" in page.text, "the gap must name its reason"

        covered = user_client.get("/desk?symbol=GOLD")
        assert covered.status_code == 200
        assert ">GOLD<" in covered.text, "the fallback did not swap the symbol"
        assert "DOES NOT COVER" not in covered.text
    finally:
        db.query(Candle).filter(Candle.source == "t554").delete(
            synchronize_session=False)
        db.commit()
        db.close()


def test_coverage_report_lists_both_sides():
    from app.services.geo_news import coverage

    c = coverage()
    assert "ETH" in c["covered"] and "USDJPY" in c["not_covered"]
    # Every blind symbol carries a reason. A blank is how one gets forgotten.
    assert all(c["reasons"][s] for s in c["not_covered"])
    assert "DEFAULT_SYMBOLS" in c["source"], "it must admit which list it used"


def test_coverage_reads_the_symbols_the_desk_actually_offers(client):
    """v5.55 — the invariant one level up.

    v5.54 checked coverage against DEFAULT_SYMBOLS: eleven names in a
    constant, while the desk was offering twenty, because
    `desk.tracked_symbols` returns every symbol with stored candles. The
    test meant to end blind assets was checking two thirds of the board,
    and DXY stayed invisible until a human picked it.

    A hardcoded universe cannot report a symbol nobody hardcoded.
    """
    from datetime import timedelta

    from app.database import SessionLocal
    from app.models.trading import DEFAULT_SYMBOLS, Candle
    from app.services.geo_news import coverage

    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    db = SessionLocal()
    try:
        # A symbol that is tracked (it has candles) and is in no constant.
        assert "XAUEUR" not in DEFAULT_SYMBOLS
        db.add(Candle(symbol="XAUEUR", tf="1h", ts=now - timedelta(hours=1),
                      open=1.0, high=1.0, low=1.0, close=1.0, volume=1,
                      source="t555"))
        db.commit()

        c = coverage(db)
        assert "tracked_symbols" in c["source"]
        assert "XAUEUR" in c["tracked"], "the live list is what must be checked"
        assert "XAUEUR" in c["not_covered"], "and a blind one must be named"
        assert c["reasons"]["XAUEUR"]
    finally:
        db.query(Candle).filter(Candle.source == "t555").delete(
            synchronize_session=False)
        db.commit()
        db.close()


def test_dxy_is_covered_and_points_the_right_way(client):
    """Shyam: "DXY main for geopolitical is it sir". It is — and it was
    missing. Risk-off bids the dollar, so DXY is BULLISH, the documented
    inverse of EURUSD, which has been in this table pointing the other way
    since v5.50."""
    from app.services.geo_news import bias_for, covers

    assert covers("DXY")
    assert bias_for("DXY", "RISK_OFF")[0] == "BULLISH"
    assert bias_for("DXY", "RISK_ON")[0] == "BEARISH"
    assert bias_for("EURUSD", "RISK_OFF")[0] == "BEARISH", "they must disagree"


def test_reclassify_backfills_rows_frozen_at_ingest(client):
    """Adding a symbol to a category does nothing for headlines already
    stored: `affected_symbols` is frozen at ingest. Without this, new
    rules look undeployed until the next headline arrives."""
    from app.database import SessionLocal
    from app.models.trading import GeoEvent
    from app.services.geo_news import reclassify

    db = SessionLocal()
    try:
        db.add(GeoEvent(headline="Israel strikes Iranian nuclear facility",
                        source="t555", url="https://example.test/t555-stale",
                        published_at=datetime.now(timezone.utc),
                        fetched_at=datetime.now(timezone.utc),
                        category="OTHER", severity="LOW", direction=None,
                        affected_symbols=[], mapping_note="stale"))
        db.commit()

        out = reclassify(db)
        assert out["changed"] >= 1
        row = db.query(GeoEvent).filter(
            GeoEvent.url == "https://example.test/t555-stale").one()
        assert row.category == "CONFLICT" and row.direction == "RISK_OFF"
        assert "DXY" in row.affected_symbols

        again = reclassify(db)          # pure classifier -> idempotent
        assert again["changed"] == 0
    finally:
        db.query(GeoEvent).filter(GeoEvent.source == "t555").delete(
            synchronize_session=False)
        db.commit()
        db.close()
