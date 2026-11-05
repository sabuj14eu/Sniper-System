# STOCK HUNTER research — R1 reading: B0 baseline + Group E, regime L (2026-11-05)

Filled from Shyam's pastes of the runs below (docs/STOCK_HUNTER_RESULTS_TEMPLATE.md, one copy per run; the full
cell tables are in `sh_research_runs` on the box — this file carries what decides). **Nothing here is a signal,
an order or an instruction to trade. No edge is claimed.**

## 0. Traceability

| Field | Value |
|---|---|
| run ids | B0: `rs-20261105-200225-2846f4` (s5_c0) · `-200244-05568c` (s5_c05) · `-200300-3c9f77` (s10_c0) · `-200317-cd4d82` (s10_c05) — Group E: `rs-20261105-200347-d3d8f2` · `-200404-67fdfb` · `-200421-d1e36f` · `-200437-149a8a` |
| code | app version **5.192** = merge `bf9c39b` of PR #88 on the box's branch `claude/quirky-davinci-8wvfxd` (the container has no .git; the version is the identity) |
| production config_version | `d019b23500e2` — unchanged |
| registry | research-v1 **v2**, hash `03fc9c259950`, 40 variants |
| data fingerprint | `a8c3e984c4fa` · 5m bars 4,338,131 (2026-09-22 → 2026-11-05 19:40Z) · 1d bars 682,850 (after the backfill, manifest `bf1d-20261105-191608`, fingerprint `bf760fd83d49`: 1,786 symbols, 404,659 bars inserted, 1,729 complete, 57 prefix-only, 0 holes, 0 fabricated) · signals 1,816 · universe rows 175,638 |
| window · splits · embargo | `--from 2026-10-22` → 11 sessions · train 2026-10-22 → 10-29 (6) · validation 11-02 → 11-03 (2) · holdout 11-05 (1, not spent) · embargo 1 session |
| regime | L — the live ledger, true point in time, 15-minute delay included |
| cost passes | all four (s5_c0 · s5_c05 · s10_c0 · s10_c05) |
| holdout spent | none |
| replay integrity | the simulator agrees with the ledger on **956 of 956** judged signals |

## 1. Populations (whole window, non-synthetic)

qualified 1,665 · filled 1,052 · resolved 973 · ambiguous 20 · open 59 · unfilled 612 · waiting 1

## 2. B0 — the baseline (resolved trades, net of costs)

| Pass | Slice | Dir | n | win % | mean net R [95 % block-bootstrap] | PF | max DD R | label |
|---|---|---|---|---|---|---|---|---|
| s5_c0 | train | ALL | 397 | 24.4 | **−0.086 [−0.167, −0.017]** | 0.81 | −51.1 | SAMPLE OK |
| s5_c0 | train | BUY | 127 | 22.8 | −0.097 [−0.314, 0.060] | 0.80 | −14.8 | SAMPLE OK |
| s5_c0 | train | SELL | 270 | 25.2 | −0.081 [−0.217, −0.008] | 0.82 | −37.0 | SAMPLE OK |
| s5_c0 | validation | ALL | 166 | 31.9 | +0.015 [−0.175, 0.088] | 1.03 | −17.3 | SAMPLE OK |
| s5_c0 | validation | BUY | 121 | 33.9 | +0.111 [−0.232, 0.257] | 1.26 | −10.6 | SAMPLE OK |
| s5_c0 | validation | SELL | 45 | 26.7 | −0.244 [−0.322, 0.029] | 0.49 | −13.7 | EARLY |
| s10_c05 | train | ALL | 397 | 24.2 | −0.178 [−0.262, −0.111] | 0.66 | −80.9 | SAMPLE OK |
| s10_c05 | validation | ALL | 166 | 31.3 | −0.077 [−0.266, −0.005] | 0.85 | −23.2 | SAMPLE OK |

Gross mean +0.059 R on every pass; cost per trade 0.116 R (s5_c0) → 0.133 → 0.190 → 0.208 R (s10_c05). **The
system earns about its own costs and loses the rest.** Exits (s5_c0, train + validation): INVALIDATED_MTM 333
(mean −0.52 R, −175 R in total) · TP2 104 (+1.88, +195 R) · SL 69 (−1.12, −78 R) · EXPIRED_MTM 57 (+0.44, +25 R).

## 3. Where B0's result comes from (descriptive, s5_c0; a cell under n=20 is CANNOT SEPARATE)

| Cut | Cell | n | mean net R [CI] | note |
|---|---|---|---|---|
| time of day | 09:30–10:30 | 167 | +0.044 [−0.111, 0.147] | the only non-negative hour |
| | 10:30–12:00 | 247 | −0.111 [−0.249, 0.022] | |
| | 12:00–14:00 | 96 | +0.027 [−0.129, 0.222] | |
| | 14:00–16:00 | 53 | −0.269 [−0.443, 0.006] | |
| distance to entry (ATR5m) | < 0.10 | 36 | +0.047 [−0.348, 0.347] | |
| | 0.10–0.25 | 238 | −0.015 [−0.191, 0.091] | |
| | **0.25–0.50** | **221** | **−0.153 [−0.236, −0.098]** | **the one cell whose whole interval is below 0** |
| | ≥ 0.50 | 68 | +0.055 [−0.158, 0.287] | |
| bars to entry | next bar | 471 | −0.036 [−0.146, 0.040] | 84 % of entries |
| | **1–2 bars** | **72** | **−0.245 [−0.505, −0.085]** | a plan that needs a second push loses |
| | 3–6 / > 6 bars | 14 / 6 | — | LUCK |
| family × direction | VOLATILITY_EXPANSION BUY | 205 | +0.025 [−0.317, 0.241] | |
| | VOLATILITY_EXPANSION SELL | 238 | −0.112 [−0.324, −0.017] | |
| | PULLBACK_RETEST BUY | 36 | −0.161 [−0.327, 0.018] | |
| | PULLBACK_RETEST SELL | 69 | −0.051 [−0.133, 0.122] | |
| | the other three families | 2–6 | — | LUCK |
| order kind | LIMIT | 105 | −0.089 [−0.163, 0.021] | |
| | STOP | 458 | −0.049 [−0.180, 0.043] | |

## 4. Group E — verdicts (validation; Holm across the registry; the deciding sentence)

| Variant | kept % (s5_c0) | train ALL | validation ALL | Δ vs B0 (val.) | Holm p | verdict | why |
|---|---|---|---|---|---|---|---|
| E1_BUFFER_0_1 | 100 | −0.086 | +0.015 | 0 | 1.0 | INCONCLUSIVE | identical to B0 by registration; train/validation disagree in sign |
| E1_BUFFER_0_5 | 100 | −0.082 | +0.008 [−0.004, 0.038] | −0.007 | 1.0 | INCONCLUSIVE / NO EDGE (other passes) | win rate 24 → 35 % but the mean does not move: the invalidated trades go on to lose at the stop about as often as they win |
| E1_NO_INVALIDATION | 100 | −0.048 | −0.057 [−0.069, −0.027] | −0.072 | 1.0 | **NO EDGE** | removing the rule makes validation worse; interval below 0 |
| E2_COST_FLOOR_4 | 100 (s5_c0) → 67 (s10_c05) | −0.086 | +0.015 | 0 / +0.024 | 1.0 | INCONCLUSIVE / NO EDGE | at the light pass gate E already enforces it |
| E2_COST_FLOOR_8 | 56 (s5_c0) → 16 (s10_c05) | −0.105 | +0.061 [−0.215, 0.160] (n=91); BUY +0.166 (n=72) | +0.046 / +0.113 | 1.0 | INCONCLUSIVE | the only positive validation delta on every pass, but train disagrees in sign and n shrinks to 30 at the heavy pass |
| E3_WITH_TREND | **100** | = B0 | = B0 | 0 | 1.0 | INCONCLUSIVE (no-op) | **every qualified signal is already with-trend**: the production families require `trend_1d` to match (EMA20 vs EMA50) — the variant cannot act on this ledger; recorded, not edited |

## 4b. Group B — EMA alignment filter on B0's signals (run `rs-20261105-201951-3e6a96`, s5_c0, fingerprint `12885539960e`)

| Variant | kept % | train ALL (n) | validation ALL (n) | Δ vs B0 (val.) | verdict | why |
|---|---|---|---|---|---|---|
| B_DAILY_ALIGNED | 32 | +0.012 (121) | −0.164 [−0.333, 0.005] (50) | −0.179 | INCONCLUSIVE | train and validation disagree in sign; BUY train +0.152 (n=59, EARLY) turns −0.104 on validation |
| B_DAILY_PARTIAL | 80 | −0.086 (324) | −0.031 [−0.155, 0.038] (124) | −0.046 | NO EDGE | removing the 340 AGAINST rows leaves the mean where it was |
| B_H1_ALIGNED | **0** | — | — | — | INCONCLUSIVE | the 200-hour series was available (excluded: PARTIAL 1,135, AGAINST 480, no UNAVAILABLE) but **no signal was ever fully aligned on the 1-hour frame** — a volatility expansion fires where the fast averages have not yet lined up |
| B_H1_PARTIAL | 67 | −0.012 (271) | −0.001 [−0.167, 0.102] (110) | −0.016 | NO EDGE | interval straddles 0 |

Reading: trend alignment on the daily or hourly frame does not turn these entries into an edge; the best cell
(daily ALIGNED BUY on train) is EARLY and reverses on validation. A filter that keeps a third of the trades for
a mean of +0.01 R is not an improvement. Group B is closed on this ledger: NO EDGE / INCONCLUSIVE.

## 5. The reading (what the numbers say, and what they do not)

1. **B0 has no edge after costs on frozen code.** Train is negative with the whole interval below zero at every
   pass; validation is flat at the light pass and negative at the heavy ones. This agrees with the day-eight
   reading (−0.114 R, n=285) and the two later windows.
2. **The loss is structural, not a rule.** Gross +0.06 R against 0.12–0.21 R of costs. The invalidation rule is
   neutral (E1 moves the win rate, not the mean); removing it is worse. The with-trend filter is already in
   force. A cost floor helps in the direction one would expect but cannot be separated from noise at this n.
3. **Three cells do separate, and they all describe timing:** entries 0.25–0.50 ATR away (n=221, −0.15 R, CI below
   0), entries that fill one or two bars after the plan (n=72, −0.25 R, CI below 0), and the hours after 10:30.
   A five-minute setup judged on bars that are already 15 minutes old enters after the move; the later the
   fill, the worse. That is the horizon problem the design's §11.3 named, now with numbers.
4. **Not decided:** anything by family (every family cell except VOLATILITY_EXPANSION is EARLY or LUCK), the
   first-hour cell (interval straddles 0), the cost floor. Eleven sessions is a thin ledger; the holdout is one
   session and stays sealed.

## 6. What follows (research order by expected leverage, design §11.3)

- **Group B daily** can run now (300 completed days per symbol since the backfill); the 1-hour variants will
  read UNAVAILABLE for ALIGNED (200 hourly closes need ~31 sessions of 5m bars) and run for PARTIAL.
- **R2 — the replay engine (regime H)** for Group D standalone daily plans: entry at the next open, a daily-ATR
  stop, five-session hold, where the 15-minute delay and the 5-minute costs stop mattering. This is the test
  the three timing cells point at. Then A and C.
- No production rule moves on this reading. The ledger keeps growing one session a day.
