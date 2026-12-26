# Wolfe wave (plan 5.5) — P1 offline report

Generated 2026-12-26T17:56:14Z · version `p1-wolfe-v1` · run wall-clock 17.8 s · market SPOT · venue Binance · source data.binance.vision 1m klines.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/wolfe.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 15 asset x timeframe combinations the PROVISIONAL verdicts are: CANNOT SEPARATE: 3, NOT ROBUST: 11, NOT WORTH THE COST: 1. See section 7.

## 2. Required data source

Binance SPOT 1m klines, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance spot's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

Ported from the SignalMesh Terminal `studies.py` (`wolfe`, and the recording rule of `WolfeModule`, commit ae89d33); a test compares every recorded plan with the Terminal's own module.

- **Pattern:** five alternating confirmed pivots (a pivot is confirmed `strength` bars after it) meeting fixed inequalities (a falling wedge for a buy: 3 below 1, 5 below 3, 4 below 2 and above 1, line 2-4 steeper than line 1-3, point 5 within 15 % of the pattern height of line 1-3); the two lines must meet after point 5 and within 1 pattern length.
- **Plan:** entry = the close of the detecting bar; stop = point 5 ∓ 0.5 ATR(14, Wilder); TP1 / TP2 = the nearer / further of point 4 and the 1-4 line at the apex; the plan lives until one pattern length after the apex. Four points only = DEVELOPING: no levels, never recorded.
- **Not a setup, counted and left out:** a detection whose entry is not between its stop and TP1 (the Terminal's journal refuses it), and the first 120 bars of a run.
- **Entry judged here:** a MARKET fill at the OPEN of the first 1m bar after the detecting bar closed.
- **Tested family (plan 5.5, declared before any result):** strength 5, 8, 10 (10 is the Terminal's).

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL|; cost = fee in (10 bps maker for a limit, 10 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `strength` | why |
|---|---|---|---|
| BTC | M1 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 3.91 |
| BTC | M5 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | M15 | 10 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.98 |
| BTC | H1 | 5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.55 |
| BTC | H4 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | M1 | 10 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 5.30 |
| ETH | M5 | 5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.11 |
| ETH | M15 | 5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.87 |
| ETH | H1 | 5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.83 |
| ETH | H4 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | M1 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.75 |
| SOL | M5 | 10 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 2.45 |
| SOL | M15 | 5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.91 |
| SOL | H1 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | H4 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 3 (5, 8, 10); combinations (asset x timeframe) tested: 15; variant runs in total: 45. If nothing here had any edge, a 5 % test over 15 combinations would still pass about **0.75** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 5 | 4653 | 2 | 45.7 % | +0.043 [+0.003, +0.085] | -2.115 [-2.506, -1.807] | -4.272 [-5.068, -3.648] | -2.287 | +0.172 [-0.167, +0.459] | +1.63 |
| BTC | M1 | 8 **selected** | 3093 | 1 | 44.6 % | +0.027 [-0.021, +0.080] | -1.646 [-1.871, -1.437] | -3.319 [-3.757, -2.923] | -1.871 | +0.225 [+0.010, +0.429] | +3.91 |
| BTC | M1 | 10 | 2494 | 2 | 44.1 % | +0.037 [-0.024, +0.099] | -1.587 [-1.846, -1.373] | -3.211 [-3.699, -2.784] | -1.758 | +0.171 [-0.076, +0.395] | +2.62 |
| BTC | M5 | 5 **selected** | 888 | 0 | 44.3 % | -0.022 [-0.108, +0.068] | -0.844 [-0.989, -0.703] | -1.666 [-1.923, -1.447] | -0.789 | -0.055 [-0.170, +0.062] | -1.10 |
| BTC | M5 | 8 | 522 | 0 | 45.4 % | +0.004 [-0.109, +0.117] | -0.791 [-1.137, -0.529] | -1.586 [-2.194, -1.141] | -0.688 | -0.103 [-0.434, +0.147] | -0.72 |
| BTC | M5 | 10 | 426 | 0 | 44.4 % | -0.061 [-0.164, +0.043] | -0.640 [-0.799, -0.486] | -1.218 [-1.451, -0.988] | -0.611 | -0.029 [-0.175, +0.115] | -0.40 |
| BTC | M15 | 5 | 238 | 0 | 42.9 % | -0.112 [-0.266, +0.059] | -0.488 [-0.659, -0.307] | -0.865 [-1.053, -0.667] | -0.403 | -0.085 [-0.259, +0.098] | -1.03 |
| BTC | M15 | 8 | 188 | 0 | 47.9 % | +0.045 [-0.159, +0.263] | -0.269 [-0.499, -0.045] | -0.583 [-0.824, -0.355] | -0.336 | +0.067 [-0.152, +0.287] | +0.63 |
| BTC | M15 | 10 **selected** | 146 | 0 | 49.3 % | +0.069 [-0.130, +0.296] | -0.220 [-0.451, +0.018] | -0.510 [-0.753, -0.243] | -0.333 | +0.112 [-0.096, +0.354] | +0.98 |
| BTC | H1 | 5 **selected** | 63 | 0 | 54.0 % | -0.031 [-0.297, +0.246] | -0.181 [-0.462, +0.113] | -0.330 [-0.615, -0.044] | -0.261 | +0.080 [-0.180, +0.363] | +0.55 |
| BTC | H1 | 8 | 37 | 0 | 51.4 % | +0.066 [-0.306, +0.490] | -0.078 [-0.482, +0.342] | -0.222 [-0.611, +0.210] | -0.098 | +0.020 [-0.360, +0.445] | +0.10 |
| BTC | H1 | 10 | 27 | 0 | 48.1 % | -0.025 [-0.439, +0.431] | -0.185 [-0.644, +0.297] | -0.346 [-0.812, +0.193] | -0.152 | -0.033 [-0.460, +0.453] | -0.15 |
| BTC | H4 | 5 **selected** | 12 | 0 | 50.0 % | +0.767 [-0.369, +2.392] | +0.672 [-0.474, +2.337] | +0.577 [-0.621, +2.215] | -0.166 | +0.838 [-0.219, +2.496] | +1.27 |
| BTC | H4 | 8 | 7 | 0 | 57.1 % | +0.368 [-0.506, +1.363] | +0.304 [-0.592, +1.324] | +0.240 [-0.652, +1.272] | -0.141 | +0.445 [-0.413, +1.326] | +0.91 |
| BTC | H4 | 10 | 7 | 0 | 28.6 % | -0.499 [-0.911, +0.102] | -0.642 [-1.125, -0.000] | -0.785 [-1.383, -0.081] | -0.276 | -0.365 [-0.951, +0.314] | -1.12 |
| ETH | M1 | 5 | 4603 | 1 | 44.3 % | +0.041 [+0.005, +0.078] | -1.679 [-1.942, -1.455] | -3.399 [-3.923, -2.940] | -1.805 | +0.125 [-0.112, +0.341] | +1.96 |
| ETH | M1 | 8 | 3060 | 0 | 45.8 % | +0.060 [+0.008, +0.113] | -1.334 [-1.584, -1.124] | -2.727 [-3.232, -2.338] | -1.465 | +0.131 [-0.092, +0.314] | +2.10 |
| ETH | M1 | 10 **selected** | 2471 | 1 | 44.8 % | +0.088 [+0.029, +0.153] | -1.132 [-1.284, -0.997] | -2.352 [-2.641, -2.087] | -1.367 | +0.235 [+0.102, +0.362] | +5.30 |
| ETH | M5 | 5 **selected** | 903 | 0 | 44.3 % | -0.009 [-0.097, +0.084] | -0.587 [-0.696, -0.476] | -1.164 [-1.316, -1.010] | -0.592 | +0.005 [-0.103, +0.118] | +0.11 |
| ETH | M5 | 8 | 537 | 0 | 40.2 % | -0.051 [-0.174, +0.070] | -0.639 [-0.782, -0.493] | -1.228 [-1.449, -1.015] | -0.539 | -0.100 [-0.248, +0.048] | -1.37 |
| ETH | M5 | 10 | 413 | 0 | 40.2 % | -0.068 [-0.191, +0.062] | -0.606 [-0.773, -0.456] | -1.144 [-1.374, -0.921] | -0.512 | -0.094 [-0.250, +0.058] | -1.34 |
| ETH | M15 | 5 **selected** | 252 | 0 | 50.8 % | +0.140 [-0.026, +0.311] | -0.154 [-0.328, +0.018] | -0.448 [-0.644, -0.246] | -0.316 | +0.162 [-0.015, +0.343] | +1.87 |
| ETH | M15 | 8 | 154 | 0 | 49.4 % | +0.068 [-0.151, +0.286] | -0.141 [-0.370, +0.085] | -0.350 [-0.575, -0.137] | -0.222 | +0.080 [-0.148, +0.323] | +0.67 |
| ETH | M15 | 10 | 107 | 0 | 50.5 % | +0.181 [-0.091, +0.459] | -0.025 [-0.320, +0.273] | -0.231 [-0.539, +0.083] | -0.248 | +0.223 [-0.061, +0.532] | +1.43 |
| ETH | H1 | 5 **selected** | 62 | 0 | 56.5 % | +0.338 [+0.019, +0.693] | +0.193 [-0.148, +0.543] | +0.047 [-0.271, +0.420] | -0.126 | +0.318 [-0.001, +0.689] | +1.83 |
| ETH | H1 | 8 | 43 | 0 | 48.8 % | +0.124 [-0.281, +0.597] | +0.002 [-0.403, +0.473] | -0.121 [-0.559, +0.360] | -0.189 | +0.190 [-0.221, +0.649] | +0.95 |
| ETH | H1 | 10 | 27 | 0 | 44.4 % | -0.067 [-0.458, +0.369] | -0.158 [-0.554, +0.271] | -0.249 [-0.632, +0.193] | -0.222 | +0.063 [-0.309, +0.458] | +0.31 |
| ETH | H4 | 5 **selected** | 10 | 0 | 40.0 % | -0.249 [-0.817, +0.364] | -0.351 [-0.947, +0.268] | -0.454 [-1.075, +0.179] | +0.054 | -0.405 [-1.076, +0.303] | -1.10 |
| ETH | H4 | 8 | 6 | 0 | 33.3 % | -0.663 [-1.000, +0.011] | -0.722 [-1.078, -0.027] | -0.781 [-1.159, -0.069] | +0.073 | -0.795 [-1.428, +0.219] | -1.62 |
| ETH | H4 | 10 | 4 | 0 | 50.0 % | -0.389 [-1.000, +0.834] | -0.434 [-1.070, +0.807] | -0.479 [-1.139, +0.780] | -0.048 | -0.386 [-1.340, +1.001] | -0.55 |
| SOL | M1 | 5 | 4378 | 1 | 42.7 % | +0.048 [+0.003, +0.099] | -0.926 [-1.006, -0.850] | -1.901 [-2.049, -1.759] | -0.936 | +0.010 [-0.053, +0.074] | +0.36 |
| SOL | M1 | 8 **selected** | 2874 | 0 | 43.0 % | +0.069 [+0.012, +0.130] | -0.729 [-0.807, -0.649] | -1.527 [-1.656, -1.409] | -0.785 | +0.056 [-0.017, +0.129] | +1.75 |
| SOL | M1 | 10 | 2269 | 0 | 41.3 % | +0.019 [-0.047, +0.084] | -0.723 [-0.804, -0.642] | -1.465 [-1.583, -1.346] | -0.715 | -0.008 [-0.082, +0.065] | -0.22 |
| SOL | M5 | 5 | 878 | 0 | 40.7 % | -0.051 [-0.136, +0.036] | -0.412 [-0.504, -0.316] | -0.774 [-0.875, -0.664] | -0.334 | -0.078 [-0.169, +0.018] | -1.65 |
| SOL | M5 | 8 | 537 | 0 | 41.9 % | +0.051 [-0.053, +0.163] | -0.228 [-0.337, -0.124] | -0.506 [-0.621, -0.383] | -0.282 | +0.054 [-0.053, +0.171] | +0.90 |
| SOL | M5 | 10 **selected** | 442 | 0 | 42.1 % | +0.161 [+0.014, +0.316] | -0.112 [-0.260, +0.044] | -0.386 [-0.537, -0.227] | -0.307 | +0.195 [+0.045, +0.342] | +2.45 |
| SOL | M15 | 5 **selected** | 288 | 0 | 43.8 % | +0.182 [-0.001, +0.377] | -0.016 [-0.197, +0.172] | -0.213 [-0.402, -0.015] | -0.205 | +0.189 [-0.008, +0.392] | +1.91 |
| SOL | M15 | 8 | 189 | 0 | 47.6 % | -0.033 [-0.208, +0.155] | -0.182 [-0.365, -0.005] | -0.332 [-0.517, -0.135] | -0.180 | -0.002 [-0.171, +0.188] | -0.02 |
| SOL | M15 | 10 | 149 | 0 | 38.9 % | -0.226 [-0.401, -0.031] | -0.367 [-0.552, -0.184] | -0.507 [-0.694, -0.315] | -0.154 | -0.213 [-0.405, -0.020] | -2.08 |
| SOL | H1 | 5 **selected** | 55 | 0 | 41.8 % | -0.038 [-0.422, +0.462] | -0.122 [-0.496, +0.322] | -0.206 [-0.571, +0.268] | -0.108 | -0.014 [-0.395, +0.471] | -0.06 |
| SOL | H1 | 8 | 37 | 0 | 37.8 % | -0.245 [-0.532, +0.065] | -0.309 [-0.602, +0.019] | -0.372 [-0.694, -0.044] | -0.103 | -0.206 [-0.538, +0.157] | -1.18 |
| SOL | H1 | 10 | 26 | 0 | 34.6 % | -0.110 [-0.602, +0.514] | -0.173 [-0.643, +0.478] | -0.236 [-0.735, +0.442] | +0.160 | -0.334 [-0.910, +0.403] | -1.20 |
| SOL | H4 | 5 **selected** | 15 | 0 | 53.3 % | +0.503 [-0.172, +1.360] | +0.467 [-0.246, +1.311] | +0.431 [-0.261, +1.304] | +0.115 | +0.353 [-0.327, +1.171] | +0.96 |
| SOL | H4 | 8 | 9 | 0 | 33.3 % | -0.013 [-0.800, +1.077] | -0.051 [-0.844, +1.037] | -0.088 [-0.895, +0.990] | -0.087 | +0.036 [-0.628, +0.918] | +0.09 |
| SOL | H4 | 10 | 9 | 0 | 66.7 % | +0.317 [-0.525, +1.416] | +0.282 [-0.576, +1.527] | +0.247 [-0.601, +1.296] | +0.181 | +0.101 [-0.785, +1.091] | +0.21 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 8 | 2150 | 2 | 42.7 % | +0.071 [+0.013, +0.130] | -2.577 [-2.837, -2.346] | -5.225 [-5.742, -4.775] | -2.812 | +0.235 [-0.004, +0.459] | +2.84 |
| BTC | M5 | 5 | 597 | 1 | 39.7 % | +0.004 [-0.108, +0.128] | -1.187 [-1.390, -1.001] | -2.378 [-2.719, -2.075] | -1.120 | -0.068 [-0.233, +0.098] | -0.97 |
| BTC | M15 | 10 | 73 | 0 | 45.2 % | +0.027 [-0.252, +0.309] | -0.364 [-0.637, -0.069] | -0.754 [-1.037, -0.450] | -0.472 | +0.109 [-0.167, +0.379] | +0.75 |
| BTC | H1 | 5 | 39 | 0 | 41.0 % | -0.244 [-0.552, +0.111] | -0.464 [-0.789, -0.105] | -0.684 [-1.010, -0.311] | -0.165 | -0.300 [-0.618, +0.046] | -1.71 |
| BTC | H4 | 5 | 9 | 0 | 55.6 % | +0.072 [-0.694, +0.895] | -0.055 [-0.864, +0.849] | -0.181 [-1.024, +0.692] | -0.286 | +0.231 [-0.547, +1.011] | +0.54 |
| ETH | M1 | 10 | 1615 | 0 | 42.4 % | +0.032 [-0.041, +0.112] | -1.442 [-1.621, -1.284] | -2.915 [-3.233, -2.628] | -1.528 | +0.087 [-0.051, +0.223] | +1.76 |
| ETH | M5 | 5 | 643 | 0 | 41.7 % | +0.009 [-0.103, +0.126] | -0.687 [-0.805, -0.571] | -1.383 [-1.529, -1.236] | -0.684 | -0.003 [-0.122, +0.114] | -0.05 |
| ETH | M15 | 5 | 181 | 0 | 39.2 % | -0.128 [-0.309, +0.056] | -0.515 [-0.707, -0.323] | -0.902 [-1.109, -0.685] | -0.381 | -0.134 [-0.306, +0.052] | -1.56 |
| ETH | H1 | 5 | 37 | 0 | 27.0 % | -0.258 [-0.651, +0.314] | -0.422 [-0.837, +0.146] | -0.586 [-0.994, -0.004] | -0.126 | -0.296 [-0.710, +0.258] | -1.27 |
| ETH | H4 | 5 | 5 | 0 | 20.0 % | -0.561 [-1.000, -0.016] | -0.627 [-1.087, -0.064] | -0.693 [-1.175, -0.111] | -0.239 | -0.388 [-0.955, +0.209] | -1.10 |
| SOL | M1 | 8 | 2011 | 0 | 43.3 % | +0.033 [-0.036, +0.105] | -1.007 [-1.099, -0.916] | -2.047 [-2.193, -1.900] | -1.001 | -0.006 [-0.087, +0.080] | -0.16 |
| SOL | M5 | 10 | 315 | 0 | 36.8 % | -0.093 [-0.232, +0.047] | -0.453 [-0.598, -0.313] | -0.813 [-0.961, -0.652] | -0.376 | -0.077 [-0.225, +0.084] | -1.00 |
| SOL | M15 | 5 | 191 | 0 | 40.8 % | -0.155 [-0.297, -0.016] | -0.410 [-0.559, -0.259] | -0.664 [-0.813, -0.501] | -0.258 | -0.152 [-0.301, -0.000] | -1.82 |
| SOL | H1 | 5 | 60 | 0 | 46.7 % | +0.077 [-0.204, +0.342] | -0.026 [-0.291, +0.242] | -0.130 [-0.415, +0.144] | -0.103 | +0.077 [-0.225, +0.371] | +0.53 |
| SOL | H4 | 5 | 12 | 0 | 66.7 % | +0.340 [-0.253, +0.963] | +0.300 [-0.289, +0.953] | +0.261 [-0.331, +0.887] | -0.010 | +0.311 [-0.247, +0.927] | +1.00 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 3094 | 0 | 0 | 1 | 1641 | 992 | 460 | 0 | 0 | 1.033 | 2.91 |
| BTC | M1 | VALIDATE | 2153 | 0 | 0 | 2 | 1172 | 676 | 302 | 0 | 1 | 1.641 | 3.25 |
| BTC | M5 | TRAIN | 889 | 0 | 0 | 0 | 461 | 273 | 154 | 1 | 0 | 0.558 | 2.27 |
| BTC | M5 | VALIDATE | 598 | 0 | 0 | 1 | 320 | 182 | 95 | 0 | 0 | 0.834 | 2.30 |
| BTC | M15 | TRAIN | 146 | 0 | 0 | 0 | 76 | 54 | 16 | 0 | 0 | 0.221 | 2.80 |
| BTC | M15 | VALIDATE | 73 | 0 | 0 | 0 | 40 | 23 | 10 | 0 | 0 | 0.297 | 2.75 |
| BTC | H1 | TRAIN | 64 | 0 | 0 | 0 | 32 | 22 | 9 | 1 | 0 | 0.136 | 2.16 |
| BTC | H1 | VALIDATE | 39 | 0 | 0 | 0 | 24 | 12 | 3 | 0 | 0 | 0.202 | 2.11 |
| BTC | H4 | TRAIN | 12 | 0 | 0 | 0 | 5 | 6 | 1 | 0 | 0 | 0.081 | 1.95 |
| BTC | H4 | VALIDATE | 9 | 0 | 0 | 0 | 5 | 4 | 0 | 0 | 0 | 0.139 | 1.80 |
| ETH | M1 | TRAIN | 2472 | 0 | 0 | 1 | 1287 | 799 | 385 | 0 | 0 | 0.761 | 3.24 |
| ETH | M1 | VALIDATE | 1615 | 0 | 0 | 0 | 863 | 491 | 261 | 0 | 0 | 1.037 | 3.45 |
| ETH | M5 | TRAIN | 903 | 0 | 0 | 0 | 471 | 297 | 135 | 0 | 0 | 0.415 | 2.29 |
| ETH | M5 | VALIDATE | 643 | 0 | 0 | 0 | 341 | 194 | 108 | 0 | 0 | 0.534 | 2.35 |
| ETH | M15 | TRAIN | 254 | 0 | 0 | 0 | 115 | 87 | 50 | 1 | 1 | 0.228 | 2.25 |
| ETH | M15 | VALIDATE | 181 | 0 | 0 | 0 | 105 | 55 | 21 | 0 | 0 | 0.313 | 2.18 |
| ETH | H1 | TRAIN | 63 | 0 | 0 | 0 | 27 | 27 | 8 | 1 | 0 | 0.113 | 2.15 |
| ETH | H1 | VALIDATE | 38 | 0 | 0 | 0 | 24 | 7 | 6 | 0 | 1 | 0.137 | 2.09 |
| ETH | H4 | TRAIN | 10 | 0 | 0 | 0 | 6 | 4 | 0 | 0 | 0 | 0.073 | 1.94 |
| ETH | H4 | VALIDATE | 5 | 0 | 0 | 0 | 3 | 1 | 1 | 0 | 0 | 0.050 | 2.47 |
| SOL | M1 | TRAIN | 2875 | 0 | 0 | 0 | 1596 | 869 | 409 | 1 | 0 | 0.574 | 2.61 |
| SOL | M1 | VALIDATE | 2011 | 0 | 0 | 0 | 1115 | 603 | 293 | 0 | 0 | 0.766 | 2.85 |
| SOL | M5 | TRAIN | 444 | 0 | 0 | 0 | 229 | 153 | 60 | 2 | 0 | 0.208 | 2.93 |
| SOL | M5 | VALIDATE | 315 | 0 | 0 | 0 | 183 | 82 | 50 | 0 | 0 | 0.280 | 3.08 |
| SOL | M15 | TRAIN | 288 | 0 | 0 | 0 | 145 | 97 | 46 | 0 | 0 | 0.158 | 2.21 |
| SOL | M15 | VALIDATE | 191 | 0 | 0 | 0 | 109 | 56 | 26 | 0 | 0 | 0.211 | 2.19 |
| SOL | H1 | TRAIN | 55 | 0 | 0 | 0 | 32 | 16 | 7 | 0 | 0 | 0.071 | 2.25 |
| SOL | H1 | VALIDATE | 61 | 0 | 0 | 0 | 25 | 23 | 12 | 0 | 1 | 0.092 | 2.26 |
| SOL | H4 | TRAIN | 17 | 0 | 0 | 0 | 6 | 7 | 2 | 2 | 0 | 0.036 | 2.35 |
| SOL | H4 | VALIDATE | 12 | 0 | 0 | 0 | 4 | 8 | 0 | 0 | 0 | 0.039 | 2.74 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 3093 | 1 | 0 | +0.027 | +0.027 | +0.027 | -1.646 | -1.646 | -1.646 |
| BTC | M1 | VALIDATE | 2150 | 2 | 0 | +0.071 | +0.071 | +0.070 | -2.577 | -2.577 | -2.576 |
| BTC | M5 | TRAIN | 888 | 0 | 0 | -0.022 | -0.022 | -0.022 | -0.844 | -0.844 | -0.844 |
| BTC | M5 | VALIDATE | 597 | 1 | 0 | +0.004 | +0.004 | +0.002 | -1.187 | -1.187 | -1.190 |
| BTC | M15 | TRAIN | 146 | 0 | 0 | +0.069 | +0.069 | +0.069 | -0.220 | -0.220 | -0.220 |
| BTC | M15 | VALIDATE | 73 | 0 | 0 | +0.027 | +0.027 | +0.027 | -0.364 | -0.364 | -0.364 |
| BTC | H1 | TRAIN | 63 | 0 | 0 | -0.031 | -0.031 | -0.031 | -0.181 | -0.181 | -0.181 |
| BTC | H1 | VALIDATE | 39 | 0 | 0 | -0.244 | -0.244 | -0.244 | -0.464 | -0.464 | -0.464 |
| BTC | H4 | TRAIN | 12 | 0 | 0 | +0.767 | +0.767 | +0.767 | +0.672 | +0.672 | +0.672 |
| BTC | H4 | VALIDATE | 9 | 0 | 0 | +0.072 | +0.072 | +0.072 | -0.055 | -0.055 | -0.055 |
| ETH | M1 | TRAIN | 2471 | 1 | 1 | +0.088 | +0.088 | +0.088 | -1.132 | -1.133 | -1.133 |
| ETH | M1 | VALIDATE | 1615 | 0 | 0 | +0.032 | +0.032 | +0.032 | -1.442 | -1.442 | -1.442 |
| ETH | M5 | TRAIN | 903 | 0 | 0 | -0.009 | -0.009 | -0.009 | -0.587 | -0.587 | -0.587 |
| ETH | M5 | VALIDATE | 643 | 0 | 0 | +0.009 | +0.009 | +0.009 | -0.687 | -0.687 | -0.687 |
| ETH | M15 | TRAIN | 252 | 0 | 0 | +0.140 | +0.140 | +0.140 | -0.154 | -0.154 | -0.154 |
| ETH | M15 | VALIDATE | 181 | 0 | 0 | -0.128 | -0.128 | -0.128 | -0.515 | -0.515 | -0.515 |
| ETH | H1 | TRAIN | 62 | 0 | 0 | +0.338 | +0.338 | +0.338 | +0.193 | +0.193 | +0.193 |
| ETH | H1 | VALIDATE | 37 | 0 | 0 | -0.258 | -0.258 | -0.258 | -0.422 | -0.422 | -0.422 |
| ETH | H4 | TRAIN | 10 | 0 | 0 | -0.249 | -0.249 | -0.249 | -0.351 | -0.351 | -0.351 |
| ETH | H4 | VALIDATE | 5 | 0 | 0 | -0.561 | -0.561 | -0.561 | -0.627 | -0.627 | -0.627 |
| SOL | M1 | TRAIN | 2874 | 0 | 0 | +0.069 | +0.069 | +0.069 | -0.729 | -0.729 | -0.729 |
| SOL | M1 | VALIDATE | 2011 | 0 | 0 | +0.033 | +0.033 | +0.033 | -1.007 | -1.007 | -1.007 |
| SOL | M5 | TRAIN | 442 | 0 | 0 | +0.161 | +0.161 | +0.161 | -0.112 | -0.112 | -0.112 |
| SOL | M5 | VALIDATE | 315 | 0 | 0 | -0.093 | -0.093 | -0.093 | -0.453 | -0.453 | -0.453 |
| SOL | M15 | TRAIN | 288 | 0 | 0 | +0.182 | +0.182 | +0.182 | -0.016 | -0.016 | -0.016 |
| SOL | M15 | VALIDATE | 191 | 0 | 0 | -0.155 | -0.155 | -0.155 | -0.410 | -0.410 | -0.410 |
| SOL | H1 | TRAIN | 55 | 0 | 0 | -0.038 | -0.038 | -0.038 | -0.122 | -0.122 | -0.122 |
| SOL | H1 | VALIDATE | 60 | 0 | 0 | +0.077 | +0.077 | +0.077 | -0.026 | -0.026 | -0.026 |
| SOL | H4 | TRAIN | 15 | 0 | 0 | +0.503 | +0.503 | +0.503 | +0.467 | +0.467 | +0.467 |
| SOL | H4 | VALIDATE | 12 | 0 | 0 | +0.340 | +0.340 | +0.340 | +0.300 | +0.300 | +0.300 |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | +0.027 | +0.009 | +0.018 [-0.033, +0.072] | +1.673 | +1.880 |
| BTC | M1 | VALIDATE | +0.071 | +0.069 | +0.002 [-0.061, +0.068] | +2.648 | +2.881 |
| BTC | M5 | TRAIN | -0.022 | +0.005 | -0.027 [-0.117, +0.062] | +0.822 | +0.794 |
| BTC | M5 | VALIDATE | +0.004 | +0.003 | +0.001 [-0.116, +0.135] | +1.191 | +1.122 |
| BTC | M15 | TRAIN | +0.069 | -0.021 | +0.090 [-0.120, +0.324] | +0.289 | +0.312 |
| BTC | M15 | VALIDATE | +0.027 | -0.051 | +0.078 [-0.182, +0.360] | +0.391 | +0.422 |
| BTC | H1 | TRAIN | -0.031 | -0.111 | +0.080 [-0.163, +0.368] | +0.150 | +0.150 |
| BTC | H1 | VALIDATE | -0.244 | +0.070 | -0.314 [-0.643, +0.061] | +0.220 | +0.234 |
| BTC | H4 | TRAIN | +0.767 | -0.073 | +0.840 [-0.250, +2.407] | +0.095 | +0.093 |
| BTC | H4 | VALIDATE | +0.072 | -0.160 | +0.232 [-0.531, +0.996] | +0.127 | +0.126 |
| ETH | M1 | TRAIN | +0.088 | +0.023 | +0.065 [+0.000, +0.131] | +1.220 | +1.390 |
| ETH | M1 | VALIDATE | +0.032 | +0.005 | +0.027 [-0.048, +0.109] | +1.473 | +1.534 |
| ETH | M5 | TRAIN | -0.009 | +0.011 | -0.021 [-0.111, +0.072] | +0.577 | +0.603 |
| ETH | M5 | VALIDATE | +0.009 | +0.027 | -0.018 [-0.131, +0.100] | +0.696 | +0.711 |
| ETH | M15 | TRAIN | +0.140 | -0.004 | +0.144 [-0.027, +0.329] | +0.294 | +0.312 |
| ETH | M15 | VALIDATE | -0.128 | +0.003 | -0.131 [-0.304, +0.047] | +0.387 | +0.384 |
| ETH | H1 | TRAIN | +0.338 | +0.021 | +0.317 [-0.010, +0.670] | +0.145 | +0.146 |
| ETH | H1 | VALIDATE | -0.258 | +0.037 | -0.295 [-0.720, +0.321] | +0.164 | +0.163 |
| ETH | H4 | TRAIN | -0.249 | +0.142 | -0.391 [-1.058, +0.291] | +0.102 | +0.088 |
| ETH | H4 | VALIDATE | -0.561 | -0.166 | -0.394 [-1.018, +0.300] | +0.066 | +0.072 |
| SOL | M1 | TRAIN | +0.069 | +0.016 | +0.053 [-0.008, +0.112] | +0.798 | +0.801 |
| SOL | M1 | VALIDATE | +0.033 | +0.009 | +0.024 [-0.045, +0.098] | +1.040 | +1.010 |
| SOL | M5 | TRAIN | +0.161 | -0.018 | +0.179 [+0.042, +0.327] | +0.273 | +0.289 |
| SOL | M5 | VALIDATE | -0.093 | -0.016 | -0.078 [-0.236, +0.081] | +0.360 | +0.360 |
| SOL | M15 | TRAIN | +0.182 | -0.004 | +0.186 [-0.008, +0.389] | +0.198 | +0.201 |
| SOL | M15 | VALIDATE | -0.155 | -0.006 | -0.149 [-0.288, -0.006] | +0.255 | +0.251 |
| SOL | H1 | TRAIN | -0.038 | -0.019 | -0.019 [-0.403, +0.415] | +0.084 | +0.089 |
| SOL | H1 | VALIDATE | +0.077 | +0.007 | +0.071 [-0.228, +0.356] | +0.103 | +0.110 |
| SOL | H4 | TRAIN | +0.503 | +0.155 | +0.349 [-0.317, +1.196] | +0.036 | +0.040 |
| SOL | H4 | VALIDATE | +0.340 | +0.030 | +0.311 [-0.233, +0.903] | +0.040 | +0.040 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ |
|---|---|---|---|---|---|
| BTC | M1 | 30000 | 5000 | 68 | 0 |
| BTC | M5 | 30000 | 5000 | 85 | 0 |
| BTC | M15 | 25975 | 5000 | 42 | 0 |
| BTC | H1 | 6493 | 5000 | 21 | 0 |
| BTC | H4 | 1623 | 1623 | 4 | 0 |
| ETH | M1 | 30000 | 5000 | 39 | 0 |
| ETH | M5 | 30000 | 5000 | 90 | 0 |
| ETH | M15 | 25975 | 5000 | 76 | 0 |
| ETH | H1 | 6493 | 5000 | 20 | 0 |
| ETH | H4 | 1623 | 1623 | 2 | 0 |
| SOL | M1 | 30000 | 5000 | 58 | 0 |
| SOL | M5 | 30000 | 5000 | 53 | 0 |
| SOL | M15 | 24159 | 5000 | 79 | 0 |
| SOL | H1 | 6039 | 5000 | 17 | 0 |
| SOL | H4 | 1509 | 1510 | 5 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | M1 | DOWN/HIGH/WEEKDAY | 97 | +0.045 | -1.291 | [-1.921, -0.787] | +0.126 | THIN (under 100) |
| BTC | M1 | DOWN/HIGH/WEEKEND | 53 | -0.162 | -2.658 | [-3.160, -2.241] | +0.185 | THIN (under 100) |
| BTC | M1 | DOWN/LOW/WEEKDAY | 45 | -0.023 | -2.618 | [-4.185, -0.984] | +1.324 | THIN (under 100) |
| BTC | M1 | DOWN/LOW/WEEKEND | 11 | +0.309 | -6.161 | — | +1.374 | CANNOT SEPARATE |
| BTC | M1 | FLAT/HIGH/WEEKDAY | 432 | -0.043 | -1.691 | [-1.934, -1.469] | -0.056 | n >= 100 |
| BTC | M1 | FLAT/HIGH/WEEKEND | 198 | +0.127 | -3.426 | [-4.285, -2.684] | -0.036 | n >= 100 |
| BTC | M1 | FLAT/LOW/WEEKDAY | 437 | +0.166 | -2.503 | [-2.884, -2.144] | +0.246 | n >= 100 |
| BTC | M1 | FLAT/LOW/WEEKEND | 146 | -0.052 | -4.996 | [-6.177, -3.936] | +2.185 | n >= 100 |
| BTC | M1 | UP/HIGH/WEEKDAY | 235 | -0.029 | -1.681 | [-1.924, -1.422] | -0.041 | n >= 100 |
| BTC | M1 | UP/HIGH/WEEKEND | 103 | +0.185 | -2.420 | [-2.985, -1.880] | +1.152 | n >= 100 |
| BTC | M1 | UP/LOW/WEEKDAY | 284 | +0.241 | -2.185 | [-2.620, -1.808] | +0.150 | n >= 100 |
| BTC | M1 | UP/LOW/WEEKEND | 109 | +0.033 | -5.426 | [-7.760, -3.506] | -1.260 | n >= 100 |
| BTC | M5 | DOWN/HIGH/WEEKDAY | 46 | +0.260 | -0.428 | [-0.876, +0.186] | +0.248 | THIN (under 100) |
| BTC | M5 | DOWN/HIGH/WEEKEND | 14 | +0.823 | -0.096 | — | +0.982 | CANNOT SEPARATE |
| BTC | M5 | DOWN/LOW/WEEKDAY | 11 | +0.503 | -1.079 | — | +0.112 | CANNOT SEPARATE |
| BTC | M5 | DOWN/LOW/WEEKEND | 4 | +0.222 | -2.365 | — | -0.179 | CANNOT SEPARATE |
| BTC | M5 | FLAT/HIGH/WEEKDAY | 115 | -0.185 | -1.074 | [-1.404, -0.725] | -0.249 | n >= 100 |
| BTC | M5 | FLAT/HIGH/WEEKEND | 60 | +0.043 | -1.277 | [-1.644, -0.908] | +0.088 | THIN (under 100) |
| BTC | M5 | FLAT/LOW/WEEKDAY | 115 | +0.035 | -1.238 | [-1.667, -0.884] | -0.076 | n >= 100 |
| BTC | M5 | FLAT/LOW/WEEKEND | 44 | -0.021 | -2.690 | [-3.726, -1.522] | -0.266 | THIN (under 100) |
| BTC | M5 | UP/HIGH/WEEKDAY | 56 | -0.176 | -0.925 | [-1.269, -0.578] | -0.249 | THIN (under 100) |
| BTC | M5 | UP/HIGH/WEEKEND | 26 | -0.437 | -1.565 | [-2.165, -0.937] | -0.377 | THIN (under 100) |
| BTC | M5 | UP/LOW/WEEKDAY | 77 | -0.044 | -0.941 | [-1.314, -0.570] | -0.052 | THIN (under 100) |
| BTC | M5 | UP/LOW/WEEKEND | 29 | +0.436 | -1.396 | [-1.790, -0.857] | +0.192 | THIN (under 100) |
| BTC | M15 | DOWN/HIGH/WEEKDAY | 3 | -0.063 | -0.239 | — | -0.429 | CANNOT SEPARATE |
| BTC | M15 | DOWN/HIGH/WEEKEND | 1 | -0.522 | -0.654 | — | -0.640 | CANNOT SEPARATE |
| BTC | M15 | DOWN/LOW/WEEKDAY | 1 | +2.545 | +2.321 | — | +2.518 | CANNOT SEPARATE |
| BTC | M15 | FLAT/HIGH/WEEKDAY | 15 | -0.181 | -0.504 | — | -0.028 | CANNOT SEPARATE |
| BTC | M15 | FLAT/HIGH/WEEKEND | 5 | +0.733 | +0.171 | — | +0.614 | CANNOT SEPARATE |
| BTC | M15 | FLAT/LOW/WEEKDAY | 20 | -0.251 | -0.684 | [-1.220, -0.151] | -0.117 | THIN (under 100) |
| BTC | M15 | FLAT/LOW/WEEKEND | 3 | -0.258 | -0.740 | — | -0.120 | CANNOT SEPARATE |
| BTC | M15 | UP/HIGH/WEEKDAY | 7 | +0.409 | +0.169 | — | +0.390 | CANNOT SEPARATE |
| BTC | M15 | UP/HIGH/WEEKEND | 6 | +0.181 | -0.369 | — | +0.608 | CANNOT SEPARATE |
| BTC | M15 | UP/LOW/WEEKDAY | 9 | +0.446 | +0.152 | — | +0.480 | CANNOT SEPARATE |
| BTC | M15 | UP/LOW/WEEKEND | 3 | -1.000 | -1.746 | — | -1.103 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKDAY | 4 | +0.268 | +0.058 | — | +0.058 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKEND | 1 | -1.000 | -1.182 | — | -0.931 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKDAY | 1 | -1.000 | -1.088 | — | -0.465 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 5 | +0.027 | -0.149 | — | +0.012 | CANNOT SEPARATE |
| BTC | H1 | FLAT/LOW/WEEKDAY | 11 | -0.422 | -0.669 | — | -0.566 | CANNOT SEPARATE |
| BTC | H1 | FLAT/LOW/WEEKEND | 1 | -1.000 | -1.200 | — | -1.277 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKDAY | 3 | -0.685 | -0.787 | — | -0.862 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKEND | 1 | -1.000 | -1.302 | — | -0.657 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKDAY | 11 | -0.103 | -0.361 | — | -0.034 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKEND | 1 | +1.107 | +0.871 | — | +0.537 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKDAY | 1 | -1.000 | -1.052 | — | -0.654 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKDAY | 2 | +1.679 | +1.548 | — | +1.804 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKEND | 3 | -1.000 | -1.195 | — | -0.935 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKDAY | 1 | +0.532 | +0.507 | — | +0.712 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKEND | 1 | -1.000 | -1.146 | — | -0.424 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKDAY | 1 | +1.757 | +1.690 | — | +1.646 | CANNOT SEPARATE |
| ETH | M1 | DOWN/HIGH/WEEKDAY | 288 | +0.076 | -0.923 | [-1.127, -0.731] | +0.101 | n >= 100 |
| ETH | M1 | DOWN/HIGH/WEEKEND | 95 | +0.268 | -1.188 | [-1.582, -0.705] | +0.284 | THIN (under 100) |
| ETH | M1 | DOWN/LOW/WEEKDAY | 19 | -0.566 | -3.269 | — | -0.775 | CANNOT SEPARATE |
| ETH | M1 | DOWN/LOW/WEEKEND | 8 | -0.083 | -4.204 | — | -0.425 | CANNOT SEPARATE |
| ETH | M1 | FLAT/HIGH/WEEKDAY | 224 | +0.038 | -1.273 | [-1.496, -1.033] | -0.024 | n >= 100 |
| ETH | M1 | FLAT/HIGH/WEEKEND | 101 | +0.179 | -1.694 | [-2.156, -1.308] | +0.432 | n >= 100 |
| ETH | M1 | FLAT/LOW/WEEKDAY | 187 | +0.006 | -2.055 | [-2.697, -1.421] | -0.149 | n >= 100 |
| ETH | M1 | FLAT/LOW/WEEKEND | 76 | +0.097 | -2.775 | [-3.653, -2.014] | +1.034 | THIN (under 100) |
| ETH | M1 | UP/HIGH/WEEKDAY | 248 | +0.036 | -0.985 | [-1.212, -0.714] | +0.195 | n >= 100 |
| ETH | M1 | UP/HIGH/WEEKEND | 123 | +0.004 | -1.644 | [-2.121, -1.155] | +0.048 | n >= 100 |
| ETH | M1 | UP/LOW/WEEKDAY | 167 | -0.093 | -1.293 | [-1.593, -0.984] | -0.150 | n >= 100 |
| ETH | M1 | UP/LOW/WEEKEND | 79 | -0.168 | -1.770 | [-2.415, -1.241] | -0.201 | THIN (under 100) |
| ETH | M5 | DOWN/HIGH/WEEKDAY | 99 | +0.065 | -0.459 | [-0.764, -0.116] | +0.085 | THIN (under 100) |
| ETH | M5 | DOWN/HIGH/WEEKEND | 38 | +0.303 | -0.470 | [-0.844, -0.084] | +0.234 | THIN (under 100) |
| ETH | M5 | DOWN/LOW/WEEKDAY | 10 | -0.631 | -1.366 | — | -0.427 | CANNOT SEPARATE |
| ETH | M5 | DOWN/LOW/WEEKEND | 3 | +2.388 | +0.328 | — | +2.793 | CANNOT SEPARATE |
| ETH | M5 | FLAT/HIGH/WEEKDAY | 83 | -0.012 | -0.711 | [-1.013, -0.356] | -0.126 | THIN (under 100) |
| ETH | M5 | FLAT/HIGH/WEEKEND | 40 | -0.101 | -0.926 | [-1.358, -0.414] | -0.073 | THIN (under 100) |
| ETH | M5 | FLAT/LOW/WEEKDAY | 84 | +0.194 | -0.586 | [-0.889, -0.269] | +0.118 | THIN (under 100) |
| ETH | M5 | FLAT/LOW/WEEKEND | 28 | -0.011 | -1.307 | [-1.971, -0.538] | +0.151 | THIN (under 100) |
| ETH | M5 | UP/HIGH/WEEKDAY | 117 | -0.233 | -0.765 | [-0.926, -0.538] | -0.249 | n >= 100 |
| ETH | M5 | UP/HIGH/WEEKEND | 60 | -0.003 | -0.809 | [-1.113, -0.453] | +0.039 | THIN (under 100) |
| ETH | M5 | UP/LOW/WEEKDAY | 63 | +0.136 | -0.388 | [-0.903, +0.089] | +0.187 | THIN (under 100) |
| ETH | M5 | UP/LOW/WEEKEND | 18 | -0.269 | -1.186 | — | -0.498 | CANNOT SEPARATE |
| ETH | M15 | DOWN/HIGH/WEEKDAY | 27 | -0.137 | -0.420 | [-0.805, +0.015] | -0.117 | THIN (under 100) |
| ETH | M15 | DOWN/HIGH/WEEKEND | 9 | +0.153 | -0.422 | — | +0.198 | CANNOT SEPARATE |
| ETH | M15 | DOWN/LOW/WEEKDAY | 2 | +0.442 | +0.145 | — | +1.012 | CANNOT SEPARATE |
| ETH | M15 | DOWN/LOW/WEEKEND | 1 | +0.448 | +0.046 | — | +0.604 | CANNOT SEPARATE |
| ETH | M15 | FLAT/HIGH/WEEKDAY | 20 | -0.170 | -0.462 | [-0.873, +0.084] | -0.301 | THIN (under 100) |
| ETH | M15 | FLAT/HIGH/WEEKEND | 11 | +0.471 | +0.024 | — | +0.378 | CANNOT SEPARATE |
| ETH | M15 | FLAT/LOW/WEEKDAY | 23 | +0.118 | -0.308 | [-0.863, +0.253] | +0.187 | THIN (under 100) |
| ETH | M15 | FLAT/LOW/WEEKEND | 12 | -0.838 | -1.569 | — | -0.724 | CANNOT SEPARATE |
| ETH | M15 | UP/HIGH/WEEKDAY | 28 | -0.072 | -0.380 | [-0.768, +0.032] | -0.170 | THIN (under 100) |
| ETH | M15 | UP/HIGH/WEEKEND | 13 | -0.109 | -0.666 | — | -0.355 | CANNOT SEPARATE |
| ETH | M15 | UP/LOW/WEEKDAY | 23 | -0.222 | -0.487 | [-1.017, +0.028] | -0.223 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKEND | 12 | -0.673 | -1.082 | — | -0.397 | CANNOT SEPARATE |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 8 | +0.066 | -0.070 | — | +0.113 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 4 | -0.292 | -0.501 | — | -0.369 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKEND | 2 | -1.000 | -1.341 | — | -1.052 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKDAY | 5 | +0.634 | +0.475 | — | +0.322 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKEND | 1 | -1.000 | -1.118 | — | -1.495 | CANNOT SEPARATE |
| ETH | H1 | UP/HIGH/WEEKDAY | 11 | -0.406 | -0.525 | — | -0.521 | CANNOT SEPARATE |
| ETH | H1 | UP/HIGH/WEEKEND | 2 | -0.314 | -0.465 | — | -0.542 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKDAY | 2 | -1.000 | -1.178 | — | -0.744 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKEND | 2 | -1.000 | -1.287 | — | -0.043 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKDAY | 1 | -1.000 | -1.107 | — | -0.786 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKEND | 1 | +0.362 | +0.331 | — | +0.015 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKDAY | 1 | -1.000 | -1.095 | — | -0.667 | CANNOT SEPARATE |
| ETH | H4 | UP/HIGH/WEEKDAY | 1 | -1.000 | -1.046 | — | -1.267 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKEND | 1 | -0.166 | -0.216 | — | +0.766 | CANNOT SEPARATE |
| SOL | M1 | DOWN/HIGH/WEEKDAY | 259 | -0.008 | -0.813 | [-0.950, -0.682] | -0.010 | n >= 100 |
| SOL | M1 | DOWN/HIGH/WEEKEND | 117 | -0.045 | -1.439 | [-1.853, -0.963] | -0.145 | n >= 100 |
| SOL | M1 | DOWN/LOW/WEEKDAY | 115 | -0.077 | -1.233 | [-1.606, -0.844] | -0.178 | n >= 100 |
| SOL | M1 | DOWN/LOW/WEEKEND | 55 | +0.196 | -1.290 | [-1.535, -0.931] | +0.183 | THIN (under 100) |
| SOL | M1 | FLAT/HIGH/WEEKDAY | 126 | +0.148 | -0.641 | [-0.918, -0.384] | +0.089 | n >= 100 |
| SOL | M1 | FLAT/HIGH/WEEKEND | 55 | +0.465 | -0.840 | [-1.355, -0.410] | +0.299 | THIN (under 100) |
| SOL | M1 | FLAT/LOW/WEEKDAY | 214 | +0.067 | -1.067 | [-1.258, -0.870] | +0.000 | n >= 100 |
| SOL | M1 | FLAT/LOW/WEEKEND | 117 | -0.264 | -1.766 | [-2.094, -1.425] | -0.311 | n >= 100 |
| SOL | M1 | UP/HIGH/WEEKDAY | 243 | -0.047 | -0.695 | [-0.938, -0.413] | -0.045 | n >= 100 |
| SOL | M1 | UP/HIGH/WEEKEND | 86 | +0.115 | -0.889 | [-1.240, -0.535] | +0.014 | THIN (under 100) |
| SOL | M1 | UP/LOW/WEEKDAY | 472 | -0.015 | -1.010 | [-1.216, -0.794] | -0.023 | n >= 100 |
| SOL | M1 | UP/LOW/WEEKEND | 152 | +0.347 | -0.984 | [-1.482, -0.477] | +0.309 | n >= 100 |
| SOL | M5 | DOWN/HIGH/WEEKDAY | 39 | -0.021 | -0.352 | [-0.784, +0.134] | -0.015 | THIN (under 100) |
| SOL | M5 | DOWN/HIGH/WEEKEND | 20 | +0.102 | -0.450 | [-1.003, +0.227] | +0.010 | THIN (under 100) |
| SOL | M5 | DOWN/LOW/WEEKDAY | 18 | +0.015 | -0.300 | — | +0.021 | CANNOT SEPARATE |
| SOL | M5 | DOWN/LOW/WEEKEND | 2 | +0.025 | -0.495 | — | +0.156 | CANNOT SEPARATE |
| SOL | M5 | FLAT/HIGH/WEEKDAY | 22 | -0.252 | -0.535 | [-1.008, -0.122] | -0.116 | THIN (under 100) |
| SOL | M5 | FLAT/HIGH/WEEKEND | 5 | -0.632 | -1.036 | — | -0.523 | CANNOT SEPARATE |
| SOL | M5 | FLAT/LOW/WEEKDAY | 29 | -0.397 | -0.776 | [-1.141, -0.335] | -0.304 | THIN (under 100) |
| SOL | M5 | FLAT/LOW/WEEKEND | 20 | +0.284 | -0.446 | [-1.124, +0.474] | +0.254 | THIN (under 100) |
| SOL | M5 | UP/HIGH/WEEKDAY | 53 | -0.270 | -0.487 | [-0.814, -0.103] | -0.302 | THIN (under 100) |
| SOL | M5 | UP/HIGH/WEEKEND | 15 | +0.125 | -0.155 | — | +0.061 | CANNOT SEPARATE |
| SOL | M5 | UP/LOW/WEEKDAY | 58 | -0.146 | -0.447 | [-0.770, -0.131] | -0.061 | THIN (under 100) |
| SOL | M5 | UP/LOW/WEEKEND | 34 | +0.133 | -0.330 | [-0.713, +0.007] | +0.087 | THIN (under 100) |
| SOL | M15 | DOWN/HIGH/WEEKDAY | 32 | -0.010 | -0.212 | [-0.640, +0.219] | -0.013 | THIN (under 100) |
| SOL | M15 | DOWN/HIGH/WEEKEND | 10 | -0.501 | -0.881 | — | -0.488 | CANNOT SEPARATE |
| SOL | M15 | DOWN/LOW/WEEKDAY | 7 | -0.651 | -1.039 | — | -0.568 | CANNOT SEPARATE |
| SOL | M15 | DOWN/LOW/WEEKEND | 5 | -0.986 | -1.427 | — | -1.020 | CANNOT SEPARATE |
| SOL | M15 | FLAT/HIGH/WEEKDAY | 8 | +0.073 | -0.157 | — | +0.005 | CANNOT SEPARATE |
| SOL | M15 | FLAT/HIGH/WEEKEND | 1 | -1.000 | -1.274 | — | -1.353 | CANNOT SEPARATE |
| SOL | M15 | FLAT/LOW/WEEKDAY | 20 | -0.229 | -0.489 | [-0.893, +0.027] | -0.223 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKEND | 12 | -0.655 | -1.074 | — | -0.624 | CANNOT SEPARATE |
| SOL | M15 | UP/HIGH/WEEKDAY | 25 | -0.268 | -0.440 | [-0.858, +0.120] | -0.313 | THIN (under 100) |
| SOL | M15 | UP/HIGH/WEEKEND | 10 | +0.409 | +0.234 | — | +0.441 | CANNOT SEPARATE |
| SOL | M15 | UP/LOW/WEEKDAY | 47 | -0.011 | -0.247 | [-0.542, +0.058] | +0.049 | THIN (under 100) |
| SOL | M15 | UP/LOW/WEEKEND | 14 | +0.085 | -0.199 | — | -0.023 | CANNOT SEPARATE |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 9 | +0.037 | -0.050 | — | +0.164 | CANNOT SEPARATE |
| SOL | H1 | DOWN/HIGH/WEEKEND | 3 | +0.833 | +0.685 | — | +0.688 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKDAY | 6 | -0.571 | -0.718 | — | -0.681 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 5 | +0.998 | +0.900 | — | +1.268 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKDAY | 3 | +1.190 | +1.091 | — | +0.933 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKEND | 3 | -0.460 | -0.543 | — | -0.146 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKDAY | 8 | +0.504 | +0.443 | — | +0.397 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKEND | 2 | -0.394 | -0.473 | — | -0.174 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKDAY | 16 | -0.191 | -0.300 | — | -0.222 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKEND | 5 | -0.428 | -0.561 | — | -0.561 | CANNOT SEPARATE |
| SOL | H4 | DOWN/HIGH/WEEKDAY | 3 | +0.893 | +0.873 | — | +0.647 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKDAY | 1 | -1.000 | -1.056 | — | -0.820 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKDAY | 1 | +0.146 | +0.101 | — | +0.178 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKEND | 3 | -0.999 | -1.042 | — | -0.870 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKDAY | 3 | +1.497 | +1.448 | — | +1.525 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKEND | 1 | +0.768 | +0.726 | — | +0.466 | CANNOT SEPARATE |

## 6. Known limits

- The Terminal's own measured test of this detector ran on synthetic shapes, "not a market"; this is its first run on market bars.
- **Always late:** a pattern is detected `strength` bars after point 5 at the earliest; the report's entry is the close of that bar.
- A rare pattern: cells under 20 plans are CANNOT SEPARATE and cells under 100 are THIN; three strengths were tried, so the selected one is a best of 3 on TRAIN.
- The apex is a bar count from two lines through four pivots; a small change in a pivot moves the target (the 1-4 line at the apex) a long way.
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

| asset | tf | `strength` | n (VALIDATE) | verdict | flag | why | gross R: real vs random twins (diagnostic) |
|---|---|---|---|---|---|---|---|
| BTC | M1 | 8 | 2150 | **NOT WORTH THE COST** |  | gross mean R lower bound > 0 but net mean R at cost x1 <= 0 | not different from the twins' (+0.002 [-0.061, +0.068]) |
| BTC | M5 | 5 | 597 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.001 [-0.116, +0.135]) |
| BTC | M15 | 10 | 73 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.078 [-0.182, +0.360]) |
| BTC | H1 | 5 | 39 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.314 [-0.643, +0.061]) |
| BTC | H4 | 5 | 9 | **CANNOT SEPARATE** |  | n = 9 < 20 | not different from the twins' (+0.232 [-0.531, +0.996]) |
| ETH | M1 | 10 | 1615 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.027 [-0.048, +0.109]) |
| ETH | M5 | 5 | 643 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.018 [-0.131, +0.100]) |
| ETH | M15 | 5 | 181 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.131 [-0.304, +0.047]) |
| ETH | H1 | 5 | 37 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.295 [-0.720, +0.321]) |
| ETH | H4 | 5 | 5 | **CANNOT SEPARATE** |  | n = 5 < 20 | not different from the twins' (-0.394 [-1.018, +0.300]) |
| SOL | M1 | 8 | 2011 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.024 [-0.045, +0.098]) |
| SOL | M5 | 10 | 315 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.078 [-0.236, +0.081]) |
| SOL | M15 | 5 | 191 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | real gross BELOW the twins' (-0.149, upper bound -0.006) |
| SOL | H1 | 5 | 60 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.071 [-0.228, +0.356]) |
| SOL | H4 | 5 | 12 | **CANNOT SEPARATE** |  | n = 12 < 20 | not different from the twins' (+0.311 [-0.233, +0.903]) |

**Read NOT WORTH THE COST with the last column.** The label is the rule fixed beforehand (gross lower bound > 0, net ≤ 0). In 1 of the 1 such rows the real gross R is NOT above the gross R of the random twins: there the positive gross is shared by random plans of the same order type (the fill model: an order filled at exactly its trigger price; see `reports/fill_engine_null_check.md`) and is not an edge of the pattern. In the other 0 it is above the twins' by the amount shown; compare that amount with the mean cost in R in table 5.3b.

Chance alone at 5 % over 15 combinations: about 0.75 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
