# READ-ONLY AUDIT — market state, volatility regime and movement quality
*Platform v5.80, 2026-09-22. What exists, what can be composed from it, what must not be built. Nothing changed by this document.*

Shyam's brief: 2026 gold moves in a higher-volatility environment where
stops, unwinding and forced liquidation amplify moves; a technically valid
A/A+ setup can appear AFTER the move and be late. Make SignalMesh
intelligent about MARKET STATE, not by adding indicators, and measure it
independently of Pine so the two can be compared. Pipeline to review:
LIVE MARKET STATE → STRUCTURE → VOLATILITY REGIME → IMPULSE / MOVEMENT
QUALITY → EVIDENCE → TRADE PLAN.

## 1. What SignalMesh already has (measured, deterministic, closed bars)

| need | exists | where | note |
|---|---|---|---|
| ATR | yes | `scanner.atr(candles, 14)` — SIMPLE mean of true range; vintage bar disclosed on the desk | Pine uses Wilder/RMA; the mirror's `methodology` block already names the difference |
| realised volatility | **no** | — | std of log returns over N closed bars is one function over stored candles |
| candle range statistics | partial | `scanner.compression(candles, 20)` (range contraction ratio); ATR per TF in the fact pack | no range PERCENTILE against the asset's own history |
| displacement / impulse | partial | `news_scenarios`: `impulse_atr` = max excursion after an event ÷ ATR, with HOT / SOFT thresholds; `event_reaction`: magnitude per event; `mgmt`: `max_r` / `min_r` excursions per position | measured around EVENTS and POSITIONS only, never as a standing property of the market |
| regime detection | two meanings of one word | `scanner.regime_of(bias)` → BULL TREND / BEAR TREND / RANGE (a BIAS word); `adaptive_profile.news_regime` → EVENT / PRE-EVENT / POST-NEWS / NORMAL (a CALENDAR word) | **"regime" already carries two facts; a volatility regime must be a third, named vocabulary** |
| liquidity / session | yes | `market_time.SESSIONS`, `exchange_clock`, `session_window` (NY pre-range), `spread_history` (regular vs after-hours), `feed_diag` | spread is per bar from the reporter; no depth, no tick |
| structure breaks | yes | `structure.classify` (HH/HL, LH/LL, MIXED, UNKNOWN; swing 3), `structure_ema` reconciliation per TF | closed-bar swings only |
| sweeps | partial | `session_state` (ny-v2): BREAKOUT_DEVELOPING → CONFIRMED (CONFIRM_CLOSES) → RETEST (≤ 0.5 ATR) → BACK_IN_RANGE / BREAKOUT_FAILED — a level-penetration-and-failure machine for the NY range | one range, one session; not generalised to any level |
| reversals | partial | the same machine's FAILED / BACK_IN_RANGE; `mgmt` excursion reversal on open positions | no standalone rejection reading on a bar |
| evidence counting | yes | Evidence Lab (n, expectancy, floors, contamination), `sample_verdict` (n<20 luck), hit check cells, soak board | cuts by symbol, lane, side, session, status — **not by volatility state** |
| asset-specific behaviour | yes | per-symbol candles, ATR, spread tiers, retired list, `market_status` (24/7 vs 24/5), evidence per asset | no per-asset baseline of "normal" range |
| existing risk gates (platform) | yes | planner: DATA (fresh candles), NEWS (HIGH window), BRAIN_PLAN, APPROVED, LEVELS, PLAN_FRESH (12 h), BIAS_CONFLICT | the planner renders a confirmed brain plan; it gates on freshness, news, staleness, conflict — never on volatility |
| bot-side gates | yes (theirs) | v7 asset gate + cell bench (P8), BenchGate on v18 (P9), NEWS01, risk 0.3 %/trade, guard tiers | refuse more, never less |

Conclusion of the inventory: **every input the brief names exists as
closed-bar data; what is missing is one read model that turns them into
a standing MARKET STATE with disclosed, per-asset, percentile-based
thresholds, and the evidence cut by that state.** No new indicator is
needed to say NORMAL / HIGH / EXTREME.

## 2. What can be composed, deterministically, from stored candles

All on closed bars, per symbol, per TF (15m for the state, 1h for confirmation), with the asset's OWN trailing window (e.g. 60 days of 15m bars) as the baseline. Thresholds are PERCENTILE RANKS of that baseline, disclosed on every render — never a hand-picked "HIGH".

- **ATR ratio** = ATR(14) ÷ ATR(100) on the same TF. Percentile of the current ratio within the baseline.
- **Range percentile** = the last closed bar's true range as a percentile of the baseline's bars; and the max range of the last 4 bars.
- **Realised volatility** = std of 15m log returns over 32 bars, as a percentile of the baseline.
- **Displacement** = |close − close 8 bars ago| ÷ ATR(14), and the same over 20 bars. "Rapid displacement" = displacement ≥ p97 of the baseline.
- **Level penetration** = how many of the last 20 bars closed beyond the prior 20-bar high/low (a generalisation of ny-v2's break count, on the trailing range instead of the NY pre-range).
- **Rejection after displacement** = after a bar whose range ≥ p97, the next 1–3 closes retrace ≥ 50 % of that bar (the shape of a stop cascade that failed).
- **Extending vs reverting** = sign of displacement(8) vs displacement(20) and the position of the close within the 20-bar range.
- **Structure actually changed?** = `structure.classify` on the bars before and after the impulse; a change of state on 1h is a structure change, a 15m flip alone is not.
- **Setup AFTER the move** = for a print, bars since the last p97 displacement bar and the entry's distance from that impulse's extreme in ATR. A PB print whose entry sits < 1 ATR from an impulse extreme that happened < 8 bars ago is LATE by definition, and that is a measurable label on every print in the hit check.

Three states, by percentile of the asset's own baseline (the numbers are the proposal, to be set once and logged):
- **NORMAL** — ATR ratio, range and realised vol all below p80.
- **HIGH VOLATILITY** — any of the three at or above p80, or displacement(8) ≥ p90.
- **EXTREME / DISPLACEMENT** — range or displacement at or above p97, with level penetration ≥ 3 of 20 or a rejection after displacement. In this state a large candle is NOT read as a fresh trend: the state says "impulse, quality unknown" until the 1h structure confirms.

Every render carries: symbol, TF, baseline window and its bar count, each raw number, its percentile, the rule version (`market-state-v1`), the vintage bar, and freshness on the market clock. UNKNOWN when the baseline has fewer than 200 bars or the bars are stale.

## 3. Comparing against Pine, independently
Pine sends entry / SL / TP per print. For the PULLBACK family the stop is 1.5 × ATR by design, so `|entry − sl| ÷ 1.5` is Pine's ATR on its bar, and the platform's simple-mean ATR(14) on the same closed bar is the independent read. The ratio of the two, per print, is a standing cross-check of the sensor (Wilder vs simple is a known, bounded difference; a large drift is a fault). The volatility state computed here is Pine-free and can be set beside every Pine print in the hit check.

## 4. Where the state enters, and where it must not
- **Enters:** the fact pack (one more section, rendered on the desk beside ATR), the hit check and the Evidence Lab as a CUT (NORMAL / HIGH / EXTREME × family × side), each print's LATE flag, the alignment card as CONTEXT (never counted), the market mirror API for the AI Helper.
- **Must not enter now:** `planner.build_plan`, `decision_snapshot.decision`, any lane's levels, Pine, MT5. A volatility gate is a threshold; it may exist only as a NEW versioned engine on the bot side after the evidence cut shows, with n ≥ 100 per cell and two populations agreeing, that EXTREME-state prints lose. That is the Evidence Law's route and the only one.

## 5. Read-only findings while auditing
1. "Regime" already means two things (bias regime, news regime). A third meaning needs its own word: **VOLATILITY STATE**.
2. Impulse is measured only around events and positions; the market has no standing displacement reading.
3. The evidence tables cannot yet be cut by volatility state, so the brief's claim ("setups after the move are late and lose") is currently unfalsifiable on this platform. Making it falsifiable is the whole of the first build.
4. The NY breakout machine is the right pattern (closed bars, ATR-scaled tolerances, named phases, no stored story) and should be generalised rather than paralleled.

## 6. Proposed build order (after Shyam's go; one organ each; no gate)
1. `services/market_state.py` — the read model of §2 with percentile baselines; fact-pack section; desk render; tests on synthetic candle series (a normal series reads NORMAL, an injected p99 bar reads EXTREME, a stale series reads UNKNOWN).
2. Hit check and Evidence Lab cut by state; LATE flag per print; Pine-ATR cross-check column.
3. Thirty days of cuts, then the reading: does EXTREME × PB lose? Two populations. Only then a bot-side proposal.

## 7. Do-not list (verbatim from the brief, kept)
No LLM live decisions · no keyword BUY/SELL · no subjective confidence · no arbitrary HIGH/MEDIUM/LOW (percentiles of the asset's own history, disclosed) · no indicators for their own sake · no automatic execution · MT5 authority unchanged · Pine frozen.
