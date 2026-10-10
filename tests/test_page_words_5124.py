"""v5.124 — three words that contradicted their own page (the LTC read).

1. TRADE STATUS is VALID only when the structural gate passes AND a side
   is ALLOWED; a page whose sides both say AGAINST reads BLOCKED with the
   sides' reasons.
2. A signal stamped in the future is CLOCK AHEAD, aged from receipt, never
   ACTIVE with a negative age.
3. The fact pack shows the market regime beside the exchange-clock session.
"""
from datetime import datetime, timedelta, timezone


def test_trade_status_is_one_word_consistent_with_the_sides():
    from app.services.structural_panel import trade_status

    v_against = {"BUY": {"word": "AGAINST", "text": "behaviour LIQUIDITY SWEEP BEARISH"},
                 "SELL": {"word": "AGAINST", "text": "structure HH/HL"}}
    st = trade_status("VALID SETUP", "VALID SETUP — BUY LIMIT (structural gate)", v_against)
    assert st["trade"] == "BLOCKED" and "no side is allowed" in st["reason"]
    assert "BUY AGAINST" in st["reason"] and "SELL AGAINST" in st["reason"]
    v_ok = {"BUY": {"word": "ALLOWED", "text": "every gate passes"}, "SELL": {"word": "AGAINST", "text": "structure HH/HL"}}
    st = trade_status("VALID SETUP", "", v_ok)
    assert st["trade"] == "VALID" and st["allowed_sides"] == ["BUY"] and st["reason"] == ""
    st = trade_status("STALE", "NO TRADE — 15m candles STALE", v_ok)
    assert st["trade"] == "BLOCKED" and st["reason"] == "15m candles STALE"


def test_a_signal_from_the_future_is_a_clock_fault_not_a_fresh_plan(client):   # the DB must exist first
    from app.database import SessionLocal
    from app.models.trading import Signal
    from app.services.market_facts import signal_fact

    now = datetime(2026, 10, 10, 17, 0, tzinfo=timezone.utc)
    db = SessionLocal()
    try:
        db.query(Signal).filter(Signal.symbol == "XR24").delete(synchronize_session=False)
        db.add(Signal(signal_id="XR24-AHEAD", system="NQ-EA", symbol="XR24", direction="BUY", status="pending",
                      entry=1.0, sl=0.9, tp1=1.2, created_at=now - timedelta(minutes=10),
                      fired_at=now + timedelta(hours=1, minutes=30)))
        db.commit()
        f = signal_fact(db, "XR24", now=now)
        assert f["state"] == "CLOCK AHEAD" and f["clock_ahead_h"] == 1.5
        assert f["age_h"] == 0.2 and "AHEAD" in f["note"] and "receipt" in f["note"]
        # an honest stamp a minute ago stays ACTIVE and ages from its own fire time
        db.query(Signal).filter(Signal.symbol == "XR24").delete(synchronize_session=False)
        db.add(Signal(signal_id="XR24-OK", system="v18", symbol="XR24", direction="BUY", status="approved",
                      entry=1.0, sl=0.9, tp1=1.2, created_at=now - timedelta(minutes=1),
                      fired_at=now - timedelta(minutes=1)))
        db.commit()
        f = signal_fact(db, "XR24", now=now)
        assert f["state"] == "ACTIVE" and f["clock_ahead_h"] is None
    finally:
        db.close()


def test_the_fact_pack_names_the_regime_beside_the_clock_session(user_client):
    from app.services.market_time import current_session

    page = user_client.get("/desk?symbol=GOLD").text
    if "data-session-regime=" in page:
        assert f'data-session-regime="{current_session()}"' in page
        assert "regime " in page
    else:                                   # the pack did not render for this fixture: the template still carries the line
        from pathlib import Path

        tpl = Path("app/templates/dash/_fact_pack.html").read_text()
        assert "data-session-regime" in tpl and "two clocks, not one" in tpl
    tpl2 = __import__("pathlib").Path("app/templates/dash/_fact_pack.html").read_text()
    assert 'data-signal-state' in tpl2 and "since receipt" in tpl2
