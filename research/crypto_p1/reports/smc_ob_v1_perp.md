# Strategy smc-ob-v1, the order block after a break of structure (plan 5.11) — P1 offline report — USD-M PERPETUAL

Generated 2026-12-26T17:52:28Z · version `p1-strat-perp-v1` · run wall-clock 8.4 s · market PERP · venue Binance · source data.binance.vision USD-M futures 1m klines + fundingRate.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/smc_ob_v1_perp.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 6 asset x timeframe combinations the PROVISIONAL verdicts are: NOT ROBUST: 6. See section 7.

## 2. Required data source

Binance USD-M PERPETUAL 1m klines and the funding-rate history, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance's USD-M perpetual's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

Ported from the SignalMesh Terminal `strategies.py` (commit ae89d33); a test compares every plan with the Terminal's own function on seeded bars. The Terminal runs it on these timeframes only, and so does this study. **One variant: tested as it is, nothing searched.** A ZONE plan is judged as a LIMIT at the NEAR edge of its zone (maker fee), cancelled when a bar of the study timeframe closes beyond the stop before the fill. The Terminal's own scoring has no fees; this one charges them.

- **Setup:** on the bar whose CLOSE breaks an external swing (strength 5), reading the 300 bars before it only: the break before it went the same way (a BOS, not a CHoCH), and the leg's order block (the last opposite-coloured candle within 10 bars before the leg's origin) exists and was not the block of an earlier break.
- **Plan:** zone = the block's low..high; stop = its far edge ∓ 0.5 ATR; TP1 = the broken level (no plan when that is under 1R from the middle of the block); TP2 = 127.2 % of the leg; 60 bars.
- **Not ported:** smc-ob-v2 (the same block, entered only after a rejection and a confirmation): NOT DONE in this pass.

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL| − funding; cost = fee in (2 bps maker for a limit, 5 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `version` | why |
|---|---|---|---|
| BTC | M15 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | H1 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | M15 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | H1 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | M15 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | H1 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 1 (v1); combinations (asset x timeframe) tested: 6; variant runs in total: 6. If nothing here had any edge, a 5 % test over 6 combinations would still pass about **0.30** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | v1 **selected** | 1300 | 49 | 53.7 % | -0.020 [-0.103, +0.069] | -0.285 [-0.375, -0.188] | -0.550 [-0.662, -0.438] | -0.198 | -0.085 [-0.180, +0.012] | -1.98 |
| BTC | H1 | v1 **selected** | 344 | 2 | 46.8 % | -0.117 [-0.249, +0.020] | -0.231 [-0.363, -0.101] | -0.344 [-0.475, -0.210] | -0.012 | -0.219 [-0.360, -0.082] | -2.72 |
| ETH | M15 | v1 **selected** | 1426 | 34 | 52.9 % | +0.025 [-0.051, +0.106] | -0.182 [-0.257, -0.105] | -0.388 [-0.480, -0.296] | -0.177 | -0.005 [-0.087, +0.081] | -0.12 |
| ETH | H1 | v1 **selected** | 332 | 5 | 51.8 % | -0.051 [-0.191, +0.092] | -0.136 [-0.274, +0.007] | -0.219 [-0.354, -0.061] | -0.081 | -0.055 [-0.205, +0.099] | -0.66 |
| SOL | M15 | v1 **selected** | 1386 | 19 | 52.0 % | -0.023 [-0.101, +0.050] | -0.147 [-0.225, -0.071] | -0.270 [-0.343, -0.193] | -0.131 | -0.016 [-0.094, +0.062] | -0.41 |
| SOL | H1 | v1 **selected** | 380 | 3 | 50.5 % | -0.024 [-0.159, +0.116] | -0.082 [-0.222, +0.059] | -0.140 [-0.286, -0.002] | -0.077 | -0.005 [-0.151, +0.140] | -0.07 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | v1 | 945 | 17 | 49.6 % | -0.032 [-0.120, +0.060] | -0.382 [-0.475, -0.292] | -0.731 [-0.840, -0.619] | -0.296 | -0.085 [-0.182, +0.015] | -1.68 |
| BTC | H1 | v1 | 221 | 6 | 50.7 % | +0.027 [-0.161, +0.223] | -0.136 [-0.335, +0.066] | -0.295 [-0.490, -0.093] | -0.135 | -0.000 [-0.206, +0.209] | -0.00 |
| ETH | M15 | v1 | 989 | 21 | 51.4 % | +0.026 [-0.069, +0.119] | -0.209 [-0.309, -0.108] | -0.443 [-0.546, -0.335] | -0.218 | +0.009 [-0.091, +0.109] | +0.18 |
| ETH | H1 | v1 | 213 | 4 | 57.3 % | +0.064 [-0.129, +0.259] | -0.040 [-0.220, +0.141] | -0.143 [-0.336, +0.055] | -0.048 | +0.008 [-0.188, +0.221] | +0.08 |
| SOL | M15 | v1 | 1037 | 12 | 54.7 % | +0.056 [-0.013, +0.124] | -0.096 [-0.161, -0.028] | -0.247 [-0.314, -0.175] | -0.118 | +0.022 [-0.048, +0.096] | +0.48 |
| SOL | H1 | v1 | 261 | 0 | 51.3 % | -0.049 [-0.210, +0.128] | -0.119 [-0.286, +0.053] | -0.188 [-0.354, -0.012] | -0.082 | -0.037 [-0.213, +0.138] | -0.40 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | TRAIN | 1846 | 495 | 0 | 49 | 818 | 368 | 114 | 0 | 2 | 0.198 | 1.41 |
| BTC | M15 | VALIDATE | 1318 | 356 | 0 | 17 | 584 | 279 | 82 | 0 | 0 | 0.292 | 1.39 |
| BTC | H1 | TRAIN | 493 | 146 | 0 | 2 | 229 | 89 | 26 | 0 | 1 | 0.088 | 1.38 |
| BTC | H1 | VALIDATE | 316 | 88 | 0 | 6 | 136 | 64 | 21 | 0 | 1 | 0.141 | 1.30 |
| ETH | M15 | TRAIN | 2015 | 553 | 0 | 34 | 890 | 423 | 113 | 0 | 2 | 0.158 | 1.39 |
| ETH | M15 | VALIDATE | 1402 | 390 | 0 | 21 | 614 | 300 | 75 | 0 | 2 | 0.201 | 1.38 |
| ETH | H1 | TRAIN | 487 | 150 | 0 | 5 | 216 | 90 | 26 | 0 | 0 | 0.070 | 1.41 |
| ETH | H1 | VALIDATE | 339 | 120 | 0 | 4 | 128 | 65 | 20 | 0 | 2 | 0.092 | 1.38 |
| SOL | M15 | TRAIN | 2013 | 604 | 0 | 19 | 872 | 389 | 125 | 2 | 2 | 0.104 | 1.41 |
| SOL | M15 | VALIDATE | 1450 | 400 | 0 | 12 | 614 | 342 | 81 | 0 | 1 | 0.139 | 1.42 |
| SOL | H1 | TRAIN | 548 | 163 | 0 | 3 | 241 | 113 | 26 | 1 | 1 | 0.050 | 1.44 |
| SOL | H1 | VALIDATE | 369 | 107 | 0 | 0 | 169 | 75 | 17 | 0 | 1 | 0.065 | 1.45 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | TRAIN | 1300 | 49 | 48 | -0.020 | -0.055 | -0.055 | -0.285 | -0.327 | -0.328 |
| BTC | M15 | VALIDATE | 945 | 17 | 17 | -0.032 | -0.049 | -0.049 | -0.382 | -0.401 | -0.401 |
| BTC | H1 | TRAIN | 344 | 2 | 2 | -0.117 | -0.122 | -0.122 | -0.231 | -0.237 | -0.237 |
| BTC | H1 | VALIDATE | 221 | 6 | 6 | +0.027 | -0.000 | -0.000 | -0.136 | -0.163 | -0.163 |
| ETH | M15 | TRAIN | 1426 | 34 | 34 | +0.025 | +0.002 | +0.002 | -0.182 | -0.208 | -0.208 |
| ETH | M15 | VALIDATE | 989 | 21 | 21 | +0.026 | +0.005 | +0.005 | -0.209 | -0.231 | -0.231 |
| ETH | H1 | TRAIN | 332 | 5 | 5 | -0.051 | -0.065 | -0.065 | -0.136 | -0.151 | -0.151 |
| ETH | H1 | VALIDATE | 213 | 4 | 4 | +0.064 | +0.045 | +0.045 | -0.040 | -0.060 | -0.060 |
| SOL | M15 | TRAIN | 1386 | 19 | 18 | -0.023 | -0.036 | -0.036 | -0.147 | -0.161 | -0.162 |
| SOL | M15 | VALIDATE | 1037 | 12 | 12 | +0.056 | +0.044 | +0.044 | -0.096 | -0.108 | -0.108 |
| SOL | H1 | TRAIN | 380 | 3 | 3 | -0.024 | -0.032 | -0.032 | -0.082 | -0.090 | -0.090 |
| SOL | H1 | VALIDATE | 261 | 0 | 0 | -0.049 | -0.049 | -0.049 | -0.119 | -0.119 | -0.119 |

### 5.3f Funding (selected variant): the holding cost inside net R

| asset | tf | segment | mean funding in R (+ = paid) | settlements per trade | trades that met a settlement |
|---|---|---|---|---|---|
| BTC | M15 | TRAIN | +0.0000 | 0.35 | 31.8 % |
| BTC | M15 | VALIDATE | +0.0010 | 0.30 | 28.1 % |
| BTC | H1 | TRAIN | +0.0022 | 1.28 | 65.1 % |
| BTC | H1 | VALIDATE | +0.0031 | 1.21 | 61.1 % |
| ETH | M15 | TRAIN | +0.0015 | 0.35 | 31.8 % |
| ETH | M15 | VALIDATE | +0.0007 | 0.32 | 30.2 % |
| ETH | H1 | TRAIN | +0.0015 | 1.29 | 63.3 % |
| ETH | H1 | VALIDATE | +0.0004 | 1.32 | 67.6 % |
| SOL | M15 | TRAIN | +0.0005 | 0.34 | 31.7 % |
| SOL | M15 | VALIDATE | +0.0005 | 0.30 | 28.0 % |
| SOL | H1 | TRAIN | +0.0010 | 1.29 | 60.3 % |
| SOL | H1 | VALIDATE | +0.0015 | 1.40 | 65.1 % |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | M15 | TRAIN | -0.020 | +0.065 | -0.083 [-0.168, +0.015] | +0.265 | +0.263 |
| BTC | M15 | VALIDATE | -0.032 | +0.048 | -0.079 [-0.178, +0.020] | +0.350 | +0.344 |
| BTC | H1 | TRAIN | -0.117 | +0.098 | -0.214 [-0.358, -0.073] | +0.115 | +0.110 |
| BTC | H1 | VALIDATE | +0.027 | +0.022 | +0.005 [-0.186, +0.208] | +0.162 | +0.157 |
| ETH | M15 | TRAIN | +0.025 | +0.026 | -0.001 [-0.081, +0.073] | +0.207 | +0.203 |
| ETH | M15 | VALIDATE | +0.026 | +0.016 | +0.010 [-0.086, +0.108] | +0.235 | +0.234 |
| ETH | H1 | TRAIN | -0.051 | +0.002 | -0.054 [-0.201, +0.102] | +0.084 | +0.083 |
| ETH | H1 | VALIDATE | +0.064 | +0.059 | +0.005 [-0.185, +0.198] | +0.104 | +0.107 |
| SOL | M15 | TRAIN | -0.023 | -0.008 | -0.015 [-0.091, +0.063] | +0.124 | +0.123 |
| SOL | M15 | VALIDATE | +0.056 | +0.034 | +0.022 [-0.048, +0.093] | +0.151 | +0.152 |
| SOL | H1 | TRAIN | -0.024 | -0.019 | -0.005 [-0.147, +0.135] | +0.058 | +0.058 |
| SOL | H1 | VALIDATE | -0.049 | -0.012 | -0.037 [-0.200, +0.137] | +0.070 | +0.070 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ |
|---|---|---|---|---|---|
| BTC | M15 | 30000 | 5000 | 592 | 0 |
| BTC | H1 | 13140 | 5000 | 275 | 0 |
| ETH | M15 | 30000 | 5000 | 613 | 0 |
| ETH | H1 | 13140 | 5000 | 262 | 0 |
| SOL | M15 | 25426 | 5000 | 502 | 0 |
| SOL | H1 | 6356 | 5000 | 153 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | M15 | DOWN/HIGH/WEEKDAY | 44 | +0.274 | +0.070 | [-0.431, +0.533] | +0.185 | THIN (under 100) |
| BTC | M15 | DOWN/HIGH/WEEKEND | 24 | -0.355 | -0.770 | [-1.114, -0.397] | -0.332 | THIN (under 100) |
| BTC | M15 | DOWN/LOW/WEEKDAY | 22 | -0.178 | -0.549 | [-0.829, +0.285] | -0.314 | THIN (under 100) |
| BTC | M15 | DOWN/LOW/WEEKEND | 11 | +0.755 | +0.108 | — | +0.098 | CANNOT SEPARATE |
| BTC | M15 | FLAT/HIGH/WEEKDAY | 205 | -0.101 | -0.343 | [-0.558, -0.106] | -0.153 | n >= 100 |
| BTC | M15 | FLAT/HIGH/WEEKEND | 79 | -0.171 | -0.589 | [-0.877, -0.274] | -0.247 | THIN (under 100) |
| BTC | M15 | FLAT/LOW/WEEKDAY | 158 | +0.026 | -0.306 | [-0.533, -0.083] | +0.025 | n >= 100 |
| BTC | M15 | FLAT/LOW/WEEKEND | 85 | +0.168 | -0.519 | [-0.879, -0.124] | +0.112 | THIN (under 100) |
| BTC | M15 | UP/HIGH/WEEKDAY | 90 | -0.113 | -0.348 | [-0.637, -0.029] | -0.106 | THIN (under 100) |
| BTC | M15 | UP/HIGH/WEEKEND | 49 | -0.179 | -0.615 | [-1.087, -0.141] | -0.232 | THIN (under 100) |
| BTC | M15 | UP/LOW/WEEKDAY | 133 | -0.099 | -0.388 | [-0.582, -0.173] | -0.199 | n >= 100 |
| BTC | M15 | UP/LOW/WEEKEND | 45 | +0.227 | -0.271 | [-0.721, +0.198] | +0.220 | THIN (under 100) |
| BTC | H1 | DOWN/HIGH/WEEKDAY | 12 | -0.328 | -0.431 | — | -0.631 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKEND | 4 | +0.013 | -0.113 | — | +0.303 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKDAY | 5 | +0.425 | +0.274 | — | +0.536 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKEND | 1 | -1.000 | -1.557 | — | -1.871 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 46 | -0.272 | -0.388 | [-0.686, -0.116] | -0.363 | THIN (under 100) |
| BTC | H1 | FLAT/HIGH/WEEKEND | 17 | +0.400 | +0.217 | — | +0.387 | CANNOT SEPARATE |
| BTC | H1 | FLAT/LOW/WEEKDAY | 39 | +0.013 | -0.146 | [-0.572, +0.297] | -0.010 | THIN (under 100) |
| BTC | H1 | FLAT/LOW/WEEKEND | 17 | +0.223 | -0.056 | — | +0.268 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKDAY | 23 | +0.026 | -0.101 | [-0.653, +0.569] | +0.218 | THIN (under 100) |
| BTC | H1 | UP/HIGH/WEEKEND | 11 | -1.000 | -1.211 | — | -1.183 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKDAY | 29 | +0.326 | +0.190 | [-0.393, +0.891] | +0.313 | THIN (under 100) |
| BTC | H1 | UP/LOW/WEEKEND | 17 | +0.649 | +0.400 | — | +0.613 | CANNOT SEPARATE |
| ETH | M15 | DOWN/HIGH/WEEKDAY | 163 | +0.143 | -0.027 | [-0.270, +0.219] | +0.105 | n >= 100 |
| ETH | M15 | DOWN/HIGH/WEEKEND | 63 | -0.093 | -0.332 | [-0.656, +0.017] | -0.057 | THIN (under 100) |
| ETH | M15 | DOWN/LOW/WEEKDAY | 16 | +0.404 | +0.018 | — | +0.495 | CANNOT SEPARATE |
| ETH | M15 | DOWN/LOW/WEEKEND | 4 | +0.909 | +0.326 | — | +0.395 | CANNOT SEPARATE |
| ETH | M15 | FLAT/HIGH/WEEKDAY | 159 | -0.071 | -0.275 | [-0.514, -0.034] | -0.017 | n >= 100 |
| ETH | M15 | FLAT/HIGH/WEEKEND | 63 | -0.176 | -0.475 | [-0.825, -0.096] | -0.253 | THIN (under 100) |
| ETH | M15 | FLAT/LOW/WEEKDAY | 102 | -0.197 | -0.461 | [-0.667, -0.222] | -0.276 | n >= 100 |
| ETH | M15 | FLAT/LOW/WEEKEND | 46 | +0.100 | -0.397 | [-0.764, +0.040] | +0.045 | THIN (under 100) |
| ETH | M15 | UP/HIGH/WEEKDAY | 172 | -0.053 | -0.245 | [-0.415, -0.062] | -0.024 | n >= 100 |
| ETH | M15 | UP/HIGH/WEEKEND | 77 | +0.023 | -0.258 | [-0.572, +0.080] | -0.032 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKDAY | 89 | +0.253 | +0.073 | [-0.267, +0.386] | +0.225 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKEND | 35 | +0.607 | +0.335 | [-0.262, +0.971] | +0.492 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 28 | -0.150 | -0.234 | [-0.703, +0.280] | -0.281 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKEND | 12 | -0.312 | -0.442 | — | -0.324 | CANNOT SEPARATE |
| ETH | H1 | DOWN/LOW/WEEKDAY | 4 | -0.172 | -0.327 | — | -0.400 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 21 | +0.078 | -0.018 | [-0.562, +0.545] | +0.100 | THIN (under 100) |
| ETH | H1 | FLAT/HIGH/WEEKEND | 18 | -0.294 | -0.424 | — | -0.333 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKDAY | 25 | +0.272 | +0.169 | [-0.278, +0.551] | +0.400 | THIN (under 100) |
| ETH | H1 | FLAT/LOW/WEEKEND | 9 | +0.212 | +0.028 | — | +0.278 | CANNOT SEPARATE |
| ETH | H1 | UP/HIGH/WEEKDAY | 45 | +0.086 | +0.008 | [-0.383, +0.425] | +0.093 | THIN (under 100) |
| ETH | H1 | UP/HIGH/WEEKEND | 18 | -0.110 | -0.267 | — | -0.229 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKDAY | 24 | +0.242 | +0.171 | [-0.373, +0.680] | +0.087 | THIN (under 100) |
| ETH | H1 | UP/LOW/WEEKEND | 9 | +1.065 | +0.956 | — | +0.487 | CANNOT SEPARATE |
| SOL | M15 | DOWN/HIGH/WEEKDAY | 132 | +0.011 | -0.114 | [-0.340, +0.138] | -0.073 | n >= 100 |
| SOL | M15 | DOWN/HIGH/WEEKEND | 59 | +0.121 | -0.045 | [-0.358, +0.314] | +0.056 | THIN (under 100) |
| SOL | M15 | DOWN/LOW/WEEKDAY | 58 | -0.029 | -0.191 | [-0.531, +0.196] | -0.118 | THIN (under 100) |
| SOL | M15 | DOWN/LOW/WEEKEND | 21 | -0.089 | -0.319 | [-0.773, +0.276] | -0.079 | THIN (under 100) |
| SOL | M15 | FLAT/HIGH/WEEKDAY | 68 | +0.246 | +0.124 | [-0.221, +0.486] | +0.162 | THIN (under 100) |
| SOL | M15 | FLAT/HIGH/WEEKEND | 24 | +0.306 | +0.118 | [-0.334, +0.712] | +0.276 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKDAY | 108 | +0.096 | -0.070 | [-0.276, +0.162] | +0.098 | n >= 100 |
| SOL | M15 | FLAT/LOW/WEEKEND | 59 | -0.016 | -0.239 | [-0.535, +0.099] | -0.118 | THIN (under 100) |
| SOL | M15 | UP/HIGH/WEEKDAY | 131 | +0.104 | -0.005 | [-0.207, +0.242] | +0.101 | n >= 100 |
| SOL | M15 | UP/HIGH/WEEKEND | 58 | -0.229 | -0.366 | [-0.696, -0.088] | -0.258 | THIN (under 100) |
| SOL | M15 | UP/LOW/WEEKDAY | 233 | +0.096 | -0.046 | [-0.207, +0.120] | +0.126 | n >= 100 |
| SOL | M15 | UP/LOW/WEEKEND | 86 | -0.040 | -0.241 | [-0.531, +0.028] | -0.125 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 32 | -0.306 | -0.361 | [-0.716, +0.066] | -0.314 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKEND | 8 | +0.453 | +0.381 | — | +0.683 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKDAY | 16 | +0.401 | +0.327 | — | +0.580 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKEND | 3 | -1.000 | -1.137 | — | -0.758 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 12 | -0.598 | -0.657 | — | -0.460 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKEND | 7 | +0.455 | +0.388 | — | -0.094 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKDAY | 23 | -0.116 | -0.183 | [-0.662, +0.339] | +0.013 | THIN (under 100) |
| SOL | H1 | FLAT/LOW/WEEKEND | 15 | -0.031 | -0.148 | — | -0.021 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKDAY | 40 | -0.292 | -0.345 | [-0.690, -0.033] | -0.333 | THIN (under 100) |
| SOL | H1 | UP/HIGH/WEEKEND | 12 | -0.275 | -0.333 | — | -0.432 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKDAY | 64 | -0.146 | -0.216 | [-0.509, +0.072] | -0.164 | THIN (under 100) |
| SOL | H1 | UP/LOW/WEEKEND | 29 | +0.741 | +0.650 | [-0.047, +1.329] | +0.797 | THIN (under 100) |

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
| BTC | M15 | v1 | 945 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.079 [-0.178, +0.020]) |
| BTC | H1 | v1 | 221 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.005 [-0.186, +0.208]) |
| ETH | M15 | v1 | 989 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.010 [-0.086, +0.108]) |
| ETH | H1 | v1 | 213 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.005 [-0.185, +0.198]) |
| SOL | M15 | v1 | 1037 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.022 [-0.048, +0.093]) |
| SOL | H1 | v1 | 261 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.037 [-0.200, +0.137]) |

Chance alone at 5 % over 6 combinations: about 0.30 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
