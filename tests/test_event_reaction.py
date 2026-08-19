"""v4.24 — measure the macro channels, do not trade them.

Today's gold session (4356 → 4500 on hawkish FOMC minutes) is why this
table exists, and n=1 is why it is a RECORDER and not a rule. The
properties that make it safe to keep, and that these tests pin:

A. The yield leg is OPTIONAL. Missing US10Y never blocks a row, is never
   inferred from the dollar, and is labelled UNKNOWN rather than FLAT.
B. A rolled contract is not a calm market. `UST10Y_U6` is September 2026;
   when it rolls the symbol stops printing bars and nothing errors. A leg
   with no bars is UNKNOWN with a roll note — averaging it in as "flat"
   would poison every statistic built on this table.
C. No look-ahead. A row appears only after the last horizon has closed.
D. Recorded history is immutable and the recorder is idempotent.
E. The page leads with the SAMPLE, not a percentage. At n=3 the honest
   answer is "not enough evidence".
F. Nothing here decides anything — asserted structurally, not promised.
"""
from datetime import timedelta
from pathlib import Path

from app.models.user import utcnow

TF = "15m"


def _pre(db, symbol, when, n, first=100.0, tf=TF):
    """n flat bars ending on the bar immediately BEFORE the event, so the
    pre and post series never collide on the same timestamp."""
    minutes = {"5m": 5, "15m": 15}[tf]
    _mk_candles(db, symbol, when - timedelta(minutes=minutes * n), n,
                first=first, step=0.0, tf=tf)


def _mk_candles(db, symbol, start, n, first=100.0, step=0.0, tf=TF):
    """Bar range is PROPORTIONAL to price, because the deadband is ATR
    based. A fixed +/-0.5 range would give a 4.20 yield the same
    volatility as 4000 gold, and the deadband would swallow a real move —
    a fixture bug that looks exactly like a logic bug."""
    from app.models.trading import Candle

    minutes = {"5m": 5, "15m": 15}[tf]
    rng = abs(first) * 0.001
    for i in range(n):
        px = first + step * i
        db.add(Candle(symbol=symbol, tf=tf, ts=start + timedelta(minutes=minutes * i),
                      open=px, high=px + rng, low=px - rng, close=px, volume=100))
    db.commit()


def _event(db, title, when, symbols, actual=None, expected=None):
    from app.models.trading import EconomicEvent

    e = EconomicEvent(title=title, impact="high", currency="USD",
                      affected_symbols=symbols, event_time=when,
                      actual=actual, expected=expected)
    db.add(e)
    db.commit()
    return e


def _clean(db, *symbols):
    from app.models.trading import Candle, EconomicEvent, EventReaction

    for s in symbols:
        db.query(Candle).filter(Candle.symbol == s).delete()
    db.query(EventReaction).delete()
    db.query(EconomicEvent).filter(EconomicEvent.title.like("RX-%")).delete()
    db.commit()


# ------------------------------------------------------------------ A + core

def test_a_full_house_names_the_channel_that_explains_the_move(client):
    """Dollar down and yields down while gold rises: both channels agree,
    so the move is explained by DOLLAR+RATE rather than being a mystery."""
    from app.database import SessionLocal
    from app.services import reaction

    db = SessionLocal()
    _clean(db, "RXGOLD", "DXY", "US10Y")
    now = utcnow()
    when = now - timedelta(hours=4)
    _pre(db, "RXGOLD", when, 30, first=4000.0)                       # flat before
    _mk_candles(db, "RXGOLD", when, 8, first=4000.0, step=25.0)      # rips after
    _pre(db, "DXY", when, 30, first=105.0)
    _mk_candles(db, "DXY", when, 8, first=105.0, step=-0.4)          # dollar down
    _pre(db, "US10Y", when, 30, first=4.20)
    _mk_candles(db, "US10Y", when, 8, first=4.20, step=-0.05)        # yields down

    reaction.INVERSE_TO_DXY.add("RXGOLD")
    reaction.INVERSE_TO_Y10.add("RXGOLD")
    try:
        ev = _event(db, "RX-FOMC minutes", when, ["RXGOLD"],
                    actual="3.4%", expected="3.1%")
        assert reaction.record_reactions(db) >= 1
        from app.models.trading import EventReaction

        row = db.query(EventReaction).filter_by(event_id=ev.id, asset="RXGOLD").one()
        assert row.asset_dir == "UP"
        assert row.dxy_state == "OK" and row.dxy_dir == "DOWN"
        assert row.y10_state == "OK" and row.y10_dir == "DOWN"
        assert row.channel == "DOLLAR+RATE" and row.verdict == "AGREE"
        assert row.legs_used == "DXY+US10Y"
        # The surprise is the NUMBER, not an interpretation of it.
        assert row.surprise == "HIGHER" and "3.4%" in row.surprise_note
    finally:
        reaction.INVERSE_TO_DXY.discard("RXGOLD")
        reaction.INVERSE_TO_Y10.discard("RXGOLD")
        _clean(db, "RXGOLD", "DXY", "US10Y")
        db.close()


def test_a_missing_yield_leg_never_blocks_the_recorder(client):
    """A. The bot box's condition: if the feed does not answer, the column
    is UNKNOWN and the row is still written from dollar + asset."""
    from app.database import SessionLocal
    from app.models.trading import EventReaction
    from app.services import reaction

    db = SessionLocal()
    _clean(db, "RXSILVER", "DXY", "US10Y")
    now = utcnow()
    when = now - timedelta(hours=4)
    _pre(db, "RXSILVER", when, 30, first=60.0)
    _mk_candles(db, "RXSILVER", when, 8, first=60.0, step=0.6)
    _pre(db, "DXY", when, 30, first=105.0)
    _mk_candles(db, "DXY", when, 8, first=105.0, step=-0.4)
    # US10Y: no bars at all — the feed simply is not there.

    reaction.INVERSE_TO_DXY.add("RXSILVER")
    reaction.INVERSE_TO_Y10.add("RXSILVER")
    try:
        ev = _event(db, "RX-CPI", when, ["RXSILVER"])
        reaction.record_reactions(db)
        row = db.query(EventReaction).filter_by(event_id=ev.id).one()
        assert row.y10_state == "UNKNOWN"
        assert row.y10_dir == "UNKNOWN" and row.y10_base is None
        # NOT inferred from the dollar, and NOT called flat.
        assert row.y10_dir != "FLAT"
        # The row still carries a usable dollar verdict.
        assert row.dxy_state == "OK" and row.channel == "DOLLAR"
        assert row.legs_used == "DXY"
    finally:
        reaction.INVERSE_TO_DXY.discard("RXSILVER")
        reaction.INVERSE_TO_Y10.discard("RXSILVER")
        _clean(db, "RXSILVER", "DXY", "US10Y")
        db.close()


def test_a_rolled_contract_reads_unknown_not_flat(client):
    """B. The hazard the bot box flagged. `_U6` is September 2026: when a
    dated contract rolls, the old symbol stops printing and nothing
    errors. Bars that stop BEFORE the event must not be measured as a
    calm market — that is a lie that gets averaged into a statistic."""
    from app.database import SessionLocal
    from app.models.trading import EventReaction
    from app.services import reaction

    db = SessionLocal()
    _clean(db, "RXUS100", "DXY", "US10Y")
    now = utcnow()
    when = now - timedelta(hours=4)
    _pre(db, "RXUS100", when, 30, first=20000.0)
    _mk_candles(db, "RXUS100", when, 8, first=20000.0, step=30.0)
    _pre(db, "DXY", when, 30, first=105.0)
    _mk_candles(db, "DXY", when, 8, first=105.0, step=-0.4)
    # US10Y printed until three days before the event, then rolled: bars
    # exist in the table, but none anywhere near this window.
    _mk_candles(db, "US10Y", when - timedelta(days=3), 20, first=4.2)

    reaction.INVERSE_TO_DXY.add("RXUS100")
    reaction.INVERSE_TO_Y10.add("RXUS100")
    try:
        ev = _event(db, "RX-NFP", when, ["RXUS100"])
        reaction.record_reactions(db)
        row = db.query(EventReaction).filter_by(event_id=ev.id).one()
        assert row.y10_state == "UNKNOWN" and row.y10_dir != "FLAT"
        assert "roll" in row.y10_note.lower()
        # And the dollar leg, which DID print, still counts.
        assert row.dxy_state == "OK"
    finally:
        reaction.INVERSE_TO_DXY.discard("RXUS100")
        reaction.INVERSE_TO_Y10.discard("RXUS100")
        _clean(db, "RXUS100", "DXY", "US10Y")
        db.close()


def test_an_open_window_is_not_measured_early(client):
    """C. No look-ahead: an event whose final horizon has not closed yet
    produces no row at all, rather than a row from partial data."""
    from app.database import SessionLocal
    from app.models.trading import EventReaction
    from app.services import reaction

    db = SessionLocal()
    _clean(db, "RXFRESH", "DXY", "US10Y")
    now = utcnow()
    when = now - timedelta(minutes=20)        # 15m tf -> h3 is 60m
    _pre(db, "RXFRESH", when, 30, first=100.0)
    try:
        ev = _event(db, "RX-too soon", when, ["RXFRESH"])
        reaction.record_reactions(db)
        assert db.query(EventReaction).filter_by(event_id=ev.id).count() == 0
    finally:
        _clean(db, "RXFRESH", "DXY", "US10Y")
        db.close()


def test_the_recorder_is_idempotent_and_history_is_immutable(client):
    """D. Re-measuring is rewriting history, so the recorder skips what it
    already wrote, and the row itself refuses an edit."""
    import pytest

    from app.database import SessionLocal
    from app.models.trading import EventReaction, SnapshotImmutable
    from app.services import reaction

    db = SessionLocal()
    _clean(db, "RXIDEM", "DXY", "US10Y")
    now = utcnow()
    when = now - timedelta(hours=4)
    _pre(db, "RXIDEM", when, 30, first=100.0)
    _mk_candles(db, "RXIDEM", when, 8, first=100.0, step=2.0)
    try:
        ev = _event(db, "RX-idem", when, ["RXIDEM"])
        first = reaction.record_reactions(db)
        second = reaction.record_reactions(db)
        assert first == 1 and second == 0
        assert db.query(EventReaction).filter_by(event_id=ev.id).count() == 1

        row = db.query(EventReaction).filter_by(event_id=ev.id).one()
        row.verdict = "AGREE"
        with pytest.raises(SnapshotImmutable):
            db.commit()
        db.rollback()
    finally:
        _clean(db, "RXIDEM", "DXY", "US10Y")
        db.close()


def test_surprise_parses_feed_formats_and_stays_unknown_when_it_cannot(client):
    from app.models.trading import EconomicEvent
    from app.services.reaction import surprise_of

    def ev(actual, expected):
        return EconomicEvent(title="t", event_time=utcnow(),
                             actual=actual, expected=expected)

    assert surprise_of(ev("250K", "180K"))[0] == "HIGHER"
    assert surprise_of(ev("3.1%", "3.4%"))[0] == "LOWER"
    assert surprise_of(ev("2.0", "2.0"))[0] == "INLINE"
    # UNKNOWN stays UNKNOWN — a missing actual is not "no surprise".
    assert surprise_of(ev(None, "2.0"))[0] == "UNKNOWN"
    assert surprise_of(ev("pending", "2.0"))[0] == "UNKNOWN"


def test_the_page_leads_with_the_sample_not_a_percentage(user_client):
    """E. At a tiny n the page must say so, loudly, before any number that
    could be mistaken for a finding."""
    page = user_client.get("/event-reaction")
    assert page.status_code == 200
    assert "NOT ENOUGH EVIDENCE" in page.text or "LOW SAMPLE" in page.text
    assert "Nothing here decides anything" in page.text
    # The roll hazard is documented where someone will actually read it.
    assert "UST10Y_U6" in page.text


def test_recording_can_be_triggered_from_the_page(user_client):
    r = user_client.post("/event-reaction/record", follow_redirects=False)
    assert r.status_code == 303


# ------------------------------------------------------------------------ F

FORBIDDEN_IN_RECORDER = (
    "FREEZE", "HOLD_OR_FLIP", "def gate", "emergency_stop", "RiskManager",
    "place_order", "dispatch", "Signal(", "risk_manager",
)


def test_the_recorder_cannot_reach_a_decision(client):
    """F. Structural, not a promise. This table is evidence; the day it
    grows a gate is the day the Evidence Law stopped meaning anything."""
    src = Path("app/services/reaction.py").read_text()
    body = "".join("\n".join(
        ln for ln in src.splitlines() if not ln.strip().startswith("#")
    ).split('"""')[::2])
    hits = [p for p in FORBIDDEN_IN_RECORDER if p in body]
    assert not hits, (
        f"the reaction recorder grew a decision path: {hits}. It records "
        f"evidence. Promotion needs n>={30} and a validation split, and the "
        f"rule lives on the bot box, never here.")
