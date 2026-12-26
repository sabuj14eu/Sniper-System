# P1c — replication of the frozen P1 studies on more assets (H1 and H4 only) — PROTOCOL

**Written 2026-12-26T18:46:58Z (UTC, from `date -u`), BEFORE any P1c file was downloaded and before any P1c result existed.**
This file is not changed after the first result is seen. If it must be, the change is appended at the bottom with its time and its reason.

RESEARCH — NON-EXECUTABLE. Offline. Nothing here is imported by the platform, reaches an exchange account or an executor, or activates anything.

## Why this run exists

P1 on BTC / ETH / SOL (VALIDATE 2023-09..2025-08): 0 ROBUST in 246 combinations. Read from the 24 report JSONs: before cost
the median gross mean R is about zero on every timeframe; the median cost is 0.90 R a trade on M1 SPOT, 0.37 on M5, 0.29 on
M15, 0.14 on H1, 0.06 on H4. On H1 / H4 the cost is bearable but the sample is small (median n 198 on H1, 57 on H4): 21
cells have a positive net point estimate and NONE has an interval above zero (4 of them have n >= 100).
The Quant Lab Law forbids tuning until something passes. The one lawful thing that can separate those cells is more sample
with NOTHING re-tuned: the same frozen study versions on more assets. **"NO ROBUST STRATEGY" is a first-class outcome of
this run.**

## What is fixed now

1. **Assets (twelve, fixed, in this order):** BNBUSDT, XRPUSDT, ADAUSDT, DOGEUSDT, LTCUSDT, LINKUSDT, DOTUSDT, TRXUSDT,
   BCHUSDT, ETCUSDT, XLMUSDT, ATOMUSDT — Binance SPOT, quoted in USDT, listed before 2020-09-01 and still trading in
   2025-08. An asset whose 1m archive 2020-09..2025-08 is not complete (a monthly file missing or failing its checksum) is
   DROPPED and named; none is added. If the machine cannot finish all twelve, the assets are run in this order and the
   report says exactly which ran.
2. **Market:** SPOT only. **Period and segments exactly as P1:** TRAIN 2020-09-01..2023-08-31, VALIDATE
   2023-09-01..2025-08-31. **Nothing after 2025-08 is downloaded or read.** `p1/holdout.py` is not run and not edited.
3. **Timeframes:** H1 and H4 only. Declared reason: the cost in R (above).
4. **Studies:** every study version that has a verdict in P1 and runs on H1 or H4 — zigzag, fib, swing, forecast, wolfe,
   elliott, trend_pullback, asia_sweep, break_retest, smc_ob_v1, smc_ob_v2, range_revert_v2 — with their code UNCHANGED.
   Variant selection exactly as P1: per asset, on TRAIN only. Costs, fills, random baseline, bootstrap and verdict rule:
   unchanged, the same `p1/config.json` (a symbol that has no spread assumption there gets one declared in section
   "Assumptions" below, before any result).
5. **Two readings, both declared now:**
   - (a) per asset x timeframe: the P1 verdict as it is.
   - (b) **POOLED** per study x timeframe over the twelve NEW assets only. BTC / ETH / SOL are NOT pooled in: they are the
     sample the hypothesis came from. Numbers: mean net R at cost x1 and at cost x2, mean difference to the matched random
     baseline (x1 and x2), mean gross R. Intervals: a cluster bootstrap whose cluster is the **UTC week across all assets**
     (every trade of every asset in one week is resampled together — this is what answers the correlation between
     pairs), percentile 95 %, 2000 resamples, seeded. The P1 verdict rule (`stats.verdict`) is applied to the pooled numbers
     unchanged. Also printed: how many of the pooled assets have a positive net point estimate (a sign count; no verdict
     comes from it).
6. **Multiple testing, printed on the report:** the number of pooled cells read (studies x 2 timeframes, minus cells a
   study does not run on); a 95 % interval above zero is expected by chance in about 1 cell of 40 when nothing is there.
   A pooled cell that passes is a **CANDIDATE for the one-time holdout read, on Shyam's word** — not a strategy, not
   activated, nothing reaches the platform.

## Disclosed before the run

- **Survivorship:** these twelve are pairs that survived from 2020 to 2025 and stayed liquid. Pairs that died or were
  delisted are not in the sample; a result here is an upper reading for "any pair chosen in 2020".
- **Correlation:** crypto pairs move together. Twelve assets are NOT twelve independent samples; the week-across-assets
  cluster is the correction, and the effective sample is closer to the number of weeks (about 104 in VALIDATE) than to the
  number of trades.
- **Selection of the question:** H1 / H4 were chosen AFTER seeing P1's VALIDATE result on three assets. The twelve new
  assets' VALIDATE is new data by asset, not by time: it covers the same calendar period.
- **Not independent review:** the harness is the same code, reviewed by the window that wrote it.

## Assumptions

- Fees, slippage: `p1/config.json` unchanged (10 bps maker and taker, 5 bps round-trip slippage).
- Spread for the twelve new symbols: **2 bps** each (the value P1 uses for SOLUSDT, the least liquid of P1's three; an
  ASSUMPTION, not measured — the kline archive holds no order book). Declared here before any result.
