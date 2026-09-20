"""📰 NEWS FACTS — the structured, readable layer the desk reads (v5.57).

WHY THIS EXISTS. The geopolitical arm shipped with one reasoning chain:

    "attacked" → CONFLICT/HIGH → BTC BEARISH

Four claims in a row, and only the first had any evidence behind it. A
keyword can support "something of this kind may have happened". It cannot
support "this instrument goes down", and putting the two in one sentence
made the weakest link inherit the strength of the first. That is how a
story about schools reopening in Gaza arrived on the desk as a bearish
BTC bias, and how a feature about marriage customs moved oil.

SO THE CHAIN IS BROKEN INTO FOUR ANSWERS, EACH WITH ITS OWN RIGHT TO BE
UNKNOWN:

1. **What happened**      — `event_type`, from `geo_news.classify`.
2. **How big**            — `severity`: LOW · MEDIUM · HIGH · CRITICAL.
3. **Which markets, how** — `asset_map`: DIRECT (the event physically
   involves this market) or CONTEXT (a stated convention), each with its
   own reason.
4. **Which way it moves**  — `market_direction`, and TODAY IT IS ALWAYS
   UNKNOWN. See below; this is the point of the module.

SEVERITY IS NOT DIRECTION. They are different questions with different
vocabularies, and a CRITICAL event with UNKNOWN direction is the normal
case rather than a degraded one. A refinery burning is unambiguously a
big event and still does not tell you where oil closes.

THE DIRECTION GATE. `VALIDATED_DIRECTIONS` is empty, deliberately and
with a test holding it empty. The Evidence Law of this repository says a
rule needs n>=20 out of sample before it may be believed and ~100 before
it may be judged, and no geopolitical rule here has ever been measured
against our own filled trades. Until one is, the honest per-asset
direction is UNKNOWN — so the registry exists, the code path that would
read it exists, and nothing qualifies. An empty gate that is wired up is
a promise the next person can keep; a comment saying "one day" is not.

WHAT THE CONVENTIONS BECOME. `geo_news.RISK_OFF_BIAS` still holds the
stated conventions (conflict lifts gold, risk assets fall). They are now
rendered as **contextual implication**, labelled as asserted and
unvalidated, and they never appear in the `direction` field. A reader can
still see what the convention would imply; they simply cannot mistake it
for a measurement.

NOT A TRADING PATH. Nothing here places, modifies, cancels or routes
anything, and no planner, council or executor reads it. It is evidence
and context for a human and for the read models. Iron Rule 1 stands.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.trading import GeoEvent
from app.services import geo_news
from app.services.market_time import aware

RULE = "news-facts-v1"

# ── FRESHNESS: four states, because "recent" hides two of them ─────────
# A historical AI brief must never look like current news. The bands are
# measured from PUBLICATION, not from ingestion: a feed that fetched an
# old article five minutes ago has old news, not fresh news.
CURRENT, RECENT, STALE, HISTORICAL = "CURRENT", "RECENT", "STALE", "HISTORICAL"
CURRENT_MIN = 60            # within the hour — this is happening
RECENT_H = 6                # today's session — still the current picture
STALE_H = 24                # yesterday — shown, but never as "now"
HISTORY_WINDOW_H = 24 * 7   # how far back we LOOK, only to report what we hide
FRESHNESS_NOTE = {
    CURRENT: "published within the hour",
    RECENT: f"published within {RECENT_H}h — still the current picture",
    STALE: f"older than {RECENT_H}h — context, not the current situation",
    HISTORICAL: f"older than {STALE_H}h — history; never read as current news",
}

# ── THE DIRECTION GATE ─────────────────────────────────────────────────
# {(event_type, symbol): {"direction": ..., "n": ..., "source": ...}}
#
# EMPTY ON PURPOSE, AND A TEST KEEPS IT EMPTY. An entry here is a claim
# that a measured, out-of-sample population supports a direction for this
# event type on this instrument. The Evidence Law's floor is n>=20 to
# believe and ~100 to judge, and every number this feed could offer today
# comes from a keyword matcher that has never been scored against a
# filled trade. Adding a row without that population would convert a
# convention into a measurement by typing.
VALIDATED_DIRECTIONS: dict[tuple[str, str], dict] = {}

DIRECTION_UNKNOWN_WHY = (
    "no validated out-of-sample evidence links this event type to this "
    "instrument's direction, so the direction is UNKNOWN rather than "
    "inferred from a keyword (Evidence Law: n>=20 to believe, ~100 to judge)"
)


def market_direction(event_type: str, symbol: str) -> dict:
    """BULLISH / BEARISH / NEUTRAL / UNKNOWN for one asset and one event.

    Today this returns UNKNOWN for everything, and that is the correct
    answer rather than a missing feature. A direction here would be a
    production-visible claim that an instrument moves a particular way,
    and nothing in this system has earned that claim yet.
    """
    found = VALIDATED_DIRECTIONS.get((event_type, symbol))
    if not found:
        return {"direction": "UNKNOWN", "direction_why": DIRECTION_UNKNOWN_WHY,
                "evidence_n": 0, "validated": False}
    return {"direction": found["direction"],
            "direction_why": found.get("source", ""),
            "evidence_n": found.get("n", 0), "validated": True}


def freshness(published_at: datetime, now: datetime) -> dict:
    """Which of the four states, and how old, measured from PUBLICATION."""
    minutes = (aware(now) - aware(published_at)).total_seconds() / 60
    if minutes < 0:
        # A future timestamp is a broken clock, not fresh news. Guessing
        # "fresh" is the dangerous guess.
        return {"state": "UNKNOWN", "age_min": None,
                "note": "published_at is in the future — the source's clock "
                        "disagrees with ours, so freshness is not claimed"}
    state = (CURRENT if minutes <= CURRENT_MIN
             else RECENT if minutes <= RECENT_H * 60
             else STALE if minutes <= STALE_H * 60
             else HISTORICAL)
    return {"state": state, "age_min": round(minutes), "note": FRESHNESS_NOTE[state]}


def _implication(symbol: str, polarity: str) -> dict:
    """What the STATED convention would imply — never a direction.

    Rendered beside the UNKNOWN direction, labelled, so a reader can see
    the convention without it being presented as a measurement. This is
    the whole compromise: the information stays, the authority does not.

    ITS REASON KEY IS `implication_why`, NOT `why`. Both this and
    `market_direction` are spread into one `for_symbol` dict, and while
    both used `why` the convention's sentence silently overwrote the
    direction's — so the field explaining why direction is UNKNOWN was
    replaced by the one arguing a side. One key carrying two facts, and
    the losing fact was the safeguard.
    """
    if polarity not in ("RISK_OFF", "RISK_ON"):
        return {"implication": "UNKNOWN",
                "implication_why": "the event's risk polarity could not be "
                                   "read, so no convention applies"}
    bias, why = geo_news.bias_for(symbol, polarity)
    if bias == "UNKNOWN":
        return {"implication": "UNKNOWN", "implication_why": why}
    return {"implication": bias,
            "implication_why":
                f"IF the stated convention holds, {polarity} is {bias} for "
                   f"{symbol} — {geo_news.CONVENTION_NOTE}. This is a "
                   f"convention, not a measurement, and it is NOT the "
                   f"direction field."}


def fact(row: GeoEvent, now: datetime, symbol: str | None = None) -> dict:
    """One stored headline as a structured, readable fact."""
    fresh = freshness(row.published_at, now)
    assets = list(row.asset_map or [])
    if not assets:
        # Rows written before v5.57 carry only a symbol list. Rebuild the
        # mapping from the classifier rather than showing bare symbols
        # with no reason, and SAY it was rebuilt.
        assets = geo_news.map_assets(row.headline, row.event_type or row.category,
                                     list(row.affected_symbols or []))
    polarity = (row.direction or "").upper() or "UNCLEAR"

    out = {
        "rule": RULE,
        "event_type": row.event_type or row.category or "OTHER",
        "headline": row.headline,
        "source": row.source,
        "url": row.url,
        "published_at": aware(row.published_at),
        "updated_at": aware(row.updated_at) if row.updated_at else None,
        "freshness": fresh,
        "geography": list(row.geography or []),
        "entities": list(row.entities or []),
        "affected_assets": assets,
        "impact_class": row.severity or "LOW",
        "risk_polarity": polarity,
        "confidence": row.confidence or "UNKNOWN",
        "confidence_means": ("how sure we are THE EVENT HAPPENED — never how "
                             "sure we are about a price"),
        "evidence": row.evidence or row.mapping_note or "",
        "status": row.status or "UNKNOWN",
        "sources": [row.source],
        "source_count": 1,
        "event_key": row.event_key or "",
        "authority": geo_news.AUTHORITY,
    }
    if symbol:
        mine = next((a for a in assets if a["symbol"] == symbol), None)
        out["for_symbol"] = {
            "symbol": symbol,
            "relevance": mine["relevance"] if mine else "NONE",
            "reason": mine["reason"] if mine else
                      "this event does not map to this asset",
            **market_direction(out["event_type"], symbol),
            **_implication(symbol, polarity),
        }
    return out


def _merge(facts: list[dict]) -> dict:
    """Several publishers on one event → one fact carrying all of them.

    Five copies of one fact read as five facts, and a reader counting
    rows would see a pattern where there is one event. The merged fact
    keeps the EARLIEST publication (when it happened) and every source
    name, and raises confidence — never severity, never direction.
    """
    facts = sorted(facts, key=lambda f: f["published_at"])
    head = dict(facts[0])
    sources = sorted({f["source"] for f in facts if f["source"]})
    head["sources"] = sources
    head["source_count"] = len(sources)
    if len(sources) > 1:
        head["confidence"] = "HIGH" if head["confidence"] in ("MEDIUM", "HIGH") \
            else head["confidence"]
        head["evidence"] = (f"{head['evidence']}; corroborated by "
                            f"{len(sources)} independent publishers "
                            f"({', '.join(sources)}) — which raises confidence "
                            f"in the EVENT and implies nothing about direction")[:500]
    return head


def for_symbol(db: Session, symbol: str, now: datetime | None = None,
               limit: int = 5) -> dict:
    """The structured news facts for one asset — the desk's contract.

    Ordered by severity then recency, deduplicated across publishers, and
    every entry carrying its own freshness, evidence and UNKNOWN
    direction. HISTORICAL rows are excluded from `facts` and COUNTED in
    `historical_suppressed`, because a historical brief that renders like
    current news is the failure this ordering exists to prevent — and
    silently dropping rows is how a reader stops trusting a count.
    """
    now = aware(now) if now else datetime.now(timezone.utc)
    covered = geo_news.covers(symbol)
    feed = geo_news.feed_state(db, now)

    # The window is WIDER than STALE_H on purpose: a historical row has to
    # be loaded before it can be counted, and a suppression nobody can see
    # is indistinguishable from a feed with nothing in it.
    rows = (db.query(GeoEvent)
            .filter(GeoEvent.published_at >= now - timedelta(hours=HISTORY_WINDOW_H))
            .order_by(GeoEvent.published_at.desc()).limit(300).all())
    mine = [r for r in rows if symbol in (r.affected_symbols or [])]

    facts = [fact(r, now, symbol) for r in mine]
    historical = [f for f in facts if f["freshness"]["state"] == HISTORICAL]
    facts = [f for f in facts if f["freshness"]["state"] != HISTORICAL]

    grouped: dict[str, list[dict]] = {}
    for f in facts:
        grouped.setdefault(f["event_key"] or f["url"], []).append(f)
    merged = [_merge(g) for g in grouped.values()]
    merged.sort(key=lambda f: (-_rank(f["impact_class"]),
                               -f["published_at"].timestamp()))

    return {
        "rule": RULE, "symbol": symbol, "as_of": now,
        "covered": covered,
        "coverage_note": ("" if covered else geo_news.NO_CONVENTION_REASON.get(
            symbol, "no category in geo_news.py lists this symbol, so no "
                    "geopolitical headline can reach it — this is a gap in "
                    "the rules, not a quiet day")),
        "feed": feed,
        "facts": merged[:limit],
        "total": len(merged),
        "historical_suppressed": len(historical),
        "direction_policy": DIRECTION_UNKNOWN_WHY,
        "severity_is_not_direction": (
            "impact_class says how big the EVENT is; direction says which way "
            "an instrument moves. A CRITICAL event with UNKNOWN direction is "
            "the normal case, not a missing answer."),
        "authority": geo_news.AUTHORITY,
    }


def _rank(level) -> int:
    return {"CRITICAL": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1}.get(
        str(level or "").upper(), 0)
