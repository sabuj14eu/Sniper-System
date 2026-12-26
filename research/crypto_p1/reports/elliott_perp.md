# Elliott wave: the two recorded setups (plan 5.6) — P1 offline report — USD-M PERPETUAL

Generated 2026-12-26T17:57:45Z · version `p1-elliott-perp-v1` · run wall-clock 32.7 s · market PERP · venue Binance · source data.binance.vision USD-M futures 1m klines + fundingRate.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/elliott_perp.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 15 asset x timeframe combinations the PROVISIONAL verdicts are: NOT ROBUST: 14, NOT WORTH THE COST: 1. See section 7.

## 2. Required data source

Binance USD-M PERPETUAL 1m klines and the funding-rate history, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance's USD-M perpetual's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

Ported from the SignalMesh Terminal `studies.py` (`elliott`, and the recording rule of `ElliottModule` / elliott-setups-v2, commit ae89d33); a test compares every recorded plan and the count of every event with the Terminal's own.

- **A strict rule set, not the full theory:** counts on confirmed pivots only (strength 8); wave 1 at least 3 ATR; wave 2 inside wave 1 and retracing at least 23.6 %; wave 3 beyond wave 1; wave 4 above wave 1's end; wave 3 not the shortest.
- **Setup A, wave-3 TRIGGER (with the impulse):** the first close beyond the wave-1 end while a 1-2 count is alive. Stop = the wave-2 end; targets 1.0 and 1.618 x wave 1 from the wave-2 end.
- **Setup B, FIVE WAVES DONE (against the impulse):** on the bar that confirms the fifth wave. Stop = the wave-5 end; targets 38.2 % and 61.8 % of the whole move.
- **Horizon:** 2 x the bars the count took (10 to 2000). A trigger whose close is already beyond the first target is not a setup. Wave-4 and wave-5 stages are not setups and are not scored.
- **Entry judged here:** a MARKET fill at the OPEN of the first 1m bar after that bar closed.
- **One variant** (the Terminal's values): plan 5.6 declares no family. The two setups are pooled in the verdict, as the Terminal's journal pools them; section 5.4 shows them apart.

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL| − funding; cost = fee in (2 bps maker for a limit, 5 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `strength` | why |
|---|---|---|---|
| BTC | M1 | 8 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | M5 | 8 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | M15 | 8 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | H1 | 8 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | H4 | 8 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | M1 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.04 |
| ETH | M5 | 8 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | M15 | 8 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | H1 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.54 |
| ETH | H4 | 8 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | M1 | 8 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | M5 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.11 |
| SOL | M15 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.70 |
| SOL | H1 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.14 |
| SOL | H4 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.30 |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 1 (8); combinations (asset x timeframe) tested: 15; variant runs in total: 15. If nothing here had any edge, a 5 % test over 15 combinations would still pass about **0.75** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 8 **selected** | 18601 | 10 | 63.9 % | -0.026 [-0.043, -0.008] | -0.798 [-0.940, -0.676] | -1.570 [-1.858, -1.347] | -0.780 | -0.017 [-0.135, +0.079] | -0.55 |
| BTC | M5 | 8 **selected** | 3458 | 1 | 64.5 % | -0.054 [-0.093, -0.013] | -0.344 [-0.396, -0.294] | -0.635 [-0.719, -0.556] | -0.277 | -0.067 [-0.117, -0.020] | -3.18 |
| BTC | M15 | 8 **selected** | 1054 | 1 | 62.5 % | -0.049 [-0.117, +0.018] | -0.195 [-0.265, -0.127] | -0.344 [-0.417, -0.267] | -0.151 | -0.044 [-0.119, +0.028] | -1.15 |
| BTC | H1 | 8 **selected** | 261 | 0 | 57.9 % | -0.173 [-0.314, -0.042] | -0.251 [-0.384, -0.117] | -0.327 [-0.468, -0.180] | -0.068 | -0.183 [-0.324, -0.036] | -2.45 |
| BTC | H4 | 8 **selected** | 61 | 0 | 63.9 % | +0.015 [-0.273, +0.307] | -0.029 [-0.318, +0.276] | -0.057 [-0.337, +0.241] | +0.076 | -0.105 [-0.381, +0.198] | -0.73 |
| ETH | M1 | 8 **selected** | 18197 | 11 | 64.2 % | -0.003 [-0.022, +0.017] | -0.553 [-0.619, -0.491] | -1.103 [-1.245, -0.987] | -0.565 | +0.012 [-0.044, +0.070] | +1.04 |
| ETH | M5 | 8 **selected** | 3461 | 0 | 65.7 % | -0.007 [-0.045, +0.033] | -0.224 [-0.270, -0.176] | -0.440 [-0.499, -0.381] | -0.220 | -0.004 [-0.049, +0.042] | -0.17 |
| ETH | M15 | 8 **selected** | 1087 | 0 | 64.9 % | -0.067 [-0.129, -0.007] | -0.183 [-0.248, -0.120] | -0.298 [-0.367, -0.228] | -0.114 | -0.069 [-0.137, +0.003] | -1.97 |
| ETH | H1 | 8 **selected** | 259 | 0 | 62.2 % | +0.007 [-0.169, +0.217] | -0.050 [-0.225, +0.147] | -0.102 [-0.283, +0.107] | -0.103 | +0.053 [-0.139, +0.268] | +0.54 |
| ETH | H4 | 8 **selected** | 66 | 0 | 54.5 % | -0.017 [-0.393, +0.450] | -0.053 [-0.408, +0.397] | -0.079 [-0.447, +0.369] | -0.006 | -0.047 [-0.387, +0.454] | -0.21 |
| SOL | M1 | 8 **selected** | 17472 | 2 | 64.0 % | +0.002 [-0.020, +0.024] | -0.346 [-0.380, -0.312] | -0.694 [-0.749, -0.640] | -0.341 | -0.005 [-0.038, +0.027] | -0.46 |
| SOL | M5 | 8 **selected** | 3457 | 1 | 66.9 % | +0.042 [-0.002, +0.090] | -0.099 [-0.145, -0.052] | -0.240 [-0.292, -0.189] | -0.123 | +0.024 [-0.023, +0.074] | +1.11 |
| SOL | M15 | 8 **selected** | 1155 | 0 | 65.4 % | +0.037 [-0.042, +0.110] | -0.037 [-0.117, +0.043] | -0.111 [-0.185, -0.033] | -0.064 | +0.027 [-0.057, +0.107] | +0.70 |
| SOL | H1 | 8 **selected** | 284 | 0 | 67.3 % | +0.083 [-0.051, +0.228] | +0.049 [-0.084, +0.194] | +0.015 [-0.117, +0.155] | -0.034 | +0.083 [-0.055, +0.224] | +1.14 |
| SOL | H4 | 8 **selected** | 61 | 0 | 59.0 % | +0.021 [-0.314, +0.357] | +0.009 [-0.344, +0.374] | -0.006 [-0.360, +0.341] | -0.047 | +0.056 [-0.302, +0.453] | +0.30 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 8 | 12964 | 2 | 63.3 % | +0.009 [-0.013, +0.033] | -1.052 [-1.228, -0.915] | -2.114 [-2.458, -1.841] | -1.095 | +0.043 [-0.036, +0.120] | +1.38 |
| BTC | M5 | 8 | 2420 | 1 | 62.9 % | +0.013 [-0.031, +0.057] | -0.424 [-0.553, -0.331] | -0.861 [-1.119, -0.697] | -0.413 | -0.012 [-0.064, +0.039] | -0.40 |
| BTC | M15 | 8 | 720 | 0 | 62.5 % | -0.009 [-0.095, +0.074] | -0.207 [-0.295, -0.121] | -0.404 [-0.500, -0.312] | -0.186 | -0.021 [-0.110, +0.070] | -0.44 |
| BTC | H1 | 8 | 167 | 0 | 64.1 % | +0.011 [-0.167, +0.204] | -0.073 [-0.253, +0.111] | -0.159 [-0.353, +0.021] | -0.026 | -0.047 [-0.220, +0.143] | -0.46 |
| BTC | H4 | 8 | 46 | 0 | 65.2 % | -0.084 [-0.404, +0.265] | -0.101 [-0.421, +0.217] | -0.139 [-0.455, +0.210] | -0.066 | -0.035 [-0.365, +0.294] | -0.21 |
| ETH | M1 | 8 | 12809 | 0 | 64.8 % | +0.021 [+0.002, +0.040] | -0.657 [-0.781, -0.572] | -1.334 [-1.574, -1.163] | -0.690 | +0.033 [-0.023, +0.102] | +1.15 |
| ETH | M5 | 8 | 2297 | 0 | 65.3 % | +0.038 [-0.010, +0.084] | -0.218 [-0.268, -0.167] | -0.474 [-0.534, -0.416] | -0.231 | +0.013 [-0.038, +0.062] | +0.48 |
| ETH | M15 | 8 | 730 | 0 | 62.6 % | +0.008 [-0.076, +0.089] | -0.126 [-0.211, -0.035] | -0.260 [-0.348, -0.170] | -0.130 | +0.004 [-0.080, +0.096] | +0.09 |
| ETH | H1 | 8 | 172 | 0 | 64.0 % | +0.023 [-0.158, +0.200] | -0.041 [-0.210, +0.135] | -0.103 [-0.279, +0.077] | -0.083 | +0.042 [-0.133, +0.239] | +0.46 |
| ETH | H4 | 8 | 38 | 0 | 57.9 % | +0.394 [-0.332, +1.385] | +0.368 [-0.349, +1.471] | +0.335 [-0.430, +1.292] | -0.079 | +0.447 [-0.287, +1.521] | +0.92 |
| SOL | M1 | 8 | 12937 | 4 | 64.7 % | -0.002 [-0.021, +0.017] | -0.446 [-0.480, -0.415] | -0.891 [-0.946, -0.835] | -0.433 | -0.013 [-0.039, +0.011] | -1.11 |
| SOL | M5 | 8 | 2442 | 0 | 65.2 % | +0.004 [-0.042, +0.048] | -0.178 [-0.224, -0.131] | -0.360 [-0.411, -0.306] | -0.178 | -0.001 [-0.047, +0.046] | -0.03 |
| SOL | M15 | 8 | 779 | 0 | 63.2 % | -0.012 [-0.095, +0.074] | -0.116 [-0.203, -0.030] | -0.221 [-0.309, -0.135] | -0.095 | -0.021 [-0.112, +0.071] | -0.47 |
| SOL | H1 | 8 | 201 | 0 | 62.2 % | +0.009 [-0.133, +0.155] | -0.042 [-0.184, +0.110] | -0.095 [-0.231, +0.055] | -0.016 | -0.026 [-0.182, +0.145] | -0.30 |
| SOL | H4 | 8 | 50 | 0 | 70.0 % | +0.284 [-0.071, +0.625] | +0.263 [-0.082, +0.600] | +0.243 [-0.098, +0.568] | +0.091 | +0.172 [-0.164, +0.514] | +0.89 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 18613 | 0 | 0 | 10 | 9220 | 6166 | 3215 | 0 | 2 | 0.479 | 3.88 |
| BTC | M1 | VALIDATE | 12967 | 0 | 0 | 2 | 6405 | 4283 | 2276 | 0 | 1 | 0.670 | 4.14 |
| BTC | M5 | TRAIN | 3459 | 0 | 0 | 1 | 1703 | 1129 | 626 | 0 | 0 | 0.204 | 3.51 |
| BTC | M5 | VALIDATE | 2421 | 0 | 0 | 1 | 1173 | 810 | 437 | 0 | 0 | 0.291 | 3.58 |
| BTC | M15 | TRAIN | 1055 | 0 | 0 | 1 | 549 | 357 | 148 | 0 | 0 | 0.111 | 3.36 |
| BTC | M15 | VALIDATE | 721 | 0 | 0 | 0 | 363 | 253 | 104 | 0 | 1 | 0.162 | 3.40 |
| BTC | H1 | TRAIN | 262 | 0 | 0 | 0 | 149 | 76 | 36 | 0 | 1 | 0.063 | 3.30 |
| BTC | H1 | VALIDATE | 168 | 0 | 0 | 0 | 90 | 55 | 22 | 0 | 1 | 0.075 | 3.44 |
| BTC | H4 | TRAIN | 63 | 0 | 0 | 0 | 28 | 21 | 12 | 0 | 2 | 0.033 | 3.67 |
| BTC | H4 | VALIDATE | 48 | 0 | 0 | 0 | 26 | 19 | 1 | 0 | 2 | 0.034 | 3.46 |
| ETH | M1 | TRAIN | 18209 | 0 | 0 | 11 | 8988 | 6137 | 3072 | 0 | 1 | 0.370 | 3.77 |
| ETH | M1 | VALIDATE | 12811 | 0 | 0 | 0 | 6190 | 4435 | 2184 | 0 | 2 | 0.485 | 3.88 |
| ETH | M5 | TRAIN | 3462 | 0 | 0 | 0 | 1678 | 1196 | 587 | 0 | 1 | 0.155 | 3.48 |
| ETH | M5 | VALIDATE | 2298 | 0 | 0 | 0 | 1086 | 799 | 412 | 0 | 1 | 0.208 | 3.50 |
| ETH | M15 | TRAIN | 1087 | 0 | 0 | 0 | 560 | 356 | 171 | 0 | 0 | 0.089 | 3.45 |
| ETH | M15 | VALIDATE | 730 | 0 | 0 | 0 | 362 | 242 | 126 | 0 | 0 | 0.114 | 3.41 |
| ETH | H1 | TRAIN | 260 | 0 | 0 | 0 | 136 | 83 | 40 | 0 | 1 | 0.046 | 3.32 |
| ETH | H1 | VALIDATE | 173 | 0 | 0 | 0 | 85 | 61 | 26 | 0 | 1 | 0.052 | 3.42 |
| ETH | H4 | TRAIN | 67 | 0 | 0 | 0 | 37 | 21 | 8 | 0 | 1 | 0.028 | 3.22 |
| ETH | H4 | VALIDATE | 40 | 0 | 0 | 0 | 20 | 14 | 4 | 0 | 2 | 0.029 | 3.56 |
| SOL | M1 | TRAIN | 17476 | 0 | 0 | 2 | 8674 | 5803 | 2995 | 1 | 1 | 0.258 | 3.65 |
| SOL | M1 | VALIDATE | 12942 | 0 | 0 | 4 | 6398 | 4291 | 2248 | 0 | 1 | 0.344 | 3.73 |
| SOL | M5 | TRAIN | 3459 | 0 | 0 | 1 | 1636 | 1188 | 633 | 1 | 0 | 0.112 | 3.48 |
| SOL | M5 | VALIDATE | 2443 | 0 | 0 | 0 | 1193 | 827 | 422 | 0 | 1 | 0.148 | 3.48 |
| SOL | M15 | TRAIN | 1156 | 0 | 0 | 0 | 576 | 413 | 166 | 1 | 0 | 0.059 | 3.41 |
| SOL | M15 | VALIDATE | 780 | 0 | 0 | 0 | 403 | 263 | 113 | 0 | 1 | 0.085 | 3.40 |
| SOL | H1 | TRAIN | 287 | 0 | 0 | 0 | 127 | 107 | 50 | 2 | 1 | 0.027 | 3.31 |
| SOL | H1 | VALIDATE | 204 | 0 | 0 | 0 | 102 | 74 | 25 | 0 | 3 | 0.042 | 3.37 |
| SOL | H4 | TRAIN | 62 | 0 | 0 | 0 | 32 | 20 | 9 | 1 | 0 | 0.014 | 3.52 |
| SOL | H4 | VALIDATE | 51 | 0 | 0 | 0 | 21 | 23 | 6 | 0 | 1 | 0.018 | 3.83 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 18601 | 10 | 6 | -0.026 | -0.026 | -0.026 | -0.798 | -0.798 | -0.798 |
| BTC | M1 | VALIDATE | 12964 | 2 | 2 | +0.009 | +0.009 | +0.009 | -1.052 | -1.052 | -1.052 |
| BTC | M5 | TRAIN | 3458 | 1 | 1 | -0.054 | -0.054 | -0.054 | -0.344 | -0.345 | -0.345 |
| BTC | M5 | VALIDATE | 2420 | 1 | 1 | +0.013 | +0.013 | +0.013 | -0.424 | -0.425 | -0.425 |
| BTC | M15 | TRAIN | 1054 | 1 | 1 | -0.049 | -0.050 | -0.050 | -0.195 | -0.196 | -0.196 |
| BTC | M15 | VALIDATE | 720 | 0 | 0 | -0.009 | -0.009 | -0.009 | -0.207 | -0.207 | -0.207 |
| BTC | H1 | TRAIN | 261 | 0 | 0 | -0.173 | -0.173 | -0.173 | -0.251 | -0.251 | -0.251 |
| BTC | H1 | VALIDATE | 167 | 0 | 0 | +0.011 | +0.011 | +0.011 | -0.073 | -0.073 | -0.073 |
| BTC | H4 | TRAIN | 61 | 0 | 0 | +0.015 | +0.015 | +0.015 | -0.029 | -0.029 | -0.029 |
| BTC | H4 | VALIDATE | 46 | 0 | 0 | -0.084 | -0.084 | -0.084 | -0.101 | -0.101 | -0.101 |
| ETH | M1 | TRAIN | 18197 | 11 | 4 | -0.003 | -0.003 | -0.003 | -0.553 | -0.553 | -0.554 |
| ETH | M1 | VALIDATE | 12809 | 0 | 0 | +0.021 | +0.021 | +0.021 | -0.657 | -0.657 | -0.657 |
| ETH | M5 | TRAIN | 3461 | 0 | 0 | -0.007 | -0.007 | -0.007 | -0.224 | -0.224 | -0.224 |
| ETH | M5 | VALIDATE | 2297 | 0 | 0 | +0.038 | +0.038 | +0.038 | -0.218 | -0.218 | -0.218 |
| ETH | M15 | TRAIN | 1087 | 0 | 0 | -0.067 | -0.067 | -0.067 | -0.183 | -0.183 | -0.183 |
| ETH | M15 | VALIDATE | 730 | 0 | 0 | +0.008 | +0.008 | +0.008 | -0.126 | -0.126 | -0.126 |
| ETH | H1 | TRAIN | 259 | 0 | 0 | +0.007 | +0.007 | +0.007 | -0.050 | -0.050 | -0.050 |
| ETH | H1 | VALIDATE | 172 | 0 | 0 | +0.023 | +0.023 | +0.023 | -0.041 | -0.041 | -0.041 |
| ETH | H4 | TRAIN | 66 | 0 | 0 | -0.017 | -0.017 | -0.017 | -0.053 | -0.053 | -0.053 |
| ETH | H4 | VALIDATE | 38 | 0 | 0 | +0.394 | +0.394 | +0.394 | +0.368 | +0.368 | +0.368 |
| SOL | M1 | TRAIN | 17472 | 2 | 2 | +0.002 | +0.001 | +0.001 | -0.346 | -0.346 | -0.346 |
| SOL | M1 | VALIDATE | 12937 | 4 | 4 | -0.002 | -0.002 | -0.002 | -0.446 | -0.447 | -0.447 |
| SOL | M5 | TRAIN | 3457 | 1 | 1 | +0.042 | +0.042 | +0.042 | -0.099 | -0.099 | -0.099 |
| SOL | M5 | VALIDATE | 2442 | 0 | 0 | +0.004 | +0.004 | +0.004 | -0.178 | -0.178 | -0.178 |
| SOL | M15 | TRAIN | 1155 | 0 | 0 | +0.037 | +0.037 | +0.037 | -0.037 | -0.037 | -0.037 |
| SOL | M15 | VALIDATE | 779 | 0 | 0 | -0.012 | -0.012 | -0.012 | -0.116 | -0.116 | -0.116 |
| SOL | H1 | TRAIN | 284 | 0 | 0 | +0.083 | +0.083 | +0.083 | +0.049 | +0.049 | +0.049 |
| SOL | H1 | VALIDATE | 201 | 0 | 0 | +0.009 | +0.009 | +0.009 | -0.042 | -0.042 | -0.042 |
| SOL | H4 | TRAIN | 61 | 0 | 0 | +0.021 | +0.021 | +0.021 | +0.009 | +0.009 | +0.009 |
| SOL | H4 | VALIDATE | 50 | 0 | 0 | +0.284 | +0.284 | +0.284 | +0.263 | +0.263 | +0.263 |

### 5.3f Funding (selected variant): the holding cost inside net R

| asset | tf | segment | mean funding in R (+ = paid) | settlements per trade | trades that met a settlement |
|---|---|---|---|---|---|
| BTC | M1 | TRAIN | -0.0000 | 0.08 | 7.8 % |
| BTC | M1 | VALIDATE | -0.0003 | 0.08 | 8.3 % |
| BTC | M5 | TRAIN | -0.0001 | 0.38 | 35.7 % |
| BTC | M5 | VALIDATE | +0.0008 | 0.36 | 33.6 % |
| BTC | M15 | TRAIN | -0.0016 | 1.04 | 63.5 % |
| BTC | M15 | VALIDATE | -0.0001 | 1.05 | 63.5 % |
| BTC | H1 | TRAIN | +0.0022 | 4.21 | 86.6 % |
| BTC | H1 | VALIDATE | -0.0018 | 4.44 | 91.6 % |
| BTC | H4 | TRAIN | +0.0163 | 22.28 | 98.4 % |
| BTC | H4 | VALIDATE | -0.0207 | 15.30 | 95.7 % |
| ETH | M1 | TRAIN | +0.0002 | 0.08 | 8.3 % |
| ETH | M1 | VALIDATE | -0.0001 | 0.08 | 7.9 % |
| ETH | M5 | TRAIN | +0.0002 | 0.38 | 36.3 % |
| ETH | M5 | VALIDATE | +0.0002 | 0.38 | 35.7 % |
| ETH | M15 | TRAIN | +0.0014 | 1.12 | 66.3 % |
| ETH | M15 | VALIDATE | +0.0003 | 1.15 | 67.4 % |
| ETH | H1 | TRAIN | +0.0052 | 4.32 | 89.2 % |
| ETH | H1 | VALIDATE | +0.0009 | 4.70 | 90.1 % |
| ETH | H4 | TRAIN | +0.0096 | 18.45 | 100.0 % |
| ETH | H4 | VALIDATE | -0.0076 | 15.84 | 100.0 % |
| SOL | M1 | TRAIN | -0.0003 | 0.08 | 8.5 % |
| SOL | M1 | VALIDATE | +0.0000 | 0.08 | 8.0 % |
| SOL | M5 | TRAIN | -0.0001 | 0.41 | 37.8 % |
| SOL | M5 | VALIDATE | +0.0003 | 0.37 | 35.2 % |
| SOL | M15 | TRAIN | -0.0016 | 1.20 | 68.7 % |
| SOL | M15 | VALIDATE | -0.0002 | 1.12 | 68.0 % |
| SOL | H1 | TRAIN | +0.0011 | 4.38 | 88.7 % |
| SOL | H1 | VALIDATE | -0.0031 | 4.17 | 91.5 % |
| SOL | H4 | TRAIN | -0.0041 | 16.69 | 100.0 % |
| SOL | H4 | VALIDATE | +0.0018 | 18.36 | 96.0 % |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | -0.026 | +0.004 | -0.029 [-0.049, -0.010] | +0.772 | +0.784 |
| BTC | M1 | VALIDATE | +0.009 | +0.016 | -0.007 [-0.034, +0.020] | +1.061 | +1.111 |
| BTC | M5 | TRAIN | -0.054 | -0.002 | -0.051 [-0.094, -0.010] | +0.291 | +0.275 |
| BTC | M5 | VALIDATE | +0.013 | -0.002 | +0.015 [-0.030, +0.059] | +0.438 | +0.411 |
| BTC | M15 | TRAIN | -0.049 | -0.009 | -0.040 [-0.109, +0.031] | +0.147 | +0.142 |
| BTC | M15 | VALIDATE | -0.009 | +0.006 | -0.015 [-0.107, +0.072] | +0.198 | +0.192 |
| BTC | H1 | TRAIN | -0.173 | +0.011 | -0.184 [-0.321, -0.042] | +0.078 | +0.078 |
| BTC | H1 | VALIDATE | +0.011 | +0.062 | -0.050 [-0.220, +0.131] | +0.084 | +0.088 |
| BTC | H4 | TRAIN | +0.015 | +0.114 | -0.098 [-0.360, +0.198] | +0.044 | +0.038 |
| BTC | H4 | VALIDATE | -0.084 | -0.029 | -0.054 [-0.375, +0.283] | +0.017 | +0.037 |
| ETH | M1 | TRAIN | -0.003 | +0.009 | -0.012 [-0.031, +0.007] | +0.550 | +0.574 |
| ETH | M1 | VALIDATE | +0.021 | +0.011 | +0.010 [-0.009, +0.029] | +0.677 | +0.701 |
| ETH | M5 | TRAIN | -0.007 | -0.003 | -0.004 [-0.048, +0.035] | +0.216 | +0.217 |
| ETH | M5 | VALIDATE | +0.038 | +0.021 | +0.018 [-0.029, +0.071] | +0.256 | +0.252 |
| ETH | M15 | TRAIN | -0.067 | -0.001 | -0.066 [-0.133, +0.000] | +0.116 | +0.114 |
| ETH | M15 | VALIDATE | +0.008 | +0.004 | +0.004 [-0.080, +0.094] | +0.134 | +0.134 |
| ETH | H1 | TRAIN | +0.007 | -0.046 | +0.053 [-0.137, +0.260] | +0.057 | +0.058 |
| ETH | H1 | VALIDATE | +0.023 | -0.016 | +0.039 [-0.145, +0.222] | +0.063 | +0.067 |
| ETH | H4 | TRAIN | -0.017 | +0.030 | -0.047 [-0.405, +0.454] | +0.036 | +0.036 |
| ETH | H4 | VALIDATE | +0.394 | -0.036 | +0.430 [-0.290, +1.509] | +0.026 | +0.043 |
| SOL | M1 | TRAIN | +0.002 | +0.011 | -0.010 [-0.032, +0.013] | +0.347 | +0.352 |
| SOL | M1 | VALIDATE | -0.002 | +0.007 | -0.008 [-0.027, +0.010] | +0.445 | +0.440 |
| SOL | M5 | TRAIN | +0.042 | +0.017 | +0.026 [-0.019, +0.072] | +0.141 | +0.140 |
| SOL | M5 | VALIDATE | +0.004 | -0.001 | +0.005 [-0.038, +0.051] | +0.182 | +0.176 |
| SOL | M15 | TRAIN | +0.037 | +0.013 | +0.024 [-0.052, +0.102] | +0.073 | +0.076 |
| SOL | M15 | VALIDATE | -0.012 | +0.009 | -0.021 [-0.109, +0.071] | +0.105 | +0.104 |
| SOL | H1 | TRAIN | +0.083 | +0.002 | +0.081 [-0.050, +0.223] | +0.034 | +0.036 |
| SOL | H1 | VALIDATE | +0.009 | +0.039 | -0.031 [-0.186, +0.137] | +0.050 | +0.055 |
| SOL | H4 | TRAIN | +0.021 | -0.032 | +0.053 [-0.299, +0.433] | +0.012 | +0.014 |
| SOL | H4 | VALIDATE | +0.284 | +0.112 | +0.172 [-0.193, +0.496] | +0.022 | +0.021 |

### 5.4 The two setups apart: "with" = setup A, the wave-3 trigger; "against" = setup B, five waves done (descriptive split; no verdict)

| asset | tf | segment | with: n | with: net R x1 | with: real − baseline | against: n | against: net R x1 | against: real − baseline |
|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 16504 | -0.655 | +0.011 | 2097 | -1.917 | -0.245 |
| BTC | M1 | VALIDATE | 11207 | -0.774 | +0.027 | 1757 | -2.824 | +0.145 |
| BTC | M5 | TRAIN | 3120 | -0.321 | -0.061 | 338 | -0.561 | -0.116 |
| BTC | M5 | VALIDATE | 2120 | -0.322 | -0.001 | 300 | -1.146 | -0.089 |
| BTC | M15 | TRAIN | 931 | -0.204 | -0.067 | 123 | -0.131 | +0.127 |
| BTC | M15 | VALIDATE | 622 | -0.153 | +0.018 | 98 | -0.546 | -0.263 |
| BTC | H1 | TRAIN | 213 | -0.199 | -0.142 | 48 | -0.484 | -0.367 |
| BTC | H1 | VALIDATE | 140 | -0.063 | -0.061 | 27 | -0.125 | +0.027 |
| BTC | H4 | TRAIN | 53 | +0.025 | -0.084 | 8 | -0.385 | -0.241 |
| BTC | H4 | VALIDATE | 39 | +0.046 | +0.121 | 7 | -0.922 | -0.903 |
| ETH | M1 | TRAIN | 15995 | -0.483 | +0.003 | 2202 | -1.065 | +0.076 |
| ETH | M1 | VALIDATE | 11209 | -0.530 | +0.004 | 1600 | -1.544 | +0.237 |
| ETH | M5 | TRAIN | 3050 | -0.215 | -0.016 | 411 | -0.288 | +0.092 |
| ETH | M5 | VALIDATE | 2029 | -0.185 | +0.021 | 268 | -0.467 | -0.046 |
| ETH | M15 | TRAIN | 954 | -0.152 | -0.054 | 133 | -0.404 | -0.177 |
| ETH | M15 | VALIDATE | 629 | -0.139 | -0.034 | 101 | -0.042 | +0.241 |
| ETH | H1 | TRAIN | 202 | -0.083 | -0.029 | 57 | +0.068 | +0.344 |
| ETH | H1 | VALIDATE | 147 | +0.055 | +0.101 | 25 | -0.601 | -0.305 |
| ETH | H4 | TRAIN | 52 | -0.194 | -0.285 | 14 | +0.470 | +0.838 |
| ETH | H4 | VALIDATE | 33 | -0.150 | -0.159 | 5 | +3.789 | +4.447 |
| SOL | M1 | TRAIN | 15116 | -0.280 | +0.000 | 2356 | -0.770 | -0.035 |
| SOL | M1 | VALIDATE | 11111 | -0.363 | -0.008 | 1826 | -0.955 | -0.044 |
| SOL | M5 | TRAIN | 2966 | -0.092 | +0.017 | 491 | -0.143 | +0.067 |
| SOL | M5 | VALIDATE | 2132 | -0.138 | +0.017 | 310 | -0.454 | -0.119 |
| SOL | M15 | TRAIN | 990 | -0.022 | +0.031 | 165 | -0.125 | +0.006 |
| SOL | M15 | VALIDATE | 651 | -0.098 | -0.021 | 128 | -0.211 | -0.023 |
| SOL | H1 | TRAIN | 240 | +0.055 | +0.082 | 44 | +0.016 | +0.089 |
| SOL | H1 | VALIDATE | 160 | +0.046 | +0.070 | 41 | -0.383 | -0.400 |
| SOL | H4 | TRAIN | 51 | +0.083 | +0.103 | 10 | -0.369 | -0.185 |
| SOL | H4 | VALIDATE | 43 | +0.137 | +0.102 | 7 | +1.033 | +0.600 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ |
|---|---|---|---|---|---|
| BTC | M1 | 30000 | 5000 | 462 | 0 |
| BTC | M5 | 30000 | 5000 | 439 | 0 |
| BTC | M15 | 30000 | 5000 | 428 | 0 |
| BTC | H1 | 13140 | 5000 | 182 | 0 |
| BTC | H4 | 3285 | 3285 | 47 | 0 |
| ETH | M1 | 30000 | 5000 | 445 | 0 |
| ETH | M5 | 30000 | 5000 | 413 | 0 |
| ETH | M15 | 30000 | 5000 | 431 | 0 |
| ETH | H1 | 13140 | 5000 | 181 | 0 |
| ETH | H4 | 3285 | 3285 | 45 | 0 |
| SOL | M1 | 30000 | 5000 | 345 | 0 |
| SOL | M5 | 30000 | 5000 | 394 | 0 |
| SOL | M15 | 25426 | 5000 | 359 | 0 |
| SOL | H1 | 6356 | 5000 | 102 | 0 |
| SOL | H4 | 1589 | 1589 | 24 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | M1 | DOWN/HIGH/WEEKDAY | 652 | -0.050 | -0.606 | [-0.759, -0.480] | -0.059 | n >= 100 |
| BTC | M1 | DOWN/HIGH/WEEKEND | 306 | +0.023 | -0.859 | [-1.089, -0.624] | +0.076 | n >= 100 |
| BTC | M1 | DOWN/LOW/WEEKDAY | 219 | +0.123 | -0.988 | [-1.163, -0.751] | +0.104 | n >= 100 |
| BTC | M1 | DOWN/LOW/WEEKEND | 73 | +0.173 | -1.738 | [-2.435, -0.936] | +0.483 | THIN (under 100) |
| BTC | M1 | FLAT/HIGH/WEEKDAY | 2709 | -0.037 | -0.697 | [-0.774, -0.627] | -0.046 | n >= 100 |
| BTC | M1 | FLAT/HIGH/WEEKEND | 1030 | +0.048 | -0.978 | [-1.119, -0.832] | +0.053 | n >= 100 |
| BTC | M1 | FLAT/LOW/WEEKDAY | 2489 | +0.017 | -1.198 | [-1.575, -0.924] | -0.017 | n >= 100 |
| BTC | M1 | FLAT/LOW/WEEKEND | 1145 | -0.025 | -2.542 | [-3.525, -1.768] | +0.076 | n >= 100 |
| BTC | M1 | UP/HIGH/WEEKDAY | 1404 | +0.006 | -0.634 | [-0.741, -0.519] | +0.118 | n >= 100 |
| BTC | M1 | UP/HIGH/WEEKEND | 628 | +0.091 | -0.911 | [-1.129, -0.719] | +0.121 | n >= 100 |
| BTC | M1 | UP/LOW/WEEKDAY | 1705 | -0.025 | -0.859 | [-0.956, -0.743] | -0.042 | n >= 100 |
| BTC | M1 | UP/LOW/WEEKEND | 604 | +0.203 | -1.524 | [-2.056, -1.096] | +0.609 | n >= 100 |
| BTC | M5 | DOWN/HIGH/WEEKDAY | 106 | +0.194 | -0.189 | [-0.552, +0.139] | +0.218 | n >= 100 |
| BTC | M5 | DOWN/HIGH/WEEKEND | 59 | -0.119 | -0.469 | [-0.755, -0.144] | -0.146 | THIN (under 100) |
| BTC | M5 | DOWN/LOW/WEEKDAY | 42 | +0.248 | -0.142 | [-0.532, +0.181] | +0.186 | THIN (under 100) |
| BTC | M5 | DOWN/LOW/WEEKEND | 11 | -0.157 | -0.874 | — | -0.097 | CANNOT SEPARATE |
| BTC | M5 | FLAT/HIGH/WEEKDAY | 515 | -0.010 | -0.316 | [-0.459, -0.175] | -0.033 | n >= 100 |
| BTC | M5 | FLAT/HIGH/WEEKEND | 180 | -0.027 | -0.426 | [-0.603, -0.262] | -0.059 | n >= 100 |
| BTC | M5 | FLAT/LOW/WEEKDAY | 463 | +0.101 | -0.580 | [-1.137, -0.221] | +0.027 | n >= 100 |
| BTC | M5 | FLAT/LOW/WEEKEND | 211 | -0.124 | -0.795 | [-0.957, -0.631] | -0.087 | n >= 100 |
| BTC | M5 | UP/HIGH/WEEKDAY | 258 | -0.027 | -0.266 | [-0.405, -0.129] | -0.009 | n >= 100 |
| BTC | M5 | UP/HIGH/WEEKEND | 121 | -0.071 | -0.500 | [-0.765, -0.249] | -0.085 | n >= 100 |
| BTC | M5 | UP/LOW/WEEKDAY | 333 | +0.050 | -0.280 | [-0.419, -0.142] | +0.008 | n >= 100 |
| BTC | M5 | UP/LOW/WEEKEND | 121 | -0.016 | -0.543 | [-0.774, -0.295] | -0.050 | n >= 100 |
| BTC | M15 | DOWN/HIGH/WEEKDAY | 32 | +0.023 | -0.121 | [-0.402, +0.225] | +0.012 | THIN (under 100) |
| BTC | M15 | DOWN/HIGH/WEEKEND | 20 | +0.267 | +0.057 | [-0.580, +0.671] | +0.288 | THIN (under 100) |
| BTC | M15 | DOWN/LOW/WEEKDAY | 10 | -0.111 | -0.296 | — | -0.034 | CANNOT SEPARATE |
| BTC | M15 | DOWN/LOW/WEEKEND | 2 | +0.419 | -0.211 | — | +0.026 | CANNOT SEPARATE |
| BTC | M15 | FLAT/HIGH/WEEKDAY | 167 | -0.119 | -0.271 | [-0.437, -0.085] | -0.084 | n >= 100 |
| BTC | M15 | FLAT/HIGH/WEEKEND | 60 | +0.168 | -0.072 | [-0.406, +0.234] | +0.077 | THIN (under 100) |
| BTC | M15 | FLAT/LOW/WEEKDAY | 139 | +0.058 | -0.139 | [-0.345, +0.080] | +0.028 | n >= 100 |
| BTC | M15 | FLAT/LOW/WEEKEND | 62 | -0.130 | -0.508 | [-0.835, -0.149] | -0.181 | THIN (under 100) |
| BTC | M15 | UP/HIGH/WEEKDAY | 77 | +0.099 | -0.034 | [-0.283, +0.299] | +0.132 | THIN (under 100) |
| BTC | M15 | UP/HIGH/WEEKEND | 35 | -0.029 | -0.241 | [-0.631, +0.153] | -0.057 | THIN (under 100) |
| BTC | M15 | UP/LOW/WEEKDAY | 81 | -0.076 | -0.233 | [-0.412, -0.058] | -0.115 | THIN (under 100) |
| BTC | M15 | UP/LOW/WEEKEND | 35 | -0.083 | -0.356 | [-0.684, -0.044] | -0.078 | THIN (under 100) |
| BTC | H1 | DOWN/HIGH/WEEKDAY | 6 | -0.677 | -0.726 | — | -0.635 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKEND | 4 | +0.583 | +0.492 | — | -0.045 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKDAY | 2 | -0.825 | -0.875 | — | -0.289 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKEND | 2 | +0.598 | +0.498 | — | +0.985 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 34 | +0.161 | +0.096 | [-0.375, +0.632] | +0.102 | THIN (under 100) |
| BTC | H1 | FLAT/HIGH/WEEKEND | 15 | -0.324 | -0.418 | — | -0.325 | CANNOT SEPARATE |
| BTC | H1 | FLAT/LOW/WEEKDAY | 33 | -0.045 | -0.133 | [-0.474, +0.218] | -0.171 | THIN (under 100) |
| BTC | H1 | FLAT/LOW/WEEKEND | 20 | +0.332 | +0.185 | [-0.615, +0.912] | +0.127 | THIN (under 100) |
| BTC | H1 | UP/HIGH/WEEKDAY | 16 | -0.628 | -0.665 | — | -0.614 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKEND | 8 | +0.090 | -0.026 | — | -0.048 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKDAY | 19 | +0.233 | +0.171 | — | +0.286 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKEND | 8 | +0.404 | +0.282 | — | +0.511 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKDAY | 2 | -0.116 | -0.148 | — | -0.346 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKEND | 1 | +1.537 | +1.512 | — | +0.998 | CANNOT SEPARATE |
| BTC | H4 | DOWN/LOW/WEEKDAY | 1 | -1.000 | -1.063 | — | -0.919 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKDAY | 12 | +0.149 | +0.131 | — | +0.268 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKEND | 2 | -0.135 | -0.165 | — | +0.049 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKDAY | 11 | -0.256 | -0.297 | — | -0.170 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKEND | 3 | -1.000 | -1.058 | — | -1.262 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKDAY | 6 | -0.330 | -0.381 | — | -0.332 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKDAY | 7 | +0.445 | +0.423 | — | +0.491 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKEND | 1 | -1.000 | -0.279 | — | -0.084 | CANNOT SEPARATE |
| ETH | M1 | DOWN/HIGH/WEEKDAY | 2096 | -0.000 | -0.455 | [-0.525, -0.389] | -0.017 | n >= 100 |
| ETH | M1 | DOWN/HIGH/WEEKEND | 843 | +0.104 | -0.556 | [-0.689, -0.424] | +0.103 | n >= 100 |
| ETH | M1 | DOWN/LOW/WEEKDAY | 236 | +0.087 | -1.135 | [-1.362, -0.447] | +0.022 | n >= 100 |
| ETH | M1 | DOWN/LOW/WEEKEND | 57 | +0.088 | -3.405 | [-4.919, -1.466] | -0.923 | THIN (under 100) |
| ETH | M1 | FLAT/HIGH/WEEKDAY | 1980 | +0.018 | -0.813 | [-1.459, -0.458] | +0.155 | n >= 100 |
| ETH | M1 | FLAT/HIGH/WEEKEND | 780 | -0.012 | -0.811 | [-0.943, -0.670] | -0.024 | n >= 100 |
| ETH | M1 | FLAT/LOW/WEEKDAY | 1418 | +0.003 | -0.740 | [-0.832, -0.649] | -0.008 | n >= 100 |
| ETH | M1 | FLAT/LOW/WEEKEND | 574 | +0.074 | -1.077 | [-1.284, -0.886] | +0.163 | n >= 100 |
| ETH | M1 | UP/HIGH/WEEKDAY | 2131 | -0.006 | -0.505 | [-0.595, -0.428] | +0.003 | n >= 100 |
| ETH | M1 | UP/HIGH/WEEKEND | 963 | -0.014 | -0.750 | [-0.882, -0.633] | -0.000 | n >= 100 |
| ETH | M1 | UP/LOW/WEEKDAY | 1228 | +0.049 | -0.414 | [-0.500, -0.328] | +0.012 | n >= 100 |
| ETH | M1 | UP/LOW/WEEKEND | 503 | +0.087 | -0.621 | [-0.785, -0.463] | +0.067 | n >= 100 |
| ETH | M5 | DOWN/HIGH/WEEKDAY | 372 | +0.055 | -0.148 | [-0.286, -0.001] | +0.041 | n >= 100 |
| ETH | M5 | DOWN/HIGH/WEEKEND | 149 | +0.008 | -0.257 | [-0.430, -0.066] | -0.014 | n >= 100 |
| ETH | M5 | DOWN/LOW/WEEKDAY | 45 | +0.026 | -0.379 | [-0.852, -0.124] | -0.078 | THIN (under 100) |
| ETH | M5 | DOWN/LOW/WEEKEND | 13 | -0.206 | -0.869 | — | -0.107 | CANNOT SEPARATE |
| ETH | M5 | FLAT/HIGH/WEEKDAY | 365 | -0.058 | -0.294 | [-0.402, -0.190] | -0.106 | n >= 100 |
| ETH | M5 | FLAT/HIGH/WEEKEND | 139 | +0.154 | -0.167 | [-0.440, +0.122] | +0.138 | n >= 100 |
| ETH | M5 | FLAT/LOW/WEEKDAY | 247 | +0.097 | -0.190 | [-0.318, -0.072] | +0.093 | n >= 100 |
| ETH | M5 | FLAT/LOW/WEEKEND | 95 | -0.039 | -0.497 | [-0.737, -0.255] | -0.102 | THIN (under 100) |
| ETH | M5 | UP/HIGH/WEEKDAY | 399 | +0.091 | -0.125 | [-0.268, +0.029] | +0.091 | n >= 100 |
| ETH | M5 | UP/HIGH/WEEKEND | 185 | +0.042 | -0.260 | [-0.412, -0.094] | +0.034 | n >= 100 |
| ETH | M5 | UP/LOW/WEEKDAY | 206 | +0.009 | -0.174 | [-0.336, -0.019] | -0.057 | n >= 100 |
| ETH | M5 | UP/LOW/WEEKEND | 82 | +0.023 | -0.242 | [-0.493, +0.047] | -0.035 | THIN (under 100) |
| ETH | M15 | DOWN/HIGH/WEEKDAY | 113 | -0.142 | -0.233 | [-0.447, -0.023] | -0.117 | n >= 100 |
| ETH | M15 | DOWN/HIGH/WEEKEND | 50 | +0.158 | -0.001 | [-0.387, +0.430] | +0.146 | THIN (under 100) |
| ETH | M15 | DOWN/LOW/WEEKDAY | 16 | +0.130 | -0.073 | — | +0.201 | CANNOT SEPARATE |
| ETH | M15 | DOWN/LOW/WEEKEND | 3 | +0.329 | +0.043 | — | +0.231 | CANNOT SEPARATE |
| ETH | M15 | FLAT/HIGH/WEEKDAY | 116 | -0.006 | -0.121 | [-0.328, +0.087] | -0.021 | n >= 100 |
| ETH | M15 | FLAT/HIGH/WEEKEND | 42 | -0.013 | -0.193 | [-0.551, +0.132] | -0.039 | THIN (under 100) |
| ETH | M15 | FLAT/LOW/WEEKDAY | 83 | +0.155 | +0.004 | [-0.259, +0.311] | +0.132 | THIN (under 100) |
| ETH | M15 | FLAT/LOW/WEEKEND | 27 | -0.446 | -0.685 | [-1.031, -0.296] | -0.403 | THIN (under 100) |
| ETH | M15 | UP/HIGH/WEEKDAY | 117 | +0.114 | -0.001 | [-0.247, +0.262] | +0.120 | n >= 100 |
| ETH | M15 | UP/HIGH/WEEKEND | 63 | -0.180 | -0.348 | [-0.631, -0.030] | -0.194 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKDAY | 66 | +0.031 | -0.067 | [-0.308, +0.175] | +0.002 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKEND | 34 | +0.212 | +0.066 | [-0.299, +0.425] | +0.213 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 23 | -0.474 | -0.520 | [-0.802, -0.140] | -0.446 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKEND | 14 | -0.015 | -0.077 | — | +0.108 | CANNOT SEPARATE |
| ETH | H1 | DOWN/LOW/WEEKDAY | 1 | -1.000 | -1.079 | — | -0.813 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 28 | -0.138 | -0.208 | [-0.539, +0.171] | -0.137 | THIN (under 100) |
| ETH | H1 | FLAT/HIGH/WEEKEND | 14 | +0.206 | +0.129 | — | +0.347 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKDAY | 16 | +0.238 | +0.163 | — | +0.147 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKEND | 12 | +0.903 | +0.801 | — | +0.743 | CANNOT SEPARATE |
| ETH | H1 | UP/HIGH/WEEKDAY | 35 | -0.298 | -0.341 | [-0.622, -0.060] | -0.222 | THIN (under 100) |
| ETH | H1 | UP/HIGH/WEEKEND | 13 | +0.471 | +0.403 | — | +0.473 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKDAY | 12 | +0.221 | +0.166 | — | +0.374 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKEND | 4 | +1.010 | +0.906 | — | +0.397 | CANNOT SEPARATE |
| ETH | H4 | DOWN/HIGH/WEEKDAY | 4 | -0.359 | -0.385 | — | -0.369 | CANNOT SEPARATE |
| ETH | H4 | DOWN/HIGH/WEEKEND | 1 | -1.000 | -1.005 | — | -0.847 | CANNOT SEPARATE |
| ETH | H4 | DOWN/LOW/WEEKDAY | 1 | -1.000 | -1.084 | — | -0.458 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKDAY | 3 | +0.309 | +0.256 | — | +0.108 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKEND | 3 | +0.040 | +0.000 | — | -0.198 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKDAY | 4 | -0.062 | -0.089 | — | -0.004 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKEND | 2 | -0.167 | -0.269 | — | -0.194 | CANNOT SEPARATE |
| ETH | H4 | UP/HIGH/WEEKDAY | 12 | +1.207 | +1.220 | — | +1.316 | CANNOT SEPARATE |
| ETH | H4 | UP/HIGH/WEEKEND | 2 | +0.026 | -0.007 | — | +0.008 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKDAY | 4 | +0.368 | +0.340 | — | +0.526 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKEND | 2 | +0.963 | +0.876 | — | +1.268 | CANNOT SEPARATE |
| SOL | M1 | DOWN/HIGH/WEEKDAY | 1627 | -0.041 | -0.419 | [-0.505, -0.336] | -0.054 | n >= 100 |
| SOL | M1 | DOWN/HIGH/WEEKEND | 668 | -0.032 | -0.518 | [-0.613, -0.428] | -0.052 | n >= 100 |
| SOL | M1 | DOWN/LOW/WEEKDAY | 803 | -0.011 | -0.479 | [-0.621, -0.376] | -0.021 | n >= 100 |
| SOL | M1 | DOWN/LOW/WEEKEND | 331 | -0.080 | -0.768 | [-0.907, -0.602] | -0.131 | n >= 100 |
| SOL | M1 | FLAT/HIGH/WEEKDAY | 830 | -0.063 | -0.439 | [-0.519, -0.348] | -0.072 | n >= 100 |
| SOL | M1 | FLAT/HIGH/WEEKEND | 371 | +0.076 | -0.373 | [-0.555, -0.189] | +0.047 | n >= 100 |
| SOL | M1 | FLAT/LOW/WEEKDAY | 1410 | -0.023 | -0.514 | [-0.574, -0.451] | -0.017 | n >= 100 |
| SOL | M1 | FLAT/LOW/WEEKEND | 685 | +0.010 | -0.692 | [-0.847, -0.556] | +0.003 | n >= 100 |
| SOL | M1 | UP/HIGH/WEEKDAY | 1526 | -0.010 | -0.294 | [-0.342, -0.251] | -0.017 | n >= 100 |
| SOL | M1 | UP/HIGH/WEEKEND | 652 | +0.057 | -0.328 | [-0.433, -0.215] | +0.041 | n >= 100 |
| SOL | M1 | UP/LOW/WEEKDAY | 3011 | +0.046 | -0.397 | [-0.475, -0.321] | +0.034 | n >= 100 |
| SOL | M1 | UP/LOW/WEEKEND | 1023 | -0.012 | -0.537 | [-0.636, -0.443] | -0.024 | n >= 100 |
| SOL | M5 | DOWN/HIGH/WEEKDAY | 283 | -0.021 | -0.177 | [-0.317, -0.050] | -0.018 | n >= 100 |
| SOL | M5 | DOWN/HIGH/WEEKEND | 117 | +0.106 | -0.078 | [-0.320, +0.160] | +0.055 | n >= 100 |
| SOL | M5 | DOWN/LOW/WEEKDAY | 142 | +0.133 | -0.070 | [-0.229, +0.080] | +0.129 | n >= 100 |
| SOL | M5 | DOWN/LOW/WEEKEND | 61 | +0.264 | -0.001 | [-0.359, +0.415] | +0.174 | THIN (under 100) |
| SOL | M5 | FLAT/HIGH/WEEKDAY | 147 | -0.197 | -0.363 | [-0.537, -0.178] | -0.202 | n >= 100 |
| SOL | M5 | FLAT/HIGH/WEEKEND | 57 | -0.042 | -0.214 | [-0.478, +0.053] | -0.080 | THIN (under 100) |
| SOL | M5 | FLAT/LOW/WEEKDAY | 274 | +0.018 | -0.213 | [-0.327, -0.080] | +0.025 | n >= 100 |
| SOL | M5 | FLAT/LOW/WEEKEND | 133 | -0.030 | -0.287 | [-0.434, -0.140] | -0.053 | n >= 100 |
| SOL | M5 | UP/HIGH/WEEKDAY | 292 | +0.061 | -0.055 | [-0.175, +0.087] | +0.030 | n >= 100 |
| SOL | M5 | UP/HIGH/WEEKEND | 131 | -0.110 | -0.261 | [-0.492, -0.044] | -0.038 | n >= 100 |
| SOL | M5 | UP/LOW/WEEKDAY | 609 | +0.055 | -0.116 | [-0.212, -0.021] | +0.064 | n >= 100 |
| SOL | M5 | UP/LOW/WEEKEND | 196 | -0.198 | -0.424 | [-0.586, -0.255] | -0.206 | n >= 100 |
| SOL | M15 | DOWN/HIGH/WEEKDAY | 90 | -0.089 | -0.182 | [-0.377, +0.034] | -0.125 | THIN (under 100) |
| SOL | M15 | DOWN/HIGH/WEEKEND | 43 | +0.192 | +0.087 | [-0.296, +0.552] | +0.152 | THIN (under 100) |
| SOL | M15 | DOWN/LOW/WEEKDAY | 45 | +0.107 | +0.015 | [-0.395, +0.512] | +0.095 | THIN (under 100) |
| SOL | M15 | DOWN/LOW/WEEKEND | 17 | +0.285 | +0.161 | — | +0.369 | CANNOT SEPARATE |
| SOL | M15 | FLAT/HIGH/WEEKDAY | 48 | -0.199 | -0.320 | [-0.547, -0.089] | -0.293 | THIN (under 100) |
| SOL | M15 | FLAT/HIGH/WEEKEND | 24 | -0.315 | -0.445 | [-0.841, +0.055] | -0.302 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKDAY | 92 | +0.196 | +0.059 | [-0.149, +0.276] | +0.215 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKEND | 42 | -0.175 | -0.340 | [-0.605, -0.080] | -0.197 | THIN (under 100) |
| SOL | M15 | UP/HIGH/WEEKDAY | 94 | -0.005 | -0.080 | [-0.305, +0.175] | +0.000 | THIN (under 100) |
| SOL | M15 | UP/HIGH/WEEKEND | 37 | -0.175 | -0.254 | [-0.568, +0.150] | -0.151 | THIN (under 100) |
| SOL | M15 | UP/LOW/WEEKDAY | 182 | -0.018 | -0.110 | [-0.322, +0.106] | -0.012 | n >= 100 |
| SOL | M15 | UP/LOW/WEEKEND | 65 | -0.037 | -0.150 | [-0.378, +0.077] | -0.076 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 33 | -0.182 | -0.227 | [-0.582, +0.202] | -0.265 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKEND | 7 | +1.472 | +1.407 | — | +1.108 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKDAY | 10 | +0.214 | +0.160 | — | +0.091 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKEND | 7 | +0.043 | -0.008 | — | +0.121 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 10 | -0.052 | -0.096 | — | +0.105 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKEND | 6 | +0.158 | +0.108 | — | -0.005 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKDAY | 26 | -0.382 | -0.475 | [-0.850, -0.046] | -0.578 | THIN (under 100) |
| SOL | H1 | FLAT/LOW/WEEKEND | 11 | -0.009 | -0.071 | — | -0.061 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKDAY | 16 | -0.163 | -0.188 | — | -0.237 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKEND | 9 | -0.094 | -0.131 | — | -0.009 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKDAY | 48 | +0.129 | +0.096 | [-0.253, +0.471] | +0.154 | THIN (under 100) |
| SOL | H1 | UP/LOW/WEEKEND | 18 | +0.105 | +0.042 | — | +0.288 | CANNOT SEPARATE |
| SOL | H4 | DOWN/HIGH/WEEKDAY | 5 | -0.171 | -0.186 | — | -0.016 | CANNOT SEPARATE |
| SOL | H4 | DOWN/HIGH/WEEKEND | 3 | +0.483 | +0.468 | — | +0.227 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKDAY | 3 | +0.019 | +0.015 | — | -0.002 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKEND | 1 | +0.800 | +0.770 | — | +1.152 | CANNOT SEPARATE |
| SOL | H4 | FLAT/HIGH/WEEKEND | 2 | +1.531 | +1.514 | — | +1.533 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKDAY | 7 | -0.116 | -0.139 | — | -0.203 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKEND | 3 | -0.277 | -0.312 | — | -0.516 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKDAY | 7 | +0.491 | +0.471 | — | +0.387 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKEND | 3 | +0.383 | +0.350 | — | +0.242 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKDAY | 13 | +0.147 | +0.130 | — | +0.007 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKEND | 3 | +1.617 | +1.563 | — | +1.075 | CANNOT SEPARATE |

## 6. Known limits

- My expectation before the run, written in plan 5.6: the weakest of the twelve.
- Two different setups are pooled (one with the impulse, one against it); 5.4 splits them, and each half is a smaller sample.
- Setup A's stop is the wave-2 end, which can be far: R is large in price, so costs in R are small and the target (1.0 x wave 1 from wave 2) can be under 1R.
- **A mean in R can be ruled by a handful of plans.** Setup B's stop is the wave-5 end and its entry is the close of the bar that confirms it, so the two can lie within a tick of each other: measured on BTC M1 SPOT VALIDATE, 59 of 12,892 plans have a stop under 1 basis point from the entry (58 of them setup B), 9 under 0.1 bp. Fees over such a risk are hundreds of R; that is why that cell's mean net R and its interval are so wide. The plans are the Terminal's own and are not filtered here (a filter chosen after seeing this would be tuning).
- Plan 5.6: if it does not beat the random baseline out of sample, it is drawn as a label with NO plan lines, or not shipped.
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
| BTC | M1 | 8 | 12964 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.007 [-0.034, +0.020]) |
| BTC | M5 | 8 | 2420 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.015 [-0.030, +0.059]) |
| BTC | M15 | 8 | 720 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.015 [-0.107, +0.072]) |
| BTC | H1 | 8 | 167 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.050 [-0.220, +0.131]) |
| BTC | H4 | 8 | 46 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.054 [-0.375, +0.283]) |
| ETH | M1 | 8 | 12809 | **NOT WORTH THE COST** |  | gross mean R lower bound > 0 but net mean R at cost x1 <= 0 | not different from the twins' (+0.010 [-0.009, +0.029]) |
| ETH | M5 | 8 | 2297 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.018 [-0.029, +0.071]) |
| ETH | M15 | 8 | 730 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.004 [-0.080, +0.094]) |
| ETH | H1 | 8 | 172 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.039 [-0.145, +0.222]) |
| ETH | H4 | 8 | 38 | **NOT ROBUST** | THIN: under 100, not enough to judge | net x1 lower bound <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.430 [-0.290, +1.509]) |
| SOL | M1 | 8 | 12937 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.008 [-0.027, +0.010]) |
| SOL | M5 | 8 | 2442 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.005 [-0.038, +0.051]) |
| SOL | M15 | 8 | 779 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.021 [-0.109, +0.071]) |
| SOL | H1 | 8 | 201 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.031 [-0.186, +0.137]) |
| SOL | H4 | 8 | 50 | **NOT ROBUST** | THIN: under 100, not enough to judge | net x1 lower bound <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.172 [-0.193, +0.496]) |

**Read NOT WORTH THE COST with the last column.** The label is the rule fixed beforehand (gross lower bound > 0, net ≤ 0). In 1 of the 1 such rows the real gross R is NOT above the gross R of the random twins: there the positive gross is shared by random plans of the same order type (the fill model: an order filled at exactly its trigger price; see `reports/fill_engine_null_check.md`) and is not an edge of the pattern. In the other 0 it is above the twins' by the amount shown; compare that amount with the mean cost in R in table 5.3b.

Chance alone at 5 % over 15 combinations: about 0.75 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
