"""v5.244 — OFFICIAL ACTUALS beside the calendar feed's own (`services/news_official.py`).

WHY. Witnessed on the box 2026-12-02: 202 released calendar events in 14 days, 0 with an actual — the feed
never sends one — while the macro engine held 24 of 33 US indicators with an actual from the official series,
each tied to a calendar row by title and release instant.

Pinned: the feed's `actual` is never replaced; a figure is attached only to the exact release (same title,
same instant), only once released, only from an engine snapshot young enough; anything else is no key at all.
"""
from __future__ import annotations

from datetime import timedelta

import pytest

from app.database import SessionLocal
from app.models.trading import EconomicEvent
from app.models.user import utcnow
from app.services import news_official as no

TAG = "T5244 "


@pytest.fixture(scope="module")
def api(user_client):
    r = user_client.post("/api-access/keys/new", data={"label": "official-5244", "permissions": ""},
                         follow_redirects=False)
    return {"Authorization": f"Bearer {r.text.split('data-new-key>')[1].split('<')[0]}"}


@pytest.fixture()
def world(monkeypatch):
    db = SessionLocal()
    db.query(EconomicEvent).filter(EconomicEvent.title.like(TAG + "%")).delete(synchronize_session=False)
    now = utcnow().replace(microsecond=0)
    past, other, soon = now - timedelta(hours=3), now - timedelta(days=5), now + timedelta(hours=4)
    db.add_all([
        EconomicEvent(title=TAG + "Non-Farm Employment Change", impact="high", currency="USD", affected_symbols=[],
                      expected="65K", previous="50K", actual=None, event_time=past),
        EconomicEvent(title=TAG + "Non-Farm Employment Change", impact="high", currency="USD", affected_symbols=[],
                      expected="70K", previous="65K", actual=None, event_time=other),
        EconomicEvent(title=TAG + "CPI m/m", impact="high", currency="USD", affected_symbols=[],
                      expected="0.3%", previous="0.2%", actual=None, event_time=soon),
        EconomicEvent(title=TAG + "German Ifo", impact="medium", currency="EUR", affected_symbols=[],
                      expected="88", previous="87", actual=None, event_time=past)])
    db.commit()
    snap = {"snap_state": "FRESH", "snap_age_s": 30, "snap_as_of": now.timestamp(), "indicators": [
        {"label": "Non-Farm Payrolls", "title": TAG + "Non-Farm Employment Change", "release_at": past.isoformat(),
         "actual": 165.0, "unit": "K", "actual_source": "FRED:PAYEMS period 2026-10-01", "actual_period": "2026-10-01"},
        {"label": "CPI", "title": TAG + "CPI m/m", "release_at": soon.isoformat(), "actual": 0.35, "unit": "%",
         "actual_source": "FRED:CPIAUCSL"},
        {"label": "PCE", "title": None, "release_at": None, "actual": 0.3, "unit": "%", "actual_source": "FRED:PCEPI"},
        {"label": "ISM Manufacturing", "title": TAG + "ISM", "release_at": past.isoformat(), "actual": None}]}
    from app.services import macro_engine_snapshot as mes

    monkeypatch.setattr(mes.ENGINE, "cached", lambda db, max_age_s=None: snap)
    yield snap, past, other
    db.query(EconomicEvent).filter(EconomicEvent.title.like(TAG + "%")).delete(synchronize_session=False)
    db.commit()
    db.close()


def _mine(user_client, api):
    body = user_client.get("/api/v1/news/calendar?hours_back=240&hours_ahead=72", headers=api).json()
    return body, [e for e in body["events"] if e["title"].startswith(TAG)]


def test_only_the_exact_released_release_gets_the_official_figure_and_the_feeds_actual_stays(user_client, api, world):
    _snap, past, other = world
    body, mine = _mine(user_client, api)
    by = {(e["title"], e["epoch"]): e for e in mine}
    hit = by[(TAG + "Non-Farm Employment Change", int(past.timestamp()))]
    assert hit["actual"] is None                                              # the feed's own, untouched
    assert hit["official_actual"] == {"value": 165.0, "unit": "K", "source": "FRED:PAYEMS period 2026-10-01",
                                      "period": "2026-10-01", "indicator": "Non-Farm Payrolls"}
    # the same title five days earlier is another release: no carry
    assert "official_actual" not in by[(TAG + "Non-Farm Employment Change", int(other.timestamp()))]
    # not released yet, another currency: no key
    assert all("official_actual" not in e for e in mine if e["title"] in (TAG + "CPI m/m", TAG + "German Ifo"))
    off = body["official"]
    assert off["rule"] == "news-official-actual-v1" and off["state"] == "FRESH" and off["indicators"] == 4
    assert "untouched" in off["note"] and "by_release" not in off


def test_an_old_or_missing_engine_gives_no_figure_and_says_why(user_client, api, world, monkeypatch):
    snap, _past, _other = world
    snap["snap_age_s"] = no.MAX_AGE_S + 1
    body, mine = _mine(user_client, api)
    assert body["official"]["state"] == "STALE" and all("official_actual" not in e for e in mine)
    from app.services import macro_engine_snapshot as mes

    monkeypatch.setattr(mes.ENGINE, "cached", lambda db, max_age_s=None: None)
    body, mine = _mine(user_client, api)
    assert body["official"]["state"] == "NO SNAPSHOT" and all("official_actual" not in e for e in mine)

    def boom(db, max_age_s=None):
        raise RuntimeError("down")

    monkeypatch.setattr(mes.ENGINE, "cached", boom)
    body, mine = _mine(user_client, api)
    assert body["official"]["state"] == "FAULT" and len(mine) >= 3            # the calendar still serves
