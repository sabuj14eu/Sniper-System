"""🛫 Autonomy Readiness page read model (v4.83).

Shyam: "can i have one new page with this report weekly" — the bot
session's weekly AUTONOMY_READINESS report (the SHADOW→ARM ceremony's
scorecard) gets a first-class page instead of a `less` command on the
box.

The platform AUTHORS NOTHING here: the report arrives through the
existing doc-artifact push (kind:"doc"), stored verbatim, rendered as
plain text (no markup interpretation — a document cannot inject into
the dashboard). This module only:
- finds every pushed report whose path/title says AUTONOMY_READINESS;
- lifts the VERDICT line verbatim and colours by ITS OWN emoji;
- counts the report's own PASS / DEVELOPING / NOT RUN / FAIL words for
  the chip strip (counts of their words, never a re-grade);
- keeps every past week as history (append-only, newest current);
- goes loud when the weekly ceremony is missed: a report older than
  OVERDUE_DAYS renders OVERDUE with its age — an absent report is a
  fact, not a blank.
"""
from __future__ import annotations

import re

from sqlalchemy.orm import Session

from app.models.trading import BrainArtifact
from app.models.user import utcnow
from app.services.market_time import aware

OVERDUE_DAYS = 8         # weekly + one grace day
SCORECARD_OVERDUE_D = 2  # daily + one grace day
SCENARIO_MAX_AGE_MIN = 45  # a state older than this renders STALE
_MATCH = re.compile(r"AUTONOMY[_ ]READINESS", re.I)
_SCORE_MATCH = re.compile(r"AUTONOMY[_ ]SCORECARD", re.I)

_STATUS_WORDS = ("PASS", "DEVELOPING", "NOT RUN", "FAIL", "UNKNOWN")


def _text_of(payload: dict) -> str:
    return str(payload.get("markdown") or payload.get("text") or "")


def _verdict_line(text: str) -> str:
    for ln in text.splitlines():
        if "VERDICT" in ln.upper():
            return ln.strip()[:220]
    return ""


def _tone(verdict: str) -> str:
    """Colour from the report's OWN emoji, never re-judged."""
    if "🟢" in verdict:
        return "green"
    if "🟡" in verdict:
        return "yellow"
    if "🔴" in verdict:
        return "red"
    return "slate"


def _counts(text: str) -> dict:
    up = text.upper()
    return {w: up.count(w + ":") + up.count("**" + w) for w in _STATUS_WORDS}


def board(db: Session) -> dict:
    rows = (db.query(BrainArtifact).filter(BrainArtifact.kind == "doc")
            .order_by(BrainArtifact.created_at.desc()).limit(300).all())
    reports = []
    for r in rows:
        p = r.payload or {}
        name = " ".join(str(p.get(k) or "") for k in ("title", "path", "doc_id"))
        if not _MATCH.search(name):
            continue
        text = _text_of(p)
        verdict = _verdict_line(text)
        reports.append({
            "row_id": r.id,
            "title": str(p.get("title") or p.get("path") or "report")[:160],
            "at": aware(r.generated_at or r.created_at),
            "verdict": verdict, "tone": _tone(verdict),
            "counts": _counts(text), "text": text,
            "commit": str(p.get("commit") or "")[:12],
        })
    if not reports:
        return {"rule": "readiness-v1", "present": False,
                "note": ("no readiness report has been pushed yet — the bot "
                         "box posts it as a doc artifact (kind:\"doc\", path "
                         "containing AUTONOMY_READINESS) on the existing "
                         "artifact webhook; this page never invents one")}
    current, history = reports[0], reports[1:]
    age_d = (utcnow() - current["at"]).total_seconds() / 86400
    return {"rule": "readiness-v1", "present": True,
            "current": current, "history": history,
            "age_d": round(age_d, 1),
            "overdue": age_d > OVERDUE_DAYS,
            "overdue_note": (f"the newest report is {age_d:.0f} days old — "
                             f"the weekly ceremony has been missed; an "
                             f"absent report is a fact, not a blank"
                             if age_d > OVERDUE_DAYS else None)}


def scorecards(db: Session) -> dict:
    """Week-2: the DAILY scorecard, rendered VERBATIM below the weekly
    report. Per the bot session's explicit instruction: colour nothing,
    count nothing — the report flags its own PINE-DEPENDENT line. The
    platform adds only feed freshness: daily cadence + one grace day,
    then OVERDUE said loudly."""
    rows = (db.query(BrainArtifact).filter(BrainArtifact.kind == "doc")
            .order_by(BrainArtifact.created_at.desc()).limit(300).all())
    cards = []
    for r in rows:
        p = r.payload or {}
        name = " ".join(str(p.get(k) or "") for k in ("title", "path", "doc_id"))
        if not _SCORE_MATCH.search(name):
            continue
        cards.append({"row_id": r.id,
                      "title": str(p.get("title") or p.get("path") or "scorecard")[:160],
                      "at": aware(r.generated_at or r.created_at),
                      "text": _text_of(p)})
    if not cards:
        return {"present": False,
                "note": ("no daily scorecard pushed yet — the bot box posts "
                         "AUTONOMY_SCORECARD_<date>.md as a doc artifact; "
                         "rendered verbatim here, uncounted and uncoloured")}
    age_d = (utcnow() - cards[0]["at"]).total_seconds() / 86400
    return {"present": True, "current": cards[0], "history": cards[1:8],
            "age_d": round(age_d, 1),
            "overdue": age_d > SCORECARD_OVERDUE_D,
            "overdue_note": (f"newest daily scorecard is {age_d:.1f} days old "
                             f"— the daily push has stopped"
                             if age_d > SCORECARD_OVERDUE_D else None)}


def scenario_state(db: Session, symbol: str) -> dict:
    """🎬 The bot's LIVE scenario state for one symbol — latest POSTED
    state change (kind:"scenario"), rendered in ITS OWN words and emoji.
    The platform colours nothing and judges nothing; it only ages the
    state on the market clock and refuses to show a stale one as
    current (Freshness Law)."""
    from app.services.market_time import market_reference_time

    row = (db.query(BrainArtifact)
           .filter(BrainArtifact.kind == "scenario")
           .filter(BrainArtifact.title.like(f"{symbol} %"))
           .order_by(BrainArtifact.generated_at.desc(),
                     BrainArtifact.id.desc())
           .first())
    if row is None:
        return {"present": False,
                "note": ("no scenario posts for this symbol yet — the bot "
                         "box POSTs state changes to "
                         "/webhooks/brain/scenario; never scraped")}
    p = row.payload or {}
    as_of = aware(row.generated_at)
    age_min = (market_reference_time(symbol) - as_of).total_seconds() / 60
    stale = age_min > SCENARIO_MAX_AGE_MIN
    # v4.85 — the bot's Week-2 record is richer than state+detail; the
    # known fields render VERBATIM, each with its label. Anything the
    # bot did not send simply does not render (never manufactured).
    extras = {k: p.get(k) for k in
              ("current_state", "bias", "freshness", "pine_dependency",
               "event_phase", "macro_context", "invalidation",
               "next_thing_to_watch")
              if p.get(k) not in (None, "", [])}
    missing = p.get("missing_confirmation") or []
    return {"present": True, "symbol": symbol,
            "state": str(p.get("state", ""))[:80],
            "detail": str(p.get("detail", ""))[:200],
            "extras": extras,
            "missing_confirmation": [str(m)[:120] for m in missing][:8],
            "scenario_id": str(p.get("scenario_id", ""))[:64],
            "as_of": as_of, "age_min": round(age_min),
            "stale": stale,
            "stale_note": (f"last state change {round(age_min)}m ago "
                           f"(market clock) — older than "
                           f"{SCENARIO_MAX_AGE_MIN}m, shown as the LAST "
                           f"known state, not the current one"
                           if stale else None)}
