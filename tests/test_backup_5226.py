"""v5.226 — the nightly backup and its watcher: a backup that is not verified is not kept, and silence is seen.

Why this file exists. On 2026-11-24 the box had no scheduled backup at all, and the script that stood ready deleted
by age, verified nothing and told nobody. `scripts/backup.sh` is run here as it is, with stand-ins for the two
things a test cannot have — the database container and the app container — and each failure it must survive is
made on purpose. (A real pg_dump and pg_restore were also run through it by hand, against a local PostgreSQL 16,
before it was committed: CHANGELOG 5.226.) The watcher is asked about every state of the directory.
"""
import hashlib
import json
import os
import stat
import subprocess
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TOC = "\n".join(f"{4300 + i}; 0 {16400 + i} TABLE DATA public {t} brotherbot"
                for i, t in enumerate(("users", "signals", "trades", "candles", "audit_logs", "lane_observations")))


@pytest.fixture()
def box(tmp_path):
    """A directory, a stand-in database server and a stand-in app. The database stand-in obeys three files:
    `dump_bytes` (how much pg_dump writes; absent = pg_dump fails), `toc` (what pg_restore --list prints; absent =
    the archive cannot be read)."""
    db = tmp_path / "dbexec"
    db.write_text(f"""#!/bin/sh
case "$*" in
  *pg_dump*) [ -f {tmp_path}/dump_bytes ] || exit 1; head -c "$(cat {tmp_path}/dump_bytes)" /dev/urandom ;;
  *pg_restore*) cat > /dev/null; [ -f {tmp_path}/toc ] || exit 1; cat {tmp_path}/toc ;;
esac
""")
    appx = tmp_path / "appexec"
    appx.write_text(f'#!/bin/sh\necho "$*" >> {tmp_path}/alerts\n')
    rclone = tmp_path / "rclone"
    rclone.write_text(f"""#!/bin/sh
far={tmp_path}/far; mkdir -p $far
case "$1" in
  copyto) [ -f {tmp_path}/rclone_down ] && exit 1; cp "$2" "$far/$(basename "$3")"; [ -f {tmp_path}/rclone_cuts ] && : > "$far/$(basename "$3")"; exit 0 ;;
  size) printf '{{"count":1,"bytes":%s}}' "$(stat -c %s "$far/$(basename "$3")")" ;;
  lsf) ls "$far" | grep '\\.dump$' ;;
  deletefile) rm -f "$far/$(basename "$2")" ;;
esac
""")
    for f in (db, appx, rclone):
        f.chmod(f.stat().st_mode | stat.S_IEXEC)
    (tmp_path / "dump_bytes").write_text("5000")
    (tmp_path / "toc").write_text(TOC + "\n")
    env = {**os.environ, "BACKUP_DEST": str(tmp_path / "nightly"), "BACKUP_DB_EXEC": str(db), "BACKUP_APP_EXEC": str(appx),
           "BACKUP_KEEP": "2", "BACKUP_MIN_FREE_MB": "1", "BACKUP_OFFSITE_ENV": str(tmp_path / "offsite.env")}

    def run(**extra):
        r = subprocess.run([str(ROOT / "scripts" / "backup.sh")], env={**env, **extra}, capture_output=True, text=True, timeout=60)
        last = json.loads((tmp_path / "nightly" / "LAST.json").read_text())
        return r, last

    return tmp_path, run


def _dumps(tmp):
    return sorted(p.name for p in (tmp / "nightly").glob("brotherbot-*.dump"))


def _old_dump(tmp, name, size, days):
    d = tmp / "nightly"
    d.mkdir(exist_ok=True)
    p = d / name
    p.write_bytes(b"x" * size)
    (d / (name + ".sha256")).write_text("old")
    t = time.time() - days * 86400
    os.utime(p, (t, t))
    return p


def test_a_good_run_is_verified_checksummed_and_says_it_is_only_on_this_server(box):
    tmp, run = box
    r, last = run()
    assert r.returncode == 0, r.stdout + r.stderr
    (name,) = _dumps(tmp)
    f = tmp / "nightly" / name
    assert last["ok"] is True and last["file"] == name and last["bytes"] == 5000 and last["toc_entries"] == 6
    assert last["sha256"] == hashlib.sha256(f.read_bytes()).hexdigest()
    assert (tmp / "nightly" / (name + ".sha256")).read_text().split()[0] == last["sha256"]
    assert last["offsite"].startswith("NOT CONFIGURED") and "only on the server it backs up" in last["offsite"]
    assert not list((tmp / "nightly").glob("*.partial")) and not (tmp / "alerts").exists()


@pytest.mark.parametrize("breakage, reason", [
    ("dump_fails", "pg_dump ended with an error"),
    ("unreadable", "could not read the archive's table of contents"),
    ("table_missing", "holds no data entry for table 'trades'"),
    ("shrunk", "under 60% of the previous one"),
])
def test_a_bad_dump_is_never_kept_never_costs_an_older_one_and_is_announced(box, breakage, reason):
    """The four ways a backup can be worthless. In each: no new file under the final name, the partial file gone,
    BOTH older dumps still there although they are far past any age limit and KEEP is 2, LAST.json says why, and the
    admins are told through the platform."""
    tmp, run = box
    _old_dump(tmp, "brotherbot-20260901-0217.dump", 20000, 80)
    _old_dump(tmp, "brotherbot-20260902-0217.dump", 20000, 79)
    if breakage == "dump_fails":
        (tmp / "dump_bytes").unlink()
    elif breakage == "unreadable":
        (tmp / "toc").unlink()
    elif breakage == "table_missing":
        (tmp / "toc").write_text("\n".join(ln for ln in TOC.splitlines() if " trades " not in ln) + "\n")
    else:
        (tmp / "dump_bytes").write_text("5000")                     # a quarter of the previous 20,000
    r, last = run()
    assert r.returncode == 1
    assert last["ok"] is False and reason in last["reason"], last
    assert _dumps(tmp) == ["brotherbot-20260901-0217.dump", "brotherbot-20260902-0217.dump"]
    assert not list((tmp / "nightly").glob("*.partial"))
    alert = (tmp / "alerts").read_text()
    assert "scripts.backup_alert" in alert and "Nightly database backup FAILED" in alert and reason in alert


def test_retention_is_by_count_of_verified_dumps_never_by_age(box):
    tmp, run = box
    _old_dump(tmp, "brotherbot-20260901-0217.dump", 4000, 80)
    _old_dump(tmp, "brotherbot-20260902-0217.dump", 4000, 79)
    r, last = run()
    assert r.returncode == 0, r.stdout + r.stderr
    kept = _dumps(tmp)
    assert len(kept) == 2 and "brotherbot-20260902-0217.dump" in kept and last["file"] in kept     # the newest two, one of them 79 days old
    assert not (tmp / "nightly" / "brotherbot-20260901-0217.dump.sha256").exists()
    assert "find " not in (ROOT / "scripts" / "backup.sh").read_text().split("set -uo pipefail")[1]   # nothing is deleted by age


def test_the_off_site_copy_is_read_back_and_a_short_copy_is_a_failure(box):
    tmp, run = box
    (tmp / "offsite.env").write_text(f"OFFSITE_REMOTE=remote:signalmesh\nOFFSITE_RCLONE={tmp / 'rclone'}\n")
    r, last = run()
    assert r.returncode == 0 and last["offsite"].startswith("OK — copied and its size read back (5000 bytes)"), last
    assert (tmp / "far" / last["file"]).stat().st_size == 5000
    (tmp / "rclone_cuts").write_text("1")                            # the upload "succeeds" and the far file is empty
    time.sleep(61 - time.time() % 60 if time.time() % 60 > 58 else 0)
    for p in (tmp / "nightly").glob("brotherbot-*.dump*"):
        p.unlink()                                                   # the next run would reuse this minute's name
    r, last = run()
    assert r.returncode == 0 and last["ok"] is True                  # the local backup is good …
    assert last["offsite"].startswith("FAILED — the copy on the remote reads 0 bytes")   # … and the far one is not called good
    assert "OFF-SITE copy failed" in (tmp / "alerts").read_text()


# ── the watcher ───────────────────────────────────────────────────────────────────────────────────────────────

def _watch(monkeypatch, d):
    from app.services import engineering

    monkeypatch.setenv(engineering.BACKUP_DIR_ENV, str(d))
    return engineering.check_backup_freshness(None)


def _state(d, age_h, last):
    d.mkdir(exist_ok=True)
    p = d / "brotherbot-20261124-0217.dump"
    p.write_bytes(b"x" * 2_000_000)
    t = time.time() - age_h * 3600
    os.utime(p, (t, t))
    (d / "LAST.json").write_text(json.dumps(last))


OK_FAR = {"ok": True, "file": "brotherbot-20261124-0217.dump", "offsite": "OK — copied and its size read back (2000000 bytes)"}
OK_HERE = {**OK_FAR, "offsite": "NOT CONFIGURED — this backup exists only on the server it backs up"}


def test_the_watcher_is_never_green_before_a_backup_exists(monkeypatch, tmp_path):
    status, detail, specs = _watch(monkeypatch, tmp_path / "nightly")
    assert status == "UNKNOWN" and "no nightly backup has ever been recorded" in detail and specs == []


@pytest.mark.parametrize("age_h, last, status, words, incident", [
    (3, OK_FAR, "GREEN", "verified and copied off the server", False),
    (3, OK_HERE, "AMBER", "exists ONLY on the server it backs up", False),            # good, and not a pass
    (3, {**OK_FAR, "offsite": "FAILED — rclone could not copy the file"}, "AMBER", "OFF-SITE copy failed", True),
    (30, OK_FAR, "AMBER", "last night's run is missing", False),
    (60, OK_FAR, "RED", "two nights missed", True),                                   # the job stopped and said nothing
    (3, {"ok": False, "reason": "pg_dump ended with an error", "finished": "2026-11-24T02:17:09Z"}, "RED", "the last backup run FAILED", True),
])
def test_the_watcher_judges_the_newest_verified_file_by_its_age(monkeypatch, tmp_path, age_h, last, status, words, incident):
    d = tmp_path / "nightly"
    _state(d, age_h, last)
    got, detail, specs = _watch(monkeypatch, d)
    assert got == status and words in detail, (got, detail)
    assert bool(specs) == incident


def test_the_watcher_is_on_the_board_and_the_failure_notice_reaches_admins_only(client):
    from app.database import SessionLocal
    from app.models.platform import Notification
    from app.models.user import User
    from app.services import engineering
    from scripts import backup_alert

    assert engineering.CHECKS["backup_freshness"] is engineering.check_backup_freshness
    db = SessionLocal()
    admin = db.query(User).filter(User.role == "superadmin").first()
    saved = (admin.approval_status, admin.is_suspended)
    admin.approval_status, admin.is_suspended = "APPROVED", False
    db.commit()
    before = db.query(Notification).count()
    try:
        assert backup_alert.main(["Nightly database backup FAILED: pg_dump ended with an error"]) == 0
        new = db.query(Notification).order_by(Notification.id.desc()).limit(db.query(Notification).count() - before).all()
        admins = {u.id for u in db.query(User).filter(User.role.in_(("admin", "superadmin"))).all()}
        assert new and {n.user_id for n in new} <= admins and all("pg_dump ended with an error" in n.body for n in new)
        assert backup_alert.main([]) == 2                           # nothing to say is not sent
    finally:
        for n in db.query(Notification).filter(Notification.title == "🔴 Database backup").all():
            db.delete(n)
        admin.approval_status, admin.is_suspended = saved
        db.commit()
        db.close()
