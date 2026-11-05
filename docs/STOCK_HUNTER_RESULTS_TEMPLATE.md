# STOCK HUNTER — RESULTS TEMPLATE v1 (fill one copy per run; never edit the design to fit a result)

Every table below is EMPTY until a harness run writes it. A cell without an n is not filled. "—" means not
run; **INCONCLUSIVE** means run and undecidable by the rules of the design (§7). No sentence in this file may
contain the word "edge" unless the verdict column says ROBUST, and then only with its n beside it.

## 0. Traceability header (from `sh_research_runs`; a result without this block is not a result)

| Field | Value |
|---|---|
| run_id | |
| experiment_id (group · variant · regime · population) | |
| design version | STOCK_HUNTER_RESEARCH_DESIGN.md v1 — registry hash: |
| git commit | |
| production config_version | `d019b23500e2` (unchanged — confirm) |
| data regime | L (ledger) / H (history) |
| data fingerprint (bars n · min ts · max ts · universe rows · hash) | |
| sessions in window · train / validation / holdout boundaries (dates) · embargo | |
| universe source | sh_universe per session (L) / rebuilt from daily bars, today's asset list — delistings absent (H) |
| cost passes | slippage 5 / 10 bps · commission $0 / $0.005 |
| delay modelled | 15 min |
| variants in the registry (for the Holm correction) | 40 |
| holdout spent for this experiment? | NO / YES on <date> (unique in `holdout_spends`) |
| written_at | |

## 1. Populations in this run (counts, never pooled)

| Population | Train | Validation | Holdout (only if spent) |
|---|---|---|---|
| Candidates | | | |
| Qualified signals | | | |
| Filled paper entries | | | |
| Resolved trades (TP2 / SL / INVALIDATED_MTM / EXPIRED_MTM) | | | |
| Unfilled · ambiguous · blocked-overlap · open | | | |

## 2. Baseline B0 (filled BEFORE any variant; the ruler every variant is measured by)

Per slice, per direction. Costs: slippage 5 bps unless the row says 10.

| Slice | Dir | n resolved | win % | expectancy net R [95 % block-bootstrap] | PF (n≥20) | max DD R (n≥20) | exits TP2/SL/INV_MTM/EXP_MTM | MFE / MAE median | label |
|---|---|---|---|---|---|---|---|---|---|
| train | BUY | | | | | | | | |
| train | SELL | | | | | | | | |
| validation | BUY | | | | | | | | |
| validation | SELL | | | | | | | | |
| holdout | — | — | — | — | — | — | — | — | not spent |

B0 by family × direction (each cell with n; cells under 20 read LUCK — n<20 and CANNOT SEPARATE):

| Family | Dir | n | expectancy net R [CI] | PF | label |
|---|---|---|---|---|---|
| | | | | | |

## 3. Variant results — one block per group; one row per registered variant; nothing outside the registry

Columns are identical for every group so no variant can be dressed differently.
**Δ** = variant minus B0 on the SAME population and slice. **Kept %** = trades remaining after a filter.

### Group A — price-level reactions (12 variants)
| Variant (level · class) | Regime | Slice | Dir | n | kept % | win % | exp. net R [CI] | Δ exp. vs B0 | PF | max DD R | failed-breakout count | time-of-day cell n (4 buckets) | Holm-adj p | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| PDH · REJECTION | | | | | | | | | | | | | | |
| … (12 rows) | | | | | | | | | | | | | | |

Per-event record (appendix table, one row per event): signal ts · level · class · ATR5m · ATR1d · RVOL ·
time-of-day · regime · entry assumption · fill · stop · TP1 · TP2 · MFE R · MAE R · exit kind · gross R ·
cost R · net R.

### Group B — EMA alignment filter (4 variants; unfiltered B0 row first)
| Variant | Timeframe | Slice | Dir | n unfiltered | n kept | kept % | exp. net R unfiltered [CI] | exp. net R filtered [CI] | Δ | PF unf. / filt. | max DD unf. / filt. | gross R total unf. / filt. | Holm-adj p | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALIGNED | daily | | | | | | | | | | | | | |
| PARTIAL | daily | | | | | | | | | | | | | |
| ALIGNED | 1h | | | | | | | | | | | | | |
| PARTIAL | 1h | | | | | | | | | | | | | |

If the 200 EMA was unavailable (no backfill), the daily rows read "13/48 only — 200 unavailable".

### Group C — flags (4 variants × bull / bear, never pooled)
| Variant (pole · flag len) | Bull / Bear | Slice | n patterns | n filled | n resolved | win % | exp. net R [CI] | PF | max DD R | failed flags (n, %) | Holm-adj p | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2.0 ATR · 3–5 | bull | | | | | | | | | | | |
| … (8 rows) | | | | | | | | | | | | |

### Group D — seven scans (14 variants: pre-filter on B0, and standalone daily plan)
| Scan | Use | Slice | Dir | n selected names/day (median) | n trades | win % | exp. net R [CI] | Δ vs B0 (pre-filter only) | PF | max DD R | partial-volume rule applied? | Holm-adj p | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 Uptrend Filter | pre-filter | | | | | | | | | | | | |
| 1 Uptrend Filter | standalone | | | | | | | | | | | | |
| 2 Knocking on the Door | pre-filter | | | | | | | | | | | | |
| 2 Knocking on the Door | standalone | | | | | | | | | | | | |
| 3 Quiet Ones | pre-filter | | | | | | | | | | | | |
| 3 Quiet Ones | standalone | | | | | | | | | | | | |
| 4 Tightest Day (on 1–3) | pre-filter | | | | | | | | | | | | |
| 4 Tightest Day (on 1–3) | standalone | | | | | | | | | | | | |
| 5 Relative strength vs SPY | pre-filter | | | | | | | | | | | | |
| 5 Relative strength vs SPY | standalone | | | | | | | | | | | | |
| 6 Breakout Alarm | pre-filter | | | | | | | | | | | | |
| 6 Breakout Alarm | standalone | | | | | | | | | | | | |
| 7 Surfers | pre-filter | | | | | | | | | | | | |
| 7 Surfers | standalone | | | | | | | | | | | | |

### Group E — exit and cost hypotheses (6 variants, on B0's signals)
| Variant | Slice | Dir | n | exits TP2/SL/INV_MTM/EXP_MTM | exp. net R [CI] | Δ vs B0 | PF | max DD R | Holm-adj p | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| E1 buffer 0.5 R | | | | | | | | | | |
| E1 no invalidation | | | | | | | | | | |
| E2 R ≥ 4 × cost | | | | | | | | | | |
| E2 R ≥ 8 × cost | | | | | | | | | | |
| E3 with-trend only | | | | | | | | | | |

## 4. Cost sensitivity (every variant that reached CANDIDATE)
| Variant | slippage 5 bps · $0 | 5 bps · $0.005/sh | 10 bps · $0 | 10 bps · $0.005/sh | FRAGILE? |
|---|---|---|---|---|---|
| | | | | | |

## 5. Regime cuts (descriptive; a cell under n=20 is CANNOT SEPARATE)
| Variant | TREND-UP n / exp. | TREND-DOWN n / exp. | RANGE n / exp. | VOL-HIGH n / exp. |
|---|---|---|---|---|
| | | | | |

## 6. Selection-bias disclosure (mandatory on every run)
- Variants registered: 40 · variants run in this experiment: __ · variants that reached CANDIDATE on validation: __
- Holm correction applied across: __ tests (population × direction × variant)
- Holdout spends to date (all experiments): __ · this experiment's holdout: spent / not spent
- Definitions changed since design v1: NONE / list (each one is a new experiment id)

## 7. Verdicts (one line each; the vocabulary is INCONCLUSIVE · NO EDGE · CANDIDATE · PROMISING · ROBUST · FRAGILE)
| Group | Variant | Verdict | n (deciding cell) | one-sentence reason |
|---|---|---|---|---|
| | | | | |

## 8. What this run does NOT show (write it out)
- Survivorship (regime H): today's asset list; delisted names absent.
- Spread is an ESTIMATE by price tier; no quotes on the free plan.
- Replay fills are simulated from closed 5-minute bars; intrabar order is unknown (AMBIGUOUS rule applied).
- n in the deciding cells: __ of __ cells are under 20.
- Nothing here is a signal, an order, or an instruction to trade.
