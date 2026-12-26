# Chart Read (plan 5.9): does the total say anything about what followed? — P1 offline report — SPOT

Generated 2026-12-26T17:47:12Z · version `p1-chartread-v1` · run wall-clock 25.5 s · market SPOT · venue Binance · source data.binance.vision 1m klines. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. A MEASUREMENT: no entry, no cost, no plan. Every number is read from `reports/chartread.json`.

## 1. Suitable for crypto?

**As a reading: yes** (closed OHLC only; nothing in the six conditions depends on a session, a broker day or a symbol table). **As a total to act on: see the verdict.**

## 2. Required data source

Closed OHLC of the timeframe (aggregated here from 1m bars on the UTC grid; a bar with a missing minute ends a run).

## 3. Method

The Terminal's `chart-read-v1` conditions and hand-set weights, ported and compared with the Terminal's own code by a test: bos 3, choch 3, rejection 3, engulfing 2, swing 2, ema 1 (14 a side). **net = BUY weight − SELL weight.** What followed = the move over the next H bars in ATR(14) units. **excess** = sign(net) x (move − the mean move of all bars of the same segment and regime cell), so a drift that every bar of that regime shares is not counted as information. 95 % intervals: cluster bootstrap by UTC week. Scores are read after 500 bars of a contiguous run.

Two things kept exactly as the Terminal has them: (1) its "newest BOS / CHoCH" is the newest INTERNAL (strength 2) event whenever one exists, because of the order of its list; (2) rejection and engulfing can be CONFIRMED on both sides at once. One thing differs and is declared: the Terminal reads the 500 loaded bars, this reads the whole contiguous run.

**Reading rule, fixed before the run:** on VALIDATE, H = 12, bucket |net| >= 6: SAYS SOMETHING = lower bound > 0 with n >= 100 and a mean above the 1..5 bucket's; SAYS THE OPPOSITE = upper bound < 0; n < 20 = CANNOT SEPARATE; otherwise NO INFORMATION FOUND.

## 4. Results

**Selection bias disclosed:** no variant was selected; 15 combinations x 2 buckets x 3 horizons x 2 segments were computed, and the reading uses one cell per combination. With no information anywhere, a 5 % one-sided test over 15 combinations still passes about 0.4 of them by chance (and 0.4 the opposite way).

**Readings on VALIDATE (H = 12, |net| >= 6):** 12 NO INFORMATION FOUND · 3 SAYS THE OPPOSITE.

### 4.1 VALIDATE (2023-09-01 .. 2025-08-31), H = 12 bars

| asset | tf | bars | net = 0 | \|net\| 1..5: n | excess ATR [95 %] | \|net\| >= 6: n (weeks) | excess ATR [95 %] | on the right side | reading | 25 bps in ATR (median) |
|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 1052629 | 18524 | 525120 | +0.016 [-0.011, +0.041] | 508985 (105) | -0.084 [-0.118, -0.052] | 46.8 % | SAYS THE OPPOSITE | 3.41 |
| ETH | M1 | 1052629 | 21925 | 524375 | -0.011 [-0.030, +0.008] | 506329 (105) | -0.029 [-0.060, -0.001] | 46.8 % | SAYS THE OPPOSITE | 2.56 |
| SOL | M1 | 1052629 | 24594 | 513615 | -0.005 [-0.020, +0.010] | 514420 (105) | -0.024 [-0.043, -0.004] | 47.0 % | SAYS THE OPPOSITE | 1.55 |
| BTC | M5 | 210517 | 4881 | 105024 | -0.015 [-0.053, +0.021] | 100612 (105) | -0.028 [-0.071, +0.017] | 46.6 % | NO INFORMATION FOUND | 1.30 |
| ETH | M5 | 210517 | 5357 | 103543 | +0.008 [-0.028, +0.046] | 101617 (105) | +0.048 [-0.003, +0.096] | 47.2 % | NO INFORMATION FOUND | 0.99 |
| SOL | M5 | 210517 | 5129 | 102532 | -0.011 [-0.040, +0.017] | 102856 (105) | -0.020 [-0.061, +0.022] | 46.7 % | NO INFORMATION FOUND | 0.63 |
| BTC | M15 | 70165 | 1913 | 35326 | -0.012 [-0.060, +0.037] | 32926 (105) | +0.000 [-0.078, +0.085] | 46.6 % | NO INFORMATION FOUND | 0.70 |
| ETH | M15 | 70165 | 1745 | 34238 | +0.047 [-0.013, +0.105] | 34182 (105) | +0.025 [-0.042, +0.091] | 46.9 % | NO INFORMATION FOUND | 0.54 |
| SOL | M15 | 70165 | 1750 | 34327 | +0.023 [-0.031, +0.077] | 34088 (105) | -0.012 [-0.072, +0.047] | 47.8 % | NO INFORMATION FOUND | 0.35 |
| BTC | H1 | 17533 | 459 | 8779 | -0.071 [-0.175, +0.041] | 8295 (105) | +0.082 [-0.100, +0.258] | 46.4 % | NO INFORMATION FOUND | 0.34 |
| ETH | H1 | 17533 | 541 | 8588 | -0.063 [-0.193, +0.069] | 8404 (105) | +0.070 [-0.091, +0.231] | 46.7 % | NO INFORMATION FOUND | 0.26 |
| SOL | H1 | 17533 | 473 | 8322 | +0.077 [-0.025, +0.182] | 8738 (105) | +0.100 [-0.055, +0.257] | 48.1 % | NO INFORMATION FOUND | 0.17 |
| BTC | H4 | 4375 | 113 | 2017 | +0.289 [+0.075, +0.521] | 2245 (104) | +0.054 [-0.204, +0.306] | 49.4 % | NO INFORMATION FOUND | 0.17 |
| ETH | H4 | 4375 | 89 | 2147 | -0.041 [-0.243, +0.164] | 2139 (105) | -0.125 [-0.466, +0.220] | 46.9 % | NO INFORMATION FOUND | 0.13 |
| SOL | H4 | 4375 | 112 | 2136 | +0.109 [-0.112, +0.345] | 2127 (105) | -0.150 [-0.411, +0.102] | 46.8 % | NO INFORMATION FOUND | 0.09 |

### 4.2 TRAIN (2020-09-01 .. 2023-08-31), H = 12 bars

| asset | tf | bars | net = 0 | \|net\| 1..5: n | excess ATR [95 %] | \|net\| >= 6: n (weeks) | excess ATR [95 %] | on the right side | reading | 25 bps in ATR (median) |
|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 1569745 | 34058 | 788986 | -0.028 [-0.046, -0.012] | 746701 (157) | -0.077 [-0.102, -0.050] | 45.7 % | SAYS THE OPPOSITE | 3.41 |
| ETH | M1 | 1569744 | 33795 | 787325 | -0.023 [-0.038, -0.008] | 748624 (157) | -0.034 [-0.055, -0.014] | 46.1 % | SAYS THE OPPOSITE | 2.56 |
| SOL | M1 | 1569231 | 37590 | 760679 | +0.006 [-0.010, +0.024] | 770962 (157) | +0.003 [-0.019, +0.024] | 46.5 % | NO INFORMATION FOUND | 1.55 |
| BTC | M5 | 309443 | 8009 | 156042 | -0.028 [-0.056, -0.002] | 145392 (157) | -0.040 [-0.083, +0.002] | 45.1 % | NO INFORMATION FOUND | 1.30 |
| ETH | M5 | 309442 | 7903 | 156411 | -0.000 [-0.026, +0.025] | 145128 (157) | +0.001 [-0.036, +0.037] | 45.3 % | NO INFORMATION FOUND | 0.99 |
| SOL | M5 | 308929 | 7718 | 151325 | +0.009 [-0.019, +0.037] | 149886 (157) | +0.009 [-0.022, +0.041] | 46.4 % | NO INFORMATION FOUND | 0.63 |
| BTC | M15 | 99617 | 2682 | 49742 | -0.012 [-0.058, +0.035] | 47193 (157) | -0.012 [-0.079, +0.055] | 45.1 % | NO INFORMATION FOUND | 0.70 |
| ETH | M15 | 99617 | 2581 | 49995 | +0.036 [-0.012, +0.081] | 47041 (157) | -0.013 [-0.080, +0.054] | 45.9 % | NO INFORMATION FOUND | 0.54 |
| SOL | M15 | 99104 | 2448 | 49618 | +0.011 [-0.032, +0.055] | 47038 (157) | -0.040 [-0.103, +0.022] | 45.3 % | NO INFORMATION FOUND | 0.35 |
| BTC | H1 | 21447 | 637 | 10375 | +0.034 [-0.067, +0.140] | 10435 (136) | -0.049 [-0.210, +0.108] | 46.5 % | NO INFORMATION FOUND | 0.34 |
| ETH | H1 | 21447 | 592 | 10442 | +0.013 [-0.093, +0.128] | 10413 (136) | -0.141 [-0.289, +0.008] | 44.7 % | NO INFORMATION FOUND | 0.26 |
| SOL | H1 | 20934 | 606 | 9859 | -0.001 [-0.104, +0.102] | 10469 (134) | -0.102 [-0.232, +0.028] | 46.2 % | NO INFORMATION FOUND | 0.17 |
| BTC | H4 | 3358 | 129 | 1679 | +0.048 [-0.236, +0.377] | 1550 (83) | +0.266 [-0.261, +0.766] | 49.6 % | NO INFORMATION FOUND | 0.17 |
| ETH | H4 | 3358 | 92 | 1689 | +0.045 [-0.192, +0.312] | 1577 (81) | +0.244 [-0.201, +0.702] | 49.8 % | NO INFORMATION FOUND | 0.13 |
| SOL | H4 | 3131 | 94 | 1390 | +0.111 [-0.153, +0.397] | 1647 (77) | +0.124 [-0.189, +0.413] | 52.4 % | NO INFORMATION FOUND | 0.09 |

### 4.3 The other horizons, VALIDATE, |net| >= 6 (printed, not used by the reading)

| asset | tf | H = 4: n | excess [95 %] | H = 48: n | excess [95 %] |
|---|---|---|---|---|---|
| BTC | M1 | 508992 | -0.027 [-0.039, -0.014] | 508951 | -0.111 [-0.212, -0.010] |
| ETH | M1 | 506329 | -0.009 [-0.019, +0.002] | 506296 | -0.007 [-0.109, +0.097] |
| SOL | M1 | 514420 | -0.009 [-0.017, -0.002] | 514384 | -0.011 [-0.074, +0.050] |
| BTC | M5 | 100617 | -0.015 [-0.031, +0.001] | 100604 | -0.104 [-0.255, +0.054] |
| ETH | M5 | 101625 | +0.017 [-0.001, +0.035] | 101601 | +0.034 [-0.122, +0.191] |
| SOL | M5 | 102857 | -0.008 [-0.021, +0.005] | 102832 | +0.009 [-0.131, +0.150] |
| BTC | M15 | 32927 | +0.015 [-0.012, +0.043] | 32912 | +0.154 [-0.089, +0.391] |
| ETH | M15 | 34187 | +0.013 [-0.012, +0.038] | 34174 | +0.096 [-0.132, +0.324] |
| SOL | M15 | 34091 | -0.009 [-0.032, +0.015] | 34072 | +0.047 [-0.156, +0.236] |
| BTC | H1 | 8295 | +0.025 [-0.035, +0.085] | 8278 | +0.361 [-0.129, +0.848] |
| ETH | H1 | 8412 | +0.026 [-0.033, +0.084] | 8389 | +0.122 [-0.349, +0.631] |
| SOL | H1 | 8745 | +0.037 [-0.018, +0.087] | 8724 | +0.277 [-0.166, +0.718] |
| BTC | H4 | 2251 | +0.024 [-0.076, +0.115] | 2233 | -0.729 [-1.466, +0.026] |
| ETH | H4 | 2140 | -0.014 [-0.141, +0.119] | 2121 | -0.333 [-1.195, +0.561] |
| SOL | H4 | 2132 | -0.019 [-0.119, +0.080] | 2095 | -0.706 [-1.591, +0.141] |

### 4.4 Each condition alone, VALIDATE, H = 12 (excess in ATR where the condition is CONFIRMED on exactly one side)

| asset | tf | rejection | engulfing | swing | bos | choch | ema |
|---|---|---|---|---|---|---|---|
| BTC | M1 | -0.001 [-0.039, +0.039] n=210141 | -0.026 [-0.050, -0.001] n=528298 | -0.040 [-0.075, -0.006] n=648328 | -0.022 [-0.047, +0.003] n=1052629 | -0.057 [-0.077, -0.036] n=1052629 | -0.024 [-0.050, +0.001] n=1052629 |
| ETH | M1 | -0.013 [-0.045, +0.019] n=253460 | -0.017 [-0.036, +0.003] n=538509 | -0.010 [-0.038, +0.019] n=647794 | -0.015 [-0.037, +0.006] n=1052629 | -0.021 [-0.040, -0.002] n=1052629 | +0.004 [-0.013, +0.023] n=1052629 |
| SOL | M1 | +0.002 [-0.023, +0.027] n=288811 | -0.025 [-0.042, -0.007] n=525665 | -0.003 [-0.023, +0.017] n=656786 | -0.007 [-0.022, +0.007] n=1052629 | -0.023 [-0.036, -0.009] n=1052629 | +0.008 [-0.006, +0.021] n=1052629 |
| BTC | M5 | -0.051 [-0.107, +0.004] n=55459 | -0.022 [-0.068, +0.019] n=108504 | -0.025 [-0.071, +0.020] n=127736 | -0.003 [-0.039, +0.031] n=210517 | -0.015 [-0.043, +0.015] n=210517 | +0.019 [-0.012, +0.049] n=210517 |
| ETH | M5 | -0.053 [-0.102, -0.006] n=61115 | -0.003 [-0.043, +0.040] n=107208 | +0.041 [-0.011, +0.091] n=126854 | +0.023 [-0.014, +0.060] n=210517 | +0.023 [-0.009, +0.056] n=210517 | +0.048 [+0.018, +0.078] n=210517 |
| SOL | M5 | +0.006 [-0.034, +0.045] n=61299 | -0.023 [-0.054, +0.008] n=106711 | -0.015 [-0.059, +0.029] n=129139 | -0.018 [-0.051, +0.013] n=210517 | -0.016 [-0.040, +0.008] n=210517 | +0.014 [-0.013, +0.042] n=210517 |
| BTC | M15 | +0.116 [+0.011, +0.219] n=19886 | -0.015 [-0.083, +0.054] n=35727 | +0.004 [-0.082, +0.086] n=41281 | -0.039 [-0.104, +0.022] n=70165 | -0.003 [-0.052, +0.045] n=70165 | +0.007 [-0.048, +0.064] n=70165 |
| ETH | M15 | -0.044 [-0.146, +0.053] n=21048 | -0.019 [-0.084, +0.047] n=35099 | +0.046 [-0.024, +0.118] n=42056 | +0.038 [-0.012, +0.091] n=70165 | +0.018 [-0.035, +0.073] n=70165 | +0.033 [-0.026, +0.090] n=70165 |
| SOL | M15 | +0.025 [-0.054, +0.100] n=20830 | -0.025 [-0.083, +0.039] n=35885 | +0.018 [-0.051, +0.087] n=42344 | -0.030 [-0.084, +0.023] n=70165 | -0.017 [-0.061, +0.028] n=70165 | +0.072 [+0.015, +0.126] n=70165 |
| BTC | H1 | -0.070 [-0.217, +0.076] n=5563 | +0.163 [+0.028, +0.304] n=8342 | +0.051 [-0.109, +0.213] n=10545 | +0.001 [-0.133, +0.128] n=17533 | -0.000 [-0.114, +0.108] n=17533 | +0.115 [-0.011, +0.245] n=17533 |
| ETH | H1 | -0.070 [-0.243, +0.091] n=5983 | +0.027 [-0.110, +0.164] n=8313 | +0.008 [-0.143, +0.164] n=10350 | +0.010 [-0.114, +0.135] n=17533 | +0.041 [-0.064, +0.147] n=17533 | +0.075 [-0.058, +0.208] n=17533 |
| SOL | H1 | -0.084 [-0.202, +0.039] n=5974 | +0.037 [-0.086, +0.167] n=8746 | +0.003 [-0.144, +0.139] n=10705 | +0.043 [-0.065, +0.144] n=17533 | +0.092 [-0.010, +0.191] n=17533 | +0.088 [-0.031, +0.200] n=17533 |
| BTC | H4 | +0.085 [-0.270, +0.440] n=1413 | +0.110 [-0.140, +0.361] n=2069 | -0.192 [-0.445, +0.059] n=2649 | +0.063 [-0.168, +0.274] n=4375 | +0.157 [-0.037, +0.351] n=4375 | +0.106 [-0.120, +0.338] n=4375 |
| ETH | H4 | -0.284 [-0.604, +0.053] n=1461 | +0.106 [-0.158, +0.358] n=2097 | -0.195 [-0.507, +0.092] n=2568 | -0.071 [-0.307, +0.170] n=4375 | +0.047 [-0.153, +0.263] n=4375 | -0.135 [-0.388, +0.125] n=4375 |
| SOL | H4 | -0.132 [-0.452, +0.168] n=1422 | +0.190 [-0.036, +0.427] n=2092 | -0.315 [-0.560, -0.064] n=2613 | -0.139 [-0.372, +0.080] n=4375 | +0.086 [-0.097, +0.265] n=4375 | -0.017 [-0.226, +0.197] n=4375 |

## 5. Known limits

- **No entry and no cost are in these numbers.** The last column of 4.1 says how many ATR a 25 bps round trip is on that timeframe: an excess below it could not pay for a trade even if it were real.
- The weights are hand-set (the Terminal says so); this tests the total as it is and re-weights nothing.
- Forward windows overlap; the weekly cluster bootstrap removes dependence inside a week only, so H4 (H = 48 bars is eight days) intervals are too narrow by an unknown amount.
- Six conditions x fifteen combinations in 4.4: about 4 or 5 cells would differ from zero at 95 % by chance alone.
- The Terminal's window is 500 bars; here the run is longer, so a BOS / CHoCH older than 500 bars still counts. The non-condition rows of the table (trend per timeframe, RSI, MACD, volume, zones) were not tested: they do not enter the total.
- One venue, three assets. 2025-09 onward was not read.

## 6. Verdict

**0 of 15 combinations: SAYS SOMETHING · 3: SAYS THE OPPOSITE · 12: NO INFORMATION FOUND · 0: CANNOT SEPARATE** (VALIDATE, H = 12, |net| >= 6). Plan 5.9: where the total says nothing, the conditions are shown without a total.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
