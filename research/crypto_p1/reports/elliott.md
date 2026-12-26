# Elliott wave: the two recorded setups (plan 5.6) — P1 offline report

Generated 2026-12-26T17:57:12Z · version `p1-elliott-v1` · run wall-clock 27.7 s · market SPOT · venue Binance · source data.binance.vision 1m klines.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/elliott.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 15 asset x timeframe combinations the PROVISIONAL verdicts are: NOT ROBUST: 13, NOT WORTH THE COST: 2. See section 7.

## 2. Required data source

Binance SPOT 1m klines, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance spot's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

Ported from the SignalMesh Terminal `studies.py` (`elliott`, and the recording rule of `ElliottModule` / elliott-setups-v2, commit ae89d33); a test compares every recorded plan and the count of every event with the Terminal's own.

- **A strict rule set, not the full theory:** counts on confirmed pivots only (strength 8); wave 1 at least 3 ATR; wave 2 inside wave 1 and retracing at least 23.6 %; wave 3 beyond wave 1; wave 4 above wave 1's end; wave 3 not the shortest.
- **Setup A, wave-3 TRIGGER (with the impulse):** the first close beyond the wave-1 end while a 1-2 count is alive. Stop = the wave-2 end; targets 1.0 and 1.618 x wave 1 from the wave-2 end.
- **Setup B, FIVE WAVES DONE (against the impulse):** on the bar that confirms the fifth wave. Stop = the wave-5 end; targets 38.2 % and 61.8 % of the whole move.
- **Horizon:** 2 x the bars the count took (10 to 2000). A trigger whose close is already beyond the first target is not a setup. Wave-4 and wave-5 stages are not setups and are not scored.
- **Entry judged here:** a MARKET fill at the OPEN of the first 1m bar after that bar closed.
- **One variant** (the Terminal's values): plan 5.6 declares no family. The two setups are pooled in the verdict, as the Terminal's journal pools them; section 5.4 shows them apart.

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL|; cost = fee in (10 bps maker for a limit, 10 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `strength` | why |
|---|---|---|---|
| BTC | M1 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 2.25 |
| BTC | M5 | 8 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | M15 | 8 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | H1 | 8 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | H4 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.01 |
| ETH | M1 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.94 |
| ETH | M5 | 8 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | M15 | 8 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | H1 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.32 |
| ETH | H4 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.33 |
| SOL | M1 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.90 |
| SOL | M5 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.72 |
| SOL | M15 | 8 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | H1 | 8 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | H4 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.09 |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 1 (8); combinations (asset x timeframe) tested: 15; variant runs in total: 15. If nothing here had any edge, a 5 % test over 15 combinations would still pass about **0.75** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 8 **selected** | 18454 | 12 | 63.8 % | -0.016 [-0.035, +0.004] | -1.494 [-1.881, -1.198] | -2.973 [-3.822, -2.392] | -1.658 | +0.163 [-0.045, +0.374] | +2.25 |
| BTC | M5 | 8 **selected** | 3440 | 0 | 63.9 % | -0.046 [-0.093, +0.003] | -0.542 [-0.621, -0.470] | -1.037 [-1.168, -0.919] | -0.492 | -0.050 [-0.121, +0.018] | -1.71 |
| BTC | M15 | 8 **selected** | 1046 | 0 | 62.4 % | -0.065 [-0.133, +0.003] | -0.317 [-0.387, -0.244] | -0.569 [-0.652, -0.485] | -0.268 | -0.049 [-0.122, +0.025] | -1.23 |
| BTC | H1 | 8 **selected** | 248 | 0 | 56.5 % | -0.138 [-0.278, +0.004] | -0.267 [-0.412, -0.122] | -0.396 [-0.538, -0.248] | -0.147 | -0.120 [-0.267, +0.027] | -1.57 |
| BTC | H4 | 8 **selected** | 43 | 0 | 65.1 % | +0.094 [-0.288, +0.484] | +0.037 [-0.338, +0.444] | -0.020 [-0.392, +0.366] | +0.035 | +0.002 [-0.351, +0.373] | +0.01 |
| ETH | M1 | 8 **selected** | 18204 | 8 | 63.6 % | +0.007 [-0.019, +0.037] | -1.156 [-1.366, -0.971] | -2.319 [-2.713, -1.971] | -1.207 | +0.051 [-0.074, +0.165] | +1.94 |
| ETH | M5 | 8 **selected** | 3485 | 0 | 66.1 % | -0.019 [-0.057, +0.020] | -0.409 [-0.477, -0.344] | -0.800 [-0.917, -0.696] | -0.384 | -0.025 [-0.086, +0.034] | -1.20 |
| ETH | M15 | 8 **selected** | 1083 | 2 | 64.5 % | -0.067 [-0.132, +0.001] | -0.266 [-0.337, -0.196] | -0.465 [-0.542, -0.384] | -0.184 | -0.082 [-0.149, -0.012] | -2.26 |
| ETH | H1 | 8 **selected** | 240 | 0 | 61.7 % | +0.037 [-0.163, +0.269] | -0.059 [-0.258, +0.148] | -0.155 [-0.360, +0.052] | -0.092 | +0.033 [-0.171, +0.263] | +0.32 |
| ETH | H4 | 8 **selected** | 49 | 0 | 63.3 % | +0.090 [-0.350, +0.723] | +0.041 [-0.418, +0.678] | -0.007 [-0.470, +0.606] | -0.050 | +0.091 [-0.366, +0.691] | +0.33 |
| SOL | M1 | 8 **selected** | 16518 | 3 | 62.9 % | +0.013 [-0.018, +0.048] | -0.538 [-0.585, -0.491] | -1.090 [-1.164, -1.015] | -0.554 | +0.015 [-0.027, +0.057] | +0.90 |
| SOL | M5 | 8 **selected** | 3411 | 0 | 66.7 % | +0.050 [+0.004, +0.096] | -0.179 [-0.224, -0.129] | -0.408 [-0.464, -0.353] | -0.219 | +0.040 [-0.009, +0.089] | +1.72 |
| SOL | M15 | 8 **selected** | 1137 | 1 | 65.2 % | +0.001 [-0.071, +0.066] | -0.119 [-0.190, -0.052] | -0.238 [-0.311, -0.170] | -0.098 | -0.021 [-0.091, +0.052] | -0.56 |
| SOL | H1 | 8 **selected** | 280 | 0 | 66.1 % | -0.008 [-0.124, +0.121] | -0.064 [-0.183, +0.068] | -0.120 [-0.248, +0.002] | -0.059 | -0.005 [-0.126, +0.121] | -0.08 |
| SOL | H4 | 8 **selected** | 53 | 0 | 60.4 % | +0.075 [-0.287, +0.478] | +0.048 [-0.305, +0.451] | +0.021 [-0.331, +0.407] | +0.030 | +0.018 [-0.377, +0.423] | +0.09 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 8 | 12886 | 5 | 61.5 % | +0.032 [+0.007, +0.059] | -9.700 [-21.247, -2.013] | -19.432 [-43.133, -4.110] | -3.334 | -6.366 [-16.571, +0.164] | -1.91 |
| BTC | M5 | 8 | 2451 | 2 | 62.7 % | +0.020 [-0.028, +0.067] | -0.663 [-0.737, -0.595] | -1.345 [-1.469, -1.232] | -0.650 | -0.012 [-0.076, +0.049] | -0.47 |
| BTC | M15 | 8 | 725 | 0 | 63.7 % | -0.008 [-0.092, +0.078] | -0.359 [-0.448, -0.270] | -0.710 [-0.805, -0.612] | -0.326 | -0.033 [-0.119, +0.050] | -0.73 |
| BTC | H1 | 8 | 170 | 0 | 65.3 % | -0.047 [-0.210, +0.121] | -0.196 [-0.367, -0.025] | -0.345 [-0.513, -0.163] | -0.133 | -0.063 [-0.248, +0.133] | -0.64 |
| BTC | H4 | 8 | 46 | 0 | 63.0 % | -0.063 [-0.409, +0.286] | -0.129 [-0.454, +0.220] | -0.195 [-0.534, +0.168] | -0.069 | -0.060 [-0.364, +0.268] | -0.36 |
| ETH | M1 | 8 | 12885 | 2 | 64.5 % | +0.038 [+0.018, +0.057] | -1.154 [-1.249, -1.059] | -2.345 [-2.540, -2.164] | -1.197 | +0.043 [-0.034, +0.123] | +2.47 |
| ETH | M5 | 8 | 2345 | 0 | 64.1 % | +0.034 [-0.014, +0.082] | -0.431 [-0.492, -0.372] | -0.895 [-0.985, -0.810] | -0.443 | +0.013 [-0.044, +0.066] | +0.48 |
| ETH | M15 | 8 | 744 | 0 | 64.1 % | +0.028 [-0.060, +0.120] | -0.209 [-0.295, -0.114] | -0.447 [-0.551, -0.344] | -0.217 | +0.007 [-0.088, +0.098] | +0.15 |
| ETH | H1 | 8 | 188 | 0 | 61.7 % | -0.042 [-0.219, +0.142] | -0.156 [-0.327, +0.038] | -0.270 [-0.449, -0.084] | -0.112 | -0.044 [-0.232, +0.137] | -0.48 |
| ETH | H4 | 8 | 43 | 0 | 58.1 % | +0.216 [-0.386, +1.110] | +0.157 [-0.443, +1.034] | +0.099 [-0.502, +0.990] | -0.078 | +0.235 [-0.358, +1.162] | +0.58 |
| SOL | M1 | 8 | 12523 | 5 | 64.2 % | +0.002 [-0.019, +0.021] | -0.743 [-0.787, -0.698] | -1.487 [-1.569, -1.398] | -0.735 | -0.007 [-0.041, +0.026] | -0.58 |
| SOL | M5 | 8 | 2449 | 0 | 64.6 % | +0.006 [-0.035, +0.053] | -0.296 [-0.346, -0.244] | -0.598 [-0.659, -0.538] | -0.284 | -0.012 [-0.056, +0.035] | -0.48 |
| SOL | M15 | 8 | 777 | 0 | 63.4 % | -0.040 [-0.120, +0.042] | -0.213 [-0.294, -0.131] | -0.387 [-0.462, -0.306] | -0.153 | -0.060 [-0.144, +0.028] | -1.40 |
| SOL | H1 | 8 | 206 | 0 | 63.1 % | +0.027 [-0.111, +0.162] | -0.061 [-0.207, +0.103] | -0.148 [-0.297, +0.013] | -0.022 | -0.038 [-0.190, +0.122] | -0.47 |
| SOL | H4 | 8 | 48 | 0 | 68.8 % | +0.183 [-0.166, +0.547] | +0.148 [-0.185, +0.512] | +0.113 [-0.243, +0.493] | +0.037 | +0.111 [-0.240, +0.486] | +0.57 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 18470 | 0 | 0 | 12 | 9161 | 6114 | 3179 | 3 | 1 | 0.819 | 3.83 |
| BTC | M1 | VALIDATE | 12892 | 0 | 0 | 5 | 6522 | 4225 | 2139 | 0 | 1 | 1.204 | 4.58 |
| BTC | M5 | TRAIN | 3446 | 0 | 0 | 0 | 1725 | 1121 | 594 | 6 | 0 | 0.343 | 3.54 |
| BTC | M5 | VALIDATE | 2453 | 0 | 0 | 2 | 1186 | 829 | 436 | 0 | 0 | 0.521 | 3.77 |
| BTC | M15 | TRAIN | 1052 | 0 | 0 | 0 | 557 | 348 | 141 | 6 | 0 | 0.187 | 3.42 |
| BTC | M15 | VALIDATE | 726 | 0 | 0 | 0 | 361 | 258 | 106 | 0 | 1 | 0.287 | 3.54 |
| BTC | H1 | TRAIN | 251 | 0 | 0 | 0 | 139 | 75 | 34 | 2 | 1 | 0.093 | 3.28 |
| BTC | H1 | VALIDATE | 171 | 0 | 0 | 0 | 93 | 55 | 22 | 0 | 1 | 0.143 | 3.46 |
| BTC | H4 | TRAIN | 45 | 0 | 0 | 0 | 21 | 16 | 6 | 1 | 1 | 0.045 | 3.51 |
| BTC | H4 | VALIDATE | 48 | 0 | 0 | 0 | 26 | 19 | 1 | 0 | 2 | 0.056 | 3.52 |
| ETH | M1 | TRAIN | 18215 | 0 | 0 | 8 | 9076 | 6110 | 3018 | 3 | 0 | 0.654 | 3.92 |
| ETH | M1 | VALIDATE | 12889 | 0 | 0 | 2 | 6248 | 4480 | 2157 | 0 | 2 | 0.864 | 4.20 |
| ETH | M5 | TRAIN | 3490 | 0 | 0 | 0 | 1705 | 1204 | 576 | 4 | 1 | 0.274 | 3.60 |
| ETH | M5 | VALIDATE | 2346 | 0 | 0 | 0 | 1121 | 819 | 405 | 0 | 1 | 0.373 | 3.66 |
| ETH | M15 | TRAIN | 1089 | 0 | 0 | 2 | 561 | 357 | 165 | 4 | 0 | 0.150 | 3.50 |
| ETH | M15 | VALIDATE | 744 | 0 | 0 | 0 | 364 | 256 | 124 | 0 | 0 | 0.201 | 3.46 |
| ETH | H1 | TRAIN | 241 | 0 | 0 | 0 | 124 | 77 | 39 | 1 | 0 | 0.073 | 3.40 |
| ETH | H1 | VALIDATE | 189 | 0 | 0 | 0 | 97 | 64 | 27 | 0 | 1 | 0.096 | 3.46 |
| ETH | H4 | TRAIN | 53 | 0 | 0 | 0 | 26 | 16 | 7 | 3 | 1 | 0.036 | 3.39 |
| ETH | H4 | VALIDATE | 45 | 0 | 0 | 0 | 25 | 13 | 5 | 0 | 2 | 0.046 | 3.57 |
| SOL | M1 | TRAIN | 16526 | 0 | 0 | 3 | 8342 | 5410 | 2766 | 5 | 0 | 0.408 | 3.73 |
| SOL | M1 | VALIDATE | 12529 | 0 | 0 | 5 | 6225 | 4160 | 2138 | 0 | 1 | 0.572 | 3.90 |
| SOL | M5 | TRAIN | 3416 | 0 | 0 | 0 | 1619 | 1198 | 594 | 5 | 0 | 0.177 | 3.53 |
| SOL | M5 | VALIDATE | 2450 | 0 | 0 | 0 | 1196 | 830 | 423 | 0 | 1 | 0.249 | 3.55 |
| SOL | M15 | TRAIN | 1143 | 0 | 0 | 1 | 571 | 389 | 177 | 5 | 0 | 0.099 | 3.47 |
| SOL | M15 | VALIDATE | 778 | 0 | 0 | 0 | 399 | 259 | 119 | 0 | 1 | 0.144 | 3.40 |
| SOL | H1 | TRAIN | 287 | 0 | 0 | 0 | 133 | 98 | 49 | 6 | 1 | 0.045 | 3.39 |
| SOL | H1 | VALIDATE | 209 | 0 | 0 | 0 | 103 | 77 | 26 | 0 | 3 | 0.070 | 3.40 |
| SOL | H4 | TRAIN | 55 | 0 | 0 | 0 | 27 | 17 | 9 | 2 | 0 | 0.022 | 3.56 |
| SOL | H4 | VALIDATE | 49 | 0 | 0 | 0 | 22 | 20 | 6 | 0 | 1 | 0.029 | 3.81 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 18454 | 12 | 7 | -0.016 | -0.016 | -0.016 | -1.494 | -1.495 | -1.496 |
| BTC | M1 | VALIDATE | 12886 | 5 | 3 | +0.032 | +0.032 | +0.032 | -9.700 | -9.699 | -9.697 |
| BTC | M5 | TRAIN | 3440 | 0 | 0 | -0.046 | -0.046 | -0.046 | -0.542 | -0.542 | -0.542 |
| BTC | M5 | VALIDATE | 2451 | 2 | 2 | +0.020 | +0.019 | +0.019 | -0.663 | -0.664 | -0.664 |
| BTC | M15 | TRAIN | 1046 | 0 | 0 | -0.065 | -0.065 | -0.065 | -0.317 | -0.317 | -0.317 |
| BTC | M15 | VALIDATE | 725 | 0 | 0 | -0.008 | -0.008 | -0.008 | -0.359 | -0.359 | -0.359 |
| BTC | H1 | TRAIN | 248 | 0 | 0 | -0.138 | -0.138 | -0.138 | -0.267 | -0.267 | -0.267 |
| BTC | H1 | VALIDATE | 170 | 0 | 0 | -0.047 | -0.047 | -0.047 | -0.196 | -0.196 | -0.196 |
| BTC | H4 | TRAIN | 43 | 0 | 0 | +0.094 | +0.094 | +0.094 | +0.037 | +0.037 | +0.037 |
| BTC | H4 | VALIDATE | 46 | 0 | 0 | -0.063 | -0.063 | -0.063 | -0.129 | -0.129 | -0.129 |
| ETH | M1 | TRAIN | 18204 | 8 | 4 | +0.007 | +0.007 | +0.007 | -1.156 | -1.156 | -1.157 |
| ETH | M1 | VALIDATE | 12885 | 2 | 2 | +0.038 | +0.037 | +0.037 | -1.154 | -1.154 | -1.154 |
| ETH | M5 | TRAIN | 3485 | 0 | 0 | -0.019 | -0.019 | -0.019 | -0.409 | -0.409 | -0.409 |
| ETH | M5 | VALIDATE | 2345 | 0 | 0 | +0.034 | +0.034 | +0.034 | -0.431 | -0.431 | -0.431 |
| ETH | M15 | TRAIN | 1083 | 2 | 1 | -0.067 | -0.068 | -0.068 | -0.266 | -0.267 | -0.267 |
| ETH | M15 | VALIDATE | 744 | 0 | 0 | +0.028 | +0.028 | +0.028 | -0.209 | -0.209 | -0.209 |
| ETH | H1 | TRAIN | 240 | 0 | 0 | +0.037 | +0.037 | +0.037 | -0.059 | -0.059 | -0.059 |
| ETH | H1 | VALIDATE | 188 | 0 | 0 | -0.042 | -0.042 | -0.042 | -0.156 | -0.156 | -0.156 |
| ETH | H4 | TRAIN | 49 | 0 | 0 | +0.090 | +0.090 | +0.090 | +0.041 | +0.041 | +0.041 |
| ETH | H4 | VALIDATE | 43 | 0 | 0 | +0.216 | +0.216 | +0.216 | +0.157 | +0.157 | +0.157 |
| SOL | M1 | TRAIN | 16518 | 3 | 3 | +0.013 | +0.013 | +0.013 | -0.538 | -0.539 | -0.539 |
| SOL | M1 | VALIDATE | 12523 | 5 | 4 | +0.002 | +0.001 | +0.001 | -0.743 | -0.743 | -0.743 |
| SOL | M5 | TRAIN | 3411 | 0 | 0 | +0.050 | +0.050 | +0.050 | -0.179 | -0.179 | -0.179 |
| SOL | M5 | VALIDATE | 2449 | 0 | 0 | +0.006 | +0.006 | +0.006 | -0.296 | -0.296 | -0.296 |
| SOL | M15 | TRAIN | 1137 | 1 | 0 | +0.001 | +0.001 | -0.000 | -0.119 | -0.119 | -0.120 |
| SOL | M15 | VALIDATE | 777 | 0 | 0 | -0.040 | -0.040 | -0.040 | -0.213 | -0.213 | -0.213 |
| SOL | H1 | TRAIN | 280 | 0 | 0 | -0.008 | -0.008 | -0.008 | -0.064 | -0.064 | -0.064 |
| SOL | H1 | VALIDATE | 206 | 0 | 0 | +0.027 | +0.027 | +0.027 | -0.061 | -0.061 | -0.061 |
| SOL | H4 | TRAIN | 53 | 0 | 0 | +0.075 | +0.075 | +0.075 | +0.048 | +0.048 | +0.048 |
| SOL | H4 | VALIDATE | 48 | 0 | 0 | +0.183 | +0.183 | +0.183 | +0.148 | +0.148 | +0.148 |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | -0.016 | +0.011 | -0.027 [-0.045, -0.007] | +1.479 | +1.669 |
| BTC | M1 | VALIDATE | +0.032 | +0.173 | -0.140 [-0.353, +0.006] | +9.732 | +3.506 |
| BTC | M5 | TRAIN | -0.046 | -0.007 | -0.039 [-0.089, +0.015] | +0.495 | +0.484 |
| BTC | M5 | VALIDATE | +0.020 | +0.014 | +0.006 [-0.041, +0.053] | +0.683 | +0.664 |
| BTC | M15 | TRAIN | -0.065 | -0.017 | -0.048 [-0.116, +0.018] | +0.252 | +0.252 |
| BTC | M15 | VALIDATE | -0.008 | +0.018 | -0.026 [-0.114, +0.058] | +0.351 | +0.344 |
| BTC | H1 | TRAIN | -0.138 | -0.016 | -0.122 [-0.274, +0.027] | +0.129 | +0.130 |
| BTC | H1 | VALIDATE | -0.047 | +0.018 | -0.065 [-0.247, +0.117] | +0.149 | +0.151 |
| BTC | H4 | TRAIN | +0.094 | +0.089 | +0.005 [-0.352, +0.388] | +0.057 | +0.054 |
| BTC | H4 | VALIDATE | -0.063 | -0.003 | -0.060 [-0.387, +0.268] | +0.066 | +0.066 |
| ETH | M1 | TRAIN | +0.007 | +0.013 | -0.006 [-0.031, +0.022] | +1.163 | +1.220 |
| ETH | M1 | VALIDATE | +0.038 | +0.015 | +0.023 [+0.003, +0.045] | +1.191 | +1.212 |
| ETH | M5 | TRAIN | -0.019 | +0.012 | -0.031 [-0.070, +0.008] | +0.391 | +0.396 |
| ETH | M5 | VALIDATE | +0.034 | +0.014 | +0.019 [-0.029, +0.070] | +0.464 | +0.457 |
| ETH | M15 | TRAIN | -0.067 | +0.015 | -0.082 [-0.149, -0.013] | +0.199 | +0.199 |
| ETH | M15 | VALIDATE | +0.028 | +0.019 | +0.010 [-0.082, +0.099] | +0.238 | +0.235 |
| ETH | H1 | TRAIN | +0.037 | +0.010 | +0.027 [-0.177, +0.244] | +0.096 | +0.102 |
| ETH | H1 | VALIDATE | -0.042 | +0.004 | -0.046 [-0.227, +0.132] | +0.114 | +0.117 |
| ETH | H4 | TRAIN | +0.090 | -0.002 | +0.093 [-0.328, +0.672] | +0.049 | +0.047 |
| ETH | H4 | VALIDATE | +0.216 | -0.023 | +0.239 [-0.344, +1.085] | +0.058 | +0.055 |
| SOL | M1 | TRAIN | +0.013 | +0.022 | -0.009 [-0.041, +0.028] | +0.551 | +0.576 |
| SOL | M1 | VALIDATE | +0.002 | +0.009 | -0.007 [-0.029, +0.015] | +0.744 | +0.744 |
| SOL | M5 | TRAIN | +0.050 | +0.012 | +0.038 [-0.011, +0.086] | +0.229 | +0.231 |
| SOL | M5 | VALIDATE | +0.006 | +0.009 | -0.003 [-0.048, +0.044] | +0.302 | +0.293 |
| SOL | M15 | TRAIN | +0.001 | +0.024 | -0.024 [-0.092, +0.045] | +0.119 | +0.122 |
| SOL | M15 | VALIDATE | -0.040 | +0.018 | -0.058 [-0.139, +0.029] | +0.173 | +0.171 |
| SOL | H1 | TRAIN | -0.008 | -0.000 | -0.008 [-0.130, +0.118] | +0.056 | +0.059 |
| SOL | H1 | VALIDATE | +0.027 | +0.065 | -0.038 [-0.188, +0.123] | +0.087 | +0.087 |
| SOL | H4 | TRAIN | +0.075 | +0.057 | +0.018 [-0.365, +0.436] | +0.027 | +0.027 |
| SOL | H4 | VALIDATE | +0.183 | +0.071 | +0.112 [-0.243, +0.473] | +0.035 | +0.033 |

### 5.4 The two setups apart: "with" = setup A, the wave-3 trigger; "against" = setup B, five waves done (descriptive split; no verdict)

| asset | tf | segment | with: n | with: net R x1 | with: real − baseline | against: n | against: net R x1 | against: real − baseline |
|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 16247 | -1.076 | +0.128 | 2207 | -4.573 | +0.422 |
| BTC | M1 | VALIDATE | 10916 | -1.398 | +0.136 | 1970 | -55.705 | -42.398 |
| BTC | M5 | TRAIN | 3087 | -0.512 | -0.071 | 353 | -0.801 | +0.137 |
| BTC | M5 | VALIDATE | 2122 | -0.589 | -0.022 | 329 | -1.140 | +0.048 |
| BTC | M15 | TRAIN | 918 | -0.322 | -0.076 | 128 | -0.282 | +0.145 |
| BTC | M15 | VALIDATE | 626 | -0.301 | -0.011 | 99 | -0.723 | -0.173 |
| BTC | H1 | TRAIN | 196 | -0.196 | -0.109 | 52 | -0.535 | -0.164 |
| BTC | H1 | VALIDATE | 143 | -0.172 | -0.078 | 27 | -0.324 | +0.017 |
| BTC | H4 | TRAIN | 37 | +0.081 | +0.024 | 6 | -0.235 | -0.136 |
| BTC | H4 | VALIDATE | 39 | +0.049 | +0.052 | 7 | -1.119 | -0.681 |
| ETH | M1 | TRAIN | 15842 | -0.858 | +0.083 | 2362 | -3.152 | -0.166 |
| ETH | M1 | VALIDATE | 11088 | -0.960 | +0.032 | 1797 | -2.347 | +0.115 |
| ETH | M5 | TRAIN | 3033 | -0.387 | -0.039 | 452 | -0.557 | +0.067 |
| ETH | M5 | VALIDATE | 2034 | -0.355 | +0.030 | 311 | -0.921 | -0.103 |
| ETH | M15 | TRAIN | 943 | -0.242 | -0.066 | 140 | -0.429 | -0.188 |
| ETH | M15 | VALIDATE | 625 | -0.210 | -0.015 | 119 | -0.209 | +0.126 |
| ETH | H1 | TRAIN | 196 | -0.069 | -0.019 | 44 | -0.016 | +0.266 |
| ETH | H1 | VALIDATE | 161 | -0.106 | +0.003 | 27 | -0.457 | -0.324 |
| ETH | H4 | TRAIN | 41 | -0.137 | -0.108 | 8 | +0.954 | +1.110 |
| ETH | H4 | VALIDATE | 36 | -0.247 | -0.163 | 7 | +2.238 | +2.286 |
| SOL | M1 | TRAIN | 14098 | -0.431 | +0.012 | 2420 | -1.164 | +0.039 |
| SOL | M1 | VALIDATE | 10620 | -0.590 | -0.004 | 1903 | -1.593 | -0.025 |
| SOL | M5 | TRAIN | 2928 | -0.162 | +0.024 | 483 | -0.283 | +0.138 |
| SOL | M5 | VALIDATE | 2131 | -0.236 | +0.005 | 318 | -0.694 | -0.126 |
| SOL | M15 | TRAIN | 969 | -0.084 | -0.000 | 168 | -0.317 | -0.142 |
| SOL | M15 | VALIDATE | 649 | -0.181 | -0.050 | 128 | -0.377 | -0.111 |
| SOL | H1 | TRAIN | 234 | -0.018 | +0.031 | 46 | -0.298 | -0.189 |
| SOL | H1 | VALIDATE | 165 | +0.036 | +0.025 | 41 | -0.447 | -0.294 |
| SOL | H4 | TRAIN | 46 | +0.084 | +0.060 | 7 | -0.190 | -0.258 |
| SOL | H4 | VALIDATE | 42 | +0.050 | +0.019 | 6 | +0.835 | +0.749 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ |
|---|---|---|---|---|---|
| BTC | M1 | 30000 | 5000 | 442 | 0 |
| BTC | M5 | 30000 | 5000 | 401 | 0 |
| BTC | M15 | 25975 | 5000 | 340 | 0 |
| BTC | H1 | 6493 | 5000 | 86 | 0 |
| BTC | H4 | 1623 | 1623 | 20 | 0 |
| ETH | M1 | 30000 | 5000 | 436 | 0 |
| ETH | M5 | 30000 | 5000 | 452 | 0 |
| ETH | M15 | 25975 | 5000 | 359 | 0 |
| ETH | H1 | 6493 | 5000 | 90 | 0 |
| ETH | H4 | 1623 | 1623 | 24 | 0 |
| SOL | M1 | 30000 | 5000 | 441 | 0 |
| SOL | M5 | 30000 | 5000 | 433 | 0 |
| SOL | M15 | 24159 | 5000 | 322 | 0 |
| SOL | H1 | 6039 | 5000 | 83 | 0 |
| SOL | H4 | 1509 | 1510 | 21 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | M1 | DOWN/HIGH/WEEKDAY | 668 | -0.027 | -1.104 | [-1.409, -0.833] | -0.053 | n >= 100 |
| BTC | M1 | DOWN/HIGH/WEEKEND | 308 | -0.049 | -2.001 | [-2.549, -1.473] | +0.542 | n >= 100 |
| BTC | M1 | DOWN/LOW/WEEKDAY | 196 | +0.621 | -5.205 | [-9.960, +0.254] | -1.340 | n >= 100 |
| BTC | M1 | DOWN/LOW/WEEKEND | 69 | +0.775 | -6.073 | [-11.181, -4.155] | +1.742 | THIN (under 100) |
| BTC | M1 | FLAT/HIGH/WEEKDAY | 2702 | -0.007 | -1.273 | [-1.522, -1.096] | -0.004 | n >= 100 |
| BTC | M1 | FLAT/HIGH/WEEKEND | 1053 | +0.068 | -2.541 | [-3.527, -1.869] | +0.221 | n >= 100 |
| BTC | M1 | FLAT/LOW/WEEKDAY | 2467 | +0.060 | -14.022 | [-39.803, -1.738] | -10.308 | n >= 100 |
| BTC | M1 | FLAT/LOW/WEEKEND | 1028 | -0.007 | -22.256 | [-64.201, -3.353] | -15.953 | n >= 100 |
| BTC | M1 | UP/HIGH/WEEKDAY | 1347 | -0.022 | -1.685 | [-2.850, -1.044] | +0.116 | n >= 100 |
| BTC | M1 | UP/HIGH/WEEKEND | 576 | +0.076 | -1.823 | [-2.304, -1.409] | +0.364 | n >= 100 |
| BTC | M1 | UP/LOW/WEEKDAY | 1813 | +0.003 | -12.011 | [-35.743, -1.396] | -8.323 | n >= 100 |
| BTC | M1 | UP/LOW/WEEKEND | 659 | +0.094 | -50.868 | [-167.462, -2.313] | -38.986 | n >= 100 |
| BTC | M5 | DOWN/HIGH/WEEKDAY | 111 | +0.038 | -0.389 | [-0.586, -0.217] | -0.037 | n >= 100 |
| BTC | M5 | DOWN/HIGH/WEEKEND | 67 | -0.158 | -0.790 | [-1.029, -0.505] | -0.070 | THIN (under 100) |
| BTC | M5 | DOWN/LOW/WEEKDAY | 44 | +0.348 | -0.448 | [-0.800, -0.080] | +0.210 | THIN (under 100) |
| BTC | M5 | DOWN/LOW/WEEKEND | 14 | -0.332 | -1.734 | — | -0.263 | CANNOT SEPARATE |
| BTC | M5 | FLAT/HIGH/WEEKDAY | 494 | +0.001 | -0.506 | [-0.640, -0.369] | -0.044 | n >= 100 |
| BTC | M5 | FLAT/HIGH/WEEKEND | 203 | +0.003 | -0.738 | [-0.913, -0.568] | +0.008 | n >= 100 |
| BTC | M5 | FLAT/LOW/WEEKDAY | 470 | +0.116 | -0.632 | [-0.782, -0.484] | +0.087 | n >= 100 |
| BTC | M5 | FLAT/LOW/WEEKEND | 199 | -0.157 | -1.406 | [-1.655, -1.162] | -0.123 | n >= 100 |
| BTC | M5 | UP/HIGH/WEEKDAY | 249 | +0.004 | -0.417 | [-0.582, -0.257] | -0.030 | n >= 100 |
| BTC | M5 | UP/HIGH/WEEKEND | 118 | +0.011 | -0.780 | [-1.078, -0.487] | -0.090 | n >= 100 |
| BTC | M5 | UP/LOW/WEEKDAY | 351 | +0.020 | -0.569 | [-0.795, -0.373] | -0.030 | n >= 100 |
| BTC | M5 | UP/LOW/WEEKEND | 131 | +0.085 | -0.855 | [-1.114, -0.625] | +0.037 | n >= 100 |
| BTC | M15 | DOWN/HIGH/WEEKDAY | 30 | +0.142 | -0.109 | [-0.388, +0.243] | +0.084 | THIN (under 100) |
| BTC | M15 | DOWN/HIGH/WEEKEND | 20 | +0.272 | -0.097 | [-0.664, +0.497] | +0.150 | THIN (under 100) |
| BTC | M15 | DOWN/LOW/WEEKDAY | 12 | -0.065 | -0.383 | — | +0.040 | CANNOT SEPARATE |
| BTC | M15 | DOWN/LOW/WEEKEND | 5 | +0.407 | -0.455 | — | +0.290 | CANNOT SEPARATE |
| BTC | M15 | FLAT/HIGH/WEEKDAY | 159 | -0.058 | -0.324 | [-0.513, -0.120] | -0.052 | n >= 100 |
| BTC | M15 | FLAT/HIGH/WEEKEND | 63 | +0.102 | -0.328 | [-0.658, -0.024] | +0.072 | THIN (under 100) |
| BTC | M15 | FLAT/LOW/WEEKDAY | 141 | +0.094 | -0.275 | [-0.505, -0.044] | +0.011 | n >= 100 |
| BTC | M15 | FLAT/LOW/WEEKEND | 58 | -0.133 | -0.789 | [-1.103, -0.454] | -0.172 | THIN (under 100) |
| BTC | M15 | UP/HIGH/WEEKDAY | 78 | +0.075 | -0.158 | [-0.348, +0.080] | +0.088 | THIN (under 100) |
| BTC | M15 | UP/HIGH/WEEKEND | 35 | -0.065 | -0.429 | [-0.826, -0.001] | -0.057 | THIN (under 100) |
| BTC | M15 | UP/LOW/WEEKDAY | 86 | -0.193 | -0.474 | [-0.675, -0.300] | -0.219 | THIN (under 100) |
| BTC | M15 | UP/LOW/WEEKEND | 38 | -0.163 | -0.614 | [-0.943, -0.292] | -0.140 | THIN (under 100) |
| BTC | H1 | DOWN/HIGH/WEEKDAY | 6 | -0.678 | -0.760 | — | -0.593 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKEND | 4 | +0.566 | +0.409 | — | -0.087 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKDAY | 1 | -1.000 | -1.044 | — | -0.624 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKEND | 2 | +0.571 | +0.412 | — | +1.455 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 34 | +0.215 | +0.099 | [-0.332, +0.643] | +0.257 | THIN (under 100) |
| BTC | H1 | FLAT/HIGH/WEEKEND | 17 | -0.409 | -0.583 | — | -0.420 | CANNOT SEPARATE |
| BTC | H1 | FLAT/LOW/WEEKDAY | 34 | +0.049 | -0.101 | [-0.428, +0.241] | +0.040 | THIN (under 100) |
| BTC | H1 | FLAT/LOW/WEEKEND | 19 | +0.337 | +0.097 | — | +0.202 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKDAY | 18 | -0.557 | -0.641 | — | -0.564 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKEND | 7 | +0.188 | +0.020 | — | +0.062 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKDAY | 20 | -0.068 | -0.205 | [-0.631, +0.217] | -0.050 | THIN (under 100) |
| BTC | H1 | UP/LOW/WEEKEND | 8 | -0.581 | -0.814 | — | -0.649 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKDAY | 2 | -0.144 | -0.187 | — | -0.308 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKEND | 1 | +1.478 | +1.433 | — | +0.926 | CANNOT SEPARATE |
| BTC | H4 | DOWN/LOW/WEEKDAY | 1 | -1.000 | -1.102 | — | -1.495 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKDAY | 13 | +0.153 | +0.099 | — | +0.177 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKEND | 2 | -0.137 | -0.172 | — | +0.006 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKDAY | 11 | -0.259 | -0.341 | — | -0.326 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKEND | 4 | -0.315 | -0.408 | — | -0.195 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKDAY | 5 | -0.543 | -0.591 | — | -0.568 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKDAY | 6 | +0.503 | +0.446 | — | +0.556 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKEND | 1 | -1.000 | -1.162 | — | -0.008 | CANNOT SEPARATE |
| ETH | M1 | DOWN/HIGH/WEEKDAY | 2091 | +0.002 | -0.823 | [-0.919, -0.735] | +0.003 | n >= 100 |
| ETH | M1 | DOWN/HIGH/WEEKEND | 859 | +0.155 | -1.093 | [-1.289, -0.910] | +0.143 | n >= 100 |
| ETH | M1 | DOWN/LOW/WEEKDAY | 225 | +0.195 | -1.736 | [-2.320, -1.163] | +0.510 | n >= 100 |
| ETH | M1 | DOWN/LOW/WEEKEND | 58 | +0.162 | -3.229 | [-3.981, -2.477] | +0.635 | THIN (under 100) |
| ETH | M1 | FLAT/HIGH/WEEKDAY | 2101 | +0.009 | -1.110 | [-1.351, -0.915] | -0.059 | n >= 100 |
| ETH | M1 | FLAT/HIGH/WEEKEND | 807 | +0.044 | -1.463 | [-1.691, -1.222] | +0.008 | n >= 100 |
| ETH | M1 | FLAT/LOW/WEEKDAY | 1403 | +0.013 | -1.354 | [-1.546, -1.163] | +0.011 | n >= 100 |
| ETH | M1 | FLAT/LOW/WEEKEND | 548 | +0.073 | -2.314 | [-2.756, -1.882] | +0.447 | n >= 100 |
| ETH | M1 | UP/HIGH/WEEKDAY | 2131 | +0.021 | -0.879 | [-0.994, -0.768] | +0.033 | n >= 100 |
| ETH | M1 | UP/HIGH/WEEKEND | 942 | +0.034 | -1.482 | [-1.912, -1.165] | -0.009 | n >= 100 |
| ETH | M1 | UP/LOW/WEEKDAY | 1235 | +0.062 | -0.851 | [-1.034, -0.688] | +0.015 | n >= 100 |
| ETH | M1 | UP/LOW/WEEKEND | 485 | +0.057 | -1.288 | [-1.617, -1.011] | +0.113 | n >= 100 |
| ETH | M5 | DOWN/HIGH/WEEKDAY | 371 | +0.088 | -0.276 | [-0.411, -0.135] | +0.051 | n >= 100 |
| ETH | M5 | DOWN/HIGH/WEEKEND | 153 | +0.007 | -0.470 | [-0.652, -0.272] | -0.044 | n >= 100 |
| ETH | M5 | DOWN/LOW/WEEKDAY | 43 | +0.086 | -0.659 | [-1.410, -0.425] | +0.010 | THIN (under 100) |
| ETH | M5 | DOWN/LOW/WEEKEND | 10 | -0.716 | -1.941 | — | -0.344 | CANNOT SEPARATE |
| ETH | M5 | FLAT/HIGH/WEEKDAY | 367 | -0.037 | -0.455 | [-0.559, -0.353] | -0.068 | n >= 100 |
| ETH | M5 | FLAT/HIGH/WEEKEND | 150 | -0.053 | -0.689 | [-0.916, -0.459] | -0.054 | n >= 100 |
| ETH | M5 | FLAT/LOW/WEEKDAY | 258 | +0.118 | -0.410 | [-0.577, -0.242] | +0.092 | n >= 100 |
| ETH | M5 | FLAT/LOW/WEEKEND | 97 | -0.159 | -1.056 | [-1.388, -0.718] | -0.201 | THIN (under 100) |
| ETH | M5 | UP/HIGH/WEEKDAY | 401 | +0.150 | -0.212 | [-0.324, -0.081] | +0.148 | n >= 100 |
| ETH | M5 | UP/HIGH/WEEKEND | 188 | +0.023 | -0.529 | [-0.677, -0.386] | +0.022 | n >= 100 |
| ETH | M5 | UP/LOW/WEEKDAY | 216 | -0.026 | -0.350 | [-0.487, -0.211] | -0.037 | n >= 100 |
| ETH | M5 | UP/LOW/WEEKEND | 91 | -0.042 | -0.538 | [-0.792, -0.269] | -0.067 | THIN (under 100) |
| ETH | M15 | DOWN/HIGH/WEEKDAY | 107 | -0.144 | -0.296 | [-0.528, -0.067] | -0.158 | n >= 100 |
| ETH | M15 | DOWN/HIGH/WEEKEND | 52 | +0.137 | -0.132 | [-0.459, +0.254] | +0.106 | THIN (under 100) |
| ETH | M15 | DOWN/LOW/WEEKDAY | 17 | +0.024 | -0.353 | — | +0.032 | CANNOT SEPARATE |
| ETH | M15 | DOWN/LOW/WEEKEND | 4 | +0.571 | -0.124 | — | +0.315 | CANNOT SEPARATE |
| ETH | M15 | FLAT/HIGH/WEEKDAY | 122 | +0.016 | -0.189 | [-0.406, +0.070] | +0.017 | n >= 100 |
| ETH | M15 | FLAT/HIGH/WEEKEND | 43 | +0.258 | -0.059 | [-0.431, +0.301] | +0.240 | THIN (under 100) |
| ETH | M15 | FLAT/LOW/WEEKDAY | 86 | +0.137 | -0.136 | [-0.325, +0.056] | +0.046 | THIN (under 100) |
| ETH | M15 | FLAT/LOW/WEEKEND | 28 | -0.377 | -0.780 | [-1.119, -0.342] | -0.346 | THIN (under 100) |
| ETH | M15 | UP/HIGH/WEEKDAY | 114 | -0.039 | -0.238 | [-0.493, +0.029] | -0.023 | n >= 100 |
| ETH | M15 | UP/HIGH/WEEKEND | 61 | -0.019 | -0.315 | [-0.633, +0.020] | -0.069 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKDAY | 74 | +0.146 | -0.039 | [-0.319, +0.224] | +0.096 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKEND | 36 | +0.198 | -0.066 | [-0.501, +0.323] | +0.229 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 27 | -0.305 | -0.381 | [-0.737, +0.076] | -0.334 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKEND | 15 | -0.061 | -0.152 | — | +0.121 | CANNOT SEPARATE |
| ETH | H1 | DOWN/LOW/WEEKDAY | 1 | -1.000 | -1.117 | — | -0.759 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 29 | +0.039 | -0.076 | [-0.450, +0.333] | -0.175 | THIN (under 100) |
| ETH | H1 | FLAT/HIGH/WEEKEND | 17 | +0.095 | -0.030 | — | +0.125 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKDAY | 21 | +0.412 | +0.276 | [-0.284, +0.786] | +0.390 | THIN (under 100) |
| ETH | H1 | FLAT/LOW/WEEKEND | 12 | +0.384 | +0.182 | — | +0.444 | CANNOT SEPARATE |
| ETH | H1 | UP/HIGH/WEEKDAY | 35 | -0.519 | -0.621 | [-0.857, -0.353] | -0.423 | THIN (under 100) |
| ETH | H1 | UP/HIGH/WEEKEND | 13 | +0.308 | +0.194 | — | +0.364 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKDAY | 13 | -0.193 | -0.311 | — | -0.086 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKEND | 5 | +0.591 | +0.469 | — | +0.079 | CANNOT SEPARATE |
| ETH | H4 | DOWN/HIGH/WEEKDAY | 5 | -0.252 | -0.282 | — | -0.162 | CANNOT SEPARATE |
| ETH | H4 | DOWN/HIGH/WEEKEND | 1 | -1.000 | -1.057 | — | -0.786 | CANNOT SEPARATE |
| ETH | H4 | DOWN/LOW/WEEKDAY | 2 | -1.000 | -1.092 | — | -0.623 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKDAY | 5 | +0.171 | +0.119 | — | +0.230 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKEND | 4 | -0.223 | -0.332 | — | -0.424 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKDAY | 4 | -0.032 | -0.082 | — | +0.129 | CANNOT SEPARATE |
| ETH | H4 | UP/HIGH/WEEKDAY | 12 | +1.104 | +1.047 | — | +1.111 | CANNOT SEPARATE |
| ETH | H4 | UP/HIGH/WEEKEND | 3 | -1.000 | -1.061 | — | -1.366 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKDAY | 5 | +0.301 | +0.253 | — | +0.260 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKEND | 2 | +0.973 | +0.911 | — | +1.228 | CANNOT SEPARATE |
| SOL | M1 | DOWN/HIGH/WEEKDAY | 1645 | -0.055 | -0.695 | [-0.799, -0.596] | -0.066 | n >= 100 |
| SOL | M1 | DOWN/HIGH/WEEKEND | 659 | -0.075 | -0.886 | [-1.029, -0.752] | -0.054 | n >= 100 |
| SOL | M1 | DOWN/LOW/WEEKDAY | 705 | +0.008 | -0.747 | [-0.883, -0.626] | +0.021 | n >= 100 |
| SOL | M1 | DOWN/LOW/WEEKEND | 277 | -0.066 | -1.120 | [-1.285, -0.941] | -0.055 | n >= 100 |
| SOL | M1 | FLAT/HIGH/WEEKDAY | 812 | -0.043 | -0.678 | [-0.787, -0.571] | -0.065 | n >= 100 |
| SOL | M1 | FLAT/HIGH/WEEKEND | 376 | +0.065 | -0.699 | [-0.895, -0.499] | +0.050 | n >= 100 |
| SOL | M1 | FLAT/LOW/WEEKDAY | 1362 | -0.003 | -0.826 | [-0.894, -0.761] | +0.004 | n >= 100 |
| SOL | M1 | FLAT/LOW/WEEKEND | 662 | +0.021 | -1.135 | [-1.274, -0.993] | +0.017 | n >= 100 |
| SOL | M1 | UP/HIGH/WEEKDAY | 1549 | +0.006 | -0.497 | [-0.587, -0.419] | -0.019 | n >= 100 |
| SOL | M1 | UP/HIGH/WEEKEND | 656 | +0.049 | -0.592 | [-0.725, -0.453] | +0.027 | n >= 100 |
| SOL | M1 | UP/LOW/WEEKDAY | 2867 | +0.044 | -0.693 | [-0.786, -0.599] | +0.016 | n >= 100 |
| SOL | M1 | UP/LOW/WEEKEND | 953 | +0.005 | -0.944 | [-1.084, -0.815] | +0.039 | n >= 100 |
| SOL | M5 | DOWN/HIGH/WEEKDAY | 290 | -0.025 | -0.294 | [-0.438, -0.151] | -0.053 | n >= 100 |
| SOL | M5 | DOWN/HIGH/WEEKEND | 122 | +0.113 | -0.201 | [-0.411, +0.029] | +0.063 | n >= 100 |
| SOL | M5 | DOWN/LOW/WEEKDAY | 132 | +0.001 | -0.366 | [-0.571, -0.180] | -0.034 | n >= 100 |
| SOL | M5 | DOWN/LOW/WEEKEND | 55 | +0.298 | -0.121 | [-0.489, +0.312] | +0.236 | THIN (under 100) |
| SOL | M5 | FLAT/HIGH/WEEKDAY | 145 | -0.157 | -0.423 | [-0.603, -0.215] | -0.178 | n >= 100 |
| SOL | M5 | FLAT/HIGH/WEEKEND | 60 | +0.032 | -0.250 | [-0.473, +0.009] | -0.025 | THIN (under 100) |
| SOL | M5 | FLAT/LOW/WEEKDAY | 282 | -0.009 | -0.390 | [-0.516, -0.253] | -0.043 | n >= 100 |
| SOL | M5 | FLAT/LOW/WEEKEND | 126 | +0.042 | -0.382 | [-0.555, -0.203] | +0.016 | n >= 100 |
| SOL | M5 | UP/HIGH/WEEKDAY | 317 | +0.047 | -0.143 | [-0.256, -0.022] | +0.042 | n >= 100 |
| SOL | M5 | UP/HIGH/WEEKEND | 132 | -0.043 | -0.301 | [-0.562, -0.020] | -0.053 | n >= 100 |
| SOL | M5 | UP/LOW/WEEKDAY | 586 | +0.068 | -0.218 | [-0.323, -0.114] | +0.071 | n >= 100 |
| SOL | M5 | UP/LOW/WEEKEND | 202 | -0.194 | -0.556 | [-0.755, -0.356] | -0.200 | n >= 100 |
| SOL | M15 | DOWN/HIGH/WEEKDAY | 90 | -0.112 | -0.266 | [-0.498, -0.019] | -0.085 | THIN (under 100) |
| SOL | M15 | DOWN/HIGH/WEEKEND | 41 | +0.180 | +0.011 | [-0.328, +0.379] | +0.129 | THIN (under 100) |
| SOL | M15 | DOWN/LOW/WEEKDAY | 47 | +0.164 | +0.016 | [-0.346, +0.466] | +0.113 | THIN (under 100) |
| SOL | M15 | DOWN/LOW/WEEKEND | 16 | -0.117 | -0.341 | — | -0.087 | CANNOT SEPARATE |
| SOL | M15 | FLAT/HIGH/WEEKDAY | 47 | -0.250 | -0.453 | [-0.671, -0.252] | -0.263 | THIN (under 100) |
| SOL | M15 | FLAT/HIGH/WEEKEND | 26 | -0.185 | -0.382 | [-0.768, +0.136] | -0.230 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKDAY | 90 | +0.240 | +0.006 | [-0.206, +0.238] | +0.169 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKEND | 43 | -0.348 | -0.602 | [-0.870, -0.309] | -0.327 | THIN (under 100) |
| SOL | M15 | UP/HIGH/WEEKDAY | 97 | -0.029 | -0.146 | [-0.336, +0.067] | -0.060 | THIN (under 100) |
| SOL | M15 | UP/HIGH/WEEKEND | 36 | -0.304 | -0.427 | [-0.707, -0.112] | -0.326 | THIN (under 100) |
| SOL | M15 | UP/LOW/WEEKDAY | 177 | -0.043 | -0.202 | [-0.402, -0.011] | -0.060 | n >= 100 |
| SOL | M15 | UP/LOW/WEEKEND | 67 | -0.038 | -0.232 | [-0.414, -0.048] | -0.041 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 32 | -0.127 | -0.194 | [-0.549, +0.190] | -0.234 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKEND | 7 | +1.475 | +1.364 | — | +1.366 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKDAY | 11 | +0.097 | +0.003 | — | +0.050 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKEND | 6 | -0.033 | -0.117 | — | +0.153 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 9 | -0.088 | -0.163 | — | -0.075 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKEND | 7 | -0.018 | -0.117 | — | -0.104 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKDAY | 27 | -0.406 | -0.568 | [-0.954, -0.096] | -0.505 | THIN (under 100) |
| SOL | H1 | FLAT/LOW/WEEKEND | 12 | -0.084 | -0.176 | — | -0.205 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKDAY | 20 | +0.105 | +0.052 | [-0.249, +0.373] | -0.019 | THIN (under 100) |
| SOL | H1 | UP/HIGH/WEEKEND | 10 | +0.028 | -0.028 | — | +0.062 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKDAY | 48 | +0.164 | +0.092 | [-0.242, +0.485] | +0.088 | THIN (under 100) |
| SOL | H1 | UP/LOW/WEEKEND | 17 | +0.061 | -0.037 | — | +0.095 | CANNOT SEPARATE |
| SOL | H4 | DOWN/HIGH/WEEKDAY | 5 | -0.172 | -0.200 | — | -0.056 | CANNOT SEPARATE |
| SOL | H4 | DOWN/HIGH/WEEKEND | 3 | +0.482 | +0.456 | — | +0.024 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKDAY | 3 | +0.025 | -0.002 | — | +0.094 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKEND | 1 | +0.806 | +0.767 | — | +1.304 | CANNOT SEPARATE |
| SOL | H4 | FLAT/HIGH/WEEKEND | 2 | +1.531 | +1.503 | — | +1.792 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKDAY | 7 | -0.040 | -0.084 | — | -0.234 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKEND | 3 | -0.276 | -0.318 | — | -0.125 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKDAY | 6 | +0.158 | +0.140 | — | -0.049 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKEND | 2 | +0.259 | +0.234 | — | +0.197 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKDAY | 13 | -0.087 | -0.118 | — | -0.146 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKEND | 3 | +1.668 | +1.576 | — | +1.389 | CANNOT SEPARATE |

## 6. Known limits

- My expectation before the run, written in plan 5.6: the weakest of the twelve.
- Two different setups are pooled (one with the impulse, one against it); 5.4 splits them, and each half is a smaller sample.
- Setup A's stop is the wave-2 end, which can be far: R is large in price, so costs in R are small and the target (1.0 x wave 1 from wave 2) can be under 1R.
- **A mean in R can be ruled by a handful of plans.** Setup B's stop is the wave-5 end and its entry is the close of the bar that confirms it, so the two can lie within a tick of each other: measured on BTC M1 SPOT VALIDATE, 59 of 12,892 plans have a stop under 1 basis point from the entry (58 of them setup B), 9 under 0.1 bp. Fees over such a risk are hundreds of R; that is why that cell's mean net R and its interval are so wide. The plans are the Terminal's own and are not filtered here (a filter chosen after seeing this would be tuning).
- Plan 5.6: if it does not beat the random baseline out of sample, it is drawn as a label with NO plan lines, or not shipped.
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
| BTC | M1 | 8 | 12886 | **NOT WORTH THE COST** |  | gross mean R lower bound > 0 but net mean R at cost x1 <= 0 | not different from the twins' (-0.140 [-0.353, +0.006]) |
| BTC | M5 | 8 | 2451 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.006 [-0.041, +0.053]) |
| BTC | M15 | 8 | 725 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.026 [-0.114, +0.058]) |
| BTC | H1 | 8 | 170 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.065 [-0.247, +0.117]) |
| BTC | H4 | 8 | 46 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.060 [-0.387, +0.268]) |
| ETH | M1 | 8 | 12885 | **NOT WORTH THE COST** |  | gross mean R lower bound > 0 but net mean R at cost x1 <= 0 | real gross above the twins' (+0.023, lower bound +0.003) |
| ETH | M5 | 8 | 2345 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.019 [-0.029, +0.070]) |
| ETH | M15 | 8 | 744 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.010 [-0.082, +0.099]) |
| ETH | H1 | 8 | 188 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.046 [-0.227, +0.132]) |
| ETH | H4 | 8 | 43 | **NOT ROBUST** | THIN: under 100, not enough to judge | net x1 lower bound <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.239 [-0.344, +1.085]) |
| SOL | M1 | 8 | 12523 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.007 [-0.029, +0.015]) |
| SOL | M5 | 8 | 2449 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.003 [-0.048, +0.044]) |
| SOL | M15 | 8 | 777 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.058 [-0.139, +0.029]) |
| SOL | H1 | 8 | 206 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.038 [-0.188, +0.123]) |
| SOL | H4 | 8 | 48 | **NOT ROBUST** | THIN: under 100, not enough to judge | net x1 lower bound <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.112 [-0.243, +0.473]) |

**Read NOT WORTH THE COST with the last column.** The label is the rule fixed beforehand (gross lower bound > 0, net ≤ 0). In 1 of the 2 such rows the real gross R is NOT above the gross R of the random twins: there the positive gross is shared by random plans of the same order type (the fill model: an order filled at exactly its trigger price; see `reports/fill_engine_null_check.md`) and is not an edge of the pattern. In the other 1 it is above the twins' by the amount shown; compare that amount with the mean cost in R in table 5.3b.

Chance alone at 5 % over 15 combinations: about 0.75 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
