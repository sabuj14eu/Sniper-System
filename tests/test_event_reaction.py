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


# ------------------------------------------- G. the roll, end to end at ingest
#
# The bot box's design point, checked against what this repo ALREADY does
# rather than built a second time: candles arrive under the raw MT5 names
# (`UST10Y_U6`, `DXY_U6`) and must land on the logical names the recorder
# queries — and must KEEP landing there after September, when `_U6`
# becomes `_Z6`. An exact-match alias would silently stop matching and the
# recorder would write UNKNOWN legs forever with nothing raising.

H = {"X-Brain-Secret": "test-brain-secret"}


def test_raw_contract_names_land_on_the_logical_macro_symbols(client):
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    _clean(db, "DXY", "US10Y", "UST10Y", "US30Y")
    db.close()

    base = int(utcnow().timestamp()) // 900 * 900 - 900 * 30
    for raw, close in (("UST10Y_U6", 108.834), ("DXY_U6", 98.678)):
        bars = [{"ts": base + i * 900, "o": close, "h": close + 0.05,
                 "l": close - 0.05, "c": close, "v": 10} for i in range(5)]
        r = client.post("/webhooks/brain/candles", headers=H,
                        json={"symbol": raw, "tf": "15m", "candles": bars})
        assert r.status_code == 200

    db = SessionLocal()
    # 5.281: the T-note PRICE lands under its OWN logical name, never under the yield's
    assert db.query(Candle).filter_by(symbol="UST10Y", tf="15m").count() == 5
    assert db.query(Candle).filter_by(symbol="US10Y", tf="15m").count() == 0
    assert db.query(Candle).filter_by(symbol="DXY", tf="15m").count() == 5
    # The raw names must NOT also exist, or the recorder reads one row and
    # the chart reads another.
    assert db.query(Candle).filter_by(symbol="UST10Y_U6").count() == 0
    assert db.query(Candle).filter_by(symbol="DXY_U6").count() == 0
    db.close()


def test_the_september_roll_keeps_landing_on_the_same_symbol(client):
    """_U6 (September 2026) becomes _Z6 (December). Both must store as the
    same logical symbol, or the series silently splits at the roll."""
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    _clean(db, "DXY", "US10Y", "UST10Y")
    db.close()

    base = int(utcnow().timestamp()) // 900 * 900 - 900 * 40
    for raw, offset in (("DXY_U6", 0), ("DXY_Z6", 10), ("DXY_H7", 20)):
        bars = [{"ts": base + (offset + i) * 900, "o": 98.6, "h": 98.7,
                 "l": 98.5, "c": 98.6, "v": 10} for i in range(5)]
        assert client.post("/webhooks/brain/candles", headers=H,
                           json={"symbol": raw, "tf": "15m",
                                 "candles": bars}).status_code == 200

    db = SessionLocal()
    # One continuous series across three contract generations.
    assert db.query(Candle).filter_by(symbol="DXY", tf="15m").count() == 15
    db.close()


def test_the_bond_never_collides_with_the_dow(client):
    """UST30Y is the 30-YEAR BOND; US30 is the Dow. Sharing a row would
    average a bond into an equity index and nothing would look wrong."""
    from app.routers.webhooks import canonical_symbol

    assert canonical_symbol("UST30Y_U6") == "US30Y"
    assert canonical_symbol("US30") == "US30"
    assert canonical_symbol("UST10Y_U6") == "UST10Y"      # 5.281: the note price, its own name
    assert canonical_symbol("DXY_U6") == "DXY"
    assert canonical_symbol("DXY_Z6") == "DXY"


def test_a_macro_feed_that_stops_is_named_not_treated_as_calm(client):
    """The one silent failure prefix aliasing does NOT fix: a reporter
    that dies, or a contract delisted with no successor. From the table's
    side that is indistinguishable from a quiet market."""
    from app.database import SessionLocal
    from app.services.reaction import macro_feed_health

    db = SessionLocal()
    _clean(db, "DXY", "US10Y", "UST10Y")
    now = utcnow()
    # DXY printing normally; US10Y stopped six hours ago.
    _pre(db, "DXY", now, 4, first=98.6)
    _mk_candles(db, "US10Y", now - timedelta(hours=8), 4, first=108.8)
    try:
        health = {f["symbol"]: f for f in macro_feed_health(db, now=now)}
        # On a weekday both are judged; at the weekend both read CLOSED,
        # which is also correct and must not be reported as a fault.
        if health["DXY"]["market_open"]:
            assert health["DXY"]["state"] == "LIVE"
            assert health["US10Y"]["state"] == "STALE"
            assert "NOT a quiet market" in health["US10Y"]["note"]
        else:
            assert health["DXY"]["state"] == "CLOSED"
    finally:
        _clean(db, "DXY", "US10Y", "UST10Y")
        db.close()


def test_the_heartbeat_path_canonicalizes_too(client, user_client):
    """The reporter posts to /api/v1/heartbeat/candles, NOT the brain
    webhook — a different door, and the roll only stays free if this one
    aliases as well.

    Worth pinning precisely because the live evidence could not show it:
    the reporter currently sends the LOGICAL names, and
    canonical_symbol("DXY") is "DXY" whether the suffix stripping runs or
    not. The day anything posts a raw contract name here — a reporter
    change, a second agent, a manual backfill — this is what decides
    whether it joins the series or silently starts a new one.
    """
    from app.database import SessionLocal
    from app.models.trading import Candle

    db = SessionLocal()
    _clean(db, "DXY", "US10Y", "UST10Y")
    db.close()

    r = user_client.post("/api-access/keys/new",
                         data={"label": "reporter", "permissions": "write"},
                         follow_redirects=False)
    key = r.text.split("data-new-key>")[1].split("<")[0]
    h = {"Authorization": f"Bearer {key}"}

    base = int(utcnow().timestamp()) // 900 * 900 - 900 * 20
    for raw, tf in (("UST10Y_U6", "15m"), ("DXY_Z6", "15m")):
        bars = [{"ts": base + i * 900, "o": 100.0, "h": 100.1,
                 "l": 99.9, "c": 100.0, "v": 5} for i in range(4)]
        resp = user_client.post("/api/v1/heartbeat/candles", headers=h,
                                json={"symbol": raw, "tf": tf, "candles": bars})
        assert resp.status_code == 200, resp.text

    db = SessionLocal()
    assert db.query(Candle).filter_by(symbol="UST10Y", tf="15m").count() == 4
    assert db.query(Candle).filter_by(symbol="US10Y", tf="15m").count() == 0
    assert db.query(Candle).filter_by(symbol="DXY", tf="15m").count() == 4
    assert db.query(Candle).filter_by(symbol="UST10Y_U6").count() == 0
    assert db.query(Candle).filter_by(symbol="DXY_Z6").count() == 0
    _clean(db, "DXY", "US10Y", "UST10Y")
    db.close()


def test_a_blind_period_row_is_upgraded_not_left_wrong(client):
    """The consequence of the feed arriving LATE. A row measured before
    the macro feed existed says UNKNOWN — and once bars covering that same
    window are backfilled, the leg is genuinely measurable. Leaving it
    UNKNOWN would be a stale answer sitting next to the data that answers
    it, and would drag the coverage counters down forever.

    So a NEW row is written. The old one is never edited (immutability)
    and never deleted, and the read model counts the newest only — a
    double-counted event would inflate n, which the Evidence Law exists
    to prevent."""
    from app.database import SessionLocal
    from app.models.trading import EventReaction
    from app.services import reaction
    from app.services.reaction import reaction_stats

    db = SessionLocal()
    _clean(db, "RXBLIND", "DXY", "US10Y")
    now = utcnow()
    when = now - timedelta(hours=4)
    _pre(db, "RXBLIND", when, 30, first=100.0)
    _mk_candles(db, "RXBLIND", when, 8, first=100.0, step=2.0)
    # The blind period: the asset is stored, no macro feed exists yet.

    reaction.INVERSE_TO_DXY.add("RXBLIND")
    reaction.INVERSE_TO_Y10.add("RXBLIND")
    try:
        ev = _event(db, "RX-blind", when, ["RXBLIND"])
        assert reaction.record_reactions(db) == 1
        blind = db.query(EventReaction).filter_by(event_id=ev.id).one()
        assert blind.dxy_state == "UNKNOWN" and blind.y10_state == "UNKNOWN"

        # Re-running changes nothing while the feed is still absent.
        assert reaction.record_reactions(db) == 0

        # Now the feed arrives and backfills across that same window.
        _pre(db, "DXY", when, 30, first=105.0)
        _mk_candles(db, "DXY", when, 8, first=105.0, step=-0.4)
        _pre(db, "US10Y", when, 30, first=4.20)
        _mk_candles(db, "US10Y", when, 8, first=4.20, step=-0.05)

        assert reaction.record_reactions(db) == 1        # upgraded
        rows = (db.query(EventReaction).filter_by(event_id=ev.id)
                .order_by(EventReaction.created_at.asc()).all())
        assert len(rows) == 2
        assert rows[0].dxy_state == "UNKNOWN"            # history intact
        assert rows[1].dxy_state == "OK" and rows[1].y10_state == "OK"
        assert rows[1].channel == "DOLLAR+RATE"

        # …and it terminates: nothing left to upgrade.
        assert reaction.record_reactions(db) == 0

        # The read model counts the event ONCE, from the newest row.
        stats = reaction_stats(db, "RXBLIND")
        assert stats["n_total"] == 1 and stats["n_superseded"] == 1
        assert stats["dxy_coverage"] == 1 and stats["y10_coverage"] == 1
    finally:
        reaction.INVERSE_TO_DXY.discard("RXBLIND")
        reaction.INVERSE_TO_Y10.discard("RXBLIND")
        _clean(db, "RXBLIND", "DXY", "US10Y")
        db.close()
