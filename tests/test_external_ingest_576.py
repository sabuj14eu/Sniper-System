"""v5.76 — the KOG door (work order 3): POST /webhooks/brain/external.
A report is stored under the AUTHOR's timestamp, judged fresh against
its own horizon, shown on /external and on the desk, counted by the
alignment only when fresh for the lane; a re-post is a duplicate; a
report without a timestamp or an instrument is skipped and counted.
"""
from datetime import datetime, timedelta, timezone

H = {"X-Brain-Secret": "test-brain-secret"}


def test_the_door_stores_dates_dedupes_and_skips_honestly(client, user_client):
    from app.database import SessionLocal
    from app.services.alignment import evidence_alignment
    from app.services.external import for_symbol

    now = datetime.now(timezone.utc)
    body = {"source": "KOG", "items": [
        {"instrument": "kogtest", "author": "KOG desk", "horizon": "4H",
         "published_at": (now - timedelta(hours=2)).isoformat(),
         "directional_statement": "BEARISH", "title": "Gold 4H: lower highs into 4300",
         "summary": "sell rallies while below 4310", "url": "https://kog.example/gold-4h-576",
         "support": [{"price": 4180, "note": "author's"}], "resistance": [4310]},
        {"instrument": "KOGTEST", "horizon": "4H", "directional_statement": "BULLISH",
         "title": "no timestamp — must be skipped"},
        {"published_at": now.isoformat(), "horizon": "1H", "title": "no instrument — must be skipped"},
    ]}
    assert client.post("/webhooks/brain/external", json=body).status_code == 401
    r = client.post("/webhooks/brain/external", headers=H, json=body)
    assert r.status_code == 200 and r.json() == {"ok": True, "source": "KOG", "stored": 1, "duplicate": 0, "skipped": 2}
    r = client.post("/webhooks/brain/external", headers=H, json=body)
    assert r.json()["stored"] == 0 and r.json()["duplicate"] == 1
    db = SessionLocal()
    try:
        v = for_symbol(db, "KOGTEST", now)["latest"]
        assert v["symbol"] == "KOGTEST" and v["stated_bias"] == "BEARISH" and v["horizon"] == "4H"
        assert v["freshness"]["state"] == "FRESH" and "author=KOG desk" in v["ingest_note"]
        assert {"price": 4310, "kind": "resistance"} in v["levels"]
        assert "EXTERNAL EVIDENCE" in v["ingest_note"]
        # counted for the SESSION lane (4H → session), shown-not-counted for intraday
        by = {s["name"]: s for s in evidence_alignment(db, "KOGTEST", now=now, lane="session")["sources"]}
        assert by["KOG external view"]["counted"] is True and by["KOG external view"]["direction"] == "BEARISH"
        by = {s["name"]: s for s in evidence_alignment(db, "KOGTEST", now=now, lane="intraday")["sources"]}
        assert by["KOG external view"]["counted"] is False and "wrong lane" in by["KOG external view"]["why_not"]
        page = user_client.get("/external?symbol=KOGTEST")
        assert page.status_code == 200 and "lower highs into 4300" in page.text
    finally:
        from app.models.trading import ExternalReport

        db.query(ExternalReport).filter(ExternalReport.symbol == "KOGTEST").delete(synchronize_session=False)
        db.commit()
        db.close()


def test_the_door_never_reaches_an_order():
    import inspect

    from app.routers import webhooks

    src = inspect.getsource(webhooks.brain_external)
    for word in ("order_send", "dispatch", "build_plan", "Trade(", "Signal("):
        assert word not in src, word
