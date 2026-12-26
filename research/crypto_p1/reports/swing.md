# Swing setups (plan 5.7) — P1 offline report

Generated 2026-12-26T17:28:44Z · version `p1-v1` · run wall-clock 93.6 s · market SPOT · venue Binance · source data.binance.vision 1m klines.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/swing.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 15 asset x timeframe combinations the PROVISIONAL verdicts are: NOT ROBUST: 12, NOT WORTH THE COST: 3. See section 7.

## 2. Required data source

Binance SPOT 1m klines, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance spot's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

Ported from the SignalMesh Terminal `swingsetups.py` (swing-setups-v1, commit ae89d33); a test compares the port with the Terminal's own code.

- **Swing:** confirmed pivot of strength 5, known 5 bars later; HH / LH / HL / LL against the previous confirmed swing of its kind.
- **Pattern, on the swing bar itself:** at a swing low: hammer (lower wick > body, upper wick < body), inverted hammer, bullish engulfing → BUY; at a swing high: shooting star, hanging man, bearish engulfing → SELL.
- **Plan:** entry = the close of the confirming bar; SL = swing extreme ∓ 0.5 ATR(14, Wilder); TP1 = 1R; TP2 = the newest confirmed opposite swing when it lies beyond TP1, else 2R. Recorded only past the first 120 bars of a continuous run and when the previous same-kind and opposite swings are within 100 bars (the Terminal's `trusted` rule). Horizon 50 bars.
- **Entry judged here:** a MARKET fill at the OPEN of the first 1m bar after the confirming bar closed (the brief: no entry on the bar that made the setup). Levels stay as planned from the close; R = |close − SL|.
- **One variant only** (strength 5): plan 5.7 declares no family.

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL|; cost = fee in (10 bps maker for a limit, 10 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `pivot_strength` | why |
|---|---|---|---|
| BTC | M1 | 5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 35.03 |
| BTC | M5 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | M15 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | H1 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | H4 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | M1 | 5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 30.82 |
| ETH | M5 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | M15 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | H1 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | H4 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | M1 | 5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 9.13 |
| SOL | M5 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | M15 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | H1 | 5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.32 |
| SOL | H4 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 1 (5); combinations (asset x timeframe) tested: 15; variant runs in total: 15. If nothing here had any edge, a 5 % test over 15 combinations would still pass about **0.75** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 5 **selected** | 72789 | 133 | 44.5 % | -0.008 [-0.018, +0.002] | -1.882 [-2.058, -1.726] | -3.757 [-4.105, -3.430] | -2.315 | +0.433 [+0.267, +0.601] | +35.03 |
| BTC | M5 | 5 **selected** | 16020 | 5 | 43.5 % | -0.047 [-0.064, -0.029] | -0.823 [-0.892, -0.758] | -1.599 [-1.737, -1.474] | -0.803 | -0.020 [-0.079, +0.041] | -1.72 |
| BTC | M15 | 5 **selected** | 5514 | 1 | 44.0 % | -0.038 [-0.069, -0.007] | -0.476 [-0.531, -0.424] | -0.915 [-1.007, -0.825] | -0.432 | -0.044 [-0.093, +0.005] | -2.40 |
| BTC | H1 | 5 **selected** | 1367 | 1 | 41.8 % | -0.078 [-0.140, -0.012] | -0.287 [-0.352, -0.214] | -0.495 [-0.571, -0.414] | -0.199 | -0.088 [-0.153, -0.016] | -2.50 |
| BTC | H4 | 5 **selected** | 260 | 0 | 43.8 % | -0.088 [-0.223, +0.060] | -0.185 [-0.322, -0.045] | -0.282 [-0.426, -0.138] | -0.126 | -0.059 [-0.205, +0.084] | -0.72 |
| ETH | M1 | 5 **selected** | 71632 | 121 | 45.2 % | +0.022 [+0.010, +0.033] | -1.521 [-1.668, -1.393] | -3.064 [-3.352, -2.795] | -1.813 | +0.291 [+0.151, +0.428] | +30.82 |
| ETH | M5 | 5 **selected** | 15767 | 10 | 44.6 % | -0.020 [-0.040, -0.001] | -0.664 [-0.733, -0.601] | -1.308 [-1.444, -1.175] | -0.642 | -0.022 [-0.083, +0.031] | -1.87 |
| ETH | M15 | 5 **selected** | 5431 | 3 | 45.3 % | +0.004 [-0.029, +0.037] | -0.350 [-0.397, -0.301] | -0.705 [-0.785, -0.632] | -0.340 | -0.010 [-0.055, +0.032] | -0.56 |
| ETH | H1 | 5 **selected** | 1309 | 1 | 43.2 % | -0.063 [-0.120, -0.008] | -0.224 [-0.283, -0.166] | -0.384 [-0.449, -0.316] | -0.153 | -0.071 [-0.132, -0.013] | -2.01 |
| ETH | H4 | 5 **selected** | 240 | 0 | 39.6 % | -0.129 [-0.268, +0.009] | -0.211 [-0.344, -0.070] | -0.293 [-0.428, -0.151] | -0.083 | -0.127 [-0.260, +0.009] | -1.65 |
| SOL | M1 | 5 **selected** | 58932 | 157 | 46.1 % | +0.037 [+0.023, +0.051] | -0.809 [-0.864, -0.758] | -1.655 [-1.758, -1.559] | -0.868 | +0.059 [+0.019, +0.096] | +9.13 |
| SOL | M5 | 5 **selected** | 13456 | 1 | 45.5 % | +0.005 [-0.018, +0.026] | -0.357 [-0.391, -0.325] | -0.719 [-0.771, -0.667] | -0.348 | -0.009 [-0.036, +0.020] | -0.73 |
| SOL | M15 | 5 **selected** | 4681 | 1 | 45.0 % | -0.002 [-0.037, +0.034] | -0.205 [-0.242, -0.167] | -0.408 [-0.454, -0.363] | -0.183 | -0.022 [-0.061, +0.016] | -1.09 |
| SOL | H1 | 5 **selected** | 1222 | 0 | 45.4 % | +0.014 [-0.059, +0.088] | -0.081 [-0.150, -0.007] | -0.176 [-0.250, -0.104] | -0.093 | +0.012 [-0.067, +0.087] | +0.32 |
| SOL | H4 | 5 **selected** | 211 | 0 | 43.1 % | -0.048 [-0.204, +0.117] | -0.096 [-0.253, +0.061] | -0.145 [-0.308, +0.019] | +0.025 | -0.121 [-0.273, +0.055] | -1.31 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 5 | 42623 | 79 | 45.2 % | +0.040 [+0.024, +0.055] | -2.596 [-2.758, -2.449] | -5.231 [-5.565, -4.924] | -3.118 | +0.522 [+0.384, +0.669] | +24.80 |
| BTC | M5 | 5 | 10481 | 4 | 44.5 % | -0.012 [-0.035, +0.010] | -1.069 [-1.136, -1.005] | -2.127 [-2.257, -2.006] | -1.060 | -0.009 [-0.064, +0.048] | -0.60 |
| BTC | M15 | 5 | 3659 | 0 | 43.6 % | -0.043 [-0.084, +0.000] | -0.619 [-0.675, -0.558] | -1.196 [-1.283, -1.105] | -0.560 | -0.059 [-0.114, -0.007] | -2.67 |
| BTC | H1 | 5 | 918 | 0 | 43.0 % | -0.063 [-0.143, +0.014] | -0.304 [-0.383, -0.219] | -0.545 [-0.631, -0.456] | -0.191 | -0.113 [-0.196, -0.033] | -2.55 |
| BTC | H4 | 5 | 230 | 0 | 40.4 % | -0.158 [-0.316, +0.008] | -0.267 [-0.420, -0.099] | -0.376 [-0.538, -0.215] | -0.110 | -0.157 [-0.317, +0.004] | -1.80 |
| ETH | M1 | 5 | 47486 | 62 | 45.4 % | +0.025 [+0.011, +0.040] | -1.788 [-1.895, -1.688] | -3.601 [-3.821, -3.387] | -1.926 | +0.138 [+0.044, +0.231] | +14.62 |
| ETH | M5 | 5 | 10752 | 5 | 44.9 % | +0.005 [-0.018, +0.030] | -0.730 [-0.790, -0.674] | -1.465 [-1.575, -1.363] | -0.701 | -0.029 [-0.075, +0.017] | -2.12 |
| ETH | M15 | 5 | 3534 | 0 | 44.9 % | -0.007 [-0.046, +0.031] | -0.413 [-0.465, -0.358] | -0.820 [-0.899, -0.742] | -0.374 | -0.039 [-0.084, +0.009] | -1.67 |
| ETH | H1 | 5 | 864 | 0 | 43.9 % | -0.056 [-0.139, +0.031] | -0.229 [-0.317, -0.143] | -0.402 [-0.494, -0.305] | -0.171 | -0.058 [-0.146, +0.028] | -1.33 |
| ETH | H4 | 5 | 234 | 0 | 42.3 % | -0.065 [-0.194, +0.071] | -0.143 [-0.276, +0.004] | -0.222 [-0.346, -0.079] | -0.059 | -0.084 [-0.222, +0.059] | -0.98 |
| SOL | M1 | 5 | 44365 | 55 | 46.1 % | +0.026 [+0.015, +0.036] | -1.118 [-1.178, -1.059] | -2.262 [-2.381, -2.148] | -1.137 | +0.019 [-0.025, +0.064] | +2.60 |
| SOL | M5 | 5 | 9747 | 1 | 45.0 % | -0.012 [-0.034, +0.011] | -0.476 [-0.507, -0.442] | -0.940 [-0.989, -0.889] | -0.450 | -0.026 [-0.056, +0.003] | -1.85 |
| SOL | M15 | 5 | 3325 | 0 | 43.5 % | -0.049 [-0.089, -0.010] | -0.310 [-0.350, -0.268] | -0.570 [-0.616, -0.523] | -0.252 | -0.058 [-0.099, -0.016] | -2.46 |
| SOL | H1 | 5 | 844 | 0 | 43.1 % | -0.036 [-0.112, +0.040] | -0.158 [-0.232, -0.082] | -0.280 [-0.358, -0.202] | -0.103 | -0.055 [-0.128, +0.027] | -1.19 |
| SOL | H4 | 5 | 213 | 0 | 38.0 % | -0.193 [-0.332, -0.044] | -0.252 [-0.388, -0.111] | -0.310 [-0.446, -0.169] | -0.023 | -0.229 [-0.378, -0.067] | -2.62 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 72928 | 0 | 0 | 133 | 40470 | 17012 | 15307 | 5 | 1 | 1.238 | 2.42 |
| BTC | M1 | VALIDATE | 42703 | 0 | 0 | 79 | 24080 | 10295 | 8248 | 0 | 1 | 1.759 | 2.76 |
| BTC | M5 | TRAIN | 16038 | 0 | 0 | 5 | 8959 | 3729 | 3332 | 12 | 1 | 0.547 | 2.29 |
| BTC | M5 | VALIDATE | 10489 | 0 | 0 | 4 | 5840 | 2500 | 2141 | 0 | 4 | 0.785 | 2.44 |
| BTC | M15 | TRAIN | 5534 | 0 | 0 | 1 | 3093 | 1312 | 1109 | 16 | 3 | 0.319 | 2.20 |
| BTC | M15 | VALIDATE | 3662 | 0 | 0 | 0 | 2037 | 867 | 755 | 0 | 3 | 0.435 | 2.23 |
| BTC | H1 | TRAIN | 1378 | 0 | 0 | 1 | 806 | 329 | 232 | 7 | 3 | 0.163 | 2.10 |
| BTC | H1 | VALIDATE | 922 | 0 | 0 | 0 | 521 | 210 | 187 | 0 | 4 | 0.198 | 2.24 |
| BTC | H4 | TRAIN | 268 | 0 | 0 | 0 | 149 | 57 | 54 | 2 | 6 | 0.076 | 2.11 |
| BTC | H4 | VALIDATE | 232 | 0 | 0 | 0 | 145 | 45 | 40 | 0 | 2 | 0.091 | 2.23 |
| ETH | M1 | TRAIN | 71763 | 0 | 0 | 121 | 39665 | 17471 | 14496 | 8 | 2 | 1.002 | 2.47 |
| ETH | M1 | VALIDATE | 47550 | 0 | 0 | 62 | 26567 | 11633 | 9286 | 0 | 2 | 1.301 | 2.61 |
| ETH | M5 | TRAIN | 15788 | 0 | 0 | 10 | 8830 | 3760 | 3177 | 8 | 3 | 0.442 | 2.31 |
| ETH | M5 | VALIDATE | 10760 | 0 | 0 | 5 | 6033 | 2724 | 1995 | 0 | 3 | 0.564 | 2.35 |
| ETH | M15 | TRAIN | 5447 | 0 | 0 | 3 | 3012 | 1389 | 1030 | 9 | 4 | 0.259 | 2.19 |
| ETH | M15 | VALIDATE | 3536 | 0 | 0 | 0 | 1984 | 881 | 669 | 0 | 2 | 0.308 | 2.25 |
| ETH | H1 | TRAIN | 1321 | 0 | 0 | 1 | 761 | 320 | 228 | 9 | 2 | 0.122 | 2.11 |
| ETH | H1 | VALIDATE | 866 | 0 | 0 | 0 | 482 | 196 | 186 | 0 | 2 | 0.138 | 2.26 |
| ETH | H4 | TRAIN | 246 | 0 | 0 | 0 | 141 | 52 | 47 | 2 | 4 | 0.061 | 2.24 |
| ETH | H4 | VALIDATE | 234 | 0 | 0 | 0 | 139 | 61 | 34 | 0 | 0 | 0.066 | 2.13 |
| SOL | M1 | TRAIN | 59099 | 0 | 0 | 157 | 32432 | 14413 | 12087 | 8 | 2 | 0.619 | 2.28 |
| SOL | M1 | VALIDATE | 44421 | 0 | 0 | 55 | 24743 | 10917 | 8705 | 0 | 1 | 0.877 | 2.44 |
| SOL | M5 | TRAIN | 13472 | 0 | 0 | 1 | 7444 | 3263 | 2749 | 14 | 1 | 0.278 | 2.26 |
| SOL | M5 | VALIDATE | 9751 | 0 | 0 | 1 | 5477 | 2327 | 1943 | 0 | 3 | 0.380 | 2.31 |
| SOL | M15 | TRAIN | 4697 | 0 | 0 | 1 | 2601 | 1167 | 913 | 12 | 3 | 0.161 | 2.23 |
| SOL | M15 | VALIDATE | 3329 | 0 | 0 | 0 | 1928 | 764 | 633 | 0 | 4 | 0.213 | 2.22 |
| SOL | H1 | TRAIN | 1240 | 0 | 0 | 0 | 666 | 311 | 245 | 12 | 6 | 0.077 | 2.18 |
| SOL | H1 | VALIDATE | 847 | 0 | 0 | 0 | 493 | 200 | 151 | 0 | 3 | 0.104 | 2.23 |
| SOL | H4 | TRAIN | 217 | 0 | 0 | 0 | 123 | 49 | 39 | 3 | 3 | 0.038 | 2.14 |
| SOL | H4 | VALIDATE | 215 | 0 | 0 | 0 | 133 | 45 | 35 | 0 | 2 | 0.048 | 2.16 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 72789 | 133 | 109 | -0.008 | -0.009 | -0.010 | -1.882 | -1.888 | -1.889 |
| BTC | M1 | VALIDATE | 42623 | 79 | 70 | +0.040 | +0.038 | +0.038 | -2.596 | -2.610 | -2.611 |
| BTC | M5 | TRAIN | 16020 | 5 | 4 | -0.047 | -0.047 | -0.047 | -0.823 | -0.823 | -0.823 |
| BTC | M5 | VALIDATE | 10481 | 4 | 1 | -0.012 | -0.012 | -0.013 | -1.069 | -1.070 | -1.070 |
| BTC | M15 | TRAIN | 5514 | 1 | 1 | -0.038 | -0.038 | -0.038 | -0.476 | -0.476 | -0.476 |
| BTC | M15 | VALIDATE | 3659 | 0 | 0 | -0.043 | -0.043 | -0.043 | -0.619 | -0.619 | -0.619 |
| BTC | H1 | TRAIN | 1367 | 1 | 1 | -0.078 | -0.079 | -0.079 | -0.287 | -0.287 | -0.287 |
| BTC | H1 | VALIDATE | 918 | 0 | 0 | -0.063 | -0.063 | -0.063 | -0.304 | -0.304 | -0.304 |
| BTC | H4 | TRAIN | 260 | 0 | 0 | -0.088 | -0.088 | -0.088 | -0.185 | -0.185 | -0.185 |
| BTC | H4 | VALIDATE | 230 | 0 | 0 | -0.158 | -0.158 | -0.158 | -0.267 | -0.267 | -0.267 |
| ETH | M1 | TRAIN | 71632 | 121 | 97 | +0.022 | +0.020 | +0.020 | -1.521 | -1.527 | -1.528 |
| ETH | M1 | VALIDATE | 47486 | 62 | 56 | +0.025 | +0.024 | +0.024 | -1.788 | -1.796 | -1.796 |
| ETH | M5 | TRAIN | 15767 | 10 | 7 | -0.020 | -0.021 | -0.021 | -0.664 | -0.665 | -0.665 |
| ETH | M5 | VALIDATE | 10752 | 5 | 5 | +0.005 | +0.004 | +0.004 | -0.730 | -0.731 | -0.731 |
| ETH | M15 | TRAIN | 5431 | 3 | 1 | +0.004 | +0.004 | +0.004 | -0.350 | -0.351 | -0.351 |
| ETH | M15 | VALIDATE | 3534 | 0 | 0 | -0.007 | -0.007 | -0.007 | -0.413 | -0.413 | -0.413 |
| ETH | H1 | TRAIN | 1309 | 1 | 1 | -0.063 | -0.064 | -0.064 | -0.224 | -0.224 | -0.224 |
| ETH | H1 | VALIDATE | 864 | 0 | 0 | -0.056 | -0.056 | -0.056 | -0.229 | -0.229 | -0.229 |
| ETH | H4 | TRAIN | 240 | 0 | 0 | -0.129 | -0.129 | -0.129 | -0.211 | -0.211 | -0.211 |
| ETH | H4 | VALIDATE | 234 | 0 | 0 | -0.065 | -0.065 | -0.065 | -0.143 | -0.143 | -0.143 |
| SOL | M1 | TRAIN | 58932 | 157 | 142 | +0.037 | +0.034 | +0.034 | -0.809 | -0.819 | -0.819 |
| SOL | M1 | VALIDATE | 44365 | 55 | 46 | +0.026 | +0.025 | +0.024 | -1.118 | -1.123 | -1.123 |
| SOL | M5 | TRAIN | 13456 | 1 | 0 | +0.005 | +0.005 | +0.005 | -0.357 | -0.357 | -0.357 |
| SOL | M5 | VALIDATE | 9747 | 1 | 0 | -0.012 | -0.012 | -0.012 | -0.476 | -0.476 | -0.476 |
| SOL | M15 | TRAIN | 4681 | 1 | 0 | -0.002 | -0.002 | -0.003 | -0.205 | -0.205 | -0.205 |
| SOL | M15 | VALIDATE | 3325 | 0 | 0 | -0.049 | -0.049 | -0.049 | -0.310 | -0.310 | -0.310 |
| SOL | H1 | TRAIN | 1222 | 0 | 0 | +0.014 | +0.014 | +0.014 | -0.081 | -0.081 | -0.081 |
| SOL | H1 | VALIDATE | 844 | 0 | 0 | -0.036 | -0.036 | -0.036 | -0.158 | -0.158 | -0.158 |
| SOL | H4 | TRAIN | 211 | 0 | 0 | -0.048 | -0.048 | -0.048 | -0.096 | -0.096 | -0.096 |
| SOL | H4 | VALIDATE | 213 | 0 | 0 | -0.193 | -0.193 | -0.193 | -0.252 | -0.252 | -0.252 |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | -0.008 | +0.017 | -0.025 [-0.035, -0.014] | +1.874 | +2.332 |
| BTC | M1 | VALIDATE | +0.040 | +0.055 | -0.016 [-0.032, +0.000] | +2.636 | +3.173 |
| BTC | M5 | TRAIN | -0.047 | -0.001 | -0.045 [-0.062, -0.027] | +0.776 | +0.801 |
| BTC | M5 | VALIDATE | -0.012 | +0.011 | -0.023 [-0.047, +0.001] | +1.057 | +1.071 |
| BTC | M15 | TRAIN | -0.038 | -0.006 | -0.032 [-0.067, +0.001] | +0.439 | +0.426 |
| BTC | M15 | VALIDATE | -0.043 | +0.005 | -0.048 [-0.089, -0.006] | +0.577 | +0.565 |
| BTC | H1 | TRAIN | -0.078 | -0.003 | -0.075 [-0.137, -0.013] | +0.208 | +0.196 |
| BTC | H1 | VALIDATE | -0.063 | +0.044 | -0.107 [-0.184, -0.023] | +0.241 | +0.235 |
| BTC | H4 | TRAIN | -0.088 | -0.036 | -0.052 [-0.198, +0.098] | +0.097 | +0.090 |
| BTC | H4 | VALIDATE | -0.158 | -0.002 | -0.156 [-0.317, +0.010] | +0.109 | +0.108 |
| ETH | M1 | TRAIN | +0.022 | +0.027 | -0.006 [-0.017, +0.007] | +1.543 | +1.840 |
| ETH | M1 | VALIDATE | +0.025 | +0.040 | -0.015 [-0.029, -0.000] | +1.813 | +1.966 |
| ETH | M5 | TRAIN | -0.020 | +0.011 | -0.031 [-0.050, -0.012] | +0.644 | +0.653 |
| ETH | M5 | VALIDATE | +0.005 | +0.023 | -0.019 [-0.045, +0.007] | +0.735 | +0.725 |
| ETH | M15 | TRAIN | +0.004 | +0.002 | +0.003 [-0.032, +0.038] | +0.355 | +0.342 |
| ETH | M15 | VALIDATE | -0.007 | +0.021 | -0.028 [-0.066, +0.011] | +0.406 | +0.395 |
| ETH | H1 | TRAIN | -0.063 | +0.002 | -0.065 [-0.125, -0.006] | +0.160 | +0.155 |
| ETH | H1 | VALIDATE | -0.056 | +0.000 | -0.057 [-0.139, +0.033] | +0.173 | +0.171 |
| ETH | H4 | TRAIN | -0.129 | -0.007 | -0.121 [-0.253, +0.027] | +0.082 | +0.076 |
| ETH | H4 | VALIDATE | -0.065 | +0.019 | -0.084 [-0.223, +0.060] | +0.079 | +0.078 |
| SOL | M1 | TRAIN | +0.037 | +0.022 | +0.015 [+0.002, +0.029] | +0.846 | +0.890 |
| SOL | M1 | VALIDATE | +0.026 | +0.017 | +0.009 [-0.003, +0.020] | +1.144 | +1.154 |
| SOL | M5 | TRAIN | +0.005 | +0.014 | -0.009 [-0.031, +0.014] | +0.362 | +0.362 |
| SOL | M5 | VALIDATE | -0.012 | +0.010 | -0.021 [-0.045, +0.005] | +0.464 | +0.460 |
| SOL | M15 | TRAIN | -0.002 | +0.015 | -0.017 [-0.056, +0.020] | +0.203 | +0.198 |
| SOL | M15 | VALIDATE | -0.049 | +0.007 | -0.056 [-0.096, -0.015] | +0.260 | +0.259 |
| SOL | H1 | TRAIN | +0.014 | -0.001 | +0.015 [-0.058, +0.093] | +0.095 | +0.093 |
| SOL | H1 | VALIDATE | -0.036 | +0.015 | -0.051 [-0.131, +0.032] | +0.122 | +0.118 |
| SOL | H4 | TRAIN | -0.048 | +0.070 | -0.118 [-0.271, +0.047] | +0.048 | +0.045 |
| SOL | H4 | VALIDATE | -0.193 | +0.034 | -0.227 [-0.380, -0.064] | +0.058 | +0.057 |

### 5.4 With the structure / against it (descriptive split of the same trades; no verdict)

| asset | tf | segment | with: n | with: net R x1 | with: real − baseline | against: n | against: net R x1 | against: real − baseline |
|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 36761 | -1.978 | +0.466 | 36028 | -1.784 | +0.399 |
| BTC | M1 | VALIDATE | 21382 | -2.642 | +0.546 | 21241 | -2.550 | +0.498 |
| BTC | M5 | TRAIN | 8233 | -0.873 | -0.019 | 7787 | -0.771 | -0.021 |
| BTC | M5 | VALIDATE | 5457 | -1.097 | -0.000 | 5024 | -1.040 | -0.019 |
| BTC | M15 | TRAIN | 2866 | -0.539 | -0.074 | 2648 | -0.409 | -0.011 |
| BTC | M15 | VALIDATE | 1900 | -0.661 | -0.072 | 1759 | -0.574 | -0.045 |
| BTC | H1 | TRAIN | 716 | -0.281 | -0.079 | 651 | -0.292 | -0.097 |
| BTC | H1 | VALIDATE | 482 | -0.351 | -0.150 | 436 | -0.252 | -0.072 |
| BTC | H4 | TRAIN | 129 | -0.295 | -0.155 | 131 | -0.077 | +0.035 |
| BTC | H4 | VALIDATE | 124 | -0.432 | -0.334 | 106 | -0.075 | +0.050 |
| ETH | M1 | TRAIN | 36515 | -1.570 | +0.320 | 35117 | -1.471 | +0.262 |
| ETH | M1 | VALIDATE | 24373 | -1.852 | +0.155 | 23113 | -1.721 | +0.120 |
| ETH | M5 | TRAIN | 8117 | -0.698 | -0.021 | 7650 | -0.628 | -0.024 |
| ETH | M5 | VALIDATE | 5662 | -0.756 | -0.019 | 5090 | -0.702 | -0.041 |
| ETH | M15 | TRAIN | 2799 | -0.371 | +0.002 | 2632 | -0.329 | -0.024 |
| ETH | M15 | VALIDATE | 1840 | -0.417 | -0.009 | 1694 | -0.409 | -0.071 |
| ETH | H1 | TRAIN | 697 | -0.316 | -0.163 | 612 | -0.118 | +0.034 |
| ETH | H1 | VALIDATE | 465 | -0.208 | -0.022 | 399 | -0.253 | -0.100 |
| ETH | H4 | TRAIN | 125 | -0.353 | -0.330 | 115 | -0.056 | +0.093 |
| ETH | H4 | VALIDATE | 116 | -0.196 | -0.139 | 118 | -0.091 | -0.030 |
| SOL | M1 | TRAIN | 29134 | -0.825 | +0.062 | 29798 | -0.793 | +0.055 |
| SOL | M1 | VALIDATE | 22577 | -1.145 | +0.014 | 21788 | -1.090 | +0.024 |
| SOL | M5 | TRAIN | 6990 | -0.378 | -0.014 | 6466 | -0.334 | -0.003 |
| SOL | M5 | VALIDATE | 4884 | -0.501 | -0.034 | 4863 | -0.451 | -0.017 |
| SOL | M15 | TRAIN | 2420 | -0.206 | -0.013 | 2261 | -0.204 | -0.031 |
| SOL | M15 | VALIDATE | 1701 | -0.278 | -0.023 | 1624 | -0.342 | -0.094 |
| SOL | H1 | TRAIN | 644 | -0.091 | +0.000 | 578 | -0.069 | +0.026 |
| SOL | H1 | VALIDATE | 427 | -0.174 | -0.058 | 417 | -0.142 | -0.053 |
| SOL | H4 | TRAIN | 105 | -0.077 | -0.118 | 106 | -0.115 | -0.124 |
| SOL | H4 | VALIDATE | 120 | -0.144 | -0.096 | 93 | -0.391 | -0.401 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ |
|---|---|---|---|---|---|
| BTC | M1 | 30000 | 5000 | 1496 | 0 |
| BTC | M5 | 30000 | 5000 | 1509 | 0 |
| BTC | M15 | 25975 | 5000 | 1424 | 0 |
| BTC | H1 | 6493 | 5000 | 357 | 0 |
| BTC | H4 | 1623 | 1623 | 82 | 0 |
| ETH | M1 | 30000 | 5000 | 1409 | 0 |
| ETH | M5 | 30000 | 5000 | 1484 | 0 |
| ETH | M15 | 25975 | 5000 | 1350 | 0 |
| ETH | H1 | 6493 | 5000 | 321 | 0 |
| ETH | H4 | 1623 | 1623 | 74 | 0 |
| SOL | M1 | 30000 | 5000 | 1319 | 0 |
| SOL | M5 | 30000 | 5000 | 1296 | 0 |
| SOL | M15 | 24159 | 5000 | 1114 | 0 |
| SOL | H1 | 6039 | 5000 | 294 | 0 |
| SOL | H4 | 1509 | 1510 | 59 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | M1 | DOWN/HIGH/WEEKDAY | 2234 | -0.021 | -1.679 | [-1.904, -1.449] | -0.028 | n >= 100 |
| BTC | M1 | DOWN/HIGH/WEEKEND | 969 | +0.014 | -2.792 | [-3.550, -2.220] | +0.840 | n >= 100 |
| BTC | M1 | DOWN/LOW/WEEKDAY | 641 | +0.070 | -2.952 | [-4.169, -1.599] | +1.352 | n >= 100 |
| BTC | M1 | DOWN/LOW/WEEKEND | 180 | +0.085 | -6.771 | [-7.986, -5.245] | +4.239 | n >= 100 |
| BTC | M1 | FLAT/HIGH/WEEKDAY | 9868 | +0.032 | -1.848 | [-1.982, -1.715] | +0.125 | n >= 100 |
| BTC | M1 | FLAT/HIGH/WEEKEND | 3210 | +0.068 | -3.131 | [-3.505, -2.818] | +0.699 | n >= 100 |
| BTC | M1 | FLAT/LOW/WEEKDAY | 8179 | +0.037 | -2.870 | [-3.087, -2.646] | +0.353 | n >= 100 |
| BTC | M1 | FLAT/LOW/WEEKEND | 2507 | +0.057 | -5.296 | [-6.308, -4.499] | +3.473 | n >= 100 |
| BTC | M1 | UP/HIGH/WEEKDAY | 4916 | +0.072 | -1.743 | [-1.982, -1.545] | +0.129 | n >= 100 |
| BTC | M1 | UP/HIGH/WEEKEND | 1728 | +0.040 | -3.122 | [-3.586, -2.700] | +1.071 | n >= 100 |
| BTC | M1 | UP/LOW/WEEKDAY | 6425 | +0.028 | -2.332 | [-2.531, -2.147] | +0.138 | n >= 100 |
| BTC | M1 | UP/LOW/WEEKEND | 1766 | +0.055 | -4.017 | [-4.498, -3.622] | +0.814 | n >= 100 |
| BTC | M5 | DOWN/HIGH/WEEKDAY | 515 | -0.019 | -0.669 | [-0.791, -0.540] | -0.045 | n >= 100 |
| BTC | M5 | DOWN/HIGH/WEEKEND | 262 | +0.055 | -1.095 | [-1.311, -0.889] | +0.001 | n >= 100 |
| BTC | M5 | DOWN/LOW/WEEKDAY | 179 | +0.005 | -1.083 | [-1.350, -0.596] | +0.108 | n >= 100 |
| BTC | M5 | DOWN/LOW/WEEKEND | 74 | -0.237 | -2.974 | [-3.894, -2.189] | -0.362 | THIN (under 100) |
| BTC | M5 | FLAT/HIGH/WEEKDAY | 2257 | -0.008 | -0.754 | [-0.841, -0.682] | -0.036 | n >= 100 |
| BTC | M5 | FLAT/HIGH/WEEKEND | 874 | -0.009 | -1.346 | [-1.558, -1.159] | -0.038 | n >= 100 |
| BTC | M5 | FLAT/LOW/WEEKDAY | 1981 | -0.028 | -1.095 | [-1.208, -0.984] | -0.024 | n >= 100 |
| BTC | M5 | FLAT/LOW/WEEKEND | 835 | +0.069 | -1.912 | [-2.190, -1.659] | +0.262 | n >= 100 |
| BTC | M5 | UP/HIGH/WEEKDAY | 1037 | -0.045 | -0.746 | [-0.833, -0.669] | -0.080 | n >= 100 |
| BTC | M5 | UP/HIGH/WEEKEND | 450 | -0.016 | -1.279 | [-1.552, -1.030] | -0.028 | n >= 100 |
| BTC | M5 | UP/LOW/WEEKDAY | 1473 | -0.016 | -0.899 | [-0.985, -0.803] | -0.009 | n >= 100 |
| BTC | M5 | UP/LOW/WEEKEND | 544 | -0.029 | -1.554 | [-1.792, -1.344] | -0.023 | n >= 100 |
| BTC | M15 | DOWN/HIGH/WEEKDAY | 165 | +0.134 | -0.207 | [-0.356, -0.083] | +0.070 | n >= 100 |
| BTC | M15 | DOWN/HIGH/WEEKEND | 84 | -0.132 | -0.778 | [-1.105, -0.466] | -0.110 | THIN (under 100) |
| BTC | M15 | DOWN/LOW/WEEKDAY | 68 | +0.183 | -0.426 | [-0.864, +0.096] | +0.127 | THIN (under 100) |
| BTC | M15 | DOWN/LOW/WEEKEND | 35 | -0.058 | -1.584 | [-2.409, -0.573] | -0.333 | THIN (under 100) |
| BTC | M15 | FLAT/HIGH/WEEKDAY | 774 | -0.053 | -0.444 | [-0.526, -0.354] | -0.042 | n >= 100 |
| BTC | M15 | FLAT/HIGH/WEEKEND | 292 | -0.022 | -0.670 | [-0.833, -0.513] | -0.016 | n >= 100 |
| BTC | M15 | FLAT/LOW/WEEKDAY | 675 | -0.069 | -0.639 | [-0.737, -0.540] | -0.094 | n >= 100 |
| BTC | M15 | FLAT/LOW/WEEKEND | 318 | -0.113 | -1.256 | [-1.457, -1.062] | -0.146 | n >= 100 |
| BTC | M15 | UP/HIGH/WEEKDAY | 374 | -0.078 | -0.439 | [-0.554, -0.328] | -0.081 | n >= 100 |
| BTC | M15 | UP/HIGH/WEEKEND | 172 | -0.126 | -0.855 | [-1.147, -0.560] | -0.216 | n >= 100 |
| BTC | M15 | UP/LOW/WEEKDAY | 510 | -0.055 | -0.537 | [-0.641, -0.426] | -0.067 | n >= 100 |
| BTC | M15 | UP/LOW/WEEKEND | 192 | +0.165 | -0.659 | [-0.886, -0.455] | +0.168 | n >= 100 |
| BTC | H1 | DOWN/HIGH/WEEKDAY | 44 | -0.014 | -0.147 | [-0.528, +0.337] | -0.023 | THIN (under 100) |
| BTC | H1 | DOWN/HIGH/WEEKEND | 29 | -0.078 | -0.338 | [-0.654, -0.131] | -0.255 | THIN (under 100) |
| BTC | H1 | DOWN/LOW/WEEKDAY | 12 | +0.127 | -0.143 | — | -0.014 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKEND | 5 | -1.000 | -1.460 | — | -0.766 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 193 | -0.091 | -0.268 | [-0.429, -0.086] | -0.096 | n >= 100 |
| BTC | H1 | FLAT/HIGH/WEEKEND | 82 | -0.100 | -0.375 | [-0.666, -0.088] | -0.174 | THIN (under 100) |
| BTC | H1 | FLAT/LOW/WEEKDAY | 177 | +0.066 | -0.184 | [-0.348, -0.009] | +0.010 | n >= 100 |
| BTC | H1 | FLAT/LOW/WEEKEND | 70 | -0.127 | -0.586 | [-0.814, -0.312] | -0.288 | THIN (under 100) |
| BTC | H1 | UP/HIGH/WEEKDAY | 96 | -0.082 | -0.236 | [-0.396, -0.057] | -0.105 | THIN (under 100) |
| BTC | H1 | UP/HIGH/WEEKEND | 27 | +0.703 | +0.408 | [-0.092, +1.082] | +0.433 | THIN (under 100) |
| BTC | H1 | UP/LOW/WEEKDAY | 141 | -0.255 | -0.482 | [-0.654, -0.296] | -0.268 | n >= 100 |
| BTC | H1 | UP/LOW/WEEKEND | 42 | -0.091 | -0.430 | [-0.877, +0.093] | -0.085 | THIN (under 100) |
| BTC | H4 | DOWN/HIGH/WEEKDAY | 11 | +0.144 | +0.083 | — | +0.179 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKEND | 5 | -0.591 | -0.666 | — | -0.391 | CANNOT SEPARATE |
| BTC | H4 | DOWN/LOW/WEEKDAY | 3 | -0.425 | -0.510 | — | +0.027 | CANNOT SEPARATE |
| BTC | H4 | DOWN/LOW/WEEKEND | 3 | -0.692 | -0.963 | — | -0.295 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKDAY | 58 | -0.033 | -0.116 | [-0.386, +0.149] | -0.115 | THIN (under 100) |
| BTC | H4 | FLAT/HIGH/WEEKEND | 18 | +0.208 | +0.089 | — | +0.388 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKDAY | 42 | -0.090 | -0.220 | [-0.535, +0.150] | -0.135 | THIN (under 100) |
| BTC | H4 | FLAT/LOW/WEEKEND | 19 | -0.526 | -0.683 | — | -0.669 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKDAY | 15 | -0.292 | -0.361 | — | -0.218 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKEND | 12 | -0.504 | -0.625 | — | -0.620 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKDAY | 34 | -0.040 | -0.143 | [-0.533, +0.337] | -0.015 | THIN (under 100) |
| BTC | H4 | UP/LOW/WEEKEND | 10 | -0.793 | -0.948 | — | -0.605 | CANNOT SEPARATE |
| ETH | M1 | DOWN/HIGH/WEEKDAY | 8248 | +0.028 | -1.293 | [-1.442, -1.159] | +0.027 | n >= 100 |
| ETH | M1 | DOWN/HIGH/WEEKEND | 3183 | +0.063 | -1.855 | [-2.078, -1.645] | +0.115 | n >= 100 |
| ETH | M1 | DOWN/LOW/WEEKDAY | 699 | +0.124 | -3.032 | [-3.971, -2.076] | +1.002 | n >= 100 |
| ETH | M1 | DOWN/LOW/WEEKEND | 148 | +0.028 | -4.304 | [-4.384, -4.251] | +4.122 | n >= 100 |
| ETH | M1 | FLAT/HIGH/WEEKDAY | 7804 | +0.031 | -1.575 | [-1.702, -1.452] | +0.037 | n >= 100 |
| ETH | M1 | FLAT/HIGH/WEEKEND | 2801 | +0.031 | -2.472 | [-2.791, -2.182] | +0.142 | n >= 100 |
| ETH | M1 | FLAT/LOW/WEEKDAY | 5175 | +0.027 | -2.124 | [-2.383, -1.889] | +0.266 | n >= 100 |
| ETH | M1 | FLAT/LOW/WEEKEND | 1649 | +0.067 | -3.352 | [-3.953, -2.889] | +1.398 | n >= 100 |
| ETH | M1 | UP/HIGH/WEEKDAY | 8002 | -0.002 | -1.515 | [-1.698, -1.326] | -0.020 | n >= 100 |
| ETH | M1 | UP/HIGH/WEEKEND | 3320 | +0.066 | -2.204 | [-2.509, -1.933] | +0.211 | n >= 100 |
| ETH | M1 | UP/LOW/WEEKDAY | 4620 | -0.017 | -1.446 | [-1.582, -1.303] | -0.055 | n >= 100 |
| ETH | M1 | UP/LOW/WEEKEND | 1837 | -0.026 | -2.032 | [-2.486, -1.638] | -0.006 | n >= 100 |
| ETH | M5 | DOWN/HIGH/WEEKDAY | 1773 | -0.021 | -0.544 | [-0.627, -0.472] | -0.057 | n >= 100 |
| ETH | M5 | DOWN/HIGH/WEEKEND | 691 | +0.023 | -0.749 | [-0.876, -0.611] | -0.023 | n >= 100 |
| ETH | M5 | DOWN/LOW/WEEKDAY | 200 | -0.040 | -1.230 | [-1.395, -0.563] | -0.110 | n >= 100 |
| ETH | M5 | DOWN/LOW/WEEKEND | 62 | -0.009 | -2.208 | [-2.379, -2.067] | +0.321 | THIN (under 100) |
| ETH | M5 | FLAT/HIGH/WEEKDAY | 1706 | -0.003 | -0.645 | [-0.704, -0.578] | -0.044 | n >= 100 |
| ETH | M5 | FLAT/HIGH/WEEKEND | 667 | +0.032 | -0.952 | [-1.161, -0.736] | -0.030 | n >= 100 |
| ETH | M5 | FLAT/LOW/WEEKDAY | 1210 | +0.016 | -0.829 | [-0.949, -0.704] | -0.029 | n >= 100 |
| ETH | M5 | FLAT/LOW/WEEKEND | 470 | +0.020 | -1.379 | [-1.655, -1.078] | -0.017 | n >= 100 |
| ETH | M5 | UP/HIGH/WEEKDAY | 1749 | -0.013 | -0.598 | [-0.693, -0.509] | -0.031 | n >= 100 |
| ETH | M5 | UP/HIGH/WEEKEND | 845 | +0.067 | -0.827 | [-0.968, -0.690] | +0.044 | n >= 100 |
| ETH | M5 | UP/LOW/WEEKDAY | 970 | +0.003 | -0.544 | [-0.658, -0.451] | -0.017 | n >= 100 |
| ETH | M5 | UP/LOW/WEEKEND | 409 | -0.009 | -0.806 | [-1.029, -0.609] | -0.063 | n >= 100 |
| ETH | M15 | DOWN/HIGH/WEEKDAY | 569 | -0.066 | -0.342 | [-0.447, -0.244] | -0.072 | n >= 100 |
| ETH | M15 | DOWN/HIGH/WEEKEND | 244 | +0.117 | -0.310 | [-0.505, -0.108] | +0.062 | n >= 100 |
| ETH | M15 | DOWN/LOW/WEEKDAY | 70 | +0.050 | -0.653 | [-0.857, -0.358] | +0.048 | THIN (under 100) |
| ETH | M15 | DOWN/LOW/WEEKEND | 28 | -0.130 | -1.405 | [-1.567, -1.242] | +0.065 | THIN (under 100) |
| ETH | M15 | FLAT/HIGH/WEEKDAY | 536 | -0.007 | -0.345 | [-0.447, -0.237] | -0.051 | n >= 100 |
| ETH | M15 | FLAT/HIGH/WEEKEND | 236 | +0.033 | -0.491 | [-0.712, -0.272] | +0.026 | n >= 100 |
| ETH | M15 | FLAT/LOW/WEEKDAY | 373 | +0.008 | -0.443 | [-0.610, -0.289] | -0.056 | n >= 100 |
| ETH | M15 | FLAT/LOW/WEEKEND | 181 | +0.089 | -0.811 | [-1.101, -0.542] | -0.002 | n >= 100 |
| ETH | M15 | UP/HIGH/WEEKDAY | 555 | -0.084 | -0.393 | [-0.481, -0.295] | -0.108 | n >= 100 |
| ETH | M15 | UP/HIGH/WEEKEND | 254 | +0.126 | -0.357 | [-0.456, -0.255] | +0.102 | n >= 100 |
| ETH | M15 | UP/LOW/WEEKDAY | 327 | -0.038 | -0.326 | [-0.492, -0.173] | -0.084 | n >= 100 |
| ETH | M15 | UP/LOW/WEEKEND | 161 | -0.066 | -0.476 | [-0.711, -0.239] | -0.078 | n >= 100 |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 130 | -0.108 | -0.236 | [-0.434, -0.009] | -0.095 | n >= 100 |
| ETH | H1 | DOWN/HIGH/WEEKEND | 47 | -0.331 | -0.511 | [-0.880, -0.070] | -0.275 | THIN (under 100) |
| ETH | H1 | DOWN/LOW/WEEKDAY | 21 | -0.465 | -0.731 | [-1.218, -0.664] | -0.466 | THIN (under 100) |
| ETH | H1 | DOWN/LOW/WEEKEND | 7 | -0.755 | -1.300 | — | -0.693 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 160 | +0.124 | -0.034 | [-0.219, +0.159] | +0.147 | n >= 100 |
| ETH | H1 | FLAT/HIGH/WEEKEND | 43 | -0.190 | -0.389 | [-0.692, -0.119] | -0.223 | THIN (under 100) |
| ETH | H1 | FLAT/LOW/WEEKDAY | 100 | -0.082 | -0.275 | [-0.452, -0.091] | -0.173 | n >= 100 |
| ETH | H1 | FLAT/LOW/WEEKEND | 39 | -0.297 | -0.639 | [-1.027, -0.256] | -0.412 | THIN (under 100) |
| ETH | H1 | UP/HIGH/WEEKDAY | 149 | -0.071 | -0.203 | [-0.396, +0.019] | -0.038 | n >= 100 |
| ETH | H1 | UP/HIGH/WEEKEND | 64 | +0.100 | -0.111 | [-0.395, +0.212] | +0.166 | THIN (under 100) |
| ETH | H1 | UP/LOW/WEEKDAY | 73 | +0.036 | -0.088 | [-0.346, +0.170] | -0.042 | THIN (under 100) |
| ETH | H1 | UP/LOW/WEEKEND | 31 | +0.181 | -0.018 | [-0.730, +0.611] | +0.239 | THIN (under 100) |
| ETH | H4 | DOWN/HIGH/WEEKDAY | 45 | -0.079 | -0.131 | [-0.488, +0.240] | -0.098 | THIN (under 100) |
| ETH | H4 | DOWN/HIGH/WEEKEND | 14 | +0.262 | +0.189 | — | +0.307 | CANNOT SEPARATE |
| ETH | H4 | DOWN/LOW/WEEKDAY | 3 | +0.374 | +0.250 | — | +0.576 | CANNOT SEPARATE |
| ETH | H4 | DOWN/LOW/WEEKEND | 2 | -0.737 | -0.912 | — | -0.576 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKDAY | 37 | +0.083 | +0.012 | [-0.321, +0.324] | +0.099 | THIN (under 100) |
| ETH | H4 | FLAT/HIGH/WEEKEND | 16 | -0.533 | -0.633 | — | -0.622 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKDAY | 26 | +0.151 | +0.058 | [-0.233, +0.337] | -0.125 | THIN (under 100) |
| ETH | H4 | FLAT/LOW/WEEKEND | 9 | -0.621 | -0.747 | — | -0.530 | CANNOT SEPARATE |
| ETH | H4 | UP/HIGH/WEEKDAY | 38 | -0.155 | -0.218 | [-0.567, +0.132] | -0.213 | THIN (under 100) |
| ETH | H4 | UP/HIGH/WEEKEND | 20 | -0.180 | -0.281 | [-0.874, +0.367] | -0.086 | THIN (under 100) |
| ETH | H4 | UP/LOW/WEEKDAY | 19 | +0.078 | -0.000 | — | +0.195 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKEND | 5 | +0.047 | -0.070 | — | +0.060 | CANNOT SEPARATE |
| SOL | M1 | DOWN/HIGH/WEEKDAY | 5934 | +0.014 | -0.915 | [-1.018, -0.819] | -0.001 | n >= 100 |
| SOL | M1 | DOWN/HIGH/WEEKEND | 2225 | +0.027 | -1.260 | [-1.408, -1.111] | +0.027 | n >= 100 |
| SOL | M1 | DOWN/LOW/WEEKDAY | 2531 | +0.044 | -1.213 | [-1.320, -1.104] | +0.033 | n >= 100 |
| SOL | M1 | DOWN/LOW/WEEKEND | 909 | +0.108 | -1.611 | [-1.817, -1.454] | +0.200 | n >= 100 |
| SOL | M1 | FLAT/HIGH/WEEKDAY | 2835 | +0.024 | -0.942 | [-1.055, -0.837] | +0.023 | n >= 100 |
| SOL | M1 | FLAT/HIGH/WEEKEND | 1191 | +0.042 | -1.276 | [-1.503, -1.025] | +0.033 | n >= 100 |
| SOL | M1 | FLAT/LOW/WEEKDAY | 4842 | +0.023 | -1.314 | [-1.415, -1.210] | +0.024 | n >= 100 |
| SOL | M1 | FLAT/LOW/WEEKEND | 2257 | +0.014 | -1.795 | [-1.973, -1.628] | +0.029 | n >= 100 |
| SOL | M1 | UP/HIGH/WEEKDAY | 5888 | +0.034 | -0.732 | [-0.827, -0.642] | +0.016 | n >= 100 |
| SOL | M1 | UP/HIGH/WEEKEND | 2447 | -0.014 | -1.044 | [-1.193, -0.904] | -0.029 | n >= 100 |
| SOL | M1 | UP/LOW/WEEKDAY | 10027 | +0.033 | -1.065 | [-1.160, -0.977] | +0.020 | n >= 100 |
| SOL | M1 | UP/LOW/WEEKEND | 3279 | +0.011 | -1.428 | [-1.594, -1.272] | +0.008 | n >= 100 |
| SOL | M5 | DOWN/HIGH/WEEKDAY | 1253 | -0.029 | -0.396 | [-0.481, -0.302] | -0.044 | n >= 100 |
| SOL | M5 | DOWN/HIGH/WEEKEND | 465 | -0.033 | -0.597 | [-0.687, -0.485] | -0.071 | n >= 100 |
| SOL | M5 | DOWN/LOW/WEEKDAY | 581 | -0.003 | -0.508 | [-0.586, -0.410] | -0.013 | n >= 100 |
| SOL | M5 | DOWN/LOW/WEEKEND | 221 | +0.055 | -0.695 | [-0.825, -0.548] | -0.010 | n >= 100 |
| SOL | M5 | FLAT/HIGH/WEEKDAY | 665 | -0.081 | -0.480 | [-0.546, -0.413] | -0.062 | n >= 100 |
| SOL | M5 | FLAT/HIGH/WEEKEND | 259 | -0.041 | -0.561 | [-0.752, -0.347] | -0.111 | n >= 100 |
| SOL | M5 | FLAT/LOW/WEEKDAY | 1046 | +0.000 | -0.516 | [-0.590, -0.447] | -0.005 | n >= 100 |
| SOL | M5 | FLAT/LOW/WEEKEND | 536 | -0.025 | -0.754 | [-0.866, -0.624] | -0.043 | n >= 100 |
| SOL | M5 | UP/HIGH/WEEKDAY | 1230 | -0.008 | -0.327 | [-0.388, -0.265] | -0.032 | n >= 100 |
| SOL | M5 | UP/HIGH/WEEKEND | 494 | +0.006 | -0.416 | [-0.535, -0.287] | +0.001 | n >= 100 |
| SOL | M5 | UP/LOW/WEEKDAY | 2242 | -0.001 | -0.442 | [-0.511, -0.380] | -0.022 | n >= 100 |
| SOL | M5 | UP/LOW/WEEKEND | 755 | +0.015 | -0.540 | [-0.670, -0.415] | +0.045 | n >= 100 |
| SOL | M15 | DOWN/HIGH/WEEKDAY | 435 | -0.104 | -0.302 | [-0.417, -0.174] | -0.101 | n >= 100 |
| SOL | M15 | DOWN/HIGH/WEEKEND | 161 | -0.079 | -0.368 | [-0.528, -0.191] | -0.083 | n >= 100 |
| SOL | M15 | DOWN/LOW/WEEKDAY | 191 | -0.116 | -0.378 | [-0.589, -0.197] | -0.106 | n >= 100 |
| SOL | M15 | DOWN/LOW/WEEKEND | 81 | +0.076 | -0.345 | [-0.565, -0.120] | -0.047 | THIN (under 100) |
| SOL | M15 | FLAT/HIGH/WEEKDAY | 211 | -0.108 | -0.342 | [-0.444, -0.219] | -0.122 | n >= 100 |
| SOL | M15 | FLAT/HIGH/WEEKEND | 89 | +0.036 | -0.276 | [-0.540, +0.111] | -0.016 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKDAY | 363 | +0.056 | -0.239 | [-0.361, -0.117] | -0.000 | n >= 100 |
| SOL | M15 | FLAT/LOW/WEEKEND | 181 | +0.066 | -0.357 | [-0.565, -0.143] | +0.080 | n >= 100 |
| SOL | M15 | UP/HIGH/WEEKDAY | 412 | -0.031 | -0.216 | [-0.300, -0.135] | -0.024 | n >= 100 |
| SOL | M15 | UP/HIGH/WEEKEND | 178 | +0.111 | -0.121 | [-0.309, +0.103] | +0.127 | n >= 100 |
| SOL | M15 | UP/LOW/WEEKDAY | 749 | -0.094 | -0.337 | [-0.427, -0.252] | -0.098 | n >= 100 |
| SOL | M15 | UP/LOW/WEEKEND | 274 | -0.142 | -0.465 | [-0.563, -0.366] | -0.138 | n >= 100 |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 105 | -0.252 | -0.351 | [-0.517, -0.152] | -0.218 | n >= 100 |
| SOL | H1 | DOWN/HIGH/WEEKEND | 41 | +0.431 | +0.292 | [-0.120, +0.791] | +0.297 | THIN (under 100) |
| SOL | H1 | DOWN/LOW/WEEKDAY | 55 | -0.091 | -0.211 | [-0.415, -0.027] | -0.116 | THIN (under 100) |
| SOL | H1 | DOWN/LOW/WEEKEND | 17 | +0.357 | +0.137 | — | +0.240 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 43 | +0.209 | +0.106 | [-0.187, +0.482] | +0.178 | THIN (under 100) |
| SOL | H1 | FLAT/HIGH/WEEKEND | 22 | -0.155 | -0.322 | [-0.888, +0.298] | -0.196 | THIN (under 100) |
| SOL | H1 | FLAT/LOW/WEEKDAY | 93 | +0.019 | -0.135 | [-0.347, +0.118] | -0.009 | THIN (under 100) |
| SOL | H1 | FLAT/LOW/WEEKEND | 43 | +0.116 | -0.067 | [-0.440, +0.308] | +0.154 | THIN (under 100) |
| SOL | H1 | UP/HIGH/WEEKDAY | 106 | +0.088 | +0.007 | [-0.137, +0.158] | +0.081 | n >= 100 |
| SOL | H1 | UP/HIGH/WEEKEND | 38 | -0.124 | -0.223 | [-0.643, +0.259] | -0.099 | THIN (under 100) |
| SOL | H1 | UP/LOW/WEEKDAY | 198 | -0.124 | -0.230 | [-0.417, -0.019] | -0.151 | n >= 100 |
| SOL | H1 | UP/LOW/WEEKEND | 83 | -0.178 | -0.337 | [-0.590, -0.107] | -0.213 | THIN (under 100) |
| SOL | H4 | DOWN/HIGH/WEEKDAY | 21 | -0.422 | -0.468 | [-0.840, -0.051] | -0.507 | THIN (under 100) |
| SOL | H4 | DOWN/HIGH/WEEKEND | 9 | +0.175 | +0.116 | — | +0.245 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKDAY | 12 | -0.337 | -0.396 | — | -0.266 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKEND | 7 | -0.143 | -0.239 | — | -0.170 | CANNOT SEPARATE |
| SOL | H4 | FLAT/HIGH/WEEKDAY | 12 | -0.149 | -0.187 | — | -0.246 | CANNOT SEPARATE |
| SOL | H4 | FLAT/HIGH/WEEKEND | 5 | -0.568 | -0.628 | — | -0.541 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKDAY | 26 | -0.242 | -0.307 | [-0.741, +0.166] | -0.412 | THIN (under 100) |
| SOL | H4 | FLAT/LOW/WEEKEND | 8 | +0.363 | +0.281 | — | +0.302 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKDAY | 29 | -0.266 | -0.304 | [-0.640, +0.067] | -0.367 | THIN (under 100) |
| SOL | H4 | UP/HIGH/WEEKEND | 9 | -0.597 | -0.649 | — | -0.585 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKDAY | 49 | +0.036 | -0.018 | [-0.365, +0.376] | +0.042 | THIN (under 100) |
| SOL | H4 | UP/LOW/WEEKEND | 26 | -0.365 | -0.451 | [-0.827, -0.004] | -0.312 | THIN (under 100) |

## 6. Known limits

- Entry is at the close: there is no waiting state, so every recordable setup becomes a trade.
- With-structure (BUY at HL, SELL at LH) and against-structure setups are shown apart below; the verdict is for all setups together, as the Terminal records them.
- 1R on M1–M5 is often smaller than the round-trip cost; see `median cost in R`.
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

| asset | tf | `pivot_strength` | n (VALIDATE) | verdict | flag | why | gross R: real vs random twins (diagnostic) |
|---|---|---|---|---|---|---|---|
| BTC | M1 | 5 | 42623 | **NOT WORTH THE COST** |  | gross mean R lower bound > 0 but net mean R at cost x1 <= 0 | not different from the twins' (-0.016 [-0.032, +0.000]) |
| BTC | M5 | 5 | 10481 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.023 [-0.047, +0.001]) |
| BTC | M15 | 5 | 3659 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | real gross BELOW the twins' (-0.048, upper bound -0.006) |
| BTC | H1 | 5 | 918 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | real gross BELOW the twins' (-0.107, upper bound -0.023) |
| BTC | H4 | 5 | 230 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.156 [-0.317, +0.010]) |
| ETH | M1 | 5 | 47486 | **NOT WORTH THE COST** |  | gross mean R lower bound > 0 but net mean R at cost x1 <= 0 | real gross BELOW the twins' (-0.015, upper bound -0.000) |
| ETH | M5 | 5 | 10752 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.019 [-0.045, +0.007]) |
| ETH | M15 | 5 | 3534 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.028 [-0.066, +0.011]) |
| ETH | H1 | 5 | 864 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.057 [-0.139, +0.033]) |
| ETH | H4 | 5 | 234 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.084 [-0.223, +0.060]) |
| SOL | M1 | 5 | 44365 | **NOT WORTH THE COST** |  | gross mean R lower bound > 0 but net mean R at cost x1 <= 0 | not different from the twins' (+0.009 [-0.003, +0.020]) |
| SOL | M5 | 5 | 9747 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.021 [-0.045, +0.005]) |
| SOL | M15 | 5 | 3325 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | real gross BELOW the twins' (-0.056, upper bound -0.015) |
| SOL | H1 | 5 | 844 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.051 [-0.131, +0.032]) |
| SOL | H4 | 5 | 213 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | real gross BELOW the twins' (-0.227, upper bound -0.064) |

**Read NOT WORTH THE COST with the last column.** The label is the rule fixed beforehand (gross lower bound > 0, net ≤ 0). In 3 of the 3 such rows the real gross R is NOT above the gross R of the random twins: there the positive gross is shared by random plans of the same order type (the fill model: an order filled at exactly its trigger price; see `reports/fill_engine_null_check.md`) and is not an edge of the pattern. In the other 0 it is above the twins' by the amount shown; compare that amount with the mean cost in R in table 5.3b.

Chance alone at 5 % over 15 combinations: about 0.75 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
