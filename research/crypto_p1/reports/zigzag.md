# ZigZag pullback plan (plan 5.1) — P1 offline report

Generated 2026-12-26T17:25:19Z · version `p1-v1` · run wall-clock 182.7 s · market SPOT · venue Binance · source data.binance.vision 1m klines.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/zigzag.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 15 asset x timeframe combinations the PROVISIONAL verdicts are: NOT ROBUST: 15. See section 7.

## 2. Required data source

Binance SPOT 1m klines, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance spot's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

Ported from the SignalMesh Terminal `zigzag.py` (zigzag-v2, commit ae89d33); a test compares the port with the Terminal's own code bar for bar.

- **Pivot:** a high is a pivot when it is above the 10 bars before it and price then falls `reversal` x ATR below it before trading above it (a low: the mirror). ATR here is the Terminal's own: the plain 14-bar mean of true range. The pivot EXISTS only from the bar that confirmed it; the search for that bar stops after 300 bars.
- **Confirmed vs developing:** confirmed pivots go into an append-only log. The newest leg (from the last confirmed pivot to the extreme since) is returned apart as `UNCONFIRMED — can move` and makes no plan.
- **Labels:** HH / LH against the previous confirmed high, HL / LL against the previous confirmed low.
- **Plan:** after a confirmed HH whose leg started at a HL: BUY LIMIT in the zone 50%–61.8% of the leg back from the HH; SL = that HL − 0.5 ATR; TP1 = the HH; TP2 = HL + 1.272 x leg. Mirror for a LL from a LH. Not made when the confirming bar already closed beyond the far edge of the zone. Not recorded in the first 150 bars of a continuous run or before 4 pivots.
- **Entry price judged here:** ONE limit at the NEAR edge of the zone (50 % back). That is the price the Terminal's own scorer fills at when price comes into the zone; here it must be traded THROUGH.
- **Cancelled before entry:** a close of the study timeframe beyond the SL (the Terminal's rule). **Horizon:** 60 bars of the study timeframe from the confirming bar, for entry and result together.
- **Tested family:** reversal 2.0 (start value), 1.5, 2.5, 3.0 ATR.

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL|; cost = fee in (10 bps maker for a limit, 10 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `reversal_atr` | why |
|---|---|---|---|
| BTC | M1 | 1.5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 25.10 |
| BTC | M5 | 1.5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.71 |
| BTC | M15 | 3.0 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.38 |
| BTC | H1 | 2.0 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | H4 | 2.0 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | M1 | 1.5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 20.27 |
| ETH | M5 | 2.0 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.79 |
| ETH | M15 | 1.5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.04 |
| ETH | H1 | 2.0 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | H4 | 2.0 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | M1 | 2.0 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 3.59 |
| SOL | M5 | 1.5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.97 |
| SOL | M15 | 2.5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.17 |
| SOL | H1 | 1.5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.76 |
| SOL | H4 | 2.0 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.32 |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 4 (2.0, 1.5, 2.5, 3.0); combinations (asset x timeframe) tested: 15; variant runs in total: 60. If nothing here had any edge, a 5 % test over 15 combinations would still pass about **0.75** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 2.0 | 31176 | 282 | 42.0 % | -0.014 [-0.027, -0.002] | -1.164 [-1.282, -1.054] | -2.313 [-2.540, -2.098] | -1.358 | +0.195 [+0.086, +0.301] | +20.82 |
| BTC | M1 | 1.5 **selected** | 38652 | 417 | 42.9 % | -0.011 [-0.023, +0.002] | -1.190 [-1.301, -1.084] | -2.370 [-2.591, -2.144] | -1.399 | +0.209 [+0.099, +0.307] | +25.10 |
| BTC | M1 | 2.5 | 24377 | 196 | 40.7 % | -0.017 [-0.032, -0.003] | -1.124 [-1.251, -1.009] | -2.232 [-2.474, -2.009] | -1.278 | +0.154 [+0.038, +0.262] | +14.62 |
| BTC | M1 | 3.0 | 18710 | 112 | 37.9 % | -0.032 [-0.048, -0.016] | -1.098 [-1.231, -0.976] | -2.165 [-2.417, -1.917] | -1.190 | +0.093 [-0.027, +0.213] | +7.79 |
| BTC | M5 | 2.0 | 6249 | 18 | 41.3 % | -0.031 [-0.057, -0.004] | -0.523 [-0.582, -0.465] | -1.016 [-1.128, -0.912] | -0.516 | -0.007 [-0.059, +0.043] | -0.52 |
| BTC | M5 | 1.5 **selected** | 7877 | 33 | 42.9 % | -0.010 [-0.038, +0.018] | -0.521 [-0.580, -0.464] | -1.033 [-1.149, -0.921] | -0.530 | +0.009 [-0.044, +0.060] | +0.71 |
| BTC | M5 | 2.5 | 4601 | 12 | 38.7 % | -0.040 [-0.069, -0.010] | -0.506 [-0.573, -0.448] | -0.972 [-1.098, -0.862] | -0.483 | -0.023 [-0.083, +0.029] | -1.41 |
| BTC | M5 | 3.0 | 3325 | 8 | 34.8 % | -0.058 [-0.089, -0.024] | -0.486 [-0.556, -0.416] | -0.914 [-1.045, -0.800] | -0.452 | -0.034 [-0.101, +0.026] | -1.84 |
| BTC | M15 | 2.0 | 1903 | 11 | 43.6 % | -0.007 [-0.057, +0.045] | -0.263 [-0.321, -0.207] | -0.519 [-0.597, -0.445] | -0.267 | +0.004 [-0.053, +0.062] | +0.17 |
| BTC | M15 | 1.5 | 2419 | 14 | 44.5 % | -0.012 [-0.060, +0.034] | -0.283 [-0.339, -0.227] | -0.554 [-0.628, -0.480] | -0.276 | -0.007 [-0.064, +0.049] | -0.31 |
| BTC | M15 | 2.5 | 1442 | 7 | 41.9 % | -0.009 [-0.054, +0.039] | -0.246 [-0.298, -0.193] | -0.483 [-0.552, -0.418] | -0.254 | +0.008 [-0.044, +0.059] | +0.31 |
| BTC | M15 | 3.0 **selected** | 1040 | 3 | 37.3 % | -0.024 [-0.082, +0.036] | -0.235 [-0.303, -0.172] | -0.446 [-0.532, -0.370] | -0.247 | +0.012 [-0.058, +0.077] | +0.38 |
| BTC | H1 | 2.0 **selected** | 440 | 0 | 41.8 % | -0.059 [-0.161, +0.048] | -0.171 [-0.278, -0.063] | -0.283 [-0.396, -0.171] | -0.131 | -0.040 [-0.148, +0.069] | -0.83 |
| BTC | H1 | 1.5 | 571 | 0 | 39.9 % | -0.086 [-0.185, +0.015] | -0.201 [-0.310, -0.092] | -0.316 [-0.429, -0.203] | -0.104 | -0.097 [-0.200, +0.011] | -2.30 |
| BTC | H1 | 2.5 | 316 | 0 | 41.5 % | -0.045 [-0.160, +0.075] | -0.149 [-0.271, -0.030] | -0.254 [-0.376, -0.131] | -0.116 | -0.034 [-0.152, +0.080] | -0.59 |
| BTC | H1 | 3.0 | 229 | 0 | 37.1 % | -0.052 [-0.175, +0.064] | -0.145 [-0.276, -0.018] | -0.238 [-0.378, -0.100] | -0.101 | -0.043 [-0.185, +0.091] | -0.67 |
| BTC | H4 | 2.0 **selected** | 86 | 0 | 40.7 % | -0.107 [-0.342, +0.135] | -0.163 [-0.394, +0.089] | -0.220 [-0.462, +0.035] | -0.038 | -0.125 [-0.364, +0.122] | -1.19 |
| BTC | H4 | 1.5 | 104 | 0 | 41.3 % | -0.090 [-0.341, +0.138] | -0.147 [-0.387, +0.092] | -0.205 [-0.453, +0.053] | +0.012 | -0.159 [-0.404, +0.104] | -1.62 |
| BTC | H4 | 2.5 | 63 | 0 | 39.7 % | -0.051 [-0.300, +0.209] | -0.101 [-0.349, +0.157] | -0.150 [-0.387, +0.103] | +0.031 | -0.132 [-0.391, +0.132] | -1.03 |
| BTC | H4 | 3.0 | 44 | 0 | 34.1 % | -0.182 [-0.467, +0.137] | -0.227 [-0.517, +0.092] | -0.272 [-0.569, +0.043] | +0.031 | -0.258 [-0.527, +0.034] | -1.95 |
| ETH | M1 | 2.0 | 30974 | 267 | 41.6 % | -0.023 [-0.036, -0.010] | -0.986 [-1.096, -0.883] | -1.950 [-2.156, -1.759] | -1.114 | +0.128 [+0.036, +0.217] | +15.57 |
| ETH | M1 | 1.5 **selected** | 38035 | 379 | 41.9 % | -0.020 [-0.034, -0.007] | -0.992 [-1.094, -0.894] | -1.963 [-2.174, -1.770] | -1.142 | +0.151 [+0.064, +0.239] | +20.27 |
| ETH | M1 | 2.5 | 24418 | 175 | 40.4 % | -0.025 [-0.040, -0.011] | -0.968 [-1.079, -0.863] | -1.910 [-2.139, -1.699] | -1.071 | +0.104 [+0.009, +0.195] | +11.32 |
| ETH | M1 | 3.0 | 18876 | 96 | 38.2 % | -0.029 [-0.045, -0.014] | -0.938 [-1.056, -0.829] | -1.847 [-2.079, -1.628] | -1.013 | +0.075 [-0.018, +0.162] | +7.30 |
| ETH | M5 | 2.0 **selected** | 6115 | 17 | 41.6 % | -0.015 [-0.041, +0.011] | -0.413 [-0.472, -0.360] | -0.812 [-0.917, -0.720] | -0.424 | +0.011 [-0.045, +0.062] | +0.79 |
| ETH | M5 | 1.5 | 7701 | 26 | 42.0 % | -0.022 [-0.047, +0.004] | -0.431 [-0.494, -0.381] | -0.841 [-0.945, -0.752] | -0.435 | +0.004 [-0.052, +0.051] | +0.33 |
| ETH | M5 | 2.5 | 4625 | 7 | 39.3 % | -0.035 [-0.065, -0.006] | -0.414 [-0.479, -0.355] | -0.792 [-0.915, -0.691] | -0.405 | -0.009 [-0.072, +0.044] | -0.53 |
| ETH | M5 | 3.0 | 3361 | 5 | 34.1 % | -0.066 [-0.100, -0.034] | -0.415 [-0.484, -0.354] | -0.764 [-0.887, -0.659] | -0.377 | -0.037 [-0.095, +0.013] | -2.10 |
| ETH | M15 | 2.0 | 1891 | 6 | 42.1 % | +0.005 [-0.043, +0.051] | -0.200 [-0.252, -0.148] | -0.406 [-0.468, -0.341] | -0.220 | +0.020 [-0.031, +0.068] | +0.83 |
| ETH | M15 | 1.5 **selected** | 2407 | 9 | 43.9 % | +0.015 [-0.032, +0.061] | -0.202 [-0.254, -0.148] | -0.419 [-0.486, -0.351] | -0.224 | +0.022 [-0.030, +0.071] | +1.04 |
| ETH | M15 | 2.5 | 1439 | 2 | 40.0 % | -0.010 [-0.059, +0.038] | -0.200 [-0.251, -0.150] | -0.391 [-0.452, -0.333] | -0.226 | +0.026 [-0.023, +0.076] | +0.96 |
| ETH | M15 | 3.0 | 1012 | 1 | 35.6 % | -0.018 [-0.073, +0.038] | -0.188 [-0.247, -0.131] | -0.359 [-0.429, -0.294] | -0.199 | +0.011 [-0.048, +0.071] | +0.35 |
| ETH | H1 | 2.0 **selected** | 420 | 1 | 39.0 % | -0.132 [-0.239, -0.027] | -0.221 [-0.328, -0.112] | -0.311 [-0.417, -0.203] | -0.105 | -0.116 [-0.225, -0.010] | -2.37 |
| ETH | H1 | 1.5 | 518 | 1 | 39.4 % | -0.145 [-0.238, -0.051] | -0.238 [-0.336, -0.141] | -0.331 [-0.429, -0.228] | -0.097 | -0.141 [-0.237, -0.051] | -3.31 |
| ETH | H1 | 2.5 | 303 | 0 | 37.0 % | -0.142 [-0.257, -0.029] | -0.225 [-0.337, -0.108] | -0.309 [-0.423, -0.199] | -0.121 | -0.104 [-0.218, +0.013] | -1.87 |
| ETH | H1 | 3.0 | 230 | 0 | 35.2 % | -0.110 [-0.237, +0.020] | -0.183 [-0.307, -0.051] | -0.256 [-0.389, -0.123] | -0.093 | -0.090 [-0.223, +0.043] | -1.44 |
| ETH | H4 | 2.0 **selected** | 80 | 0 | 42.5 % | -0.021 [-0.260, +0.197] | -0.071 [-0.313, +0.162] | -0.122 [-0.370, +0.113] | -0.034 | -0.038 [-0.268, +0.186] | -0.35 |
| ETH | H4 | 1.5 | 101 | 0 | 37.6 % | -0.129 [-0.357, +0.089] | -0.180 [-0.404, +0.042] | -0.231 [-0.448, -0.016] | -0.032 | -0.148 [-0.338, +0.050] | -1.61 |
| ETH | H4 | 2.5 | 61 | 0 | 34.4 % | -0.148 [-0.380, +0.092] | -0.193 [-0.439, +0.042] | -0.238 [-0.471, +0.011] | -0.060 | -0.133 [-0.348, +0.098] | -1.16 |
| ETH | H4 | 3.0 | 40 | 0 | 37.5 % | -0.068 [-0.358, +0.224] | -0.108 [-0.397, +0.182] | -0.148 [-0.428, +0.147] | -0.099 | -0.009 [-0.305, +0.285] | -0.06 |
| SOL | M1 | 2.0 **selected** | 27912 | 236 | 42.2 % | -0.026 [-0.039, -0.012] | -0.496 [-0.529, -0.462] | -0.966 [-1.028, -0.905] | -0.519 | +0.023 [-0.004, +0.049] | +3.59 |
| SOL | M1 | 1.5 | 35060 | 350 | 42.7 % | -0.024 [-0.038, -0.011] | -0.513 [-0.548, -0.478] | -1.003 [-1.067, -0.938] | -0.533 | +0.019 [-0.009, +0.046] | +3.43 |
| SOL | M1 | 2.5 | 21330 | 168 | 40.1 % | -0.038 [-0.052, -0.022] | -0.476 [-0.510, -0.444] | -0.914 [-0.973, -0.856] | -0.485 | +0.009 [-0.018, +0.035] | +1.35 |
| SOL | M1 | 3.0 | 16019 | 92 | 37.0 % | -0.037 [-0.053, -0.022] | -0.437 [-0.469, -0.404] | -0.838 [-0.894, -0.785] | -0.453 | +0.016 [-0.010, +0.044] | +1.99 |
| SOL | M5 | 2.0 | 5761 | 7 | 40.9 % | -0.027 [-0.055, +0.002] | -0.228 [-0.259, -0.198] | -0.429 [-0.468, -0.390] | -0.230 | +0.002 [-0.030, +0.034] | +0.18 |
| SOL | M5 | 1.5 **selected** | 7349 | 20 | 41.8 % | -0.016 [-0.042, +0.010] | -0.228 [-0.259, -0.198] | -0.440 [-0.478, -0.402] | -0.239 | +0.012 [-0.017, +0.041] | +0.97 |
| SOL | M5 | 2.5 | 4287 | 6 | 38.8 % | -0.036 [-0.067, -0.005] | -0.220 [-0.253, -0.187] | -0.403 [-0.441, -0.361] | -0.220 | +0.001 [-0.031, +0.033] | +0.05 |
| SOL | M5 | 3.0 | 3079 | 4 | 34.8 % | -0.033 [-0.065, -0.001] | -0.198 [-0.235, -0.164] | -0.363 [-0.403, -0.325] | -0.204 | +0.006 [-0.029, +0.038] | +0.32 |
| SOL | M15 | 2.0 | 1893 | 2 | 41.8 % | -0.017 [-0.065, +0.029] | -0.127 [-0.177, -0.080] | -0.238 [-0.289, -0.188] | -0.122 | -0.005 [-0.055, +0.042] | -0.23 |
| SOL | M15 | 1.5 | 2386 | 3 | 42.5 % | -0.018 [-0.064, +0.027] | -0.136 [-0.182, -0.088] | -0.254 [-0.304, -0.203] | -0.132 | -0.004 [-0.049, +0.043] | -0.19 |
| SOL | M15 | 2.5 **selected** | 1417 | 2 | 40.5 % | +0.006 [-0.046, +0.058] | -0.096 [-0.147, -0.041] | -0.198 [-0.251, -0.138] | -0.127 | +0.031 [-0.020, +0.086] | +1.17 |
| SOL | M15 | 3.0 | 1027 | 2 | 37.7 % | -0.012 [-0.071, +0.048] | -0.102 [-0.164, -0.040] | -0.192 [-0.254, -0.129] | -0.118 | +0.016 [-0.043, +0.076] | +0.53 |
| SOL | H1 | 2.0 | 465 | 1 | 44.9 % | +0.044 [-0.071, +0.146] | -0.006 [-0.113, +0.098] | -0.056 [-0.167, +0.048] | -0.065 | +0.059 [-0.050, +0.167] | +1.29 |
| SOL | H1 | 1.5 **selected** | 598 | 1 | 47.0 % | +0.079 [-0.020, +0.176] | +0.025 [-0.076, +0.125] | -0.028 [-0.129, +0.070] | -0.047 | +0.072 [-0.023, +0.166] | +1.76 |
| SOL | H1 | 2.5 | 351 | 0 | 43.6 % | +0.038 [-0.074, +0.156] | -0.010 [-0.123, +0.097] | -0.057 [-0.171, +0.055] | -0.044 | +0.035 [-0.079, +0.145] | +0.66 |
| SOL | H1 | 3.0 | 263 | 0 | 41.4 % | +0.050 [-0.069, +0.168] | +0.009 [-0.112, +0.120] | -0.033 [-0.150, +0.079] | -0.044 | +0.053 [-0.068, +0.174] | +0.90 |
| SOL | H4 | 2.0 **selected** | 80 | 0 | 42.5 % | +0.040 [-0.197, +0.283] | +0.013 [-0.218, +0.251] | -0.015 [-0.248, +0.219] | -0.122 | +0.134 [-0.090, +0.359] | +1.32 |
| SOL | H4 | 1.5 | 107 | 0 | 37.4 % | -0.026 [-0.233, +0.179] | -0.056 [-0.265, +0.148] | -0.086 [-0.303, +0.122] | -0.089 | +0.033 [-0.182, +0.252] | +0.36 |
| SOL | H4 | 2.5 | 55 | 0 | 34.5 % | -0.011 [-0.251, +0.230] | -0.034 [-0.270, +0.202] | -0.056 [-0.282, +0.184] | -0.096 | +0.063 [-0.156, +0.291] | +0.52 |
| SOL | H4 | 3.0 | 35 | 0 | 25.7 % | -0.211 [-0.470, +0.071] | -0.229 [-0.487, +0.059] | -0.247 [-0.509, +0.028] | -0.041 | -0.188 [-0.429, +0.048] | -1.46 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 1.5 | 25818 | 324 | 40.1 % | -0.054 [-0.070, -0.039] | -1.656 [-1.752, -1.564] | -3.258 [-3.453, -3.063] | -1.903 | +0.247 [+0.156, +0.330] | +23.08 |
| BTC | M5 | 1.5 | 5295 | 17 | 43.5 % | -0.005 [-0.040, +0.030] | -0.679 [-0.740, -0.621] | -1.353 [-1.454, -1.257] | -0.716 | +0.037 [-0.014, +0.086] | +2.38 |
| BTC | M15 | 3.0 | 686 | 0 | 37.5 % | -0.052 [-0.125, +0.024] | -0.327 [-0.407, -0.245] | -0.602 [-0.692, -0.509] | -0.297 | -0.029 [-0.112, +0.047] | -0.80 |
| BTC | H1 | 2.0 | 295 | 0 | 41.4 % | -0.053 [-0.166, +0.059] | -0.198 [-0.314, -0.086] | -0.343 [-0.453, -0.226] | -0.161 | -0.037 [-0.146, +0.078] | -0.62 |
| BTC | H4 | 2.0 | 91 | 0 | 38.5 % | -0.032 [-0.252, +0.178] | -0.091 [-0.323, +0.124] | -0.151 [-0.359, +0.073] | +0.011 | -0.102 [-0.323, +0.099] | -0.98 |
| ETH | M1 | 1.5 | 25847 | 228 | 41.2 % | -0.023 [-0.038, -0.009] | -1.131 [-1.213, -1.055] | -2.239 [-2.403, -2.088] | -1.244 | +0.113 [+0.042, +0.177] | +13.87 |
| ETH | M5 | 2.0 | 4101 | 4 | 43.0 % | +0.003 [-0.029, +0.030] | -0.436 [-0.481, -0.391] | -0.874 [-0.948, -0.803] | -0.468 | +0.033 [-0.005, +0.069] | +1.98 |
| ETH | M15 | 1.5 | 1724 | 3 | 43.0 % | -0.042 [-0.099, +0.018] | -0.292 [-0.353, -0.227] | -0.543 [-0.616, -0.471] | -0.270 | -0.022 [-0.084, +0.040] | -0.89 |
| ETH | H1 | 2.0 | 303 | 1 | 39.9 % | -0.025 [-0.143, +0.099] | -0.126 [-0.250, -0.003] | -0.227 [-0.348, -0.102] | -0.085 | -0.041 [-0.161, +0.090] | -0.74 |
| ETH | H4 | 2.0 | 78 | 0 | 39.7 % | -0.143 [-0.368, +0.084] | -0.190 [-0.415, +0.037] | -0.237 [-0.469, -0.002] | +0.006 | -0.195 [-0.411, +0.035] | -1.77 |
| SOL | M1 | 2.0 | 20427 | 85 | 42.6 % | -0.012 [-0.024, +0.002] | -0.650 [-0.687, -0.615] | -1.288 [-1.353, -1.223] | -0.679 | +0.029 [+0.001, +0.056] | +3.89 |
| SOL | M5 | 1.5 | 5131 | 8 | 44.8 % | +0.007 [-0.024, +0.038] | -0.279 [-0.314, -0.244] | -0.564 [-0.608, -0.520] | -0.292 | +0.014 [-0.021, +0.048] | +0.94 |
| SOL | M15 | 2.5 | 947 | 0 | 41.2 % | -0.070 [-0.135, -0.003] | -0.207 [-0.270, -0.141] | -0.344 [-0.409, -0.276] | -0.152 | -0.055 [-0.123, +0.011] | -1.66 |
| SOL | H1 | 1.5 | 412 | 0 | 36.4 % | -0.097 [-0.197, +0.008] | -0.169 [-0.278, -0.062] | -0.242 [-0.350, -0.134] | -0.096 | -0.074 [-0.178, +0.029] | -1.56 |
| SOL | H4 | 2.0 | 91 | 0 | 40.7 % | +0.022 [-0.220, +0.251] | -0.009 [-0.240, +0.227] | -0.041 [-0.282, +0.189] | +0.010 | -0.020 [-0.266, +0.211] | -0.18 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 49335 | 10253 | 0 | 417 | 16333 | 11699 | 10620 | 11 | 2 | 0.876 | 3.26 |
| BTC | M1 | VALIDATE | 34349 | 8207 | 0 | 324 | 11460 | 7105 | 7253 | 0 | 0 | 1.291 | 3.90 |
| BTC | M5 | TRAIN | 9857 | 1923 | 0 | 33 | 3300 | 2470 | 2107 | 22 | 2 | 0.372 | 3.03 |
| BTC | M5 | VALIDATE | 6787 | 1474 | 0 | 17 | 2283 | 1640 | 1372 | 0 | 1 | 0.542 | 3.25 |
| BTC | M15 | TRAIN | 1211 | 164 | 0 | 3 | 414 | 278 | 348 | 4 | 0 | 0.163 | 3.67 |
| BTC | M15 | VALIDATE | 824 | 137 | 0 | 0 | 267 | 164 | 255 | 0 | 1 | 0.230 | 3.81 |
| BTC | H1 | TRAIN | 552 | 104 | 0 | 0 | 198 | 127 | 115 | 6 | 2 | 0.092 | 3.14 |
| BTC | H1 | VALIDATE | 385 | 90 | 0 | 0 | 134 | 90 | 71 | 0 | 0 | 0.123 | 3.13 |
| BTC | H4 | TRAIN | 107 | 17 | 0 | 0 | 42 | 25 | 19 | 2 | 2 | 0.049 | 3.01 |
| BTC | H4 | VALIDATE | 116 | 22 | 0 | 0 | 38 | 28 | 25 | 0 | 3 | 0.051 | 3.34 |
| ETH | M1 | TRAIN | 49820 | 11396 | 0 | 379 | 16164 | 11342 | 10529 | 9 | 1 | 0.696 | 3.37 |
| ETH | M1 | VALIDATE | 34358 | 8278 | 0 | 228 | 11042 | 7497 | 7308 | 0 | 5 | 0.921 | 3.56 |
| ETH | M5 | TRAIN | 7464 | 1322 | 0 | 17 | 2597 | 1884 | 1634 | 9 | 1 | 0.284 | 3.23 |
| ETH | M5 | VALIDATE | 5017 | 912 | 0 | 4 | 1725 | 1289 | 1087 | 0 | 0 | 0.366 | 3.30 |
| ETH | M15 | TRAIN | 3076 | 642 | 0 | 9 | 1017 | 786 | 604 | 17 | 1 | 0.160 | 3.01 |
| ETH | M15 | VALIDATE | 2235 | 506 | 0 | 3 | 776 | 541 | 407 | 0 | 2 | 0.214 | 3.01 |
| ETH | H1 | TRAIN | 550 | 124 | 0 | 1 | 203 | 106 | 111 | 3 | 2 | 0.071 | 3.18 |
| ETH | H1 | VALIDATE | 398 | 91 | 0 | 1 | 120 | 88 | 95 | 0 | 3 | 0.089 | 3.21 |
| ETH | H4 | TRAIN | 108 | 21 | 0 | 0 | 35 | 24 | 21 | 6 | 1 | 0.037 | 3.16 |
| ETH | H4 | VALIDATE | 102 | 23 | 0 | 0 | 39 | 17 | 22 | 0 | 1 | 0.039 | 3.35 |
| SOL | M1 | TRAIN | 35661 | 7506 | 0 | 236 | 11463 | 7815 | 8634 | 6 | 1 | 0.399 | 3.36 |
| SOL | M1 | VALIDATE | 25772 | 5257 | 0 | 85 | 8547 | 5955 | 5925 | 0 | 3 | 0.569 | 3.45 |
| SOL | M5 | TRAIN | 9459 | 2066 | 0 | 20 | 3041 | 2189 | 2119 | 23 | 1 | 0.179 | 3.09 |
| SOL | M5 | VALIDATE | 6530 | 1391 | 0 | 8 | 2141 | 1618 | 1372 | 0 | 0 | 0.257 | 3.10 |
| SOL | M15 | TRAIN | 1699 | 274 | 0 | 2 | 566 | 403 | 448 | 5 | 1 | 0.085 | 3.48 |
| SOL | M15 | VALIDATE | 1142 | 194 | 0 | 0 | 423 | 255 | 269 | 0 | 1 | 0.123 | 3.38 |
| SOL | H1 | TRAIN | 788 | 178 | 0 | 1 | 232 | 196 | 170 | 9 | 2 | 0.046 | 3.17 |
| SOL | H1 | VALIDATE | 548 | 135 | 0 | 0 | 186 | 107 | 119 | 0 | 1 | 0.065 | 3.05 |
| SOL | H4 | TRAIN | 104 | 19 | 0 | 0 | 30 | 23 | 27 | 4 | 1 | 0.024 | 3.29 |
| SOL | H4 | VALIDATE | 113 | 20 | 0 | 0 | 38 | 27 | 26 | 0 | 2 | 0.031 | 3.33 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 38652 | 417 | 404 | -0.011 | -0.021 | -0.021 | -1.190 | -1.208 | -1.209 |
| BTC | M1 | VALIDATE | 25818 | 324 | 318 | -0.054 | -0.065 | -0.066 | -1.656 | -1.685 | -1.685 |
| BTC | M5 | TRAIN | 7877 | 33 | 27 | -0.010 | -0.013 | -0.014 | -0.521 | -0.526 | -0.527 |
| BTC | M5 | VALIDATE | 5295 | 17 | 17 | -0.005 | -0.008 | -0.008 | -0.679 | -0.684 | -0.684 |
| BTC | M15 | TRAIN | 1040 | 3 | 2 | -0.024 | -0.026 | -0.027 | -0.235 | -0.237 | -0.238 |
| BTC | M15 | VALIDATE | 686 | 0 | 0 | -0.052 | -0.052 | -0.052 | -0.327 | -0.327 | -0.327 |
| BTC | H1 | TRAIN | 440 | 0 | 0 | -0.059 | -0.059 | -0.059 | -0.171 | -0.171 | -0.171 |
| BTC | H1 | VALIDATE | 295 | 0 | 0 | -0.053 | -0.053 | -0.053 | -0.198 | -0.198 | -0.198 |
| BTC | H4 | TRAIN | 86 | 0 | 0 | -0.107 | -0.107 | -0.107 | -0.163 | -0.163 | -0.163 |
| BTC | H4 | VALIDATE | 91 | 0 | 0 | -0.032 | -0.032 | -0.032 | -0.091 | -0.091 | -0.091 |
| ETH | M1 | TRAIN | 38035 | 379 | 368 | -0.020 | -0.030 | -0.030 | -0.992 | -1.013 | -1.014 |
| ETH | M1 | VALIDATE | 25847 | 228 | 222 | -0.023 | -0.032 | -0.032 | -1.131 | -1.147 | -1.147 |
| ETH | M5 | TRAIN | 6115 | 17 | 16 | -0.015 | -0.017 | -0.018 | -0.413 | -0.416 | -0.416 |
| ETH | M5 | VALIDATE | 4101 | 4 | 4 | +0.003 | +0.002 | +0.002 | -0.436 | -0.437 | -0.437 |
| ETH | M15 | TRAIN | 2407 | 9 | 9 | +0.015 | +0.012 | +0.012 | -0.202 | -0.207 | -0.207 |
| ETH | M15 | VALIDATE | 1724 | 3 | 3 | -0.042 | -0.043 | -0.043 | -0.292 | -0.294 | -0.294 |
| ETH | H1 | TRAIN | 420 | 1 | 1 | -0.132 | -0.134 | -0.134 | -0.221 | -0.224 | -0.224 |
| ETH | H1 | VALIDATE | 303 | 1 | 1 | -0.025 | -0.028 | -0.028 | -0.126 | -0.129 | -0.129 |
| ETH | H4 | TRAIN | 80 | 0 | 0 | -0.021 | -0.021 | -0.021 | -0.071 | -0.071 | -0.071 |
| ETH | H4 | VALIDATE | 78 | 0 | 0 | -0.143 | -0.143 | -0.143 | -0.190 | -0.190 | -0.190 |
| SOL | M1 | TRAIN | 27912 | 236 | 232 | -0.026 | -0.034 | -0.034 | -0.496 | -0.506 | -0.506 |
| SOL | M1 | VALIDATE | 20427 | 85 | 82 | -0.012 | -0.016 | -0.016 | -0.650 | -0.655 | -0.656 |
| SOL | M5 | TRAIN | 7349 | 20 | 20 | -0.016 | -0.019 | -0.019 | -0.228 | -0.231 | -0.231 |
| SOL | M5 | VALIDATE | 5131 | 8 | 8 | +0.007 | +0.005 | +0.005 | -0.279 | -0.280 | -0.280 |
| SOL | M15 | TRAIN | 1417 | 2 | 2 | +0.006 | +0.005 | +0.005 | -0.096 | -0.097 | -0.097 |
| SOL | M15 | VALIDATE | 947 | 0 | 0 | -0.070 | -0.070 | -0.070 | -0.207 | -0.207 | -0.207 |
| SOL | H1 | TRAIN | 598 | 1 | 0 | +0.079 | +0.079 | +0.077 | +0.025 | +0.025 | +0.023 |
| SOL | H1 | VALIDATE | 412 | 0 | 0 | -0.097 | -0.097 | -0.097 | -0.169 | -0.169 | -0.169 |
| SOL | H4 | TRAIN | 80 | 0 | 0 | +0.040 | +0.040 | +0.040 | +0.013 | +0.013 | +0.013 |
| SOL | H4 | VALIDATE | 91 | 0 | 0 | +0.022 | +0.022 | +0.022 | -0.009 | -0.009 | -0.009 |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | -0.011 | -0.015 | +0.004 [-0.008, +0.016] | +1.180 | +1.385 |
| BTC | M1 | VALIDATE | -0.054 | -0.050 | -0.004 [-0.020, +0.012] | +1.602 | +1.853 |
| BTC | M5 | TRAIN | -0.010 | -0.002 | -0.008 [-0.034, +0.018] | +0.511 | +0.528 |
| BTC | M5 | VALIDATE | -0.005 | -0.023 | +0.018 [-0.017, +0.052] | +0.674 | +0.693 |
| BTC | M15 | TRAIN | -0.024 | -0.032 | +0.008 [-0.051, +0.065] | +0.211 | +0.215 |
| BTC | M15 | VALIDATE | -0.052 | -0.016 | -0.035 [-0.114, +0.044] | +0.275 | +0.281 |
| BTC | H1 | TRAIN | -0.059 | -0.016 | -0.043 [-0.149, +0.062] | +0.112 | +0.115 |
| BTC | H1 | VALIDATE | -0.053 | -0.013 | -0.040 [-0.153, +0.080] | +0.145 | +0.148 |
| BTC | H4 | TRAIN | -0.107 | +0.020 | -0.127 [-0.366, +0.114] | +0.056 | +0.058 |
| BTC | H4 | VALIDATE | -0.032 | +0.070 | -0.102 [-0.322, +0.110] | +0.060 | +0.059 |
| ETH | M1 | TRAIN | -0.020 | -0.028 | +0.008 [-0.006, +0.022] | +0.972 | +1.114 |
| ETH | M1 | VALIDATE | -0.023 | -0.040 | +0.016 [+0.002, +0.031] | +1.108 | +1.204 |
| ETH | M5 | TRAIN | -0.015 | -0.019 | +0.004 [-0.022, +0.032] | +0.399 | +0.406 |
| ETH | M5 | VALIDATE | +0.003 | -0.025 | +0.028 [-0.001, +0.058] | +0.438 | +0.443 |
| ETH | M15 | TRAIN | +0.015 | -0.006 | +0.021 [-0.026, +0.068] | +0.217 | +0.218 |
| ETH | M15 | VALIDATE | -0.042 | -0.015 | -0.027 [-0.084, +0.034] | +0.251 | +0.255 |
| ETH | H1 | TRAIN | -0.132 | -0.012 | -0.120 [-0.230, -0.021] | +0.089 | +0.093 |
| ETH | H1 | VALIDATE | -0.025 | +0.022 | -0.046 [-0.163, +0.079] | +0.101 | +0.107 |
| ETH | H4 | TRAIN | -0.021 | +0.014 | -0.035 [-0.260, +0.174] | +0.050 | +0.048 |
| ETH | H4 | VALIDATE | -0.143 | +0.051 | -0.195 [-0.421, +0.022] | +0.047 | +0.046 |
| SOL | M1 | TRAIN | -0.026 | -0.027 | +0.001 [-0.014, +0.017] | +0.470 | +0.491 |
| SOL | M1 | VALIDATE | -0.012 | -0.030 | +0.018 [+0.005, +0.031] | +0.638 | +0.649 |
| SOL | M5 | TRAIN | -0.016 | -0.022 | +0.006 [-0.020, +0.033] | +0.212 | +0.217 |
| SOL | M5 | VALIDATE | +0.007 | -0.007 | +0.013 [-0.019, +0.044] | +0.285 | +0.286 |
| SOL | M15 | TRAIN | +0.006 | -0.023 | +0.029 [-0.020, +0.077] | +0.102 | +0.104 |
| SOL | M15 | VALIDATE | -0.070 | -0.014 | -0.056 [-0.122, +0.011] | +0.137 | +0.138 |
| SOL | H1 | TRAIN | +0.079 | +0.008 | +0.071 [-0.024, +0.167] | +0.054 | +0.055 |
| SOL | H1 | VALIDATE | -0.097 | -0.022 | -0.075 [-0.177, +0.023] | +0.072 | +0.074 |
| SOL | H4 | TRAIN | +0.040 | -0.094 | +0.135 [-0.095, +0.353] | +0.028 | +0.028 |
| SOL | H4 | VALIDATE | +0.022 | +0.042 | -0.020 [-0.264, +0.224] | +0.032 | +0.032 |

### 5.4 How late a pivot is confirmed (TRAIN, bars of the timeframe) and pivot stability on real bars

| asset | tf | variant | pivots | median lag | mean lag | 90th pct | max |
|---|---|---|---|---|---|---|---|
| BTC | M1 | 2.0 | 133171 | 2 | 3.0 | 6 | 24 |
| BTC | M1 | 1.5 | 164329 | 1 | 1.9 | 4 | 21 |
| BTC | M1 | 2.5 | 109409 | 4 | 4.5 | 9 | 37 |
| BTC | M1 | 3.0 | 89436 | 5 | 6.4 | 13 | 57 |
| BTC | M5 | 2.0 | 26399 | 3 | 3.2 | 6 | 24 |
| BTC | M5 | 1.5 | 33188 | 1 | 1.9 | 4 | 19 |
| BTC | M5 | 2.5 | 21271 | 4 | 5.1 | 10 | 31 |
| BTC | M5 | 3.0 | 16916 | 6 | 7.4 | 14 | 49 |
| BTC | M15 | 2.0 | 8723 | 3 | 3.4 | 7 | 27 |
| BTC | M15 | 1.5 | 10977 | 1 | 2.0 | 4 | 16 |
| BTC | M15 | 2.5 | 6978 | 5 | 5.4 | 11 | 26 |
| BTC | M15 | 3.0 | 5556 | 7 | 7.9 | 15 | 38 |
| BTC | H1 | 2.0 | 2110 | 3 | 3.6 | 8 | 19 |
| BTC | H1 | 1.5 | 2635 | 1 | 2.0 | 4 | 13 |
| BTC | H1 | 2.5 | 1685 | 5 | 5.6 | 12 | 24 |
| BTC | H1 | 3.0 | 1356 | 7 | 8.1 | 15 | 31 |
| BTC | H4 | 2.0 | 430 | 3 | 3.6 | 8 | 16 |
| BTC | H4 | 1.5 | 555 | 1 | 2.2 | 4 | 11 |
| BTC | H4 | 2.5 | 357 | 4 | 5.3 | 11 | 20 |
| BTC | H4 | 3.0 | 293 | 7 | 7.6 | 14 | 27 |
| ETH | M1 | 2.0 | 134430 | 2 | 2.9 | 6 | 29 |
| ETH | M1 | 1.5 | 165147 | 1 | 1.9 | 4 | 29 |
| ETH | M1 | 2.5 | 111129 | 3 | 4.4 | 9 | 30 |
| ETH | M1 | 3.0 | 91772 | 5 | 6.1 | 12 | 52 |
| ETH | M5 | 2.0 | 26391 | 3 | 3.2 | 6 | 20 |
| ETH | M5 | 1.5 | 33069 | 1 | 1.9 | 4 | 15 |
| ETH | M5 | 2.5 | 21301 | 4 | 5.0 | 10 | 30 |
| ETH | M5 | 3.0 | 16954 | 6 | 7.2 | 14 | 41 |
| ETH | M15 | 2.0 | 8590 | 3 | 3.4 | 7 | 20 |
| ETH | M15 | 1.5 | 10842 | 1 | 2.0 | 4 | 14 |
| ETH | M15 | 2.5 | 6907 | 5 | 5.4 | 11 | 42 |
| ETH | M15 | 3.0 | 5520 | 7 | 7.8 | 15 | 44 |
| ETH | H1 | 2.0 | 2084 | 3 | 3.6 | 7 | 20 |
| ETH | H1 | 1.5 | 2635 | 1 | 2.1 | 4 | 14 |
| ETH | H1 | 2.5 | 1648 | 5 | 5.5 | 12 | 27 |
| ETH | H1 | 3.0 | 1313 | 7 | 8.0 | 15 | 29 |
| ETH | H4 | 2.0 | 418 | 3 | 3.5 | 7 | 15 |
| ETH | H4 | 1.5 | 525 | 2 | 2.2 | 4 | 12 |
| ETH | H4 | 2.5 | 344 | 4 | 5.6 | 12 | 23 |
| ETH | H4 | 3.0 | 276 | 7 | 7.8 | 15 | 26 |
| SOL | M1 | 2.0 | 122195 | 3 | 3.4 | 7 | 57 |
| SOL | M1 | 1.5 | 152902 | 1 | 2.1 | 4 | 40 |
| SOL | M1 | 2.5 | 99322 | 4 | 5.2 | 10 | 245 |
| SOL | M1 | 3.0 | 80075 | 6 | 7.3 | 14 | 270 |
| SOL | M5 | 2.0 | 24666 | 3 | 3.4 | 7 | 54 |
| SOL | M5 | 1.5 | 31384 | 1 | 2.0 | 4 | 15 |
| SOL | M5 | 2.5 | 19752 | 4 | 5.4 | 11 | 54 |
| SOL | M5 | 3.0 | 15710 | 7 | 7.8 | 15 | 55 |
| SOL | M15 | 2.0 | 8196 | 3 | 3.5 | 7 | 19 |
| SOL | M15 | 1.5 | 10462 | 1 | 2.0 | 4 | 14 |
| SOL | M15 | 2.5 | 6589 | 5 | 5.5 | 11 | 26 |
| SOL | M15 | 3.0 | 5208 | 7 | 8.0 | 15 | 45 |
| SOL | H1 | 2.0 | 2070 | 3 | 3.5 | 7 | 26 |
| SOL | H1 | 1.5 | 2646 | 2 | 2.1 | 4 | 16 |
| SOL | H1 | 2.5 | 1643 | 4 | 5.4 | 11 | 27 |
| SOL | H1 | 3.0 | 1277 | 7 | 7.9 | 15 | 31 |
| SOL | H4 | 2.0 | 400 | 3 | 3.6 | 7 | 21 |
| SOL | H4 | 1.5 | 510 | 2 | 2.1 | 4 | 10 |
| SOL | H4 | 2.5 | 316 | 5 | 5.5 | 11 | 23 |
| SOL | H4 | 3.0 | 246 | 7 | 8.3 | 15 | 34 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ | pivots compared | pivots that differ |
|---|---|---|---|---|---|---|---|
| BTC | M1 | 30000 | 5000 | 973 | 0 | 3135 | 0 |
| BTC | M5 | 30000 | 5000 | 990 | 0 | 3148 | 0 |
| BTC | M15 | 25975 | 5000 | 415 | 0 | 1383 | 0 |
| BTC | H1 | 6493 | 5000 | 166 | 0 | 533 | 0 |
| BTC | H4 | 1623 | 1623 | 43 | 0 | 126 | 0 |
| ETH | M1 | 30000 | 5000 | 1033 | 0 | 3127 | 0 |
| ETH | M5 | 30000 | 5000 | 803 | 0 | 2485 | 0 |
| ETH | M15 | 25975 | 5000 | 826 | 0 | 2654 | 0 |
| ETH | H1 | 6493 | 5000 | 166 | 0 | 532 | 0 |
| ETH | H4 | 1623 | 1623 | 43 | 0 | 130 | 0 |
| SOL | M1 | 30000 | 5000 | 763 | 0 | 2371 | 0 |
| SOL | M5 | 30000 | 5000 | 962 | 0 | 3061 | 0 |
| SOL | M15 | 24159 | 5000 | 474 | 0 | 1477 | 0 |
| SOL | H1 | 6039 | 5000 | 198 | 0 | 604 | 0 |
| SOL | H4 | 1509 | 1510 | 40 | 0 | 113 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | M1 | DOWN/HIGH/WEEKDAY | 1286 | +0.033 | -0.933 | [-1.058, -0.812] | +0.131 | n >= 100 |
| BTC | M1 | DOWN/HIGH/WEEKEND | 674 | -0.048 | -1.884 | [-2.291, -1.515] | +0.317 | n >= 100 |
| BTC | M1 | DOWN/LOW/WEEKDAY | 406 | -0.060 | -1.982 | [-2.503, -1.213] | +0.489 | n >= 100 |
| BTC | M1 | DOWN/LOW/WEEKEND | 156 | -0.152 | -3.838 | [-4.692, -2.269] | +1.261 | n >= 100 |
| BTC | M1 | FLAT/HIGH/WEEKDAY | 5414 | -0.043 | -1.175 | [-1.264, -1.091] | +0.053 | n >= 100 |
| BTC | M1 | FLAT/HIGH/WEEKEND | 2124 | -0.040 | -1.937 | [-2.140, -1.737] | +0.291 | n >= 100 |
| BTC | M1 | FLAT/LOW/WEEKDAY | 4890 | -0.048 | -1.734 | [-1.856, -1.611] | +0.203 | n >= 100 |
| BTC | M1 | FLAT/LOW/WEEKEND | 1975 | -0.121 | -3.073 | [-3.478, -2.703] | +1.155 | n >= 100 |
| BTC | M1 | UP/HIGH/WEEKDAY | 2746 | -0.053 | -1.118 | [-1.247, -0.993] | +0.050 | n >= 100 |
| BTC | M1 | UP/HIGH/WEEKEND | 1221 | -0.021 | -1.833 | [-2.253, -1.480] | +0.570 | n >= 100 |
| BTC | M1 | UP/LOW/WEEKDAY | 3622 | -0.074 | -1.486 | [-1.603, -1.364] | +0.042 | n >= 100 |
| BTC | M1 | UP/LOW/WEEKEND | 1304 | -0.094 | -2.426 | [-2.689, -2.183] | +0.330 | n >= 100 |
| BTC | M5 | DOWN/HIGH/WEEKDAY | 236 | +0.145 | -0.247 | [-0.400, -0.106] | +0.169 | n >= 100 |
| BTC | M5 | DOWN/HIGH/WEEKEND | 135 | -0.036 | -0.712 | [-0.921, -0.525] | +0.072 | n >= 100 |
| BTC | M5 | DOWN/LOW/WEEKDAY | 84 | +0.091 | -0.660 | [-1.404, -0.075] | +0.167 | THIN (under 100) |
| BTC | M5 | DOWN/LOW/WEEKEND | 32 | +0.152 | -1.641 | [-2.243, -1.042] | +0.056 | THIN (under 100) |
| BTC | M5 | FLAT/HIGH/WEEKDAY | 1038 | -0.028 | -0.502 | [-0.599, -0.409] | -0.000 | n >= 100 |
| BTC | M5 | FLAT/HIGH/WEEKEND | 488 | +0.043 | -0.738 | [-0.935, -0.566] | +0.085 | n >= 100 |
| BTC | M5 | FLAT/LOW/WEEKDAY | 959 | +0.039 | -0.634 | [-0.759, -0.510] | +0.087 | n >= 100 |
| BTC | M5 | FLAT/LOW/WEEKEND | 462 | +0.016 | -1.284 | [-1.587, -1.023] | +0.112 | n >= 100 |
| BTC | M5 | UP/HIGH/WEEKDAY | 559 | -0.054 | -0.495 | [-0.588, -0.401] | -0.061 | n >= 100 |
| BTC | M5 | UP/HIGH/WEEKEND | 261 | -0.034 | -0.835 | [-1.083, -0.595] | -0.016 | n >= 100 |
| BTC | M5 | UP/LOW/WEEKDAY | 756 | -0.086 | -0.643 | [-0.712, -0.571] | -0.047 | n >= 100 |
| BTC | M5 | UP/LOW/WEEKEND | 285 | -0.001 | -0.944 | [-1.109, -0.796] | +0.098 | n >= 100 |
| BTC | M15 | DOWN/HIGH/WEEKDAY | 42 | +0.021 | -0.130 | [-0.494, +0.202] | +0.011 | THIN (under 100) |
| BTC | M15 | DOWN/HIGH/WEEKEND | 13 | -0.069 | -0.340 | — | +0.051 | CANNOT SEPARATE |
| BTC | M15 | DOWN/LOW/WEEKDAY | 11 | -0.139 | -0.352 | — | -0.114 | CANNOT SEPARATE |
| BTC | M15 | DOWN/LOW/WEEKEND | 5 | +0.658 | -0.053 | — | +0.552 | CANNOT SEPARATE |
| BTC | M15 | FLAT/HIGH/WEEKDAY | 122 | -0.188 | -0.371 | [-0.502, -0.234] | -0.170 | n >= 100 |
| BTC | M15 | FLAT/HIGH/WEEKEND | 57 | +0.086 | -0.219 | [-0.558, +0.092] | +0.151 | THIN (under 100) |
| BTC | M15 | FLAT/LOW/WEEKDAY | 125 | -0.014 | -0.292 | [-0.449, -0.130] | +0.039 | n >= 100 |
| BTC | M15 | FLAT/LOW/WEEKEND | 63 | -0.172 | -0.766 | [-1.065, -0.489] | -0.211 | THIN (under 100) |
| BTC | M15 | UP/HIGH/WEEKDAY | 74 | -0.053 | -0.221 | [-0.431, -0.002] | -0.034 | THIN (under 100) |
| BTC | M15 | UP/HIGH/WEEKEND | 28 | -0.091 | -0.431 | [-0.845, +0.005] | -0.039 | THIN (under 100) |
| BTC | M15 | UP/LOW/WEEKDAY | 104 | -0.109 | -0.334 | [-0.512, -0.128] | -0.108 | n >= 100 |
| BTC | M15 | UP/LOW/WEEKEND | 42 | +0.274 | -0.108 | [-0.420, +0.222] | +0.297 | THIN (under 100) |
| BTC | H1 | DOWN/HIGH/WEEKDAY | 20 | +0.094 | +0.004 | [-0.414, +0.440] | +0.148 | THIN (under 100) |
| BTC | H1 | DOWN/HIGH/WEEKEND | 5 | +0.006 | -0.127 | — | -0.037 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKDAY | 4 | -0.341 | -0.534 | — | -0.237 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKEND | 3 | -1.000 | -1.276 | — | -0.550 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 57 | -0.076 | -0.181 | [-0.414, +0.049] | -0.022 | THIN (under 100) |
| BTC | H1 | FLAT/HIGH/WEEKEND | 24 | +0.121 | -0.065 | [-0.523, +0.377] | +0.030 | THIN (under 100) |
| BTC | H1 | FLAT/LOW/WEEKDAY | 61 | -0.051 | -0.207 | [-0.471, +0.067] | -0.024 | THIN (under 100) |
| BTC | H1 | FLAT/LOW/WEEKEND | 16 | +0.284 | +0.057 | — | +0.340 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKDAY | 29 | -0.379 | -0.484 | [-0.729, -0.253] | -0.444 | THIN (under 100) |
| BTC | H1 | UP/HIGH/WEEKEND | 20 | +0.542 | +0.343 | [-0.187, +0.813] | +0.494 | THIN (under 100) |
| BTC | H1 | UP/LOW/WEEKDAY | 41 | -0.178 | -0.309 | [-0.560, -0.011] | -0.129 | THIN (under 100) |
| BTC | H1 | UP/LOW/WEEKEND | 15 | -0.386 | -0.563 | — | -0.417 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKDAY | 9 | +0.044 | -0.001 | — | +0.188 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKEND | 3 | +0.074 | +0.016 | — | -0.055 | CANNOT SEPARATE |
| BTC | H4 | DOWN/LOW/WEEKDAY | 1 | -1.000 | -1.102 | — | -0.737 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKDAY | 20 | +0.159 | +0.108 | [-0.276, +0.497] | +0.173 | THIN (under 100) |
| BTC | H4 | FLAT/HIGH/WEEKEND | 4 | +0.394 | +0.345 | — | +0.419 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKDAY | 16 | +0.158 | +0.078 | — | +0.061 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKEND | 5 | -0.635 | -0.707 | — | -0.783 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKDAY | 12 | -0.434 | -0.481 | — | -0.597 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKEND | 4 | -0.410 | -0.479 | — | -0.552 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKDAY | 13 | -0.051 | -0.115 | — | -0.181 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKEND | 4 | +0.226 | +0.169 | — | -0.136 | CANNOT SEPARATE |
| ETH | M1 | DOWN/HIGH/WEEKDAY | 4320 | -0.024 | -0.838 | [-0.916, -0.763] | +0.019 | n >= 100 |
| ETH | M1 | DOWN/HIGH/WEEKEND | 1754 | +0.005 | -1.204 | [-1.391, -1.021] | +0.070 | n >= 100 |
| ETH | M1 | DOWN/LOW/WEEKDAY | 419 | +0.019 | -1.908 | [-2.343, -1.122] | +0.504 | n >= 100 |
| ETH | M1 | DOWN/LOW/WEEKEND | 108 | -0.029 | -3.385 | [-3.782, -3.080] | +1.342 | n >= 100 |
| ETH | M1 | FLAT/HIGH/WEEKDAY | 4083 | -0.014 | -0.984 | [-1.065, -0.906] | +0.072 | n >= 100 |
| ETH | M1 | FLAT/HIGH/WEEKEND | 1639 | -0.028 | -1.442 | [-1.649, -1.239] | +0.140 | n >= 100 |
| ETH | M1 | FLAT/LOW/WEEKDAY | 2816 | -0.026 | -1.380 | [-1.594, -1.188] | +0.149 | n >= 100 |
| ETH | M1 | FLAT/LOW/WEEKEND | 1088 | -0.075 | -2.123 | [-2.568, -1.780] | +0.667 | n >= 100 |
| ETH | M1 | UP/HIGH/WEEKDAY | 4263 | -0.052 | -0.941 | [-1.066, -0.830] | +0.021 | n >= 100 |
| ETH | M1 | UP/HIGH/WEEKEND | 1928 | +0.024 | -1.304 | [-1.498, -1.117] | +0.205 | n >= 100 |
| ETH | M1 | UP/LOW/WEEKDAY | 2447 | -0.004 | -0.855 | [-0.952, -0.763] | +0.055 | n >= 100 |
| ETH | M1 | UP/LOW/WEEKEND | 982 | -0.070 | -1.172 | [-1.412, -0.988] | +0.072 | n >= 100 |
| ETH | M5 | DOWN/HIGH/WEEKDAY | 651 | +0.035 | -0.273 | [-0.363, -0.193] | +0.052 | n >= 100 |
| ETH | M5 | DOWN/HIGH/WEEKEND | 267 | -0.031 | -0.498 | [-0.638, -0.349] | -0.012 | n >= 100 |
| ETH | M5 | DOWN/LOW/WEEKDAY | 84 | -0.024 | -0.783 | [-1.196, -0.556] | +0.031 | THIN (under 100) |
| ETH | M5 | DOWN/LOW/WEEKEND | 23 | -0.268 | -1.641 | [-1.991, -1.321] | -0.030 | THIN (under 100) |
| ETH | M5 | FLAT/HIGH/WEEKDAY | 608 | -0.067 | -0.451 | [-0.552, -0.352] | -0.038 | n >= 100 |
| ETH | M5 | FLAT/HIGH/WEEKEND | 275 | +0.017 | -0.530 | [-0.643, -0.408] | +0.083 | n >= 100 |
| ETH | M5 | FLAT/LOW/WEEKDAY | 440 | +0.069 | -0.462 | [-0.565, -0.356] | +0.097 | n >= 100 |
| ETH | M5 | FLAT/LOW/WEEKEND | 178 | -0.082 | -0.901 | [-1.114, -0.679] | +0.026 | n >= 100 |
| ETH | M5 | UP/HIGH/WEEKDAY | 694 | -0.003 | -0.345 | [-0.445, -0.241] | +0.023 | n >= 100 |
| ETH | M5 | UP/HIGH/WEEKEND | 341 | +0.080 | -0.444 | [-0.568, -0.319] | +0.093 | n >= 100 |
| ETH | M5 | UP/LOW/WEEKDAY | 388 | -0.018 | -0.346 | [-0.441, -0.252] | +0.007 | n >= 100 |
| ETH | M5 | UP/LOW/WEEKEND | 152 | +0.040 | -0.423 | [-0.637, -0.230] | +0.022 | n >= 100 |
| ETH | M15 | DOWN/HIGH/WEEKDAY | 265 | -0.027 | -0.199 | [-0.338, -0.065] | -0.015 | n >= 100 |
| ETH | M15 | DOWN/HIGH/WEEKEND | 131 | -0.129 | -0.400 | [-0.611, -0.205] | -0.104 | n >= 100 |
| ETH | M15 | DOWN/LOW/WEEKDAY | 37 | +0.235 | -0.098 | [-0.435, +0.655] | +0.319 | THIN (under 100) |
| ETH | M15 | DOWN/LOW/WEEKEND | 7 | -0.137 | -0.748 | — | -0.436 | CANNOT SEPARATE |
| ETH | M15 | FLAT/HIGH/WEEKDAY | 262 | -0.030 | -0.240 | [-0.385, -0.103] | +0.007 | n >= 100 |
| ETH | M15 | FLAT/HIGH/WEEKEND | 123 | +0.012 | -0.315 | [-0.571, -0.083] | +0.060 | n >= 100 |
| ETH | M15 | FLAT/LOW/WEEKDAY | 170 | -0.036 | -0.322 | [-0.517, -0.143] | +0.001 | n >= 100 |
| ETH | M15 | FLAT/LOW/WEEKEND | 98 | -0.147 | -0.639 | [-0.862, -0.425] | -0.134 | THIN (under 100) |
| ETH | M15 | UP/HIGH/WEEKDAY | 278 | -0.070 | -0.265 | [-0.426, -0.120] | -0.074 | n >= 100 |
| ETH | M15 | UP/HIGH/WEEKEND | 134 | -0.094 | -0.404 | [-0.619, -0.212] | -0.042 | n >= 100 |
| ETH | M15 | UP/LOW/WEEKDAY | 151 | -0.009 | -0.199 | [-0.408, +0.045] | +0.028 | n >= 100 |
| ETH | M15 | UP/LOW/WEEKEND | 68 | +0.068 | -0.194 | [-0.447, +0.067] | -0.059 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 46 | -0.004 | -0.077 | [-0.406, +0.288] | -0.010 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKEND | 26 | -0.334 | -0.433 | [-0.723, -0.157] | -0.354 | THIN (under 100) |
| ETH | H1 | DOWN/LOW/WEEKDAY | 5 | -0.114 | -0.219 | — | -0.085 | CANNOT SEPARATE |
| ETH | H1 | DOWN/LOW/WEEKEND | 3 | +0.544 | +0.194 | — | -0.284 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 44 | -0.039 | -0.124 | [-0.407, +0.174] | -0.027 | THIN (under 100) |
| ETH | H1 | FLAT/HIGH/WEEKEND | 19 | -0.242 | -0.351 | — | -0.189 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKDAY | 32 | +0.104 | -0.016 | [-0.383, +0.428] | +0.174 | THIN (under 100) |
| ETH | H1 | FLAT/LOW/WEEKEND | 22 | +0.299 | +0.112 | [-0.282, +0.554] | +0.379 | THIN (under 100) |
| ETH | H1 | UP/HIGH/WEEKDAY | 48 | -0.148 | -0.234 | [-0.475, +0.012] | -0.195 | THIN (under 100) |
| ETH | H1 | UP/HIGH/WEEKEND | 19 | -0.269 | -0.381 | — | -0.227 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKDAY | 31 | +0.089 | +0.007 | [-0.407, +0.416] | -0.069 | THIN (under 100) |
| ETH | H1 | UP/LOW/WEEKEND | 8 | +0.777 | +0.696 | — | +0.643 | CANNOT SEPARATE |
| ETH | H4 | DOWN/HIGH/WEEKDAY | 12 | -0.006 | -0.039 | — | -0.125 | CANNOT SEPARATE |
| ETH | H4 | DOWN/HIGH/WEEKEND | 1 | -0.034 | -0.053 | — | +0.127 | CANNOT SEPARATE |
| ETH | H4 | DOWN/LOW/WEEKDAY | 1 | -1.000 | -1.112 | — | -0.353 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKDAY | 18 | -0.191 | -0.243 | — | -0.212 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKEND | 3 | -0.598 | -0.654 | — | -0.452 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKDAY | 9 | -0.479 | -0.554 | — | -0.347 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKEND | 2 | -1.000 | -1.061 | — | -0.888 | CANNOT SEPARATE |
| ETH | H4 | UP/HIGH/WEEKDAY | 20 | +0.027 | -0.013 | [-0.483, +0.419] | -0.058 | THIN (under 100) |
| ETH | H4 | UP/HIGH/WEEKEND | 4 | +0.136 | +0.102 | — | +0.006 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKDAY | 6 | +0.212 | +0.172 | — | -0.094 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKEND | 2 | -0.426 | -0.457 | — | -0.871 | CANNOT SEPARATE |
| SOL | M1 | DOWN/HIGH/WEEKDAY | 2668 | +0.009 | -0.515 | [-0.599, -0.440] | +0.041 | n >= 100 |
| SOL | M1 | DOWN/HIGH/WEEKEND | 1067 | +0.004 | -0.727 | [-0.817, -0.640] | +0.043 | n >= 100 |
| SOL | M1 | DOWN/LOW/WEEKDAY | 1143 | +0.026 | -0.644 | [-0.728, -0.565] | +0.067 | n >= 100 |
| SOL | M1 | DOWN/LOW/WEEKEND | 475 | -0.024 | -0.977 | [-1.114, -0.841] | +0.042 | n >= 100 |
| SOL | M1 | FLAT/HIGH/WEEKDAY | 1235 | -0.037 | -0.591 | [-0.659, -0.520] | -0.020 | n >= 100 |
| SOL | M1 | FLAT/HIGH/WEEKEND | 590 | +0.047 | -0.665 | [-0.789, -0.542] | +0.094 | n >= 100 |
| SOL | M1 | FLAT/LOW/WEEKDAY | 2201 | -0.040 | -0.789 | [-0.837, -0.733] | +0.007 | n >= 100 |
| SOL | M1 | FLAT/LOW/WEEKEND | 1108 | -0.024 | -0.976 | [-1.083, -0.861] | +0.060 | n >= 100 |
| SOL | M1 | UP/HIGH/WEEKDAY | 2538 | -0.014 | -0.446 | [-0.495, -0.394] | +0.011 | n >= 100 |
| SOL | M1 | UP/HIGH/WEEKEND | 1089 | -0.019 | -0.593 | [-0.688, -0.491] | +0.008 | n >= 100 |
| SOL | M1 | UP/LOW/WEEKDAY | 4711 | +0.006 | -0.600 | [-0.665, -0.536] | +0.053 | n >= 100 |
| SOL | M1 | UP/LOW/WEEKEND | 1602 | -0.079 | -0.862 | [-0.934, -0.788] | -0.034 | n >= 100 |
| SOL | M5 | DOWN/HIGH/WEEKDAY | 641 | -0.005 | -0.238 | [-0.354, -0.122] | +0.000 | n >= 100 |
| SOL | M5 | DOWN/HIGH/WEEKEND | 266 | +0.006 | -0.327 | [-0.494, -0.172] | +0.006 | n >= 100 |
| SOL | M5 | DOWN/LOW/WEEKDAY | 297 | -0.069 | -0.364 | [-0.539, -0.199] | -0.078 | n >= 100 |
| SOL | M5 | DOWN/LOW/WEEKEND | 124 | +0.258 | -0.170 | [-0.363, +0.007] | +0.252 | n >= 100 |
| SOL | M5 | FLAT/HIGH/WEEKDAY | 317 | +0.015 | -0.232 | [-0.321, -0.147] | -0.012 | n >= 100 |
| SOL | M5 | FLAT/HIGH/WEEKEND | 145 | +0.054 | -0.244 | [-0.399, -0.106] | +0.054 | n >= 100 |
| SOL | M5 | FLAT/LOW/WEEKDAY | 545 | +0.077 | -0.267 | [-0.343, -0.185] | +0.101 | n >= 100 |
| SOL | M5 | FLAT/LOW/WEEKEND | 273 | -0.090 | -0.512 | [-0.676, -0.348] | -0.068 | n >= 100 |
| SOL | M5 | UP/HIGH/WEEKDAY | 634 | +0.016 | -0.172 | [-0.269, -0.079] | +0.030 | n >= 100 |
| SOL | M5 | UP/HIGH/WEEKEND | 266 | -0.026 | -0.271 | [-0.435, -0.100] | -0.010 | n >= 100 |
| SOL | M5 | UP/LOW/WEEKDAY | 1177 | -0.006 | -0.274 | [-0.352, -0.199] | +0.019 | n >= 100 |
| SOL | M5 | UP/LOW/WEEKEND | 446 | -0.007 | -0.369 | [-0.472, -0.259] | -0.044 | n >= 100 |
| SOL | M15 | DOWN/HIGH/WEEKDAY | 107 | -0.053 | -0.159 | [-0.393, +0.054] | -0.003 | n >= 100 |
| SOL | M15 | DOWN/HIGH/WEEKEND | 45 | -0.320 | -0.485 | [-0.764, -0.165] | -0.333 | THIN (under 100) |
| SOL | M15 | DOWN/LOW/WEEKDAY | 50 | +0.055 | -0.088 | [-0.360, +0.153] | +0.073 | THIN (under 100) |
| SOL | M15 | DOWN/LOW/WEEKEND | 26 | +0.127 | -0.074 | [-0.620, +0.430] | +0.104 | THIN (under 100) |
| SOL | M15 | FLAT/HIGH/WEEKDAY | 66 | -0.087 | -0.199 | [-0.386, +0.053] | -0.037 | THIN (under 100) |
| SOL | M15 | FLAT/HIGH/WEEKEND | 25 | -0.033 | -0.184 | [-0.560, +0.210] | -0.122 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKDAY | 101 | -0.001 | -0.149 | [-0.333, +0.020] | +0.010 | n >= 100 |
| SOL | M15 | FLAT/LOW/WEEKEND | 52 | -0.288 | -0.512 | [-0.798, -0.232] | -0.265 | THIN (under 100) |
| SOL | M15 | UP/HIGH/WEEKDAY | 125 | -0.017 | -0.106 | [-0.237, +0.039] | -0.014 | n >= 100 |
| SOL | M15 | UP/HIGH/WEEKEND | 46 | -0.037 | -0.153 | [-0.413, +0.179] | -0.034 | THIN (under 100) |
| SOL | M15 | UP/LOW/WEEKDAY | 209 | -0.044 | -0.171 | [-0.301, -0.049] | -0.031 | n >= 100 |
| SOL | M15 | UP/LOW/WEEKEND | 95 | -0.191 | -0.373 | [-0.554, -0.183] | -0.157 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 54 | -0.125 | -0.187 | [-0.473, +0.078] | -0.154 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKEND | 13 | -0.371 | -0.445 | — | -0.178 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKDAY | 25 | -0.188 | -0.275 | [-0.771, +0.268] | -0.193 | THIN (under 100) |
| SOL | H1 | DOWN/LOW/WEEKEND | 9 | +0.557 | +0.479 | — | +0.579 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 24 | -0.234 | -0.294 | [-0.693, +0.155] | -0.203 | THIN (under 100) |
| SOL | H1 | FLAT/HIGH/WEEKEND | 13 | +0.539 | +0.464 | — | +0.418 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKDAY | 49 | -0.282 | -0.366 | [-0.641, -0.068] | -0.233 | THIN (under 100) |
| SOL | H1 | FLAT/LOW/WEEKEND | 25 | +0.006 | -0.097 | [-0.601, +0.407] | -0.038 | THIN (under 100) |
| SOL | H1 | UP/HIGH/WEEKDAY | 48 | -0.516 | -0.566 | [-0.786, -0.362] | -0.428 | THIN (under 100) |
| SOL | H1 | UP/HIGH/WEEKEND | 13 | +0.208 | +0.146 | — | +0.273 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKDAY | 100 | +0.037 | -0.031 | [-0.236, +0.176] | +0.060 | n >= 100 |
| SOL | H1 | UP/LOW/WEEKEND | 39 | +0.052 | -0.038 | [-0.444, +0.333] | +0.071 | THIN (under 100) |
| SOL | H4 | DOWN/HIGH/WEEKDAY | 11 | -0.113 | -0.138 | — | -0.125 | CANNOT SEPARATE |
| SOL | H4 | DOWN/HIGH/WEEKEND | 4 | -0.254 | -0.284 | — | -0.022 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKDAY | 4 | -0.847 | -0.882 | — | -1.169 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKEND | 1 | +1.263 | +1.219 | — | +1.249 | CANNOT SEPARATE |
| SOL | H4 | FLAT/HIGH/WEEKDAY | 4 | -0.576 | -0.608 | — | -0.564 | CANNOT SEPARATE |
| SOL | H4 | FLAT/HIGH/WEEKEND | 1 | -1.000 | -1.030 | — | -1.012 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKDAY | 12 | +0.307 | +0.263 | — | +0.312 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKEND | 7 | -0.152 | -0.185 | — | -0.449 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKDAY | 11 | +0.248 | +0.225 | — | +0.177 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKEND | 1 | +1.386 | +1.364 | — | +1.253 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKDAY | 28 | +0.055 | +0.022 | [-0.428, +0.447] | +0.081 | THIN (under 100) |
| SOL | H4 | UP/LOW/WEEKEND | 7 | +0.203 | +0.180 | — | +0.041 | CANNOT SEPARATE |

## 6. Known limits

- A pivot is always known late (the lag table below is measured on TRAIN). In a fast move price has left the zone before the plan exists: those plans are skipped, not chased.
- The Terminal's zone is 50–61.8 %; this harness judges a single limit at the 50 % edge. A deeper limit (61.8 %) is a different plan and was NOT tested.
- The zigzag's own ATR is the Terminal's 14-bar mean of true range; the baseline distances use Wilder ATR(14). Both are stated; neither was tuned.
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

| asset | tf | `reversal_atr` | n (VALIDATE) | verdict | flag | why | gross R: real vs random twins (diagnostic) |
|---|---|---|---|---|---|---|---|
| BTC | M1 | 1.5 | 25818 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0 | not different from the twins' (-0.004 [-0.020, +0.012]) |
| BTC | M5 | 1.5 | 5295 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.018 [-0.017, +0.052]) |
| BTC | M15 | 3.0 | 686 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.035 [-0.114, +0.044]) |
| BTC | H1 | 2.0 | 295 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.040 [-0.153, +0.080]) |
| BTC | H4 | 2.0 | 91 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.102 [-0.322, +0.110]) |
| ETH | M1 | 1.5 | 25847 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0 | real gross above the twins' (+0.016, lower bound +0.002) |
| ETH | M5 | 2.0 | 4101 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.028 [-0.001, +0.058]) |
| ETH | M15 | 1.5 | 1724 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.027 [-0.084, +0.034]) |
| ETH | H1 | 2.0 | 303 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.046 [-0.163, +0.079]) |
| ETH | H4 | 2.0 | 78 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.195 [-0.421, +0.022]) |
| SOL | M1 | 2.0 | 20427 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0 | real gross above the twins' (+0.018, lower bound +0.005) |
| SOL | M5 | 1.5 | 5131 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.013 [-0.019, +0.044]) |
| SOL | M15 | 2.5 | 947 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.056 [-0.122, +0.011]) |
| SOL | H1 | 1.5 | 412 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.075 [-0.177, +0.023]) |
| SOL | H4 | 2.0 | 91 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.020 [-0.264, +0.224]) |

Chance alone at 5 % over 15 combinations: about 0.75 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
