"""v1.5.1 Truth & Dashboard Integrity: drawdown baseline correctness,
sample-size honesty, zone/decision separation, account selector."""


def _mk_trade(profit):
    class T:
        net_profit = profit
    return T()


def test_drawdown_uses_account_baseline():
    """The 89.32% bug: DD measured on cumulative P/L from zero reads like
    ruin. On a real balance baseline the same trades are a rounding error."""
    from app.services.analytics import current_drawdown, max_drawdown

    trades = [_mk_trade(p) for p in (5.96, -14.81, 2.0, -3.0, 14.75)]  # +4.90 net
    # Old behaviour (baseline 0) is now refused outright:
    assert max_drawdown(trades, 0.0) is None
    # With the real ~$11.6k baseline the answer is honest:
    mdd = max_drawdown(trades, 11_589.55)
    assert mdd is not None and mdd < 0.2
    cur = current_drawdown(trades, 11_589.55)
    assert cur is not None and cur[0] < 0.2 and cur[1] > 11_589


def test_dashboard_shows_honest_metrics(user_client):
    r = user_client.get("/dashboard")
    # Sample-size honesty (seed data may be under or over 20 — either way the
    # labels exist and DD never shows an unexplained P/L-based percentage).
    assert "Current DD" in r.text and "Max DD" in r.text
    assert "realized" in r.text and "floating" in r.text
    assert "Main risk" in r.text


def test_radar_separates_zone_decision_position(user_client):
    r = user_client.get("/radar")
    for col in ("Zone", "Decision", "Age", "Position"):
        assert f"<th" in r.text and col in r.text


def test_signal_lifecycle_labels():
    from datetime import timedelta

    from app.models.trading import Signal
    from app.models.user import utcnow
    from app.routers.workspace import signal_lifecycle

    fresh = Signal(signal_id="L1", symbol="GOLD", direction="BUY", status="approved",
                   created_at=utcnow())
    old = Signal(signal_id="L2", symbol="GOLD", direction="BUY", status="approved",
                 created_at=utcnow() - timedelta(hours=48))
    rejected = Signal(signal_id="L3", symbol="GOLD", direction="BUY", status="rejected",
                      created_at=utcnow())
    closed = Signal(signal_id="L4", symbol="GOLD", direction="BUY", status="approved",
                    outcome="win", created_at=utcnow())
    assert signal_lifecycle(fresh) == "ACTIVE"
    assert signal_lifecycle(old) == "EXPIRED"
    assert signal_lifecycle(rejected) == "REJECTED"
    assert signal_lifecycle(closed) == "CLOSED"
    assert signal_lifecycle(fresh, has_open_position=True) == "EXECUTED"


def test_account_selector_filters(user_client):
    r = user_client.get("/dashboard?account=999999")  # not owned -> falls back to all
    assert r.status_code == 200
    r = user_client.get("/dashboard?account=0")
    assert r.status_code == 200
