# P1c — forecast on the replication assets, per asset x timeframe (reading a)

Generated 2026-12-26T18:53:10Z · study version `p1-forecast-v1` (code unchanged) · protocol `P1C_PROTOCOL.md` written 2026-12-26T18:46:58Z · market SPOT · venue Binance · source data.binance.vision 1m klines.
TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. PROVISIONAL. Every number below was read from `reports/p1c_forecast.json`.

Assets run, in the declared order: BNBUSDT, XRPUSDT, ADAUSDT, DOGEUSDT, LTCUSDT, LINKUSDT, DOTUSDT, TRXUSDT, BCHUSDT, ETCUSDT, XLMUSDT, ATOMUSDT. Timeframes: H1, H4. Variant family `adr_days` = ['all', 'split'], chosen per asset on TRAIN only.
Costs: maker 10 bps, taker 10 bps, slippage 5 bps a round trip, spread 2 bps (an ASSUMPTION, declared in the protocol; not measured). Intervals: 95 % cluster bootstrap, cluster = UTC week of the setup.

| asset | tf | chosen | n | gross R | net R x1 (95 %) | net R x2 | real − random, net x1 (95 %) | median cost R | verdict | look-ahead check: plans compared / differ |
|---|---|---|---|---|---|---|---|---|---|---|
| BNBUSDT | H1 | all | 256 | +0.003 | -0.207 (-0.323 .. -0.082) | -0.417 | +0.079 (-0.054 .. +0.215) | 0.195 | NOT ROBUST | 81 / 0 |
| BNBUSDT | H4 | all | 72 | +0.246 | +0.077 (-0.189 .. +0.328) | -0.091 | +0.256 (-0.014 .. +0.521) | 0.158 | NOT ROBUST · THIN (n < 100) | 23 / 0 |
| XRPUSDT | H1 | all | 256 | -0.011 | -0.150 (-0.259 .. -0.038) | -0.288 | +0.056 (-0.059 .. +0.175) | 0.122 | NOT ROBUST | 74 / 0 |
| XRPUSDT | H4 | split | 82 | +0.092 | -0.018 (-0.201 .. +0.180) | -0.128 | +0.181 (+0.003 .. +0.366) | 0.094 | NOT ROBUST · THIN (n < 100) | 24 / 0 |
| ADAUSDT | H1 | all | 252 | +0.012 | -0.123 (-0.235 .. -0.003) | -0.257 | +0.041 (-0.084 .. +0.163) | 0.127 | NOT ROBUST | 87 / 0 |
| ADAUSDT | H4 | all | 56 | +0.023 | -0.087 (-0.315 .. +0.165) | -0.197 | +0.056 (-0.171 .. +0.321) | 0.085 | NOT ROBUST · THIN (n < 100) | 20 / 0 |
| DOGEUSDT | H1 | split | 243 | -0.120 | -0.242 (-0.355 .. -0.127) | -0.363 | -0.071 (-0.182 .. +0.048) | 0.108 | NOT ROBUST | 76 / 0 |
| DOGEUSDT | H4 | all | 65 | -0.150 | -0.239 (-0.460 .. -0.000) | -0.329 | -0.137 (-0.395 .. +0.129) | 0.086 | NOT ROBUST · THIN (n < 100) | 22 / 0 |
| LTCUSDT | H1 | all | 257 | -0.082 | -0.231 (-0.342 .. -0.130) | -0.380 | -0.046 (-0.158 .. +0.061) | 0.138 | NOT ROBUST | 80 / 0 |
| LTCUSDT | H4 | split | 71 | -0.000 | -0.115 (-0.288 .. +0.071) | -0.230 | -0.000 (-0.179 .. +0.198) | 0.101 | NOT ROBUST · THIN (n < 100) | 15 / 0 |
| LINKUSDT | H1 | all | 266 | -0.012 | -0.132 (-0.252 .. -0.020) | -0.252 | +0.022 (-0.096 .. +0.148) | 0.117 | NOT ROBUST | 78 / 0 |
| LINKUSDT | H4 | split | 70 | +0.126 | +0.012 (-0.210 .. +0.237) | -0.101 | +0.177 (-0.042 .. +0.407) | 0.096 | NOT ROBUST · THIN (n < 100) | 12 / 0 |
| DOTUSDT | H1 | all | 251 | -0.027 | -0.160 (-0.270 .. -0.055) | -0.293 | +0.005 (-0.116 .. +0.116) | 0.128 | NOT ROBUST | 76 / 0 |
| DOTUSDT | H4 | all | 64 | +0.080 | -0.027 (-0.284 .. +0.242) | -0.134 | +0.070 (-0.218 .. +0.371) | 0.097 | NOT ROBUST · THIN (n < 100) | 14 / 0 |
| TRXUSDT | H1 | all | 245 | -0.090 | -0.420 (-0.541 .. -0.296) | -0.750 | +0.006 (-0.109 .. +0.129) | 0.301 | NOT ROBUST | 89 / 0 |
| TRXUSDT | H4 | split | 70 | +0.172 | -0.093 (-0.343 .. +0.136) | -0.358 | +0.260 (+0.004 .. +0.535) | 0.233 | NOT ROBUST · THIN (n < 100) | 29 / 0 |
| BCHUSDT | H1 | split | 253 | -0.044 | -0.168 (-0.288 .. -0.049) | -0.293 | +0.021 (-0.100 .. +0.134) | 0.118 | NOT ROBUST | 67 / 0 |
| BCHUSDT | H4 | split | 87 | +0.050 | -0.046 (-0.246 .. +0.148) | -0.142 | +0.092 (-0.098 .. +0.291) | 0.089 | NOT ROBUST · THIN (n < 100) | 13 / 0 |
| ETCUSDT | H1 | split | 261 | +0.006 | -0.131 (-0.238 .. -0.033) | -0.269 | +0.038 (-0.067 .. +0.154) | 0.133 | NOT ROBUST | 82 / 0 |
| ETCUSDT | H4 | split | 76 | +0.074 | -0.040 (-0.215 .. +0.150) | -0.155 | +0.098 (-0.081 .. +0.294) | 0.095 | NOT ROBUST · THIN (n < 100) | 29 / 0 |
| XLMUSDT | H1 | all | 253 | +0.001 | -0.158 (-0.265 .. -0.046) | -0.318 | +0.077 (-0.038 .. +0.199) | 0.143 | NOT ROBUST | 86 / 0 |
| XLMUSDT | H4 | all | 60 | -0.107 | -0.216 (-0.440 .. +0.020) | -0.326 | -0.095 (-0.327 .. +0.162) | 0.085 | NOT ROBUST · THIN (n < 100) | 25 / 0 |
| ATOMUSDT | H1 | all | 247 | -0.022 | -0.154 (-0.272 .. -0.034) | -0.285 | +0.011 (-0.113 .. +0.124) | 0.126 | NOT ROBUST | 79 / 0 |
| ATOMUSDT | H4 | all | 53 | +0.102 | +0.005 (-0.277 .. +0.272) | -0.093 | +0.124 (-0.166 .. +0.412) | 0.080 | NOT ROBUST · THIN (n < 100) | 16 / 0 |

Verdict counts: NOT ROBUST: 24. Combinations: 24, failed to run: 0.
These twelve assets are not twelve independent samples (crypto pairs move together) and they are survivors of 2020–2025; the pooled reading with the week-across-assets cluster is in `reports/p1c_summary.md`.
