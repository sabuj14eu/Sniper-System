# Crypto News Intelligence — design brief for implementation

**Status:** DESIGN ONLY. Nothing here is built. Written 2026-09-21 from
Shyam's spec, to be implemented after the architecture review.

**The instruction that shapes everything below:** *"This should integrate
with the existing SignalMesh News Facts architecture rather than creating
a second disconnected news system."* Most of what the spec asks for
already exists in some form. The job is mostly **extension and naming**,
not construction — and the places where it is genuinely new are named in
§3 so they do not get lost among the parts that are not.

---

## 1. The one decision that must be made before any code

The spec asks for a per-item field:

    direction: POSITIVE / NEGATIVE / MIXED / NEUTRAL

and for the bot to say `BTC: POSITIVE regulatory evidence`.

**`POSITIVE` is a direction wearing different clothes.** A reader who
sees POSITIVE beside BTC reads "bullish". The whole of v5.57–v5.60 exists
because `"attacked" → CONFLICT/HIGH → BTC BEARISH` was four claims in a
chain where only the first had evidence. Reintroducing a polarity field
without the same discipline would undo that in one release.

**But the spec also says, in the same breath,** *"news must NOT become a
trading signal by itself"* and *"NEWS = EVIDENCE / CONTEXT, not NEWS →
BUY/SELL"*. So the intent is already right; what is needed is the field
layout that makes the intent structural rather than a matter of care.

### The resolution: it maps onto the split that already exists

`news_facts` already carries two fields that answer two questions:

| field | today | meaning |
|---|---|---|
| `for_symbol.direction` | always `UNKNOWN` | which way the instrument moves. Set **only** by `VALIDATED_DIRECTIONS`, which is empty. |
| `for_symbol.implication` | `BULLISH`/`BEARISH`/… | what a **stated convention** would imply. Labelled, inert, never the direction. |

The spec's `POSITIVE / NEGATIVE / MIXED / NEUTRAL` is a **third** thing,
and it deserves its own name because it answers a third question:

    evidence_polarity   Is this event FAVOURABLE to the asset's
                        fundamental case, as the event category asserts?

`An ETF inflow is POSITIVE evidence for BTC` is a defensible statement
about the *event*. `Therefore BTC goes up` is not, and is not made.

**So three fields, three questions, never collapsed:**

    evidence_polarity : POSITIVE | NEGATIVE | MIXED | NEUTRAL | UNKNOWN
                        ← the new field. About the EVENT's bearing on the
                          asset's fundamental case. Rendered with its
                          category so it is never bare.
    implication       : what the stated convention would imply (existing)
    direction         : UNKNOWN until VALIDATED_DIRECTIONS says otherwise
                        (existing, gated, Evidence Law)

The desk line the spec asks for —

    BTC: POSITIVE regulatory evidence

— is then literally `evidence_polarity` + `category`, and is correct,
because it says *evidence*, names the domain, and claims nothing about
price. **The word "evidence" in that sentence is load-bearing and must
never be dropped in the UI.**

> **Open question for the review.** Is `evidence_polarity` itself
> keyword-derived? If so it is an inference and must say so, the same way
> the geopolitical classifier does. Recommended: yes, keyword-derived
> from a disclosed per-category table, labelled INFERENCE, and its
> confidence is about *the event*, never about a price.

---

## 2. What already exists and must be reused, not rebuilt

| the spec asks for | already built | where |
|---|---|---|
| timestamp · source · headline · URL · event ID | `GeoEvent` + `event_key` | `models/trading.py`, v5.57 |
| duplicate / event ID across publishers | stem-overlap dedup, Jaccard ≥ 0.5, actor-order veto | `geo_news.same_event`, v5.57 |
| confidence | `event_confidence` (in the EVENT, not a price) + corroboration | `news_facts`, v5.58 |
| freshness, STALE visibly marked | CURRENT / RECENT / STALE / HISTORICAL from **publication** | `news_facts.freshness`, v5.57 |
| expected horizon (minutes…structural) | **five horizon-relative states**, judged against the item's own horizon | `external.py`, v5.63 |
| affected assets + cross-asset relevance | `asset_map` with DIRECT / CONTEXT **and a per-entry reason** | `geo_news.map_assets`, v5.57 |
| evidence vs interpretation | DIRECT (the event physically involves this market) vs CONTEXT (a stated convention) | same |
| "No news = NO COVERAGE, not neutral" | three states: `COVERED` / `NONE` / `NOT_COVERED` | `news_facts.summary`, v5.58 |
| news must not become a signal | `VALIDATED_DIRECTIONS = {}`, Evidence Law at n≥20 | `news_facts`, `bias_card`, v5.60 |
| compact desk section + full evidence page | `📰 NEWS CONTEXT` (counts, no headline text) + `/news` | v5.58 |

**The horizon table in `external.py` is the piece most likely to be
rebuilt by accident.** It already encodes exactly the idea the spec
wants — *a two-day-old intraday item is STALE FOR INTRADAY, a two-day-old
structural item is STRUCTURAL* — with the horizons as a data table. Crypto
news should extend `HORIZONS`, not start a second freshness model.

---

## 3. What is genuinely missing

### 3.1 LINK does not exist in this system — verified, 2026-09-21

    LINK in DEFAULT_SYMBOLS : False
    geo_news.covers("LINK") : False
    NO_CONVENTION_REASON    : absent

**No headline can reach LINK, and nothing says so.** This is the ETH bug
(v5.54) and the DXY bug (v5.55) for a third time: an asset the feed is
structurally blind to, which therefore looks calm forever. It is also the
cheapest item on this list — `DEFAULT_SYMBOLS`, a category membership and
a `RISK_OFF_BIAS` entry mirroring ETH — and it should land **before** any
crypto classifier, because otherwise the classifier will be tested
against an asset that cannot receive its output.

The spec is right that LINK **must not simply inherit generic crypto
news**. That is a separate requirement, handled in §3.3.

### 3.2 There is no source-tier model in this repository

`geo_news` has a publisher list (`DEFAULT_FEEDS`) and no notion of source
quality. The spec requires tiers, and requires that social posts be
collected as **UNVERIFIED / SENTIMENT ONLY**.

AI Helper already solved this shape in `config/trusted_sources.yaml` —
**tiers as DATA, with a test asserting the loader names no domain**.
Copy the pattern, not the file:

    tier 1  SEC · CFTC · Federal Reserve · Treasury · official filings
    tier 2  protocol-official (Bitcoin Core, Ethereum Foundation,
            Chainlink Labs) · ETF issuer data · verified on-chain
    tier 3  major financial press · established crypto-native press
    tier 4  aggregators, general web
    tier 5  SOCIAL — collected, never a fact

**Rules the tier must enforce, not merely describe:**
- A tier-5 item **cannot raise `event_confidence`** and **cannot count
  toward corroboration**. Five influencers are not five publishers.
- A tier-5 item carries `evidence_polarity: UNKNOWN` and is labelled
  `SENTIMENT ONLY`. It may be displayed; it may not be evidence.
- A tier says **who wrote it, not whether it is true** (AI Helper's law).
  Tier 1 buys ordering and provenance, never a shortcut past validation.

### 3.3 Per-asset category tables, and LINK's separation

`CATEGORIES` today is geopolitical. Crypto needs its own table with the
same shape — name, base severity, symbols, patterns — and the spec's
per-asset lists become its rows.

**LINK's requirement is structural, not a matter of tuning.** If LINK is
added to a generic `CRYPTO` category it will inherit every BTC ETF
headline. The design that prevents it:

- LINK is **not** a member of broad crypto categories.
- LINK has its own categories: `ORACLE_ADOPTION`, `CCIP`, `RWA_TOKENIZATION`,
  `INSTITUTIONAL_INTEGRATION`, `LINK_ECONOMICS`.
- LINK reaches broad crypto news **only through `ALL_CRYPTO` themes**
  (§3.4) and **only as CONTEXT**, never DIRECT.
- A test asserts: a BTC-ETF headline maps to LINK either not at all or as
  CONTEXT with a reason — never DIRECT.

### 3.4 The thematic layer

Eight themes that cut across assets. This is a **second dimension**, not
a second category list: an event has one `event_type` and may carry
several `themes`.

    REGULATION · TOKENIZATION_RWA · ETF_FLOWS · STABLECOINS ·
    MACRO · RISK_SECURITY · ONCHAIN · GEOPOLITICS

`GEOPOLITICS` and `MACRO` **already exist** as `geo_news` categories.
They must map onto the existing ones rather than becoming rivals — two
classifiers disagreeing about one headline is the failure `news_facts`
was built to end.

`ONCHAIN` carries the spec's sharpest requirement: *distinguish VERIFIED
DATA from commentary*. That is already the DIRECT/CONTEXT split —
a measured figure from a verified on-chain source is DIRECT; somebody's
reading of it is CONTEXT — and the two must be stored apart, not merged
into one sentence where the interpretation inherits the figure's
citation.

### 3.5 A third relevance class

Today: `DIRECT` | `CONTEXT`. The spec's worked example needs three.
Recommended:

    DIRECT    the event physically involves this market
    INDIRECT  a named mechanism connects them, stated per entry
    CONTEXT   a conventional or sentiment link

`INDIRECT` must carry a **mechanism string**, not just a label —
otherwise it becomes a polite CONTEXT and the distinction dies.

---

## 4. The cross-asset example, in real fields

> *SEC allows qualifying tokenized-stock trading on public blockchains.*

    event_type        : REGULATION
    themes            : [REGULATION, TOKENIZATION_RWA]
    source_tier       : 1  (SEC, primary)
    event_confidence  : HIGH   ← that the EVENT happened. Not a price.
    horizon           : STRUCTURAL   ← not an intraday signal
    asset_map:
      US100  DIRECT    "US equity market infrastructure is the subject
                        of the ruling"
      ETH    INDIRECT  "public-blockchain settlement is the named venue;
                        ETH is the dominant such venue"
      LINK   INDIRECT  "tokenized securities require price and proof-of-
                        reserve oracles; LINK is oracle infrastructure"
      BTC    CONTEXT   "broad crypto-regulatory tone; no mechanism named
                        in this event connects it to BTC"
    evidence_polarity : POSITIVE for ETH, LINK  (the category asserts
                        infrastructure adoption is favourable)
    direction         : UNKNOWN for every one of them
    implication       : shown, labelled, inert

**Read the last two lines together.** The system says the evidence is
favourable and simultaneously that it does not know where price goes.
That pair is not a contradiction — it is the entire point, and the UI has
to make it legible rather than resolve it.

---

## 5. Trade Desk display

The spec's block fits the existing compact-summary contract (v5.58): the
desk gets **counts and states, no headline text**, and links to `/news`.

    CRYPTO NEWS CONTEXT
    BTC   🟢 POSITIVE evidence · ETF flows · 34m · intraday
    ETH   🟡 MIXED evidence · ETF flows · 2h · intraday
    LINK  ⚪ NO COVERAGE — no report maps to LINK
    Macro USD/rates HEADWIND  (context, not this asset's direction)

    Market direction: UNKNOWN for all three — no validated evidence.

- The colour encodes **evidence polarity**, never direction. A red dot
  must not be reachable by a reader as "sell".
- `⚪ NO COVERAGE` and *"no material news"* are **different facts** and
  must not share a glyph: `NOT_COVERED` (nothing can reach this asset)
  vs `NONE` (the feed looked and had nothing).
- `STALE` is shown on the item, from its **own horizon**.
- No headline text on the desk — one classifier, one answer.

---

## 6. Suggested phases

1. **LINK exists.** Symbol universe, coverage, convention. No classifier
   yet. Ships the *"NO COVERAGE"* state honestly. (small)
2. **Source tiers as data.** YAML + loader that names no domain, tier-5
   barred from confidence and corroboration. (small)
3. **Crypto categories + themes**, extending the existing tables.
   LINK separated by construction.
4. **`evidence_polarity`** with its per-category table, three fields kept
   apart, `direction` still gated.
5. **INDIRECT relevance** with mandatory mechanism strings.
6. **Desk block + `/news` filters.** Display only.

Phases 1–2 are worth doing whatever the review decides about 3–6: they
are gaps in what exists, not new features.

---

## 7. Tests the implementation must carry

1. An ETF-inflow headline → `evidence_polarity POSITIVE`, `direction UNKNOWN`.
2. No keyword path produces a non-UNKNOWN `direction`, for any crypto asset.
3. A BTC-ETF headline does **not** map DIRECT to LINK.
4. A CCIP/oracle headline maps DIRECT to LINK and CONTEXT-or-absent to BTC.
5. A tier-5 (social) item cannot raise `event_confidence`.
6. Five social posts on one event do not corroborate it.
7. A tier-1 item is still `direction UNKNOWN` — a tier buys no shortcut.
8. `NOT_COVERED` and `NONE` never render the same.
9. A stale item is marked stale against **its own horizon**.
10. On-chain figure = DIRECT; commentary on it = CONTEXT; never merged.
11. The SEC example produces exactly the asset map in §4.
12. Every `INDIRECT` entry has a non-empty mechanism string.
13. No crypto news path creates an Entry/SL/TP, reaches planner, council,
    risk or MT5 (asserted on the import graph, never on file text).
14. `VALIDATED_DIRECTIONS` is still `{}`.
15. Themes map onto existing `geo_news` categories for GEOPOLITICS and
    MACRO rather than duplicating them.

---

## 8. The trap this repository keeps falling into

Four times in one week a **column default was a value the domain also
uses**: `direction`→UNCLEAR, `event_type`→OTHER, `evidence`→UNVALIDATED,
and a template's `o.get('evidence', 'UNVALIDATED')`. Each read as an
answer when it meant silence.

`evidence_polarity` will have a default. **It must be `UNKNOWN` or empty,
never `NEUTRAL`** — NEUTRAL is a reading, UNKNOWN is an absence, and a
crypto feed with a NEUTRAL default would report calm on every asset it
has never classified.
