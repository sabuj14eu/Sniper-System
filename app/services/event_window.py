"""📅 EVENT WINDOW — defined once (v5.25, item 14)

WHY THIS EXISTS. The NY state machine checked "a high-impact event
within ±30 minutes" with its own query; the Adaptive card's news regime
had its own ±30 / ±120 minute query; the Market Map's event playbook has
its own 60/240-minute pre-window; the news lens counts a ±24h census.
Four windows, four queries, one word ("news") — and a chart could say
LOW while the desk said HIGH with nothing on either page saying that
they intentionally measured different windows.

THE CANONICAL WINDOWS (named, so a page can label which one it shows):

  EVENT_MIN   = 30    ±30m around a HIGH-impact release mapped to this
                      symbol — the desk's HIGH_NEWS_RISK / EVENT regime.
  PREPOST_MIN = 120   the PRE_EVENT / POST_EVENT display regime.
  CENSUS_H    = 24    the news lens census (released and upcoming).
  PLAYBOOK            the Market Map's event playbook keeps its own
                      pre-window per playbook (60m macro / 240m earnings)
                      and is LABELLED as a different, intentional window.

FRESHNESS LAW. A missing or dead calendar is UNKNOWN on every field —
never NONE, never LOW. `news_risk` (workspace) already decides dead vs
live from the newest stored event; this module inherits that decision
rather than inventing a second one.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.trading import EconomicEvent
from app.services.market_time import aware

RULE = "event-window-v1"
EVENT_MIN = 30
PREPOST_MIN = 120
CENSUS_H = 24

PHASES = ("UNKNOWN", "NONE", "PRE_EVENT", "EVENT", "POST_EVENT")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def event_window(db: Session, symbol: str, now: datetime | None = None) -> dict:
    """The canonical event-window facts for one symbol. Never raises."""
    now = aware(now) if now else _now()
    base = {"rule": RULE, "symbol": symbol, "as_of": now,
            "windows": {"event_min": EVENT_MIN, "prepost_min": PREPOST_MIN,
                        "census_h": CENSUS_H},
            "calendar_state": "UNKNOWN", "source_ts": None, "freshness": "UNKNOWN",
            "event": None, "event_ts": None, "window_start": None,
            "window_end": None, "phase": "UNKNOWN", "in_event_window": None,
            "minutes_to_event": None, "detail": "", "fault": ""}
    try:
        from app.routers.workspace import news_risk

        level, _ = news_risk(db)
        newest = db.query(func.max(EconomicEvent.event_time)).scalar()
        base["source_ts"] = aware(newest) if newest else None
        if level == "UNKNOWN":
            return {**base, "calendar_state": "UNKNOWN", "freshness": "UNKNOWN",
                    "detail": "calendar feed empty or dead — UNKNOWN on every "
                              "window, never NONE and never LOW"}
        base.update(calendar_state="LIVE", freshness="LIVE")
        rows = (db.query(EconomicEvent)
                .filter(EconomicEvent.impact == "high",
                        EconomicEvent.event_time >= now - timedelta(minutes=PREPOST_MIN),
                        EconomicEvent.event_time <= now + timedelta(minutes=PREPOST_MIN))
                .order_by(EconomicEvent.event_time.asc()).all())
        mine = [e for e in rows if symbol in (e.affected_symbols or [])]
        if not mine:
            return {**base, "phase": "NONE", "in_event_window": False,
                    "detail": f"no HIGH-impact event mapped to {symbol} within "
                              f"±{PREPOST_MIN}m"}
        # the nearest event by |Δt| decides the phase; an event inside the
        # ±EVENT_MIN core outranks one merely inside the pre/post band.
        ev = min(mine, key=lambda e: abs((aware(e.event_time) - now).total_seconds()))
        core = [e for e in mine
                if abs((aware(e.event_time) - now).total_seconds()) <= EVENT_MIN * 60]
        if core:
            ev = core[0]
        et = aware(ev.event_time)
        dt_min = (et - now).total_seconds() / 60
        if abs(dt_min) <= EVENT_MIN:
            phase = "EVENT"
        elif dt_min > 0:
            phase = "PRE_EVENT"
        else:
            phase = "POST_EVENT"
        return {**base, "phase": phase, "in_event_window": phase == "EVENT",
                "event": {"title": ev.title, "impact": ev.impact,
                          "currency": ev.currency, "ts": et},
                "event_ts": et,
                "window_start": et - timedelta(minutes=EVENT_MIN),
                "window_end": et + timedelta(minutes=EVENT_MIN),
                "minutes_to_event": round(dt_min, 1),
                "detail": (f"{ev.title} at {et:%H:%M} UTC — "
                           + ("inside the ±%dm EVENT window" % EVENT_MIN
                              if phase == "EVENT" else
                              f"in {dt_min:.0f}m (PRE_EVENT band, ±{PREPOST_MIN}m)"
                              if phase == "PRE_EVENT" else
                              f"{-dt_min:.0f}m ago (POST_EVENT band, ±{PREPOST_MIN}m)"))}
    except Exception as exc:                       # noqa: BLE001 — a fact, not a crash
        return {**base, "fault": f"{type(exc).__name__}: {str(exc)[:140]}",
                "detail": "event window could not be read — UNKNOWN"}
