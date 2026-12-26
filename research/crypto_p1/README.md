# Crypto studies P1 — offline research harness (HANDOFF)

Written 2026-12-26 00:10 UTC for the next window; **rewritten 2026-12-26 18:05 UTC** after the review, the perpetual pass and studies 4 to 11. Read `docs/CRYPTO_STUDIES_PLAN.md` first (the plan, his five
decisions, and his approval "Start P1 only").

**What this folder is.** Offline research on Binance public history. Nothing here is imported by the platform, no
Dockerfile copies it into an image, it reads no database and writes none, it reaches no exchange account and no
executor. It was run in a throw-away container, never on the box.

**His conditions for P1 (25 Dec 2026, his words):** "No production changes. No database migrations on the live
application. No automatic trading. No executor changes. Do not activate any strategy. P1 approval does not approve P2,
P3 or P4. Return the research results for review before requesting further approval."

## State (2026-12-26 18:05 UTC)

| part | state |
|---|---|
| Data: SPOT 1m, USD-M perpetual 1m, funding; BTC / ETH / SOL; 2020-09 .. 2025-08 | rebuilt on this machine 2026-12-26: 540 zips, 0 bad; plus 30 daily SPOT aggTrades files (0.44 GB) for the volume study. **NOT in this repository** (about 2.2 GB): rebuild with the commands below. `DATA_MANIFEST.md` lists every file |
| Harness (`p1/`), tests (`tests/`) | **182 passed, 0 skipped** with the Terminal source present (`P1_TERMINAL_SRC`); 124 passed, 58 skipped without it |
| Line-by-line review of the harness | **DONE: `REVIEW_2026-12-26.md`** (14 findings). The three first studies were re-run: **0 fields differ** from the committed reports. No committed number changed |
| 5.1 ZigZag, 5.2 Fibonacci plan, 5.7 Swing setups | SPOT (as committed, plus the ambiguity-sensitivity section 5.3a) and **PERP** (`*_perp`) |
| Perpetual pass, funding at its actual timestamps | **DONE for every study that has a verdict** (reports `*_perp`, market labelled PERP, never mixed with SPOT) |
| Fibonacci reach rates 0.618 / 1.0 / 1.272 / 1.618 / 2.0 / 2.618 | **DONE** as a measurement: `reports/fib_reach.md`, `fib_reach_perp.md` |
| 5.10 Forecast fade (both declared variants) | DONE: `forecast`, `forecast_perp` |
| 5.8 Gaps as the hole classifier | DONE as a measurement: `gaps` (gap-fill: NOT APPLICABLE on a 24/7 market) |
| 5.3 Anchored VWAP, 5.4 Volume Profile | DONE as measurements: `volume` (VWAP error and band coverage; the 1m-bar profile against trade-level data on 30 declared pair-days) |
| 5.9 Chart Read | DONE as a measurement: `chartread`, `chartread_perp` |
| 5.11 Strategies | DONE: `trend_pullback`, `asia_sweep`, `break_retest`, `smc_ob_v1`, `smc_ob_v2`, `range_revert_v2` (the NEW version), each with `_perp`. us-index-open-v1 and sweep-ifvg-v1: **NOT APPLICABLE** (US index open) |
| 5.5 Wolfe (strength 5 / 8 / 10), 5.6 Elliott (one variant) | DONE: `wolfe`, `elliott`, each with `_perp` |
| **5.12 Brother Sniper recalculation (PULLBACK 36 variants, SMART_SCALP as it is)** | **NOT DONE.** The Terminal's engine is one function of about 1,200 lines (`v18/engine.py`, 1,909 lines in all) whose sessions, kill zones, news windows, dollar-index scoring and fixed price sizes are woven through it. The plan asks for a NEW crypto parameter set inside it. A port that passes a bar-by-bar equivalence test against the Terminal was not possible in this pass, and an approximation under the same name was refused. Nothing was run, no variant was seen |
| FINAL HOLDOUT 2025-09 .. 2026-11 | **NOT READ. Not downloaded. `holdout_ledger.jsonl` does not exist.** `p1/holdout.py` was never run. It is read ONCE per study version, on his word, and never again. The module was NOT touched on 2026-12-26: it has a SPOT path only (no funding, so no PERP read), it was never tested with the studies added that day, and its own header still shows the `python -I` form that does not run |

## Result (PROVISIONAL — VALIDATE 2023-09 .. 2025-08 only; variant chosen on TRAIN 2020-09 .. 2023-08; holdout not read)

**Eight of the plan's twelve studies have a verdict (5.11 as six strategies: 12 report families), three are measurements, one (5.12) is NOT DONE. 123 combinations on SPOT and 123 on PERP. 0 ROBUST on either market.**

| study | market | combos | ROBUST | NOT WORTH THE COST | NOT ROBUST | CANNOT SEPARATE | best VALIDATE net R at stated costs (cell, n, 95 % interval) |
|---|---|---|---|---|---|---|---|
| zigzag | SPOT | 15 | 0 | 0 | 15 | 0 | −0.009 (SOL H4, n=91, −0.24..+0.23) |
| zigzag | PERP | 15 | 0 | 0 | 15 | 0 | −0.020 (SOL H4, n=65, −0.25..+0.21) |
| fib | SPOT | 15 | 0 | 6 | 9 | 0 | +0.072 (ETH H4, n=43, −0.27..+0.52) |
| fib | PERP | 15 | 0 | 5 | 10 | 0 | +0.129 (SOL H4, n=61, −0.14..+0.38) |
| swing | SPOT | 15 | 0 | 3 | 12 | 0 | −0.143 (ETH H4, n=234, −0.28..+0.00) |
| swing | PERP | 15 | 0 | 1 | 14 | 0 | −0.089 (ETH H4, n=239, −0.22..+0.05) |
| forecast | SPOT | 15 | 0 | 0 | 15 | 0 | −0.025 (ETH H4, n=59, −0.27..+0.25) |
| forecast | PERP | 15 | 0 | 0 | 15 | 0 | +0.084 (ETH H4, n=57, −0.19..+0.36) |
| wolfe | SPOT | 15 | 0 | 1 | 11 | 3 | −0.026 (SOL H1, n=60, −0.29..+0.24) |
| wolfe | PERP | 15 | 0 | 0 | 12 | 3 | −0.113 (SOL H1, n=57, −0.40..+0.17) |
| elliott | SPOT | 15 | 0 | 2 | 13 | 0 | +0.157 (ETH H4, n=43, −0.44..+1.03) |
| elliott | PERP | 15 | 0 | 1 | 14 | 0 | +0.368 (ETH H4, n=38, −0.35..+1.47) |
| trend_pullback | SPOT | 6 | 0 | 0 | 5 | 1 | +0.418 (SOL H4, n=21, −0.25..+0.97) |
| trend_pullback | PERP | 6 | 0 | 0 | 5 | 1 | +0.486 (SOL H4, n=22, −0.22..+1.00) |
| asia_sweep | SPOT | 6 | 0 | 0 | 6 | 0 | −0.471 (SOL H1, n=169, −0.70..−0.25) |
| asia_sweep | PERP | 6 | 0 | 0 | 6 | 0 | −0.242 (SOL H1, n=169, −0.47..−0.01) |
| break_retest | SPOT | 6 | 0 | 0 | 6 | 0 | +0.034 (SOL H4, n=42, −0.55..+0.60) |
| break_retest | PERP | 6 | 0 | 0 | 6 | 0 | +0.119 (SOL H4, n=43, −0.44..+0.62) |
| smc_ob_v1 | SPOT | 6 | 0 | 0 | 6 | 0 | −0.157 (ETH H1, n=218, −0.34..+0.03) |
| smc_ob_v1 | PERP | 6 | 0 | 0 | 6 | 0 | −0.040 (ETH H1, n=213, −0.22..+0.14) |
| smc_ob_v2 | SPOT | 6 | 0 | 0 | 6 | 0 | −0.163 (BTC H1, n=98, −0.43..+0.13) |
| smc_ob_v2 | PERP | 6 | 0 | 0 | 6 | 0 | −0.086 (SOL H1, n=127, −0.34..+0.15) |
| range_revert_v2 | SPOT | 3 | 0 | 0 | 3 | 0 | +0.020 (ETH H1, n=66, −0.40..+0.48) |
| range_revert_v2 | PERP | 3 | 0 | 0 | 3 | 0 | +0.082 (ETH H1, n=77, −0.29..+0.52) |
| **all** | SPOT | 123 | **0** | 12 | 107 | 4 | |
| **all** | PERP | 123 | **0** | 7 | 112 | 4 | |

"Best" = the largest mean net R among the cells with at least 20 trades. **Every best cell's interval contains zero or lies below it, and every best cell with a positive mean has under 100 trades.** Showing the best of 6 to 15 cells is itself a selection: it is shown so that nobody has to look for it, not as a candidate.

Costs assumed. SPOT: 0.10 % fee a side (his real fee tier is NOT KNOWN), 0.05 % slippage a round trip on a taker fill, spread 1 bp BTC / ETH and 2 bp SOL (an assumption: the archive holds no order book). PERP: 0.02 % maker / 0.05 % taker, the same slippage and spread, funding at the archive's settlement timestamps. Every report also shows costs x2.

The measurements (no verdict on an edge):
- **Fibonacci reach** (`fib_reach`): on VALIDATE the 1.272 level is reached before the stop in about 47 % of filled plans (SPOT median over 15 cells; 1.0: 64 %, 1.618: 31 %, 2.0: 21 %, 2.618: 12 %). Against random twins the real plans reach each level about 1 to 3 points more often; the interval lies above zero in 5 to 8 of 15 cells per extension level on SPOT (5 to 9 on PERP), never below. That is a reach rate, not money: the fib study itself is NOT ROBUST after costs.
- **Chart Read** (`chartread`): at 12 bars ahead, readings with a total of 6 or more: SPOT 12 of 15 NO INFORMATION FOUND, 3 SAYS THE OPPOSITE (the three M1 cells); PERP 13 and 2. None says something in the direction it claims.
- **Volume** (`volume`): the Terminal's anchored VWAP differs from the exact one by a median of about 0.3 to 2 bp; the 1m-bar volume profile puts a median 96.6 % of the day's volume in the right row and the POC in the same row on 23 of 30 pair-days (one day 32 rows off); built from 15m bars 92.9 %, from 1h bars 89.5 %.
- **Gaps** (`gaps`): SPOT has 10 exchange halts in five years; PERP none; none of the holes is a tradable gap.

Things in the reports a reader must not miss:
- On M1 a "real minus random" NET difference can be positive while net R is strongly negative. The cause found is the
  cost term (real setups sit at higher-ATR moments and pay fewer R of cost), not direction. Gross difference is about 0.
- A STOP entry filled exactly at its trigger shows a small positive gross R on M1 even on a synthetic random walk
  (`reports/fill_engine_null_check.md`). So "NOT WORTH THE COST" on M1 does not mean "an edge before costs".
- AMBIGUOUS plans (entry and stop inside one 1m bar) are left out of the mean; nearly all of them are certain losses. Section 5.3a of each report shows the result with them counted as stops. It changes no verdict (`REVIEW_2026-12-26.md`, F1).
- A mean in R can be ruled by a few plans whose stop lies under 1 bp from the entry (cost = hundreds of R). Measured on BTC M1 SPOT VALIDATE: Elliott 59 of 12,892 plans, fib 149 of 64,947. The plans are the Terminal's own and are not filtered; a minimum-risk rule would be a new study version (`REVIEW_2026-12-26.md`, F14). On M1 read the interval and the gross column, not the mean alone.
- The strategies and Elliott have ONE variant each: nothing was selected, so TRAIN is a second sample. Wolfe is a best of 3 on TRAIN, forecast a best of 2, zigzag / fib / swing as declared in `p1/config.json`.
- H4 intervals are too narrow by an unknown amount (few weekly clusters). The daily and 4h context of the strategies is the UTC grid, not the broker's: no result here says anything about the MT5 versions.
- The deviations from the plan are listed in each report under "Known limits" and in `RUNLOG.md`.

## Rebuild and run (a machine with Python 3 and numpy; about 3 GB of disk; network to Binance's public archive)

**Do not use `python -I`**: it drops the working directory from the import path and `-m p1.x` fails with ModuleNotFoundError (found 2026-12-26).

```bash
python3 -m venv .venv-p1 && .venv-p1/bin/pip install numpy pytest
```

```bash
cd research/crypto_p1 && for m in spot um funding; do ../../.venv-p1/bin/python -m p1.download $m || break; done
```

```bash
cd research/crypto_p1 && ../../.venv-p1/bin/python -m p1.build_data spot && ../../.venv-p1/bin/python -m p1.build_data um && ../../.venv-p1/bin/python -m p1.build_funding && ../../.venv-p1/bin/python -m p1.volume_study vp-download && ../../.venv-p1/bin/python -m p1.manifest
```

```bash
cd research/crypto_p1 && P1_TESTS=1 P1_TERMINAL_SRC=/path/to/adapter/signalmesh_terminal ../../.venv-p1/bin/python -m pytest -q tests
```

```bash
cd research/crypto_p1 && ../../.venv-p1/bin/python -m p1.run_study zigzag && ../../.venv-p1/bin/python -m p1.run_study zigzag --market um
```

All of these were run from this folder on 2026-12-26 (`RUNLOG.md`). `P1_TERMINAL_SRC` is the SignalMesh Terminal's package at commit ae89d33 (v2.42.0), read-only; without it the 58 port-equivalence tests SKIP. `run_study` takes any of: zigzag, fib, swing, forecast, wolfe, elliott, trend_pullback, asia_sweep, break_retest, smc_ob_v1, smc_ob_v2, range_revert_v2 (`--market um` for PERP, `--procs N`, `--tfs M15,H1`). The measurements: `python -m p1.gaps_study`, `p1.fib_reach [--market um]`, `p1.chartread_study [--market um]`, `p1.volume_study avwap | vp | report`: read each module's header for its exact arguments.

## What comes next, in order

1. Shyam reads the result. It is the answer P1 was asked for: **no robust edge was found in anything tested**, which the Quant Lab Law names a first-class outcome.
2. 5.12 Brother Sniper, if he still wants it: a faithful port of `v18/engine.py` with a bar-by-bar equivalence test FIRST, then the 36-variant PULLBACK family exactly as plan 5.12 declares it. Not started.
3. One holdout read per study version, through `p1/holdout.py` only, on his word. `holdout.py` must first be checked against the studies added on 2026-12-26 and given a PERP path (see the State table). With 0 ROBUST on VALIDATE the holdout can confirm nothing; reading it would only spend it.
4. Only his word starts P2.

## His roadmap after P1 (25 Dec 2026) — NOT approved, NOT started

P2 live ZigZag after every closed 15m candle (pivots stored, never repainted) → P3 HH / HL / LH / LL / BOS / CHoCH on
confirmed pivots → P4 pullbacks, entry zone, SL / TP, alerts, no automatic trading. P2 needs a new table and the
scanner loop: a release of its own with a migration note, on his word.
