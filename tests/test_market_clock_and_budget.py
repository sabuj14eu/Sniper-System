"""v4.60 — market-clock staleness + the AI budget window reset.

Proofs:
- a bar that crossed a weekend does not age for a closed market: a
  Friday daily read STALE on Monday morning at 84 wall-hours when 48 of
  them were the closed weekend — a FALSE stale teaches the reader to
  ignore the label. Crypto still ages on the wall clock;
- the budget reset is an explicit, audited ledger row: the accounting
  window restarts at it, the cap does not change, no history is
  deleted, and the desk route appends the row with its actor.
"""
from datetime import datetime, timedelta, timezone


def test_weekend_hours_do_not_age_a_closed_market():
    from app.services.trend_context import _market_age_s

    # Friday 2026-08-21 21:00 UTC → Monday 2026-08-24 09:46 UTC
    bar = datetime(2026, 8, 21, 21, 0, tzinfo=timezone.utc)
    now = datetime(2026, 8, 24, 9, 46, tzinfo=timezone.utc)
    wall = int((now - bar).total_seconds())          # ~60.8h
    fx = _market_age_s("EURUSD", bar, now)
    assert fx == wall - 48 * 3600                    # Sat+Sun excluded
    assert _market_age_s("BTC", bar, now) == wall    # crypto never closed
    # the 84h case from the live page: Thu 21:00 open bar on Monday
    bar_thu = datetime(2026, 8, 20, 21, 0, tzinfo=timezone.utc)
    silver = _market_age_s("SILVER", bar_thu, now)
    assert silver == int((now - bar_thu).total_seconds()) - 48 * 3600
    assert silver < 72 * 3600                        # under the 1d stale gate


def test_budget_reset_restarts_the_window_and_keeps_history(client):
    from app.database import SessionLocal
    from app.models.trading import AICall
    from app.services.ai_ledger import reset_budget, spend_since

    db = SessionLocal()
    try:
        db.query(AICall).delete()
        db.add(AICall(lane="BRIEF", status="OK", est_cost_usd=5.0,
                      tokens_in=100, tokens_out=100))
        db.commit()
        assert spend_since(db)["usd"] == 5.0
        out = reset_budget(db, actor="user #1")
        assert spend_since(db)["usd"] == 0.0         # window restarted…
        assert db.query(AICall).filter_by(status="OK").count() == 1
        marker = db.query(AICall).filter_by(status="BUDGET_RESET").one()
        assert "user #1" in marker.error             # …history + actor kept
        assert out["usd"] == 0.0
        db.add(AICall(lane="BRIEF", status="OK", est_cost_usd=2.0))
        db.commit()
        assert spend_since(db)["usd"] == 2.0         # new spend counts
    finally:
        db.close()


def test_reset_route_appends_the_audited_row(client, user_client):
    from app.database import SessionLocal
    from app.models.trading import AICall

    r = user_client.post("/desk/ai-budget-reset", data={"symbol": "GOLD"},
                         follow_redirects=False)
    assert r.status_code == 303 and "/desk/context?symbol=GOLD" in r.headers["location"]
    db = SessionLocal()
    try:
        row = (db.query(AICall).filter_by(status="BUDGET_RESET")
               .order_by(AICall.id.desc()).first())
        assert row is not None and "user #" in row.error
    finally:
        db.close()
