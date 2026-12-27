"""WEBHOOK LOG, v5.303 — the keeping rule. Shyam, 26 Dec 2026: "i want this system can run without hand minimum 1 year
sir"; asked whether an auto-delete for the webhook log should be built: "Do Both if no error happend."

Only the four-key receipt written beside every TELEMETRY post is deleted, after 30 days, and never an endpoint's
newest row. The signal door, the decision door, news, incidents, pull receipts and a user's own webhooks stay for
good: these tests hold that side.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 28, 2, 30, tzinfo=timezone.utc)


def _db():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    import app.models  # noqa: F401
    from app.database import Base

    eng = create_engine("sqlite://")
    Base.metadata.create_all(eng, tables=[Base.metadata.tables["users"], Base.metadata.tables["webhook_logs"]])
    return sessionmaker(bind=eng)()


def _add(db, endpoint, ages, source="nrtr-ea", payload=None):
    from app.models.platform import WebhookLog

    for age in ages:
        db.add(WebhookLog(source=source, endpoint=endpoint, payload=payload or {"symbol": "GOLD"}, created_at=NOW - timedelta(days=age)))
    db.commit()
    return WebhookLog


def _ages(db, W, endpoint):
    return sorted((NOW - r.created_at.replace(tzinfo=timezone.utc)).days for r in db.query(W).filter(W.endpoint == endpoint).all())


def test_old_telemetry_receipts_go_and_every_other_endpoint_stays_whatever_its_age():
    from app.services.keeping import TELEMETRY_ENDPOINTS, prune_telemetry_receipts

    db = _db()
    W = _add(db, "/webhooks/metal/telemetry", [400, 100, 31, 29, 1])
    _add(db, "/webhooks/crypto/telemetry", [90, 45])                      # a door that went silent 45 days ago
    for other in ("/webhooks/brain/signal", "/webhooks/brain/decision", "/webhooks/brain/news", "/webhooks/brain/incident",
                  "/webhooks/brain/geonews", "/webhooks/brain/external", "/cot/pull", "/macro/sources", "/stress/sources",
                  "/api/v1/calendar/mt5-actuals", "/webhooks/user/abc"):
        _add(db, other, [500, 200, 31, 2], source="brain", payload={"signal_id": "PB-SELL-1"})
    out = prune_telemetry_receipts(db, 30, NOW)
    assert out["deleted"] == 3 + 1 and out["more"] is False
    assert _ages(db, W, "/webhooks/metal/telemetry") == [1, 29]
    assert _ages(db, W, "/webhooks/crypto/telemetry") == [45]             # its newest row stays: "when did it last hear anything"
    assert db.query(W).filter(W.endpoint.notin_(TELEMETRY_ENDPOINTS)).count() == 11 * 4
    assert prune_telemetry_receipts(db, 30, NOW)["deleted"] == 0
    assert set(TELEMETRY_ENDPOINTS) == {"/webhooks/metal/telemetry", "/webhooks/crypto/telemetry", "/webhooks/forex/telemetry"}


def test_zero_days_keeps_everything_and_a_run_stops_at_its_limit_oldest_first():
    from app.services.keeping import prune_telemetry_receipts

    db = _db()
    W = _add(db, "/webhooks/forex/telemetry", list(range(40, 100)))       # 60 old rows
    _add(db, "/webhooks/forex/telemetry", [3])
    assert prune_telemetry_receipts(db, 0, NOW)["deleted"] == 0 and db.query(W).count() == 61
    out = prune_telemetry_receipts(db, 30, NOW, max_rows=25)
    assert out["deleted"] == 25 and out["more"] is True
    assert max(_ages(db, W, "/webhooks/forex/telemetry")) == 99           # ids were made newest-first here, so the lowest ids are the 40-day rows
    rest = prune_telemetry_receipts(db, 30, NOW)
    assert rest["deleted"] == 35 and rest["more"] is False and _ages(db, W, "/webhooks/forex/telemetry") == [3]


def test_the_sweep_calls_it_only_when_it_is_due(monkeypatch):
    import app.services.keeping as k

    db = _db()
    W = _add(db, "/webhooks/metal/telemetry", list(range(40, 60)) + [1])
    monkeypatch.setattr(k, "_next_run", None)
    monkeypatch.setattr(k, "MAX_ROWS_PER_RUN", 8)
    first = k.prune_telemetry_receipts(db, 30, NOW, max_rows=8)
    assert first["deleted"] == 8 and first["more"] is True
    monkeypatch.setattr(k, "prune_telemetry_receipts", lambda db, days, now: {"deleted": 5, "more": True})
    assert k.run_due(db, NOW, 30) == {"deleted": 5, "more": True}
    assert k.run_due(db, NOW + timedelta(minutes=9), 30) is None          # not due: nothing is asked of the database
    assert k.run_due(db, NOW + timedelta(minutes=10), 30) is not None     # a run that stopped at its limit is followed ten minutes later
    monkeypatch.setattr(k, "prune_telemetry_receipts", lambda db, days, now: {"deleted": 0, "more": False})
    assert k.run_due(db, NOW + timedelta(minutes=30), 30) == {"deleted": 0, "more": False}
    assert k.run_due(db, NOW + timedelta(hours=23), 30) is None           # a finished one is followed a day later
    assert k.run_due(db, NOW + timedelta(hours=25), 30) is not None

    def boom(db, days, now):
        raise RuntimeError("disk")
    monkeypatch.setattr(k, "prune_telemetry_receipts", boom)
    try:
        k.run_due(db, NOW + timedelta(days=3), 30)
    except RuntimeError:
        pass
    assert k.run_due(db, NOW + timedelta(days=3, hours=1), 30) is None    # a fault is said once and tried again tomorrow, not every sweep
    assert db.query(W).count() == 13


def test_the_module_can_delete_only_rows_of_the_three_telemetry_endpoints():
    src = (ROOT / "app" / "services" / "keeping.py").read_text()
    code = src.split('"""', 2)[2]
    assert "from app.models.platform import WebhookLog" in code and code.count("from app.models") == 1
    assert code.count(".delete(") == 1 and "text(" not in code and "execute(" not in code
    delete = code[code.index("n = (db.query(WebhookLog)"):code.index(".delete(")]
    assert "WebhookLog.endpoint.in_(TELEMETRY_ENDPOINTS)" in delete          # the endpoint is asked again in the delete itself, not only in the search
    for word in ("Signal", "Decision", "Candle", "Trade", "DROP", "TRUNCATE", "VACUUM", "/webhooks/brain"):
        assert word not in code, word
    sweeper = (ROOT / "app" / "services" / "sweeper.py").read_text()
    assert sweeper.count("from app.services.keeping import run_due") == 1
    from app.config import Settings

    assert Settings.model_fields["webhook_telemetry_receipts_retention_days"].default == 30
    assert Settings.model_fields["candle_1m_retention_days"].default == 90       # the candle rule is not changed
