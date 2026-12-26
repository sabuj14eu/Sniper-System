# P1c — elliott on the replication assets, per asset x timeframe (reading a)

Generated 2026-12-26T18:53:17Z · study version `p1-elliott-v1` (code unchanged) · protocol `P1C_PROTOCOL.md` written 2026-12-26T18:46:58Z · market SPOT · venue Binance · source data.binance.vision 1m klines.
TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. PROVISIONAL. Every number below was read from `reports/p1c_elliott.json`.

Assets run, in the declared order: BNBUSDT, XRPUSDT, ADAUSDT, DOGEUSDT, LTCUSDT, LINKUSDT, DOTUSDT, TRXUSDT, BCHUSDT, ETCUSDT, XLMUSDT, ATOMUSDT. Timeframes: H1, H4. Variant family `strength` = [8], chosen per asset on TRAIN only.
Costs: maker 10 bps, taker 10 bps, slippage 5 bps a round trip, spread 2 bps (an ASSUMPTION, declared in the protocol; not measured). Intervals: 95 % cluster bootstrap, cluster = UTC week of the setup.

| asset | tf | chosen | n | gross R | net R x1 (95 %) | net R x2 | real − random, net x1 (95 %) | median cost R | verdict | look-ahead check: plans compared / differ |
|---|---|---|---|---|---|---|---|---|---|---|
| BNBUSDT | H1 | 8 | 173 | +0.063 | -0.084 (-0.284 .. +0.121) | -0.231 | +0.011 (-0.190 .. +0.210) | 0.111 | NOT ROBUST | 84 / 0 |
| BNBUSDT | H4 | 8 | 42 | +0.033 | -0.054 (-0.416 .. +0.318) | -0.140 | +0.040 (-0.322 .. +0.413) | 0.057 | NOT ROBUST · THIN (n < 100) | 19 / 0 |
| XRPUSDT | H1 | 8 | 151 | +0.048 | -0.049 (-0.218 .. +0.126) | -0.147 | +0.056 (-0.131 .. +0.233) | 0.082 | NOT ROBUST | 85 / 0 |
| XRPUSDT | H4 | 8 | 48 | +0.123 | +0.082 (-0.234 .. +0.387) | +0.041 | +0.106 (-0.214 .. +0.411) | 0.038 | NOT ROBUST · THIN (n < 100) | 16 / 0 |
| ADAUSDT | H1 | 8 | 195 | -0.041 | -0.119 (-0.260 .. +0.025) | -0.197 | -0.034 (-0.185 .. +0.111) | 0.071 | NOT ROBUST | 84 / 0 |
| ADAUSDT | H4 | 8 | 52 | -0.015 | -0.051 (-0.363 .. +0.267) | -0.088 | -0.019 (-0.319 .. +0.283) | 0.035 | NOT ROBUST · THIN (n < 100) | 19 / 0 |
| DOGEUSDT | H1 | 8 | 186 | +0.091 | +0.006 (-0.165 .. +0.182) | -0.079 | +0.097 (-0.071 .. +0.274) | 0.068 | NOT ROBUST | 79 / 0 |
| DOGEUSDT | H4 | 8 | 40 | +0.312 | +0.278 (-0.076 .. +0.647) | +0.243 | +0.166 (-0.175 .. +0.493) | 0.032 | NOT ROBUST · THIN (n < 100) | 16 / 0 |
| LTCUSDT | H1 | 8 | 184 | -0.213 | -0.317 (-0.497 .. -0.124) | -0.421 | -0.202 (-0.391 .. +0.004) | 0.093 | NOT ROBUST | 85 / 0 |
| LTCUSDT | H4 | 8 | 37 | -0.407 | -0.456 (-0.698 .. -0.169) | -0.504 | -0.396 (-0.683 .. -0.106) | 0.041 | NOT ROBUST · THIN (n < 100) | 23 / 0 |
| LINKUSDT | H1 | 8 | 189 | +0.003 | -0.081 (-0.273 .. +0.121) | -0.165 | -0.032 (-0.226 .. +0.168) | 0.066 | NOT ROBUST | 91 / 0 |
| LINKUSDT | H4 | 8 | 50 | -0.033 | -0.065 (-0.350 .. +0.223) | -0.097 | -0.014 (-0.324 .. +0.288) | 0.030 | NOT ROBUST · THIN (n < 100) | 25 / 0 |
| DOTUSDT | H1 | 8 | 199 | -0.015 | -0.105 (-0.254 .. +0.050) | -0.195 | -0.026 (-0.180 .. +0.136) | 0.068 | NOT ROBUST | 81 / 0 |
| DOTUSDT | H4 | 8 | 50 | -0.109 | -0.143 (-0.445 .. +0.176) | -0.177 | -0.122 (-0.434 .. +0.220) | 0.030 | NOT ROBUST · THIN (n < 100) | 25 / 0 |
| TRXUSDT | H1 | 8 | 184 | +0.150 | -0.069 (-0.269 .. +0.145) | -0.289 | +0.075 (-0.149 .. +0.323) | 0.177 | NOT ROBUST | 86 / 0 |
| TRXUSDT | H4 | 8 | 44 | +0.708 | +0.589 (-0.293 .. +1.999) | +0.470 | +0.483 (-0.291 .. +1.636) | 0.086 | NOT ROBUST · THIN (n < 100) | 25 / 0 |
| BCHUSDT | H1 | 8 | 171 | -0.210 | -0.293 (-0.451 .. -0.138) | -0.376 | -0.268 (-0.426 .. -0.108) | 0.075 | NOT ROBUST | 87 / 0 |
| BCHUSDT | H4 | 8 | 35 | -0.105 | -0.147 (-0.509 .. +0.214) | -0.190 | -0.019 (-0.373 .. +0.358) | 0.039 | NOT ROBUST · THIN (n < 100) | 21 / 0 |
| ETCUSDT | H1 | 8 | 179 | +0.051 | -0.040 (-0.236 .. +0.158) | -0.132 | +0.012 (-0.185 .. +0.209) | 0.080 | NOT ROBUST | 77 / 0 |
| ETCUSDT | H4 | 8 | 45 | +0.257 | +0.219 (-0.144 .. +0.579) | +0.181 | +0.260 (-0.086 .. +0.618) | 0.036 | NOT ROBUST · THIN (n < 100) | 19 / 0 |
| XLMUSDT | H1 | 8 | 164 | +0.059 | -0.040 (-0.212 .. +0.132) | -0.138 | +0.045 (-0.126 .. +0.225) | 0.088 | NOT ROBUST | 75 / 0 |
| XLMUSDT | H4 | 8 | 53 | +0.070 | -0.029 (-0.361 .. +0.299) | -0.128 | +0.055 (-0.233 .. +0.352) | 0.034 | NOT ROBUST · THIN (n < 100) | 23 / 0 |
| ATOMUSDT | H1 | 8 | 181 | -0.152 | -0.250 (-0.418 .. -0.071) | -0.349 | -0.173 (-0.354 .. +0.008) | 0.077 | NOT ROBUST | 88 / 0 |
| ATOMUSDT | H4 | 8 | 56 | -0.056 | -0.100 (-0.412 .. +0.206) | -0.144 | -0.020 (-0.345 .. +0.336) | 0.033 | NOT ROBUST · THIN (n < 100) | 21 / 0 |

Verdict counts: NOT ROBUST: 24. Combinations: 24, failed to run: 0.
These twelve assets are not twelve independent samples (crypto pairs move together) and they are survivors of 2020–2025; the pooled reading with the week-across-assets cluster is in `reports/p1c_summary.md`.
