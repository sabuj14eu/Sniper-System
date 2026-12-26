# ZigZag pullback plan (plan 5.1) — P1 offline report — USD-M PERPETUAL

Generated 2026-12-26T17:37:57Z · version `p1-perp-v1` · run wall-clock 215.7 s · market PERP · venue Binance · source data.binance.vision USD-M futures 1m klines + fundingRate.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/zigzag_perp.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 15 asset x timeframe combinations the PROVISIONAL verdicts are: NOT ROBUST: 15. See section 7.

## 2. Required data source

Binance USD-M PERPETUAL 1m klines and the funding-rate history, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance's USD-M perpetual's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

Ported from the SignalMesh Terminal `zigzag.py` (zigzag-v2, commit ae89d33); a test compares the port with the Terminal's own code bar for bar.

- **Pivot:** a high is a pivot when it is above the 10 bars before it and price then falls `reversal` x ATR below it before trading above it (a low: the mirror). ATR here is the Terminal's own: the plain 14-bar mean of true range. The pivot EXISTS only from the bar that confirmed it; the search for that bar stops after 300 bars.
- **Confirmed vs developing:** confirmed pivots go into an append-only log. The newest leg (from the last confirmed pivot to the extreme since) is returned apart as `UNCONFIRMED — can move` and makes no plan.
- **Labels:** HH / LH against the previous confirmed high, HL / LL against the previous confirmed low.
- **Plan:** after a confirmed HH whose leg started at a HL: BUY LIMIT in the zone 50%–61.8% of the leg back from the HH; SL = that HL − 0.5 ATR; TP1 = the HH; TP2 = HL + 1.272 x leg. Mirror for a LL from a LH. Not made when the confirming bar already closed beyond the far edge of the zone. Not recorded in the first 150 bars of a continuous run or before 4 pivots.
- **Entry price judged here:** ONE limit at the NEAR edge of the zone (50 % back). That is the price the Terminal's own scorer fills at when price comes into the zone; here it must be traded THROUGH.
- **Cancelled before entry:** a close of the study timeframe beyond the SL (the Terminal's rule). **Horizon:** 60 bars of the study timeframe from the confirming bar, for entry and result together.
- **Tested family:** reversal 2.0 (start value), 1.5, 2.5, 3.0 ATR.

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL| − funding; cost = fee in (2 bps maker for a limit, 5 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `reversal_atr` | why |
|---|---|---|---|
| BTC | M1 | 1.5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 13.37 |
| BTC | M5 | 2.0 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | M15 | 2.0 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.52 |
| BTC | H1 | 2.0 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | H4 | 2.0 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | M1 | 2.0 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 5.77 |
| ETH | M5 | 2.0 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.08 |
| ETH | M15 | 2.5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.97 |
| ETH | H1 | 2.0 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | H4 | 2.0 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | M1 | 2.5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 2.83 |
| SOL | M5 | 1.5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.92 |
| SOL | M15 | 2.5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.11 |
| SOL | H1 | 1.5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 3.77 |
| SOL | H4 | 2.5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.27 |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 4 (2.0, 1.5, 2.5, 3.0); combinations (asset x timeframe) tested: 15; variant runs in total: 60. If nothing here had any edge, a 5 % test over 15 combinations would still pass about **0.75** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 2.0 | 32413 | 285 | 42.7 % | -0.002 [-0.014, +0.010] | -0.535 [-0.597, -0.478] | -1.067 [-1.180, -0.965] | -0.617 | +0.083 [+0.026, +0.134] | +11.95 |
| BTC | M1 | 1.5 **selected** | 39536 | 392 | 43.2 % | -0.000 [-0.012, +0.011] | -0.539 [-0.595, -0.486] | -1.078 [-1.185, -0.971] | -0.623 | +0.084 [+0.034, +0.137] | +13.37 |
| BTC | M1 | 2.5 | 25445 | 192 | 41.4 % | -0.008 [-0.020, +0.004] | -0.530 [-0.593, -0.471] | -1.051 [-1.171, -0.943] | -0.596 | +0.066 [+0.007, +0.122] | +8.54 |
| BTC | M1 | 3.0 | 19505 | 136 | 38.8 % | -0.021 [-0.035, -0.007] | -0.525 [-0.591, -0.463] | -1.029 [-1.154, -0.910] | -0.564 | +0.039 [-0.019, +0.095] | +4.56 |
| BTC | M5 | 2.0 **selected** | 6337 | 25 | 40.8 % | -0.034 [-0.062, -0.007] | -0.257 [-0.296, -0.220] | -0.480 [-0.544, -0.425] | -0.233 | -0.025 [-0.064, +0.011] | -1.85 |
| BTC | M5 | 1.5 | 7836 | 51 | 42.0 % | -0.020 [-0.048, +0.006] | -0.248 [-0.286, -0.214] | -0.476 [-0.536, -0.424] | -0.231 | -0.016 [-0.054, +0.020] | -1.36 |
| BTC | M5 | 2.5 | 4706 | 15 | 38.5 % | -0.042 [-0.072, -0.012] | -0.250 [-0.292, -0.213] | -0.458 [-0.521, -0.402] | -0.233 | -0.017 [-0.055, +0.022] | -1.12 |
| BTC | M5 | 3.0 | 3363 | 8 | 35.2 % | -0.055 [-0.089, -0.019] | -0.244 [-0.285, -0.199] | -0.433 [-0.494, -0.378] | -0.221 | -0.023 [-0.064, +0.019] | -1.31 |
| BTC | M15 | 2.0 **selected** | 1938 | 11 | 44.2 % | +0.017 [-0.031, +0.067] | -0.095 [-0.147, -0.045] | -0.207 [-0.261, -0.153] | -0.131 | +0.036 [-0.014, +0.088] | +1.52 |
| BTC | M15 | 1.5 | 2435 | 12 | 44.6 % | +0.019 [-0.029, +0.069] | -0.097 [-0.148, -0.049] | -0.212 [-0.269, -0.155] | -0.122 | +0.026 [-0.026, +0.076] | +1.20 |
| BTC | M15 | 2.5 | 1487 | 11 | 41.8 % | -0.000 [-0.052, +0.055] | -0.105 [-0.159, -0.051] | -0.209 [-0.262, -0.149] | -0.133 | +0.028 [-0.022, +0.082] | +1.06 |
| BTC | M15 | 3.0 | 1071 | 4 | 37.0 % | -0.022 [-0.086, +0.043] | -0.117 [-0.181, -0.055] | -0.211 [-0.281, -0.145] | -0.126 | +0.009 [-0.055, +0.076] | +0.29 |
| BTC | H1 | 2.0 **selected** | 456 | 0 | 39.0 % | -0.088 [-0.190, +0.006] | -0.140 [-0.239, -0.042] | -0.190 [-0.295, -0.087] | -0.045 | -0.095 [-0.197, +0.014] | -2.02 |
| BTC | H1 | 1.5 | 596 | 0 | 38.8 % | -0.064 [-0.165, +0.040] | -0.119 [-0.222, -0.006] | -0.170 [-0.273, -0.066] | -0.017 | -0.101 [-0.203, +0.006] | -2.43 |
| BTC | H1 | 2.5 | 337 | 0 | 39.2 % | -0.063 [-0.166, +0.041] | -0.113 [-0.223, -0.004] | -0.160 [-0.266, -0.052] | -0.071 | -0.042 [-0.155, +0.070] | -0.77 |
| BTC | H1 | 3.0 | 251 | 0 | 38.2 % | -0.062 [-0.191, +0.057] | -0.106 [-0.236, +0.021] | -0.148 [-0.274, -0.021] | -0.075 | -0.031 [-0.164, +0.095] | -0.49 |
| BTC | H4 | 2.0 **selected** | 117 | 0 | 36.8 % | -0.177 [-0.370, +0.017] | -0.203 [-0.389, -0.014] | -0.226 [-0.408, -0.029] | +0.041 | -0.244 [-0.422, -0.068] | -2.85 |
| BTC | H4 | 1.5 | 143 | 0 | 37.1 % | -0.167 [-0.356, +0.022] | -0.195 [-0.389, -0.003] | -0.219 [-0.421, -0.017] | +0.008 | -0.202 [-0.393, -0.017] | -2.49 |
| BTC | H4 | 2.5 | 89 | 0 | 39.3 % | -0.125 [-0.327, +0.089] | -0.149 [-0.341, +0.067] | -0.170 [-0.381, +0.032] | -0.016 | -0.133 [-0.348, +0.078] | -1.30 |
| BTC | H4 | 3.0 | 60 | 0 | 36.7 % | -0.157 [-0.400, +0.092] | -0.178 [-0.429, +0.086] | -0.197 [-0.455, +0.071] | +0.002 | -0.181 [-0.421, +0.060] | -1.47 |
| ETH | M1 | 2.0 **selected** | 31454 | 212 | 42.5 % | -0.008 [-0.021, +0.004] | -0.423 [-0.477, -0.377] | -0.838 [-0.938, -0.755] | -0.461 | +0.038 [-0.004, +0.076] | +5.77 |
| ETH | M1 | 1.5 | 39024 | 302 | 42.9 % | -0.007 [-0.019, +0.006] | -0.431 [-0.483, -0.384] | -0.856 [-0.951, -0.769] | -0.465 | +0.033 [-0.009, +0.070] | +5.65 |
| ETH | M1 | 2.5 | 24261 | 119 | 41.0 % | -0.011 [-0.025, +0.002] | -0.410 [-0.466, -0.362] | -0.808 [-0.910, -0.714] | -0.443 | +0.033 [-0.009, +0.072] | +4.46 |
| ETH | M1 | 3.0 | 18344 | 94 | 38.4 % | -0.016 [-0.030, -0.001] | -0.392 [-0.445, -0.343] | -0.768 [-0.869, -0.680] | -0.421 | +0.030 [-0.013, +0.069] | +3.62 |
| ETH | M5 | 2.0 **selected** | 6147 | 18 | 41.9 % | -0.014 [-0.040, +0.011] | -0.182 [-0.212, -0.152] | -0.350 [-0.401, -0.310] | -0.183 | +0.001 [-0.032, +0.033] | +0.08 |
| ETH | M5 | 1.5 | 7766 | 32 | 42.4 % | -0.020 [-0.044, +0.004] | -0.195 [-0.226, -0.165] | -0.371 [-0.419, -0.327] | -0.184 | -0.011 [-0.043, +0.019] | -0.92 |
| ETH | M5 | 2.5 | 4548 | 9 | 39.2 % | -0.049 [-0.080, -0.020] | -0.207 [-0.243, -0.173] | -0.363 [-0.411, -0.319] | -0.180 | -0.027 [-0.062, +0.005] | -1.75 |
| ETH | M5 | 3.0 | 3304 | 5 | 34.1 % | -0.069 [-0.103, -0.034] | -0.212 [-0.253, -0.176] | -0.355 [-0.408, -0.305] | -0.169 | -0.043 [-0.083, -0.004] | -2.52 |
| ETH | M15 | 2.0 | 1932 | 12 | 42.1 % | +0.004 [-0.042, +0.047] | -0.085 [-0.132, -0.040] | -0.173 [-0.223, -0.124] | -0.097 | +0.012 [-0.030, +0.055] | +0.49 |
| ETH | M15 | 1.5 | 2452 | 14 | 43.7 % | +0.015 [-0.030, +0.057] | -0.079 [-0.127, -0.032] | -0.172 [-0.222, -0.119] | -0.093 | +0.014 [-0.036, +0.063] | +0.66 |
| ETH | M15 | 2.5 **selected** | 1452 | 3 | 40.5 % | +0.001 [-0.049, +0.051] | -0.081 [-0.131, -0.031] | -0.161 [-0.212, -0.111] | -0.107 | +0.026 [-0.025, +0.079] | +0.97 |
| ETH | M15 | 3.0 | 1025 | 3 | 34.9 % | -0.033 [-0.088, +0.020] | -0.105 [-0.161, -0.052] | -0.176 [-0.234, -0.119] | -0.083 | -0.023 [-0.080, +0.036] | -0.74 |
| ETH | H1 | 2.0 **selected** | 451 | 1 | 39.2 % | -0.119 [-0.225, -0.013] | -0.162 [-0.266, -0.057] | -0.201 [-0.310, -0.092] | -0.060 | -0.102 [-0.209, +0.009] | -2.18 |
| ETH | H1 | 1.5 | 563 | 1 | 39.8 % | -0.113 [-0.206, -0.017] | -0.157 [-0.249, -0.057] | -0.198 [-0.291, -0.099] | -0.037 | -0.120 [-0.211, -0.018] | -2.87 |
| ETH | H1 | 2.5 | 333 | 0 | 36.6 % | -0.117 [-0.223, -0.008] | -0.157 [-0.268, -0.049] | -0.193 [-0.305, -0.077] | -0.071 | -0.087 [-0.203, +0.024] | -1.61 |
| ETH | H1 | 3.0 | 259 | 0 | 33.6 % | -0.099 [-0.210, +0.012] | -0.135 [-0.250, -0.021] | -0.167 [-0.284, -0.051] | -0.046 | -0.089 [-0.206, +0.023] | -1.53 |
| ETH | H4 | 2.0 **selected** | 118 | 0 | 43.2 % | -0.020 [-0.206, +0.166] | -0.049 [-0.231, +0.145] | -0.068 [-0.267, +0.125] | -0.009 | -0.040 [-0.237, +0.148] | -0.42 |
| ETH | H4 | 1.5 | 148 | 0 | 43.2 % | -0.036 [-0.215, +0.144] | -0.065 [-0.241, +0.118] | -0.084 [-0.267, +0.088] | +0.026 | -0.091 [-0.267, +0.081] | -1.12 |
| ETH | H4 | 2.5 | 92 | 0 | 39.1 % | -0.080 [-0.283, +0.117] | -0.106 [-0.317, +0.088] | -0.124 [-0.321, +0.083] | +0.027 | -0.133 [-0.329, +0.060] | -1.37 |
| ETH | H4 | 3.0 | 65 | 0 | 35.4 % | -0.091 [-0.311, +0.119] | -0.117 [-0.323, +0.099] | -0.133 [-0.355, +0.086] | +0.040 | -0.158 [-0.402, +0.075] | -1.35 |
| SOL | M1 | 2.0 | 29135 | 180 | 43.1 % | -0.008 [-0.021, +0.005] | -0.239 [-0.260, -0.216] | -0.470 [-0.507, -0.433] | -0.256 | +0.017 [-0.005, +0.038] | +2.77 |
| SOL | M1 | 1.5 | 36912 | 263 | 43.7 % | -0.007 [-0.019, +0.006] | -0.249 [-0.271, -0.227] | -0.491 [-0.529, -0.454] | -0.264 | +0.015 [-0.005, +0.036] | +2.68 |
| SOL | M1 | 2.5 **selected** | 21892 | 108 | 41.0 % | -0.015 [-0.028, -0.001] | -0.230 [-0.252, -0.207] | -0.445 [-0.484, -0.408] | -0.250 | +0.020 [+0.000, +0.040] | +2.83 |
| SOL | M1 | 3.0 | 16190 | 60 | 37.7 % | -0.018 [-0.033, -0.003] | -0.216 [-0.238, -0.192] | -0.413 [-0.449, -0.377] | -0.234 | +0.018 [-0.004, +0.040] | +2.26 |
| SOL | M5 | 2.0 | 5827 | 5 | 40.8 % | -0.018 [-0.046, +0.011] | -0.114 [-0.144, -0.084] | -0.211 [-0.244, -0.178] | -0.116 | +0.002 [-0.026, +0.031] | +0.14 |
| SOL | M5 | 1.5 **selected** | 7501 | 12 | 41.9 % | -0.006 [-0.034, +0.024] | -0.108 [-0.137, -0.079] | -0.210 [-0.241, -0.179] | -0.119 | +0.011 [-0.019, +0.038] | +0.92 |
| SOL | M5 | 2.5 | 4290 | 5 | 38.5 % | -0.027 [-0.058, +0.004] | -0.115 [-0.146, -0.083] | -0.202 [-0.238, -0.167] | -0.110 | -0.005 [-0.036, +0.027] | -0.33 |
| SOL | M5 | 3.0 | 3060 | 2 | 33.8 % | -0.039 [-0.070, -0.009] | -0.117 [-0.150, -0.085] | -0.195 [-0.228, -0.162] | -0.116 | -0.001 [-0.033, +0.031] | -0.05 |
| SOL | M15 | 2.0 | 1908 | 0 | 41.2 % | -0.000 [-0.045, +0.044] | -0.053 [-0.096, -0.009] | -0.105 [-0.150, -0.061] | -0.073 | +0.021 [-0.026, +0.065] | +0.88 |
| SOL | M15 | 1.5 | 2407 | 3 | 42.2 % | -0.010 [-0.053, +0.036] | -0.065 [-0.111, -0.020] | -0.120 [-0.167, -0.071] | -0.067 | +0.002 [-0.048, +0.049] | +0.10 |
| SOL | M15 | 2.5 **selected** | 1425 | 0 | 40.2 % | +0.008 [-0.043, +0.061] | -0.040 [-0.093, +0.011] | -0.089 [-0.142, -0.032] | -0.070 | +0.030 [-0.024, +0.087] | +1.11 |
| SOL | M15 | 3.0 | 1037 | 1 | 37.7 % | +0.013 [-0.042, +0.074] | -0.030 [-0.089, +0.029] | -0.073 [-0.134, -0.011] | -0.057 | +0.027 [-0.035, +0.085] | +0.89 |
| SOL | H1 | 2.0 | 494 | 1 | 44.7 % | +0.097 [-0.008, +0.206] | +0.073 [-0.038, +0.178] | +0.049 [-0.059, +0.161] | -0.033 | +0.106 [-0.005, +0.213] | +2.33 |
| SOL | H1 | 1.5 **selected** | 633 | 1 | 47.9 % | +0.140 [+0.042, +0.239] | +0.114 [+0.018, +0.214] | +0.090 [-0.015, +0.188] | -0.041 | +0.155 [+0.054, +0.254] | +3.77 |
| SOL | H1 | 2.5 | 362 | 0 | 42.5 % | +0.065 [-0.049, +0.176] | +0.042 [-0.066, +0.152] | +0.020 [-0.086, +0.132] | -0.033 | +0.076 [-0.035, +0.177] | +1.47 |
| SOL | H1 | 3.0 | 271 | 0 | 42.4 % | +0.092 [-0.016, +0.200] | +0.071 [-0.036, +0.180] | +0.052 [-0.052, +0.158] | -0.043 | +0.119 [+0.016, +0.216] | +2.06 |
| SOL | H4 | 2.0 | 116 | 0 | 43.1 % | +0.007 [-0.205, +0.230] | -0.008 [-0.212, +0.207] | -0.020 [-0.232, +0.194] | -0.008 | +0.001 [-0.215, +0.217] | +0.01 |
| SOL | H4 | 1.5 | 156 | 0 | 40.4 % | -0.026 [-0.218, +0.174] | -0.041 [-0.229, +0.156] | -0.053 [-0.255, +0.144] | -0.021 | -0.020 [-0.212, +0.178] | -0.25 |
| SOL | H4 | 2.5 **selected** | 80 | 0 | 40.0 % | +0.027 [-0.178, +0.230] | +0.015 [-0.204, +0.233] | +0.006 [-0.212, +0.220] | -0.012 | +0.027 [-0.158, +0.223] | +0.27 |
| SOL | H4 | 3.0 | 57 | 0 | 33.3 % | -0.075 [-0.307, +0.171] | -0.091 [-0.303, +0.148] | -0.100 [-0.333, +0.125] | -0.043 | -0.048 [-0.285, +0.201] | -0.37 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 1.5 | 26569 | 271 | 41.7 % | -0.027 [-0.043, -0.013] | -0.719 [-0.763, -0.673] | -1.411 [-1.498, -1.326] | -0.773 | +0.054 [+0.015, +0.092] | +7.10 |
| BTC | M5 | 2.0 | 4223 | 7 | 43.6 % | -0.006 [-0.039, +0.028] | -0.290 [-0.329, -0.251] | -0.572 [-0.627, -0.517] | -0.299 | +0.009 [-0.031, +0.050] | +0.56 |
| BTC | M15 | 2.0 | 1289 | 5 | 43.4 % | -0.001 [-0.062, +0.061] | -0.151 [-0.216, -0.084] | -0.301 [-0.369, -0.230] | -0.152 | +0.001 [-0.060, +0.063] | +0.02 |
| BTC | H1 | 2.0 | 291 | 0 | 40.9 % | -0.062 [-0.185, +0.058] | -0.126 [-0.252, -0.000] | -0.190 [-0.314, -0.067] | -0.077 | -0.049 [-0.171, +0.080] | -0.82 |
| BTC | H4 | 2.0 | 90 | 0 | 34.4 % | -0.060 [-0.290, +0.164] | -0.092 [-0.334, +0.131] | -0.118 [-0.342, +0.106] | +0.017 | -0.109 [-0.335, +0.119] | -1.03 |
| ETH | M1 | 2.0 | 21293 | 129 | 42.2 % | -0.000 [-0.016, +0.015] | -0.463 [-0.501, -0.425] | -0.925 [-0.999, -0.862] | -0.506 | +0.043 [+0.013, +0.073] | +5.56 |
| ETH | M5 | 2.0 | 4061 | 8 | 43.0 % | +0.011 [-0.020, +0.040] | -0.175 [-0.210, -0.141] | -0.361 [-0.404, -0.319] | -0.207 | +0.032 [-0.002, +0.066] | +1.92 |
| ETH | M15 | 2.5 | 999 | 2 | 39.8 % | -0.067 [-0.134, +0.001] | -0.162 [-0.233, -0.089] | -0.255 [-0.329, -0.180] | -0.111 | -0.050 [-0.124, +0.021] | -1.57 |
| ETH | H1 | 2.0 | 313 | 0 | 42.5 % | -0.009 [-0.131, +0.115] | -0.055 [-0.171, +0.068] | -0.098 [-0.220, +0.020] | -0.055 | +0.001 [-0.114, +0.126] | +0.02 |
| ETH | H4 | 2.0 | 79 | 0 | 41.8 % | -0.075 [-0.297, +0.160] | -0.101 [-0.327, +0.126] | -0.122 [-0.360, +0.114] | -0.013 | -0.089 [-0.323, +0.137] | -0.79 |
| SOL | M1 | 2.5 | 15533 | 41 | 41.0 % | -0.016 [-0.029, -0.003] | -0.290 [-0.309, -0.271] | -0.564 [-0.595, -0.533] | -0.304 | +0.013 [-0.003, +0.030] | +1.58 |
| SOL | M5 | 1.5 | 5160 | 7 | 45.0 % | +0.007 [-0.026, +0.037] | -0.125 [-0.158, -0.092] | -0.257 [-0.293, -0.219] | -0.136 | +0.011 [-0.026, +0.044] | +0.75 |
| SOL | M15 | 2.5 | 928 | 1 | 41.2 % | -0.060 [-0.122, +0.002] | -0.124 [-0.188, -0.057] | -0.187 [-0.255, -0.120] | -0.082 | -0.042 [-0.106, +0.021] | -1.26 |
| SOL | H1 | 1.5 | 421 | 3 | 39.4 % | -0.063 [-0.165, +0.039] | -0.097 [-0.207, +0.002] | -0.131 [-0.242, -0.023] | -0.060 | -0.037 [-0.149, +0.071] | -0.74 |
| SOL | H4 | 2.5 | 65 | 0 | 35.4 % | -0.005 [-0.232, +0.219] | -0.020 [-0.246, +0.206] | -0.033 [-0.269, +0.191] | +0.010 | -0.030 [-0.263, +0.197] | -0.25 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 50250 | 10320 | 0 | 392 | 16560 | 12195 | 10781 | 0 | 2 | 0.393 | 3.28 |
| BTC | M1 | VALIDATE | 34547 | 7707 | 0 | 271 | 11415 | 7679 | 7475 | 0 | 0 | 0.559 | 3.52 |
| BTC | M5 | TRAIN | 7589 | 1225 | 0 | 25 | 2710 | 1892 | 1735 | 0 | 2 | 0.161 | 3.14 |
| BTC | M5 | VALIDATE | 5093 | 862 | 0 | 7 | 1797 | 1290 | 1136 | 0 | 1 | 0.227 | 3.22 |
| BTC | M15 | TRAIN | 2315 | 366 | 0 | 11 | 818 | 643 | 477 | 0 | 0 | 0.087 | 3.07 |
| BTC | M15 | VALIDATE | 1571 | 276 | 0 | 5 | 545 | 405 | 339 | 0 | 1 | 0.123 | 3.09 |
| BTC | H1 | TRAIN | 575 | 117 | 0 | 0 | 211 | 129 | 116 | 0 | 2 | 0.043 | 3.09 |
| BTC | H1 | VALIDATE | 383 | 92 | 0 | 0 | 133 | 89 | 69 | 0 | 0 | 0.057 | 3.07 |
| BTC | H4 | TRAIN | 151 | 32 | 0 | 0 | 60 | 29 | 28 | 0 | 2 | 0.023 | 3.10 |
| BTC | H4 | VALIDATE | 113 | 20 | 0 | 0 | 39 | 27 | 24 | 0 | 3 | 0.030 | 3.38 |
| ETH | M1 | TRAIN | 38636 | 6968 | 0 | 212 | 12985 | 9469 | 9000 | 0 | 2 | 0.295 | 3.35 |
| ETH | M1 | VALIDATE | 26335 | 4909 | 0 | 129 | 8713 | 6339 | 6241 | 0 | 4 | 0.381 | 3.44 |
| ETH | M5 | TRAIN | 7455 | 1289 | 0 | 18 | 2572 | 1902 | 1673 | 0 | 1 | 0.124 | 3.16 |
| ETH | M5 | VALIDATE | 4934 | 865 | 0 | 8 | 1675 | 1283 | 1103 | 0 | 0 | 0.155 | 3.21 |
| ETH | M15 | TRAIN | 1712 | 256 | 0 | 3 | 593 | 442 | 417 | 0 | 1 | 0.063 | 3.36 |
| ETH | M15 | VALIDATE | 1202 | 201 | 0 | 2 | 431 | 271 | 297 | 0 | 0 | 0.081 | 3.38 |
| ETH | H1 | TRAIN | 582 | 128 | 0 | 1 | 214 | 112 | 125 | 0 | 2 | 0.035 | 3.21 |
| ETH | H1 | VALIDATE | 406 | 91 | 0 | 0 | 125 | 94 | 94 | 0 | 2 | 0.042 | 3.15 |
| ETH | H4 | TRAIN | 145 | 26 | 0 | 0 | 52 | 33 | 33 | 0 | 1 | 0.021 | 3.16 |
| ETH | H4 | VALIDATE | 102 | 22 | 0 | 0 | 38 | 21 | 20 | 0 | 1 | 0.024 | 3.28 |
| SOL | M1 | TRAIN | 26492 | 4489 | 0 | 108 | 8700 | 5978 | 7214 | 1 | 2 | 0.175 | 3.54 |
| SOL | M1 | VALIDATE | 18571 | 2997 | 0 | 41 | 6283 | 4275 | 4975 | 0 | 0 | 0.242 | 3.57 |
| SOL | M5 | TRAIN | 9565 | 2049 | 0 | 12 | 3080 | 2283 | 2138 | 3 | 0 | 0.085 | 3.05 |
| SOL | M5 | VALIDATE | 6573 | 1406 | 0 | 7 | 2150 | 1651 | 1359 | 0 | 0 | 0.117 | 3.02 |
| SOL | M15 | TRAIN | 1696 | 267 | 0 | 0 | 572 | 407 | 446 | 3 | 1 | 0.041 | 3.47 |
| SOL | M15 | VALIDATE | 1127 | 197 | 0 | 1 | 406 | 252 | 270 | 0 | 1 | 0.057 | 3.36 |
| SOL | H1 | TRAIN | 809 | 171 | 0 | 1 | 237 | 233 | 163 | 2 | 2 | 0.022 | 3.16 |
| SOL | H1 | VALIDATE | 557 | 132 | 0 | 3 | 186 | 118 | 117 | 0 | 1 | 0.032 | 3.02 |
| SOL | H4 | TRAIN | 103 | 22 | 0 | 0 | 29 | 22 | 29 | 0 | 1 | 0.011 | 3.62 |
| SOL | H4 | VALIDATE | 75 | 8 | 0 | 0 | 26 | 17 | 22 | 0 | 2 | 0.015 | 3.75 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 39536 | 392 | 378 | -0.000 | -0.010 | -0.010 | -0.539 | -0.554 | -0.554 |
| BTC | M1 | VALIDATE | 26569 | 271 | 265 | -0.027 | -0.037 | -0.037 | -0.719 | -0.735 | -0.736 |
| BTC | M5 | TRAIN | 6337 | 25 | 20 | -0.034 | -0.037 | -0.038 | -0.257 | -0.261 | -0.262 |
| BTC | M5 | VALIDATE | 4223 | 7 | 7 | -0.006 | -0.008 | -0.008 | -0.290 | -0.292 | -0.292 |
| BTC | M15 | TRAIN | 1938 | 11 | 11 | +0.017 | +0.011 | +0.011 | -0.095 | -0.101 | -0.101 |
| BTC | M15 | VALIDATE | 1289 | 5 | 5 | -0.001 | -0.005 | -0.005 | -0.151 | -0.155 | -0.155 |
| BTC | H1 | TRAIN | 456 | 0 | 0 | -0.088 | -0.088 | -0.088 | -0.140 | -0.140 | -0.140 |
| BTC | H1 | VALIDATE | 291 | 0 | 0 | -0.062 | -0.062 | -0.062 | -0.126 | -0.126 | -0.126 |
| BTC | H4 | TRAIN | 117 | 0 | 0 | -0.177 | -0.177 | -0.177 | -0.203 | -0.203 | -0.203 |
| BTC | H4 | VALIDATE | 90 | 0 | 0 | -0.060 | -0.060 | -0.060 | -0.092 | -0.092 | -0.092 |
| ETH | M1 | TRAIN | 31454 | 212 | 205 | -0.008 | -0.014 | -0.014 | -0.423 | -0.433 | -0.433 |
| ETH | M1 | VALIDATE | 21293 | 129 | 126 | -0.000 | -0.006 | -0.006 | -0.463 | -0.471 | -0.471 |
| ETH | M5 | TRAIN | 6147 | 18 | 16 | -0.014 | -0.016 | -0.017 | -0.182 | -0.185 | -0.185 |
| ETH | M5 | VALIDATE | 4061 | 8 | 8 | +0.011 | +0.009 | +0.009 | -0.175 | -0.177 | -0.177 |
| ETH | M15 | TRAIN | 1452 | 3 | 3 | +0.001 | -0.001 | -0.001 | -0.081 | -0.083 | -0.083 |
| ETH | M15 | VALIDATE | 999 | 2 | 2 | -0.067 | -0.069 | -0.069 | -0.162 | -0.164 | -0.164 |
| ETH | H1 | TRAIN | 451 | 1 | 1 | -0.119 | -0.121 | -0.121 | -0.162 | -0.164 | -0.164 |
| ETH | H1 | VALIDATE | 313 | 0 | 0 | -0.009 | -0.009 | -0.009 | -0.055 | -0.055 | -0.055 |
| ETH | H4 | TRAIN | 118 | 0 | 0 | -0.020 | -0.020 | -0.020 | -0.049 | -0.049 | -0.049 |
| ETH | H4 | VALIDATE | 79 | 0 | 0 | -0.075 | -0.075 | -0.075 | -0.101 | -0.101 | -0.101 |
| SOL | M1 | TRAIN | 21892 | 108 | 104 | -0.015 | -0.019 | -0.019 | -0.230 | -0.235 | -0.235 |
| SOL | M1 | VALIDATE | 15533 | 41 | 38 | -0.016 | -0.019 | -0.019 | -0.290 | -0.293 | -0.293 |
| SOL | M5 | TRAIN | 7501 | 12 | 11 | -0.006 | -0.007 | -0.007 | -0.108 | -0.109 | -0.110 |
| SOL | M5 | VALIDATE | 5160 | 7 | 7 | +0.007 | +0.006 | +0.006 | -0.125 | -0.126 | -0.126 |
| SOL | M15 | TRAIN | 1425 | 0 | 0 | +0.008 | +0.008 | +0.008 | -0.040 | -0.040 | -0.040 |
| SOL | M15 | VALIDATE | 928 | 1 | 1 | -0.060 | -0.061 | -0.061 | -0.124 | -0.125 | -0.125 |
| SOL | H1 | TRAIN | 633 | 1 | 0 | +0.140 | +0.140 | +0.138 | +0.114 | +0.114 | +0.113 |
| SOL | H1 | VALIDATE | 421 | 3 | 3 | -0.063 | -0.069 | -0.069 | -0.097 | -0.104 | -0.104 |
| SOL | H4 | TRAIN | 80 | 0 | 0 | +0.027 | +0.027 | +0.027 | +0.015 | +0.015 | +0.015 |
| SOL | H4 | VALIDATE | 65 | 0 | 0 | -0.005 | -0.005 | -0.005 | -0.020 | -0.020 | -0.020 |

### 5.3f Funding (selected variant): the holding cost inside net R

| asset | tf | segment | mean funding in R (+ = paid) | settlements per trade | trades that met a settlement |
|---|---|---|---|---|---|
| BTC | M1 | TRAIN | -0.0000 | 0.05 | 5.1 % |
| BTC | M1 | VALIDATE | +0.0000 | 0.05 | 5.1 % |
| BTC | M5 | TRAIN | +0.0000 | 0.26 | 25.7 % |
| BTC | M5 | VALIDATE | +0.0005 | 0.25 | 24.6 % |
| BTC | M15 | TRAIN | -0.0002 | 0.78 | 61.1 % |
| BTC | M15 | VALIDATE | +0.0003 | 0.73 | 56.4 % |
| BTC | H1 | TRAIN | +0.0028 | 3.11 | 88.6 % |
| BTC | H1 | VALIDATE | +0.0003 | 2.99 | 85.9 % |
| BTC | H4 | TRAIN | +0.0041 | 12.97 | 93.2 % |
| BTC | H4 | VALIDATE | +0.0048 | 11.96 | 97.8 % |
| ETH | M1 | TRAIN | +0.0002 | 0.05 | 5.4 % |
| ETH | M1 | VALIDATE | +0.0001 | 0.05 | 5.5 % |
| ETH | M5 | TRAIN | +0.0004 | 0.26 | 25.7 % |
| ETH | M5 | VALIDATE | +0.0005 | 0.26 | 26.2 % |
| ETH | M15 | TRAIN | +0.0016 | 0.88 | 65.4 % |
| ETH | M15 | VALIDATE | +0.0009 | 0.88 | 66.8 % |
| ETH | H1 | TRAIN | +0.0034 | 3.25 | 89.8 % |
| ETH | H1 | VALIDATE | +0.0023 | 3.05 | 86.9 % |
| ETH | H4 | TRAIN | +0.0096 | 12.75 | 95.8 % |
| ETH | H4 | VALIDATE | +0.0055 | 12.22 | 100.0 % |
| SOL | M1 | TRAIN | -0.0001 | 0.06 | 6.3 % |
| SOL | M1 | VALIDATE | -0.0001 | 0.06 | 6.3 % |
| SOL | M5 | TRAIN | +0.0001 | 0.25 | 24.6 % |
| SOL | M5 | VALIDATE | +0.0002 | 0.23 | 23.0 % |
| SOL | M15 | TRAIN | +0.0002 | 0.89 | 66.4 % |
| SOL | M15 | VALIDATE | +0.0006 | 0.87 | 69.0 % |
| SOL | H1 | TRAIN | +0.0009 | 2.92 | 89.1 % |
| SOL | H1 | VALIDATE | +0.0008 | 2.98 | 90.0 % |
| SOL | H4 | TRAIN | +0.0028 | 14.61 | 97.5 % |
| SOL | H4 | VALIDATE | +0.0020 | 13.75 | 100.0 % |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | -0.000 | -0.011 | +0.011 [-0.000, +0.022] | +0.539 | +0.611 |
| BTC | M1 | VALIDATE | -0.027 | -0.027 | -0.001 [-0.016, +0.014] | +0.692 | +0.746 |
| BTC | M5 | TRAIN | -0.034 | -0.009 | -0.026 [-0.053, +0.002] | +0.223 | +0.224 |
| BTC | M5 | VALIDATE | -0.006 | -0.015 | +0.008 [-0.026, +0.043] | +0.283 | +0.284 |
| BTC | M15 | TRAIN | +0.017 | -0.014 | +0.032 [-0.021, +0.081] | +0.112 | +0.116 |
| BTC | M15 | VALIDATE | -0.001 | -0.001 | -0.001 [-0.060, +0.060] | +0.150 | +0.151 |
| BTC | H1 | TRAIN | -0.088 | +0.006 | -0.095 [-0.196, +0.008] | +0.052 | +0.051 |
| BTC | H1 | VALIDATE | -0.062 | -0.011 | -0.050 [-0.167, +0.075] | +0.064 | +0.066 |
| BTC | H4 | TRAIN | -0.177 | +0.068 | -0.245 [-0.414, -0.053] | +0.027 | +0.027 |
| BTC | H4 | VALIDATE | -0.060 | +0.049 | -0.109 [-0.331, +0.106] | +0.031 | +0.032 |
| ETH | M1 | TRAIN | -0.008 | -0.020 | +0.013 [-0.000, +0.026] | +0.415 | +0.440 |
| ETH | M1 | VALIDATE | -0.000 | -0.027 | +0.027 [+0.011, +0.043] | +0.462 | +0.479 |
| ETH | M5 | TRAIN | -0.014 | -0.014 | +0.000 [-0.024, +0.026] | +0.168 | +0.169 |
| ETH | M5 | VALIDATE | +0.011 | -0.018 | +0.029 [-0.002, +0.061] | +0.186 | +0.189 |
| ETH | M15 | TRAIN | +0.001 | -0.025 | +0.026 [-0.028, +0.074] | +0.082 | +0.082 |
| ETH | M15 | VALIDATE | -0.067 | -0.014 | -0.053 [-0.122, +0.017] | +0.094 | +0.097 |
| ETH | H1 | TRAIN | -0.119 | -0.019 | -0.100 [-0.203, +0.010] | +0.042 | +0.041 |
| ETH | H1 | VALIDATE | -0.009 | -0.008 | -0.001 [-0.119, +0.121] | +0.046 | +0.047 |
| ETH | H4 | TRAIN | -0.020 | +0.019 | -0.038 [-0.231, +0.160] | +0.029 | +0.028 |
| ETH | H4 | VALIDATE | -0.075 | +0.012 | -0.087 [-0.320, +0.128] | +0.026 | +0.025 |
| SOL | M1 | TRAIN | -0.015 | -0.029 | +0.015 [+0.001, +0.029] | +0.215 | +0.220 |
| SOL | M1 | VALIDATE | -0.016 | -0.026 | +0.010 [-0.004, +0.024] | +0.274 | +0.278 |
| SOL | M5 | TRAIN | -0.006 | -0.016 | +0.010 [-0.020, +0.037] | +0.102 | +0.103 |
| SOL | M5 | VALIDATE | +0.007 | -0.004 | +0.011 [-0.022, +0.043] | +0.132 | +0.132 |
| SOL | M15 | TRAIN | +0.008 | -0.021 | +0.030 [-0.021, +0.082] | +0.049 | +0.049 |
| SOL | M15 | VALIDATE | -0.060 | -0.018 | -0.042 [-0.104, +0.019] | +0.064 | +0.064 |
| SOL | H1 | TRAIN | +0.140 | -0.014 | +0.154 [+0.054, +0.252] | +0.026 | +0.026 |
| SOL | H1 | VALIDATE | -0.063 | -0.026 | -0.037 [-0.146, +0.074] | +0.035 | +0.034 |
| SOL | H4 | TRAIN | +0.027 | +0.003 | +0.024 [-0.172, +0.217] | +0.012 | +0.015 |
| SOL | H4 | VALIDATE | -0.005 | +0.026 | -0.031 [-0.250, +0.198] | +0.015 | +0.017 |

### 5.4 How late a pivot is confirmed (TRAIN, bars of the timeframe) and pivot stability on real bars

| asset | tf | variant | pivots | median lag | mean lag | 90th pct | max |
|---|---|---|---|---|---|---|---|
| BTC | M1 | 2.0 | 136443 | 2 | 2.9 | 6 | 27 |
| BTC | M1 | 1.5 | 167533 | 1 | 1.8 | 4 | 18 |
| BTC | M1 | 2.5 | 112612 | 3 | 4.4 | 9 | 35 |
| BTC | M1 | 3.0 | 92524 | 5 | 6.2 | 13 | 51 |
| BTC | M5 | 2.0 | 26536 | 3 | 3.2 | 6 | 23 |
| BTC | M5 | 1.5 | 33248 | 1 | 1.9 | 4 | 17 |
| BTC | M5 | 2.5 | 21425 | 4 | 5.0 | 10 | 31 |
| BTC | M5 | 3.0 | 17089 | 6 | 7.4 | 14 | 48 |
| BTC | M15 | 2.0 | 8723 | 3 | 3.4 | 7 | 27 |
| BTC | M15 | 1.5 | 10972 | 1 | 2.0 | 4 | 16 |
| BTC | M15 | 2.5 | 7071 | 5 | 5.3 | 11 | 25 |
| BTC | M15 | 3.0 | 5616 | 7 | 7.8 | 15 | 42 |
| BTC | H1 | 2.0 | 2143 | 3 | 3.6 | 8 | 19 |
| BTC | H1 | 1.5 | 2688 | 1 | 2.0 | 4 | 13 |
| BTC | H1 | 2.5 | 1731 | 5 | 5.5 | 12 | 24 |
| BTC | H1 | 3.0 | 1408 | 7 | 8.0 | 15 | 31 |
| BTC | H4 | 2.0 | 526 | 3 | 3.6 | 7 | 16 |
| BTC | H4 | 1.5 | 666 | 1 | 2.0 | 4 | 11 |
| BTC | H4 | 2.5 | 434 | 4 | 5.2 | 11 | 20 |
| BTC | H4 | 3.0 | 346 | 7 | 7.5 | 14 | 27 |
| ETH | M1 | 2.0 | 134405 | 2 | 3.0 | 6 | 24 |
| ETH | M1 | 1.5 | 166761 | 1 | 1.9 | 4 | 16 |
| ETH | M1 | 2.5 | 109931 | 4 | 4.5 | 9 | 32 |
| ETH | M1 | 3.0 | 89389 | 5 | 6.5 | 13 | 51 |
| ETH | M5 | 2.0 | 26263 | 3 | 3.3 | 6 | 22 |
| ETH | M5 | 1.5 | 33078 | 1 | 1.9 | 4 | 14 |
| ETH | M5 | 2.5 | 20983 | 4 | 5.2 | 10 | 28 |
| ETH | M5 | 3.0 | 16644 | 7 | 7.5 | 14 | 44 |
| ETH | M15 | 2.0 | 8577 | 3 | 3.4 | 7 | 20 |
| ETH | M15 | 1.5 | 10840 | 1 | 2.0 | 4 | 14 |
| ETH | M15 | 2.5 | 6888 | 5 | 5.5 | 11 | 42 |
| ETH | M15 | 3.0 | 5484 | 7 | 8.0 | 15 | 44 |
| ETH | H1 | 2.0 | 2120 | 3 | 3.6 | 7 | 20 |
| ETH | H1 | 1.5 | 2687 | 1 | 2.0 | 4 | 14 |
| ETH | H1 | 2.5 | 1690 | 5 | 5.6 | 12 | 27 |
| ETH | H1 | 3.0 | 1330 | 7 | 8.0 | 15 | 29 |
| ETH | H4 | 2.0 | 504 | 3 | 3.6 | 7 | 15 |
| ETH | H4 | 1.5 | 635 | 2 | 2.2 | 4 | 11 |
| ETH | H4 | 2.5 | 415 | 5 | 5.6 | 12 | 23 |
| ETH | H4 | 3.0 | 330 | 7 | 7.9 | 15 | 26 |
| SOL | M1 | 2.0 | 124574 | 3 | 3.3 | 7 | 30 |
| SOL | M1 | 1.5 | 157031 | 1 | 2.0 | 4 | 18 |
| SOL | M1 | 2.5 | 100143 | 4 | 5.0 | 10 | 42 |
| SOL | M1 | 3.0 | 79773 | 6 | 7.2 | 14 | 51 |
| SOL | M5 | 2.0 | 24696 | 3 | 3.4 | 7 | 24 |
| SOL | M5 | 1.5 | 31599 | 1 | 2.0 | 4 | 16 |
| SOL | M5 | 2.5 | 19577 | 4 | 5.4 | 11 | 34 |
| SOL | M5 | 3.0 | 15325 | 7 | 7.8 | 15 | 43 |
| SOL | M15 | 2.0 | 8114 | 3 | 3.5 | 7 | 19 |
| SOL | M15 | 1.5 | 10357 | 1 | 2.0 | 4 | 15 |
| SOL | M15 | 2.5 | 6459 | 5 | 5.6 | 11 | 27 |
| SOL | M15 | 3.0 | 5076 | 7 | 8.0 | 15 | 44 |
| SOL | H1 | 2.0 | 2076 | 3 | 3.5 | 7 | 19 |
| SOL | H1 | 1.5 | 2634 | 2 | 2.1 | 4 | 14 |
| SOL | H1 | 2.5 | 1659 | 4 | 5.4 | 11 | 28 |
| SOL | H1 | 3.0 | 1272 | 7 | 7.8 | 15 | 31 |
| SOL | H4 | 2.0 | 497 | 3 | 3.5 | 7 | 21 |
| SOL | H4 | 1.5 | 634 | 1 | 2.1 | 4 | 10 |
| SOL | H4 | 2.5 | 398 | 4 | 5.3 | 10 | 23 |
| SOL | H4 | 3.0 | 314 | 7 | 7.9 | 15 | 34 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ | pivots compared | pivots that differ |
|---|---|---|---|---|---|---|---|
| BTC | M1 | 30000 | 5000 | 1056 | 0 | 3204 | 0 |
| BTC | M5 | 30000 | 5000 | 835 | 0 | 2564 | 0 |
| BTC | M15 | 30000 | 5000 | 804 | 0 | 2438 | 0 |
| BTC | H1 | 13140 | 5000 | 335 | 0 | 1044 | 0 |
| BTC | H4 | 3285 | 3285 | 95 | 0 | 259 | 0 |
| ETH | M1 | 30000 | 5000 | 802 | 0 | 2521 | 0 |
| ETH | M5 | 30000 | 5000 | 843 | 0 | 2579 | 0 |
| ETH | M15 | 30000 | 5000 | 615 | 0 | 1877 | 0 |
| ETH | H1 | 13140 | 5000 | 321 | 0 | 1038 | 0 |
| ETH | H4 | 3285 | 3285 | 81 | 0 | 243 | 0 |
| SOL | M1 | 30000 | 5000 | 622 | 0 | 1969 | 0 |
| SOL | M5 | 30000 | 5000 | 906 | 0 | 2992 | 0 |
| SOL | M15 | 25426 | 5000 | 516 | 0 | 1621 | 0 |
| SOL | H1 | 6356 | 5000 | 189 | 0 | 658 | 0 |
| SOL | H4 | 1589 | 1589 | 39 | 0 | 112 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | M1 | DOWN/HIGH/WEEKDAY | 1291 | +0.052 | -0.370 | [-0.443, -0.305] | +0.074 | n >= 100 |
| BTC | M1 | DOWN/HIGH/WEEKEND | 702 | -0.071 | -0.830 | [-1.044, -0.623] | +0.023 | n >= 100 |
| BTC | M1 | DOWN/LOW/WEEKDAY | 442 | -0.094 | -0.877 | [-1.135, -0.422] | +0.031 | n >= 100 |
| BTC | M1 | DOWN/LOW/WEEKEND | 168 | -0.165 | -1.800 | [-2.231, -0.996] | +0.218 | n >= 100 |
| BTC | M1 | FLAT/HIGH/WEEKDAY | 5493 | -0.021 | -0.511 | [-0.559, -0.462] | +0.012 | n >= 100 |
| BTC | M1 | FLAT/HIGH/WEEKEND | 2057 | -0.000 | -0.767 | [-0.868, -0.665] | +0.081 | n >= 100 |
| BTC | M1 | FLAT/LOW/WEEKDAY | 5033 | -0.015 | -0.738 | [-0.794, -0.681] | +0.052 | n >= 100 |
| BTC | M1 | FLAT/LOW/WEEKEND | 2265 | -0.082 | -1.378 | [-1.540, -1.232] | +0.226 | n >= 100 |
| BTC | M1 | UP/HIGH/WEEKDAY | 2953 | -0.019 | -0.493 | [-0.569, -0.417] | +0.016 | n >= 100 |
| BTC | M1 | UP/HIGH/WEEKEND | 1345 | +0.009 | -0.764 | [-0.947, -0.582] | +0.152 | n >= 100 |
| BTC | M1 | UP/LOW/WEEKDAY | 3536 | -0.058 | -0.659 | [-0.743, -0.577] | -0.022 | n >= 100 |
| BTC | M1 | UP/LOW/WEEKEND | 1284 | -0.038 | -1.029 | [-1.164, -0.906] | +0.070 | n >= 100 |
| BTC | M5 | DOWN/HIGH/WEEKDAY | 186 | +0.188 | +0.027 | [-0.132, +0.203] | +0.207 | n >= 100 |
| BTC | M5 | DOWN/HIGH/WEEKEND | 112 | +0.029 | -0.256 | [-0.430, -0.077] | +0.075 | n >= 100 |
| BTC | M5 | DOWN/LOW/WEEKDAY | 72 | +0.036 | -0.252 | [-0.652, +0.067] | +0.094 | THIN (under 100) |
| BTC | M5 | DOWN/LOW/WEEKEND | 35 | +0.210 | -0.519 | [-0.631, -0.221] | +0.172 | THIN (under 100) |
| BTC | M5 | FLAT/HIGH/WEEKDAY | 815 | -0.018 | -0.218 | [-0.301, -0.136] | -0.006 | n >= 100 |
| BTC | M5 | FLAT/HIGH/WEEKEND | 376 | +0.052 | -0.261 | [-0.421, -0.122] | +0.081 | n >= 100 |
| BTC | M5 | FLAT/LOW/WEEKDAY | 778 | +0.014 | -0.270 | [-0.370, -0.173] | +0.033 | n >= 100 |
| BTC | M5 | FLAT/LOW/WEEKEND | 394 | -0.038 | -0.587 | [-0.770, -0.418] | -0.039 | n >= 100 |
| BTC | M5 | UP/HIGH/WEEKDAY | 458 | -0.078 | -0.266 | [-0.347, -0.187] | -0.084 | n >= 100 |
| BTC | M5 | UP/HIGH/WEEKEND | 233 | -0.004 | -0.331 | [-0.523, -0.147] | +0.017 | n >= 100 |
| BTC | M5 | UP/LOW/WEEKDAY | 554 | -0.077 | -0.308 | [-0.384, -0.231] | -0.055 | n >= 100 |
| BTC | M5 | UP/LOW/WEEKEND | 210 | +0.016 | -0.359 | [-0.506, -0.228] | +0.043 | n >= 100 |
| BTC | M15 | DOWN/HIGH/WEEKDAY | 55 | +0.117 | +0.039 | [-0.256, +0.314] | +0.082 | THIN (under 100) |
| BTC | M15 | DOWN/HIGH/WEEKEND | 35 | -0.007 | -0.170 | [-0.690, +0.322] | +0.017 | THIN (under 100) |
| BTC | M15 | DOWN/LOW/WEEKDAY | 24 | +0.246 | +0.119 | [-0.193, +0.742] | +0.122 | THIN (under 100) |
| BTC | M15 | DOWN/LOW/WEEKEND | 14 | +0.706 | +0.386 | — | +0.692 | CANNOT SEPARATE |
| BTC | M15 | FLAT/HIGH/WEEKDAY | 251 | -0.115 | -0.220 | [-0.363, -0.078] | -0.103 | n >= 100 |
| BTC | M15 | FLAT/HIGH/WEEKEND | 104 | +0.163 | -0.001 | [-0.278, +0.248] | +0.164 | n >= 100 |
| BTC | M15 | FLAT/LOW/WEEKDAY | 234 | -0.045 | -0.198 | [-0.327, -0.065] | -0.011 | n >= 100 |
| BTC | M15 | FLAT/LOW/WEEKEND | 125 | -0.046 | -0.344 | [-0.563, -0.137] | -0.088 | n >= 100 |
| BTC | M15 | UP/HIGH/WEEKDAY | 136 | +0.058 | -0.040 | [-0.220, +0.150] | +0.065 | n >= 100 |
| BTC | M15 | UP/HIGH/WEEKEND | 61 | +0.020 | -0.135 | [-0.432, +0.120] | +0.032 | THIN (under 100) |
| BTC | M15 | UP/LOW/WEEKDAY | 182 | -0.055 | -0.181 | [-0.340, -0.011] | -0.038 | n >= 100 |
| BTC | M15 | UP/LOW/WEEKEND | 68 | +0.082 | -0.113 | [-0.483, +0.211] | +0.025 | THIN (under 100) |
| BTC | H1 | DOWN/HIGH/WEEKDAY | 19 | +0.122 | +0.083 | — | +0.092 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKEND | 5 | -0.454 | -0.513 | — | -0.230 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKDAY | 4 | -0.342 | -0.431 | — | -0.202 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKEND | 3 | -1.000 | -1.138 | — | -1.192 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 57 | -0.041 | -0.090 | [-0.326, +0.142] | -0.060 | THIN (under 100) |
| BTC | H1 | FLAT/HIGH/WEEKEND | 23 | +0.130 | +0.054 | [-0.396, +0.518] | -0.009 | THIN (under 100) |
| BTC | H1 | FLAT/LOW/WEEKDAY | 57 | -0.116 | -0.184 | [-0.425, +0.091] | -0.073 | THIN (under 100) |
| BTC | H1 | FLAT/LOW/WEEKEND | 20 | +0.411 | +0.321 | [-0.098, +0.779] | +0.413 | THIN (under 100) |
| BTC | H1 | UP/HIGH/WEEKDAY | 30 | -0.330 | -0.375 | [-0.626, -0.116] | -0.330 | THIN (under 100) |
| BTC | H1 | UP/HIGH/WEEKEND | 16 | +0.274 | +0.181 | — | +0.278 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKDAY | 45 | -0.201 | -0.266 | [-0.574, +0.064] | -0.120 | THIN (under 100) |
| BTC | H1 | UP/LOW/WEEKEND | 12 | -0.110 | -0.192 | — | -0.008 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKDAY | 9 | +0.048 | +0.030 | — | +0.083 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKEND | 3 | +0.056 | +0.037 | — | +0.071 | CANNOT SEPARATE |
| BTC | H4 | DOWN/LOW/WEEKDAY | 1 | -1.000 | -1.049 | — | -0.854 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKDAY | 17 | +0.048 | +0.035 | — | +0.115 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKEND | 4 | +0.393 | +0.363 | — | +0.278 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKDAY | 18 | +0.152 | +0.112 | — | +0.099 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKEND | 5 | -0.634 | -0.664 | — | -0.401 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKDAY | 13 | -0.328 | -0.362 | — | -0.485 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKEND | 4 | -0.412 | -0.465 | — | -0.551 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKDAY | 12 | -0.165 | -0.205 | — | -0.313 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKEND | 4 | +0.225 | +0.172 | — | -0.114 | CANNOT SEPARATE |
| ETH | M1 | DOWN/HIGH/WEEKDAY | 3543 | +0.018 | -0.322 | [-0.372, -0.274] | +0.042 | n >= 100 |
| ETH | M1 | DOWN/HIGH/WEEKEND | 1489 | +0.025 | -0.466 | [-0.564, -0.363] | +0.057 | n >= 100 |
| ETH | M1 | DOWN/LOW/WEEKDAY | 375 | +0.037 | -0.752 | [-1.021, -0.428] | +0.163 | n >= 100 |
| ETH | M1 | DOWN/LOW/WEEKEND | 110 | +0.020 | -1.405 | [-1.420, -1.389] | +0.376 | n >= 100 |
| ETH | M1 | FLAT/HIGH/WEEKDAY | 3223 | +0.006 | -0.390 | [-0.434, -0.345] | +0.048 | n >= 100 |
| ETH | M1 | FLAT/HIGH/WEEKEND | 1350 | -0.014 | -0.590 | [-0.714, -0.464] | +0.016 | n >= 100 |
| ETH | M1 | FLAT/LOW/WEEKDAY | 2380 | -0.003 | -0.554 | [-0.632, -0.483] | +0.053 | n >= 100 |
| ETH | M1 | FLAT/LOW/WEEKEND | 993 | -0.062 | -0.946 | [-1.188, -0.754] | +0.097 | n >= 100 |
| ETH | M1 | UP/HIGH/WEEKDAY | 3402 | -0.041 | -0.408 | [-0.468, -0.349] | -0.016 | n >= 100 |
| ETH | M1 | UP/HIGH/WEEKEND | 1625 | +0.040 | -0.506 | [-0.614, -0.401] | +0.076 | n >= 100 |
| ETH | M1 | UP/LOW/WEEKDAY | 1947 | +0.010 | -0.335 | [-0.387, -0.277] | +0.036 | n >= 100 |
| ETH | M1 | UP/LOW/WEEKEND | 856 | -0.002 | -0.473 | [-0.591, -0.371] | +0.055 | n >= 100 |
| ETH | M5 | DOWN/HIGH/WEEKDAY | 648 | +0.046 | -0.090 | [-0.167, -0.023] | +0.046 | n >= 100 |
| ETH | M5 | DOWN/HIGH/WEEKEND | 273 | -0.045 | -0.246 | [-0.371, -0.120] | -0.041 | n >= 100 |
| ETH | M5 | DOWN/LOW/WEEKDAY | 79 | -0.018 | -0.324 | [-0.712, -0.204] | +0.026 | THIN (under 100) |
| ETH | M5 | DOWN/LOW/WEEKEND | 23 | -0.281 | -0.847 | [-0.988, -0.693] | -0.232 | THIN (under 100) |
| ETH | M5 | FLAT/HIGH/WEEKDAY | 590 | -0.085 | -0.251 | [-0.341, -0.162] | -0.052 | n >= 100 |
| ETH | M5 | FLAT/HIGH/WEEKEND | 266 | +0.056 | -0.176 | [-0.299, -0.059] | +0.085 | n >= 100 |
| ETH | M5 | FLAT/LOW/WEEKDAY | 444 | +0.073 | -0.144 | [-0.243, -0.038] | +0.117 | n >= 100 |
| ETH | M5 | FLAT/LOW/WEEKEND | 174 | -0.099 | -0.443 | [-0.603, -0.275] | -0.107 | n >= 100 |
| ETH | M5 | UP/HIGH/WEEKDAY | 696 | +0.025 | -0.122 | [-0.212, -0.030] | +0.053 | n >= 100 |
| ETH | M5 | UP/HIGH/WEEKEND | 327 | +0.066 | -0.153 | [-0.252, -0.056] | +0.102 | n >= 100 |
| ETH | M5 | UP/LOW/WEEKDAY | 378 | +0.004 | -0.138 | [-0.245, -0.033] | +0.019 | n >= 100 |
| ETH | M5 | UP/LOW/WEEKEND | 163 | +0.093 | -0.107 | [-0.334, +0.093] | +0.070 | n >= 100 |
| ETH | M15 | DOWN/HIGH/WEEKDAY | 150 | -0.062 | -0.126 | [-0.298, +0.031] | -0.081 | n >= 100 |
| ETH | M15 | DOWN/HIGH/WEEKEND | 67 | +0.027 | -0.073 | [-0.351, +0.189] | +0.053 | THIN (under 100) |
| ETH | M15 | DOWN/LOW/WEEKDAY | 22 | +0.309 | +0.206 | [+0.032, +0.745] | +0.306 | THIN (under 100) |
| ETH | M15 | DOWN/LOW/WEEKEND | 6 | +0.200 | -0.011 | — | +0.077 | CANNOT SEPARATE |
| ETH | M15 | FLAT/HIGH/WEEKDAY | 146 | -0.194 | -0.276 | [-0.410, -0.145] | -0.165 | n >= 100 |
| ETH | M15 | FLAT/HIGH/WEEKEND | 65 | -0.199 | -0.320 | [-0.571, -0.054] | -0.163 | THIN (under 100) |
| ETH | M15 | FLAT/LOW/WEEKDAY | 112 | -0.090 | -0.198 | [-0.426, +0.027] | -0.011 | n >= 100 |
| ETH | M15 | FLAT/LOW/WEEKEND | 57 | -0.088 | -0.267 | [-0.519, -0.012] | -0.062 | THIN (under 100) |
| ETH | M15 | UP/HIGH/WEEKDAY | 169 | -0.069 | -0.145 | [-0.284, +0.005] | -0.041 | n >= 100 |
| ETH | M15 | UP/HIGH/WEEKEND | 85 | -0.108 | -0.227 | [-0.425, -0.032] | -0.063 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKDAY | 80 | +0.052 | -0.021 | [-0.283, +0.218] | +0.040 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKEND | 40 | +0.134 | +0.047 | [-0.316, +0.354] | -0.008 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 45 | -0.066 | -0.098 | [-0.434, +0.246] | +0.015 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKEND | 28 | -0.321 | -0.369 | [-0.719, -0.020] | -0.393 | THIN (under 100) |
| ETH | H1 | DOWN/LOW/WEEKDAY | 5 | -0.440 | -0.500 | — | -0.558 | CANNOT SEPARATE |
| ETH | H1 | DOWN/LOW/WEEKEND | 2 | +1.317 | +1.232 | — | +0.405 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 40 | -0.076 | -0.115 | [-0.423, +0.221] | +0.021 | THIN (under 100) |
| ETH | H1 | FLAT/HIGH/WEEKEND | 19 | -0.128 | -0.183 | — | -0.066 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKDAY | 34 | +0.103 | +0.053 | [-0.352, +0.428] | +0.241 | THIN (under 100) |
| ETH | H1 | FLAT/LOW/WEEKEND | 21 | +0.360 | +0.286 | [-0.144, +0.773] | +0.348 | THIN (under 100) |
| ETH | H1 | UP/HIGH/WEEKDAY | 55 | -0.034 | -0.077 | [-0.319, +0.185] | -0.034 | THIN (under 100) |
| ETH | H1 | UP/HIGH/WEEKEND | 21 | -0.099 | -0.149 | [-0.708, +0.416] | -0.078 | THIN (under 100) |
| ETH | H1 | UP/LOW/WEEKDAY | 33 | +0.091 | +0.049 | [-0.335, +0.454] | -0.025 | THIN (under 100) |
| ETH | H1 | UP/LOW/WEEKEND | 10 | +0.414 | +0.376 | — | +0.188 | CANNOT SEPARATE |
| ETH | H4 | DOWN/HIGH/WEEKDAY | 13 | -0.088 | -0.106 | — | -0.204 | CANNOT SEPARATE |
| ETH | H4 | DOWN/HIGH/WEEKEND | 1 | -0.087 | -0.088 | — | -0.393 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKDAY | 16 | -0.091 | -0.110 | — | -0.136 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKEND | 3 | -0.598 | -0.620 | — | -0.441 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKDAY | 9 | -0.479 | -0.519 | — | -0.382 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKEND | 3 | -1.000 | -1.039 | — | -0.728 | CANNOT SEPARATE |
| ETH | H4 | UP/HIGH/WEEKDAY | 20 | +0.200 | +0.171 | [-0.323, +0.641] | +0.257 | THIN (under 100) |
| ETH | H4 | UP/HIGH/WEEKEND | 5 | +0.124 | +0.098 | — | +0.235 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKDAY | 7 | +0.297 | +0.265 | — | +0.040 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKEND | 2 | -0.427 | -0.451 | — | -0.722 | CANNOT SEPARATE |
| SOL | M1 | DOWN/HIGH/WEEKDAY | 1943 | -0.029 | -0.251 | [-0.304, -0.198] | +0.004 | n >= 100 |
| SOL | M1 | DOWN/HIGH/WEEKEND | 786 | -0.019 | -0.327 | [-0.404, -0.254] | +0.010 | n >= 100 |
| SOL | M1 | DOWN/LOW/WEEKDAY | 958 | -0.018 | -0.309 | [-0.383, -0.226] | +0.013 | n >= 100 |
| SOL | M1 | DOWN/LOW/WEEKEND | 432 | +0.045 | -0.389 | [-0.503, -0.287] | +0.089 | n >= 100 |
| SOL | M1 | FLAT/HIGH/WEEKDAY | 942 | -0.003 | -0.236 | [-0.286, -0.177] | +0.010 | n >= 100 |
| SOL | M1 | FLAT/HIGH/WEEKEND | 432 | +0.125 | -0.163 | [-0.264, -0.060] | +0.171 | n >= 100 |
| SOL | M1 | FLAT/LOW/WEEKDAY | 1620 | -0.025 | -0.348 | [-0.404, -0.285] | -0.000 | n >= 100 |
| SOL | M1 | FLAT/LOW/WEEKEND | 868 | -0.030 | -0.440 | [-0.510, -0.366] | +0.008 | n >= 100 |
| SOL | M1 | UP/HIGH/WEEKDAY | 1862 | -0.007 | -0.186 | [-0.230, -0.143] | +0.019 | n >= 100 |
| SOL | M1 | UP/HIGH/WEEKEND | 809 | +0.004 | -0.236 | [-0.298, -0.172] | +0.032 | n >= 100 |
| SOL | M1 | UP/LOW/WEEKDAY | 3601 | -0.021 | -0.278 | [-0.313, -0.244] | +0.011 | n >= 100 |
| SOL | M1 | UP/LOW/WEEKEND | 1280 | -0.063 | -0.407 | [-0.454, -0.358] | -0.040 | n >= 100 |
| SOL | M5 | DOWN/HIGH/WEEKDAY | 631 | +0.001 | -0.106 | [-0.228, +0.020] | +0.012 | n >= 100 |
| SOL | M5 | DOWN/HIGH/WEEKEND | 252 | +0.016 | -0.133 | [-0.326, +0.027] | +0.051 | n >= 100 |
| SOL | M5 | DOWN/LOW/WEEKDAY | 316 | -0.089 | -0.229 | [-0.402, -0.071] | -0.094 | n >= 100 |
| SOL | M5 | DOWN/LOW/WEEKEND | 129 | +0.240 | +0.039 | [-0.183, +0.258] | +0.220 | n >= 100 |
| SOL | M5 | FLAT/HIGH/WEEKDAY | 325 | +0.054 | -0.059 | [-0.159, +0.038] | +0.018 | n >= 100 |
| SOL | M5 | FLAT/HIGH/WEEKEND | 126 | +0.111 | -0.025 | [-0.178, +0.120] | +0.099 | n >= 100 |
| SOL | M5 | FLAT/LOW/WEEKDAY | 543 | +0.102 | -0.054 | [-0.143, +0.027] | +0.116 | n >= 100 |
| SOL | M5 | FLAT/LOW/WEEKEND | 300 | -0.073 | -0.271 | [-0.433, -0.127] | -0.077 | n >= 100 |
| SOL | M5 | UP/HIGH/WEEKDAY | 607 | +0.005 | -0.081 | [-0.169, +0.002] | +0.031 | n >= 100 |
| SOL | M5 | UP/HIGH/WEEKEND | 270 | -0.000 | -0.115 | [-0.285, +0.063] | +0.024 | n >= 100 |
| SOL | M5 | UP/LOW/WEEKDAY | 1213 | -0.025 | -0.148 | [-0.215, -0.074] | -0.018 | n >= 100 |
| SOL | M5 | UP/LOW/WEEKEND | 448 | -0.021 | -0.187 | [-0.292, -0.088] | -0.054 | n >= 100 |
| SOL | M15 | DOWN/HIGH/WEEKDAY | 101 | -0.093 | -0.141 | [-0.361, +0.060] | -0.096 | n >= 100 |
| SOL | M15 | DOWN/HIGH/WEEKEND | 47 | -0.338 | -0.422 | [-0.699, -0.134] | -0.346 | THIN (under 100) |
| SOL | M15 | DOWN/LOW/WEEKDAY | 57 | +0.049 | -0.019 | [-0.226, +0.219] | +0.083 | THIN (under 100) |
| SOL | M15 | DOWN/LOW/WEEKEND | 25 | +0.198 | +0.107 | [-0.538, +0.637] | +0.187 | THIN (under 100) |
| SOL | M15 | FLAT/HIGH/WEEKDAY | 70 | -0.054 | -0.104 | [-0.279, +0.113] | -0.030 | THIN (under 100) |
| SOL | M15 | FLAT/HIGH/WEEKEND | 26 | -0.057 | -0.132 | [-0.469, +0.235] | -0.050 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKDAY | 91 | -0.089 | -0.161 | [-0.330, +0.015] | -0.030 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKEND | 50 | -0.209 | -0.311 | [-0.569, -0.049] | -0.193 | THIN (under 100) |
| SOL | M15 | UP/HIGH/WEEKDAY | 123 | +0.012 | -0.029 | [-0.183, +0.123] | +0.018 | n >= 100 |
| SOL | M15 | UP/HIGH/WEEKEND | 43 | -0.070 | -0.125 | [-0.347, +0.166] | +0.020 | THIN (under 100) |
| SOL | M15 | UP/LOW/WEEKDAY | 207 | -0.003 | -0.061 | [-0.193, +0.070] | +0.009 | n >= 100 |
| SOL | M15 | UP/LOW/WEEKEND | 88 | -0.137 | -0.224 | [-0.413, -0.056] | -0.128 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 48 | -0.146 | -0.174 | [-0.456, +0.117] | -0.206 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKEND | 13 | -0.374 | -0.409 | — | -0.233 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKDAY | 23 | -0.427 | -0.473 | [-0.831, -0.017] | -0.431 | THIN (under 100) |
| SOL | H1 | DOWN/LOW/WEEKEND | 8 | +0.453 | +0.418 | — | +0.556 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 28 | -0.311 | -0.341 | [-0.708, +0.083] | -0.305 | THIN (under 100) |
| SOL | H1 | FLAT/HIGH/WEEKEND | 18 | +0.606 | +0.577 | — | +0.627 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKDAY | 49 | -0.301 | -0.343 | [-0.603, -0.031] | -0.227 | THIN (under 100) |
| SOL | H1 | FLAT/LOW/WEEKEND | 23 | -0.111 | -0.160 | [-0.633, +0.364] | -0.172 | THIN (under 100) |
| SOL | H1 | UP/HIGH/WEEKDAY | 54 | -0.097 | -0.120 | [-0.499, +0.176] | -0.060 | THIN (under 100) |
| SOL | H1 | UP/HIGH/WEEKEND | 11 | +0.100 | +0.072 | — | +0.271 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKDAY | 105 | +0.060 | +0.025 | [-0.177, +0.228] | +0.101 | n >= 100 |
| SOL | H1 | UP/LOW/WEEKEND | 41 | +0.112 | +0.074 | [-0.352, +0.433] | +0.118 | THIN (under 100) |
| SOL | H4 | DOWN/HIGH/WEEKDAY | 7 | -0.121 | -0.132 | — | -0.186 | CANNOT SEPARATE |
| SOL | H4 | DOWN/HIGH/WEEKEND | 5 | -0.324 | -0.336 | — | -0.076 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKDAY | 4 | -0.853 | -0.859 | — | -0.886 | CANNOT SEPARATE |
| SOL | H4 | FLAT/HIGH/WEEKDAY | 4 | -0.116 | -0.131 | — | -0.138 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKDAY | 7 | +0.162 | +0.149 | — | +0.093 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKEND | 4 | -0.211 | -0.225 | — | -0.361 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKDAY | 8 | +0.288 | +0.270 | — | +0.326 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKEND | 3 | +1.158 | +1.134 | — | +1.092 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKDAY | 20 | +0.029 | +0.010 | [-0.448, +0.420] | +0.020 | THIN (under 100) |
| SOL | H4 | UP/LOW/WEEKEND | 3 | -0.210 | -0.217 | — | -0.547 | CANNOT SEPARATE |

## 6. Known limits

- A pivot is always known late (the lag table below is measured on TRAIN). In a fast move price has left the zone before the plan exists: those plans are skipped, not chased.
- The Terminal's zone is 50–61.8 %; this harness judges a single limit at the 50 % edge. A deeper limit (61.8 %) is a different plan and was NOT tested.
- The zigzag's own ATR is the Terminal's 14-bar mean of true range; the baseline distances use Wilder ATR(14). Both are stated; neither was tuned.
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

| asset | tf | `reversal_atr` | n (VALIDATE) | verdict | flag | why | gross R: real vs random twins (diagnostic) |
|---|---|---|---|---|---|---|---|
| BTC | M1 | 1.5 | 26569 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0 | not different from the twins' (-0.001 [-0.016, +0.014]) |
| BTC | M5 | 2.0 | 4223 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.008 [-0.026, +0.043]) |
| BTC | M15 | 2.0 | 1289 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.001 [-0.060, +0.060]) |
| BTC | H1 | 2.0 | 291 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.050 [-0.167, +0.075]) |
| BTC | H4 | 2.0 | 90 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.109 [-0.331, +0.106]) |
| ETH | M1 | 2.0 | 21293 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0 | real gross above the twins' (+0.027, lower bound +0.011) |
| ETH | M5 | 2.0 | 4061 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.029 [-0.002, +0.061]) |
| ETH | M15 | 2.5 | 999 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.053 [-0.122, +0.017]) |
| ETH | H1 | 2.0 | 313 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.001 [-0.119, +0.121]) |
| ETH | H4 | 2.0 | 79 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.087 [-0.320, +0.128]) |
| SOL | M1 | 2.5 | 15533 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.010 [-0.004, +0.024]) |
| SOL | M5 | 1.5 | 5160 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.011 [-0.022, +0.043]) |
| SOL | M15 | 2.5 | 928 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.042 [-0.104, +0.019]) |
| SOL | H1 | 1.5 | 421 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.037 [-0.146, +0.074]) |
| SOL | H4 | 2.5 | 65 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.031 [-0.250, +0.198]) |

Chance alone at 5 % over 15 combinations: about 0.75 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
