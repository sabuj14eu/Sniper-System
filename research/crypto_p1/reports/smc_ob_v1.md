# Strategy smc-ob-v1, the order block after a break of structure (plan 5.11) — P1 offline report

Generated 2026-12-26T17:52:20Z · version `p1-strat-v1` · run wall-clock 7.4 s · market SPOT · venue Binance · source data.binance.vision 1m klines.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/smc_ob_v1.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 6 asset x timeframe combinations the PROVISIONAL verdicts are: NOT ROBUST: 6. See section 7.

## 2. Required data source

Binance SPOT 1m klines, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance spot's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

Ported from the SignalMesh Terminal `strategies.py` (commit ae89d33); a test compares every plan with the Terminal's own function on seeded bars. The Terminal runs it on these timeframes only, and so does this study. **One variant: tested as it is, nothing searched.** A ZONE plan is judged as a LIMIT at the NEAR edge of its zone (maker fee), cancelled when a bar of the study timeframe closes beyond the stop before the fill. The Terminal's own scoring has no fees; this one charges them.

- **Setup:** on the bar whose CLOSE breaks an external swing (strength 5), reading the 300 bars before it only: the break before it went the same way (a BOS, not a CHoCH), and the leg's order block (the last opposite-coloured candle within 10 bars before the leg's origin) exists and was not the block of an earlier break.
- **Plan:** zone = the block's low..high; stop = its far edge ∓ 0.5 ATR; TP1 = the broken level (no plan when that is under 1R from the middle of the block); TP2 = 127.2 % of the leg; 60 bars.
- **Not ported:** smc-ob-v2 (the same block, entered only after a rejection and a confirmation): NOT DONE in this pass.

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL|; cost = fee in (10 bps maker for a limit, 10 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `version` | why |
|---|---|---|---|
| BTC | M15 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | H1 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | M15 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | H1 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | M15 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | H1 | v1 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.46 |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 1 (v1); combinations (asset x timeframe) tested: 6; variant runs in total: 6. If nothing here had any edge, a 5 % test over 6 combinations would still pass about **0.30** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | v1 **selected** | 1266 | 44 | 53.0 % | -0.025 [-0.100, +0.052] | -0.619 [-0.731, -0.513] | -1.213 [-1.399, -1.052] | -0.518 | -0.102 [-0.211, +0.000] | -2.33 |
| BTC | H1 | v1 **selected** | 308 | 4 | 48.1 % | -0.118 [-0.254, +0.020] | -0.385 [-0.536, -0.242] | -0.652 [-0.840, -0.479] | -0.210 | -0.175 [-0.328, -0.026] | -2.09 |
| ETH | M15 | v1 **selected** | 1415 | 34 | 52.4 % | +0.031 [-0.043, +0.110] | -0.448 [-0.534, -0.361] | -0.927 [-1.063, -0.802] | -0.443 | -0.005 [-0.086, +0.078] | -0.12 |
| ETH | H1 | v1 **selected** | 299 | 4 | 51.8 % | -0.071 [-0.221, +0.093] | -0.261 [-0.412, -0.105] | -0.451 [-0.608, -0.293] | -0.216 | -0.045 [-0.206, +0.116] | -0.52 |
| SOL | M15 | v1 **selected** | 1383 | 20 | 51.3 % | -0.032 [-0.105, +0.038] | -0.292 [-0.368, -0.216] | -0.551 [-0.632, -0.468] | -0.276 | -0.016 [-0.090, +0.060] | -0.39 |
| SOL | H1 | v1 **selected** | 355 | 3 | 53.2 % | +0.048 [-0.108, +0.207] | -0.076 [-0.228, +0.081] | -0.199 [-0.361, -0.036] | -0.112 | +0.037 [-0.119, +0.192] | +0.46 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | v1 | 959 | 24 | 48.3 % | -0.050 [-0.138, +0.037] | -0.861 [-0.963, -0.762] | -1.672 [-1.808, -1.539] | -0.773 | -0.088 [-0.190, +0.015] | -1.77 |
| BTC | H1 | v1 | 223 | 4 | 49.8 % | +0.046 [-0.160, +0.282] | -0.306 [-0.517, -0.075] | -0.657 [-0.867, -0.429] | -0.342 | +0.036 [-0.182, +0.256] | +0.34 |
| ETH | M15 | v1 | 1013 | 27 | 50.0 % | -0.006 [-0.091, +0.080] | -0.553 [-0.654, -0.455] | -1.100 [-1.239, -0.971] | -0.530 | -0.023 [-0.118, +0.076] | -0.47 |
| ETH | H1 | v1 | 218 | 2 | 56.4 % | +0.071 [-0.108, +0.270] | -0.157 [-0.345, +0.030] | -0.385 [-0.575, -0.183] | -0.162 | +0.005 [-0.199, +0.200] | +0.06 |
| SOL | M15 | v1 | 1053 | 14 | 53.4 % | +0.041 [-0.036, +0.122] | -0.292 [-0.371, -0.213] | -0.625 [-0.710, -0.543] | -0.297 | +0.005 [-0.076, +0.088] | +0.10 |
| SOL | H1 | v1 | 266 | 0 | 51.1 % | -0.094 [-0.263, +0.079] | -0.242 [-0.410, -0.077] | -0.391 [-0.559, -0.235] | -0.140 | -0.103 [-0.259, +0.071] | -1.13 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | TRAIN | 1778 | 458 | 0 | 44 | 790 | 358 | 118 | 8 | 2 | 0.434 | 1.40 |
| BTC | M15 | VALIDATE | 1354 | 371 | 0 | 24 | 607 | 278 | 74 | 0 | 0 | 0.682 | 1.38 |
| BTC | H1 | TRAIN | 445 | 131 | 0 | 4 | 205 | 83 | 20 | 2 | 0 | 0.195 | 1.40 |
| BTC | H1 | VALIDATE | 317 | 89 | 0 | 4 | 137 | 64 | 22 | 0 | 1 | 0.301 | 1.32 |
| ETH | M15 | TRAIN | 2011 | 553 | 0 | 34 | 877 | 424 | 114 | 7 | 2 | 0.352 | 1.40 |
| ETH | M15 | VALIDATE | 1433 | 391 | 0 | 27 | 634 | 304 | 75 | 0 | 2 | 0.469 | 1.37 |
| ETH | H1 | TRAIN | 431 | 123 | 0 | 4 | 193 | 79 | 27 | 5 | 0 | 0.151 | 1.43 |
| ETH | H1 | VALIDATE | 335 | 114 | 0 | 2 | 131 | 67 | 20 | 0 | 1 | 0.214 | 1.42 |
| SOL | M15 | TRAIN | 1996 | 587 | 0 | 20 | 870 | 399 | 114 | 4 | 2 | 0.221 | 1.42 |
| SOL | M15 | VALIDATE | 1467 | 399 | 0 | 14 | 631 | 344 | 78 | 0 | 1 | 0.305 | 1.42 |
| SOL | H1 | TRAIN | 500 | 131 | 0 | 3 | 218 | 112 | 25 | 10 | 1 | 0.105 | 1.42 |
| SOL | H1 | VALIDATE | 376 | 109 | 0 | 0 | 177 | 72 | 17 | 0 | 1 | 0.136 | 1.45 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | TRAIN | 1266 | 44 | 41 | -0.025 | -0.056 | -0.058 | -0.619 | -0.664 | -0.666 |
| BTC | M15 | VALIDATE | 959 | 24 | 24 | -0.050 | -0.074 | -0.074 | -0.861 | -0.895 | -0.895 |
| BTC | H1 | TRAIN | 308 | 4 | 4 | -0.118 | -0.129 | -0.129 | -0.385 | -0.399 | -0.399 |
| BTC | H1 | VALIDATE | 223 | 4 | 4 | +0.046 | +0.027 | +0.027 | -0.306 | -0.336 | -0.336 |
| ETH | M15 | TRAIN | 1415 | 34 | 34 | +0.031 | +0.007 | +0.007 | -0.448 | -0.481 | -0.481 |
| ETH | M15 | VALIDATE | 1013 | 27 | 27 | -0.006 | -0.032 | -0.032 | -0.553 | -0.586 | -0.586 |
| ETH | H1 | TRAIN | 299 | 4 | 4 | -0.071 | -0.084 | -0.084 | -0.261 | -0.277 | -0.277 |
| ETH | H1 | VALIDATE | 218 | 2 | 2 | +0.071 | +0.062 | +0.062 | -0.157 | -0.168 | -0.168 |
| SOL | M15 | TRAIN | 1383 | 20 | 19 | -0.032 | -0.045 | -0.046 | -0.292 | -0.306 | -0.307 |
| SOL | M15 | VALIDATE | 1053 | 14 | 14 | +0.041 | +0.027 | +0.027 | -0.292 | -0.306 | -0.306 |
| SOL | H1 | TRAIN | 355 | 3 | 3 | +0.048 | +0.039 | +0.039 | -0.076 | -0.085 | -0.085 |
| SOL | H1 | VALIDATE | 266 | 0 | 0 | -0.094 | -0.094 | -0.094 | -0.242 | -0.242 | -0.242 |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | M15 | TRAIN | -0.025 | +0.066 | -0.091 [-0.171, -0.007] | +0.594 | +0.583 |
| BTC | M15 | VALIDATE | -0.050 | +0.023 | -0.073 [-0.165, +0.019] | +0.811 | +0.796 |
| BTC | H1 | TRAIN | -0.118 | +0.039 | -0.157 [-0.291, -0.010] | +0.267 | +0.249 |
| BTC | H1 | VALIDATE | +0.046 | +0.007 | +0.039 [-0.174, +0.262] | +0.351 | +0.349 |
| ETH | M15 | TRAIN | +0.031 | +0.027 | +0.004 [-0.069, +0.081] | +0.479 | +0.470 |
| ETH | M15 | VALIDATE | -0.006 | +0.005 | -0.011 [-0.098, +0.080] | +0.547 | +0.535 |
| ETH | H1 | TRAIN | -0.071 | -0.025 | -0.046 [-0.213, +0.114] | +0.190 | +0.191 |
| ETH | H1 | VALIDATE | +0.071 | +0.074 | -0.002 [-0.189, +0.206] | +0.228 | +0.236 |
| SOL | M15 | TRAIN | -0.032 | -0.016 | -0.016 [-0.091, +0.059] | +0.260 | +0.260 |
| SOL | M15 | VALIDATE | +0.041 | +0.035 | +0.006 [-0.076, +0.086] | +0.333 | +0.332 |
| SOL | H1 | TRAIN | +0.048 | +0.010 | +0.037 [-0.109, +0.188] | +0.123 | +0.123 |
| SOL | H1 | VALIDATE | -0.094 | +0.010 | -0.103 [-0.272, +0.066] | +0.148 | +0.149 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ |
|---|---|---|---|---|---|
| BTC | M15 | 25975 | 5000 | 459 | 0 |
| BTC | H1 | 6493 | 5000 | 131 | 0 |
| ETH | M15 | 25975 | 5000 | 512 | 0 |
| ETH | H1 | 6493 | 5000 | 130 | 0 |
| SOL | M15 | 24159 | 5000 | 482 | 0 |
| SOL | H1 | 6039 | 5000 | 132 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | M15 | DOWN/HIGH/WEEKDAY | 46 | +0.376 | -0.127 | [-0.574, +0.259] | +0.305 | THIN (under 100) |
| BTC | M15 | DOWN/HIGH/WEEKEND | 26 | +0.020 | -0.866 | [-1.411, -0.388] | +0.080 | THIN (under 100) |
| BTC | M15 | DOWN/LOW/WEEKDAY | 19 | -0.203 | -1.085 | — | -0.131 | CANNOT SEPARATE |
| BTC | M15 | DOWN/LOW/WEEKEND | 9 | -0.191 | -1.707 | — | -0.093 | CANNOT SEPARATE |
| BTC | M15 | FLAT/HIGH/WEEKDAY | 206 | -0.106 | -0.641 | [-0.819, -0.458] | -0.150 | n >= 100 |
| BTC | M15 | FLAT/HIGH/WEEKEND | 84 | -0.206 | -1.170 | [-1.524, -0.812] | -0.275 | THIN (under 100) |
| BTC | M15 | FLAT/LOW/WEEKDAY | 154 | +0.073 | -0.713 | [-0.984, -0.437] | +0.057 | n >= 100 |
| BTC | M15 | FLAT/LOW/WEEKEND | 83 | +0.171 | -1.430 | [-1.839, -1.039] | +0.119 | THIN (under 100) |
| BTC | M15 | UP/HIGH/WEEKDAY | 91 | -0.025 | -0.554 | [-0.843, -0.258] | -0.112 | THIN (under 100) |
| BTC | M15 | UP/HIGH/WEEKEND | 53 | -0.205 | -1.190 | [-1.515, -0.796] | -0.112 | THIN (under 100) |
| BTC | M15 | UP/LOW/WEEKDAY | 138 | -0.178 | -0.866 | [-1.067, -0.635] | -0.257 | n >= 100 |
| BTC | M15 | UP/LOW/WEEKEND | 50 | -0.183 | -1.389 | [-1.806, -0.908] | -0.201 | THIN (under 100) |
| BTC | H1 | DOWN/HIGH/WEEKDAY | 11 | -0.260 | -0.472 | — | -0.079 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKEND | 4 | +0.023 | -0.260 | — | +0.085 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKDAY | 5 | +0.435 | +0.065 | — | +0.592 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKEND | 1 | -1.000 | -2.211 | — | -1.841 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 48 | -0.228 | -0.476 | [-0.799, -0.093] | -0.327 | THIN (under 100) |
| BTC | H1 | FLAT/HIGH/WEEKEND | 18 | +0.207 | -0.229 | — | +0.173 | CANNOT SEPARATE |
| BTC | H1 | FLAT/LOW/WEEKDAY | 37 | -0.039 | -0.409 | [-0.882, +0.104] | -0.024 | THIN (under 100) |
| BTC | H1 | FLAT/LOW/WEEKEND | 14 | +0.485 | -0.135 | — | +0.462 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKDAY | 23 | -0.137 | -0.358 | [-0.978, +0.456] | -0.131 | THIN (under 100) |
| BTC | H1 | UP/HIGH/WEEKEND | 11 | -1.000 | -1.438 | — | -0.862 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKDAY | 34 | +0.266 | -0.032 | [-0.512, +0.583] | +0.328 | THIN (under 100) |
| BTC | H1 | UP/LOW/WEEKEND | 17 | +1.101 | +0.531 | — | +0.928 | CANNOT SEPARATE |
| ETH | M15 | DOWN/HIGH/WEEKDAY | 164 | +0.136 | -0.248 | [-0.473, -0.035] | +0.086 | n >= 100 |
| ETH | M15 | DOWN/HIGH/WEEKEND | 66 | -0.125 | -0.698 | [-1.001, -0.394] | -0.075 | THIN (under 100) |
| ETH | M15 | DOWN/LOW/WEEKDAY | 20 | +0.390 | -0.599 | [-1.089, +1.194] | +0.122 | THIN (under 100) |
| ETH | M15 | DOWN/LOW/WEEKEND | 3 | -1.000 | -2.405 | — | -1.748 | CANNOT SEPARATE |
| ETH | M15 | FLAT/HIGH/WEEKDAY | 170 | +0.005 | -0.465 | [-0.680, -0.240] | +0.072 | n >= 100 |
| ETH | M15 | FLAT/HIGH/WEEKEND | 70 | -0.219 | -0.917 | [-1.249, -0.638] | -0.256 | THIN (under 100) |
| ETH | M15 | FLAT/LOW/WEEKDAY | 107 | -0.317 | -0.920 | [-1.119, -0.684] | -0.257 | n >= 100 |
| ETH | M15 | FLAT/LOW/WEEKEND | 45 | +0.055 | -1.210 | [-1.729, -0.699] | -0.141 | THIN (under 100) |
| ETH | M15 | UP/HIGH/WEEKDAY | 163 | -0.122 | -0.541 | [-0.719, -0.379] | -0.155 | n >= 100 |
| ETH | M15 | UP/HIGH/WEEKEND | 75 | +0.034 | -0.624 | [-0.956, -0.272] | +0.098 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKDAY | 93 | +0.265 | -0.151 | [-0.484, +0.171] | +0.202 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKEND | 37 | +0.376 | -0.247 | [-0.743, +0.312] | +0.250 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 28 | -0.145 | -0.345 | [-0.821, +0.174] | -0.103 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKEND | 14 | -0.390 | -0.675 | — | -0.489 | CANNOT SEPARATE |
| ETH | H1 | DOWN/LOW/WEEKDAY | 5 | -0.292 | -0.623 | — | -0.508 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 25 | +0.066 | -0.156 | [-0.726, +0.357] | +0.016 | THIN (under 100) |
| ETH | H1 | FLAT/HIGH/WEEKEND | 20 | -0.253 | -0.516 | [-1.013, +0.091] | -0.264 | THIN (under 100) |
| ETH | H1 | FLAT/LOW/WEEKDAY | 27 | +0.335 | +0.099 | [-0.412, +0.587] | +0.381 | THIN (under 100) |
| ETH | H1 | FLAT/LOW/WEEKEND | 9 | +0.173 | -0.247 | — | -0.174 | CANNOT SEPARATE |
| ETH | H1 | UP/HIGH/WEEKDAY | 40 | +0.012 | -0.161 | [-0.558, +0.289] | +0.053 | THIN (under 100) |
| ETH | H1 | UP/HIGH/WEEKEND | 18 | +0.316 | +0.041 | — | +0.294 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKDAY | 24 | +0.180 | +0.028 | [-0.537, +0.585] | -0.057 | THIN (under 100) |
| ETH | H1 | UP/LOW/WEEKEND | 8 | +1.098 | +0.852 | — | +0.448 | CANNOT SEPARATE |
| SOL | M15 | DOWN/HIGH/WEEKDAY | 133 | -0.051 | -0.321 | [-0.574, -0.054] | -0.109 | n >= 100 |
| SOL | M15 | DOWN/HIGH/WEEKEND | 52 | -0.204 | -0.572 | [-0.849, -0.304] | -0.226 | THIN (under 100) |
| SOL | M15 | DOWN/LOW/WEEKDAY | 54 | +0.115 | -0.259 | [-0.620, +0.297] | -0.091 | THIN (under 100) |
| SOL | M15 | DOWN/LOW/WEEKEND | 20 | -0.358 | -0.832 | [-1.261, -0.268] | -0.492 | THIN (under 100) |
| SOL | M15 | FLAT/HIGH/WEEKDAY | 68 | +0.186 | -0.079 | [-0.354, +0.167] | +0.154 | THIN (under 100) |
| SOL | M15 | FLAT/HIGH/WEEKEND | 26 | +0.534 | +0.143 | [-0.453, +0.786] | +0.552 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKDAY | 114 | +0.162 | -0.218 | [-0.432, +0.003] | +0.147 | n >= 100 |
| SOL | M15 | FLAT/LOW/WEEKEND | 61 | -0.117 | -0.624 | [-0.884, -0.353] | -0.137 | THIN (under 100) |
| SOL | M15 | UP/HIGH/WEEKDAY | 139 | +0.009 | -0.226 | [-0.412, -0.016] | +0.014 | n >= 100 |
| SOL | M15 | UP/HIGH/WEEKEND | 64 | -0.241 | -0.527 | [-0.780, -0.315] | -0.150 | THIN (under 100) |
| SOL | M15 | UP/LOW/WEEKDAY | 241 | +0.155 | -0.161 | [-0.318, +0.041] | +0.123 | n >= 100 |
| SOL | M15 | UP/LOW/WEEKEND | 81 | +0.000 | -0.445 | [-0.774, -0.121] | -0.114 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 34 | -0.416 | -0.531 | [-0.889, -0.092] | -0.482 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKEND | 10 | +0.407 | +0.258 | — | +0.629 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKDAY | 15 | +0.341 | +0.176 | — | +0.466 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKEND | 3 | -1.000 | -1.263 | — | -0.886 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 10 | -0.679 | -0.807 | — | -0.663 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKEND | 8 | +0.504 | +0.379 | — | +0.299 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKDAY | 26 | -0.113 | -0.263 | [-0.737, +0.263] | +0.030 | THIN (under 100) |
| SOL | H1 | FLAT/LOW/WEEKEND | 14 | +0.062 | -0.207 | — | -0.058 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKDAY | 42 | -0.404 | -0.513 | [-0.852, -0.231] | -0.417 | THIN (under 100) |
| SOL | H1 | UP/HIGH/WEEKEND | 14 | -0.367 | -0.484 | — | -0.260 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKDAY | 63 | -0.092 | -0.239 | [-0.569, +0.082] | -0.171 | THIN (under 100) |
| SOL | H1 | UP/LOW/WEEKEND | 27 | +0.582 | +0.384 | [-0.310, +1.058] | +0.543 | THIN (under 100) |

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
| BTC | M15 | v1 | 959 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.073 [-0.165, +0.019]) |
| BTC | H1 | v1 | 223 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.039 [-0.174, +0.262]) |
| ETH | M15 | v1 | 1013 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.011 [-0.098, +0.080]) |
| ETH | H1 | v1 | 218 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.002 [-0.189, +0.206]) |
| SOL | M15 | v1 | 1053 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.006 [-0.076, +0.086]) |
| SOL | H1 | v1 | 266 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.103 [-0.272, +0.066]) |

Chance alone at 5 % over 6 combinations: about 0.30 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
