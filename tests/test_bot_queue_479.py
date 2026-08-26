"""v4.79 — the bot session's build queue, items 1–3.

1. OUTLOOK SOURCE LABEL — an auto-generated thesis must never read as
   Shyam's own view: source_kind AUTO/HUMAN derived from the stored
   source, superseded author kept visible (append-only, newest wins).
2. Adaptive card backoff level — always visible, even when the exact
   cell answered (previously the line rendered only when dims dropped).
3. Rejected-vs-traded — the DECISION LOG comparison for the Friday
   GOLD review, Evidence Law on every cut.
"""
from datetime import timedelta

from app.database import SessionLocal
from app.models.trading import Outlook, Signal, Trade
from app.models.user import utcnow

H = {"X-Brain-Secret": "test-brain-secret"}


def test_outlook_source_kind_and_superseded_author(client, user_client):
    from app.services.outlook import board

    from tests.test_scanner import _post_candles

    # the desk tracks symbols by stored candles — give ETH some
    _post_candles(client, symbol="ETH", n=30, base=2400.0)
    db = SessionLocal()
    try:
        db.query(Outlook).filter_by(symbol="ETH").delete()
        db.commit()
        for src, thesis in (("shyam", "my own weekly view"),
                            ("bot box auto-weekly-v1", "measured auto view")):
            r = client.post("/webhooks/brain/outlook", headers=H, json={
                "symbol": "ETH", "horizon": "weekly", "thesis": thesis,
                "source": src, "valid_hours": 168,
                "scenarios": [{"when": "above", "level": 1.0,
                               "reading": "r"}]})
            assert r.status_code == 200
        b = board(db, "ETH")["weekly"]
        # newest wins the board and is labelled AUTO
        assert b["source_kind"] == "AUTO"
        assert "auto-weekly-v1" in b["source"]
        # the human it superseded stays visible as history
        assert b["superseded"]["source"] == "shyam"
        page = user_client.get("/desk?symbol=ETH").text
        assert "🤖 AUTO —" in page and "supersedes shyam" in page
    finally:
        db.query(Outlook).filter_by(symbol="ETH").delete()
        db.commit()
        db.close()


def test_rejected_vs_traded_counts_and_floor(client):
    from app.services.decision_log import rejected_vs_traded

    db = SessionLocal()
    try:
        t0 = utcnow().replace(year=2026, month=8, day=25)
        s1 = Signal(signal_id="rvt-1", system="v7", symbol="GOLD",
                    direction="BUY", grade="A", status="rejected",
                    reason="GradeGate", created_at=t0,
                    raw_payload={"entry_dist_atr": 0.5, "session": "asia"})
        s2 = Signal(signal_id="rvt-2", system="v7", symbol="GOLD",
                    direction="BUY", grade="B", status="executed",
                    created_at=t0,
                    raw_payload={"entry_dist_atr": 2.5})
        db.add_all([s1, s2])
        db.flush()
        db.add(Trade(user_id=1, signal_id=s2.id, symbol="GOLD",
                     direction="BUY", status="closed", profit=42.0,
                     open_time=t0, session="newyork"))
        db.commit()
        r = rejected_vs_traded(db, "GOLD")
        sm = r["summary"]
        assert sm["candidates"] == 2 and sm["rejected"] == 1
        assert sm["traded"] == 1 and sm["closed"] == 1 and sm["wins"] == 1
        assert sm["net_money"] == 42.0
        # Evidence Law: 1 closed decides nothing, and the table says so
        assert "DECIDES NOTHING" in sm["floor_note"]
        # cuts carry both populations side by side
        grade = {c["value"]: c for c in r["cuts"]["grade"]}
        assert grade["A"]["rejected"] == 1 and grade["B"]["traded"] == 1
        dist = {c["value"]: c for c in r["cuts"]["dist"]}
        assert dist["<=1 ATR"]["rejected"] == 1
        assert dist["2-3 ATR"]["traded"] == 1
        # v7's own words for the gate
        assert ("GradeGate", 1) in r["reject_reasons"]
    finally:
        db.query(Trade).filter(Trade.symbol == "GOLD",
                               Trade.ticket == "").delete(
            synchronize_session=False)
        db.query(Signal).filter(
            Signal.signal_id.in_(["rvt-1", "rvt-2"])).delete(
            synchronize_session=False)
        db.commit()
        db.close()


def test_v7_page_renders_the_comparison(user_client):
    r = user_client.get("/v7")
    assert r.status_code == 200
    assert "rejected vs actually traded" in r.text
    assert "never from P/L feelings" in r.text
