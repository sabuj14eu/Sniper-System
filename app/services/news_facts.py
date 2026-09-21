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
from app.services import crypto_sources, geo_news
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
        return {"direction": "UNKNOWN",
                # DIRECTION CONFIDENCE IS ITS OWN FIELD and it is UNKNOWN,
                # not LOW. LOW would be a measurement on a weak sample;
                # this is no sample at all. They are different states and
                # LOW is the one that invites a reader to lean.
                "direction_confidence": "UNKNOWN",
                "direction_why": DIRECTION_UNKNOWN_WHY,
                "evidence_n": 0, "validated": False}
    return {"direction": found["direction"],
            "direction_confidence": found.get("confidence", "UNKNOWN"),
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


def event_type_of(row: GeoEvent) -> str:
    """The row's classification, from whichever field actually holds it.

    A row written before v5.57 has `category` filled and `event_type`
    carrying a column default. When that default was the string "OTHER"
    the display read **"HIGH OTHER"** directly above **"matched attack →
    CONFLICT/HIGH"** — the type contradicting the evidence printed beneath
    it, because `event_type or category` cannot fall through a truthy
    default.

    The default is empty now, so the fall-through works. This function
    exists anyway, and prefers `category` over a bare "OTHER", because the
    rows already written on the box still carry the old default and a
    reader must never be shown a type its own evidence disproves.
    """
    stored = (row.event_type or "").strip()
    fallback = (row.category or "").strip()
    if stored and stored != "OTHER":
        return stored
    if fallback and fallback != "OTHER":
        return fallback             # the evidence names a type; trust it
    return stored or fallback or "OTHER"


def fact(row: GeoEvent, now: datetime, symbol: str | None = None) -> dict:
    """One stored headline as a structured, readable fact."""
    fresh = freshness(row.published_at, now)
    etype = event_type_of(row)
    assets = list(row.asset_map or [])
    if not assets:
        # Rows written before v5.57 carry only a symbol list. Rebuild the
        # mapping from the classifier rather than showing bare symbols
        # with no reason, and SAY it was rebuilt.
        assets = geo_news.map_assets(row.headline, etype,
                                     list(row.affected_symbols or []))
    polarity = (row.direction or "").upper() or "UNCLEAR"

    out = {
        "rule": RULE,
        "event_type": etype,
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
        # ── TWO CONFIDENCES, NEVER ONE (v5.58) ─────────────────────
        # A single field labelled "Confidence: HIGH" sitting near a market
        # is read as "HIGH confidence this market rises". It never meant
        # that. It means high confidence THE EVENT IS REAL — three
        # independent publishers reported one refinery strike. The two
        # are separate questions with separate evidence, and the second
        # has none, so they get separate fields and neither can borrow
        # the other's number.
        "event_confidence": row.confidence or "UNKNOWN",
        "event_confidence_means": (
            "how sure we are THE EVENT HAPPENED — corroboration by "
            "independent publishers raises it. It says NOTHING about any "
            "price and must never be rendered as if it did."),
        # Kept as an alias for one release so nothing reading the old key
        # silently gets None. It is the EVENT's confidence, as it always
        # was — the name was the problem, not the value.
        "confidence": row.confidence or "UNKNOWN",
        "evidence": row.evidence or row.mapping_note or "",
        "status": row.status or "UNKNOWN",
        "sources": [row.source],
        "source_count": 1,
        "verified_sources": ([] if crypto_sources.is_sentiment_only(row.source_tier)
                             else [row.source]),
        "sentiment_sources": ([row.source]
                              if crypto_sources.is_sentiment_only(row.source_tier)
                              else []),
        "verified_source_count": (
            0 if crypto_sources.is_sentiment_only(row.source_tier) else 1),
        "event_key": row.event_key or "",
        # ── CRYPTO NEWS INTELLIGENCE (v5.67) ───────────────────────
        "themes": list(row.themes or []),
        # THE EVENT'S BEARING ON THE ASSET'S CASE. Never a market
        # direction — `for_symbol.direction` is that, and it is gated.
        # UNKNOWN by default, never NEUTRAL: NEUTRAL would say the
        # evidence was assessed and found to have no bearing.
        "evidence_polarity": row.evidence_polarity or "UNKNOWN",
        "evidence_polarity_means": (
            "whether the EVENT is favourable to this asset's fundamental "
            "case. It is EVIDENCE, not a trading direction, and the word "
            "evidence may not be dropped when it is rendered."),
        "source_tier": row.source_tier,
        "source_tier_label": crypto_sources.label_for(row.source_tier),
        "sentiment_only": crypto_sources.is_sentiment_only(row.source_tier),
        "authority": geo_news.AUTHORITY,
    }
    # ── `for_symbol` IS ALWAYS PRESENT ─────────────────────────────────
    # It used to be added only when a symbol was given, so the ALL view of
    # /news — a whole route variant — rendered a fact with a missing key
    # and the page 500'd on the first event. **A fact's SHAPE must not
    # depend on which page is asking.** An optional key is a key some
    # caller will forget to guard, and the caller that forgot was the one
    # Shyam opened first.
    #
    # With no symbol there is no per-asset answer to give, and it says so
    # rather than defaulting to something that reads like one.
    if symbol:
        mine = next((a for a in assets if a["symbol"] == symbol), None)
        out["for_symbol"] = {
            "symbol": symbol,
            "relevance": mine["relevance"] if mine else "NONE",
            "reason": mine["reason"] if mine else
                      "this event does not map to this asset",
            # A MECHANISM IS MANDATORY FOR INDIRECT and absent otherwise.
            # An INDIRECT with no mechanism is a politer CONTEXT.
            "mechanism": (mine or {}).get("mechanism") or None,
            # PER-ASSET. One event is POSITIVE evidence for the assets it
            # names or reaches by a mechanism and UNKNOWN for the ones it
            # only colours.
            "evidence_polarity": ((mine or {}).get("evidence_polarity")
                                  or "UNKNOWN"),
            "evidence_polarity_why": (mine or {}).get("polarity_why", ""),
            **market_direction(etype, symbol),
            **_implication(symbol, polarity),
        }
    else:
        out["for_symbol"] = {
            "symbol": None, "relevance": "PER_ASSET",
            "mechanism": None, "evidence_polarity": "UNKNOWN",
            "evidence_polarity_why": "no asset selected",
            "reason": ("no asset selected — relevance is per asset; pick one "
                       "to see whether this event is DIRECT or CONTEXT for it"),
            "direction": "UNKNOWN", "direction_confidence": "UNKNOWN",
            "direction_why": DIRECTION_UNKNOWN_WHY, "evidence_n": 0,
            "validated": False, "implication": "UNKNOWN",
            "implication_why": ("no asset selected, so no convention applies"),
        }
    return out


def _merge(facts: list[dict]) -> dict:
    """Several publishers on one event → one fact carrying all of them.

    Five copies of one fact read as five facts, and a reader counting
    rows would see a pattern where there is one event. The merged fact
    keeps the EARLIEST publication (when it happened) and every source
    name, and raises confidence — never severity, never direction.
    """
    # DETERMINISTIC TIE-BREAK. Three publishers filed within the same
    # minute, so sorting on the timestamp alone left the displayed
    # headline arbitrary — the card could show a different one of the
    # three on each render, and a test asserting a specific headline
    # failed while the data was correct. Break on the source name.
    facts = sorted(facts, key=lambda f: (f["published_at"], f["source"] or ""))
    head = dict(facts[0])
    sources = sorted({f["source"] for f in facts if f["source"]})
    head["sources"] = sources
    # ── CORROBORATION IS TIER-AWARE (v5.67) ────────────────────────────
    # Only sources that MAY CARRY EVIDENCE corroborate. Five influencers
    # repeating a claim are one unverified claim, not five sources, and
    # counting them would let a coordinated social push manufacture HIGH
    # confidence in an event nobody reported.
    #
    # This was previously safe only by accident: a social item's
    # confidence starts LOW, and the raise below only fires from MEDIUM.
    # An accident is not a control.
    verified = sorted({f["source"] for f in facts if f["source"]
                       and not f.get("sentiment_only")})
    head["verified_sources"] = verified
    head["sentiment_sources"] = sorted(set(sources) - set(verified))
    # Every wording, so the page can show that the publishers agree on the
    # event without a reader having to open three links.
    head["headlines"] = [f["headline"] for f in facts]
    head["source_count"] = len(sources)
    if len(verified) > 1:
        raised = "HIGH" if head["event_confidence"] in ("MEDIUM", "HIGH") \
            else head["event_confidence"]
        head["event_confidence"] = raised
        head["confidence"] = raised
        head["evidence"] = (f"{head['evidence']}; corroborated by "
                            f"{len(verified)} independent publishers "
                            f"({', '.join(verified)}) — which raises confidence "
                            f"in the EVENT and implies nothing about direction")[:500]
    elif head["sentiment_sources"]:
        head["evidence"] = (f"{head['evidence']}; {len(head['sentiment_sources'])} "
                            f"social repost(s) do NOT corroborate it — five "
                            f"influencers repeating a claim are one unverified "
                            f"claim, not five sources")[:500]
    # What the reader is told the count MEANS. `source_count` counts every
    # publisher that filed; only `verified_source_count` corroborates.
    head["verified_source_count"] = len(verified)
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


def board(db: Session, symbol: str = "", now: datetime | None = None,
          limit: int = 40) -> dict:
    """Every structured fact, optionally filtered to one asset — /news.

    `symbol` empty means ALL. Filtering to an asset uses the SAME asset
    map the desk reads; it never widens coverage to fill a page. An asset
    with nothing relevant gets `coverage: NONE`, which is a reading and
    not a gap.

    HISTORICAL ROWS ARE RETURNED SEPARATELY, not dropped. The desk hides
    them; this page is the audit surface, and a page that silently omits
    what it suppressed cannot be audited.
    """
    now = aware(now) if now else datetime.now(timezone.utc)
    symbol = (symbol or "").upper()
    rows = (db.query(GeoEvent)
            .filter(GeoEvent.published_at >= now - timedelta(hours=HISTORY_WINDOW_H))
            .order_by(GeoEvent.published_at.desc()).limit(400).all())
    if symbol:
        rows = [r for r in rows if symbol in (r.affected_symbols or [])]

    facts = [fact(r, now, symbol or None) for r in rows]
    historical = [f for f in facts if f["freshness"]["state"] == HISTORICAL]
    live = [f for f in facts if f["freshness"]["state"] != HISTORICAL]

    def _group(items):
        g: dict[str, list[dict]] = {}
        for f in items:
            g.setdefault(f["event_key"] or f["url"], []).append(f)
        merged = [_merge(v) for v in g.values()]
        merged.sort(key=lambda f: (-_rank(f["impact_class"]),
                                   -f["published_at"].timestamp()))
        return merged

    events = _group(live)
    covered = geo_news.covers(symbol) if symbol else True
    return {
        "rule": RULE, "symbol": symbol, "as_of": now,
        "assets": ASSET_FILTER,
        "covered": covered,
        "coverage": ("NOT_COVERED" if symbol and not covered
                     else "NONE" if not events else "COVERED"),
        "coverage_note": ("" if covered else geo_news.NO_CONVENTION_REASON.get(
            symbol, "no category in geo_news.py lists this symbol, so no "
                    "geopolitical headline can reach it — this is a gap in "
                    "the rules, not a quiet day")),
        "feed": geo_news.feed_state(db, now),
        "events": events[:limit],
        "withheld": _group(historical)[:limit],
        "counts": {
            "events": len(events),
            "current": sum(1 for f in events if f["freshness"]["state"] == CURRENT),
            "recent": sum(1 for f in events if f["freshness"]["state"] == RECENT),
            "stale": sum(1 for f in events if f["freshness"]["state"] == STALE),
            "withheld": len(_group(historical)),
            "rows": len(rows),
        },
        "direction_policy": DIRECTION_UNKNOWN_WHY,
        "severity_is_not_direction": (
            "impact_class says how big the EVENT is; direction says which way "
            "an instrument moves. A CRITICAL event with UNKNOWN direction is "
            "the normal case, not a missing answer."),
        "authority": geo_news.AUTHORITY,
    }


# The filter offered on /news. Every entry is a symbol the feed can
# actually reach — offering one it cannot would invite a reader to
# conclude "no news" from a structural blind spot.
ASSET_FILTER = ["GOLD", "SILVER", "OIL", "US100", "US30", "NAS100", "NVDA",
                "DXY", "US10Y", "EURUSD", "GBPUSD", "AUDUSD", "NZDUSD",
                "BTC", "ETH", "LTC", "SOL", "XRP"]


# ── THE TRADE DESK CONTRACT (v5.58) ────────────────────────────────────
# The desk was rendering the full geopolitical feed: several large cards
# of headlines, sources, reasons and conventions, on the page whose job
# is levels and the production plan. A trading page that scrolls through
# news is a news page, and the thing it was built to show goes below the
# fold.
#
# So the desk gets THIS instead — counts and states, and **no headline
# text to interpret**. That absence is deliberate: hand a page a headline
# and sooner or later something on that page will read it, and then there
# are two classifiers whose answers can differ. One pipeline, one answer,
# and the desk links to the page that shows the working.
SUMMARY_RULE = "news-summary-v1"


def summary(db: Session, symbol: str, now: datetime | None = None) -> dict:
    """The compact news context for one asset — what the desk renders.

    NEVER RAISES. A desk that cannot draw its levels because a news feed
    is unreachable has been made less reliable by an advisory input, and
    an advisory input may not take a trading page down. Every failure
    becomes a named state on the payload (`fault`), which the page shows
    as UNKNOWN rather than as quiet.
    """
    now = aware(now) if now else datetime.now(timezone.utc)
    blank = {
        "rule": SUMMARY_RULE, "symbol": symbol, "as_of": now,
        "news_coverage": "UNKNOWN", "event_count": 0,
        "current_event_count": 0, "recent_event_count": 0,
        "stale_event_count": 0, "historical_suppressed": 0,
        "highest_impact": "UNKNOWN",
        "affected_direct_assets": [], "affected_context_assets": [],
        "direction": "UNKNOWN", "direction_confidence": "UNKNOWN",
        "validated_direction": False,
        "event_confidence": "UNKNOWN",
        "evidence_polarity": "UNKNOWN", "main_driver": "",
        "themes": [], "sentiment_only_count": 0,
        "feed_state": "UNKNOWN", "latest_headline_age_min": None,
        "feed_health": None, "fault": "", "note": "",
    }
    try:
        full = for_symbol(db, symbol, now=now, limit=50)
    except Exception as exc:                     # noqa: BLE001 — state, not crash
        blank["fault"] = f"news unavailable: {type(exc).__name__}"
        blank["note"] = ("the news service did not answer, so this is UNKNOWN "
                         "rather than quiet — the desk's levels are unaffected")
        return blank

    facts = full["facts"]
    states = [f["freshness"]["state"] for f in facts]
    direct, context = set(), set()
    for f in facts:
        for a in f["affected_assets"]:
            (direct if a["relevance"] == DIRECT_REL else context).add(a["symbol"])

    # COVERAGE IS THREE STATES, NOT TWO. "NONE" means the feed can see
    # this asset and has nothing for it — a quiet day. "NOT_COVERED"
    # means no headline could ever reach it — a gap in the rules. Reading
    # those as one word is how a permanently blind asset looks calm.
    # ── FEED HEALTH DECIDES BEFORE EMPTINESS DOES (v5.68) ──────────────
    # A crypto asset with no items is NOT a quiet market when no crypto
    # feed is verified and enabled — it is a pipe that cannot deliver.
    # NO COVERAGE and NO NEWS are different states and only one of them
    # is about the world.
    from app.services import feed_registry
    from app.services.crypto_news import CRYPTO_SYMBOLS

    feed_health = feed_registry.health(now)
    # "NOTHING CAN ARRIVE" IS ONLY TRUE WHILE NOTHING HAS. The first
    # version let feed health win outright, so an asset with events
    # sitting in the table read NO COVERAGE above a list of them — a
    # claim the same payload disproved. If rows are here, something
    # delivered them; the health counts still show, as a warning about
    # what happens next rather than a denial of what already did.
    crypto_blind = (symbol in CRYPTO_SYMBOLS
                    and feed_health["coverage"] == "NO_COVERAGE"
                    and not facts)
    coverage = ("NOT_COVERED" if (not full["covered"] or crypto_blind)
                else "NONE" if not facts
                else "COVERED")

    top = facts[0] if facts else None
    return {
        **blank,
        "news_coverage": coverage,
        "coverage_note": (feed_health["note"] if crypto_blind
                          else full["coverage_note"]),
        "feed_health": feed_health,
        "event_count": len(facts),
        "current_event_count": states.count(CURRENT),
        "recent_event_count": states.count(RECENT),
        "stale_event_count": states.count(STALE),
        "historical_suppressed": full["historical_suppressed"],
        "highest_impact": top["impact_class"] if top else "UNKNOWN",
        "affected_direct_assets": sorted(direct),
        "affected_context_assets": sorted(context),
        # Straight from the gate. The desk does not compute a direction
        # and has no way to: there is no headline on this payload.
        "direction": top["for_symbol"]["direction"] if top else "UNKNOWN",
        "direction_confidence": (top["for_symbol"]["direction_confidence"]
                                 if top else "UNKNOWN"),
        "validated_direction": bool(top and top["for_symbol"]["validated"]),
        "event_confidence": top["event_confidence"] if top else "UNKNOWN",
        # EVIDENCE, NOT DIRECTION. The desk renders this beside the word
        # "evidence" and beside `direction`, which stays UNKNOWN.
        "evidence_polarity": (top["for_symbol"]["evidence_polarity"]
                              if top else "UNKNOWN"),
        "main_driver": top["event_type"] if top else "",
        "themes": sorted({t for f in facts for t in f.get("themes", [])}),
        "sentiment_only_count": sum(1 for f in facts if f.get("sentiment_only")),
        "verified_source_count": (top.get("verified_source_count", 0) if top else 0),
        "feed_state": full["feed"]["state"],
        "latest_headline_age_min": top["freshness"]["age_min"] if top else None,
        "direction_policy": full["direction_policy"],
        "note": ("news is context only — it is not a trade instruction, and "
                 "the validated production plan is the only executable one"),
    }


DIRECT_REL = "DIRECT"


def _rank(level) -> int:
    return {"CRITICAL": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1}.get(
        str(level or "").upper(), 0)
