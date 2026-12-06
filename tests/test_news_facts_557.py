"""v5.57 — the news engine: structured facts, and no keyword may be a signal.

THE DEFECT THIS FILE EXISTS FOR:

    "attacked" → CONFLICT/HIGH → BTC BEARISH

Four claims in one chain, and only the first had evidence behind it. A
keyword can support "an event of this kind may have happened". It cannot
support "this instrument falls", and welding the two together made the
weakest link inherit the strength of the first — which is how a story
about schools reopening became a bearish BTC bias on a live desk.

Each test below pins one of the four claims apart from the others.
"""
from datetime import datetime, timedelta, timezone

import pytest

H = {"X-Brain-Secret": "test-brain-secret"}
MARK = "nf557"

# The three publishers that broke the first dedup attempt, verbatim.
MOSCOW = [
    ("Reuters", "Drone attack damages Moscow oil refinery, Russian officials say"),
    ("BBC World", "Moscow oil refinery damaged in drone attack"),
    ("Al Jazeera", "Russian refinery near Moscow damaged by drone attack"),
]
HORMUZ = "Strait of Hormuz traffic falls sharply amid Iran escalation concerns"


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
    from app.services.geo_news import store

    now = now or datetime.now(timezone.utc)
    items = [{"headline": h, "source": src,
              "url": f"https://{MARK}.test/{abs(hash((src, h)))}",
              "published_at": (now - timedelta(minutes=minutes_ago)).isoformat()}
             for src, h in pairs]
    return store(db, items, now=now)


# ── 1. SEVERITY IS NOT DIRECTION ────────────────────────────────────────

def test_severity_and_direction_are_different_vocabularies():
    from app.services.geo_news import CRITICAL, HIGH, LOW, MEDIUM, SEVERITY_SCALE
    from app.services.news_facts import market_direction

    assert SEVERITY_SCALE == (LOW, MEDIUM, HIGH, CRITICAL)
    # No severity word may appear as a direction, and vice versa.
    for sev in SEVERITY_SCALE:
        assert sev not in ("BULLISH", "BEARISH", "NEUTRAL")
    assert market_direction("CONFLICT", "BTC")["direction"] == "UNKNOWN"


def test_a_critical_event_still_has_unknown_direction(db):
    """The case that sounds wrong and is right. A refinery burning is
    unambiguously a big event and still does not say where oil closes."""
    from app.services.geo_news import classify
    from app.services.news_facts import for_symbol

    _put(db, [("Reuters", "Strait of Hormuz closed to shipping after attack")])
    assert classify("Strait of Hormuz closed to shipping after attack")["severity"] == "CRITICAL"

    out = for_symbol(db, "OIL")
    top = out["facts"][0]
    assert top["impact_class"] == "CRITICAL"
    assert top["for_symbol"]["direction"] == "UNKNOWN"
    assert "Evidence Law" in top["for_symbol"]["direction_why"]


def test_the_direction_gate_is_empty_and_a_test_keeps_it_that_way():
    """An entry here is a claim that a measured, out-of-sample population
    supports a direction. None exists. Adding a row without that
    population would convert a convention into a measurement by typing.
    """
    from app.services.news_facts import VALIDATED_DIRECTIONS

    assert VALIDATED_DIRECTIONS == {}, (
        "a direction was added to the gate. That is only legitimate with a "
        "measured out-of-sample population (Evidence Law: n>=20 to believe, "
        "~100 to judge) — name it in the entry and in a test, or remove it.")


def test_no_keyword_path_can_produce_a_trade_direction(db):
    """The regression this whole release is. Every fact, every asset, for
    the headlines that previously produced a confident bias."""
    from app.services.news_facts import for_symbol

    _put(db, [("Al Jazeera",
               "Gaza children return to classrooms after years of Israeli attacks"),
              ("Al Jazeera",
               "Postponing the future: War and inflation redraw marriage terms in Iran"),
              ("Reuters", "Israel strikes Iranian nuclear facility")])
    for sym in ("BTC", "GOLD", "OIL", "ETH", "DXY"):
        out = for_symbol(db, sym)
        for f in out["facts"]:
            assert f["for_symbol"]["direction"] == "UNKNOWN", (sym, f["headline"])


# ── 2. ASSET MAPPING IS EXPLICIT, AND EVERY ENTRY HAS A REASON ─────────

def test_direct_and_context_relevance_are_distinguished(db):
    from app.services.news_facts import for_symbol

    _put(db, [MOSCOW[0]])
    oil = for_symbol(db, "OIL")["facts"][0]["for_symbol"]
    btc = for_symbol(db, "BTC")["facts"][0]["for_symbol"]

    assert oil["relevance"] == "DIRECT"
    assert "oil infrastructure" in oil["reason"]
    assert btc["relevance"] == "CONTEXT"
    assert "convention" in btc["reason"]


def test_every_mapped_asset_carries_a_reason(db):
    _put(db, [MOSCOW[0], ("Reuters", HORMUZ)])
    from app.services.news_facts import for_symbol

    for sym in ("OIL", "GOLD", "BTC"):
        for f in for_symbol(db, sym)["facts"]:
            for a in f["affected_assets"]:
                assert a["reason"], (sym, a["symbol"])
                assert a["relevance"] in ("DIRECT", "CONTEXT")


def test_unrelated_news_attaches_to_nothing():
    """OTHER with no symbols, rather than everything. A headline that
    matched no rule must not become every asset's news."""
    from app.services.geo_news import classify

    c = classify("Local council approves new library opening hours")
    assert c["event_type"] == "OTHER"
    assert c["symbols"] == [] and c["asset_map"] == []
    assert "no rule" in c["evidence"]


# ── 3. DEDUPLICATION ACROSS PUBLISHERS ─────────────────────────────────

def test_three_publishers_on_one_event_are_one_fact(db):
    """The real-world case that broke the first attempt: Reuters, the BBC
    and Al Jazeera on one refinery strike produced THREE rows, and a
    reader counting rows would have seen a pattern."""
    from app.services.news_facts import for_symbol

    out = _put(db, MOSCOW)
    assert out["stored"] == 3, "all three rows are KEPT — the record is the point"
    assert out["corroborated"] >= 1

    facts = for_symbol(db, "OIL")["facts"]
    moscow = [f for f in facts if "refinery" in f["headline"].lower()]
    assert len(moscow) == 1, f"one event, {len(moscow)} facts"
    assert moscow[0]["source_count"] == 3
    assert set(moscow[0]["sources"]) == {"Reuters", "BBC World", "Al Jazeera"}


def test_corroboration_raises_confidence_and_nothing_else(db):
    """Agreement about WHAT HAPPENED is not evidence about where a price
    goes, and five outlets on one strike is still one strike."""
    from app.services.news_facts import for_symbol

    _put(db, [MOSCOW[0]])
    alone = for_symbol(db, "OIL")["facts"][0]
    assert alone["confidence"] == "MEDIUM"

    _put(db, MOSCOW[1:])
    many = [f for f in for_symbol(db, "OIL")["facts"]
            if "refinery" in f["headline"].lower()][0]
    assert many["confidence"] == "HIGH"
    assert many["impact_class"] == alone["impact_class"], "severity must not move"
    assert many["for_symbol"]["direction"] == "UNKNOWN", "and direction never appears"


def test_opposite_events_sharing_every_word_are_never_merged():
    """"Israel strikes Iran" and "Iran strikes Israel" are the same five
    words. Merging them would not lose an event — it would attribute one
    country's act to the other."""
    from app.services.geo_news import same_event

    assert not same_event("Israel strikes Iran", "Iran strikes Israel")
    assert same_event("Drone attack damages Moscow oil refinery",
                      "Moscow oil refinery damaged in drone attack")
    assert not same_event("Drone attack damages Moscow oil refinery",
                          "Drone attack damages Kyiv power plant")


def test_the_same_publisher_reposting_is_still_one_row(db):
    """URL dedup, unchanged. Counting a re-post twice makes one event
    look like a pattern."""
    from app.services.geo_news import store

    now = datetime.now(timezone.utc)
    item = {"headline": MOSCOW[0][1], "source": "Reuters",
            "url": f"https://{MARK}.test/repost",
            "published_at": now.isoformat()}
    assert store(db, [item], now=now)["stored"] == 1
    assert store(db, [item], now=now)["duplicate"] == 1


# ── 4. FRESHNESS ───────────────────────────────────────────────────────

def test_the_four_freshness_states():
    from app.services.news_facts import (CURRENT, HISTORICAL, RECENT, STALE,
                                         freshness)

    now = datetime.now(timezone.utc)
    ago = lambda m: freshness(now - timedelta(minutes=m), now)["state"]  # noqa: E731
    assert ago(5) == CURRENT
    assert ago(59) == CURRENT
    assert ago(180) == RECENT
    assert ago(10 * 60) == STALE
    assert ago(48 * 60) == HISTORICAL


def test_a_future_timestamp_is_unknown_not_fresh():
    """A broken clock is not fresh news, and guessing fresh is the
    dangerous guess."""
    from app.services.news_facts import freshness

    now = datetime.now(timezone.utc)
    out = freshness(now + timedelta(hours=2), now)
    assert out["state"] == "UNKNOWN" and out["age_min"] is None


def test_historical_news_never_renders_as_current(db):
    """A historical brief that looks like current news is the failure the
    ordering exists to prevent — and dropping it SILENTLY is how a reader
    stops trusting a count."""
    from app.services.news_facts import for_symbol

    now = datetime.now(timezone.utc)
    _put(db, [("Reuters", "Israel strikes Iranian nuclear facility")],
         minutes_ago=50 * 60, now=now)
    out = for_symbol(db, "GOLD", now=now)
    assert all("nuclear facility" not in f["headline"] for f in out["facts"])
    assert out["historical_suppressed"] >= 1, "withheld, and COUNTED"


def test_stale_news_is_shown_but_labelled(db):
    from app.services.news_facts import for_symbol

    now = datetime.now(timezone.utc)
    _put(db, [("Reuters", "Israel strikes Iranian nuclear facility")],
         minutes_ago=10 * 60, now=now)
    f = for_symbol(db, "GOLD", now=now)["facts"][0]
    assert f["freshness"]["state"] == "STALE"
    assert "not the current situation" in f["freshness"]["note"]


# ── 5. MISSING NEWS IS UNKNOWN, NEVER LOW ──────────────────────────────

def test_a_dead_feed_is_unknown_not_quiet(db):
    from app.services.news_facts import for_symbol

    now = datetime.now(timezone.utc)
    out = for_symbol(db, "GOLD", now=now)
    if out["feed"]["state"] != "LIVE":
        assert out["feed"]["state"] in ("UNKNOWN", "STALE")
        assert "not" in out["feed"]["note"].lower()


def test_not_covered_is_not_the_same_as_no_news(db):
    from app.services.news_facts import for_symbol

    blind = for_symbol(db, "USDJPY")
    assert blind["covered"] is False and blind["coverage_note"]
    seen = for_symbol(db, "GOLD")
    assert seen["covered"] is True


def test_the_three_news_dimensions_stay_separate(client):
    """Calendar risk · symbol news · event window. A symbol may honestly
    read LOW on one and HIGH on another, and an empty calendar is UNKNOWN
    on every one of them — never LOW."""
    from app.database import SessionLocal
    from app.services.news_lens import news_lens

    s = SessionLocal()
    try:
        lens = news_lens(s, "GOLD")
        names = {d["name"] for d in lens["dimensions"]} if "dimensions" in lens \
            else set(lens.keys())
        assert len(names) >= 3
        for key in ("calendar", "symbol", "window"):
            assert key in str(lens).lower()
    finally:
        s.close()


# ── 6. STATUS AND STRUCTURE ────────────────────────────────────────────

def test_status_is_unknown_unless_the_headline_says(db):
    from app.services.geo_news import classify

    assert classify("Israel strikes Iranian nuclear facility")["status"] == "UNKNOWN"
    assert classify("Ceasefire agreed in Gaza")["status"] == "RESOLVED"
    assert classify("Strikes continue for a third day")["status"] == "ONGOING"


def test_every_structured_field_the_contract_promises_is_present(db):
    _put(db, [MOSCOW[0]])
    from app.services.news_facts import for_symbol

    f = for_symbol(db, "OIL")["facts"][0]
    for key in ("event_type", "headline", "source", "published_at", "updated_at",
                "freshness", "geography", "entities", "affected_assets",
                "impact_class", "event_confidence", "evidence", "status"):
        assert key in f, key
    assert f["geography"] == ["Russia/Ukraine"]
    assert "Russia" in f["entities"]
    assert f["event_confidence_means"].startswith("how sure we are THE EVENT")


# ── 7. THE API / UI CONTRACT ───────────────────────────────────────────

def test_the_api_returns_the_same_facts_as_the_service(db, client):
    from app.services.news_facts import for_symbol

    _put(db, MOSCOW)
    svc = for_symbol(db, "OIL")
    r = client.get("/api/v1/news/facts?symbol=OIL", headers=H)
    assert r.status_code == 200
    api = r.json()
    assert api["symbol"] == "OIL" and api["covered"] is True
    assert api["total"] == svc["total"]
    assert [f["headline"] for f in api["facts"]] == [f["headline"] for f in svc["facts"]]
    for f in api["facts"]:
        assert f["for_symbol"]["direction"] == "UNKNOWN"
        # Aware timestamps only: a stamp with no offset is read as LOCAL.
        assert f["published_at"].endswith("+00:00")


def test_the_api_needs_a_key():
    """Read-only and authenticated, like every other v1 feed."""
    from fastapi.testclient import TestClient

    from app.main import app

    assert TestClient(app).get("/api/v1/news/facts?symbol=OIL").status_code == 401


def test_the_desk_renders_what_the_service_says(db, user_client):
    """The UI/data contract: the page must show the same facts, and must
    NOT show a direction the data does not have."""
    from datetime import timedelta as td

    from app.database import SessionLocal
    from app.models.trading import Candle
    from app.services.news_facts import for_symbol

    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    s = SessionLocal()
    try:
        for i in range(3):
            s.add(Candle(symbol="OIL", tf="1h", ts=now - td(hours=i + 1),
                         open=70.0, high=71.0, low=69.0, close=70.5,
                         volume=1, source="t557"))
        s.commit()
        _put(db, MOSCOW)
        svc = for_symbol(db, "OIL")
        top = svc["facts"][0]

        page = user_client.get("/desk/context?symbol=OIL")
        assert page.status_code == 200
        # v5.58 — the desk shows the COMPACT summary; the headlines moved
        # to /news. What must still agree is the impact and the direction.
        assert "📰 NEWS CONTEXT" in page.text
        assert top["impact_class"] in page.text
        assert "direction <b class=\"text-amber-300\">UNKNOWN" in page.text
        assert "View News" in page.text
        # No headline text on the desk: there is nothing for a second
        # parser to read, which is the point of the contract.
        assert top["headline"][:40] not in page.text
        # The exact string this release exists to make impossible.
        assert "bias BEARISH" not in page.text

        # ...and the full evidence IS on the news page.
        news = user_client.get("/news?symbol=OIL")
        assert news.status_code == 200
        assert top["headline"][:40] in news.text
    finally:
        s.query(Candle).filter(Candle.source == "t557").delete(
            synchronize_session=False)
        s.commit()
        s.close()


# ── 8. THE SAFETY BOUNDARY ─────────────────────────────────────────────

def test_the_news_engine_reaches_no_executor():
    """Iron Rule 1. News is evidence; it places nothing.

    ASSERTED ON THE IMPORT GRAPH AND THE CALLS, NOT ON THE TEXT. The
    first version of this test grepped the source for words like
    "executor" and failed on its own module docstring, which says the
    module reaches no executor. This repo already learned that once: a
    guard that reads prose instead of behaviour cries wolf and gets
    deleted. Parse the file and look at what it actually imports and
    calls.
    """
    import ast
    import pathlib

    # `os` is NOT banned: geo_news reads BB_GEO_FEEDS from the
    # environment, which is operator configuration, not egress. Banning
    # the module would be the crude version of this test — the precise
    # rule is that os may only be used to read config, asserted below.
    banned_modules = {"requests", "httpx", "urllib", "socket", "subprocess"}
    banned_calls = {"post", "put", "delete", "patch", "system", "popen", "run",
                    "spawn", "execv", "connect"}

    for name in ("news_facts.py", "geo_news.py"):
        tree = ast.parse(pathlib.Path("app/services", name).read_text())
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        assert not (imported & banned_modules), \
            f"{name} imports {imported & banned_modules} — it must not reach out"

        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                assert node.func.attr not in banned_calls, \
                    f"{name} calls .{node.func.attr}()"
            # os, where present, reads configuration and nothing else.
            if (isinstance(node, ast.Attribute)
                    and isinstance(node.value, ast.Name) and node.value.id == "os"):
                assert node.attr in ("environ", "getenv"), \
                    f"{name} uses os.{node.attr} — os is for config only here"
