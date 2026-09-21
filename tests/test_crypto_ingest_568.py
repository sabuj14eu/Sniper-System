"""v5.68 — crypto INGESTION. Getting real news into the tested pipeline.

The classifier understood crypto news and nothing was delivering any.
This is the route, and the rule that shapes all of it:

**ONLY THE BOX CAN VERIFY THE BOX.** A URL that answers from a laptop
and 404s from the server is not a usable feed. The session that proposed
these candidates could reach none of those hosts — including the BBC feed
that works in production — so every feed ships `enabled: false` and only
`scripts/verify_feeds.py`, run in production, may enable one.

And the operational invariant:

    NO COVERAGE ≠ NO NEWS

A dead pipe and a quiet market produce the same empty table. Only one of
them is about the world, and the one that is not must never render as
`BTC: NEUTRAL`.
"""
from datetime import datetime, timedelta, timezone

import pytest

MARK = "ingest568"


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


def _put(db, triples, minutes_ago=15, now=None):
    from app.services.geo_news import store

    now = now or datetime.now(timezone.utc)
    return store(db, [{
        "headline": h, "source": src,
        "url": f"https://{host}/{MARK}/{abs(hash(h))}",
        "published_at": (now - timedelta(minutes=minutes_ago)).isoformat()}
        for src, host, h in triples], now=now)


# ── 1. NOTHING SHIPS ENABLED ───────────────────────────────────────────

def test_no_feed_ships_enabled_without_box_verification():
    """The one rule this release is built around. A candidate URL is a
    proposal, not a feed."""
    from app.services.feed_registry import OK, all_feeds, usable_feeds

    feeds = all_feeds()
    assert feeds, "the registry must carry candidates"
    for f in feeds:
        if f.get("enabled"):
            assert f.get("verification_status") == OK, f["source"]
            assert f.get("last_verified"), f["source"]
    assert usable_feeds() == [], (
        "this repository has never run the verifier on a box, so no feed "
        "may be usable — a passing test here would mean a guessed URL "
        "shipped enabled")


def test_the_registry_loader_names_no_url():
    """Adding a feed is an edit to data and a verification run, never a
    change to Python."""
    import pathlib

    src = pathlib.Path("app/services/feed_registry.py").read_text()
    for fragment in ("http://", "https://", ".com", ".gov", ".xml"):
        assert fragment not in src, f"{fragment} is named in code, not data"


def test_reuters_keeps_its_tier_and_has_no_route():
    """A tier rates a publisher when an item arrives FROM it. A feed is
    where items come from. Reuters has the first and not the second."""
    from app.services.crypto_sources import tier_for
    from app.services.feed_registry import all_feeds

    assert tier_for("Reuters", "https://reuters.com/x") == 3
    reuters = next(f for f in all_feeds() if f["source"] == "Reuters")
    assert not reuters["enabled"]
    assert not str(reuters["url"] or "").strip()
    assert "404" in reuters["failure_reason"]


def test_an_expired_verification_is_not_a_verification():
    """Feeds rot. An `OK` from three months ago is a claim nobody has
    checked — which is the health-endpoint lie (Iron Rule 5)."""
    from app.services.feed_registry import VERIFICATION_MAX_AGE_DAYS

    assert 1 <= VERIFICATION_MAX_AGE_DAYS <= 90


# ── 2. THE VERIFIER'S SIX NAMED OUTCOMES ───────────────────────────────

def _feed(url="https://example.test/f.xml"):
    return {"source": "T", "url": url}


def _th():
    return {"max_age_hours": 48, "min_items": 3, "timeout_seconds": 5}


def _rss(items, when=None):
    when = when or datetime.now(timezone.utc)
    rows = "".join(
        f"<item><title>{t}</title><link>https://e.test/{i}</link>"
        f"<pubDate>{when.strftime('%a, %d %b %Y %H:%M:%S +0000')}</pubDate></item>"
        for i, t in enumerate(items))
    return f"<rss><channel>{rows}</channel></rss>".encode()


@pytest.fixture
def fake_http(monkeypatch):
    import scripts.verify_feeds as vf

    def _set(body=None, code=200, raise_exc=None):
        class _R:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def getcode(self): return code
            def read(self): return body

        def _open(req, timeout=None):
            if raise_exc:
                raise raise_exc
            return _R()

        monkeypatch.setattr(vf.urllib.request, "urlopen", _open)
    return _set


def test_a_working_feed_verifies_ok(fake_http):
    import scripts.verify_feeds as vf

    fake_http(_rss(["a", "b", "c", "d"]))
    r = vf.check(_feed(), _th(), datetime.now(timezone.utc))
    assert r["status"] == "OK" and r["items"] == 4
    assert r["newest_age_h"] is not None


def test_a_404_feed_is_rejected(fake_http):
    import urllib.error

    import scripts.verify_feeds as vf

    fake_http(raise_exc=urllib.error.HTTPError(
        "u", 404, "Not Found", {}, None))
    r = vf.check(_feed(), _th(), datetime.now(timezone.utc))
    assert r["status"] == "HTTP_ERROR" and "404" in r["reason"]


def test_a_malformed_body_is_a_parse_error_not_a_crash(fake_http):
    import scripts.verify_feeds as vf

    fake_http(b"<rss><channel><item>broken")
    r = vf.check(_feed(), _th(), datetime.now(timezone.utc))
    assert r["status"] == "PARSE_ERROR"


def test_an_empty_feed_is_named_empty(fake_http):
    import scripts.verify_feeds as vf

    fake_http(_rss(["only one"]))
    r = vf.check(_feed(), _th(), datetime.now(timezone.utc))
    assert r["status"] == "EMPTY"


def test_a_stale_feed_is_detected(fake_http):
    """The route answers and the publisher has gone quiet. Different
    from a 404, and a different fix."""
    import scripts.verify_feeds as vf

    old = datetime.now(timezone.utc) - timedelta(days=9)
    fake_http(_rss(["a", "b", "c", "d"], when=old))
    r = vf.check(_feed(), _th(), datetime.now(timezone.utc))
    assert r["status"] == "STALE" and "beyond" in r["reason"]


def test_a_feed_without_timestamps_is_rejected(fake_http):
    """Freshness is the whole contract; a feed that cannot be aged
    cannot enter it."""
    import scripts.verify_feeds as vf

    body = b"<rss><channel>" + b"".join(
        b"<item><title>x</title></item>" for _ in range(5)) + b"</channel></rss>"
    fake_http(body)
    r = vf.check(_feed(), _th(), datetime.now(timezone.utc))
    assert r["status"] == "NO_TIMESTAMPS"


def test_a_feed_with_no_url_is_not_silently_ok(fake_http):
    import scripts.verify_feeds as vf

    r = vf.check(_feed(url=""), _th(), datetime.now(timezone.utc))
    assert r["status"] == "HTTP_ERROR" and "nothing to verify" in r["reason"]


def test_the_six_failure_names_are_distinct():
    """One word like "failed" would hide which it was, and a 404, a
    STALE and a NO_TIMESTAMPS have completely different fixes."""
    from app.services.feed_registry import STATUSES

    assert len(set(STATUSES)) == 7


# ── 3. THE FETCHER ─────────────────────────────────────────────────────

def test_a_malformed_item_does_not_cost_the_whole_feed(monkeypatch):
    """One bad entry must not lose the other twenty-four."""
    import scripts.push_cryptonews as pc

    body = (b"<rss><channel>"
            b"<item><title>good one</title><link>https://e.test/1</link>"
            b"<pubDate>Sat, 20 Sep 2026 10:00:00 +0000</pubDate></item>"
            b"<item><nothing/></item>"
            b"<item><title>good two</title><link>https://e.test/2</link></item>"
            b"</channel></rss>")

    class _R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return body

    monkeypatch.setattr(pc.urllib.request, "urlopen",
                        lambda req, timeout=None: _R())
    items, err = pc.fetch({"source": "T", "url": "https://e.test/f"}, 5,
                          datetime.now(timezone.utc))
    assert err == ""
    assert [i["headline"] for i in items] == ["good one", "good two"]


def test_a_dead_feed_is_an_error_not_an_empty_list(monkeypatch):
    import scripts.push_cryptonews as pc

    def _boom(req, timeout=None):
        raise OSError("connection refused")

    monkeypatch.setattr(pc.urllib.request, "urlopen", _boom)
    items, err = pc.fetch({"source": "T", "url": "https://e.test/f"}, 5,
                          datetime.now(timezone.utc))
    assert items == [] and "OSError" in err


def test_the_fetcher_classifies_nothing():
    """One classifier, one answer. A second parser here is the only way
    a feed scoped ALL_CRYPTO could ever make an article LINK DIRECT."""
    import ast
    import pathlib

    tree = ast.parse(pathlib.Path("scripts/push_cryptonews.py").read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            assert "geo_news" not in node.module
            assert "crypto_news" not in node.module


# ── 4. ASSET ROUTING SURVIVES INGESTION ────────────────────────────────

@pytest.mark.parametrize("headline,symbol", [
    ("Bitcoin ETFs post record inflows as BlackRock buys", "BTC"),
    ("Ethereum Pectra upgrade ships to mainnet", "ETH"),
    ("Chainlink CCIP goes live with SWIFT", "LINK"),
    ("Litecoin halving completes at record hashrate", "LTC"),
])
def test_an_article_reaches_its_asset(db, headline, symbol):
    from app.services.news_facts import for_symbol

    _put(db, [("CoinDesk", "coindesk.com", headline)])
    facts = for_symbol(db, symbol)["facts"]
    assert facts, (headline, symbol)
    assert facts[0]["for_symbol"]["relevance"] == "DIRECT"


def test_a_broad_crypto_article_never_becomes_link_direct(db):
    """The feed says what the PUBLISHER covers. Asset relevance is the
    classifier's, and a CoinDesk feed scoped ALL_CRYPTO may not make a
    Bitcoin ETF piece into Chainlink evidence."""
    from app.services.news_facts import for_symbol

    _put(db, [("CoinDesk", "coindesk.com",
               "Bitcoin ETFs post record inflows as BlackRock buys")])
    for f in for_symbol(db, "LINK")["facts"]:
        assert f["for_symbol"]["relevance"] != "DIRECT"


def test_the_source_tier_survives_ingestion(db):
    from app.services.news_facts import for_symbol

    _put(db, [("SEC", "sec.gov",
               "SEC allows qualifying tokenized-stock trading on public blockchains")])
    f = for_symbol(db, "ETH")["facts"][0]
    assert f["source_tier"] == 1
    assert f["source_tier_label"] == "PRIMARY"


def test_the_timestamp_survives_ingestion(db):
    from app.services.news_facts import for_symbol

    now = datetime.now(timezone.utc)
    _put(db, [("CoinDesk", "coindesk.com", "Chainlink CCIP goes live with SWIFT")],
         minutes_ago=90, now=now)
    f = for_symbol(db, "LINK", now=now)["facts"][0]
    assert 85 <= f["freshness"]["age_min"] <= 95
    assert f["freshness"]["state"] == "RECENT"


def test_duplicate_articles_still_collapse(db):
    from app.services.news_facts import for_symbol

    _put(db, [("CoinDesk", "coindesk.com", "Chainlink CCIP goes live with SWIFT today"),
              ("The Block", "theblock.co", "Chainlink CCIP went live with SWIFT")])
    facts = [f for f in for_symbol(db, "LINK")["facts"] if "CCIP" in f["headline"]]
    assert len(facts) == 1
    assert facts[0]["verified_source_count"] == 2


# ── 5. PREDICTION MARKETS ARE FORECASTS, NOT REPORTS ───────────────────

def test_a_prediction_market_cannot_corroborate_an_event(db):
    """Polymarket at 70% is a price — a well-informed one, since traders
    there have money at risk. But no amount of conviction in a FORECAST
    makes it a REPORT that something happened."""
    from app.services.news_facts import for_symbol

    _put(db, [
        ("Polymarket", "polymarket.com",
         "Chainlink CCIP SWIFT integration probability rises to 70 percent"),
        ("Kalshi", "kalshi.com",
         "Chainlink CCIP SWIFT integration probability rises to 72 percent"),
    ])
    f = for_symbol(db, "LINK")["facts"][0]
    assert f["source_tier"] == 5
    assert f["sentiment_only"] is True
    assert f["verified_source_count"] == 0, \
        "two prediction markets agreeing is not two reports"
    assert f["event_confidence"] == "LOW"
    assert f["for_symbol"]["direction"] == "UNKNOWN"


def test_a_prediction_market_cannot_be_promoted_by_a_real_publisher(db):
    """A real report corroborates; the forecast alongside it does not
    add a second source."""
    from app.services.news_facts import for_symbol

    _put(db, [
        ("Polymarket", "polymarket.com",
         "Chainlink CCIP SWIFT integration probability rises today"),
        ("Reuters", "reuters.com",
         "Chainlink CCIP SWIFT integration probability rises"),
    ])
    f = for_symbol(db, "LINK")["facts"][0]
    assert f["verified_source_count"] == 1
    assert f["event_confidence"] != "HIGH"


def test_prediction_markets_are_registered_as_tier_five():
    from app.services.crypto_sources import is_sentiment_only, tier_for

    for name, url in (("Polymarket", "https://polymarket.com/e/x"),
                      ("Kalshi", "https://kalshi.com/x"),
                      ("Manifold", "https://manifold.markets/x")):
        assert tier_for(name, url) == 5, name
        assert is_sentiment_only(5)


# ── 6. FEED FAILURE IS VISIBLE ─────────────────────────────────────────

def test_no_verified_feed_reads_as_no_coverage_not_no_news(db):
    """The operational requirement. With every crypto feed down the desk
    must say NO COVERAGE — never BTC: NEUTRAL."""
    from app.services.news_facts import summary

    for sym in ("BTC", "ETH", "LINK", "LTC"):
        out = summary(db, sym)
        assert out["news_coverage"] == "NOT_COVERED", sym
        assert "no crypto feed is verified" in out["coverage_note"]
        assert out["evidence_polarity"] == "UNKNOWN", sym
        assert out["evidence_polarity"] != "NEUTRAL", sym


def test_a_non_crypto_asset_is_unaffected_by_crypto_feed_health(db):
    """Crypto feed health must not blind the geopolitical arm."""
    from app.services.news_facts import summary

    assert summary(db, "GOLD")["news_coverage"] in ("NONE", "COVERED")


def test_feed_health_counts_are_on_the_desk_contract(db):
    from app.services.news_facts import summary

    fh = summary(db, "BTC")["feed_health"]
    assert fh["total"] >= 10
    assert fh["healthy"] == 0 and fh["coverage"] == "NO_COVERAGE"
    assert "broken pipe" in fh["note"]


def test_the_desk_shows_feed_health_and_says_nothing_can_arrive(db, user_client):
    from app.database import SessionLocal
    from app.models.trading import Candle

    s = SessionLocal()
    try:
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        for i in range(3):
            s.add(Candle(symbol="BTC", tf="1h", ts=now - timedelta(hours=i + 1),
                         open=81000.0, high=81500.0, low=80500.0, close=81200.0,
                         volume=1, source="t568"))
        s.commit()
        page = user_client.get("/desk?symbol=BTC").text
        assert "NO COVERAGE" in page
        assert "crypto feeds:" in page
        assert "nothing can arrive" in page
        assert "not</b> a quiet market" in page
        assert "BTC: NEUTRAL" not in page
    finally:
        s.query(Candle).filter(Candle.source == "t568").delete(
            synchronize_session=False)
        s.commit()
        s.close()


def test_the_fetcher_refuses_when_nothing_is_verified(monkeypatch, capsys):
    """A fetcher that reports success on zero feeds is how a dead pipe
    becomes "no news"."""
    import scripts.push_cryptonews as pc

    monkeypatch.setenv("BB_BRAIN_WEBHOOK_SECRET", "x")
    assert pc.main() == 2
    out = capsys.readouterr().out
    assert "NOT RUNNABLE" in out and "verify_feeds.py" in out
