# P1c — break_retest on the replication assets, per asset x timeframe (reading a)

Generated 2026-12-26T18:53:26Z · study version `p1-strat-v1` (code unchanged) · protocol `P1C_PROTOCOL.md` written 2026-12-26T18:46:58Z · market SPOT · venue Binance · source data.binance.vision 1m klines.
TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. PROVISIONAL. Every number below was read from `reports/p1c_break_retest.json`.

Assets run, in the declared order: BNBUSDT, XRPUSDT, ADAUSDT, DOGEUSDT, LTCUSDT, LINKUSDT, DOTUSDT, TRXUSDT, BCHUSDT, ETCUSDT, XLMUSDT, ATOMUSDT. Timeframes: H1, H4. Variant family `version` = ['v1'], chosen per asset on TRAIN only.
Costs: maker 10 bps, taker 10 bps, slippage 5 bps a round trip, spread 2 bps (an ASSUMPTION, declared in the protocol; not measured). Intervals: 95 % cluster bootstrap, cluster = UTC week of the setup.

| asset | tf | chosen | n | gross R | net R x1 (95 %) | net R x2 | real − random, net x1 (95 %) | median cost R | verdict | look-ahead check: plans compared / differ |
|---|---|---|---|---|---|---|---|---|---|---|
| BNBUSDT | H1 | v1 | 220 | -0.016 | -0.398 (-0.613 .. -0.188) | -0.779 | -0.046 (-0.252 .. +0.182) | 0.337 | NOT ROBUST | 85 / 0 |
| BNBUSDT | H4 | v1 | 43 | +0.027 | -0.173 (-0.581 .. +0.282) | -0.373 | +0.053 (-0.360 .. +0.545) | 0.167 | NOT ROBUST · THIN (n < 100) | 43 / 0 |
| XRPUSDT | H1 | v1 | 210 | +0.067 | -0.255 (-0.468 .. -0.022) | -0.576 | +0.085 (-0.140 .. +0.318) | 0.295 | NOT ROBUST | 66 / 0 |
| XRPUSDT | H4 | v1 | 33 | +0.028 | -0.108 (-0.565 .. +0.434) | -0.243 | -0.017 (-0.527 .. +0.560) | 0.134 | NOT ROBUST · THIN (n < 100) | 12 / 0 |
| ADAUSDT | H1 | v1 | 234 | +0.191 | -0.044 (-0.236 .. +0.149) | -0.280 | +0.120 (-0.061 .. +0.316) | 0.213 | NOT WORTH THE COST | 72 / 0 |
| ADAUSDT | H4 | v1 | 60 | +0.292 | +0.178 (-0.230 .. +0.633) | +0.065 | +0.352 (-0.077 .. +0.800) | 0.106 | NOT ROBUST · THIN (n < 100) | 8 / 0 |
| DOGEUSDT | H1 | v1 | 221 | +0.161 | -0.064 (-0.298 .. +0.170) | -0.289 | +0.129 (-0.100 .. +0.365) | 0.189 | NOT ROBUST | 74 / 0 |
| DOGEUSDT | H4 | v1 | 38 | -0.391 | -0.505 (-0.806 .. -0.162) | -0.620 | -0.268 (-0.615 .. +0.084) | 0.102 | NOT ROBUST · THIN (n < 100) | 13 / 0 |
| LTCUSDT | H1 | v1 | 223 | -0.194 | -0.460 (-0.641 .. -0.263) | -0.726 | -0.190 (-0.367 .. +0.002) | 0.235 | NOT ROBUST | 98 / 0 |
| LTCUSDT | H4 | v1 | 41 | -0.031 | -0.155 (-0.575 .. +0.267) | -0.279 | -0.158 (-0.613 .. +0.321) | 0.114 | NOT ROBUST · THIN (n < 100) | 21 / 0 |
| LINKUSDT | H1 | v1 | 218 | +0.030 | -0.168 (-0.367 .. +0.036) | -0.365 | +0.057 (-0.143 .. +0.294) | 0.195 | NOT ROBUST | 91 / 0 |
| LINKUSDT | H4 | v1 | 32 | -0.011 | -0.110 (-0.688 .. +0.614) | -0.208 | -0.057 (-0.679 .. +0.762) | 0.093 | NOT ROBUST · THIN (n < 100) | 15 / 0 |
| DOTUSDT | H1 | v1 | 240 | +0.090 | -0.140 (-0.332 .. +0.074) | -0.370 | +0.089 (-0.126 .. +0.281) | 0.206 | NOT ROBUST | 96 / 0 |
| DOTUSDT | H4 | v1 | 37 | -0.063 | -0.174 (-0.607 .. +0.266) | -0.284 | -0.088 (-0.480 .. +0.344) | 0.110 | NOT ROBUST · THIN (n < 100) | 17 / 0 |
| TRXUSDT | H1 | v1 | 133 | -0.135 | -0.701 (-0.941 .. -0.444) | -1.268 | -0.051 (-0.288 .. +0.192) | 0.528 | NOT ROBUST | 88 / 0 |
| TRXUSDT | H4 | v1 | 44 | -0.362 | -0.620 (-0.967 .. -0.202) | -0.879 | -0.276 (-0.627 .. +0.118) | 0.244 | NOT ROBUST · THIN (n < 100) | 19 / 0 |
| BCHUSDT | H1 | v1 | 219 | +0.045 | -0.184 (-0.401 .. +0.034) | -0.413 | -0.003 (-0.245 .. +0.226) | 0.215 | NOT ROBUST | 94 / 0 |
| BCHUSDT | H4 | v1 | 50 | +0.237 | +0.127 (-0.340 .. +0.667) | +0.017 | +0.255 (-0.237 .. +0.792) | 0.108 | NOT ROBUST · THIN (n < 100) | 24 / 0 |
| ETCUSDT | H1 | v1 | 222 | +0.187 | -0.057 (-0.280 .. +0.164) | -0.302 | +0.144 (-0.077 .. +0.372) | 0.231 | NOT ROBUST | 89 / 0 |
| ETCUSDT | H4 | v1 | 37 | +0.011 | -0.107 (-0.662 .. +0.430) | -0.225 | -0.011 (-0.528 .. +0.596) | 0.123 | NOT ROBUST · THIN (n < 100) | 15 / 0 |
| XLMUSDT | H1 | v1 | 245 | +0.061 | -0.205 (-0.391 .. +0.002) | -0.470 | +0.055 (-0.144 .. +0.273) | 0.261 | NOT ROBUST | 90 / 0 |
| XLMUSDT | H4 | v1 | 38 | +0.518 | +0.395 (-0.083 .. +0.881) | +0.271 | +0.582 (+0.060 .. +1.056) | 0.126 | NOT ROBUST · THIN (n < 100) | 21 / 0 |
| ATOMUSDT | H1 | v1 | 218 | -0.058 | -0.297 (-0.491 .. -0.097) | -0.536 | -0.081 (-0.276 .. +0.117) | 0.221 | NOT ROBUST | 85 / 0 |
| ATOMUSDT | H4 | v1 | 47 | +0.336 | +0.229 (-0.214 .. +0.658) | +0.122 | +0.302 (-0.149 .. +0.768) | 0.102 | NOT ROBUST · THIN (n < 100) | 13 / 0 |

Verdict counts: NOT ROBUST: 23, NOT WORTH THE COST: 1. Combinations: 24, failed to run: 0.
These twelve assets are not twelve independent samples (crypto pairs move together) and they are survivors of 2020–2025; the pooled reading with the week-across-assets cluster is in `reports/p1c_summary.md`.
