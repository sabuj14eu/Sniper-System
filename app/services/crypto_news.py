"""₿ CRYPTO NEWS INTELLIGENCE — the tables, and nothing else (v5.67).

BTC, ETH, LINK and LTC understood independently, plus eight themes
that cut across them. **This file is DATA and pure helpers.** It classifies
nothing on its own: `geo_news.classify` is still the one classifier, and
it consults these tables. Two classifiers would be two answers for one
headline, which is the failure `news_facts` was built to end.

THE THREE FIELDS, AND WHY THEY ARE THREE

    evidence_polarity  POSITIVE/NEGATIVE/MIXED/NEUTRAL/UNKNOWN
                       Is the event FAVOURABLE to the asset's fundamental
                       case, as its category asserts? "An ETF inflow is
                       positive evidence for BTC" is a defensible claim
                       about the EVENT.
    implication        What a stated convention would imply. Labelled,
                       inert, never the direction. (geo_news)
    direction          Which way the instrument moves. UNKNOWN until
                       VALIDATED_DIRECTIONS says otherwise. (news_facts)

POSITIVE is a direction wearing different clothes unless the three are
kept apart, and a reader who sees POSITIVE beside BTC will read
"bullish". So the word **evidence** is load-bearing wherever polarity is
rendered, and it may not be dropped in the UI.

LINK IS SEPARATED BY CONSTRUCTION, NOT BY TUNING. It is a member of no
broad crypto category. A BTC-ETF headline reaches it, if at all, only as
CONTEXT through a theme — never DIRECT. If LINK were added to a generic
CRYPTO category it would inherit every Bitcoin headline on the wire, and
no amount of later weighting would undo that.

A TIER SAYS WHO WROTE IT, NOT WHETHER IT IS TRUE. Tier 1 buys ordering
and provenance; it buys no shortcut past validation. Tier 5 (social) is
collected and displayed as SENTIMENT ONLY: it cannot raise confidence in
an event and cannot corroborate one, because five influencers are not
five publishers.

NOT A TRADING PATH. Nothing here places, modifies, cancels or routes
anything, and no engine reads it.
"""
from __future__ import annotations

import re

# ── SOURCE TIERS LIVE IN DATA ──────────────────────────────────────────
# `config/crypto_sources.yaml`, loaded by `crypto_sources.py`, which
# names no domain. They were a Python dict here for one draft; the rule
# is that adding a publisher is an edit to a data file and a test.
from app.services.crypto_sources import (                     # noqa: E402
    SENTIMENT_ONLY_NOTE, is_sentiment_only, label_for, may_carry_evidence,
    tier_for as source_tier)

# ── POLARITY ───────────────────────────────────────────────────────────
POSITIVE, NEGATIVE, MIXED, NEUTRAL, POLARITY_UNKNOWN = (
    "POSITIVE", "NEGATIVE", "MIXED", "NEUTRAL", "UNKNOWN")
POLARITIES = (POSITIVE, NEGATIVE, MIXED, NEUTRAL, POLARITY_UNKNOWN)

# Words that flip a category's asserted polarity. An ETF story is not
# positive because it is about ETFs — it is positive if flows came IN.
INFLOW_WORDS = [r"\binflow", r"\bnet buy", r"\baccumulat", r"\badd(s|ed|ing)? to\b",
                r"\bbuys?\b", r"\bpurchas", r"\brecord (inflow|demand)",
                r"\bapprov(e|ed|al)\b", r"\bgreen ?light", r"\blaunch",
                r"\bpartner", r"\bintegrat", r"\badopt", r"\bupgrade",
                r"\bexpand", r"\blists?\b", r"\blisting\b",
                r"\bgoes? live\b", r"\bwent live\b", r"\bmainnet\b",
                r"\ballow(s|ed|ing)?\b", r"\bexempt", r"\bpermit(s|ted)?\b",
                r"\bclears?\b", r"\bpaves? the way\b",
                r"\brolls? out\b", r"\bsigns?\b", r"\bselect(s|ed)?\b"]
OUTFLOW_WORDS = [r"\boutflow", r"\bnet sell", r"\bredemption", r"\bsold\b",
                 r"\bsell(s|ing)?\b", r"\bdump", r"\bexploit", r"\bhack",
                 r"\bstolen\b", r"\bdrain", r"\bdepeg", r"\bhalt(s|ed)?\b",
                 r"\bban(s|ned)?\b", r"\bsue(s|d)?\b", r"\blawsuit",
                 r"\bcharges?\b", r"\bfraud", r"\bdelist", r"\boutage",
                 r"\bvulnerab", r"\bbreach", r"\bcrackdown", r"\breject(s|ed)?\b"]

# ── THE EIGHT THEMES ───────────────────────────────────────────────────
# A SECOND DIMENSION. An event has one `event_type` and may carry several
# themes. GEOPOLITICS and MACRO map onto categories `geo_news` already
# owns rather than becoming rivals to them.
REGULATION, TOKENIZATION_RWA = "REGULATION", "TOKENIZATION_RWA"
ETF_INSTITUTIONAL = "ETF_INSTITUTIONAL"
STABLECOINS, MACRO_THEME = "STABLECOINS", "MACRO"
SECURITY_RISK, ONCHAIN, GEOPOLITICS_THEME = "SECURITY_RISK", "ONCHAIN", "GEOPOLITICS"

THEMES: dict[str, list[str]] = {
    REGULATION: [r"\bsec\b", r"\bcftc\b", r"\bcongress\b", r"\bsenate\b",
                 r"\bregulat", r"\blegislat", r"\bbill\b", r"\blawsuit",
                 r"\benforcement\b", r"\bmarket structure\b", r"\bmica\b"],
    TOKENIZATION_RWA: [r"\btokeniz", r"\breal[- ]world asset", r"\brwa\b",
                       r"\btokenized (stock|equit|bond|fund|treasur)",
                       r"\bon[- ]chain settlement\b", r"\bdigital securit"],
    ETF_INSTITUTIONAL: [r"\betf\b", r"\bspot (bitcoin|ether|btc|eth)\b",
                r"\binflow", r"\boutflow", r"\bissuer\b", r"\bcreations?\b",
                r"\bredemption", r"\baum\b"],
    STABLECOINS: [r"\bstablecoin", r"\busdt\b", r"\busdc\b", r"\btether\b",
                  r"\bcircle\b", r"\bdepeg", r"\bgenius act\b"],
    MACRO_THEME: [r"\bfederal reserve\b", r"\bfomc\b", r"\brate (cut|hike|decision)",
                  r"\byields?\b", r"\binflation\b", r"\bcpi\b", r"\bliquidity\b",
                  r"\bdollar index\b", r"\btreasur(y|ies)\b"],
    SECURITY_RISK: [r"\bhack(ed|s)?\b", r"\bexploit", r"\bbreach", r"\bdrain",
                    r"\bbridge (hack|exploit|failure)", r"\bvulnerab",
                    r"\brug ?pull", r"\bstolen\b", r"\bphish"],
    ONCHAIN: [r"\bon[- ]chain\b", r"\bwhale", r"\bexchange (balance|reserve|outflow)",
              r"\bhash ?rate\b", r"\bmempool\b", r"\bactive addresses\b",
              r"\blarge transfer", r"\bvalidator", r"\bstaking\b"],
    GEOPOLITICS_THEME: [r"\bwar\b", r"\bsanction", r"\bcapital controls\b",
                        r"\bconflict\b", r"\bembargo\b"],
}

# Themes whose meaning `geo_news` already owns. Recorded so the mapping
# is a fact in a table rather than a thing somebody remembers.
THEMES_OWNED_BY_GEO_NEWS = {GEOPOLITICS_THEME: "CONFLICT", MACRO_THEME: "MONETARY"}

# ── PER-ASSET CATEGORIES ───────────────────────────────────────────────
# (name, base_severity, symbols, patterns, asserted_polarity)
#
# `asserted_polarity` is what the CATEGORY claims when nothing flips it:
# an ETF story is about flows, so its polarity is decided by the flow
# words; a security incident is negative by its nature.
#
# LINK'S CATEGORIES LIST ONLY LINK. That is the separation, and it is
# structural: no BTC headline can reach LINK through them.
# (name, base_severity, DIRECT symbols, CONTEXT symbols, patterns,
#  asserted_polarity)
#
# DIRECT AND CONTEXT ARE SEPARATE COLUMNS, and that separation is what
# makes the SEC tokenisation example come out right. An asset in its OWN
# category is DIRECT by construction — LINK_CCIP is about LINK — while
# the same event may touch others only as background. The first draft
# had one symbol list and every crypto asset landed CONTEXT, including
# the one the category was named after.
#
# `asserted_polarity` is what the CATEGORY claims when nothing in the
# headline flips it: an ETF story is about flows, so its polarity is
# decided by the flow words; a security incident is negative by nature.
#
# LINK'S CATEGORIES LIST ONLY LINK. That is the separation, and it is
# structural: no BTC headline can reach LINK through them.
CRYPTO_CATEGORIES: list[tuple[str, str, list[str], list[str], list[str], str]] = [
    ("BTC_ETF", "HIGH", ["BTC"], [], [
        r"\b(bitcoin|btc) etfs?\b", r"\bspot bitcoin\b", r"\bibit\b",
        r"\bgbtc\b", r"\bfbtc\b", r"\bbitcoin (fund|trust)\b"], POLARITY_UNKNOWN),
    ("BTC_TREASURY", "MEDIUM", ["BTC"], [], [
        r"\b(corporate|company|treasury) (bitcoin|btc)\b",
        r"\bmicrostrategy\b", r"\bstrategy inc\b",
        r"\bbitcoin (reserve|holdings|purchase)\b",
        r"\bstrategic bitcoin reserve\b",
        r"\badds? [\d,]+ (btc|bitcoin)\b"], POLARITY_UNKNOWN),
    ("BTC_NETWORK", "MEDIUM", ["BTC"], [], [
        # Qualified to Bitcoin: a bare `halving` claimed the Litecoin
        # halving, because this category is earlier in the list and
        # `classify` returns on the first match.
        r"\bbitcoin halving\b", r"\bbitcoin hash ?rate\b",
        r"\bbitcoin (core|network|node|mining)\b", r"\bordinals?\b",
        r"\blightning network\b",
        r"\b(halving|hash ?rate|miners?|mempool|mining difficulty)\b(?=.*(bitcoin|btc))",
        r"\b(bitcoin|btc)\b(?=.*(halving|hash ?rate|miners?|mempool))"],
     POLARITY_UNKNOWN),
    ("BTC_CUSTODY", "MEDIUM", ["BTC"], [], [
        r"\bbitcoin custod", r"\b(btc|bitcoin) (withdrawal|deposit)s? (halt|suspend|resum)"],
     POLARITY_UNKNOWN),

    ("ETH_ETF", "HIGH", ["ETH"], [], [
        r"\b(ethereum|ether|eth) etfs?\b", r"\bspot eth(er)?\b",
        r"\betha\b", r"\bethereum (fund|trust)\b"], POLARITY_UNKNOWN),
    ("ETH_PROTOCOL", "MEDIUM", ["ETH"], [], [
        r"\bpectra\b", r"\bdencun\b", r"\bfusaka\b",
        r"\bethereum (upgrade|hard fork)\b", r"\beip[- ]?\d+",
        r"\bproto[- ]?danksharding\b", r"\bblob (fee|space)\b"], POLARITY_UNKNOWN),
    ("ETH_STAKING", "MEDIUM", ["ETH"], [], [
        r"\bvalidators?\b", r"\bstaking (yield|queue|withdraw|ratio)\b",
        r"\bliquid staking\b", r"\brestaking\b", r"\beigenlayer\b",
        r"\bexit queue\b"], POLARITY_UNKNOWN),
    ("ETH_L2_DEFI", "MEDIUM", ["ETH"], [], [
        r"\blayer ?2\b", r"\brollups?\b", r"\barbitrum\b",
        r"\boptimism\b", r"\bbase (network|chain)\b", r"\bdefi\b",
        r"\btotal value locked\b", r"\btvl\b"], POLARITY_UNKNOWN),

    # ── LINK: ITS OWN CATEGORIES, DIRECT ONLY TO LINK ──────────────────
    # ORDER IS PRECEDENCE. `classify` returns on the first category that
    # matches, and LINK_ORACLE_ADOPTION carries a bare `\bchainlink\b`
    # that claims every Chainlink headline. The specific categories must
    # be tried first or it swallows them — "Chainlink staking economics
    # updated" came back LINK_ORACLE_ADOPTION until this reorder.
    ("LINK_CCIP", "HIGH", ["LINK"], [], [
        r"\bccip\b", r"\bcross[- ]chain interoperability\b",
        r"\bchainlink cross[- ]chain\b"], POLARITY_UNKNOWN),
    ("LINK_INSTITUTIONAL", "HIGH", ["LINK"], [], [
        r"\b(swift|dtcc|euroclear)\b(?=.*(chainlink|oracle))",
        r"\bchainlink\b(?=.*(swift|dtcc|euroclear|bank|fund|institution))"],
     POLARITY_UNKNOWN),
    ("LINK_ECONOMICS", "MEDIUM", ["LINK"], [], [
        r"\blink staking\b", r"\bchainlink (staking|economics|reserve)\b",
        r"\bchainlink build\b", r"\bpayment abstraction\b"], POLARITY_UNKNOWN),

    ("LINK_ORACLE_ADOPTION", "HIGH", ["LINK"], [], [
        r"\bchainlink\b", r"\boracle (network|provider|adoption|infrastructure)\b",
        r"\bprice feeds?\b", r"\bproof of reserve\b",
        r"\bdata (feeds?|streams)\b"], POLARITY_UNKNOWN),
    # ── LTC: its own categories. Unlike LINK it IS a member of the broad
    # ones below — a crypto-regulation bill or an exchange hack reaches
    # Litecoin the way it reaches Bitcoin. What it must NOT inherit is
    # BTC-specific news: BTC_ETF and BTC_TREASURY list only BTC.
    ("LTC_NETWORK", "MEDIUM", ["LTC"], [], [
        r"\blitecoin (core|network|node)\b", r"\bmweb\b",
        r"\bmimblewimble\b", r"\blitecoin halving\b",
        r"\blitecoin hash ?rate\b",
        r"\b(halving|hash ?rate)\b(?=.*(litecoin|ltc))"], POLARITY_UNKNOWN),
    ("LTC_PAYMENTS", "MEDIUM", ["LTC"], [], [
        r"\blitecoin\b(?=.*(payment|merchant|checkout|remittance|spend))",
        r"\b(payments?|merchants?)\b(?=.*litecoin)"], POLARITY_UNKNOWN),
    ("LTC_ETF", "HIGH", ["LTC"], [], [
        r"\b(litecoin|ltc) etfs?\b", r"\bspot litecoin\b",
        r"\blitecoin (fund|trust)\b"], POLARITY_UNKNOWN),
    ("LTC_LISTING", "MEDIUM", ["LTC"], [], [
        r"\blitecoin\b(?=.*(list|delist|custody|support))",
        r"\bltc\b(?=.*(list|delist|custody))"], POLARITY_UNKNOWN),

    # ── TOKENIZATION: the SEC example's shape, encoded ─────────────────
    # US equities are the SUBJECT of a tokenised-equity ruling, so they
    # are DIRECT. BTC gets the regulatory tone and no named mechanism,
    # so it is CONTEXT. ETH and LINK arrive as INDIRECT through
    # INDIRECT_LINKS, each carrying its mechanism.
    ("CRYPTO_TOKENIZATION", "HIGH", ["US100", "US30"], ["BTC"], [
        r"\btokeniz", r"\breal[- ]world assets?\b", r"\brwa\b",
        r"\btokenized (stock|equit|bond|fund|treasur|securit)",
        r"\bon[- ]chain settlement\b", r"\bdigital securit"], POLARITY_UNKNOWN),

    # ── ALL_CRYPTO: broad themes. LINK IS NOT IN THESE SYMBOL LISTS. ───
    ("CRYPTO_REGULATION", "HIGH", ["BTC", "ETH", "LTC"], [], [
        r"\bcrypto (regulat|bill|legislation|framework|rules?)\b",
        r"\bdigital assets?\b(?=.*(bill|framework|regulat|rule|exempt))",
        r"\bmarket structure bill\b", r"\bclarity act\b", r"\bmica\b",
        r"\b(sec|cftc)\b(?=.*(crypto|bitcoin|ethereum|digital asset|token))"],
     POLARITY_UNKNOWN),
    ("CRYPTO_STABLECOIN", "MEDIUM", [], ["BTC", "ETH", "LTC"], [
        r"\bstablecoins?\b", r"\busdt\b", r"\busdc\b", r"\btether\b",
        r"\bgenius act\b", r"\bdepeg"], POLARITY_UNKNOWN),
    # AN INCIDENT ELSEWHERE IS CONTEXT, NOT DIRECT. A bridge exploit on
    # one protocol does not directly concern Bitcoin, and filing it
    # DIRECT would make every hack on the wire read as Bitcoin news.
    # CRYPTO_REGULATION stays DIRECT: a market-structure bill concerns
    # these assets by law.
    ("CRYPTO_SECURITY", "HIGH", [], ["BTC", "ETH", "LTC"], [
        r"\bexchange hack\b", r"\bprotocol exploit\b",
        r"\bbridge (hack|exploit|failure)\b",
        r"\bsmart contract (bug|vulnerab|exploit)\b", r"\bfunds drained\b",
        r"\bcrypto (hack|theft)\b"], NEGATIVE),
    ("CRYPTO_EXCHANGE", "MEDIUM", [], ["BTC", "ETH", "LTC"], [
        r"\b(binance|coinbase|kraken|okx|bybit)\b",
        r"\bexchange (halt|outage|delist)\b",
        r"\bwithdrawals? (halted|suspended|resumed)\b"], POLARITY_UNKNOWN),
]

# Which symbols a crypto category treats as DIRECT. Consulted by
# `geo_news.map_assets`, which otherwise only knows the geopolitical
# DIRECT_RELEVANCE patterns and would file every crypto asset as CONTEXT
# — including the one its category is named after.
CRYPTO_DIRECT: dict[str, list[str]] = {
    name: list(direct) for name, _s, direct, _c, _p, _pol in CRYPTO_CATEGORIES}
CRYPTO_DIRECT_REASON = ("the event is about this asset — it is the subject "
                        "of the category this headline matched")

# Every symbol these categories can reach. LINK's absence from the broad
# ones is the separation; a test asserts it rather than trusting it.
CRYPTO_SYMBOLS = ("BTC", "ETH", "LINK", "LTC")

# ── INDIRECT RELEVANCE ─────────────────────────────────────────────────
# The third class. DIRECT means the event physically involves this
# market; INDIRECT means a NAMED MECHANISM connects them; CONTEXT is a
# conventional or sentiment link.
#
# **An INDIRECT entry without a mechanism string is a polite CONTEXT**,
# and the distinction dies the first time one ships empty. A test
# enforces the string.
INDIRECT = "INDIRECT"
INDIRECT_LINKS: list[tuple[str, list[str], list[str], str]] = [
    # (theme, patterns, symbols, mechanism)
    (TOKENIZATION_RWA, THEMES[TOKENIZATION_RWA], ["ETH"],
     "public-blockchain settlement is the named venue for tokenized "
     "assets, and ETH is the dominant such venue"),
    (TOKENIZATION_RWA, THEMES[TOKENIZATION_RWA], ["LINK"],
     "tokenized securities require price and proof-of-reserve oracles; "
     "LINK is oracle infrastructure"),
    (STABLECOINS, THEMES[STABLECOINS], ["ETH"],
     "the largest stablecoin float settles on Ethereum, so its supply "
     "and regulation bear on Ethereum activity"),
    # An ETF INDIRECT link was here and was removed: it handed every
    # Bitcoin-ETF headline an ETH entry reading "ETF creations are a
    # named channel for spot demand", which is true of ETH's own ETF and
    # says nothing about ETH when the flows are Bitcoin's. A mechanism
    # that applies to a different asset is not a mechanism.
]


def _hit(text: str, patterns: list[str]) -> list[str]:
    low = (text or "").lower()
    return [m.group(0) for p in patterns for m in [re.search(p, low)] if m]


def themes_for(headline: str) -> list[str]:
    """Which of the eight themes this headline carries. May be several."""
    return sorted(name for name, pats in THEMES.items() if _hit(headline, pats))


def polarity(headline: str, asserted: str) -> tuple[str, str]:
    """(polarity, why) — favourable to the asset's case, or not.

    NOT A MARKET DIRECTION. An ETF story is not positive because it is
    about ETFs; it is positive if flows came IN. A category that asserts
    its own polarity (a hack is negative by nature) keeps it unless the
    words say otherwise.
    """
    up, down = _hit(headline, INFLOW_WORDS), _hit(headline, OUTFLOW_WORDS)
    if up and down:
        return MIXED, (f"both favourable ({', '.join(sorted(set(up))[:2])}) and "
                       f"unfavourable ({', '.join(sorted(set(down))[:2])}) "
                       f"wording — MIXED, not averaged into one side")
    if down:
        return NEGATIVE, f"unfavourable wording: {', '.join(sorted(set(down))[:3])}"
    if up:
        return POSITIVE, f"favourable wording: {', '.join(sorted(set(up))[:3])}"
    if asserted in (POSITIVE, NEGATIVE, MIXED, NEUTRAL):
        return asserted, "the event category asserts this polarity by its nature"
    return POLARITY_UNKNOWN, ("no wording in this headline says whether the "
                              "event is favourable or unfavourable — UNKNOWN, "
                              "never NEUTRAL, which would be a reading")


def polarity_for_asset(relevance: str, event_polarity: str) -> tuple[str, str]:
    """Per-asset polarity. **CONTEXT GETS UNKNOWN.**

    The spec's own worked example demands this: one SEC tokenisation
    ruling is POSITIVE evidence for ETH and LINK and UNKNOWN for BTC.
    The rule that produces it is not a preference — **if we cannot name
    why an asset is relevant, we cannot say the event is favourable to
    it.** DIRECT and INDIRECT both carry a reason (a subject, or a
    mechanism); CONTEXT asserts only a mood, and a mood has no sign.

    UNKNOWN, never NEUTRAL: NEUTRAL would say the evidence was assessed
    for this asset and found to have no bearing.
    """
    if relevance in ("DIRECT", INDIRECT):
        return event_polarity, ""
    return POLARITY_UNKNOWN, (
        "this asset is CONTEXT for the event — no subject and no named "
        "mechanism connects them, so the event's polarity is not carried "
        "over. UNKNOWN, not NEUTRAL")


def indirect_for(headline: str, already: set[str]) -> list[dict]:
    """Assets a NAMED MECHANISM connects to this event, with the mechanism.

    `already` should contain only the DIRECT symbols. INDIRECT OUTRANKS
    CONTEXT — it names a causal path where CONTEXT only asserts a mood —
    so an asset filed CONTEXT by its category is upgraded here, while
    one that is DIRECT keeps the stronger relevance.
    """
    out: dict[str, dict] = {}
    for _theme, patterns, symbols, mechanism in INDIRECT_LINKS:
        if not _hit(headline, patterns):
            continue
        for sym in symbols:
            if sym in already or sym in out:
                continue
            out[sym] = {"symbol": sym, "relevance": INDIRECT,
                        "reason": mechanism, "mechanism": mechanism,
                        "matched": []}
    return sorted(out.values(), key=lambda e: e["symbol"])
