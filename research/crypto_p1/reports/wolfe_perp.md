# Wolfe wave (plan 5.5) — P1 offline report — USD-M PERPETUAL

Generated 2026-12-26T17:56:44Z · version `p1-wolfe-perp-v1` · run wall-clock 29.3 s · market PERP · venue Binance · source data.binance.vision USD-M futures 1m klines + fundingRate.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/wolfe_perp.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 15 asset x timeframe combinations the PROVISIONAL verdicts are: CANNOT SEPARATE: 3, NOT ROBUST: 12. See section 7.

## 2. Required data source

Binance USD-M PERPETUAL 1m klines and the funding-rate history, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance's USD-M perpetual's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

Ported from the SignalMesh Terminal `studies.py` (`wolfe`, and the recording rule of `WolfeModule`, commit ae89d33); a test compares every recorded plan with the Terminal's own module.

- **Pattern:** five alternating confirmed pivots (a pivot is confirmed `strength` bars after it) meeting fixed inequalities (a falling wedge for a buy: 3 below 1, 5 below 3, 4 below 2 and above 1, line 2-4 steeper than line 1-3, point 5 within 15 % of the pattern height of line 1-3); the two lines must meet after point 5 and within 1 pattern length.
- **Plan:** entry = the close of the detecting bar; stop = point 5 ∓ 0.5 ATR(14, Wilder); TP1 / TP2 = the nearer / further of point 4 and the 1-4 line at the apex; the plan lives until one pattern length after the apex. Four points only = DEVELOPING: no levels, never recorded.
- **Not a setup, counted and left out:** a detection whose entry is not between its stop and TP1 (the Terminal's journal refuses it), and the first 120 bars of a run.
- **Entry judged here:** a MARKET fill at the OPEN of the first 1m bar after the detecting bar closed.
- **Tested family (plan 5.5, declared before any result):** strength 5, 8, 10 (10 is the Terminal's).

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL| − funding; cost = fee in (2 bps maker for a limit, 5 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `strength` | why |
|---|---|---|---|
| BTC | M1 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.97 |
| BTC | M5 | 10 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.80 |
| BTC | M15 | 10 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.29 |
| BTC | H1 | 5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.56 |
| BTC | H4 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | M1 | 10 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 3.99 |
| ETH | M5 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | M15 | 5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 2.11 |
| ETH | H1 | 5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.86 |
| ETH | H4 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | M1 | 5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.35 |
| SOL | M5 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | M15 | 5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.82 |
| SOL | H1 | 5 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | H4 | 5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.70 |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 3 (5, 8, 10); combinations (asset x timeframe) tested: 15; variant runs in total: 45. If nothing here had any edge, a 5 % test over 15 combinations would still pass about **0.75** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 5 | 4723 | 4 | 45.5 % | -0.008 [-0.047, +0.034] | -1.205 [-1.388, -1.041] | -2.402 [-2.756, -2.093] | -1.244 | +0.039 [-0.124, +0.186] | +0.94 |
| BTC | M1 | 8 **selected** | 3136 | 2 | 43.7 % | -0.040 [-0.090, +0.009] | -0.994 [-1.120, -0.886] | -1.948 [-2.182, -1.742] | -1.058 | +0.065 [-0.052, +0.171] | +1.97 |
| BTC | M1 | 10 | 2515 | 2 | 44.4 % | -0.008 [-0.068, +0.053] | -0.953 [-1.189, -0.779] | -1.898 [-2.365, -1.580] | -0.949 | -0.004 [-0.231, +0.154] | -0.06 |
| BTC | M5 | 5 | 869 | 0 | 44.3 % | -0.066 [-0.137, +0.004] | -0.506 [-0.594, -0.422] | -0.949 [-1.069, -0.826] | -0.427 | -0.080 [-0.164, +0.006] | -1.84 |
| BTC | M5 | 8 | 509 | 0 | 44.8 % | -0.016 [-0.130, +0.098] | -0.412 [-0.555, -0.281] | -0.809 [-1.002, -0.630] | -0.352 | -0.060 [-0.196, +0.082] | -0.89 |
| BTC | M5 | 10 **selected** | 429 | 0 | 47.8 % | +0.027 [-0.098, +0.157] | -0.296 [-0.435, -0.152] | -0.621 [-0.790, -0.450] | -0.353 | +0.057 [-0.077, +0.204] | +0.80 |
| BTC | M15 | 5 | 240 | 0 | 43.8 % | -0.127 [-0.277, +0.026] | -0.336 [-0.489, -0.186] | -0.549 [-0.711, -0.387] | -0.235 | -0.101 [-0.261, +0.061] | -1.23 |
| BTC | M15 | 8 | 183 | 0 | 45.9 % | -0.003 [-0.208, +0.214] | -0.179 [-0.391, +0.028] | -0.359 [-0.569, -0.119] | -0.206 | +0.027 [-0.191, +0.249] | +0.25 |
| BTC | M15 | 10 **selected** | 133 | 0 | 46.6 % | -0.013 [-0.206, +0.200] | -0.158 [-0.357, +0.064] | -0.308 [-0.531, -0.070] | -0.190 | +0.032 [-0.179, +0.274] | +0.29 |
| BTC | H1 | 5 **selected** | 65 | 0 | 55.4 % | +0.153 [-0.139, +0.453] | +0.079 [-0.211, +0.360] | -0.007 [-0.317, +0.296] | -0.159 | +0.238 [-0.043, +0.530] | +1.56 |
| BTC | H1 | 8 | 36 | 0 | 55.6 % | +0.117 [-0.295, +0.582] | +0.052 [-0.400, +0.543] | -0.028 [-0.442, +0.454] | -0.074 | +0.126 [-0.288, +0.622] | +0.55 |
| BTC | H1 | 10 | 27 | 0 | 44.4 % | -0.194 [-0.644, +0.355] | -0.258 [-0.717, +0.294] | -0.349 [-0.830, +0.228] | -0.032 | -0.226 [-0.712, +0.322] | -0.89 |
| BTC | H4 | 5 **selected** | 16 | 0 | 37.5 % | -0.021 [-0.551, +0.659] | -0.071 [-0.625, +0.672] | -0.119 [-0.708, +0.625] | -0.028 | -0.043 [-0.553, +0.635] | -0.15 |
| BTC | H4 | 8 | 15 | 0 | 53.3 % | +0.212 [-0.329, +0.822] | +0.175 [-0.357, +0.772] | +0.142 [-0.400, +0.794] | -0.150 | +0.325 [-0.221, +0.895] | +1.08 |
| BTC | H4 | 10 | 12 | 0 | 25.0 % | -0.484 [-0.863, +0.017] | -0.517 [-0.912, -0.012] | -0.574 [-0.994, -0.076] | -0.231 | -0.286 [-0.738, +0.116] | -1.31 |
| ETH | M1 | 5 | 4697 | 4 | 45.0 % | +0.017 [-0.015, +0.053] | -0.874 [-0.992, -0.765] | -1.766 [-1.990, -1.559] | -0.889 | +0.015 [-0.083, +0.110] | +0.51 |
| ETH | M1 | 8 | 3091 | 0 | 44.8 % | +0.044 [-0.011, +0.103] | -0.651 [-0.733, -0.572] | -1.347 [-1.483, -1.212] | -0.716 | +0.065 [-0.008, +0.137] | +2.20 |
| ETH | M1 | 10 **selected** | 2458 | 0 | 44.8 % | +0.090 [+0.019, +0.168] | -0.552 [-0.637, -0.466] | -1.195 [-1.340, -1.068] | -0.686 | +0.134 [+0.050, +0.223] | +3.99 |
| ETH | M5 | 5 **selected** | 888 | 1 | 43.8 % | -0.038 [-0.116, +0.047] | -0.354 [-0.441, -0.270] | -0.670 [-0.773, -0.562] | -0.316 | -0.038 [-0.130, +0.053] | -0.86 |
| ETH | M5 | 8 | 534 | 1 | 42.7 % | -0.079 [-0.184, +0.032] | -0.391 [-0.507, -0.276] | -0.705 [-0.863, -0.556] | -0.284 | -0.107 [-0.219, +0.009] | -1.88 |
| ETH | M5 | 10 | 406 | 0 | 42.1 % | -0.080 [-0.198, +0.044] | -0.355 [-0.480, -0.224] | -0.632 [-0.784, -0.468] | -0.281 | -0.074 [-0.202, +0.065] | -1.11 |
| ETH | M15 | 5 **selected** | 245 | 0 | 51.0 % | +0.163 [-0.004, +0.346] | +0.001 [-0.177, +0.180] | -0.162 [-0.346, +0.019] | -0.194 | +0.194 [+0.010, +0.379] | +2.11 |
| ETH | M15 | 8 | 165 | 0 | 47.9 % | +0.024 [-0.177, +0.232] | -0.087 [-0.297, +0.106] | -0.202 [-0.407, +0.007] | -0.162 | +0.074 [-0.158, +0.306] | +0.67 |
| ETH | M15 | 10 | 108 | 0 | 51.9 % | +0.340 [+0.017, +0.660] | +0.229 [-0.111, +0.552] | +0.116 [-0.217, +0.455] | -0.116 | +0.346 [+0.023, +0.683] | +2.09 |
| ETH | H1 | 5 **selected** | 70 | 0 | 52.9 % | +0.170 [-0.113, +0.490] | +0.095 [-0.193, +0.426] | +0.014 [-0.277, +0.332] | -0.049 | +0.144 [-0.150, +0.488] | +0.86 |
| ETH | H1 | 8 | 51 | 0 | 47.1 % | -0.066 [-0.391, +0.294] | -0.130 [-0.462, +0.253] | -0.200 [-0.532, +0.184] | -0.166 | +0.036 [-0.279, +0.363] | +0.21 |
| ETH | H1 | 10 | 38 | 0 | 44.7 % | -0.165 [-0.466, +0.191] | -0.213 [-0.525, +0.122] | -0.269 [-0.592, +0.058] | -0.078 | -0.135 [-0.455, +0.218] | -0.71 |
| ETH | H4 | 5 **selected** | 16 | 0 | 37.5 % | -0.366 [-0.842, +0.217] | -0.386 [-0.850, +0.201] | -0.432 [-0.917, +0.123] | +0.037 | -0.424 [-0.875, +0.106] | -1.61 |
| ETH | H4 | 8 | 9 | 0 | 44.4 % | -0.325 [-1.001, +0.683] | -0.329 [-1.040, +0.653] | -0.369 [-1.074, +0.611] | +0.058 | -0.387 [-1.350, +0.585] | -0.72 |
| ETH | H4 | 10 | 7 | 0 | 42.9 % | -0.625 [-1.000, +0.124] | -0.602 [-1.017, +0.158] | -0.634 [-1.054, +0.129] | -0.110 | -0.492 [-1.106, +0.330] | -1.20 |
| SOL | M1 | 5 **selected** | 4650 | 2 | 43.4 % | +0.032 [-0.014, +0.077] | -0.548 [-0.615, -0.481] | -1.127 [-1.233, -1.024] | -0.556 | +0.008 [-0.052, +0.072] | +0.35 |
| SOL | M1 | 8 | 3097 | 1 | 42.6 % | +0.021 [-0.036, +0.081] | -0.467 [-0.536, -0.398] | -0.953 [-1.048, -0.860] | -0.460 | -0.007 [-0.069, +0.060] | -0.24 |
| SOL | M1 | 10 | 2442 | 0 | 42.4 % | +0.007 [-0.056, +0.068] | -0.441 [-0.517, -0.365] | -0.887 [-0.990, -0.785] | -0.427 | -0.014 [-0.087, +0.063] | -0.43 |
| SOL | M5 | 5 **selected** | 910 | 0 | 41.9 % | -0.043 [-0.133, +0.043] | -0.264 [-0.350, -0.177] | -0.484 [-0.573, -0.390] | -0.225 | -0.039 [-0.126, +0.053] | -0.86 |
| SOL | M5 | 8 | 579 | 0 | 41.5 % | -0.039 [-0.142, +0.064] | -0.218 [-0.317, -0.108] | -0.396 [-0.497, -0.292] | -0.162 | -0.056 [-0.167, +0.048] | -1.03 |
| SOL | M5 | 10 | 450 | 0 | 38.2 % | -0.035 [-0.158, +0.098] | -0.204 [-0.335, -0.078] | -0.373 [-0.505, -0.239] | -0.172 | -0.032 [-0.167, +0.108] | -0.46 |
| SOL | M15 | 5 **selected** | 306 | 0 | 40.8 % | +0.106 [-0.053, +0.266] | -0.010 [-0.161, +0.156] | -0.125 [-0.286, +0.034] | -0.083 | +0.073 [-0.080, +0.245] | +0.82 |
| SOL | M15 | 8 | 201 | 0 | 43.3 % | -0.081 [-0.260, +0.113] | -0.169 [-0.351, +0.032] | -0.258 [-0.445, -0.062] | -0.078 | -0.091 [-0.263, +0.109] | -1.04 |
| SOL | M15 | 10 | 142 | 0 | 41.5 % | +0.005 [-0.223, +0.244] | -0.079 [-0.297, +0.166] | -0.163 [-0.386, +0.078] | -0.140 | +0.061 [-0.174, +0.332] | +0.47 |
| SOL | H1 | 5 **selected** | 63 | 0 | 34.9 % | -0.170 [-0.490, +0.199] | -0.217 [-0.528, +0.137] | -0.269 [-0.592, +0.104] | -0.066 | -0.151 [-0.485, +0.233] | -0.84 |
| SOL | H1 | 8 | 47 | 0 | 34.0 % | -0.389 [-0.613, -0.132] | -0.430 [-0.653, -0.167] | -0.474 [-0.718, -0.208] | -0.129 | -0.302 [-0.531, -0.054] | -2.44 |
| SOL | H1 | 10 | 29 | 0 | 34.5 % | -0.104 [-0.566, +0.476] | -0.137 [-0.599, +0.424] | -0.172 [-0.623, +0.351] | -0.025 | -0.112 [-0.621, +0.487] | -0.43 |
| SOL | H4 | 5 **selected** | 21 | 0 | 47.6 % | +0.245 [-0.352, +0.969] | +0.222 [-0.393, +1.002] | +0.196 [-0.390, +0.986] | -0.033 | +0.255 [-0.382, +1.104] | +0.70 |
| SOL | H4 | 8 | 12 | 0 | 50.0 % | -0.022 [-0.805, +0.924] | -0.050 [-0.836, +0.900] | -0.074 [-0.853, +0.925] | -0.059 | +0.010 [-0.640, +0.841] | +0.02 |
| SOL | H4 | 10 | 9 | 0 | 66.7 % | +0.346 [-0.469, +1.186] | +0.329 [-0.492, +1.257] | +0.311 [-0.503, +1.210] | +0.075 | +0.254 [-0.713, +1.222] | +0.49 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 8 | 2129 | 2 | 43.5 % | +0.049 [-0.008, +0.113] | -1.360 [-1.489, -1.239] | -2.770 [-3.028, -2.538] | -1.415 | +0.055 [-0.060, +0.164] | +1.18 |
| BTC | M5 | 10 | 271 | 0 | 38.4 % | -0.077 [-0.241, +0.112] | -0.569 [-0.737, -0.386] | -1.061 [-1.249, -0.869] | -0.486 | -0.083 [-0.248, +0.088] | -0.90 |
| BTC | M15 | 10 | 75 | 0 | 41.3 % | -0.052 [-0.310, +0.223] | -0.281 [-0.534, +0.000] | -0.514 [-0.769, -0.250] | -0.272 | -0.010 [-0.258, +0.284] | -0.07 |
| BTC | H1 | 5 | 33 | 0 | 39.4 % | -0.047 [-0.518, +0.522] | -0.167 [-0.641, +0.422] | -0.287 [-0.773, +0.307] | -0.135 | -0.032 [-0.532, +0.615] | -0.11 |
| BTC | H4 | 5 | 10 | 0 | 40.0 % | -0.251 [-0.814, +0.479] | -0.341 [-0.937, +0.413] | -0.424 [-1.053, +0.368] | -0.130 | -0.211 [-0.817, +0.549] | -0.56 |
| ETH | M1 | 10 | 1629 | 0 | 41.8 % | -0.027 [-0.095, +0.044] | -0.823 [-0.940, -0.720] | -1.620 [-1.810, -1.444] | -0.774 | -0.050 [-0.143, +0.046] | -1.24 |
| ETH | M5 | 5 | 633 | 0 | 41.7 % | -0.049 [-0.148, +0.056] | -0.441 [-0.555, -0.320] | -0.832 [-0.959, -0.699] | -0.378 | -0.063 [-0.170, +0.053] | -1.12 |
| ETH | M15 | 5 | 184 | 0 | 33.7 % | -0.248 [-0.414, -0.085] | -0.464 [-0.628, -0.302] | -0.683 [-0.855, -0.501] | -0.201 | -0.263 [-0.415, -0.095] | -3.02 |
| ETH | H1 | 5 | 35 | 0 | 28.6 % | -0.277 [-0.606, +0.153] | -0.372 [-0.707, +0.054] | -0.467 [-0.823, -0.016] | -0.111 | -0.261 [-0.630, +0.191] | -1.27 |
| ETH | H4 | 5 | 2 | 0 | 50.0 % | -0.325 [-1.000, +0.351] | -0.364 [-1.065, +0.338] | -0.404 [-1.131, +0.322] | +0.036 | -0.400 [-1.038, +0.239] | -0.63 |
| SOL | M1 | 5 | 3257 | 2 | 43.3 % | +0.003 [-0.043, +0.047] | -0.728 [-0.795, -0.665] | -1.459 [-1.563, -1.352] | -0.712 | -0.016 [-0.075, +0.040] | -0.58 |
| SOL | M5 | 5 | 606 | 0 | 39.8 % | -0.093 [-0.191, +0.012] | -0.389 [-0.493, -0.278] | -0.686 [-0.801, -0.565] | -0.286 | -0.103 [-0.209, +0.016] | -1.84 |
| SOL | M15 | 5 | 202 | 0 | 40.6 % | -0.129 [-0.263, +0.029] | -0.281 [-0.431, -0.121] | -0.434 [-0.589, -0.270] | -0.186 | -0.095 [-0.246, +0.054] | -1.17 |
| SOL | H1 | 5 | 57 | 0 | 42.1 % | -0.051 [-0.323, +0.230] | -0.113 [-0.398, +0.166] | -0.176 [-0.463, +0.111] | -0.105 | -0.008 [-0.287, +0.277] | -0.06 |
| SOL | H4 | 5 | 15 | 0 | 60.0 % | +0.194 [-0.336, +0.774] | +0.170 [-0.366, +0.708] | +0.144 [-0.381, +0.697] | +0.030 | +0.140 [-0.334, +0.646] | +0.52 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 3138 | 0 | 0 | 2 | 1715 | 989 | 432 | 0 | 0 | 0.598 | 2.97 |
| BTC | M1 | VALIDATE | 2132 | 0 | 0 | 2 | 1142 | 651 | 336 | 0 | 1 | 0.911 | 2.99 |
| BTC | M5 | TRAIN | 430 | 0 | 0 | 0 | 222 | 143 | 64 | 0 | 1 | 0.227 | 2.93 |
| BTC | M5 | VALIDATE | 271 | 0 | 0 | 0 | 157 | 68 | 46 | 0 | 0 | 0.374 | 3.01 |
| BTC | M15 | TRAIN | 133 | 0 | 0 | 0 | 69 | 48 | 16 | 0 | 0 | 0.099 | 2.84 |
| BTC | M15 | VALIDATE | 75 | 0 | 0 | 0 | 43 | 20 | 12 | 0 | 0 | 0.182 | 2.63 |
| BTC | H1 | TRAIN | 65 | 0 | 0 | 0 | 30 | 25 | 10 | 0 | 0 | 0.071 | 2.17 |
| BTC | H1 | VALIDATE | 33 | 0 | 0 | 0 | 19 | 11 | 3 | 0 | 0 | 0.107 | 2.23 |
| BTC | H4 | TRAIN | 16 | 0 | 0 | 0 | 9 | 5 | 2 | 0 | 0 | 0.039 | 2.37 |
| BTC | H4 | VALIDATE | 10 | 0 | 0 | 0 | 6 | 3 | 1 | 0 | 0 | 0.088 | 2.00 |
| ETH | M1 | TRAIN | 2458 | 0 | 0 | 0 | 1268 | 802 | 388 | 0 | 0 | 0.420 | 3.19 |
| ETH | M1 | VALIDATE | 1629 | 0 | 0 | 0 | 901 | 476 | 252 | 0 | 0 | 0.584 | 3.26 |
| ETH | M5 | TRAIN | 889 | 0 | 0 | 1 | 456 | 283 | 149 | 0 | 0 | 0.229 | 2.31 |
| ETH | M5 | VALIDATE | 633 | 0 | 0 | 0 | 349 | 184 | 100 | 0 | 0 | 0.293 | 2.28 |
| ETH | M15 | TRAIN | 246 | 0 | 0 | 0 | 117 | 84 | 44 | 0 | 1 | 0.133 | 2.26 |
| ETH | M15 | VALIDATE | 184 | 0 | 0 | 0 | 116 | 44 | 24 | 0 | 0 | 0.179 | 2.19 |
| ETH | H1 | TRAIN | 70 | 0 | 0 | 0 | 32 | 28 | 10 | 0 | 0 | 0.058 | 2.11 |
| ETH | H1 | VALIDATE | 36 | 0 | 0 | 0 | 21 | 8 | 6 | 0 | 1 | 0.083 | 2.16 |
| ETH | H4 | TRAIN | 16 | 0 | 0 | 0 | 11 | 4 | 1 | 0 | 0 | 0.026 | 1.94 |
| ETH | H4 | VALIDATE | 2 | 0 | 0 | 0 | 1 | 1 | 0 | 0 | 0 | 0.039 | 2.43 |
| SOL | M1 | TRAIN | 4652 | 0 | 0 | 2 | 2554 | 1418 | 678 | 0 | 0 | 0.427 | 2.21 |
| SOL | M1 | VALIDATE | 3259 | 0 | 0 | 2 | 1782 | 989 | 486 | 0 | 0 | 0.560 | 2.28 |
| SOL | M5 | TRAIN | 910 | 0 | 0 | 0 | 504 | 269 | 137 | 0 | 0 | 0.175 | 2.23 |
| SOL | M5 | VALIDATE | 607 | 0 | 0 | 0 | 334 | 175 | 97 | 0 | 1 | 0.240 | 2.32 |
| SOL | M15 | TRAIN | 306 | 0 | 0 | 0 | 162 | 99 | 45 | 0 | 0 | 0.094 | 2.19 |
| SOL | M15 | VALIDATE | 202 | 0 | 0 | 0 | 113 | 56 | 33 | 0 | 0 | 0.129 | 2.17 |
| SOL | H1 | TRAIN | 63 | 0 | 0 | 0 | 39 | 18 | 6 | 0 | 0 | 0.042 | 2.36 |
| SOL | H1 | VALIDATE | 57 | 0 | 0 | 0 | 27 | 18 | 12 | 0 | 0 | 0.050 | 2.32 |
| SOL | H4 | TRAIN | 21 | 0 | 0 | 0 | 11 | 10 | 0 | 0 | 0 | 0.020 | 2.01 |
| SOL | H4 | VALIDATE | 15 | 0 | 0 | 0 | 6 | 9 | 0 | 0 | 0 | 0.016 | 2.72 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 3136 | 2 | 0 | -0.040 | -0.040 | -0.040 | -0.994 | -0.994 | -0.994 |
| BTC | M1 | VALIDATE | 2129 | 2 | 0 | +0.049 | +0.049 | +0.048 | -1.360 | -1.360 | -1.361 |
| BTC | M5 | TRAIN | 429 | 0 | 0 | +0.027 | +0.027 | +0.027 | -0.296 | -0.296 | -0.296 |
| BTC | M5 | VALIDATE | 271 | 0 | 0 | -0.077 | -0.077 | -0.077 | -0.569 | -0.569 | -0.569 |
| BTC | M15 | TRAIN | 133 | 0 | 0 | -0.013 | -0.013 | -0.013 | -0.158 | -0.158 | -0.158 |
| BTC | M15 | VALIDATE | 75 | 0 | 0 | -0.052 | -0.052 | -0.052 | -0.281 | -0.281 | -0.281 |
| BTC | H1 | TRAIN | 65 | 0 | 0 | +0.153 | +0.153 | +0.153 | +0.079 | +0.079 | +0.079 |
| BTC | H1 | VALIDATE | 33 | 0 | 0 | -0.047 | -0.047 | -0.047 | -0.167 | -0.167 | -0.167 |
| BTC | H4 | TRAIN | 16 | 0 | 0 | -0.021 | -0.021 | -0.021 | -0.071 | -0.071 | -0.071 |
| BTC | H4 | VALIDATE | 10 | 0 | 0 | -0.251 | -0.251 | -0.251 | -0.341 | -0.341 | -0.341 |
| ETH | M1 | TRAIN | 2458 | 0 | 0 | +0.090 | +0.090 | +0.090 | -0.552 | -0.552 | -0.552 |
| ETH | M1 | VALIDATE | 1629 | 0 | 0 | -0.027 | -0.027 | -0.027 | -0.823 | -0.823 | -0.823 |
| ETH | M5 | TRAIN | 888 | 1 | 0 | -0.038 | -0.038 | -0.039 | -0.354 | -0.354 | -0.355 |
| ETH | M5 | VALIDATE | 633 | 0 | 0 | -0.049 | -0.049 | -0.049 | -0.441 | -0.441 | -0.441 |
| ETH | M15 | TRAIN | 245 | 0 | 0 | +0.163 | +0.163 | +0.163 | +0.001 | +0.001 | +0.001 |
| ETH | M15 | VALIDATE | 184 | 0 | 0 | -0.248 | -0.248 | -0.248 | -0.464 | -0.464 | -0.464 |
| ETH | H1 | TRAIN | 70 | 0 | 0 | +0.170 | +0.170 | +0.170 | +0.095 | +0.095 | +0.095 |
| ETH | H1 | VALIDATE | 35 | 0 | 0 | -0.277 | -0.277 | -0.277 | -0.372 | -0.372 | -0.372 |
| ETH | H4 | TRAIN | 16 | 0 | 0 | -0.366 | -0.366 | -0.366 | -0.386 | -0.386 | -0.386 |
| ETH | H4 | VALIDATE | 2 | 0 | 0 | -0.325 | -0.325 | -0.325 | -0.364 | -0.364 | -0.364 |
| SOL | M1 | TRAIN | 4650 | 2 | 0 | +0.032 | +0.032 | +0.032 | -0.548 | -0.548 | -0.548 |
| SOL | M1 | VALIDATE | 3257 | 2 | 0 | +0.003 | +0.003 | +0.002 | -0.728 | -0.728 | -0.729 |
| SOL | M5 | TRAIN | 910 | 0 | 0 | -0.043 | -0.043 | -0.043 | -0.264 | -0.264 | -0.264 |
| SOL | M5 | VALIDATE | 606 | 0 | 0 | -0.093 | -0.093 | -0.093 | -0.389 | -0.389 | -0.389 |
| SOL | M15 | TRAIN | 306 | 0 | 0 | +0.106 | +0.106 | +0.106 | -0.010 | -0.010 | -0.010 |
| SOL | M15 | VALIDATE | 202 | 0 | 0 | -0.129 | -0.129 | -0.129 | -0.281 | -0.281 | -0.281 |
| SOL | H1 | TRAIN | 63 | 0 | 0 | -0.170 | -0.170 | -0.170 | -0.217 | -0.217 | -0.217 |
| SOL | H1 | VALIDATE | 57 | 0 | 0 | -0.051 | -0.051 | -0.051 | -0.113 | -0.113 | -0.113 |
| SOL | H4 | TRAIN | 21 | 0 | 0 | +0.245 | +0.245 | +0.245 | +0.222 | +0.222 | +0.222 |
| SOL | H4 | VALIDATE | 15 | 0 | 0 | +0.194 | +0.194 | +0.194 | +0.170 | +0.170 | +0.170 |

### 5.3f Funding (selected variant): the holding cost inside net R

| asset | tf | segment | mean funding in R (+ = paid) | settlements per trade | trades that met a settlement |
|---|---|---|---|---|---|
| BTC | M1 | TRAIN | -0.0002 | 0.06 | 6.1 % |
| BTC | M1 | VALIDATE | -0.0004 | 0.06 | 6.4 % |
| BTC | M5 | TRAIN | -0.0012 | 0.38 | 35.9 % |
| BTC | M5 | VALIDATE | -0.0006 | 0.37 | 33.6 % |
| BTC | M15 | TRAIN | -0.0058 | 1.03 | 61.7 % |
| BTC | M15 | VALIDATE | -0.0034 | 1.15 | 58.7 % |
| BTC | H1 | TRAIN | -0.0113 | 2.42 | 81.5 % |
| BTC | H1 | VALIDATE | -0.0004 | 2.24 | 69.7 % |
| BTC | H4 | TRAIN | +0.0027 | 8.94 | 93.8 % |
| BTC | H4 | VALIDATE | +0.0061 | 4.90 | 80.0 % |
| ETH | M1 | TRAIN | -0.0007 | 0.08 | 7.9 % |
| ETH | M1 | VALIDATE | -0.0003 | 0.08 | 8.4 % |
| ETH | M5 | TRAIN | -0.0000 | 0.21 | 20.6 % |
| ETH | M5 | VALIDATE | +0.0002 | 0.18 | 18.0 % |
| ETH | M15 | TRAIN | -0.0000 | 0.69 | 53.1 % |
| ETH | M15 | VALIDATE | -0.0025 | 0.53 | 43.5 % |
| ETH | H1 | TRAIN | -0.0074 | 2.47 | 82.9 % |
| ETH | H1 | VALIDATE | +0.0008 | 2.17 | 71.4 % |
| ETH | H4 | TRAIN | -0.0260 | 9.38 | 100.0 % |
| ETH | H4 | VALIDATE | -0.0014 | 1.50 | 100.0 % |
| SOL | M1 | TRAIN | +0.0009 | 0.04 | 4.5 % |
| SOL | M1 | VALIDATE | +0.0002 | 0.05 | 4.8 % |
| SOL | M5 | TRAIN | +0.0017 | 0.20 | 20.3 % |
| SOL | M5 | VALIDATE | -0.0002 | 0.20 | 19.8 % |
| SOL | M15 | TRAIN | +0.0008 | 0.62 | 47.4 % |
| SOL | M15 | VALIDATE | -0.0007 | 0.67 | 50.0 % |
| SOL | H1 | TRAIN | -0.0038 | 1.86 | 65.1 % |
| SOL | H1 | VALIDATE | -0.0012 | 2.70 | 75.4 % |
| SOL | H4 | TRAIN | -0.0035 | 7.19 | 95.2 % |
| SOL | H4 | VALIDATE | -0.0020 | 7.87 | 93.3 % |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | -0.040 | +0.019 | -0.059 [-0.111, -0.008] | +0.954 | +1.077 |
| BTC | M1 | VALIDATE | +0.049 | +0.021 | +0.028 [-0.029, +0.089] | +1.409 | +1.437 |
| BTC | M5 | TRAIN | +0.027 | -0.005 | +0.032 [-0.096, +0.166] | +0.324 | +0.348 |
| BTC | M5 | VALIDATE | -0.077 | -0.006 | -0.072 [-0.239, +0.099] | +0.492 | +0.480 |
| BTC | M15 | TRAIN | -0.013 | -0.027 | +0.014 [-0.202, +0.249] | +0.145 | +0.163 |
| BTC | M15 | VALIDATE | -0.052 | -0.022 | -0.030 [-0.288, +0.261] | +0.230 | +0.250 |
| BTC | H1 | TRAIN | +0.153 | -0.071 | +0.225 [-0.061, +0.511] | +0.074 | +0.087 |
| BTC | H1 | VALIDATE | -0.047 | -0.007 | -0.041 [-0.562, +0.623] | +0.120 | +0.128 |
| BTC | H4 | TRAIN | -0.021 | +0.015 | -0.036 [-0.531, +0.598] | +0.050 | +0.043 |
| BTC | H4 | VALIDATE | -0.251 | -0.069 | -0.182 [-0.795, +0.613] | +0.090 | +0.061 |
| ETH | M1 | TRAIN | +0.090 | +0.001 | +0.089 [+0.016, +0.167] | +0.642 | +0.687 |
| ETH | M1 | VALIDATE | -0.027 | +0.015 | -0.042 [-0.111, +0.029] | +0.796 | +0.789 |
| ETH | M5 | TRAIN | -0.038 | +0.003 | -0.041 [-0.126, +0.043] | +0.316 | +0.319 |
| ETH | M5 | VALIDATE | -0.049 | +0.012 | -0.061 [-0.166, +0.049] | +0.391 | +0.390 |
| ETH | M15 | TRAIN | +0.163 | -0.025 | +0.188 [+0.009, +0.363] | +0.162 | +0.169 |
| ETH | M15 | VALIDATE | -0.248 | +0.007 | -0.256 [-0.418, -0.085] | +0.216 | +0.208 |
| ETH | H1 | TRAIN | +0.170 | +0.026 | +0.144 [-0.158, +0.475] | +0.074 | +0.075 |
| ETH | H1 | VALIDATE | -0.277 | -0.018 | -0.258 [-0.613, +0.190] | +0.095 | +0.093 |
| ETH | H4 | TRAIN | -0.366 | +0.067 | -0.433 [-0.884, +0.097] | +0.020 | +0.029 |
| ETH | H4 | VALIDATE | -0.325 | +0.069 | -0.393 [-1.022, +0.235] | +0.039 | +0.033 |
| SOL | M1 | TRAIN | +0.032 | +0.020 | +0.012 [-0.031, +0.057] | +0.580 | +0.577 |
| SOL | M1 | VALIDATE | +0.003 | -0.001 | +0.003 [-0.042, +0.048] | +0.731 | +0.712 |
| SOL | M5 | TRAIN | -0.043 | -0.004 | -0.039 [-0.125, +0.052] | +0.221 | +0.221 |
| SOL | M5 | VALIDATE | -0.093 | -0.008 | -0.085 [-0.190, +0.028] | +0.296 | +0.279 |
| SOL | M15 | TRAIN | +0.106 | +0.039 | +0.067 [-0.096, +0.230] | +0.116 | +0.122 |
| SOL | M15 | VALIDATE | -0.129 | -0.034 | -0.094 [-0.234, +0.046] | +0.152 | +0.152 |
| SOL | H1 | TRAIN | -0.170 | -0.017 | -0.153 [-0.494, +0.220] | +0.047 | +0.049 |
| SOL | H1 | VALIDATE | -0.051 | -0.038 | -0.013 [-0.296, +0.263] | +0.062 | +0.067 |
| SOL | H4 | TRAIN | +0.245 | -0.010 | +0.256 [-0.384, +1.075] | +0.023 | +0.022 |
| SOL | H4 | VALIDATE | +0.194 | +0.055 | +0.139 [-0.371, +0.624] | +0.024 | +0.025 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ |
|---|---|---|---|---|---|
| BTC | M1 | 30000 | 5000 | 74 | 0 |
| BTC | M5 | 30000 | 5000 | 41 | 0 |
| BTC | M15 | 30000 | 5000 | 53 | 0 |
| BTC | H1 | 13140 | 5000 | 39 | 0 |
| BTC | H4 | 3285 | 3285 | 9 | 0 |
| ETH | M1 | 30000 | 5000 | 69 | 0 |
| ETH | M5 | 30000 | 5000 | 106 | 0 |
| ETH | M15 | 30000 | 5000 | 85 | 0 |
| ETH | H1 | 13140 | 5000 | 39 | 0 |
| ETH | H4 | 3285 | 3285 | 7 | 0 |
| SOL | M1 | 30000 | 5000 | 80 | 0 |
| SOL | M5 | 30000 | 5000 | 97 | 0 |
| SOL | M15 | 25426 | 5000 | 86 | 0 |
| SOL | H1 | 6356 | 5000 | 21 | 0 |
| SOL | H4 | 1589 | 1589 | 2 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | M1 | DOWN/HIGH/WEEKDAY | 89 | +0.232 | -0.499 | [-0.779, -0.146] | +0.307 | THIN (under 100) |
| BTC | M1 | DOWN/HIGH/WEEKEND | 54 | +0.077 | -1.256 | [-1.805, -0.751] | +0.322 | THIN (under 100) |
| BTC | M1 | DOWN/LOW/WEEKDAY | 46 | -0.254 | -1.952 | [-3.467, -0.611] | -0.442 | THIN (under 100) |
| BTC | M1 | DOWN/LOW/WEEKEND | 5 | +0.173 | -1.637 | — | +0.783 | CANNOT SEPARATE |
| BTC | M1 | FLAT/HIGH/WEEKDAY | 441 | -0.006 | -0.972 | [-1.136, -0.812] | -0.037 | n >= 100 |
| BTC | M1 | FLAT/HIGH/WEEKEND | 173 | -0.025 | -1.650 | [-1.966, -1.327] | -0.034 | n >= 100 |
| BTC | M1 | FLAT/LOW/WEEKDAY | 442 | +0.120 | -1.360 | [-1.593, -1.124] | +0.094 | n >= 100 |
| BTC | M1 | FLAT/LOW/WEEKEND | 176 | -0.094 | -2.809 | [-3.605, -2.168] | +0.038 | n >= 100 |
| BTC | M1 | UP/HIGH/WEEKDAY | 231 | +0.013 | -0.899 | [-1.139, -0.653] | +0.106 | n >= 100 |
| BTC | M1 | UP/HIGH/WEEKEND | 105 | +0.171 | -1.388 | [-1.692, -1.059] | +0.238 | n >= 100 |
| BTC | M1 | UP/LOW/WEEKDAY | 279 | +0.123 | -1.176 | [-1.427, -0.922] | +0.072 | n >= 100 |
| BTC | M1 | UP/LOW/WEEKEND | 88 | +0.060 | -2.216 | [-2.965, -1.479] | -0.075 | THIN (under 100) |
| BTC | M5 | DOWN/HIGH/WEEKDAY | 9 | -0.256 | -0.499 | — | -0.223 | CANNOT SEPARATE |
| BTC | M5 | DOWN/HIGH/WEEKEND | 7 | +0.542 | -0.067 | — | +0.432 | CANNOT SEPARATE |
| BTC | M5 | DOWN/LOW/WEEKDAY | 8 | -0.218 | -0.729 | — | -0.477 | CANNOT SEPARATE |
| BTC | M5 | DOWN/LOW/WEEKEND | 2 | -1.000 | -1.788 | — | -1.233 | CANNOT SEPARATE |
| BTC | M5 | FLAT/HIGH/WEEKDAY | 45 | +0.024 | -0.366 | [-0.854, +0.197] | +0.077 | THIN (under 100) |
| BTC | M5 | FLAT/HIGH/WEEKEND | 25 | -0.216 | -0.614 | [-1.112, -0.117] | -0.140 | THIN (under 100) |
| BTC | M5 | FLAT/LOW/WEEKDAY | 52 | -0.168 | -0.639 | [-1.021, -0.216] | -0.128 | THIN (under 100) |
| BTC | M5 | FLAT/LOW/WEEKEND | 31 | +0.217 | -0.641 | [-1.113, -0.077] | +0.230 | THIN (under 100) |
| BTC | M5 | UP/HIGH/WEEKDAY | 30 | -0.085 | -0.409 | [-0.770, -0.012] | -0.095 | THIN (under 100) |
| BTC | M5 | UP/HIGH/WEEKEND | 14 | -0.783 | -1.422 | — | -1.004 | CANNOT SEPARATE |
| BTC | M5 | UP/LOW/WEEKDAY | 36 | +0.066 | -0.388 | [-0.916, +0.265] | +0.015 | THIN (under 100) |
| BTC | M5 | UP/LOW/WEEKEND | 12 | -0.104 | -0.734 | — | -0.103 | CANNOT SEPARATE |
| BTC | M15 | DOWN/HIGH/WEEKDAY | 3 | +0.230 | +0.118 | — | -0.040 | CANNOT SEPARATE |
| BTC | M15 | DOWN/HIGH/WEEKEND | 1 | -0.518 | -0.606 | — | -0.056 | CANNOT SEPARATE |
| BTC | M15 | DOWN/LOW/WEEKDAY | 1 | +2.701 | +2.588 | — | +3.359 | CANNOT SEPARATE |
| BTC | M15 | FLAT/HIGH/WEEKDAY | 15 | -0.189 | -0.352 | — | -0.122 | CANNOT SEPARATE |
| BTC | M15 | FLAT/HIGH/WEEKEND | 7 | +0.559 | +0.237 | — | +0.750 | CANNOT SEPARATE |
| BTC | M15 | FLAT/LOW/WEEKDAY | 20 | -0.499 | -0.761 | [-1.141, -0.321] | -0.610 | THIN (under 100) |
| BTC | M15 | FLAT/LOW/WEEKEND | 6 | -0.097 | -0.384 | — | +0.078 | CANNOT SEPARATE |
| BTC | M15 | UP/HIGH/WEEKDAY | 8 | +0.245 | +0.049 | — | +0.353 | CANNOT SEPARATE |
| BTC | M15 | UP/HIGH/WEEKEND | 5 | +0.458 | +0.244 | — | +0.602 | CANNOT SEPARATE |
| BTC | M15 | UP/LOW/WEEKDAY | 7 | +0.064 | -0.127 | — | +0.151 | CANNOT SEPARATE |
| BTC | M15 | UP/LOW/WEEKEND | 2 | -1.000 | -1.514 | — | -1.242 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKDAY | 3 | +0.367 | +0.290 | — | +0.089 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKEND | 1 | -1.000 | -1.105 | — | -0.712 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKDAY | 1 | -1.000 | -1.058 | — | -0.432 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 7 | +1.076 | +0.964 | — | +1.157 | CANNOT SEPARATE |
| BTC | H1 | FLAT/LOW/WEEKDAY | 8 | -0.813 | -0.973 | — | -0.868 | CANNOT SEPARATE |
| BTC | H1 | FLAT/LOW/WEEKEND | 1 | -1.000 | -1.128 | — | -1.224 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKDAY | 2 | -1.000 | -1.016 | — | -0.716 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKEND | 1 | -1.001 | -1.343 | — | -0.126 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKDAY | 8 | +0.160 | +0.051 | — | +0.076 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKEND | 1 | +1.026 | +0.900 | — | +0.826 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKDAY | 1 | -1.000 | -1.024 | — | -0.689 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKDAY | 1 | -0.069 | -0.169 | — | -0.194 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKEND | 3 | -1.000 | -1.111 | — | -0.543 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKDAY | 1 | +0.540 | +0.506 | — | +0.481 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKEND | 1 | -1.000 | -1.086 | — | -1.688 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKDAY | 1 | +1.740 | +1.717 | — | +2.035 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKEND | 2 | +0.140 | -0.009 | — | -0.212 | CANNOT SEPARATE |
| ETH | M1 | DOWN/HIGH/WEEKDAY | 278 | +0.028 | -0.556 | [-0.756, -0.361] | +0.000 | n >= 100 |
| ETH | M1 | DOWN/HIGH/WEEKEND | 97 | +0.016 | -0.756 | [-1.060, -0.423] | +0.001 | THIN (under 100) |
| ETH | M1 | DOWN/LOW/WEEKDAY | 24 | -0.301 | -1.641 | [-2.003, -1.135] | -0.197 | THIN (under 100) |
| ETH | M1 | DOWN/LOW/WEEKEND | 13 | +1.326 | -2.814 | — | -0.331 | CANNOT SEPARATE |
| ETH | M1 | FLAT/HIGH/WEEKDAY | 217 | -0.049 | -0.704 | [-0.907, -0.508] | -0.122 | n >= 100 |
| ETH | M1 | FLAT/HIGH/WEEKEND | 104 | -0.087 | -1.063 | [-1.392, -0.737] | -0.083 | n >= 100 |
| ETH | M1 | FLAT/LOW/WEEKDAY | 177 | -0.077 | -1.062 | [-1.411, -0.755] | -0.085 | n >= 100 |
| ETH | M1 | FLAT/LOW/WEEKEND | 74 | +0.114 | -1.307 | [-2.038, -0.756] | +0.312 | THIN (under 100) |
| ETH | M1 | UP/HIGH/WEEKDAY | 270 | +0.087 | -0.482 | [-0.687, -0.246] | +0.136 | n >= 100 |
| ETH | M1 | UP/HIGH/WEEKEND | 135 | -0.057 | -0.980 | [-1.379, -0.563] | -0.056 | n >= 100 |
| ETH | M1 | UP/LOW/WEEKDAY | 163 | -0.207 | -0.868 | [-1.045, -0.689] | -0.322 | n >= 100 |
| ETH | M1 | UP/LOW/WEEKEND | 77 | -0.273 | -1.110 | [-1.438, -0.812] | -0.278 | THIN (under 100) |
| ETH | M5 | DOWN/HIGH/WEEKDAY | 106 | +0.021 | -0.301 | [-0.576, +0.027] | +0.012 | n >= 100 |
| ETH | M5 | DOWN/HIGH/WEEKEND | 38 | +0.458 | +0.054 | [-0.308, +0.432] | +0.480 | THIN (under 100) |
| ETH | M5 | DOWN/LOW/WEEKDAY | 9 | -0.748 | -1.387 | — | -0.824 | CANNOT SEPARATE |
| ETH | M5 | DOWN/LOW/WEEKEND | 4 | +0.805 | +0.098 | — | +1.146 | CANNOT SEPARATE |
| ETH | M5 | FLAT/HIGH/WEEKDAY | 84 | -0.061 | -0.440 | [-0.755, -0.061] | -0.072 | THIN (under 100) |
| ETH | M5 | FLAT/HIGH/WEEKEND | 34 | -0.127 | -0.618 | [-1.088, -0.094] | -0.031 | THIN (under 100) |
| ETH | M5 | FLAT/LOW/WEEKDAY | 80 | -0.034 | -0.451 | [-0.732, -0.167] | -0.096 | THIN (under 100) |
| ETH | M5 | FLAT/LOW/WEEKEND | 18 | -0.176 | -0.829 | — | -0.152 | CANNOT SEPARATE |
| ETH | M5 | UP/HIGH/WEEKDAY | 112 | -0.193 | -0.520 | [-0.717, -0.293] | -0.220 | n >= 100 |
| ETH | M5 | UP/HIGH/WEEKEND | 66 | -0.097 | -0.622 | [-0.985, -0.243] | -0.161 | THIN (under 100) |
| ETH | M5 | UP/LOW/WEEKDAY | 63 | +0.021 | -0.234 | [-0.593, +0.130] | +0.033 | THIN (under 100) |
| ETH | M5 | UP/LOW/WEEKEND | 19 | -0.271 | -0.731 | — | -0.291 | CANNOT SEPARATE |
| ETH | M15 | DOWN/HIGH/WEEKDAY | 26 | -0.208 | -0.387 | [-0.762, +0.110] | -0.272 | THIN (under 100) |
| ETH | M15 | DOWN/HIGH/WEEKEND | 11 | -0.235 | -0.573 | — | -0.422 | CANNOT SEPARATE |
| ETH | M15 | DOWN/LOW/WEEKDAY | 2 | +0.423 | +0.270 | — | +0.801 | CANNOT SEPARATE |
| ETH | M15 | FLAT/HIGH/WEEKDAY | 19 | -0.271 | -0.439 | — | -0.343 | CANNOT SEPARATE |
| ETH | M15 | FLAT/HIGH/WEEKEND | 9 | +0.691 | +0.456 | — | +0.650 | CANNOT SEPARATE |
| ETH | M15 | FLAT/LOW/WEEKDAY | 25 | -0.026 | -0.246 | [-0.708, +0.248] | +0.042 | THIN (under 100) |
| ETH | M15 | FLAT/LOW/WEEKEND | 16 | -0.509 | -0.880 | — | -0.383 | CANNOT SEPARATE |
| ETH | M15 | UP/HIGH/WEEKDAY | 32 | -0.223 | -0.397 | [-0.755, +0.049] | -0.247 | THIN (under 100) |
| ETH | M15 | UP/HIGH/WEEKEND | 12 | -0.299 | -0.603 | — | -0.251 | CANNOT SEPARATE |
| ETH | M15 | UP/LOW/WEEKDAY | 23 | -0.513 | -0.654 | [-0.941, -0.395] | -0.621 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKEND | 9 | -0.926 | -1.127 | — | -0.826 | CANNOT SEPARATE |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 7 | +0.398 | +0.336 | — | +0.309 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 3 | -0.517 | -0.650 | — | -0.548 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKEND | 1 | -1.000 | -1.123 | — | -1.646 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKDAY | 6 | -0.573 | -0.713 | — | -0.565 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKEND | 1 | -1.000 | -1.083 | — | -1.401 | CANNOT SEPARATE |
| ETH | H1 | UP/HIGH/WEEKDAY | 10 | -0.152 | -0.219 | — | -0.162 | CANNOT SEPARATE |
| ETH | H1 | UP/HIGH/WEEKEND | 2 | +0.525 | +0.426 | — | +0.863 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKDAY | 2 | -1.000 | -1.098 | — | -0.541 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKEND | 3 | -1.000 | -1.133 | — | -0.743 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKDAY | 1 | -1.000 | -1.065 | — | -1.038 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKEND | 1 | +0.351 | +0.338 | — | +0.239 | CANNOT SEPARATE |
| SOL | M1 | DOWN/HIGH/WEEKDAY | 407 | +0.039 | -0.517 | [-0.673, -0.360] | +0.043 | n >= 100 |
| SOL | M1 | DOWN/HIGH/WEEKEND | 181 | -0.176 | -1.010 | [-1.288, -0.705] | -0.236 | n >= 100 |
| SOL | M1 | DOWN/LOW/WEEKDAY | 213 | +0.076 | -0.733 | [-0.930, -0.507] | +0.039 | n >= 100 |
| SOL | M1 | DOWN/LOW/WEEKEND | 86 | +0.055 | -1.225 | [-1.691, -0.838] | -0.141 | THIN (under 100) |
| SOL | M1 | FLAT/HIGH/WEEKDAY | 203 | -0.008 | -0.619 | [-0.756, -0.440] | -0.005 | n >= 100 |
| SOL | M1 | FLAT/HIGH/WEEKEND | 100 | +0.091 | -0.717 | [-1.047, -0.359] | +0.083 | n >= 100 |
| SOL | M1 | FLAT/LOW/WEEKDAY | 368 | -0.045 | -0.877 | [-1.045, -0.707] | -0.083 | n >= 100 |
| SOL | M1 | FLAT/LOW/WEEKEND | 149 | -0.002 | -1.137 | [-1.488, -0.724] | -0.017 | n >= 100 |
| SOL | M1 | UP/HIGH/WEEKDAY | 358 | -0.094 | -0.595 | [-0.766, -0.438] | -0.118 | n >= 100 |
| SOL | M1 | UP/HIGH/WEEKEND | 139 | +0.034 | -0.601 | [-0.869, -0.362] | +0.043 | n >= 100 |
| SOL | M1 | UP/LOW/WEEKDAY | 766 | +0.070 | -0.595 | [-0.699, -0.495] | +0.073 | n >= 100 |
| SOL | M1 | UP/LOW/WEEKEND | 287 | -0.039 | -0.960 | [-1.165, -0.762] | -0.060 | n >= 100 |
| SOL | M5 | DOWN/HIGH/WEEKDAY | 74 | -0.171 | -0.421 | [-0.673, -0.174] | -0.187 | THIN (under 100) |
| SOL | M5 | DOWN/HIGH/WEEKEND | 41 | +0.119 | -0.255 | [-0.668, +0.282] | +0.067 | THIN (under 100) |
| SOL | M5 | DOWN/LOW/WEEKDAY | 37 | +0.088 | -0.158 | [-0.504, +0.144] | +0.154 | THIN (under 100) |
| SOL | M5 | DOWN/LOW/WEEKEND | 17 | -0.380 | -0.916 | — | -0.515 | CANNOT SEPARATE |
| SOL | M5 | FLAT/HIGH/WEEKDAY | 39 | +0.324 | +0.112 | [-0.233, +0.494] | +0.465 | THIN (under 100) |
| SOL | M5 | FLAT/HIGH/WEEKEND | 6 | +0.161 | -0.260 | — | -0.014 | CANNOT SEPARATE |
| SOL | M5 | FLAT/LOW/WEEKDAY | 68 | -0.375 | -0.725 | [-0.936, -0.500] | -0.391 | THIN (under 100) |
| SOL | M5 | FLAT/LOW/WEEKEND | 35 | +0.113 | -0.228 | [-0.722, +0.328] | +0.202 | THIN (under 100) |
| SOL | M5 | UP/HIGH/WEEKDAY | 60 | -0.377 | -0.590 | [-0.840, -0.329] | -0.439 | THIN (under 100) |
| SOL | M5 | UP/HIGH/WEEKEND | 33 | -0.034 | -0.244 | [-0.702, +0.146] | -0.019 | THIN (under 100) |
| SOL | M5 | UP/LOW/WEEKDAY | 156 | -0.154 | -0.442 | [-0.663, -0.186] | -0.178 | n >= 100 |
| SOL | M5 | UP/LOW/WEEKEND | 40 | +0.266 | -0.145 | [-0.653, +0.484] | +0.201 | THIN (under 100) |
| SOL | M15 | DOWN/HIGH/WEEKDAY | 29 | +0.145 | +0.002 | [-0.544, +0.577] | +0.203 | THIN (under 100) |
| SOL | M15 | DOWN/HIGH/WEEKEND | 11 | -0.549 | -0.793 | — | -0.641 | CANNOT SEPARATE |
| SOL | M15 | DOWN/LOW/WEEKDAY | 8 | -0.495 | -0.716 | — | -0.435 | CANNOT SEPARATE |
| SOL | M15 | DOWN/LOW/WEEKEND | 3 | -1.001 | -1.229 | — | -0.765 | CANNOT SEPARATE |
| SOL | M15 | FLAT/HIGH/WEEKDAY | 9 | -0.341 | -0.475 | — | -0.376 | CANNOT SEPARATE |
| SOL | M15 | FLAT/HIGH/WEEKEND | 5 | -0.740 | -0.938 | — | -0.656 | CANNOT SEPARATE |
| SOL | M15 | FLAT/LOW/WEEKDAY | 20 | -0.176 | -0.341 | [-0.736, +0.043] | -0.147 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKEND | 9 | -0.748 | -0.994 | — | -0.504 | CANNOT SEPARATE |
| SOL | M15 | UP/HIGH/WEEKDAY | 31 | -0.152 | -0.248 | [-0.631, +0.181] | -0.090 | THIN (under 100) |
| SOL | M15 | UP/HIGH/WEEKEND | 13 | +0.380 | +0.246 | — | +0.511 | CANNOT SEPARATE |
| SOL | M15 | UP/LOW/WEEKDAY | 52 | -0.005 | -0.140 | [-0.404, +0.153] | -0.020 | THIN (under 100) |
| SOL | M15 | UP/LOW/WEEKEND | 12 | -0.011 | -0.179 | — | -0.074 | CANNOT SEPARATE |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 7 | +0.183 | +0.139 | — | +0.193 | CANNOT SEPARATE |
| SOL | H1 | DOWN/HIGH/WEEKEND | 2 | +0.414 | +0.356 | — | +0.141 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKDAY | 6 | -0.556 | -0.652 | — | -0.322 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 5 | +0.878 | +0.824 | — | +1.009 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKEND | 1 | -0.998 | -1.049 | — | -0.871 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKDAY | 3 | +1.136 | +1.083 | — | +1.080 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKEND | 2 | -1.000 | -1.054 | — | -0.724 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKDAY | 6 | -0.058 | -0.106 | — | +0.027 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKEND | 3 | +0.184 | +0.150 | — | +0.210 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKDAY | 17 | -0.267 | -0.329 | — | -0.246 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKEND | 5 | -0.430 | -0.529 | — | -0.547 | CANNOT SEPARATE |
| SOL | H4 | DOWN/HIGH/WEEKDAY | 3 | +0.821 | +0.808 | — | +0.658 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKDAY | 1 | -1.000 | -1.014 | — | -0.970 | CANNOT SEPARATE |
| SOL | H4 | FLAT/HIGH/WEEKDAY | 1 | +0.151 | +0.128 | — | +0.141 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKDAY | 1 | -1.000 | -1.025 | — | -0.249 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKEND | 1 | -1.002 | -1.054 | — | -1.317 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKEND | 3 | -0.999 | -1.028 | — | -1.067 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKDAY | 4 | +1.397 | +1.382 | — | +1.290 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKEND | 1 | +0.701 | +0.644 | — | +0.568 | CANNOT SEPARATE |

## 6. Known limits

- The Terminal's own measured test of this detector ran on synthetic shapes, "not a market"; this is its first run on market bars.
- **Always late:** a pattern is detected `strength` bars after point 5 at the earliest; the report's entry is the close of that bar.
- A rare pattern: cells under 20 plans are CANNOT SEPARATE and cells under 100 are THIN; three strengths were tried, so the selected one is a best of 3 on TRAIN.
- The apex is a bar count from two lines through four pivots; a small change in a pivot moves the target (the 1-4 line at the apex) a long way.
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

| asset | tf | `strength` | n (VALIDATE) | verdict | flag | why | gross R: real vs random twins (diagnostic) |
|---|---|---|---|---|---|---|---|
| BTC | M1 | 8 | 2129 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.028 [-0.029, +0.089]) |
| BTC | M5 | 10 | 271 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.072 [-0.239, +0.099]) |
| BTC | M15 | 10 | 75 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.030 [-0.288, +0.261]) |
| BTC | H1 | 5 | 33 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.041 [-0.562, +0.623]) |
| BTC | H4 | 5 | 10 | **CANNOT SEPARATE** |  | n = 10 < 20 | not different from the twins' (-0.182 [-0.795, +0.613]) |
| ETH | M1 | 10 | 1629 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.042 [-0.111, +0.029]) |
| ETH | M5 | 5 | 633 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.061 [-0.166, +0.049]) |
| ETH | M15 | 5 | 184 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | real gross BELOW the twins' (-0.256, upper bound -0.085) |
| ETH | H1 | 5 | 35 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.258 [-0.613, +0.190]) |
| ETH | H4 | 5 | 2 | **CANNOT SEPARATE** |  | n = 2 < 20 | not different from the twins' (-0.393 [-1.022, +0.235]) |
| SOL | M1 | 5 | 3257 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.003 [-0.042, +0.048]) |
| SOL | M5 | 5 | 606 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.085 [-0.190, +0.028]) |
| SOL | M15 | 5 | 202 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.094 [-0.234, +0.046]) |
| SOL | H1 | 5 | 57 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.013 [-0.296, +0.263]) |
| SOL | H4 | 5 | 15 | **CANNOT SEPARATE** |  | n = 15 < 20 | not different from the twins' (+0.139 [-0.371, +0.624]) |

Chance alone at 5 % over 15 combinations: about 0.75 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
