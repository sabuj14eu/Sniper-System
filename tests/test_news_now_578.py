"""v5.78 — CURRENT NEWS STATE is a different question from VALIDATED NEWS
DIRECTION, and the two never share a word. What is happening is read
from collected evidence now; whether it predicts anything stays NOT
PROVEN until the out-of-sample floor. The hit check gains entries
touched, TP2 and session cuts, with the population stated.
"""
from datetime import datetime, timedelta, timezone

from tests.test_bias_card_560 import _news, db  # noqa: F401  (fixture + helper)


def test_current_state_is_known_while_direction_stays_not_proven(db):
    from app.services.news_now import current_news_state

    now = datetime.now(timezone.utc)
    _news(db, "Iran issues Code 100 alert as US strike on Houthis looms; Saudi oil sites attacked",
          source="Reuters", minutes_ago=18, now=now)
    _news(db, "Iran issues Code 100 alert as US strike on Houthis looms; Saudi oil sites attacked",
          source="BBC", minutes_ago=12, now=now)
    s = current_news_state(db, "GOLD", now)
    assert s["fault"] == ""
    assert s["geo"] == "ACTIVE" and s["state"].endswith("IMPACT")
    assert "GOLD" in s["affected"] and "RISK" in s["transmission"]
    assert s["freshness_min"] is not None and s["freshness_min"] <= 20
    assert s["corroborated"] in ("YES", "NO")
    assert s["directional_validation"] == "NOT PROVEN" and s["validated_n"] == 0
    assert s["line"].startswith("NEWS STATE:") and "DIRECTIONAL VALIDATION: NOT PROVEN" in s["line"]
    assert "BUY" not in s["line"] and "SELL" not in s["line"]


def test_alignment_carries_both_layers_and_the_desk_shows_the_line(db, user_client):
    from app.models.trading import Candle
    from app.services.alignment import evidence_alignment

    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    _news(db, "Central bank raises rates in surprise move; markets reprice", source="Reuters", minutes_ago=30, now=now)
    for i in range(3):
        db.add(Candle(symbol="NEWSNOW", tf="1h", ts=now - timedelta(hours=i + 1),
                      open=100.0, high=101.0, low=99.0, close=100.5, volume=1, source="t578"))
    db.commit()
    a = evidence_alignment(db, "NEWSNOW", now=now)
    assert a["current"]["news"]["line"].startswith("NEWS STATE:")
    assert "kog" not in a["current"] and a["current"]["cot"] is None, "v5.110: no KOG layer; no COT contract for a test symbol"
    page = user_client.get("/desk/context?symbol=NEWSNOW").text
    assert "NEWS STATE:" in page and "current evidence" in page and "not proven, never not known" in page
    db.query(Candle).filter(Candle.source == "t578").delete(synchronize_session=False)
    db.commit()


def test_hit_check_counts_touches_tp2_and_sessions_with_the_population_stated(client):
    from app.database import SessionLocal
    from app.models.trading import Candle
    from scripts.signal_hit_check import as_text, run

    H = {"X-Brain-Secret": "test-brain-secret"}
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    t0 = (now - timedelta(hours=6)).replace(minute=(now.minute // 15) * 15)
    r = client.post("/webhooks/brain/signal", headers=H, json={
        "signal_id": "HT2-1", "system": "v18", "symbol": "HTTP2", "direction": "BUY", "entry": 100.0,
        "sl": 99.0, "tp1": 101.0, "tp2": 102.0, "status": "approved", "fired_at": t0.isoformat()})
    assert r.status_code == 200
    db = SessionLocal()
    try:
        for i, (lo, hi) in enumerate([(99.9, 100.4), (100.2, 101.2), (100.8, 102.3)], start=1):
            db.add(Candle(symbol="HTTP2", tf="15m", ts=t0 + timedelta(minutes=15 * i),
                          open=lo, high=hi, low=lo, close=hi, source="t578"))
        db.commit()
        rep = run(db, now=now + timedelta(minutes=1), days=1)
        row = next(x for x in rep["rows"] if x["signal_id"] == "HT2-1")
        assert row["entry_touched"] is True and row["candle_outcome"] == "TP1" and row["tp2_hit"] is True
        assert row["session"] in ("ASIA", "LONDON", "NEW YORK", "WEEKEND")
        t = rep["totals"]
        assert t["printed"] >= 1 and t["tp2"] >= 1 and t["entry_touched"] >= 1
        # v5.258 (hit-replay-v2) — the population now names the finest feed that is there and which clock starts it
        assert "1m, else 5m, else 15m" in rep["population"] and "heard" in rep["population"] and "London 07–13" in rep["population"]
        text = as_text(rep)
        assert "TOTALS — printed levels" in text and "POPULATION —" in text and "TP2" in text
        assert any(k in rep["cells"]["ALL"] for k in ("LONDON", "NEW YORK", "ASIA"))
    finally:
        db.close()


def test_a_quiet_live_feed_reads_quiet_and_dashes_never_unknown(db):
    """v5.79 — SILVER on 22 Sep read UNKNOWN for corroboration and persistence
    with zero current events on a live feed. Nothing to corroborate is "—";
    UNKNOWN is reserved for a feed that cannot say. MACRO says WHY when the
    calendar reading is UNKNOWN (the post's age), because the fact pack's
    "calendar LIVE" uses a different clock."""
    from app.services.news_now import current_news_state

    s = current_news_state(db, "QUIETSYM")
    if s["feed_state"] not in ("DEAD", "UNKNOWN", "EMPTY"):
        assert s["corroborated"] in ("—", "YES", "NO") and s["persistence"] in ("—", "ONE-OFF", "ONGOING")
    assert s["macro"].startswith(("ACTIVE", "QUIET", "UNKNOWN ("))
