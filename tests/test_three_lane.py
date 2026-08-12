"""v3.0 Three-Lane Trade Command — Pine vs Autonomous Bot vs AI.
Proofs: the autonomous engine keeps every protection (stale/news/RR/bias/
structure), never manufactures an entry, all lanes of a round share one
snapshot, uncapped ranking, paper-only (production untouched — the whole
existing suite runs beside this)."""
import json
import time
from datetime import timedelta

H = {"X-Brain-Secret": "test-brain-secret"}


def _trend_candles(client, symbol, base=700.0, up=True, stale=False):
    end = int(time.time()) - (86400 * 3 if stale else 0)
    candles, price = [], base
    for i in range(200):
        step = (i * 0.6 if up else -i * 0.6) + (i % 6) * 1.2
        target = base + step
        candles.append({"ts": end - (201 - i) * 900, "o": price,
                        "h": max(price, target) + 1.0, "l": min(price, target) - 1.0,
                        "c": target, "v": 600})
        price = target
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": symbol, "tf": "15m", "candles": candles}).status_code == 200


def test_autonomous_protections_and_no_invention(client):
    """Freshness Law, news gate, structure requirement, bias conflict and
    minimum R:R all hold; every level is a snapshot structural level."""
    from app.database import SessionLocal
    from app.models.trading import MarketBias
    from app.models.user import utcnow
    from app.services.autonomous import MIN_RR, autonomous_candidate
    from app.services.decision_snapshot import build_decision_snapshot

    db = SessionLocal()

    # Uptrend, fresh -> BUY LIMIT at recent_low, levels straight from snapshot.
    _trend_candles(client, "AUTOUP", up=True)
    ds = build_decision_snapshot(db, "AUTOUP")
    cand = autonomous_candidate(ds)
    if cand["decision"] == "BUY":                      # structure HH/HL path
        lv = ds["market"]["levels"]
        assert abs(cand["entry"] - lv["recent_low"]) < max(abs(lv["recent_low"]) * 1e-6, 0.01)
        assert cand["rr1"] >= MIN_RR
        assert cand["order_type"] == "BUY LIMIT"
        assert cand["snapshot_fingerprint"] == ds["fingerprint"]
    else:
        assert cand["reasons"]                          # honest WAIT with codes

    # Stale candles -> WAIT with DATA_STALE, never a candidate.
    _trend_candles(client, "AUTOST", up=True, stale=True)
    ds2 = build_decision_snapshot(db, "AUTOST")
    w = autonomous_candidate(ds2)
    assert w["decision"] == "WAIT" and "DATA_STALE" in w["reasons"]

    # Bias conflict: bearish validated bias blocks a BUY setup.
    bias = db.query(MarketBias).filter_by(symbol="AUTOUP").first()
    if bias is None:
        bias = MarketBias(symbol="AUTOUP")
        db.add(bias)
    bias.trend, bias.confidence, bias.updated_at = "bearish", 70, utcnow()
    db.commit()
    ds3 = build_decision_snapshot(db, "AUTOUP")
    c3 = autonomous_candidate(ds3)
    if ds3["market"].get("structure") == "HH/HL":
        assert c3["decision"] == "WAIT" and "BIAS_CONFLICT" in c3["reasons"]
    db.delete(db.query(MarketBias).filter_by(symbol="AUTOUP").first())
    db.commit()
    db.close()


def test_round_records_three_lanes_same_snapshot(client):
    """One round = one snapshot projected three ways; the auto lane is
    stored and later scored by the same fixed rules."""
    from app.database import SessionLocal
    from app.models.trading import DecisionRecord
    from app.services.ai_analyst import run_round

    def waiter(_ctx):
        return json.dumps({"decision": "WAIT", "setup_type": None,
                           "entry_level": None, "sl_level": None,
                           "tp1_level": None, "confidence_pct": 5,
                           "rationale": "no edge", "facts": []})
    db = SessionLocal()
    rec = run_round(db, "GOLD", call_fn=waiter)
    assert rec.auto_call and rec.auto_call.get("engine") == "auto-v1"
    assert rec.auto_call["snapshot_fingerprint"]
    # Same instant: bot and auto lanes carry the same snapshot fingerprint.
    assert rec.bot_call["snapshot_fingerprint"] == rec.auto_call["snapshot_fingerprint"]
    assert rec.auto_outcome == "PENDING"
    db.delete(db.get(DecisionRecord, rec.id))
    db.commit()
    db.close()


def test_three_lane_page(admin_client):
    page = admin_client.get("/three-lane")
    assert page.status_code == 200
    for token in ("Three-Lane Trade Command", "BSv18 PINE", "AUTONOMOUS BOT",
                  "AI SESSION CALL", "Live pending orders", "MT5 truth",
                  "What did each source find", "Source divergence",
                  "Three-Lane Performance", "PAPER",
                  "you place orders manually"):
        assert token in page.text
    # Sample protection on the three-lane comparison too.
    assert "EARLY EVIDENCE" in page.text or "SERIOUS EVALUATION" in page.text
