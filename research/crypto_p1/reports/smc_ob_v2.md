# Strategy smc-ob-v2, the order block entered after a rejection and a confirmation (plan 5.11) — P1 offline report

Generated 2026-12-26T17:59:15Z · version `p1-strat-v1` · run wall-clock 7.6 s · market SPOT · venue Binance · source data.binance.vision 1m klines.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/smc_ob_v2.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 6 asset x timeframe combinations the PROVISIONAL verdicts are: NOT ROBUST: 6. See section 7.

## 2. Required data source

Binance SPOT 1m klines, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance spot's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

Ported from the SignalMesh Terminal `strategies.py` (`smc_order_block_v2`, commit ae89d33); a test compares every plan with the Terminal's own function on seeded bars. The Terminal runs it on 15m and 1h only, and so does this study. **One variant: tested as it is, nothing searched.**

- **Setup:** smc-ob-v1's block (same swings, same break of structure, same block; v1's own 1R filter is not applied). From the bar after the break, for at most 60 bars: price trades into the block; a REJECTION candle forms in it (it closes away from the block and its wick on the block's side is at least 35 % of its range); within 2 bars a bar CLOSES beyond the rejection candle's far end. A bar that closes beyond the block's far edge first ends the setup.
- **Plan:** entry at the close of the confirmation bar (judged here as a MARKET fill at the next 1m open: taker fee and slippage); stop = the block's far edge, or the extreme since the touch when that is farther, ∓ 0.5 ATR; TP1 = 1.6R; TP2 = the leg's 127.2 % extension when it lies beyond TP1, else 2.5R; 60 bars from the entry.
- **Declared:** a plan is recordable when its BREAK lies at least 300 bars into a contiguous run of complete bars (the Terminal's rule on its loaded series).

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL|; cost = fee in (10 bps maker for a limit, 10 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `version` | why |
|---|---|---|---|
| BTC | M15 | v2 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | H1 | v2 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | M15 | v2 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | H1 | v2 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | M15 | v2 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | H1 | v2 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.69 |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 1 (v2); combinations (asset x timeframe) tested: 6; variant runs in total: 6. If nothing here had any edge, a 5 % test over 6 combinations would still pass about **0.30** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | v2 **selected** | 609 | 0 | 29.6 % | -0.078 [-0.197, +0.044] | -0.430 [-0.559, -0.294] | -0.781 [-0.937, -0.629] | -0.343 | -0.086 [-0.204, +0.037] | -1.48 |
| BTC | H1 | v2 **selected** | 142 | 0 | 27.5 % | -0.151 [-0.373, +0.084] | -0.300 [-0.518, -0.081] | -0.449 [-0.680, -0.227] | -0.092 | -0.208 [-0.440, +0.026] | -1.89 |
| ETH | M15 | v2 **selected** | 625 | 0 | 33.8 % | -0.020 [-0.133, +0.090] | -0.314 [-0.438, -0.193] | -0.608 [-0.747, -0.460] | -0.252 | -0.062 [-0.195, +0.059] | -1.04 |
| ETH | H1 | v2 **selected** | 149 | 0 | 30.9 % | -0.088 [-0.294, +0.125] | -0.224 [-0.425, +0.002] | -0.359 [-0.573, -0.124] | -0.075 | -0.149 [-0.371, +0.065] | -1.29 |
| SOL | M15 | v2 **selected** | 539 | 0 | 30.8 % | -0.070 [-0.182, +0.041] | -0.239 [-0.347, -0.125] | -0.408 [-0.525, -0.291] | -0.120 | -0.119 [-0.235, +0.001] | -1.99 |
| SOL | H1 | v2 **selected** | 145 | 0 | 38.6 % | +0.212 [-0.024, +0.484] | +0.137 [-0.118, +0.392] | +0.062 [-0.176, +0.314] | -0.072 | +0.209 [-0.039, +0.470] | +1.69 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | v2 | 412 | 0 | 27.9 % | -0.172 [-0.289, -0.049] | -0.622 [-0.757, -0.492] | -1.071 [-1.219, -0.930] | -0.432 | -0.190 [-0.321, -0.057] | -2.88 |
| BTC | H1 | v2 | 98 | 0 | 31.6 % | +0.022 [-0.255, +0.311] | -0.163 [-0.435, +0.129] | -0.347 [-0.637, -0.055] | -0.079 | -0.084 [-0.344, +0.189] | -0.61 |
| ETH | M15 | v2 | 467 | 0 | 31.5 % | -0.055 [-0.186, +0.072] | -0.388 [-0.524, -0.253] | -0.722 [-0.861, -0.592] | -0.285 | -0.103 [-0.234, +0.020] | -1.54 |
| ETH | H1 | v2 | 113 | 0 | 29.2 % | -0.069 [-0.339, +0.208] | -0.207 [-0.490, +0.077] | -0.344 [-0.621, -0.060] | -0.151 | -0.055 [-0.328, +0.247] | -0.44 |
| SOL | M15 | v2 | 441 | 0 | 32.9 % | +0.009 [-0.120, +0.141] | -0.210 [-0.345, -0.074] | -0.429 [-0.575, -0.285] | -0.202 | -0.007 [-0.144, +0.129] | -0.11 |
| SOL | H1 | v2 | 122 | 0 | 31.1 % | -0.094 [-0.349, +0.143] | -0.196 [-0.432, +0.046] | -0.297 [-0.525, -0.056] | -0.124 | -0.071 [-0.322, +0.166] | -0.56 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | TRAIN | 609 | 0 | 0 | 0 | 377 | 116 | 116 | 0 | 0 | 0.250 | 2.41 |
| BTC | M15 | VALIDATE | 412 | 0 | 0 | 0 | 253 | 62 | 97 | 0 | 0 | 0.373 | 2.54 |
| BTC | H1 | TRAIN | 143 | 0 | 0 | 0 | 90 | 24 | 28 | 1 | 0 | 0.130 | 2.29 |
| BTC | H1 | VALIDATE | 98 | 0 | 0 | 0 | 53 | 18 | 27 | 0 | 0 | 0.160 | 2.85 |
| ETH | M15 | TRAIN | 626 | 0 | 0 | 0 | 381 | 127 | 117 | 1 | 0 | 0.219 | 2.37 |
| ETH | M15 | VALIDATE | 467 | 0 | 0 | 0 | 294 | 100 | 73 | 0 | 0 | 0.290 | 2.48 |
| ETH | H1 | TRAIN | 149 | 0 | 0 | 0 | 93 | 28 | 28 | 0 | 0 | 0.102 | 2.33 |
| ETH | H1 | VALIDATE | 113 | 0 | 0 | 0 | 70 | 21 | 22 | 0 | 0 | 0.125 | 2.57 |
| SOL | M15 | TRAIN | 539 | 0 | 0 | 0 | 339 | 103 | 97 | 0 | 0 | 0.149 | 2.44 |
| SOL | M15 | VALIDATE | 443 | 0 | 0 | 0 | 257 | 95 | 89 | 0 | 2 | 0.193 | 2.42 |
| SOL | H1 | TRAIN | 148 | 0 | 0 | 0 | 75 | 39 | 31 | 3 | 0 | 0.063 | 2.34 |
| SOL | H1 | VALIDATE | 122 | 0 | 0 | 0 | 78 | 25 | 19 | 0 | 0 | 0.092 | 2.38 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | TRAIN | 609 | 0 | 0 | -0.078 | -0.078 | -0.078 | -0.430 | -0.430 | -0.430 |
| BTC | M15 | VALIDATE | 412 | 0 | 0 | -0.172 | -0.172 | -0.172 | -0.622 | -0.622 | -0.622 |
| BTC | H1 | TRAIN | 142 | 0 | 0 | -0.151 | -0.151 | -0.151 | -0.300 | -0.300 | -0.300 |
| BTC | H1 | VALIDATE | 98 | 0 | 0 | +0.022 | +0.022 | +0.022 | -0.163 | -0.163 | -0.163 |
| ETH | M15 | TRAIN | 625 | 0 | 0 | -0.020 | -0.020 | -0.020 | -0.314 | -0.314 | -0.314 |
| ETH | M15 | VALIDATE | 467 | 0 | 0 | -0.055 | -0.055 | -0.055 | -0.388 | -0.388 | -0.388 |
| ETH | H1 | TRAIN | 149 | 0 | 0 | -0.088 | -0.088 | -0.088 | -0.224 | -0.224 | -0.224 |
| ETH | H1 | VALIDATE | 113 | 0 | 0 | -0.069 | -0.069 | -0.069 | -0.207 | -0.207 | -0.207 |
| SOL | M15 | TRAIN | 539 | 0 | 0 | -0.070 | -0.070 | -0.070 | -0.239 | -0.239 | -0.239 |
| SOL | M15 | VALIDATE | 441 | 0 | 0 | +0.009 | +0.009 | +0.009 | -0.210 | -0.210 | -0.210 |
| SOL | H1 | TRAIN | 145 | 0 | 0 | +0.212 | +0.212 | +0.212 | +0.137 | +0.137 | +0.137 |
| SOL | H1 | VALIDATE | 122 | 0 | 0 | -0.094 | -0.094 | -0.094 | -0.196 | -0.196 | -0.196 |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | M15 | TRAIN | -0.078 | -0.000 | -0.078 [-0.192, +0.039] | +0.351 | +0.343 |
| BTC | M15 | VALIDATE | -0.172 | +0.027 | -0.199 [-0.325, -0.078] | +0.450 | +0.459 |
| BTC | H1 | TRAIN | -0.151 | +0.061 | -0.213 [-0.436, +0.020] | +0.149 | +0.154 |
| BTC | H1 | VALIDATE | +0.022 | +0.096 | -0.075 [-0.342, +0.195] | +0.185 | +0.176 |
| ETH | M15 | TRAIN | -0.020 | +0.030 | -0.050 [-0.168, +0.071] | +0.294 | +0.282 |
| ETH | M15 | VALIDATE | -0.055 | +0.036 | -0.092 [-0.220, +0.040] | +0.333 | +0.322 |
| ETH | H1 | TRAIN | -0.088 | +0.051 | -0.140 [-0.345, +0.081] | +0.135 | +0.126 |
| ETH | H1 | VALIDATE | -0.069 | -0.013 | -0.057 [-0.330, +0.243] | +0.138 | +0.139 |
| SOL | M15 | TRAIN | -0.070 | +0.046 | -0.116 [-0.229, +0.001] | +0.169 | +0.166 |
| SOL | M15 | VALIDATE | +0.009 | +0.010 | -0.001 [-0.138, +0.131] | +0.219 | +0.213 |
| SOL | H1 | TRAIN | +0.212 | +0.004 | +0.209 [-0.038, +0.483] | +0.075 | +0.076 |
| SOL | H1 | VALIDATE | -0.094 | -0.027 | -0.067 [-0.317, +0.178] | +0.102 | +0.097 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ |
|---|---|---|---|---|---|
| BTC | M15 | 25975 | 5000 | 164 | 0 |
| BTC | H1 | 6493 | 5000 | 46 | 0 |
| ETH | M15 | 25975 | 5000 | 176 | 0 |
| ETH | H1 | 6493 | 5000 | 44 | 0 |
| SOL | M15 | 24159 | 5000 | 147 | 0 |
| SOL | H1 | 6039 | 5000 | 35 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | M15 | DOWN/HIGH/WEEKDAY | 23 | +0.127 | -0.122 | [-0.838, +0.613] | +0.168 | THIN (under 100) |
| BTC | M15 | DOWN/HIGH/WEEKEND | 13 | -0.646 | -1.385 | — | -0.818 | CANNOT SEPARATE |
| BTC | M15 | DOWN/LOW/WEEKDAY | 8 | -0.356 | -0.677 | — | -0.405 | CANNOT SEPARATE |
| BTC | M15 | DOWN/LOW/WEEKEND | 4 | +0.219 | -0.338 | — | +0.466 | CANNOT SEPARATE |
| BTC | M15 | FLAT/HIGH/WEEKDAY | 84 | -0.434 | -0.746 | [-1.021, -0.450] | -0.422 | THIN (under 100) |
| BTC | M15 | FLAT/HIGH/WEEKEND | 27 | -0.151 | -0.657 | [-1.148, -0.092] | -0.060 | THIN (under 100) |
| BTC | M15 | FLAT/LOW/WEEKDAY | 71 | -0.112 | -0.570 | [-0.837, -0.311] | -0.184 | THIN (under 100) |
| BTC | M15 | FLAT/LOW/WEEKEND | 48 | -0.166 | -0.909 | [-1.275, -0.486] | -0.148 | THIN (under 100) |
| BTC | M15 | UP/HIGH/WEEKDAY | 47 | -0.171 | -0.495 | [-0.921, -0.080] | -0.201 | THIN (under 100) |
| BTC | M15 | UP/HIGH/WEEKEND | 21 | -0.192 | -0.768 | [-1.306, -0.206] | -0.272 | THIN (under 100) |
| BTC | M15 | UP/LOW/WEEKDAY | 48 | +0.088 | -0.300 | [-0.667, +0.074] | +0.035 | THIN (under 100) |
| BTC | M15 | UP/LOW/WEEKEND | 18 | +0.052 | -0.563 | — | +0.042 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKDAY | 5 | -0.711 | -0.811 | — | -0.718 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKEND | 2 | -1.000 | -1.183 | — | -0.503 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKDAY | 3 | -0.346 | -0.532 | — | -0.405 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 14 | +0.007 | -0.131 | — | +0.010 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKEND | 8 | -1.000 | -1.185 | — | -0.833 | CANNOT SEPARATE |
| BTC | H1 | FLAT/LOW/WEEKDAY | 21 | +0.165 | -0.045 | [-0.580, +0.584] | +0.002 | THIN (under 100) |
| BTC | H1 | FLAT/LOW/WEEKEND | 6 | -0.121 | -0.465 | — | -0.831 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKDAY | 8 | +0.731 | +0.611 | — | +0.478 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKEND | 4 | +0.497 | +0.336 | — | +0.309 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKDAY | 19 | +0.004 | -0.156 | — | -0.081 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKEND | 8 | +0.750 | +0.483 | — | +0.694 | CANNOT SEPARATE |
| ETH | M15 | DOWN/HIGH/WEEKDAY | 74 | -0.011 | -0.235 | [-0.488, +0.065] | -0.033 | THIN (under 100) |
| ETH | M15 | DOWN/HIGH/WEEKEND | 29 | -0.131 | -0.505 | [-1.114, +0.113] | -0.175 | THIN (under 100) |
| ETH | M15 | DOWN/LOW/WEEKDAY | 9 | +0.057 | -0.642 | — | -0.196 | CANNOT SEPARATE |
| ETH | M15 | DOWN/LOW/WEEKEND | 1 | -0.999 | -1.330 | — | -0.767 | CANNOT SEPARATE |
| ETH | M15 | FLAT/HIGH/WEEKDAY | 66 | -0.207 | -0.480 | [-0.811, -0.138] | -0.242 | THIN (under 100) |
| ETH | M15 | FLAT/HIGH/WEEKEND | 33 | -0.500 | -0.939 | [-1.224, -0.583] | -0.489 | THIN (under 100) |
| ETH | M15 | FLAT/LOW/WEEKDAY | 41 | -0.339 | -0.704 | [-1.073, -0.342] | -0.444 | THIN (under 100) |
| ETH | M15 | FLAT/LOW/WEEKEND | 26 | -0.052 | -0.650 | [-1.219, -0.061] | +0.041 | THIN (under 100) |
| ETH | M15 | UP/HIGH/WEEKDAY | 80 | +0.155 | -0.116 | [-0.425, +0.196] | +0.137 | THIN (under 100) |
| ETH | M15 | UP/HIGH/WEEKEND | 42 | -0.036 | -0.476 | [-0.884, -0.004] | -0.109 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKDAY | 44 | +0.139 | -0.112 | [-0.667, +0.418] | +0.073 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKEND | 22 | +0.346 | +0.016 | [-0.625, +0.530] | +0.071 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 10 | -0.165 | -0.285 | — | -0.175 | CANNOT SEPARATE |
| ETH | H1 | DOWN/HIGH/WEEKEND | 7 | -0.077 | -0.237 | — | +0.236 | CANNOT SEPARATE |
| ETH | H1 | DOWN/LOW/WEEKDAY | 2 | -1.000 | -1.145 | — | -0.838 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 10 | -0.810 | -0.926 | — | -0.898 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKEND | 7 | +0.516 | +0.376 | — | +0.549 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKDAY | 19 | +0.120 | -0.034 | — | +0.168 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKEND | 6 | +0.082 | -0.164 | — | +0.170 | CANNOT SEPARATE |
| ETH | H1 | UP/HIGH/WEEKDAY | 24 | -0.060 | -0.169 | [-0.686, +0.381] | +0.032 | THIN (under 100) |
| ETH | H1 | UP/HIGH/WEEKEND | 6 | -0.446 | -0.672 | — | -0.175 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKDAY | 18 | -0.115 | -0.222 | — | -0.339 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKEND | 4 | +1.069 | +0.945 | — | +0.706 | CANNOT SEPARATE |
| SOL | M15 | DOWN/HIGH/WEEKDAY | 52 | -0.128 | -0.300 | [-0.649, +0.078] | -0.135 | THIN (under 100) |
| SOL | M15 | DOWN/HIGH/WEEKEND | 22 | -0.175 | -0.419 | [-0.960, +0.233] | -0.144 | THIN (under 100) |
| SOL | M15 | DOWN/LOW/WEEKDAY | 23 | +0.455 | +0.237 | [-0.314, +0.905] | +0.487 | THIN (under 100) |
| SOL | M15 | DOWN/LOW/WEEKEND | 9 | -0.393 | -0.689 | — | -0.348 | CANNOT SEPARATE |
| SOL | M15 | FLAT/HIGH/WEEKDAY | 31 | +0.264 | +0.079 | [-0.500, +0.685] | +0.252 | THIN (under 100) |
| SOL | M15 | FLAT/HIGH/WEEKEND | 11 | +0.496 | +0.214 | — | +0.319 | CANNOT SEPARATE |
| SOL | M15 | FLAT/LOW/WEEKDAY | 53 | -0.098 | -0.329 | [-0.629, -0.022] | -0.171 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKEND | 27 | -0.321 | -0.675 | [-1.211, -0.070] | -0.248 | THIN (under 100) |
| SOL | M15 | UP/HIGH/WEEKDAY | 53 | +0.179 | +0.029 | [-0.284, +0.342] | +0.123 | THIN (under 100) |
| SOL | M15 | UP/HIGH/WEEKEND | 17 | +0.258 | +0.050 | — | +0.360 | CANNOT SEPARATE |
| SOL | M15 | UP/LOW/WEEKDAY | 108 | +0.053 | -0.157 | [-0.421, +0.112] | +0.003 | n >= 100 |
| SOL | M15 | UP/LOW/WEEKEND | 35 | -0.335 | -0.615 | [-0.985, -0.139] | -0.277 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 14 | -0.337 | -0.428 | — | -0.257 | CANNOT SEPARATE |
| SOL | H1 | DOWN/HIGH/WEEKEND | 7 | +1.504 | +1.402 | — | +1.518 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKDAY | 4 | -0.540 | -0.643 | — | -0.539 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKEND | 1 | -0.997 | -1.111 | — | -0.806 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 6 | -0.999 | -1.098 | — | -0.814 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKEND | 3 | -0.087 | -0.254 | — | -0.189 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKDAY | 9 | -0.626 | -0.728 | — | -0.546 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKEND | 8 | +0.745 | +0.567 | — | +0.885 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKDAY | 15 | -0.278 | -0.342 | — | -0.313 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKEND | 7 | -0.500 | -0.562 | — | -0.356 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKDAY | 29 | -0.032 | -0.136 | [-0.656, +0.323] | -0.110 | THIN (under 100) |
| SOL | H1 | UP/LOW/WEEKEND | 19 | +0.021 | -0.086 | — | +0.047 | CANNOT SEPARATE |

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
| BTC | M15 | v2 | 412 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | real gross BELOW the twins' (-0.199, upper bound -0.078) |
| BTC | H1 | v2 | 98 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.075 [-0.342, +0.195]) |
| ETH | M15 | v2 | 467 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.092 [-0.220, +0.040]) |
| ETH | H1 | v2 | 113 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.057 [-0.330, +0.243]) |
| SOL | M15 | v2 | 441 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.001 [-0.138, +0.131]) |
| SOL | H1 | v2 | 122 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.067 [-0.317, +0.178]) |

Chance alone at 5 % over 6 combinations: about 0.30 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
