# Swing setups (plan 5.7) — P1 offline report — USD-M PERPETUAL

Generated 2026-12-26T17:42:15Z · version `p1-perp-v1` · run wall-clock 129.0 s · market PERP · venue Binance · source data.binance.vision USD-M futures 1m klines + fundingRate.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/swing_perp.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 15 asset x timeframe combinations the PROVISIONAL verdicts are: NOT ROBUST: 14, NOT WORTH THE COST: 1. See section 7.

## 2. Required data source

Binance USD-M PERPETUAL 1m klines and the funding-rate history, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance's USD-M perpetual's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

Ported from the SignalMesh Terminal `swingsetups.py` (swing-setups-v1, commit ae89d33); a test compares the port with the Terminal's own code.

- **Swing:** confirmed pivot of strength 5, known 5 bars later; HH / LH / HL / LL against the previous confirmed swing of its kind.
- **Pattern, on the swing bar itself:** at a swing low: hammer (lower wick > body, upper wick < body), inverted hammer, bullish engulfing → BUY; at a swing high: shooting star, hanging man, bearish engulfing → SELL.
- **Plan:** entry = the close of the confirming bar; SL = swing extreme ∓ 0.5 ATR(14, Wilder); TP1 = 1R; TP2 = the newest confirmed opposite swing when it lies beyond TP1, else 2R. Recorded only past the first 120 bars of a continuous run and when the previous same-kind and opposite swings are within 100 bars (the Terminal's `trusted` rule). Horizon 50 bars.
- **Entry judged here:** a MARKET fill at the OPEN of the first 1m bar after the confirming bar closed (the brief: no entry on the bar that made the setup). Levels stay as planned from the close; R = |close − SL|.
- **One variant only** (strength 5): plan 5.7 declares no family.

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL| − funding; cost = fee in (2 bps maker for a limit, 5 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `pivot_strength` | why |
|---|---|---|---|
| BTC | M1 | 5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 17.38 |
| BTC | M5 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | M15 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | H1 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | H4 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | M1 | 5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 6.50 |
| ETH | M5 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | M15 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | H1 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | H4 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | M1 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | M5 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | M15 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | H1 | 5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.33 |
| SOL | H4 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 1 (5); combinations (asset x timeframe) tested: 15; variant runs in total: 15. If nothing here had any edge, a 5 % test over 15 combinations would still pass about **0.75** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 5 **selected** | 76221 | 130 | 44.5 % | -0.010 [-0.019, -0.000] | -1.148 [-1.247, -1.057] | -2.286 [-2.489, -2.091] | -1.281 | +0.133 [+0.038, +0.229] | +17.38 |
| BTC | M5 | 5 **selected** | 16693 | 10 | 43.0 % | -0.055 [-0.072, -0.037] | -0.526 [-0.579, -0.479] | -0.997 [-1.093, -0.907] | -0.462 | -0.064 [-0.108, -0.021] | -5.86 |
| BTC | M15 | 5 **selected** | 5776 | 3 | 43.7 % | -0.051 [-0.085, -0.018] | -0.306 [-0.351, -0.265] | -0.561 [-0.624, -0.502] | -0.250 | -0.057 [-0.097, -0.012] | -3.21 |
| BTC | H1 | 5 **selected** | 1485 | 0 | 42.6 % | -0.040 [-0.103, +0.022] | -0.162 [-0.227, -0.096] | -0.283 [-0.351, -0.211] | -0.125 | -0.037 [-0.099, +0.026] | -1.09 |
| BTC | H4 | 5 **selected** | 340 | 0 | 42.4 % | -0.084 [-0.209, +0.044] | -0.139 [-0.259, -0.006] | -0.191 [-0.314, -0.062] | -0.082 | -0.057 [-0.176, +0.065] | -0.81 |
| ETH | M1 | 5 **selected** | 76146 | 120 | 44.6 % | -0.002 [-0.011, +0.008] | -0.896 [-0.980, -0.816] | -1.790 [-1.962, -1.624] | -0.937 | +0.041 [-0.027, +0.107] | +6.50 |
| ETH | M5 | 5 **selected** | 16323 | 10 | 44.6 % | -0.014 [-0.033, +0.004] | -0.379 [-0.421, -0.338] | -0.743 [-0.823, -0.672] | -0.349 | -0.030 [-0.069, +0.006] | -2.74 |
| ETH | M15 | 5 **selected** | 5601 | 3 | 44.2 % | -0.029 [-0.061, +0.005] | -0.230 [-0.267, -0.188] | -0.430 [-0.480, -0.380] | -0.193 | -0.037 [-0.073, +0.000] | -2.04 |
| ETH | H1 | 5 **selected** | 1427 | 0 | 44.2 % | -0.047 [-0.101, +0.008] | -0.139 [-0.193, -0.078] | -0.228 [-0.285, -0.172] | -0.096 | -0.042 [-0.098, +0.016] | -1.23 |
| ETH | H4 | 5 **selected** | 321 | 1 | 43.6 % | -0.064 [-0.204, +0.075] | -0.109 [-0.247, +0.027] | -0.152 [-0.284, -0.010] | -0.038 | -0.071 [-0.207, +0.070] | -1.06 |
| SOL | M1 | 5 **selected** | 67927 | 104 | 45.5 % | +0.014 [+0.001, +0.025] | -0.540 [-0.580, -0.498] | -1.093 [-1.173, -1.019] | -0.535 | -0.004 [-0.041, +0.030] | -0.72 |
| SOL | M5 | 5 **selected** | 13995 | 1 | 45.6 % | +0.011 [-0.011, +0.031] | -0.219 [-0.244, -0.193] | -0.448 [-0.486, -0.409] | -0.206 | -0.013 [-0.037, +0.012] | -1.10 |
| SOL | M15 | 5 **selected** | 4822 | 1 | 44.9 % | -0.003 [-0.040, +0.035] | -0.130 [-0.167, -0.089] | -0.256 [-0.299, -0.214] | -0.109 | -0.020 [-0.058, +0.020] | -1.05 |
| SOL | H1 | 5 **selected** | 1233 | 1 | 45.8 % | +0.061 [-0.007, +0.135] | +0.002 [-0.065, +0.071] | -0.057 [-0.129, +0.013] | -0.050 | +0.051 [-0.019, +0.122] | +1.33 |
| SOL | H4 | 5 **selected** | 286 | 0 | 43.0 % | -0.037 [-0.176, +0.106] | -0.064 [-0.208, +0.079] | -0.091 [-0.228, +0.054] | -0.050 | -0.015 [-0.147, +0.131] | -0.19 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 5 | 47774 | 72 | 44.9 % | +0.018 [+0.005, +0.032] | -1.470 [-1.559, -1.379] | -2.958 [-3.140, -2.781] | -1.581 | +0.112 [+0.036, +0.187] | +6.45 |
| BTC | M5 | 5 | 10733 | 5 | 44.3 % | -0.003 [-0.027, +0.020] | -0.608 [-0.659, -0.557] | -1.212 [-1.297, -1.127] | -0.594 | -0.014 [-0.055, +0.026] | -1.00 |
| BTC | M15 | 5 | 3749 | 0 | 43.9 % | -0.028 [-0.068, +0.009] | -0.352 [-0.395, -0.309] | -0.676 [-0.735, -0.622] | -0.314 | -0.038 [-0.080, +0.005] | -1.71 |
| BTC | H1 | 5 | 956 | 0 | 43.1 % | -0.061 [-0.135, +0.015] | -0.204 [-0.279, -0.125] | -0.346 [-0.431, -0.266] | -0.103 | -0.102 [-0.182, -0.019] | -2.30 |
| BTC | H4 | 5 | 231 | 0 | 41.1 % | -0.173 [-0.333, +0.010] | -0.236 [-0.394, -0.057] | -0.301 [-0.468, -0.140] | -0.033 | -0.204 [-0.370, -0.043] | -2.37 |
| ETH | M1 | 5 | 50115 | 59 | 45.2 % | +0.011 [-0.002, +0.024] | -1.018 [-1.093, -0.951] | -2.046 [-2.188, -1.912] | -1.020 | +0.003 [-0.047, +0.051] | +0.34 |
| ETH | M5 | 5 | 10923 | 2 | 44.5 % | -0.009 [-0.031, +0.014] | -0.421 [-0.457, -0.386] | -0.833 [-0.894, -0.774] | -0.387 | -0.034 [-0.064, -0.003] | -2.56 |
| ETH | M15 | 5 | 3676 | 0 | 45.2 % | -0.001 [-0.037, +0.034] | -0.232 [-0.268, -0.191] | -0.462 [-0.509, -0.413] | -0.215 | -0.017 [-0.054, +0.022] | -0.75 |
| ETH | H1 | 5 | 879 | 0 | 42.9 % | -0.091 [-0.171, -0.005] | -0.195 [-0.280, -0.107] | -0.297 [-0.385, -0.207] | -0.105 | -0.089 [-0.177, -0.004] | -2.11 |
| ETH | H4 | 5 | 239 | 0 | 43.9 % | -0.042 [-0.174, +0.096] | -0.089 [-0.218, +0.049] | -0.135 [-0.274, +0.003] | -0.016 | -0.073 [-0.212, +0.076] | -0.84 |
| SOL | M1 | 5 | 47611 | 44 | 45.4 % | -0.002 [-0.012, +0.007] | -0.690 [-0.729, -0.655] | -1.378 [-1.455, -1.307] | -0.673 | -0.018 [-0.047, +0.012] | -2.56 |
| SOL | M5 | 5 | 10033 | 1 | 45.2 % | -0.015 [-0.036, +0.007] | -0.300 [-0.327, -0.273] | -0.585 [-0.621, -0.548] | -0.277 | -0.023 [-0.047, +0.000] | -1.70 |
| SOL | M15 | 5 | 3395 | 0 | 43.2 % | -0.057 [-0.100, -0.015] | -0.220 [-0.262, -0.177] | -0.382 [-0.431, -0.335] | -0.155 | -0.064 [-0.106, -0.023] | -2.81 |
| SOL | H1 | 5 | 844 | 0 | 43.8 % | -0.021 [-0.104, +0.062] | -0.094 [-0.175, -0.016] | -0.168 [-0.248, -0.087] | -0.044 | -0.050 [-0.135, +0.031] | -1.07 |
| SOL | H4 | 5 | 211 | 0 | 39.3 % | -0.144 [-0.293, +0.008] | -0.178 [-0.318, -0.022] | -0.213 [-0.361, -0.055] | +0.014 | -0.191 [-0.345, -0.022] | -2.10 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 76352 | 0 | 0 | 130 | 42493 | 18094 | 15634 | 0 | 1 | 0.747 | 2.45 |
| BTC | M1 | VALIDATE | 47848 | 0 | 0 | 72 | 26784 | 11443 | 9547 | 0 | 2 | 1.033 | 2.58 |
| BTC | M5 | TRAIN | 16704 | 0 | 0 | 10 | 9403 | 3868 | 3422 | 0 | 1 | 0.325 | 2.28 |
| BTC | M5 | VALIDATE | 10742 | 0 | 0 | 5 | 5898 | 2582 | 2253 | 0 | 4 | 0.450 | 2.35 |
| BTC | M15 | TRAIN | 5783 | 0 | 0 | 3 | 3281 | 1381 | 1114 | 0 | 4 | 0.187 | 2.20 |
| BTC | M15 | VALIDATE | 3751 | 0 | 0 | 0 | 2061 | 891 | 797 | 0 | 2 | 0.249 | 2.18 |
| BTC | H1 | TRAIN | 1487 | 0 | 0 | 0 | 843 | 373 | 269 | 0 | 2 | 0.096 | 2.10 |
| BTC | H1 | VALIDATE | 960 | 0 | 0 | 0 | 548 | 218 | 190 | 0 | 4 | 0.116 | 2.21 |
| BTC | H4 | TRAIN | 346 | 0 | 0 | 0 | 196 | 80 | 64 | 0 | 6 | 0.048 | 2.12 |
| BTC | H4 | VALIDATE | 234 | 0 | 0 | 0 | 144 | 42 | 45 | 0 | 3 | 0.061 | 2.18 |
| ETH | M1 | TRAIN | 76269 | 0 | 0 | 120 | 42246 | 18274 | 15626 | 0 | 3 | 0.590 | 2.41 |
| ETH | M1 | VALIDATE | 50176 | 0 | 0 | 59 | 27889 | 12129 | 10097 | 0 | 2 | 0.752 | 2.48 |
| ETH | M5 | TRAIN | 16334 | 0 | 0 | 10 | 9061 | 3951 | 3311 | 0 | 1 | 0.258 | 2.27 |
| ETH | M5 | VALIDATE | 10929 | 0 | 0 | 2 | 6135 | 2726 | 2062 | 0 | 4 | 0.323 | 2.28 |
| ETH | M15 | TRAIN | 5608 | 0 | 0 | 3 | 3147 | 1375 | 1079 | 0 | 4 | 0.149 | 2.19 |
| ETH | M15 | VALIDATE | 3678 | 0 | 0 | 0 | 2050 | 925 | 701 | 0 | 2 | 0.179 | 2.22 |
| ETH | H1 | TRAIN | 1429 | 0 | 0 | 0 | 818 | 350 | 259 | 0 | 2 | 0.075 | 2.08 |
| ETH | H1 | VALIDATE | 880 | 0 | 0 | 0 | 497 | 197 | 185 | 0 | 1 | 0.085 | 2.25 |
| ETH | H4 | TRAIN | 326 | 0 | 0 | 1 | 182 | 74 | 65 | 0 | 4 | 0.039 | 2.22 |
| ETH | H4 | VALIDATE | 239 | 0 | 0 | 0 | 140 | 66 | 33 | 0 | 0 | 0.043 | 2.11 |
| SOL | M1 | TRAIN | 68033 | 0 | 0 | 104 | 37658 | 16611 | 13658 | 0 | 2 | 0.410 | 2.29 |
| SOL | M1 | VALIDATE | 47656 | 0 | 0 | 44 | 26749 | 11434 | 9428 | 0 | 1 | 0.531 | 2.37 |
| SOL | M5 | TRAIN | 14001 | 0 | 0 | 1 | 7714 | 3431 | 2850 | 2 | 3 | 0.177 | 2.24 |
| SOL | M5 | VALIDATE | 10037 | 0 | 0 | 1 | 5611 | 2378 | 2044 | 0 | 3 | 0.234 | 2.27 |
| SOL | M15 | TRAIN | 4829 | 0 | 0 | 1 | 2680 | 1208 | 934 | 3 | 3 | 0.101 | 2.23 |
| SOL | M15 | VALIDATE | 3398 | 0 | 0 | 0 | 1956 | 774 | 665 | 0 | 3 | 0.132 | 2.17 |
| SOL | H1 | TRAIN | 1243 | 0 | 0 | 1 | 651 | 333 | 249 | 3 | 6 | 0.050 | 2.20 |
| SOL | H1 | VALIDATE | 848 | 0 | 0 | 0 | 488 | 204 | 152 | 0 | 4 | 0.064 | 2.24 |
| SOL | H4 | TRAIN | 290 | 0 | 0 | 0 | 165 | 68 | 53 | 0 | 4 | 0.024 | 2.26 |
| SOL | H4 | VALIDATE | 212 | 0 | 0 | 0 | 130 | 48 | 33 | 0 | 1 | 0.032 | 2.14 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 76221 | 130 | 108 | -0.010 | -0.011 | -0.012 | -1.148 | -1.153 | -1.153 |
| BTC | M1 | VALIDATE | 47774 | 72 | 60 | +0.018 | +0.017 | +0.017 | -1.470 | -1.476 | -1.477 |
| BTC | M5 | TRAIN | 16693 | 10 | 5 | -0.055 | -0.056 | -0.056 | -0.526 | -0.527 | -0.527 |
| BTC | M5 | VALIDATE | 10733 | 5 | 2 | -0.003 | -0.003 | -0.004 | -0.608 | -0.608 | -0.608 |
| BTC | M15 | TRAIN | 5776 | 3 | 1 | -0.051 | -0.052 | -0.052 | -0.306 | -0.307 | -0.307 |
| BTC | M15 | VALIDATE | 3749 | 0 | 0 | -0.028 | -0.028 | -0.028 | -0.352 | -0.352 | -0.352 |
| BTC | H1 | TRAIN | 1485 | 0 | 0 | -0.040 | -0.040 | -0.040 | -0.162 | -0.162 | -0.162 |
| BTC | H1 | VALIDATE | 956 | 0 | 0 | -0.061 | -0.061 | -0.061 | -0.204 | -0.204 | -0.204 |
| BTC | H4 | TRAIN | 340 | 0 | 0 | -0.084 | -0.084 | -0.084 | -0.139 | -0.139 | -0.139 |
| BTC | H4 | VALIDATE | 231 | 0 | 0 | -0.173 | -0.173 | -0.173 | -0.236 | -0.236 | -0.236 |
| ETH | M1 | TRAIN | 76146 | 120 | 95 | -0.002 | -0.003 | -0.003 | -0.896 | -0.900 | -0.901 |
| ETH | M1 | VALIDATE | 50115 | 59 | 53 | +0.011 | +0.010 | +0.010 | -1.018 | -1.022 | -1.022 |
| ETH | M5 | TRAIN | 16323 | 10 | 5 | -0.014 | -0.015 | -0.015 | -0.379 | -0.379 | -0.379 |
| ETH | M5 | VALIDATE | 10923 | 2 | 2 | -0.009 | -0.009 | -0.009 | -0.421 | -0.421 | -0.421 |
| ETH | M15 | TRAIN | 5601 | 3 | 1 | -0.029 | -0.029 | -0.029 | -0.230 | -0.230 | -0.230 |
| ETH | M15 | VALIDATE | 3676 | 0 | 0 | -0.001 | -0.001 | -0.001 | -0.232 | -0.232 | -0.232 |
| ETH | H1 | TRAIN | 1427 | 0 | 0 | -0.047 | -0.047 | -0.047 | -0.139 | -0.139 | -0.139 |
| ETH | H1 | VALIDATE | 879 | 0 | 0 | -0.091 | -0.091 | -0.091 | -0.195 | -0.195 | -0.195 |
| ETH | H4 | TRAIN | 321 | 1 | 1 | -0.064 | -0.067 | -0.067 | -0.109 | -0.112 | -0.112 |
| ETH | H4 | VALIDATE | 239 | 0 | 0 | -0.042 | -0.042 | -0.042 | -0.089 | -0.089 | -0.089 |
| SOL | M1 | TRAIN | 67927 | 104 | 92 | +0.014 | +0.013 | +0.012 | -0.540 | -0.543 | -0.543 |
| SOL | M1 | VALIDATE | 47611 | 44 | 36 | -0.002 | -0.003 | -0.003 | -0.690 | -0.692 | -0.692 |
| SOL | M5 | TRAIN | 13995 | 1 | 0 | +0.011 | +0.011 | +0.011 | -0.219 | -0.219 | -0.219 |
| SOL | M5 | VALIDATE | 10033 | 1 | 0 | -0.015 | -0.015 | -0.015 | -0.300 | -0.300 | -0.300 |
| SOL | M15 | TRAIN | 4822 | 1 | 1 | -0.003 | -0.003 | -0.003 | -0.130 | -0.130 | -0.130 |
| SOL | M15 | VALIDATE | 3395 | 0 | 0 | -0.057 | -0.057 | -0.057 | -0.220 | -0.220 | -0.220 |
| SOL | H1 | TRAIN | 1233 | 1 | 0 | +0.061 | +0.061 | +0.061 | +0.002 | +0.002 | +0.001 |
| SOL | H1 | VALIDATE | 844 | 0 | 0 | -0.021 | -0.021 | -0.021 | -0.094 | -0.094 | -0.094 |
| SOL | H4 | TRAIN | 286 | 0 | 0 | -0.037 | -0.037 | -0.037 | -0.064 | -0.064 | -0.064 |
| SOL | H4 | VALIDATE | 211 | 0 | 0 | -0.144 | -0.144 | -0.144 | -0.178 | -0.178 | -0.178 |

### 5.3f Funding (selected variant): the holding cost inside net R

| asset | tf | segment | mean funding in R (+ = paid) | settlements per trade | trades that met a settlement |
|---|---|---|---|---|---|
| BTC | M1 | TRAIN | -0.0001 | 0.05 | 4.7 % |
| BTC | M1 | VALIDATE | -0.0001 | 0.05 | 4.8 % |
| BTC | M5 | TRAIN | -0.0000 | 0.22 | 21.6 % |
| BTC | M5 | VALIDATE | +0.0001 | 0.22 | 21.8 % |
| BTC | M15 | TRAIN | -0.0001 | 0.65 | 52.6 % |
| BTC | M15 | VALIDATE | +0.0005 | 0.67 | 53.2 % |
| BTC | H1 | TRAIN | +0.0015 | 2.51 | 79.7 % |
| BTC | H1 | VALIDATE | +0.0004 | 2.71 | 83.9 % |
| BTC | H4 | TRAIN | +0.0027 | 10.38 | 94.4 % |
| BTC | H4 | VALIDATE | -0.0012 | 10.53 | 90.5 % |
| ETH | M1 | TRAIN | +0.0000 | 0.05 | 4.6 % |
| ETH | M1 | VALIDATE | -0.0001 | 0.05 | 5.1 % |
| ETH | M5 | TRAIN | +0.0001 | 0.22 | 22.0 % |
| ETH | M5 | VALIDATE | -0.0000 | 0.22 | 21.7 % |
| ETH | M15 | TRAIN | +0.0006 | 0.65 | 52.5 % |
| ETH | M15 | VALIDATE | +0.0004 | 0.64 | 52.0 % |
| ETH | H1 | TRAIN | +0.0019 | 2.54 | 80.2 % |
| ETH | H1 | VALIDATE | +0.0014 | 2.72 | 81.5 % |
| ETH | H4 | TRAIN | +0.0028 | 10.60 | 93.5 % |
| ETH | H4 | VALIDATE | +0.0010 | 9.06 | 95.4 % |
| SOL | M1 | TRAIN | +0.0002 | 0.05 | 4.9 % |
| SOL | M1 | VALIDATE | -0.0000 | 0.05 | 4.9 % |
| SOL | M5 | TRAIN | +0.0002 | 0.23 | 22.5 % |
| SOL | M5 | VALIDATE | +0.0001 | 0.22 | 22.3 % |
| SOL | M15 | TRAIN | +0.0001 | 0.67 | 53.6 % |
| SOL | M15 | VALIDATE | -0.0001 | 0.66 | 53.3 % |
| SOL | H1 | TRAIN | +0.0010 | 2.74 | 81.9 % |
| SOL | H1 | VALIDATE | -0.0004 | 2.58 | 81.4 % |
| SOL | H4 | TRAIN | -0.0001 | 10.70 | 96.2 % |
| SOL | H4 | VALIDATE | -0.0011 | 9.18 | 96.2 % |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | -0.010 | +0.015 | -0.025 [-0.035, -0.015] | +1.138 | +1.296 |
| BTC | M1 | VALIDATE | +0.018 | +0.015 | +0.003 [-0.020, +0.032] | +1.488 | +1.596 |
| BTC | M5 | TRAIN | -0.055 | +0.004 | -0.059 [-0.076, -0.042] | +0.471 | +0.466 |
| BTC | M5 | VALIDATE | -0.003 | +0.001 | -0.004 [-0.029, +0.020] | +0.604 | +0.595 |
| BTC | M15 | TRAIN | -0.051 | -0.002 | -0.050 [-0.083, -0.015] | +0.255 | +0.248 |
| BTC | M15 | VALIDATE | -0.028 | +0.004 | -0.031 [-0.071, +0.007] | +0.324 | +0.318 |
| BTC | H1 | TRAIN | -0.040 | -0.010 | -0.030 [-0.090, +0.031] | +0.122 | +0.115 |
| BTC | H1 | VALIDATE | -0.061 | +0.036 | -0.097 [-0.174, -0.013] | +0.143 | +0.138 |
| BTC | H4 | TRAIN | -0.084 | -0.029 | -0.055 [-0.173, +0.070] | +0.055 | +0.053 |
| BTC | H4 | VALIDATE | -0.173 | +0.030 | -0.203 [-0.367, -0.030] | +0.064 | +0.063 |
| ETH | M1 | TRAIN | -0.002 | +0.012 | -0.014 [-0.023, -0.004] | +0.894 | +0.949 |
| ETH | M1 | VALIDATE | +0.011 | +0.021 | -0.010 [-0.023, +0.004] | +1.029 | +1.041 |
| ETH | M5 | TRAIN | -0.014 | +0.009 | -0.023 [-0.044, -0.003] | +0.364 | +0.357 |
| ETH | M5 | VALIDATE | -0.009 | +0.017 | -0.025 [-0.049, +0.000] | +0.412 | +0.403 |
| ETH | M15 | TRAIN | -0.029 | -0.002 | -0.027 [-0.062, +0.006] | +0.201 | +0.192 |
| ETH | M15 | VALIDATE | -0.001 | +0.010 | -0.011 [-0.049, +0.025] | +0.230 | +0.225 |
| ETH | H1 | TRAIN | -0.047 | -0.008 | -0.039 [-0.094, +0.020] | +0.092 | +0.089 |
| ETH | H1 | VALIDATE | -0.091 | -0.006 | -0.085 [-0.168, +0.002] | +0.104 | +0.099 |
| ETH | H4 | TRAIN | -0.064 | +0.001 | -0.065 [-0.200, +0.075] | +0.045 | +0.039 |
| ETH | H4 | VALIDATE | -0.042 | +0.030 | -0.072 [-0.208, +0.076] | +0.047 | +0.046 |
| SOL | M1 | TRAIN | +0.014 | +0.016 | -0.002 [-0.014, +0.009] | +0.553 | +0.551 |
| SOL | M1 | VALIDATE | -0.002 | +0.012 | -0.015 [-0.025, -0.005] | +0.688 | +0.685 |
| SOL | M5 | TRAIN | +0.011 | +0.017 | -0.006 [-0.027, +0.014] | +0.229 | +0.223 |
| SOL | M5 | VALIDATE | -0.015 | +0.004 | -0.019 [-0.040, +0.001] | +0.285 | +0.281 |
| SOL | M15 | TRAIN | -0.003 | +0.012 | -0.015 [-0.054, +0.026] | +0.127 | +0.122 |
| SOL | M15 | VALIDATE | -0.057 | +0.003 | -0.060 [-0.102, -0.020] | +0.162 | +0.158 |
| SOL | H1 | TRAIN | +0.061 | +0.007 | +0.054 [-0.014, +0.123] | +0.060 | +0.057 |
| SOL | H1 | VALIDATE | -0.021 | +0.027 | -0.048 [-0.130, +0.034] | +0.073 | +0.071 |
| SOL | H4 | TRAIN | -0.037 | -0.023 | -0.014 [-0.149, +0.129] | +0.027 | +0.026 |
| SOL | H4 | VALIDATE | -0.144 | +0.047 | -0.191 [-0.344, -0.032] | +0.034 | +0.034 |

### 5.4 With the structure / against it (descriptive split of the same trades; no verdict)

| asset | tf | segment | with: n | with: net R x1 | with: real − baseline | against: n | against: net R x1 | against: real − baseline |
|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 38698 | -1.197 | +0.160 | 37523 | -1.098 | +0.105 |
| BTC | M1 | VALIDATE | 24362 | -1.482 | +0.136 | 23412 | -1.457 | +0.087 |
| BTC | M5 | TRAIN | 8570 | -0.548 | -0.051 | 8123 | -0.504 | -0.078 |
| BTC | M5 | VALIDATE | 5579 | -0.636 | -0.019 | 5154 | -0.577 | -0.009 |
| BTC | M15 | TRAIN | 2950 | -0.351 | -0.083 | 2826 | -0.260 | -0.029 |
| BTC | M15 | VALIDATE | 1954 | -0.358 | -0.025 | 1795 | -0.346 | -0.052 |
| BTC | H1 | TRAIN | 769 | -0.195 | -0.065 | 716 | -0.128 | -0.008 |
| BTC | H1 | VALIDATE | 505 | -0.249 | -0.145 | 451 | -0.154 | -0.053 |
| BTC | H4 | TRAIN | 166 | -0.255 | -0.201 | 174 | -0.028 | +0.080 |
| BTC | H4 | VALIDATE | 125 | -0.356 | -0.310 | 106 | -0.096 | -0.079 |
| ETH | M1 | TRAIN | 39077 | -0.929 | +0.056 | 37069 | -0.861 | +0.025 |
| ETH | M1 | VALIDATE | 25866 | -1.046 | +0.011 | 24249 | -0.987 | -0.006 |
| ETH | M5 | TRAIN | 8427 | -0.396 | -0.029 | 7896 | -0.360 | -0.031 |
| ETH | M5 | VALIDATE | 5716 | -0.420 | -0.013 | 5207 | -0.422 | -0.057 |
| ETH | M15 | TRAIN | 2878 | -0.250 | -0.046 | 2723 | -0.209 | -0.027 |
| ETH | M15 | VALIDATE | 1884 | -0.226 | +0.004 | 1792 | -0.238 | -0.038 |
| ETH | H1 | TRAIN | 739 | -0.191 | -0.101 | 688 | -0.082 | +0.021 |
| ETH | H1 | VALIDATE | 465 | -0.171 | -0.080 | 414 | -0.221 | -0.100 |
| ETH | H4 | TRAIN | 163 | -0.136 | -0.096 | 158 | -0.082 | -0.046 |
| ETH | H4 | VALIDATE | 117 | -0.057 | -0.013 | 122 | -0.120 | -0.130 |
| SOL | M1 | TRAIN | 34639 | -0.548 | +0.001 | 33288 | -0.531 | -0.010 |
| SOL | M1 | VALIDATE | 24565 | -0.706 | -0.018 | 23046 | -0.673 | -0.017 |
| SOL | M5 | TRAIN | 7272 | -0.227 | -0.012 | 6723 | -0.209 | -0.014 |
| SOL | M5 | VALIDATE | 5154 | -0.306 | -0.017 | 4879 | -0.293 | -0.030 |
| SOL | M15 | TRAIN | 2476 | -0.117 | +0.005 | 2346 | -0.142 | -0.048 |
| SOL | M15 | VALIDATE | 1743 | -0.172 | -0.008 | 1652 | -0.269 | -0.124 |
| SOL | H1 | TRAIN | 638 | +0.051 | +0.097 | 595 | -0.051 | +0.003 |
| SOL | H1 | VALIDATE | 423 | -0.115 | -0.075 | 421 | -0.073 | -0.024 |
| SOL | H4 | TRAIN | 138 | -0.047 | +0.031 | 148 | -0.081 | -0.057 |
| SOL | H4 | VALIDATE | 117 | -0.023 | -0.019 | 94 | -0.371 | -0.407 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ |
|---|---|---|---|---|---|
| BTC | M1 | 30000 | 5000 | 1433 | 0 |
| BTC | M5 | 30000 | 5000 | 1573 | 0 |
| BTC | M15 | 30000 | 5000 | 1485 | 0 |
| BTC | H1 | 13140 | 5000 | 698 | 0 |
| BTC | H4 | 3285 | 3285 | 163 | 0 |
| ETH | M1 | 30000 | 5000 | 1355 | 0 |
| ETH | M5 | 30000 | 5000 | 1586 | 0 |
| ETH | M15 | 30000 | 5000 | 1462 | 0 |
| ETH | H1 | 13140 | 5000 | 689 | 0 |
| ETH | H4 | 3285 | 3285 | 156 | 0 |
| SOL | M1 | 30000 | 5000 | 1465 | 0 |
| SOL | M5 | 30000 | 5000 | 1301 | 0 |
| SOL | M15 | 25426 | 5000 | 1032 | 0 |
| SOL | H1 | 6356 | 5000 | 269 | 0 |
| SOL | H4 | 1589 | 1589 | 82 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | M1 | DOWN/HIGH/WEEKDAY | 2285 | -0.014 | -0.922 | [-1.051, -0.804] | -0.023 | n >= 100 |
| BTC | M1 | DOWN/HIGH/WEEKEND | 1174 | +0.041 | -1.568 | [-2.050, -1.234] | +0.182 | n >= 100 |
| BTC | M1 | DOWN/LOW/WEEKDAY | 853 | +0.004 | -1.755 | [-2.262, -0.854] | -0.001 | n >= 100 |
| BTC | M1 | DOWN/LOW/WEEKEND | 265 | +0.009 | -3.928 | [-5.878, -1.907] | +0.293 | n >= 100 |
| BTC | M1 | FLAT/HIGH/WEEKDAY | 10555 | +0.006 | -1.047 | [-1.122, -0.968] | -0.007 | n >= 100 |
| BTC | M1 | FLAT/HIGH/WEEKEND | 3608 | +0.028 | -1.730 | [-1.913, -1.538] | +0.036 | n >= 100 |
| BTC | M1 | FLAT/LOW/WEEKDAY | 9047 | +0.006 | -1.562 | [-1.678, -1.447] | +0.044 | n >= 100 |
| BTC | M1 | FLAT/LOW/WEEKEND | 3490 | +0.068 | -2.843 | [-3.158, -2.541] | +0.749 | n >= 100 |
| BTC | M1 | UP/HIGH/WEEKDAY | 5476 | +0.034 | -0.976 | [-1.113, -0.845] | +0.250 | n >= 100 |
| BTC | M1 | UP/HIGH/WEEKEND | 2294 | -0.003 | -1.809 | [-2.132, -1.542] | +0.088 | n >= 100 |
| BTC | M1 | UP/LOW/WEEKDAY | 6655 | +0.024 | -1.273 | [-1.384, -1.156] | +0.017 | n >= 100 |
| BTC | M1 | UP/LOW/WEEKEND | 2072 | +0.028 | -2.128 | [-2.369, -1.898] | +0.162 | n >= 100 |
| BTC | M5 | DOWN/HIGH/WEEKDAY | 503 | -0.028 | -0.417 | [-0.533, -0.294] | -0.064 | n >= 100 |
| BTC | M5 | DOWN/HIGH/WEEKEND | 249 | +0.064 | -0.627 | [-0.754, -0.503] | +0.012 | n >= 100 |
| BTC | M5 | DOWN/LOW/WEEKDAY | 221 | -0.093 | -0.696 | [-0.883, -0.212] | -0.110 | n >= 100 |
| BTC | M5 | DOWN/LOW/WEEKEND | 95 | -0.049 | -1.388 | [-1.973, -0.943] | -0.128 | THIN (under 100) |
| BTC | M5 | FLAT/HIGH/WEEKDAY | 2256 | -0.025 | -0.447 | [-0.507, -0.392] | -0.029 | n >= 100 |
| BTC | M5 | FLAT/HIGH/WEEKEND | 835 | +0.031 | -0.670 | [-0.812, -0.542] | +0.026 | n >= 100 |
| BTC | M5 | FLAT/LOW/WEEKDAY | 2050 | -0.036 | -0.638 | [-0.722, -0.549] | -0.039 | n >= 100 |
| BTC | M5 | FLAT/LOW/WEEKEND | 940 | -0.012 | -1.207 | [-1.405, -1.014] | -0.033 | n >= 100 |
| BTC | M5 | UP/HIGH/WEEKDAY | 1130 | +0.009 | -0.395 | [-0.471, -0.330] | +0.007 | n >= 100 |
| BTC | M5 | UP/HIGH/WEEKEND | 511 | -0.027 | -0.756 | [-0.931, -0.589] | -0.083 | n >= 100 |
| BTC | M5 | UP/LOW/WEEKDAY | 1438 | +0.065 | -0.428 | [-0.520, -0.329] | +0.054 | n >= 100 |
| BTC | M5 | UP/LOW/WEEKEND | 505 | +0.030 | -0.815 | [-0.965, -0.678] | +0.057 | n >= 100 |
| BTC | M15 | DOWN/HIGH/WEEKDAY | 163 | +0.033 | -0.153 | [-0.301, -0.037] | -0.001 | n >= 100 |
| BTC | M15 | DOWN/HIGH/WEEKEND | 85 | -0.141 | -0.521 | [-0.764, -0.270] | -0.224 | THIN (under 100) |
| BTC | M15 | DOWN/LOW/WEEKDAY | 68 | +0.151 | -0.198 | [-0.619, +0.079] | +0.137 | THIN (under 100) |
| BTC | M15 | DOWN/LOW/WEEKEND | 28 | -0.003 | -0.659 | [-1.075, +0.151] | -0.016 | THIN (under 100) |
| BTC | M15 | FLAT/HIGH/WEEKDAY | 802 | -0.054 | -0.281 | [-0.366, -0.189] | -0.068 | n >= 100 |
| BTC | M15 | FLAT/HIGH/WEEKEND | 272 | +0.000 | -0.364 | [-0.508, -0.218] | +0.001 | n >= 100 |
| BTC | M15 | FLAT/LOW/WEEKDAY | 691 | +0.010 | -0.309 | [-0.397, -0.222] | -0.017 | n >= 100 |
| BTC | M15 | FLAT/LOW/WEEKEND | 344 | -0.040 | -0.662 | [-0.805, -0.518] | -0.031 | n >= 100 |
| BTC | M15 | UP/HIGH/WEEKDAY | 426 | -0.053 | -0.272 | [-0.381, -0.176] | -0.034 | n >= 100 |
| BTC | M15 | UP/HIGH/WEEKEND | 198 | -0.074 | -0.499 | [-0.674, -0.303] | -0.118 | n >= 100 |
| BTC | M15 | UP/LOW/WEEKDAY | 489 | -0.063 | -0.337 | [-0.441, -0.225] | -0.059 | n >= 100 |
| BTC | M15 | UP/LOW/WEEKEND | 183 | +0.062 | -0.397 | [-0.599, -0.201] | +0.073 | n >= 100 |
| BTC | H1 | DOWN/HIGH/WEEKDAY | 41 | -0.017 | -0.095 | [-0.505, +0.482] | -0.019 | THIN (under 100) |
| BTC | H1 | DOWN/HIGH/WEEKEND | 32 | -0.168 | -0.329 | [-0.529, -0.152] | -0.279 | THIN (under 100) |
| BTC | H1 | DOWN/LOW/WEEKDAY | 16 | -0.051 | -0.183 | — | -0.117 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKEND | 6 | -0.242 | -0.562 | — | -0.180 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 185 | -0.046 | -0.147 | [-0.312, +0.030] | -0.043 | n >= 100 |
| BTC | H1 | FLAT/HIGH/WEEKEND | 78 | +0.026 | -0.121 | [-0.416, +0.157] | -0.001 | THIN (under 100) |
| BTC | H1 | FLAT/LOW/WEEKDAY | 181 | +0.058 | -0.087 | [-0.261, +0.106] | -0.030 | n >= 100 |
| BTC | H1 | FLAT/LOW/WEEKEND | 83 | -0.294 | -0.565 | [-0.787, -0.308] | -0.366 | THIN (under 100) |
| BTC | H1 | UP/HIGH/WEEKDAY | 115 | -0.173 | -0.262 | [-0.435, -0.092] | -0.145 | n >= 100 |
| BTC | H1 | UP/HIGH/WEEKEND | 35 | +0.217 | +0.022 | [-0.491, +0.685] | +0.064 | THIN (under 100) |
| BTC | H1 | UP/LOW/WEEKDAY | 141 | -0.246 | -0.382 | [-0.558, -0.200] | -0.283 | n >= 100 |
| BTC | H1 | UP/LOW/WEEKEND | 43 | +0.396 | +0.187 | [-0.318, +0.674] | +0.322 | THIN (under 100) |
| BTC | H4 | DOWN/HIGH/WEEKDAY | 10 | +0.261 | +0.220 | — | +0.149 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKEND | 4 | -0.305 | -0.362 | — | -0.216 | CANNOT SEPARATE |
| BTC | H4 | DOWN/LOW/WEEKDAY | 3 | -0.424 | -0.487 | — | -0.402 | CANNOT SEPARATE |
| BTC | H4 | DOWN/LOW/WEEKEND | 3 | -0.690 | -0.859 | — | -0.459 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKDAY | 57 | -0.037 | -0.090 | [-0.341, +0.163] | -0.082 | THIN (under 100) |
| BTC | H4 | FLAT/HIGH/WEEKEND | 17 | +0.508 | +0.435 | — | +0.530 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKDAY | 41 | -0.366 | -0.440 | [-0.693, -0.181] | -0.404 | THIN (under 100) |
| BTC | H4 | FLAT/LOW/WEEKEND | 21 | -0.483 | -0.573 | [-0.978, -0.126] | -0.483 | THIN (under 100) |
| BTC | H4 | UP/HIGH/WEEKDAY | 19 | -0.167 | -0.188 | — | -0.171 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKEND | 13 | -0.550 | -0.615 | — | -0.653 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKDAY | 33 | -0.031 | -0.095 | [-0.515, +0.451] | -0.116 | THIN (under 100) |
| BTC | H4 | UP/LOW/WEEKEND | 10 | -0.795 | -0.882 | — | -0.713 | CANNOT SEPARATE |
| ETH | M1 | DOWN/HIGH/WEEKDAY | 8435 | -0.007 | -0.740 | [-0.813, -0.671] | -0.017 | n >= 100 |
| ETH | M1 | DOWN/HIGH/WEEKEND | 3259 | +0.048 | -1.007 | [-1.141, -0.877] | +0.025 | n >= 100 |
| ETH | M1 | DOWN/LOW/WEEKDAY | 895 | +0.077 | -1.722 | [-2.138, -1.243] | +0.091 | n >= 100 |
| ETH | M1 | DOWN/LOW/WEEKEND | 237 | -0.031 | -3.375 | [-3.936, -2.863] | +0.576 | n >= 100 |
| ETH | M1 | FLAT/HIGH/WEEKDAY | 7964 | +0.028 | -0.845 | [-0.907, -0.782] | +0.004 | n >= 100 |
| ETH | M1 | FLAT/HIGH/WEEKEND | 2966 | +0.026 | -1.319 | [-1.484, -1.154] | -0.001 | n >= 100 |
| ETH | M1 | FLAT/LOW/WEEKDAY | 5792 | +0.021 | -1.216 | [-1.357, -1.070] | +0.016 | n >= 100 |
| ETH | M1 | FLAT/LOW/WEEKEND | 2116 | +0.038 | -2.034 | [-2.513, -1.651] | +0.168 | n >= 100 |
| ETH | M1 | UP/HIGH/WEEKDAY | 8346 | -0.010 | -0.845 | [-0.948, -0.751] | -0.039 | n >= 100 |
| ETH | M1 | UP/HIGH/WEEKEND | 3568 | +0.037 | -1.206 | [-1.380, -1.050] | +0.023 | n >= 100 |
| ETH | M1 | UP/LOW/WEEKDAY | 4632 | -0.025 | -0.804 | [-0.889, -0.718] | -0.045 | n >= 100 |
| ETH | M1 | UP/LOW/WEEKEND | 1905 | -0.017 | -1.083 | [-1.279, -0.932] | -0.028 | n >= 100 |
| ETH | M5 | DOWN/HIGH/WEEKDAY | 1772 | -0.036 | -0.335 | [-0.408, -0.271] | -0.052 | n >= 100 |
| ETH | M5 | DOWN/HIGH/WEEKEND | 714 | +0.061 | -0.384 | [-0.473, -0.294] | +0.017 | n >= 100 |
| ETH | M5 | DOWN/LOW/WEEKDAY | 224 | -0.049 | -0.745 | [-0.915, -0.271] | -0.145 | n >= 100 |
| ETH | M5 | DOWN/LOW/WEEKEND | 72 | -0.033 | -1.383 | [-2.606, -1.230] | +0.089 | THIN (under 100) |
| ETH | M5 | FLAT/HIGH/WEEKDAY | 1698 | -0.017 | -0.380 | [-0.435, -0.319] | -0.062 | n >= 100 |
| ETH | M5 | FLAT/HIGH/WEEKEND | 674 | -0.018 | -0.547 | [-0.693, -0.401] | -0.050 | n >= 100 |
| ETH | M5 | FLAT/LOW/WEEKDAY | 1256 | +0.002 | -0.451 | [-0.523, -0.381] | -0.029 | n >= 100 |
| ETH | M5 | FLAT/LOW/WEEKEND | 486 | -0.020 | -0.768 | [-0.931, -0.601] | -0.022 | n >= 100 |
| ETH | M5 | UP/HIGH/WEEKDAY | 1766 | -0.027 | -0.356 | [-0.406, -0.304] | -0.041 | n >= 100 |
| ETH | M5 | UP/HIGH/WEEKEND | 856 | +0.026 | -0.476 | [-0.597, -0.369] | -0.014 | n >= 100 |
| ETH | M5 | UP/LOW/WEEKDAY | 998 | +0.022 | -0.288 | [-0.381, -0.197] | +0.014 | n >= 100 |
| ETH | M5 | UP/LOW/WEEKEND | 407 | -0.020 | -0.456 | [-0.590, -0.295] | -0.026 | n >= 100 |
| ETH | M15 | DOWN/HIGH/WEEKDAY | 595 | -0.066 | -0.228 | [-0.320, -0.138] | -0.080 | n >= 100 |
| ETH | M15 | DOWN/HIGH/WEEKEND | 249 | +0.107 | -0.131 | [-0.258, +0.006] | +0.052 | n >= 100 |
| ETH | M15 | DOWN/LOW/WEEKDAY | 71 | +0.063 | -0.290 | [-0.566, -0.186] | +0.062 | THIN (under 100) |
| ETH | M15 | DOWN/LOW/WEEKEND | 30 | -0.046 | -0.655 | [-0.660, -0.651] | +0.159 | THIN (under 100) |
| ETH | M15 | FLAT/HIGH/WEEKDAY | 559 | -0.043 | -0.236 | [-0.336, -0.138] | -0.053 | n >= 100 |
| ETH | M15 | FLAT/HIGH/WEEKEND | 228 | -0.015 | -0.314 | [-0.489, -0.128] | -0.017 | n >= 100 |
| ETH | M15 | FLAT/LOW/WEEKDAY | 400 | +0.022 | -0.238 | [-0.370, -0.096] | -0.015 | n >= 100 |
| ETH | M15 | FLAT/LOW/WEEKEND | 204 | +0.064 | -0.397 | [-0.577, -0.209] | +0.060 | n >= 100 |
| ETH | M15 | UP/HIGH/WEEKDAY | 572 | -0.066 | -0.247 | [-0.349, -0.155] | -0.070 | n >= 100 |
| ETH | M15 | UP/HIGH/WEEKEND | 264 | +0.139 | -0.150 | [-0.300, -0.005] | +0.096 | n >= 100 |
| ETH | M15 | UP/LOW/WEEKDAY | 342 | +0.078 | -0.085 | [-0.220, +0.048] | +0.069 | n >= 100 |
| ETH | M15 | UP/LOW/WEEKEND | 162 | -0.095 | -0.327 | [-0.539, -0.113] | -0.109 | n >= 100 |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 126 | -0.123 | -0.198 | [-0.395, +0.024] | -0.113 | n >= 100 |
| ETH | H1 | DOWN/HIGH/WEEKEND | 51 | -0.356 | -0.464 | [-0.792, -0.060] | -0.263 | THIN (under 100) |
| ETH | H1 | DOWN/LOW/WEEKDAY | 15 | -0.252 | -0.402 | — | -0.291 | CANNOT SEPARATE |
| ETH | H1 | DOWN/LOW/WEEKEND | 8 | -1.000 | -1.305 | — | -0.980 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 162 | +0.057 | -0.035 | [-0.229, +0.181] | +0.078 | n >= 100 |
| ETH | H1 | FLAT/HIGH/WEEKEND | 46 | -0.197 | -0.317 | [-0.649, +0.030] | -0.138 | THIN (under 100) |
| ETH | H1 | FLAT/LOW/WEEKDAY | 102 | -0.010 | -0.123 | [-0.327, +0.102] | -0.091 | n >= 100 |
| ETH | H1 | FLAT/LOW/WEEKEND | 47 | -0.181 | -0.399 | [-0.807, +0.039] | -0.304 | THIN (under 100) |
| ETH | H1 | UP/HIGH/WEEKDAY | 149 | -0.155 | -0.235 | [-0.436, -0.029] | -0.130 | n >= 100 |
| ETH | H1 | UP/HIGH/WEEKEND | 68 | -0.021 | -0.144 | [-0.432, +0.198] | +0.081 | THIN (under 100) |
| ETH | H1 | UP/LOW/WEEKDAY | 72 | -0.049 | -0.119 | [-0.404, +0.166] | -0.144 | THIN (under 100) |
| ETH | H1 | UP/LOW/WEEKEND | 33 | +0.090 | -0.030 | [-0.517, +0.479] | +0.087 | THIN (under 100) |
| ETH | H4 | DOWN/HIGH/WEEKDAY | 43 | -0.101 | -0.136 | [-0.504, +0.281] | -0.072 | THIN (under 100) |
| ETH | H4 | DOWN/HIGH/WEEKEND | 15 | +0.438 | +0.392 | — | +0.516 | CANNOT SEPARATE |
| ETH | H4 | DOWN/LOW/WEEKDAY | 4 | +0.029 | -0.033 | — | -0.064 | CANNOT SEPARATE |
| ETH | H4 | DOWN/LOW/WEEKEND | 2 | -1.000 | -1.111 | — | -0.782 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKDAY | 38 | +0.056 | +0.011 | [-0.302, +0.295] | +0.052 | THIN (under 100) |
| ETH | H4 | FLAT/HIGH/WEEKEND | 16 | -0.532 | -0.597 | — | -0.469 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKDAY | 29 | +0.086 | +0.031 | [-0.255, +0.311] | -0.343 | THIN (under 100) |
| ETH | H4 | FLAT/LOW/WEEKEND | 10 | -0.359 | -0.428 | — | -0.486 | CANNOT SEPARATE |
| ETH | H4 | UP/HIGH/WEEKDAY | 41 | -0.137 | -0.172 | [-0.531, +0.173] | -0.076 | THIN (under 100) |
| ETH | H4 | UP/HIGH/WEEKEND | 18 | -0.223 | -0.271 | — | -0.100 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKDAY | 18 | +0.369 | +0.322 | — | +0.291 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKEND | 5 | +0.029 | -0.047 | — | -0.021 | CANNOT SEPARATE |
| SOL | M1 | DOWN/HIGH/WEEKDAY | 6043 | +0.001 | -0.552 | [-0.616, -0.484] | -0.007 | n >= 100 |
| SOL | M1 | DOWN/HIGH/WEEKEND | 2424 | -0.056 | -0.838 | [-0.926, -0.749] | -0.076 | n >= 100 |
| SOL | M1 | DOWN/LOW/WEEKDAY | 2990 | -0.011 | -0.749 | [-0.824, -0.674] | -0.030 | n >= 100 |
| SOL | M1 | DOWN/LOW/WEEKEND | 1163 | +0.055 | -1.013 | [-1.169, -0.873] | +0.073 | n >= 100 |
| SOL | M1 | FLAT/HIGH/WEEKDAY | 3012 | -0.019 | -0.603 | [-0.678, -0.530] | -0.014 | n >= 100 |
| SOL | M1 | FLAT/HIGH/WEEKEND | 1219 | +0.015 | -0.759 | [-0.862, -0.643] | -0.030 | n >= 100 |
| SOL | M1 | FLAT/LOW/WEEKDAY | 5111 | +0.015 | -0.789 | [-0.869, -0.713] | -0.003 | n >= 100 |
| SOL | M1 | FLAT/LOW/WEEKEND | 2573 | -0.021 | -1.103 | [-1.217, -0.995] | -0.046 | n >= 100 |
| SOL | M1 | UP/HIGH/WEEKDAY | 6064 | -0.012 | -0.467 | [-0.533, -0.407] | -0.032 | n >= 100 |
| SOL | M1 | UP/HIGH/WEEKEND | 2593 | +0.026 | -0.566 | [-0.650, -0.489] | +0.009 | n >= 100 |
| SOL | M1 | UP/LOW/WEEKDAY | 10773 | +0.003 | -0.650 | [-0.712, -0.592] | -0.012 | n >= 100 |
| SOL | M1 | UP/LOW/WEEKEND | 3646 | -0.008 | -0.871 | [-0.960, -0.781] | -0.024 | n >= 100 |
| SOL | M5 | DOWN/HIGH/WEEKDAY | 1266 | -0.057 | -0.283 | [-0.366, -0.195] | -0.060 | n >= 100 |
| SOL | M5 | DOWN/HIGH/WEEKEND | 485 | -0.123 | -0.450 | [-0.509, -0.386] | -0.122 | n >= 100 |
| SOL | M5 | DOWN/LOW/WEEKDAY | 644 | -0.007 | -0.320 | [-0.408, -0.224] | -0.015 | n >= 100 |
| SOL | M5 | DOWN/LOW/WEEKEND | 257 | +0.040 | -0.426 | [-0.550, -0.301] | -0.003 | n >= 100 |
| SOL | M5 | FLAT/HIGH/WEEKDAY | 681 | -0.040 | -0.282 | [-0.370, -0.183] | -0.017 | n >= 100 |
| SOL | M5 | FLAT/HIGH/WEEKEND | 255 | -0.050 | -0.362 | [-0.507, -0.194] | -0.119 | n >= 100 |
| SOL | M5 | FLAT/LOW/WEEKDAY | 1069 | -0.059 | -0.383 | [-0.453, -0.306] | -0.064 | n >= 100 |
| SOL | M5 | FLAT/LOW/WEEKEND | 572 | -0.010 | -0.453 | [-0.547, -0.356] | -0.034 | n >= 100 |
| SOL | M5 | UP/HIGH/WEEKDAY | 1193 | +0.014 | -0.183 | [-0.244, -0.120] | -0.002 | n >= 100 |
| SOL | M5 | UP/HIGH/WEEKEND | 521 | +0.081 | -0.167 | [-0.275, -0.066] | +0.071 | n >= 100 |
| SOL | M5 | UP/LOW/WEEKDAY | 2276 | +0.023 | -0.242 | [-0.290, -0.200] | +0.013 | n >= 100 |
| SOL | M5 | UP/LOW/WEEKEND | 814 | -0.031 | -0.381 | [-0.508, -0.253] | -0.026 | n >= 100 |
| SOL | M15 | DOWN/HIGH/WEEKDAY | 405 | -0.134 | -0.259 | [-0.387, -0.120] | -0.122 | n >= 100 |
| SOL | M15 | DOWN/HIGH/WEEKEND | 165 | -0.035 | -0.210 | [-0.373, -0.031] | -0.054 | n >= 100 |
| SOL | M15 | DOWN/LOW/WEEKDAY | 211 | -0.081 | -0.251 | [-0.340, -0.179] | -0.099 | n >= 100 |
| SOL | M15 | DOWN/LOW/WEEKEND | 98 | +0.011 | -0.259 | [-0.669, +0.078] | -0.063 | THIN (under 100) |
| SOL | M15 | FLAT/HIGH/WEEKDAY | 208 | -0.014 | -0.154 | [-0.353, +0.063] | -0.034 | n >= 100 |
| SOL | M15 | FLAT/HIGH/WEEKEND | 96 | +0.218 | +0.035 | [-0.196, +0.309] | +0.156 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKDAY | 375 | -0.050 | -0.232 | [-0.338, -0.128] | -0.057 | n >= 100 |
| SOL | M15 | FLAT/LOW/WEEKEND | 179 | -0.063 | -0.319 | [-0.510, -0.089] | -0.056 | n >= 100 |
| SOL | M15 | UP/HIGH/WEEKDAY | 403 | -0.004 | -0.113 | [-0.214, -0.012] | -0.018 | n >= 100 |
| SOL | M15 | UP/HIGH/WEEKEND | 166 | +0.053 | -0.079 | [-0.264, +0.088] | +0.057 | n >= 100 |
| SOL | M15 | UP/LOW/WEEKDAY | 784 | -0.081 | -0.233 | [-0.326, -0.144] | -0.095 | n >= 100 |
| SOL | M15 | UP/LOW/WEEKEND | 305 | -0.163 | -0.371 | [-0.516, -0.226] | -0.123 | n >= 100 |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 104 | -0.251 | -0.313 | [-0.498, -0.123] | -0.203 | n >= 100 |
| SOL | H1 | DOWN/HIGH/WEEKEND | 39 | +0.493 | +0.410 | [-0.020, +0.903] | +0.343 | THIN (under 100) |
| SOL | H1 | DOWN/LOW/WEEKDAY | 56 | +0.006 | -0.065 | [-0.253, +0.111] | -0.081 | THIN (under 100) |
| SOL | H1 | DOWN/LOW/WEEKEND | 14 | +0.601 | +0.474 | — | +0.523 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 43 | +0.268 | +0.207 | [-0.149, +0.617] | +0.245 | THIN (under 100) |
| SOL | H1 | FLAT/HIGH/WEEKEND | 22 | -0.003 | -0.103 | [-0.643, +0.626] | -0.116 | THIN (under 100) |
| SOL | H1 | FLAT/LOW/WEEKDAY | 93 | -0.125 | -0.220 | [-0.404, -0.016] | -0.205 | THIN (under 100) |
| SOL | H1 | FLAT/LOW/WEEKEND | 47 | +0.056 | -0.046 | [-0.417, +0.301] | +0.110 | THIN (under 100) |
| SOL | H1 | UP/HIGH/WEEKDAY | 98 | -0.016 | -0.063 | [-0.246, +0.126] | -0.055 | THIN (under 100) |
| SOL | H1 | UP/HIGH/WEEKEND | 36 | -0.044 | -0.104 | [-0.525, +0.442] | +0.111 | THIN (under 100) |
| SOL | H1 | UP/LOW/WEEKDAY | 209 | -0.043 | -0.107 | [-0.297, +0.098] | -0.069 | n >= 100 |
| SOL | H1 | UP/LOW/WEEKEND | 83 | -0.117 | -0.211 | [-0.467, +0.036] | -0.185 | THIN (under 100) |
| SOL | H4 | DOWN/HIGH/WEEKDAY | 20 | -0.277 | -0.306 | [-0.781, +0.385] | -0.365 | THIN (under 100) |
| SOL | H4 | DOWN/HIGH/WEEKEND | 9 | +0.179 | +0.145 | — | +0.139 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKDAY | 13 | -0.102 | -0.144 | — | -0.016 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKEND | 6 | -0.166 | -0.216 | — | -0.050 | CANNOT SEPARATE |
| SOL | H4 | FLAT/HIGH/WEEKDAY | 16 | -0.582 | -0.607 | — | -0.668 | CANNOT SEPARATE |
| SOL | H4 | FLAT/HIGH/WEEKEND | 4 | -0.973 | -1.005 | — | -0.958 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKDAY | 20 | +0.169 | +0.128 | [-0.433, +0.725] | +0.096 | THIN (under 100) |
| SOL | H4 | FLAT/LOW/WEEKEND | 8 | +0.215 | +0.162 | — | +0.270 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKDAY | 27 | -0.070 | -0.089 | [-0.489, +0.340] | -0.025 | THIN (under 100) |
| SOL | H4 | UP/HIGH/WEEKEND | 11 | -0.453 | -0.477 | — | -0.392 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKDAY | 51 | +0.040 | +0.007 | [-0.321, +0.368] | -0.118 | THIN (under 100) |
| SOL | H4 | UP/LOW/WEEKEND | 26 | -0.428 | -0.477 | [-0.845, -0.059] | -0.477 | THIN (under 100) |

## 6. Known limits

- Entry is at the close: there is no waiting state, so every recordable setup becomes a trade.
- With-structure (BUY at HL, SELL at LH) and against-structure setups are shown apart below; the verdict is for all setups together, as the Terminal records them.
- 1R on M1–M5 is often smaller than the round-trip cost; see `median cost in R`.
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

| asset | tf | `pivot_strength` | n (VALIDATE) | verdict | flag | why | gross R: real vs random twins (diagnostic) |
|---|---|---|---|---|---|---|---|
| BTC | M1 | 5 | 47774 | **NOT WORTH THE COST** |  | gross mean R lower bound > 0 but net mean R at cost x1 <= 0 | not different from the twins' (+0.003 [-0.020, +0.032]) |
| BTC | M5 | 5 | 10733 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.004 [-0.029, +0.020]) |
| BTC | M15 | 5 | 3749 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.031 [-0.071, +0.007]) |
| BTC | H1 | 5 | 956 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | real gross BELOW the twins' (-0.097, upper bound -0.013) |
| BTC | H4 | 5 | 231 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | real gross BELOW the twins' (-0.203, upper bound -0.030) |
| ETH | M1 | 5 | 50115 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.010 [-0.023, +0.004]) |
| ETH | M5 | 5 | 10923 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.025 [-0.049, +0.000]) |
| ETH | M15 | 5 | 3676 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.011 [-0.049, +0.025]) |
| ETH | H1 | 5 | 879 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.085 [-0.168, +0.002]) |
| ETH | H4 | 5 | 239 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.072 [-0.208, +0.076]) |
| SOL | M1 | 5 | 47611 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | real gross BELOW the twins' (-0.015, upper bound -0.005) |
| SOL | M5 | 5 | 10033 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.019 [-0.040, +0.001]) |
| SOL | M15 | 5 | 3395 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | real gross BELOW the twins' (-0.060, upper bound -0.020) |
| SOL | H1 | 5 | 844 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.048 [-0.130, +0.034]) |
| SOL | H4 | 5 | 211 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | real gross BELOW the twins' (-0.191, upper bound -0.032) |

**Read NOT WORTH THE COST with the last column.** The label is the rule fixed beforehand (gross lower bound > 0, net ≤ 0). In 1 of the 1 such rows the real gross R is NOT above the gross R of the random twins: there the positive gross is shared by random plans of the same order type (the fill model: an order filled at exactly its trigger price; see `reports/fill_engine_null_check.md`) and is not an edge of the pattern. In the other 0 it is above the twins' by the amount shown; compare that amount with the mean cost in R in table 5.3b.

Chance alone at 5 % over 15 combinations: about 0.75 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
