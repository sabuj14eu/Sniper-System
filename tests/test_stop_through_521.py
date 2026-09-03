"""v5.21 — a stop that did not fire is not a stop.

The ETH and GOLD chart pages showed an orphan position with the closed
price BEYOND its broker stop, filed under EXIT_WARNING with the words
"the hard invalidation is close". It had traded. The honest state is
that the row's claim to be open is what is in question.
"""
from datetime import datetime, timedelta, timezone

from tests.test_position_direction_519 import _candles, _open, _uid


def _assess(client, sym, side, sl, price):
    from app.database import SessionLocal
    from app.models.trading import Trade
    from app.services.mgmt import assess_position

    _candles(client, sym, base=price)
    _open(sym, side, f"{sym}-1", sl=sl, entry=price + (20 if side == "BUY" else -20))
    db = SessionLocal()
    try:
        t = db.query(Trade).filter_by(symbol=sym).first()
        out = assess_position(db, t)
        # Leave nothing open: the session DB is shared and another test
        # counts EVERY open position's journal line (found the hard way).
        t.status = "closed"
        db.commit()
        return out
    finally:
        db.close()


def test_a_buy_whose_price_closed_below_its_stop_is_stop_through(client):
    # BUY entry 4420, stop 4410 (risk 10), price 4400: 100% beyond the stop
    m = _assess(client, "STB", "BUY", sl=4410.0, price=4400.0)
    assert m["state"] == "STOP_THROUGH" and m["action"] == "EXIT"
    assert any("BEYOND the broker stop" in w for w in m["why"])
    assert any("verify the ticket in MT5" in w for w in m["why"])
    assert not any("is close" in w for w in m["why"])


def test_a_sell_whose_price_closed_above_its_stop_is_stop_through(client):
    # SELL entry 4380, stop 4390 (risk 10), price 4400
    m = _assess(client, "STS", "SELL", sl=4390.0, price=4400.0)
    assert m["state"] == "STOP_THROUGH"


def test_most_of_the_way_is_still_a_warning_not_through(client):
    # BUY entry 4420, stop 4400 (risk 20), price 4408: 60% of the way
    m = _assess(client, "STW", "BUY", sl=4400.0, price=4408.0)
    assert m["state"] == "WARNING" and m["action"] == "EXIT_WARNING"


def test_the_state_is_in_the_fixed_vocabulary():
    from app.services.mgmt import MGMT_ACTIONS, POSITION_STATES

    assert "STOP_THROUGH" in POSITION_STATES
    assert "EXIT" in MGMT_ACTIONS          # no new action was invented
