# Crypto studies — investigation and plan

Written 2026-12-25 for Shyam's task of that day ("Investigate how each feature should work for BTC, ETH and SOL …
First deliver the investigation and implementation plan. Wait for approval before changing production.").
**STATUS (25 Dec 2026, evening): his five decisions are all YES and he approved P1 ONLY (section 8). P1 — the offline
research — is NOT complete: three of twelve studies have a first, provisional run and the holdout is not read. Its code, reports and
handoff page are in `research/crypto_p1/` (README first); the window that ran it was handed off on 26 Dec 2026. Nothing of P2, P3 or P4 is
approved or built, nothing of this plan is on the box, no strategy is active.**

What was read for it: the SignalMesh Terminal's source at `sabuj14eu/DESKTOPINTERFACE` commit `ae89d33` (v2.42.0),
Crypto Hunter in this repo, and real Binance SPOT history from Binance's own public archive
(`data.binance.vision`). What was NOT done: no study was run on history yet (section 6 says why and how it will be).

---

## 1. Where this is built (decision D1)

The task text says "extend the existing SignalMesh Terminal". His earlier order says the Crypto Hunter terminal
"should not anything link with signalmash terminal". The two cannot both hold, so this plan takes one reading and
names it:

- **The crypto studies are built in the Crypto Hunter terminal** (`cryptohunter/`, tables `ch_*`, exchange data),
  as copies. Nothing is imported from the SignalMesh Terminal and nothing in it is changed.
- Reason, from the code: the SignalMesh Terminal reads ONE kind of data, the MT5 broker's bars, and its only
  volume is MT5 tick volume (`normalize.py:189`, `studies.py:106`). It has no exchange, no spot/perpetual field,
  no fee anywhere in its scoring (`journal.py`: 0 lines). Requirements 3, 4, 5 and "own evidence records" cannot
  be met inside it without changing the MT5 evidence architecture, which the task forbids.
- The MT5 evidence (Terminal journal, v18, v7) stays exactly as it is.

## 2. Three kinds of crypto data — never mixed

| | Binance SPOT | Binance USD-M perpetual | MT5 broker CFD |
|---|---|---|---|
| Read today by | Crypto Hunter (5m 15m 1h 4h 1d, closed) | nothing | SignalMesh Terminal, v18, v7 |
| Volume | real traded volume: base, quote (USDT), taker-buy, trade count | real traded volume of the perpetual | **tick volume = number of quote changes, NOT traded amount** |
| Hours | 24/7 | 24/7 | the broker's; the Terminal's notes record a break of 45 min or more on Friday evening |
| Extra | — | funding rate (every 8 h), open interest | spread in points |
| History in Binance's archive | BTC, ETH from 2017-08; SOL from 2020-08; 1m | klines and funding from 2020-01; open interest from 2020-09 to 24 Dec 2026 | — |
| Liquidations | — | **no history in the archive** (the folder is empty); forward stream only | — |

Rules for every study and every record:
1. Each result carries `market` (SPOT / PERP / CFD), `venue` and `source`. A result without them is not shown.
2. A study that needs volume (Volume Profile, VWAP, volume confirmation) REFUSES tick volume: on CFD data it
   answers `NOT AVAILABLE — no exchange volume`, never a profile of ticks under the name "volume".
3. SPOT and PERP are two series with two prices and two volumes. A study runs on one and says which.
4. Binance is one venue. Its volume is Binance's, not "the market's". Every volume study says so.
5. Day = the UTC day (00:00 UTC, Binance's own daily candle). Week = Monday 00:00 UTC. No broker day, no New York
   day, no "5 trading days".

## 3. What real history says (measured, not assumed)

Source: Binance SPOT klines from the public archive. Hourly bars 2021-01-01 to 2024-12-31 (35,050 bars per
pair), one-minute bars of 2024 (527,040 per pair). **2025 and 2026 were not read**, so they stay unused for the
out-of-sample test. These are descriptions; no rule was fitted to them.

| | BTC | ETH | SOL |
|---|---|---|---|
| Median hourly range, % of price | 0.69 | 0.86 | 1.40 |
| 99th percentile hourly range, % | 3.89 | 4.87 | 7.65 |
| Median daily move (close to close), % | 1.49 | 1.99 | 3.13 |
| Weekend vs weekday, median hourly range | 0.51 vs 0.77 % | 0.68 vs 0.94 % | 1.18 vs 1.49 % |
| Weekend volume / weekday volume (median hour) | 0.58 | 0.63 | 0.68 |
| Busiest hours (share of volume) | 13–16 UTC, 5.5–6.4 % each | the same | the same |
| Quietest hours | 04–05, 21 UTC, about 3.1–3.3 % | the same | 03–04, 23 UTC |
| Days with 30-day return above +10 % / below −10 % / between | 32 / 22 / 45 % | 34 / 25 / 41 % | 43 / 33 / 23 % |
| 1m bars missing in 2024 | 0 | 0 | 0 |
| Hourly bars missing 2021–2024 | 14 | 14 | 14 |

Three findings that shape everything below:

- **SOL moves about twice as much as BTC.** A parameter written in price points (the Brother Sniper
  recalculation holds `BTC 50.0`, `ETH 2.00` as fixed price sizes) is wrong as soon as the price changes. Every
  crypto parameter is in ATR or in % of price, per asset.
- **The weekend is not a closure, it is a quieter regime** (range about 0.7–0.8 of a weekday, volume about 0.6).
  It is tested as its own cell, and nothing may assume a weekend gap.
- **On SPOT there are no price gaps to study.** In 2024, of 527,039 neighbouring minute pairs per pair, the open
  differed from the previous close by more than one normal minute's range 12 to 14 times, never by more than 3.3.
  The 14 missing hours fall in seven holes at the SAME times on all three pairs (11 Feb, 6 Mar, 20 Apr, 25 Apr,
  13 Aug, 29 Sep 2021; 24 Mar 2023): the exchange itself was not trading.

Cost against the size of a bar (2024; cost = 0.10 % fee in + 0.10 % fee out + 0.05 % slippage, Crypto Hunter's
configured ESTIMATES; spread not included; his real fee tier is NOT KNOWN):

| One round trip costs | M1 | M5 | M15 | H1 | H4 |
|---|---|---|---|---|---|
| BTC | 4.6 bars | 1.6 | 0.9 | 0.4 | 0.2 |
| ETH | 3.5 bars | 1.3 | 0.7 | 0.3 | 0.2 |
| SOL | 2.0 bars | 0.8 | 0.4 | 0.2 | 0.1 |

So on M1, and for BTC and ETH on M5, a plan whose stop is about one bar's range pays more in cost than it risks.
These timeframes are tested as asked, and the expected honest answer for most plans there is NOT WORTH THE COST.

## 4. His question: should every indicator show entry (waiting, hit), SL, TP1, TP2?

**My answer: every SETUP, yes, in one card. A MEASUREMENT, no.**

- Eight of the twelve are setups by their own definition, and the Terminal already gives them levels:
  ZigZag pullback, Fibonacci plan, Wolfe, Elliott (two setups), Swing setups, Strategies, Brother Sniper, and the
  Forecast's fade. They get one card, in Crypto Hunter's existing words:
  `WAITING FOR ENTRY → ENTRY HIT → TP1 → TP2`, or `SL`, `EXPIRED`, `INVALIDATED`, `AMBIGUOUS`.
- Four are measurements: Anchored VWAP, Volume Profile, Gaps, Chart Read. They say where price is, not where
  to trade. An entry, stop and targets written under their name would be a NEW strategy that nobody tested,
  wearing an indicator's name. They show their levels; a setup may use those levels (for example a target at the
  value-area edge), and then that setup has its own name, its own card and its own test.
- Every card: judged on CLOSED candles only, net of the cost estimate, labelled `UNPROVEN` under 20 finished
  plans and judged from about 100 (his Evidence Law), `RESEARCH — NON-EXECUTABLE`. A plan whose cost is above
  0.35 R (Crypto Hunter's existing gate) is shown as NOT WORTH THE COST, not as WAITING.
- Recording what happened to each plan needs new tables. That is a schema change: his word (D4).

## 5. The twelve studies

"Start value" = the first value to TEST, not a recommendation to trade. Where the Terminal's value is kept, it is
kept because there is no measured reason yet to prefer another; the test decides (section 6).

### 5.1 ZigZag
- **Suitable:** yes. It already separates confirmed from developing: a pivot is confirmed only when price has
  reversed 2.0 ATR from it; the newest leg is returned apart as `UNCONFIRMED — can move`, drawn dashed.
- **Data:** closed OHLC, SPOT. No volume.
- **Method:** as the Terminal's `zigzag.py` (zigzag-v2). Plan: after a higher high that started at a higher low,
  BUY LIMIT 50–61.8 % back, SL = that low − 0.5 ATR, TP1 = the high, TP2 = 1.272 × the leg; mirrored for sells.
- **Start values:** reversal 2.0 ATR, ATR 14. Tested family: 1.5, 2.0, 2.5, 3.0, per asset and timeframe.
- **Test:** a confirmed pivot never moves when later bars are added (on real bars); how many bars late a pivot is
  confirmed; the plan's net result.
- **Limits:** a pivot is always known late; in a fast move price leaves the zone before the plan exists.

### 5.2 Fibonacci extension and Fibonacci plan
- **Suitable:** yes. A, B, C are confirmed swing points only (confirmed 5 bars later); requirement 8 is how the
  Terminal already works.
- **Data:** closed OHLC, SPOT.
- **Method:** levels = C + ratio × (B − A). Plan: STOP entry at B, SL = C, TP1 = C + 1.0 × leg, TP2 = C + 1.618 ×
  leg; not recorded when entry has already passed.
- **Start values:** pivot strength 5 (family 3, 5, 8); ratios 0.618, 1.0, 1.272, 1.618, 2.0, 2.618 FIXED — tuning
  ratios to history is dredging and is not done.
- **Limits:** the stop at C can be far; many plans will fail the cost or reward test on small timeframes.

### 5.3 Anchored VWAP
- **Suitable:** yes, and better than on MT5: with exchange data it is exact, sum of quote volume / sum of base
  volume from the anchor, not an estimate from tick counts.
- **Data:** SPOT volume (or PERP, labelled). CFD: NOT AVAILABLE.
- **Today in the Terminal:** three automatic anchors only (highest and lowest confirmed swing in the loaded 500
  bars, start of the broker day); the swing anchors move when the window moves. No event anchors.
- **Method for crypto, anchors of four kinds:** (1) calendar: UTC day, week (Monday 00:00 UTC), month;
  (2) structure: a confirmed swing high or low, fixed to that bar's time so it does not move; (3) **events**, from
  a dated list with its source: Bitcoin halvings, the scheduled releases in the platform's own economic calendar
  (table `EconomicEvent`, as far back as it holds them), exchange outages found in the data; (4) a bar the person clicks, kept in his browser only.
- **Start values:** bands ±1 and ±2 volume-weighted standard deviations.
- **Limits:** an anchor older than the stored candles cannot be computed: NOT AVAILABLE, never a shorter VWAP
  under the same name. It is a level, not a setup: no entry.

### 5.4 Volume Profile
- **Suitable:** yes on exchange data only.
- **Data and its label (requirement 5):** every profile prints its source, for example
  `Binance SPOT · traded quote volume (USDT) · built from 1m bars · 2026-12-25 00:00 → now`. PERP is a separate
  profile. CFD tick volume: refused.
- **Method:** each 1m bar's volume spread over that bar's range (a one-minute bar is narrow, so the error is
  small); point of control, value area 70 %, high- and low-volume nodes as in the Terminal. Profiles: UTC day,
  week, and the visible range. Trade-by-trade data (exact) exists in the archive but is very large; not needed first.
- **Start values:** 40 rows for the visible range; value area 70 %; nodes at 0.6 and 0.35 of the point of control.
- **Limits:** one venue. It is a level, not a setup: no entry. Needs 1m candles stored (D5).

### 5.5 Wolfe wave
- **Suitable:** NOT KNOWN until tested. The Terminal's own measured test says it ran on synthetic shapes,
  "not a market".
- **Data:** closed OHLC, SPOT.
- **Method (objective, so testable):** five alternating confirmed pivots (strength 10) meeting fixed
  inequalities; the 1–3 and 2–4 lines must meet after point 5. Entry = close of the detecting bar, SL = point 5
  ∓ 0.5 ATR, TP1 and TP2 = point 4 and the 1–4 line, nearer first. Four points = `DEVELOPING`, no levels, never recorded.
- **Start values:** the Terminal's (10, 15 %, 0.5 ATR, apex within 1.0 pattern length). Family: strength 5, 8, 10.
- **Limits:** always detected 10 bars after point 5; a rare pattern, so many cells will have under 20 cases and
  the honest verdict there is CANNOT SEPARATE.

### 5.6 Elliott wave
- **Suitable:** NOT KNOWN until tested; my expectation is the weakest of the twelve. This is a strict rule set
  (wave 1 at least 3 ATR, wave 2 inside wave 1 and retracing at least 23.6 %, wave 3 beyond wave 1, wave 4 above
  wave 1's end, wave 3 not the shortest), not the full theory, which is why it can be tested at all.
- **Method:** counts only on confirmed pivots (strength 8); partial counts are labelled PARTIAL. Two setups:
  wave-3 trigger (entry = first close beyond wave 1's end, SL = wave 2, targets 1.0 and 1.618 × wave 1), and the
  move against a finished five.
- **Start values:** the Terminal's (8, 3.0 ATR, 23.6 %).
- **Limits:** if it does not beat the random baseline out of sample, it is drawn as a label with NO plan lines,
  or not shipped.

### 5.7 Swing setups
- **Suitable:** testable; cost decides on small timeframes.
- **Method:** at a confirmed swing (strength 5), the swing bar is a hammer, inverted hammer or engulfing.
  Entry = close of the confirming bar, SL = swing ∓ 0.5 ATR, TP1 = 1 R, TP2 = the opposite swing or 2 R.
- **Start values:** the Terminal's. **Limits:** entry is at close (no waiting state); 1 R on M1–M5 is often
  smaller than the cost.

### 5.8 Gaps
- **Suitable as a "gap fill" study on SPOT: NO** — there is no population (section 3).
- **What it becomes for crypto: a hole classifier (requirement 10).** For every missing bar:
  `EXCHANGE HALT` when every pair lacks the same minutes (the seven found above); the price step across it is the
  only genuine gap SPOT has. `OUR MISSING DATA` when the exchange has the bars and our store does not: refilled,
  counted, never called a gap. On CFD data a break is `BROKER BREAK`, the broker's hours, not the market's.
- **Today in the Terminal:** any hole of 45 minutes or more is a break; it cannot tell an outage from a closure.
- **Limits:** the well-known "CME gap" belongs to CME futures, a data source nobody here reads: NOT AVAILABLE.

### 5.9 Chart Read
- **Suitable:** yes, as a reading. Not a signal, no entry.
- **Method:** the Terminal's table (swing labels, rejection and engulfing candles, trend per timeframe, RSI 14,
  EMA 20/50, MACD, ATR against its 100-bar mean). Changed for crypto: the volume row reads exchange volume; the
  rows "engine bias" and "Pine signal" become Crypto Hunter's own scanner verdict.
- **Limits:** its weights (3, 3, 3, 2, 2, 1) are hand-set, so its total is not a probability. The test checks
  whether the total says anything about what followed; if not, the conditions are shown without a total.

### 5.10 Forecast
- **Suitable:** yes with the UTC day. Today it uses the broker's MT5 day, a 3-hour shift and New York sessions.
- **Method:** average range of the last 14 completed UTC days; top = today's low + that, bottom = today's high −
  that, pulled to a 4h swing or yesterday's high/low within 0.5 ATR. The one scored part is the fade once the
  day has done its average range (stop 0.25, TP1 0.25, TP2 0.5 of the average range, ends with the UTC day).
- **Start values:** 14 days, all days together. Second variant, declared now: weekdays and weekends averaged
  apart, because the weekend range is measurably smaller.
- **Limits:** the ranking has three assets only unless it is given Crypto Hunter's whole universe.

### 5.11 Strategies (eight in the Terminal)
| Strategy | For crypto |
|---|---|
| trend-pullback-v1 (1h, 4h) | portable as it is; tested |
| break-retest-v1 (1h, 4h) | portable; tested |
| smc-ob-v1, smc-ob-v2 (15m, 1h) | portable; tested |
| asia-sweep-v1 (15m, 1h) | its hours are UTC, so it runs; its premise is a forex one; tested, not assumed |
| range-revert-v1 (1h) | **cannot fire on a 24/7 market** (it finds the week by a 24-hour gap, the code says so) and weights by tick volume. Rebuilt as a new version: week = Monday 00:00 UTC, exchange-volume VWAP |
| us-index-open-v1 | US100 / US30 / US500 only, New York 09:30: **NOT APPLICABLE** |
| sweep-ifvg-v1 | index-only, New York window, weekday overnight levels: **NOT APPLICABLE** |

A crypto strategy "in the spirit of" the last two would be a new strategy, not a copy: his decision, not in this plan.
None of the eight is validated even on MT5 data (the code says NOT PROVEN, and its scoring has no fees).

### 5.12 Brother Sniper recalculation
- **What it is:** a Python re-computation of Pine v18.12 on closed bars. Two engines fire: PULLBACK and
  SMART_SCALP. Its own tests say parity with TradingView is NOT proven.
- **What is not crypto in it today:** SOL is unknown to it and can never fire; `BTC 50.0`, `ETH 2.00` and the
  tight-range sizes are fixed price amounts; sessions are Tokyo / London / New York local clocks with New York
  kill zones and news windows; the week closes Sunday 21:00 UTC; the previous day is the broker's daily bar; its
  volume is tick volume; BTC is scored with the dollar index and yields, ETH with nothing.
- **For crypto (requirement 11), a NEW versioned parameter set, in research only:** price sizes become ATR
  multiples; day and week become UTC; SOL added; exchange volume. Parameter families declared before any result
  and capped, for PULLBACK: stop 1.0 / 1.5 / 2.0 ATR, entry offset 0.10 / 0.15 / 0.25 ATR, target multiplier
  1.0 / 1.8, expiry 45 / 90 bars: 36 variants per asset and timeframe, no more.
- **SMART_SCALP is tested as it is and not re-weighted.** His own evidence on MT5 says its scores are
  anti-predictive; re-weighting them on crypto history would be fitting.
- **Limits:** the Pine script, v18 and v7 are NOT touched (Pine is frozen by law; the bot side is his word).
  A result here is a finding to show him, never a change to anything that trades. "NO ROBUST PARAMETERS" is a
  valid result.

## 6. The test — fixed BEFORE any result is seen

His Quant Lab Law requires the method to be declared first; that is why this document has no "historical test
results" column yet. Every result below will be reported per study in the six fields he asked for.

- **Data:** Binance SPOT 1m klines from the public archive, checked against the archive's own checksums,
  aggregated here to M5, M15, H1, H4 so that every timeframe is the same trades. BTC, ETH, SOL separately.
- **Period:** 2020-09-01 to 2026-11-30 for all three (SOL's history starts 2020-08). **Search: 2020-09 to
  2025-08 (80 %). Final holdout: 2025-09 to 2026-11 (20 %), read once per study version, never again.**
- **No look-ahead:** at bar t a study sees only bars closed by t; a test asserts that adding later bars changes
  no earlier detection.
- **Fills:** Crypto Hunter's existing rules (a limit needs a trade through it; stop and target in one candle =
  AMBIGUOUS, counted and excluded), judged on 1m bars.
- **Costs:** 0.10 % fee each side + 0.05 % slippage + a stated spread assumption; every result also at double cost.
- **Cells:** asset × timeframe × trend (30-day return above +10 %, below −10 %, between) × volatility (daily ATR %
  above or below its own trailing one-year median) × weekday / weekend. **Under 20 cases in a cell: CANNOT SEPARATE.**
- **Baseline for the pattern studies (Wolfe, Elliott, Swing, Fibonacci, ZigZag):** random entries in the same
  direction, same asset, timeframe and regime, with the same stop and target sizes in ATR. A study must beat that
  out of sample, net of cost, or it has shown nothing.
- **Verdicts:** ROBUST · NOT ROBUST · CANNOT SEPARATE · NOT APPLICABLE · NOT WORTH THE COST. The number of
  variants tried is printed on every report.
- **PERP** (prices, funding as a holding cost, open interest) is a second pass, only if D3 is yes.

## 7. Phases

| | What | Touches production? |
|---|---|---|
| P0 | This document; his five answers | no |
| P1 | Research harness and the test of section 6, run away from the box; a report per study | no — no box, no table, no page |
| P2 | Studies that are measurements, or that passed, drawn in the Crypto Hunter terminal, display only, with source labels | a release; his "merge" and his update command |
| P3 | Plan cards with paper recording of every plan's life (new `ch_study_*` tables) | schema change; his word |
| P4 | Forward (paper) validation: 20 finished to leave LUCK, about 100 to judge | reading only |
| never | activating a strategy, automatic trading, anything to an executor | — |

His stability freeze to 6 January 2027 stands: P1 needs nothing from the box. P2 onward is after it, or by his order.

## 8. His decisions

- **D1.** Build in the Crypto Hunter terminal, the SignalMesh Terminal untouched (section 1)? My advice: yes.
- **D2.** Entry / SL / TP1 / TP2 cards for the eight setups; levels only for the four measurements (section 4)?
  My advice: yes.
- **D3.** Perpetual-futures data (prices, funding rate, open interest): include it, stored, with its own records?
  History exists from 2020, so it can be tested. Liquidations have no history and would be forward-only.
- **D4.** New tables for study plans and their outcomes (P3)?
- **D5.** Store 1m candles for the pairs studied (1,440 rows a day per pair), needed for M1 and Volume Profile?
- And his word to start P1.

**HIS ANSWERS, 25 Dec 2026 (his words):** "D1: YES. Build crypto studies exclusively in the separate Crypto Hunter
terminal. Do not modify the existing SignalMesh Terminal. D2: YES. Eight setup types can have Entry, SL, TP1 and TP2
cards. Four measurement studies show levels only. D3: YES. Include Binance USD-M perpetual data as a separate market,
with independent price, volume, funding and open-interest records. Do not mix it with SPOT. D4: YES. Create the
separate evidence tables needed to record study plans and their outcomes. D5: YES. Store Binance SPOT 1-minute
candles for BTC, ETH and SOL, with source, timestamps and integrity checks. APPROVAL: Start P1 only." With P1 he
asked for: configurable maker / taker fees; the Volume Profile approximation error measured against trade-level data
on a sample; actual perpetual funding timestamps; "No production changes. No database migrations on the live
application. No automatic trading. No executor changes. Do not activate any strategy. P1 approval does not approve
P2, P3 or P4. Return the research results for review before requesting further approval."

**How P1 is run (added to section 6, declared before any result):** inside the search period two segments, TRAIN
2020-09 to 2023-08 and VALIDATE 2023-09 to 2025-08. A variant is chosen on TRAIN only, by the t-statistic of its
net result against the matched random baseline (never by raw return). The verdict printed in a P1 report is
PROVISIONAL and comes from VALIDATE only. The final holdout (2025-09 to 2026-11) is read once per study, after the
code has been reviewed, and only then does a verdict stop being provisional.

## 9. NOT SEEN, NOT KNOWN

- No study has been run on real history: every "suitable" above for a setup is a statement about whether it CAN
  be tested, not that it works.
- His real Binance fee tier: NOT KNOWN; 0.10 % is the published standard rate.
- Whether the MT5 broker's BTC bars really break on Friday evening today: read in the Terminal's notes, NOT SEEN.
- Parity of the Brother Sniper recalculation with TradingView: not proven, by its own tests.
- The archive was read through Binance's own storage address; the app on the box has never read it.
