# P1c — zigzag on the replication assets, per asset x timeframe (reading a)

Generated 2026-12-26T18:52:43Z · study version `p1-v1` (code unchanged) · protocol `P1C_PROTOCOL.md` written 2026-12-26T18:46:58Z · market SPOT · venue Binance · source data.binance.vision 1m klines.
TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. PROVISIONAL. Every number below was read from `reports/p1c_zigzag.json`.

Assets run, in the declared order: BNBUSDT, XRPUSDT, ADAUSDT, DOGEUSDT, LTCUSDT, LINKUSDT, DOTUSDT, TRXUSDT, BCHUSDT, ETCUSDT, XLMUSDT, ATOMUSDT. Timeframes: H1, H4. Variant family `reversal_atr` = [2.0, 1.5, 2.5, 3.0], chosen per asset on TRAIN only.
Costs: maker 10 bps, taker 10 bps, slippage 5 bps a round trip, spread 2 bps (an ASSUMPTION, declared in the protocol; not measured). Intervals: 95 % cluster bootstrap, cluster = UTC week of the setup.

| asset | tf | chosen | n | gross R | net R x1 (95 %) | net R x2 | real − random, net x1 (95 %) | median cost R | verdict | look-ahead check: plans compared / differ |
|---|---|---|---|---|---|---|---|---|---|---|
| BNBUSDT | H1 | 3.0 | 178 | -0.077 | -0.179 (-0.315 .. -0.045) | -0.281 | -0.087 (-0.238 .. +0.062) | 0.089 | NOT ROBUST | 103 / 0 |
| BNBUSDT | H4 | 1.5 | 102 | -0.011 | -0.079 (-0.317 .. +0.167) | -0.147 | -0.015 (-0.273 .. +0.241) | 0.060 | NOT ROBUST | 50 / 0 |
| XRPUSDT | H1 | 2.0 | 341 | +0.095 | -0.002 (-0.120 .. +0.123) | -0.098 | +0.112 (-0.015 .. +0.229) | 0.085 | NOT ROBUST | 162 / 0 |
| XRPUSDT | H4 | 3.0 | 50 | -0.012 | -0.046 (-0.327 .. +0.224) | -0.079 | +0.031 (-0.261 .. +0.327) | 0.035 | NOT ROBUST · THIN (n < 100) | 30 / 0 |
| ADAUSDT | H1 | 1.5 | 413 | +0.009 | -0.073 (-0.187 .. +0.038) | -0.154 | +0.015 (-0.097 .. +0.124) | 0.071 | NOT ROBUST | 197 / 0 |
| ADAUSDT | H4 | 2.0 | 85 | -0.066 | -0.101 (-0.323 .. +0.123) | -0.135 | -0.066 (-0.287 .. +0.174) | 0.031 | NOT ROBUST · THIN (n < 100) | 33 / 0 |
| DOGEUSDT | H1 | 1.5 | 420 | +0.081 | +0.006 (-0.088 .. +0.097) | -0.070 | +0.090 (-0.005 .. +0.196) | 0.062 | NOT ROBUST | 206 / 0 |
| DOGEUSDT | H4 | 2.5 | 68 | +0.031 | -0.000 (-0.206 .. +0.213) | -0.032 | -0.028 (-0.251 .. +0.184) | 0.029 | NOT ROBUST · THIN (n < 100) | 30 / 0 |
| LTCUSDT | H1 | 2.0 | 332 | -0.080 | -0.174 (-0.290 .. -0.059) | -0.268 | -0.089 (-0.209 .. +0.041) | 0.087 | NOT ROBUST | 153 / 0 |
| LTCUSDT | H4 | 2.5 | 57 | -0.102 | -0.138 (-0.345 .. +0.070) | -0.174 | -0.110 (-0.324 .. +0.105) | 0.036 | NOT ROBUST · THIN (n < 100) | 30 / 0 |
| LINKUSDT | H1 | 1.5 | 428 | -0.050 | -0.124 (-0.238 .. -0.010) | -0.197 | -0.016 (-0.134 .. +0.094) | 0.065 | NOT ROBUST | 233 / 0 |
| LINKUSDT | H4 | 3.0 | 55 | -0.127 | -0.154 (-0.373 .. +0.073) | -0.181 | -0.208 (-0.446 .. +0.010) | 0.026 | NOT ROBUST · THIN (n < 100) | 29 / 0 |
| DOTUSDT | H1 | 3.0 | 172 | -0.058 | -0.122 (-0.265 .. +0.017) | -0.186 | -0.029 (-0.176 .. +0.112) | 0.058 | NOT ROBUST | 102 / 0 |
| DOTUSDT | H4 | 2.5 | 71 | -0.146 | -0.177 (-0.389 .. +0.029) | -0.208 | -0.166 (-0.376 .. +0.057) | 0.028 | NOT ROBUST · THIN (n < 100) | 32 / 0 |
| TRXUSDT | H1 | 3.0 | 190 | +0.012 | -0.133 (-0.277 .. +0.010) | -0.278 | +0.085 (-0.053 .. +0.232) | 0.137 | NOT ROBUST | 101 / 0 |
| TRXUSDT | H4 | 1.5 | 80 | -0.165 | -0.254 (-0.496 .. -0.018) | -0.343 | -0.257 (-0.495 .. -0.001) | 0.075 | NOT ROBUST · THIN (n < 100) | 64 / 0 |
| BCHUSDT | H1 | 2.0 | 332 | -0.058 | -0.139 (-0.253 .. -0.028) | -0.221 | -0.019 (-0.138 .. +0.098) | 0.075 | NOT ROBUST | 175 / 0 |
| BCHUSDT | H4 | 3.0 | 48 | -0.018 | -0.048 (-0.294 .. +0.222) | -0.077 | -0.091 (-0.324 .. +0.153) | 0.029 | NOT ROBUST · THIN (n < 100) | 19 / 0 |
| ETCUSDT | H1 | 2.0 | 335 | -0.007 | -0.086 (-0.204 .. +0.032) | -0.165 | +0.010 (-0.111 .. +0.123) | 0.073 | NOT ROBUST | 174 / 0 |
| ETCUSDT | H4 | 3.0 | 51 | -0.250 | -0.282 (-0.517 .. -0.053) | -0.313 | -0.331 (-0.557 .. -0.118) | 0.031 | NOT ROBUST · THIN (n < 100) | 24 / 0 |
| XLMUSDT | H1 | 2.5 | 231 | +0.009 | -0.071 (-0.193 .. +0.047) | -0.150 | +0.042 (-0.079 .. +0.159) | 0.074 | NOT ROBUST | 119 / 0 |
| XLMUSDT | H4 | 2.5 | 68 | +0.005 | -0.035 (-0.234 .. +0.185) | -0.076 | +0.040 (-0.154 .. +0.227) | 0.039 | NOT ROBUST · THIN (n < 100) | 32 / 0 |
| ATOMUSDT | H1 | 2.0 | 318 | -0.058 | -0.141 (-0.262 .. -0.017) | -0.225 | +0.001 (-0.112 .. +0.114) | 0.073 | NOT ROBUST | 167 / 0 |
| ATOMUSDT | H4 | 2.5 | 69 | -0.014 | -0.046 (-0.306 .. +0.200) | -0.078 | +0.033 (-0.247 .. +0.294) | 0.029 | NOT ROBUST · THIN (n < 100) | 37 / 0 |

Verdict counts: NOT ROBUST: 24. Combinations: 24, failed to run: 0.
These twelve assets are not twelve independent samples (crypto pairs move together) and they are survivors of 2020–2025; the pooled reading with the week-across-assets cluster is in `reports/p1c_summary.md`.
