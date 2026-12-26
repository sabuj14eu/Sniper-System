# Strategy asia-sweep-v1 (plan 5.11) — P1 offline report

Generated 2026-12-26T17:52:07Z · version `p1-strat-v1` · run wall-clock 1.3 s · market SPOT · venue Binance · source data.binance.vision 1m klines.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/asia_sweep.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 6 asset x timeframe combinations the PROVISIONAL verdicts are: NOT ROBUST: 6. See section 7.

## 2. Required data source

Binance SPOT 1m klines, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance spot's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

Ported from the SignalMesh Terminal `strategies.py` (commit ae89d33); a test compares every plan with the Terminal's own function on seeded bars. The Terminal runs it on these timeframes only, and so does this study. **One variant: tested as it is, nothing searched.** A ZONE plan is judged as a LIMIT at the NEAR edge of its zone (maker fee), cancelled when a bar of the study timeframe closes beyond the stop before the fill. The Terminal's own scoring has no fees; this one charges them.

- **Setup:** the range of 00:00–06:00 UTC (at least 80 % of its bars present, not wider than 1.2 x the 14-day ATR of UTC days); between 07:00 and 10:00 UTC a bar trades at least 0.2 ATR beyond that range and closes back inside it. The first such bar of the day only.
- **Plan:** zone = the middle of that bar and 0.05 ATR beyond; stop = the bar's extreme ∓ 0.3 ATR; TP1 = the other side of the Asian range; TP2 = the previous UTC day's high / low when it lies beyond TP1, else 2R; 12 hours.
- **Its premise is a forex one** (a quiet Asian session swept by London); crypto trades through those hours. Tested, not assumed.

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL|; cost = fee in (10 bps maker for a limit, 10 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `version` | why |
|---|---|---|---|
| BTC | M15 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | H1 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | M15 | v1 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.70 |
| ETH | H1 | v1 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.28 |
| SOL | M15 | v1 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.35 |
| SOL | H1 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 1 (v1); combinations (asset x timeframe) tested: 6; variant runs in total: 6. If nothing here had any edge, a 5 % test over 6 combinations would still pass about **0.30** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | v1 **selected** | 328 | 5 | 16.2 % | -0.171 [-0.402, +0.058] | -1.089 [-1.360, -0.803] | -2.007 [-2.390, -1.637] | -0.837 | -0.251 [-0.535, +0.023] | -1.80 |
| BTC | H1 | v1 **selected** | 218 | 1 | 22.9 % | -0.283 [-0.465, -0.088] | -0.737 [-0.919, -0.544] | -1.191 [-1.402, -0.972] | -0.459 | -0.278 [-0.484, -0.080] | -2.69 |
| ETH | M15 | v1 **selected** | 320 | 2 | 19.1 % | +0.211 [-0.087, +0.532] | -0.563 [-0.874, -0.224] | -1.337 [-1.689, -0.945] | -0.687 | +0.124 [-0.196, +0.492] | +0.70 |
| ETH | H1 | v1 **selected** | 224 | 0 | 29.0 % | +0.023 [-0.188, +0.245] | -0.320 [-0.555, -0.085] | -0.662 [-0.907, -0.423] | -0.355 | +0.035 [-0.199, +0.295] | +0.28 |
| SOL | M15 | v1 **selected** | 309 | 3 | 17.5 % | +0.063 [-0.210, +0.363] | -0.353 [-0.652, -0.040] | -0.769 [-1.062, -0.471] | -0.404 | +0.051 [-0.241, +0.380] | +0.35 |
| SOL | H1 | v1 **selected** | 197 | 2 | 20.3 % | -0.142 [-0.372, +0.084] | -0.363 [-0.591, -0.129] | -0.584 [-0.820, -0.328] | -0.200 | -0.164 [-0.402, +0.111] | -1.37 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | v1 | 258 | 0 | 12.4 % | -0.332 [-0.575, -0.061] | -1.672 [-1.936, -1.381] | -3.013 [-3.368, -2.630] | -1.163 | -0.509 [-0.794, -0.211] | -3.53 |
| BTC | H1 | v1 | 181 | 0 | 26.5 % | +0.033 [-0.222, +0.308] | -0.586 [-0.847, -0.312] | -1.206 [-1.487, -0.918] | -0.646 | +0.060 [-0.193, +0.320] | +0.45 |
| ETH | M15 | v1 | 250 | 4 | 13.6 % | -0.042 [-0.370, +0.302] | -0.950 [-1.289, -0.585] | -1.858 [-2.246, -1.476] | -0.828 | -0.122 [-0.458, +0.248] | -0.64 |
| ETH | H1 | v1 | 161 | 0 | 22.4 % | -0.212 [-0.412, +0.011] | -0.649 [-0.849, -0.437] | -1.085 [-1.292, -0.859] | -0.425 | -0.224 [-0.432, +0.013] | -1.79 |
| SOL | M15 | v1 | 258 | 0 | 12.8 % | -0.208 [-0.475, +0.078] | -0.791 [-1.083, -0.486] | -1.373 [-1.663, -1.059] | -0.588 | -0.203 [-0.479, +0.116] | -1.30 |
| SOL | H1 | v1 | 169 | 0 | 23.1 % | -0.189 [-0.418, +0.042] | -0.471 [-0.700, -0.248] | -0.752 [-0.971, -0.513] | -0.403 | -0.068 [-0.302, +0.163] | -0.53 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | TRAIN | 349 | 16 | 0 | 5 | 280 | 22 | 26 | 0 | 0 | 0.665 | 1.02 |
| BTC | M15 | VALIDATE | 275 | 17 | 0 | 0 | 229 | 11 | 18 | 0 | 0 | 1.149 | 0.95 |
| BTC | H1 | TRAIN | 233 | 14 | 0 | 1 | 162 | 21 | 35 | 0 | 0 | 0.343 | 0.88 |
| BTC | H1 | VALIDATE | 191 | 10 | 0 | 0 | 121 | 21 | 39 | 0 | 0 | 0.541 | 0.80 |
| ETH | M15 | TRAIN | 338 | 16 | 0 | 2 | 262 | 26 | 32 | 0 | 0 | 0.590 | 0.96 |
| ETH | M15 | VALIDATE | 265 | 11 | 0 | 4 | 218 | 13 | 19 | 0 | 0 | 0.784 | 0.95 |
| ETH | H1 | TRAIN | 234 | 10 | 0 | 0 | 154 | 33 | 37 | 0 | 0 | 0.258 | 0.86 |
| ETH | H1 | VALIDATE | 179 | 18 | 0 | 0 | 117 | 10 | 34 | 0 | 0 | 0.393 | 0.81 |
| SOL | M15 | TRAIN | 327 | 15 | 0 | 3 | 246 | 21 | 42 | 0 | 0 | 0.359 | 0.95 |
| SOL | M15 | VALIDATE | 269 | 11 | 0 | 0 | 228 | 13 | 17 | 0 | 0 | 0.554 | 0.90 |
| SOL | H1 | TRAIN | 218 | 19 | 0 | 2 | 138 | 17 | 42 | 0 | 0 | 0.195 | 0.81 |
| SOL | H1 | VALIDATE | 180 | 11 | 0 | 0 | 127 | 14 | 28 | 0 | 0 | 0.247 | 0.81 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | TRAIN | 328 | 5 | 5 | -0.171 | -0.184 | -0.184 | -1.089 | -1.107 | -1.107 |
| BTC | M15 | VALIDATE | 258 | 0 | 0 | -0.332 | -0.332 | -0.332 | -1.672 | -1.672 | -1.672 |
| BTC | H1 | TRAIN | 218 | 1 | 1 | -0.283 | -0.286 | -0.286 | -0.737 | -0.741 | -0.741 |
| BTC | H1 | VALIDATE | 181 | 0 | 0 | +0.033 | +0.033 | +0.033 | -0.586 | -0.586 | -0.586 |
| ETH | M15 | TRAIN | 320 | 2 | 2 | +0.211 | +0.203 | +0.203 | -0.563 | -0.570 | -0.570 |
| ETH | M15 | VALIDATE | 250 | 4 | 4 | -0.042 | -0.057 | -0.057 | -0.950 | -0.977 | -0.977 |
| ETH | H1 | TRAIN | 224 | 0 | 0 | +0.023 | +0.023 | +0.023 | -0.320 | -0.320 | -0.320 |
| ETH | H1 | VALIDATE | 161 | 0 | 0 | -0.212 | -0.212 | -0.212 | -0.649 | -0.649 | -0.649 |
| SOL | M15 | TRAIN | 309 | 3 | 3 | +0.063 | +0.052 | +0.052 | -0.353 | -0.363 | -0.363 |
| SOL | M15 | VALIDATE | 258 | 0 | 0 | -0.208 | -0.208 | -0.208 | -0.791 | -0.791 | -0.791 |
| SOL | H1 | TRAIN | 197 | 2 | 2 | -0.142 | -0.150 | -0.150 | -0.363 | -0.371 | -0.371 |
| SOL | H1 | VALIDATE | 169 | 0 | 0 | -0.189 | -0.189 | -0.189 | -0.471 | -0.471 | -0.471 |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | M15 | TRAIN | -0.171 | -0.044 | -0.127 [-0.362, +0.111] | +0.918 | +0.793 |
| BTC | M15 | VALIDATE | -0.332 | -0.043 | -0.289 [-0.529, -0.021] | +1.340 | +1.121 |
| BTC | H1 | TRAIN | -0.283 | -0.047 | -0.236 [-0.422, -0.036] | +0.454 | +0.412 |
| BTC | H1 | VALIDATE | +0.033 | -0.074 | +0.107 [-0.169, +0.375] | +0.619 | +0.572 |
| ETH | M15 | TRAIN | +0.211 | -0.020 | +0.231 [-0.078, +0.599] | +0.774 | +0.667 |
| ETH | M15 | VALIDATE | -0.042 | -0.048 | +0.006 [-0.339, +0.353] | +0.908 | +0.780 |
| ETH | H1 | TRAIN | +0.023 | -0.031 | +0.054 [-0.177, +0.281] | +0.342 | +0.324 |
| ETH | H1 | VALIDATE | -0.212 | -0.023 | -0.189 [-0.402, +0.030] | +0.437 | +0.402 |
| SOL | M15 | TRAIN | +0.063 | -0.021 | +0.083 [-0.200, +0.409] | +0.416 | +0.384 |
| SOL | M15 | VALIDATE | -0.208 | -0.082 | -0.126 [-0.403, +0.170] | +0.583 | +0.506 |
| SOL | H1 | TRAIN | -0.142 | +0.011 | -0.153 [-0.390, +0.102] | +0.221 | +0.211 |
| SOL | H1 | VALIDATE | -0.189 | -0.141 | -0.049 [-0.273, +0.188] | +0.281 | +0.262 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ |
|---|---|---|---|---|---|
| BTC | M15 | 25975 | 5000 | 93 | 0 |
| BTC | H1 | 6493 | 5000 | 57 | 0 |
| ETH | M15 | 25975 | 5000 | 80 | 0 |
| ETH | H1 | 6493 | 5000 | 54 | 0 |
| SOL | M15 | 24159 | 5000 | 82 | 0 |
| SOL | H1 | 6039 | 5000 | 59 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | M15 | DOWN/HIGH/WEEKDAY | 13 | -0.356 | -1.214 | — | -0.509 | CANNOT SEPARATE |
| BTC | M15 | DOWN/HIGH/WEEKEND | 8 | +0.824 | -0.552 | — | +0.712 | CANNOT SEPARATE |
| BTC | M15 | DOWN/LOW/WEEKDAY | 2 | -1.000 | -4.022 | — | -2.693 | CANNOT SEPARATE |
| BTC | M15 | DOWN/LOW/WEEKEND | 1 | -1.000 | -4.939 | — | -1.271 | CANNOT SEPARATE |
| BTC | M15 | FLAT/HIGH/WEEKDAY | 53 | -0.521 | -1.483 | [-1.937, -0.876] | -0.554 | THIN (under 100) |
| BTC | M15 | FLAT/HIGH/WEEKEND | 23 | -0.664 | -2.274 | [-2.645, -1.661] | -0.842 | THIN (under 100) |
| BTC | M15 | FLAT/LOW/WEEKDAY | 54 | +0.003 | -1.371 | [-2.032, -0.392] | -0.258 | THIN (under 100) |
| BTC | M15 | FLAT/LOW/WEEKEND | 18 | -0.559 | -3.112 | — | -0.766 | CANNOT SEPARATE |
| BTC | M15 | UP/HIGH/WEEKDAY | 27 | +0.014 | -0.825 | [-1.831, +0.439] | +0.048 | THIN (under 100) |
| BTC | M15 | UP/HIGH/WEEKEND | 13 | -0.287 | -1.619 | — | -0.193 | CANNOT SEPARATE |
| BTC | M15 | UP/LOW/WEEKDAY | 37 | -0.651 | -1.912 | [-2.289, -1.472] | -1.087 | THIN (under 100) |
| BTC | M15 | UP/LOW/WEEKEND | 9 | -0.489 | -2.589 | — | -0.655 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKDAY | 8 | -0.690 | -1.049 | — | -0.704 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKEND | 8 | +1.085 | +0.416 | — | +1.220 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKDAY | 2 | -1.000 | -2.106 | — | -1.469 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKEND | 1 | -1.000 | -2.263 | — | -0.748 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 37 | -0.199 | -0.653 | [-1.237, +0.070] | -0.075 | THIN (under 100) |
| BTC | H1 | FLAT/HIGH/WEEKEND | 16 | -0.310 | -1.006 | — | -0.084 | CANNOT SEPARATE |
| BTC | H1 | FLAT/LOW/WEEKDAY | 37 | +0.097 | -0.529 | [-1.155, +0.175] | +0.003 | THIN (under 100) |
| BTC | H1 | FLAT/LOW/WEEKEND | 12 | -0.450 | -1.590 | — | -0.694 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKDAY | 21 | +0.494 | +0.155 | [-0.573, +0.927] | +0.623 | THIN (under 100) |
| BTC | H1 | UP/HIGH/WEEKEND | 8 | +0.593 | -0.285 | — | +0.291 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKDAY | 22 | +0.302 | -0.276 | [-0.908, +0.425] | +0.368 | THIN (under 100) |
| BTC | H1 | UP/LOW/WEEKEND | 9 | -0.204 | -1.177 | — | -0.092 | CANNOT SEPARATE |
| ETH | M15 | DOWN/HIGH/WEEKDAY | 44 | +0.200 | -0.451 | [-1.302, +0.481] | +0.114 | THIN (under 100) |
| ETH | M15 | DOWN/HIGH/WEEKEND | 15 | +0.375 | -0.529 | — | +0.368 | CANNOT SEPARATE |
| ETH | M15 | DOWN/LOW/WEEKDAY | 3 | -1.000 | -2.826 | — | -1.606 | CANNOT SEPARATE |
| ETH | M15 | DOWN/LOW/WEEKEND | 1 | -1.000 | -3.777 | — | -0.154 | CANNOT SEPARATE |
| ETH | M15 | FLAT/HIGH/WEEKDAY | 41 | -0.200 | -1.034 | [-1.771, -0.142] | -0.196 | THIN (under 100) |
| ETH | M15 | FLAT/HIGH/WEEKEND | 14 | -1.000 | -2.257 | — | -1.587 | CANNOT SEPARATE |
| ETH | M15 | FLAT/LOW/WEEKDAY | 26 | -0.159 | -1.174 | [-2.128, +0.416] | -0.302 | THIN (under 100) |
| ETH | M15 | FLAT/LOW/WEEKEND | 14 | -0.358 | -2.251 | — | -0.800 | CANNOT SEPARATE |
| ETH | M15 | UP/HIGH/WEEKDAY | 40 | -0.017 | -0.749 | [-1.550, +0.281] | +0.048 | THIN (under 100) |
| ETH | M15 | UP/HIGH/WEEKEND | 20 | +0.413 | -0.586 | [-1.818, +0.943] | +0.270 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKDAY | 24 | +0.456 | -0.219 | [-1.605, +1.609] | +0.508 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKEND | 8 | -1.000 | -1.811 | — | -0.774 | CANNOT SEPARATE |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 28 | -0.596 | -0.924 | [-1.331, -0.449] | -0.619 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKEND | 11 | +0.733 | +0.279 | — | +0.753 | CANNOT SEPARATE |
| ETH | H1 | DOWN/LOW/WEEKDAY | 2 | -1.000 | -1.668 | — | -1.768 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 25 | -0.549 | -0.962 | [-1.311, -0.547] | -0.629 | THIN (under 100) |
| ETH | H1 | FLAT/HIGH/WEEKEND | 11 | -0.632 | -1.201 | — | -0.564 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKDAY | 16 | -0.205 | -0.599 | — | -0.253 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKEND | 10 | +0.241 | -0.721 | — | +0.015 | CANNOT SEPARATE |
| ETH | H1 | UP/HIGH/WEEKDAY | 25 | -0.154 | -0.516 | [-1.129, +0.259] | -0.062 | THIN (under 100) |
| ETH | H1 | UP/HIGH/WEEKEND | 16 | -0.152 | -0.611 | — | -0.062 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKDAY | 13 | +0.447 | +0.123 | — | +0.385 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKEND | 4 | -0.363 | -0.785 | — | -0.022 | CANNOT SEPARATE |
| SOL | M15 | DOWN/HIGH/WEEKDAY | 38 | +0.062 | -0.421 | [-1.300, +0.476] | +0.113 | THIN (under 100) |
| SOL | M15 | DOWN/HIGH/WEEKEND | 14 | -0.183 | -0.869 | — | -0.043 | CANNOT SEPARATE |
| SOL | M15 | DOWN/LOW/WEEKDAY | 14 | -0.084 | -0.743 | — | -0.103 | CANNOT SEPARATE |
| SOL | M15 | DOWN/LOW/WEEKEND | 6 | -1.000 | -1.852 | — | -1.293 | CANNOT SEPARATE |
| SOL | M15 | FLAT/HIGH/WEEKDAY | 14 | +0.440 | -0.051 | — | +0.676 | CANNOT SEPARATE |
| SOL | M15 | FLAT/HIGH/WEEKEND | 11 | -1.000 | -1.673 | — | -0.802 | CANNOT SEPARATE |
| SOL | M15 | FLAT/LOW/WEEKDAY | 28 | -0.791 | -1.553 | [-1.842, -1.182] | -0.846 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKEND | 12 | -0.465 | -1.333 | — | -0.606 | CANNOT SEPARATE |
| SOL | M15 | UP/HIGH/WEEKDAY | 35 | +0.354 | -0.054 | [-0.772, +0.635] | +0.300 | THIN (under 100) |
| SOL | M15 | UP/HIGH/WEEKEND | 17 | +0.654 | +0.173 | — | +0.651 | CANNOT SEPARATE |
| SOL | M15 | UP/LOW/WEEKDAY | 55 | -0.457 | -1.021 | [-1.451, -0.553] | -0.425 | THIN (under 100) |
| SOL | M15 | UP/LOW/WEEKEND | 14 | -0.866 | -1.475 | — | -1.055 | CANNOT SEPARATE |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 24 | +0.455 | +0.205 | [-0.507, +1.010] | +0.659 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKEND | 9 | +0.906 | +0.550 | — | +0.896 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKDAY | 6 | -0.899 | -1.163 | — | -0.850 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKEND | 2 | -1.000 | -1.571 | — | -0.956 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 10 | -0.479 | -0.748 | — | -0.328 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKEND | 7 | -1.000 | -1.359 | — | -0.742 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKDAY | 18 | -0.489 | -0.844 | — | -0.412 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKEND | 7 | -0.575 | -1.044 | — | -0.427 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKDAY | 24 | -0.238 | -0.433 | [-0.946, +0.154] | -0.282 | THIN (under 100) |
| SOL | H1 | UP/HIGH/WEEKEND | 13 | +0.542 | +0.335 | — | +0.803 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKDAY | 42 | -0.401 | -0.682 | [-1.070, -0.210] | -0.275 | THIN (under 100) |
| SOL | H1 | UP/LOW/WEEKEND | 7 | -0.502 | -0.729 | — | -0.220 | CANNOT SEPARATE |

## 6. Known limits

- **None of the Terminal's strategies is validated even on MT5 data** (its own code says NOT PROVEN); this is their first test with fees.
- One variant and the Terminal's own timeframes: 3 assets x the timeframes shown. Nothing was selected, so TRAIN is a second sample rather than a training set; the verdict still reads VALIDATE only.
- A plan the Terminal marks not recordable (made in the first bars of a loaded series) is left out here too; here "loaded series" is a contiguous run of complete bars.
- Daily and 4h context is built on the UTC grid from Binance bars; the Terminal's is the broker's. No result here says anything about the MT5 version.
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

| asset | tf | `version` | n (VALIDATE) | verdict | flag | why | gross R: real vs random twins (diagnostic) |
|---|---|---|---|---|---|---|---|
| BTC | M15 | v1 | 258 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | real gross BELOW the twins' (-0.289, upper bound -0.021) |
| BTC | H1 | v1 | 181 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.107 [-0.169, +0.375]) |
| ETH | M15 | v1 | 250 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.006 [-0.339, +0.353]) |
| ETH | H1 | v1 | 161 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.189 [-0.402, +0.030]) |
| SOL | M15 | v1 | 258 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.126 [-0.403, +0.170]) |
| SOL | H1 | v1 | 169 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.049 [-0.273, +0.188]) |

Chance alone at 5 % over 6 combinations: about 0.30 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
