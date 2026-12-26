# Strategy trend-pullback-v1 (plan 5.11) — P1 offline report — USD-M PERPETUAL

Generated 2026-12-26T17:52:05Z · version `p1-strat-perp-v1` · run wall-clock 1.0 s · market PERP · venue Binance · source data.binance.vision USD-M futures 1m klines + fundingRate.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/trend_pullback_perp.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 6 asset x timeframe combinations the PROVISIONAL verdicts are: CANNOT SEPARATE: 1, NOT ROBUST: 5. See section 7.

## 2. Required data source

Binance USD-M PERPETUAL 1m klines and the funding-rate history, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance's USD-M perpetual's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

Ported from the SignalMesh Terminal `strategies.py` (commit ae89d33); a test compares every plan with the Terminal's own function on seeded bars. The Terminal runs it on these timeframes only, and so does this study. **One variant: tested as it is, nothing searched.** A ZONE plan is judged as a LIMIT at the NEAR edge of its zone (maker fee), cancelled when a bar of the study timeframe closes beyond the stop before the fill. The Terminal's own scoring has no fees; this one charges them.

- **Setup:** a zigzag-v2 leg that ends in a HH from a HL (or a LL from a LH), with the daily EMA 50 above (below) the daily EMA 200 on UTC-day closes completed before the bar, and a pivot the leg broke lying within 0.5 ATR of the leg's 61.8 % retracement.
- **Plan:** zone = the 61.8 % level and 0.1 ATR beyond it; stop = the leg's start ∓ 0.5 ATR; TP1 = the leg's end; TP2 = 127.2 % of the leg; 60 bars. Skipped when the bar already closed through the zone.
- **Declared difference:** the Terminal's daily bars are the broker's days; here they are UTC days, and the EMA has run since 2020-09-01, so no plan exists before 200 UTC days are closed (2021-03).

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL| − funding; cost = fee in (2 bps maker for a limit, 5 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `version` | why |
|---|---|---|---|
| BTC | H1 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | H4 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | H1 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | H4 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | H1 | v1 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.08 |
| SOL | H4 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 1 (v1); combinations (asset x timeframe) tested: 6; variant runs in total: 6. If nothing here had any edge, a 5 % test over 6 combinations would still pass about **0.30** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | H1 | v1 **selected** | 67 | 0 | 23.9 % | -0.166 [-0.446, +0.152] | -0.228 [-0.539, +0.087] | -0.285 [-0.575, +0.033] | -0.052 | -0.176 [-0.473, +0.119] | -1.29 |
| BTC | H4 | v1 **selected** | 19 | 0 | 21.1 % | -0.474 [-0.832, -0.114] | -0.500 [-0.858, -0.149] | -0.527 [-0.901, -0.149] | +0.071 | -0.571 [-1.025, -0.157] | -2.38 |
| ETH | H1 | v1 **selected** | 66 | 0 | 28.8 % | -0.098 [-0.436, +0.192] | -0.151 [-0.459, +0.159] | -0.196 [-0.515, +0.119] | -0.071 | -0.080 [-0.353, +0.197] | -0.59 |
| ETH | H4 | v1 **selected** | 20 | 0 | 40.0 % | -0.031 [-0.698, +0.607] | -0.059 [-0.708, +0.579] | -0.083 [-0.728, +0.529] | +0.072 | -0.131 [-0.785, +0.511] | -0.44 |
| SOL | H1 | v1 **selected** | 60 | 0 | 25.0 % | +0.100 [-0.191, +0.392] | +0.065 [-0.232, +0.356] | +0.035 [-0.266, +0.346] | +0.053 | +0.012 [-0.296, +0.323] | +0.08 |
| SOL | H4 | v1 **selected** | 18 | 0 | 33.3 % | -0.208 [-0.660, +0.279] | -0.233 [-0.681, +0.250] | -0.251 [-0.700, +0.257] | -0.025 | -0.208 [-0.702, +0.326] | -0.77 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | H1 | v1 | 47 | 0 | 29.8 % | -0.159 [-0.494, +0.174] | -0.246 [-0.562, +0.071] | -0.321 [-0.644, -0.017] | -0.020 | -0.225 [-0.570, +0.112] | -1.25 |
| BTC | H4 | v1 | 20 | 0 | 20.0 % | -0.223 [-0.658, +0.263] | -0.278 [-0.707, +0.210] | -0.314 [-0.762, +0.169] | +0.184 | -0.463 [-0.863, -0.046] | -1.92 |
| ETH | H1 | v1 | 53 | 0 | 41.5 % | +0.102 [-0.233, +0.420] | +0.042 [-0.293, +0.356] | -0.012 [-0.336, +0.298] | +0.021 | +0.021 [-0.315, +0.357] | +0.13 |
| ETH | H4 | v1 | 13 | 0 | 23.1 % | -0.155 [-0.623, +0.297] | -0.198 [-0.641, +0.234] | -0.228 [-0.686, +0.215] | -0.171 | -0.027 [-0.612, +0.467] | -0.09 |
| SOL | H1 | v1 | 54 | 1 | 25.9 % | -0.120 [-0.449, +0.207] | -0.161 [-0.509, +0.176] | -0.196 [-0.522, +0.138] | +0.033 | -0.194 [-0.514, +0.117] | -1.35 |
| SOL | H4 | v1 | 22 | 0 | 54.5 % | +0.514 [-0.162, +1.026] | +0.486 [-0.219, +1.000] | +0.471 [-0.202, +1.007] | -0.021 | +0.507 [-0.140, +0.999] | +2.08 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | H1 | TRAIN | 86 | 19 | 0 | 0 | 35 | 13 | 19 | 0 | 0 | 0.051 | 2.82 |
| BTC | H1 | VALIDATE | 77 | 30 | 0 | 0 | 29 | 11 | 7 | 0 | 0 | 0.080 | 2.76 |
| BTC | H4 | TRAIN | 23 | 3 | 0 | 0 | 14 | 2 | 3 | 0 | 1 | 0.030 | 2.59 |
| BTC | H4 | VALIDATE | 25 | 5 | 0 | 0 | 12 | 4 | 4 | 0 | 0 | 0.050 | 2.72 |
| ETH | H1 | TRAIN | 104 | 37 | 0 | 0 | 36 | 14 | 16 | 0 | 1 | 0.043 | 2.63 |
| ETH | H1 | VALIDATE | 80 | 27 | 0 | 0 | 21 | 17 | 15 | 0 | 0 | 0.055 | 2.52 |
| ETH | H4 | TRAIN | 25 | 5 | 0 | 0 | 11 | 6 | 3 | 0 | 0 | 0.026 | 2.49 |
| ETH | H4 | VALIDATE | 25 | 12 | 0 | 0 | 6 | 1 | 6 | 0 | 0 | 0.039 | 3.09 |
| SOL | H1 | TRAIN | 91 | 31 | 0 | 0 | 24 | 13 | 23 | 0 | 0 | 0.031 | 2.79 |
| SOL | H1 | VALIDATE | 82 | 27 | 0 | 1 | 27 | 10 | 17 | 0 | 0 | 0.036 | 2.77 |
| SOL | H4 | TRAIN | 27 | 8 | 0 | 0 | 10 | 4 | 4 | 1 | 0 | 0.015 | 2.93 |
| SOL | H4 | VALIDATE | 34 | 10 | 0 | 0 | 7 | 9 | 6 | 0 | 2 | 0.022 | 2.79 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | H1 | TRAIN | 67 | 0 | 0 | -0.166 | -0.166 | -0.166 | -0.228 | -0.228 | -0.228 |
| BTC | H1 | VALIDATE | 47 | 0 | 0 | -0.159 | -0.159 | -0.159 | -0.246 | -0.246 | -0.246 |
| BTC | H4 | TRAIN | 19 | 0 | 0 | -0.474 | -0.474 | -0.474 | -0.500 | -0.500 | -0.500 |
| BTC | H4 | VALIDATE | 20 | 0 | 0 | -0.223 | -0.223 | -0.223 | -0.278 | -0.278 | -0.278 |
| ETH | H1 | TRAIN | 66 | 0 | 0 | -0.098 | -0.098 | -0.098 | -0.151 | -0.151 | -0.151 |
| ETH | H1 | VALIDATE | 53 | 0 | 0 | +0.102 | +0.102 | +0.102 | +0.042 | +0.042 | +0.042 |
| ETH | H4 | TRAIN | 20 | 0 | 0 | -0.031 | -0.031 | -0.031 | -0.059 | -0.059 | -0.059 |
| ETH | H4 | VALIDATE | 13 | 0 | 0 | -0.155 | -0.155 | -0.155 | -0.198 | -0.198 | -0.198 |
| SOL | H1 | TRAIN | 60 | 0 | 0 | +0.100 | +0.100 | +0.100 | +0.065 | +0.065 | +0.065 |
| SOL | H1 | VALIDATE | 54 | 1 | 1 | -0.120 | -0.136 | -0.136 | -0.161 | -0.177 | -0.177 |
| SOL | H4 | TRAIN | 18 | 0 | 0 | -0.208 | -0.208 | -0.208 | -0.233 | -0.233 | -0.233 |
| SOL | H4 | VALIDATE | 22 | 0 | 0 | +0.514 | +0.514 | +0.514 | +0.486 | +0.486 | +0.486 |

### 5.3f Funding (selected variant): the holding cost inside net R

| asset | tf | segment | mean funding in R (+ = paid) | settlements per trade | trades that met a settlement |
|---|---|---|---|---|---|
| BTC | H1 | TRAIN | +0.0040 | 2.63 | 80.6 % |
| BTC | H1 | VALIDATE | +0.0113 | 2.26 | 74.5 % |
| BTC | H4 | TRAIN | -0.0013 | 8.53 | 84.2 % |
| BTC | H4 | VALIDATE | +0.0196 | 9.15 | 95.0 % |
| ETH | H1 | TRAIN | +0.0069 | 2.45 | 81.8 % |
| ETH | H1 | VALIDATE | +0.0054 | 3.02 | 96.2 % |
| ETH | H4 | TRAIN | +0.0031 | 9.90 | 95.0 % |
| ETH | H4 | VALIDATE | +0.0133 | 10.77 | 92.3 % |
| SOL | H1 | TRAIN | +0.0062 | 3.10 | 83.3 % |
| SOL | H1 | VALIDATE | +0.0071 | 2.70 | 88.9 % |
| SOL | H4 | TRAIN | +0.0086 | 8.17 | 94.4 % |
| SOL | H4 | VALIDATE | +0.0121 | 10.82 | 95.5 % |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | H1 | TRAIN | -0.166 | +0.008 | -0.174 [-0.464, +0.126] | +0.062 | +0.060 |
| BTC | H1 | VALIDATE | -0.159 | +0.069 | -0.228 [-0.557, +0.097] | +0.086 | +0.089 |
| BTC | H4 | TRAIN | -0.474 | +0.094 | -0.568 [-1.004, -0.165] | +0.026 | +0.024 |
| BTC | H4 | VALIDATE | -0.223 | +0.239 | -0.463 [-0.845, -0.046] | +0.055 | +0.055 |
| ETH | H1 | TRAIN | -0.098 | -0.019 | -0.079 [-0.389, +0.196] | +0.053 | +0.052 |
| ETH | H1 | VALIDATE | +0.102 | +0.081 | +0.021 [-0.306, +0.377] | +0.060 | +0.059 |
| ETH | H4 | TRAIN | -0.031 | +0.106 | -0.137 [-0.784, +0.484] | +0.028 | +0.033 |
| ETH | H4 | VALIDATE | -0.155 | -0.136 | -0.019 [-0.623, +0.504] | +0.043 | +0.035 |
| SOL | H1 | TRAIN | +0.100 | +0.087 | +0.013 [-0.295, +0.310] | +0.036 | +0.034 |
| SOL | H1 | VALIDATE | -0.120 | +0.073 | -0.193 [-0.495, +0.137] | +0.042 | +0.041 |
| SOL | H4 | TRAIN | -0.208 | -0.009 | -0.199 [-0.677, +0.351] | +0.026 | +0.017 |
| SOL | H4 | VALIDATE | +0.514 | +0.007 | +0.507 [-0.116, +1.023] | +0.027 | +0.028 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ |
|---|---|---|---|---|---|
| BTC | H1 | 13140 | 5000 | 31 | 0 |
| BTC | H4 | 3285 | 3285 | 10 | 0 |
| ETH | H1 | 13140 | 5000 | 45 | 0 |
| ETH | H4 | 3285 | 3285 | 10 | 0 |
| SOL | H1 | 6356 | 5000 | 8 | 0 |
| SOL | H4 | 1589 | 1589 | 2 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | H1 | DOWN/HIGH/WEEKDAY | 1 | -1.000 | -1.061 | — | -1.042 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKEND | 1 | -1.000 | -1.067 | — | -1.297 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKEND | 1 | -1.000 | -1.107 | — | -0.675 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 9 | -0.015 | -0.091 | — | -0.054 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKEND | 1 | +0.569 | +0.485 | — | +0.465 | CANNOT SEPARATE |
| BTC | H1 | FLAT/LOW/WEEKDAY | 12 | -0.442 | -0.532 | — | -0.552 | CANNOT SEPARATE |
| BTC | H1 | FLAT/LOW/WEEKEND | 1 | +1.644 | +1.496 | — | +1.874 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKDAY | 7 | +0.121 | +0.043 | — | +0.125 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKEND | 3 | +0.229 | +0.116 | — | +0.104 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKDAY | 9 | -0.363 | -0.445 | — | -0.474 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKEND | 2 | +0.240 | +0.131 | — | +0.132 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKDAY | 1 | -1.000 | -1.048 | — | -0.833 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKDAY | 2 | +0.433 | +0.381 | — | +0.290 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKDAY | 5 | -0.494 | -0.568 | — | -0.524 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKDAY | 4 | -0.839 | -0.886 | — | -1.035 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKEND | 1 | -1.000 | -1.039 | — | -1.630 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKDAY | 4 | +0.278 | +0.240 | — | -0.205 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKEND | 3 | +0.461 | +0.393 | — | +0.070 | CANNOT SEPARATE |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 7 | -0.155 | -0.199 | — | -0.149 | CANNOT SEPARATE |
| ETH | H1 | DOWN/HIGH/WEEKEND | 2 | -0.756 | -0.796 | — | -0.853 | CANNOT SEPARATE |
| ETH | H1 | DOWN/LOW/WEEKDAY | 2 | -0.894 | -0.970 | — | -0.923 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 5 | +0.063 | +0.012 | — | +0.204 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKEND | 3 | -0.265 | -0.338 | — | -0.455 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKDAY | 11 | +0.468 | +0.405 | — | +0.402 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKEND | 2 | +1.617 | +1.516 | — | +1.668 | CANNOT SEPARATE |
| ETH | H1 | UP/HIGH/WEEKDAY | 10 | -0.296 | -0.359 | — | -0.473 | CANNOT SEPARATE |
| ETH | H1 | UP/HIGH/WEEKEND | 1 | -1.000 | -1.019 | — | -1.074 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKDAY | 9 | +0.468 | +0.409 | — | +0.376 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKEND | 1 | +1.629 | +1.568 | — | +0.715 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKDAY | 3 | +0.659 | +0.619 | — | +1.005 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKEND | 1 | +0.475 | +0.460 | — | +0.492 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKDAY | 3 | -0.363 | -0.399 | — | +0.146 | CANNOT SEPARATE |
| ETH | H4 | UP/HIGH/WEEKDAY | 3 | -1.000 | -1.063 | — | -1.160 | CANNOT SEPARATE |
| ETH | H4 | UP/HIGH/WEEKEND | 2 | -0.421 | -0.456 | — | -0.375 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKDAY | 1 | +0.458 | +0.406 | — | -0.067 | CANNOT SEPARATE |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 5 | -0.786 | -0.819 | — | -0.809 | CANNOT SEPARATE |
| SOL | H1 | DOWN/HIGH/WEEKEND | 3 | -1.000 | -1.028 | — | -0.645 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKDAY | 2 | -1.000 | -1.062 | — | -0.975 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 3 | -0.069 | -0.104 | — | -0.133 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKEND | 2 | +0.879 | +0.842 | — | +0.560 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKDAY | 5 | +0.669 | +0.628 | — | +0.452 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKEND | 2 | +0.158 | +0.118 | — | -0.180 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKDAY | 11 | -0.229 | -0.263 | — | -0.374 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKEND | 2 | -0.283 | -0.336 | — | -0.305 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKDAY | 15 | -0.053 | -0.105 | — | -0.024 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKEND | 4 | +0.281 | +0.245 | — | -0.025 | CANNOT SEPARATE |
| SOL | H4 | DOWN/HIGH/WEEKDAY | 3 | -0.789 | -0.801 | — | -0.515 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKEND | 1 | -1.000 | -1.020 | — | -0.793 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKEND | 3 | -0.487 | -0.505 | — | -0.237 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKDAY | 1 | +1.588 | +1.566 | — | +1.628 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKEND | 1 | +1.074 | +1.037 | — | +0.932 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKDAY | 11 | +0.915 | +0.880 | — | +0.776 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKEND | 2 | +1.703 | +1.676 | — | +1.557 | CANNOT SEPARATE |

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
| BTC | H1 | v1 | 47 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.228 [-0.557, +0.097]) |
| BTC | H4 | v1 | 20 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | real gross BELOW the twins' (-0.463, upper bound -0.046) |
| ETH | H1 | v1 | 53 | **NOT ROBUST** | THIN: under 100, not enough to judge | net x1 lower bound <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.021 [-0.306, +0.377]) |
| ETH | H4 | v1 | 13 | **CANNOT SEPARATE** |  | n = 13 < 20 | not different from the twins' (-0.019 [-0.623, +0.504]) |
| SOL | H1 | v1 | 54 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.193 [-0.495, +0.137]) |
| SOL | H4 | v1 | 22 | **NOT ROBUST** | THIN: under 100, not enough to judge | net x1 lower bound <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.507 [-0.116, +1.023]) |

Chance alone at 5 % over 6 combinations: about 0.30 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
