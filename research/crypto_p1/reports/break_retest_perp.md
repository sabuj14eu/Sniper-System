# Strategy break-retest-v1 (plan 5.11) — P1 offline report — USD-M PERPETUAL

Generated 2026-12-26T17:52:12Z · version `p1-strat-perp-v1` · run wall-clock 1.3 s · market PERP · venue Binance · source data.binance.vision USD-M futures 1m klines + fundingRate.
Search period 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. Every number below was read from `reports/break_retest_perp.json`, written by the run named above.

## 1. Suitable for crypto?

**As a calculation: yes** — it needs closed OHLC only, every distance is in ATR or is a level of the series, the day is the UTC day, and it runs on BTC, ETH and SOL alike (no symbol table, no session, no broker hours).
**As a plan to trade: decided by the test, not by this sentence.** Of 6 asset x timeframe combinations the PROVISIONAL verdicts are: NOT ROBUST: 6. See section 7.

## 2. Required data source

Binance USD-M PERPETUAL 1m klines and the funding-rate history, `data.binance.vision` public archive (monthly zips, each verified against the archive's own sha256 `.CHECKSUM`), 2020-09-01 00:00 UTC .. 2025-08-31 23:59 UTC. Closed OHLC only; no volume is used by this study. M5 / M15 / H1 / H4 are aggregated here from the 1m bars on the UTC grid, so every timeframe is the same trades. One venue: a result here is Binance's USD-M perpetual's, not "the market's". See `DATA_MANIFEST.md` for files, checksums and holes.

## 3. Calculation method

Ported from the SignalMesh Terminal `strategies.py` (commit ae89d33); a test compares every plan with the Terminal's own function on seeded bars. The Terminal runs it on these timeframes only, and so does this study. **One variant: tested as it is, nothing searched.** A ZONE plan is judged as a LIMIT at the NEAR edge of its zone (maker fee), cancelled when a bar of the study timeframe closes beyond the stop before the fill. The Terminal's own scoring has no fees; this one charges them.

- **Setup:** a bar whose body is over 60 % of its range and whose RSI(14, simple-mean form) is in (55, 72] for a buy / [28, 45) for a sell closes through a confirmed swing (strength 5, within 100 bars) that at least one other swing of its kind touched within 0.25 ATR; the same level not again within 50 bars.
- **Plan:** zone = the broken level and 0.1 ATR beyond; stop = the level ∓ 1 ATR; TP1 = 1.5R; TP2 = the next swing beyond TP1, else 2.5R; 30 bars.

**Judging (the same for every study of P1):** fills on 1m bars by Crypto Hunter's rules — LIMIT needs a trade strictly through it and fills at the limit; STOP fills on a touch (at the open when the minute opened beyond it); entry only on minutes after the setup's bar closed; entry bar also at the stop, or stop and a target in one minute = AMBIGUOUS. Exit: the scanner's rule — whole position to TP2 or SL, TP1 a marker, no stop move, marked to the close at the horizon. R = |planned entry − SL|. net R = gross R − cost x entry / |entry − SL| − funding; cost = fee in (2 bps maker for a limit, 5 bps taker for a stop / market) + fee out (maker at the target, taker at the stop or at expiry) + 5 bps slippage + the ASSUMED spread (BTC 1 bp, ETH 1 bp, SOL 2 bp) per market-order crossing; everything again at cost x2. Baseline K = 20, base RNG seed 20261225 (the full seed of every cell is in the JSON), bootstrap 2000 resamples.

## 4. Recommended starting values (from TRAIN selection only)

"Start value" = the first value to TEST in the next phase, not a recommendation to trade. Chosen on TRAIN by the highest t-statistic of (real net R − matched baseline net R); never by return; nothing positive (or fewer than 20 matched trades) → the first declared value.

| asset | tf | selected `version` | why |
|---|---|---|---|
| BTC | H1 | v1 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.07 |
| BTC | H4 | v1 | no variant had a positive t-statistic on TRAIN with at least 20 matched trades -> the first declared variant |
| ETH | H1 | v1 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.02 |
| ETH | H4 | v1 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.10 |
| SOL | H1 | v1 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.83 |
| SOL | H4 | v1 | highest TRAIN t-statistic of (real net R - matched baseline net R) at cost x1: t = 0.78 |

## 5. Historical results

**Selection bias disclosed:** variants tried per combination: 1 (v1); combinations (asset x timeframe) tested: 6; variant runs in total: 6. If nothing here had any edge, a 5 % test over 6 combinations would still pass about **0.30** of them by chance alone.

### 5.1 TRAIN (2020-09-01 .. 2023-08-31) — every variant

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | H1 | v1 **selected** | 311 | 1 | 39.2 % | +0.006 [-0.174, +0.193] | -0.141 [-0.319, +0.051] | -0.286 [-0.475, -0.093] | -0.147 | +0.006 [-0.174, +0.200] | +0.07 |
| BTC | H4 | v1 **selected** | 74 | 0 | 32.4 % | -0.196 [-0.525, +0.150] | -0.281 [-0.604, +0.089] | -0.358 [-0.679, +0.012] | +0.070 | -0.351 [-0.682, +0.001] | -2.23 |
| ETH | H1 | v1 **selected** | 273 | 1 | 41.4 % | +0.008 [-0.169, +0.217] | -0.129 [-0.317, +0.081] | -0.256 [-0.464, -0.036] | -0.130 | +0.001 [-0.199, +0.219] | +0.02 |
| ETH | H4 | v1 **selected** | 69 | 1 | 46.4 % | +0.053 [-0.299, +0.457] | -0.020 [-0.383, +0.389] | -0.086 [-0.446, +0.307] | -0.040 | +0.020 [-0.397, +0.469] | +0.10 |
| SOL | H1 | v1 **selected** | 259 | 1 | 40.5 % | +0.065 [-0.124, +0.259] | -0.007 [-0.195, +0.190] | -0.081 [-0.282, +0.128] | -0.090 | +0.083 [-0.106, +0.284] | +0.83 |
| SOL | H4 | v1 **selected** | 66 | 0 | 42.4 % | +0.155 [-0.235, +0.599] | +0.115 [-0.266, +0.574] | +0.079 [-0.311, +0.495] | -0.047 | +0.162 [-0.249, +0.627] | +0.78 |

### 5.2 VALIDATE (2023-09-01 .. 2025-08-31) — the selected variant only (the others were NOT computed)

| asset | tf | variant | n | AMBIGUOUS | TP1 reached | gross mean R [95 %] | net mean R x1 [95 %] | net mean R x2 [95 %] | baseline net R x1 | real − baseline x1 [95 %] | t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | H1 | v1 | 218 | 0 | 35.3 % | -0.126 [-0.335, +0.103] | -0.315 [-0.519, -0.107] | -0.503 [-0.703, -0.286] | -0.133 | -0.183 [-0.397, +0.040] | -1.77 |
| BTC | H4 | v1 | 59 | 0 | 40.7 % | -0.054 [-0.407, +0.309] | -0.149 [-0.501, +0.215] | -0.242 [-0.585, +0.110] | -0.117 | -0.032 [-0.397, +0.332] | -0.17 |
| ETH | H1 | v1 | 183 | 2 | 37.7 % | -0.128 [-0.333, +0.106] | -0.272 [-0.495, -0.039] | -0.413 [-0.632, -0.206] | -0.074 | -0.198 [-0.405, +0.033] | -1.82 |
| ETH | H4 | v1 | 37 | 0 | 45.9 % | +0.072 [-0.385, +0.588] | +0.003 [-0.460, +0.520] | -0.061 [-0.514, +0.450] | -0.004 | +0.007 [-0.455, +0.501] | +0.03 |
| SOL | H1 | v1 | 202 | 0 | 41.1 % | +0.095 [-0.125, +0.314] | +0.001 [-0.220, +0.214] | -0.092 [-0.299, +0.131] | -0.088 | +0.089 [-0.134, +0.318] | +0.79 |
| SOL | H4 | v1 | 43 | 0 | 48.8 % | +0.171 [-0.390, +0.684] | +0.119 [-0.436, +0.623] | +0.071 [-0.491, +0.613] | -0.034 | +0.153 [-0.438, +0.700] | +0.62 |

### 5.3 What happened to every plan (selected variant)

| asset | tf | segment | plans judged | UNFILLED | INVALIDATED | AMBIGUOUS | SL | TP2 | EXPIRED (marked) | BREAK (hole) | CENSORED (segment end) | median cost x1 in R | median stop in ATR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | H1 | TRAIN | 356 | 44 | 0 | 1 | 203 | 84 | 24 | 0 | 0 | 0.123 | 1.09 |
| BTC | H1 | VALIDATE | 247 | 29 | 0 | 0 | 151 | 52 | 15 | 0 | 0 | 0.168 | 1.10 |
| BTC | H4 | TRAIN | 87 | 13 | 0 | 0 | 53 | 17 | 4 | 0 | 0 | 0.069 | 1.08 |
| BTC | H4 | VALIDATE | 63 | 4 | 0 | 0 | 39 | 14 | 6 | 0 | 0 | 0.088 | 1.08 |
| ETH | H1 | TRAIN | 324 | 50 | 0 | 1 | 181 | 76 | 16 | 0 | 0 | 0.110 | 1.07 |
| ETH | H1 | VALIDATE | 210 | 25 | 0 | 2 | 129 | 41 | 13 | 0 | 0 | 0.129 | 1.11 |
| ETH | H4 | TRAIN | 82 | 12 | 0 | 1 | 44 | 20 | 5 | 0 | 0 | 0.059 | 1.07 |
| ETH | H4 | VALIDATE | 46 | 9 | 0 | 0 | 23 | 11 | 3 | 0 | 0 | 0.068 | 1.06 |
| SOL | H1 | TRAIN | 304 | 43 | 0 | 1 | 169 | 77 | 13 | 0 | 1 | 0.065 | 1.09 |
| SOL | H1 | VALIDATE | 241 | 39 | 0 | 0 | 128 | 59 | 15 | 0 | 0 | 0.091 | 1.09 |
| SOL | H4 | TRAIN | 74 | 8 | 0 | 0 | 40 | 19 | 7 | 0 | 0 | 0.034 | 1.10 |
| SOL | H4 | VALIDATE | 49 | 6 | 0 | 0 | 26 | 15 | 2 | 0 | 0 | 0.049 | 1.08 |

### 5.3a What the excluded AMBIGUOUS plans would change (selected variant; diagnostic added by the review of 2026-12-26, not part of the verdict)

AMBIGUOUS plans are counted and excluded (the rule fixed beforehand). Some of them are losses whatever happened inside the minute: a LIMIT that is traded through and reaches its stop in the same minute was filled first, and a stop reached together with TP1 (but not TP2) is a stop because TP1 ends nothing. Leaving them out lifts the mean a little. "certain" adds those; "all" reads every AMBIGUOUS plan as its stop (the worst case).

| asset | tf | segment | n | AMBIGUOUS | of them certain losses | gross R | gross R + certain | gross R + all | net R x1 | net R x1 + certain | net R x1 + all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC | H1 | TRAIN | 311 | 1 | 1 | +0.006 | +0.003 | +0.003 | -0.141 | -0.144 | -0.144 |
| BTC | H1 | VALIDATE | 218 | 0 | 0 | -0.126 | -0.126 | -0.126 | -0.315 | -0.315 | -0.315 |
| BTC | H4 | TRAIN | 74 | 0 | 0 | -0.196 | -0.196 | -0.196 | -0.281 | -0.281 | -0.281 |
| BTC | H4 | VALIDATE | 59 | 0 | 0 | -0.054 | -0.054 | -0.054 | -0.149 | -0.149 | -0.149 |
| ETH | H1 | TRAIN | 273 | 1 | 1 | +0.008 | +0.004 | +0.004 | -0.129 | -0.133 | -0.133 |
| ETH | H1 | VALIDATE | 183 | 2 | 2 | -0.128 | -0.137 | -0.137 | -0.272 | -0.281 | -0.281 |
| ETH | H4 | TRAIN | 69 | 1 | 1 | +0.053 | +0.038 | +0.038 | -0.020 | -0.034 | -0.034 |
| ETH | H4 | VALIDATE | 37 | 0 | 0 | +0.072 | +0.072 | +0.072 | +0.003 | +0.003 | +0.003 |
| SOL | H1 | TRAIN | 259 | 1 | 1 | +0.065 | +0.060 | +0.060 | -0.007 | -0.011 | -0.011 |
| SOL | H1 | VALIDATE | 202 | 0 | 0 | +0.095 | +0.095 | +0.095 | +0.001 | +0.001 | +0.001 |
| SOL | H4 | TRAIN | 66 | 0 | 0 | +0.155 | +0.155 | +0.155 | +0.115 | +0.115 | +0.115 |
| SOL | H4 | VALIDATE | 43 | 0 | 0 | +0.171 | +0.171 | +0.171 | +0.119 | +0.119 | +0.119 |

### 5.3f Funding (selected variant): the holding cost inside net R

| asset | tf | segment | mean funding in R (+ = paid) | settlements per trade | trades that met a settlement |
|---|---|---|---|---|---|
| BTC | H1 | TRAIN | +0.0015 | 0.86 | 55.0 % |
| BTC | H1 | VALIDATE | +0.0013 | 0.85 | 54.6 % |
| BTC | H4 | TRAIN | +0.0077 | 3.51 | 82.4 % |
| BTC | H4 | VALIDATE | +0.0017 | 3.61 | 79.7 % |
| ETH | H1 | TRAIN | +0.0095 | 0.90 | 59.0 % |
| ETH | H1 | VALIDATE | +0.0032 | 0.77 | 49.7 % |
| ETH | H4 | TRAIN | +0.0067 | 3.43 | 82.6 % |
| ETH | H4 | VALIDATE | +0.0053 | 2.95 | 83.8 % |
| SOL | H1 | TRAIN | -0.0015 | 0.79 | 54.4 % |
| SOL | H1 | VALIDATE | +0.0010 | 0.85 | 54.0 % |
| SOL | H4 | TRAIN | +0.0033 | 3.70 | 87.9 % |
| SOL | H4 | VALIDATE | +0.0038 | 3.30 | 93.0 % |

### 5.3b Where the difference comes from: before costs, and the cost itself (selected variant; diagnostic, not part of the verdict)

A random twin keeps the real plan's distances in ATR units at ITS bar. When real setups appear at moments of higher ATR than their random twins, the real stop is wider in price and the same fee is fewer R: "real − baseline" in NET R then contains a cost term that is not a directional edge. The gross column removes it.

| asset | tf | segment | real gross R | baseline gross R | real − baseline GROSS [95 %] | real mean cost x1 (R) | baseline mean cost x1 (R) |
|---|---|---|---|---|---|---|---|
| BTC | H1 | TRAIN | +0.006 | -0.002 | +0.008 [-0.172, +0.193] | +0.147 | +0.145 |
| BTC | H1 | VALIDATE | -0.126 | +0.045 | -0.171 [-0.397, +0.053] | +0.189 | +0.178 |
| BTC | H4 | TRAIN | -0.196 | +0.143 | -0.340 [-0.660, -0.004] | +0.085 | +0.073 |
| BTC | H4 | VALIDATE | -0.054 | -0.027 | -0.027 [-0.367, +0.301] | +0.095 | +0.090 |
| ETH | H1 | TRAIN | +0.008 | -0.014 | +0.022 [-0.168, +0.236] | +0.137 | +0.116 |
| ETH | H1 | VALIDATE | -0.128 | +0.058 | -0.186 [-0.401, +0.042] | +0.144 | +0.132 |
| ETH | H4 | TRAIN | +0.053 | +0.020 | +0.033 [-0.368, +0.466] | +0.073 | +0.060 |
| ETH | H4 | VALIDATE | +0.072 | +0.063 | +0.009 [-0.446, +0.517] | +0.069 | +0.067 |
| SOL | H1 | TRAIN | +0.065 | -0.017 | +0.082 [-0.114, +0.267] | +0.072 | +0.073 |
| SOL | H1 | VALIDATE | +0.095 | +0.001 | +0.093 [-0.132, +0.323] | +0.094 | +0.089 |
| SOL | H4 | TRAIN | +0.155 | -0.008 | +0.163 [-0.233, +0.619] | +0.040 | +0.038 |
| SOL | H4 | VALIDATE | +0.171 | +0.012 | +0.158 [-0.419, +0.745] | +0.052 | +0.046 |

### No-look-ahead on real bars (selected variant, longest continuous TRAIN run)

| asset | tf | prefix N | added M | plans compared | plans that differ |
|---|---|---|---|---|---|
| BTC | H1 | 13140 | 5000 | 202 | 0 |
| BTC | H4 | 3285 | 3285 | 46 | 0 |
| ETH | H1 | 13140 | 5000 | 185 | 0 |
| ETH | H4 | 3285 | 3285 | 30 | 0 |
| SOL | H1 | 6356 | 5000 | 72 | 0 |
| SOL | H4 | 1589 | 1589 | 23 | 0 |

### Cell table — VALIDATE, selected variant (asset x tf x trend / volatility / weekday-weekend)

Under 20 cases a cell says CANNOT SEPARATE and no interval is given. The TRAIN cell table is in the JSON.

| asset | tf | cell | n | gross mean R | net mean R x1 | 95 % interval | real − baseline x1 | read |
|---|---|---|---|---|---|---|---|---|
| BTC | H1 | DOWN/HIGH/WEEKDAY | 11 | -0.084 | -0.210 | — | -0.185 | CANNOT SEPARATE |
| BTC | H1 | DOWN/HIGH/WEEKEND | 1 | -1.000 | -1.145 | — | -1.162 | CANNOT SEPARATE |
| BTC | H1 | DOWN/LOW/WEEKDAY | 4 | -0.165 | -0.415 | — | -0.218 | CANNOT SEPARATE |
| BTC | H1 | FLAT/HIGH/WEEKDAY | 68 | -0.220 | -0.360 | [-0.715, +0.040] | -0.232 | THIN (under 100) |
| BTC | H1 | FLAT/HIGH/WEEKEND | 6 | -0.494 | -0.683 | — | -0.657 | CANNOT SEPARATE |
| BTC | H1 | FLAT/LOW/WEEKDAY | 39 | +0.181 | -0.029 | [-0.559, +0.647] | +0.139 | THIN (under 100) |
| BTC | H1 | FLAT/LOW/WEEKEND | 13 | +0.113 | -0.297 | — | -0.023 | CANNOT SEPARATE |
| BTC | H1 | UP/HIGH/WEEKDAY | 23 | -0.211 | -0.362 | [-0.829, +0.060] | -0.198 | THIN (under 100) |
| BTC | H1 | UP/HIGH/WEEKEND | 13 | +0.436 | +0.223 | — | +0.311 | CANNOT SEPARATE |
| BTC | H1 | UP/LOW/WEEKDAY | 30 | -0.340 | -0.523 | [-0.959, -0.078] | -0.483 | THIN (under 100) |
| BTC | H1 | UP/LOW/WEEKEND | 10 | -0.616 | -0.892 | — | -0.616 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKDAY | 5 | -0.744 | -0.815 | — | -1.127 | CANNOT SEPARATE |
| BTC | H4 | DOWN/HIGH/WEEKEND | 1 | +3.581 | +3.452 | — | +2.938 | CANNOT SEPARATE |
| BTC | H4 | DOWN/LOW/WEEKDAY | 2 | +0.659 | +0.550 | — | +0.827 | CANNOT SEPARATE |
| BTC | H4 | DOWN/LOW/WEEKEND | 1 | -1.000 | -1.137 | — | +0.026 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKDAY | 13 | +0.011 | -0.062 | — | +0.162 | CANNOT SEPARATE |
| BTC | H4 | FLAT/HIGH/WEEKEND | 3 | -0.515 | -0.619 | — | -0.725 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKDAY | 14 | -0.165 | -0.274 | — | -0.146 | CANNOT SEPARATE |
| BTC | H4 | FLAT/LOW/WEEKEND | 3 | +1.360 | +1.292 | — | +1.586 | CANNOT SEPARATE |
| BTC | H4 | UP/HIGH/WEEKDAY | 5 | -0.790 | -0.860 | — | -0.656 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKDAY | 9 | +0.028 | -0.085 | — | +0.017 | CANNOT SEPARATE |
| BTC | H4 | UP/LOW/WEEKEND | 3 | -0.020 | -0.150 | — | -0.133 | CANNOT SEPARATE |
| ETH | H1 | DOWN/HIGH/WEEKDAY | 33 | -0.289 | -0.390 | [-0.818, +0.124] | -0.312 | THIN (under 100) |
| ETH | H1 | DOWN/HIGH/WEEKEND | 10 | +0.019 | -0.152 | — | +0.150 | CANNOT SEPARATE |
| ETH | H1 | DOWN/LOW/WEEKDAY | 3 | -0.100 | -0.323 | — | -0.362 | CANNOT SEPARATE |
| ETH | H1 | FLAT/HIGH/WEEKDAY | 32 | -0.355 | -0.490 | [-0.919, -0.065] | -0.367 | THIN (under 100) |
| ETH | H1 | FLAT/HIGH/WEEKEND | 15 | -0.703 | -0.897 | — | -0.876 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKDAY | 19 | +0.057 | -0.099 | — | -0.006 | CANNOT SEPARATE |
| ETH | H1 | FLAT/LOW/WEEKEND | 9 | +0.217 | -0.040 | — | -0.073 | CANNOT SEPARATE |
| ETH | H1 | UP/HIGH/WEEKDAY | 30 | +0.012 | -0.111 | [-0.630, +0.455] | +0.000 | THIN (under 100) |
| ETH | H1 | UP/HIGH/WEEKEND | 10 | -0.065 | -0.225 | — | -0.067 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKDAY | 16 | +0.023 | -0.101 | — | -0.131 | CANNOT SEPARATE |
| ETH | H1 | UP/LOW/WEEKEND | 6 | +0.843 | +0.683 | — | +0.331 | CANNOT SEPARATE |
| ETH | H4 | DOWN/HIGH/WEEKDAY | 6 | +0.604 | +0.545 | — | +0.573 | CANNOT SEPARATE |
| ETH | H4 | DOWN/HIGH/WEEKEND | 2 | +0.540 | +0.496 | — | +0.485 | CANNOT SEPARATE |
| ETH | H4 | DOWN/LOW/WEEKDAY | 1 | +1.507 | +1.413 | — | +1.503 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKDAY | 10 | +0.355 | +0.282 | — | +0.201 | CANNOT SEPARATE |
| ETH | H4 | FLAT/HIGH/WEEKEND | 4 | -0.324 | -0.398 | — | -0.371 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKDAY | 3 | -1.000 | -1.103 | — | -1.037 | CANNOT SEPARATE |
| ETH | H4 | FLAT/LOW/WEEKEND | 1 | +1.470 | +1.397 | — | +1.630 | CANNOT SEPARATE |
| ETH | H4 | UP/HIGH/WEEKDAY | 8 | -0.649 | -0.713 | — | -0.636 | CANNOT SEPARATE |
| ETH | H4 | UP/LOW/WEEKDAY | 2 | +0.459 | +0.405 | — | +0.197 | CANNOT SEPARATE |
| SOL | H1 | DOWN/HIGH/WEEKDAY | 25 | -0.156 | -0.239 | [-0.833, +0.466] | -0.010 | THIN (under 100) |
| SOL | H1 | DOWN/HIGH/WEEKEND | 6 | +0.376 | +0.241 | — | +0.381 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKDAY | 10 | -0.246 | -0.345 | — | -0.349 | CANNOT SEPARATE |
| SOL | H1 | DOWN/LOW/WEEKEND | 3 | -0.039 | -0.232 | — | +0.043 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKDAY | 15 | -0.368 | -0.453 | — | -0.475 | CANNOT SEPARATE |
| SOL | H1 | FLAT/HIGH/WEEKEND | 1 | +1.721 | +1.633 | — | +1.826 | CANNOT SEPARATE |
| SOL | H1 | FLAT/LOW/WEEKDAY | 20 | +0.049 | -0.068 | [-0.781, +0.908] | -0.094 | THIN (under 100) |
| SOL | H1 | FLAT/LOW/WEEKEND | 5 | +1.635 | +1.487 | — | +1.498 | CANNOT SEPARATE |
| SOL | H1 | UP/HIGH/WEEKDAY | 29 | -0.382 | -0.454 | [-0.880, +0.008] | -0.410 | THIN (under 100) |
| SOL | H1 | UP/HIGH/WEEKEND | 10 | +0.933 | +0.861 | — | +0.786 | CANNOT SEPARATE |
| SOL | H1 | UP/LOW/WEEKDAY | 64 | +0.250 | +0.164 | [-0.234, +0.599] | +0.289 | THIN (under 100) |
| SOL | H1 | UP/LOW/WEEKEND | 14 | +0.272 | +0.146 | — | +0.320 | CANNOT SEPARATE |
| SOL | H4 | DOWN/HIGH/WEEKDAY | 4 | -0.165 | -0.203 | — | -0.365 | CANNOT SEPARATE |
| SOL | H4 | DOWN/HIGH/WEEKEND | 3 | -0.167 | -0.214 | — | -0.297 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKDAY | 3 | -0.157 | -0.217 | — | +0.205 | CANNOT SEPARATE |
| SOL | H4 | DOWN/LOW/WEEKEND | 1 | +2.469 | +2.408 | — | +2.509 | CANNOT SEPARATE |
| SOL | H4 | FLAT/HIGH/WEEKDAY | 5 | +0.134 | +0.106 | — | +0.382 | CANNOT SEPARATE |
| SOL | H4 | FLAT/HIGH/WEEKEND | 2 | +2.341 | +2.322 | — | +2.849 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKDAY | 8 | +0.204 | +0.144 | — | -0.043 | CANNOT SEPARATE |
| SOL | H4 | FLAT/LOW/WEEKEND | 1 | -1.000 | -1.084 | — | -0.956 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKDAY | 4 | +0.922 | +0.885 | — | +0.730 | CANNOT SEPARATE |
| SOL | H4 | UP/HIGH/WEEKEND | 1 | -1.000 | -1.126 | — | -0.928 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKDAY | 10 | -0.116 | -0.180 | — | -0.162 | CANNOT SEPARATE |
| SOL | H4 | UP/LOW/WEEKEND | 1 | -1.000 | -1.052 | — | -0.877 | CANNOT SEPARATE |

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
| BTC | H1 | v1 | 218 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.171 [-0.397, +0.053]) |
| BTC | H4 | v1 | 59 | **NOT ROBUST** | THIN: under 100, not enough to judge | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.027 [-0.367, +0.301]) |
| ETH | H1 | v1 | 183 | **NOT ROBUST** |  | net mean R at cost x1 <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (-0.186 [-0.401, +0.042]) |
| ETH | H4 | v1 | 37 | **NOT ROBUST** | THIN: under 100, not enough to judge | net x1 lower bound <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.009 [-0.446, +0.517]) |
| SOL | H1 | v1 | 202 | **NOT ROBUST** |  | net x1 lower bound <= 0; net mean R at cost x2 <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.093 [-0.132, +0.323]) |
| SOL | H4 | v1 | 43 | **NOT ROBUST** | THIN: under 100, not enough to judge | net x1 lower bound <= 0; does not beat the random baseline (difference lower bound <= 0) | not different from the twins' (+0.158 [-0.419, +0.745]) |

Chance alone at 5 % over 6 combinations: about 0.30 passes. A "no edge" row is a valid result.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
