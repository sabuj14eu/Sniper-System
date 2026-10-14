"""v5.142 — what the first box run of 5.141 showed and this release fixes:

- one global "month before the release month" was wrong for three series:
  Trade Balance and JOLTS print ~5 weeks after the month (an October 6th
  release is AUGUST), UMich describes the release month itself — the lag
  is a registry fact per series, never a global rule;
- a quarter is stamped by its first day and a week by its Saturday, so
  RELEASE freshness compares periods, not dates (2026-04-01 IS Q2; the
  week of Oct 3 is what an Oct 8 claims release prints);
- a series that is never revised (NSA CPI) cannot differ "by revision":
  the gap is UNRESOLVED and excluded until named;
- the Employment Situation's three rows, CPI's two and ISM's two are ONE
  report and never overlap each other; a different report at the same
  minute still does; stored rows are re-marked under the rule;
- WTI reaches FRED once a week: its own cadence, not the daily default.
"""
from datetime import date, datetime, timedelta, timezone

from app.database import SessionLocal
from app.models.user import utcnow

H = {"X-Brain-Secret": "test-brain-secret"}
UTC = timezone.utc


def test_the_reference_period_is_a_registry_fact_per_series():
    from app.services.macro_engine import ref_for, reference_period
    from app.services.macro_sources import SERIES

    assert reference_period("M", date(2026, 10, 6)) == date(2026, 9, 30)                       # default: the month before
    assert ref_for(SERIES["Trade Balance"], date(2026, 10, 6)) == date(2026, 8, 31)            # Oct 6 prints AUGUST
    assert ref_for(SERIES["Trade Balance"], date(2026, 9, 4)) == date(2026, 7, 31)             # Sept 4 prints JULY
    assert ref_for(SERIES["JOLTS Job Openings"], date(2026, 9, 30)) == date(2026, 8, 31)       # Sept 30 prints AUGUST
    assert ref_for(SERIES["JOLTS Job Openings"], date(2026, 10, 7)) == date(2026, 8, 31)       # so does Oct 7
    assert ref_for(SERIES["UMich Consumer Sentiment"], date(2026, 10, 9)) == date(2026, 10, 31)  # prelim: the release month
    assert ref_for(SERIES["UMich Consumer Sentiment"], date(2026, 10, 23)) == date(2026, 10, 31)  # final: the same month
    assert ref_for(SERIES["Non-Farm Payrolls"], date(2026, 10, 2)) == date(2026, 9, 30)        # first Friday: September
    assert ref_for(SERIES["Core PCE"], date(2026, 9, 30)) == date(2026, 8, 31)                 # month-end print: August


def test_release_freshness_compares_periods_not_dates(client):
    from app.models.platform import SystemSetting
    from app.models.trading import EconomicEvent, MacroObservation
    from app.services.macro_sources import HEALTH_KEY, _health_write, series_status

    now = datetime(2026, 10, 14, 12, tzinfo=UTC)
    db = SessionLocal()
    row = db.query(SystemSetting).filter_by(key=HEALTH_KEY).first()
    saved = row.value if row else None
    titles = ["Unemployment Claims PR5142", "Final GDP q/q PR5142", "Trade Balance PR5142", "JOLTS Job Openings PR5142"]

    def obs(sid, pairs):
        db.query(MacroObservation).filter_by(series=sid).delete()
        for d, v in pairs:
            db.add(MacroObservation(series=sid, period=d, value=v, source="FRED", first_seen_at=utcnow(), last_seen_at=utcnow()))
        db.commit()

    def event(title, when):
        r = client.post("/webhooks/brain/news", headers=H, json={"events": [{
            "title": title, "impact": "high", "currency": "USD", "affected_symbols": ["GOLD"],
            "event_time": when.isoformat(), "actual": "", "previous": "1", "forecast": "1"}]})
        assert r.status_code == 200
    try:
        _health_write(db, {sid: {"ok_at": (now - timedelta(hours=1)).isoformat(), "source": "FRED", "error": ""}
                           for sid in ("ICSA", "A191RL1Q225SBEA", "BOPGSTB", "JTSJOL", "DCOILWTICO")})
        db.commit()
        obs("ICSA", [(date(2026, 10, 3), 199000.0)])                      # the week ending Saturday Oct 3 …
        event(titles[0], datetime(2026, 10, 8, 12, 30, tzinfo=UTC))        # … is what the Oct 8 release printed
        obs("A191RL1Q225SBEA", [(date(2026, 4, 1), 2.2)])                 # 2026-04-01 IS Q2 …
        event(titles[1], datetime(2026, 9, 30, 12, 30, tzinfo=UTC))        # … the Sept 30 final is Q2
        obs("BOPGSTB", [(date(2026, 8, 1), -59600.0)])                    # August …
        event(titles[2], datetime(2026, 10, 6, 12, 30, tzinfo=UTC))        # … printed Oct 6
        obs("JTSJOL", [(date(2026, 7, 1), 7300.0)])                       # July only …
        event(titles[3], datetime(2026, 10, 7, 14, 0, tzinfo=UTC))         # … while Oct 7 printed August: NEWER
        obs("DCOILWTICO", [(date(2026, 10, 6), 61.0)])                    # 8 days: EIA's weekly post, FRESH by its own cadence
        st = series_status(db, now)
        by = {r["series"]: r for r in st["rows"]}
        assert by["ICSA"]["release"] == "CURRENT"
        assert by["A191RL1Q225SBEA"]["release"] == "CURRENT"
        assert by["BOPGSTB"]["release"] == "CURRENT"
        assert by["JTSJOL"]["release"] == "NEWER RELEASE EXISTS" and "2026-08" in by["JTSJOL"]["release_note"]
        assert by["DCOILWTICO"]["observation"] == "FRESH" and by["DCOILWTICO"]["obs_age_d"] == 8
    finally:
        for sid in ("ICSA", "A191RL1Q225SBEA", "BOPGSTB", "JTSJOL", "DCOILWTICO"):
            db.query(MacroObservation).filter_by(series=sid).delete()
        db.query(EconomicEvent).filter(EconomicEvent.title.in_(titles)).delete(synchronize_session=False)
        r2 = db.query(SystemSetting).filter_by(key=HEALTH_KEY).first()
        if r2 is not None:
            r2.value = saved or ""
        db.commit()
        db.close()


def test_a_never_revised_series_cannot_differ_by_revision(client):
    from app.models.trading import EconomicEvent, MacroObservation
    from app.services.macro_engine import indicator_facts, prior_period, reference_period
    from app.services.macro_sources import alignment_audit

    now = datetime(2026, 10, 14, tzinfo=UTC) - timedelta(days=1500)
    rel = now - timedelta(days=20)
    m0 = reference_period("M", rel.date()).replace(day=1)
    months = [m0]
    for _ in range(14):
        months.append(prior_period("M", months[-1]))
    months = list(reversed(months))                                   # 15 months ending at m0
    db = SessionLocal()
    title = "CPI y/y NR5142"
    try:
        db.query(MacroObservation).filter_by(series="CPIAUCNS").delete()
        # an index rising 0.25 %/month → y/y ≈ 3.04 % every month
        for i, d in enumerate(months):
            db.add(MacroObservation(series="CPIAUCNS", period=d, value=300.0 * (1.0025 ** i), source="FRED",
                                    first_seen_at=utcnow(), last_seen_at=utcnow()))
        db.commit()
        r = client.post("/webhooks/brain/news", headers=H, json={"events": [{
            "title": title, "impact": "high", "currency": "USD", "affected_symbols": ["GOLD"],
            "event_time": rel.isoformat(), "actual": "", "previous": "3.4%", "forecast": "3.1%"}]})
        assert r.status_code == 200
        audit = alignment_audit(db, now, store=False)
        a = audit["CPI YoY"]
        assert a["cause"] == "UNRESOLVED" and a["valid"] is False and "never revised" in a["evidence"]
        assert a["calendar_previous"] == "3.4%" and abs(a["series_value"] - 3.04) < 0.02       # both figures stay visible
        f = indicator_facts(db, "CPI YoY", {"title": title, "period": rel, "state": "NO_FIGURE", "previous": "3.4%",
                                            "expected": "3.1%", "actual": None}, now, None, audit)
        assert f["state"] == "ALIGNMENT UNRESOLVED" and f["contribution"] is None and f["validated"] is False
    finally:
        db.query(MacroObservation).filter_by(series="CPIAUCNS").delete()
        db.query(EconomicEvent).filter(EconomicEvent.title == title).delete()
        db.commit()
        db.close()


def test_one_report_several_rows_never_overlaps_itself(client, monkeypatch):
    from app.models.trading import Candle, EconomicEvent, MacroReaction
    from app.services import macro_reactions as mr

    assert mr.same_report("NFP", "UNEMPLOYMENT") and mr.same_report("CPI", "CORE_CPI") and mr.same_report("PMI", "PMI")
    assert not mr.same_report("CPI", "CLAIMS") and not mr.same_report("NFP", "CPI")

    base = datetime(2018, 4, 6, 12, 30, tzinfo=UTC)                   # a year no other test populates
    db = SessionLocal()
    sym = "SRA"
    titles = ["Non-Farm Employment Change SR", "Unemployment Rate SR", "Average Hourly Earnings m/m SR",
              "CPI m/m SR", "Unemployment Claims SR", "ISM Manufacturing PMI SR", "ISM Manufacturing Prices SR"]
    try:
        db.query(Candle).filter(Candle.symbol == sym).delete()
        db.query(EconomicEvent).filter(EconomicEvent.title.in_(titles)).delete(synchronize_session=False)
        db.commit()
        t, rows = base - timedelta(hours=3), []
        while t < base + timedelta(days=16):
            rows.append(Candle(symbol=sym, tf="15m", ts=t, open=100, high=100.2, low=99.8, close=100.1, volume=1, spread=0.1))
            t += timedelta(minutes=15)
        db.add_all(rows)
        ev = {}
        when = {titles[0]: base, titles[1]: base, titles[2]: base,                                # one report, three rows
                titles[3]: base + timedelta(days=6), titles[4]: base + timedelta(days=6),        # CPI beside claims: two reports
                titles[5]: base + timedelta(days=12), titles[6]: base + timedelta(days=12)}      # ISM: one report, two rows
        for ti in titles:
            e = EconomicEvent(title=ti, impact="high", currency="USD", affected_symbols=["GOLD"],
                              expected="1", previous="1", actual="1", event_time=when[ti])
            db.add(e)
            ev[ti] = e
        db.commit()
        monkeypatch.setattr(mr, "_facts_for", lambda db_, e, now_: {
            "actual": 1.0, "consensus": 1.0, "previous": 1.0, "validated": True, "surprise_z": None,
            "measure": e.title.lower(), "period_kind": "m/m", "actual_source": "calendar feed"})
        res = mr.record_all(db, now=base + timedelta(days=20), lookback_days=40, assets=(sym,))
        assert res["written"] == 7
        by = {r.event_title: r for r in db.query(MacroReaction).filter(MacroReaction.asset == sym).all()}
        assert by[titles[0]].overlap_n == 0 and by[titles[1]].overlap_n == 0 and by[titles[2]].overlap_n == 0
        assert by[titles[5]].overlap_n == 0 and by[titles[6]].overlap_n == 0
        assert by[titles[3]].overlap_n == 1 and by[titles[4]].overlap_n == 1                    # CPI ↔ claims, different reports
        # stored rows marked under the OLD rule are re-marked, the measurement untouched
        r0 = by[titles[0]]
        ret = r0.ret_60
        r0.overlap_n, r0.overlap_ids = 2, [ev[titles[1]].id, ev[titles[2]].id]
        db.commit()
        res2 = mr.record_all(db, now=base + timedelta(days=20), lookback_days=40, assets=(sym,))
        assert res2["written"] == 0 and res2["remarked"] == 1
        db.expire_all()
        r0 = db.query(MacroReaction).filter(MacroReaction.asset == sym, MacroReaction.event_title == titles[0]).one()
        assert r0.overlap_n == 0 and r0.ret_60 == ret
    finally:
        db.query(Candle).filter(Candle.symbol == sym).delete()
        ids = [e.id for e in db.query(EconomicEvent).filter(EconomicEvent.title.in_(titles)).all()]
        if ids:
            db.query(MacroReaction).filter(MacroReaction.event_id.in_(ids)).delete(synchronize_session=False)
        db.query(EconomicEvent).filter(EconomicEvent.title.in_(titles)).delete(synchronize_session=False)
        db.commit()
        db.close()
