#!/usr/bin/env python3
"""THE ONE DOOR THE SECOND SERVER'S BACKUP KEY CAN OPEN (v5.227) — runs on the Linux HOST, as the forced
command of ONE line in `authorized_keys`. It is never run by hand and never by the platform.

WHY THIS EXISTS. 5.226 wrote `offsite_pull.ps1` to copy the nightly dump with `scp`. On 24 Nov the bot side read
the Windows box (OpenSSH 9.5) and pointed out that its `scp` speaks SFTP — so the key's line here would have to
allow the SFTP subsystem. An SFTP key that can also write its receipt back can write ANY file its Linux user can
write: `authorized_keys` itself, the platform's checkout, the brain's, v7's. A key with no passphrase, kept on
the machine the executors run on, must not be that. So the key gets no SFTP, no terminal and no forwarding; it
gets this file, which does three things and nothing else:

    last        print LAST.json — what `scripts/backup.sh` verified last night
    get         stream the ONE dump LAST.json names, at a limited rate (the line is shared with the orders)
    receipt     read a small JSON receipt on standard input, check its shape, write OFFSITE.json

WHAT IT REFUSES. Any other word; any argument that is a path; a `get` when the last run failed or the named
file is not a verified dump in this directory; a receipt that is too long, not JSON, or names a file, a sha256
or a host that do not look like one. Nothing here deletes, renames or reads outside the backup directory.

THE RECEIPT IS STILL NOT BELIEVED ON ITS WORD. The platform's watcher (`engineering.check_backup_freshness`)
turns GREEN only when the receipt names a dump this directory still holds, with that dump's own sha256.

The line in `authorized_keys` (written in the runbook only after the box's own `sshd` has been read):

    from="<the Windows box's address>",restrict,command="/usr/bin/python3 /srv/brotherbot/scripts/offsite_door.py" ssh-ed25519 AAAA… signalmesh-backup

Environment (tests only): OFFSITE_DOOR_DIR, OFFSITE_DOOR_RATE_KBIT.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
DEFAULT_DIR = HERE / "backups" / "nightly"
DUMP_RE = re.compile(r"^brotherbot-[0-9]{8}-[0-9]{4}\.dump$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
HOST_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
AT_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
RECEIPT_MAX = 4096
# 32,000 kbit/s is 4 MB a second: an 800 MB dump in about three and a half minutes. The bridge's requests are a
# few kilobytes; this leaves the line to them. It is a ceiling this side sets — the caller cannot raise it.
RATE_KBIT = 32000
CHUNK = 256 * 1024


def _dir() -> Path:
    return Path(os.environ.get("OFFSITE_DOOR_DIR") or DEFAULT_DIR)


def _log(root: Path, text: str) -> None:
    """One line per call, in the backup directory. A log that cannot be written never stops the door."""
    who = (os.environ.get("SSH_CLIENT") or "local").split()[0]
    try:
        with open(root / "offsite_door.log", "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}] {who} {text}\n")
    except OSError:
        pass


def _refuse(root: Path, why: str) -> int:
    _log(root, f"REFUSED: {why}")
    sys.stderr.write(f"offsite_door: REFUSED — {why}\n")
    return 2


def _last(root: Path) -> dict | None:
    try:
        last = json.loads((root / "LAST.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return last if isinstance(last, dict) else None


def _verified_dump(root: Path) -> tuple[Path | None, str]:
    """The dump LAST.json names, if the last run was good and the file is here. Otherwise (None, why)."""
    last = _last(root)
    if last is None:
        return None, "LAST.json is missing or unreadable — no backup has been verified here"
    if last.get("ok") is not True:
        return None, f"the last backup run here failed ({str(last.get('reason') or 'no reason recorded')[:120]})"
    name = os.path.basename(str(last.get("file") or ""))
    if not DUMP_RE.match(name):
        return None, "LAST.json names a file that is not a nightly dump"
    path = root / name
    if not path.is_file() or path.is_symlink():
        return None, f"{name} is named by LAST.json and is not in the backup directory"
    return path, ""


def do_last(root: Path, out) -> int:
    try:
        data = (root / "LAST.json").read_bytes()
    except OSError:
        return _refuse(root, "LAST.json is missing — no backup has been verified here")
    out.write(data)
    out.flush()
    _log(root, f"last: {len(data)} bytes")
    return 0


def do_get(root: Path, out, rate_kbit: int | None = None, sleep=time.sleep, clock=time.monotonic) -> int:
    path, why = _verified_dump(root)
    if path is None:
        return _refuse(root, why)
    rate = max(1, int(rate_kbit or os.environ.get("OFFSITE_DOOR_RATE_KBIT") or RATE_KBIT)) * 125   # bytes a second
    sent, started = 0, clock()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(CHUNK)
            if not chunk:
                break
            out.write(chunk)
            sent += len(chunk)
            ahead = sent / rate - (clock() - started)      # seconds this stream is ahead of its allowance
            if ahead > 0:
                sleep(ahead)
    out.flush()
    _log(root, f"get: {path.name} · {sent} bytes · {clock() - started:.0f} s")
    return 0


def check_receipt(raw: bytes) -> tuple[dict | None, str]:
    """The receipt as the six fields the pull script writes, or (None, why). Nothing else is kept."""
    if len(raw) > RECEIPT_MAX:
        return None, f"the receipt is longer than {RECEIPT_MAX} bytes"
    try:
        got = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError):
        return None, "the receipt is not JSON"
    if not isinstance(got, dict):
        return None, "the receipt is not a JSON object"
    name, sha, host, at = (str(got.get(k) or "") for k in ("file", "sha256", "host", "at"))
    if not DUMP_RE.match(name):
        return None, "the receipt's file is not a nightly dump's name"
    if not SHA_RE.match(sha.lower()):
        return None, "the receipt's sha256 is not 64 hexadecimal characters"
    if not HOST_RE.match(host):
        return None, "the receipt's host is not a machine name"
    if not AT_RE.match(at):
        return None, "the receipt's time is not written as 2026-11-24T22:45:00Z"
    try:
        size, keep = int(got.get("bytes")), int(got.get("keep"))
    except (TypeError, ValueError):
        return None, "the receipt's bytes or keep is not a number"
    if size <= 0 or not 1 <= keep <= 60:
        return None, "the receipt's bytes or keep is out of range"
    return {"file": name, "sha256": sha.lower(), "bytes": size, "host": host, "at": at, "keep": keep}, ""


def do_receipt(root: Path, inp) -> int:
    raw = inp.read(RECEIPT_MAX + 1)
    receipt, why = check_receipt(raw)
    if receipt is None:
        return _refuse(root, why)
    tmp = root / "OFFSITE.json.partial"
    tmp.write_text(json.dumps(receipt), encoding="ascii")
    os.replace(tmp, root / "OFFSITE.json")
    _log(root, f"receipt: {receipt['file']} held on {receipt['host']}")
    sys.stdout.write("receipt stored\n")
    return 0


def main(argv=None) -> int:
    root = _dir()
    if not root.is_dir():
        sys.stderr.write("offsite_door: REFUSED — the backup directory does not exist\n")
        return 2
    asked = (os.environ.get("SSH_ORIGINAL_COMMAND") if argv is None else " ".join(argv)) or ""
    words = asked.split()
    if len(words) != 1:
        return _refuse(root, "one word is taken: last, get or receipt" + (f" (got {len(words)} words)" if words else " (got none)"))
    verb = words[0]
    if verb == "last":
        return do_last(root, sys.stdout.buffer)
    if verb == "get":
        return do_get(root, sys.stdout.buffer)
    if verb == "receipt":
        return do_receipt(root, sys.stdin.buffer)
    return _refuse(root, "one word is taken: last, get or receipt")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:            # the other side hung up mid-stream: nothing to say, nothing was changed
        sys.exit(1)
