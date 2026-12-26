# Strategy smc-ob-v2, the order block entered after a rejection and a confirmation (plan 5.11) — P1 offline report — USD-M PERPETUAL

Generated 2026-12-26T17:59:23Z · version `p1-strat-perp-v1` · run wall-clock 7.7 s · market PERP · venue Binance · source data.binance.vision USD-M futures 1m klines + fundingRate.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/smc_ob_v2_perp.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 6 asset x timeframe combinations the PROVISIONAL verdicts are: NOT ROBUST: 6. See section 7.

## 2. Required data source

Binance USD-M PERPETUAL 1m klines and the funding-rate history, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance's USD-M perpetual's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

Ported from the SignalMesh Terminal `strategies.py` (`smc_order_block_v2`, commit ae89d33); a test compares every plan with the Terminal's own function on seeded bars. The Terminal runs it on 15m and 1h only, and so does this study. **One variant: tested as it is, nothing searched.**

- **Setup:** smc-ob-v1's block (same swings, same break of structure, same block; v1's own 1R filter is not applied). From the bar after the break, for at most 60 bars: price trades into the block; a REJECTION candle forms in it (it closes away from the block and its wick on the block's side is at least 35 % of its range); within 2 bars a bar CLOSES beyond the rejection candle's far end. A bar that closes beyond the block's far edge first ends the setup.
- **Plan:** entry at the close of the confirmation bar (judged here as a MARKET fill at the next 1m open: taker fee and slippage); stop = the block's far edge, or the extreme since the touch when that is farther, ∓ 0.5 ATR; TP1 = 1.6R; TP2 = the leg's 127.2 % extension when it lies beyond TP1, else 2.5R; 60 bars from the entry.
- **Declared:** a plan is recordable when its BREAK lies at least 300 bars into a contiguous run of complete bars (the Terminal's rule on its loaded series).

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL| − funding; cost = fee in (2 bps maker for a limit, 5 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `version` | why |
|---|---|---|---|
| BTC | M15 | v2 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | H1 | v2 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | M15 | v2 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | H1 | v2 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | M15 | v2 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | H1 | v2 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.62 |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 1 (v2); combinations (asset x timeframe) tested: 6; variant runs in total: 6. If nothing here had any edge, a 5 % test over 6 combinations would still pass about **0.30** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | v2 **selected** | 637 | 0 | 30.0 % | -0.077 [-0.190, +0.035] | -0.280 [-0.405, -0.156] | -0.481 [-0.613, -0.355] | -0.192 | -0.088 [-0.195, +0.036] | -1.57 |
| BTC | H1 | v2 **selected** | 160 | 0 | 28.1 % | -0.102 [-0.327, +0.147] | -0.195 [-0.417, +0.057] | -0.284 [-0.515, -0.034] | -0.033 | -0.162 [-0.390, +0.081] | -1.53 |
| ETH | M15 | v2 **selected** | 613 | 0 | 33.1 % | +0.002 [-0.106, +0.115] | -0.167 [-0.282, -0.051] | -0.332 [-0.459, -0.210] | -0.147 | -0.020 [-0.140, +0.094] | -0.34 |
| ETH | H1 | v2 **selected** | 163 | 0 | 33.1 % | -0.023 [-0.234, +0.178] | -0.101 [-0.313, +0.122] | -0.170 [-0.363, +0.045] | -0.043 | -0.058 [-0.268, +0.144] | -0.54 |
| SOL | M15 | v2 **selected** | 593 | 0 | 30.0 % | -0.099 [-0.219, +0.027] | -0.211 [-0.340, -0.088] | -0.324 [-0.451, -0.191] | -0.096 | -0.115 [-0.244, +0.010] | -1.97 |
| SOL | H1 | v2 **selected** | 156 | 0 | 39.7 % | +0.256 [+0.042, +0.472] | +0.210 [+0.007, +0.413] | +0.165 [-0.046, +0.377] | +0.022 | +0.188 [-0.031, +0.412] | +1.62 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | v2 | 430 | 0 | 29.3 % | -0.097 [-0.228, +0.041] | -0.367 [-0.503, -0.230] | -0.634 [-0.770, -0.491] | -0.269 | -0.098 [-0.244, +0.047] | -1.41 |
| BTC | H1 | v2 | 100 | 0 | 32.0 % | +0.020 [-0.224, +0.280] | -0.102 [-0.349, +0.174] | -0.216 [-0.477, +0.053] | -0.055 | -0.048 [-0.293, +0.213] | -0.36 |
| ETH | M15 | v2 | 473 | 0 | 34.0 % | +0.030 [-0.101, +0.164] | -0.159 [-0.290, -0.026] | -0.347 [-0.486, -0.206] | -0.159 | -0.000 [-0.136, +0.131] | -0.01 |
| ETH | H1 | v2 | 110 | 0 | 26.4 % | -0.105 [-0.402, +0.200] | -0.189 [-0.476, +0.100] | -0.269 [-0.553, +0.045] | +0.005 | -0.194 [-0.470, +0.098] | -1.51 |
| SOL | M15 | v2 | 438 | 0 | 30.6 % | -0.069 [-0.203, +0.055] | -0.202 [-0.335, -0.068] | -0.334 [-0.465, -0.202] | -0.142 | -0.060 [-0.195, +0.071] | -0.88 |
| SOL | H1 | v2 | 127 | 0 | 32.3 % | -0.023 [-0.272, +0.232] | -0.086 [-0.343, +0.151] | -0.147 [-0.398, +0.119] | -0.062 | -0.024 [-0.282, +0.254] | -0.19 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | TRAIN | 637 | 0 | 0 | 0 | 391 | 128 | 118 | 0 | 0 | 0.153 | 2.42 |
| BTC | M15 | VALIDATE | 430 | 0 | 0 | 0 | 259 | 80 | 91 | 0 | 0 | 0.227 | 2.44 |
| BTC | H1 | TRAIN | 160 | 0 | 0 | 0 | 97 | 27 | 36 | 0 | 0 | 0.080 | 2.35 |
| BTC | H1 | VALIDATE | 100 | 0 | 0 | 0 | 54 | 19 | 27 | 0 | 0 | 0.110 | 2.73 |
| ETH | M15 | TRAIN | 613 | 0 | 0 | 0 | 369 | 126 | 118 | 0 | 0 | 0.132 | 2.29 |
| ETH | M15 | VALIDATE | 473 | 0 | 0 | 0 | 286 | 109 | 78 | 0 | 0 | 0.165 | 2.45 |
| ETH | H1 | TRAIN | 163 | 0 | 0 | 0 | 98 | 32 | 33 | 0 | 0 | 0.068 | 2.39 |
| ETH | H1 | VALIDATE | 110 | 0 | 0 | 0 | 70 | 18 | 22 | 0 | 0 | 0.079 | 2.50 |
| SOL | M15 | TRAIN | 594 | 0 | 0 | 0 | 372 | 108 | 113 | 1 | 0 | 0.092 | 2.39 |
| SOL | M15 | VALIDATE | 440 | 0 | 0 | 0 | 271 | 84 | 83 | 0 | 2 | 0.120 | 2.40 |
| SOL | H1 | TRAIN | 156 | 0 | 0 | 0 | 77 | 41 | 38 | 0 | 0 | 0.043 | 2.37 |
| SOL | H1 | VALIDATE | 127 | 0 | 0 | 0 | 79 | 27 | 21 | 0 | 0 | 0.059 | 2.35 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | TRAIN | 637 | 0 | 0 | -0.077 | -0.077 | -0.077 | -0.280 | -0.280 | -0.280 |
| BTC | M15 | VALIDATE | 430 | 0 | 0 | -0.097 | -0.097 | -0.097 | -0.367 | -0.367 | -0.367 |
| BTC | H1 | TRAIN | 160 | 0 | 0 | -0.102 | -0.102 | -0.102 | -0.195 | -0.195 | -0.195 |
| BTC | H1 | VALIDATE | 100 | 0 | 0 | +0.020 | +0.020 | +0.020 | -0.102 | -0.102 | -0.102 |
| ETH | M15 | TRAIN | 613 | 0 | 0 | +0.002 | +0.002 | +0.002 | -0.167 | -0.167 | -0.167 |
| ETH | M15 | VALIDATE | 473 | 0 | 0 | +0.030 | +0.030 | +0.030 | -0.159 | -0.159 | -0.159 |
| ETH | H1 | TRAIN | 163 | 0 | 0 | -0.023 | -0.023 | -0.023 | -0.101 | -0.101 | -0.101 |
| ETH | H1 | VALIDATE | 110 | 0 | 0 | -0.105 | -0.105 | -0.105 | -0.189 | -0.189 | -0.189 |
| SOL | M15 | TRAIN | 593 | 0 | 0 | -0.099 | -0.099 | -0.099 | -0.211 | -0.211 | -0.211 |
| SOL | M15 | VALIDATE | 438 | 0 | 0 | -0.069 | -0.069 | -0.069 | -0.202 | -0.202 | -0.202 |
| SOL | H1 | TRAIN | 156 | 0 | 0 | +0.256 | +0.256 | +0.256 | +0.210 | +0.210 | +0.210 |
| SOL | H1 | VALIDATE | 127 | 0 | 0 | -0.023 | -0.023 | -0.023 | -0.086 | -0.086 | -0.086 |

### 5.3f Funding (selected variant): the holding cost inside net R

| asset | tf | segment | mean funding in R (+ = paid) | settlements per trade | trades that met a settlement |
|---|---|---|---|---|---|
| BTC | M15 | TRAIN | +0.0015 | 0.78 | 58.7 % |
| BTC | M15 | VALIDATE | +0.0022 | 0.82 | 58.4 % |
| BTC | H1 | TRAIN | +0.0034 | 3.37 | 90.0 % |
| BTC | H1 | VALIDATE | +0.0085 | 3.88 | 89.0 % |
| ETH | M15 | TRAIN | +0.0030 | 0.83 | 60.4 % |
| ETH | M15 | VALIDATE | +0.0013 | 0.77 | 58.4 % |
| ETH | H1 | TRAIN | +0.0101 | 3.60 | 90.8 % |
| ETH | H1 | VALIDATE | +0.0046 | 3.56 | 88.2 % |
| SOL | M15 | TRAIN | +0.0003 | 0.83 | 61.6 % |
| SOL | M15 | VALIDATE | +0.0013 | 0.82 | 61.4 % |
| SOL | H1 | TRAIN | +0.0010 | 3.87 | 88.5 % |
| SOL | H1 | VALIDATE | +0.0024 | 3.57 | 91.3 % |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | M15 | TRAIN | -0.077 | +0.015 | -0.092 [-0.198, +0.023] | +0.203 | +0.207 |
| BTC | M15 | VALIDATE | -0.097 | +0.000 | -0.098 [-0.241, +0.054] | +0.269 | +0.269 |
| BTC | H1 | TRAIN | -0.102 | +0.059 | -0.161 [-0.388, +0.088] | +0.092 | +0.091 |
| BTC | H1 | VALIDATE | +0.020 | +0.055 | -0.035 [-0.269, +0.241] | +0.122 | +0.110 |
| ETH | M15 | TRAIN | +0.002 | +0.016 | -0.014 [-0.123, +0.099] | +0.169 | +0.163 |
| ETH | M15 | VALIDATE | +0.030 | +0.027 | +0.003 [-0.125, +0.144] | +0.189 | +0.186 |
| ETH | H1 | TRAIN | -0.023 | +0.033 | -0.056 [-0.252, +0.150] | +0.078 | +0.077 |
| ETH | H1 | VALIDATE | -0.105 | +0.086 | -0.190 [-0.465, +0.101] | +0.084 | +0.081 |
| SOL | M15 | TRAIN | -0.099 | +0.010 | -0.109 [-0.234, +0.016] | +0.112 | +0.107 |
| SOL | M15 | VALIDATE | -0.069 | -0.013 | -0.056 [-0.194, +0.076] | +0.133 | +0.129 |
| SOL | H1 | TRAIN | +0.256 | +0.072 | +0.184 [-0.027, +0.398] | +0.046 | +0.050 |
| SOL | H1 | VALIDATE | -0.023 | +0.001 | -0.024 [-0.274, +0.220] | +0.063 | +0.063 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ |
|---|---|---|---|---|---|
| BTC | M15 | 30000 | 5000 | 190 | 0 |
| BTC | H1 | 13140 | 5000 | 87 | 0 |
| ETH | M15 | 30000 | 5000 | 175 | 0 |
| ETH | H1 | 13140 | 5000 | 91 | 0 |
| SOL | M15 | 25426 | 5000 | 126 | 0 |
| SOL | H1 | 6356 | 5000 | 49 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | M15 | DOWN/HIGH/WEEKDAY | 23 | +0.097 | -0.050 | [-0.694, +0.566] | +0.219 | THIN (under 100) |
| BTC | M15 | DOWN/HIGH/WEEKEND | 15 | -0.459 | -0.794 | — | -0.523 | CANNOT SEPARATE |
| BTC | M15 | DOWN/LOW/WEEKDAY | 12 | +0.087 | -0.172 | — | -0.008 | CANNOT SEPARATE |
| BTC | M15 | DOWN/LOW/WEEKEND | 4 | -0.125 | -0.451 | — | -0.202 | CANNOT SEPARATE |
| BTC | M15 | FLAT/HIGH/WEEKDAY | 82 | -0.308 | -0.493 | [-0.769, -0.173] | -0.280 | THIN (under 100) |
| BTC | M15 | FLAT/HIGH/WEEKEND | 30 | -0.241 | -0.566 | [-0.998, -0.094] | -0.221 | THIN (under 100) |
| BTC | M15 | FLAT/LOW/WEEKDAY | 77 | -0.159 | -0.446 | [-0.725, -0.150] | -0.256 | THIN (under 100) |
| BTC | M15 | FLAT/LOW/WEEKEND | 49 | +0.123 | -0.315 | [-0.867, +0.212] | +0.207 | THIN (under 100) |
| BTC | M15 | UP/HIGH/WEEKDAY | 47 | -0.300 | -0.489 | [-0.862, -0.150] | -0.358 | THIN (under 100) |
| BTC | M15 | UP/HIGH/WEEKEND | 22 | -0.189 | -0.505 | [-0.963, -0.006] | -0.090 | THIN (under 100) |
| BTC | M15 | UP/LOW/WEEKDAY | 49 | +0.268 | +0.048 | [-0.375, +0.407] | +0.325 | THIN (under 100) |
| BTC | M15 | UP/LOW/WEEKEND | 20 | +0.302 | -0.085 | [-0.676, +0.607] | +0.189 | THIN (under 100) |
| BTC | H1 | DOWN/HIGH/WEEKDAY | 5 | -0.707 | -0.771 | — | -0.628 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKEND | 2 | -1.000 | -1.102 | — | -1.003 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKDAY | 3 | -0.347 | -0.454 | — | -0.126 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 17 | -0.073 | -0.155 | — | -0.085 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKEND | 6 | -1.000 | -1.101 | — | -1.033 | CANNOT SEPARATE |
| BTC | H1 | FLAT/LOW/WEEKDAY | 24 | +0.166 | +0.027 | [-0.513, +0.773] | +0.054 | THIN (under 100) |
| BTC | H1 | FLAT/LOW/WEEKEND | 8 | -0.345 | -0.545 | — | -0.681 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKDAY | 5 | +0.706 | +0.575 | — | +0.811 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKEND | 6 | +0.581 | +0.444 | — | +0.440 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKDAY | 20 | +0.227 | +0.122 | [-0.437, +0.721] | +0.163 | THIN (under 100) |
| BTC | H1 | UP/LOW/WEEKEND | 4 | +0.750 | +0.535 | — | +0.649 | CANNOT SEPARATE |
| ETH | M15 | DOWN/HIGH/WEEKDAY | 74 | -0.006 | -0.140 | [-0.431, +0.229] | -0.020 | THIN (under 100) |
| ETH | M15 | DOWN/HIGH/WEEKEND | 26 | +0.155 | -0.066 | [-0.717, +0.555] | -0.042 | THIN (under 100) |
| ETH | M15 | DOWN/LOW/WEEKDAY | 6 | +0.589 | +0.388 | — | +0.370 | CANNOT SEPARATE |
| ETH | M15 | DOWN/LOW/WEEKEND | 4 | -0.638 | -1.237 | — | -0.413 | CANNOT SEPARATE |
| ETH | M15 | FLAT/HIGH/WEEKDAY | 68 | -0.177 | -0.333 | [-0.670, +0.069] | -0.225 | THIN (under 100) |
| ETH | M15 | FLAT/HIGH/WEEKEND | 32 | -0.503 | -0.769 | [-1.087, -0.328] | -0.581 | THIN (under 100) |
| ETH | M15 | FLAT/LOW/WEEKDAY | 40 | -0.247 | -0.447 | [-0.740, -0.131] | -0.330 | THIN (under 100) |
| ETH | M15 | FLAT/LOW/WEEKEND | 21 | -0.092 | -0.451 | [-0.996, +0.268] | -0.001 | THIN (under 100) |
| ETH | M15 | UP/HIGH/WEEKDAY | 91 | +0.262 | +0.102 | [-0.208, +0.459] | +0.292 | THIN (under 100) |
| ETH | M15 | UP/HIGH/WEEKEND | 48 | +0.136 | -0.090 | [-0.447, +0.352] | +0.165 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKDAY | 40 | +0.313 | +0.169 | [-0.444, +0.651] | +0.311 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKEND | 23 | +0.293 | +0.100 | [-0.579, +0.597] | +0.089 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 12 | -0.042 | -0.107 | — | -0.106 | CANNOT SEPARATE |
| ETH | H1 | DOWN/HIGH/WEEKEND | 6 | -0.417 | -0.507 | — | -0.442 | CANNOT SEPARATE |
| ETH | H1 | DOWN/LOW/WEEKDAY | 2 | -1.000 | -1.096 | — | -0.874 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 9 | -0.789 | -0.856 | — | -0.715 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKEND | 5 | +0.400 | +0.319 | — | +0.094 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKDAY | 17 | -0.037 | -0.133 | — | -0.133 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKEND | 6 | +0.077 | -0.063 | — | +0.196 | CANNOT SEPARATE |
| ETH | H1 | UP/HIGH/WEEKDAY | 25 | +0.042 | -0.037 | [-0.555, +0.568] | +0.016 | THIN (under 100) |
| ETH | H1 | UP/HIGH/WEEKEND | 5 | -0.350 | -0.475 | — | -0.333 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKDAY | 20 | -0.290 | -0.362 | [-0.942, +0.349] | -0.564 | THIN (under 100) |
| ETH | H1 | UP/LOW/WEEKEND | 3 | +1.756 | +1.673 | — | +1.322 | CANNOT SEPARATE |
| SOL | M15 | DOWN/HIGH/WEEKDAY | 47 | +0.002 | -0.105 | [-0.555, +0.383] | -0.013 | THIN (under 100) |
| SOL | M15 | DOWN/HIGH/WEEKEND | 22 | -0.151 | -0.290 | [-0.840, +0.350] | -0.133 | THIN (under 100) |
| SOL | M15 | DOWN/LOW/WEEKDAY | 26 | -0.269 | -0.420 | [-0.864, +0.088] | -0.238 | THIN (under 100) |
| SOL | M15 | DOWN/LOW/WEEKEND | 9 | -0.636 | -0.841 | — | -0.635 | CANNOT SEPARATE |
| SOL | M15 | FLAT/HIGH/WEEKDAY | 31 | -0.002 | -0.118 | [-0.622, +0.363] | -0.030 | THIN (under 100) |
| SOL | M15 | FLAT/HIGH/WEEKEND | 9 | +0.660 | +0.489 | — | +0.562 | CANNOT SEPARATE |
| SOL | M15 | FLAT/LOW/WEEKDAY | 49 | -0.076 | -0.209 | [-0.519, +0.110] | -0.067 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKEND | 23 | -0.166 | -0.364 | [-0.964, +0.343] | -0.155 | THIN (under 100) |
| SOL | M15 | UP/HIGH/WEEKDAY | 55 | +0.160 | +0.070 | [-0.219, +0.382] | +0.122 | THIN (under 100) |
| SOL | M15 | UP/HIGH/WEEKEND | 14 | +0.098 | -0.012 | — | +0.310 | CANNOT SEPARATE |
| SOL | M15 | UP/LOW/WEEKDAY | 116 | -0.122 | -0.255 | [-0.486, -0.001] | -0.095 | n >= 100 |
| SOL | M15 | UP/LOW/WEEKEND | 37 | -0.230 | -0.396 | [-0.772, +0.109] | -0.222 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 14 | -0.340 | -0.399 | — | -0.480 | CANNOT SEPARATE |
| SOL | H1 | DOWN/HIGH/WEEKEND | 4 | +2.067 | +2.011 | — | +2.065 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKDAY | 5 | -0.271 | -0.346 | — | -0.133 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 6 | -1.000 | -1.051 | — | -0.940 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKEND | 2 | -0.999 | -1.115 | — | -1.207 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKDAY | 13 | -0.120 | -0.185 | — | -0.232 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKEND | 8 | +0.750 | +0.653 | — | +0.943 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKDAY | 15 | -0.277 | -0.321 | — | -0.207 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKEND | 7 | -0.000 | -0.038 | — | +0.265 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKDAY | 33 | +0.028 | -0.041 | [-0.526, +0.436] | +0.088 | THIN (under 100) |
| SOL | H1 | UP/LOW/WEEKEND | 20 | +0.086 | +0.023 | [-0.657, +0.845] | -0.103 | THIN (under 100) |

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
| BTC | M15 | v2 | 430 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.098 [-0.241, +0.054]) |
| BTC | H1 | v2 | 100 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.035 [-0.269, +0.241]) |
| ETH | M15 | v2 | 473 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.003 [-0.125, +0.144]) |
| ETH | H1 | v2 | 110 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.190 [-0.465, +0.101]) |
| SOL | M15 | v2 | 438 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.056 [-0.194, +0.076]) |
| SOL | H1 | v2 | 127 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.024 [-0.274, +0.220]) |

Chance alone at 5 % over 6 combinations: about 0.30 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
