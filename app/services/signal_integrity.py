"""🚩 SIGNAL INTEGRITY, READ-TIME — what is wrong with a mirrored row, said beside it, never stored and never used to
refuse it.

The mirror is APPEND-ONLY (Iron Rule 2): a payload is stored as sent, whatever its clock or its levels say. On the
box (3 Dec 2026) that left 47 signals dated in the future, 24,161 with a fire time after their own receipt, one
stop on the wrong side of its entry and 8 with a blank symbol or direction. None of them is altered. Two things
are derived when a row is READ:

`flags(sig)` — the names of the faults, in a fixed order:
  FUTURE_DATED       fired_at or created_at is more than 5 min ahead of the platform clock NOW
  SENDER_CLOCK_SKEW  fired_at is more than 5 min after created_at: it "fired" after the platform heard it — the
                     sender's clock, not the event (the EA senders stamp broker server time, +2h / +3h)
  STOP_WRONG_SIDE    BUY with sl >= entry, or SELL with sl <= entry
  BLANK_SYMBOL       no symbol (an orphan close; never a market named NONE)
  BLANK_DIRECTION    direction is neither BUY nor SELL

`birth(sig, now)` — the time a freshness rule may count from. It is `fired_at` when the sender gave one, EXCEPT
when that stamp is still ahead of the platform clock: a stamp from the future is a clock fault (two witnesses
disagree), so the age is counted from RECEIPT and the row says by how much the clock is ahead. Without this a
plan heard 30 hours ago with a fire time two hours ahead read "-2.0h old": LIVE, VALID, counted. This is the rule
`market_facts.signal_fact` has applied since v5.124, shared — no threshold is moved.

NOT DONE HERE, and said plainly: a fire time that is skewed but already in the PAST (the 24,161) still dates the
row; such a plan outlives its 12 h by the sender's skew. Counting those from receipt would shorten the life of
every EA plan and is a decision, not a tidy-up.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.models.user import utcnow

TOLERANCE = timedelta(minutes=5)
FUTURE_DATED, SENDER_CLOCK_SKEW = "FUTURE_DATED", "SENDER_CLOCK_SKEW"
STOP_WRONG_SIDE, BLANK_SYMBOL, BLANK_DIRECTION = "STOP_WRONG_SIDE", "BLANK_SYMBOL", "BLANK_DIRECTION"


def _aware(ts: datetime | None) -> datetime | None:
    if ts is None:
        return None
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def flags(sig, now: datetime | None = None) -> list[str]:
    now = _aware(now) or utcnow()
    fired, heard = _aware(getattr(sig, "fired_at", None)), _aware(getattr(sig, "created_at", None))
    out = []
    if (fired is not None and fired > now + TOLERANCE) or (heard is not None and heard > now + TOLERANCE):
        out.append(FUTURE_DATED)
    if fired is not None and heard is not None and fired > heard + TOLERANCE:
        out.append(SENDER_CLOCK_SKEW)
    direction = (sig.direction or "").upper()
    if sig.entry is not None and sig.sl is not None and (
            (direction == "BUY" and sig.sl >= sig.entry) or (direction == "SELL" and sig.sl <= sig.entry)):
        out.append(STOP_WRONG_SIDE)
    if not (sig.symbol or "").strip():
        out.append(BLANK_SYMBOL)
    if direction not in ("BUY", "SELL"):
        out.append(BLANK_DIRECTION)
    return out


def birth(sig, now: datetime | None = None) -> tuple[datetime, float, float | None]:
    """(born, age in hours, hours the sender's clock is ahead or None). See the module header."""
    now = _aware(now) or utcnow()
    heard = _aware(sig.created_at) or now
    born = _aware(sig.fired_at) or heard
    ahead = None
    if born > now + TOLERANCE:
        ahead = round((born - now).total_seconds() / 3600, 1)
        born = heard
    return born, (now - born).total_seconds() / 3600, ahead
