"""v5.144 — a snapshot row carries the code version that computed it and is
COLD under any other version; GDP's "vs previous" reads the prior QUARTER,
never the prior estimate of the same quarter."""
import json
import time
from datetime import date, datetime, timezone

from app.database import SessionLocal
from app.models.user import utcnow

UTC = timezone.utc


def test_a_snapshot_from_another_version_is_cold(client):
    from app.models.platform import SystemSetting
    from app.services.snapshots import Snapshot

    snap = Snapshot("t5144", lambda db: {"n": 1}, ttl_s=60, key="snapshot:t5144")
    db = SessionLocal()
    try:
        snap.store(db, {"n": 1}, time.time())
        got = snap.load(db)
        assert got is not None and got[1] == {"n": 1}
        row = db.query(SystemSetting).filter_by(key="snapshot:t5144").first()
        d = json.loads(row.value)
        assert d["version"]
        d["version"] = "0.0"                                   # computed by an earlier deploy
        row.value = json.dumps(d)
        db.commit()
        assert snap.load(db) is None                           # cold: never served through the new template
    finally:
        db.query(SystemSetting).filter_by(key="snapshot:t5144").delete()
        db.commit()
        db.close()


def test_gdp_vs_previous_is_the_prior_quarter_not_the_prior_estimate(client):
    from app.models.trading import MacroObservation
    from app.services import macro_sources as src
    from app.services.macro_engine import indicator_facts

    now = datetime(2026, 10, 14, tzinfo=UTC)
    db = SessionLocal()
    sid = src.SERIES["GDP"]["fred"]
    try:
        db.query(MacroObservation).filter_by(series=sid).delete()
        for q, v in ((date(2025, 1, 1), 1.0), (date(2025, 4, 1), 3.0), (date(2025, 7, 1), 2.8), (date(2025, 10, 1), 2.0),
                     (date(2026, 1, 1), 3.1), (date(2026, 4, 1), 2.2)):
            db.add(MacroObservation(series=sid, period=q, value=v, source="FRED", first_seen_at=utcnow(), last_seen_at=utcnow()))
        db.commit()
        # the Sept 30 FINAL Q2 print 2.2 %; the calendar's previous 1.5 % is Q2's SECOND estimate
        f = indicator_facts(db, "GDP", {"title": "Final GDP q/q", "period": datetime(2026, 9, 30, 12, 30, tzinfo=UTC),
                                        "state": "NO_FIGURE", "previous": "1.5%", "expected": "1.5%", "actual": None}, now)
        assert f["actual"] == 2.2 and f["prior_estimate"] == 1.5
        assert f["previous"] == 3.1 and f["previous_source"].startswith("FRED")     # Q1, the prior quarter
        assert f["change"] is not None and f["change"] < 0                          # 2.2 after 3.1 is slowing, not accelerating
    finally:
        db.query(MacroObservation).filter_by(series=sid).delete()
        db.commit()
        db.close()
