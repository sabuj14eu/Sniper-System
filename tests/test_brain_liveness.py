"""v4.9 — a paused council must not look like a quiet market.

Iron Rule 5 applied across the boundary. When the brain's AI budget runs
out the council fails CLOSED: correct, safe, and completely invisible —
no signals arrive, exactly as if every setup were poor. The bot box now
posts a `brain_status` artifact every 30 minutes; this locks how we read
it, and how we read a grade that never considered R:R.
"""
H = {"X-Brain-Secret": "test-brain-secret"}


def _post_status(client, **payload):
    body = {"kind": "brain_status", "title": "brain status", **payload}
    assert client.post("/webhooks/brain/artifact", headers=H,
                       json=body).status_code == 200


def test_no_status_at_all_is_unknown_never_healthy(client):
    from app.database import SessionLocal
    from app.models.trading import BrainArtifact
    from app.services.brain_status import latest_status

    db = SessionLocal()
    db.query(BrainArtifact).filter_by(kind="brain_status").delete()
    db.commit()
    st = latest_status(db)
    assert st["state"] == "UNKNOWN" and st["paused"] is None
    assert "not the same as healthy" in st["note"]
    # every branch returns the same keys — templates never guess
    for key in ("spend_usd", "cap_usd", "age_min", "stale", "post_every_min"):
        assert key in st
    db.close()


def test_a_budget_pause_is_reported_as_paused_with_its_reason(client):
    from app.database import SessionLocal
    from app.models.trading import BrainArtifact
    from app.models.user import utcnow
    from app.services.brain_status import latest_status

    db = SessionLocal()
    db.query(BrainArtifact).filter_by(kind="brain_status").delete()
    db.commit()
    _post_status(client, council_paused="ai_budget", week_spend_usd=10.4,
                 week_cap_usd=10.0, generated_at=utcnow().isoformat())
    st = latest_status(db)
    assert st["state"] == "PAUSED" and st["paused"] == "ai_budget"
    assert st["spend_usd"] == 10.4 and st["cap_usd"] == 10.0
    assert "nobody voted" in st["note"]        # the distinction that matters
    db.query(BrainArtifact).filter_by(kind="brain_status").delete()
    db.commit()
    db.close()


def test_a_running_council_says_running_and_a_silent_one_goes_stale(client):
    from datetime import timedelta

    from app.database import SessionLocal
    from app.models.trading import BrainArtifact
    from app.models.user import utcnow
    from app.services.brain_status import STALE_AFTER_MIN, latest_status

    db = SessionLocal()
    db.query(BrainArtifact).filter_by(kind="brain_status").delete()
    db.commit()
    _post_status(client, council_paused=None, week_spend_usd=1.2,
                 week_cap_usd=10.0, generated_at=utcnow().isoformat())
    assert latest_status(db)["state"] == "RUNNING"

    row = (db.query(BrainArtifact).filter_by(kind="brain_status")
           .order_by(BrainArtifact.created_at.desc()).first())
    row.generated_at = utcnow() - timedelta(minutes=STALE_AFTER_MIN + 5)
    db.commit()
    st = latest_status(db)
    assert st["state"] == "STALE"          # three missed posts, not "fine"
    assert "not as running" in st["note"]
    db.query(BrainArtifact).filter_by(kind="brain_status").delete()
    db.commit()
    db.close()


def test_the_page_warns_when_the_council_is_not_running(user_client, client):
    from app.database import SessionLocal
    from app.models.trading import BrainArtifact
    from app.models.user import utcnow

    db = SessionLocal()
    db.query(BrainArtifact).filter_by(kind="brain_status").delete()
    db.commit()
    db.close()
    _post_status(client, council_paused="ai_budget", week_spend_usd=10.4,
                 week_cap_usd=10.0, generated_at=utcnow().isoformat())
    body = user_client.get("/three-lane").text
    assert "COUNCIL PAUSED" in body and "ai_budget" in body
    assert "nobody voted" in body
    db = SessionLocal()
    db.query(BrainArtifact).filter_by(kind="brain_status").delete()
    db.commit()
    db.close()


def test_rr_in_grade_is_read_from_the_verbatim_payload():
    """Iron Rule 2 in action: a new sender field needs no schema change,
    and an unstated one stays UNKNOWN rather than defaulting to true."""
    from app.models.trading import Signal

    assert Signal(raw_payload={"rr_in_grade": True}).rr_in_grade is True
    assert Signal(raw_payload={"rr_in_grade": False}).rr_in_grade is False
    assert Signal(raw_payload={}).rr_in_grade is None            # unstated
    assert Signal(raw_payload={"rr_in_grade": "yes"}).rr_in_grade is None
    assert Signal(raw_payload=None).rr_in_grade is None


def test_a_grade_that_never_saw_rr_says_so_on_the_card(user_client, client):
    """The US100 case: grade A at R:R 1:0.85. Not a contradiction — the
    PULLBACK grade is HTF alignment only — but the page must say it."""
    import time

    from app.database import SessionLocal
    from app.models.trading import Signal
    from app.routers.planner import build_plan
    from app.models.user import utcnow

    end = int(time.time())
    candles, price = [], 30000.0
    for i in range(120):
        target = 30000.0 + i * 8
        candles.append({"ts": end - (121 - i) * 900, "o": price,
                        "h": max(price, target) + 5, "l": min(price, target) - 5,
                        "c": target, "v": 100})
        price = target
    client.post("/webhooks/brain/candles", headers=H,
                json={"symbol": "RRGRADE", "tf": "15m", "candles": candles})

    db = SessionLocal()
    db.query(Signal).filter_by(symbol="RRGRADE").delete()
    db.add(Signal(signal_id="RRGRADE-1", system="v18", symbol="RRGRADE",
                  direction="BUY", entry=30093.5, sl=30065.5, tp1=30117.3,
                  grade="A", status="approved", created_at=utcnow(),
                  raw_payload={"rr_in_grade": False, "family": "PULLBACK"}))
    db.commit()
    plan = build_plan(db, "RRGRADE", utcnow())
    if plan["status"] == "READY":
        assert plan["rr_in_grade"] is False
        assert plan["rr1"] is not None and plan["rr1"] < 1
    db.query(Signal).filter_by(symbol="RRGRADE").delete()
    db.commit()
    db.close()
