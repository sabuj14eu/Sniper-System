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


def test_freshness_law_stale_bias_and_unknown_news(client):
    """STALE DATA MUST NEVER BECOME A VALID POSITIVE SIGNAL:
    16-day-old bias is INVALID (not 81% bullish); empty calendar is
    UNKNOWN (never LOW); UNKNOWN fails news<=X scan conditions."""
    from datetime import timedelta

    from app.database import SessionLocal
    from app.models.trading import EconomicEvent, MarketBias
    from app.models.user import utcnow
    from app.routers.workspace import news_risk
    from app.services.scanner import _check, build_snapshot

    db = SessionLocal()
    bias = db.query(MarketBias).filter_by(symbol="RSCHUSD").first()
    bias.updated_at = utcnow() - timedelta(days=16)
    db.commit()

    snap = build_snapshot(db, "RSCHUSD", "15m")
    assert snap["trend"] is None and snap["score"] is None   # stale -> unused
    assert snap["bias_stale_h"] and snap["bias_stale_h"] > 300

    # News: empty calendar -> UNKNOWN, and UNKNOWN fails a "news <= LOW" gate.
    if db.query(EconomicEvent).count() == 0:
        level, _ = news_risk(db)
        assert level == "UNKNOWN"
    ok, _ = _check({"field": "news", "value": "LOW"}, {"news": "UNKNOWN"})
    assert ok is False
    db.close()


def test_session_command_center(admin_client, client):
    """Hard data -> analysis -> phrasing: levels computed from candles only,
    stale markets get no scenarios, empty calendar shows NEWS UNKNOWN."""
    import time

    now = int(time.time())
    candles, price, wave = [], 500.0, [0, 1, 2, 3, 2, 1]
    for i in range(200):
        target = 500 + i * 0.2 + wave[i % 6]
        candles.append({"ts": now - (201 - i) * 900, "o": price,
                        "h": max(price, target) + 0.5, "l": min(price, target) - 0.5,
                        "c": target, "v": 1200})
        price = target
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": "USTEC", "tf": "15m", "candles": candles}).status_code == 200

    page = admin_client.get("/session")
    assert page.status_code == 200
    for token in ("Session Command Center", "never invents", "TRADEABILITY",
                  "Event clock", "Why this score?", "WHERE TO LOOK",
                  "US100", "Market brief"):
        assert token in page.text
    # Fresh US100 gets computed scenarios; the phrases contain real levels.
    assert "BULL" in page.text and "Holding above" in page.text
    # Empty calendar in standalone runs -> honest UNKNOWN banner.
    from app.database import SessionLocal
    from app.models.trading import EconomicEvent

    db = SessionLocal()
    n_events = db.query(EconomicEvent).count()
    db.close()
    if n_events == 0:
        assert "NEWS UNKNOWN" in page.text


def test_news_feed_restored_without_restart(client):
    """Audit Test 3: fresh events arriving flip UNKNOWN -> KNOWN live —
    freshness is DB-driven, never cached in the process."""
    from datetime import timedelta

    from app.database import SessionLocal
    from app.models.user import utcnow
    from app.routers.workspace import news_risk

    db = SessionLocal()
    before, _ = news_risk(db)
    r = client.post("/webhooks/brain/news", headers=H, json={"events": [{
        "title": "CPI", "impact": "high",
        "event_time": (utcnow() + timedelta(hours=3)).isoformat(),
        "affected_symbols": ["GOLD", "US100"]}]})
    assert r.status_code == 200
    after, ev = news_risk(db)
    assert after in ("LOW", "ELEVATED", "HIGH") and after != "UNKNOWN"
    db.close()


def test_scenario_reproducibility(client):
    """Audit Test 8: same stored candles -> identical scenario numbers.
    The writing layer phrases; it has no authority over the levels."""
    from app.database import SessionLocal
    from app.routers.session_center import build_session_view

    db = SessionLocal()
    a = build_session_view(db, "US100")
    b = build_session_view(db, "US100")
    assert a["levels"] == b["levels"]
    if a["scenarios"]:
        assert a["scenarios"] == b["scenarios"]  # deterministic, no RNG, no AI numbers
    db.close()


def test_exchange_clock_dst_and_preopen():
    """Audit Tests 5+6: DST-correct opens via zoneinfo, PRE-OPEN state."""
    from datetime import datetime, timezone as tz

    from app.services.exchange_clock import market_state

    # NY cash open 09:30 local = 13:30 UTC in August (EDT), 14:30 UTC in January (EST).
    summer = datetime(2026, 8, 12, 13, 45, tzinfo=tz.utc)
    winter = datetime(2026, 1, 14, 13, 45, tzinfo=tz.utc)
    ny = ("NEW YORK", "America/New_York", (9, 30), (16, 0))
    assert market_state(*ny, summer)["state"] in ("ACTIVE", "OPEN")
    w = market_state(*ny, winter)
    assert w["state"] == "PRE-OPEN" and 40 <= w["next_open_min"] <= 50  # 14:30 UTC open
    assert "no active-session claim" in w["why"]
    # Weekend -> CLOSED, honest reason.
    sat = datetime(2026, 8, 8, 14, 0, tzinfo=tz.utc)
    assert market_state(*ny, sat)["state"] == "CLOSED"


def test_session_analysis_and_funnel_pages(admin_client):
    page = admin_client.get("/session-analysis")
    assert page.status_code == 200
    for token in ("Session Analysis", "DST-correct", "closed-trade edge", "LONDON"):
        assert token in page.text

    page = admin_client.get("/funnel")
    assert page.status_code == 200
    for token in ("Decision Funnel", "Live planner gates", "reason code",
                  "why no signal"):
        assert token in page.text
    # Every market resolves to a deterministic code.
    import re
    codes = ("READY", "DATA_STALE", "NEWS_HIGH", "BIAS_CONFLICT", "BRAIN_REJECTED",
             "PLAN_EXPIRED", "NO_CONFIRMED_PLAN", "NO_SETUP", "OTHER")
    assert any(c in page.text for c in codes)
