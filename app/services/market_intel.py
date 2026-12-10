"""⚡ MARKET INTEL (v5.273) — the Evidence Board's quick view. Display and read-only.

Shyam, 2026-12-10: "make evidence board like this 6 box with clear understand … like JPM market
intel in advance, macro and news all combine … quick view before macro news come so easy for
positioning". Two parts, both assembled from read models that already exist — nothing here measures,
stores or decides anything new:

1. SIX BOXES, the shape of the stress page's six: the scorecard's five categories and the geopolitical
   feed. One word, one plain sentence, how many indicators stand behind the word, what is not
   counted and why, and what is due next.
2. BEFORE THE NEXT RELEASE: per upcoming USD release — when, forecast against previous, BOTH sides
   of the forecast by the fixed convention (macro-reactions-v2 `expected_direction`), and beside
   every arrow what that asset actually did after past prints of the family: how many times, how
   often it followed, with the reaction table's own ladder word and the Evidence-Law label.

WHAT THIS IS NOT. A bank's pre-release note gives a probability for each scenario. This platform has
not earned one: the nowcast P1 verdict (2026-11-06) is that no row earned a call, and the board is by
Shyam's own decision an evidence dashboard, not a trading predictor. So the card says what each side
of the forecast MEANS and how often the market agreed, never which side will print. A count under 20
is luck and is labelled so; a release with no convention (the rate decision) gets no arrow at all.
The FINAL holdout stays sealed: the counts are `analysis()`'s revealed rows, never a re-cut.

THE STRESS WORDS ARE NOT ON THE CARD. That module is fenced (5.268 / 5.270: only its own route, page and
scheduler may read it, pinned by two tests). The first build of this card read its six words and both
fences caught it; widening a fence is Shyam's decision, so the card links to the page instead.

No engine, lane or executor reads this module.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.trading import EconomicEvent
from app.services.market_time import aware

log = logging.getLogger("brotherbot.market_intel")

RULE = "market-intel-v1"
DAYS_AHEAD = 7
MAX_CARDS = 4
# Shyam's instruments first, then the two that confirm the dollar's side.
ASSET_ORDER = ("GOLD", "SILVER", "US100", "DXY", "US10Y")
NEWS_LABEL = "News & geopolitics"
AUTHORITY = ("Facts and if-then only — not a forecast, not a probability, not a call (macro-nowcast P1, 2026-11-06: no "
             "row earned one). An arrow is the publisher's convention for that side of the forecast; the count "
             "beside it is how often the market agreed in the 60 minutes after past releases. Display only: it "
             "gates nothing, routes nothing, places nothing.")


def evidence_label(n: int) -> str:
    """The Evidence Law in words: n<20 is luck, ~100 to judge."""
    if n <= 0:
        return "no history"
    if n < 5:
        return "too few to read"
    if n < 20:
        return "n<20 — luck-sized"
    if n < 100:
        return "small sample — not yet judgeable"
    return "judgeable sample"


def pct_text(v: float | None) -> str:
    """A move in percent with its sign; a move that rounds to zero carries none."""
    if v is None:
        return ""
    r = round(v, 2)
    return "0.00%" if r == 0 else f"{r:+.2f}%"


def in_words(minutes: int) -> str:
    if minutes < 60:
        return f"in {minutes} min"
    if minutes < 24 * 60:
        h, m = divmod(minutes, 60)
        return f"in {h} h {m} min" if m else f"in {h} h"
    d, rest = divmod(minutes, 24 * 60)
    return f"in {d} d {rest // 60} h"


# ── 1. the six boxes ──────────────────────────────────────────────────────────────────────────
def _plural(n: int, one: str) -> str:
    return f"{n} {one}"


def _category_box(cat: dict, now: datetime) -> dict:
    from app.services.macro_scorecard import BEARISH, BULLISH, NEUTRAL, NO_FIGURE, SCHEDULED

    rows = cat.get("rows") or []
    bull, bear, n = cat.get("bullish", 0), cat.get("bearish", 0), cat.get("n", 0)
    verdict = cat.get("verdict")
    counted = [r for r in rows if r.get("released") and r.get("validated") and not r.get("superseded")
               and r.get("vs_previous") in (BULLISH, BEARISH)]
    lean = f"{bull} USD-positive vs {bear} USD-negative among the latest validated releases"
    if verdict == BULLISH:
        word, tone, text = "USD BULLISH", "bull", f"{lean} — the released figures lean for the dollar."
    elif verdict == BEARISH:
        word, tone, text = "USD BEARISH", "bear", f"{lean} — the released figures lean against the dollar."
    elif verdict == NEUTRAL:
        word, tone, text = "NEUTRAL", "flat", f"{lean} — no lean either way."
    else:
        word, tone, text = "UNKNOWN", "unknown", ("No validated release in the window — UNKNOWN, not Neutral: "
                                                 "this is the absence of a reading.")
    # v5.274 — every indicator is named ONCE: counted, or not counted for its FIRST reason below. A row that
    # was both "not the latest" and "unverified" was named under both, and Labor read 8 of 7 on the box.
    reasons = ("not the latest release", "unverified figure", "unchanged", "no figure yet",
               "scheduled, not released", "not in the calendar window", "no direction")
    tally = dict.fromkeys(reasons, 0)
    counted_ids = {id(r) for r in counted}
    for r in rows:
        if id(r) in counted_ids:
            continue
        if r.get("superseded"):
            tally["not the latest release"] += 1
        elif r.get("released") and not r.get("validated"):
            tally["unverified figure"] += 1
        elif r.get("released") and r.get("vs_previous") == NEUTRAL:
            tally["unchanged"] += 1
        elif r.get("state") == NO_FIGURE:
            tally["no figure yet"] += 1
        elif r.get("state") == SCHEDULED:
            tally["scheduled, not released"] += 1
        elif not r.get("released"):
            tally["not in the calendar window"] += 1
        else:
            tally["no direction"] += 1
    not_counted = [_plural(k, label) for label, k in tally.items() if k]
    periods = [aware(r["period"]) for r in counted if r.get("period")]
    nxt = None
    ahead = sorted((r for r in rows if r.get("next_at") and aware(r["next_at"]) >= now),
                   key=lambda r: aware(r["next_at"]))
    if ahead:
        r = ahead[0]
        at = aware(r["next_at"])
        nxt = {"label": r["label"], "at": at, "in_h": round((at - now).total_seconds() / 3600, 1),
               "consensus": r.get("next_expected"), "previous": r.get("next_previous"),
               "implies": r.get("next_implies", "UNKNOWN")}
    return {"key": cat["name"].lower().replace(" & ", "-").replace(" ", "-"), "label": cat["name"], "kind": "macro",
            "word": word, "tone": tone, "text": text,
            "coverage": f"{len(counted)} of {len(rows)} indicators counted",
            "up": [r["label"] for r in counted if r["vs_previous"] == BULLISH],
            "down": [r["label"] for r in counted if r["vs_previous"] == BEARISH],
            "not_counted": not_counted, "newest": max(periods) if periods else None, "next": nxt, "lead": ""}


def _news_box(news: dict) -> dict:
    counts = (news or {}).get("counts") or {}
    feed = (news or {}).get("feed") or {}
    cur, rec, total = counts.get("current", 0), counts.get("recent", 0), counts.get("events", 0)
    events = (news or {}).get("events") or []
    lead = next((e for e in events if (e.get("freshness") or {}).get("state") == "CURRENT"), events[0] if events else None)
    if feed.get("state") != "LIVE":
        word, tone = "UNKNOWN", "unknown"
        text = feed.get("note") or "the geopolitical feed is not answering — silence here is not calm"
    elif cur:
        word, tone = "ACTIVE", "warn"
        text = (f"{cur} current event(s). Market direction UNKNOWN on every one — a headline is never a "
                f"direction here.")
    elif rec:
        word, tone = "RECENT", "flat"
        text = f"No current event; {rec} recent. Market direction UNKNOWN on every one."
    else:
        word, tone = "QUIET", "flat"
        text = "The feed is answering and carries no current or recent event."
    return {"key": "news", "label": NEWS_LABEL, "kind": "news", "word": word, "tone": tone, "text": text,
            "coverage": f"{cur} current · {rec} recent · {total} events",
            "up": [], "down": [], "not_counted": [], "newest": None, "next": None,
            # v5.274 — a news fact carries `headline`; the box read `title` and printed the severity alone
            "lead": (f"{lead.get('impact_class') or 'UNKNOWN'} · {lead['headline']}" if lead and lead.get("headline")
                     else ""),
            "feed_age_min": feed.get("age_min")}


def boxes(scorecard: dict, news: dict, now: datetime) -> list[dict]:
    """The scorecard's categories, in its own order, then the news feed."""
    return [_category_box(c, now) for c in (scorecard or {}).get("categories", [])] + [_news_box(news)]


# ── 2. before the next release ────────────────────────────────────────────────────────────────
def _history(db: Session, now: datetime) -> tuple[dict, str]:
    """{asset: {family: {sign: bucket}}} from macro_reactions.analysis — its numbers, untouched."""
    from app.services import macro_reactions as mr

    out: dict = {}
    fault = ""
    for asset in ASSET_ORDER:
        try:
            a = mr.analysis(db, asset, now)
        except Exception as exc:                     # the card renders without history: "no history", said
            log.warning("market_intel: reaction history unavailable for %s: %s", asset, exc)
            fault = f"reaction history unavailable ({type(exc).__name__})"
            continue
        out[asset] = {f["family"]: {b["sign"]: b for b in f["buckets"]} for f in a["families"]}
    return out, fault


def _cell(hist: dict, asset: str, family: str, sign: str, expected: int) -> dict:
    b = ((hist.get(asset) or {}).get(family) or {}).get(sign)
    s = (b or {}).get("all") or {}
    n = s.get("n", 0)
    status = (b or {}).get("status", "NONE")
    return {"expected": expected, "n": n,
            "hit": s.get("hit_60") if n and expected else None,
            "hit_n": s.get("hit_60_n") if n and expected else None,
            "hit_pct": s.get("hit_60_pct") if n and expected else None,
            "median_60": s.get("median_60") if n else None,
            "median_text": pct_text(s.get("median_60")) if n else "",
            "abs_text": pct_text(s.get("abs_60_mean")).lstrip("+") if n else "",
            "abs_60_mean": s.get("abs_60_mean") if n else None,
            "status": status, "why": (b or {}).get("why", "no clean observations"),
            "sealed": ((b or {}).get("holdout") or {}).get("sealed", 0),
            "label": evidence_label(n),
            # only the reaction table's own spent-holdout verdict makes a pattern reliable
            "reliable": status in ("VALIDATED", "TRADING-USEFUL")}


def _scenario(family: str, rows: list[dict], hist: dict) -> dict:
    from app.services.macro_reactions import expected_direction

    usd_up = expected_direction(family, "HIGHER", "DXY")
    ref = rows[0]["forecast"] if len(rows) == 1 and rows[0]["forecast"] else "forecast"
    if not usd_up:
        return {"family": family, "convention": False,
                "why": (f"no fixed direction rule for {family} in macro-reactions-v2 — the history is the SIZE of "
                        "the 60-minute move after past releases, not its side"),
                "any": {"label": "ANY RESULT", "usd": 0,
                        "assets": {a: _cell(hist, a, family, "ANY", 0) for a in ASSET_ORDER}}}

    def side(sign: str, word: str) -> dict:
        usd = usd_up if sign == "HIGHER" else -usd_up
        return {"label": f"{word} {ref}", "usd": usd, "usd_word": "USD-positive" if usd > 0 else "USD-negative",
                "assets": {a: _cell(hist, a, family, sign, expected_direction(family, sign, a))
                           for a in ASSET_ORDER}}

    return {"family": family, "convention": True, "why": "",
            "above": side("HIGHER", "ABOVE"), "below": side("LOWER", "BELOW"),
            "inline": {"label": f"AT {ref}", "text": "no surprise — the convention gives no direction"}}


def _calendar(db: Session, now: datetime, calendar: dict | None) -> tuple[dict, bool, str]:
    if calendar is None:
        from app.services.news_state import calendar_facts

        calendar = calendar_facts(db, now)
    age, limit = calendar.get("age_min"), calendar.get("max_age_min")
    if age is None:
        return calendar, True, "the calendar has never posted — releases ahead are UNKNOWN, not absent"
    if limit is not None and age > limit:
        return calendar, True, (f"the calendar last posted {age} min ago (limit {limit} min) — a release may be "
                                "missing or moved; treat the list below as stale")
    return calendar, False, f"calendar posted {age} min ago"


def briefing(db: Session, now: datetime | None = None, days: int = DAYS_AHEAD, calendar: dict | None = None) -> dict:
    """Every USD release with a family in the next `days`, grouped by release instant, each with both
    sides of its forecast and the reaction history; the other high-impact rows as a plain schedule."""
    from app.services.macro_reactions import expected_direction, family_of
    from app.services.macro_scorecard import UNKNOWN, direction
    from app.services.news_state import window_for

    now = aware(now) if now else datetime.now(timezone.utc)
    cal, stale, cal_note = _calendar(db, now, calendar)
    events = (db.query(EconomicEvent)
              .filter(EconomicEvent.event_time > now, EconomicEvent.event_time <= now + timedelta(days=days))
              .order_by(EconomicEvent.event_time.asc(), EconomicEvent.id.asc()).all())
    grouped: dict[datetime, list[tuple[EconomicEvent, str]]] = {}
    schedule = []
    for e in events:
        fam = family_of(e.title) if (e.currency or "").upper() == "USD" else None
        if fam:
            grouped.setdefault(aware(e.event_time), []).append((e, fam))
        elif (e.impact or "").lower() == "high":
            at = aware(e.event_time)
            schedule.append({"at": at, "in_words": in_words(round((at - now).total_seconds() / 60)),
                             "currency": e.currency, "title": e.title, "impact": e.impact})
    hist, fault = _history(db, now) if grouped else ({}, "")
    releases = []
    for at, pairs in sorted(grouped.items()):
        rows, by_family = [], {}
        seen = set()
        for e, fam in pairs:
            if (e.title, fam) in seen:               # the feed can carry a row twice; one line per release
                continue
            seen.add((e.title, fam))
            usd_up = expected_direction(fam, "HIGHER", "DXY")
            row = {"title": e.title, "family": fam, "impact": e.impact, "forecast": e.expected or "",
                   "previous": e.previous or "",
                   "if_forecast_holds": direction(e.expected, e.previous, usd_up > 0) if usd_up else UNKNOWN}
            rows.append(row)
            by_family.setdefault(fam, []).append(row)
        mins = round((at - now).total_seconds() / 60)
        gate = None
        if any((r["impact"] or "").lower() == "high" for r in rows):
            w = window_for("USD")
            gate = {"from": at - timedelta(minutes=w), "to": at + timedelta(minutes=w), "min": w}
        releases.append({"at": at, "in_min": mins, "in_words": in_words(mins), "rows": rows, "gate": gate,
                         "scenarios": [_scenario(f, rs, hist) for f, rs in by_family.items()]})
    return {"rule": RULE, "as_of": now, "days": days,
            "releases": releases[:MAX_CARDS],
            "later": [{"at": r["at"], "in_words": r["in_words"], "titles": [x["title"] for x in r["rows"]]}
                      for r in releases[MAX_CARDS:]],
            "schedule": schedule,
            "empty_why": ("" if releases else
                          f"no USD release with a known family is stored for the next {days} days — the calendar "
                          "feed carries the current week only, so this is what is stored, not a quiet week"),
            "calendar": cal, "calendar_stale": stale, "calendar_note": cal_note,
            "history_fault": fault, "assets": list(ASSET_ORDER), "authority": AUTHORITY,
            "how_to_read": ("↑ / ↓ = which way this asset moves BY CONVENTION if the print lands on that side of the "
                            "forecast. 5/6 = it did so 5 of the 6 past times, measured 60 minutes after the release. "
                            "Under 20 times is luck-sized. No arrow = no rule.")}


def intel(db: Session, scorecard: dict, news: dict, now: datetime) -> dict:
    return {"rule": RULE, "as_of": now, "boxes": boxes(scorecard, news, now), "briefing": briefing(db, now),
            "authority": AUTHORITY, "fault": ""}
