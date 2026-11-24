"""v5.228 — the reaction recorder asks before it measures, and WRITES THE SAME ROWS.

On the box (24 Nov) `reaction.record_reactions` took 204 s of a 332 s sweep: it measured every (event, asset) of
thirty days on every round and then, finding the row already stored, wrote nothing. It is an outcome recorder,
so the only acceptable change is one that cannot alter a row. Three tests:

  1. THE IMPLICATION, exhaustively. For every combination of stored and fresh leg states and both kinds of stored
     yield base: if `_upgraded_legs` would supersede the row, then `_legs_that_could_change` names a leg — so a row
     it names no leg for is never one the old loop would have written.
  2. THE WINDOW. The bar window the skip reads is not narrower than the one `_leg` reads, on either timeframe.
  3. THE OLD LOOP BESIDE THE NEW ONE, on the same tables: a complete row, a blind row whose feed is still absent,
     a blind row whose feed has arrived, a pair never recorded, an open window. Same rows written; fewer measured.
"""
import itertools
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.models.user import utcnow
from tests.test_event_reaction import _clean, _event, _mk_candles, _pre

STATES = ("OK", "CONVERTED", "UNKNOWN", "PARTIAL", "NOTE_PRICE", "", "SOMETHING_NEW")


def test_no_row_the_old_loop_would_supersede_is_ever_skipped():
    from app.services import reaction as rx

    seen_upgrade = seen_skip = 0
    for s_dxy, s_y10, f_dxy, f_y10, y_base in itertools.product(STATES, STATES, STATES, STATES, (4.2, 108.5, None)):
        stored = SimpleNamespace(dxy_state=s_dxy, y10_state=s_y10, y10_base=y_base)
        fresh = SimpleNamespace(dxy_state=f_dxy, y10_state=f_y10, y10_base=y_base)
        gained = rx._upgraded_legs(stored, fresh)
        could = rx._legs_that_could_change(stored)
        if gained:
            seen_upgrade += 1
            assert could, (s_dxy, s_y10, f_dxy, f_y10, y_base, gained)
            # … and the leg that gained is one the skip would have looked for bars of
            for g in gained:
                assert (rx.DXY if g.startswith("DXY") else rx.Y10) in could, (g, could)
        if not could:
            seen_skip += 1
            assert not gained
    assert seen_upgrade > 100 and seen_skip > 100            # both sides of the implication were really exercised


def test_the_window_the_skip_reads_is_never_narrower_than_the_one_a_leg_reads():
    from app.services import reaction as rx

    for tf, (_h1, h2, _h3) in rx.HORIZONS_BY_TF.items():
        assert max(240, h2 * 8) <= rx.LEG_WINDOW_BEFORE_MIN, tf       # `_leg`: start = when − max(240, h_min × 8)
        assert h2 + 5 <= rx.LEG_WINDOW_AFTER_MIN, tf                  # `_leg`: end = when + h_min + 5
    assert set(rx.PREFERRED_TFS) == set(rx.HORIZONS_BY_TF)            # every timeframe a leg can be read on
    now = utcnow()
    times = [now - timedelta(minutes=rx.LEG_WINDOW_BEFORE_MIN), now + timedelta(minutes=rx.LEG_WINDOW_AFTER_MIN)]
    assert rx._has_bar_near(times[:1], now) and rx._has_bar_near(times[1:], now)          # both edges are inside
    assert not rx._has_bar_near([now - timedelta(minutes=rx.LEG_WINDOW_BEFORE_MIN + 1)], now)
    assert not rx._has_bar_near([now + timedelta(minutes=rx.LEG_WINDOW_AFTER_MIN + 1)], now)
    assert not rx._has_bar_near([], now)


def _old_loop(db, now):
    """`record_reactions` as it stood until 5.227, measuring every pair — returning what it WOULD write."""
    from app.models.trading import EconomicEvent, EventReaction
    from app.services import reaction as rx

    events = (db.query(EconomicEvent).filter(EconomicEvent.event_time <= now,
                                             EconomicEvent.event_time >= now - timedelta(days=30))
              .order_by(EconomicEvent.event_time.asc()).all())
    out, measured = [], 0
    for ev in events:
        for asset in (ev.affected_symbols or []):
            if asset in rx.NOT_AN_ASSET:
                continue
            stored = (db.query(EventReaction).filter_by(event_id=ev.id, asset=asset, ruleset=rx.RULESET)
                      .order_by(EventReaction.created_at.desc()).first())
            measured += 1
            row = rx.measure_event(db, ev, asset, now=now)
            if row is None:
                continue
            if stored is not None and not rx._upgraded_legs(stored, row):
                continue
            out.append(row)
    return out, measured


FIELDS = ("event_id", "asset", "tf_used", "asset_base", "asset_h1", "asset_h2", "asset_h3", "asset_dir", "dxy_base",
          "dxy_h2", "dxy_dir", "dxy_state", "y10_base", "y10_h2", "y10_dir", "y10_state", "channel", "verdict",
          "legs_used", "surprise", "ruleset")


def _key(row):
    return tuple(getattr(row, f) for f in FIELDS)


def test_the_old_loop_and_the_new_one_write_the_same_rows_and_the_new_one_measures_fewer(client, monkeypatch):
    from app.database import SessionLocal
    from app.models.trading import EconomicEvent, EventReaction
    from app.services import reaction as rx

    db = SessionLocal()
    assets = ("RXS_FULL", "RXS_BLIND", "RXS_LATE", "RXS_NEVER", "RXS_OPEN")
    _clean(db, *assets, "DXY", "US10Y")
    # This test compares WHOLE passes, so no other event may sit in its thirty days: it runs on a Wednesday of
    # 2021, where neither the seed nor any other test puts one. Nothing of theirs is deleted.
    now = datetime(2021, 3, 10, 12, 0, tzinfo=timezone.utc)
    assert db.query(EconomicEvent).filter(EconomicEvent.event_time <= now,
                                          EconomicEvent.event_time >= now - timedelta(days=31)).count() == 0
    t_full, t_blind, t_late = now - timedelta(days=3), now - timedelta(days=2), now - timedelta(days=1)
    for sym in assets:
        rx.INVERSE_TO_DXY.add(sym)
        rx.INVERSE_TO_Y10.add(sym)
    try:
        # FULL: asset and both macro legs stored around its event → a complete row
        for sym, first, step in (("RXS_FULL", 100.0, 2.0), ("DXY", 105.0, -0.4), ("US10Y", 4.20, -0.05)):
            _pre(db, sym, t_full, 30, first=first)
            _mk_candles(db, sym, t_full, 8, first=first, step=step)
        # BLIND: the asset only; no macro bar anywhere near its event, now or later
        _pre(db, "RXS_BLIND", t_blind, 30)
        _mk_candles(db, "RXS_BLIND", t_blind, 8, step=2.0)
        # LATE: the asset only for now — its macro bars arrive after the first pass
        _pre(db, "RXS_LATE", t_late, 30)
        _mk_candles(db, "RXS_LATE", t_late, 8, step=2.0)
        _event(db, "RX-skip full", t_full, ["RXS_FULL", "DXY"])
        _event(db, "RX-skip blind", t_blind, ["RXS_BLIND"])
        _event(db, "RX-skip late", t_late, ["RXS_LATE"])
        _event(db, "RX-skip never", t_blind, ["RXS_NEVER"])                       # an asset with no candles at all
        _pre(db, "RXS_OPEN", now, 30)
        _event(db, "RX-skip open", now - timedelta(minutes=5), ["RXS_OPEN"])      # its window has not closed

        calls = []
        real = rx.measure_event
        monkeypatch.setattr(rx, "measure_event", lambda d, ev, asset, now=None: (calls.append(asset), real(d, ev, asset, now=now))[1])

        # PASS 1 — nothing stored yet: both loops measure every pair and write the same three rows
        want, old_measured = _old_loop(db, now)
        calls.clear()
        assert rx.record_reactions(db, now=now) == len(want) == 3
        assert len(calls) == old_measured == 5
        got = db.query(EventReaction).order_by(EventReaction.id).all()
        assert sorted(map(_key, got)) == sorted(map(_key, want))
        by_asset = {r.asset: r for r in got}
        assert by_asset["RXS_FULL"].dxy_state == by_asset["RXS_FULL"].y10_state == "OK"
        assert by_asset["RXS_BLIND"].dxy_state == by_asset["RXS_LATE"].y10_state == "UNKNOWN"

        # PASS 2 — nothing new: the old loop measures all five to write nothing; the new one measures two
        want, old_measured = _old_loop(db, now)
        calls.clear()
        assert want == [] and old_measured == 5
        assert rx.record_reactions(db, now=now) == 0
        assert sorted(calls) == ["RXS_NEVER", "RXS_OPEN"]          # never recorded: still asked every pass, as before
        assert "RXS_FULL" not in calls and "RXS_BLIND" not in calls and "RXS_LATE" not in calls

        # PASS 3 — the macro feed arrives for the LATE event only: both loops supersede that one row, identically
        for sym, first, step in (("DXY", 105.0, -0.4), ("US10Y", 4.20, -0.05)):
            _pre(db, sym, t_late, 30, first=first)
            _mk_candles(db, sym, t_late, 8, first=first, step=step)
        want, old_measured = _old_loop(db, now)
        calls.clear()
        assert len(want) == 1 and want[0].asset == "RXS_LATE" and old_measured == 5
        assert rx.record_reactions(db, now=now) == 1
        assert sorted(calls) == ["RXS_LATE", "RXS_NEVER", "RXS_OPEN"]         # the blind row with no bars is NOT measured
        newest = (db.query(EventReaction).filter_by(asset="RXS_LATE").order_by(EventReaction.id.desc()).first())
        assert _key(newest) == _key(want[0]) and newest.dxy_state == newest.y10_state == "OK"
        assert db.query(EventReaction).filter_by(asset="RXS_LATE").count() == 2          # the blind row is kept

        # PASS 4 — it terminates, and now the old loop and the new one agree on "nothing" again
        want, _ = _old_loop(db, now)
        calls.clear()
        assert want == [] and rx.record_reactions(db, now=now) == 0
        assert sorted(calls) == ["RXS_NEVER", "RXS_OPEN"]
    finally:
        for sym in assets:
            rx.INVERSE_TO_DXY.discard(sym)
            rx.INVERSE_TO_Y10.discard(sym)
        db.rollback()
        _clean(db, *assets, "DXY", "US10Y")            # candles of these symbols, every reaction row, the RX- events
        db.close()
