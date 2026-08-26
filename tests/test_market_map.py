"""v4.73 — the 🧠 MARKET MAP context-synthesis layer.

The order's core demands, asserted:
- §2/§13 the event PLAYBOOK is a deterministic state machine over posted
  events + CLOSED 15m bars: PRE_EVENT → EVENT → INITIAL_MOVE →
  WAIT_15M_STRUCTURE → WAIT_RETEST → NORMAL_EVALUATION, with
  BREAK_INVALIDATED when price reclaims the broken level. An event is a
  REGIME, never a permanent block;
- §4 cross-asset inputs are evidence with per-input freshness — a stale
  DXY is UNKNOWN, never guessed, and the verdict degrades honestly;
- §11 MARKET VIEW and TRADE DECISION are separate layers: the map can
  read CAUTIOUS BEARISH while the decision says WAIT;
- §3/§14 the first failing hard requirement is named as the why-not-now;
- §10 zero LLM: every string comes from fixed templates over the fact
  pack, so a missing fact renders UNKNOWN and invention is impossible.
"""
from datetime import timedelta

from app.database import SessionLocal
from app.models.trading import Candle, EconomicEvent
from app.models.user import utcnow
from app.services.market_map import (
    _market_view,
    cross_asset,
    event_phase,
)

from tests.test_bias_coverage import borrowed_bias
from tests.test_macro_freshness import _clean_events

SYM = "EVTX"   # synthetic symbol — no other test owns it


def _bar(db, ts, o, h, l, c):
    db.add(Candle(symbol=SYM, tf="15m", ts=ts, open=o, high=h, low=l, close=c))


def test_event_phase_walks_the_playbook_bar_by_bar(client):
    db = SessionLocal()
    now = utcnow().replace(second=0, microsecond=0)
    et = now - timedelta(hours=2)
    try:
        with _clean_events(db):
            db.add(EconomicEvent(title="Core PCE Price Index", impact="high",
                                 currency="USD", affected_symbols=[SYM],
                                 event_time=et))
            db.commit()
            # pre-event bars only → the event fired, reference known,
            # zero post bars: EVENT
            for i in range(4, 0, -1):
                t = et - timedelta(minutes=15 * i)
                _bar(db, t, 100, 101, 99, 100)
            db.commit()
            ph = event_phase(db, SYM, now=now)
            assert ph["phase"] == "EVENT"
            assert ph["playbook"] == "MACRO_RELEASE"
            assert ph["ref"] == {"hi": 101, "lo": 99}

            # first post bar → INITIAL_MOVE ("do not trade the first candle")
            _bar(db, et, 100, 102, 98, 99.5); db.commit()
            ph = event_phase(db, SYM, now=now)
            assert ph["phase"] == "INITIAL_MOVE"
            assert "not traded" in ph["detail"]

            # second post bar, still inside the range → WAIT_15M_STRUCTURE
            _bar(db, et + timedelta(minutes=15), 99.5, 100.5, 99.1, 100)
            db.commit()
            ph = event_phase(db, SYM, now=now)
            assert ph["phase"] == "WAIT_15M_STRUCTURE"
            assert "99" in ph["next_condition"] and "101" in ph["next_condition"]

            # a closed bar CLOSES below the reference low → break DOWN,
            # no retest yet → WAIT_RETEST
            _bar(db, et + timedelta(minutes=30), 100, 100.2, 98.0, 98.4)
            db.commit()
            ph = event_phase(db, SYM, now=now)
            assert ph["phase"] == "WAIT_RETEST"
            assert ph["break"] == {"side": "DOWN", "level": 99}

            # a later bar touches 99 from below and closes back under it
            # → retest FAILED → NORMAL_EVALUATION (playbook complete)
            _bar(db, et + timedelta(minutes=45), 98.4, 99.2, 98.2, 98.6)
            db.commit()
            ph = event_phase(db, SYM, now=now)
            assert ph["phase"] == "NORMAL_EVALUATION"
            assert "retest FAILED" in ph["detail"]

            # variant: the retest bar RECLAIMS the level on its close →
            # the bearish scenario is cancelled, not bent
            db.query(Candle).filter_by(symbol=SYM, tf="15m",
                                       ts=et + timedelta(minutes=45)).delete()
            _bar(db, et + timedelta(minutes=45), 98.4, 99.6, 98.2, 99.4)
            db.commit()
            ph = event_phase(db, SYM, now=now)
            assert ph["phase"] == "BREAK_INVALIDATED"
            assert "cancelled" in ph["detail"]
    finally:
        db.query(Candle).filter_by(symbol=SYM).delete()
        db.commit()
        db.close()


def test_pre_event_and_regime_expiry(client):
    db = SessionLocal()
    now = utcnow()
    try:
        with _clean_events(db):
            db.add(EconomicEvent(title="FOMC Rate Decision", impact="high",
                                 currency="USD", affected_symbols=[SYM],
                                 event_time=now + timedelta(minutes=30)))
            db.commit()
            ph = event_phase(db, SYM, now=now)
            assert ph["phase"] == "PRE_EVENT"
            assert "do not chase" in ph["detail"]
        with _clean_events(db):
            db.add(EconomicEvent(title="CPI", impact="high", currency="USD",
                                 affected_symbols=[SYM],
                                 event_time=now - timedelta(hours=7)))
            db.commit()
            # older than regime_max_h — the event is a REGIME, not a
            # permanent block
            ph = event_phase(db, SYM, now=now)
            assert ph["phase"] == "NORMAL_EVALUATION"
            assert "expired" in ph["detail"]
    finally:
        db.close()


def test_cross_asset_freshness_is_honest(client):
    db = SessionLocal()
    try:
        # both fresh and falling → both SUPPORT gold (sign −1)
        with borrowed_bias(db, "DXY", 1, trend="bearish"), \
             borrowed_bias(db, "US10Y", 1, trend="bearish"):
            r = cross_asset(db, "GOLD")
            assert r["verdict"] == "SUPPORTIVE"
            assert all(i["effect"] == "SUPPORTS" for i in r["inputs"])
        # DXY stale → that input is UNKNOWN (named, never guessed),
        # verdict from the remaining fresh input only
        with borrowed_bias(db, "DXY", 24 * 5, trend="bullish"), \
             borrowed_bias(db, "US10Y", 1, trend="bullish"):
            r = cross_asset(db, "GOLD")
            dxy = next(i for i in r["inputs"] if i["symbol"] == "DXY")
            assert dxy["state"] == "UNKNOWN" and "stale" in dxy["why"]
            assert r["verdict"] == "PRESSURING"   # rising yields pressure gold
            assert "UNKNOWN" in r["note"]
    finally:
        db.close()


def test_market_view_needs_two_witnesses_and_never_merges_into_decision():
    # two aligned inputs → a view; one input → UNKNOWN
    v = _market_view("BULLISH", "HH/HL", "UNKNOWN")
    assert v["view"] == "BULLISH CONTEXT"
    v = _market_view("BEARISH", "MIXED", "UNKNOWN")
    assert v["view"] == "CAUTIOUS BEARISH"
    v = _market_view(None, "HH/HL", "UNKNOWN")
    assert v["view"] == "UNKNOWN"
    assert "witnesses" in v["why"]


def test_chart_page_renders_the_map_with_view_and_decision_separate(user_client):
    r = user_client.get("/chart?symbol=GOLD")
    assert r.status_code == 200
    assert "Market map" in r.text
    assert "market view" in r.text and "trade decision" in r.text
    assert "next thing to watch" in r.text
    assert "the map explains, the desk decides" in r.text
    # §10 stated on the card: no AI in the loop
    assert "no AI in the loop" in r.text
