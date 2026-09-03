"""🎯 POSITION STATE — the broker's positions, normalized, with their
DIRECTION intact (v5.19)

WHY THIS EXISTS. Shyam compared the GOLD and XRP chart pages at the same
minute. GOLD had ONE real SELL position (#1900277473, orphan/manual) and
the page rendered BOTH "🟢 BUY — POSITION OPEN" and "🔴 SELL — POSITION
OPEN". The management panel below knew the side perfectly well.

The direction was lost in one place. `chart._bot_state` took
`mgmt["positions"][0]`, wrote `stage = "ACTIVE"` (a boolean wearing a
string) and `setup = "SELL ACTIVE"` (the side, but only as display
text). `market_map.side_cards` then did `pos = stage == "ACTIVE"` and
gave BOTH directional cards the same card. Two other consumers read the
same boolean. Nothing downstream could recover the side because nothing
upstream had kept it as a field. A second position, hedged or not, was
collapsed to `[0]` and never counted.

THE INVARIANT THIS MODULE ENFORCES, from Shyam's audit:

    CURRENT BROKER POSITION > CURRENT MANAGEMENT STATE
                            > CURRENT ENTRY SIGNAL > EXPIRED PLAN

and its sharpest corollary: ONE REAL SELL POSITION MUST NEVER CAUSE BOTH
THE BUY AND THE SELL CARD TO SAY "POSITION OPEN".

THE SOURCE IS THE BROKER, ONLY. The positions here are the `Trade` rows
the bot box reports (status open), each carrying its own `direction`.
Nothing here infers a side from a signal, a plan, a bot state, a chart
level or a journal — those are exactly the sources the audit forbids.
A position whose side the broker did not send is SIDE_UNKNOWN, named,
never guessed from context.

NOT A GATE. This describes; the management engine judges; nothing here
dispatches.
"""
from __future__ import annotations

RULE = "position-state-v1"

# The states, in the audit's own vocabulary plus the two honest edges.
NONE = "NONE"
BUY_OPEN = "BUY_OPEN"
SELL_OPEN = "SELL_OPEN"
HEDGED = "HEDGED"            # at least one BUY and one SELL
MULTI = "MULTI"              # several positions, one side
SIDE_UNKNOWN = "SIDE_UNKNOWN"  # a real position with no reported side


def position_state(positions: list[dict] | None) -> dict:
    """Normalize the management panel's `positions` (one entry per open
    broker position, each with `position.side`, `position.origin`,
    `position.ticket`) into one state with the direction preserved.

    Every branch returns the same keys. Never raises.
    """
    base = {"rule": RULE, "state": NONE, "count": 0, "buy": 0, "sell": 0,
            "unknown": 0, "sides": [], "tickets": [], "origins": [],
            "orphan": False, "entry_closed": False,
            "open_sides": [], "label": "no broker position",
            "note": "no open broker position — entry logic applies"}
    rows = [p for p in (positions or []) if isinstance(p, dict)]
    if not rows:
        return base
    sides, tickets, origins = [], [], []
    for p in rows:
        pos = p.get("position") or {}
        side = str(pos.get("side") or "").upper().strip()
        sides.append(side if side in ("BUY", "SELL") else "?")
        tickets.append(str(pos.get("ticket") or "?"))
        origins.append(str(pos.get("origin") or "?"))
    buy = sides.count("BUY")
    sell = sides.count("SELL")
    unknown = sides.count("?")
    orphan = any(o == "ORPHAN" for o in origins)
    open_sides = sorted({s for s in sides if s in ("BUY", "SELL")})

    if buy and sell:
        state = HEDGED
        label = f"{len(rows)} POSITIONS OPEN — BUY {buy} / SELL {sell}"
        note = ("hedged: both directions are open on this symbol — the "
                "entry question is closed for both, and management must "
                "treat the two legs separately, never as one net position")
    elif unknown and not (buy or sell):
        state = SIDE_UNKNOWN
        label = f"{len(rows)} POSITION(S) OPEN — SIDE UNKNOWN"
        note = ("the broker reported an open position without a side — "
                "this is stale or mismatched position data, named as such; "
                "the side is never inferred from a signal, a plan or the "
                "bot state")
    elif len(rows) > 1:
        state = MULTI
        only = open_sides[0]
        label = f"{len(rows)} POSITIONS OPEN — {only} {len(rows)}"
        note = (f"{len(rows)} {only} positions are open — the entry question "
                f"is closed; each leg is managed on its own ticket")
    else:
        only = open_sides[0]
        state = BUY_OPEN if only == "BUY" else SELL_OPEN
        label = f"{only} — POSITION OPEN"
        if orphan:
            label += " (ORPHAN · manual)"
        note = (f"a real {only} position is open — the entry question is "
                f"closed for BOTH sides; management rules apply")
    if unknown and state in (HEDGED, MULTI, BUY_OPEN, SELL_OPEN):
        note += f" · {unknown} further position(s) reported without a side"
    return {**base, "state": state, "count": len(rows), "buy": buy,
            "sell": sell, "unknown": unknown, "sides": sides,
            "tickets": tickets, "origins": origins, "orphan": orphan,
            "entry_closed": True, "open_sides": open_sides,
            "label": label, "note": note}


def card_for_side(side: str, ps: dict) -> dict | None:
    """What the BUY or SELL card says when a position exists. None when
    there is no position (the caller then runs entry logic).

    The side WITH the position says POSITION OPEN and names itself. The
    OTHER side never says POSITION OPEN: it says the entry is closed and
    why. Hedged/multi say the real count on both cards.
    """
    if not ps or not ps.get("entry_closed"):
        return None
    st = ps["state"]
    if st == HEDGED:
        return {"state": "POSITIONS OPEN", "label": ps["label"],
                "note": ps["note"], "own": side in ps["open_sides"]}
    if st == SIDE_UNKNOWN:
        return {"state": "POSITION OPEN — SIDE UNKNOWN", "label": ps["label"],
                "note": ps["note"], "own": False}
    only = ps["open_sides"][0]
    if side == only:
        return {"state": "POSITION OPEN", "label": ps["label"],
                "note": ps["note"], "own": True}
    return {"state": "ENTRY CLOSED",
            "label": f"{only} position open — {side} entry closed",
            "note": (f"a {only} position is open on this symbol, so the "
                     f"entry question is closed for {side} too: a {side} "
                     f"here would be a hedge against a live position, which "
                     f"is a MANAGEMENT decision, never an entry. The "
                     f"conditions for a future {side} remain below as "
                     f"context."),
            "own": False}
