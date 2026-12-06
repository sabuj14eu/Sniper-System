"""v5.104 — every Trade Desk lane carries its DECISION CHAIN: COUNTED quoted
from the lane's own gates, NOT COUNTED from the combined context; no gate
added, no threshold moved, an unvalidated input never touches the verdict."""
from datetime import datetime, timedelta, timezone

from app.services.decision_chain import lane_chain


def _lane(decision="SELL", reasons=None, engine="scalp-v1"):
    return {"label": "⚡ Scalp", "c": {"decision": decision, "reasons": reasons or [], "structure": "LH/LL", "tf": "15m",
                                       "lookback": 12, "last_close": 4280.0, "atr": 9.2, "freshness": "LIVE",
                                       "feed_freshness": "LIVE", "feed_age_min": 3, "engine": engine},
            "validity": {"verdict": "UNPROVEN", "checks": [{"ok": True}, {"ok": False}]}}


def test_lane_chain_quotes_the_gates_and_names_the_context():
    view = {"symbol": "GOLD", "bias": "bearish", "news": "LOW", "snapshot": {"freshness": {"bias": {"age_min": 24}}}}
    bhv = {"state": "BREAKOUT", "model": "breakout continuation"}
    ev = {"n": 20, "status": "DEVELOPING", "expectancy": -0.77}
    cc = {"dxy": "BULLISH", "us10y": "UNKNOWN", "oil": "BEARISH", "news": "UNKNOWN", "war": "ACTIVE", "macro": "PENDING", "macro_effect": "UNKNOWN"}
    ch = lane_chain(_lane(), view, bhv, ev, "OPPOSITE", cc)
    c = " | ".join(ch["counted"]); n = " | ".join(ch["not_counted"])
    assert ch["rule"] == "decision-chain-v1" and len(ch["counted"]) == 8 and len(ch["not_counted"]) == 7
    for w in ("candles LIVE · 15m close 4280.0 · ATR 9.2", "structure LH/LL (12-bar) → SELL",
              "behaviour BREAKOUT", "→ STOP row; this lane is a pullback engine (LIMIT), frozen",
              "council bias bearish · 0.4h old, valid ≤ 24h", "calendar news risk LOW (HIGH refuses)",
              "MT5 exposure OPPOSITE — NOT a gate in this lane", "verdict UNPROVEN · lane gate SELL · checks 1/2",
              "evidence scalp-v1 × BREAKOUT cell n=20 DEVELOPING -0.77R"):
        assert w in c, w
    for w in ("DXY BULLISH", "US10Y UNKNOWN", "US02Y not read", "OIL BEARISH", "headline direction UNKNOWN",
              "war / geopolitics ACTIVE", "macro event PENDING → effect UNKNOWN", "validated relationships: NONE"):
        assert w in n, w
    # a WAIT lane quotes its own reasons; missing context reads "not read", never a direction
    ch = lane_chain(_lane("WAIT", ["DATA_STALE", "NEWS_HIGH"]), {"symbol": "GOLD"}, None, None, None, None)
    c = " | ".join(ch["counted"]); n = " | ".join(ch["not_counted"])
    assert "lane gate WAIT · reasons DATA_STALE, NEWS_HIGH" in c and "MT5 exposure not read" in c and "council bias none" in c
    assert "DXY not read" in n and "OIL not read" in n


def test_the_chain_never_changes_the_lane_decision():
    """The context is read AFTER the lane decided: the same lane dict with
    opposite context yields the same decision and verdict lines."""
    lane = _lane()
    a = lane_chain(lane, {"symbol": "GOLD", "bias": "bearish", "news": "LOW"}, {"state": "TRENDING", "model": "pullback / retest"}, {"n": 0},
                   "NONE", {"dxy": "BULLISH", "oil": "BULLISH", "war": "ACTIVE"})
    b = lane_chain(lane, {"symbol": "GOLD", "bias": "bearish", "news": "LOW"}, {"state": "TRENDING", "model": "pullback / retest"}, {"n": 0},
                   "NONE", {"dxy": "BEARISH", "oil": "BEARISH", "war": "NONE"})
    assert a["counted"][1] == b["counted"][1] and a["counted"][6] == b["counted"][6]      # structure line and verdict line identical
    assert lane["c"]["decision"] == "SELL" and lane["validity"]["verdict"] == "UNPROVEN"    # the lane itself untouched


def test_every_desk_lane_renders_its_chain(client, user_client):
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        for i in range(3):
            db.add(Candle(symbol="CHNX", tf="1h", ts=now - timedelta(hours=i + 1),
                          open=100.0, high=101.0, low=99.0, close=100.5, volume=1, source="t5104"))
        db.commit()
    finally:
        db.close()
    r = user_client.get("/desk/evidence?symbol=CHNX")
    assert r.status_code == 200
    for lane in ("⚡ Scalp", "🟩 Intraday", "🕐 Session", "🟪 Swing"):
        assert f"DECISION CHAIN — {lane}" in r.text, lane
    assert r.text.count("NOT COUNTED — context only") == 4 and "validated relationships: NONE" in r.text
    assert "no voting between sources" in r.text
