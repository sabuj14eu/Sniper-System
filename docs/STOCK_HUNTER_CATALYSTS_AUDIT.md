# 🔎 STOCK HUNTER — Earnings, News and Performance: the DATA AUDIT (2026-10-20, night)

Ordered by Shyam with the six Phase 1 decisions re-approved: *"First audit the
current data provider's actual news, earnings-calendar and fundamental-data
capabilities, costs, coverage and timestamps. Do not buy a new API or
subscription without approval. Keep this work separate from the universe-builder
repair."* This document is that audit. **Nothing in it is built into the scanner
yet**; the only code it adds is a read-only probe (`scripts/stock_hunter_verify
--catalyst-probe`) so the box can MEASURE what the free Alpaca account serves,
because this session's container cannot reach `docs.alpaca.markets`, `sec.gov`,
`finnhub.io` or `alphavantage.co` (network policy) and every provider fact below
that was not measured is marked **web-sourced** — a claim, not a verification.

The laws that govern this work, restated so no later window forgets them:
- **A catalyst is never fabricated.** If reliable news or earnings data is not
  available for a symbol, the row says `NEWS NOT VERIFIED` or `EARNINGS DATA
  UNAVAILABLE` — a label, never an inference from price.
- **A catalyst never implies a direction.** Positive news is not BUY, negative
  news is not SELL. Direction comes from the price-action families and their
  confirmation rules, exactly as today; the catalyst only CLASSIFIES the setup.
- **Every evidence item carries its source and its timestamp**, and says which
  of three things it is: a VERIFIED FACT (a filing or a dated article from a
  named source), an ESTIMATE (a vendor's consensus or the vendor's own model),
  or an INTERPRETATION (our summary of either). Three columns, never one.
- Stock Hunter stays research-only and non-executable; no edge is claimed until
  the harness and the soak have run (plan §9). v7/v18, Pine, webhooks and the
  executors are untouched.

## 1. The four classes (Shyam's specification, adopted verbatim)

| Class | Meaning | What the row must show |
|---|---|---|
| **A** | Price/volume setup only | the family evidence as today, and `NEWS NOT VERIFIED` / `EARNINGS DATA UNAVAILABLE` where that is the truth |
| **B** | Setup with a VERIFIED news catalyst | the article: source, headline, `created_at`, `updated_at`, URL; our one-line interpretation marked as such |
| **C** | Setup with a VERIFIED earnings catalyst | the release: filing or calendar source, report date/time, reported vs expected (with the estimate's source), guidance change if stated; timestamps on each |
| **D** | Conflicting or insufficient evidence | watch-list only or reject, with the conflict named (e.g. "earnings in 2 days — binary event", "news says X, price says Y") |

A class is assigned AFTER the price-action verdict, never before it; a setup that
fails the family rules is not rescued by a catalyst.

## 2. What the CURRENT provider (Alpaca, free Basic plan) actually offers

### 2.1 News — probably YES, free, to be measured
- **Endpoint (web-sourced):** `GET https://data.alpaca.markets/v1beta1/news`
  with `symbols=`, `start=`, `end=`, `limit=` (community code uses 50),
  `sort=`, `include_content=`, and a page token (`page_token` in community code,
  `pagetoken` in a third-party OpenAPI file — the probe records which the host
  accepts). A websocket stream exists at `wss://stream.data.alpaca.markets/v1beta1/news`
  (web-sourced; not needed — the scanner polls).
- **Source (web-sourced):** Benzinga, via Alpaca's partnership; history back to
  2015 at launch; a forum thread reports gaps in 2016.
- **Plan (web-sourced, OLD):** the 2021/22 launch post said the News API is free
  with the Market Data plan's rate limits (200/min on the free plan) and warned
  pricing could change after the beta. **No current page confirms it is still
  free on Basic. The probe settles it with the box's own keys** — a 200 with
  articles is the only acceptable evidence; a 401/403 means "not on this plan".
- **Fields (web-sourced):** `id, author, created_at, updated_at, headline,
  summary, content, images, url, symbols, source` — ISO-8601 UTC timestamps.
  `created_at` is the article's publication instant at Benzinga, which is the
  timestamp a signal must carry; `updated_at` marks a revision. `source` was
  seen empty in one sample.
- **What it is NOT:** not a catalyst classifier. An article's presence proves
  "there was news at time T about symbol S" — a VERIFIED FACT with a source and
  a timestamp. Whether it is "significant" is an INTERPRETATION and must be
  labelled so. No sentiment field; no earnings field.

### 2.2 Corporate actions — YES, but not earnings
- **Endpoint (web-sourced, current docs):** `GET https://data.alpaca.markets/v1/corporate-actions`
  with `symbols=`, `types=` (singular snake_case: `cash_dividend, stock_dividend,
  forward_split, reverse_split, unit_split, spin_off, cash_merger, stock_merger,
  stock_and_cash_merger, reorganization, partial_call, capital_gains_distribution`),
  `start=`, `end=`, `data_quality=`.
- **Covers:** dividends, splits, mergers, spin-offs. **Does NOT cover earnings
  dates, earnings results, estimates, guidance or fundamentals.** Alpaca gives
  "no guarantees on the creation time" of these records.
- **Use for Stock Hunter:** a split or merger on the session date is a reason to
  REJECT a price-based setup (the gap is mechanical, not a catalyst) — a class-D
  conflict, cheap to detect. Not a catalyst source.

### 2.3 Earnings calendar, results, estimates, guidance, fundamentals — NO
No Alpaca Market Data endpoint for an earnings calendar, reported results,
analyst expectations, guidance or financial statements was found in any source.
**On the current provider, class C is impossible and every row would read
`EARNINGS DATA UNAVAILABLE`.** That is the honest state today, and it is what
the dashboard must say until a source is approved and verified.

## 3. Free sources that could supply what Alpaca lacks — NOT wired, NOT approved

| Source | Cost / terms | What it gives | Timestamps | Limits | Verdict |
|---|---|---|---|---|---|
| **SEC EDGAR** (`data.sec.gov` submissions + XBRL `companyfacts`; `efts.sec.gov` full-text search) | $0, no key; a descriptive `User-Agent` with a contact e-mail is REQUIRED (403 without); fair-access cap 10 requests/second per IP (web-sourced, consistent across sources) | the filings themselves: 8-K with items (Item 2.02 = Results of Operations — the earnings release; 7.01/8.01 = other material events), 10-Q/10-K XBRL facts (revenue, EPS as REPORTED); `company_tickers.json` maps ticker→CIK | `acceptanceDateTime` per filing (the regulator's clock); `filed` date per XBRL fact | 10 rps; full-text search pages 100/page, 10,000-result window | **The only OFFICIAL, free source of VERIFIED earnings FACTS.** No estimates, so no "surprise" from EDGAR alone — a release can be classed C by its existence and its timestamp, with "vs expectations: NOT AVAILABLE". Needs Shyam's approval for the contact e-mail in the User-Agent. |
| **Finnhub, free** | $0 key, PERSONAL use only (commercial use restricted); ~60 calls/min (one source says 8/min, 800/day — conflicting, must be measured) | `/calendar/earnings`: `date, hour (bmo/amc/dmh), quarter, year, epsActual, epsEstimate, revenueActual, revenueEstimate` — non-GAAP, estimates partly Finnhub's own; free tier: 1 month of history | the calendar `date` + `hour`; no publication timestamp of the release itself | 60/min would cover a universe-wide calendar in ONE call per day (`from/to` range), not per symbol | Usable for class C ESTIMATES (labelled "estimate, source Finnhub, non-GAAP") on top of EDGAR facts; personal-use licence is a platform question — **needs approval**. |
| **Alpha Vantage, free** | $0 key; 25 calls/DAY, 5/min | `EARNINGS_CALENDAR` (one CSV for the whole market, 3/6/12-month horizon — ONE call), `EARNINGS` per symbol (`reportedEPS, estimatedEPS, surprise, surprisePercentage, reportTime`) | `reportDate`, `fiscalDateEnding`, `reportTime` | 25/day: the calendar fits (1 call), per-symbol results do not (a 15-signal day already spends 15) | Calendar only, as a second witness beside Finnhub's dates. Not a results source. **Needs approval.** |
| Yahoo / Nasdaq.com / investor-relations scraping | $0 | everything | — | ToS forbid scraping; no contract, no timestamps we can defend | **REJECTED** — not reliable data by Shyam's definition. |
| Benzinga direct, Polygon/Massive fundamentals, FMP paid | $ | calendars, estimates, transcripts | good | — | **NOT WITHOUT APPROVAL** (decision 1: no paid upgrade). Listed only so the upgrade path is known. |

Web-sourced numbers in this table are claims from vendor pages and third-party
guides; each is re-measured by a probe before any code depends on it.

## 4. Coverage and timing — what a signal could truthfully say, source by source

| Evidence item | Source | Kind | Timestamp carried | Available today on Alpaca Basic? |
|---|---|---|---|---|
| "News at T about S" (headline, summary, URL) | Alpaca News (Benzinga) | VERIFIED FACT | `created_at`, `updated_at` | **to be measured** (probe) |
| "This news is significant / a catalyst" | our rule over the article (keywords, recency ≤ N h, symbol match) | INTERPRETATION | our rule version | only after the probe PASSES |
| Earnings release exists, when | SEC 8-K Item 2.02 | VERIFIED FACT | `acceptanceDateTime` | NO (needs EDGAR approval) |
| Reported revenue / EPS | SEC XBRL (10-Q/10-K) or the 8-K exhibit | VERIFIED FACT | `filed` | NO |
| Expected revenue / EPS, surprise | Finnhub / Alpha Vantage | ESTIMATE (vendor) | calendar date | NO (needs approval) |
| Guidance changed | the 8-K text / a news article | INTERPRETATION of a FACT | filing or article time | NO |
| Upcoming earnings inside N days (binary-event warning → class D) | Finnhub or Alpha Vantage calendar | ESTIMATE of a date (companies move dates) | calendar date | NO |
| Split / merger on the session date (→ reject the gap) | Alpaca corporate actions | VERIFIED FACT (record) | `process_date`/`ex_date`; creation time not guaranteed | **to be measured** (probe) |
| Gap %, Δ%, RVOL, breakout/breakdown, confirmation, invalidation, SL/TP | the scanner's own families and levels | computed from stored closed bars | bar timestamps | **YES — built (5.162+), UNTESTED thresholds** |

## 5. The design this implies (proposal — not built, awaiting the probe and the approvals)

1. **`sh_catalysts` (new table, append-only, read-only to the dashboard):** one
   row per (symbol, source, external id): `kind` (NEWS | EARNINGS_RELEASE |
   EARNINGS_CALENDAR | CORPORATE_ACTION), `source`, `source_ts` (the source's
   own timestamp), `fetched_at`, `evidence_kind` (FACT | ESTIMATE), `payload`
   verbatim (append-only contract, like `Signal.raw_payload`), `url`.
2. **A classifier that runs AFTER the family verdict** and writes
   `catalyst_class` A/B/C/D and `catalyst_evidence` (source + timestamps + the
   interpretation, labelled) onto the candidate row. It never touches
   direction, levels or the score's inputs. Rules are versioned in
   `config/stock_hunter.yaml` under `catalysts:` with `validated: false`
   (UNTESTED) like every other threshold, and the loader refuses a hand-flipped
   flag exactly as today.
3. **The labels:** a symbol with no article inside the window → `NEWS NOT
   VERIFIED`; no earnings source approved/available → `EARNINGS DATA
   UNAVAILABLE`; conflicting → class D with the conflict sentence.
4. **The alert** gains one line: `Catalyst: B — Benzinga 14:02Z "…" (fact);
   interpretation: …` or `Catalyst: A — NEWS NOT VERIFIED · EARNINGS DATA
   UNAVAILABLE`. The Telegram text never shows a catalyst it cannot source.
5. **Evidence Law applies to the classes too:** the soak will report outcomes
   per class (A vs B vs C) with n per cell; under n=20 the verdict is LUCK, and
   "class B beats class A" is never claimed from a split sample (`CANNOT
   SEPARATE` is a first-class outcome).

Order of work, each step gated: (i) probe on the box → (ii) Shyam approves the
sources (EDGAR User-Agent e-mail; Finnhub personal key yes/no; Alpha Vantage
yes/no) → (iii) collectors + table, shown on the dashboard as evidence only →
(iv) the classifier, dark (`FEATURE_CATALYSTS` default off), rows labelled →
(v) soak, then the harness decides whether a class is worth anything.

## 6. What the probe measures (box, `--catalyst-probe`)

For the configured Alpaca keys, read-only, no purchase:
- `GET /v1beta1/news?symbols=SPY,AAPL&limit=5&sort=desc` → HTTP status, article
  count, newest `created_at` and its age, the field names present, the `source`
  values seen, whether `next_page_token` is returned. A 401/403 is recorded as
  "News API NOT on this plan"; a 200 with articles is "News: AVAILABLE, source
  = …, newest = …".
- `GET /v1/corporate-actions?symbols=AAPL,MSFT&types=cash_dividend,forward_split&start=<90 days ago>`
  → HTTP status, record count, the types seen. A 401/403 is "corporate actions
  NOT on this plan".
- It prints, in words, that no earnings endpoint exists on this provider, so the
  verification table carries `EARNINGS DATA UNAVAILABLE (provider has no
  endpoint)` as a row — the same label the dashboard will show.

## 7. Decisions for Shyam (none of these costs money; all are new data relationships)

1. **SEC EDGAR:** approve use, and give the contact e-mail the required
   `User-Agent` must carry (the SEC asks for "company name and e-mail").
2. **Finnhub free key (personal-use licence):** yes or no. If yes, Shyam creates
   it and enters it through `read -r -p` like the Alpaca keys; it is stored in
   `.env`, never printed.
3. **Alpha Vantage free key (25 calls/day, calendar only):** yes or no.
4. **The news window:** how old may an article be to count as "today's catalyst"
   (proposal: created_at within the last 24 h, or since the previous close) —
   a threshold, so it ships `validated: false`.
