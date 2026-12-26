# Chart Read (plan 5.9): does the total say anything about what followed? — P1 offline report — PERP

Generated 2026-12-26T17:47:48Z · version `p1-chartread-v1` · run wall-clock 35.6 s · market PERP · venue Binance · source data.binance.vision 1m klines. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. A MEASUREMENT: no entry, no cost, no plan. Every number is read from `reports/chartread_perp.json`.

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

**Readings on VALIDATE (H = 12, |net| >= 6):** 13 NO INFORMATION FOUND · 2 SAYS THE OPPOSITE.

### 4.1 VALIDATE (2023-09-01 .. 2025-08-31), H = 12 bars

| asset | tf | bars | net = 0 | \|net\| 1..5: n | excess ATR [95 %] | \|net\| >= 6: n (weeks) | excess ATR [95 %] | on the right side | reading | 25 bps in ATR (median) |
|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 1052629 | 21700 | 525809 | -0.008 [-0.026, +0.011] | 505120 (105) | +0.074 [-0.091, +0.375] | 46.9 % | NO INFORMATION FOUND | 3.25 |
| ETH | M1 | 1052629 | 24472 | 522309 | -0.014 [-0.030, +0.001] | 505848 (105) | -0.052 [-0.112, -0.009] | 46.7 % | SAYS THE OPPOSITE | 2.37 |
| SOL | M1 | 1052629 | 25322 | 514715 | -0.012 [-0.027, +0.003] | 512592 (105) | -0.023 [-0.042, -0.005] | 47.4 % | SAYS THE OPPOSITE | 1.48 |
| BTC | M5 | 210517 | 5093 | 104546 | -0.004 [-0.034, +0.028] | 100878 (105) | -0.036 [-0.076, +0.003] | 46.3 % | NO INFORMATION FOUND | 1.25 |
| ETH | M5 | 210517 | 5617 | 103951 | +0.015 [-0.017, +0.048] | 100949 (105) | +0.032 [-0.013, +0.077] | 47.3 % | NO INFORMATION FOUND | 0.94 |
| SOL | M5 | 210517 | 5337 | 103108 | -0.005 [-0.034, +0.024] | 102072 (105) | -0.025 [-0.065, +0.015] | 46.9 % | NO INFORMATION FOUND | 0.61 |
| BTC | M15 | 70165 | 1998 | 35107 | -0.005 [-0.051, +0.044] | 33060 (105) | -0.014 [-0.092, +0.062] | 46.4 % | NO INFORMATION FOUND | 0.68 |
| ETH | M15 | 70165 | 1805 | 34050 | +0.033 [-0.019, +0.090] | 34310 (105) | +0.039 [-0.026, +0.101] | 46.8 % | NO INFORMATION FOUND | 0.51 |
| SOL | M15 | 70165 | 1903 | 34105 | -0.003 [-0.054, +0.049] | 34157 (105) | +0.005 [-0.062, +0.071] | 48.3 % | NO INFORMATION FOUND | 0.34 |
| BTC | H1 | 17533 | 490 | 8663 | -0.011 [-0.122, +0.105] | 8380 (105) | +0.041 [-0.125, +0.207] | 46.2 % | NO INFORMATION FOUND | 0.32 |
| ETH | H1 | 17533 | 518 | 8499 | -0.066 [-0.173, +0.045] | 8516 (105) | +0.097 [-0.059, +0.248] | 46.9 % | NO INFORMATION FOUND | 0.25 |
| SOL | H1 | 17533 | 456 | 8422 | +0.024 [-0.070, +0.119] | 8655 (105) | +0.087 [-0.070, +0.250] | 47.8 % | NO INFORMATION FOUND | 0.16 |
| BTC | H4 | 4375 | 134 | 1993 | +0.293 [+0.046, +0.545] | 2248 (105) | +0.006 [-0.236, +0.240] | 49.1 % | NO INFORMATION FOUND | 0.15 |
| ETH | H4 | 4375 | 110 | 2174 | -0.079 [-0.287, +0.120] | 2091 (105) | -0.112 [-0.451, +0.214] | 47.1 % | NO INFORMATION FOUND | 0.12 |
| SOL | H4 | 4375 | 128 | 2086 | -0.004 [-0.215, +0.210] | 2161 (105) | -0.133 [-0.396, +0.151] | 47.2 % | NO INFORMATION FOUND | 0.08 |

### 4.2 TRAIN (2020-09-01 .. 2023-08-31), H = 12 bars

| asset | tf | bars | net = 0 | \|net\| 1..5: n | excess ATR [95 %] | \|net\| >= 6: n (weeks) | excess ATR [95 %] | on the right side | reading | 25 bps in ATR (median) |
|---|---|---|---|---|---|---|---|---|---|---|
| BTC | M1 | 1576288 | 35535 | 798776 | -0.023 [-0.038, -0.008] | 741977 (157) | -0.082 [-0.104, -0.061] | 45.4 % | SAYS THE OPPOSITE | 3.25 |
| ETH | M1 | 1576288 | 36932 | 792167 | -0.011 [-0.025, +0.002] | 747189 (157) | -0.043 [-0.065, -0.023] | 45.9 % | SAYS THE OPPOSITE | 2.37 |
| SOL | M1 | 1548924 | 38432 | 749764 | +0.015 [+0.002, +0.027] | 760728 (155) | +0.003 [-0.018, +0.025] | 47.4 % | NO INFORMATION FOUND | 1.48 |
| BTC | M5 | 314848 | 8230 | 158659 | -0.003 [-0.028, +0.022] | 147959 (157) | -0.031 [-0.072, +0.011] | 45.1 % | NO INFORMATION FOUND | 1.25 |
| ETH | M5 | 314848 | 8179 | 158898 | +0.012 [-0.017, +0.041] | 147771 (157) | +0.001 [-0.031, +0.035] | 45.2 % | NO INFORMATION FOUND | 0.94 |
| SOL | M5 | 308556 | 7495 | 151266 | +0.010 [-0.017, +0.036] | 149795 (155) | +0.032 [-0.001, +0.063] | 47.2 % | NO INFORMATION FOUND | 0.61 |
| BTC | M15 | 104608 | 2996 | 53160 | -0.033 [-0.077, +0.009] | 48452 (157) | -0.032 [-0.098, +0.035] | 44.7 % | NO INFORMATION FOUND | 0.68 |
| ETH | M15 | 104608 | 2846 | 52361 | +0.015 [-0.027, +0.059] | 49401 (157) | -0.003 [-0.061, +0.056] | 46.2 % | NO INFORMATION FOUND | 0.51 |
| SOL | M15 | 101828 | 2481 | 50746 | +0.055 [+0.007, +0.103] | 48601 (155) | -0.012 [-0.073, +0.049] | 46.0 % | NO INFORMATION FOUND | 0.34 |
| BTC | H1 | 25768 | 795 | 12644 | +0.035 [-0.062, +0.125] | 12329 (154) | -0.010 [-0.146, +0.132] | 46.7 % | NO INFORMATION FOUND | 0.32 |
| ETH | H1 | 25768 | 725 | 12403 | +0.005 [-0.078, +0.089] | 12640 (154) | -0.040 [-0.165, +0.086] | 46.4 % | NO INFORMATION FOUND | 0.25 |
| SOL | H1 | 24305 | 577 | 11565 | -0.030 [-0.115, +0.068] | 12163 (147) | -0.019 [-0.143, +0.102] | 47.4 % | NO INFORMATION FOUND | 0.16 |
| BTC | H4 | 6058 | 210 | 2998 | +0.009 [-0.185, +0.219] | 2850 (145) | +0.151 [-0.166, +0.501] | 49.6 % | NO INFORMATION FOUND | 0.15 |
| ETH | H4 | 6058 | 147 | 2961 | -0.017 [-0.188, +0.151] | 2950 (145) | +0.074 [-0.207, +0.353] | 49.1 % | NO INFORMATION FOUND | 0.12 |
| SOL | H4 | 5250 | 125 | 2362 | +0.029 [-0.188, +0.256] | 2763 (126) | +0.060 [-0.211, +0.317] | 49.6 % | NO INFORMATION FOUND | 0.08 |

### 4.3 The other horizons, VALIDATE, |net| >= 6 (printed, not used by the reading)

| asset | tf | H = 4: n | excess [95 %] | H = 48: n | excess [95 %] |
|---|---|---|---|---|---|
| BTC | M1 | 505128 | +0.024 [-0.038, +0.139] | 505084 | +0.107 [-0.149, +0.553] |
| ETH | M1 | 505848 | -0.020 [-0.047, -0.003] | 505812 | -0.120 [-0.347, +0.034] |
| SOL | M1 | 512592 | -0.012 [-0.019, -0.006] | 512558 | +0.002 [-0.055, +0.057] |
| BTC | M5 | 100885 | -0.021 [-0.036, -0.006] | 100864 | -0.121 [-0.259, +0.022] |
| ETH | M5 | 100957 | +0.012 [-0.005, +0.029] | 100939 | +0.046 [-0.095, +0.191] |
| SOL | M5 | 102073 | -0.013 [-0.025, -0.000] | 102048 | -0.024 [-0.149, +0.094] |
| BTC | M15 | 33066 | +0.011 [-0.013, +0.037] | 33043 | +0.077 [-0.143, +0.305] |
| ETH | M15 | 34313 | +0.019 [-0.004, +0.042] | 34299 | +0.114 [-0.094, +0.352] |
| SOL | M15 | 34162 | -0.006 [-0.028, +0.018] | 34138 | +0.064 [-0.116, +0.259] |
| BTC | H1 | 8380 | +0.016 [-0.044, +0.071] | 8361 | +0.284 [-0.190, +0.759] |
| ETH | H1 | 8524 | +0.036 [-0.021, +0.095] | 8501 | +0.157 [-0.351, +0.648] |
| SOL | H1 | 8656 | +0.025 [-0.031, +0.076] | 8641 | +0.269 [-0.191, +0.720] |
| BTC | H4 | 2254 | -0.014 [-0.112, +0.077] | 2235 | -0.653 [-1.434, +0.134] |
| ETH | H4 | 2092 | -0.009 [-0.132, +0.115] | 2078 | -0.398 [-1.220, +0.425] |
| SOL | H4 | 2166 | -0.031 [-0.131, +0.063] | 2128 | -0.690 [-1.496, +0.128] |

### 4.4 Each condition alone, VALIDATE, H = 12 (excess in ATR where the condition is CONFIRMED on exactly one side)

| asset | tf | rejection | engulfing | swing | bos | choch | ema |
|---|---|---|---|---|---|---|---|
| BTC | M1 | -0.015 [-0.050, +0.018] n=248765 | -0.035 [-0.057, -0.012] n=539531 | -0.034 [-0.062, -0.008] n=647932 | +0.053 [-0.029, +0.200] n=1052629 | +0.016 [-0.064, +0.180] n=1052629 | +0.048 [-0.034, +0.200] n=1052629 |
| ETH | M1 | -0.001 [-0.029, +0.026] n=284187 | -0.028 [-0.045, -0.010] n=537089 | -0.002 [-0.025, +0.022] n=646369 | -0.029 [-0.061, -0.003] n=1052629 | -0.035 [-0.062, -0.012] n=1052629 | -0.008 [-0.039, +0.016] n=1052629 |
| SOL | M1 | +0.000 [-0.023, +0.024] n=295753 | -0.028 [-0.043, -0.014] n=526500 | -0.012 [-0.030, +0.007] n=656798 | -0.004 [-0.018, +0.012] n=1052629 | -0.026 [-0.039, -0.013] n=1052629 | +0.005 [-0.008, +0.019] n=1052629 |
| BTC | M5 | -0.012 [-0.059, +0.033] n=59744 | +0.001 [-0.036, +0.039] n=108034 | -0.034 [-0.074, +0.008] n=127254 | -0.018 [-0.053, +0.017] n=210517 | -0.020 [-0.044, +0.005] n=210517 | +0.019 [-0.006, +0.044] n=210517 |
| ETH | M5 | -0.076 [-0.118, -0.032] n=64076 | +0.007 [-0.032, +0.045] n=105630 | +0.043 [+0.001, +0.086] n=126078 | +0.022 [-0.014, +0.058] n=210517 | +0.015 [-0.015, +0.048] n=210517 | +0.045 [+0.017, +0.075] n=210517 |
| SOL | M5 | -0.035 [-0.074, +0.004] n=63564 | -0.012 [-0.046, +0.023] n=104052 | -0.004 [-0.048, +0.039] n=128990 | -0.019 [-0.049, +0.012] n=210517 | -0.012 [-0.034, +0.011] n=210517 | +0.015 [-0.012, +0.043] n=210517 |
| BTC | M15 | +0.077 [-0.013, +0.171] n=20939 | -0.026 [-0.095, +0.041] n=34932 | -0.002 [-0.076, +0.069] n=41254 | -0.034 [-0.092, +0.023] n=70165 | +0.000 [-0.045, +0.047] n=70165 | +0.005 [-0.046, +0.056] n=70165 |
| ETH | M15 | -0.029 [-0.125, +0.063] n=22032 | +0.016 [-0.036, +0.073] n=34376 | +0.043 [-0.025, +0.112] n=41787 | +0.033 [-0.016, +0.083] n=70165 | +0.019 [-0.031, +0.071] n=70165 | +0.031 [-0.026, +0.086] n=70165 |
| SOL | M15 | +0.030 [-0.044, +0.108] n=21494 | -0.028 [-0.089, +0.038] n=34327 | +0.018 [-0.050, +0.089] n=42653 | -0.026 [-0.068, +0.015] n=70165 | -0.010 [-0.056, +0.035] n=70165 | +0.069 [+0.018, +0.121] n=70165 |
| BTC | H1 | -0.047 [-0.184, +0.099] n=5742 | +0.143 [+0.004, +0.290] n=8145 | -0.002 [-0.152, +0.150] n=10526 | -0.013 [-0.136, +0.107] n=17533 | +0.005 [-0.098, +0.105] n=17533 | +0.112 [-0.006, +0.235] n=17533 |
| ETH | H1 | -0.103 [-0.254, +0.051] n=6255 | +0.022 [-0.106, +0.153] n=8068 | +0.036 [-0.112, +0.184] n=10376 | +0.049 [-0.076, +0.176] n=17533 | +0.036 [-0.068, +0.142] n=17533 | +0.067 [-0.053, +0.198] n=17533 |
| SOL | H1 | -0.080 [-0.203, +0.033] n=6047 | -0.003 [-0.129, +0.118] n=8236 | +0.003 [-0.133, +0.140] n=10752 | +0.052 [-0.059, +0.163] n=17533 | +0.060 [-0.038, +0.165] n=17533 | +0.087 [-0.027, +0.206] n=17533 |
| BTC | H4 | -0.024 [-0.374, +0.300] n=1478 | +0.133 [-0.098, +0.374] n=2068 | -0.196 [-0.445, +0.070] n=2631 | +0.038 [-0.174, +0.256] n=4375 | +0.134 [-0.061, +0.325] n=4375 | +0.106 [-0.093, +0.336] n=4375 |
| ETH | H4 | -0.234 [-0.535, +0.072] n=1532 | +0.099 [-0.206, +0.408] n=1936 | -0.239 [-0.546, +0.048] n=2502 | -0.048 [-0.283, +0.161] n=4375 | +0.036 [-0.169, +0.249] n=4375 | -0.144 [-0.374, +0.103] n=4375 |
| SOL | H4 | -0.111 [-0.404, +0.156] n=1454 | +0.215 [+0.012, +0.431] n=2094 | -0.332 [-0.565, -0.082] n=2615 | -0.105 [-0.318, +0.119] n=4375 | +0.069 [-0.110, +0.259] n=4375 | -0.027 [-0.242, +0.194] n=4375 |

## 5. Known limits

- **No entry and no cost are in these numbers.** The last column of 4.1 says how many ATR a 25 bps round trip is on that timeframe: an excess below it could not pay for a trade even if it were real.
- The weights are hand-set (the Terminal says so); this tests the total as it is and re-weights nothing.
- Forward windows overlap; the weekly cluster bootstrap removes dependence inside a week only, so H4 (H = 48 bars is eight days) intervals are too narrow by an unknown amount.
- Six conditions x fifteen combinations in 4.4: about 4 or 5 cells would differ from zero at 95 % by chance alone.
- The Terminal's window is 500 bars; here the run is longer, so a BOS / CHoCH older than 500 bars still counts. The non-condition rows of the table (trend per timeframe, RSI, MACD, volume, zones) were not tested: they do not enter the total.
- One venue, three assets. 2025-09 onward was not read.

## 6. Verdict

**0 of 15 combinations: SAYS SOMETHING · 2: SAYS THE OPPOSITE · 13: NO INFORMATION FOUND · 0: CANNOT SEPARATE** (VALIDATE, H = 12, |net| >= 6). Plan 5.9: where the total says nothing, the conditions are shown without a total.

**FINAL HOLDOUT 2025-09..2026-11 NOT READ**
