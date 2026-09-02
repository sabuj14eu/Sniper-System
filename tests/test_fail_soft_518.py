"""v5.18 — a decision the council never saw is named as one.

The brain's mirror now carries fail_soft / fail_soft_reason /
fail_soft_count on every decision row (append-only). Before this, a
trade approved on Pine trust because the council API was DOWN looked
identical on every page to one the council had waved through.
"""
H = {"X-Brain-Secret": "test-brain-secret"}


def _post(client, sid, **extra):
    body = {"signal_id": sid, "system": "BSv18", "symbol": "ZFS", "tf": "15m",
            "direction": "BUY", "entry": 100.0, "sl": 99.0, "tp1": 102.0,
            "grade": "A", "status": "approved",
            "council": {"approve": 0, "total": 0}, **extra}
    r = client.post("/webhooks/brain/signal", headers=H, json=body)
    assert r.status_code == 200, r.text


# ── the read model ───────────────────────────────────────────────────

def test_false_and_absent_are_both_the_normal_case():
    """`fail_soft: false` is the ordinary row by contract; an absent key
    is an older row. Neither renders, and neither becomes a positive
    "council-verified" claim — that would infer a fact from silence."""
    from app.services.fail_soft import fail_soft_of

    absent = fail_soft_of({"status": "approved"})
    assert absent["used"] is False and absent["present"] is False

    false = fail_soft_of({"status": "approved", "fail_soft": False})
    assert false["used"] is False and false["present"] is True
    assert false["label"] == ""

    assert fail_soft_of(None)["used"] is False


def test_a_fail_soft_row_names_it_with_the_count():
    from app.services.fail_soft import fail_soft_of

    fs = fail_soft_of({"fail_soft": True, "fail_soft_count": 2,
                       "fail_soft_reason": "agent failed: 529 overloaded"})
    assert fs["used"] is True
    assert fs["label"] == "TRADED WITHOUT COUNCIL, fail-soft 2/2"
    assert "council API failed" in fs["detail"]
    assert "529 overloaded" in fs["detail"]
    assert "fails closed" in fs["detail"]


def test_string_booleans_and_missing_count_do_not_break_it():
    from app.services.fail_soft import fail_soft_of

    assert fail_soft_of({"fail_soft": "true"})["label"] == \
        "TRADED WITHOUT COUNCIL, fail-soft ?/2"
    assert fail_soft_of({"fail_soft": "false"})["used"] is False
    assert fail_soft_of({"fail_soft": 1, "fail_soft_count": "1"})["count"] == 1
    # a ceiling sent by the brain wins over the mirrored default
    assert fail_soft_of({"fail_soft": True, "fail_soft_count": 3,
                         "fail_soft_max": 5})["label"].endswith("3/5")


def test_it_reads_a_signal_row_from_its_raw_payload(client):
    """No column, no migration: the mirror payload is stored verbatim."""
    from app.database import SessionLocal
    from app.models.trading import Signal
    from app.services.fail_soft import fail_soft_of

    _post(client, "fs-row-1", fail_soft=True, fail_soft_count=1,
          fail_soft_reason="agent failed: wallet")
    db = SessionLocal()
    try:
        sig = db.query(Signal).filter_by(signal_id="fs-row-1").first()
        assert sig is not None
        assert (sig.raw_payload or {}).get("fail_soft") is True   # passed through
        assert fail_soft_of(sig)["label"] == "TRADED WITHOUT COUNCIL, fail-soft 1/2"
    finally:
        db.close()


# ── it renders, on every page a decision row appears ─────────────────

def test_the_badge_renders_on_the_signal_pages_and_only_there(client, user_client):
    """v5.14's lesson: render the branch. And the negative: a normal row
    on the same page must carry no badge."""
    from app.database import SessionLocal
    from app.models.trading import Signal

    # Own symbol: the session DB persists across tests in this module,
    # and an earlier fail-soft ZFS row would otherwise be counted here.
    _post(client, "fs-render-yes", symbol="ZFSR", fail_soft=True,
          fail_soft_count=2, fail_soft_reason="agent failed: 529")
    _post(client, "fs-render-no", symbol="ZFSR", fail_soft=False)
    _post(client, "fs-render-old", symbol="ZFSR")       # no key at all

    body = user_client.get("/signals?symbol=ZFSR").text
    assert "TRADED WITHOUT COUNCIL, fail-soft 2/2" in body
    assert body.count("TRADED WITHOUT COUNCIL") == 1, (
        "exactly one of the three ZFSR rows is fail-soft")

    db = SessionLocal()
    try:
        yes = db.query(Signal).filter_by(signal_id="fs-render-yes").first()
        no = db.query(Signal).filter_by(signal_id="fs-render-old").first()
    finally:
        db.close()
    detail = user_client.get(f"/signals/{yes.id}").text
    assert "TRADED WITHOUT COUNCIL, fail-soft 2/2" in detail
    assert "council API failed" in detail
    assert "TRADED WITHOUT COUNCIL" not in user_client.get(f"/signals/{no.id}").text


def test_the_production_plan_carries_it(client):
    """The only executable card says when its approval bypassed the
    council."""
    from datetime import datetime, timezone

    from app.database import SessionLocal
    from app.models.trading import Signal
    from app.routers.planner import build_plan

    _post(client, "fs-plan", symbol="ZFSPLAN", fail_soft=True,
          fail_soft_count=1, fail_soft_reason="agent failed: 500")
    db = SessionLocal()
    try:
        plan = build_plan(db, "ZFSPLAN", datetime.now(timezone.utc))
        sig = db.query(Signal).filter_by(signal_id="fs-plan").first()
        assert sig is not None and sig.status == "approved"
        if plan.get("entry"):
            assert plan["fail_soft"]["used"] is True
            assert "TRADED WITHOUT COUNCIL" in plan["lifecycle"]
    finally:
        db.close()


def test_nothing_decides_on_fail_soft():
    """It names a fact on a row; it must not become a gate."""
    import ast
    import pathlib

    src = pathlib.Path("app/services/fail_soft.py").read_text()
    tree = ast.parse(src)
    imports = [n for n in ast.walk(tree)
               if isinstance(n, (ast.Import, ast.ImportFrom))
               and getattr(n, "module", "") != "__future__"]
    assert not imports, "fail_soft imports nothing — it cannot reach an engine"
