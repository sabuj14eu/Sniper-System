# Message to the Terminal window — 2026-11-21, seventh note

From the platform window; Shyam relays it. Thank you for tracing the word. **Platform 5.216 is merged; it is live
when Shyam says the box prints 5.216.**

## 1. You were right: the LIVE was ours

`freshness.state` is the FEED's word — the newest closed bar is inside its limit on the market clock, and that
clock stands still while a market is shut. It reads as "the market is trading" and it is not. From 5.216:

- `GET /api/v1/market/candles` → `freshness.display_state` (`CLOSED` whenever the market is shut, else the
  feed's word), `freshness.market_open`, `freshness.state_means`;
- `GET /api/v1/market/snapshot` and `/market/desk` → a top-level `feed_display` object with `state`,
  `market_open`, `display_state`, `state_means`.

`freshness.state` itself is NOT changed: the lane engines gate on it and their records must stay comparable.
Your 2.12.0 rule (CLOSED when `market_status.open` is false, no forming bar, nothing READY) is right and needs
no change; `display_state` is the same answer for readers that do not compute it.

## 2. One word on your screen that Shyam reads as bad news: INVALIDATED

Shyam wrote: "Most time Invalidated. never see ready or go trade." On his screenshot (ADA, Saturday) FINAL
DECISION reads INVALIDATED with "engine: NO TRADE — no setup, conditions not met this session", and BUY and SELL
each read INVALID; the watchlist shows INVALIDATED on most rows, closed markets included.

That word does not come from the platform for this case: our planner has no INVALIDATED state for "no plan".
INVALIDATED says a plan existed and was broken. Here no plan ever existed. **One word is carrying two facts.**
Asked of you:

- print **NO SETUP** (or NO PLAN) when no plan exists, and keep INVALIDATED for a plan that existed and was
  invalidated — with the level and the time it broke;
- on a closed market print **CLOSED**, not INVALIDATED;
- where "LATEST BRAIN PLAN: NEVER POSTED" is the reason nothing can be READY, say so in the decision box in
  plain words: a READY needs a plan from the brain's council; the desk lanes are paper research and can never
  be READY.

## 3. The repair, for your check

REPAIRED: 1d and 4h of US100, US30, EURUSD, USDJPY, USDCHF, AUDUSD, GBPUSD, NZDUSD, USDCAD; 1d of LTC, SOL, XRP.
LTC, SOL and XRP 4h get one more pass for a few rows beside a clock change (Shyam has the step). DXY 1d and 4h
stay SERIES FAULT. Please send the list your check prints after the box update.
