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

# ── TWO VOCABULARIES, AND THEY ARE NOT THE SAME QUESTION (v5.57) ───────
# SEVERITY answers "how big is this event". DIRECTION answers "which way
# does an instrument move". A CRITICAL event can have UNKNOWN direction
# and routinely does — that is not a degraded answer, it is the correct
# one, and the desk showed BEARISH where it belonged because one scale
# was doing both jobs.
CRITICAL, HIGH, MEDIUM, LOW = "CRITICAL", "HIGH", "MEDIUM", "LOW"
SEVERITY_SCALE = (LOW, MEDIUM, HIGH, CRITICAL)

# The EVENT's risk polarity. Metadata about the world, never an
# instruction about an instrument.
RISK_OFF, RISK_ON, UNCLEAR = "RISK_OFF", "RISK_ON", "UNCLEAR"

# The EVENT's life cycle, which is not the row's.
NEW, ONGOING, RESOLVED, STATUS_UNKNOWN = "NEW", "ONGOING", "RESOLVED", "UNKNOWN"

# How sure we are THE EVENT HAPPENED. Never how sure we are about a price.
CONF_HIGH, CONF_MEDIUM, CONF_LOW, CONF_UNKNOWN = "HIGH", "MEDIUM", "LOW", "UNKNOWN"

# How an asset relates to an event. DIRECT means the event physically
# involves this market — a refinery is oil. CONTEXT means a conventional
# or sentiment link, which is a weaker claim and is labelled as one.
DIRECT, CONTEXT = "DIRECT", "CONTEXT"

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
# ── A TIER IS NOT A FEED ───────────────────────────────────────────────
# `config/crypto_sources.yaml` rates a publisher when an item arrives
# FROM it. This list is where items come from. The two are different
# questions and a source can be in one and not the other.
#
# REUTERS IS RATED TIER 3 AND IS NOT IN THIS LIST. Its RSS endpoint
# returned 404 from the box on 2026-09-20 and was removed rather than
# left to fail silently — a dead feed is indistinguishable from a quiet
# world. It is recorded here so the next person does not re-add the same
# URL and re-learn it. Reuters items still classify correctly at tier 3
# when they arrive by another route; what is missing is the route.
#
# Adding a feed: verify it returns 200 FROM THE BOX first. A URL that
# works from a laptop and 404s from the server is the same failure.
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
                        "NVDA", "BTC", "ETH", "LTC", "LINK", "SOL", "XRP",
                        "DXY", "US10Y"], [
        r"\bwar\b", r"\bstrike[sd]?\b", r"\bair ?strike", r"\bmissile", r"\bdrone attack",
        r"\binvasion\b", r"\binvade", r"\battack(s|ed)?\b", r"\bbomb(ing|ed)?\b",
        r"\bmilitary (action|operation|alert)", r"\bretaliat",
        # `\bescalat` USED TO BE HERE AND IS NOT ANY MORE (v5.59).
        # "Trump escalates media fight after week of setbacks" came back
        # CONFLICT/HIGH off that one word. An escalation word says "more
        # of something"; it does not say a CONFLICT exists. It belongs in
        # ESCALATION, where it raises the severity of a conflict another
        # pattern already established, and nowhere else. Real escalation
        # headlines keep their category through their own words: "Strait
        # of Hormuz traffic falls amid Iran escalation" is ENERGY by the
        # strait, "conflict escalates after months of strikes" is
        # CONFLICT by the strike.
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
        r"\bgo(es|ing)? to war\b",
        # `\bwar with\b` was here and is gone (v5.59). It lifted "What
        # are Iran's latest conditions to END ITS WAR with the US?" — an
        # explainer about terms for stopping one — to HIGH. The phrase
        # names a war; it does not report an act. "at war" and "declares
        # war" carry the act-forms without catching every sentence that
        # mentions a war's participants.
        r"\btroops? (mass|deploy|cross|enter|advance|withdraw)",
        r"\bdeploys? troops?\b", r"\bsend(s|ing)? troops?\b",
        r"\bnuclear (test|strike|weapon|warhead|site|facility|program)",
        r"\bterror (attack|strike|plot)\b",
        r"\bmissile attack\b", r"\bair attack\b", r"\barmed attack\b",
        r"\bcyber ?attack", r"\battack (kill|injur|wound|hit|damag|destro)",
        r"\battack on (the )?(city|capital|base|port|airport|refiner|pipeline"
        r"|ship|tanker|convoy|border|embassy|barracks|airfield)",
        r"\bannihilat", r"\bmajor (strike|escalation)\b",
    ]),
    ("ENERGY", HIGH, ["OIL", "GOLD", "SILVER"], [
        r"\boil (field|facility|refiner|tanker|pipeline|supply|export)",
        r"\brefiner(y|ies)\b", r"\bpipeline\b", r"\bstrait of hormuz\b",
        r"\bopec\b", r"\bcrude\b", r"\benergy infrastructure\b",
        # v5.94 — fuel policy: "US export ban on diesel" classified as OTHER and reached no
        # market. A refined-fuel export ban is an energy event; the class names the CANDIDATE
        # event, the asset map is a convention, the direction stays UNKNOWN as everywhere.
        r"\bdiesel\b", r"\bgasoline\b", r"\bpetrol\b", r"\bjet fuel\b", r"\bheating oil\b",
        r"\bnatural gas\b", r"\blng\b", r"\bfuel (export|ban|crisis|shortage|price|supply)",
        r"\bexport ban\b", r"\bexport (curb|limit|restriction)s?\b", r"\benergy (export|crisis|shortage|price)",
        r"\bfuel export", r"\bstrategic petroleum reserve\b",
    ]),
    ("SANCTIONS", MEDIUM, ["GOLD", "OIL", "US100", "NAS100", "NVDA",
                           "BTC", "ETH", "LTC", "LINK", "SOL", "XRP", "DXY"], [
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
    # v5.58 — BARE "attack" JOINS THEM. "Shark attack closes beach in
    # Queensland" and "Panic attacks: what the research actually shows"
    # both scored CONFLICT/HIGH: the word names a kind of act but not a
    # MILITARY one, and every genuinely military use in this feed carries
    # a qualifier — drone attack, missile attack, attack kills, attack on
    # a refinery. Those are listed as act-forms in CATEGORIES and match
    # alongside the bare noun, so real events are lifted straight back out.
    r"\battack(s|ed)?\b",
}

# ── PROOF THAT SOMETHING HAPPENED, NOT PROOF OF WHAT ───────────────────
# "Attack on Kyiv kills three" matched only the bare noun and came out
# MEDIUM/UNCLEAR — read as a subject mention, when the casualty clause is
# exactly the evidence that an act occurred.
#
# THESE ARE DELIBERATELY NOT IN `CATEGORIES`. A casualty word must never
# CREATE a category — "Bus crash kills three" is not a conflict. It may
# only LIFT a headline that some category already matched out of the
# topic-only branch. Evidence that something happened is not evidence of
# what happened, and the two jobs stay in different lists.
ACT_EVIDENCE = [
    r"\bkill(s|ed)?\b", r"\binjur\w+", r"\bwounded\b", r"\bcasualt",
    r"\bdestroy(s|ed)?\b", r"\bdamag(e|es|ed)\b", r"\bhit\b",
    r"\bseiz(e|ed|es)\b", r"\bcaptur(e|ed|es)\b", r"\bshot down\b",
    # WEAPONS ARE PHYSICAL PROOF, and they belong here for the same
    # reason casualties do. "Moscow attacked by more than 1,000 Ukrainian
    # drones" matched only the bare noun `attacked` and came out MEDIUM —
    # a thousand drones is not a subject mention.
    #
    # THEY ARE NOT IN `CATEGORIES`, and that is the whole point: as a
    # category trigger `\bdrones?\b` would make "Drone delivery service
    # launches" a CONFLICT. Here it can only strengthen a headline some
    # conflict pattern already matched.
    r"\bdrones?\b", r"\brockets?\b", r"\bartillery\b", r"\bshelling\b",
    r"\bwarplane", r"\bfighter jet", r"\bballistic\b", r"\bgrenade",
]

# ── WORDS THAT MEAN IT IS NOT A CONFLICT AT ALL ────────────────────────
# Narrower than WEAK_ALONE and stronger: a match here DISQUALIFIES the
# category outright rather than weakening it, because "shark attack" is
# not a low-confidence war — it is a different subject entirely, and
# leaving it in CONFLICT at MEDIUM would still attach it to gold and oil.
# Only unambiguous idioms belong here; anything debatable goes above.
NOT_MILITARY = [
    r"\bshark attack", r"\bpanic attack", r"\bheart attack",
    r"\basthma attack", r"\banxiety attack", r"\bdog attack",
    r"\bbear attack", r"\battack of (nerves|conscience)\b",
]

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
    # "the war heroes jailed 25 years ago" — an explicit age is the
    # plainest retrospective marker there is, and it was missing.
    r"\b\d+ (years?|months?|decades?) ago\b",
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
    # LINK is a risk asset like the rest of the alt-coins. Added in
    # v5.67 with its own crypto categories: until then `covers("LINK")`
    # was False and no headline could reach it — the ETH bug (v5.54) and
    # the DXY bug (v5.55) for a third time.
    "LINK": {"RISK_OFF": "BEARISH", "RISK_ON": "BULLISH"},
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

# ── CRITICAL IS NOT "VERY HIGH" ────────────────────────────────────────
# It is reserved for events that change the state of the system rather
# than move it: a nuclear detonation, a closed Strait of Hormuz, a
# declared war between states. Escalation words lift LOW to MEDIUM to
# HIGH and STOP THERE — if "escalates" could reach CRITICAL, the top of
# the scale would be reached by adjective inflation in a fortnight and
# the level would mean nothing when it was needed.
CRITICAL_EVENTS = [
    r"\bnuclear (detonat|strike|attack|bomb)", r"\bnuclear weapon used\b",
    r"\bstrait of hormuz (clos|block|shut)", r"\bcloses? the strait\b",
    r"\bdeclare[sd]? war\b", r"\bfull[- ]scale invasion\b",
    r"\bworld war\b", r"\bmartial law\b",
]

# ── GEOGRAPHY AND ENTITIES: extracted, never inferred ──────────────────
# A table, like everything else here. A headline naming nobody gets [],
# which is a fact ("the source did not say") and not an empty default.
GEOGRAPHY = {
    "Russia/Ukraine": [r"\brussia", r"\bukrain", r"\bmoscow\b", r"\bkyiv\b",
                       r"\bkremlin\b", r"\bputin\b", r"\bzelensk"],
    "Middle East": [r"\biran\b", r"\bisrael", r"\bgaza\b", r"\blebanon\b",
                    r"\bhezbollah\b", r"\bhamas\b", r"\btehran\b",
                    r"\byemen\b", r"\bhouthi", r"\bstrait of hormuz\b",
                    r"\bred sea\b", r"\bsyria", r"\biraq"],
    "Asia-Pacific": [r"\bchina\b", r"\btaiwan\b", r"\bbeijing\b",
                     r"\bnorth korea\b", r"\bsouth china sea\b"],
    "Europe": [r"\bnato\b", r"\beuropean union\b", r"\bbrussels\b",
               r"\bgermany\b", r"\bfrance\b"],
    "Americas": [r"\bwashington\b", r"\bwhite house\b", r"\bvenezuela\b",
                 r"\bpentagon\b"],
}
ENTITIES = {
    "Russia": [r"\brussia", r"\bmoscow\b", r"\bkremlin\b", r"\bputin\b"],
    "Ukraine": [r"\bukrain", r"\bkyiv\b", r"\bzelensk"],
    "Iran": [r"\biran\b", r"\btehran\b"],
    "Israel": [r"\bisrael"],
    "United States": [r"\bu\.?s\.?\b", r"\bamerica", r"\bwashington\b",
                      r"\bpentagon\b", r"\bwhite house\b"],
    "China": [r"\bchina\b", r"\bbeijing\b"],
    "OPEC": [r"\bopec\b"],
    "NATO": [r"\bnato\b"],
    "Houthis": [r"\bhouthi"],
    "Hezbollah": [r"\bhezbollah\b"],
    "Hamas": [r"\bhamas\b"],
}

# ── STATUS: the life cycle of the EVENT, not of the row ────────────────
RESOLVED_WORDS = [r"\bceasefire (agreed|holds|begins|takes effect)",
                  r"\bwar ends\b", r"\bpeace (deal|agreement) signed\b",
                  r"\bconflict ends\b", r"\bhostages? released\b",
                  r"\bsanctions? lifted\b", r"\bembargo lifted\b"]
ONGOING_WORDS = [r"\bcontinue", r"\benters? (its )?(second|third|fourth)\b",
                 r"\bongoing\b", r"\bstill\b", r"\bpersist",
                 r"\bfor a (second|third|fourth) day\b", r"\banother\b"]

# ── DIRECT ASSET RELEVANCE: the event physically involves this market ──
# This is the mapping the user asked to be made explicit. Every entry
# carries the REASON it applies, and the reason is rendered — a symbol in
# a list cannot say why it is there, which is how BTC ended up BEARISH on
# a story about schools.
DIRECT_RELEVANCE = [
    (["OIL"], [r"\boil (field|facility|refiner|tanker|pipeline|supply|export|terminal)",
               r"\brefiner(y|ies)\b", r"\bpipeline\b", r"\bstrait of hormuz\b",
               r"\bcrude\b", r"\bopec\b", r"\benergy infrastructure\b",
               r"\btanker\b"],
     "the event physically involves oil infrastructure, shipping or supply"),
    (["GOLD", "SILVER"], [r"\bgold (reserve|mine|import|export|ban)",
                          r"\bbullion\b", r"\bcentral bank gold\b"],
     "the event physically involves the metal itself, not sentiment"),
    (["NVDA"], [r"\bchip", r"\bsemiconductor", r"\bexport controls?\b",
                r"\btaiwan\b", r"\bnvidia\b"],
     "the event physically involves semiconductors, export controls or Taiwan"),
    (["DXY", "US10Y"], [r"\bfederal reserve\b", r"\bfomc\b",
                        r"\btreasur(y|ies)\b", r"\bdebt ceiling\b"],
     "the event physically involves US monetary policy or Treasury issuance"),
]

# ── CRYPTO CATEGORIES JOIN THIS LIST (v5.67) ───────────────────────────
# One classifier, one answer. The crypto tables live in
# `crypto_news.py` — asset categories, themes, polarity and the INDIRECT
# mechanisms — and are appended here rather than classified by a second
# function. Two classifiers would be two answers for one headline, which
# is the failure `news_facts` was built to end.
#
# THEY ARE APPENDED, NOT PREPENDED. `classify` returns on the first
# category that matches, so order is precedence: a war headline that
# also says "bitcoin" is still CONFLICT. The crypto rules resolve the
# headlines the geopolitical ones do not claim.
def _crypto_categories() -> list[tuple[str, str, list[str], list[str]]]:
    from app.services.crypto_news import CRYPTO_CATEGORIES

    return [(name, sev, list(direct) + list(context), pats)
            for name, sev, direct, context, pats, _pol in CRYPTO_CATEGORIES]


CATEGORIES.extend(_crypto_categories())

# What each crypto category ASSERTS about polarity when nothing in the
# headline flips it. Kept beside the categories it belongs to rather
# than inside them, so the geopolitical tuples keep their shape.
def _asserted_polarity() -> dict[str, str]:
    from app.services.crypto_news import CRYPTO_CATEGORIES

    return {name: pol for name, _s, _d, _c, _p, pol in CRYPTO_CATEGORIES}


_SEV_ORDER = [LOW, MEDIUM, HIGH, CRITICAL]


def _hits(text: str, patterns: list[str]) -> list[str]:
    low = (text or "").lower()
    return [m.group(0) for p in patterns for m in [re.search(p, low)] if m]


def _label_hits(text: str, table: dict) -> list[str]:
    """Which labels in a {label: [patterns]} table this text matches."""
    return sorted(k for k, pats in table.items() if _hits(text, pats))


def _status(headline: str) -> tuple[str, str]:
    """NEW / ONGOING / RESOLVED / UNKNOWN, with the words that decided it.

    UNKNOWN is the default and is not a failure: most headlines do not say
    whether the thing they describe is starting, continuing or over, and
    guessing NEW would make every re-report of one strike look like a new
    strike — which is exactly how one event becomes a pattern.
    """
    if resolved := _hits(headline, RESOLVED_WORDS):
        return RESOLVED, f"resolution wording: {', '.join(sorted(set(resolved))[:2])}"
    if ongoing := _hits(headline, ONGOING_WORDS):
        return ONGOING, f"continuation wording: {', '.join(sorted(set(ongoing))[:2])}"
    return STATUS_UNKNOWN, ("the headline does not say whether this is "
                            "starting, continuing or over")


def map_assets(headline: str, category: str, symbols: list[str]) -> list[dict]:
    """Which markets this event touches, HOW, and WHY — one entry each.

    Two relevance classes, because they are two different claims:

    * **DIRECT** — the event physically involves this market. A drone that
      hits a refinery is an oil supply event; that is not an opinion about
      sentiment, it is what happened.
    * **CONTEXT** — a conventional or sentiment link, asserted by this
      file and never validated on our own data. Gold as a haven, BTC as a
      risk proxy. Weaker, and labelled weaker.

    Every entry carries its own reason string, because a list of symbols
    cannot say why any of them is in it — which is how a story about
    schools reopening reached BTC.
    """
    out: dict[str, dict] = {}
    # AN ASSET IN ITS OWN CATEGORY IS DIRECT. `DIRECT_RELEVANCE` only
    # knows the geopolitical physical links (oil infrastructure, chips),
    # so every crypto asset used to land CONTEXT — including the one its
    # category was named after: a Chainlink CCIP headline filed LINK as
    # "conventional context".
    from app.services.crypto_news import CRYPTO_DIRECT, CRYPTO_DIRECT_REASON

    for sym in CRYPTO_DIRECT.get(category, []):
        out[sym] = {"symbol": sym, "relevance": DIRECT,
                    "reason": CRYPTO_DIRECT_REASON, "matched": []}
    for targets, patterns, reason in DIRECT_RELEVANCE:
        if matched := _hits(headline, patterns):
            for sym in targets:
                out[sym] = {"symbol": sym, "relevance": DIRECT, "reason": reason,
                            "matched": sorted(set(matched))[:3]}
    for sym in symbols:
        if sym in out:
            continue                    # a DIRECT link is never downgraded
        out[sym] = {"symbol": sym, "relevance": CONTEXT,
                    "reason": (f"{category} news is conventionally read as "
                               f"context for {sym} — {CONVENTION_NOTE}"),
                    "matched": []}
    # DIRECT first: a reader scanning one line should meet the physical
    # link before the conventional one.
    return sorted(out.values(), key=lambda e: (e["relevance"] != DIRECT, e["symbol"]))


# ── SAME EVENT, DIFFERENT SUB-EDITOR ───────────────────────────────────
# The first version keyed on an exact stem set and failed its first real
# test: Reuters' "Drone attack damages Moscow oil refinery, Russian
# officials say", the BBC's "Moscow oil refinery damaged in drone attack"
# and Al Jazeera's "Russian refinery near Moscow damaged by drone attack"
# produced THREE rows. One event read as three, and a reader counting
# rows would have seen a pattern.
#
# Measured on exactly those headlines: the same-event pairs score
# Jaccard 0.60-0.67 on stems, and different events score 0.33 and below.
# The threshold sits at 0.5 with margin on both sides, and the margin is
# the reason to prefer this over a cleverer metric nobody can check.
SAME_EVENT_JACCARD = 0.5
DEDUP_WINDOW_H = 24     # beyond this, the same words are a second event


def _signature(headline: str) -> tuple[frozenset, tuple]:
    """(significant stems, actors in order of first mention)."""
    low = (headline or "").lower()
    stems = frozenset(_stem(w) for w in re.findall(r"[a-z0-9]+", low)
                      if len(w) >= 3 and w not in _STOP)
    seen, ordered = set(), []
    for _, name in sorted((m.start(), name)
                          for name, pats in ENTITIES.items()
                          for p in pats
                          for m in [re.search(p, low)] if m):
        if name not in seen:
            seen.add(name)
            ordered.append(name)
    return stems, tuple(ordered)


def same_event(a: str, b: str) -> bool:
    """Do two headlines describe ONE event?

    Word overlap decides, with one veto: **the actors must not be named
    in a different order.** "Israel strikes Iran" and "Iran strikes
    Israel" share every word and score 1.0 — merging them would not lose
    an event, it would attribute one country's act to the other. A
    headline naming no actor cannot contradict one that does, so it may
    still merge.
    """
    sa, aa = _signature(a)
    sb, ab = _signature(b)
    if not sa or not sb:
        return False
    if aa and ab and aa != ab:
        return False
    return len(sa & sb) / len(sa | sb) >= SAME_EVENT_JACCARD


def event_key(headline: str) -> str:
    """A stable key for ONE EVENT, across publishers.

    `url` dedups one publisher re-posting. It cannot group Reuters, the
    BBC and Al Jazeera covering one strike, and five copies of one fact
    read as five facts — which would turn a single event into a pattern
    and, with corroboration counted, into false confidence.

    Two parts, and the second exists because the first is not enough.

    1. The sorted set of significant word STEMS, so "damages" and
       "damaged" key the same and a re-headline by another sub-editor
       merges rather than doubling.
    2. **The ORDER the actors are named in.** A sorted bag of words makes
       "Israel strikes Iran" and "Iran strikes Israel" identical — the
       same five words, opposite events. Merging those would be far worse
       than showing two rows: it would attribute one country's act to the
       other. So the actor sequence is part of the key.

    Over-merging loses an event and can invert one; under-merging costs a
    duplicate row. The bar is therefore set high on purpose.
    """
    low = (headline or "").lower()
    stems = sorted({_stem(w) for w in re.findall(r"[a-z0-9]+", low)
                    if len(w) >= 3 and w not in _STOP})
    if len(stems) < 3:                  # too little to key on -> unique
        return hashlib.sha256((headline or "").encode()).hexdigest()[:32]
    actors = [name for _, name in sorted(
        (m.start(), name)
        for name, pats in ENTITIES.items()
        for p in pats
        for m in [re.search(p, low)] if m)]
    seen, ordered = set(), []
    for a in actors:                    # first mention wins, order kept
        if a not in seen:
            seen.add(a)
            ordered.append(a)
    basis = ">".join(ordered) + "|" + " ".join(stems)
    return hashlib.sha256(basis.encode()).hexdigest()[:32]


def _stem(word: str) -> str:
    """Crude, deterministic suffix stripping. Not linguistics — just
    enough that one sub-editor's "damages" and another's "damaged" do not
    become two events."""
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


_STOP = {
    "after", "with", "from", "that", "this", "than", "into", "over", "amid",
    "says", "said", "will", "have", "been", "were", "their", "they", "when",
    "what", "which", "while", "about", "more", "most", "some", "such", "also",
    "報道", "reports", "report",
}


def classify(headline: str) -> dict:
    """The structured fact for one headline — pure, fixed, and SPLIT.

    v5.57 broke one chain into four separate claims, because
    "attacked → CONFLICT/HIGH → BTC BEARISH" was doing four jobs at once
    and only the first had any evidence behind it:

    1. **Did something happen, and of what kind?**  `event_type`, with the
       matched words. A keyword can support this claim.
    2. **How big?**  `severity` — LOW/MEDIUM/HIGH/CRITICAL.
    3. **Which markets does it touch, and how?**  `asset_map`, each entry
       DIRECT or CONTEXT and carrying its own reason.
    4. **Which way does an instrument move?**  NOT ANSWERED HERE, and not
       answered by a keyword anywhere. See `news_facts.market_direction`,
       which returns UNKNOWN until the Evidence Law is satisfied.

    Severity and direction are different questions with different
    vocabularies. A CRITICAL event with UNKNOWN direction is the normal
    case, not a degraded one.

    Unmatched is not forced into a category: OTHER with no symbols, so an
    unclassifiable headline attaches to nothing rather than to everything.
    """
    from app.services.crypto_news import themes_for

    disqualified = _hits(headline, NOT_MILITARY)
    for category, severity, symbols, patterns in CATEGORIES:
        matched = _hits(headline, patterns)
        if not matched:
            continue
        if disqualified and category == "CONFLICT":
            # An unambiguous non-military idiom. Not a weak conflict — a
            # different subject, which must not reach gold and oil at all.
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
        strong = (_hits(headline, [p for p in patterns if p not in WEAK_ALONE])
                  # A casualty or damage clause proves an ACT occurred; it
                  # cannot say which kind, which is why it lives outside
                  # CATEGORIES and only ever lifts an existing match.
                  or _hits(headline, ACT_EVIDENCE))
        # SYSTEMIC WORDING IS AN ACT, and this ordering is load-bearing.
        # "Nuclear detonation reported" matches CONFLICT only through the
        # bare noun `nuclear`, so the topic-only test called it a subject
        # mention — and the row came out CRITICAL with LOW confidence and
        # UNCLEAR direction, which is three fields disagreeing about one
        # event. A phrase in CRITICAL_EVENTS reports something happening
        # by definition, so it counts as strong evidence before the
        # topic-only question is asked, not after.
        systemic = _hits(headline, CRITICAL_EVENTS)
        topic_only = (bool(matched) and not strong and not systemic
                      and not rising and not easing)
        sev = severity
        if rising and sev != HIGH:
            # Escalation words lift one step and STOP AT HIGH. If
            # "escalates" could reach CRITICAL the top of the scale would
            # be reached by adjective inflation within a fortnight.
            sev = _SEV_ORDER[min(_SEV_ORDER.index(sev) + 1, _SEV_ORDER.index(HIGH))]
        if (looking_back or topic_only) and sev == HIGH:
            sev = MEDIUM        # it may not be current; it is not an emergency
        if systemic:
            sev = CRITICAL      # a state change, not a big move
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
                   "is UNCLEAR and severity is capped" if topic_only else "")
                + (f"; SYSTEMIC wording {', '.join(sorted(set(systemic))[:2])}"
                   " → CRITICAL" if systemic else ""))
        status, status_why = _status(headline)
        assets = map_assets(headline, category, list(symbols))
        # ── INDIRECT (v5.67) ───────────────────────────────────────────
        # A NAMED MECHANISM connects the event to an asset it does not
        # directly concern. Inserted after DIRECT/CONTEXT so an asset
        # that already has a stronger relevance keeps it, and every
        # entry carries its mechanism — an INDIRECT with no mechanism is
        # a politer CONTEXT and the distinction dies the first time one
        # ships empty.
        from app.services.crypto_news import indirect_for, polarity

        # Only DIRECT blocks an upgrade: INDIRECT names a causal path
        # where CONTEXT only asserts a mood, so it replaces CONTEXT.
        direct_syms = {a["symbol"] for a in assets if a["relevance"] == DIRECT}
        promoted = indirect_for(headline, direct_syms)
        promoted_syms = {a["symbol"] for a in promoted}
        assets = [a for a in assets if a["symbol"] not in promoted_syms] + promoted
        assets.sort(key=lambda e: ({"DIRECT": 0, "INDIRECT": 1}.get(
            e["relevance"], 2), e["symbol"]))
        direct = [a["symbol"] for a in assets if a["relevance"] == DIRECT]
        themes = themes_for(headline)
        pol, pol_why = polarity(headline, _asserted_polarity().get(
            category, "UNKNOWN"))
        # PER-ASSET POLARITY. One event is POSITIVE evidence for the
        # assets it names or reaches by a mechanism, and UNKNOWN for the
        # ones it only colours: if we cannot say WHY an asset is
        # relevant, we cannot say the event is favourable to it.
        from app.services.crypto_news import polarity_for_asset

        for entry in assets:
            a_pol, a_why = polarity_for_asset(entry["relevance"], pol)
            entry["evidence_polarity"] = a_pol
            entry["polarity_why"] = a_why or pol_why
        # CONFIDENCE IS ABOUT THE EVENT, NEVER ABOUT A PRICE. One
        # publisher and an act-word is MEDIUM; corroboration raises it in
        # `store`. A topic-only or retrospective match is LOW, because
        # what is uncertain is whether an event was reported at all.
        conf = (CONF_LOW if (topic_only or looking_back)
                else CONF_MEDIUM)
        evidence = (f"{category} reported by keyword match on "
                    f"{', '.join(sorted(set(matched))[:3])}"
                    + (f"; directly involves {', '.join(direct)}" if direct else "")
                    + f"; {status_why}")
        return {"category": category, "event_type": category, "severity": sev,
                "direction": direction,
                # FROM THE ASSET MAP, NOT THE CATEGORY LIST. `symbols`
                # becomes `affected_symbols`, which every reader filters
                # on — so an asset reached by a MECHANISM was invisible:
                # the SEC tokenisation ruling built a correct ETH
                # INDIRECT entry and then returned no ETH, and /news for
                # ETH showed nothing.
                "symbols": [a["symbol"] for a in assets],
                "note": note[:300], "matched": matched,
                "themes": themes,
                # THE EVENT'S BEARING ON THE ASSET'S CASE — never a
                # market direction. `direction` above is the event's RISK
                # POLARITY and `news_facts.market_direction` is the
                # trading one, gated and UNKNOWN. Three fields, three
                # questions, and the word EVIDENCE is load-bearing
                # wherever this is rendered.
                "evidence_polarity": pol, "polarity_why": pol_why,
                "geography": _label_hits(headline, GEOGRAPHY),
                "entities": _label_hits(headline, ENTITIES),
                "status": status, "confidence": conf,
                "evidence": evidence[:500], "asset_map": assets,
                "event_key": event_key(headline)}
    return {"category": "OTHER", "event_type": "OTHER", "severity": LOW,
            "direction": UNCLEAR, "symbols": [],
            "themes": themes_for(headline), "evidence_polarity": "UNKNOWN",
            "polarity_why": ("no rule matched, so no evidence was classified "
                             "— UNKNOWN, never NEUTRAL, which would say the "
                             "evidence was assessed and found to have no "
                             "bearing"),
            "note": "no rule matched — attaches to no market, "
                    "rather than to all of them", "matched": [],
            "geography": _label_hits(headline, GEOGRAPHY),
            "entities": _label_hits(headline, ENTITIES),
            "status": STATUS_UNKNOWN, "confidence": CONF_UNKNOWN,
            "evidence": "no rule in geo_news.py matched this headline, so no "
                        "event type is claimed and no market is attached",
            "asset_map": [], "event_key": event_key(headline)}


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
    from app.services.crypto_sources import (may_carry_evidence,
                                             registry_fault, tier_for)

    now = aware(now) if now else datetime.now(timezone.utc)
    changed = seen = corroborated = filled = tiered = 0
    # A BROKEN REGISTRY MUST NOT ERASE TIERS THAT ARE ALREADY RECORDED.
    # `tier_for` answers None for every publisher when the YAML is
    # missing from the image, and None is "we do not know who this is" —
    # written over a recorded 5 it would quietly re-admit social posts to
    # corroboration. So the backfill stands down entirely when the
    # registry is faulted, rather than running with an empty one.
    registry_ok = not registry_fault()
    for row in db.query(GeoEvent).all():
        seen += 1
        c = classify(row.headline)
        before = (row.category, row.severity, row.direction,
                  list(row.affected_symbols or []), row.event_type,
                  list(row.geography or []), list(row.entities or []),
                  row.status, row.evidence, list(row.asset_map or []),
                  row.event_key, list(row.themes or []), row.evidence_polarity)
        after = (c["category"], c["severity"], c["direction"], list(c["symbols"]),
                 c["event_type"], c["geography"], c["entities"], c["status"],
                 c["evidence"], c["asset_map"], c["event_key"],
                 c["themes"], c["evidence_polarity"])
        # CONFIDENCE IS BACKFILLED BEFORE THE SHORT-CIRCUIT, and that
        # order is the whole fix. It sat after `continue`, so a row whose
        # CLASSIFICATION was already correct never received one — every
        # row reclassified by v5.57 kept confidence UNKNOWN for ever, and
        # the desk read "event confidence UNKNOWN" on a story three
        # publishers had filed. A backfill that only touches rows it also
        # changes cannot fill a field that was never written.
        #
        # It is never recomputed DOWNWARD: a row corroborated by a second
        # publisher earned CONF_HIGH from an event this pass cannot see,
        # and lowering it would quietly delete evidence.
        if row.confidence in (None, "", CONF_UNKNOWN):
            row.confidence = c["confidence"]
            row.updated_at = now
            filled += 1

        # ── SOURCE TIER BACKFILL (v5.72) ───────────────────────────────
        # Same fault as the confidence backfill above, found by the
        # ingest audit: `source_tier` was written in `store()` and
        # NOWHERE ELSE, so every row that predates v5.67 — 181 of them —
        # reported tier `unknown` for ever, and the audit could not tell
        # "this publisher is not in the registry" from "this row was
        # written before tiers existed". A field only filled where it is
        # also changed is a field that stays empty.
        #
        # Unlike confidence this IS recomputed: a tier is a pure lookup
        # of the publisher, so adding a domain to the registry must reach
        # the rows already stored. It is never written as None: an
        # unlisted publisher stays unlisted, it is not demoted.
        if registry_ok:
            tier = tier_for(row.source or "", row.url or "")
            if tier is not None and row.source_tier != tier:
                row.source_tier = tier
                row.updated_at = now
                tiered += 1

        if before == after:
            continue
        (row.category, row.severity, row.direction, row.affected_symbols,
         row.event_type, row.geography, row.entities, row.status,
         row.evidence, row.asset_map, row.event_key,
         row.themes, row.evidence_polarity) = after
        row.mapping_note = c["note"]
        row.updated_at = now
        changed += 1

    # ── CORROBORATION PASS ─────────────────────────────────────────────
    # `store` can only see the rows that existed when each headline
    # arrived. A backfill sees the whole table at once, so it is the only
    # place that can notice two publishers who reported one event before
    # `event_key` existed. Raises confidence in the EVENT; touches no
    # severity and no direction.
    #
    # TIER 5 IS BARRED HERE TOO. `store()` has refused to let a social
    # post corroborate anything since v5.67; this pass did not, because
    # until the backfill above it could not see a tier at all. Two routes
    # to one confidence value that disagree are one of them being wrong,
    # and the loose one wins whenever a backfill runs.
    groups: dict[str, set] = {}
    evidence_sources: dict[str, set] = {}
    rows = db.query(GeoEvent).filter(GeoEvent.event_key != "").all()
    for row in rows:
        groups.setdefault(row.event_key, set()).add(row.source or "")
        bucket = evidence_sources.setdefault(row.event_key, set())
        if may_carry_evidence(row.source_tier):
            bucket.add(row.source or "")
    for row in rows:
        if (len(evidence_sources.get(row.event_key, ())) > 1
                and may_carry_evidence(row.source_tier)
                and row.confidence == CONF_MEDIUM):
            row.confidence = CONF_HIGH
            row.updated_at = now
            corroborated += 1

    db.commit()
    return {"rule": RULE, "as_of": now, "seen": seen, "changed": changed,
            "confidence_filled": filled, "tiers_filled": tiered,
            "registry": "OK" if registry_ok else registry_fault(),
            "corroborated": corroborated,
            "events": len(groups), "rows_in_multi_source_events":
                sum(1 for r in rows if len(groups.get(r.event_key, ())) > 1)}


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
    stored = dup = skipped = corroborated = 0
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
        # ── CORROBORATION (v5.57) ──────────────────────────────────────
        # Another publisher reporting the SAME event raises confidence in
        # THE EVENT and nothing else. It does not raise severity — five
        # outlets covering one strike is still one strike — and it never
        # creates a direction, because agreement about what happened is
        # not evidence about where a price goes.
        # The key is a GROUP ID, not a fingerprint: the first member of an
        # event names the group and later reports of it ADOPT that key, so
        # display-time grouping is a cheap equality again.
        recent = (db.query(GeoEvent)
                  .filter(GeoEvent.published_at >= pub - timedelta(hours=DEDUP_WINDOW_H))
                  .order_by(GeoEvent.published_at.desc()).limit(300).all())
        sibling = next((r for r in recent if same_event(r.headline, headline)), None)
        key = sibling.event_key if (sibling and sibling.event_key) else c["event_key"]
        conf = c["confidence"]

        # ── SOURCE TIER (v5.67) ────────────────────────────────────────
        # A tier says who wrote it, not whether it is true. What it DOES
        # decide is whether this item may contribute evidence at all:
        # five influencers repeating a claim are one unverified claim,
        # not five sources. Tier 5 is capped at LOW confidence and is
        # barred from corroboration below.
        from app.services.crypto_sources import (SENTIMENT_ONLY_NOTE,
                                                 is_sentiment_only,
                                                 may_carry_evidence, tier_for)

        tier = tier_for(str(item.get("source") or ""), url)
        if not may_carry_evidence(tier):
            conf = CONF_LOW
        if (sibling is not None
                and (sibling.source or "") != str(item.get("source") or "")
                and may_carry_evidence(tier)
                and may_carry_evidence(getattr(sibling, "source_tier", None))):
            conf = CONF_HIGH if conf == CONF_MEDIUM else conf
            corroborated += 1
            # The earlier row learns it too: confidence is a property of
            # the event, so the first report of a corroborated event is
            # not less certain than the second.
            if sibling.confidence == CONF_MEDIUM:
                sibling.confidence = CONF_HIGH
                sibling.updated_at = now

        db.add(GeoEvent(
            headline=headline[:300], source=str(item.get("source") or "unknown")[:64],
            url=url[:500], published_at=pub, fetched_at=now,
            category=c["category"], severity=c["severity"],
            direction=c["direction"],
            affected_symbols=c["symbols"], mapping_note=c["note"],
            event_type=c["event_type"], geography=c["geography"],
            entities=c["entities"], status=c["status"], confidence=conf,
            asset_map=c["asset_map"],
            event_key=key, updated_at=now,
            themes=c["themes"], evidence_polarity=c["evidence_polarity"],
            source_tier=tier,
            # The sentiment-only caveat is written INTO the evidence
            # string, so it travels with the row rather than depending on
            # every reader remembering to check the tier.
            evidence=((c["evidence"] + " · " + SENTIMENT_ONLY_NOTE)[:500]
                      if is_sentiment_only(tier) else c["evidence"])))
        # FLUSH, because the session is autoflush=False. Without it the
        # rows added earlier in THIS batch are invisible to the sibling
        # query above, so three publishers arriving in one fetch — the
        # normal case — dedup against nothing and produce three events.
        db.flush()
        stored += 1
    db.commit()
    return {"stored": stored, "duplicate": dup, "skipped": skipped,
            "corroborated": corroborated}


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
