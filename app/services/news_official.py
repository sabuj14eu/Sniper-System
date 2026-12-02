"""v5.244 - OFFICIAL ACTUALS beside the calendar feed's own.

The calendar feed the bot side posts carries forecast and previous and, as witnessed on the box on
2026-12-02 (202 released events in 14 days, 0 with an actual), never an actual. The macro engine
already reads the official series for the US indicators it tracks and stamps each number with its
source and period. This module only looks those up for a calendar row.

LAWS:
- THE FEED'S `actual` IS NEVER TOUCHED. The official figure travels in its own key with its source.
- EXACT RELEASE ONLY. A row gets a figure only when the engine tied that indicator to THIS calendar
  row: the same title and the same release instant. No nearest match, no carry from another month.
- The engine is a snapshot. No snapshot, or one older than MAX_AGE_S, means no figure and `state` says why
  (Freshness Law: missing is UNKNOWN, never a value).
- US indicators only: the engine tracks no other currency. Other rows simply have no key.
- It is the official series' number in the engine's own transform (a month-on-month % computed from
  the index), so it can differ in the last digit from the headline; `note` says so.
Read-only. Nothing here gates, scores or dispatches.
"""
from __future__ import annotations

from datetime import datetime, timezone

RULE = "news-official-actual-v1"
MAX_AGE_S = 6 * 3600   # the engine refreshes every ten minutes; a monthly figure read within six hours is
                       # the same figure. Older than that the engine is not running and nothing is shown.
NOTE = ("official_actual is the macro engine's reading of the official series (source and period beside it) "
        "for this exact release; computed from the series, so the last digit can differ from the headline. "
        "US indicators the engine tracks only. The feed's own `actual` is untouched.")


def _epoch(v) -> int | None:
    if not v:
        return None
    try:
        d = v if isinstance(v, datetime) else datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return int(d.timestamp())


def official_actuals(db) -> dict:
    """{by_release: {(title, epoch): {...}}, state, ...}. Never raises."""
    out = {"rule": RULE, "state": "UNKNOWN", "as_of": None, "indicators": 0, "with_actual": 0,
           "note": NOTE, "by_release": {}}
    try:
        from app.services.macro_engine_snapshot import ENGINE

        snap = ENGINE.cached(db)
    except Exception as exc:                               # noqa: BLE001 - the calendar still serves
        out["state"] = "FAULT"
        out["note"] = f"{NOTE} The engine snapshot could not be read ({type(exc).__name__})."
        return out
    if not snap:
        out["state"] = "NO SNAPSHOT"
        return out
    out["state"] = str(snap.get("snap_state") or "UNKNOWN")
    at = snap.get("snap_as_of")
    if at:
        out["as_of"] = datetime.fromtimestamp(float(at), tz=timezone.utc).isoformat()
    facts = snap.get("indicators") or []
    out["indicators"] = len(facts)
    age = snap.get("snap_age_s")
    out["age_s"] = age
    if age is None or float(age) > MAX_AGE_S:
        out["state"] = "STALE"
        return out                                         # an engine this old gives no figure
    for f in facts:
        if not isinstance(f, dict) or f.get("actual") is None or not f.get("actual_source"):
            continue
        title, when = f.get("title"), _epoch(f.get("release_at"))
        if not title or when is None:
            continue
        out["with_actual"] += 1
        out["by_release"][(title, when)] = {
            "value": f["actual"], "unit": f.get("unit") or "", "source": f["actual_source"],
            "period": f.get("actual_period"), "indicator": f.get("label")}
    return out
