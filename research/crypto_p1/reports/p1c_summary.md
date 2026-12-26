# P1c — the frozen P1 studies on more assets, H1 and H4: summary and POOLED reading

Generated 2026-12-26T18:53:53Z · protocol `P1C_PROTOCOL.md` written 2026-12-26T18:46:58Z (before any P1c file was downloaded) · market SPOT · venue Binance · source data.binance.vision spot 1m klines.
TRAIN 2020-09-01 .. 2023-08-31 · VALIDATE 2023-09-01 .. 2025-08-31. **FINAL HOLDOUT 2025-09..2026-11 NOT READ.**
RESEARCH — NON-EXECUTABLE. PROVISIONAL (VALIDATE only). Every number below was read from `reports/p1c_summary.json`.

## 1. What ran

- Declared assets (12): BNBUSDT, XRPUSDT, ADAUSDT, DOGEUSDT, LTCUSDT, LINKUSDT, DOTUSDT, TRXUSDT, BCHUSDT, ETCUSDT, XLMUSDT, ATOMUSDT.
- **Run (12):** BNBUSDT, XRPUSDT, ADAUSDT, DOGEUSDT, LTCUSDT, LINKUSDT, DOTUSDT, TRXUSDT, BCHUSDT, ETCUSDT, XLMUSDT, ATOMUSDT.
- Dropped: none.
- Studies not run: none. Combinations that failed to run: none.
- Costs: maker 10 bps, taker 10 bps, slippage 5 bps a round trip; spread 2 bps for every asset here — an ASSUMPTION declared in the protocol, not measured. The owner's real fee tier is NOT KNOWN.
- The study code, the variant families, the fills, the random baseline, the bootstrap and the verdict rule are P1's, unchanged. A variant is chosen per asset on TRAIN only.

## 2. POOLED per study x timeframe (reading b)

One sample per cell: every resolved VALIDATE trade of every asset run. **BTC / ETH / SOL are not in it** (the hypothesis came from them). Interval: 95 % cluster bootstrap, **cluster = the UTC week across all assets** (all trades of all assets in one week are resampled together). The verdict is P1's rule on the pooled numbers. `assets +` = assets whose own net mean R is above zero, of those with a trade: a sign count, no verdict comes from it.

| study | tf | n | weeks | gross R | net R x1 (95 %) | net R x2 | real − random, net x1 (95 %) | verdict | assets + |
|---|---|---|---|---|---|---|---|---|---|
| zigzag | H1 | 3690 | 105 | -0.010 (-0.062 .. +0.044) | -0.096 (-0.150 .. -0.040) | -0.182 | +0.013 (-0.038 .. +0.064) | NOT ROBUST | 1 of 12 |
| zigzag | H4 | 804 | 104 | -0.069 (-0.167 .. +0.033) | -0.112 (-0.215 .. -0.011) | -0.155 | -0.092 (-0.196 .. +0.006) | NOT ROBUST | 0 of 12 |
| fib | H1 | 4001 | 105 | +0.048 (-0.012 .. +0.114) | -0.065 (-0.126 .. +0.002) | -0.179 | +0.018 (-0.041 .. +0.082) | NOT ROBUST | 5 of 12 |
| fib | H4 | 882 | 102 | +0.041 (-0.078 .. +0.155) | -0.010 (-0.125 .. +0.109) | -0.060 | +0.017 (-0.095 .. +0.135) | NOT ROBUST | 5 of 12 |
| swing | H1 | 10341 | 105 | -0.013 (-0.044 .. +0.018) | -0.182 (-0.215 .. -0.150) | -0.350 | -0.027 (-0.059 .. +0.006) | NOT ROBUST | 0 of 12 |
| swing | H4 | 2610 | 104 | -0.073 (-0.137 .. -0.008) | -0.151 (-0.215 .. -0.089) | -0.229 | -0.096 (-0.159 .. -0.034) | NOT ROBUST | 0 of 12 |
| forecast | H1 | 3040 | 105 | -0.031 (-0.090 .. +0.024) | -0.189 (-0.246 .. -0.131) | -0.346 | +0.020 (-0.037 .. +0.078) | NOT ROBUST | 0 of 12 |
| forecast | H4 | 826 | 91 | +0.063 (-0.036 .. +0.157) | -0.063 (-0.162 .. +0.036) | -0.188 | +0.096 (-0.015 .. +0.201) | NOT ROBUST | 3 of 12 |
| wolfe | H1 | 528 | 103 | +0.016 (-0.121 .. +0.159) | -0.127 (-0.269 .. +0.002) | -0.270 | +0.009 (-0.119 .. +0.143) | NOT ROBUST | 3 of 12 |
| wolfe | H4 | 135 | 63 | -0.026 (-0.295 .. +0.264) | -0.105 (-0.360 .. +0.187) | -0.183 | +0.026 (-0.230 .. +0.287) | NOT ROBUST | 3 of 12 |
| elliott | H1 | 2156 | 105 | -0.015 (-0.084 .. +0.059) | -0.121 (-0.190 .. -0.049) | -0.227 | -0.037 (-0.107 .. +0.038) | NOT ROBUST | 1 of 12 |
| elliott | H4 | 552 | 101 | +0.066 (-0.084 .. +0.224) | +0.011 (-0.133 .. +0.175) | -0.043 | +0.045 (-0.107 .. +0.193) | NOT ROBUST | 4 of 12 |
| trend_pullback | H1 | 640 | 104 | -0.052 (-0.160 .. +0.053) | -0.163 (-0.265 .. -0.059) | -0.274 | -0.067 (-0.173 .. +0.035) | NOT ROBUST | 4 of 12 |
| trend_pullback | H4 | 176 | 65 | -0.153 (-0.321 .. +0.023) | -0.203 (-0.363 .. -0.025) | -0.253 | -0.159 (-0.319 .. +0.018) | NOT ROBUST | 2 of 12 |
| asia_sweep | H1 | 1967 | 105 | +0.009 (-0.087 .. +0.111) | -0.362 (-0.469 .. -0.251) | -0.733 | +0.030 (-0.075 .. +0.132) | NOT ROBUST | 0 of 12 |
| break_retest | H1 | 2603 | 105 | +0.043 (-0.028 .. +0.115) | -0.230 (-0.298 .. -0.157) | -0.503 | +0.029 (-0.042 .. +0.105) | NOT ROBUST | 0 of 12 |
| break_retest | H4 | 500 | 100 | +0.065 (-0.102 .. +0.236) | -0.070 (-0.230 .. +0.100) | -0.205 | +0.075 (-0.086 .. +0.249) | NOT ROBUST | 4 of 12 |
| smc_ob_v1 | H1 | 2844 | 105 | -0.051 (-0.110 .. +0.015) | -0.262 (-0.326 .. -0.195) | -0.473 | -0.051 (-0.114 .. +0.013) | NOT ROBUST | 0 of 12 |
| smc_ob_v2 | H1 | 1322 | 105 | -0.043 (-0.158 .. +0.074) | -0.178 (-0.289 .. -0.064) | -0.314 | -0.057 (-0.165 .. +0.059) | NOT ROBUST | 2 of 12 |
| range_revert_v2 | H1 | 1266 | 96 | -0.158 (-0.289 .. -0.016) | -0.328 (-0.452 .. -0.189) | -0.498 | -0.163 (-0.293 .. -0.029) | NOT ROBUST | 0 of 12 |

**Pooled cells read: 20.** With nothing there, a 95 % interval lies wholly above zero by chance in about 1 cell of 40 (here about 0.5 cells); the verdict rule asks for more than one interval, but the cells are not independent of each other either.
**CANDIDATES for the one-time holdout read: NONE.** A candidate is not a strategy: nothing is activated, nothing reaches the platform, and the holdout is read once, on Shyam's word.

## 3. Per asset x timeframe (reading a)

240 combinations: CANNOT SEPARATE: 23, NOT ROBUST: 216, NOT WORTH THE COST: 1. The tables are in `reports/p1c_<study>.md`.

## 4. Limits, declared before the run

- **Survivorship:** these assets are pairs that lived from 2020 to 2025 and stayed liquid; dead and delisted pairs are not in the sample.
- **Correlation:** the assets are not independent samples; the week-across-assets cluster is the correction, and the number that carries the evidence is `weeks`, not `n`.
- **The question was chosen after seeing P1's VALIDATE on BTC / ETH / SOL** (H1 and H4 because of the cost in R). These assets' VALIDATE is new by asset, not by time.
- H4 dependence longer than a week makes an H4 interval somewhat too narrow (as in P1).
- The harness is the P1 code, reviewed by the window that wrote it and by nobody else.
