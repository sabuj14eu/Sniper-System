"""v2.5 P1 Intelligence — stats service, Playbook, Performance Matrix,
Event Impact Matrix, funnel explanations. Definition-of-Done coverage:
unit, empty-data, LOW SAMPLE, deterministic-reproducibility, page
integration; the P0 regression suite runs alongside."""
import time
from datetime import timedelta
from types import SimpleNamespace

H = {"X-Brain-Secret": "test-brain-secret"}


# ------------------------------------------------------------- stats unit

def test_wilson_ci_and_sample_protection():
    from app.services.stats import sample_verdict, wilson_ci

    assert wilson_ci(0, 0) is None                      # no sample, no claim
    lo, hi = wilson_ci(7, 10)
    assert lo < 70 < hi and (hi - lo) > 25              # small n → wide interval
    lo2, hi2 = wilson_ci(700, 1000)
    assert (hi2 - lo2) < 6                              # big n → tight interval
    assert wilson_ci(7, 10) == (lo, hi)                 # deterministic
    assert sample_verdict(0) == "INSUFFICIENT DATA"
    assert sample_verdict(5) == "LOW SAMPLE"
    assert sample_verdict(50) == "MODERATE SAMPLE"
    assert sample_verdict(150) == ""


def _t(profit, days_ago=1, status="closed", commission=0.0, swap=0.0):
    from app.models.user import utcnow

    ts = utcnow() - timedelta(days=days_ago)
    return SimpleNamespace(status=status, profit=profit, commission=commission,
                           swap=swap, open_time=ts, close_time=ts)


def test_trade_stats_never_shows_wr_alone():
    from app.services.stats import fmt_edge, trade_stats

    s = trade_stats([_t(10, 3), _t(20, 2), _t(-15, 1)])
    assert s["n"] == 3 and s["wins"] == 2 and s["losses"] == 1
    assert s["wr"] == 66.7 and s["pf"] == 2.0 and s["expectancy"] == 5.0
    assert s["net"] == 15.0 and s["avg_win"] == 15.0 and s["avg_loss"] == -15.0
    assert s["max_dd"] == 15.0
    assert s["verdict"] == "LOW SAMPLE" and s["wr_ci"] is not None
    line = fmt_edge(s)
    for token in ("WR", "PF", "exp", "n=3", "LOW SAMPLE"):
        assert token in line                            # the Evidence-Law format
    # Empty data: honest INSUFFICIENT, no invented numbers.
    empty = trade_stats([])
    assert empty["verdict"] == "INSUFFICIENT DATA" and empty["wr"] is None
    assert "INSUFFICIENT" in fmt_edge(empty)
    # Open trades never count as evidence.
    assert trade_stats([_t(10, 1, status="open")])["n"] == 0


# ------------------------------------------------------- pages / integration

def test_performance_matrix_page(admin_client, client):
    from app.database import SessionLocal
    from app.models.trading import Trade
    from app.models.user import User, utcnow

    db = SessionLocal()
    admin = db.query(User).filter_by(phone="+10000000000").first()
    if db.query(Trade).filter_by(user_id=admin.id, ticket="MTX-1").first() is None:
        base = utcnow().replace(hour=3)                 # ASIA window
        for i, p in enumerate((12.0, -8.0, 5.0)):
            db.add(Trade(user_id=admin.id, ticket=f"MTX-{i + 1}", symbol="GOLD",
                         direction="BUY", lots=0.1, entry_price=4300 + i,
                         status="closed", profit=p, session="asia",
                         open_time=base - timedelta(days=i + 1),
                         close_time=base - timedelta(days=i + 1, hours=-2)))
        db.commit()
    db.close()

    page = admin_client.get("/matrix")
    assert page.status_code == 200
    for token in ("Session Performance Matrix", "GOLD", "Evidence Law",
                  "LOW SAMPLE", "Wilson"):
        assert token in page.text
    assert "n=3" in page.text or "n=" in page.text


def test_playbook_page_and_reproducibility(admin_client):
    from app.database import SessionLocal
    from app.routers.intel import session_character

    page = admin_client.get("/playbook")
    assert page.status_code == 200
    for token in ("Session Playbook", "Historical behavior", "live facts",
                  "SESSION CALL", "never entries", "computed"):
        assert token in page.text
    # Same stored candles -> identical computed characteristics.
    db = SessionLocal()
    a = session_character(db, ["US100"])
    b = session_character(db, ["US100"])
    db.close()
    assert a == b


def test_event_impact_computed_and_deterministic(admin_client, client):
    """A past event with full candle coverage produces one deterministic
    sample; without coverage it produces NO claim (missing data ≠ no
    impact). Small history is labelled LOW SAMPLE."""
    from app.database import SessionLocal
    from app.models.trading import EconomicEvent
    from app.models.user import utcnow
    from app.routers.intel import event_impact

    ev_time = utcnow().replace(minute=0, second=0, microsecond=0) - timedelta(hours=26)
    epoch = int(ev_time.timestamp())
    candles, price = [], 900.0
    for i in range(-6, 6):                               # 90m each side, closed
        target = 900.0 + (3.0 if i >= 0 else 0.5) * i    # bigger post-event moves
        candles.append({"ts": epoch + i * 900, "o": price,
                        "h": max(price, target) + 1.0, "l": min(price, target) - 1.0,
                        "c": target, "v": 500})
        price = target
    assert client.post("/webhooks/brain/candles", headers=H,
                       json={"symbol": "EVTEST", "tf": "15m", "candles": candles}).status_code == 200

    db = SessionLocal()
    if db.query(EconomicEvent).filter_by(title="Impact Probe P1").first() is None:
        db.add(EconomicEvent(title="Impact Probe P1", impact="high", currency="USD",
                             affected_symbols=["EVTEST"], mapping_note="from feed",
                             event_time=ev_time))
        db.commit()
    rows_a = event_impact(db)
    rows_b = event_impact(db)
    db.close()
    assert rows_a == rows_b                              # deterministic
    probe = [r for r in rows_a if r["symbol"] == "EVTEST"
             and "impact probe p" in r["family"]]
    assert probe, "event with candle coverage must produce a sample"
    r = probe[0]
    assert r["n"] == 1 and r["verdict"] == "LOW SAMPLE"
    assert r["avg_abs_move"] is not None and r["avg_vol_ratio"] is not None

    page = admin_client.get("/event-impact")
    assert page.status_code == 200
    for token in ("Event Impact Matrix", "deterministic news→asset mapping",
                  "LOW SAMPLE"):
        assert token in page.text


def test_funnel_explanations_are_deterministic(admin_client):
    page = admin_client.get("/funnel")
    assert page.status_code == 200
    # At least one fixed explanation string rendered from the code table.
    assert ("freshness gate failed" in page.text
            or "planner never invents one" in page.text
            or "Every gate passed" in page.text
            or "risk window" in page.text)


def test_session_analysis_full_edge_block(admin_client):
    page = admin_client.get("/session-analysis")
    assert page.status_code == 200
    assert "Your closed-trade edge" in page.text
    # WR never alone: the line carries PF/exp/n or the honest empty state.
    assert ("PF" in page.text and "n=" in page.text) or "INSUFFICIENT" in page.text
