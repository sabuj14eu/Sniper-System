"""The backup acceptance check every destructive maintenance tool runs before it applies.

Taken VERBATIM out of `scripts/purge_users.py` (v5.223) so a second tool (`scripts/quarantine_seed.py`) uses the
same test instead of a copy that could drift weaker: the file must exist where the container sees it, be newer
than `max_age_h`, and be at least 10 kB (an empty or truncated dump is not a backup).
"""
from __future__ import annotations

import os
import time

MIN_DUMP_BYTES = 10_000
DEFAULT_MAX_AGE_H = 6.0


def check_dump(dump_file: str, max_age_h: float = DEFAULT_MAX_AGE_H) -> tuple[bool, str]:
    """(accepted, sentence). The sentence is the reason on a refusal and the receipt on an acceptance; the
    caller prints it and adds what was (not) changed."""
    if not dump_file or not os.path.isfile(dump_file):
        return False, (f"REFUSED: no backup at {dump_file or '(no --dump-file)'} — the container sees the host's "
                       "./backups as /backups. Run scripts/backup.sh first.")
    age_h = (time.time() - os.path.getmtime(dump_file)) / 3600.0
    size = os.path.getsize(dump_file)
    if age_h > max_age_h or size < MIN_DUMP_BYTES:
        return False, (f"REFUSED: the backup {dump_file} is {age_h:.1f} h old and {size} bytes — it must be newer "
                       f"than {max_age_h:g} h and a real dump.")
    return True, f"backup accepted: {dump_file} · {size / 1e6:.1f} MB · {age_h * 60:.0f} min old"
