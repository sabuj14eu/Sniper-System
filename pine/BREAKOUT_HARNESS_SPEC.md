# BREAKOUT ENGINE — HARNESS SPEC (D7 + D9 → FEATURE_BREAKOUT)

**Date: 2026-08-02 · Trigger: live US100 runaway rally — v18 produced 0 signals
and 0 pending fills, by design (pullback-only engines + dark breakout flag),
while the Structural Brain displayed the BUY STOP trigger all day.**
Rule unchanged: evidence before Pine. The engine that skipped this rule lost
60R. This spec defines the evidence.

## What already exists in v18.12 (do not rebuild)
Regime: `trendDayOK` (H1+H4 agree + ADX strong), `atrExpand`, `volLevel`,
`struct` state machine (payload field live). Levels: `buyStopE`/`sellStopE`
breakout triggers (live during range formation since v18.9/P2). Rails:
whitelist, DXY squelch, news policy input, freeze-on-arm pattern, close-side
validity checks, per-direction IDs. Flag reserved: `FEATURE_BREAKOUT=false`.
**Missing: only the validated fire rule.** That is what the harness decides.

## Experiment definition
- **Universe / TF:** US100, XAUUSD, XAGUSD, BTC, EURUSD · 15m · full 2026 data,
  split in-sample (Jan–May) / out-of-sample (Jun–Aug).
- **Trigger candidates (D7):** close crosses and HOLDS above the session
  anchor high — Asia high during London, London high during NY, PDH anytime.
  Entry = stop at anchor + 0.1 ATR. Regime filter ON: trendDayOK-lite
  (H1+H4 same side, ADX ≥ 25). One fire per anchor per day.
- **Trap filters to A/B (D9):** (a) none · (b) skip if any of the last N bars
  closed back inside the range after a prior break (sweep-and-reject) ·
  (c) breakout-retest: fire only when the broken level is retested and holds.
- **Exit variants:** baseline session ladder · fixed 1.8R · 2.0×ATR trail
  (trail EXECUTED IN v7, not Pine — Pine may only append a `trail_atr` hint).
- **Metrics & gate:** n ≥ 100 per variant out-of-sample. The engine trades
  DIFFERENT days than the pullback baseline, so the gate is: additive PF ≥ 1.3
  on its own trades AND no increase in account-level max drawdown when stacked
  on the baseline, AND day-type coverage (how many runaway days caught vs
  chopped-range false fires — D8's atypical-day stats reuse this table).

## If (and only if) validated
Wire `FEATURE_BREAKOUT` to the ALREADY-DISPLAYED stop triggers: new payload
`type:"BREAKOUT"` (append-only value), same rails as every engine (whitelist,
squelch, news input, freeze-on-arm, close must be on the correct side of a STOP
trigger = close > buy trigger at fire), council judges, no fast lane, counts in
`trades_today`. Trailing lives in v7 position management.

## Rejected from the pasted external suggestion (2026-08-02, triaged)
- Its "previous session high" actually computes a RUNNING today-high including
  the current bar → fires on nearly every new-high bar in a trend; no trap
  filter, no cooldown — the naive breakout D9 exists to prevent.
- `activeBuyEntry` reassigned every bar = moving-target entry (the anti-pattern
  removed by v18.11 freeze-on-arm).
- ATR trailing inside the indicator: position management is the v7 executor's
  job; Pine sends the birth certificate, not the whole life.
- Pine v5 — the system is v6.
Concept accepted (regime → breakout trap → trail); implementation rejected.

## Zero-code lever available immediately (user's explicit knob)
`Location Gate → Market mode = TREND` unlocks the EMA20 trend-pullback lane
(bypasses the chase guard by design) — catches shallow EMA20 tags on strong
days. The BUY/SELL STOP rows remain the hand-trade levels on expansion days.
