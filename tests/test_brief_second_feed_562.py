"""v5.62 — the Brief could not see the geopolitical feed.

    📰 Recorded events cited (0) — NEWS DATA UNAVAILABLE for this
    asset/window; no narrative was invented to fill it.

...printed for BTC on a day /news held ten events for BTC.

TWO FAULTS IN ONE SENTENCE.

1. `_news_rows` reads `EconomicEvent` and nothing else, so the Brief has
   been structurally blind to the geopolitical arm since that arm was
   built. **A war is not a data release**, which is the sentence this
   whole feed exists because of — reappearing one page over.
2. "UNAVAILABLE" says a feed is BROKEN. "The calendar had nothing in this
   ±24h window" says it answered and was empty. A reader acts differently
   on each, and only one of them is a reason to distrust the page.
"""
from datetime import datetime, timedelta, timezone

import pytest

MARK = "brief562"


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


def _news(db, headline, minutes_ago=20):
    from app.services.geo_news import store

    now = datetime.now(timezone.utc)
    return store(db, [{"headline": headline, "source": "Reuters",
                       "url": f"https://{MARK}.test/{abs(hash(headline))}",
                       "published_at": (now - timedelta(minutes=minutes_ago)).isoformat()}],
                 now=now)


def test_the_brief_facts_now_carry_the_geopolitical_feed(db):
    from app.services.brief import _geo_rows

    _news(db, "Moscow attacked by more than 1,000 Ukrainian drones")
    geo = _geo_rows(db, "BTC")
    assert geo["events"], "the Brief could not see this feed at all before"
    top = geo["events"][0]
    assert top["impact"] == "HIGH"
    assert top["event_type"] == "CONFLICT"
    assert top["freshness"] in ("CURRENT", "RECENT")
    assert top["sources"]


def test_a_geopolitical_event_reaches_the_brief_with_no_direction(db):
    """It may explain a channel. It may not conclude a side."""
    from app.services.brief import _geo_rows

    _news(db, "Moscow attacked by more than 1,000 Ukrainian drones")
    for e in _geo_rows(db, "BTC")["events"]:
        assert e["direction"] == "UNKNOWN"
        assert "carries no direction" in e["authority"]


def test_the_brief_does_not_classify_anything_itself():
    """One pipeline. A second parser here would be a second answer, and
    the two would drift."""
    import ast
    import pathlib

    tree = ast.parse(pathlib.Path("app/services/brief.py").read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            assert node.module != "app.services.geo_news", \
                "brief.py imports the classifier — it must read news_facts"


def test_the_prompt_forbids_calling_an_empty_feed_unavailable():
    """The old instruction — "If the facts contain no news, say the news
    feed is unavailable" — TOLD the model to make this mistake."""
    import pathlib

    src = pathlib.Path("app/services/brief.py").read_text()
    assert "say the news feed is unavailable" not in src
    assert "TWO FEEDS, AND THEIR ABSENCES ARE DIFFERENT FACTS" in src
    assert "A GEOPOLITICAL EVENT CARRIES NO DIRECTION" in src


def test_a_geo_feed_failure_is_a_state_not_a_crash(db, monkeypatch):
    from app.services import news_facts
    from app.services.brief import _geo_rows

    monkeypatch.setattr(news_facts, "for_symbol",
                        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down")))
    geo = _geo_rows(db, "BTC")
    assert geo["events"] == []
    assert "unreadable" in geo["note"]


def test_a_brief_written_before_this_release_still_renders(client, user_client):
    """The geo keys live in the `facts` JSON column. A brief stored
    before v5.62 has none of them, and an older brief must render rather
    than 500 — which is what a bare `.get` on the ORM row did."""
    from datetime import timedelta as td

    from app.database import SessionLocal
    from app.models.trading import Candle, MarketBrief

    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    s = SessionLocal()
    try:
        for i in range(3):
            s.add(Candle(symbol="OIL", tf="1h", ts=now - td(hours=i + 1),
                         open=70.0, high=71.0, low=69.0, close=70.5,
                         volume=1, source="t562"))
        s.add(MarketBrief(symbol="OIL", kind="DAILY", generated_at=now,
                          price=70.5, facts={"symbol": "OIL"},   # no geo keys
                          scenarios={}, news=[], current_scenario="RANGE",
                          narrative="", template_narrative="x"))
        s.commit()
        page = user_client.get("/desk/context?symbol=OIL")
        assert page.status_code == 200
        assert "Recorded events cited" in page.text
    finally:
        s.query(Candle).filter(Candle.source == "t562").delete(
            synchronize_session=False)
        s.query(MarketBrief).filter(MarketBrief.template_narrative == "x").delete(
            synchronize_session=False)
        s.commit()
        s.close()


def test_an_uncovered_asset_is_reported_as_a_gap(db):
    from app.services.brief import _geo_rows

    geo = _geo_rows(db, "USDJPY")
    assert geo["covered"] is False
    assert "dollar and the yen" in geo["note"]
