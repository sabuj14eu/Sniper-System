# CRYPTO HUNTER — architecture, laws, assumptions (v5.185, 2026-10-21)

A separate, NON-EXECUTABLE research module inside the Brother Bot platform: it discovers a small number of
genuinely qualified intraday setups on Binance SPOT (USDT pairs), writes each as a frozen pending-order PLAN,
follows the plan's life from closed candles, alerts a capped Telegram channel, reports honestly, and — on a
separate page — supports long-term investment research. It never places, modifies, cancels or transmits an
order. Stock Hunter, SignalMesh, the webhooks, the executors and the Pine contracts are not touched.

## 1. Boundaries (spec §1)

| Thing | Crypto Hunter | Stock Hunter |
|---|---|---|
| package | `cryptohunter/` | `stockhunter/` (frozen, docs/STOCK_HUNTER_FREEZE.md) |
| tables | `ch_*` (19, all new) | `sh_*` |
| env | `BB_CRYPTOHUNTER_*` | `BB_STOCKHUNTER_*` |
| pages | `/crypto-hunter/*` (the `/crypto` path is the older Crypto Analysis page) | `/stocks/*` |
| API | `/api/v1/crypto-hunter/*`, GET only | `/api/v1/stocks/*` |
| process | compose service `cryptohunter` | `stockhunter` |
| config | `config/crypto_hunter.yaml`, `config/crypto_universe.yaml` | `config/stock_hunter.yaml` |
| Telegram | own operator channel + `ch_subscriptions` | own |
| signal id | `CH-YYYYMMDD-SYMBOL-FAMILY-DIR-hash` | `SH-…` |

Shared and unchanged: the database session factory, `dash/_base.html` (one nav group added), the Telegram
sender, the audit log, the API-key dependency. `cryptohunter` imports nothing from `stockhunter`, the chart
bridge, the webhook ingest, the reporters or an executor (asserted by test).

## 2. Data (spec §2) — see docs/CRYPTO_HUNTER_BINANCE.md

Public REST only. Every analysis row records: exchange and symbol, market (`BINANCE_SPOT`), timeframes and
candle counts, last CLOSED candle open/close per timeframe with its age and LIVE/STALE state, retrieval time,
source (`binance` / `synthetic` / `fixture`) and label, the clock witness, the book snapshot age. A forming
candle is never stored. A STALE 5m candle (older than 5 min + 3 min grace) is `STALE_DATA`; a missing book is
`BLOCKED_DATA`; a clock disagreement SKIPS the run; stale witnesses make the run STALE. A scanner fault is an
INCOMPLETE run with the sentence — never a quiet table.

## 3. Universe (spec §12)

`universe.build_universe` writes a snapshot every 6 h (or at the first scan): every USDT pair with the reason
it was admitted or excluded (status, spot permission, leveraged token, stablecoin/fiat base, 24h quote volume,
live spread, ticker age, history days, liquidity rank). Each scan run stores `universe_snapshot_id`; each signal
stores it too. The replay derives its own historical universe from stored volume — never today's list.

## 4. Market analysis (spec §4) — initial engineering defaults, UNTESTED

4h broader structure (EMA20/50, ATR14, 42-candle range) · 1h direction (EMA20/50, ATR14, confirmed swings) ·
15m setup (ATR14, pivot structure HL/LH/MIXED, relative volume = last closed 15m quote volume / median of the
prior 96, taker-buy share from the kline's own field) · 5m confirmation (last closed candle, ATR14).
Market-wide context from BTCUSDT + ETHUSDT: TRENDING_UP / TRENDING_DOWN / RANGE, SUDDEN_MOVE when both moved
≥ 2 ATR(1h) in the last hour, HIGH_VOL when both ATR14/ATR100 ≥ 1.8. A setup against the regime is
CONFLICT_REVIEW (shown, never a signal); a sudden move against it is blocked. No altcoin is assumed to follow
Bitcoin; the regime flags, it never reverses.

## 5. Families, levels, costs, gates (spec §4, §6, §8)

Families (`families.py`, hard-capped at three): **PULLBACK_LIMIT**, **BREAKOUT_STOP**, **RANGE_EDGE_LIMIT**.
Each returns every condition with the value it saw. Levels (`levels.py`): entry from the family, stop from
structure bounded 0.4–1.5 ATR(1h), TP1 = 1 R, TP2 = 2.5 R (the 2.5 is the starting value that can clear the cost
gate at 0.10 % fees; UNTESTED), tick-rounded with `PRICE_FILTER.tickSize`; statuses OK · WAIT · MISSED (a crossed
STOP or a passed LIMIT: DO NOT CHASE) · REJECTED. Costs (`costs.py`): maker/taker 10 bps each (ASSUMED; tier
UNKNOWN), the LIVE spread (a LIMIT pays it once, a STOP twice), a 5 bps slippage floor plus a walk of the
visible book for the hypothetical notional (risk budget / risk distance; no account is read). Gates (`gates.py`):
A data · B context · C 5m confirmation · D liquidity (24h quote volume ≥ 20M, spread ≤ 10 bps, visible depth ≥
100k USDT within ±0.5 %, book slippage ≤ 10 bps) · E levels/costs (RR net ≥ 1.5, cost ≤ 0.35 R, room to TP1 for
STOPs). Score = ordering only. One setup per pair and direction; the day's new-setup limit is 5 (DAY_LIMIT
beyond). Everything is reported on the candidate row.

## 6. Cards (spec §6)

`/crypto-hunter/cards`: at most 4 PENDING cards that pass every check NOW (waiting for entry, fresh candle,
open window, verified label, last scan COMPLETE and its data fresh, the newest stored 5m close not past the
entry → else MISSED — DO NOT CHASE). IN PROGRESS = entry reached in the replay of closed candles (not a fill
record). GONE = kept in the ledger. Every card shows the spec's list: pair, market, direction, family, order
type, entry, SL, TP1, TP2, risk distance and %, RR before and after costs, the cost breakdown and its label,
distance to entry at writing and now (with the reference candle's time and age), ATR 4h/1h/15m, RVOL, regime,
4h/1h trend, 15m structure, spread, book depth and age, data label and ages, creation time, candle close,
expiry, max hold, lifecycle state, the decision chain, the passed conditions and gates, cancel-if conditions,
a hypothetical research size, and the MT5 symbol HINT from config (information only).

## 7. Lifecycle and fills (spec §7)

`NEW → ACTIVE → TRIGGERED → (TP1) → COMPLETED` · without a fill: `INVALIDATED` (a 5m CLOSE through the
invalidation level) or `UNFILLED` (window ended) — no R, no win, no loss · after a fill: `EXPIRED` at the max
hold (marked to the close; exit kind `EXPIRED_MTM`, never pooled with stop/target exits) · `AMBIGUOUS` when the
entry candle also reached the stop, or a later candle reached the stop and a target — no result claimed.
The plan is frozen at writing; a recomputation that moves a level by > 0.25 R is a `REVISION` event carrying
original, proposed, reason, `accepted: false`, `active_plan: original`. Fill assumptions (OHLCV-only):
- STOP: fills at the entry; a candle that OPENED beyond the entry fills at the open (worse).
- LIMIT: a touch is not a fill — the candle must trade THROUGH the limit by one tick; fills at the limit, never
  better. Real queue position is unknown; this is the conservative reading of a candle.
- Inside a candle the stop is checked before the targets; TP2 implies TP1 was passed.
- Historical order-book and trade-by-trade data do not exist here, so the replay cannot validate book-dependent
  gates; it says so on every run.

## 8. Alerts (spec §10)

Outbox `ch_alerts` keyed (signal, event seq, recipient) — the key is the duplicate suppression. Only a NEW event
of a QUALIFIED (READY) signal on verified data is a new-setup alert; lifecycle updates (TRIGGERED, TP1,
INVALIDATED, UNFILLED, EXPIRED, COMPLETED, AMBIGUOUS) go only to the recipients that hold the NEW row and never
count toward the cap. Global cap 5 NEW-setup alerts per UTC day across the scanner (operator included); rows
beyond are CAPPED. Kill switches: `BB_CRYPTOHUNTER_ALERTS_ENABLED=false` or the admin's `alerts_paused=on` (with
a reason) write SUPPRESSED rows. Synthetic rows are never delivered, even if written PENDING by hand. Trading
windows (UTC) are configurable; empty = around the clock. A clearly labelled TEST message is the only other
Telegram write.

## 9. Performance (spec §11)

`readmodel.performance_7d`: candidates by status and rejections by gate; signals qualified / alerted / capped /
suppressed / entered / waiting / unfilled (invalidated + window) / open / resolved / ambiguous / expired after
entry; resolved only: wins / losses / break-even with n, win rate with its denominator, mean and median R, gross
R, cost R, net R, expectancy gross and net, profit factor and max drawdown only at n ≥ 20 (else the reason),
hits (TP1 / TP2 / SL / EXPIRED_MTM), "closed by" split with a stop/target-only line, average time to entry and
to outcome; cells by family, direction, pair, session (UTC), regime, each with its own n and evidence label;
data-quality counts. PRELIMINARY under n=20, EARLY under 100; no edge is claimed at any n without out-of-sample
and forward evidence. Synthetic rows are excluded everywhere.

## 10. Investment research (spec §14)

`/crypto-hunter/investment`: from stored 1d candles and the universe snapshot — last close, stored history,
liquidity class, realised volatility (30d, 1y), drawdown history and current drawdown, 200-day EMA, trailing
returns (all VERIFIED exchange data); accumulation zones from weekly pivot lows and the 200-day EMA (ESTIMATE);
asset purpose, network activity, supply/dilution, unlocks/concentration, security/governance, competitive
position, cycle dependence (UNAVAILABLE or QUALITATIVE — no provider configured, nothing invented). Verdict rule
(research suitability only): liquidity LOW or confidence LOW → NOT_RECOMMENDED_NOW; volatility HIGH/EXTREME or
drawdown < −60 % → WATCHLIST; else FURTHER_RESEARCH. Watchlist rows carry a review cadence per horizon
(30/90/365 days); every thesis change is an appended revision with its reason. No signal table is read.

## 11. Replay foundation (spec §15)

`history.fetch_history` pages klines, stores closed candles, validates coverage (first/last/count/expected/
gaps/duplicates). `replay.replay` runs only on VALIDATED coverage, sees at step t only candles closed ≤ t,
derives the daily universe from the stored previous day's quote volume, assumes the spread (book unavailable),
uses the same fill rules (a parity test checks `replay.judge` against `signals.advance`), splits 80 % search /
20 % FINAL HOLDOUT spent once per (symbols, config version), labels every result BACKTEST with the selection-bias
note, and writes no signal and no alert.

## 12. Operations (spec §18) — docs/CRYPTO_HUNTER_HANDOFF.md

## 13. Known limitations (honest list)

- Live Binance connectivity, geo access from the box, and real rate-limit headroom are proven only by the verify
  paste on the box; the development container cannot reach Binance.
- The WebSocket accelerator is not shipped (REST is the truth; reconciliation rule exists; `websockets` not in the
  image).
- Fees are the published standard rate; the user's tier and BNB discount are unknown.
- OHLCV-only fills: a touched limit may not have filled in reality; intrabar sequence is unknown (AMBIGUOUS).
- The replay cannot validate the book-dependent gates (D's depth and slippage); it says so.
- Fundamentals for the investment page are UNAVAILABLE by design (no provider purchased).
- Thresholds, timeframes and families are UNTESTED starting values; no edge is claimed.

## 14. Session framework (spec §5)

UTC labels for reports: ASIA 00–08, LONDON 08–13, NEW_YORK 13–21, LATE 21–24. Not gates. `trading_windows` in
config restricts when a NEW alert may be sent (empty = always). Crypto has no close; a plan has an entry window
(4 h LIMIT / 2 h STOP) and a max hold (12 h / 8 h) instead.

## 15. Daily limits (spec §5, §6)

no daily setup limit since 2026-10-22 (was 5; DAY_LIMIT beyond, recorded — see the §16 ledger) · 5 NEW-setup alerts per UTC day
(CAPPED beyond) · 4 pending cards (beyond: "beyond the best 4 by score (ordering only)"). Separate controls.
Zero is a valid day: `NO QUALIFIED SETUPS — WAIT` / `NO CARD`.

## 16. Seven-day observation

**STARTED: `scan-20261021-225214-bb80ac`, 2026-10-21 22:52:14Z** (provider=binance, 730 universe rows, 27 admitted,
0 qualified, market RANGE). **END: 2026-10-28 23:59:59Z. Day eight: 2026-10-29**, `crypto_hunter_verify --report-7d
--as-of 2026-10-28` and `/crypto-hunter/performance?to=2026-10-28`. Frozen for the period: families, thresholds, gates, costs, caps,
lifecycle rules, the configuration version (`config/crypto_hunter.yaml` hash). Allowed: essential bug fixes,
entered below with date, defect, change, and the statement that no historical row was rewritten.

| date | defect | change | history rewritten? |
|---|---|---|---|
| 2026-10-21 23:0xZ (effective at the first scan after the deploy; its run row names the new rule version) | the first real snapshot admitted stablecoin pairs (USD1USDT, RLUSDUSDT) and tokenized-stock tokens (SPCXBUSDT, SOXLBUSDT, SNDKBUSDT, CRCLBUSDT): no structure to trade, seats taken from real pairs | `config/crypto_universe.yaml`: `exclude_bases` + USD1, RLUSD (stablecoin); new `exclude_bases_tokenized_stocks` [SPCX, SOXL, SNDK, CRCL, each also with the trailing-B spelling Binance uses for the base]; universe rule hash **458e3d590ffc → 660bc7d02485**; the rule is now versioned in `ch_config_versions` (kind universe-rule) with per-key rows in `ch_config_changes`; a rule change builds a NEW snapshot at the next scan. Thresholds hash bd8f8057015d unchanged; no family, gate, cost, cap or lifecycle value moved. Decided by Shyam. | **No.** Old snapshot rows, signals, cards and performance rows are untouched; the old snapshot stays queryable under its id and rule version. |
| 2026-10-22 17:5xZ (effective at the first scan after the deploy) | one or two written plans a day: the 7-day review would have no sample (five READY rows recorded DAY_LIMIT at 17:25Z alone) | `config/crypto_hunter.yaml` `limits.max_new_setups_per_utc_day` 5 → 0 (no limit); thresholds hash **bd8f8057015d → d832372a4fed**; the ALERT cap (5/UTC day) unchanged; nothing else moved. Decided by Shyam. | **No.** DAY_LIMIT rows already recorded stay; signals name their config version, so the review cuts by version. |
