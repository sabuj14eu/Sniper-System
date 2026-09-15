"""v5.43 — a news state the bots may ASK: CLEAR / BLOCK / UNKNOWN, fail
closed. Empty calendar → UNKNOWN; no logged post → UNKNOWN; a post older
than the maximum age → UNKNOWN even with rows; a HIGH event mapped to
the symbol inside its window → BLOCK (45 min for a major currency, 30
otherwise; released events count too); otherwise CLEAR with the next
event named. Readable with an API key or the brain secret; renders on
/desk/news-state with its provenance. Nothing here gates.
"""
from datetime import timedelta

from tests.test_soak_530 import _key

H = {"X-Brain-Secret": "test-brain-secret"}


def _post(client, events):
    r = client.post("/webhooks/brain/news", headers=H, json={"events": events})
    assert r.status_code == 200, r.text
    return r.json()


def _state(symbol, now=None):
    from app.database import SessionLocal
    from app.services.news_state import news_state

    db = SessionLocal()
    try:
        return news_state(db, symbol, now)
    finally:
        db.close()


def test_empty_and_unlogged_calendars_are_unknown_on_a_private_engine():
    """The shared test DB carries other modules' calendar rows (the planner
    tests need them), so the two absence cases run on their own engine."""
    import os
    from datetime import datetime, timezone

    from sqlalchemy.orm import sessionmaker

    from app.models.trading import EconomicEvent
    from app.services.news_state import news_state
    from tests.test_schema_guard_526 import _fresh_engine

    eng, path = _fresh_engine()
    try:
        db = sessionmaker(bind=eng)()
        s = news_state(db, "GOLD")
        assert s["state"] == "UNKNOWN" and "EMPTY" in s["reason"]
        db.add(EconomicEvent(title="Leftover NS543", impact="high", currency="USD",
                             affected_symbols=["GOLD"],
                             event_time=datetime.now(timezone.utc) + timedelta(minutes=10)))
        db.commit()
        s = news_state(db, "GOLD")                          # rows, but no logged post: the fetch clock is unknown
        assert s["state"] == "UNKNOWN" and "ever been logged" in s["reason"]
        db.close()
    finally:
        eng.dispose()
        os.remove(path)


def test_block_clear_windows_and_dead_feed_on_a_private_engine():
    """HIGH events near now would flip the shared calendar's global risk
    and starve the planner tests, so the window cases run on their own
    engine with the rows and the fetch log written directly."""
    import os
    from datetime import datetime, timezone

    from sqlalchemy.orm import sessionmaker

    from app.models.platform import WebhookLog
    from app.models.trading import EconomicEvent
    from app.services.news_state import FEED_MAX_AGE_H, NEWS_ENDPOINT, news_state

    eng, path = _fresh_engine_news()
    try:
        db = sessionmaker(bind=eng)()
        now = datetime.now(timezone.utc)
        for title, ccy, syms, dt in (("NFP NS543", "USD", ["GOLD", "US100"], 40),
                                     ("RBNZ NS543", "NZD", ["SILVER"], 40),
                                     ("CPI released NS543", "EUR", ["EURUSD"], -20)):
            db.add(EconomicEvent(title=title, impact="high", currency=ccy, affected_symbols=syms,
                                 event_time=now + timedelta(minutes=dt)))
        db.add(WebhookLog(source="brain", endpoint=NEWS_ENDPOINT, payload={"batch": 3, "stored": 3}))
        db.commit()
        gold, silver = news_state(db, "GOLD", now), news_state(db, "SILVER", now)
        eur, btc = news_state(db, "EURUSD", now), news_state(db, "BTC", now)
        assert gold["state"] == "BLOCK" and gold["event"]["window_min"] == 45      # USD: 45 min
        assert silver["state"] == "CLEAR" and silver["next_high"]["title"] == "RBNZ NS543"   # NZD: 30
        assert eur["state"] == "BLOCK" and "released" in eur["reason"]             # post-release
        assert btc["state"] == "CLEAR" and btc["next_high"] is None
        assert gold["expires_at"] > gold["as_of"] and "never a dispatch" in gold["authority"]
        late = news_state(db, "GOLD", now + timedelta(hours=FEED_MAX_AGE_H + 1))
        assert late["state"] == "UNKNOWN" and "dead feed" in late["reason"]
        db.close()
    finally:
        eng.dispose()
        os.remove(path)


def _fresh_engine_news():
    from tests.test_schema_guard_526 import _fresh_engine

    return _fresh_engine()


def test_feed_is_readable_by_key_or_brain_secret_and_the_page_renders(client, user_client):
    r = client.get("/api/v1/news/state?symbols=GOLD,XAUUSD")
    assert r.status_code == 401
    r = client.get("/api/v1/news/state?symbols=GOLD,SILVER", headers=H)
    assert r.status_code == 200
    body = r.json()
    assert [x["symbol"] for x in body["rows"]] == ["GOLD", "SILVER"]
    assert set(body["counts"]) == {"CLEAR", "BLOCK", "UNKNOWN"}
    assert body["rows"][0]["state"] in ("CLEAR", "BLOCK", "UNKNOWN")
    key = _key(user_client)
    r = client.get("/api/v1/news/state", headers={"Authorization": f"Bearer {key}"})
    assert r.status_code == 200 and len(r.json()["rows"]) >= 5            # every default symbol
    from app.database import SessionLocal
    from app.models.platform import WebhookLog
    from app.models.user import utcnow

    _post(client, [{"title": "Minor print NS543", "impact": "low", "currency": "SEK",
                    "affected_symbols": ["NSNONE"], "event_time": (utcnow() + timedelta(days=20)).isoformat()}])
    db = SessionLocal()
    try:                                                   # the fetch clock is written
        assert db.query(WebhookLog).filter_by(endpoint="/webhooks/brain/news").count() >= 1
    finally:
        db.close()
    page = user_client.get("/desk/news-state")
    assert page.status_code == 200
    assert "source → timestamp → freshness" in page.text and "UNKNOWN blocks exactly like BLOCK" in page.text
