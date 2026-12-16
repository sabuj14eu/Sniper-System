"""scripts/restore_drill.sh, run for real with stand-ins for the two PostgreSQL programs (no server, no docker).

Audit item REC-01 (Nov 2026): the drill fed the dump through `cat file | pg_restore` under `pipefail`. A pg_restore
that ended 0 before cat had written its last byte left cat dead of SIGPIPE (141), and a backup that had restored
completely was printed as FAIL. The one tool that can prove a restore could not pass. These tests run the script
itself; the first one fails on the script as it was before 16 Dec 2026."""
import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path("scripts/restore_drill.sh")
pytestmark = pytest.mark.skipif(not Path("/proc/meminfo").exists() or shutil.which("bash") is None,
                                reason="the drill reads /proc/meminfo and runs under bash")


def _exe(path, text):
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


@pytest.fixture
def box(tmp_path):
    root = tmp_path / "root"
    (root / "scripts").mkdir(parents=True)
    (root / "backups" / "nightly").mkdir(parents=True)
    shutil.copy(SCRIPT, root / "scripts" / "restore_drill.sh")
    dump = root / "backups" / "nightly" / "brotherbot-20261216-2222.dump"
    dump.write_bytes(os.urandom(3 * 1024 * 1024))          # far more than a pipe holds
    fake = tmp_path / "fake"
    fake.mkdir()
    calls = tmp_path / "calls.log"
    # the drill's own server: pg_restore reads a little of its stdin and ends with $FAKE_RESTORE_RC
    _exe(fake / "pg_restore", '#!/bin/bash\necho "pg_restore $*" >> "$FAKE_CALLS"\nhead -c 4096 > /dev/null\n'
                              'exit "${FAKE_RESTORE_RC:-0}"\n')
    _exe(fake / "psql", '#!/bin/bash\necho "psql $*" >> "$FAKE_CALLS"\ncase "$*" in\n'
                        '  *"count(*) FROM users"*) echo "${FAKE_USERS-5}" ;;\n'
                        '  *"count(*) FROM"*) echo 7 ;;\n'
                        '  *"max(ts)"*) echo "2026-12-16 22:00" ;;\nesac\nexit 0\n')
    _exe(fake / "live", '#!/bin/bash\ncase "$*" in\n  *pg_database_size*) echo 1000000 ;;\n'
                        '  *"count(*) FROM"*) echo 9 ;;\nesac\nexit 0\n')
    env = dict(os.environ, DRILL_NO_CONTAINER="1", DRILL_EXEC=f"env PATH={fake}:{os.environ['PATH']}",
               DRILL_LIVE_PSQL=str(fake / "live"), DRILL_MEM_START_MB="1", DRILL_MEM_FLOOR_MB="0",
               DRILL_WATCH_S="1", FAKE_CALLS=str(calls))

    def run(**more):
        r = subprocess.run(["bash", str(root / "scripts" / "restore_drill.sh")], capture_output=True, text=True,
                           env=dict(env, **more), timeout=120)
        return r.returncode, r.stdout + r.stderr, (calls.read_text() if calls.exists() else "")
    return run


def test_a_restore_that_ended_well_is_a_pass_even_when_the_file_was_not_read_to_its_end(box):
    code, out, calls = box()
    assert code == 0, out
    assert "PASS" in out and "FAIL" not in out
    assert "restored in" in out and "without an error" in out
    assert "pg_restore --no-owner --no-acl --exit-on-error -d drill" in calls


def test_a_restore_that_ended_with_an_error_is_a_fail(box):
    code, out, _ = box(FAKE_RESTORE_RC="1")
    assert code == 1
    assert "FAIL" in out and "PASS" not in out


def test_a_table_that_holds_rows_live_and_none_in_the_backup_is_a_fail(box):
    code, out, _ = box(FAKE_USERS="0")
    assert code == 1
    assert "missing or empty in the restored backup" in out and "PASS" not in out


def test_it_does_not_start_when_memory_is_short_and_touches_nothing(box):
    code, out, calls = box(DRILL_MEM_START_MB="999999999")
    assert code == 3
    assert "NOT STARTED" in out
    assert "pg_restore" not in calls and "CREATE DATABASE" not in calls


def test_the_watchdog_ends_it_as_aborted_never_as_a_verdict_on_the_backup(box):
    code, out, _ = box(DRILL_MEM_FLOOR_MB="999999999", FAKE_RESTORE_RC="1")
    assert code == 4, out
    assert "ABORTED by the watchdog" in out and "NOT a verdict on the backup" in out
    assert "PASS" not in out


def test_what_it_made_is_removed_whatever_happened(box):
    for more in ({}, {"FAKE_RESTORE_RC": "1"}):
        _, _, calls = box(**more)
        assert calls.rstrip().splitlines()[-1].endswith('DROP DATABASE IF EXISTS drill')


def test_the_dump_is_not_fed_through_a_pipe():
    lines = [ln for ln in SCRIPT.read_text().splitlines() if "pg_restore" in ln and not ln.lstrip().startswith("#")]
    assert len(lines) == 1
    assert '< "$FILE"' in lines[0] and "cat " not in lines[0] and " | " not in lines[0]
