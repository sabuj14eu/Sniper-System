"""v5.292 — THE RADAR AND A CLOSED MARKET. Shyam, 22 Dec 2026: "Asset radar do not understand weekend or market
closed maybe." It did not: the market clock freezes at Friday's close (market_reference_time), so Friday's last 15m
bar stayed fresh and Friday's stage was shown, as now, until Sunday night. A closed market is now NOT READ: it is
listed as "market closed" with the time it reopens, never on the attention row, and its alert memory waits."""
from datetime import datetime, timedelta, timezone

import pytest

from app.services import early_move as em

SAT = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)          # a Saturday
FRI_CLOSE = datetime(2026, 12, 18, 22, 0, tzinfo=timezone.utc)
MON = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
SYM, COIN = "XCLOSED", "BTCXT"                                    # a 24/5 symbol and a 24/7 one (crypto prefix)


@pytest.fixture()
def db(client):
    from app.database import SessionLocal
    from app.models.platform import Notification, SystemSetting
    from app.models.trading import Candle

    s = SessionLocal()

    def clean():
        s.query(SystemSetting).filter_by(key=em.MEM_KEY).delete()
        s.query(Notification).filter_by(type="early_move").delete()
        s.query(Candle).filter(Candle.symbol.in_((SYM, COIN))).delete(synchronize_session=False)
        s.commit()
        em._MEASURE_CACHE.clear()

    clean()
    yield s
    clean()
    s.close()


def _bars(db, symbol, last_open, n=260):
    from app.models.trading import Candle

    for i in range(n):
        t = last_open - timedelta(minutes=15 * (n - 1 - i))
        p = 100 + (i % 7) * 0.3
        db.add(Candle(symbol=symbol, tf="15m", ts=t, open=p, high=p + 0.4, low=p - 0.4, close=p + 0.1, volume=50))
    db.commit()


def _sent(db):
    from app.models.platform import Notification

    return db.query(Notification).filter_by(type="early_move").count()


def test_a_market_closed_for_the_weekend_is_not_read_and_says_when_it_reopens(db):
    _bars(db, SYM, FRI_CLOSE - timedelta(minutes=15))             # bars right up to Friday's close: as fresh as they can be
    a = em.measure_symbol(db, SYM, SAT)
    assert a["state"] == em.UNKNOWN and a["closed"] is True and a["rank"] == -1
    assert a["reason"].startswith("market closed") and "reopens in about 34h 00m" in a["reason"] and "18 Dec 21:45 UTC" in a["reason"]
    # the same bars one minute before the close ARE read
    em._MEASURE_CACHE.clear()
    open_ = em.measure_symbol(db, SYM, FRI_CLOSE - timedelta(minutes=1))
    assert open_["state"] != em.UNKNOWN and not open_.get("closed")
    # and the minute the week reopens they are simply old bars again, judged by the running clock
    late = em.measure_symbol(db, SYM, MON)
    assert not late.get("closed") and late["state"] == em.UNKNOWN and "stale" in late["reason"]


def test_a_market_that_trades_the_weekend_is_read_on_a_saturday(db):
    _bars(db, COIN, SAT - timedelta(minutes=30))
    a = em.measure_symbol(db, COIN, SAT)
    assert a["state"] != em.UNKNOWN and not a.get("closed")


def test_the_board_and_the_strip_count_closed_apart_from_not_measured(db, monkeypatch):
    closed = em._unknown("GOLD", "market closed — weekend; reopens in about 34h 00m (approximate).", closed=True)
    stale = em._unknown("SILVER", "bars are stale on the market clock")
    b = em.board({"GOLD": closed, "SILVER": stale}, SAT)
    assert b["closed"] == 1 and len(b["unknown"]) == 2 and b["attention"] == [] and b["assets"] == []
    assert [u["closed"] for u in b["unknown"]] == [True, False]
    monkeypatch.setattr(em.SNAP, "cached", lambda _db, max_age_s=None: {**b, "snap_age_s": 5})
    s = em.strip(db)
    assert s["closed"] == 1 and s["unknown"] == 2 and s["watching"] == 0
    monkeypatch.setattr(em.SNAP, "cached", lambda _db, max_age_s=None: None)
    assert em.view(db)["closed"] == 0


def _b(state, closed=False, minute=0):
    as_of = (SAT + timedelta(minutes=minute)).isoformat()
    if closed:
        return {"as_of": as_of, "assets": [], "unknown": [{"symbol": "SILVER", "reason": "market closed", "bar_ts": None, "closed": True}]}
    a = {"symbol": "SILVER", "state": state, "rank": em.RANK[state], "price": 30.0, "price_text": "30.000", "n_on": 3,
         "direction": None, "direction_note": "", "summary": "x", "change_pct": 0.1, "evidence": [], "group": "METALS", "bar_ts": None}
    return {"as_of": as_of, "assets": [a], "unknown": []}


def test_closing_and_reopening_is_not_a_transition_and_rings_for_nothing(db):
    em.reconcile(db, _b(em.QUIET), SAT)                           # seed
    assert em.reconcile(db, _b(em.PREPARING), SAT + timedelta(minutes=15))["alerts"] == 1
    n = _sent(db)
    since = em._mem_load(db)["symbols"]["SILVER"]["since"]
    out = em.reconcile(db, _b(None, closed=True, minute=30), SAT + timedelta(minutes=30))
    assert out["alerts"] == 0 and out["changes"] == 0             # nothing changed
    mem = em._mem_load(db)["symbols"]["SILVER"]
    assert mem["state"] == em.PREPARING and mem["since"] == since # the memory waits: it is not rewritten as UNKNOWN
    # it reopens as it closed: silent
    assert em.reconcile(db, _b(em.PREPARING, minute=45), SAT + timedelta(days=2))["alerts"] == 0 and _sent(db) == n
    # it reopens already further on: that IS a transition and rings
    assert em.reconcile(db, _b(em.BREAKOUT, minute=60), SAT + timedelta(days=2, minutes=15))["alerts"] == 1


def test_the_page_lists_closed_markets_under_their_own_heading(user_client, db, monkeypatch):
    closed = em._unknown("GOLD", "market closed — weekend; reopens in about 34h 00m (approximate).", closed=True)
    stale = em._unknown("SILVER", "bars are stale on the market clock")
    b = {**em.board({"GOLD": closed, "SILVER": stale}, SAT), "snap_age_s": 5}
    monkeypatch.setattr(em.SNAP, "cached", lambda _db, max_age_s=None: b)
    page = user_client.get("/early-move")
    assert page.status_code == 200
    assert 'data-radar-closed="1"' in page.text and "Market closed — not read" in page.text and "reopens in about 34h 00m" in page.text
    assert "Not measured — UNKNOWN, never QUIET" in page.text
    j = user_client.get("/early-move.json").json()
    assert j["closed"] == 1 and j["unknown"] == 2
