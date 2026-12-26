# Strategy asia-sweep-v1 (plan 5.11) — P1 offline report — USD-M PERPETUAL

Generated 2026-12-26T17:52:09Z · version `p1-strat-perp-v1` · run wall-clock 2.0 s · market PERP · venue Binance · source data.binance.vision USD-M futures 1m klines + fundingRate.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/asia_sweep_perp.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 6 asset x timeframe combinations the PROVISIONAL verdicts are: NOT ROBUST: 6. See section 7.

## 2. Required data source

Binance USD-M PERPETUAL 1m klines and the funding-rate history, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance's USD-M perpetual's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

Ported from the SignalMesh Terminal `strategies.py` (commit ae89d33); a test compares every plan with the Terminal's own function on seeded bars. The Terminal runs it on these timeframes only, and so does this study. **One variant: tested as it is, nothing searched.** A ZONE plan is judged as a LIMIT at the NEAR edge of its zone (maker fee), cancelled when a bar of the study timeframe closes beyond the stop before the fill. The Terminal's own scoring has no fees; this one charges them.

- **Setup:** the range of 00:00–06:00 UTC (at least 80 % of its bars present, not wider than 1.2 x the 14-day ATR of UTC days); between 07:00 and 10:00 UTC a bar trades at least 0.2 ATR beyond that range and closes back inside it. The first such bar of the day only.
- **Plan:** zone = the middle of that bar and 0.05 ATR beyond; stop = the bar's extreme ∓ 0.3 ATR; TP1 = the other side of the Asian range; TP2 = the previous UTC day's high / low when it lies beyond TP1, else 2R; 12 hours.
- **Its premise is a forex one** (a quiet Asian session swept by London); crypto trades through those hours. Tested, not assumed.

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL| − funding; cost = fee in (2 bps maker for a limit, 5 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `version` | why |
|---|---|---|---|
| BTC | M15 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| BTC | H1 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | M15 | v1 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.52 |
| ETH | H1 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | M15 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| SOL | H1 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 1 (v1); combinations (asset x timeframe) tested: 6; variant runs in total: 6. If nothing here had any edge, a 5 % test over 6 combinations would still pass about **0.30** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | v1 **selected** | 337 | 6 | 14.2 % | -0.256 [-0.464, -0.046] | -0.688 [-0.910, -0.453] | -1.122 [-1.378, -0.860] | -0.473 | -0.215 [-0.443, +0.022] | -1.75 |
| BTC | H1 | v1 **selected** | 233 | 1 | 24.5 % | -0.255 [-0.423, -0.071] | -0.461 [-0.628, -0.290] | -0.668 [-0.841, -0.473] | -0.209 | -0.252 [-0.427, -0.063] | -2.48 |
| ETH | M15 | v1 **selected** | 335 | 6 | 20.9 % | +0.092 [-0.183, +0.386] | -0.241 [-0.508, +0.057] | -0.577 [-0.856, -0.262] | -0.320 | +0.079 [-0.215, +0.381] | +0.52 |
| ETH | H1 | v1 **selected** | 237 | 1 | 30.0 % | -0.036 [-0.227, +0.179] | -0.195 [-0.382, +0.016] | -0.354 [-0.561, -0.148] | -0.169 | -0.025 [-0.225, +0.183] | -0.23 |
| SOL | M15 | v1 **selected** | 317 | 0 | 15.1 % | -0.043 [-0.302, +0.235] | -0.256 [-0.509, +0.055] | -0.467 [-0.731, -0.176] | -0.195 | -0.061 [-0.337, +0.221] | -0.43 |
| SOL | H1 | v1 **selected** | 210 | 2 | 18.1 % | -0.260 [-0.470, -0.039] | -0.372 [-0.580, -0.121] | -0.482 [-0.684, -0.252] | -0.116 | -0.255 [-0.481, -0.017] | -2.42 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | v1 | 264 | 1 | 12.5 % | -0.317 [-0.554, -0.070] | -0.952 [-1.199, -0.699] | -1.589 [-1.835, -1.318] | -0.554 | -0.398 [-0.657, -0.122] | -2.82 |
| BTC | H1 | v1 | 184 | 0 | 26.6 % | -0.001 [-0.251, +0.264] | -0.301 [-0.556, -0.035] | -0.604 [-0.880, -0.325] | -0.228 | -0.073 [-0.325, +0.198] | -0.55 |
| ETH | M15 | v1 | 269 | 3 | 13.4 % | -0.052 [-0.374, +0.313] | -0.478 [-0.818, -0.137] | -0.906 [-1.251, -0.559] | -0.340 | -0.138 [-0.475, +0.216] | -0.78 |
| ETH | H1 | v1 | 170 | 0 | 22.9 % | -0.179 [-0.375, +0.024] | -0.383 [-0.582, -0.175] | -0.589 [-0.805, -0.386] | -0.235 | -0.148 [-0.345, +0.050] | -1.17 |
| SOL | M15 | v1 | 261 | 1 | 14.2 % | -0.169 [-0.440, +0.130] | -0.461 [-0.748, -0.166] | -0.753 [-1.049, -0.449] | -0.277 | -0.183 [-0.480, +0.131] | -1.17 |
| SOL | H1 | v1 | 169 | 0 | 24.3 % | -0.105 [-0.320, +0.130] | -0.242 [-0.467, -0.014] | -0.380 [-0.614, -0.150] | -0.178 | -0.065 [-0.302, +0.176] | -0.48 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | TRAIN | 362 | 19 | 0 | 6 | 291 | 19 | 27 | 0 | 0 | 0.320 | 1.03 |
| BTC | M15 | VALIDATE | 280 | 15 | 0 | 1 | 233 | 12 | 19 | 0 | 0 | 0.540 | 0.94 |
| BTC | H1 | TRAIN | 249 | 15 | 0 | 1 | 170 | 23 | 40 | 0 | 0 | 0.158 | 0.88 |
| BTC | H1 | VALIDATE | 192 | 8 | 0 | 0 | 122 | 20 | 42 | 0 | 0 | 0.250 | 0.79 |
| ETH | M15 | TRAIN | 355 | 14 | 0 | 6 | 273 | 28 | 34 | 0 | 0 | 0.264 | 0.97 |
| ETH | M15 | VALIDATE | 280 | 8 | 0 | 3 | 232 | 14 | 23 | 0 | 0 | 0.372 | 0.95 |
| ETH | H1 | TRAIN | 248 | 10 | 0 | 1 | 165 | 36 | 36 | 0 | 0 | 0.119 | 0.85 |
| ETH | H1 | VALIDATE | 184 | 14 | 0 | 0 | 124 | 13 | 33 | 0 | 0 | 0.178 | 0.81 |
| SOL | M15 | TRAIN | 332 | 15 | 0 | 0 | 260 | 19 | 38 | 0 | 0 | 0.185 | 0.96 |
| SOL | M15 | VALIDATE | 271 | 9 | 0 | 1 | 229 | 16 | 16 | 0 | 0 | 0.277 | 0.89 |
| SOL | H1 | TRAIN | 234 | 22 | 0 | 2 | 158 | 16 | 36 | 0 | 0 | 0.098 | 0.82 |
| SOL | H1 | VALIDATE | 179 | 10 | 0 | 0 | 122 | 14 | 33 | 0 | 0 | 0.124 | 0.81 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M15 | TRAIN | 337 | 6 | 6 | -0.256 | -0.269 | -0.269 | -0.688 | -0.703 | -0.703 |
| BTC | M15 | VALIDATE | 264 | 1 | 1 | -0.317 | -0.320 | -0.320 | -0.952 | -0.955 | -0.955 |
| BTC | H1 | TRAIN | 233 | 1 | 1 | -0.255 | -0.258 | -0.258 | -0.461 | -0.465 | -0.465 |
| BTC | H1 | VALIDATE | 184 | 0 | 0 | -0.001 | -0.001 | -0.001 | -0.301 | -0.301 | -0.301 |
| ETH | M15 | TRAIN | 335 | 6 | 6 | +0.092 | +0.072 | +0.072 | -0.241 | -0.269 | -0.269 |
| ETH | M15 | VALIDATE | 269 | 3 | 3 | -0.052 | -0.062 | -0.062 | -0.478 | -0.488 | -0.488 |
| ETH | H1 | TRAIN | 237 | 1 | 1 | -0.036 | -0.041 | -0.041 | -0.195 | -0.199 | -0.199 |
| ETH | H1 | VALIDATE | 170 | 0 | 0 | -0.179 | -0.179 | -0.179 | -0.383 | -0.383 | -0.383 |
| SOL | M15 | TRAIN | 317 | 0 | 0 | -0.043 | -0.043 | -0.043 | -0.256 | -0.256 | -0.256 |
| SOL | M15 | VALIDATE | 261 | 1 | 1 | -0.169 | -0.172 | -0.172 | -0.461 | -0.467 | -0.467 |
| SOL | H1 | TRAIN | 210 | 2 | 2 | -0.260 | -0.267 | -0.267 | -0.372 | -0.379 | -0.379 |
| SOL | H1 | VALIDATE | 169 | 0 | 0 | -0.105 | -0.105 | -0.105 | -0.242 | -0.242 | -0.242 |

### 5.3f Funding (selected variant): the holding cost inside net R

| asset | tf | segment | mean funding in R (+ = paid) | settlements per trade | trades that met a settlement |
|---|---|---|---|---|---|
| BTC | M15 | TRAIN | -0.0011 | 0.32 | 29.7 % |
| BTC | M15 | VALIDATE | -0.0025 | 0.30 | 27.7 % |
| BTC | H1 | TRAIN | -0.0002 | 0.29 | 29.2 % |
| BTC | H1 | VALIDATE | -0.0019 | 0.34 | 33.7 % |
| ETH | M15 | TRAIN | -0.0026 | 0.35 | 33.4 % |
| ETH | M15 | VALIDATE | -0.0032 | 0.32 | 29.0 % |
| ETH | H1 | TRAIN | -0.0009 | 0.27 | 27.4 % |
| ETH | H1 | VALIDATE | -0.0012 | 0.31 | 31.2 % |
| SOL | M15 | TRAIN | +0.0033 | 0.38 | 34.4 % |
| SOL | M15 | VALIDATE | -0.0009 | 0.34 | 30.7 % |
| SOL | H1 | TRAIN | +0.0012 | 0.29 | 28.6 % |
| SOL | H1 | VALIDATE | -0.0006 | 0.30 | 29.6 % |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | M15 | TRAIN | -0.256 | -0.094 | -0.161 [-0.385, +0.058] | +0.433 | +0.379 |
| BTC | M15 | VALIDATE | -0.317 | -0.035 | -0.282 [-0.530, -0.007] | +0.635 | +0.519 |
| BTC | H1 | TRAIN | -0.255 | -0.013 | -0.242 [-0.423, -0.059] | +0.206 | +0.196 |
| BTC | H1 | VALIDATE | -0.001 | +0.041 | -0.042 [-0.290, +0.244] | +0.300 | +0.269 |
| ETH | M15 | TRAIN | +0.092 | -0.027 | +0.118 [-0.154, +0.420] | +0.333 | +0.293 |
| ETH | M15 | VALIDATE | -0.052 | +0.023 | -0.075 [-0.402, +0.289] | +0.426 | +0.363 |
| ETH | H1 | TRAIN | -0.036 | -0.020 | -0.017 [-0.211, +0.193] | +0.158 | +0.149 |
| ETH | H1 | VALIDATE | -0.179 | -0.050 | -0.129 [-0.331, +0.082] | +0.204 | +0.185 |
| SOL | M15 | TRAIN | -0.043 | +0.001 | -0.044 [-0.310, +0.229] | +0.214 | +0.196 |
| SOL | M15 | VALIDATE | -0.169 | -0.021 | -0.148 [-0.444, +0.160] | +0.291 | +0.256 |
| SOL | H1 | TRAIN | -0.260 | -0.010 | -0.250 [-0.457, -0.010] | +0.112 | +0.106 |
| SOL | H1 | VALIDATE | -0.105 | -0.048 | -0.056 [-0.297, +0.186] | +0.137 | +0.129 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ |
|---|---|---|---|---|---|
| BTC | M15 | 30000 | 5000 | 105 | 0 |
| BTC | H1 | 13140 | 5000 | 127 | 0 |
| ETH | M15 | 30000 | 5000 | 97 | 0 |
| ETH | H1 | 13140 | 5000 | 128 | 0 |
| SOL | M15 | 25426 | 5000 | 76 | 0 |
| SOL | H1 | 6356 | 5000 | 50 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | M15 | DOWN/HIGH/WEEKDAY | 14 | -1.000 | -1.385 | — | -1.189 | CANNOT SEPARATE |
| BTC | M15 | DOWN/HIGH/WEEKEND | 11 | +0.408 | -0.366 | — | +0.015 | CANNOT SEPARATE |
| BTC | M15 | DOWN/LOW/WEEKDAY | 1 | -1.000 | -1.834 | — | -0.195 | CANNOT SEPARATE |
| BTC | M15 | DOWN/LOW/WEEKEND | 1 | -1.000 | -2.375 | — | -1.433 | CANNOT SEPARATE |
| BTC | M15 | FLAT/HIGH/WEEKDAY | 54 | -0.701 | -1.144 | [-1.453, -0.718] | -0.798 | THIN (under 100) |
| BTC | M15 | FLAT/HIGH/WEEKEND | 22 | -0.059 | -0.810 | [-1.683, +0.433] | -0.228 | THIN (under 100) |
| BTC | M15 | FLAT/LOW/WEEKDAY | 49 | -0.107 | -0.759 | [-1.351, +0.069] | -0.204 | THIN (under 100) |
| BTC | M15 | FLAT/LOW/WEEKEND | 23 | -0.664 | -1.927 | [-2.483, -1.126] | -0.686 | THIN (under 100) |
| BTC | M15 | UP/HIGH/WEEKDAY | 29 | +0.294 | -0.105 | [-1.066, +1.023] | +0.255 | THIN (under 100) |
| BTC | M15 | UP/HIGH/WEEKEND | 13 | -0.310 | -0.917 | — | -0.022 | CANNOT SEPARATE |
| BTC | M15 | UP/LOW/WEEKDAY | 37 | -0.358 | -0.947 | [-1.543, -0.301] | -0.432 | THIN (under 100) |
| BTC | M15 | UP/LOW/WEEKEND | 10 | -0.379 | -1.262 | — | -0.417 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKDAY | 8 | -0.688 | -0.861 | — | -0.790 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKEND | 8 | +0.850 | +0.452 | — | +0.864 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKDAY | 2 | -1.000 | -1.529 | — | -1.908 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKEND | 1 | -1.000 | -1.598 | — | -1.462 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 38 | -0.284 | -0.507 | [-1.034, +0.229] | -0.232 | THIN (under 100) |
| BTC | H1 | FLAT/HIGH/WEEKEND | 18 | -0.361 | -0.709 | — | -0.605 | CANNOT SEPARATE |
| BTC | H1 | FLAT/LOW/WEEKDAY | 36 | +0.237 | -0.066 | [-0.710, +0.659] | +0.053 | THIN (under 100) |
| BTC | H1 | FLAT/LOW/WEEKEND | 14 | -0.420 | -0.997 | — | -0.211 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKDAY | 24 | +0.448 | +0.290 | [-0.443, +0.991] | +0.240 | THIN (under 100) |
| BTC | H1 | UP/HIGH/WEEKEND | 7 | +0.149 | -0.197 | — | +0.018 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKDAY | 19 | +0.264 | +0.005 | — | +0.265 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKEND | 9 | -0.066 | -0.534 | — | +0.123 | CANNOT SEPARATE |
| ETH | M15 | DOWN/HIGH/WEEKDAY | 46 | +0.166 | -0.146 | [-0.968, +0.826] | +0.139 | THIN (under 100) |
| ETH | M15 | DOWN/HIGH/WEEKEND | 20 | +0.620 | +0.203 | [-0.772, +1.198] | +0.461 | THIN (under 100) |
| ETH | M15 | DOWN/LOW/WEEKDAY | 4 | -1.000 | -1.774 | — | -1.318 | CANNOT SEPARATE |
| ETH | M15 | DOWN/LOW/WEEKEND | 1 | -1.000 | -2.288 | — | -0.619 | CANNOT SEPARATE |
| ETH | M15 | FLAT/HIGH/WEEKDAY | 40 | -0.064 | -0.443 | [-1.226, +0.608] | -0.346 | THIN (under 100) |
| ETH | M15 | FLAT/HIGH/WEEKEND | 13 | -1.000 | -1.593 | — | -1.027 | CANNOT SEPARATE |
| ETH | M15 | FLAT/LOW/WEEKDAY | 27 | -0.068 | -0.553 | [-1.491, +1.074] | -0.281 | THIN (under 100) |
| ETH | M15 | FLAT/LOW/WEEKEND | 17 | -0.493 | -1.372 | — | -0.246 | CANNOT SEPARATE |
| ETH | M15 | UP/HIGH/WEEKDAY | 47 | -0.165 | -0.525 | [-1.085, +0.180] | -0.265 | THIN (under 100) |
| ETH | M15 | UP/HIGH/WEEKEND | 21 | +0.037 | -0.375 | [-1.433, +1.214] | +0.115 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKDAY | 25 | +0.375 | +0.056 | [-1.300, +1.997] | +0.242 | THIN (under 100) |
| ETH | M15 | UP/LOW/WEEKEND | 8 | -0.709 | -1.069 | — | -0.490 | CANNOT SEPARATE |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 30 | -0.530 | -0.689 | [-1.089, -0.211] | -0.487 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKEND | 11 | +0.728 | +0.513 | — | +0.764 | CANNOT SEPARATE |
| ETH | H1 | DOWN/LOW/WEEKDAY | 2 | -1.000 | -1.302 | — | -0.944 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 23 | -0.110 | -0.285 | [-0.953, +0.629] | -0.163 | THIN (under 100) |
| ETH | H1 | FLAT/HIGH/WEEKEND | 9 | -1.000 | -1.262 | — | -0.897 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKDAY | 18 | -0.002 | -0.212 | — | -0.114 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKEND | 12 | +0.015 | -0.408 | — | +0.062 | CANNOT SEPARATE |
| ETH | H1 | UP/HIGH/WEEKDAY | 28 | -0.197 | -0.372 | [-0.920, +0.313] | -0.110 | THIN (under 100) |
| ETH | H1 | UP/HIGH/WEEKEND | 16 | -0.174 | -0.390 | — | +0.024 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKDAY | 16 | +0.165 | +0.003 | — | +0.119 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKEND | 5 | -0.694 | -0.859 | — | -0.637 | CANNOT SEPARATE |
| SOL | M15 | DOWN/HIGH/WEEKDAY | 34 | +0.175 | -0.065 | [-1.029, +0.981] | +0.235 | THIN (under 100) |
| SOL | M15 | DOWN/HIGH/WEEKEND | 14 | +0.321 | -0.019 | — | +0.323 | CANNOT SEPARATE |
| SOL | M15 | DOWN/LOW/WEEKDAY | 14 | -0.106 | -0.440 | — | -0.097 | CANNOT SEPARATE |
| SOL | M15 | DOWN/LOW/WEEKEND | 7 | -1.000 | -1.404 | — | -1.099 | CANNOT SEPARATE |
| SOL | M15 | FLAT/HIGH/WEEKDAY | 14 | +0.412 | +0.168 | — | +0.560 | CANNOT SEPARATE |
| SOL | M15 | FLAT/HIGH/WEEKEND | 9 | -1.000 | -1.313 | — | -1.050 | CANNOT SEPARATE |
| SOL | M15 | FLAT/LOW/WEEKDAY | 29 | -0.712 | -1.084 | [-1.399, -0.674] | -0.826 | THIN (under 100) |
| SOL | M15 | FLAT/LOW/WEEKEND | 14 | -0.491 | -0.906 | — | -0.761 | CANNOT SEPARATE |
| SOL | M15 | UP/HIGH/WEEKDAY | 35 | +0.304 | +0.116 | [-0.733, +1.142] | +0.471 | THIN (under 100) |
| SOL | M15 | UP/HIGH/WEEKEND | 17 | -0.107 | -0.334 | — | -0.047 | CANNOT SEPARATE |
| SOL | M15 | UP/LOW/WEEKDAY | 59 | -0.187 | -0.472 | [-1.004, +0.160] | -0.311 | THIN (under 100) |
| SOL | M15 | UP/LOW/WEEKEND | 15 | -0.877 | -1.246 | — | -0.826 | CANNOT SEPARATE |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 22 | +0.520 | +0.396 | [-0.324, +1.224] | +0.408 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKEND | 8 | +0.884 | +0.721 | — | +1.119 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKDAY | 5 | -0.858 | -0.989 | — | -0.556 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKEND | 1 | -1.000 | -1.149 | — | -0.959 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 11 | -0.531 | -0.666 | — | -0.567 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKEND | 6 | -1.000 | -1.177 | — | -1.070 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKDAY | 21 | -0.344 | -0.524 | [-1.181, +0.268] | -0.372 | THIN (under 100) |
| SOL | H1 | FLAT/LOW/WEEKEND | 9 | -0.099 | -0.314 | — | +0.091 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKDAY | 25 | -0.060 | -0.150 | [-0.786, +0.585] | -0.021 | THIN (under 100) |
| SOL | H1 | UP/HIGH/WEEKEND | 14 | +0.424 | +0.313 | — | +0.541 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKDAY | 40 | -0.296 | -0.432 | [-0.819, +0.070] | -0.224 | THIN (under 100) |
| SOL | H1 | UP/LOW/WEEKEND | 7 | -0.510 | -0.631 | — | -0.511 | CANNOT SEPARATE |

## 6. Known limits

- **None of the Terminal's strategies is validated even on MT5 data** (its own code says NOT PROVEN); this is their first test with fees.
- One variant and the Terminal's own timeframes: 3 assets x the timeframes shown. Nothing was selected, so TRAIN is a second sample rather than a training set; the verdict still reads VALIDATE only.
- A plan the Terminal marks not recordable (made in the first bars of a loaded series) is left out here too; here "loaded series" is a contiguous run of complete bars.
- Daily and 4h context is built on the UTC grid from Binance bars; the Terminal's is the broker's. No result here says anything about the MT5 version.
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

| asset | tf | `version` | n (VALIDATE) | verdict | flag | why | gross R: real vs random twins (diagnostic) |
|---|---|---|---|---|---|---|---|
| BTC | M15 | v1 | 264 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | real gross BELOW the twins' (-0.282, upper bound -0.007) |
| BTC | H1 | v1 | 184 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.042 [-0.290, +0.244]) |
| ETH | M15 | v1 | 269 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.075 [-0.402, +0.289]) |
| ETH | H1 | v1 | 170 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.129 [-0.331, +0.082]) |
| SOL | M15 | v1 | 261 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.148 [-0.444, +0.160]) |
| SOL | H1 | v1 | 169 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.056 [-0.297, +0.186]) |

Chance alone at 5 % over 6 combinations: about 0.30 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
