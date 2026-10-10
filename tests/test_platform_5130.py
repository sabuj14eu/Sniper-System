"""v5.130 — the desk's evidence line reads the lab SNAPSHOT; it computes
nothing on the request path (page_timing --profile: 17 of the desk's 29 s).
"""
import time


def test_the_desk_line_comes_from_the_shared_snapshot_and_never_computes(client, monkeypatch):
    from app.database import SessionLocal
    from app.services import evidence_lab as EL
    from app.services.desk import fill_rate_by_distance

    db = SessionLocal()
    try:
        # inline under pytest: the same arithmetic over the same rows the lab section uses
        s = EL.desk_summary(db)
        assert s["state"] in ("MEASURED", "LOW SAMPLE") and s["source"]["from"] == "inline"
        # outside pytest: no snapshot anywhere -> COMPUTING, and fill_rate_by_distance is NOT called
        monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
        EL.LAB.reset()
        from app.models.platform import SystemSetting
        db.query(SystemSetting).filter_by(key=EL.KEY_LAB_SNAPSHOT).delete(synchronize_session=False)
        db.commit()
        calls = {"n": 0}

        import threading
        real_fill = fill_rate_by_distance

        def _never(*a, **k):
            if threading.current_thread().name == "evidence-lab":
                return real_fill(*a, **k)        # the background compute may; the request path may not
            calls["n"] += 1
            raise AssertionError("the desk must not aggregate on the request path")

        monkeypatch.setattr("app.services.desk.fill_rate_by_distance", _never)
        s = EL.desk_summary.__wrapped__(db)
        assert s["state"] == "COMPUTING" and s["n"] == 0 and "off the request path" in s["note"] and calls["n"] == 0
        for t in [x for x in threading.enumerate() if x.name == "evidence-lab"]:
            t.join(timeout=180)
        # a stored snapshot (as the sweeper leaves it) -> the line is read from it, with its age
        EL.LAB.reset()
        monkeypatch.undo()
        rows = fill_rate_by_distance(db)
        monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
        EL.LAB.store(db, {"dist_stats": EL._S.one_shape({"rows": rows}) if isinstance(rows, dict) else EL._S.one_shape(rows),
                          "total_ms": 1}, time.time() - 120)
        s = EL.desk_summary.__wrapped__(db)
        assert s["source"]["from"] == "snapshot" and s["state"] in ("MEASURED", "LOW SAMPLE")
        assert "snapshot 2 min old" in s["note"]
        # a FAULTed lab section is a FAULT line, never a silent zero
        EL.LAB.reset()
        EL.LAB.store(db, {"dist_stats": {"state": "FAULT", "fault": "OperationalError: boom"}, "total_ms": 1}, time.time())
        s = EL.desk_summary.__wrapped__(db)
        assert s["state"] == "FAULT" and "boom" in s["note"]
    finally:
        db.query(SystemSetting).filter_by(key=EL.KEY_LAB_SNAPSHOT).delete(synchronize_session=False)
        db.commit()
        db.close()
        EL.LAB.reset()


def test_the_desk_still_renders_its_evidence_line(user_client):
    page = user_client.get("/desk").text
    assert "fill-rate" in page or "Evidence Lab" in page


def test_an_empty_calendar_says_why(user_client, client):
    from datetime import timedelta

    from app.database import SessionLocal
    from app.models.platform import WebhookLog
    from app.models.trading import EconomicEvent
    from app.models.user import utcnow

    db = SessionLocal()
    try:
        db.query(EconomicEvent).delete(synchronize_session=False)
        db.query(WebhookLog).filter(WebhookLog.endpoint == "/webhooks/brain/news").delete(synchronize_session=False)
        db.commit()
        page = user_client.get("/macro").text
        assert 'data-calendar="NEVER HEARD"' in page and "has never posted" in page
        # the brain posted an hour ago and the week's events are all in the past: the feed is spent, not dead
        db.add(WebhookLog(source="brain", endpoint="/webhooks/brain/news", status_code=200, payload={},
                          created_at=utcnow() - timedelta(hours=1)))
        db.add(EconomicEvent(title="CPI y/y", currency="USD", impact="high",
                             event_time=utcnow() - timedelta(hours=30)))
        db.commit()
        page = user_client.get("/macro").text
        assert 'data-calendar="WEEKLY FEED SPENT"' in page and "Sunday" in page and "30.0h ago" in page
        # the brain has not posted for a day: the pusher is the suspect, said as such
        db.query(WebhookLog).filter(WebhookLog.endpoint == "/webhooks/brain/news").update(
            {"created_at": utcnow() - timedelta(hours=26)}, synchronize_session=False)
        db.commit()
        page = user_client.get("/macro").text
        assert 'data-calendar="PUSHER SILENT"' in page and "bb-push-news.timer" in page
    finally:
        db.query(EconomicEvent).filter(EconomicEvent.title == "CPI y/y").delete(synchronize_session=False)
        db.commit()
        db.close()
