"""v4.99 — the bot session's worst-first audit, platform side.

#1 one malformed item 500'd the whole bias batch and stalled the feed;
#2 a spread-only post for a NEW symbol stored the string "None" as
   trend and rendered a FRESH bearish zone for 24h (Freshness Law);
#3 every reporter heartbeat wiped trade→signal attribution;
#5 open redirect on login; #6 unauthenticated /metrics.
"""
from app.database import SessionLocal
from app.models.trading import MarketBias

H = {"X-Brain-Secret": "test-brain-secret"}


def _clean(db, *syms):
    db.query(MarketBias).filter(MarketBias.symbol.in_(syms)).delete(
        synchronize_session=False)
    db.commit()


def test_1_one_bad_item_cannot_kill_the_batch(client):
    db = SessionLocal()
    try:
        # synthetic symbols ONLY: a test that deletes rows it did not
        # create breaks whichever suite runs next (test_scanner needs the
        # GOLD/SILVER bias its neighbours create — learned in v4.71, and
        # re-learned here).
        _clean(db, "AUDA", "AUDB")
        r = client.post("/webhooks/brain/bias", headers=H, json=[
            {"symbol": "AUDA", "trend": "bullish", "confidence": "high"},
            {"symbol": "AUDB", "trend": "bearish", "confidence": 71},
            "not-an-object",
        ])
        assert r.status_code == 200, r.text          # no 500, no stall
        body = r.json()
        assert body["updated"] == 2                  # both symbols stored
        why = " ".join(x["why"] for x in body["refused"])
        assert "bad confidence" in why and "not an object" in why
        # the good neighbour survived intact
        assert db.query(MarketBias).filter_by(symbol="AUDB").one().confidence == 71
        # and the bad field did NOT overwrite anything with garbage
        kept = db.query(MarketBias).filter_by(symbol="AUDA").one()
        assert kept.trend == "bullish"
    finally:
        _clean(db, "AUDA", "AUDB")
        db.close()


def test_2_spread_only_post_never_invents_a_fresh_bearish_bias(client):
    """The reproduced violation: new symbol + spread-only push."""
    from app.services.scanner import bias_freshness

    db = SessionLocal()
    try:
        _clean(db, "NEWSYM")
        r = client.post("/webhooks/brain/bias", headers=H, json={
            "symbol": "NEWSYM", "spread": 0.09, "spread_points": 9.0,
            "spread_source": "mt5_tick_sampler",
            "spread_at": "2026-08-31T11:00:00Z"})
        assert r.status_code == 200
        row = db.query(MarketBias).filter_by(symbol="NEWSYM").one()
        assert row.spread == 0.09                    # the spread IS stored
        assert row.trend == "neutral"                # never the string "None"
        assert row.trend != "None"
        # and it is INVALID, not a fresh opinion nobody sent
        valid, stale_h = bias_freshness(row, "NEWSYM")
        assert valid is None and stale_h and stale_h > 24
        # an unknown trend word is refused, not stored
        r = client.post("/webhooks/brain/bias", headers=H,
                        json={"symbol": "NEWSYM", "trend": "sideways-ish"})
        assert "unknown trend" in r.json()["refused"][0]["why"]
        assert db.query(MarketBias).filter_by(symbol="NEWSYM").one().trend == "neutral"
    finally:
        _clean(db, "NEWSYM")
        db.close()


def test_3_heartbeat_sets_attribution_but_never_clears_it():
    import inspect

    from app.routers.api_v1 import trade_report

    src = inspect.getsource(trade_report)
    assert "if sig is not None:" in src
    assert "trade.signal_id = sig.id if sig else None" not in src


def test_5_login_next_only_accepts_local_paths():
    from app.routers.auth import safe_next

    assert safe_next("/dashboard", "/x") == "/dashboard"
    assert safe_next("https://evil.com", "/x") == "/x"
    assert safe_next("//evil.com", "/x") == "/x"
    assert safe_next("/\\evil.com", "/x") == "/x"
    assert safe_next("", "/x") == "/x"
    assert safe_next(None, "/x") == "/x"


def test_6_metrics_requires_a_token_in_production(client, monkeypatch):
    from app.config import get_settings

    s = get_settings()
    # dev: open, nothing local breaks
    assert client.get("/metrics").status_code == 200
    monkeypatch.setattr(s, "metrics_token", "shh", raising=False)
    assert client.get("/metrics").status_code == 401
    assert client.get("/metrics?token=shh").status_code == 200
    assert client.get("/metrics",
                      headers={"Authorization": "Bearer shh"}).status_code == 200
