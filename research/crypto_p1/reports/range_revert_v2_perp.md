# Strategy range-revert, NEW VERSION v2 for a 24/7 market (plan 5.11) — P1 offline report — USD-M PERPETUAL

Generated 2026-12-26T17:52:30Z · version `p1-strat-perp-v1` · run wall-clock 1.1 s · market PERP · venue Binance · source data.binance.vision USD-M futures 1m klines + fundingRate.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/range_revert_v2_perp.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 3 asset x timeframe combinations the PROVISIONAL verdicts are: NOT ROBUST: 3. See section 7.

## 2. Required data source

Binance USD-M PERPETUAL 1m klines and the funding-rate history, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance's USD-M perpetual's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

A NEW VERSION, declared in plan 5.11 before any result: range-revert-v1 finds the week by a gap of 24 hours, which a 24/7 market never has (it could never fire), and weights by tick volume. **v2 changes two things and nothing else:** the week's anchor is Monday 00:00 UTC, and the VWAP weights are the exchange's base volume (a bar with no trade weighs nothing). A test shows v2 gives v1's plans exactly on bars whose only 24-hour gap ends on a Monday 00:00. **One variant, nothing searched.** 1h only, as v1.

- **Setup:** from the tenth bar of the UTC week, with the 4h ADX(14, simple-mean form) of the last CLOSED 4h bar under 22: the previous bar traded at or beyond the ±2 SD band of the week's anchored VWAP with RSI(14) under 30 / over 70, and this bar closed back inside the band.
- **Plan:** entry at that close (judged as a MARKET fill at the next 1m open); stop = the two bars' extreme ∓ 0.75 ATR; TP1 = the VWAP; TP2 = the VWAP ± 1 SD; 24 bars.
- **Declared:** the VWAP is v1's arithmetic (typical price of the 1h bar x volume), not the exact quote / base sum; `reports/volume.md` measures the difference (median under 1 bp on a UTC week). A week whose Monday 00:00 bar is not in a contiguous run of complete bars has no anchor and no plan.

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL| − funding; cost = fee in (2 bps maker for a limit, 5 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `version` | why |
|---|---|---|---|
| BTC | H1 | v2 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.24 |
| ETH | H1 | v2 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 2.70 |
| SOL | H1 | v2 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 1 (v2); combinations (asset x timeframe) tested: 3; variant runs in total: 3. If nothing here had any edge, a 5 % test over 3 combinations would still pass about **0.15** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | H1 | v2 **selected** | 156 | 0 | 35.9 % | +0.122 [-0.159, +0.405] | +0.012 [-0.256, +0.339] | -0.096 [-0.384, +0.227] | -0.129 | +0.142 [-0.158, +0.483] | +1.24 |
| ETH | H1 | v2 **selected** | 202 | 0 | 40.1 % | +0.314 [+0.030, +0.631] | +0.238 [-0.063, +0.550] | +0.155 [-0.139, +0.475] | -0.060 | +0.298 [-0.028, +0.640] | +2.70 |
| SOL | H1 | v2 **selected** | 133 | 0 | 28.6 % | -0.199 [-0.421, +0.079] | -0.260 [-0.484, +0.001] | -0.322 [-0.558, -0.054] | -0.039 | -0.221 [-0.460, +0.050] | -2.04 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | H1 | v2 | 75 | 0 | 22.7 % | -0.298 [-0.552, -0.041] | -0.438 [-0.702, -0.167] | -0.576 [-0.847, -0.315] | -0.097 | -0.341 [-0.609, -0.086] | -3.16 |
| ETH | H1 | v2 | 77 | 0 | 33.8 % | +0.167 [-0.234, +0.620] | +0.082 [-0.295, +0.523] | -0.010 [-0.423, +0.447] | -0.108 | +0.190 [-0.219, +0.677] | +1.22 |
| SOL | H1 | v2 | 99 | 0 | 15.2 % | -0.444 [-0.635, -0.234] | -0.517 [-0.707, -0.306] | -0.594 [-0.786, -0.376] | -0.078 | -0.439 [-0.623, -0.222] | -4.60 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | H1 | TRAIN | 156 | 0 | 0 | 0 | 73 | 34 | 49 | 0 | 0 | 0.097 | 1.79 |
| BTC | H1 | VALIDATE | 75 | 0 | 0 | 0 | 41 | 6 | 28 | 0 | 0 | 0.130 | 1.73 |
| ETH | H1 | TRAIN | 202 | 0 | 0 | 0 | 85 | 47 | 70 | 0 | 0 | 0.076 | 1.81 |
| ETH | H1 | VALIDATE | 77 | 0 | 0 | 0 | 34 | 16 | 27 | 0 | 0 | 0.077 | 1.86 |
| SOL | H1 | TRAIN | 133 | 0 | 0 | 0 | 78 | 16 | 39 | 0 | 0 | 0.057 | 1.87 |
| SOL | H1 | VALIDATE | 99 | 0 | 0 | 0 | 64 | 4 | 31 | 0 | 0 | 0.070 | 1.83 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | H1 | TRAIN | 156 | 0 | 0 | +0.122 | +0.122 | +0.122 | +0.012 | +0.012 | +0.012 |
| BTC | H1 | VALIDATE | 75 | 0 | 0 | -0.298 | -0.298 | -0.298 | -0.438 | -0.438 | -0.438 |
| ETH | H1 | TRAIN | 202 | 0 | 0 | +0.314 | +0.314 | +0.314 | +0.238 | +0.238 | +0.238 |
| ETH | H1 | VALIDATE | 77 | 0 | 0 | +0.167 | +0.167 | +0.167 | +0.082 | +0.082 | +0.082 |
| SOL | H1 | TRAIN | 133 | 0 | 0 | -0.199 | -0.199 | -0.199 | -0.260 | -0.260 | -0.260 |
| SOL | H1 | VALIDATE | 99 | 0 | 0 | -0.444 | -0.444 | -0.444 | -0.517 | -0.517 | -0.517 |

### 5.3f Funding (selected variant): the holding cost inside net R

| asset | tf | segment | mean funding in R (+ = paid) | settlements per trade | trades that met a settlement |
|---|---|---|---|---|---|
| BTC | H1 | TRAIN | +0.0007 | 1.65 | 81.4 % |
| BTC | H1 | VALIDATE | +0.0027 | 1.76 | 76.0 % |
| ETH | H1 | TRAIN | -0.0078 | 1.66 | 77.7 % |
| ETH | H1 | VALIDATE | -0.0070 | 1.75 | 80.5 % |
| SOL | H1 | TRAIN | -0.0011 | 1.57 | 82.7 % |
| SOL | H1 | VALIDATE | -0.0039 | 1.46 | 71.7 % |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | H1 | TRAIN | +0.122 | -0.016 | +0.138 [-0.149, +0.465] | +0.109 | +0.113 |
| BTC | H1 | VALIDATE | -0.298 | +0.047 | -0.345 [-0.609, -0.072] | +0.141 | +0.144 |
| ETH | H1 | TRAIN | +0.314 | +0.029 | +0.285 [-0.032, +0.626] | +0.076 | +0.089 |
| ETH | H1 | VALIDATE | +0.167 | -0.016 | +0.183 [-0.256, +0.673] | +0.085 | +0.092 |
| SOL | H1 | TRAIN | -0.199 | +0.023 | -0.222 [-0.454, +0.064] | +0.061 | +0.062 |
| SOL | H1 | VALIDATE | -0.444 | -0.001 | -0.442 [-0.621, -0.229] | +0.073 | +0.076 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ |
|---|---|---|---|---|---|
| BTC | H1 | 13140 | 5000 | 92 | 0 |
| ETH | H1 | 13140 | 5000 | 111 | 0 |
| SOL | H1 | 6356 | 5000 | 33 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | H1 | DOWN/HIGH/WEEKDAY | 10 | -0.146 | -0.293 | — | -0.127 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKEND | 1 | -1.000 | -1.199 | — | -0.763 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 11 | -0.386 | -0.493 | — | -0.451 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKEND | 5 | -0.870 | -1.027 | — | -0.771 | CANNOT SEPARATE |
| BTC | H1 | FLAT/LOW/WEEKDAY | 26 | -0.342 | -0.509 | [-0.967, -0.016] | -0.428 | THIN (under 100) |
| BTC | H1 | FLAT/LOW/WEEKEND | 2 | -1.000 | -1.095 | — | -0.987 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKDAY | 8 | -0.274 | -0.373 | — | -0.325 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKDAY | 10 | +0.224 | +0.093 | — | +0.185 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKEND | 2 | -0.225 | -0.348 | — | -0.445 | CANNOT SEPARATE |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 9 | +0.225 | +0.144 | — | +0.251 | CANNOT SEPARATE |
| ETH | H1 | DOWN/HIGH/WEEKEND | 2 | +1.836 | +1.758 | — | +2.523 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 19 | +0.788 | +0.701 | — | +0.853 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKDAY | 5 | -0.496 | -0.670 | — | -0.387 | CANNOT SEPARATE |
| ETH | H1 | UP/HIGH/WEEKDAY | 34 | -0.208 | -0.283 | [-0.770, +0.304] | -0.258 | THIN (under 100) |
| ETH | H1 | UP/LOW/WEEKDAY | 8 | +0.218 | +0.144 | — | +0.227 | CANNOT SEPARATE |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 13 | -0.435 | -0.494 | — | -0.525 | CANNOT SEPARATE |
| SOL | H1 | DOWN/HIGH/WEEKEND | 6 | -0.393 | -0.465 | — | -0.439 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKDAY | 2 | -0.685 | -0.789 | — | -0.564 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKEND | 2 | -0.230 | -0.323 | — | -0.711 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 4 | -0.842 | -0.919 | — | -0.817 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKEND | 4 | -0.997 | -1.107 | — | -0.725 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKDAY | 7 | -0.279 | -0.380 | — | -0.312 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKEND | 2 | +0.264 | +0.163 | — | +0.482 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKDAY | 25 | -0.466 | -0.519 | [-0.927, +0.206] | -0.469 | THIN (under 100) |
| SOL | H1 | UP/LOW/WEEKDAY | 28 | -0.340 | -0.407 | [-0.755, -0.000] | -0.316 | THIN (under 100) |
| SOL | H1 | UP/LOW/WEEKEND | 6 | -0.689 | -0.821 | — | -0.586 | CANNOT SEPARATE |

## 6. Known limits

- **None of the Terminal's strategies is validated even on MT5 data** (its own code says NOT PROVEN); this is their first test with fees.
- One variant and the Terminal's own timeframes: 3 assets x the timeframes shown. Nothing was selected, so TRAIN is a second sample rather than a training set; the verdict still reads VALIDATE only.
- A plan the Terminal marks not recordable (made in the first bars of a loaded series) is left out here too; here "loaded series" is a contiguous run of complete bars.
- Daily and 4h context is built on the UTC grid from Binance bars; the Terminal's is the broker's. No result here says anything about the MT5 version.
- **PERP is another market than SPOT**: its own prices, its own volume, its own fees. No SPOT number is used here and none of these belongs in a SPOT table.
- **Perpetual fees are an ASSUMPTION**: Binance's published standard USD-M rates (maker 0.02 %, taker 0.05 %); the owner's real tier is NOT KNOWN.
- **Funding** is charged at the archive's own settlement timestamps (a position filled in an earlier minute and still open at the settlement pays or receives rate x notional). The notional is the 1m OPEN of the settlement minute: the archive holds no mark price, so this differs from Binance's own figure by (mark − last) at that second. Funding is charged once (not doubled in the x2 column).
- **Liquidation, margin and leverage are NOT modelled**: R is the price distance to the stop, as on SPOT.
- **SOL perpetual:** first bar 2020-09-14 and two holes of whole days (2022-02-26, 3 days; 2022-04-01, 2 days) in the archive; bars across them are incomplete and plans alive across them are BREAK.
- **Spread is an ASSUMPTION** (BTC 1 bp, ETH 1 bp, SOL 2 bps), not a measurement: the kline archive holds no order book. Fees: see the perpetual's own line above; the owner's real tier is NOT KNOWN. Slippage 5 bps per round trip is an assumption too.
- **Fills are simulated from 1m OHLC.** A LIMIT needs a trade strictly through it (the scanner asks for one tick; no historical tick table exists here); a STOP fills on a touch, at the open when the minute opened beyond it. Queue position, partial fills and the real book are NOT modelled.
- **Exit rule = the scanner's own (cryptohunter/signals.py):** TP1 is a marker only; the whole position leaves at TP2 or at the stop; the stop is never moved; a trade still open at the horizon is marked to the last 1m close (EXPIRED, counted in R). No half-off at TP1.
- **AMBIGUOUS** (the entry bar also reached the stop; or stop and a target inside one 1m bar) is counted and excluded from R, as the scanner does. In the bar that fills a LIMIT / STOP a target does not count.
- **Intervals are a CLUSTER bootstrap by UTC week** of the setup (2000 resamples, seeded), chosen because plans overlap in time; this is the stricter reading of "bootstrap 95 % interval". Dependence longer than a week (H4 horizons run for days) is NOT removed, so H4 intervals are still too narrow by an unknown amount.
- **Baseline:** 20 random bars per real trade from the same asset, timeframe, segment (TRAIN or VALIDATE) and regime cell, same direction / entry type / horizon, same distances in ATR(14, Wilder) units. Random plans that do not fill are dropped, as unfilled real plans are. The baseline does not hold the HOUR of day fixed.
- **"real − baseline" in net R is not purely directional.** The random twin's stop is scaled by the ATR at its own bar; setups that cluster at high-ATR moments pay fewer R of cost than their twins. Table 5.3b shows the difference before costs. The selection statistic (declared before any result) is the NET difference and was not changed after this was seen.
- **The fill model itself moves gross R a little** on the smallest timeframes: an order is filled at exactly its trigger price although price has already stepped past it. `reports/fill_engine_null_check.md` runs the same code on a synthetic random walk (no edge by construction) and shows the sign: positive for STOP entries, negative for LIMIT entries. A gross R that the random twins share is that, not an edge.
- **Segment rule (stricter than the brief):** a plan whose horizon runs past the end of its segment is CENSORED — no TRAIN result uses VALIDATE prices and no VALIDATE result needs the holdout.
- **Volatility regime is UNKNOWN for the first 378 days** (2020-09-01 .. 2021-09-13: a year of daily ATR % does not exist yet) and trend for the first 31 days; those trades are their own cell. Daily bars for the regime labels use the minutes that exist on days with an exchange halt (labels only; no study bar is built across a missing minute).
- **Holes:** a timeframe bar containing a missing minute is incomplete; detectors restart after it (with their warm-up) and a plan alive across a missing minute is a BREAK (no result).
- **n under 100 is THIN** (Evidence Law); under 20 is CANNOT SEPARATE. A PROVISIONAL verdict is from VALIDATE only and is not a statement about the holdout.

## 7. PROVISIONAL verdict per asset × timeframe

From VALIDATE only, for the TRAIN-selected variant. ROBUST (provisional) needs ALL of: net mean R > 0 with its 95 % lower bound > 0 at cost x1; net mean R > 0 at cost x2; real − baseline lower bound > 0. NOT WORTH THE COST: gross lower bound > 0 but net x1 ≤ 0. n < 20: CANNOT SEPARATE. 20 ≤ n < 100: THIN — under 100, not enough to judge.

| asset | tf | `version` | n (VALIDATE) | verdict | flag | why | gross R: real vs random twins (diagnostic) |
|---|---|---|---|---|---|---|---|
| BTC | H1 | v2 | 75 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | real gross BELOW the twins' (-0.345, upper bound -0.072) |
| ETH | H1 | v2 | 77 | **NOT ROBUST** | THIN: under 100, not enough to judge | net x1 lower bound <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.183 [-0.256, +0.673]) |
| SOL | H1 | v2 | 99 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | real gross BELOW the twins' (-0.442, upper bound -0.229) |

Chance alone at 5 % over 3 combinations: about 0.15 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
