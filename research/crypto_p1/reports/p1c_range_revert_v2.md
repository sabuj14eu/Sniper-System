# P1c — range_revert_v2 on the replication assets, per asset x timeframe (reading a)

Generated 2026-12-26T18:53:44Z · study version `p1-strat-v1` (code unchanged) · protocol `P1C_PROTOCOL.md` written 2026-12-26T18:46:58Z · market SPOT · venue Binance · source data.binance.vision 1m klines.
TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. PROVISIONAL. Every number below was read from `reports/p1c_range_revert_v2.json`.

Assets run, in the declared order: BNBUSDT, XRPUSDT, ADAUSDT, DOGEUSDT, LTCUSDT, LINKUSDT, DOTUSDT, TRXUSDT, BCHUSDT, ETCUSDT, XLMUSDT, ATOMUSDT. Timeframes: H1. Variant family `version` = ['v2'], chosen per asset on TRAIN only.
Costs: maker 10 bps, taker 10 bps, slippage 5 bps a round trip, spread 2 bps (an ASSUMPTION, declared in the protocol; not measured). Intervals: 95 % cluster bootstrap, cluster = UTC week of the setup.

| asset | tf | chosen | n | gross R | net R x1 (95 %) | net R x2 | real − random, net x1 (95 %) | median cost R | verdict | look-ahead check: plans compared / differ |
|---|---|---|---|---|---|---|---|---|---|---|
| BNBUSDT | H1 | v2 | 109 | +0.134 | -0.085 (-0.402 .. +0.288) | -0.303 | +0.122 (-0.178 .. +0.473) | 0.191 | NOT ROBUST | 44 / 0 |
| XRPUSDT | H1 | v2 | 88 | +0.060 | -0.089 (-0.429 .. +0.296) | -0.238 | +0.069 (-0.299 .. +0.444) | 0.132 | NOT ROBUST · THIN (n < 100) | 37 / 0 |
| ADAUSDT | H1 | v2 | 138 | -0.177 | -0.331 (-0.674 .. +0.031) | -0.485 | -0.187 (-0.536 .. +0.197) | 0.132 | NOT ROBUST | 33 / 0 |
| DOGEUSDT | H1 | v2 | 108 | -0.403 | -0.556 (-0.797 .. -0.290) | -0.710 | -0.415 (-0.669 .. -0.156) | 0.132 | NOT ROBUST | 21 / 0 |
| LTCUSDT | H1 | v2 | 110 | -0.037 | -0.219 (-0.732 .. +0.395) | -0.402 | -0.048 (-0.572 .. +0.544) | 0.159 | NOT ROBUST | 37 / 0 |
| LINKUSDT | H1 | v2 | 87 | -0.071 | -0.199 (-0.669 .. +0.325) | -0.327 | -0.067 (-0.542 .. +0.444) | 0.122 | NOT ROBUST · THIN (n < 100) | 37 / 0 |
| DOTUSDT | H1 | v2 | 108 | -0.393 | -0.537 (-0.766 .. -0.282) | -0.680 | -0.391 (-0.639 .. -0.137) | 0.124 | NOT ROBUST | 25 / 0 |
| TRXUSDT | H1 | v2 | 74 | -0.155 | -0.516 (-0.827 .. -0.211) | -0.877 | -0.233 (-0.547 .. +0.074) | 0.352 | NOT ROBUST · THIN (n < 100) | 45 / 0 |
| BCHUSDT | H1 | v2 | 104 | -0.108 | -0.253 (-0.555 .. +0.062) | -0.399 | -0.017 (-0.325 .. +0.309) | 0.131 | NOT ROBUST | 31 / 0 |
| ETCUSDT | H1 | v2 | 119 | -0.132 | -0.282 (-0.526 .. +0.001) | -0.432 | -0.159 (-0.443 .. +0.141) | 0.127 | NOT ROBUST | 35 / 0 |
| XLMUSDT | H1 | v2 | 117 | -0.201 | -0.359 (-0.603 .. -0.092) | -0.518 | -0.163 (-0.416 .. +0.091) | 0.152 | NOT ROBUST | 38 / 0 |
| ATOMUSDT | H1 | v2 | 104 | -0.366 | -0.515 (-0.760 .. -0.277) | -0.664 | -0.427 (-0.665 .. -0.183) | 0.128 | NOT ROBUST | 43 / 0 |

Verdict counts: NOT ROBUST: 12. Combinations: 12, failed to run: 0.
These twelve assets are not twelve independent samples (crypto pairs move together) and they are survivors of 2020–2025; the pooled reading with the week-across-assets cluster is in `reports/p1c_summary.md`.
