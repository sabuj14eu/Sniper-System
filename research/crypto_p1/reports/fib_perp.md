# Fibonacci extension + Fibonacci plan (plan 5.2) — P1 offline report — USD-M PERPETUAL

Generated 2026-12-26T17:40:05Z · version `p1-perp-v1` · run wall-clock 128.6 s · market PERP · venue Binance · source data.binance.vision USD-M futures 1m klines + fundingRate.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/fib_perp.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 15 asset x timeframe combinations the PROVISIONAL verdicts are: NOT ROBUST: 10, NOT WORTH THE COST: 5. See section 7.

## 2. Required data source

Binance USD-M PERPETUAL 1m klines and the funding-rate history, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance's USD-M perpetual's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

Ported from the SignalMesh Terminal `fibplan.py` (fib-plan-v1) on the A-B-C of `studies.fib_extension` (commit ae89d33); a test compares the port with the Terminal's own code.

- **Swings:** confirmed pivots of strength L (a high strictly above the L bars before it and at or above the L bars after it; known L bars later). Alternating list: a more extreme pivot of the same kind replaces the newest.
- **A-B-C:** the three newest pivots, C strictly between A and B (a pullback that holds inside the first leg). Direction = the A→B leg.
- **Extension levels (the study):** C + ratio x (B − A), ratios 0.618, 1.0, 1.272, 1.618, 2.0, 2.618 — FIXED, never searched.
- **Plan:** made at the close of the bar that confirms C. STOP entry at B; SL = C; TP1 = C + 1.0 x leg; TP2 = C + 1.618 x leg. Not recorded when price already traded at or through B between C and the confirming bar ("entry already passed"), nor before the pivot list has settled (the Terminal's `settled` rule).
- **Cancelled before entry:** a close of the study timeframe beyond C. **Horizon:** 60 bars from the confirming bar.
- **Tested family:** pivot strength 5 (start value), 3, 8.

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL| − funding; cost = fee in (2 bps maker for a limit, 5 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `pivot_strength` | why |
|---|---|---|---|
| BTC | M1 | 3 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 10.93 |
| BTC | M5 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.84 |
| BTC | M15 | 3 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.47 |
| BTC | H1 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.46 |
| BTC | H4 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.43 |
| ETH | M1 | 3 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 5.55 |
| ETH | M5 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 2.22 |
| ETH | M15 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.89 |
| ETH | H1 | 5 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 2.09 |
| ETH | H4 | 3 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.03 |
| SOL | M1 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 2.12 |
| SOL | M5 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 2.54 |
| SOL | M15 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 2.93 |
| SOL | H1 | 3 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.84 |
| SOL | H4 | 8 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.41 |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 3 (5, 3, 8); combinations (asset x timeframe) tested: 15; variant runs in total: 45. If nothing here had any edge, a 5 % test over 15 combinations would still pass about **0.75** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 5 | 30562 | 133 | 62.1 % | +0.034 [+0.019, +0.049] | -0.706 [-0.775, -0.635] | -1.446 [-1.599, -1.311] | -0.764 | +0.059 [-0.010, +0.122] | +6.77 |
| BTC | M1 | 3 **selected** | 48934 | 488 | 63.9 % | +0.047 [+0.034, +0.060] | -0.895 [-0.990, -0.808] | -1.837 [-2.031, -1.661] | -0.980 | +0.086 [+0.004, +0.164] | +10.93 |
| BTC | M1 | 8 | 19267 | 56 | 60.1 % | +0.035 [+0.021, +0.050] | -0.560 [-0.619, -0.505] | -1.156 [-1.285, -1.039] | -0.609 | +0.050 [-0.010, +0.104] | +5.24 |
| BTC | M5 | 5 | 6398 | 6 | 64.7 % | +0.013 [-0.018, +0.045] | -0.304 [-0.353, -0.257] | -0.621 [-0.697, -0.554] | -0.299 | -0.005 [-0.049, +0.038] | -0.34 |
| BTC | M5 | 3 | 10456 | 22 | 65.8 % | +0.014 [-0.008, +0.036] | -0.379 [-0.428, -0.338] | -0.771 [-0.852, -0.694] | -0.379 | -0.001 [-0.042, +0.039] | -0.11 |
| BTC | M5 | 8 **selected** | 3956 | 4 | 60.9 % | +0.017 [-0.019, +0.053] | -0.234 [-0.278, -0.191] | -0.485 [-0.544, -0.426] | -0.249 | +0.015 [-0.029, +0.059] | +0.84 |
| BTC | M15 | 5 | 2222 | 6 | 65.4 % | +0.000 [-0.046, +0.048] | -0.168 [-0.222, -0.118] | -0.337 [-0.398, -0.280] | -0.175 | +0.007 [-0.043, +0.059] | +0.30 |
| BTC | M15 | 3 **selected** | 3578 | 11 | 66.4 % | +0.032 [-0.013, +0.075] | -0.185 [-0.237, -0.139] | -0.402 [-0.462, -0.340] | -0.216 | +0.031 [-0.019, +0.079] | +1.47 |
| BTC | M15 | 8 | 1420 | 5 | 61.1 % | +0.008 [-0.047, +0.059] | -0.127 [-0.185, -0.069] | -0.262 [-0.323, -0.199] | -0.133 | +0.005 [-0.056, +0.067] | +0.18 |
| BTC | H1 | 5 | 557 | 0 | 59.1 % | -0.054 [-0.164, +0.061] | -0.145 [-0.253, -0.030] | -0.232 [-0.346, -0.114] | -0.067 | -0.078 [-0.192, +0.043] | -1.49 |
| BTC | H1 | 3 | 959 | 2 | 65.4 % | +0.012 [-0.076, +0.102] | -0.097 [-0.186, +0.001] | -0.203 [-0.293, -0.100] | -0.102 | +0.006 [-0.085, +0.101] | +0.15 |
| BTC | H1 | 8 **selected** | 335 | 0 | 59.7 % | +0.040 [-0.095, +0.175] | -0.026 [-0.165, +0.109] | -0.090 [-0.227, +0.044] | -0.055 | +0.028 [-0.107, +0.162] | +0.46 |
| BTC | H4 | 5 | 151 | 0 | 58.3 % | -0.150 [-0.322, +0.031] | -0.198 [-0.379, -0.015] | -0.237 [-0.412, -0.061] | +0.053 | -0.251 [-0.427, -0.075] | -2.84 |
| BTC | H4 | 3 | 236 | 0 | 64.0 % | -0.020 [-0.177, +0.132] | -0.075 [-0.225, +0.083] | -0.123 [-0.273, +0.033] | -0.034 | -0.041 [-0.210, +0.122] | -0.46 |
| BTC | H4 | 8 **selected** | 85 | 0 | 58.8 % | +0.075 [-0.146, +0.304] | +0.039 [-0.189, +0.271] | +0.013 [-0.221, +0.235] | -0.007 | +0.046 [-0.160, +0.260] | +0.43 |
| ETH | M1 | 5 | 29993 | 123 | 62.1 % | +0.040 [+0.024, +0.055] | -0.528 [-0.587, -0.471] | -1.096 [-1.221, -0.989] | -0.558 | +0.029 [-0.018, +0.075] | +3.75 |
| ETH | M1 | 3 **selected** | 48164 | 447 | 64.0 % | +0.045 [+0.032, +0.057] | -0.676 [-0.747, -0.606] | -1.397 [-1.545, -1.257] | -0.715 | +0.038 [-0.019, +0.099] | +5.55 |
| ETH | M1 | 8 | 18677 | 30 | 59.8 % | +0.047 [+0.029, +0.064] | -0.407 [-0.457, -0.362] | -0.861 [-0.956, -0.769] | -0.443 | +0.036 [-0.002, +0.077] | +4.17 |
| ETH | M5 | 5 | 6266 | 9 | 64.2 % | +0.030 [-0.001, +0.058] | -0.211 [-0.251, -0.173] | -0.452 [-0.512, -0.395] | -0.216 | +0.005 [-0.033, +0.040] | +0.32 |
| ETH | M5 | 3 | 10139 | 13 | 66.4 % | +0.044 [+0.021, +0.065] | -0.257 [-0.295, -0.222] | -0.558 [-0.622, -0.498] | -0.283 | +0.026 [-0.008, +0.059] | +1.98 |
| ETH | M5 | 8 **selected** | 3940 | 2 | 61.7 % | +0.062 [+0.029, +0.097] | -0.129 [-0.169, -0.089] | -0.320 [-0.375, -0.271] | -0.169 | +0.040 [+0.000, +0.080] | +2.22 |
| ETH | M15 | 5 | 2210 | 3 | 64.7 % | +0.040 [-0.011, +0.085] | -0.092 [-0.144, -0.039] | -0.222 [-0.276, -0.163] | -0.113 | +0.021 [-0.033, +0.071] | +0.83 |
| ETH | M15 | 3 | 3454 | 3 | 65.7 % | +0.019 [-0.025, +0.063] | -0.146 [-0.194, -0.100] | -0.309 [-0.364, -0.256] | -0.149 | +0.003 [-0.044, +0.051] | +0.15 |
| ETH | M15 | 8 **selected** | 1423 | 1 | 62.4 % | +0.057 [-0.001, +0.114] | -0.050 [-0.110, +0.009] | -0.156 [-0.217, -0.095] | -0.076 | +0.026 [-0.033, +0.087] | +0.89 |
| ETH | H1 | 5 **selected** | 544 | 0 | 65.8 % | +0.140 [+0.031, +0.251] | +0.073 [-0.043, +0.183] | +0.012 [-0.101, +0.124] | -0.037 | +0.110 [+0.001, +0.221] | +2.09 |
| ETH | H1 | 3 | 907 | 0 | 67.0 % | +0.087 [-0.002, +0.168] | +0.003 [-0.091, +0.094] | -0.076 [-0.169, +0.026] | -0.071 | +0.074 [-0.022, +0.175] | +1.71 |
| ETH | H1 | 8 | 328 | 0 | 63.1 % | +0.132 [-0.006, +0.268] | +0.074 [-0.061, +0.211] | +0.024 [-0.111, +0.160] | -0.040 | +0.112 [-0.028, +0.249] | +1.73 |
| ETH | H4 | 5 | 146 | 0 | 63.0 % | -0.001 [-0.193, +0.210] | -0.039 [-0.225, +0.173] | -0.068 [-0.260, +0.136] | +0.046 | -0.085 [-0.289, +0.115] | -0.86 |
| ETH | H4 | 3 **selected** | 222 | 0 | 70.3 % | +0.106 [-0.064, +0.277] | +0.062 [-0.096, +0.224] | +0.028 [-0.134, +0.186] | -0.022 | +0.083 [-0.085, +0.264] | +1.03 |
| ETH | H4 | 8 | 69 | 0 | 62.3 % | -0.023 [-0.254, +0.196] | -0.058 [-0.290, +0.169] | -0.079 [-0.298, +0.131] | +0.004 | -0.068 [-0.294, +0.158] | -0.58 |
| SOL | M1 | 5 | 29623 | 121 | 62.2 % | +0.052 [+0.035, +0.070] | -0.295 [-0.326, -0.265] | -0.643 [-0.694, -0.593] | -0.307 | +0.012 [-0.018, +0.041] | +1.61 |
| SOL | M1 | 3 | 47342 | 497 | 64.1 % | +0.050 [+0.034, +0.065] | -0.382 [-0.417, -0.346] | -0.814 [-0.881, -0.752] | -0.393 | +0.011 [-0.023, +0.042] | +1.68 |
| SOL | M1 | 8 **selected** | 18584 | 40 | 59.4 % | +0.055 [+0.037, +0.073] | -0.230 [-0.261, -0.200] | -0.515 [-0.562, -0.467] | -0.248 | +0.017 [-0.010, +0.046] | +2.12 |
| SOL | M5 | 5 | 6065 | 3 | 64.9 % | +0.076 [+0.044, +0.107] | -0.074 [-0.108, -0.041] | -0.224 [-0.264, -0.184] | -0.113 | +0.039 [+0.005, +0.074] | +2.54 |
| SOL | M5 | 3 | 9785 | 16 | 66.0 % | +0.056 [+0.028, +0.086] | -0.130 [-0.165, -0.095] | -0.316 [-0.358, -0.276] | -0.148 | +0.018 [-0.012, +0.050] | +1.36 |
| SOL | M5 | 8 **selected** | 3838 | 0 | 61.4 % | +0.083 [+0.048, +0.121] | -0.041 [-0.078, -0.003] | -0.165 [-0.208, -0.120] | -0.086 | +0.045 [+0.008, +0.080] | +2.54 |
| SOL | M15 | 5 | 2041 | 0 | 63.8 % | +0.077 [+0.025, +0.131] | -0.005 [-0.057, +0.046] | -0.087 [-0.141, -0.034] | -0.040 | +0.034 [-0.023, +0.088] | +1.24 |
| SOL | M15 | 3 | 3342 | 0 | 66.5 % | +0.066 [+0.019, +0.113] | -0.040 [-0.091, +0.011] | -0.146 [-0.199, -0.093] | -0.073 | +0.032 [-0.016, +0.081] | +1.46 |
| SOL | M15 | 8 **selected** | 1297 | 0 | 63.0 % | +0.119 [+0.065, +0.177] | +0.053 [-0.005, +0.109] | -0.014 [-0.074, +0.040] | -0.041 | +0.093 [+0.028, +0.147] | +2.93 |
| SOL | H1 | 5 | 513 | 0 | 66.7 % | +0.061 [-0.042, +0.175] | +0.021 [-0.086, +0.120] | -0.019 [-0.121, +0.088] | -0.012 | +0.034 [-0.074, +0.138] | +0.68 |
| SOL | H1 | 3 **selected** | 849 | 0 | 67.0 % | +0.058 [-0.031, +0.140] | +0.006 [-0.079, +0.087] | -0.043 [-0.128, +0.041] | -0.030 | +0.036 [-0.049, +0.125] | +0.84 |
| SOL | H1 | 8 | 312 | 0 | 61.9 % | +0.075 [-0.058, +0.206] | +0.042 [-0.086, +0.172] | +0.011 [-0.129, +0.144] | -0.007 | +0.046 [-0.081, +0.167] | +0.77 |
| SOL | H4 | 5 | 138 | 0 | 63.8 % | +0.150 [-0.073, +0.381] | +0.125 [-0.108, +0.365] | +0.106 [-0.126, +0.348] | +0.102 | +0.023 [-0.206, +0.257] | +0.22 |
| SOL | H4 | 3 | 209 | 0 | 65.1 % | +0.113 [-0.091, +0.323] | +0.084 [-0.103, +0.291] | +0.061 [-0.141, +0.267] | +0.076 | +0.007 [-0.178, +0.199] | +0.08 |
| SOL | H4 | 8 **selected** | 79 | 0 | 64.6 % | +0.266 [-0.016, +0.561] | +0.237 [-0.036, +0.557] | +0.223 [-0.067, +0.534] | +0.049 | +0.188 [-0.073, +0.462] | +1.41 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 3 | 30999 | 241 | 64.2 % | +0.075 [+0.059, +0.089] | -1.127 [-1.209, -1.050] | -2.328 [-2.488, -2.177] | -1.154 | +0.034 [-0.024, +0.092] | +2.44 |
| BTC | M5 | 8 | 2639 | 2 | 59.6 % | +0.019 [-0.019, +0.059] | -0.289 [-0.333, -0.244] | -0.597 [-0.655, -0.542] | -0.297 | +0.009 [-0.037, +0.054] | +0.41 |
| BTC | M15 | 3 | 2310 | 1 | 64.2 % | +0.006 [-0.050, +0.060] | -0.264 [-0.320, -0.210] | -0.532 [-0.593, -0.467] | -0.271 | +0.006 [-0.049, +0.063] | +0.24 |
| BTC | H1 | 8 | 223 | 0 | 57.4 % | +0.028 [-0.133, +0.193] | -0.059 [-0.229, +0.105] | -0.144 [-0.304, +0.020] | -0.043 | -0.023 [-0.196, +0.145] | -0.30 |
| BTC | H4 | 8 | 54 | 0 | 66.7 % | +0.065 [-0.235, +0.345] | +0.028 [-0.259, +0.307] | -0.003 [-0.305, +0.281] | -0.028 | +0.057 [-0.270, +0.356] | +0.38 |
| ETH | M1 | 3 | 31674 | 198 | 65.0 % | +0.069 [+0.054, +0.085] | -0.755 [-0.823, -0.696] | -1.579 [-1.714, -1.465] | -0.770 | +0.015 [-0.033, +0.061] | +1.69 |
| ETH | M5 | 8 | 2669 | 2 | 60.9 % | +0.089 [+0.045, +0.132] | -0.135 [-0.182, -0.083] | -0.358 [-0.417, -0.297] | -0.182 | +0.048 [-0.002, +0.097] | +2.19 |
| ETH | M15 | 8 | 915 | 1 | 58.7 % | +0.051 [-0.022, +0.126] | -0.073 [-0.151, +0.001] | -0.195 [-0.273, -0.113] | -0.097 | +0.021 [-0.061, +0.101] | +0.57 |
| ETH | H1 | 5 | 332 | 0 | 62.3 % | +0.037 [-0.081, +0.157] | -0.035 [-0.156, +0.086] | -0.105 [-0.223, +0.013] | -0.025 | -0.010 [-0.138, +0.103] | -0.18 |
| ETH | H4 | 3 | 161 | 0 | 63.4 % | -0.069 [-0.277, +0.142] | -0.120 [-0.331, +0.099] | -0.164 [-0.373, +0.060] | +0.016 | -0.136 [-0.320, +0.048] | -1.41 |
| SOL | M1 | 8 | 12403 | 15 | 60.4 % | +0.042 [+0.023, +0.062] | -0.309 [-0.340, -0.281] | -0.660 [-0.707, -0.616] | -0.331 | +0.022 [-0.002, +0.046] | +2.21 |
| SOL | M5 | 8 | 2591 | 0 | 61.1 % | +0.051 [+0.005, +0.096] | -0.104 [-0.152, -0.058] | -0.259 [-0.308, -0.212] | -0.142 | +0.038 [-0.011, +0.086] | +1.82 |
| SOL | M15 | 8 | 834 | 0 | 56.2 % | -0.005 [-0.069, +0.060] | -0.094 [-0.160, -0.025] | -0.181 [-0.251, -0.114] | -0.081 | -0.014 [-0.087, +0.058] | -0.40 |
| SOL | H1 | 3 | 541 | 0 | 64.3 % | +0.074 [-0.044, +0.198] | +0.010 [-0.112, +0.126] | -0.052 [-0.178, +0.067] | -0.026 | +0.036 [-0.088, +0.161] | +0.65 |
| SOL | H4 | 8 | 61 | 0 | 68.9 % | +0.152 [-0.119, +0.438] | +0.129 [-0.137, +0.383] | +0.111 [-0.158, +0.385] | +0.144 | -0.015 [-0.297, +0.260] | -0.11 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 104937 | 672 | 54839 | 488 | 23831 | 17846 | 7257 | 0 | 4 | 0.657 | 2.60 |
| BTC | M1 | VALIDATE | 65437 | 315 | 33878 | 241 | 15133 | 11365 | 4501 | 0 | 4 | 0.928 | 2.74 |
| BTC | M5 | TRAIN | 9247 | 476 | 4809 | 4 | 1434 | 1145 | 1377 | 0 | 2 | 0.189 | 3.96 |
| BTC | M5 | VALIDATE | 6034 | 329 | 3061 | 2 | 905 | 712 | 1022 | 0 | 3 | 0.262 | 4.10 |
| BTC | M15 | TRAIN | 7529 | 102 | 3836 | 11 | 1749 | 1331 | 498 | 0 | 2 | 0.165 | 2.32 |
| BTC | M15 | VALIDATE | 4839 | 70 | 2454 | 1 | 1133 | 822 | 355 | 0 | 4 | 0.223 | 2.35 |
| BTC | H1 | TRAIN | 753 | 39 | 377 | 0 | 136 | 103 | 96 | 0 | 2 | 0.056 | 3.72 |
| BTC | H1 | VALIDATE | 475 | 31 | 218 | 0 | 92 | 61 | 70 | 0 | 3 | 0.075 | 3.82 |
| BTC | H4 | TRAIN | 190 | 11 | 92 | 0 | 30 | 25 | 30 | 0 | 2 | 0.030 | 3.75 |
| BTC | H4 | VALIDATE | 124 | 3 | 66 | 0 | 18 | 21 | 15 | 0 | 1 | 0.033 | 3.99 |
| ETH | M1 | TRAIN | 101910 | 668 | 52627 | 447 | 23519 | 17516 | 7129 | 0 | 4 | 0.512 | 2.55 |
| ETH | M1 | VALIDATE | 66094 | 391 | 33826 | 198 | 15284 | 11733 | 4657 | 0 | 5 | 0.664 | 2.62 |
| ETH | M5 | TRAIN | 9037 | 452 | 4639 | 2 | 1371 | 1180 | 1389 | 0 | 4 | 0.151 | 3.91 |
| ETH | M5 | VALIDATE | 6061 | 284 | 3105 | 2 | 913 | 789 | 967 | 0 | 1 | 0.188 | 3.99 |
| ETH | M15 | TRAIN | 3106 | 155 | 1526 | 1 | 510 | 407 | 506 | 0 | 1 | 0.085 | 3.87 |
| ETH | M15 | VALIDATE | 1974 | 94 | 961 | 1 | 324 | 264 | 327 | 0 | 3 | 0.105 | 3.95 |
| ETH | H1 | TRAIN | 1199 | 23 | 629 | 0 | 232 | 208 | 104 | 0 | 3 | 0.054 | 2.94 |
| ETH | H1 | VALIDATE | 749 | 13 | 402 | 0 | 140 | 114 | 78 | 0 | 2 | 0.062 | 3.14 |
| ETH | H4 | TRAIN | 474 | 3 | 244 | 0 | 102 | 93 | 27 | 0 | 5 | 0.035 | 2.30 |
| ETH | H4 | VALIDATE | 309 | 3 | 140 | 0 | 90 | 53 | 18 | 0 | 5 | 0.046 | 2.26 |
| SOL | M1 | TRAIN | 41004 | 1582 | 20794 | 40 | 6421 | 4970 | 7193 | 1 | 3 | 0.236 | 4.02 |
| SOL | M1 | VALIDATE | 27262 | 906 | 13936 | 15 | 4247 | 3280 | 4876 | 0 | 2 | 0.312 | 4.11 |
| SOL | M5 | TRAIN | 8448 | 372 | 4234 | 0 | 1290 | 1099 | 1449 | 1 | 3 | 0.105 | 3.86 |
| SOL | M5 | VALIDATE | 5607 | 220 | 2795 | 0 | 887 | 706 | 998 | 0 | 1 | 0.139 | 3.86 |
| SOL | M15 | TRAIN | 2873 | 123 | 1448 | 0 | 432 | 398 | 467 | 4 | 1 | 0.058 | 3.83 |
| SOL | M15 | VALIDATE | 1797 | 62 | 901 | 0 | 314 | 214 | 306 | 0 | 0 | 0.080 | 3.79 |
| SOL | H1 | TRAIN | 1728 | 16 | 854 | 0 | 402 | 321 | 126 | 4 | 5 | 0.044 | 2.40 |
| SOL | H1 | VALIDATE | 1078 | 4 | 530 | 0 | 262 | 201 | 78 | 0 | 3 | 0.058 | 2.41 |
| SOL | H4 | TRAIN | 184 | 5 | 97 | 0 | 23 | 22 | 34 | 1 | 2 | 0.020 | 3.77 |
| SOL | H4 | VALIDATE | 129 | 7 | 59 | 0 | 19 | 18 | 24 | 0 | 2 | 0.021 | 3.91 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 48934 | 488 | 74 | +0.047 | +0.046 | +0.037 | -0.895 | -0.897 | -0.935 |
| BTC | M1 | VALIDATE | 30999 | 241 | 25 | +0.075 | +0.074 | +0.066 | -1.127 | -1.128 | -1.160 |
| BTC | M5 | TRAIN | 3956 | 4 | 0 | +0.017 | +0.017 | +0.016 | -0.234 | -0.234 | -0.235 |
| BTC | M5 | VALIDATE | 2639 | 2 | 0 | +0.019 | +0.019 | +0.018 | -0.289 | -0.289 | -0.290 |
| BTC | M15 | TRAIN | 3578 | 11 | 1 | +0.032 | +0.031 | +0.029 | -0.185 | -0.185 | -0.189 |
| BTC | M15 | VALIDATE | 2310 | 1 | 0 | +0.006 | +0.006 | +0.005 | -0.264 | -0.264 | -0.264 |
| BTC | H1 | TRAIN | 335 | 0 | 0 | +0.040 | +0.040 | +0.040 | -0.026 | -0.026 | -0.026 |
| BTC | H1 | VALIDATE | 223 | 0 | 0 | +0.028 | +0.028 | +0.028 | -0.059 | -0.059 | -0.059 |
| BTC | H4 | TRAIN | 85 | 0 | 0 | +0.075 | +0.075 | +0.075 | +0.039 | +0.039 | +0.039 |
| BTC | H4 | VALIDATE | 54 | 0 | 0 | +0.065 | +0.065 | +0.065 | +0.028 | +0.028 | +0.028 |
| ETH | M1 | TRAIN | 48164 | 447 | 48 | +0.045 | +0.044 | +0.035 | -0.676 | -0.678 | -0.701 |
| ETH | M1 | VALIDATE | 31674 | 198 | 24 | +0.069 | +0.069 | +0.063 | -0.755 | -0.756 | -0.769 |
| ETH | M5 | TRAIN | 3940 | 2 | 1 | +0.062 | +0.062 | +0.062 | -0.129 | -0.130 | -0.130 |
| ETH | M5 | VALIDATE | 2669 | 2 | 1 | +0.089 | +0.088 | +0.088 | -0.135 | -0.135 | -0.136 |
| ETH | M15 | TRAIN | 1423 | 1 | 0 | +0.057 | +0.057 | +0.056 | -0.050 | -0.050 | -0.051 |
| ETH | M15 | VALIDATE | 915 | 1 | 0 | +0.051 | +0.051 | +0.050 | -0.073 | -0.073 | -0.074 |
| ETH | H1 | TRAIN | 544 | 0 | 0 | +0.140 | +0.140 | +0.140 | +0.073 | +0.073 | +0.073 |
| ETH | H1 | VALIDATE | 332 | 0 | 0 | +0.037 | +0.037 | +0.037 | -0.035 | -0.035 | -0.035 |
| ETH | H4 | TRAIN | 222 | 0 | 0 | +0.106 | +0.106 | +0.106 | +0.062 | +0.062 | +0.062 |
| ETH | H4 | VALIDATE | 161 | 0 | 0 | -0.069 | -0.069 | -0.069 | -0.120 | -0.120 | -0.120 |
| SOL | M1 | TRAIN | 18584 | 40 | 6 | +0.055 | +0.054 | +0.052 | -0.230 | -0.231 | -0.233 |
| SOL | M1 | VALIDATE | 12403 | 15 | 1 | +0.042 | +0.042 | +0.041 | -0.309 | -0.309 | -0.311 |
| SOL | M5 | TRAIN | 3838 | 0 | 0 | +0.083 | +0.083 | +0.083 | -0.041 | -0.041 | -0.041 |
| SOL | M5 | VALIDATE | 2591 | 0 | 0 | +0.051 | +0.051 | +0.051 | -0.104 | -0.104 | -0.104 |
| SOL | M15 | TRAIN | 1297 | 0 | 0 | +0.119 | +0.119 | +0.119 | +0.053 | +0.053 | +0.053 |
| SOL | M15 | VALIDATE | 834 | 0 | 0 | -0.005 | -0.005 | -0.005 | -0.094 | -0.094 | -0.094 |
| SOL | H1 | TRAIN | 849 | 0 | 0 | +0.058 | +0.058 | +0.058 | +0.006 | +0.006 | +0.006 |
| SOL | H1 | VALIDATE | 541 | 0 | 0 | +0.074 | +0.074 | +0.074 | +0.010 | +0.010 | +0.010 |
| SOL | H4 | TRAIN | 79 | 0 | 0 | +0.266 | +0.266 | +0.266 | +0.237 | +0.237 | +0.237 |
| SOL | H4 | VALIDATE | 61 | 0 | 0 | +0.152 | +0.152 | +0.152 | +0.129 | +0.129 | +0.129 |

### 5.3f Funding (selected variant): the holding cost inside net R

| asset | tf | segment | mean funding in R (+ = paid) | settlements per trade | trades that met a settlement |
|---|---|---|---|---|---|
| BTC | M1 | TRAIN | -0.0001 | 0.04 | 4.4 % |
| BTC | M1 | VALIDATE | -0.0001 | 0.05 | 4.8 % |
| BTC | M5 | TRAIN | -0.0001 | 0.26 | 26.3 % |
| BTC | M5 | VALIDATE | +0.0007 | 0.27 | 26.7 % |
| BTC | M15 | TRAIN | +0.0003 | 0.57 | 47.0 % |
| BTC | M15 | VALIDATE | +0.0008 | 0.58 | 47.7 % |
| BTC | H1 | TRAIN | +0.0035 | 2.76 | 82.4 % |
| BTC | H1 | VALIDATE | +0.0025 | 2.85 | 86.5 % |
| BTC | H4 | TRAIN | +0.0094 | 13.18 | 97.6 % |
| BTC | H4 | VALIDATE | +0.0059 | 11.98 | 100.0 % |
| ETH | M1 | TRAIN | -0.0001 | 0.04 | 4.5 % |
| ETH | M1 | VALIDATE | -0.0001 | 0.05 | 4.7 % |
| ETH | M5 | TRAIN | +0.0003 | 0.26 | 26.5 % |
| ETH | M5 | VALIDATE | +0.0003 | 0.27 | 27.2 % |
| ETH | M15 | TRAIN | +0.0024 | 0.80 | 63.2 % |
| ETH | M15 | VALIDATE | +0.0019 | 0.83 | 64.5 % |
| ETH | H1 | TRAIN | +0.0052 | 2.61 | 81.4 % |
| ETH | H1 | VALIDATE | +0.0019 | 2.73 | 87.0 % |
| ETH | H4 | TRAIN | +0.0100 | 8.39 | 92.8 % |
| ETH | H4 | VALIDATE | +0.0086 | 8.35 | 94.4 % |
| SOL | M1 | TRAIN | -0.0003 | 0.06 | 6.2 % |
| SOL | M1 | VALIDATE | -0.0000 | 0.06 | 5.9 % |
| SOL | M5 | TRAIN | +0.0000 | 0.30 | 29.3 % |
| SOL | M5 | VALIDATE | +0.0004 | 0.29 | 28.9 % |
| SOL | M15 | TRAIN | +0.0001 | 0.88 | 67.9 % |
| SOL | M15 | VALIDATE | +0.0008 | 0.88 | 68.5 % |
| SOL | H1 | TRAIN | +0.0025 | 2.51 | 80.2 % |
| SOL | H1 | VALIDATE | +0.0015 | 2.41 | 81.3 % |
| SOL | H4 | TRAIN | +0.0148 | 13.99 | 98.7 % |
| SOL | H4 | VALIDATE | +0.0060 | 13.28 | 98.4 % |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | +0.047 | +0.044 | +0.003 [-0.010, +0.016] | +0.942 | +1.024 |
| BTC | M1 | VALIDATE | +0.075 | +0.109 | -0.034 [-0.066, -0.006] | +1.201 | +1.264 |
| BTC | M5 | TRAIN | +0.017 | -0.010 | +0.026 [-0.012, +0.065] | +0.251 | +0.240 |
| BTC | M5 | VALIDATE | +0.019 | +0.001 | +0.019 [-0.022, +0.061] | +0.308 | +0.297 |
| BTC | M15 | TRAIN | +0.032 | -0.004 | +0.035 [-0.009, +0.081] | +0.217 | +0.212 |
| BTC | M15 | VALIDATE | +0.006 | -0.006 | +0.010 [-0.041, +0.063] | +0.269 | +0.266 |
| BTC | H1 | TRAIN | +0.040 | +0.010 | +0.031 [-0.101, +0.166] | +0.067 | +0.064 |
| BTC | H1 | VALIDATE | +0.028 | +0.038 | -0.016 [-0.190, +0.160] | +0.087 | +0.080 |
| BTC | H4 | TRAIN | +0.075 | +0.034 | +0.041 [-0.169, +0.242] | +0.036 | +0.041 |
| BTC | H4 | VALIDATE | +0.065 | +0.013 | +0.052 [-0.250, +0.344] | +0.037 | +0.041 |
| ETH | M1 | TRAIN | +0.045 | +0.038 | +0.006 [-0.008, +0.020] | +0.721 | +0.753 |
| ETH | M1 | VALIDATE | +0.069 | +0.066 | +0.003 [-0.014, +0.020] | +0.824 | +0.836 |
| ETH | M5 | TRAIN | +0.062 | +0.014 | +0.048 [+0.012, +0.081] | +0.191 | +0.184 |
| ETH | M5 | VALIDATE | +0.089 | +0.028 | +0.061 [+0.017, +0.107] | +0.223 | +0.211 |
| ETH | M15 | TRAIN | +0.057 | +0.023 | +0.034 [-0.024, +0.092] | +0.107 | +0.100 |
| ETH | M15 | VALIDATE | +0.051 | +0.018 | +0.030 [-0.044, +0.112] | +0.124 | +0.115 |
| ETH | H1 | TRAIN | +0.140 | +0.026 | +0.114 [+0.004, +0.220] | +0.067 | +0.063 |
| ETH | H1 | VALIDATE | +0.037 | +0.042 | -0.006 [-0.128, +0.117] | +0.072 | +0.067 |
| ETH | H4 | TRAIN | +0.106 | +0.020 | +0.085 [-0.096, +0.261] | +0.044 | +0.042 |
| ETH | H4 | VALIDATE | -0.069 | +0.066 | -0.134 [-0.327, +0.058] | +0.052 | +0.050 |
| SOL | M1 | TRAIN | +0.055 | +0.030 | +0.025 [+0.007, +0.044] | +0.285 | +0.278 |
| SOL | M1 | VALIDATE | +0.042 | +0.013 | +0.028 [+0.008, +0.049] | +0.351 | +0.345 |
| SOL | M5 | TRAIN | +0.083 | +0.030 | +0.053 [+0.019, +0.088] | +0.124 | +0.116 |
| SOL | M5 | VALIDATE | +0.051 | +0.004 | +0.046 [-0.002, +0.093] | +0.155 | +0.147 |
| SOL | M15 | TRAIN | +0.119 | +0.022 | +0.096 [+0.036, +0.152] | +0.067 | +0.063 |
| SOL | M15 | VALIDATE | -0.005 | +0.002 | -0.009 [-0.077, +0.065] | +0.088 | +0.083 |
| SOL | H1 | TRAIN | +0.058 | +0.020 | +0.038 [-0.051, +0.120] | +0.052 | +0.049 |
| SOL | H1 | VALIDATE | +0.074 | +0.037 | +0.037 [-0.083, +0.162] | +0.064 | +0.063 |
| SOL | H4 | TRAIN | +0.266 | +0.070 | +0.196 [-0.067, +0.481] | +0.029 | +0.021 |
| SOL | H4 | VALIDATE | +0.152 | +0.166 | -0.014 [-0.287, +0.248] | +0.024 | +0.022 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ |
|---|---|---|---|---|---|
| BTC | M1 | 30000 | 5000 | 2852 | 0 |
| BTC | M5 | 30000 | 5000 | 1231 | 0 |
| BTC | M15 | 30000 | 5000 | 2841 | 0 |
| BTC | H1 | 13140 | 5000 | 502 | 0 |
| BTC | H4 | 3285 | 3285 | 127 | 0 |
| ETH | M1 | 30000 | 5000 | 2776 | 0 |
| ETH | M5 | 30000 | 5000 | 1243 | 0 |
| ETH | M15 | 30000 | 5000 | 1172 | 0 |
| ETH | H1 | 13140 | 5000 | 836 | 0 |
| ETH | H4 | 3285 | 3285 | 311 | 0 |
| SOL | M1 | 30000 | 5000 | 1117 | 0 |
| SOL | M5 | 30000 | 5000 | 1107 | 0 |
| SOL | M15 | 25426 | 5000 | 954 | 0 |
| SOL | H1 | 6356 | 5000 | 597 | 0 |
| SOL | H4 | 1589 | 1589 | 70 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | M1 | DOWN/HIGH/WEEKDAY | 1427 | +0.042 | -0.675 | [-0.772, -0.573] | +0.001 | n >= 100 |
| BTC | M1 | DOWN/HIGH/WEEKEND | 786 | +0.148 | -1.123 | [-1.462, -0.828] | +0.207 | n >= 100 |
| BTC | M1 | DOWN/LOW/WEEKDAY | 552 | +0.158 | -1.187 | [-1.591, -0.561] | +0.122 | n >= 100 |
| BTC | M1 | DOWN/LOW/WEEKEND | 191 | +0.069 | -2.749 | [-3.464, -1.096] | +0.324 | n >= 100 |
| BTC | M1 | FLAT/HIGH/WEEKDAY | 6625 | +0.071 | -0.740 | [-0.808, -0.674] | +0.046 | n >= 100 |
| BTC | M1 | FLAT/HIGH/WEEKEND | 2405 | +0.071 | -1.299 | [-1.446, -1.157] | +0.051 | n >= 100 |
| BTC | M1 | FLAT/LOW/WEEKDAY | 5915 | +0.077 | -1.164 | [-1.255, -1.074] | +0.030 | n >= 100 |
| BTC | M1 | FLAT/LOW/WEEKEND | 2611 | +0.067 | -2.398 | [-2.801, -2.051] | +0.235 | n >= 100 |
| BTC | M1 | UP/HIGH/WEEKDAY | 3425 | +0.050 | -0.749 | [-0.843, -0.639] | -0.265 | n >= 100 |
| BTC | M1 | UP/HIGH/WEEKEND | 1525 | +0.178 | -1.207 | [-1.444, -0.985] | +0.184 | n >= 100 |
| BTC | M1 | UP/LOW/WEEKDAY | 4102 | +0.046 | -0.961 | [-1.065, -0.857] | +0.015 | n >= 100 |
| BTC | M1 | UP/LOW/WEEKEND | 1435 | +0.092 | -1.656 | [-1.879, -1.465] | +0.069 | n >= 100 |
| BTC | M5 | DOWN/HIGH/WEEKDAY | 128 | +0.061 | -0.132 | [-0.275, +0.030] | -0.004 | n >= 100 |
| BTC | M5 | DOWN/HIGH/WEEKEND | 74 | -0.075 | -0.430 | [-0.589, -0.267] | -0.192 | THIN (under 100) |
| BTC | M5 | DOWN/LOW/WEEKDAY | 54 | +0.079 | -0.238 | [-0.588, +0.090] | +0.107 | THIN (under 100) |
| BTC | M5 | DOWN/LOW/WEEKEND | 21 | -0.054 | -0.635 | [-0.819, -0.486] | +0.122 | THIN (under 100) |
| BTC | M5 | FLAT/HIGH/WEEKDAY | 553 | -0.017 | -0.240 | [-0.328, -0.158] | -0.038 | n >= 100 |
| BTC | M5 | FLAT/HIGH/WEEKEND | 211 | -0.003 | -0.368 | [-0.528, -0.196] | +0.011 | n >= 100 |
| BTC | M5 | FLAT/LOW/WEEKDAY | 474 | +0.063 | -0.248 | [-0.345, -0.143] | +0.027 | n >= 100 |
| BTC | M5 | FLAT/LOW/WEEKEND | 224 | +0.008 | -0.556 | [-0.718, -0.393] | +0.048 | n >= 100 |
| BTC | M5 | UP/HIGH/WEEKDAY | 277 | -0.014 | -0.226 | [-0.352, -0.115] | -0.007 | n >= 100 |
| BTC | M5 | UP/HIGH/WEEKEND | 151 | +0.203 | -0.166 | [-0.338, -0.019] | +0.163 | n >= 100 |
| BTC | M5 | UP/LOW/WEEKDAY | 364 | +0.009 | -0.251 | [-0.371, -0.111] | +0.022 | n >= 100 |
| BTC | M5 | UP/LOW/WEEKEND | 108 | -0.066 | -0.533 | [-0.811, -0.272] | -0.057 | n >= 100 |
| BTC | M15 | DOWN/HIGH/WEEKDAY | 112 | +0.259 | +0.095 | [-0.020, +0.194] | +0.242 | n >= 100 |
| BTC | M15 | DOWN/HIGH/WEEKEND | 59 | -0.245 | -0.568 | [-0.816, -0.386] | -0.265 | THIN (under 100) |
| BTC | M15 | DOWN/LOW/WEEKDAY | 42 | +0.270 | -0.006 | [-0.519, +0.230] | +0.082 | THIN (under 100) |
| BTC | M15 | DOWN/LOW/WEEKEND | 17 | +0.326 | -0.164 | — | +0.369 | CANNOT SEPARATE |
| BTC | M15 | FLAT/HIGH/WEEKDAY | 492 | -0.121 | -0.318 | [-0.429, -0.208] | -0.105 | n >= 100 |
| BTC | M15 | FLAT/HIGH/WEEKEND | 185 | +0.047 | -0.265 | [-0.507, -0.008] | +0.132 | n >= 100 |
| BTC | M15 | FLAT/LOW/WEEKDAY | 421 | +0.078 | -0.188 | [-0.332, -0.036] | +0.024 | n >= 100 |
| BTC | M15 | FLAT/LOW/WEEKEND | 195 | -0.020 | -0.524 | [-0.708, -0.328] | +0.045 | n >= 100 |
| BTC | M15 | UP/HIGH/WEEKDAY | 243 | -0.054 | -0.238 | [-0.391, -0.087] | -0.060 | n >= 100 |
| BTC | M15 | UP/HIGH/WEEKEND | 132 | +0.046 | -0.292 | [-0.518, -0.042] | +0.015 | n >= 100 |
| BTC | M15 | UP/LOW/WEEKDAY | 306 | +0.054 | -0.170 | [-0.293, -0.037] | +0.065 | n >= 100 |
| BTC | M15 | UP/LOW/WEEKEND | 106 | -0.056 | -0.456 | [-0.756, -0.123] | -0.048 | n >= 100 |
| BTC | H1 | DOWN/HIGH/WEEKDAY | 7 | -0.625 | -0.673 | — | -0.345 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKEND | 5 | -0.019 | -0.113 | — | -0.547 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKDAY | 3 | -0.246 | -0.313 | — | -0.169 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKEND | 2 | -1.000 | -1.173 | — | -0.600 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 51 | -0.025 | -0.085 | [-0.354, +0.170] | +0.031 | THIN (under 100) |
| BTC | H1 | FLAT/HIGH/WEEKEND | 29 | +0.211 | +0.124 | [-0.362, +0.659] | +0.346 | THIN (under 100) |
| BTC | H1 | FLAT/LOW/WEEKDAY | 31 | +0.214 | +0.138 | [-0.285, +0.556] | +0.028 | THIN (under 100) |
| BTC | H1 | FLAT/LOW/WEEKEND | 27 | +0.433 | +0.280 | [-0.274, +0.824] | +0.003 | THIN (under 100) |
| BTC | H1 | UP/HIGH/WEEKDAY | 18 | -0.468 | -0.539 | — | -0.324 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKEND | 15 | +0.103 | +0.022 | — | +0.196 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKDAY | 20 | -0.236 | -0.307 | [-0.777, +0.243] | -0.425 | THIN (under 100) |
| BTC | H1 | UP/LOW/WEEKEND | 15 | +0.121 | -0.013 | — | +0.041 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKDAY | 2 | +0.375 | +0.355 | — | +0.226 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKEND | 3 | +0.523 | +0.490 | — | +0.104 | CANNOT SEPARATE |
| BTC | H4 | DOWN/LOW/WEEKDAY | 1 | -1.000 | -1.073 | — | -0.481 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKDAY | 10 | +0.302 | +0.273 | — | +0.335 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKEND | 3 | +0.043 | +0.031 | — | +0.243 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKDAY | 5 | +0.651 | +0.619 | — | +0.623 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKEND | 5 | -0.104 | -0.153 | — | -0.279 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKDAY | 6 | -0.596 | -0.627 | — | -0.409 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKEND | 6 | -0.199 | -0.267 | — | +0.205 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKDAY | 11 | +0.246 | +0.209 | — | +0.103 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKEND | 2 | -0.801 | -0.832 | — | -1.468 | CANNOT SEPARATE |
| ETH | M1 | DOWN/HIGH/WEEKDAY | 5106 | +0.038 | -0.549 | [-0.613, -0.487] | +0.018 | n >= 100 |
| ETH | M1 | DOWN/HIGH/WEEKEND | 2004 | +0.076 | -0.777 | [-0.913, -0.640] | +0.029 | n >= 100 |
| ETH | M1 | DOWN/LOW/WEEKDAY | 580 | +0.185 | -1.261 | [-1.697, -0.729] | +0.125 | n >= 100 |
| ETH | M1 | DOWN/LOW/WEEKEND | 176 | +0.069 | -2.754 | [-2.954, -2.549] | +0.156 | n >= 100 |
| ETH | M1 | FLAT/HIGH/WEEKDAY | 5186 | +0.087 | -0.610 | [-0.666, -0.553] | +0.033 | n >= 100 |
| ETH | M1 | FLAT/HIGH/WEEKEND | 1970 | +0.054 | -1.001 | [-1.161, -0.846] | -0.002 | n >= 100 |
| ETH | M1 | FLAT/LOW/WEEKDAY | 3600 | +0.087 | -0.910 | [-1.052, -0.771] | -0.063 | n >= 100 |
| ETH | M1 | FLAT/LOW/WEEKEND | 1391 | +0.070 | -1.581 | [-1.957, -1.254] | +0.015 | n >= 100 |
| ETH | M1 | UP/HIGH/WEEKDAY | 5191 | +0.056 | -0.598 | [-0.680, -0.526] | +0.018 | n >= 100 |
| ETH | M1 | UP/HIGH/WEEKEND | 2324 | +0.081 | -0.888 | [-1.039, -0.753] | +0.050 | n >= 100 |
| ETH | M1 | UP/LOW/WEEKDAY | 2974 | +0.047 | -0.568 | [-0.643, -0.485] | -0.007 | n >= 100 |
| ETH | M1 | UP/LOW/WEEKEND | 1172 | +0.122 | -0.726 | [-0.908, -0.574] | +0.071 | n >= 100 |
| ETH | M5 | DOWN/HIGH/WEEKDAY | 431 | +0.036 | -0.124 | [-0.220, -0.028] | -0.002 | n >= 100 |
| ETH | M5 | DOWN/HIGH/WEEKEND | 175 | +0.080 | -0.146 | [-0.359, +0.066] | -0.017 | n >= 100 |
| ETH | M5 | DOWN/LOW/WEEKDAY | 55 | +0.196 | -0.152 | [-0.463, +0.031] | +0.132 | THIN (under 100) |
| ETH | M5 | DOWN/LOW/WEEKEND | 12 | -0.206 | -0.901 | — | +0.087 | CANNOT SEPARATE |
| ETH | M5 | FLAT/HIGH/WEEKDAY | 394 | +0.044 | -0.144 | [-0.267, -0.027] | -0.009 | n >= 100 |
| ETH | M5 | FLAT/HIGH/WEEKEND | 167 | +0.150 | -0.137 | [-0.350, +0.063] | +0.109 | n >= 100 |
| ETH | M5 | FLAT/LOW/WEEKDAY | 270 | +0.126 | -0.144 | [-0.240, -0.036] | +0.067 | n >= 100 |
| ETH | M5 | FLAT/LOW/WEEKEND | 146 | -0.028 | -0.451 | [-0.627, -0.282] | -0.030 | n >= 100 |
| ETH | M5 | UP/HIGH/WEEKDAY | 444 | +0.139 | -0.043 | [-0.124, +0.033] | +0.091 | n >= 100 |
| ETH | M5 | UP/HIGH/WEEKEND | 207 | +0.106 | -0.157 | [-0.315, -0.003] | +0.089 | n >= 100 |
| ETH | M5 | UP/LOW/WEEKDAY | 242 | +0.200 | +0.044 | [-0.140, +0.240] | +0.156 | n >= 100 |
| ETH | M5 | UP/LOW/WEEKEND | 126 | -0.044 | -0.285 | [-0.489, -0.078] | -0.016 | n >= 100 |
| ETH | M15 | DOWN/HIGH/WEEKDAY | 145 | -0.013 | -0.101 | [-0.301, +0.121] | -0.006 | n >= 100 |
| ETH | M15 | DOWN/HIGH/WEEKEND | 71 | +0.069 | -0.071 | [-0.365, +0.246] | +0.028 | THIN (under 100) |
| ETH | M15 | DOWN/LOW/WEEKDAY | 18 | +0.274 | +0.087 | — | +0.145 | CANNOT SEPARATE |
| ETH | M15 | DOWN/LOW/WEEKEND | 6 | -0.661 | -0.930 | — | -0.589 | CANNOT SEPARATE |
| ETH | M15 | FLAT/HIGH/WEEKDAY | 139 | +0.145 | +0.045 | [-0.120, +0.207] | +0.099 | n >= 100 |
| ETH | M15 | FLAT/HIGH/WEEKEND | 61 | -0.026 | -0.185 | [-0.536, +0.151] | -0.004 | THIN (under 100) |
| ETH | M15 | FLAT/LOW/WEEKDAY | 104 | +0.199 | +0.058 | [-0.174, +0.272] | +0.071 | n >= 100 |
| ETH | M15 | FLAT/LOW/WEEKEND | 47 | -0.283 | -0.530 | [-0.805, -0.246] | -0.228 | THIN (under 100) |
| ETH | M15 | UP/HIGH/WEEKDAY | 135 | -0.019 | -0.116 | [-0.254, +0.039] | -0.018 | n >= 100 |
| ETH | M15 | UP/HIGH/WEEKEND | 69 | +0.035 | -0.114 | [-0.399, +0.234] | +0.025 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKDAY | 79 | +0.196 | +0.105 | [-0.132, +0.375] | +0.075 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKEND | 41 | +0.047 | -0.092 | [-0.467, +0.196] | +0.090 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 52 | +0.021 | -0.028 | [-0.286, +0.227] | +0.115 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKEND | 28 | -0.403 | -0.477 | [-0.781, -0.138] | -0.253 | THIN (under 100) |
| ETH | H1 | DOWN/LOW/WEEKDAY | 7 | +0.036 | -0.076 | — | +0.142 | CANNOT SEPARATE |
| ETH | H1 | DOWN/LOW/WEEKEND | 2 | +0.561 | +0.391 | — | -0.484 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 37 | -0.108 | -0.170 | [-0.546, +0.187] | -0.089 | THIN (under 100) |
| ETH | H1 | FLAT/HIGH/WEEKEND | 21 | -0.031 | -0.137 | [-0.655, +0.490] | -0.109 | THIN (under 100) |
| ETH | H1 | FLAT/LOW/WEEKDAY | 37 | +0.357 | +0.285 | [-0.089, +0.653] | +0.097 | THIN (under 100) |
| ETH | H1 | FLAT/LOW/WEEKEND | 17 | +0.729 | +0.584 | — | +0.318 | CANNOT SEPARATE |
| ETH | H1 | UP/HIGH/WEEKDAY | 55 | -0.139 | -0.198 | [-0.411, +0.040] | -0.134 | THIN (under 100) |
| ETH | H1 | UP/HIGH/WEEKEND | 33 | +0.119 | +0.036 | [-0.425, +0.524] | +0.051 | THIN (under 100) |
| ETH | H1 | UP/LOW/WEEKDAY | 28 | +0.073 | +0.024 | [-0.307, +0.449] | -0.116 | THIN (under 100) |
| ETH | H1 | UP/LOW/WEEKEND | 15 | +0.114 | +0.051 | — | +0.210 | CANNOT SEPARATE |
| ETH | H4 | DOWN/HIGH/WEEKDAY | 28 | -0.117 | -0.150 | [-0.503, +0.214] | -0.099 | THIN (under 100) |
| ETH | H4 | DOWN/HIGH/WEEKEND | 15 | -0.448 | -0.491 | — | -0.193 | CANNOT SEPARATE |
| ETH | H4 | DOWN/LOW/WEEKDAY | 2 | -1.000 | -1.073 | — | -0.462 | CANNOT SEPARATE |
| ETH | H4 | DOWN/LOW/WEEKEND | 2 | +0.650 | +0.530 | — | +0.780 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKDAY | 18 | +0.158 | +0.111 | — | +0.173 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKEND | 12 | -0.178 | -0.244 | — | -0.190 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKDAY | 17 | -0.071 | -0.123 | — | -0.372 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKEND | 12 | +0.724 | +0.640 | — | +0.316 | CANNOT SEPARATE |
| ETH | H4 | UP/HIGH/WEEKDAY | 22 | -0.664 | -0.710 | [-0.984, -0.366] | -0.514 | THIN (under 100) |
| ETH | H4 | UP/HIGH/WEEKEND | 18 | -0.103 | -0.152 | — | -0.228 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKDAY | 9 | -0.313 | -0.365 | — | -0.716 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKEND | 6 | +1.790 | +1.705 | — | +1.106 | CANNOT SEPARATE |
| SOL | M1 | DOWN/HIGH/WEEKDAY | 1545 | +0.053 | -0.226 | [-0.298, -0.164] | +0.047 | n >= 100 |
| SOL | M1 | DOWN/HIGH/WEEKEND | 621 | +0.001 | -0.390 | [-0.475, -0.308] | -0.036 | n >= 100 |
| SOL | M1 | DOWN/LOW/WEEKDAY | 762 | +0.057 | -0.324 | [-0.401, -0.248] | +0.026 | n >= 100 |
| SOL | M1 | DOWN/LOW/WEEKEND | 340 | +0.057 | -0.510 | [-0.651, -0.342] | -0.000 | n >= 100 |
| SOL | M1 | FLAT/HIGH/WEEKDAY | 800 | -0.036 | -0.328 | [-0.383, -0.265] | -0.032 | n >= 100 |
| SOL | M1 | FLAT/HIGH/WEEKEND | 340 | +0.064 | -0.322 | [-0.443, -0.194] | +0.025 | n >= 100 |
| SOL | M1 | FLAT/LOW/WEEKDAY | 1334 | -0.021 | -0.436 | [-0.505, -0.362] | -0.047 | n >= 100 |
| SOL | M1 | FLAT/LOW/WEEKEND | 674 | +0.009 | -0.513 | [-0.593, -0.433] | -0.009 | n >= 100 |
| SOL | M1 | UP/HIGH/WEEKDAY | 1517 | +0.084 | -0.151 | [-0.212, -0.099] | +0.067 | n >= 100 |
| SOL | M1 | UP/HIGH/WEEKEND | 647 | +0.112 | -0.198 | [-0.306, -0.091] | +0.078 | n >= 100 |
| SOL | M1 | UP/LOW/WEEKDAY | 2846 | +0.068 | -0.264 | [-0.316, -0.214] | +0.046 | n >= 100 |
| SOL | M1 | UP/LOW/WEEKEND | 977 | +0.010 | -0.424 | [-0.509, -0.339] | +0.001 | n >= 100 |
| SOL | M5 | DOWN/HIGH/WEEKDAY | 332 | -0.014 | -0.145 | [-0.267, -0.020] | -0.006 | n >= 100 |
| SOL | M5 | DOWN/HIGH/WEEKEND | 121 | +0.216 | +0.045 | [-0.194, +0.275] | +0.158 | n >= 100 |
| SOL | M5 | DOWN/LOW/WEEKDAY | 160 | +0.044 | -0.125 | [-0.314, +0.043] | +0.061 | n >= 100 |
| SOL | M5 | DOWN/LOW/WEEKEND | 80 | +0.231 | -0.009 | [-0.170, +0.173] | +0.140 | THIN (under 100) |
| SOL | M5 | FLAT/HIGH/WEEKDAY | 150 | -0.114 | -0.253 | [-0.387, -0.121] | -0.089 | n >= 100 |
| SOL | M5 | FLAT/HIGH/WEEKEND | 81 | +0.184 | +0.020 | [-0.175, +0.262] | +0.064 | THIN (under 100) |
| SOL | M5 | FLAT/LOW/WEEKDAY | 280 | +0.176 | +0.003 | [-0.145, +0.151] | +0.168 | n >= 100 |
| SOL | M5 | FLAT/LOW/WEEKEND | 140 | +0.253 | +0.031 | [-0.168, +0.219] | +0.241 | n >= 100 |
| SOL | M5 | UP/HIGH/WEEKDAY | 313 | +0.005 | -0.098 | [-0.253, +0.059] | -0.018 | n >= 100 |
| SOL | M5 | UP/HIGH/WEEKEND | 142 | +0.050 | -0.090 | [-0.254, +0.082] | +0.006 | n >= 100 |
| SOL | M5 | UP/LOW/WEEKDAY | 581 | +0.048 | -0.096 | [-0.187, -0.011] | +0.036 | n >= 100 |
| SOL | M5 | UP/LOW/WEEKEND | 211 | -0.163 | -0.361 | [-0.490, -0.227] | -0.132 | n >= 100 |
| SOL | M15 | DOWN/HIGH/WEEKDAY | 90 | -0.251 | -0.322 | [-0.549, -0.096] | -0.222 | THIN (under 100) |
| SOL | M15 | DOWN/HIGH/WEEKEND | 55 | -0.038 | -0.133 | [-0.335, +0.086] | -0.081 | THIN (under 100) |
| SOL | M15 | DOWN/LOW/WEEKDAY | 63 | +0.047 | -0.041 | [-0.272, +0.167] | +0.030 | THIN (under 100) |
| SOL | M15 | DOWN/LOW/WEEKEND | 25 | +0.157 | +0.003 | [-0.422, +0.554] | +0.027 | THIN (under 100) |
| SOL | M15 | FLAT/HIGH/WEEKDAY | 51 | +0.042 | -0.039 | [-0.276, +0.268] | -0.027 | THIN (under 100) |
| SOL | M15 | FLAT/HIGH/WEEKEND | 26 | +0.068 | -0.027 | [-0.430, +0.377] | +0.052 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKDAY | 86 | +0.116 | +0.019 | [-0.206, +0.227] | +0.043 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKEND | 49 | -0.254 | -0.391 | [-0.647, -0.115] | -0.262 | THIN (under 100) |
| SOL | M15 | UP/HIGH/WEEKDAY | 98 | -0.028 | -0.083 | [-0.258, +0.100] | -0.061 | THIN (under 100) |
| SOL | M15 | UP/HIGH/WEEKEND | 40 | -0.036 | -0.123 | [-0.446, +0.225] | +0.000 | THIN (under 100) |
| SOL | M15 | UP/LOW/WEEKDAY | 182 | +0.116 | +0.037 | [-0.096, +0.178] | +0.128 | n >= 100 |
| SOL | M15 | UP/LOW/WEEKEND | 69 | -0.073 | -0.186 | [-0.409, +0.071] | +0.025 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 61 | -0.286 | -0.338 | [-0.595, -0.066] | -0.314 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKEND | 28 | +0.354 | +0.283 | [-0.195, +0.752] | +0.104 | THIN (under 100) |
| SOL | H1 | DOWN/LOW/WEEKDAY | 40 | -0.082 | -0.145 | [-0.571, +0.176] | -0.311 | THIN (under 100) |
| SOL | H1 | DOWN/LOW/WEEKEND | 11 | -0.287 | -0.420 | — | -0.449 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 30 | +0.118 | +0.060 | [-0.477, +0.558] | +0.134 | THIN (under 100) |
| SOL | H1 | FLAT/HIGH/WEEKEND | 15 | +0.139 | +0.072 | — | +0.102 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKDAY | 53 | +0.193 | +0.120 | [-0.268, +0.535] | -0.017 | THIN (under 100) |
| SOL | H1 | FLAT/LOW/WEEKEND | 30 | -0.112 | -0.196 | [-0.660, +0.296] | +0.179 | THIN (under 100) |
| SOL | H1 | UP/HIGH/WEEKDAY | 66 | +0.219 | +0.177 | [-0.119, +0.515] | +0.195 | THIN (under 100) |
| SOL | H1 | UP/HIGH/WEEKEND | 32 | +0.098 | +0.049 | [-0.354, +0.557] | +0.165 | THIN (under 100) |
| SOL | H1 | UP/LOW/WEEKDAY | 120 | +0.148 | +0.094 | [-0.144, +0.345] | +0.149 | n >= 100 |
| SOL | H1 | UP/LOW/WEEKEND | 55 | +0.111 | +0.014 | [-0.282, +0.308] | +0.129 | THIN (under 100) |
| SOL | H4 | DOWN/HIGH/WEEKDAY | 8 | +0.045 | +0.029 | — | +0.162 | CANNOT SEPARATE |
| SOL | H4 | DOWN/HIGH/WEEKEND | 6 | -0.155 | -0.173 | — | -0.235 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKDAY | 2 | -0.573 | -0.592 | — | -0.159 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKEND | 3 | +0.116 | +0.090 | — | +0.236 | CANNOT SEPARATE |
| SOL | H4 | FLAT/HIGH/WEEKDAY | 2 | +0.509 | +0.488 | — | +0.074 | CANNOT SEPARATE |
| SOL | H4 | FLAT/HIGH/WEEKEND | 2 | +0.626 | +0.609 | — | +0.514 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKDAY | 7 | -0.029 | -0.056 | — | -0.265 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKEND | 4 | -0.117 | -0.145 | — | -0.438 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKDAY | 12 | +0.318 | +0.294 | — | -0.221 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKEND | 3 | +0.718 | +0.686 | — | +0.690 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKDAY | 6 | +0.209 | +0.183 | — | -0.101 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKEND | 6 | +0.303 | +0.277 | — | +0.400 | CANNOT SEPARATE |

## 6. Known limits

- The stop at C can be far from B: R is large in price, so cost in R is small on big legs and large on small ones.
- An outside bar can be both a pivot high and a pivot low; the Terminal's list then takes the low first and the high second, so two of A, B, C can be ONE bar whose inner order is unknown. Such plans are kept (the Terminal makes them) and counted in the JSON (`same_bar_pivots`).
- Only TP1 = 1.0 and TP2 = 1.618 are scored as a plan. The other four fixed ratios are levels of the study, not targets of a tested plan.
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
| BTC | M1 | 3 | 30999 | **NOT WORTH THE COST** |  | gross mean R lower bound > 0 but net mean R at cost x1 <= 0 | real gross BELOW the twins' (-0.034, upper bound -0.006) |
| BTC | M5 | 8 | 2639 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.019 [-0.022, +0.061]) |
| BTC | M15 | 3 | 2310 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.010 [-0.041, +0.063]) |
| BTC | H1 | 8 | 223 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.016 [-0.190, +0.160]) |
| BTC | H4 | 8 | 54 | **NOT ROBUST** | THIN: under 100, not enough to judge | net x1 lower bound <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.052 [-0.250, +0.344]) |
| ETH | M1 | 3 | 31674 | **NOT WORTH THE COST** |  | gross mean R lower bound > 0 but net mean R at cost x1 <= 0 | not different from the twins' (+0.003 [-0.014, +0.020]) |
| ETH | M5 | 8 | 2669 | **NOT WORTH THE COST** |  | gross mean R lower bound > 0 but net mean R at cost x1 <= 0 | real gross above the twins' (+0.061, lower bound +0.017) |
| ETH | M15 | 8 | 915 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.030 [-0.044, +0.112]) |
| ETH | H1 | 5 | 332 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.006 [-0.128, +0.117]) |
| ETH | H4 | 3 | 161 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.134 [-0.327, +0.058]) |
| SOL | M1 | 8 | 12403 | **NOT WORTH THE COST** |  | gross mean R lower bound > 0 but net mean R at cost x1 <= 0 | real gross above the twins' (+0.028, lower bound +0.008) |
| SOL | M5 | 8 | 2591 | **NOT WORTH THE COST** |  | gross mean R lower bound > 0 but net mean R at cost x1 <= 0 | not different from the twins' (+0.046 [-0.002, +0.093]) |
| SOL | M15 | 8 | 834 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.009 [-0.077, +0.065]) |
| SOL | H1 | 3 | 541 | **NOT ROBUST** |  | net x1 lower bound <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.037 [-0.083, +0.162]) |
| SOL | H4 | 8 | 61 | **NOT ROBUST** | THIN: under 100, not enough to judge | net x1 lower bound <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.014 [-0.287, +0.248]) |

**Read NOT WORTH THE COST with the last column.** The label is the rule fixed beforehand (gross lower bound > 0, net ≤ 0). In 3 of the 5 such rows the real gross R is NOT above the gross R of the random twins: there the positive gross is shared by random plans of the same order type (the fill model: an order filled at exactly its trigger price; see `reports/fill_engine_null_check.md`) and is not an edge of the pattern. In the other 2 it is above the twins' by the amount shown; compare that amount with the mean cost in R in table 5.3b.

Chance alone at 5 % over 15 combinations: about 0.75 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
