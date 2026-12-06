"""v5.75 — EVIDENCE ALIGNMENT (build order 1) and the three words (build order 2).

A read model, not a vote: UNKNOWN never counts and is never dropped;
ALIGNED needs two counted sources that agree; MIXED names both sides;
KOG counts only when fresh FOR THE LANE; the module cannot reach the
planner, the decision snapshot or execution; the desk renders the card
and the news card is titled NEWS DIRECTION.
"""
from datetime import datetime, timedelta, timezone

H = {"X-Brain-Secret": "test-brain-secret"}


def test_the_rule_is_a_count_of_agreement_never_a_vote():
    from app.services.alignment import ALIGNED, BEARISH, BULLISH, MIXED, UNKNOWN, combine, source

    s_plan = source("validated plan", "plan", BEARISH, True, "VALID")
    s_bias = source("measured bias", "bias", BEARISH, True, "LIVE 0.3h")
    s_kog = source("KOG external view", "external", BULLISH, True, "FRESH")
    s_news = source("news direction (validated)", "news", UNKNOWN, False, "NOT VALIDATED")
    s_macro = source("macro pressure", "macro", BULLISH, False, "counts_for_alignment=false")
    r = combine([s_plan, s_bias, s_news, s_macro])
    assert r["state"] == ALIGNED and r["direction"] == BEARISH
    assert r["agree"] == ["validated plan", "measured bias"]
    assert "news direction (validated)" in r["not_counted"] and "macro pressure" in r["not_counted"]
    r = combine([s_plan, s_bias, s_kog])
    assert r["state"] == MIXED and r["bullish"] == ["KOG external view"] and r["bearish"] == ["validated plan", "measured bias"]
    assert "named, not resolved" in r["reason"]
    r = combine([s_plan, s_news, s_macro])
    assert r["state"] == UNKNOWN and "two are needed" in r["reason"]
    assert source("x", "k", "BULLISH", False, "s")["counted"] is False        # a flag never counts UNKNOWN
    assert source("x", "k", "UNKNOWN", True, "s")["counted"] is False


def test_alignment_reads_the_plan_and_the_measured_bias_and_names_disagreement(client):
    from app.database import SessionLocal
    from app.models.trading import MarketBias
    from app.models.user import utcnow
    from app.services.alignment import ALIGNED, BEARISH, MIXED, evidence_alignment

    now = utcnow()
    r = client.post("/webhooks/brain/signal", headers=H, json={
        "signal_id": "AL-1", "system": "v18", "symbol": "ALGNX", "direction": "SELL",
        "entry": 100.0, "sl": 101.0, "tp1": 97.0, "status": "approved", "fired_at": now.isoformat()})
    assert r.status_code == 200
    db = SessionLocal()
    try:
        row = db.query(MarketBias).filter_by(symbol="ALGNX").first() or MarketBias(symbol="ALGNX")
        row.trend, row.updated_at, row.source = "bearish", now, "council"
        db.add(row)
        db.commit()
        a = evidence_alignment(db, "ALGNX", now=now)
        by = {s["name"]: s for s in a["sources"]}
        assert a["state"] == ALIGNED and a["direction"] == BEARISH
        assert by["validated plan"]["counted"] and by["measured bias"]["counted"]
        assert a["words"] == {"measured_bias": BEARISH, "news_direction": "UNKNOWN", "current_plan": "SELL VALID"}
        assert by["news direction (validated)"]["counted"] is False        # shown, not dropped
        assert "KOG external view" not in by, "v5.110: KOG retired from the card by explicit decision"
        assert by["macro pressure (v7 news-evidence-v1)"]["state"] == "ABSENT"
        # a newer approved BUY against the bearish measured bias → MIXED, both named
        r = client.post("/webhooks/brain/signal", headers=H, json={
            "signal_id": "AL-2", "system": "v18", "symbol": "ALGNX", "direction": "BUY",
            "entry": 100.0, "sl": 99.0, "tp1": 103.0, "status": "approved",
            "fired_at": (now + timedelta(minutes=1)).isoformat()})
        assert r.status_code == 200
        a = evidence_alignment(db, "ALGNX", now=now + timedelta(minutes=2))
        assert a["state"] == MIXED and a["bullish"] == ["validated plan"] and a["bearish"] == ["measured bias"]
        # the plan EXPIRES on the planner's own rule → one counted source → UNKNOWN
        a = evidence_alignment(db, "ALGNX", now=now + timedelta(hours=13))
        by = {s["name"]: s for s in a["sources"]}
        assert by["validated plan"]["counted"] is False and "EXPIRED" in by["validated plan"]["why_not"]
    finally:
        db.close()


def test_v7_news_evidence_row_counts_only_when_it_says_so_and_is_fresh(client):
    from app.database import SessionLocal
    from app.models.user import utcnow
    from app.services.alignment import evidence_alignment

    now = utcnow()
    ne = {"engine": "news-evidence-v1", "as_of": now.isoformat(), "symbol": "ALGNM", "pressure_key": "ALGNM",
          "category": "MACRO_CALENDAR", "gate": {"state": "CLEAR", "mode": "observe"},
          "macro": {"event": "CPI", "event_class": "INFLATION", "surprise": "HOT", "stance": "HAWKISH",
                    "symbol_pressure": "BEARISH"}, "direction": "BEARISH", "counts_for_alignment": True}
    for sid, payload in (("AL-M1", {**ne, "counts_for_alignment": False, "direction": "UNKNOWN"}),
                         ("AL-M2", ne)):
        r = client.post("/webhooks/brain/decision", headers=H, json={
            "kind": "v7_decision", "signal_id": sid, "system": "v7", "symbol": "ALGNM",
            "direction": "SELL", "status": "rejected", "reason": "fixture", "news_evidence": payload})
        assert r.status_code == 200
    db = SessionLocal()
    try:
        by = {s["name"]: s for s in evidence_alignment(db, "ALGNM", now=now)["sources"]}
        m = by["macro pressure (v7 news-evidence-v1)"]
        assert m["direction"] == "BEARISH" and m["counted"] is True and "gate mode observe" in m["state"]
        by = {s["name"]: s for s in evidence_alignment(db, "ALGNM", now=now + timedelta(hours=13))["sources"]}
        assert by["macro pressure (v7 news-evidence-v1)"]["counted"] is False
    finally:
        db.close()


def test_kog_is_retired_from_the_alignment_by_decision():
    """v5.110 — Shyam, 2026-10-03: an unclear external opinion source is not
    evidence. The source is gone from the card; the service no longer reads
    the external table at all (the lane map stays for the record)."""
    import inspect

    from app.services import alignment
    from app.services.alignment import HORIZON_LANE

    assert HORIZON_LANE["WEEKLY"] == "swing" and HORIZON_LANE["15M"] == "scalp" and HORIZON_LANE["4H"] == "session"
    src = inspect.getsource(alignment.evidence_alignment)
    assert "for_symbol" not in src and "KOG external view" not in src.replace("(retired) KOG external view", "")


def test_alignment_never_reaches_the_planner_or_execution_and_vice_versa():
    import inspect

    from app.routers import planner
    from app.services import alignment, decision_snapshot

    src = inspect.getsource(alignment)
    imports = [l for l in src.splitlines() if l.strip().startswith(("from ", "import "))]
    for forbidden in ("build_plan", "decision_snapshot", "mgmt", "heartbeat", "order_send", "dispatch"):
        assert not any(forbidden in l for l in imports), forbidden
        assert f"{forbidden}(" not in src, forbidden                    # never called either
    for mod in (planner, decision_snapshot):                          # the reverse edge, by import
        lines = [l for l in inspect.getsource(mod).splitlines() if l.strip().startswith(("from ", "import "))]
        assert not any("services.alignment" in l or "import alignment" in l for l in lines), mod.__name__


def test_the_desk_renders_the_card_and_the_news_card_is_titled_news_direction(client, user_client):
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()                                   # a symbol is tracked once it has candles
    try:
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        for i in range(3):
            db.add(Candle(symbol="ALGNX", tf="1h", ts=now - timedelta(hours=i + 1),
                          open=100.0, high=101.0, low=99.0, close=100.5, volume=1, source="t575"))
        db.commit()
    finally:
        db.close()
    r = user_client.get("/desk/context?symbol=ALGNX")
    assert r.status_code == 200
    assert "EVIDENCE ALIGNMENT" in r.text and "📰 NEWS DIRECTION" in r.text
    assert "MEASURED BIAS" in r.text and "CURRENT PLAN" in r.text
    assert "🧭 CURRENT BIAS</span>" not in r.text
