# P1c — smc_ob_v2 on the replication assets, per asset x timeframe (reading a)

Generated 2026-12-26T18:53:39Z · study version `p1-strat-v1` (code unchanged) · protocol `P1C_PROTOCOL.md` written 2026-12-26T18:46:58Z · market SPOT · venue Binance · source data.binance.vision 1m klines.
TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. PROVISIONAL. Every number below was read from `reports/p1c_smc_ob_v2.json`.

Assets run, in the declared order: BNBUSDT, XRPUSDT, ADAUSDT, DOGEUSDT, LTCUSDT, LINKUSDT, DOTUSDT, TRXUSDT, BCHUSDT, ETCUSDT, XLMUSDT, ATOMUSDT. Timeframes: H1. Variant family `version` = ['v2'], chosen per asset on TRAIN only.
Costs: maker 10 bps, taker 10 bps, slippage 5 bps a round trip, spread 2 bps (an ASSUMPTION, declared in the protocol; not measured). Intervals: 95 % cluster bootstrap, cluster = UTC week of the setup.

| asset | tf | chosen | n | gross R | net R x1 (95 %) | net R x2 | real − random, net x1 (95 %) | median cost R | verdict | look-ahead check: plans compared / differ |
|---|---|---|---|---|---|---|---|---|---|---|
| BNBUSDT | H1 | v2 | 125 | -0.124 | -0.307 (-0.598 .. -0.023) | -0.491 | -0.130 (-0.393 .. +0.153) | 0.151 | NOT ROBUST | 51 / 0 |
| XRPUSDT | H1 | v2 | 113 | -0.145 | -0.301 (-0.521 .. -0.057) | -0.458 | -0.208 (-0.446 .. +0.041) | 0.138 | NOT ROBUST | 38 / 0 |
| ADAUSDT | H1 | v2 | 108 | +0.022 | -0.099 (-0.406 .. +0.223) | -0.220 | -0.033 (-0.336 .. +0.276) | 0.108 | NOT ROBUST | 39 / 0 |
| DOGEUSDT | H1 | v2 | 115 | -0.097 | -0.201 (-0.480 .. +0.071) | -0.306 | -0.113 (-0.380 .. +0.180) | 0.093 | NOT ROBUST | 30 / 0 |
| LTCUSDT | H1 | v2 | 130 | -0.192 | -0.331 (-0.574 .. -0.063) | -0.469 | -0.142 (-0.383 .. +0.093) | 0.121 | NOT ROBUST | 44 / 0 |
| LINKUSDT | H1 | v2 | 113 | -0.166 | -0.265 (-0.502 .. +0.005) | -0.365 | -0.199 (-0.447 .. +0.076) | 0.093 | NOT ROBUST | 34 / 0 |
| DOTUSDT | H1 | v2 | 114 | -0.059 | -0.168 (-0.462 .. +0.151) | -0.276 | -0.046 (-0.341 .. +0.279) | 0.103 | NOT ROBUST | 39 / 0 |
| TRXUSDT | H1 | v2 | 71 | +0.382 | +0.121 (-0.270 .. +0.464) | -0.140 | +0.259 (-0.106 .. +0.630) | 0.225 | NOT ROBUST · THIN (n < 100) | 38 / 0 |
| BCHUSDT | H1 | v2 | 94 | -0.135 | -0.250 (-0.521 .. +0.037) | -0.364 | -0.052 (-0.329 .. +0.253) | 0.100 | NOT ROBUST · THIN (n < 100) | 57 / 0 |
| ETCUSDT | H1 | v2 | 102 | -0.100 | -0.219 (-0.520 .. +0.117) | -0.339 | -0.112 (-0.403 .. +0.212) | 0.114 | NOT ROBUST | 49 / 0 |
| XLMUSDT | H1 | v2 | 121 | -0.006 | -0.138 (-0.423 .. +0.152) | -0.270 | -0.088 (-0.381 .. +0.219) | 0.112 | NOT ROBUST | 41 / 0 |
| ATOMUSDT | H1 | v2 | 116 | +0.266 | +0.143 (-0.184 .. +0.458) | +0.020 | +0.305 (+0.003 .. +0.624) | 0.112 | NOT ROBUST | 43 / 0 |

Verdict counts: NOT ROBUST: 12. Combinations: 12, failed to run: 0.
These twelve assets are not twelve independent samples (crypto pairs move together) and they are survivors of 2020–2025; the pooled reading with the week-across-assets cluster is in `reports/p1c_summary.md`.
