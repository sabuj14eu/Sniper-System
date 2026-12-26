# P1c — fib on the replication assets, per asset x timeframe (reading a)

Generated 2026-12-26T18:52:54Z · study version `p1-v1` (code unchanged) · protocol `P1C_PROTOCOL.md` written 2026-12-26T18:46:58Z · market SPOT · venue Binance · source data.binance.vision 1m klines.
TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. PROVISIONAL. Every number below was read from `reports/p1c_fib.json`.

Assets run, in the declared order: BNBUSDT, XRPUSDT, ADAUSDT, DOGEUSDT, LTCUSDT, LINKUSDT, DOTUSDT, TRXUSDT, BCHUSDT, ETCUSDT, XLMUSDT, ATOMUSDT. Timeframes: H1, H4. Variant family `pivot_strength` = [5, 3, 8], chosen per asset on TRAIN only.
Costs: maker 10 bps, taker 10 bps, slippage 5 bps a round trip, spread 2 bps (an ASSUMPTION, declared in the protocol; not measured). Intervals: 95 % cluster bootstrap, cluster = UTC week of the setup.

| asset | tf | chosen | n | gross R | net R x1 (95 %) | net R x2 | real − random, net x1 (95 %) | median cost R | verdict | look-ahead check: plans compared / differ |
|---|---|---|---|---|---|---|---|---|---|---|
| BNBUSDT | H1 | 5 | 339 | +0.028 | -0.123 (-0.255 .. +0.010) | -0.274 | -0.010 (-0.137 .. +0.111) | 0.131 | NOT ROBUST | 372 / 0 |
| BNBUSDT | H4 | 5 | 95 | -0.005 | -0.083 (-0.341 .. +0.200) | -0.160 | -0.095 (-0.354 .. +0.181) | 0.060 | NOT ROBUST · THIN (n < 100) | 97 / 0 |
| XRPUSDT | H1 | 5 | 351 | +0.130 | +0.017 (-0.110 .. +0.165) | -0.097 | +0.044 (-0.086 .. +0.192) | 0.092 | NOT ROBUST | 412 / 0 |
| XRPUSDT | H4 | 8 | 60 | +0.206 | +0.162 (-0.122 .. +0.450) | +0.118 | +0.224 (-0.099 .. +0.538) | 0.041 | NOT ROBUST · THIN (n < 100) | 71 / 0 |
| ADAUSDT | H1 | 5 | 337 | -0.006 | -0.094 (-0.214 .. +0.030) | -0.181 | -0.042 (-0.167 .. +0.084) | 0.079 | NOT ROBUST | 390 / 0 |
| ADAUSDT | H4 | 8 | 49 | -0.042 | -0.079 (-0.373 .. +0.241) | -0.116 | -0.040 (-0.317 .. +0.243) | 0.034 | NOT ROBUST · THIN (n < 100) | 68 / 0 |
| DOGEUSDT | H1 | 5 | 330 | +0.164 | +0.067 (-0.089 .. +0.223) | -0.030 | +0.112 (-0.029 .. +0.270) | 0.077 | NOT ROBUST | 423 / 0 |
| DOGEUSDT | H4 | 3 | 148 | +0.003 | -0.055 (-0.235 .. +0.148) | -0.113 | -0.057 (-0.260 .. +0.156) | 0.044 | NOT ROBUST | 171 / 0 |
| LTCUSDT | H1 | 3 | 540 | -0.091 | -0.232 (-0.344 .. -0.114) | -0.374 | -0.072 (-0.187 .. +0.042) | 0.125 | NOT ROBUST | 599 / 0 |
| LTCUSDT | H4 | 8 | 56 | -0.050 | -0.087 (-0.308 .. +0.152) | -0.125 | -0.008 (-0.254 .. +0.256) | 0.037 | NOT ROBUST · THIN (n < 100) | 70 / 0 |
| LINKUSDT | H1 | 8 | 182 | +0.004 | -0.058 (-0.212 .. +0.100) | -0.121 | +0.011 (-0.147 .. +0.185) | 0.056 | NOT ROBUST | 237 / 0 |
| LINKUSDT | H4 | 8 | 51 | +0.010 | -0.020 (-0.261 .. +0.212) | -0.050 | -0.047 (-0.292 .. +0.201) | 0.027 | NOT ROBUST · THIN (n < 100) | 64 / 0 |
| DOTUSDT | H1 | 3 | 556 | +0.092 | -0.030 (-0.140 .. +0.091) | -0.152 | +0.061 (-0.059 .. +0.173) | 0.106 | NOT ROBUST | 583 / 0 |
| DOTUSDT | H4 | 5 | 87 | +0.041 | +0.003 (-0.245 .. +0.258) | -0.036 | -0.007 (-0.272 .. +0.255) | 0.034 | NOT ROBUST · THIN (n < 100) | 95 / 0 |
| TRXUSDT | H1 | 8 | 196 | +0.249 | +0.073 (-0.074 .. +0.219) | -0.104 | +0.127 (-0.031 .. +0.280) | 0.152 | NOT ROBUST | 249 / 0 |
| TRXUSDT | H4 | 8 | 43 | -0.070 | -0.149 (-0.501 .. +0.213) | -0.228 | -0.230 (-0.574 .. +0.125) | 0.067 | NOT ROBUST · THIN (n < 100) | 72 / 0 |
| BCHUSDT | H1 | 5 | 332 | -0.043 | -0.139 (-0.289 .. +0.021) | -0.234 | -0.006 (-0.156 .. +0.156) | 0.085 | NOT ROBUST | 384 / 0 |
| BCHUSDT | H4 | 8 | 45 | -0.013 | -0.050 (-0.302 .. +0.216) | -0.088 | -0.027 (-0.298 .. +0.249) | 0.034 | NOT ROBUST · THIN (n < 100) | 66 / 0 |
| ETCUSDT | H1 | 8 | 210 | +0.102 | +0.021 (-0.123 .. +0.160) | -0.059 | +0.051 (-0.093 .. +0.189) | 0.069 | NOT ROBUST | 283 / 0 |
| ETCUSDT | H4 | 8 | 52 | +0.083 | +0.047 (-0.217 .. +0.323) | +0.011 | +0.066 (-0.180 .. +0.321) | 0.036 | NOT ROBUST · THIN (n < 100) | 71 / 0 |
| XLMUSDT | H1 | 5 | 323 | -0.007 | -0.117 (-0.244 .. +0.014) | -0.227 | -0.026 (-0.150 .. +0.099) | 0.098 | NOT ROBUST | 393 / 0 |
| XLMUSDT | H4 | 3 | 142 | +0.121 | +0.062 (-0.168 .. +0.294) | +0.003 | +0.160 (-0.074 .. +0.408) | 0.051 | NOT ROBUST | 146 / 0 |
| ATOMUSDT | H1 | 5 | 305 | +0.096 | +0.007 (-0.147 .. +0.171) | -0.081 | +0.044 (-0.115 .. +0.215) | 0.083 | NOT ROBUST | 387 / 0 |
| ATOMUSDT | H4 | 8 | 54 | +0.121 | +0.088 (-0.231 .. +0.441) | +0.055 | +0.168 (-0.160 .. +0.513) | 0.031 | NOT ROBUST · THIN (n < 100) | 55 / 0 |

Verdict counts: NOT ROBUST: 24. Combinations: 24, failed to run: 0.
These twelve assets are not twelve independent samples (crypto pairs move together) and they are survivors of 2020–2025; the pooled reading with the week-across-assets cluster is in `reports/p1c_summary.md`.
