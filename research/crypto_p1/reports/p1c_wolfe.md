# P1c — wolfe on the replication assets, per asset x timeframe (reading a)

Generated 2026-12-26T18:53:13Z · study version `p1-wolfe-v1` (code unchanged) · protocol `P1C_PROTOCOL.md` written 2026-12-26T18:46:58Z · market SPOT · venue Binance · source data.binance.vision 1m klines.
TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. PROVISIONAL. Every number below was read from `reports/p1c_wolfe.json`.

Assets run, in the declared order: BNBUSDT, XRPUSDT, ADAUSDT, DOGEUSDT, LTCUSDT, LINKUSDT, DOTUSDT, TRXUSDT, BCHUSDT, ETCUSDT, XLMUSDT, ATOMUSDT. Timeframes: H1, H4. Variant family `strength` = [5, 8, 10], chosen per asset on TRAIN only.
Costs: maker 10 bps, taker 10 bps, slippage 5 bps a round trip, spread 2 bps (an ASSUMPTION, declared in the protocol; not measured). Intervals: 95 % cluster bootstrap, cluster = UTC week of the setup.

| asset | tf | chosen | n | gross R | net R x1 (95 %) | net R x2 | real − random, net x1 (95 %) | median cost R | verdict | look-ahead check: plans compared / differ |
|---|---|---|---|---|---|---|---|---|---|---|
| BNBUSDT | H1 | 8 | 33 | +0.166 | -0.031 (-0.665 .. +0.848) | -0.228 | +0.177 (-0.419 .. +1.045) | 0.171 | NOT ROBUST · THIN (n < 100) | 14 / 0 |
| BNBUSDT | H4 | 5 | 11 | +0.061 | -0.031 (-0.496 .. +0.431) | -0.122 | +0.191 (-0.205 .. +0.627) | 0.079 | CANNOT SEPARATE | 7 / 0 |
| XRPUSDT | H1 | 10 | 20 | -0.329 | -0.427 (-0.750 .. -0.075) | -0.525 | -0.364 (-0.742 .. +0.065) | 0.090 | NOT ROBUST · THIN (n < 100) | 3 / 0 |
| XRPUSDT | H4 | 5 | 9 | -0.702 | -0.795 (-1.111 .. -0.366) | -0.888 | -0.534 (-0.897 .. -0.084) | 0.065 | CANNOT SEPARATE | 1 / 0 |
| ADAUSDT | H1 | 5 | 48 | +0.156 | +0.010 (-0.306 .. +0.318) | -0.137 | +0.172 (-0.130 .. +0.478) | 0.100 | NOT ROBUST · THIN (n < 100) | 10 / 0 |
| ADAUSDT | H4 | 5 | 12 | +0.065 | -0.010 (-0.661 .. +0.676) | -0.085 | -0.012 (-0.565 .. +0.581) | 0.052 | CANNOT SEPARATE | 4 / 0 |
| DOGEUSDT | H1 | 8 | 35 | +0.204 | +0.098 (-0.270 .. +0.473) | -0.008 | +0.214 (-0.150 .. +0.574) | 0.081 | NOT ROBUST · THIN (n < 100) | 4 / 0 |
| DOGEUSDT | H4 | 5 | 16 | -0.203 | -0.268 (-0.751 .. +0.255) | -0.332 | -0.263 (-0.752 .. +0.277) | 0.047 | CANNOT SEPARATE | 4 / 0 |
| LTCUSDT | H1 | 10 | 27 | +0.562 | +0.410 (-0.323 .. +1.360) | +0.257 | +0.554 (-0.175 .. +1.571) | 0.110 | NOT ROBUST · THIN (n < 100) | 14 / 0 |
| LTCUSDT | H4 | 5 | 8 | +0.982 | +0.906 (-0.428 .. +3.137) | +0.829 | +1.058 (-0.189 .. +3.269) | 0.089 | CANNOT SEPARATE | 6 / 0 |
| LINKUSDT | H1 | 5 | 73 | -0.111 | -0.227 (-0.512 .. +0.124) | -0.344 | -0.078 (-0.391 .. +0.253) | 0.104 | NOT ROBUST · THIN (n < 100) | 18 / 0 |
| LINKUSDT | H4 | 5 | 17 | +0.149 | +0.098 (-0.503 .. +0.813) | +0.046 | +0.086 (-0.519 .. +0.700) | 0.043 | CANNOT SEPARATE | 3 / 0 |
| DOTUSDT | H1 | 8 | 52 | -0.027 | -0.142 (-0.441 .. +0.151) | -0.256 | -0.096 (-0.379 .. +0.176) | 0.089 | NOT ROBUST · THIN (n < 100) | 15 / 0 |
| DOTUSDT | H4 | 5 | 14 | -0.255 | -0.325 (-0.875 .. +0.417) | -0.395 | -0.119 (-0.658 .. +0.669) | 0.062 | CANNOT SEPARATE | 8 / 0 |
| TRXUSDT | H1 | 8 | 21 | -0.136 | -0.376 (-0.861 .. +0.192) | -0.616 | -0.139 (-0.568 .. +0.376) | 0.187 | NOT ROBUST · THIN (n < 100) | 14 / 0 |
| TRXUSDT | H4 | 5 | 8 | +0.375 | +0.183 (-0.871 .. +1.381) | -0.009 | +0.597 (-0.557 .. +1.878) | 0.150 | CANNOT SEPARATE | 5 / 0 |
| BCHUSDT | H1 | 5 | 57 | +0.069 | -0.077 (-0.382 .. +0.255) | -0.223 | +0.025 (-0.303 .. +0.354) | 0.134 | NOT ROBUST · THIN (n < 100) | 22 / 0 |
| BCHUSDT | H4 | 5 | 6 | -0.136 | -0.195 (-0.827 .. +0.478) | -0.254 | -0.120 (-0.882 .. +0.650) | 0.054 | CANNOT SEPARATE | 7 / 0 |
| ETCUSDT | H1 | 5 | 35 | +0.089 | -0.061 (-0.488 .. +0.485) | -0.211 | +0.077 (-0.371 .. +0.622) | 0.133 | NOT ROBUST · THIN (n < 100) | 15 / 0 |
| ETCUSDT | H4 | 5 | 11 | -0.258 | -0.324 (-0.909 .. +0.374) | -0.389 | -0.167 (-0.774 .. +0.483) | 0.061 | CANNOT SEPARATE | 6 / 0 |
| XLMUSDT | H1 | 5 | 62 | -0.146 | -0.305 (-0.624 .. +0.065) | -0.464 | -0.180 (-0.469 .. +0.157) | 0.121 | NOT ROBUST · THIN (n < 100) | 19 / 0 |
| XLMUSDT | H4 | 5 | 12 | +0.063 | -0.021 (-0.685 .. +0.815) | -0.105 | +0.176 (-0.420 .. +0.993) | 0.070 | CANNOT SEPARATE | 10 / 0 |
| ATOMUSDT | H1 | 5 | 65 | -0.089 | -0.233 (-0.536 .. +0.104) | -0.378 | -0.057 (-0.386 .. +0.288) | 0.125 | NOT ROBUST · THIN (n < 100) | 18 / 0 |
| ATOMUSDT | H4 | 5 | 11 | -0.210 | -0.278 (-0.813 .. +0.314) | -0.345 | -0.185 (-0.761 .. +0.478) | 0.068 | CANNOT SEPARATE | 4 / 0 |

Verdict counts: CANNOT SEPARATE: 12, NOT ROBUST: 12. Combinations: 24, failed to run: 0.
These twelve assets are not twelve independent samples (crypto pairs move together) and they are survivors of 2020–2025; the pooled reading with the week-across-assets cluster is in `reports/p1c_summary.md`.
