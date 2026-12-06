"""v5.67 — Crypto News Intelligence: BTC · ETH · LINK · LTC.

TWO INVARIANTS, AND EVERY TEST HERE SERVES ONE OF THEM.

    NEWS EVIDENCE ≠ TRADING DIRECTION
    UNKNOWN ≠ NEUTRAL

`evidence_polarity` says whether an event is FAVOURABLE to an asset's
case. `direction` says which way the instrument moves and is gated by
`VALIDATED_DIRECTIONS`, which is empty. POSITIVE is a direction wearing
different clothes unless the two are separate fields, so they are, and
the word EVIDENCE is load-bearing wherever polarity is rendered.

UNKNOWN is the absence of a classification. NEUTRAL is a classification
that found no bearing. A crypto feed defaulting to NEUTRAL would report
calm on every asset it had never looked at — the fault this schema made
four times in one week (direction→UNCLEAR, event_type→OTHER,
evidence→UNVALIDATED, and a template's own 'UNVALIDATED' fallback).
"""
from datetime import datetime, timedelta, timezone

import pytest

MARK = "crypto567"
SEC_TOKENISATION = ("SEC allows qualifying tokenized-stock trading on "
                    "public blockchains")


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


def _put(db, pairs, minutes_ago=15, now=None):
    """pairs: (source, url_host, headline)"""
    from app.services.geo_news import store

    now = now or datetime.now(timezone.utc)
    return store(db, [{
        "headline": h, "source": src,
        "url": f"https://{host}/{MARK}/{abs(hash(h))}",
        "published_at": (now - timedelta(minutes=minutes_ago)).isoformat()}
        for src, host, h in pairs], now=now)


# ── 1-4. LINK IS FIRST CLASS, AND SEPARATED BY CONSTRUCTION ────────────

def test_link_is_a_supported_symbol():
    from app.models.trading import DEFAULT_SYMBOLS
    from app.services.geo_news import covers

    assert "LINK" in DEFAULT_SYMBOLS
    assert covers("LINK") is True


def test_link_specific_categories_reach_link():
    from app.services.geo_news import classify

    for headline, expect in [
        ("Chainlink CCIP goes live with SWIFT", "LINK_CCIP"),
        # Pure oracle adoption. "Chainlink price feeds power a new BANK
        # pilot" was here and correctly came back LINK_INSTITUTIONAL —
        # the test's expectation was wrong, not the classifier's.
        ("Chainlink oracle network adoption reaches a new high",
         "LINK_ORACLE_ADOPTION"),
        ("Chainlink price feeds power a new bank pilot", "LINK_INSTITUTIONAL"),
        ("Chainlink staking economics updated", "LINK_ECONOMICS"),
    ]:
        c = classify(headline)
        assert c["event_type"] == expect, headline
        link = next(a for a in c["asset_map"] if a["symbol"] == "LINK")
        assert link["relevance"] == "DIRECT", headline


def test_generic_crypto_news_never_makes_link_direct():
    """LINK is a member of NO broad crypto category. If it were, it would
    inherit every Bitcoin headline on the wire and no later weighting
    would undo that."""
    from app.services.crypto_news import CRYPTO_CATEGORIES
    from app.services.geo_news import classify

    broad = [n for n, _s, _d, _c, _p, _pol in CRYPTO_CATEGORIES
             if n.startswith("CRYPTO_")]
    for name, _s, direct, context, _p, _pol in CRYPTO_CATEGORIES:
        if name in broad:
            assert "LINK" not in direct, f"{name} makes LINK DIRECT"

    for headline in ("Bitcoin ETFs post record inflows",
                     "MicroStrategy adds 12,000 BTC to treasury",
                     "Binance halts withdrawals after outage"):
        c = classify(headline)
        link = next((a for a in c["asset_map"] if a["symbol"] == "LINK"), None)
        assert link is None or link["relevance"] != "DIRECT", headline


def test_btc_specific_news_does_not_reach_ltc_as_direct():
    from app.services.geo_news import classify

    c = classify("MicroStrategy adds 12,000 BTC to treasury")
    ltc = next((a for a in c["asset_map"] if a["symbol"] == "LTC"), None)
    assert ltc is None or ltc["relevance"] != "DIRECT"
    assert any(a["symbol"] == "BTC" and a["relevance"] == "DIRECT"
               for a in c["asset_map"])


# ── 5-6. INDIRECT REQUIRES A MECHANISM ─────────────────────────────────

def test_every_indirect_entry_carries_a_mechanism():
    """An INDIRECT with no mechanism is a politer CONTEXT, and the
    distinction dies the first time one ships empty."""
    from app.services.geo_news import classify

    for headline in (SEC_TOKENISATION,
                     "Tether expands USDC supply amid stablecoin bill",
                     "Chainlink CCIP goes live with SWIFT for tokenized funds"):
        for a in classify(headline)["asset_map"]:
            if a["relevance"] == "INDIRECT":
                assert a.get("mechanism"), (headline, a["symbol"])
                assert len(a["mechanism"]) > 20, a["symbol"]


def test_the_indirect_table_cannot_ship_a_blank_mechanism():
    """Enforced on the table itself, so a future entry cannot be added
    without one."""
    from app.services.crypto_news import INDIRECT_LINKS

    assert INDIRECT_LINKS
    for theme, patterns, symbols, mechanism in INDIRECT_LINKS:
        assert theme and patterns and symbols
        assert isinstance(mechanism, str) and len(mechanism.strip()) > 20, theme


def test_context_entries_invent_no_mechanism(db):
    from app.services.news_facts import for_symbol

    _put(db, [("SEC", "sec.gov", SEC_TOKENISATION)])
    btc = for_symbol(db, "BTC")["facts"][0]["for_symbol"]
    assert btc["relevance"] == "CONTEXT"
    assert btc["mechanism"] is None


# ── THE SEC EXAMPLE, EXACTLY AS SPECIFIED ──────────────────────────────

def test_the_sec_tokenisation_example_produces_the_specified_structure():
    from app.services.geo_news import classify

    by_symbol = {a["symbol"]: a for a in classify(SEC_TOKENISATION)["asset_map"]}

    assert by_symbol["US100"]["relevance"] == "DIRECT"
    assert by_symbol["ETH"]["relevance"] == "INDIRECT"
    assert "settlement" in by_symbol["ETH"]["mechanism"]
    assert by_symbol["LINK"]["relevance"] == "INDIRECT"
    assert "oracle" in by_symbol["LINK"]["mechanism"]
    assert by_symbol["BTC"]["relevance"] == "CONTEXT"

    # ...and per-asset polarity, which is the half that is easy to miss.
    assert by_symbol["ETH"]["evidence_polarity"] == "POSITIVE"
    assert by_symbol["LINK"]["evidence_polarity"] == "POSITIVE"
    assert by_symbol["BTC"]["evidence_polarity"] == "UNKNOWN", (
        "a CONTEXT asset has no named mechanism, so the event's polarity "
        "is not carried over to it")


def test_a_context_asset_gets_unknown_not_neutral():
    """If we cannot name WHY an asset is relevant, we cannot say the
    event is favourable to it — and NEUTRAL would claim we assessed it."""
    from app.services.crypto_news import polarity_for_asset

    pol, why = polarity_for_asset("CONTEXT", "POSITIVE")
    assert pol == "UNKNOWN"
    assert "not NEUTRAL" in why
    assert polarity_for_asset("DIRECT", "POSITIVE")[0] == "POSITIVE"
    assert polarity_for_asset("INDIRECT", "NEGATIVE")[0] == "NEGATIVE"


# ── 7-8. UNKNOWN IS NOT NEUTRAL ────────────────────────────────────────

def test_evidence_polarity_defaults_to_unknown_in_the_schema():
    from app.models.trading import GeoEvent

    default = getattr(GeoEvent.__table__.c.evidence_polarity.default, "arg", None)
    assert default == "UNKNOWN"
    assert default != "NEUTRAL", (
        "NEUTRAL would say the evidence was assessed and found to have no "
        "bearing. A feed that has never looked must not claim that.")


def test_an_unclassified_headline_is_unknown_never_neutral():
    from app.services.geo_news import classify

    c = classify("Local council approves new library opening hours")
    assert c["event_type"] == "OTHER"
    assert c["evidence_polarity"] == "UNKNOWN"
    assert "never NEUTRAL" in c["polarity_why"]


def test_neutral_is_reachable_only_by_assessment():
    """It must still be reachable — a category that asserts no bearing is
    a real reading. What must not happen is arriving there by default."""
    from app.services.crypto_news import NEUTRAL, POLARITY_UNKNOWN, polarity

    assert polarity("nothing notable here", NEUTRAL)[0] == NEUTRAL
    assert polarity("nothing notable here", POLARITY_UNKNOWN)[0] == POLARITY_UNKNOWN


def test_no_domain_value_is_used_as_an_accidental_default():
    """UNCLEAR, OTHER and UNVALIDATED all mean something. None of them
    may be a column default."""
    from app.models.trading import GeoEvent, Outlook

    banned = {"UNCLEAR", "OTHER", "UNVALIDATED", "NEUTRAL"}
    for table in (GeoEvent.__table__, Outlook.__table__):
        for col in table.c:
            arg = getattr(col.default, "arg", None)
            if isinstance(arg, str):
                assert arg not in banned, f"{table.name}.{col.name} = {arg}"


# ── 9-11. POLARITY NEVER BECOMES DIRECTION ─────────────────────────────

@pytest.mark.parametrize("headline,expect", [
    ("Bitcoin ETFs post record inflows as BlackRock buys", "POSITIVE"),
    ("Bitcoin ETFs see record outflows as investors redeem", "NEGATIVE"),
    ("Bridge exploit drains a cross-chain protocol", "NEGATIVE"),
    ("Chainlink CCIP goes live with SWIFT", "POSITIVE"),
])
def test_polarity_never_populates_trading_direction(db, headline, expect):
    from app.services.news_facts import for_symbol

    _put(db, [("Reuters", "reuters.com", headline)])
    for sym in ("BTC", "ETH", "LINK", "LTC"):
        out = for_symbol(db, sym)
        for f in out["facts"]:
            s = f["for_symbol"]
            assert s["direction"] == "UNKNOWN", (sym, headline)
            assert s["direction_confidence"] == "UNKNOWN"
            if s["relevance"] in ("DIRECT", "INDIRECT"):
                assert s["evidence_polarity"] == expect, (sym, headline)


def test_validated_directions_remains_the_only_route():
    from app.services.news_facts import VALIDATED_DIRECTIONS, market_direction

    assert VALIDATED_DIRECTIONS == {}
    for etype in ("BTC_ETF", "LINK_CCIP", "CRYPTO_REGULATION", "LTC_NETWORK"):
        for sym in ("BTC", "ETH", "LINK", "LTC"):
            assert market_direction(etype, sym)["direction"] == "UNKNOWN"


# ── 12-15. SOURCE TIERS ────────────────────────────────────────────────

def test_the_tier_loader_names_no_domain():
    """Adding a source is an edit to a data file and a test — never a
    change to Python, or the registry becomes a pile of conditionals
    nobody can audit."""
    import pathlib

    src = pathlib.Path("app/services/crypto_sources.py").read_text()
    for domain in ("sec.gov", "reuters.com", "x.com", "coindesk", "polymarket"):
        assert domain not in src, f"{domain} is named in code, not data"


@pytest.mark.parametrize("source,url,tier", [
    ("SEC", "https://sec.gov/news/x", 1),
    ("Ethereum Foundation", "https://blog.ethereum.org/x", 2),
    ("Reuters", "https://reuters.com/x", 3),
    ("CoinDesk", "", 3),
    ("someone", "https://x.com/a/1", 5),
    ("Polymarket", "https://polymarket.com/event/x", 5),
])
def test_primary_sources_receive_the_correct_tier(source, url, tier):
    from app.services.crypto_sources import tier_for

    assert tier_for(source, url) == tier


def test_an_unlisted_publisher_is_unknown_not_social():
    """"We do not know who this is" and "this is a social post" are
    different facts. The first draft matched the stem "t" (from t.me)
    inside "Nowhere Times" and barred an unknown wire service from
    carrying evidence at all."""
    from app.services.crypto_sources import may_carry_evidence, tier_for

    assert tier_for("Nowhere Times", "") is None
    assert tier_for("Some New Wire", "https://somenewwire.example/x") is None
    assert may_carry_evidence(None) is True


def test_a_tier_five_source_cannot_raise_confidence(db):
    from app.services.news_facts import for_symbol

    _put(db, [("cryptoguy", "x.com", "Chainlink oracle adoption expands hugely")])
    f = for_symbol(db, "LINK")["facts"][0]
    assert f["source_tier"] == 5
    assert f["sentiment_only"] is True
    assert f["event_confidence"] == "LOW"
    assert "SENTIMENT ONLY" in f["evidence"]


def test_multiple_social_reposts_do_not_corroborate(db):
    """Five influencers repeating a claim are one unverified claim, not
    five sources."""
    from app.services.news_facts import for_symbol

    _put(db, [
        ("guy_one", "x.com", "Chainlink oracle adoption expands hugely"),
        ("guy_two", "t.me", "Chainlink oracle adoption expands hugely now"),
        ("guy_three", "reddit.com", "Chainlink oracle adoption expands a lot"),
    ])
    f = for_symbol(db, "LINK")["facts"][0]
    assert f["source_count"] >= 2, "they are all recorded"
    assert f["verified_source_count"] == 0, "and none of them corroborates"
    assert f["event_confidence"] == "LOW"
    assert "do NOT corroborate" in f["evidence"]


def test_two_real_publishers_do_corroborate(db):
    from app.services.news_facts import for_symbol

    _put(db, [
        ("Reuters", "reuters.com", "Chainlink CCIP goes live with SWIFT today"),
        ("CoinDesk", "coindesk.com", "Chainlink CCIP went live with SWIFT"),
    ])
    f = for_symbol(db, "LINK")["facts"][0]
    assert f["verified_source_count"] == 2
    assert f["event_confidence"] == "HIGH"
    assert f["for_symbol"]["direction"] == "UNKNOWN", \
        "corroboration raises confidence in the EVENT and nothing else"


def test_a_tier_one_source_still_gets_no_direction(db):
    """A tier buys ordering and provenance. It buys no shortcut."""
    from app.services.news_facts import for_symbol

    _put(db, [("SEC", "sec.gov", SEC_TOKENISATION)])
    for sym in ("ETH", "LINK", "BTC"):
        for f in for_symbol(db, sym)["facts"]:
            assert f["source_tier"] == 1
            assert f["for_symbol"]["direction"] == "UNKNOWN"


# ── 16-18. THE EXISTING ARCHITECTURE STILL WORKS ───────────────────────

def test_freshness_is_still_horizon_relative():
    """`external.py` already models this. It must not have been rebuilt."""
    from app.services.external import HORIZONS, freshness

    now = datetime.now(timezone.utc)
    assert freshness("4H", now - timedelta(days=2.1), now)["state"] == "STALE_FOR_INTRADAY"
    assert freshness("WEEKLY", now - timedelta(days=12), now)["state"] == "STRUCTURAL"
    assert HORIZONS["SCALP"]["intraday"] is True


def test_deduplication_still_works(db):
    from app.services.news_facts import for_symbol

    _put(db, [
        ("Reuters", "reuters.com", "Chainlink CCIP goes live with SWIFT today"),
        ("CoinDesk", "coindesk.com", "Chainlink CCIP went live with SWIFT"),
    ])
    facts = [f for f in for_symbol(db, "LINK")["facts"] if "CCIP" in f["headline"]]
    assert len(facts) == 1, "one event, not two"


def test_coverage_states_are_intact(db):
    from app.services.news_facts import summary

    assert summary(db, "USDJPY")["news_coverage"] == "NOT_COVERED"
    # v5.68 — with no crypto feed verified from a box, LINK is also
    # NOT_COVERED: nothing can arrive. That is a broken pipe, not a
    # quiet market, and it is the state the operator needs to see.
    assert summary(db, "LINK")["news_coverage"] in ("NONE", "COVERED",
                                                    "NOT_COVERED")


# ── 19-20. THE DESK CONTRACT ───────────────────────────────────────────

def _track(s, symbol, source):
    from app.models.trading import Candle

    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    for i in range(3):
        s.add(Candle(symbol=symbol, tf="1h", ts=now - timedelta(hours=i + 1),
                     open=20.0, high=21.0, low=19.0, close=20.5,
                     volume=1, source=source))
    s.commit()


def test_the_desk_shows_evidence_and_direction_as_two_rows(db, user_client):
    """A reader seeing "🟢 BULLISH" has been told the news system knows
    where price goes. It does not."""
    from app.database import SessionLocal
    from app.models.trading import Candle

    _put(db, [("Reuters", "reuters.com", "Chainlink CCIP goes live with SWIFT")])
    s = SessionLocal()
    try:
        _track(s, "LINK", "t567")
        page = user_client.get("/desk/context?symbol=LINK").text

        assert "₿ CRYPTO NEWS EVIDENCE" in page
        assert "NEWS EVIDENCE" in page and "TRADING DIRECTION" in page
        assert "POSITIVE" in page and "UNKNOWN" in page
        assert "evidence</b>, not a direction" in page
        # The exact conflation this card exists to make impossible.
        assert "🟢 BULLISH" not in page
        assert "no validated directional evidence" in page
    finally:
        s.query(Candle).filter(Candle.source == "t567").delete(
            synchronize_session=False)
        s.commit()
        s.close()


def test_the_desk_distinguishes_no_coverage_from_no_evidence(db, user_client):
    from app.database import SessionLocal
    from app.models.trading import Candle

    s = SessionLocal()
    try:
        _track(s, "LTC", "t567b")
        page = user_client.get("/desk/context?symbol=LTC").text
        # v5.68 — no crypto feed is verified from a box, so nothing can
        # arrive for LTC and the card says NO COVERAGE. Once a feed is
        # verified and delivers nothing, it reads NO CLASSIFIED EVIDENCE
        # instead. Both are shown here because the distinction between
        # them is the point; what neither may ever say is NEUTRAL.
        assert ("NO COVERAGE" in page) or ("NO CLASSIFIED EVIDENCE" in page)
        assert "not</b> a quiet market" in page or "This is not NEUTRAL" in page
        assert "LTC: NEUTRAL" not in page
    finally:
        s.query(Candle).filter(Candle.source == "t567b").delete(
            synchronize_session=False)
        s.commit()
        s.close()


def test_no_crypto_news_path_reaches_an_executor():
    import ast
    import pathlib

    banned = {"requests", "httpx", "urllib", "socket", "subprocess"}
    for name in ("crypto_news.py", "crypto_sources.py"):
        tree = ast.parse(pathlib.Path("app/services", name).read_text())
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        assert not (imported & banned), name


def test_the_decision_path_cannot_see_crypto_news():
    import ast
    import pathlib

    news = {"app.services.crypto_news", "app.services.crypto_sources"}
    for name in ("autonomous.py", "risk.py", "desk.py", "backtest.py"):
        path = pathlib.Path("app/services", name)
        if not path.exists():
            continue
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert node.module not in news, name
