"""v5.84 — 📰 NEWS PIPELINE TRACE (news-trace-v1): one real headline traced
FETCH → … → VALIDATED; five claims answered separately; NOT VERIFIED names
the step; direction UNKNOWN whatever the words say."""
from datetime import datetime, timedelta, timezone


def test_trace_verifies_the_mechanical_chain_and_never_a_direction(client):
    from app.database import SessionLocal
    from app.models.platform import WebhookLog
    from app.models.trading import GeoEvent
    from app.services import news_trace
    from app.services.geo_news import store

    now = datetime.now(timezone.utc)
    pub = now - timedelta(hours=30)          # HISTORICAL for the desk, still inside the trace window
    db = SessionLocal()
    urls = ["https://nt584.test/reuters", "https://nt584.test/bbc"]
    try:
        # no pull logged for the asset yet? the chain must say so, not guess
        db.query(WebhookLog).filter(WebhookLog.endpoint == "/webhooks/brain/geonews").delete()
        db.commit()
        t = news_trace.trace(db, "ZZNT584", now)
        assert not t["verified"] and t["stopped_at"] == "FETCH" and "NO PULL YET" in t["verdict"]
        db.add(WebhookLog(source="app", endpoint="/webhooks/brain/geonews",
                          payload={"rule": "news-pull-v1", "batch": 2, "stored": 2, "duplicate": 0, "failed": 0}))
        db.commit()
        # nothing stored → stops at STORE; headlines stored but none mapped → stops at ASSET MAP
        t = news_trace.trace(db, "ZZNT584", now)
        assert not t["verified"] and t["stopped_at"] in ("STORE", "ASSET MAP")
        # one real event, two publishers
        out = store(db, [
            {"headline": "Iran strikes Israeli oil facility, Gulf shipping halted NT584", "source": "Reuters",
             "url": urls[0], "published_at": pub.isoformat()},
            {"headline": "Iran strikes Israeli oil facility as Gulf shipping halts NT584", "source": "BBC",
             "url": urls[1], "published_at": (pub + timedelta(minutes=5)).isoformat()},
        ], now=now)
        assert out["stored"] == 2
        row = db.query(GeoEvent).filter(GeoEvent.url == urls[0]).one()
        assert "GOLD" in (row.affected_symbols or []), row.affected_symbols
        t = news_trace.trace(db, "GOLD", now, row=row)
        by = {s["step"]: s for s in t["steps"]}
        assert by["FETCH"]["status"] == "OK" and by["STORE"]["status"] == "OK" and by["DEDUP"]["status"] == "OK"
        assert by["EVENT CLASS"]["status"] == "OK" and "CONFLICT" in by["EVENT CLASS"]["detail"]
        assert by["ASSET MAP"]["status"] == "OK" and by["EVENT IDENTITY"]["status"] == "OK"
        assert by["CORROBORATION"]["status"] == "YES" and "BBC" in by["CORROBORATION"]["detail"]
        assert by["FRESHNESS"]["status"] == "HISTORICAL"
        assert by["DIRECTION"]["status"] == "UNKNOWN" and by["VALIDATED"]["status"] == "NO"
        assert t["verified"] and t["verdict"] == "NEWS PIPELINE: VERIFIED · NEWS DIRECTION: UNKNOWN · DIRECTION VALIDATION: NO · n=0"
        st = dict((n, v) for n, v, _ in t["status"])
        assert st["NEWS PIPELINE"] == "VERIFIED" and st["NEWS RELEVANCE"] == "VERIFIED"
        assert st["NEWS DIRECTION"] == "UNKNOWN" and st["DIRECTION VALIDATION"] == "NO · n=0"
        assert st["CORROBORATION"] == "YES" and st["ASSET EFFECT"] == "UNKNOWN" and st["IMPACT"].endswith("confidence")
        assert "UNDERSTANDING" not in t["verdict"] and t["plain"].startswith("I know what happened (CONFLICT)")
        assert "do not yet have evidence proving the market-direction effect" in t["plain"]
        assert t["claims"] == {"exists": True, "relevant": True, "same_event": True,
                               "corroborated": True, "validated_direction": False}
        # the same headline is NOT relevant to an asset it does not map — five claims are five things
        t2 = news_trace.trace(db, "NVDA", now, row=row)
        if "NVDA" not in (row.affected_symbols or []):
            assert not t2["verified"] and t2["stopped_at"] == "ASSET MAP"
        txt = news_trace.as_text(t)
        assert "NEWS PIPELINE — VERIFIED" in txt and "NEWS DIRECTION — UNKNOWN" in txt and "UNDERSTANDING" not in txt
    finally:
        db.query(GeoEvent).filter(GeoEvent.url.in_(urls)).delete(synchronize_session=False)
        db.commit()
        db.close()


def test_v594_fuel_policy_is_an_energy_event_never_a_direction():
    """Shyam's 2026-09-22 headline: 'Trump says US export ban on diesel fuel
    likely imminent' read OTHER (no market). It is an ENERGY event — the
    class names the candidate event, the asset map is a convention, and
    the direction stays UNKNOWN."""
    from app.services.geo_news import classify
    from app.services.news_facts import market_direction

    c = classify("BREAKING: Trump says US export ban on diesel fuel likely imminent")
    assert c["category"] == "ENERGY" and c["severity"] == "HIGH"
    assert {"GOLD", "SILVER", "OIL"} <= set(c["symbols"]) and "diesel" in c["matched"]
    gold = next(a for a in c["asset_map"] if a["symbol"] == "GOLD")
    assert gold["relevance"] == "CONTEXT"                       # a convention, labelled as one
    assert market_direction("ENERGY", "GOLD")["direction"] == "UNKNOWN"
    assert classify("Global diesel prices would skyrocket and trigger global fuel crises")["category"] == "ENERGY"
    assert classify("Schools reopen after the holiday")["category"] == "OTHER"
