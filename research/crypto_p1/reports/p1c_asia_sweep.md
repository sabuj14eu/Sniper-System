# P1c — asia_sweep on the replication assets, per asset x timeframe (reading a)

Generated 2026-12-26T18:53:22Z · study version `p1-strat-v1` (code unchanged) · protocol `P1C_PROTOCOL.md` written 2026-12-26T18:46:58Z · market SPOT · venue Binance · source data.binance.vision 1m klines.
TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. PROVISIONAL. Every number below was read from `reports/p1c_asia_sweep.json`.

Assets run, in the declared order: BNBUSDT, XRPUSDT, ADAUSDT, DOGEUSDT, LTCUSDT, LINKUSDT, DOTUSDT, TRXUSDT, BCHUSDT, ETCUSDT, XLMUSDT, ATOMUSDT. Timeframes: H1. Variant family `version` = ['v1'], chosen per asset on TRAIN only.
Costs: maker 10 bps, taker 10 bps, slippage 5 bps a round trip, spread 2 bps (an ASSUMPTION, declared in the protocol; not measured). Intervals: 95 % cluster bootstrap, cluster = UTC week of the setup.

| asset | tf | chosen | n | gross R | net R x1 (95 %) | net R x2 | real − random, net x1 (95 %) | median cost R | verdict | look-ahead check: plans compared / differ |
|---|---|---|---|---|---|---|---|---|---|---|
| BNBUSDT | H1 | v1 | 145 | -0.037 | -0.514 (-0.782 .. -0.233) | -0.992 | -0.011 (-0.272 .. +0.266) | 0.403 | NOT ROBUST | 56 / 0 |
| XRPUSDT | H1 | v1 | 185 | -0.100 | -0.479 (-0.688 .. -0.262) | -0.858 | -0.133 (-0.338 .. +0.097) | 0.353 | NOT ROBUST | 67 / 0 |
| ADAUSDT | H1 | v1 | 160 | -0.054 | -0.360 (-0.621 .. -0.106) | -0.666 | -0.082 (-0.351 .. +0.183) | 0.280 | NOT ROBUST | 67 / 0 |
| DOGEUSDT | H1 | v1 | 156 | +0.225 | -0.066 (-0.331 .. +0.209) | -0.357 | +0.261 (-0.007 .. +0.534) | 0.250 | NOT ROBUST | 56 / 0 |
| LTCUSDT | H1 | v1 | 155 | +0.208 | -0.146 (-0.431 .. +0.127) | -0.500 | +0.242 (-0.017 .. +0.526) | 0.328 | NOT ROBUST | 60 / 0 |
| LINKUSDT | H1 | v1 | 197 | +0.040 | -0.239 (-0.440 .. -0.032) | -0.518 | +0.097 (-0.123 .. +0.314) | 0.257 | NOT ROBUST | 58 / 0 |
| DOTUSDT | H1 | v1 | 188 | -0.022 | -0.327 (-0.591 .. -0.054) | -0.632 | +0.038 (-0.237 .. +0.316) | 0.275 | NOT ROBUST | 53 / 0 |
| TRXUSDT | H1 | v1 | 166 | -0.128 | -0.900 (-1.137 .. -0.663) | -1.672 | -0.178 (-0.386 .. +0.052) | 0.734 | NOT ROBUST | 56 / 0 |
| BCHUSDT | H1 | v1 | 154 | +0.009 | -0.302 (-0.526 .. -0.044) | -0.613 | -0.004 (-0.242 .. +0.251) | 0.278 | NOT ROBUST | 54 / 0 |
| ETCUSDT | H1 | v1 | 133 | +0.038 | -0.292 (-0.589 .. +0.021) | -0.623 | +0.076 (-0.205 .. +0.372) | 0.297 | NOT ROBUST | 63 / 0 |
| XLMUSDT | H1 | v1 | 157 | -0.131 | -0.477 (-0.734 .. -0.192) | -0.823 | -0.065 (-0.327 .. +0.192) | 0.312 | NOT ROBUST | 53 / 0 |
| ATOMUSDT | H1 | v1 | 171 | +0.080 | -0.237 (-0.514 .. +0.045) | -0.554 | +0.137 (-0.135 .. +0.424) | 0.294 | NOT ROBUST | 65 / 0 |

Verdict counts: NOT ROBUST: 12. Combinations: 12, failed to run: 0.
These twelve assets are not twelve independent samples (crypto pairs move together) and they are survivors of 2020–2025; the pooled reading with the week-across-assets cluster is in `reports/p1c_summary.md`.
