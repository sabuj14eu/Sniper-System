"""v5.227 — the ONE door the second server's backup key can open (`scripts/offsite_door.py`).

The bot side read the Windows box on 24 Nov: its `scp` speaks SFTP. A key that may write its receipt over SFTP may
write any file of its Linux user, so the key is tied to this program instead. Each test is one thing the door
must do, or must refuse, run the way `sshd` runs it: as a process, with the asked word in SSH_ORIGINAL_COMMAND.
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOOR = ROOT / "scripts" / "offsite_door.py"
NAME = "brotherbot-20261124-2222.dump"


def door(tmp, asked, data=b"", rate=None):
    env = {**os.environ, "OFFSITE_DOOR_DIR": str(tmp), "SSH_ORIGINAL_COMMAND": asked, "SSH_CLIENT": "203.0.113.9 50000 22"}
    if rate:
        env["OFFSITE_DOOR_RATE_KBIT"] = str(rate)
    return subprocess.run([sys.executable, str(DOOR)], input=data, capture_output=True, env=env, timeout=60)


@pytest.fixture()
def nightly(tmp_path):
    body = os.urandom(300_000)
    (tmp_path / NAME).write_bytes(body)
    sha = hashlib.sha256(body).hexdigest()
    (tmp_path / f"{NAME}.sha256").write_text(f"{sha}  {NAME}\n")
    (tmp_path / "LAST.json").write_text(json.dumps({"ok": True, "reason": "", "file": NAME, "bytes": len(body), "sha256": sha}))
    return tmp_path, body, sha


def receipt(sha, **over):
    return json.dumps({"file": NAME, "sha256": sha, "bytes": 300000, "host": "WIN-EXEC01", "at": "2026-11-24T22:45:10Z",
                       "keep": 3, **over}).encode()


def test_last_and_get_hand_over_exactly_what_was_verified(nightly):
    tmp, body, sha = nightly
    r = door(tmp, "last")
    assert r.returncode == 0 and json.loads(r.stdout)["sha256"] == sha
    r = door(tmp, "get")
    assert r.returncode == 0 and r.stdout == body                       # byte for byte
    log = (tmp / "offsite_door.log").read_text()
    assert "203.0.113.9 last:" in log and f"get: {NAME} · 300000 bytes" in log


def test_the_copy_is_slowed_to_the_rate_this_side_sets(nightly, monkeypatch):
    """The copy shares the line the orders use. 300 kB at 800 kbit/s (100 kB a second) may not arrive in under two
    seconds — measured with the door's own clock, so the test does not sleep."""
    tmp, body, _ = nightly
    sys.path.insert(0, str(ROOT))
    from scripts import offsite_door as d

    slept = []
    now = [0.0]

    def sleep(s):
        slept.append(s)
        now[0] += s

    class Sink:
        def __init__(self):
            self.n = 0

        def write(self, b):
            self.n += len(b)

        def flush(self):
            pass

    sink = Sink()
    assert d.do_get(tmp, sink, rate_kbit=800, sleep=sleep, clock=lambda: now[0]) == 0
    assert sink.n == len(body) and 2.9 <= sum(slept) <= 3.1


@pytest.mark.parametrize("asked", ["", "ls", "get /etc/passwd", "get ../../.ssh/authorized_keys", "scp -f LAST.json",
                                   "last; id", "internal-sftp", "sh", "get brotherbot-20261124-2222.dump"])
def test_any_other_word_or_any_argument_is_refused(nightly, asked):
    tmp, _, _ = nightly
    r = door(tmp, asked)
    assert r.returncode == 2 and r.stdout == b"" and b"REFUSED" in r.stderr
    assert "REFUSED" in (tmp / "offsite_door.log").read_text()


def test_nothing_is_handed_over_when_the_last_run_failed_or_names_another_file(nightly):
    tmp, _, sha = nightly
    (tmp / "LAST.json").write_text(json.dumps({"ok": False, "reason": "dump is 12 % of the previous one", "file": NAME}))
    r = door(tmp, "get")
    assert r.returncode == 2 and r.stdout == b"" and b"failed" in r.stderr
    (tmp / "secret.txt").write_text("not a dump")
    (tmp / "LAST.json").write_text(json.dumps({"ok": True, "file": "secret.txt", "sha256": sha}))
    assert door(tmp, "get").returncode == 2
    (tmp / "LAST.json").write_text(json.dumps({"ok": True, "file": "../../etc/brotherbot-20261124-2222.dump", "sha256": sha}))
    r = door(tmp, "get")                               # a path is cut to its last part, which IS the verified dump here
    assert r.returncode == 0 and len(r.stdout) == 300_000
    (tmp / NAME).unlink()
    assert door(tmp, "get").returncode == 2            # named, and not there


def test_a_receipt_is_stored_as_six_checked_fields_and_the_watcher_turns_green_on_it(nightly, monkeypatch):
    tmp, _, sha = nightly
    r = door(tmp, "receipt", receipt(sha, extra="x" * 50, file=NAME))
    assert r.returncode == 0 and b"receipt stored" in r.stdout
    stored = json.loads((tmp / "OFFSITE.json").read_text())
    assert stored == {"file": NAME, "sha256": sha, "bytes": 300000, "host": "WIN-EXEC01", "at": "2026-11-24T22:45:10Z", "keep": 3}
    from app.services import engineering

    monkeypatch.setenv(engineering.BACKUP_DIR_ENV, str(tmp))
    colour, text, _ = engineering.check_backup_freshness(None)
    assert colour == "GREEN" and "held on WIN-EXEC01" in text


@pytest.mark.parametrize("bad", [
    b"not json", b"[1, 2]", b"{}",
    receipt("0" * 64, file="../LAST.json"), receipt("0" * 64, file="authorized_keys"),
    receipt("xyz"), receipt("0" * 64, host="a b; rm -rf /"), receipt("0" * 64, at="yesterday"),
    receipt("0" * 64, bytes="many"), receipt("0" * 64, keep=0), receipt("0" * 64) + b" " * 5000,
])
def test_a_receipt_that_does_not_look_like_one_is_refused_and_nothing_is_written(nightly, bad):
    tmp, _, _ = nightly
    r = door(tmp, "receipt", bad)
    assert r.returncode == 2 and not (tmp / "OFFSITE.json").exists() and not (tmp / "OFFSITE.json.partial").exists()


def test_a_receipt_for_a_dump_with_another_sha256_is_stored_but_never_believed(nightly, monkeypatch):
    """The door checks SHAPE. Belief is the watcher's: it compares the receipt with the dump's own recorded sha256."""
    tmp, _, _ = nightly
    assert door(tmp, "receipt", receipt("f" * 64)).returncode == 0
    from app.services import engineering

    monkeypatch.setenv(engineering.BACKUP_DIR_ENV, str(tmp))
    colour, text, _ = engineering.check_backup_freshness(None)
    assert colour == "AMBER" and "sha256 that is not this dump's" in text


def test_the_windows_script_speaks_only_the_three_words_and_never_scp():
    """`offsite_pull.ps1` cannot run here (no Windows). What can be held: it calls no scp or sftp, every call goes
    through one function with a fixed option set, and the words it sends are the door's."""
    text = (ROOT / "scripts" / "offsite_pull.ps1").read_text(encoding="utf-8")
    code = text.split("#>", 1)[1]
    assert "scp" not in code and "sftp" not in code
    assert sorted(set(__import__("re").findall(r'Invoke-Door "(\w+)"', code))) == ["get", "last", "receipt"]
    for must in ("BatchMode=yes", "StrictHostKeyChecking=yes", "UserKnownHostsFile=$KnownHosts", "IdentitiesOnly=yes",
                 "RedirectStandardOutput = $true", "BaseStream.CopyTo($fs)", "Test-Path $KnownHosts"):
        assert must in code, must
    assert " > " not in code                         # PowerShell 5.1's redirection re-encodes bytes as text
    assert 'System32\\OpenSSH\\ssh.exe' in code and '$psi.FileName = $SshExe' in code     # not the task's PATH


def test_the_windows_script_is_plain_ascii_and_is_served_with_its_hash(client):
    """Windows PowerShell 5.1 reads a script without a byte-order mark in the machine's code page. The long dash
    the first draft carried is E2 80 94 there, and 0x94 is a curly quote PowerShell takes as a double quote: five
    strings ended early and the file would not have parsed (the bot side read the bytes, 24 Nov). And the file
    reaches that box by the platform's own download route, with the hash computed from the same bytes."""
    raw = (ROOT / "scripts" / "offsite_pull.ps1").read_bytes()
    high = [(i, b) for i, b in enumerate(raw) if b > 127]
    assert not high, f"non-ASCII bytes at {high[:5]}"
    assert b"\r" not in raw
    r = client.get("/downloads/offsite-pull.ps1")
    assert r.status_code == 200 and r.content == raw and r.headers["content-type"].startswith("text/plain")
    assert "offsite_pull.ps1" in r.headers.get("content-disposition", "")
    h = client.get("/downloads/offsite-pull.ps1.sha256")
    assert h.status_code == 200 and h.text.strip() == hashlib.sha256(raw).hexdigest()
