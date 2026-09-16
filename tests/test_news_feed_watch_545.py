"""v5.45 — the calendar the bots ASK is watched, because its silence now
costs them: v7's NEWS01 gate blocks every entry when this platform
answers UNKNOWN, which happens past 180 min without a calendar post.
GREEN under 90 min, AMBER after one missed hourly post, RED at the cost
with a HIGH incident that says what it costs, UNKNOWN before any post.
"""
from datetime import datetime, timedelta, timezone

H = {"X-Brain-Secret": "test-brain-secret"}


def test_watch_goes_red_with_the_cost_named_and_green_again_on_the_next_post(client):
    from app.database import SessionLocal
    from app.models.platform import Incident, WebhookLog
    from app.services.engineering import check_news_feed_age, run_checks
    from app.services.news_state import NEWS_ENDPOINT

    db = SessionLocal()
    try:
        # newest by id, dated four hours back: the feed stopped posting
        db.add(WebhookLog(source="brain", endpoint=NEWS_ENDPOINT, payload={"batch": 1, "stored": 1},
                          created_at=datetime.now(timezone.utc) - timedelta(hours=4)))
        db.commit()
        status, detail, specs = check_news_feed_age(db)
        assert status == "RED" and "EVERY v7 entry is blocked" in detail
        assert specs[0]["title"] == "calendar dead — every v7 entry blocks as News UNKNOWN"
        assert "not inferred" in specs[0]["evidence"]
        run_checks(db, only="news_feed_age")
        inc = (db.query(Incident).filter_by(check_name="news_feed_age")
               .order_by(Incident.id.desc()).first())
        assert inc is not None and inc.severity == "HIGH" and inc.status == "OPEN"
    finally:
        db.close()
    # the brain posts again (a harmless LOW event far away) → GREEN, incident resolves
    r = client.post("/webhooks/brain/news", headers=H, json={"events": [
        {"title": "Minor print NW545", "impact": "low", "currency": "SEK", "affected_symbols": ["NWNONE"],
         "event_time": (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()}]})
    assert r.status_code == 200
    db = SessionLocal()
    try:
        status, detail, _ = check_news_feed_age(db)
        assert status == "GREEN" and "v7 asks this feed" in detail
        run_checks(db, only="news_feed_age")
        inc = (db.query(Incident).filter_by(check_name="news_feed_age")
               .order_by(Incident.id.desc()).first())
        assert inc.status == "RESOLVED"
    finally:
        db.close()


def test_amber_after_one_missed_hour_and_unknown_before_any_post():
    import os

    from sqlalchemy.orm import sessionmaker

    from app.models.platform import WebhookLog
    from app.services.engineering import check_news_feed_age
    from app.services.news_state import NEWS_ENDPOINT
    from tests.test_schema_guard_526 import _fresh_engine

    eng, path = _fresh_engine()
    try:
        db = sessionmaker(bind=eng)()
        status, detail, specs = check_news_feed_age(db)
        assert status == "UNKNOWN" and "blocked as News UNKNOWN" in detail and specs == []
        db.add(WebhookLog(source="brain", endpoint=NEWS_ENDPOINT, payload={},
                          created_at=datetime.now(timezone.utc) - timedelta(minutes=100)))
        db.commit()
        status, detail, _ = check_news_feed_age(db)
        assert status == "AMBER" and "one hourly post missed" in detail
        db.close()
    finally:
        eng.dispose()
        os.remove(path)


def test_the_soak_freshness_dimension_reads_the_new_watcher(client):
    from app.database import SessionLocal
    from app.services.engineering import run_checks
    from app.services.soak import dim_freshness, soak_window

    db = SessionLocal()
    try:
        run_checks(db, only="news_feed_age")
        d = dim_freshness(db, soak_window(db))
        assert "news_feed_age" in d["detail"]
    finally:
        db.close()
