"""Structured engineering memory (spec §20/§21): bugs, fixes, ADRs as
JSON/Markdown records with a fixed schema — never vague AI memory."""
from __future__ import annotations

import json
from pathlib import Path

REQUIRED = ("id", "date", "repo", "commit", "problem", "root_cause", "solution",
            "tests", "risk", "status", "files", "do_not_reintroduce")
RISK = ("P0", "P1", "P2", "P3", "P4")
STATUS = ("open", "resolved", "watch", "rejected")


def validate(rec: dict) -> list[str]:
    bad = [f"missing {k}" for k in REQUIRED if k not in rec]
    if rec.get("risk") not in RISK:
        bad.append(f"risk {rec.get('risk')!r} not in {RISK}")
    if rec.get("status") not in STATUS:
        bad.append(f"status {rec.get('status')!r} not in {STATUS}")
    return bad


class Memory:
    def __init__(self, root: Path):
        self.root = Path(root)
        (self.root / "bugs").mkdir(parents=True, exist_ok=True)
        (self.root / "adr").mkdir(parents=True, exist_ok=True)

    def add_bug(self, rec: dict) -> Path:
        bad = validate(rec)
        if bad:
            raise ValueError("; ".join(bad))
        p = self.root / "bugs" / f"{rec['id']}.json"
        p.write_text(json.dumps(rec, indent=2, sort_keys=True))
        return p

    def bugs(self) -> list[dict]:
        return [json.loads(p.read_text()) for p in sorted((self.root / "bugs").glob("*.json"))]

    def adrs(self) -> list[str]:
        return [p.stem for p in sorted((self.root / "adr").glob("ADR-*.md"))]

    def touching(self, path_fragment: str) -> list[dict]:
        """What memory says before you touch this file (spec §3.1)."""
        return [b for b in self.bugs() if any(path_fragment in f for f in b["files"])]
