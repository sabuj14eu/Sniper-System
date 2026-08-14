"""v2.9.3 gate audit — measure before changing. The trace and research
lane are pure read-models: production gates and READY logic untouched
(the whole existing suite runs beside this as proof)."""
import time
from datetime import timedelta

H = {"X-Brain-Secret": "test-brain-secret"}


def _seed(client, symbol, base=1200.0):
    end = int(time.time())
    candles, price = [], base
    for i in range(200):
        target = base + (i % 8) * 1.1
        candles.append({"ts": end - (201 - i) * 900, "o": price,
                        "h": max(price, target) + 1.5, "l": min(price, target) - 1.5,
                        "c": target, "v": 400})
        price = target
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": symbol, "tf": "15m", "candles": candles}).status_code == 200


def test_gate_trace_shows_every_gate_not_just_first(client):
    """§1: a rejected market reports its first block AND the state of all
    other gates — e.g. rejected brain signal with fresh data shows
    DATA ✓ NEWS ✓ BRAIN_PLAN ✓ APPROVED ✗(first) LEVELS ✓ …"""
    from app.database import SessionLocal
    from app.models.trading import Signal
    from app.models.user import utcnow
    from app.routers.planner import build_plan

    _seed(client, "TRACEA")
    db = SessionLocal()
    if db.query(Signal).filter_by(signal_id="TRACE-REJ-1").first() is None:
        db.add(Signal(signal_id="TRACE-REJ-1", system="v18", symbol="TRACEA",
                      tf="15m", direction="BUY", entry=1210.0, sl=1200.0,
                      tp1=1230.0, grade="A", status="rejected",
                      reason="council vote below threshold", raw_payload={}))
        db.commit()
    plan = build_plan(db, "TRACEA", utcnow())
    gates = {g["gate"]: g for g in plan["gates"]}
    assert gates["DATA"]["ok"] is True
    assert gates["NEWS"]["ok"] in (True, False)       # depends on calendar
    assert gates["BRAIN_PLAN"]["ok"] is True
    assert gates["APPROVED"]["ok"] is False
    assert "council" in gates["APPROVED"]["detail"]
    assert gates["LEVELS"]["ok"] is True              # evaluated despite reject
    first = [g["gate"] for g in plan["gates"] if g["first_block"]]
    assert first and first[0] in ("NEWS", "APPROVED")
    # No-signal market: BRAIN_PLAN is the first block, later gates n/a.
    _seed(client, "TRACEB")
    plan2 = build_plan(db, "TRACEB", utcnow())
    g2 = {g["gate"]: g for g in plan2["gates"]}
    assert g2["BRAIN_PLAN"]["ok"] is False
    assert "sent nothing" in g2["BRAIN_PLAN"]["detail"]
    db.query(Signal).filter_by(signal_id="TRACE-REJ-1").delete()
    db.commit()
    db.close()


def test_shadow_outcome_same_rules_as_lab(client):
    """§3: the research lane scores a rejected signal's levels with the
    lab's fixed rules — deterministic, PENDING before the horizon."""
    from app.database import SessionLocal
    from app.models.trading import Signal
    from app.models.user import utcnow
    from app.services.gate_audit import shadow_outcome

    db = SessionLocal()
    # Fresh signal -> PENDING (horizon not passed): never guessed early.
    fresh = Signal(signal_id="SHADOW-F-1", system="v18", symbol="TRACEA",
                   tf="15m", direction="BUY", entry=1205.0, sl=1195.0,
                   tp1=1225.0, status="rejected", raw_payload={})
    db.add(fresh)
    db.commit()
    assert shadow_outcome(db, fresh)[0] == "PENDING"

    # Matured signal over crafted candles -> deterministic TP1 at +2R.
    past = utcnow().replace(second=0, microsecond=0) - timedelta(hours=25)
    old = Signal(signal_id="SHADOW-O-1", system="v18", symbol="SHSYM",
                 tf="15m", direction="BUY", entry=100.0, sl=95.0, tp1=110.0,
                 status="rejected", created_at=past, raw_payload={})
    db.add(old)
    db.commit()
    epoch = int(past.timestamp())
    candles = [{"ts": epoch + 900, "o": 101, "h": 102, "l": 99.5, "c": 101, "v": 100},
               {"ts": epoch + 1800, "o": 101, "h": 111, "l": 100.5, "c": 110.5, "v": 100}]
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": "SHSYM", "tf": "15m", "candles": candles}).status_code == 200
    a = shadow_outcome(db, old)
    assert a == ("TP1", 2.0)
    assert shadow_outcome(db, old) == a               # deterministic
    for sid in ("SHADOW-F-1", "SHADOW-O-1"):
        db.query(Signal).filter_by(signal_id=sid).delete()
    db.commit()
    db.close()


def test_funnel_shows_audit_tables(admin_client):
    """§6: the funnel renders the gate statistics + research lane, with
    the production/research separation stated on-page."""
    page = admin_client.get("/funnel")
    assert page.status_code == 200
    for token in ("Gate statistics", "measure before changing",
                  "Hypothetical outcomes per class", "Research lane",
                  "never production", "first production block",
                  "AI Comparison Lab"):
        assert token in page.text


def test_brain_bucket_structured_field_and_legacy_decode():
    """v3.0.2: rejections bucket by the brain's structured rejected_by
    field; historical free text decodes by the bot team's substring map;
    long-form leftovers are council LLM vetoes — the OTHER blob dies."""
    from types import SimpleNamespace

    from app.routers.session_center import brain_bucket

    def ev(reason="", **raw):
        return SimpleNamespace(reason=reason, raw_payload=raw)

    # Structured field wins, gates and agents alike.
    assert brain_bucket(ev(rejected_by="SlotGate")) == "SLOT"
    assert brain_bucket(ev(rejected_by="MarginGate")) == "MARGIN"
    assert brain_bucket(ev(rejected_by="GradeGate")) == "GRADE-GATE"
    assert brain_bucket(ev(rejected_by="CostGate")) == "COST"
    assert brain_bucket(ev(rejected_by="PineTrust")) == "PINE-TRUST"
    assert brain_bucket(ev(rejected_by="AgentError")) == "AGENT-ERROR"
    assert brain_bucket(ev(rejected_by="Scout")) == "COUNCIL:Scout"
    assert brain_bucket(ev(rejected_by="RiskManager")) == "COUNCIL:RiskManager"
    assert brain_bucket(ev(rejected_by="FutureGateX")) == "FUTUREGATEX"

    # Historical rows: substring decode.
    assert brain_bucket(ev("symbol already has an open position")) == "SLOT"
    assert brain_bucket(ev("executor unreachable (fail-closed)")) == "SLOT"
    assert brain_bucket(ev("margin_free 812 below floor")) == "MARGIN"
    assert brain_bucket(ev("grade C below council bar")) == "GRADE-GATE"
    assert brain_bucket(ev("grade not tradable")) == "PINE-TRUST"
    assert brain_bucket(ev("missing entry/sl/tp in alert")) == "PINE-TRUST"
    assert brain_bucket(ev("manage-lane cooldown active")) == "COST"
    assert brain_bucket(ev("llm budget exhausted for ticket")) == "AGENT-ERROR"
    # Long-form LLM explanation -> council veto, never OTHER.
    long_reason = ("The session range is compressed and the Kelly sizing "
                   "suggests the edge is insufficient relative to spread costs "
                   "given current structure.")
    assert brain_bucket(ev(long_reason)) == "COUNCIL-VETO"
    # Short unknown text still falls through honestly.
    assert brain_bucket(ev("??")) == "OTHER"


def test_other_bucket_shows_the_raw_texts_it_could_not_read(admin_client):
    """v3.16: OTHER is a measurement hole. When rejections fall through the
    bucket map, the funnel prints the raw reasons WITH counts so the map is
    extended from evidence — never left as an opaque 'OTHER 67'."""
    from app.database import SessionLocal
    from app.models.trading import DecisionEvent
    from app.models.user import utcnow

    db = SessionLocal()
    db.query(DecisionEvent).filter(DecisionEvent.signal_ref.like("OTHER-%")).delete()
    for i in range(3):
        db.add(DecisionEvent(system="v18", symbol="OTHSYM", tf="15m",
                             direction="BUY", status="rejected",
                             reason="quantum flux misalignment",
                             signal_ref=f"OTHER-{i}", raw_payload={},
                             created_at=utcnow()))
    db.add(DecisionEvent(system="v18", symbol="OTHSYM", tf="15m",
                         direction="BUY", status="rejected", reason="",
                         signal_ref="OTHER-9", raw_payload={},
                         created_at=utcnow()))
    db.commit()

    page = admin_client.get("/funnel")
    assert page.status_code == 200
    assert "the bucket map could not read" in page.text
    assert "3× " in page.text and "quantum flux misalignment" in page.text
    assert "(empty reason field)" in page.text        # blank reasons counted too
    assert "rejected_by" in page.text                 # names the fix

    db.query(DecisionEvent).filter(DecisionEvent.signal_ref.like("OTHER-%")).delete()
    db.commit()
    db.close()
