# Forecast: the fade of a full average daily range (plan 5.10) — P1 offline report — USD-M PERPETUAL

Generated 2026-12-26T17:34:21Z · version `p1-forecast-perp-v1` · run wall-clock 8.4 s · market PERP · venue Binance · source data.binance.vision USD-M futures 1m klines + fundingRate.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/forecast_perp.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 15 asset x timeframe combinations the PROVISIONAL verdicts are: NOT ROBUST: 15. See section 7.

## 2. Required data source

Binance USD-M PERPETUAL 1m klines and the funding-rate history, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance's USD-M perpetual's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

Ported from the SignalMesh Terminal `forecast.py` (daily-forecast-v1's own fade rule, commit ae89d33) with the UTC day in place of the broker's MT5 day; a test compares the port with the Terminal's `fade_scenarios` day by day.

- **ADR:** the mean high − low of the last 14 completed UTC days before the day (daily bars from the 1m bars that exist; a day with no minute at all breaks the average: no forecast, never a shorter mean).
- **The scored part:** on the first closed bar of the study timeframe on which the UTC day's range reaches ADR, FADE the extreme that bar made (a new high = SELL, a new low = BUY; both in one bar: by the bar's colour). Entry = that bar's close; stop 0.25 ADR beyond the day's extreme; TP1 0.25 ADR and TP2 0.5 ADR back; the plan ends with the UTC day; it needs 4 or more bars left; at most one a day.
- **Not ported (declared):** the snap of top / bottom to a 4h swing or yesterday's extreme and the rotation ranking are DISPLAY parts with no entry; they are not scored here.
- **Entry judged here:** a MARKET fill at the OPEN of the first 1m bar after that bar closed.
- **Tested family (both declared in plan 5.10 before any result):** `all` = every day together (start value); `split` = weekdays and weekend days averaged apart (the last 14 completed days of the day's own kind).

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL| − funding; cost = fee in (2 bps maker for a limit, 5 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `adr_days` | why |
|---|---|---|---|
| BTC | M1 | split | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 5.17 |
| BTC | M5 | split | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.96 |
| BTC | M15 | split | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.45 |
| BTC | H1 | all | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | H4 | all | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | M1 | split | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.93 |
| ETH | M5 | split | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.09 |
| ETH | M15 | all | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | H1 | all | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | H4 | split | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.33 |
| SOL | M1 | all | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.90 |
| SOL | M5 | all | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.62 |
| SOL | M15 | all | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.92 |
| SOL | H1 | all | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.36 |
| SOL | H4 | all | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 2 (all, split); combinations (asset x timeframe) tested: 15; variant runs in total: 30. If nothing here had any edge, a 5 % test over 15 combinations would still pass about **0.75** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | all | 418 | 0 | 43.3 % | -0.060 [-0.144, +0.025] | -0.182 [-0.270, -0.096] | -0.304 [-0.396, -0.217] | -0.407 | +0.225 [+0.130, +0.321] | +4.16 |
| BTC | M1 | split **selected** | 412 | 0 | 46.8 % | -0.016 [-0.123, +0.089] | -0.140 [-0.245, -0.042] | -0.264 [-0.371, -0.158] | -0.430 | +0.290 [+0.185, +0.403] | +5.17 |
| BTC | M5 | all | 412 | 0 | 43.2 % | -0.092 [-0.173, -0.011] | -0.202 [-0.284, -0.121] | -0.312 [-0.395, -0.225] | -0.213 | +0.011 [-0.081, +0.098] | +0.23 |
| BTC | M5 | split **selected** | 405 | 0 | 45.9 % | -0.021 [-0.115, +0.068] | -0.130 [-0.225, -0.042] | -0.240 [-0.333, -0.149] | -0.233 | +0.102 [+0.006, +0.201] | +1.96 |
| BTC | M15 | all | 404 | 1 | 41.6 % | -0.101 [-0.186, -0.015] | -0.205 [-0.286, -0.119] | -0.308 [-0.402, -0.219] | -0.170 | -0.035 [-0.123, +0.049] | -0.73 |
| BTC | M15 | split **selected** | 396 | 1 | 45.2 % | -0.060 [-0.141, +0.023] | -0.160 [-0.247, -0.075] | -0.260 [-0.345, -0.176] | -0.182 | +0.022 [-0.064, +0.102] | +0.45 |
| BTC | H1 | all **selected** | 349 | 0 | 48.4 % | -0.119 [-0.201, -0.036] | -0.211 [-0.295, -0.131] | -0.305 [-0.391, -0.221] | -0.136 | -0.075 [-0.160, +0.011] | -1.50 |
| BTC | H1 | split | 342 | 0 | 50.9 % | -0.078 [-0.175, +0.016] | -0.170 [-0.267, -0.072] | -0.262 [-0.357, -0.164] | -0.144 | -0.026 [-0.120, +0.073] | -0.52 |
| BTC | H4 | all **selected** | 77 | 0 | 62.3 % | -0.081 [-0.275, +0.114] | -0.144 [-0.328, +0.047] | -0.209 [-0.394, -0.016] | -0.082 | -0.062 [-0.258, +0.144] | -0.58 |
| BTC | H4 | split | 81 | 0 | 65.4 % | -0.022 [-0.209, +0.159] | -0.091 [-0.284, +0.098] | -0.160 [-0.355, +0.030] | -0.081 | -0.010 [-0.225, +0.195] | -0.09 |
| ETH | M1 | all | 425 | 0 | 37.6 % | -0.185 [-0.270, -0.091] | -0.281 [-0.373, -0.192] | -0.379 [-0.466, -0.293] | -0.295 | +0.014 [-0.086, +0.118] | +0.26 |
| ETH | M1 | split **selected** | 425 | 1 | 41.4 % | -0.106 [-0.193, -0.014] | -0.201 [-0.288, -0.110] | -0.298 [-0.393, -0.212] | -0.305 | +0.104 [+0.017, +0.192] | +1.93 |
| ETH | M5 | all | 420 | 0 | 39.5 % | -0.165 [-0.252, -0.077] | -0.253 [-0.341, -0.165] | -0.343 [-0.427, -0.255] | -0.187 | -0.066 [-0.156, +0.019] | -1.34 |
| ETH | M5 | split **selected** | 420 | 1 | 41.4 % | -0.093 [-0.186, +0.006] | -0.179 [-0.271, -0.085] | -0.267 [-0.362, -0.171] | -0.183 | +0.005 [-0.096, +0.105] | +0.09 |
| ETH | M15 | all **selected** | 409 | 0 | 42.1 % | -0.179 [-0.258, -0.095] | -0.261 [-0.344, -0.178] | -0.344 [-0.427, -0.264] | -0.147 | -0.114 [-0.206, -0.023] | -2.54 |
| ETH | M15 | split | 410 | 1 | 43.7 % | -0.107 [-0.200, -0.005] | -0.188 [-0.284, -0.094] | -0.270 [-0.363, -0.172] | -0.132 | -0.056 [-0.155, +0.044] | -1.11 |
| ETH | H1 | all **selected** | 345 | 0 | 44.3 % | -0.184 [-0.274, -0.091] | -0.257 [-0.345, -0.163] | -0.333 [-0.425, -0.241] | -0.104 | -0.153 [-0.248, -0.061] | -3.12 |
| ETH | H1 | split | 343 | 0 | 49.6 % | -0.091 [-0.176, -0.003] | -0.163 [-0.245, -0.074] | -0.237 [-0.324, -0.151] | -0.102 | -0.061 [-0.153, +0.031] | -1.16 |
| ETH | H4 | all | 68 | 0 | 58.8 % | -0.111 [-0.299, +0.095] | -0.166 [-0.359, +0.042] | -0.223 [-0.406, -0.023] | -0.114 | -0.052 [-0.258, +0.168] | -0.46 |
| ETH | H4 | split **selected** | 73 | 0 | 65.8 % | -0.007 [-0.188, +0.194] | -0.057 [-0.234, +0.148] | -0.109 [-0.286, +0.083] | -0.093 | +0.036 [-0.155, +0.229] | +0.33 |
| SOL | M1 | all **selected** | 423 | 0 | 45.9 % | +0.026 [-0.071, +0.128] | -0.046 [-0.149, +0.060] | -0.118 [-0.220, -0.018] | -0.153 | +0.107 [-0.001, +0.211] | +1.90 |
| SOL | M1 | split | 414 | 0 | 47.3 % | -0.019 [-0.123, +0.086] | -0.092 [-0.198, +0.014] | -0.167 [-0.270, -0.055] | -0.156 | +0.064 [-0.045, +0.166] | +1.07 |
| SOL | M5 | all **selected** | 415 | 0 | 48.0 % | +0.001 [-0.100, +0.103] | -0.065 [-0.159, +0.033] | -0.132 [-0.231, -0.031] | -0.099 | +0.034 [-0.059, +0.132] | +0.62 |
| SOL | M5 | split | 413 | 0 | 47.7 % | -0.070 [-0.167, +0.034] | -0.138 [-0.239, -0.036] | -0.207 [-0.308, -0.106] | -0.114 | -0.024 [-0.127, +0.080] | -0.45 |
| SOL | M15 | all **selected** | 406 | 0 | 50.5 % | +0.057 [-0.036, +0.149] | -0.004 [-0.102, +0.092] | -0.066 [-0.166, +0.031] | -0.109 | +0.105 [+0.003, +0.210] | +1.92 |
| SOL | M15 | split | 408 | 0 | 52.5 % | -0.017 [-0.123, +0.081] | -0.080 [-0.183, +0.025] | -0.144 [-0.246, -0.043] | -0.059 | -0.021 [-0.126, +0.084] | -0.40 |
| SOL | H1 | all **selected** | 338 | 0 | 55.3 % | +0.035 [-0.061, +0.130] | -0.017 [-0.109, +0.078] | -0.070 [-0.176, +0.027] | -0.036 | +0.019 [-0.077, +0.121] | +0.36 |
| SOL | H1 | split | 336 | 0 | 55.1 % | -0.060 [-0.166, +0.037] | -0.115 [-0.214, -0.013] | -0.171 [-0.271, -0.075] | -0.079 | -0.036 [-0.145, +0.064] | -0.65 |
| SOL | H4 | all **selected** | 94 | 0 | 66.0 % | -0.058 [-0.263, +0.153] | -0.094 [-0.307, +0.106] | -0.134 [-0.343, +0.081] | -0.049 | -0.046 [-0.248, +0.159] | -0.45 |
| SOL | H4 | split | 115 | 0 | 59.1 % | -0.235 [-0.408, -0.071] | -0.275 [-0.460, -0.107] | -0.318 [-0.500, -0.146] | -0.034 | -0.241 [-0.441, -0.055] | -2.66 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | split | 304 | 0 | 51.0 % | +0.020 [-0.080, +0.127] | -0.158 [-0.262, -0.055] | -0.337 [-0.437, -0.231] | -0.564 | +0.406 [+0.282, +0.529] | +5.90 |
| BTC | M5 | split | 303 | 0 | 50.5 % | +0.013 [-0.087, +0.116] | -0.152 [-0.251, -0.045] | -0.318 [-0.421, -0.220] | -0.329 | +0.177 [+0.071, +0.284] | +2.85 |
| BTC | M15 | split | 293 | 0 | 50.9 % | -0.023 [-0.124, +0.087] | -0.172 [-0.274, -0.064] | -0.321 [-0.427, -0.212] | -0.247 | +0.076 [-0.039, +0.188] | +1.22 |
| BTC | H1 | all | 254 | 0 | 46.9 % | -0.132 [-0.234, -0.030] | -0.257 [-0.357, -0.155] | -0.382 [-0.483, -0.283] | -0.155 | -0.102 [-0.209, +0.008] | -1.70 |
| BTC | H4 | all | 48 | 0 | 54.2 % | -0.190 [-0.458, +0.093] | -0.279 [-0.570, -0.006] | -0.371 [-0.643, -0.083] | -0.124 | -0.156 [-0.423, +0.112] | -1.19 |
| ETH | M1 | split | 308 | 0 | 43.5 % | -0.018 [-0.145, +0.105] | -0.145 [-0.267, -0.010] | -0.271 [-0.399, -0.150] | -0.363 | +0.218 [+0.084, +0.352] | +3.31 |
| ETH | M5 | split | 306 | 0 | 44.8 % | -0.037 [-0.160, +0.082] | -0.151 [-0.275, -0.031] | -0.267 [-0.395, -0.142] | -0.212 | +0.061 [-0.061, +0.184] | +0.98 |
| ETH | M15 | all | 290 | 0 | 43.4 % | -0.074 [-0.182, +0.033] | -0.172 [-0.281, -0.068] | -0.269 [-0.383, -0.163] | -0.140 | -0.031 [-0.141, +0.080] | -0.52 |
| ETH | H1 | all | 247 | 0 | 49.4 % | +0.006 [-0.106, +0.122] | -0.083 [-0.195, +0.029] | -0.172 [-0.285, -0.060] | -0.119 | +0.036 [-0.089, +0.153] | +0.56 |
| ETH | H4 | split | 57 | 0 | 66.7 % | +0.158 [-0.104, +0.453] | +0.084 [-0.194, +0.362] | +0.008 [-0.265, +0.309] | -0.079 | +0.162 [-0.103, +0.450] | +1.28 |
| SOL | M1 | all | 318 | 1 | 45.3 % | -0.053 [-0.180, +0.069] | -0.151 [-0.279, -0.029] | -0.249 [-0.374, -0.126] | -0.210 | +0.059 [-0.070, +0.190] | +0.91 |
| SOL | M5 | all | 318 | 0 | 45.9 % | -0.094 [-0.212, +0.029] | -0.184 [-0.299, -0.062] | -0.275 [-0.400, -0.155] | -0.158 | -0.026 [-0.149, +0.104] | -0.44 |
| SOL | M15 | all | 311 | 0 | 48.6 % | -0.053 [-0.158, +0.059] | -0.136 [-0.248, -0.028] | -0.219 [-0.332, -0.111] | -0.128 | -0.008 [-0.109, +0.099] | -0.15 |
| SOL | H1 | all | 265 | 0 | 51.7 % | -0.082 [-0.190, +0.016] | -0.154 [-0.263, -0.050] | -0.226 [-0.327, -0.125] | -0.098 | -0.056 [-0.151, +0.039] | -0.95 |
| SOL | H4 | all | 55 | 0 | 65.5 % | -0.136 [-0.360, +0.114] | -0.189 [-0.416, +0.053] | -0.244 [-0.470, +0.005] | -0.043 | -0.146 [-0.382, +0.105] | -1.10 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 412 | 0 | 0 | 0 | 188 | 98 | 126 | 0 | 0 | 0.114 | 6.24 |
| BTC | M1 | VALIDATE | 304 | 0 | 0 | 0 | 143 | 69 | 92 | 0 | 0 | 0.160 | 6.61 |
| BTC | M5 | TRAIN | 405 | 0 | 0 | 0 | 168 | 101 | 136 | 0 | 0 | 0.102 | 3.96 |
| BTC | M5 | VALIDATE | 303 | 0 | 0 | 0 | 134 | 72 | 97 | 0 | 0 | 0.151 | 3.87 |
| BTC | M15 | TRAIN | 397 | 0 | 0 | 1 | 156 | 95 | 145 | 0 | 0 | 0.092 | 2.88 |
| BTC | M15 | VALIDATE | 293 | 0 | 0 | 0 | 126 | 71 | 96 | 0 | 0 | 0.134 | 2.84 |
| BTC | H1 | TRAIN | 349 | 0 | 0 | 0 | 141 | 77 | 131 | 0 | 0 | 0.085 | 1.80 |
| BTC | H1 | VALIDATE | 254 | 0 | 0 | 0 | 116 | 56 | 82 | 0 | 0 | 0.119 | 1.80 |
| BTC | H4 | TRAIN | 77 | 0 | 0 | 0 | 33 | 32 | 12 | 0 | 0 | 0.055 | 1.26 |
| BTC | H4 | VALIDATE | 48 | 0 | 0 | 0 | 25 | 20 | 3 | 0 | 0 | 0.078 | 1.25 |
| ETH | M1 | TRAIN | 426 | 0 | 0 | 1 | 209 | 89 | 127 | 0 | 0 | 0.091 | 6.45 |
| ETH | M1 | VALIDATE | 308 | 0 | 0 | 0 | 149 | 68 | 91 | 0 | 0 | 0.114 | 6.25 |
| ETH | M5 | TRAIN | 421 | 0 | 0 | 1 | 191 | 95 | 134 | 0 | 0 | 0.080 | 3.83 |
| ETH | M5 | VALIDATE | 306 | 0 | 0 | 0 | 144 | 68 | 94 | 0 | 0 | 0.103 | 3.97 |
| ETH | M15 | TRAIN | 409 | 0 | 0 | 0 | 187 | 71 | 151 | 0 | 0 | 0.077 | 2.78 |
| ETH | M15 | VALIDATE | 290 | 0 | 0 | 0 | 128 | 66 | 96 | 0 | 0 | 0.093 | 2.73 |
| ETH | H1 | TRAIN | 345 | 0 | 0 | 0 | 157 | 67 | 121 | 0 | 0 | 0.070 | 1.68 |
| ETH | H1 | VALIDATE | 247 | 0 | 0 | 0 | 100 | 66 | 81 | 0 | 0 | 0.085 | 1.68 |
| ETH | H4 | TRAIN | 73 | 0 | 0 | 0 | 31 | 34 | 8 | 0 | 0 | 0.045 | 1.03 |
| ETH | H4 | VALIDATE | 57 | 0 | 0 | 0 | 19 | 28 | 10 | 0 | 0 | 0.071 | 0.88 |
| SOL | M1 | TRAIN | 423 | 0 | 0 | 0 | 200 | 99 | 124 | 0 | 0 | 0.070 | 6.64 |
| SOL | M1 | VALIDATE | 319 | 0 | 0 | 1 | 150 | 65 | 103 | 0 | 0 | 0.096 | 6.57 |
| SOL | M5 | TRAIN | 415 | 0 | 0 | 0 | 190 | 97 | 128 | 0 | 0 | 0.063 | 3.69 |
| SOL | M5 | VALIDATE | 318 | 0 | 0 | 0 | 144 | 60 | 114 | 0 | 0 | 0.087 | 3.84 |
| SOL | M15 | TRAIN | 406 | 0 | 0 | 0 | 166 | 110 | 130 | 0 | 0 | 0.058 | 2.54 |
| SOL | M15 | VALIDATE | 311 | 0 | 0 | 0 | 130 | 66 | 115 | 0 | 0 | 0.080 | 2.60 |
| SOL | H1 | TRAIN | 338 | 0 | 0 | 0 | 132 | 105 | 101 | 0 | 0 | 0.048 | 1.57 |
| SOL | H1 | VALIDATE | 265 | 0 | 0 | 0 | 110 | 59 | 96 | 0 | 0 | 0.070 | 1.60 |
| SOL | H4 | TRAIN | 94 | 0 | 0 | 0 | 45 | 39 | 10 | 0 | 0 | 0.037 | 0.96 |
| SOL | H4 | VALIDATE | 55 | 0 | 0 | 0 | 27 | 19 | 9 | 0 | 0 | 0.044 | 0.96 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | 412 | 0 | 0 | -0.016 | -0.016 | -0.016 | -0.140 | -0.140 | -0.140 |
| BTC | M1 | VALIDATE | 304 | 0 | 0 | +0.020 | +0.020 | +0.020 | -0.158 | -0.158 | -0.158 |
| BTC | M5 | TRAIN | 405 | 0 | 0 | -0.021 | -0.021 | -0.021 | -0.130 | -0.130 | -0.130 |
| BTC | M5 | VALIDATE | 303 | 0 | 0 | +0.013 | +0.013 | +0.013 | -0.152 | -0.152 | -0.152 |
| BTC | M15 | TRAIN | 396 | 1 | 0 | -0.060 | -0.060 | -0.062 | -0.160 | -0.160 | -0.162 |
| BTC | M15 | VALIDATE | 293 | 0 | 0 | -0.023 | -0.023 | -0.023 | -0.172 | -0.172 | -0.172 |
| BTC | H1 | TRAIN | 349 | 0 | 0 | -0.119 | -0.119 | -0.119 | -0.211 | -0.211 | -0.211 |
| BTC | H1 | VALIDATE | 254 | 0 | 0 | -0.132 | -0.132 | -0.132 | -0.257 | -0.257 | -0.257 |
| BTC | H4 | TRAIN | 77 | 0 | 0 | -0.081 | -0.081 | -0.081 | -0.144 | -0.144 | -0.144 |
| BTC | H4 | VALIDATE | 48 | 0 | 0 | -0.190 | -0.190 | -0.190 | -0.279 | -0.279 | -0.279 |
| ETH | M1 | TRAIN | 425 | 1 | 1 | -0.106 | -0.108 | -0.108 | -0.201 | -0.203 | -0.203 |
| ETH | M1 | VALIDATE | 308 | 0 | 0 | -0.018 | -0.018 | -0.018 | -0.145 | -0.145 | -0.145 |
| ETH | M5 | TRAIN | 420 | 1 | 1 | -0.093 | -0.095 | -0.095 | -0.179 | -0.181 | -0.181 |
| ETH | M5 | VALIDATE | 306 | 0 | 0 | -0.037 | -0.037 | -0.037 | -0.151 | -0.151 | -0.151 |
| ETH | M15 | TRAIN | 409 | 0 | 0 | -0.179 | -0.179 | -0.179 | -0.261 | -0.261 | -0.261 |
| ETH | M15 | VALIDATE | 290 | 0 | 0 | -0.074 | -0.074 | -0.074 | -0.172 | -0.172 | -0.172 |
| ETH | H1 | TRAIN | 345 | 0 | 0 | -0.184 | -0.184 | -0.184 | -0.257 | -0.257 | -0.257 |
| ETH | H1 | VALIDATE | 247 | 0 | 0 | +0.006 | +0.006 | +0.006 | -0.083 | -0.083 | -0.083 |
| ETH | H4 | TRAIN | 73 | 0 | 0 | -0.007 | -0.007 | -0.007 | -0.057 | -0.057 | -0.057 |
| ETH | H4 | VALIDATE | 57 | 0 | 0 | +0.158 | +0.158 | +0.158 | +0.084 | +0.084 | +0.084 |
| SOL | M1 | TRAIN | 423 | 0 | 0 | +0.026 | +0.026 | +0.026 | -0.046 | -0.046 | -0.046 |
| SOL | M1 | VALIDATE | 318 | 1 | 1 | -0.053 | -0.056 | -0.056 | -0.151 | -0.154 | -0.154 |
| SOL | M5 | TRAIN | 415 | 0 | 0 | +0.001 | +0.001 | +0.001 | -0.065 | -0.065 | -0.065 |
| SOL | M5 | VALIDATE | 318 | 0 | 0 | -0.094 | -0.094 | -0.094 | -0.184 | -0.184 | -0.184 |
| SOL | M15 | TRAIN | 406 | 0 | 0 | +0.057 | +0.057 | +0.057 | -0.004 | -0.004 | -0.004 |
| SOL | M15 | VALIDATE | 311 | 0 | 0 | -0.053 | -0.053 | -0.053 | -0.136 | -0.136 | -0.136 |
| SOL | H1 | TRAIN | 338 | 0 | 0 | +0.035 | +0.035 | +0.035 | -0.017 | -0.017 | -0.017 |
| SOL | H1 | VALIDATE | 265 | 0 | 0 | -0.082 | -0.082 | -0.082 | -0.154 | -0.154 | -0.154 |
| SOL | H4 | TRAIN | 94 | 0 | 0 | -0.058 | -0.058 | -0.058 | -0.094 | -0.094 | -0.094 |
| SOL | H4 | VALIDATE | 55 | 0 | 0 | -0.136 | -0.136 | -0.136 | -0.189 | -0.189 | -0.189 |

### 5.3f Funding (selected variant): the holding cost inside net R

| asset | tf | segment | mean funding in R (+ = paid) | settlements per trade | trades that met a settlement |
|---|---|---|---|---|---|
| BTC | M1 | TRAIN | +0.0001 | 0.31 | 27.7 % |
| BTC | M1 | VALIDATE | -0.0014 | 0.33 | 30.6 % |
| BTC | M5 | TRAIN | -0.0002 | 0.35 | 31.4 % |
| BTC | M5 | VALIDATE | -0.0012 | 0.35 | 32.3 % |
| BTC | M15 | TRAIN | -0.0000 | 0.38 | 33.6 % |
| BTC | M15 | VALIDATE | -0.0011 | 0.39 | 34.5 % |
| BTC | H1 | TRAIN | -0.0011 | 0.45 | 38.7 % |
| BTC | H1 | VALIDATE | -0.0006 | 0.33 | 29.5 % |
| BTC | H4 | TRAIN | -0.0016 | 0.79 | 67.5 % |
| BTC | H4 | VALIDATE | -0.0016 | 0.65 | 54.2 % |
| ETH | M1 | TRAIN | -0.0025 | 0.31 | 28.5 % |
| ETH | M1 | VALIDATE | -0.0004 | 0.32 | 29.9 % |
| ETH | M5 | TRAIN | -0.0024 | 0.33 | 30.7 % |
| ETH | M5 | VALIDATE | -0.0005 | 0.34 | 31.4 % |
| ETH | M15 | TRAIN | -0.0025 | 0.39 | 33.7 % |
| ETH | M15 | VALIDATE | -0.0006 | 0.33 | 31.4 % |
| ETH | H1 | TRAIN | -0.0032 | 0.45 | 38.8 % |
| ETH | H1 | VALIDATE | -0.0003 | 0.34 | 31.2 % |
| ETH | H4 | TRAIN | -0.0018 | 0.60 | 49.3 % |
| ETH | H4 | VALIDATE | -0.0005 | 0.68 | 56.1 % |
| SOL | M1 | TRAIN | -0.0006 | 0.27 | 26.7 % |
| SOL | M1 | VALIDATE | -0.0004 | 0.36 | 34.3 % |
| SOL | M5 | TRAIN | -0.0007 | 0.30 | 28.7 % |
| SOL | M5 | VALIDATE | -0.0007 | 0.37 | 34.3 % |
| SOL | M15 | TRAIN | -0.0010 | 0.35 | 32.3 % |
| SOL | M15 | VALIDATE | -0.0007 | 0.38 | 35.4 % |
| SOL | H1 | TRAIN | -0.0019 | 0.40 | 36.1 % |
| SOL | H1 | VALIDATE | -0.0005 | 0.39 | 36.2 % |
| SOL | H4 | TRAIN | -0.0036 | 0.55 | 45.7 % |
| SOL | H4 | VALIDATE | -0.0020 | 0.58 | 49.1 % |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | M1 | TRAIN | -0.016 | -0.004 | -0.012 [-0.120, +0.094] | +0.124 | +0.426 |
| BTC | M1 | VALIDATE | +0.020 | +0.006 | +0.014 [-0.105, +0.129] | +0.178 | +0.569 |
| BTC | M5 | TRAIN | -0.021 | -0.003 | -0.018 [-0.109, +0.080] | +0.109 | +0.230 |
| BTC | M5 | VALIDATE | +0.013 | -0.009 | +0.022 [-0.077, +0.128] | +0.165 | +0.319 |
| BTC | M15 | TRAIN | -0.060 | -0.017 | -0.042 [-0.121, +0.041] | +0.100 | +0.165 |
| BTC | M15 | VALIDATE | -0.023 | -0.018 | -0.005 [-0.118, +0.102] | +0.149 | +0.230 |
| BTC | H1 | TRAIN | -0.119 | -0.020 | -0.099 [-0.186, -0.010] | +0.092 | +0.116 |
| BTC | H1 | VALIDATE | -0.132 | -0.005 | -0.128 [-0.237, -0.026] | +0.124 | +0.150 |
| BTC | H4 | TRAIN | -0.081 | -0.007 | -0.074 [-0.256, +0.127] | +0.063 | +0.075 |
| BTC | H4 | VALIDATE | -0.190 | -0.022 | -0.168 [-0.442, +0.109] | +0.090 | +0.102 |
| ETH | M1 | TRAIN | -0.106 | +0.001 | -0.107 [-0.198, -0.014] | +0.095 | +0.306 |
| ETH | M1 | VALIDATE | -0.018 | -0.015 | -0.003 [-0.131, +0.127] | +0.126 | +0.348 |
| ETH | M5 | TRAIN | -0.093 | -0.007 | -0.086 [-0.187, +0.015] | +0.086 | +0.176 |
| ETH | M5 | VALIDATE | -0.037 | -0.005 | -0.032 [-0.153, +0.088] | +0.115 | +0.207 |
| ETH | M15 | TRAIN | -0.179 | -0.021 | -0.159 [-0.250, -0.077] | +0.081 | +0.126 |
| ETH | M15 | VALIDATE | -0.074 | +0.002 | -0.076 [-0.190, +0.032] | +0.097 | +0.142 |
| ETH | H1 | TRAIN | -0.184 | -0.010 | -0.174 [-0.265, -0.083] | +0.073 | +0.094 |
| ETH | H1 | VALIDATE | +0.006 | -0.010 | +0.016 [-0.104, +0.138] | +0.089 | +0.109 |
| ETH | H4 | TRAIN | -0.007 | -0.020 | +0.013 [-0.164, +0.207] | +0.050 | +0.073 |
| ETH | H4 | VALIDATE | +0.158 | +0.019 | +0.140 [-0.140, +0.429] | +0.075 | +0.097 |
| SOL | M1 | TRAIN | +0.026 | +0.016 | +0.010 [-0.095, +0.115] | +0.072 | +0.169 |
| SOL | M1 | VALIDATE | -0.053 | +0.002 | -0.054 [-0.186, +0.078] | +0.098 | +0.211 |
| SOL | M5 | TRAIN | +0.001 | +0.016 | -0.015 [-0.109, +0.083] | +0.066 | +0.115 |
| SOL | M5 | VALIDATE | -0.094 | -0.013 | -0.080 [-0.203, +0.039] | +0.091 | +0.145 |
| SOL | M15 | TRAIN | +0.057 | -0.016 | +0.072 [-0.030, +0.179] | +0.061 | +0.093 |
| SOL | M15 | VALIDATE | -0.053 | -0.012 | -0.041 [-0.142, +0.062] | +0.083 | +0.115 |
| SOL | H1 | TRAIN | +0.035 | +0.033 | +0.001 [-0.094, +0.100] | +0.051 | +0.069 |
| SOL | H1 | VALIDATE | -0.082 | -0.011 | -0.071 [-0.173, +0.025] | +0.071 | +0.087 |
| SOL | H4 | TRAIN | -0.058 | -0.001 | -0.057 [-0.258, +0.146] | +0.036 | +0.048 |
| SOL | H4 | VALIDATE | -0.136 | +0.022 | -0.158 [-0.392, +0.098] | +0.053 | +0.065 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ |
|---|---|---|---|---|---|
| BTC | M1 | 30000 | 5000 | 1 | 0 |
| BTC | M5 | 30000 | 5000 | 44 | 0 |
| BTC | M15 | 30000 | 5000 | 125 | 0 |
| BTC | H1 | 13140 | 5000 | 172 | 0 |
| BTC | H4 | 3285 | 3285 | 41 | 0 |
| ETH | M1 | 30000 | 5000 | 1 | 0 |
| ETH | M5 | 30000 | 5000 | 39 | 0 |
| ETH | M15 | 30000 | 5000 | 121 | 0 |
| ETH | H1 | 13140 | 5000 | 179 | 0 |
| ETH | H4 | 3285 | 3285 | 44 | 0 |
| SOL | M1 | 30000 | 5000 | 1 | 0 |
| SOL | M5 | 30000 | 5000 | 33 | 0 |
| SOL | M15 | 25426 | 5000 | 110 | 0 |
| SOL | H1 | 6356 | 5000 | 99 | 0 |
| SOL | H4 | 1589 | 1589 | 33 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | M1 | DOWN/HIGH/WEEKDAY | 10 | +0.674 | +0.574 | — | +0.882 | CANNOT SEPARATE |
| BTC | M1 | DOWN/HIGH/WEEKEND | 9 | +0.074 | -0.120 | — | +0.616 | CANNOT SEPARATE |
| BTC | M1 | DOWN/LOW/WEEKDAY | 5 | +0.380 | +0.256 | — | +1.219 | CANNOT SEPARATE |
| BTC | M1 | DOWN/LOW/WEEKEND | 3 | +0.232 | -0.017 | — | +1.524 | CANNOT SEPARATE |
| BTC | M1 | FLAT/HIGH/WEEKDAY | 50 | -0.069 | -0.185 | [-0.439, +0.111] | +0.188 | THIN (under 100) |
| BTC | M1 | FLAT/HIGH/WEEKEND | 16 | +0.431 | +0.243 | — | +0.866 | CANNOT SEPARATE |
| BTC | M1 | FLAT/LOW/WEEKDAY | 59 | -0.167 | -0.344 | [-0.545, -0.140] | +0.130 | THIN (under 100) |
| BTC | M1 | FLAT/LOW/WEEKEND | 25 | +0.033 | -0.262 | [-0.641, +0.122] | +0.861 | THIN (under 100) |
| BTC | M1 | UP/HIGH/WEEKDAY | 36 | -0.031 | -0.141 | [-0.462, +0.177] | +0.139 | THIN (under 100) |
| BTC | M1 | UP/HIGH/WEEKEND | 24 | +0.399 | +0.157 | [-0.321, +0.604] | +0.798 | THIN (under 100) |
| BTC | M1 | UP/LOW/WEEKDAY | 49 | -0.150 | -0.315 | [-0.620, +0.041] | +0.145 | THIN (under 100) |
| BTC | M1 | UP/LOW/WEEKEND | 18 | +0.022 | -0.279 | — | +0.810 | CANNOT SEPARATE |
| BTC | M5 | DOWN/HIGH/WEEKDAY | 10 | +0.299 | +0.213 | — | +0.313 | CANNOT SEPARATE |
| BTC | M5 | DOWN/HIGH/WEEKEND | 9 | +0.025 | -0.146 | — | +0.214 | CANNOT SEPARATE |
| BTC | M5 | DOWN/LOW/WEEKDAY | 5 | -0.163 | -0.282 | — | -0.167 | CANNOT SEPARATE |
| BTC | M5 | DOWN/LOW/WEEKEND | 3 | +0.107 | -0.091 | — | +0.275 | CANNOT SEPARATE |
| BTC | M5 | FLAT/HIGH/WEEKDAY | 50 | -0.008 | -0.115 | [-0.345, +0.153] | +0.158 | THIN (under 100) |
| BTC | M5 | FLAT/HIGH/WEEKEND | 16 | +0.402 | +0.228 | — | +0.579 | CANNOT SEPARATE |
| BTC | M5 | FLAT/LOW/WEEKDAY | 58 | -0.065 | -0.232 | [-0.458, +0.006] | +0.070 | THIN (under 100) |
| BTC | M5 | FLAT/LOW/WEEKEND | 25 | -0.069 | -0.345 | [-0.729, +0.073] | +0.234 | THIN (under 100) |
| BTC | M5 | UP/HIGH/WEEKDAY | 36 | -0.227 | -0.330 | [-0.637, -0.055] | -0.063 | THIN (under 100) |
| BTC | M5 | UP/HIGH/WEEKEND | 24 | +0.198 | -0.027 | [-0.499, +0.454] | +0.357 | THIN (under 100) |
| BTC | M5 | UP/LOW/WEEKDAY | 49 | -0.017 | -0.170 | [-0.456, +0.147] | +0.118 | THIN (under 100) |
| BTC | M5 | UP/LOW/WEEKEND | 18 | +0.273 | -0.005 | — | +0.526 | CANNOT SEPARATE |
| BTC | M15 | DOWN/HIGH/WEEKDAY | 10 | +0.072 | -0.008 | — | +0.033 | CANNOT SEPARATE |
| BTC | M15 | DOWN/HIGH/WEEKEND | 9 | +0.055 | -0.104 | — | +0.224 | CANNOT SEPARATE |
| BTC | M15 | DOWN/LOW/WEEKDAY | 5 | -0.335 | -0.437 | — | -0.198 | CANNOT SEPARATE |
| BTC | M15 | DOWN/LOW/WEEKEND | 3 | +0.122 | -0.080 | — | +0.465 | CANNOT SEPARATE |
| BTC | M15 | FLAT/HIGH/WEEKDAY | 49 | -0.069 | -0.165 | [-0.436, +0.125] | +0.002 | THIN (under 100) |
| BTC | M15 | FLAT/HIGH/WEEKEND | 14 | +0.204 | +0.055 | — | +0.290 | CANNOT SEPARATE |
| BTC | M15 | FLAT/LOW/WEEKDAY | 56 | -0.119 | -0.275 | [-0.513, -0.042] | +0.041 | THIN (under 100) |
| BTC | M15 | FLAT/LOW/WEEKEND | 23 | +0.019 | -0.227 | [-0.584, +0.191] | +0.184 | THIN (under 100) |
| BTC | M15 | UP/HIGH/WEEKDAY | 35 | -0.147 | -0.238 | [-0.540, +0.014] | -0.085 | THIN (under 100) |
| BTC | M15 | UP/HIGH/WEEKEND | 23 | +0.087 | -0.121 | [-0.588, +0.370] | +0.176 | THIN (under 100) |
| BTC | M15 | UP/LOW/WEEKDAY | 49 | -0.058 | -0.196 | [-0.488, +0.121] | -0.004 | THIN (under 100) |
| BTC | M15 | UP/LOW/WEEKEND | 17 | +0.358 | +0.107 | — | +0.467 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKDAY | 10 | +0.246 | +0.163 | — | +0.229 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKEND | 1 | -1.000 | -1.091 | — | -0.938 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKDAY | 8 | -0.312 | -0.414 | — | -0.190 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 59 | -0.046 | -0.147 | [-0.365, +0.093] | -0.024 | THIN (under 100) |
| BTC | H1 | FLAT/HIGH/WEEKEND | 4 | +0.170 | +0.078 | — | +0.281 | CANNOT SEPARATE |
| BTC | H1 | FLAT/LOW/WEEKDAY | 79 | -0.146 | -0.302 | [-0.468, -0.133] | -0.101 | THIN (under 100) |
| BTC | H1 | FLAT/LOW/WEEKEND | 7 | -0.198 | -0.331 | — | -0.170 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKDAY | 35 | -0.374 | -0.463 | [-0.654, -0.247] | -0.335 | THIN (under 100) |
| BTC | H1 | UP/LOW/WEEKDAY | 49 | -0.104 | -0.245 | [-0.483, -0.023] | -0.098 | THIN (under 100) |
| BTC | H1 | UP/LOW/WEEKEND | 2 | +0.267 | +0.148 | — | +0.151 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKDAY | 3 | -0.255 | -0.343 | — | -0.459 | CANNOT SEPARATE |
| BTC | H4 | DOWN/LOW/WEEKDAY | 3 | -1.000 | -1.085 | — | -0.943 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKDAY | 8 | +0.512 | +0.471 | — | +0.485 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKDAY | 9 | -0.232 | -0.353 | — | -0.257 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKDAY | 9 | -0.237 | -0.295 | — | -0.093 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKDAY | 15 | -0.282 | -0.399 | — | -0.202 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKEND | 1 | -1.000 | -1.073 | — | -0.970 | CANNOT SEPARATE |
| ETH | M1 | DOWN/HIGH/WEEKDAY | 41 | -0.033 | -0.114 | [-0.432, +0.235] | +0.061 | THIN (under 100) |
| ETH | M1 | DOWN/HIGH/WEEKEND | 12 | -0.044 | -0.150 | — | +0.137 | CANNOT SEPARATE |
| ETH | M1 | DOWN/LOW/WEEKDAY | 3 | +0.318 | +0.214 | — | +1.197 | CANNOT SEPARATE |
| ETH | M1 | DOWN/LOW/WEEKEND | 1 | -0.999 | -1.206 | — | -0.064 | CANNOT SEPARATE |
| ETH | M1 | FLAT/HIGH/WEEKDAY | 38 | +0.093 | -0.001 | [-0.306, +0.336] | +0.280 | THIN (under 100) |
| ETH | M1 | FLAT/HIGH/WEEKEND | 15 | -0.197 | -0.346 | — | +0.049 | CANNOT SEPARATE |
| ETH | M1 | FLAT/LOW/WEEKDAY | 41 | -0.119 | -0.244 | [-0.494, +0.016] | +0.183 | THIN (under 100) |
| ETH | M1 | FLAT/LOW/WEEKEND | 12 | +0.426 | +0.187 | — | +1.118 | CANNOT SEPARATE |
| ETH | M1 | UP/HIGH/WEEKDAY | 53 | +0.249 | +0.151 | [-0.202, +0.487] | +0.443 | THIN (under 100) |
| ETH | M1 | UP/HIGH/WEEKEND | 31 | -0.111 | -0.303 | [-0.639, +0.049] | +0.084 | THIN (under 100) |
| ETH | M1 | UP/LOW/WEEKDAY | 39 | -0.247 | -0.369 | [-0.663, -0.097] | -0.045 | THIN (under 100) |
| ETH | M1 | UP/LOW/WEEKEND | 22 | -0.209 | -0.396 | [-0.805, -0.046] | +0.136 | THIN (under 100) |
| ETH | M5 | DOWN/HIGH/WEEKDAY | 40 | -0.093 | -0.166 | [-0.470, +0.157] | +0.025 | THIN (under 100) |
| ETH | M5 | DOWN/HIGH/WEEKEND | 12 | -0.091 | -0.189 | — | -0.137 | CANNOT SEPARATE |
| ETH | M5 | DOWN/LOW/WEEKDAY | 3 | -0.287 | -0.383 | — | -0.302 | CANNOT SEPARATE |
| ETH | M5 | DOWN/LOW/WEEKEND | 1 | -1.000 | -1.212 | — | -0.858 | CANNOT SEPARATE |
| ETH | M5 | FLAT/HIGH/WEEKDAY | 38 | +0.093 | +0.005 | [-0.320, +0.363] | +0.153 | THIN (under 100) |
| ETH | M5 | FLAT/HIGH/WEEKEND | 15 | -0.218 | -0.357 | — | -0.028 | CANNOT SEPARATE |
| ETH | M5 | FLAT/LOW/WEEKDAY | 41 | -0.203 | -0.319 | [-0.590, -0.037] | -0.044 | THIN (under 100) |
| ETH | M5 | FLAT/LOW/WEEKEND | 12 | +0.083 | -0.126 | — | +0.230 | CANNOT SEPARATE |
| ETH | M5 | UP/HIGH/WEEKDAY | 53 | +0.226 | +0.135 | [-0.200, +0.435] | +0.325 | THIN (under 100) |
| ETH | M5 | UP/HIGH/WEEKEND | 30 | -0.070 | -0.241 | [-0.580, +0.123] | -0.000 | THIN (under 100) |
| ETH | M5 | UP/LOW/WEEKDAY | 39 | -0.160 | -0.269 | [-0.545, -0.027] | -0.118 | THIN (under 100) |
| ETH | M5 | UP/LOW/WEEKEND | 22 | -0.050 | -0.216 | [-0.693, +0.281] | +0.092 | THIN (under 100) |
| ETH | M15 | DOWN/HIGH/WEEKDAY | 48 | -0.188 | -0.266 | [-0.528, -0.011] | -0.153 | THIN (under 100) |
| ETH | M15 | DOWN/HIGH/WEEKEND | 9 | -0.137 | -0.211 | — | -0.025 | CANNOT SEPARATE |
| ETH | M15 | DOWN/LOW/WEEKDAY | 4 | -0.191 | -0.288 | — | -0.142 | CANNOT SEPARATE |
| ETH | M15 | FLAT/HIGH/WEEKDAY | 52 | +0.033 | -0.061 | [-0.325, +0.196] | +0.127 | THIN (under 100) |
| ETH | M15 | FLAT/HIGH/WEEKEND | 8 | -0.112 | -0.191 | — | +0.028 | CANNOT SEPARATE |
| ETH | M15 | FLAT/LOW/WEEKDAY | 48 | -0.242 | -0.373 | [-0.622, -0.145] | -0.250 | THIN (under 100) |
| ETH | M15 | FLAT/LOW/WEEKEND | 3 | -0.042 | -0.170 | — | +0.115 | CANNOT SEPARATE |
| ETH | M15 | UP/HIGH/WEEKDAY | 60 | +0.207 | +0.119 | [-0.148, +0.372] | +0.244 | THIN (under 100) |
| ETH | M15 | UP/HIGH/WEEKEND | 5 | -0.053 | -0.132 | — | -0.085 | CANNOT SEPARATE |
| ETH | M15 | UP/LOW/WEEKDAY | 46 | -0.166 | -0.275 | [-0.488, -0.081] | -0.174 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKEND | 7 | -0.578 | -0.668 | — | -0.344 | CANNOT SEPARATE |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 40 | -0.044 | -0.115 | [-0.393, +0.174] | -0.011 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKEND | 7 | -0.507 | -0.574 | — | -0.514 | CANNOT SEPARATE |
| ETH | H1 | DOWN/LOW/WEEKDAY | 4 | -0.188 | -0.289 | — | -0.208 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 45 | +0.075 | -0.008 | [-0.283, +0.276] | +0.134 | THIN (under 100) |
| ETH | H1 | FLAT/HIGH/WEEKEND | 4 | -0.335 | -0.399 | — | -0.111 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKDAY | 41 | -0.195 | -0.313 | [-0.586, -0.085] | -0.142 | THIN (under 100) |
| ETH | H1 | FLAT/LOW/WEEKEND | 1 | +0.761 | +0.538 | — | +0.794 | CANNOT SEPARATE |
| ETH | H1 | UP/HIGH/WEEKDAY | 54 | +0.170 | +0.085 | [-0.232, +0.371] | +0.181 | THIN (under 100) |
| ETH | H1 | UP/HIGH/WEEKEND | 2 | -0.552 | -0.624 | — | -0.558 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKDAY | 43 | +0.148 | +0.055 | [-0.248, +0.318] | +0.119 | THIN (under 100) |
| ETH | H1 | UP/LOW/WEEKEND | 6 | -0.291 | -0.365 | — | -0.092 | CANNOT SEPARATE |
| ETH | H4 | DOWN/HIGH/WEEKDAY | 5 | -0.080 | -0.112 | — | -0.120 | CANNOT SEPARATE |
| ETH | H4 | DOWN/HIGH/WEEKEND | 1 | +1.394 | +1.336 | — | +1.361 | CANNOT SEPARATE |
| ETH | H4 | DOWN/LOW/WEEKDAY | 1 | -1.000 | -1.047 | — | -0.864 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKDAY | 8 | +0.354 | +0.299 | — | +0.200 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKEND | 1 | -1.000 | -1.124 | — | -0.650 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKDAY | 2 | -0.221 | -0.263 | — | -0.096 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKEND | 1 | +0.179 | +0.079 | — | -0.131 | CANNOT SEPARATE |
| ETH | H4 | UP/HIGH/WEEKDAY | 8 | -0.018 | -0.077 | — | -0.101 | CANNOT SEPARATE |
| ETH | H4 | UP/HIGH/WEEKEND | 9 | +0.427 | +0.325 | — | +0.368 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKDAY | 9 | +0.267 | +0.197 | — | +0.240 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKEND | 12 | +0.114 | +0.012 | — | +0.338 | CANNOT SEPARATE |
| SOL | M1 | DOWN/HIGH/WEEKDAY | 36 | -0.266 | -0.352 | [-0.613, -0.136] | -0.203 | THIN (under 100) |
| SOL | M1 | DOWN/HIGH/WEEKEND | 7 | -0.531 | -0.611 | — | -0.316 | CANNOT SEPARATE |
| SOL | M1 | DOWN/LOW/WEEKDAY | 27 | -0.204 | -0.309 | [-0.725, +0.080] | +0.014 | THIN (under 100) |
| SOL | M1 | DOWN/LOW/WEEKEND | 7 | +0.256 | +0.156 | — | +0.470 | CANNOT SEPARATE |
| SOL | M1 | FLAT/HIGH/WEEKDAY | 18 | -0.190 | -0.278 | — | -0.015 | CANNOT SEPARATE |
| SOL | M1 | FLAT/HIGH/WEEKEND | 4 | -0.285 | -0.351 | — | -0.180 | CANNOT SEPARATE |
| SOL | M1 | FLAT/LOW/WEEKDAY | 37 | -0.265 | -0.390 | [-0.660, -0.116] | -0.122 | THIN (under 100) |
| SOL | M1 | FLAT/LOW/WEEKEND | 5 | -0.489 | -0.613 | — | -0.139 | CANNOT SEPARATE |
| SOL | M1 | UP/HIGH/WEEKDAY | 46 | +0.233 | +0.164 | [-0.115, +0.440] | +0.273 | THIN (under 100) |
| SOL | M1 | UP/HIGH/WEEKEND | 8 | +0.209 | +0.142 | — | -0.015 | CANNOT SEPARATE |
| SOL | M1 | UP/LOW/WEEKDAY | 106 | +0.056 | -0.052 | [-0.311, +0.190] | +0.161 | n >= 100 |
| SOL | M1 | UP/LOW/WEEKEND | 17 | -0.072 | -0.179 | — | +0.073 | CANNOT SEPARATE |
| SOL | M5 | DOWN/HIGH/WEEKDAY | 36 | -0.316 | -0.395 | [-0.657, -0.214] | -0.182 | THIN (under 100) |
| SOL | M5 | DOWN/HIGH/WEEKEND | 7 | -0.486 | -0.552 | — | -0.518 | CANNOT SEPARATE |
| SOL | M5 | DOWN/LOW/WEEKDAY | 27 | -0.179 | -0.279 | [-0.653, +0.054] | -0.046 | THIN (under 100) |
| SOL | M5 | DOWN/LOW/WEEKEND | 7 | +0.227 | +0.143 | — | +0.277 | CANNOT SEPARATE |
| SOL | M5 | FLAT/HIGH/WEEKDAY | 18 | +0.015 | -0.065 | — | +0.089 | CANNOT SEPARATE |
| SOL | M5 | FLAT/HIGH/WEEKEND | 4 | -0.413 | -0.475 | — | -0.367 | CANNOT SEPARATE |
| SOL | M5 | FLAT/LOW/WEEKDAY | 37 | -0.323 | -0.440 | [-0.693, -0.204] | -0.297 | THIN (under 100) |
| SOL | M5 | FLAT/LOW/WEEKEND | 5 | -0.518 | -0.631 | — | -0.399 | CANNOT SEPARATE |
| SOL | M5 | UP/HIGH/WEEKDAY | 46 | +0.078 | +0.014 | [-0.287, +0.327] | +0.148 | THIN (under 100) |
| SOL | M5 | UP/HIGH/WEEKEND | 8 | +0.108 | +0.047 | — | +0.248 | CANNOT SEPARATE |
| SOL | M5 | UP/LOW/WEEKDAY | 106 | +0.016 | -0.082 | [-0.332, +0.139] | +0.030 | n >= 100 |
| SOL | M5 | UP/LOW/WEEKEND | 17 | -0.116 | -0.219 | — | +0.124 | CANNOT SEPARATE |
| SOL | M15 | DOWN/HIGH/WEEKDAY | 35 | -0.309 | -0.386 | [-0.645, -0.169] | -0.244 | THIN (under 100) |
| SOL | M15 | DOWN/HIGH/WEEKEND | 6 | -0.448 | -0.512 | — | -0.264 | CANNOT SEPARATE |
| SOL | M15 | DOWN/LOW/WEEKDAY | 26 | -0.025 | -0.112 | [-0.438, +0.184] | -0.053 | THIN (under 100) |
| SOL | M15 | DOWN/LOW/WEEKEND | 7 | +0.454 | +0.380 | — | +0.497 | CANNOT SEPARATE |
| SOL | M15 | FLAT/HIGH/WEEKDAY | 18 | +0.137 | +0.057 | — | +0.200 | CANNOT SEPARATE |
| SOL | M15 | FLAT/HIGH/WEEKEND | 4 | -0.461 | -0.518 | — | -0.369 | CANNOT SEPARATE |
| SOL | M15 | FLAT/LOW/WEEKDAY | 37 | -0.310 | -0.420 | [-0.661, -0.183] | -0.240 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKEND | 5 | +0.074 | -0.021 | — | +0.125 | CANNOT SEPARATE |
| SOL | M15 | UP/HIGH/WEEKDAY | 45 | +0.137 | +0.080 | [-0.226, +0.395] | +0.168 | THIN (under 100) |
| SOL | M15 | UP/HIGH/WEEKEND | 8 | +0.105 | +0.043 | — | +0.066 | CANNOT SEPARATE |
| SOL | M15 | UP/LOW/WEEKDAY | 104 | -0.011 | -0.099 | [-0.319, +0.113] | +0.025 | n >= 100 |
| SOL | M15 | UP/LOW/WEEKEND | 16 | -0.057 | -0.149 | — | +0.053 | CANNOT SEPARATE |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 33 | -0.136 | -0.206 | [-0.462, +0.048] | -0.063 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKEND | 5 | -0.489 | -0.547 | — | -0.366 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKDAY | 20 | +0.000 | -0.069 | [-0.472, +0.229] | +0.036 | THIN (under 100) |
| SOL | H1 | DOWN/LOW/WEEKEND | 4 | +0.080 | +0.005 | — | +0.166 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 17 | +0.030 | -0.036 | — | +0.021 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKEND | 3 | -0.467 | -0.527 | — | -0.610 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKDAY | 24 | -0.348 | -0.440 | [-0.753, -0.179] | -0.291 | THIN (under 100) |
| SOL | H1 | FLAT/LOW/WEEKEND | 5 | +0.055 | -0.018 | — | +0.055 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKDAY | 38 | +0.034 | -0.016 | [-0.278, +0.295] | +0.039 | THIN (under 100) |
| SOL | H1 | UP/HIGH/WEEKEND | 7 | +0.096 | +0.038 | — | +0.024 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKDAY | 96 | -0.095 | -0.172 | [-0.367, +0.016] | -0.087 | THIN (under 100) |
| SOL | H1 | UP/LOW/WEEKEND | 13 | +0.070 | -0.007 | — | +0.200 | CANNOT SEPARATE |
| SOL | H4 | DOWN/HIGH/WEEKDAY | 5 | -0.012 | -0.057 | — | -0.087 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKDAY | 3 | -0.066 | -0.101 | — | +0.188 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKEND | 1 | -0.295 | -0.322 | — | -0.362 | CANNOT SEPARATE |
| SOL | H4 | FLAT/HIGH/WEEKDAY | 5 | -0.726 | -0.765 | — | -0.800 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKDAY | 2 | +1.151 | +1.083 | — | +1.047 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKEND | 2 | -0.420 | -0.473 | — | -0.277 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKDAY | 8 | -0.162 | -0.205 | — | -0.291 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKEND | 2 | +1.105 | +1.067 | — | +1.107 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKDAY | 20 | -0.207 | -0.269 | [-0.574, +0.038] | -0.194 | THIN (under 100) |
| SOL | H4 | UP/LOW/WEEKEND | 7 | -0.221 | -0.284 | — | -0.188 | CANNOT SEPARATE |

## 6. Known limits

- One plan a day at most, so n is small: about 1,090 days in TRAIN and 730 in VALIDATE before any day without a signal is taken off. On H4 the day has six bars and only its first two can make a plan.
- The stop is a quarter of ADR beyond the extreme and TP2 half an ADR back: reward to risk depends on where the bar closed, and is below 1 when it closed far from the extreme.
- The random twin has the same distances and the same number of bars left, but NOT the same hour of day and NOT the condition "the day's range is full".
- The Terminal's forecast uses the broker's day; this is the UTC day, so no result here says anything about the MT5 version.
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

| asset | tf | `adr_days` | n (VALIDATE) | verdict | flag | why | gross R: real vs random twins (diagnostic) |
|---|---|---|---|---|---|---|---|
| BTC | M1 | split | 304 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0 | not different from the twins' (+0.014 [-0.105, +0.129]) |
| BTC | M5 | split | 303 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0 | not different from the twins' (+0.022 [-0.077, +0.128]) |
| BTC | M15 | split | 293 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.005 [-0.118, +0.102]) |
| BTC | H1 | all | 254 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | real gross BELOW the twins' (-0.128, upper bound -0.026) |
| BTC | H4 | all | 48 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.168 [-0.442, +0.109]) |
| ETH | M1 | split | 308 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0 | not different from the twins' (-0.003 [-0.131, +0.127]) |
| ETH | M5 | split | 306 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.032 [-0.153, +0.088]) |
| ETH | M15 | all | 290 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.076 [-0.190, +0.032]) |
| ETH | H1 | all | 247 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.016 [-0.104, +0.138]) |
| ETH | H4 | split | 57 | **NOT ROBUST** | THIN: under 100, not enough to judge | net x1 lower bound <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.140 [-0.140, +0.429]) |
| SOL | M1 | all | 318 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.054 [-0.186, +0.078]) |
| SOL | M5 | all | 318 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.080 [-0.203, +0.039]) |
| SOL | M15 | all | 311 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.041 [-0.142, +0.062]) |
| SOL | H1 | all | 265 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.071 [-0.173, +0.025]) |
| SOL | H4 | all | 55 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.158 [-0.392, +0.098]) |

Chance alone at 5 % over 15 combinations: about 0.75 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
