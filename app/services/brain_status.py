"""🧠 BRAIN LIVENESS — is the council actually deciding right now? (v4.9)

The bot box posts a `brain_status` artifact every 30 minutes carrying
`council_paused` (e.g. "ai_budget") and its real week spend against its
cap. This module reads it.

WHY IT EXISTS (Iron Rule 5, applied across the boundary): when the brain's
AI budget runs out the council fails CLOSED — correct and safe, but it
produces *no signals*, which on a dashboard is indistinguishable from a
quiet market. A WAIT because nobody voted is not a WAIT because the setup
was poor. This makes the two distinguishable.

Freshness: the post cadence is 30 minutes, so a status older than three
missed posts is STALE and is never read as "running fine" — the same
3-interval tolerance the candle feeds use.
"""
from __future__ import annotations

from app.models.trading import BrainArtifact
from app.models.user import utcnow
from app.services.market_time import aware

POST_EVERY_MIN = 30
STALE_AFTER_MIN = POST_EVERY_MIN * 3       # three missed posts


def latest_status(db) -> dict:
    row = (db.query(BrainArtifact)
           .filter(BrainArtifact.kind == "brain_status")
           .order_by(BrainArtifact.created_at.desc()).first())
    # Every branch returns the SAME keys: a template that has to guess
    # which fields exist is one refactor away from hiding a paused council.
    blank = {"state": "UNKNOWN", "paused": None, "age_min": None, "at": None,
             "spend_usd": None, "cap_usd": None, "stale": True,
             "post_every_min": POST_EVERY_MIN}
    if row is None:
        return {**blank,
                "note": "the brain has not posted a status yet — council "
                        "liveness is UNKNOWN, which is not the same as healthy"}
    p = row.payload or {}
    ts = aware(row.generated_at or row.created_at)
    age_min = int((utcnow() - ts).total_seconds() // 60)
    paused = p.get("council_paused") or None
    stale = age_min > STALE_AFTER_MIN
    return {
        **blank,
        "state": "STALE" if stale else ("PAUSED" if paused else "RUNNING"),
        "paused": paused, "age_min": age_min, "at": ts,
        "spend_usd": p.get("week_spend_usd"), "cap_usd": p.get("week_cap_usd"),
        "stale": stale, "post_every_min": POST_EVERY_MIN,
        "note": (f"status is {age_min}m old (cadence {POST_EVERY_MIN}m) — "
                 f"treated as STALE, not as running"
                 if stale else
                 f"council PAUSED: {paused} — an absence of signals right now "
                 f"means nobody voted, NOT that every setup was poor"
                 if paused else
                 "council reported running at its last post"),
    }
