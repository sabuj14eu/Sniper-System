# P1c — trend_pullback on the replication assets, per asset x timeframe (reading a)

Generated 2026-12-26T18:53:20Z · study version `p1-strat-v1` (code unchanged) · protocol `P1C_PROTOCOL.md` written 2026-12-26T18:46:58Z · market SPOT · venue Binance · source data.binance.vision 1m klines.
TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. PROVISIONAL. Every number below was read from `reports/p1c_trend_pullback.json`.

Assets run, in the declared order: BNBUSDT, XRPUSDT, ADAUSDT, DOGEUSDT, LTCUSDT, LINKUSDT, DOTUSDT, TRXUSDT, BCHUSDT, ETCUSDT, XLMUSDT, ATOMUSDT. Timeframes: H1, H4. Variant family `version` = ['v1'], chosen per asset on TRAIN only.
Costs: maker 10 bps, taker 10 bps, slippage 5 bps a round trip, spread 2 bps (an ASSUMPTION, declared in the protocol; not measured). Intervals: 95 % cluster bootstrap, cluster = UTC week of the setup.

| asset | tf | chosen | n | gross R | net R x1 (95 %) | net R x2 | real − random, net x1 (95 %) | median cost R | verdict | look-ahead check: plans compared / differ |
|---|---|---|---|---|---|---|---|---|---|---|
| BNBUSDT | H1 | v1 | 54 | +0.093 | -0.055 (-0.383 .. +0.275) | -0.203 | +0.014 (-0.327 .. +0.352) | 0.138 | NOT ROBUST · THIN (n < 100) | 29 / 0 |
| BNBUSDT | H4 | v1 | 18 | -0.090 | -0.168 (-0.605 .. +0.344) | -0.246 | -0.037 (-0.581 .. +0.513) | 0.073 | CANNOT SEPARATE | 4 / 0 |
| XRPUSDT | H1 | v1 | 49 | +0.124 | +0.005 (-0.317 .. +0.339) | -0.115 | +0.114 (-0.252 .. +0.456) | 0.105 | NOT ROBUST · THIN (n < 100) | 31 / 0 |
| XRPUSDT | H4 | v1 | 15 | -0.431 | -0.474 (-0.923 .. +0.066) | -0.517 | -0.379 (-0.855 .. +0.126) | 0.038 | CANNOT SEPARATE | 14 / 0 |
| ADAUSDT | H1 | v1 | 49 | -0.111 | -0.201 (-0.548 .. +0.151) | -0.290 | -0.059 (-0.417 .. +0.285) | 0.078 | NOT ROBUST · THIN (n < 100) | 35 / 0 |
| ADAUSDT | H4 | v1 | 15 | +0.067 | +0.026 (-0.731 .. +0.704) | -0.014 | -0.060 (-0.834 .. +0.667) | 0.033 | CANNOT SEPARATE | 8 / 0 |
| DOGEUSDT | H1 | v1 | 53 | +0.145 | +0.062 (-0.269 .. +0.375) | -0.022 | +0.042 (-0.300 .. +0.350) | 0.070 | NOT ROBUST · THIN (n < 100) | 41 / 0 |
| DOGEUSDT | H4 | v1 | 17 | +0.278 | +0.225 (-0.125 .. +0.626) | +0.171 | +0.263 (-0.203 .. +0.685) | 0.044 | CANNOT SEPARATE | 8 / 0 |
| LTCUSDT | H1 | v1 | 54 | -0.272 | -0.384 (-0.679 .. -0.086) | -0.496 | -0.341 (-0.624 .. -0.042) | 0.103 | NOT ROBUST · THIN (n < 100) | 27 / 0 |
| LTCUSDT | H4 | v1 | 14 | -0.444 | -0.492 (-1.052 .. +0.059) | -0.539 | -0.369 (-0.890 .. +0.128) | 0.051 | CANNOT SEPARATE | 9 / 0 |
| LINKUSDT | H1 | v1 | 63 | -0.378 | -0.450 (-0.688 .. -0.205) | -0.523 | -0.393 (-0.610 .. -0.162) | 0.069 | NOT ROBUST · THIN (n < 100) | 23 / 0 |
| LINKUSDT | H4 | v1 | 17 | +0.034 | -0.008 (-0.494 .. +0.543) | -0.049 | -0.135 (-0.610 .. +0.352) | 0.041 | CANNOT SEPARATE | 11 / 0 |
| DOTUSDT | H1 | v1 | 50 | -0.052 | -0.137 (-0.489 .. +0.190) | -0.223 | +0.020 (-0.315 .. +0.382) | 0.082 | NOT ROBUST · THIN (n < 100) | 26 / 0 |
| DOTUSDT | H4 | v1 | 12 | -0.437 | -0.476 (-0.917 .. +0.152) | -0.515 | -0.318 (-0.804 .. +0.295) | 0.038 | CANNOT SEPARATE | 9 / 0 |
| TRXUSDT | H1 | v1 | 53 | +0.305 | +0.078 (-0.292 .. +0.439) | -0.150 | +0.249 (-0.136 .. +0.637) | 0.203 | NOT ROBUST · THIN (n < 100) | 20 / 0 |
| TRXUSDT | H4 | v1 | 8 | -0.569 | -0.654 (-1.090 .. +0.094) | -0.740 | -0.365 (-0.853 .. +0.367) | 0.093 | CANNOT SEPARATE | 12 / 0 |
| BCHUSDT | H1 | v1 | 62 | -0.162 | -0.260 (-0.537 .. +0.052) | -0.359 | -0.157 (-0.405 .. +0.107) | 0.097 | NOT ROBUST · THIN (n < 100) | 44 / 0 |
| BCHUSDT | H4 | v1 | 23 | -0.106 | -0.143 (-0.551 .. +0.290) | -0.180 | -0.168 (-0.591 .. +0.268) | 0.039 | NOT ROBUST · THIN (n < 100) | 8 / 0 |
| ETCUSDT | H1 | v1 | 52 | -0.090 | -0.181 (-0.511 .. +0.181) | -0.273 | -0.159 (-0.537 .. +0.194) | 0.078 | NOT ROBUST · THIN (n < 100) | 34 / 0 |
| ETCUSDT | H4 | v1 | 13 | -0.194 | -0.243 (-0.817 .. +0.347) | -0.293 | -0.091 (-0.617 .. +0.464) | 0.050 | CANNOT SEPARATE | 5 / 0 |
| XLMUSDT | H1 | v1 | 54 | +0.161 | +0.051 (-0.300 .. +0.393) | -0.059 | +0.174 (-0.173 .. +0.539) | 0.103 | NOT ROBUST · THIN (n < 100) | 41 / 0 |
| XLMUSDT | H4 | v1 | 10 | -0.008 | -0.058 (-0.901 .. +0.884) | -0.109 | -0.011 (-0.776 .. +0.741) | 0.049 | CANNOT SEPARATE | 10 / 0 |
| ATOMUSDT | H1 | v1 | 47 | -0.335 | -0.434 (-0.694 .. -0.148) | -0.532 | -0.234 (-0.495 .. +0.055) | 0.089 | NOT ROBUST · THIN (n < 100) | 31 / 0 |
| ATOMUSDT | H4 | v1 | 14 | -0.296 | -0.343 (-0.873 .. +0.296) | -0.391 | -0.417 (-0.991 .. +0.268) | 0.046 | CANNOT SEPARATE | 11 / 0 |

Verdict counts: CANNOT SEPARATE: 11, NOT ROBUST: 13. Combinations: 24, failed to run: 0.
These twelve assets are not twelve independent samples (crypto pairs move together) and they are survivors of 2020–2025; the pooled reading with the week-across-assets cluster is in `reports/p1c_summary.md`.
