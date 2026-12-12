# THE FIVE CHECKS — 2 Dec 2026 (four read-only agents, one per area; nothing was changed by them)

Shyam asked for five PASS: candle accuracy, database integrity, indicator accuracy, strategy logic, execution
verification. **None of the five is a clean PASS today.** This file is what was found, by reading code and by
running small hand-built cases. **Nothing here was witnessed on live data** except the candle comparison.
Every correction below needs Shyam's word; frozen engines get a NEW versioned engine, never an in-place edit;
bot-side items (v18 brain, v7) belong to the bot window.

| # | Area | State | Why |
|---|---|---|---|
| 1 | Candle accuracy | PASS at the live edge and outside the clock-mismatch weeks; inside them REPAIR APPLIED for Oct 2026 (135 series), the other three periods and the proof run not read back yet | CHANGELOG 5.244, 5.245 |
| 2 | Database integrity | NOT TESTED on the box | `scripts/integrity_readonly.sql` is written and validated on an empty Postgres 16; it has not run on real data |
| 3 | Indicator accuracy | FAIL as "standard definitions" | RSI is not Wilder's; ATR is a simple mean (disclosed); no known-answer tests for ATR / RSI / EMA / VWAP |
| 4 | Strategy logic | FAIL | the lane outcome resolver can credit a take-profit on the bar that fills the limit; swing tie rule; lanes do not share gates; Pine PULLBACK can arm and fire on one bar |
| 5 | Execution verification | FAIL (v7), PARTIAL (v18) | a ticket is required per order, but the chain to outcome has unverified links and nothing ALERTS when approvals stop producing tickets |

## STATUS ON 3 DEC 2026 (after 5.248 on the box and Shyam's pastes) — the table above is the verdict of 2 Dec, kept as written

| # | Check | Verdict 3 Dec | What changed, and what is still open |
|---|-------|---------------|--------------------------------------|
| 1 | Candle accuracy | PASS for 25 Oct - 1 Nov 2026 (135 series, 231,706 bars identical, SHIFTED 0, MT5 as witness). **OPEN:** the clock-change Sunday itself (BTC, ETH 15m on 8 Mar 2026; BTC 15m on 9 Mar 2025: 64 bars each, one hour late); a 1m GAP on 2-8 Nov 2026 (91,891 bars MT5 has and the platform lacks; nothing shifted) | Daily witness installed (`BBCompareDaily`, report #1). Its SHIFTED count has a false positive on thin 1m markets; fix in build |
| 2 | Database integrity | RUN on the box. DB-07: 20 twin trades archived (reversible). `event_reactions`: no fault (0 exact copies). **OPEN:** 3 wrong-symbol links (trades 247, 249, 259); 19 rows with open = close (August import); which of account rows 4 / 5 should exist | Guards at the doors since 5.248; `scripts/integrity_report.py` |
| 3 | Indicator accuracy | **PASS as "does what its label says, with fixed answers"**: 18 hand-computed known-answer tests for ATR, RSI, EMA, VWAP, compression, volume ratio, HH/HL. **STILL NOT the textbook formula, by decision and labelled on the page:** RSI in conditions is the simple-average RSI ("RSI simple"; Wilder's is shown beside it), ATR is a plain mean | Swapping the formula inside the frozen engines would change every measured population; a Wilder-based condition is a NEW versioned engine (Job 4) |
| 4 | Strategy logic | **PARTIAL.** Fill-bar take-profit: MEASURED (1,830 of 16,252 wins on the fill bar; 993 shown false by 1m, 327 true, 510 undecided) and a second reading `lane-resolve-v2` is live beside the frozen one. Lanes' different gates: printed on the desk page. **OPEN:** headline numbers still read v1; `structure-v2` (flat top = one swing) and `session-clock-v3` exist and are wired to NO engine; Pine PULLBACK arm-and-fire on one bar stays in the frozen sensor, the Terminal flags it (`armed_and_fired_same_bar`) | Closing it = new versioned lane engines beside the frozen ones. That is Job 4's first build, not a patch |
| 5 | Execution verification | Platform side: `approved_without_ticket` is live (reading NOT SEEN yet). Bot side: v7 pull request 84 and brain pull request 16 built, NOT merged, NOT deployed (bot window) | `docs/MESSAGE_TO_BOT_SIDE_2026-12-03.md` |

## 3 + 4. Platform indicators and strategy logic (`app/services`)

There is **no BOS / CHoCH / order-block / FVG computation on the platform**. Those live in Pine and in the Terminal.
No look-ahead and no forming-bar leak was found (backtest prefix test: 0 mismatches in 370 bars).

1. **HIGH — the resolver credits a TP on the fill bar** (`collector.py:246`, `ai_analyst.py:293`, frozen `_resolve`).
   BUY entry 100, SL 99, TP 103; one bar O 103.5 H 104 L 100 C 100.2 -> TP1, +3.0R. The high came before the fill.
   "SL first on the same bar" covers stop-versus-target only. **Inflates every lane's win rate and R; how often is
   NOT MEASURED** (needs the box's candles).
2. **Swing ties** (`structure.py:88`, `backtest.py:243`): two equal highs within 3 bars turn HH/HL into MIXED.
3. **The four lanes do not share gates**: auto-v1 waits on NEWS_HIGH and BIAS_CONFLICT; the tf lanes have neither,
   and use different bar windows. The verdict board compares unequal populations.
4. The resolve window depends on when the sweep runs (`collector.py:335`); outcomes are write-once. (Read, not run.)
5. Sunday 22:00-24:00 UTC bars are labelled WEEKEND while the market is open.
6. `volume_ratio` / `precompute` raise on a NULL volume. Whether ingest can write one: not checked.
7. Weekly RSI and the 200-week ratio include the unfinished week (`position_card.py:56`).
8. RSI(14) (`scanner.py:42`) is not Wilder: 62.5 where Wilder gives 62.9; a flat series returns 100.0.
9. `vwap_side` compares price with the day's open, not with VWAP. Lane text says "structural swing low"; the
   entry is the window minimum.
- Tests assert numbers for the resolver, ny-v2, the session clock and the backtest fill rules. **None** for ATR,
  RSI, EMA, VWAP, compression, volume ratio, or a structure of HH/HL / LH/LL.

## 4. Pine sensor and the Terminal's port (BOS / CHoCH)

- **The Pine alert path does not repaint**: every bot alert fires once per bar close; higher timeframes read the
  last closed bar. The Terminal port equals an independent re-implementation on trend (5 x 1000 bars), CHoCH (108
  events) and BOS (290 events): 0 differences, on SYNTHETIC bars.
- **HIGH, NOT TESTED: the port against real TradingView fires.** `docs/V18.md` says "treat the port as
  UNVERIFIED"; about 100 matched fires on the box are needed.
- **v18.13 corrects nothing in BOS / CHoCH / swing / trend / entry / SL / TP.** Its five fixes are ny_trap,
  tickers, dxy_squelch, trend_age, whitelist_exact.
- Trend is set by the LAST pivot alone (one pivot flips it). BOS has no trend condition and gates nothing: 6-31
  of 38-69 BOS per series print against the trend.
- **PULLBACK can arm and fire on the SAME bar** (the 24-bar low includes the current bar): about 16 of 44 fires on
  synthetic series. Whether the n=640 backtest counted these is NOT KNOWN. Suspicion-grade measurement.
- PULLBACK alerts after the bar tapped the entry and closed back: the limit sits at a price already left
  (documented in V18.md).
- `lastChoch` never expires in the v1 veto while the payload's `choch` field uses a 10-bar window.
- Terminal smc-v1: liquidity and S/R rows do repaint (display only). Two different "BOS" definitions can sit on
  one chart and agree on about half their events.
- No known-answer test exists for trend, CHoCH, BOS, PULLBACK or SMART_SCALP gates; the golden hashes pin the
  engine to its own earlier output.

## 5. Execution verification (bot side: findings for the bot window; NEW = not in the 2026-11 audit register)

- **N3 NEW, HIGH — the guard does not measure placement.** v18 compares approvals with CLOSES in 24 h, so one old
  position closing keeps it green; v7's is the age of a file and is never red. Both are tiles nobody is pushed.
  The watchdog alerts on `/health` only. **Nothing says "approved but no ticket".**
- **N2 NEW, HIGH — the brain reports success whatever the executor answered** (the executor answers HTTP 200 for
  rejected / skipped / dry-run); Telegram says "COUNCIL APPROVED" unconditionally.
- **N1 NEW, HIGH — an accepted v18 signal can leave no journal row** (routing exception before the write; a
  restart drops the in-flight task) after TradingView was told `accepted`.
- N4 (known, bot OPEN_ITEMS): journal outcomes behind — 25 Nov: 36 of 122 PB closes filled, 45 executor closes
  match no journal row. New detail: the back-fill joins on `ticket_id` only.
- N5 NEW: v7 treats a partial fill as rejected and frees the signal id. N6 NEW: v7 closes found at startup skip
  the daily loss guard; unreadable history journals a real loss as 0. N7 NEW: v18 pending orders lose their
  signal link. N8 NEW: a position closed in several deals records only the last deal. **N9 NEW: the v7 bridge
  logs the request body, shared secret included, before the secret check** (Iron Rule 8).
- Already in the audit: V18-03, V18-09, V7-03 / DB-15 (v7 trades never attributed), V7-04, V18-04.
- Platform side: the engineering board has no "approved without ticket" check.
- No test covers: partial fills, dispatcher timeout then a live fill, the success wording on refusal, either guard.

## 2. Database integrity (platform)

- **`mt5_accounts`: nothing stops one login on two rows** (DB-07); heartbeats then attach to whichever row
  `.first()` returns. `trades`: open/close times are PLATFORM receipt times, not the broker's; blank tickets
  escape the unique index. `candles`: OHLC and grid rules are Python-at-the-door only. `economic_events` and
  `event_reactions`: no unique key. `audit_logs`: nothing makes them immutable. Tests run on SQLite without
  foreign keys, so FK behaviour is never exercised.
- Every existing check (candle_audit, data_health, engineering, schema_guard) compares the platform with itself.
  **The MT5 comparison is the only outside witness and it is run by hand.**
- **`scripts/integrity_readonly.sql`**: 20 result sets, SELECT only, rows are `label | n | example`; n = 0 is
  clean unless the label says INFO. Q17 is a full pass over candles: slow, run last. NOT RUN on the box.

## Order proposed (Shyam's to change)

1. Finish and prove the candle repair. 2. Run the integrity script on the box, read it back. 3. The standing MT5
check. 4. MEASURE finding 1 of section 3+4 on real lane rows (how many outcomes change) before touching anything.
5. Hand section 5 to the bot window. 6. Port-versus-TradingView parity. Only then strategy evaluation.
