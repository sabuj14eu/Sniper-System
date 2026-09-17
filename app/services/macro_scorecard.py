"""📊 MACRO SCORECARD — key USD data, latest vs previous vs expected, with a
deterministic "impact on USD" per row (v5.47). A DISPLAY and a read-only
fact feed. No engine reads it; the bots' live path does not either.

WHY. Shyam showed a "key data ahead of the Fed" sheet and asked whether
the bot should know more news. The platform already stores every
economic event the brain posts hourly, with expected / previous / actual
where the feed carries them. This renders that stored data the way the
sheet does — per category, latest vs previous, USD bullish or bearish by
a FIXED direction rule — and says on every row where the number came
from and how old the calendar is (Freshness Law).

THE RULE IS STATIC AND DISCLOSED. For each indicator the table says
whether a HIGHER reading is USD-positive (retail sales, payrolls, CPI,
ISM …) or USD-negative (unemployment rate, jobless claims). "Bullish" =
the latest reading moved in the USD-positive direction versus the
previous one; "Bearish" the opposite; "Neutral" unchanged; UNKNOWN when
the actual is not released or not parseable. A category verdict counts
its rows and says n. Nothing here predicts, gates or dispatches.

NOT FOR THE LIVE PATH. Macro narrative is exactly the intelligence the
V7 plan keeps OUT of the decision maker until the evidence tables show
it predicts something out of sample (Model Lab law). The AI Helper may
read it; the desk may show it; v7 and v18 do not consult it.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.trading import EconomicEvent
from app.services.market_time import aware
from app.services.news_state import calendar_facts

RULE = "macro-scorecard-v1"
LOOKBACK_DAYS = 45
BULLISH, BEARISH, NEUTRAL, UNKNOWN = "USD Bullish", "USD Bearish", "USD Neutral", "UNKNOWN"
AUTHORITY = ("display + read-only feed — a fixed direction rule over stored calendar rows; "
             "no engine reads this, it gates nothing, it predicts nothing")

# (title pattern, label, higher reading is USD-positive?)
CATEGORIES = [
    ("Health of the consumer", [
        (r"core retail sales", "Core Retail Sales MoM", True),
        (r"retail sales", "Retail Sales MoM", True),
        (r"consumer sentiment", "UMich Consumer Sentiment", True),
        (r"consumer confidence", "CB Consumer Confidence", True),
    ]),
    ("Labor market", [
        (r"non-?farm", "Non-Farm Payrolls", True),
        (r"unemployment rate", "Unemployment Rate", False),
        (r"average hourly earnings", "Avg Hourly Earnings MoM", True),
        (r"jobless claims", "Initial Jobless Claims", False),
        (r"\badp\b", "ADP Employment", True),
        (r"jolts", "JOLTS Job Openings", True),
    ]),
    ("Inflation", [
        (r"core cpi|cpi.*core|core consumer price", "CPI Core", True),
        (r"\bcpi\b|consumer price", "CPI", True),
        (r"core ppi|ppi.*core", "PPI Core", True),
        (r"\bppi\b|producer price", "PPI", True),
        (r"core pce|pce price", "Core PCE", True),
    ]),
    ("Housing market", [
        (r"nahb", "NAHB Housing Market Index", True),
        (r"existing home sales", "Existing Home Sales", True),
        (r"pending home sales", "Pending Home Sales", True),
        (r"new home sales", "New Home Sales", True),
        (r"housing starts", "Housing Starts", True),
        (r"building permits", "Building Permits", True),
    ]),
    ("Manufacturing & services", [
        (r"\bgdp\b", "GDP", True),
        (r"ism manufacturing prices|manufacturing prices", "ISM Manufacturing Prices", True),
        (r"ism manufacturing", "ISM Manufacturing", True),
        (r"ism services employment|services employment", "ISM Services Employment", True),
        (r"ism services|non-manufacturing", "ISM Services", True),
        (r"trade balance", "Trade Balance", True),
        (r"industrial production", "Industrial Production", True),
        (r"durable goods", "Durable Goods", True),
    ]),
]

_NUM = re.compile(r"[-+]?\d+(?:[.,]\d+)?")


def parse_number(v) -> float | None:
    """'1.2%' → 1.2 · '162K' → 162 · '-88.58B' → -88.58 · '' → None.
    Suffixes are stripped, not scaled: a row compares its own numbers,
    which the feed spells the same way each time."""
    if v in (None, ""):
        return None
    m = _NUM.search(str(v).replace(",", ""))
    return float(m.group(0)) if m else None


def direction(actual, reference, higher_is_bullish: bool) -> str:
    a, r = parse_number(actual), parse_number(reference)
    if a is None or r is None:
        return UNKNOWN
    if a == r:
        return NEUTRAL
    up = a > r
    return BULLISH if up == higher_is_bullish else BEARISH


def _match(title: str, patterns) -> tuple[str, bool] | None:
    t = (title or "").lower()
    for pat, label, higher in patterns:
        if re.search(pat, t):
            return label, higher
    return None


def board(db: Session, now: datetime | None = None, lookback_days: int = LOOKBACK_DAYS) -> dict:
    now = aware(now) if now else datetime.now(timezone.utc)
    since = now - timedelta(days=lookback_days)
    rows = (db.query(EconomicEvent)
            .filter(EconomicEvent.currency == "USD",
                    EconomicEvent.event_time >= since, EconomicEvent.event_time <= now)
            .order_by(EconomicEvent.event_time.desc()).all())
    cats = []
    for cat_name, patterns in CATEGORIES:
        seen: dict[str, dict] = {}
        for e in rows:                                   # newest first: first hit per label wins
            hit = _match(e.title, patterns)
            if hit is None or hit[0] in seen:
                continue
            label, higher = hit
            seen[label] = {
                "label": label, "title": e.title, "period": aware(e.event_time),
                "impact": e.impact, "actual": e.actual, "previous": e.previous,
                "expected": e.expected, "higher_is_usd_bullish": higher,
                "vs_previous": direction(e.actual, e.previous, higher),
                "vs_expected": direction(e.actual, e.expected, higher),
                "released": e.actual not in (None, ""),
                "source": "calendar feed (brain hourly post), stored verbatim",
            }
        ordered = [seen[l] for _, l, _ in patterns if l in seen]
        known = [r["vs_previous"] for r in ordered if r["vs_previous"] in (BULLISH, BEARISH)]
        bull, bear = known.count(BULLISH), known.count(BEARISH)
        verdict = (UNKNOWN if not known else BULLISH if bull > bear else BEARISH if bear > bull else NEUTRAL)
        cats.append({"name": cat_name, "rows": ordered, "verdict": verdict,
                     "n": len(known), "bullish": bull, "bearish": bear,
                     "missing": [l for _, l, _ in patterns if l not in seen]})
    return {"rule": RULE, "as_of": now, "lookback_days": lookback_days,
            "calendar": calendar_facts(db, now), "categories": cats,
            "usd_rows": len(rows), "authority": AUTHORITY,
            "direction_rule": ("Bullish = the latest reading moved in the USD-positive direction "
                               "versus the previous one for THAT indicator (higher payrolls, CPI, "
                               "ISM …; lower unemployment, claims); Neutral = unchanged; UNKNOWN = "
                               "not released or not parseable. Counted, never weighted.")}


def as_json(b: dict) -> dict:
    def conv(v):
        if isinstance(v, datetime):
            return v.isoformat()
        if isinstance(v, dict):
            return {k: conv(x) for k, x in v.items()}
        if isinstance(v, list):
            return [conv(x) for x in v]
        return v
    return conv(b)
