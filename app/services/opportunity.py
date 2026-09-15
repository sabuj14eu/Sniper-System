"""Canonical SignalOpportunity — one market opportunity, many observers
(v3.0.1, explicit user architecture decision).

BSv18 and BSv7 both receive the SAME Pine signal, so two Signal rows with
one pine_signal_id are one opportunity with two bot responses — never two
independent research opportunities. Structure:

    🧪 ONE OPPORTUNITY  (pine_signal_id + symbol [+ time])
        🟣 Pine origination (the levels)
        🧠 BSv18 response  (council arm)
        🤖 BSv7 response   (mechanical arm)
        🔬 AI Session Call (the genuinely independent blind lane)

Key: PINE_ID when the payload carries pine_signal_id; otherwise a
deterministic FALLBACK_ID (symbol + direction + entry + 30-min window
join) — marked as such, never silently treated as independent.

APPEND-ONLY PRESERVED: raw Signal rows are never merged, edited or
deleted. This module deduplicates the ANALYTICAL VIEW only — every
WR/PF/expectancy/net-R consumer must count opportunities, not rows.
"""
from __future__ import annotations

from app.services.fingerprint import pine_key
from app.services.market_time import aware

WINDOW_MIN = 30          # fallback join window for the two arms
ENTRY_TOL = 1e-5         # relative entry equality for the fallback key


def _arm(sig) -> str:
    # v3.2 (audit PLAT-P0-1): substring match, mirroring normalize_system —
    # historical rows stored as "BSv18" must land in the v18 arm too.
    # v3.4: one shared definition, and a third source (session_caller)
    # keeps its own arm instead of masquerading as v7.
    from app.services.fingerprint import arm_of

    return arm_of(sig)


def _entries_match(a, b) -> bool:
    # v3.2 (audit PLAT-P1-2): the FALLBACK join requires real levels on
    # BOTH sides — a levels-less row may only attach to its twin via
    # pine_signal_id, never absorb into any nearby same-direction signal.
    if a is None or b is None:
        return False
    return abs(a - b) <= max(abs(b) * ENTRY_TOL, 1e-9)


def group_signals(signals: list) -> list[dict]:
    """Deterministic grouping of Signal rows into opportunities, oldest
    first. Same pine_signal_id ⇒ same opportunity; otherwise fallback:
    same symbol + direction + matching entry within WINDOW_MIN minutes."""
    opps: list[dict] = []
    for s in sorted(signals, key=lambda x: (aware(x.created_at), x.id)):
        pid = pine_key(s)          # v5.37 — prefix-tolerant
        home = None
        if pid:                                       # authoritative join key
            home = next((o for o in reversed(opps)
                         if o["symbol"] == s.symbol and o["pine_id"] == pid), None)
        if home is None:
            for o in reversed(opps):
                if o["symbol"] != s.symbol or o["direction"] != s.direction:
                    continue
                dt_min = abs((aware(s.created_at) - o["first_ts"]).total_seconds()) / 60
                if dt_min > WINDOW_MIN:
                    continue
                if pid and o["pine_id"] and pid != o["pine_id"]:
                    continue                          # different Pine signals
                if _entries_match(s.entry, o["entry"]):
                    home = o
                    break
        if home is None:
            home = {"symbol": s.symbol, "direction": s.direction,
                    "pine_id": pid, "first_ts": aware(s.created_at),
                    "entry": s.entry, "lanes": {}, "members": []}
            opps.append(home)
        home["members"].append(s)
        home["lanes"].setdefault(_arm(s), s)          # first row per arm
        if home["pine_id"] is None and pid:
            home["pine_id"] = pid
        if home["entry"] is None and s.entry is not None:
            home["entry"] = s.entry

    for o in opps:
        o["id_kind"] = "PINE_ID" if o["pine_id"] else "FALLBACK_ID"
        # Canonical representative: the arm with complete levels, v18
        # (analysis arm) preferred — its levels/outcome speak for the
        # opportunity exactly once in every statistic.
        # v3.4: v18/v7 first, then any third source — so an opportunity
        # made only of third-source rows still has a representative.
        cands = [o["lanes"].get("v18"), o["lanes"].get("v7")] + \
                [s for k, s in o["lanes"].items() if k not in ("v18", "v7")]
        o["canonical"] = next((c for c in cands
                               if c is not None and c.entry and c.sl and c.tp1),
                              next((c for c in cands if c is not None), None))
        statuses = {(m.status or "") for m in o["members"]}
        o["production"] = ("APPROVED" if statuses & {"approved", "executed"}
                          else "BRAIN_REJECTED" if statuses & {"rejected", "cancelled"}
                          else (o["canonical"].status.upper() if o["canonical"] else "?"))
        o["arms"] = {arm: (sig.status or "?") for arm, sig in o["lanes"].items()}
        o["disagreement"] = (len({v for v in o["arms"].values()}) > 1
                             and len(o["arms"]) > 1)
    return list(reversed(opps))                       # newest first
