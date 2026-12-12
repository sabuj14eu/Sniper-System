"""v4.39 Row 2 — Weekly/Monthly Outlook + Scenario Map.

Proofs, matching the two sharpenings that came with the approval:
- "confidence" is refused BY NAME at the door (top level and inside a
  scenario) — a probability wearing an adjective never enters the table,
  so no template can ever render one;
- every outlook carries the envelope (created_at, valid_until, source,
  evidence) and an expired one stays on screen saying EXPIRED loudly —
  the stale-NY-breakout failure one horizon up;
- scenarios are measured against the last CLOSED price, marked active
  or not, and unmeasurable without candles (None, named) — never
  predicted;
- the table is append-only (a changed mind is a NEW row) and the read
  model takes the newest;
- counted context replaces the adjective: arithmetic a reader can check;
- absence and faults render their reason on the desk.
"""
import time
from datetime import timedelta
from pathlib import Path

H = {"X-Brain-Secret": "test-brain-secret"}
APP = Path(__file__).resolve().parents[1] / "app"


def _candles(client, symbol, tf="15m", bars=30, base=100.0):
    step = {"15m": 900, "1h": 3600}[tf]
    end = int(time.time())
    rows = [{"ts": end - (bars + 1 - i) * step, "o": base, "h": base * 1.001,
             "l": base * 0.999, "c": base, "v": 50} for i in range(bars)]
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": symbol, "tf": tf,
                             "candles": rows}).status_code == 200


def _post(client, **over):
    body = {"symbol": "OLGOLD", "horizon": "weekly", "source": "bot box",
            "thesis": "Treasury shock: acceptance above 4500 is the test.",
            "scenarios": [
                {"when": "above", "level": 50.0, "reading": "bullish acceptance"},
                {"when": "above", "level": 9e9, "reading": "continuation"},
                {"when": "below", "level": 9e9, "reading": "pullback zone"},
            ]}
    body.update(over)
    return client.post("/webhooks/brain/outlook", headers=H, json=body)


def test_ingest_and_board_measure_scenarios_against_closed_price(client):
    _candles(client, "OLGOLD", bars=30, base=100.0)
    r = _post(client)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["ok"] and out["scenarios"] == 3 and out["ignored_keys"] == []

    from app.database import SessionLocal
    from app.services.outlook import board

    db = SessionLocal()
    try:
        b = board(db, "OLGOLD")
    finally:
        db.close()
    w = b["weekly"]
    assert w["present"] and not w["expired"]
    # v5.64 — "UNVALIDATED" was a COLUMN DEFAULT that nothing ever wrote,
    # so every outlook wore a badge claiming the system had evaluated the
    # thesis and failed to validate it. It had never looked. NOT_RECORDED
    # cannot be mistaken for a verdict; UNVALIDATED stays available for a
    # real evaluation to write.
    assert w["source"] == "bot box" and w["evidence"] == "NOT_RECORDED"
    assert w["evidence_recorded"] is False
    # price 100: above 50 TRUE, above 9e9 FALSE, below 9e9 TRUE.
    assert [s["active"] for s in w["scenarios"]] == [True, False, True]
    assert w["price"] == 100.0
    assert b["monthly"]["present"] is False
    assert "never invents" in b["monthly"]["note"]


def test_confidence_is_refused_by_name_everywhere():
    """The sharpening, verbatim: if an AI writes the word, the ban is
    bypassed by vocabulary — so the word cannot enter at all."""
    from fastapi.testclient import TestClient
    from app.main import app

    c = TestClient(app)
    r = _post(c, confidence="High")
    assert r.status_code == 400 and "adjective" in r.json()["detail"]
    r = _post(c, scenarios=[{"when": "above", "level": 1.0,
                             "reading": "x", "probability": 0.7}])
    assert r.status_code == 400 and "adjective" in r.json()["detail"]


def test_ingest_validates_envelope_and_scenarios(client):
    assert _post(client, horizon="daily").status_code == 400
    assert _post(client, thesis="").status_code == 400
    assert _post(client, source="").status_code == 400   # an author, always
    assert _post(client, scenarios=[{"when": "near", "level": 1,
                                     "reading": "x"}]).status_code == 400
    assert _post(client, scenarios=[{"when": "above", "level": "high",
                                     "reading": "x"}]).status_code == 400
    assert _post(client, scenarios=[{"when": "above", "level": 1,
                                     "reading": ""}]).status_code == 400
    # No secret, no write.
    from fastapi.testclient import TestClient
    from app.main import app
    assert TestClient(app).post("/webhooks/brain/outlook",
                                json={}).status_code == 401


def test_unrecognised_keys_are_named_never_swallowed(client):
    """An accepted-but-ignored field is the day-one failure family."""
    r = _post(client, symbol="OLKEYS", valid_hors=24)  # typo on purpose
    assert r.status_code == 200
    assert r.json()["ignored_keys"] == ["valid_hors"]


def test_outlooks_are_append_only(client):
    from app.database import SessionLocal
    from app.models.trading import Outlook, SnapshotImmutable

    _post(client, symbol="OLFROZEN")
    db = SessionLocal()
    try:
        row = db.query(Outlook).filter(Outlook.symbol == "OLFROZEN").first()
        row.thesis = "history, improved"
        try:
            db.commit()
            raised = False
        except SnapshotImmutable:
            raised = True
            db.rollback()
    finally:
        db.close()
    assert raised, "editing a stored outlook must be refused"


def test_newest_outlook_wins_and_old_rows_survive(client):
    from app.database import SessionLocal
    from app.models.trading import Outlook
    from app.services.outlook import board

    _post(client, symbol="OLTWICE", thesis="first view")
    _post(client, symbol="OLTWICE", thesis="second view")
    db = SessionLocal()
    try:
        assert board(db, "OLTWICE")["weekly"]["thesis"] == "second view"
        assert db.query(Outlook).filter(
            Outlook.symbol == "OLTWICE").count() == 2
    finally:
        db.close()


def test_expired_outlook_renders_loudly_not_silently(client, user_client):
    """A weekly written Monday must not read as current on Friday: the
    lapsed outlook STAYS on screen, tagged EXPIRED, with its age."""
    from app.database import SessionLocal
    from app.models.trading import Outlook
    from app.models.user import utcnow

    _candles(client, "OLSTALE", bars=30, base=200.0)
    db = SessionLocal()
    try:
        db.add(Outlook(symbol="OLSTALE", horizon="weekly",
                       thesis="monday view of the week",
                       scenarios=[{"when": "above", "level": 1.0,
                                   "reading": "acceptance"}],
                       source="bot box",
                       created_at=utcnow() - timedelta(days=6),
                       valid_until=utcnow() - timedelta(days=1)))
        db.commit()
    finally:
        db.close()
    page = user_client.get("/desk/context?symbol=OLSTALE").text
    assert "EXPIRED" in page
    assert "monday view of the week" in page       # still visible…
    assert "not now" in page                       # …and named as lapsed


def test_desk_renders_absence_fault_and_counted_context(client, user_client):
    """No outlook → the reason. Broken board → FAULT with the exception.
    And the context line shows counts, never an adjective."""
    _candles(client, "OLEMPTY", bars=30, base=10.0)
    page = user_client.get("/desk/context?symbol=OLEMPTY").text
    assert "no weekly outlook recorded" in page
    assert "/webhooks/brain/outlook" in page
    assert "context (counted, not felt)" in page
    assert "timeframes known" in page and "macro legs" in page
    for adjective in ("Confidence: High", "Confidence: Medium",
                      "Confidence: Low"):
        assert adjective not in page

    import app.services.outlook as ol

    def boom(db, symbol):                          # noqa: ARG001
        raise RuntimeError("outlook table on fire")
    original = ol.board
    ol.board = boom
    try:
        page = user_client.get("/desk/context?symbol=OLEMPTY").text
        assert "could not read the outlook board" in page
        assert "outlook table on fire" in page
    finally:
        ol.board = original


def test_scenarios_without_candles_are_unmeasured_not_guessed(client):
    from app.database import SessionLocal
    from app.services.outlook import board

    _post(client, symbol="OLNOCANDLE")
    db = SessionLocal()
    try:
        w = board(db, "OLNOCANDLE")["weekly"]
    finally:
        db.close()
    assert w["present"] and w["price"] is None
    assert all(s["active"] is None for s in w["scenarios"])
    assert "no closed candles" in w["price_note"]


def test_context_counts_are_arithmetic_no_adjective(client):
    from app.database import SessionLocal
    from app.services.trend_context import context_counts

    db = SessionLocal()
    try:
        counts = context_counts(db, "OLGOLD")  # 15m young feed only
    finally:
        db.close()
    assert counts["tf_total"] == 4 and counts["macro_total"] == 2
    assert isinstance(counts["tf_known"], int)
    assert isinstance(counts["macro_known"], int)
    assert not any(isinstance(v, str) and v.lower() in
                   ("low", "medium", "high") for v in counts.values())


def test_outlook_read_model_writes_nothing():
    src = (APP / "services" / "outlook.py").read_text()
    for forbidden in (".add(", ".commit(", ".delete(", ".bulk_",
                      ".merge(", "flush("):
        assert forbidden not in src, f"write path {forbidden!r} in outlook.py"
