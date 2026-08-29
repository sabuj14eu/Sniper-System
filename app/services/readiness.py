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

OVERDUE_DAYS = 8   # weekly + one grace day
_MATCH = re.compile(r"AUTONOMY[_ ]READINESS", re.I)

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
