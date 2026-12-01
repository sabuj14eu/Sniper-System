"""v5.28 — B9: identity flapping is MEASURED from an append-only
journal, never inferred from the one mutable VPS row.

The bot side asked for "ea_version alternating between two values" to
be named as a fault of its own ("two writers, one row"). A single
mutable row cannot show alternation — it shows its last writer — so the
platform refused to infer it and built the journal instead. These tests
prove: one row per CHANGE (never per beat); A→B is CHANGED (a deploy);
A→B→A inside the window is FLAPPING; no rows is UNKNOWN; the watcher
opens a RED incident titled "two writers, one row"; the heartbeat route
writes the journal; the engineering page renders the section.
"""
from datetime import datetime, timedelta, timezone

NOW = datetime(2026, 9, 5, 12, 0, tzinfo=timezone.utc)


def _hb(ver, sha="a" * 64, commit="deadbeef"):
    return {"service_version": ver, "ea_version": ver, "git_commit": commit,
            "file_sha256": sha, "mt5_version": "5.4500"}


def _user(phone):
    from app.database import SessionLocal
    from app.models.user import User

    db = SessionLocal()
    try:
        u = db.query(User).filter_by(phone=phone).first()
        if u is None:
            u = User(phone=phone, name="idj", password_hash="x", email=f"{phone}@x.test",
                     referral_code=f"IDJ{phone[-4:]}")
            db.add(u)
            db.commit()
        return u.id
    finally:
        db.close()


def test_one_row_per_change_never_per_beat(client):
    from app.database import SessionLocal
    from app.models.trading import VPSIdentityJournal
    from app.services.identity_journal import record

    uid = _user("+19900000001")
    db = SessionLocal()
    try:
        assert record(db, uid, _hb("reporter-1.7.0"), NOW) is True
        for i in range(50):                      # fifty steady beats
            assert record(db, uid, _hb("reporter-1.7.0"), NOW + timedelta(minutes=i + 1)) is False
        assert record(db, uid, _hb("reporter-1.8.0"), NOW + timedelta(hours=1)) is True
        db.commit()
        assert db.query(VPSIdentityJournal).filter_by(user_id=uid).count() == 2
    finally:
        db.close()


def test_a_deploy_is_changed_and_a_return_is_flapping(client):
    from app.database import SessionLocal
    from app.services.identity_journal import CHANGED, FLAPPING, STABLE, UNKNOWN, flapping, record

    steady, deploy, flap = (_user("+19900000002"), _user("+19900000003"),
                            _user("+19900000004"))
    db = SessionLocal()
    try:
        record(db, steady, _hb("reporter-1.7.0"), NOW - timedelta(hours=30))
        record(db, deploy, _hb("reporter-1.6.0"), NOW - timedelta(hours=30))
        record(db, deploy, _hb("reporter-1.7.0"), NOW - timedelta(hours=2))
        record(db, flap, _hb("reporter-1.7.0"), NOW - timedelta(hours=5))
        record(db, flap, _hb("reporter-1.1.0", sha="b" * 64), NOW - timedelta(hours=4))
        record(db, flap, _hb("reporter-1.7.0"), NOW - timedelta(hours=3))
        db.commit()
        assert flapping(db, steady, now=NOW)["state"] == STABLE
        d = flapping(db, deploy, now=NOW)
        assert d["state"] == CHANGED and d["transitions"] == 1 and "deploy" in d["note"]
        f = flapping(db, flap, now=NOW)
        assert f["state"] == FLAPPING and f["transitions"] == 2
        assert "two writers, one row" in f["note"]
        assert "reporter-1.7.0" in f["note"] and "reporter-1.1.0" in f["note"]
        u = flapping(db, 999999, now=NOW)
        assert u["state"] == UNKNOWN and "nothing is known" in u["note"]
        # the window matters: a return 30h ago is not today's flapping
        assert flapping(db, flap, window_h=1, now=NOW)["state"] == STABLE
    finally:
        db.close()


def test_the_watcher_opens_a_red_incident_named_two_writers_one_row(client):
    from app.database import SessionLocal
    from app.models.platform import Incident
    from app.services.engineering import check_identity_flapping, run_checks
    from app.services.identity_journal import record

    flap = _user("+19900000005")
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        record(db, flap, _hb("reporter-1.7.0"), now - timedelta(hours=3))
        record(db, flap, _hb("reporter-1.1.0", sha="c" * 64), now - timedelta(hours=2))
        record(db, flap, _hb("reporter-1.7.0"), now - timedelta(hours=1))
        db.commit()
        status, detail, specs = check_identity_flapping(db)
        assert status == "RED" and "FLAPPING" in detail
        assert specs and specs[0]["title"] == "two writers, one row"
        assert "not inferred" in specs[0]["evidence"]
        run_checks(db, only="identity_flapping")
        inc = (db.query(Incident).filter_by(check_name="identity_flapping")
               .order_by(Incident.id.desc()).first())
        assert inc is not None and inc.title == "two writers, one row" and inc.severity == "HIGH"
    finally:
        db.close()


def test_no_journal_is_unknown_never_green():
    """A fresh database (or a box before its first post-v5.28 beat) has
    nothing to say — UNKNOWN, the Iron Rule 5 answer."""
    from app.services.engineering import check_identity_flapping
    from app.services.identity_journal import board
    from unittest.mock import MagicMock

    db = MagicMock()
    db.query.return_value.distinct.return_value.all.return_value = []
    assert board(db)["rows"] == []
    status, detail, specs = check_identity_flapping(db)
    assert status == "UNKNOWN" and specs == [] and "nothing is known" in detail


def test_the_heartbeat_route_writes_the_journal(client, user_client):
    from app.database import SessionLocal
    from app.models.trading import VPSIdentityJournal
    from app.models.user import User

    r = user_client.post("/api-access/keys/new", data={"label": "idj", "permissions": "write"},
                         follow_redirects=False)
    key = r.text.split("data-new-key>")[1].split("<")[0]
    h = {"Authorization": f"Bearer {key}"}
    db = SessionLocal()
    uid = db.query(User).filter_by(phone="+10000000001").first().id
    before = db.query(VPSIdentityJournal).filter_by(user_id=uid).count()
    db.close()
    for ver in ("reporter-1.7.0", "reporter-1.7.0", "reporter-1.7.1"):
        r = user_client.post("/api/v1/heartbeat/vps", headers=h,
                             json={"cpu_pct": 1.0, "mt5_running": True, "ea_running": True,
                                   "ea_version": ver, "service_version": ver,
                                   "git_commit": "abc123", "file_sha256": "d" * 64})
        assert r.status_code == 200, r.text
    db = SessionLocal()
    try:
        rows = (db.query(VPSIdentityJournal).filter_by(user_id=uid)
                .order_by(VPSIdentityJournal.id.asc()).all())
    finally:
        db.close()
    assert len(rows) - before == 2                     # three beats, two identities
    assert rows[-1].ea_version == "reporter-1.7.1" and rows[-1].label.startswith("reporter-1.7.1 (dddddddd)")


def test_the_engineering_page_renders_the_journal(admin_client):
    page = admin_client.get("/admin/engineering")
    assert page.status_code == 200
    assert "IDENTITY JOURNAL" in page.text and "identity-journal-v1" in page.text
    assert "FLAPPING" in page.text and "two writers, one row" in page.text
    assert "UNKNOWN is never STABLE" in page.text
