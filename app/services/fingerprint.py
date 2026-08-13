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
    """The bot-supplied join key, if the payload carries one."""
    raw = sig.raw_payload or {}
    v = raw.get("pine_signal_id")
    return str(v) if v not in (None, "") else None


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


def lane(sig) -> str:
    """Which arm produced this row — BSv18 (analysis) or BSv7 (mechanical).
    Substring match mirroring webhooks.normalize_system (v3.2, audit
    PLAT-P0-1): 'BSv18'/'BSv18ULTIMATE' rows belong to the v18 lane."""
    s = (sig.system or "").lower()
    return "BSv7" if "v7" in s else ("BSv18" if "18" in s else "BSv7")


def pair_signals(signals: list) -> list[dict]:
    """Group a symbol's recent signals into two-lane rows joined on
    pine_signal_id; rows without the key stay single-lane. Order follows
    the newest member of each pair."""
    groups: dict[str, dict] = {}
    order: list[str] = []
    for s in signals:                    # newest-first input preserved
        key = pine_id(s) or f"solo-{s.id}"
        if key not in groups:
            groups[key] = {"pine_id": pine_id(s), "v18": None, "v7": None, "members": []}
            order.append(key)
        g = groups[key]
        g["members"].append(s)
        slot = "v18" if lane(s) == "BSv18" else "v7"
        if g[slot] is None:              # keep the newest row per lane
            g[slot] = s
    return [groups[k] for k in order]
