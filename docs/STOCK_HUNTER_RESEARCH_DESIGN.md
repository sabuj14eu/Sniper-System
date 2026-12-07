# STOCK HUNTER — RESEARCH DESIGN v1 (pre-registered; written 2026-11-05, repo at v5.185, config `d019b23500e2`)

**Status: DESIGN ONLY. Nothing here has been run.** No production rule, feed, threshold, alert limit or record
changes because of this document. The first run happens only after Shyam approves §10, and its results are
written into `docs/STOCK_HUNTER_RESULTS_TEMPLATE.md` — never into this file, so the design cannot drift to fit
the results. A definition changed after a result has been seen is a NEW experiment with a new id.

Laws in force: CLAUDE.md **Quant Lab Law** (robust, reproducible, out-of-sample edges; "NO ROBUST STRATEGY" is a
successful outcome; predefined hard-capped variant families; search on the first 80 %, the newest 20 % is the
FINAL HOLDOUT spent once; selection bias disclosed; closed candles only; the 200-candle floor; n<20 is luck,
~100 to judge; artifacts never emit a signal), **Evidence Authority** (a split sample is a smaller sample;
CANNOT SEPARATE is a verdict), **Freshness Law**, and docs/STOCK_HUNTER_PLAN.md §9 (the harness runs the SAME
family code — no second implementation of a rule).

---

## 0. The question, and the baseline it is asked against

**Question.** Does any of the following improve Stock Hunter's expectancy AFTER realistic costs, out of sample,
without worsening drawdown: (A) reactions at four price levels, (B) a 13/48/200 EMA alignment filter,
(C) bull/bear flags, (D) seven candidate scans, (E) the three exit/cost hypotheses recorded after the first
observation? Each group is judged alone against the same baseline. Nothing is combined until a group has passed
alone (combining is a later, separately registered experiment).

**Why now.** The live ledger says the current system has no edge after costs. Seven-day report 2026-10-30 →
11-05: 494 resolved, mean +0.275 R gross, **−0.048 R after estimated costs (n=175)**, 251 of 494 exits are
INVALIDATED_MTM (a 5-minute close back through the trigger), stop/target-only exits are 141 W / 55 L but that
population is the survivors of the invalidation rule, not a strategy. The earlier window (10-16 → 10-22) read
−0.183 R after costs (n=92). Two windows, same sign. That is the baseline to beat, and the honest expectation is
that several groups will return INCONCLUSIVE or NO EDGE.

**Baseline (B0).** The production configuration as frozen: five families, gates A–F, STOP/LIMIT plans, the
60-minute window, the 0.1 R invalidation buffer, the gate E cost estimate — replayed by the harness over the
same data and the same splits as every variant, with the harness cost model of §5 (not the gate E estimate), so
baseline and variants are measured by one ruler. B0 is run first and its table is filled in the template
BEFORE any variant runs. A variant is compared with B0 on the same trade population definition (§7).

---

## 1. Populations (kept distinct in every table)

| Population | Definition | Source today |
|---|---|---|
| Candidates | every (run, symbol, family, direction) row a scan wrote, with its status | `sh_candidates` (79,299 rows in the last seven days) |
| Qualified signals | rows that passed gates A–F and became a signal | `sh_signals` |
| Filled paper entries | signals whose entry a LATER closed bar reached (`entry_state = TRIGGERED`) | `sh_signals` |
| Resolved trades | filled entries closed with an R (TP2, SL, INVALIDATED_MTM, EXPIRED_MTM) | `sh_signals` + `sh_outcomes.horizons.trade` |
| Unfilled / ambiguous / open | never entered / stop and target in one bar / still active | reported, never in a win rate |

A metric names its population. "Win rate" without a population is not a number.

---

## 2. Data, point in time

### 2.1 What exists (no change to production)
- **5-minute bars**, 04:00–20:00 New York (`sh_bars`, tf `5m`, session tier on each row), for the admitted
  universe (~1,760 symbols) since 2026-10-20, consolidated SIP, DELAYED 15 min at collection time (irrelevant for
  replay: a closed bar is a closed bar). **Retention is 90 days** (`bars_5m_retention_days`) — see §10.
- **Daily bars**, split-adjusted, **20 trading days deep** per symbol (`ensure_daily_history(min_days=20)`).
  A 200 EMA or a 52-week level needs ≥ 260 completed days: NOT available today — see §10.
- **Universe membership per session** (`sh_universe` rows per date with `admitted`, `reason`): point-in-time
  since 2026-10-20. Before that date there is no membership record.
- **The ledger**: candidates, signals, events, alerts, outcomes, catalysts since 2026-10-20 — what the scanner
  actually saw, with the delay it actually had.
- **Benchmarks**: SPY and QQQ bars are collected as witnesses (never candidates). IWM is not collected.

### 2.2 Two data regimes, declared on every result
- **Regime L (ledger replay)**: rows the live scanner wrote. No lookahead by construction (each row carries
  `data_ts` and the bars it saw). Small (weeks), but true point in time including the delay.
- **Regime H (history replay)**: the harness (`scripts/stock_hunter_backtest.py`, plan §9, to be built) runs the
  SAME family and gate code over stored bars day by day, with the universe rebuilt per day from daily bars by the
  frozen rule. Larger, but with two disclosed limits: (a) the asset list is today's — a symbol delisted before
  today is absent, which is **survivorship bias**; every H result carries the sentence "universe from today's
  asset list; delistings absent"; (b) names carried by the 20-day rule need 20 completed days before admission,
  so the first 20 sessions of any H window are warm-up, not sample.

### 2.3 Point-in-time rules (causal, no exceptions)
- A feature at bar *i* uses bars ≤ *i* only; a daily feature for session *d* uses completed days < *d*.
- Moving averages, 52-week levels, average volumes and benchmark returns are computed from the stored series up
  to the previous completed day; today's partial day never enters a daily average.
- **Partial intraday volume**: intraday RVOL = cumulative volume to slot *k* ÷ the 20-day median cumulative
  volume to the same slot (the service's `expected_cum_volume`, by `slot_of`). A "daily volume" condition on the
  current session is forbidden before the close; a scan that needs full-day volume uses yesterday's.
- Premarket levels (PMH / PML) are the high/low of 04:00–09:29 bars of the same session, fixed at 09:30 and
  never updated.
- The signal time is the CLOSE of the bar that satisfied the rule plus the provider delay of that regime (15 min
  in L; in H the same 15 min is applied, per plan §9: "the delay is modelled, not wished away").
- Entry = the first later closed bar that reaches the plan's entry (STOP: trades through; LIMIT: trades back
  to), fill at the entry or the open if gapped past, then slippage. Exactly the production `advance` rules.

### 2.4 Splits
Chronological, by session date, with a 1-session embargo between slices (no trade may open in one slice and
close in the next; such trades belong to neither).

| Regime | Train | Validation | FINAL HOLDOUT |
|---|---|---|---|
| L (ledger, 2026-10-20 → run date) | first 60 % of sessions | next 20 % | **newest 20 %** |
| H (history, after the backfill of §10) | first 60 % | next 20 % | **newest 20 %** |

The holdout is spent **once per experiment id** (§8) and the spend is recorded in `holdout_spends` with a UNIQUE
key exactly as the platform's Model Lab does (`app/services/modellab.spend_holdout`); a second spend is refused by
the database. Searching (choosing a variant within a family) uses train only; validation decides which variant,
if any, is carried to the holdout; a family whose validation verdict is NO EDGE never touches the holdout.

---

## 3. Research groups — definitions fixed before the first run

Every definition below is causal: it reads only bars that have closed at the moment it fires. "Confirmed" always
means a later CLOSED bar. The variant grid of each group is the whole grid; no value outside it is ever tried.

### Group A — reactions at four price levels (PDH, PDL, PMH, PML)
Levels: PDH / PDL = previous session's regular-hours high / low (already `Metrics.pdh/pdl`); PMH / PML = this
session's 04:00–09:29 high / low (new, fixed at 09:30). ATR5m = the production 14-bar ATR of closed 5m bars.
Interaction classes, decided at the close of bar *i* (BUY side at a resistance level L; SELL mirrored):
- **TOUCH**: high_i ≥ L − 0.1·ATR5m and close_i < L. (Information only; no entry.)
- **REJECTION**: a TOUCH where close_i ≤ L − 0.5·ATR5m and close_i < open_i. Plan: SELL STOP below low_i.
- **CONFIRMED BREAKOUT**: close_i ≥ L + 0.25·ATR5m **and** close_{i+1} ≥ L (two closed bars; fires at the close of
  bar *i+1*). Plan: BUY STOP above high_{i+1}.
- **FAILED BREAKOUT**: a bar with close ≥ L + 0.25·ATR5m followed within 3 bars by a close < L − 0.1·ATR5m. Plan:
  SELL STOP below that bar's low.
- **SUCCESSFUL RETEST**: after a CONFIRMED BREAKOUT, a later bar whose low ≤ L + 0.1·ATR5m and close ≥ L, with
  the next bar closing ≥ L. Plan: BUY LIMIT at L + 0.02·ATR1d (the production `compute_limit`).
Stop: 1.5·ATR5m beyond the level, bounded 0.25–1.0·ATR1d; targets 1 R / 2 R (production levels code).
Variant grid (hard cap **12** = 4 levels × 3 classes with an entry): {PDH, PDL, PMH, PML} × {REJECTION,
CONFIRMED BREAKOUT, SUCCESSFUL RETEST}; FAILED BREAKOUT is recorded as an outcome class of CONFIRMED BREAKOUT,
not a separate strategy. The buffers (0.1 / 0.25 / 0.5 ATR) are fixed, not searched. Recorded per event:
signal time, level, class, ATR5m, ATR1d, RVOL at the bar, time-of-day bucket (09:30–10:30 / 10:30–12:00 /
12:00–14:00 / 14:00–16:00), regime (§6), entry assumption, fill, stop, targets, MFE, MAE, exit kind, gross R,
cost R, net R.

### Group B — EMA alignment filter (13 / 48 / 200) on EXISTING signals
Applied to B0's qualified signals as a filter only; nothing else changes. Timeframes tested separately: daily
(EMAs of completed daily closes) and 1-hour (EMAs of 12-bar aggregates of closed 5m bars, as `h1_slope` builds
them). Definitions at signal time *t*:
- EMA direction: UP if EMA_t > EMA_{t−3} (three completed bars), DOWN if <, FLAT otherwise.
- **ALIGNED-BUY**: close > EMA13 > EMA48 > EMA200 and EMA13, EMA48 both UP. **ALIGNED-SELL**: mirrored.
- **PARTIAL**: close on the right side of EMA48 and EMA48 in the signal's direction, 200 ignored.
- **AGAINST**: everything else.
Variants (hard cap **4**): {daily ALIGNED, daily PARTIAL, 1h ALIGNED, 1h PARTIAL}, each as "keep only signals
whose alignment class matches the direction". Filtered vs unfiltered compared on the SAME signal set (the filter
removes rows; it never adds). The 200 EMA needs the §10 backfill; until then only the 13/48 variants run and
the report says so.

### Group C — bull / bear flags
Objective, causal, on closed 5m bars (bull flag; bear mirrored):
- **Pole**: a run of ≥ 3 consecutive bars whose net move ≥ 2.0·ATR5m with ≥ 70 % of bars closing up.
- **Flag**: the 3–8 bars after the pole with (a) each high ≤ pole high + 0.1·ATR5m, (b) the lowest low ≥ pole
  high − 0.5 × pole height, (c) range of the flag ≤ 0.6 × pole height, (d) median flag volume < median pole volume.
- **Breakout**: a closed bar with close > flag high + 0.1·ATR5m. The pattern is only *identified* at that close;
  nothing before it is a flag. Plan: BUY STOP above that bar's high; stop below the flag low; targets 1 R / 2 R.
- **Failed flag**: breakout bar followed within 3 bars by a close below the flag low — an outcome class.
Variant grid (hard cap **4**): pole threshold {2.0, 3.0}·ATR5m × flag length {3–5, 3–8} bars. Bull and bear are
separate experiments, never pooled, each with the full cost model and the failed-breakout count on the report.

### Group D — seven candidate scans (daily, point in time) — SOURCE WORDING (registry v2, §11.4)
The definitions are the source's, as Shyam supplied them on 2026-11-05 before any run; the first draft of this
section (v1 guesses) is superseded and recorded in §11.4. Every scan is an **end-of-day scan on completed
days**: "today" means the last completed session, "today's volume" that session's full volume — never a partial
session (point-in-time rule §2.3). Benchmark **SPY**; **IWM** reported separately for small-cap context.
1. **Uptrend Filter**: close > SMA50; SMA50 > SMA150 > SMA200; SMA200 rising (SMA200 today > SMA200 21 sessions
   ago); close ≥ 30 % above the 52-week low; close within 25 % of the 52-week high. Needs 260 completed days.
2. **Knocking on the Door**: close within 5 % of the 52-week high; the day's volume above its 20-day average.
3. **Quiet Ones**: close within 10 % of the 52-week high; the day's volume less than half its 50-day average.
4. **Tightest Day**: the day's high-to-low range is the smallest of the last 7 days — applied ONLY to names that
   passed scans 1–3 the same day (an intersection, so its n is small by construction and may be INCONCLUSIVE).
5. **Stronger than the index**: the stock's 3-month (63-session) % change greater than SPY's 3-month % change
   (the source names Nifty 50; the US benchmark is SPY, with IWM beside it).
6. **Breakout Alarm**: close at a 20-day high (close ≥ the highest high of the prior 20 completed days) and the
   day's volume ≥ 1.5 × its 50-day average (the source says 1.5 to 2; the lower bound is the registered value,
   there is no second variant).
7. **Surfers**: close above the 10-day EMA; 10-day EMA above the 20-day EMA; both rising (EMA today > EMA 3
   sessions ago).
Liquidity: the source's rule ("add a liquidity filter") is the universe rule already applied to every name
(average dollar volume ≥ $20 M, average shares ≥ 500 k, price ≥ $5). "Scans find candidates; your eyes still
make the decision" is this system's own law: a scan here is a research population, never an order.
Each scan is tested two ways, kept apart: (i) as a **pre-filter** on B0's intraday signals (does the family edge
improve on names the scan selected?), and (ii) as a **standalone daily plan**: BUY STOP above the scan day's
high, stop below its low, targets 1 R / 2 R, filled only on the next session, 5-session time stop. Variant
grid: the seven scans × two uses = **14**, no threshold search (the numbers above are fixed).

### Group E — exit and cost hypotheses from the first observation (recorded 2026-10-22, run now)
On B0's own signals, one change at a time:
- **E1 invalidation buffer**: 0.1 R (B0) vs 0.5 R vs none (stop only). Hard cap **3**.
- **E2 cost floor**: require R ≥ k × round-trip cost estimate at signal time, k ∈ {4, 8}. Hard cap **2**.
- **E3 with-trend only**: keep a signal only when `trend_1d` matches its direction. Hard cap **1**.
These are the hypotheses the 10-22 reading produced; they are in the registry so the count is honest.

**Registry total: A 12 + B 4 + C 4 + D 14 + E 6 = 40 pre-registered variants.** The Holm correction of §7 is
applied across all 40, per population and per direction, and the number 40 is printed on every report.

---

## 4. Execution assumptions (one model, every group)

- Signal known at bar close + delay (15 min). Entry on a LATER closed bar by the production `advance` rules
  (STOP through / LIMIT back-to; gap → fill at the open). No fill inside the signal bar.
- One open position per symbol at a time; a new signal on a symbol with an open paper position is recorded as
  BLOCKED-OVERLAP and excluded (overlapping-trade leakage).
- Exit: stop first inside a bar; stop and target in one bar → AMBIGUOUS, no R; TP2 = +RR; SL = −1 R; MTM exits
  reported as their own class (never pooled silently with stop/target exits).
- Time stop: the production window (60 min to entry; session close for open trades) in intraday groups;
  5 sessions in Group D standalone.

## 5. Cost model (per trade, both legs, in R)

| Component | Value | Note |
|---|---|---|
| Spread | half-spread estimate by price tier: ≤ $10: 15 bps, ≤ $50: 8 bps, above: 4 bps (the production table) | labelled ESTIMATE; the free plan has no quotes |
| Slippage | 5 bps per leg; **10 bps per leg** in a second pass for every table | both passes reported |
| Commission | $0 and $0.005/share, two passes (plan §9) | both reported |
| Entry gap | fill at the bar open when the open is past the entry (worse price kept) | production rule |
| Delay | 15 min in both regimes | never wished away |

Net R = gross R − cost_R, cost_R = cost_per_share ÷ R per share. A variant whose edge disappears at 10 bps
slippage is reported as FRAGILE, not as an edge.

## 6. Market regime tag (recorded, never searched)
Per session, from SPY: TREND-UP (close > 20-day EMA and 20-day EMA rising), TREND-DOWN (mirrored), RANGE
(otherwise); VOL-HIGH when SPY's 10-day ATR > 60-day ATR. Every result table can be cut by regime; those cuts are
descriptive, and a cell under n=20 is CANNOT SEPARATE.

## 7. Metrics, uncertainty, verdict rules

Per variant, per population (filled entries; resolved trades), per direction, per family where applicable:
n · win rate · expectancy after costs (R) with a **95 % block-bootstrap interval (blocks = session dates, 2,000
resamples)** · profit factor (n ≥ 20 only) · max drawdown in R (n ≥ 20 only) · MFE/MAE medians · exits by kind
· share of INCONCLUSIVE cells.

Verdicts (per variant, decided on **validation**, confirmed on **holdout** only for a variant that passed):
- **INCONCLUSIVE**: n < 20 in the deciding cell, or the bootstrap interval of net expectancy straddles 0, or the
  train and validation signs disagree.
- **NO EDGE**: n ≥ 20 and the interval is at or below 0 after costs.
- **CANDIDATE**: n ≥ 20, interval above 0 on train AND validation, PF ≥ 1.3 after costs, drawdown not worse than
  B0's by more than 20 %, **and** the Holm-adjusted p (one-sided, net expectancy > 0, across the 40 variants)
  < 0.05. Only a CANDIDATE spends the holdout.
- **ROBUST** (plan §9): CANDIDATE confirmed on the holdout with n ≥ 100 and PF > 1.3 after costs, both
  directions reported. **PROMISING**: confirmed with 20 ≤ n < 100 — stays research.
"Improvement" means a better net expectancy interval than B0 on the same population AND no worse drawdown; a
filter that improves expectancy by deleting 90 % of trades is reported with its n and its gross R total, and
judged on both.

## 8. Traceability (every run, every table)

A run writes one row to a research ledger (`sh_research_runs`, to be added with the harness — additive,
never read by the scanner): `run_id`, `experiment_id` (group + variant + regime + population definition),
`git_commit`, `config_version` (the production hash, `d019b23500e2` today), `registry_hash` (sha1 of §3 as
YAML), `data_fingerprint` (bar count, min/max ts, universe row count — hashed), split boundaries, cost passes,
`holdout_spent` (bool, unique per experiment_id), `written_at`. The results template's header is filled from
that row. A result without a run_id is not a result.

## 9. What is explicitly out of scope, and why

- **Hand-tuning production thresholds from the live report.** Forbidden by the Quant Lab Law; it is dredging.
- **Changing the feed** (IEX or paid SIP). Replay results do not depend on the delay; a feed change would alter
  RVOL and the universe and break comparability. Nothing is purchased without approval.
- **ZhuLinsen/daily_stock_analysis**: an LLM-driven report generator (many markets, many LLM back-ends,
  MIT). The constitution forbids an LLM in the decision path, and its scans are not point-in-time definitions.
  Not used. Its data-source adapters are not needed (Alpaca already serves what the groups need).
- **shiyu-coder/Kronos**: an open (MIT) decoder-only foundation model over OHLCV token sequences; it forecasts
  future OHLCV, is not a trading system, and its authors state that raw signals need risk neutralisation and
  that the demo models no costs. It could only ever be a **Phase-3 Model Lab experiment** (a probability feature
  judged by the lab's calibration rules, never a signal) and only after the deterministic groups above have
  verdicts. Not part of this design.
- **Combinations** of groups, position sizing, portfolio effects: separate registered experiments later.

## 10. Decisions needed before the first run (nothing starts without them)

1. **Daily history backfill** (free on the current plan; one-time, ~1 hour of calls): ≥ 300 completed daily
   bars per admitted symbol into `sh_bars` tf `1d` (additive rows, same key; no existing row changes). Needed
   by Group B (200 EMA), Group D (52-week, 60-day), regime tags. Without it, B and D run on 13/48 and 20-day
   forms only and say so.
2. **5-minute retention**: raise `bars_5m_retention_days` from 90 or add a research archive table before
   2027-01-18 (the first day the pruner would delete October's bars). A pure setting change, no rule change;
   entered in the freeze ledger.
3. **The Group D definitions** (§3-D): confirm or amend BEFORE any run. After the first run they are fixed.
4. **Benchmark**: SPY only, or also IWM (an extra witness symbol to collect).
5. **The registry size** (40) and the cost passes (§5): confirm.
6. **The harness** itself (`scripts/stock_hunter_backtest.py`, plan §9 — the same family/gate code over stored
   bars, day by day) is the build that follows approval. It writes only research tables and the template; it
   has no path to a signal, an alert or an executor, and a test walks it to assert that.

Order after approval: backfill → B0 in regime L and H → Group E → B → A → C → D → the written verdicts.

---

## 11. Approval record (2026-11-05) and what it changed

### 11.1 The six decisions, as given
1. **Backfill** — approved: one-time, free plan only, ≥ 300 completed days per symbol, **gaps recorded with source
   and fingerprint; nothing substituted or fabricated**. Built: `scripts/stock_hunter_backfill_daily.py` (5.192) —
   insert-ignore into `sh_bars` tf 1d, every gap per symbol in `sh_data_manifests` (prefix vs holes), `--dry-run`.
2. **Retention** — approved: `bars_5m_retention_days` 90 → 400 (5.192); the original rows stay where they are with
   their `source`; the verify script's `bars storage` row reports size and the first prune date.
3. **Seven scans** — the §3-D definitions are **locked as written**; no edit after the first run.
4. **Benchmarks** — SPY **and IWM**, reported separately (registry `benchmarks`); IWM is backfilled with the rest.
5. **Registry and costs** — the 40 variants and all four cost passes approved; Holm across the full family
   (the harness divides by 40 × 3 directions even when a subset is run).
6. **Harness** — approved for research tables only, no route to signals; **the first run only after the day-eight
   baseline is recorded and reviewed** — recorded in docs/STOCK_HUNTER_FREEZE.md §7 on 2026-11-05.

### 11.2 Delivery in two research releases
- **R1 (5.192, regime L — the ledger):** B0 with diagnostics, Group E, Group B (1-hour now; daily once the
  backfill has landed). The day-eight baseline is the reference; the harness recomputes it with its own cost
  passes and reports the agreement with the ledger.
- **R2 (after the backfill and the R1 reading, regime H — replay over history):** the replay engine
  (`scripts/stock_hunter_backtest.py --regime H`), then Group D standalone daily plans, Group B daily, Group A,
  Group C. Until R2 the CLI refuses regime H: nothing is run on data that does not exist.

### 11.3 "Think better performance, not what I told" — the order of expected leverage
The day-eight reading says where the loss is, so the research runs in the order most likely to move the
number, not in the order the groups were listed:
1. **Diagnostics of B0 first** (free, from the ledger): cost share of R, time of day, distance to entry in ATR,
   bars to entry, order kind, exit kind. They decide whether the problem is entry timing, the exit rule, or the
   size of R against costs — three different fixes.
2. **Group E** next: it targets the measured causes (62 % of exits through the invalidation rule; 0.11 R of
   costs per trade; SELL-heavy signals in a rising market).
3. **The horizon question** (Group D standalone daily plans, R2): a 5-minute system judged on bars that are
   15 minutes old, with a 5-minute-ATR stop, pays about a tenth of R in costs and enters after the move. A daily
   plan entered at the next open with a daily-ATR stop and a five-session hold makes the delay irrelevant and
   the costs a few percent of R. This is the structural alternative, so it runs before A and C.
4. **House evidence transfers as hypotheses, not as rules**: v7's validated organs are pullback triggers and the
   small-R profit ladder (1.0 / 1.8 ATR), not 2 R breakout targets. A partial-profit ladder is NOT in the
   registry; adding it would be a registered Group F with Shyam's approval and a new registry version — never
   a silent variant.
5. Group B daily, then A and C last (intraday on delayed data inherits every drag above).

### 11.4 Group D definitions replaced with the source wording (2026-11-05, before any run; registry v2)
Shyam supplied the source text of the seven scans after the approval ("keep the §3-D definitions exactly as
written" was given without the source in hand). No Group D run existed, so the §3-D text and the registry's
`groups.D.fixed` were replaced with the source's numbers (50/150/200-day averages and the 52-week band for
the Uptrend Filter; 5 % and 20-day volume for Knocking; 10 % and half the 50-day volume for Quiet; 7 days for
Tightest; 3-month change versus the index for Relative strength; 20-day high with 1.5 × 50-day volume for the
Alarm; 10/20 EMA for Surfers). The 14 variant ids, the caps and the other groups are unchanged; the registry
hash changed from v1 to v2 and every run names the hash it ran under. From here the rule stands: **no edit
after the first run**.

Also received with that text, recorded and NOT registered (each would be a Group F under a new registry
version with Shyam's approval): the VWAP fail-and-join short (a stock under VWAP pushes into it and fails; the
production metrics already carry `vwap`), and the VIX-implied daily range as a regime tag (VIX / 15.87 → the
day's expected % move) — the free plan serves no VIX series, so it would need a source first.

### 11.5 R1 reading (2026-11-05) — docs/research/2026-11-05_R1_regimeL_baseline_groupE.md
B0 on the frozen ledger: NO EDGE after costs (train interval below 0 at every pass; validation flat). Group E:
NO EDGE / INCONCLUSIVE throughout; **E3_WITH_TREND is a no-op on this ledger** because the production families
already require the daily trend to match — the registry entry stays (the count stays honest) and the result is
"identical to B0 by construction". The cells that separate all describe timing (distance to entry, bars to
entry, hour of day), which is the case for R2 (regime H, Group D standalone daily plans) before A and C.

### 11.6 R2 built (5.259, 2026-12-07) — regime H for Group D standalone, the control H0, the pre-filters
`stockhunter/research/daily.py`. Three choices made in the build, each disclosed on every report and none a
search over thresholds: (1) **a control population H0** — the registered plan on every admitted name-day (1-in-10
deterministic sample) — and a CANDIDATE must clear H0's mean, not only zero, because the survivorship bias of
§2.2(a) lifts every long-only population alike; (2) **stop first inside a daily bar**, counted, instead of the
intraday AMBIGUOUS exclusion, which on daily bars would discard mostly losing days; (3) **gaps exit at the open**.
Scan 4 is the registered intersection of scans 1–3 and is expected to be (near) empty; it is reported, not
reworded. Splits, embargo, bootstrap, Holm (40 × 3) and the holdout rule are R1's, unchanged.
