"""signals — 47 dated in the future, 24,161 with a fire time after their own receipt, 1 stop on the wrong side, 8
with a blank symbol or direction (the box, 3 Dec 2026).

The mirror is append-only: no payload is refused or altered. What changes is how a row is READ:
`services/signal_integrity.flags` names what is wrong with a row at read time (nothing is stored), and a fire
time AHEAD of the platform clock no longer makes an old plan young — STALE PLAN ≠ ready (Freshness Law). The
rule is `market_facts.signal_fact`'s own (v5.124), now shared.
"""
from datetime import timedelta

from app.database import SessionLocal
from app.models.trading import Signal
from app.models.user import utcnow

H = {"X-Brain-Secret": "test-brain-secret"}


def _sig(db, sid, symbol, created_h_ago, fired_in_h, system="v18", status="approved", **kw):
    db.query(Signal).filter(Signal.symbol == symbol).delete()
    now = utcnow()
    s = Signal(signal_id=sid, system=system, symbol=symbol, tf="M15", direction=kw.pop("direction", "BUY"),
               entry=kw.pop("entry", 100.0), sl=kw.pop("sl", 99.0), tp1=103.0, status=status, raw_payload={},
               created_at=now - timedelta(hours=created_h_ago),
               fired_at=None if fired_in_h is None else now + timedelta(hours=fired_in_h))
    db.add(s)
    db.commit()
    return s


def test_flags_are_derived_at_read_time_and_name_each_fault():
    from app.services.signal_integrity import flags

    now = utcnow()

    def s(**kw):
        base = dict(signal_id="X", system="v18", symbol="GOLD", direction="BUY", entry=100.0, sl=99.0,
                    created_at=now - timedelta(hours=1), fired_at=now - timedelta(hours=1, minutes=1))
        base.update(kw)
        return Signal(**base)

    assert flags(s(), now) == []
    assert flags(s(fired_at=now + timedelta(hours=2)), now) == ["FUTURE_DATED", "SENDER_CLOCK_SKEW"]
    assert flags(s(fired_at=now - timedelta(minutes=30)), now) == ["SENDER_CLOCK_SKEW"]       # fired after it was heard
    assert flags(s(fired_at=now - timedelta(minutes=57)), now) == []                          # inside 5 minutes
    assert flags(s(sl=100.5), now) == ["STOP_WRONG_SIDE"]
    assert flags(s(direction="SELL", sl=99.0), now) == ["STOP_WRONG_SIDE"]
    assert flags(s(symbol=""), now) == ["BLANK_SYMBOL"]
    assert flags(s(direction=""), now) == ["BLANK_DIRECTION"]
    assert flags(s(sl=None, fired_at=None), now) == []                                        # absent is not wrong


def test_a_fire_time_from_the_future_does_not_keep_an_old_brain_plan_live(client):
    from app.services import brain_view

    db = SessionLocal()
    try:
        _sig(db, "FLAG-FUT-1", "FLAGGOLD", created_h_ago=30, fired_in_h=2)          # heard 30 h ago, "fires" in 2 h
        plan = brain_view._plan(db, "FLAGGOLD")
        assert plan["state"] == "STALE" and plan["age_h"] >= 29.9
        assert plan["clock_ahead_h"] == 2.0 and "FUTURE_DATED" in plan["integrity_flags"]
        _sig(db, "FLAG-FUT-2", "FLAGGOLD", created_h_ago=30, fired_in_h=2, system="NQ-EA")
        other = brain_view._other_plans(db, "FLAGGOLD")["rows"][0]
        assert other["state"] == "STALE" and other["age_h"] >= 29.9
        _sig(db, "FLAG-OK-1", "FLAGGOLD", created_h_ago=1, fired_in_h=-1.02)        # a normal row is untouched
        ok = brain_view._plan(db, "FLAGGOLD")
        assert ok["state"] == "LIVE" and ok["clock_ahead_h"] is None and ok["integrity_flags"] == []
    finally:
        db.query(Signal).filter(Signal.symbol == "FLAGGOLD").delete()
        db.commit()
        db.close()


def test_a_fire_time_from_the_future_does_not_make_an_expired_plan_valid_evidence(client):
    from app.services.alignment import evidence_alignment

    db = SessionLocal()
    try:
        _sig(db, "FLAG-FUT-3", "FLAGSILV", created_h_ago=30, fired_in_h=2)
        out = evidence_alignment(db, "FLAGSILV")
        plan = next(s for s in out["sources"] if s.get("name") == "validated plan" or s.get("label") == "validated plan")
        assert "EXPIRED" in str(plan) and "VALID ·" not in str(plan)
    finally:
        db.query(Signal).filter(Signal.symbol == "FLAGSILV").delete()
        db.commit()
        db.close()


def test_the_read_api_carries_the_flags_and_the_payload_is_stored_as_sent(client, user_client):
    body = {"signal_id": "FLAG-API-1", "system": "v18", "symbol": "FLAGAPI", "direction": "BUY", "entry": 100.0,
            "sl": 101.0, "tp1": 103.0, "status": "approved", "fired_at": (utcnow() + timedelta(hours=3)).isoformat()}
    assert client.post("/webhooks/brain/signal", headers=H, json=body).status_code == 200      # never refused
    key = user_client.post("/api-access/keys/new", data={"label": "flags", "permissions": "read"},
                           follow_redirects=False).text.split("data-new-key>")[1].split("<")[0]
    rows = user_client.get("/api/v1/signals?limit=200", headers={"Authorization": f"Bearer {key}"}).json()
    row = next(r for r in rows if r["signal_id"] == "FLAG-API-1")
    assert row["integrity_flags"] == ["FUTURE_DATED", "SENDER_CLOCK_SKEW", "STOP_WRONG_SIDE"]
    assert row["sl"] == 101.0                                                                   # as sent
    db = SessionLocal()
    try:
        s = db.query(Signal).filter_by(signal_id="FLAG-API-1").one()
        assert s.raw_payload["sl"] == 101.0 and s.raw_payload["fired_at"] == body["fired_at"]
        from app.models.trading import DecisionEvent, SignalEvent

        db.query(SignalEvent).filter_by(signal_id=s.id).delete()
        db.query(DecisionEvent).filter_by(signal_ref="FLAG-API-1").delete()
        db.query(Signal).filter_by(id=s.id).delete()
        db.commit()
    finally:
        db.close()
