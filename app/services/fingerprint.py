"""Signal fingerprints — P2 item 8 (v2.6).

Deterministic identity for every decision/setup, for deduplication,
performance attribution and v7/v18/AI comparison. Research only — the
fingerprint never changes trading behavior.

The bot now ships `pine_signal_id` in the payload (append-only contract:
it rides in raw_payload untouched). When present, it IS the join key —
the two arms (BSv18 analysis + BSv7 mechanical) of one Pine signal share
it. The content hash adds the platform-side identity over the decision's
own facts, so even legacy signals without pine_signal_id fingerprint
deterministically.
"""
from __future__ import annotations

import hashlib


def pine_id(sig) -> str | None:
    """The bot-supplied join key, if the payload carries one — VERBATIM.
    Part of the content fingerprint, so it never normalizes."""
    raw = sig.raw_payload or {}
    v = raw.get("pine_signal_id")
    return str(v) if v not in (None, "") else None


def pine_key(value) -> str | None:
    """v5.37 — the SAME Pine id as both arms spell it. The v7 arm keys
    some ids as EXCHANGE:SYMBOL:PINE_ID; the brain keys the bare id. One
    Pine signal, two spellings, one key: the last ':'-segment. Used for
    joining and dedupe only — the verbatim value stays in the payload
    and in the content fingerprint."""
    if hasattr(value, "raw_payload"):
        value = pine_id(value)
    if value in (None, ""):
        return None
    return str(value).split(":")[-1].strip() or None


def fingerprint(sig) -> str:
    """Deterministic content fingerprint of one signal row. Same decision
    facts → same fingerprint, forever. 16 hex chars for display."""
    from app.services.market_time import session_of

    raw = sig.raw_payload or {}
    parts = [
        pine_id(sig) or "",
        (sig.system or ""), (sig.symbol or ""), (sig.tf or ""),
        (sig.direction or ""), (sig.grade or ""),
        f"{sig.entry or 0:.6f}", f"{sig.sl or 0:.6f}", f"{sig.tp1 or 0:.6f}",
        str(raw.get("setup_type", raw.get("setup", ""))),
        session_of(sig.created_at),
        sig.created_at.strftime("%Y-%m-%d %H:%M") if sig.created_at else "",
    ]
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]


def arm_of(sig) -> str:
    """The producing source's stable key. v18/v7 are the two Pine arms;
    ANY other non-empty label (e.g. 'session_caller') is a THIRD source
    and keeps its own key — v3.4: it must never be silently counted as
    the v7 arm, which would corrupt the two-arm comparison. An empty
    label stays v7 (legacy rows predating the system field)."""
    s = (sig.system or "").lower()
    if "v7" in s:
        return "v7"
    if "18" in s:
        return "v18"
    return s[:16] if s else "v7"


def lane(sig) -> str:
    """Display name of the producing source — BSv18 (analysis), BSv7
    (mechanical), or a third source's own label (v3.4)."""
    a = arm_of(sig)
    return {"v18": "BSv18", "v7": "BSv7"}.get(a, a.upper())


def pair_signals(signals: list) -> list[dict]:
    """Group a symbol's recent signals into two-lane rows joined on
    pine_signal_id; rows without the key stay single-lane. Order follows
    the newest member of each pair."""
    groups: dict[str, dict] = {}
    order: list[str] = []
    for s in signals:                    # newest-first input preserved
        key = pine_key(s) or f"solo-{s.id}"
        if key not in groups:
            groups[key] = {"pine_id": pine_key(s), "v18": None, "v7": None, "members": []}
            order.append(key)
        g = groups[key]
        g["members"].append(s)
        slot = "v18" if lane(s) == "BSv18" else "v7"
        if g[slot] is None:              # keep the newest row per lane
            g[slot] = s
    return [groups[k] for k in order]
