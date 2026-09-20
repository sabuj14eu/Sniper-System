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


# ─────────────────────────────────────────────────────────────────────────
# 📰 ASSET HEADLINE (v5.49) — one line, for THIS asset, beside its name.
#
# PER-SYMBOL BY CONSTRUCTION. It reads only events whose `affected_symbols`
# contain the symbol, and when none does it says so. There is deliberately
# NO fallback to "the next big event" — a fallback is exactly how the same
# headline ends up printed beside all twenty markets, which tells a reader
# nothing and looks like it tells them something.
#
# THE BIAS IS ARITHMETIC, NOT AN OPINION. Released actual vs previous gives
# a USD direction by the scorecard's fixed per-indicator rule; the asset's
# own stated convention (reaction.INVERSE_TO_DXY — a convention, versioned,
# not a discovered fact) turns that into a bias for this asset. Not
# released, not parseable, or no stated convention → UNKNOWN. Never a guess.
#
# WHAT IT CANNOT SEE, AND SAYS SO. The only feed behind this is the
# economic calendar. Wars, strikes, emergency alerts and central-bank
# surprises are not in it and will never appear here. A quiet headline is
# therefore NOT a quiet world — the page says that in words, because the
# day it matters is the day someone reads silence as calm.
# ─────────────────────────────────────────────────────────────────────────

HEADLINE_RULE = "asset-headline-v1"
HEADLINE_WINDOW_H = 48
FEED_SCOPE = ("economic calendar only — geopolitical and breaking news are "
              "NOT in this feed and cannot appear here; silence here is not "
              "a quiet world")


def asset_headline(db: Session, symbol: str, now: datetime | None = None) -> dict:
    """The one event that matters most for THIS symbol. Never raises."""
    from app.services.macro_scorecard import (BEARISH, BULLISH, UNKNOWN,
                                              _match, CATEGORIES, direction)

    now = aware(now) if now else _utcnow()
    out = {"rule": HEADLINE_RULE, "symbol": symbol, "as_of": now,
           "present": False, "title": "", "impact": "", "when": None,
           "minutes": None, "released": False, "usd": UNKNOWN,
           "bias": UNKNOWN, "why": "", "scope": FEED_SCOPE, "fault": ""}
    try:
        rows = (db.query(EconomicEvent)
                .filter(EconomicEvent.event_time >= now - timedelta(hours=HEADLINE_WINDOW_H),
                        EconomicEvent.event_time <= now + timedelta(hours=HEADLINE_WINDOW_H))
                .all())
        mine = [e for e in rows if symbol in (e.affected_symbols or [])]
        if not mine:
            out["why"] = (f"no calendar event in ±{HEADLINE_WINDOW_H}h maps to {symbol}. "
                          "Another asset's headline is not this asset's news, so none "
                          "is shown")
            return out
        # Strongest first, then nearest to now — a HIGH four hours out beats
        # a LOW ten minutes away, which is the order a desk actually cares about.
        best = min(mine, key=lambda e: (-_IMPACT_RANK.get((e.impact or "").lower(), 0),
                                        abs((aware(e.event_time) - now).total_seconds())))
        ts = aware(best.event_time)
        out.update({"present": True, "title": best.title[:120],
                    "impact": (best.impact or "").upper() or "UNKNOWN",
                    "when": ts, "minutes": round((ts - now).total_seconds() / 60),
                    "released": best.actual not in (None, "")})

        higher = None
        for _cat, patterns in CATEGORIES:
            hit = _match(best.title, patterns)
            if hit:
                higher = hit[1]
                break
        if not out["released"]:
            out["why"] = ("not released yet — a scheduled event has no figure, "
                          "so it carries no bias")
            return out
        if higher is None:
            out["why"] = (f"released ({best.actual}), but this indicator has no stated "
                          "direction rule, so its USD effect is UNKNOWN rather than guessed")
            return out
        usd = direction(best.actual, best.previous, higher)
        out["usd"] = usd
        if usd in (BULLISH, BEARISH):
            from app.services.reaction import INVERSE_TO_DXY

            if symbol in INVERSE_TO_DXY:
                out["bias"] = "BEARISH" if usd == BULLISH else "BULLISH"
                out["why"] = (f"{best.actual} vs {best.previous} previous → {usd}; "
                              f"{symbol} is stated INVERSE to the dollar, so the bias "
                              "flips. A stated convention, not a measured fact")
            else:
                out["bias"] = "BULLISH" if usd == BULLISH else "BEARISH"
                out["why"] = (f"{best.actual} vs {best.previous} previous → {usd}; "
                              f"{symbol} has no inverse convention, so it follows the dollar")
        else:
            out["why"] = (f"released ({best.actual} vs {best.previous} previous) but the "
                          "comparison is not directional")
        return out
    except Exception as exc:                    # noqa: BLE001 — state, not crash
        out["fault"] = f"{type(exc).__name__}: {str(exc)[:120]}"
        return out


def _calendar_headline(db: Session, symbol: str, now: datetime) -> dict:
    """The calendar arm, kept as its own function so the geo arm can be
    compared against it rather than bolted into it."""
    return asset_headline(db, symbol, now)


def headline_for(db: Session, symbol: str, now: datetime | None = None) -> dict:
    """The one line beside the asset, across BOTH feeds.

    WHICH ONE WINS, AND WHY IT IS NOT "THE CALENDAR ALWAYS". A released
    figure is arithmetic and a headline is an inference, so the calendar
    has the stronger CLAIM — but a HIGH geopolitical event is the more
    important FACT, and the day this feature was asked for was a day when
    the calendar had nothing and the world had everything. Ranking by
    claim-strength would have reproduced exactly the blindness it was
    built to fix.

    So severity decides what is SHOWN, and `kind` says what kind of claim
    the reader is looking at: FIGURE (arithmetic, from a release) or
    HEADLINE (inference, from keywords). Both are listed when both exist,
    so a loud headline never hides a released number.
    """
    from app.services import geo_news

    now = aware(now) if now else _utcnow()
    cal = _calendar_headline(db, symbol, now)
    cal["kind"] = "FIGURE"
    cal["authority"] = ("a released figure compared against its own previous — "
                        "arithmetic, the stronger claim")

    out = {"rule": HEADLINE_RULE, "symbol": symbol, "as_of": now,
           "calendar": cal, "geo": None, "feed": None, "shown": cal,
           # ABSENCE IS NOT ZERO. False means no geopolitical headline can
           # reach this asset at all — not that none arrived today. The
           # template must be able to tell those apart, or an asset this
           # feed is structurally blind to looks permanently calm.
           "geo_covers": geo_news.covers(symbol),
           "geo_gap_reason": geo_news.NO_CONVENTION_REASON.get(
               symbol, "no category in geo_news.py lists this symbol, so no "
                       "geopolitical headline can reach it — this is a gap in "
                       "the rules, not a quiet day")}
    try:
        row = geo_news.for_symbol(db, symbol, now)
        out["feed"] = geo_news.feed_state(db, now)
        if row is not None:
            bias, why = geo_news.bias_for(symbol, _geo_direction(row))
            minutes = round((now - aware(row.published_at)).total_seconds() / 60)
            out["geo"] = {
                "kind": "HEADLINE", "present": True, "title": row.headline,
                "impact": row.severity, "category": row.category,
                "source": row.source, "url": row.url, "when": aware(row.published_at),
                "minutes": -minutes, "released": True, "bias": bias,
                "why": f"{row.mapping_note} · {why}",
                "authority": ("a keyword match over a headline — an INFERENCE, "
                              "weaker than a released figure; it cannot read a "
                              "sentence, only spot a word"),
                "scope": FEED_SCOPE,
            }
            # Severity decides what is shown; a HIGH headline outranks a
            # MEDIUM print, because importance is not the same as certainty.
            #
            # A TIE GOES TO THE HEADLINE, and this was found by a test rather
            # than reasoned in advance: with `>` a HIGH scheduled release hid
            # a HIGH war headline, which is precisely the blindness this arm
            # was built to end. The tie-break is not a preference for the
            # weaker claim — it is that the calendar item already appears in
            # three other places on this desk (the news dimensions, the event
            # list, the macro board) while the geopolitical headline has no
            # other home. On equal severity, show the one that is nowhere
            # else, and carry the figure directly beneath it.
            # ...but a headline that claims NO DIRECTION never displaces a
            # released figure that does. Severity ranks importance; it does
            # not make an unreadable line worth more than an arithmetic one.
            # A geo row at bias UNKNOWN has nothing to say about this asset,
            # so it is listed, never promoted over a figure.
            speaks = bias != "UNKNOWN"
            if speaks and _rank(row.severity) >= _rank(cal.get("impact")):
                out["shown"] = out["geo"]
            elif not speaks and not cal.get("present"):
                # Nothing else to show: an unreadable headline still beats
                # an empty line, because "we saw this and could not read it"
                # is a fact and silence is not.
                out["shown"] = out["geo"]
    except Exception as exc:                    # noqa: BLE001 — state, not crash
        out["feed"] = {"state": "UNKNOWN", "age_min": None,
                       "note": f"geo feed unreadable: {type(exc).__name__}"}
    return out


def _geo_direction(row) -> str:
    """The classifier's verdict, READ FROM THE COLUMN that stores it.

    It used to be recovered by searching `mapping_note` for the substring
    "RISK_ON" — grepping the prose for the words rather than rendering the
    branch. Two things were wrong with that. It could not represent a third
    state, so UNCLEAR came back RISK_OFF: an unreadable headline resolved
    to a confident side, which is the one outcome it must never produce.
    And it read a human-facing sentence as a machine field, so rewording
    the note would have silently changed the verdict.

    Rows written before the column existed have no value; they fall back to
    the old reading, ONCE, and are labelled by it rather than guessed at.
    """
    stored = (getattr(row, "direction", None) or "").strip().upper()
    if stored in ("RISK_OFF", "RISK_ON", "UNCLEAR"):
        return stored
    return "RISK_ON" if "RISK_ON" in (row.mapping_note or "") else "RISK_OFF"


def _rank(level) -> int:
    return {"HIGH": 3, "MEDIUM": 2, "LOW": 1}.get(str(level or "").upper(), 0)
