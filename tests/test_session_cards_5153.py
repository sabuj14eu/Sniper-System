"""v5.153 — a session card has a LIFE. Shyam, 2026-10-14: the NEW YORK card
still read "NVDA · BUY LIMIT · Entry 227.110 · pending" seven hours on with
NVDA at 219. A stored card is replayed against the closed candles since it
was written and says PENDING / FILLED / TP / SL / EXPIRED / VOID / NO DATA
— never a bare level shown as ready (Freshness Law: STALE PLAN ≠ ready)."""
from datetime import datetime, timedelta, timezone

from app.database import SessionLocal
from app.services import session_cards as sc

UTC = timezone.utc
SYM = "CARDLIFE"


def _card(side="BUY", ot="BUY LIMIT", entry="100.00", sl="99.00", tp1="101.00", tp2="102.00"):
    return {"symbol": SYM, "side": side, "order_type": ot, "entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2}


def _bars(db, start, ohlc):
    from app.models.trading import Candle

    for i, (o, h, l, c) in enumerate(ohlc):
        db.add(Candle(symbol=SYM, tf="1m", ts=start + timedelta(minutes=i), open=o, high=h, low=l, close=c, volume=1))
    db.commit()


def _clean(db):
    from app.models.trading import Candle

    db.query(Candle).filter(Candle.symbol == SYM).delete(synchronize_session=False)
    db.commit()


def test_a_card_is_replayed_against_closed_candles_and_never_shown_as_a_bare_level(client):
    at = datetime(2020, 3, 2, 12, 31, tzinfo=UTC)            # a Monday no other test populates
    end = at + timedelta(hours=8)
    db = SessionLocal()
    try:
        _clean(db)
        # NO DATA: no closed bar since the card — UNKNOWN, not pending
        life = sc.card_life(db, _card(), at, end, now=at + timedelta(minutes=10))
        assert life["state"] == "NO DATA" and "UNKNOWN" in life["why"]
        # PENDING: bars never reach the limit; the distance is live
        _bars(db, at, [(101.0, 101.2, 100.6, 100.8), (100.8, 101.0, 100.5, 100.7)])
        life = sc.card_life(db, _card(), at, end, now=at + timedelta(minutes=10))
        assert life["state"] == "PENDING" and life["price_now"] == 100.7 and life["distance_pct"] == -0.7 and life["bars"] == 2
        assert life["tf"] == "1m" and "not touched yet" in life["why"]
        # a forming bar is never read (closed_only)
        _bars(db, at + timedelta(minutes=2), [(100.7, 100.8, 99.5, 99.6)])
        assert sc.card_life(db, _card(), at, end, now=at + timedelta(minutes=2, seconds=30))["state"] == "PENDING"
        # FILLED → OPEN with the running R
        life = sc.card_life(db, _card(), at, end, now=at + timedelta(minutes=10))
        assert life["state"] == "FILLED · OPEN" and life["filled_at"][11:16] == "12:34" and life["r_now"] == -0.4
        # SL HIT: −1R, closed at the bar's close time
        _bars(db, at + timedelta(minutes=3), [(99.6, 99.7, 98.9, 99.0)])
        life = sc.card_life(db, _card(), at, end, now=at + timedelta(minutes=10))
        assert life["state"] == "SL HIT" and life["r"] == -1.0 and life["closed_at"][11:16] == "12:35"
        # EXPIRED: never touched by session end
        _clean(db)
        _bars(db, at, [(101.0, 101.2, 100.6, 100.8)])
        life = sc.card_life(db, _card(), at, end, now=end + timedelta(minutes=5))
        assert life["state"] == "EXPIRED" and "cancel at session end" in life["why"]
        # a bar that OPENS beyond the level gapped through it: filled, and the gap is said (the fill is the open)
        _clean(db)
        _bars(db, at, [(101.0, 101.2, 100.6, 100.8), (98.0, 98.2, 97.8, 98.0)])
        life = sc.card_life(db, _card(), at, end, now=at + timedelta(minutes=10))
        assert life["state"] == "SL HIT" and life["gap"] and "opened at 98" in life["gap"]
        # TP path, SELL side: SELL LIMIT above price fills on the high; TP1 then TP2 on the lows
        _clean(db)
        sell = _card(side="SELL", ot="SELL LIMIT", entry="100.00", sl="101.00", tp1="99.00", tp2="98.00")
        _bars(db, at, [(99.5, 100.1, 99.4, 99.9), (99.9, 100.0, 98.9, 99.0), (99.0, 99.1, 98.5, 98.6)])
        life = sc.card_life(db, sell, at, end, now=at + timedelta(minutes=10))
        assert life["state"] == "TP1 HIT · OPEN" and life["r_now"] == 1.4
        _bars(db, at + timedelta(minutes=3), [(98.6, 98.7, 97.9, 98.0)])
        life = sc.card_life(db, sell, at, end, now=at + timedelta(minutes=10))
        assert life["state"] == "TP2 HIT" and life["r"] == 2.0
        # a bar touching SL and TP together is SL first — conservative, said in the note
        _clean(db)
        _bars(db, at, [(100.5, 100.6, 99.9, 100.2), (100.2, 102.5, 98.5, 100.0)])
        life = sc.card_life(db, _card(), at, end, now=at + timedelta(minutes=10))
        assert life["state"] == "SL HIT" and "SL first" in life["note"]
        # non-numeric levels: nothing to replay, said
        assert sc.card_life(db, _card(entry="—"), at, end, now=at)["state"] == "UNKNOWN"
    finally:
        _clean(db)
        db.close()


def test_the_page_reads_the_life_of_every_card(client, user_client, monkeypatch):
    at = datetime(2020, 3, 2, 12, 31, tzinfo=UTC)
    db = SessionLocal()
    try:
        _clean(db)
        _bars(db, at, [(101.0, 101.2, 100.6, 100.8), (100.8, 100.9, 99.8, 99.9), (99.9, 100.0, 98.8, 98.9)])
        rec = {"rule": sc.RULE, "session": "NEW YORK", "at": at.isoformat(),
               "cards": [{**_card(), "lots": 1.0, "atr_away": 2.2, "model": "t", "evidence": "n=0", "chain": None}],
               "refusals": []}
        recs = sc.with_lifecycle(db, [rec], now=at + timedelta(hours=1))
        assert recs[0]["cards"][0]["life"]["state"] == "SL HIT" and recs[0]["life_summary"] == f"{SYM} SL HIT"
        assert recs[0]["all_closed"] is True
        monkeypatch.setattr(sc, "current", lambda db_, now_=None: {"rule": sc.RULE, "active": "NEW YORK", "card": recs[0],
                                                                   "due_at": None, "session_open": at.isoformat(),
                                                                   "session_close": (at + timedelta(hours=8)).isoformat(), "earlier": []})
        page = user_client.get("/live").text                         # v5.154: the open session's card, the state a small word
        assert "NEW YORK QUICK-LOOK CARD" in page and f"{SYM} · BUY LIMIT" in page
        assert "SL HIT" in page and "not a fill record" in page and "ATR at writing" in page
    finally:
        _clean(db)
        db.close()
