# STOCK HUNTER — THE FREEZE (seven-calendar-day observation)

Ordered by Shyam on 2026-10-21 (evening): *"We should now protect the work already completed rather than
continue changing the strategy."* This file is the disclosure ledger of the observation. The control is
`tests/test_stock_hunter_5184.py::test_the_frozen_thresholds_and_rules_have_not_moved`, which pins the
config hash and the rules below; a change that is not written here AND in that test fails the suite.

## 1. The window

| | |
|---|---|
| Code under observation | **v5.183** (PR [#76](https://github.com/sabuj14eu/Sniper-System/pull/76), merge `c990a65`), deployed on the Linux box 2026-10-21 ≈ 20:05–20:13Z; the performance page rendered the seven-day block at 16:15 ET the same day (Shyam's paste). v5.184 (this file, report fixes, the loop clock) is the freeze release and changes NO strategy rule. |
| Config hash | `d019b23500e2` (`config/stock_hunter.yaml`, shown in the strip as "Config d019b23500e2 UNTESTED") |
| Observation START | **Wednesday 2026-10-22 00:00 New York (04:00Z)** — the first full session under frozen code |
| Observation END | **Tuesday 2026-10-28 23:59:59 New York** — seven calendar days, five trading sessions (22, 23, 24, 27, 28) |
| Day eight | **Wednesday 2026-10-29**, after 09:00 New York (so the outcomes job has run on the last session's bars) |
| Pre-freeze records | 2026-10-21's 151 signals were written under five code versions deployed during that session (5.175 → 5.183). They stay in the ledger, untouched, and are reported APART from the observation (the `--as-of 2026-10-28` window excludes them by date). |

## 2. What is frozen

Nothing below changes until day eight has been read and Shyam decides.

- strategy families (`FAMILIES` = BREAKOUT_RVOL, BREAKDOWN_RVOL, GAP_CONTINUATION, VOLATILITY_EXPANSION,
  PULLBACK_RETEST) and their conditions in `config/stock_hunter.yaml`;
- every threshold in that file (coarse filter, freshness, levels, gates A–E, cost assumptions, catalysts, display);
- the daily alert cap (3 NEW setups per New York day across the scanner; subscribers ≤ 15 and never above the
  scanner cap), regular-session-only alerting, no level-update messages;
- the signal lifecycle (`stockhunter/signals.py`): WAITING_FOR_ENTRY → TRIGGERED on a later closed bar; stop
  checked first; AMBIGUOUS when stop and target share a bar; INVALIDATED / EXPIRED exits marked to the bar close;
  the plan frozen at writing; the 60-minute entry window;
- the universe rule (`config/stock_universe.yaml`), `max_survivors` = 200, scan cadence 5 / 15 min, outcomes
  every 15 min;
- the gate F policy (ALLOW / FLAG / BLOCK defaults) and the catalyst relevance rules.

## 3. What is NOT frozen

Reporting and display that do not change which rows exist or what they say about price: the report's keys and
labels, the strip's wording, the verification script, documentation, tests. A real operational fault that stops
the scanner from running or recording (a crash, a lost row) may be fixed — and is entered in §5 with its risk to
comparability.

## 4. Records are never deleted or reset

No `sh_*` row is deleted, rewritten or re-keyed during the observation: signals, events (revisions included),
alerts (CAPPED rows included), candidates, outcomes, catalysts. The only writes are the service's own appends.
Rollback of any release = `docker compose` to the previous image; the records stay.

## 5. Disclosure ledger (every change during the window)

| Date (NY) | Version | Change | Strategy rule changed? | Comparability |
|---|---|---|---|---|
| 2026-10-21 evening (before START) | 5.184 | Loop reads the clock before each job (a restart during the session scanned with a stale clock, the two-witness rule SKIPPED the run — correct refusal, wrong clock). Report: rejections keyed by gate / kind of miss instead of by sentence; closed trades split by exit (TP2 / SL / INVALIDATED_MTM / EXPIRED_MTM) beside the pooled numbers; `--as-of` and `?to=` for the day-eight reading; strip shows the gate stages; cards header says when a run wrote no counts. | **No** | Unaffected: no row changes, no threshold moves. The clock fix changes WHEN a scan runs after a restart, never what it decides. |

## 5a. Deferred ideas (recorded here, never into code before a harness verdict)

Recorded 2026-10-22 from the first day's reading, re-read 2026-11-05 against two further seven-day windows
(10-16 → 10-22: −0.183 R after costs, n=92; 10-30 → 11-05: −0.048 R after costs, n=175; both windows
dominated by INVALIDATED_MTM exits — 109/175 and 251/494). These are now **Group E** of
docs/STOCK_HUNTER_RESEARCH_DESIGN.md and are judged there, out of sample, with the other groups:
1. Invalidation buffer 0.1 R vs 0.5 R vs stop-only, by family.
2. A floor on R relative to the cost estimate (R ≥ 4× / 8× round-trip cost).
3. With-trend only (SELL in a daily downtrend, BUY in an uptrend).
4. PULLBACK_RETEST by direction as its own cell once n ≥ 20 (10-30 → 11-05: BUY 44, SELL 92 — now readable).

## 6. Day-eight procedure (Wednesday 2026-10-29, after 09:00 New York)

    cd /srv/brotherbot && docker compose exec -T stockhunter python -m scripts.stock_hunter_verify --report-7d --as-of 2026-10-28

and the page `https://app.signalmesh.dev/stocks/performance?to=2026-10-28` (the seven-day block then reads
`2026-10-22 → 2026-10-28`). Read it in this order, each number with its n:

1. **Resolved** (entered AND closed with an R) — apart from **open**, **unfilled** (entry never reached: no R,
   neither win nor loss), **ambiguous** (stop and target in one bar: no result).
2. **Closed by**: TP2 / SL (prices the plan named) versus INVALIDATED_MTM / EXPIRED_MTM (marked to a bar close).
   The "stop/target exits only" line is the population a broker would have closed at the plan's prices.
3. **Expectancy after estimated costs** and its `n_with_cost_model` — only rows written since 5.182 carry a cost.
4. Profit factor and max drawdown appear only at n ≥ 20; below that the report says why.
5. Cells by family, direction and session each carry their own n and evidence label; a cell under 20 is
   "LUCK — n<20" and **CANNOT SEPARATE** is the honest verdict.
6. Synthetic rows never count; the label is PRELIMINARY under n=20, EARLY under ~100; **no edge is claimed**
   before the backtest harness and the forward requirements are met.
