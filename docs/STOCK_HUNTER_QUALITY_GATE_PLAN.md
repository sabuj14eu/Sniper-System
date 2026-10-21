# 🔎 STOCK HUNTER — STRICT TRADE-QUALITY GATE: review of 2026-10-21 and the implementation plan (for approval)

Ordered by Shyam on 2026-10-21 after the first real session: *"a maximum of 2–3
high-quality pending-order candidates per day, or zero; no Telegram every 15
minutes; preserve the existing architecture; targeted changes only; plan first."*
Nothing in this document is implemented. Stock Hunter stays research-only and
non-executable; v7/v18, Pine, webhooks and executors are untouched; no paid data.

## 1. Review of the 2026-10-21 session (scan-20261021-140118-d2d7a8 and the 09:45 run)

### 1.1 DY — the lifecycle investigation (finding, with arithmetic)
Row: BREAKDOWN_RVOL SELL, price 240.60, entry 245.33, SL 249.82, TP1 240.84,
TP2 236.35, QUALIFIED → ACTIVE, Telegram-eligible.
- R = SL − entry = 4.49; TP1 = entry − 1R = 240.84 ✓ (levels internally consistent).
- Price is **4.73 BELOW the SELL entry = 1.05 R past it, and already below TP1.**
  A sell-stop at 245.33 cannot be placed with the market at 240.60; the
  breakdown happened at the open (the stock gapped 4.5 % under its 20-day low,
  so every bar since "closes below the prior 20-day low" and the family passes
  all day).
- Why the chase guard let it through: the guard is `0.5 × daily ATR`; DY's
  daily ATR is ≥ 9.46 (the stop was NOT capped, so ATR ≥ R/1.0 and the guard
  ≥ 4.73). The guard is measured in ATR while R came from structure (4.49 =
  0.47 ATR) — **the guard can be wider than the whole first target.**
- The same 240.60 close INVALIDATED DY's 09:45 VOLATILITY_EXPANSION SELL
  ("closed back through the trigger 239.16") and five minutes later
  QUALIFIED a new DY SELL. One price cannot be both.
- **Verdict under the intended rules: MISSED** ("price 1.05 R past the entry
  and beyond TP1 — the move already happened"), never ACTIVE, never alerted.

### 1.2 The 23 rows, classified under the intended states (from the page's own numbers)
| Rows | Intended state | Why |
|---|---|---|
| DY 09:50 | **MISSED** | price past entry AND past TP1 (above) |
| FTAI 09:45 "COMPLETED −1.00 R" | **UNFILLED → EXPIRED/INVALIDATED** | a SELL at 165.30 with price 166.17: no bar is recorded as having reached the entry before the stop was judged; the −1 R is a loss on a trade that was never entered |
| DHR, NESR, DY 09:45, FLEX, ROIV "INVALIDATED −0.27…−0.80 R" | **INVALIDATED, result UNFILLED (no R)** | the setup failed; an R-multiple is reported although the entry was never confirmed |
| SMCI, SPCX, PEGA, ECHO, XPEV, COF, SCCO, ERO, INSW, CHKP, ONB, AVEX, TMO "ACTIVE" | **WAITING_FOR_ENTRY** (price on the correct side of entry: BUY below, SELL above) — with entry window, data age and news status shown | today's "ACTIVE" conflates "created" with "live trade" |
| AVEX (candidate) | **MISSED — keep** | the chase guard worked here (−18.4 % move); it stays |
| GAPUP / ALPHA / BRAVO | TEST DATA, EXPIRED | synthetic, labelled, never alerted |
17 of 20 real signals came from VOLATILITY_EXPANSION — one big 5-minute bar
with a close near its extreme, judged 15 minutes late. On delayed data that
family is noise-sized; it will not pass gate C (follow-through) unchanged.

### 1.3 Measured data freshness (from the run row)
- Trigger bar: 09:45:00–09:50:00 ET (data_ts 13:50Z). Run started 14:01:18Z.
  **Age at qualification: 11.3 min** (delay 15 min on the plan + bar close +
  scheduling). Witness limit 23 min → LIVE by the current rule. The alert
  text and the signal row do not yet show bar timestamp, creation time or
  age; item 5 below adds them. Nothing is labelled real-time.

### 1.4 Catalyst evidence for SMCI, SPCX, COF
**NOT COLLECTED — no collector exists yet.** What is proven on the box (5.172
probe, 00:02Z): Alpaca's News API is on the free plan, HTTP 200, sources
`benzinga` and `fiscal.ai`, fields `headline, summary, created_at, updated_at,
symbols, source, url`. That is the permitted, already-paid-for (free) source
for item 1; SEC EDGAR (free, official) for earnings facts needs Shyam's
User-Agent e-mail. The headlines Shyam cites will be verified by the collector
and stored with source, headline, `created_at`, URL and `fetched_at` — not
transcribed from chat. Until then every row reads **NEWS NOT VERIFIED** and
**EARNINGS DATA UNAVAILABLE**, as it does now (`NOT AVAILABLE (provider tier)`
is renamed to those two words).

## 2. Preserve / change report (Shyam's §8)
**Preserved unchanged:** the universe builder and rule, provider adapters
(Alpaca free, synthetic, fixture, Massive), two-witness clock, bar store,
coarse filter, the four families, scoring (ordering only), the dashboard
pages and API, `sh_*` tables and every record in them, the verification
script, delivery/outbox with its crash safety, the daily subscriber cap
mechanics, heartbeat health, Telegram transport.
**Changed, targeted:** `levels.py` (guard also in R; target-passed check),
`signals.py` (entry states + transitions), `alerts.py` (policy: 3/day
scanner-wide, no level-update messages), `scanner.py` (gate stage between
levels and signals; top-3 selection), `outcomes.py` (fill simulation,
MFE/MAE, AMBIGUOUS), `readmodel.py` + the signal/screener templates (states,
freshness, conflict badge, cost-adjusted RR), `config/stock_hunter.yaml`
(gate thresholds, cost model — all `validated: false`), `alerts` text.
**New, small:** `stockhunter/gates.py` (the mandatory checks, each returning
PASS/FAIL/UNKNOWN with its value), `stockhunter/catalysts.py` (Alpaca News
collector → `sh_catalysts`), `sh_gate_results` table, additive columns on
`sh_signals` (`entry_state`, `entry_state_at`, `triggered_at`, `fill_price`,
`expires_at`, `data_age_min`, `bar_ts`, `news_status`, `plan_version`),
`sh_signal_revisions` (an immutable copy of each plan version).
**Storage:** the existing Postgres `sh_*` tables; no new store.
**Seven-day report:** `readmodel.performance_7d()` → the existing
`/stocks/performance` page and `/api/v1/stocks/performance`, plus
`stock_hunter_verify --report-7d` for a paste-able table. Every metric
carries its n; < 20 resolved = PRELIMINARY; unfilled / expired / ambiguous
are separate denominators.
**Protection of existing records:** additive migration only (new nullable
columns, new tables); original entry/SL/TP never updated in place — a
re-computation writes a revision row; rollback = restore the pre-deploy
backup or simply ignore the new columns (old code never reads them).
**Tests before deploy:** §6 below, then the full suite (`pytest -q`).

## 3. Design (targeted)
### 3.1 Entry states and transitions (timestamped, machine-readable reason)
`CANDIDATE` (family passed) → `WAITING_FOR_CONFIRMATION` (gate C needs the
next closed bar) → `PENDING_ORDER_READY` (every mandatory gate PASS, price on
the entry's near side, inside the window, data fresh) → `TRIGGERED` (a later
closed bar trades through the entry: BUY high ≥ entry / SELL low ≤ entry;
fill = entry, or the bar's open if it gapped past, plus slippage) →
COMPLETED (TP2 / SL) with TP1 event; `MISSED` (price past entry by > guard,
or past TP1, at creation or before trigger); `INVALIDATED` (close back
through the trigger level before trigger, or a gate that re-fails while
waiting); `EXPIRED` (entry window ends: `entry_window_min`, or session close);
`BLOCKED_DATA` (freshness/consistency fail — never READY); `CONFLICT_REVIEW`
(verified news or HTF evidence against the direction — never reversed).
Outcomes are computed ONLY after TRIGGERED; everything else is UNFILLED with
no R. If SL and TP fall inside the same 5-minute bar the outcome is
`AMBIGUOUS` (stop-first is no longer assumed).

### 3.2 Mandatory gates (each stored with value, threshold, verdict)
A DATA: provider, feed, bar ts, request ts, age ≤ delay+5+grace; ts order
sane → else BLOCKED_DATA. B CONTEXT: daily EMA20/50 trend (have); SPY/QQQ
same-day direction (witness bars, have); sector: UNAVAILABLE on free data →
UNKNOWN, never assumed; chop: day range / ATR and overlapping bars → FAIL.
C CONFIRMATION: closed bar CLOSE beyond the level by ≥ `breakout_buffer_atr5m`;
the NEXT closed bar holds beyond (follow-through) → until then
WAITING_FOR_CONFIRMATION; wick-only or immediate re-entry → FAIL; no
look-ahead (only bars with end ≤ now − delay). D VOLUME: time-of-day RVOL
(profiles, have); dollar volume (have); spread: no quotes on the free plan →
UNKNOWN, cost model assumes `spread_bps` by price tier, and READY requires
the ESTIMATE to be inside `max_spread_bps`. E LEVELS: entry per family
rule; price on the near side; past-entry ≤ `max_past_entry_r` (default 0);
target not passed; chase ≤ `chase_guard_atr1d`; SL from structure within
floor/ceiling (have); **net RR after costs ≥ `min_rr_net`**; room to TP1 ≥
`min_room_r`. F NEWS: collector rows within `news_window_h` → NEWS VERIFIED
(fact: source, created_at, url) / NO VERIFIED CATALYST / NEWS UNAVAILABLE
(collector failed); earnings inside `event_window_days` → flag (EDGAR, if
approved) else EARNINGS DATA UNAVAILABLE; headline sentiment is an
INTERPRETATION and only ever sets CONFLICT_REVIEW.

### 3.3 Selection and Telegram policy
Rank only READY setups (ordering score, UNTESTED label kept); choose at most
`max_ready_per_day` = 3 across the scanner, one per symbol, at most two of
the same family-direction pair (correlation proxy — sector unavailable);
CAPPED rows stay visible. Alerts: NEW only on PENDING_ORDER_READY; updates
only for TRIGGERED, INVALIDATED, EXPIRED, COMPLETED of an already-alerted
setup (never capped, never repeated); no level-move UPDATE messages; no
periodic messages; dedupe on the stable setup id (unchanged). Subscriber
cap = min(their cap, 3). Decision 5's "15" becomes 3 by this order.

## 4. Configuration defaults (all `validated: false`, each one logged on every row)
```
gates:
  data:      max_age_min: delay+5+3 (existing)      consistency: true
  context:   require_htf_trend_aligned: true   market_witness: SPY,QQQ   chop_max_overlap: 0.6
  confirm:   breakout_buffer_atr5m: 0.25   follow_through_bars: 1   wick_only_rejects: true
  volume:    min_rvol_tod: 2.0 (existing per family)   min_avg_dollar_volume: 20M (existing)
             max_spread_bps_est: 15   spread_bps_by_price: {<10: 15, <50: 8, >=50: 4}  # estimate, UNKNOWN measured
  levels:    max_past_entry_r: 0.0   chase_guard_atr1d: 0.5 (existing)   min_room_r: 0.75
             min_rr_net: 1.5   costs: {commission_bps: 0 (Alpaca) | 1 (IBKR est.), slippage_bps: 5}
  news:      news_window_h: 24   event_window_days: 2   conflict_on_opposed_headline: true
lifecycle:   entry_window_min: 60   expire_at_session_close: true   ambiguous_same_bar: true
selection:   max_ready_per_day: 3   max_same_family_direction: 2
telegram:    new_per_day_scanner: 3   updates: [TRIGGERED, INVALIDATED, EXPIRED, COMPLETED]   level_updates: false
```

## 5. Data requirements
Have (free): 5m/1d bars (delayed ≥15 min), SPY/QQQ witnesses, 20-day volume
profiles, Alpaca News (Benzinga/fiscal.ai). Unavailable on the free plan →
shown as UNKNOWN, never assumed: live quotes/spread (estimated by tier),
sector membership, earnings calendar/results (SEC EDGAR possible — needs the
User-Agent e-mail), real-time anything. Replay/OOS testing needs stored 5m
history: the nightly backfill holds 20 days for ~1,500 symbols so far; a
meaningful holdout needs months — the report says PRELIMINARY until then.

## 6. Test plan (before any deploy; synthetic/fixture data, SH-TEST ids, never production rows)
1. DY fixture (the exact numbers above) → MISSED, no signal, no alert.
2. AVEX fixture → MISSED preserved.
3. Transitions: each state reachable with timestamp + reason; outcome only after TRIGGERED; gap fill at open + slippage; same-bar SL/TP → AMBIGUOUS.
4. Stale data → BLOCKED_DATA, never READY; delayed never labelled live.
5. Opposed verified headline → CONFLICT_REVIEW, direction unchanged.
6. Cap: 4 READY in a day → 3 alerts + 1 CAPPED visible; an alerted setup's TRIGGERED update is sent even after the cap; unchanged setup → no second message; no level-update messages.
7. Immutability: a plan recomputation writes a revision, the original row is byte-identical.
8. Restart persistence: records written by one process are read intact by a new one.
9. Report arithmetic: unfilled/expired/ambiguous excluded from win rate, n shown, PRELIMINARY < 20.
10. Each gate toggled alone against the baseline on the candidate ledger (counts only — no accuracy claim).
11. Full suite green; deploy = backup → migrate → restart → verify.

## 7. Delivery in three small releases (each deployable, each verified on the box)
- **A (first, stops the flood, fixes the lifecycle):** levels guard in R + target-passed; entry states + TRIGGERED-before-outcome; 3/day scanner-wide; no level-update messages; freshness on every row; NEWS NOT VERIFIED wording. Migration: additive columns.
- **B (gates + catalysts):** gates.py A–F, catalysts collector from Alpaca News, CONFLICT_REVIEW, gate ledger, selection of three.
- **C (performance):** fill simulation, MFE/MAE, AMBIGUOUS, revisions, 7-day report with n everywhere.

Delivered: A = 5.175–5.178 · B = 5.179–5.182 · C = 5.183 (docs/CHANGELOG.md). The seven-day observation runs from the 5.183 deploy.
Approval needed before A: the cap change (15 → 3 scanner-wide) and the two
approvals from the catalysts audit (EDGAR User-Agent e-mail; Finnhub yes/no).
