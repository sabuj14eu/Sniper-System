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

## 5b. Ledger rows after the window

| Date (NY) | Version | Change | Strategy rule changed? | Comparability |
|---|---|---|---|---|
| 2026-11-05 (night) | 5.193 | Docs: the R1 reading recorded (NO EDGE / INCONCLUSIVE on the frozen ledger). Report cosmetic: cost-floor exclusions counted by kind. | **No** | Unaffected. |
| 2026-11-05 | 5.192 | `bars_5m_retention_days` 90 → 400 (decision 2: October's bars would have been pruned from 2027-01-18; raising never deletes). Research package + backfill script (write only `sh_research_*` / `sh_data_manifests`; add rows to `sh_bars` tf 1d, insert-ignore). Verify wording of the alert cap corrected. | **No** | Unaffected: no scanner input changes; daily bars added for research are not read by the scanner's 20-day window logic beyond what it already fetches. |

## 7. THE DAY-EIGHT READING — recorded 2026-11-05 from Shyam's verify paste (`--report-7d --as-of 2026-10-28`)

Window **2026-10-22 → 2026-10-28**, five sessions, frozen code 5.183/5.184, config `d019b23500e2`, label SAMPLE OK.

| Population | n |
|---|---|
| scans | 607 (7 stale or incomplete) |
| candidate rows | 77,894 (STALE_DATA 9,851 — after-hours scans; MISSED 5,885; GATE_FAIL 3,447; QUALIFIED 632) |
| qualified signals | 480 (BUY 149, SELL 331) · operator alerts sent 15 (cap 3/day held) |
| entries reached | 289 · unfilled 191 (INVALIDATED 172, EXPIRED 19) |
| resolved | **285** · ambiguous 4 · open 0 |

| Resolved trades (n=285) | value |
|---|---|
| wins / losses / BE | 69 / 215 / 1 — win rate **24.2 %** |
| mean / median R (gross, replay) | **+0.001** / −0.333 |
| expectancy after estimated costs | **−0.114 R** (n with cost model = 285, every row post-5.182) |
| profit factor / max drawdown | 1.00 / −16.99 R |
| closed by | INVALIDATED_MTM **176** · EXPIRED_MTM 27 · SL 36 · TP2 46 |
| stop/target exits only | 46 W / 36 L, 56.1 %, mean +0.684 R (n=82, EARLY) — the survivors of the invalidation rule, not a strategy |
| avg time to entry / outcome | 1.6 / 54.5 min |
| by family | VOLATILITY_EXPANSION 214 (53 W, mean −0.001) · PULLBACK_RETEST 61 (13 W, +0.036) · GAP_CONTINUATION 8 (LUCK) · BREAKDOWN_RVOL 2 (LUCK) |
| by direction | BUY 82 (19 W, −0.026) · SELL 203 (50 W, +0.012) |

**Verdict of the observation: NO EDGE after costs.** Gross is flat, costs take 0.11 R per trade, and 62 % of
entered trades leave through the invalidation rule at a small loss. The two later windows (10-16 → 10-22:
−0.183 R, n=92; 10-30 → 11-05: −0.048 R, n=175) agree in sign. This is the B0 the harness must beat, out of
sample, and the reason the research order was changed (design §11.3). No threshold moves because of this
reading; nothing in production changes.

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
