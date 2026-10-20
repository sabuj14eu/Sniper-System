# STOCK HUNTER — architecture, provider, costs, API and plan (proposal, 2026-10-20)

Shyam's brief of 2026-10-20: a new, independent SignalMesh service that
scans liquid US-listed stocks for exceptional momentum and abnormal
volume, validates BUY and SELL setups, computes Entry / SL / TP from
verified data, alerts Telegram (SMS optional), suppresses duplicates,
reports invalidations, monitors its own freshness and delivery, stores
every signal for backtesting, and exposes a documented API for a future
Finviz-style page. Non-executable. No MT5 orders, ever.

**Nothing in this document is built.** It is the report asked for before
implementation: what exists that it reuses, where it lives, which provider,
what it costs, the API, the plan, and the decisions only Shyam can make
(§14). Every threshold named here is a STARTING VALUE and is labelled
UNTESTED until the harness in §9 has judged it (Quant Lab Law).

---

## 0. The answer in one screen

- **Where it lives:** inside the `Sniper-System` repo as its own package
  `stockhunter/`, running as its **own container** (`stockhunter` in
  docker-compose), writing its own `sh_*` tables in the same Postgres. The
  platform app only READS those tables for the page and the API. A scanner
  crash, a provider outage or a slow scan cannot touch a platform request,
  the sweeper, the brain mirror, v7 or v18 — they share nothing but a
  database and a Telegram helper. No new webhook route. No change to
  `webhooks.py`, the Pine contract, the reporters or any executor.
- **Provider:** **Massive (formerly Polygon.io) — Stocks Starter**, because
  it is the cheapest feed whose VOLUME is the whole consolidated tape.
  Relative volume is this scanner's core number, and the free feeds (Alpaca
  free, Tiingo IEX) carry IEX-only volume, roughly 2–3 % of the tape, so
  their RVOL would be a number that is not a fact. Starter is 15-minute
  delayed; the delay is printed on every row and every alert (§3, §12).
- **Cost:** about **$29/month** for data (Starter, last published price —
  verify on the pricing page before paying), plus negligible box resources
  (one more container, ~200–300 MB RAM, a few seconds of CPU per scan) and
  ~100–200 MB of Postgres per month. Telegram is free. SMS stays on the
  existing Twilio configuration if ever enabled (~$0.008 per US message).
  Real-time data would be the $199/month tier and is NOT recommended until
  the paper soak (§9) says the delay is what loses the edge.
- **Telegram:** the existing per-user path (`services/notify.send_telegram`
  with the user's own verified bot and chat) plus one optional
  operator channel. Alerts are an OUTBOX with a unique key per
  `(signal_id, kind, recipient)`; a retry can never send a second copy.
- **Plan:** six phases, each with an exit gate (§10). Phase 1 is a
  skeleton that runs against recorded fixtures with no network, so the
  scanner is testable in `pytest -q` before a single API key exists.
- **Decisions needed from Shyam before Phase 1:** §14 (provider tier, ETF
  inclusion, extended-hours alerts, operator channel, SMS).

---

## 1. What is already here, and what Stock Hunter reuses (survey findings)

Surveyed all four repos on 2026-10-20. The facts the design rests on:

| Exists today | Where | Stock Hunter's use |
|---|---|---|
| Per-user Telegram: user's own bot token (encrypted) + chat id, verified, per-event toggles | `app/models/platform.TelegramSettings`, `services/notify.send_telegram` | Delivery channel. One NEW event key `stock_hunter` is APPENDED to `TELEGRAM_EVENTS`; existing users keep every current event untouched. |
| SMS via Twilio when `BB_SMS_PROVIDER=twilio` | `services/otp.py` (`send_sms`) | Optional SMS, same function, opt-in per user. No new provider. |
| Background work pattern: sweeper on a worker thread, flock-elected, own DB session, never blocks requests (v4.82) | `app/main._sweeper_loop`, `services/news_pull.maybe_pull` | The scanner copies the SHAPE (own session, hard timeout, never raises out) but runs in its OWN process, not in the app's sweeper (§2.2). |
| Freshness vocabulary LIVE / STALE / UNKNOWN / INVALID | `services/freshness.py` | Every stock row and every scan carries one of these four words, same meanings. |
| DST-correct US equity clock: REGULAR / PRE_MARKET / AFTER_MARKET / OVERNIGHT / WEEKEND in America/New_York | `services/market_time.liquidity_tier` | Reused as-is for the session tier of every bar and alert. Holidays come from two witnesses (§7). |
| Research observation → forward outcomes from closed candles | `models.trading.ScanObservation`, `services/outcomes` | The PATTERN (not the table) for `sh_outcomes`: MAE/MFE at fixed horizons from closed bars only. |
| API-key auth, read scope vs write scope | `app/deps.api_user`, `api_user_write` | The Stock Hunter API is read-only under `api_user`. No write endpoint exists. |
| Config = intent (tracked YAML); state = what a machine found (gitignored, on a volume) | `services/feed_registry`, `config/crypto_feeds.yaml`, `BB_FEED_STATE` | Universe config and thresholds are tracked YAML; provider verification and last-scan state are runtime state on the volume. |
| Audit log with actor for every risk/limit change | `models.user.AuditLog` | Every threshold change (admin) and every subscription change (user) writes an audit row. |
| "Health endpoints lie; heartbeats with staleness windows tell the truth" | Iron Rule 5, `sweeper.sweep_offline_bots` | The scanner's health is a heartbeat row aged by the platform, never its own `/healthz`. |
| Single-stock awareness already exists for NVDA (CFD via MT5) | `market_time.SINGLE_STOCKS`, `geo_news`, `market_map` | NOT reused for data: Stock Hunter's prices come from the equity provider, never from MT5 CFD marks. The two are different instruments and are never merged (`source` is named on every row). |
| CI: `pip install -r requirements.txt && pytest -q` on every push | `.github/workflows/ci.yml` | Stock Hunter's tests join the same run; its fixtures are recorded JSON, no network. |

Nothing in v7, v18, the Pine contract, the webhook routes or the executors
is touched by this design. A test enforces it (§2.4).

---

## 2. Architecture

### 2.1 The picture

```
  Massive/Polygon REST (15-min delayed)          NYSE calendar (library)      Telegram API / Twilio
        │ grouped daily · snapshot/all ·                │                           ▲
        │ 5m aggregates · market status                 │ two witnesses (§7)        │ outbox worker, unique key
        ▼                                               ▼                           │
┌──────────────────────────────────── stockhunter container (own process) ───────────────────────────┐
│  provider adapter ─► bar store (sh_bars) ─► universe builder ─► scanner (4 families, hard-capped) │
│  ─► validator (freshness · session · data integrity · levels · RR) ─► signal lifecycle            │
│  ─► alert outbox ─► delivery worker (Telegram / SMS) ─► delivery ledger                             │
│  heartbeat every cycle · provider error ledger · scan run ledger · outcome recorder (closed bars)   │
│  NO import of app.services.bridge · NO route to :5001/:8080 · NO order field in any payload (test)  │
└───────────────────────────────┬────────────────────────────────────────────────────────────────────┘
                                │ writes sh_* tables only
                                ▼
                     Postgres (same instance, own tables, own role with GRANT on sh_* only)
                                ▲
                                │ reads sh_* only
┌───────────────────────────────┴──────── platform app (unchanged runtime) ──────────────────────────┐
│  /stocks (dashboard page, session auth)   /api/v1/stocks/* (API-key, read scope)                    │
│  /stocks/settings (subscribe, audited)    admin: thresholds (audited), provider status, health       │
└─────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Why its own process and not a sweeper stage

- The v4.82 incident: one synchronous stage on the event loop queued every
  page behind it. A market-wide scan (1,500 symbols, provider I/O) is
  exactly that kind of stage. In its own container it cannot slow a page.
- "Report service health independently of v7 and v18" — a separate process
  has a separate heartbeat, separate logs (`docker compose logs stockhunter`)
  and a separate restart, so a provider outage is a Stock Hunter incident,
  not a platform incident.
- Independent testability: `python -m stockhunter.run --once --fixtures`
  runs a full scan from recorded JSON with no network and no platform
  process, and `pytest -q` runs the same code paths.
- Same repo, not a fifth repo: it shares the models' `Base`, the settings
  prefix, the Telegram helper, the freshness vocabulary and the CI. A
  separate repo would copy those or drift from them.

Development and tests run it in-process (SQLite); production runs it as
the `stockhunter` compose service with `BB_STOCKHUNTER_ENABLED=true`. The
platform app never starts it.

### 2.3 Process model inside the container

One loop, three cadences, one lock per cadence (the `news_pull` shape):

| Job | When (America/New_York, holiday-aware) | Does |
|---|---|---|
| `universe_daily` | 06:00 ET on trading days | grouped daily bars for the whole market → liquidity filter → `sh_universe` snapshot for the day |
| `scan_rth` | every 5 min, 09:35–16:00 ET, on CLOSED 5-minute bars only | snapshot/all-tickers → coarse filter → 5m bars for survivors → families → validator → signals → outbox |
| `scan_extended` | every 15 min, 04:00–09:30 and 16:00–20:00 ET | same, tier PRE_MARKET / AFTER_MARKET, alerts OFF by default (§14 decision) |
| `deliver` | every 30 s | sends PENDING outbox rows, marks SENT/FAILED, retries with backoff |
| `outcomes` | every 15 min + 18:00 ET | fills `sh_outcomes` for signals whose horizons have closed |
| `heartbeat` | every cycle | one `sh_heartbeats` row: job, started, finished, counts, provider status |

### 2.4 Non-executable by construction, enforced by tests

- `stockhunter/` imports nothing from `app.services.bridge`,
  `app.routers.webhooks`, `agents/`, and makes HTTP calls only to the
  provider host, `api.telegram.org` and `api.twilio.com` (test: AST walk of
  the package, same technique as `tests/test_brother_developer.py`).
- No payload, row or message produced by the package contains the keys
  `lots`, `volume_lots`, `order`, `ticket`, `account_id`, `dispatch`,
  `execute` (test over every serializer).
- Every signal carries `system: "stockhunter"`, `executable: false`,
  `kind: "RESEARCH"`, and its id is prefixed `SH-`. The brain mirror ingest
  is never called; a test asserts no code path posts to `/webhooks/`.
- The Postgres role `stockhunter` has privileges on `sh_*` tables only
  (production; SQLite in dev has no roles, the import test stands in).
- No endpoint, button or job can reset, unlock, pause or restart an
  executor. The page has no POST except the user's own subscription.

---

## 3. Market-data provider — the choice and the arithmetic

What the scanner needs: (a) the whole market's daily bars in one call for
the universe, (b) a whole-market snapshot each cycle, (c) 5-minute bars
for ~50–150 survivors per cycle, (d) ≥2 years of daily and ≥6 months of
5-minute history for the harness, (e) consolidated (SIP-derived) VOLUME,
(f) an exchange timestamp on every bar, (g) a market-status endpoint as a
holiday witness.

| Provider / tier | Volume source | Delay | Calls | History | Price (last known; VERIFY) | Verdict |
|---|---|---|---|---|---|---|
| **Massive (Polygon) Stocks Starter** | consolidated | 15 min | unlimited | 5 y | ~$29/mo | **RECOMMENDED** — only cheap tier with the full tape; grouped-daily + snapshot/all fit the two whole-market calls |
| Massive Stocks Advanced | consolidated | real-time | unlimited | 10 y+ | ~$199/mo | upgrade path ONLY if the soak proves the delay costs the edge |
| Alpaca Market Data (free) | **IEX only** | real-time | 200/min | 5+ y (IEX) | $0 | prototype only; RVOL from 2–3 % of the tape is not RVOL |
| Alpaca Algo Trader Plus | consolidated (SIP) | real-time | 10k/min | 5+ y | ~$99/mo | viable; dearer than Starter for what v1 needs |
| Tiingo Power | IEX intraday, consolidated EOD | real-time (IEX) | 20k/h | 30 y EOD | ~$10–30/mo | EOD is fine, intraday volume is not |
| Finnhub free | varies | real-time quotes | 60/min | limited | $0 | 60/min cannot sweep 1,500 symbols every 5 min |
| Databento | consolidated | real-time | metered | deep | pay-as-you-go, $ per GB | too costly for a broad universe polled every 5 min |
| yfinance / scraping | unofficial | unknown | throttled | — | $0 | **rejected**: no contract, breaks silently, "a URL that works on a laptop proves nothing" |
| Finviz Elite | — | — | no public API | — | ~$40/mo | the INSPIRATION, not a data source |

The delay is a LIMITATION, not a defect: every row, API object and alert
carries `data_ts` (exchange time of the last closed bar), `provider_delay_min`
and `freshness`. §12 documents what a 15-minute delay means for a momentum
alert. Prices in the table are the last ones I know; the pricing page is
the authority and must be read once before the card is charged.

### Operating cost, monthly

| Item | Estimate |
|---|---|
| Massive Stocks Starter | ~$29 |
| Box: one extra container | ~250 MB RAM, CPU bursts of a few seconds per 5-min cycle; no new box |
| Postgres growth (daily bars for ~1,800 symbols + 5m bars for survivors + signals/alerts/outcomes) | ~100–200 MB/month; 5m bars for survivors pruned after 90 days like `candle_1m_retention_days` |
| Telegram | $0 |
| SMS (optional, Twilio, US) | ~$0.008/message; at 10 alerts/day ≈ $2.50/month per subscriber |
| Backfill for the harness (one-time) | included in Starter's 5-year history; ~1 hour of calls |
| **Total** | **~$29–35/month**; **~$199–205/month** if real-time is ever chosen |

---

## 4. Universe, scanner, setups, levels

### 4.1 Universe (`config/stock_universe.yaml`, tracked intent)

Rebuilt daily from the grouped-daily call; the day's snapshot is stored in
`sh_universe` so every scan names the exact list it ran on.

```yaml
rule: universe-v1
exchanges: [XNYS, XNAS, ARCX]        # NYSE, Nasdaq, NYSE Arca; no OTC
min_price: 5.0                        # USD, last close
min_avg_dollar_volume_20d: 20000000   # $20M/day
min_avg_shares_20d: 500000
include_etfs: false                   # §14 decision
exclude_types: [WARRANT, UNIT, PREFERRED, RIGHT, ADR_OTC]
max_symbols: 2500                     # hard cap; the scan refuses a bigger list
pinned: [SPY, QQQ]                    # witnesses, never candidates
```

Expected size with these starting values: roughly 1,200–1,800 symbols.

### 4.2 Scan pipeline, per cycle (closed 5-minute bars only)

1. **Clock gate** — two witnesses (§7) say REGULAR (or extended tier with
   alerts off). Otherwise the cycle writes a heartbeat `SKIPPED: <why>` and
   does nothing.
2. **Snapshot** — one whole-market snapshot call. Witness check: SPY's and
   QQQ's last-trade timestamps must both be within `provider_delay_min + 3`
   minutes of now; if either is older the feed is STALE and the cycle emits
   NO signals (Freshness Law: stale cannot become a positive).
3. **Coarse filter** (cheap, from the snapshot): `|%chg today| ≥ 2.0` OR
   `volume_so_far ≥ 1.5 × expected_volume_by_now`. Expected-by-now comes
   from each symbol's 20-day cumulative volume profile per 5-minute slot
   (`sh_volume_profiles`, built nightly), so 10:15 ET is compared with
   10:15 ET and not with a flat fraction of the day.
4. **Bars** — 5-minute bars for the day, plus 60 trading days of daily
   bars, for the survivors only. A symbol with a missing bar, a zero-volume
   bar during REGULAR, a bar whose `high < low`, a bar timestamp not on the
   5-minute grid, or fewer than 20 daily bars is REJECTED with that reason
   recorded. Nothing is interpolated.
5. **Families** (§4.3) evaluate each survivor; each returns PASS/FAIL per
   condition WITH the value seen (the existing scanner's rule).
6. **Validator** computes levels (§4.4), RR, and the final status.
7. **Ranking** (§4.5), persist `sh_scan_runs` + `sh_candidates`, open or
   update `sh_signals`, enqueue outbox rows.

### 4.3 Setup families — predefined, hard-capped at four for v1

No free-form conditions. Thresholds live in `config/stock_hunter.yaml`,
every one labelled `validated: false` until §9 flips it with a harness run
id. Adding a fifth family is a new versioned config, never an edit of a
family in place.

| Family | Direction | Conditions (starting values, UNTESTED) |
|---|---|---|
| `BREAKOUT_RVOL` | BUY | close of last 5m bar > prior 20-day high; RVOL(time-adjusted) ≥ 2.0; %chg ≥ +3 %; price > session VWAP; daily EMA20 > EMA50; day range ≥ 1.0 × ATR14(daily) |
| `BREAKDOWN_RVOL` | SELL | mirror: close < prior 20-day low; RVOL ≥ 2.0; %chg ≤ −3 %; price < VWAP; EMA20 < EMA50 |
| `GAP_CONTINUATION` | BUY/SELL | open gap ≥ 4 % (vs prior close) in the direction; first 30 min range held (no fill past 50 % of the gap); RVOL ≥ 3.0; price on the gap side of VWAP |
| `VOLATILITY_EXPANSION` | BUY/SELL | 5m ATR(14) ≥ 2.0 × its 20-day median at that slot; the expansion bar closes in the top/bottom 25 % of its range; RVOL ≥ 2.5; direction = sign of the expansion bar; daily trend not against |

Higher-timeframe confirmation (`confirmed_1h`, `confirmed_1d`): the 1-hour
bar containing the trigger closed in the direction, and the daily trend
(EMA20 vs EMA50) agrees. Shown as a column; a family may require it.

### 4.4 Levels — computed from verified bars, never typed in

- **Entry** = the trigger level (20-day high/low, gap edge, expansion bar
  extreme) plus a buffer of `0.1 × ATR14(5m)` in the direction. **Chase
  guard:** if the current price is already more than `1.0 × ATR14(5m)`
  beyond the entry, status = `MISSED` and no alert is sent.
- **SL** = the structural level (last 5m swing low/high before the trigger,
  or VWAP for gap plays), bounded to `[0.8, 2.0] × ATR14(5m)` from entry.
  Outside the bounds → `REJECTED: stop out of bounds`.
- **TP1** = entry + 1.0 R, **TP2** = entry + 2.0 R, where R = |entry − SL|.
  The ladder is a starting design: v7's evidence that fixed 2R failed on
  structural levels is a DIFFERENT population and does not transfer; the
  harness decides (§9).
- **RR** = (TP2 − entry) / R, and `min_rr: 1.5` rejects below it.
- Every level is rounded to the tick (0.01 ≥ $1) and stored with the bar
  timestamps it was computed from (`evidence.levels.from_bars`).

### 4.5 Score and rank

A score is for ORDERING a table, not for predicting; the label says so on
the page. `score = 0.35·z(RVOL) + 0.25·z(|%chg|) + 0.15·z(dollar_volume)
+ 0.15·(confirmations/2) + 0.10·(RR clipped to 3)/3`, z-scores within the
cycle's survivor set. Ties by dollar volume. The harness measures whether
score deciles differ at all; if they do not, the column is labelled
`ORDERING ONLY — no predictive value found (run <id>)`.

### 4.6 Statuses

`CANDIDATE` (passed coarse, failed a family — shown with the failing
condition) · `QUALIFIED` (passed family + validator; alert eligible) ·
`MISSED` (chase guard) · `REJECTED: <reason>` (data or level fault) ·
`STALE_DATA` (witness failed; never alertable) · then for signals:
`ACTIVE` · `UPDATED` (level moved by > 0.25 R, or TP1 reached) ·
`INVALIDATED: <reason>` (price closed back through the trigger, SL
touched before entry, RVOL collapsed below 1.0, session ended) ·
`EXPIRED` (end of REGULAR session) · `COMPLETED` (TP2 or SL hit, from
closed bars).

---

## 5. Data model — `sh_*` tables (new; nothing existing is altered)

| Table | Key / unique | Holds |
|---|---|---|
| `sh_bars` | `(symbol, tf, ts)` unique | OHLCV + `vwap`, `n_trades`, `session_tier`, `source`, `ingested_at`; tf ∈ {5m, 1h, 1d}; 5m pruned at 90 days |
| `sh_volume_profiles` | `(symbol, slot)` | 20-day mean cumulative volume per 5-min slot, `built_at`, `n_days` |
| `sh_universe` | `(date, symbol)` | the day's list with the liquidity numbers that admitted each symbol, `rule` |
| `sh_scan_runs` | `run_id` | job, tier, `started_at`, `finished_at`, `data_ts`, witness ages, counts (snapshot, coarse, survivors, qualified, rejected by reason), provider calls, status |
| `sh_candidates` | `(run_id, symbol, family)` | every evaluated row: direction, metrics, each condition PASS/FAIL with value, status, levels, score, `evidence` JSON |
| `sh_signals` | `signal_id` (`SH-<yyyymmdd>-<symbol>-<family>-<dir>-<hash8>`) unique | the qualified setup's life: first/last run, status history, current levels, `invalidation_reason`, `data_source`, `provider_delay_min` |
| `sh_alerts` | `(signal_id, kind, recipient)` unique | outbox: kind ∈ {NEW, UPDATE, INVALIDATED, COMPLETED}, channel, rendered text (no secrets), `status` PENDING/SENDING/SENT/FAILED/UNKNOWN, attempts, `provider_message_id`, timestamps |
| `sh_outcomes` | `signal_id` | from closed bars only: MAE/MFE at 15m/1h/4h/1d/5d, TP1/TP2/SL first-touch with bar ts, R multiple at horizon, `status` pending/partial/complete/no_data |
| `sh_provider_events` | id | every provider error, rate-limit, empty response, timestamp mismatch, with the endpoint and the HTTP status; the "pipe vs quiet market" ledger |
| `sh_heartbeats` | id | one row per job cycle (§2.3); the platform ages these (§7) |
| `sh_subscriptions` | `user_id` unique | enabled, channels (telegram/sms), directions, families, min_score, max per day, quiet hours; every change audited |
| `sh_config_versions` | `version` | the effective thresholds YAML as loaded, hash, loaded_at, `validated_by_run` |

`signal_id` is deterministic from `(session_date, symbol, family, direction,
trigger_level_rounded)`, so the same setup seen on two consecutive cycles
is the same signal (an UPDATE at most), and a crash-and-restart re-derives
the same id. The id's hash8 is over those fields only — never over time of
day — which is what makes the alert outbox idempotent.

Migration: `create_all` creates every `sh_*` table; no existing table gains
a column; `readyz` must still print `"schema":"MATCH"`. One append to
`TELEGRAM_EVENTS` (a Python list, not a column). CHANGELOG entry ships with
Phase 1.

---

## 6. Alerts — lifecycle, idempotency, message

### 6.1 Outbox, not fire-and-forget

1. The scan transaction writes the signal AND its `sh_alerts` row (PENDING)
   together. If the insert violates the unique key, the alert already
   exists: nothing is enqueued, and that is the duplicate suppression.
2. The delivery worker takes PENDING rows oldest first, sets SENDING, calls
   `notify.send_telegram` (user's bot) or `otp.send_sms`, then sets SENT
   with the Telegram `message_id`, or FAILED with the error and a backoff
   (30 s, 2 min, 10 min, then stop and show FAILED on the page).
3. A row found in SENDING after a restart is set UNKNOWN, never resent:
   Telegram's API is not idempotent, so a crash between send and commit is
   reported as "delivery unknown" rather than risked as a double message.
4. Recipients come from `sh_subscriptions` joined with a verified
   `TelegramSettings` whose `events.stock_hunter` is on. The operator
   channel (`BB_STOCKHUNTER_TELEGRAM_BOT_TOKEN` / `_CHAT_ID`, §14) is one
   more recipient, `recipient = "operator"`.
5. Per-user rate: `max_alerts_per_day` (default 15) and quiet hours; when
   the cap is hit the signal is still stored and shown, and one summary
   line says `N more qualified setups not sent (daily cap)`.

### 6.2 What an alert says (Telegram, HTML like the existing format)

```
🟢 BUY NVDA — BREAKOUT_RVOL · 5m (confirmed 1h ✓ · 1d ✓)
RESEARCH ALERT — NON-EXECUTABLE · no order is placed by anyone

Price 182.40 at 14:35:00 ET (closed 5m bar; data delayed 15 min)
Entry 182.55 · SL 180.90 · TP1 184.20 · TP2 185.85
R = 1.65 · RR 2.0 · Session REGULAR

RVOL 3.4× (20-day profile) · Δ +4.8% · $vol 1.9B · ATR5m 0.62
Evidence: close 182.40 > 20d high 181.95 ✓ · VWAP 180.10 ✓ · EMA20>EMA50 ✓
Catalyst: earnings in 3 days (provider calendar) — or "none found"

Signal SH-20261020-NVDA-BREAKOUT_RVOL-BUY-a1b2c3d4
Source Massive Stocks Starter · universe-v1 · stock_hunter-v1 (UNTESTED thresholds)
```

UPDATE messages say what moved and from what; INVALIDATED messages name
the reason and the bar that caused it; COMPLETED messages state TP/SL hit
from closed bars with the R result. No message is ever rendered from a
level the validator did not compute; a missing number renders as
`UNAVAILABLE`, never as a placeholder.

### 6.3 SMS (optional)

Same outbox, channel `sms`, 160-character form: direction, symbol, family,
price@time, entry/SL/TP2, signal id, "RESEARCH, not an order". Uses the
existing Twilio configuration only; off unless the user enables it in
`sh_subscriptions` and `NotificationPrefs.sms_enabled` is on.

---

## 7. Reliability, clocks, health

- **Health is a heartbeat with a staleness window** (Iron Rule 5). The
  platform reads the latest `sh_heartbeats` per job and says LIVE / STALE /
  UNKNOWN: `scan_rth` older than 10 min during REGULAR is STALE; outside
  REGULAR the expected cadence is the extended one; no row at all is
  UNKNOWN. The container's own `/healthz` exists for docker only and the
  page never reads it.
- **A clock needs two witnesses**, applied to a market with a bell: the
  session state comes from the NYSE calendar library (`exchange_calendars`,
  one new dependency, DST and holidays per year) AND the provider's
  market-status endpoint. If they disagree (early close, unscheduled halt,
  a calendar not updated) the state is UNKNOWN and no alert is sent; the
  disagreement is a `sh_provider_events` row and a line on the page.
- **Data freshness** is measured against the witnesses SPY and QQQ every
  cycle (§4.2 step 2), never assumed from the provider's HTTP 200.
- **Retry without duplicates**: provider calls retry with backoff inside a
  cycle; a cycle that cannot finish writes `status: INCOMPLETE` with what
  it got and emits no alerts (a half-scanned market cannot say a symbol is
  the top mover). Alerts retry through the outbox (§6.1).
- **Rate limits** and 429/5xx are recorded with the endpoint; three
  consecutive failed cycles raise one `system_alert` to the operator
  channel ("Stock Hunter: provider failing since 14:05 ET"), then silence
  until it recovers, which is also announced once.
- **Stale prices are never substituted**: a row whose last bar is older
  than one slot shows `STALE (age)` and cannot be QUALIFIED.
- **Persistence**: every run, candidate, signal, alert and outcome is a
  row; the page and the API read rows, never memory.
- **Independent of v7/v18**: separate container, separate heartbeat,
  separate log, separate provider; the platform's `/readyz` is unchanged.

---

## 8. API — `/api/v1/stocks/*`, read-only, API-key `read` scope

Every response carries `{"rule": "stock_hunter-v1", "as_of": <utc>,
"data_source": "...", "provider_delay_min": 15, "executable": false}`.
Numbers are floats; timestamps are ISO-8601 UTC with the exchange-local
time beside them where a human reads them. Pagination: `limit` (≤ 500) and
`cursor`. Documented in the FastAPI schema (`/api/docs` in dev) and in
`docs/STOCK_HUNTER_API.md` when Phase 4 ships.

| Method · path | Returns |
|---|---|
| `GET /api/v1/stocks/health` | per-job heartbeat with LIVE/STALE/UNKNOWN, witness ages, provider status, last run id, outbox counts by status |
| `GET /api/v1/stocks/runs?limit=` | scan runs (counts by status, duration, data_ts, tier) |
| `GET /api/v1/stocks/runs/{run_id}` | one run with its rejections by reason |
| `GET /api/v1/stocks/candidates?run=latest&direction=&family=&status=&min_score=&min_rvol=&tier=&q=&sort=&order=&limit=&cursor=` | the ranked table (the page's data); `sort` ∈ score, rvol, pct_change, dollar_volume, rr, symbol, data_ts |
| `GET /api/v1/stocks/candidates/{run_id}/{symbol}/{family}` | the detail view: every condition with its value, levels with the bars they came from, bars used, catalyst block |
| `GET /api/v1/stocks/signals?status=&since=&direction=&family=&limit=&cursor=` | qualified signals and their status history |
| `GET /api/v1/stocks/signals/{signal_id}` | the signal, its evidence at qualification, every update/invalidation with its bar, its alerts |
| `GET /api/v1/stocks/signals/{signal_id}/outcomes` | MAE/MFE/TP/SL audit from closed bars (or `pending`) |
| `GET /api/v1/stocks/alerts?since=&status=&recipient=me` | the caller's delivery ledger (never another user's) |
| `GET /api/v1/stocks/universe?date=` | the day's universe with admission numbers |
| `GET /api/v1/stocks/config` | the effective thresholds with `validated` flags and the run id that validated them |
| `GET /api/v1/stocks/performance?from=&to=&split=direction|family` | win rate, PF, expectancy, max DD from `sh_outcomes` — with n per cell and the Evidence Law label (`n<20 luck`, `<100 early`) |
| `GET /api/v1/stocks/stream` (Phase 4, optional) | Server-Sent Events: new run / new signal / status change, so the page can refresh without polling |

Session-auth (dashboard) routes: `GET /stocks` (page), `GET /stocks/{signal_id}`
(detail), `GET/POST /stocks/settings` (subscription, audited). Admin:
`GET /admin/stocks` (provider, heartbeats, outbox, config versions) and
`POST /admin/stocks/config` (loads a new YAML version, audited, never
changes a running family in place). There is no other POST.

---

## 9. Validation — what "production-ready" will mean

The Quant Lab Law applies in full. The harness `scripts/stock_hunter_backtest.py`
runs the SAME family code over stored history (no second implementation):

- **Data**: split-adjusted daily and 5-minute bars from the provider; the
  newest 20 % of the window is the FINAL HOLDOUT, spent once per
  experiment and recorded in `sh_config_versions.validated_by_run`.
- **Entry timing**: the signal is known at the close of the trigger bar
  PLUS the provider delay (15 min); the fill is the open of the next 5m
  bar after that, plus slippage. A fill that would have required the
  delayed price to still be inside the chase guard is a MISSED, not a
  trade — the delay is modelled, not wished away.
- **Costs**: commission $0.005/share (configurable, $0 for zero-commission
  brokers is also run), half-spread estimated from the bar's high-low and
  dollar volume, slippage 5 bps, both sides.
- **Metrics per family and per direction, never pooled**: n, win rate,
  profit factor, expectancy in R, max drawdown in R, MAE/MFE
  distributions, by session tier and by RVOL bucket — each cell with its n
  and the Evidence Law label. CANNOT SEPARATE is a valid cell verdict.
- **Selection bias** is disclosed: the number of threshold variants tried
  is on every report; variants are the predefined grid in the config.
- **Paper-alert soak**: two to four weeks live with alerts on, then a
  report of: alerts sent, duplicates (must be 0 by the unique key — the
  check is a query, not a hope), missed (qualified but not sent, by
  reason), delivery UNKNOWNs, invalidations, and outcomes against the
  alerted levels.
- **The verdict** is one of: ROBUST (a family passes OOS on both
  directions with n≥100 and PF>1.3 after costs), PROMISING (passes with
  n<100 — stays research), or **NO ROBUST EDGE** — which is a successful
  outcome, and the scanner then stays a research screener with its
  thresholds labelled accordingly. "Production-ready" is said only after
  the soak report, and only about what the report shows.

---

## 10. Implementation plan — six phases with exit gates

| Phase | Builds | Exit gate | Risk class (brother-developer scale) |
|---|---|---|---|
| **0 — Decisions** | this document; Shyam's answers to §14 | answers written in OPEN_ITEMS | — |
| **1 — Skeleton, no network** | `stockhunter/` package: settings (`BB_STOCKHUNTER_*`), provider interface + `FixtureProvider` (recorded JSON) + `MassiveProvider`, `sh_*` models, universe builder, volume profiles, two-witness clock, heartbeat, `python -m stockhunter.run --once --fixtures`; compose service; CHANGELOG + schema note; the non-executable tests (§2.4) | `pytest -q` green with the new tests; a fixture run writes a `sh_scan_runs` row with counts; `readyz` MATCH on the box | P3 (no execution surface) |
| **2 — Scanner** | coarse filter, bar ingest + integrity rejections, four families, validator, levels, score, candidates persisted with evidence; `config/stock_hunter.yaml` v1 (all `validated: false`) | fixture day reproduces a hand-checked candidate table; every rejection has a reason; a stale-witness fixture yields zero QUALIFIED | P3 |
| **3 — Signals + alerts** | signal lifecycle, deterministic ids, outbox, delivery worker on `notify.send_telegram` / `otp.send_sms`, `stock_hunter` event key, subscriptions (audited), operator channel, invalidation/update/completion messages | duplicate-injection test (same setup across 3 cycles → 1 NEW, ≤1 UPDATE); crash-between-send-and-commit test → UNKNOWN, not resent; a real Telegram test message on DEMO | P2 (money is not touched; a wrong message is a trust cost) |
| **4 — Read API + minimal page** | `/api/v1/stocks/*`, `/stocks` table + detail + settings, admin page; `docs/STOCK_HUNTER_API.md` | API smoke tests over every route; the page renders from fixture rows; API responses carry `executable: false` | P3 |
| **5 — Outcomes + harness** | outcome recorder, backtest harness with costs and delay, performance endpoint, holdout ledger | a harness run over ≥6 months of 5m history produces per-family, per-direction cells with n; holdout spent once and recorded | P3 |
| **6 — Soak and verdict** | 2–4 weeks of paper alerts on the box; soak report; thresholds flagged per §9 | the soak report exists with its duplicate query = 0 and its verdict; only then may "production-ready" be written | — |

Phases 1–2 can be built and demonstrated from fixtures before any provider
key exists. Phase 3 needs a key (Starter) for the live Telegram demo.
Every phase: `pytest -q` before commit, deploy by the standing line
(backup → migrate → restart → verify logs), `docker compose logs
stockhunter` as the witness, OPEN_ITEMS updated at every handoff.

What each phase does NOT touch: `app/routers/webhooks.py`, `agents/`,
`pine/`, any model in `models/trading.py` or `models/platform.py` except the
one list append, v7, brain-v2, the executors, the reporters.

---

## 11. Acceptance criteria → where each is satisfied

| # | Criterion | Satisfied by |
|---|---|---|
| 1 | scans the configured universe, shows ranked candidates | §4.1–4.5, `/api/v1/stocks/candidates`, `/stocks` |
| 2 | traceable evidence and a valid timestamp on every candidate | `sh_candidates.evidence` with condition values and bar timestamps; `data_ts` on every row |
| 3 | invalid or stale data cannot generate a normal qualified alert | witness gate (§4.2.2), integrity rejections (§4.2.4), STALE_DATA status never alertable (§4.6) |
| 4 | Telegram alerts contain verified, calculated levels | §4.4 computed from stored bars; renderer refuses missing numbers (§6.2) |
| 5 | duplicates suppressed reliably | unique `(signal_id, kind, recipient)` + deterministic id (§5, §6.1); a soak query proves 0 |
| 6 | alerts auditable against outcomes | `sh_outcomes` from closed bars; `/signals/{id}/outcomes`, `/performance` |
| 7 | no Stock Hunter process can submit orders or control an executor | §2.4 tests, DB role, no POST surface |
| 8 | v7 and v18 unchanged | no file in their paths changes; separate container; the enforcing test lists the forbidden imports |

---

## 12. Limitations, stated before anyone asks

- **15-minute delay (Starter).** A breakout seen at 14:35 ET happened at
  14:20 ET. The chase guard and the harness both model this; expect more
  MISSED than QUALIFIED on fast movers. Real-time costs ~$170/month more
  and is only worth it if the soak shows the delay is what loses the edge.
- **Extended hours** are thin; the alerts are off there by default and the
  tier is printed on every row.
- **Catalyst data** (earnings dates, news) is only as good as the
  provider's calendar; "none found" means not found, not "no catalyst".
- **Corporate actions**: splits are adjusted by the provider's adjusted
  endpoints; a split on the day of a signal invalidates it (`REJECTED:
  corporate action`).
- **Halts**: a halted symbol shows no new bars; the staleness rule marks
  it STALE rather than guessing.
- **Short setups** are research alerts like the long ones; borrow
  availability and short-sale restrictions are not modelled in v1 and the
  harness report says so.
- **Thresholds are UNTESTED** until the harness runs; the page says so in
  the column header, and no number is called profitable before §9.

---

## 13. UI side — the list for the Finviz-style page (for after the backend)

Server-rendered Jinja on `dash/_base.html`, Tailwind, Chart.js, like every
other dashboard page; every number from `sh_*` rows via the same services
the API calls, never a second computation.

1. **Header strip (always visible):** Stock Hunter health (LIVE/STALE/UNKNOWN
   with age), session tier and exchange clock (both witnesses), data source
   and delay, last run id and its counts, config version with its
   `validated` state, the `RESEARCH — NON-EXECUTABLE` badge.
2. **Screener table (the Finviz view):** columns Symbol · Company · Price ·
   Δ% · RVOL · Avg $Vol · Intraday vol (ATR5m, day range/ATR) · Trend
   (EMA20/50) · Confirm 1h/1d · Family · Direction · Entry · SL · TP1 ·
   TP2 · RR · Score (labelled "ordering only") · Status · Data ts +
   freshness · Catalyst. Sortable on every numeric column, sticky header,
   row colour by direction, status chips, stale rows greyed with age.
3. **Filter bar:** direction, family, status, min RVOL, min Δ%, min $vol,
   min RR, tier, confirmed-only, symbol search; filters are URL query
   params so a view can be shared; saved views per user (later).
4. **Detail view (`/stocks/{signal_id}`):** the evidence table (every
   condition, PASS/FAIL, value seen, threshold), the levels with the bars
   they came from, a 5m chart with Entry/SL/TP1/TP2 and the trigger bar
   marked, the daily chart with the 20-day level and EMAs, the status
   timeline (qualified → updates → invalidated/completed, each with its
   bar), the alert ledger for this signal (sent/failed/unknown, recipient
   = you), the outcome card (MAE/MFE/TP/SL from closed bars or `pending`).
5. **Alerts page:** the user's deliveries with status and the reason for
   FAILED/UNKNOWN; "not sent — daily cap" rows; a "send test alert" that
   posts a clearly labelled TEST message (the one allowed write).
6. **Settings page:** subscribe on/off, channels (Telegram / SMS), families,
   directions, min score, max per day, quiet hours; every save audited and
   shown in the audit list below the form.
7. **Performance page:** per-family × per-direction cells with n, win
   rate, PF, expectancy, max DD, the Evidence Law label on each cell, the
   harness run id and holdout status; a "NO ROBUST EDGE" state rendered
   as a first-class result, not an error.
8. **Universe page:** today's list with the numbers that admitted each
   symbol, the exclusions by reason, the config that produced it.
9. **Admin card (`/admin/stocks`):** provider status and error ledger,
   heartbeats per job, outbox by status, config versions, the loader for
   a new YAML version (audited).
10. **Empty and failure states:** "market closed — next open in", "feed
    STALE since", "cycle INCOMPLETE — no ranking shown", "no qualified
    setups this cycle (N candidates, top rejection reasons)", never a
    blank table that could mean either a quiet market or a dead pipe.
11. **Mobile:** the table collapses to cards (symbol, Δ%, RVOL, family,
    levels, status) since the alerts are read on a phone.

---

## 14. Decisions for Shyam before Phase 1

1. **Provider tier:** Massive Stocks Starter (~$29/mo, 15-min delay) as
   proposed, or Advanced (~$199/mo, real-time)? Recommendation: Starter
   now; revisit after the soak.
2. **ETFs in the universe:** include (SPY, QQQ, sector ETFs become
   candidates) or stocks only? Recommendation: stocks only in v1; ETFs
   are the witnesses.
3. **Extended-hours alerts:** scan-and-show only (recommended) or alert
   too?
4. **Operator channel:** should an operator Telegram bot/chat receive
   every qualified alert in addition to subscribed users? If yes, the
   token and chat id go in `.env` as `BB_STOCKHUNTER_TELEGRAM_BOT_TOKEN`
   and `BB_STOCKHUNTER_TELEGRAM_CHAT_ID` (never in the repo).
5. **SMS:** enable at all in v1 (Twilio, per message cost) or Telegram
   only? Recommendation: Telegram only until the soak.
6. **Daily cap per subscriber:** 15 as proposed, or another number?

Once answered, Phase 1 starts on branch `claude/relaxed-franklin-8s5p9u`
with the first commit being the fixture-driven skeleton and its tests.
