"""v5.117 — THE SENSOR WITNESS.

On 2026-10-02 the TradingView alerts expired and no Pine alert reached the
brain for eight days, while session-caller rows under system v18 kept every
page looking alive. These tests pin the law that closes it: a row under
system v18 is NOT a Pine alert until its payload says so (pine_ver /
fired_at, never `system`); Pine silence beyond the window is a soak FINDING
on its own; the alert expiry is a human's recorded word, with its actor,
counted down — never guessed.
"""
from datetime import timedelta

from tests.test_routes_5115 import H


def _row(client, sid, **extra):
    body = {"signal_id": sid, "system": "BSv18", "symbol": "BTC", "direction": "BUY",
            "entry": 100.0, "sl": 99.0, "tp1": 103.0, "status": "rejected",
            "pine_signal_id": sid, **extra}
    r = client.post("/webhooks/brain/signal", headers=H, json=body)
    assert r.status_code == 200, r.text


def test_a_session_caller_row_is_never_the_sensor_and_a_pine_row_is(client):
    from app.database import SessionLocal
    from app.models.user import utcnow
    from app.services import routes as R

    assert R._is_pine({"system": "BSv18", "origin": "session_caller", "pine_ver": "session_caller"}) is False
    assert R._is_pine({"system": "BSv18"}) is False                 # system alone proves nothing
    assert R._is_pine({"pine_ver": "18.13.1"}) is True
    assert R._is_pine({"fired_at": 1790937919005}) is True
    _row(client, "SC-BUY-SENSOR1", origin="session_caller", pine_ver="session_caller")
    _row(client, "SS-BUY-SENSOR1", pine_ver="18.13.1", fired_at=int(utcnow().timestamp() * 1000))
    db = SessionLocal()
    try:
        sn = R.sensors(db)
        assert sn["pine"]["state"] == "HEARD" and sn["pine"]["signal_id"] == "SS-BUY-SENSOR1"
        assert sn["pine"]["pine_ver"] == "18.13.1"
        assert sn["session_caller"]["signal_id"] == "SC-BUY-SENSOR1"
        assert "NOT a Pine alert" in sn["law"]
        # the same rows, read three days later: the sensor is SILENT and it is a finding
        later = R.sensors(db, now=utcnow() + timedelta(hours=R.PINE_SILENT_AFTER_H + 24))
        assert later["pine"]["state"] == "SILENT" and later["pine"]["age_h"] > R.PINE_SILENT_AFTER_H
        f = R.sensor_findings(later)
        assert any(x["kind"] == "pine_silent" and x["explained"] is False for x in f)
        assert "TradingView" in f[0]["detail"]
        assert R.sensor_findings(sn) == [] or all(x["kind"] != "pine_silent" for x in R.sensor_findings(sn))
    finally:
        db.close()


def test_the_alert_expiry_is_a_recorded_human_word_with_its_actor(client, capsys):
    from app.database import SessionLocal
    from app.models.user import AuditLog, utcnow
    from app.services import routes as R
    from scripts.pine_alerts import main, record

    db = SessionLocal()
    try:
        # never recorded: UNKNOWN, said so, never guessed
        for k in (R.KEY_ALERTS_EXPIRE, R.KEY_ALERTS_BY, R.KEY_ALERTS_AT):
            from app.models.platform import SystemSetting
            db.query(SystemSetting).filter_by(key=k).delete()
        db.commit()
        st = R.alerts_expiry(db)
        assert st["state"] == "UNKNOWN" and st["expires_at"] is None and "scripts/pine_alerts" in st["note"]
        # recorded 59 days out: VALID with a countdown and an audit row naming the actor
        far = (utcnow() + timedelta(days=59)).date().isoformat()
        st = record(db, far, "shyam")
        assert st["state"] == "VALID" and 57 <= st["days_left"] <= 60 and st["set_by"] == "shyam"
        a = db.query(AuditLog).filter_by(action="pine_alerts_recorded").order_by(AuditLog.id.desc()).first()
        assert a is not None and a.actor == "shyam" and far in a.detail
        # read five days before the date: EXPIRING, a finding; after it: EXPIRED, a finding
        near = R.alerts_expiry(db, now=st["expires_at"] - timedelta(days=5))
        assert near["state"] == "EXPIRING" and any(f["kind"] == "alerts_expiring"
                                                   for f in R.sensor_findings({"pine": {"state": "HEARD"}, "alerts": near}))
        past = R.alerts_expiry(db, now=st["expires_at"] + timedelta(hours=1))
        assert past["state"] == "EXPIRED" and "dead" in past["note"]
        # the command: --show prints the state; a missing actor is refused
        assert main(["--show"]) == 0
        assert "pine alerts: VALID" in capsys.readouterr().out
        try:
            main(["--expires", far])
            raise AssertionError("an expiry without an actor must be refused")
        except SystemExit as exc:
            assert "actor" in str(exc)
    finally:
        db.close()


def test_both_pages_name_who_spoke_last(client, user_client):
    page = user_client.get("/v7").text
    assert 'id="v7-sensors"' in page and 'data-pine-sensor="HEARD"' in page
    assert "session caller" in page and "TradingView alerts" in page and 'data-alerts="VALID"' in page
    soak = user_client.get("/soak").text
    assert 'data-pine-sensor="HEARD"' in soak and "Pine sensor" in soak


def test_the_soak_dimension_turns_finding_on_silence_alone():
    """A window with no v7 row and no forward record used to be UNKNOWN;
    with the sensor silent it is a FINDING — silence is the finding.
    v5.125: the sensor is a NOW fact, so silence is made by ageing the
    Pine-arm rows, never by moving the window."""
    from datetime import datetime, timezone

    from app.database import SessionLocal
    from app.models.trading import Signal
    from app.models.user import utcnow
    from app.services import routes as R
    from app.services.soak import FINDING, as_text, board, dim_routes

    db = SessionLocal()
    try:
        txt = as_text(board(db))
        assert "SENSORS · Pine HEARD" in txt and "alerts VALID" in txt
        # age every Pine-arm row three days: the sensor falls SILENT now
        for s in db.query(Signal).all():
            if R._is_pine(s.raw_payload or {}, s.system) and (utcnow() - R._aware(s.created_at)).days < 2:
                s.created_at = s.created_at - timedelta(days=3)
                if s.fired_at:
                    s.fired_at = s.fired_at - timedelta(days=3)
        db.commit()
        far = datetime.now(timezone.utc) + timedelta(days=30)
        w = {"since": far - timedelta(days=7), "until": far}      # a window with no v7 row at all
        d = dim_routes(db, w)
        assert d["state"] == FINDING and d["n"] == 0
        assert any(f["kind"] == "pine_silent" for f in d["findings"])
        assert "SENSOR is silent" in d["detail"]
    finally:
        db.close()
