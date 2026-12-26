# Strategy trend-pullback-v1 (plan 5.11) — P1 offline report

Generated 2026-12-26T17:52:04Z · version `p1-strat-v1` · run wall-clock 1.0 s · market SPOT · venue Binance · source data.binance.vision 1m klines.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/trend_pullback.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 6 asset x timeframe combinations the PROVISIONAL verdicts are: CANNOT SEPARATE: 1, NOT ROBUST: 5. See section 7.

## 2. Required data source

Binance SPOT 1m klines, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance spot's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

Ported from the SignalMesh Terminal `strategies.py` (commit ae89d33); a test compares every plan with the Terminal's own function on seeded bars. The Terminal runs it on these timeframes only, and so does this study. **One variant: tested as it is, nothing searched.** A ZONE plan is judged as a LIMIT at the NEAR edge of its zone (maker fee), cancelled when a bar of the study timeframe closes beyond the stop before the fill. The Terminal's own scoring has no fees; this one charges them.

- **Setup:** a zigzag-v2 leg that ends in a HH from a HL (or a LL from a LH), with the daily EMA 50 above (below) the daily EMA 200 on UTC-day closes completed before the bar, and a pivot the leg broke lying within 0.5 ATR of the leg's 61.8 % retracement.
- **Plan:** zone = the 61.8 % level and 0.1 ATR beyond it; stop = the leg's start ∓ 0.5 ATR; TP1 = the leg's end; TP2 = 127.2 % of the leg; 60 bars. Skipped when the bar already closed through the zone.
- **Declared difference:** the Terminal's daily bars are the broker's days; here they are UTC days, and the EMA has run since 2020-09-01, so no plan exists before 200 UTC days are closed (2021-03).

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL|; cost = fee in (10 bps maker for a limit, 10 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `version` | why |
|---|---|---|---|
| BTC | H1 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | H4 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | H1 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | H4 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | H1 | v1 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.59 |
| SOL | H4 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 1 (v1); combinations (asset x timeframe) tested: 6; variant runs in total: 6. If nothing here had any edge, a 5 % test over 6 combinations would still pass about **0.30** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | H1 | v1 **selected** | 65 | 0 | 23.1 % | -0.097 [-0.380, +0.202] | -0.222 [-0.510, +0.084] | -0.347 [-0.633, -0.047] | -0.107 | -0.115 [-0.412, +0.178] | -0.83 |
| BTC | H4 | v1 **selected** | 17 | 0 | 23.5 % | -0.568 [-1.000, -0.056] | -0.625 [-1.046, -0.150] | -0.683 [-1.083, -0.183] | +0.054 | -0.679 [-1.090, -0.159] | -2.86 |
| ETH | H1 | v1 **selected** | 56 | 0 | 25.0 % | -0.227 [-0.584, +0.116] | -0.321 [-0.687, +0.059] | -0.414 [-0.786, -0.068] | -0.088 | -0.233 [-0.556, +0.134] | -1.61 |
| ETH | H4 | v1 **selected** | 12 | 0 | 41.7 % | +0.142 [-0.826, +0.933] | +0.084 [-0.878, +0.843] | +0.027 [-0.952, +0.824] | +0.056 | +0.028 [-0.885, +0.725] | +0.08 |
| SOL | H1 | v1 **selected** | 62 | 0 | 25.8 % | +0.067 [-0.201, +0.367] | +0.003 [-0.283, +0.295] | -0.061 [-0.344, +0.226] | -0.075 | +0.078 [-0.189, +0.346] | +0.59 |
| SOL | H4 | v1 **selected** | 15 | 0 | 40.0 % | -0.095 [-0.590, +0.446] | -0.131 [-0.605, +0.444] | -0.167 [-0.662, +0.346] | +0.039 | -0.170 [-0.683, +0.353] | -0.66 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | H1 | v1 | 42 | 0 | 38.1 % | -0.019 [-0.399, +0.351] | -0.186 [-0.559, +0.173] | -0.353 [-0.716, +0.026] | -0.086 | -0.100 [-0.487, +0.285] | -0.51 |
| BTC | H4 | v1 | 24 | 0 | 37.5 % | -0.155 [-0.546, +0.257] | -0.230 [-0.607, +0.199] | -0.304 [-0.698, +0.093] | +0.187 | -0.417 [-0.826, +0.015] | -1.62 |
| ETH | H1 | v1 | 47 | 0 | 44.7 % | +0.160 [-0.192, +0.527] | +0.039 [-0.326, +0.389] | -0.081 [-0.421, +0.272] | -0.076 | +0.116 [-0.227, +0.457] | +0.69 |
| ETH | H4 | v1 | 10 | 0 | 10.0 % | -0.083 [-0.620, +0.473] | -0.133 [-0.681, +0.409] | -0.182 [-0.755, +0.363] | -0.141 | +0.008 [-0.538, +0.603] | +0.03 |
| SOL | H1 | v1 | 51 | 1 | 21.6 % | -0.261 [-0.556, +0.072] | -0.333 [-0.653, -0.023] | -0.406 [-0.711, -0.107] | +0.023 | -0.356 [-0.686, -0.046] | -2.36 |
| SOL | H4 | v1 | 21 | 0 | 52.4 % | +0.452 [-0.220, +1.013] | +0.418 [-0.246, +0.972] | +0.384 [-0.304, +0.895] | -0.043 | +0.461 [-0.145, +0.953] | +1.85 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | H1 | TRAIN | 82 | 17 | 0 | 0 | 31 | 13 | 21 | 0 | 0 | 0.105 | 2.77 |
| BTC | H1 | VALIDATE | 78 | 36 | 0 | 0 | 24 | 12 | 6 | 0 | 0 | 0.141 | 2.68 |
| BTC | H4 | TRAIN | 19 | 1 | 0 | 0 | 14 | 2 | 1 | 0 | 1 | 0.052 | 2.57 |
| BTC | H4 | VALIDATE | 27 | 3 | 0 | 0 | 14 | 5 | 5 | 0 | 0 | 0.057 | 2.75 |
| ETH | H1 | TRAIN | 97 | 40 | 0 | 0 | 34 | 11 | 11 | 0 | 1 | 0.086 | 2.56 |
| ETH | H1 | VALIDATE | 73 | 26 | 0 | 0 | 18 | 16 | 13 | 0 | 0 | 0.106 | 2.60 |
| ETH | H4 | TRAIN | 14 | 0 | 0 | 0 | 6 | 4 | 2 | 2 | 0 | 0.050 | 2.47 |
| ETH | H4 | VALIDATE | 21 | 11 | 0 | 0 | 4 | 1 | 5 | 0 | 0 | 0.048 | 3.22 |
| SOL | H1 | TRAIN | 93 | 31 | 0 | 0 | 26 | 13 | 23 | 0 | 0 | 0.055 | 2.87 |
| SOL | H1 | VALIDATE | 81 | 29 | 0 | 1 | 29 | 7 | 15 | 0 | 0 | 0.069 | 2.77 |
| SOL | H4 | TRAIN | 21 | 5 | 0 | 0 | 7 | 3 | 5 | 1 | 0 | 0.032 | 2.69 |
| SOL | H4 | VALIDATE | 33 | 10 | 0 | 0 | 7 | 8 | 6 | 0 | 2 | 0.034 | 2.81 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | H1 | TRAIN | 65 | 0 | 0 | -0.097 | -0.097 | -0.097 | -0.222 | -0.222 | -0.222 |
| BTC | H1 | VALIDATE | 42 | 0 | 0 | -0.019 | -0.019 | -0.019 | -0.186 | -0.186 | -0.186 |
| BTC | H4 | TRAIN | 17 | 0 | 0 | -0.568 | -0.568 | -0.568 | -0.625 | -0.625 | -0.625 |
| BTC | H4 | VALIDATE | 24 | 0 | 0 | -0.155 | -0.155 | -0.155 | -0.230 | -0.230 | -0.230 |
| ETH | H1 | TRAIN | 56 | 0 | 0 | -0.227 | -0.227 | -0.227 | -0.321 | -0.321 | -0.321 |
| ETH | H1 | VALIDATE | 47 | 0 | 0 | +0.160 | +0.160 | +0.160 | +0.039 | +0.039 | +0.039 |
| ETH | H4 | TRAIN | 12 | 0 | 0 | +0.142 | +0.142 | +0.142 | +0.084 | +0.084 | +0.084 |
| ETH | H4 | VALIDATE | 10 | 0 | 0 | -0.083 | -0.083 | -0.083 | -0.133 | -0.133 | -0.133 |
| SOL | H1 | TRAIN | 62 | 0 | 0 | +0.067 | +0.067 | +0.067 | +0.003 | +0.003 | +0.003 |
| SOL | H1 | VALIDATE | 51 | 1 | 1 | -0.261 | -0.275 | -0.275 | -0.333 | -0.347 | -0.347 |
| SOL | H4 | TRAIN | 15 | 0 | 0 | -0.095 | -0.095 | -0.095 | -0.131 | -0.131 | -0.131 |
| SOL | H4 | VALIDATE | 21 | 0 | 0 | +0.452 | +0.452 | +0.452 | +0.418 | +0.418 | +0.418 |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | H1 | TRAIN | -0.097 | +0.026 | -0.123 [-0.421, +0.178] | +0.125 | +0.133 |
| BTC | H1 | VALIDATE | -0.019 | +0.077 | -0.096 [-0.502, +0.279] | +0.167 | +0.163 |
| BTC | H4 | TRAIN | -0.568 | +0.119 | -0.687 [-1.108, -0.139] | +0.057 | +0.065 |
| BTC | H4 | VALIDATE | -0.155 | +0.260 | -0.415 [-0.814, -0.003] | +0.074 | +0.073 |
| ETH | H1 | TRAIN | -0.227 | +0.024 | -0.251 [-0.580, +0.089] | +0.094 | +0.112 |
| ETH | H1 | VALIDATE | +0.160 | +0.054 | +0.106 [-0.241, +0.442] | +0.121 | +0.130 |
| ETH | H4 | TRAIN | +0.142 | +0.117 | +0.024 [-0.843, +0.784] | +0.057 | +0.062 |
| ETH | H4 | VALIDATE | -0.083 | -0.094 | +0.011 [-0.514, +0.597] | +0.049 | +0.046 |
| SOL | H1 | TRAIN | +0.067 | -0.006 | +0.072 [-0.195, +0.347] | +0.064 | +0.070 |
| SOL | H1 | VALIDATE | -0.261 | +0.098 | -0.359 [-0.695, -0.021] | +0.073 | +0.075 |
| SOL | H4 | TRAIN | -0.095 | +0.075 | -0.170 [-0.674, +0.349] | +0.036 | +0.036 |
| SOL | H4 | VALIDATE | +0.452 | -0.005 | +0.457 [-0.184, +0.970] | +0.034 | +0.038 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ |
|---|---|---|---|---|---|
| BTC | H1 | 6493 | 5000 | 32 | 0 |
| BTC | H4 | 1623 | 1623 | 10 | 0 |
| ETH | H1 | 6493 | 5000 | 43 | 0 |
| ETH | H4 | 1623 | 1623 | 7 | 0 |
| SOL | H1 | 6039 | 5000 | 30 | 0 |
| SOL | H4 | 1509 | 1510 | 10 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | H1 | DOWN/HIGH/WEEKDAY | 2 | -1.000 | -1.119 | — | -1.251 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKEND | 1 | -1.000 | -1.125 | — | -0.924 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 10 | -0.110 | -0.241 | — | -0.053 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKEND | 1 | +0.572 | +0.433 | — | +0.570 | CANNOT SEPARATE |
| BTC | H1 | FLAT/LOW/WEEKDAY | 12 | -0.215 | -0.398 | — | -0.287 | CANNOT SEPARATE |
| BTC | H1 | FLAT/LOW/WEEKEND | 1 | +1.645 | +1.226 | — | +1.020 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKDAY | 6 | +0.310 | +0.145 | — | +0.279 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKEND | 2 | +1.654 | +1.376 | — | +0.946 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKDAY | 6 | -0.500 | -0.637 | — | -0.661 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKEND | 1 | +1.497 | +1.285 | — | +1.999 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKDAY | 1 | -1.000 | -1.084 | — | -1.694 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKDAY | 7 | +0.158 | +0.084 | — | +0.290 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKDAY | 3 | -1.000 | -1.135 | — | -1.228 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKDAY | 5 | -0.507 | -0.561 | — | -0.691 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKEND | 1 | -1.000 | -1.059 | — | -2.290 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKDAY | 4 | +0.327 | +0.277 | — | -0.097 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKEND | 3 | +0.463 | +0.382 | — | -0.176 | CANNOT SEPARATE |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 7 | -0.151 | -0.232 | — | -0.210 | CANNOT SEPARATE |
| ETH | H1 | DOWN/HIGH/WEEKEND | 2 | -0.759 | -0.841 | — | -0.622 | CANNOT SEPARATE |
| ETH | H1 | DOWN/LOW/WEEKDAY | 1 | -0.778 | -0.923 | — | -0.627 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 5 | +0.060 | -0.061 | — | +0.118 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKEND | 3 | -0.256 | -0.377 | — | -0.197 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKDAY | 9 | +0.498 | +0.347 | — | +0.449 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKEND | 2 | +1.636 | +1.289 | — | +1.627 | CANNOT SEPARATE |
| ETH | H1 | UP/HIGH/WEEKDAY | 8 | -0.286 | -0.372 | — | -0.253 | CANNOT SEPARATE |
| ETH | H1 | UP/HIGH/WEEKEND | 1 | -1.000 | -1.051 | — | -0.900 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKDAY | 8 | +0.654 | +0.547 | — | +0.438 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKEND | 1 | +1.642 | +1.467 | — | +0.898 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKDAY | 3 | +0.663 | +0.613 | — | +0.893 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKEND | 1 | +0.472 | +0.440 | — | +0.281 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKDAY | 1 | -1.000 | -1.066 | — | -0.122 | CANNOT SEPARATE |
| ETH | H4 | UP/HIGH/WEEKDAY | 3 | -1.000 | -1.054 | — | -0.901 | CANNOT SEPARATE |
| ETH | H4 | UP/HIGH/WEEKEND | 1 | +0.164 | +0.133 | — | -0.327 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKDAY | 1 | +0.542 | +0.491 | — | +0.272 | CANNOT SEPARATE |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 5 | -0.787 | -0.842 | — | -0.841 | CANNOT SEPARATE |
| SOL | H1 | DOWN/HIGH/WEEKEND | 2 | -1.000 | -1.048 | — | -0.746 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKDAY | 6 | -0.476 | -0.565 | — | -0.459 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 2 | -1.000 | -1.081 | — | -1.046 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKEND | 3 | +0.633 | +0.564 | — | +0.277 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKDAY | 4 | +1.086 | +1.011 | — | +0.808 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKEND | 2 | +0.159 | +0.082 | — | -0.054 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKDAY | 11 | -0.494 | -0.551 | — | -0.636 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKEND | 2 | -0.269 | -0.341 | — | -0.077 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKDAY | 11 | -0.121 | -0.209 | — | -0.241 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKEND | 3 | -0.587 | -0.661 | — | -0.586 | CANNOT SEPARATE |
| SOL | H4 | DOWN/HIGH/WEEKDAY | 3 | -0.790 | -0.818 | — | -0.390 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKEND | 1 | -1.000 | -1.057 | — | -0.181 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKEND | 3 | -0.487 | -0.523 | — | -0.692 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKDAY | 11 | +0.923 | +0.888 | — | +0.824 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKEND | 3 | +1.390 | +1.363 | — | +1.345 | CANNOT SEPARATE |

## 6. Known limits

- **None of the Terminal's strategies is validated even on MT5 data** (its own code says NOT PROVEN); this is their first test with fees.
- One variant and the Terminal's own timeframes: 3 assets x the timeframes shown. Nothing was selected, so TRAIN is a second sample rather than a training set; the verdict still reads VALIDATE only.
- A plan the Terminal marks not recordable (made in the first bars of a loaded series) is left out here too; here "loaded series" is a contiguous run of complete bars.
- Daily and 4h context is built on the UTC grid from Binance bars; the Terminal's is the broker's. No result here says anything about the MT5 version.
- **Spread is an ASSUMPTION** (BTC 1 bp, ETH 1 bp, SOL 2 bps), not a measurement: the kline archive holds no order book. Fees are the published standard 0.10 % maker / 0.10 % taker; the owner's real tier is NOT KNOWN. Slippage 5 bps per round trip is an assumption too.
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
| BTC | H1 | v1 | 42 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.096 [-0.502, +0.279]) |
| BTC | H4 | v1 | 24 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | real gross BELOW the twins' (-0.415, upper bound -0.003) |
| ETH | H1 | v1 | 47 | **NOT ROBUST** | THIN: under 100, not enough to judge | net x1 lower bound <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.106 [-0.241, +0.442]) |
| ETH | H4 | v1 | 10 | **CANNOT SEPARATE** |  | n = 10 < 20 | not different from the twins' (+0.011 [-0.514, +0.597]) |
| SOL | H1 | v1 | 51 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | real gross BELOW the twins' (-0.359, upper bound -0.021) |
| SOL | H4 | v1 | 21 | **NOT ROBUST** | THIN: under 100, not enough to judge | net x1 lower bound <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.457 [-0.184, +0.970]) |

Chance alone at 5 % over 6 combinations: about 0.30 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
