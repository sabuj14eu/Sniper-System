"""v5.236 — two small things found while looking for the 504s of 1 Dec 2026.

1. `GET /api/v1/news/calendar`: the stored economic calendar, one row an event with the feed's own forecast /
   previous / actual — for the Terminal's event marks on the chart (Shyam: "make news like tradingview").
   Laws: null stays null (UNKNOWN, never zero); a calendar that is EMPTY or STALE says so, and an empty list is
   then not "no news" (Freshness Law); the route writes nothing and needs a key.
2. An API key's `last_used_at` is written at most once every five minutes. Every API call used to UPDATE and
   COMMIT the key's row; a reader that polls with one key turned each of its reads into a write.
"""
from datetime import timedelta

import pytest

from app import deps
from app.database import SessionLocal
from app.models.platform import ApiKey
from app.models.trading import EconomicEvent
from app.models.user import utcnow

TAG = "T5236 "


@pytest.fixture(scope="module")
def api(user_client):
    r = user_client.post("/api-access/keys/new", data={"label": "calendar-5236", "permissions": ""}, follow_redirects=False)
    return {"Authorization": f"Bearer {r.text.split('data-new-key>')[1].split('<')[0]}"}


@pytest.fixture()
def events():
    db = SessionLocal()
    db.query(EconomicEvent).filter(EconomicEvent.title.like(TAG + "%")).delete(synchronize_session=False)
    now = utcnow()
    rows = [EconomicEvent(title=TAG + "JOLTs Job Openings", impact="high", currency="USD", affected_symbols=["GOLD"],
                          expected="7.45M", previous="7.523M", actual=None, event_time=now + timedelta(hours=2)),
            EconomicEvent(title=TAG + "ISM Manufacturing PMI", impact="high", currency="USD", affected_symbols=[],
                          expected="55", previous="55.5", actual="54.1", event_time=now - timedelta(hours=1)),
            EconomicEvent(title=TAG + "far away", impact="low", currency="EUR", affected_symbols=[],
                          event_time=now + timedelta(days=30))]
    db.add_all(rows)
    db.commit()
    yield
    db.query(EconomicEvent).filter(EconomicEvent.title.like(TAG + "%")).delete(synchronize_session=False)
    db.commit()
    db.close()


def test_the_calendar_gives_each_event_with_the_feeds_own_three_numbers(user_client, api, events):
    r = user_client.get("/api/v1/news/calendar?hours_back=24&hours_ahead=72", headers=api)
    assert r.status_code == 200
    body = r.json()
    mine = {e["title"]: e for e in body["events"] if e["title"].startswith(TAG)}
    assert set(mine) == {TAG + "JOLTs Job Openings", TAG + "ISM Manufacturing PMI"}          # the far one is outside the span
    jolts, ism = mine[TAG + "JOLTs Job Openings"], mine[TAG + "ISM Manufacturing PMI"]
    assert (jolts["forecast"], jolts["previous"], jolts["actual"], jolts["released"]) == ("7.45M", "7.523M", None, False)
    assert (ism["actual"], ism["released"]) == ("54.1", True) and ism["minutes_to"] < 0 < jolts["minutes_to"]
    assert jolts["epoch"] > ism["epoch"] and jolts["affected_symbols"] == ["GOLD"]
    assert body["rule"] == "news-calendar-v1" and body["calendar"]["state"] in ("FRESH", "STALE", "UNKNOWN", "EMPTY")
    assert "UNKNOWN" in body["note"] and "direction" in body["note"]
    times = [e["epoch"] for e in body["events"]]
    assert times == sorted(times)


def test_the_calendar_filters_by_impact_needs_a_key_and_writes_nothing(user_client, api, events):
    low = user_client.get("/api/v1/news/calendar?impact=low", headers=api).json()
    assert not [e for e in low["events"] if e["title"].startswith(TAG)]
    assert user_client.get("/api/v1/news/calendar", headers={"Authorization": "Bearer bb_nope"}).status_code == 401
    db = SessionLocal()
    before = db.query(EconomicEvent).count()
    user_client.get("/api/v1/news/calendar", headers=api)
    assert db.query(EconomicEvent).count() == before
    db.close()


def test_a_key_is_not_rewritten_on_every_request(user_client, api):
    def stamp():
        db = SessionLocal()
        try:
            return db.query(ApiKey).filter_by(label="calendar-5236").one().last_used_at
        finally:
            db.close()

    assert user_client.get("/api/v1/me", headers=api).status_code == 200
    first = stamp()
    assert first is not None                                           # the first use is recorded
    for _ in range(3):
        assert user_client.get("/api/v1/me", headers=api).status_code == 200
    assert stamp() == first                                            # three more reads, no write
    db = SessionLocal()                                                # an old stamp is refreshed on the next use
    k = db.query(ApiKey).filter_by(label="calendar-5236").one()
    k.last_used_at = utcnow() - timedelta(seconds=deps.LAST_USED_EVERY_S + 5)
    db.commit()
    db.close()
    assert user_client.get("/api/v1/me", headers=api).status_code == 200
    assert (utcnow() - stamp().replace(tzinfo=utcnow().tzinfo)).total_seconds() < 60
