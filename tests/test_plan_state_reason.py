"""The Terminal's Plan column showed INVALIDATED for symbols that had no plan at all. The planner's word for that is
"NO TRADE" (stale/unknown bias, neutral bias, brain rejection, stale candles, news) — the Terminal mapped every one
of them to INVALIDATED. `services/plan_state.explain` names the fact behind the word, from hand-built data, one test
per path. Read model only: no status, gate or threshold moves."""
from datetime import timedelta

import pytest

from app.models.user import utcnow

SYM = "BTC"          # 24/7: the market clock never hides a staleness in these tests
STEP = timedelta(minutes=15)


def _grid(now):
    return now.replace(minute=now.minute - now.minute % 15, second=0, microsecond=0)


@pytest.fixture(autouse=True)
def _clean(client):
    from app.database import SessionLocal
    from app.models.trading import Candle, DecisionRecord, MarketBias, Signal, SignalEvent

    def wipe(db):
        ids = [i for (i,) in db.query(Signal.id).filter(Signal.symbol == SYM).all()]
        if ids:
            db.query(SignalEvent).filter(SignalEvent.signal_id.in_(ids)).delete(synchronize_session=False)
            db.query(Signal).filter(Signal.id.in_(ids)).delete(synchronize_session=False)
        db.query(DecisionRecord).filter(DecisionRecord.symbol == SYM).delete(synchronize_session=False)
        db.query(MarketBias).filter(MarketBias.symbol == SYM).delete()
        db.query(Candle).filter(Candle.symbol == SYM).delete()
        db.commit()

    db = SessionLocal()
    wipe(db)
    yield db
    wipe(db)
    db.close()


def _candles(db, n=60, newest_age_slots=0, hi=103.0, lo=97.0):
    from app.models.trading import Candle
    newest = _grid(utcnow()) - STEP * (1 + newest_age_slots)
    for i in range(n):
        db.add(Candle(symbol=SYM, tf="15m", ts=newest - STEP * i, open=100.0, high=hi, low=lo, close=100.0, volume=10))
    db.commit()


def _bias(db, trend, age_h):
    from app.models.trading import MarketBias
    db.add(MarketBias(symbol=SYM, trend=trend, confidence=60, updated_at=utcnow() - timedelta(hours=age_h)))
    db.commit()


def _sig(db, status="approved", direction="BUY", age_h=2.0, entry=99.0, sl=90.0, tp1=110.0):
    from app.models.trading import Signal
    s = Signal(signal_id=f"PS-{status}-{age_h}", system="v18", symbol=SYM, tf="15m", direction=direction, entry=entry, sl=sl,
               tp1=tp1, grade="A", status=status, reason="council veto" if status == "rejected" else "",
               created_at=utcnow() - timedelta(hours=age_h))
    db.add(s)
    db.commit()
    return s


def _go(db):
    from app.routers.planner import build_plan
    from app.services.plan_state import explain
    p = build_plan(db, SYM, utcnow())
    return p, explain(db, p, utcnow())


def test_no_bias_row_is_no_trade_but_named_bias_unknown(_clean):
    _candles(_clean)
    p, e = _go(_clean)
    assert p["status"] == "NO TRADE"                       # the planner's word is untouched
    assert e["plan_state_code"] == "BIAS_UNKNOWN" and "no bias" in e["plan_state_reason"]
    assert e["plan_state_since"] is None


def test_stale_bias_is_named_with_its_age(_clean):
    _candles(_clean)
    _bias(_clean, "bullish", 30)                           # > BIAS_MAX_AGE_H (24)
    p, e = _go(_clean)
    assert p["status"] == "NO TRADE"
    assert e["plan_state_code"] == "BIAS_STALE" and "30" in e["plan_state_reason"] and "24h" in e["plan_state_reason"]
    assert e["plan_state_since"] is not None and e["plan_state_since_basis"] == "bias last set"


def test_neutral_bias_is_named(_clean):
    _candles(_clean)
    _bias(_clean, "neutral", 1)
    p, e = _go(_clean)
    assert p["status"] == "NO TRADE" and e["plan_state_code"] == "BIAS_NEUTRAL"


def test_directional_bias_without_brain_plan_is_wait_zone(_clean):
    _candles(_clean)
    _bias(_clean, "bullish", 1)
    p, e = _go(_clean)
    assert p["status"] == "WAIT" and e["plan_state_code"] == "ZONE_NO_ENTRY"


def test_bearish_bias_but_rejected_signal_is_no_trade_brain_rejected(_clean):
    """EURUSD-style: bearish bias, yet NO TRADE — the newest brain signal was rejected."""
    _candles(_clean)
    _bias(_clean, "bearish", 1)
    _sig(_clean, status="rejected", direction="SELL", age_h=1)
    p, e = _go(_clean)
    assert p["status"] == "NO TRADE" and e["plan_state_code"] == "BRAIN_REJECTED"
    assert e["plan_state_since_basis"] == "signal received"


def test_stale_candles(_clean):
    _candles(_clean, newest_age_slots=40)
    _bias(_clean, "bullish", 1)
    p, e = _go(_clean)
    assert p["status"] == "NO TRADE" and e["plan_state_code"] == "DATA_STALE"


def test_no_candles(_clean):
    p, e = _go(_clean)
    assert e["plan_state_code"] == "NO_CANDLES"


def test_expired_plan_is_wait(_clean):
    _candles(_clean)
    _bias(_clean, "bullish", 1)
    _sig(_clean, age_h=20)
    p, e = _go(_clean)
    assert p["status"] == "WAIT" and e["plan_state_code"] == "PLAN_EXPIRED"


def test_conflict_is_wait(_clean):
    _candles(_clean)
    _bias(_clean, "bearish", 1)
    _sig(_clean, direction="BUY", age_h=1)
    p, e = _go(_clean)
    assert p["status"] == "WAIT" and e["plan_state_code"] == "BIAS_CONFLICT"


def test_ready(_clean):
    _candles(_clean)
    _bias(_clean, "bullish", 1)
    _sig(_clean, age_h=1)
    p, e = _go(_clean)
    assert p["status"] == "READY" and e["plan_state_code"] == "READY"


def test_stop_touched_is_the_only_true_invalidated(_clean):
    from app.models.trading import Candle
    _candles(_clean)
    _bias(_clean, "bullish", 1)
    _sig(_clean, age_h=1, sl=90.0)
    newest = _grid(utcnow()) - STEP
    b = _clean.query(Candle).filter(Candle.symbol == SYM).order_by(Candle.ts.desc()).first()
    b.low = 85.0
    _clean.commit()
    p, e = _go(_clean)
    assert p["status"] == "INVALIDATED" and e["plan_state_code"] == "STOP_TOUCHED"
    assert "stop" in e["plan_state_reason"] and e["plan_state_since"] is not None


def test_next_plan_is_not_known_and_snapshot_carries_the_keys(_clean):
    from app.services.decision_snapshot import build_decision_snapshot
    _candles(_clean)
    ds = build_decision_snapshot(_clean, SYM)
    d = ds["decision"]
    assert d["status"] == "NO TRADE" and d["plan_state_code"] == "BIAS_UNKNOWN"
    assert d["next_plan_at"] is None and "NOT KNOWN" in d["next_plan_note"]
    for k in ("status", "reason", "plan_state_reason", "plan_state_since"):    # old keys kept, new ones appended
        assert k in d


def test_another_senders_newer_row_does_not_hide_the_brains_plan(_clean):
    """Box, 3 Dec 18:20 UTC: BTC `v18 approved 17:48` with one newer row on top, `NQ-EA pending` -- the planner
    took the newest row of ANY sender, so the brain's standing plan stopped being shown the moment the EA wrote.
    (brain_view fixed the same fault on 25 Nov, v5.234; the planner had kept it.) The plan is the BRAIN's newest
    row; the other sender's row rides beside it under its own name."""
    from app.models.trading import Signal
    db = _clean
    _candles(db)
    _bias(db, "bullish", 1)
    _sig(db, "approved", "BUY", age_h=2.0)
    db.add(Signal(signal_id="EA-NEWER-1", system="NQ-EA", symbol=SYM, tf="15m", direction="SELL", entry=99.0,
                  sl=101.0, tp1=95.0, status="pending", created_at=utcnow() - timedelta(minutes=5)))
    db.commit()
    p, e = _go(db)
    assert p["status"] == "READY" and e["plan_state_code"] == "READY", p["reason"]
    assert p["signal"].system == "v18"
    assert p["other_sender_newest"]["system"] == "NQ-EA" and p["other_sender_newest"]["status"] == "pending"
