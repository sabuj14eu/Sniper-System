# Fibonacci extension + Fibonacci plan (plan 5.2) — P1 offline report

Generated 2026-12-26T17:27:10Z · version `p1-v1` · run wall-clock 110.9 s · market SPOT · venue Binance · source data.binance.vision 1m klines.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/fib.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 15 asset x timeframe combinations the PROVISIONAL verdicts are: NOT ROBUST: 9, NOT WORTH THE COST: 6. See section 7.

## 2. Required data source

Binance SPOT 1m klines, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance spot's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

Ported from the SignalMesh Terminal `fibplan.py` (fib-plan-v1) on the A-B-C of `studies.fib_extension` (commit ae89d33); a test compares the port with the Terminal's own code.

- **Swings:** confirmed pivots of strength L (a high strictly above the L bars before it and at or above the L bars after it; known L bars later). Alternating list: a more extreme pivot of the same kind replaces the newest.
- **A-B-C:** the three newest pivots, C strictly between A and B (a pullback that holds inside the first leg). Direction = the A→B leg.
- **Extension levels (the study):** C + ratio x (B − A), ratios 0.618, 1.0, 1.272, 1.618, 2.0, 2.618 — FIXED, never searched.
- **Plan:** made at the close of the bar that confirms C. STOP entry at B; SL = C; TP1 = C + 1.0 x leg; TP2 = C + 1.618 x leg. Not recorded when price already traded at or through B between C and the confirming bar ("entry already passed"), nor before the pivot list has settled (the Terminal's `settled` rule).
- **Cancelled before entry:** a close of the study timeframe beyond C. **Horizon:** 60 bars from the confirming bar.
- **Tested family:** pivot strength 5 (start value), 3, 8.

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL|; cost = fee in (10 bps maker for a limit, 10 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `pivot_strength` | why |
|---|---|---|---|
| BTC | M1 | 3 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 21.89 |
| BTC | M5 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 2.05 |
| BTC | M15 | 3 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.74 |
| BTC | H1 | 3 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.36 |
| BTC | H4 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | M1 | 3 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 13.37 |
| ETH | M5 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 2.01 |
| ETH | M15 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.48 |
| ETH | H1 | 3 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.87 |
| ETH | H4 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.35 |
| SOL | M1 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.03 |
| SOL | M5 | 5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.42 |
| SOL | M15 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.28 |
| SOL | H1 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.67 |
| SOL | H4 | 3 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.12 |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 3 (5, 3, 8); combinations (asset x timeframe) tested: 15; variant runs in total: 45. If nothing here had any edge, a 5 % test over 15 combinations would still pass about **0.75** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 5 | 30178 | 161 | 61.6 % | +0.031 [+0.013, +0.049] | -1.266 [-1.402, -1.136] | -2.562 [-2.841, -2.308] | -1.443 | +0.183 [+0.054, +0.303] | +13.69 |
| BTC | M1 | 3 **selected** | 48122 | 503 | 63.6 % | +0.055 [+0.039, +0.073] | -1.597 [-1.767, -1.441] | -3.250 [-3.581, -2.937] | -1.864 | +0.272 [+0.124, +0.420] | +21.89 |
| BTC | M1 | 8 | 19126 | 53 | 59.0 % | +0.031 [+0.014, +0.048] | -0.999 [-1.109, -0.892] | -2.029 [-2.251, -1.815] | -1.137 | +0.145 [+0.041, +0.246] | +10.89 |
| BTC | M5 | 5 | 6291 | 7 | 64.7 % | +0.011 [-0.020, +0.041] | -0.538 [-0.604, -0.476] | -1.086 [-1.213, -0.968] | -0.530 | -0.006 [-0.070, +0.056] | -0.36 |
| BTC | M5 | 3 | 10203 | 22 | 65.4 % | +0.013 [-0.012, +0.037] | -0.680 [-0.763, -0.607] | -1.372 [-1.532, -1.225] | -0.677 | -0.002 [-0.077, +0.060] | -0.17 |
| BTC | M5 | 8 **selected** | 3928 | 4 | 61.2 % | +0.051 [+0.013, +0.090] | -0.380 [-0.433, -0.326] | -0.811 [-0.904, -0.725] | -0.417 | +0.037 [-0.015, +0.089] | +2.05 |
| BTC | M15 | 5 | 2197 | 4 | 64.8 % | -0.012 [-0.060, +0.036] | -0.301 [-0.361, -0.245] | -0.590 [-0.665, -0.516] | -0.295 | -0.006 [-0.059, +0.052] | -0.22 |
| BTC | M15 | 3 **selected** | 3497 | 7 | 66.5 % | +0.026 [-0.020, +0.072] | -0.350 [-0.409, -0.289] | -0.726 [-0.819, -0.638] | -0.367 | +0.016 [-0.038, +0.073] | +0.74 |
| BTC | M15 | 8 | 1391 | 4 | 59.2 % | -0.016 [-0.069, +0.036] | -0.248 [-0.312, -0.187] | -0.479 [-0.555, -0.406] | -0.219 | -0.027 [-0.091, +0.037] | -0.95 |
| BTC | H1 | 5 | 553 | 0 | 58.8 % | -0.035 [-0.151, +0.084] | -0.185 [-0.298, -0.066] | -0.336 [-0.460, -0.211] | -0.117 | -0.070 [-0.185, +0.055] | -1.35 |
| BTC | H1 | 3 **selected** | 942 | 1 | 65.2 % | +0.033 [-0.059, +0.127] | -0.155 [-0.250, -0.057] | -0.342 [-0.440, -0.241] | -0.169 | +0.015 [-0.075, +0.112] | +0.36 |
| BTC | H1 | 8 | 321 | 0 | 58.6 % | +0.039 [-0.099, +0.177] | -0.071 [-0.209, +0.062] | -0.181 [-0.320, -0.043] | -0.076 | +0.004 [-0.138, +0.153] | +0.07 |
| BTC | H4 | 5 **selected** | 120 | 0 | 54.2 % | -0.216 [-0.395, -0.030] | -0.288 [-0.470, -0.104] | -0.360 [-0.542, -0.167] | -0.055 | -0.233 [-0.415, -0.039] | -2.42 |
| BTC | H4 | 3 | 188 | 0 | 62.2 % | -0.119 [-0.270, +0.053] | -0.205 [-0.377, -0.041] | -0.290 [-0.448, -0.123] | -0.046 | -0.158 [-0.330, +0.010] | -1.76 |
| BTC | H4 | 8 | 65 | 0 | 55.4 % | +0.041 [-0.198, +0.298] | -0.009 [-0.262, +0.247] | -0.060 [-0.313, +0.193] | +0.064 | -0.073 [-0.322, +0.190] | -0.54 |
| ETH | M1 | 5 | 29314 | 127 | 62.2 % | +0.060 [+0.044, +0.077] | -0.980 [-1.089, -0.875] | -2.019 [-2.247, -1.818] | -1.078 | +0.099 [+0.003, +0.188] | +9.85 |
| ETH | M1 | 3 **selected** | 46857 | 467 | 64.2 % | +0.073 [+0.059, +0.088] | -1.279 [-1.429, -1.140] | -2.631 [-2.939, -2.343] | -1.411 | +0.133 [+0.008, +0.266] | +13.37 |
| ETH | M1 | 8 | 18436 | 38 | 59.9 % | +0.067 [+0.051, +0.082] | -0.748 [-0.838, -0.663] | -1.563 [-1.743, -1.398] | -0.837 | +0.093 [+0.018, +0.172] | +8.77 |
| ETH | M5 | 5 | 6078 | 9 | 64.0 % | +0.041 [+0.009, +0.073] | -0.387 [-0.443, -0.335] | -0.814 [-0.910, -0.723] | -0.402 | +0.015 [-0.038, +0.061] | +0.94 |
| ETH | M5 | 3 | 9916 | 14 | 65.9 % | +0.045 [+0.023, +0.070] | -0.498 [-0.558, -0.446] | -1.042 [-1.156, -0.936] | -0.524 | +0.025 [-0.025, +0.069] | +1.84 |
| ETH | M5 | 8 **selected** | 3892 | 4 | 61.8 % | +0.070 [+0.036, +0.106] | -0.271 [-0.325, -0.223] | -0.612 [-0.702, -0.540] | -0.308 | +0.037 [-0.012, +0.085] | +2.01 |
| ETH | M15 | 5 | 2158 | 8 | 65.6 % | +0.046 [-0.003, +0.098] | -0.184 [-0.240, -0.128] | -0.414 [-0.486, -0.348] | -0.200 | +0.015 [-0.040, +0.067] | +0.59 |
| ETH | M15 | 3 | 3363 | 7 | 67.0 % | +0.053 [+0.008, +0.098] | -0.238 [-0.291, -0.189] | -0.528 [-0.602, -0.462] | -0.260 | +0.022 [-0.034, +0.074] | +1.00 |
| ETH | M15 | 8 **selected** | 1383 | 6 | 63.4 % | +0.076 [+0.015, +0.134] | -0.107 [-0.174, -0.040] | -0.291 [-0.361, -0.221] | -0.151 | +0.044 [-0.015, +0.103] | +1.48 |
| ETH | H1 | 5 | 529 | 0 | 65.8 % | +0.097 [-0.019, +0.208] | -0.015 [-0.140, +0.096] | -0.128 [-0.252, -0.014] | -0.053 | +0.038 [-0.082, +0.157] | +0.68 |
| ETH | H1 | 3 **selected** | 896 | 0 | 67.4 % | +0.101 [+0.010, +0.191] | -0.041 [-0.137, +0.051] | -0.183 [-0.285, -0.086] | -0.124 | +0.082 [-0.011, +0.180] | +1.87 |
| ETH | H1 | 8 | 302 | 0 | 62.6 % | +0.096 [-0.038, +0.237] | +0.013 [-0.121, +0.149] | -0.071 [-0.206, +0.068] | -0.046 | +0.057 [-0.086, +0.194] | +0.86 |
| ETH | H4 | 5 | 112 | 0 | 67.9 % | -0.016 [-0.235, +0.224] | -0.071 [-0.285, +0.147] | -0.127 [-0.337, +0.101] | -0.041 | -0.030 [-0.258, +0.187] | -0.27 |
| ETH | H4 | 3 | 173 | 0 | 68.8 % | +0.036 [-0.159, +0.241] | -0.032 [-0.208, +0.174] | -0.100 [-0.283, +0.102] | -0.056 | +0.024 [-0.162, +0.220] | +0.26 |
| ETH | H4 | 8 **selected** | 52 | 0 | 71.2 % | +0.101 [-0.183, +0.392] | +0.062 [-0.217, +0.356] | +0.023 [-0.248, +0.324] | +0.008 | +0.054 [-0.233, +0.339] | +0.35 |
| SOL | M1 | 5 | 28379 | 197 | 60.0 % | +0.033 [+0.014, +0.052] | -0.511 [-0.555, -0.468] | -1.055 [-1.129, -0.986] | -0.504 | -0.007 [-0.041, +0.027] | -1.00 |
| SOL | M1 | 3 | 45081 | 793 | 62.0 % | +0.027 [+0.010, +0.044] | -0.645 [-0.693, -0.597] | -1.318 [-1.403, -1.238] | -0.640 | -0.005 [-0.044, +0.032] | -0.73 |
| SOL | M1 | 8 **selected** | 18039 | 62 | 57.4 % | +0.050 [+0.029, +0.070] | -0.393 [-0.431, -0.353] | -0.835 [-0.899, -0.771] | -0.401 | +0.009 [-0.025, +0.039] | +1.03 |
| SOL | M5 | 5 **selected** | 6061 | 2 | 63.8 % | +0.069 [+0.040, +0.100] | -0.172 [-0.210, -0.133] | -0.413 [-0.464, -0.363] | -0.193 | +0.022 [-0.013, +0.055] | +1.42 |
| SOL | M5 | 3 | 9720 | 15 | 65.1 % | +0.060 [+0.032, +0.090] | -0.239 [-0.279, -0.198] | -0.538 [-0.594, -0.482] | -0.250 | +0.011 [-0.025, +0.046] | +0.86 |
| SOL | M5 | 8 | 3855 | 1 | 60.3 % | +0.059 [+0.026, +0.094] | -0.140 [-0.181, -0.099] | -0.339 [-0.387, -0.293] | -0.153 | +0.013 [-0.027, +0.053] | +0.76 |
| SOL | M15 | 5 | 2062 | 0 | 61.7 % | +0.038 [-0.010, +0.085] | -0.098 [-0.147, -0.048] | -0.235 [-0.287, -0.184] | -0.109 | +0.009 [-0.047, +0.066] | +0.32 |
| SOL | M15 | 3 | 3313 | 0 | 65.4 % | +0.043 [-0.001, +0.088] | -0.129 [-0.177, -0.078] | -0.301 [-0.356, -0.244] | -0.144 | +0.015 [-0.035, +0.064] | +0.68 |
| SOL | M15 | 8 **selected** | 1297 | 1 | 61.3 % | +0.077 [+0.016, +0.135] | -0.030 [-0.086, +0.029] | -0.137 [-0.195, -0.079] | -0.068 | +0.038 [-0.016, +0.094] | +1.28 |
| SOL | H1 | 5 | 513 | 0 | 64.5 % | +0.009 [-0.102, +0.114] | -0.056 [-0.163, +0.045] | -0.121 [-0.231, -0.016] | -0.056 | -0.000 [-0.105, +0.108] | -0.01 |
| SOL | H1 | 3 | 846 | 0 | 65.6 % | +0.040 [-0.045, +0.125] | -0.041 [-0.129, +0.045] | -0.123 [-0.211, -0.035] | -0.049 | +0.007 [-0.085, +0.098] | +0.17 |
| SOL | H1 | 8 **selected** | 308 | 0 | 61.0 % | +0.040 [-0.091, +0.177] | -0.012 [-0.146, +0.116] | -0.063 [-0.196, +0.071] | -0.056 | +0.041 [-0.093, +0.180] | +0.67 |
| SOL | H4 | 5 | 99 | 0 | 62.6 % | +0.091 [-0.157, +0.368] | +0.058 [-0.199, +0.341] | +0.024 [-0.241, +0.286] | +0.069 | -0.011 [-0.281, +0.273] | -0.08 |
| SOL | H4 | 3 **selected** | 171 | 0 | 60.8 % | +0.100 [-0.097, +0.308] | +0.057 [-0.142, +0.268] | +0.013 [-0.181, +0.215] | +0.044 | +0.013 [-0.177, +0.218] | +0.12 |
| SOL | H4 | 8 | 59 | 0 | 55.9 % | +0.160 [-0.160, +0.527] | +0.136 [-0.170, +0.470] | +0.112 [-0.196, +0.452] | +0.118 | +0.018 [-0.288, +0.342] | +0.11 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 3 | 30074 | 321 | 63.9 % | +0.129 [+0.111, +0.147] | -2.264 [-2.497, -2.061] | -4.658 [-5.117, -4.257] | -2.606 | +0.343 [+0.100, +0.672] | +2.76 |
| BTC | M5 | 8 | 2568 | 2 | 59.7 % | +0.039 [-0.001, +0.077] | -0.502 [-0.557, -0.450] | -1.043 [-1.126, -0.965] | -0.503 | +0.001 [-0.051, +0.052] | +0.04 |
| BTC | M15 | 3 | 2256 | 1 | 64.2 % | +0.026 [-0.030, +0.081] | -0.448 [-0.515, -0.385] | -0.922 [-1.004, -0.841] | -0.463 | +0.015 [-0.046, +0.080] | +0.57 |
| BTC | H1 | 3 | 565 | 1 | 65.0 % | +0.094 [-0.004, +0.190] | -0.128 [-0.220, -0.036] | -0.349 [-0.444, -0.254] | -0.166 | +0.039 [-0.054, +0.136] | +0.73 |
| BTC | H4 | 5 | 92 | 0 | 64.1 % | +0.033 [-0.204, +0.293] | -0.040 [-0.273, +0.215] | -0.113 [-0.359, +0.129] | -0.073 | +0.032 [-0.222, +0.301] | +0.26 |
| ETH | M1 | 3 | 30715 | 195 | 65.0 % | +0.105 [+0.088, +0.121] | -1.448 [-1.582, -1.325] | -3.001 [-3.290, -2.748] | -1.506 | +0.058 [-0.032, +0.154] | +5.46 |
| ETH | M5 | 8 | 2648 | 2 | 61.1 % | +0.095 [+0.053, +0.140] | -0.298 [-0.357, -0.241] | -0.691 [-0.772, -0.612] | -0.341 | +0.043 [-0.013, +0.096] | +1.95 |
| ETH | M15 | 8 | 896 | 1 | 59.7 % | +0.074 [+0.002, +0.150] | -0.140 [-0.215, -0.056] | -0.354 [-0.439, -0.270] | -0.166 | +0.024 [-0.050, +0.103] | +0.64 |
| ETH | H1 | 3 | 538 | 0 | 64.9 % | +0.019 [-0.098, +0.138] | -0.145 [-0.268, -0.021] | -0.310 [-0.431, -0.181] | -0.126 | -0.020 [-0.137, +0.102] | -0.35 |
| ETH | H4 | 8 | 43 | 0 | 62.8 % | +0.112 [-0.226, +0.529] | +0.072 [-0.271, +0.520] | +0.032 [-0.316, +0.458] | +0.099 | -0.027 [-0.401, +0.407] | -0.13 |
| SOL | M1 | 8 | 12035 | 20 | 59.4 % | +0.048 [+0.027, +0.070] | -0.526 [-0.565, -0.487] | -1.101 [-1.162, -1.036] | -0.537 | +0.011 [-0.020, +0.043] | +1.13 |
| SOL | M5 | 5 | 4116 | 0 | 63.9 % | +0.047 [+0.010, +0.084] | -0.264 [-0.307, -0.224] | -0.575 [-0.627, -0.527] | -0.295 | +0.031 [-0.009, +0.071] | +1.70 |
| SOL | M15 | 8 | 815 | 0 | 55.2 % | -0.004 [-0.075, +0.067] | -0.145 [-0.217, -0.078] | -0.287 [-0.361, -0.216] | -0.122 | -0.023 [-0.099, +0.054] | -0.62 |
| SOL | H1 | 8 | 196 | 0 | 60.7 % | +0.099 [-0.046, +0.247] | +0.033 [-0.103, +0.177] | -0.032 [-0.177, +0.118] | +0.021 | +0.013 [-0.146, +0.171] | +0.15 |
| SOL | H4 | 3 | 139 | 0 | 65.5 % | +0.113 [-0.126, +0.361] | +0.066 [-0.172, +0.311] | +0.020 [-0.209, +0.264] | +0.045 | +0.022 [-0.194, +0.273] | +0.21 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 102739 | 648 | 53457 | 503 | 23468 | 17490 | 7164 | 5 | 4 | 1.150 | 2.56 |
| BTC | M1 | VALIDATE | 64947 | 290 | 34258 | 321 | 14482 | 11177 | 4415 | 0 | 4 | 1.712 | 2.98 |
| BTC | M5 | TRAIN | 9077 | 460 | 4670 | 4 | 1360 | 1160 | 1408 | 13 | 2 | 0.324 | 3.98 |
| BTC | M5 | VALIDATE | 5929 | 290 | 3066 | 2 | 876 | 698 | 994 | 0 | 3 | 0.444 | 4.33 |
| BTC | M15 | TRAIN | 7353 | 93 | 3736 | 7 | 1714 | 1288 | 495 | 18 | 2 | 0.288 | 2.33 |
| BTC | M15 | VALIDATE | 4761 | 61 | 2439 | 1 | 1094 | 809 | 353 | 0 | 4 | 0.386 | 2.40 |
| BTC | H1 | TRAIN | 1876 | 17 | 902 | 1 | 491 | 347 | 104 | 8 | 6 | 0.147 | 2.22 |
| BTC | H1 | VALIDATE | 1227 | 9 | 651 | 1 | 265 | 213 | 87 | 0 | 1 | 0.191 | 2.27 |
| BTC | H4 | TRAIN | 241 | 6 | 109 | 0 | 68 | 30 | 22 | 2 | 4 | 0.059 | 2.83 |
| BTC | H4 | VALIDATE | 192 | 2 | 96 | 0 | 41 | 31 | 20 | 0 | 2 | 0.062 | 2.98 |
| ETH | M1 | TRAIN | 100089 | 583 | 52165 | 467 | 22725 | 17222 | 6910 | 11 | 6 | 0.911 | 2.62 |
| ETH | M1 | VALIDATE | 65238 | 341 | 33983 | 195 | 14766 | 11495 | 4454 | 0 | 4 | 1.220 | 2.77 |
| ETH | M5 | TRAIN | 8902 | 417 | 4573 | 4 | 1347 | 1156 | 1389 | 12 | 4 | 0.258 | 4.02 |
| ETH | M5 | VALIDATE | 6035 | 276 | 3108 | 2 | 912 | 789 | 947 | 0 | 1 | 0.330 | 4.12 |
| ETH | M15 | TRAIN | 3065 | 150 | 1519 | 6 | 492 | 407 | 484 | 7 | 0 | 0.142 | 3.92 |
| ETH | M15 | VALIDATE | 1952 | 92 | 959 | 1 | 310 | 257 | 329 | 0 | 4 | 0.179 | 4.00 |
| ETH | H1 | TRAIN | 1845 | 15 | 923 | 0 | 446 | 360 | 90 | 6 | 5 | 0.109 | 2.26 |
| ETH | H1 | VALIDATE | 1152 | 9 | 602 | 0 | 273 | 193 | 72 | 0 | 3 | 0.139 | 2.36 |
| ETH | H4 | TRAIN | 135 | 9 | 70 | 0 | 20 | 16 | 16 | 3 | 1 | 0.037 | 3.92 |
| ETH | H4 | VALIDATE | 121 | 7 | 68 | 0 | 14 | 13 | 16 | 0 | 3 | 0.040 | 4.12 |
| SOL | M1 | TRAIN | 40372 | 1616 | 20642 | 62 | 6323 | 4575 | 7141 | 10 | 3 | 0.376 | 4.07 |
| SOL | M1 | VALIDATE | 26650 | 882 | 13711 | 20 | 4168 | 3135 | 4732 | 0 | 2 | 0.516 | 4.29 |
| SOL | M5 | TRAIN | 12940 | 253 | 6608 | 2 | 2515 | 1973 | 1573 | 11 | 5 | 0.205 | 3.06 |
| SOL | M5 | VALIDATE | 8599 | 137 | 4345 | 0 | 1739 | 1289 | 1088 | 0 | 1 | 0.278 | 3.12 |
| SOL | M15 | TRAIN | 2879 | 119 | 1454 | 1 | 444 | 373 | 480 | 7 | 1 | 0.092 | 3.88 |
| SOL | M15 | VALIDATE | 1787 | 65 | 906 | 0 | 300 | 206 | 309 | 0 | 1 | 0.126 | 3.86 |
| SOL | H1 | TRAIN | 713 | 36 | 360 | 0 | 110 | 81 | 117 | 8 | 1 | 0.043 | 3.92 |
| SOL | H1 | VALIDATE | 445 | 25 | 222 | 0 | 66 | 57 | 73 | 0 | 2 | 0.058 | 3.79 |
| SOL | H4 | TRAIN | 344 | 2 | 161 | 0 | 87 | 65 | 19 | 5 | 5 | 0.038 | 2.18 |
| SOL | H4 | VALIDATE | 287 | 3 | 141 | 0 | 68 | 58 | 13 | 0 | 4 | 0.044 | 2.43 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 48122 | 503 | 65 | +0.055 | +0.054 | +0.045 | -1.597 | -1.601 | -1.957 |
| BTC | M1 | VALIDATE | 30074 | 321 | 24 | +0.129 | +0.128 | +0.117 | -2.264 | -2.267 | -3.615 |
| BTC | M5 | TRAIN | 3928 | 4 | 0 | +0.051 | +0.051 | +0.050 | -0.380 | -0.380 | -0.381 |
| BTC | M5 | VALIDATE | 2568 | 2 | 0 | +0.039 | +0.039 | +0.038 | -0.502 | -0.502 | -0.503 |
| BTC | M15 | TRAIN | 3497 | 7 | 0 | +0.026 | +0.026 | +0.024 | -0.350 | -0.350 | -0.353 |
| BTC | M15 | VALIDATE | 2256 | 1 | 0 | +0.026 | +0.026 | +0.026 | -0.448 | -0.448 | -0.448 |
| BTC | H1 | TRAIN | 942 | 1 | 0 | +0.033 | +0.033 | +0.032 | -0.155 | -0.155 | -0.156 |
| BTC | H1 | VALIDATE | 565 | 1 | 0 | +0.094 | +0.094 | +0.092 | -0.128 | -0.128 | -0.130 |
| BTC | H4 | TRAIN | 120 | 0 | 0 | -0.216 | -0.216 | -0.216 | -0.288 | -0.288 | -0.288 |
| BTC | H4 | VALIDATE | 92 | 0 | 0 | +0.033 | +0.033 | +0.033 | -0.040 | -0.040 | -0.040 |
| ETH | M1 | TRAIN | 46857 | 467 | 59 | +0.073 | +0.072 | +0.063 | -1.279 | -1.282 | -1.353 |
| ETH | M1 | VALIDATE | 30715 | 195 | 20 | +0.105 | +0.104 | +0.098 | -1.448 | -1.449 | -1.489 |
| ETH | M5 | TRAIN | 3892 | 4 | 1 | +0.070 | +0.070 | +0.069 | -0.271 | -0.271 | -0.272 |
| ETH | M5 | VALIDATE | 2648 | 2 | 1 | +0.095 | +0.094 | +0.094 | -0.298 | -0.299 | -0.299 |
| ETH | M15 | TRAIN | 1383 | 6 | 1 | +0.076 | +0.075 | +0.071 | -0.107 | -0.108 | -0.112 |
| ETH | M15 | VALIDATE | 896 | 1 | 0 | +0.074 | +0.074 | +0.073 | -0.140 | -0.140 | -0.141 |
| ETH | H1 | TRAIN | 896 | 0 | 0 | +0.101 | +0.101 | +0.101 | -0.041 | -0.041 | -0.041 |
| ETH | H1 | VALIDATE | 538 | 0 | 0 | +0.019 | +0.019 | +0.019 | -0.145 | -0.145 | -0.145 |
| ETH | H4 | TRAIN | 52 | 0 | 0 | +0.101 | +0.101 | +0.101 | +0.062 | +0.062 | +0.062 |
| ETH | H4 | VALIDATE | 43 | 0 | 0 | +0.112 | +0.112 | +0.112 | +0.072 | +0.072 | +0.072 |
| SOL | M1 | TRAIN | 18039 | 62 | 3 | +0.050 | +0.050 | +0.046 | -0.393 | -0.393 | -0.398 |
| SOL | M1 | VALIDATE | 12035 | 20 | 1 | +0.048 | +0.048 | +0.047 | -0.526 | -0.526 | -0.528 |
| SOL | M5 | TRAIN | 6061 | 2 | 1 | +0.069 | +0.069 | +0.069 | -0.172 | -0.172 | -0.172 |
| SOL | M5 | VALIDATE | 4116 | 0 | 0 | +0.047 | +0.047 | +0.047 | -0.264 | -0.264 | -0.264 |
| SOL | M15 | TRAIN | 1297 | 1 | 0 | +0.077 | +0.077 | +0.077 | -0.030 | -0.030 | -0.031 |
| SOL | M15 | VALIDATE | 815 | 0 | 0 | -0.004 | -0.004 | -0.004 | -0.145 | -0.145 | -0.145 |
| SOL | H1 | TRAIN | 308 | 0 | 0 | +0.040 | +0.040 | +0.040 | -0.012 | -0.012 | -0.012 |
| SOL | H1 | VALIDATE | 196 | 0 | 0 | +0.099 | +0.099 | +0.099 | +0.033 | +0.033 | +0.033 |
| SOL | H4 | TRAIN | 171 | 0 | 0 | +0.100 | +0.100 | +0.100 | +0.057 | +0.057 | +0.057 |
| SOL | H4 | VALIDATE | 139 | 0 | 0 | +0.113 | +0.113 | +0.113 | +0.066 | +0.066 | +0.066 |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | +0.055 | +0.052 | +0.003 [-0.013, +0.020] | +1.653 | +1.916 |
| BTC | M1 | VALIDATE | +0.129 | +0.146 | -0.017 [-0.037, +0.004] | +2.393 | +2.752 |
| BTC | M5 | TRAIN | +0.051 | -0.004 | +0.055 [+0.016, +0.093] | +0.431 | +0.413 |
| BTC | M5 | VALIDATE | +0.039 | +0.024 | +0.015 [-0.029, +0.061] | +0.541 | +0.527 |
| BTC | M15 | TRAIN | +0.026 | +0.005 | +0.020 [-0.025, +0.068] | +0.376 | +0.372 |
| BTC | M15 | VALIDATE | +0.026 | +0.006 | +0.020 [-0.040, +0.079] | +0.474 | +0.469 |
| BTC | H1 | TRAIN | +0.033 | +0.008 | +0.025 [-0.073, +0.120] | +0.187 | +0.177 |
| BTC | H1 | VALIDATE | +0.094 | +0.053 | +0.041 [-0.050, +0.137] | +0.222 | +0.219 |
| BTC | H4 | TRAIN | -0.216 | +0.012 | -0.228 [-0.409, -0.031] | +0.072 | +0.067 |
| BTC | H4 | VALIDATE | +0.033 | -0.005 | +0.037 [-0.221, +0.308] | +0.073 | +0.068 |
| ETH | M1 | TRAIN | +0.073 | +0.076 | -0.003 [-0.019, +0.012] | +1.352 | +1.487 |
| ETH | M1 | VALIDATE | +0.105 | +0.098 | +0.007 [-0.008, +0.022] | +1.553 | +1.604 |
| ETH | M5 | TRAIN | +0.070 | +0.018 | +0.052 [+0.015, +0.091] | +0.341 | +0.326 |
| ETH | M5 | VALIDATE | +0.095 | +0.029 | +0.066 [+0.022, +0.111] | +0.393 | +0.369 |
| ETH | M15 | TRAIN | +0.076 | +0.023 | +0.053 [-0.006, +0.111] | +0.183 | +0.175 |
| ETH | M15 | VALIDATE | +0.074 | +0.035 | +0.037 [-0.035, +0.113] | +0.214 | +0.201 |
| ETH | H1 | TRAIN | +0.101 | +0.012 | +0.088 [-0.005, +0.182] | +0.142 | +0.136 |
| ETH | H1 | VALIDATE | +0.019 | +0.032 | -0.013 [-0.125, +0.100] | +0.164 | +0.158 |
| ETH | H4 | TRAIN | +0.101 | +0.046 | +0.056 [-0.243, +0.333] | +0.039 | +0.038 |
| ETH | H4 | VALIDATE | +0.112 | +0.138 | -0.026 [-0.395, +0.426] | +0.040 | +0.039 |
| SOL | M1 | TRAIN | +0.050 | +0.034 | +0.016 [-0.004, +0.037] | +0.443 | +0.435 |
| SOL | M1 | VALIDATE | +0.048 | +0.026 | +0.024 [+0.001, +0.046] | +0.575 | +0.563 |
| SOL | M5 | TRAIN | +0.069 | +0.041 | +0.029 [-0.004, +0.060] | +0.241 | +0.234 |
| SOL | M5 | VALIDATE | +0.047 | +0.008 | +0.040 [+0.001, +0.079] | +0.311 | +0.303 |
| SOL | M15 | TRAIN | +0.077 | +0.034 | +0.043 [-0.015, +0.102] | +0.107 | +0.102 |
| SOL | M15 | VALIDATE | -0.004 | +0.012 | -0.015 [-0.091, +0.061] | +0.141 | +0.134 |
| SOL | H1 | TRAIN | +0.040 | -0.008 | +0.044 [-0.082, +0.172] | +0.052 | +0.049 |
| SOL | H1 | VALIDATE | +0.099 | +0.083 | +0.015 [-0.137, +0.168] | +0.065 | +0.062 |
| SOL | H4 | TRAIN | +0.100 | +0.086 | +0.015 [-0.190, +0.225] | +0.044 | +0.042 |
| SOL | H4 | VALIDATE | +0.113 | +0.090 | +0.023 [-0.203, +0.270] | +0.046 | +0.046 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ |
|---|---|---|---|---|---|
| BTC | M1 | 30000 | 5000 | 2700 | 0 |
| BTC | M5 | 30000 | 5000 | 1205 | 0 |
| BTC | M15 | 25975 | 5000 | 2566 | 0 |
| BTC | H1 | 6493 | 5000 | 651 | 0 |
| BTC | H4 | 1623 | 1623 | 89 | 0 |
| ETH | M1 | 30000 | 5000 | 2651 | 0 |
| ETH | M5 | 30000 | 5000 | 1214 | 0 |
| ETH | M15 | 25975 | 5000 | 1043 | 0 |
| ETH | H1 | 6493 | 5000 | 622 | 0 |
| ETH | H4 | 1623 | 1623 | 67 | 0 |
| SOL | M1 | 30000 | 5000 | 1177 | 0 |
| SOL | M5 | 30000 | 5000 | 1800 | 0 |
| SOL | M15 | 24159 | 5000 | 962 | 0 |
| SOL | H1 | 6039 | 5000 | 229 | 0 |
| SOL | H4 | 1509 | 1510 | 139 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | M1 | DOWN/HIGH/WEEKDAY | 1428 | +0.092 | -1.197 | [-1.341, -1.047] | +0.041 | n >= 100 |
| BTC | M1 | DOWN/HIGH/WEEKEND | 740 | +0.172 | -2.248 | [-2.887, -1.690] | +0.481 | n >= 100 |
| BTC | M1 | DOWN/LOW/WEEKDAY | 510 | +0.195 | -2.802 | [-3.762, -1.445] | +0.290 | n >= 100 |
| BTC | M1 | DOWN/LOW/WEEKEND | 176 | +0.260 | -5.429 | [-6.751, -2.163] | +2.300 | n >= 100 |
| BTC | M1 | FLAT/HIGH/WEEKDAY | 6537 | +0.128 | -1.411 | [-1.533, -1.293] | +0.069 | n >= 100 |
| BTC | M1 | FLAT/HIGH/WEEKEND | 2426 | +0.141 | -2.613 | [-2.940, -2.297] | +0.212 | n >= 100 |
| BTC | M1 | FLAT/LOW/WEEKDAY | 5710 | +0.115 | -2.251 | [-2.440, -2.058] | +0.110 | n >= 100 |
| BTC | M1 | FLAT/LOW/WEEKEND | 2329 | +0.143 | -5.688 | [-7.865, -4.153] | +2.949 | n >= 100 |
| BTC | M1 | UP/HIGH/WEEKDAY | 3151 | +0.100 | -1.364 | [-1.530, -1.195] | +0.058 | n >= 100 |
| BTC | M1 | UP/HIGH/WEEKEND | 1347 | +0.271 | -2.669 | [-3.404, -2.092] | +0.297 | n >= 100 |
| BTC | M1 | UP/LOW/WEEKDAY | 4206 | +0.085 | -1.822 | [-1.973, -1.670] | +0.030 | n >= 100 |
| BTC | M1 | UP/LOW/WEEKEND | 1514 | +0.178 | -3.383 | [-3.757, -3.050] | +0.150 | n >= 100 |
| BTC | M5 | DOWN/HIGH/WEEKDAY | 129 | +0.088 | -0.233 | [-0.369, -0.107] | +0.050 | n >= 100 |
| BTC | M5 | DOWN/HIGH/WEEKEND | 72 | -0.162 | -0.760 | [-0.988, -0.483] | -0.187 | THIN (under 100) |
| BTC | M5 | DOWN/LOW/WEEKDAY | 50 | +0.165 | -0.402 | [-0.834, -0.004] | +0.170 | THIN (under 100) |
| BTC | M5 | DOWN/LOW/WEEKEND | 20 | -0.065 | -1.145 | [-1.447, -0.858] | +0.064 | THIN (under 100) |
| BTC | M5 | FLAT/HIGH/WEEKDAY | 549 | +0.024 | -0.360 | [-0.459, -0.262] | -0.007 | n >= 100 |
| BTC | M5 | FLAT/HIGH/WEEKEND | 212 | +0.017 | -0.651 | [-0.842, -0.467] | -0.006 | n >= 100 |
| BTC | M5 | FLAT/LOW/WEEKDAY | 452 | +0.063 | -0.473 | [-0.572, -0.368] | +0.011 | n >= 100 |
| BTC | M5 | FLAT/LOW/WEEKEND | 209 | +0.027 | -1.006 | [-1.224, -0.805] | +0.046 | n >= 100 |
| BTC | M5 | UP/HIGH/WEEKDAY | 254 | +0.022 | -0.340 | [-0.473, -0.219] | +0.009 | n >= 100 |
| BTC | M5 | UP/HIGH/WEEKEND | 132 | +0.229 | -0.428 | [-0.639, -0.246] | +0.176 | n >= 100 |
| BTC | M5 | UP/LOW/WEEKDAY | 364 | +0.013 | -0.433 | [-0.538, -0.310] | -0.054 | n >= 100 |
| BTC | M5 | UP/LOW/WEEKEND | 125 | +0.007 | -0.810 | [-1.058, -0.573] | -0.126 | n >= 100 |
| BTC | M15 | DOWN/HIGH/WEEKDAY | 111 | +0.337 | +0.059 | [-0.057, +0.167] | +0.301 | n >= 100 |
| BTC | M15 | DOWN/HIGH/WEEKEND | 61 | -0.149 | -0.712 | [-1.030, -0.417] | -0.174 | THIN (under 100) |
| BTC | M15 | DOWN/LOW/WEEKDAY | 40 | +0.385 | -0.139 | [-0.633, +0.189] | +0.185 | THIN (under 100) |
| BTC | M15 | DOWN/LOW/WEEKEND | 22 | +0.034 | -1.234 | [-1.297, -1.132] | +0.022 | THIN (under 100) |
| BTC | M15 | FLAT/HIGH/WEEKDAY | 475 | -0.089 | -0.428 | [-0.540, -0.317] | -0.065 | n >= 100 |
| BTC | M15 | FLAT/HIGH/WEEKEND | 188 | +0.043 | -0.527 | [-0.787, -0.230] | +0.010 | n >= 100 |
| BTC | M15 | FLAT/LOW/WEEKDAY | 413 | +0.076 | -0.395 | [-0.542, -0.242] | -0.006 | n >= 100 |
| BTC | M15 | FLAT/LOW/WEEKEND | 175 | +0.043 | -0.833 | [-1.033, -0.634] | +0.131 | n >= 100 |
| BTC | M15 | UP/HIGH/WEEKDAY | 235 | -0.041 | -0.354 | [-0.508, -0.193] | -0.019 | n >= 100 |
| BTC | M15 | UP/HIGH/WEEKEND | 119 | +0.111 | -0.469 | [-0.772, -0.155] | +0.023 | n >= 100 |
| BTC | M15 | UP/LOW/WEEKDAY | 303 | +0.036 | -0.346 | [-0.475, -0.210] | +0.064 | n >= 100 |
| BTC | M15 | UP/LOW/WEEKEND | 114 | -0.043 | -0.748 | [-1.042, -0.457] | -0.049 | n >= 100 |
| BTC | H1 | DOWN/HIGH/WEEKDAY | 22 | -0.286 | -0.407 | [-0.855, -0.032] | -0.150 | THIN (under 100) |
| BTC | H1 | DOWN/HIGH/WEEKEND | 15 | +0.629 | +0.385 | — | +0.193 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKDAY | 12 | +0.596 | +0.373 | — | +0.438 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKEND | 4 | -0.446 | -0.995 | — | -0.467 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 104 | -0.147 | -0.310 | [-0.474, -0.114] | -0.141 | n >= 100 |
| BTC | H1 | FLAT/HIGH/WEEKEND | 56 | +0.026 | -0.220 | [-0.559, +0.148] | -0.003 | THIN (under 100) |
| BTC | H1 | FLAT/LOW/WEEKDAY | 103 | +0.260 | +0.038 | [-0.191, +0.300] | +0.074 | n >= 100 |
| BTC | H1 | FLAT/LOW/WEEKEND | 48 | +0.321 | -0.061 | [-0.486, +0.418] | +0.142 | THIN (under 100) |
| BTC | H1 | UP/HIGH/WEEKDAY | 61 | +0.121 | -0.032 | [-0.308, +0.274] | +0.183 | THIN (under 100) |
| BTC | H1 | UP/HIGH/WEEKEND | 31 | +0.128 | -0.143 | [-0.571, +0.295] | +0.012 | THIN (under 100) |
| BTC | H1 | UP/LOW/WEEKDAY | 78 | -0.018 | -0.202 | [-0.517, +0.122] | -0.036 | THIN (under 100) |
| BTC | H1 | UP/LOW/WEEKEND | 31 | +0.195 | -0.123 | [-0.585, +0.376] | +0.338 | THIN (under 100) |
| BTC | H4 | DOWN/HIGH/WEEKDAY | 3 | +0.917 | +0.870 | — | +1.003 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKEND | 2 | -1.000 | -1.070 | — | -0.651 | CANNOT SEPARATE |
| BTC | H4 | DOWN/LOW/WEEKDAY | 1 | -1.000 | -1.123 | — | -0.647 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKDAY | 26 | +0.522 | +0.465 | [-0.007, +0.980] | +0.616 | THIN (under 100) |
| BTC | H4 | FLAT/HIGH/WEEKEND | 8 | -0.696 | -0.762 | — | -0.356 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKDAY | 10 | +0.413 | +0.337 | — | +0.081 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKEND | 9 | +0.431 | +0.278 | — | +0.048 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKDAY | 12 | -0.652 | -0.703 | — | -0.586 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKEND | 6 | -0.497 | -0.553 | — | +0.038 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKDAY | 13 | +0.003 | -0.072 | — | -0.259 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKEND | 2 | -1.000 | -1.128 | — | -1.174 | CANNOT SEPARATE |
| ETH | M1 | DOWN/HIGH/WEEKDAY | 4985 | +0.059 | -1.001 | [-1.115, -0.899] | +0.012 | n >= 100 |
| ETH | M1 | DOWN/HIGH/WEEKEND | 1917 | +0.113 | -1.460 | [-1.669, -1.242] | +0.054 | n >= 100 |
| ETH | M1 | DOWN/LOW/WEEKDAY | 554 | +0.157 | -2.773 | [-3.490, -1.796] | +0.140 | n >= 100 |
| ETH | M1 | DOWN/LOW/WEEKEND | 165 | +0.317 | -6.228 | [-7.827, -4.927] | +0.194 | n >= 100 |
| ETH | M1 | FLAT/HIGH/WEEKDAY | 5077 | +0.126 | -1.182 | [-1.277, -1.084] | +0.029 | n >= 100 |
| ETH | M1 | FLAT/HIGH/WEEKEND | 1939 | +0.132 | -1.863 | [-2.162, -1.570] | +0.101 | n >= 100 |
| ETH | M1 | FLAT/LOW/WEEKDAY | 3495 | +0.125 | -1.736 | [-1.998, -1.458] | +0.092 | n >= 100 |
| ETH | M1 | FLAT/LOW/WEEKEND | 1304 | +0.146 | -3.216 | [-4.131, -2.494] | +0.306 | n >= 100 |
| ETH | M1 | UP/HIGH/WEEKDAY | 4953 | +0.088 | -1.124 | [-1.281, -0.982] | +0.032 | n >= 100 |
| ETH | M1 | UP/HIGH/WEEKEND | 2222 | +0.120 | -1.729 | [-2.023, -1.466] | +0.099 | n >= 100 |
| ETH | M1 | UP/LOW/WEEKDAY | 2948 | +0.056 | -1.069 | [-1.199, -0.942] | -0.006 | n >= 100 |
| ETH | M1 | UP/LOW/WEEKEND | 1156 | +0.164 | -1.460 | [-1.781, -1.190] | +0.069 | n >= 100 |
| ETH | M5 | DOWN/HIGH/WEEKDAY | 425 | +0.052 | -0.224 | [-0.324, -0.128] | +0.032 | n >= 100 |
| ETH | M5 | DOWN/HIGH/WEEKEND | 172 | +0.136 | -0.272 | [-0.496, -0.036] | +0.031 | n >= 100 |
| ETH | M5 | DOWN/LOW/WEEKDAY | 52 | +0.263 | -0.350 | [-0.641, -0.168] | +0.131 | THIN (under 100) |
| ETH | M5 | DOWN/LOW/WEEKEND | 12 | -0.418 | -1.690 | — | -0.220 | CANNOT SEPARATE |
| ETH | M5 | FLAT/HIGH/WEEKDAY | 396 | +0.047 | -0.283 | [-0.397, -0.158] | -0.007 | n >= 100 |
| ETH | M5 | FLAT/HIGH/WEEKEND | 176 | +0.204 | -0.308 | [-0.511, -0.131] | +0.127 | n >= 100 |
| ETH | M5 | FLAT/LOW/WEEKDAY | 267 | +0.103 | -0.354 | [-0.459, -0.243] | +0.036 | n >= 100 |
| ETH | M5 | FLAT/LOW/WEEKEND | 132 | -0.047 | -0.843 | [-1.149, -0.578] | -0.112 | n >= 100 |
| ETH | M5 | UP/HIGH/WEEKDAY | 437 | +0.137 | -0.182 | [-0.295, -0.071] | +0.077 | n >= 100 |
| ETH | M5 | UP/HIGH/WEEKEND | 210 | +0.084 | -0.383 | [-0.556, -0.220] | +0.097 | n >= 100 |
| ETH | M5 | UP/LOW/WEEKDAY | 248 | +0.178 | -0.103 | [-0.265, +0.068] | +0.115 | n >= 100 |
| ETH | M5 | UP/LOW/WEEKEND | 121 | -0.001 | -0.420 | [-0.622, -0.218] | -0.055 | n >= 100 |
| ETH | M15 | DOWN/HIGH/WEEKDAY | 143 | -0.036 | -0.185 | [-0.389, +0.025] | -0.051 | n >= 100 |
| ETH | M15 | DOWN/HIGH/WEEKEND | 67 | +0.222 | -0.027 | [-0.360, +0.279] | +0.072 | THIN (under 100) |
| ETH | M15 | DOWN/LOW/WEEKDAY | 16 | +0.110 | -0.220 | — | -0.054 | CANNOT SEPARATE |
| ETH | M15 | DOWN/LOW/WEEKEND | 6 | -0.663 | -1.214 | — | -0.449 | CANNOT SEPARATE |
| ETH | M15 | FLAT/HIGH/WEEKDAY | 138 | +0.173 | -0.003 | [-0.155, +0.170] | +0.132 | n >= 100 |
| ETH | M15 | FLAT/HIGH/WEEKEND | 62 | +0.008 | -0.262 | [-0.593, +0.088] | +0.042 | THIN (under 100) |
| ETH | M15 | FLAT/LOW/WEEKDAY | 100 | +0.254 | +0.011 | [-0.227, +0.231] | +0.140 | n >= 100 |
| ETH | M15 | FLAT/LOW/WEEKEND | 46 | -0.249 | -0.689 | [-1.045, -0.374] | -0.196 | THIN (under 100) |
| ETH | M15 | UP/HIGH/WEEKDAY | 131 | -0.046 | -0.206 | [-0.357, -0.060] | -0.068 | n >= 100 |
| ETH | M15 | UP/HIGH/WEEKEND | 66 | +0.088 | -0.166 | [-0.448, +0.132] | +0.033 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKDAY | 81 | +0.199 | +0.048 | [-0.171, +0.292] | +0.083 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKEND | 40 | +0.117 | -0.125 | [-0.565, +0.200] | +0.037 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 87 | +0.044 | -0.068 | [-0.356, +0.205] | +0.091 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKEND | 39 | -0.032 | -0.196 | [-0.567, +0.209] | -0.088 | THIN (under 100) |
| ETH | H1 | DOWN/LOW/WEEKDAY | 11 | -0.270 | -0.489 | — | -0.281 | CANNOT SEPARATE |
| ETH | H1 | DOWN/LOW/WEEKEND | 5 | -0.463 | -1.013 | — | -0.382 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 69 | -0.134 | -0.274 | [-0.540, +0.022] | -0.108 | THIN (under 100) |
| ETH | H1 | FLAT/HIGH/WEEKEND | 45 | +0.045 | -0.169 | [-0.636, +0.400] | +0.113 | THIN (under 100) |
| ETH | H1 | FLAT/LOW/WEEKDAY | 59 | +0.410 | +0.236 | [-0.140, +0.643] | +0.130 | THIN (under 100) |
| ETH | H1 | FLAT/LOW/WEEKEND | 27 | +0.355 | +0.031 | [-0.730, +0.836] | +0.294 | THIN (under 100) |
| ETH | H1 | UP/HIGH/WEEKDAY | 68 | +0.008 | -0.114 | [-0.351, +0.136] | +0.019 | THIN (under 100) |
| ETH | H1 | UP/HIGH/WEEKEND | 57 | -0.199 | -0.394 | [-0.749, +0.010] | -0.104 | THIN (under 100) |
| ETH | H1 | UP/LOW/WEEKDAY | 52 | -0.139 | -0.265 | [-0.635, +0.106] | -0.451 | THIN (under 100) |
| ETH | H1 | UP/LOW/WEEKEND | 19 | +0.227 | +0.080 | — | +0.253 | CANNOT SEPARATE |
| ETH | H4 | DOWN/HIGH/WEEKDAY | 7 | -0.333 | -0.374 | — | -0.335 | CANNOT SEPARATE |
| ETH | H4 | DOWN/HIGH/WEEKEND | 7 | -0.042 | -0.076 | — | +0.013 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKDAY | 6 | -0.119 | -0.155 | — | -0.253 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKEND | 4 | -0.627 | -0.666 | — | -0.470 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKDAY | 1 | +0.959 | +0.915 | — | +0.272 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKEND | 4 | +0.796 | +0.747 | — | +0.266 | CANNOT SEPARATE |
| ETH | H4 | UP/HIGH/WEEKDAY | 5 | +0.035 | -0.008 | — | -0.229 | CANNOT SEPARATE |
| ETH | H4 | UP/HIGH/WEEKEND | 3 | -0.554 | -0.579 | — | -0.583 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKDAY | 3 | +0.711 | +0.671 | — | +0.457 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKEND | 3 | +1.957 | +1.900 | — | +1.557 | CANNOT SEPARATE |
| SOL | M1 | DOWN/HIGH/WEEKDAY | 1547 | +0.055 | -0.410 | [-0.496, -0.337] | +0.017 | n >= 100 |
| SOL | M1 | DOWN/HIGH/WEEKEND | 586 | +0.012 | -0.634 | [-0.759, -0.508] | -0.007 | n >= 100 |
| SOL | M1 | DOWN/LOW/WEEKDAY | 687 | +0.054 | -0.554 | [-0.645, -0.460] | +0.025 | n >= 100 |
| SOL | M1 | DOWN/LOW/WEEKEND | 310 | +0.015 | -0.873 | [-1.042, -0.691] | +0.014 | n >= 100 |
| SOL | M1 | FLAT/HIGH/WEEKDAY | 778 | +0.001 | -0.487 | [-0.553, -0.424] | -0.003 | n >= 100 |
| SOL | M1 | FLAT/HIGH/WEEKEND | 331 | +0.094 | -0.564 | [-0.717, -0.397] | +0.043 | n >= 100 |
| SOL | M1 | FLAT/LOW/WEEKDAY | 1290 | -0.010 | -0.680 | [-0.754, -0.595] | -0.047 | n >= 100 |
| SOL | M1 | FLAT/LOW/WEEKEND | 651 | +0.005 | -0.866 | [-0.967, -0.762] | -0.030 | n >= 100 |
| SOL | M1 | UP/HIGH/WEEKDAY | 1538 | +0.080 | -0.313 | [-0.359, -0.265] | +0.051 | n >= 100 |
| SOL | M1 | UP/HIGH/WEEKEND | 654 | +0.144 | -0.377 | [-0.516, -0.242] | +0.088 | n >= 100 |
| SOL | M1 | UP/LOW/WEEKDAY | 2720 | +0.076 | -0.469 | [-0.535, -0.404] | +0.019 | n >= 100 |
| SOL | M1 | UP/LOW/WEEKEND | 943 | +0.002 | -0.706 | [-0.817, -0.589] | -0.027 | n >= 100 |
| SOL | M5 | DOWN/HIGH/WEEKDAY | 536 | -0.040 | -0.295 | [-0.403, -0.191] | -0.022 | n >= 100 |
| SOL | M5 | DOWN/HIGH/WEEKEND | 197 | +0.149 | -0.197 | [-0.395, -0.002] | +0.134 | n >= 100 |
| SOL | M5 | DOWN/LOW/WEEKDAY | 246 | +0.118 | -0.225 | [-0.372, -0.072] | +0.098 | n >= 100 |
| SOL | M5 | DOWN/LOW/WEEKEND | 112 | +0.003 | -0.472 | [-0.685, -0.277] | -0.044 | n >= 100 |
| SOL | M5 | FLAT/HIGH/WEEKDAY | 263 | -0.038 | -0.312 | [-0.415, -0.206] | -0.013 | n >= 100 |
| SOL | M5 | FLAT/HIGH/WEEKEND | 110 | +0.167 | -0.171 | [-0.453, +0.104] | +0.155 | n >= 100 |
| SOL | M5 | FLAT/LOW/WEEKDAY | 457 | +0.103 | -0.261 | [-0.373, -0.158] | +0.097 | n >= 100 |
| SOL | M5 | FLAT/LOW/WEEKEND | 209 | +0.081 | -0.392 | [-0.564, -0.211] | +0.025 | n >= 100 |
| SOL | M5 | UP/HIGH/WEEKDAY | 537 | +0.029 | -0.179 | [-0.279, -0.078] | +0.025 | n >= 100 |
| SOL | M5 | UP/HIGH/WEEKEND | 223 | +0.109 | -0.174 | [-0.321, -0.019] | +0.039 | n >= 100 |
| SOL | M5 | UP/LOW/WEEKDAY | 883 | +0.095 | -0.195 | [-0.281, -0.113] | +0.050 | n >= 100 |
| SOL | M5 | UP/LOW/WEEKEND | 343 | -0.113 | -0.502 | [-0.654, -0.363] | -0.104 | n >= 100 |
| SOL | M15 | DOWN/HIGH/WEEKDAY | 85 | -0.240 | -0.349 | [-0.572, -0.100] | -0.203 | THIN (under 100) |
| SOL | M15 | DOWN/HIGH/WEEKEND | 57 | +0.080 | -0.073 | [-0.294, +0.174] | -0.035 | THIN (under 100) |
| SOL | M15 | DOWN/LOW/WEEKDAY | 59 | -0.033 | -0.182 | [-0.451, +0.049] | -0.020 | THIN (under 100) |
| SOL | M15 | DOWN/LOW/WEEKEND | 21 | +0.225 | -0.012 | [-0.523, +0.577] | +0.153 | THIN (under 100) |
| SOL | M15 | FLAT/HIGH/WEEKDAY | 52 | -0.016 | -0.146 | [-0.390, +0.134] | -0.004 | THIN (under 100) |
| SOL | M15 | FLAT/HIGH/WEEKEND | 27 | -0.014 | -0.169 | [-0.522, +0.159] | -0.110 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKDAY | 88 | +0.183 | +0.023 | [-0.167, +0.216] | +0.083 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKEND | 45 | -0.295 | -0.519 | [-0.760, -0.273] | -0.210 | THIN (under 100) |
| SOL | M15 | UP/HIGH/WEEKDAY | 100 | -0.020 | -0.107 | [-0.299, +0.098] | -0.030 | n >= 100 |
| SOL | M15 | UP/HIGH/WEEKEND | 43 | -0.185 | -0.324 | [-0.581, -0.005] | -0.212 | THIN (under 100) |
| SOL | M15 | UP/LOW/WEEKDAY | 175 | +0.118 | -0.009 | [-0.162, +0.141] | +0.110 | n >= 100 |
| SOL | M15 | UP/LOW/WEEKEND | 63 | -0.043 | -0.224 | [-0.455, +0.021] | -0.052 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 18 | +0.117 | +0.058 | — | -0.020 | CANNOT SEPARATE |
| SOL | H1 | DOWN/HIGH/WEEKEND | 15 | +0.827 | +0.760 | — | +0.376 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKDAY | 8 | -0.427 | -0.507 | — | -0.711 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKEND | 10 | +0.404 | +0.303 | — | +0.398 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 11 | +0.312 | +0.258 | — | +0.293 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKEND | 4 | +0.264 | +0.194 | — | +0.195 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKDAY | 14 | -0.119 | -0.188 | — | -0.476 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKEND | 10 | -0.242 | -0.343 | — | -0.046 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKDAY | 23 | +0.151 | +0.108 | [-0.349, +0.644] | +0.076 | THIN (under 100) |
| SOL | H1 | UP/HIGH/WEEKEND | 17 | -0.189 | -0.239 | — | +0.013 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKDAY | 44 | -0.015 | -0.074 | [-0.363, +0.216] | -0.051 | THIN (under 100) |
| SOL | H1 | UP/LOW/WEEKEND | 22 | +0.191 | +0.110 | [-0.410, +0.546] | +0.103 | THIN (under 100) |
| SOL | H4 | DOWN/HIGH/WEEKDAY | 17 | +0.035 | +0.002 | — | -0.030 | CANNOT SEPARATE |
| SOL | H4 | DOWN/HIGH/WEEKEND | 11 | -0.248 | -0.298 | — | -0.202 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKDAY | 5 | +0.177 | +0.113 | — | -0.049 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKEND | 5 | -0.190 | -0.264 | — | -0.105 | CANNOT SEPARATE |
| SOL | H4 | FLAT/HIGH/WEEKDAY | 8 | -0.472 | -0.512 | — | -0.456 | CANNOT SEPARATE |
| SOL | H4 | FLAT/HIGH/WEEKEND | 4 | -0.080 | -0.113 | — | -0.193 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKDAY | 10 | +0.200 | +0.152 | — | -0.177 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKEND | 6 | -0.665 | -0.749 | — | -0.870 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKDAY | 23 | +0.538 | +0.504 | [-0.015, +1.177] | +0.264 | THIN (under 100) |
| SOL | H4 | UP/HIGH/WEEKEND | 10 | -0.003 | -0.042 | — | +0.322 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKDAY | 29 | +0.189 | +0.143 | [-0.371, +0.635] | +0.147 | THIN (under 100) |
| SOL | H4 | UP/LOW/WEEKEND | 11 | +0.559 | +0.494 | — | +0.396 | CANNOT SEPARATE |

## 6. Known limits

- The stop at C can be far from B: R is large in price, so cost in R is small on big legs and large on small ones.
- An outside bar can be both a pivot high and a pivot low; the Terminal's list then takes the low first and the high second, so two of A, B, C can be ONE bar whose inner order is unknown. Such plans are kept (the Terminal makes them) and counted in the JSON (`same_bar_pivots`).
- Only TP1 = 1.0 and TP2 = 1.618 are scored as a plan. The other four fixed ratios are levels of the study, not targets of a tested plan.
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
| BTC | M1 | 3 | 30074 | **NOT WORTH THE COST** |  | gross mean R lower bound > 0 but net mean R at cost x1 <= 0 | not different from the twins' (-0.017 [-0.037, +0.004]) |
| BTC | M5 | 8 | 2568 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.015 [-0.029, +0.061]) |
| BTC | M15 | 3 | 2256 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.020 [-0.040, +0.079]) |
| BTC | H1 | 3 | 565 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.041 [-0.050, +0.137]) |
| BTC | H4 | 5 | 92 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.037 [-0.221, +0.308]) |
| ETH | M1 | 3 | 30715 | **NOT WORTH THE COST** |  | gross mean R lower bound > 0 but net mean R at cost x1 <= 0 | not different from the twins' (+0.007 [-0.008, +0.022]) |
| ETH | M5 | 8 | 2648 | **NOT WORTH THE COST** |  | gross mean R lower bound > 0 but net mean R at cost x1 <= 0 | real gross above the twins' (+0.066, lower bound +0.022) |
| ETH | M15 | 8 | 896 | **NOT WORTH THE COST** |  | gross mean R lower bound > 0 but net mean R at cost x1 <= 0 | not different from the twins' (+0.037 [-0.035, +0.113]) |
| ETH | H1 | 3 | 538 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.013 [-0.125, +0.100]) |
| ETH | H4 | 8 | 43 | **NOT ROBUST** | THIN: under 100, not enough to judge | net x1 lower bound <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.026 [-0.395, +0.426]) |
| SOL | M1 | 8 | 12035 | **NOT WORTH THE COST** |  | gross mean R lower bound > 0 but net mean R at cost x1 <= 0 | real gross above the twins' (+0.024, lower bound +0.001) |
| SOL | M5 | 5 | 4116 | **NOT WORTH THE COST** |  | gross mean R lower bound > 0 but net mean R at cost x1 <= 0 | real gross above the twins' (+0.040, lower bound +0.001) |
| SOL | M15 | 8 | 815 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.015 [-0.091, +0.061]) |
| SOL | H1 | 8 | 196 | **NOT ROBUST** |  | net x1 lower bound <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.015 [-0.137, +0.168]) |
| SOL | H4 | 3 | 139 | **NOT ROBUST** |  | net x1 lower bound <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.023 [-0.203, +0.270]) |

**Read NOT WORTH THE COST with the last column.** The label is the rule fixed beforehand (gross lower bound > 0, net ≤ 0). In 3 of the 6 such rows the real gross R is NOT above the gross R of the random twins: there the positive gross is shared by random plans of the same order type (the fill model: an order filled at exactly its trigger price; see `reports/fill_engine_null_check.md`) and is not an edge of the pattern. In the other 3 it is above the twins' by the amount shown; compare that amount with the mean cost in R in table 5.3b.

Chance alone at 5 % over 15 combinations: about 0.75 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
