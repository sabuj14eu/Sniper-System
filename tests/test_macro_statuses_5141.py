"""v5.141 — five statuses per series, the alignment audit names its causes,
holdouts are decided per release, coverage is reported per horizon.

The laws under test:
- a source that answers is not an observation that is current: five
  separate words, each from its own measurement;
- a difference between the calendar's published figure and the series is
  never "revision" by default: AGREES / REVISION / NOT COMPARABLE / UNIT
  MISMATCH / SIGN MISMATCH / UNRESOLVED by rule, and an invalid one is
  excluded from surprise, z and score while its numbers stay visible;
- the holdout is the newest 20 % of a family's RELEASES, shared by every
  asset; a window not yet complete is counted apart from missing bars;
  coverage is counted per horizon.
"""
from datetime import date, datetime, timedelta, timezone

from app.database import SessionLocal
from app.models.user import utcnow

H = {"X-Brain-Secret": "test-brain-secret"}
UTC = timezone.utc
ANCHOR = datetime(2026, 10, 14, tzinfo=UTC) - timedelta(days=2000)


def _obs(db, sid, pairs, source="FRED"):
    from app.models.trading import MacroObservation

    db.query(MacroObservation).filter_by(series=sid).delete()
    for d, v in pairs:
        db.add(MacroObservation(series=sid, period=d, value=v, source=source,
                                first_seen_at=utcnow(), last_seen_at=utcnow()))
    db.commit()


def _months(release):
    """[m0, m1, m2]: the first day of the month the release was FOR, and the
    two months before it — the series' own stamps, whatever the anchor."""
    from app.services.macro_engine import prior_period, reference_period

    m0 = reference_period("M", release.date()).replace(day=1)
    m1 = prior_period("M", m0)
    return [m0, m1, prior_period("M", m1)]


def _event(client, title, when, prev, exp, actual=""):
    r = client.post("/webhooks/brain/news", headers=H, json={"events": [{
        "title": title, "impact": "high", "currency": "USD", "affected_symbols": ["GOLD"],
        "event_time": when.isoformat(), "actual": actual, "previous": prev, "forecast": exp}]})
    assert r.status_code == 200


def test_the_audit_names_causes_by_rule_and_excludes_only_the_invalid(client):
    from app.models.trading import EconomicEvent, MacroObservation
    from app.services.macro_engine import indicator_facts
    from app.services.macro_sources import alignment_audit

    now = ANCHOR
    db = SessionLocal()
    titles = ["Housing Starts ST5141", "Unemployment Rate ST5141", "ADP Non-Farm Employment Change ST5141",
              "Trade Balance ST5141", "Final GDP q/q ST5141", "Prelim UoM Consumer Sentiment ST5141"]
    rel = now - timedelta(days=20)
    m0 = _months(rel)            # m0 = the month the release was FOR, m1 the month before (the calendar's "previous"), m2 before that
    try:
        # HOUST in thousands → M: m1 1310 vs calendar previous 1.24M → REVISION (inside 0.12M)
        _obs(db, "HOUST", [(m0[2], 1290.0), (m0[1], 1310.0), (m0[0], 1275.0)])
        _event(client, titles[0], rel, "1.24M", "1.32M")
        # UNRATE: m1 4.1 vs calendar 4.1 → AGREES
        _obs(db, "UNRATE", [(m0[2], 4.2), (m0[1], 4.1), (m0[0], 4.3)])
        _event(client, titles[1], rel, "4.1%", "4.2%")
        # ADP in persons with the CORRECT scale: diff m1 = +36K vs calendar 23.8K → 12.2K, inside 60K → REVISION
        _obs(db, "ADPMNUSNERSA", [(m0[2], 132_800_000.0), (m0[1], 132_836_000.0), (m0[0], 132_889_000.0)])
        _event(client, titles[2], rel, "23.8K", "40K")
        # Trade balance: m1 −92.8B vs calendar −78.6B → beyond 8B → UNRESOLVED (excluded)
        _obs(db, "BOPGSTB", [(m0[2], -90000.0), (m0[1], -92800.0), (m0[0], -105572.0)])
        _event(client, titles[3], rel, "-78.6B", "-80.0B")
        # GDP → NOT COMPARABLE (PRIOR ESTIMATE), whatever the periods
        _obs(db, "A191RL1Q225SBEA", [(date(now.year, 1, 1), 2.5), (date(now.year, 4, 1), 2.2)])
        _event(client, titles[4], rel, "1.5%", "2.0%")
        # UMich lagging: the month the release was FOR is absent from the series → SOURCE LAG, never a comparison of two different months
        _obs(db, "UMCSENT", [(m0[2], 60.0), (m0[1], 55.2)])
        _event(client, titles[5], now - timedelta(days=5), "47.8", "48.0")
        audit = alignment_audit(db, now, store=True)
        assert audit["Housing Starts"]["cause"] == "REVISION" and audit["Housing Starts"]["valid"]
        assert audit["Housing Starts"]["calendar_previous"] == "1.24M" and abs(audit["Housing Starts"]["series_value"] - 1.31) < 1e-6
        assert audit["Unemployment Rate"]["cause"] == "AGREES"
        assert audit["ADP Employment"]["cause"] == "REVISION" and abs(audit["ADP Employment"]["series_value"] - 36.0) < 1e-6
        assert audit["Trade Balance"]["cause"] == "UNRESOLVED" and audit["Trade Balance"]["valid"] is False
        assert audit["GDP"]["cause"] == "NOT COMPARABLE (PRIOR ESTIMATE)" and audit["GDP"]["valid"]
        assert audit["UMich Consumer Sentiment"]["cause"] == "NOT COMPARABLE (SOURCE LAG)"
        # the engine keeps the unresolved figure for inspection and scores nothing from it
        row = {"title": titles[3], "period": now - timedelta(days=20), "state": "NO_FIGURE",
               "previous": "-78.6B", "expected": "-80.0B", "actual": None}
        f = indicator_facts(db, "Trade Balance", row, now, None, audit)
        assert f["actual"] is not None and f["state"] == "ALIGNMENT UNRESOLVED"
        assert f["contribution"] is None and f["surprise_z"] is None and f["validated"] is False
        assert "UNRESOLVED" in f["z_note"]
        g = indicator_facts(db, "Unemployment Rate", {"title": titles[1], "period": now - timedelta(days=20),
                                                       "state": "NO_FIGURE", "previous": "4.1%", "expected": "4.2%",
                                                       "actual": None}, now, None, audit)
        assert g["state"] in ("RELEASED_WITH_ACTUAL", "REVISED") and g["validated"]
    finally:
        for sid in ("HOUST", "UNRATE", "ADPMNUSNERSA", "BOPGSTB", "A191RL1Q225SBEA", "UMCSENT"):
            db.query(MacroObservation).filter_by(series=sid).delete()
        db.query(EconomicEvent).filter(EconomicEvent.title.in_(titles)).delete(synchronize_session=False)
        db.commit()
        db.close()


def test_unit_and_sign_mismatches_are_named_not_called_revisions(client):
    from app.models.trading import EconomicEvent, MacroObservation
    from app.services.macro_sources import alignment_audit

    now = ANCHOR + timedelta(days=300)
    db = SessionLocal()
    titles = ["Existing Home Sales SG5141", "Durable Goods Orders m/m SG5141"]
    rel = now - timedelta(days=10)
    m0 = _months(rel)
    try:
        # EXHOSLUSM495S in units, scale 1e-6 → M; a WRONG stored unit (thousands) reads 1000× smaller
        _obs(db, "EXHOSLUSM495S", [(m0[2], 3980.0), (m0[1], 3990.0), (m0[0], 4010.0)])
        _event(client, titles[0], rel, "3.98M", "4.0M")
        _obs(db, "DGORDER", [(m0[2], 300000.0), (m0[1], 290000.0), (m0[0], 338458.0)])
        _event(client, titles[1], rel, "1.1%", "0.5%")          # series says −3.3 % for m1
        audit = alignment_audit(db, now, store=False)
        assert audit["Existing Home Sales"]["cause"] == "UNIT MISMATCH" and not audit["Existing Home Sales"]["valid"]
        assert audit["Durable Goods"]["cause"] == "SIGN MISMATCH" and not audit["Durable Goods"]["valid"]
    finally:
        for sid in ("EXHOSLUSM495S", "DGORDER"):
            db.query(MacroObservation).filter_by(series=sid).delete()
        db.query(EconomicEvent).filter(EconomicEvent.title.in_(titles)).delete(synchronize_session=False)
        db.commit()
        db.close()


def test_five_statuses_are_five_measurements(client):
    from app.models.platform import SystemSetting
    from app.models.trading import EconomicEvent, MacroObservation
    from app.services.macro_sources import FRESH_DAYS, HEALTH_KEY, _health_write, all_fred_ids, series_status

    now = datetime(2026, 10, 14, 12, tzinfo=UTC)
    db = SessionLocal()
    row = db.query(SystemSetting).filter_by(key=HEALTH_KEY).first()
    saved = row.value if row else None
    try:
        health = {"A191RL1Q225SBEA": {"ok_at": (now - timedelta(hours=1)).isoformat(), "source": "FRED", "error": ""},
                  "UMCSENT": {"ok_at": (now - timedelta(hours=1)).isoformat(), "source": "FRED", "error": ""},
                  "ICSA": {"ok_at": (now - timedelta(days=3)).isoformat(), "source": "FRED",
                           "failed_at": (now - timedelta(hours=1)).isoformat(), "error": "SOURCE_UNAVAILABLE: HTTP 503"}}
        _health_write(db, health)
        db.commit()
        _obs(db, "A191RL1Q225SBEA", [(date(2026, 4, 1), 2.2)])                       # 196 d: FRESH for a quarter
        _obs(db, "UMCSENT", [(date(2026, 8, 1), 51.7)])                               # 74 d: FRESH by age …
        _event(client, "Prelim UoM Consumer Sentiment FS5141", datetime(2026, 10, 10, 14, tzinfo=UTC), "47.8", "48.0")  # … but October released
        _obs(db, "ICSA", [(date(2026, 9, 5), 199000.0)])                              # 39 d: STALE for a weekly
        st = series_status(db, now)
        by = {r["series"]: r for r in st["rows"]}
        assert st["total"] == len(all_fred_ids())
        gdp = by["A191RL1Q225SBEA"]
        assert gdp["source"] == "REACHABLE" and gdp["retrieval"] == "OK" and gdp["observation"] == "FRESH"
        assert gdp["obs_age_d"] == 196 and FRESH_DAYS["Q"] >= 196
        um = by["UMCSENT"]
        assert um["observation"] == "FRESH" and um["release"] == "NEWER RELEASE EXISTS" and "2026-10" in um["release_note"]
        ic = by["ICSA"]
        assert ic["retrieval"].startswith("FAILED") and ic["observation"] == "STALE" and ic["source"] == "UNREACHABLE"
        assert st["counts"]["source"] >= 2 and st["counts"]["retrieval"] < st["total"]
    finally:
        for sid in ("A191RL1Q225SBEA", "UMCSENT", "ICSA"):
            db.query(MacroObservation).filter_by(series=sid).delete()
        db.query(EconomicEvent).filter(EconomicEvent.title == "Prelim UoM Consumer Sentiment FS5141").delete()
        r2 = db.query(SystemSetting).filter_by(key=HEALTH_KEY).first()
        if r2 is not None:
            r2.value = saved or ""
        db.commit()
        db.close()


def test_holdouts_are_per_release_and_shared_by_every_asset(client, monkeypatch):
    from app.models.trading import Candle, EconomicEvent, MacroReaction
    from app.services import macro_reactions as mr

    base = datetime(2019, 6, 3, 12, 30, tzinfo=UTC)          # a year no other test populates
    db = SessionLocal()
    syms = ["HOLDA", "HOLDB"]                                  # assets of this test alone: nothing left by others pollutes the count
    titles = [f"CPI m/m HO{i}" for i in range(10)]
    try:
        for s in syms:
            db.query(Candle).filter(Candle.symbol == s).delete()
        db.query(EconomicEvent).filter(EconomicEvent.title.in_(titles)).delete(synchronize_session=False)
        db.commit()
        from app.models.trading import Candle as C
        for s in syms:
            t = base - timedelta(hours=2)
            end = base + timedelta(days=9 * 7 + 1)
            rows = []
            while t < end:
                rows.append(C(symbol=s, tf="15m", ts=t, open=100, high=100.2, low=99.8, close=100.1, volume=1, spread=0.1))
                t += timedelta(minutes=15)
            db.add_all(rows)
        db.commit()
        evs = []
        for i, title in enumerate(titles):
            e = EconomicEvent(title=title, impact="high", currency="USD", affected_symbols=["GOLD"],
                              expected="0.3%", previous="0.2%", actual="0.4%", event_time=base + timedelta(days=7 * i))
            db.add(e)
            evs.append(e)
        db.commit()
        monkeypatch.setattr(mr, "_facts_for", lambda db_, e, now_: {
            "actual": 0.4, "consensus": 0.3, "previous": 0.2, "validated": True, "surprise_z": None,
            "measure": "cpi m/m", "period_kind": "m/m", "actual_source": "calendar feed"})
        res = mr.record_all(db, now=base + timedelta(days=80), lookback_days=100, assets=("HOLDA", "HOLDB"))
        assert res["written"] == 20 and res["window_open"] == 0 and res["no_bars"] == 0
        ag = mr.analysis(db, "HOLDA", now=base + timedelta(days=80))
        asl = mr.analysis(db, "HOLDB", now=base + timedelta(days=80))
        assert ag["holdout_events"]["CPI"] == 2 and asl["holdout_events"]["CPI"] == 2        # newest 2 of 10 releases
        bg = next(b for b in next(f for f in ag["families"] if f["family"] == "CPI")["buckets"] if b["sign"] == "HIGHER")
        bs = next(b for b in next(f for f in asl["families"] if f["family"] == "CPI")["buckets"] if b["sign"] == "HIGHER")
        # v5.152 — the FINAL holdout is SEALED: counted, never read, until spent once
        assert bg["holdout"]["sealed"] == 2 and bs["holdout"]["sealed"] == 2 and bg["holdout_events"] == 2
        assert bg["holdout"]["n"] == 0 and "FINAL HOLDOUT SEALED (2 held)" in bg["why"]
        hold_ids = {r.event_id for r in db.query(MacroReaction).filter(MacroReaction.event_title.in_(titles[-2:])).all()}
        assert hold_ids == {evs[8].id, evs[9].id}                                             # the two newest releases
        cov = mr.coverage_report(db)
        cell = next(c for c in cov["cells"] if c["family"] == "CPI" and c["asset"] == "HOLDA")
        assert cell["rows"] == 10 and cell["h5"] == 0 and cell["h15"] == 10 and cell["h240"] == 10   # 15m bars: no 5-min return
    finally:
        for s in syms:
            db.query(Candle).filter(Candle.symbol == s).delete()
        ids = [e.id for e in db.query(EconomicEvent).filter(EconomicEvent.title.in_(titles)).all()]
        if ids:
            db.query(MacroReaction).filter(MacroReaction.event_id.in_(ids)).delete(synchronize_session=False)
        db.query(EconomicEvent).filter(EconomicEvent.title.in_(titles)).delete(synchronize_session=False)
        db.commit()
        db.close()


def test_the_page_shows_the_five_statuses_and_coverage(user_client):
    page = user_client.get("/macro").text
    assert "FIVE STATUSES" in page and "release CURRENT" in page and "data VALID" in page
    assert "coverage per family and asset" in page and "held out" in page
