# P1d — the scanner's own frozen engine on BTC / ETH / SOL, 2020-09 .. 2025-08 (sample: every second 5-day block)

Protocol: `P1D_PROTOCOL.md` (written 2026-12-26 20:34 UTC, sha256 6957fe9866d36fc7…). First real piece started 2026-12-26T20:34:15.617591+00:00. Report written 2026-12-26 21:43 UTC.
BACKTEST of the platform's own engine, closed candles only, spread ASSUMED 5 bps, no order book. A hypothesis generator, never a gate authority. **FINAL HOLDOUT 2025-09 .. 2026-11 NOT READ.** Nothing was tuned; nothing is approved by this.

## The answer

- **A1** `BTC+ETH | PULLBACK_LIMIT | SELL`: n 272, gross -0.062 R, cost 0.253 R, **net -0.315 R** [-0.528 .. -0.109] → **NEGATIVE** (TRAIN 189 / -0.284, VALIDATE 83 / -0.388; with the 7 AMBIGUOUS plans as full stops: net -0.339 R [-0.552 .. -0.140], NEGATIVE)
- **A2** `BTC+ETH+SOL | PULLBACK_LIMIT | BUY | TRENDING_UP`: n 256, gross +0.231 R, cost 0.259 R, **net -0.028 R** [-0.232 .. +0.166] → **CANNOT SEPARATE** (TRAIN 163 / +0.002, VALIDATE 93 / -0.082; with the 9 AMBIGUOUS plans as full stops: net -0.070 R [-0.273 .. +0.117], CANNOT SEPARATE)
- **A3** `BTC+ETH+SOL | all`: n 1698, gross +0.053 R, cost 0.240 R, **net -0.187 R** [-0.265 .. -0.113] → **NEGATIVE** (TRAIN 1036 / -0.170, VALIDATE 662 / -0.213; with the 25 AMBIGUOUS plans as full stops: net -0.202 R [-0.278 .. -0.130], NEGATIVE)

Beside A1, as the protocol said (its two regime halves), and beside A3 (the four liquidity groups):

- `BTC+ETH · PULLBACK_LIMIT · SELL · TRENDING_DOWN`: n 191, gross +0.018 R, net -0.227 R [-0.475 .. +0.010] → CANNOT SEPARATE
- `BTC+ETH · PULLBACK_LIMIT · SELL · RANGE`: n 81, gross -0.252 R, net -0.524 R [-0.777 .. -0.257] → NEGATIVE · THIN
- `under 50M · all`: n 18, gross +0.370 R, net +0.118 R → LUCK — not read
- `50M-100M · all`: n 83, gross -0.022 R, net -0.257 R [-0.517 .. +0.028] → CANNOT SEPARATE · THIN
- `100M-500M · all`: n 437, gross +0.131 R, net -0.094 R [-0.235 .. +0.041] → CANNOT SEPARATE
- `500M and more · all`: n 1160, gross +0.024 R, net -0.222 R [-0.309 .. -0.130] → NEGATIVE

Of the 149 declared cells: POSITIVE **0**, NEGATIVE **40**, CANNOT SEPARATE **52**, under 20 plans and not read **57** (of which 24 have no plan at all, most of them cells against the engine's own market regime, where it writes no plan).

## What ran

- Pieces run: 181 (even-numbered of 362; the odd ones NOT RUN). Calls of the engine's replay: 207, COMPLETE 163. Process seconds 12072.
- The watched plans gave the function's own summary in every complete call: **True**. The function's holdout flag spent in any call: **False**. Walked window = 80 % of the range in every call: **True**. Market context and metrics were those of the plan's own step: **True**.
- Engine files unchanged between the first and the last piece: **False** (changed on disk meanwhile, not in the loaded engine: cryptohunter/models.py).
- 4h candles the function had as-of at an owned plan: [66, 95] (live reads 90).
- BTCUSDT: 163 pieces COMPLETE = 815 owned days; NOT RUNNABLE by the engine's own coverage rule: 18 pieces (owned days starting 2020-12-01, 2020-12-11, 2020-12-21, 2020-12-31, 2021-01-10, 2021-01-20, 2021-02-09, 2021-02-19, 2021-03-01, 2021-03-11, 2021-04-20, 2021-04-30, 2021-08-08, 2021-08-18, 2021-09-27, 2021-10-07, 2023-03-21, 2023-03-31).
- ETHUSDT: 163 pieces COMPLETE = 815 owned days; NOT RUNNABLE by the engine's own coverage rule: 18 pieces (owned days starting 2020-12-01, 2020-12-11, 2020-12-21, 2020-12-31, 2021-01-10, 2021-01-20, 2021-02-09, 2021-02-19, 2021-03-01, 2021-03-11, 2021-04-20, 2021-04-30, 2021-08-08, 2021-08-18, 2021-09-27, 2021-10-07, 2023-03-21, 2023-03-31).
- SOLUSDT: 155 pieces COMPLETE = 775 owned days; NOT RUNNABLE by the engine's own coverage rule: 26 pieces (owned days starting 2020-09-12, 2020-09-22, 2020-10-02, 2020-10-12, 2020-10-22, 2020-11-01, 2020-11-11, 2020-11-21, 2020-12-01, 2020-12-11, 2020-12-21, 2020-12-31, 2021-01-10, 2021-01-20, 2021-02-09, 2021-02-19, 2021-03-01, 2021-03-11, 2021-04-20, 2021-04-30, 2021-08-08, 2021-08-18, 2021-09-27, 2021-10-07, 2023-03-21, 2023-03-31).
- Candles the engine refused at ingest (summed over pieces, a candle can be counted in several): {'SOLUSDT:5m': 355, 'BTCUSDT:15m': 26, 'BTCUSDT:5m': 84, 'ETHUSDT:15m': 26, 'ETHUSDT:5m': 84, 'SOLUSDT:15m': 26}.
- Owned plans: 2810 — AMBIGUOUS 25, INVALIDATED 235, RESOLVED 1698, UNFILLED 852. Plans of lead-in / run-out not counted: 1099. Resolved plans whose 24h window held a missing minute or began before the data (no liquidity group): 0.
- Cells declared and computed: 149. A single cell is a note; n under 20 is LUCK and is not read; under 100 is THIN.

## T6 — everything pooled, and per pair

| cell | n | gross R | cost R | net R | 95 % interval of net | median net | wins | total net R | max drawdown | TRAIN n / net | VALIDATE n / net | label |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC+ETH+SOL · all | 1698 | +0.053 | 0.240 | **-0.187** | -0.265 .. -0.113 | -1.146 | 37 % | -317.7 | -318.4 | 1036 / -0.170 | 662 / -0.213 | NEGATIVE |
| BTC+ETH · all | 934 | +0.004 | 0.257 | **-0.253** | -0.353 .. -0.157 | -1.172 | 36 % | -236.6 | -237.2 | 634 / -0.200 | 300 / -0.365 | NEGATIVE |
| BTCUSDT · all | 347 | +0.021 | 0.268 | **-0.247** | -0.381 .. -0.108 | -1.154 | 38 % | -85.7 | -85.7 | 243 / -0.205 | 104 / -0.346 | NEGATIVE |
| ETHUSDT · all | 587 | -0.007 | 0.251 | **-0.257** | -0.376 .. -0.138 | -1.173 | 35 % | -151.0 | -151.5 | 391 / -0.198 | 196 / -0.376 | NEGATIVE |
| SOLUSDT · all | 764 | +0.114 | 0.220 | **-0.106** | -0.204 .. -0.006 | -1.131 | 37 % | -81.1 | -104.4 | 402 / -0.123 | 362 / -0.087 | NEGATIVE |

## T1 — pair × family × side

| cell | n | gross R | cost R | net R | 95 % interval of net | median net | wins | total net R | max drawdown | TRAIN n / net | VALIDATE n / net | label |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTCUSDT · PULLBACK_LIMIT · BUY | 61 | -0.199 | 0.285 | **-0.484** | -0.758 .. -0.187 | -1.241 | 30 % | -29.5 | -29.7 | 42 / -0.353 | 19 / -0.772 | NEGATIVE · THIN |
| ETHUSDT · PULLBACK_LIMIT · BUY | 138 | +0.001 | 0.273 | **-0.272** | -0.530 .. -0.031 | -1.233 | 30 % | -37.5 | -37.9 | 95 / -0.218 | 43 / -0.392 | NEGATIVE |
| SOLUSDT · PULLBACK_LIMIT · BUY | 258 | +0.223 | 0.234 | **-0.012** | -0.205 .. +0.173 | -1.162 | 37 % | -3.0 | -21.9 | 131 / -0.054 | 127 / +0.032 | CANNOT SEPARATE |
| BTC+ETH+SOL · PULLBACK_LIMIT · BUY | 457 | +0.100 | 0.253 | **-0.153** | -0.302 .. -0.004 | -1.190 | 34 % | -70.0 | -70.8 | 268 / -0.159 | 189 / -0.145 | NEGATIVE |
| BTC+ETH · PULLBACK_LIMIT · BUY | 199 | -0.060 | 0.277 | **-0.337** | -0.521 .. -0.147 | -1.236 | 30 % | -67.0 | -67.0 | 137 / -0.259 | 62 / -0.508 | NEGATIVE |
| BTCUSDT · PULLBACK_LIMIT · SELL | 104 | +0.220 | 0.269 | **-0.049** | -0.392 .. +0.265 | -1.139 | 41 % | -5.1 | -11.3 | 72 / +0.014 | 32 / -0.190 | CANNOT SEPARATE |
| ETHUSDT · PULLBACK_LIMIT · SELL | 168 | -0.237 | 0.243 | **-0.480** | -0.678 .. -0.279 | -1.212 | 26 % | -80.7 | -80.7 | 117 / -0.467 | 51 / -0.512 | NEGATIVE |
| SOLUSDT · PULLBACK_LIMIT · SELL | 233 | +0.095 | 0.214 | **-0.119** | -0.317 .. +0.064 | -1.128 | 36 % | -27.8 | -55.2 | 135 / -0.091 | 98 / -0.158 | CANNOT SEPARATE |
| BTC+ETH+SOL · PULLBACK_LIMIT · SELL | 505 | +0.010 | 0.235 | **-0.225** | -0.386 .. -0.075 | -1.173 | 34 % | -113.6 | -118.9 | 324 / -0.203 | 181 / -0.263 | NEGATIVE |
| BTC+ETH · PULLBACK_LIMIT · SELL | 272 | -0.062 | 0.253 | **-0.315** | -0.528 .. -0.109 | -1.203 | 32 % | -85.8 | -85.8 | 189 / -0.284 | 83 / -0.388 | NEGATIVE |
| BTCUSDT · BREAKOUT_STOP · BUY | 78 | +0.194 | 0.274 | **-0.079** | -0.362 .. +0.179 | -0.475 | 46 % | -6.2 | -10.7 | 54 / -0.046 | 24 / -0.153 | CANNOT SEPARATE · THIN |
| ETHUSDT · BREAKOUT_STOP · BUY | 134 | +0.256 | 0.249 | **+0.006** | -0.214 .. +0.222 | -0.275 | 49 % | +0.9 | -17.5 | 88 / +0.044 | 46 / -0.064 | CANNOT SEPARATE |
| SOLUSDT · BREAKOUT_STOP · BUY | 141 | +0.098 | 0.214 | **-0.116** | -0.319 .. +0.098 | -0.714 | 42 % | -16.3 | -23.9 | 60 / -0.123 | 81 / -0.111 | CANNOT SEPARATE |
| BTC+ETH+SOL · BREAKOUT_STOP · BUY | 353 | +0.179 | 0.240 | **-0.061** | -0.193 .. +0.072 | -0.445 | 45 % | -21.6 | -37.8 | 202 / -0.030 | 151 / -0.103 | CANNOT SEPARATE |
| BTC+ETH · BREAKOUT_STOP · BUY | 212 | +0.233 | 0.258 | **-0.025** | -0.193 .. +0.134 | -0.373 | 48 % | -5.3 | -22.3 | 142 / +0.009 | 70 / -0.095 | CANNOT SEPARATE |
| BTCUSDT · BREAKOUT_STOP · SELL | 102 | -0.162 | 0.253 | **-0.415** | -0.629 .. -0.180 | -1.154 | 33 % | -42.3 | -44.5 | 73 / -0.421 | 29 / -0.398 | NEGATIVE |
| ETHUSDT · BREAKOUT_STOP · SELL | 131 | -0.014 | 0.231 | **-0.245** | -0.488 .. -0.011 | -1.088 | 39 % | -32.1 | -42.1 | 78 / -0.061 | 53 / -0.516 | NEGATIVE |
| SOLUSDT · BREAKOUT_STOP · SELL | 110 | +0.004 | 0.202 | **-0.198** | -0.417 .. +0.049 | -1.091 | 39 % | -21.8 | -30.7 | 58 / -0.273 | 52 / -0.114 | CANNOT SEPARATE |
| BTC+ETH+SOL · BREAKOUT_STOP · SELL | 343 | -0.052 | 0.228 | **-0.280** | -0.436 .. -0.129 | -1.100 | 37 % | -96.2 | -101.0 | 209 / -0.246 | 134 / -0.335 | NEGATIVE |
| BTC+ETH · BREAKOUT_STOP · SELL | 233 | -0.078 | 0.241 | **-0.319** | -0.501 .. -0.133 | -1.102 | 36 % | -74.4 | -76.6 | 151 / -0.235 | 82 / -0.474 | NEGATIVE |
| BTCUSDT · RANGE_EDGE_LIMIT · BUY | 2 | -1.000 | 0.296 | **-1.296** | — | -1.296 | 0 % | -2.6 | -2.6 | 2 / -1.296 | 0 / — | LUCK — not read |
| ETHUSDT · RANGE_EDGE_LIMIT · BUY | 7 | +1.000 | 0.291 | **+0.709** | — | +2.151 | 57 % | +5.0 | -2.5 | 5 / +0.800 | 2 / +0.482 | LUCK — not read |
| SOLUSDT · RANGE_EDGE_LIMIT · BUY | 13 | +0.165 | 0.260 | **-0.095** | — | -1.272 | 38 % | -1.2 | -7.0 | 10 / +0.273 | 3 / -1.321 | LUCK — not read |
| BTC+ETH+SOL · RANGE_EDGE_LIMIT · BUY | 22 | +0.325 | 0.273 | **+0.052** | -0.643 .. +0.713 | -1.268 | 41 % | +1.1 | -5.3 | 17 / +0.243 | 5 / -0.600 | CANNOT SEPARATE · THIN |
| BTC+ETH · RANGE_EDGE_LIMIT · BUY | 9 | +0.556 | 0.292 | **+0.263** | — | -1.235 | 44 % | +2.4 | -5.1 | 7 / +0.201 | 2 / +0.482 | LUCK — not read |
| BTCUSDT · RANGE_EDGE_LIMIT · SELL | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| ETHUSDT · RANGE_EDGE_LIMIT · SELL | 9 | -0.403 | 0.318 | **-0.721** | — | -1.316 | 22 % | -6.5 | -7.9 | 8 / -0.644 | 1 / -1.336 | LUCK — not read |
| SOLUSDT · RANGE_EDGE_LIMIT · SELL | 9 | -1.000 | 0.224 | **-1.224** | — | -1.206 | 0 % | -11.0 | -11.0 | 8 / -1.208 | 1 / -1.345 | LUCK — not read |
| BTC+ETH+SOL · RANGE_EDGE_LIMIT · SELL | 18 | -0.702 | 0.271 | **-0.972** | — | -1.259 | 11 % | -17.5 | -17.5 | 16 / -0.926 | 2 / -1.340 | LUCK — not read |
| BTC+ETH · RANGE_EDGE_LIMIT · SELL | 9 | -0.403 | 0.318 | **-0.721** | — | -1.316 | 22 % | -6.5 | -7.9 | 8 / -0.644 | 1 / -1.336 | LUCK — not read |

## T2 — the engine's own market regime at the plan

| cell | n | gross R | cost R | net R | 95 % interval of net | median net | wins | total net R | max drawdown | TRAIN n / net | VALIDATE n / net | label |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC+ETH+SOL · PULLBACK_LIMIT · BUY · TRENDING_UP | 256 | +0.231 | 0.259 | **-0.028** | -0.232 .. +0.166 | -1.192 | 38 % | -7.3 | -22.0 | 163 / +0.002 | 93 / -0.082 | CANNOT SEPARATE |
| BTC+ETH+SOL · PULLBACK_LIMIT · BUY · RANGE | 201 | -0.067 | 0.244 | **-0.312** | -0.514 .. -0.090 | -1.186 | 29 % | -62.7 | -66.1 | 105 / -0.408 | 96 / -0.207 | NEGATIVE |
| BTC+ETH+SOL · PULLBACK_LIMIT · BUY · TRENDING_DOWN | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| BTC+ETH+SOL · PULLBACK_LIMIT · SELL · TRENDING_UP | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| BTC+ETH+SOL · PULLBACK_LIMIT · SELL · RANGE | 182 | +0.052 | 0.251 | **-0.199** | -0.418 .. +0.020 | -1.182 | 36 % | -36.2 | -44.2 | 103 / -0.287 | 79 / -0.084 | CANNOT SEPARATE |
| BTC+ETH+SOL · PULLBACK_LIMIT · SELL · TRENDING_DOWN | 323 | -0.013 | 0.226 | **-0.240** | -0.447 .. -0.049 | -1.164 | 32 % | -77.4 | -82.6 | 221 / -0.165 | 102 / -0.402 | NEGATIVE |
| BTC+ETH+SOL · BREAKOUT_STOP · BUY · TRENDING_UP | 146 | +0.186 | 0.246 | **-0.060** | -0.302 .. +0.181 | -0.671 | 42 % | -8.8 | -19.4 | 85 / -0.126 | 61 / +0.032 | CANNOT SEPARATE |
| BTC+ETH+SOL · BREAKOUT_STOP · BUY · RANGE | 207 | +0.174 | 0.236 | **-0.062** | -0.232 .. +0.111 | -0.326 | 48 % | -12.9 | -26.1 | 117 / +0.040 | 90 / -0.195 | CANNOT SEPARATE |
| BTC+ETH+SOL · BREAKOUT_STOP · BUY · TRENDING_DOWN | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| BTC+ETH+SOL · BREAKOUT_STOP · SELL · TRENDING_UP | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| BTC+ETH+SOL · BREAKOUT_STOP · SELL · RANGE | 186 | -0.085 | 0.238 | **-0.323** | -0.529 .. -0.127 | -1.119 | 37 % | -60.2 | -65.3 | 109 / -0.319 | 77 / -0.330 | NEGATIVE |
| BTC+ETH+SOL · BREAKOUT_STOP · SELL · TRENDING_DOWN | 157 | -0.013 | 0.217 | **-0.230** | -0.456 .. -0.013 | -1.089 | 38 % | -36.0 | -41.2 | 100 / -0.166 | 57 / -0.341 | NEGATIVE |
| BTC+ETH+SOL · RANGE_EDGE_LIMIT · BUY · TRENDING_UP | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| BTC+ETH+SOL · RANGE_EDGE_LIMIT · BUY · RANGE | 22 | +0.325 | 0.273 | **+0.052** | -0.616 .. +0.699 | -1.268 | 41 % | +1.1 | -5.3 | 17 / +0.243 | 5 / -0.600 | CANNOT SEPARATE · THIN |
| BTC+ETH+SOL · RANGE_EDGE_LIMIT · BUY · TRENDING_DOWN | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| BTC+ETH+SOL · RANGE_EDGE_LIMIT · SELL · TRENDING_UP | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| BTC+ETH+SOL · RANGE_EDGE_LIMIT · SELL · RANGE | 18 | -0.702 | 0.271 | **-0.972** | — | -1.259 | 11 % | -17.5 | -17.5 | 16 / -0.926 | 2 / -1.340 | LUCK — not read |
| BTC+ETH+SOL · RANGE_EDGE_LIMIT · SELL · TRENDING_DOWN | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| BTC+ETH · PULLBACK_LIMIT · BUY · TRENDING_UP | 125 | +0.151 | 0.281 | **-0.129** | -0.375 .. +0.117 | -1.235 | 37 % | -16.2 | -20.3 | 85 / -0.114 | 40 / -0.162 | CANNOT SEPARATE |
| BTCUSDT · PULLBACK_LIMIT · BUY · TRENDING_UP | 37 | -0.069 | 0.296 | **-0.365** | -0.776 .. +0.071 | -1.250 | 35 % | -13.5 | -16.3 | 27 / -0.310 | 10 / -0.515 | CANNOT SEPARATE · THIN |
| ETHUSDT · PULLBACK_LIMIT · BUY · TRENDING_UP | 88 | +0.244 | 0.274 | **-0.030** | -0.337 .. +0.247 | -1.230 | 38 % | -2.7 | -9.3 | 58 / -0.023 | 30 / -0.044 | CANNOT SEPARATE · THIN |
| SOLUSDT · PULLBACK_LIMIT · BUY · TRENDING_UP | 131 | +0.306 | 0.238 | **+0.068** | -0.223 .. +0.343 | -1.165 | 39 % | +8.9 | -11.8 | 78 / +0.129 | 53 / -0.021 | CANNOT SEPARATE |
| BTC+ETH · PULLBACK_LIMIT · BUY · RANGE | 74 | -0.417 | 0.269 | **-0.687** | -0.953 .. -0.378 | -1.241 | 19 % | -50.8 | -51.7 | 52 / -0.496 | 22 / -1.138 | NEGATIVE · THIN |
| BTCUSDT · PULLBACK_LIMIT · BUY · RANGE | 24 | -0.398 | 0.268 | **-0.666** | -1.047 .. -0.157 | -1.240 | 21 % | -16.0 | -16.9 | 15 / -0.432 | 9 / -1.057 | NEGATIVE · THIN |
| ETHUSDT · PULLBACK_LIMIT · BUY · RANGE | 50 | -0.427 | 0.270 | **-0.697** | -1.053 .. -0.306 | -1.259 | 18 % | -34.8 | -34.8 | 37 / -0.522 | 13 / -1.194 | NEGATIVE · THIN |
| SOLUSDT · PULLBACK_LIMIT · BUY · RANGE | 127 | +0.136 | 0.230 | **-0.093** | -0.355 .. +0.174 | -1.157 | 35 % | -11.9 | -28.3 | 53 / -0.322 | 74 / +0.070 | CANNOT SEPARATE |
| BTC+ETH · PULLBACK_LIMIT · BUY · TRENDING_DOWN | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| BTCUSDT · PULLBACK_LIMIT · BUY · TRENDING_DOWN | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| ETHUSDT · PULLBACK_LIMIT · BUY · TRENDING_DOWN | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| SOLUSDT · PULLBACK_LIMIT · BUY · TRENDING_DOWN | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| BTC+ETH · PULLBACK_LIMIT · SELL · TRENDING_UP | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| BTCUSDT · PULLBACK_LIMIT · SELL · TRENDING_UP | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| ETHUSDT · PULLBACK_LIMIT · SELL · TRENDING_UP | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| SOLUSDT · PULLBACK_LIMIT · SELL · TRENDING_UP | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| BTC+ETH · PULLBACK_LIMIT · SELL · RANGE | 81 | -0.252 | 0.271 | **-0.524** | -0.777 .. -0.257 | -1.245 | 28 % | -42.4 | -42.4 | 54 / -0.577 | 27 / -0.416 | NEGATIVE · THIN |
| BTCUSDT · PULLBACK_LIMIT · SELL · RANGE | 30 | +0.037 | 0.287 | **-0.250** | -0.788 .. +0.256 | -1.154 | 40 % | -7.5 | -10.2 | 18 / -0.169 | 12 / -0.372 | CANNOT SEPARATE · THIN |
| ETHUSDT · PULLBACK_LIMIT · SELL · RANGE | 51 | -0.422 | 0.262 | **-0.685** | -0.954 .. -0.366 | -1.250 | 22 % | -34.9 | -34.9 | 36 / -0.782 | 15 / -0.452 | NEGATIVE · THIN |
| SOLUSDT · PULLBACK_LIMIT · SELL · RANGE | 101 | +0.296 | 0.234 | **+0.062** | -0.237 .. +0.354 | -1.123 | 43 % | +6.3 | -14.9 | 49 / +0.034 | 52 / +0.088 | CANNOT SEPARATE |
| BTC+ETH · PULLBACK_LIMIT · SELL · TRENDING_DOWN | 191 | +0.018 | 0.245 | **-0.227** | -0.475 .. +0.010 | -1.185 | 34 % | -43.4 | -43.4 | 135 / -0.166 | 56 / -0.374 | CANNOT SEPARATE |
| BTCUSDT · PULLBACK_LIMIT · SELL · TRENDING_DOWN | 74 | +0.294 | 0.262 | **+0.032** | -0.417 .. +0.448 | -1.139 | 42 % | +2.4 | -10.2 | 54 / +0.074 | 20 / -0.081 | CANNOT SEPARATE · THIN |
| ETHUSDT · PULLBACK_LIMIT · SELL · TRENDING_DOWN | 117 | -0.156 | 0.235 | **-0.391** | -0.644 .. -0.136 | -1.189 | 28 % | -45.8 | -45.8 | 81 / -0.326 | 36 / -0.537 | NEGATIVE |
| SOLUSDT · PULLBACK_LIMIT · SELL · TRENDING_DOWN | 132 | -0.059 | 0.199 | **-0.258** | -0.496 .. -0.010 | -1.129 | 30 % | -34.0 | -51.9 | 86 / -0.162 | 46 / -0.436 | NEGATIVE |

## T3 — calendar year

| cell | n | gross R | cost R | net R | 95 % interval of net | median net | wins | total net R | max drawdown | TRAIN n / net | VALIDATE n / net | label |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC+ETH+SOL · PULLBACK_LIMIT · BUY · 2020 | 21 | -0.259 | 0.278 | **-0.537** | -0.853 .. -0.414 | -1.276 | 24 % | -11.3 | -11.3 | 21 / -0.537 | 0 / — | NEGATIVE · THIN |
| BTC+ETH+SOL · PULLBACK_LIMIT · BUY · 2021 | 112 | +0.063 | 0.234 | **-0.171** | -0.509 .. +0.106 | -1.175 | 32 % | -19.2 | -24.0 | 112 / -0.171 | 0 / — | CANNOT SEPARATE |
| BTC+ETH+SOL · PULLBACK_LIMIT · BUY · 2022 | 83 | +0.089 | 0.256 | **-0.167** | -0.485 .. +0.178 | -1.201 | 30 % | -13.8 | -20.1 | 83 / -0.167 | 0 / — | CANNOT SEPARATE · THIN |
| BTC+ETH+SOL · PULLBACK_LIMIT · BUY · 2023 | 89 | +0.253 | 0.245 | **+0.008** | -0.379 .. +0.365 | -1.143 | 38 % | +0.7 | -12.7 | 52 / +0.035 | 37 / -0.030 | CANNOT SEPARATE · THIN |
| BTC+ETH+SOL · PULLBACK_LIMIT · BUY · 2024 | 99 | +0.095 | 0.263 | **-0.168** | -0.461 .. +0.154 | -1.199 | 36 % | -16.6 | -20.9 | 0 / — | 99 / -0.168 | CANNOT SEPARATE · THIN |
| BTC+ETH+SOL · PULLBACK_LIMIT · BUY · 2025 | 53 | +0.086 | 0.269 | **-0.184** | -0.675 .. +0.241 | -1.224 | 36 % | -9.7 | -15.1 | 0 / — | 53 / -0.184 | CANNOT SEPARATE · THIN |
| BTC+ETH+SOL · PULLBACK_LIMIT · SELL · 2020 | 3 | -1.000 | 0.326 | **-1.326** | — | -1.328 | 0 % | -4.0 | -4.0 | 3 / -1.326 | 0 / — | LUCK — not read |
| BTC+ETH+SOL · PULLBACK_LIMIT · SELL · 2021 | 125 | +0.091 | 0.211 | **-0.120** | -0.448 .. +0.213 | -1.119 | 36 % | -15.0 | -26.3 | 125 / -0.120 | 0 / — | CANNOT SEPARATE |
| BTC+ETH+SOL · PULLBACK_LIMIT · SELL · 2022 | 164 | +0.044 | 0.227 | **-0.183** | -0.443 .. +0.088 | -1.159 | 35 % | -30.0 | -36.5 | 164 / -0.183 | 0 / — | CANNOT SEPARATE |
| BTC+ETH+SOL · PULLBACK_LIMIT · SELL · 2023 | 36 | -0.245 | 0.268 | **-0.513** | -0.815 .. -0.219 | -1.199 | 31 % | -18.5 | -19.5 | 32 / -0.529 | 4 / -0.384 | NEGATIVE · THIN |
| BTC+ETH+SOL · PULLBACK_LIMIT · SELL · 2024 | 100 | +0.154 | 0.253 | **-0.100** | -0.430 .. +0.192 | -1.159 | 37 % | -10.0 | -17.8 | 0 / — | 100 / -0.100 | CANNOT SEPARATE |
| BTC+ETH+SOL · PULLBACK_LIMIT · SELL · 2025 | 77 | -0.221 | 0.249 | **-0.470** | -0.870 .. -0.065 | -1.218 | 25 % | -36.2 | -46.0 | 0 / — | 77 / -0.470 | NEGATIVE · THIN |
| BTC+ETH+SOL · BREAKOUT_STOP · BUY · 2020 | 18 | +0.324 | 0.260 | **+0.064** | — | -0.029 | 61 % | +1.1 | -4.7 | 18 / +0.064 | 0 / — | LUCK — not read |
| BTC+ETH+SOL · BREAKOUT_STOP · BUY · 2021 | 61 | +0.206 | 0.205 | **+0.002** | -0.354 .. +0.319 | -0.438 | 44 % | +0.1 | -10.4 | 61 / +0.002 | 0 / — | CANNOT SEPARATE · THIN |
| BTC+ETH+SOL · BREAKOUT_STOP · BUY · 2022 | 84 | +0.185 | 0.229 | **-0.044** | -0.319 .. +0.262 | -0.447 | 45 % | -3.7 | -19.5 | 84 / -0.044 | 0 / — | CANNOT SEPARATE · THIN |
| BTC+ETH+SOL · BREAKOUT_STOP · BUY · 2023 | 63 | +0.251 | 0.231 | **+0.020** | -0.311 .. +0.360 | -0.282 | 44 % | +1.3 | -12.2 | 39 / -0.092 | 24 / +0.202 | CANNOT SEPARATE · THIN |
| BTC+ETH+SOL · BREAKOUT_STOP · BUY · 2024 | 72 | +0.097 | 0.260 | **-0.163** | -0.439 .. +0.156 | -0.781 | 44 % | -11.7 | -16.1 | 0 / — | 72 / -0.163 | CANNOT SEPARATE · THIN |
| BTC+ETH+SOL · BREAKOUT_STOP · BUY · 2025 | 55 | +0.116 | 0.275 | **-0.159** | -0.476 .. +0.152 | -0.591 | 44 % | -8.7 | -13.4 | 0 / — | 55 / -0.159 | CANNOT SEPARATE · THIN |
| BTC+ETH+SOL · BREAKOUT_STOP · SELL · 2020 | 10 | -0.112 | 0.246 | **-0.358** | — | -1.002 | 20 % | -3.6 | -4.5 | 10 / -0.358 | 0 / — | LUCK — not read |
| BTC+ETH+SOL · BREAKOUT_STOP · SELL · 2021 | 66 | -0.055 | 0.195 | **-0.249** | -0.651 .. +0.160 | -1.104 | 39 % | -16.5 | -22.8 | 66 / -0.249 | 0 / — | CANNOT SEPARATE · THIN |
| BTC+ETH+SOL · BREAKOUT_STOP · SELL · 2022 | 104 | +0.111 | 0.225 | **-0.114** | -0.361 .. +0.118 | -0.519 | 45 % | -11.8 | -17.2 | 104 / -0.114 | 0 / — | CANNOT SEPARATE |
| BTC+ETH+SOL · BREAKOUT_STOP · SELL · 2023 | 35 | -0.380 | 0.260 | **-0.640** | -0.906 .. -0.286 | -1.177 | 26 % | -22.4 | -22.4 | 29 / -0.671 | 6 / -0.489 | NEGATIVE · THIN |
| BTC+ETH+SOL · BREAKOUT_STOP · SELL · 2024 | 79 | -0.225 | 0.244 | **-0.469** | -0.735 .. -0.179 | -1.162 | 32 % | -37.0 | -38.3 | 0 / — | 79 / -0.469 | NEGATIVE · THIN |
| BTC+ETH+SOL · BREAKOUT_STOP · SELL · 2025 | 49 | +0.130 | 0.229 | **-0.099** | -0.510 .. +0.325 | -0.508 | 39 % | -4.9 | -7.8 | 0 / — | 49 / -0.099 | CANNOT SEPARATE · THIN |
| BTC+ETH+SOL · RANGE_EDGE_LIMIT · BUY · 2020 | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| BTC+ETH+SOL · RANGE_EDGE_LIMIT · BUY · 2021 | 6 | +0.167 | 0.232 | **-0.065** | — | -1.259 | 33 % | -0.4 | -3.8 | 6 / -0.065 | 0 / — | LUCK — not read |
| BTC+ETH+SOL · RANGE_EDGE_LIMIT · BUY · 2022 | 10 | +0.673 | 0.289 | **+0.384** | — | +0.120 | 50 % | +3.8 | -3.0 | 10 / +0.384 | 0 / — | LUCK — not read |
| BTC+ETH+SOL · RANGE_EDGE_LIMIT · BUY · 2023 | 1 | +0.919 | 0.235 | **+0.684** | — | +0.684 | 100 % | +0.7 | +0.0 | 1 / +0.684 | 0 / — | LUCK — not read |
| BTC+ETH+SOL · RANGE_EDGE_LIMIT · BUY · 2024 | 5 | -0.300 | 0.300 | **-0.600** | — | -1.310 | 20 % | -3.0 | -5.3 | 0 / — | 5 / -0.600 | LUCK — not read |
| BTC+ETH+SOL · RANGE_EDGE_LIMIT · BUY · 2025 | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| BTC+ETH+SOL · RANGE_EDGE_LIMIT · SELL · 2020 | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| BTC+ETH+SOL · RANGE_EDGE_LIMIT · SELL · 2021 | 5 | -1.000 | 0.265 | **-1.265** | — | -1.285 | 0 % | -6.3 | -6.3 | 5 / -1.265 | 0 / — | LUCK — not read |
| BTC+ETH+SOL · RANGE_EDGE_LIMIT · SELL · 2022 | 7 | -0.500 | 0.275 | **-0.775** | — | -1.274 | 14 % | -5.4 | -7.6 | 7 / -0.775 | 0 / — | LUCK — not read |
| BTC+ETH+SOL · RANGE_EDGE_LIMIT · SELL · 2023 | 4 | -0.533 | 0.235 | **-0.768** | — | -1.180 | 25 % | -3.1 | -3.6 | 4 / -0.768 | 0 / — | LUCK — not read |
| BTC+ETH+SOL · RANGE_EDGE_LIMIT · SELL · 2024 | 2 | -1.000 | 0.340 | **-1.340** | — | -1.340 | 0 % | -2.7 | -2.7 | 0 / — | 2 / -1.340 | LUCK — not read |
| BTC+ETH+SOL · RANGE_EDGE_LIMIT · SELL · 2025 | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |

## T4 — liquidity group (rolling 24h quote volume at the plan, from the stored minutes)

| cell | n | gross R | cost R | net R | 95 % interval of net | median net | wins | total net R | max drawdown | TRAIN n / net | VALIDATE n / net | label |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| under 50M · all | 18 | +0.370 | 0.252 | **+0.118** | — | -1.146 | 39 % | +2.1 | -7.1 | 16 / -0.097 | 2 / +1.838 | LUCK — not read |
| 50M-100M · all | 83 | -0.022 | 0.234 | **-0.257** | -0.517 .. +0.028 | -1.164 | 37 % | -21.3 | -23.5 | 78 / -0.296 | 5 / +0.353 | CANNOT SEPARATE · THIN |
| 100M-500M · all | 437 | +0.131 | 0.226 | **-0.094** | -0.235 .. +0.041 | -1.127 | 38 % | -41.2 | -53.8 | 301 / -0.132 | 136 / -0.011 | CANNOT SEPARATE |
| 500M and more · all | 1160 | +0.024 | 0.246 | **-0.222** | -0.309 .. -0.130 | -1.155 | 36 % | -257.3 | -259.3 | 641 / -0.175 | 519 / -0.280 | NEGATIVE |
| under 50M · PULLBACK_LIMIT · BUY | 4 | +0.750 | 0.246 | **+0.504** | — | +0.507 | 50 % | +2.0 | -1.2 | 4 / +0.504 | 0 / — | LUCK — not read |
| under 50M · PULLBACK_LIMIT · SELL | 4 | +0.750 | 0.257 | **+0.493** | — | +0.483 | 50 % | +2.0 | -1.3 | 4 / +0.493 | 0 / — | LUCK — not read |
| under 50M · BREAKOUT_STOP · BUY | 6 | +0.638 | 0.262 | **+0.376** | — | +0.126 | 50 % | +2.3 | -3.8 | 4 / -0.355 | 2 / +1.838 | LUCK — not read |
| under 50M · BREAKOUT_STOP · SELL | 4 | -0.793 | 0.237 | **-1.030** | — | -1.146 | 0 % | -4.1 | -4.1 | 4 / -1.030 | 0 / — | LUCK — not read |
| under 50M · RANGE_EDGE_LIMIT · BUY | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| under 50M · RANGE_EDGE_LIMIT · SELL | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| 50M-100M · PULLBACK_LIMIT · BUY | 19 | -0.173 | 0.260 | **-0.433** | — | -1.212 | 26 % | -8.2 | -9.1 | 17 / -0.534 | 2 / +0.424 | LUCK — not read |
| 50M-100M · PULLBACK_LIMIT · SELL | 27 | -0.439 | 0.248 | **-0.687** | -1.063 .. -0.322 | -1.199 | 22 % | -18.5 | -21.0 | 26 / -0.720 | 1 / +0.168 | NEGATIVE · THIN |
| 50M-100M · BREAKOUT_STOP · BUY | 19 | +0.506 | 0.206 | **+0.300** | — | +0.386 | 58 % | +5.7 | -2.8 | 19 / +0.300 | 0 / — | LUCK — not read |
| 50M-100M · BREAKOUT_STOP · SELL | 17 | +0.276 | 0.213 | **+0.063** | — | -0.157 | 53 % | +1.1 | -2.9 | 15 / +0.021 | 2 / +0.375 | LUCK — not read |
| 50M-100M · RANGE_EDGE_LIMIT · BUY | 1 | -1.000 | 0.299 | **-1.299** | — | -1.299 | 0 % | -1.3 | -1.3 | 1 / -1.299 | 0 / — | LUCK — not read |
| 50M-100M · RANGE_EDGE_LIMIT · SELL | 0 | — | — | — | — | — | — | — | — | — | — | LUCK — not read |
| 100M-500M · PULLBACK_LIMIT · BUY | 135 | +0.228 | 0.235 | **-0.007** | -0.264 .. +0.215 | -1.168 | 36 % | -1.0 | -11.1 | 98 / -0.044 | 37 / +0.091 | CANNOT SEPARATE |
| 100M-500M · PULLBACK_LIMIT · SELL | 124 | +0.180 | 0.219 | **-0.039** | -0.302 .. +0.239 | -1.121 | 37 % | -4.9 | -22.4 | 96 / -0.022 | 28 / -0.097 | CANNOT SEPARATE |
| 100M-500M · BREAKOUT_STOP · BUY | 88 | +0.112 | 0.228 | **-0.116** | -0.353 .. +0.146 | -0.322 | 44 % | -10.2 | -16.9 | 42 / -0.226 | 46 / -0.016 | CANNOT SEPARATE · THIN |
| 100M-500M · BREAKOUT_STOP · SELL | 74 | -0.017 | 0.216 | **-0.233** | -0.522 .. +0.102 | -1.118 | 35 % | -17.2 | -21.7 | 49 / -0.322 | 25 / -0.058 | CANNOT SEPARATE · THIN |
| 100M-500M · RANGE_EDGE_LIMIT · BUY | 8 | +0.456 | 0.239 | **+0.217** | — | -0.290 | 50 % | +1.7 | -5.2 | 8 / +0.217 | 0 / — | LUCK — not read |
| 100M-500M · RANGE_EDGE_LIMIT · SELL | 8 | -1.000 | 0.208 | **-1.208** | — | -1.201 | 0 % | -9.7 | -9.7 | 8 / -1.208 | 0 / — | LUCK — not read |
| 500M and more · PULLBACK_LIMIT · BUY | 299 | +0.050 | 0.260 | **-0.210** | -0.385 .. -0.052 | -1.201 | 33 % | -62.8 | -63.9 | 149 / -0.209 | 150 / -0.211 | NEGATIVE |
| 500M and more · PULLBACK_LIMIT · SELL | 350 | -0.024 | 0.240 | **-0.263** | -0.444 .. -0.076 | -1.180 | 33 % | -92.1 | -94.0 | 198 / -0.237 | 152 / -0.297 | NEGATIVE |
| 500M and more · BREAKOUT_STOP · BUY | 240 | +0.166 | 0.247 | **-0.081** | -0.243 .. +0.095 | -0.460 | 45 % | -19.3 | -27.2 | 137 / -0.006 | 103 / -0.180 | CANNOT SEPARATE |
| 500M and more · BREAKOUT_STOP · SELL | 248 | -0.073 | 0.233 | **-0.306** | -0.476 .. -0.127 | -1.096 | 38 % | -75.9 | -79.7 | 141 / -0.225 | 107 / -0.413 | NEGATIVE |
| 500M and more · RANGE_EDGE_LIMIT · BUY | 13 | +0.346 | 0.292 | **+0.054** | — | -1.284 | 38 % | +0.7 | -5.3 | 8 / +0.462 | 5 / -0.600 | LUCK — not read |
| 500M and more · RANGE_EDGE_LIMIT · SELL | 10 | -0.463 | 0.320 | **-0.783** | — | -1.316 | 20 % | -7.8 | -7.9 | 8 / -0.644 | 2 / -1.340 | LUCK — not read |

## T5 — session, PULLBACK_LIMIT, BTC + ETH

| cell | n | gross R | cost R | net R | 95 % interval of net | median net | wins | total net R | max drawdown | TRAIN n / net | VALIDATE n / net | label |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BTC+ETH · PULLBACK_LIMIT · BUY · ASIA | 38 | -0.040 | 0.285 | **-0.325** | -0.795 .. +0.189 | -1.271 | 29 % | -12.4 | -14.0 | 26 / -0.337 | 12 / -0.301 | CANNOT SEPARATE · THIN |
| BTC+ETH · PULLBACK_LIMIT · BUY · LONDON | 38 | -0.369 | 0.282 | **-0.651** | -0.987 .. -0.274 | -1.266 | 21 % | -24.7 | -26.6 | 29 / -0.569 | 9 / -0.916 | NEGATIVE · THIN |
| BTC+ETH · PULLBACK_LIMIT · BUY · NEW_YORK | 90 | -0.067 | 0.274 | **-0.340** | -0.627 .. -0.042 | -1.212 | 30 % | -30.6 | -30.6 | 62 / -0.175 | 28 / -0.706 | NEGATIVE · THIN |
| BTC+ETH · PULLBACK_LIMIT · BUY · LATE | 33 | +0.290 | 0.268 | **+0.022** | -0.517 .. +0.595 | -1.187 | 42 % | +0.7 | -7.7 | 20 / +0.030 | 13 / +0.010 | CANNOT SEPARATE · THIN |
| BTC+ETH · PULLBACK_LIMIT · SELL · ASIA | 84 | -0.309 | 0.253 | **-0.562** | -0.878 .. -0.205 | -1.232 | 23 % | -47.2 | -47.2 | 62 / -0.614 | 22 / -0.416 | NEGATIVE · THIN |
| BTC+ETH · PULLBACK_LIMIT · SELL · LONDON | 36 | -0.058 | 0.270 | **-0.329** | -0.785 .. +0.193 | -1.226 | 28 % | -11.8 | -14.8 | 28 / -0.438 | 8 / +0.055 | CANNOT SEPARATE · THIN |
| BTC+ETH · PULLBACK_LIMIT · SELL · NEW_YORK | 112 | +0.021 | 0.252 | **-0.232** | -0.532 .. +0.056 | -1.195 | 36 % | -25.9 | -33.3 | 74 / -0.133 | 38 / -0.424 | CANNOT SEPARATE |
| BTC+ETH · PULLBACK_LIMIT · SELL · LATE | 40 | +0.218 | 0.239 | **-0.021** | -0.485 .. +0.425 | -0.565 | 45 % | -0.8 | -9.0 | 25 / +0.262 | 15 / -0.493 | CANNOT SEPARATE · THIN |

## What was NOT run

- The ODD-numbered pieces (181 of 362): every second 5-day block. Cost only (about 68 s a piece); decided in the protocol before any real piece ran.
- 2020-09-01..09-11 and 2025-08-27..08-31: needed as the function's warm-up and as the unwalked end of the last range.
- Pieces the engine itself called NOT RUNNABLE (a gap or a refused candle inside the loaded days) — listed above, not patched.
- The FINAL HOLDOUT 2025-09 .. 2026-11: not read, no file of it on disk.
- Pairs other than BTC / ETH / SOL; the perpetual market; any other spread, fee or threshold; any change to a family or gate.
- The live gates the replay does not have (book, depth, the 5m confirmation candle, room to TP1, the score).

## Assumptions (the function's own words, then the protocol's list)

`{"spread_bps": 5.0, "fees": {"maker_fee_bps": 10, "taker_fee_bps": 10, "slippage_bps": 5}, "order_book": "UNAVAILABLE in history \u2014 depth gates skipped; spread assumed", "fills": "OHLCV-only; see signals.py docstring", "universe": "derived per UTC day from the stored previous day's 1d quote volume", "step_min": 15, "no_future_data": true}`

See `P1D_PROTOCOL.md` section 8 for the twelve places where this replay is not the live scanner.
