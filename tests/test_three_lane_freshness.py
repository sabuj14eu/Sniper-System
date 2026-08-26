"""v4.78 — the three-lane page under the same laws as everything else.

Shyam: "it was not error free maybe." He was right, twice:
- SILVER and US30 both showed `LH/LL-SELL: n=14 · exp -1.00R` — the SAME
  pooled cell (keyed structure×direction only, no symbol) rendered
  beside each symbol as if it were that symbol's own history. The pool
  stays (samples are tiny) but is now labelled "(ALL symbols pooled)"
  with the per-symbol cut carried beside it — A SPLIT SAMPLE IS A
  SMALLER SAMPLE, and CANNOT SEPARATE renders when the cut is empty;
- a 17h-old AI round sat in a table titled "Live market opportunities"
  with bare levels. STALE SIGNAL ≠ current opportunity: past the 12h
  lifecycle the AI cell is EXPIRED (levels are history), and an expired
  AI call no longer holds an otherwise-quiet asset on the board at all.
"""
from datetime import timedelta

from app.database import SessionLocal
from app.models.trading import DecisionRecord
from app.models.user import utcnow


def _round(db, symbol, hours_old, decision="BUY", auto_r=None):
    r = DecisionRecord(
        symbol=symbol, session="ASIA",
        created_at=utcnow() - timedelta(hours=hours_old),
        context={}, bot_call={},
        ai_call={"decision": decision, "entry": 100.0, "sl": 99.0,
                 "tp1": 102.0},
        auto_call={"decision": decision, "structure": "HH/HL"},
    )
    if auto_r is not None:
        r.auto_r = auto_r
        r.evaluated_at = utcnow()
    db.add(r)
    return r


def _clean(db, *symbols):
    db.query(DecisionRecord).filter(
        DecisionRecord.symbol.in_(symbols)).delete(synchronize_session=False)
    db.commit()


def test_fresh_ai_round_is_live_with_its_age_and_expired_one_is_off_the_board(user_client):
    db = SessionLocal()
    try:
        _clean(db, "GOLD")
        _round(db, "GOLD", hours_old=1)
        db.commit()
        r = user_client.get("/three-lane")
        assert r.status_code == 200
        # fresh: the live row renders, and it carries its age
        assert "RESEARCH" in r.text and "h ago" in r.text

        _clean(db, "GOLD")
        _round(db, "GOLD", hours_old=17)
        db.commit()
        r = user_client.get("/three-lane")
        # expired + no other lane active = all-quiet: the live row is
        # GONE (the AI session-call history block below still shows the
        # round, which is that block's job)
        assert "RESEARCH" not in r.text
    finally:
        _clean(db, "GOLD")
        db.close()


def test_setup_history_carries_the_per_symbol_cut():
    from app.routers.intel import auto_setup_history

    db = SessionLocal()
    try:
        _clean(db, "SILVER", "US30")
        _round(db, "SILVER", 1, auto_r=-1.0)
        _round(db, "US30", 1, auto_r=-1.0)
        db.commit()
        hist = auto_setup_history(db)
        cell = hist["HH/HL-BUY"]
        # the pool counts both symbols…
        assert cell["scored"] == 2 and cell["expectancy"] == -1.0
        # …and the per-symbol cut exists so the page can say BOTH numbers
        # instead of implying the pool is one symbol's own history
        assert cell["by_symbol"]["SILVER"] == [-1.0]
        assert cell["by_symbol"]["US30"] == [-1.0]
    finally:
        _clean(db, "SILVER", "US30")
        db.close()
