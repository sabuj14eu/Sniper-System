"""v5.131 — the calendar clock is the FETCH, never the post. A pusher that
re-posts a cached feed after a 429 names feed_fetched_at; the receipt keeps
it and calendar_facts ages the calendar from it.
"""
from datetime import timedelta

from tests.test_routes_5115 import H


def _post(client, body):
    r = client.post("/webhooks/brain/news", headers=H, json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_a_cached_repost_is_aged_from_its_fetch_not_its_post(client):
    from app.database import SessionLocal
    from app.models.user import utcnow
    from app.services.news_state import calendar_facts

    now = utcnow()
    ev = {"title": "CPI m/m 5131", "event_time": (now + timedelta(hours=5)).isoformat(),
          "impact": "high", "currency": "USD"}
    db = SessionLocal()
    try:
        # a plain post: the clock is the post
        _post(client, {"events": [ev]})
        cal = calendar_facts(db, utcnow())
        assert cal["age_min"] <= 1 and cal["fetched_at"] is None
        # a cached re-post fetched 4 h ago: the clock is the fetch -> past the 180-min limit, UNKNOWN by law
        fetched = (now - timedelta(hours=4)).isoformat()
        reply = _post(client, {"events": [ev], "feed_fetched_at": fetched, "feed_source": "cache"})
        assert reply["feed_fetched_at"] == fetched
        cal = calendar_facts(db, utcnow())
        assert 235 <= cal["age_min"] <= 245 and cal["fetched_at"] is not None
        from app.services.engineering import check_news_feed_age
        word, text, items = check_news_feed_age(db)
        assert word == "RED" and "last posted 24" in text
        # a cached re-post fetched 30 min ago keeps the gate open, honestly aged
        _post(client, {"events": [ev], "feed_fetched_at": (now - timedelta(minutes=30)).isoformat(), "feed_source": "cache"})
        cal = calendar_facts(db, utcnow())
        assert 29 <= cal["age_min"] <= 32
        assert check_news_feed_age(db)[0] == "GREEN"
        # a stamp in the future cannot make the calendar younger than its post
        _post(client, {"events": [ev], "feed_fetched_at": (now + timedelta(hours=2)).isoformat()})
        assert calendar_facts(db, utcnow())["age_min"] <= 1
        # garbage in the key is ignored, never a crash
        _post(client, {"events": [ev], "feed_fetched_at": "not-a-time"})
        assert calendar_facts(db, utcnow())["age_min"] <= 1
    finally:
        db.close()
