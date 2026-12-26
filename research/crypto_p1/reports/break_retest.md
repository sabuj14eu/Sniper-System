# Strategy break-retest-v1 (plan 5.11) — P1 offline report

Generated 2026-12-26T17:52:10Z · version `p1-strat-v1` · run wall-clock 1.4 s · market SPOT · venue Binance · source data.binance.vision 1m klines.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/break_retest.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 6 asset x timeframe combinations the PROVISIONAL verdicts are: NOT ROBUST: 6. See section 7.

## 2. Required data source

Binance SPOT 1m klines, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance spot's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

Ported from the SignalMesh Terminal `strategies.py` (commit ae89d33); a test compares every plan with the Terminal's own function on seeded bars. The Terminal runs it on these timeframes only, and so does this study. **One variant: tested as it is, nothing searched.** A ZONE plan is judged as a LIMIT at the NEAR edge of its zone (maker fee), cancelled when a bar of the study timeframe closes beyond the stop before the fill. The Terminal's own scoring has no fees; this one charges them.

- **Setup:** a bar whose body is over 60 % of its range and whose RSI(14, simple-mean form) is in (55, 72] for a buy / [28, 45) for a sell closes through a confirmed swing (strength 5, within 100 bars) that at least one other swing of its kind touched within 0.25 ATR; the same level not again within 50 bars.
- **Plan:** zone = the broken level and 0.1 ATR beyond; stop = the level ∓ 1 ATR; TP1 = 1.5R; TP2 = the next swing beyond TP1, else 2.5R; 30 bars.

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL|; cost = fee in (10 bps maker for a limit, 10 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `version` | why |
|---|---|---|---|
| BTC | H1 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | H4 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | H1 | v1 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.74 |
| ETH | H4 | v1 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.30 |
| SOL | H1 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | H4 | v1 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 1.98 |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 1 (v1); combinations (asset x timeframe) tested: 6; variant runs in total: 6. If nothing here had any edge, a 5 % test over 6 combinations would still pass about **0.30** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | H1 | v1 **selected** | 295 | 1 | 42.4 % | +0.022 [-0.172, +0.243] | -0.323 [-0.542, -0.093] | -0.669 [-0.916, -0.423] | -0.320 | -0.003 [-0.206, +0.222] | -0.04 |
| BTC | H4 | v1 **selected** | 48 | 0 | 22.9 % | -0.418 [-0.763, -0.019] | -0.606 [-0.968, -0.210] | -0.795 [-1.161, -0.378] | -0.154 | -0.452 [-0.864, +0.020] | -2.23 |
| ETH | H1 | v1 **selected** | 255 | 2 | 44.3 % | +0.117 [-0.092, +0.341] | -0.182 [-0.416, +0.061] | -0.481 [-0.753, -0.217] | -0.256 | +0.074 [-0.150, +0.317] | +0.74 |
| ETH | H4 | v1 **selected** | 48 | 0 | 41.7 % | +0.027 [-0.398, +0.518] | -0.111 [-0.546, +0.377] | -0.248 [-0.695, +0.255] | -0.177 | +0.066 [-0.421, +0.586] | +0.30 |
| SOL | H1 | v1 **selected** | 259 | 1 | 38.2 % | -0.082 [-0.264, +0.103] | -0.239 [-0.412, -0.043] | -0.395 [-0.575, -0.199] | -0.145 | -0.094 [-0.286, +0.115] | -0.98 |
| SOL | H4 | v1 **selected** | 50 | 0 | 58.0 % | +0.603 [+0.070, +1.116] | +0.515 [-0.009, +1.033] | +0.428 [-0.094, +0.947] | +0.042 | +0.474 [-0.039, +1.003] | +1.98 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | H1 | v1 | 215 | 0 | 34.9 % | -0.053 [-0.262, +0.178] | -0.472 [-0.686, -0.254] | -0.891 [-1.102, -0.670] | -0.363 | -0.109 [-0.335, +0.132] | -1.04 |
| BTC | H4 | v1 | 60 | 0 | 50.0 % | +0.117 [-0.283, +0.555] | -0.078 [-0.472, +0.359] | -0.273 [-0.700, +0.165] | -0.263 | +0.185 [-0.285, +0.680] | +0.90 |
| ETH | H1 | v1 | 200 | 2 | 39.5 % | -0.098 [-0.284, +0.108] | -0.407 [-0.596, -0.203] | -0.717 [-0.899, -0.517] | -0.286 | -0.122 [-0.326, +0.095] | -1.19 |
| ETH | H4 | v1 | 41 | 0 | 41.5 % | +0.046 [-0.382, +0.567] | -0.097 [-0.505, +0.383] | -0.240 [-0.645, +0.255] | -0.197 | +0.100 [-0.370, +0.627] | +0.41 |
| SOL | H1 | v1 | 206 | 0 | 40.3 % | -0.004 [-0.204, +0.208] | -0.206 [-0.417, -0.000] | -0.407 [-0.597, -0.195] | -0.154 | -0.052 [-0.254, +0.175] | -0.49 |
| SOL | H4 | v1 | 42 | 0 | 47.6 % | +0.137 [-0.416, +0.671] | +0.034 [-0.546, +0.596] | -0.069 [-0.653, +0.477] | -0.182 | +0.216 [-0.328, +0.752] | +0.97 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | H1 | TRAIN | 343 | 47 | 0 | 1 | 193 | 76 | 26 | 0 | 0 | 0.267 | 1.09 |
| BTC | H1 | VALIDATE | 249 | 34 | 0 | 0 | 146 | 54 | 15 | 0 | 0 | 0.354 | 1.09 |
| BTC | H4 | TRAIN | 57 | 9 | 0 | 0 | 38 | 7 | 3 | 0 | 0 | 0.159 | 1.05 |
| BTC | H4 | VALIDATE | 64 | 4 | 0 | 0 | 35 | 16 | 9 | 0 | 0 | 0.186 | 1.11 |
| ETH | H1 | TRAIN | 315 | 56 | 0 | 2 | 161 | 80 | 14 | 2 | 0 | 0.231 | 1.07 |
| ETH | H1 | VALIDATE | 229 | 27 | 0 | 2 | 135 | 47 | 18 | 0 | 0 | 0.282 | 1.10 |
| ETH | H4 | TRAIN | 55 | 7 | 0 | 0 | 31 | 12 | 5 | 0 | 0 | 0.120 | 1.09 |
| ETH | H4 | VALIDATE | 49 | 8 | 0 | 0 | 26 | 11 | 4 | 0 | 0 | 0.133 | 1.06 |
| SOL | H1 | TRAIN | 307 | 40 | 0 | 1 | 180 | 65 | 14 | 6 | 1 | 0.132 | 1.08 |
| SOL | H1 | VALIDATE | 245 | 39 | 0 | 0 | 135 | 54 | 17 | 0 | 0 | 0.191 | 1.09 |
| SOL | H4 | TRAIN | 61 | 9 | 0 | 0 | 24 | 22 | 4 | 2 | 0 | 0.081 | 1.08 |
| SOL | H4 | VALIDATE | 51 | 9 | 0 | 0 | 26 | 14 | 2 | 0 | 0 | 0.101 | 1.06 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | H1 | TRAIN | 295 | 1 | 1 | +0.022 | +0.019 | +0.019 | -0.323 | -0.329 | -0.329 |
| BTC | H1 | VALIDATE | 215 | 0 | 0 | -0.053 | -0.053 | -0.053 | -0.472 | -0.472 | -0.472 |
| BTC | H4 | TRAIN | 48 | 0 | 0 | -0.418 | -0.418 | -0.418 | -0.606 | -0.606 | -0.606 |
| BTC | H4 | VALIDATE | 60 | 0 | 0 | +0.117 | +0.117 | +0.117 | -0.078 | -0.078 | -0.078 |
| ETH | H1 | TRAIN | 255 | 2 | 0 | +0.117 | +0.117 | +0.108 | -0.182 | -0.182 | -0.192 |
| ETH | H1 | VALIDATE | 200 | 2 | 2 | -0.098 | -0.107 | -0.107 | -0.407 | -0.418 | -0.418 |
| ETH | H4 | TRAIN | 48 | 0 | 0 | +0.027 | +0.027 | +0.027 | -0.111 | -0.111 | -0.111 |
| ETH | H4 | VALIDATE | 41 | 0 | 0 | +0.046 | +0.046 | +0.046 | -0.097 | -0.097 | -0.097 |
| SOL | H1 | TRAIN | 259 | 1 | 1 | -0.082 | -0.086 | -0.086 | -0.239 | -0.243 | -0.243 |
| SOL | H1 | VALIDATE | 206 | 0 | 0 | -0.004 | -0.004 | -0.004 | -0.206 | -0.206 | -0.206 |
| SOL | H4 | TRAIN | 50 | 0 | 0 | +0.603 | +0.603 | +0.603 | +0.515 | +0.515 | +0.515 |
| SOL | H4 | VALIDATE | 42 | 0 | 0 | +0.137 | +0.137 | +0.137 | +0.034 | +0.034 | +0.034 |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | H1 | TRAIN | +0.022 | -0.003 | +0.025 [-0.173, +0.234] | +0.346 | +0.317 |
| BTC | H1 | VALIDATE | -0.053 | +0.026 | -0.079 [-0.311, +0.156] | +0.419 | +0.389 |
| BTC | H4 | TRAIN | -0.418 | +0.007 | -0.424 [-0.830, +0.032] | +0.189 | +0.160 |
| BTC | H4 | VALIDATE | +0.117 | -0.072 | +0.189 [-0.244, +0.677] | +0.195 | +0.191 |
| ETH | H1 | TRAIN | +0.117 | +0.013 | +0.104 [-0.109, +0.319] | +0.299 | +0.269 |
| ETH | H1 | VALIDATE | -0.098 | +0.008 | -0.106 [-0.299, +0.106] | +0.310 | +0.294 |
| ETH | H4 | TRAIN | +0.027 | -0.045 | +0.072 [-0.410, +0.602] | +0.138 | +0.131 |
| ETH | H4 | VALIDATE | +0.046 | -0.057 | +0.103 [-0.367, +0.624] | +0.143 | +0.140 |
| SOL | H1 | TRAIN | -0.082 | +0.007 | -0.089 [-0.287, +0.111] | +0.156 | +0.152 |
| SOL | H1 | VALIDATE | -0.004 | +0.037 | -0.041 [-0.244, +0.173] | +0.202 | +0.191 |
| SOL | H4 | TRAIN | +0.603 | +0.125 | +0.478 [-0.072, +1.024] | +0.087 | +0.083 |
| SOL | H4 | VALIDATE | +0.137 | -0.086 | +0.223 [-0.360, +0.784] | +0.103 | +0.096 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ |
|---|---|---|---|---|---|
| BTC | H1 | 6493 | 5000 | 101 | 0 |
| BTC | H4 | 1623 | 1623 | 18 | 0 |
| ETH | H1 | 6493 | 5000 | 84 | 0 |
| ETH | H4 | 1623 | 1623 | 11 | 0 |
| SOL | H1 | 6039 | 5000 | 61 | 0 |
| SOL | H4 | 1509 | 1510 | 21 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | H1 | DOWN/HIGH/WEEKDAY | 13 | -0.220 | -0.491 | — | -0.096 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKEND | 2 | +0.293 | -0.093 | — | -0.261 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKDAY | 4 | +0.580 | -0.014 | — | +0.554 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 67 | -0.384 | -0.693 | [-0.996, -0.356] | -0.358 | THIN (under 100) |
| BTC | H1 | FLAT/HIGH/WEEKEND | 8 | -1.000 | -1.434 | — | -0.995 | CANNOT SEPARATE |
| BTC | H1 | FLAT/LOW/WEEKDAY | 39 | +0.130 | -0.354 | [-0.718, +0.111] | +0.005 | THIN (under 100) |
| BTC | H1 | FLAT/LOW/WEEKEND | 10 | +0.471 | -0.537 | — | +0.154 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKDAY | 20 | -0.100 | -0.415 | [-0.887, +0.127] | -0.200 | THIN (under 100) |
| BTC | H1 | UP/HIGH/WEEKEND | 11 | +1.292 | +0.728 | — | +0.919 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKDAY | 31 | +0.096 | -0.298 | [-0.857, +0.189] | +0.104 | THIN (under 100) |
| BTC | H1 | UP/LOW/WEEKEND | 10 | -0.256 | -0.817 | — | -0.308 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKDAY | 5 | -0.737 | -0.887 | — | -1.263 | CANNOT SEPARATE |
| BTC | H4 | DOWN/LOW/WEEKDAY | 3 | +0.142 | -0.125 | — | +0.333 | CANNOT SEPARATE |
| BTC | H4 | DOWN/LOW/WEEKEND | 1 | -1.000 | -1.275 | — | +0.070 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKDAY | 14 | +0.402 | +0.251 | — | +0.470 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKEND | 2 | -0.269 | -0.425 | — | +0.078 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKDAY | 16 | +0.250 | +0.030 | — | +0.267 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKEND | 3 | +0.114 | -0.096 | — | +0.426 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKDAY | 3 | -0.660 | -0.787 | — | -0.626 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKEND | 1 | +1.665 | +1.427 | — | +0.897 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKDAY | 9 | +0.243 | +0.044 | — | +0.531 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKEND | 3 | -0.017 | -0.306 | — | +0.080 | CANNOT SEPARATE |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 39 | -0.350 | -0.567 | [-0.910, -0.239] | -0.305 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKEND | 9 | -0.108 | -0.465 | — | +0.093 | CANNOT SEPARATE |
| ETH | H1 | DOWN/LOW/WEEKDAY | 3 | +0.114 | -0.321 | — | -0.171 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 38 | -0.395 | -0.689 | [-1.038, -0.290] | -0.445 | THIN (under 100) |
| ETH | H1 | FLAT/HIGH/WEEKEND | 15 | -0.268 | -0.693 | — | -0.396 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKDAY | 20 | +0.278 | -0.074 | [-0.725, +0.821] | +0.267 | THIN (under 100) |
| ETH | H1 | FLAT/LOW/WEEKEND | 10 | +0.283 | -0.297 | — | +0.157 | CANNOT SEPARATE |
| ETH | H1 | UP/HIGH/WEEKDAY | 32 | -0.247 | -0.488 | [-0.848, -0.066] | -0.249 | THIN (under 100) |
| ETH | H1 | UP/HIGH/WEEKEND | 13 | +0.491 | +0.117 | — | +0.533 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKDAY | 15 | +0.096 | -0.156 | — | +0.011 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKEND | 6 | +0.903 | +0.539 | — | +0.678 | CANNOT SEPARATE |
| ETH | H4 | DOWN/HIGH/WEEKDAY | 7 | +0.922 | +0.803 | — | +1.069 | CANNOT SEPARATE |
| ETH | H4 | DOWN/HIGH/WEEKEND | 2 | +0.455 | +0.355 | — | +0.261 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKDAY | 11 | +0.215 | +0.076 | — | +0.199 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKEND | 4 | -0.306 | -0.476 | — | -0.233 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKDAY | 6 | -0.404 | -0.590 | — | -0.379 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKEND | 1 | +1.490 | +1.282 | — | +2.021 | CANNOT SEPARATE |
| ETH | H4 | UP/HIGH/WEEKDAY | 8 | -0.461 | -0.588 | — | -0.223 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKDAY | 2 | -1.000 | -1.138 | — | -1.564 | CANNOT SEPARATE |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 24 | -0.379 | -0.556 | [-0.927, -0.105] | -0.517 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKEND | 6 | +0.392 | +0.108 | — | +0.000 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKDAY | 8 | -0.072 | -0.297 | — | +0.139 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKEND | 3 | -0.026 | -0.369 | — | +0.096 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 12 | -0.444 | -0.623 | — | -0.213 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKEND | 3 | +1.087 | +0.863 | — | +1.041 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKDAY | 28 | -0.095 | -0.337 | [-0.865, +0.418] | -0.052 | THIN (under 100) |
| SOL | H1 | FLAT/LOW/WEEKEND | 5 | +0.840 | +0.473 | — | +0.769 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKDAY | 28 | -0.478 | -0.618 | [-1.000, -0.125] | -0.432 | THIN (under 100) |
| SOL | H1 | UP/HIGH/WEEKEND | 10 | +1.032 | +0.872 | — | +0.866 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKDAY | 66 | +0.156 | -0.024 | [-0.414, +0.392] | +0.041 | THIN (under 100) |
| SOL | H1 | UP/LOW/WEEKEND | 13 | -0.012 | -0.311 | — | -0.145 | CANNOT SEPARATE |
| SOL | H4 | DOWN/HIGH/WEEKDAY | 5 | -0.332 | -0.413 | — | +0.009 | CANNOT SEPARATE |
| SOL | H4 | DOWN/HIGH/WEEKEND | 3 | -0.150 | -0.260 | — | +0.013 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKDAY | 2 | +0.278 | +0.171 | — | +0.158 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKEND | 1 | +2.468 | +2.384 | — | +2.370 | CANNOT SEPARATE |
| SOL | H4 | FLAT/HIGH/WEEKDAY | 5 | +0.137 | +0.048 | — | +0.188 | CANNOT SEPARATE |
| SOL | H4 | FLAT/HIGH/WEEKEND | 2 | +2.341 | +2.225 | — | +2.251 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKDAY | 8 | +0.198 | +0.076 | — | +0.017 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKEND | 1 | -1.000 | -1.183 | — | -0.715 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKDAY | 4 | +0.946 | +0.881 | — | +1.218 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKEND | 1 | -1.000 | -1.109 | — | -0.039 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKDAY | 8 | -0.235 | -0.345 | — | -0.289 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKEND | 2 | -1.000 | -1.105 | — | -0.534 | CANNOT SEPARATE |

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
| BTC | H1 | v1 | 215 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.079 [-0.311, +0.156]) |
| BTC | H4 | v1 | 60 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.189 [-0.244, +0.677]) |
| ETH | H1 | v1 | 200 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.106 [-0.299, +0.106]) |
| ETH | H4 | v1 | 41 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.103 [-0.367, +0.624]) |
| SOL | H1 | v1 | 206 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.041 [-0.244, +0.173]) |
| SOL | H4 | v1 | 42 | **NOT ROBUST** | THIN: under 100, not enough to judge | net x1 lower bound <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.223 [-0.360, +0.784]) |

Chance alone at 5 % over 6 combinations: about 0.30 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
