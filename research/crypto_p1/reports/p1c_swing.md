# P1c — swing on the replication assets, per asset x timeframe (reading a)

Generated 2026-12-26T18:53:05Z · study version `p1-v1` (code unchanged) · protocol `P1C_PROTOCOL.md` written 2026-12-26T18:46:58Z · market SPOT · venue Binance · source data.binance.vision 1m klines.
TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. PROVISIONAL. Every number below was read from `reports/p1c_swing.json`.

Assets run, in the declared order: BNBUSDT, XRPUSDT, ADAUSDT, DOGEUSDT, LTCUSDT, LINKUSDT, DOTUSDT, TRXUSDT, BCHUSDT, ETCUSDT, XLMUSDT, ATOMUSDT. Timeframes: H1, H4. Variant family `pivot_strength` = [5], chosen per asset on TRAIN only.
Costs: maker 10 bps, taker 10 bps, slippage 5 bps a round trip, spread 2 bps (an ASSUMPTION, declared in the protocol; not measured). Intervals: 95 % cluster bootstrap, cluster = UTC week of the setup.

| asset | tf | chosen | n | gross R | net R x1 (95 %) | net R x2 | real − random, net x1 (95 %) | median cost R | verdict | look-ahead check: plans compared / differ |
|---|---|---|---|---|---|---|---|---|---|---|
| BNBUSDT | H1 | 5 | 885 | +0.009 | -0.226 (-0.305 .. -0.139) | -0.461 | -0.007 (-0.088 .. +0.074) | 0.192 | NOT ROBUST | 329 / 0 |
| BNBUSDT | H4 | 5 | 221 | +0.078 | -0.032 (-0.195 .. +0.135) | -0.141 | +0.047 (-0.109 .. +0.202) | 0.085 | NOT ROBUST | 92 / 0 |
| XRPUSDT | H1 | 5 | 929 | -0.005 | -0.176 (-0.248 .. -0.092) | -0.347 | -0.040 (-0.116 .. +0.043) | 0.140 | NOT ROBUST | 354 / 0 |
| XRPUSDT | H4 | 5 | 214 | -0.077 | -0.148 (-0.279 .. -0.006) | -0.219 | -0.105 (-0.245 .. +0.033) | 0.060 | NOT ROBUST | 81 / 0 |
| ADAUSDT | H1 | 5 | 897 | -0.028 | -0.169 (-0.246 .. -0.084) | -0.309 | -0.036 (-0.119 .. +0.049) | 0.114 | NOT ROBUST | 301 / 0 |
| ADAUSDT | H4 | 5 | 222 | -0.191 | -0.252 (-0.385 .. -0.118) | -0.313 | -0.197 (-0.341 .. -0.046) | 0.048 | NOT ROBUST | 69 / 0 |
| DOGEUSDT | H1 | 5 | 835 | -0.080 | -0.215 (-0.301 .. -0.122) | -0.350 | -0.096 (-0.186 .. +0.005) | 0.105 | NOT ROBUST | 328 / 0 |
| DOGEUSDT | H4 | 5 | 214 | -0.137 | -0.206 (-0.351 .. -0.056) | -0.275 | -0.188 (-0.329 .. -0.052) | 0.051 | NOT ROBUST | 75 / 0 |
| LTCUSDT | H1 | 5 | 906 | -0.018 | -0.187 (-0.265 .. -0.104) | -0.355 | -0.009 (-0.093 .. +0.077) | 0.139 | NOT ROBUST | 323 / 0 |
| LTCUSDT | H4 | 5 | 231 | -0.077 | -0.158 (-0.309 .. -0.002) | -0.240 | -0.104 (-0.257 .. +0.058) | 0.065 | NOT ROBUST | 72 / 0 |
| LINKUSDT | H1 | 5 | 864 | +0.019 | -0.104 (-0.184 .. -0.022) | -0.226 | +0.016 (-0.062 .. +0.100) | 0.106 | NOT ROBUST | 283 / 0 |
| LINKUSDT | H4 | 5 | 217 | -0.161 | -0.212 (-0.356 .. -0.069) | -0.262 | -0.218 (-0.366 .. -0.062) | 0.042 | NOT ROBUST | 70 / 0 |
| DOTUSDT | H1 | 5 | 848 | -0.009 | -0.149 (-0.241 .. -0.056) | -0.289 | -0.010 (-0.106 .. +0.084) | 0.114 | NOT ROBUST | 320 / 0 |
| DOTUSDT | H4 | 5 | 210 | -0.134 | -0.199 (-0.343 .. -0.055) | -0.264 | -0.154 (-0.300 .. -0.009) | 0.051 | NOT ROBUST | 79 / 0 |
| TRXUSDT | H1 | 5 | 747 | +0.027 | -0.308 (-0.401 .. -0.214) | -0.644 | -0.054 (-0.140 .. +0.042) | 0.273 | NOT ROBUST | 336 / 0 |
| TRXUSDT | H4 | 5 | 217 | +0.079 | -0.079 (-0.254 .. +0.106) | -0.237 | +0.013 (-0.175 .. +0.208) | 0.131 | NOT ROBUST | 90 / 0 |
| BCHUSDT | H1 | 5 | 927 | -0.013 | -0.155 (-0.233 .. -0.083) | -0.296 | -0.009 (-0.086 .. +0.070) | 0.116 | NOT ROBUST | 314 / 0 |
| BCHUSDT | H4 | 5 | 251 | -0.090 | -0.157 (-0.288 .. -0.027) | -0.224 | -0.098 (-0.238 .. +0.032) | 0.055 | NOT ROBUST | 71 / 0 |
| ETCUSDT | H1 | 5 | 858 | -0.019 | -0.174 (-0.257 .. -0.087) | -0.328 | -0.032 (-0.113 .. +0.049) | 0.128 | NOT ROBUST | 335 / 0 |
| ETCUSDT | H4 | 5 | 217 | +0.007 | -0.060 (-0.222 .. +0.112) | -0.128 | +0.005 (-0.161 .. +0.172) | 0.059 | NOT ROBUST | 75 / 0 |
| XLMUSDT | H1 | 5 | 774 | -0.034 | -0.188 (-0.284 .. -0.096) | -0.341 | -0.040 (-0.131 .. +0.053) | 0.125 | NOT ROBUST | 313 / 0 |
| XLMUSDT | H4 | 5 | 189 | -0.105 | -0.181 (-0.336 .. -0.030) | -0.257 | -0.116 (-0.271 .. +0.045) | 0.064 | NOT ROBUST | 79 / 0 |
| ATOMUSDT | H1 | 5 | 871 | -0.011 | -0.154 (-0.238 .. -0.063) | -0.296 | -0.016 (-0.105 .. +0.073) | 0.118 | NOT ROBUST | 296 / 0 |
| ATOMUSDT | H4 | 5 | 207 | -0.071 | -0.134 (-0.302 .. +0.043) | -0.197 | -0.047 (-0.205 .. +0.123) | 0.053 | NOT ROBUST | 84 / 0 |

Verdict counts: NOT ROBUST: 24. Combinations: 24, failed to run: 0.
These twelve assets are not twelve independent samples (crypto pairs move together) and they are survivors of 2020–2025; the pooled reading with the week-across-assets cluster is in `reports/p1c_summary.md`.
