"""v5.81 — the headline feeds are pulled by the app's own sweeper every 15
minutes (INC-0014: the box crontab was wiped and the news died with it).
Same fetchers, same store, one classifier; a WebhookLog row per pull so
every freshness reader sees it; never overlapping; an off switch."""
from datetime import datetime, timedelta, timezone


def test_pull_stores_through_the_one_classifier_and_logs_the_pull(client, monkeypatch):
    from app.database import SessionLocal
    from app.models.platform import WebhookLog
    from app.models.trading import GeoEvent
    from app.services import news_pull

    now = datetime.now(timezone.utc)
    monkeypatch.setattr(news_pull, "geo_fetch_all", lambda: ([
        {"headline": "Missile strike on Saudi oil facility reported NP581", "source": "Reuters",
         "url": "https://np581.test/1", "published_at": (now - timedelta(minutes=9)).isoformat()}], []))
    monkeypatch.setattr(news_pull, "crypto_fetch_all", lambda _now: ([], ["The Block: timeout"]))
    db = SessionLocal()
    try:
        out = news_pull.pull_all(db, now)
        assert out["geo_items"] == 1 and out["failed"] == ["The Block: timeout"] and "fault" not in out
        assert db.query(GeoEvent).filter(GeoEvent.url == "https://np581.test/1").count() == 1
        log = (db.query(WebhookLog).filter_by(source="app", endpoint="/webhooks/brain/geonews")
               .order_by(WebhookLog.id.desc()).first())
        assert log is not None and log.payload["rule"] == "news-pull-v1" and log.payload["geo"] == 1
        # every feed failed → no items, a warning, never a crash
        monkeypatch.setattr(news_pull, "geo_fetch_all", lambda: ([], ["BBC: 503"]))
        out = news_pull.pull_all(db, now)
        assert out["geo_items"] == 0 and len(out["failed"]) == 2 and "fault" not in out
    finally:
        db.query(GeoEvent).filter(GeoEvent.url.contains("np581")).delete(synchronize_session=False)
        db.commit()
        db.close()


def test_cadence_is_fifteen_minutes_and_never_overlaps(monkeypatch):
    from app.services import news_pull

    news_pull._state.update(last_started=None, running=False)
    t = datetime(2026, 9, 22, 12, 0, tzinfo=timezone.utc)
    assert news_pull.maybe_pull(t, run=False) == "started"
    assert news_pull.maybe_pull(t + timedelta(minutes=5), run=False) == "skipped"
    assert news_pull.maybe_pull(t + timedelta(minutes=16), run=False) == "started"
    news_pull._state["running"] = True
    assert news_pull.maybe_pull(t + timedelta(minutes=40), run=False) == "running"
    news_pull._state["running"] = False
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "news_pull_in_app", False, raising=False)
    assert news_pull.maybe_pull(t + timedelta(hours=2), run=False) == "disabled"
    monkeypatch.setattr(get_settings(), "news_pull_in_app", True, raising=False)
