"""🌍 GEOPOLITICAL NEWS — the headlines the economic calendar cannot carry.

Shyam pasted breaking news about an Iranian alert and asked why the desk
knew nothing about it. It could not: the only feed behind the desk is the
economic calendar, which carries scheduled releases. A war is not a data
release, so the desk's headline line was structurally blind to the most
important thing happening that day.

This adds a second, clearly separate feed, and everything about it is
written to keep it in its place.

THE RULES ARE DATA AND DISCLOSED. Publishers, keywords, categories,
severities and the market conventions are all tables at the top of this
file. Adding a publisher or a keyword is an edit here and a test — never a
change to the classifier.

ITS AUTHORITY IS LOWER THAN A NUMBER'S. A released figure compared against
its own previous is ARITHMETIC. A headline matched on keywords is an
INFERENCE: it cannot read a sentence, only spot a word, and "Iran and
Israel agree ceasefire" shares its words with "Israel strikes Iran". So
the classification ships with its matched words attached, a de-escalation
vocabulary that flips the sign, and a rule that the calendar's figure wins
when both speak about one asset. Objective findings may veto; inferences
may not.

THE MARKET CONVENTIONS ARE STATED, NOT MEASURED. "Conflict lifts gold" is
a convention this file asserts and labels as one — exactly as
reaction.INVERSE_TO_DXY does. It has not been validated on this system's
own data and must not be presented as though it had.

NOT FOR THE LIVE PATH. Nothing here gates, dispatches or reaches an
executor. v7 and v18 do not consult it.
"""
from __future__ import annotations

import hashlib
import os
import re
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.trading import GeoEvent
from app.services.market_time import aware

RULE = "geo-news-v1"
AUTHORITY = ("display + read-only feed — a keyword classification over headlines "
             "from a fixed publisher list; an INFERENCE, weaker than a released "
             "figure; no engine reads it, it gates nothing")

# A headline older than this is history, not news. It is still stored — the
# record is the point — but it stops being shown as the current situation.
FRESH_H = 12
# Beyond this the whole feed is treated as not answering, because a stale
# feed that looks quiet is the exact failure this module was built to fix.
FEED_MAX_AGE_H = 6

HIGH, MEDIUM, LOW = "HIGH", "MEDIUM", "LOW"
RISK_OFF, RISK_ON, UNCLEAR = "RISK_OFF", "RISK_ON", "UNCLEAR"

# ── PUBLISHERS ───────────────────────────────────────────────────────────
# Operator-configured and fixed (Iron Rule: no arbitrary HTTP). Override the
# whole list with BB_GEO_FEEDS as "name|url,name|url". These defaults are
# wire-format RSS endpoints; whether a given one answers from a given box is
# an operational fact the fetcher reports, never something this file assumes.
# VERIFIED FROM THE BOX on 2026-09-20: these two answered and returned 49
# headlines between them. Two more shipped in the first draft and are gone —
# Reuters' agency feed returned HTTP 404 and the rsshub AP mirror HTTP 403 —
# because a default that fails on the only machine that has ever run it is
# not a default, it is a line in a log the operator has to learn to ignore.
# Add your own with BB_GEO_FEEDS; the fetcher names every feed and its error
# on every run, so a new one proves itself in one line.
DEFAULT_FEEDS: list[tuple[str, str]] = [
    ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
    ("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml"),
]


def feeds() -> list[tuple[str, str]]:
    raw = os.environ.get("BB_GEO_FEEDS", "").strip()
    if not raw:
        return list(DEFAULT_FEEDS)
    out = []
    for part in raw.split(","):
        if "|" in part:
            name, url = part.split("|", 1)
            if name.strip() and url.strip():
                out.append((name.strip()[:64], url.strip()))
    return out or list(DEFAULT_FEEDS)

# ── CLASSIFICATION ───────────────────────────────────────────────────────
# (category, severity, symbols, patterns). First category whose pattern
# matches wins; the matched words are recorded on the row.
#
# The symbol lists are the STATED convention for which markets a category
# touches — gold and oil for conflict, indices for risk. An asset absent
# from every list gets no headline from this feed rather than a vague one.
CATEGORIES: list[tuple[str, str, list[str], list[str]]] = [
    # ETH and NAS100 added in v5.54: ETH mirrors BTC (a risk asset) and
    # NAS100 mirrors US100 (the same index under another broker's name).
    # The FX majors stay OUT of this list, as they always were — a war
    # headline reaches them through MONETARY, which is where EURUSD has
    # always been. Widening CONFLICT to cover a gap in a different
    # category would have changed a deliberate rule as a side effect.
    ("CONFLICT", HIGH, ["GOLD", "SILVER", "OIL", "US100", "US30", "NAS100",
                        "NVDA", "BTC", "ETH", "LTC", "SOL", "XRP",
                        "DXY", "US10Y"], [
        r"\bwar\b", r"\bstrike[sd]?\b", r"\bair ?strike", r"\bmissile", r"\bdrone attack",
        r"\binvasion\b", r"\binvade", r"\battack(s|ed)?\b", r"\bbomb(ing|ed)?\b",
        r"\bmilitary (action|operation|alert)", r"\bretaliat", r"\bescalat",
        r"\btroops?\b", r"\bwarship", r"\bnuclear\b", r"\bceasefire\b", r"\btruce\b",
        # Added after the first pass read the real headline that prompted
        # this feature — "Iran issues Code 100, its highest armed forces
        # alert" — as OTHER. Every pattern below comes from a headline
        # Shyam actually pasted, not from imagination, and each is narrow:
        # bare "alert" would catch weather and product recalls.
        r"\barmed forces\b", r"\bcode 100\b", r"\bhighest[^.]{0,20}alert\b",
        r"\bsecurity alert", r"\bstate of emergency\b", r"\bmobiliz",
        r"\bhouthi", r"\bterror", r"\bproxy (force|group|militia)",
        # ACT-FORMS of the bare nouns in WEAK_ALONE. They match ALONGSIDE
        # the noun, which is what lifts a real event back out of the
        # context-only branch below. Added with that branch, never before.
        r"\bdeclare[sd]? war\b", r"\bat war\b", r"\bwar break[s]? out\b",
        r"\bgo(es|ing)? to war\b", r"\bwar with\b",
        r"\btroops? (mass|deploy|cross|enter|advance|withdraw)",
        r"\bdeploys? troops?\b", r"\bsend(s|ing)? troops?\b",
        r"\bnuclear (test|strike|weapon|warhead|site|facility|program)",
        r"\bterror (attack|strike|plot)\b",
        r"\bannihilat", r"\bmajor (strike|escalation)\b",
    ]),
    ("ENERGY", HIGH, ["OIL", "GOLD"], [
        r"\boil (field|facility|refiner|tanker|pipeline|supply|export)",
        r"\brefiner(y|ies)\b", r"\bpipeline\b", r"\bstrait of hormuz\b",
        r"\bopec\b", r"\bcrude\b", r"\benergy infrastructure\b",
    ]),
    ("SANCTIONS", MEDIUM, ["GOLD", "OIL", "US100", "NAS100", "NVDA",
                           "BTC", "ETH", "LTC", "SOL", "XRP", "DXY"], [
        r"\bsanction", r"\bembargo\b", r"\bexport controls?\b", r"\btariff",
        r"\btrade war\b",
    ]),
    ("MONETARY", MEDIUM, ["GOLD", "US100", "US30", "NAS100", "NVDA", "EURUSD",
                          "GBPUSD", "AUDUSD", "NZDUSD", "DXY", "US10Y"], [
        r"\bemergency (meeting|rate)", r"\bunscheduled\b.*\b(fed|ecb|boj)\b",
        r"\bintervention\b", r"\bcurrency intervention\b",
    ]),
    ("DISASTER", LOW, ["OIL"], [
        r"\bearthquake\b", r"\bhurricane\b", r"\btyphoon\b", r"\bflood(s|ing)?\b",
    ]),
]

# Words that mean the situation is easing. They do not change the category —
# a ceasefire is still CONFLICT news — they flip the direction, because
# "ceasefire" and "strike" move gold opposite ways and a classifier that
# could not tell them apart would be worse than no classifier.
DE_ESCALATION = [
    r"\bceasefire\b", r"\btruce\b", r"\bpeace (deal|talks|agreement)\b",
    r"\bde-?escalat", r"\bwithdraw(al|s|n)?\b", r"\btalks? resume",
    r"\bagree(d|ment)? to (halt|stop|end)\b", r"\bdiplomatic breakthrough\b",
]

# Escalation raises severity one step; these are the words that mean it.
ESCALATION = [r"\bescalat", r"\bhighest alert\b", r"\bcode 100\b", r"\bimminent\b",
              r"\bmobiliz", r"\bstate of emergency\b", r"\bevacuat"]

# ── CONTEXT WORDS: the conflict word NAMES A TOPIC, not an event ─────────
# "Postponing the future: War and inflation redraw marriage terms in Iran"
# matched `war`, scored CONFLICT/HIGH and put BULLISH on oil. It is a
# social feature about marriage customs. No retrospective marker, so v5.53
# could not help; the fault is a different shape.
#
# THE DISTINCTION IS OBJECTIVE AND IT IS NOT "WHAT THE SENTENCE MEANS".
# It is WHICH PATTERN MATCHED. Some of CONFLICT's words report an ACT —
# strike, missile, invasion, bombing. Others merely name a SUBJECT — war,
# troops, nuclear, terror. A headline that matched only subject words has
# reported no event, and **a bias is a claim about a move**, so there is
# nothing for the convention to apply to. Direction UNCLEAR, severity
# capped: the same verdict as the retrospective case and for the same
# reason — the classifier cannot tell whether anything happened.
#
# SO THE REAL EVENTS KEEP THEIR WORDS. Every subject word below has its
# act-form listed as a STRONG pattern in CATEGORIES ("declares war", "at
# war", "troops mass", "nuclear test"), which matches alongside the bare
# noun and takes the headline out of this branch. Blinding the feed to a
# genuine war declaration to silence a marriage feature would be a much
# worse trade than the one it fixes.
WEAK_ALONE = {
    r"\bwar\b", r"\btroops?\b", r"\bnuclear\b", r"\bterror",
    r"\bmilitary (action|operation|alert)", r"\barmed forces\b",
}

# ── RETROSPECTIVE: the conflict word is describing the PAST ──────────────
# "Gaza's children return to classrooms after years of Israeli attacks"
# matched `attacks`, scored CONFLICT/HIGH, and put a confident BEARISH on
# BTC. The headline is about schools reopening. The conflict word sits in a
# subordinate clause naming the background, and a keyword matcher cannot
# see a clause — it was always going to read this as a live attack.
#
# THE FIX IS NOT A SECOND GUESS AT THE DIRECTION. This is not a
# de-escalation story either: "after years of attacks" carries no claim
# that anything has eased. What the presence of a retrospective marker
# establishes is narrower and objective — **the matched word may not refer
# to a current event, and this classifier cannot tell.** So the direction
# becomes UNCLEAR, not RISK_ON, and the severity is capped, because an
# event we cannot date is not an emergency.
#
# UNKNOWN ≠ any direction (Freshness Law). A headline the classifier cannot
# read must not emerge as a confident bias on an asset; it stays on the
# page, with its reason, saying that it could not be read.
#
# The list is deliberately NARROW. Every entry is a construction that puts
# a noun in the past or in a frame of reference, not a mood word: broad
# terms would suppress live news, and suppressing live news is the failure
# this whole module was built to end. A miss here costs a labelled UNKNOWN;
# over-matching costs the Code 100 headline.
RETROSPECTIVE = [
    r"\bafter (years|months|decades|weeks) of\b",
    r"\b(years|months|decades) of\b",
    r"\baftermath of\b", r"\banniversary of\b",
    r"\bsince the (war|conflict|invasion|fighting) (began|started|ended)\b",
    r"\blook(s|ing|ed)? back\b", r"\bin retrospect\b",
    r"\brebuild(s|ing)?\b", r"\breconstruction\b",
    r"\breturn(s|ing|ed)? to (class|school|normal|work)",
    r"\bhistor(y|ical|ians)\b", r"\bdocumentar(y|ies)\b",
    r"\bremember(s|ing|ed)?\b", r"\bcommemorat", r"\bmemorial\b",
]

# The STATED convention, per category, for a risk-off move. Not measured on
# this system's data; asserted, labelled, and testable.
RISK_OFF_BIAS: dict[str, dict[str, str]] = {
    "GOLD": {"RISK_OFF": "BULLISH", "RISK_ON": "BEARISH"},
    "SILVER": {"RISK_OFF": "BULLISH", "RISK_ON": "BEARISH"},
    "OIL": {"RISK_OFF": "BULLISH", "RISK_ON": "BEARISH"},
    "US100": {"RISK_OFF": "BEARISH", "RISK_ON": "BULLISH"},
    "US30": {"RISK_OFF": "BEARISH", "RISK_ON": "BULLISH"},
    "NAS100": {"RISK_OFF": "BEARISH", "RISK_ON": "BULLISH"},
    "BTC": {"RISK_OFF": "BEARISH", "RISK_ON": "BULLISH"},
    "ETH": {"RISK_OFF": "BEARISH", "RISK_ON": "BULLISH"},
    "EURUSD": {"RISK_OFF": "BEARISH", "RISK_ON": "BULLISH"},
    "GBPUSD": {"RISK_OFF": "BEARISH", "RISK_ON": "BULLISH"},
    # DXY is the dollar itself, so it is the one instrument on this desk
    # whose sign under risk-off is not really in dispute — and it was
    # missing, which Shyam spotted immediately ("DXY main for geopolitical
    # is it sir"). It is the documented inverse of EURUSD, which has sat in
    # this table since v5.50 pointing the other way.
    "DXY": {"RISK_OFF": "BULLISH", "RISK_ON": "BEARISH"},

    # ── v5.56, from the box's OWN list of twenty tracked markets ────────
    # The alt-coins mirror BTC and ETH: risk assets, same sign, no new
    # claim. NVDA mirrors US100 — it is a Nasdaq mega-cap, and export
    # controls are the single most direct geopolitical channel it has,
    # which is why it sits in SANCTIONS as well.
    "LTC": {"RISK_OFF": "BEARISH", "RISK_ON": "BULLISH"},
    "SOL": {"RISK_OFF": "BEARISH", "RISK_ON": "BULLISH"},
    "XRP": {"RISK_OFF": "BEARISH", "RISK_ON": "BULLISH"},
    "NVDA": {"RISK_OFF": "BEARISH", "RISK_ON": "BULLISH"},
    # The commodity/risk currencies, the same sign as EURUSD and GBPUSD
    # and for the same reason — risk-off bids the dollar against them.
    # They join EURUSD in MONETARY and stay out of CONFLICT, exactly as
    # the FX majors always have.
    "AUDUSD": {"RISK_OFF": "BEARISH", "RISK_ON": "BULLISH"},
    "NZDUSD": {"RISK_OFF": "BEARISH", "RISK_ON": "BULLISH"},
    # US10Y IS THE YIELD, not a note price. That was decided once and
    # recorded — docs/OPEN_ITEMS.md C10 (2026-09-02), after the broker's
    # UST10Y candles turned out to be the T-NOTE PRICE and the two were
    # being read as one series. Flight to quality bids the note, so the
    # YIELD FALLS: risk-off is BEARISH here. Written with the citation
    # because the sign inverts if anyone re-reads the name as a price,
    # and an inverted bias is not a degraded one.
    "US10Y": {"RISK_OFF": "BEARISH", "RISK_ON": "BULLISH"},
}

# USDJPY IS ABSENT ON PURPOSE, and this is the honest half of the table.
# Risk-off bids the dollar AND the yen — two safe havens on opposite sides
# of one pair — so the convention that works for EURUSD and GBPUSD has no
# defensible sign here. Every other entry above is a convention this file
# is willing to assert; asserting one for USDJPY would be inventing a side
# to avoid printing UNKNOWN, which is the failure mode this module spends
# its whole docstring guarding against. `bias_for` already says "no stated
# risk convention" and that sentence is exactly true.
NO_CONVENTION_REASON = {
    "USDJPY": ("risk-off bids both the dollar and the yen, so this pair has "
               "no defensible sign — stated as UNKNOWN rather than guessed"),
    "USDCHF": ("the franc is the other classic safe haven, so risk-off bids "
               "both sides of this pair — no defensible sign, stated as "
               "UNKNOWN rather than guessed"),
    "USDCAD": ("risk-off bids the dollar, but the conflict that causes it "
               "lifts oil, which bids the loonie — the two legs point "
               "opposite ways and neither reliably wins, so no sign is "
               "asserted"),
}
# EVERY symbol here must appear in at least one category above, or its
# convention is unreachable: BTC shipped in this table and in no category, so
# a conflict headline could never attach to it and the desk showed BTC only
# the calendar. A dead entry in a rules table is worse than a missing one —
# it reads as coverage. A test asserts the two tables agree.
CONVENTION_NOTE = ("a STATED convention (conflict lifts gold, oil and the safe "
                   "havens; risk assets fall), asserted by geo_news.py and not "
                   "validated on this system's own data")

_SEV_ORDER = [LOW, MEDIUM, HIGH]


def _hits(text: str, patterns: list[str]) -> list[str]:
    low = (text or "").lower()
    return [m.group(0) for p in patterns for m in [re.search(p, low)] if m]


def classify(headline: str) -> dict:
    """Category, severity, direction and affected symbols — pure and fixed.

    Unmatched is not forced into a category: it returns OTHER with no
    symbols, so an unclassifiable headline attaches to nothing rather than
    to everything.
    """
    for category, severity, symbols, patterns in CATEGORIES:
        matched = _hits(headline, patterns)
        if not matched:
            continue
        easing = _hits(headline, DE_ESCALATION)
        rising = _hits(headline, ESCALATION)
        # Escalation and de-escalation words assert something about the
        # PRESENT, so either of them settles the tense and outranks a
        # retrospective marker: "ceasefire holds after years of war" is a
        # ceasefire. Only when the headline makes no present-tense claim
        # does the retrospective marker decide.
        looking_back = [] if (easing or rising) else _hits(headline, RETROSPECTIVE)
        # Did anything in this category's list report an ACT, or only name
        # a subject? Escalation words count as an act; so does any pattern
        # outside WEAK_ALONE.
        strong = _hits(headline, [p for p in patterns if p not in WEAK_ALONE])
        topic_only = bool(matched) and not strong and not rising and not easing
        sev = severity
        if rising and sev != HIGH:
            sev = _SEV_ORDER[min(_SEV_ORDER.index(sev) + 1, 2)]
        if (looking_back or topic_only) and sev == HIGH:
            sev = MEDIUM        # it may not be current; it is not an emergency
        direction = (UNCLEAR if (looking_back or topic_only)
                     else RISK_ON if easing else RISK_OFF)
        note = (f"matched {', '.join(sorted(set(matched))[:4])} → {category}/{sev}"
                + (f"; de-escalation words {', '.join(sorted(set(easing))[:2])} → RISK_ON"
                   if easing else "")
                + (f"; escalation words {', '.join(sorted(set(rising))[:2])}"
                   if rising else "")
                + (f"; retrospective wording {', '.join(sorted(set(looking_back))[:2])}"
                   " → the matched word may describe the PAST, so direction is "
                   "UNCLEAR and severity is capped" if looking_back else "")
                + ("; the match NAMES A TOPIC and reports no act, so direction "
                   "is UNCLEAR and severity is capped" if topic_only else ""))
        return {"category": category, "severity": sev, "direction": direction,
                "symbols": list(symbols), "note": note[:300], "matched": matched}
    return {"category": "OTHER", "severity": LOW, "direction": UNCLEAR,
            "symbols": [], "note": "no rule matched — attaches to no market, "
                                   "rather than to all of them", "matched": []}


def covers(symbol: str) -> bool:
    """Can a geopolitical headline reach this asset AT ALL?

    ABSENCE IS NOT ZERO. A desk that shows "no headline for this asset"
    says the feed was consulted and had nothing. For a symbol in no
    category, the feed was never able to answer: no headline could have
    reached it however loud the world got. Those are different facts and
    the second one is a gap in this file, not a quiet day — the reader has
    to be able to tell, or a permanently blind asset looks calm forever.

    This is the same failure BTC had: it shipped with a convention and in
    no category, so a war headline could never attach to it. That one was
    caught by a test; this one was caught by Shyam picking ETH.
    """
    return any(symbol in symbols for _, _, symbols, _ in CATEGORIES)


def coverage(db: Session | None = None) -> dict:
    """Every symbol the DESK ACTUALLY OFFERS, and whether this feed sees it.

    **THE LIST HAS TO COME FROM THE DATABASE.** v5.54 asserted coverage
    against `DEFAULT_SYMBOLS`, eleven names in a constant — while the desk
    was offering **twenty**, because `desk.tracked_symbols` returns every
    symbol with stored candles and the platform carries more than its core
    universe. So the test that was supposed to end blind assets was
    checking two thirds of the board, and DXY — the dollar index, the most
    geopolitically reactive instrument here — sat outside it until Shyam
    picked it off the page.

    That is the same mistake one level up from the one v5.54 fixed: the
    invariant compared the rules against another list of rules instead of
    against what the platform does. A hardcoded universe cannot report a
    symbol nobody remembered to hardcode.

    With no session it falls back to the constant and SAYS SO in `source`,
    because a report that silently narrows its own scope is how this got
    missed the first time.
    """
    from app.models.trading import DEFAULT_SYMBOLS

    tracked, source = list(DEFAULT_SYMBOLS), "DEFAULT_SYMBOLS (no session given)"
    if db is not None:
        try:
            from app.services.desk import tracked_symbols
            live = tracked_symbols(db)
            if live:
                tracked, source = live, "desk.tracked_symbols (symbols with candles)"
        except Exception as exc:                 # noqa: BLE001 — a state, never a crash
            source = f"DEFAULT_SYMBOLS (live list unreadable: {type(exc).__name__})"

    blind = [x for x in tracked if not covers(x)]
    return {"rule": RULE, "source": source, "tracked": sorted(tracked),
            "covered": sorted(x for x in tracked if covers(x)),
            "not_covered": blind,
            "reasons": {x: NO_CONVENTION_REASON.get(
                x, "no category in geo_news.py lists this symbol") for x in blind}}


def reclassify(db: Session, now: datetime | None = None) -> dict:
    """Re-run the classifier over stored rows.

    `affected_symbols`, `severity` and `direction` are frozen at INGEST.
    So adding ETH and DXY to a category does nothing for the headlines
    already in the table — the desk would keep showing them blind until
    new ones arrived, which on a quiet weekend could be a long time, and
    would look exactly like the rules not having been deployed.

    Rewrites only what the classifier produces; the headline, source, URL
    and timestamps are never touched. It is idempotent: the classifier is
    pure, so running it twice changes nothing the second time.
    """
    now = aware(now) if now else datetime.now(timezone.utc)
    changed = seen = 0
    for row in db.query(GeoEvent).all():
        seen += 1
        c = classify(row.headline)
        before = (row.category, row.severity, row.direction, list(row.affected_symbols or []))
        after = (c["category"], c["severity"], c["direction"], list(c["symbols"]))
        if before == after:
            continue
        (row.category, row.severity, row.direction,
         row.affected_symbols, row.mapping_note) = (*after, c["note"])
        changed += 1
    db.commit()
    return {"rule": RULE, "as_of": now, "seen": seen, "changed": changed}


def bias_for(symbol: str, direction: str) -> tuple[str, str]:
    """(bias, why) for one asset under a risk direction. UNKNOWN if this
    asset has no stated convention — never guessed from a neighbour."""
    table = RISK_OFF_BIAS.get(symbol)
    # UNCLEAR and "no convention for this symbol" are different facts and
    # must not print the same sentence. The first version returned the
    # second message for both, which would have told a reader that BTC has
    # no stated risk convention — it does; what was missing was the
    # direction to look it up with.
    if direction == UNCLEAR:
        return "UNKNOWN", ("the headline's direction could not be read, so no "
                           "convention applies — an unreadable headline is not "
                           "a neutral one and is never resolved to a side")
    if not table:
        why = NO_CONVENTION_REASON.get(symbol)
        return "UNKNOWN", (f"{symbol}: {why}" if why else
                           f"{symbol} has no stated risk convention, so a "
                           "geopolitical headline implies nothing for it here")
    if direction not in table:
        return "UNKNOWN", (f"{symbol} has a stated convention but not for "
                           f"'{direction}', so nothing is claimed")
    return table[direction], f"{direction} → {table[direction]} for {symbol}; {CONVENTION_NOTE}"


def store(db: Session, items: list[dict], now: datetime | None = None) -> dict:
    """Upsert headlines. Returns counts — stored, duplicate, unclassified."""
    now = aware(now) if now else datetime.now(timezone.utc)
    stored = dup = skipped = 0
    for item in items or []:
        headline = str(item.get("headline") or item.get("title") or "").strip()
        url = str(item.get("url") or "").strip()
        if not headline:
            skipped += 1
            continue
        if not url:                       # a stable key even without a link
            url = "urn:geo:" + hashlib.sha256(headline.encode()).hexdigest()[:32]
        if db.query(GeoEvent).filter(GeoEvent.url == url[:500]).first():
            dup += 1
            continue
        published = item.get("published_at")
        try:
            pub = aware(datetime.fromisoformat(str(published))) if published else now
        except (TypeError, ValueError):
            pub = now
        c = classify(headline)
        db.add(GeoEvent(
            headline=headline[:300], source=str(item.get("source") or "unknown")[:64],
            url=url[:500], published_at=pub, fetched_at=now,
            category=c["category"], severity=c["severity"],
            direction=c["direction"],
            affected_symbols=c["symbols"], mapping_note=c["note"]))
        stored += 1
    db.commit()
    return {"stored": stored, "duplicate": dup, "skipped": skipped}


def feed_state(db: Session, now: datetime | None = None) -> dict:
    """Is this feed answering at all? A quiet feed and a quiet world are
    different facts, and only one of them is good news."""
    now = aware(now) if now else datetime.now(timezone.utc)
    last = db.query(GeoEvent).order_by(GeoEvent.fetched_at.desc()).first()
    if last is None:
        return {"state": "UNKNOWN", "age_min": None, "note":
                "no geopolitical headline has ever been posted — the feed has "
                "never run. Silence here is not a quiet world"}
    age = round((now - aware(last.fetched_at)).total_seconds() / 60)
    if age > FEED_MAX_AGE_H * 60:
        return {"state": "STALE", "age_min": age, "note":
                f"the geopolitical feed last posted {age} min ago (limit "
                f"{FEED_MAX_AGE_H}h) — treat it as not answering, not as calm"}
    return {"state": "LIVE", "age_min": age, "note": ""}


def for_symbol(db: Session, symbol: str, now: datetime | None = None) -> GeoEvent | None:
    """The strongest FRESH headline touching this symbol, or None.

    Strongest first, then newest — a HIGH from four hours ago outranks a
    LOW from ten minutes ago, which is the order a desk cares about.
    """
    now = aware(now) if now else datetime.now(timezone.utc)
    rows = (db.query(GeoEvent)
            .filter(GeoEvent.published_at >= now - timedelta(hours=FRESH_H))
            .order_by(GeoEvent.published_at.desc()).limit(200).all())
    mine = [r for r in rows if symbol in (r.affected_symbols or [])]
    if not mine:
        return None
    return min(mine, key=lambda r: (-_SEV_ORDER.index(r.severity)
                                    if r.severity in _SEV_ORDER else 0,
                                    -aware(r.published_at).timestamp()))


def board(db: Session, now: datetime | None = None, limit: int = 25) -> dict:
    """Every fresh headline, newest first, for a display."""
    now = aware(now) if now else datetime.now(timezone.utc)
    rows = (db.query(GeoEvent)
            .filter(GeoEvent.published_at >= now - timedelta(hours=FRESH_H))
            .order_by(GeoEvent.published_at.desc()).limit(limit).all())
    return {"rule": RULE, "as_of": now, "authority": AUTHORITY,
            "feed": feed_state(db, now), "fresh_h": FRESH_H,
            "convention": CONVENTION_NOTE,
            "sources": [name for name, _ in feeds()],
            "rows": [{"headline": r.headline, "source": r.source, "url": r.url,
                      "published_at": aware(r.published_at),
                      "minutes": round((now - aware(r.published_at)).total_seconds() / 60),
                      "category": r.category, "severity": r.severity,
                      "symbols": list(r.affected_symbols or []),
                      "note": r.mapping_note} for r in rows]}
