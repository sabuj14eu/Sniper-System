"""📰 NEWS LENS — three questions, three answers, never one word (v5.16)

WHY THIS EXISTS. The desk chip said "news LOW" while the Daily Brief on
the same screen said news risk was HIGH. Both were true. They were
answers to DIFFERENT QUESTIONS, and nothing on the page said which
question either one had been asked.

The platform has always measured three distinct things and called them
all "news":

  calendar_risk  How close is the next HIGH-impact event on ANY asset?
                 Scope: the whole calendar. Vocabulary: HIGH/ELEVATED/
                 LOW/UNKNOWN. This is a CLOCK reading, not a judgement
                 about this symbol.

  symbol_news    Does that next HIGH-impact event affect THIS symbol,
                 and how close is it? Scope: this symbol, forward only.
                 Vocabulary: HIGH/ELEVATED/LOW/UNKNOWN. This is the one
                 the planner's NEWS gate reads.

  event_window   What is the strongest impact class RECORDED in the ±24h
                 window for this symbol — released events included?
                 Scope: this symbol, backward and forward. Vocabulary:
                 HIGH/MEDIUM/LOW/NONE_RECORDED/UNKNOWN. This is a census
                 of a window, not a proximity reading, which is why its
                 words are impact CLASSES and not risk levels.

A symbol can honestly read LOW on the second and HIGH on the third at
the same instant: nothing high-impact is coming, and something
high-impact already landed. That is not a contradiction; presenting the
two without their questions was the bug.

FRESHNESS LAW. A dead or empty calendar is UNKNOWN on every dimension.
It is never LOW — "no rows" proves nothing about the world, and this
system has already paid once for a feed that read LOW forever off its
leftovers.

NOT A GATE. This is a naming layer over measurements the platform
already makes. It changes no threshold and no decision: `symbol_news`
carries the identical value the planner has always gated on.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.trading import EconomicEvent
from app.services.market_time import aware

RULE = "news-lens-v1"

# The window the event census covers, in hours either side of now. Kept
# equal to the Brief's NEWS_WINDOW_H so the two never disagree by
# construction.
WINDOW_H = 24

_IMPACT_RANK = {"high": 3, "medium": 2, "low": 1}

QUESTIONS = {
    "calendar_risk": "How close is the next HIGH-impact event on ANY asset?",
    "symbol_news": "Does that next HIGH-impact event affect THIS symbol, "
                   "and how close is it?",
    "event_window": f"What is the strongest impact class recorded in the "
                    f"±{WINDOW_H}h window for this symbol, released events "
                    f"included?",
}
SCOPES = {
    # "calendar-wide" is load-bearing wording, not a phrasing choice: a
    # v4.7 test pins it into the Brief's narrative, because the live-page
    # finding that produced it was "news ELEVATED" printed beside a list
    # of only low-impact GOLD events.
    "calendar_risk": "calendar-wide (any asset) · forward only",
    "symbol_news": "this symbol · forward only",
    "event_window": f"this symbol · ±{WINDOW_H}h, released and upcoming",
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def news_lens(db: Session, symbol: str, now: datetime | None = None) -> dict:
    """Never raises. Same keys in every branch, each dimension carrying
    the question it answers so a reader can never compare two of them as
    if they were the same measurement."""
    now = aware(now) if now else _utcnow()
    base = {"rule": RULE, "symbol": symbol, "as_of": now,
            "window_h": WINDOW_H, "dims": [], "disagree": False,
            "fault": ""}
    try:
        from app.routers.workspace import news_risk

        level, ev = news_risk(db)
        cal = str(level or "UNKNOWN")
        affects = bool(ev and symbol in (ev.affected_symbols or []))
        sym = "UNKNOWN" if cal == "UNKNOWN" else (cal if affects else "LOW")

        if cal == "UNKNOWN":
            window = "UNKNOWN"
            window_detail = ("calendar feed is empty or dead — an absent "
                             "window proves nothing about the world")
            counted = 0
        else:
            rows = (db.query(EconomicEvent)
                    .filter(EconomicEvent.event_time >= now - timedelta(hours=WINDOW_H),
                            EconomicEvent.event_time <= now + timedelta(hours=WINDOW_H))
                    .all())
            mine = [e for e in rows if symbol in (e.affected_symbols or [])]
            counted = len(mine)
            best = max((_IMPACT_RANK.get((e.impact or "").lower(), 0)
                        for e in mine), default=0)
            window = {3: "HIGH", 2: "MEDIUM", 1: "LOW"}.get(best, "NONE_RECORDED")
            window_detail = (f"{counted} event(s) mapped to {symbol} in the "
                             f"window" if counted else
                             "no event in the window maps to this symbol")
    except Exception as exc:                    # noqa: BLE001 — state, not crash
        return {**base, "fault": f"{type(exc).__name__}: {str(exc)[:140]}"}

    dims = [
        {"dim": "calendar_risk", "label": "calendar risk", "value": cal,
         "question": QUESTIONS["calendar_risk"], "scope": SCOPES["calendar_risk"],
         "detail": (f"next high-impact event: {ev.title[:70]}" if ev
                    else "no high-impact event scheduled ahead"
                         if cal != "UNKNOWN" else
                         "calendar empty or dead — UNKNOWN, never LOW"),
         "alarming": cal in ("HIGH", "ELEVATED", "UNKNOWN")},
        {"dim": "symbol_news", "label": "symbol news", "value": sym,
         "question": QUESTIONS["symbol_news"], "scope": SCOPES["symbol_news"],
         "detail": (f"that event maps to {symbol}" if affects else
                    f"the next high-impact event does not map to {symbol}"
                    if cal != "UNKNOWN" else
                    "calendar empty or dead — UNKNOWN, never LOW"),
         "alarming": sym in ("HIGH", "ELEVATED", "UNKNOWN"),
         "note": "this is the dimension the planner's NEWS gate reads"},
        {"dim": "event_window", "label": "event window", "value": window,
         "question": QUESTIONS["event_window"], "scope": SCOPES["event_window"],
         "detail": window_detail, "count": counted,
         "alarming": window in ("HIGH", "UNKNOWN"),
         "note": "impact CLASSES, not risk levels — a released HIGH stays "
                 "HIGH here after it has stopped being a risk"},
    ]
    # Not a warning — a reading aid. Different words across dimensions is
    # the NORMAL case, and the page says so rather than letting the
    # reader discover it as an apparent contradiction.
    values = {d["value"] for d in dims}
    return {**base, "dims": dims, "disagree": len(values) > 1,
            "calendar_risk": cal, "symbol_news": sym, "event_window": window}
