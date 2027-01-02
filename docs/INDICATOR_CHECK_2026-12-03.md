# Indicator check — 3 Dec 2026 (FIVE_CHECKS check 3)

The owner asked: "all those indicators were made by a model, so check them."
Method: each indicator was read in `app/`, then compared with a textbook reference written inside
`tests/test_indicator_reference.py` (not copied from the app), on a hand-derived 5-bar series and on five seeded
500-bar random walks. TA-Lib 0.8.3 (installed with pip in the sandbox) was a second witness; `ta` did not build and
`pandas-ta` was not tried. TA-Lib is not a dependency of this repository; those tests skip without it.
Everything here was run on synthetic series. **Nothing was run on live data.**

Verdicts: IDENTICAL · DIFFERS · NO STANDARD EXISTS (a house rule, stated) · CANNOT CHECK.
"Frozen" = read by auto-v1, scalp-v1, session-v1, swing-v1 or a source-hash-pinned function. Nothing frozen was changed.

## The table

| # | Indicator | Where | Formula coded | Standard | Verdict | Max difference | Consumed by | What was done |
|---|---|---|---|---|---|---|---|---|
| 1 | ATR(14) | `scanner.py` `atr` | mean of the last 14 true ranges, closed bars, rounded 5 dp | Wilder ATR: seed = mean of first 14 TR, then (prev x 13 + TR) / 14 | **DIFFERS** (it is the simple mean; TA-Lib TRANGE + SMA matches it to 1e-9) | vs Wilder: max relative 0.152-0.192 on the 5 walks, mean relative 0.042-0.047 | FROZEN: every lane's SL/TP/distance, `desk.tf_candidate`, `autonomous`, collector, structural panel, session state, mgmt | pinned (`KNOWN_DEVIATION_atr...`); label added on desk, chart, market-state card; `atr_wilder` added beside it, wired to nothing |
| 2 | ATR series | `backtest.py` `precompute` | same simple mean, first value at bar 14 | as 1 | DIFFERS (same as 1); equals #1 at every bar | same as 1; vs #1: 0 | backtest, Model Lab, scan conditions | pinned equal to #1 |
| 3 | ATR14 / ATR100 | `market_state.py` `_atr`, `compute` | same simple mean over 14 and 100 TR; ratio | as 1 | DIFFERS (as 1); equals #1 | as 1 | market state card, behaviour, evidence cuts (display, a cut, never a gate) | pinned; card label made honest |
| 4 | ATR per bar | `session_state.py` `atr_series` | `scanner.atr` of each prefix | as 1 | DIFFERS (as 1) | as 1 | ny-v1 / ny-v2 session state | pinned equal to #1 |
| 5 | "ATR" of an event move | `market_map.py` ~line 150 | mean of (high - low) of the last <= 14 bars: **no gap term**, fewer bars if fewer exist | ATR uses true range | **DIFFERS**: it is a mean RANGE (hand case: 2.0 where true-range mean is 4.0) | not measured on data; hand case only | chart page "ATR beyond the range" tier (display) | pinned by hand case; label now says "range-ATR (mean of high-low ..., gaps not counted)" |
| 6 | RSI(14) in conditions | `scanner.py` `rsi`; `backtest.py` `precompute` | simple average of the last 14 gains and losses; flat series = 100.0 | Wilder RSI (smoothed, uses all history) | **DIFFERS** | max 24.0-26.7 RSI points on the walks, mean 6.1-7.4 | FROZEN: scan / factory / strategy conditions, ScanObservation, Model Lab feature | pinned; the pages already said "simple-average, not Wilder's" (kept); the backtest series equals `scanner.rsi` |
| 7 | RSI Wilder | `scanner.py` `rsi_wilder` | seed mean, then Wilder smoothing; None for a flat series | Wilder RSI | **IDENTICAL** to reference and to TA-Lib | <= 0.05 (its 1-decimal rounding) | display beside #6 | pinned |
| 8 | Weekly RSI(14) | `position_card.py` `rsi` | Wilder, on ISO-week closes; includes the unfinished week in `value` (flagged, closed-weeks value beside it); flat series = 50.0 | Wilder RSI | **IDENTICAL** (and TA-Lib) | <= 0.05 | position card (display; nothing reads it) | pinned, incl. the unfinished-week value |
| 9 | EMA 20 / 50 / 200 | `backtest.py` `_ema_series`; `trend_context.py` `_ema_series` | alpha 2/(n+1), seed = SMA of the first n values | EMA | **IDENTICAL** to reference and TA-Lib | < 1e-9 | backtest alignment; trend context, alignment, structure-vs-EMA | pinned |
| 10 | EMA200 as displayed | `trend_context.py` `ema200_context` | #9 over the newest 605 stored bars (seed = SMA of the first 200 **of those**) | EMA seeded once at the start of all history | **DIFFERS** a little: depends on how much history is stored | 0.0173 price units = 0.020 % on a 2,000-bar walk | trend context label, alignment (display / context) | pinned (`KNOWN_DEVIATION_ema200...`); not changed |
| 11 | VWAP | `scanner.py` `session_vwap`; `backtest.py` `precompute` | sum(typical x volume) / sum(volume) since 00:00 UTC; **volume 0 or None counts as 1.0** | VWAP anchored at a session open; a zero-volume bar has weight 0 | IDENTICAL to the UTC-day reference when volumes > 0. Two house rules: UTC-day anchor (not exchange session) and zero volume = 1 | < 1e-9 (backtest), <= 5e-6 (scanner, rounding) | FROZEN scan conditions (`vwap_dist_atr`), backtest, desk ny facts | pinned both rules (hand case 11.5 vs 12.0) |
| 12 | VWAP in the live snapshot | `scanner.py` `build_snapshot` | #11 over the newest **121** bars of the chosen timeframe | the whole day | **DIFFERS on 1m and 5m** (121 bars = 2 h / 10 h): on those timeframes it is not the day's VWAP. On 15m (default) 121 bars = 30 h, so no effect | arithmetic only; **not run on a live 1m snapshot** | scan snapshot | pinned the arithmetic; not changed |
| 13 | "VWAP side" | `session_center.py` | last close vs the day's FIRST OPEN | not VWAP | NOT VWAP (already labelled `day_open_side` in 5.248) | - | display, no template prints it | nothing new |
| 14 | Compression | `scanner.py` `compression`; `backtest.py` | population stdev of the last 20 closes / their mean x 100 | none by this name (coefficient of variation; not Bollinger bandwidth) | **NO STANDARD EXISTS**; its parts equal TA-Lib STDDEV(20) / SMA(20) | <= 5e-4 (3-dp rounding) | FROZEN scan conditions, Model Lab | pinned |
| 15 | Volume ratio | `scanner.py` `volume_ratio`; `backtest.py` | last volume / mean of the **previous** 20 volumes | none fixes whether the current bar is in the mean | **NO STANDARD EXISTS** (house: excludes current bar); equals volume / TA-Lib SMA(20) shifted one bar | <= 0.005 (2-dp rounding) | FROZEN scan conditions | pinned |
| 16 | Swing structure HH/HL / LH/LL | `structure.py` `classify`; `backtest.py` | bar is a swing when its high (low) equals the max (min) of the 7 bars centred on it; **ties both count**; state from the last two highs and lows | none (Williams fractal = 2 bars each side, strict) | **NO STANDARD EXISTS** (house rule); both implementations equal the restated rule at every tested bar, on prices with real ties | 0 differences | FROZEN: every lane's gate; Model Lab | pinned; `classify_v2` (plateau = one swing) already exists, wired to nothing |
| 17 | Recent high / low | `desk.py` `tf_candidate` (last `lookback` closed bars: 12 / 24 / SWING_LOOKBACK); `session_center.py` (last 40 15m bars); `market_state` hi20 / lo20 | max high / min low of the window, closed bars | Donchian high / low | IDENTICAL to TA-Lib MAX / MIN on the window (checked on the window arithmetic, **not** through the DB functions) | 0 | FROZEN (desk lanes' entry levels) | pinned the arithmetic |
| 18 | Range, displacement, close position | `market_state.py` | range4 = largest TR of the last 4 bars; disp8 / disp20 = abs(close - close n bars ago) / ATR14; close_pos_20 = (close - 20-bar low) / (20-bar high - low) | close_pos_20 is the "fast %K" of period 20 (as a fraction) | disp / range4: house; close_pos_20 **IDENTICAL** to TA-Lib STOCHF(20) | <= 0.005 | market state / behaviour (display, cuts) | pinned |
| 19 | rvol | `market_state.py` `_rvol` | **sample** stdev (n-1) of the last 32 log returns, not annualised | historical volatility | IDENTICAL to the sample-stdev reference; not annualised, 32 bars (house window) | < 1e-12 relative | market state | pinned |
| 20 | Percentile rank / p97 | `market_state.py` | rank = share strictly below; p97 of TR = `sorted[int(0.97 x (n-1))]` (lower nearest rank) | numpy default is linear interpolation | **DIFFERS** by at most one rank step (pop 1..100: 97 vs 97.03) | one rank step | which bar is an "impulse"; state words | pinned by hand case; not changed |
| 21 | Price / 200-day average | `position_card.py` | close / mean of the last 200 daily closes; "lower share" by `bisect_left` | SMA(200) | **IDENTICAL** to reference and TA-Lib SMA | rounding 3 dp | position card (display) | pinned |
| 22 | 200-week average, 52-week range, drawdown | `position_card.py` | mean of 200 ISO-week closes (newest week unfinished, flagged); range over 365 days (needs >= 100 bars); drawdown from the highest stored high | SMA / Donchian | read, hand-checked, not tested against a witness | - | position card (display) | nothing |
| 23 | NRTR regime | `exit_replay.py` `nrtr_regimes` | ATR (simple mean, #1) x 2.0 trailing-reverse on closes; first regime after 14 bars | many variants of "NRTR" | **NO STANDARD EXISTS**; CANNOT CHECK (TA-Lib has none); frozen `exit-replay-v1` | - | exit replay (counterfactual, display) | nothing; uses #1's ATR, so its numbers inherit #1 |
| 24 | Volatility ratio | `collector.py` `volatility_ratio` | ATR now / mean of ATR sampled every 10 bars over the last 100 | none | **NO STANDARD EXISTS** (house ratio) | - | stored on lane rows (`vol_ratio`) | nothing |
| 25 | Z-score | `macro_engine.py` `zscore` | (latest - mean) / **population** stdev of the last 36 values (needs 8) | z of a sample often uses n-1 | house choice: |z| is smaller by sqrt(n/(n-1)) = 1.014 for n = 36 than with the sample sd | exact factor tested | macro engine (display, evidence) | pinned |
| 26 | R multiple, R:R | `verdict.rr_provenance`, `exit_replay.r_of`, `routes` | R = signed (exit - entry) / abs(entry - SL); R:R = abs(TP - entry) / abs(entry - SL) | definition | IDENTICAL by hand case (planned risk, not realised) | 0 | evidence, replay, plan cards | pinned |
| 27 | Sharpe "per trade" | `backtest.py` ~511 | mean R / population stdev of R, per trade, not annualised, no risk-free rate | Sharpe: excess return, annualised | **NO STANDARD EXISTS** under that name; label already says "(per trade)" | - | backtest result page | nothing |
| 28 | Session high / low, pre-range, session ranges | `session_window.py` `pre_range` (8 closed 15m bars), `session_center.py`, `intel.py` (percent range per session-day) | max high / min low of the bars whose OPEN is in the window | window extremes | read only; windows are house sessions | - | ny state machine, session pages | nothing |
| 29 | "range used" | `session_center.py` | (day high - low) / ATR / 6 x 100 | none | **NO STANDARD EXISTS** (6 x the 15m ATR is a house yardstick, unlabelled) | - | session-center stats (no template prints it) | nothing |
| 30 | Price decimals | `precision.py` `SYMBOL_DECIMALS` | display decimals per symbol | the broker's tick | display only; stored values never rounded; not compared with the broker's digits | - | formatting | nothing |
| 31 | Lot sizing | `instrument_specs.py` `size_lots` | risk / (stop points x contract size x fx), floor to the volume step | broker contract math | read, not tested here | - | plan cards | nothing |

## What was changed, what was only pinned

- **Changed (all additive, no frozen number touched):** `scanner.atr_wilder` + `ATR_RULE` (new, wired to nothing; a test fails if
  any other file names it); label text on `_market_state_card.html`, `chart.html` (two places), `desk.html` (two places);
  `integrity_report` heading and an INFO line (part 3).
- **Pinned, not changed:** #1-#6, #10-#12, #20, #25, and every IDENTICAL row.
- **Left alone on purpose:** the ATR and RSI inside every frozen engine. A Wilder condition is a NEW versioned engine (Job 4).

## NOT CHECKED

- **Everything on live data.** All numbers above come from synthetic random walks and hand cases.
- Indicators computed on the Windows side and merely shown here (metal / crypto / forex EA panels: NRTR level, EMA, ATR
  M1/M5/M15, spike size): CANNOT CHECK from this repository.
- `stockhunter/` and `cryptohunter/` packages (their own ATR5m, day-range / ATR, dollar volume): not read, outside `app/`.
- Pine and the Terminal's BOS / CHoCH port: out of this check (see FIVE_CHECKS section 4).
- Rows 22, 28, 30, 31 were read, not compared with a witness. Row 17 was checked on the window arithmetic, not by calling
  `tf_candidate` against a database. Row 12 is arithmetic; no live 1m snapshot was taken.
- Percent differences on real market series (random walks have no gaps, sessions or fat tails; the real gap to Wilder may be larger).
- `pandas-ta` / `ta`: not used (`ta` failed to build; `pandas-ta` not tried).

**2 Jan 2027:** the TA-Lib comparisons of `tests/test_indicator_reference.py` run in the check `reference` of
`.github/workflows/ci.yml` (TA-Lib 0.8.3 with numpy 2.6.0, `requirements-reference.lock`; neither is in the image). Run
that day in the sandbox: 81 passed, 0 skipped. No number of this table moved.
