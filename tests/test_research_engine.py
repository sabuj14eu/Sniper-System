"""v2.1 Brother Automated Research Engine: bounded nightly discovery loop,
honest verdicts, manual holdout preserved, no auto-promotion."""

import time

H = {"X-Brain-Secret": "test-brain-secret"}


def test_research_pass_produces_honest_brief(client, admin_client, monkeypatch):
    from app.database import SessionLocal
    from app.models.trading import Experiment
    from app.services import research_engine

    # Fresh trending dataset so at least one symbol qualifies.
    now = int(time.time())
    candles, price, wave = [], 2000.0, [0, 1, 2, 3, 2, 1]
    for i in range(1600):
        target = 2000 + i * 0.3 + wave[i % 6] * 1.5
        candles.append({"ts": now - (1601 - i) * 900, "o": price,
                        "h": max(price, target) + 0.5, "l": min(price, target) - 0.5,
                        "c": target, "v": 1200})
        price = target
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": "RSCHUSD", "tf": "15m", "candles": candles}).status_code == 200

    monkeypatch.setattr(research_engine, "MAX_SYMBOLS_PER_NIGHT", 1)
    monkeypatch.setattr(research_engine, "FAMILIES", ("sessions",))
    monkeypatch.setattr(research_engine, "_ready_symbols", lambda db: ["RSCHUSD"])

    db = SessionLocal()
    brief = research_engine.run_research(db)
    s = brief.summary
    assert s["variants_tested"] == 7                    # bounded predefined family
    assert s["symbols"] == ["RSCHUSD"]
    assert ("NO NEW ROBUST STRATEGY" in s["verdict"]
            or "RESEARCH CANDIDATE" in s["verdict"])    # honest either way
    # No auto-promotion: any experiment's holdout stays virgin.
    for eid in s["experiments"]:
        exp = db.get(Experiment, eid)
        assert exp.holdout.get("used") is False
    db.close()

    page = admin_client.get("/research-brief")
    assert page.status_code == 200
    for token in ("Research Brief", "expected verdict", "holdout stays manual",
                  "Variants tested", "nothing ever auto-promotes"):
        assert token in page.text


def test_ai_trading_command_thesis_and_flip(admin_client, client):
    """v2.2-core: thesis engine + trend-flip detection. Human decides;
    the platform never reverses/closes/places."""
    from app.database import SessionLocal
    from app.models.trading import MarketBias, MT5Account, Trade

    # RSCHUSD trends UP (seeded above). A SELL position there = trend flip.
    db = SessionLocal()
    if db.query(MarketBias).filter_by(symbol="RSCHUSD").first() is None:
        db.add(MarketBias(symbol="RSCHUSD", trend="bullish", confidence=80))
    acc = db.query(MT5Account).filter_by(login="52834417").first()
    db.add(Trade(user_id=acc.user_id, account_id=acc.id, ticket="T-FLIP-1",
                 symbol="RSCHUSD", direction="SELL", lots=0.1, entry_price=2400.0,
                 sl=2450.0, tp=2300.0, status="open", profit=-12.5))
    acc_id = acc.id
    db.commit()
    db.close()

    page = admin_client.get(f"/ai-trading?account={acc_id}")
    assert page.status_code == 200
    for token in ("AI Trading Command", "Best setups", "Open trades",
                  "TREND FLIP", "KEEP / CLOSE / MODIFY", "never reverses",
                  "HUMAN DECISION", "WAIT is the correct decision"):
        assert token in page.text
