"""v5.140 — what the first verified pipeline run and the first backfill taught.

- ADP's official series is in PERSONS (scale 0.001 → K); the weekly ADP
  preliminary row is its own label with no official series;
- ForexFactory's CPI y/y is NOT seasonally adjusted: CPIAUCNS / CPILFENS;
- the previous reading is the EXACT prior period, never the row before in
  the store (UMich on FRED lags a month);
- a speech, a testimony, a press conference or an auction is not a release:
  it records nothing and rows written for one are pruned, counted.
"""
from datetime import date, datetime, timedelta, timezone

from app.database import SessionLocal
from app.models.user import utcnow

UTC = timezone.utc


def test_adp_is_persons_and_the_weekly_row_is_its_own_label():
    from app.services.macro_engine import INDICATORS, derived_series
    from app.services.macro_scorecard import CATEGORIES, _match
    from app.services.macro_sources import SERIES

    spec = SERIES["ADP Employment"]
    assert spec["scale"] == 0.001 and spec["unit"] == "K"
    raw = [(date(2026, 7, 1), 132_853_000.0), (date(2026, 8, 1), 132_889_000.0)]
    assert derived_series(raw, "diff", spec["scale"]) == [(date(2026, 8, 1), 36.0)]      # +36K, not +36,000K
    assert SERIES["ADP Weekly"]["fred"] is None and "ADP Weekly" in INDICATORS
    pats = {c: p for c, p in CATEGORIES}
    assert [_match("ADP Weekly Employment Change", p)[0] for p in pats.values() if _match("ADP Weekly Employment Change", p)] == ["ADP Weekly"]
    assert [_match("ADP Non-Farm Employment Change", p)[0] for p in pats.values() if _match("ADP Non-Farm Employment Change", p)] == ["ADP Employment"]


def test_yoy_inflation_reads_the_not_seasonally_adjusted_series():
    from app.services.macro_sources import SERIES, all_fred_ids

    assert SERIES["CPI YoY"]["fred"] == "CPIAUCNS" and SERIES["CPI YoY"]["bls"] == "CUUR0000SA0"
    assert SERIES["CPI Core YoY"]["fred"] == "CPILFENS" and SERIES["CPI Core YoY"]["bls"] == "CUUR0000SA0L1E"
    assert SERIES["CPI"]["fred"] == "CPIAUCSL"                                          # m/m stays SA
    ids = [f for f, _, _ in all_fred_ids()]
    assert "CPIAUCNS" in ids and "CPILFENS" in ids and len(ids) == len(set(ids))


def test_the_previous_reading_is_the_exact_prior_period(client):
    from app.models.trading import MacroObservation
    from app.services.macro_engine import indicator_facts, prior_period

    assert prior_period("M", date(2026, 9, 1)) == date(2026, 8, 1)
    assert prior_period("Q", date(2026, 1, 1)) == date(2025, 10, 1)
    assert prior_period("W", date(2026, 10, 3)) == date(2026, 9, 26)
    sid = "UMCSENT"
    now = datetime(2026, 10, 14, tzinfo=UTC) - timedelta(days=1600)
    db = SessionLocal()
    try:
        db.query(MacroObservation).filter_by(series=sid).delete()
        # a source that lags: July and August stored, September absent
        for d, v in ((date(now.year, 7, 1), 55.2), (date(now.year, 8, 1), 51.7)):
            db.add(MacroObservation(series=sid, period=d, value=v, source="FRED",
                                    first_seen_at=utcnow(), last_seen_at=utcnow()))
        db.commit()
        release = datetime(now.year, 10, 10, 14, tzinfo=UTC)          # October prelim: September's is the reference
        f = indicator_facts(db, "UMich Consumer Sentiment",
                            {"title": "Prelim UoM Consumer Sentiment", "period": release, "state": "NO_FIGURE",
                             "previous": "47.8", "expected": "48.0", "actual": None},
                            now=release + timedelta(days=1))
        # v5.143 — the October prelim describes OCTOBER (lag_days −31); the series
        # newest is August, so the August print is NOT this release's actual: it is
        # shown as lagged_actual with its period, the state is SOURCE_LAG, nothing
        # is scored and no "previous" from a different month is compared
        assert f["actual"] is None and f["state"] == "SOURCE_LAG"
        assert f["lagged_actual"] == 51.7 and f["lagged_period"] == date(now.year, 8, 1).isoformat()
        assert f["previous"] == 47.8 and f["previous_source"] == "calendar"          # the calendar's own
        assert f["revision"] is None and f["contribution"] is None
    finally:
        db.query(MacroObservation).filter_by(series=sid).delete()
        db.commit()
        db.close()


def test_speeches_are_not_releases_and_rows_for_them_are_pruned(client):
    from app.models.trading import EconomicEvent, MacroReaction
    from app.services.macro_reactions import RULE, family_of, prune_non_releases

    for t in ("FOMC Member Barkin Speaks", "Fed Chair Powell Testifies", "FOMC Press Conference", "10-y Bond Auction"):
        assert family_of(t) is None, t
    for t in ("FOMC Statement", "Federal Funds Rate", "FOMC Meeting Minutes"):
        assert family_of(t) == "FOMC", t
    db = SessionLocal()
    try:
        e = EconomicEvent(title="FOMC Member Test Speaks ZW1", impact="low", currency="USD", affected_symbols=[],
                          event_time=datetime(2026, 1, 5, 17, tzinfo=UTC))
        db.add(e)
        db.commit()
        db.add(MacroReaction(ruleset=RULE, event_id=e.id, event_title=e.title, family="FOMC", release_at=e.event_time,
                             asset="GOLD", tf_used="1m", base_price=100.0))
        db.commit()
        assert prune_non_releases(db) >= 1
        assert db.query(MacroReaction).filter_by(event_id=e.id).count() == 0
        assert prune_non_releases(db) == 0
    finally:
        db.query(EconomicEvent).filter(EconomicEvent.title == "FOMC Member Test Speaks ZW1").delete()
        db.commit()
        db.close()
