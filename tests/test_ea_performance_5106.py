"""v5.106 — the NQ-EA journal lands on the existing signal mirror and the
performance read model folds it, kind by kind, without inventing an
outcome and without ranking anything under the Evidence Law floor."""
from __future__ import annotations

import pytest

from app.models.trading import Signal, SignalEvent

H = {"X-Brain-Secret": "test-brain-secret"}


def _ev(client, sid, event, plan_status, status, outcome="", kind="QML", tf="5", symbol="XAUUSD",
        mode="demo", **extra):
    payload = {
        "signal_id": sid, "system": "NQ-EA", "ea_version": "1.5.0", "symbol": symbol, "tf": tf,
        "direction": "BUY", "entry": 4150.0, "sl": 4145.0, "tp1": 4155.0, "tp2": 4160.0, "rr": 1.0,
        "grade": kind, "status": status, "outcome": outcome, "fired_at": 1788220800, "ts": 1788220860,
        "event": event, "plan_kind": kind, "plan_status": plan_status, "plan_tf_sec": 300 if tf == "5" else 900,
        "level": 4148.0, "level2": 4160.0, "risk": 5.0, "account_mode": mode, "magic": 180915,
        "regime5": "BULLISH", "ctx15": "NEUTRAL", "risk_pct": 0.5,
    }
    payload.update(extra)
    r = client.post("/webhooks/brain/signal", headers=H, json=payload)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture(scope="module")
def api(user_client):
    r = user_client.post("/api-access/keys/new", data={"label": "ea-perf", "permissions": ""},
                         follow_redirects=False)
    return {"Authorization": f"Bearer {r.text.split('data-new-key>')[1].split('<')[0]}"}


def test_journal_events_fold_into_one_row_per_plan_with_a_timeline(client):
    # one QML plan: armed -> placed -> filled -> tp1
    _ev(client, "NQ:XAUUSD:NQ-Q1", "armed", "WAITING FOR FILL", "pending")
    _ev(client, "NQ:XAUUSD:NQ-Q1", "placed", "WAITING FOR FILL", "pending", ticket=123, lot=0.1)
    _ev(client, "NQ:XAUUSD:NQ-Q1", "filled", "FILLED - RUNNING", "executed", outcome="open")
    _ev(client, "NQ:XAUUSD:NQ-Q1", "tp1", "reached TP1", "closed", outcome="win")
    from app.database import SessionLocal

    with SessionLocal() as db:
        sig = db.query(Signal).filter_by(signal_id="NQ:XAUUSD:NQ-Q1").one()
        assert sig.system == "NQ-EA" and sig.symbol == "GOLD" and sig.tf == "5m"
        assert sig.status == "closed" and sig.outcome == "win"
        assert sig.raw_payload["event"] == "tp1" and sig.raw_payload["plan_kind"] == "QML"
        stages = [e.stage for e in db.query(SignalEvent).filter_by(signal_id=sig.id).all()]
        assert "alert_received" in stages and stages.count("status_change") >= 2, stages
        # never a Telegram fan-out: the EA never says "approved"
        assert "telegram_sent" not in stages


def test_performance_matrix_counts_by_kind_and_labels_the_evidence(client, api):
    _ev(client, "NQ:XAUUSD:NQ-Q2", "armed", "WAITING FOR FILL", "pending")
    _ev(client, "NQ:XAUUSD:NQ-Q2", "placed", "WAITING FOR FILL", "pending", ticket=124, lot=0.1)
    _ev(client, "NQ:XAUUSD:NQ-Q2", "filled", "FILLED - RUNNING", "executed", outcome="open")
    _ev(client, "NQ:XAUUSD:NQ-Q2", "sl", "hit SL", "closed", outcome="loss")
    _ev(client, "NQ:XAUUSD:NQ-P1", "armed", "WAITING FOR FILL", "pending", kind="PULLBACK")
    _ev(client, "NQ:XAUUSD:NQ-P1", "expired", "expired unfilled", "cancelled", kind="PULLBACK")
    _ev(client, "NQ:XAUUSD:NQ-R1", "armed", "WAITING FOR FILL", "pending", kind="RADAR", radar_score=8)
    _ev(client, "NQ:XAUUSD:NQ-R1", "placed", "WAITING FOR FILL", "pending", kind="RADAR", ticket=125, lot=0.1)
    _ev(client, "NQ:XAUUSD:NQ-R1", "filled", "FILLED - RUNNING", "executed", outcome="open", kind="RADAR")
    _ev(client, "NQ:XAUUSD:NQ-R1", "false_break", "FALSE BREAK", "closed", outcome="loss", kind="RADAR")
    _ev(client, "NQ:XAGUSD:NQ-K1", "armed", "WAITING FOR FILL", "pending", kind="QML", tf="15", symbol="XAGUSD")
    _ev(client, "NQ:XAGUSD:NQ-K1", "filled", "FILLED - RUNNING", "executed", outcome="open", kind="QML", tf="15", symbol="XAGUSD")

    r = client.get("/api/v1/ea/performance?days=30", headers=api)
    assert r.status_code == 200, r.text
    m = r.json()
    assert m["system"] == "NQ-EA" and m["plans"] >= 5
    q = m["kinds"]["QML"]
    assert q["armed"] >= 2 and q["placed"] >= 2 and q["filled"] >= 2 and q["win"] >= 1 and q["loss"] >= 1
    assert q["evidence"] == "n<20 = luck"
    assert q["win_rate"] is not None and 0 <= q["win_rate"] <= 100
    pb = m["kinds"]["PULLBACK"]
    assert pb["armed"] >= 1 and pb["no_fill"] >= 1 and pb["filled"] == 0 and pb["win_rate"] is None
    rd = m["kinds"]["RADAR"]
    assert rd["false_break"] >= 1 and rd["loss"] >= 1
    sw = m["kinds"]["SWING QML"]
    assert sw["running"] >= 1 and sw["filled"] >= 1 and sw["closed"] == 0, sw
    assert "SILVER" in m["symbols"] and "GOLD" in m["symbols"] or "XAUUSD" in m["symbols"]
    assert m["account_modes"]["demo"]["armed"] >= 5
    assert any("never re-derived" in n for n in m["notes"])
    # the read key is enough (read-only), and a filter by symbol narrows it
    r2 = client.get("/api/v1/ea/performance?days=30&symbol=XAGUSD", headers=api)
    assert r2.status_code == 200 and "RADAR" not in r2.json()["kinds"]


def test_the_matrix_needs_a_key(client):
    assert client.get("/api/v1/ea/performance").status_code in (401, 403)


def test_kind_of_and_evidence_label_unit():
    from app.services.ea_performance import evidence_label, kind_of

    assert kind_of({"plan_kind": "QML", "tf": "15"}) == "SWING QML"
    assert kind_of({"plan_kind": "PULLBACK", "tf": "15"}) == "SWING PB"
    assert kind_of({"plan_kind": "PULLBACK", "tf": "5"}) == "PULLBACK"
    assert kind_of({"grade": "RADAR"}) == "RADAR"
    assert kind_of({}) == "UNKNOWN"
    assert evidence_label(5) == "n<20 = luck" and evidence_label(50) == "n<100 = early" and evidence_label(100) == "n>=100"
