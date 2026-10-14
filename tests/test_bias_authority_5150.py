"""v5.150 — a bias row names who said it and what its number is. The brain's
push_bias has two paths (an EMA stack on bridge candles; the last alert's
trend with the researcher's confidence) and neither is a council opinion;
the platform called both "v18 council push" until the 14 Oct /macro read."""
from app.database import SessionLocal

H = {"X-Brain-Secret": "test-brain-secret"}


def test_bias_rows_name_their_source_and_the_number_s_meaning(client, user_client):
    from app.models.trading import MarketBias
    from app.services.market_facts import bias_authority, bias_fact

    assert "council" not in bias_authority("market_engine") and "EMA20/50/200" in bias_authority("market_engine")
    assert "last Pine alert" in bias_authority(None) and "council" not in bias_authority(None).split(":")[0]
    db = SessionLocal()
    try:
        db.query(MarketBias).filter_by(symbol="BA5150").delete()
        db.commit()
        r = client.post("/webhooks/brain/bias", headers=H, json=[{
            "symbol": "BA5150", "trend": "bearish", "trend_strength": 32.0, "risk_level": "medium",
            "source": "market_engine"}])
        assert r.status_code == 200, r.text
        f = bias_fact(db, "BA5150")
        assert f["trend"] == "bearish" and "council" not in f["source"] and "market_engine" in f["source"]
        page = user_client.get("/macro").text
        assert "BA5150" in page and "strength /100" in page and "market_engine" in page
        assert "Neither is a forecast" in page and "v18 council push" not in page
    finally:
        db.query(MarketBias).filter_by(symbol="BA5150").delete()
        db.commit()
        db.close()
