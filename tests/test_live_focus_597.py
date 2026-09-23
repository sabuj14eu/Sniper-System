"""v5.97 — the trade page renders GOLD, SILVER and US100 always, one more
asset on request (?focus=SYM) or all (?focus=all); the board above still
counts every tracked asset; the evidence read is cached on the newest
evaluated observation id (exact, never a clock); the page prints how long
each stage took."""
from datetime import datetime, timezone

from app.services import market_behaviour as mb
from app.services.structural_panel import PANEL_CORE


def test_core_panels_only_by_default_and_focus_adds_one(user_client):
    r = user_client.get("/live")
    assert r.status_code == 200
    for s in PANEL_CORE:
        assert f'id="panel-{s}"' in r.text
    assert 'id="panel-US30"' not in r.text and 'id="panel-EURUSD"' not in r.text
    assert 'name="focus"' in r.text and '<option value="US30"' in r.text and "built in" in r.text
    assert "LIVE OPPORTUNITIES:" in r.text            # the board is not narrowed
    r = user_client.get("/live?focus=us30")
    assert r.status_code == 200 and 'id="panel-US30"' in r.text and 'id="panel-EURUSD"' not in r.text
    assert '<option value="US30" selected' in r.text
    r = user_client.get("/live?focus=all")
    assert r.status_code == 200
    for s in ("US30", "EURUSD", "USDJPY", "BTC", "ETH", "NVDA"):
        assert f'id="panel-{s}"' in r.text
    r = user_client.get("/live?focus=NOPE")
    assert r.status_code == 200 and 'id="panel-NOPE"' not in r.text and 'id="panel-GOLD"' in r.text


def test_evidence_cache_invalidates_on_a_new_evaluated_row(client):
    from app.database import SessionLocal
    from app.models.trading import LaneObservation

    db = SessionLocal()
    sym = "EVCACHE597"
    try:
        e0 = mb.evidence(db, sym, "RANGE")
        assert e0["n"] == 0 and e0 is mb.evidence(db, sym, "RANGE")       # same population → same object
        now = datetime.now(timezone.utc)
        row = LaneObservation(symbol=sym, engine="auto-v1", tf="15m", lookback=40, bar_ts=now,
                              decision="BUY", entry=100.0, sl=95.0, tp1=110.0, bias="bullish",
                              outcome="TP1", outcome_r=1.0, evaluated_at=now,
                              context={"behaviour": "RANGE"})
        db.add(row); db.commit()
        try:
            e1 = mb.evidence(db, sym, "RANGE")
            assert e1["n"] == 1 and e1["expectancy"] == 1.0
            assert e1["by_alignment"]["WITH-BIAS"]["n"] == 1
            assert mb.evidence(db, sym, "BREAKOUT")["n"] == 0            # another behaviour is another key
        finally:
            db.delete(row); db.commit()
        assert mb.evidence(db, sym, "RANGE")["n"] == 0                   # the population shrank → re-read
    finally:
        db.close()
