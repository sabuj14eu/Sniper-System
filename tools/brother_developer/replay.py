"""Replay engine skeleton (spec §24): same inputs through OLD and NEW,
compare the fields that matter, answer UNCHANGED / CHANGED / REGRESSION /
IMPROVEMENT / UNKNOWN. Phase 3 fills in the runners; the comparison
contract is fixed now so fixtures can be written against it."""
from __future__ import annotations

FIELDS = ("decision", "reason", "score", "entry", "sl", "tp", "risk", "size",
          "block", "execution_intent", "freshness", "account_routing")


def compare(old: dict, new: dict, fields=FIELDS) -> dict:
    if not old or not new:
        return {"verdict": "UNKNOWN", "why": "one side produced no output", "diff": {}}
    diff = {f: (old.get(f), new.get(f)) for f in fields if old.get(f) != new.get(f)}
    if not diff:
        return {"verdict": "UNCHANGED", "diff": {}}
    # a change in what would be EXECUTED is a behaviour change, full stop —
    # improvement vs regression is a human/evidence verdict, never inferred
    return {"verdict": "CHANGED", "diff": diff,
            "note": "BEHAVIOR CHANGED — even if every test passes; classify "
                    "IMPROVEMENT/REGRESSION from replay evidence, not from here"}
