"""Hash-chained, append-only engineering ledger (spec §2.3)."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

GENESIS = "0" * 64


def _h(prev: str, event: dict) -> str:
    body = json.dumps(event, sort_keys=True, default=str)
    return hashlib.sha256((prev + body).encode()).hexdigest()


class Ledger:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _rows(self) -> list[dict]:
        if not self.path.exists():
            return []
        return [json.loads(l) for l in self.path.read_text().splitlines() if l.strip()]

    def append(self, kind: str, payload: dict) -> dict:
        rows = self._rows()
        prev = rows[-1]["hash"] if rows else GENESIS
        event = {"seq": len(rows) + 1, "kind": kind,
                 "ts": datetime.now(timezone.utc).isoformat(), "payload": payload}
        row = {**event, "prev": prev, "hash": _h(prev, event)}
        with self.path.open("a") as f:
            f.write(json.dumps(row, sort_keys=True, default=str) + "\n")
        return row

    def verify(self) -> dict:
        prev, rows = GENESIS, self._rows()
        for r in rows:
            event = {k: r[k] for k in ("seq", "kind", "ts", "payload")}
            if r["prev"] != prev or _h(prev, event) != r["hash"]:
                return {"ok": False, "broken_at": r["seq"], "rows": len(rows)}
            prev = r["hash"]
        return {"ok": True, "rows": len(rows), "head": prev}
