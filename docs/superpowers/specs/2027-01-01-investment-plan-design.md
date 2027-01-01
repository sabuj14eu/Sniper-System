# Investment Plan for crypto and stocks — design (2027-01-01)

Status: APPROVED by Shyam on 2027-01-01 ("Think better and approved for you all no need to ask sir"), with his
addition of the same message: "Also you can collect data from mt5 icmarket eu from windows if need" (section 5.5).
His approval covers the design and its open question (5.4: yes). It is not the word "merge" and not a command
for the box.
Base: branch `claude/quirky-davinci-8wvfxd` at repo 5.320. Target release: 5.321.

## 1. Intent and the why

Shyam's words, all of them:
- 27 Dec 2026: "Research support for evaluating assets over months to years findout Top or buttom and plan
  for investment".
- 1 Jan 2027: "have one big jobs that is investment plan".
- 1 Jan 2027 (this window): "Make something that i can trade crypto and stock also with confidently."
- 1 Jan 2027, asked "holding for months or short trades of days": "Keep weekly, Monthly or even if possible
  flaxible time. but better quality sir."

The reading (mine, he may correct it): he wants ONE place where he can take a crypto asset or a stock, choose how
long he means to hold it (a week, a month, or any number of days), and get a plan he can trust before he puts
money in with his own hand. "Confidently" and "better quality" are read as: few plans, each resting on checked
data and on an honest count of how much evidence stands behind it. They are NOT read as "more signals" or "the
most profitable asset".

Why a plan and not a signal: every entry rule tested in Crypto Hunter (P1, P1c: 0 ROBUST; P1d NEGATIVE) failed
after costs, and no code can know a top or a bottom (he was told on 27 Dec). What can be made trustworthy is
(a) the data, (b) the arithmetic of the risk, (c) the record of what history did over the same holding time,
with its sample size, and (d) a written plan that is judged later against what happened.

## 2. Goals, non-goals, anti-goals

Goals
1. One page, `/investment`, for crypto AND stocks, with one set of rules for both. Three sources: Binance
   (crypto), Stock Hunter's daily bars (US stocks), and the daily bars the platform already holds from his
   IC Markets EU MetaTrader (section 5.5).
2. A holding time he chooses: 1 week, 1 month, 3 months, 6 months, 1 year, or custom days (5 to 730).
3. A data-quality gate that decides first. A plan is built only on data that passed it.
4. "Where the price stands in its own history" and "what history did over this holding time", each with its
   independent sample count and the Evidence Law label.
5. A plan from HIS numbers (amount, the loss he accepts, number of buying steps): step prices, size of each
   step, the price that proves the plan wrong, the review date. Pure arithmetic, shown with its formula.
6. Saved plans are append-only and are judged on closed daily bars afterwards (steps reached, proven wrong,
   result at the review date). This is the memory that makes later plans better.

Non-goals (this release)
- No order, no broker, no account link, no balance read. He places every order himself.
- No short (sell) plans. Spot holding is buying; a sell plan is a different risk and a later decision.
- No ranking of assets by return, no "best asset today", no scanner that pushes ideas.
- No new data purchase. Crypto: Binance daily candles. Stocks: the daily bars Stock Hunter already stores.
- No Telegram alert for a plan (a later piece, on his word).
- The existing page `/crypto-hunter/investment` is not removed or changed, except one link to the new page.

Anti-goals (a build that does any of these has failed, even if it works)
- A label, arrow or colour that says "top", "bottom", "buy now" or "sell now".
- A number without its source, time stamp, freshness and sample count (FRESHNESS LAW).
- A thin sample printed like a finding. n below 20 independent windows is LUCK and says so (EVIDENCE LAW).
- A stale or missing input treated as fine. Stale or missing is NOT USABLE / UNKNOWN, never a pass.
- Any read of a signal table (`signals`, `ch_signals`, `sh_signals`, candidates, lanes) in this code, any path
  to an executor, any LLM in the computation.
- A threshold tuned until the table looks good. Every bucket and limit is fixed in one constants block whose
  hash is stored with each plan; changing a number makes a NEW rules version.

## 3. Constraints

- `CLAUDE.md` laws: IRON RULES 1, 3, 4, 6; QUANT LAB LAW; FRESHNESS LAW; EVIDENCE AUTHORITY; LIVE BEFORE COMMAND.
- Closed daily candles only. The forming day is never read.
- Two new tables → a migration note in `docs/CHANGELOG.md`. New TABLES are created by `init_db()`; no column is
  added to an existing table.
- His rule until 6 Jan 2027 allows "a build he orders by name". This is that build. Nothing else is touched.
- A release moves five lines together (`docs/START_HERE.md` section 3, point 9). Full `pytest -q` before the commit.
- Merge only on his word "merge". The update command is written only after a fresh S0 paste.
- The stock daily series carries two disclosed limits: Alpaca bars are split-adjusted but NOT dividend-adjusted
  (returns are price returns), and regime H stops at 2026-12-04 because the meaning of a daily bar after the
  23/5 session change is not witnessed (`stockhunter/research/daily.py`, `LAST_SESSION_BEFORE_23X5`). The page
  prints both. Whether stock daily bars after 2026-12-04 may be used for "last close" is decided by what the box
  shows (section 7, block D1); until then stock freshness after that date reads NOT WITNESSED.

## 4. Approaches considered

A. **One shared engine, two adapters, one page (CHOSEN).** A new package `investplan/` holds pure functions over
   a list of closed daily bars (no database, no network). Two small adapters load bars: crypto from `ch_candles`
   (tf `1d`), stocks from `sh_bars` (tf `1d`). One router and one template. Cost: a new package and two tables.
   Gain: one rule set, one test set, and the same words mean the same thing for both markets.
B. **Extend the crypto page and copy it for stocks.** Fastest. Rejected: two copies of the rules drift apart,
   and "one word carrying two facts" is the fault this repository has paid for most often.
C. **A tested swing strategy (weekly and monthly holds) through the research harness, then signals.** This is
   the only road to a rule that says when to enter. Rejected as the FIRST step: it is weeks of research, its
   most likely end today is NO ROBUST STRATEGY, and it needs the base-rate tables of A anyway. It can follow A
   as its own ordered build.

Shyam speaks of outcomes, not of how it is made, so A is my call. He may overrule it.

## 5. The design

### 5.1 What he sees (`/investment`)

```
Investment Plan — crypto and stocks           rules v1 · <hash8> · research support, not advice, sends no order

 Market [Crypto|Stock]   Asset [BTCUSDT ▾ or type]   Hold for [1 week|1 month|3 months|6 months|1 year|__ days]  [Show]

 1 DATA QUALITY      GOOD | THIN | NOT USABLE        ← decides everything below
   source binance · last closed day 2026-12-31 (14 h old) · 3,412 daily bars from 2017-08-17 · gaps 0 · liquidity HIGH
   (each failed check is a line with its reason; NOT USABLE stops the page here)

 2 WHERE THE PRICE STANDS (description of the past — not a forecast)
   last close · below the highest stored close −38.2 % · position in the stored range 61 of 100
   · against the 200-day average +4.1 % · realised volatility 30 d / 1 y

 3 WHAT HISTORY DID OVER 30 DAYS
   rows: ALL windows | windows that began in a state like today's
   cols: independent windows n · label · median · 10th..90th percentile · share that ended higher
         · median fall inside the window · worst fall inside the window
   under the table: "difference between the two rows: CANNOT SEPARATE" or the interval, and the state's definition

 4 YOUR PLAN (your numbers; arithmetic only)
   Amount [____]   Loss I accept [__ % of the amount]   Steps [1..5]   The plan is wrong below [price ▾ or type]
   → step table: price · share of the amount · units · loss if all filled steps reach the wrong-below price
   → "if the worst 30-day fall in stored history repeated from here: −X (that is N times the loss you accept)"
   → review date = today + holding time          [Save plan (append-only)]

 5 YOUR SAVED PLANS
   asset · hold · made · review date (DUE) · steps reached 2 of 3 · state OPEN | PROVEN WRONG | REVIEWED · result so far
```

A mobile-width layout is the builder's call; the page follows the existing `dash/_base.html` style.

### 5.2 The rules (one constants block, hashed)

Data quality (section 1 of the page). Every check prints its value and its limit.

| Check | GOOD | THIN | NOT USABLE |
|---|---|---|---|
| Last closed daily bar | crypto: age ≤ 48 h; stock: it is the last completed NYSE session OR the one before it (see note 1) | stock only: the bar is dated after 2026-12-04 and `STOCK_DAILY_AFTER_23X5_WITNESSED` is False (note 2) | older, or no bar |
| History | ≥ 3 years of daily bars | 1 to 3 years | < 1 year |
| Gaps (missing days against the market's own calendar) | 0 in the last 400 days and ≤ 0.5 % overall | more | > 5 % overall |
| Bad bars (high < low, close outside high..low, price ≤ 0) | 0 | — | any |
| Liquidity (from the SAME stored daily bars: median of the last 30 bars' quote volume; stock = volume × close) | ≥ 10 × the floor | ≥ the floor | below the floor or not computable |
| One-day jump, STOCK and MT5 sources (note 3) | none | — | a close-to-close change ≤ −45 % or ≥ +80 % anywhere in the series |

Floors (constants, in the rules hash): crypto 50,000,000 USDT a day (today's `min_quote_volume_24h_liquid`);
stock 20,000,000 USD a day (today's `min_avg_dollar_volume_20d`). They are copied into `investplan/rules.py`, not
read from the hunters' YAML, so a hunter setting cannot move this page's grade as a side effect.

Note 1 (MY CALL, from the code). Stock Hunter stores a session's daily bar only at the NEXT trading day's
universe build, from 06:00 New York (`stockhunter/universe.py`, `stockhunter/run.py`). So the newest bar is
normally one session behind in the evening and over a weekend. Both cases are GOOD; the page prints the bar's
date and says which case it is. Two or more sessions behind is NOT USABLE.

Note 2 (MY CALL). What a provider's daily bar means since the overnight session began on 2026-12-06 is not
witnessed. The HISTORY tables (section 3 of the page) therefore use stock bars up to 2026-12-04 only, and say
so. The LAST CLOSE and the judgement of saved plans use the newest stored bar, and every block that rests on
it prints "daily bar after 6 Dec 2026: meaning NOT WITNESSED" with the grade capped at THIN. The constant
`STOCK_DAILY_AFTER_23X5_WITNESSED` starts False; it is set True only by a later release, after block D1 has
shown the new bars and Shyam has said so. It is part of the rules hash.

Note 3 (MY CALL). Stored stock bars are never updated (`stockhunter/bars.py`), and the series is stitched from
fetches made on different days, so a split AFTER a fetch leaves a false step of −50 % to −90 % in it. That
would move the drawdown bucket, the worst fall and a saved plan's PROVEN WRONG. A stock series with such a
one-day step is NOT USABLE and the page prints the date and "possible unadjusted split; not used until a
person has looked". A real one-day fall of 45 % is also stopped by this: that is the safe side. The limits sit
below a 2-for-1 split (−50 %) and a 1-for-2 reverse split (+100 %). Binance crypto has no splits and has had
real one-day falls near 40 %, so the check is not applied to the Binance source.

The grade is the WORST single check. THIN builds the page and prints THIN on every block and on the saved plan.
NOT USABLE builds nothing below it and no plan can be saved.

Holding time H in CALENDAR days for both markets (a stock window of 30 days is the bars inside 30 calendar
days; this keeps one meaning of "a month" for both, and it is printed).

The "state like today's" is two facts, both fixed:
- drawdown bucket of the last close below the highest stored close so far: `0 to −10 %`, `−10 to −25 %`,
  `−25 to −50 %`, `below −50 %`;
- side of the 200-day simple average: `above` or `below` (UNKNOWN when fewer than 200 bars: then the row is
  not computed and says why).
Both are computed point-in-time for every past day (only bars up to that day).

Windows and independence:
- (As built, after the review of 1 Jan: the grid is laid from the newest bar backwards; a window ends at a closed
  bar and starts at the earliest bar no more than H days before it, so it is never longer than H. The sentence
  "if the worst fall came again" uses the worst fall from EVERY start day, not the grid's: a fall that straddles
  two grid windows is invisible to the grid.)
- A window starts at a closed day d and ends at the last closed bar at or before d + H days. Only windows that
  have fully closed are counted. Return = close(end) / close(d) − 1. Fall inside = lowest LOW in the window /
  close(d) − 1.
- ONE grid of INDEPENDENT windows per asset and H: the newest fully closed window first, then each earlier
  one ending where the next begins (no two share a day). Every number of the table — n, median, percentiles,
  share higher, falls — is computed from these windows ONLY (MY CALL: overlapping windows would print a
  smoother table than the evidence supports). The label comes from n: `< 20 LUCK — too few to mean anything`,
  `20 to 99 EARLY — not enough to judge`, `≥ 100 JUDGEABLE`.
- The "state like today's" row is the SUBSET of that grid whose starting day was in today's state. Its n is
  smaller, and that is the point (a split sample is a smaller sample).
- The difference is "windows like today's MINUS THE OTHER windows" (median return), not minus all windows
  (corrected during the build: a subset compared with its own superset hides a real difference once the
  subset is a large share of it). Resample the grid's windows with replacement (2000 times, fixed seed, the
  window is the block), recompute both medians each time, take the 2.5th and 97.5th percentile of the
  difference. Written inside `investplan/`; nothing is imported from the hunters. If the interval holds 0, or
  EITHER group is LUCK (under 20 windows), the page prints **CANNOT SEPARATE**. Otherwise it prints DIFFERENT
  with the interval. It never prints "edge".
- Every table carries: "a description of this asset's own past over the stored history; the buckets were fixed
  before looking; stocks: survivorship — a name that was delisted is not here".

The plan (section 4), arithmetic only:
- Inputs: amount A > 0; accepted loss L as a percent of A (0.5 to 50); steps k (1 to 5); wrong-below price W,
  with 0 < W < last close. W is his choice from a short list of ESTIMATES (the lowest stored low of the last
  H, 2H and 4H days; the 200-day average if it is below the price; the last confirmed weekly pivot lows, as the
  crypto page computes them) or a price he types. Nothing is preselected: he must choose.
- Step prices: step 1 at the last close; the others evenly spaced between the last close and a price 10 % of
  the way above W (so the last step is not at W itself). Equal money per step BEFORE scaling.
- Scaling: if all k steps fill and price goes to W, the loss is Σ units_i × (price_i − W). The plan scales the
  money so that this loss equals A × L. If that would need more than A, the plan uses A and prints the smaller
  loss that results; it never uses more than A. Money not used is printed as "kept in cash".
- Costs (MY CALL): two constants in the rules block, labelled ASSUMED on the page — crypto 0.25 % of the
  money for a buy and a later sell (0.10 % taker fee each way plus 0.05 % slippage, the figures of
  `cryptohunter/research_p1.json`); stocks 0.10 % for both ways, commission 0. His real fee tier is NOT KNOWN
  and the page says so. Costs are printed as their own line ON TOP of the accepted loss; they do not change
  the scaling. The hunters' cost modules are NOT imported (one needs a live spread, the other pulls in the
  scanner's modules).
- Every plan prints: "prices between daily closes can pass W; a gap can make the loss larger than planned."

Saved plans and their later judgement:
- Table `ip_plans` (one row per plan: user, market, symbol, hold days, created, review date, state, current
  revision) and `ip_plan_revisions` (append-only: the inputs, the computed steps, the full research snapshot of
  the day, the rules hash, the data grade, a free-text note, the reason for the revision, the actor).
- Each save and each revision writes one `audit` row with the actor (IRON RULE 3), through the existing audit
  service.
- On every page view (no background job in this release) a saved plan is read against closed daily bars SINCE
  its creation: a step counts as reached when a daily LOW is at or below its price (step 1 counts at creation);
  (as built, after the review of 1 Jan: only bars that CLOSED after the moment the plan was made are read; the bar
  forming at that moment counts by its close alone; DUE comes from the clock; stale bars read NOT KNOWN, not OPEN)
  the plan is PROVEN WRONG when a daily CLOSE is below W; at the review date it becomes DUE and shows the result
  of the reached steps marked to the last close. These are derived on read and stored only when he presses
  "Record review" (a new revision). Stale bars: the judgement prints NOT KNOWN SINCE <date>, never "fine".

### 5.3 The parts

- `investplan/rules.py` — the constants block and its hash.
- `investplan/quality.py`, `investplan/history.py` (windows, states, percentiles, bootstrap),
  `investplan/plan.py` (the arithmetic), `investplan/judge.py` (a saved plan against later bars). Pure functions
  over a simple bar tuple; no database, no network, no import from a signal module.
- `investplan/adapters.py` — `load_crypto_daily(db, symbol, now)` and `load_stock_daily(db, symbol, now)`, each
  returning bars plus source, liquidity and the market calendar used for gaps.
- `investplan/models.py` — the two tables, registered where `init_db()` creates tables.
- ONLY IF he answers yes to the question in 5.4: `scripts/investplan_fetch_daily.py` — full daily history from
  Binance for named crypto assets, closed days only, insert-only through the existing `upsert_candles`, a dry
  run by default, a count of what the receiver stored at the end. It runs by his command on the box, never by
  itself.
- `app/routers/investment.py` — `GET /investment`, `POST /investment/plan`, `POST /investment/plan/{id}/review`,
  login required, a user sees only his own plans. Mounted in `app/main.py`. One navigation link.
- `app/templates/dash/investment/index.html`.
- Tests: the pure functions on hand-made series with known answers (including: a series too short, a stale
  last bar, a gap, a flat series, H longer than the history); the point-in-time property (appending future bars
  never changes a past day's state or a past window); the arithmetic of the plan against hand sums; a walk of
  the package that fails on any import of a signal, lane, executor, broker or LLM module and on any HTTP call;
  the page with no data, THIN data and GOOD data; a second user cannot read the first user's plan.
- Docs: `docs/CHANGELOG.md` 5.321 with the migration note; `docs/START_HERE.md` and "OPEN TODAY" lines.

### 5.4 Data depth (a fact to read from the box, not to assume)

How many daily bars the box holds per asset is NOT KNOWN here. From the code: the crypto service fetches the
newest 1000 daily candles per asset (`config/crypto_hunter.yaml`, about 2.7 years) and never prunes them; the
stock backfill asks for 300 trading days by default (`scripts/stock_hunter_backfill_daily.py`), and a longer
run is mentioned in the record, its result NOT READ. A read-only block D1 (counts, first and last day per
market; the newest stock daily bars after 2026-12-04) is given to Shyam BEFORE the update command.

What that means on release day, measured on Binance's public daily candles on 2027-01-01 (BTCUSDT: 3,424 closed
days from 2017-08-17): with the FULL history a 1-week hold has 489 independent windows and a 1-month hold 114
(JUDGEABLE), 3 months 38 (EARLY), 1 year 9 (LUCK). With only 1000 stored days every crypto asset reads THIN
(under 3 years), 1 month has about 33 windows (EARLY) and 1 year has 2.

**QUESTION FOR SHYAM (the only one; ANSWERED YES on 2027-01-01, "approved for you all"):** may this release include a tool that fetches the FULL daily history
from Binance for the crypto assets he names — closed days only, it only ADDS days that are not stored,
it changes and deletes nothing, it prints a dry run first and runs on his word on the box? Recommended: yes;
without it the crypto half is THIN. The same question for stocks is asked only after D1 shows what is stored.

### 5.5 The third source: his MetaTrader (IC Markets EU) — added on his word of 2027-01-01

The platform already holds daily bars that the Windows reporter sends from his MetaTrader (`candles`, tf `1d`,
`source` names the feed). This release READS them as a third market, "MT5 (IC Markets EU)", so a plan can be made
on the broker's own prices for what he trades there. What differs, and is printed:
- The day of a bar is the BROKER's day (New York + 7 hours, `CLAUDE.md`), not the UTC day.
- Tick volume is not money, so liquidity reads NOT MEASURED for this source; it does not lower the grade and is
  not counted as a pass either (the line says so).
- Gaps: no exchange calendar is held per broker symbol. CHANGED after the review of 1 Jan (the first rule, "more
  than 4 calendar days between two neighbouring bars", graded a series with bars on Mondays and Fridays only as
  GOOD): the weekdays missing between two neighbouring bars are missing days when two or more are missing in a row;
  one missing weekday is read as a holiday. Freshness: the newest bar closed at most 100 hours ago (a weekend plus
  a day).
- ONE feed: only rows whose `source` begins `mt5:` are read, and of those the one feed with the newest closed bar.
  CHANGED after the same review: the table also holds daily rows that are not the broker's, and read together
  they gave two bars a day graded GOOD. Two bars on one day are NOT USABLE for every source.
- A CFD price is the broker's quote; costs (spread, swap for holding overnight) are NOT KNOWN here and the
  plan prints that swap is not counted.
Nothing is changed on the Windows box and the reporter is not touched in this release. How many daily bars
the box holds from MetaTrader is NOT KNOWN: block D1 reads it. Collecting MORE history from MetaTrader is a
later step (it writes candles through the reporter) and is proposed only after D1 shows it is needed.

## 6. Left to the builder

File and function names inside `investplan/`, the exact percentile method (state it in the code and the page),
the page's layout and wording within the anti-goals, the test fixtures, and how the two tables are indexed.

## 7. Open after this release (each on his word)

Deeper STOCK daily history, after D1 · a Telegram note when a plan is DUE or PROVEN WRONG · sell
plans · approach C (a tested weekly or monthly rule) · dividends in stock returns.
