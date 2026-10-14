"""v5.143 — what the CPI print of 2026-10-14 12:30Z exposed, in law:

- a derived series is computed BY PERIOD, never by position: the NSA CPI
  index has no October 2025 row, and "12 rows back" across that gap was 13
  months back (3.52 % printed where 3.4 % was published);
- the newest print ≤ the reference period is this release's actual ONLY
  when it IS the reference period: an older print is `lagged_actual`,
  state SOURCE_LAG (or STALE by cadence), validated False, no z, no
  contribution — stale data never becomes a valid positive signal;
- one freshness rule for the platform (FRESH_DAYS and the series' own
  `fresh_days`), not a second table inside the engine;
- one observation per release instant per family in the reactions read
  model: sibling rows (m/m beside y/y) collapse, disagreeing signs are
  MIXED and sit in no bucket.
"""
from datetime import date, datetime, timedelta, timezone

from app.database import SessionLocal
from app.models.user import utcnow

UTC = timezone.utc


def test_derived_series_is_by_period_and_a_gap_yields_no_value():
    from app.services.macro_engine import derived_series

    idx = [(date(2025, m, 1), 300.0 + m) for m in range(6, 10)]            # Jun–Sep 2025
    idx += [(date(2025, 11, 1), 311.0), (date(2025, 12, 1), 312.0)]       # October 2025 MISSING
    idx += [(date(2026, m, 1), 320.0 + m) for m in range(1, 9)]           # Jan–Aug 2026
    yy = dict(derived_series(idx, "pct12", 1.0, "M"))
    assert abs(yy[date(2026, 7, 1)] - (327.0 / 307.0 - 1) * 100) < 1e-9   # July vs July, not vs June
    assert date(2026, 10, 1) not in yy                                     # no base → no value, not a wrong one
    mm = dict(derived_series(idx, "pct", 1.0, "M"))
    assert date(2025, 11, 1) not in mm and date(2025, 12, 1) in mm          # November has no exact prior period
    assert abs(mm[date(2026, 2, 1)] - (322.0 / 321.0 - 1) * 100) < 1e-9
    df = dict(derived_series(idx, "diff", 1.0, "M"))
    assert date(2025, 11, 1) not in df and abs(df[date(2026, 3, 1)] - 1.0) < 1e-9


def test_an_older_print_is_never_this_releases_actual(client):
    from app.models.trading import MacroObservation
    from app.services import macro_sources as src
    from app.services.macro_engine import indicator_facts

    now = datetime(2026, 10, 14, 13, tzinfo=UTC)            # 30 min after the September CPI printed
    db = SessionLocal()
    sid = src.SERIES["CPI"]["fred"]
    try:
        db.query(MacroObservation).filter_by(series=sid).delete()
        d = date(2023, 1, 1)
        v = 300.0
        for _ in range(44):                                  # Jan 2023 … Aug 2026: FRED has not published September
            db.add(MacroObservation(series=sid, period=d, value=v, source="FRED", first_seen_at=utcnow(), last_seen_at=utcnow()))
            d = (d.replace(day=28) + timedelta(days=4)).replace(day=1)
            v *= 1.003
        db.commit()
        f = indicator_facts(db, "CPI", {"title": "CPI m/m", "period": datetime(2026, 10, 14, 12, 30, tzinfo=UTC),
                                        "state": "NO_FIGURE", "previous": "0.4%", "expected": "0.6%", "actual": None}, now)
        assert f["state"] == src.SOURCE_LAG and f["actual"] is None and f["validated"] is False
        assert f["lagged_actual"] is not None and f["lagged_period"] == "2026-08-01"
        assert f["z"] is None and f["surprise_z"] is None and f["contribution"] is None
        assert "2026-08-01" in f["z_note"] and "not this release" in f["interpretation"]
        assert f["freshness"] == "FRESH"                     # 44 days: fresh by cadence, behind this release
        # the September release (for August) reads August as its actual: same period → RELEASED
        g = indicator_facts(db, "CPI", {"title": "CPI m/m", "period": datetime(2026, 9, 11, 12, 30, tzinfo=UTC),
                                        "state": "NO_FIGURE", "previous": "0.2%", "expected": "0.3%", "actual": None}, now)
        assert g["state"] in (src.RELEASED_WITH_ACTUAL, src.REVISED) and g["validated"] and g["actual_period"] == date(2026, 8, 1)
    finally:
        db.query(MacroObservation).filter_by(series=sid).delete()
        db.commit()
        db.close()


def test_one_freshness_rule_gdp_at_196_days_is_fresh_everywhere(client):
    from app.models.trading import MacroObservation
    from app.services import macro_sources as src
    from app.services.macro_engine import indicator_facts

    now = datetime(2026, 10, 14, tzinfo=UTC)
    db = SessionLocal()
    sid = src.SERIES["GDP"]["fred"]
    try:
        db.query(MacroObservation).filter_by(series=sid).delete()
        for i, q in enumerate([date(2024, 1, 1), date(2024, 4, 1), date(2024, 7, 1), date(2024, 10, 1), date(2025, 1, 1),
                               date(2025, 4, 1), date(2025, 7, 1), date(2025, 10, 1), date(2026, 1, 1), date(2026, 4, 1)]):
            db.add(MacroObservation(series=sid, period=q, value=2.0 + 0.1 * i, source="FRED", first_seen_at=utcnow(), last_seen_at=utcnow()))
        db.commit()
        f = indicator_facts(db, "GDP", {"title": "Final GDP q/q", "period": datetime(2026, 9, 30, 12, 30, tzinfo=UTC),
                                        "state": "NO_FIGURE", "previous": "1.5%", "expected": "2.0%", "actual": None}, now)
        assert f["freshness"] == "FRESH" and f["state"] in (src.RELEASED_WITH_ACTUAL, src.REVISED)
        assert f["actual_period"] == date(2026, 4, 1) and src.FRESH_DAYS["Q"] >= 196
    finally:
        db.query(MacroObservation).filter_by(series=sid).delete()
        db.commit()
        db.close()


def test_sibling_rows_collapse_to_one_observation_and_disagreement_is_mixed(client, monkeypatch):
    from app.models.trading import Candle, EconomicEvent, MacroReaction
    from app.services import macro_reactions as mr

    base = datetime(2017, 3, 10, 12, 30, tzinfo=UTC)         # a year no other test populates
    db = SessionLocal()
    sym = "SIBA"
    # release 1: m/m HIGHER, y/y LOWER → MIXED; release 2: both HIGHER → one HIGHER observation
    specs = [("CPI m/m SB1", base, "HIGHER"), ("CPI y/y SB1", base, "LOWER"),
             ("CPI m/m SB2", base + timedelta(days=28), "HIGHER"), ("CPI y/y SB2", base + timedelta(days=28), "HIGHER")]
    titles = [t for t, _, _ in specs]
    try:
        db.query(Candle).filter(Candle.symbol == sym).delete()
        db.query(EconomicEvent).filter(EconomicEvent.title.in_(titles)).delete(synchronize_session=False)
        db.commit()
        t, rows = base - timedelta(hours=3), []
        while t < base + timedelta(days=30):
            rows.append(Candle(symbol=sym, tf="15m", ts=t, open=100, high=100.2, low=99.8, close=100.1, volume=1, spread=0.1))
            t += timedelta(minutes=15)
        db.add_all(rows)
        signs = {}
        for title, when, sign in specs:
            e = EconomicEvent(title=title, impact="high", currency="USD", affected_symbols=["GOLD"],
                              expected="0.3%", previous="0.2%", actual="0.4%", event_time=when)
            db.add(e)
            signs[title] = sign
        db.commit()
        monkeypatch.setattr(mr, "_facts_for", lambda db_, e, now_: {
            "actual": 0.4 if signs[e.title] == "HIGHER" else 0.2, "consensus": 0.3, "previous": 0.2, "validated": True,
            "surprise_z": None, "measure": e.title.lower(), "period_kind": "m/m", "actual_source": "calendar feed"})
        res = mr.record_all(db, now=base + timedelta(days=40), lookback_days=60, assets=(sym,))
        assert res["written"] == 4
        stored = db.query(MacroReaction).filter(MacroReaction.asset == sym).all()
        assert all(r.overlap_n == 0 for r in stored)                       # siblings never overlap each other
        a = mr.analysis(db, sym, now=base + timedelta(days=40))
        assert a["n_clean"] == 4 and a["n_obs"] == 2 and a["sibling_collapsed"] == 2 and a["mixed"] == 1
        fam = next(f for f in a["families"] if f["family"] == "CPI")
        assert fam["n"] == 2 and fam["mixed"] == 1
        b = {x["sign"]: x for x in fam["buckets"]}
        assert b["HIGHER"]["all"]["n"] == 1 and b["HIGHER"]["events"] == 1 and b["LOWER"]["all"]["n"] == 0
    finally:
        db.query(Candle).filter(Candle.symbol == sym).delete()
        ids = [e.id for e in db.query(EconomicEvent).filter(EconomicEvent.title.in_(titles)).all()]
        if ids:
            db.query(MacroReaction).filter(MacroReaction.event_id.in_(ids)).delete(synchronize_session=False)
        db.query(EconomicEvent).filter(EconomicEvent.title.in_(titles)).delete(synchronize_session=False)
        db.commit()
        db.close()
