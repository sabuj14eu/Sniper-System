# P1c — smc_ob_v1 on the replication assets, per asset x timeframe (reading a)

Generated 2026-12-26T18:53:33Z · study version `p1-strat-v1` (code unchanged) · protocol `P1C_PROTOCOL.md` written 2026-12-26T18:46:58Z · market SPOT · venue Binance · source data.binance.vision 1m klines.
TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. PROVISIONAL. Every number below was read from `reports/p1c_smc_ob_v1.json`.

Assets run, in the declared order: BNBUSDT, XRPUSDT, ADAUSDT, DOGEUSDT, LTCUSDT, LINKUSDT, DOTUSDT, TRXUSDT, BCHUSDT, ETCUSDT, XLMUSDT, ATOMUSDT. Timeframes: H1. Variant family `version` = ['v1'], chosen per asset on TRAIN only.
Costs: maker 10 bps, taker 10 bps, slippage 5 bps a round trip, spread 2 bps (an ASSUMPTION, declared in the protocol; not measured). Intervals: 95 % cluster bootstrap, cluster = UTC week of the setup.

| asset | tf | chosen | n | gross R | net R x1 (95 %) | net R x2 | real − random, net x1 (95 %) | median cost R | verdict | look-ahead check: plans compared / differ |
|---|---|---|---|---|---|---|---|---|---|---|
| BNBUSDT | H1 | v1 | 242 | -0.191 | -0.470 (-0.630 .. -0.313) | -0.749 | -0.212 (-0.381 .. -0.034) | 0.248 | NOT ROBUST | 127 / 0 |
| XRPUSDT | H1 | v1 | 262 | +0.051 | -0.176 (-0.344 .. -0.001) | -0.402 | +0.023 (-0.151 .. +0.208) | 0.213 | NOT ROBUST | 119 / 0 |
| ADAUSDT | H1 | v1 | 224 | +0.029 | -0.144 (-0.335 .. +0.054) | -0.318 | -0.010 (-0.208 .. +0.192) | 0.164 | NOT ROBUST | 132 / 0 |
| DOGEUSDT | H1 | v1 | 255 | -0.067 | -0.231 (-0.404 .. -0.069) | -0.395 | -0.076 (-0.244 .. +0.103) | 0.144 | NOT ROBUST | 112 / 0 |
| LTCUSDT | H1 | v1 | 235 | -0.083 | -0.302 (-0.472 .. -0.130) | -0.520 | -0.130 (-0.310 .. +0.043) | 0.197 | NOT ROBUST | 122 / 0 |
| LINKUSDT | H1 | v1 | 243 | -0.002 | -0.158 (-0.335 .. +0.015) | -0.314 | -0.026 (-0.205 .. +0.151) | 0.145 | NOT ROBUST | 126 / 0 |
| DOTUSDT | H1 | v1 | 247 | +0.103 | -0.067 (-0.231 .. +0.099) | -0.237 | +0.143 (-0.046 .. +0.327) | 0.154 | NOT ROBUST | 119 / 0 |
| TRXUSDT | H1 | v1 | 184 | -0.163 | -0.598 (-0.775 .. -0.411) | -1.034 | -0.043 (-0.234 .. +0.146) | 0.389 | NOT ROBUST | 107 / 0 |
| BCHUSDT | H1 | v1 | 210 | -0.041 | -0.228 (-0.421 .. -0.033) | -0.416 | -0.091 (-0.286 .. +0.104) | 0.167 | NOT ROBUST | 130 / 0 |
| ETCUSDT | H1 | v1 | 248 | -0.112 | -0.308 (-0.455 .. -0.164) | -0.503 | -0.061 (-0.208 .. +0.081) | 0.185 | NOT ROBUST | 132 / 0 |
| XLMUSDT | H1 | v1 | 242 | -0.094 | -0.300 (-0.461 .. -0.125) | -0.507 | -0.086 (-0.264 .. +0.087) | 0.192 | NOT ROBUST | 118 / 0 |
| ATOMUSDT | H1 | v1 | 252 | -0.071 | -0.245 (-0.412 .. -0.082) | -0.420 | -0.056 (-0.224 .. +0.115) | 0.159 | NOT ROBUST | 120 / 0 |

Verdict counts: NOT ROBUST: 12. Combinations: 12, failed to run: 0.
These twelve assets are not twelve independent samples (crypto pairs move together) and they are survivors of 2020–2025; the pooled reading with the week-across-assets cluster is in `reports/p1c_summary.md`.
