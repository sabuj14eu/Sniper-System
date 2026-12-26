# Forecast: the fade of a full average daily range (plan 5.10) — P1 offline report

Generated 2026-12-26T17:34:12Z · version `p1-forecast-v1` · run wall-clock 9.3 s · market SPOT · venue Binance · source data.binance.vision 1m klines.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/forecast.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 15 asset x timeframe combinations the PROVISIONAL verdicts are: NOT ROBUST: 15. See section 7.

## 2. Required data source

Binance SPOT 1m klines, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance spot's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

Ported from the SignalMesh Terminal `forecast.py` (daily-forecast-v1's own fade rule, commit ae89d33) with the UTC day in place of the broker's MT5 day; a test compares the port with the Terminal's `fade_scenarios` day by day.

- **ADR:** the mean high − low of the last 14 completed UTC days before the day (daily bars from the 1m bars that exist; a day with no minute at all breaks the average: no forecast, never a shorter mean).
- **The scored part:** on the first closed bar of the study timeframe on which the UTC day's range reaches ADR, FADE the extreme that bar made (a new high = SELL, a new low = BUY; both in one bar: by the bar's colour). Entry = that bar's close; stop 0.25 ADR beyond the day's extreme; TP1 0.25 ADR and TP2 0.5 ADR back; the plan ends with the UTC day; it needs 4 or more bars left; at most one a day.
- **Not ported (declared):** the snap of top / bottom to a 4h swing or yesterday's extreme and the rotation ranking are DISPLAY parts with no entry; they are not scored here.
- **Entry judged here:** a MARKET fill at the OPEN of the first 1m bar after that bar closed.
- **Tested family (both declared in plan 5.10 before any result):** `all` = every day together (start value); `split` = weekdays and weekend days averaged apart (the last 14 completed days of the day's own kind).

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL|; cost = fee in (10 bps maker for a limit, 10 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `adr_days` | why |
|---|---|---|---|
| BTC | M1 | split | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 8.65 |
| BTC | M5 | split | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 4.42 |
| BTC | M15 | split | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.61 |
| BTC | H1 | all | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | H4 | split | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.51 |
| ETH | M1 | split | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 5.65 |
| ETH | M5 | split | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.48 |
| ETH | M15 | split | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.21 |
| ETH | H1 | all | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | H4 | split | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.10 |
| SOL | M1 | all | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 3.05 |
| SOL | M5 | all | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.55 |
| SOL | M15 | all | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 2.13 |
| SOL | H1 | all | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.46 |
| SOL | H4 | all | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 2 (all, split); combinations (asset x timeframe) tested: 15; variant runs in total: 30. If nothing here had any edge, a 5 % test over 15 combinations would still pass about **0.75** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | all | 415 | 0 | 46.3 % | -0.068 [-0.160, +0.025] | -0.289 [-0.383, -0.195] | -0.511 [-0.606, -0.409] | -0.730 | +0.440 [+0.323, +0.558] | +7.46 |
| BTC | M1 | split **selected** | 410 | 0 | 45.6 % | +0.016 [-0.087, +0.121] | -0.208 [-0.317, -0.099] | -0.433 [-0.554, -0.318] | -0.793 | +0.585 [+0.451, +0.714] | +8.65 |
| BTC | M5 | all | 409 | 0 | 45.2 % | -0.094 [-0.177, -0.006] | -0.294 [-0.382, -0.212] | -0.494 [-0.586, -0.400] | -0.416 | +0.121 [+0.021, +0.218] | +2.31 |
| BTC | M5 | split **selected** | 405 | 0 | 45.9 % | -0.014 [-0.103, +0.076] | -0.212 [-0.299, -0.118] | -0.410 [-0.501, -0.312] | -0.449 | +0.237 [+0.143, +0.336] | +4.42 |
| BTC | M15 | all | 403 | 0 | 40.2 % | -0.112 [-0.198, -0.024] | -0.297 [-0.389, -0.206] | -0.483 [-0.577, -0.394] | -0.283 | -0.015 [-0.102, +0.079] | -0.29 |
| BTC | M15 | split **selected** | 396 | 0 | 45.2 % | -0.081 [-0.167, +0.011] | -0.262 [-0.350, -0.171] | -0.444 [-0.533, -0.351] | -0.293 | +0.031 [-0.057, +0.120] | +0.61 |
| BTC | H1 | all **selected** | 350 | 0 | 46.3 % | -0.111 [-0.201, -0.024] | -0.280 [-0.364, -0.186] | -0.449 [-0.540, -0.360] | -0.214 | -0.065 [-0.156, +0.028] | -1.27 |
| BTC | H1 | split | 348 | 0 | 48.3 % | -0.092 [-0.185, -0.000] | -0.259 [-0.351, -0.161] | -0.427 [-0.522, -0.327] | -0.224 | -0.035 [-0.129, +0.061] | -0.69 |
| BTC | H4 | all | 75 | 0 | 66.7 % | -0.027 [-0.241, +0.187] | -0.150 [-0.352, +0.063] | -0.273 [-0.492, -0.063] | -0.176 | +0.026 [-0.187, +0.262] | +0.24 |
| BTC | H4 | split **selected** | 77 | 0 | 64.9 % | -0.013 [-0.211, +0.187] | -0.142 [-0.346, +0.053] | -0.270 [-0.462, -0.076] | -0.196 | +0.054 [-0.159, +0.254] | +0.51 |
| ETH | M1 | all | 424 | 0 | 38.9 % | -0.174 [-0.278, -0.061] | -0.350 [-0.448, -0.249] | -0.526 [-0.635, -0.420] | -0.585 | +0.235 [+0.114, +0.362] | +4.16 |
| ETH | M1 | split **selected** | 415 | 0 | 41.2 % | -0.097 [-0.192, -0.009] | -0.274 [-0.369, -0.178] | -0.451 [-0.546, -0.353] | -0.627 | +0.354 [+0.241, +0.463] | +5.65 |
| ETH | M5 | all | 416 | 0 | 40.4 % | -0.170 [-0.269, -0.071] | -0.331 [-0.428, -0.231] | -0.493 [-0.592, -0.396] | -0.347 | +0.016 [-0.090, +0.124] | +0.32 |
| ETH | M5 | split **selected** | 410 | 0 | 42.0 % | -0.095 [-0.190, +0.002] | -0.256 [-0.353, -0.153] | -0.417 [-0.516, -0.316] | -0.337 | +0.082 [-0.020, +0.184] | +1.48 |
| ETH | M15 | all | 407 | 0 | 41.0 % | -0.176 [-0.271, -0.076] | -0.325 [-0.427, -0.229] | -0.473 [-0.573, -0.370] | -0.241 | -0.084 [-0.182, +0.019] | -1.75 |
| ETH | M15 | split **selected** | 402 | 0 | 42.3 % | -0.102 [-0.193, -0.013] | -0.252 [-0.349, -0.152] | -0.402 [-0.494, -0.304] | -0.263 | +0.011 [-0.083, +0.103] | +0.21 |
| ETH | H1 | all **selected** | 348 | 0 | 43.7 % | -0.156 [-0.246, -0.060] | -0.291 [-0.390, -0.202] | -0.426 [-0.526, -0.329] | -0.165 | -0.126 [-0.223, -0.021] | -2.45 |
| ETH | H1 | split | 334 | 0 | 47.0 % | -0.111 [-0.201, -0.026] | -0.243 [-0.334, -0.157] | -0.375 [-0.471, -0.283] | -0.188 | -0.055 [-0.148, +0.040] | -1.02 |
| ETH | H4 | all | 71 | 0 | 57.7 % | -0.058 [-0.251, +0.146] | -0.168 [-0.361, +0.034] | -0.278 [-0.469, -0.088] | -0.124 | -0.044 [-0.242, +0.177] | -0.39 |
| ETH | H4 | split **selected** | 69 | 0 | 62.3 % | -0.027 [-0.207, +0.171] | -0.121 [-0.298, +0.068] | -0.216 [-0.391, -0.028] | -0.132 | +0.011 [-0.162, +0.215] | +0.10 |
| SOL | M1 | all **selected** | 431 | 0 | 46.2 % | +0.036 [-0.067, +0.135] | -0.084 [-0.187, +0.012] | -0.204 [-0.300, -0.094] | -0.259 | +0.174 [+0.074, +0.279] | +3.05 |
| SOL | M1 | split | 413 | 0 | 48.2 % | -0.006 [-0.129, +0.116] | -0.130 [-0.251, -0.014] | -0.253 [-0.365, -0.134] | -0.295 | +0.166 [+0.056, +0.283] | +2.88 |
| SOL | M5 | all **selected** | 425 | 0 | 49.4 % | +0.016 [-0.081, +0.119] | -0.094 [-0.198, +0.006] | -0.204 [-0.304, -0.104] | -0.177 | +0.083 [-0.018, +0.191] | +1.55 |
| SOL | M5 | split | 409 | 1 | 50.1 % | -0.041 [-0.154, +0.069] | -0.154 [-0.257, -0.036] | -0.267 [-0.379, -0.151] | -0.204 | +0.050 [-0.069, +0.166] | +0.90 |
| SOL | M15 | all **selected** | 416 | 0 | 51.9 % | +0.079 [-0.012, +0.175] | -0.023 [-0.119, +0.069] | -0.125 [-0.216, -0.026] | -0.135 | +0.112 [+0.019, +0.204] | +2.13 |
| SOL | M15 | split | 403 | 0 | 53.3 % | +0.010 [-0.096, +0.118] | -0.097 [-0.206, +0.016] | -0.203 [-0.311, -0.091] | -0.149 | +0.052 [-0.055, +0.164] | +0.95 |
| SOL | H1 | all **selected** | 348 | 0 | 54.9 % | +0.022 [-0.071, +0.125] | -0.066 [-0.161, +0.026] | -0.154 [-0.250, -0.054] | -0.090 | +0.024 [-0.079, +0.124] | +0.46 |
| SOL | H1 | split | 337 | 0 | 54.0 % | -0.029 [-0.135, +0.074] | -0.123 [-0.239, -0.019] | -0.217 [-0.324, -0.114] | -0.109 | -0.014 [-0.117, +0.096] | -0.25 |
| SOL | H4 | all **selected** | 94 | 0 | 63.8 % | -0.035 [-0.233, +0.169] | -0.106 [-0.302, +0.085] | -0.177 [-0.377, +0.021] | -0.082 | -0.024 [-0.237, +0.203] | -0.22 |
| SOL | H4 | split | 113 | 0 | 60.2 % | -0.217 [-0.388, -0.033] | -0.291 [-0.472, -0.115] | -0.364 [-0.542, -0.191] | -0.059 | -0.231 [-0.413, -0.049] | -2.49 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | split | 304 | 0 | 48.7 % | +0.029 [-0.067, +0.124] | -0.302 [-0.404, -0.201] | -0.633 [-0.743, -0.530] | -1.264 | +0.962 [+0.819, +1.114] | +10.55 |
| BTC | M5 | split | 302 | 0 | 51.0 % | +0.026 [-0.069, +0.122] | -0.278 [-0.371, -0.183] | -0.582 [-0.684, -0.487] | -0.614 | +0.335 [+0.239, +0.438] | +5.06 |
| BTC | M15 | split | 293 | 0 | 52.6 % | +0.011 [-0.089, +0.107] | -0.260 [-0.359, -0.162] | -0.531 [-0.629, -0.421] | -0.436 | +0.176 [+0.073, +0.279] | +2.76 |
| BTC | H1 | all | 257 | 0 | 49.4 % | -0.080 [-0.188, +0.028] | -0.301 [-0.413, -0.191] | -0.521 [-0.628, -0.413] | -0.265 | -0.036 [-0.157, +0.080] | -0.57 |
| BTC | H4 | split | 53 | 0 | 66.0 % | +0.047 [-0.203, +0.326] | -0.165 [-0.408, +0.112] | -0.377 [-0.641, -0.117] | -0.281 | +0.116 [-0.144, +0.410] | +0.81 |
| ETH | M1 | split | 306 | 0 | 44.4 % | +0.035 [-0.095, +0.169] | -0.194 [-0.322, -0.068] | -0.424 [-0.558, -0.289] | -0.702 | +0.508 [+0.363, +0.645] | +7.11 |
| ETH | M5 | split | 305 | 0 | 44.6 % | -0.005 [-0.130, +0.109] | -0.211 [-0.335, -0.087] | -0.418 [-0.548, -0.290] | -0.408 | +0.196 [+0.068, +0.314] | +3.11 |
| ETH | M15 | split | 298 | 0 | 46.0 % | -0.058 [-0.180, +0.061] | -0.249 [-0.373, -0.134] | -0.440 [-0.557, -0.316] | -0.273 | +0.025 [-0.098, +0.141] | +0.41 |
| ETH | H1 | all | 248 | 0 | 50.0 % | +0.023 [-0.097, +0.140] | -0.135 [-0.260, -0.014] | -0.294 [-0.411, -0.179] | -0.217 | +0.082 [-0.033, +0.195] | +1.29 |
| ETH | H4 | split | 59 | 0 | 69.5 % | +0.114 [-0.131, +0.408] | -0.025 [-0.270, +0.250] | -0.164 [-0.412, +0.111] | -0.237 | +0.211 [-0.060, +0.509] | +1.69 |
| SOL | M1 | all | 321 | 0 | 44.9 % | -0.020 [-0.146, +0.110] | -0.183 [-0.316, -0.054] | -0.345 [-0.477, -0.216] | -0.347 | +0.164 [+0.031, +0.303] | +2.46 |
| SOL | M5 | all | 319 | 0 | 47.6 % | -0.040 [-0.159, +0.081] | -0.190 [-0.314, -0.072] | -0.340 [-0.463, -0.214] | -0.239 | +0.049 [-0.079, +0.171] | +0.85 |
| SOL | M15 | all | 311 | 0 | 49.2 % | -0.038 [-0.155, +0.076] | -0.175 [-0.289, -0.061] | -0.313 [-0.427, -0.197] | -0.224 | +0.049 [-0.055, +0.159] | +0.83 |
| SOL | H1 | all | 265 | 0 | 54.0 % | -0.043 [-0.150, +0.063] | -0.163 [-0.270, -0.053] | -0.283 [-0.392, -0.171] | -0.135 | -0.028 [-0.135, +0.078] | -0.44 |
| SOL | H4 | all | 56 | 0 | 67.9 % | -0.163 [-0.404, +0.090] | -0.259 [-0.496, -0.000] | -0.356 [-0.591, -0.118] | -0.125 | -0.134 [-0.361, +0.098] | -1.05 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 410 | 0 | 0 | 0 | 194 | 103 | 113 | 0 | 0 | 0.204 | 6.06 |
| BTC | M1 | VALIDATE | 304 | 0 | 0 | 0 | 146 | 72 | 86 | 0 | 0 | 0.293 | 6.84 |
| BTC | M5 | TRAIN | 405 | 0 | 0 | 0 | 179 | 104 | 122 | 0 | 0 | 0.180 | 3.79 |
| BTC | M5 | VALIDATE | 302 | 0 | 0 | 0 | 137 | 74 | 91 | 0 | 0 | 0.268 | 3.80 |
| BTC | M15 | TRAIN | 396 | 0 | 0 | 0 | 174 | 97 | 125 | 0 | 0 | 0.163 | 2.74 |
| BTC | M15 | VALIDATE | 293 | 0 | 0 | 0 | 125 | 74 | 94 | 0 | 0 | 0.245 | 2.77 |
| BTC | H1 | TRAIN | 350 | 0 | 0 | 0 | 153 | 82 | 115 | 0 | 0 | 0.157 | 1.68 |
| BTC | H1 | VALIDATE | 257 | 0 | 0 | 0 | 117 | 62 | 78 | 0 | 0 | 0.209 | 1.73 |
| BTC | H4 | TRAIN | 80 | 0 | 0 | 0 | 31 | 36 | 10 | 0 | 0 | 0.112 | 0.94 |
| BTC | H4 | VALIDATE | 53 | 0 | 0 | 0 | 23 | 26 | 4 | 0 | 0 | 0.172 | 0.96 |
| ETH | M1 | TRAIN | 415 | 0 | 0 | 0 | 210 | 89 | 116 | 0 | 0 | 0.165 | 6.36 |
| ETH | M1 | VALIDATE | 306 | 0 | 0 | 0 | 147 | 73 | 86 | 0 | 0 | 0.205 | 6.32 |
| ETH | M5 | TRAIN | 411 | 0 | 0 | 0 | 194 | 93 | 123 | 1 | 0 | 0.153 | 3.70 |
| ETH | M5 | VALIDATE | 305 | 0 | 0 | 0 | 144 | 72 | 89 | 0 | 0 | 0.185 | 3.93 |
| ETH | M15 | TRAIN | 403 | 0 | 0 | 0 | 181 | 91 | 130 | 1 | 0 | 0.146 | 2.62 |
| ETH | M15 | VALIDATE | 298 | 0 | 0 | 0 | 139 | 70 | 89 | 0 | 0 | 0.174 | 2.78 |
| ETH | H1 | TRAIN | 349 | 0 | 0 | 0 | 157 | 71 | 120 | 1 | 0 | 0.127 | 1.65 |
| ETH | H1 | VALIDATE | 248 | 0 | 0 | 0 | 99 | 66 | 83 | 0 | 0 | 0.153 | 1.66 |
| ETH | H4 | TRAIN | 70 | 0 | 0 | 0 | 30 | 32 | 7 | 0 | 0 | 0.082 | 0.94 |
| ETH | H4 | VALIDATE | 59 | 0 | 0 | 0 | 21 | 28 | 10 | 0 | 0 | 0.137 | 0.85 |
| SOL | M1 | TRAIN | 432 | 0 | 0 | 0 | 201 | 105 | 125 | 1 | 0 | 0.114 | 6.67 |
| SOL | M1 | VALIDATE | 321 | 0 | 0 | 0 | 153 | 70 | 98 | 0 | 0 | 0.160 | 6.86 |
| SOL | M5 | TRAIN | 426 | 0 | 0 | 0 | 190 | 102 | 133 | 1 | 0 | 0.103 | 3.68 |
| SOL | M5 | VALIDATE | 319 | 0 | 0 | 0 | 140 | 68 | 111 | 0 | 0 | 0.145 | 3.71 |
| SOL | M15 | TRAIN | 417 | 0 | 0 | 0 | 164 | 114 | 138 | 1 | 0 | 0.096 | 2.53 |
| SOL | M15 | VALIDATE | 311 | 0 | 0 | 0 | 131 | 70 | 110 | 0 | 0 | 0.135 | 2.55 |
| SOL | H1 | TRAIN | 349 | 0 | 0 | 0 | 137 | 106 | 105 | 1 | 0 | 0.084 | 1.57 |
| SOL | H1 | VALIDATE | 265 | 0 | 0 | 0 | 109 | 62 | 94 | 0 | 0 | 0.118 | 1.56 |
| SOL | H4 | TRAIN | 95 | 0 | 0 | 0 | 44 | 39 | 11 | 0 | 0 | 0.064 | 0.94 |
| SOL | H4 | VALIDATE | 56 | 0 | 0 | 0 | 29 | 19 | 8 | 0 | 0 | 0.084 | 0.97 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 410 | 0 | 0 | +0.016 | +0.016 | +0.016 | -0.208 | -0.208 | -0.208 |
| BTC | M1 | VALIDATE | 304 | 0 | 0 | +0.029 | +0.029 | +0.029 | -0.302 | -0.302 | -0.302 |
| BTC | M5 | TRAIN | 405 | 0 | 0 | -0.014 | -0.014 | -0.014 | -0.212 | -0.212 | -0.212 |
| BTC | M5 | VALIDATE | 302 | 0 | 0 | +0.026 | +0.026 | +0.026 | -0.278 | -0.278 | -0.278 |
| BTC | M15 | TRAIN | 396 | 0 | 0 | -0.081 | -0.081 | -0.081 | -0.262 | -0.262 | -0.262 |
| BTC | M15 | VALIDATE | 293 | 0 | 0 | +0.011 | +0.011 | +0.011 | -0.260 | -0.260 | -0.260 |
| BTC | H1 | TRAIN | 350 | 0 | 0 | -0.111 | -0.111 | -0.111 | -0.280 | -0.280 | -0.280 |
| BTC | H1 | VALIDATE | 257 | 0 | 0 | -0.080 | -0.080 | -0.080 | -0.301 | -0.301 | -0.301 |
| BTC | H4 | TRAIN | 77 | 0 | 0 | -0.013 | -0.013 | -0.013 | -0.142 | -0.142 | -0.142 |
| BTC | H4 | VALIDATE | 53 | 0 | 0 | +0.047 | +0.047 | +0.047 | -0.165 | -0.165 | -0.165 |
| ETH | M1 | TRAIN | 415 | 0 | 0 | -0.097 | -0.097 | -0.097 | -0.274 | -0.274 | -0.274 |
| ETH | M1 | VALIDATE | 306 | 0 | 0 | +0.035 | +0.035 | +0.035 | -0.194 | -0.194 | -0.194 |
| ETH | M5 | TRAIN | 410 | 0 | 0 | -0.095 | -0.095 | -0.095 | -0.256 | -0.256 | -0.256 |
| ETH | M5 | VALIDATE | 305 | 0 | 0 | -0.005 | -0.005 | -0.005 | -0.211 | -0.211 | -0.211 |
| ETH | M15 | TRAIN | 402 | 0 | 0 | -0.102 | -0.102 | -0.102 | -0.252 | -0.252 | -0.252 |
| ETH | M15 | VALIDATE | 298 | 0 | 0 | -0.058 | -0.058 | -0.058 | -0.249 | -0.249 | -0.249 |
| ETH | H1 | TRAIN | 348 | 0 | 0 | -0.156 | -0.156 | -0.156 | -0.291 | -0.291 | -0.291 |
| ETH | H1 | VALIDATE | 248 | 0 | 0 | +0.023 | +0.023 | +0.023 | -0.135 | -0.135 | -0.135 |
| ETH | H4 | TRAIN | 69 | 0 | 0 | -0.027 | -0.027 | -0.027 | -0.121 | -0.121 | -0.121 |
| ETH | H4 | VALIDATE | 59 | 0 | 0 | +0.114 | +0.114 | +0.114 | -0.025 | -0.025 | -0.025 |
| SOL | M1 | TRAIN | 431 | 0 | 0 | +0.036 | +0.036 | +0.036 | -0.084 | -0.084 | -0.084 |
| SOL | M1 | VALIDATE | 321 | 0 | 0 | -0.020 | -0.020 | -0.020 | -0.183 | -0.183 | -0.183 |
| SOL | M5 | TRAIN | 425 | 0 | 0 | +0.016 | +0.016 | +0.016 | -0.094 | -0.094 | -0.094 |
| SOL | M5 | VALIDATE | 319 | 0 | 0 | -0.040 | -0.040 | -0.040 | -0.190 | -0.190 | -0.190 |
| SOL | M15 | TRAIN | 416 | 0 | 0 | +0.079 | +0.079 | +0.079 | -0.023 | -0.023 | -0.023 |
| SOL | M15 | VALIDATE | 311 | 0 | 0 | -0.038 | -0.038 | -0.038 | -0.175 | -0.175 | -0.175 |
| SOL | H1 | TRAIN | 348 | 0 | 0 | +0.022 | +0.022 | +0.022 | -0.066 | -0.066 | -0.066 |
| SOL | H1 | VALIDATE | 265 | 0 | 0 | -0.043 | -0.043 | -0.043 | -0.163 | -0.163 | -0.163 |
| SOL | H4 | TRAIN | 94 | 0 | 0 | -0.035 | -0.035 | -0.035 | -0.106 | -0.106 | -0.106 |
| SOL | H4 | VALIDATE | 56 | 0 | 0 | -0.163 | -0.163 | -0.163 | -0.259 | -0.259 | -0.259 |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | +0.016 | +0.006 | +0.010 [-0.094, +0.121] | +0.225 | +0.799 |
| BTC | M1 | VALIDATE | +0.029 | -0.007 | +0.036 [-0.065, +0.139] | +0.331 | +1.257 |
| BTC | M5 | TRAIN | -0.014 | -0.029 | +0.014 [-0.077, +0.102] | +0.198 | +0.420 |
| BTC | M5 | VALIDATE | +0.026 | +0.018 | +0.009 [-0.088, +0.111] | +0.304 | +0.631 |
| BTC | M15 | TRAIN | -0.081 | +0.002 | -0.083 [-0.174, +0.010] | +0.182 | +0.295 |
| BTC | M15 | VALIDATE | +0.011 | -0.006 | +0.017 [-0.087, +0.120] | +0.271 | +0.430 |
| BTC | H1 | TRAIN | -0.111 | -0.004 | -0.107 [-0.198, -0.022] | +0.169 | +0.211 |
| BTC | H1 | VALIDATE | -0.080 | -0.001 | -0.079 [-0.197, +0.040] | +0.220 | +0.264 |
| BTC | H4 | TRAIN | -0.013 | -0.033 | +0.019 [-0.189, +0.219] | +0.128 | +0.163 |
| BTC | H4 | VALIDATE | +0.047 | -0.022 | +0.069 [-0.193, +0.354] | +0.212 | +0.259 |
| ETH | M1 | TRAIN | -0.097 | +0.012 | -0.109 [-0.208, -0.013] | +0.177 | +0.640 |
| ETH | M1 | VALIDATE | +0.035 | +0.003 | +0.032 [-0.096, +0.162] | +0.229 | +0.705 |
| ETH | M5 | TRAIN | -0.095 | +0.005 | -0.099 [-0.199, +0.001] | +0.161 | +0.342 |
| ETH | M5 | VALIDATE | -0.005 | -0.022 | +0.017 [-0.112, +0.138] | +0.207 | +0.386 |
| ETH | M15 | TRAIN | -0.102 | -0.018 | -0.084 [-0.180, +0.012] | +0.150 | +0.245 |
| ETH | M15 | VALIDATE | -0.058 | +0.007 | -0.065 [-0.181, +0.047] | +0.191 | +0.281 |
| ETH | H1 | TRAIN | -0.156 | +0.005 | -0.161 [-0.262, -0.063] | +0.135 | +0.171 |
| ETH | H1 | VALIDATE | +0.023 | -0.022 | +0.045 [-0.070, +0.151] | +0.158 | +0.195 |
| ETH | H4 | TRAIN | -0.027 | +0.003 | -0.029 [-0.209, +0.185] | +0.095 | +0.135 |
| ETH | H4 | VALIDATE | +0.114 | -0.062 | +0.175 [-0.107, +0.456] | +0.139 | +0.175 |
| SOL | M1 | TRAIN | +0.036 | +0.020 | +0.015 [-0.090, +0.115] | +0.120 | +0.279 |
| SOL | M1 | VALIDATE | -0.020 | +0.012 | -0.032 [-0.159, +0.099] | +0.162 | +0.359 |
| SOL | M5 | TRAIN | +0.016 | +0.017 | -0.001 [-0.107, +0.105] | +0.110 | +0.194 |
| SOL | M5 | VALIDATE | -0.040 | +0.008 | -0.048 [-0.171, +0.070] | +0.150 | +0.247 |
| SOL | M15 | TRAIN | +0.079 | +0.016 | +0.063 [-0.027, +0.164] | +0.102 | +0.152 |
| SOL | M15 | VALIDATE | -0.038 | -0.030 | -0.008 [-0.123, +0.105] | +0.138 | +0.194 |
| SOL | H1 | TRAIN | +0.022 | +0.024 | -0.001 [-0.103, +0.099] | +0.088 | +0.114 |
| SOL | H1 | VALIDATE | -0.043 | +0.012 | -0.055 [-0.166, +0.054] | +0.120 | +0.147 |
| SOL | H4 | TRAIN | -0.035 | +0.001 | -0.036 [-0.258, +0.177] | +0.071 | +0.083 |
| SOL | H4 | VALIDATE | -0.163 | -0.007 | -0.156 [-0.393, +0.084] | +0.096 | +0.119 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ |
|---|---|---|---|---|---|
| BTC | M1 | 30000 | 5000 | 11 | 0 |
| BTC | M5 | 30000 | 5000 | 39 | 0 |
| BTC | M15 | 25975 | 5000 | 96 | 0 |
| BTC | H1 | 6493 | 5000 | 85 | 0 |
| BTC | H4 | 1623 | 1623 | 18 | 0 |
| ETH | M1 | 30000 | 5000 | 8 | 0 |
| ETH | M5 | 30000 | 5000 | 42 | 0 |
| ETH | M15 | 25975 | 5000 | 97 | 0 |
| ETH | H1 | 6493 | 5000 | 82 | 0 |
| ETH | H4 | 1623 | 1623 | 11 | 0 |
| SOL | M1 | 30000 | 5000 | 8 | 0 |
| SOL | M5 | 30000 | 5000 | 42 | 0 |
| SOL | M15 | 24159 | 5000 | 93 | 0 |
| SOL | H1 | 6039 | 5000 | 72 | 0 |
| SOL | H4 | 1509 | 1510 | 14 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | M1 | DOWN/HIGH/WEEKDAY | 11 | +0.582 | +0.393 | — | +1.214 | CANNOT SEPARATE |
| BTC | M1 | DOWN/HIGH/WEEKEND | 9 | +0.089 | -0.253 | — | +1.879 | CANNOT SEPARATE |
| BTC | M1 | DOWN/LOW/WEEKDAY | 4 | +0.012 | -0.206 | — | +1.828 | CANNOT SEPARATE |
| BTC | M1 | DOWN/LOW/WEEKEND | 3 | +0.418 | -0.173 | — | +4.836 | CANNOT SEPARATE |
| BTC | M1 | FLAT/HIGH/WEEKDAY | 48 | -0.124 | -0.327 | [-0.573, -0.067] | +0.271 | THIN (under 100) |
| BTC | M1 | FLAT/HIGH/WEEKEND | 16 | +0.671 | +0.304 | — | +1.847 | CANNOT SEPARATE |
| BTC | M1 | FLAT/LOW/WEEKDAY | 60 | -0.064 | -0.378 | [-0.614, -0.150] | +0.709 | THIN (under 100) |
| BTC | M1 | FLAT/LOW/WEEKEND | 26 | +0.043 | -0.517 | [-0.925, -0.104] | +2.501 | THIN (under 100) |
| BTC | M1 | UP/HIGH/WEEKDAY | 34 | -0.157 | -0.362 | [-0.683, -0.065] | +0.316 | THIN (under 100) |
| BTC | M1 | UP/HIGH/WEEKEND | 23 | +0.371 | -0.124 | [-0.589, +0.321] | +1.272 | THIN (under 100) |
| BTC | M1 | UP/LOW/WEEKDAY | 50 | -0.163 | -0.459 | [-0.716, -0.189] | +0.438 | THIN (under 100) |
| BTC | M1 | UP/LOW/WEEKEND | 20 | +0.162 | -0.371 | [-0.776, +0.071] | +1.420 | THIN (under 100) |
| BTC | M5 | DOWN/HIGH/WEEKDAY | 11 | +0.203 | +0.051 | — | +0.308 | CANNOT SEPARATE |
| BTC | M5 | DOWN/HIGH/WEEKEND | 9 | +0.056 | -0.253 | — | +0.522 | CANNOT SEPARATE |
| BTC | M5 | DOWN/LOW/WEEKDAY | 4 | +0.053 | -0.173 | — | +0.744 | CANNOT SEPARATE |
| BTC | M5 | DOWN/LOW/WEEKEND | 3 | +0.063 | -0.386 | — | +1.040 | CANNOT SEPARATE |
| BTC | M5 | FLAT/HIGH/WEEKDAY | 48 | +0.034 | -0.158 | [-0.369, +0.074] | +0.264 | THIN (under 100) |
| BTC | M5 | FLAT/HIGH/WEEKEND | 15 | +0.609 | +0.276 | — | +1.060 | CANNOT SEPARATE |
| BTC | M5 | FLAT/LOW/WEEKDAY | 59 | -0.109 | -0.403 | [-0.626, -0.196] | +0.179 | THIN (under 100) |
| BTC | M5 | FLAT/LOW/WEEKEND | 26 | -0.044 | -0.549 | [-0.898, -0.148] | +0.701 | THIN (under 100) |
| BTC | M5 | UP/HIGH/WEEKDAY | 34 | -0.203 | -0.398 | [-0.698, -0.123] | -0.049 | THIN (under 100) |
| BTC | M5 | UP/HIGH/WEEKEND | 23 | +0.125 | -0.320 | [-0.791, +0.128] | +0.359 | THIN (under 100) |
| BTC | M5 | UP/LOW/WEEKDAY | 50 | -0.057 | -0.326 | [-0.607, -0.027] | +0.140 | THIN (under 100) |
| BTC | M5 | UP/LOW/WEEKEND | 20 | +0.423 | -0.085 | [-0.462, +0.337] | +0.808 | THIN (under 100) |
| BTC | M15 | DOWN/HIGH/WEEKDAY | 11 | +0.056 | -0.081 | — | +0.107 | CANNOT SEPARATE |
| BTC | M15 | DOWN/HIGH/WEEKEND | 9 | +0.119 | -0.176 | — | +0.388 | CANNOT SEPARATE |
| BTC | M15 | DOWN/LOW/WEEKDAY | 4 | -0.165 | -0.359 | — | +0.154 | CANNOT SEPARATE |
| BTC | M15 | DOWN/LOW/WEEKEND | 3 | +0.030 | -0.408 | — | +0.462 | CANNOT SEPARATE |
| BTC | M15 | FLAT/HIGH/WEEKDAY | 47 | +0.035 | -0.138 | [-0.355, +0.123] | +0.159 | THIN (under 100) |
| BTC | M15 | FLAT/HIGH/WEEKEND | 13 | +0.215 | -0.059 | — | +0.335 | CANNOT SEPARATE |
| BTC | M15 | FLAT/LOW/WEEKDAY | 58 | -0.115 | -0.383 | [-0.603, -0.151] | +0.066 | THIN (under 100) |
| BTC | M15 | FLAT/LOW/WEEKEND | 25 | -0.036 | -0.495 | [-0.814, -0.137] | +0.329 | THIN (under 100) |
| BTC | M15 | UP/HIGH/WEEKDAY | 33 | -0.189 | -0.364 | [-0.678, -0.068] | -0.063 | THIN (under 100) |
| BTC | M15 | UP/HIGH/WEEKEND | 22 | +0.317 | -0.078 | [-0.465, +0.342] | +0.461 | THIN (under 100) |
| BTC | M15 | UP/LOW/WEEKDAY | 50 | -0.051 | -0.291 | [-0.589, -0.001] | +0.023 | THIN (under 100) |
| BTC | M15 | UP/LOW/WEEKEND | 18 | +0.395 | -0.053 | — | +0.651 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKDAY | 11 | +0.154 | -0.005 | — | +0.062 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKEND | 1 | -1.000 | -1.147 | — | -0.712 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKDAY | 7 | -0.207 | -0.373 | — | -0.100 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 63 | +0.036 | -0.145 | [-0.363, +0.092] | +0.090 | THIN (under 100) |
| BTC | H1 | FLAT/HIGH/WEEKEND | 4 | +0.185 | +0.028 | — | +0.316 | CANNOT SEPARATE |
| BTC | H1 | FLAT/LOW/WEEKDAY | 77 | -0.167 | -0.436 | [-0.615, -0.270] | -0.140 | THIN (under 100) |
| BTC | H1 | FLAT/LOW/WEEKEND | 6 | -0.217 | -0.447 | — | -0.148 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKDAY | 36 | -0.307 | -0.469 | [-0.712, -0.213] | -0.224 | THIN (under 100) |
| BTC | H1 | UP/LOW/WEEKDAY | 50 | +0.035 | -0.227 | [-0.492, +0.052] | +0.072 | THIN (under 100) |
| BTC | H1 | UP/LOW/WEEKEND | 2 | +0.312 | +0.023 | — | +0.339 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKDAY | 4 | -0.407 | -0.534 | — | -0.569 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKEND | 3 | -0.109 | -0.281 | — | +0.067 | CANNOT SEPARATE |
| BTC | H4 | DOWN/LOW/WEEKDAY | 1 | -1.000 | -1.124 | — | -0.815 | CANNOT SEPARATE |
| BTC | H4 | DOWN/LOW/WEEKEND | 1 | -1.000 | -1.334 | — | -0.693 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKDAY | 8 | +0.329 | +0.235 | — | +0.478 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKEND | 3 | +0.924 | +0.732 | — | +0.982 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKDAY | 5 | -0.026 | -0.251 | — | -0.152 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKEND | 3 | +1.478 | +0.846 | — | +1.513 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKDAY | 6 | +0.140 | +0.026 | — | +0.344 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKEND | 6 | -0.269 | -0.610 | — | -0.198 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKDAY | 10 | -0.120 | -0.321 | — | -0.045 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKEND | 3 | -0.421 | -0.649 | — | -0.415 | CANNOT SEPARATE |
| ETH | M1 | DOWN/HIGH/WEEKDAY | 42 | +0.015 | -0.126 | [-0.436, +0.220] | +0.249 | THIN (under 100) |
| ETH | M1 | DOWN/HIGH/WEEKEND | 12 | -0.060 | -0.257 | — | +0.503 | CANNOT SEPARATE |
| ETH | M1 | DOWN/LOW/WEEKDAY | 3 | +0.554 | +0.328 | — | +2.791 | CANNOT SEPARATE |
| ETH | M1 | DOWN/LOW/WEEKEND | 1 | -0.999 | -1.414 | — | +0.941 | CANNOT SEPARATE |
| ETH | M1 | FLAT/HIGH/WEEKDAY | 37 | +0.012 | -0.155 | [-0.464, +0.183] | +0.385 | THIN (under 100) |
| ETH | M1 | FLAT/HIGH/WEEKEND | 16 | -0.170 | -0.421 | — | +0.511 | CANNOT SEPARATE |
| ETH | M1 | FLAT/LOW/WEEKDAY | 40 | -0.023 | -0.250 | [-0.585, +0.071] | +0.602 | THIN (under 100) |
| ETH | M1 | FLAT/LOW/WEEKEND | 12 | +0.318 | -0.169 | — | +1.502 | CANNOT SEPARATE |
| ETH | M1 | UP/HIGH/WEEKDAY | 53 | +0.428 | +0.243 | [-0.117, +0.562] | +0.747 | THIN (under 100) |
| ETH | M1 | UP/HIGH/WEEKEND | 29 | +0.040 | -0.314 | [-0.642, -0.002] | +0.445 | THIN (under 100) |
| ETH | M1 | UP/LOW/WEEKDAY | 39 | -0.369 | -0.582 | [-0.868, -0.297] | -0.009 | THIN (under 100) |
| ETH | M1 | UP/LOW/WEEKEND | 22 | +0.005 | -0.326 | [-0.809, +0.156] | +0.584 | THIN (under 100) |
| ETH | M5 | DOWN/HIGH/WEEKDAY | 41 | -0.061 | -0.186 | [-0.487, +0.133] | +0.134 | THIN (under 100) |
| ETH | M5 | DOWN/HIGH/WEEKEND | 12 | -0.097 | -0.275 | — | +0.111 | CANNOT SEPARATE |
| ETH | M5 | DOWN/LOW/WEEKDAY | 3 | -0.267 | -0.443 | — | +0.159 | CANNOT SEPARATE |
| ETH | M5 | DOWN/LOW/WEEKEND | 1 | -1.000 | -1.430 | — | +0.356 | CANNOT SEPARATE |
| ETH | M5 | FLAT/HIGH/WEEKDAY | 37 | +0.030 | -0.123 | [-0.441, +0.191] | +0.215 | THIN (under 100) |
| ETH | M5 | FLAT/HIGH/WEEKEND | 16 | -0.210 | -0.442 | — | +0.010 | CANNOT SEPARATE |
| ETH | M5 | FLAT/LOW/WEEKDAY | 40 | -0.152 | -0.356 | [-0.703, -0.043] | +0.112 | THIN (under 100) |
| ETH | M5 | FLAT/LOW/WEEKEND | 12 | -0.016 | -0.447 | — | +0.351 | CANNOT SEPARATE |
| ETH | M5 | UP/HIGH/WEEKDAY | 53 | +0.368 | +0.196 | [-0.157, +0.535] | +0.512 | THIN (under 100) |
| ETH | M5 | UP/HIGH/WEEKEND | 29 | +0.074 | -0.233 | [-0.553, +0.072] | +0.291 | THIN (under 100) |
| ETH | M5 | UP/LOW/WEEKDAY | 39 | -0.227 | -0.418 | [-0.727, -0.121] | -0.112 | THIN (under 100) |
| ETH | M5 | UP/LOW/WEEKEND | 22 | -0.009 | -0.310 | [-0.800, +0.144] | +0.190 | THIN (under 100) |
| ETH | M15 | DOWN/HIGH/WEEKDAY | 40 | -0.211 | -0.327 | [-0.594, -0.018] | -0.109 | THIN (under 100) |
| ETH | M15 | DOWN/HIGH/WEEKEND | 12 | +0.065 | -0.097 | — | +0.064 | CANNOT SEPARATE |
| ETH | M15 | DOWN/LOW/WEEKDAY | 3 | -0.318 | -0.464 | — | -0.221 | CANNOT SEPARATE |
| ETH | M15 | DOWN/LOW/WEEKEND | 1 | -1.001 | -1.369 | — | -0.568 | CANNOT SEPARATE |
| ETH | M15 | FLAT/HIGH/WEEKDAY | 37 | +0.056 | -0.091 | [-0.402, +0.255] | +0.120 | THIN (under 100) |
| ETH | M15 | FLAT/HIGH/WEEKEND | 15 | -0.236 | -0.444 | — | -0.162 | CANNOT SEPARATE |
| ETH | M15 | FLAT/LOW/WEEKDAY | 40 | -0.195 | -0.390 | [-0.708, -0.077] | -0.115 | THIN (under 100) |
| ETH | M15 | FLAT/LOW/WEEKEND | 12 | -0.181 | -0.554 | — | -0.160 | CANNOT SEPARATE |
| ETH | M15 | UP/HIGH/WEEKDAY | 50 | +0.262 | +0.107 | [-0.224, +0.418] | +0.319 | THIN (under 100) |
| ETH | M15 | UP/HIGH/WEEKEND | 28 | +0.098 | -0.187 | [-0.564, +0.214] | +0.208 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKDAY | 38 | -0.261 | -0.440 | [-0.751, -0.153] | -0.188 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKEND | 22 | -0.099 | -0.374 | [-0.723, -0.063] | +0.092 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 41 | -0.090 | -0.214 | [-0.483, +0.052] | -0.058 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKEND | 7 | -0.510 | -0.623 | — | -0.437 | CANNOT SEPARATE |
| ETH | H1 | DOWN/LOW/WEEKDAY | 4 | -0.163 | -0.352 | — | -0.203 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 46 | +0.054 | -0.096 | [-0.366, +0.185] | +0.129 | THIN (under 100) |
| ETH | H1 | FLAT/HIGH/WEEKEND | 4 | -0.338 | -0.444 | — | -0.136 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKDAY | 41 | -0.037 | -0.243 | [-0.523, +0.011] | +0.043 | THIN (under 100) |
| ETH | H1 | FLAT/LOW/WEEKEND | 1 | +0.813 | +0.438 | — | +0.798 | CANNOT SEPARATE |
| ETH | H1 | UP/HIGH/WEEKDAY | 55 | +0.230 | +0.079 | [-0.218, +0.380] | +0.284 | THIN (under 100) |
| ETH | H1 | UP/HIGH/WEEKEND | 2 | -0.565 | -0.695 | — | -0.588 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKDAY | 41 | +0.084 | -0.088 | [-0.393, +0.238] | +0.114 | THIN (under 100) |
| ETH | H1 | UP/LOW/WEEKEND | 6 | -0.285 | -0.429 | — | -0.074 | CANNOT SEPARATE |
| ETH | H4 | DOWN/HIGH/WEEKDAY | 5 | -0.042 | -0.108 | — | +0.017 | CANNOT SEPARATE |
| ETH | H4 | DOWN/HIGH/WEEKEND | 1 | +1.408 | +1.276 | — | +1.302 | CANNOT SEPARATE |
| ETH | H4 | DOWN/LOW/WEEKDAY | 1 | -1.000 | -1.072 | — | -0.942 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKDAY | 8 | +0.355 | +0.255 | — | +0.403 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKEND | 1 | -1.000 | -1.200 | — | -0.760 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKDAY | 3 | -0.478 | -0.560 | — | -0.480 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKEND | 1 | +0.176 | +0.033 | — | +0.075 | CANNOT SEPARATE |
| ETH | H4 | UP/HIGH/WEEKDAY | 7 | +0.126 | +0.021 | — | +0.260 | CANNOT SEPARATE |
| ETH | H4 | UP/HIGH/WEEKEND | 10 | +0.384 | +0.186 | — | +0.533 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKDAY | 10 | +0.136 | +0.004 | — | +0.145 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKEND | 12 | -0.014 | -0.200 | — | +0.193 | CANNOT SEPARATE |
| SOL | M1 | DOWN/HIGH/WEEKDAY | 38 | -0.225 | -0.361 | [-0.645, -0.156] | -0.147 | THIN (under 100) |
| SOL | M1 | DOWN/HIGH/WEEKEND | 7 | -0.589 | -0.713 | — | -0.283 | CANNOT SEPARATE |
| SOL | M1 | DOWN/LOW/WEEKDAY | 27 | -0.101 | -0.271 | [-0.749, +0.161] | +0.055 | THIN (under 100) |
| SOL | M1 | DOWN/LOW/WEEKEND | 7 | +0.164 | -0.005 | — | +0.372 | CANNOT SEPARATE |
| SOL | M1 | FLAT/HIGH/WEEKDAY | 17 | -0.034 | -0.175 | — | +0.107 | CANNOT SEPARATE |
| SOL | M1 | FLAT/HIGH/WEEKEND | 4 | -0.278 | -0.383 | — | +0.155 | CANNOT SEPARATE |
| SOL | M1 | FLAT/LOW/WEEKDAY | 38 | -0.176 | -0.372 | [-0.643, -0.117] | +0.061 | THIN (under 100) |
| SOL | M1 | FLAT/LOW/WEEKEND | 6 | -0.170 | -0.369 | — | +0.079 | CANNOT SEPARATE |
| SOL | M1 | UP/HIGH/WEEKDAY | 47 | +0.167 | +0.045 | [-0.282, +0.359] | +0.263 | THIN (under 100) |
| SOL | M1 | UP/HIGH/WEEKEND | 8 | +0.222 | +0.102 | — | +0.284 | CANNOT SEPARATE |
| SOL | M1 | UP/LOW/WEEKDAY | 105 | +0.041 | -0.140 | [-0.390, +0.089] | +0.238 | n >= 100 |
| SOL | M1 | UP/LOW/WEEKEND | 17 | +0.190 | +0.006 | — | +0.670 | CANNOT SEPARATE |
| SOL | M5 | DOWN/HIGH/WEEKDAY | 38 | -0.287 | -0.411 | [-0.671, -0.229] | -0.255 | THIN (under 100) |
| SOL | M5 | DOWN/HIGH/WEEKEND | 7 | -0.520 | -0.632 | — | -0.217 | CANNOT SEPARATE |
| SOL | M5 | DOWN/LOW/WEEKDAY | 27 | -0.093 | -0.251 | [-0.676, +0.124] | +0.010 | THIN (under 100) |
| SOL | M5 | DOWN/LOW/WEEKEND | 7 | +0.123 | -0.025 | — | +0.183 | CANNOT SEPARATE |
| SOL | M5 | FLAT/HIGH/WEEKDAY | 17 | +0.233 | +0.100 | — | +0.444 | CANNOT SEPARATE |
| SOL | M5 | FLAT/HIGH/WEEKEND | 4 | -0.274 | -0.366 | — | -0.000 | CANNOT SEPARATE |
| SOL | M5 | FLAT/LOW/WEEKDAY | 38 | -0.248 | -0.431 | [-0.677, -0.211] | -0.176 | THIN (under 100) |
| SOL | M5 | FLAT/LOW/WEEKEND | 6 | +0.027 | -0.153 | — | +0.423 | CANNOT SEPARATE |
| SOL | M5 | UP/HIGH/WEEKDAY | 47 | +0.072 | -0.042 | [-0.409, +0.315] | +0.158 | THIN (under 100) |
| SOL | M5 | UP/HIGH/WEEKEND | 8 | +0.170 | +0.055 | — | +0.092 | CANNOT SEPARATE |
| SOL | M5 | UP/LOW/WEEKDAY | 103 | +0.028 | -0.137 | [-0.373, +0.064] | +0.104 | n >= 100 |
| SOL | M5 | UP/LOW/WEEKEND | 17 | +0.127 | -0.053 | — | +0.181 | CANNOT SEPARATE |
| SOL | M15 | DOWN/HIGH/WEEKDAY | 37 | -0.282 | -0.403 | [-0.646, -0.198] | -0.237 | THIN (under 100) |
| SOL | M15 | DOWN/HIGH/WEEKEND | 6 | -0.510 | -0.614 | — | -0.380 | CANNOT SEPARATE |
| SOL | M15 | DOWN/LOW/WEEKDAY | 25 | -0.026 | -0.167 | [-0.564, +0.173] | +0.045 | THIN (under 100) |
| SOL | M15 | DOWN/LOW/WEEKEND | 7 | +0.339 | +0.205 | — | +0.491 | CANNOT SEPARATE |
| SOL | M15 | FLAT/HIGH/WEEKDAY | 17 | +0.005 | -0.118 | — | +0.108 | CANNOT SEPARATE |
| SOL | M15 | FLAT/HIGH/WEEKEND | 4 | -0.330 | -0.416 | — | -0.107 | CANNOT SEPARATE |
| SOL | M15 | FLAT/LOW/WEEKDAY | 38 | -0.229 | -0.402 | [-0.650, -0.166] | -0.144 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKEND | 6 | +0.241 | +0.085 | — | +0.341 | CANNOT SEPARATE |
| SOL | M15 | UP/HIGH/WEEKDAY | 46 | +0.133 | +0.030 | [-0.320, +0.349] | +0.199 | THIN (under 100) |
| SOL | M15 | UP/HIGH/WEEKEND | 8 | +0.172 | +0.058 | — | +0.409 | CANNOT SEPARATE |
| SOL | M15 | UP/LOW/WEEKDAY | 101 | +0.008 | -0.142 | [-0.365, +0.062] | +0.089 | n >= 100 |
| SOL | M15 | UP/LOW/WEEKEND | 16 | +0.018 | -0.140 | — | +0.142 | CANNOT SEPARATE |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 33 | -0.134 | -0.247 | [-0.509, +0.008] | -0.115 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKEND | 5 | -0.545 | -0.641 | — | -0.309 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKDAY | 19 | -0.018 | -0.128 | — | -0.040 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKEND | 4 | +0.064 | -0.067 | — | +0.096 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 16 | -0.137 | -0.241 | — | -0.130 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKEND | 3 | -0.471 | -0.566 | — | -0.421 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKDAY | 27 | -0.246 | -0.396 | [-0.732, -0.064] | -0.240 | THIN (under 100) |
| SOL | H1 | FLAT/LOW/WEEKEND | 6 | +0.150 | +0.035 | — | +0.187 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKDAY | 40 | +0.121 | +0.030 | [-0.250, +0.345] | +0.134 | THIN (under 100) |
| SOL | H1 | UP/HIGH/WEEKEND | 7 | +0.137 | +0.047 | — | +0.305 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKDAY | 93 | -0.021 | -0.154 | [-0.359, +0.028] | -0.032 | THIN (under 100) |
| SOL | H1 | UP/LOW/WEEKEND | 12 | +0.113 | -0.023 | — | +0.210 | CANNOT SEPARATE |
| SOL | H4 | DOWN/HIGH/WEEKDAY | 5 | -0.011 | -0.082 | — | -0.153 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKDAY | 3 | -0.083 | -0.135 | — | -0.063 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKEND | 1 | -0.360 | -0.429 | — | -0.336 | CANNOT SEPARATE |
| SOL | H4 | FLAT/HIGH/WEEKDAY | 5 | -0.720 | -0.785 | — | -0.822 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKDAY | 3 | +0.451 | +0.288 | — | +0.352 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKEND | 2 | -0.422 | -0.507 | — | -0.425 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKDAY | 8 | -0.165 | -0.242 | — | -0.085 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKEND | 2 | +1.221 | +1.138 | — | +1.247 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKDAY | 20 | -0.252 | -0.364 | [-0.699, -0.049] | -0.210 | THIN (under 100) |
| SOL | H4 | UP/LOW/WEEKEND | 7 | -0.207 | -0.322 | — | +0.011 | CANNOT SEPARATE |

## 6. Known limits

- One plan a day at most, so n is small: about 1,090 days in TRAIN and 730 in VALIDATE before any day without a signal is taken off. On H4 the day has six bars and only its first two can make a plan.
- The stop is a quarter of ADR beyond the extreme and TP2 half an ADR back: reward to risk depends on where the bar closed, and is below 1 when it closed far from the extreme.
- The random twin has the same distances and the same number of bars left, but NOT the same hour of day and NOT the condition "the day's range is full".
- The Terminal's forecast uses the broker's day; this is the UTC day, so no result here says anything about the MT5 version.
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

| asset | tf | `adr_days` | n (VALIDATE) | verdict | flag | why | gross R: real vs random twins (diagnostic) |
|---|---|---|---|---|---|---|---|
| BTC | M1 | split | 304 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0 | not different from the twins' (+0.036 [-0.065, +0.139]) |
| BTC | M5 | split | 302 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0 | not different from the twins' (+0.009 [-0.088, +0.111]) |
| BTC | M15 | split | 293 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0 | not different from the twins' (+0.017 [-0.087, +0.120]) |
| BTC | H1 | all | 257 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.079 [-0.197, +0.040]) |
| BTC | H4 | split | 53 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.069 [-0.193, +0.354]) |
| ETH | M1 | split | 306 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0 | not different from the twins' (+0.032 [-0.096, +0.162]) |
| ETH | M5 | split | 305 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0 | not different from the twins' (+0.017 [-0.112, +0.138]) |
| ETH | M15 | split | 298 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.065 [-0.181, +0.047]) |
| ETH | H1 | all | 248 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.045 [-0.070, +0.151]) |
| ETH | H4 | split | 59 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.175 [-0.107, +0.456]) |
| SOL | M1 | all | 321 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0 | not different from the twins' (-0.032 [-0.159, +0.099]) |
| SOL | M5 | all | 319 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.048 [-0.171, +0.070]) |
| SOL | M15 | all | 311 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.008 [-0.123, +0.105]) |
| SOL | H1 | all | 265 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.055 [-0.166, +0.054]) |
| SOL | H4 | all | 56 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.156 [-0.393, +0.084]) |

Chance alone at 5 % over 15 combinations: about 0.75 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
