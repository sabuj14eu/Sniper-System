"""🧭 CURRENT BIAS — one compact state, strict evidence underneath (v5.60).

WHY THIS EXISTS. The desk was technically honest and practically useless:

    BTC: covered
    Latest: HIGH impact / direction UNKNOWN
    No validated directional evidence
    event confidence UNKNOWN · direction confidence UNKNOWN

Four separate UNKNOWNs and no answer to the question a human actually
arrives with — *what does the evidence currently support?* Honesty that
takes four lines to say "nothing" is a reporting failure even when every
line is true.

SO THE ANSWER IS ONE WORD, AND THE STRICTNESS MOVES UNDERNEATH IT.

    BULLISH · BEARISH   validated out-of-sample evidence supports a side
    NEUTRAL             evidence exists and establishes NO edge
    UNKNOWN             not enough evidence to determine direction
    EVENT_PENDING       scheduled, not yet released — nothing to determine

**THESE FOUR ABSENCES ARE DIFFERENT FACTS AND MUST NOT SHARE A WORD.**
NEUTRAL is a measurement that came back flat. UNKNOWN is the absence of a
measurement. EVENT_PENDING is the absence of an *event* — the system did
not try and fail, there is nothing yet to try on. Collapsing them is what
made "bias UNKNOWN" appear beside a speech that has not happened.

ONLY VALIDATED EVIDENCE SETS THE STATE. Not the geopolitical keyword
conventions, not the dollar-inverse convention behind a figure reading.
Both are still SHOWN — labelled `convention` — because a reader wants to
know what the convention says. Neither may become the bias:

    Convention: BEARISH          ← allowed, labelled, inert
    Current Bias: BEARISH        ← only with validated evidence

If the bias could be set by a convention, this module would be the
keyword classifier again with a nicer font, which is the exact failure
v5.57 and v5.58 were built to end.

EVIDENCE LAW, ENFORCED HERE AND NOT DESCRIBED. n<20 is luck and cannot
produce a direction however clean it looks; ~20 is emerging; ~100 is
enough to judge. A validated entry that has not cleared the floor yields
UNKNOWN, and says which floor it missed.

NOT AN EXECUTION PATH. This module reads. It never places, modifies,
cancels or routes anything, it produces no entry, stop or target, and the
validated production plan remains the only executable decision.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.services.market_time import aware

RULE = "current-bias-v1"

BULLISH, BEARISH, NEUTRAL = "BULLISH", "BEARISH", "NEUTRAL"
UNKNOWN, EVENT_PENDING = "UNKNOWN", "EVENT_PENDING"
BIAS_STATES = (BULLISH, BEARISH, NEUTRAL, UNKNOWN, EVENT_PENDING)

STATE_MEANS = {
    BULLISH: "validated out-of-sample evidence supports upside",
    BEARISH: "validated out-of-sample evidence supports downside",
    NEUTRAL: "evidence exists and establishes NO directional edge",
    UNKNOWN: "not enough evidence to determine a direction",
    EVENT_PENDING: "scheduled and not yet released — there is no outcome yet",
}

# ── THE EVIDENCE LAW, AS CODE ──────────────────────────────────────────
# From CLAUDE.md: n<20 is luck, ~100 to judge. A tier is a label on a
# sample size, never a licence to round one up.
INSUFFICIENT_N = 20
JUDGEABLE_N = 100


def evidence_tier(n: int) -> dict:
    """Which side of the Evidence Law a sample falls on."""
    if n < INSUFFICIENT_N:
        return {"tier": "INSUFFICIENT", "n": n, "directional": False,
                "note": f"n={n} is below the floor of {INSUFFICIENT_N} — too "
                        f"few to believe, so no direction is produced"}
    if n < JUDGEABLE_N:
        return {"tier": "EMERGING", "n": n, "directional": True,
                "note": f"n={n} clears the floor of {INSUFFICIENT_N} but is "
                        f"under ~{JUDGEABLE_N} — emerging, not settled"}
    return {"tier": "JUDGEABLE", "n": n, "directional": True,
            "note": f"n={n} is at or above ~{JUDGEABLE_N} — enough to judge"}


def _validated_for(event_type: str, symbol: str) -> dict | None:
    """A measured, out-of-sample entry, or None. Never a convention."""
    from app.services.news_facts import VALIDATED_DIRECTIONS

    return VALIDATED_DIRECTIONS.get((event_type, symbol))


def current_bias(db: Session, symbol: str, now: datetime | None = None) -> dict:
    """The one state, plus every input that produced it.

    NEVER RAISES. A desk that cannot draw its levels because an advisory
    card threw has been made less reliable by advice.
    """
    now = aware(now) if now else datetime.now(timezone.utc)
    out = {
        "rule": RULE, "symbol": symbol, "as_of": now,
        "state": UNKNOWN, "means": STATE_MEANS[UNKNOWN],
        "reason": "", "event_type": "", "impact": "UNKNOWN",
        "event_confidence": "UNKNOWN", "direction_confidence": "UNKNOWN",
        "evidence_n": 0, "evidence_tier": "INSUFFICIENT",
        "validated": False, "convention": "", "convention_note": "",
        "news_coverage": "UNKNOWN", "fault": "",
        "authority": ("informational only — it is not a trade instruction, and "
                      "the validated production plan is the only executable one"),
    }
    try:
        from app.services.news_facts import summary
        s = summary(db, symbol, now=now)
    except Exception as exc:                     # noqa: BLE001 — state, not crash
        out["fault"] = f"bias inputs unavailable: {type(exc).__name__}"
        out["reason"] = ("the news service did not answer, so this is UNKNOWN "
                         "rather than a direction — the desk's levels are "
                         "unaffected")
        return out

    out.update({
        "news_coverage": s["news_coverage"],
        "impact": s["highest_impact"],
        "event_confidence": s["event_confidence"],
        "event_count": s["event_count"],
    })
    if s.get("fault"):
        out["fault"] = s["fault"]

    # THE CONVENTION IS CARRIED, NEVER PROMOTED. A reader may want to
    # know what it says; it may not set the state. Kept in its own field
    # with its own label so no template can render it as the bias by
    # accident — the only way to show it is to name it.
    top_type = ""
    try:
        from app.services.news_facts import for_symbol
        facts = for_symbol(db, symbol, now=now, limit=1)["facts"]
        if facts:
            top_type = facts[0]["event_type"]
            conv = facts[0]["for_symbol"].get("implication", "UNKNOWN")
            if conv in (BULLISH, BEARISH, NEUTRAL):
                out["convention"] = conv
                out["convention_note"] = (
                    f"a STATED convention would imply {conv}. It is asserted, "
                    f"never measured on this system's data, and it is NOT the "
                    f"current bias.")
    except Exception:                            # noqa: BLE001
        pass
    out["event_type"] = top_type

    if s["news_coverage"] == "NOT_COVERED":
        out["reason"] = ("no geopolitical headline can reach this asset at "
                         "all, so there is no news evidence to weigh — a gap "
                         "in the rules, not a quiet day")
        return out

    found = _validated_for(top_type, symbol) if top_type else None
    if not found:
        out["reason"] = (
            f"No validated out-of-sample relationship between "
            f"{top_type or 'this event type'} and {symbol} direction (n=0).")
        return out

    tier = evidence_tier(int(found.get("n", 0)))
    out.update({"evidence_n": tier["n"], "evidence_tier": tier["tier"],
                "direction_confidence": found.get("confidence", "UNKNOWN")})
    if not tier["directional"]:
        # A sample under the floor yields UNKNOWN, and says which floor.
        out["reason"] = (f"validated evidence exists for {top_type} → {symbol}, "
                         f"but {tier['note']}")
        out["direction_confidence"] = "UNKNOWN"
        return out

    direction = found.get("direction", UNKNOWN)
    if direction not in (BULLISH, BEARISH, NEUTRAL):
        out["reason"] = (f"the validated entry for {top_type} → {symbol} carries "
                         f"no usable direction, so nothing is claimed")
        return out

    out["state"] = direction
    out["means"] = STATE_MEANS[direction]
    out["validated"] = True
    out["reason"] = (f"Validated evidence: {top_type} event type → {symbol} "
                     f"{'upside' if direction == BULLISH else 'downside' if direction == BEARISH else 'no edge'}. "
                     f"{tier['note']}.")
    return out


def _countdown(minutes: int | None) -> str:
    """"19h 01m" — a duration a human reads, not 1141 minutes."""
    if minutes is None:
        return ""
    sign = "-" if minutes < 0 else ""
    m = abs(int(minutes))
    return f"{sign}{m // 60}h {m % 60:02d}m" if m >= 60 else f"{sign}{m}m"


def next_event(db: Session, symbol: str, now: datetime | None = None) -> dict:
    """The scheduled or just-released calendar event, as its own card.

    **EVENT_PENDING IS NOT UNKNOWN.** The desk read "bias UNKNOWN" beside
    a speech due in nineteen hours, which says the system tried to
    determine a direction and failed. It did not try: there is no outcome
    to read. Those are different facts and a reader acts differently on
    each.

    Kept separate from the bias card on purpose. CURRENT BIAS is what the
    evidence supports NOW; NEXT EVENT is what is scheduled and has not
    happened. Mixing them is how a pending speech became a verdict.
    """
    now = aware(now) if now else datetime.now(timezone.utc)
    out = {"rule": RULE, "symbol": symbol, "as_of": now, "present": False,
           "state": EVENT_PENDING, "title": "", "impact": "UNKNOWN",
           "when": None, "minutes": None, "countdown": "", "released": False,
           "actual": "", "previous": "", "change": "", "figure_bias": UNKNOWN,
           "reason": "", "fault": ""}
    try:
        from app.services.news_lens import asset_headline
        h = asset_headline(db, symbol, now=now)
    except Exception as exc:                     # noqa: BLE001
        out["fault"] = f"{type(exc).__name__}"
        out["reason"] = "the calendar did not answer, so no event is claimed"
        return out

    if h.get("fault"):
        out["fault"] = h["fault"]
    if not h.get("present"):
        out["state"] = UNKNOWN
        out["reason"] = h.get("why") or "no calendar event maps to this asset"
        return out

    out.update({"present": True, "title": h["title"], "impact": h["impact"],
                "when": h["when"], "minutes": h["minutes"],
                "countdown": _countdown(h["minutes"]),
                "released": bool(h["released"])})

    if not h["released"]:
        out["state"] = EVENT_PENDING
        out["reason"] = ("No released outcome yet. No event-derived bias is "
                         "available — the system has not tried and failed, "
                         "there is nothing yet to read.")
        return out

    # Released: show the arithmetic, then the reading — or UNKNOWN with why.
    from app.services.macro_scorecard import parse_number

    out["actual"] = h.get("actual") or _figure(db, symbol, h, "actual")
    out["previous"] = h.get("previous") or _figure(db, symbol, h, "previous")
    a, p = parse_number(out["actual"]), parse_number(out["previous"])
    if a is not None and p is not None:
        out["change"] = f"{a - p:+g}"

    bias = h.get("bias", UNKNOWN)
    out["state"] = bias if bias in (BULLISH, BEARISH, NEUTRAL) else UNKNOWN
    out["figure_bias"] = out["state"]
    out["reason"] = h.get("why") or ""
    return out


def _figure(db: Session, symbol: str, h: dict, field: str) -> str:
    """Pull actual/previous off the stored row the headline came from.

    `asset_headline` returns the reading but not the raw figures, and a
    bias without the numbers behind it is a claim the reader cannot
    re-derive (Freshness Law: every displayed number carries its
    provenance).
    """
    from datetime import timedelta

    from app.models.trading import EconomicEvent

    try:
        row = (db.query(EconomicEvent)
               .filter(EconomicEvent.title == h["title"],
                       EconomicEvent.event_time >= h["when"] - timedelta(minutes=1),
                       EconomicEvent.event_time <= h["when"] + timedelta(minutes=1))
               .first())
        return str(getattr(row, field, "") or "") if row else ""
    except Exception:                            # noqa: BLE001
        return ""
