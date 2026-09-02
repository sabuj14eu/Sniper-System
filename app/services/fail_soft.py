"""⚠️ FAIL-SOFT — a decision the council never saw, named as one (v5.18)

WHY THIS EXISTS. On 2026-09-02 the v18 brain sent a Telegram line:
"FAIL-SOFT used (2/2 today): A TVC:SILVER traded on Pine trust because
the council API failed." The platform could not show it. The mirror
carried `status: approved` with council 0/0 — identical to a routine
grade-gate Pine-trust approval — so a trade that bypassed the council
because the council was DOWN looked exactly like one the council had
chosen to wave through. Iron Rule 1 says nothing bypasses the council;
the brain's fail-soft is a documented, bounded exception to it
(FAILSOFT_MAX_PER_DAY, then fail closed), and a bounded exception that
cannot be seen is not bounded from where the reader sits.

The bot session now sends three append-only keys on every decision row:
`fail_soft` (bool), `fail_soft_reason`, `fail_soft_count`. This module
is the ONE place they are read, so every page prints the same words.

READ FROM THE RAW PAYLOAD. No column, no migration: the mirror payload
is stored verbatim (append-only contract), so the keys are already on
every row that carries them.

ABSENT IS NORMAL, NOT PROOF. Rows written before the mirror gained
these keys have none, and `fail_soft: false` is the ordinary case. In
both cases nothing renders. No page may turn absence into a positive
"council-verified" badge — that would be inferring a fact from silence.

NOT A GATE. This names a fact on a row. It decides nothing.
"""
from __future__ import annotations

# Mirrors the brain's FAILSOFT_MAX_PER_DAY default (brain main.py, audit
# P1-1, 07-31). The payload carries the count but not the ceiling; if a
# `fail_soft_max` key ever arrives it wins over this constant.
FAILSOFT_MAX_PER_DAY = 2

LABEL = "TRADED WITHOUT COUNCIL"


def _payload(obj) -> dict:
    if obj is None:
        return {}
    if isinstance(obj, dict):
        return obj.get("raw_payload", obj) if "raw_payload" in obj else obj
    raw = getattr(obj, "raw_payload", None)
    return raw if isinstance(raw, dict) else {}


def _truthy(v) -> bool:
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v != 0
    return str(v).strip().lower() in ("true", "1", "yes")


def fail_soft_of(obj) -> dict:
    """Same keys in every branch. `obj` is a Signal row, a raw payload
    dict, or None. Never raises."""
    base = {"used": False, "count": None, "max": FAILSOFT_MAX_PER_DAY,
            "reason": "", "label": "", "detail": "", "present": False}
    try:
        p = _payload(obj)
    except Exception:                       # noqa: BLE001 — a badge, not a crash
        return base
    if "fail_soft" not in p:
        return base                          # older row: absent, not asserted
    base["present"] = True
    if not _truthy(p.get("fail_soft")):
        return base                          # the normal case, by contract
    count = p.get("fail_soft_count")
    try:
        count = int(count) if count is not None else None
    except (TypeError, ValueError):
        count = None
    mx = p.get("fail_soft_max")
    try:
        mx = int(mx) if mx is not None else FAILSOFT_MAX_PER_DAY
    except (TypeError, ValueError):
        mx = FAILSOFT_MAX_PER_DAY
    reason = str(p.get("fail_soft_reason") or "").strip()
    n = f"{count}/{mx}" if count is not None else f"?/{mx}"
    return {"used": True, "count": count, "max": mx, "reason": reason,
            "present": True,
            "label": f"{LABEL}, fail-soft {n}",
            "detail": ("approved on Pine trust because the council API "
                       "failed" + (f" — {reason[:160]}" if reason else "")
                       + f". The brain allows {mx} of these per UTC day, "
                         f"then fails closed.")}
