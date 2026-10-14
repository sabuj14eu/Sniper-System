"""v5.151 — P0 data integrity, from Shyam's review of 2026-10-14:

1. point-in-time: a backtest at time T sees the vintage known at T — a
   revision first seen later is invisible, a period after T is an
   incorrect timestamp and never returned, an earlier period's first
   vintage is usable from its release time;
2. the recorder builds a release's facts at the release's own clock;
3. candle spreads are POINTS: cost = points × point size ÷ price, with the
   broker's digits when the reporter witnessed them (SILVER was 1000× too
   large, GOLD 100×);
4. duplicate calendar rows are one release; a release whose window has
   not closed is not a row; decision eligibility is its own word.
"""
from datetime import date, datetime, timedelta, timezone

from app.database import SessionLocal
from app.models.user import utcnow

H = {"X-Brain-Secret": "test-brain-secret"}
UTC = timezone.utc


def _obs(db, sid, period, value, first_seen, revision_of=None):
    from app.models.trading import MacroObservation

    o = MacroObservation(series=sid, period=period, value=value, source="FRED",
                         first_seen_at=first_seen, last_seen_at=first_seen, revision_of=revision_of)
    db.add(o)
    db.commit()
    return o


def test_a_backtest_sees_only_the_vintage_known_at_its_decision_time(client):
    from app.models.trading import MacroObservation
    from app.services import macro_sources as src
    from app.services.macro_engine import indicator_facts

    sid = src.SERIES["Unemployment Rate"]["fred"]
    T = datetime(2026, 10, 14, 12, tzinfo=UTC)
    db = SessionLocal()
    try:
        db.query(MacroObservation).filter_by(series=sid).delete()
        db.commit()
        for i, m in enumerate(range(1, 8)):                       # Jan–Jul 2026, first pull on Oct 1
            _obs(db, sid, date(2026, m, 1), 4.0 + 0.01 * i, T - timedelta(days=13))
        first = _obs(db, sid, date(2026, 8, 1), 4.3, T - timedelta(days=10))    # August, first vintage seen Oct 4
        _obs(db, sid, date(2026, 8, 1), 4.2, T - timedelta(days=1), revision_of=first.id)   # revised, seen Oct 13
        _obs(db, sid, date(2026, 11, 1), 9.9, T - timedelta(days=1))                        # an impossible future period
        rows, note = src.series_as_of(db, sid, T - timedelta(days=5), label="Unemployment Rate")
        assert [r.value for r in rows if r.period == date(2026, 8, 1)] == [4.3]          # the revision is not yet known
        assert note["hidden_revisions"] == 1 and note["future_periods"] == 1
        rows, _ = src.series_as_of(db, sid, T, label="Unemployment Rate")
        assert [r.value for r in rows if r.period == date(2026, 8, 1)] == [4.2]          # now it is
        assert all(r.period <= T.date() for r in rows)
        # a period the platform first saw on Oct 1 but which was RELEASED in early September:
        # usable at Sept 15 by release time (calendar-less: month end + 45 d → Oct 15 would NOT be;
        # with the calendar row it is)
        r = client.post("/webhooks/brain/news", headers=H, json={"events": [{
            "title": "Unemployment Rate PIT5151", "impact": "high", "currency": "USD", "affected_symbols": ["GOLD"],
            "event_time": datetime(2026, 9, 4, 12, 30, tzinfo=UTC).isoformat(), "actual": "", "previous": "4.2%", "forecast": "4.3%"}]})
        assert r.status_code == 200
        rows, note = src.series_as_of(db, sid, datetime(2026, 9, 15, tzinfo=UTC), label="Unemployment Rate")
        assert any(r.period == date(2026, 8, 1) and r.value == 4.3 for r in rows)        # first vintage, by release time
        assert note["release_timed"] >= 1
        rows, _ = src.series_as_of(db, sid, datetime(2026, 9, 3, tzinfo=UTC), label="Unemployment Rate")
        assert not any(r.period == date(2026, 8, 1) for r in rows)                         # the day before the release: unknown
        # the engine reads the same clock
        f = indicator_facts(db, "Unemployment Rate", {"title": "Unemployment Rate PIT5151", "period": datetime(2026, 9, 4, 12, 30, tzinfo=UTC),
                                                      "state": "NO_FIGURE", "previous": "4.2%", "expected": "4.3%", "actual": None},
                            now=datetime(2026, 9, 5, tzinfo=UTC))
        assert f["actual"] == 4.3 and f["pit"]["release_timed"] >= 1 and f["eligibility"].startswith(("ELIGIBLE", "NOT ELIGIBLE"))
        f2 = indicator_facts(db, "Unemployment Rate", {"title": "Unemployment Rate PIT5151", "period": datetime(2026, 9, 4, 12, 30, tzinfo=UTC),
                                                       "state": "NO_FIGURE", "previous": "4.2%", "expected": "4.3%", "actual": None}, now=T)
        assert f2["actual"] == 4.2                                                          # today's vintage, today
    finally:
        from app.models.trading import EconomicEvent
        db.query(MacroObservation).filter_by(series=sid).delete()
        db.query(EconomicEvent).filter(EconomicEvent.title == "Unemployment Rate PIT5151").delete()
        db.commit()
        db.close()


def test_spread_cost_is_points_times_point_size_for_gold_silver_us100(client):
    from app.services import instrument_specs as specs
    from app.services.macro_reactions import point_size

    db = SessionLocal()
    try:
        g, gsrc = point_size(db, "GOLD")
        s_, ssrc = point_size(db, "SILVER")
        u, usrc = point_size(db, "US100")
        assert g == 0.01 and s_ == 0.001 and u == 0.1
        # the broker-witnessed digits win over the table when a spec row exists
        specs.upsert(db, "SILVER", 1000.0, server="ICMarketsEU-Demo", broker_symbol="XAGUSD", digits=3, source="test-5151")
        s2, s2src = point_size(db, "SILVER")
        assert s2 == 0.001 and "broker digits=3" in s2src
        # regression: the costs a reader must see
        assert round(7 * g / 4330.0 * 100, 5) == 0.00162          # GOLD: 7 pts = $0.07 on 4330
        assert round(25 * s_ / 64.0 * 100, 5) == 0.03906          # SILVER: 25 pts = $0.025 on 64 — not 39 %
        assert round(12 * u / 27480.0 * 100, 5) == 0.00437        # US100: 12 pts = 1.2 index points
    finally:
        from app.models.trading import InstrumentSpec
        db.query(InstrumentSpec).filter(InstrumentSpec.source == "test-5151").delete()
        db.commit()
        db.close()


def test_recorder_uses_the_release_time_vintage_and_converts_spread(client, monkeypatch):
    from app.models.trading import Candle, EconomicEvent, MacroReaction
    from app.services import macro_reactions as mr

    base = datetime(2016, 5, 6, 12, 30, tzinfo=UTC)          # a year no other test populates
    db = SessionLocal()
    sym = "PIT5151"
    title = "CPI m/m PIT5151"
    try:
        db.query(Candle).filter(Candle.symbol == sym).delete()
        db.query(EconomicEvent).filter(EconomicEvent.title == title).delete()
        db.commit()
        t, rows = base - timedelta(hours=3), []
        while t < base + timedelta(hours=6):
            rows.append(Candle(symbol=sym, tf="1m", ts=t, open=100, high=100.2, low=99.8, close=100.1, volume=1, spread=7.0))
            t += timedelta(minutes=1)
        db.add_all(rows)
        e = EconomicEvent(title=title, impact="high", currency="USD", affected_symbols=["GOLD"],
                          expected="0.3%", previous="0.2%", actual="", event_time=base)
        db.add(e)
        db.commit()
        seen = {}

        def facts(db_, ev, now_):
            seen["now"] = now_
            return {"actual": 0.4, "consensus": 0.3, "previous": 0.2, "validated": True, "surprise_z": None,
                    "measure": "cpi m/m", "period_kind": "m/m", "actual_source": "test"}
        monkeypatch.setattr(mr, "_facts_for", facts)
        res = mr.record_all(db, now=base + timedelta(days=3), lookback_days=10, assets=(sym,))
        assert res["written"] == 1
        assert seen["now"] == base + timedelta(minutes=mr.WINDOW_MIN + mr.SETTLE_MIN)     # the release's clock, not today's
        row = db.query(MacroReaction).filter(MacroReaction.asset == sym).one()
        assert row.spread_pre == 7.0                                                       # stored raw, in points
        # a second post of the same calendar row is ONE release (±30 min dedupe) and one reaction row
        r = client.post("/webhooks/brain/news", headers=H, json={"events": [{
            "title": title, "impact": "high", "currency": "USD", "affected_symbols": ["GOLD"],
            "event_time": (base + timedelta(minutes=1)).isoformat(), "actual": "", "previous": "0.2%", "forecast": "0.3%"}]})
        assert r.status_code == 200
        assert db.query(EconomicEvent).filter(EconomicEvent.title == title).count() == 1
        res2 = mr.record_all(db, now=base + timedelta(days=3), lookback_days=10, assets=(sym,))
        assert res2["written"] == 0 and db.query(MacroReaction).filter(MacroReaction.asset == sym).count() == 1
        # a release whose window has not closed is counted apart and never a row
        e2 = EconomicEvent(title=title + " B", impact="high", currency="USD", affected_symbols=["GOLD"],
                           expected="0.3%", previous="0.2%", actual="", event_time=base + timedelta(days=3) - timedelta(minutes=30))
        db.add(e2)
        db.commit()
        res3 = mr.record_all(db, now=base + timedelta(days=3), lookback_days=10, assets=(sym,))
        assert res3["window_open"] >= 1 and db.query(MacroReaction).filter(MacroReaction.asset == sym).count() == 1
    finally:
        db.query(Candle).filter(Candle.symbol == sym).delete()
        ids = [x.id for x in db.query(EconomicEvent).filter(EconomicEvent.title.in_((title, title + " B"))).all()]
        if ids:
            db.query(MacroReaction).filter(MacroReaction.event_id.in_(ids)).delete(synchronize_session=False)
        db.query(EconomicEvent).filter(EconomicEvent.title.in_((title, title + " B"))).delete(synchronize_session=False)
        db.commit()
        db.close()


def test_the_board_counts_eligibility_apart_and_the_page_shows_it(client, user_client):
    from app.services.macro_engine import board

    db = SessionLocal()
    try:
        b = board(db)
        el = b["eligibility"]
        assert el["total"] == len(b["indicators"]) and 0 <= el["eligible"] <= el["total"]
        assert all(str(f["eligibility"]).startswith(("ELIGIBLE", "NOT ELIGIBLE:")) for f in b["indicators"])
    finally:
        db.close()
    page = user_client.get("/macro").text
    assert "DECISION ELIGIBILITY" in page and "eligible to score" in page
