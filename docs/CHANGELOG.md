## 5.247 — a read-only replay of every candle-scored outcome; the proof run of the candle repair as one guarded line

**No schema change. No migration. No route change. No engine changed.** Deploy: runbook block **AJ1** (rebuilds
`app` and `sweeper` so the script is in the image). Tools unchanged: `mt5_repair` 1.0.1, `mt5_compare` 1.0.2.

- **What was open (3 Dec):** the repair is applied in four periods and not proven; "19,976 lane observations born
  in the window" is the size of a population, not of the damage; and finding 1 of the five checks (the frozen
  resolver can credit a take-profit on the bar that fills the limit) was NOT MEASURED on real rows.
- **`scripts/outcome_replay.py` (new, read-only):** for each scored row of `lane_observations`,
  `session_candidates` and `decision_records` it reads the scorer's own candle window as it is TODAY and walks the
  frozen rules again. It prints, per table, lane and window class: SAME / CHANGED against the stored outcome (so
  the shifted weeks are counted by what would actually read differently, with every other week as the control);
  FILL-BAR TP, each put to the 1m candles inside the bar (TARGET AFTER FILL / TARGET NOT AFTER / CANNOT SEPARATE /
  NO 1m CANDLES); and a CONSERVATIVE reading (the fill bar may fill and may stop, not take profit) beside the
  stored win rate and sum of R. **It is a measurement of a possible rule, not a rule.** It writes nothing: the
  test parses the file and refuses `commit`, `add`, `delete`, `execute`; the frozen resolvers are not imported.
- **Its walk is pinned to the frozen engines:** 3,000 random series, both directions, must give the same outcome
  and R as `collector.resolve_detailed` and `ai_analyst._resolve`, and all four outcomes must be entered.
- **The proof run** (`agents/mt5_reporter/README.md`, "The proof run"): one guarded Windows line, one read line.
- **What it cannot say:** why a row outside the shifted weeks reads CHANGED (later bars, or the sweep-time window
  of finding 4); anything about v7's or v18's real trades, which are broker facts and were never scored on candles.
- Tests: `tests/test_outcome_replay_5247.py` (6).

## 5.246 — the Radar lists every tracked market, not only those the brain has a bias for

**No schema change. No migration.** Deploy: runbook block **AI1** (rebuilds `app` and `sweeper`).

- **Shyam, 2 Dec:** "this page do not have all assets". `/radar` built its rows from `MarketBias` only, so a
  symbol the brain never pushed a bias for had no row although the platform stores its candles.
- Now: bias symbols UNION `desk.tracked_symbols` (every symbol with stored candles), macro symbols left out as
  before. A row without a bias reads **`no brain bias` / "tracked by candles only"** in the Brain bias column and
  still shows the platform's own Live market column. **Nothing is inferred for it: no zone, no score.**
- **NOT MEASURED:** the page's time with about three times the rows (one snapshot a row). If it is slow on the
  box that is a finding to bring back, not to live with.
- Test: `tests/test_radar_all_assets_5246.py`.

## 5.245 — the repair tool no longer skips a market that was closed when the window opens, nor a whole series over one clock-change bar

**No schema change. No migration. No route change.** Deploy: runbook block **AH1** (rebuilds `app` and `sweeper`,
only because the two tool files are served from the image). Tools: `mt5_repair` 1.0.1 sha256 `77943cbca96119c351d4020440056a6be953707856a7ede93d97c591c5f7d675`,
`mt5_compare` 1.0.2 sha256 `789cd2f0f89a310c6aba6ce70c49c8c94521657b7e1270883dc9c10f28ec479f`.

- **The first dry run on the box (Shyam's pastes, 2 Dec; it changed nothing; the terminal list was the same after):**
  four periods, 150 series each. Planned: 37 series in autumn 2026 (crypto only), 0 in spring 2026, 3 in autumn
  2025, 0 in spring 2025. Skip reasons over all four: 413 "nothing held by the platform", **140 "MT5's history
  does not reach back before the window"**, **7 "1 MT5 bar(s) share a UTC time with another"** (BTC / ETH in both
  March periods). Rows planned in autumn 2026: overwrite 74,633, insert 6,247, remove 1,172, identical 4,425.
- **Cause 1 (read in the code, then shown by the paste):** the window opens on a Sunday 00:00 UTC and the read
  looks 13 h back, so no symbol that closes for the weekend has a bar before it. 1.0.0 called that a short
  history. 1.0.1 asks MT5 for the ONE bar before the window (`copy_rates_from`, count 1) before saying so. Some of
  the 140 may be truly short histories (1m a year back); the next dry run separates them.
- **Cause 2:** one bar in the hour the broker calendar springs forward converts to the UTC time of another. 1.0.1:
  a collision in the margin around the window is ignored (it is never sent); one on the window's FIRST or LAST UTC
  day NARROWS the window by that whole day and the line says `NARROWED ... that day is NOT repaired`; one anywhere
  else still skips the series. `mt5_compare` 1.0.2 only adds which UTC time collided (`collided`).
  **NOT KNOWN:** which server stamp is the true one in that hour, i.e. the instant the broker itself changes its
  clock. The narrowed Sunday stays as it is and is named open.
- **The read line of 5.244 hid every SKIPPED line and each period's count line** (a case-insensitive filter of my
  own). Replaced: only "nothing held by the platform" is hidden now.
- Tests: `tests/test_candle_repair_5244.py` 19 (a window opening on a closed weekend; a clock-change collision
  narrows; a collision mid-window skips).

## 5.244 — the candle WINDOW REPAIR (dry run by default) and OFFICIAL ACTUALS beside the calendar feed's own

**No schema change. No migration** (`quarantined_rows` of 5.241 holds the archive). Deploy: runbook block **AG1**
(rebuilds `app` and `sweeper`). The update itself moves no row; a repair happens only when the Windows tool is run
with `--apply`. Tool `mt5_repair` 1.0.0, sha256 `b6c0e9da8d8d182b3ffd0c74885b092b91ef4688ab212490fb393377228c13ed`.

- **What the comparison found (Shyam's pastes, 2 Dec, tool 1.0.1 run in Windows session 0, started no terminal):**
  - the live edge: 600 of 600 bars identical to MT5; the clock agreed on three witnesses;
  - a control week after both clock changes (9-13 Nov 2026): 88 of 90 series MATCH;
  - **the weeks in which the US and the EU clocks disagree: every 1m / 5m / 15m / 30m bar is stamped ONE HOUR LATE,
    in place of the right bar, for every symbol the platform holds there (crypto and FX included); 1h holds the
    correct series plus one stray bar a day in the closed hour; 4h and 1d MATCH.** 26-30 Oct 2026: 133 of 210
    series differ, 192,771 shifted rows. Mar 2026 and Oct 2025: the same picture where the platform holds history.
  - prices are never wrong: 0 DIFFERENT outside VIX. **Not explained:** VIX 15m in the control week, 215 bars
    differing by up to 0.65 (a futures contract; the roll is the suspicion, not a finding). **Also seen:** in Mar
    2026 the 15m rows the v18 account's terminal wrote for EURUSD / USDJPY / US100 / US30 are on the right time but
    18 to 540 bars are missing.
- **`POST /api/v1/market/candles/repair`** (`services/candle_repair.py`): the body is the AUTHORITATIVE set of
  closed bars of one symbol and timeframe for a window. The reply always carries the plan (platform rows,
  identical, would overwrite / insert / remove, examples). `dry_run` is true unless said otherwise. An apply, in
  one transaction: archives every row it will overwrite or remove into `quarantined_rows` under a
  `candle-repair-<UTC>-<6 hex>` batch, writes, reads the window back and answers what is STORED, and writes the
  audit log with the actor.
  - **Refused, nothing changed:** a timeframe outside 1m..1h; a window over 31 days; a window ending inside the
    last 48 h (the live edge is never touched); a bar off the grid, outside the window, duplicated or failing the
    push's own bar rule; fewer bars than 80 % of the platform's rows in the window (a short MT5 history must not
    wipe data); an apply without an actor, without a fresh backup file in `/backups` (under 6 h, the quarantine
    tool's gate), **or with a key whose owner is not an admin**. The dry run says `apply_allowed_for_this_key`.
- **`agents/mt5_reporter/mt5_repair.py`** (served at `/downloads/mt5-repair.py` with its `.sha256`): the
  comparison tool's own reading code, session guard and settings. Reads the window from MT5, sends it to the
  route, prints one line a series. Writes only with `--apply --yes --actor --backup-file`. It skips a series the
  platform holds nothing for, one MT5 has no bar for, and one whose MT5 history does not reach back before the
  window. One batch id a run, so a run is restored as one unit.
- **Restore:** `python -m scripts.quarantine_seed --restore candle-repair-...` (a dry run; it prints the apply
  line). Removed rows come back, overwritten rows return to their old values. **It does not delete rows the repair
  inserted** (they were never in the archive), so it is not a byte-exact undo; the backup is.
- **THE WINDOW MUST RUN FROM CLOCK CHANGE TO CLOCK CHANGE**, not Monday to Friday: a series stamped +1 h leaves its
  last hour past a Friday close, and 24/7 symbols are shifted through the weekend.
- **Official actuals (`services/news_official.py`, `GET /api/v1/news/calendar`, append-only).** Witnessed: 202
  released calendar events in 14 days, 0 with an actual (the feed never sends one), while the macro engine held 24
  of 33 US indicators with an actual from the official series, each tied to a calendar row. A released event now
  carries `official_actual` {value, unit, source, period, indicator} when the engine tied that indicator to THIS
  row (same title, same release instant) and its snapshot is under six hours old. The feed's `actual` is never
  touched. The reply gains `official` (rule, state, counts). US indicators only; other currencies get no key.
  The macro nowcast holds 8,578 BACKTEST rows and no live one, so no forecast of ours is shown: its skill test
  decides that, not this release.
- **Shyam, 2 Dec:** "as a bad asset do not block because then we can analysis." Nothing on the platform blocks an
  asset; the lanes and recorders keep every symbol. The bench of an asset is the bot side's and is his to tell it.
- **NOT VERIFIED:** nothing in the repair has run against Postgres or a real MT5 (tests are SQLite with a fake
  terminal; the row lock is a no-op there); its speed at 7,000 rows a series is unmeasured; two repairs racing on
  one window are untested. The first dry run on the box is the first real evidence.
- Tests: `tests/test_candle_repair_5244.py` 16 (full suite 2383 passed), `tests/test_official_actuals_5244.py` 2.

## 5.243 — the MT5 comparison tool refuses to attach across Windows sessions (found in W1, before the tool met a terminal)

**No schema change. No migration.** Deploy: runbook block **AF1** (rebuilds `app` and `sweeper`; only the served
tool file and the version change). Tool `mt5_compare` 1.0.1, sha256 `e8a56556ffb4e99c00de6902d70fcba0f0d27d6b9cfc24687df198991f74b8c9`.

- **What W1 showed (Shyam's paste, 2 Dec, read-only):** the reporter's terminal (IC Markets EU) runs in Windows
  **session 0** — a service started it — while the remote-desktop PowerShell is **session 1**, the same account.
  One terminal path was already running TWICE, once in each session. 5.242's guard compared only the owning
  account, so it would have answered "running, same account: attach" — and an attach from session 1 may start a
  second copy of the v7 trading terminal instead of joining the first.
- **The change:** `terminal_running` also reads the Windows session of each matching terminal and of the tool
  itself (`ProcessIdToSessionId`). No matching terminal in the tool's own session -> it refuses with a sentence
  naming both sessions, and nothing is attached. A session that cannot be read -> "cannot tell" (the existing
  NOTE), never "fine". Off Windows nothing changes.
- **A second check, after the attach:** the terminal's process ids are listed before and after `initialize()`; a
  terminal that exists only afterwards is named in a WARNING, printed twice (at the attach and as the last line).
  The tool does not close it.
- **How it is run instead:** in session 0, by a one-shot scheduled task under the service's own account, writing
  `--out` to a file that is read afterwards (`agents/mt5_reporter/README.md`). The account's password is typed at
  the Windows prompt, never in a command or in chat.
- **Still true:** nothing in the tool has met a real MT5. W1 was a read of the box, not a run of the tool.
- Tests: `tests/test_mt5_compare_5242.py` 31 (two new: other session refused, same session joined, unreadable =
  cannot tell, two copies across sessions; a terminal started by the attach is named).

## 5.242 — MT5 against the platform: the read-only comparison tool for the Windows VPS (audit acceptance criterion 1), and `before=` on the candles read route

**No schema change. No migration.** Deploy: runbook block **AE1** (rebuilds `app` and `sweeper`). Nothing on the
platform's data changes; the Windows tool only reads.

- **Why:** the audit's first acceptance criterion is still "platform candles = broker candles: NOT VERIFIED". Every
  check so far compares the platform with itself, and internal consistency is not correctness. Shyam, 1 Dec:
  "give for windows vps mt5 command".
- **`agents/mt5_reporter/mt5_compare.py`** (served at `/downloads/mt5-compare.py` with its `.sha256`, like the
  reporter). It imports the reporter beside it — the SAME settings, key and per-bar time conversion — attaches to
  the running terminal with no login argument, and makes only READ calls (`copy_rates_*`, `symbol_info*`,
  `account_info`, `terminal_info`); a test pins the set of MT5 calls, the absence of any trading call and of any
  HTTP verb but GET. It never selects a symbol into Market Watch and never prints the key.
  - Bar by bar on the UTC open time, closed and settled bars only, prices equal to within half a point:
    MISSING (MT5 has it, the platform does not) · EXTRA (the platform has it, MT5 does not) · DIFFERENT (with the
    size in points) · **SHIFTED** (the platform holds MT5's bar of N hours away — told apart as an extra row beside
    the series or a row in place of MT5's own bar; believed only when three rows show the same shift).
  - **The clock witness:** the newest closed 1m bar of a 24/7 instrument and of one FX instrument against three
    clocks — MT5's raw server time, the reporter's conversion, this machine's UTC — and the platform's newest bar.
    A disagreement blocks the verdict MATCH. It witnesses today's season only, and says so.
  - **Past windows:** `--from / --to`, and two named windows in a default run — the DST-mismatch week 26-30 Oct
    2026 (GOLD, SILVER, US100 on 15m and 1h) and the winter week 12-16 Jan 2026 (US100, GOLD on 1h) — with the
    broker's own daily break read from MT5 alone (the server hour that holds no 1h bar): the direct witness of
    which daylight-saving rule the server follows.
  - Verdict MATCH / DIFFERENCES FOUND / NOT COMPARABLE; a series that could not be read is NOT COMPARED and the run
    is then never MATCH. A guard refuses to attach when no running terminal matches, or it belongs to another
    Windows account (it would START a second terminal otherwise).
- **`GET /api/v1/market/candles?before=`** (append-only, optional): the newest `n` closed bars that open before a
  time, echoed in the reply — so a reader can page back; without it the route answers exactly as before.
- **What sent us here (Shyam's blocks G1 / G2, 1-2 Dec, read-only):** 3,833,305 candles; live edge on schedule; 0
  duplicates; 5 impossible bars (LTC 1d ×3 of 2011-12, BTC 1d and 4h of 2018-03-16 — the audit's five, MD-15).
  **Bars stamped INSIDE the New York 17:00 break for GOLD, SILVER, OIL, GER40, US500 exactly in the weeks when US
  and EU daylight-saving disagree** (1h: 12 each March, 4 each late October, year after year; 15m: 48 and 16), and
  for US100 / US30 1h on every Mon-Thu of two winters (Nov 2024-Mar 2025, Nov 2025-Mar 2026). The reporter has
  converted through New York + 7 h since its clock fix; the pattern is history written under the earlier rule (the
  European calendar; a scalar offset on a deep backfill) — one hour late, and where a correct copy came later, a
  second parallel series. `candle_report` agrees (55 of 59 timeframe comparisons agree; "every disagreement is in
  OLDER bars and the live edge agrees"; 2 shifted copies in BTC 1h). **Still platform data against itself: the
  tool above is the witness that decides.** Two accounts wrote the 15m history (…1228 from Mar to 7 Aug 2026 for
  EURUSD / USDJPY / US100 / US30; …4417 since 3-4 Aug) — the older stretch is inside the same question.
- **NOT verified anywhere but on fake data:** the tool has never met a real terminal; the PowerShell blocks have
  never run. Block **W1** (read-only) is read back before anything is downloaded or attached.
- Tests: `tests/test_mt5_compare_5242.py` (29).

## 5.241 — the tool that takes the seeder's fabricated rows out of the journal (audit DB-17, CRITICAL): dry run by default, backup required, archived not deleted, reversible

**Schema: ONE NEW TABLE `quarantined_rows`, created by `create_all` at startup. No existing table or column
changes. No migration script.** Deploy: runbook block **AD1** (backup -> pull -> rebuild -> verify). **Deploying
5.241 moves NOTHING: the tool runs only when Shyam runs it (AD2 dry run, AD3 apply).**

- **Witnessed on production (Shyam's block E1, 1 Dec 21:30 UTC) — the audit's numbers to the cent:** 80 signals with
  the seeder's id shape `SIG-YYYYMMDD-NNNN`, ALL created May-July (none after July: the shape names seed rows only):
  v18 approved 31 / rejected 21, v7 approved 22 / rejected 6. **53 trades linked to them, all on account row 4
  ("V18-AI"), tickets 90000001-90000079, +1,583.97** (v18 31 trades +1,163.39; v7 22 trades +420.58). That
  account's 73 real trades sum **-123.56**. Rows 3 and 5 hold no seed trade (150 real -327.41; 157 real -236.80).
- **`scripts/quarantine_seed.py`.** DRY RUN unless `--apply --yes --actor NAME --dump-file FRESH_BACKUP`.
  - **Selection is a conjunction no flag widens:** a signal only if its id fully matches the shape AND it was
    created before 2026-07-26 AND every trade linked to it carries a seed ticket (`900000NN`); a trade only if
    linked to such a signal. A seed-shaped id created later, a seed-shaped old signal with a real ticket, a real
    trade on the same account and a seed ticket on a real signal all stay (each is a test decoy).
  - **Totals guard:** refuses unless it finds exactly what was witnessed (80 as 31/21/22/6, 53 trades, +1,583.97,
    one account) — or the totals the operator has just read from his own dry run (`--expect-signals/-trades/-profit`).
  - **Archived, never blindly deleted:** in one transaction every selected row and every dependent row
    (`signal_events`, `decision_events`, `signal_attributions`, `desk_messages` by ticket) is copied as a full JSON
    snapshot into `quarantined_rows` (append-only: the ORM refuses UPDATE and DELETE), then removed from the live
    tables children first; three checks inside the transaction (archive = selection; live tables hold none; the
    account's remaining trades have the same count and sum as before); one audit row; commit only if all pass,
    else roll back and name the check. A `session_candidates` row pointing at a selected signal is a REFUSAL.
  - **Reversible:** `--restore BATCH` puts a batch back (parents first, each row read back against the archive).
  - **Reported, not moved:** the seeder's four calendar events (`--with-events` moves them and their reactions),
    its five `server_nodes` and three `brokers` (never touched: the pages judge them STALE / UNKNOWN since 5.239).
- `services/backup_gate.check_dump` — the backup acceptance check of `purge_users`, shared, unchanged in behaviour.
- **Limits, said plainly:** a reporter heartbeat that changes a real trade on that account between the tool's two
  reads makes check (c) fail and the move roll back — run it again; the archive guard is ORM-level (raw SQL could
  still edit it); the 80 / 53 / 1,583.97 path has run only as a refusal on the test database and on a throwaway
  PostgreSQL — **the dry run on the box is its first real witness.**
- Tests: `tests/test_quarantine_seed_5241.py` (10), also run once on PostgreSQL 16.

## 5.240 — audit batch 2: a READY plan no longer survives its stop (SE-01); old signals are not alerted as new (TG-01); admin and VPS health from heartbeats (UI-02, UI-03); each user sees only their own exposure (RM-05); an account that holds trades is not deleted (DB-06)

**No schema change. No migration.** No frozen engine, gate threshold, lane entry/exit, outcome recorder or risk limit
changes; nothing is deleted or edited in the database. Deploy: runbook block **AC1** (rebuilds `app` and `sweeper`).
**Approval:** Shyam's word of 1 Dec (19:37 and 19:50 UTC), as recorded under 5.239. Each fix has a regression test
that FAILS on 5.239. Register: sabuj14eu/brother-developer `docs/audit_2026-11/`.

- **SE-01 — READY is checked against the plan's own stop.** New read model `services/plan_validity`, called as the
  last step of the path that used to return READY (`planner._standing`): every stored CLOSED 15m bar since the plan
  was made is read (`closed_only`); BUY `low ≤ SL` / SELL `high ≥ SL` → **INVALIDATED** with the bar and its price,
  and the plan carries no levels. A window that is not fully stored → **WAIT, "stop state UNKNOWN"** — never READY on
  missing candles (Freshness Law). **The order type is decided ONCE**, from the last bar closed when the plan was
  made, and no longer flips LIMIT↔STOP with the live price; the traded-through guard in `live_opps` can therefore
  fire now. A display-only gate row `STOP_INTACT` is appended to the plan's gate trace.
  **What will be seen:** fewer READY plans (the audit measured up to 57 % of v18's approved plans with a stop touch
  inside the 12 h window); `decision.status` on `/api/v1/market/snapshot` can read `"INVALIDATED"`; at the deploy a
  live PINE row stored under the old order-type key ends once with "order type changed", and rows price has traded
  through leave the board with their reason.
  **NOT changed, on purpose (Shyam's decision owed):** the AI research lane's recorder (`ai_analyst.bot_snapshot`,
  `maybe_auto_rounds`) reads the plan AS COMPUTED BEFORE this check (`plan["_as_recorded"]`), so the recorded
  bot-lane population and what the frozen `_resolve` scores are exactly what they were — which means that record
  still says READY for a stopped-out plan. Limits: bid bars (a SELL stop triggers on the ask); the bar the plan was
  made in counts; holes are judged by `terminal_v18._gap_ok`. NOT done: SE-03/04/05, TP1-before-fill, the AI lane's
  own order-type flip, the readers that judge the Signal directly (`alignment`, `market_map`, `signal_lifecycle`).
- **TG-01 — a signal that fired more than 12 h ago is stored, not alerted.** `webhooks.alert_freshness` reads the
  payload's OWN time (`fired_at`, then `ts`, then `timestamp`) against `planner.SIGNAL_FRESH_H` (imported): older →
  no in-app alert and no Telegram, one `telegram_skipped` row with the reason and both timestamps. No own time →
  alerted as before and the row says none was given (never guessed). A payload the sender marks `backfill` is
  history even without a time. A 2-3 h broker-clock skew (EA-03) does not suppress a fresh alert — tested both ways.
  The Telegram message now prints **"Fired (sender's own stamp)"** and **"Received"** as two named lines when they
  differ by more than a minute ("Time:" alone was the receive time).
- **UI-02 — `/admin`, `/admin/servers`, `/admin/brokers`** judge health with the public page's `judge` (15 min,
  `engineering.HEARTBEAT_STALE_MIN`): STALE with its age, UNKNOWN when never reported; the summary line is counted
  from judged states; stored cpu/ram/latency are shown only for a LIVE row (they were seed-random); heartbeat
  times carry year and UTC. **On the box the operator's landing page goes from green to grey/amber — true.**
- **UI-03 — `/vps` shows "EA running / MT5 running" in green only inside the same 15 min window** the engineering
  board uses; older = STALE with age, the old values in grey as "last reported"; never reported = UNKNOWN (it used
  to print red "stopped" and 0 % for a row no agent had ever written). Page and board agree at 14 and 16 minutes.
- **RM-05 — exposure on `/desk`, `/live`, `/live/journal`, `/three-lane` is the reader's own.** `live_opps.
  user_exposure` scopes accounts and trades by user IN THE QUERY; `mt5_exposure` (platform-wide) is unchanged and
  stays the sweeper's read — session cards, the live board's Telegram reconcile and every gate compute what they
  computed (asserted row for row). **A user with no MT5 account now reads "MT5 UNKNOWN" and BLOCKED on their own
  pages** (before, they inherited the operator's state): fail-closed, and a product decision for Shyam.
- **DB-06 — `POST /mt5/{id}/delete` refuses an account that holds a trade or a copier link**, says how many, writes
  the refusal to the audit log with the actor, and points to Deactivate. An empty account is deleted as before.
  Limit: Deactivate is weak — a running reporter's heartbeat sets the status back; a soft-delete column is the
  schema option, not done.
- Tests: `test_audit_se01_5240.py` (10), `test_audit_tg01_5240.py` (12), `test_audit_ui02_5240.py` (15),
  `test_audit_ui03_5240.py` (10), `test_audit_rm05_5240.py` (9), `test_audit_db06_5240.py` (4).
- **Found by this batch and left open (OPEN_ITEMS):** `mgmt.panel` is a second cross-tenant read on `/desk` and
  `/chart` and feeds decision facts; the live-opportunity Telegram alert carries platform-wide account names and
  lots; stored session cards size lots from the platform's first master balance; `/api/v1/evidence/context`
  answers platform-wide; `dashboard.html` shows a trade latency with no age; no node or broker heartbeat sender
  exists, so those rows can never read LIVE.

## 5.239 — audit batch 1: seven things the platform said or stored that were not true (TG-02, DB-02, MD-01, UI-01, RM-01, API-02, RC-10) and the seeder's production guard (DB-17, code half)

**No schema change. No migration.** No gate, threshold, lane, engine, recorder or risk limit changes; nothing is
deleted or edited in the database. Deploy: runbook block **AB1** (rebuilds `app` and `sweeper`).
**Approval:** Shyam, 1 Dec 19:37 UTC: "you have master audit report so solve that", and 19:50 UTC: "most rules is
very old so permission approved for better performance" — recorded as his word for the audit's platform items.
Each fix below has a regression test that FAILS on 5.238. Register: sabuj14eu/brother-developer `docs/audit_2026-11/`.

- **TG-02 — a failed Telegram send is no longer recorded as sent.** `notify_user` returns what happened
  (`sent` / `failed` + class / `skipped`); the signal's timeline row reads `telegram_sent` ONLY when every attempted
  send was accepted, otherwise `telegram_partial`, `telegram_failed` or `telegram_skipped`, with attempted /
  accepted / failed counts and the failure classes (`HTTP 403 ×2`, `no answer (ReadTimeout)`) in the row's payload.
  A timeout counts as failed and is not re-sent. Rows written before this release keep their old words. A query
  that filters `stage = 'telegram_sent'` now sees only fully accepted fan-outs. NOT done: clearing a user's
  `verified` on 403, retries, a per-recipient delivery column (schema).
- **DB-02 — "stored: true" is true.** `attribution.record` and `spread_history.record_sample` lost an insert race
  with `db.rollback()`, which discarded the CALLER's pending rows (the signal, the earlier items of a decision or
  bias batch, the v7 heartbeat artifact) while the route still counted them. Both now use a SAVEPOINT, as
  `upsert_candles_report` already did. Four routes were affected: `/brain/signal`, `/brain/decision`,
  `/brain/bias`, `/brain/artifact` (v7_heartbeat). This is one door through which a mirrored row could be lost
  while the sender was told it arrived (the bot window's note of 1 Dec, §2).
- **MD-01 — a bar that cannot be a bar is refused, counted and never stored** (both candle doors): NaN / ±inf,
  a price ≤ 0, high below low, open or close outside low..high, a non-numeric or negative volume or spread. The
  reply gains `rejected_invalid`, `rejected_reasons` and `rejected_examples` (append-only; no key renamed or
  removed); `rejected_malformed` now also counts these, so the deployed reporter's "sent N, stored M" stays
  explained without an agent release. A bad bar never alters the bar already held. NOT refused: off-grid
  timestamps (a correct 4h/1d series has two seasonal grids — no refusal grid is defined) and old dates (broker
  history really starts in 1976). The five bad bars already stored (MD-15) are untouched.
- **UI-01 — the public `/status` page stops calling seed rows "ok".** New read model `services/public_status`: a
  health word only with a heartbeat inside `engineering.HEARTBEAT_STALE_MIN` (15 min, imported, not copied); older
  = STALE with its age; never reported = UNKNOWN; brokers (no heartbeat column exists) = UNKNOWN, their seed
  latency no longer shown. **On the box every node will read STALE (about 129 days) and every broker UNKNOWN,
  because nothing has ever sent these rows a heartbeat — the page is honest and not green until one exists.**
  `/admin`, `/admin/servers`, `/admin/brokers` (UI-02) and `/vps` (UI-03) are NOT changed; `public_status.judge`
  is ready for them. The seeder no longer stamps a heartbeat nobody sent.
- **RM-01 — the emergency stop is relabelled; what it does is unchanged.** Wording in one module
  (`services/stop_flag`): the button, banner, notification, Telegram alert (button and the sweeper's auto-trip),
  new audit rows and three marketing lines now say it is a platform record the v18 and v7 executors do not read,
  that it stops no trading by itself, and where the executors' own stop is. `docs/DEPLOYMENT.md` said executors
  poll the flag and that the button halts them — corrected.
- **API-02 — no one-time secret in a URL.** A new API key, a TOTP seed and an admin's temporary password were put
  in the Location of a redirect (access logs, browser history). Each is now rendered once in the body of the POST
  that minted it (`Cache-Control: no-store`); the GET pages no longer read the old query parameters. No store was
  added (four web workers: an in-memory one would lose the value). A browser refresh on the result page re-submits
  the POST and mints another — the browser asks first. A source scan test refuses a redirect built around a secret.
- **RC-10 — the Telegram page no longer shows the last four characters of the bot token** (it travelled in a
  redirect message and a JSON reply). It shows the bot's public id only.
- **DB-17, code half — `scripts.seed` refuses a production environment, with no override.** Refused when the
  settings or this process's `BB_ENV` say production (`prod` and `live` count). **The 53 fixture trades and 80
  fixture signals already in the journal are NOT touched: the list, Shyam's reading and the quarantine are the
  next step.** `docs/DEPLOYMENT.md` no longer tells an operator to seed production.
- Tests: `tests/test_audit_tg02_5239.py` (11), `test_audit_db02_5239.py` (5), `test_audit_md01_5239.py` (34),
  `test_audit_ui01_5239.py` (7), `test_audit_rm01_5239.py` (5), `test_audit_api02_5239.py` (4),
  `test_audit_seed_guard_5239.py` (9). 22 existing test files read a new API key from the page body instead of the
  redirect.
- **Left open, written in OPEN_ITEMS:** a production bootstrap (plans + first admin) now that the seeder refuses
  production; `/metrics?token=` (a long-lived secret a scraper may put in a URL); `/api/v1/heartbeat/trade` rolls
  the session back on a ticket race (looks benign, not verified); a pre-existing test-order dependence
  (`test_user_approval_5223` before `test_admin_notice_5226` fails 2 tests on 5.238 too).

## 5.238 — the AI chart window: the Terminal's "Ask AI" doors (your own model and key; an opinion, never a signal)

**Schema: THREE NEW TABLES `ai_model_keys`, `ai_chat_turns`, `ai_plans`, created by `create_all` at startup. No
existing table or column changes. No migration script.** Deploy: runbook block **AA1** (read-only witness), then
**AA2** (backup -> pull -> rebuild `app` AND `sweeper` -> verify). AA2 carries 5.237 too, so it REPLACES Z1.

- **Why (Shyam, 1 Dec):** "one page so I can add any model with an API key … I will not send picture, AI should read
  the chart from the terminal … when I ask entry SL TP for gold it analyses and gives entry … this AI page should work
  in the terminal window". Agreed with the bot window the same day (OPEN_ITEMS, 1 Dec 17:10 UTC).
- **THE LINE THAT HOLDS:** the AI reads and explains, it never trades. No lane, gate, desk, scanner, webhook,
  sweeper, executor, Telegram path, v7 or the brain reads these tables — a test reads every file of `app/` and fails
  if anything outside the AI window's own three files names them. No route turns an answer into an order.
- **The provider table (in `ai_ledger.py`, re-exported by `services/ai_providers.py`, because the one-door guard allows provider addresses in the ledger only)** — "any model" as one table: Anthropic, OpenAI, Gemini, DeepSeek, xAI, Groq, Mistral,
  OpenRouter, and "custom" (any OpenAI-compatible server; https and a PUBLIC address only, so a user's request can
  never make this server call its own database, the Docker network or the cloud metadata address). Pure shaping
  and reading; the key travels in a header, never in a URL.
- **`ai_ledger.call_chat`** — the ledger stays the ONLY place that calls a model: every attempt leaves an `ai_calls`
  row (lane `CHART_CHAT` / `CHART_TEST`). The provider's error BODY is never stored or returned (some echo part of
  the key in a 401) — only the HTTP status. Cost is left 0 and labelled "user key": it is not the platform's money,
  so it does not count against the platform's weekly budget; the user's own daily limit per model stops it instead.
- **The key:** accepted once, `encrypt_secret` at rest, never returned — not even its last characters (audit RC-10).
  Add, change, key replacement and delete each write the audit log with the actor. Delete wipes the key and keeps
  the row, so the plans it wrote keep their author.
- **`services/ai_chart.py` — one question:** the Terminal sends symbol, timeframe, visible range and the levels drawn
  (never a picture). THIS server builds the numbers from its own store: the research lane's BLIND market context
  (no bot decision, council or grade — so a plan is the model's own, never an echo), the last closed candles of the
  chart's timeframe plus 1h and 4h, each part with source, time and FreshnessStatus. The chat has memory (the last 8
  turns of the thread).
- **A plan (entry / SL / TP) is an "AI plan - not validated, not a signal":** the model ends every answer with a
  `PLAN:` line. **REFUSED_STALE** when candles, bias or news are not LIVE (the model is told PLAN_ALLOWED: no and why;
  a plan it writes anyway is stored as refused and never scored); **INVALID** when the levels are on the wrong side
  or the entry is more than 3 ATR from the last close; otherwise **ACCEPTED**. Every plan carries the stamps of its
  data (last closed bar per timeframe, bias and news with freshness, the snapshot fingerprint). Its levels and
  stamps are written once — an ORM guard refuses an edit or a delete.
- **Scoring (`ai-plan-score-v1`), on stored CLOSED 15m candles, when the scorecard is read** (not in the sweeper,
  whose memory is under watch): filled when a bar trades through the entry within 12 h else NO_FILL; stop first when
  one bar touches both (on the fill bar only the stop is read); TP1 = a win at its R; 24 h after the fill = EXPIRED;
  a hole in the stored candles = DATA_HOLE, never a result. No costs, no spread.
- **Scorecard:** per model, never pooled; each model cut by side × with / against the validated bias, n in every
  cell, LUCK under 20, about 100 to judge, CANNOT SEPARATE is a result. A paper population: it may PROPOSE a rule,
  only filled trades may justify one.
- **Routes (session login, NOT under `/api/`, so the CSRF origin check covers every POST):** `GET/POST
  /ai/models.json`, `POST /ai/models/{id}/update|delete|test`, `POST /ai/ask.json`, `GET /ai/history.json`,
  `GET /ai/plans.json`. Standard-access accounts are refused (the allow-list holds no button that spends); admin and
  full-access accounts may use them. The Terminal (2.19.0) is served under this site at `/terminal/` and calls them
  on the same origin; it holds no key.
- **The box must reach the provider:** AA1 checks that the app container can open https://api.anthropic.com.
- Tests: `tests/test_ai_chart_5238.py` (14); `tests/test_ai_ledger.py` (the one-door guard) still passes unchanged — the provider table lives in the ledger.
- **NOT built:** a picture of the chart (numbers first; the agreement made it optional) and any reading of an AI
  answer by anything else.

## 5.237 — after the 504s: the sweeper no longer reads "unhealthy"; its memory reading names background threads; one memory line a sweep

**No schema change. No migration.** Nothing the sweep does is changed; the web service is not changed at all.
Only the `sweeper` container needs rebuilding. **NOT merged until Shyam merges it.**

- **Witnessed after 5.236 (Shyam's pastes, 1 Dec 13:50 and 14:02 UTC):** four web workers of one age at about
  200 MB each, **0 worker deaths, 0 pool waits, 0 slow pages in 6,671 requests**, no dead processes under the
  master; the app container at 766 MB (it was 3.0-3.5 GB). The 504s' mechanism is gone.
- **`docker-compose.yml` — `sweeper.healthcheck.disable: true`.** Docker printed `sweeper | running | (unhealthy)`
  because the image's HEALTHCHECK asks port 8000 for `/readyz` and the sweeper serves no port. A status that can
  only be wrong is removed; the sweeper's health is its own last report (admin page; watcher `sweep_cadence`).
- **`sweeper.timed` files a memory gain under the step AND the background threads alive at that moment.** The
  first reading said `live_opps.sweep +271 MB` (1,677 -> 1,957 MB in one sweep) while the evidence-lab snapshot
  was computing for 545 s in another thread of the same process — so that step is NOT yet shown to be the cause.
- **`sweeper_proc.run_once` logs one `SWEEP MEMORY` line a sweep** (seconds, MB before and after, what gained),
  so the trend over an hour is in `docker compose logs sweeper` without another release.
- Tests: `tests/test_sweeper_followup_5237.py` (3).
- **NOT known yet:** whether the sweeper's memory levels off under its 3 GB limit or climbs to it (block Y3
  reads the container's restart count and its memory now).

## 5.236 — the 504s: the sweep leaves the web workers and runs in its own process; a worker is no longer killed for a 5 s pause; the economic calendar on a read route

**No schema change. No migration.** No gate, threshold of a lane or engine, recorder, reporter or ingest route
changes; nothing the sweep DOES is changed. **One new compose service (`sweeper`) and one changed start command.**
Deploy: runbook block **Y1** (it builds and starts BOTH `app` and `sweeper`), then **Y2** fifteen minutes later.

- **THE INCIDENT (Shyam, 1 Dec: "app signalmash most time 504 Gateway Time-out"), as witnessed on the box (blocks
  X1 and X2):** the app container at 190-280 % CPU; requests waiting up to 165 s on a route that costs 40 ms; about
  eight worker deaths in six hours, each logged as uvicorn's own pair "Waiting for child process [pid]" / "Child
  process [pid] died" — its supervisor KILLING a worker that did not answer a health ping within 5 s. The worker
  that ran the sweep was 26 minutes old with 26 CPU-minutes and **2.3 GB**; the two workers that never swept were
  sixty hours old at about 500 MB. The sweep ran as a thread in whichever worker won a file lock; that worker
  grew, paused, was killed with every request it held, and the lock passed to its replacement — 85 times in sixty
  hours (the 85 dead `python` processes under the master are the helpers those workers left behind).
- **`app/sweeper_proc.py` + compose service `sweeper`:** the same `sweeper.run_sweep`, the same 60 s pause, in a
  process that serves no request. `init: true`; **`mem_limit: 3g`** — why a sweep gathers that much memory is NOT
  known yet, so if it outgrows the limit the kernel stops that container only and compose starts it again; the
  box, the database and the web workers are not touched. The `app` service runs with `BB_SWEEPER_ENABLED=false`.
- **`--timeout-worker-healthcheck 30`** in the image's command (uvicorn's default is 5): a threshold moved on
  purpose and for this reason only — a busy worker is not a hung one, and the kill drops live requests.
- **`sweeper.timed` notes memory with time** (`rss_mb`, from /proc): the watcher `sweep_cadence` now also prints
  the sweeping process's memory before and after, and which steps gained it. That is the next finding, not a fix.
- **The admin page's sweeper line** comes from the sweep's own last report (`sweeper.process_status`: UP / STALE
  after 10 minutes / UNKNOWN), no longer from the `BB_SWEEPER_ENABLED` switch (a status from a setting).
- **`BB_TERMINAL_STATUS_PATH`** (set by compose to the shared `feedstate` volume for both services): the copy
  status of 5.235 is written by the sweep and read by the page — now two containers.
- **`GET /api/v1/news/calendar?hours_back=&hours_ahead=&impact=`** (key or brain secret; read-only; rule
  `news-calendar-v1`): the stored economic events with the feed's own `forecast`, `previous`, `actual` (null =
  UNKNOWN) and `calendar.state` FRESH / STALE / EMPTY / UNKNOWN. Shyam: "tell terminal make news like tradingview".
- **`deps.api_key_auth` writes `last_used_at` at most once every 300 s.** Every API call used to UPDATE and COMMIT
  the key's row: 131,711 writes of two rows in the six hours read.
- `scripts/ea_context_cut.py` (25 Nov, read-only, block W1) rides along; it is imported by nothing.
- Tests: `tests/test_sweeper_proc_5236.py` (6), `tests/test_calendar_and_key_write_5236.py` (3),
  `tests/test_ea_context_cut_5234.py` (5). One real sweep was run through the new entry point on a seeded database.
- **NOT verified here:** the two containers on the box; that 3 GB is enough for the sweep to finish its rounds
  between restarts; that the 504s end — block Y2 reads worker ages, deaths, slow pages and the sweep's memory.
  **NOT fixed:** why the sweep gathers memory; the 539 dead processes under `cryptohunter`; the Terminal's and the
  reporter's request rates (asked of their windows).

## 5.235 — Terminal v18 signals: the Terminal's recalculated Pine v18.12 fires, recorded here and measured on the platform's own candles

**Schema: ONE NEW TABLE `terminal_v18_signals`, created by `create_all` at startup. No existing table or column
changes. No migration script.** Deploy as always: backup -> pull -> rebuild -> verify logs. One new optional setting,
`BB_TERMINAL_KEY` (see below); without it the copy does nothing and the page says NOT CONFIGURED.

- **Why (Shyam, 28 Nov):** "this should automatically send signal to signalmesh and signalmesh record that … after a
  week we can check performance … main future plan no more pine signal if this work, because cost minimise". The
  SignalMesh Terminal 2.18.0 (sabuj14eu/DESKTOPINTERFACE, `docs/V18.md`) recalculates the Pine v18.12 on this
  platform's own closed candles for every live asset and records each fire with the Pine's alert string.
- **`services/terminal_v18.pull`**, run once a minute by the sweeper (fail-soft: the terminal being down costs this
  step only): GET `{BB_TERMINAL_URL}/api/terminal/v18/signals` with the operator header `X-Terminal-Key`, insert each
  fire not yet held. The terminal is read with GET only; it cannot write here, and nothing here writes to it.
- **`terminal_v18_signals` is its OWN table — never `signals`.** These fires came from no TradingView alert and no
  council, and no lane, gate, desk, executor or Telegram path reads them (Iron Rule 1). Kept apart so the two
  populations can be compared, never pooled (Evidence Authority). Append-only: an ORM guard refuses UPDATE and DELETE.
- **Performance is measured, not stored**: `/terminal-signals` (nav: Workspace → Terminal v18 Signals) scores every
  fire from the platform's stored CLOSED candles with the terminal's own score-v1 rule (restated in the module so
  the two sides are two witnesses): SMART_SCALP entered at the close, PULLBACK a limit entered by a later bar; stop
  first when one bar touches both; TP2 implies TP1; 48-bar horizon (12 h on 15m). Per engine and symbol, LIVE and
  BACKFILL apart, win rate and average R with the Evidence Law word (LUCK under 20, about 100 to judge). Phone
  layout: cards instead of the wide table.
- **`BB_TERMINAL_URL`** defaults to `http://signalmesh-terminal:8090` (the terminal container on the same Docker
  network). **`BB_TERMINAL_KEY`** = the terminal's COLLECT key (`SMT_V18_COLLECT_KEY`, terminal 2.18.0): it opens
  `GET /api/terminal/v18/signals` and no other terminal route — never the terminal's operator key. Generated once on
  the box and written to both `.env` files without being printed.
- **Fixes from the independent audit before release (28 Nov):** the 48-bar horizon counts STORED bars (a market
  break no longer leaves a fire OPEN forever); a HOLE in the stored candles (not a weekend, not a <= 2 h daily
  break) reads DATA HOLE and is never scored (Freshness Law); a push is not delivered until counted — the terminal's
  total is compared with the rows held and an older backfill is re-read; the copy status is a heartbeat shared by
  every worker (a file beside the sweeper lock) with its age, STALE after 5 minutes; one candle query per series,
  not per fire; avg R shows its n; "TP1 → EXPIRED" is named; malformed rows are skipped and counted; levels on the
  wrong side read NOT SCORABLE; the terminal's error text is shown to admins only.
- Tests: `tests/test_terminal_v18_5235.py` (12): copied once into its own table and never into `signals`; append-only;
  terminal down / unconfigured never raises; the collect key travels in a header; the scoring rules; horizon across a
  break; a hole is never a result; wrong-side levels; TP1 → EXPIRED; counts compared and an older backfill re-read;
  a malformed row skipped; the page with the sample-size word; the page needs a login.
- **Not verified here:** the page's look (the sandbox cannot load the page's stylesheet); the copy against the real
  terminal on the box; parity of the terminal's fires with the real Pine (`scripts/v18_parity.py` in the terminal repo).

## 5.234 — whose plan is it: the "brain plan" is the brain's own row; the EAs' newest plan is shown beside it under its own name

**No schema change. No migration.** No gate, threshold, lane, engine, recorder, reporter or ingest route changes;
nothing is written. One read model, one page, one optional query parameter. **Merged on Shyam's word of 25 Nov** ("No ask me do what is best token nearly end") —
the full suite ran here (2,147 passed); GitHub's own runners still start no job.

- **The fault (Shyam, 25 Nov: "Live brain trading it is not generate signalmash brain. it is come from EA").**
  `brain_view._plan` took the newest signal of ANY sender with status pending / approved / executed and the page
  called it "Latest brain plan". The NRTR EAs post several hundred plans a day under system `NQ-EA`; neither they
  nor the MT5 EA sensor (`mt5`) go through the council. So the "brain plan" was the EA's nearly always. The
  Terminal's BRAIN PLAN quotes this rule and reads `/api/v1/signals` (the newest rows of every sender), so it showed
  the same. One sender's fact under another sender's name.
- **`brain_view._plan`** now reads system `v18` only, and says who the sender is (`sender`); a session caller's
  call (id `SC-…`, mirrored by the brain under v18) is named as the caller's — and NOT as paper: block U2b on the
  box showed 24 `SC-` signals with the executor's own closed-trade reports, against the constitution's word. A symbol only an EA posted for has NO brain
  plan (NEVER_POSTED) — not the EA's.
- **`brain_view._other_plans`** (new key `other_plans` on the view): the newest plan of each OTHER sender for the
  symbol, one row a sender, under its own name, with LIVE / STALE by the same 12h lifecycle and the reward ÷ risk
  to the first target computed from the three prices. Printed under the plan box as "Other senders' newest plan —
  NOT the brain's".
- **`GET /api/v1/signals?system=`** — optional, exact (`v18`, `mt5`, `NQ-EA`). Without it the answer is unchanged.
  The Terminal is told (`docs/MESSAGE_TO_TERMINAL_2026-11-25_C.md`).
- **The labels claim nothing they cannot know.** A v18 row says "decided by the brain", not "judged by the
  council": the bot side's journal (25 Nov) shows two dispatch modes, `council_live` and `pinetrust_live` (the
  grade path, no council) — 16 of the 24 executed session-caller calls took the second.
- Tests: `tests/test_whose_plan_5234.py` (6). Run here: the full suite — see the line below.
- **Not verified here:** the look of the new lines on `/brain-view`; that the EA's rows on the box carry the
  statuses this rule reads (block U2a reads it); the Terminal's side.

## 5.233 — the long-term position card (desk page, Evidence Board, a read route for the Terminal); the sender cards on a read route

**No schema change. No migration.** No gate, threshold, lane, engine, recorder, reporter or ingest route changes; no
candle is written, moved or deleted. One read-only card on two pages; three read routes. **Merged with 5.232 on
Shyam's word of 25 Nov** ("2 yes approved … just finish emergency work and marge").

- **Why (Shyam, 25 Nov, showing a public "accumulation radar" for Bitcoin).** "we try to make forecast card 2/3 times
  fails so if you can make and show on desk page or somewhere and terminal can take and show each asset under
  indicator tab … we need card forecast for Evidence Board also." The earlier attempts failed for a reason this
  platform measured: its own tests of calling tops and bottoms ended NO ROBUST EDGE (Turning Point, 19 Nov). A
  card that prints a direction without an edge would lie with confidence, so this one measures and does not
  predict — and says so on its face.
- **`services/position_card.py`, rule `position-card-v1`.** Per asset, from this platform's own CLOSED DAILY candles:
  price ÷ its 200-day average (with the share of days in our own history on which that ratio stood lower than
  now); price ÷ its 200-week average; the weekly RSI (14, Wilder); its place in the 52-week range; how far below
  the highest bar WE HOLD, and how many days ago that was — said as "the history stored here", never as an
  all-time high.
- **What it refuses.** A score, a "confluence" count, a BUY or SELL word, a colour. Those lines are all computed
  from one price series: several of them agreeing is one fact seen several ways. A line that cannot be computed
  reads UNKNOWN (under 200 closed daily bars no 200-day figure is shown — the floor never lowers); a series whose
  newest daily bar is more than five days old is STALE and prints no reading. A fault is a card that says so.
- **Where it shows.** The desk page, under everything else, for the selected asset; the Evidence Board, as section
  E, one card per asset with a daily series (retired ones left out) — beside the macro and geopolitical evidence
  and added to neither. Each asset's card is cached for a quarter of an hour.
- **For the Terminal:** `GET /api/v1/market/position?symbol=` (one card, with the usual market block) and
  `GET /api/v1/market/positions` (every asset). And, on Shyam's yes of the same day, **`GET /api/v1/sources/senders`**
  — GROUP S of `/sources` exactly as the page draws it; `loaded: false` while the cards are still being counted.
  It holds no pooled figure to quote.
- **What it is not, and what would make it more.** Nothing reads it — no gate, lane, engine or bot (a test searches).
  Whether any of these lines says something about what price does NEXT is a Model Lab question: out-of-sample,
  with a holdout, able to end NO ROBUST EDGE. That work is not in this release and is not promised by it.
- **A test that failed for being right.** `test_security_verify_5225` asserted that the text "0 routes asked" does
  not appear — meaning "no check asked zero routes". With three read routes added the key check asked 50 and
  refused all 50, and "50 routes asked" contains that text. The check is now written as a whole number. No gate
  changed and nothing was let through: the security run itself read PASS on that line.
- **Tests:** `tests/test_position_card_5233.py` (7). Full suite: 2,140 passed and that one failed in the full run;
  after the correction its file passes (9), so 2,141.

## 5.232 — what the first reading of GROUP S on the box showed, and two things the Terminal found in our source

**No schema change. No migration.** No gate, threshold, lane, engine, recorder, reporter or ingest route changes; no
candle is written, moved or deleted. Two cards say what is true of their own sender; one key is APPENDED to the
market routes; one label on the desk page is corrected. **A draft — not merged, not on the box.**

- **Pine's signals are typed by their id.** On the box all 741 Pine v18 signals fell on one line, UNKNOWN: the card
  looked for the type in the payload's `type` and `signal` keys, and the brain's mirror of a Pine alert carries
  neither (its keys were read on the box, 25 Nov — none names a type). The id does: `PB-SELL-20261125103000`. So
  where the payload names no type, the letters before the id's first dash are the line — printed as the sender
  wrote them, `PB- (id prefix)`; only the two prefixes this platform already documents are spelled out
  (`SS-` SMART_SCALP, `SC-` session caller). We had assumed where the type lives instead of reading a row.
- **The MT5 EA sensor's card says its own sentences.** 5.230 printed the council's — "the council decides", "the
  brain's journal word" — for a sender that posts its own events straight to this platform (OPEN_ITEMS, 14 Oct;
  on the box its status words are cancelled / closed / pending). The builder now takes those sentences from its
  caller, so one sender's cannot be printed for another. The third instance of that fault in three days, and the
  first one closed in the code's shape and not only in its words.
- **`retired` on every `/api/v1/market/*` answer** (append-only; asked by the Terminal). `null`, or `{since, reason}`
  — the record of `engineering.RETIRED_SYMBOLS`, unchanged. No route said a symbol was retired, so the Terminal
  read US10Y as a quiet market. A record without a date or a reason retires nothing (fails closed), as before.
- **The desk's bias check no longer says "neutral/unavailable".** Found by the Terminal window reading our source:
  for a bias with no word the label printed NEUTRAL and NO WORD in one phrase. It now reads "has no word — NOT
  VALID, which is not neutral". The check's verdict (`ok`) is untouched; this is its label only.
- **Tests:** `tests/test_terminal_asks_5232.py` (3), `tests/test_signal_senders_5230.py` (the id prefix on both
  readers; each sender's own sentences). Full suite: 2,134 passed.

## 5.231 — what the box's own read (Q1, 24 Nov 22:54 UTC) showed: the recorder reads its stored rows once; a stop the sender's row says was moved is MOVED; the EA's card is one grouped read

**No schema change. No migration.** No gate, threshold, lane, engine, reporter or ingest route changes; no candle is
written, moved or deleted. What the recorder WRITES does not change. **A draft with 5.229 and 5.230 — not merged, not
on the box.** Each item is one line of Shyam's paste of Q1.

- **W8 — the recorder's remaining cost was 1,699 small questions.** After 5.228 the pass measures 11 of 1,699
  pairs and skips 1,688 — and still asked the database, pair by pair, which row was stored: 7.7 s for the pass
  with 0.1 s of measuring, and 39 to 68 s inside a sweep. `reaction._newest_stored` reads the stored rows of the
  thirty days ONCE and picks the newest per (event, asset), the same choice `.order_by(created_at.desc()).first()`
  made. The test that runs the old loop beside the new one over four passes still holds: identical rows.
  **Not claimed: the sweep's new length.** On the box it read 152 s outside the nightly dump and 194–253 s inside
  it, with `collector.record_all` (54–75 s) now the largest step; that step is not touched here.
- **W7 — the NQ-EA's stop was MOVED, and the row itself says so.** `NQ:XAGUSD:NQ-P1795557600`: armed 20:20 UTC with
  its stop at 41.09 (the right side of a SELL at 40.899), placed, filled 20:55, and at 21:04 posted `sl_moved` with
  the stop at 40.882 — a lock below the entry. The row carries `risk 0.191`, the plan's own stop distance, and
  entry + risk is exactly 41.09. So `health_report` D3 now reads the row's own `risk`: when it puts the plan's
  stop on the right side and the stop shown is another, the sender moved it — named as moved, not failed. A row
  with no `risk` (v7's) says nothing of the kind and still fails; a `risk` equal to the distance shown proves it
  was sent that way, and fails. **Three verdicts in two days on one shape of row** — excused by a story (5.226),
  failed with another sender's fact (5.227), failed as unknown (5.229) — and the answer was on the row all the time.
- **The EA's card is one grouped read.** W7 counted 11,635 NQ-EA signals in thirty days — the EA is by far the
  largest sender. `signal_senders` no longer brings its payloads out one by one: the database groups them by the
  EA's own words and each group is counted n times through the read model's own classification; the row-by-row
  read stays as the fallback, and a test holds the two equal. The card for a REAL account says so in words.
- **The EA's card is named for what it is.** System `NQ-EA` is Shyam's three NRTR EAs — metal, crypto, forex — on
  his own account (this file's own record of 10 October, which we had not read before asking the bot side whose
  it was). The card says so, says they run outside the brain, v7 and every gate, and gains a third table: **one
  line per EA, by the magic number and version on its rows.**
- **`scripts/senders_check.py`, read-only** — the first witness of GROUP S on the box's own database: whether each
  grouped read works on PostgreSQL or falls back (with the database's own error), and every card with its lines.
  The tests run on SQLite; this is how the difference is seen instead of assumed.
- **GROUP C, one sentence.** The real account's text said no card measures anything that trades there. The NQ-EA
  names its account mode as real on its own rows and now has a card in GROUP S; the sentence says that, and that
  the rows do not state which login it is.
- **Tests:** `tests/test_followup_5226.py` (the moved stop, and a `risk` that proves nothing moved),
  `tests/test_signal_senders_5230.py` (a group of n is n plans; the two EA readers equal; the box check),
  `tests/test_reaction_skip_5228.py` unchanged and passing. Full suite: 2,131 passed.

## 5.230 — `/sources` gains GROUP S, the signal senders: a card for Pine v18, for the MT5 EA sensor and for the NQ-EA

**No schema change. No migration.** No gate, threshold, lane, engine, recorder, reporter or ingest route changes; no
candle is written, moved or deleted. One page gains one group; nothing on it decides, arms or reaches a bot.
**A draft — not merged, not on the box.**

- **Why (Shyam, 2026-11-24, on `/sources`).** "there have 2 EA send signal to web. so that performance i want to see,
  also i want to see card pine v18 also … all different, because then we can take their decision and update
  signalmesh for best performance." The page had one card per source of TRADES. Pine was on it only as the
  council's trades (A1), the MT5 EA sensor only as the trades an arm took on its alerts and a count of rows (A6),
  and **the NQ-EA — the metal scalper that has journaled its own plans here since 5.106 — had no card at all.**
- **GROUP S — SIGNAL SENDERS (`services/signal_senders.py`, rule `signal-senders-v1`).** One card per sensor, from
  its own rows in `signals` and nothing joined to them: **S1 Pine v18** (system `v18`, the session caller's rows
  left out), **S2 MT5 EA sensor** (system `mt5`), **S3… NQ-EA**, one card per account mode (demo / real / not
  stated). Each card: what was sent, on how many days, what became of it in the row's own status word, how many
  have an outcome and how many do not, the first and the last row.
- **No headline win rate, on purpose.** The page's first law is "one cell, never a pool". A sensor fires several
  kinds of signal and each is its own strategy (the constitution: PULLBACK is validated; SMART_SCALP's grades
  are anti-predictive), so a pooled rate would be the number the page exists to refuse. The rates are in two
  tables per card — **by signal type** (for the EA: **by plan kind**) and by instrument — one line per cell, each
  with its own count, Wilson interval, Evidence word and one neutral reading. No line is added to another,
  ranked, coloured or called best.
- **What an outcome is, said on the card.** For Pine and the MT5 sensor: the brain's own journal word for a signal
  it traded — a signal the council rejected has none, so a line's rate is "of those traded and closed", and the
  rejected ones are counted as WITHOUT an outcome, never as losses. For the NQ-EA: the EA's own word for its own
  plan, read by `ea_performance` unchanged (a win is "reached TP1", a loss is "hit SL" or a false break; a plan
  that never filled is neither).
- **No R is stored for a signal, so the break-even is the PLANNED one and is labelled so:** 1 ÷ (1 + the average
  planned reward-to-risk of the rows), assuming a win pays its first target in full and a loss its whole stop;
  costs are in no figure. A measured break-even and a net are UNKNOWN and are not printed as 0. Each card says
  where the MONEY of its alerts is (A1, A2, A4 for Pine; A6 for the MT5 sensor); for the NQ-EA money is UNKNOWN
  here — the platform joins no ticket to an EA plan.
- **Cheap, and it cannot take the page down.** Pine and the MT5 sensor are ONE grouped read each — the database
  takes the type words out of the payload, no payload leaves it; if a database refuses that read the same rows
  are read one by one (a test holds the two equal). A fault is caught and shown as a named fault in the group;
  a snapshot computed before this release reads NOT LOADED YET, never an empty group; every card and row is
  completed against one shape where it is served (the lesson of 5.218).
- **Not verified here: the look.** The page styles itself from a script this environment cannot load, so the
  group was read as unstyled HTML with sample rows — every card, table and sentence present — and not as it
  will appear. The first look on the box is the test of that.
- **Tests (`tests/test_signal_senders_5230.py`, 9):** types kept apart and a side not taken for a type; the planned
  break-even and UNKNOWN without a plan; the session caller's rows left out of Pine's card only; rejected is not
  a loss; the EA per account mode with its own words; stored rows reaching their own card; the two readers
  equal; the fallback and the named fault; the page rendered strictly with no control and no ranking word; an
  old snapshot and a thin card. Full suite: 2,130 passed.

## 5.229 — the health report speaks per sender; three read-only sections for what the first night on the box left open

**No schema change. No migration.** No gate, threshold, lane, engine, recorder, reporter or ingest route changes; no
candle is written, moved or deleted. One report line is split in two; one read-only tool gains three sections.
**A draft — not merged, not on the box.** From Shyam's paste of P2 (24 Nov, 22:16 UTC), the first reading of 5.228
on the box, and the bot side's fifth note.

- **A FAULT OF OURS, one day old: `health_report` D3 said v7's fact about another sender's row.** 5.227 printed,
  beside every stop found between the entry and the target, "v7 reports the stop AS PLACED and never rewrites
  it". On the box that night a second such row appeared — `NQ:XAGUSD:NQ-P1795557600`, system `NQ-EA`, SELL, entry
  40.899, sl 40.882 — and the line said of the EA what only v7's journal had established. The EA posts the same
  plan again on every event (armed, filled, tp1 …), so on ITS rows a stop that moved is entirely possible; whether
  this one moved or was sent that way is not known here. The line is now one sentence per sender: v7's keeps its
  words; any other system's says that it is NOT established and where the answer is read. Both still fail — a
  shape that should not be is a finding to ask about — and neither is explained by the other's fact.
- **`scripts.reply_witness`, three sections (`--only W6,W7,W8`), read-only:**
  - **W6** — the broker's contract as `instrument_specs` holds it, for the eleven instruments the bot side asked
    for (BTC, ETH, LTC, XRP and seven currency pairs) and the three it has witnessed. The table is written by the
    reporter's heartbeat; the tool says so, and says "NO ROW" where nothing was ever witnessed.
  - **W7** — every signal of thirty days with its stop on the wrong side, with what the SENDER's rows say: the
    payload's own `risk` beside |entry − sl|, its event and status words, and every post of that signal with the
    stop each carried. One stop on every post was sent that way; a stop that changes between posts was moved.
  - **W8** — what the reaction recorder still measures on every sweep after 5.228: the pairs, by reason, with the
    seconds each group costs. It measures and discards; a test counts the table before and after.
  The tool's last line now carries the version and the time, because three pastes in one evening lost their
  first lines.
- **Tests:** `tests/test_reply_witness_5227.py` (four added, 11), `tests/test_followup_5226.py` (the D3 test also
  holds the per-sender line). Full suite: 2,121 passed.

## 5.228 — the reaction recorder asks before it measures (the slow sweep); what it writes does not change

**No schema change. No migration.** No gate, threshold, lane, engine, reporter or ingest route changes; no candle is
written, moved or deleted. One function of one outcome recorder is changed, and the change cannot alter a row it
writes. **On Shyam's word of 24 Nov ("so finish 1 to 4 then marge"), merged together with 5.227.**

- **Why.** On the box `reaction.record_reactions` took 204 s of a 332 s sweep (K3, 24 Nov). It ran `measure_event`
  — four or five reads of the candle table — for EVERY (event, asset) of the last thirty days on every sweep, and
  only then looked at the stored row and wrote nothing. The sweep runs in a thread of one of the four workers, so
  that cost was late lane resolution (late evidence), slow pages on that worker (`evidence/context` up to 23.3 s,
  `/dashboard` 69.3 s once) and a bias read on the bot side whose 15-second limit was only luck away.
- **Why "skip a complete row" was not enough, found while writing it.** The first design skipped a stored row whose
  two macro legs are both counted. On the box that skips almost nothing: US10Y is retired (no bar since 27 August),
  so EVERY row of the last thirty days carries a yield leg that reads UNKNOWN — each one "could still be upgraded"
  in principle, and each one was re-measured every minute for a leg that can never arrive. The retired leg, not
  the complete rows, is where the time went.
- **What it does now.** `_upgraded_legs` is read backwards. A stored row can be superseded only when (a) a leg it
  holds as not-counted measures as counted now, or (b) its yield leg reads OK on note-price bars and measures as
  CONVERTED now. Both need the fresh leg to come back counted, and `_leg` can only do that when the macro symbol
  has at least one bar around the event. So the pass reads the bar TIMES of DXY and US10Y once (5m and 15m, the
  thirty days), and a stored row whose candidate legs have no bar inside the widest window any timeframe would
  read (240 minutes before, 35 after) is not measured. Every other pair — never recorded, or with a missing leg
  that now has bars — goes through `measure_event` exactly as before, and `_upgraded_legs` still decides.
- **What is written does not change; `reaction-v1` is not renamed.** Same rows, same values. One difference in
  TIME, said plainly: the macro bars are read at the start of the pass, so a bar that arrives while the pass runs
  upgrades its row on the next sweep, a minute later, not this one.
- **What it does NOT fix.** A pair that has never produced a row (an asset with no candles, an event with no bar
  under it) is still asked every sweep, as before — skipping it could change what is written the day its bars
  arrive. How many of those the box holds is not known; `sweep_cadence` says after the deploy (runbook P2), and
  the number it prints is the measurement. Nothing is claimed about the sweep's new length until then.
- **Tests (`tests/test_reaction_skip_5228.py`, 3):** the implication for every combination of seven stored and
  seven fresh states on both legs and three kinds of stored yield base (7,203 combinations: whenever the old rule would
  supersede, the skip names that leg); the window is never narrower than `_leg`'s on either timeframe; and the
  old loop, copied into the test, run beside the new one over four passes on the same tables — a complete row, a
  blind row with no feed, a blind row whose feed arrives, a pair never recorded, an open window: identical rows,
  fewer measured. A deliberate break of the skip fails the first test. Full suite: 2,117 passed.

## 5.227 — a stop between the entry and the target is a WRONG stop, not a moved one; the second server's backup key opens ONE door; the read-only counts the bot side asked for

**No schema change. No migration.** No gate, threshold, lane, engine, reporter or ingest route changes; nothing here
reads a signal or a level, and **no candle is written, moved or deleted**. One report line is corrected, one
host-side program and one read-only tool are added, one Windows script is reworked. **A draft — not merged, not on
the box.** It answers the bot side's reply of 24 Nov (their W1, W2 and L1 blocks of 19:43–19:45 UTC), which Shyam
relayed the same evening with the words "Please solve".

- **A FAULT OF OURS, CORRECTED: `scripts.health_report` D3 called a wrong stop "MOVED INTO PROFIT".** The box's one
  odd signal (`v7-GBPUSD:AL-BUY-GBPUSD-1793151900`, BUY, entry 1.32977, sl 1.33, received already closed) has its
  stop above its entry. 5.226 reasoned that such a stop "cannot exist before the fill", named it a break-even move,
  and stopped failing it — an inference from a shape, and wrong. The bot side read its journal and its code: the
  stop was 1.33 **when the order was placed** (`core/sl_engine.py` rounds every stop to two decimals; it meant
  1.3294), the break-even move never rewrites the stop v7 reports, and so on every v7 row `sl` is the stop as
  placed. From 5.227 the row FAILS again, as the first production run had it, and the line beside it says what it
  is and that it is NOT a break-even or trailed stop. **The health report will print one FAIL in D3 until that
  signal is 30 days old (27 Nov, 02:08 UTC). That FAIL is true; the correction of the stop engine is the bot
  side's and Shyam's (stops are P0).** The test that held the wrong reading is rewritten and says why.
- **`scripts/offsite_door.py` — the only thing the Windows box's backup key can run.** 5.226's pull script used
  `scp`. The bot side read the Windows box: OpenSSH 9.5, whose `scp` speaks SFTP, so the key's line on the Linux
  box would have had to allow SFTP — and an SFTP key that may write its receipt back may write ANY file of its
  Linux user (`authorized_keys`, this checkout, the brain's, v7's). A key without a passphrase, kept on the
  machine the executors run on, must not be that. The key now gets no SFTP, no terminal and no forwarding
  (`restrict`), one source address (`from=`), and this program as its forced command. It answers three words:
  `last` (print LAST.json), `get` (stream the ONE dump LAST.json names, and only if the last run was good),
  `receipt` (read at most 4 kB of JSON, keep six checked fields, write OFFSITE.json). Anything else — another
  word, any argument, a path — is refused and logged. **The copy is slowed here to 4 MB a second** (their fourth
  point: it shares the line the orders use); the caller cannot raise it. It runs on the host with the system
  Python and imports nothing of the platform. The receipt is still not believed on its word: the watcher compares
  it with the dump's own sha256, and a test stores a receipt with another sha256 and reads AMBER.
- **`scripts/offsite_pull.ps1`, reworked for what the Windows box turned out to be** (their four points, each
  taken): no `scp`; a known-hosts file of its own, written once by hand from a fingerprint read on both boxes —
  the script refuses to start without it and passes `StrictHostKeyChecking=yes`, because `BatchMode` cannot answer
  the first-connection question; the dump is read as BYTES from the process (PowerShell 5.1's `>` re-encodes a
  program's output as text and would have damaged every copy — the sha256 check would have refused it nightly);
  the account is Administrator, the one every service there already uses. **Still NOT TESTED: it was written where
  there is no Windows.** What is held by a test: it calls no `scp` or `sftp`, and speaks only the door's three words.
- **`scripts/reply_witness.py`, read-only — our count beside each of theirs.** W1: their 25 one-hour bars (five
  instruments, one of each class, 26–30 October), found in our table BY THEIR FOUR PRICES, with the stamp we hold
  each under beside its true hour. W2: which of our VIX timeframes prints December's numbers (20.02 in the hour
  13 Nov 16:00; 21.57 in the hour 16 Nov 20:00), and five bars from before the roll for them to lay their own
  beside. W3: v7 signals with the stop on the wrong side, GBPUSD by its stop, whole-cent stops by instrument.
  W4: the platform's paper lane PLANS (`lane-cells-v2`) on GOLD, US100 and SILVER, by side and by the bias on the
  plan's first resolved bar, cut FOUR ways — WITH, AGAINST, NEUTRAL, NOT VALID — with n and distinct days in every
  cell and the Evidence word beside it; for 22–24 Nov, the last 30 days with and without the clock-change week,
  and all time. W5: first bar, last bar and count of every 1h, 15m and 5m series — the depth a re-send should
  reach. It SELECTs and prints; a test counts four tables before and after and searches the file for a write.
- **Added the same evening, after the bot side read the draft and the box answered L1 (still the draft):**
  - `scripts/offsite_pull.ps1` is **plain ASCII**. Windows PowerShell 5.1 reads a script without a byte-order mark
    in the machine's code page; the long dash is E2 80 94 there and 0x94 is a curly quote it takes as a double
    quote, so five `Fail "…"` strings ended early and the file would not have parsed (the bot side read the bytes).
    A test refuses any byte above 127. It also calls `ssh.exe` by its full path, not a scheduled task's PATH.
  - **`GET /downloads/offsite-pull.ps1` and `.sha256`** (`_AGENT_FILES`): the Windows box has no checkout, and a
    file reaches it the way the reporter does, with the hash computed from the same bytes. The script holds no
    secret. Served as `text/plain`.
  - `scripts/reply_witness.py`: W2 now asks whether the bar that holds the high CONTAINS December's hour (on the
    box it called the 4h bar of 13 Nov 14:00, high 20.02, "neither" — the label was wrong, the data was not); W3
    prints every system column with its count, so no row is silently outside it.
  - `tests/test_bias_word_5227.py`: the desk route gives a bias word — neutral, bullish or bearish — only when
    the bias is LIVE; a stale or absent bias leaves the route with no word. It answers the bot side's question
    about its nine "neutral" reads, and it is the join their new `bias_class` rests on.
- **What this release does NOT do.** It does not fix the slow sweep (`reaction.record_reactions` — still on
  Shyam's word); it does not send, move or delete a candle; it does not install the off-site pull (the
  `authorized_keys` line is written only after the Linux box's own `sshd` has been read — runbook L1).
- **Tests:** `tests/test_offsite_door_5227.py` (27), `tests/test_reply_witness_5227.py` (7),
  `tests/test_followup_5226.py` (one rewritten), `tests/test_bias_word_5227.py` (4). Full suite: 2,114 passed.

## 5.226 — a nightly backup that is verified, counted and watched; a restore drill in its own container; the candle history audit; the admin notice test

**No schema change. No migration.** No gate, threshold, lane, engine, reporter or ingest route changes; nothing here
reads a signal or a level. One watcher is ADDED to the health board (`backup_freshness`); four tools are added or
rewritten. A second watcher is added (`sweep_cadence`) and each sweep is timed. **Merged on Shyam's word of 24 Nov ("after
finish marge")**, after his pastes of H1, H3, H4, H5 and H6 were read. The line is runbook K1 — it also sets the
platform's own address in `.env` (it was the example address) and saves the old container's log before replacing it.

- **Why (Shyam, 2026-11-24, after 5.225 printed `5.225 production` and the security run ended FAIL 0).** Six items
  "before SignalMesh is declared production-ready": a scheduled backup with retention, integrity verification,
  failure notices and a copy off the server — top priority; Telegram notices for the admin account; the sweeper,
  the six exceptions and the host web server; the restore drill and the page timings, in a quiet period, memory
  watched, isolated; the historical candles with instruments, timeframes, exact dates and counts; one final table.
  "Do not delete or overwrite historical records without a verified correction plan." Nothing is.
- **`scripts/backup.sh`, rewritten.** The script that stood there dumped, deleted by AGE (`find -mtime +14
  -delete`), verified nothing and told nobody — a job that stops, or starts writing broken files, deletes its own
  last good backup on day 15. Now: the dump (custom format, lowest CPU priority) is written to `.partial`; it is
  renamed only after `pg_restore --list` has read its table of contents and found the tables that must be in it,
  and it is not under 60 % of the previous good one; a sha256 is written beside it; **retention is by COUNT of
  verified files, never by age**; a failure writes `LAST.json`, tells every admin through the platform
  (`scripts/backup_alert.py`) and deletes nothing. One run at a time (`flock`); refuses to start without room on
  the disk. It touches only `backups/nightly/` — never a hand-made `pre-*` file.
- **OFF THE SERVER is a setting, and until it is set the job says so.** With `backups/offsite.env` naming an
  rclone remote, the verified file is copied and its SIZE IS READ BACK from the remote ("the upload returned 0" is
  not "the file is there"; a test makes an upload that succeeds and leaves an empty file). Without it `LAST.json`
  reads `NOT CONFIGURED — this backup exists only on the server it backs up`. Which remote is Shyam's decision
  (cost, account, where the passphrase lives); the dump holds password hashes, addresses and the encrypted MT5
  credentials, so the remote must encrypt on this side.
- **`backup_freshness`, the tenth watcher** (`services/engineering.py`). On 24 Nov nothing had failed — the job did
  not exist, and nothing can report its own absence. So the backup is judged as every feed here is: by the AGE of
  the newest VERIFIED file. UNKNOWN (never GREEN) before any backup exists; AMBER at 26 h, RED with an incident
  at 50 h or when the last run failed; and **AMBER while the backup exists only on this server** — good is not a
  pass. It reads a directory and one JSON file; it runs nothing.
- **`scripts/restore_drill.sh`.** The V5 block restored into a scratch database INSIDE the production PostgreSQL —
  the live server's memory, WAL and checkpoints, on a box with 1.1 GB free. This starts a second PostgreSQL from
  the same image with no network, its own volume, 768 MB and one CPU; restores there; prints each table's count
  beside the live one; removes the container and the volume whatever happened. A watchdog logs available memory
  every 15 s and kills the drill under a floor; it refuses to start under 900 MB available or without disk for a
  second copy. It reads the live database once, by SELECT.
- **`scripts/candle_history.py`, read-only.** `candle_report` compares the timeframes at three moments; run twice
  46 minutes apart on the box it named a DIFFERENT disagreeing bar each time (VIX 1h 11:00 then 12:00; XRP 4h
  05:00 then 09:00) — the fault is a stretch of history, and a sample cannot date it. This compares EVERY 4h bar
  with its 1h bars, every 1h with its 15m, every 15m with its 5m; says for each disagreement whether reading the
  finer bars 1, 2 or 3 hours earlier or later makes them agree; joins them into runs with first and last stamp;
  counts bars stored twice 1, 2 and 3 hours apart against a control at 5, 7 and 11 hours; classifies every gap on
  15m, 1h and 4h (weekend · daily break · shared by 3+ instruments · isolated) and counts the bars; and confirms
  the last three days per instrument. **It says which two series disagree and by how many hours — it cannot say
  which is right; that needs a third witness and is the correction plan.**
- **A fault of 5.225, corrected.** The control `candle_report` gained for shifted copies asked "one and two bars
  either side of the hour" — on a 1h series that is 2 h and 3 h, sizes a broker-clock error really has. On the box
  it filed US100, US30, EURUSD and USDJPY under "coincidence" against a control that may itself have been copies.
  The control is now 5, 7 and 11 hours on every timeframe. Also: its "feed outage" class named US Labor Day
  (7 Sep) and the clock-change hour of 25 Oct as outages — it is now "shared silence (outage, maintenance or
  holiday)", with both ends dated.
- **`scripts/admin_notice_test.py`.** The only saved bot was under #3, a normal user; a registration notice goes to
  each ADMIN through the bot on that admin's own account, so none ever received one. The tool prints, per admin,
  whether Telegram reaches it and why not; with `--deliver` it sends a real test message, then calls the
  platform's own `announce_registration` for a made-up applicant and records Telegram's answer to every message,
  the account whose bot sent it and the chat it went to — and repeats that with every non-admin Telegram row
  removed. All of it inside one rolled-back transaction; only the messages are real.
- **`.gitignore`**: `backups/` (the box's `git status` showed it untracked after 5.225; it holds database dumps) and
  `docker-compose.override.yml` (the box's own: port 127.0.0.1:8100 and the Caddy service off — nginx on the host
  serves the site).
- **AFTER THE BOX'S PASTES OF 17:03–17:40 UTC (H1, H3, H4, H5, H6) — what they showed, and what was added for it.**
  - **`base_url` on the box is the example address, `https://app.yourdomain.com`.** Every link the platform writes
    is built from it: the login link in the "your account is approved" e-mail and the review link in the
    registration notice point to somebody else's domain, and the form-origin check accepts a post naming that
    host (the session cookie is SameSite=Lax, so an outside page cannot ride a session through it — but the
    exception should not exist). `security_verify` passed production four times without looking. It now FAILS on
    an address that is not HTTPS, is a placeholder or is local. The fix on the box is one `.env` line: runbook K1.
  - **The sweep is alive and slow, and nothing recorded where.** Watchers ran at 17:02:16 and 17:08:00 and not
    again by 17:13:30; the ten watchers together took 1.3–5.9 s. `sweeper.timed()` now wraps each sweep: a second
    thread reads the sweep's stack once a second and counts which function `run_sweep` is inside — it changes no
    step and no order. The watcher `sweep_cadence` reports "the previous sweep took N s · where: …" (AMBER over
    180 s; no incident — what to do about a slow step is decided after it is named), and a sweep over 180 s is
    logged as `SLOW SWEEP` with the same breakdown.
  - **The one "wrong" signal was sent that way, already closed**: a v7 BUY with its stop 2.3 pips above its entry.
    A stop between the entry and the target cannot exist before the fill — it is a stop moved into profit, and
    v7's policy moves to break-even at +1R. `health_report` now counts and NAMES such rows (INFO) and fails only a
    stop beyond the target or a target on the wrong side. Asked of the bot side, to confirm from its journal.
  - **"Manage with this 2 server" — the off-site copy is the second server's RECEIPT.** `scripts/offsite_pull.ps1`
    runs on the Windows box: reads `LAST.json`, pulls the newest verified dump, computes its sha256 there, writes
    `OFFSITE.json` back, keeps three. `backup_freshness` goes GREEN only when that receipt names a dump still held
    here with that dump's own sha256. **The PowerShell script is NOT tested** (no Windows where it was written).
  - **The candle audit, extended** after its first run: every 15m and 5m bar against 4h directly (1h and 15m agree
    with each other inside stretches where both disagree with 4h — two series shifted by the same hour pass every
    test against one another); **section W, a third witness** — the same hours on Binance, stored by the Crypto
    Hunter and stamped in UTC by the exchange, laid over our 1h and 4h bars at −2 … +2 hours inside the weeks the
    two clock rules differ, with a control on the last three weeks that must read "on time" and a margin an
    almost-tie cannot cross; and **a fault of the first version corrected**: it counted this broker's weekend
    closures of crypto in older years, and its daily break, as 30,619 "missing" bars. The report from the first
    run, with the correction plan, is `docs/CANDLE_HISTORY_2026-11-24.md`.
  - **Three of this side's own diagnostic filters were wrong** (runbook H4): `grep -r` does not follow the symlinks
    `sites-enabled` is made of; the header filter wanted `x-frame:` where the header is `x-frame-options:`; the
    exception filter wanted a colon after an error name that has none. K0 is the corrected block, and it runs
    BEFORE the deploy — a container's log is lost when the container is replaced, which is also why the six
    exceptions of the morning can no longer be read.
  - **Found, not changed:** the crypto hunter's container was "Up 4 weeks" — the deploy line rebuilds and restarts
    `app` only, so the hunters run the image they were started from. Whether the line should recreate them is a
    decision, not a side effect.
- Tests: `test_backup_5226.py` (15 — the script run as it is with stand-ins for the two containers; four ways a
  dump can be worthless, each kept out and announced; retention by count; an off-site copy that "succeeds" empty;
  the watcher in every state), `test_candle_history_5226.py` (5), `test_admin_notice_5226.py` (3),
  `test_followup_5226.py` (8 — the address, the moved stop, the sweep timer, the receipt).
- **Verified here, by hand, beyond the suite:** `backup.sh` against a real PostgreSQL 16 (three runs, `KEEP=2`: a
  real `pg_dump -Fc`, a real `pg_restore --list`, the third run removed the first; then a database missing a
  required table — refused, nothing removed, notice sent). `restore_drill.sh` against the same server in its
  no-container mode: a `.dump` and a `.sql.gz` restored and counted; a truncated dump FAILED; a watchdog abort; a
  refused start.
- **NOT verified, and said:** the drill's container lines (`docker run … --network none --memory …`) — no Docker
  daemon here; the script stops with NOT STARTED and its reason if any of them fails, and the first run on the
  box is their test. rclone against a real remote. Everything on the box.

## 5.225 — /admin/data answered 504: the dataset table is a snapshot, its clock is read live; and a verification tool that proves the gates on the live database and leaves nothing behind

**No schema change. No migration.** No gate, threshold, lane, engine, reporter or ingest route changes. Two admin
pages read differently; three read-only tools are added; and — from the first production run of those tools (the
block "THE FIRST PRODUCTION RUN" below) — production stops serving `/redoc` and `/openapi.json`, a worker that
loses the table-creation race at start asks again, the two hunters lose a healthcheck they could never answer, and
the Caddyfile holds the Terminal's route the box has carried since 6 Nov. **The line resets the box's Caddyfile
first** — only if it is byte for byte the file this release commits (its git blob is compared), because git
refuses to pull over a locally changed file even when the incoming one is identical:

    cd /srv/brotherbot && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && { [ "$(git hash-object Caddyfile)" != "efd83f85d457def5cce05bcd5fcb89f1becfb4fd" ] || git checkout -- Caddyfile; } && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)" && git status --short

- **Why (Shyam, 2026-11-24).** `https://app.signalmesh.dev/admin/data — 504 Gateway Time-out`, and an order for a
  complete security and health verification before the platform is called production-ready — "not only the
  Telegram and registration changes".
- **The 504, traced.** The page was "23 s, unprofiled" in OPEN_ITEMS since 10 Oct; the candle table then gained
  nine instruments and several back-fills. On every request it ran a DISTINCT over the whole table to find the
  datasets, a COUNT over each (the whole table again), a DISTINCT of `source` over each (again), and loaded the
  newest 5,000 bars of each of ~250 datasets as ORM objects — about 1.25 million objects a view. Its cache was
  keyed by the newest bar, so every 1m and 5m dataset missed it on every view, and it lived in one worker of four.
  `/admin/services` ran two more passes over the table for one line of text.
- **Measured before it was changed** (a local PostgreSQL 16, 4,114,000 bars in 238 datasets, an idle machine):
  `/admin/data` 18.5 s a view. **After:** 0.2 s for the first view (it says COMPUTING), 4.4 s for the scan in a
  background thread, then 0.1–0.8 s a view; `/admin/services` 2.0 s → 0.01 s. The box is slower and shared; the
  number that matters is its own — `scripts.page_timing --only /admin/data,/admin/services` after the deploy.
- **`app/services/data_health.py` (`data-health-v2`)** — the law of 5.130, a heavy read model is a snapshot,
  never a request. The heavy half (datasets, counts, sources, the integrity scan) is one grouped pass and a
  bounded five-column read per dataset, off the request path, shared through one `snapshot:data-health` row.
  The integrity numbers come from the SAME `backtest.validate_candles` as before (a test compares them with the
  ORM read), and the verdict words and thresholds did not move. The live half — the newest bar of each dataset
  and its schedule verdict — is one indexed lookup per dataset on every request: a ten-minute-old ON SCHEDULE on
  a 1m feed would be stale data in the present tense. The page says how old the scan is, and COMPUTING or FAILED
  with the error, never a blank. The scan is NOT warmed by the sweeper: the pass over the candle table is the
  expensive thing on a box shared with v7 and the brain; it runs on first ask and when a reader finds it older
  than twenty minutes.
- **`scripts.security_verify`** — the verification, on the live database, through the application's own routes.
  Every account it needs (pending, rejected, standard, full, admin, super-admin) is created inside ONE database
  transaction, used with a genuine session cookie and a genuine API key, and the transaction is rolled back; the
  last section counts seven tables before and after. It asks every login-gated route (139) as a pending and a
  rejected account, every API route (47) with a pending account's key, every route outside the standard list
  (122) as a standard account, every admin route as a full-access non-admin; suspends through the admin's own
  action and asks again with the same cookie and key; tries the five admin actions as a non-admin; posts a role
  to the registration and profile forms; lists every route with no login gate against a written public list;
  reads the kept accounts by id and fails on any approved account or admin nobody named; checks the settings
  (production, Secure cookie, secrets not the defaults, the seed passwords dead, security headers, CSRF origin);
  posts what the bots posted and requires no account, no code and one log row. **Every denial has a control
  beside it** — the same request from an approved account must succeed — because a tool that can only say
  "denied" proves nothing. `--deliver` also sends ONE real Telegram message per saved bot and ONE real email to
  the super-admin's own address, and reads Brevo's delivery statistics. Lines are PASS / FAIL / WARN / NOT TESTED;
  NOT TESTED is never counted as PASS; exit code 1 on any FAIL.
- **The tool was made to fail before it was trusted.** A test opens the approval gate on purpose and the tool
  names the pending session, the pending key and the candle write; another opens the page list and it names the
  closed pages and buttons — while the admin area stays shut, because that gate is the role and not the list.
- **`scripts.health_report`** — the engines and the database, READ-ONLY (a test spies every statement: SELECT and
  server settings only). It prints the platform's own watchers as the sweeper last recorded them (and whether the
  sweeper is recording at all), then per section: signals arriving by system; the decision stream of both
  systems; entry / SL / TP on the last 30 days' signals — the stop and the target on the correct sides of the
  entry for the direction; the signal history by month; trades opened and closed, closes without a time, MT5
  heartbeats; the performance statistics computed there and then with the pages' own functions; row counts and
  newest row of 22 historical tables; the schema guard, connections, long statements, lock waits, invalid
  indexes, the six largest tables; ingest errors of 24 h; the backups the container can see. A quiet market is
  not a broken engine: where a watcher already judges a feed on its market clock, its verdict is used, not a
  second opinion. What the database cannot show is printed NOT TESTED with what can show it (the arithmetic
  behind the levels lives in the brain and v7; a page drawing is `scripts.page_timing`; the Terminal has its own
  acceptance run; a backup is proven only by a restore).
- **`scripts.candle_report`** — Shyam's third list of 24 Nov: live candle updates, timestamps and time zones,
  M1 / M5 / M15 / H1 / H4, history, no stale / duplicated / missing candles, source and delay, market closures,
  "the actual last-candle timestamp and data age for each instrument". READ-ONLY. Section 1 is that table. The
  verdicts are the platform's own rules (Data Health's schedule rule on the feed clock; `_weekend_closure` and
  the learned breaks; `candle_audit.season_check` on 4h; `twin_check`'s one-hour-copy rule) plus two witnesses
  of its own, because internal consistency is not correctness: the newest bars of the 24/7 instruments against
  the server clock (a whole-hour error cannot hide there), and every 1h bar against its 15m / 5m / 1m bars and
  every 4h bar against its 1h bars at the newest hour, a week back and a month back — a timeframe an hour off
  does not agree with the others even though every stamp sits on a perfect grid. A test shifts older 1h bars
  by an hour and requires exactly that line; others delete an hour of 5m bars, copy a bar, add a future bar, stop
  a feed and put bars inside a weekend. NOT claimed: the reporter's own push delay (its log has it).
- **All three tools run on the box BEFORE this release is merged**, read from the pull request's branch and piped into
  the running container — the checkout and the running service are not touched:
  `git fetch origin <branch> && git show FETCH_HEAD:scripts/<tool>.py | docker compose exec -T app python -`.
  Shyam, 2026-11-24: nothing is PASS from reading code, and the merge waits for the report.
- **THE FIRST PRODUCTION RUN (Shyam's pastes of V1, V2, V3, V6, V7 — 2026-11-24, 13:28–13:40 UTC, the box on
  5.224) AND WHAT IT CHANGED HERE.** The report with every line is OPEN_ITEMS, the entry "THE PRODUCTION REPORT" of 24 Nov. Two
  kinds of thing came back.
  - **Real, fixed in this release.** (1) *The route map was public in production.* `docs_url=None` only ever
    removed Swagger; FastAPI's `/redoc` and `/openapi.json` kept answering 200 with every route, the admin's
    included — found by asking the app, in both modes. All three are now off when `BB_ENV=production`. (2) *Four
    workers raced `create_all`* when 5.224 added a table: three tracebacks (`pg_type_typname_nsp_index`,
    `pg_class_relname_nsp_index`) and three workers restarted by their master. `init_db` now asks a second time;
    a second failure is raised. (3) *Both hunters print "unhealthy"*: the image's healthcheck asks
    `127.0.0.1:8000/readyz` of a process that serves no HTTP. Switched off for those two services (effective when
    they are next recreated); `health_report` D8 reads their own heartbeat tables instead. (4) *The Caddyfile on the
    box differed from the repository* by the five lines the Terminal's `scripts/setup.sh` inserted on 6 Nov. The
    repository now holds them, byte for byte (blob `efd83f8`, the one the box's `git diff` printed). `.gitignore`
    gains `.env.bak*` and `*.bak.[0-9]*` — the box has one of each, and the first is a copy of the secrets file.
  - **Real, NOT fixable from here — the box runs `BB_ENV=development`.** Consequences read from the code and the
    running app: `/api/docs`, `/redoc`, `/openapi.json` public; `/metrics` open to anyone unless a token is set
    (user, account and ticket counts); the application sends no HTTPS-only header; a wallet deposit is written
    `completed` instead of `pending`; an SMS code with no SMS provider is PRINTED INTO THE LOG instead of dropped.
    One line in `.env`, Shyam's to change: runbook G1.
  - **The tools' own faults — a verdict for the wrong reason is worse than none.** `security_verify` passed
    `/metrics`, the API documentation and the HTTPS-only header BECAUSE the box was in development (`or not
    is_production`): three checks that could not say no. They now judge what an anonymous reader is served,
    whatever the mode. `health_report` called eleven correct BUY signals wrong (tp2 `0.0` is "no second target",
    not a price); said "the sweep loop is stopped" on ONE reading of eight minutes (now PASS ≤ 5, WARN to 30
    with "read it again", FAIL beyond — one reading cannot tell slow from stopped); printed a negative statement
    age. `candle_report` read retired US10Y as four STALE feeds (retired instruments are now listed and judged by
    nothing); printed "299 holes" as one FAIL where the shown ones were one hour missing on every 24/7
    instrument and one instrument's daily break (now three classes: a feed OUTAGE — the same gap on 3+
    instruments, candles really missing, counted once; a DAILY BREAK — the same hour on 3+ days, nothing missing;
    ISOLATED — the rest); and called ADA and DOT 1m shifted copies (now with a control: the same test one and two
    bars either side of the hour — a copy from a clock error is a peak at 60 minutes, coincidence is level).
- Tests: `tests/test_data_health_5225.py` (6), `tests/test_security_verify_5225.py` (9), `tests/test_candle_report_5225.py` (7)
  and `tests/test_final_check_5225.py` (10 — one per finding above). The full suite caught the
  report tool crashing on an open incident (a row production has and the seed data lacks) before it was pasted
  anywhere, and a DATE column it could not read as a time; each section is now fault-isolated, any shape of
  "newest" is read as a time or as "never", and tests run the tool with both.
- **Not verified, and said:** the box's own timing of the two pages; and the tool's run on the box — its output
  there is the verification, not this entry.

## 5.224 — THE REGISTRATION GUARD: a bot's form post creates nothing and mails nobody; the emergency Registration Closed switch; the Telegram test checks the chat before it sends

**One new table, `registration_attempts`, created by `create_all` at start — no ALTER, no migration to run.** No gate,
threshold, lane, engine, reporter or ingest route changes; nothing here reads a signal or a level. The approval
system of 5.223 is unchanged: an admin still decides every account.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

- **Why (Shyam, 2026-11-24).** 5.223 on the box removed sixty accounts — three more had registered between the
  witness and the purge. None ever verified an address; all were form posts. 5.223 kept them out; it did not stop
  the form: each post still wrote a `users` row and made the platform send one code email through Brevo to an
  address nobody had proven. His order: registration stays OPEN for real people; a suspicious post creates no
  pending account and spends no email; refusals are logged for the admin; an emergency switch closes registration.
- **The guard** (`app/services/reg_guard.py`, `reg-guard-v1`) runs before a user row exists and before any email.
  A refusal writes one `registration_attempts` row and nothing else. In order: the admin's switch · a flood stop ·
  two HONEYPOT inputs nobody sees · the form's SIGNED TICKET (absent, forged, older than two hours, posted sooner
  than four seconds after the form was served, or already used) · a PROOF the page's script computes in the
  browser (about 260,000 short hashes, a third of a second; a client that does not run the page has no answer) ·
  posts per network address per hour · the visible QUESTION ("what is 4 + 7?"), bound into the ticket · the
  ADDRESS (syntax; reserved names; a built-in list of 204 disposable-mail domains; the admin's own block list;
  and whether the domain can receive mail at all — MX, else an address record — asked of DNS) · one address named
  at most three times a day · three accepted registrations per network address per day · twenty verification
  emails an hour for the whole platform. The counts are read from the log table, so the four workers share them
  (the old in-process "5 an hour" was up to twenty).
- **No outside service.** The bot protection is the ticket, the proof and the question — "CAPTCHA or equivalent".
  No visitor is sent to a third party and no key is needed. Said plainly: it stops form-posting bots, which is
  what the sixty were; a bot that drives a real browser and reads the question can pass, and then still has to
  verify a real mailbox and be approved by an admin. A third-party CAPTCHA is one template block away if it comes
  to that; it needs Shyam's own site key.
- **What the page says.** A reason a person can fix is said in words (the answer, the address, a limit, closed).
  A bot signature gets one sentence that names no check, with the attempt's number (`R-123`) for a real person to
  quote. It never says "code sent" when none was — that was the v4.92 fault and is not repeated to fool a bot.
- **A resolver needs a second witness too.** The DNS check believes "this domain does not exist" only from a
  resolver that can, in the same minutes, find gmail.com's mail servers. Found while testing: the build
  container's resolver answers NXDOMAIN to everything, and the first version of the check would have refused
  gmail.com. A resolver like that now reads UNKNOWN, and UNKNOWN never blocks a registration.
- **The admin is told when the address is VERIFIED, not at the form post.** A registration is complete when its
  mailbox is proven; that is when the notice (in-app, and on the admin's own Telegram bot) is sent, and only
  verified registrations are in the "decide now" panel and the menu badge. Changed from 5.223, which told the
  admin at the post — with bots posting, that would have been a notice per bot.
- **`/admin/registrations`** (menu: Registration guard): the switch; accepted and refused counts for 24 h and
  7 d, by reason; the most refused addresses; the last 200 posts with reason, address typed, network address and
  browser; the domain lists; and the registrations that passed and never verified, with a button that removes
  those older than N days — an admin's press, each removal audited through `delete_user`, never a timer.
- **Registration Closed** — `registration_open = off`, switched on `/admin/registrations` and on the Super Admin
  page, audited (`registration_switch`). Closed: the form is not drawn and a post is refused on the server.
  Accounts that exist are not touched.
- **Two holes closed on the way.** `POST /verify/resend` mailed a code to ANY address typed into it, account or
  not — an open door for spending Brevo mails on strangers; it now sends only to an account still waiting to
  verify, with a limit per asking address as well as per mailbox. And a phone number alone is no longer a
  registration: its code went nowhere (no SMS provider), so such a row could never be verified.
- **Telegram** (`notify.telegram_test`). On 2026-11-24 the box reached Telegram from host and container in 0.1 s
  (P1), so the `ReadTimeout` of 23 Nov is not a standing network fault; what the stored token and chat answer is
  T1 in the runbook, not yet pasted. In code: the test is now three steps and shows all three with Telegram's
  own words and seconds — token (`getMe`), chat (`getChat`: does this bot know this chat, i.e. was START
  pressed), message (a real `sendMessage`). A read-only call is asked twice before "no answer"; a message is
  re-sent only when the first request provably never left. "Connected" is still set by a delivered message alone.
- Tests: `tests/test_registration_guard_5224.py` (17 tests, 37 cases) — for every refusal: no user row, no email, no notice, one
  log row with its reason; a real post passes; a ticket works once; the address checks; the DNS reader on
  real-shaped replies and its second witness; the limits per address, per mailbox and platform-wide; the flood
  stop; the switch (and that a non-admin cannot press it); the resend route; the admin page; the unverified
  clean-up. Existing registration tests now post what a browser posts (`conftest.registration_fields`).
  Driven in a headless browser as well: the proof computed in 0.33 s, the honeypot box off-screen and out of the
  tab order, a too-fast post, a fill-every-field bot and a bare form post all refused with no row in `users`.
- **Not verified, and said:** the DNS check against a real resolver (this container has none that tells the
  truth) — the line after the deploy prints three domains; and no Telegram message was delivered from here.

## 5.223 — REGISTRATION IS A REQUEST AN ADMIN DECIDES; a user opens a short list of pages; the Telegram test says what Telegram said

**SCHEMA CHANGE — four columns on `users`.** `approval_status VARCHAR(24) NOT NULL DEFAULT 'PENDING_APPROVAL'`,
`approval_by_id INTEGER REFERENCES users(id)`, `approval_at TIMESTAMP WITH TIME ZONE`,
`access_level VARCHAR(16) NOT NULL DEFAULT 'standard'`, and the plain index `ix_users_approval_status`.
**The migration locks out every account that is not named in it** — that is its purpose. No gate, threshold, lane,
engine, reporter or ingest route changes; nothing here reads a signal or a level.

Deploy is NOT the standard line. The order is backup → build → migrate → restart → verify → purge, each step one
paste, after the read-only witness block: **`docs/RUNBOOK_USER_APPROVAL_5223.md`**. The migration is
`scripts.migrate_user_approval --approve <ids> --full <ids>` (it adds the columns and approves exactly the ids
named, one audit row each); run before the restart, the old code keeps serving on the new columns untouched, and
the new code starts on a schema the guard recognises. Started without it, the guard answers 503 with the ALTERs.

- **Why (Shyam, 2026-11-23).** About sixty accounts he did not recognise: random-looking emails, phones and
  countries. Traced in code, not on the box: `POST /register` wrote a `users` row for anyone who posted the form;
  the emailed code was the only step before a session (`/verify` called `_start_session`); nobody approved
  anything because no approval existed. Three things made that worse than it looks. (1) Every account could open
  every user page and press every button — `POST /api-access/keys/new` minted a WRITE-scope API key, which may
  post candles into the shared series; `/soak/start`, `/desk/ai-budget-reset`, `/desk/brief`, `/factory/run`,
  `/modellab/train` were open the same way. (2) The three alert fan-outs (approved signal, live opportunity,
  session cards) selected "every user not banned or suspended", so each unrecognised row received a notification
  row per alert. (3) The row was written BEFORE the address was verified, so a form post alone made an account.
- **Account status** (`app/models/user.py`): PENDING_APPROVAL · APPROVED · REJECTED · SUSPENDED. Three are stored
  in `approval_status`; SUSPENDED is APPROVED + the existing `is_suspended` — one fact, one column.
  `User.has_access` (APPROVED, not suspended, not banned) is the one question every gate asks; an unknown word in
  the column reads as no access. The model default AND the database default are PENDING_APPROVAL.
- **The gates, on the server** (`app/deps.py`): `_resolve_user` — a session is a user only while `has_access`
  (read on every request: a rejection or suspension takes effect on the next click, whatever cookie is held);
  `api_key_auth` — a key is only as good as its owner's approval; `current_user` — the page list below.
  `/verify` no longer starts a session for an unapproved account, `/login` answers a correct password with the
  status page and an audit row (`login_denied`), and the status is shown only after the password or the code
  proved who is asking. The Terminal inherits all of it: its sign-in probe is `/chart/levels.json`.
- **Page access** (`app/services/access.py`, `page-access-v1`): an ALLOW list for the standard user — Terminal
  (the two chart JSON routes), Trade Desk and its read-only sub-pages, v7 Desk, Live, Signal Feed, Signal History,
  Chart, and the user's own Profile / Security / Telegram / Support. Nothing that spends, records, trains, starts
  or mints. `access_level = full` opens every user page; the admin area is `role`, and no page changes a role. The
  dashboard menu draws from the same list (a test walks every menu entry against the gate). A refused page is a
  403 that says so. Seeded accounts are approved and full by an explicit line in `scripts/seed.py`.
- **Admin** (`/admin/users`, `/admin/users/history`, the user page; `app/services/user_admin.py`): pending
  registrations with Approve / Reject on the admin dashboard, the Users page and the Notifications centre, a count
  badge on every admin page; status filters with counts; suspend / reactivate; page access standard / full;
  delete; who decided and when on every row. Each decision writes its own audit row — `user_approve`,
  `user_reject`, `user_suspend`, `user_reactivate`, `user_access_level`, `user_delete` — with the admin
  (`actor = admin:<id>`), the user, the action and the time. Refused on the server: a non-admin; an admin's own
  account; a super-admin by a plain admin; deleting any admin; deleting an account that owns data or whose API key
  was used in the last seven days. A deleted account's audit rows are KEPT by name with the reference cleared.
- **Registration notice** (`user_admin.announce_registration`): every admin with access gets a `registration`
  notification (name, email, phone, country, time, status, the link to decide) and the same text on their OWN
  Telegram bot if they connected one — no new bot. What the stranger typed is HTML-escaped for Telegram.
  Approval and rejection each send the person one email; the decision is saved first, and a refused mail is said
  on the admin's screen, never hidden.
- **Alerts** go to approved accounts only: the three fan-outs filter on it, and `notify_user` sends no Telegram
  message for an account without access whatever the caller selected.
- **Telegram** (`/telegram`, `app/services/notify.py`). Three causes of "nothing happens" / "Send failed — check
  token/chat ID", all in the code: the token field was `type=password`, which browsers fill with the site's saved
  login password — then stored as the token; Save answered with no message at all; and Send test was a SEPARATE
  form that carried nothing typed, so it tested whatever was stored before. And `send_telegram` threw away
  Telegram's answer, so every failure read the same. Now: one form (Save and Send test both carry what is typed),
  a plain-text field with autofill off and a line that reads back what was pasted, a wrong-shaped text REFUSED
  rather than stored over a working token, a loading state, and `telegram_test` = `getMe` then a REAL
  `sendMessage` reporting the stage that failed and Telegram's own sentence ("chat not found" → press START).
  "Connected" is set only by a delivered message. The token is never rendered, returned or logged (the httpx
  request logger, which prints the URL and therefore the token at INFO, is held at WARNING).
- **Brevo** (`/admin/email`, `app/services/mailer.py`): the page names the mail route a send would use right now
  (provider, admin form or .env, key present) and the last send's record (`email_last`: when, through what,
  accepted or refused with the provider's words; recipient masked). "Check the Brevo key now" asks Brevo with the
  key IN SERVICE and answers ACTIVE or REFUSED — never the key. Not known from here and not claimed: whether the
  box's key is the one Brevo's warning names; the witness block and that button answer it.
- **Tools.** `scripts.migrate_user_approval` (above) and `scripts.purge_users --keep <ids>`: without flags a
  read-only audit of every account (verified, ever logged in, sessions, API keys and last use, what it owns, the
  registration IP); with `--apply --yes --dump-file <fresh backup>` it removes every account not on the list.
  Ids, never names; a missing id or an admin left off the list is a refusal; an account that owns data is left
  and named unless `--include-with-data`.
- **Three existing tests were changed, said here so nobody reads it as a loosened test.** Two asserted the
  behaviour this release removes: `test_smoke.test_registration_with_email_code` and
  `test_account_recovery_by_email` expected a session straight after the emailed code. One built an account
  directly and used its API key: `test_two_witnesses_542` now states that its second writer is APPROVED (the
  new gate refused the key, as designed).
- **Rehearsed before it was handed over**, on a local PostgreSQL 16 with a 60-account database built THROUGH the
  5.222 code: the witness block ran on the old code; the new code on the un-migrated table read DOWN with the
  four columns named; the migration approved exactly ids 1, 2, 3, 4, 14; the OLD code kept serving on the
  migrated table and a registration in that gap landed PENDING_APPROVAL; the purge with a real `pg_dump` removed
  56 of 61, kept the five, left no orphan row, kept 63 audit rows by name and touched no trade, MT5 account or
  API key of a kept account. A rehearsal is not the box: W1 in the runbook is.
- Tests: `tests/test_user_approval_5223.py` (27) — every row of Shyam's table on the server: a genuine session
  cookie and a genuine API key refused while pending; approve / reject / suspend / reactivate with their audit
  rows; a standard user on 16 closed pages and 9 closed buttons; a non-admin on every admin action; the menu and
  the gate as one list; fan-out and Telegram silence without access; delete keeping the audit trail; the purge
  tool's refusals; the migration on an old-shape table; Telegram at each failing stage with the token nowhere in
  an answer or a log; the mail route and last-send record; what a stranger typed in the form never inside an
  inline handler on an admin page (found in this release's own delete dialog during review, before it shipped).

## 5.222 — the raw-name tool MOVES the only copy of a bar to the canonical name (`--move-only-copies`); the US10Y retirement record gains today's fact

**No schema change. No migration.** No gate, threshold, lane decision or engine changes. **Deploying this release
deletes and moves nothing**: the tool runs only when Shyam runs it, with `--apply --yes` and a fresh backup.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

- **Why.** The dry run on the box (5.221, 2026-11-22) proved 97,243 of the 97,406 raw-name rows to be copies and
  LEFT 163 — every one "only under the raw name": the oldest hour of each fine-timeframe series (15m 4 bars, 30m
  2, 1h 1, 5m 12, 1m 57 or 58), because the canonical back-fill of 10 November ran about an hour after the raw
  one with the same depth. Deleting them would lose the only copy of 163 bars; leaving them keeps three dead
  names alive. So they are moved.
- **`scripts.remove_raw_name_series --move-only-copies`** (`candle_audit.move_to_canonical`,
  `raw_name_proof(...)["movable"]`). After the proven copies of a name are deleted, a row that is the only copy
  of its bar takes the canonical name when: the canonical series holds no bar on that stamp; the timeframe is
  finer than 4h (on 1d and 4h a lone row may be a late-stamp bar — the candle repair decides those); and the
  stamp lies where the old reporter's calendar and the broker's agree (`stamp_is_calendar_safe`: outside the
  weeks between the two clock changes). The unique key refuses the whole batch if a stamp was taken since the
  proof. **The canonical series GAINS those rows**; the tool prints its row count before and after. Same gate
  as a delete: `--apply`, `--yes`, a fresh backup naming the raw symbol. Without the flag the tool behaves
  exactly as in 5.221.
- **`engineering.RETIRED_SYMBOLS["US10Y"]`** gains one dated sentence (bot side's catalogue read, 2026-11-22):
  the v7 terminal lists a ten-year contract again (UST10Y_H7, TY_Z6_CFD), so "no successor" is no longer true
  of that terminal; the retirement stands, nothing pushes it, and a note price needs its own name first —
  with its suffix stripped it would be written under US10Y, which now means the yield.
- Tests: `tests/test_candle_cleanup_5221.py` gains 3 (8 in the file) — which stamps are calendar-safe; the only
  copy moves and the 1d row, the gap-week row and the other-volume row do not, the canonical count is
  before + moved, a second run does nothing; a move onto a stamp taken since moves nothing.

## 5.221 — TWO CLEAN-UP TOOLS: the candle repair gains `--rule prices | partner` for one series (DXY); a tool for series left under raw broker names (BNBUSD, DE40, DOTUSD)

**No schema change. No migration.** No gate, threshold, lane decision or engine changes. **Deploying this release
deletes nothing**: both tools run only when Shyam runs them, and delete only with `--apply --yes` and a fresh
backup that names the series. No page changes.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

From Shyam, 2026-11-22: "DXY's rows and the leftover BNBUSD / DE40 / DOTUSD rows. please finish this also."
Both were his decisions, held open since 10 and 21 November.

- **`scripts.repair_candle_copies --rule five | prices | partner`.** The default is unchanged — five identical
  values — and every run of 21–22 November reads the same. DXY's 47 wrong-stamp rows were left by it because
  their right-stamp partner holds another value: the volume only on 43, an open or a low as well on 4 dailies.
  `prices`: the partner holds the same four prices; its volume may differ. `partner`: a right-stamp partner
  EXISTS, whatever it holds — the wrong-stamp row is SUPERSEDED, not a copy, and the tool prints both rows'
  values for each before anything goes. **A wider rule takes exactly ONE symbol per run** (refused otherwise),
  and a row with no partner is never removed under any rule. `candle_audit.copy_proof(rule=…)` returns
  `superseded`.
- **`scripts.remove_raw_name_series --pairs RAW:CANONICAL,…`** (`candle_audit.raw_name_proof`). A row under a raw
  name is removed only when (1) the ingest folds that name into the canonical one TODAY (`canonical_symbol`), so
  it can never be written again — a name it does not fold is REFUSED; and (2) the canonical series holds the
  same bar: the same stamp and five identical values, or on 1d and 4h the same five values one hour away (where
  the repair left the bar). A raw-name row that is the ONLY copy of its bar is LEFT and named. The canonical
  series is never touched and its row count is printed before and after. `--rule prices` as above.
- **What a deletion costs here.** DXY under `partner`: four daily bars lose a second reading of their open or
  low (the kept bar is the one on the broker's own stamp; the removed values are printed and stay in the
  backup). The raw names: nothing — only bars the canonical series holds are removed.
- Tests: `tests/test_candle_cleanup_5221.py`, 5 — the default rule equals 5.215's; what each wider rule takes
  and that no rule takes a partnerless row; one symbol per run, and apply still needs `--yes` and a backup; a
  raw-name row is a copy only against the same bar (an hour away on 15m is another bar), a name the ingest
  does not fold is refused; the raw-name tool behind a stale, a missing and a good backup, the canonical rows
  unchanged, a second run deletes nothing. The 12 tests of 5.215 pass unchanged.

## 5.220 — `sender` on `GET /api/v1/trades` (append-only): who sent a v7 trade, from the read-time ticket join

**No schema change. No migration.** No gate, threshold, lane decision or engine changes. Nothing is stored:
`trades.signal_id` and attribution-v1 are untouched, and every old key of the route keeps its value.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

From the bot side's ask to the Terminal ("name the sender on LANELIVE trades as for the other sensors"), the
Terminal's finding that it cannot (195 of 195 trades read "not stated"; no route serves it), and Shyam's word of
2026-11-22: "Build sender".

- **Two keys appended to every row of `GET /api/v1/trades`:**
  `sender` — `{"sensor_system", "route", "engine", "rule": "v7-ticket-join-v1"}`, exactly what v7's own decision
  row says of the trade whose MT5 ticket it carries (the join `/sources` already makes); a key the row did not
  carry is `null`, never a default (a trade decided before v7 wrote a route reads `route: null`; a
  `pine_mirror` row with no sensor reads `sensor_system: null`). Otherwise `null`.
  `sender_state` — which fact a row's `sender` is: **JOINED** · **NOT_JOINED** (a trade of v7's account that no
  row names, or whose two keys disagree — listed on `/sources`) · **NOT_COVERED** (another account: the join
  is v7's account only; the council's trades keep their stored `signal_id`) · **NOT_LOADED** (the join is not
  computed yet after a deploy, or the trade is newer than the last compute — ten minutes; NOT a statement
  about the trade).
- **Why a second key.** The shape offered to the Terminal was `sender` alone, null "when no row carries the
  ticket". Building it showed a bare null would carry four facts. One word per fact; the Terminal's "not
  stated" should be printed for NOT_JOINED only.
- **Where it comes from.** The `source-cards` snapshot gains `senders` (v7's login, ticket → what the row
  says, and the unjoined tickets); `source_cards.sender_lookup` reads it. Off the request path like the cards;
  a fault in it reads NOT_LOADED and cannot take the route down (tested).
- Tests: `tests/test_trade_sender_5220.py`, 5 — one sender per ticket and null where the row said nothing; the
  four states, a newer ticket is NOT_LOADED, a compute that throws is NOT_LOADED; the route end to end with a
  LANELIVE row, a route-less row, an unjoined ticket and another account's ticket, every old key present,
  nothing written; the route answering with the join cold; one import and one call. Two pins of 5.217 moved
  with their reason (the builder returns `senders`; the trades route names the module).

## 5.219 — SOURCE CARDS: the lane engine `lane-live-v3` has its own card (A7); REGISTERED at the gate is not ARMED; a lane engine's trades cut by alignment and month

**No schema change. No migration.** No gate, threshold, lane decision or engine changes. Only `/sources` is
touched; nothing is written. Deploying deletes nothing. Carries the 5.218 fix (the box may still run 5.217).

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

From the bot side's message of 2026-11-21 ~22:40 UTC, relayed by Shyam ("also update this"): his decision — v7
trades the lane plan directly on demo, no shadow; `lane-live-v3` armed on 52834417; `auto-live-v1` paused (dry).

- **A7 — `v7 · lane engine (lane-live-v3)`**, cell `independent_bot × engine lane-live-v3 × LANELIVE`. Its own
  card, never pooled with `auto-live-v1` (same door, another engine, another stop). An engine the page has no
  name for is a second cell under ITS OWN name (`v7 · engine <name>`), never under auto-live-v1's.
- **What it is NOT, printed above its numbers** (quoted from the bot side, dated): it enters at MARKET after the
  touching bar closes (`entry` is that close; the lane's level is `level`) and has no 12 h / 24 h horizon, so its
  record is not the paper lane's. The paper cards of scalp-v1 and auto-v1 carry the pointer the other way: which
  demo engines trade this lane's idea, and that neither record is a forecast of the other.
- **Cut by alignment, by month, and by lane × symbol × side — n in every cell** (`trade_cuts`). The alignment
  is the word v7 wrote on its own decision row (`alignment`, one of the seven append-only keys of v7 `cfd6b39`);
  a row that carries none reads NOT RECORDED, never guessed from the side. Every line has its own Evidence
  word; a line under 20 is counts only. An empty cell is printed with n 0 and UNKNOWN.
- **A FAULT OF 5.217, FIXED: "ARMED" MEANT "REGISTERED".** The heartbeat's `independent_engines` lists what the
  source gate lets through. Whether an engine is armed or runs dry is a second switch on the bot box
  (`AUTO_LIVE_ARM`, `LANE_LIVE_ARM`) that the heartbeat does not carry — and tonight both engines are registered
  while one is dry. 5.217 and 5.218 would have printed ARMED on the paused `auto-live-v1`. Now (`engine_state`):
  the heartbeat's own `engine_arm` ({engine: "armed" | "dry"}) decides when the bot sends it (asked, append-only)
  — ARMED or PAUSED (DRY RUN); without it the card prints what was DECLARED, with who said it and when, as
  `PAUSED — DECLARED, NOT MEASURED` / `ARMED — DECLARED, NOT MEASURED`; an engine with no declaration reads
  `REGISTERED — ARM NOT REPORTED`. **A declared pause is withdrawn (UNKNOWN) the moment a decision row from that
  engine PLACES AN ORDER after it** — a dry engine places nothing (a later row that only closes an old position
  does not count). A stale heartbeat is UNKNOWN as before.
- Stored times are normalised to UTC (`_iso`), so a month or a day cut is UTC whatever zone the database
  session returns.
- Tests: 3 new, 3 moved with their reason (seven named cards; REGISTERED is not ARMED). 26 in the file.

## 5.218 — FIX: `/sources` answered 500 on the box (the session caller's card lacked one key); every card now has ONE shape

**No schema change. No migration.** No gate, threshold, lane decision or engine changes. Only `/sources` is
touched; no other page read this code. Deploying deletes nothing.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

- **SYMPTOM.** Shyam, minutes after the 5.217 deploy: `Internal Server Error - https://app.signalmesh.dev/sources`.
- **ROOT CAUSE.** GROUP B gains a fifth card when the brain's session-caller rows are mirrored. 5.217 built that
  one card as a hand-written dict beside the shared builders and left out the key `per` (net per plan). The
  template formats `per` as a number; Jinja's "undefined" is not `none`, so it reached the format and raised.
  Reproduced locally by adding session-caller rows to the seeded database: `'dict object' has no attribute 'per'`.
- **AFFECTED.** `/sources` only, and only where session-caller rows exist — which is the box, always. Nothing was
  written and no other page was touched.
- **WHY THE TESTS MISSED IT.** No test and no screenshot held a session-caller row, so the fifth card was never
  drawn before the box drew it. The 5.217 acceptance summary said "all cards render" of a page that had never
  rendered its conditional card. A path that only real rows reach was not seeded.
- **FIX.** `source_cards.complete`: every card is completed against one shape (`outcome_stats` on an empty list
  plus `CARD_EXTRAS`) where it is built AND where it is served, so a key a builder forgets prints UNKNOWN and can
  never raise. The session caller's card starts from the same `plan_block` as a lane card. The ticket ledger's
  account gets the same treatment (`ACCOUNT_SHAPE`; `label_differs` was missing on the council's account — it
  read as false by luck). The internal key `own` no longer leaves the builder (it is `extra`).
- **RISKS.** None to data. A missing key now reads UNKNOWN instead of failing loudly, so the shape test below is
  what keeps a forgotten key from hiding.
- **TEST PLAN (3 new, 23 in the file).** Every card has the same key set whoever built it (demo cell, second
  cell, empty door, lane, session caller); the page renders with session-caller rows through the real route AND
  under Jinja's `StrictUndefined` (any attribute the template reads that a card lacks raises in the test); the
  branches only real rows reach — the MT5 sensor HAS posted, a second cell beside a named card — are served from
  a snapshot and rendered strictly.

## 5.217 — SOURCE CARDS (`/sources`): one card per trade source, its win rate beside its break-even; v7 trades joined to their cell by ticket AT READ TIME

**No schema change. No migration.** No gate, threshold, lane decision or engine changes. Nothing is written by
this release at all: the join is done when the page is counted and stores nothing, so `trades.signal_id`,
attribution-v1 and every existing page's numbers are exactly as they were. Deploying deletes nothing.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

From Shyam's ask of 2026-11-21 and the bot side's `MESSAGE_TO_UI_SIDE_2026-11-21_SOURCE_CARDS.md`. Read-only:
one GET, no form, no button, no parameter. The OFF switch of the 10 November spec is NOT built.

- **`/sources` (EVIDENCE group in the menu), rule `source-cards-v1`** — `app/services/source_cards.py`,
  `app/routers/source_cards.py`, `dash/source_cards.html`. Three groups, never mixed:
  **GROUP A — demo execution, in account money:** A1 Brain council (account 52901228) · A2 v7 council forward ·
  A3 v7 own engine `auto-live-v1` · A4 v7 raw Pine mirror · A5 v7 route not recorded · A6 MT5 EA sensor (shown
  when it has posted nothing: NEVER POSTED). **GROUP B — paper, in R, counted by PLANS:** one card per desk lane
  engine (scalp-v1, auto-v1, session-v1, swing-v1), the per-symbol cells behind each; the brain's session caller
  only if its rows are mirrored. **GROUP C — not a source:** the evidence layer and the real account 13132434,
  with no statistics.
- **Every card, one layout:** where the signal is born, who decides, the account or PAPER, state now and the
  heartbeat's age, closed trades (or evaluated plans), wins, win rate, its 95 % Wilson interval, the break-even
  win rate from that cell's own average win and average loss, net (money or R, never on one scale), first and
  last, the Evidence word (under 20 UNPROVEN · 20–99 EARLY · 100+ JUDGEABLE), one neutral sentence putting the
  interval beside the break-even (BELOW / ABOVE / CONTAINS — cannot be separated; no sentence under 20), what
  costs are inside the number, and what kind of record it is (forward demo fills, or forward paper — neither is
  a backtest). **No result is coloured. No total, no rank, no "best".** A value the rows cannot give prints
  UNKNOWN, never 0.
- **THE v7 TICKET JOIN, rule `v7-ticket-join-v1` (Shyam's yes of 2026-11-21, for this page).** A trade of v7's
  account joins the v7 decision row whose `order_id` is its MT5 ticket and takes that row's route, engine and
  sensor. The broker comment is a second key that may only confirm or refuse: present and not matching is a
  CONFLICT and the trade joins nothing. Two rows of one order naming two routes: CONFLICT. No symbol, no side, no
  time window. **Unmatched tickets are kept**: listed on the page by ticket with the reason, in no card's
  statistics, and the counts reconcile (in cards + unmatched = tickets held). A dated witness (118 of 121 on
  2026-11-21 01:10 UTC) is printed beside the live count. **This is NOT the attribution-v1 change:** nothing is
  linked in the database; that stays its own release on its own yes.
- **A cell the six names do not cover gets its own card, never a share of another:** a `pine_mirror` row that
  names no sensor, a second engine inside `independent_bot`, a row born at the MT5 sensor (it sits on A6
  whichever door carried it). One MT5 login stored under two account rows (52901228 is) is read as one account
  and a ticket stored twice is counted once, said on the page.
- **State now** is the v7 heartbeat's `source_gate` inside its staleness window: ARMED / REFUSED BY THE GATE;
  a stale or silent heartbeat reads UNKNOWN. The council's own executor is not behind that heartbeat, so A1
  reads the brain's own status post and says so. Paper reads PAPER.
- **On A3, above the numbers:** `auto-live-v1` is v7's own copy of the auto-v1 lane's idea; asked stop 1.00 ATR,
  placed about 2.90 ATR — QUOTED from v7's journal with its source and date, because this platform stores no
  stop in ATR; the card's win rate is its own execution record, not the lane's, and the lane's paper record is
  not a forecast of it.
- **Off the request path.** The figures are a snapshot (`source-cards`, ten minutes, warmed by the sweeper);
  only the clocks are read on the request. A cold snapshot says COMPUTING — never a page of zeros.
- **GROUP B's plan is the plan of `lane-cells-v2`** (one entry level inside engine × structure × side × symbol;
  the first resolved fill speaks; under 20 distinct days the count does not speak). It is read per plan here
  because a break-even needs winning and losing R apart; a test holds the two readers equal.
- Tests: `tests/test_source_cards_5217.py`, 20 — the bot side's own figures for auto-live-v1 (60 / 17 / 32.58 /
  −23.02) come out as 28.3 %, 18.5–40.8, break-even 41.4; empty is UNKNOWN; the join (ticket only, comment
  confirms or refuses, silent row is not a disagreement, two named routes are); six named cards always; a second
  cell is its own card; unmatched kept and reconciled; no total or rank; plans equal to lane-cells-v2; state from
  the heartbeat, stale is UNKNOWN; the stored rows end to end and **the join writes nothing**; the page (twelve
  cards, three groups in order, every label on every card, the A3 sentence once, no button / form / input /
  select / link, no performance colour); login required, GET only; cold is COMPUTING; no engine imports it.

## 5.216 — A FEED'S "LIVE" IS NOT A MARKET'S "OPEN" (`display_state`); the repair now judges rows beside a clock change

**No schema change. No migration.** No gate, threshold, lane decision or engine changes. Deploying deletes nothing.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

- **`display_state` beside `freshness.state` (append-only).** The Terminal window traced the "live on a Saturday"
  Shyam saw on US100, US30, VIX and DXY to OUR word: `freshness.state` on `GET /api/v1/market/candles` (and the
  snapshot's `freshness.candles.state`) read LIVE while `market_status.open` was false. LIVE is the FEED's word —
  the newest closed bar is inside its limit on the market clock, which stands still while the market is shut —
  and it reads as "this market is trading". One word carrying two facts. **`state` is not changed** (the lane
  engines gate on it; what they record must stay comparable). New: `freshness.display_state` (CLOSED whenever
  the market is shut, else the feed's word), `freshness.market_open` and `freshness.state_means` on the candles
  route; a top-level `feed_display` object with the same three on `/api/v1/market/snapshot` and `/market/desk`.
- **The repair judges rows beside a clock change (`candle_audit.copy_proof`).** 5.215 left any row within two
  hours of a change unjudged, because its season is undecided: LTC 4h kept 16 such rows, SOL 4h 7, XRP 4h 7, and
  the bot side rightly keeps those three series held (the 1 November change is inside a 4h lane's window). The
  rule itself can still answer: a stamp is one the corrected reporter writes iff its server wall clock is a bar
  boundary and converting that wall clock back gives the same instant. So beside a change a row on that grid is
  right; a row off it with an identical-values partner on it is a proven copy; anything else is left, named
  "beside a clock change", and the series reads NOT YET. Nothing else about the proof changes.
- Tests: `tests/test_candle_repair_5215.py` gains 3 — Sunday 1 November 2026 on 4h (the rule's bars at 01:00Z,
  05:00Z and the five-hour bar at 10:00Z are right; the 06:00Z copy goes; a stray row stays and is named);
  `_feed_display` on a closed and an open market; the candles route carrying both words. Three expectations of
  5.215 changed with their reason (a row beside a change is now counted and named instead of skipped).

## 5.215 — THE CANDLE REPAIR TOOL: a wrong-stamp row is removed only when it is a PROVEN copy of a right-stamp row

**No schema change. No migration.** No gate, threshold, lane decision or engine changes. **Deploying this release
deletes nothing**: the tool runs only when Shyam runs it, and deletes only with `--apply --yes` and a fresh backup.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

(As always: after a read-only witness, or as the self-checking block in `docs/RUNBOOK_2026-11-21.md`.)

- **In plain words.** For months the reporter stamped some bars on the wrong hour. The corrected reporter has now
  sent every bar again on the right hour (211,493 bars, 2026-11-21 18:06–18:10 UTC). So thirteen instruments hold
  many daily and 4-hour bars TWICE: once right, once wrong. This tool removes the wrong one — and only when it
  can prove the right one is there with exactly the same numbers. A bar never loses its data.
- **`candle_audit.copy_proof(db, symbol, tf)` (reads only).** A wrong-stamp row is a proven copy when: its season
  is decided (not within two hours of a clock change); its stamp is off the grid `broker_clock` gives for that
  season; and a row at +1h, −1h, −2h or −3h from it IS on that grid with all five values identical. Everything
  else is LEFT and named: `NO PARTNER`, or `PARTNER HAS ANOTHER <FIELD>` saying which value differs.
- **4h and 1d only.** On 1h and below a one-hour shift lands on another bar's slot; "off the grid" does not
  exist there and the proof refuses rather than guess. The gap weeks on those timeframes are a separate plan.
- **`python -m scripts.repair_candle_copies --symbols …`** — a dry run by default. It deletes only with
  `--apply`, `--yes` and `--dump-file`: a backup the container can see (`./backups` on the host is `/backups`),
  written in the last 6 hours, and mentioning the symbol; otherwise that series is SKIPPED and named. Symbols must
  be named; there is no "all". The one delete it uses is the existing `purge_ids`, with the ids the proof
  returned. After each series it proves again and prints whether the right-stamp count is unchanged. Per series
  it ends with one word: REPAIRED, READY (dry run), NOT YET (n rows are not a proven copy), or SKIPPED.
- **A LIMIT, STATED.** "Right stamp" is the grid of the best-known rule (New York + 7 h), witnessed back to 2016.
  For older bars the tool still only removes a row whose identical twin stays, so no data is lost either way; but
  which of the two stamps is true before 2016 is not witnessed.
- **APPLIED 2026-11-21 18:52 UTC:** 36,623 proven copies removed; 24 of 26 series REPAIRED; DXY 1d and 4h left
  (47 rows whose partner holds another volume, open or low). Details in OPEN_ITEMS of that date.
- **POPULATION BOUNDARY.** The day the tool is applied, every reader of 1d and 4h on those instruments sees one
  bar per day and six per trading day instead of doubled ones: Market Outlook gives US100, US30, EURUSD and
  USDJPY a call again, and the swing lane's inputs change. Write the date beside this entry when it runs.
- Tests: `tests/test_candle_repair_5215.py` (9) — the three kinds of copy and the two that are not; the gap week
  (the LATE row goes, the reverse of the old calendar); refusal of fine timeframes; 4h on its own grid; the dry
  run deletes nothing; `--apply` without `--yes`, without a backup, with the wrong backup, with a stale backup;
  exactly the proven copies go, every right-stamp row stays, a second run deletes nothing; a series whose wrong
  rows are all copies ends REPAIRED; no new delete path anywhere.

## 5.214 — LANE CELLS COUNTED BY PLANS (`lane-cells-v2`), beside the bar count; reporter 1.12.1 — a tick is a witness only if it advances

**No schema change. No migration.** No gate, threshold, lane decision or engine changes. v1 is not edited.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

(Handed over only after a read-only witness of the box, or as the self-checking block in
`docs/RUNBOOK_2026-11-21.md`. Reporter 1.12.1 is deployed on the Windows box by the bot side, separately.)

### Platform: one plan, one result

- **In plain words.** A lane keeps one plan — the same entry price — for several bars in a row. Our history
  counted every bar as a separate result. So a cell that said "n=1,138" really held 557 plans, and the words
  POSITIVE and NEGATIVE were printed with more confidence than the data has. On the box, of 122 cells that carried
  one of those two words, 72 lose it when each plan is counted once (the bot side raised it; counted 2026-11-21).
- **`lane-cells-v2` (`services/lane_cells.compute_plans`, a second snapshot beside v1).** Inside a cell (engine ×
  structure × side × symbol) a plan is ONE ENTRY LEVEL. Not entry and stop: the desk's stop is `entry ∓ SL_ATR ×
  atr` and moves every bar. The plan's FIRST resolved fill speaks (one plan in seven has bars that resolved
  differently, so this is a stated choice: the bar the plan was born on, the only one without hindsight). A plan
  that returns at the same entry after a pause is the same plan. Each cell carries plans, ΣR, ΣR², wins, losses,
  the bars those plans stood for, and the days they were born on.
- **A floor on days, written before any count of days was read: `DAYS_FLOOR = 20`.** Counting plans removes the
  repeats of one plan; it does not make the plans of one afternoon independent. A cell's word is UNKNOWN (reason
  `days floor`) until its plans were born on 20 or more distinct UTC days — the same number as the floor on n.
  The interval is still printed; it is the word that is held.
- **`desk.lane_history_plans` (rule `lane-history-v3`)** — the same cell, the same pooling rule (own cell at 20+
  plans, else all symbols; a single stock never pooled), counted by plans, with `evidence-verdict-v2` on the
  plans and the days floor.
- **WHERE IT SHOWS, all as NEW keys (append-only):** each lane gains `own_history_plans` and
  `own_history_plans_line`; the verdict board's rows gain `plans`, and the board gains a `plans` block with the
  note and the four counts; the WHY row "Measured history" gains `verdict_plans`, `plans_line` and the sentence
  "THIS COUNT IS PER BAR, an upper bound — by plans (lane-cells-v2): …". The desk page gets a "By plans" column
  and an "In plain words" box telling the reader to read that column. `GET /api/v1/market/desk` carries all of
  it through the existing payload.
- **WHAT DID NOT CHANGE, on purpose.** `lane_history` (rule `lane-history-v2`, cells `lane-cells-v1`) returns
  exactly what it did: its keys, its n (bars), its words. **The ✓/✗ on the WHY row and the V1 / V2 columns still
  follow the bar count** — they are now labelled "by bars" and called an upper bound, but the tick itself is
  not moved in this release (OPEN_ITEMS: owed, with the fixtures of four test files that pin it).
- **For the bot side:** read `own_history_plans` for the veto when you are ready; `days` and `bars_n` ride with it.
- Tests: `tests/test_lane_plans_5214.py` (9) — one entry level is one plan whatever its stop does and its first
  fill speaks; days are a union, never a sum; thirty losing plans in three days read UNKNOWN with the interval
  still printed while the bar cell beside them is unchanged; enough plans on enough days speak; back-off and the
  single-stock rule; not-loaded is a state; the board, the page and the WHY row; v2 is a second snapshot and no
  recorder or planner reads it. `test_platform_5128.py`: the warm list gains `lane-cells-v2`.

### Platform: every market response says whether the market is open

- **`market_status` on every `/api/v1/market/*` response (append-only):** `open`, `kind` (24/7 or 24/5), `why`,
  and on a closed market `next_open_utc` and `reopens_in`. Shyam, Saturday 2026-11-21: the Terminal showed US100,
  US30, VIX and DXY as live. The platform's clock read CLOSED for all four; the desk PAGE printed it and no read
  route carried it, so a reader could only guess from a heartbeat. It is the approximate global week (Friday
  22:00 UTC to Sunday 22:00 UTC; crypto 24/7), not the broker's session table, and says so.
- `test_lane_cells_5206.py::test_a_loaded_snapshot_answers_every_cell_without_reading_the_table` now loads BOTH
  snapshots into memory: the board reads two, and the property — zero reads of `lane_observations` on a page
  load — is asserted for both.

### Reporter 1.12.1: a tick is a witness only if it advances between two reads

- **Why (the bot side, from the reporter's own log).** On Friday 20 November at 22:40:21 UTC the V18 reporter
  logged `+1h (agreed by BTCUSD, ETHUSD, XRPUSD)` and stopped its candle pushes for seventeen hours. Nothing had
  changed: every market, crypto included, stopped ticking at the weekly close, and an hour later three equally
  old ticks agreed on an hour less. The staleness rule compared each tick with the NEWEST tick on the box;
  staleness that is shared is invisible to it. In 1.12.0 the same reading is "DISAGREE, no change near" — a
  sticky stop every Friday.
- **Rule 4 in `detect_broker_offset`.** The reporter remembers each symbol's last tick time. A symbol whose tick
  did not advance since the previous read is not a witness. If nothing advanced, the clock is UNDETECTABLE —
  "cannot measure", never a disagreement. The first read of a process has no previous read, so it reads again
  after `BB_TICK_RESAMPLE_S` (5 s, up to three times). When the server's own clock steps back at the autumn
  change, one read cannot measure and the next one can.
- **Consequence, stated:** starting a reporter while no 24/7 symbol is ticking still REFUSES TO RUN, as before,
  now with the reason "no symbol's tick advanced between two reads".
- Tests (`tests/test_reporter_offset.py`, 4 new): the Friday replay (undetectable, no pause, no hold); a symbol
  that answers but does not move adds nothing; the clock stepping back; the structural pin. The tick stubs of two
  test files now move one second per read, because a still tick is no longer a witness; three pins of `1.12.0`.

## 5.213 — THE BROKER'S CLOCK IS NEW YORK + 7 HOURS, NOT EUROPE'S; reporter 1.12.0 (the calendar, the last bar before a break, three account fields)

**SCHEMA CHANGE — three nullable columns on `mt5_accounts`. Run the migration BEFORE the restart** (the schema
guard puts the app DOWN on a missing column):

    ALTER TABLE mt5_accounts ADD COLUMN IF NOT EXISTS used_margin DOUBLE PRECISION;
    ALTER TABLE mt5_accounts ADD COLUMN IF NOT EXISTS margin_level DOUBLE PRECISION;
    ALTER TABLE mt5_accounts ADD COLUMN IF NOT EXISTS trade_mode INTEGER;

**Two deploys, in this order, each after its own read-only witness (LIVE BEFORE COMMAND):** the platform first
(Linux box: backup, the three ALTERs, pull, build, restart, printed version), then reporter 1.12.0 on the Windows
box by the bot side (both services, one restart each). The platform accepts 1.11.0 and 1.12.0 heartbeats alike.
No gate, threshold, lane decision or engine changes. No deletion: **the stored candles are NOT repaired by this
release.**

> **CORRECTION, 2026-11-21 16:50 UTC (left as written below, annotated here): this entry says trade times were
> stamped one hour late in the gap weeks. They were not. `trades.open_time` and `close_time` are the platform's
> own clock at the heartbeat that first shows the position; the reporter's converted deal time feeds only the
> `session` label. Checked on twenty trades against v7's journal (OPEN_ITEMS, same date). Only CANDLES were late.

- **In plain words.** The broker's server clock is seven hours ahead of New York. It goes to winter time when the
  US does (1 November 2026), not when Europe does (25 October). Our reporter and our audit both believed it
  followed Europe. For about four weeks of every year — three in March, one in autumn — every bar and every
  trade time was stamped one hour late, and the audit called that right.
- **The witness (the reporter's own log on the Windows box, read by Shyam 2026-11-21; box time is UTC+1):**
  `06:22:48 UTC broker UTC offset detected: +3h` is the last +3h line of 1 November and `06:55:13 UTC broker
  offset CHANGED … was +3h, now reads +2h` the first of the new one. One change is on record. March and the
  earlier years are the rule's prediction; a read-only check of the gold break hour in stored rows is owed
  (OPEN_ITEMS 2026-11-21 02:00 UTC) and nothing is deleted before it.
  **ADDED BEFORE THE MERGE:** that check ran (recorded by the bot side, OPEN_ITEMS 2026-11-21 evening): the
  gap weeks are one hour late in 13 of 13 GOLD weeks (2023–2026) and 35 of 35 SILVER weeks (2016–2026). The
  rule holds in March and in earlier years, not only on the day of the log.
- **One rule, one place: `app/services/broker_clock.py` (`broker-clock-v1`).** `offset_s`, `wall_to_utc`,
  `season`. `candle_audit.is_summer` and `expected_residues` now ask it; `_last_sunday` and the EU months are
  gone. A stamp within two hours of a change is UNDECIDED: the server moved somewhere between 06:22 and 06:55,
  not on the stroke of 06:00. **What the audit prints will change:** bars one hour late in the gap weeks now
  show under the broker's summer at the wrong hour. That is the fault becoming visible, not new damage.
- **Reporter 1.12.0 (`agents/mt5_reporter/mt5_reporter.py`), four changes, one restart:**
  1. **The calendar.** `server_epoch_to_utc`: server wall clock − 7 h is New York's wall clock; New York's
     calendar gives UTC. `BB_BROKER_TZ` now names the reference zone (default `America/New_York`) and
     `BB_BROKER_TZ_SHIFT_H` the shift (default 7 for New York, 0 otherwise). **If a service has
     `BB_BROKER_TZ=Europe/Athens` set, it keeps the old calendar — remove it.** Trade open and close times go
     through the same conversion.
  2. **The calendar is checked against the measured clock EVERY cycle**, not only at start. This is the hole
     that hid the fault: a process running since before 25 October compared its measurement only with the
     offset in use. Now: agree → carry on (a change both agree on is ADOPTED and logged `MOVED WITH ITS
     CALENDAR` — no more four days without candles after a change); disagree within 6 hours of a calendar change
     (`BB_CLOCK_CHANGE_WINDOW_H`) → candles HELD, asked again next cycle; disagree otherwise → pushes STOP,
     sticky. A pin (`BB_BROKER_UTC_OFFSET`) the calendar has left stops pushes too.
  3. **The last bar before a break** (Shyam: yes, 2026-11-21; `docs/REPORTER_LAST_BAR_SPEC_2026-11-19.md`).
     `_push_rates` reads from position 0 and keeps that bar only when its own end — computed in server time,
     then converted — is at least 5 seconds behind the box's UTC clock (`bar_is_closed`). A forming bar is never
     sent; the platform still refuses `ts + tf > now` on its own clock. No tick is consulted.
  4. **Change B** (Shyam: yes): `margin`, `margin_level`, `trade_mode` on the account heartbeat, read off
     `mt5.account_info()`, left out when the terminal does not offer them.
- **Platform side of change B:** `AccountHeartbeat` takes the three optional fields; `MT5Account.used_margin`,
  `margin_level`, `trade_mode`; `GET /api/v1/accounts` returns `margin`, `margin_level`, `trade_mode` — `null`
  until a reporter has sent them. Nothing is derived; `trade_mode` is the broker's number (0 demo, 1 contest,
  2 real). A heartbeat without the fields leaves the stored values as they are.
- **POPULATION BOUNDARIES — write the deploy date of reporter 1.12.0 beside each:**
  (a) **The last bar.** From that date the engines see the last bar of every session about an hour earlier (two
  days earlier across a weekend). A 15m lane can produce a paper candidate on it inside a closed market, so
  `lane_observations` gains "born into a break" rows it did not have. Derivable at read time from the learned
  feed clock; no column records it.
  (b) **The gap weeks.** Bars pushed live between 2026-10-25 and 2026-11-01 are one hour late in the table, and
  so are the gap weeks of every back-fill. Lane observations and system calls born in that week were evaluated
  on them. They are not edited; the bot side leaves them out of any replay.
- **KNOWN LIMITS, stated.** (1) Inside the hours around a change the server's wall clock repeats or skips an hour
  at a moment only the broker knows; only 24/7 symbols trade then; no rule stamps those bars for certain.
  (2) A hold longer than about 100 minutes loses 1m bars for those symbols (a cycle sends the newest 100).
  (3) `probe_depth` still counts from position 1. (4) Whether the broker followed New York under the older US
  rules (before 2007) is not known.
- **NOT IN THIS RELEASE:** the candle repair (frozen until this is deployed on both boxes and the gold-break
  witness is read); the back-fill; stored trade times of the gap week; the v7 ticket join; the reaction ledgers
  (Shyam: after the repair is finished and witnessed).
- Tests: `tests/test_broker_clock_5213.py` (20) — the dates of the log; a gap-week daily bar at 21:00 UTC in five
  years; the reporter's copy of the rule equal to the platform's over 2005–2030; a series converted through
  Athens now shows its 20 late bars; the 25 October replay (held, then stopped); 1 November as it should have
  gone (held, quiet, adopted); a stale pin; the last bar sent after its period, a forming bar not, the grace
  second by second, Friday's bar on Saturday, the 25-hour day, nothing sent while paused or held, no tick in the
  decision; the three fields end to end and `null` until reported. Changed, each with its reason:
  `test_candle_audit.py::test_dst_boundary_arithmetic` (pinned the European dates),
  `test_reporter_offset.py` (three tests pinned "compare with the offset in use"; `Europe/Athens` in the
  refusal), the three pins of reporter `1.11.0`, and
  `test_api_accounts_5201.py::test_no_credential_and_nothing_the_platform_does_not_store` (pinned the three
  keys ABSENT; they are now present and `null` until reported — its intent, nothing guessed and no derived
  `is_demo`, is kept).

## 5.212 — A CELL'S "STALE" MEANS OLD DATA, NOT "A REFRESH IS DUE"; and a correction: Anthropic's 4h lane HAS history

**No schema change. No migration.** No gate, threshold, lane decision or engine changes. One display word and
one wrong sentence of this log.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

- **Why (the Terminal window, on the box, 2026-11-20 23:30 UTC):** all 248 verdict-board cells read `STALE` while
  the note beside them said "computed 10 min ago … refreshed about every 10 minutes". It asked whether that was
  intended. It was not.
- **In plain words:** the history cells are recomputed in the background about every 10 minutes. The word STALE
  was being switched on the second a recompute became DUE, and off when it finished. So for about a minute in
  every ten, every cell called itself stale although nothing was wrong with it. A reader takes STALE to mean "do
  not trust this"; here it only meant "the next refresh is on its way".
- **The fix (`lane_cells.cell_state`):** a loaded cell's word is decided by its age alone — FRESH up to 30 minutes
  (three refresh cycles), STALE beyond that. STALE now means the background refresh has missed two cycles in a
  row, which is a real fault, and the board then says so in amber: "HISTORY CELLS ARE 41 MIN OLD — the background
  refresh is behind". The numbers are served in both states; they change only when a new paper fill is scored.
  `verdict_board` gains `cells_stale` (append-only). "Not loaded yet" (COMPUTING / COLD / FAILED) is unchanged.
- **CORRECTION to 5.211, which said "ANT's 4h and 1d lanes will read NO_HISTORY for weeks". That was wrong, and
  it was written without counting.** The Terminal window saw ANT's Swing (4h) lane holding a setup and asked which
  was right. The lane is. A lane needs 60 closed bars of its own timeframe; a 24/5 instrument prints about six 4h
  bars a day, so seventeen trading days are about a hundred 4h bars, and the reporter's ordinary cycle sends the
  newest hundred of each timeframe. There is also no daily lane on the desk at all (the lanes are 15m, 15m, 1h
  and 4h). **What IS short for ANT is the DAILY read:** `/market-outlook` needs 60 closed daily bars, ANT has
  about 17, so it reads UNKNOWN there and gets no system call until roughly late January 2027. The lane's own
  measured history is n=0 and — being a single stock — never borrowed, so its WHY reads UNPROVEN. The bar counts
  on the box are still owed by a read-only count (OPEN_ITEMS).
- Tests: `tests/test_lane_cells_5206.py` gains 8 — a cell FRESH at 0, 2, 10 and 30 minutes and STALE past 30,
  with the snapshot's own scheduling word shown to differ; the board's `cells_stale` and both note wordings; the
  fresh window wider than the refresh interval; an unknown age never called fresh; the page's amber line.

## 5.211 — APPLE AND ANTHROPIC beside NVDA: the alias before the feed; one writer, one series; a single stock is never pooled

**No schema change. No migration.** No gate, threshold, lane decision or engine changes. Nothing trades: v7 has no
stock in its symbol map and this adds none. Two names are prepared for a feed that has not sent a bar yet.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

- **Why (the bot side, on Shyam's instruction, 2026-11-20):** "add Apple and Anthropic beside NVDA". Witnessed
  tradable on the v7 terminal: `AAPL.NAS-24` (Apple 24/5 CFD, 259 dailies from 2025-11-12) and `ANT.NAS-24`
  (Anthropic 24/5 CFD, 17 dailies from 2026-11-04).
- **`SYMBOL_ALIASES`: `AAPL.NAS-24` → `AAPL`, `ANT.NAS-24` → `ANT`.** The alias lands BEFORE the feed: the bot
  side's Windows block sends nothing until `GET /api/v1/news/state?symbols=AAPL.NAS-24,ANT.NAS-24` answers rows
  named AAPL and ANT (tested, exactly that read). On 2026-11-10 three symbols sat under raw names because the
  feed came first.
- **`AAPL.NAS` is deliberately NOT aliased.** It is the regular-hours CFD of the same company (5,000 dailies from
  2007). Folded onto `AAPL` beside the 24/5 series it would be two clocks under one key — the US100 fault of the
  same morning. If it is ever sent it is stored under its own raw name, visible and separate (tested).
- **`market_time.SINGLE_STOCKS` gains AAPL and ANT:** the New York exchange clock and its five liquidity tiers,
  as NVDA has. **`precision.SYMBOL_DECIMALS`: both 2**, the broker's tick, set before the first bar. NVDA keeps
  the rounding it has always been recorded under.
- **A single stock's history cell is never pooled (`lane-history-v2`, was v1).** Under 5.202 a symbol whose own
  cell held fewer than 20 fills borrowed the all-symbols cell, saying so. For a stock that would print FX,
  metals and crypto history on AAPL's or ANT's lane. A single stock's cell is now its own at any n — "n=3, under
  20; a single stock is never pooled with other assets" — and reads UNKNOWN until it has earned its sample. This
  applies to NVDA too: its lane rows stop borrowing. Every other asset backs off exactly as before.
- **What the pages will say about the short history:** a lane without 60 closed bars reads WAIT · NO_HISTORY with
  the count it holds ("only 17 closed 4h bars stored — 60 needed"). ANT's 4h and 1d lanes will read that for
  weeks. Nothing is padded and nothing is borrowed.
  **[WRONG as written — corrected in 5.212: seventeen days are about a hundred 4h bars, so the 4h lane has
  history; it is the DAILY read on Market Outlook that is short.]**
- **NOT added, on purpose** (the bot side did not ask, and each is its own decision): the Daily Brief and AI round
  (`scanner_page.CORE_UNIVERSE` — it costs AI budget), headline coverage (`geo_news`, so `/api/v1/news/facts`
  answers `covered: false` for both — a gap in the rules, not a quiet day), the macro market map, and the live
  bridge's broker-name map.
- Tests: `tests/test_single_stocks_5211.py` (8) — the two aliases and the name that must not fold; the
  `news/state` read; bars sent under the broker name landing on the canonical series with no raw-name rows; the
  single-stock clock in both seasons and the weekend; two decimals; the never-pooled cell beside one that still
  backs off; `/desk`, `/chart`, `market/desk` and `market/snapshot` rendered for AAPL and ANT; a 17-bar series
  reading NO_HISTORY with its count.

## 5.210 — THE SYSTEM RECORDS ITS OWN READING: one call per asset from the daily trend, scored by candles. Nobody types it.

**No schema change. No migration.** The rows go into `analyst_calls` (5.208) under their own rule id. No gate,
threshold, lane, engine or existing recorded column changes; nothing here reaches an executor.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

(Witness the box first — branch, head, printed version — before pasting it: LIVE BEFORE COMMAND.)

- **Why (Shyam, 2026-11-20, looking at the deployed 5.209):** Market Outlook — "I like." The ledger's form — "I do
  not want to enter what other people tell, so this is not helpful for me. This system should do alone. We do not
  trade for what other people tell." Turning Point — "I like, but I do not understand what price they are
  talking about."
- **The system's own calls (rule `system-daily-call-v1`, frozen before one outcome exists — forward-only, so
  there is no past to fit):** whenever an asset's daily structure on Market Outlook reads UP or DOWN, the sweeper
  writes one call under the analyst name **SignalMesh daily**: price moves **one daily ATR with the structure**
  (target) before it moves **one daily ATR against it** (invalidation). Both distances are equal, so a driftless
  coin is right exactly half the time, and the hit rate itself answers the question the page could not —
  *did the daily trend continue more often than it turned?* The distance is the Turning Point question's own
  (1.0 × ATR(14) of closed daily bars), not a new number. The reference price is the newest closed 1h close, like
  every row; resolution is the ledger's (closed 1h bars that open after the stamp).
- **Guards:** no call when the reading is NO CLEAR TREND, UNKNOWN, stale, thin or a SERIES FAULT — UNKNOWN is not
  a direction, and no call is not a failed call. One call per asset at a time (overlapping calls are one piece of
  evidence counted twice) and at most one per daily bar. 30 days to resolve. The job runs inside the sweep in its
  own try-block, after the ledger's resolve step, and looks at most every ten minutes.
- **Whose rows:** owned by the first superadmin, shown in every user's ledger, first on the page and marked THE
  SYSTEM'S OWN — all assets together, one population. Nobody can void one, its owner included.
- **`/analyst-ledger` is now the "Call Ledger"** on the menu and its heading. The form for an outside analyst's
  call stays, folded shut and labelled optional. Nothing about `analyst-ledger-v1` changes.
- **`/market-outlook` gains a fourth box — "How often has the daily trend continued? — counted, not guessed":**
  the system's scoreboard verdict (UNPROVEN under 20 finished calls, whatever the numbers), the counts for all
  assets and for the chosen one, and the call open on that asset now with its two prices.
- **`/turning-points` gains "In plain words"** — it is the score of an old exam, not today's price; what the
  model was asked; what "came true" and "happens anyway" mean — and each box shows **which prices its question
  was about**, read from its newest stored row (price then, one ATR then, the two levels).
- **Three read routes, so the Terminal can show the same three things** (`app/routers/api_outlook.py`; GET only,
  the read secret or an API key, each the page's own read model verbatim with its rule, `as_of` and a `plain`
  sentence): `GET /api/v1/market/outlook?symbol=` (the three answers, the core-universe table, the system's
  record), `GET /api/v1/ledger/system` (the system's calls and scoreboard — outside analysts' rows are a user's
  own and are not handed out), `GET /api/v1/turning-points?rows=0|1` (the test record; the stored rows only when
  asked for). UNKNOWN and SERIES FAULT are 200s that say so. The Terminal's opening prompt is
  `docs/NEXT_WINDOW_PROMPTS.md` §E.
- **Plain language is now a written requirement** (Shyam: "I want SignalMesh can understand stupid people like
  me" — his words; the requirement is that a page explains itself to someone who is not a quant): §D of the same
  file carries it for every later page.
- **What is NOT claimed:** that the daily trend continues. The two models tested this week say price patterns did
  not predict the next move; this is the same question asked forward, in the open, where it cannot be fitted.
  Expect a hit rate near 50% and UNPROVEN for the first weeks. A week gives a handful of calls, not a verdict.
- Tests: `tests/test_system_calls_5210.py` (6) — a DOWN and an UP reading each write one symmetric call and a
  mixed or twin-bar series writes none; one at a time, one per daily bar, the throttle; after a call resolves the
  next waits for a new daily bar; the rows shown to another user, first, unvoidable by anyone, the manual form
  folded; the Market Outlook box and Turning Point's plain words with prices from the row; the three read routes
  (401 without a credential, the page's own answers with one, a series fault as a 200); the sweeper's order.

## 5.209 — MARKET OUTLOOK: three questions per asset, answered from closed daily candles (`/market-outlook`)

**No schema change. No migration.** One GET page and one read model. No gate, threshold, lane, engine or recorded
column changes; nothing is written. Phase S1 of `docs/MARKET_SCENARIOS_SPEC_2026-11-20.md`.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

(Witness the box first — branch, head, printed version — before pasting it: LIVE BEFORE COMMAND.)

- **Why (Shyam, 2026-11-20):** "One thing I want SignalMesh to become particularly good at is answering three
  questions: where is the market probably heading, at which price level does the opportunity become interesting,
  what evidence would prove the analysis wrong."
- **The page** (EVIDENCE menu, "Market Outlook"; `?symbol=`): a table of the core universe, then for the chosen
  asset three boxes, each built only from closed DAILY bars (rule `market-scenarios-v1`):
  1. **Where has price been heading?** The daily structure, measured by the existing `structure-v1` classifier:
     UP so far (higher highs and higher lows), DOWN so far (lower highs and lower lows), NO CLEAR TREND (the
     swings disagree — measured, and not a direction), or UNKNOWN.
  2. **At which level does it get interesting?** In a downtrend the nearest resistance above (where a seller of
     rallies looks) and the support whose break continues the structure, each with the next level beyond it; the
     mirror in an uptrend; with no trend, the nearest level on each side. Levels are highs and lows of closed
     daily bars — prior day, prior week, 20-day and 60-day ranges, the classifier's own last two swing highs and
     lows — each named with its bar's date and its distance in percent and in daily ATRs.
  3. **What would prove this wrong?** A daily CLOSE beyond the last confirmed swing high (downtrend) or swing low
     (uptrend) — the structure the reading rests on. With no trend there is nothing to break, and the page says so.
- **Why question one says "has been", not "will be".** This platform tested on its own candles whether price
  patterns predict the next move — two models, 1h and daily — and closed it with no robust edge (5.204–5.207).
  And `intel._system_monthly` already refuses to turn "timeframes agree" into a direction. So the page prints a
  measured state and the levels that continue or break it, says on its face that this is a state to trade around
  and not a forecast, and **prints no probability and no confidence word** (the Outlook model refuses that word
  by name). "Probably heading" becomes answerable only when phase S3 has counted what followed each state.
- **Other readings of the same asset are shown apart and never added into one word:** the platform's 200-day
  average with the counted context (`trend_context`, fetched by the router — no service imports it), the bias the
  brain pushed (through `bias_fact`, with its staleness), and the brain's weekly and monthly outlook.
- **Withheld rather than wrong:** a series with two daily bars on one date reads SERIES FAULT and shows no answer
  (US100's two clocks, OPEN_ITEMS 2026-11-20); under 60 closed daily bars or a newest bar more than 4 days old on
  the market clock reads UNKNOWN. UNKNOWN is never a direction.
- **No new rule and no new number:** structure is `structure.classify`, ATR is `scanner.atr`, unchanged. The read
  model copies the bars it reads and touches no stored row.
- Tests: `tests/test_market_outlook_5209.py` (6) — a downtrend's three answers tied to the classifier's own swing
  high; the uptrend mirror and a mixed structure that is not a direction; twin bars, a thin series and a stale one
  withheld; the page through the real route with no probability or confidence word in its answers and the fault
  branch rendered; GET-only, login-gated, no forbidden import, nothing else reading it; the release note.

## 5.208 — ANALYST LEDGER: outside analysts' calls, recorded before their outcome and scored by candles (`/analyst-ledger`)

**SCHEMA: ONE NEW TABLE, `analyst_calls`.** No existing table or column changes, so no ALTER: `create_all` makes
the table when the new container starts, and the startup schema guard reads it from metadata. Migration note
(Iron Rule 6): back up first (`pg_dump`), then deploy; to undo, drop the one table — nothing else refers to it.
No gate, threshold, lane, engine or recorded column changes.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

(Witness the box first — branch, head, printed version — before pasting it: LIVE BEFORE COMMAND.)

- **Why (Shyam, 2026-11-20):** a trader on X whose pinned post reads "my gold trade played out to perfection", now
  calling gold down to 3,370 on a head and shoulders. "Maybe he uses some pattern, I do not know." A feed of
  winners cannot answer that: the calls that failed are not in it. The system already has the cure and uses it on
  itself — write the call down before the outcome, never edit it, let candles resolve it.
- **The page** (EVIDENCE menu, "Analyst Ledger"): a form to record a call — analyst, symbol, direction, target,
  the level that proves it wrong (optional: left empty when the analyst gave none), an expiry (required), when it
  was posted, a link, their words — a scoreboard per analyst, and every call with its result. Each user's ledger
  is their own.
- **The rules, fixed as `analyst-ledger-v1`:**
  - The server stamps the time and takes the reference price from the newest closed 1h candle. Neither can be typed.
  - **Refused:** a target price has already passed, an invalidation on the wrong side of the price, no expiry or
    one more than 366 days away, a symbol with no closed 1h candle in a week.
  - Only candles that OPEN at or after the stamp count. A call written more than 24 h after it was posted is
    marked LATE ENTRY and still scored from when it was written.
  - TARGET HIT and INVALIDATED are touches by a closed 1h bar's high or low; a bar reaching both is BOTH IN ONE
    BAR — counted, never guessed. EXPIRED takes the last close before the expiry.
  - **The verdict is on the mean R, where no skill is zero** (target = +reward ÷ risk, wrong = −1, expired = the
    move toward the target over the risk), with its 90% interval: ABOVE NO SKILL, BELOW NO SKILL, or CANNOT
    SEPARATE; under 20 resolved calls with an invalidation level it reads UNPROVEN whatever the numbers are.
    Beside the hit rate stands what a driftless coin would have made on the same levels (risk ÷ (risk + reward)
    each) — a near target with a far stop is "right" 80% of the time and still loses, and the page shows it.
  - A call with no invalidation can only reach its target or run out of time; it has no R and cannot lift a verdict.
- **Append-only.** No edit route, no delete route. A pending call can be VOIDED with a reason (a typing mistake):
  it stays on the page and is counted nowhere; a call with an outcome cannot be voided. Recording and voiding are
  audit-logged with their actor.
- **Outcomes are filled ONCE** by the sweeper (`analyst_ledger.resolve_pending`, its own try-block); the GET
  writes nothing and shows an outcome the candles already imply as "not stored yet". A filled row is never read
  again, so a later repair of the candles cannot rewrite the record.
- **Information only.** No engine, lane, gate, v7 or brain reads it (tested: nothing but the router and the
  sweeper imports the module; the table has no lot, ticket, order, account or confidence column).
- **Also in this release — a spec, not code:** `docs/MARKET_SCENARIOS_SPEC_2026-11-20.md`, the answer to Shyam's
  outline for a Market Outlook page (daily directional read, a frozen family of chart patterns with confirmation,
  target and invalidation, and each pattern's own counted record). It maps every row of his table to a read model
  that already exists, refuses the "confidence" word by the Outlook model's own rule, and scores a pattern exactly
  as this ledger scores an analyst. Nothing in it is built; each phase needs his yes.
- Tests: `tests/test_analyst_ledger_5208.py` (8) — the refusals; target, invalidation, both-in-one-bar, expiry and
  pending; bars before the stamp and after the expiry ignored; the scoreboard's floors and the 80%-hit-rate loser;
  recording through the real route with the price read from the candle; the GET writing nothing and the sweep
  filling once, unmoved by a later candle repair; void (reason required, owner only, row kept); routes, columns
  and imports; the release note.

## 5.207 — TURNING POINT RECORD: the holdout's answer is part of the cell's word

**No schema change. No migration.** Display only: one read model and its template. No gate, threshold, lane,
engine, sampler or recorded column changes; no row is written. (Built as 5.205 on 2026-11-20; 5.206 — the other
platform window's lane cells — merged first, so this release takes the next number above it.)

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

(Witness the box first — branch, head, printed version — before pasting it: LIVE BEFORE COMMAND.)

- **Found on the box, 2026-11-20.** BTC 1h (analog) read EDGE CANDIDATE on search — TOP right 0.57 against 0.48,
  n=112 — the one candidate of 16 judged words. Its holdout was spent once: 517 points, **TOP 0.55 against 0.52,
  n=33 (+0.03 where +0.14 is needed); BOTTOM 0.38 against 0.45, n=47.** The candidate did not hold. But 5.204's
  page takes its word from the search segment alone, so with those rows stored it headlines "EDGE CANDIDATE — NOT
  CONFIRMED … the holdout decides, once" beside a holdout that has already decided. One word carrying two facts.
- **Now:** a candidate whose holdout is spent reads **CANDIDATE HELD ON ITS HOLDOUT** or
  **CANDIDATE FAILED ITS HOLDOUT**, with one sentence in its box saying which word cleared the floor on search and what the unseen data
  said. A failed candidate counts as NO ROBUST EDGE in the headline, which names it and says that about that many
  are expected from noise at that number of cells. A held one headlines "… — SHADOW CALLS NEXT": it opens the 14
  shadow days, not a card.
- **Confirmation is the SAME word.** 5.204's gate compared cell words, so TOP on search and BOTTOM on the holdout
  would have passed gate two. A different word appearing on the holdout is a new claim on spent data; it now
  reads FAILED (tested).
- The gate box is unchanged in wording and now correct for this case: BTC reads ✓ search, ✗ holdout — "NO FORECAST
  CARD — stopped at: P1 holdout".
- Tests: `tests/test_turning_point_holdout_5207.py` (5) — the BTC shape fails and the headline is NO ROBUST EDGE
  naming it; another word on the holdout is not a confirmation; the same word holding opens shadow and no card;
  the page rendered through the real route says the candidate is closed; the release note.
## 5.206 — LANE CELLS: the desk's history cells come from a shared snapshot, not from the table on every page load (`/desk?symbol=BTC` was 31.8 s)

**No schema change. No migration.** One new `system_settings` row (`snapshot:lane-cells`), written by the app.
No gate, threshold, level, lane decision, engine or recorded column changes. The numbers on the page do not
change; where they are read from does. (5.205 is the other platform window's pending release; this number
leaves it free.)

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

- **Why (Shyam's `page_timing` on the box, 2026-11-20, 5.204):** `/desk?symbol=BTC` 31.8 s — AT RISK of a 504 —
  where 2026-10-10 read 14 s. `page_timing --profile "/desk?symbol=BTC"` named it: **`desk.lane_history`, 8
  calls, 22.7 s of 51 profiled**, up to 6.8 s for one cell. That is 5.202 and 5.203: each lane's own history and
  the eight cells of the verdict board each read `lane_observations` on the request. It was cheap under test
  because the test table is small — the v5.12 and v5.128 lesson, a third time, and this time the regression was
  this window's own.
- **`services/lane_cells.py` (rule `lane-cells-v1`):** ONE grouped read of the resolved fills per engine ×
  structure × side × symbol — n, ΣR, ΣR², wins, losses — as a `snapshots.Snapshot`: computed by the sweeper,
  shared by all four workers through one row, refreshed about every 10 minutes. Those five numbers give every
  figure a cell prints (mean, sample deviation, so the 90% interval), for the symbol's own cell and for the
  all-symbols cell it backs off to. `desk.lane_history` reads the snapshot and touches no table (tested: with a
  snapshot in memory, a lane's cell and all eight board cells issue zero statements on `lane_observations`).
  The figures equal the rows' own to nine decimals (tested against `verdict.spread_of`).
- **A cell that is not loaded yet says so.** After a deploy or restart the snapshot starts cold; until the first
  compute lands each cell's `state` is COMPUTING (or FAILED with its error) and the page prints "HISTORY CELLS
  NOT LOADED YET — reload in a minute". It is never shown as n=0, never as "no measured history", and no v1 or
  v2 word is drawn from it; the lane's WHY reads "UNPROVEN — conditions hold, measured history not loaded yet".
  Loaded, the board says how old the cells are ("history cells computed 4 min ago").
- **The desk's symbol list is read once in five minutes per worker** (`intel._desk_symbols`): `tracked_symbols`
  is a DISTINCT over the whole candle table and cost 3.0 s of every desk load. The cache is on the page's own
  helper, NOT on `tracked_symbols`: the lane recorder walks that list every sweep, and caching it there would
  change when a new symbol starts being recorded (tested).
- **What you will see:** the first desk load after this deploy shows the amber NOT LOADED YET line for up to a
  minute; after that the same numbers as before. `/desk?symbol=BTC` should lose roughly the 14 s the cells cost
  (the unprofiled share of 22.7 s) plus about 3 s. **Not fixed here, measured and still owed:** the per-symbol
  reads that were already slow in October — `combined_context` 8.2 s, the adaptive card 4.8 s, the lane chains
  3.9 s in the same profile (`market_behaviour.evidence` ×6 is 7.5 s of them). OPEN_ITEMS 2026-11-20.
- `market/desk` (the API) is faster by the same amount; its payload gains `state` and `cells_age_s` on each
  history cell and `cells_ready` / `cells_note` on `verdict_board` (append-only).
- Tests: `tests/test_lane_cells_5206.py` (6) — the summed cell against the rows; zero table reads with a loaded
  snapshot; COMPUTING and FAILED cells, on the WHY row and on the board; both branches of the page line; the
  snapshot registered for the sweeper and read by no engine or recorder; the recorder's symbol list uncached.

## 5.204 — TURNING POINT: the test record on a page (`/turning-points`), and the ANALOG challenger sampler in the same harness

**No schema change. No migration.** No gate, threshold, level, lane, engine or recorded column changes. One GET page
and one new sampler for the research harness. Nothing here forecasts today's market, and nothing reads either.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

(Witness the box first — branch, head, printed version — before pasting it: LIVE BEFORE COMMAND.)

- **Why (Shyam, 2026-11-19):** "I tried to make a forecast card, it stored some data — can you finish this", then
  "Kronos model — maybe you can make better than Kronos model". The card was not left unfinished by accident: its
  spec put an offline skill test before any card, and that test ended the project on 2026-11-06 with NO ROBUST EDGE
  on GOLD 1h and SILVER 1h (OPEN_ITEMS 2026-11-05). A forecast card on a model that lost to the base rate would be a
  number dressed as a signal. Two things could honestly be finished, and both are here.
- **1 · The record — `/turning-points`** (EVIDENCE menu, "Turning Point (test record)"). What `tp_calls` holds,
  read back by the harness's own pure report (`skill_test.cell_report`) on every load — **no verdict is typed into
  the page**. One box per cell (symbol × timeframe × model revision, never pooled): how often each word was said,
  how often it came true, how often that outcome happens anyway, the lift, the noise floor at that n, the harness's
  verdict; the Brier of each side against its reference (base·(1−base), computed from the rows, not the typed
  0.25) with "worse than no model on both sides" when it is; the holdout's state; every stored row behind a fold,
  overlapping rows marked not counted. Headline from the cells: NO RECORD / UNPROVEN / NO ROBUST EDGE /
  EDGE CANDIDATE — NOT CONFIRMED, with the best-of-N disclosure.
- **Why there is no forecast card, on the page itself:** three gates read from rows — a word clears its noise floor
  on the search segment; the same word holds on the holdout, spent once; shadow calls stored for 14 days. The box
  says "NO FORECAST CARD — stopped at: …" and names the first gate not passed. The page states it holds no reading
  for today. Rows from the fake sampler are counted apart and never enter a cell; rows under another question hash
  are counted and not re-read.
- **2 · The challenger — sampler `analog`** (`turning_point/analog.py`, revision `analog-v1-49c89ab3c554`): the 32
  most similar past states of the SAME symbol (four numbers per bar, all in ATR units: the move over 24 bars, the
  move over 4 bars, the distance from the 96-bar mean, ATR14/ATR96), and what price really did over the next 24
  bars, rescaled by ATR. Every path is a real stretch of stored closed candles; neighbours' futures had closed at
  or before the as-of bar (point-in-time) and do not overlap each other; deterministic; no torch, no weights, no
  download. It answers the SAME frozen question (hash `88c19c433d611210` unchanged) through the SAME harness —
  search 80%, holdout once, the noise floor — as its own population. One variant, no tuning knob: its parameters
  are its revision (pinned by test), and a changed number is a new population.
- **What is NOT claimed: that it beats Kronos.** It has NOT RUN on real candles — this session has none. The only
  measured facts: on a synthetic random walk it finds no candidate and its Brier sits at the no-model reference;
  on a synthetic series with a planted regime it reads EDGE CANDIDATE on search and holds on the holdout (the
  proof that the harness can say yes, without which a no means nothing); a call costs about 10 ms at 6,000 bars
  against Kronos's ~250 s. **Stated before anything is measured:** the likely verdict on real 1h candles is again
  NO ROBUST EDGE — direction over 24 bars is close to a coin. What the speed buys is a JUDGEABLE n (hundreds of
  independent points per cell, every symbol) instead of 58.
- **Harness changes, Kronos untouched:** a sampler that declares `min_history` is handed the closed bars up to the
  as-of bar (`sampler.draw`) and its grid starts where its library is 2,000 bars deep; every other sampler is
  called exactly as before. `--sampler analog` on `measure`, `skill`, `call`. A thin library is UNKNOWN / TOO_FEW,
  never a word.
- Tests: `tests/test_turning_point_record_5204.py` (11) — the GOLD-shaped loser reads NO ROBUST EDGE from rows with
  its exact counts; a candidate is named and the card still does not open (then holdout passes and it still waits
  for shadow); the headline's four words; fake rows and another question's rows; the page rendered through the
  real route with the gate and "no reading for today"; GET-only, login-gated, nothing else imports the record; the
  analog revision pinned; its paths real, point-in-time, non-overlapping, deterministic and scale-free; the
  harness's no on a walk and yes on a planted edge; the analog through `run_cell` and `make_call` with the holdout
  spent once and a pre-5.204 sampler called without the new keyword.

## 5.203 — VERDICT BOARD: evidence-verdict-v1 beside v2 for every lane, in its own box under the desk lanes and on `market/desk`

**No schema change. No migration.** No gate, threshold, level, lane decision, engine or recorded column changes.
Display and one append-only key on a read route. Nothing reads the board.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

- **Why (Shyam, 2026-11-19, reading GOLD's desk on 5.202):** three lanes said WAIT and one held a setup, so the
  only place evidence-verdict-v2 could be seen was the last line of one card's WHY block. "I want to see v2 card
  … so make new box."
- **The box** (`/desk`, directly under the four lane cards, id `verdict-board`): "🧪 Evidence verdict — V1 beside
  V2 · SYMBOL". Eight rows — Scalp, Intraday, Session, Swing × the two setup classes (HH/HL-BUY, LH/LL-SELL) —
  shown whether or not a lane holds a setup now. Per row: n, expectancy, the 90% interval, V2's word, V1's word,
  and what V2 changes: **SAME WORD**, **TICK WITHDRAWN** (V1 ticked a mean the interval cannot separate from
  zero), **CROSS WITHDRAWN** (the same on the losing side), or **UNDER THE FLOOR** (n < 20: neither rule speaks).
  A lane's live setup is marked "◀ this lane's setup now". A summary line counts the ticks and crosses V2
  withdraws; a cell answered from all symbols (the symbol's own cell under 20) says so.
- **No new population, rule or threshold.** Each cell is `desk.lane_history` (5.202) and the two words are
  `desk.history_verdicts`, the one function the lane's own Measured history row now calls too — so the board's
  row for a lane's live setup IS that lane's WHY row (tested). The floor is 20, as everywhere.
- **What the box is NOT, and says on its face:** a comparison of two WORDS on the same numbers, not of which
  rule performs better. That needs the outcomes that followed each word, scored out of sample; nothing has
  collected them yet (OPEN_ITEMS 2026-11-19).
- **`GET /api/v1/market/desk` gains `verdict_board`** (top level, beside `desk`; append-only): the same dict the
  page renders, so the Terminal — which recalculates nothing — can show the same box. A board that cannot be
  built is a named `fault` on the payload and on the page, never a missing key and never a 500.
- The opening prompt for the Terminal window that will show these (lane history, the break word, both verdicts
  and this board): `docs/NEXT_WINDOW_PROMPTS.md` §C.
- Tests: `tests/test_verdict_board_5203.py` (10) — eight cells in the lanes' order; the tick and the cross V2
  withdraws, and the two cells where both rules agree; a thin cell and a backed-off cell; an empty table as eight
  UNKNOWNs; the live-setup row equal to the lane's own WHY row; the box rendered under the lanes with every row;
  the live-setup branch entered through the real page; the fault branch rendered; API-to-page parity cell by
  cell; no engine, recorder or planner reading it.

## 5.202 — EVIDENCE READ ROUTES: the desk and the snapshot open to the read secret; four GETs for the research layer; a lane's history is its own engine's; a word beside DATA_STALE; evidence-verdict-v2 beside v1

**No schema change. No migration.** No gate, threshold, level, lane decision, engine, lifecycle rule or recorded
column changes. No reporter change. Read routes and display only; nothing here writes, dispatches or routes.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

- **Why (the bot side's message of 2026-11-18, on Shyam's instruction, and its addendum of 2026-11-19):** a
  read-only research layer now runs beside v7 (`brother_sniper_v7/evidence_layer`). It GETs this platform's
  evidence, labels each reading, and records an assessment in its own store; nothing reads its verdict and it can
  reach no webhook, bridge or executor. Witnessed on the box: with the brain secret, six evidence routes answered
  200 and `market/desk` and `market/snapshot` answered 401; four of the five sources it was asked to combine had no
  door a program could use. This release is those doors, plus three of the four findings the bot side raised in
  this repository's code. The fourth (the reporter) is confirmed and is NOT in this release — see the end.
- **`GET /api/v1/market/desk` and `/api/v1/market/snapshot` accept `api_or_brain`** (were `api_user`). Shyam's
  word: no new key — the bots already hold the read secret. The secret names no user, so the two user-scoped
  blocks of the snapshot (`exposure`, `history`) and the plan's MT5 placement are **UNKNOWN** for that caller —
  the snapshot builder's own "no user scope" word — and the payload says so in a new `caller_scope` block:
  UNKNOWN IS NOT FLAT. A user's API key reads exactly what it read before. The snapshot builds for **VIX and
  US500** like any other symbol (`market.structure`, `market.last_close`, `market.last_bar_ts`,
  `freshness.candles.state`; tested for both). `market.structure` is null when the classifier measured nothing —
  on stale bars or with fewer than two confirmed swings — and null is UNKNOWN, never MIXED.
- **Four new GETs** (`app/routers/api_evidence.py`, `api_or_brain`), each the builder's own dict with `as_of` and
  the builder's `rule` on it:
  - `GET /api/v1/evidence/board` → `evidence_board.panel()`.
  - `GET /api/v1/positioning/cot?symbol=` → `cot.board()`. Stored weeks only; a GET never starts a CFTC pull
    (tested). A symbol with no CFTC market here (US100, DXY, …) answers `tracked: false` with the reason, and no
    neighbouring market is offered as a proxy.
  - `GET /api/v1/evidence/context?symbol=&lane=` → `alignment.evidence_alignment()` + `combined_context.compact()`
    over the same fact pack the desk page builds, with the rows `compact()` was read from. `lane` is scalp /
    intraday / session / swing (default intraday, the page's own); an unknown lane is a 400, never a silent
    fall-back to intraday.
  - `GET /api/v1/evidence/lanes?engine=&symbol=&since=&after_id=&limit=&decision=` → resolved `lane_observations`
    rows, every column, oldest first, paged. **The order is the RESOLUTION order** (`evaluated_at`, then `id`),
    not the bar order: a swing candidate born on Monday resolves on Saturday, and a reader paging by bar time
    would walk past it for ever. One resolve sweep stamps many rows with one instant, so the cursor has two
    parts — send `next.since` and `next.after_id` back exactly as given. PENDING rows are never handed out.
    The payload carries the Evidence Authority sentence: paper lanes are a hypothesis generator, never a gate
    authority.
- **The two pinned sentences change, as asked.** "No engine reads the Evidence Board / the COT board" becomes
  **"nothing that can reach an executor reads it; the research layer records it"** (decided on Shyam's
  delegation), on both pages, in both builders' `authority` and in both tests. The protection is the same and is
  now pinned twice: the new router declares GET only, names no write and no network call, and imports no decider;
  and no planner, lane engine or recorder imports either builder (`tests/test_evidence_routes_5202.py`).
- **Finding A — the desk's "Measured history" row was another engine's number on three lanes, and it was not
  display-only.** `desk.setup_class_history` counts `DecisionRecord.auto_r` — the auto-v1 15m rounds of the AI
  comparison lab, every symbol pooled, keyed by structure and side — and `desk_view` printed it on all four lanes
  as each lane's own. The bot side read it as display only; one step further in the same function, `validity`
  chooses **UNPROVEN** or **PLAUSIBLE** from that row's n, so a 4h Swing lane could read "PLAUSIBLE — conditions
  hold, sample exists" on the strength of 15m rounds it never produced. Each lane now reads ITS OWN engine in
  `lane_observations` (`desk.lane_history`, rule `lane-history-v1`): resolved fills only (TP1 / SL / TIMEOUT with
  an R — the cell every other table uses), engine × symbol × structure × side, backing off to all symbols when the
  symbol's own cell is under 20 and saying which level answered. Engines are never pooled. The lab number keeps
  its exact value under the `history` key with its population named and `applies_to_lane` beside it, and appears
  as a reference row only on the Intraday lane, whose engine it counts. **What you will see:** the row's numbers
  differ per lane, and a lane whose own engine has under 20 resolved fills of that setup class now reads UNPROVEN
  where it may have read PLAUSIBLE. The floor is still 20. No lane decision, level or recorded row moves.
- **Finding B — a word beside DATA_STALE.** Through the metals daily break every GOLD lane said DATA_STALE: the
  lane gate ages a bar on `market_reference_time`, which knows the FX weekend and no symbol's own break. The gate
  is NOT changed (the engines are frozen, and `tf_candidate`, `autonomous_candidate` and the recorder do not read
  the new word — tested). A stale lane gains a second fact from the learned feed clock of v5.135, measured over
  OPEN minutes only (`desk.stale_context`, rule `stale-context-v1`): **SCHEDULED BREAK** (inside its limit once
  the symbol's learned break hours are left out), **NOT A BREAK** (silent while its market was open), **BREAK
  UNKNOWN** (under 14 days of bars — never inferred from silence). On the page: `DATA_STALE · SCHEDULED BREAK`
  under the WAIT, with the open-minute count and "the gate is unchanged: the lane stays WAIT". In the payload:
  `lanes[].c.stale_context`. A feed that dies inside a break reads SCHEDULED BREAK only until the market reopens;
  45 open minutes later it reads NOT A BREAK — a dead feed cannot excuse itself. The three words are registered
  on the desk legend (`/desk/legend`, group "Stale lane — break or feed?"); the legend audit refused the release
  until they were.
- **Finding D — `evidence-verdict-v2`, BESIDE v1.** v1 gives POSITIVE ✓ to n≥20 and a mean above zero, so +0.020R
  over n=99 wore a green tick. v2 (`services/verdict.py`) draws the two-sided 90% interval of the mean
  (mean ± 1.645·sd/√n, sample sd — the same arithmetic as the bot side's `history.cell`, so both sides print the
  same word on the same numbers): POSITIVE only when the whole interval is above zero, NEGATIVE only when it is
  below, otherwise **CANNOT SEPARATE**. v1 is not edited and is still computed everywhere. On the desk's Measured
  history row the ✓/✗ now follows v2 when the history carries its spread, and v1 is printed beside it
  ("CANNOT SEPARATE ? … · v1 beside it: POSITIVE ✓ …"); both dicts are in the payload (`verdict`, `verdict_v2`).
  A history with no spread has no interval and keeps v1's tick, exactly as before. **Not yet carrying v2:** the
  Adaptive card, the Evidence Lab and the fact pack's cell verdict still show v1 alone (OPEN_ITEMS 2026-11-19).
- **Found while opening the route (not changed):** `build_decision_snapshot` adds a private `_plan` handle (the ORM
  Signal and the raw scan) that its docstring says is "never serialized"; `market/snapshot` and `market/desk` have
  serialised it to API-key readers since v5.46. Payloads are redacted at ingest, so no secret is in it. Removing a
  key an existing reader may hold is its own decision under the append-only law, so API-key payloads are untouched;
  the brain caller, being new, never receives it. OPEN_ITEMS 2026-11-19.
- **A test that pinned a calendar date had rotted (fixed).** `tests/test_exit_replay_5123.py` dated its fixture
  2026-09-12; on 2026-11-11 that trade left the `/v7` page's 60-day window and the suite has been red on this
  branch's head since — the same fault as 5122 (PR #101), the same fix: the fixture is dated from today.
- **NOT in this release — Finding C, the reporter holds the last bar before a break until the reopen.** Confirmed
  in `agents/mt5_reporter/mt5_reporter.py`: `_push_rates` reads `copy_rates_from_pos(…, max(start_pos, 1), …)`, so
  the bar at position 0 is always treated as forming, and across a break it is the last CLOSED bar. Two
  independent witnesses (the Terminal's Finding E from production, the bot side from the code). The fix is a
  reporter release, it needs clock arithmetic in the one file whose clock has corrupted data before, and it
  changes WHEN the engines see the last bar of a session — which the Terminal's own note calls Shyam's decision.
  It is specified in `docs/REPORTER_LAST_BAR_SPEC_2026-11-19.md` and waits for his yes.
- Specs written, nothing built: `docs/REACTION_LEDGERS_SPEC_2026-11-19.md` (geopolitical and COT reaction ledgers —
  yes to both, decided on Shyam's delegation). The reply to the bot side: `docs/MESSAGE_TO_BOT_SIDE_2026-11-19.md`.
- Tests: `tests/test_evidence_routes_5202.py` (39) — auth on all six routes (no credential and a wrong secret
  401; the read secret and a read-only key 200); the brain caller's `caller_scope` and UNKNOWN exposure; the
  snapshot for VIX and US500; each route against its builder, with a parity check on the alignment; the lane tape
  paged two rows at a time across a shared stamp with no repeat and no skip; GET-only and import-graph pins; the
  per-engine cell and its back-off; UNPROVEN / PLAUSIBLE from the lane's own sample; v2 on the reported case and at
  its boundaries; the break word inside the break, after the reopen and with no history; the frozen engines and
  the recorder never reading it; the WAIT block rendered with and without the word.

## 5.201 — READ API: one row per MT5 account (`GET /api/v1/accounts`); trade rows name their ticket, account and attributed signal

**No schema change.** No strategy, threshold, gate, cost, cap or lifecycle rule changes. No reporter change. Read
routes only: one new GET and append-only keys on two existing GETs. Nothing here writes, dispatches or routes.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

- **Why (terminal acceptance, 2026-11-11, production):** the SignalMesh Terminal 2.1.0 run printed `no per-account
  route at /api/v1/accounts (HTTP 404)` and `trade rows carry: ticket (ABSENT), account_login (ABSENT), signal_id
  (ABSENT)`. With two MT5 accounts reporting, the only account figure the read API offered was `/portfolio`, a SUM
  over both, so the terminal showed one COMBINED total; and the trade→signal link that attribution-v1 has kept in
  `trades.signal_id` since 5.34 could not be read by any API consumer.
- **`GET /api/v1/accounts`** (read scope): one row per `mt5_accounts` row of the key's user — `login, broker, server,
  platform, currency, status, online, last_heartbeat, balance, equity, free_margin, floating_pnl`. Columns verbatim;
  `online` is `MT5Account.is_online` (a heartbeat under 300 s, Iron Rule 5). Never summed. No password, no password
  kind. Demo/live, used margin and margin level are NOT stored by this platform and are therefore absent from the
  row, not guessed.
- **`GET /api/v1/trades`**, four more keys per row: `ticket`, `account_login`, `signal_id` (the attributed signal's
  public id, or null — the link is read, never inferred), `comment`. Existing keys unchanged.
- **`GET /api/v1/signals`**, three more keys per row: `reason`, `market_structure`, `outcome`, verbatim columns.
- `/portfolio` is unchanged and stays the total.
- Tests: `tests/test_api_accounts_5201.py` — auth (no key / bad key 401, read-only key 200), another user's
  accounts and trades never appear, no credential key in any row, rows equal the columns and are not summed,
  `signal_id` is null for an unattributed trade and the signal's own id for an attributed one, GET changes nothing.

## 5.200 — REPORTER 1.11.0: the backfill log says "stored by the platform"; the pre-5.199 backfill sits under raw names (OPEN_ITEMS)

**No schema change.** No strategy, threshold, gate, cost, cap or lifecycle rule changes. Platform code unchanged
except the version; the reporter file on the Windows box is the deliverable.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

- **Reporter 1.11.0 (`agents/mt5_reporter/mt5_reporter.py`):** the backfill line now reads `N candles stored by the
  platform`. The number was already the receiver's count (v1.4.0: `_push_rates` sums `stored` from every reply and
  warns on sent ≠ stored), but the word "pushed" read as the sender's count and was misread twice on 2026-11-10 —
  once by this side. A push is not delivered until the receiver says what it stored; now the log says who counted.
- **Finding, from the receiver (psql on `candles`, 2026-11-10 ~22:47Z):** the bot side's 267,846-bar backfill of
  DE40 / BNBUSD / DOTUSD ran BEFORE 5.199 was live (bot-box log times are local, ahead of UTC), so those rows sit
  under the raw names (DE40 33,641 · BNBUSD 31,914 · DOTUSD 31,851) and GER40 / BNB / DOT hold only the live
  cycle's ~700 bars each since the deploy. Remedy is on the bot side: re-run the backfill for DE40, BNBUSD, DOTUSD
  (and the VIX contract, below) — the receiver now folds them. The raw-name rows remain as named orphans
  (OPEN_ITEMS); their removal is `candle_audit.wipe_series`'s job behind its gate, after a backup.
- **VIX:** IC Markets' `VIX_Z6` is listed but disabled (trade_mode 0, 0 bars, "Terminal: Call failed"); `VIX_X6`
  (November) carries bars. The bot side sends whichever contract is live; the suffix strip folds every month onto
  VIX, so the stored series is a STITCHED FRONT-MONTH and carries the roll gap each expiry — a property of the
  series, to be read as such, never smoothed. DXY_Z6 is the same shape.
- USTEC stays on US100 (5.199); the bot side keeps sending broker names.

## 5.199 — REPORTER ALIASES: DE40 → GER40, BNBUSD → BNB, DOTUSD → DOT; the IC Markets names the v7 reporter sends all fold onto canonical symbols

**No schema change.** No strategy, threshold, gate, cost, cap or lifecycle rule changes. Three append-only rows in
`SYMBOL_ALIASES`; nothing renamed or removed (Iron Rule 2).

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

- **Bot side (2026-11-10):** the v7 reporter on 52834417 now pushes DE40, USTEC, US500, VIX_Z6, EURGBP, EURJPY, GBPJPY,
  ADAUSD, BNBUSD, DOTUSD, XTIUSD, ETHUSD, XRPUSD, LTCUSD, SOLUSD, the forex pairs and US30 on 1m…1d. Every one of
  those names is now asserted to land on its canonical symbol (`tests/test_symbol_aliases_5199.py`). Only DE40,
  BNBUSD and DOTUSD were missing; the rest already mapped, and the dated-contract suffix (`VIX_Z6`, `DXY_Z6`) was
  already stripped before the alias lookup.
- **Not changed, on purpose — USTEC stays on US100.** The bot side wrote "NAS100 ← USTEC", but this platform has
  folded both USTEC and NAS100 onto US100 since the alias table was born, and every stored US100 bar, signal and
  lane row carries that name. Pointing USTEC at NAS100 now would open a second series for the same index — the
  A-CLOCK-NEEDS-TWO-WITNESSES fault in a different coat. If the bot side wants the index called NAS100, that is a
  rename of a canonical symbol with a migration, not an alias.
- **Orphan series, named not deleted:** bars the reporter pushed under DE40, BNBUSD and DOTUSD BEFORE this release
  were stored under those raw names and will stay there; new bars go to GER40, BNB and DOT. The raw-name rows are
  invisible to every page (no page asks for them) and harmless; removing them is `candle_audit.wipe_series`'s job
  behind its backup-and-depth gate, not a release's.
- Not from this reporter: DOGE (not offered by IC Markets) and LINK (only a Norwegian stock by that name). Any other
  venue's candles for them are a separate decision and would carry that venue in `source`.
- **Terminal:** every instrument SignalMesh stores is drawable; the list and the venue are SignalMesh's, the terminal
  adds none of its own.

## 5.198 — EVIDENCE BOARD: the first real event crashed the page (style maps lived in news.html); the EVIDENCE menu group; stale sources named in the UNKNOWN list

**No schema change.** No strategy, threshold, gate, cost, cap or lifecycle rule changes.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)" && curl -s -o /dev/null -w "evidence-board %{http_code}\n" localhost:8100/evidence-board

- **The 500, from the box (Shyam, 2026-11-06 ~20:50Z):** the data builder was fine (`panel()` printed BULLISH CONTEXT,
  10 conflicts, 11 unknowns, 109 events); the render died on the first geopolitical event because the shared card
  macro reads two style maps (`sev_style`, `fresh_style`) that lived at the top of news.html and did not travel with
  the import. The test database held no event, so the macro never ran under test. Both maps now live in
  `_news_event_card.html`, defined once for both pages; news.html imports them from there. Every render test now
  seeds a real event, so the card macro runs under test on both pages.
- **UNKNOWN list:** `series_status` returns rows, not a map; the board had silently skipped stale official series.
  Each series whose source, retrieval, observation or validity is not right is now named with its reason.
- **Menu (Shyam's ask):** one fold-away group EVIDENCE — Evidence Board, Macro & News, News Evidence, Positioning
  (COT), Live Journal — placed after WORKSPACE, below the TERMINAL group the terminal window landed on the box's
  branch (PR #97). Nothing else in the menu moved.
- Tests: the two render tests now seed an event; +assertions that the maps are defined once.
- **Base red, not this release's:** `test_every_menu_link_renders_for_a_logged_in_user` walks every menu link and
  turned red on the box's branch when PR #97 added `/terminal/`, which the app does not serve (Caddy does).
  The test now names that one link as external, with the reason, and skips it; the link is untouched.

## 5.197 — EVIDENCE BOARD (/evidence-board): macro and geopolitical evidence on one page, kept apart; a cautious summary word; the preview checklist without a call

**No schema change.** No strategy, threshold, gate, cost, cap or lifecycle rule changes. One new read-only page and one
shared template partial; the News page renders the identical card from the same partial.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)" && curl -s -o /dev/null -w "evidence-board %{http_code}\n" localhost:8100/evidence-board

- **Shyam's approval (2026-11-06, "CHECKLIST = YES"):** an evidence dashboard, not a trading predictor. Built as a
  SEPARATE PRESENTATION LAYER (`app/services/evidence_board.py`, `app/routers/evidence_board.py`,
  `dash/evidence_board.html`) that only reads the builders the pages already use: the scorecard, the engine snapshot,
  the series status, the first prints, the nowcast FAMILY (names only) and `news_facts.board`. It stores nothing.
- **1 · Summary word** at the top — BULLISH CONTEXT / BEARISH CONTEXT / MIXED EVIDENCE / INSUFFICIENT EVIDENCE — from
  released figures ONLY (`summarize`): at least three categories must vote and lean at least two to one; thin
  coverage or fewer voters reads INSUFFICIENT EVIDENCE. For the dollar, said on the page. No probability, no model.
- **A · Economic evidence:** the PREVIEW CHECKLIST for releases inside 7 days — the frozen family's named inputs with
  their latest first print, period, publication day, age, direction vs the print before and source; proprietary
  inputs UNKNOWN by name; consensus and previous from the calendar; **no "our call"** (the nowcast P1 verdict stands).
  Then the scorecard partial unchanged, and a data-quality line (feed actuals, FRED, revisions seen, first-print series).
- **B · Geopolitical evidence:** the same event cards as /news (`_news_event_card.html`, the macro moved verbatim out
  of news.html so both pages render one presentation): publisher, headline, published/updated, link, freshness,
  event confidence SEPARATE from market direction (UNKNOWN, no validated convention), affected assets as CONTEXT.
  Counts, feed state, and a link to /news with its asset filters, which are untouched.
- **C · Conflicts** listed, never resolved: categories that disagree, prints that beat consensus but fell vs previous,
  engine components pulling against each other (weights: defaults). **D · UNKNOWN** listed: unreleased or unverified
  rows, series not fresh, checklist inputs with no first print, and every event's direction.
- **Separation is mandatory and tested:** a hundred CONFLICT headlines leave the word exactly as the figures left it.
  Iron Rule 1 tested: one GET, no write, no executor import; no service reads the board.
- Tests `tests/test_evidence_board_5197.py` (5).

## 5.196 — MACRO NOWCAST: the bar is the better baseline (a smoother is not a candidate); the split runs over the releases a variant can speak on; a claims-only payrolls variant

**No schema change.** No strategy, threshold, gate, cost, cap or lifecycle rule changes. Nothing visible on any page.
A changed family line is a NEW population: the config hash changes; 5.195's rows stay under the old hash.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -m scripts.macro_nowcast --job backtest --indicator "Non-Farm Payrolls" | tail -5

- **First real run (5.195, first prints fetched: 16 series OK, PAYEMS 857 first prints from 1955):** the `persist`
  variant printed EDGE CANDIDATE on 646 scored releases — MAE 171.4K vs naive persistence 202.3K — but the
  trailing-12 mean scores 174.0K: the variant is a smoother, and the verdict compared against the wrong bar.
  The bar is now the BETTER of the two baselines; a candidate needs a lower MAE than it AND the Wilson low of
  "closer than the bar" above 50 %. (For scale, the street's consensus misses payrolls by ~70–80K.)
- **The `leading` variant scored 0 of 684:** FRED's ADP first prints begin 2022-09, so every search release (1955
  to ~2012) was honestly UNKNOWN — and the whole usable span fell in the holdout. The search/holdout split now cuts
  the releases whose inputs were all released before the day (the variant's universe), by date; fewer than
  MIN_FIT + 20 usable releases reads **NOT TESTABLE YET** with the first usable period, never a number.
- **A claims-only payrolls variant** (`claims`: 4-week claims change, prior payrolls; ICSA first prints from 2009),
  declared before any of its results were seen because ADP cannot be tested for years; best-of-3 disclosed.
- The fetch status carries FRED's own error sentence (the key, if echoed, is masked) — 5.195 said only "HTTP 400"
  when the .env line still held the placeholder.
- Tests +3.

## 5.195 — MACRO NOWCAST P1: forecast the RELEASE from first prints — the offline test harness, no column yet

**Schema change — two new TABLES, `macro_first_prints` and `macro_nowcasts` (create_all creates them; no column is
added to an existing table, so readyz must still print `"schema":"MATCH"`).** One new setting, `BB_FRED_API_KEY`
(a secret: never logged, never printed). No strategy, threshold, gate, cost, cap or lifecycle rule changes. Nothing
visible on any page: by the spec Shyam approved on 2026-11-06 (brother-developer `docs/MACRO_NOWCAST_SPEC_2026-11-06.md`)
the "our call" column (P3) comes only after this offline test (P1) and a shadow period (P2).

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"

Then, with the key in .env (free at fred.stlouisfed.org → My Account → API Keys):

    cd /srv/brotherbot && docker compose exec -T app python -m scripts.macro_nowcast --job fetch
    cd /srv/brotherbot && docker compose exec -T app python -m scripts.macro_nowcast --job backtest --indicator "Non-Farm Payrolls"

- **Point in time, by construction (`app/services/macro_nowcast.py`):** `macro_first_prints` holds each period's value as
  FIRST published and the day it was published (ALFRED through the FRED API, `output_type=4`; append-only; a
  disagreement is logged, never written). A nowcast for a print released on day D uses only inputs released before D
  and fits only on target prints released before D. The test proves the leak case: a same-month input that lands after
  D makes every row UNKNOWN, never a number.
- **A frozen, hard-capped family:** ≤3 named leading inputs per indicator, written once (`FAMILY`, hash on every row);
  two variants, `leading` and `persist` (previous two prints); best-of-2 disclosed on every report. Non-Farm Payrolls
  ← ADP, 4-week claims change, prior payrolls; Unemployment ← prior rate, claims, continuing claims; Core PCE ← CPI
  core and PPI core of the same month; CPI ← WTI, prior core, prior CPI; Housing Starts ← prior permits; Industrial
  Production ← manufacturing hours; Initial Claims ← prior week and 4-week mean; Retail Sales and Durable Goods persist-only.
- **The bar in the backtest is persistence and the trailing-12 mean** (consensus has no free history); a variant is an
  EDGE CANDIDATE only when the Wilson low of "closer than persistence" clears 50 % AND its MAE is lower; otherwise
  NO ROBUST EDGE for that row — a valid end: that row stays UNKNOWN (no skill). Search 80 % / holdout 20 % by release
  date; the holdout is spent once per (indicator, variant, hash) and refused thereafter; reruns skip stored points.
- **Iron Rule 1 by construction:** nothing reads `macro_nowcasts` — not the engine, not the scorecard, not the desk
  (tested); the package imports no order path. `python -m scripts.macro_nowcast --job fetch|backtest|report` runs
  inside the app container in seconds (no torch, no GPU).
- Tests `tests/test_macro_nowcast_5195.py` (8).

## 5.194 — TURNING POINT P1 VERDICT: NO ROBUST EDGE on GOLD 1h and SILVER 1h; a hit rate within sampling noise is not an edge candidate

**No schema change.** No strategy, threshold, gate, cost, cap or lifecycle rule changes. Nothing visible on any page —
and by this verdict, **no turning-point card is built.** The Quant Lab Law counts this as a successful outcome.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

- **GOLD 1h, 58 independent search points (2023–2026):** TOP n=28 hit 0.32 vs base 0.43; BOTTOM n=21 hit 0.48 vs base
  0.53; Brier 0.39 / 0.37. **SILVER 1h, 60 independent points (2016–2024):** TOP n=22 hit 0.55 vs base 0.53 (+0.02,
  noise floor +0.175); BOTTOM n=23 hit 0.30 vs base 0.47; Brier 0.38 / 0.39. Always guessing the base rate scores
  0.25. On the weakest and the strongest asset alike: direction at chance or worse, confidence badly miscalibrated
  (frequent exact 0/1 samples). Kronos-small zero-shot, revision 901c26c…, at the frozen question (hash
  88c19c433d611210). Neither holdout was spent — a holdout confirms a candidate, and there was none.
- **Verdict wording fixed:** 5.191 printed "EDGE CANDIDATE" for SILVER TOP on 12 hits in 22 against 11.7 expected. A
  candidate now needs its lift to clear 1.645 binomial standard errors of the base rate (`lift_needed`, reported per
  word); otherwise "NO ROBUST EDGE (within sampling noise; +X needed at n)". Test +1.
- **What stays:** the tables and 120 stored rows (immutable evidence), the harness, the research image behind
  the `research` profile. **What does not happen:** P2 shadow, P3 card, P4 finetune — unless Shyam asks for a
  third cell (US100 1h, ~4.4 h) or a new question/model as a NEW population under the same laws.

(Numbered 5.194: the platform window's Stock Hunter 5.192 and 5.193 landed on the box's branch first.)

## 5.193 — Stock Hunter research: the R1 reading recorded (B0 + Group E on the frozen ledger: NO EDGE / INCONCLUSIVE; the loss is timing and costs); the cost-floor exclusions counted by kind

**No schema change. No strategy, threshold, gate, cost, cap or lifecycle rule changes.** Docs plus one report
cosmetic. Deploy only with the LIVE BEFORE COMMAND witness; the research runs do not depend on it.

    cd /srv/brotherbot && git rev-parse --abbrev-ref HEAD && git log --oneline -1 && docker compose exec -T app python -c "import app; print(app.__version__)"
    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 540 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T stockhunter python -m scripts.stock_hunter_backtest --group B --cost-pass s5_c0 --from 2026-10-22

- **docs/research/2026-11-05_R1_regimeL_baseline_groupE.md** — the first filled results record, from Shyam's
  pastes of eight runs (fingerprint `a8c3e984c4fa`, registry `03fc9c259950`, config `d019b23500e2`, 11 sessions,
  replay = ledger on 956/956). B0: train −0.086 R [−0.167, −0.017] net at the lightest pass, validation +0.015
  [−0.175, 0.088]; gross +0.06 R against 0.12–0.21 R of costs. Group E: E1 buffer neutral, no-invalidation
  worse (NO EDGE), cost floor positive on validation but INCONCLUSIVE (train disagrees, n shrinks), **E3 is a
  no-op — every qualified signal is already with-trend by the production families' own rule** (recorded, not
  edited). Three cells separate and all describe timing: entries 0.25–0.50 ATR away (n=221, −0.15 R, interval
  below 0), fills one or two bars after the plan (n=72, −0.25 R), the hours after 10:30.
- The backfill is on record: manifest `bf1d-20261105-191608`, 1,786 symbols, 404,659 daily bars inserted,
  1,729 complete, 57 prefix-only (young listings), 0 holes, nothing fabricated, stored bars untouched.
- Report cosmetic: the cost-floor exclusions were keyed by each row's own numbers; they are now one count,
  "below the cost floor (R < k × cost)".
- Next (design §11.3): Group B daily (the backfill makes the 200-day EMA available), then R2 — the replay engine
  over history for Group D standalone daily plans, the test the timing cells point at.

## 5.192 — Stock Hunter RESEARCH HARNESS (research-v1, regime L): B0 with diagnostics, Group E, Group B; the daily backfill; retention 400; the day-eight baseline recorded — developed as 5.186 on claude/brother-bot-trading-platform-58o7gr, renumbered on the box's branch (claude/quirky-davinci-8wvfxd, whose 5.186 is the Signal Feed)

**Schema: three NEW tables, no ALTER** — `sh_research_runs`, `sh_research_holdout_spends`, `sh_data_manifests` are
created by `init_db()` (create_all) on restart. Written only by the harness and the backfill; never read by the
scanner, the alerts, the lifecycle or a page. **No strategy, threshold, gate, cost, cap or lifecycle rule
changes** (the 5.184 pin test still holds; config `d019b23500e2`). One SETTING changes: `bars_5m_retention_days`
90 → 400 (Shyam's decision 2; raising never deletes). **Registry v2** (hash `03fc9c259950`): the Group D
definitions carry the source wording Shyam supplied after the approval, replaced BEFORE any run (design §11.4).

LIVE BEFORE COMMAND (CLAUDE.md): first the read-only witness, pasted back —

    cd /srv/brotherbot && git rev-parse --abbrev-ref HEAD && git log --oneline -1 && docker compose exec -T app python -c "import app; print(app.__version__)" && git status --short | head -5

Expected: `claude/quirky-davinci-8wvfxd`, head `599500a` (the 5.191 merge), version `5.191`, a clean tree. Then:

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 540 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T stockhunter python -m scripts.stock_hunter_verify && docker compose exec -T stockhunter python -m scripts.stock_hunter_backtest --plan

Then, in this order, each pasted back before the next:

    cd /srv/brotherbot && docker compose exec -T stockhunter python -m scripts.stock_hunter_backfill_daily --dry-run
    cd /srv/brotherbot && docker compose exec -T stockhunter python -m scripts.stock_hunter_backfill_daily --days 300 --extra SPY,QQQ,IWM
    cd /srv/brotherbot && docker compose exec -T stockhunter python -m scripts.stock_hunter_backtest --baseline --cost-pass all
    cd /srv/brotherbot && docker compose exec -T stockhunter python -m scripts.stock_hunter_backtest --group E --cost-pass all

Shyam, 2026-11-05: the six decisions of design §10 approved with conditions (recorded in design §11); "think
better performance, not what I told".
- **The day-eight baseline (observation 2026-10-22 → 10-28, frozen code) is recorded** in
  docs/STOCK_HUNTER_FREEZE.md §7: 285 resolved, 24.2 % wins, mean +0.001 R gross, **−0.114 R after costs
  (n=285)**, PF 1.00, 176 of 285 exits INVALIDATED_MTM; stop/target-only 46 W / 36 L mean +0.68 R (n=82, the
  survivors). **NO EDGE on the observation window** — a result, not a failure.
- **`stockhunter/research/`** (research-v1): `registry.py` (the 40 pre-registered variants, cap-checked at load,
  hashed into every run), `simulate.py` (a pure replay of the production lifecycle; the equivalence test against
  `advance` on the 5.175 fixtures is the guard; fill-based R beside the ledger's arithmetic; the post-entry
  invalidation buffer is a parameter), `ledger.py` (regime L dataset, chronological splits with an embargo,
  populations, the data fingerprint), `costs.py` (the four passes), `stats.py` (block bootstrap by session, Holm
  across the whole registry, PF and drawdown only at n ≥ 20, the verdict rules), `groups.py` (B0, Group E, Group
  B, and the DIAGNOSTICS: cost share, time of day, distance to entry, bars to entry, family × direction, order
  kind, exit kind, agreement with the ledger), `harness.py` (the run; one `sh_research_runs` row per variant;
  the holdout spent only for a CANDIDATE, once per experiment id, refused by the database the second time),
  `report.py` (the markdown of the results template).
- **`scripts/stock_hunter_backtest.py`** — `--plan` (writes nothing), `--baseline`, `--group E|B`, `--variant`,
  `--cost-pass all`, `--as-of`, `--spend-holdout`. Regime H (groups A, C, D) refuses until R2: it needs the
  backfilled history and the replay engine — nothing is run on data that does not exist.
- **`scripts/stock_hunter_backfill_daily.py`** — completed daily bars for the admitted universe + SPY, QQQ, IWM,
  in batches, insert-ignore (a stored bar is never touched), every gap recorded in `sh_data_manifests`
  (prefix vs holes, per symbol), fingerprint, commit; `--dry-run` makes no call.
- Verify: the alert-gating row said "cap=15/day/subscriber (operator exempt)" since 5.175 — wrong words; now
  "3 NEW setups/day scanner-wide (operator INCLUDED)". The harness row reports the registry hash, runs, spends
  and manifests (UNKNOWN until a run exists). New `bars storage` row: counts, table size, the first prune date.
- **Reprioritised by expected leverage (design §11.3)**: diagnostics → Group E → the horizon question (Group D
  standalone daily plans, where a 15-minute delay and a 5-minute-ATR stop stop mattering) → Group B daily → A, C.
Tests: registry count/caps/hash; simulator ≡ `advance` on seven lifecycle shapes plus gap fill and buffer;
costs, bootstrap determinism, Holm, verdict rules, splits with embargo; the harness on a 12-session fixture
ledger (B0, diagnostics, agreement 100 %, Group E semantics, run rows, holdout refusal/spend/second refusal,
regime H refusal, no signal written); Group B classes; the backfill with a fake provider (holes and prefix
gaps recorded, a stored bar untouched, dry run writes nothing).

## 5.191 — TURNING POINT: the test grid is anchored to the data (a rerun lands on stored points), and only non-overlapping points count

**No schema change.** No strategy, threshold, gate, cost, cap or lifecycle rule changes. Nothing visible on any page.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose --profile research build turning_point

- **The flaw, from the stored rows (Shyam's paste):** GOLD 1h run 1 stored a point at 2023-05-01 15:00Z, run 2 started
  at 17:00Z the same day. The grid hung off the NEWEST bar, two bars had arrived between the runs, so run 2's grid
  was run 1's shifted by two hours: half its 60 points would have been near-duplicates (22 of 24 outcome bars
  shared) and the report would have called 90 points what was 60. Run 2 was stopped after ~4 points.
- **Grid anchored to the data:** it starts at the oldest usable bar, or on the residue of the cell's oldest stored
  point, steps `--step` bars, and a cap keeps every ceil(len/max)-th point from the origin — 30 points are a subset
  of 60, a rerun skips exactly what is stored, and two new bars move nothing.
- **Independence:** the report's statistics and Evidence-Law labels now use only rows whose outcome windows do not
  overlap (as_of at least H bar-lengths after the last kept row); `points` says how many rows exist, `independent`
  how many count. The ~4 off-grid rows of run 2 stay stored and are handled by this rule.
- Progress line and `note` carry `distinct_paths` per point, so a degenerate sample is visible in the log.
- **GOLD 1h, first 30 search points (for the record):** base down 0.50 / up 0.47 / none 0.03; PROBABLE TOP n=14 hit
  0.57, PROBABLE BOTTOM n=13 hit 0.62; Brier 0.288 / 0.274 (worse than the 0.25 of always-the-base-rate: direction
  slightly above chance, confidence overstated); 5 of 32 rows at an exact 0/1. Verdict **CANNOT SEPARATE** (n<20).
- Tests +2.

## 5.190 — TURNING POINT: a run of hours commits every point as it is made, prints progress, and a search run resumes

**No schema change.** No strategy, threshold, gate, cost, cap or lifecycle rule changes. Nothing visible on any page.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose --profile research build turning_point

- **Why:** the first GOLD 1h search run (30 points, ~2.5 h at 261 s a call) was silent until its last line and
  wrote its rows only at the end — a crash at hour two would have lost hour one, and `docker logs` could not tell
  "running" from "hung". Now every point is committed when it is made, a progress line per point goes to stderr
  (`[k/n] SYMBOL tf segment as_of … p_up p_down WORD → outcome · seconds`), and a SEARCH run skips the as-of points
  already stored for the same (segment, config hash, model revision) so an interrupted run resumes. The cell report
  is recomputed from the stored rows, never from the run's memory (`points`, `new_rows`, `skipped_stored`).
- **A holdout never resumes.** Any holdout row still refuses the run (spent once); an interrupted holdout is a spent
  holdout, and what it stored is what it is.
- Test +1 (a sampler that dies after four points; the rerun resumes with four skipped and six new).

## 5.189 — TURNING POINT: the sampler read re-decoded HISTORY as the forecast (caught by the measurement); forecast slice, path diagnostics, thread cap

**No schema change.** No strategy, threshold, gate, cost, cap or lifecycle rule changes. Nothing visible on any page.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose --profile research build turning_point

- **The fault, from the first measurement on the box (GOLD 1h, 2026-11-05 11:00Z bar):** 32 of 32 paths said
  "+1 ATR first" — `p_up 1.0, p_down 0.0, p_range 0.0`. Not a market fact: the inference loop returns the
  re-decoded CONTEXT followed by the forecast, the library's `generate` slices `[-pred_len:]`, and the 5.188
  sampler did not, so it judged the first 24 bars of 400-hour-old history, identical on every path. No row was
  stored (the measure job stores nothing by design). `closes_from_paths` now keeps only the last H steps and
  refuses a path shorter than H; `--job measure` prints `diagnostics` (distinct paths, spread of the final close
  as % of now) and reports **FAULT / UNKNOWN** when every path is identical. Tests pin both.
- **Measured on the box:** Kronos-small revision `901c26c1332695a2a8f243eb2f37243a37bea320`, weights 99 MB +
  tokenizer 16 MB (cached in the `tpmodels` volume), load 9.8 s, **205 s per 32-path call on all cores** — the
  skill test is sized from this, not from hope: one cell of 30 search points is ~2 h; the full universe is days.
  So the run goes one cell at a time, detached, and the research container is capped (`cpus: 2.0`,
  `BB_TURNING_POINT_THREADS=2`) because it shares the box with v7, the brain and the dashboard.
- **Pin the population:** `BB_TURNING_POINT_MODEL_REVISION=901c26c1332695a2a8f243eb2f37243a37bea320` in .env.

## 5.188 — TURNING POINT P1: the "probable TOP / BOTTOM" question as an offline skill test, Kronos in its own container, no card yet

**Schema change — two new TABLES, `tp_calls` and `tp_config` (create_all creates them; no column is added to an
existing table, so readyz must still print `"schema":"MATCH"`).** No strategy, threshold, gate, cost, cap or
lifecycle rule changes. Nothing new is visible on any page: by the spec Shyam approved on 2026-11-05
(brother-developer `docs/TURNING_POINT_CARD_SPEC_2026-11-05.md`) the card (P3) comes only after the offline
skill test (P1, this release) and a shadow period (P2) — none skipped.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"

Then, hand-started and sized from a measurement first (the research image builds torch on CPU, several minutes):

    cd /srv/brotherbot && docker compose --profile research build turning_point && docker compose run --rm turning_point python -m turning_point.run --job measure --symbol GOLD --tf 1h

- **The frozen question (`turning_point/config.py`, hash on every row):** newest 400 closed bars, ATR(14), H = 24
  bars, N = 32 sampled paths (T 1.0, top_p 0.9); P_down = share of paths whose CLOSE touches now − 1·ATR before
  now + 1·ATR within H; P_up the mirror; word PROBABLE TOP / BOTTOM at P ≥ 0.60, else NO EDGE; the numbers are
  always shown, the word is a label. A changed number is a NEW population (new hash), never a re-reading.
- **Kronos stays a frozen sensor:** `turning_point/kronos_vendor/` is the MIT model code at commit 67b630e with ONE
  edit — `auto_regressive_inference(..., return_paths=True)` returns every sampled path, because the library's
  `predict` averages them and a mean path is not a probability. The Hugging Face commit actually loaded is recorded
  on every row; a new revision is a new population, never pooled.
- **Freshness Law:** candles stale (newest closed bar older than 2 bar-lengths), fewer than 200 closed bars, or a
  bar that closes in the future (clock fault) → UNKNOWN with the reason; nothing stored, never a direction.
- **P1 harness (`--job skill`):** per symbol × tf over the stored closed candles, first 80% SEARCH, newest 20%
  HOLDOUT spent once per (symbol, tf, config hash, model revision) and refused thereafter. Every as-of point is a
  `tp_calls` row with its outcome by the same rule. Report per cell: base rate vs hit rate per word, Brier per side,
  n with the Evidence-Law label (UNPROVEN < 20, EARLY < 100, JUDGEABLE), selection bias disclosed as
  best-of-K cells. **NO ROBUST EDGE is reported as a valid end.** A `fake` sampler (seeded random walk) exists for
  tests and dry runs and says so on every row.
- **P2 read-models, no loop yet:** `--job call` (one shadow call at the newest closed bar), `--job outcomes`
  (filled once from stored closed candles), `--job calibration` (per cell, never pooled).
- **Iron Rule 1 by construction:** the package imports nothing that reaches a gate, a lane, v7, the brain or an
  executor (`tests/test_turning_point_5188.py` scans for it); the tables have no column for lots, orders, tickets
  or accounts. The app image ships the package for its two tables only; torch lives in `Dockerfile.turning_point`.
- Tests `tests/test_turning_point_5188.py`.

## 5.187 — Signal Feed: a future-dated row says "clock fault" in words; the twin EA's rows say "no door"; LIVE BEFORE COMMAND in CLAUDE.md

**No schema change.** No strategy, threshold, gate, cost, cap or lifecycle rule changes.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

- **/feed:** the first live page showed BS-MT5 rows at "-118 min ago". A negative age is a clock fault (the twin EA
  stamps `fired_at` in broker time, +2h/+3h, and the ingest reads it as UTC), so the card now says "stamped N min in
  the FUTURE — broker time read as UTC; a clock fault, not a market fact" instead of a minus sign. BS-MT5 rows carry
  no v7 route: door reads "no door (EA journal posted straight to the platform)" instead of UNKNOWN (UNKNOWN).
- **CLAUDE.md — LIVE BEFORE COMMAND (Shyam, 2026-11-05):** no deploy/update command on the strength of a document;
  witness branch, head, version and log on the box first. Born of /feed being 404 for twelve days on the wrong branch.
- Test `tests/test_feed.py` (+1).

## 5.186 — Signal Feed: one page, every verdict the arms mirrored, in the words of v7's Telegram line

**No schema change.** No strategy, threshold, gate, cost, cap or lifecycle rule changes. Read-only page.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"

Shyam, 2026-10-24: "tell me where I can see the list … if not have, make this list with one page". Built by the
bot side (additive files only: `app/routers/feed.py`, `app/templates/dash/feed.html`, one nav line, one
router registration).
- **/feed** (Workspace → 🎯 Signal Feed): every `DecisionEvent` of the arms (v7 · v18 · mt5), newest first, as
  cards shaped like v7's Telegram line — `🎯 <sensor> <dir> signal · <SYMBOL>` / From (the sensor, in v7's own
  words) / Door (`pine_mirror` · `council_forward` · `independent_bot`, in words) / grade · tf · signal id ·
  decision id / Entry · SL · TP · R:R / Verdict: status · gate · reason · ticket when placed · "the ARM refused ·
  bridge HTTP n" for executor-stage rows. Filters: arm, door, sensor, symbol, rows (10–300). Counts by stance,
  door and sensor over the rows shown.
- Freshness Law: an absent field renders UNKNOWN; an empty feed says "nothing was mirrored", never "nothing
  happened". Iron Rules 1 and 3: shows and counts, never clears, widens or dispatches.
- Test `tests/test_feed.py` (3).
## 5.185 — CRYPTO HUNTER: a separate, NON-EXECUTABLE research module over Binance SPOT public data (eight pages, lifecycle ledger, cost-aware gates, investment research, replay foundation)

**Schema change: 19 new tables, all `ch_*`, no existing table touched.** `create_all` creates them at startup (the
model module is imported in `app/models/__init__.py`, the same contract as Stock Hunter's `sh_*`). Migration note:
`backup -> git pull -> docker compose build --no-cache app cryptohunter -> up -d -> verify`; no ALTER, no data
migration. Tables: ch_candles, ch_coverage, ch_universe, ch_book_snapshots, ch_scan_runs, ch_candidates, ch_signals,
ch_signal_events, ch_alerts, ch_outcomes, ch_provider_events, ch_heartbeats, ch_subscriptions, ch_controls,
ch_config_versions, ch_config_changes, ch_watchlist, ch_thesis_revisions, ch_backtest_runs.

    cd /srv/brotherbot && ./scripts/backup.sh && git pull --ff-only && docker compose build --no-cache app cryptohunter && docker compose up -d app cryptohunter && sleep 120 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T cryptohunter python -m scripts.crypto_hunter_verify

**Stock Hunter is untouched** (frozen per docs/STOCK_HUNTER_FREEZE.md; the 5.184 pin test still holds). The two
hunters share only the database session, the page base template, the Telegram sender and the audit log.
- **Namespace.** Package `cryptohunter/`, env prefix `BB_CRYPTOHUNTER_*`, URL prefix `/crypto-hunter/*` (the `/crypto`
  path is the existing Crypto Analysis page), API `/api/v1/crypto-hunter/*` (GET only), signal prefix `CH`, compose
  service `cryptohunter` (`python -m cryptohunter.run`), config `config/crypto_hunter.yaml` + `config/crypto_universe.yaml`,
  nav group CRYPTO HUNTER with the eight pages, admin page `/admin/crypto-hunter`.
- **Data (docs/CRYPTO_HUNTER_BINANCE.md).** Binance SPOT public REST only (data-api.binance.vision; api.binance.com
  fallback): exchangeInfo, 24h tickers, book tickers, depth, klines (4h · 1h · 15m · 5m · 1d), aggTrades. No key, no
  order endpoint, no account. Weight budget under the 6000/min limit; 429 backs off; 418 is a recorded ban. CLOSED
  candles only (the forming candle is counted and dropped); integrity refusals (high<low, off-grid, zero volume),
  gaps and duplicates are recorded, never repaired. **Two clock witnesses**: the box clock and `/api/v3/time`
  must agree within 5 s or the run is SKIPPED. Witness candles (BTCUSDT/ETHUSDT) stale → STALE run, nothing qualifies.
- **Universe snapshot** (`ch_universe`): USDT-quoted, TRADING, spot-allowed, no leveraged tokens, stablecoins/fiat
  excluded, 24h quote volume ≥ 20M, live spread ≤ 10 bps, ≥ 60 days of 1d history, ticker fresh, top 60 by liquidity;
  every exclusion with its reason; each scan run names the snapshot it ran on.
- **Strategy** (UNTESTED starting values): three hard-capped families — PULLBACK_LIMIT (4h+1h trend, 15m structure,
  LIMIT at the 1h EMA20 / swing), BREAKOUT_STOP (closed 15m break of the 1h swing with follow-through, volume and
  aggressor side, STOP above the consolidation), RANGE_EDGE_LIMIT (4h range, 15m rejection at the edge). Levels from
  structure bounded in 1h ATR, tick-rounded; chase guard: a crossed STOP or a passed LIMIT is MISSED — DO NOT CHASE.
- **Gates A–E on every row that would qualify:** A data (every timeframe fresh, clock witnessed, book current),
  B context (4h not against; market regime from the witnesses: a conflict is CONFLICT_REVIEW, a sudden move blocks),
  C 5m confirmation, D liquidity (24h quote volume, live spread, visible depth, book-walk slippage), E levels/costs
  (RR after estimated fees + spread + slippage ≥ 1.5; costs ≤ 0.35 R). Fees assumed 0.10 %/0.10 % (tier UNKNOWN, said
  on every card); nothing is assumed zero — a missing fee key refuses the config. Score orders only.
- **Limits.** 5 new setups per UTC day (DAY_LIMIT beyond), 5 NEW-setup alerts per UTC day across the whole scanner
  (CAPPED beyond), 4 pending cards; zero is a valid day. Kill switch (`BB_CRYPTOHUNTER_ALERTS_ENABLED`, and the
  operator switch `alerts_paused` with a reason). Synthetic rows are never alerted, even when written PENDING by hand.
- **Lifecycle** (`ch_signals`, append-only `ch_signal_events`): NEW → ACTIVE → TRIGGERED → (TP1) → COMPLETED; INVALIDATED /
  UNFILLED without a fill (no R); EXPIRED after a fill (marked to the close, kept apart as EXPIRED_MTM); AMBIGUOUS
  (entry+stop or stop+target in one candle — no result). The plan is frozen at writing; a recomputation is a REVISION
  event with original and proposed, never applied. Fill rules documented (LIMIT needs a trade-through by one tick; STOP
  gapped fills at the open). Outcomes from the fill: MAE/MFE, horizons, gross R, cost R, net R, times.
- **Pages.** Screener (every row with its conditions, gates, costs), Cards (max 4 pending that pass every check NOW;
  BLOCKED when the last scan failed; MISSED — DO NOT CHASE when the price passed the entry), Signals (ledger with
  filters), Alerts (delivery ledger, global and personal cap), Performance (seven-day report with n beside every
  number, resolved apart from open/unfilled/ambiguous, exits split, PRELIMINARY under n=20), Universe (snapshot +
  rules + stored coverage), Settings (subscription, active config version + hash, change log), Investment Plan
  (verified facts vs ESTIMATE vs UNAVAILABLE; append-only thesis revisions; no signal reaches a thesis).
- **Operations.** `python -m cryptohunter.run --once --job scan|universe|deliver|outcomes|history|health|report|replay`;
  `scripts/crypto_hunter_verify.py` (connectivity with both clocks, freshness, book, headroom, ledger health, 7-day
  report). Replay (`ch_backtest_runs`): validated coverage only, historical universe from stored volume, book assumed,
  80/20 holdout spent once; labelled BACKTEST; writes no signal.
Tests: `tests/test_crypto_hunter_5185*.py` (isolation and data integrity; lifecycle; costs/performance/alerts;
investment/replay/pages/API) — the results are in the PR.

**5.185 on the box, first real scan (2026-10-21 22:40Z): INCOMPLETE — `universe: INVALID_SYMBOL: 400 -1100 "Illegal
characters found in parameter 'symbols'"` on the batched 24h-ticker call for the universe (the two-symbol witness call
in the same verify run passed; connection, both clocks, freshness, book and headroom all PASS).** Same-PR fix, before
the observation started (no real COMPLETE scan existed, so no ledger entry is owed):
- the adapter validates every entry against Binance's published pattern `[A-Z0-9-_.]{1,20}` BEFORE a request is built
  (an offender is a named INVALID_SYMBOL fault, never sent); on a 400 the fault now carries the SANITIZED request
  (count, encoded length, first and last entry) and the exchange's answer;
- the universe excludes a pattern offender with the reason, and when the exchange still refuses a batch it records the
  fault and answers through the DOCUMENTED unbatched `/api/v3/ticker/24hr` (weight 80, filtered locally) — the same
  endpoint, no validation bypassed, the fault on the ledger;
- `crypto_hunter_verify --probe-symbols` asks for the real candidate list at 2 / 20 / 50 / 100 entries and bisects a
  refusal to the smallest refused set, so the paste names the exact request, answer and offender.
Tests: the pre-request refusal, the fallback with its ledger row, the probe's bisection.
**Root cause, from the box (22:52Z probe):** `exchangeInfo` lists 3,696 symbols, 514 USDT/TRADING/spot candidates, and
two of them — `币安人生USDT` and `牛来USDT` — carry non-ASCII names that Binance's own `symbols` parameter pattern
refuses; a batch containing either is answered -1100. They are now excluded at the universe with that reason and the
rest is requested normally. **First COMPLETE real scan: `scan-20261021-225214-bb80ac` (2026-10-21 22:52:14Z): 730
universe rows, 27 admitted, 27 evaluated, 0 qualified, market RANGE — the observation starts here.**
**Universe defect fix (Shyam, 2026-10-21 23:0xZ; ledger entry in docs/CRYPTO_HUNTER_PLAN.md §16):** that snapshot admitted
stablecoin pairs (USD1USDT, RLUSDUSDT) and tokenized-stock tokens (SPCX, SOXL, SNDK, CRCL; both the plain and the trailing-B base spellings are listed).
`config/crypto_universe.yaml` excludes them with the reason (`stablecoin` / `tokenized stock`); universe rule hash
458e3d590ffc → 660bc7d02485; the rule is versioned apart from the thresholds (`ch_config_versions` kind universe-rule,
per-key rows in `ch_config_changes` with both hashes and the timestamp); a rule change builds a NEW snapshot at the next
scan and the old snapshot stays. Thresholds hash bd8f8057015d and every frozen value unchanged. The verify script adds
a `universe summary` row ("N admitted of M · excluded by: …") and the summary keys by RULE, not by the pair's number.
**Operator channel + nav (Shyam, 2026-10-22):** with `BB_CRYPTOHUNTER_TELEGRAM_*` empty, Crypto Hunter now USES the
channel the box already holds under `BB_STOCKHUNTER_TELEGRAM_*` (`BB_CRYPTOHUNTER_TELEGRAM_INHERIT=false` keeps them apart);
the health row, verify row and settings page name the SOURCE, never a value. Every message stays prefixed CRYPTO HUNTER.
The left-menu CRYPTO HUNTER group is a fold-away, numbered group (open on its own pages). No threshold, cap or risk value moved.
**Schema fix (2026-10-22 10:00–11:0xZ, production):** `ch_book_snapshots.last_update_id` was INTEGER; Binance's
`lastUpdateId` is ~1.0e11, postgres refused the INSERT (`NumericValueOutOfRange`) and every scan from 10:00Z was
INCOMPLETE (stored candles went STALE for an hour; no signal, card or alert was written from stale data — the pages said
BLOCKED). The model is now BIGINT and the verify script has a `schema ch_book_snapshots.last_update_id` row that reads the
LIVE column type (sqlite never objects, so a test alone could not catch it). **Migration (before the restart):**

    docker compose exec -T db psql -U brotherbot -d brotherbot -c "ALTER TABLE ch_book_snapshots ALTER COLUMN last_update_id TYPE BIGINT;"
**Book-age clock fix (Shyam's audit, 2026-10-22 11:40Z):** the first real card said "book age -21 s at writing". Root cause:
the depth snapshot is stamped `received_at` on the provider's wall clock at the fetch, but gate A measured its age against
the CYCLE's `now` (captured at the start, minutes earlier), so the age was negative and `<= 120` passed it. Binance REST
depth carries no exchange timestamp (only `lastUpdateId`), so receive time is the only stamp; the box clock itself was
witnessed (skew -0.13 s). Now: the scanner measures the age AT THE FETCH on the provider's own clock (`wall_now()`, the
same clock that stamps `received_at`), stores it once (`evidence.book.age_s`, `ChSignal.book_age_s`), gate A requires
`0 <= age <= max_book_age_s` and names a negative age as a clock-order fault (BLOCKED_DATA), the stored snapshot carries
the receive time, and the strip judges the newest STORED snapshot by the gate's configured limit (120 s) instead of a
600 s display number, saying it is the stored one (a setup is gated on a snapshot fetched for it). Labels: "trigger
candle (closed)" vs "newest stored 5m close"; performance "in trade" vs "not yet terminal". No threshold moved; the
cost gate (DOGEUSDT 0.51 R > 0.35 R, RR net 1.31 < 1.5) stands. Tests: negative age blocks; late-cycle fetch measured on
the provider clock passes with the judged age on the signal; strip LIVE/STALE at the configured limit; an excluded
base is never a candidate of a run while its open signal keeps its lifecycle.
**Pending-card staleness fix (Shyam's audit, 2026-10-22 17:16Z):** QNTUSDT was ACTIVE, waiting for entry, window to
17:40Z, and the cards page said "0 pending": the card judged the TRIGGER candle's age (216 min) against the 18-min data
limit, so every pending card left the page 18 min after creation while its 4 h window was open and the lifecycle kept
judging it (the same thing hid SOXLBUSDT at 09:57Z). The limit is for the pair's NEWEST stored closed 5m candle ("is the
data current now?"); the plan's own age is shown ("plan age"), never judged. Read model + card label only; no lifecycle,
fill, expiry or threshold rule moved. Test: a 41-min-old plan with fresh candles is pending, with stale candles it is
not, and the window still ends it.
**Daily setup limit removed (Shyam, 2026-10-22 17:5xZ, explicit decision):** `limits.max_new_setups_per_utc_day` 5 → 0
(0 = no limit). Reason: at one or two written plans a day the 7-day review would have no sample; every QUALIFIED row is
now written and judged on paper. The ALERT cap is a different rule and is unchanged (5 NEW-setup alerts per UTC day;
further plans get CAPPED outbox rows, judged but not messaged). Thresholds hash **bd8f8057015d → d832372a4fed**; the
change row (key, old, new, both hashes, timestamp) is written by the first scan after the deploy; every signal names
the version it ran under, so the review can cut by version. No family, gate, cost, level or lifecycle value moved.
Candidates already recorded DAY_LIMIT today stay as recorded (history is not rewritten); the next scan re-evaluates them.

## 5.184 — Stock Hunter FREEZE: the seven-day observation (2026-10-22 → 2026-10-28); the loop reads its clock per job; the report keys by gate and splits exits

**No schema change. No strategy, threshold, gate, cost, cap or lifecycle rule changes** — the control is
`tests/test_stock_hunter_5184.py::test_the_frozen_thresholds_and_rules_have_not_moved` (config hash `d019b23500e2` pinned).

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 540 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T stockhunter python -m scripts.stock_hunter_verify --report-7d

Shyam, 2026-10-21 evening: "protect the work already completed rather than continue changing the strategy".
- **docs/STOCK_HUNTER_FREEZE.md** — the observation window (START Wed 2026-10-22 00:00 NY · END Tue 2026-10-28
  23:59:59 NY · day eight Wed 2026-10-29), what is frozen, what is not, the no-delete rule, the disclosure ledger
  every change must be entered in, and the day-eight procedure (`--report-7d --as-of 2026-10-28`,
  `/stocks/performance?to=2026-10-28`).
- **docs/STOCK_HUNTER_HANDOFF.md** — the developer handoff: architecture and entry points, deployed version and
  PRs, deploy and verify commands, environment variable NAMES, providers and feed limits, news / EDGAR, the
  scanner stages and gates, the signal rules, tests, known issues and recovery, the observation.
- **The loop's clock (operational fix, disclosed in the ledger).** `scan-20261021-195820` was SKIPPED with
  "witnesses disagree: calendar says REGULAR, provider says NOT_REGULAR" at 15:58 New York: a restart during the
  session rebuilt the universe (minutes) and then scanned with the clock it had read before the rebuild. The
  two-witness refusal was correct; the stale clock was the fault. Every job now reads the clock when it starts.
- **Report defects the 5.183 deploy exposed.** (1) "Rejections by gate" was keyed by the first words of the
  sentence, and a MISSED sentence carries the price, so the line read "price 48.21 already 1.08 4 · …". Keys are
  now the gate (`gate A data` … `gate F event risk`), the kind of miss (`MISSED: past entry (ATR)` / `(R)` /
  `target passed`) or the status, grouped in SQL. (2) Wins and losses pooled stop/target exits with INVALIDATED
  and EXPIRED exits that are marked to the bar close. The report now shows **Closed by** (TP2 / SL /
  INVALIDATED_MTM / EXPIRED_MTM) and a **stop/target exits only** line with its own n and label, beside the
  pooled numbers — nothing hidden, nothing silently pooled. On 2026-10-21's 69 closed trades, 43 were MTM exits.
- `--as-of YYYY-MM-DD` on `--report-7d` and `?to=` on the performance page end the window on a fixed session
  date (the day-eight reading). The strip names the 5.182 stages (missed · gate-fail · waiting · blocked) beside
  qualified / rejected / stale, so "200 scanned · 0 qualified · 0 rejected" no longer reads as a contradiction.
  The cards header says "that run wrote no counts (SKIPPED)" instead of "None".
Tests: the freeze pins; rejection keys for every kind of row; the exit split and the stop/target-only line; the
as-of window and the page; the strip stages. Full suite: 1656 passed.

## 5.183 — Stock Hunter RELEASE C: performance records measured from the fill; the plan is frozen at writing; the seven-day report

**No schema change.** (The trade record lives inside the existing `sh_outcomes.horizons` JSON under the key `trade`;
the revision travels on the existing `sh_signal_events.levels` JSON.)

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 540 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T stockhunter python -m scripts.stock_hunter_verify --report-7d

docs/STOCK_HUNTER_QUALITY_GATE_PLAN.md §7 release C, Shyam's §6 (performance records) and §7 (logging tests).
- **The original plan never moves.** Before this, a later cycle whose recomputed entry or stop differed by more than
  `update_threshold_r` OVERWROTE the signal's entry / SL / TP1 / TP2 in place, so a result could be judged against
  levels the operator never saw. Now the recomputation is written as an UPDATE event carrying the PROPOSED levels and
  the FROZEN ones, the counter `updates` moves, and the row keeps the levels it was written with. (Nothing was ever
  messaged for an UPDATE, and still nothing is.)
- **Outcomes are measured from the simulated fill, not from the alert.** `compute_for` starts MAE / MFE and every
  horizon at `triggered_at` / `fill_price`; a signal whose entry was never reached (INVALIDATED / EXPIRED /
  UNFILLED_LEGACY) is UNFILLED with no excursion, no R and nothing more to measure; a TRIGGERED signal closed
  without a result (stop and target in one 5m bar) is AMBIGUOUS. A trade record is written beside the horizons:
  entered, fill, gross R, cost in R from the gate E ESTIMATE on the row (`cost_per_share / R`; UNKNOWN on rows
  written before the cost model — never invented), net R, time to entry, time to outcome, final
  OPEN / UNFILLED / AMBIGUOUS / WIN / LOSS / BREAKEVEN. The signal page shows it.
- **The seven-day report** (`readmodel.performance_7d`, the performance page, `stock_hunter_verify --report-7d`):
  scans, candidate rows by status and rejections by gate; qualified / alerted / entered / waiting / unfilled /
  open / resolved / ambiguous; for RESOLVED trades only: wins / losses / break-even with n, win rate with its
  denominator, mean and median R, expectancy after estimated costs with the n that carries a cost model, profit
  factor and max drawdown only at n ≥ 20 (else the reason), TP1 / TP2 / SL hits, average time to entry and to
  outcome; cells by family, direction and session each with their own n and evidence label; data quality
  (blocked rows, stale rows, stale or incomplete runs, ambiguous outcomes). Label PRELIMINARY below n=20, EARLY
  below ~100, never an edge claim. Synthetic rows are excluded everywhere; the older summary now also counts
  only entered, non-synthetic rows.
Tests (Shyam's §7): a setup is saved exactly once and a second qualification adds no row and no NEW; a recomputation
is a revision and the original levels, created_at and qualified_at are untouched; the NEW alert goes out once and
its re-enqueue is a duplicate; every lifecycle change (TRIGGERED → TP1 → COMPLETED) is persisted and read intact by a
fresh session, and a closed signal never advances again; unfilled, winner with costs, ambiguous and pre-cost-model
rows through the outcome job; the seven-day arithmetic on a fixture (2 resolved of 6 signals, PRELIMINARY,
expectancy_net (1.95 − 1.05) / 2, PF and drawdown withheld) and the page rendering it.
**Next: the seven-day observation.** Nothing in the strategy, thresholds or gates changes during it; the first
report is read after seven calendar days of real records. Upcoming-earnings dates stay EARNINGS DATA UNAVAILABLE
until a calendar source is approved; nothing has been purchased.

## 5.182 — Stock Hunter RELEASE B, part two: gates A–E before anything qualifies; the PULLBACK_RETEST strategy enters by a LIMIT at the retest

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 540 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T stockhunter python -m scripts.stock_hunter_verify

docs/STOCK_HUNTER_QUALITY_GATE_PLAN.md §3.2, as approved. On every row that would qualify, in the cycle, before
gate F (event risk, batched):
- **A data** — fresh closed bar inside the live limit, a known data label, timestamps consistent → else BLOCKED_DATA.
- **B context** — daily trend aligned (EMA20/50), the market witness (SPY's day change from the same snapshot)
  not against the direction by more than `market_tolerance_pct`; sector UNKNOWN and said so (no sector data on
  the free plan); UNKNOWN is never PASS.
- **C confirmation** — a CLOSED 5m bar beyond the structural level by ≥ `breakout_buffer_atr5m` (a wick-only
  touch is not a break) and the NEXT closed bar holding beyond it, else WAITING_CONFIRMATION; a single-candle
  family (VOLATILITY_EXPANSION) needs the following bar to continue — one large candle alone never qualifies.
- **D volume/liquidity** — time-of-day RVOL, average dollar volume, and a spread ESTIMATE by price tier
  (labelled ESTIMATE: the free plan has no quotes).
- **E levels/costs** — the level checks of 5.175 plus reward-to-risk AFTER the configured cost estimates
  (spread + slippage + commission, both legs) ≥ `min_rr_net`, and room to TP1 ≥ `min_room_r`.
Each gate records its verdict, its sentence and the values it saw on the candidate (`evidence.gates`) and
on the signal; the candidate page shows the table, the card shows the line. Only READY rows reach gate F and,
through it, a signal; the signal's decision word is then **READY FOR REVIEW**. The strip and the stage row
count blocked_data / waiting_confirmation / gate_fail beside qualified.

**PULLBACK_RETEST** (new family, UNTESTED like the others; the existing momentum families stay for
comparison and pass through the same gates): daily trend · 1-hour slope (12-bar aggregates of 5m bars) ·
15-minute structure (higher lows for BUY, lower highs for SELL) · a confirmed closed break of PDH / ORH /
20-day high (or PDL / ORL / 20-day low) with follow-through · relative volume. The plan is a **LIMIT at the
retest**: entry a hair beyond the level on the market's side, stop beyond the level in 5m ATR (bounded in
daily ATR), targets in R; the price must still be beyond the level and within `max_limit_distance_atr1d`,
or there is nothing to place. A LIMIT fills when a later closed bar trades back to it (at the open if it
gapped beyond — better), is invalidated by a close back through the level before the fill, and is never
chased. The order type travels on the record (`levels.order_type`), the card, the alert and the ledger.
Also: the session header counts the whole session (not the display limit) and the decision chain labels NEW
with "bar end" and later events with "bar start".
Tests: LIMIT levels, the pullback family (break, follow-through, wick-only, structure, slope, reach), every
gate's verdict, LIMIT and STOP fills, invalidation, the scanner gating every qualifying row.

## 5.181 — Stock Hunter: a run is RUNNING until it finishes; news relevance is its own judgement; run, cards and ledger are checked for agreement

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 540 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T stockhunter python -m scripts.stock_hunter_verify --catalyst-check SMCI,COF,SPCX,AAPL

Shyam's review of the 5.180 verification (18:17Z):
- **Priority 1 — "scanner INCOMPLETE, counts missing".** Not a fault: the run row had an empty reason, witnesses
  computed and no counts — a scan STILL IN FLIGHT when the verification read it 38 s after its start (the
  event gate adds one news call and one EDGAR call per symbol). A run read INCOMPLETE from birth, so an
  unfinished scan looked like a crash. Now a run is `RUNNING` until `_finish` names COMPLETE / SKIPPED /
  STALE / INCOMPLETE; the verification says RUNNING (age) and reports the last FINISHED run beneath it; the
  cards page judges freshness by the finished scan while a young one runs, and calls a RUNNING row older
  than ten minutes abandoned. A new `run / cards / ledger agree` row names the run id the cards page reads,
  the run's qualified count and the signals the ledger created or touched for it.
- **Priority 2 — relevance.** Three judgements kept apart on every article: VERIFIED FACT (it exists:
  headline, source, URL, the source's timestamp, ticker match), CATALYST RELEVANCE (RELEVANT — the
  headline names the company or the article is tagged to ≤ `relevance_max_symbols` tickers; ANALYST —
  a rating / price-target note, about the company, proof of no event; IRRELEVANT — a market roundup or a
  list naming many tickers), DIRECTIONAL INTERPRETATION (tone, keyword lists). Class B needs a RELEVANT
  article; roundups and analyst notes never make a catalyst and their tone never flags; stale articles
  (outside the window by the source's clock) and duplicate headlines are ignored and counted. An
  earnings-like headline is never proof of an earnings event: class C still needs the 8-K Item 2.02.
  Upcoming earnings stay EARNINGS DATA UNAVAILABLE (no approved calendar source).
- Priority 4 unchanged: three NEW alerts a day, duplicate suppression, regular-session alerts only, signal
  ids, history. No edge claimed.
Tests: relevance (named / roundup / analyst), the nine-case regression printed by the test, a RUNNING scan
on the cards page and in the verification.

## 5.180 — Stock Hunter: the catalyst ledger keys on (article, symbol); a gate fault flags rows and never ends a cycle

**SCHEMA CHANGE — the unique key of `sh_catalysts` gains `symbol`.** Backup, migrate, build, restart, verify — ONE paste:

    cd /srv/brotherbot && mkdir -p backups && docker compose exec -T db pg_dump -U brotherbot brotherbot | gzip > backups/pre-5.180-$(date +%Y%m%d-%H%M).sql.gz && ls -la backups | tail -1 && docker compose exec -T db psql -U brotherbot -d brotherbot -c "ALTER TABLE sh_catalysts DROP CONSTRAINT IF EXISTS uq_sh_catalyst;" -c "ALTER TABLE sh_catalysts ADD CONSTRAINT uq_sh_catalyst UNIQUE (kind, source, external_id, symbol);" && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 480 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T stockhunter python -m scripts.stock_hunter_verify --catalyst-check SMCI,COF,SPCX,AAPL

The box's first live gate (17:42Z) proved the sources — EDGAR answered with SMCI's, COF's and SPCX's 8-K
Item 2.02 of the previous evening and the news feed with their articles — and then died on
`uq_sh_catalyst`: one Benzinga article named SMCI, SPCX and AAPL, the ledger wrote one row per symbol,
and the key had no symbol. The service's own cycles died INCOMPLETE on the same key from 17:41Z, so the
cards page read BLOCKED — DATA NOT RELIABLE (correctly). Now: the key is (kind, source, external_id,
symbol); the store is insert-ignore at the database (as the bar store has been since 5.171); and a
fault anywhere in the collectors FLAGS every gated row ("gate fault: …", CONFLICT_REVIEW, no signal, no
alert), records a GATE_FAULT provider event, and lets the cycle COMPLETE — the gate refuses to pass
silently, and it never takes the scan down with it.

## 5.179 — Stock Hunter RELEASE B, gate F: news, official filings and earnings are checked BEFORE a row can be QUALIFIED

**New table `sh_catalysts` (created at start by `create_all`; no ALTER).** The SEC User-Agent goes into `.env` through a VISIBLE prompt (never into the repo). ONE paste:

    cd /srv/brotherbot && read -r -p "SEC contact e-mail (shown as you type): " SEC_MAIL && (grep -q '^BB_STOCKHUNTER_SEC_USER_AGENT=' .env && sed -i "s|^BB_STOCKHUNTER_SEC_USER_AGENT=.*|BB_STOCKHUNTER_SEC_USER_AGENT=Brother Bot $SEC_MAIL|" .env || echo "BB_STOCKHUNTER_SEC_USER_AGENT=Brother Bot $SEC_MAIL" >> .env) && grep -c '^BB_STOCKHUNTER_SEC_USER_AGENT=Brother Bot .*@' .env && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 480 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T stockhunter python -m scripts.stock_hunter_verify --catalyst-check SMCI,COF,SPCX,AAPL

Shyam (2026-10-21): "verify whether Release B actually checks earnings and company news BEFORE a stock
becomes a qualified pending card — evidence from the running system". Until this release nothing did,
and every row said so. Now `stockhunter/catalysts.py` runs as gate F on every row that reached the level
stage, before anything is QUALIFIED:
- **News** (Alpaca News, free, proven on the box 5.172): one batched call per cycle; articles whose
  `symbols` carry the ticker, inside `catalysts.news_window_h` (24): NEWS VERIFIED (n, source,
  `created_at`, URL, ticker match) · NO VERIFIED CATALYST · NEWS UNAVAILABLE (a provider error is never
  "no news"). A headline's tone is an INTERPRETATION (keyword lists) and can only FLAG a conflict.
- **Official filings** (SEC EDGAR, free, `stockhunter/provider/edgar.py`): ticker → CIK from the SEC
  list (cached a day), the company's recent 8-K / 10-Q / 10-K / 6-K accepted inside
  `filing_window_days` (3), with items, acceptance timestamp and the archive link — FACTS. FILING
  VERIFIED · NO RELEVANT FILING · FILINGS UNAVAILABLE (not configured, 403, timeout). The fair-access
  User-Agent (name + e-mail) is REQUIRED; empty = NOT CONFIGURED = UNAVAILABLE, never "no filing".
- **Earnings:** released = the 8-K Item 2.02 inside the window (FACT, link); **upcoming = EARNINGS DATA
  UNAVAILABLE** — there is no approved calendar source (Finnhub not approved; EDGAR has no future
  dates). Said on every row, never assumed.
- **Class and decision, configured, never silent:** C (verified earnings release) · B (verified news)
  · A (price/volume only) · D (insufficient or conflicting). `on_news_unavailable` / `on_filings_
  unavailable` / `on_conflict` = FLAG (default) | BLOCK | ALLOW. FLAG → candidate status
  CONFLICT_REVIEW, BLOCK → EVENT_RISK; neither becomes a signal or an alert. ALLOW keeps QUALIFIED with
  the class on the row and in the alert.
- **Audit trail:** every candidate's `evidence.catalysts` holds the checks, timestamps, items, class,
  conflict and the decision with its reason; `sh_catalysts` keeps every article and filing verbatim
  (unique per source id); the candidate page shows the block; the verify's `--catalyst-check` prints the
  live checks for named symbols.
Tests (`tests/test_stock_hunter_5179.py`): earnings released (8-K 2.02) → C ALLOW · verified news → B
ALLOW · nothing found → A ALLOW · news service 503 → NEWS UNAVAILABLE, D FLAG · EDGAR unconfigured / 403
→ FILINGS UNAVAILABLE + EARNINGS DATA UNAVAILABLE, D FLAG · official 8-K 8.01 → FILING VERIFIED, A ·
negative headline against a BUY → D FLAG, direction unchanged · the scanner runs the gate before
QUALIFIED with one news call, and flagged rows never signal or alert.
**Consequence on the box until the e-mail is in `.env`:** every row FLAGS (filings unavailable) and
nothing qualifies — the gate refuses to pass silently. The paste above sets it.

## 5.178 — Stock Hunter: a pending card passes EVERY check now, or it is not pending; IN PROGRESS is a separate section; stop and target in one bar is AMBIGUOUS

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 480 && docker compose exec -T app python -c "import app; print(app.__version__)"

Shyam's review of the first real cards page (12:47 ET): ten "pending" cards had their entry already
reached, four had TP1 in their chain, two legacy rows read "data UNKNOWN · window to None", ages of 67–117
min were shown as actionable, and "200 scanned · 3 qualified" sat beside "11 valid cards". All eight
findings trace to one flaw: 5.177's "valid" rule accepted TRIGGERED and had no freshness, label or window
requirement of its own. Now:
- **PENDING** holds at most `display.max_pending_cards` (4) plans that pass EVERY check at the moment of
  reading: ACTIVE · WAITING_FOR_ENTRY · no target reached · data label DELAYED or REAL-TIME (a legacy row's
  UNKNOWN never qualifies) · an expiry window that has not ended · the bar behind the plan inside the live
  limit · and the LAST SCAN healthy (COMPLETE, with its data inside delay + bar + grace + two cadences — a
  completed scan is not current quotes). Each non-pending card names its reason.
- **IN PROGRESS** lists plans whose entry was reached in the replay (simulated, never a broker fill) with
  the last bar that judged them; **GONE** stays in the ledger (`?all=1` shows it).
- The header separates the page's written time, the last scan's start and its data timestamp, and says
  that the strip's "qualified" counts ONE run while this page counts the SESSION.
- **AMBIGUOUS, never a guess:** a 5m bar that touched both the stop and a target closes the signal with
  no result ("stop-first" was a guess); outcomes record UNFILLED / AMBIGUOUS kinds.
- Telegram policy unchanged (three NEW per day across the scanner; lifecycle updates only for those).
Tests: fresh valid pending · entry reached · target reached · expired · stale · unknown data · missing
expiry · refresh failure (INCOMPLETE run, and a COMPLETE run with old data) · best-4 cap · ambiguous bar.
**Release B (gates, news and earnings checks) is NOT in this release**: today no earnings or news is
checked before a card qualifies, and every row says so.

## 5.177 — Stock Hunter: the SESSION page of pending-order cards (/stocks/cards); the catalyst words the plan requires

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 480 && docker compose exec -T app python -c "import app; print(app.__version__)"

Shyam (2026-10-21, 16:13Z, with 5.176 on the box and Release A visibly working: AVEX's gap setup "0.71 R
past entry — do not chase"): "one page like the New York quick-look card, so I do not need a hundred
Telegram messages". `/stocks/cards` (nav: Stock Cards; linked from the screener — not "orders": the route guard forbids executor words in a path, rightly): every
signal of the current session date, alerted ones first, each as its card — order type, entry, SL,
TP1/TP2, risk and RR, distance in ATR at writing, written time and the bar behind it, data label and
age NOW, window, the decision word, and the decision chain (NEW → TRIGGERED → …). Synthetic rows never
make a card; an empty session reads NO CARD ("zero is a valid day"). **A card stays only while it is valid** (Shyam, 16:20Z): ACTIVE, entry waiting or reached, bar not stale — otherwise it disappears from the page (kept in signals; `?all=1` shows it). Footer: not an automatic order ·
levels frozen at writing · a state word is a replay of closed candles, not a fill record. Also: the
candidate rows' catalyst column now reads `NEWS NOT VERIFIED · EARNINGS DATA UNAVAILABLE` instead of
"NOT AVAILABLE (provider tier)".

## 5.176 — Stock Hunter: the pending-order CARD (one page, information only); the SEC User-Agent address recorded in .env only

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 480 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T stockhunter python -m scripts.stock_hunter_verify

Shyam (2026-10-21, after 5.175 deployed): "make one page trade card / pending order card so we can use
that card for pending". `/stocks/signal/<id>/card` — SIGNAL (symbol, broker-symbol HINT from
`display.broker_suffix_by_exchange`, setup, reference price and its bar, data label and age NOW against
the live limit, 1d trend and 20d levels, the family's conditions, news status) · PENDING-ORDER PLAN
(order type BUY/SELL STOP, entry, stop, TP1/TP2, risk per share = 1 R, reward in price and R, RR before
costs with "after costs UNKNOWN until release B", distance to entry in price / % / daily ATR beside the
guard, expiry, the cancel-if list) · DECISION (the signal's decision word, or BLOCKED — DATA NOT RELIABLE
when the bar behind the plan is older than the live limit at the moment of reading). Linked from the
signals table and the signal page; printable. Every number is the signal's own immutable record;
nothing on the card places, routes or instructs an order.

Also from that message: the SEC EDGAR User-Agent contact address is given and goes into `.env` as
`BB_STOCKHUNTER_SEC_USER_AGENT` when the EDGAR collector ships (release B) — never into the repo. The
MT5 demo credentials offered for "automatic trades" are DECLINED: Stock Hunter is non-executable by
its constitution, secrets never travel through chat, and a trading executor for stock CFDs would be a
separate, P0, evidence-gated project after the seven-day report (docs/OPEN_ITEMS.md).

## 5.175 — Stock Hunter RELEASE A: a setup is a plan until a bar reaches its entry; DY is MISSED by arithmetic; three new alerts a day across the scanner; every row says DELAYED

**SCHEMA CHANGE — eight nullable columns on `sh_signals` (additive; old code never reads them; rollback = restore the backup or ignore them).** Deploy in this order — backup, migrate, build, restart, verify — ONE paste:

    cd /srv/brotherbot && mkdir -p backups && docker compose exec -T db pg_dump -U brotherbot brotherbot | gzip > backups/pre-5.175-$(date +%Y%m%d-%H%M).sql.gz && ls -la backups | tail -1 && docker compose exec -T db psql -U brotherbot -d brotherbot -c "ALTER TABLE sh_signals ADD COLUMN IF NOT EXISTS entry_state VARCHAR(24);" -c "ALTER TABLE sh_signals ADD COLUMN IF NOT EXISTS entry_state_at TIMESTAMPTZ;" -c "ALTER TABLE sh_signals ADD COLUMN IF NOT EXISTS entry_state_reason VARCHAR(240);" -c "ALTER TABLE sh_signals ADD COLUMN IF NOT EXISTS triggered_at TIMESTAMPTZ;" -c "ALTER TABLE sh_signals ADD COLUMN IF NOT EXISTS fill_price DOUBLE PRECISION;" -c "ALTER TABLE sh_signals ADD COLUMN IF NOT EXISTS expires_at TIMESTAMPTZ;" -c "ALTER TABLE sh_signals ADD COLUMN IF NOT EXISTS data_label VARCHAR(24);" -c "ALTER TABLE sh_signals ADD COLUMN IF NOT EXISTS data_age_min DOUBLE PRECISION;" -c "CREATE INDEX IF NOT EXISTS ix_sh_signals_entry_state ON sh_signals (entry_state);" && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 480 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T stockhunter python -m scripts.stock_hunter_verify --scan

Shyam's Release A approval (2026-10-21), docs/STOCK_HUNTER_QUALITY_GATE_PLAN.md §7:
- **DY 09:50 is MISSED.** `levels.compute` now also measures the chase in R (`max_past_entry_r`, default
  0.0: a pending STOP must sit on the far side of the market) and refuses a price already at or beyond
  TP1 ("target passed before entry"). The ATR guard that kept AVEX out stays first. The entry is never
  moved to fit.
- **A setup is a plan until a later closed bar reaches its entry.** `sh_signals.entry_state`:
  WAITING_FOR_ENTRY → TRIGGERED (simulated fill at the entry, or the open on a gap) → stop/targets judged
  from the bars AFTER the trigger bar; a close back through the trigger or the end of the entry window
  (`lifecycle.entry_window_min`, 60) or of the session before the entry → INVALIDATED / EXPIRED with
  **no R (UNFILLED)**; entry and stop inside one bar → AMBIGUOUS, no result claimed. Every transition is
  an event with its bar timestamp and sentence.
- **History corrected transparently, never overwritten.** Signals closed before 5.175 keep their rows
  byte-for-byte; a one-off job adds `entry_state` from the stored bars (TRIGGERED if a bar reached the
  entry, else UNFILLED_LEGACY) with a RECLASSIFIED event, and the pages show the R only when the entry
  was reached ("UNFILLED — entry never reached; no R" otherwise). ACTIVE legacy signals are classified
  on their next cycle (WAITING or TRIGGERED), also as an event.
- **Three NEW alerts per New York day across the whole scanner** (`new_per_day_scanner`, operator
  included; subscriber cap = min(theirs, 15, 3)); rows past it are CAPPED and visible; zero is a fine
  day. Lifecycle messages (TRIGGERED, TP1, INVALIDATED, EXPIRED, COMPLETED) of an already-alerted setup
  are never capped and never repeated; a level move is recorded as an event and never messaged.
  Decision 5's "15 per subscriber" is superseded by this order.
- **Every row and alert says what the data is.** `data_label` (DELAYED / REAL-TIME (IEX only) /
  SYNTHETIC / UNKNOWN, from the provider's verified property), the trigger bar's end, the creation
  time and the data age; the signals page gains an "Entry · data" column with the decision word
  (WAIT FOR ENTRY, ENTRY REACHED (simulated), INVALIDATED — UNFILLED, EXPIRED — UNFILLED, CLOSED — ENTRY
  NEVER VERIFIED); the alert text opens with STATUS, order type (BUY/SELL STOP), window, invalidation
  condition, and "INFORMATION ONLY".
- Candidate rows carry `evidence.freshness` (bar end, created_at, age, label, provider, feed delay).
- Not in A (release B): READY FOR REVIEW / WAIT FOR CONFIRMATION, the six gates, the news collector,
  CONFLICT_REVIEW. Not in A (release C): fill simulation with costs, MFE/MAE per entry, the 7-day report.

## 5.174 — Stock Hunter: the coarse filter says WHY every symbol fell; the history row reads gap patterns; a snapshot probe shows what today's bar is

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 480 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T stockhunter python -m scripts.stock_hunter_verify --scan

The 5.173 verification on the box (12:36Z, PRE_MARKET) PROVED tasks 1–4: 1,761 admitted, every one with
20 of 20 bars; fund filter false exclusions 0 with the matched word per row; 1,512 preferreds, warrants,
units, notes, rights and royalty trusts refused by type; feed DELAYED with the host's own sentence. The
scanner ran COMPLETE with universe 1,761 and snapshot 1,763 — and `coarse_pass 0`, with nothing saying
whether no symbol moved or no symbol had a price. Task 5 is therefore still unproven, and two rows are
corrected:
- **The coarse filter now counts why each symbol fell** (`counts.coarse`: no_snapshot / no_price /
  no_prev_close / no_volume / below_both, plus the largest |Δ%| and RVOL it saw beside the thresholds).
  The `scanner stages` row reads it: "no symbol had a PRICE for today (N without a daily bar in this
  tier)" is FAIL; "N priced, largest move X%" is UNKNOWN — quiet is not broken. A new `snapshot probe
  (5 admitted)` row prints price / price_ts / day volume / prev close for five admitted symbols in the
  current tier, so a provider that has no daily bar before the open is seen, not guessed.
- **`history diagnosis` classifies each short symbol's gap PATTERN** (edge / prefix / none / scattered)
  instead of counting one date: 32 new listings whose history begins after the window start all miss
  the first days, which the 5.173 "one date ≥ 90 %" rule misread as an off-by-one. Edge ≥ 50 % is
  FAIL; holes inside the window are UNKNOWN and named; a pure prefix is PASS ("unmeasured, correctly
  refused").
- Note on `fund filter audit`: names are stored truncated to 160 characters, so a type decided by a
  word past the cut ("… Preferred") reads as `PFD?→CS` in the "what the classifier changes" count (4
  rows on the box). The stored type is the right one.

## 5.173 — Stock Hunter: the first real after-hours scan died on a 24-character column; the window fill check counted the last day only; two verification rows judged wrongly

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 480 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T stockhunter python -m scripts.stock_hunter_verify --rebuild-universe --scan

The 5.172 verification on the box (00:02Z) answered tasks 1–4 and the catalyst probe (news AVAILABLE,
sources benzinga + fiscal.ai, 11 fields with `created_at`; corporate actions AVAILABLE; earnings NO
endpoint). It also showed three things this release corrects:
- **The service's own scan at 23:54Z was INCOMPLETE** — the first REAL scan ever to reach survivors
  (1,771 admitted). Root cause by arithmetic: `ShCandidate.rvol_basis` is `String(24)` and the
  extended-hours label was 38 characters; Postgres refuses it at the flush, sqlite (the test database)
  never did, and every earlier real after-hours scan had zero survivors. The label is now
  `ext-hours/20d-avg-daily`; `fit_strings` clips every String(n) label of a candidate row before the
  flush and records the clip in the evidence; a test runs an after-hours synthetic scan and checks
  every string against its column. The verification's `scanner operation` row now prints the run's
  fault sentence, so the next INCOMPLETE names itself.
- **1,729 of 1,771 admitted symbols hold 19 bars; 2026-09-22 is missing for 57 of 60 probed** — the
  window's first day. 5.170 fixed the request start but its fill check asked only "is the LAST day's
  bar stored?", so every symbol the 5.169 request had stored with 19 bars was never fetched again. The
  check now counts bars across the whole window (one grouped query) and fetches any symbol short of
  it. With 20-of-20 restored in 5.171, the 5.170 list would have admitted 42 symbols tomorrow; after
  this fix the rebuild fetches the missing day for ~6,800 symbols (35 batched calls) and admits on
  full history. `--rebuild-universe` rebuilds today's list now (force), replacing it only when ready.
- **Two rows judged wrongly:** `history diagnosis` called 57/60 "scattered" because three new listings
  broke a 60/60 rule — now ≥ 90 % on one date is SYSTEMATIC and says whether it is the window edge;
  `fund filter audit` flagged 166 closed-end funds ("… Fund, Inc.") as false exclusions — now the
  CURRENT classifier re-judges every stored name and only a stored "fund" it calls CS counts.
- A 403 from the data host now carries the host's own sentence ("subscription does not permit
  querying recent SIP data") instead of a generic "credentials wrong" line (the feed audit row read
  as a key fault while proving the plan's delay).

## 5.172 — Stock Hunter: the earnings/news DATA AUDIT (document + read-only probe); nothing classified yet

**No schema change.** Deploys together with 5.171:

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 480 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T stockhunter python -m scripts.stock_hunter_verify --scan --catalyst-probe

Shyam re-approved the six Phase 1 decisions and ordered earnings, news and performance analysis —
"first audit the current data provider's actual news, earnings-calendar and fundamental-data
capabilities, costs, coverage and timestamps; do not buy a new API or subscription; keep it separate
from the universe repair". **docs/STOCK_HUNTER_CATALYSTS_AUDIT.md** is that audit: the four classes
A/B/C/D adopted verbatim; what Alpaca Basic offers (news via Benzinga — web-sourced, to be measured;
corporate actions — dividends/splits/mergers, NOT earnings; earnings/estimates/guidance/fundamentals —
NO endpoint, so class C is impossible today and the row must read EARNINGS DATA UNAVAILABLE); the free
sources that could supply the rest (SEC EDGAR — official facts, no estimates, needs a User-Agent e-mail;
Finnhub free — estimates, personal-use licence; Alpha Vantage free — calendar only, 25 calls/day) with
cost, coverage, timestamps and a verdict each; the three evidence kinds (FACT / ESTIMATE /
INTERPRETATION) every row must separate; the design this implies, NOT built; and the four decisions
Shyam owes before anything is wired. This session's container cannot reach the vendors' documentation
hosts, so every unmeasured provider claim in the document is marked web-sourced.

Code: `AlpacaProvider.catalyst_probe` (two read-only GETs: `/v1beta1/news`, `/v1/corporate-actions`)
and `scripts.stock_hunter_verify --catalyst-probe`, which prints `news source`, `corporate actions
source` and `earnings source` rows — the last always NOT RUNNABLE with the sentence "EARNINGS DATA
UNAVAILABLE — Alpaca Market Data has no … endpoint". No catalyst reaches a candidate, a signal or an
alert; no direction is ever inferred from news.

## 5.171 — Stock Hunter: the universe audit — a duplicate bar is never a fault; the fund filter shows its evidence; the window has no tolerance; the feed is classified by what the plan refuses

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 480 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T stockhunter python -m scripts.stock_hunter_verify --scan

Shyam's five-task audit of 2026-10-20 night, answered in code and in the verification's new rows:
1. **History diagnosis.** The "only 19 daily bars" of 5.169 was an OFF-BY-ONE in the REQUEST, not a
   provider limit: Alpaca stamps a daily bar at 04:00 New York and the request started at the first
   day's 09:30, so the first bar fell outside every window — uniformly 19, for 7,099 symbols. 5.170
   fixed the start and ALSO set `min_bars_in_window: 18` as a guess; the 5.170 run then showed no
   history refusals among the top exclusions, so the guess bought nothing. **The tolerance is withdrawn:
   20 of 20.** The verification's `history diagnosis` row now measures it: for every listed common stock
   below the requirement it names WHICH window dates are missing — one date for every probed symbol is
   an off-by-one and FAILS; scattered dates are provider holes and stay UNKNOWN; none is PASS.
2. **Fund filter audited.** One regex treated an ISSUER word as proof of a fund, so Invesco Ltd,
   WisdomTree Inc and Ark Restaurants Corp (common stocks) were refused. Now a word only a fund's name
   carries (ETF, ETN, Fund, Trust Series, crypto/metal Trust…) decides alone; an issuer word decides only
   when nothing in the name says it is a company. Warrants, units, rights, preferreds, notes and royalty
   trusts — types the rule lists as OUT, which the old filter passed as `CS` — are recognised from the
   name (and the symbol suffix) and refused as their type. Every exclusion row now carries the matched
   word: `name suggests a fund (name says 'ETF'; …)`. The `fund filter audit` row counts exclusions by
   matched word, lists the other non-CS types found, and FAILS if any refused name also carries a
   company suffix or "Common Stock".
3. **Admission report.** The `universe admission report`, `admitted sample (20)` (type, exchange, newest
   stored daily bar, history count, close, dollar volume) and `excluded evidence` rows (three symbols per
   top reason, with the numbers that refused them). Reasons now carry the threshold and real money:
   `avg dollar volume $18.3K below rule ($20.0M)` instead of `0.0M`. Price, liquidity, exchange and
   type requirements are unchanged.
4. **Feed audit.** Every Alpaca bars/snapshot request goes through ONE method (`aggregates_many`;
   `snapshot_all` and `aggregates` route through it) sending `feed=<setting>` ∈ {sip, iex} with `end`
   clipped to now − 16 min. The new `entitlement_probe` sends one deliberately UNCLIPPED request; the
   plan's refusal (HTTP status and sentence) is the evidence, and the `feed audit` row classifies:
   DELAYED ≥15 min / REAL-TIME (only if an unclipped request returns a bar younger than 15 min) /
   UNPROVEN. The strip no longer says "consolidated tape" without DELAYED beside it: it reads
   `alpaca feed=sip · DELAYED ≥ 15 min · consolidated SIP tape, DELAYED — … not real time`, from the
   run row's own `feed` and `feed_note`.
5. **The scanner evaluates.** The 5.170 scan died INCOMPLETE on `uq_sh_bar` (BRZE 5m): the service's
   universe backfill and the verification scan wrote the same bar from two processes, and the
   Python-side existence check cannot see a row inserted after it. `upsert_bars` now inserts with the
   database's ON CONFLICT DO NOTHING (postgres and sqlite): a duplicate is the no-op the module always
   promised. The `scanner stages` rows print the funnel (universe → snapshot → coarse_pass → survivors →
   evaluated → qualified/missed/candidates/rejected-by/stale) and name the stage that emptied it; the
   `rejection reasons (now)` row lists them. The "0 scanned" run on the Stock Signals page at 23:04Z
   predates the 5.170 list — it ran the 5.169 container on a zero-admitted universe.

Not changed, for Shyam to decide (docs/OPEN_ITEMS.md): American Depositary Shares and partnership
"Common Units" are classified CS today and admitted when liquid; decision 2 says "US-listed common
stocks" and the audit can read that either way.

## 5.170 — Stock Hunter: a daily request starts at midnight New York; the window tolerates a missing day

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 420 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T stockhunter python -m scripts.stock_hunter_verify --scan

The 5.169 verification on the box (23:04Z): every row PASS except the universe — 7,148 symbols fetched
in batches with zero provider errors, 7,099 refused for "only 19 daily bars". Alpaca stamps a daily bar
at 04:00 New York; a request starting at the first day's 09:30 open misses that day's bar every time.
The adapter now starts a daily request at midnight New York of its first day (test asserts it), and the
universe rule gains `min_bars_in_window: 18` beside the 20-day window, because a provider's holiday
calendar may differ from ours by a day and that is not "no history". The 6,042 fund-name exclusions
stand; the universe page shows each name beside its reason.

## 5.169 — Stock Hunter: a universe with zero admitted symbols is a failed build; the verification names what failed

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 420 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T stockhunter python -m scripts.stock_hunter_verify --scan --pytest

The 5.168 verification on the box (22:41Z) PROVED the data path: clock 200, `feed=sip` accepted, SPY and
QQQ closed bars 11.4 min old inside the 23-min limit, a controlled after-hours scan COMPLETE with the
witnesses agreeing. Two rows failed and both are answered here:
- **Universe (13,505 rows, 0 admitted):** the list had been built at 22:36Z under the broken feed
  (every symbol "0 daily bars"); the 5.166 rule kept a list built by the same provider as "already
  built today". A list with ZERO admitted symbols is now a failed build and is rebuilt. The 6,042
  fund-name exclusions stand (Alpaca has no ETF field; the row shows the name).
- **Lifecycle (1 of 9 failed in the container):** reproduced here with the same selection — the
  crash-between-send-and-commit test assumed the outbox was empty, which held only in full-file
  order; it now asserts the stuck row is UNKNOWN and never sent, whatever else is pending. The
  verification also prints the failing test's name and assertion, the last eight provider-ledger
  events and the universe job's counts, so a failure is named rather than guessed.

## 5.168 — Stock Hunter on Alpaca Basic: `sip` clipped to now − 16 min; snapshots built from bars

**No schema change.** `.env`: `BB_STOCKHUNTER_ALPACA_FEED=sip` (the deploy block below rewrites it).

    cd /srv/brotherbot && git pull --ff-only && sed -i 's/^BB_STOCKHUNTER_ALPACA_FEED=.*/BB_STOCKHUNTER_ALPACA_FEED=sip/' .env && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 300 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T stockhunter python -m scripts.stock_hunter_verify --scan --pytest

The 5.167 verification on the box (21:06Z): clock HTTP 200, Telegram TEST accepted, but every DATA call
`400 invalid feed: delayed_sip`. There is no such feed value; the Basic plan enforces its 15-minute
delay by refusing SIP requests that reach into the last 15 minutes. The adapter now asks for `sip`
with `end` clipped to now − 16 min, builds the snapshot from bars (today's partial daily bar and
yesterday's daily bar; closed 5-minute bars for the witnesses' real timestamps) because the
latest-trade endpoint is withheld on this plan, and the scanner measures every survivor's freshness
from its own closed 5-minute bars. The mock test asserts every request ends ≥ 16 minutes in the past.
The universe job that was RUNNING at 21:06Z failed every batch on the bad feed; the day's list rebuilds
on the next start.

## 5.167 — Stock Hunter: the real-data verification; the universe is replaced only once the new one is ready

**No schema change.** The image now carries `tests/` (the verification runs the lifecycle tests inside the container, in a sqlite test database).

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 25 && docker compose exec -T app python -c "import app; print(app.__version__)"

Shyam's validation checklist (2026-10-20 evening), answered with a script that runs ON THE BOX against the
configured provider and prints PASS / FAIL / NOT RUNNABLE with the evidence (request time, provider
timestamp, symbol, timeframe, HTTP status, freshness arithmetic):

    cd /srv/brotherbot && docker compose exec -T stockhunter python -m scripts.stock_hunter_verify --scan --telegram-test --pytest

- **Why five of six were stale in scan-20261020-200027:** that run was the SYNTHETIC market at
  16:00 New York, tier AFTER_MARKET. The synthetic generator produces regular-session bars only, so in
  the after-hours tier every symbol had "no closed bars today in this tier" (freshness UNKNOWN →
  STALE_DATA); the sixth, BROKE, is the engineered broken bar. The 15-minute delay played no part.
- **The universe read "0 rows" after the move to alpaca:** 5.166 deleted the synthetic list before
  fetching the real one, and the Alpaca build takes minutes. The old list is now replaced only when the
  new one is ready.
- The verification sends ONE labelled TEST message to the operator channel on request and records the
  API's `message_id` and date as "API accepted", never as "read by a human"; checks that no SENT alert
  comes from a synthetic signal or from outside REGULAR; counts duplicate outbox keys (the unique
  constraint forbids them); runs the lifecycle, cap, crash and dedup tests on SH-TEST-* ids in the
  sqlite test database; and reports the harness as NOT RUNNABLE with the blocker named. No edge is
  claimed.

## 5.166 — Stock Hunter: the universe follows the provider; the strip names the provider the last run used

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 25 && docker compose exec -T app python -c "import app; print(app.__version__)"

**The day's universe is rebuilt when the provider changes.** It was built once per trading day and
keyed by the date only, so when the service moved from synthetic to alpaca the builder said "already
built today" and the real cycles scanned the seven fake symbols (Shyam's `psql` count at 20:15Z:
7 admitted, 5 excluded). The row's `rule` now carries `@<provider>`; a list built by another provider
is replaced. Test added.

The strip read the provider from the app container's own settings, which lag a `.env` edit until the
app restarts: the box said "Data synthetic" for twenty minutes after the service had moved to alpaca.
The health read model now takes the provider name and delay from the latest scan run's row — what
actually ran — and keeps the configured setting beside it. `configured` is true per provider (alpaca
needs key and secret).

## 5.165 — Stock Hunter on FREE data: the Alpaca Basic adapter; TEST DATA labels

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 25 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose logs --tail 10 stockhunter

Shyam's decision 2026-10-20 evening: no paid data subscription. Investigated the free tiers
(docs/STOCK_HUNTER_FREE_DATA.md) and built the one that works:
- **`stockhunter/provider/alpaca.py`** — Alpaca Market Data, Basic plan ($0, a free paper account):
  consolidated SIP delayed 15 minutes through `feed=delayed_sip` (the same tape-wide volume a paid
  Starter tier sells), or `iex` real time (IEX-only volume, said on the strip). Credentials in headers,
  never on a URL; 200 calls/min honoured (the adapter sleeps before 190); multi-symbol snapshots (100 per
  call) and bars (200 symbols per call, paged by 10,000); a clock witness that knows open/closed only
  and confirms "not regular"; funds recognised by NAME (Alpaca has no ETF field) and the universe row
  says so; daily bars re-keyed to the session open.
- The provider contract gains `prefers_many` + `aggregates_many`; the universe history, the nightly
  5m backfill and the scan prefetch batch calls for such providers. The universe rule admits NYSE
  American (XASE) beside NYSE, Nasdaq and Arca.
- **TEST DATA** chip on every synthetic row and signal, and the strip badge now reads
  "TEST DATA — SYNTHETIC MARKET"; synthetic prices stay display-only (5.163).
- Tests: 2 added (24 in `tests/test_stock_hunter_5162.py`).

**Shyam, free, in order:** (1) create an Alpaca account at alpaca.markets (paper; no deposit), generate
an API key in the paper dashboard — a KEY and a SECRET; (2) on the box:

    cd /srv/brotherbot && read -r -p "Alpaca API key ID: " K && read -r -s -p "Alpaca secret: " S && echo && [ "${#K}" -ge 10 ] && [ "${#S}" -ge 10 ] && sed -i '/^BB_STOCKHUNTER_ALPACA_/d;/^BB_STOCKHUNTER_PROVIDER=/d' .env && printf 'BB_STOCKHUNTER_PROVIDER=alpaca\nBB_STOCKHUNTER_ALPACA_KEY=%s\nBB_STOCKHUNTER_ALPACA_SECRET=%s\nBB_STOCKHUNTER_ALPACA_FEED=delayed_sip\n' "$K" "$S" >> .env && docker compose up -d stockhunter && sleep 60 && docker compose logs --tail 20 stockhunter

## 5.164 — Stock Hunter: a witness price from a closed bar may lag the delay by one slot

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 25 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose logs --tail 10 stockhunter

Shyam's first screen on the box: "Last run STALE — witness SPY is 19.8 min old (limit 18.0)", and the
table empty. The witness limit was `delay + grace`; a price that comes from the last CLOSED 5-minute
bar is up to five minutes older than the delay before it is late, which the bar rule already allowed.
The witness limit is now `delay + 5 + grace`, the same arithmetic as the bars.

## 5.163 — Stock Hunter: the key never in a URL; synthetic prices never alerted; a refused key is one line

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 25 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose logs --tail 10 stockhunter

Found on the first deploy (2026-10-20 19:13Z, Shyam's paste):
- **The API key was on the query string and httpx logged the URL** — `apiKey=…` in the container log.
  Only the placeholder text printed this time; a real key would have too (Iron Rule 4). The key now
  travels in the `Authorization: Bearer` header; the httpx logger is silenced; a test sends a request
  through a mock transport and asserts the key is absent from every URL.
- **The synthetic market alerted the real operator channel.** Synthetic prices are fabricated and
  the brief says fabricated prices are never sent. A signal from the synthetic provider is now
  `alert_eligible = false` ("synthetic market — fabricated prices are never alerted") unless
  `BB_STOCKHUNTER_ALERT_ON_SYNTHETIC=true` (tests only). Rows still show, labelled `source: synthetic`.
- **401/403 is AUTH, said once**: "provider rejected the API key (401) — BB_STOCKHUNTER_MASSIVE_API_KEY
  is wrong or not set", in the log and on the admin page, instead of a traceback per cycle.
- Tests: 2 added to `tests/test_stock_hunter_5162.py` (22).

## 5.162 — STOCK HUNTER v1: a separate, non-executable research scanner for US stocks

**Schema change — twelve new TABLES, all prefixed `sh_` (create_all creates them; no column is added
to an existing table, so readyz must still print `"schema":"MATCH"`):** `sh_bars`, `sh_volume_profiles`,
`sh_universe`, `sh_scan_runs`, `sh_candidates`, `sh_signals`, `sh_signal_events`, `sh_alerts`,
`sh_outcomes`, `sh_provider_events`, `sh_heartbeats`, `sh_subscriptions`, `sh_config_versions`.
**New compose service `stockhunter`** (same image, same database, same .env; it runs
`python -m stockhunter.run` and starts its loop only when `BB_STOCKHUNTER_ENABLED=true`).

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 25 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())" && docker compose logs --tail 20 stockhunter

Shyam's six decisions of 2026-10-20 (docs/STOCK_HUNTER_PLAN.md §14) built as plan §15:
- **A separate service.** Package `stockhunter/`, its own container, writes only `sh_*` tables. The
  app reads them for the pages and the API. No change to `webhooks.py`, the Pine contract, `agents/`,
  any trading service, v7, brain-v2 or an executor; `tests/test_stock_hunter_5162.py` walks the
  package to assert no executor import, no network client outside the vendor adapter, and no order
  column, and asserts every `/api/v1/stocks/*` route is GET-only.
- **Provider.** Massive (formerly Polygon.io) Stocks Starter through `stockhunter/provider/massive.py`;
  the delay is the provider's property (`BB_STOCKHUNTER_PROVIDER_DELAY_MIN`, 15) and is printed on
  every row, API object and alert. Until a key is set the container runs the deterministic SYNTHETIC
  market and every row says `source: synthetic`. A recorded-JSON `fixture` provider replays a real day.
- **Clock, two witnesses.** Built-in NYSE rules (DST per zoneinfo, holidays, early closes) must agree
  with the provider's market-status endpoint, or the cycle is SKIPPED and the disagreement recorded.
  SPY and QQQ must be fresh within delay + grace or the cycle is STALE and nothing qualifies.
- **Universe.** US common stocks (type CS) on NYSE/Nasdaq/Arca, ≥ $5, ≥ $20M/day, ≥ 20 daily bars;
  ETFs out; the day's list stored with the number that admitted or excluded each symbol.
- **Four families, hard-capped,** every condition with the value it saw; levels in daily-ATR units
  (entry = trigger + 0.05 ATR; chase guard 0.5 ATR → MISSED; stop bounded 0.25–1.0 ATR, capped with a
  note; TP1 = 1R, TP2 = 2R). One setup per symbol and direction. Every threshold `validated: false`
  and shown UNTESTED; the loader refuses a hand-flipped flag.
- **Signals and alerts.** Deterministic `SH-…` ids; a life of events (NEW, TP1, UPDATE, INVALIDATED,
  EXPIRED, COMPLETED) judged from closed bars, stop checked first; an outbox unique on
  `(signal_id, event_seq, recipient)`; Telegram only, through the user's own verified bot plus the
  operator channel (`BB_STOCKHUNTER_TELEGRAM_BOT_TOKEN` / `_CHAT_ID`), regular session only, cap 15
  NEW setups per subscriber per New York day (reset midnight New York; follow-ups ride free; operator
  exempt; over the cap = `CAPPED`, visible, never sent); a crash between send and commit = `UNKNOWN`,
  never resent; one send plus three retries then `FAILED`.
- **Outcomes** (MAE/MFE/first touch/horizons from closed bars) and a **performance page** that says
  UNVALIDATED RESEARCH with the Evidence Law label on every cell.
- **Pages** under /stocks (screener with sortable columns, URL-param filters, mobile cards; candidate
  detail with evidence table and chart; signals; signal detail with timeline, alerts, outcome; alerts
  ledger with cap usage; settings = the single opt-in, audited, cap lowerable never raisable; performance;
  universe; runs) and `/admin/stocks`. **API** `/api/v1/stocks/*` documented in docs/STOCK_HUNTER_API.md.
- Tests: `tests/test_stock_hunter_5162.py` (20).

**Shyam, after the deploy, in `/srv/brotherbot/.env`:** `BB_STOCKHUNTER_ENABLED=true`,
`BB_STOCKHUNTER_PROVIDER=massive`, `BB_STOCKHUNTER_MASSIVE_API_KEY=…`,
`BB_STOCKHUNTER_TELEGRAM_BOT_TOKEN=…`, `BB_STOCKHUNTER_TELEGRAM_CHAT_ID=…`, then
`docker compose up -d stockhunter`. Not built, by design: the backtest harness and the paper soak
(plan §9) — nothing here is called profitable.

## 5.161 — the kill-switch card: shows and counts, never clears

**Schema change — new TABLE `executor_states` (create_all creates it; no column is added to an
existing table, so readyz must still print `"schema":"MATCH"`).**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"

Windows box, the reporter that runs beside the v18 executor (NSSM BrotherBotReporterV18): deploy
`agents/mt5_reporter/mt5_reporter.py` 1.10.0 and set `BB_EXECUTOR_HEALTH_URL=http://127.0.0.1:8080/health`
in its environment, then restart the service. Unset = not reported; the card says UNKNOWN, never LIVE.

Shyam asked for two reset buttons after "kill switch is ACTIVE" repeated on Telegram for two days.
Iron Rule 1 (nothing here instructs an executor) and Iron Rule 3 (risk is never widened silently)
refuse the buttons; the executor's own author made reset a by-hand act on purpose. What the platform
can do is make the state visible and countable:
- **The trip ledger.** The v18 executor's `/health` already publishes `kill_switch`, `kill_reason`
  and the day counters. The Windows reporter reads it (a GET; nothing is sent TO the executor) and
  forwards it on the VPS heartbeat as `executor_health` (optional, append-only). The platform keeps
  ONE ROW PER CHANGE of the guard state in `executor_states` — kill_switch, kind, reason, global
  stop, commit — and bumps the standing row's `last_seen_at` while nothing changes.
- **The card** (`services/kill_switch.py`, kill-switch-card-v1) on /dashboard per account: KILLED /
  STOPPED / LIVE / UNKNOWN, the trip's kind (daily loss cap · reconciliation drift · admin halt ·
  account mismatch), reason, when it tripped and how long it has stood, whether THIS executor
  build re-arms a daily-loss trip itself or needs a hand, the trips of the last 30 days by kind,
  and for a daily-loss trip the account's closed tickets of that UTC day — the "why". A health
  older than 10 min is UNKNOWN with its age, never a live KILLED or LIVE (Freshness Law). v7's
  account reads v7's own heartbeat (hard_stopped / paused); its reset is v7's.
- **Bot side, draft PR on brother-brain-v2 (the executor):** a DAILY-LOSS trip re-arms itself at the
  next UTC day — the cap was already daily (counters reset at the day roll) but the trip latched
  forever, which is a sleep, not a cap. Drift, admin halt and account mismatch still wait for a
  person. `/health` names `kill_kind`, `kill_tripped_at`, `kill_rearmed_at`, `kill_rearms_at`; the
  re-arm is said on Telegram and in the event log. Shyam's decision 2026-10-20; deploys through the
  bot side's ceremony.
- Tests: `tests/test_kill_switch_5161.py` (3).

## 5.160 — the box's facts as the bot side gave them: nginx, not caddy; the v18 account has its own reporter

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"

Bot side, 2026-10-18 (after the host stop at 14:39Z and the panel start at 15:01Z):
- **There is no caddy on the box.** nginx holds 80/443 and serves app, brain and status. The
  admin system page's component row said caddy; it now says `nginx (host)` with the same
  honest status (NOT MONITORED — reachable-over-HTTPS is not a health check).
- **52901228 has its own reporter** since 2026-10-14 01:32Z (NSSM `BrotherBotReporterV18`,
  log `service_err_v18.log`); both reporters re-attached 16:44Z after the reboot. The soak
  report's ONE WITNESS wording ("no reporter runs on that terminal", from 2 Sep) was stale:
  a fill the executor attests with no broker row is now named a finding on that ticket.
  The verdict words and counts are unchanged.
- **v7 is on f8d60f5 with the bridge flag a two-way witness**, so `bridge_ok: false` on its
  health page means the bridge is down. The platform already reads it as DOWN (money UNKNOWN,
  v5.25.4); recorded as a fact, no code change.
- Recorded in OPEN_ITEMS: the host stop (a newer kernel booted after 191 days up; the stop
  came from outside the machine — the panel showed STOPPED; the previous boot's journal names
  the requester), and the v18 executor's kill switch, which is reset only by hand on the
  Windows box by design.

## 5.159 — a platform row the broker no longer has is a record, not exposure; the August yield legs CONVERTED by exact inversion

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"
    docker compose exec -T app python -m scripts.stale_live_rows
    docker compose exec -T app python -m scripts.stale_live_rows --apply --actor=shyam
    docker compose exec -T app python -c "from app.database import SessionLocal; from app.services.reaction import record_reactions; db = SessionLocal(); print('reaction rows re-measured:', record_reactions(db, lookback_days=120)); db.close()"

Shyam's three decisions of 2026-10-16 01:05Z ("make all"), after the GOLD desk read
"MT5 EXPOSURE CONFLICT (PENDING)" for six weeks on a BUY pending at 4330.08 (ticket
1900808980, opened 2026-09-01, `updated None`, account 3) that MT5 does not have.
- **The exposure read trusts a FRESH heartbeat over a stale row** (`live_opps.mt5_exposure`).
  The reporter re-posts EVERY open position and pending order every cycle (60 s) and each
  post stamps `Trade.updated_at`; a row untouched for more than `STALE_ROW_MIN` (15) minutes
  while its account's heartbeat is fresh (≤ 10 min) is therefore ABSENT from the broker's
  live set: a platform record, never exposure. It is listed as `STALE RECORD (ignored)` with
  its reason on the live board, the structural panel and the combined card, and it never
  blocks. Under a STALE heartbeat nothing is proven and the v5.96 rule holds (UNKNOWN, still
  blocks). The trade heartbeat was per ticket, so a pending MT5 cancelled was never posted
  again and stayed "pending" on the platform forever.
- **`scripts.stale_live_rows`** prints every open/pending row with the exposure read's own
  verdict (LIVE · ABSENT · UNKNOWN). With `--apply --actor=<name>` it retires the ABSENT
  **pending** records: status cancelled, the reason on the row, one audit line
  (`trade.cancel_stale_pending`) naming the actor. An ABSENT **open** record is reported and
  never written — its close deal, with its profit, is the reporter's to post from the
  account history. Nothing is deleted.
- **reaction-v1: the yield leg on note-price bars is CONVERTED** (new leg state
  `CONVERTED`): a direction is exactly invertible (note price UP ⇔ yield DOWN, FLAT stays
  FLAT), so the leg now counts with the yield's sign, the prices kept on the row and the
  conversion written in its note. `_upgraded_legs` treats NOTE_PRICE → CONVERTED as an
  upgrade, so the deploy block's re-measure supersedes the 5.158 rows once. `reaction_stats`
  counts `y10_converted`. Only a DIRECTION is converted — never a return, a level or an
  asset row.
- **macro-reactions-v2 confirmation leg:** the SIGN of a note-price `ret_60` is inverted and
  counted (`converted` beside `n`); US10Y asset rows (returns in % of a price) stay excluded.
- Tests: `tests/test_live_rows_5159.py` (3), `tests/test_series_identity_5157.py` updated for
  the conversion. No migration.

## 5.158 — the sweep tells a GAP from a SEAM

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"
    docker compose exec -T app python -c "from app.database import SessionLocal; from app.services.reaction import record_reactions; db = SessionLocal(); print('reaction rows re-measured:', record_reactions(db, lookback_days=120)); db.close()"
    docker compose exec -T app python -m scripts.series_identity

- **The August reaction rows were out of the sweeper's reach.** reaction-v1's
  recorder scans the last 30 days; the only period with intraday US10Y bars (the
  note price, v4.26 → 2026-08-27) is older, so the rows graded on the inverse sign
  would never have been superseded. `reaction_stats` now counts them apart as
  `y10_invalid` and never grades them, and the deploy block above re-measures them
  once with a 120-day lookback (new rows; the old ones stay visible as superseded).

The first `scripts.series_identity --all` on the box (2026-10-16 00:30Z) flagged four
symbols. US10Y was the finding, confirmed from the rows: 15m/1h/4h all T-note PRICE
ending 2026-08-27 20:30Z; the 1d series MIXED (523 note-price bars, 29 yield bars,
108.74 → 4.79 at 2026-09-02). BTC, ETH and OIL were not: their jumps were real history
on either side of a hole in the deep backfill — BTC 2013-11-14 → 11-17 (394 → 614),
ETH 2017-03-09 → 03-12 (18.2 → 28.1), OIL 2020-04-19 → 04-20 (15.13 → 7.06, the
negative-price day) — one to three days apart on 4h/1d bars.
- `_seam` now measures how many timeframe units separate the two bars of the worst
  jump: between ADJACENT bars it is a SEAM (an instrument change looks like this);
  across a hole it is a GAP — noted on the line, never a CHECK. A symbol with only a
  GAP reads `ONE INSTRUMENT · GAP`. MIXED and TF_DISAGREE stay CHECK (US10Y keeps
  its verdict from its kinds, not from the jump).
- The script prints the kind and the distance in bars beside the worst jump.
- Test added to `tests/test_series_identity_5157.py` (13). No migration.
- Shyam's next-action table (00:45Z) recorded in OPEN_ITEMS: the intraday yield feed
  is a SOURCE decision (the broker lists no yield instrument; the retired CFD was a
  price); no yield rule for GOLD/SILVER until evidence exists; the silver 10016
  Invalid-stops refusal is the bridge's (bot side); Pine and v7 unchanged.

## 5.157 — one name, one instrument: US10Y's note-price bars leave every yield read; a structure counts only on LIVE bars; an unknown point size is None

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"
    docker compose exec -T app python -m scripts.series_identity --all

Shyam's US10Y desk paste (2026-10-15 23:52Z) asked whether "US10Y up → gold and
silver down" was computed right. The CONVENTION is right and was never counted
(context only, in `market_map.CROSS_INPUTS`, `combined_context.CONVENTION`,
`reaction.INVERSE_TO_Y10`, `macro_reactions.ASSET_SIGN`, `geo_news` — all read
US10Y as the YIELD, per C10). The DATA under the name was not: the candle table
holds TWO instruments under `US10Y` — the broker's `UST10Y_U6` T-NOTE **PRICE**
(~108; 15m/1h/4h/1d, reporter, retired 2026-08-27) and the Treasury's daily par
**YIELD** (~5; 1d, `us-treasury-par-yield-v1`, since 5.100). A note price moves
INVERSELY to its yield, so every reader that took the name at its word read the
sign backwards. The paste shows it: `15m close 108.537` beside
`1d prior day 5.19000`, `1d EMA200 83.233 · price -93.76% · trend DOWN`.

- **series-identity-v1** (`services/series_identity.py`): each bar under a
  yield-named symbol (US10Y, US02Y) is classified by TWO witnesses — level (a
  10-year yield has never printed above 16 %, a note price never below 80;
  `YIELD_MAX 20`, `NOTE_PRICE_MIN 50`, between them UNKNOWN) and provenance
  (`Candle.source`; the poster's stamp on a note-price level is CONFLICT).
  Nothing is renamed, deleted or converted (C10: history under a name was
  measured against the old meaning); foreign bars are EXCLUDED by name with a
  sentence. Inverting a direction would be exact and is deliberately NOT done —
  that is a decision for Shyam, recorded in OPEN_ITEMS.
- **trend-ctx-v1:** the 1d EMA200 on US10Y excludes the ~250 note-price bars
  and, left with ~15 yield bars, says NO_DATA with the excluded count and why.
  It had printed `trend DOWN` from an EMA over 108s and 5s, and that DOWN was
  the "1/4 timeframes known, 1 agree DOWN" on the outlook cards.
- **reaction-v1:** the yield leg refuses note-price bars — `y10_state
  NOTE_PRICE`, direction UNKNOWN, the prices kept on the row as evidence, the
  RATE channel not claimed. A stored row that read OK on such bars (its own
  `y10_base` ~108 says so) is superseded ONCE by a new row; the old one stays
  visible as history. `reaction_stats` counts `y10_note_price` apart.
  `macro_feed_health` names the newest bar's timeframe and kind: a daily
  par-yield bar is context, never an intraday leg.
- **macro-reactions-v2:** no US10Y row is written from note-price bars
  (`record_all` counts `wrong_instrument` apart from `no_bars`); stored rows
  whose `base_price` is a note price are excluded at read time in `analysis`,
  the US10Y confirmation leg and `coverage_report`, each with its count — never
  bucketed, never sign-flipped.
- **FRESHNESS LAW in alignment-v1:** the paste counted `structure 1h BEARISH ·
  LH/LL` as a directional FACT on bars 49 days old. The fact pack now carries
  each structure read's bar freshness (`tf_candidate` always returned it; the
  pack dropped it) and alignment counts a structure only on LIVE bars; an
  unstated freshness is not inferred to be fresh. Every symbol, not only US10Y.
- **An UNKNOWN point size is None, never 1.0:** `point_size` returned 1.0 for a
  symbol in neither the broker specs nor the precision table and the panel
  divided 72 raw points by a 0.202 risk — "spread 35655.9 % of risk", net R
  −356. `spread_r_for` and `macro_validation` now return None with the reason;
  the grade reads UNKNOWN, as it already did for a missing spread.
- **A RETIRED instrument plans nothing:** the lanes and the box arithmetic ran
  on US10Y's last note-price bars seven weeks after the contract ended (SELL
  LMT 108.465, Lots est 289). `tf_candidate` names `INSTRUMENT_RETIRED` first
  (the human table `engineering.RETIRED_SYMBOLS`, with its date and evidence),
  the structural panel is not built, and the HTF card takes no range from a
  retired lane and no prior-day bar of another instrument. Legend updated.
- **The other assets:** `scripts.series_identity` sweeps every stored symbol
  and timeframe — bars, close span, sources, kind counts, the worst adjacent-
  bar seam (≥ 40 % is an instrument change, not a market), and whether a
  symbol's timeframes agree on their newest close (within 25 %) — then the
  point-size source per symbol. Run on the box; CHECK is a line to read. The
  sign tables were re-read for every asset and agree with each other under the
  yield meaning; US30Y (the 30-year BOND PRICE alias) has no consumer.
- Tests: `tests/test_series_identity_5157.py` (12). No migration.

## 5.156 — the news banner is the page's currency; handoff for the new window

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"

- **FAILURE (Shyam's /macro paste, 20:56Z):** "Elevated news risk: Unemployment Rate at
  00:30 UTC" headed the USD macro page for the AUSTRALIAN print, which affects AUDUSD only.
  `next_high_impact` took any HIGH event of any currency. Now the page-level banner names the
  next high-impact release in the page's currency (USD) and says so; every tracked asset's own
  calendar risk stays per symbol (`news_state`, affected_symbols). Test `tests/test_news_banner_5156.py`.
- **Handoff:** `docs/HANDOFF_PLATFORM_SESSION.md` §8 rewritten for the new window (branch,
  version, workflow, what to confirm) and §14 added — the state at v5.156, the facts a new
  window must not re-learn, the decisions owed.

## 5.155 — parity audit: the EA is a witness whatever event word it posts; one Pine alert on two arms is one alert

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"
    docker compose exec -T app python -m scripts.source_parity --days=60

The first run on the box (2026-10-14 20:25Z): GOLD Pine 24 · MT5 0, SILVER Pine 26 · MT5 0,
US100 nothing — NOT COMPARABLE. Two faults in the audit itself, fixed:
- it counted an EA row only when its event word was "fired"; the EA has posted placement
  events (placed / executed / rejected / closed), so every EA row was dropped. Now one row per
  `signal_id` (its first post) is a witness of its bar whatever the event word, and the run
  prints the EA's event words per symbol so the next run says what the EA sends;
- one Pine alert arrives on two arms (the brain mirror and the v7 mirror, `v7-<id>`) and was
  counted twice; now one alert per (symbol, timeframe, bar).
What the run did establish, unchanged by the fix: in 60 days the EA never posted a "fired"
row for GOLD, SILVER or US100 that the platform stored under `system=mt5`; 50 Pine alerts
had no EA witness. Until the EA posts one row per closed bar (ROUTE_API_CONTRACT §MT5), the
parity verdict stays NOT COMPARABLE and EA18 cannot be primary evidence.

## 5.154 — three layers in code: setup grade (Layer B), Pine↔EA parity audit, explicit evidence sources, the session-scoped quick-look card

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"
    docker compose exec -T app python -m scripts.source_parity --days=60

Shyam's architecture order of 2026-10-14 (docs/ARCHITECTURE_DECISION_LAYERS_2026-10-14.md
carries the proposal, the audit method, the fallback and the shadow plan). The platform's
share, built:
- **Layer B, `setup_grade` (setup-grade-v1)**: one vocabulary A+ / A / B / REJECT /
  UNKNOWN with explicit testable rules, evaluated in the order UNKNOWN → mandatory →
  A → A+. UNKNOWN is insufficient, stale or contradictory evidence and is never turned
  into a grade or a REJECT; A+ needs the setup's own evidence cell at Evidence Law size
  (n ≥ 100, expectancy > 0, Wilson low > 50 %) — agreement alone never makes an A+. Shown
  under each side verdict on /live with the spread-adjusted R to TP1/TP2, the sources
  with / against / silent, and the invalidation conditions. Thresholds are versioned
  defaults printed on every result; a change is a new rule string, never fitted to the
  final holdout. It is a reading for display and the shadow record — not a decision,
  not a probability, not Pine's grade (Pine's stays on the row).
- **Pine↔EA parity audit, `source_parity` (source-parity-v1)** + `scripts/source_parity.py`
  + `GET /api/v1/sources/parity`: pairs the rows BOTH sensors posted per symbol /
  timeframe / closed bar (Pine's bar open from its signal_id; the EA's `bar_ts` or the
  bar that had just closed at `fired_at`, trying the EA's +3 h TimeCurrent skew), compares
  direction, family, entry, SL, TP1, TP2, R:R, grade, score, version and feed symbol, and
  classifies every mismatch A feed · B timing · C formula · D configuration · E expected ·
  F unexplained. Verdict per symbol: VERIFIED (≥20 paired bars, no A/C/F) · UNVERIFIED ·
  DIVERGENT · NOT COMPARABLE · NO DATA. A missing Pine alert is an unpaired line, never
  a manufactured signal. Limits, printed: only what each sensor POSTED is visible; Pine's
  bars and inputs and the EA's source are not; A cannot be separated from C without OHLC
  from both sides (§3 of the architecture doc specifies that export).
- **Explicit evidence sources, `evidence_sources`** + `GET /api/v1/sources/evidence` +
  a table on /v7: per symbol, Pine alert RECEIVED / MISSING / SILENT / NEVER, EA18
  AVAILABLE / SILENT / NEVER, v7 analysis, parity word, and the PRIMARY evidence word
  (PINE · "EA18 (labelled EA18, parity …)" · V7 ANALYSIS · NONE). An EA18 signal is never
  labelled Pine.
- **Session quick-look card** (Shyam, 19:45Z): /live shows ONE block — the open session's
  card once written, else the time it is due — and folds earlier sessions into one line.
  A card is valid for its session only; the next session brings a new card. The 5.153
  replay state stays as a small word, never the headline.
- Tests: `tests/test_architecture_layers_5154.py` (6); 5153's page test reads `current`.

## 5.153 — a session card has a life: replayed against closed candles, it says PENDING / FILLED / TP / SL / EXPIRED / VOID / NO DATA

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"

Shyam, 2026-10-14 19:20Z, /live: the NEW YORK card still read "NVDA ·
BUY LIMIT · Entry 227.110 · pending orders only" seven hours after
12:31 UTC with NVDA at 219.
- **FAILURE: a stored card was re-shown unchanged all day.** The card is
  written once per session (30 min after the exchange-clock open) and
  the page read the store verbatim — the Freshness Law's STALE PLAN ≠
  ready, on the one card Shyam acts on. The levels were the panels' at
  12:31; nothing said that price had since fallen through the entry
  (227.11) and the stop (226.16).
- **FIX (`session_cards.card_life`, `with_lifecycle`)**: every card is
  replayed against the closed candles stored since it was written
  (finest of 1m/5m/15m, `closed_only`) and carries a state: PENDING
  (with the live distance), FILLED · OPEN (running R), TP1 HIT · OPEN,
  TP2 HIT (+R), SL HIT (−1R), TP1 HIT then SL HIT, EXPIRED (never
  touched by session end), NO DATA (no closed bar since — UNKNOWN, never
  "pending"). A bar that OPENS beyond the level gapped through it: the
  card says so (the fill would be the open, not the level). A bar
  touching SL and TP together counts as SL first. The header shows "now: NVDA SL HIT"; the
  footer says the levels are frozen at writing and the state is a
  replay, not a fill record (nothing here knows what was placed).
- Not changed: how the levels are computed at writing (the structural
  panel's rows), when the card is written, or the Telegram message.
- Tests: `tests/test_session_cards_5153.py` (2).

## 5.152 — P1/P2: a sealed FINAL holdout, walk-forward with baselines, two statuses in place of one confidence word, forecast records that carry their rule

**No schema change.** Seals live in `system_settings` (`macro:holdout_spent:<experiment>`); the spend is an audit-logged admin action.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"

Shyam's review order of 2026-10-14, items 5–13.
- **Weights stay the fixed baseline** (5): nothing in `macro_validation`
  tunes a weight; the page says "weights: defaults" until the validation
  layer, read by a human, says otherwise.
- **FINAL holdout SEALED** (6, acceptance "untouched during development"):
  the newest 20 % of each experiment's EVENTS (release instants for the
  reaction tables, board-days for the engine's calls) is held out and its
  statistics are NOT computed or shown until a superadmin spends it once
  (`POST /admin/macro/holdout/spend`, actor and time in the audit log).
  The spend freezes the keys revealed; later events form a new sealed
  holdout; a seal is never re-armed and never un-spent. Until spent, no
  bucket can read VALIDATED or TRADING-USEFUL — the ladder says "FINAL
  HOLDOUT SEALED (n held)".
- **Walk-forward with baselines** (`macro_validation.walk_forward`, 6–9):
  one board-day is one event (its four asset calls are correlated, never
  four trials); calendar-month folds in time order show stability of the
  fixed rule; per asset: n, decided, accuracy with Wilson bounds, folds,
  calibration by completeness bin, net return after a named round-trip
  spread cost (from stored 1m candles through the point size), MFE/MAE
  from stored 1d candles, baselines (persistence, always-UP, always-DOWN)
  and each component's own sign, VALUE ADDED = engine minus the best
  baseline with "separated" only when the intervals do not overlap. The
  ladder word is a pure function of stored rows: RECORDED → PRELIMINARY
  (≥20 events) → VALIDATED (≥50 walk-forward events, Wilson low >50 %,
  above every baseline's upper bound) → TRADING-USEFUL (net after cost
  >0 with Wilson low >50 % and the spent FINAL holdout agrees). Today
  every asset reads NO RECORD (n=0) — printed, not hidden.
- **Reaction buckets** get the same seal and a chronological stability
  read: the search rows in up to four time-ordered blocks with hit-60 and
  n each.
- **Two statuses, not one word** (12): the CONFIDENCE row is gone; DATA
  COMPLETENESS, DECISION ELIGIBILITY and PREDICTIVE VALIDATION stand
  apart, each with its n.
- **Context apart from the setup** (11): each asset context shows
  agreement (drivers with / against / missing) and EVENT RISK — the next
  high-impact USD releases inside 24 h — and says explicitly that it is
  not a direction for any setup; the desk's setup cards are untouched.
- **Forecast records** (13): every recorded call (engine and USD call)
  now carries in `inputs` the model version, creation time, reference
  price and its source, horizon, expiry, the scoring rule in words, and
  the outcome is written on the same row when scored; the "last calls"
  table shows them.
- **Read-only** (10): `macro_validation` is covered by the executor-ban
  test; no route under /api/v1/macro accepts anything but GET.
- **Both recorders are point-in-time** (found by the new test): "inside
  the horizon" was checked without an upper bound at `now`, so a row made
  later than a replayed `now` blocked the replay. Bounded by `now`.
- Tests: `tests/test_macro_validation_5152.py` (6); 5141's holdout
  assertion now reads the seal; 5136's page token reads the ladder.

## 5.151 — P0 data integrity: point-in-time vintages, release-time facts, spreads are points, decision eligibility is its own word

**No schema change.** Stored reaction rows keep their raw point spreads;
the conversion is at read time and names its point source.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"
    docker compose exec -T app python -m scripts.macro_reactions

Shyam's review order of 2026-10-14 (P0 items 1–4). Failures found and
what each became:
- **FAILURE: every reaction's surprise was built with today's knowledge.**
  `record_all` passed its own `now` into `_facts_for`, so a July release
  read the October vintage of its series. Now the facts are built at the
  release's own clock (window close), and `indicator_facts` reads
  `series_as_of(now)`: per period the newest vintage first seen at or
  before the decision time; an earlier period's FIRST vintage is usable
  from its release time (the calendar's, else month end + 45 d / quarter
  end + 100 d / week + 6 d, conservative); a revision first seen later is
  invisible; a period after the decision time is an incorrect timestamp
  and never returned. The engine's `pit` note says how many periods were
  known at the time, how many by release time, how many revisions were
  hidden. LIMITATION, stated: the platform's first pull was 2026-10-13, so
  a first vintage stored then may already carry revisions published
  before that date; ALFRED vintages are not fetched.
- **FAILURE: Silver's "transaction cost" was 1000× too large, Gold's
  100×.** The MT5 reporter copies `rates.spread`, which is in POINTS; the
  reaction read model divided it by price as if it were a price. GOLD's
  "0.15–0.20 %" was 7 points = $0.07 = 0.0016 %; SILVER's would read
  ~39 % for 25 points = $0.025 = 0.04 %. `point_size(db, asset)` converts
  through the broker's digits when the reporter witnessed them
  (instrument-spec-v1), else the platform's precision table, and says
  which on the page. Commission is not in the candle data and is said to
  be absent. TRADING-USEFUL therefore compares a 60-min move with twice
  the corrected spread cost; no bucket is at that rung anyway.
- **Decision eligibility** is a sixth word, apart from source,
  retrieval, observation, release and validity: ELIGIBLE = released,
  validated, fresh and carrying a z; everything else is shown with its
  reason and never scored. The summary prints eligible/total and the
  reasons.
- Tests `tests/test_macro_integrity_5151.py` (4): point-in-time
  vintages and future periods; release-time facts in the recorder;
  duplicate calendar rows are one release and one reaction row; an open
  window is never a row; point-size regression for GOLD, SILVER, US100
  with and without a broker spec row; eligibility on the board and the
  page. Correlated-group single vote (5136), overlap (5139/5142),
  missing observation (5143), alignment (5137/5141) and the sensor clock
  (5148) were already pinned.

## 5.150 — a bias row names who said it and what its number is

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"

Shyam's paste of the /macro "Asset bias" block (SILVER BEARISH 32 %, NVDA
BEARISH 69 %, GOLD BEARISH 41 % …). Read against the brain's
`push_bias.py`: the row for a core symbol is an EMA20/50/200 stack
recomputed every 30 min from the v7 bridge's closed candles, its number
a stack strength (|EMA20−EMA50| in ATRs × 50, ×0.6 when the slope
disagrees) — not a probability, not a council view; a journal-derived
row is the LAST Pine alert's trend word with the council researcher's
confidence in that signal. The platform called both "v18 council push"
on the desk, the brain view and the alignment card: the authority word
was wrong.
- `market_facts.bias_authority / bias_meaning`: one honest sentence per
  source (`market_engine` / journal / as sent), used by `bias_fact` (the
  desk's MEASURED BIAS line), `brain_view._bias`, the alignment card and
  the /macro block. Every /macro row now shows the number's meaning
  ("strength /100" or "researcher conf."), the source word and the row's
  age; the block header says what the block is and that a stale row is
  INVALID, never a direction.
- Tests: `tests/test_bias_authority_5150.py` (1).

## 5.149 — a live row the v7 bridge contradicts, or no reporter has touched for a day, says so

**No schema change.** No Trade row is edited.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"

Shyam's paste of 2026-10-14 ~17:55Z named the account behind each "broker
truth" row: EURUSD, USDJPY and ETH on 52901228 (V18-AI, the v18
executor), BTC on a SECOND registration of 52901228 under user 14 named
"copy", and SILVER + GOLD pendings on 52834417 (v7) with tickets weeks
old — while v7's own reconciliation reads FLAT.
- `v7_view.symbol_view(…, v7_flat_login)`: when v7's reconciliation is
  FLAT, every live row on v7's login is "CONTRADICTED by v7: its bridge
  lists no position" (two witnesses disagree; the platform holds no
  broker record of the close, so it says so and invents nothing); a row
  no reporter has written for 24 h is "STALE: last reporter write Nh
  ago"; an account whose reporter heartbeat is older than 24 h is named
  "reporter silent". The reporter reports per ticket (`/api/v1/trade`),
  so a cancel it never saw leaves a row pending forever — this is the
  honest label for that.
- Tests: `tests/test_v7_live_rows_5149.py` (1).

## 5.148 — absent is UNKNOWN, empty is FLAT; broker truth names whose broker; the sensor's own clock is checked

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"

The bot side's message of 2026-10-14 ~17:40Z (v7 c134223), four points.
- **Reconciliation** (`v7_view.reconciliation`): v7's heartbeat now
  carries `reconciliation: []` with `bridge_ok: true` — the bridge listed
  zero positions and v7 tracks zero. The platform read an empty list as
  EMPTY ("nothing to compare"). Now: an ABSENT key is UNKNOWN (unchanged),
  an EMPTY list with the bridge OK is FLAT · MEASURED, and an empty list
  while the bridge is DOWN is UNKNOWN (it listed nothing because it could
  not list).
- **Broker truth names whose broker** (`symbol_view`, the v7 card): the
  "live orders" under a market are the platform's Trade rows for the
  user, written by whichever reporter posted them — the two open
  positions on the 17:10Z page were not on 52834417. Each row now carries
  its reporter account's login, and when v7's reconciliation says FLAT
  the block says "not v7's" in so many words.
- **Gate words**: v7 c134223 now tags source-gate refusals GATE-SOURCE and
  ignored verdicts GATE-TYPE / GATE-NOISE / GATE-IGNORED, and records
  `ignored` at the choke point. The 5.147 reason-beside-catch-all rule
  stays for older rows.
- **Council forward 9c5889dd3d176ab1 was answered**: HTTP 200, "ignored:
  BSV18 non-trade type" — a SILVER PULLBACK refused by the C4 decision
  (v7 is the scalp arm). The platform's "unanswered" was correct by its
  definition (no v7 decision row existed) and the cause was v7's old
  choke point. Nothing to change here; the decision about C4 is Shyam's
  (OPEN_ITEMS).
- **MT5 sensor clock** (`routes.sensors`): the twin EA writes `fired_at`
  and `ts` from TimeCurrent() — broker server time, UTC+3. A sensor row
  whose own stamp is more than ten minutes ahead of the platform's
  receipt is CLOCK AHEAD with the offset in hours (the two-witness clock
  law), and `mt5_clock_ahead` is a soak finding; HEARD age still comes
  from receipt time.
- Tests: `tests/test_v7_flat_and_clock_5148.py` (2).

## 5.147 — a catch-all gate tag shows its reason beside it

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"

Shyam's /v7 paste of 2026-10-14 ~17:10Z, the first read after 5.145 keyed
the gate table by v7's own tag: "GATE-EQUITY-GUARD 24 · BTC, ETH, EURUSD,
SILVER, US100, US30" — every one of them a source-gate refusal
("pine_mirror refused: V7_SOURCE_GATE=council"). v7's `classify_gate`
has no rule for "source gate" and its last `blocked` rule (`.*`) is
GATE-EQUITY-GUARD, so the tag was v7's word and wrong. 5.144 keyed by
reason text and was right by accident; 5.145 trusted the tag and showed
the fault.
- `v7_view.gate_label`: for v7's catch-all tags (GATE-EQUITY-GUARD,
  GATE-SL-LIMITS, GATE-SKIP, GATE-AI-FILTER, GATE-PAUSED, UNKNOWN) the
  reason's first clause is shown beside the tag — "GATE-EQUITY-GUARD —
  source gate" — so the count still aggregates and the mismatch is
  visible. A specific tag (GATE-RR, EXECUTOR-*) stands alone as before.
- Bot-side ask recorded: a `("blocked", r"source gate", "GATE-SOURCE")`
  rule before the catch-all.

## 5.146 — a body secret is stored as ***, and "BS-MT5" is the MT5 arm as the EA actually speaks

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"

The bot side read the MT5 EA's source (NRTR repo d4c70ae, 18.12-mt5.2): it
posts to THIS platform's `/webhooks/brain/signal`, never to the brain's
door, as `system: "BS-MT5"`, `kind: "event"`, `pine_ver: "18.12"`, with
the secret from the chart input `InpSignalMeshSecret`; posting is OFF
while that input is empty. Zero at the brain was by design.
- **Body secrets never reach storage** (`webhooks._redact_secret`, at
  every webhook's parse point): the brain's door reads a secret from the
  body and the EA's input is named for one, so a body `secret` /
  `webhook_secret` / `token` would have been stored verbatim in
  `raw_payload` and the webhook log (Iron Rule 4). The key stays, the
  value becomes `***`. Authentication is unchanged: the header
  `X-Brain-Secret` is the only credential the platform reads; a body
  secret alone is 401.
- **"BS-MT5" is the MT5 arm**: the v5.132 normaliser already reads any
  spelling carrying "mt5" as `mt5`, so the sensor line hears the EA's
  own label; pinned by test with the EA's real shape (`kind: "event"`,
  `pine_ver: "18.12"`, a body secret). No platform change was needed for
  the label; the bot side's concern is answered by the test.
- Tests: `tests/test_mt5_label_5146.py` (1).

## 5.145 — an executor refusal is a verdict: gate, stage and HTTP code on the v7 page

**No schema change.** Two status words added to the decision ingest's
vocabulary (`error`, `refused` → filed as `rejected`, v7's word kept in
`raw_payload`).

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"

The bot side's message of 2026-10-14 ~16:00Z (relayed by Shyam): the v7
bridge's 403 "unauthorized" on every order was the NSSM environment block
cutting off at an empty entry before `WEBHOOK_SECRET`, so the bridge never
had a secret; fixed and witnessed at 15:55Z. v7 daab31b now records every
executor refusal as a decision row (`gate=EXECUTOR-*`, `stage=executor`,
`executor_http`) and mirrors it to `/webhooks/brain/decision`. The ask to
the platform: show the new fields.
- **Ingest** (`webhooks.DECISION_STATUSES`, `EXECUTOR_STATUSES`): a row
  whose status is `error` or `refused` is a verdict (the arm decided to
  trade and the bridge said no) and is filed as `rejected`. Before this
  the ingest dropped such a status silently, so the bot side's new rows
  would never have landed.
- **v7 page** (`v7_view.gate_label`, `symbol_view`): the "why v7 did not
  trade" table keys by v7's own `gate` tag with its stage and, for an
  executor refusal, the HTTP code (`EXECUTOR-UNAUTHORIZED · executor
  (HTTP 403)`); older rows without the keys fall back to the reason text
  as before. Each market card prints gate · stage · executor HTTP · v7's
  own status word under the last verdict.
- Tests: `tests/test_v7_executor_refusal_5145.py` (1).

## 5.144 — a snapshot carries its version, GDP's "vs previous" is the prior quarter

**No schema change.** Snapshot rows gain a `version` field; rows from an
earlier version read as COLD and recompute on first use after a deploy.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"

Shyam's /macro paste of 14:06Z, minutes after the 5.143 deploy.
- **A snapshot row carries the code version that computed it**
  (`snapshots.Snapshot.store/load`): the page showed 5.143's template over
  a 13:58Z snapshot computed by 5.142 — blank observation counts, the
  identical CPI HIGHER/LOWER buckets, and the engine summary with the
  stale CPI inputs still "validated" — for up to a TTL after the deploy.
  A row from another version is now COLD: the page says COMPUTING once
  and the next read is the new code's. The reactions header also renders
  "—" rather than blank for a key an older row lacks.
- **GDP's "vs previous" compares with the prior QUARTER**
  (`previous_is_prior_estimate` on the registry row; engine and scorecard):
  ForexFactory's previous for "Final GDP q/q" is the second estimate of
  the SAME quarter, so "2.2 % vs 1.5 % → USD Bullish, growth
  accelerating" was a revision read as momentum, and it voted in the
  Manufacturing & services verdict and the USD call. The comparison
  period is now the prior quarter from the series; the calendar's figure
  is kept beside it as "est." and named.
- Tests: `tests/test_snapshot_version_5144.py` (2).

## 5.143 — the CPI print of 12:30Z: a y/y across a gap, an August print read as September's, two freshness tables, one report counted twice

**No schema change.** Read models only; stored rows untouched.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"
    docker compose exec -T app python -m scripts.macro_pull && docker compose exec -T app python -m scripts.macro_verify
    docker compose exec -T app python -m scripts.macro_reactions

What Shyam's pastes of 2026-10-14 ~12:45Z showed, minutes after the
September CPI printed, and what each line corrects.
- **CPI y/y gap ROOT CAUSE, CLOSED** (`macro_engine.derived_series`):
  the stored NSA index has NO October 2025 row (the shutdown month was
  never published), and `pct12` took "12 rows back", which across the
  gap was 13 months back: 3.521 % where 3.4 % was published, 2.67 % where
  2.5 % was. Derived values are now computed BY PERIOD — a change
  against the exact prior period, a y/y against the same month a year
  earlier — and a period whose base is missing has no derived value
  (October 2026's y/y will be absent, honestly, not wrong). `diff` and
  `pct` get the same rule (`freq` is passed by every caller).
- **FRESHNESS LAW at the engine's door** (`indicator_facts`,
  `macro_scorecard._fred_actual`): the newest print ≤ the reference
  period became the release's actual even when it was an OLDER period.
  At 12:30Z the September CPI printed, FRED had not published it, and
  the panel showed four CPI rows "RELEASED FRED:…" with AUGUST's values,
  a verdict "USD Bullish 6↑ 1↓ n=7 validated" and INFLATION PRESSURE
  scored on them. Now an older print is `lagged_actual` with its period,
  the state is SOURCE_LAG (fresh by cadence, behind this release) or
  STALE (older than its cadence), `validated` is False, and z, surprise
  and contribution are None. A STALE print was also still contributing
  (z was computed before the state was set): it no longer does. The
  5.136 and 5.140 tests that asserted the old behaviour are rewritten
  to the law.
- **One freshness rule**: the engine carried its own table (Q 150 d)
  beside `FRESH_DAYS` (Q 215 d), so GDP read "stale" on the asset
  contexts and FRESH on the five statuses. One table, plus the series'
  own `fresh_days`.
- **One observation per release instant per family** (`macro_reactions.
  analysis`): a CPI release is two calendar rows (m/m and y/y) at the
  same minute measuring the SAME bars; both were counted, and when their
  surprise signs differed the same bars sat in HIGHER and in LOWER with
  identical means (CPI HIGHER n=2 = CPI LOWER n=2 on the paste). Sibling
  rows now collapse to one observation; agreeing signs keep the sign,
  disagreeing ones are MIXED and sit in no bucket; the holdout is keyed
  by release instant. The page and the script print observations beside
  rows, collapsed and mixed counts.
- Tests: `tests/test_macro_source_lag_5143.py` (4) — by-period derivation
  across a gap, SOURCE_LAG never an actual, GDP FRESH at 196 d
  everywhere, sibling collapse with MIXED.

## 5.142 — the lag is a registry fact, periods compare as periods, a never-revised series is never "revised", one report never overlaps itself

**No schema change.** Stored reaction rows are re-marked under the new
overlap rule on the next `scripts.macro_reactions` run (flag only; the
measurements never change).

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"
    docker compose exec -T app python -m scripts.macro_verify && docker compose exec -T app python -m scripts.macro_reactions

What the first box run of 5.141 showed (Shyam's pastes, 2026-10-14 ~12:30Z)
and what each line here corrects. The pipeline itself was right: 33/33
reachable, 33/33 retrieved, 354 new observations on the first pull.
- **Reference period per series** (`macro_engine.ref_for`, registry
  `lag_days`): one global "the month before the release month" called
  Trade Balance's Oct 6 release September's figure (it is AUGUST's — the
  series prints ~5 weeks after the month), JOLTS the same, and UMich's
  Oct 9 preliminary "September" (it describes OCTOBER). Three false
  NEWER RELEASE EXISTS flags and one false SOURCE LAG cause came from
  that one rule. `lag_days` 20 for Trade Balance and JOLTS, −31 for UMich,
  0 for the rest; every reader (engine, scorecard, audit, status) goes
  through `ref_for`.
- **Periods compare as periods** (`series_status`): a quarter is stamped
  by its first day (2026-04-01 IS Q2, so the Sept 30 final GDP was
  CURRENT, not newer) and a week by its Saturday (the Oct 3 week is what
  the Oct 8 claims release printed). Two more false flags gone.
- **Never-revised series** (registry `revised: False` on CPIAUCNS and
  CPILFENS): the NSA CPI index is never revised, so the audit's
  "REVISION (+0.12 / +0.17)" for CPI y/y and Core CPI y/y was the wrong
  word by definition. Such a gap is now UNRESOLVED, excluded from
  surprise, z and score, both figures kept visible. The gap itself is
  OPEN (OPEN_ITEMS 13:30Z) with a read-only paste to find it.
- **One report, several rows** (`macro_reactions.SAME_REPORT`,
  `overlaps_of`): the Employment Situation is three calendar rows at the
  same minute, CPI two, ISM two. Counting them as overlaps of each other
  made every NFP, CPI, PPI and PMI row "overlapping" and left 12 clean
  rows per asset out of 73. Siblings of one report at the same minute
  are not overlaps; a different report at the same minute (claims beside
  CPI) still is. `record_all` re-marks stored rows under the rule and
  reports `remarked`.
- **WTI's own cadence** (`fresh_days: 12` on DCOILWTICO): EIA posts the
  daily price to FRED once a week, so 8 days old is its normal state;
  the daily default (7) called it STALE. One series, one stated reason.
- `scripts.news_evidence_check` prints a row's created time when it has
  no event_time (the "None closed" lines).
- Tests: `tests/test_macro_periods_5142.py` (4) — lag per series,
  periods as periods (ICSA/GDP/Trade Balance CURRENT, JOLTS NEWER, WTI
  FRESH at 8 d), never-revised → UNRESOLVED and excluded, same-report
  overlap with re-marking.

## 5.141 — five statuses per series, the alignment audit names its causes, holdouts are per release, coverage per horizon

**No schema change** (one new `system_settings` row, `macro_engine:alignment`, a cache).

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"
    docker compose exec -T app python -m scripts.macro_pull && docker compose exec -T app python -m scripts.macro_verify
    docker compose exec -T app python -m scripts.macro_reactions

Shyam's P0/P1 of 2026-10-14 (second review).
- **P0 five statuses** (`macro_sources.series_status`): SOURCE HEALTH
  (reachable: an OK inside two cadences) · RETRIEVAL HEALTH (the latest
  request for this series) · OBSERVATION FRESHNESS (newest period's age
  against the series' own cycle: D 7 d, W 21 d, M 75 d, Q 215 d — GDP at
  196 d is FRESH, its next quarter prints on 30 Oct) · RELEASE FRESHNESS
  (the calendar already shows a newer release of this indicator than the
  period we hold → NEWER RELEASE EXISTS, with the date and the period) ·
  DATA VALIDITY (the audit below). The panel and the verifier show all
  five; "31/31 OK" was only the first.
- **P0 alignment audit** (`macro_sources.alignment_audit`, stored under
  `macro_engine:alignment`): for every indicator with a calendar twin, the
  calendar's ORIGINALLY PUBLISHED `previous` (kept as published, in the
  calendar rows) beside the official series' value for the EXACT prior
  period, in the calendar's unit; the cause is named by rule: AGREES
  (≤2 %) · REVISION (inside the unit's usual revision range, both values
  kept) · NOT COMPARABLE (PRIOR ESTIMATE: GDP) · NOT COMPARABLE (SOURCE
  LAG) · UNIT MISMATCH (ratio ≥50) · SIGN MISMATCH · UNRESOLVED (beyond
  the revision range). UNIT/SIGN/UNRESOLVED are EXCLUDED from surprise,
  z and score (`indicator_facts` state ALIGNMENT UNRESOLVED) until a
  human resolves them; the numbers stay on the row for inspection.
- **P1 recorder audit** (`macro_reactions`): the holdout is decided per
  RELEASE, chronologically, over the family's clean rows of every asset —
  GOLD, SILVER and US100 hold out the same releases, so a release cannot
  sit in search for one asset and in holdout for another. `record_all`
  counts windows NOT YET COMPLETE apart from pairs WITHOUT CLOSED BARS.
  `coverage_report`: per (family, asset) rows / clean / validated and how
  many rows carry each of 5/15/30/60/240 and the excursions. Definitions
  stated in code and on the panel: a DUPLICATE is a second row for the
  same (release, asset, ruleset) — impossible by constraint; OVERLAP is
  another known-family USD release inside ±240 min — stored, excluded; a
  row exists only for a completed window; one row per (release, asset),
  so timeframes never multiply the sample.
- **P1 evidence reporting**: Wilson interval both bounds, search and
  holdout, with the number of releases behind each bucket; VALIDATED
  still needs the holdout's Wilson lower bound above 50 % and agreement
  with search — a row count alone never promotes.
- `scripts/macro_verify.py` prints the five statuses for every series and
  the audit with its causes; `scripts/macro_reactions.py` prints coverage.

## 5.140 — what the two witnesses said: ADP is in persons, CPI y/y is NSA, "previous" is the exact prior period, a speech is not a release

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"
    docker compose exec -T app python -m scripts.macro_pull && docker compose exec -T app python -m scripts.macro_verify
    docker compose exec -T app python -m scripts.macro_reactions     # prunes the speech rows, re-reads the buckets

The first verified run on the box (31/31 fresh; `macro_verify` 9 agree ·
15 differ) and the first backfill (579 rows, 471 "overlapping") named four
faults, all mine:
- **ADP**: FRED's ADPMNUSNERSA is in PERSONS; scaled as thousands it read
  "+36,000K". Scale 0.001. ForexFactory's new "ADP Weekly Employment
  Change" matched the monthly label; it is its own label (no official
  series → SOURCE_UNAVAILABLE by name).
- **CPI y/y**: ForexFactory quotes the NOT seasonally adjusted series;
  mine was SA (3.54 vs 3.4; core 2.79 vs 2.5). CPIAUCNS / CPILFENS (BLS
  CUUR0000SA0 / CUUR0000SA0L1E) for the y/y labels; m/m stays SA.
- **"Previous"**: the engine took the row before in the store; UMich on
  FRED lags a month, so a September calendar met July. The previous
  reading is the EXACT prior period (`prior_period`), else none; the
  verifier compares the same way and says NOT COMPARABLE when the source
  lags, and that GDP's calendar "previous" is a prior ESTIMATE of the same
  quarter (not comparable to any vintage).
- **Speeches**: "FOMC Member X Speaks" (292 rows), testimonies, press
  conferences and auctions were filed under FOMC and made 471 of 579 rows
  "overlapping". A family is a scheduled number with a consensus; FOMC is
  the statement, the rate decision and the minutes. Rows written for
  non-releases are pruned on the next record (counted, logged) — a row
  for a non-release was never an observation.

## 5.139 — HISTORICAL EVIDENCE: economic-event reactions v2 (5/15/30/60/240 min, excursions, the ladder), the pipeline verifier, and why v7 rows carry no news_evidence

**Schema: one NEW table, `macro_reactions` (created by `create_all` on restart; no ALTER).**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"
    docker compose exec -T app python -m scripts.macro_pull          # ×3 until SOURCE HEALTH reads 31/31
    docker compose exec -T app python -m scripts.macro_verify        # two witnesses per series: the calendar's previous vs the official series
    docker compose exec -T app python -m scripts.macro_reactions     # the first backfill: counts by family and asset, the buckets

Shyam's 2026-10-14 order, stages 2–5. Stage 1 (31/31) is his pastes.

### Reactions v2 (`services/macro_reactions.py`, table `macro_reactions`)
One row per USD release of a known family (CPI, core CPI, PCE, core PCE,
PPI, NFP, ADP, unemployment, wages, claims, JOLTS, retail, GDP, ISM/PMI,
FOMC) × asset (GOLD, SILVER, US100, DXY, US10Y), written by the sweeper
every 10 min once release + 240 min + settle has passed, from CLOSED
candles only: the pre-release close (the last bar closed at or before the
release), returns at 5/15/30/60/240 min in %, highest high and lowest low
inside 240 min, pre-release ATR % and spread, session, the timeframe used
and which horizons it could not serve (a 5-min return needs 1m/5m bars;
with 15m it is MISSING, never approximated), the release as known at
measurement (actual, consensus, previous, source, VALIDATED or not,
surprise and its z), and `overlap_n` (other USD releases inside ±240 min).
Idempotent per (event, asset, ruleset); never edited.
- **The read side** (`analysis`, the panel, `GET /api/v1/macro/reactions`):
  per asset, per family × surprise sign (HIGHER/LOWER; FOMC has no sign),
  time-ordered search/holdout (newest 20 %), means per horizon, hit-rate vs
  the asserted convention with its Wilson lower bound, continuation (first
  move's sign held at 240), adverse-first (adverse excursion ≥ one ATR
  before a convention-way close), MFE/MAE, DXY and US10Y agreement on the
  same releases. Overlapping rows and unverified surprises are excluded
  and counted. The ladder: RECORDED (rows) → PRELIMINARY (≥5 clean) →
  VALIDATED (holdout n≥20, Wilson low >50 %, same sign as search) →
  TRADING-USEFUL (holdout mean 60-min move > 2× spread cost). Nothing here
  grants a status by wording; every word carries its n.
- Conventions are the publisher's and ASSERTED (hotter inflation / stronger
  labour → USD and yields up, gold, silver, US100 down; claims and
  unemployment the reverse); the hit-rate measures how often the market
  agreed. That is the question, not the answer.

### The v7 `news_evidence` absence — root cause, from v7's own code
`bot.py` attaches `payload["_news_evidence"]` only AFTER the news gate
(line 965, "[NEWS-EVIDENCE v1] observe-only"); `core/v7_status.
record_decision` copies it into the mirrored record as `news_evidence` and
strips None. A decision rejected earlier (grade, v4_rr, trust, structure,
the news block itself) therefore never carries it — and GOLD's 56 recent
v7 rows are all such rejections. The platform's reader reads the right
key from the right store; it now says which absence it is: rows that carry
`route`/`sensor_system` (same v7 main) prove the running v7 has the organ,
so the absence is the gate order, not a missing deploy. Tested writer-shape
→ ingest → reader. Whether v7 should attach the evidence before its early
gates is the bot side's call (recorded in OPEN_ITEMS).

### Verification (`scripts/macro_verify.py`)
Per series: newest stored period, value, source, age, state; and TWO
WITNESSES per indicator — the calendar's `previous` beside the official
series' prior value in the calendar's unit, AGREES or DIFFERS (a revision
or a unit mistake, named for a human to read).

## 5.138 — FRED answers the stock client: no custom user agent to FRED; the BLS fallback reads "-" as absent

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"

The first 5.137 pull on the box: FRED timed out on every series at 45 s
(while `curl` from the HOST answered in 0.19 s — the container's client
is the question, OPEN_ITEMS 2026-10-14), and the BLS fallback carried
payrolls and earnings but failed UNRATE, CPI and core CPI with
`could not convert string to float: '-'`: BLS prints "-" for a month it
has not published. The parser now skips such placeholders (tested), so
the three series land from the publisher.

**The FRED client, measured.** Four requests from inside the container
for the same URL: urllib's default agent 200 in 0.2 s; httpx with
`curl/8.5.0` 200 in 0.2 s; httpx with no agent set 200 in 0.1 s; httpx
with the app's `Mozilla/5.0 (compatible; signalmesh-macro/1.1)`
ReadTimeout at 20 s — and 5.136's `signalmesh-macro/1.0` had timed out
the same way. FRED's edge stalls a custom user agent. `request_headers`
now sends FRED no custom header (the stock client identity) and keeps
the browser-shaped agent for BLS and Treasury, which answered with it
(tested). Expect the next pull to read 10/10 and the panel's SOURCE
HEALTH to reach 31/31 within four pulls.

## 5.137 — the engine calculates from VALIDATED data: one pattern one measure, incremental sources with fallbacks, PRELIMINARY — UNVALIDATED said

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app && sleep 20 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"
    docker compose exec -T app python -m scripts.macro_pull        # repeat until "N/31 series OK" reads 31/31 (ten per pull, least-recent first)

Shyam's review of the first 5.136 board, in the order he set: alignment,
pipeline, formulas, partial calculations, labels.

### 1. Alignment (macro-scorecard-v4)
"Core CPI 2.5% vs 0.2%" was a y/y figure on an m/m row: `core cpi` matched
both ForexFactory titles and the recovery took the next row's `previous`
from the other measure. "GDP 6.4% vs 1.5%" was the GDP Price Index on the
GDP row; "Non-Farm Payrolls 30 Sep 162K" was ADP's row (its title also
says Non-Farm); "Trade Balance −88.6B vs −118.8B" was the Goods balance.
- Every pattern names its measure or excludes its look-alike; CPI m/m and
  CPI y/y (headline and core) are four indicators, one correlation group.
- `measure_key(title)` (estimate words removed: Advance/Prelim/Final GDP
  q/q are one measure) and `period_kind` (m/m · y/y · q/q · level) ride on
  every row. A successor row may name this release's figure only when its
  measure key matches.
- The next release's `previous` is UNVERIFIED: shown on the row, labelled
  "UNVERIFIED (lagged) — not counted", excluded from the category verdict
  (n counts validated figures; `unverified` is printed) and excluded from
  every engine calculation (`unverified_actual`, kept for inspection).
  VALIDATED means the feed's own actual or the official series.
- Quarterly alignment: a quarter's figure is matched to the release by a
  100-day rule so Advance/Prelim/Final all read the right quarter.

### 2. Pipeline (macro-sources-v1, reworked)
0/31 on the box, every series `ReadTimeout` at 20 s: FRED answers slowly
for whole histories. Now: 45 s timeout, two retries (3 s, 9 s) on
transport errors and 5xx/429, a browser-shaped user agent; INCREMENTAL
reads (`cosd` from 400 days before the newest stored period — the
revision window — never the whole history twice); TEN series per pull,
least-recently-OK first, so a pull is minutes and rotates through all 31;
a CIRCUIT BREAKER (three FRED failures in a row and the host is not asked
again that pull); and APPROVED FALLBACKS — the BLS public API (CPI, core
CPI, payrolls, unemployment, earnings: the publisher itself) and
Treasury's daily yield-curve CSV (nominal and REAL 10-year) — stored under
the same series id with their source named. While any series has never
been OK the sweeper pulls every 20 minutes, then every 6 h. Source health
(per series: last OK, source, last error) is written to
`system_settings` and shown on the panel APART from economic conditions.

### 3–5. Formulas, partial calculations, labels
- An asset context on fewer than 3 components or under 50% of weight is
  **PRELIMINARY — UNVALIDATED** on every line that shows it, and is NEVER
  recorded as a call (`record_calls` skips it). Each asset prints:
  components available/total, data completeness (share of weight), the
  raw weighted sum before renormalisation, validated inputs, stale
  inputs, missing components, drivers and conflicts.
- Components print `n_validated` and stale indicators; DATA COMPLETENESS
  counts VALIDATED actuals and says how many unverified were excluded.
- Formulas unchanged and re-read: pct/pct12/diff/level transforms,
  36-period z (≥8), surprise sd (≥6 stored, else the series' own),
  correlated groups averaged before weights, component = 33.3·Σw·z/Σw
  over available groups, asset = Σw·score/Σ|w| over available
  components with the raw sum shown.
- Historical evidence (reactions v2 at 5/15/30/60/240 min with MFE/MAE
  and the time-ordered validation) is the next release, as ordered.

## 5.136 — MACRO ENGINE V1: actuals have a source, every indicator is a distribution, four asset contexts explain themselves

**Schema: one NEW table, `macro_observations` (created by `create_all` on
restart; no ALTER).** `/readyz` must read `"schema":"MATCH"` after the restart.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app
    docker compose exec -T app python -m scripts.macro_pull        # the first FRED pull, by hand (the sweeper repeats it every 6 h)

### Why the scorecard read "0 released of 29" — the root cause
The only calendar the platform receives is ForexFactory's this-week JSON,
posted hourly by the brain. That file carries `forecast` and `previous`
and NO `actual` — in 45 days and 219 USD rows not one arrived, and the
brain's `build_events` maps a key the feed never sends. The v2.9 belief
"the actual arrives via the hourly re-post" was never true of this feed;
no parser, timestamp or identifier change could fill the column. The page
now says so from the rows: `feed_carries_actuals` counts them and prints
CARRIES NONE.

### What ships
- **`services/macro_sources.py`** (macro-sources-v1): the official series
  behind each indicator on **FRED** (PAYEMS, UNRATE, CPIAUCSL, CPILFESL,
  PCEPILFE, PPIFIS, RSAFS, HOUST, INDPRO, A191RL1Q225SBEA …) and the
  financial-conditions series (DGS10, DFII10 real yield, T10YIE, DFF,
  DFEDTARU, NFCI, DCOILWTICO, DTWEXBGS), fetched as public CSV, stored
  APPEND-ONLY in `macro_observations` with `first_seen_at` / `last_seen_at`;
  a changed value for the same period is a new row (`revision_of`) — the
  revision history as seen here. ISM, NAHB, Conference Board and NAR
  pending sales are proprietary: SOURCE_UNAVAILABLE by name. Pulled by the
  sweeper every 6 h on its own thread (`BB_MACRO_PULL_IN_APP=false` to
  stop); `scripts.macro_pull` runs one by hand; every pull writes a receipt
  the page ages.
- **The scorecard recovers actuals, labelled** (macro-scorecard-v3): a
  past release without a figure reads FRED's value for its reference
  period (transformed to the calendar's unit: payroll CHANGE in K, CPI
  m/m or y/y per the title, claims in K …), else the NEXT release's
  `previous` for the same indicator (lagged one cycle, said so). Never the
  same row's previous or forecast. Each row carries `release_status` in
  the §6 vocabulary: NOT_RELEASED · RELEASED_WITH_ACTUAL ·
  RELEASED_NO_ACTUAL · SOURCE_UNAVAILABLE · REVISED · STALE · UNKNOWN
  (PARSE_ERROR is the source receipt's word). Consensus has no free
  history: the calendar's forecast is kept as it arrives, else
  FORECAST_UNAVAILABLE.
- **`services/macro_engine.py`** (macro-engine-v1): per indicator — latest,
  previous and revision, consensus, surprise (standardised by the stored
  surprise distribution when n≥6, else by the series' own sd, said which),
  change, 3/12-period trend and rate of change, a z-score against its own
  36-period distribution (flow series by level, stock series by 3-period
  change), interpretation, implication, quality. Components: inflation,
  labour, growth, consumer, activity (correlated measures averaged inside a
  group before importance weights 3/2/1), fed policy pressure (core PCE y/y
  minus the 2% objective, unemployment 3-month change, the 6-month target
  path), USD (DXY 20/60-day momentum), yields (10y and REAL 10y change and
  level), financial conditions (NFCI), energy (oil). Four asset contexts —
  USD, GOLD, SILVER, US100 — from printed default weights (an admin
  override lives in `system_settings` `macro_engine:weights`), context
  weights ×1.5 for the binding mandate side, renormalised over AVAILABLE
  components (partial is a result). Five layers kept apart: data
  completeness, economic assessment, market confirmation (20-day move
  agrees?), historical performance (the engine's own calls scored at 7
  days, Wilson interval, PRELIMINARY under n=20), statistical confidence.
  UNKNOWN is never contagious; a FAULT in one series names itself.
- **Page and feed**: `/macro` carries the MACRO ENGINE V1 panel above the
  scorecard — scores, assessments, drivers, conflicts, sources and ages;
  `GET /api/v1/macro/engine`. A SNAPSHOT (`macro_engine_snapshot`, 10 min,
  warmed by the sweeper), never a request.
- **Safety unchanged**: nothing here dispatches, gates or reaches an
  executor (tested); v7/v18 do not consult it.

### Limitations, stated
FRED vintages are "as first seen here", not ALFRED's — a revision that
happened before the first pull is invisible. Consensus history accumulates
from today. Geopolitical risk is NOT MEASURED (energy price is the proxy).
Weights are defaults; the validation layer measures them and prints n.

## 5.135 — the board stops arguing with the market: feed clock, 1d weekends, index self-heal, soak days counted per soak

**No schema change** (two plain indexes on `geo_events` are created BY the
app at startup — see the self-heal below; nothing to paste).

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app

Shyam pasted four admin pages on 2026-10-13 and asked for every alarm on
them to be real. Traced in code, five of the six were the platform arguing
with the market or with itself; the sixth is the bot side's (below).

- **`candle_freshness` reads the FEED CLOCK** (`services/feed_clock.py`,
  feed-clock-v1). "slow: DXY 123m" and INC-0046 opened every evening at
  the dollar index's nightly ICE pause (~21:00–00:00 UTC): the check aged
  silence against `market_reference_time`, which knows the FX weekend and
  no symbol's own break. Now a symbol's trading week is LEARNED from its
  own 15m bars over 28 days — an hour-of-week slot it has never printed in
  is a scheduled break — and silence is aged over OPEN minutes only. Two
  witnesses: a clock is believed only with ≥14 days of bars; a feed dead
  for the lookback learns nothing and is judged on the calendar, so a dead
  feed cannot excuse itself (the feed_diag law holds, tested). The detail
  names which clock judged each symbol. `/admin/data`'s Schedule column
  reads the same clock, so the two pages agree.
- **A daily bar's weekend is a weekend** (`backtest._weekend_closure`).
  AUDUSD 1d read "253 gaps (185 recent) · GAPS - LIMITED" beside a READY
  15m: MT5 stamps 1d bars at the broker's midnight, stored in UTC, so
  "Friday's" bar is stamped Thursday and the Fri→Mon test never matched. A
  hole is the weekend when it spans Saturday noon UTC and, with the 48 h
  closure removed, fits the same 1.5-bar tolerance as any other hole; a
  missing Friday (96 h) is still a gap. Crypto unchanged.
- **The schema guard heals plain indexes** (`schema_guard.heal_indexes`).
  `create_all` never adds an index to an existing table, so every release
  that adds one left the box DEGRADED until a human pasted the CREATE
  (geo_events, 2026-10-13). A NON-unique index has no failure mode on data;
  at startup the guard runs `CREATE INDEX IF NOT EXISTS` for each one the
  models declare and the database lacks, measures again, and the page and
  `/readyz` say `healed: [...]`. UNIQUE indexes, columns, tables and stray
  constraints are never touched — those can refuse data and stay a human's,
  with a backup. `BB_SCHEMA_GUARD=off` disables the heal.
- **Soak history counts days PER SOAK** (`soak.history(started_at=…)`).
  "day 4 of 7 · days with a record: 2, 6, 7" were September's records
  shown as October's; the running soak had none. Days with a record are
  now the running soak's own; earlier soaks' records stay listed, counted
  apart.
- **One soak record per soak day, by the sweeper** (`soak.maybe_record_daily`,
  actor `sweeper-daily`): the first sweep of each day of a RUNNING soak
  writes the same immutable row `scripts.soak_report --record` writes,
  unless that (start, day) already has one; completion writes day 7 once.
  The page still never runs the command; nothing can edit or delete a
  record. The September soak ended with three records of seven days; the
  warning that said so did nothing about it.
- **The service map stops repeating a record the rows disprove.** The row
  for MT5 52901228 said "no writer since 2026-08-27" while Data Health
  showed it heartbeated two days earlier by a second registration (user 14).
  When a covered login HAS a heartbeat the row reads WRITER SEEN with every
  registration and its heartbeat age; NOT EXPECTED only while none has
  been measured. The duplicate-registration conflict names which user's
  row has never heartbeated (the stale one) and says why deletion is a
  human decision (trades.account_id).
- **`heartbeats` names the terminal**: "user 14 (MT5 52901228) MT5 NOT
  RUNNING" — the login(s) registered to the user ride on the line.

**What the platform cannot fix, handed to the bot side (OPEN_ITEMS
2026-10-13):** INC-0043 is real. A reporter registered to user 14 posts a
VPS heartbeat every minute with `mt5_running=false` (reporter 1.9.0: its
`terminal_info()` is None — the process is not attached to a live terminal)
and has posted no account heartbeat for 52901228 since ~11 Oct 17:xx. The
terminal it was attached to is down or the reporter re-attached to nothing.
The recent 1m/15m gaps on BTC/AUDUSD are missing broker bars inside the
reporter's re-send window; `python mt5_reporter.py backfill` on the VPS
fills any the broker still has.

## 5.134 — sensor versions are keyed by ARM: an MT5 row with pine_ver 18.12 is not Pine's 18.12

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app

The first MT5-sensor row reached the platform on 2026-10-11 ~18:15Z
(US30 PB-BUY-91565200) carrying `pine_ver 18.12` and a Pine-shaped id —
not yet the §8 shape (`mt5-sensor-<version>`, `MT5-<SYMBOL>-…`). The route
cells kept it apart (sensor_system), the sensors line named it, but the
sensor-version table grouped by `pine_ver` alone and merged it into Pine's
18.12 bucket: two instruments under one label, the exact pooling the
decision forbids. Groups are now keyed (arm, version): Pine's labels are
unchanged; an MT5 row reads `mt5 · 18.12`, and the table says MIXED.
Asked of the EA (contract §8, unchanged): `pine_ver=mt5-sensor-<v>` and the
deterministic `MT5-…` id before the second row.

## 5.133 — route cells are cut by SENSOR: v7's `sensor_system` read, absent = UNKNOWN

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app

The bot side answered contract §8's one ask within the hour: v7 decision
rows and trade records carry `sensor_system` (BSv18 · BSmt5 · AUTOLIVE,
values as the payload named itself; absent = UNKNOWN) from v7 main 7bd272c.
The platform now READS it:
- `routes.sensor_of(payload)` — the word as v7 wrote it, UNKNOWN when
  absent, never inferred from the route (a pine_mirror row without the word
  is not called Pine's).
- `routes.cells` keys (route, engine, SENSOR): a BSmt5-born decision and a
  BSv18-born one on the same route are two rows, two populations; fills
  follow their decision's cell. /v7 and /soak tables grow a Sensor column
  (`data-sensor`); the soak text appends `<BSmt5>` to a cell's line only
  when the sensor is known, so the pasted shape for today's rows is unchanged.
- Door status recorded in contract §8: open for BSmt5 from 164.68.126.105
  (nginx has no address list on /webhook/, the brain's ingress guard lists
  the VPS, v7 trusts and gates BSmt5 like BSv18); §8's field list accepted
  as the contract; secret in the body so the door can be locked later.

## 5.132 — the MT5 sensor (BSmt5) is the third arm; its own witness, never pooled with Pine

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app

Shyam's decision 2026-10-11: the MT5 sensor becomes Pine's successor on the
brain's door, `system=BSmt5`, `pine_ver=mt5-sensor-<version>`,
`payload_schema=2`, one post per closed bar, frozen per version. Built
BEFORE the first post so the door never pools:
- `normalize_system`: any spelling containing `mt5` → the arm `mt5`, checked
  before v7/v18 so no spelling can fall into the v18 bucket.
- `routes.sensors`: a third witness, "MT5 sensor" — NEVER HEARD until the
  first row (not a finding), then HEARD / SILENT after 48 h (`mt5_silent`,
  a soak finding) / CLOCK AHEAD on a future stamp (`mt5_clock_ahead`: the
  NQ-EA's TimeCurrent() mistake named before it is repeated). Shown on /v7
  and /soak beside Pine; the soak text carries it.
- `sensor_versions`: `mt5-sensor-<version>` is an instrument of its own, so
  MIXED SENSOR POPULATION is said whenever Pine and MT5 rows share a page.
- `docs/ROUTE_API_CONTRACT_2026-10-10.md` §8: the decision verbatim, the
  platform's field list (the answer to the bot side's ask), and the one ask
  back: v7 decision rows carry `sensor_system` so route × sensor never pools.

## 5.131 — the calendar clock is the FETCH: a cached re-post says `feed_fetched_at`

**No schema change** (one optional, append-only key on the `/webhooks/brain/news`
envelope; the receipt row keeps it).

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app

The soak's first finding after the restart: `news_feed_age RED — calendar
last posted 380 min ago`, every symbol UNKNOWN, every v7 entry blocked.
The brain's `bb-push-news.service` had failed every hour since 16:17 UTC;
its own log said why: ForexFactory answers **429 Too Many Requests** — the
one file is fetched by several processes on the one Contabo IP (the hourly
pusher, the independent route's five-minute cron with no cache, the analyst
eye). A hand run at 21:40 UTC posted 83 events and the gate reopened.
- Bot-side fix (PRs on brother-brain-v2 and brother_sniper_v7): the pusher
  caches the feed it fetched and, on 429, retries once and then re-posts the
  cache if it is younger than 150 min, naming `feed_fetched_at` and
  `feed_source: cache` in the envelope; the independent route reads that
  cache first and fetches ForexFactory only when it is stale — one fetcher
  per box.
- Platform: the news receipt keeps `feed_fetched_at`; `calendar_facts` ages
  the calendar from the FETCH stamp when it is older than the post, so a
  cached re-post can never look fresher than the calendar it carries
  (Freshness Law; the two-witness rule for ingested time). Without the key
  nothing changes.

## 5.130 — the desk's evidence line reads the snapshot; the calendar says when it last heard the brain

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app
    docker compose exec -T app python -m scripts.page_timing --profile /desk     # expect ~12 s, not 29

`page_timing --profile /desk` on the box (5.129): 29 s, of which **17 s in
`desk_summary` → `fill_rate_by_distance`** — the v5.12 ttl cache is per
process, so each of four workers recomputed the pooled fill-rate table on
its own cold miss every ten minutes, and the sweeper warmed only one. The
lab snapshot already holds the identical rows (`dist_stats`).
- `desk_summary` reads the shared snapshot and computes nothing on the
  request path; before a snapshot exists the line says COMPUTING (never
  blocks, never guesses); a FAULTed lab section is a FAULT line, never a
  silent zero; the note carries the snapshot's age. The remaining ~12 s
  are per-symbol reads (`market_behaviour.evidence` ×6, `market_state`
  ATR over the full candle history ×4, `adaptive_profile.symbol_card`)
  — next, by the same measurement.
- The candle push: ten minutes of 5.129 and no `SLOW PAGE` line for
  `/api/v1/heartbeat/candles` — the 10–11 s per batch is gone.
- `/macro` "No events loaded": the calendar lists events from six hours
  ago onward, and the brain's feed is ForexFactory's THIS-WEEK file, so a
  Friday night is empty until Sunday's feed — or the brain's
  `bb-push-news.timer` is dead; the page could not say which. It now
  prints the newest stored event's time and the last `/webhooks/brain/news`
  receipt, so the two read differently (Freshness Law: source → timestamp
  → freshness, never a blank).

## 5.129 — the candle push is one read; page_timing can say where a page's seconds go

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app
    docker compose exec -T app python -m scripts.page_timing --profile /desk          # where do the 18 s go?
    docker compose exec -T app python -m scripts.page_timing --profile "/admin/data"

The first page_timing run on the box (5.128): no page over the 60 s cut;
110 of 115 under 20 s; `/admin/data` 23 s, `/desk` 18 s, `/desk?symbol=BTC`
14 s, `/live`, `/admin/services`, `/funnel` 6–7 s. The slow-page log found
something the page list could not: the reporter's own candle push,
`POST /api/v1/heartbeat/candles`, at 10–11 s per batch.
- **Candle ingest** (`webhooks.upsert_candles_report`): a 500-bar batch
  ran a savepoint, a SELECT and a write PER BAR — ~1500 round trips. Now
  one SELECT for the batch, an UPDATE only where a value differs (the live
  cycle re-sends its recent closed bars every minute: identical bars write
  nothing), one savepoint for the new rows. The v4.48 race recovery is
  kept: if a concurrent writer wins a bar between the read and the insert,
  the set falls back to the per-row path and the loser's values land on
  the winner's row (tested on the batch path). Report fields unchanged:
  future / forming / malformed bars are counted exactly as before.
- **`page_timing --profile PATH`**: renders one page under cProfile and
  prints the repository's own hottest functions by cumulative time, so the
  desk's 18 s are attributed to the service that spent them before anything
  is moved. Measured, not guessed.

## 5.128 — snapshots are generic; /hits is one; every page is measured where the data is

**No schema change** (snapshot rows live in `system_settings` under
`snapshot:*`; the admin table hides them).

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app
    docker compose exec -T app python -m scripts.page_timing        # then: which pages are slow ON THIS BOX

/evidence answered on 5.127 — built in 121 724 ms on the box (7 s here on a
synthetic table of the same size: the box's database is ~17x slower per row
read) and served in milliseconds. Then /hits read 504 for the same reason:
three queries per signal over fourteen days of prints, on every request.
- `app/services/snapshots.py` — the v5.125–5.127 machinery (off-request
  compute, one shared row, one JSON shape, FAILED said, no thread under
  pytest, sweeper warms, request computes only when cold or abandoned)
  generalised into a `Snapshot` with a registry. The Evidence Lab delegates
  to it, keeping its names; `/hits` joins it (`hits-14` warmed by the
  sweeper; another `days` made on first ask). One banner partial
  (`_snapshot_state.html`) gives every snapshot page the same words.
- `scripts/page_timing.py` — the lesson of the week: a slow page is found by
  MEASURING it where the data is, never by reading the code or passing the
  tests (the test database is small). Runs in the app container, times every
  dashboard GET page in-process as the super-admin (auth dependency
  overridden for that process only; no sweeper; read-only) and prints them
  slowest first with the gateway's 60 s cut as the verdict.
- `slow_page_witness` middleware — any request over 10 s is logged with its
  path and seconds under `brotherbot.slow_page` (the gateway says only 504),
  and every response carries `X-Page-Ms`.

## 5.127 — one Evidence Lab snapshot for every worker, kept in the database

**No schema change** (one new row in `system_settings`, key
`evidence_lab_snapshot`, a cache and not a setting; the admin settings table
hides it).

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app

5.125 moved the lab off the request path; 5.126 said FAILED when it failed.
Deploying both showed the page still reading COMPUTING on refresh after
refresh, and the log showed no failure. The cause was the design, not a
fault: the app runs four uvicorn workers, each held its own in-process
snapshot, and each started its own compute only on ITS first cold request —
so four refreshes could each land on a fresh cold worker. Measured here on a
synthetic 78 570-row table the whole lab takes 7 s; on the box the request
used to pass 60 s, so each worker needed a minute or more after its first
visit, and the fifth refresh was the first that could show numbers.
- The compute thread writes the snapshot to one settings row; every worker
  adopts that row on a cold or stale read (throttled to one row read per
  15 s per worker). One compute serves four workers.
- A restart serves the previous snapshot at once, with its age printed —
  Freshness Law kept: a number here is at most as old as it says.
- Who computes: the sweeper, every sweep past the 10-minute TTL (it adopts a
  fresh row instead of scanning again after a restart). A request computes
  only when there is no snapshot anywhere, or the shared one is older than
  twice the TTL (the sweeper is evidently not warming it). Between the TTL
  and twice the TTL a request serves the row as STALE and waits for the
  sweeper — four workers never run four scans for one page.
- One shape everywhere: the in-process copy is round-tripped through JSON
  exactly as the row is, so a template never meets a datetime on one path
  and a string on the other (tested: only tuples become lists).

## 5.126 — a failed lab compute says FAILED, never COMPUTING forever

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app

Deploying 5.125 showed the COMPUTING page as designed, and reading it again
showed the hole: had the background compute thrown, `_LAB["error"]` was set
and the page would have said COMPUTING on every refresh, forever, with the
truth only in the app log. A page that cannot be wrong is a page that lies.
- `lab_status()` names what this worker's snapshot is doing: FRESH, COMPUTING
  (a thread runs), FAILED (the last compute threw, no earlier snapshot), COLD.
- `/evidence` renders FAILED with the error text and "N min ago" when the
  status says so; COMPUTING only while something is computing.
- The thread logs "snapshot computed in N s" (and the failure with its
  duration) under `brotherbot.evidence_lab`, so the first question after a
  deploy — how long does the lab take on this box — has an answer in
  `docker compose logs app | grep "evidence lab"`.
- Known and accepted for now: the app runs four uvicorn workers and each
  holds its own snapshot; the sweeper warms one worker's, the other three
  warm on their first cold read. In the first minutes after a restart two
  refreshes can land on different workers and read COMPUTING then ready.
  Sharing one snapshot across workers (store it in the DB) is the next step
  if that proves confusing; it changes no number.

## 5.125 — the Evidence Lab is a snapshot, not a request; the sensor is a now-fact and an EA row is never Pine

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app

### `/evidence` answered 504 Gateway Time-out

Thirteen full-scan aggregations over 78 570 lane observations ran on every
request; the gateway cuts a request at 60 s. The numbers change at most once
per sweep, so the lab is now computed OFF the request path: the sweeper kicks
a recompute when the snapshot is older than 10 minutes, a cold read starts
one in a thread and the page says COMPUTING instead of timing out, and every
served page carries "snapshot computed N min ago" (Freshness Law: the age is
printed, never hidden). Not one number changed; the data path did. Under
pytest the lab computes inline, and the sweeper entry (`warm_lab`) starts
NO thread there: the first CI run of this release failed once with
`database is locked` because a sweeper test had kicked the lab thread,
which was still scanning the shared sqlite file when a later test
inserted (the sibling run passed, which is the signature of a race, not
of a logic fault).

### The sensor line on the soak page read "HEARD (-553.8h ago · SOL NQ:SOLUSD…)"

Two faults in v5.117's reader, both mine:
- an EA row (`system NQ-EA`, with its own `fired_at`) counted as Pine. The
  sensor is a row on one of the two Pine-fed arms (v18 / v7 by the ingest's
  normaliser), never the metal/crypto EA, never the session caller;
- "who spoke last" was aged against the soak WINDOW's end (17 Sep) instead
  of now, so a row from October read as a negative age. The sensor and the
  alert countdown are now-facts whatever window the board measures, and a
  stamp ahead of the clock reads CLOCK AHEAD, never HEARD.

With both fixed the sensor reads what is true: no Pine alert since
2026-10-02 10:45Z; alerts recreated today, 59 days left.

Tests: `tests/test_platform_5125.py` (3).

## 5.124 — three words that contradicted their own page (LTC read, 2026-10-10 17:01 UTC)

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app

Shyam pasted the LTC Trade Desk and asked whether the page works. It renders,
and three of its words contradicted their own rows:

- **TRADE STATUS: VALID beside "▼ SELL: AGAINST — do not place" and
  "▲ BUY: AGAINST — do not place".** The headline came from the structural
  gate alone; the side verdicts add the behaviour layer (a bearish liquidity
  sweep against a HH/HL buy). `structural_panel.trade_status` now prints
  VALID only when the gate passes AND at least one side is ALLOWED; else
  BLOCKED with the sides' own reasons. One word, one fact.
- **"signal ACTIVE · … · -1.5h".** A negative age is a stamp from the
  future: the NQ-EA writes broker server time into `fired_at`. A clock the
  platform disagrees with is a fault, not freshness (two-witness law).
  `market_facts.signal_fact` now reads CLOCK AHEAD, ages the plan from
  receipt, and shows how far ahead the sender's stamp is.
- **"session NEW YORK 12:00–21:00 UTC · IN" on the fact pack and "SESSION
  WEEKEND" on the same page.** Both true, by two clocks: the exchange-clock
  session and the market regime. The fact pack now shows the regime beside
  the session and says they are two clocks.

Left as they are, said why: NEWS STATE: HIGH IMPACT with "0 current · 20
stale" on the crypto card is two windows (news-now's live window versus the
crypto card's "current"), both labelled on the page; the AI brief's weekly
budget is spent (93 refused calls), a cap doing its job, not a fault.

Tests: `tests/test_page_words_5124.py` (3).

## 5.123 — the first real read: one arm one name, and the v18 print is not the placed stop

**No schema change.** Two reader corrections the first real output exposed.

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app

The first run of `scripts.exit_replay --days 90` on real rows (5.121,
2026-10-10 16:20Z) replayed 126 of 206 closed trades. Two things in that
output were the reader's fault, not the trades':

- **"BSv18" and "v18" printed as two arms.** They are one population under
  two label spellings; the arm is now normalised exactly as the ingest does
  (`normalize_system`), so one arm has one name.
- **81 rows were replayed against the PRINTED Pine stop.** On the council
  arm the executor may widen the placed stop (ISO-19 review: 7 of 12
  widened), so for v18 rows before `exec_sl` existed (15 Sep) the print is
  the wrong stop: stop hits were over-counted and the R denominator wrong.
  A v18 row without the executor's placed levels is now skipped and counted
  (`v18_no_exec_levels`); v7 rows keep the print, because v7 places the
  stop its decision row prints. The desk says how many were set aside.

What the corrected read can and cannot say is in OPEN_ITEMS: the v7 cells
hold two trades, so the exit question on v7 stays NOT MEASURED until the
journal population arrives.

Tests: `tests/test_exit_replay_5123.py` (2).

## 5.122 — the second population: v7's own journal replayed by the same rule, and the per-symbol agreement

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app

The bot side answered ASK-ROUTE-3: close rows carry `exit_reason` in v7's
own words (TP1 / SL / BE / MANUAL / UNVERIFIED / UNKNOWN), `exit_price`,
`bars_held`, `bars_tf_min`, `partial_done`, `be_done` (after v7 PR 4), and
`hand_over_trades.py --post` ships `learning/trades.jsonl` verbatim as
artifact kind **`v7_trades_journal`** in receiver-confirmed batches. The
A-versus-C table over that journal is the platform's to compute. Every
route decides on 15m.

- **`exit_replay.journal_rows`** merges the journal's open and close rows
  by signal_id exactly as the bot's own loader does; a re-posted row's
  latest copy wins; an open without a close is open, not a loss. Symbols
  canonicalised (BITSTAMP:BTCUSD → BTC). The stop replayed is v7's
  **installed** stop (`inst_sl`); A is v7's own exit price.
- **`exit_replay.journal_report`** runs the same frozen rule (exit-replay-v1)
  over those rows with the platform's candle store, cut by route and
  symbol; v7's exit words are counted beside the replay's reasons, never
  translated. States: NO JOURNAL (absent, not zero) · NO ROWS REPLAYED ·
  MEASURED.
- **`exit_replay.agreement`**: per symbol, the broker population against
  the journal population — AGREE (both at the floor, same sign of delta),
  DISAGREE (both at the floor, opposite signs), CANNOT SEPARATE (either
  under n=20). No pooled verdict exists.
- Desk block `#v7-exit-replay-journal` + `#v7-exit-agreement`; the script
  prints both after the broker table.

Tests: `tests/test_exit_replay_5122.py` (2).

## 5.121 — two findings from the first real read: a dead heartbeat is DOWN before it is "not reported"; the replay takes the ENTRY stop from the decision row and skips the seed

**No schema change.**

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app

### The first read of 5.120 on the box (2026-10-10 14:50Z)

- `scripts.exit_replay` replayed 11 of 206 closed trades. The 11 were the
  seed's demo rows (tickets 90000xxx, BTC at 1007 against bars at 65 000);
  the 195 real broker rows carry no `sl`/`tp` — the reporter does not send
  them. The replay had no real input and did not say so clearly.
- The soak's routes line read "gate UNKNOWN (NOT REPORTED)". The newest v7
  heartbeat on the platform is from **2026-09-24**: the platform has not
  heard v7 for 16 days, and `gate_state` reported the shape of the last
  word before its age.

### What changes

- **`routes.gate_state`**: staleness FIRST. STALE/DOWN now precedes NOT
  REPORTED, the note says the age in hours and that the heartbeat push is
  the first thing to check.
- **`exit_replay.entry_levels`**: the stop and target come from the broker
  row when the reporter sent them, else from the DECISION row the trade is
  attributed to — `exec_sl`/`exec_tp` (the executor's placed levels) first,
  then the printed `sl`/`tp1`. The decision row holds the ENTRY stop, which
  never moves; a broker row may hold a stop moved later, the wrong stop to
  replay. Each row names `levels_from`; the report counts them.
- **Skip reasons split**: `no_sl_tp_on_row_or_decision`, `no_exit_price`,
  `no_bars`, `no_warmup`, and **`price_scale_mismatch`** — an entry outside
  0.5×–2× of the first bar's close is not this market's trade (the seed) and
  is never replayed. The desk says in amber how many real trades cannot be
  replayed and why (ASK-ROUTE-4 to the reporter: send `sl` and `tp`).

Tests: `tests/test_routes_5121.py` (3).

> **Numbering note (2026-10-10).** 5.116–5.120 below were drafted as 5.115–5.119 on a GitHub
> base that stood at v5.73 while the box already carried v5.74–v5.115 (55 commits merged on the
> box and never pushed to the default branch). Renumbered at the merge; code comments and test
> file names keep the drafted numbers. The box's own v5.115 (FOREX ANALYSIS) is below, unchanged.

## 5.120 — EXIT REPLAY C: regime-flip close + time stop, counterfactual, per arm / route / symbol

**No schema change.** One read model, one script, one desk block.

    cd /srv/brotherbot && git pull && docker compose up -d --build app
    docker compose exec -T app python -m scripts.exit_replay

Shyam asked for better trade management, pointing at the NRTR metal EA
(close on regime flip, close on a time stop). v7 does a partial at +1R and
break-even, nothing else. Changing v7's exits by hand breaks the Evidence
Law on both sides, so this is the evidence first: `services/exit_replay.py`
(**exit-replay-v1**, frozen) replays the SAME closed broker trades bar by bar
on closed 15m candles and prints what variant C WOULD have done beside what
the broker actually did.

- **The rule.** NRTR(ATR 14, k 2.0) on the trade's own 15m bars (the EA's M5
  parameters moved to the bar v7 decides on and the store carries for every
  symbol): exit at the close of the first bar after entry whose regime is
  against the position; else after 3 closed bars (45 min, the EA's 45 × M1)
  with neither SL nor TP1 touched. SL and TP1 are checked intrabar before the
  close rules; both in one bar = **AMBIGUOUS**, counted apart, never summed.
  Actual R comes from the broker's own exit price; no exit price = skipped
  and counted.
- **Populations.** Every trade cut by ARM (the signal's system; UNATTRIBUTED
  when no join) and, for v7, by ROUTE (route-v1), then by symbol inside the
  cell. Under n=20 the cell says "decides nothing". The page never prints
  the word "better": v7's own journal is the second population (ASK-ROUTE-3).
- **Pages.** `/v7` block `#v7-exit-replay` beside the ladder-vs-trail replay
  (variant B); `python -m scripts.exit_replay [--days 90] [--tf 5m]` prints
  the same table on the box.

Tests: `tests/test_exit_replay_5119.py` (3).

## 5.119 — the symbol cut inside independent_bot, with the paper record the engine was earned on

**No schema change.** Reader and page lines only.

    cd /srv/brotherbot && git pull && docker compose up -d --build app

auto-live-v1 is armed on DEMO for SILVER, GBPUSD, US30, BITCOIN, ETHEREUM and
RIPPLE. The engine was earned on the first four (the 2026-08-30 review of
auto-v1's paper book); the last two were added by decision with no record.
A cell that pools them answers nothing, so every route cell now carries a
**by-symbol** line (n, traded, fills, closed, net), and inside independent_bot
each symbol shows the **paper record** the engine was earned on: the
platform's own auto-v1 lane (auto-live-v1 is that engine's maths ported
verbatim), n resolved candidates and gross summed R before the review's spread
discount. RECORD (n ≥ 20) · THIN (n < 20) · **NO RECORD** (the lane never
resolved a candidate on the symbol — it trades from n = 0 and is never read
against the earned symbols) · UNMAPPED (a second engine, which brings its own
evidence). The soak paste prints the same lines.

Tests: `tests/test_routes_5118.py` (2).

## 5.118 — the sensor witness: Pine silence is a finding, and the alert expiry counts down

**No schema change.** One read model addition, one logged command, two page lines.

    cd /srv/brotherbot && git pull && docker compose up -d --build app
    docker compose exec -T app python -m scripts.pine_alerts --expires 2026-12-08 --actor shyam

### The incident

On 2026-10-02 10:45Z the last Pine alert reached the brain. The TradingView
alerts had a two-month lifetime and expired. For eight days no Pine alert
arrived on any symbol, BTC included, while the session caller kept posting
rows under system v18 every session, so every page looked alive and the
soak dimension that watches freshness had nothing to say: the mirror WAS
fresh. nginx on the Contabo box proved it on 2026-10-10: the only POSTs to
`/webhook/v18` were the box's own. **A session-caller row is not a Pine
alert**, and nothing on this platform knew the difference.

### What ships

- **`routes.sensors`** — who spoke last, three clocks: the Pine sensor (a
  row whose payload carries Pine's own `pine_ver` or `fired_at`, never
  inferred from `system`), the session caller (`origin` / `pine_ver` =
  session_caller) and the independent engine (newest `independent_bot`
  decision). Pine is HEARD / SILENT (48 h, covers a forex weekend; BTC alerts
  run all week) / NEVER HEARD. SILENT is a soak FINDING (`pine_silent`) even
  when the window holds no v7 row at all.
- **`routes.alerts_expiry`** — the TradingView alert expiry a HUMAN recorded,
  with the actor. `python -m scripts.pine_alerts --expires 2026-12-08
  --actor shyam` writes `pine_alerts_expire_at` / `_set_by` / `_set_at` to
  system_settings and a row to audit_log. VALID / EXPIRING (≤ 7 days, a
  finding) / EXPIRED (a finding) / UNKNOWN when never recorded — the platform
  cannot read TradingView and never guesses the date.
- **Pages** — a "who spoke last" line in the v7 Desk Routes block
  (`#v7-sensors`, red when the sensor is silent or the alerts are expiring)
  and under the soak per-route table; the paste prints a SENSORS line.

### Tests

`tests/test_routes_5117.py` (4): a session-caller row is never the sensor; a
Pine row makes HEARD and the same row three days later makes SILENT with the
finding; the expiry command writes the setting with its actor and the states
count down; both pages carry the line and the soak dimension turns FINDING on
silence alone.

## 5.117 — the bot side answered: ROUTE C has an engine, invalid approvals are the gate working, the mirror carries the forward

**No schema change.** Reader and page changes only; the deploy line is 5.116's.

    cd /srv/brotherbot && git pull && docker compose up -d --build app

### What the bot side said (2026-10-10, later), and what each line changed here

- **The brain mirror now appends `v7_forward`** (brain `cfe5737`, absent stays
  absent). ASK-ROUTE-1 is closed; nothing changed in the reader, which already
  read the flat key. The ROUTE B shadow population becomes visible after the
  brain deploy.
- **An invalid approval refused by the gate keeps a malformed id verbatim and
  a missing one absent — intended; the reason text says which.** v5.116 filed
  a `forward_without_id` OPEN finding on such rows. Wrong: that is the gate
  working. Now a council_forward row whose reason starts
  `source gate: council_forward refused:` without `V7_SOURCE_GATE=` is counted
  in the cell as **refused invalid** and is never a finding; the join
  findings (`forward_without_id`, `forward_unmatched`) apply only to rows the
  gate did not refuse as invalid. Refusals split into **by mode** (the other
  Pine-fed route, the control sample) and **invalid** (a payload that failed
  validation) on both the desk and the soak table.
- **ROUTE C is `auto-live-v1`** (`auto_live.py`, 2026-08-30, dry-run until
  `AUTO_LIVE_ARM=1`), registered through `V7_INDEPENDENT_ENGINES`, trading in
  BOTH gate modes, its payload carrying `route`, `decision_id`
  (engine:symbol:side:bar) and `candidate_ts`; the heartbeat carries
  `independent_engines`. So **independent_bot is cut by engine**: one cell per
  (route, engine), `UNSTATED` when the record names none (never inferred from
  `system=AUTOLIVE`), and a second engine can never pool with the first. The
  gate block shows the heartbeat's registered engines beside the mode, and
  the mode note says independent_bot is orthogonal to pine|council.
- **The candidate id.** v7 writes ROUTE C's engine id under the record key
  `council_decision_id` (the gate's decision_id lands there for any route).
  The reader takes `independent_decision_id` first, then that key, for the
  per-cell count; the ROUTE B join still reads council_forward rows only.
  ASK-ROUTE-2 asks the bot side to append `engine`, `candidate_ts` and
  `independent_decision_id` to the v7_decision record so a council name
  never carries an engine id.
- **Rule 5.7.** The bot side recorded Shyam's words verbatim as ACCEPTED FOR
  DEMO of proposal §8 and a waiver of the 20-row shadow phase on DEMO. The
  plan now carries the §8 wording scoped to DEMO under rule 5.7, with the
  quote and its location; real money keeps the original sentence and its
  NO-GO.

### Tests

`tests/test_routes_5116.py` (4): an invalid approval refused by the gate is
counted, not filed; independent_bot is one cell per engine with UNSTATED for a
record that names none; the heartbeat's engines reach the gate block; the
soak paste and both pages carry the split columns.

## 5.116 — routes are populations: v7's three doors apart, the ROUTE B join by decision_id, the gate from the heartbeat

**No schema change.** One read model, one soak dimension, two page blocks.
Numbered after the open v5.105–v5.114 stack (PRs 3–5) so no two releases
ever share a number; nothing from that stack is in this one.

    cd /srv/brotherbot && git pull && docker compose up -d --build app

### Why

On 2026-10-10 the bot side shipped, DARK, a source gate on v7
(`V7_SOURCE_GATE=pine|council`, default pine) and a council forwarder on
the brain (`V7_FORWARD_MODE=off|shadow|live`, default off). Account
52834417 will trade through up to three measured routes, not only Pine:
`pine_mirror` (ROUTE A, today), `council_forward` (ROUTE B, the same Pine
alert repeated by the brain only after the council approved it) and
`independent_bot` (ROUTE C, specified, no engine, refused by the gate).
The contract for this side is `docs/ROUTE_API_CONTRACT_2026-10-10.md`:
never pool routes; join ROUTE B on `council_decision_id`; the heartbeat's
`source_gate` is the authority for which route is trading; route absent
is UNKNOWN. Everything arrives through `raw_payload` already — this release
is the READ side, so the populations are apart from the first row.

### What ships

- **`app/services/routes.py` (route-v1).** `route_of` (absent → UNKNOWN,
  never pine; a wrong word is named), `gate_state` (the heartbeat's
  `source_gate` inside the v7 staleness window: MEASURED · NOT REPORTED ·
  STALE/DOWN · NO HEARTBEAT, everything but MEASURED reads UNKNOWN),
  `cells` (v7 decisions and attributed fills per route: n, traded, gate
  refusals as the control sample, duplicates, with decision_id, fills,
  closed, net — no cross-route statistic exists in the dict),
  `route_b_join` (v7 `council_decision_id` ↔ brain `v7_forward.decision_id`
  ↔ the Pine alert by signal id, as numbers, plus forwards the brain posted
  that v7 never answered), `shadow` (brain rows with `would_forward`, counted
  as "would have forwarded", never as approvals), and `findings` in the soak
  vocabulary (`forward_without_id` open; `forward_unmatched`,
  `forward_unanswered`, `two_routes_traded` CANNOT SEPARATE).
- **Soak dimension 7 · routes kept apart.** UNKNOWN until a bot that
  carries the gate has posted a row (route absent on every row is said as
  such, nothing backfilled); then CLEAN / FINDING / CANNOT SEPARATE from
  the findings above. "unexplained" becomes dimension 8 and inherits the
  open route findings. The board dict carries `routes` and the page shows
  the per-route table (`#soak-routes-table`) above the dimensions; the
  terminal paste prints the same cells.
- **v7 Desk block "Routes — three doors, three populations"**
  (`#v7-routes`): the trading route per the heartbeat with its state, n per
  cell, the ROUTE B join as a number, the shadow counter, the findings. No
  form, button or input in it. The "by source" table is now **cut by route
  first**, then by source — a source read across two doors was a pooled
  number.

### What the brain's mirror does not send yet (asked, not assumed)

`platform_mirror.build_platform_payload` does not append `v7_forward`,
although `mirror_decision` is called with the dispatch outcome that
carries it. Until the bot side appends that key (append-only), the ROUTE
B shadow population reads **NO ROWS** here and the board says so rather
than reading zero as "nothing approved". The reader already accepts the
flat key and the journal-row shape (`signal_raw.v7_forward`).

### Tests

`tests/test_routes_5115.py` (6) pin: absent is UNKNOWN never pine; the
gate is the heartbeat inside its window, stale reads UNKNOWN with the
stale word kept; one cell per route with n and no pooled key; the ROUTE B
join by decision_id and the shadow counter; the soak dimension, table and
paste; the desk block with no control over the flags and never the word
GO. `test_soak_530` pins the new dimension order.

## 5.115 — 💱 FOREX ANALYSIS page + the EA asset layer on all three witness boards

**No schema change** (the forex rows live in `metal_telemetry` under rule
`forex-analysis-v1`, as the crypto rows do). Deploy: backup → `cd /srv/brotherbot
&& git pull && docker compose up -d --build app` → `/readyz` reads 5.115 →
`curl -X POST …/webhooks/forex/telemetry` with the secret answers
`{"ok": true, "stored": 1, "symbol": "EURUSD", …}` → `/forex` shows DATA: FRESH
on the EURUSD tab; `/metal` and `/crypto` show the new sections once the
EAs run metal 1.9.x / crypto 1.3.x (UNKNOWN before that, never a value).

Shyam, 2026-10-08: "you did not update forex, metal and crypto page". The
three NRTR EAs grew an asset layer (metal 1.9.3, crypto 1.3.3, forex 1.0.4 —
AUTO clock, H4 / H1 with BOS / CHoCH, witnesses, a macro vote, the MT5
calendar news guard, session and week rules, smart exit, a portfolio cap)
and a new forex EA posts to a door that did not exist. This release is the
platform side, on the metal page's read model — same boundary, same tests.
- **Door:** `POST /webhooks/forex/telemetry` (X-Brain-Secret). Body: the forex
  EA's snapshot — the metal body plus `asset_class: forex`, `pair_class:
  MAJOR | CROSS | EXOTIC`, `base`, `quote`, `pip`, the class profile and a
  `strength` block (`NRTR_QML_ForexScalper` 1.0.x). Stored VERBATIM under the
  canonical six-letter pair (the EA's own `base` + `quote` when both are ISO
  currencies from an explicit list, else the pair spelled in the broker
  symbol: `#GBPJPY.m` → GBPJPY, `EUR/GBP` → EURGBP) with rule
  `forex-analysis-v1`. The three namespaces never meet: a GOLD or BTC body at
  the forex door and a EURUSD body at the metal or crypto door are all 400,
  never reinterpreted. Nothing touches `Signal`.
- **Read model:** `services/forex_analysis.py` — `metal_analysis.view` with
  two more sections: **PAIR PROFILE** (class, base / quote, pip, the profile
  the EA applies to itself) and **CURRENCY STRENGTH** (each currency against
  the basket in ATR units as the EA read it from its broker's USD majors, the
  base − quote difference, the grade it votes with, the basket). The EA's
  numbers, repeated; the platform ranks nothing by them and holds no bias.
- **All three boards:** eight new sections, every row the EA's own word,
  UNKNOWN on an EA that did not send the key: **CLOCK** (AUTO / MANUAL, the
  broker offset and DST the EA found, its NY / London / Asia / rollover
  minutes as server times), **H4 / H1 CONTEXT + STRUCTURE (BOS / CHoCH)**
  (context, confirmed structure and the latest break per timeframe, plus the
  M5 break), **WITNESSES** (DXY / bond / oil / gold / BTC lead with the M15
  NRTR direction the EA read; an empty symbol or direction is repeated as
  "votes nothing", never filled), **MACRO VOTE** (the EA's vote per direction
  with its voter string, whether it enforces it and at what level), **NEWS
  GUARD** (CLEAR / GUARD / UNKNOWN / OFF / N/A, the EA's text, the calendar
  read time, the window, and up to 12 events with importance, top tier and
  impact word), **SESSION / WEEK** (session now, home sessions and tilt where
  the EA has them, rollover, week edge, day of week, the EA's clock text),
  **SMART EXIT** (the EA's management inputs and its last action),
  **PORTFOLIO** (positions across charts / max; same-currency exposure on
  forex). Rows a class does not have (home session, tilt, exposure on a
  metal) are absent, not UNKNOWN.
- **Page:** `/forex` (nav: MARKETS → 💱 Forex Analysis), tabs for the seven
  USD majors always, then every cross or exotic that has reported;
  `dash/metal.html` is ONE template for the three boards. Swing cards link
  each asset to its own board. An unknown `?symbol=` falls back to EURUSD and
  is never echoed.
- **Boundary, tested (`tests/test_forex_analysis_5115.py`, 6 tests):** the
  door stores under the pair and the three doors refuse each other; the page
  shows the EA's layer with provenance and UNKNOWN for a silent pair; the
  metal and crypto boards carry the layer and an old EA reads UNKNOWN; swing
  cards carry a pair with its board link; no decider imports the module, the
  module imports no network and names no macro word; nav, changelog and
  version. `metal_analysis` keeps its constant list (no new number: a
  display section is not a threshold).

## 5.114 — COT: one reader for one figure; the ratio leaves the card; HEDGERS names the measured side

**No schema change.** Deploy: `cd /srv/brotherbot && git pull && docker compose up -d --build app` → `/readyz` reads 5.114.

Shyam's review of the 5.113 gold card, 2026-10-03: the design is approved,
the three labels (NET LONG · REDUCING · MID-RANGE) and the guardrail
sentence stay. Two corrections:
- **`producer/merchant UNKNOWN` on the quick read and the one-line card,
  while the table on the same page read −21,263.** Root cause, not a wording
  bug: the first live pull (5.111) stored the producer/merchant columns as
  NULL (the key spelling fixed in 5.112), the store is append-only per week,
  so the 5.112 re-pull counted those 156 weeks as duplicates and filled
  nothing. The table reads the verbatim raw row (`categories_of`); the
  sentences and `line()` read the column. Two readers of one fact — the
  HANDOFF law ("one word carrying two facts is the fault to hunt"), seen
  again. Every figure (OI, both speculative and both commercial legs) now
  comes through `_figure`: the raw row first, through every key spelling,
  the stored column as the fallback for a row with no raw. No re-pull and
  no backfill needed; the page corrects itself on deploy.
- **HEDGERS says the measured side with its number:** `producer/merchant
  NET SHORT −21,263`. NET SHORT is what the hedgers hold — a position, never
  a word about where price goes; the same `_side` vocabulary as POSITION.
- **The `11.6x more longs than shorts` ratio left the POSITION sentence.**
  True arithmetic (131,711 / 11,393), but it reads more dramatic than the
  net and the percentile it duplicates. The sentence keeps the net and both
  legs: `NET LONG +120,318 contracts (131,711 long vs 11,393 short)`.
- Unchanged: QUICK READ `NET LONG · REDUCING · MID-RANGE`, SIGNAL STATUS
  NONE, ALIGNMENT CONTRIBUTION 0, the closing sentence that none of the
  words is bullish, bearish, risk-on, a buy or a sell.
- **Tests:** rows stored with NULL commercial columns and a raw row in the
  live spelling render `NET SHORT -21,263` on the sentence, the one-line
  card and the table alike; the column still answers for a row with no
  raw; the ratio phrase is absent; no direction word on the card.

## 5.113 — COT QUICK READ: the same numbers as four plain sentences, descriptive words only

**No schema change.** Deploy: `cd /srv/brotherbot && git pull && docker compose up -d --build app` → `/readyz` reads 5.113.

Shyam, 2026-10-03, reading the first full gold table: "maybe need one card for
human easy quick review from this data so do not need to read all small
data." Built — with the vocabulary he fixed an hour earlier: no bullish,
bearish, risk-on, buy or sell. Each sentence is a fact with its number and a
band word that is arithmetic on the stored distribution:
- **POSITION** — `managed money is NET LONG +120,318 contracts (131,711 long
  vs 11,393 short, 11.6x more longs than shorts)`.
- **TREND** — `REDUCING for 5 weeks (−24,429 over the streak)` / `BUILDING` /
  `ADDED` or `TRIMMED THIS WEEK` / `STEADY`, from consecutive weeks of the net
  moving the same way (a streak from 2 weeks).
- **CONTEXT** — `MID-RANGE — the net is at the 38th percentile of 156 stored
  weeks`; at or above the 90th is EXTREME HIGH, at or below the 10th EXTREME
  LOW, 75 / 25 UPPER / LOWER; under 20 stored weeks the band is not stated.
  The sentence says the band is arithmetic on the distribution, not a
  forecast.
- **HEDGERS** — `producer/merchant net short −21,263 · open interest 406,456
  (−6,344 w/w)`.
- The card ends with what the words are not; SIGNAL STATUS stays NONE and the
  alignment contribution 0. The swing-lane card line carries the three band
  words (`QUICK READ NET LONG · REDUCING · MID-RANGE`). The full table stays
  below for the reader who wants every category.
- **Tests:** the band boundaries and the too-few case, the streak arithmetic,
  the four sentences on 24 seeded weeks, no direction word anywhere in the
  card, the page carries it.

## 5.112 — COT: the CFTC's own categories, both key spellings, the full record per week, the pull state from the database

**No schema change.** Deploy: `cd /srv/brotherbot && git pull && docker compose up -d --build app` → `/readyz` reads 5.112.

The first live pull (5.111, 2026-10-03) stored 156 weeks of COMEX gold and
showed two faults on the page: producer/merchant read UNKNOWN, and PULL
STATE read "no pull attempted yet" beside rows the pull had just stored.
- **Producer/merchant was UNKNOWN because the CFTC spells those columns
  without `_all`** (`prod_merc_positions_long`) while managed money carries it
  (`m_money_positions_long_all`). Every category now has both spellings as
  candidates; the first present wins; absent stays UNKNOWN, never invented.
- **The CFTC's own categories are preserved, as named, from the verbatim
  row:** Disaggregated — producer/merchant · swap dealers · managed money ·
  other reportables · nonreportable; TFF — dealer/intermediary · asset
  manager/institutional · leveraged funds · other reportables · nonreportable.
  Each with long · short · NET = LONG − SHORT · CHANGE = net − previous net
  (from our stored weeks). Nothing merged.
- **The record per week is the one Shyam listed:** instrument / contract ·
  report date · publication (scheduled: CFTC Friday 15:30 ET, labelled as
  derived) · trader category · long · short · net · w/w net change · open
  interest · historical percentile (speculative net over the stored weeks,
  n first) · source dataset (id) · source URL · ingestion timestamp · report
  age. On the page, per instrument: **DATA STATUS = FRESH REPORT · MARKET AGE
  = N DAYS · SIGNAL STATUS = NONE · ALIGNMENT CONTRIBUTION = 0.** The card
  line says the same, every time, and ends "descriptive only, never a
  direction".
- **PULL STATE is read from the pull record** (`webhook_logs`, endpoint
  `/cot/pull`) rather than one worker's memory — the app runs several
  workers, and the one that rendered the page was not the one that pulled.
- **Tests:** categories from the verbatim row with the live spellings; the
  absent category UNKNOWN; scheduled publication, ingestion, age; the three
  statuses and the zero on the page and the line; the pull state surviving a
  fresh worker.

## 5.111 — the COT pull explains itself and needs no hand: your dataset ids first, fallbacks, visible pull state, one-click pull

**No schema change.** Deploy: `cd /srv/brotherbot && git pull && docker compose up -d --build app` → `/readyz` reads 5.111
→ `/external` → the PULL STATE line (admins: the "Pull from the CFTC now" button) says what the CFTC answered.

Shyam, after deploying 5.110 to an empty panel: "so I do not need anything to
do … SignalMesh collects this information automatically. I do not want to put
manually anything." The panel was empty and silent about why — the one thing
an evidence surface must never be.
- **Dataset ids:** Shyam's official endpoints first (`kh3c-gbw2` Disaggregated,
  `gqe7-ih5q` TFF), the futures-only twins second (`72hh-3qpy`, `gpe5-46if`);
  whichever answers with rows is used and recorded.
- **Three query strategies per market, in order:** `starts_with` on the market
  name → `upper(...) like` → the newest rows unfiltered, filtered here, with the
  market names SEEN that contain the keyword written into the diagnostic — so a
  naming mismatch reads as `no market named like 'GOLD - COMMODITY EXCHANGE'
  among 3000 rows (seen: …)` instead of nothing.
- **PULL STATE always on the page:** last pull (time, trigger), fetched /
  matched / stored / duplicate, failures and parser notes, the next due time,
  the ids in order, and a fold-out with every attempt (id, instrument,
  strategy, HTTP status, rows, matched, names seen, error). An empty panel now
  says why it is empty.
- **One click for admins:** `POST /external/cot/pull` runs the same pull
  synchronously and shows the result; the sweeper keeps doing it every 12 h.
  The paste form stays as the last resort only.
- **Tests:** the id fallback and strategy order with every attempt on record; a
  dead host as words, never an exception; the pull state on the page and the
  admin pull (403 for a user).

## 5.110 — KOG retired by decision; COT is the positioning page: category rows, percentile context, swing lane only

**No schema change.** Deploy: `cd /srv/brotherbot && git pull && docker compose up -d --build app` → `/readyz` reads 5.110
(5.109's `cot_reports` table is created on the same restart if this is the first deploy since).

Shyam, 2026-10-03: "remove/disable KOG coverage rather than trying to ingest an
unclear external opinion source … COT, keep it strictly as measured positioning
evidence, not a trading signal … it should influence the macro/background lane,
not your 5M/15M entry timing."
- **KOG retired.** The "KOG external view" row is gone from the alignment card
  and its CURRENT EVIDENCE block, the desk no longer renders the external card,
  the typed-view door (`/external/post`, v5.108) is removed, and the nav entry
  is now 📊 Positioning (COT). The `external_reports` table and the bot-side
  door `/webhooks/brain/external` stay as a record (append-only contract) and
  count for nothing; `/external` shows them in a collapsed archive labelled
  RETIRED with the date and the reason. The "WHO KOG IS" open item is closed by
  this decision.
- **COT records what was asked for, per instrument and week:** report date ·
  trader category (speculative: managed money / leveraged funds; commercial:
  producer-merchant / asset manager) · long · short · net · change in net ·
  open interest · the speculative net's **percentile over the stored weeks**
  (n said first; under 20 weeks labelled "too few weeks to lean on") · source
  link and ingest. The pull now asks the CFTC per tracked market with ~5 years
  of history, so the percentile has a base after the first pull.
- **Background lane only.** The COT line appears on the alignment card's
  CURRENT EVIDENCE block for the **swing** lane; on scalp / intraday / session
  the card says `COT positioning: weekly background evidence — read on the
  swing lane, not an entry-timing input` rather than staying silent. It is
  never a counted source and the module holds no direction word (tested).
  COT → positioning context → background layer. Never COT → BUY/SELL → order.
- **Tests:** the alignment, external-ingest and ledger tests now assert the
  retirement (no external row on any lane, no desk card, the typed door gone);
  `test_cot_5109` covers the categories, the percentile label, the swing-only
  line and the page columns.

## 5.109 — 📊 CFTC Commitments of Traders on the external page: positioning as DATA, never a view

**NEW TABLE `cot_reports`** (id, dataset, instrument, market_name, contract_code,
report_date, open_interest, spec_long, spec_short, comm_long, comm_short,
spec_class, comm_class, source_url, ingest, fetched_at, raw JSON, rule; unique
(dataset, contract_code, report_date); indexes on dataset, instrument,
report_date). `init_db` creates it on restart; no ALTER on any existing table.
Deploy: backup → `git pull` → `docker compose up -d --build app` → `/readyz`
reads 5.109 → `/external` shows the COT panel (UNKNOWN until the first pull or
a pasted row).

Shyam, 2026-10-03: "kog report should come from the COT Report (Commitment of
Traders), published weekly by the CFTC … the Disaggregated Report … COMEX Gold
or Silver." Built as DATA beside the external views, with the law that keeps
every other external input out of CURRENT BIAS applied to it:
- **Read model + pull:** `services/cot.py` (rule `cot-v1`). Two CFTC public
  datasets (Socrata): the Disaggregated futures-only report for COMEX GOLD and
  SILVER (managed money vs producer/merchant) and the Traders in Financial
  Futures report for CME BITCOIN and ETHER (leveraged funds vs asset manager;
  micro contracts excluded). Per week and contract: open interest, the
  speculative and commercial long/short, the API row verbatim, the URL.
  Week-on-week changes are computed from OUR stored rows, never read from
  the API's change column alone. The sweeper asks every 12 h, never
  overlapping, `cot_pull_in_app` is the off switch; every pull writes a
  WebhookLog row (`/cot/pull`) with counts, failures and parser notes.
- **Field names are the CFTC's as documented and UNVERIFIED from the build
  box** (its network policy refuses cftc.gov). The parser reads each figure
  from a candidate-key list and NAMES the keys it cannot find on the page and
  in the pull log; a figure not found is UNKNOWN, never 0. The first live
  pull on the server tells the truth about the names.
- **Page:** `/external` carries a COT panel per instrument — freshness
  (FRESH ≤ 10 days from the Tuesday; STALE = a Friday release was missed;
  UNKNOWN = nothing stored), the last 8 weeks (as-of, OI, speculative net and
  w/w, commercial net, ingest), the CFTC market and contract names, a link to
  cftc.gov. Label on the panel: POSITIONING DATA — NOT A VIEW, NOT A DIRECTION.
  Admin: paste the API's JSON rows by hand (same parser, same store,
  `ingest = typed by user <id>`) for when the server cannot reach cftc.gov.
- **Alignment card:** the CURRENT EVIDENCE block gains one line per tracked
  instrument — `COT GOLD as of 2026-09-30 (FRESH): managed money net +140,000
  (+12,000 w/w) · producer/merchant net -160,000 · OI 450,000 (+10,000 w/w) ·
  positioning is DATA, not a direction`. It is never a counted source: "net
  long = bullish" and "record long = reversal" are conventions nobody has
  measured on this system's data (Evidence Law), so no direction word exists
  in the module (tested).
- **Also in this release:** the macro-pressure row's ABSENT scan reads v7 rows
  only (a v18 row for the symbol is not "a v7 row scanned") and, when the
  newest v7 stamp is ahead of the platform clock, says `stamped 3.0h IN THE
  FUTURE — a clock fault on the sender's stamp`, never a negative age. Seen
  live on the ETH card after 5.108 (`newest -3.0h ago`): a sender stamps in
  broker time and calls it UTC — A CLOCK NEEDS TWO WITNESSES; recorded in
  OPEN_ITEMS for the bot side.
- **Tests** (`tests/test_cot_5109.py`, 6): parser (documented keys, contract
  filter, missing keys named, None never 0); pull (append-only per week, w/w
  from our rows, failures recorded, freshness, the line, the board); the page
  and the card (numbers only, no direction word, admin paste, 403 for a user);
  cadence and off switch; the v7-only scan and the future-stamp wording; the
  module's boundary.

## 5.108 — the three rows that read UNKNOWN forever now say WHY, in numbers; a human can type an external view

**No schema change.** Deploy: `cd /srv/brotherbot && git pull && docker compose up -d --build app` → `/readyz` reads 5.108.

Shyam, 2026-10-03, reading the BTC alignment card: "this 3 line all time
unknown … so you need to update this 3 data." Findings first: all three were
UNKNOWN for a reason the card did not state, and none of them can be filled
by typing a direction. What changed is that each row now carries its reason
as numbers, and the one row that is legitimately a human's to fill has a
door for the human.
- **news direction (validated)** — UNKNOWN because `VALIDATED_DIRECTIONS` is
  empty on purpose (a test keeps it so until a measured out-of-sample
  population exists). The instrument that measures that population already
  runs: the EVENT REACTION recorder (`reaction-v1`). New read model
  `services/direction_evidence.py` (rule `direction-ledger-v1`) COUNTS its
  graded rows per event family for the asset, splits each family by time
  into the first 80 % (search) and the newest 20 % (holdout, Quant Lab law),
  and reports n against the floors (20 to believe, ~100 to judge). The row
  now reads `NOT VALIDATED · n=0 · measured n=7 (floor 20)` with
  `measured so far: n=7 graded reactions (CPI 7) … holdout cells: CPI 1`.
  The ledger outputs no direction and never writes the registry; promotion
  stays a human act, in code and in a test, with the population named.
- **macro pressure (v7 news-evidence-v1)** — ABSENT now names WHICH absence:
  `no v7 decision rows for BTC at all`, or `N v7 rows scanned, newest X h
  ago, none carries news_evidence — the bot box runs a v7 without the organ,
  or its decisions predate it`. The v7 repo carries the organ since
  2026-09-22 (`filters/news_evidence_v1.py`, sent in `v7_decision.news_evidence`);
  whether the BOX runs that build is the bot side's to confirm
  (`grep -c news_evidence logs/decisions.jsonl` on the box).
- **KOG external view** — NO COVERAGE because nobody posts: who KOG is stays
  an open decision, and the platform fetches nothing. New `POST /external/post`
  (admin only, a form at the foot of `/external`): a human types an author's
  view — instrument, horizon, stated bias, the AUTHOR's published time, title,
  summary, levels, link. Same store, same horizon-relative freshness, same
  lane rule on the alignment; `ingest_note` records who typed it and when,
  and that `published_at` is the author's timestamp as typed. No timestamp or
  no instrument = skipped, never guessed; a re-post is a duplicate. EXTERNAL
  EVIDENCE, never an order.
- **Tests** (`tests/test_direction_ledger_5108.py`, 4): the ledger's counts,
  split and floors with no direction field and the registry untouched; the
  two alignment rows' wording on seeded rows and on a v7 row without the
  organ; the admin poster (provenance, levels, counted for the right lane,
  duplicate, skipped, 403 for a user, form only for admins); the module's
  import boundary.

## 5.107 — 🪙 CRYPTO ANALYSIS: the NRTR crypto EA as a DEMO data witness, one tab per coin

**No schema change.** Deploy: backup → `cd /srv/brotherbot && git pull && docker compose up -d --build app`
→ `/readyz` 200 → `curl -X POST …/webhooks/crypto/telemetry` with the secret answers
`{"ok": true, "stored": 1, "symbol": "BTC", …}` → `/crypto` shows DATA: FRESH on the BTC tab.

Shyam, 2026-10-03, after the metal page went live: "you need to make another
4 page for BTC, ETH, LTCUSD and any best altcoin". One page, every coin that
reports as a tab, on the metal page's read model — same boundary, same tests.
- **Door:** `POST /webhooks/crypto/telemetry` (X-Brain-Secret). Body: the
  crypto twin's snapshot — the metal body plus `asset_class: crypto` and
  `coin: BTC | ETH | LTC | ALT` (EA `NRTR_QML_CryptoScalper` 1.1.x). Stored
  VERBATIM in `metal_telemetry` under a canonical coin ticker (the EA's own
  `coin` word for the majors; for ALT the ticker spelled in the broker symbol:
  `#XRPUSD.c` → XRP, `SOLUSDT` → SOL) with rule `crypto-analysis-v1`. The two
  namespaces never meet: a GOLD body at the crypto door and a BTC body at the
  metal door are both 400, never reinterpreted; fiat and metal tickers are an
  explicit not-a-coin list. Nothing touches `Signal`.
- **Read model:** `services/crypto_analysis.py` — `metal_analysis.view` with
  one more section, **COIN PROFILE / BTC LEAD** (the class profile the EA
  applies to itself and its BTC-lead reading, shown as the EA's word; UNKNOWN
  on EA 1.1.2 which sent only `coin`). Freshness, the two clocks, the DEMO
  flag and retention are the metal functions, untouched.
- **Both boards:** a new section **VOLATILITY REGIME / SPIKE GUARD (EA 1.7+)**
  — the EA's ATR(M5)-against-its-24h-average class (DEAD / NORMAL /
  EXPANSION / EXTREME), the spike read (direction, size in ATR, x a normal
  hour, share given back) and whether the EA's own banner is an EXIT WARNING.
  UNKNOWN before EA 1.7 / 1.1. The platform repeats the EA's words and uses
  none of them.
- **Page:** `/crypto` (nav: MARKETS → 🪙 Crypto Analysis), tabs BTC · ETH ·
  LTC always, then every altcoin that has reported; `dash/metal.html` is now
  ONE template for both boards (`b.title / path / door / tabs`). An unknown
  `?symbol=` falls back to BTC and is never echoed.
- **Boundary, tested (`tests/test_crypto_analysis_5107.py`, 5 tests):** the
  door stores under the ticker and each door refuses the other; the page
  shows the EA's words with provenance and UNKNOWN for a silent coin; an old
  EA reads UNKNOWN in the regime rows; no decider imports the module, its
  readers are the allow-list, it names no macro input and no decider word;
  the nav and this entry carry the page. The metal boundary test's reader
  allow-list gains the one new reader, on purpose.
- **Sender:** `NRTR_QML_CryptoScalper` **1.1.3** adds (append-only) the
  profile and lead keys the COIN PROFILE section reads: `specialist`,
  `prof_risk`, `prof_buf`, `prof_imp`, `prof_spread_atr`, `prof_radar`,
  `lead_symbol`, `lead_dir`. On each crypto chart: `InpTelemetryUrl =
  https://app.signalmesh.dev/webhooks/crypto/telemetry`; the journal stays
  on `/webhooks/brain/signal`. The metal EA (1.7.2) is unchanged.
- **Not done here:** a separate `BB_CRYPTO_WEBHOOK_SECRET` (the EA still
  authenticates with the brain webhook secret — the open item from 5.105
  covers both doors).

## 5.106 — the NQ-EA journal lands on the mirror; a performance read model

**No schema change.** Deploy: `cd /srv/brotherbot && git pull && docker compose up -d --build app`.

The Gold/Silver EA (`NRTR_QML_MetalScalper`, repo `NRTR_BOSS_LearningPanel.mq5`)
now journals every plan event — armed, placed, rejected, filled, tp1, sl,
false_break, expired, cancelled, replaced, closed_by_ea, scalp_open — as one
JSON object to `/webhooks/brain/signal` under `system: "NQ-EA"` with a stable
`signal_id` per plan. Nothing changed on the ingest side: the endpoint already
keeps the raw payload verbatim, dedupes by `signal_id` and writes the status
timeline. The EA never says `approved`, so no Telegram fan-out is triggered.

- `app/services/ea_performance.py` — the matrix: per plan kind (and per
  symbol, per account mode) armed · placed · filled · win · loss · false
  break · no fill · running · win % over closed fills · fill % · avg RR ·
  Evidence Law label. Outcomes are the EA's own words, never re-derived from
  prices; nothing ranks kinds.
- `GET /api/v1/ea/performance?days=&symbol=` (API key, read scope).
- `docs/EA_EVENTS.md` — the append-only field contract and the brief for
  the EA Performance page (matrix, filters, per-plan drawer, session
  heatmap, R curve, and what the page must never do).

`tests/test_ea_performance_5106.py` — 4 tests: one row per plan with its
timeline and no Telegram stage; the matrix counts by kind with the evidence
label; the key is required; kind and label units.
## 5.105 — 🥇 METAL ANALYSIS: the NRTR Gold/Silver EA as a DEMO data witness

Shyam, 2026-09-30: "make one new page to show the NRTR data, only metal,
so I can see it from the app and next we can analyse … this data only
for analysis, not another trade signal." Built as a read-only evidence
surface, with the hard boundary enforced in tests rather than promised.
- **Door:** `POST /webhooks/metal/telemetry` (X-Brain-Secret, the same
  header the EA's journal already uses). Body: the EA's snapshot
  (`system: NQ-EA, kind: telemetry, mode: ANALYSIS_ONLY`, symbol, metal,
  account_mode, two clocks, candles with EA-clock ages, m15 / m5 / m1,
  observed state, scalp row, radar, NY, plan rows, account view, record).
  Stored VERBATIM under the platform's receipt clock; unknown keys pass
  through; the receiver reports what it kept (symbol, account mode, clock
  skew, rows pruned). A body whose mode is not ANALYSIS_ONLY, whose kind
  is not telemetry or whose symbol is not a metal is refused (400), never
  reinterpreted. Nothing touches `Signal`.
- **Read model:** `services/metal_analysis.py` (rule `metal-analysis-v1`):
  FRESH / STALE / UNKNOWN on the platform's clock (3 heartbeats, floor
  180 s); the EA's own `fresh: false` makes it STALE with the EA's reason
  even when the snapshot is seconds old; no snapshot = UNKNOWN in every
  row — never a direction, never neutral. Two clock witnesses (EA GMT vs
  receipt) — skew is said, never corrected; bar stamps stay raw server
  stamps, labelled. A REAL-account snapshot is kept and flagged in red.
- **Page:** `/metal` (nav: MARKETS → 🥇 Metal Analysis), tabs
  [XAUUSD · GOLD] [XAGUSD · SILVER], the identity/quality block first
  (SOURCE · MODE · SIGNAL · DATA · LAST UPDATE · AGE), then M15 CONTEXT ·
  M5 REGIME / STRUCTURE · M1 TRIGGER / FORECAST · ATR / CANDLE STATE ·
  OBSERVED EA STATE · DEMO EA / MT5 STATUS · EA RECORD · OBSERVED EA PLAN
  (every row `OBSERVED FROM DEMO EA`) · RAW TELEMETRY fold-out. Every
  page carries `ANALYSIS ONLY — DEMO — NOT A TRADE SIGNAL`.
- **Boundary, tested (`tests/test_metal_analysis_5105.py`):** no decider
  (desk, verdict, structural panel, live opps, decision chain, alignment,
  bias card, combined context, session cards, behaviour, scalp watch,
  sweeper, collector, bridge, planner, api_v1, trading, session center …)
  imports the module or the table; the readers are an explicit allow-list
  over the whole `app/` tree; the module imports no network or decider and
  names no macro input; its constants are an explicit list (no threshold
  of the platform's lives there); the strongest BULLISH snapshot changes
  CURRENT BIAS, the alignment's sources and the lane chain not at all,
  with opposite macro context on both sides; stale / missing / partial
  snapshots stay STALE / UNKNOWN; the page renders with telemetry absent.
- **Sender:** NRTR_QML_MetalScalper **1.6.0** (repo
  `NRTR_BOSS_LearningPanel.mq5`): `InpTelemetryUrl`, `InpTelemetrySec`
  (60), `InpTelemetryDemoOnly` (on: a REAL account never sends). Runs
  after `NqTrade`, no queue, a failed POST is a Print. Deployment: a
  separate DEMO MT5 on the Windows box, Algo Trading OFF — a witness.
- **Migration note:** NEW TABLE `metal_telemetry` (id, symbol,
  broker_symbol, source, ea_version, account_mode, mode, received_at,
  ts_server, ts_gmt, ea_fresh, payload JSON, rule; indexes on symbol and
  received_at). `init_db` creates it on restart; no ALTER on any existing
  table. Deploy: backup → `docker compose up -d --build` → `/readyz` 200
  → `curl -X POST …/webhooks/metal/telemetry` with the secret answers
  `{"ok": true, "stored": 1, …}` → `/metal` shows DATA: FRESH.
- **Real money: NO GO, and not this page's call.** There is no automatic
  path from DEMO to REAL. The page exists so the evidence can be read;
  the decision is a separate, human review after enough observations
  (see OPEN_ITEMS).

## 5.104 — every Trade Desk lane carries its DECISION CHAIN

Shyam, 2026-09-24: "every desk lane must show exactly what counted toward
its verdict and what was only context." `services/decision_chain.py`
(rule `decision-chain-v1`) reads what each lane already computed and
names it; the router attaches it to the four lanes (⚡ Scalp 15m,
🟩 Intraday auto, 🕐 Session 1h, 🟪 Swing 4h); the desk renders it under
each lane as a fold-out.
- COUNTED, eight lines in gate order: candles/close/ATR with the feed
  state · structure and the lane's decision · behaviour + entry model
  (the 15m read shared by the asset, and whether its row is this lane's
  pullback row — frozen engines, no change) · council bias + age ·
  calendar news risk · MT5 exposure, stated honestly as NOT a gate in
  the lanes (the structural panel's side verdicts carry it) · the
  lane's verdict and gate with its own reasons and check count · the
  lane ENGINE's own evidence cell for the current behaviour.
- NOT COUNTED, seven lines: DXY · US10Y (council push) and US02Y (not
  read) · OIL · headline direction · war/geopolitics · macro event and
  effect · "validated relationships: NONE — UNKNOWN never flips a
  verdict".
- Nothing else changed: no gate added, no threshold moved, no engine, no
  executor path, no new source. Test: the same lane with opposite
  context yields identical structure and verdict lines, and the lane
  dict is untouched. No schema change.

## 5.103 — every session card carries its decision chain

Shyam, 2026-09-24: "is the card produced after considering news, DXY,
yields, OIL, macro — or are they only displayed as context?" The honest
answer, now printed on every card (Telegram and /live): COUNTED —
candles and freshness, 12-bar structure, the behaviour state and its
entry-model row, the council bias with its age, the calendar's news
RISK and event window, MT5 exposure, the verdict, the behaviour's own
evidence cell. CONTEXT, NOT COUNTED — DXY, US10Y (the council push; the
own 1d yield bars have no rule yet), US02Y (not read), OIL, headline
news direction, war/geopolitics, the macro event and its effect, and
"validated relationships: NONE on record". Nothing enters the gate
until a (relationship, asset) pair is validated on this platform's own
outcomes; UNKNOWN never flips a verdict. No schema change.

## 5.102 — session cards: one to three pending orders per session, sent once

Shyam, 2026-09-24: "set 2 or 3 cards, best asset, only NY then Asia then
London, so I do not need to read history. I just set the order and work
in the kebab. Only entry, SL, TP1, TP2 and the asset name."
- `services/session_cards.py` (rule `session-cards-v1`). WHEN: once per
  session per day, 30 minutes after the open on the exchange clock (New
  York 14:30 Warsaw in summer, London 09:30, Asia 02:30) — the first
  range has formed. WHICH ROW: the behaviour layer's own entry model
  (`MODEL_ROW`): breakout / momentum / compression → the STOP row,
  trending / range / sweep / reversal → the LIMIT row, anything else →
  no card. WHICH SIDE: verdict ALLOWED (v5.93) and the row's gate VALID
  with no warning. RANK: a behaviour cell at n ≥ 20 with negative
  expectancy is refused; then nearest entry first; at most three.
- Telegram "🎴 SIGNALMESH — {SESSION} CARDS": per card the asset, order
  type, entry, SL, TP1, TP2, Lots (real) or NOT SIZED, distance, model,
  evidence n. NO CARD is sent with the reasons — a missing card is a
  reading, never a silence. Event key `session_cards` appended to
  TELEGRAM_EVENTS and NOTIFICATION_TYPES (toggle on /telegram).
- The sweeper is the only sender (idempotent on a `system_settings` key
  per session and day); `/live` renders today's cards from that store
  at the top of the page and never computes or sends.
- Nothing is placed; the levels are the structural panel's. The card
  inherits every panel gate, including the exposure gate — while the
  robot's demo accounts count for exposure, a card can be withheld by a
  robot's order (the exposure switch decision, OPEN_ITEMS).
No schema change.

## 5.101 — sessions on the exchange clocks (session-clock-v2), the sensor's own clock

Shyam, 2026-09-24 15:26 Warsaw: "NY open 14:00, so this time is not
right." He was right. The platform ran a FIXED UTC session table (New
York 13:00–21:00) with no daylight saving, while Pine v18.12 — the
frozen sensor — runs Asia 09:00–18:00 Asia/Tokyo, London 08:00–17:00
Europe/London, New York 08:00–17:00 America/New_York with DST inside
the clock. Two clocks disagreeing for half the year, the same bug class
Pine's v18.5/v18.12 fixes closed. The page called New York "just
opened" 86 minutes after it had, and every summer TRANSITION, NY state
machine window and session tag was an hour late.
- `market_time.SESSION_CLOCKS` mirrors Pine; `session_of` reads the
  exchange clocks (later-opening session wins an overlap; the post-NY
  gap keeps the legacy ASIA label; `BB_SESSION_SHIFT_HOURS` still
  honoured). New `session_bounds(name, day)` and `session_start(now)`.
- `session_window.ny_window` (rule → `session-window-v2`) derives the
  window from the clock: 12:00–21:00 UTC in summer, 13:00–22:00 in
  winter; the pre-NY range moves with it. `mgmt` prints "08:00 New York
  time". `session_center.session_windows(day)` replaces the fixed tuple
  for the playbook, session character and transitions; `ai_analyst`
  session start reads the clock.
- EVIDENCE DISCONTINUITY, disclosed: lane observations before
  2026-09-24 carry session tags from the fixed table (summer rows an
  hour late for New York); rows from now on carry
  `context.session_rule = session-clock-v2`. Phase-2 cuts by session
  must split on that key. Nothing historical is rewritten.
- Tests: the clock in summer and winter at every boundary, the window
  test rewritten for EDT with a winter case, the NY state-machine tests
  made relative to the open. No schema change.

## 5.100 — OIL is tracked from the platform's own 4h bars (explicit decision)

Shyam, 2026-09-24: "OIL tracking: YES. Use the existing 4H HH/HL / LH/LL
structure read, same freshness gate, context-only until validated.
US02Y + US10Y poster: YES (bot side, daily Treasury par yields through
the candles door). Brent: NO for now. US20Y: NO for now."
- The combined card's OIL leg read NOT TRACKED while WTI candles had
  been stored since 15 Sep, because macro legs were read only from
  council bias rows and no council row exists for OIL. `_oil_market`
  (rule `oil-structure-v1`) now reuses the desk's swing read (4h ·
  40-bar window, swing-v1): HH/HL → BULLISH, LH/LL → BEARISH, other →
  MIXED; no bars → NOT TRACKED; newest bar past the lane's freshness →
  STALE/UNKNOWN; no swings in the window → UNKNOWN, said so. No new
  threshold, no new engine.
- Still context: OIL is never counted toward alignment until its effect
  is validated on this platform's own evidence (VALIDATED_DIRECTIONS is
  empty). Tests: direction from a zigzag LH/LL fixture, STALE on aged
  bars, never in `counted`.
- Yields poster, Brent and the 20-year are recorded in OPEN_ITEMS with
  the decisions as stated. No schema change.

## 5.99 — the security pass as one script on the box

Shyam, 2026-09-24: finish every remaining item, mark DONE only after a
real verification, nothing that needs a credential in chat. The platform
session cannot reach the boxes, so every platform-side item became one
paste with its verification built in: `scripts/security_pass.py`.
- `status` — read-only: every MT5 account's heartbeat age, every
  reporter's `service_version` and file sha (12 hex) and heartbeat age,
  every active API key with its last use, the brain-secret fingerprint
  (sha256[:12], never the value), whether the two dev defaults are live,
  and the cookie flag. This is the line that says "reporter-1.9.0 is
  running" or does not.
- `g1` / `g1 --fix` — the seeded default passwords: read, and rotate
  only those still at the default; the new password is printed once to
  the operator's terminal and audited as `password_rotated`.
- `fingerprint` — the platform half of B7's two-box comparison.
- `keys issue` / `keys revoke-old` — a new WRITE key per user who holds
  one (printed once), then the old write keys revoked ONLY where the
  new key has been used in the last 15 minutes: no reporter is ever
  cut off before it has spoken on its new key.
Unchanged by explicit instruction: KOG architecture and protections
(NO COVERAGE stands), monthly outlook grading, strategy, planner /
council / executor boundaries. No schema change.

## 5.98 — a contract size is witnessed, never remembered; the platform security pass

From the bot session's relay (brother-developer 7ffaa7f, 2026-09-23):
the broker's own symbol specification, read from an ICMarketsEU-Demo
terminal, says XAGUSD contract size **1000**. The platform's Lots (real)
row carried SILVER **5000** from a constant in code — a five-times lot
error waiting for the first real order. The rule that follows, enforced:

- **Table `instrument_specs`** (`services/instrument_specs.py`, rule
  `instrument-spec-v1`): one row per (canonical symbol, MT5 server) —
  contract size, lot floor and step, digits, profit currency, and WHO
  witnessed it WHEN. Two writers, both named in `source`: the MT5
  reporter (1.9.0) pushes `symbol_info` for every candle symbol on the
  account heartbeat (append-only optional key `specs` + `server`; an
  older reporter sends neither and changes nothing); a human-relayed
  probe is recorded by `python -m scripts.instrument_specs record` with
  its source spelled out.
- **Lots (real)** is sized from the row: risk ÷ (stop points × contract
  size × USD per profit-currency unit), rounded DOWN to the broker's lot
  step, refused below the minimum lot ("0.5 lot would risk 60.00" — the
  minimum would risk MORE than the setting; refuse more, never less).
  USDJPY converts at its own price and says so; any other non-USD profit
  currency is refused, not guessed. A symbol with no row is NOT SIZED.
  The note beside the row names the contract, the server, the witness
  date and source, the lot floor/step and the risk budget.
- The hard-coded contract map is gone; the panel takes `spec=`.
- **Session cookie is `Secure`** by default (`BB_COOKIE_SECURE`, tests
  set it false for http://testserver) — the platform security pass's
  one code finding, fixed in the same commit.
- **docs/SECURITY_PASS_PLATFORM_2026-09-23.md** — the platform-side
  equivalent of the bot's pass, NOT SIGNED: verdicts PASS / FAIL /
  UNKNOWN / NOT TESTED per item, with the box pastes that turn each
  UNKNOWN into a verdict.
- Reporter 1.9.0: `instrument_specs()` + `server` on the account
  heartbeat; identity test pins the version.

**Schema (migration note)**: new table `instrument_specs` — created by
`create_all` at restart; the schema guard names it if missing. No
column changes. Reporter upgrade on the Windows boxes is the bot side's
ceremony (backup → replace file → restart → `file_sha256` on the VPS
heartbeat matches the repo).

## 5.97 — the trade page renders three panels always, the rest on request

Shyam, 2026-09-23: "/live loading long time … maybe gold, silver and
usa100 keep how was and rest 6 you maybe setup combo box because
sometime time out page." Explicit user decision, done as asked:

- `PANEL_CORE = GOLD, SILVER, US100` render on every load. A select box
  adds ONE more asset (`?focus=US30`) or all of them (`?focus=all`,
  labelled slower). The minute refresh keeps the choice in the URL.
- The board above the panels (⚡ LIVE OPPORTUNITIES) still reads EVERY
  tracked asset — the count never shrinks because a panel is hidden.
- The page prints its own build time in the footer: total, the board
  stage across all assets, the panel stage with the panel count — and
  logs the same line (`live page: board … panels …`). The platform
  session cannot time the box from here; a slow number on the screen is
  a fact to report, not a guess. Ask for that line before assuming which
  stage is slow.
- The evidence read (`market_behaviour.evidence`) pulled up to 4,000
  JSON-bearing observations per asset per render, for a number that
  changes only when the collector evaluates a row. It is now cached on
  the newest evaluated observation id — one indexed max(id) query
  decides, exact, never a TTL. A row added or removed re-reads.
- GOLD/SILVER combined context was computed twice per load (scalp watch
  and page); the page reuses the scalp watch's read from the same build.

Also from the same message, the pipeline sketch (LIVE MARKET → SAFETY
GATES → MT5 STATE → STRUCTURE → HORIZON DISTANCE → BROKER ADJUSTMENT →
NEWS → QUALITY GATES → PENDING PLAN → FILLED/CANCELLED/EXPIRED) is audited
stage by stage in OPEN_ITEMS: every stage exists except the two that need
XTB as a witness (bid/ask/spread; fill/cancel of the orders Shyam places),
and NEWS keeps UNKNOWN beside LOW/NORMAL/HIGH by the Freshness Law.
No schema change.

## 5.96 — a stale exposure record is not a position

Shyam's full /live paste: EURUSD, USDJPY and ETH read POSITION OPEN from
the V18-AI account whose heartbeat was 10,165 minutes old (seven days).
Iron Rule 5 applied to the exposure read: a row from a heartbeat older
than the fresh window is a RECORD, not a fact. It now reads UNKNOWN with
its age on the panel and on every side ("a stale record is not a
position — verify in MT5"), still blocks, and never says POSITION OPEN.
Relay to the bot side: the V18-AI account has not heartbeated for seven
days; its three recorded exposures need a human eye. No schema change.

## 5.95 — the current price on the panel header

Shyam: "you should add here current price." The header showed the 15m
close only, up to 30 minutes behind. It now leads with `now 4361.54 (1m ·
2 min · −1.56 vs close)` from the newest closed sub-15m bar when one is
stored, then the 15m close, ATR and feed state. No schema change.

## 5.94 — fuel policy is an ENERGY event; the diesel export ban was invisible

Shyam asked whether the bot understood "Trump says US export ban on
diesel fuel likely imminent". Run through the platform's own classifier
it read OTHER — no event class, no market, invisible on every card. The
ENERGY class now also matches refined-fuel and fuel-policy words (diesel,
gasoline, petrol, jet fuel, heating oil, natural gas, LNG, fuel
export/ban/crisis/shortage/price/supply, export ban/curb/limit, energy
export/crisis/shortage/price, strategic petroleum reserve) and maps
SILVER beside GOLD and OIL. As everywhere: the class names a CANDIDATE
event, the asset map is a labelled convention (CONTEXT), corroboration
is counted, and the direction for GOLD/SILVER stays UNKNOWN because
nothing is validated. Stored headlines are re-tagged with the existing
`reclassify` pass on the box. No schema change.

## 5.93 — which side, if any: SIDE VERDICTS and real lot sizes on the panel

Shyam works a shift and cannot watch candles; he placed both sides of the
GOLD panel on a real account at Pine's estimated lots. Two fixes.

- **Lots (real)** — the row that matters on a real account: risk% of the
  balance divided by (stop distance × contract value per point), GOLD 100
  per 1.00 move per lot and SILVER 5000 (standard CFD contracts, VERIFY in
  the MT5 symbol specification). 5.01 Pine-est lots on an 11.54 stop was a
  ~$5,780 risk; the real row reads 0.05. Pine's estimate stays as a small
  grey row. Symbols without a contract size on record say so.
- **SIDE VERDICTS** — a two-cell strip under the header, per direction:
  **AGAINST** (opposes the structure or the behaviour's direction — do not
  place), **BLOCKED** (with the market but a gate fails: stale, news, bias
  age, MT5 opposite/unknown, feed fault — wait), **ALREADY PLACED** (a
  same-direction pending exists), **ALLOWED** (every gate passes — you
  decide, size on the real row). Deterministic from the rows already on
  the panel; nothing new is inferred.
- No schema change.

## 5.92 — two witnesses on the panel: a stopped 15m series is named as a fault

Shyam's GOLD paste: 15m STALE 86 min while the LIVE 1m row read QUIET
with a bar 2 minutes old. Two feeds for one asset disagreeing is not a
market break — the 15m series stopped (reporter or ingest). The panel
header now says `⚠ FEED FAULT — 15m feed stale (86 min) while 1m bars
arrive (2 min) — the 15m series stopped … every level above is from the
old series`, under the BLOCKED line. The constitution's clock rule,
applied to display. No schema change.

## 5.91 — HTF LEVELS on the panel: the references an LLM asserts, measured

Shyam compared the panel with a Gemini and a GPT plan built on daily and
H1 supply/demand levels. The honest gap: the 12-bar scalp window cannot
see those levels, so the panel had nothing to say about 4383 or 4312.
Now every panel carries an HTF LEVELS row from stored closed bars — the
session lane's 1h·24 range, the swing lane's 4h·40 range (each with the
price's position and its structure word) and the prior closed day's
high/low — with the nearest level above and below price in 15m-ATR
units. References for the reader, never entries: the LIMIT rows still
use the 12-bar window only, and no level is asserted from a narrative.
No schema change. Test: `test_htf_levels_are_measured_references_with_distances`.

## 5.90 — the gate says how old the bias is

Shyam's 4350 paste: structure HH/HL, behaviour TRENDING (BULLISH), and
the BUY side still WATCH on "bias bearish" — a council word 10.9 h old.
The gate now says so: `bias bearish (council 10.9h old, valid ≤ 24h)`, so
the reader sees the age of the word that blocks a side, and the metals
bias-window decision in OPEN_ITEMS has its number beside it. Displacement
figures in the behaviour sentence are rounded. No schema change.

## 5.89 — the layer says what is FORMING, reads the fast feed, and one panel on both pages

Shyam's paste at 15:xx: GOLD read TRANSITION while price went 4315 → 4350
without a pullback, and "we have two signals — one on /live, another on
the desk".

- **FORMING and WHAT WOULD CHANGE IT.** A closed-bar behaviour is late by
  construction (a break needs two closes, a direct move four). The panel
  now says `BREAKOUT FORMING — 1 of 2 closes above 4341.87` or `DIRECT
  MOVE FORMING — 3 consecutive UP closes` the bar before the state flips,
  and lists every definition against its threshold with the current
  numbers (`BREAKOUT needs 2 … 0↑ / 0↓ so far · price 0.24 ATR below the
  high`). A reader sees the market approaching a state instead of a bare
  TRANSITION.
- **LIVE 1m / 5m fast read** (`market_behaviour.fast_read`): on the finest
  stored sub-15m feed, the last 15 minutes — move in 15m-ATR units, share
  of closes in the move's direction — reads `DIRECT MOVE IN PROGRESS
  (BULLISH)` at ≥ 0.75 ATR15 with ≥ 70 % agreeing closes, else QUIET; a
  feed with no closed bar in the window is STALE; **no 1m/5m stored reads
  NO SUB-15M FEED**, never quiet. It changes no state. The reporter's
  `BB_CANDLE_TFS` decides whether 1m exists (bot-side registry config).
- **One panel on both pages.** The desk now renders the SAME structural
  panel component for the chosen asset, labelled: the panel is Pine's box
  arithmetic (both sides, gate word) and is what you place; the lanes
  below it are the platform's engines (one side, gated, journaled) and
  are what the journal scores. Two instruments, one market, no second
  set of numbers.
- **Evidence split by alignment**: every asset × behaviour bucket now
  carries WITH-BIAS / AGAINST-BIAS / UNKNOWN cells with their own n, so
  the question in Shyam's complaint — do direct moves against the council
  bias pay? — is answered by measurement when the cells reach the floor.
- **The hierarchy, explicit** (Shyam, mid-deploy): a header line on every
  panel — `PROXIMITY: AT ZONE (SELL LMT · 0.14 ATR) · TRADE STATUS: BLOCKED ·
  BLOCK REASON: MT5 EXPOSURE CONFLICT (PENDING)` — so AT ZONE is read as
  a distance, never as "sell now". MT5 exposure now blocks BEFORE a valid
  setup is announced: "a valid setup exists but is BLOCKED until the
  exposure is verified".
- No schema change. Tests added to `test_market_behaviour_588.py` and
  `test_structural_panel_586.py`.

## 5.88 — MARKET BEHAVIOUR: a second evidence layer beside structure, and WHY NO TRADE

Shyam's architecture review (2026-09-22): "MIXED structure must not mean
the market has no usable information, and it must not be converted into
BUY/SELL to create trades." The honest audit answer first: before this
release SignalMesh did NOT understand market behaviour beyond textbook
structure. `market-state-v1` (v5.81) measured the VOLATILITY regime
(percentiles, impulse, rejection, extending) and `scanner.regime_of` only
restated the council bias as BULL/BEAR TREND or RANGE. Neither named a
breakout, a sweep, compression or a direct move, and neither reached the
combined context or any gate.

- **`services/market_behaviour.py`** (`behaviour-v1`) — deterministic, no
  LLM, from the same closed 15m bars: TRENDING · RANGE · BREAKOUT ·
  EXPANSION · COMPRESSION · LIQUIDITY SWEEP · REVERSAL · MOMENTUM / DIRECT
  MOVE · EVENT-DRIVEN · TRANSITION · UNKNOWN. Every state has a stated
  measurement (prior-range persistence, sweep wick with close back inside,
  consecutive closes × body ratio × displacement, market-state percentiles,
  rejected impulse, coil, session change, event window from the calendar
  and the geo feed) and a fixed priority. Direction is measured for the
  moving states and against the swept/rejected side; RANGE, COMPRESSION,
  TRANSITION and UNKNOWN have none. Every check is listed with HOLDS / no.
- **Entry models named, all DARK**: pullback/retest · breakout continuation
  · range rejection · liquidity sweep reversal · momentum continuation ·
  compression → expansion · event/expansion (wait). Each names its panel
  row and its rule; none is armed; the existing engines are untouched.
- **Evidence per asset × behaviour** (`market_behaviour.evidence`): the
  collector now tags every observation with the behaviour at decision
  time (`LaneObservation.context.behaviour`, append-only JSON, no schema
  change), so buckets are MEASURED from here on and never reconstructed.
  INSUFFICIENT n<20 · DEVELOPING 20–99 · JUDGEABLE ≥100; VALIDATED only
  when a second population agrees. Today every bucket reads INSUFFICIENT
  n=0, which is the truth. GOLD never borrows SILVER's numbers.
- **Combined context** counts a directional behaviour as a CURRENT
  RESPONSE fact and carries the word in the label: `BEARISH / EXPANSION`,
  `MIXED RANGE — NO EDGE`, `BEARISH BREAKOUT — WAIT FOR VALID ENTRY
  CONDITION`, `MIXED / EXPANSION` when the move opposes the bias. Never
  a BUY/SELL from MIXED structure.
- **WHY NO TRADE**, five situations that used to read as one WAIT: STALE
  DATA · EVENT RISK / MACRO PENDING · MT5 EXPOSURE CONFLICT · RANGE / NO
  EDGE · <behaviour> BUT ENTRY NOT YET VALID · STRUCTURE MIXED · NO VALID
  SETUP — on the desk card, on every panel, first in the scalp row.
- **Panel rows** under STRUCTURE: MARKET BEHAVIOUR · VOLATILITY REGIME ·
  SESSION REGIME · ENTRY MODEL → row · EVIDENCE STATUS (n, expectancy) ·
  WHY NO TRADE. Telegram scalp adds Behaviour · model · evidence.
- No schema change. Tests: `test_market_behaviour_588.py` — one synthetic
  series per behaviour, the priority, the three label examples, the five
  WHY NO TRADE classes, the calendar event window, the collector tag.

## 5.87 — the panel's review fixes: MT5 exposure per side, stop orders as full rows, R multiples

A reviewer's three asks before calling the trade page production-ready.

- **MT5 exposure detail** — the panel line says what MT5 holds (PENDING BUY
  4330.08 · 0.1 lots · account) and every side and every stop order carries
  its own MT5 word from the same read the live board uses: beside a BUY
  pending, SELL LMT and SELL STOP read OPPOSITE, BUY LMT and BUY STOP read
  PENDING EXISTS with the existing entry. Absence under a stale heartbeat
  is UNKNOWN.
- **Stop orders as full rows** — Trigger, Stop Loss, TP1, TP2, Lots (est),
  R:R (ladder), Distance, Gate, MT5, exactly like the limit sides; a price
  already beyond a trigger reads PRICE BEYOND TRIGGER. Ladder disclosed:
  stop 1.5 ATR, TP 1.0 / 1.8 ATR (0.67R / 1.2R).
- **R-multiple labels** on TP1 and TP2 for every order (R = |entry − SL|),
  and 1R on the stop loss. Shyam's 22 Sep GOLD paste is reproduced in the
  test (4343.20 / 4361.19 / 4330.68 / 4316.06 · lots 3.21 · 1:1.5 → TP1
  0.70R, TP2 1.51R).
- No schema change.

## 5.86 — the trade page: Pine's structural box re-read by the platform, and ONE combined market context

Shyam, with two screenshots of his Pine STRUCTURAL BRAIN: "I really want
something like this, not history, on this page. This page is for trade.
Mobile friendly." And the work order for a deterministic COMBINED MARKET
CONTEXT that combines structure + macro + news + war + production
evidence into one auditable state — "not an AI trading brain".

- **📐 STRUCTURAL PANEL** (`services/structural_panel.py`,
  `structural-panel-v1`) — Pine's v18.6 pending box transcribed: both
  sides of the lane's structural range as SELL LMT / BUY LMT with Entry,
  Stop Loss (1.5 ATR + 0.05 buffer), TP1 (half range, 0.10 ATR pull-in),
  TP2 (opposite edge), Lots (est: balance × risk% / |entry − SL|, Pine's
  $1-per-point assumption, labelled EST), R:R (ladder), Distance (price
  and ATR, desk vocabulary), Pine's own warnings (RANGE BROKEN · LIMIT
  BELOW/ABOVE MKT · FORMING under 1 ATR), and the STOP ORDERS triggers
  (edge ± pipZone) with the validated 1.5 / 1.0 / 1.8 ATR ladder. **Proven
  against the GOLD screenshot to the cent** (hi 4332.05 · lo 4320.0 · ATR
  10.44 reproduces every number on it). The platform adds one thing and
  keeps it apart: a GATE word per side (VALID / WATCH with the failing
  gate named) from the existing gates. Nothing here places or sends.
- **/live is the trade page now**: the count line with compact chips, the
  scalp watch, and one panel per tracked asset (GOLD, SILVER first),
  re-read every minute from the same build the board uses. One card per
  asset, three columns, no horizontal scroll — phone first.
- **/live/journal** holds the history: the full board, the setup journal
  and the news pipeline traces. Nav: ⚡ Live · 📜 Live Journal.
- **🧭 COMBINED MARKET CONTEXT** (`services/combined_context.py`,
  `combined-context-v1`) — one deterministic synthesis per asset from the
  read models that already exist (alignment-v1 rows, news-now-v1, the
  council's DXY / US10Y bias rows under the Freshness gate, the calendar
  card, market-state-v1, the MT5 heartbeat read). Four layers never mixed:
  FACT · CONTEXT (a stated convention — never counted) · VALIDATED EFFECT
  (this system's own evidence; empty today) · CURRENT RESPONSE. The rule:
  <2 counted facts → UNKNOWN; a READY plan opposed by a counted fact →
  CONFLICT; both directions → MIXED; else ALIGNED, with the qualifier
  "WITH UNKNOWN NEWS / WAR / MACRO EFFECT" whenever an active context is
  unvalidated. So "war" never becomes BUY GOLD and a hot CPI never becomes
  SELL GOLD; OIL is UNKNOWN because it is not tracked, not assumed. Shown
  as a card on the desk (state, ten fields, the WHY table with every
  input's layer, a plain COMBINED CONCLUSION), a compact column on the
  scalp table, a line on every structural panel for GOLD/SILVER, and in
  the scalp Telegram (Combined context · Structure · Macro · News · War ·
  DXY · US10Y · MT5 · CHECK MT5 / VERIFY BEFORE PLACING).
- **Audit**: `python -m scripts.combined_audit` prints thirteen cases
  INPUTS → COMBINED STATE → REASON (normal · CPI · PCE · FOMC · NFP · war
  headline · conflicting facts + macro · stale news · uncorroborated news ·
  validated relationship · UNKNOWN relationship · CONFLICT · stale bias);
  `tests/test_combined_context_586.py` asserts every one of them.
- No schema change. Tests: `test_structural_panel_586.py`,
  `test_combined_context_586.py`; the page tests moved to the split.

## 5.85 — the news verdict is split, so nothing is overclaimed

Shyam's wording correction (2026-09-22): "NEWS UNDERSTANDING: VERIFIED"
was too broad beside DIRECTION UNKNOWN · VALIDATED NO · n=0.

- **`news_trace` status block**, seven separate fields, each with its
  reason: NEWS PIPELINE (VERIFIED / NOT VERIFIED at STEP) · NEWS RELEVANCE
  (VERIFIED — mapped as CONTEXT/DIRECT / NOT MAPPED) · NEWS DIRECTION
  (UNKNOWN unless validated) · DIRECTION VALIDATION (YES/NO · n, with the
  Evidence Law: n<20 insufficient to believe, ~100 to judge) ·
  CORROBORATION (YES/NO · publishers) · IMPACT (severity / confidence,
  never the asset's move) · ASSET EFFECT (UNKNOWN unless validated; a
  stated convention in the asset map is context, not predictive
  intelligence). The word "understanding" is gone from the verdict, the
  card and the box script. The plain sentence under a verified chain
  reads: "I know what happened (CONFLICT) and which assets may be
  relevant (GOLD is mapped), but I do not yet have evidence proving the
  market-direction effect." A headline containing war / Iran / Houthi
  never becomes bullish or bearish anything.
- **Order-type flip named** (live board journal): when the planner's
  level lives on under a new order type (SELL LIMIT → SELL STOP because
  price crossed the entry), the dead row says so — "a pending SELL LIMIT
  there would have filled — see the new row" — instead of "levels moved".
  Seen on the box at 15:01 on GOLD.
- AI SILVER malformed-JSON behaviour unchanged: ERROR in the research
  journal, never WAIT, never on the executable board, never a scalp level.
- No schema change.

## 5.84 — GOLD + SILVER SCALP WATCH, and a news pipeline that shows where understanding stops

Shyam's work order (2026-09-22, after the first /live paste).

- **🟨 SCALP WATCH** (`services/scalp_watch.py`, `scalp-watch-v1`) — a
  second small table on `/live`, GOLD and SILVER only. One row per asset:
  the currently valid short-horizon setup and its SOURCE, first valid of
  🟦 PINE (production plan) → ⚡ the desk's own scalp lane (`tf_candidate`
  15m · 12-bar structure · scalp-v1, with the desk's gates: candles LIVE,
  news ≠ HIGH, no validated-bias conflict) → 🟩 BOT. AI never. Nothing is
  combined or voted. The GOLD **$10–$15 practical target scale** is a
  FILTER on the source's own TP1 (|TP1 − entry|), never a manufactured
  level: a $29 production target is refused as "not a scalp", a $6 target
  as "below the $10 practical scale — ATR makes it unrealistic". SILVER
  runs on its own ATR/structure with no dollar band. **NO VALID SCALP** is
  a row, with every source's own refusal. MT5 word on every valid row
  (POSITION OPEN · PENDING ORDER EXISTS · MT5 EXPOSURE — VERIFY · NO
  MATCHING EXPOSURE · MT5 UNKNOWN — VERIFY) from the same heartbeat read.
  Market state (market-state-v1) shown for context.
- **Telegram for scalps** through the ONE transition rule: a desk-lane
  winner is appended to the board's setups, so `reconcile` alerts it
  ("⚡ SIGNALMESH — GOLD SCALP CHECK": order, entry, SL, TP1/TP2, distance,
  state, structure, market state, news, scale, MT5 line, NOT AN AUTOMATIC
  ORDER). A PINE or BOT winner is alerted once by the board with a "Scalp
  watch" line — never twice. No SMS.
- **📰 NEWS PIPELINE** (`services/news_trace.py`, `news-trace-v1`) — one
  real headline per scalp asset traced FETCH → STORE → DEDUP → PUBLISHER
  → EVENT CLASS → GEOGRAPHY → ASSET MAP → EVENT IDENTITY → CORROBORATION →
  FRESHNESS → IMPACT → DIRECTION → VALIDATED, reading the stored row and
  the existing pure functions only. Verdict `NEWS UNDERSTANDING:
  VERIFIED` only when every mechanical step holds; otherwise `NOT
  VERIFIED — chain stops at STEP`, or `NO PULL YET`. The five claims
  (exists · relevant · same event · corroborated · validated direction)
  are answered separately; DIRECTION is UNKNOWN whatever the words say
  (VALIDATED_DIRECTIONS is empty). On `/live` under the scalp table, and
  `python -m scripts.news_trace GOLD` on the box.
- AI SILVER ERROR: unchanged by decision — a malformed round stays ERROR
  in the research journal, never reaches the board, never becomes a
  scalp level, never becomes WAIT.
- No schema change. Tests: `test_scalp_watch_584.py`, `test_news_trace_584.py`.

## 5.83 — Telegram knows the MT5 state, and the council's status is not the plan's gate

Shyam, after the first /live paste: "Telegram should know about MT5 state."

- **`live_opps.mt5_exposure`** — what MT5 already holds in each symbol,
  platform-wide, from the reporter's heartbeat rows (the ticket is the
  truth). Every board row carries an MT5 column and every message an MT5
  block: **POSITION OPEN** (same direction open) · **PENDING EXISTS**
  (same direction pending) · **OPPOSITE** (other side held) · **NONE**
  (fresh heartbeat, no rows) · **UNKNOWN** (no heartbeat within 10 min —
  absence of a ticket is not a fact). Rule `live-opps-v2`.
- **🟣 SIGNALMESH — POSITION OPEN** is a message class of its own: when
  the setup's direction is already open in MT5 the alert says the existing
  entry, the setup's entry, and "no new order action required unless
  separately verified" — never CHECK MT5. PENDING EXISTS / OPPOSITE /
  UNKNOWN add "Verify before placing another order."
- **Council status vs production plan**, said on the board: COUNCIL
  STATUS STALE is the council's status FEED, not a gate on the rows; a
  production setup passed its own gates (approved ≤12h, fresh candles,
  news, bias), and a stale council means the MEASURED BIAS may be stale
  and unused. Two facts, kept apart, so a current plan beside a stale
  council reads as what it is.
- Telegram settings page lists the ⚡ Live opportunity event toggle.
- No schema change. Tests: `test_mt5_exposure_rides_on_rows_and_messages`.

## 5.82 — ⚡ LIVE OPPORTUNITIES: the proximity layer, and Telegram that says "come and look"

Shyam's work order (2026-09-22): a page he can leave alone while working,
that tells him when a CURRENTLY VALID setup is close enough to the market
to prepare a pending order in MT5 — never a recommendation, never an order.

- **`services/live_opps.py`** (`live-opps-v1`) — a read model over the
  same DecisionSnapshot the Three-Lane page already builds (one build, one
  truth). For every tracked asset it asks each source "do you have a valid
  setup right now?" — 🟦 PINE is `planner.build_plan` verbatim (READY only),
  🟩 BOT is `autonomous_candidate` verbatim, 🟨 AI is the latest recorded
  round while it is ≤12h old and the structure it saw still holds — and
  measures the entry's distance from the last closed price with the desk's
  own `distance_note`, so the Trade Desk and this board can never disagree:
  ⚡ AT ZONE ≤ 0.25 ATR · 🟢 NEAR ≤ 1 · 🟡 APPROACHING ≤ 3 · 🔴 FAR.
  A level that price has traded THROUGH is not a pending setup and is
  removed with the reason. A source that stops producing the setup (expired
  plan, structure change, HIGH news, bias conflict, stale candles) removes
  it — the board lists the source's own reason instead. STALE candles put
  the asset under "STALE — NO LIVE OPPORTUNITY". No voting, no score across
  sources, no substitution of Bot/AI levels for the production plan.
- **`/live`** — the board on its own page, 60 s refresh, with the setup
  journal (every setup seen, alive or dead, what Telegram was told). The
  same board sits at the top of `/three-lane`. Nav: ⚡ Live Opportunities,
  and 🎯 Hit Check (`/hits` had no link — "do not see hit button").
- **Telegram transition rule** — `reconcile` runs from the sweeper and is
  the ONLY writer of `live_opp_states` and the ONLY sender; a page render
  never sends, so a refresh cannot duplicate an alert. Per setup key
  (symbol · source · order type · entry): APPROACHING→NEAR alerts,
  NEAR→AT ZONE alerts, AT ZONE→AT ZONE nothing, FAR→APPROACHING nothing;
  after an alert only an escalation rings again within 60 min. A setup
  that was alerted and then dies sends ONE "SETUP INVALIDATED" message
  with the reason, so an old Telegram can never be mistaken for a live
  one. Wording names the source class (🟦 PRODUCTION PLAN / 🟩 PAPER /
  🟨 RESEARCH) and says NOT an automatic order on every message.
- **Schema (migration note)**: new table `live_opp_states` — created by
  `create_all` at restart (the guard reports a missing table and says so;
  no ALTER). New Telegram event key `live_opportunity` (append-only; per-
  user toggle defaults ON) and notification type `live_opportunity`.
- Tests: `tests/test_live_opps_582.py` — states from the desk rule, levels
  update or disappear, Pine separate from Bot, AI validity, the full
  transition/cooldown/invalidation sequence, and both pages rendering
  twice with sending forbidden.

## 5.81 — MARKET STATE measured by the platform, and the news feeds pulled by the app

Shyam: "not only document — fix all those". Two fixes.

- **`services/market_state.py`** (`market-state-v1`) — the regime audit's
  build 1. On closed 15m bars against the asset's OWN trailing baseline
  (up to 60 days): ATR14/ATR100 ratio, last and 4-bar range, realised
  volatility (32-bar log returns), displacement over 8 and 20 bars in
  ATR, level penetration over 20 bars, rejection after an impulse,
  extending vs reverting — every number a PERCENTILE RANK of the
  baseline, disclosed. NORMAL (all below p80) · HIGH (any ≥ p80, or
  displacement ≥ p90) · EXTREME (range or displacement ≥ p97 with
  penetration ≥ 3 or a rejection — an impulse, "not a fresh trend until
  1h structure changes") · UNKNOWN (fewer than 200 bars, or stale on
  the market clock — with the reason). A 📶 card on the desk. **Never a
  gate, never a direction**: the planner is untouched; the state is a
  reading and a CUT.
- **The hit check is cut by it.** Every print carries the state on the
  bars BEFORE it and a LATE flag (entry within 1 ATR of an impulse
  extreme ≤ 8 bars old); cells `state NORMAL / HIGH / EXTREME / UNKNOWN`
  and `LATE` per family, on `/hits` and in the script text. Shyam's
  claim "a valid A/A+ after the move is late and vulnerable" is now
  falsifiable on this platform: when the LATE × family cell passes the
  floor, the evidence says whether it loses.
- **`services/news_pull.py`** — the geopolitical and crypto feeds are
  fetched by the app's own sweeper every 15 minutes, on a thread, using
  the same fetchers and the same `geo_news.store` as the scripts (one
  parser, one classifier), with a WebhookLog row per pull. INC-0014
  wiped the box crontab and the desk read "0 current · 6 stale" through
  a weekend of escalation; a wiped crontab can no longer silence the
  news. The scripts still work; a duplicate delivery is a duplicate.
  Off switch `BB_NEWS_PULL_IN_APP=false`.

Tests: `tests/test_market_state_581.py`, `tests/test_news_pull_581.py`.
No ALTER. No new route.

## 5.80 — a missing figure says why: MISSED is not NO ACTUAL

Shyam's `/macro` page: 27 of 29 indicators NO_FIGURE, every row carrying
a forecast and a previous, none an actual, dates back to 14 Aug. The
cause is on the bot box, INC-0014: the crontab was wiped, the hourly
calendar re-post is how an actual arrives, and the feed carries one
week — so a release that happened while the post was down can never be
filled in by itself. The page now says that per row: **MISSED** (no
calendar post logged in the 7 days after the release) apart from **NO
ACTUAL** (the feed posted and carried none), with the MISSED count in
the coverage line. A historical re-post would fill them: the ingest
updates an existing row's actual on re-post (v2.9). One title alias:
ForexFactory says "Unemployment Claims" where the table said "jobless
claims" — the next event on the desk was invisible to the scorecard.

No ALTER. No new route.

## 5.79 — "the UI should be called unknown bot": the UNKNOWNs that were mine

Shyam's SILVER page at v5.78, read against the code. The alignment was
right (MIXED: plan and council bullish, 1h structure bearish, named).
Four things said UNKNOWN or the wrong thing where the honest word
exists:

- **MACRO: UNKNOWN beside "calendar LIVE"** — two clocks on one page.
  The fact pack judges the calendar by its events' dates (72 h); the
  news state judges it by the last POST (180 min). Now the line says
  why: `MACRO: UNKNOWN (calendar post 214 min old, limit 180)`. If that
  appears, `news_feed_age` on `/admin/engineering` is the watcher and
  the brain's hourly push is the cause.
- **CORROBORATED: UNKNOWN · persistence UNKNOWN with zero current
  events** — nothing to corroborate is "—"; UNKNOWN is reserved for a
  feed that cannot say.
- **EMA200 row "why: trend label TREND"** — now "EMA MIXED — not
  directional (price vs a flat EMA200)".
- **NEWS DIRECTION showing "News: HIGH / CONFLICT" while NEWS STATE
  said QUIET** — the card's event was one of 6 STALE ones. It now says
  "0 current · 6 stale — the event named here is not current".

Left as they are, because they are true: news direction UNKNOWN (not
proven, by law), macro pressure ABSENT (v7 rows arrive with P10), KOG
NO COVERAGE (no report exists). And one for the bot side: the
auto-weekly-v1 outlook last posted 26 Aug and the weekly view has been
a GAP for 475 h.

No ALTER. No new route.

## 5.78 — what is happening is not what is proven: two layers, never one word

Shyam's correction: the desk's UNKNOWN answered "has SignalMesh PROVEN a
directional edge from this news?" and was read as "SignalMesh knows
nothing about the news". Two questions, two layers.

- **`services/news_now.py` — CURRENT NEWS STATE** (`news-now-v1`),
  available now from collected evidence, composed over the one
  classifier (`news_facts.board`) and the calendar reading: highest
  impact, GEO / POLICY / MACRO active or quiet (or UNKNOWN when the feed
  is dead), affected assets, transmission channels (a disclosed table
  per event type: RISK, OIL, USD, RATES, INFLATION, TRADE, POLICY,
  CRYPTO), freshness in minutes, corroboration (verified sources ≥ 2),
  persistence (ONGOING when a type repeats), the top events, and beside
  it DIRECTIONAL VALIDATION: NOT PROVEN until `VALIDATED_DIRECTIONS`
  carries n ≥ 20. One line on the desk's NEWS CONTEXT block. Never a
  direction, never an order.
- **The alignment card carries both layers**: "current evidence — what
  is happening" (the news line; the KOG view AS STATED with its horizon
  and freshness, and KOG VALIDATED DIRECTIONAL VALUE: NOT VALIDATED)
  above "validated predictive evidence — what counts". UNKNOWN in the
  count means not proven, never not known.
- **The hit check answers the completion audit**: entries touched, never
  touched, SL, TP1, TP2 (replayed on its own), open, not measured — as
  TOTALS with the POPULATION and period stated in words; cuts by family,
  council status, side and session (London / New York / Asia by the
  print's UTC time); on `/hits` and in `scripts.signal_hit_check` text.

Tests: `tests/test_news_now_578.py`. No ALTER. No new route.

## 5.77 — the hit check as a page

`/hits?days=14` renders `scripts.signal_hit_check` for a browser: the
family × cut cells (win%, net R, the Evidence Law label) and one row per
print with the three witnesses side by side. Shyam asked "how many SL,
entry and TP hit — you have all this info": it was a script; now it is a
screen. Research evidence; it gates nothing and sends nothing. No ALTER;
a route was added → build without cache.

## 5.76 — the KOG door (work order 3)

`POST /webhooks/brain/external` — the ingest the storage had waited for
since v5.63. Body `{"source": "KOG", "items": [...]}` with the work
order's record: instrument, the AUTHOR's `published_at` (never the
ingest time; a future stamp reads UNKNOWN), `reported_at` if different,
author, horizon, directional statement, title, summary, url, support and
resistance. Author and reported_at ride in `ingest_note` (append-only,
no ALTER). Missing timestamp or instrument → SKIPPED and counted; a
re-post → duplicate. From there the existing chain applies: freshness
against the report's own horizon, the `/external` page, the desk card,
and the alignment counting it only when fresh FOR THE LANE (4H → the
session lane; a WEEKLY report is Swing context, never an Intraday
count). It creates no entry, stop or target and reaches no planner,
council or executor.

Tests: `tests/test_external_ingest_576.py`. No ALTER. A route was
added → build without cache.

## 5.75 — EVIDENCE ALIGNMENT, and three words where there was one (work order 1 and 2)

Shyam's corrected law (2026-09-22): no LLM in the live decision path;
evidence organs may be as intelligent as deterministic code allows.
Build order 1 and 2 of `EVIDENCE_ARCHITECTURE_WORK_ORDER_2026-09-22.md`.

- **`services/alignment.py`** — a READ MODEL over sources that already
  exist: the validated plan (the planner's own 12 h rule, read not
  re-decided), the measured bias (v18 council push, valid on the market
  clock), structure and EMA200 on the lane's timeframe, the validated
  news direction, v7's `news_evidence` row (counts only when it says
  `counts_for_alignment` and is under 12 h; its gate `mode` stays on the
  row), and the KOG view (counts only when FRESH/AGING for the lane, or
  STRUCTURAL for Swing). The rule: ALIGNED = every counted source
  agrees and at least two count; MIXED = counted sources disagree, both
  sides NAMED; UNKNOWN = fewer than two count. UNKNOWN is neither
  agreement nor disagreement, and a source that cannot count is shown
  with its reason, never dropped. No vote, no weight, no AI. A test over
  the import graph keeps the planner and the decision snapshot out of
  it and it out of them.
- **Three words, never one.** The card formerly titled CURRENT BIAS
  showed the NEWS-derived state and read UNKNOWN for every symbol
  (no validated pairs exist yet) while the planner conflict-checked
  against a different bias. It is now **📰 NEWS DIRECTION**; the
  alignment card carries **MEASURED BIAS** (the council push) and
  **CURRENT PLAN** (the planner's) beside it. The publisher's convention
  stays labelled "asserted, not counted".
- The card renders above the news cards on `/desk`, fed the SAME fact
  pack the page already built, so two cards cannot disagree.

Tests: `tests/test_alignment_575.py`; the v5.60 tests follow the rename.
No ALTER. Routes unchanged.

## 5.74 — the three items the soak left on the platform's side

The soak's own list, finished after the other windows' v5.48–v5.73:

- **One position, two decisions.** Record #9 disagreed with itself:
  dimension 1 said ticket 1934667536 had no broker row while dimension
  5 listed it twice. Shyam's paste: the row is joined to the 18:45
  PB-SELL (signal 737) and the executor answered the 23:00 SC-SELL
  (signal 739) with the SAME ticket, status "submitted". The second
  approval placed nothing new. Dimension 1 now names it `ticket_shared`
  with the owning decision, never "no broker row exists". Bot side: an
  executor reply for an existing position must say EXISTING.
- **V7ATTR01, the platform's half.** The US30 fill carried
  `BS_771e08c4` and no mapping existed because mappings came only from
  heartbeat slots, and a position that closes before the next beat is
  never listed. Since v7 e349749 every v7 decision row carries
  `broker_comment` at placement; the ingest now records it as a
  v7_comment mapping and resolves pending rows, in either arrival order.
- **A retired symbol is a fact, not a silence.** bias_coverage read
  AMBER on USA500 (49 days silent) after Shyam retired it (3 Sep) and
  took it out of the core set (15 Sep). Retired rows are named apart:
  "RETIRED by decision (not silent)". One older test used USA500 as its
  example of a name going quiet and now uses a synthetic one.

Done by the other windows meanwhile, so not repeated here: the scorecard
under `/macro` with STATE per row (5.48) and the forecast row (5.51).

Tests: `tests/test_old_job_574.py`. No ALTER.

## 5.73 — state must outlive the image that found it

**No schema change. One compose change, so this deploy RECREATES the app
container.**

    cd /srv/brotherbot && git pull && docker compose up -d --build app
    docker compose exec -T app python scripts/verify_feeds.py --write

### The incident

On 2026-09-21 nine of fourteen crypto feeds verified from the box and
200 items were ingested. On 2026-09-22, after a deploy, the audit read:

    Healthy:   0
    Failed:    0
    Coverage:  NO_COVERAGE

**Nothing failed. Nothing was tried.** `BB_FEED_STATE` defaulted to
`config/feed_state.yaml` — a path *inside the image* — so the verifier's
results lived in the container's writable layer and `up -d --build` threw
them away with the old container. **Every deploy silently reset the crypto
feed layer to NO COVERAGE.**

The platform behaved correctly throughout. NO_COVERAGE is not NEUTRAL and
is not a quiet market; no fabricated news reached the desk, and the four
crypto assets showed `evidence UNKNOWN · direction UNKNOWN`. The fault is
that routine housekeeping broke the pipe and nothing said so.

**CONFIGURATION IS WHAT WE INTEND; STATE IS WHAT A MACHINE FOUND.** v5.68
took the git half of that sentence — state is gitignored, so a merge on the
box cannot conflict with its own verifier's output — and missed the
durability half. One sentence, two consequences, only one of them taken.

### The second half: a zero that would not say why

`Healthy: 0 · Failed: 0` is the *signature* of "never verified" and is
indistinguishable from "every feed broke" — which have opposite fixes.
`health()` has carried a `fault` string since v5.68 saying exactly which
it was. `crypto_audit.py` computed it and never printed it. **A diagnostic
that is computed and withheld is a diagnostic that does not exist** — the
same shape as the AI Helper `_degraded` fault, where a cause was recorded
only under a condition the owner's own configuration made unreachable.

### What changed

- `BB_FEED_STATE` points at `/srv/brotherbot/state/`, a **named docker
  volume** (`feedstate`). The verifier's output now survives a rebuild.
- The Dockerfile creates that directory **before** the `chown`. A named
  volume mounted over a path the image lacks comes up root-owned, and this
  container runs as `brotherbot` — the app would fail to write with a
  permission error that looks nothing like the cause.
- The audit prints `FAULT:` unconditionally under `Coverage:`.
- `verify_feeds.py`'s docstring said it wrote `config/crypto_feeds.yaml`.
  It has not since v5.68; it now says where state goes and why, and when
  to re-run it.

`tests/test_feed_state_persists_573.py` — 6 tests, 4 of which fail against
5.72, and every compose assertion reads **parsed YAML**, never the text of
the file.

### After this deploy

The state is already lost, so the volume starts empty. Re-run the verifier
once; from then on it persists.

## 5.72 — a field only filled where it is also changed stays empty

**No schema change.** A backfill and a gate.

    docker compose exec -T app python scripts/reclassify_geonews.py

### The finding

The v5.71 audit printed:

    by source tier: 1=55 · 2=50 · 3=95 · unknown=181

The 181 are every geopolitical row that arrived before v5.67. `source_tier`
shipped in v5.67 and was written in **exactly one place**, `store()`, so no
row that predates it ever received one — and `unknown` was the same word the
registry uses for *"this publisher is not listed"*. Two different facts wearing
one label:

- *we have never looked up this publisher* (never written)
- *we looked, and it is not in the registry* (looked up, absent)

Only the second is actionable, and the audit could not tell them apart.

**This is the v5.59 confidence fault repeated.** `reclassify()` short-circuits
on `before == after`, and the classifier is pure, so a row whose classification
was already right never reaches the write at all. A field only filled where it
is also changed is a field that stays empty. The confidence backfill was moved
*above* the short-circuit for exactly this reason; the tier was added later and
below it.

### The second half, which the first half made reachable

`store()` has barred tier 5 from corroborating since v5.67 — five influencers
repeating a claim are one unverified claim, not five sources. The **backfill's**
corroboration pass did not, because until now it could not see a tier at all.
Two routes to one confidence value that disagree are one of them being wrong,
and the loose one wins whenever a maintenance script runs.

### What changed

- `reclassify()` backfills `source_tier` **before** the short-circuit. Unlike
  confidence it *is* recomputed — a tier is a pure lookup of the publisher, so
  adding a domain to the registry must reach the rows already stored.
- It is never written as `None`: an unlisted publisher stays unlisted, never
  demoted to make the audit tidy.
- **A faulted registry stands down instead of running empty.** With the YAML
  missing from the image `tier_for` answers `None` for everyone, and written
  over a recorded `5` that would silently re-admit social posts to
  corroboration — the safety gate switched off by a housekeeping pass. The
  backfill skips entirely and reports why.
- The backfill's corroboration pass now applies `may_carry_evidence` to both
  the event's sources and the row being raised, so a social row cannot ride a
  press event up.
- The audit says **`unlisted`**, not `unknown`, and names the publishers.

`tests/test_tier_backfill_572.py` — 8 tests, 6 of which fail against 5.71.

## 5.71 — the ingest audit: what arrived vs what a trader can see

**No schema change.** One read-only script.

    docker compose exec -T app python scripts/crypto_audit.py

The verifier answers *did the route work*. The fetcher answers *did items
arrive*. Neither answers the question that matters:

**what did the classifier make of them, and which can a trader actually
see?**

Those are different numbers and the gap between them is the point. An
item stored is not an item shown. An SEC release from four days ago is
real, correctly ingested, and HISTORICAL — so it sits on `/news` and
never on the desk until that publisher posts something newer. **A feed
can be healthy and contribute nothing to today's desk, and that is not a
fault in either of them.** The audit prints both columns so nobody has to
infer which is happening.

It also checks the invariant against real rows rather than asserting it:
**no unclassified row may claim NEUTRAL.** UNKNOWN is the absence of a
classification; NEUTRAL is a classification that found no bearing. The
script exits non-zero if any row confuses them.

## 5.70 — what the first real verification run taught

**No schema change.** Two faults, both found by running the verifier on
the box for the first time. 5 of 14 feeds verified; four of the nine
"failures" were not failures.

### A wire quiet for two days is broken. A regulator quiet for five days is a Tuesday.

    SEC Press Releases        STALE   105h
    Federal Reserve Press     STALE    79h
    Ethereum Foundation Blog  STALE   310h
    Bitcoin Core              STALE  1698h

Not one of those feeds is broken. **One 48-hour window was applied to
publishers with completely different cadences** — a regulator publishes
episodically, a protocol blog publishes on releases. It is the same fault
`external.py` already solved for reports (*freshness is only meaningful
relative to the horizon the publisher works on*), reappearing one layer
down.

`max_age_hours` is now per feed: 48h stays the news-wire default, 14 days
for regulators, 90 for protocol blogs, 180 for Bitcoin Core. Tests replay
all four at the exact ages the box measured, and one asserts CoinDesk at
105h is **still** STALE — an override must not blunt the check it eases.

### Configuration is what we intend; state is what a machine found

The verifier wrote its results back into `config/crypto_feeds.yaml`,
**which is tracked in git**. The box's own verifier output would have
conflicted with the next `git merge`.

Results moved to `config/feed_state.yaml`, gitignored and per machine.
The candidate list now holds no `enabled`, no `verification_status` and
no `last_verified`, and a test asserts it. **Nothing in configuration can
enable a feed** — a feed is usable because a run on that machine said so.

A third kind of fact came out of the split: `note` is permanent
documentation about a candidate ("this URL 404'd, do not re-add it"), and
is tracked. `failure_reason` is what this machine found last run, and is
not.

### Recorded from the run

- **SEC Litigation** — HTTP 404. Kept as a candidate so every run
  re-reports it rather than losing it silently.
- **Chainlink Blog** — PARSE_ERROR at line 1, which usually means the
  path serves HTML rather than a feed. **LINK has the fewest routes of
  any asset here**, so this is the one worth chasing.

### Verified and delivering

CFTC · CoinDesk · The Block · Cointelegraph · Decrypt — 5 healthy,
newest items between 0.0h and 8.8h old.

## 5.69 — config was not in the image, and the failure hid itself

**No schema change.** One Dockerfile line, and the two laws it cost.

    NOT RUNNABLE: the feed registry is empty or unreadable

`config/` was never copied into the container. Both YAML registries were
absent from the image.

### The visible half, and the invisible half

The verifier said it could not read the feed registry — loud, correct,
and only half the story.

**`crypto_sources` caught its own read error, returned an empty registry,
and every publisher became tier UNKNOWN.** `may_carry_evidence(None)`
was True, so **the rule barring social posts from corroborating an event
was simply OFF in production** — the protection v5.67 was built around,
silently absent, while every test passed because tests read the file from
the repo.

### Two laws, both now enforced

**EVERY CONFIG PATH THE CODE READS MUST BE COPIED INTO THE IMAGE.**
`test_config_ships_569.py` parses the Dockerfile and checks each
module's `CONFIG` against what it copies. A config file the code reads
and the image lacks is a feature that works in every test and in no
deployment.

**A SAFETY GATE FAILS CLOSED.** This repository already had the rule —
*a quality gate fails open, a safety gate fails closed* — and this is a
safety gate: it exists to stop a coordinated social push manufacturing
HIGH confidence in an event nobody reported. **Nothing corroborates while
the registry is unreadable.** News still displays; only the confidence
raise is withheld, and the fault is surfaced instead of swallowed.

### And the error message says which

"empty or unreadable" covered a missing file, a broken file and an empty
list — three different fixes behind one sentence. `FileNotFoundError` now
names the path and says it is probably missing from the image, and the
verifier prints the rebuild command underneath it.

## 5.68 — crypto INGESTION: the route, and only what the box verified

**No schema change.** Two new config files, a verifier, a fetcher.

### Every feed ships disabled, and that is the whole design

The session that wrote this registry **could not reach a single one of
those hosts** — including the BBC feed that works in production. That is
not an inconvenience, it is the proof of the rule: *a URL that answers
from a laptop and 404s from the server is not a usable feed.* So 14
candidates ship `enabled: false` / `UNVERIFIED`, and
`scripts/verify_feeds.py`, run **on the box**, is the only thing that may
enable one.

    docker compose exec -T app python scripts/verify_feeds.py --write

Six checks, each with its own failure name, because a single word would
hide which it was and they have completely different fixes:

    HTTP_ERROR · PARSE_ERROR · EMPTY · NO_TIMESTAMPS · STALE · OK

A verification also **expires** after 30 days. An `OK` nobody has
re-checked this month is a claim, and Iron Rule 5 is that health
endpoints lie.

### A tier is not a feed

`crypto_sources.yaml` rates a publisher when an item arrives from it;
`crypto_feeds.yaml` is where items come from. **Reuters keeps TIER 3 and
has no route** — its RSS 404'd from the box on 2026-09-20. It sits in the
registry disabled, with the reason recorded, so nobody re-adds the same
URL and re-learns it.

**Polymarket, Kalshi and Manifold** are registered as `kind: FORECAST` at
tier 5. Neither has a public RSS endpoint, so both stay disabled and an
adapter is a separate task — one that must land items as forecasts. A
prediction market cannot report that an event *happened*; it reports what
people are betting it *will*.

### Feed health is visible, and NO COVERAGE is not NO NEWS

    📡 crypto feeds: 0 healthy · 1 failed · 12 unverified — nothing can arrive

With no verified feed the desk reads **NO COVERAGE** for BTC, ETH, LINK
and LTC. It must never read `BTC: NEUTRAL`: a dead pipe and a quiet
market produce the same empty table, and only one of them is about the
world.

**But "nothing can arrive" is only true while nothing has.** The first
version let feed health win outright, so an asset with events already in
the table read NO COVERAGE above a list of them — a claim the same
payload disproved. Health now gates only the empty case; the counts still
show, as a warning about what happens next rather than a denial of what
already did.

### The fetcher classifies nothing

`push_cryptonews.py` posts headlines to the existing ingest and the one
classifier decides everything downstream. A test reads its import graph:
it may not import `geo_news` or `crypto_news`. That is the only reason a
feed scoped `ALL_CRYPTO` can never make a Bitcoin-ETF article into
`LINK DIRECT` — **the feed says what the publisher covers, never what an
article is about.**

A malformed item is skipped, not fatal: one bad entry must not cost the
other twenty-four. A run where every feed failed exits non-zero, and a
run with nothing verified refuses outright — *a fetcher that reports
success on zero feeds is how a dead pipe becomes "no news"*.

### A NaN was breaking the market mirror's JSON

Found while running the suite: `/api/v1/market/snapshot` and
`/market/desk` could emit a non-finite float, which serialises to the
literal `NaN` — **not valid JSON**, so a strict client rejects the whole
response and one unguarded division costs the entire payload. `_jsonable`
now maps non-finite to `null`, which reads as UNKNOWN, which is what a
value that could not be computed actually is.

It failed in isolation before this release too; the new test files simply
changed the ordering that had been masking it in the full suite.

## 5.67 — Crypto News Intelligence: BTC · ETH · LINK · LTC

**SCHEMA CHANGE.** Migration at the end. Built as an extension of the
v5.57–v5.60 News Facts architecture, not a parallel subsystem: one
classifier, one answer.

### The two invariants

    NEWS EVIDENCE ≠ TRADING DIRECTION
    UNKNOWN ≠ NEUTRAL

`evidence_polarity` says whether an event is **favourable to an asset's
case**. `direction` says which way the instrument moves and is gated by
`VALIDATED_DIRECTIONS`, still `{}`. POSITIVE is a direction wearing
different clothes unless the two are separate fields — so they are, and
**the word EVIDENCE is load-bearing** wherever polarity is rendered.

### Polarity is PER ASSET, which is the half that is easy to miss

One SEC tokenisation ruling is POSITIVE evidence for ETH and LINK and
**UNKNOWN for BTC**. The rule producing that is not a preference: *if we
cannot name why an asset is relevant, we cannot say the event is
favourable to it.* DIRECT and INDIRECT each carry a reason — a subject,
or a mechanism. CONTEXT asserts only a mood, and a mood has no sign.

    US100  DIRECT    the event is about this asset          POSITIVE
    ETH    INDIRECT  public-blockchain settlement is the
                     named venue                            POSITIVE
    LINK   INDIRECT  tokenized securities require price and
                     proof-of-reserve oracles               POSITIVE
    BTC    CONTEXT   broad regulatory tone, no mechanism    UNKNOWN
    → direction: UNKNOWN for every one of them

### LINK was invisible, and is now first class

Verified before building anything: `LINK` was not in `DEFAULT_SYMBOLS`,
`covers("LINK")` was `False`, and no reason was recorded — no headline
could reach it and nothing said so. The ETH bug (v5.54) and the DXY bug
(v5.55) for a third time.

**LINK is separated by construction, not by tuning.** It is a member of
no broad crypto category, so a Bitcoin-ETF headline cannot reach it as
DIRECT however the weights are later tuned. Its own categories —
`LINK_CCIP`, `LINK_INSTITUTIONAL`, `LINK_ECONOMICS`,
`LINK_ORACLE_ADOPTION` — are ordered specific-before-broad, because
`classify` returns on the first match and a bare `\bchainlink\b` claimed
everything until the reorder.

**LTC joins too**, and differently: it IS in the broad categories (a
market-structure bill reaches Litecoin as it reaches Bitcoin) but not in
the BTC-specific ones, so a MicroStrategy purchase cannot arrive as LTC
evidence.

### INDIRECT, with a mandatory mechanism

A third relevance class between DIRECT and CONTEXT. **An INDIRECT with no
mechanism is a politer CONTEXT**, and the distinction dies the first time
one ships empty — so a test enforces the string on the table itself, not
just on output.

### Source tiers are data

`config/crypto_sources.yaml`; `crypto_sources.py` **names no domain** and
a test asserts it. Tier 5 is capped at LOW confidence and **barred from
corroboration**: five influencers repeating a claim are one unverified
claim, not five sources. That was previously safe only by accident — a
social item's confidence starts LOW and the raise only fires from MEDIUM.
**An accident is not a control**, so `_merge` now counts verified sources
explicitly.

**A tier is not a feed.** Reuters is rated tier 3 and is *not* in
`DEFAULT_FEEDS` — its RSS 404'd from the box on 2026-09-20. Recorded in
the table so the next person does not re-add the same URL.

**Prediction markets sit at tier 5 for a different reason**, stated in
the config: a prediction market cannot report that an event HAPPENED. It
reports what people are betting it WILL. Polymarket at 70% is a price,
and a well-informed one — traders there have money at risk — but no
amount of conviction in a forecast makes it a report.

### The fifth instance of the default fault, found by the test written for the fourth

`geo_events.category` still defaulted to `"OTHER"` — the legacy column
`event_type_of` falls back to, so the default impersonated a
classification there exactly as it had on `event_type`. Now empty, and
`test_no_domain_value_is_used_as_an_accidental_default` walks every
column of both tables so there is no sixth.

### Two bugs the run found

- **`affected_symbols` came from the category list, not the asset map**,
  so an asset reached by a MECHANISM was invisible: the SEC ruling built
  a correct ETH INDIRECT entry and then returned no ETH.
- **The tier lookup matched the stem `t` (from `t.me`) inside "Nowhere
  Times"**, so an unknown publisher came back TIER_SOCIAL and was barred
  from carrying evidence — the failure pointing the wrong way, against
  the function's own docstring. Whole words, stems of three or more.

### Migration

    ALTER TABLE geo_events ADD COLUMN IF NOT EXISTS themes JSON;
    ALTER TABLE geo_events ADD COLUMN IF NOT EXISTS evidence_polarity VARCHAR(16) DEFAULT 'UNKNOWN';
    ALTER TABLE geo_events ADD COLUMN IF NOT EXISTS source_tier INTEGER;
    CREATE INDEX IF NOT EXISTS ix_geo_events_evidence_polarity ON geo_events (evidence_polarity);
    CREATE INDEX IF NOT EXISTS ix_geo_events_source_tier ON geo_events (source_tier);

Then **`python scripts/reclassify_geonews.py`** to backfill themes,
polarity and the new asset maps on existing rows.

## 5.66 — the chip names which lane it means

**No schema change.**

    🗓️ weekly outlook ACTIVE · levels INTACT · expires in 1h
    📅 monthly outlook ABSENT — none recorded

...directly above a monthly **SYSTEM** card that plainly exists and says
UNKNOWN. The chip was always about the AUTHORED lane, and was unambiguous
right up until a second lane appeared. A reader meets the chip, scrolls
down, and one of the two looks wrong — neither is.

`authored monthly outlook ABSENT — nobody has written one`.

**The lesson is the one this week keeps repeating in different clothes:**
splitting a concept into two means every sentence that referred to "the"
concept now has to say which one. The card got the treatment when the
lanes were built; the chip three inches above it did not.

## 5.65 — three display faults the live page showed

**No schema change.**

### A badge about a thesis that does not exist

The monthly card read:

    EVIDENCE NOT RECORDED
    NO MONTHLY OUTLOOK RECORDED

A statement about the evaluation of something that was never written.
**This is the same fault v5.64 fixed one layer up** — evidence is a
PROPERTY OF A THESIS, so with no thesis there is nothing to report, not
an absence to report. The badge now renders only when an outlook exists.

### The same counts three times on one screen

The SYSTEM lane at the top of the monthly card carries the timeframe and
macro counts, with "agreement is not validation" beside them. The card
then printed them again three inches lower. Repetition is not more
honesty — it is how a reader stops reading a line that matters. The
duplicate is gone from the monthly card and kept on the weekly one,
which has no SYSTEM lane above it.

### A sentence that ran into the next one

    ...it says nobody has published a view. — the bot box posts one to
    /webhooks/brain/outlook.

A dash after a full stop, left over from the v5.64 edit.

## 5.64 — the UNVALIDATED default, and two monthly lanes kept apart

**SCHEMA: one column default changed, plus a one-line backfill.**
Migration at the end.

### `UNVALIDATED` was never a judgement

`Outlook.evidence` defaulted to the string **"UNVALIDATED"**, and
**nothing has ever written it**: `/webhooks/brain/outlook` does not
accept the field and no code path assigns it. So every outlook that has
ever been displayed wore a badge saying the system had evaluated the
thesis and failed to validate it. **It had never looked.**

The template made the same mistake independently —
`o.get('evidence', 'UNVALIDATED')` — so a horizon with **no outlook at
all** also rendered a verdict, on a thesis that did not exist. Two
defaults inventing the same judgement, one in the column and one in the
markup.

**A COLUMN DEFAULT MAY NOT BE A VALUE THE DOMAIN ALSO USES.** Fourth time
in this schema: `GeoEvent.direction` → UNCLEAR (a verdict),
`GeoEvent.event_type` → OTHER (a type), now this → UNVALIDATED (a
judgement). `NOT_RECORDED` cannot be mistaken for one, because nothing in
the domain means it.

UNVALIDATED **keeps its meaning and stays available** — it is what a real
evaluation writes when it finds no validation. What changed is that
silence no longer speaks it. `evidence_recorded` distinguishes the two,
and the badge reads `EVIDENCE NOT RECORDED` in grey with the reason on
hover.

A test found something worth knowing before anyone builds that
evaluator: **`outlooks` is append-only** and the model refuses to rewrite
the field — *"a changed mind is a NEW outlook; the old one stays as what
was believed then."* A verdict can only ever be recorded at insert time.

### Two monthly lanes, and they are not even built in the same place

    📅 MONTHLY OUTLOOK  [SYSTEM]  evidence synthesis — deterministic
    UNKNOWN
    No validated monthly directional relationship is currently established.
    4/4 timeframes known · 3/4 currently agree UP  (agreement is not validation)
    Macro: 0/2 legs known — DXY/US10Y are CONTEXT INPUTS, never this asset's direction
    Validated directional evidence: none · News direction: UNKNOWN (context only)
    External views (KOG) are shown on their own card and are never folded in here.

    📅 Monthly outlook  [AUTHORED / HUMAN OR EXTERNAL VIEW]
    NO MONTHLY OUTLOOK RECORDED — no person and no bot has written one.
    This says nothing about the market; it says nobody has published a view.

Three facts that must never collapse into one label: what the system
**knows**, what it has **not validated**, and whether anybody **authored**
a view.

**It is UNKNOWN and stays UNKNOWN.** `VALIDATED_DIRECTIONS` is empty, so
no measured relationship exists between any structure reading and a
monthly direction. "3 of 4 timeframes agree UP" is agreement between
indicators — not evidence about an outcome until somebody has measured
the two together. **No confidence adjective**: `trend_context` refuses
HIGH/MEDIUM/LOW on principle ("a probability wearing an adjective") and
this lane inherits the refusal rather than reintroducing it one card over.

### The law this nearly broke

The SYSTEM lane was first written into `services/outlook.py`, and a test
caught it: **nothing under `app/services` may import `trend_context`** —
*"context can never quietly become a gate; routers (display) are the only
consumers."* The lane is a read model over that context, so it moved to
`intel._system_monthly`, on the display side of the line. A service
depending on context for the first time is exactly the door that law
holds shut.

### Unchanged, by scope

`POST /webhooks/brain/outlook` is untouched — source, thesis, scenarios,
provenance, `created_at`, `valid_until`, `price_at_writing`,
`source_kind`, `superseded` all preserved, its refusals still refuse.
**No new table. No automatic monthly producer. No synthesis engine.**
The SYSTEM lane writes nothing and is computed per request; the System
Outlook data model remains tomorrow's decision, and inventing one now
would have made it.

### Migration

    UPDATE outlooks SET evidence = 'NOT_RECORDED' WHERE evidence = 'UNVALIDATED';

Safe because **nothing has ever written the field** — every stored
"UNVALIDATED" is the column default, not a recorded judgement. Run it
with the deploy: until it runs, existing rows still render as though a
verdict had been recorded.

## 5.63 — KOG as an external reference, and the last red test explained

**SCHEMA CHANGE: one new table.** Migration at the end.

### The failing test was never a production bug

`test_no_ema200_and_withheld_trend_are_different_states` has been red all
session. The cause: it posts a bar **30 wall-hours** old and expects
STALE. `ZOLD` is not a 24/7 symbol, so `_market_age_s` excludes weekend
seconds — a Friday bar must not read STALE on Monday for hours the market
could not have printed in. Thirty hours back **from a Sunday lands on
Saturday**, so the whole interval is weekend, the market age is `0.0h`,
and the bar is correctly not stale.

**The production code was right every time.** The test hardcoded a
wall-clock offset and assumed the market clock would agree, so it failed
every weekend and passed every weekday. Ten days cannot be swallowed by
one weekend on any day of the week. The suite is now fully green.

### KOG — preparation only

    🧭 KOG EXTERNAL VIEW
    BULLISH  (stated by KOG)
    4H · published 2.1d ago · STALE FOR INTRADAY
    Key levels: 4180 support · 4240 resistance
    EXTERNAL REFERENCE — NOT A SIGNAL

**Freshness is judged against the report's own horizon**, which is the
one idea in the module. A single 24-hour window would call a three-day-old
weekly view dead and a six-hour-old scalp alive, and both of those are
wrong.

    FRESH · AGING · STALE_FOR_INTRADAY · STRUCTURAL · EXPIRED

**STALE_FOR_INTRADAY is not EXPIRED**, and that distinction is why this
is a table rather than an `age_h > 24` check. A two-day-old 4H call is not
worthless — it is worthless *for an intraday entry*, and saying which is
the difference between information and a binary nobody trusts. Only the
intraday horizons can reach that state: a weekly view was never an
intraday view, so answering that question of it would be answering a
question nobody asked.

An unrecorded horizon is **UNKNOWN, never guessed**. Defaulting to
intraday would hide a structural view; defaulting to structural would
keep a dead scalp. The guess decides whether the report is shown at all.

### The bias in a report is the AUTHOR'S

`stated_bias` is rendered as what the report said, labelled, and is never
this system's bias. It does not reach `bias_card`, is not counted as
evidence, and is not summed with anything — the same rule that keeps
`geo_news`'s stated conventions out of CURRENT BIAS, applied to a human
author instead of a keyword table. A test asserts a KOG BULLISH leaves
CURRENT BIAS on UNKNOWN.

The author's **levels** are shown as theirs and never merged into the
platform's ladder, where they would become indistinguishable from levels
this system measured.

**No extrapolation.** A report about gold is a report about gold. An
asset with no report reads `KOG — NO COVERAGE`, which is not a neutral
view and is not a bias.

### Not built, on purpose

There is **no ingest path**. `store()` writes rows it is handed; nothing
fetches. How reports reach the table is part of tomorrow's architecture
review, and a half-built fetcher is the kind of thing that quietly
becomes the design. A test parses the module and asserts it imports no
network library and contains no URL literal.

The table is named `external_reports`, not `kog_reports`, because a
second publisher will arrive and a column called `kog_bias` would have to
be renamed on the day it did.

### Three test faults found while writing the tests

- **A duplicate report produced two rows.** The id basis carried
  microseconds; a publisher's timestamp is minute-granular at best, and
  two copies of one view read as two authors agreeing. Rounded to the
  minute.
- **My "no fetcher" test grepped for `get(`** and matched
  `aliases.get(text, text)` — the prose-grep fault this repo has now
  caught four times. It parses the module instead.
- **The dedup test passed or failed by where in the minute it ran.** At
  :50, adding 20 seconds crosses into the next minute. Passing alone and
  failing in the suite is the signature of a clock-dependent test.

### Migration

    CREATE TABLE IF NOT EXISTS external_reports (
        id SERIAL PRIMARY KEY,
        source VARCHAR(32) DEFAULT 'KOG',
        external_id VARCHAR(128) DEFAULT '',
        title VARCHAR(300) DEFAULT '',
        url VARCHAR(500) DEFAULT '',
        symbol VARCHAR(32) DEFAULT '',
        horizon VARCHAR(16) DEFAULT 'UNKNOWN',
        stated_bias VARCHAR(16) DEFAULT 'UNKNOWN',
        levels JSON,
        summary VARCHAR(1000) DEFAULT '',
        published_at TIMESTAMPTZ NOT NULL,
        ingested_at TIMESTAMPTZ,
        ingest_note VARCHAR(300) DEFAULT '',
        CONSTRAINT uq_external_source_id UNIQUE (source, external_id)
    );
    CREATE INDEX IF NOT EXISTS ix_external_reports_source ON external_reports (source);
    CREATE INDEX IF NOT EXISTS ix_external_reports_symbol ON external_reports (symbol);
    CREATE INDEX IF NOT EXISTS ix_external_reports_horizon ON external_reports (horizon);
    CREATE INDEX IF NOT EXISTS ix_external_reports_published_at ON external_reports (published_at);

`create_all` makes MISSING TABLES, so a restart creates this one and the
migration above is the explicit form. The startup schema guard names
anything missed.

## 5.62 — the Brief could not see the geopolitical feed

**No schema change.** New keys land in the existing `market_briefs.facts`
JSON column; briefs written before this release simply lack them and
render unchanged.

    📰 Recorded events cited (0) — NEWS DATA UNAVAILABLE for this
    asset/window; no narrative was invented to fill it.

Printed for BTC on a day `/news` held **ten events for BTC**.

### Two faults in one sentence

1. **`_news_rows` reads `EconomicEvent` and nothing else.** The Brief has
   been structurally blind to the geopolitical arm since that arm was
   built. *A war is not a data release* — the sentence the whole feed
   exists because of — reappearing one page over.
2. **"UNAVAILABLE" says a feed is BROKEN.** "The calendar had nothing in
   this ±24h window" says it answered and was empty. A reader acts
   differently on each, and only one is a reason to distrust the page.

### The fix

- **`_geo_rows`** puts `geo_events`, `geo_feed_state`, `geo_covered` and
  `geo_note` into the fact pack. It calls `news_facts` — the same read
  model the desk and `/news` use — and classifies nothing itself: a
  second parser here would be a second answer, and the two would drift.
- **Every geopolitical event arrives with `direction: UNKNOWN`** and an
  authority string saying a keyword match carries none. The prose may
  explain a channel; it may not conclude a side.
- **The line now counts both feeds** — `(2 calendar · 4 geopolitical)` —
  and distinguishes three absences: the geo feed is not LIVE (UNKNOWN,
  not quiet) · no headline can reach this asset at all (a gap in the
  rules) · both feeds answered and had nothing (a reading, not a broken
  feed).
- **The prompt told the model to make this mistake.** It said *"If the
  facts contain no news, say the news feed is unavailable."* It now names
  the two feeds, says an empty list is not an outage, and forbids
  concluding a side from a geopolitical match.

### And the bug the tests caught

`brief` in the template is the **MarketBrief row**, not a dict, so
`brief.get('geo_events')` raised — and the fact pack lives in its `facts`
JSON column. Every new read is defensive, with a test that stores a brief
carrying none of the new keys and asserts the page still renders.

## 5.61 — one sentence, not two saying the same thing

The bias card footer rendered as:

    News is context only. informational only — it is not a trade
    instruction, and the validated production plan is the only
    executable one

Two claims of the same fact, the second reading like a sentence that lost
its beginning. The authority string already carries the claim, so the
literal prefix now joins it with a dash instead of restating it.

No schema change, no behaviour change.

## 5.60 — CURRENT BIAS: one word for the human, strict evidence beneath

**No schema change.**

### The complaint

The desk was technically honest and practically useless:

    BTC: covered
    Latest: HIGH impact / direction UNKNOWN
    No validated directional evidence
    event confidence UNKNOWN · direction confidence UNKNOWN

Four separate UNKNOWNs and no answer to the question a human arrives
with. **Honesty that takes four lines to say "nothing" is a reporting
failure even when every line is true.**

So the answer is one word, and **the strictness moved underneath it
rather than going away**.

    🧭 CURRENT BIAS — BTC
    UNKNOWN                                        [NOT VALIDATED]
    No validated out-of-sample relationship between CONFLICT and BTC
    direction (n=0).
    📰 News: HIGH / CONFLICT   📊 Direction confidence: UNKNOWN
    📈 Evidence: n=0 (INSUFFICIENT)   🏷️ Convention: BEARISH

### Five states, and the four absences are different facts

    BULLISH · BEARISH   validated out-of-sample evidence supports a side
    NEUTRAL             evidence exists and establishes NO edge
    UNKNOWN             the absence of a measurement
    EVENT_PENDING       the absence of an EVENT

**NEUTRAL is a measurement that came back flat. UNKNOWN is the absence of
a measurement. EVENT_PENDING is the absence of an event** — the system
did not try and fail, there is nothing yet to try on. Collapsing them is
exactly what put `bias UNKNOWN` beside a speech due in nineteen hours.

### Only validated evidence sets the state

Not the geopolitical keyword conventions; not the dollar-inverse
convention behind a figure reading. Both are still **shown**, on their
own row, labelled:

    🏷️ Convention: BEARISH — asserted, not measured; not the current bias

If a convention could set the state, this module would be the keyword
classifier again in a nicer font — the exact failure v5.57 and v5.58 were
built to end. A test asserts the convention is carried AND is not the
state, in the same assertion.

### The Evidence Law, enforced rather than described

n<20 INSUFFICIENT (no direction, however clean) · 20-99 EMERGING · 100+
JUDGEABLE. A validated entry under the floor yields UNKNOWN and names the
floor it missed, and **its confidence is dropped too** — a confidence
must not survive a sample that cannot support it.

The BULLISH and BEARISH paths are tested with a patched gate, because a
branch that has never run is a branch nobody can trust on the day it
first matters:

    🧭 CURRENT BIAS — OIL
    BEARISH                                            [VALIDATED]
    Validated evidence: CONFLICT event type → OIL downside.
    n=87 clears the floor of 20 but is under ~100 — emerging, not settled.

`VALIDATED_DIRECTIONS` itself is still `{}` in production, and a test in
another file keeps it that way.

### 📅 NEXT EVENT is its own card

    📅 NEXT EVENT
    FOMC Member Goolsbee Speaks        [LOW]        19h 01m
    EVENT PENDING
    No released outcome yet. No event-derived bias is available — the
    system has not tried and failed, there is nothing yet to read.

Released, it shows the arithmetic first and the reading second, so a
reader can re-derive it: `FIGURE RESULT — actual 4.1% · previous 4.2% ·
change -0.1` then `FIGURE BIAS: BULLISH`, or UNKNOWN with the reason when
the indicator has no stated rule. The countdown is `19h 01m`, not `1141m`.

**Kept apart from the bias card on purpose.** CURRENT BIAS is what the
evidence supports now; NEXT EVENT is what is scheduled and has not
happened. Mixing them is how a pending speech became a verdict.

### The old asset-headline card was removed

Superseded, not deleted — NEXT EVENT renders the same calendar event and
NEWS CONTEXT the geopolitical side. It had to **go** rather than sit
beside them: its last line read `bias UNKNOWN` next to an unhappened
event, and leaving both on the page would have put the correct answer and
the misleading one side by side, with the misleading one shorter.

Two things it carried moved rather than vanishing: the **scope line**
(every displayed number needs its authority) and the **specific**
not-covered reason — v5.56's own rule is that a refusal is only honest if
it names what cancels out, and the compact rewrite had replaced
"risk-off bids both the dollar and the yen" with a generic sentence.

### A test that guarded prose

`test_no_second_news_parser_exists_in_the_desk` banned the word "keyword"
in the desk block — and then the scope line legitimately used it. The
block may DESCRIBE the pipeline; it may not reference the classifier's
functions or fields. That is the difference between prose and a second
parser, and the first version of the assertion could not tell them apart.

## 5.59 — six defects one live page found

**No schema change.**

`/news` returned a 500 and Shyam pasted the BTC-filtered page. Between
those two things came six defects, three of them mine from the release
an hour earlier.

### The 500: a fact that changed shape depending on who asked

`/news` **with no symbol** is a whole route variant, and every test I
wrote used `?symbol=`. `fact()` added `for_symbol` only when a symbol was
given, so the ALL view rendered a fact with a missing key and Jinja
raised on the first event.

**A fact's SHAPE must not depend on which page is asking.** An optional
key is a key some caller will forget to guard, and the caller that forgot
was the first one a human opened. `for_symbol` is always present now;
without a symbol it says `PER_ASSET` and UNKNOWN rather than defaulting
to something that reads like an answer. A test walks **every** route
variant — ALL, all eighteen filters, an uncovered symbol and a nonsense
one.

### "event confidence UNKNOWN" on a story three publishers filed

The backfill sat **after** `if before == after: continue`, so a row whose
classification was already correct never received one — every row
reclassified by v5.57 kept `UNKNOWN` for ever. **A backfill that only
touches rows it also changes cannot fill a field that was never
written.** It runs before the short-circuit now, and still never
recomputes downward: corroboration is evidence this pass cannot see.

### Three false positives off the live page

- **"Trump escalates media fight after week of setbacks" → CONFLICT/HIGH.**
  `\bescalat` was a category TRIGGER. An escalation word says *"more of
  something"*; it does not say a conflict exists. It belongs in
  `ESCALATION`, raising the severity of a conflict another pattern
  established, and nowhere else. Real escalation headlines keep their
  category through their own words — the Hormuz one is now ENERGY by the
  strait, which is a better answer than it had before.
- **"What are Iran's latest conditions to end its war with the US?" →
  CONFLICT/HIGH.** An explainer about terms for *stopping* one, lifted by
  the act-form `war with`. The phrase names a war; it reports no act.
  `at war` and `declares war` carry the act-forms without catching every
  sentence that mentions a war's participants.
- **"…the war heroes jailed 25 years ago".** An explicit age is the
  plainest retrospective marker there is, and it was missing.

### And the regression that fix created

Making bare `attack` weak dropped **"Moscow attacked by more than 1,000
Ukrainian drones"** to MEDIUM. A thousand drones is not a subject
mention. **A weapon noun is physical proof an act occurred**, exactly as
a casualty is — so drones, rockets, artillery, shelling, warplanes and
ballistic missiles join `ACT_EVIDENCE`.

Like casualties they live **outside** `CATEGORIES`, and that is the whole
point: as a trigger, `\bdrones?\b` would make *"Drone delivery service
launches in Texas"* a CONFLICT. Here it can only strengthen a headline
some conflict pattern already matched. Both non-events are tested.

| headline | before | after |
|---|---|---|
| Trump escalates media fight | CONFLICT HIGH | **OTHER** |
| Iran's conditions to end its war | CONFLICT HIGH | **CONFLICT MEDIUM** |
| war heroes jailed 25 years ago | CONFLICT MEDIUM | CONFLICT MEDIUM · retrospective |
| Shark attack, kill order | CONFLICT HIGH | **OTHER** |
| Moscow attacked by 1,000 drones | CONFLICT MEDIUM | **CONFLICT HIGH** |
| Strait of Hormuz, Iran escalation | CONFLICT HIGH | **ENERGY HIGH** |
| Drone delivery service launches | — | OTHER |

### Two display faults

- **The selected asset was invisible.** Filtered to BTC, a row of nine
  identical CONTEXT chips made the one the reader asked about the hardest
  to find on the line. It is ringed now.
- **`event_key ·` with nothing after it** reads as a value that failed to
  load. Rows ingested before the column say so instead.

## 5.58 — a News page, and a Trade Desk that stopped being one

**No schema change.** One column DEFAULT changed (`geo_events.event_type`),
which needs no ALTER.

### The complaint

The Trade Desk was rendering the full geopolitical feed — several large
cards of headlines, sources, reasons and conventions — on the page whose
job is levels and the validated production plan. **A trading page that
scrolls through news is a news page**, and the thing it was built to show
ends up below the fold.

    NEWS PAGE   collects · classifies · deduplicates · freshness-checks
                → exposes structured facts
    TRADE DESK  reads the SUMMARY: counts and states, no headline text
    COUNCIL / PLANNER  decides whether news changes the decision
    MT5         remains the only execution authority

### `/news` — the evidence page, and the audit surface

Every structured field, per event: headline · event_type · geography ·
entities · sources · published/updated · freshness · impact_class ·
affected assets with DIRECT/CONTEXT and a reason each · corroboration
count · event confidence · market direction · direction confidence ·
evidence · status · event_key. Asset filter across the eighteen symbols
the feed can actually reach — **offering one it cannot would invite a
reader to conclude "no news" from a structural blind spot.**

It lists what it **withheld** as well as what it kept. A page that
silently omits its suppressions cannot be audited, and the point of this
separation is that tomorrow the system is easier to check.

### The desk gets counts, and nothing to interpret

    📰 NEWS CONTEXT   4 current · 1 historical withheld
    GOLD: covered     Latest: HIGH impact / direction UNKNOWN
    No validated directional evidence · event confidence HIGH ·
    direction confidence UNKNOWN                      [View News →]

**There is no headline text on that payload, deliberately, and a test
asserts it.** Hand a page a headline and sooner or later something on
that page will read it — and then there are two classifiers whose answers
can differ. One pipeline, one answer, and a link to the working.

`summary()` **never raises**: every failure becomes a named `fault` and
renders as UNKNOWN. A desk that cannot draw its levels because a news
feed is unreachable has been made *less* reliable by an advisory input.

### Two confidences, never one

"Confidence: HIGH" sitting beside a market is read as *"HIGH confidence
this market rises"*. It never meant that — it means three independent
publishers reported one refinery strike. Now:

    EVENT CONFIDENCE    HIGH     that the event is real / corroborated
    MARKET DIRECTION    UNKNOWN  stated convention would imply BULLISH
    DIRECTION CONFIDENCE UNKNOWN validated out-of-sample: NO

Direction confidence is **UNKNOWN, not LOW**. LOW would be a measurement
on a weak sample; this is no sample at all, and LOW is the one that
invites a reader to lean.

### `HIGH OTHER` above `matched attack → CONFLICT/HIGH`

Not a label bug. `geo_events.event_type` **defaulted to the string
"OTHER"** — a value the domain also uses to mean *"the classifier looked
and found no rule"* — so `event_type or category` could not fall through
it and the type contradicted the evidence printed beneath it.

**A column default may not be a value the domain also uses.** This is the
third time in this table (`direction` defaulted to `UNCLEAR`, a verdict;
`event_type` to `OTHER`, a type). The default is empty now, and
`event_type_of()` prefers a real classification over a bare OTHER for the
rows already on the box.

### "attack" is not a military word

`Shark attack closes beach in Queensland` and `Panic attacks: what the
research actually shows` both scored **CONFLICT/HIGH**. Bare `attack`
names a kind of act but not a military one, and every genuinely military
use in this feed carries a qualifier.

- Bare `attack` joins `WEAK_ALONE`; `drone attack`, `missile attack`,
  `armed attack`, `attack on a refinery/port/convoy` are act-forms that
  match alongside it and lift real events back out.
- `NOT_MILITARY` **disqualifies the category outright** for unambiguous
  idioms — shark, panic, heart, asthma. Leaving them in CONFLICT at
  reduced severity would still attach them to gold and oil.
- `ACT_EVIDENCE` (kills, injures, damages, destroys) proves an act
  occurred and restores severity — *"Attack on Kyiv kills three"* was
  reading as a subject mention. It lives **outside** `CATEGORIES` and can
  never CREATE a category: **"Bus crash kills three" is not a conflict.**
  Evidence that something happened is not evidence of what happened.

| headline | before | after |
|---|---|---|
| Shark attack closes beach | CONFLICT HIGH | **OTHER LOW** |
| Panic attacks: research | CONFLICT HIGH | **OTHER LOW** |
| Attack on Kyiv kills three | CONFLICT MEDIUM | **CONFLICT HIGH** |
| Bus crash kills three | — | OTHER LOW |
| Drone attack damages refinery | CONFLICT HIGH | CONFLICT HIGH |
| Code 100 alert | CONFLICT HIGH | CONFLICT HIGH |

### Also found by tests

- **Merged cards showed an arbitrary headline.** Three publishers filing
  in the same minute left the displayed wording tied and unbroken, so the
  card could differ between renders. Tie-break on source name.
- **A non-`finally` cleanup turned one broken test into two.** A desk
  test whose candle removal sat after its asserts leaked a GOLD row into
  another file's count — the second time this exact cascade has happened.

### Unchanged, and deliberately

`VALIDATED_DIRECTIONS` is still `{}`. Direction is UNKNOWN everywhere,
which is a **successful result and not a missing answer**. News reaches
no executor, no planner and no council — asserted on the import graph
and the call sites, never on the text of a file.

## 5.57 — the news engine: a keyword may not be a trading signal

**SCHEMA CHANGE — the migration is at the end of this entry.**

### The defect

    "attacked" → CONFLICT/HIGH → BTC BEARISH

Four claims in one chain, and only the first had any evidence behind it.
A keyword can support *"an event of this kind may have happened"*. It
cannot support *"this instrument falls"* — and welding the two into one
sentence let the weakest link inherit the strength of the first. That is
how a story about schools reopening in Gaza reached a live desk as a
bearish BTC bias, and how a feature about marriage customs moved oil.

**So the chain is broken into four answers, each with its own right to be
UNKNOWN:** what happened (`event_type`) · how big (`severity`) · which
markets and how (`asset_map`) · which way it moves (`market_direction`).

### Severity is not direction

Two vocabularies, never mixed. `impact_class` is **LOW · MEDIUM · HIGH ·
CRITICAL** and says how big the EVENT is. Direction is **BULLISH ·
BEARISH · NEUTRAL · UNKNOWN** and says where an instrument goes. **A
CRITICAL event with UNKNOWN direction is the normal case**, not a
degraded one: a refinery burning is unambiguously a big event and still
does not tell you where oil closes. The severity chip is never coloured
by a direction, because a reader who sees red and thinks "sell" has been
told something nobody knows.

CRITICAL is reserved for events that change the state of the system
rather than move it — a nuclear detonation, a closed Strait of Hormuz, a
declared war. Escalation words lift LOW→MEDIUM→HIGH and **stop there**:
if "escalates" could reach CRITICAL, the top of the scale would be
reached by adjective inflation within a fortnight.

### The direction gate, and why it is empty

`news_facts.VALIDATED_DIRECTIONS` is empty, **and a test keeps it empty.**
An entry is a claim that a measured, out-of-sample population supports a
direction for one event type on one instrument. No geopolitical rule here
has ever been scored against a filled trade, so by the Evidence Law
(n>=20 to believe, ~100 to judge) the honest per-asset direction is
UNKNOWN. The registry exists and the code path that reads it exists, with
nothing in it: **an empty gate that is wired up is a promise the next
person can keep; a comment saying "one day" is not.**

The stated conventions are not deleted — they are demoted. They render as
`implication`, labelled *"a convention, not a measurement"*, beside the
UNKNOWN direction. The information stays; the authority does not.

### Asset mapping is explicit, and every entry says why

Two relevance classes, because they are two different claims. **DIRECT** —
the event physically involves this market: a drone that hits a refinery
is an oil supply event, which is not an opinion about sentiment.
**CONTEXT** — a stated convention or sentiment link, weaker and labelled
weaker. Every entry carries its own reason string, because *a list of
symbols cannot say why any of them is in it* — which is exactly how a
story about schools reached BTC.

### Deduplication across publishers

`url` dedups one publisher re-posting; it could never group three outlets
on one strike, and **five copies of one fact read as five facts**. The
first attempt keyed on an exact stem set and failed its first real test —
Reuters' *"Drone attack damages Moscow oil refinery, Russian officials
say"*, the BBC's *"Moscow oil refinery damaged in drone attack"* and Al
Jazeera's *"Russian refinery near Moscow damaged by drone attack"*
produced THREE rows.

Measured on those headlines: same-event pairs score Jaccard **0.60-0.67**
on word stems, different events **0.33 and below**. The threshold sits at
0.5 with margin on both sides, and the margin is the reason to prefer it
to a cleverer metric nobody can check.

One veto: **the actors must not be named in a different order.** "Israel
strikes Iran" and "Iran strikes Israel" share every word and score 1.0.
Merging them would not lose an event — it would attribute one country's
act to the other.

Corroboration raises **confidence in the EVENT** and nothing else. Not
severity (five outlets on one strike is still one strike) and never a
direction (agreement about what happened is not evidence about a price).
`confidence` is rendered with what it means attached: *in the event, not
in a price*.

### Freshness, and the two absences

Four states measured from **publication**, not ingestion — a feed that
fetched an old article five minutes ago has old news:
**CURRENT** (<=1h) · **RECENT** (<=6h) · **STALE** (<=24h, shown but never
as "now") · **HISTORICAL** (>24h, withheld). A future timestamp is
`UNKNOWN`, not fresh: a broken clock is not news, and guessing fresh is
the dangerous guess.

Historical rows are **counted, not silently dropped** —
`historical_suppressed` is on the payload and on the page, because a
suppression nobody can see is indistinguishable from an empty feed.

And the two absences stay apart: `covered: false` means **no headline can
reach this asset at all** (a gap in the rules), which is not the same as
an empty `facts` list (a quiet day), which is not the same as a STALE
feed (UNKNOWN). Missing news is never LOW.

### Two bugs found by the tests that were written for other things

- **One key carrying two facts.** `market_direction` and `_implication`
  both returned `why`, and both are spread into one dict — so the
  convention's sentence silently **overwrote the explanation of why
  direction is UNKNOWN**. The losing fact was the safeguard. Now
  `direction_why` and `implication_why`.
- **Rows added in one batch were invisible to their own dedup.** The
  session is `autoflush=False`, so three publishers arriving in one fetch
  — the normal case — deduped against nothing.

### Files

`app/services/news_facts.py` (new) · `app/services/geo_news.py` ·
`app/models/trading.py` · `app/routers/api_v1.py` (`GET /api/v1/news/facts`)
· `app/routers/intel.py` · `app/templates/dash/_news_facts.html` (new) ·
`app/templates/dash/desk.html` · `scripts/reclassify_geonews.py` ·
`tests/test_news_facts_557.py` (new, 24 tests).

The desk card is now the **calendar figure only**; the geopolitical half
moved whole into the NEWS block, because one card could show a released
number OR a war headline and whichever lost was invisible.

`scripts/reclassify_geonews.py` also stops answering a missing table with
forty lines of SQLAlchemy internals — read at a shell, mid-deploy, by
someone who then has to debug our traceback before they can run our
instructions. It now verifies its own writes and exits non-zero if rows
did not receive structured fields: **"the script completed" is not
evidence.**

### Safety boundary

News is evidence. It places nothing, modifies nothing, bypasses no
council or planner gate, and manufactures no entry, stop or target. A
test asserts this on the **import graph and the call sites**, not on the
text of the file — the first version grepped for the word "executor" and
failed on its own docstring saying it reaches no executor.

### Migration

    ALTER TABLE geo_events ADD COLUMN IF NOT EXISTS event_type VARCHAR(32) DEFAULT 'OTHER';
    ALTER TABLE geo_events ADD COLUMN IF NOT EXISTS geography JSON;
    ALTER TABLE geo_events ADD COLUMN IF NOT EXISTS entities JSON;
    ALTER TABLE geo_events ADD COLUMN IF NOT EXISTS status VARCHAR(16) DEFAULT 'UNKNOWN';
    ALTER TABLE geo_events ADD COLUMN IF NOT EXISTS confidence VARCHAR(16) DEFAULT 'UNKNOWN';
    ALTER TABLE geo_events ADD COLUMN IF NOT EXISTS evidence VARCHAR(500) DEFAULT '';
    ALTER TABLE geo_events ADD COLUMN IF NOT EXISTS asset_map JSON;
    ALTER TABLE geo_events ADD COLUMN IF NOT EXISTS event_key VARCHAR(64) DEFAULT '';
    ALTER TABLE geo_events ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ;
    CREATE INDEX IF NOT EXISTS ix_geo_events_event_type ON geo_events (event_type);
    CREATE INDEX IF NOT EXISTS ix_geo_events_status ON geo_events (status);
    CREATE INDEX IF NOT EXISTS ix_geo_events_event_key ON geo_events (event_key);

Then **`python scripts/reclassify_geonews.py`**, which backfills every
structured field on existing rows and reports what it wrote. The startup
schema guard refuses to serve on a missed ALTER and names it, so a
half-migrated platform says so on every page rather than 500-ing below
the fold.

## 5.56 — the other ten markets

`reclassify_geonews.py` printed the box's real list for the first time:
**ten covered, ten not.** Naming them is what made them fixable — a count
of blind assets cannot be acted on, which is why that report prints names
rather than a number.

**Covered now, each mirroring a peer already in the table — no new claim
is made by any of them:**

- **LTC, SOL, XRP** mirror BTC and ETH. Risk assets, same sign.
- **NVDA** mirrors US100: a Nasdaq mega-cap, and in SANCTIONS as well,
  because export controls are the most direct geopolitical channel it has.
- **AUDUSD, NZDUSD** mirror EURUSD and GBPUSD — risk-off bids the dollar
  against them. They join EURUSD in MONETARY and stay OUT of CONFLICT,
  exactly as the FX majors always have.
- **US10Y** is **the YIELD**, decided once and recorded in
  `docs/OPEN_ITEMS.md` C10 (2026-09-02), after the broker's UST10Y candles
  turned out to be the T-NOTE PRICE and the two were being read as one
  series. Flight to quality bids the note, so the yield FALLS: risk-off is
  BEARISH. The citation is in the code because the sign inverts if anyone
  re-reads the name as a price, and **an inverted bias is not a degraded
  one**. The test states the premise, not just the answer.

**Three refusals, each naming the two legs that cancel:**

- **USDJPY** — risk-off bids the dollar and the yen.
- **USDCHF** — the franc is the other classic safe haven.
- **USDCAD** — risk-off bids the dollar, but the conflict causing it lifts
  oil, which bids the loonie. Neither leg reliably wins.

A refusal is only honest if it says what cancels out. "No convention" with
no reason is indistinguishable from an oversight — which is exactly what
ETH and DXY looked like for two releases.

The coverage invariant is now pinned to the twenty symbols the running
platform reported. Two earlier versions checked a constant instead — first
the other rules table (v5.54), then `DEFAULT_SYMBOLS` (v5.55) — and both
agreed with themselves while the desk carried symbols neither had heard of.

No schema change.

## 5.55 — DXY, the list that was too short, and a topic word is not an event

Three findings, all from Shyam reading one page.

### "DXY main for geopolitical is it sir"

It is, and it was invisible. The dollar index is the most geopolitically
reactive instrument on this desk and no category listed it. Added to
CONFLICT, SANCTIONS and MONETARY, with **RISK_OFF → BULLISH** — the
documented inverse of EURUSD, which has sat in that table pointing the
other way since v5.50.

### The invariant was checking two thirds of the board

v5.54 anchored coverage to `DEFAULT_SYMBOLS` — **eleven names in a
constant, while the desk was offering twenty.** `desk.tracked_symbols`
returns every symbol with stored candles, and the platform carries more
than its core universe. So the test written to end blind assets could not
see DXY at all, and a human found it the same way he found ETH.

**This is the v5.54 mistake one level up.** That release fixed an
invariant that compared two rule tables to each other; this one was still
comparing rules to a *list of rules* instead of to what the platform
actually does. A hardcoded universe cannot report a symbol nobody
remembered to hardcode.

- `coverage(db)` reads the live list and **names its source**. With no
  session it falls back to the constant and says so — a report that
  silently narrows its own scope is how this was missed the first time.
- `reclassify()` and `scripts/reclassify_geonews.py`: `affected_symbols`,
  `severity` and `direction` are frozen at INGEST, so adding a symbol to a
  category does nothing for headlines already stored. Without it the new
  rules look undeployed until the next headline arrives. Idempotent — the
  classifier is pure.

### "War and inflation redraw marriage terms in Iran" → BULLISH oil

A social feature about marriage customs, matched on `war`, scored
CONFLICT/HIGH. The Gaza fault again in a different shape: no retrospective
marker, so the v5.53 branch could not help.

**The distinction is objective, and it is not "what the sentence means" —
it is which pattern matched.** Some of CONFLICT's words report an ACT
(strike, missile, invasion, bombing); others merely name a SUBJECT (war,
troops, nuclear, terror). A headline matching only subject words has
reported no event, and **a bias is a claim about a move**, so there is
nothing for the convention to apply to. Direction UNCLEAR, severity
capped — the same verdict as the retrospective case and for the same
reason: the classifier cannot tell whether anything happened.

**The real events keep their words.** Every bare noun in `WEAK_ALONE` has
its act-form listed in CATEGORIES — "declares war", "at war", "troops
mass", "nuclear test", "terror attack" — which matches alongside the noun
and lifts a genuine event straight back out of the branch. A test replays
nine live headlines and asserts every one still scores HIGH/RISK_OFF.
Blinding the feed to a war declaration to silence a marriage feature would
be a far worse bargain than the one this fixes.

No schema change.

## 5.54 — NOT COVERED is not NOTHING HAPPENING

**Shyam picked ETH on the desk and got one calendar line** — a scheduled
Goolsbee speech, bias UNKNOWN. Nothing on that page said a geopolitical
headline *could not* have appeared there. ETH was in no category in
`geo_news.CATEGORIES`, so however loud the world got, no headline could
ever attach to it — and the desk rendered that exactly like a quiet day.

**This is the BTC bug again.** BTC shipped in v5.50 with a stated
convention and in no category, so a war headline could never reach it.
That one was caught by a test. This one was caught by a human picking a
symbol — which means the test was asserting the wrong thing: it checked
that the two TABLES agreed with each other, and they did, while **four of
the platform's eleven tracked symbols were invisible to the feed**
(ETH, NAS100, GBPUSD, USDJPY).

- **`covers(symbol)` and `coverage()`** — the two absences are now
  different objects, because they are different facts: *the feed was
  consulted and had nothing* is a quiet day; *the feed cannot see this
  asset* is a gap in the rules. ABSENCE IS NOT ZERO.
- **The desk says `🌍 geopolitical feed DOES NOT COVER USDJPY`** and names
  the reason, instead of leaving a permanently blind asset looking calm.
- **The invariant is now anchored to `DEFAULT_SYMBOLS`**, not to the other
  table: every tracked symbol is covered, or it states why it is not.
- **ETH mirrors BTC** (a risk asset); **NAS100 mirrors US100** (the same
  index under another broker's name); **GBPUSD mirrors EURUSD**, joining
  it in MONETARY. The FX majors stay out of CONFLICT, where they have
  always been — widening a rule to close a gap somewhere else would have
  changed a deliberate decision as a side effect, and a test that existed
  to protect that decision caught the attempt.

**USDJPY is uncovered on purpose and says so.** Risk-off bids the dollar
AND the yen — two safe havens on opposite sides of one pair — so the
convention that works for EURUSD has no defensible sign here. Inventing
one to avoid printing UNKNOWN is the failure this module spends its whole
docstring guarding against. `NO_CONVENTION_REASON` carries the sentence.

No schema change.

## 5.53 — the conflict word that was describing the past, and one version string

**SCHEMA CHANGE — see the migration note at the end of this entry.**

### The headline

Shyam's desk showed, beside BTC:

> HEADLINE · HIGH · CONFLICT
> *"Gaza's children return to classrooms after years of Israeli attacks"*
> **bias BEARISH**

The headline is about schools reopening. It matched `attacks` — a word
sitting in a subordinate clause that names the background — and a keyword
matcher cannot see a clause. `geo_news.py` had predicted this in its own
docstring ("it cannot read a sentence, only spot a word") and printed the
disclosure faithfully underneath. **A correct label on a wrong bias is
still a wrong bias.**

**The fix is not a second guess at the direction.** This is not a
de-escalation story either: "after years of attacks" asserts nothing about
anything easing, so flipping it to RISK_ON would be a second error with
the same cause. What a retrospective marker establishes is narrower and
objective — *the matched word may not refer to a current event, and this
classifier cannot tell.*

- **`RETROSPECTIVE`**, a new table beside the others. Direction becomes
  **UNCLEAR**, and severity is capped below HIGH: an event we cannot date
  is not an emergency. UNKNOWN ≠ any direction (Freshness Law).
- **A present-tense claim outranks it.** Escalation and de-escalation words
  assert something about *now*, so either settles the tense: "ceasefire
  holds after years of war" is a ceasefire.
- **The list is deliberately narrow.** A miss costs a labelled UNKNOWN;
  over-matching costs the Code 100 headline. A test replays every live
  headline this module was built for and asserts none of them match.
- **`bias_for` no longer prints one sentence for two facts.** UNCLEAR
  returned "BTC has no stated risk convention" — BTC has one; what was
  missing was the direction to look it up with.

### The verdict was stored as prose

`news_lens._geo_direction` recovered the classifier's verdict by searching
`mapping_note` for the substring `"RISK_ON"` — **grepping the words instead
of rendering the branch**, the anti-pattern this repo already named. It
could not represent a third state, so UNCLEAR round-tripped to RISK_OFF:
an unreadable headline resolving to a confident side, the one outcome it
must never produce. `GeoEvent.direction` is now a column. Rows written
before it fall back to the old reading once, labelled, never guessed at.

Also: **an UNKNOWN-bias headline never displaces a released figure.**
Severity ranks importance; it does not make an unreadable line worth more
than an arithmetic one.

### The version string, corrected

v5.52 added `app.__version__` "because the platform had no version marker".
**It had one** — `app/version.py`, since v4.33, rendered on every page as
`app_version`. I grepped three files and called it a search. The real
defect was never a missing marker: **nobody bumped the existing one.**
Releases 5.48 through 5.52 all shipped with it reading `5.47`, which is why
Shyam's desk showed **v5.47 while running 5.52** — precisely the failure
`version.py`'s own docstring warns about, committed by the five releases
that came after it.

- `app.__version__` is now an **alias** of `app.version.VERSION`. One
  number, two names, never two numbers — a test asserts they are the same
  object, and that the FastAPI app and the rendered page agree with it.
- A test asserts the desk **renders** `v{VERSION}`. The number a human
  reads aloud is the number under test; that is the entire point.
- An instruction in a docstring is not a control. The version is tied to
  the newest heading in this file, which a release cannot skip.

### A fixture that depended on import order

`tests/conftest.py` deleted the test database and then relied on
`init_db()` running as a **side effect of importing `app.main`**. Any test
that imported `app.main` first left the fixture deleting the file *after*
the schema was built, with the pool still holding a connection to the
unlinked inode. The symptom was `attempt to write a readonly database` from
the seeder — a message that points at permissions, which were never the
problem. It now disposes and builds explicitly; both are idempotent.

### Migration

One new column. The startup schema guard will refuse to serve and name it
exactly, so a missed ALTER is DOWN and not a silent 500:

    ALTER TABLE geo_events ADD COLUMN direction VARCHAR(16) DEFAULT 'UNCLEAR';
    CREATE INDEX ix_geo_events_direction ON geo_events (direction);

The column is **NULL by default, deliberately**. The first version defaulted
it to `UNCLEAR`, which made *no verdict was ever stored* and *the classifier
read this and could not tell* the same word — one word carrying two facts,
and it broke within the hour: every row written by a helper that predated
the column arrived as UNCLEAR, so a Code 100 alert was read as unreadable
and dropped behind a calendar figure. Existing rows stay NULL and are read
through the labelled fallback until their next classification, never
re-guessed.

## 5.52 — a version marker, because a failed build is silent

**Shyam ran the post-deploy version check and got
`AttributeError: module 'app' has no attribute '__version__'`.** That
command was mine, carried over from AI Helper where the law was learned;
this platform had no marker at all, and `main.py` carried a hardcoded
`"1.1.0"` that had not moved in fifty releases.

The law it serves is worth more than the line of code: **a failed
`docker compose up --build` leaves the OLD container running.** Every
symbol the new code added then raises an ImportError or AttributeError
that reads exactly like a bug in the code. It is not — it is yesterday's
image, and the two have nothing in common except how they look at a
terminal. Reading the version INSIDE the container, before anything that
uses the new code, separates them in one line.

- **`app.__version__`** in `app/__init__.py`, with the reasoning beside it.
- **`main.py` reads it** instead of holding its own literal. Two places to
  update means one is stale, and the stale one is whichever a human is
  reading at the time.
- **A test ties it to the newest `## <version>` heading in this file** —
  the one thing a release cannot skip. A marker nobody updates answers
  confidently and wrongly, which is worse than not answering.
- **A test asserts `import app` stays cheap** — no settings, no database,
  no router import. The check runs on a box where something is already
  broken, so it must not depend on the things that are failing.

The post-deploy command, now that it works:

    docker compose exec -T app python -c "import app; print(app.__version__)"

No schema change.

## 5.51 — the forecast row: a board at 0% coverage still knows something

**Shyam's live board read `Coverage 0% — 0 released · 0 scheduled · 27 no
figure · 2 not in window`, and every one of those 27 rows was printing a
`previous` and an `expected`.** The scorecard was honest about what it did
not have and silent about what it did. 27 stored consensus figures is not
nothing; refusing to say what they imply is not caution, it is withholding.

- **`expected_implies` per row** — the SAME fixed `direction()` rule, applied
  to `expected` vs `previous` instead of `actual` vs `previous`. It needs no
  `actual`, which is why it works on this box today. An absent `expected` is
  **UNKNOWN, never NEUTRAL**: "no consensus published" and "consensus equals
  previous" are different facts and must not print the same word.
- **A 🔮 forecast row per category**, with its own `forecast`, `forecast_n`,
  `forecast_bullish`, `forecast_bearish`. It is **counted separately and
  never enters `verdict`**, which stays a statement about releases. The day
  the actuals start arriving, the two must not be readable as one number —
  a result and a forecast merged into one word is a claim nobody can check.
- **Labelled on the page as "consensus vs previous, not a result"**, because
  a direction in a results table is read as a result unless it says otherwise.

No schema change — both fields are computed from rows already stored.

**Tests.** `test_the_forecast_never_leaks_into_the_results_verdict` builds the
case that separates them: a figure that ROSE (USD bearish) against a forecast
that it would FALL (USD bullish), and asserts the two verdicts disagree.
`test_forecast_row_spans_the_table_exactly` counts header cells against the
summary row's `colspan` — the first version of that row sat one column short
and put the verdict under `vs expected`, looking entirely plausible; a summary
row is positioned by arithmetic nobody re-checks, so a test re-checks it.

## 5.50 — the news the calendar cannot carry

**Shyam pasted an Iranian "Code 100" alert, State Department warnings and a
cancelled Camp David trip, and asked why the desk knew nothing.** It could
not. The only feed behind the desk was `ff_calendar_thisweek.json`, which
carries scheduled economic releases. **A war is not a data release**, so on
the most dangerous day of the year the headline line was structurally blind —
and looked calm while being blind, which is worse than showing nothing.

- **`GeoEvent` + `app/services/geo_news.py`** — a second, clearly separate
  feed. Publishers, keywords, categories, severities and market conventions
  are all **tables at the top of the file**; adding one is an edit there and a
  test, never a change to the classifier.
- **`POST /webhooks/brain/geonews`** (brain secret) and
  **`scripts/push_geonews.py`**, run from cron like the calendar push. It
  follows no link and fetches no article body — headline, source, URL, time.
  A run where every feed failed **exits non-zero**, because a silent fetcher
  makes a dead feed look exactly like a quiet world.
- **On the desk**, beside the asset, with `kind` on every line: **FIGURE**
  (arithmetic, a released number vs its own previous) or **HEADLINE**
  (inference, a keyword match). Both are carried; severity decides which is
  shown.

**Three things the tests decided, not the design:**

1. The first classifier read *"Iran issues Code 100, its highest armed forces
   alert"* — the headline that prompted the whole feature — as **OTHER**,
   because the patterns said "military alert" and the world said "armed forces
   alert". Every pattern added since comes from a headline Shyam actually
   pasted.
2. **A tie goes to the HEADLINE.** The first rule was `geo > calendar`, and a
   HIGH scheduled release hid a HIGH war headline — the exact blindness this
   arm ends. Not a preference for the weaker claim: the calendar item already
   appears in three other places on the desk, and the geopolitical one has no
   other home. The figure is carried directly beneath it.
3. `"Flooding near a refinery"` is **not** a low-severity disaster — "refinery"
   is ENERGY and "evacuation" escalates. The rules were right and the test was
   wrong.

**Its authority is lower than a number's, and it says so on every render.** A
keyword match cannot read a sentence, only spot a word, and *"Iran and Israel
agree ceasefire"* shares its vocabulary with *"Israel strikes Iran"* — hence a
de-escalation list that flips the direction without changing the category. The
market conventions (conflict lifts gold and oil, risk assets fall) are
**stated and labelled as stated**, not measured on this system's data.

An unclassifiable headline attaches to **no** market rather than to all of
them, and a feed that has never run reads **UNKNOWN — "silence here is not a
quiet world"**, never calm.

**It gates nothing.** No engine reads it, it reaches no executor, v7 and v18
do not consult it.

Tests: `tests/test_geo_news_550.py` (28). **SCHEMA: one new table,
`geo_events` — `create_all` on restart, no ALTER.** New route and a new
script → build without cache.

**To turn it on**, add to cron on the box. This deployment is docker, so the
script runs inside the app container (it ships there — the Dockerfile copies
`scripts/`) and posts to the app beside it:
`*/15 * * * * cd /srv/brotherbot && docker compose exec -T app python scripts/push_geonews.py >> $HOME/geonews.log 2>&1`
Until it runs the desk says the feed has never posted, which is the honest
state and not a fault.

## 5.48 — the macro board moved to /macro, says WHY a cell is empty, and makes one dated call

**Shyam: "bring this macro page under /macro news, make this full table with
live data because it show most unknown, add one prediction and keep record how
prediction works."**

- **Moved.** The scorecard now renders on **`/macro`** (Macro & News), under
  the news it is about. `/desk/macro` **308-redirects** rather than 404ing —
  the URL is in the nav history, a browser and at least one handoff.

- **"Mostly UNKNOWN" was two causes, and only one was ours.**

  **Ours, fixed:** the board filtered `event_time <= now`, so it could only
  ever show the PAST — and an indicator with no past release simply vanished
  into a footnote. With a `ff_calendar_thisweek.json` feed, early in the week
  almost nothing had released and most of the table was *absent*, which reads
  as broken. Every indicator now always gets a row carrying its own **STATE**,
  and the window looks ±(45 days back, 9 days ahead) so this week's scheduled
  releases show as `SCHEDULED` with their date.

  **Not ours, and not inventable:** a monthly indicator releases once a month
  and a one-week feed cannot contain 45 days of them. The store fills as the
  weeks accumulate, provided the hourly post keeps running. No display change
  conjures a release that was never posted.

  So the fix is that the reader is now told **which kind of absence** it is —
  `RELEASED` · `SCHEDULED` · `NO_FIGURE` · `NOT_IN_WINDOW` — because "not
  released yet", "released with no figure" and "never posted to us" have three
  different fixes and one word for all three is what made the board
  unreadable. A **coverage** line says what share is carrying a real figure.
  **No cell is ever filled by inference; UNKNOWN stays UNKNOWN.**

- **One dated, falsifiable call** (`macro-prediction-v1`): the USD direction
  over 7 days, from the board, by a rule fixed in code and printed on the
  page. Each CATEGORY votes once — not each row, or five housing prints would
  outvote one payrolls print. Under three voting categories it answers
  **UNKNOWN, not NEUTRAL**: neutral is a reading, UNKNOWN is the absence of
  one. Confidence is **evidence completeness, never certainty** — it moves
  only with coverage, and a unanimous board reports the same confidence as a
  split one.

  It is **recorded before its horizon closes** (`macro_predictions`) and
  scored after, against **DXY's own stored daily candles**. No candle →
  `UNSCORABLE`, never a guess. A move inside ±0.15% → `FLAT`, because scoring
  noise as a hit is how an accuracy figure becomes a lie. A non-directional
  call is never scored. Misses are listed beside hits, and the hit rate is
  shown with its n and the label **"n<20 is luck, not a result."**

  **It decides nothing.** No engine reads it, it gates nothing, it reaches no
  executor. `docs/MACRO_PREDICTION.md` records the rule in full, why 0.33 was
  chosen over 0.34 (a clean 2-1 majority fell just under and the rule could
  only ever speak on a unanimous board), the three refusals built into
  scoring, and the four conditions that would have to hold before this could
  ever gate anything.

Tests: `tests/test_macro_prediction_548.py` (27). **SCHEMA: one new table,
`macro_predictions` — `create_all` creates it on restart, no ALTER and no
manual step.** Routes changed → build without cache.

Known, pre-existing, untouched: `test_screen_honesty_516.py::
test_no_ema200_and_withheld_trend_are_different_states` fails on this branch
and fails identically with these changes stashed.

## 5.47 — the soak is COMPLETE: the review reading, and the macro scorecard

- **`docs/SOAK_REVIEW_2026-09-17.md`** — the platform session's reading
  of the ten records for the human review: the week per dimension, the
  three read-first items (EXEC02, V7ATTR01, the INC-0013 twins), what
  was proved and what could not be separated, open items by owner. It
  computes no verdict; the bot side's REAL MONEY NO-GO stands.
- **Macro scorecard** (`/desk/macro`, `GET /api/v1/macro/scorecard`) —
  Shyam showed a "key data ahead of the Fed" sheet and asked whether the
  bot should know more news. The platform already stores every USD
  release the brain posts, with expected / previous / actual. This
  renders them the way the sheet does: per category, latest vs previous
  vs expected, USD Bullish / Bearish / Neutral by a FIXED, disclosed
  direction rule per indicator (higher payrolls, CPI, ISM are USD+;
  lower unemployment, claims are USD+), UNKNOWN when not released, a
  category verdict that counts and says n, provenance and calendar age
  on every row. **A display and a read-only fact feed. v7 and v18 do
  not consult it**: macro narrative belongs in the evidence tables
  before it may gate anything (V7 plan, Model Lab law).

Tests: `tests/test_macro_scorecard_547.py`. No ALTER. Routes added →
build without cache.

## 5.46 — the market mirror, cherry-picked: four read-only GETs for a read-only key

The AI Helper window wrote commit 572e0c3 on `claude/epic-euler-4k1gl1`,
cut from v5.24. Merging that branch would have downgraded the platform
and collided in `api_v1.py`, where both branches added endpoints. The
commit is cherry-picked onto v5.45 instead; the one conflict was two
pure additions (the v5.43 news feed and the mirror) and both are kept.

What it adds, unchanged from the author's commit, read in full first:

- **`GET /api/v1/market/candles`**, **`/market/snapshot`**,
  **`/market/desk`**, **`/outlook`** — each calls the service the
  dashboard already calls (`closed_only`, `build_decision_snapshot`,
  `brief.level_ladder`, `desk_view`, `outlook.board`) and computes
  nothing new, so a reader and the page cannot disagree about one
  instant. Read-only twice: GET, and the `api_user` dependency (a key
  with no permissions at all reads it; the test proves that).
- **Nothing invented:** quote state is always UNAVAILABLE with bid and
  ask present and null (this platform has never stored a tick); no
  candles is `count 0, age_min null`, never a fresh-looking empty list;
  an unknown timeframe is a 400 that names the known ones; every
  timestamp leaves with `+00:00` (SQLite hands back naive datetimes and
  a bare ISO string is read as local time — the clock incident in
  miniature). The desk lanes travel with their PAPER RESEARCH label;
  the snapshot carries a `methodology` block naming swing 3 and a
  simple-mean ATR as the platform's, not Pine's.

Constitution check before the pick: no path from these routes reaches
an order, a signal or an executor; no threshold moved; no LLM anywhere
in a decision path (the AI Helper is a READER of this platform, never a
writer — its ForexFactory feed is its own, the platform's calendar
stays the brain's hourly post, one writer). The only edit to the
author's code is the docstring's version label (it said v5.25).

Tests: `tests/test_api_market_mirror.py` (61, the author's). No ALTER.
Routes were added, so the deploy builds without cache.

## 5.45 — the calendar the bots ask is watched, because its silence now costs them

On 2026-09-16 the bot side went live, at Shyam's gate, with v7's NEWS01
gate reading `GET /api/v1/news/state` on every alert. UNKNOWN from this
platform blocks every v7 entry, and the platform answers UNKNOWN once
the calendar's last post is older than 180 min (Freshness Law). A dead
calendar here is now a visible cost there, and they asked for the alarm.

- **Watcher `news_feed_age`** (ninth, on `/admin/engineering` and in the
  soak's dimension 6): GREEN under 90 min since the last calendar post,
  AMBER after one missed hourly post so the alarm precedes the cost,
  RED past 180 min with a HIGH incident titled for what it costs —
  "calendar dead — every v7 entry blocks as News UNKNOWN" — and UNKNOWN
  before any post is logged. Measured from the webhook log, never
  inferred from event dates. Resolves itself on the next post.

Recorded (OPEN_ITEMS): the platform is now ON v7's live path as a
witness. A restart of this app is ~20 s of News UNKNOWN on every v7
alert, by design; deploys avoid the minute around a session open.

Tests: `tests/test_news_feed_watch_545.py`. No ALTER.

## 5.44 — record #8: the re-posted levels were counted as duplicates; decision_id lands

- **exec_update rows are counted apart.** The bot side re-posted the 222
  earlier closes with `exec_update: true` as agreed; dimension 4 read
  103 of them as duplicate outcomes because it grouped by (signal,
  ticket) without looking at the flag. They are updates by contract
  (v5.42: a new row, never an overwrite). Counted apart, named in the
  detail line, never a finding.
- **decision_id is an identity.** v7 rows now carry `decision_id`
  (16 hex of sha256 over login:signal_id:status:msg:ts, computed once
  per record). The same record re-posted keeps its id → one row; a
  second evaluation carries a new ts and a new id → two rows, and
  dimension 4 names the finding, as agreed with the bot side.

Recorded, not changed (OPEN_ITEMS): the market clock does not know the
broker's daily breaks, so at 22:00–22:20 UTC the feed diagnosis calls
gold, silver, the indices, oil and DXY "stopped" together every weekday
— honestly labelled CANNOT SEPARATE, but a blind spot with a falsifier.

Tests: `tests/test_two_witnesses_542.py` (+2). No ALTER.

## 5.43 — a news state the bots may ASK: CLEAR / BLOCK / UNKNOWN, fail closed

Shyam: "can you set news". The gate itself is v7's (NEWS01, three-state
proposal, not applied) and stays theirs. What the platform can be is a
SECOND CALENDAR WITNESS: a deterministic, read-only reading the bots
may ask, one that is allowed to say UNKNOWN. No LLM anywhere near it.

- **`services/news_state.py`** — per symbol: CLEAR (fresh calendar, no
  HIGH event mapped to the symbol inside the window), BLOCK (a HIGH
  event mapped to the symbol within 30 min either side, 45 min for USD,
  EUR, GBP, JPY, CHF events — released events count, post-release
  minutes are as violent), UNKNOWN (calendar empty, no post ever
  logged, or the last post older than 3 h). UNKNOWN blocks exactly like
  BLOCK. Every reading carries source, timestamp, freshness, authority,
  meaning and a 5-minute expiry (Freshness Law) — a reading older than
  its expiry is not a reading, the bot re-asks.
- **`GET /api/v1/news/state?symbols=GOLD,SILVER`** — readable with an
  API key or the brain secret; nothing writes. Symbols canonicalise
  (XAUUSD → GOLD).
- **`/desk/news-state`** — the same reading rendered with its provenance
  strip, so "the bot was told CLEAR" is a screen, not a log grep.
- **The calendar post is now logged** (`/webhooks/brain/news` writes a
  WebhookLog): the FETCH clock. Before this, a feed that stopped posting
  could read fresh forever off rows dated in the future.

Consumption is the bot side's decision, after the soak: their gate reads
this as one witness beside its own fetch — CLEAR only when both say
CLEAR, BLOCK if either says BLOCK, UNKNOWN if either says UNKNOWN. Two
calendars agreeing is the standard; this one is a witness, not the judge.
The platform gates nothing on it: the planner's NEWS gate keeps reading
`news_lens.symbol_news` unchanged.

Tests: `tests/test_news_state_543.py`. No ALTER.

## 5.42 — the bot side's answers change four rulers; the platform's own inference goes on record

The bot side answered every record-#7 item from code and a probe on the
52901228 terminal (brother-developer bea512a). Four of the answers were
about the platform's rulers, not their data:

- **Two arms are not a duplicate.** The "SS-SELL posted twice" was one
  BSv7 row and one BSv18 row of the same Pine id. Dimension 4 now keys
  duplicate decisions by (signal, SYSTEM, status); the ref names the
  arm. The SS-BUY case stays a finding: v7 evaluated one alert twice
  from two deliveries 11 s apart.
- **v18 stops are computed, never Pine's print.** `compute_sltp` pads the
  stop by ATR, so "broker stop vs printed stop" disagrees by design on
  every v18 fill. Dimension 5 now compares the broker stop with the
  executor's PLACED stop (`exec_sl`, live on the mirror since 15 Sep
  19:17Z) and falls back to the print only when the executor sent
  nothing — and says which reference it used.
- **One ticket under two users is a twin, named once.** The EURUSD stop
  finding printed twice because two broker rows carried the ticket under
  two users. That is the v5.23 shape (two writers on one terminal);
  dimension 5 names it `trade_twin_across_users` once instead of two
  stop findings. The reporter attaches to whichever terminal the
  MetaTrader5 package finds when `BB_MT5_PATH` is empty — one reporter
  per terminal, each with its path set.
- **A re-posted close with `exec_update: true` is a NEW row.** The 222
  closes stored before the exec fields existed can be re-posted; the
  ingest gives such a row its own identity, stores it once, never
  overwrites the first, and readers take the newest.

**The hit check** now shows `exec_sl`, `exec_tp` and where `close_price`
sits against the printed levels (AT_TP1 / AT_SL / BETWEEN / BEYOND), and
replays the executor's own levels beside the print. A row whose printed
levels say SL while the executor's levels replay to TP1 and the executor
says TP reads AGREE with "ladder vs print, not a fault" — like with like.

**On record.** The platform session read four orphan broker tickets as
"the join key is wrong" because they sat 2–60 numbers from mirror
tickets. The probe shows they are 52834417 (v7) fills of the same Pine
alerts on the broker's shared sequence; the v18 join is fine. The open
question is why the v7 COMMENT join missed them (V7ATTR01, bot side).

Tests: `tests/test_two_witnesses_542.py` (5). No ALTER.

## 5.41 — PLAT01: a stale UNIQUE index is code ahead of its migration

Production `/register` returned 500 for every new user. The bot side
found it with a read-only `\d bot_settings`: the per-bot migration
(release 2.x, "Per-bot settings") dropped a CONSTRAINT named
`bot_settings_user_id_key`, but what the database had was a unique INDEX,
`ix_bot_settings_user_id`, from the days of one row per user. The DROP
was a no-op, the index survived, and two things failed silently for
weeks: the migration's own INSERT that copies each v18 row as a v7 row,
and every registration since (which provisions v18 + v7 rows). The
platform session's first hypothesis (users.phone NOT NULL) was wrong and
is on record in OPEN_ITEMS; the log, not the guess, decided.

Shyam fixed production on 2026-09-15 (backup, DROP INDEX, non-unique
replacement, `uq_bot_settings_user_bot` kept). Three organs so it cannot
recur unseen:

- **The schema guard sees a stray UNIQUE index** — any unique index or
  constraint the database enforces that the models do not declare,
  compared by COLUMN SET (production's stray carried the model's own
  index name). It is DOWN, not degraded: a write the code will make and
  the database will refuse. The DDL names the DROP.
- **`/register` says what happened instead of a 500** — an IntegrityError
  on the commit rolls back, logs the constraint, and renders the form
  with the reason and "nothing was created".
- **`scripts.backfill_v7_settings`** writes the v7 row for every user
  that lacks one, through the ORM so every default applies. Dry-run by
  default; `--apply` writes; idempotent; never touches a v18 row.

### MIGRATION (already run by Shyam on production, kept here as the ceremony)
```
cd /srv/brotherbot && docker compose exec -T db psql -U brotherbot -d brotherbot -c "SELECT bot, COUNT(*) FROM bot_settings GROUP BY bot;" -c "DROP INDEX IF EXISTS ix_bot_settings_user_id;" -c "CREATE INDEX IF NOT EXISTS ix_bot_settings_user_id ON bot_settings (user_id);" -c "\d bot_settings"
```
The model's non-unique index is NAMED `ix_bot_settings_user_id`; a
replacement under another name (`_nonuniq`) leaves the guard DEGRADED
with that CREATE as its DDL. Then the backfill: dry run, read, `--apply`.

Tests: `tests/test_plat01_541.py` (stray index DOWN with the DROP; the
form's error; the backfill). 850 tests.

## 5.40 — the first hit-check run on the box: two faults in the ruler, one finding in the sensor

Shyam ran `scripts.signal_hit_check --days 14 --all` (113 prints). The
ruler had two faults, fixed here; the finding it exposed is recorded in
OPEN_ITEMS, not acted on (Evidence Law: a note, not a gate).

**Faults in the ruler**
- **The horizon was wall-clock.** A Friday 19:15 print "timed out" with
  five bars because 48 hours of the weekend hold no bars; two of the five
  DISAGREE rows were this. The horizon is now **192 closed 15m bars**;
  a window with fewer bars is OPEN, never TIMEOUT. A fresh print with
  no closed bar yet reads OPEN, not NO_DATA; NO_DATA is reserved for no
  bars 48h after the print (OIL: the reporter carries no OIL feed).
- **Same-bar SL and TP1 was reported as SL.** The lab's SL-first rule is
  a convention for a bar that touched both, not an observation. Such a
  row is now **CANNOT SEPARATE**, with the convention's answer and the
  other witness's answer both in the note. The GOLD row of 8 Sep 15:15
  (candles SL, executor TP) is the case to re-read this way.

**A third witness.** The reporter's own trade row, joined by
attribution-v1 (ticket or comment, never symbol/direction), now stands
in a `broker` column: WIN / LOSS / FLAT by the broker's net on a closed
row, OPEN while open. When the executor has not spoken, the broker's
word is the second witness and the row says which one spoke. The
thirteen v7 close rows carry no printed levels (entry only) and read
NO_LEVELS; with the reporter on 52834417 their broker column is their
witness.

**Family × cut cells.** win% over decided rows (TP1+SL), net R, split by
family (SS / SC / PB / v7), by council status (approved / rejected) and
by side, every cell labelled by the Evidence Law.

Tests: `tests/test_signal_hit_539.py` (+2). No ALTER.

## 5.39 — did the printed levels really get hit? two witnesses, side by side

Shyam asked: "check bot print signal really hit". The platform could not
answer. `Signal.outcome` fills only when the brain posts it — the bot
box's open P0, journal outcomes never filled — and the frozen candle
resolver (`collector.resolve_detailed`) served lane observations only.
Nothing replayed Pine's own printed entry / SL / TP1 over the broker
feed the platform already stores.

- **`scripts.signal_hit_check`** (read-only, no schema, no page): for
  every signal heard in the soak window (or `--days N`), replays the
  printed levels over the platform's CLOSED 15m candles from the print
  time, 48h horizon (`--horizon-h`), with the lab's frozen rules (entry
  must be TOUCHED, same-bar SL-first, R units, no costs). Beside it, the
  EXECUTOR's word from the mirror (ticket, outcome, exit_reason). The
  two are COMPARED, never merged: AGREE · DISAGREE · ONE WITNESS (the
  executor has not spoken, or has no reporter — 52901228) · NOT
  MEASURED (no candles; absence is never a fill) · OPEN (horizon still
  running). A ticket beside NO-FILL is named for what it is: a market
  fill away from the printed level, or a level the candles do not carry —
  read the ticket. Counts by outcome, by verdict and by Pine family
  (SC / PB / …), with the Evidence Law label (n<20 is luck).
- Default is approved/executed prints; `--all` includes rejected ones,
  because the sensor fired either way and its hit-rate is the sensor's
  fact, not the council's.

Research evidence only — it gates nothing and no path from it reaches an
order. Tests: `tests/test_signal_hit_539.py`. No ALTER.

## 5.38 — a re-posted outcome or reconstruction row is ONE row

The bot side's note asked the platform to "dedupe the 9 duplicated
UNKNOWN backfill rows by signal_id where `backfill` is true". The nine
were a symptom; the cause was the ingest. `/webhooks/brain/decision`
appended one row per post, and two senders re-post BY DESIGN: the
executor-outcome cron (every 10 minutes, the same tickets, `kind:
executor_outcome`) and the 1–6 Sep reconstruction (replayable,
`backfill: true`). A store that counts a re-post as a new decision would
have grown a twin every ten minutes for as long as the cron ran, and
dimension 4 of the soak would have called them duplicate decisions.

- **Idempotent ingest for rows that carry an identity.**
  `decision_identity()` in `webhooks.py`: an executor_outcome row is
  `(signal_id, "executor_outcome", ticket)`; a backfill row is
  `(signal_id, status, ts)`. A row whose identity is already stored is
  SKIPPED, and the response now says so — `{"ok": true, "stored": n,
  "skipped": m}`; the webhook log carries the same two numbers (a push
  is not delivered until the receiver says what it stored). Live gate
  decisions carry NO identity and stay append-only: a gate that said
  rejected twice said it twice, and that is a fact the board must see.
- **Dimension 4 counts executor-outcome rows APART** from decisions.
  An outcome row sits beside the decision that dispatched it; it is a
  witness row, not a second decision. Two outcome rows for one ticket
  are the new `duplicate_outcome` finding, named for what they are.
- **`scripts.dedupe_decision_twins`** cleans what was stored before
  this release: groups rows by identity, keeps the FIRST heard (lowest
  id), writes every field of each removed row to `audit_log`
  (`decision_twin_removed`, the v5.23 twin pattern) and only then
  deletes. Dry-run by default; `--apply` writes. Rows without an
  identity are never touched.
- **The bias twins (XRPUSD→XRP, USOIL→OIL) are NOT in this script.**
  Both spellings are canonicalised at ingest since v5.22 and the old
  rows are RETIRED by Shyam's decision; merging or deleting stored
  history is C11 in OPEN_ITEMS — his call, made once and logged.

Tests: `tests/test_decision_twins_538.py` (a re-posted outcome is one
row; a replayed backfill row is one row; a live decision posted twice is
two rows; the script keeps the first and audits the rest). No ALTER.

# Changelog

## 5.37 — the platform note of 15 Sep: nine asks, four in code, five answered

The bot side wrote `PLATFORM_NOTE_2026-09-15.md` listing what the
platform now receives and what it is asked to do. Each ask, answered:

1. **Symbol-less reconstruction rows — YES, post them.** "UNKNOWN" joins
   the ingest's missing set: the row is stored with an EMPTY symbol and a
   `symbol_missing` event, exactly like v4.20's "NONE" rule. A market
   called UNKNOWN cannot appear on any page.
2. **A second reporter on the v18 terminal — YES, wanted.** Under its own
   platform user and API key (the identity journal is per user). Shyam's
   action; recorded in OPEN_ITEMS.
3. **Join v18 by (executor_account, ticket), v7 by comment** — built in
   v5.34; nothing to join for v18 until (2) exists, and the board says
   ONE WITNESS meanwhile (v5.36). The executor's outcome now rides on
   that finding: outcome, pnl_net, exit_reason, and `closed_at` printed
   as sent with "clock unverified" beside it.
4. **Close INC-0004 with the written cause** — the RESOLVE form on
   `/admin/engineering` takes a note that goes to the audit log; the
   cause is "journal writer fault since 1 Sep 13:11Z, fixed 6 Sep". The
   watcher itself now IGNORES reconstruction rows, so 26 replayed rows
   can neither mask a real collapse on the day they land nor fatten the
   baseline.
5. **Store closed_at verbatim, trust no clock** — raw_payload is verbatim
   by contract; the board labels it "as sent — clock unverified".
6. **Tolerate the v7 `EXCHANGE:SYMBOL:PINE_ID` prefix** — `pine_key()`
   takes the last colon-segment for JOIN and DEDUPE only: a prefixed
   re-delivery merges into the same row, and the funnel groups both arms'
   verdicts on one Pine signal as one opportunity. The verbatim id stays
   in the payload and in the content fingerprint, untouched.
7. **Run bias_coverage and hand over the symbol** — the paste is in the
   reply; the output goes to the bot side.
8. **"Weekly AI budget exhausted" is a cost fact, not a market signal** —
   dimension 3 counts budget refusals apart from gate refusals and says
   so; they never enter the gate-reason histogram.
9. **No broker row is expected for 52901228, and P1 deploys are not
   readiness** — both already the board's reading; real money stays
   NO-GO on the bot side's four reasons.

**And the ride v5.34 missed:** `trades.updated_at`, the column the whole
v5.23 twin investigation wanted ("when was this row last touched"), set
on every heartbeat write.

### MIGRATION (one ALTER before the restart)
```
cd /srv/brotherbot && docker compose exec -T db psql -U brotherbot -d brotherbot -c "ALTER TABLE trades ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ;"
```
Correct output: `ALTER TABLE`. The guard reads DOWN until it runs.

838 tests.

## 5.36 — one witness is its own fact, and "neither filled" was an inference

The bot side corrected the platform session on 11 Sep, and the
correction was right. Day 2's two v18 approvals (SILVER 07:00, BTC
12:15) read on the board as "approved, no broker row — CANNOT SEPARATE",
and the session said "neither filled". Both were MARKET fills on
52901228 — tickets 1925764907 (+5.98 via TP) and 1926475930 (−29.78 via
SL) — closed the same day. "Neither filled" was inferred from an absent
broker row on an account that has no reporter, which is the exact move
this platform refuses everywhere else. Written here so it is not made
twice.

**What the board can say now.** Since 6 Sep the decision mirror carries
the executor's `ticket` and `executor_account`; since 11 Sep also
`executor_status` and `executor_reason`. Dimension 1 reads that word
per approval, from the signal row's own payload and the newest decision
row for the same id, and names three different facts instead of one:

- **executor_attested** — the executor says it filled, ticket N on
  account …1228, and no broker-side row exists because no reporter
  runs on that terminal. The dimension's state is **ONE WITNESS**: not
  CLEAN (no broker row), not CANNOT SEPARATE (the ticket separates a
  miss from an unreached limit perfectly well). One witness is never
  rounded up to two.
- **executor_refused** — the council approved and the executor refused,
  with its reason (or, when the text is empty, the mirror's note that it
  names the agent). Explained; it leaves the unexplained list.
- **approved_no_fill** — no executor word at all and no broker row:
  still CANNOT SEPARATE, as before.

**A second witness for 52901228** is a bot-side decision, recorded in
OPEN_ITEMS: a reporter on that terminal under its own platform user
and API key (or the identity journal reads two writers on one row), or
the executor's `/outcomes` feed, which the platform would label as the
executor's word.

No migration. 832 tests.


## 5.35 — a reconstructed decision is heard now and was decided then

The bot side's closure (relayed 2026-09-06) names five days of
decisions, 2026-09-01 13:11Z to about 2026-09-06 01:30Z, missing from
the journal and from the platform, and promises their reconstruction.
A reconstruction arrives as mirror posts with `backfill: true` and the
original `ts` — and would have landed on the soak board as five days
of fresh approvals on the day it arrived, because the board counts
what it HEARD in the window.

**Now counted apart.** A backfilled approval is excluded from the
window's approval count and reported on its own line: "N backfilled
decision(s) heard in the window but decided earlier (reconstruction)
— counted apart, never as fresh approvals". It never becomes an
"approved with no broker row" finding. The decision row's `created_at`
already takes the original `ts` on backfill (v4.18); this closes the
same gap on the soak board.

The closure's verdicts and its four real-money NO-GO reasons are
recorded in OPEN_ITEMS as the state the soak is measured against.
None of the four is the platform's to remove.

**One more calendar-dependent test, the box window's.** `_tuesday()`
picked TODAY on a Tuesday morning, so the seeded 13:00–19:15 session sat
in the future, `closed_only` refused its bars, and the invariant checker
rightly failed the page. A Tuesday now counts only once its 20:00 UTC has
passed. Passed Saturday evening, failed Tuesday morning; the code was
never wrong.

No migration. 831 tests.


## 5.34 — attribution-v1: a broker row is joined to its decision by the mapping, never by a guess

BOT-ATTRIB-1, platform half. The bot side measured first and shipped
the MAPPING, append-only, on both arms (v7 66bc480: every open slot in
`v7_heartbeat` carries `signal_id` and `comment`, the `BS_<md5-8>`
string on the MT5 position; brain b86c0ba: the decision mirror carries
`ticket` and `executor_account` from the executor's reply, None until
dispatched). The v18 executor has never posted to
`/api/v1/heartbeat/trade` and was never going to, so "the executor's
report is not reaching it" in v5.33 was the wrong sentence; this is the
right join.

**Three pieces, nothing renamed.**
- **Reporter 1.8.0** sends the position `comment`, verbatim, on open
  positions and on closed deals (from the entry deal). The agent knows
  nothing about signals; it forwards a string it already sees.
  `TradeReport.comment` is an optional append-only field; `trades.comment`
  stores it, SET never cleared.
- **`signal_attributions`**, append-only, UNIQUE on `(source, key)`:
  `v7_comment` keyed by the comment, `v18_ticket` keyed by
  `"<executor_account>:<ticket>"`. A known key arriving with a
  DIFFERENT signal_id is a conflict event on the signal's timeline,
  never an overwrite.
- **The join closes whichever side arrives second.** `resolve_trade`
  runs at every trade heartbeat (v18 by account:ticket, then v7 by
  comment); `resolve_pending` runs at every heartbeat slot and every
  mirrored decision that names a ticket. Every attribution writes an
  `attributed` event naming its source. A row whose key matches nothing
  stays unattributed, and the soak says so — an `ast` test pins that
  the module never reads `symbol` or `direction`.

The soak's NOT MEASURED note now names the three deploys the join
needs (reporter 1.8.0 on the Windows box, v7 66bc480, brain b86c0ba)
and says whether comments have started arriving.

**Expected drift, not an alarm:** `git_production_match` reads AMBER
against the shipped reporter digest until the Windows box runs 1.8.0
(the v4.29 rule).

### MIGRATION (one ALTER, then a new table via create_all)

The guard will read DOWN until the column exists, so the ALTER runs
BEFORE the restart:
```
cd /srv/brotherbot && docker compose exec -T db psql -U brotherbot -d brotherbot -c "ALTER TABLE trades ADD COLUMN IF NOT EXISTS comment VARCHAR(64) DEFAULT '';"
```
Correct output: `ALTER TABLE`. `signal_attributions` is created by
`create_all` at the restart; the log then reads `SCHEMA MATCH`.

830 tests.

Reporter on the Windows box: redeploy `agents/mt5_reporter/mt5_reporter.py`
(1.8.0) per its README; the identity journal will record the change
as CHANGED once, then STABLE.

## 5.33 — the first live record: one absence is not seven findings

Shyam ran `scripts.soak_report --record` on v5.32 within minutes of
the deploy, and the first record taught the board three things.

**1. Attribution is absent, structurally.** Dimension 1 listed 12
approvals with 0 broker rows and 7 ORPHAN tickets, and dimension 5
compared 0 stops. Every broker row in the window lacked a `signal_id`
— the MT5 reporter posts positions without one, and the executor's
own report is not reaching `/api/v1/heartbeat/trade` with it — so the
join those dimensions stand on does not exist yet. Seven findings
wearing seven tickets were ONE fact. Dimensions 1, 2 and 5 now read
**NOT MEASURED** with that fact stated once and the bot-side owe named
(the trade heartbeat must carry `signal_id`; the executor knows it and
the reporter can read the position comment). Recorded in OPEN_ITEMS
as an owe, not as a platform finding: the platform cannot attribute a
broker row by guessing symbol and direction.

**2. A stop-through is a finding only while the row is still open.**
Eight STOP_THROUGH lines were journal history about tickets the broker
closed weeks ago. The dimension now joins the management journal to
`trades.status = 'open'`, one finding per ticket, and says how many
were historical.

**3. `commit U`.** The script truncated its own fallback text to eight
characters. It now prints `commit UNKNOWN (no BB_GIT_COMMIT)`.

**What the record also showed, correctly:** SCHEMA DEGRADED — three
column-level indexes (`otp_codes.destination`,
`session_candidates.artifact_id` UNIQUE, `strategies.hash`) declared
after their tables were created and never added by `create_all`. The
guard printed the three CREATEs; the paste is below. And INC-0004
(signal volume collapse, HIGH, OPEN) plus INC-0002 (bias coverage,
INVESTIGATING) are real and on the board — no approved decision has
been mirrored since 1 Sep 15:00 UTC, which is a bot-side question.

### MIGRATION (three indexes, Postgres)

Check the unique one for duplicates first:
```
cd /srv/brotherbot && docker compose exec -T db psql -U brotherbot -d brotherbot -c "SELECT artifact_id, count(*) FROM session_candidates WHERE artifact_id IS NOT NULL GROUP BY artifact_id HAVING count(*) > 1;"
```
Correct output: `(0 rows)`. Then:
```
cd /srv/brotherbot && docker compose exec -T db psql -U brotherbot -d brotherbot -c "CREATE INDEX IF NOT EXISTS ix_otp_codes_destination ON otp_codes (destination);" -c "CREATE UNIQUE INDEX IF NOT EXISTS ix_session_candidates_artifact_id ON session_candidates (artifact_id);" -c "CREATE INDEX IF NOT EXISTS ix_strategies_hash ON strategies (hash);"
```
Correct output: `CREATE INDEX` three times. After the restart the log
reads `SCHEMA MATCH`.

824 tests.


## 5.32 — two windows, one tree: the merge, and why there are two entries called 5.25

Two Claude windows worked from v5.24 at the same time without knowing
it. The box window (branch `claude/gold-ny-breakout-correctness-ek8562`,
deployed on the Linux box as **v5.25 → v5.25.4**) did the GOLD-desk
correctness pass: ny-v2, the Market Fact Pack, the invariant checker,
Brother Developer Phase 1. The platform window (branch
`claude/platform-ui-handoff-work-4qgem9`, **v5.25 → v5.31**) closed
every Section-5 debt and built the soak board. Both numbered their
first release 5.25. Neither number is renamed here: the code comments,
test names and commit messages of both windows carry their own tags,
and a renumbered history would be a history that lies about what was
typed when. Below this entry the platform window's 5.25–5.31 come
first, then the box window's 5.25 (with its .1–.4 rounds), then 5.24.

**Conflicts resolved, each named:**
- `app/routers/intel.py` — both desk helpers kept (`_desk_spread_hist`
  and `_desk_facts`).
- `app/templates/dash/desk.html` — the trend line stays the shared
  macro (v5.25 legend audit); the box window's per-row bar timestamp
  and price moved INTO `trend_tf` in `_desk_macros.html`, so the
  legend renders it too.
- `tests/test_screen_honesty_516.py` — the box window's fix (pin the
  market clock open) replaces the platform window's (a 24/7 symbol);
  same finding, found the same Saturday, either fix is right.
- `app/version.py` — 5.32.
- docs — both START HERE blocks kept; the box window's two watch-items
  stand under their own heading in OPEN_ITEMS.

No migration beyond those the entries below already carry (four new
tables via `create_all`, one backfill script).

Three more tests in the box window's GOLD file used 24/5 symbols and
failed on the same Saturday for the same reason (the frozen market
clock); they now use 24/7 symbols, with the note in the file.

822 tests.


## 5.31 — the soak evidence is a table, not a terminal

Shyam's architecture change, made before the deploy: do not make the
page responsible for running the command. `/soak` stays the LIVE board;
`scripts.soak_report --record` creates ONE immutable record; a new
admin page reads them. v5.30 had appended the board as JSON into
`audit_log`, which is append-only but is a general log with no
identity and no reader — terminal output with a longer memory.

**`soak_snapshots`, append-only.** One row per `--record`: when, who
ran it, the soak state and day, the window, the seven questions with
every finding verbatim, the summary — and the IDENTITY of the system
that produced it: platform version, commit (from `BB_GIT_COMMIT` or a
`DEPLOYED_COMMIT` sidecar, "" and said so when absent — never
guessed), the schema-guard verdict measured at that moment, every
reporter's current journaled identity, and the council's status
state. A record whose producer is unknown is a weaker record, so the
producer is on it.

**`/admin/soak-history`** lists the records newest first, each with
its DELTA against the record before: dimensions whose state changed,
findings that appeared, findings that are gone. It warns when the soak
has more days than records. It has no button that writes — a test
asserts no route on the platform can update or delete a snapshot, and
that a recorded row is byte-identical after the next record.

`/soak` links to the history for admins; the script prints the record
id, version, commit and schema verdict when it records.

### MIGRATION (new table only — no ALTER)

`soak_snapshots` is created by `create_all` at startup. Verify with
the first record:

```
cd /srv/brotherbot && docker compose exec app python -m scripts.soak_report --record
```
Correct output: the board as text, then `snapshot #1 recorded to
soak_snapshots — platform v5.31 … · schema MATCH`, and `/admin/soak-history`
shows record #1 marked "first record".

772 tests.


## 5.30 — the 7-day shadow soak has an evidence board, and it computes no verdict

Shyam's order after the platform work: stop development, run a 7-day
shadow/demo soak, collect evidence on seven questions, and then have a
HUMAN read it — "the 7 days are evidence, not an automatic approval".
This release is the board that collects, measured from rows the
platform already stores. It has no button that could approve anything
and the word for a real-money decision does not appear on it (a test
checks).

**Seven dimensions, one word each** (`services/soak.py`, `/soak`,
`scripts/soak_report.py`):

1. **brain ↔ executor agreement** — approved decisions with a broker
   row, without one, execution failures the executor reported, broker
   rows with no signal (ORPHAN, named). An approved decision with no
   fill is **CANNOT SEPARATE**: a miss and an unreached limit look
   identical in stored rows; only the executor's own log separates
   them, and the board says so instead of guessing.
2. **account identity / envelope** — symbol and direction of every
   attributed broker row against its decision (entry price is NOT
   compared: a fill differs from a decision by construction); routing
   measured, never assumed — one signal system on two accounts, or two
   systems on one account, is a finding; the v5.28 identity journal's
   FLAPPING; the payload-contract watcher.
3. **rejects and incidents** — refusals counted by system and reason
   (the gates working, never a finding), incidents detected in the
   window, execution failures, watchers that never ran.
4. **duplicate / idempotency** — trade twins, the same signal executed
   twice on one account, duplicate decision rows, FALLBACK_ID red;
   re-deliveries merged by `pine_signal_id` are counted as the guard
   working.
5. **stop / modify** — every broker stop against its decision stop:
   WIDENED (Iron Rule 3) is named separately from moved-tighter; the
   platform names the difference without guessing the hand;
   STOP_THROUGH from the management journal; the shadow message count
   with "0 executed by construction".
6. **freshness / data integrity** — the five relevant watchers' current
   status and their incidents in the window; the reporter's two-witness
   clock refusals are NOT MEASURED here and the board says so.
7. **unexplained** — everything from 1–6 nobody has explained, in one
   list. An item leaves it only when a human writes down why.

**The window is a clock, not a guess.** Starting the soak is an admin
action that writes `soak_started_at` and an `audit_log` row with the
actor; restarting is allowed and logged with the previous start kept.
Before the start the board shows the trailing 7 days and says
"preview". Day N of 7 is arithmetic on the start; COMPLETE says "the
review is human".

**Evidence outlives the page.** `python -m scripts.soak_report --record`
prints the board as text and appends the whole thing to `audit_log`
(action `soak_snapshot`). One paste a day for seven days is the
evidence file.

Vocabulary: CLEAN · FINDING · CANNOT SEPARATE · UNKNOWN · NOT MEASURED —
one word, one fact. An `ast` test pins that the module imports no
planner, bridge, mgmt, notify or HTTP path.

No migration (`soak_started_at` is a `system_settings` row). 771 tests.


## 5.29 — regular and after-hours spreads, side by side

A5 from the bot side's UI work order, closed. v5.09 labelled the one
stored spread with the tier it was sampled in and stated the limit:
only the newest sample is kept, so a regular-session figure and an
overnight figure could never be shown together — "a schema change, not
a rendering change". This is the schema.

**`spread_samples`, append-only.** One row per sample, UNIQUE on
`(symbol, spread_at)` so a re-posted sample is one row, written from
the existing bias ingest beside the newest-sample columns (which keep
their exact meaning). The tier (single stocks: REGULAR / PRE_MARKET /
AFTER_MARKET / OVERNIGHT / WEEKEND, in New York time) and the session
(everything else: ASIA / LONDON / NEW YORK / WEEKEND) are stamped AT
THE SAMPLE MOMENT from `spread_at`, never from the post time.

**`spread_history` reads a 7-day window per bucket** — count, median,
min, max, newest — and never averages across buckets, because 0.02 at
15:00 New York and 0.02 at 03:00 are not the same fact. With no
samples the state is NO_HISTORY and UNKNOWN stays the honest fallback,
never "tight". The desk prints the line under its header; the legend
registers MEASURED and NO_HISTORY and renders both.

**A finding on the way.** `spread_tier_note` — the A5 label v5.09
shipped — had NO CALLER. The function existed; no page ever rendered
it. The newest-sample read model now carries `tier` and `tier_note`
(append-only keys), and the spread chip says "sampled in REGULAR".
Written down because "shipped" meant "a function exists" once, and the
legend audit's rule is that a state nobody renders is a state nobody
checks.

### MIGRATION (new table only — no ALTER)

`spread_samples` is created by `create_all` at startup; the schema
guard reads MATCH once it exists (its unique index is created with the
table). Samples accumulate from the next sampler post; the history
line reads NO_HISTORY until then, which is correct.

762 tests.


## 5.28 — two writers, one row: identity flapping is measured, not inferred

B9 from the bot side's UI work order (2026-09-02): "if a VPS row's
ea_version alternates between two values, name it as a fault of its
own — two writers, one row." Refused then, with reason: `vps_status` is
ONE mutable row per user, overwritten every beat, and a row that only
holds its last writer cannot show alternation. Anything concluded from
it would have been an inference, and that week had been spent removing
inferences. This release is the measurement the refusal asked for.

**`vps_identity_journal`, append-only.** One row per CHANGE of the
identity a heartbeat carries — `service_version`, `ea_version`,
`git_commit`, `file_sha256`, `mt5_version` — never one per beat: a year
of steady beats is one row. Rows are never updated or deleted. Written
from `/api/v1/heartbeat/vps` beside the mutable row it explains.

**Four facts, named, never averaged.** `identity_journal.flapping`
reads a 24h window: UNKNOWN (no journal rows — the journal starts at
the first beat after this deploy, and before that nothing is known),
STABLE (one identity held the window), CHANGED (it changed and did not
come back — a deploy, GREEN with the change named), FLAPPING (an
identity RETURNED after being replaced — two writers, one row).

**The eighth watcher.** `identity_flapping` opens a RED incident titled
"two writers, one row" with the sequence and its times as evidence,
stating that it was measured from the journal and not inferred from
`vps_status`. No rows anywhere is UNKNOWN, never GREEN. The
engineering page carries the journal above the health board: per user,
state, current identity, changes in the window, the sequence.

This is the heartbeat-side view of the v5.23 twins' cause (five
reporters on one row). It would have named that on day one.

### MIGRATION (new table only — no ALTER)

`vps_identity_journal` is created by `create_all` at startup; the
schema guard reads MATCH once it exists. Verify after the first beat:

```
cd /srv/brotherbot && docker compose exec -T db psql -U brotherbot -d brotherbot -c "SELECT user_id, service_version, left(file_sha256, 8) AS digest, seen_at FROM vps_identity_journal ORDER BY id DESC LIMIT 5;"
```
Correct output: one row per reporting user within a minute of the
deploy, and NO new rows while the identity holds.

756 tests.


## 5.27 — the Model Lab holdout is spent once per experiment, and a new day is not a new experiment

PLAT-HOLDOUT-1, the one real Quant Lab Law debt (bot-session audit #7,
2026-08-31). "The newest slice is the FINAL HOLDOUT, spent exactly once
per experiment and never re-armed" — and the Model Lab evaluated its
test slice on EVERY training run. A retrain was a free second look, and
a third, forever.

**The delicate part was deciding what a NEW experiment is.** The
answer: a different HYPOTHESIS — `(symbol, tf, horizon, engine version,
feature set)`, hashed into `experiment_key`. The dataset's date range
is deliberately NOT part of it: if it were, every day's new bars would
re-arm the holdout, which is the loophole this release exists to close.

**What changed.**
- Training reports TRAIN and VALIDATION only. `metrics["test"]` is a
  `SEALED` block carrying the slice's row count and nothing that could
  be read as a score. A retrain of the same hypothesis is judged on
  validation, and only on validation.
- `spend_holdout` is the one shot: it evaluates the CURRENT dataset's
  test slice with the model's stored weights (bars newer than training
  are still unseen by it; the result says whether the dataset grew) and
  writes a `holdout_spends` row. **UNIQUE on `experiment_key`** — a
  second spend is refused by the database, not by convention, and the
  polite refusal names the model and time that spent it. A concurrent
  spend that slips past the read collides on the index and is refused
  the same way.
- The model page renders every state: `SEALED` with the button (one
  confirm, audit-logged with the actor), `SPENT` with the metrics,
  `SPENT BY MODEL #N` for any other model of the same experiment
  ("judge this retrain on VALIDATION"), and `LEGACY` for rows trained
  before this release. The registry's "Test acc" column is now
  VALIDATION plus a HOLDOUT column. Calibration reads TEST only once
  the holdout is spent; until then it reads VALIDATION and says so.

**Looks that already happened are recorded, not erased.** Pre-v5.27
models carry test metrics measured at training; a label cannot
un-happen that look. `scripts/backfill_holdout_spends` inserts ONE
spend row per experiment for the first legacy model that carried them,
leaves every model row untouched, and is idempotent. Dry-run by
default.

**One old test changed, and says why.** `test_training_is_deterministic`
asserted that training produced test-slice metrics — the assertion
encoded the breach. It now asserts the slice is sealed.

The research boundary is unchanged and pinned by an `ast` test: the
module imports no planner, bridge, desk, mgmt or executor path.

### MIGRATION (new table only — no ALTER)

`holdout_spends` is created by `create_all` at startup; the v5.26
schema guard reads MATCH once it exists. Then record the legacy looks:

```
cd /srv/brotherbot && docker compose exec app python -m scripts.backfill_holdout_spends
```
Read the DRY RUN, then:
```
cd /srv/brotherbot && docker compose exec app python -m scripts.backfill_holdout_spends --apply
```
Correct output: `APPLIED: N experiment(s) recorded as spent` (N may be
0 if no model was ever trained on the box), then `/modellab` shows
LEGACY rows with their experiment marked spent.

750 tests.


## 5.26 — code ahead of its migration is DOWN, not degraded

The startup schema guard from the handoff's Section 5.

**What was wrong.** `create_all` creates missing TABLES and nothing
else — it never adds a column to an existing table and never creates
an index on one (v5.23's migration note said so). So a deploy that
ships a model change without its ALTER starts cleanly, serves 200s,
and fails on the first query that touches the new column: a 500 on one
page, a blank panel on another, a brief writer whose "last failed"
message only shows on /desk. A platform running a schema it does not
have is the health-endpoint lie (Iron Rule 5) told by the platform
about itself.

**What it does now.** `services/schema_guard.py` compares every column
and every named index in the models against the live database, once,
at startup, after `create_all`:

- a missing column or table is **DOWN**: `/readyz` answers 503 with the
  `table.column` list and the exact `ALTER TABLE … ADD COLUMN …` to
  run, and every other path but `/healthz` and `/static` answers the
  same page — the reason, never the absence. `/healthz` stays 200: the
  process IS up; the schema is what is not.
- a missing index is **DEGRADED**, not DOWN: every row is there and
  every query answers, only a guarantee (v5.23's uniqueness) is absent
  — named, with the `CREATE … INDEX IF NOT EXISTS` to run.
- the verdict sits on `/admin/engineering` above the health board,
  with the DDL, and reads UNCHECKED (never MATCH) if the guard could
  not run.

`BB_SCHEMA_GUARD=warn` logs instead of blocking. It is an explicit
choice written in the environment, never the default.

Tests reproduce the v5.00 shape (`signals.fired_at` in code before its
ALTER) by dropping the column on a fresh database, and v5.23's partial
index by dropping it; the 503 is asserted on the desk, the login page,
the admin, the API and a webhook, with liveness still 200.

No migration. 742 tests.


## 5.25 — the legend is now a specimen sheet, and every state renders once

The top platform debt, three days running. The desk's "How to read
this desk" block documented a vocabulary — AT ZONE · NEAR · APPROACHING
· FAR — that from v4.36 to v5.17 the code could almost never produce,
because an inverted side test swallowed everything past 0.25 ATR under
a state called PASSED. Nobody noticed for thirteen versions because the
legend was prose and nothing tested prose. Then v5.16 (EMA), v5.17
(PASSED) and v5.19 (POSITION OPEN) were the same fault three more times
in four days: a screen and its legend disagreeing.

**What was wrong, structurally.** Every chip that carried a vocabulary
was inline markup in `desk.html`, so there was no way to render a state
without first manufacturing the market conditions that produce it — and
a state nobody could render was a state nobody checked.

**(1) The chips moved into `dash/_desk_macros.html`, once.** Distance,
limit side, the WHY block, the lane WAIT block, the feed-diagnosis box,
the trend line, the outlook chip, the spread chip, the scorecard leg,
the NY state chip, the position origin, the management action, the news
dimension, the fail-soft band, the historical-brief band and the
DECISION BLOCKED band. `desk.html` calls them where its inline markup
was; the rendered output is the same and the existing desk tests say so.

**(2) `services/legend.py` is the registry.** Twenty-three vocabularies,
123 states, each with the question it answers, the read model that
produces it and a SPECIMEN — and wherever the read model is a pure
function (`distance_note`, `validity`, `outlook._render`, `_grade_leg`,
`position_state`, `fail_soft_of`, `bar_age`, `market_status`,
`freshness.from_age`, `_brief_age`) the specimen is produced BY CALLING
IT, so the registry cannot document a state the code cannot reach. That
is the v4.36 test written as a property instead of a value: if AT ZONE
were unreachable, its specimen would carry another state and the test
would fail.

**(3) `/desk/legend` renders every specimen** through the same macros
the live desk uses, with the audit strip at the top: how many states,
how many literals the desk templates compare against, whether every one
of those is registered or explicitly listed as a non-state WITH its
reason (`NOT_STATES`), and whether any retired literal survives anywhere
under `app/` — templates and JavaScript included, the v5.20 lesson. The
chart's own distance literals are checked as a subset of the registry,
because that is exactly where PASSED hid for three versions.

**(4) The tests render, they do not grep.** `test_legend_audit_525.py`:
every pure specimen carries the state it documents; the DB-backed
vocabularies (feed diagnosis, trend label_state, spread) are driven to
EVERY state through fixtures with an explicit `now`; every registered
state is on the rendered page; the lane-reason and management
vocabularies equal the literals in their modules; the non-state
allow-list cannot rot (an entry the templates no longer carry fails).

**Two tests assumed a weekday.** `test_the_feed_diagnosis_box_actually_renders`
and `test_the_blind_window_between_the_law_and_the_board` both used
24/5 symbols; on a Saturday the market clock is honestly frozen, the
first diagnosis is MARKET_CLOSED and the 1.5-day bias is still inside
its window. Both failed on the calendar, not on the code, and both now
use 24/7 symbols. The docstrings say so.

Display only. No threshold moved, no engine reads the registry, and the
legend page cannot place, modify or close anything.

No migration. 735 tests.


## 5.25 — the state that survived because it had been true

Shyam, on the v5.24 GOLD desk at ~20:12 UTC: `RETEST · UP · price back
within 0.5 ATR of the broken edge 4495.33`, beside a latest closed 15m
close of 4474.53 and an ATR(15m) of 6.8014. |4495.33 − 4474.53| / 6.8014
= **3.06 ATR**. The displayed state could not be true of the displayed
inputs. His order: *do not patch the sentence; fix the pipeline that
produced it, and make every surface consume the same deterministic
facts.* This release is that pass, item by item.

### 🔴 P0 — the reproduced case, the root cause, the fix

**Reproduced** in `tests/test_gold_ny_breakout_525.py::test_I…`: a
session with the screen's exact range (4425.09–4495.33), two closes
above (confirmed), a close 0.2 ATR back inside (RETEST), then the 19:15
bar closing at 4474.53. Through ny-v1 that last bar changed nothing.

**Root cause** (`mgmt._ny_state`, ny-v1): the walk SET `state = "RETEST"`
when a close landed inside the range within 0.5 ATR of the edge, and no
later branch ever cleared it. A close back inside the range by 3 ATR
after a confirmed break matched no transition at all, so `state` kept
the previous bar's word and the explanation was rebuilt from it. RETEST
persisted because it had been true. Two smaller faults rode along: the
legend promised CONTINUATION on one close beyond the edge after a
retest while the code needed two; and HIGH_NEWS_RISK threw the whole
walk away for the news word.

**Code path changed:** the state machine now lives in
`services/session_state.py` (**ny-v2**) and is a PURE function. Every
closed session bar yields one OBSERVATION from an immutable fact pack —
range, broken edge, direction, that bar's close, that bar's ATR(14) and
its vintage, the distance in ATR — and the phase is a function of those
facts plus an explicit session memory (which edge broke, confirmed?,
retested?). The explanation is generated from the same observation the
phase was decided from, so it cannot name a number the decision did
not use. Published phases: `PRE_SESSION · NO_BREAKOUT · BREAKOUT_UP/DOWN
(confirmed on the 2nd close, unchanged) · RETEST_UP/DOWN · CONTINUATION_UP/
DOWN · BACK_IN_RANGE (new: a confirmed break whose retest FAILED — a
close back inside by more than 0.5 ATR) · BREAKOUT_FAILED · EXPIRED
(new: the session window is over; NO_TRADE had meant both "market
closed" and "session over")`. The full transition table is in the
module docstring and rides on the page as data. `mgmt.ny_state` keeps
every envelope key (append-only) and adds `phase`, `facts`, `timeline`
(one observation per closed bar — "recorded per closed 15m bar" is now
true rather than asserted), `session_window`, `pre_range`,
`news_overlay`. The retest decision is taken on the SAME 2-dp distance
the page renders, so rendered == computed by construction. RETEST at
0.50 is a retest; at 0.51 it is not.

**Regression tests** A–I from the order, plus the invariant
`RETEST → distance_atr ≤ 0.5` raising `InvariantError` under pytest.
The 19:15 transition is asserted on the real engine from stored
candles: RETEST at 19:17, BACK_IN_RANGE 3.06 ATR at 19:32.

### 🔴 One Market Fact Pack (item 2) and the invariant checker (item 20)

`services/market_facts.fact_pack` ASSEMBLES — never recomputes — the
facts every surface shares: latest closed 15m bar, live price (labelled
display-only), canonical session window, pre-NY range, breakout
observation + timeline, ATR per timeframe WITH VINTAGE, structure per
timeframe in one vocabulary, EMA200 facts + reconciliation, the bias
fact, the event window + lens, evidence verdicts with their populations
named, position state, signal lifecycle with R:R provenance, the
production plan, the bot state, the level ladder, the zone. It
fingerprints the shared truth and hands the pack to
`services/invariants.enforce`, which RAISES under pytest /
`BB_STRICT_INVARIANTS=1` and in production prints a red
`⛔ INVARIANTS FAILED` strip naming each broken rule on the page. The
Trade Desk, the chart and the Live Brain render the pack
(`_fact_pack.html`); the Radar reads its bias fact and zone. A test
renders one seeded symbol through all four and asserts one fingerprint.

### 🟠 The rest of the order

- **Session window defined once (7):** `services/session_window.py` —
  UTC, [13:00, 21:00), a bar belongs to the window containing its OPEN;
  the 13:00 bar is NY's first, the 12:45 bar is the last pre-NY bar; the
  pre-NY range is the eight slots 11:00…12:45 and is NOT MEASURABLE when
  a slot is missing (never gap-filled from Asia). `mgmt` reads its hours
  from there; both templates print the definition from the service.
  Boundary tests at 12:45 / 13:00 / 13:15.
- **Evidence verdict from the number (3):** `services/verdict.py` is
  the only producer of ✓/✗/?: `> 0 POSITIVE · ≤ 0 NEGATIVE · n < 20
  UNKNOWN`, tested at +0.001 / 0 / −0.001. The Adaptive card, the desk's
  "Measured history" row and the evidence pointer all derive icon,
  colour and word from it (a 0.000R cell used to read POSITIVE; a
  negative expectancy could wear the sample-exists tick). Both displayed
  populations now say `population · dimensions · period · n ·
  expectancy`.
- **ATR vintage on every ATR-derived number (4):** lanes carry
  `atr_tf / atr_vintage_ts / atr_vintage`; the level ladder rows carry
  `atr_value` and `atr_vintage`; the decision snapshot carries
  `last_bar_ts`; the NY facts carry the bar the ATR was measured
  through, per bar (the walk uses the ATR that EXISTED at each bar).
- **One structure vocabulary (5):** `services/structure.py` — UNKNOWN /
  HH/HL / LH/LL / MIXED, the swing rule published, `scanner.structure_state`
  delegates to it. `STRUCTURE_MIXED` now means MEASURED mixed only;
  `STRUCTURE_UNKNOWN` (new reason code) means nothing measured. Two
  templates rendered `None` as MIXED (`or 'MIXED'`) — fixed.
- **Structure ↔ EMA200 reconciliation (6):** `services/structure_ema.py`
  — one line per timeframe: ALIGNED / CONFLICTING / EMA MIXED / NO
  DIRECTIONAL STRUCTURE / STRUCTURE INSUFFICIENT / EMA INSUFFICIENT / EMA
  WITHHELD, with both bar timestamps, never forcing a verdict when either
  side is UNKNOWN. `ema200_context` now carries `bar_ts`.
- **One freshness source (8):** `market_facts.bias_fact` — the same gate
  (`bias_freshness`, BIAS_MAX_AGE_H on the market clock) and the same
  timestamp column for display and age; `gate_input` VALID / INVALID /
  UNKNOWN. Radar labels say **which** age: `bias age: 2d`, `decision
  age: 2d`, `bias STALE · bias age 3d`.
- **Position vs plan (9), plan → outcome (10):** `position_state`
  (v5.19) stays the only position source; `services/plan_history.py`
  joins the expired plan → its Trade rows (signal_id) → the management
  journal (ticket) → the final outcome, rendered under the OLD PLAN
  levels as `PLAN: EXPIRED → POSITION: CLOSED → OUTCOME: STOP_THROUGH /
  EXIT` with timestamps. Nothing is rewritten.
- **Journal numeric hygiene (11):** STOP_THROUGH messages store
  `levels.stop_through` = fill, initial stop, current broker stop,
  current price + bar, risk distance, distance beyond, percentage,
  formula, ticket — from exact stored values; the why line prints the
  inputs; the chart journal shows them.
- **R:R provenance (12):** `verdict.rr_provenance` recomputes from the
  named entry/SL/TP and says whether the reported ratio agrees; the
  chart prints it for the mirrored plan.
- **No directional zone from MIXED (13, option A):** `market_facts.zone_view`
  — a directional zone needs agreeing 15m structure; MIXED → `WAIT · NO
  DIRECTIONAL ZONE`, UNKNOWN → `WAIT · STRUCTURE UNKNOWN`, stale bias →
  STALE. The recorded `zone` (bias-only; conflict flag, scanner filter)
  is untouched — the display is what changed, with the reason printed.
- **One event window (14):** `services/event_window.py` — ±30m EVENT,
  ±120m PRE/POST, 24h census; UNKNOWN on a dead calendar (never NONE,
  never LOW). The NY HIGH_NEWS_RISK overlay and the Adaptive news
  regime read it; the Market Map's playbook windows stay and are
  labelled as intentionally different.
- **Historical stays historical (15/16/17):** enforced as invariants —
  expired plan never the production setup, NO_SETUP never carries
  levels, position NONE never opens a directional card, the live price
  is a labelled display fact that no state reads.
- **Timeline (18):** the session timeline is the per-bar observation
  list; the lane timeline is labelled as the collector's recorded
  verdicts.

### What did NOT change

No threshold moved: 0.5 ATR retest, 2-close confirmation, BIAS_MAX_AGE_H,
STALE_BARS, MIN_RR, SL_ATR, the structure gate, the news gate input
(`symbol_news`). The frozen engines (auto-v1, scalp/session/swing-v1)
were not edited; they gained append-only provenance keys. Nothing
places, modifies or closes an order.

### Verified on the GOLD snapshot

The v5.24 numbers through ny-v2: `BACK_IN_RANGE · close 4474.53 is back
inside the range, 3.06 ATR from the edge 4495.33 that broke UP (> 0.5
ATR) — that breakout has failed its retest`, invariants OK. The same
seeded snapshot through Desk / Chart / Live Brain / Radar: one
fingerprint.

No migration. Deploy line unchanged. 757 tests.

**5.25.4 (bot-side JOB3_ISOLATION report, §1–§3):** the v7 heartbeat's
equity, peak balance, day and week PnL come from an EquityGuard that is
fed a FABRICATED balance while the bridge is down (1000.0 on a 503, the
configured ACCOUNT_BALANCE when unreachable). With `bridge_ok` false the
desk now renders them UNKNOWN and says why; the bridge's own `msg` rides
beside the red light so "mt5 disconnected" and a future "wrong account"
read differently; the account is labelled MEASURED only when the
heartbeat carries `account_login`, else CONFIGURED LABEL — not measured.
Platform isolation itself had nothing to fix (uq_trade_ticket is keyed
by user, account, ticket).

**5.25.3 (the live GOLD page, 21:37 UTC):** Shyam's external audit of the
first v5.25 render. The RETEST contradiction is closed on the live box:
the timeline row opening 19:00 UTC reads close 4474.53 · ATR 6.80143 ·
3.06 ATR · BACK_IN_RANGE. The remaining findings were all one species —
a fact one block knew and another rendered without — and are closed
here: (1) a lane cannot be fresher than its symbol's finest feed — every
candidate carries `feed_freshness`, and the WHY row refuses on a STALE
15m feed whatever the lane's own gate says (the lane gate word itself is
unchanged, recorded evidence untouched); (2) the trend strip prints each
row's bar vintage and the price it measured; (3) the fact pack names a
WITHHELD 15m structure (candles STALE) beside the scalp lane's read on
those stale bars, and the lane says its structure was measured on STALE
bars; (4) the asset-level evidence verdict renders beside the pooled
line, both populations named; (5) the lane news gate reads CALENDAR-WIDE
risk and now says so — it never read symbol_news; changing the gate is
a decision, logged in OPEN_ITEMS; (6) the session timeline says "last 12
of N"; (7) session high/low names its window (UTC day so far); (8) the
Radar separates candles STALE (feed behind or broker break) from NO DATA
(no candles stored), and a stale feed is no longer a dead one; (9) the
version chip reads 5.25.3.

**5.25.2 (audit round):** the Market Map now carries the canonical
±30m event window beside its playbook window and names both as
intentionally different; an invariant failure is logged as an ERROR on
the box as well as printed; five more tests — the reproduced GOLD fact
set rendered through the real /desk page cannot print RETEST as a state,
`last_bar_ts` round-trips datetime → ISO → datetime as the same aware
instant, seven surfaces (desk view, chart bot state, Market Map,
Adaptive, Position Management, State Timeline, fact pack) built from one
object set agree on every shared fact, bias age has one clock across
desk / chart / radar / gates, an expired plan never reaches the current
setup.

**5.25.1 (same day, bot side d440187):** the brain now pushes ONE row per
canonical symbol with the council opinion riding on the fresh row as
`council_as_of` (the SILVER/US100 staleness was two rows per instrument,
the stale one landing last). The Radar's council line is labelled
`council opinion age: Nd` — never the bias age, never the decision age.
Ingest already stored `council_as_of`; nothing else changed.

## 5.24 — the drift banner says when, not "reload"

Shyam, 12:43 UTC, on a GOLD desk reading REFERENCE MOVED 2.53 ATR with
every lane DECISION BLOCKED: *"why block this. Did you change trading
logic?"*

**No.** `reference_drift` dates from v4.57, and `git diff` from v5.15 to
HEAD touches neither it, its threshold, `STRUCTURE_MIXED`, the lane
rules, `MIN_RR`, `STALE_BARS` nor `SL_ATR`. What he saw was a 20-point
move in the eleven minutes after 12:30 UTC — a data-release window —
landing on a structural reference computed from the 12:15–12:30 bar,
and the desk refusing to plan on pre-move structure until the next 15m
close. The lanes' own verdicts were WAIT · STRUCTURE_MIXED regardless;
the banner blocks nothing and never has.

**But the banner lied about how it clears.** It said *"the page reloads
itself; this banner clears when the reference is current."* The
reference is the last CLOSED 15m bar; nothing but the next close can
move it, and a reader reloading at 12:43 was being told to wait for
something that could not happen before 12:45. It now says **when** —
`the next 15m bar closes at 12:45 UTC — this banner cannot clear before
then` — and, when the calendar has a high/medium-impact release for
this symbol inside the window, **names it** (*"named because it is in
the data, not asserted as the cause"*). The lane-level banners carry
the re-evaluation time and say the lane's own verdict is unchanged.

No migration. 723 tests.


## 5.23 — one broker ticket, one row

**Root cause, measured by the bot side.** `trades` rows 155 and 156 were
the same position (user 4, account 3, ticket 1900277473), created
**70 ms apart**, both `open`. Five reporter processes were running on 1
September; two posted the same open position at the same instant, and
`POST /api/v1/heartbeat/trade`'s read-then-insert had nothing to collide
with. The close from deal history updated 155. 156 was never touched
again, and for two days the desk managed a ghost — EXIT_WARNING, then
STOP_THROUGH — on a position the broker had closed at 4330.18. The
concurrent writers were removed bot-side on 2 September (one reporter,
PID 5336). This release closes the platform's half.

**(1) Dedupe.** `trade-twins-v1` finds every group sharing (user,
account, non-empty ticket), keeps the row that carries the close — the
only one the broker's history ever touched — else the first written,
and removes the rest **after writing every field of each removed row to
`audit_log`** (action `trade_twin_removed`). A twin is not history; the
removal is. Groups that disagree on symbol or direction are refused with
the reason: a mismatch is a finding, not a cleanup. Dry-run by default.

**(2) Uniqueness.** A **partial** unique index `uq_trade_ticket` on
`trades (user_id, account_id, ticket) WHERE ticket <> ''` — partial
because journal and manual rows carry a blank ticket and must not
collide with each other. The heartbeat now flushes inside a try: a
second concurrent insert collides and **adopts the winner's row**
instead of minting a twin or failing the beat.

After (1), the three ORPHAN management rows for 1900277473 resolve on
their own: `mgmt.panel` reads `status = 'open'`, and there is no such
row. If they do not, that is a separate finding — say so.

### MIGRATION (order matters; the index cannot be created over twins)

```
cd /srv/brotherbot && docker compose exec app python -m scripts.dedupe_trade_twins
```
Read the DRY RUN: `removed` should list id 156 (kept_id 155) and any
other twins; `refused` should be empty. Then:
```
cd /srv/brotherbot && docker compose exec app python -m scripts.dedupe_trade_twins --apply && docker compose exec -T db psql -U brotherbot -d brotherbot -c "CREATE UNIQUE INDEX IF NOT EXISTS uq_trade_ticket ON trades (user_id, account_id, ticket) WHERE ticket <> '';" -c "SELECT count(*) AS open_rows_for_ticket FROM trades WHERE ticket='1900277473' AND status='open';"
```
Correct output: `APPLIED: N twin group(s), N row(s) removed, 0 refused`,
then `CREATE INDEX`, then `open_rows_for_ticket = 0`. `create_all` does
not add indexes to an existing table, so the CREATE is not optional.

721 tests.


## 5.22 — three rows retired, by decision, by name

Shyam, 2026-09-03: *"retire XRPUSD USA500 USOIL — XRPUSD is a pre-alias
leftover now that XRP is live; USA500 is a dead alert since 2026-08-01;
USOIL is the pre-alias name for OIL. Reason: no writer, by decision."*

Those three had read STALE 21d / 35d / 22d on the Radar and the Macro
page for weeks, and the platform refused — three times — to conclude
anything from that silence on its own. Now told, it records the fact:
`RETIRED_SYMBOLS` carries each name with the date and Shyam's reason,
and every place that used to print `STALE Nd` prints **RETIRED ·
2026-09-03 · by decision** with the reason in the tooltip — the Radar
row, the dead-feeds strip, and both Macro blocks. The Macro stale count
no longer counts them. Nothing is deleted; history stays. The guard
test that pins the retired set is updated with the decision named, so a
retirement can never slip in as a side effect.

**And the bias-gap prediction from v5.15 is now closed.** The brain's
09:30 push log carried SILVER and US100 (`pushed=15 … updated: 15,
refused: []`): they refreshed once the bridge served enough bars, as
predicted. XRP had already gone LIVE. The US10Y push was switched off
bot-side by env. No platform change was needed for any of it.

No migration. 717 tests.


## 5.21 — a stop that did not fire is not a stop; and the chart zooms

**STOP_THROUGH.** The ETH page (and GOLD before it) showed an orphan
position whose closed price sat BEYOND its broker stop — "covered 395%
of the distance to the stop" — filed under EXIT_WARNING with the words
*"the hard invalidation is close; deciding before it trades is the whole
point of watching."* It was not close. It had traded. At that point the
row's claim to be open is what is in question, not the trade.
`mgmt-v1` now has a state for it, evaluated before EXIT_WARNING: price
closed at or past the stop ⇒ `STOP_THROUGH`, action `EXIT` (no new
action invented), with the honest reading: *either the broker already
closed this ticket and the platform was not told (the row is stale), or
the stop is not where the row says — verify the ticket in MT5; nothing
here can.* Iron Rule 6, on the card.

**Chart zoom and pan.** Wheel zooms around the cursor, drag pans,
double-click resets, and the canvas names the window ("showing 60 of
180 bars"). Display only: the same 180 bars are fetched, the view is a
window over them, and NOW — the last bar's price line and every level —
is drawn from the full set whatever the window shows.

No migration. 714 tests.


## 5.20 — the picture obeys the same ordering as the caption

Shyam, on the BTC chart one deploy after v5.19: *"but look chart
picture."* The caption now read **broker position > management > entry
signal > expired plan**. The canvas drew the expired SELL plan's four
lines, with price labels on the axis, and **nothing** for the live BUY
position: no entry, no broker stop, and no shadow candidate even
though it sat at 77630 inside the visible range. A picture that shows
only the expired plan says the opposite of the sentence beside it.

**The real position now draws, above everything but price.** From the
management panel's own facts, with sources named: `POSITION ENTRY
#ticket SIDE` (solid blue, 2px), `BROKER STOP #ticket SIDE · V7_FACT`
(solid red, 2px), `SHADOW SL #ticket · never sent` (dashed amber),
`POSITION TP` (dashed violet, like every TP — a level, not a forecast).
A stop beyond the visible range — BTC's 72380 was 7% below the bottom
of the chart — is **named at the top of the canvas** instead of being
left off it. A position with no stop draws no stop; nothing is
invented.

**The expired plan's axis labels now say `OLD SL`, `OLD Entry`.** The
old `HIST` suffix read as a status; the eye finds the axis label before
the legend, so the word goes there.

**A regression of my own, caught in the same block.** v5.17 retired the
inverted `PASSED` state; the chart's far-candidate paint still compared
against it, so since v5.17 every far paper candidate had drawn as a
solid bright line — precisely the "chart is big liar" v4.82 had fixed.
It now keys on the disclosed vocabulary itself (`APPROACHING` / `FAR`
draw dashed with the distance named). A test pins both the absence of
`PASSED` and the presence of the new check.

No migration. 709 tests.


## 5.19 — one SELL position opened both cards: the direction was lost at one line

Shyam compared the GOLD and XRP chart pages at the same minute. GOLD had
one real SELL position (#1900277473, orphan/manual). The page rendered
**🟢 BUY — POSITION OPEN** and **🔴 SELL — POSITION OPEN**. The
management panel three screens down knew the side perfectly well.

**Where the direction was lost, exactly.** `app/services/market_map.py`,
function `side_cards`:

```python
pos = bot.get("stage") == "ACTIVE"
for side in ("BUY", "SELL"):
    if pos:
        card = {"state": "POSITION OPEN", ...}
```

A boolean, applied to both sides of a loop. Upstream, `chart._bot_state`
had taken `mgmt["positions"][0]` and emitted `stage = "ACTIVE"` — a
boolean wearing a string — and `setup = "SELL ACTIVE"`, which carried
the side but only as display text. Two other consumers
(`market_map()`, `adaptive_profile.symbol_card`) read the same boolean.
Nothing downstream could recover the side because nothing upstream had
kept it as a field, and `[0]` meant a second position was never counted.

**The fix is a data model, not a sentence.** `position-state-v1`
normalizes every open broker position — side, ticket, origin — into
one state: `NONE / BUY_OPEN / SELL_OPEN / HEDGED / MULTI / SIDE_UNKNOWN`.
Its only source is the broker's own `Trade` rows; it imports nothing
and a test asserts it, so it can never infer a side from a signal, a
plan, a bot state, a chart level or a journal. The card for the open
side says `SELL — POSITION OPEN (ORPHAN · manual)`. The other side says
`ENTRY CLOSED — SELL position open — BUY entry closed`, and why: a BUY
there would be a hedge, which is a management decision, never an entry.
Hedged prints `2 POSITIONS OPEN — BUY 1 / SELL 1` on both. A position
with no reported side is `SIDE_UNKNOWN`, named as stale/mismatched data,
never guessed.

**Four independent fields on the bot state**, per the audit, so
`SELL ACTIVE · NEXT: SL` beside `no active signal` and `EXPIRED PLAN`
can no longer be misread as a new entry:

| field | values | source |
|---|---|---|
| `entry_state` | NO_SETUP / WAIT / READY / CLOSED | the desk's closed-bar engine |
| `position_state` | NONE / BUY_OPEN / SELL_OPEN / HEDGED / MULTI / SIDE_UNKNOWN | broker rows only |
| `management_action` | the management engine's verdict, or NONE | mgmt-v1 |
| `signal_state` | ACTIVE / EXPIRED / NONE | the brain plan's lifecycle |

They render as one line under the headline, ending with the ordering
the audit demanded: **broker position > management > entry signal >
expired plan**. `stage` and `setup` keep their exact values for every
existing consumer (append-only).

**The other three audits, answered.**
- *Live price cannot become a statistic.* The bridge candle exists only
  in the page's JavaScript; the chart router constructs no `Candle` and
  calls no `db.add`, and no statistical engine imports the router or
  the bridge. A structural test pins all of it.
- *The expired plan feeds nothing current.* `_bot_state` never touches
  `Signal` (pinned by an `ast` test), and case F proves an expired SELL
  plan with no position opens no card, sets no position and is never
  the bot's candidate.
- *Two stops, two names.* The levels list now reads `OLD PLAN SL
  (expired) 4377.12` and, when a position exists, prints `CURRENT
  BROKER STOP 4377.69 · #1900277473 · SELL · ORPHAN · V7_FACT — the OLD
  PLAN SL above is the expired plan's stop, NOT this position's`.

**Every case in the audit is a test**: A no position; B/C one BUY, one
SELL; D/E manual (orphan by the platform's own origin rule, never
guessed); F expired SELL plan + no position; G expired SELL plan +
manual SELL (the GOLD page exactly); H hedged. Each case runs the
invariant, and the page is rendered with a count that exactly one card
says POSITION OPEN.

No migration. 706 tests.


## 5.18 — a decision the council never saw is named as one

Yesterday's Telegram line — *FAIL-SOFT used (2/2 today): A TVC:SILVER
traded on Pine trust because the council API failed* — was invisible on
the platform. The mirror carried `status: approved`, council `0/0`,
which is exactly what a routine grade-gate Pine-trust approval looks
like. A trade that bypassed the council because the council was **down**
was indistinguishable from one the council had chosen to wave through.

The bot session now sends three append-only keys on every decision row:
`fail_soft`, `fail_soft_reason`, `fail_soft_count`. The mirror payload
is stored verbatim, so they were already on the rows; this release
reads them in **one place** (`services/fail_soft`) and prints one
sentence everywhere a decision row appears — the signals list, signal
detail, the council page, the live trading cards, and the desk's
production plan:

> ⚠ TRADED WITHOUT COUNCIL, fail-soft 2/2 — approved on Pine trust
> because the council API failed — agent failed: 529. The brain allows
> 2 of these per UTC day, then fails closed.

**Absent is normal, not proof.** `fail_soft: false` is the ordinary row
by contract, and rows from before the mirror carried the key have none.
Neither renders anything, and neither is turned into a "council-
verified" badge — that would be inferring a fact from silence. The
ceiling (2/day) mirrors the brain's `FAILSOFT_MAX_PER_DAY` default; if
the payload ever carries `fail_soft_max`, that wins.

Not a gate. The module imports nothing and a test asserts it.

No migration. 693 tests.


## 5.17 — one clock, one reference price, and a word that meant its opposite

Five findings off a live ETH desk at 22:21 UTC. Shyam stated two of them
as laws — every freshness age from the same bar timestamp; every
distance from the reference price it displays — and the other three were
the desk arguing with itself in public.

**1. Two anchors for one bar's age.** The session panel said the newest
15m bar was "6m since it CLOSED"; the Scalp lane, in the same snapshot,
said "last bar 21m old". A 15m bar opening at 22:00 closes at 22:15: 21
minutes old from its open, 6 from its close. Both true, neither labelled.
Freshness is a safety gate, so `bar-clock-v1` now computes it once and
every consumer prints the same sentence — `bar 22:00–22:15 UTC · 21m
since open · 6m since close`.

**The gate basis did not move.** Every freshness threshold here
(`STALE_BARS` × the timeframe) has always measured from the bar's OPEN,
and still does. Switching to the close anchor would shift every window
by a whole bar — a risk change wearing a tidy-up's clothes. What changed
is that the anchor is now named on the page, and a test pins a bar that
the open anchor calls STALE and the close anchor would have called
fresh.

**2. The lane divided by a price it never named.** The Swing card
printed `|2569.10 − 2392.64| ÷ ATR(4h) 38.72 = 4.56` while the header
read `last 2382.97`. Shyam's hand-check gives 4.81. Both are right: the
lane divides by its own last closed **4h** bar, because the ATR beside
it comes from those same 4h bars, and mixing a 15m price into a 4h ATR
is two moments in one ratio.

That arithmetic stays, and deliberately: `entry_dist_atr` is written to
`LaneObservation` and feeds the fill-rate-by-distance buckets, so
changing what it measures midway would split a measured population
across two definitions and contaminate every bucket already stored
(Evidence Law). What was missing was never the number — it was that
nothing said which price it was. The reference price is now named with
the bar it came from, **and** the same formula against the header's
price is shown beside it, labelled. Both numbers, both explained; the
lane's own remains the one recorded as evidence.

**3. `PASSED` meant "passed by", read as "pass", and was backwards.**
The check row said `✗ Entry reachable: PASSED · 4.56 ATR away` above
`WATCH ONLY — not reachable now`.

Worse than the word: the side test was inverted for its own stated
purpose. **A BUY LIMIT sits BELOW the market and fills when price falls
to it**, so price above a buy limit is the ordinary awaiting-a-pullback
state of every candidate this desk generates — v4.36 flagged exactly
that as "blown through". The same card said so itself: *"before the
limit fills"* in the invalidation line, `PASSED` in the label. And
because `PASSED` outranked everything past 0.25 ATR, `AT ZONE / NEAR /
APPROACHING / FAR` — the vocabulary the desk legend documents — was
effectively unreachable, which is why no screenshot ever showed it.

The distance state is now only the disclosed distance vocabulary; which
side price sits on is a separate `side` field in fill terms (`AWAITING`
/ `THROUGH`); and the reachability row leads with its own verdict
(`NOT REACHABLE · FAR · 4.81 ATR away`). **v4.36's real finding is kept
and made honest**: price alone cannot tell whether an order at a level
filled — that is a broker fact (V7_FACT), not an arithmetic one — so the
caveat is stated instead of inferred. Display only: the decision and its
reasons are fixed before distance is computed, and a test asserts it.

**4. ACTIVE is a clock state, not a claim about the levels.** The chip
read `weekly outlook ACTIVE` while price sat below the weekly range and
the bear leg was already marked triggered. ACTIVE answers "is this
outlook inside its validity window?"; whether a level has been crossed
is a price question. `state` keeps its exact values; `condition`
(`INTACT` / `TRIGGERED` / `UNKNOWN`) is the separate answer, and stays
UNKNOWN rather than guessing INTACT when there is no price to judge with.

**5. Historical outlooks get the historical brief's discipline.** An
outlook thesis quotes a price from when it was written ("last close
2528.54") beside a live 2382.97, with only the reader's memory to
separate them. Every outlook card now carries **written at · price at
writing · price now · age**, the same four facts v5.16 gave the brief.
No column was added and no row back-filled: the price at writing is
**measured** from stored candles — the way the scorecard already grades
legs — and stays UNKNOWN when no bar covers that moment.

No migration. 686 tests.


## 5.16 — four labels answering questions nobody could see

Shyam read a live SILVER Trade Desk at 21:46 UTC and found four things
wrong with it. All four turned out to be the same species of fault: a
screen printing a TRUE value under a label that answered a DIFFERENT
question, with the question invisible. Nothing below was a wrong
number. Every number was already right.

He also asked whether this was SILVER's problem. **It was not.** All
four live in code paths every asset renders, and a test now runs the
new read models across several unrelated symbols to keep it that way.

**1. "DATA STALE" named a symptom and stopped.** At 21:46 the newest
closed 15m bar was 20:30, the market chip said OPEN, and the only
diagnosis available was *"DATA STALE, judged on old bars"*. But STALE
covers at least four different facts that call for opposite actions — a
broker's nightly break is nothing, a dead reporter is an incident — and
the panel could not tell them apart. It can now, because the evidence
was already in the candle table: **is this symbol behind ALONE, or is
the whole feed behind with it?** `feed-diag-v1` answers that from the
cohort of every other tracked feed — `FEED_WIDE` (the platform stopped
receiving, and here is which peers stopped in the same bar) versus
`SYMBOL_ONLY` versus `MARKET_CLOSED` versus `NEVER_POSTED`. It **never
concludes a symbol is retired, delisted or "not expected" from
silence** — silence is the symptom under investigation, and a rule that
read it as "nothing was due" would let a real outage suppress its own
alarm. `SYMBOL_ONLY` is where the evidence runs out and it says so: a
stopped feed and a broker session break look identical from candles, so
the state names both and declares neither. `CANNOT_SEPARATE` is a real
answer here, not a failure to try.

**And the arithmetic that looked broken wasn't.** *"latest closed 15m
bar 20:30 UTC (61m since close)"* at 21:46 — 20:30 is the bar's OPEN,
it closed at 20:45, and 61m is measured from the close. Both numbers
were always right; only one of the two timestamps was ever shown. The
bar is now named by its span: `20:30–20:45 UTC (open–close; 61m since
it CLOSED)`.

**2. One UNKNOWN, two opposite causes.** *"15m EMA200 65.136 · flat ·
UNKNOWN STALE"* declared the EMA200 unknown while printing it. Two
different laws both end at that word: the insufficient-history law
(under 200 closed bars, **no EMA200 is computed at all**) and the
Freshness Law (a real EMA200 from 200+ bars whose **trend LABEL is
withheld** because the bars are stale). The legend explained only the
first, which is what made the second unreadable. `label_state` splits
them — `NO_DATA` / `WITHHELD` / `TREND` — and the desk renders *"no
EMA200"* against *"trend WITHHELD"*. `label` itself is unchanged:
append-only, every existing consumer reads what it always did.

**3. News was three questions wearing one word.** The chip row said
`news LOW` while the Brief on the same screen said news risk was HIGH.
**Both were true.** The platform has always measured three different
things and called them all "news":

| dimension | question | vocabulary |
|---|---|---|
| `calendar_risk` | how close is the next HIGH-impact event on ANY asset? | HIGH/ELEVATED/LOW/UNKNOWN |
| `symbol_news` | does that event affect THIS symbol, and how close? | HIGH/ELEVATED/LOW/UNKNOWN |
| `event_window` | strongest impact class recorded in ±24h for this symbol, **released events included** | HIGH/MEDIUM/LOW/NONE_RECORDED/UNKNOWN |

A symbol can honestly read LOW on the second and HIGH on the third at
the same instant — nothing high-impact is coming, and something
high-impact already landed. That is not a contradiction; presenting the
two without their questions was. `news-lens-v1` publishes all three by
name with the question each answers, the desk prints them, and the
Brief's narrator now receives them named and is forbidden from writing
"news risk is HIGH" without saying high on WHICH dimension. **No
threshold moved**: `symbol_news` carries the identical value the
planner's NEWS gate has always gated on, and a test pins it to
`build_snapshot`. A dead or empty calendar stays UNKNOWN on every
dimension, never LOW.

**4. A brief is a frozen snapshot and now says so.** One brief is
written per asset per session block, so **by design a brief spends most
of its life historical** — the 13:00 NEWYORK brief is still the newest
one at 21:46. For those eight hours it wore an emerald `data LIVE`
chip: a state true AT WRITING, rendered in the present tense, beside a
price 1.5% behind the desk's own. Age is a fact about a brief, not a
defect in it, so the header now carries it, `LIVE` becomes `LIVE AT
WRITING`, and a `🕰 HISTORICAL BRIEF` band shows the brief's price and
the desk's current price side by side — *"the difference is the market
moving, not a disagreement between two engines."*

**The threshold is not a new invented number.** A brief stops speaking
for now at exactly the moment the platform's own candle-freshness
window closes (`STALE_BARS × 15m`): past that, the desk would not call
its own candles live either. Same law, one number, no second truth
system. The age is computed **in the router**, because `generated_at`
comes back naive from the database and an aware/naive subtraction in a
template is a 500 — v5.14 shipped exactly that shape.

**Both new template blocks are conditional, and both are RENDERED by
tests, not grepped.** That is the v5.14 lesson: grepping the source
proves the words were typed; only a render proves the branch executes.

Nothing here approves, rejects or colours a signal. No engine reads
`feed_diag`, and `news_lens` is a naming layer over measurements the
platform already made.

No migration. 671 tests.


## 5.15 — the blind window between the law and the board

From Shyam's Radar: XRP STALE 1d, SILVER 2d, US100 5d, and the question
"can this be fixed permanently?"

**The honest answer to the Radar itself is no, and it must stay no.**
The v18 council pushes bias; this platform mirrors it. Those rows read
STALE because the brain stopped speaking, and repairing the display
would be exactly the Freshness Law violation the law exists to prevent —
a stale bias rendered as a direction. The Radar is already telling the
truth: *"brain silent Nd — candles unaffected"*. The fix is bot-side.

**But the question exposed a real platform inconsistency.** The
Freshness Law invalidates a bias at **24 hours**; `check_bias_coverage`
only opened an incident past **5 days**. In between, the desk said
INVALID while the board said GREEN — two pages disagreeing about whether
the same silence mattered, with XRP and SILVER sitting precisely in the
gap. Those symbols are now **NAMED on the board** with the law that
makes them invalid, and deliberately **not alarmed**: a symbol quiet for
a day is a fact to see, not a fault to raise. The incident threshold
stays at 5 days.

**And a recurrence is now named as one.** SILVER and US100 went quiet,
recovered, and went quiet again. The incidents table already recorded
that — every recovery resolves an incident and the next fault opens a
fresh one — but nobody was reading it. A returning fault now carries
`OCCURRENCE #N — this condition has recovered and returned N times
before; fixing the symptom N times has not held.` **A recurring gap has
a different cause than a one-off**, and a reader cannot see that from a
single open incident.

No migration. 655 tests.


## 5.14 — a 500 on /chart?symbol=NVDA, and the test that should have caught it

`jinja2.exceptions.UndefinedError: 'tier' is undefined`, chart.html:662.

v5.09 added a block that renders the liquidity tier, and when I moved
those values inside the `ny` envelope I renamed every reference **except
one**, buried in a class expression: `if tier.tier == 'REGULAR'`. Jinja
raises on attribute access against an undefined name, so the page 500'd.

**Why 652 tests missed it, which is the part worth keeping.** The block
is guarded by `tier != 'NOT_APPLICABLE'` — and NOT_APPLICABLE is exactly
what every non-single-stock returns. Every page test in this suite
renders GOLD, so the block **never executed once**. I tested the
functions (`liquidity_tier` across five tiers and both DST seasons) and
never rendered the page they feed. **Testing the function is not testing
the page**, and a branch that runs for one symbol needs a test that uses
that symbol.

The new test renders `/chart` and `/desk` for NVDA, asserts a real tier
string appears — so it cannot pass vacuously if the block stops
rendering — and checks GOLD still renders without it.

**Shyam found this by opening the page.** That is twice in two releases
that a live screen caught what the suite could not: v5.10 rendered
nothing at all, and this rendered nothing but an error. Both were the
same mistake in different clothes — building a read model and not
looking at what it draws.

No migration. 653 tests.


## 5.13 — three from the live screens: a map arguing with its machine

"We update one but get back two." All three were real, and none was a
new bug — each was a fact that stopped being true while its display kept
insisting.

**The service map described an 8-August note, not the box.** It said the
NSSM service was REMOVED and carried the instruction *"never reinstall;
the Scheduled Task is the way"* — while the reporter now runs AS NSSM
service `BrotherBotReporter`, attached to 52834417, and that is the
intended launcher. **A map that argues with the machine it describes is
worse than no map**, and this one gave an instruction that would have
undone the working setup. Corrected from the box.

The old lesson is **kept, dated, not erased**: 2026-08-08 recorded a
real Session-0 failure at the time. Why it works now is not recorded,
and I did not invent a reason — only that it is measured to.

**52901228 is NOT EXPECTED, and still named.** One reporter serves both
terminals by design, so that login has had no writer since 2026-08-27
and never will. Reporting it red is a false alarm, and a board whose
first row is a false alarm teaches the reader to skim. It is recorded as
a HUMAN FACT with its cover (`REPORTER_COVERAGE`), never inferred from
silence — *"quiet long enough, therefore not expected"* would let a
genuinely dead reporter excuse itself by staying dead, which is the same
trap refused for delisting in 5.05 and for heartbeats in 5.06.

**Day PnL rendered `128.71000000000095`.** Money is now rounded at the
DISPLAY boundary — the stored value keeps its full precision, only the
pixel changes. The `money` filter already existed; the v7 page simply
never used it. While there: a negative now reads `-$42.50` rather than
`$-42.50`, because the sign belongs to the amount and not to the
currency symbol.

**One existing test had encoded the wrong fact.** `test_service_map_page`
asserted the string "never reinstall" — it was guarding the stale note.
Updated to follow the machine, and to assert the history survives.

No migration. 652 tests.


## 5.12 — the box measured my "cheap" read model at 2,180 ms

The v5.11 timing run on production data, and it caught the one thing the
refactor got wrong.

```
    127.9 ms  desk_view
   2179.8 ms  desk_summary (the one evidence read)
   2307.7 ms  DESK TOTAL
```

**`desk_summary` was the compact line I called "one cheap read model"
and shipped uncached.** It calls `fill_rate_by_distance` — the same
aggregation that costs 2,457 ms in the Lab. Thirteen aggregations came
off the live path and one stayed, so /desk still paid 2.3 seconds and
91% of the win was an accounting artefact of where the work was
counted. **Cheap was an assumption; the measurement refuted it.**

Now cached for 10 minutes — a pooled figure over thousands of historical
rows does not change between two page loads a minute apart — and the
**sweeper warms it every cycle**, so the reader who opens the desk first
after a restart is not the one who pays the cold miss. That was exactly
the reader the split was meant to protect. Expect /desk ≈ **130 ms**.

## NVDA had a full desk and an empty brief

Reported live. Not broken code: **`CORE_UNIVERSE` is a hardcoded
eight-symbol list** and `brief.maybe_refresh` iterates only it, so a
symbol absent there gets no brief however many candles it has. NVDA
joins it.

**Stated because it is not free:** each symbol in that list is one AI
brief per session block, so this grew by ONE named asset rather than
being pointed at every tracked symbol — a 2.4× brief spend is a budget
decision, not a refactor.

**And the general lesson is now written down** (OPEN_ITEMS): adding an
asset touches THREE places — the alias map, this universe, and the
reporter's symbol list. Everything else follows the candles on its own,
because `/desk`, `/chart`, `/brain-view` and the lane collector all read
`tracked_symbols`. `/radar` is the one exception; it waits on a brain
bias push.

**Bot learning is untouched by all of this.** The collector still writes
lane observations every sweep from `tracked_symbols`; the evidence
tables, floors and denominators are the same rows. Only the page that
displays them moved.

No migration. 649 tests.


## 5.11 — the Trade Desk stopped being a research laboratory

`/desk` had become half cockpit, half database report. It ran **thirteen
historical aggregations on every request** — contamination counts, the
distance funnel, the >3 ATR microscope, MAE/MFE, sensor populations,
Phase-1 coverage — whether or not a reader ever scrolled to them. A page
read while a market is moving must not summarise 47,000 observations
before it can print the price.

**The research moved WHOLE to `/evidence`.** Nothing was deleted,
nothing re-derived, nothing re-bucketed: every section calls the same
function it always called, so denominators, sample floors, UNKNOWN
handling, contamination accounting, the resolved/filled definition,
no-fill and pending censoring, birth provenance and Pine-version
separation are byte-for-byte what they were. **This is a data PATH
change** — moving evidence must never quietly re-derive it.

The desk keeps one cheap line: `EVIDENCE · MEASURED · n=… ·
expectancy +0.106R`, and a link. The Evidence Law rides with it — under
20 filled it reads **LOW SAMPLE** and says "this is luck, not a
measurement", so a thin sample cannot look authoritative on the fast
page just because it is short.

**Not hidden — not executed.** The order was explicit that CSS-hiding
would leave the server doing the work anyway, so a test asserts the desk
route's source contains none of the thirteen heavy names, and that the
lab still contains all thirteen. Structure promised only in a comment
drifts back within two releases.

**Two things travelled by accident and came back.** The first cut sliced
through the Daily Brief card, and the "How to read this desk" panel —
which carries the desk's own two refusals, *the WHY block never says a
trade is good* and *nothing on this page places, modifies or closes an
order* — left with the evidence. A page that shows levels must say on
itself that it cannot place them. Both restored, and the existing desk
test caught it, which is why that test exists.

**Still not a gate.** No planner, engine, council, risk path or executor
reads the new page. These numbers describe the market; they never
approve, reject or colour a signal — the sentence survived the move
verbatim, and a test pins it.

**Measurement is yours to take, not mine to claim.** This dev database
is 819 KB and stale, so any latency figure from here would flatter the
result. `scripts/page_split_timing.py` runs on the box, best-of-three,
and prints the live path, the historical path, each section's cost and
the share removed from the live request.

No migration. 647 tests.


## 5.10 — v5.09 built the read models and rendered none of them

Caught by Shyam asking whether anything had changed, one day before a
big news day. Work order A said **print** the side and **stamp** the
tier. v5.09 returned `side`, `level`, `tier` and `earnings` in the
envelope and wired **none of them to a page** — the data existed, no
human could see it, and the tests all passed because they tested the
functions rather than the screen. A read model nobody reads is not a
delivered read model.

Now rendered on `/chart` and `/desk`:
- **the side beside the state** — `BREAKOUT_CONFIRMED · UP (above
  218.550)`, coloured, with the level that broke;
- **the liquidity tier** for single stocks, with its reason;
- **EARNINGS DATE UNKNOWN** in words when no MAJOR_EARNINGS row exists.

They ride INSIDE the `ny` envelope rather than as separate context
names, so they reach every page that already renders it instead of
every route having to remember two more arguments.

### Did any of this change the OLD assets? No — and it is now asserted

The honest answer to "is anything different for GOLD on Friday" should
not be a promise, so it is a test. Three places where a change could
have leaked into an existing symbol are pinned:

- **cross-asset inputs** for GOLD, US100, EURUSD and BTC are byte-for-byte
  what they were; NVDA was ADDED, nothing was re-weighted;
- **every old alias** still resolves exactly where it did (XAUUSD→GOLD,
  USTEC→US100, USOIL→OIL, XRPUSD→XRP, TNX→US10Y …); the NVDA entries are
  additions and no name was re-pointed;
- **only US10Y is retired**, and every live symbol asserts as not retired.

And the new card fields are inert elsewhere: for any instrument that is
not a single stock, tier and earnings are NOT_APPLICABLE — present in
the envelope, silent on the page.

Everything shipped v5.00-5.10 is observability or display. No gate, no
threshold, no sizing and no signal path was touched; the platform still
cannot place an order.

No migration. 643 tests.


## 5.09 — the NVDA card: what the market DID, beside the tier it did it in

Work order A, read models only. No strategy, no engine, no new number
that was not already measured somewhere else.

**A1 — the side is part of the state.** `BREAKOUT_CONFIRMED` alone made
the reader hunt the detail string for a direction, and a state a reader
has to decode is a state they will decode wrong. Sided states now carry
`side` (UP/DOWN) and the `level` that broke — **never BUY/SELL**: this
card judges what the market did; only an engine may say what to do about
it. A guard test asserts neither word can appear. `side` is attached
only where direction is MEASURED (a close beyond a named edge); WAIT,
WATCH and NO_TRADE carry `None`, because a side there would be a
forecast wearing a state's clothes. Every branch returns the same keys,
including the FAULT wrapper — tested by forcing a fault, not by counting
strings.

**A2 — single-stock liquidity tiers, computed in New York.** REGULAR /
PRE_MARKET / AFTER_MARKET / OVERNIGHT / WEEKEND. The same state at 03:00
and at 15:00 is not the same fact. **The window is derived from
America/New_York, not fixed UTC hours:** 09:30-16:00 local is 13:30-20:00
UTC in summer and 14:30-21:00 in winter, so a hardcoded UTC pair is
silently wrong for four months a year — and this system has already paid
once for a clock that looked right. No Asia/London lanes were built: an
FX pair has sessions, a stock has an exchange bell, and anything that is
not a single stock reports NOT_APPLICABLE rather than pretending.

**A3 — "earnings date UNKNOWN", in words.** For a single stock the
earnings date is the largest scheduled risk there is, so an omitted date
reads as "nothing scheduled" — exactly the failure the news gate exists
to prevent (MISSING NEWS is UNKNOWN, never low risk). It stays UNKNOWN
until the calendar carries a MAJOR_EARNINGS row, which the bot side owes.

**A4 — cross-asset order: US100 first, DXY second.** A reader takes the
first row as primary context, and Nvidia already drives the index's
earnings playbook, so the index is the nearest thing to a second witness
on the stock. Yields ride Pine's `yield_dir` and are not duplicated here.
They remain TWO exposures wherever risk is summed until PLAT-EXPOSURE-1
ships as a logged human decision.

**A5 — a spread is labelled with the tier it was sampled in.** 0.02 in
the regular session and 0.02 overnight are not the same measurement, and
a bare number invites comparing them as if they were. **Limitation,
stated rather than hidden:** only the newest sample is stored, so this
labels the one reading that exists. Showing regular and after-hours
figures SIDE BY SIDE needs a spread history the platform does not keep —
a schema change, not a rendering change.

**C10 — US10Y means the YIELD, permanently** (recorded in OPEN_ITEMS).
Pine's `yield_dir` is the yield; the broker's UST10Y candles were the
note PRICE, and they move inversely — one name over both would not be
noisy, it would be backwards. Any future note-price series gets its own
name. Append-only: the meaning of an existing name is never re-pointed,
because history stored under it was measured against the old meaning.

No migration. 641 tests.


## 5.08 — NVDA: the alias lands before the feed

One line, and the ordering is the whole point.

Pine alerts arrive as `NASDAQ:NVDA` and already canonicalize to `NVDA`.
The reporter will push candles under the BROKER name **`NVDA.NAS-24`**
("NVIDIA Corp 24/5 CFD", digits 2, vol min/step 0.1, 1 lot = 1 share,
trade_mode FULL, USD). Without the alias those are **two lineages for one
instrument** — signals under one name, candles under another, neither
able to see the other.

The v5.03 naming contract refuses to merge lineages after the fact,
because merging invents history that was never measured. So the alias
ships BEFORE the reporter's symbol list changes: `NVDA.NAS-24`,
`NVDA.NAS` and `NVDAUSD` all resolve to `NVDA`, and the test asserts
both roads lead there on the day the feed turns on rather than after.
Append-only, as every alias entry before it.

Also merged: the bot side's `.gitattributes` pinning `agents/** text
eol=lf`. A default Windows checkout rewrites LF to CRLF and turns a
MEASURED match into AMBER for no reason — the digest comparison shipped
in 5.07 only means something if both sides hold the same bytes.

**Not built, and deliberately: NVDA and US100 as ONE exposure.** The
measurement is right — Nvidia is already the MAJOR_EARNINGS driver
behind US100, so summing them as independent risk would understate a
correlated position. But coupling two symbols inside anything that sums
risk is a risk-semantics change, and Iron Rule 3 says risk is never
widened or narrowed silently. It ships as its own change, with its own
tests, named as Shyam's decision. Recorded in OPEN_ITEMS as
PLAT-EXPOSURE-1.

No migration. 636 tests.


## 5.07 — a commit is a label, a digest is a measurement

Row 4 had **five writers**: four orphan reporter processes from 8 August
still holding 1.1.0 in memory (one detached from its terminal) plus the
NSSM service. That is why its values flapped, and why `mt5_running` read
false while candles kept arriving. The orphans are stopped and
reporter 1.7.0 runs on the service.

The bot side's suggestion, taken: `git_production_match` was comparing
`git_commit` STRINGS. A commit string says what somebody believes was
deployed — it can be stale, copied, or simply wrong, and **nothing on
this side could ever check it**. It was a label wearing a verdict's
clothes.

The heartbeat now carries `file_sha256`, the digest of the reporter file
the process is actually running, and the check compares it against the
sha256 of `agents/mt5_reporter/mt5_reporter.py` **as this deployment
ships it**. The container has no `.git`, so a commit still cannot be read
at runtime (the v4.33 lesson) — but the file is in the image
(`COPY agents ./agents`), and bytes are the thing the label was only ever
standing in for. Four honest states:

- **GREEN — MEASURED match**, with the digest printed.
- **AMBER — running bytes differ from shipped**, both digests named. A
  DIFFERENCE IS NOT A FAULT: the reporter may legitimately run from its
  own sidecar repo at another commit, so the check reports the
  difference and never says "wrong". A guard test asserts that word
  never appears in the evidence.
- **UNKNOWN — labels only, unverifiable**, when a commit is reported but
  no digest: it now says out loud that nothing was measured, instead of
  quietly implying it was.
- **UNKNOWN — cannot measure**, if this deployment does not ship the file.

### ⚠️ MIGRATION REQUIRED (Postgres) — run before the app starts

```sql
ALTER TABLE vps_status ADD COLUMN IF NOT EXISTS file_sha256 VARCHAR(64) DEFAULT '';
```

Same rule as 5.00, learned the same way: **code ahead of its migration is
DOWN, not degraded.** Migrate, then restart.

No new tables. 629 tests.

## agent-only (bot side, 2026-09-02) — mt5_reporter 1.7.0: the heartbeat carries its identity

Answers v5.06's one-line ask, and the finding under it. The live row said
`reporter-1.1.0` while this repo holds 1.6.0: the Windows box has run a
reporter five versions behind — without the two-witness broker clock,
without the per-bar DST conversion — and `git_production_match` could not
say so because nothing on the heartbeat named a commit.

- `/api/v1/heartbeat/vps` now carries `service_version`, `git_commit` and
  `file_sha256`. The commit comes from the deploy step (`BB_GIT_COMMIT` or a
  `DEPLOYED_COMMIT` sidecar), never from a guess: absent stays "" and the
  board stays UNKNOWN, which is the truth. The sha256 of the running file is
  the second witness no typed label can fake (extra key; older platforms
  ignore it, this one may adopt it).
- When `terminal_info()` is None the reporter now logs WHY it is about to
  report `mt5_running=false` (the 5.06 "reporting but NOT TRADING" RED), so
  the log explains the board instead of leaving a silent false.
- Deploy note in `agents/mt5_reporter/README.md`. No schema change, no
  migration — the three fields already exist on `VPSHeartbeat` (v5.00).

- `.gitattributes`: `agents/** text eol=lf`, so a Windows checkout ships the
  same bytes the repo holds. Without it a default `core.autocrlf=true`
  clone hands the box a CRLF copy (digest c09a5bc2…) and the measured match
  reads AMBER against the shipped e4dcc04b… for no reason.

Tests: `tests/test_reporter_identity.py` (6). Platform VERSION untouched;
fold into the next release.

## 5.06 — a fresh heartbeat is not health

The live `vps_status` rows answered INC-0003 and then handed over a
bigger finding than the one being investigated.

```
 1 | 2026-07-25 17:51:22 | cpu 23   | ea t | mt5 t |                |
 2 | 2026-07-25 17:51:22 | cpu 23   | ea t | mt5 t |                |
 3 |                     | cpu 0    | ea f | mt5 f |                |
 4 | 2026-09-02 13:28:07 | cpu 56.4 | ea t | mt5 f | reporter-1.1.0 |
```

**Row 4 is the live reporter — and it says MT5 IS NOT RUNNING.** Fresh
every minute, `ea_running=true`, `mt5_running=false`. The old check read
the timestamp and nothing else, so it would have called that GREEN. That
is Iron Rule 6 word for word: an executor served 200s for six days while
placing nothing. What a live row REPORTS is now checked, not just when
it last spoke, and a reporting-but-not-trading executor is RED with the
distinction spelled out — this is not staleness.

**Rows 1 and 2 are demo records written once on 25 July** (identical
timestamps to the millisecond, identical cpu/ram) and row 3 never
posted. Treating every stored row as an expected witness held the board
red on dead records. Silence is now a fault only where a report is
EXPECTED, and expectation is a fact — does the user have an ACTIVE MT5
account — never an inference from age. "Silent long enough, therefore
not expected" would let a genuinely dead executor silence itself by
staying dead: the same trap as inferring a delisting from silence, and
refused for the same reason. Unexpected and never-posted rows are still
named on every verdict.

**Also settled:** row 4's `git_commit` is empty, so
`git_production_match` stays UNKNOWN by construction. The live reporter
is `reporter-1.1.0`; one field on its heartbeat is all that check has
ever needed.

**And a test-hygiene lesson paid for a fourth time.** The first draft of
these tests borrowed user ids 1-4 and deleted their rows to get a
controlled board — which wiped SEEDED MT5 accounts and broke ten tests
across six unrelated modules. Worse, the rewrite left the old versions
duplicated at the end of the file, and Python takes the LAST definition,
so the fix appeared not to work while the broken code was what actually
ran. Tests now create throwaway users, restore the VPS board exactly as
found, and never delete a row they did not create.

No migration. 628 tests.


## 5.05 — a retired instrument is not a broken feed

The bot side closed INC-0001 from the box: US10Y's feed did not break,
the **instrument ended**. A broker contract roll with no successor —
neither terminal's catalogue carries a US 10-year contract. 12,949 rows
over 19 months, stopping 2026-08-27 20:58 UTC, and nothing on either
side of the code did it.

Left alone, `candle_freshness` would have held that RED **forever**. A
permanently red board is a board nobody reads, so the third finding of
this milestone would have quietly destroyed the value of the first two.

`RETIRED_SYMBOLS` records the instrument with its date and the evidence
that closed it. Retired symbols raise no incident and are **still named
on every verdict** — retired is not hidden, it is a different fact
reported as itself, exactly like NEVER_POSTED and UNREACHABLE.

**The rule that makes this safe, and the reason it is a hand-written
table:** retirement is a HUMAN DECISION, never an inference. Nothing
here may conclude "silent for N days, therefore delisted" — that
reasoning would let any real outage suppress itself by lasting long
enough, which is the worst failure this file could have. A guard test
asserts no age or count appears anywhere near the decision, and an entry
missing its date or its reason retires nothing (fail closed: a
half-written retirement must not silence a live fault).

**Known limitation, stated rather than papered over:** the registry
lives in `services/engineering.py` and only the watcher reads it. The
macro panel will still show US10Y as UNKNOWN, which is correct but
unexplained — UNKNOWN with a reason is better than UNKNOWN, and that is
a later, wider change than this one should be.

No migration. 627 tests.


## 5.04 — the 404 that named the symptom and hid the cause

The bot side's authenticated POSTs 404'd for INC-0001 and INC-0002. The
ids were fine and the rebuild changed nothing: **they send
`incident_id`, the route read only `public_id`.** The id arrived empty,
the lookup ran on `''`, and the reply said `no incident ''` — an error
that reported what happened and concealed why, which is exactly the
failure this milestone exists to stop. It cost a round trip.

Three changes, all to the contract's honesty:

- **Both keys accepted.** `public_id` stays canonical; `incident_id`
  works. Accepting a second key is an ADDITION, never a rename, so the
  append-only contract holds. This is deliberately NOT the "silent alias
  patch" refused for SYMBOL names one release ago: a request field has
  no stored history, while a symbol alias fuses two data lineages into
  one row. Different risk, different answer.
- **A missing id is now 400, not 404.** A missing field is a bad
  request; 404 means "no such incident" and should only fire when an id
  was actually supplied. The 400 states the contract and lists the keys
  it did receive, so the next caller fixes it without asking anyone.
- **The 404 says ids are stable** — allocated once, never renumbered by
  a rebuild — so nobody has to wonder whether a deploy moved them.

Recorded for the record: **incident ids have never been renumbered.**
`_next_public_id` allocates from the highest id that exists and no
release renumbers; INC-0001/2/3 have meant the same three faults since
21:57:32 on 1 Sep.

No migration. 625 tests.


## 5.03 — INC-0002 was two findings wearing one incident

The bot side asked for a NAMING CONTRACT decided once and recorded, not
a silent alias patch. Reading the code first shows the contract already
exists, and that half of INC-0002 was my watcher's false alarm.

`canonical_symbol()` maps **USOIL → OIL** and **XRPUSD → XRP** on every
ingest path, bias included. So a bias row stored under `USOIL` can never
be written again: today's USOIL push lands on `OIL`. Those rows are
**frozen by construction** — pre-alias legacy storage — and reporting
them as a "brain push coverage gap" sent the bot side hunting for a push
that is arriving correctly under the canonical name.

`check_bias_coverage` now separates the two:
- **UNREACHABLE** — the row's name canonicalizes to a DIFFERENT name, so
  ingest can never reach it. Named with what it resolves to
  (`USOIL→OIL`), never counted as a gap, no incident opened.
- **Coverage gap** — a row under its OWN canonical name that stopped
  updating. `USA500` is not in the alias map, so its 34 days is a real
  finding and still opens its incident.

**The contract, for the record, because it was already decided:** the
platform's canonical names are the contract, `SYMBOL_ALIASES` in
`routers/webhooks.py` is where a name is agreed, and every entry there
was added after a real incident (v3.13 macro tickers going dark, v4.12
altcoins opening silent second rows, v4.13 v7's word-names killing XRP
and LTC orders at MT5). Adding an alias is how the two sides agree on a
name. It is APPEND-ONLY like every other contract here.

**Not decided here, because it is not mine:** what happens to the dead
rows. Merging or deleting them destroys stored history, so it is
Shyam's call, made once and logged — the board will keep naming them as
UNREACHABLE until then, which costs nothing and hides nothing.

No migration. 624 tests.


## 5.02 — an incident may not keep asserting what its watcher can no longer see

Found while preparing INC-0003's record for review, before the board
was asked to justify an approval.

`run_checks` resolved an incident on GREEN and did nothing on UNKNOWN.
So the moment v5.01 turned `heartbeats` from RED into UNKNOWN, INC-0003
would have sat open forever displaying *"beyond 15m: user 1 54971m"* —
evidence its own watcher had stopped standing behind. An incident whose
record outlives the observation that created it is the same failure as
a stale bias rendering as a direction.

UNKNOWN still does **not** resolve, and that is deliberate: UNKNOWN is
not recovery, and this platform does not close an incident it did not
watch recover. Instead the record is annotated once — the original
evidence kept, a dated line appended saying the check can no longer
observe the condition and why — and the status is left to a human,
which is exactly what REJECT is for. The annotation is idempotent, so a
watcher reporting UNKNOWN every minute cannot spam the record.

No migration. 622 tests.


## 5.01 — the board's own first false alarm

v5.00's watchers ran unattended within a minute of deploy and opened
three incidents. Two were real. The third was mine.

`check_heartbeats` counted a row that had **never reported** as a LATE
row, and raised HIGH "heartbeat stale" against it. That is the exact
distinction the rest of this platform is built on — NEVER_POSTED is not
STALE, and STALE is not a direction — enforced in `brain_view`, in
`bias_coverage`, in the bias sentinel, and then broken in the one place
whose whole job is to be trusted. **A monitor whose first act is a
false alarm teaches its reader to ignore the board**, which costs more
than the check was ever worth.

Now three facts, three words. If nothing has EVER posted a VPS
heartbeat the check returns **UNKNOWN — "the channel is unwired, not
healthy"** and opens no incident: unwired is neither passing nor
failing, and saying so is the honest answer. A row that genuinely
stopped reporting is still RED, with never-reported rows named
separately instead of padding the late list.

It also reads a **second, independent liveness channel**: the council's
`brain_status` artifact (30-minute cadence, `services/brain_status.py`).
The two are not interchangeable — an executor's reporter can be silent
while the council still posts, and vice versa — so both are read and
both are named on every verdict, GREEN included.

No migration. 621 tests.


## 5.00 — OBSERVABILITY MILESTONE: the engineering desk, and one page per symbol

Two eyes, both deterministic. Nothing here decides a trade, and nothing
here can deploy.

### Part 1 — /admin/engineering (System 1: does the machine work?)

Seven watchers, run by the sweeper every cycle and by a Run-checks
button on demand. **Every one is arithmetic** — no model, no LLM, no
judgement call; a check that cannot be computed says UNKNOWN and a
check that has never run reads UNKNOWN, never GREEN (Iron Rule 5 read
onto our own health board).

- `candle_freshness` — newest CLOSED bar per tracked symbol against the
  MARKET clock (90 min AMBER / 240 min RED), so a quiet weekend is not
  an outage.
- `bias_coverage` — per-symbol clocks on the v18 push; a symbol whose
  bias has not moved in 5 days is RED. This is the watcher that would
  have shouted about SILVER on day one instead of day six.
- `heartbeats` — executor/reporter staleness (15 min), because a
  service that stops beating stops trading in silence.
- `fallback_id` — the share of recent signals arriving with a generated
  id instead of Pine's own (>20% RED): a proxy for a mirror that is
  dropping fields.
- `signal_volume` — today's count against a 7-day baseline for the same
  session; a collapse to a quarter of normal is a fault, not a quiet
  market.
- `git_production_match` — the commit the box reports against the
  version this code names, so "is it deployed?" stops being an
  investigation (the v4.33 lesson, now automated).
- `payload_contract` — the last 50 mirrored payloads checked against
  the APPEND-ONLY field list (Iron Rule 2). A removed field is caught
  by a machine, on the day it happens.

**Incidents are append-only in their history.** A failing check opens
ONE incident per (check, service) and UPDATES it — a flapping check
does not print a hundred twins. Recovery RESOLVES it and stamps when.
A new fault after a recovery opens a FRESH incident: reopening would
lose the fact that it came back.

**The wall between approve and deploy is the point.** APPROVE / REJECT
write an audit-logged decision and flip a status. That is all they do.
There is no deploy path, no SSH, no call to any box, and no route on
this platform that can move a stop or place an order — this page is a
notebook, not a hand. The bot-side agent may POST to
`/webhooks/brain/incident` to report work (INVESTIGATING,
PATCH_PROPOSED, evidence, tests); it is REFUSED if it tries to set
APPROVED, REJECTED or RESOLVED. **Nothing may approve its own fix.**

### Part 2 — /brain-view (System 2: what does the desk KNOW?)

One page per symbol that assembles read models which already exist and
adds **no intelligence whatsoever**: price + structure, bias + council,
MTF trend context, latest brain plan, open broker position, outlook
board — each beside its own SOURCE → TIMESTAMP → FRESHNESS.

The three honest absences stay three different words: **LIVE**,
**STALE** (it exists and is too old to use), **NEVER_POSTED** (nobody
ever sent one). Collapsing the last two is how a symbol nobody has ever
pushed starts looking merely late. A stale bullish bias renders as
STALE and prints "never a direction" — it does not render as bullish.

A guard test (`test_no_new_intelligence_is_computed_here`) parses the
module, blanks every string literal, and fails on verdict vocabulary or
on any comparison that is not one of the two the module is documented
to make. The page is free to EXPLAIN in prose what it refuses to
compute; it is not free to compute it.

Three bugs the new tests found before Shyam's screen did: the trend
panel iterated a list as a dict (500 on any symbol with context), an
untracked `?symbol=` rendered a wholly empty brain under a name the
desk never heard of, and — the useful one — a dev DB missing
`signals.fired_at` proved FAULT-not-raise works: the panel named its
fault instead of blanking the page.

### Three faults the watchers themselves shipped with

All three were caught by the suite, not by Shyam's screen — which is the
only reason they are a changelog paragraph instead of an incident.

- **A monitor took down the thing it monitors.** `run_checks` ran on the
  sweeper's OWN session and committed there. One UNIQUE violation inside
  a watcher rolled back the sweep's transaction, and every stage behind
  it — management journal, candle prune, event recorder, market brief —
  died with `PendingRollbackError`. The watchers now get their own
  session and cannot reach the sweep's, and `run_checks` swallows even a
  failure of its own commit.
- **The violation itself:** the session is `autoflush=False`, so a second
  incident opened in the SAME pass could not see the first and was handed
  the same `INC-nnnn`. `_next_public_id` now flushes, and reads the
  highest id that EXISTS rather than `COUNT + 1` — a count is not a
  sequence the moment anything is deleted.
- **NEVER_POSTED reported as a 20,000-day silence.** A spread-only bias
  row would have opened a "brain silent on SILVER" incident for a symbol
  the brain never started pushing — sending the bot side hunting for a
  regression that never existed. Never-posted symbols are now named as
  their own fact, on every verdict the check returns.

### PLAT-MIRROR-1 — CLOSED

The brain's mirror now forwards `pine_ver` / `payload_schema` /
`fired_at` / `session` / `tf` / `score`, so the platform half ships:
`normalize_tf()` folds Pine's raw minute strings onto canonical names
(`15`→`15m`, `60`→`1h`, `240`→`4h`, `1440`→`1d`) on both signal and
decision ingest, and `parse_event_ts` accepts epoch **milliseconds**
(anything over 1e12 is divided) alongside seconds and ISO strings.
`Signal.fired_at` stores when Pine FIRED, next to `created_at` (when we
saw it) — two clocks, never one. The sensor banner (v4.91) can now
split v18.12 from v18.13 on its own.

### ⚠️ MIGRATION REQUIRED (Postgres) — run before the app starts

`create_all` makes the two NEW tables (`incidents`,
`engineering_checks`) but never alters an existing one. The three new
columns must be added by hand:

```sql
ALTER TABLE signals    ADD COLUMN IF NOT EXISTS fired_at        TIMESTAMPTZ;
ALTER TABLE vps_status ADD COLUMN IF NOT EXISTS git_commit      VARCHAR(64)  DEFAULT '';
ALTER TABLE vps_status ADD COLUMN IF NOT EXISTS service_version VARCHAR(32)  DEFAULT '';
ALTER TABLE vps_status ADD COLUMN IF NOT EXISTS pnl_pct_today   DOUBLE PRECISION;
```

**Run it BEFORE the new code starts, not after.** An earlier draft of
this note said a missing column "does not blank a page — it prints the
fault inside the plan panel". That is true only of `/brain-view`, whose
FAULT-not-raise wrapper catches it. Everywhere else it is a site
outage: SQLAlchemy selects every mapped column, so once the code knows
about `signals.fired_at`, ANY query touching Signal or VPSStatus raises
`UndefinedColumn` until the column exists — the desk, the dashboard and
the heartbeat endpoint all 500 together, which reads as a blank screen.
Code deployed ahead of this migration is DOWN, not degraded.

Every new column is NULL/'' by default: no existing row changes
meaning, and no reader treats an empty `fired_at` as a fresh one.

618 tests.


## 4.99 — the bot session's audit, worst first (5 of 7 platform items)

Each one verified in code before it was touched.

- **#1 One malformed item 500'd the whole bias batch and stalled the
  feed.** `float(confidence)` was unguarded inside the loop (the
  neighbouring `trend_strength` was guarded — the asymmetry was the
  tell). One typo in one symbol lost EVERY symbol in that push, with
  nothing committed. Bad items are now refused BY NAME in the reply
  (`{"refused": [{"symbol": …, "why": "bad confidence 'high'"}]}`),
  non-dict items included, and the good ones store.
- **#2 FRESHNESS LAW VIOLATION — reproduced live.** A spread-only post
  for a NEW symbol ran `str(item.get("trend", bias.trend))` on an
  unflushed row, storing the literal string **"None"** as trend — which
  every zone reader treats as not-bullish and renders **SELL ZONE /
  BEAR TREND**, on a FRESH clock, for 24h. A post that carries no bias
  states no direction: the row is created `neutral`, its bias clock
  starts at `NEVER_POSTED` so every gate reads INVALID, and the spread
  (which has its own timestamp) still stores. Unknown trend words are
  refused rather than written.
- **#3 Every reporter heartbeat wiped trade→signal attribution.**
  `trade.signal_id = sig.id if sig else None` — and the heartbeat rarely
  carries a signal_id, so each beat cleared the join that the funnel,
  the rejected-vs-traded comparison and the runner replay all read.
  Attribution is now SET, never CLEARED: a heartbeat that does not
  mention a signal is silent about attribution, not a denial of it.
- **#5 Open redirect on login** — `next` went straight from the query
  string into the post-auth redirect, so a crafted link could bounce a
  freshly authenticated user off-site with the session established.
  Only same-site absolute paths survive (`//evil.com`, `https://…` and
  backslash tricks all fall back).
- **#6 Unauthenticated /metrics** served user, account and ticket counts
  to anyone. A scraper now presents `BB_METRICS_TOKEN` (Bearer or
  `?token=`); with no token configured it is admin-session-only in
  production, and dev is untouched so nothing local breaks.

**Still open, and why (not deferred silently):**
- **#4 pine_ver/tf/fired_at stripped by the brain's mirror** — a PAIRED
  fix by their own note: the bot side forwards the fields, the platform
  normalizes. Building the platform half against a payload that does
  not yet carry them would be writing to a contract nobody signed; it
  goes in the moment their side forwards. Recorded as PLAT-MIRROR-1.
- **#7 Model Lab holdout re-arms on every retrain** — a direct QUANT LAB
  LAW breach ("spent exactly once per experiment and never re-armed")
  and the most delicate item here, since the fix decides what counts as
  a NEW experiment. Next release, alone, with its own tests. Recorded
  as PLAT-HOLDOUT-1.

**The two decisions are Shyam's and stay his** — no risk number was
invented here (Iron Rule 3). See the reply for both.

601 tests.

## 4.98 — the broker's vocabulary, and a guard that ate its own brief

Two fixes off the live GOLD Trade Desk read — one relayed, one found in
the paste.

- **BOT-BRIDGE-1 CLOSED, correctly.** The bot session measured it: the
  bridge serves **USTEC**; "US100" is a DISPLAY name and 400s forever.
  Their instruction — resolve the alias caller-side, as the brain does —
  is now `bridge.BROKER_TICKER`, applied on the OUTBOUND request ONLY.
  The platform keeps US100 as its canonical name in storage, on every
  page and in every statistic; a broker's vocabulary translates at the
  wire and never leaks into the evidence. (Their other closure noted:
  US100's silence was the Pine death alone — one bug, still one bug.)
- **The Brief's fact-checker was rejecting the narrative for naming the
  10-year yield.** The page said: *"AI narrative unavailable (REJECTED)
  … rejected for using numbers not in the facts: 10."* That 10 came out
  of **US10Y**. The pattern pulled digits out of identifiers — US10Y,
  EMA200, TP1, 15m, 4h — so any narrative mentioning the 10-year was
  thrown away and the brief silently fell back to the template. Digits
  glued to letters are identifiers, not claims; the guard now ignores
  them and still rejects a bare invented price (asserted both ways).
  A guard that fires on an instrument's NAME protects nothing and costs
  the page its voice.

Everything else on the desk verified correct, including two that read
oddly and are honest: the ⚡ Scalp lane showing HH/HL while /chart's
15m reads UNKNOWN (different disclosed lookbacks — ~3h vs 40 bars), and
the scorecard showing the SAME level triggered above AND below (price
crossed it twice in the week; both legs are graded, neither is hidden).

596 tests.

## 4.97 — three phrasings that disagreed with themselves (live GOLD read)

Shyam's London-session GOLD page. The trading logic read correctly
throughout — bias BEARISH so the BUY card names the CONFLICT and the
SELL card passes that check; both wait on structure; GOLD's cell is
NEGATIVE (−0.062R, n=133) exactly as the constitution's "GOLD is the
weakest asset" says. Three WORDINGS, though, each disagreeing with
another part of the same page:

- **"15m structure UNKNOWN — mixed builds nothing."** UNKNOWN is not
  MIXED. One means nothing could be measured (too few confirmed swing
  points); the other means it WAS measured and came out mixed. The
  requirement now says which: *"UNKNOWN — not enough confirmed swing
  points to measure yet (this is NOT 'mixed': nothing was measured)"*
  vs *"MEASURED and MIXED"*. Same law as the bias: UNKNOWN ≠ a state.
- **The ⏭ what-can-happen-next block vanished at exactly the wrong
  moment** — the pre-NY WAIT state, when the user is watching the clock
  for the open. WAIT now answers it, from the still-FORMING range:
  "IF 13:00 UTC arrives → the pre-NY range freezes (forming now around
  4440–4460) and the state becomes WATCH", plus the inside/outside
  branches. The provisional edges are measured from stored closed bars,
  never invented.
- **"plan UNKNOWN" beside "EXPIRED PLAN — this signal is 156h old."**
  One page, two words for one fact — and UNKNOWN claimed ignorance the
  page did not have. It now reads **"plan NONE CURRENT · last EXPIRED
  156h ago"**, so the strip and the levels panel say the same thing.

Relay to the bot box (unchanged from the standing list): **US10Y bias
is stale 2.9 days** — the cross-asset card honestly runs on DXY alone
and says so ("1 input UNKNOWN — verdict from the 1 fresh one"), but the
macro feed going quiet is the same coverage gap as BOT-BIAS-1.

593 tests.

## 4.96 — the open-position page answers both questions (pre-open, final)

Shyam's second pre-open read of the live BTC page. His ask ("sell
active … this card not shown — before it was show") is BY DESIGN half
right: with a position open the entry question closes on both urgent
cards (v4.77 law), but a FRESH approved brain plan on that side is
still a fact — and the page was making the reader find it in the
levels panel. Plus his paste exposed one real contradiction lower down.

- **POSITION OPEN cards carry the brain's fresh plan as CONTEXT.** When
  an approved/pending signal on that side is inside the 12h lifecycle,
  the card adds one labelled line: "🧠 the brain holds an APPROVED SELL
  plan (SC-SELL-…, 5h ago) — drawn on the chart; with a position open
  it is context, not an entry." For a BUY position, a fresh SELL plan
  is exit-side information — said as exactly that, never as an entry.
- **The market map stops answering two questions on one line.** The
  live page showed "trade decision: TRAIL_STRUCTURE · ⏳ waiting on:
  DATA FRESH" — a MANAGEMENT action beside an ENTRY blocker. With a
  position open the why-not-now now goes quiet and the decision block
  says: "position open — the entry question is closed; the checklist
  below is context for the NEXT entry."
- **DATA FRESH names its real cause.** The page said "stale data builds
  nothing" while every feed read LIVE — the failing input was reference
  DRIFT (bot.blocked) wearing staleness's words. The requirement now
  says "reference drift — the desk reference moved since the plan"
  when that is the truth.

Also verified correct on the same paste, no change: the runner journal
showing REVERSAL → WEAKENING → CONTINUING across the night is the
classifier being deliberately memoryless — it said EXIT_RUNNER at the
reversal bar (journaled, suggestion only), nobody exited, structure
resumed, and it honestly re-classified rather than sulking. The
journal, not the card, is the record of what it said and when.

591 tests.

## 4.95 — the runner card's first live render, corrected (pre-open check)

Shyam ran the final pre-open read on /chart (BTC, weekend session) and
the page mostly proved itself: the WEEKEND clock held FX/metals CLOSED
while BTC ran LIVE; the urgent cards correctly closed the entry
question over an open position; the runner card lit for the FIRST time
on a real trade (TP1 ✓, ≥2R ✓ — best 26.9R on the 5-day BTC BUY),
CONTINUING with the 6-bar trail at 77976.6 and the shadow action
journaling MOVE SL 72380.2 → 77976.6, never-widen intact.

One self-contradiction, caught exactly the way this system is meant to
be read: **BROKER STOP said "NONE ON BROKER" while the shadow line two
rows below printed the real old_sl 72380.2** — one card, two opposite
claims. Cause: the card read `position.sl`, a key the management
envelope never carried, so it would have denied EVERY broker stop
forever. The broker stop's lawful home is `invalidation.hard`
(V7_FACT); the card now reads it, the DIFFERENCE line renders with it,
and the regression test asserts a real stop can never again print as
NONE while the shadow action names it.

Everything else on the paste verified correct, including the one that
LOOKS wrong but is not: the levels panel shows the brain's 07:00 SELL
plan while the position is a 5-day-old BUY — two different sources
(the brain's latest plan vs the broker's open position), each labelled
with its own provenance, exactly as designed.

589 tests.

## 4.94 — the screen that contradicted itself (two v4.93 bugs)

Shyam's live /admin/email showed a FILLED key box beside "⚠️ no key
stored yet", pressed Send test, and got NOT SENT. Both halves were my
bugs, and the second is the worse kind — a page making two opposite
claims at once, with no way to tell which was true:

- **The key was never stored.** The field was `type=password`, so the
  browser autofilled it with dots; the form posted an EMPTY key while
  the screen looked full. It is now `type=text` with autofill/manager
  hints off (a secret pasted once is better seen than guessed — it is
  still never rendered BACK), the stored state prints a **non-secret
  fingerprint** ("🔐 key stored, ending …abcd") so a real key is
  provable, and saving a provider with no key anywhere now REFUSES
  loudly instead of saving a config that silently drops mail.
- **`_mail_health()` was blind to the DB config** — it read only .env,
  so the 📪 banner and the resend message would have cried wolf forever
  even after the form was used correctly. Both now read the same source
  the mailer does, and both point at Admin → 📧 Email delivery instead
  of at a .env line that no longer needs editing.
- **Save now verifies the key with Brevo on the spot** (`GET /v3/account`)
  and reports "key VERIFIED (account)" or Brevo's own rejection text. A
  key that only proves itself at the next user signup is a key that
  fails in front of a user.

589 tests.

## 4.93 — email settings move into the admin panel (out of the terminal)

The v4.92 fix left the CURE in the terminal: edit .env, type a secret at
a shell prompt, restart. That first attempt ended with a live Brevo API
key pasted into a chat window — the exact outcome Iron Rule 4 exists to
prevent, and a workflow's fault before it is anyone's.

- **/admin/email** — provider, From address, key, SMTP fields, in a form.
  The key goes into a password field, is stored **encrypted** via the
  existing `encrypt_secret` (Iron Rule 4), and is **never rendered
  back**. Saving with the key field BLANK keeps the stored one — a form
  that always renders blank must never wipe a working secret.
- **Send test** button: a saved setting is not a delivered mail, so the
  page proves it — SENT (check inbox and spam) or NOT SENT with the log
  line named. Both outcomes audited.
- `mailer.send_email()` reads the DB config FIRST, .env second — boxes
  already configured by env keep working unchanged, and no redeploy is
  needed to change providers ever again.
- The page carries the three-click Brevo recipe including the step
  everyone skips (verify the sender — the #1 cause of silent failure)
  and the rule that a key seen in any chat, screenshot or ticket is
  burned and must be regenerated.

587 tests.

## 4.92 — the verification code that went nowhere (the BEMgers case)

A real signup (b.e.m.beats@gmail.com) sat "active unverified" for days:
the box has NO email provider configured, and in production
`send_email()` DROPS the mail with only a log line while the signup
page says "code sent". Health endpoints lie; so did the signup flow.
Three links in the chain, each now guarded:

- **`issue_otp()` returns delivery truth.** The send result was being
  discarded — the caller could not know the code went nowhere.
- **Two admin remedies on the user page** (both audited): *Re-send
  verification code*, whose result message says honestly whether the
  mail LEFT THE BOX ("EMAIL NOT DELIVERED — no mail provider is
  configured…") — and *Mark email verified (manual)*, the honest
  fallback that unblocks a real user today.
- **The drop is loud now**: in production with no provider, /admin/users
  and every user detail page carry the 📪 banner naming the exact .env
  fix. A dropped mail was invisible everywhere; now it is written where
  the admin already looks.

Config fix (the real cure, Shyam's hands): the mailer already supports
Brevo (free ~300 mails/day, HTTP API — no SMTP port issues on a VPS).
Create a key at brevo.com → SMTP & API → API keys, then add to
/srv/brotherbot/.env: BB_EMAIL_PROVIDER=brevo and BB_BREVO_API_KEY=…
and BB_EMAIL_FROM="Brother Bot <verified-sender@yourdomain>", restart
app. Until then, Mark email verified unblocks BEMgers immediately.

585 tests.

## 4.91 — correction: the key is `pine_ver`, and it always was

The Pine session corrected v4.90 and was right. My claim "the payload
carries no version stamp" came from a CASE-SENSITIVE grep for
`pineVer`/`PINE_VER`/`script_version` that missed the lowercase
`pine_ver` shipping in every payload since v18.8. v4.90 then read
`pine_v`/`pine_version` — neither of which exists — so the /desk banner
would have labelled EVERY signal UNSTAMPED forever: a wrong answer
wearing the costume of a clean one.

- `sensor_versions()` now keys on **`pine_ver`** (the real key, read
  first), with the non-existent aliases kept only as read-fallbacks and
  never asked for. Their refusal to add a second version key is right
  and is recorded: two version keys would one day disagree.
- **Only pre-v18.8 rows are UNSTAMPED** — not "everything before today".
- **A CLOCK NEEDS TWO WITNESSES, applied to a field name.** New test
  reads the key name out of the indicator SOURCE and asserts the read
  model uses it, so a rename or a mistyped key fails loudly instead of
  the page quietly showing UNSTAMPED. A field name asserted from memory
  is exactly the single-witness mistake the constitution already bans
  for timestamps.
- No platform work is owed for v18.13 otherwise: `structure` is
  appended to the payload and the mirror stores unknown keys verbatim
  (Iron Rule 2), so it arrives with no change here. `pine_ver` moving
  to "18.13" will simply raise the MIXED SENSOR banner with both
  versions and their date ranges — which is the boundary doing its job.

PINE-CALC-1 in OPEN_ITEMS updated: the ask is closed (no new key
needed); what remains is the ceremony and the SILVER/US100 watch.

582 tests.

## 4.90 — the sensor version boundary (before Pine's calculation changes)

Shyam: "Pine show calculation error so do you want something new or
modification because i am going to update pine calculation."

Answer, in the constitution's own terms: **no new Pine features** — Pine
is the frozen sensor and intelligence belongs in the watching layer. But
a CALCULATION change is not a feature, it is a **population boundary**:
every statistic pooled across that moment compares two different
instruments ("a sensor that keeps changing measures nothing"). That is
survivable only if the boundary is VISIBLE — and today it is not, because
the alert payload carries no version stamp (verified: no `pine_v` key
anywhere in the 2,300-line indicator).

- **ONE append-only ask to Pine**, free while the file is already open:
  add `"pine_v":"18.13"` to each alert payload. APPEND-ONLY by the
  letter — a new key, nothing renamed, nothing removed — and the ingest
  already passes unknown keys through verbatim (asserted by a new test).
- **`sensor_versions()` + the /desk banner.** Mirrored signals grouped
  by their payload's `pine_v` with n and first/last seen. More than one
  group renders **⚠️ MIXED SENSOR POPULATION** with the warning that
  pooled statistics across the boundary compare two instruments.
  Pre-change rows read **UNSTAMPED** and are NEVER back-filled — a
  signal that did not say which calculation produced it cannot be told
  later.

This is the cheapest possible insurance: one string in Pine buys the
evidence layer the ability to say "these 400 signals are the old
calculation, these 60 are the new one" instead of silently averaging
them — which is exactly the trap that made the >3 ATR verdict flip
sign back in v4.69.

581 tests.

## 4.89 — runner evidence collection + the visible rail (freeze honoured)

The bot session accepted v4.88 as the SHADOW BASELINE and froze runner
logic: "do not add more runner logic just for the sake of adding
features. Next phase = EVIDENCE COLLECTION." Honoured — nothing in this
release changes a single management rule. Two builds, both ordered:

- **🏃 Runner replay on /v7 (`runner-replay-v1`, COUNTERFACTUAL).** For
  every eligible closed real position (entry+SL+TP1, TP1 traded, ≥2R
  seen), the closed bars replay through the SAME classifier the live
  shadow uses, one bar at a time, no future information: the ten
  ordered facts per trade (TP1 time, post-TP1 MFE/MAE, state durations,
  reversal occurrence, trail candidates, hypothetical exit, runner R,
  fixed-TP R) and the ordered report (additional R captured, R given
  back, winners protected/killed, avg/median/max extension, drawdown
  after TP1, profit left on table). The verdict line REFUSES the word
  "better": under n=20 it says CANNOT SEPARATE; above it, numbers only —
  "'better' is the ceremony's word, not this table's."
- **🏃 RUNNER live card on /chart.** When a real position enters the
  TREND family: 🔵 RUNNER ACTIVE / 🟡 RUNNER PROTECT / 🔴 RUNNER EXIT,
  with TP1 ✓ · ≥2R ✓, the trend state, the action, the fixed why — and
  the CRITICAL rail exactly as ordered: **BROKER STOP** and **SHADOW
  CANDIDATE** as separate labelled numbers with their DIFFERENCE and
  "🟡 PROTECTION COULD TIGHTEN", stamped SUGGESTION ONLY — the shadow
  candidate can never be mistaken for the real stop.
- The FINAL GATE recorded in OPEN_ITEMS: no broker-side stop movement
  until replay comparison complete + management evidence sufficient +
  no-widen invariant proven + state-machine invariant proven + real
  shadow sample collected + explicit human approval. Until then:
  SHADOW ONLY.

The entry-brain + news-brain chain (NEWS → REGIME → SCENARIO →
CONFIRMATION → ENTRY → MANAGEMENT → EXIT) is the agreed architecture to
freeze toward — and most of its links already exist on this platform
(playbook, market map, urgent cards, runner). What remains is wiring
their sequence into one front-end state machine; that build waits, by
the same discipline, for the current rules to finish collecting.

579 tests.

## 4.88 — the five runner situations, walked bar by bar

Shyam ordered five specific situations tested. All five now walk as
deterministic bar-by-bar scenarios (`tests/test_runner_scenarios.py`),
each step seeing only the bars closed by its own clock:

1. **Huge event trend** — TREND_CONTINUING at every step, and the trail
   candidate only ever ratchets in the trade's favour (asserted
   monotone; a SELL trail never widens back up).
2. **Trend → 3-bar stall → resume** — the stall registers as
   TREND_WEAKENING with the tight 3-bar trail, the resume re-earns
   TREND_CONTINUING, and at no point does the pause read as a reversal:
   PROTECT_TIGHT protected without choking the winner (the tight trail
   sits above the pause; the resume runs away from it).
3. **TP1 → ≥2R → immediate reversal** — the decisive bar CLOSING beyond
   the prior 6-bar structure flips to TREND_REVERSAL, and through the
   full envelope the action is EXIT_RUNNER with "invalidated" in the
   why.
4. **Whipsaw around structure** — wicks poking at the broken swing
   never trigger anything (closes decide); one CONTINUING→WEAKENING
   hand-off is a measured fact, and once WEAKENING begins it HOLDS
   through the whipsaw — no A→B→A churn.
5. **Normal non-event trend** — identical behaviour with an empty
   calendar, plus a source-level assertion: the classifier's inputs are
   bars and position facts only; "news" and events appear nowhere in
   it, so news presence can never change management behaviour.

Honest note: the first drafts of scenarios 2–4 FAILED — my pause bars
secretly printed new lows, my reversal spike did not clear the prior
swing, and step 11 legitimately reads CONTINUING before a stall can
register. The fixtures were wrong, not the machine — which is exactly
what walking the arithmetic is for.

577 tests.

## 4.87 — the runner is classified, never parked (management addition)

Shyam's addition, taken verbatim as the contract: TREND MOVE must NOT
mean "hold indefinitely", and DISTANCE ALONE IS NEVER AN EXIT SIGNAL.

- **The runner state machine.** A PROVEN runner (TP1 traded + ≥2R seen)
  is no longer parked at the static TP1 state; every closed 15m bar
  reclassifies it:
  - 🟢 **TREND_CONTINUING** → action TRAIL_STRUCTURE — *"Structure
    remains intact; runner protected behind structure."* Fresh
    favorable extremes, 6-bar trail rides as the shadow candidate.
  - 🟡 **TREND_WEAKENING** → PROTECT_TIGHT — *"Momentum/structure
    weakening; protection tightened."* No new favorable extreme in the
    last 3 closed bars; the shadow candidate switches to the tighter
    3-bar trail.
  - 🔴 **TREND_REVERSAL** → EXIT_RUNNER — *"Continuation invalidated;
    runner exit condition confirmed."* The newest CLOSED bar closed
    beyond the prior 6-bar structure against the trade.
  - Extreme extension WITHOUT reversal: by contract, nothing keys on
    distance — the CONTINUING card says so out loud.
- **Every transition journals** through the existing emit() pipeline
  with WHAT (state/action) / WHY (fixed explanation + the bar and level
  that decided) / RULE / OLD STATE / NEW STATE / TIME — the
  changed-record already carries all six.
- **Vocabulary stays law:** TRAIL_STRUCTURE, PROTECT_TIGHT, EXIT_RUNNER
  joined MGMT_ACTIONS and the three states joined POSITION_STATES —
  the envelope guard caught the first draft's improvised strings and
  refused to build them, which is that guard doing its job.
- Iron rails restated because the contract restates them: closed bars
  only, SL never widens, no future information, SHADOW first, no broker
  action ever from this desk.

On the BTC prophecy ("83K → 72K → 64K → 54K"): the honest HALF of that
post is already this system's language — a conditional (IF the monthly
close is below 83K THEN bearish structure holds) plus a level ladder.
The dishonest half is the confident four-step path with no n, no
invalidation, and no cost for being wrong. Our version of the same view
is the SELL scenario card: condition, levels, invalidation, and WAIT
until confirmed — the bot "understands" it exactly to the extent it can
be stated as falsifiable conditions, and no further, on purpose.

572 tests.

## 4.86 — the trend day gets a name, and the runner gets a rule

Shyam's PCE lesson, verbatim: "sell start 5618 then tell first tp 5550
then last show tp 4445 and it was real" — an event trend day breaks the
normal TP ladder, and he could not tell when to exit (the runner
question) or when to enter (the retest that never came). Two answers,
both deterministic:

- **Event move magnitude on the market map.** During an event regime
  the move beyond the reference range is measured in ATR and tiered
  with a FIXED vocabulary: CONTAINED (<2 ATR — the break→retest→go
  ladder applies), EXPANSION (2–4 — retests may be shallow or late;
  chasing mid-run is the documented loss driver), TREND MOVE (≥4 —
  "this size of move breaks the normal TP ladder: first-level targets
  are far behind price and retests may never come; entries only exist
  at structure price RETURNS to"). A teach-line states the mechanic,
  never a probability. Rendered in the event column with the tier
  coloured by size.
- **TRAIL_STRUCTURE_AFTER_TP1 — the runner's shadow rule.** Once TP1
  HAS TRADED and the position has seen ≥2R, the candidate stop is the
  opposite extreme of the last 6 closed 15m bars — a structural trail,
  recomputed from closed bars. Same iron rails as BREAKEVEN_AFTER_1R:
  SHADOW ONLY, journaled, never sent to a broker, and a candidate that
  would widen risk is refused before it is printed. Staged with the
  breakeven rule (trail wins once the runner is proven). Whether
  trailing beats exiting at the first level is exactly what the journal
  now accumulates evidence to decide — the rule proposes, evidence
  decides, per the management ceremony.

His ask "bot understand keyword also with news" is the bot side's
news_semantic.py (already fetched in his paste) feeding their scenario
engine; the platform's event playbook is already keyword-routed
(PLAYBOOKS match tables) and displays whatever they post.

571 tests.

## 4.85 — the scenario card learns the bot's full vocabulary

The bot session's scenario poster went live and their first dry-run
records showed a richer record than state+detail: current_state, bias,
freshness, pine_dependency, event_phase, macro_context, invalidation,
next_thing_to_watch, missing_confirmation. The 🎬 card now renders
every known field VERBATIM with its label — and a field the bot did not
send simply does not render (never manufactured; their own "UNKNOWN
(never manufactured)" strings display as sent, which is the point).

Path confirmed to the bot session: `/webhooks/brain/scenario` exactly
as they defaulted — no env change needed. Contract reminders that
matter: X-Brain-Secret header required; `as_of` = last closed bar's
close in ISO UTC (their choice, and the right one — the state's clock
is the bar that produced it); POST on state change only.

569 tests.

## 4.84 — Week-2 collection lands (scorecard + live scenario)

The bot session ships Week-2 autonomy collection; the platform's half:

- **📋 Daily scorecard on /readiness.** AUTONOMY_SCORECARD_<date>.md doc
  artifacts render VERBATIM below the weekly report — by their explicit
  instruction the platform colours nothing and counts nothing (the
  report flags its own PINE-DEPENDENT line). Only feed freshness is
  added: daily + one grace day, then ⛔ OVERDUE loudly.
- **🎬 Live scenario ingest + card.** The endpoint they asked for:
  `POST /webhooks/brain/scenario` (X-Brain-Secret, one item or a list):
  `{"symbol", "state" (their words/emoji verbatim), "as_of" (UTC ISO of
  the STATE CHANGE — required; a state without its own clock cannot
  pass the Freshness Law), "detail"?, "scenario_id"?}` — stored
  append-only (kind:"scenario"), symbol canonicalized, unknown keys
  pass through. The /chart card renders the state's OWN words, ages it
  on the MARKET clock (a weekend does not age a state — nothing can
  change), and past 45 market-minutes shows it as "the LAST known
  state, not the current one". The box is never scraped.
- **§9/§10 accepted as PLAT-CF-1** (recorded in OPEN_ITEMS): the
  missed-opportunity + gate-counterfactual classifier over WAIT lane
  records (each carries level, distance, bar_ts for replay) is the
  truth layer's next build — the same fixed resolve rules the filled
  population uses, applied to the refused population, so "how many
  blocked setups would have worked" becomes a table, not a feeling.

568 tests.

## 4.83 — 🛫 the Readiness page (the weekly report gets a home)

Shyam, on the bot session's AUTONOMY_READINESS verdict (🟡 SHADOW ONLY,
shadow already hunting SILVER/GBPUSD/US30 in dry-run): "can i have one
new page with this report weekly."

- **/readiness**, in the nav beside Brain Docs. Renders the newest
  pushed report VERBATIM (plain text, no markup interpretation), with:
  the VERDICT line lifted and coloured by the report's OWN emoji
  (🟢/🟡/🔴 — never re-judged); a chip strip counting the report's own
  words (PASS × 2 · DEVELOPING × 1 · NOT RUN × 1 — counts, never a
  re-grade); every previous week kept below, append-only, each with its
  own verdict tone.
- **A missed week is loud.** Weekly cadence + one grace day: a report
  older than 8 days renders ⛔ OVERDUE with its age — an absent report
  is a fact, not a blank. No report at all renders the instruction for
  filling it, never an invented one.
- **The platform authors nothing and arms nothing.** The page states
  it: the path to 🟢 belongs to the report; AUTO_LIVE_ARM stays a human
  hand's decision.
- Transport is the EXISTING doc-artifact push (`/webhooks/brain/
  artifact`, kind:"doc") — the bot box's weekly cron adds one POST of
  `docs/AUTONOMY_READINESS_<date>.md` (path containing
  AUTONOMY_READINESS is the match key). One line for their Sunday cron;
  recorded in OPEN_ITEMS.

565 tests.

## 4.82 — the weekend perf order, and the chart stops wishing

The bot session's measured diagnosis: timeouts at 0.35% CPU with 271GB
DB NET OUT = **request queuing, not computation**. Their six items, in
their order, plus Shyam's chart-honesty complaint:

1. **Read models cached 60s.** All EIGHT /desk evidence read models
   (funnel, contamination, consistency — the ordered three — plus
   far-bucket arithmetic/cuts, news cut, MFE/MAE, birth provenance)
   full-scanned lane_observations on every page view. `read_cache.
   ttl_cache(60)`: per-process, keyed by args-after-db, bypassed under
   pytest. The data they read changes at most once per sweep, so a 60s
   cache shows nothing older than one sweep cycle.
2. **uvicorn --workers 4** (DEPLOYMENT.md's own scaling note) — one
   slow request stops blocking the site.
3. **The sweeper can no longer block anything.** It was SYNCHRONOUS on
   the asyncio event loop: while it swept, every request queued — the
   whole measured symptom. Now `asyncio.to_thread`, and a non-blocking
   flock elects exactly ONE sweeping worker across the 4 (the rest
   serve requests only; a dead winner's lock dies with it).
4. **Candle pulls audited: already bounded** (chart n≤MAX_N, snapshots
   limit 121, mgmt scans are SQL aggregates since v4.76). No change.
5. **No candles index added** — uq_candle(symbol,tf,ts) already is one,
   as their order said.
6. **The market clock froze on the wrong edges.** `market_reference_
   time` tested weekday≥5: Friday 22:00–24:00 aged every non-crypto
   symbol against a running wall clock while no bar could arrive (the
   site began reading falsely stale two hours BEFORE Saturday — the
   exact symptom reported), and Sunday after the 22:00 reopen stayed
   frozen at Friday. It now uses market_status's own closed predicate:
   frozen exactly while closed, running exactly while open.

**"Your chart is big liar" — fixed.** A SELL candidate with entry 3 ATR
above price drew SOLID BRIGHT lines that read as a live plan; the lane
itself had already judged it unreachable ("PASSED — a limit that never
fills is not a trade") but the paint ignored the verdict. Far
candidates now draw DASHED with the distance in the label ("B·Entry
4639.33 FAR 2.84 ATR — may never fill"). The eye reads paint before
text; the paint now tells the truth.

Deploy note: the Dockerfile CMD changed (workers) — this deploy needs
`docker compose up -d --build app`, not a plain restart. Per-worker
rate limiting is now 4× looser per process (interface isolated in
ratelimit.py; Redis when it matters, per DEPLOYMENT.md).

563 tests.

## 4.81 — the state teaches itself, and the page keeps bar time

Two asks off Shyam's live US100/GOLD read of v4.80:

- **"RETEST … can tell some more clear mean" — 💬 plain meaning under
  every NY state.** A state name is jargon until the sentence under it
  teaches the mechanic. Fixed text per state (`NY_MEANING`, one
  vocabulary, never improvised): RETEST now reads *"Price broke OUT of
  the range and is now coming BACK to touch the broken line. This touch
  is the exam: if the line rejects price, the break was honest and the
  move can continue. If price closes back through the line, the break
  was a trap."* Same treatment for WATCH ("the morning range is the
  battlefield"), FAILED_BREAKOUT ("whoever chased the poke is trapped"),
  REVERSAL, CONTINUATION, BREAKOUT_*, HIGH_NEWS_RISK, WAIT, NO_TRADE.
- **"Not refresh 15 min" — the reload now keeps bar time.** Both /chart
  and /desk already reloaded every 5 minutes while visible, but that
  clock was blind to bar closes: a freshly CLOSED 15m bar could sit
  unjudged on screen for up to 5 minutes. Both pages now ALSO reload
  ~60 seconds after each quarter-hour, so a new bar's judgement (NY
  state, ⏭ next branches, bot state, urgent cards) is on screen within
  a minute of the bar closing. Visibility- and typing-guarded like the
  existing reloads; nothing reloads mid-input or in a background tab.

559 tests.

## 4.80 — ⏭ what can happen next (the NY block earns its place)

Shyam, on the NY column: "this information really not help me… make new
block like every 15 min update what can do next step as like live."
Right complaint: the state machine named where you ARE and never where
each closed bar could take you.

- **⏭ WHAT CAN HAPPEN NEXT**, on the NY block on /chart and /desk: the
  state machine's OWN transition table said out loud. Every line is
  IF <closed 15m event at a measured level> → <the state the machine
  would enter>: WATCH names both edges and the range path;
  BREAKOUT_CONFIRMED names continuation, the 0.5-ATR retest decision
  point, and the reversal edge; RETEST names the completed sequence and
  the failure path; FAILED_BREAKOUT names the trap rotation;
  HIGH_NEWS_RISK names the event playbook chain. Recomputed with the
  state every closed 15m bar — "one sec can understand what will going
  to next". No probabilities and no forecast: every exit named, none
  predicted, because closed bars cannot honestly promise more.
- **Urgent cards: stale bias stopped being a blanket refusal.** The
  live US100 page showed DATA STALE while candles were LIVE — the
  7-day-silent bias tripped the check and the note named nothing. Now
  only stale CANDLES (or reference drift) refuse the whole card, the
  refusal names its feed, and a stale/missing bias renders as an unmet
  path condition in plain words: "no VALID bias: bias feed STALE, brain
  silent; a stale bias is INVALID, not neutral."
- **BOT-BRIDGE-1 recorded:** the bot box bridge returns 400 for
  US100 (`/candles?symbol=US100&…&live=1`) — the platform's fallback to
  stored closed candles worked as designed, but the live feed gap is
  theirs to fix (likely the bridge's symbol list or a broker alias like
  USTEC). SILVER/US100 bias 7d silent remains BOT-BIAS-1, on Shyam's
  own checklist as the TradingView alert-log check.

557 tests.

## 4.79 — the bot session's build queue, items 1–3

A coordinated work order from the bot session (their auto-weekly outlook
cron starts posting Sunday 21:30 UTC; the calendar already flows).

- **Queue 1 — OUTLOOK AUTHORSHIP IS LOUD.** Each outlook card now leads
  with a source badge: 🤖 AUTO (source contains "auto", e.g. "bot box
  auto-weekly-v1", sky) vs 👤 human (emerald) — a generated thesis can
  never read as Shyam's own view. When the newest post superseded an
  earlier author, that author stays visible: "supersedes shyam · 24 Aug
  14:02 UTC" (append-only — nothing edited, the newest wins the board).
- **Queue 2 — Adaptive card: the backoff LEVEL is always stated.** The
  card already carried the named condition, dropped dimensions and the
  SHADOW label (v4.65–v4.67); the gap was that "no dimensions dropped"
  rendered as silence. Now: "backoff level: exact cell — no dimensions
  dropped" vs "dropped news → dist to reach n≥20".
- **Queue 3 — ⚖️ GOLD rejected vs actually traded, on /v7** (DECISION
  LOG, V7_AUTONOMY_PLAN.md; specs read from the bot branch via
  `git show`, never a checkout). Collection window 24–29 Aug. Summary
  strip (candidates / rejected / traded / closed / WR / net account
  money) + four cuts (grade, session, entry-distance bucket, structure)
  with rejected and traded side by side per cell + v7's own rejection
  reasons ranked. Money is account money — R multiples live in v7's
  journal and the column SAYS so; MAE/MFE not mirrored → UNKNOWN.
  Evidence Law printed on the card: under n≥20 closed, "this comparison
  DECIDES NOTHING yet". Friday's RE-GATE / KEEP ENABLED reads from this
  table plus v7's own journal — two populations, never P/L feelings.
  Lives in its own module (`app/services/decision_log.py`), NOT in
  v7_view: that mirror is guard-tested against computing any statistic
  of its own, and the guard caught the first draft — the comparison
  computes only over the platform's own observed population, so it gets
  its own home rather than a loophole in the guard.
- Queue 4 noted in OPEN_ITEMS: verify the outlook scorecard's
  KNOWN/UNKNOWN legs when the first weekly envelopes lapse next week.
- Their .gitignore lesson checked against this repo: nothing
  code-adjacent is ignored here (uploads/ is data); lesson recorded.

555 tests.

## 4.78 — "it was not error free maybe" (he was right, twice)

Shyam read the three-lane page suspiciously and found what nobody else
had: SILVER and US30 both showing `LH/LL-SELL: n=14 · exp -1.00R` —
byte-identical stats on two different symbols. Both findings fixed:

- **The setup-class cell pools EVERY symbol and now says so.** The key
  is structure×direction with no symbol in it — a deliberate pool
  (samples are tiny), but rendered beside a specific symbol it read as
  that symbol's own history. The cell is now labelled **(ALL symbols
  pooled)** and carries **"this symbol alone: n=… · exp …R"** beside it
  — A SPLIT SAMPLE IS A SMALLER SAMPLE, said on the page; when the
  symbol's own cut is empty it says CANNOT SEPARATE, never a borrowed
  number.
- **A 17h-old AI round sat in "Live market opportunities" with bare
  levels.** The AI lane (3x-daily paper rounds) had no age gate.
  STALE SIGNAL ≠ current opportunity: a fresh AI row now shows its age;
  past the 12h signal lifecycle the row renders EXPIRED with "levels
  expired — a stale signal is not a current opportunity", and an
  expired AI call no longer holds an otherwise-quiet asset on the board
  at all (GOLD was on the board today only because of a 17h-old ASIA
  round). The AI session-call history block below is unchanged — that
  is where old rounds belong, with their outcomes PENDING.

Also answered, not a bug: "trade desk never print weekly forecast
except gold" — correct and by design. The platform NEVER invents an
outlook; exactly one was ever posted (GOLD, via the bot box's
post_outlook.py). The other symbols show ABSENT honestly until a thesis
is posted for them — one command per symbol on the bot box, thesis
text required.

552 tests.

## 4.77 — the URGENT VIEW (two cards, big font, always fresh)

Shyam, after reading Scenario A / Scenario B for the NY move: "when
have time then all study and when need urgent then i will see this 2
card but this 2 card always fresh so no make confuse." Not a stupid
ask — the missing piece of the 17-section order: the 5-second answer
ON TOP, the study below.

- **Two cards at the very top of /chart, one per side, big font.** They
  never disappear — they change STATE, fixed vocabulary:
  - **VALID NOW** — the engine's candidate for this side is confirmed
    at the zone: its ENTRY / SL / TP render large, with the life rule
    ("a 15m close beyond SL kills the setup").
  - **FORMING** — a candidate exists, price not at the zone: levels +
    the remaining conditions as a ⏳ checklist.
  - **BECOMES VALID IF** — no candidate: the measured path, each
    condition ✓/✗ from live facts (structure needed, bias conflict
    named in plain words, news window, the event playbook's condition
    for that side). **No levels on a path card** — entry/SL/TP appear
    only when the engine prints them, never invented.
  - **POSITION OPEN** — the entry question is closed on BOTH cards;
    management rules apply below.
  - **DATA STALE** — the card refuses rather than guesses (Freshness
    Law; an expired plan alone does NOT trip it, per v4.74).
- Every card carries its freshness stamp: "fresh at HH:MM:SS UTC ·
  closed bars only · recomputed every load — never a stored opinion."
- `side_cards()` in market_map.py — pure derivation from the SAME bot
  state + market map facts as the panels below, so the urgent view and
  the study view can never disagree.

550 tests.

## 4.76 — the latches move into SQL (slow-page pass two)

Shyam's second timing run confirmed pass one (adaptive symbol_card
SILVER 246→38ms) and exposed two things:

- **The mgmt panel was still the top cost on a symbol with an aging
  open position** (ETH 451ms). Root cause left after v4.75: for every
  open position, `position_events` and `_tp1_traded_at` still WALKED
  every closed bar since the open in Python — O(position age), every
  render. Every fact they derive is a monotone latch: a running extreme
  (max_r/min_r) or a first-bar-where timestamp (TP1_REACHED,
  BREAKEVEN_ELIGIBLE). Those are exactly SQL aggregates —
  `max(high)`, `min(low)`, `min(ts) where <level test>` under the SAME
  closed-bar predicate. One indexed aggregate row now replaces each
  walk. The derived-not-stored contract is intact: the database replays
  the same bars the loop did, and the entire latch test suite
  (77 tests) passes unchanged.
- **Single-shot timings on a shared VPS are noise.** SILVER's ladder
  read 97ms then 237ms across two runs with zero code change touching
  it. `page_timing` now runs every section 3×, reports the MIN (the
  honest cost) with the worst run beside it when the spread is large,
  subtracts the isolation call from the page estimate (the route
  computes desk_view once, inside the bot state), and prints each open
  position's age in bars so the mgmt line explains itself.

What remains after this pass, by the numbers: desk_view + bot state
(~130–280ms, the largest CONSTANT — does not grow with the tables) and
the level ladder. Both get their own measured pass only if a repeat-run
report still ranks them top.

545 tests.

## 4.75 — bounded by measurement (the slow-page fix)

Shyam ran `scripts.page_timing` on the box (896,009 candles, 25,092 lane
observations) and the evidence named the sections. Two of them scale
with tables that grow every day — which is exactly what "getting slow
everyday" feels like:

- **mgmt panel, 275ms on symbols with an open position** (vs 35ms
  without one). Cause: for every open position, TWO full ORM scans of
  every 15m candle since the position opened (`_tp1_traded_at` and
  `position_events`) — full Candle objects hydrated, twice per render,
  growing with position age. The rules read four columns (ts, high,
  low, close); the scans now select exactly those. Same rows, same
  arithmetic, a fraction of the hydration.
- **adaptive symbol_card, 110–246ms.** Cause: every non-WAIT lane
  observation for the symbol hydrated as a full ORM row — each carrying
  three JSON columns the cells never read. Cells key on seven scalar
  fields; the query now selects only those. The radar's bulk version of
  the same scan got the same trim, and the v7 mirror tally now fetches
  only id + raw_payload.

Deliberately NOT touched: `desk_view` (~140–180ms warm) is the largest
constant cost but does not grow with the tables — its first-run 288ms
in the measurement was cold imports. If the next timing run still shows
it on top, it gets its own measured pass; nothing here is optimized on
a guess.

No behaviour change anywhere: column rows carry the same values through
the same functions — the affected suites (adaptive card, mgmt panel,
freshness UI, market map) pass unchanged.

545 tests.

## 4.74 — the map corrected by its first live page

Shyam pasted GOLD on v4.73 within hours of the deploy, and the paste
caught three real contradictions in the new MARKET MAP — all fixed, all
regression-tested against his exact sequence:

- **A reclaim froze the machine.** The event walk stopped at the FIRST
  break: after price reclaimed the broken level, BREAK_INVALIDATED stood
  until the regime expired and a SECOND break could never be seen. The
  walk is now a real state machine — a reclaim drops back to watching
  the range and a later break re-enters WAIT_RETEST.
- **A cancelled scenario was still offered.** The phase said "the
  bearish scenario is cancelled" while the scenarios box still showed
  "SELL — IF retest of 4623.82 fails". A break scenario now renders only
  while the phase is actually WAIT_RETEST; BREAK_INVALIDATED shows the
  either-side range scenario instead.
- **A stale PLAN read as stale DATA.** "waiting on: DATA FRESH" while
  candles/bias/news all said LIVE — the 39h-old expired mirrored signal
  was tripping the gate. An expired plan is history (the levels panel
  already labels it so); the DATA FRESH requirement now reads the data
  feeds only.

And the complaint that deserves evidence, not a guess — "this web page
getting slow everyday": **`scripts/page_timing.py`** (read-only) times
every section the /chart route computes against the PRODUCTION data,
slowest first with its share, plus the row counts of the daily-growing
tables (lane_observations, desk_messages, signals, candles). If the top
section is stable across runs and grows with those counts, that is the
query to bound — nothing gets optimized blind. (Known candidate, to be
confirmed by measurement: the adaptive card loads every non-WAIT lane
observation for the symbol on each render.)

Also confirmed from the same paste, no platform work needed: the brain
has STARTED posting the calendar — Prelim GDP and Core PCE flowed
through the playbook and news regime live (BOT-NEWS-1 partially closed;
earnings posts still pending).

545 tests.

## 4.73 — the market speaks in conditionals (🧠 MARKET MAP)

Shyam's 17-section order, in one line: stop making the user combine the
boxes in his head, and stop being stupidly binary ("NEWS HIGH → BLOCK").
The platform had every fact; what it lacked was the synthesis layer and
the event playbook. Shipped, all deterministic:

- **`app/services/market_map.py` (market-map-v1).** The context
  synthesis: event phase machine, cross-asset pressure, market view,
  requirements checklist, scenarios, next-thing-to-watch — assembled
  into one card on /chart.
- **§2/§13 Event playbooks as DATA.** `PLAYBOOKS` defines MACRO_RELEASE
  (PCE/CPI/NFP/FOMC/…, 60m pre-window, 2-bar initial move, 6h regime)
  and MAJOR_EARNINGS (Nvidia/…, 240m pre-window — §9 "don't chase a
  pre-event breakout"). The state machine walks PRE_EVENT → EVENT →
  INITIAL_MOVE → WAIT_15M_STRUCTURE → WAIT_RETEST →
  NORMAL_EVALUATION from posted events + CLOSED 15m bars only, with
  BREAK_INVALIDATED when a closed candle reclaims the broken level
  ("the bearish scenario is cancelled" — §1 invalidation). The
  reference range is the last pre-event closed bars — engine-derived,
  never typed. **An event is a REGIME, not a permanent block.**
- **§4/§5 Cross-asset pressure.** A per-asset input table (GOLD ←
  DXY⁻/US10Y⁻, USDJPY ← DXY⁺/US10Y⁺, indices ← yields⁻, …) read
  through `bias_freshness`: each input shows its own state and effect
  (SUPPORTS/PRESSURES); a stale DXY is UNKNOWN with its age, never
  guessed, and the verdict says how many inputs it stands on.
- **§11 MARKET VIEW ≠ TRADE DECISION.** Two cards side by side. The
  view (BULLISH/CAUTIOUS BEARISH/MIXED/UNKNOWN) is derived from bias +
  structure + pressure with a fixed vocabulary and needs **two fresh
  witnesses minimum** — else UNKNOWN. The decision is single-sourced
  from the existing bot stage machine and is never recomputed here. The
  map can say "cautious bearish" while the decision says WAIT — that is
  the point.
- **§3/§14 WHY NOT NOW.** An ordered hard-requirement checklist (DATA
  FRESH → EVENT PHASE → STRUCTURE → SETUP → ENTRY CONDITION → ADAPTIVE
  CELL) rendered ✓/✗, never averaged into one score; the FIRST failing
  one is named as what the bot is waiting on.
- **§6/§7 Scenarios as conditionals.** The desk candidate renders as
  its IF/INVALIDATION scenario (levels from the engine); an event break
  renders as "retest of L fails → continuation / reclaim of L cancels".
  No scenario carries an invented TP: event scenarios name only the
  measured break level.
- **§12 NEXT THING TO WATCH** — from the phase machine's own next
  condition, else the candidate's entry, else the position's next
  level, else the honest "structure MIXED, no single level".
- **§10 answered with ZERO LLM.** The fact pack becomes language
  through fixed templates. Invention is not banned — it is impossible.
  The card says so. (This also keeps the constitution's "no LLM in the
  decision path, ever" intact.)
- **§16 hard safety.** The map is derived context: it gates nothing,
  sizes nothing, dispatches nothing, and every input passes the same
  freshness gates as everywhere else. The TRADE DECISION column is a
  read-through of the existing engine.

Deferred honestly (recorded in OPEN_ITEMS): the earnings/news events
themselves must be POSTED by the brain (`/webhooks/brain/news` is still
empty — the phase machine shows "no high-impact event in window" until
real events arrive), and any bot-box behaviour change (v7 acting on
event phases, size reduction on CAUTION) is bot-side work this platform
only mirrors.

543 tests.

## 4.72 — a big news day the platform couldn't see

Shyam pasted /macro at 13:05 UTC on a heavy news day: SILVER and US100 —
the same symbols the radar was showing as brain-silent for days —
rendered **NEUTRAL 41% / 42%** with no age on them, and the economic
calendar read "No events loaded" with **no risk banner anywhere**. Two
gaps, one law, both fixed:

- **/macro was the last page reading MarketBias RAW.** Every other
  consumer goes through `bias_freshness`; this one didn't, so a 4-day-old
  opinion rendered as a current one — the exact "16-day-old BULLISH 81 is
  not a buy zone" trap the gate exists for. Now every card and asset row
  carries the verdict: a stale row shows **STALE Nd · was BULLISH**
  (the brain's LAST opinion, labelled as such), never a bare
  current-looking badge. And the **Macro alignment number no longer lets
  stale rows vote** — fresh directional rows only, with an "N stale bias
  row(s) excluded" note when any were.
- **A dead calendar read LOW.** `news_risk` guarded the EMPTY table
  (UNKNOWN) but not a DEAD feed: a table with only old rows read LOW
  forever off its leftovers, and the dashboard strip claimed "No
  high-impact news scheduled" — a claim nobody could stand behind on a
  day like today. Now a calendar whose newest `event_time` is older than
  `NEWS_FEED_MAX_AGE_H` (72h) with nothing upcoming is UNKNOWN. The
  /macro page shows a visible UNKNOWN banner ("missing news ≠ low
  risk"), the dashboard strip says UNKNOWN instead of "nothing
  scheduled", and the radar badge stops painting UNKNOWN **green**.

The ask that remains is on the bot box and goes with BOT-BIAS-1: the
brain posts events to `/webhooks/brain/news`, and nothing has arrived —
on a real news day the honest platform can only say UNKNOWN louder.

538 tests.

## 4.71 — naming the silence

Shyam: *"till now market rader not update sir silver and usa100"* — sent
with a paste in which the v4.70 wording is visibly working (`brain silent
4d — candles unaffected` beside `LIVE HH/HL our candles`). So the display
question is closed and a different one is open: **the v18 bias push has
stopped covering SILVER (4d) and US100 (6d).** That is not repairable
here, and must not be repaired here — past `BIAS_MAX_AGE_H` the bias is
INVALID, and holding it STALE is the Freshness Law doing its job.

What ships is the ability to state it as evidence instead of a
screenshot:

- **`scripts/bias_coverage.py` (read-only).** One line per symbol with
  the two clocks side by side — bias age, council age, spread age
  (each keeps its own timestamp) and this platform's own candle age and
  structure. Then it names every symbol the brain has gone silent on
  with its market-clock age, and prints the relay paste for the brain
  session. It repairs nothing and refreshes nothing.
- The paste carries the refusal with the ask: **do not backfill an old
  opinion with a new timestamp.** A fresh clock on a 4-day-old view is
  the one lie the Freshness Law cannot catch, because it only measures
  the clock it is given. Post what the council holds now, or stay silent.
- **`BOT-BIAS-1` recorded in docs/OPEN_ITEMS.md**, both in WHO OWES WHAT
  and in full under Bot box — including the first thing to check on
  their side: since v4.55 a spread-only post refreshes the SPREAD clock
  and not the BIAS clock, so a symbol present in the spread sampler but
  absent from the bias push looks *exactly* like this.

No behaviour changed, no schema changed, nothing was gated or ungated.
536 tests.

*Postscript, and it is the reusable part:* the first version of the new
test deleted the GOLD and SILVER bias rows in its teardown and broke
`test_scanner::test_preset_and_observations`, which needs the rows its
neighbours create. It now borrows those rows and puts them back exactly
as it found them. A test that deletes what it did not create is a test
that breaks whichever suite runs after it.

## 4.70 — "if dead then how live candle work?"

Shyam read a radar row saying **bias STALE 4d** next to **LIVE HH/HL**
and asked the obvious question. Both were true — they are two
independent sources — but the row never said so: the explanation lived
in a column tooltip, and a reason nobody hovers is a reason nobody
reads.

- The radar and watchlist now carry the two-source explanation ON the
  page: BRAIN BIAS is the v18 council's pushed opinion (INVALID past 24
  market-clock hours, shown STALE with its age, Zone goes STALE with
  it); LIVE MARKET is structure this platform computes from its OWN
  stored closed candles. "The brain stopped speaking about that symbol,
  the market did not." Neither number is repaired to agree.
- Each cell also names its own source inline: *brain silent 4d —
  candles unaffected* / *our candles*.
- **The radar chip is now a CELL, not an entry verdict.** It was
  rendering ALLOW/BLOCK — but those answer "should I take THIS setup",
  and a radar row has no setup: SILVER showed a green ALLOW while
  already holding an open position, the same contradiction v4.67
  removed from /chart. The column now reads POSITIVE / NEGATIVE /
  UNKNOWN with its EV and n — a measurement, honest on its own.

Bot-side note recorded: the brain's bias push covers most symbols but
SILVER (4d) and US100 (6d) have gone silent while their candles stay
live — a coverage gap, not a platform fault.

## 4.69 — born live, or replayed? (provenance before verdicts)

Shyam's two screenshots, 23 minutes apart, showed **+5,954 lane
observations** — auto-v1 alone gained 2,571 rows over 18 symbols, which
is **35.7 hours of 15m bars per symbol in 23 minutes of wall clock**.
`observe()` writes ONE row per symbol/engine per newly closed bar and is
idempotent (unique on symbol+engine+bar_ts), so the live path cannot
produce that: something REPLAYED history into the table.

In the same window the far-bucket verdict flipped sign — pooled >3 ATR
−0.096R → +0.163R, with-trend −0.430R → +0.097R, and the engine's own
verdict went DISTANCE SURVIVES → LIKELY COUNTER-TREND.

**A sign flip that coincides with thousands of rows of unknown
provenance is not a finding; it is a provenance question.** So the page
now answers it by looking:

- `birth_provenance` splits every candidate by BIRTH LAG (created_at −
  bar_ts): **LIVE** (within ~6 bars of its own close), **LATE** (same
  day), **REPLAYED** (more than a day after the bar) — with each
  bucket's expectancy AND its >3 ATR expectancy side by side.
- It renders FIRST in the evidence section, before any verdict, and
  says MIXED POPULATION — READ SEPARATELY when replayed rows are ≥20%
  of the resolved set.
- Nothing is deleted, repaired or preferred. A replayed row re-judged
  an old bar with today's code and today's context (bias, news and
  spread are read at write time, not reconstructed as of the bar) —
  that is a different experiment wearing the same table.

## 4.68 — persistent position facts (the ETH state-machine order)

Shyam's ETH case, §1–§6. The root cause behind all of them: position
facts were being RE-DERIVED from the current price on every render, so
anything that had happened could un-happen when price retraced.

- **`position_events` — persistent, DERIVED position facts.**
  ENTRY_FILLED / BREAKEVEN_ELIGIBLE / TP1_REACHED / TP2_REACHED, plus
  best and worst excursion, recomputed from the CLOSED bars since the
  position opened. Derived rather than stored on purpose: reproducible
  by anyone replaying the same bars, immune to a missed sweep, and no
  schema change. No future information.
- **§1 An ACHIEVED level is never "NEXT".** `_next_level` now excludes
  achieved levels (and never treats the judged price as a level). ETH
  showed "NEXT: TP1" after TP1 traded at 05:45 and price retraced. The
  card now reads TP1 ✓ ACHIEVED with its bar time.
- **§3 The lifecycle cannot regress.** The HOLD stage reads the BEST
  excursion since open, not where price sits this minute, so
  IN_PROFIT → ENTRY → IN_PROFIT is impossible for one continuously
  open position. Current R is still stated in the why; nothing hidden.
- **§4/§5 PROTECT carries a concrete, replayable candidate.**
  `shadow_sl_candidate` (rule BREAKEVEN_AFTER_1R) computes old SL →
  candidate SL with the R that made it eligible, checked against the
  never-widen law BEFORE it is printed — a candidate that would move
  the stop further from price is refused, not shown. Labelled SHADOW
  ONLY — NOT SENT TO BROKER, and journaled with the message.
- **§2 Historical plan vs position facts** stay separate, as before:
  the expired v18 plan renders HIST at 35% opacity while management
  reads the broker's own entry/stop and these events.
- **§7 The replay** (rules A–F vs entry-only) stays bot-box stage 6,
  harness first — but the shadow candidate is now a concrete number
  with a rule name, so there is something exact to replay.
- **Weekly outlook**: the ABSENT card now names the exact
  `post_outlook` command for THAT symbol and horizon. One post per
  symbol per horizon is the design — a view about GOLD is not a view
  about SILVER — and the thesis stays the author's own words.

## 4.67 — four contradictions the live USDJPY page exposed

Shyam read the live page and asked "this all ok?". It was not: four
things on one screen disagreed with themselves. All four are fixed and
pinned by regression tests. No trading rule changed.

- **An UNKNOWN side became AGAINST-BIAS.** `_alignment` returned
  AGAINST-BIAS for any decision that was not literally "BUY" — so a
  context with no side at all (a symbol with an open position and no
  live candidate) produced a cell keyed `aligned=AGAINST-BIAS`, and the
  card reported a conditional profile for a dimension it never knew.
  "Not BUY" is not the same claim as "SELL": an unknown side is now
  UNKNOWN alignment. Existing tables pass BUY/SELL only, so their cells
  are unchanged; this closes the door for every other caller.
- **A green ALLOW above "entry conditions no longer apply."** The
  adaptive card rendered an ENTRY verdict while a broker position was
  open, directly above its own sentence saying the entry question was
  closed. With a position open the decision now reads
  **🔵 N/A — POSITION OPEN**; the cell stays as context.
- **TP1 un-traded itself.** The TP1 rule compared the CURRENT price to
  the level, so every time price crossed back the state fell to
  IN_PROFIT and then re-announced "TP1 has traded" as a new event: the
  live journal held ten messages describing ONE event (USDJPY
  #1852904759). "TP1 has traded" is a claim about HISTORY — it is now
  LATCHED from the closed bars since the position opened (the latching
  bar is named on the message), with the live price checked only for
  the first minutes of a position's life, before any bar has closed.
  This is the management spec's "never trail from noise" applied to
  state itself, and it stops the management-evidence population being
  polluted by its own noise.
- **`price_delta: None` on every journal row** — a placeholder that was
  never computed. The judged price now rides with each message, the
  delta is computed from the previous one, and an unknown delta is
  OMITTED rather than rendered as a null wearing a field name.

## 4.66 — adaptive management: the platform's honest share

Shyam's Adaptive Trade Management spec, routed by ownership. The laws
it states (SL may NEVER widen; setup-SL is not position-SL; trail only
on closed-bar confirmed structure; no future information; shadow before
enforce) are AFFIRMED — they restate mgmt-v1's and the autonomy plan's
own rules. What the platform ships now:

- **🧾 Management journal on /chart** (§17): the append-only
  desk_messages rows rendered as a timeline — time, ticket, state,
  action, WHY, and 🔄 what changed. Labelled "SUGGESTIONS — no path to
  MT5, ever". This journal is the only route any management rule has
  to being validated.
- **Management evidence seed on /desk** (§11): MAE/MFE of every
  resolved trade (recorded at resolution from closed bars — no future
  information), with the two counts any rule would touch: DIED WITH
  PROFIT ON THE TABLE (SL trades that reached ≥1R MFE first — the
  breakeven rule's rows) and SURVIVED DEEP DRAWDOWN (TP1 trades that
  went ≤ −0.5R first — the tighter stop's victims). COUNTS ONLY: the
  managed-vs-entry-only expectancy comparison is a harness run, never
  a casual division.
- Ownership recorded in OPEN_ITEMS: any engine that MOVES a stop is
  bot-box stage 6 — harness first, after the collection week, one
  organ per week, shadow → review → explicit approval. Management
  profiles (per-condition best action) come only after that.

## 4.65 — Adaptive Decision card (approved spec) + radar hygiene

Platform half of ADAPTIVE_GATES_SPEC.md ("gates protect, they do not
blind" — Shyam, APPROVED 2026-08-24). DISPLAY ONLY: every element is
labelled SHADOW; nothing gates until the ceremony says so.

- `adaptive_profile.py` — the platform twin of the bot's
  conditional_profile: context_of with honest UNKNOWNs, cell_stats on
  resolved-filled rows, profile_verdict with hierarchical backoff
  (news → dist → session → side → aligned, dropped dims named),
  FLOOR=20 — UNKNOWN below it always, never coloured as a verdict.
  Population honesty on the card: cells come from the platform lane
  population (hypothesis generator); mirrored v7 signals/closed trades
  ride beside as population two's tally; grade cells live on the
  mirror and stay UNKNOWN until closes accumulate.
- /chart card: OVERALL ASSET PROFILE · CURRENT CONDITIONAL PROFILE
  (cell + n + the named condition) · CONFIDENCE (MEASURED ≥200 /
  DEVELOPING ≥50 / LUCK-ZONE ≥20) · CONFIRMATION (the bot state's own
  line) · ADAPTIVE DECISION 🟢ALLOW/🟡CAUTION/⚪WAIT/🔴BLOCK — mapped
  deterministically, setup-not-ready always WAITs.
- News regime card: 🟢NORMAL/🟡PRE-EVENT/🟠EVENT/🔵POST-NEWS ("waiting
  for post-news confirmation" instead of a bare block); EVENT ±30m
  mirrors the existing HIGH_NEWS_RISK window, PRE/POST 120m are
  operational display windows; the HIGH-news block stands unchanged.
- Radar/watchlist: per-row Adaptive chip (symbol × current-session
  cell, SHADOW) and 💀 DEAD FEEDS strip — NO DATA or 11d+ stale rows
  separate below the living radar, never hidden ("limbo is not a
  state: delete the alert or revive the feed").
- The BOT STATE and ADAPTIVE cards moved OUTSIDE the bridge-dependent
  branch — they read stored data, and a missing bridge must not delete
  them (the v4.33 lesson, caught by the new tests).

## 4.64 — conditional confirmation: the condition that makes a level valid

The final layer of the living bot chart. The bot no longer just shows
a level — it shows the CONDITION that makes the level valid, in one
fixed vocabulary, machine-readable first and rendered second. Nothing
invented: every confirmation restates a deterministic fact the lane
already carries (the candidate is a pullback LIMIT at a structural
level whose stated life rule is "a 15m close beyond SL before the fill
kills the setup — it does not wait").

- **Stage machine**: ⚪ NO SETUP → 🟡 DEVELOPING → 🟢 READY (price AT
  the entry zone, ≤0.25 ATR) → 🔵 ACTIVE (a real broker position — the
  mgmt action takes over, NEXT names the level) → 🟠 INVALIDATED (the
  last 15m close crossed SL: expected/actual shown, levels leave the
  active layer immediately). Derived entirely from existing facts.
- **Machine-readable confirmation** ({type, tf, trigger_price,
  invalidation_price, required_event, secondary_condition, status})
  rendered as fixed human language with ⏳ WAITING / ✓ CONFIRMED /
  ✗ FAILED, plus PRICE ABOVE ENTRY / PRICE BELOW ENTRY / INSIDE ZONE.
  WAIT states carry their own typed conditions (structure
  confirmation, news window, data freshness) mapped from the lane's
  own reasons — never generic text.
- **The condition sits next to the levels**: a CONFIRMATION line under
  the canvas concludes with the same ACTION the panel and the WHY
  block name — one deterministic state, one sentence, everywhere.
- Vocabulary is constants in code (stages, statuses, actions) so the
  bot speaks the same words every time and the user can learn them.
- Unchanged: PAPER law, production-plan authority, no trading rule
  touched, Pine optional, expired signals stay HIST.

## 4.63 — 🤖 LIVE BOT STATE on /chart: a state, not a signal museum

Shyam's UX order: "a signal is an event; a live bot state is a
continuously changing market interpretation — build the chart around
the second one." Built WITHOUT a new engine: the state IS the desk's
intraday candidate (auto-v1), recomputed from closed bars on every
render and every 5-minute refresh.

- **BOT STATE panel** on /chart: BIAS / STRUCTURE / SETUP / ACTION as
  SEPARATE fields ("BUY" alone cannot say which claim it makes), the
  candidate's entry/SL/TP1/TP2 when confirmed, the deterministic WHY
  checks (never invented thought), per-lane freshness, and the drift
  block state as the ACTION when the reference moved.
- **State timeline**: the last 8 recorded lane observations per closed
  15m bar — the timeline IS the journal the evidence pages score, not
  a story about it.
- **Live levels on the canvas**: the current candidate draws solid
  (teal/orange/green, B·-prefixed) and moves when the state moves; an
  EXPIRED signal draws at 35% opacity labelled HIST — history can
  never dominate the live chart again.
- **Pine/brain optional**: shown beside the bot with 🟢 CONFLUENCE / ⚠
  CONFLICT when both exist; "no active signal — the bot state stands
  on its own" when not. Pine absence never makes the bot look dead.
- PAPER stays law: the panel is labelled "research, never executable";
  the 🟦 production plan remains the only executable levels, and no
  trading rule changed — the lanes' disclosed rule (entry at the
  structural level, TP at the opposite structural level, SL 1 ATR
  beyond) is unchanged.

## 4.62 — the structural ladder rides the chart

Shyam's Aug-25 hand-drawn chart had today's levels while /chart showed
only an expired signal's: the page was CORRECT to grey the 103h-old
plan (a stale signal is not a current opportunity), but with no live
signal it drew price on a blank map while the desk knew the levels.
The desk's structural level ladder (one level engine, one truth — the
same `brief.level_ladder` behind /desk and the brief) now renders on
/chart as thin dotted grey context lines with their names, under the
signal lines and the price. Context only — never a plan, never a
forecast; a legend says so, absence is named, and levels beyond the
visible range stay on the desk's ladder table. Signal-level behavior
(TTL, expiry greying, 30s re-poll) is unchanged.

## 4.61 — the 17 DXY rows: the check's arithmetic, not the data

Closed jointly with the bot side. They proved the DXY candle feed clean
(single source mt5:52834417, no parallel series, no twins); the number
never came from candles — the "17 rows" are LANE_OBSERVATIONS flagged
by `distance_consistency`, and the root cause was the check itself:
stored entry/reference are px-rounded, and on a symbol whose ATR is a
few ticks (DXY: tick 0.01, ATR ≈ 0.03) one tick of rounding is ~0.3
ATR — six times the fixed ±0.05 tolerance. Every one of the 17 deltas
(0.06–0.20 ATR) sits inside the one-tick bound.

The tolerance is now precision-aware: max(±0.05 ATR, one price tick ÷
ATR) per row. Rows inside the rounding bound are counted and named on
the page ("beyond ±0.05 but within one-tick rounding"), never listed
as contradictions; rows beyond even that still fail loudly, and a
regression test pins both directions. Nothing in the data was
repaired. Ledger: mirror-close marked DEPLOYED (bot side confirmed,
verify on the next real close); DXY 1d feed watch added (newest daily
Aug 20 — flag as stalled if not advanced by Tue 2026-08-25).

## 4.60 — market-clock staleness + AI budget window reset

- **Weekend hours no longer age a closed market** (Shyam's catch:
  SILVER 1d read "STALE — 84h old" on Monday morning, when 48 of those
  hours were the closed weekend). `trend_context` now measures bar age
  on the MARKET clock: Sat/Sun seconds are excluded for non-24/7
  symbols; crypto still ages on the wall clock. A FALSE stale teaches
  the reader to ignore the label that matters.
- **🔄 Reset AI budget window** — a button beside the brief, shown when
  the narrative is BUDGET_STOPPED. It appends a BUDGET_RESET row to the
  AI ledger with its actor (explicit decision, written down — Iron Rule
  3) and restarts the spend-accounting window from that row. The cap
  itself does not change, no history is deleted, and only the narrative
  lane is affected — no trading feature ever depended on this budget.

## 4.59 — outlook identity: canonicalized at the door, asserted at render

The weekly-identity path traced end to end after the "other pages show
DXY content" report. Findings and fixes (v7 trading path untouched):

- **Lookup verified correct**: `outlook._latest` is scoped by BOTH
  symbol and horizon; no fallback to "latest available", no cache, and
  DXY is never a fallback. `post_outlook.py` sends `--symbol` verbatim.
- **Real gap fixed — the outlook ingest was the ONLY ingest that did
  not canonicalize symbols** (bias/candles/signals all do). An alias
  (XAUUSD vs GOLD) would have split one asset into two identities:
  stored under one name, queried under another, page reads ABSENT while
  the row exists. Now canonicalized at the door.
- **Identity assertion, fail closed**: board and scorecard now assert
  `requested_symbol == returned_outlook.symbol`; on violation the card
  renders 🚨 OUTLOOK IDENTITY MISMATCH (with the offending row id) and
  the other asset's content never leaks to the page.
- **The "DXY-derived content" on non-DXY pages is the counted-context
  line** (macro legs DXY/US10Y beside every outlook card, by design) —
  now labelled "CONTEXT INPUTS … never the outlook itself".
- **Distance self-check labelled PLATFORM-WIDE**: the 17 non-reproducing
  rows are one global integrity check rendered on every asset page —
  the symbol column says whose each row is; they were never the
  selected asset's rows on every page.
- `scripts/outlook_audit.py`: per-symbol dump of stored outlook_id /
  symbol / type / timestamps plus exactly which row each desk page
  uses, with the identity assertion applied.

## 4.58 — v7 decisions & outcomes by source

New /v7 card "🧬 Decisions & outcomes by source": every v7 signal
attributed by v7's OWN words (payload `system` field, else the id
prefix — SS- SMART_SCALP, SC- session caller — else UNSTATED, never
invented), with status counts and closed broker outcomes (wins /
losses / net P/L in account money, not R). Under n=20 closed per
source the label says the comparison decides nothing; and both
populations (this mirror + v7's own journal) must agree before any
source is trusted or retired. Evidence only — no source is ranked,
nothing gates, and v7's actual signal path is unchanged: Pine alerts
through v7's own filter chain; the session caller stays paper.

## 4.57 — autonomy-phase UI: freshness state, shadow evidence, news cut

The 2026-08-22 work order (bot session, Shyam approved), platform half.
No trading logic, gates, Pine, SL/TP, council or risk rules touched:

- **⛔ DECISION BLOCKED — DATA FRESHNESS** — the third explicit state
  on the production card and every lane card, rendered when the desk's
  reference has materially moved since evaluation. Display only: the
  stored verdicts, levels and observations are untouched; the banner
  says a NEW evaluation decides — never "refresh and auto-trade".
- **⚠️ REFERENCE MOVED — REFRESH REQUIRED** (`desk.reference_drift`,
  ref-drift-v1): compares the snapshot's reference close against the
  newest stored bar (forming included — display may, statistics never)
  in ATR(15m). Threshold is OPERATIONAL and configurable
  (`BB_REFRESH_DRIFT_ATR`, default 1.0) — a freshness setting, not a
  trading rule, and no evidence about any distance's profitability.
  Records snapshot price, current price, Δ, Δ%, drift in ATR, snapshot
  ts, latest-bar ts and the reason. A 🔄 REFRESHED chip (sessionStorage,
  presentation only) says when the reference was regenerated after a
  material move. Snapshots stay immutable; nothing is rewritten.
- **🕒 Freshness gate shadow evidence** on /v7
  (`v7_view.freshness_shadow_report`): counts v7 decision events tagged
  `freshness_shadow` (the bot's shadow gate) by symbol, all-time and
  48h, with the latest reasons — so the enforce decision is made from a
  page, not a grep. Counts only; n<20 says COLLECTING.
- **📰 News-state × distance cut** (`evidence_integrity.news_cut`):
  resolved-filled expectancy per bucket per news state at birth
  (low/medium/high/UNKNOWN — missing is UNKNOWN, never assumed low),
  same pattern as the with-trend split. This is the platform-lane half
  of "should news-time trading be unblocked"; the news gate itself
  moves only on a human decision after BOTH populations are cut.
- ICT feature layer (FVG → OB → CISD → RB → Opening Gap) recorded in
  OPEN_ITEMS as QUEUED — dark, one per week, only after the collection
  week, per V7_AUTONOMY_PLAN.md. Not built in this release.

## 4.56 — the final distance audit + NY refresh identity

Shyam's pre-decision audit, answered in read models — evidence only, no
trading rule touched, no threshold imposed, no planner reads any of it:

- **🔬 >3 ATR under the microscope** on /desk: the EXACT resolved-filled
  arithmetic per split (candidates, resolved, TP1/SL/TIMEOUT, wins,
  losses, ΣR, and the division ΣR ÷ n printed so the reader can redo
  it), each split's contamination counted ON the expectancy population;
  plus by-engine and by-symbol cuts of the far bucket, every cell with
  its own n and sample label, thin cells labelled not concluded.
- **Population glossary** rendered beside the tables: OBSERVATION →
  CANDIDATE → FILLED → RESOLVED FILLED, with which table uses which —
  because "612 total" (candidates, contamination table) and "n=418"
  (resolved filled, expectancy) are two populations, not a
  contradiction, and the page now says so.
- The funnel now also prints, per bucket, how many of its RESOLVED rows
  were born in the incident window — counted, never repaired, and no
  clean-row expectancy is derived anywhere.
- **NY refresh identity**: `ny_state` (already recomputed from closed
  15m bars on EVERY render — nothing was cached) now proves it on the
  card: as-of time, the latest closed 15m bar it saw, minutes since
  that bar closed, and a DATA STALE flag past 30m. The position half of
  the desk's NY card is labelled "position event — NOT the session
  state", so an open position's TP1 judgement can no longer wear the
  session's hat. No new threshold invented: the state's staleness is
  bounded by bar close (≤15m) + the v4.54 5-minute page refresh.
- Bucket labels audited: no bare "3 ATR" bucket exists in code — every
  bucket label carries `>` (the reported one was markdown eating the
  `>` in a paste).

New tests/test_far_bucket_audit.py (5). Suite: 502 passing.

## 4.55 — spread-only pushes can no longer refresh the bias clock

Preparation for the bot box's periodic spread sampler (spec now in
OPEN_ITEMS, built only if Shyam wants it). The `/webhooks/brain/bias`
ingest stamped `updated_at` on EVERY post; a spread-only item with no
`as_of` would therefore have dressed a days-old bias as fresh — the
exact lie the Freshness Law exists to prevent. Now the bias clock
moves only when a post carries bias content (trend / trend_strength /
confidence / council fields / risk_level / as_of); a pure
{symbol, spread, spread_points, spread_source, spread_at} item updates
the spread and ITS OWN clock, nothing else.

Ledger updated after verifying the bot session's report in the repos:
BOT-P0-2 done brain-side (`6063676`, FALLBACK_ID acceptance watch on
/funnel is now the platform's), entry_dist_atr in v7 telemetry
(`89185a3`, second population clock started), mirror-close patch
committed (`64d17f9`, awaiting the box paste), `post_outlook.py`
verified against this ingest's exact contract. Suite: 497 passing.

## 4.54 — /chart levels update live; open tabs stop sitting stale

Found by Shyam watching the live page: entry/SL/TP on /chart never
moved. Root cause: the candles polled every 15s but `LINES`/`STALE`
were baked into the page at render time — `/chart/levels.json` existed
since v4.27 and **nothing called it** — so a new signal, a status
change (pending→approved→executed→closed) or the 12h TTL crossing
never reached an open tab.

- /chart now polls `/chart/levels.json` every 30s and reloads the page
  when the payload REALLY changed (fingerprint of has/signal_id/status/
  stale/lines — deliberately excluding `age_h`, which changes every
  request and would loop). The server template stays the only renderer
  of the levels panel; no second renderer in JS to drift.
- /chart and /desk reload every 5 minutes while the tab is visible —
  the mgmt panel, NY column and every desk panel are server-rendered
  snapshots, and "refreshes on the next sweep" was only true if
  someone pressed F5. Guarded: never in a hidden tab, never while an
  input/select/textarea has focus.
- No data path changed: the freshness law's STALE/UNKNOWN labels are
  behavior, not bugs — this release only makes the browser re-ask.

Proofs in `tests/test_chart_bridge.py` (page polls levels; reload is
change-fingerprinted and guarded). Suite: 496 passing.

## 4.53 — Weekly/Monthly outlook: scorecard, desk chips, ABSENT law

Three read models over the existing `outlooks` table — no schema
change, no signal path, no change to the confidence-by-name refusal on
ingest, and nothing here predicts, decides or gates:

- **Outlook scorecard** (`outlook.scorecard`, outlook-score-v1). When
  an outlook expires, its scenario map is graded against the stored
  CLOSED 1d candles of its OWN window: each leg leaves **TRIGGERED /
  NOT TRIGGERED (KNOWN)** or **UNKNOWN** with its reason — never
  blank. NOT TRIGGERED is a claim about every day of the window, so a
  window under 60% stored (COVERAGE_FLOOR, just below the ~0.71 of a
  5-day trading week) refuses the negative and stays UNKNOWN. Forming
  dailies never grade (`closed_only`). Renders on /desk under the
  outlook row; a verdict says whether a level crossed, never whether
  the thesis was wise. SELECTs only — the read model writes nothing.
- **Outlook chips on /desk** — the desk is the main page, so the
  standing weekly/monthly state is now visible at the top: ACTIVE
  (with hours to expiry), EXPIRED (loud, rose, bold), or ABSENT —
  each linking down to the outlook row.
- **ABSENT, never carried forward.** The board reads the newest row
  per horizon, so an expired render proves no successor exists; the
  card and chip now say so in as many words ("no successor posted —
  the current view is a GAP, not this lapsed opinion"). A lapsed
  outlook still renders — greyed, EXPIRED, aged — but never as the
  house view.

New `tests/test_outlook_scorecard.py`; the grader and the chips follow
FAULT-not-raise (a broken read model renders its exception, never a
missing panel).

## 4.52 postscript — the version chip said 4.51

The 4.52 commit shipped every panel but forgot to bump
`app/version.py`, so the deployed page showed the contamination table,
the funnel and the self-check under a chip reading v4.51 — the exact
lie that file's docstring warns about ("a version that lies is worse
than none"). Caught by Shyam reading the live page: v4.52 content,
v4.51 label. This entry carries only the bump; no behaviour changed.

## 4.52 — The 12-item evidence-integrity order (transparency, not strategy)

The order's scope, kept to the letter: **no trading rule changed** — no
distance gate, no SL/TP/structure/bias change, no Pine change, no council
change, and both distance pages say "Evidence only — no distance
threshold has been imposed" in as many words. What shipped:

- **Item 1 — contamination count, FIRST and per trend-split.**
  `evidence_integrity.contamination_report` counts lane observations born
  inside the timestamp-incident window (2026-08-20 23:50 → 2026-08-21
  21:45 UTC) on GOLD/SILVER/BTC/ETH, per distance bucket AND per
  side/alignment split, with the `>3 ATR WITH-TREND` cell highlighted as
  the load-bearing one. If its CLEAN count sits under the Evidence-Law
  floor the verdict is **CANNOT SEPARATE** — counts only, never an
  expectancy re-derived from survivors. Renders on /desk; nothing is
  deleted or repaired.
- **Item 2 — the denominator, verbatim.** `distance_funnel` separates
  candidates / filled / no-fill / pending(censored) / resolved / wins /
  losses per bucket and prints the formula on the page: Expectancy R =
  Σ outcome_r over RESOLVED FILLED trades ÷ their count (TP1/SL/TIMEOUT
  with a scored R; NO-FILL and PENDING in neither side). Pinned by a
  no-fill-flood regression test.
- **Item 3 — reproducible distance.** Every observation now stores
  `distance_provenance` at birth (snapshot id, snapshot ts, symbol, tf,
  entry, reference price, ATR tf/value/bar, distance in price and ATR,
  the formula) — all factors from ONE candidate dict, so the numerator
  and the ATR cannot come from different snapshots. The tf lanes
  (scalp/session/swing) now stamp `entry_dist_atr` like auto-v1 has
  since v3.21.
- **Item 4 — snapshot identity per section.** /desk sections carry
  CURRENT LIVE MARKET / FROZEN RESEARCH SNAPSHOT / PRODUCTION PLAN
  SNAPSHOT / HISTORICAL AGGREGATE chips with `Snapshot:` and `As of:`,
  so two GOLD prices from two instants can no longer read as one.
- **Item 5 — bucket labels** all carry unit and bounds (`0.5–1 ATR`,
  `>3 ATR` — never a bare `3 ATR`).
- **Item 6 — sample-strength labels** (SMALL <50 · DEVELOPING 50–199 ·
  MEASURED ≥200), informational only, beside the untouched Evidence-Law
  verdicts.
- **Item 7 — the with-trend split stays** (v4.37 confounder table,
  unchanged logic, now with strength labels).
- **Item 8 — round snapshot PROOF.** `research_view` stamps the ds
  fingerprint into the blind context, and /three-lane's new "Round
  snapshot proof" table verifies per stored round that Pine, Bot and the
  AI context share ONE `round_snapshot_id` (plus that the AI answered
  the recorded context). Pre-4.52 rounds read "2 of 3 recorded" —
  history reported, never repaired.
- **Items 10–11 — proofs as tests.** `tests/test_evidence_integrity.py`
  (16 tests): distance reproduction within ±0.05 ATR, bucket boundaries,
  fill/no-fill/resolved/pending classification, expectancy denominator,
  provenance fields, tf/ATR matching, forming-candle exclusion at the
  collector, round proof, and FAULT-not-raise for every new read model.
  `distance_consistency` renders FIRST on /desk and renders RED with the
  offending rows when any stored distance fails to reproduce.
- Items 9 and 12 were already satisfied by the candle audit ceremony and
  by this change touching no rule.

No schema change (provenance rides the append-only `context` JSON; the
round id rides the stored context JSON). No migration needed.

Tests: `tests/test_evidence_integrity.py` (16). Suite: 486 passing.

## 4.51 — Reporter v1.6.0: a 502 is as transient as a timeout

A deploy restarted the app container mid-backfill. Nginx answered 502
for about fifteen seconds and the reporter discarded every batch
instantly: **30,750 bars of a 60,000-bar run lost** (`XAGUSD 1m: 29250
candles pushed`). Socket timeouts were already retried; an HTTP error
was not, so the identical transient failure had two opposite outcomes
depending on which layer produced it.

`post()` now retries 429/500/502/503/504 with 2s/4s/8s backoff — long
enough to span a container restart — and default `BB_POST_RETRIES`
rises 1 → 3. **4xx is deliberately never retried**: a bad key or a
malformed payload will be just as bad the second time, and retrying it
only delays an honest failure. Both behaviours are pinned by tests.

Operational note recorded with it: do not deploy the app while a
backfill is running. The upsert is idempotent so nothing is lost
permanently, but a re-run costs half an hour.

Tests: `tests/test_reporter_offset.py` (17). Suite: 470 passing.

## 4.50 — One refusal must not abort the sweep

A `--yes` wipe over SILVER and BTC deleted SILVER's 1m/15m/1h/4h, hit
the freshly-rebuilt guard on SILVER 1d, raised PermissionError, and
left **BTC entirely untouched**. The refusal was correct — SILVER 1d
had already been rebuilt and was clean — but aborting the loop turned
a half-done rebuild into something that read like a completed command.
The dry run already reported and continued; the real run now matches
it: REFUSED is printed per series, the sweep carries on, the exit code
is 2, and the tail says "re-read this list before assuming the rebuild
is complete."

Tests: `tests/test_candle_audit.py` (27). Suite: 468 passing.

## 4.49 — A censored probe measures the request, not the terminal

**GOLD AND ETH ARE REBUILT AND CLEAN** — all four of their 4h/1d series
read SEASON_AWARE with exactly two grids (4h summer 3600s / winter
7200s; 1d 75600s / 79200s) and no off-grid rows or twins. The
per-bar writer is proven across two full symbols.

SILVER and BTC were re-backfilled WITHOUT the wipe, so their 4h now
holds three residues — the new correct winter grid at 7200s beside
4,082 surviving old scalar winter rows at 3600s. Exactly the
three-population mixture the wipe-first order exists to prevent, and
visible immediately in the seasonal breakdown.

The bug this release fixes: probes asked MT5 for 20,000 bars and got
exactly 20,000 while the tables held 20,171 — and the gate announced
"wiping would destroy 171 legitimate bars." **False.** Nobody had asked
MT5 for more than 20,000; a probe returning its full request proves
only "at least N". New state `PROBE_CENSORED` says the probe measured
our own ceiling and names the fix (raise `BB_DEPTH_PROBE_BARS` above
the stored count). The distinction is the point: TOO_SHALLOW says the
history does not exist, CENSORED says we did not look far enough — and
only the first is a reason to fear a wipe.

Tests: `tests/test_candle_audit.py` (26). Suite: 467 passing.

## 4.48 — The upsert survives losing a race

Observed live at 14:42 during the BTC rebuild: the live 60s cycle and
the deep backfill upserted the same bars concurrently. Both SELECTed
nothing, both INSERTed, and the loser's unique-constraint violation
crashed the ENTIRE 450-candle batch as a 500 — `BTCUSD 15m: 19550
pushed` against 20000, exactly one batch short. Losing this race is
harmless (both sides carry the same bar), so it must LOOK harmless:
each row now writes inside a savepoint, and on IntegrityError the
winner's row is fetched and updated instead. The lookup is extracted
(`_find_candle`) so the test can simulate losing the race
deterministically. Dropped batches from earlier runs are healed by
re-running the backfill — the upsert is idempotent.

Tests: `tests/test_candle_audit.py` (25). Suite: 466 passing.

## 4.47 — The audit learns to read correct data

**THE REBUILD WORKS.** GOLD 1d, wiped and refilled through the per-bar
writer, came back `SEASON_AWARE: summer={75600: 4436} winter={79200:
3047}` — two grids, one hour apart, the shape this database had never
once contained. The systemic scalar flaw is fixed end to end on
production data.

The pilot also exposed two things, both fixed:

- **The audit itself was scalar-minded.** The modal grid test flagged
  all 3,047 CORRECT winter bars as "off-grid" — exactly the false
  positive predicted in v4.41's analysis, now observed live.
  `grid_check` is season-aware: when each season's dominant residue
  covers ≥90% of that season and the two differ by exactly the DST
  hour, every bar is checked against ITS OWN season's grid. A correct
  series reads CLEAN; a stray off BOTH grids is provable (and
  purgeable — the post-rebuild cleanup path); a scalar series still
  gets the modal test, and the 90% floor blocks the masquerade where
  shifted copies out-vote a real seasonal grid. `SEASON_AWARE` stopped
  being a purge blocker — the protection is structural now, which a
  test pins by planting the exact production shape. Also: on 1m–1h the
  seasonal hour is a whole number of bars, so `season_check` there says
  NOT_DECIDABLE_TF instead of accusing every fine timeframe of being
  scalar forever.
- **The re-pasted command.** The wipe command, re-run from shell
  history minutes after the rebuild, deleted the 7,483 fresh rows —
  both original proofs (dump, depth) were still valid, so the gate let
  it through. New guard: a series showing the two-grid shape with
  nothing off-grid and no twins looks freshly rebuilt, and wiping it
  now refuses without `--wipe-rebuilt`. Recovery cost: one repeat
  backfill; MT5 is authoritative and re-serves everything.

Tests: `tests/test_candle_audit.py` (24). Suite: 465 passing.

## 4.46 — The terminal answers the DST question itself

Full probe results, and every series is recoverable — no TOO_SHALLOW
anywhere. All 1m/15m/1h and GOLD/SILVER/BTC 4h read DEEP_ENOUGH. The
five SHORTFALL_IS_FLAGGED lines are all covered, and four of them are
covered EXACTLY:

| series    | stored | flagged | legit | MT5 serves |
|-----------|--------|---------|-------|------------|
| GOLD 1d   |  7,684 |     201 | 7,483 |      7,483 |
| SILVER 1d | 11,375 |   5,101 | 6,274 |      6,274 |
| BTC 1d    |  8,960 |   4,305 | 4,655 |      4,655 |
| ETH 1d    |  3,465 |     200 | 3,265 |      3,265 |

That exactness is evidence in its own right, and it is INDEPENDENT of
every grid argument this module makes. If the flagged rows were
legitimate other-season bars, the true series would be `stored` long
and the terminal would serve about that many. It serves exactly
`stored − flagged`, matching the dominant-grid count to the row, on all
four. **The broker does not have those bars because they were never
bars** — which is MT5 answering purge-block #3 ("off-grid rows span
seasons; correct other-season bars look exactly like this") without any
reasoning from us at all.

`depth_status` records it as `exact_match` and says so in the note. A
shortfall that is merely *covered* stays covered — the stronger claim
is withheld rather than stretched to fit, and a test pins both.

Tests: `tests/test_candle_audit.py` (21). Suite: 462 passing.

## 4.45 — A shortfall that IS the corruption

The depth probe ran and produced the deciding number. GOLD 1d: the
table holds **7,684** rows, **201** are provably off-grid, and MT5
serves **7,483** — and 7684 − 201 = 7483 **exactly**. Every legitimate
daily bar back to 1998 is recoverable and the entire gap is the
corruption itself. Reporting that as "wiping would destroy 201 bars"
would have been the precise opposite of the truth, and it would have
stopped a rebuild that is completely safe.

So `depth_status` now does the subtraction: it reports `shortfall`,
`flagged_rows` and `legit_rows`, and distinguishes

- **SHORTFALL_IS_FLAGGED** — the gap is covered by rows being deleted
  anyway. Still refused by default; a human may clear it with
  `accept_shortfall` / `--accept-depth-shortfall` after reading the
  arithmetic.
- **TOO_SHALLOW** — real history is at risk, and the message now names
  how many LEGITIMATE bars would be lost rather than the raw gap. The
  override does nothing here, which a test pins explicitly: it clears a
  shortfall that is provably corruption, never one that is real data.

The TOO_SHALLOW text also distinguishes the two causes, because they
need different decisions: a probe that hit the terminal's Max-bars
ceiling can be re-run after raising it, while a probe whose oldest bar
is simply where the symbol's history begins means the missing bars do
not exist at the broker at all.

Probe results, XAUUSD: 1m/15m/1h/4h all returned the full 20,000
requested (4h reaching back to 2002-08-28), 1d returned 7,483 from
1998-04-21. 4h is comfortably DEEP_ENOUGH against 15,158 stored.

Tests: `tests/test_candle_audit.py` (20). Suite: 461 passing.

## 4.44 — The depth probe was knocking on the wrong door

Found by running it. v4.43 put `/webhooks/brain/feed-depth` on the
brain surface, which authenticates with `X-Brain-Secret` — a header the
MT5 reporter does not send, because it authenticates with its API key
like every other heartbeat. The probe ran, measured correctly, POSTed,
and got 401. The only symptom was the audit still saying `NO_PROBE`:
**the endpoint existed, the caller was refused, and the evidence of the
failure appeared somewhere else entirely.**

Moved to `/api/v1/heartbeat/feed-depth` (Bearer API key, same door as
the candle heartbeat), and the wrong-surface twin is deleted rather
than left as a second half-working entrance. The regression test uses
the SAME credential the agent uses and asserts the probe actually moves
the wipe gate from NO_PROBE to DEEP_ENOUGH; a second test pins that
`XAUUSD` is canonicalised to `GOLD` on the way in, since a probe filed
under the broker's raw name would gate nothing at all.

Also fixed: the rebuild forecast rendered a missing residue as
`Nones` (a None with an `s` glued on).

First real depth numbers, from the partial run: XAUUSD 1m, 15m and 1h
each returned the full **20,000 bars requested** — comfortably above
the largest stored series (BTC 4h, 15,176). 4h and 1d still to come.

Migration: none beyond v4.43's `feed_depth_probes`.
Tests: `tests/test_candle_audit.py` (18). Suite: 459 passing.

## 4.43 — The wipe cannot run without a backup and a proven floor

The bot box named the one failure in this incident with no undo: MT5's
history depth is capped by the terminal's Max-bars setting, and we have
already hit it — XAUUSD 1d answered 0 bars with `Terminal: Call failed`
at a 5000-bar request. The table holds 11,375 SILVER dailies, 8,960 BTC
dailies back to 2011, 7,684 GOLD. Wiping a series MT5 will only serve
5,000 of destroys the remainder permanently. A wrong timestamp can be
recomputed; a bar the terminal will not give back is gone.

So `wipe_series` now refuses unless BOTH proofs are in hand:

- **A verified backup.** `--dump-file` must exist, be a plausible size,
  and actually CONTAIN the symbol — scanned for, not taken on trust,
  because "a file exists" is not a backup of the right table.
- **A proven floor.** New `feed_depth_probes` table (append-only) plus
  `POST /webhooks/brain/feed-depth`, fed by a new reporter command,
  `python mt5_reporter.py depth`. The platform cannot ask MetaTrader
  anything, so absence of a probe is a REFUSAL, never a default. States:
  NO_PROBE / PROBE_STALE (>24h — Max-bars can change and history rolls
  off) / PROBE_ERROR / TOO_SHALLOW (with the exact shortfall: "wiping
  would destroy 18 bars the terminal will NOT give back") / DEEP_ENOUGH.

Blockers are computed on dry runs too, so a dry run answers "would the
real one be allowed?"; the real call raises rather than reporting.
`rebuild_forecast()` now prints the depth verdict beside where the
corrected bars will land, which is where the bot box asked for it.

Also fixed: the script docstring still carried the superseded
"re-backfill first, then purge, offset pinned" remedy, contradicting
the order agreed a version ago. A stale instruction beside a correct
one is how the wrong one gets followed at 2am — it is struck through
and replaced with the real sequence, depth probe first.

Migration: new table `feed_depth_probes` (auto-created on startup).
Tests: `tests/test_candle_audit.py` (17). Suite: 457 passing.

## 4.42 — Per-bar DST conversion; the scalar is gone

The production audit answered the question and confirmed the bot box's
prediction: **SCALAR_SUSPECTED on every multi-season series**. SILVER's
dailies hold ONE residue (21:00 UTC) across 11,375 bars from 2007 to
2026 — nineteen years, both seasons, one grid, which a season-aware
series is arithmetically incapable of producing. The purge gate held:
`BLOCKED — 30,209 candidate rows, 0 safe to delete`.

**Reporter v1.5.0 — the blocking item, fixed.** Each bar is now
converted through the broker's own DST calendar
(`server_epoch_to_utc`, zoneinfo, `BB_BROKER_TZ`, default
Europe/Athens), so a June bar moves 3h and a January bar 2h — which one
subtraction can never do. The detected offset is demoted to what it
should always have been: a VALIDATOR that the configured timezone
matches the measured clock, refusing to run when they disagree. Deal
and position times convert the same way. Windows has no system tz
database, so a missing `tzdata` raises with the pip command rather than
falling back to a fixed offset. A structural test forbids
`int(r["time"]) - BROKER_OFFSET_S` ever returning.

**The finding that decides the rebuild order.** Under correct
conversion a 4h WINTER bar belongs at residue 7200s — precisely where a
summer bar shifted +1h sits today. So a rebuild on top of the current
table would overwrite some corrupt copies, strand the summer copies as
orphans, and leave every old scalar winter bar at a residue nothing
ever overwrites: three populations, one table, no rule that separates
them. Hence `wipe_series(symbol, tf)` — dry-run by default, explicit
symbol AND timeframe, no sweep-everything path — because wiping before
rebuilding is the only sequence that ends with one clean population.
`rebuild_forecast()` prints where corrected bars will land and which
slots are already occupied, before anyone runs anything.

Two more bugs in my own tooling, both caught by using it: the CLI's
closing line still said "Add --purge --yes to delete the provable rows"
under a BLOCKED verdict, inviting the exact action it had just refused;
and the off-grid source breakdown silently sampled the 5,000 lowest ids
(the production run showed 4200+800 = exactly the cap) — it now names
the sample. The delete-path guard test failed when `wipe_series`
landed, which is what it is for; it was updated deliberately to allow
exactly two scoped deletes, not loosened.

Agreed sequence, unchanged: writer fix → wipe → rebuild → purge as part
of the rebuild → re-audit. Purging first would spend effort on rows a
rebuild replaces while leaving the invisible half untouched, and would
read "0 provable" as clean.

No migration. Tests: `tests/test_candle_audit.py` (16),
`tests/test_reporter_offset.py` (15). Suite: 456 passing.

## 4.41 — The one-hour clock: audit, purge, and the fix at the source

2026-08-20 23:50 UTC, found by the bot box. The reporter's
`detect_broker_offset` read a STALE gold tick during the metals
rollover break and concluded +2h; the true offset was +3h, confirmed on
the same box 25 minutes later. Everything pushed in that window —
XAUUSD, XAGUSD, BTCUSD and part of ETHUSD — is stamped an hour late.

Why it is worse than a bad number: the candle key is (symbol, tf, ts),
so shifted rows did NOT collide with the correct ones. Dedupe, the
thing that makes re-running a backfill safe, quietly built a SECOND
PARALLEL SERIES. And on 1m/15m/1h, where an hour is a whole number of
bars, the shifted row landed on a real bar's timestamp and OVERWROTE
its prices in place — no duplicate, no row-count change, no trace.

Three pieces shipped:

1. **`services/candle_audit` + `scripts/audit_candle_offsets.py`** —
   triage for what is already stored. It claims only what the data can
   prove: OFF-GRID rows (a one-hour shift cannot land on a 4h or 1d
   boundary, whatever the broker offset — decisive), and SHIFTED TWINS
   (the same bar twice, identical OHLC and volume, an hour apart). The
   direction of the error is MEASURED from the off-grid evidence, and
   with no decisive evidence the audit returns UNKNOWN and purges
   NOTHING rather than guessing which copy to delete. It never selects
   its own victims: `purge_ids()` takes ids the report produced. For
   1m/15m/1h the verdict is never "clean" — it is NOT_DECIDABLE, with
   re-backfill named as the only certainty.
2. **Reporter v1.4.0 — the actual fix.** 24/7 symbols are asked FIRST;
   staleness is measured by comparing witnesses to each other (any tick
   trailing the newest by >120s is excluded and logged); at least two
   fresh symbols, one of them 24/7, must AGREE on the same whole hour.
   Otherwise it REFUSES to run and says how to pin the offset — the old
   "Assuming 0" fallback is gone, and a structural test forbids its
   return. Also: POST timeout 20s → 60s with one retry (450-candle
   batches were timing out under backfill load, turning one clean pass
   into several).
3. **Both ends now count.** `upsert_candles_report()` returns
   stored/rejected_future/rejected_forming/rejected_malformed, both
   candle routes return them, the platform logs a warning naming the
   clock bug on any future-dated batch, and the reporter compares SENT
   against STORED and logs the gap. "5000 candles pushed" used to mean
   "handed to requests" — a reporter with a one-hour error produced a
   log file that looked perfect.

Also in the reporter, from the bot box's follow-up: the offset used to
be detected ONCE at startup and trusted forever. That bites twice — a
restart landing inside a market break fixes a bad guess for the whole
run, and, quieter, **the broker server observes DST**, so twice a year
the offset moves under a process that has been running for months with
no restart involved at all. `verify_broker_offset()` now re-checks
every cycle and, if the answer CHANGED, STOPS pushing candles and says
so loudly rather than adopting the new clock silently (heartbeats
continue; a human pin outranks it; a failed re-check is not evidence
the clock moved and does not halt anything).

SCOPE, corrected by the bot box: this incident is ONE manual run
(23:50–00:12 UTC, ~80k rows, XAUUSD/XAGUSD/BTCUSD/ETHUSD). The
historical series was written with the correct offset — GOLD's
dailies sit at 21:00 UTC and 4h at 13/17/21, the grid a correct +3
produces — and is NOT to be purged or reconstructed.

**HOLD ON THE PURGE — the DST finding (bot box, 21 Aug), which is the
most important thing in this release.** The broker is EET/EEST and MT5
returns history in server wall-clock time, so a scalar offset applied
to a 5000-bar backfill is an hour wrong for every bar of the opposite
season *even when detection succeeds*. That breaks the grid test in
both directions: a correct season-aware series has TWO daily grids
(21:00 summer / 22:00 winter) so the modal test condemns the minority
season, while a scalar-converted series flattens both onto one grid
and looks immaculate while being half wrong. `season_check()` tests
exactly this and outranks the grid, and the purge is now BLOCKED IN
THE DATA — a blocked report returns an empty `provable_ids` with the
ids parked in `candidate_ids`, so no caller can delete from it, and
the CLI refuses with exit 2 unless `--dst-answered` is passed. Two
bugs the new tests caught in my own code: the block originally lived
only in the CLI, and the CLI checked "nothing provable" BEFORE the
block, printing a reassuring "nothing to purge" over 30k unexamined
candidates. Also reported now: off-grid rows broken down by `source`
and by season, since a season-aware writer beside a scalar writer
produces this exact picture with nothing corrupt at all.

No migration. Tests: `tests/test_candle_audit.py` (14),
`tests/test_reporter_offset.py` (12, including a regression test that
replays the incident's exact ticks — the old algorithm returns +2h from
gold, verified — and the DST-drift halt). Suite: 452 passing.

## 4.40 — Agent downloads: the file, its hash, honest plain-text 404s

Browser downloads onto the Windows box cost three round-trips in one
day (wrong filename, HTML saved as .py), so the bot box asked for both
agent files on `/downloads/` to drive a one-command PowerShell updater
that fetches, verifies and REFUSES on hash mismatch. Shipped:

- `/downloads/mt5-reporter.py` (existing) now has a sibling
  `/downloads/mt5-reporter.py.sha256` — the hash is computed from the
  file at request time, so it can never describe a different build
  than the download beside it.
- `/downloads/sniper-executor.py` (+`.sha256`) exists and answers, but
  404s HONESTLY until the bot box's file is committed under
  `agents/sniper_executor/` — the platform never serves a file it has
  not versioned. Transfer path: bot box → relay → repo commit → served.
- Both 404s are PLAIN TEXT, not the styled HTML error page: the
  consumer is a script, and an HTML body saved as `.py` is the exact
  failure this endpoint family exists to end (found by the new test —
  the app's pretty 404 page would have re-created it).

No migration. Tests: `tests/test_downloads.py` (2). Suite: 426 passing.

## 4.39 — Row 2: Weekly/Monthly Outlook + Scenario Map

The genuinely-new piece of the measurement layer (bot box triage:
items 3/4/5/7/8/9 were built or already law; Row 2 and Treasury
transmission are the real ask). Both approval sharpenings are the
architecture, not decorations on it:

- **No confidence adjective can exist.** The `outlooks` table has no
  confidence column, and `/webhooks/brain/outlook` REFUSES the keys
  `confidence`/`probability`/`chance` by name, top level and inside
  scenarios, with the reason in the reply: a confidence label with no
  arithmetic is a probability wearing an adjective. What renders
  beside each outlook is COUNTED context (`context_counts`): N/4
  timeframes known, M agree in which direction, macro legs known or
  UNKNOWN. The counts are the display; the reader does the feeling.
- **The envelope is mandatory and EXPIRED is loud.** Every outlook
  carries created_at, valid_until (default weekly 168h / monthly
  720h), source (an author — refused if empty) and evidence
  (UNVALIDATED). A lapsed outlook stays on screen tagged EXPIRED with
  "this described the market when it was written, not now" — the
  stale-NY-breakout failure one horizon up, and the most dangerous
  version, because a weekly view reads as slow-moving and therefore
  still valid.

Scenarios are a level, a side, and what crossing it would MEAN
("above 4500 → bullish acceptance"); the platform's only addition is
whether each condition is TRUE against the last CLOSED price — active
marked "· now", unmeasurable without candles marked "unmeasured",
never a forecast. Append-only under the market_snapshots guard: a
changed mind is a NEW row; old outlooks stay auditable against what
actually happened (Phase 2 replay). Unrecognised payload keys are
NAMED in the reply (`ignored_keys`) — an accepted-but-ignored field is
the day-one failure family.

Migration: new table `outlooks` (auto-created on startup, like
event_reactions in v4.24). Tests: `tests/test_outlook.py` (11).
Suite: 424 passing.

Deferred on purpose to the next organ: item 11's Treasury/macro
transmission read model (event → 1D/5D/20D DXY/US10Y/asset legs from
stored 1d candles) — recorded in OPEN_ITEMS.

## 4.38 — Trend context: EMA200 + MTF, measurement only

First platform organ of the agreed measurement layer (spec locked
2026-08-20, both sides). `services/trend_context.py` (trend-ctx-v1)
answers three descriptive questions per timeframe (15m/1h/4h/1d) from
stored CLOSED candles: EMA200 value, price distance from it (%), and
slope (rising/flat/falling over 5 bars, <0.05% of price = flat). A
label (UP/DOWN/MIXED/UNKNOWN) summarises the pair. Rendered as a grey
strip on /desk — **context only, never a gate**, and grey on purpose:
context in verdict-green would be the Freshness Law violation dressed
as a feature.

Three refusals are the release, not the numbers:
- **Insufficient history (the bot box catch, delivered before the
  build).** EMA200 needs 200 closed bars PER timeframe. DXY has ~100
  per tf, US10Y likewise, the new pairs the same — exactly the macro
  legs this context exists for. Under 200 bars the state is UNKNOWN
  with `insufficient history (n/200 bars)` and NOTHING is computed —
  an EMA200 from 100 bars is a different number wearing the same
  label. Fixable at the source: `python mt5_reporter.py backfill`.
- **Stale keeps its numbers but loses its label.** Newest closed bar
  older than 3× the timeframe → state STALE, values shown with their
  age, trend label collapses to UNKNOWN.
- **Context can never become a gate, structurally.** No write path in
  the module and no import from app/services or app/models — routers
  only. Both guards verified by planting real bypasses (red, then
  reverted, then green).

No migration — read model over the existing `candles` table.
Tests: `tests/test_trend_context.py` (9). Suite: 413 passing.

## 4.37 — Is the far bucket measuring DISTANCE, or DIRECTION?

The bot box's objection, raised before anything touches a live gate, and
the right one. My v4.36 contamination check cleared the *mechanism*
confound (LIMIT-only, side fixed by direction at creation). It missed a
second confound sitting **inside** the LIMIT population:

1. **Side.** A BUY LIMIT 3 ATR below price needs the market to FALL 3
   ATR; a SELL LIMIT 3 ATR above needs it to RISE 3 ATR. Same mechanism,
   very different probabilities the moment there is any drift — and the
   GOLD lanes were throwing SELL limits into a bullish bias all afternoon.
2. **Alignment.** Their journal's oldest documented finding is that
   counter-trend entries are the single biggest loss driver (SELL bleed
   −406 R). **If the far bucket is mostly counter-trend, then −0.19R at
   >3 ATR measures counter-trend, not distance** — and a Location-Gate
   max-distance cap would gate the wrong variable, leaving the real one
   untouched while appearing to work.

`distance_confounders()` cuts the same buckets three ways — pooled, by
side, by alignment — and states the question on the page: *does the far
bucket's loss survive inside the with-trend rows?*

- **DISTANCE SURVIVES** — with-trend beyond 3 ATR still loses, so the
  result is not counter-trend in disguise.
- **LIKELY COUNTER-TREND** — with-trend is fine and against-bias carries
  the loss; the cap would gate the wrong variable.
- **CANNOT SEPARATE** — the with-trend cell is under n=20. Splitting a
  sample three ways is how a thin sample becomes an invisible one, so
  every cell carries its own n and verdict, thin cells are greyed on the
  page, and the headline refuses to conclude rather than guessing which
  variable it is looking at.

Alignment uses the bias **recorded at birth** on each observation, never
one inferred later. Nothing is flipped, nothing is gated: this reports.
All three verdicts are pinned by test, including the refusal.
404 tests passing (4 new). No migration — every field this needs
(`decision`, `bias`, `entry_dist_atr`, `outcome_r`) was already recorded.


## 4.36 — A passed limit is not a far one (the desk contradicted itself)

Spotted on the live screen, on one card, at the same moment:

```
FAR · 4.32 ATR away · more than 3 ATR away — not a today setup
TRIGGERED (position open)
```

Both true-sounding, mutually exclusive, printed inches apart. BUY LIMIT
4472.83, price 4532.51, ATR 13.83.

**Cause: `abs()` threw away the side.** For a limit the same magnitude
means opposite things — 4 ATR *short of* the entry is "price may never
reach it"; 4 ATR *beyond* it is "price already blew through, the limit
filled or is stranded behind the market". "Not a today setup" is correct
for the first and nonsense for the second.

- `distance_note` now takes the order type and reports **PASSED** with
  *"price has run 4.32 ATR BEYOND this entry — the limit is behind the
  market, not ahead of it"*. Magnitude unchanged; the side is added.
- Mirrored for SELL LIMIT, and side is ignored inside the AT ZONE band
  where a tick either way means nothing.
- The desk lane's `next_level` now carries its source (`V7_FACT` /
  `DESK`) as `/chart` already did — provenance travels with the number
  everywhere, or the rule is decorative.

**And the check that stops this becoming a false alarm about the
entry-distance evidence.** `LaneObservation.entry_dist_atr` is recorded
when the candidate is CREATED, and every lane emits LIMIT orders only —
so a limit's side is fixed by its direction and the buckets in
`fill_rate_by_distance` pool one geometry, not two. **The evidence table
is unaffected; that number stands.** A guard test now fails if a STOP
order type is ever introduced, because at that moment the same distance
would pool two different fill mechanisms and the bucketing would need the
side as well.
400 tests passing (2 new). No migration.


## 4.35 — NY lane as a visual peer, and the symbol picker /chart never had

Two from the same review.

**The NY lane now looks like one of the set.** Same card styling as the
four horizons, same grid metrics, sitting immediately above them — so it
reads as a fifth lane rather than a separate widget. It still renders
OUTSIDE their grid and outside the "no candle data" branch, because its
visibility must not depend on data it does not need. **Visual peer,
independent existence.** The bot box's call, and the right one: Shyam
asked for a fifth column because he wants it in his field of view, not
because the CSS grid matters.

**`/chart` and `/live-bridge` had no symbol list.** `/desk` has had a
picker all along; on these two pages the only way to change symbol was to
know its name and type it — which is why the chart looked stuck on GOLD.
Both now carry a `<datalist>` of every tracked symbol.
- A `<datalist>`, deliberately, not a `<select>`: the bridge can serve
  symbols we have not stored yet, and a hard dropdown would lock those
  out. The list appears; free entry still works.
397 tests passing (1 new). No migration.


## 4.34 — The NY lane belongs on the Trade Desk. It was never there.

v4.33 hardened the NY block against vanishing and I called that the fix.
It was not. **The block was never on the Trade Desk at all** — the desk
renders four lanes (Scalp / Intraday / Session / Swing) and the NY work
went to `/chart`. Right engine, wrong page. Nothing was broken and
nothing failed to deploy; I diagnosed a rendering fault where the real
answer was "that page does not have this feature".

The desk is where the market is watched; `/chart` is where one position
is inspected. So the lane now lives on both.

- **`/desk` gains the NY lane**: current NY state with its detail, the
  live management state and action, hard invalidation (`V7_FACT`),
  structural invalidation (`DESK_DERIVED`), next level, and a link
  through to the bar-by-bar view on `/chart`.
- **It sits directly under the symbol picker, OUTSIDE the "no candle
  data" branch.** The four-lane grid only exists when the desk has
  candles — putting the NY lane inside it would have nested it in an
  unrelated condition, which is precisely the v4.33 mistake repeated. My
  first attempt did exactly that and the new test caught it.
- **All of v4.33's always-render discipline applies unchanged**: dormant
  with a countdown, active, `NO_TRADE` after the close, `FAULT` with its
  reason. If `panel()` raises, the desk still renders and the lane names
  the exception — a crash in one lane cannot take the trading page down.
- The action-with-why-and-invalidation rule is asserted on this page too.

**Two mistakes of my own, recorded because they are the interesting
part.** My "engine broken" test seeded no symbol, so the lane
short-circuited and the test passed against a branch that never called
the code under test. And I asserted `"FAULT" in page.text` — which is a
substring of **DEFAULT** and matches almost any page. Both were caught by
making the tests fail first for the right reason.
397 tests passing (4 new). No migration.


## 4.33 — Render the reason, never the absence (and print the running build)

The NY block did not appear at 13:08 UTC with the session live, and its
absence was explained away as a timing artifact. The bot box was right to
call that out: **an absent panel is indistinguishable from a broken one**
— the UI version of the wire bug fixed one release ago.

**One definite cause found and fixed.** The whole panel — position
management AND the NY column — sat inside the template's
`{% if configured %}` branch (`{% endif %}` was the last line of the
file). Neither block needs the bridge; they read stored candles and
broker positions. So an unconfigured or unprovisioned feed silently
deleted the entire NY column from the page. Now closed before the panel,
which renders unconditionally.

**Honest limit:** that path requires the bridge to be unconfigured, and
the screenshot an hour earlier showed it configured. The other live
candidate is simply that v4.29 was not yet deployed. Which is why:

- **The running build is now printed on every page** (`v4.33`, top right
  of the clock bar). "Which commit is deployed?" was the opening line of
  this round-trip; it is now a glance. Bumped in the same commit as the
  release it names — the container has no `.git`, so a runtime SHA would
  be a lie.

**And the general fix, which matters more than either cause:**
- `ny_state` **can no longer raise or return nothing.** Any failure
  becomes a `FAULT` state carrying its reason — *"could not compute a NY
  state: RuntimeError: …"* — exactly like the feed reader printing the
  keys it actually got.
- **No 15m candles now says so by name**: *"no stored 15m candles for
  GOLD in the NY window — the range cannot be measured, so no state is
  claimed."* That is the thirty-second version of this round-trip.
- **WAIT carries a countdown** (`NY opens 13:00 UTC — in 3h 40m`) and the
  pre-NY range, so dormant is a state with information in it, not a
  blank.
- **After 21:00 UTC says NO_TRADE.** The old code fell through and
  re-reported the finished session as though it were live — a stale
  breakout sitting on the evening screen, which the Freshness Law
  forbids.
- **Every Jinja `[key]` lookup on the page became `.get(key, default)`.**
  An unknown key in a `[]` lookup raises `UndefinedError` and takes the
  WHOLE page down — one new state name would have blanked everything.
393 tests passing (6 new). No migration.


## 4.32 — The feed was never empty. I was reading the wrong key.

Two curls from Contabo ended it. The bridge answers:

```
{"ask":4482.68,"bid":4482.58,"closed_only":true,"count":180,
 "forming_last":false,"rows":[{"close":…,"high":…,"low":…,"open":…,
 "time":1787061600,"volume":18687}, …]}
```

It says **`rows`**. `bridge.py` read **`candles`**. It says **`time`**;
we read **`ts`**. So 180 perfectly good bars were discarded on every
single call and the page reported EMPTY — a feed that had been working
the entire time, while I sent the user to check keys and firewalls.

I built to the contract as it was *described* rather than to the payload
on the wire, and never once looked at a raw reply. Instance eleven of the
day's pattern and the most expensive: HTTP 200, no error, no exception,
just a number silently read as zero.

- `bridge.py` now reads `candles` OR `rows`, and `ts` OR `time`
  (`_row_time`). Rows still pass through **verbatim** — we widened what
  we can *read*, we did not reshape what the bridge sends.
- The chart JS and the Live Bridge table read both key sets too.
- **The next rename will be a named fault, not an empty chart**: a reply
  with no recognised array now returns DOWN and *prints the keys it
  actually received* (`no candle array — expected 'candles' or 'rows',
  got keys: [...]`). That single line would have saved this whole day.
- Three tests, built from the real curl output rather than the spec: the
  wire shape parses to LIVE with 180 bars; an unrecognised array names
  its keys; the documented shape still works (the fix widens, never
  swaps).
387 tests passing (3 new). No migration.


## 4.31 — An expired plan is not a current one (caught on the live screen)

Reported from the live chart: *"sl, tp same like yesterday."* Correct, and
worse than it looked — the levels were from a signal sent **2026-08-17
19:45**, three days old, drawn in full colour as though they were today's
plan. Cause: `_levels` filtered on STATUS (`pending|approved|executed`)
and never on TIME. **"approved" is not a timestamp.**

Straight violation of the Freshness Law already written in CLAUDE.md —
*"STALE PLAN ≠ ready (12h signal expiry) · STALE SIGNAL ≠ current
opportunity"* — in code I wrote four versions ago. The law was on the
wall; the chart did not read it.

- Past the 12h plan lifecycle (the same TTL `/session` enforces as
  `PLAN_EXPIRED`) the levels are marked **EXPIRED PLAN** with their age
  in hours, labelled `(expired)` in the legend, and the note says a stale
  signal is not a current opportunity.
- **The lines go grey and dashed on the canvas.** Colour is read before
  text: a red SL line says "your stop is here" whether or not a caption
  underneath disagrees. Greying the levels is the part that actually
  stops the misreading.
- They stay VISIBLE rather than vanishing — they are real history and
  still useful context for where price sits. Hiding them would trade one
  wrong impression for another.
- Both halves pinned by test: a 72h-old signal renders expired and grey;
  a 2h-old one renders normally and is untouched by the fix.
384 tests passing (2 new). No migration.


## 4.30 — Reporter: select the symbol before asking it for bars; 0 bars is a log line

The bot box's audit, confirmed in this file: `_push_rates` called
`copy_rates_from_pos` without `mt5.symbol_select`, while `backfill()` has
always done the select ("ensure history is downloadable"). A symbol
absent from Market Watch returns no rates — no error, just emptiness —
and the function returned 0 silently. That is how AUDUSD, USDCAD, USDCHF
and NZDUSD pushed nothing while 13 symbols worked and every log looked
clean. Instance ten of the day's pattern: accepted, silent, nothing
happening.

- `mt5.symbol_select(symbol, True)` before the fetch, with a WARNING when
  the select fails (symbol unknown to the terminal).
- **0 bars now logs**, with `mt5.last_error()` — the line that would have
  made this visible on day one.
- Batched with v4.29's `BB_CANDLE_TFS` so the Windows box needs ONE
  deploy ceremony for both, then one BOT-OPS-1 hash re-verify. New repo
  hash in OPEN_ITEMS.
- SOL needs no platform change: the Trade Desk lists every symbol with
  stored candles, and `SOLUSD→SOL` + 3-decimal precision shipped in
  v4.12. Adding `SOLUSD` to `BB_CANDLE_SYMBOLS` is the whole job.
No platform code changed; 382 tests passing. No migration.


## 4.29 — 🧭 The position-management panel + NY column, built to the envelope spec

The bot box restated the full spec in relay (the `kind:"doc"` file said
the same; the relay unblocked without waiting on it), and the panel ships
WHOLE, as the rule demands. `/chart` now carries, under the map:

**Position management (`mgmt-v1`, every rule `evidence: UNVALIDATED`):**
- Envelope per the spec: state, action, why[], invalidation, next_level,
  levels, position{ticket,symbol,side,origin}, changed, created_at,
  valid_until, source, rule, evidence.
- **"An action never renders without its why and its invalidation" is
  enforced at the SOURCE**: `mgmt._envelope` refuses to build an illegal
  message, so no template edit can un-enforce it. The v4.27 "no action at
  all" guard graduated in this same commit — as `OPEN_ITEMS.md` required —
  into "no action without a position, and none ever without why + hard
  invalidation".
- **Invalidation has two sources, never conflated** (bot box decision):
  the stop loss is the HARD invalidation, labelled `V7_FACT`, straight
  from the mirror/reporter; a structural level is `DESK_DERIVED` from THE
  level engine (`brief.level_ladder` — one engine, one truth, each level
  carrying its timeframe/lookback provenance) and never presented as the
  bot's. **A position with no stop has no hard invalidation, so no action
  CAN render** — the panel states that as the rule it is (`NO_STOP`).
- **Two engines, never sharing a verdict field**: entry words
  (WAIT/BUY/SELL/REJECT) are v7's and are REFUSED as management actions;
  management words are HOLD/PROTECT/MOVE_SL/TP1/TRAIL/EXIT_WARNING/EXIT.
  Vocabularies asserted disjoint.
- **ORPHAN is first-class.** A broker position with no signal joined is a
  manual trade, judged like any other and badged `ORPHAN · manual` — the
  GOLD trade that motivated the feature was one.
- **Every emitted message is journaled** (`desk_messages`, append-only
  under the snapshot guard) — and only CHANGES journal, with `changed`
  naming what moved. That journal is the only route any rule has to
  Phase 2; un-journaled advice can never be audited.
- **valid_until enforced**: past its 30-minute window a judgement renders
  EXPIRED, never as current.
- **No Desk→MT5 path in any phase**, structurally: the engine has no
  network client (guard test greps for httpx/requests/mt5/order verbs).
  PROTECT explicitly says "SUGGESTION ONLY — a human's hand moves the
  stop". Judgements come from stored CLOSED 15m bars only; the repainting
  live feed cannot reach this module.

**NY column (`ny-v1`, `UNVALIDATED`):** deterministic state machine over
closed 15m bars — pre-NY range from the London morning, then WAIT / WATCH
/ BREAKOUT_DEVELOPING / BREAKOUT_CONFIRMED (2 consecutive closes) /
FAILED_BREAKOUT / RETEST / CONTINUATION / REVERSAL, with HIGH_NEWS_RISK
(high-impact event ±30min) and NO_TRADE (market closed) short-circuiting.
Every state names the bars it came from. A state is a description, not an
instruction.

**1m candles (the bot box's yes, for the evidence not the rollover):**
- Reporter `CANDLE_TFS` is now env-driven (`BB_CANDLE_TFS`, default
  unchanged `15m,1h,4h,1d`) so enabling `1m` is a registry config change,
  not a redeploy. An unknown entry is skipped WITH a log line — an
  accepted-but-ignored config is how the macro feed stayed dark.
  **Reporter hash changed** — BOT-OPS-1 re-anchored, see OPEN_ITEMS.
- Why 1m matters: MT5 serves ~5000 M1 bars (~3.5 days), so any closed
  trade older than that is permanently unmeasurable for true MAE/MFE
  (`recomputed 0` over 194 trades). Stored 1m removes that ceiling going
  forward, and stop/target headroom becomes computable for the whole
  journal.
- Platform prunes `1m` ONLY beyond `BB_CANDLE_1M_RETENTION_DAYS`
  (default 90; 0 = keep forever). Every other timeframe is kept forever.
- Once 1m is stored, the 1m chart gains the v4.28 stored fallback
  automatically.

**Migration:** one new table, `desk_messages`, created by `create_all` on
restart. No manual SQL.
382 tests passing (12 new). Reporter change needs the Windows redeploy
ceremony when the bot box is ready — nothing breaks before it.


## 4.28 — The chart went blank. That was my design fault, not the feed's.

Reported live: `GOLD — EMPTY`, nothing drawn. The bot box diagnosed their
side correctly and it was clean — the fetch landed roughly six minutes
after the 21:00–22:00 metals rollover, M1 had barely restarted, and the
bar a minute later existed. Transient, no bridge fix needed.

**But the page should never have gone blank, and that is on v4.27.** The
chart read ONLY the live feed, so a one-minute-a-day gap emptied it —
while a full stored history for the same symbol sat in our own `candles`
table, unused. A map that disappears whenever the feed hiccups is the
exact problem the chart was built to solve, reintroduced one layer up.

- **Stored candles are now the fallback.** Live feed has bars → draw them,
  badge `LIVE`. Live feed has none → draw this platform's own stored
  CLOSED candles, badge **`STORED (delayed)`**, and say which live state
  caused the fallback. A labelled delayed chart beats an empty one; a
  delayed chart passing as live would be worse than either.
- **Fallback, never a blend.** The reply comes wholly from one source.
  Splicing two feeds into one series is how a chart shows two different
  prices for the same minute.
- **A working feed always wins** — the fallback triggers only on zero
  bars, so the chart can never silently prefer older data.
- Stored bars run through `closed_only` like everything else, so the
  fallback layer cannot invent a forming bar of its own.
- **An empty canvas now explains itself** instead of rendering nothing,
  and still prints the level ladder — the map is useful even with no
  candles. Newest-bar age is shown next to the state either way, which is
  what makes a rollover gap distinguishable from a dead feed.

**Guard extended, not narrowed, for once.** The new layer READS the candle
table — that is its job — so it cannot carry the "no `Candle` contact"
rule. It carries the rule that actually protects the tables instead: **no
writes**, asserted across every file on the chart path. Verified by
planting a `db.add` in it and watching it go red.
370 tests passing (4 new). No migration.


## 4.27 — 📈 The chart: candles, selectable timeframe, and the levels that matter

The original problem, in the bot box's words: *a man watching a number
move with no map around it.* This is the map. `/chart` draws candles from
the live bridge with a timeframe selector (1m → 1D) and the horizontal
lines that decide whether you are in trouble or not — current price,
entry, SL, TP1, TP2 — so where price sits relative to the trade is
visible instead of arithmetic.

**Drawn on a plain canvas**, ~120 lines. The V7 plan forbids new
dependencies before Phase 3, and Chart.js (already loaded) cannot draw
candles without its financial plugin. A small renderer we own beats a
charting library we would have to keep.

**The work order's rule, enforced rather than remembered:**
- **A TP is a level, not a forecast.** Nothing is labelled target or
  projection, nothing is ranked by desirability. A vocabulary guard test
  fails the build on forecast phrasing — and it caught the first draft of
  this page, whose own disclaimer read *"nothing here says price will
  reach it"*. True, but that puts forecast vocabulary on the page one
  deleted word away from asserting it. Reworded, not exempted.
- **No ACTION renders at all.** The position-management panel
  (ACTION · WHY · INVALIDATION · NEXT LEVEL) ships whole or not at all,
  because a half-built version breaks "an action never renders without
  its why and its invalidation" on day one. Rendering nothing is the only
  state that cannot violate the rule, and a guard test asserts it —
  verified by planting a `HOLD` in the template and watching it go red.
- **Every line carries provenance** — which signal, system, direction,
  status, grade, R:R, and when it was sent — because a line on a chart
  with no source is an opinion wearing a chart's authority. The brain's
  own reason renders verbatim beside it.
- **Closed signals draw nothing.** Freshness Law: a finished trade's
  lines over live price is the chart describing a position you no longer
  hold.
- A level too far away to draw without squashing the candles is **pinned
  to the edge and named "off-chart ↑/↓"**, never silently dropped.

**A guard narrowed, deliberately, for the second time.** `_levels` reads
the signal mirror, so the chart path can no longer be banned from the
trading models wholesale. The ban is now on WRITES plus any contact with
`Candle` — *tighter* than before on the model that actually matters (the
repainting feed must never reach it) and honest about the one it does
not. Verified by planting a candle write and watching it fail.
366 tests passing (6 new). No migration.


## 4.26 — Yield channel live: the heartbeat path pinned, blind rows upgraded, a real flake found

Both macro legs are flowing — `DXY` and `US10Y` on 15m/1h/4h/1d, newest
bar level with GOLD's. Three things that needed doing before that data is
trustworthy.

**The heartbeat path is now pinned too.** The reporter posts to
`/api/v1/heartbeat/candles`, a different door from the brain webhook the
v4.25 tests covered. It does canonicalize (both routes share
`upsert_candles`) — but the live evidence did **not** show that, contrary
to how it read: the reporter sends the LOGICAL names, and
`canonical_symbol("DXY")` is `"DXY"` whether the suffix stripping runs or
not. Sending `DXY` proves nothing about `DXY_Z6`. Now asserted directly on
that route, which is what decides the September roll if anything ever
posts a raw contract name there.

**Rows measured during the blind period are upgraded, not left wrong.**
The recorder skipped anything already measured — correct in general, but
it meant every row written before the macro feed existed would carry
`UNKNOWN` legs *forever*, sitting next to the backfilled bars that answer
them, dragging `dxy_coverage` / `y10_coverage` down and delaying n≥30 for
no reason. Now: when a stored row has a non-OK macro leg that is **now**
OK, a NEW row is written. The old one is never edited (the immutability
guard would refuse) and never deleted — the read model shows the newest
per (event, asset), marks the earlier one superseded, and counts it once,
because a double-counted event inflating n is precisely what the Evidence
Law exists to stop. Terminates by construction: an upgrade needs a leg to
move non-OK → OK, which can happen at most twice per row.

**A pre-existing flake, found and fixed — and it was mine.** The suite
failed once on `test_stale_bias_never_renders_as_zone`, which has nothing
to do with any of this. Cause: `assert "81" not in page.text` versus the
v4.3 server-anchored clock, which stamps `data-server-ms="<13-digit
epoch>"` into every page. A random 13-digit number contains "81" roughly
one render in ten, so that assertion has been a coin-flip since v4.3.
Fixed with a `page_content()` helper that strips only the clock attribute
— verified narrow (a real "81" is still caught) and green over repeated
runs. Worth recording as the same family as everything else today: it
never errored, it just occasionally said the wrong thing.
360 tests passing (2 new). No migration.


## 4.25 — The roll alias was already here; the feed-death detector was not

The bot box asked for prefix aliasing before switching the macro feeds on:
raw MT5 names arrive as `DXY_U6` / `UST10Y_U6`, the recorder queries `DXY`
/ `US10Y`, and an exact-match alias would silently stop matching in
September when `_U6` becomes `_Z6`. Correct concern — and **this repo
already does it**, from v3.14/v3.15, after the last roll went dark.
`canonical_symbol` strips a CME month suffix and then aliases, so
`UST10Y_U6` → `UST10Y` → `US10Y` and `DXY_U6` → `DXY`.

Rather than build it twice, this release **proves it end to end** and pins
it, because "I read the code and it looks right" is how the varchar bug
survived 269 passing tests:
- Candles posted as `UST10Y_U6` and `DXY_U6` land as `US10Y` and `DXY`,
  and the raw names do **not** also exist as separate rows.
- `DXY_U6` → `DXY_Z6` → `DXY_H7` store as **one continuous series** across
  three contract generations. September costs nothing.
- `UST30Y_U6` → `US30Y`, never `US30`. The 30-year bond and the Dow
  sharing a row would average a bond into an equity index and nothing
  would look wrong. Already guarded in v3.15; now asserted.

**What prefix aliasing does NOT fix, and is new here.** A roll is free
precisely because both contracts land on the same symbol — but a feed that
simply *stops* (reporter dead, or a contract delisted with no successor)
is indistinguishable from a quiet market from the table's side. So
`macro_feed_health` names it: LIVE / STALE / ABSENT / CLOSED, with the
weekend accounted for so a shut market is never reported as a fault. It is
shown on `/event-reaction` and says in plain words that a stale macro leg
is *not* a calm one.

Also recorded from their probe: the v7 bridge had `DXY` mapped to `USDX`,
which that terminal does not list at all — every dollar-index read through
the bridge had been failing invisibly since the map was written. Refusing
to wire the dollar column until it was probed was worth the delay.
358 tests passing (4 new). No migration.


## 4.24 — 📐 Event Reaction recorder: measure the macro channels, don't trade them

Today's gold session (roughly 4356 → 4500 on hawkish FOMC minutes) posed a
question nothing on the platform could answer: was that dollar-driven,
rate-driven, both, or neither? A bot that reads "hawkish" and shorts gold
gets destroyed by exactly that day. But *"news hawkish + price bullish →
freeze shorts"* has **n=1** behind it, and shipping it as a rule would be
trading a story.

So this ships the measurement, and only the measurement. One immutable row
per (event × asset), written after the window closes: where the asset, the
dollar and the 10-year were before, where they were after, which direction
each moved, and which channel explains it — `DOLLAR`, `RATE`,
`DOLLAR+RATE`, or `UNEXPLAINED`.

**Nothing here decides anything**, and that is enforced, not promised: a
guard test greps the recorder's executable source for any decision
vocabulary and fails if one appears. Promotion path unchanged and
unweakened — n ≥ 30, then a validation split, and the rule lives on the
bot box, never here.

- **The yield leg is optional by construction** (the bot box's condition,
  and the right one). If `US10Y` answers it is recorded; if it does not,
  the column is `UNKNOWN`, the row is still written from dollar + asset,
  and the value is **never inferred from the dollar**. Zero dependency,
  zero risk to what is running.
- **A rolled contract is not a calm market.** `UST10Y_U6` is September
  2026; when a dated contract rolls it stops printing bars and *nothing
  errors*, so a dead feed is indistinguishable from a quiet one. A leg
  with no bars in its window is `UNKNOWN` with a roll note — never `FLAT`,
  which would be a lie that then gets averaged into a statistic. Same
  hazard applies to `DXY`. Watch newest-bar age on `/live-bridge`; if a
  macro leg's age stops moving, it has rolled.
- **Honest precision.** T+5 is only measurable if 5m candles are stored.
  With 15m storage the horizons are T+15/30/60 and the row records which
  timeframe it used — claiming T+5 from a 15m bar would be inventing
  precision we do not have.
- **Surprise is the number, not an interpretation.** `HIGHER` / `LOWER` /
  `INLINE` / `UNKNOWN` from actual vs expected. Not "hawkish": whether a
  higher print is hawkish depends on the indicator (higher jobless claims
  are dovish), and that mapping would be a guess wearing a label.
- Direction uses a **0.25 × ATR deadband**, so noise reads `FLAT` instead
  of becoming a direction. No look-ahead (closed bars only, and the row is
  written only after the last horizon plus a settle margin); recorded rows
  are append-only under the same guard as `market_snapshots`; the recorder
  is idempotent. `UNEXPLAINED` deliberately does **not** say
  "geopolitical" — that would name a cause we never observed.
- `/event-reaction` leads with the SAMPLE, not a percentage. At n=3 the
  page says NOT ENOUGH EVIDENCE, because a page that opens with a
  win-rate invites exactly the mistake this table exists to prevent.

**Migration:** one new table, `event_reactions`, created automatically by
`create_all` on restart. No manual SQL, no column changes.
354 tests passing (9 new).


## 4.23 — 🔑 The bridge key provisions itself; nobody types it

User decision, and the right one: *"take key from system automatic. if i
put then always mistake."* A 48-character secret retyped into a production
`.env` fails as a plain 401 that looks exactly like a network fault — and
the person debugging it is the person who mistyped it.

- **`POST /webhooks/brain/bridge-config`** — the bot box provisions
  `{"url", "key", "note"}` over the channel it already uses for candles
  and signals, authenticated with the same `X-Brain-Secret`. Idempotent,
  so it can run on every bot-box deploy without thinking about it.
- Stored **encrypted at rest** (`security.encrypt_secret`, the same
  envelope as MT5 credentials — a test asserts a plaintext canary is not
  in the stored row). Resolution order is **provisioned → env → none**, so
  the running deploy cannot break and a machine can still be brought up
  without the bot box.
- **The key is never shown, returned, logged or rendered.** What both
  sides see is the **fingerprint** — first 8 hex of SHA-256, not
  reversible — which is exactly what answers "are we holding the same
  secret?" when a 401 appears. `/live-bridge` shows the fingerprint, the
  source (bot box / `.env`) and when it was provisioned.
- An **undecryptable** stored key (secret rotated with no
  `BB_OLD_SECRET_KEYS`) degrades to "no key" → UNAUTHORIZED, not a 500 on
  every chart request.

**A guard was narrowed, deliberately, and it is worth saying so.** The
chart router now holds a database session (it reads one config row), so
the "no database on the live path" rule could no longer apply to it
unchanged. Rather than delete the rule, it was split: the whole path still
may not **write** or touch the trading models, and
`app/services/bridge.py` — the module that actually fetches candles — is
held to the stricter original rule of no database surface at all,
asserted by its own test. Credentials are now **injected** into
`fetch_chart_candles`, which is what makes that possible. The weaker rule
on the router is only safe because of the stronger one on the fetcher.
345 tests passing (6 new). No migration — the two settings rows are
created on first provision.


## 4.22 — A rejected bridge key is a state, not a mystery

The bot box issued the key and narrowed the scope it guards: `live=1`
**only**. Their pre-deploy grep found closed-bar `/candles` is read by the
trading bot itself (`bot.py fetch_atr`, live ATR when Pine omits it), by
`analyst_eye` and by their status dashboard — none carrying a key — and
`fetch_atr` fails safe to `None`. Gating closed bars would have changed
how the bot sizes and skips trades, silently, with no error anywhere. That
is the right call and the right kind of caution; it does not touch this
proxy, which always sends `live=1` and always sends the key when set.
- Because of that scope, a `401` on our path can mean exactly one thing,
  and a wrong key is the likeliest failure on first deploy. It now gets
  its own **UNAUTHORIZED** state which says *which* case it is — key not
  set, or set and not accepted — and adds "closed bars are unaffected" so
  nobody debugs the wrong feed. The key is never shown, logged or hinted
  at; a test asserts a real-looking value cannot appear in the message.
- The auth-scope reasoning is written into `docs/OPEN_ITEMS.md` rather
  than left in chat. It is the shape of bug this project keeps meeting:
  a fail-safe default turning a security change into a behaviour change
  that nothing reports.
- `PLAT-SEC-1` extended to name both secrets that have been through a
  chat window (v7 webhook secret, bridge key) with the two-minute
  rotation ceremony for each. Still deferred by explicit user decision
  while everything is DEMO — recorded so it stays a choice.
339 tests passing (1 new). No migration.


## 4.21 — 🔌 Live Bridge: the HTTPS proxy the chart needs, shipped before the chart

The bot box's live candle feed is deployed and answering
(`/candles?symbol=&tf=&n=&live=1`, forming bar last, `forming:true` on the
row and `forming_last`/`closed_only` on the payload). A browser on an
HTTPS dashboard cannot read plain HTTP — the request dies as mixed content
before it leaves the page — so the platform fetches it server-side.

Shipped **transport first, chart later** on purpose. The chart itself, the
NY column and the position-management panel are specified in the bot box's
`TRADE_DESK_LIVE_MGMT_WORK_ORDER.md` rev 2, which now arrives as a
`kind:"doc"` artifact and is readable at `/brain-docs`. Those get built to
the file, not to chat. This also lets the bridge key ship in **one**
Windows ceremony instead of two.

- **`GET /chart/candles.json?symbol=&tf=&n=`** — signed-in proxy to the
  bridge. A dead or stale feed answers **200 with a named state**, because
  "the feed is down" is information the page must show, not an error that
  blanks it; only our own bad input (unknown timeframe, malformed symbol)
  is a 400, refused before the network.
- **`/live-bridge`** — a deliberately plain transport check: state, age of
  the newest bar, round-trip time, bid/ask/spread, and the last 30 raw
  bars exactly as sent. This is the page you open when the chart looks
  wrong, to see whether the fault is the feed or the drawing.
- **Repaint firewall, structural not conventional.** `app/services/bridge.py`
  imports no model and no session, so a forming candle physically cannot
  become a stored row or a statistic; and exactly one module
  (`app/routers/chart.py`) may import it, so there is no second reader of
  a repainting feed. Both are asserted by guard tests, and both guards
  were verified by planting the real bypass and watching them go red — the
  "a test that passes but wouldn't have caught the bug is theatre"
  standard, applied before shipping rather than after.
- **Freshness Law throughout**: NOT_CONFIGURED (no address set, no call
  made), DOWN (unreachable, with the reason), STALE (newest bar older than
  3× the timeframe, floor 180s — data still shown, labelled), UNDATED
  (bars with no usable timestamp stay UNKNOWN rather than being assumed
  fresh), EMPTY, LIVE. The bridge's own repaint flags pass through
  verbatim; nothing here rounds, resamples or gap-fills.
- **Iron Rule 4**: `BB_BRIDGE_KEY` is sent as `X-Bridge-Key` when set and
  scrubbed out of every error string before it can reach a page or a log
  (guarded by test). Rule 1 is untouched — data flows bot box → platform →
  browser and there is no request this proxy can make that touches an
  order.

**Config (no migration):** two new optional settings, both empty by
default, both additive — with no URL set the page says NOT CONFIGURED and
every other page behaves exactly as it does today.
```
BB_BRIDGE_URL=http://<bot-box-host>:5001
BB_BRIDGE_KEY=            # leave empty until the bot box issues one
```
338 tests passing (20 new). No migration.


## 4.20 — 📄 Brain Docs, and the phantom "NONE" market fixed at its cause

Repair confirmed live by the bot box: **closed 202**, cursor untouched.
Two follow-ups from the same relay.
- **`kind:"doc"` artifacts are now readable** at `/brain-docs`. Work
  orders and coordination notes the bot box publishes with `push_doc.py`
  already stored on the generic artifact endpoint (no new auth, no new
  route on the ingest side) — this makes them a page, so a spec never has
  to be pasted into chat again. Each shows its repo, path and commit, so
  what you read is traceable to a file on the bot box. Re-pushing the
  same `doc_id` supersedes rather than duplicating; the older push is
  kept and labelled.
  **Rendered as PLAIN TEXT**: no markdown library (the V7 plan's tooling
  rule forbids new dependencies before Phase 3) and no HTML
  interpretation, so a pushed document cannot inject markup into the
  dashboard. A test posts `<script>` and asserts it renders escaped.
- **The orphan close: their hypothesis was wrong, and the truth was
  worse.** They guessed we *decline* a row with no symbol. We didn't —
  `str(None)` turned it into the literal string **"NONE"**, which is
  exactly the phantom market v4.15 filtered off the v7 desk. That was the
  symptom; this is the cause. A symbol-less row is still **accepted**
  (their sender halts on any non-2xx, so refusing one row would stop a
  whole backfill), stored with an **EMPTY** symbol, and flagged with a
  `symbol_missing` timeline event. The platform never invents a symbol,
  and never disguises absence as a market.
- Fixed a latent fragility the new rows exposed: `test_milestone2` fetched
  `BrainArtifact.first()` with no ordering and had only ever passed by
  luck. It now selects its own artifact by kind.
318 tests passing (5 new). No migration.


## 4.19 — The 27 matched rows the v4.18 repair walked past

The bot box recounted against our database: of 204 journal-closed v7
trades we held 175 closed, **25 approved, 2 rejected**, 2 absent. Their
"live bug" half is already fixed — since v4.18 a close post updates the
matched signal_id's status (pinned by a new live-path test:
approved → closed on the SAME row, no twin, timeline event). The stuck 27
were the residue: rows the backfill **matched** rather than created — raw
overwritten with `status:"closed"`, column untouched — and the v4.18
repair's `status == "pending"` filter only reached rows the backfill
**created**. Too narrow, my error.
- Repair widened with a second rule: **raw "closed" is terminal and
  always wins** over any non-closed column. Nothing else may overwrite a
  non-pending column — a stale raw "pending" must never downgrade an
  "approved" (guarded by test).
- Runs at startup as before, idempotent; each correction is a timeline
  event naming both states ("approved → closed (v4.19 repair…)").
- **No re-send needed** — the cursor stays at 202. A re-send is harmless
  (the live path now upserts status on match) but redundant.
- The **2 absent** journal trades are a bot-side question: they never
  reached this platform under any id.
313 tests passing (2 new). No migration.


## 4.18 — P0: the 202 backfilled v7 trades were stored but their status was silently dropped

The bot box's journal backfill (BOT-P0-1 closed on their side) posted 202
finished trades as `status="closed"` — every one answered 2xx, none
became visible. Their diagnosis said we accepted without storing; half
right. **The rows WERE stored** — `raw_payload` is verbatim (Iron Rule 2)
— but the inline status whitelist did not contain "closed", so the
assignment was silently skipped and the column stayed "pending".
- **"closed" joins the vocabulary** (`KNOWN_SIGNAL_STATUSES`, now a named
  constant instead of an inline tuple).
- **The bug CLASS is fixed, not just the instance:** an unrecognized
  status no longer vanishes. The column keeps a known value, raw_payload
  keeps the sender's word, and a `status_unrecognized` SignalEvent lands
  on the timeline — the next new vocabulary word fails loudly.
- **No re-send needed — the bot's cursor stays at 202.**
  `repair_signal_statuses` (idempotent, startup, v2.4.1 backfill
  precedent) re-reads raw_payload and fixes the column on exactly the
  rows where a now-known status disagrees with it; each correction is
  itself a timeline event. Iron Rule 2 paid for itself: the truth never
  left the database.
311 tests passing (3 new). No migration.


## 4.17 — Setup Edge: v7's conditional performance, rendered without softening

The bot box shipped `setup_edge` inside the nightly evidence report:
per-family conditional performance (session × grade, and whatever other
dimensions it defines) with n, win rate, PF, expectancy R, average win
and loss in R, a `provisional` flag and v7's own verdict per row.
Three rules it asked for, all enforced here — none of them ours to soften:
- **Verdicts and `provisional` render EXACTLY as given.** The platform
  never upgrades a label; UNPROVEN stays UNPROVEN however good the row
  looks. Unknown verdicts still render, in their own words.
- **`coverage_pct` is shown beside every family, with the warning
  attached.** Low coverage means **NOT MEASURED**, not "no edge here" —
  a family covering 18% of trades has said almost nothing, and reading
  that as "nothing works" is the exact wrong conclusion. Under 60% the
  page says so out loud. `hidden_thin`, `truncated`, `proven`, `scored`
  and `uncovered` are all displayed, so a shortened list can never look
  like a complete one.
- **`{"state": "UNAVAILABLE"}` renders as that state**, never as an empty
  table — an empty table reads as "measured, found nothing", which is the
  opposite of what it means. An absent block reads UNKNOWN, not absent.
- The no-recompute guard from v4.16 still holds over the whole service:
  no win rate, PF or expectancy is ever calculated on this side.
308 tests passing (2 new). No migration — it rides the existing evidence
artifact.


## 4.16 — v7's reconciliation and its nightly evidence report, rendered as sent

Two new things the bot box now pushes on the existing contract (same
endpoint, same `X-Brain-Secret`, same one-way direction — no new auth).
- **Account reconciliation**, inside the `v7_heartbeat` artifact. v7
  compares what it believes it holds against what the broker shows and
  labels each market ITSELF: CONSISTENT, MIXED_OWNERSHIP,
  NOT_PLACED_BY_V7, ORPHAN, GHOST, DIRECTION_MISMATCH,
  PROVENANCE_UNKNOWN, EXPLAINED_BY_HISTORY, FLAT. The page renders those
  labels verbatim with v7's own "why", and decides nothing about
  ownership. This answers the two live oddities: **US30** showing a
  REJECT beside two SELLs is MIXED_OWNERSHIP (one position is v7's, one
  is not, and v7 holds at most one per asset class); **SILVER** showing a
  BUY verdict beside a pending SELL LIMIT is NOT_PLACED_BY_V7, provably,
  since v7's bridge sends `TRADE_ACTION_DEAL` only and cannot place a
  pending order.
  **An absent key renders UNKNOWN, never "all clear"** — the bot box asked
  for that explicitly and the Freshness Law requires it: no evidence of a
  problem is not evidence of no problem. An unrecognised label still
  renders, in its own words, rather than vanishing.
- **The nightly evidence report** (`v7_evidence`): per-gate killed /
  resolved / VALIDATE {n, win_rate, pf, expectancy_r} with v7's verdict
  (GOOD GATE / COSTLY GATE / NEUTRAL / UNPROVEN), plus by_session,
  by_symbol, by_grade, by_strategy with their own verdicts and
  PROVISIONAL flags, plus excursions (M1 stop headroom).
- **Displayed exactly as sent.** Every verdict was decided bot-side
  against the VALIDATE half of a 70/30 time split and stays UNPROVEN
  under n=20; the platform neither recomputes nor re-thresholds. A test
  greps the service and fails on `win_rate =`, `pf =`, `expectancy_r =`,
  `sum(` or `/ len(` — recomputing here would create a second, quietly
  different truth about the same trades.
306 tests passing (4 new). No migration: both ride the existing artifact
endpoint.


## 4.15 — the heartbeat was arriving all along; the card was reading the wrong name

The bot box's live emitter went on the wire tonight and the platform log
filled with `POST /webhooks/brain/artifact → 200 OK` — while `/v7` kept
saying "v7 has not posted a heartbeat". Both were true: v7 posts
`kind: "v7_heartbeat"`, and `status()` only read the two kind names v4.14
guessed before the bot-side contract existed. Written from the bot lane
(with the user's explicit request to fix the page platform-side), against
v7's actual emitter source, so the names are read, not guessed.
- **`STATUS_KINDS` now leads with `v7_heartbeat`**; the old guessed names
  stay accepted so nothing already stored goes dark.
- **v7's real field names resolve**: `balance` fills the equity slot when
  `equity` is absent, `bridge_ok` renders OK/DOWN (False must not read
  UNKNOWN), `hard_stopped` is v7's kill switch and outranks PAUSED,
  `total_wins`/`total_losses` compose the record, and the `open_slots`
  per-slot dict is summarized ("1/4 — metals: SILVER BUY #42") instead of
  dumping raw JSON. Renaming and summarizing only — nothing derived.
- **Cadence corrected**: the bot writes locally every 60s but throttles
  the push to one artifact per ~5 min, so LIVE/STALE/DOWN now key off a
  300s beat (STALE at 2 missed, DOWN at 30 min). With the old 60s
  assumption the card would have flapped STALE on a healthy feed.
- **The literal `NONE` market card is gone**: placeholder symbols
  (`NONE`, `UNKNOWN`, empty) are not markets and no longer mint cards.
302 tests passing (2 new — one pins the wire contract from the bot side's
actual emitter, one pins the no-placeholder-cards rule).


## 4.14 — 🤖 v7 Desk on the platform (the page the user asked for three times)

I twice argued this page should wait — the feed is not switched on, the
bot box already serves one, it would render empty. The user asked a third
time. He was right and I was wrong: an empty page that **names the two
env vars needed to fill it** is more useful than no page, and the sidebar
is where he actually works.
- **`/v7` — a read-only mirror of what v7 itself decided.** Per-market
  stance with the gate that stopped each signal, v7's own levels as sent,
  the broker's live orders for that symbol, and the "why v7 did NOT
  trade" gate distribution over 48h.
- **The platform computes nothing here.** A field v7 did not send renders
  **UNKNOWN** — never a substitute. A test greps the service for engine
  calls (`tf_candidate`, `autonomous_candidate`, `build_plan`,
  `scenarios_for`) and order paths; recomputing a v7 level would have to
  break it deliberately. Deliberately NOT blended with the Trade Desk
  lanes: those are our engines competing *against* v7 in a measured
  experiment, and mixing them destroys the comparison.
- **Silence is nameable** (Iron Rule 5 across the boundary): the
  heartbeat resolves LIVE / PAUSED / KILLED / STALE (5 missed beats) /
  DOWN (30 min) / UNKNOWN, and a pause never outranks staleness. "v7 is
  paused" and "v7 is quiet" and "v7 is gone" are three different facts.
- **Empty state teaches**: with no feed the page prints the exact
  `PLATFORM_URL` / `PLATFORM_SECRET` lines to set on the v7 box and
  points at `docs/INTEGRATION_V7.md`, and says outright that empty is the
  honest state, not an error.
- **Bug caught by the full suite, not by the page in isolation:** the
  live-orders block read `t.entry` while the Trade column is
  `entry_price`, so `/v7` threw a **500 the moment the user had an open
  order on a v7 symbol** — precisely when the page matters most. Jinja
  only raises on the branch it reaches, so the page looked perfect until
  a broker order existed. Fixed, and pinned by a test that creates one.
300 tests passing (7 new).


## 4.13 — v7 speaks in word names, and two of them were still unmapped

Caught by reading the user's live V7 Desk screenshot. v7's cards read
**ETHEREUM, BITCOIN, RIPPLE, LITECOIN, USTEC** — word names, not tickers.
- RIPPLE and LITECOIN unmapped **at the bridge** is what the bot box's
  probe had just found: MT5 received the literal string `RIPPLE` and
  rejected it, so **every v7 XRP and LTC order had been dying at the last
  hop, invisibly.** A bad alias looks exactly like a working symbol until
  an order is attempted.
- Those two were already aliased here (v4.12), and `USTEC` since v2.x —
  but **ETHEREUM and BITCOIN were not.** The moment the v7 emitter is
  switched on they would have opened fresh rows and split v7's history
  away from the BTC and ETH the rest of the platform records. Quieter
  than the bridge failure and worse: no rejection, just two truths.
- Recorded in `docs/OPEN_ITEMS.md` from the broker probe: **LINKUSD does
  not exist on this account** (dropped from staging), SOLUSD is whole-lots
  only (`volume_min`/`volume_step` 1.0), ADAUSD has `volume_min` 100.0,
  and SOLUSD's `digits` is still needed — our SOL=3 precision is an
  assumption until it is confirmed.
- The platform `/v7` page is **deliberately not built**: v7 does not post
  here yet, so it would render empty, and the bot box already serves a
  working V7 Desk. The handover doc stays; the entry condition is written
  down.
293 tests passing (1 new).


## 4.12 — Altcoin symbols land clean, and a v7 verdict cannot be filed as v18

Platform half of the bot box's altcoin + v7-status delivery. No schema
change: both new fields ride the verbatim payload (Iron Rule 2).
- **The bot box caught a real trap in our ingest.** `normalize_system`
  collapses anything containing "18" onto the v18 lane, so a v7 verdict
  labelled with the Pine system name it was judging ("BSv18ULTIMATE")
  would have been filed as a **v18 decision** — silently corrupting the
  head-to-head comparison. Their fix: `system:"v7"` on the wire, Pine's
  name carried as `pine_system`. Ours: `Signal.pine_system` surfaces it,
  and a test pins both the hazard and the fix.
- **Altcoin aliases.** XRP and LTC are wired bot-side under the broker's
  WORD names — `RIPPLE`, `LITECOIN` — which would have arrived unmapped
  and opened a second silent row per coin (the v3.13 macro-ticker
  failure). RIPPLE/LITECOIN/SOLANA/CARDANO/CHAINLINK and their `*USD`
  forms now canonicalize; dated contract suffixes still strip first.
- **Altcoin precision.** SOL 3, ADA 5, LINK 3, XRP 5, LTC 2, DOGE 6,
  DOT 3, BNB 2. Too few decimals is a lie: XRP at 2dp shows 0.5412 and
  0.5389 as the same price.
- **BUG my own new test caught: LINK was missing from `CRYPTO_247`**, so
  it would have been treated as a Friday-closed market and a stalled LINK
  feed could never go STALE on a weekend — the exact v4.3 XRP bug, one
  coin later. Added LINK/AVAX/MATIC/TRX/XLM/ATOM/UNI, with a comment that
  any coin enabled bot-side must be added here too.
292 tests passing (4 new).


## 4.11 — The exit gate said 100% while the analysis table read the wrong source

Found by reading the user's live Trade Desk the hour Phase 1's gate was
met. Three fixes, no schema change.
- **P0 — `fill_rate_by_distance` read `decision_records`.** The desk showed
  **412 / 200 resolved trade candidates (100%)** and, directly beneath it,
  INSUFFICIENT DATA on every distance bucket. The gate counts
  `lane_observations`; the table counted ~38 evaluated auto-lane rounds in
  a different table. It now reads the Phase-1 dataset — 412 rows, four
  engines, `entry_dist_atr` on every one. The far-entry question the last
  two advisors argued about is now answerable from our own records.
- **Engines are not pooled silently.** Their horizons differ (scalp 12h →
  swing 120h), so a pooled fill rate mixes protocols exactly as mixed
  prompt versions would. Each bucket reports its engine mix, and callers
  can filter to one engine.
- **Spread coverage was 16 of 2056 rows.** The bias heartbeat posts every
  ~30 minutes while our freshness gate (correctly) rejects a sample older
  than 10 — so the field was structurally almost always UNKNOWN. The
  collector now prefers the **observed bar's own spread** (the bot box
  ships it alongside `/candles`), which is literally the spread at that
  bar, falling back to a fresh heartbeat and then to UNKNOWN.
- **The TRIPLE-CHECK shortlist flags sub-1.0 R:R.** A live grade-A plan
  arrived at 1:0.85 on a list headed "your real-account pending-order
  candidates". The sender's grade never consulted R:R (v4.9), so the page
  does: the ratio turns red with the break-even strike rate it implies.
288 tests passing (1 new, 1 rewritten against the correct source).


## 4.10 — The "one door" guard was theatre against the SDK; now it is not

Applying the bot-box session's standard to our own tests: *a test that
passes but would not have caught the real bug is theatre.* They proved
theirs by reverting the Researcher and watching CI fail. Doing the same
here exposed a hole in ours.
- **The bypass that passed:** `test_there_is_exactly_one_door_to_the_model
  _api` only banned the HOSTNAME. A file using the official SDK —
  `from anthropic import Anthropic; client.messages.create(...)` — never
  contains `api.anthropic.com`. Planted exactly that file in
  `app/services/` and the suite stayed green: an unmetered, uncapped,
  unrecorded money path, invisible to the guard meant to prevent it.
- **Fixed:** the guard now bans the hostname, `import anthropic` /
  `from anthropic`, `messages.create`, and other providers' endpoints —
  anywhere in `app/` except `services/ai_ledger.py`. Docstrings and
  comments are stripped first, so a file that merely *documents* the rule
  is not an offender (the v4.7 `risk_` lesson: a guard with false
  positives is a guard someone deletes).
- **Proof it is not theatre:** a second test plants the SDK bypass in a
  tmp file and asserts the patterns fire, and asserts a documentation-only
  file does not. Manually verified end to end — red with the bypass
  present, green without it.
287 tests passing (2 new).


## 4.9 — Council liveness + what the grade actually considered

Both fields the bot box shipped in response to this platform's review.
No schema change: `brain_status` rides the existing artifact endpoint and
`rr_in_grade` rides the verbatim payload (Iron Rule 2).
- **`services/brain_status.py`** reads the brain's 30-minute
  `brain_status` artifact: `council_paused` plus its real week spend vs
  cap. Three-Lane now shows a banner when the council is PAUSED or its
  status has gone STALE (three missed posts). This closes an Iron Rule 5
  hole across the boundary: a budget-paused council fails CLOSED, which
  produces no signals — indistinguishable from a calm market until now.
  A WAIT because nobody voted is not a WAIT because the setup was poor.
  Every branch of `latest_status` returns the same keys, so a template
  can never silently miss a pause.
- **`Signal.rr_in_grade`** (property over the raw payload): SMART_SCALP
  grades through an R:R veto, PULLBACK and SESSION_CALL grade on HTF
  alignment only. The Pine card now prints **"⚠ grade A reflects HTF
  alignment only — R:R was not consulted"**, and names the sub-1.0 ratio
  when there is one. Unstated stays UNKNOWN — never rendered as `true`.
  This is the display fix for the live US100 grade-A at 1:0.85.
286 tests passing (6 new).


## 4.8 — ✅ SPREAD AT DECISION TIME: the Phase-1 dataset is complete

The bot box now samples the live MT5 tick at decision time and ships
`spread` / `spread_points` / `spread_source` on the bias heartbeat (also
on decision posts and alongside candles). This closes the last ⬜ field of
docs/V7_SELF_DEPENDENCE_PLAN.md §3.
- **`market_bias` gains `spread`, `spread_points`, `spread_source`,
  `spread_at`.** The spread carries its OWN timestamp: it is meaningful
  for minutes, so it may not inherit the bias clock.
- **`collector.current_spread`** gates it by age — `SPREAD_MAX_AGE_MIN`
  = 10. Older than that, or missing, records as **UNKNOWN**. An old
  spread is NOT a tight spread, and the last known value is never carried
  forward (Freshness Law). A heartbeat without a spread leaves it absent,
  never 0.0 — the most dangerous possible rounding, since 0.0 reads as
  "free to trade".
- Every `lane_observations` row now records the spread, whichever entry
  point wrote it (`record_all` resolves once per symbol; a direct
  `observe` looks it up) — the same freshness gate either way.
- The desk header shows the live spread with its age and source, or
  UNKNOWN with the reason. The Phase-1 panel now reports how many rows
  actually carry one instead of declaring the field missing.
- Already shipped here, re-confirmed against the bot box's list:
  staleness from `as_of` (v2.9.2), confidence rendered "—" when absent,
  news ingest updating actual/expected/previous on the hourly re-post
  (v2.9), exact `SC-` id join with price tolerance only for legacy rows
  (v3.7).
280 tests passing (5 new).

MIGRATION (Postgres — run before restart; SQLite/dev auto-creates):
```sql
ALTER TABLE market_bias ADD COLUMN IF NOT EXISTS spread DOUBLE PRECISION;
ALTER TABLE market_bias ADD COLUMN IF NOT EXISTS spread_points DOUBLE PRECISION;
ALTER TABLE market_bias ADD COLUMN IF NOT EXISTS spread_source VARCHAR(32) DEFAULT '';
ALTER TABLE market_bias ADD COLUMN IF NOT EXISTS spread_at TIMESTAMPTZ;
```


## 4.7 — Two honesty fixes found by reading the live page

Both from the user's first working Trade Desk screenshot. Numbers were
correct; the page did not say enough for them to be READ correctly.
- **The level ladder's "In ATR" column now names its timeframe.** A 4h
  level 50.09 points away showed 1.49 ATR while a 15m level 16.74 points
  away showed 2.80 — right (each distance uses its OWN timeframe's ATR,
  as designed) but it reads as broken. Each row now prints `ATR(4h)` /
  `ATR(15m)`, and the header states the rows are not comparable to each
  other. The template brief says the same in words.
- **"news ELEVATED" beside a list of only low-impact events is now
  explained.** `news_risk` is a CALENDAR-WIDE label (next HIGH-impact
  event on any asset); the events the brief cites are the ones
  deterministically mapped to THIS symbol. Both were true and together
  they read as a contradiction. The brief now states the scope of the
  label and the highest impact recorded for the symbol itself.
  `news_risk` semantics are UNCHANGED — it feeds gates, and changing what
  it means is a measured decision, not a display fix.
- Test-guard correction: the "no trading write path" check fired on the
  new `news_risk_scope` key because it banned the bare prefix `risk_`.
  Tightened to the real names (`risk_manager`, `risk_engine`,
  `emergency_stop`, `RiskManager`) — a guard with false positives is a
  guard someone eventually deletes.
275 tests passing (2 new).


## 4.6 — P0 FIX: the brief could never be stored (varchar too small)

The Daily Brief produced nothing for six days for one reason:
`market_briefs.current_scenario` was **varchar(24)** and the engine's most
common value, `"RANGE / WAIT FOR CONFIRMATION"`, is **29 characters**.
Postgres rejected every RANGE insert; v4.4 made the error visible and the
user's screenshot named it exactly.
- Widened `market_briefs.current_scenario` 24 → 48 and
  `market_snapshots.scenario` 32 → 48 (29 fitted, but with no margin).
- **Why no test caught it: SQLite ignores VARCHAR limits.** The dev
  database silently accepted a value production refused. New
  `tests/test_column_widths.py` checks lengths in PYTHON, not in the
  database: every scenario the engine can emit, and every status /
  verdict / lane / outcome vocabulary the code can write, is asserted
  against its declared column width. Verified by reverting the width —
  the test fails on 24 and passes on 48.
- Any new vocabulary must be added to that file; the check is now part of
  the definition of "done" for a status column.
273 tests passing (4 new).

MIGRATION (Postgres — REQUIRED, the brief stays broken without it):
```sql
ALTER TABLE market_briefs   ALTER COLUMN current_scenario TYPE VARCHAR(48);
ALTER TABLE market_snapshots ALTER COLUMN scenario        TYPE VARCHAR(48);
```


## 4.5 — 🧾 AI spend ledger, a hard weekly cap, and model-mix disclosure

Closing the investigation properly: the platform now proves its own share
of any API bill, and cannot exceed a budget the user sets.
- **New table `ai_calls`** — one row per OUTBOUND model call: lane
  (SESSION_ROUND / ANALYST / BRIEF), symbol, model, prompt version,
  status, HTTP status, tokens in/out, duration, estimated cost. Refused
  and failed attempts are recorded too — a lane going quiet is exactly
  when you need the row.
- **`services/ai_ledger.py` is now the ONLY door to the model API.** A
  test asserts `api.anthropic.com` appears in that file and nowhere else,
  so a future lane cannot open an unmetered money path.
- **Hard weekly cap** (`BB_AI_WEEKLY_BUDGET_USD`, default **$10** — user
  decision: "10 dollar week ok because this is demo"). Over the cap the
  call is refused BEFORE the network, a BUDGET_STOPPED row is written,
  and the lane degrades exactly as it does for any AI failure: the brief
  falls back to its template (same prices, same structure, plainer
  words, reason named on the page) and the research round records an
  honest error. **No deterministic feature depends on AI money.**
- **Spend panel** on /three-lane and /research-test: progress bar against
  the cap, per-lane calls and tokens, refused/failed counts. Costs are
  ESTIMATES from configured prices (`BB_AI_PRICE_IN_PER_MTOK` /
  `_OUT_`); the provider console stays the authority — the panel says so.
- **Model-mix disclosure**: `head_to_head` now reports `ai_models` and
  `ai_model_mixed` beside the prompt versions. A cheaper model is a
  DIFFERENT competitor, not more samples of the old one; switching to save
  money can no longer silently pool two arms.
269 tests passing (7 new).

MIGRATION (Postgres — run before restart; SQLite/dev auto-creates):
```sql
CREATE TABLE IF NOT EXISTS ai_calls (
    id SERIAL PRIMARY KEY,
    created_at TIMESTAMPTZ DEFAULT now(),
    lane VARCHAR(24) NOT NULL,
    symbol VARCHAR(32) DEFAULT '',
    model VARCHAR(64) DEFAULT '',
    prompt_version VARCHAR(32) DEFAULT '',
    status VARCHAR(16) DEFAULT 'OK',
    http_status INTEGER,
    error VARCHAR(300) DEFAULT '',
    tokens_in INTEGER DEFAULT 0,
    tokens_out INTEGER DEFAULT 0,
    cache_read INTEGER DEFAULT 0,
    duration_ms INTEGER DEFAULT 0,
    est_cost_usd DOUBLE PRECISION DEFAULT 0,
    price_note VARCHAR(64) DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_ai_calls_created_at ON ai_calls(created_at);
CREATE INDEX IF NOT EXISTS ix_ai_calls_lane ON ai_calls(lane);
CREATE INDEX IF NOT EXISTS ix_ai_calls_model ON ai_calls(model);
CREATE INDEX IF NOT EXISTS ix_ai_calls_status ON ai_calls(status);
```


## 4.4 — Silent failures made visible (the "why did the API bill double" release)

Investigating an unexplained API bill exposed two swallowed exceptions.
Neither was a cost bug — both were HONESTY bugs, and they cost the user
six days of confusion. No schema change, no migration.
- **`POST /desk/brief` caught every exception and redirected as if it had
  worked.** Pressing "Generate / refresh" on a box whose v4.2 migration
  had not been run wrote nothing and said nothing. The reason now travels
  back to the page: "Generation FAILED — nothing was written and no API
  call was billed", the exception text, and a pointer to the version's
  MIGRATION block.
- **The automatic brief writer swallowed per-symbol failures too.**
  `maybe_refresh` now logs them and remembers the last one, so a brief
  that never appears explains itself instead of looking like a feature
  nobody enabled.
- **A failed AI round rendered as the bare word "ERROR".** The stored
  reason (`ai_call.error`) was thrown away by both cards, which reads as
  "we paid and got nothing" — the opposite of the truth, since a failed
  HTTP call is normally not billed. Three-Lane and the SESSION CALL card
  now print the reason, with that cost note.
262 tests passing (3 new).


## 4.3 — 🕐 The desk understands the weekend + a server-anchored clock on every page

User decision: "weekend only show btc, eth, xrp … put digital clock on
every page, this time is big problem for us." No schema change — no
migration needed.
- **BUG FIX: XRPUSD was not in the 24/7 set.** Weekend freshness for XRP
  was measured against Friday 22:00 UTC, so a stalled XRP feed could never
  go STALE on a weekend (Freshness Law violation). New `trades_weekend()`
  matches crypto by prefix (BTC/ETH/XRP/SOL/DOGE/ADA/LTC/BNB/DOT), so
  XRPUSD/BTCUSD/ETHUSD variants are all measured against NOW, always.
- **`market_time.market_status(symbol)`** — is this market able to FILL an
  order right now? Crypto: 24/7. Everything else: the approximate global
  week, Fri 22:00 UTC → Sun 22:00 UTC, disclosed as broker-dependent.
- **Trade Desk weekend truth**: an OPEN/CLOSED badge on the asset header,
  and when closed a banner with the reopen countdown, the warning that a
  pending order cannot fill before reopen (and that weekend news can gap
  price past an entry or stop), plus links to what IS tradeable now —
  the 24/7 symbols, exactly as the user asked.
- **Digital market clock on every dashboard page** (shared base template):
  UTC seconds, local time, current session, weekend notice ("FX · metals ·
  indices CLOSED — crypto only"). Anchored to the SERVER's clock at render
  time and only ticked forward by the browser, so a wrong device clock
  cannot shift market time; a skew above 2 minutes is called out
  ("your device clock differs from the server by Xm") instead of hidden.
- Weekend briefs: `maybe_refresh` now writes the DAILY brief for 24/7
  symbols on weekends (previously the weekend produced nothing); closed
  markets still get no weekend brief — a brief on a market that cannot
  fill an order is an invitation to a mistake.
259 tests passing (7 new).


## 4.2 — 📦 MARKET-STATE MEMORY + the TEMPLATE brief (AI-optional by design)

Two user decisions, one release. Architecture unchanged: no AI decision
path, no connection from the Brief to v7, Brain, Council, RiskManager,
Executor or MT5 — now proven by an audit test that greps the executable
source of both services for those names.

**A. The brief no longer depends on a funded API key.**
User decision, verbatim intent: *"if api dead ... it will look similar. Main
point is not good language. main is price show right place in structure
wise."* `brief.deterministic_narrative()` writes the same brief in fixed
sentences filled from the tables: price and its session, structure per
timeframe, ATR per timeframe, where price sits inside the recorded range
(with both distances in ATR), both scenarios with triggers/targets/
invalidation, the recorded news rows, and the "not a forecast, not an
order" closing. It is held to the SAME grounding rule as the model — a
test verifies its prose against the facts on three instruments. New
column `market_briefs.template_narrative`; `narrative_source` is now
`AI` or `TEMPLATE`. The desk also prints the **level ladder as a table**:
level, type, source timeframe/lookback, distance, distance in ATR.

**B. New table `market_snapshots` — the machine-readable memory.**
Every brief generation now stores the *information state that existed at
that moment*, never the prose: identity + previous_snapshot_id chain,
price with its own timestamp, ATR and structure per timeframe, bias, news
state, data freshness, macro, the full level ladder with per-level
provenance and distances, and the deterministic scenario stored in its own
columns (scenario, bull/bear trigger, targets, invalidation). AI is
recorded only as `ai_model` / `prompt_version` / `ai_validation`
(PASSED/FAILED) — rejected AI text is kept on the brief for audit and is
never evidence.
- **Immutability is enforced, not promised.** A SQLAlchemy `before_update`
  guard in `models/trading.py` raises `SnapshotImmutable` if any
  information-state column of a stored snapshot is edited. The 19:00 row
  that said `news=LOW, scenario=RANGE, price=4390` still says exactly that
  after 20:00 disagrees. A test asserts frozen ∪ outcome == every column,
  so a future column cannot be silently left unprotected.
- **No look-ahead.** Outcome columns are NULL at birth.
  `market_memory.resolve_snapshots` fills them only after the snapshot's
  own observation window (24h) has fully closed, by fixed rules
  (`snapshot-outcome-v1`): first event wins — BULL/BEAR target reached,
  BULL/BEAR trigger filled, NO_MEANINGFUL_MOVE, or WINDOW_EXPIRED_NO_DATA
  — plus MFE/MAE in ATR and time-to-event. No labels, no predictions, no R.
- Desk shows a memory line: snapshots stored / scored / still inside their
  window, recorded states and what followed — counts only, no edge claimed.
- No new dependency. No scikit-learn. No model. Phase 2 will read this
  table; nothing here reads it back into a decision.
252 tests passing (11 new, including audit tests A–E requested by the user:
no trading dependency · reproducibility · AI cannot change facts ·
historical immutability · no look-ahead).

MIGRATION (Postgres — run before restart; SQLite/dev auto-creates):
```sql
ALTER TABLE market_briefs ADD COLUMN IF NOT EXISTS template_narrative TEXT DEFAULT '';

CREATE TABLE IF NOT EXISTS market_snapshots (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(32) NOT NULL,
    timestamp_utc TIMESTAMPTZ DEFAULT now(),
    session VARCHAR(16) DEFAULT '',
    brief_type VARCHAR(16) DEFAULT 'DAILY',
    previous_snapshot_id INTEGER REFERENCES market_snapshots(id),
    brief_id INTEGER REFERENCES market_briefs(id),
    ruleset VARCHAR(24) DEFAULT 'snapshot-v1',
    snapshot_fingerprint VARCHAR(32) DEFAULT '',
    current_price DOUBLE PRECISION,
    price_timestamp TIMESTAMPTZ,
    atr_by_tf JSON DEFAULT '{}',
    structure_15m VARCHAR(16) DEFAULT '',
    structure_1h VARCHAR(16) DEFAULT '',
    structure_4h VARCHAR(16) DEFAULT '',
    bias VARCHAR(16) DEFAULT '',
    news_state VARCHAR(16) DEFAULT '',
    data_freshness VARCHAR(16) DEFAULT '',
    macro JSON DEFAULT '{}',
    news_events JSON DEFAULT '[]',
    levels JSON DEFAULT '[]',
    scenario VARCHAR(32) DEFAULT 'UNKNOWN',
    bullish_trigger DOUBLE PRECISION,
    bearish_trigger DOUBLE PRECISION,
    bullish_targets JSON DEFAULT '[]',
    bearish_targets JSON DEFAULT '[]',
    bullish_invalidation VARCHAR(160) DEFAULT '',
    bearish_invalidation VARCHAR(160) DEFAULT '',
    ai_model VARCHAR(64) DEFAULT '',
    prompt_version VARCHAR(32) DEFAULT '',
    ai_validation VARCHAR(16) DEFAULT 'NOT_CONFIGURED',
    narrative_source VARCHAR(16) DEFAULT 'TEMPLATE',
    observation_h INTEGER DEFAULT 24,
    outcome VARCHAR(32),
    outcome_detail JSON DEFAULT '{}',
    mfe_atr DOUBLE PRECISION,
    mae_atr DOUBLE PRECISION,
    time_to_event_min INTEGER,
    resolved_at TIMESTAMPTZ,
    outcome_ruleset VARCHAR(24) DEFAULT 'snapshot-outcome-v1'
);
CREATE INDEX IF NOT EXISTS ix_market_snapshots_symbol ON market_snapshots(symbol);
CREATE INDEX IF NOT EXISTS ix_market_snapshots_timestamp_utc ON market_snapshots(timestamp_utc);
CREATE INDEX IF NOT EXISTS ix_market_snapshots_brief_type ON market_snapshots(brief_type);
CREATE INDEX IF NOT EXISTS ix_market_snapshots_scenario ON market_snapshots(scenario);
CREATE INDEX IF NOT EXISTS ix_market_snapshots_outcome ON market_snapshots(outcome);
```


## 4.1 — 🧠 DAILY MARKET BRIEF on the Trade Desk (context, never permission)

Pick an asset on /desk and read, directly under it, what the market is
doing and what would change the thesis. Two pipelines, permanently
separate: `MARKET/NEWS DATA -> BRIEF -> human context` beside the
untouched `TRADE DESK -> evidence -> brain/v7 -> executor -> MT5`. The
brief has **no write path** into the trading pipeline — it cannot place,
modify or cancel an order, cannot create a pending order, cannot override
v7, the council or the risk manager, and cannot manufacture a desk level.
A test greps the service for executor/order/gate symbols to keep it so.
- **The scenario is decided by a DETERMINISTIC engine**
  (`services/brief.py: scenarios_for`), never by a model: the nearest
  STORED level above price is the bullish trigger, the nearest below is
  the bearish one, targets are the next stored levels (or ±1 measured ATR
  when none exists — and nothing at all when ATR is unknown). The level
  ladder comes only from values this platform already computed: 15m/1h/4h
  structure highs and lows plus today's session extremes, each carrying
  the timeframe and lookback it came from.
- **AI narrates, and only narrates.** Its prose is verified
  number-by-number against the validated facts and REJECTED wholesale if
  it contains a value the facts do not support; the rejected numbers are
  stored on the row for audit. Prompt version `brief-v1`.
- **No AI is a supported state.** Without a key (or on any API error) the
  page shows the full deterministic brief plus "AI narrative unavailable
  — deterministic brief shown." Nothing that trades depends on the model.
- Freshness Law: a stale snapshot renders **DATA STALE — BRIEF LIMITED**,
  and an empty calendar prints **NEWS DATA UNAVAILABLE** instead of
  invented context. Cited events carry their own time, impact, actual /
  expected / previous.
- **Session updates are a change log**, not three unrelated reports: one
  brief per asset per session block (DAILY at ASIA, then LONDON and NEW
  YORK), each linked to the previous one of the same day with the diffs
  spelled out (scenario flip, trigger moved, price change).
- Every row is reproducible: snapshot fingerprint, facts, levels used,
  news rows cited, model and prompt version all stored. Sweeper hook +
  a manual "Generate / refresh" button on /desk.
241 tests passing (16 new).

MIGRATION (Postgres — run before restart; SQLite/dev auto-creates):
```sql
CREATE TABLE IF NOT EXISTS market_briefs (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(32) NOT NULL,
    kind VARCHAR(16) DEFAULT 'DAILY',
    generated_at TIMESTAMPTZ DEFAULT now(),
    session VARCHAR(16) DEFAULT '',
    snapshot_fingerprint VARCHAR(32) DEFAULT '',
    data_state VARCHAR(16) DEFAULT 'LIVE',
    ai_model VARCHAR(64) DEFAULT '',
    prompt_version VARCHAR(32) DEFAULT '',
    narrative_source VARCHAR(16) DEFAULT 'DETERMINISTIC',
    price DOUBLE PRECISION,
    facts JSON DEFAULT '{}',
    scenarios JSON DEFAULT '{}',
    news JSON DEFAULT '[]',
    current_scenario VARCHAR(24) DEFAULT 'RANGE',
    narrative TEXT DEFAULT '',
    grounding JSON DEFAULT '{}',
    previous_id INTEGER REFERENCES market_briefs(id),
    changed JSON DEFAULT '[]'
);
CREATE INDEX IF NOT EXISTS ix_market_briefs_symbol ON market_briefs(symbol);
CREATE INDEX IF NOT EXISTS ix_market_briefs_kind ON market_briefs(kind);
CREATE INDEX IF NOT EXISTS ix_market_briefs_generated_at ON market_briefs(generated_at);
```


## 4.0 — PHASE 1: the sensor starts writing the memory

First implementation step of docs/V7_SELF_DEPENDENCE_PLAN.md. Collect
only: calculate -> record -> resolve. No learning, no decisions, no
thresholds, nothing executed.
- **New table `lane_observations`** — one IMMUTABLE row per (symbol,
  engine, closed bar) for all four deterministic lanes (auto-v1, scalp-v1,
  session-v1, swing-v1) across every tracked symbol. WAIT rows are
  recorded too, with their reason codes: a dataset of only the setups that
  fired is survivorship bias.
- **`services/collector.py`** — `record_all` (idempotent per bar),
  `resolve_all`, `coverage`, and `resolve_detailed`, which REUSES the
  lab's frozen outcome semantics and only ADDS measurements:
  time-to-fill, MAE/MFE in R, invalidated-before-fill. A test pins it to
  `ai_analyst._resolve` on outcome AND R for every case — if they ever
  disagree the two datasets stop being comparable, so CI fails.
- Horizons are per engine (scalp 12h · auto 24h · session 48h · swing
  120h) because a 4h setup cannot be judged on a 15m clock; declared,
  stamped on every row as `ruleset=lane-resolve-v1`, never silent.
- Context captured at birth: structure, ATR, entry distance in ATR,
  volatility ratio (ATR vs its own 100-bar average, None when history is
  short — never a fabricated 1.0), bias, news, regime, macro, snapshot
  fingerprint. **Spread stays UNKNOWN** on every row until the bot box
  ships it — an open gap the /desk panel states out loud.
- **Phase-1 progress panel on /desk**: per-engine observation counts,
  scored counts, horizons, and the exit gate (200 resolved trade
  candidates) as a progress bar.
- Wired into the sweeper; failures are isolated and logged.
- FINDING kept in code and test: for this engine family the stop sits
  BEYOND the entry, so pre-fill invalidation is structurally unreachable
  and the flag stays False. Documented rather than shipped as decoration.
225 tests passing (9 new).

MIGRATION (Postgres — run before restart; SQLite/dev auto-creates):
```sql
CREATE TABLE IF NOT EXISTS lane_observations (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(32) NOT NULL,
    engine VARCHAR(24) NOT NULL,
    tf VARCHAR(8) NOT NULL,
    lookback INTEGER DEFAULT 0,
    bar_ts TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now(),
    session VARCHAR(16) DEFAULT '',
    decision VARCHAR(8) DEFAULT 'WAIT',
    order_type VARCHAR(16) DEFAULT '',
    entry DOUBLE PRECISION, sl DOUBLE PRECISION,
    tp1 DOUBLE PRECISION, tp2 DOUBLE PRECISION, rr1 DOUBLE PRECISION,
    wait_reasons JSON DEFAULT '[]',
    structure VARCHAR(16) DEFAULT '',
    atr DOUBLE PRECISION, last_close DOUBLE PRECISION,
    entry_dist_atr DOUBLE PRECISION, vol_ratio DOUBLE PRECISION,
    bias VARCHAR(16) DEFAULT '', news VARCHAR(16) DEFAULT '',
    regime VARCHAR(16) DEFAULT '', spread DOUBLE PRECISION,
    score DOUBLE PRECISION, macro JSON DEFAULT '{}',
    snapshot_fingerprint VARCHAR(32) DEFAULT '',
    context JSON DEFAULT '{}',
    ruleset VARCHAR(24) DEFAULT 'lane-resolve-v1',
    outcome VARCHAR(16) DEFAULT 'PENDING',
    outcome_r DOUBLE PRECISION,
    time_to_fill_min INTEGER,
    mae_r DOUBLE PRECISION, mfe_r DOUBLE PRECISION,
    invalidated_before_fill BOOLEAN DEFAULT false,
    evaluated_at TIMESTAMPTZ,
    CONSTRAINT uq_lane_obs_bar UNIQUE (symbol, engine, bar_ts)
);
CREATE INDEX IF NOT EXISTS ix_lane_obs_symbol ON lane_observations(symbol);
CREATE INDEX IF NOT EXISTS ix_lane_obs_engine ON lane_observations(engine);
CREATE INDEX IF NOT EXISTS ix_lane_obs_bar_ts ON lane_observations(bar_ts);
CREATE INDEX IF NOT EXISTS ix_lane_obs_created_at ON lane_observations(created_at);
CREATE INDEX IF NOT EXISTS ix_lane_obs_decision ON lane_observations(decision);
CREATE INDEX IF NOT EXISTS ix_lane_obs_outcome ON lane_observations(outcome);
```


## 3.24 — V7 Self-Dependence master plan (docs only, locked)

User decision: the 1-2 months of deterministic evidence this platform
collects will make v7 self-dependent WITHIN HARD RULES — not "AI decides
everything", never an LLM in the decision path. The full plan is now a
repo document so every future session inherits it verbatim:
**docs/V7_SELF_DEPENDENCE_PLAN.md** (architecture: sensor / memory /
learning / guardian / decision-maker; the dataset field checklist with
today's gaps marked; Phases 1-5 with hard exit gates; standing rules;
platform-vs-bot-box division; tooling policy — no new dependencies before
Phase 3, then scikit-learn inside the Model Lab only). CLAUDE.md carries a
binding pointer. No code changed; 216 tests passing.


## 3.23 — Make the desk hand-checkable (audit response)

An auditor recomputed the BTC card and reported two "mismatches". Both
were verified against the code: the ENGINE was right, the PAGE was
unverifiable. Presentation fixed rather than arithmetic.
- **Distance "mismatch" — not a bug, a display fault.** Each horizon
  measures against ITS OWN timeframe's close and ATR (1h ATR 254.30, 4h
  ATR 534.70 — both provable from the cards: SL is exactly 1 ATR beyond
  entry). The header printed only the 15m ATR (112.46), so a hand check of
  the 1h lane divided by the wrong number and produced 5.40 instead of
  2.91. Now: the header says **ATR(15m)** and every lane prints the exact
  working — `|entry − ref| ÷ ATR(tf) = N` — with the ref price it used.
- **Freshness "LIVE at 387m" — correct, now explained.** STALE_BARS=3 has
  always been the rule: a 15m lane is LIVE under 45m, 1h under 180m, 4h
  under 720m. The check now prints its own tolerance beside the age.
- Auditor's R:R and invalidation verifications both confirmed correct;
  no change needed there.
216 tests passing (2 new) — including one that recomputes every lane's
distance from the published numbers, so an un-checkable card fails CI.


## 3.22 — Wording fix + a regression LOCK on the original numbers

User caught a real bug and raised a fair fear: "I like the old calculation
— will the new work destroy it?"
- **Wording bug fixed**: the WHY block said "LH/LL + SELL — the entry buys
  a pullback". A SELL **sells a bounce**; it does not buy a pullback. The
  sentence is now written in each direction's own words. Text only.
- **Regression lock added** (`test_the_original_auto_v1_maths_is_frozen`):
  SL_ATR == 1.0, MIN_RR == 1.0, entry == the structural level, SL == 1 ATR
  beyond it, TP == the opposite structural level, and R:R is the RAW ratio
  — never adjusted, never capped. Any future change to those four lines
  now fails the suite. Lanes, wording and measurements may be added; the
  numbers he trusts may not move except as a NEW engine version with its
  own record.
- Confirmed for the record: v3.19-v3.21 changed NO arithmetic. The
  intraday lane is still `autonomous_candidate` over the same shared
  snapshot (test-enforced), swing/session/scalp reuse the identical
  formula at other timeframes, and the only edit to autonomous.py was an
  ADDED field (`entry_dist_atr`) that no calculation reads.
214 tests passing (2 new). No schema change.


## 3.21 — Far-entry question: measured, not guessed (advisor triage)

An external suggestion proposed three fixes for the 6.24-ATR GOLD entry.
Triaged one by one; the diagnosis was right, two of the three remedies
would have damaged the evidence layer.
- **ADOPTED (as measurement, not a block).** Every candidate now stores
  `entry_dist_atr` — the distance it was BORN at — and the desk reports
  fill rate + expectancy per distance bucket (≤0.5 / 0.5-1 / 1-1.5 / 1.5-3
  / >3 ATR). Hard-blocking at 1.5 ATR would have deleted the only data
  that could ever justify 1.5 ATR; NO-FILL is already scored honestly, so
  far candidates cost nothing but teach a lot. When the table has a
  sample it will say where the edge dies — as evidence.
- **ADOPTED.** Structural invalidation is now stated per lane: "if a 15m
  candle CLOSES below <SL> before the limit fills, the swing that
  justified this setup is broken — the plan is dead, not waiting."
  Derived from levels already computed; display only, the platform
  cancels nothing (Iron Rule 1).
- **REFUSED: synthetic "adjusted R:R".** Dividing a real ratio by an
  invented distance penalty produces a number that looks like R:R and
  isn't — if the limit fills, the true ratio IS 1:6.78. The honest form
  of that idea is expected value including fill probability, which is
  exactly what the distance table will measure. The inflation is already
  named in words on the card (v3.20).
- **REFUSED: capping the displayed R:R at 1:3.50.** Capping a true number
  is falsifying it.
- **ALREADY STRICTER: minimum sample.** They suggested n>=10; the Evidence
  Law requires n>=20 before PLAUSIBLE and ~100 to judge. Unchanged.
212 tests passing (3 new). No schema change.


## 3.20 — Four horizons on the desk + a WHY block that refuses to flatter

User asked for scalp and session boxes beside intraday and swing, and for
the desk to say WHY a trade is valid. Reviewing the live GOLD output made
the second part the important one: intraday showed R:R 1:6.78 with the
entry 6.24 ATR away — a ratio that is an ARTIFACT of the distance, not a
sign of quality, because the rule puts entry at one end of the range and
TP at the other.
- **One engine, four horizons** (`tf_candidate`): ⚡ Scalp 15m/12-bar ·
  🟩 Intraday 15m/40-bar (unchanged, still composed from the shared
  snapshot) · 🕐 Session 1h/24-bar · 🟪 Swing 4h/40-bar. Identical
  disclosed arithmetic everywhere — a scalp is a NEARER STRUCTURE, never a
  different strategy. (5m bars are not stored, so Scalp reads 15m with a
  short lookback and says so.)
- **WHY block per lane** (`validity`): every condition as an auditable
  check — with the structure · fresh data · news window · validated bias ·
  R:R ("a ratio, NOT evidence of quality") · entry reachable ("a limit
  that never fills is not a trade") · measured history for that exact
  setup class.
- **Locked wording**: the block can never call a trade good. Verdicts are
  CONDITIONS NOT MET / WATCH ONLY / UNPROVEN / PLAUSIBLE — and PLAUSIBLE
  requires n>=20 real scored outcomes for that setup class.
- **Inflated-R:R warning**: a big ratio with a distant entry is named as
  such, in words, on the card.
209 tests passing (2 new). No schema change.


## 3.19 — 🎛️ Trade Desk: ask any asset for its levels, plus a SWING lane

User request: the Bot's levels only appear on scheduled pages and are easy
to miss — "let me pick an asset any time and tell me the nearest entry,
SL, TP, and also a swing trade".
- **New page /desk**: choose ANY tracked symbol (not just the 8-asset core
  universe — OIL and XRPUSD have signals too) and see three horizons side
  by side: 🟦 the validated PRODUCTION plan (the only executable levels),
  🟩 the intraday paper candidate (15m, auto-v1) and 🟪 the new SWING paper
  candidate (4h, swing-v1).
- **swing-v1** (services/desk.py) is auto-v1's arithmetic on the 4h
  series, not a new strategy: HH/HL -> BUY LIMIT at the 40-bar structural
  low, SL exactly 1 ATR beyond, TP at the opposite structural level;
  MIXED structure, stale bars, thin history (<60 closed bars) or R:R < 1
  all return WAIT with explicit reason codes. Closed bars only.
- **"How near is it?"** — every entry carries its distance in ATR, so the
  answer means the same on GOLD and EURUSD: AT ZONE (<=0.25 ATR) / NEAR
  (<=1) / APPROACHING (<=3) / FAR. This is the part that answers "I keep
  missing them".
- The desk composes the SAME DecisionSnapshot the other pages read, so it
  can never be a second opinion about one instant. Both Bot lanes stay
  PAPER: no gate, no order, no READY — the production plan is separate and
  labelled as the only executable one.
207 tests passing (5 new). No schema change.


## 3.18 — Say the time in both clocks, and stamp frozen text

The v3.17 clock panel cleared the server: host 15:05:28 UTC, Google
15:05:29 GMT, newest bar 23m old — the clock is right. The confusion was
presentational, and it had two causes worth removing permanently.
- **A frozen rationale read as a claim about now.** The AI line showed
  only "(blind round, 60m ago)" above text that said "UoM releases in
  59min" — true when recorded, nonsense as a present-tense statement. The
  round now carries its absolute stamp: "recorded 13:05 UTC / 15:05 local
  · 60m ago — text below was true THEN".
- **UTC read as "late" against a local wall clock.** Every stored time is
  UTC; Poland is UTC+2 in summer, so a correct card looked ~2h behind.
  The session cards now state the instant once in BOTH clocks, using the
  viewer's own `user.timezone`. No timezone set ⇒ it says so and points at
  Settings — never a guessed offset.
- New `in_tz` filter and an `utcnow()` template global (so any partial can
  state the instant without every route passing it).
202 tests passing (1 new). No schema change.


## 3.17 — 🕐 Server clock health, checked against the candle feed

Field report: the AI card read "UoM releases in 59min" on a round aged
"1h ago", while that release had happened hours earlier — i.e. the
platform's sense of NOW disagreed with the market's. Every age, session
boundary and "event in N minutes" is measured against `now`, so a wrong
server clock corrupts all of them silently, and nothing on the platform
could show it.
- Data Health gains a **🕐 Server clock** panel: the server's UTC now, the
  newest stored bar, and a verdict measured against that bar. The candle
  feed is an EXTERNAL witness — the reporter stamps bars from the broker's
  clock, so a stored bar can never legitimately sit in our future.
  drift > 20m -> **BEHIND** (loud red: "this server's clock looks BEHIND
  real UTC"); very old newest bar -> FEED BEHIND (not the clock); else OK.
- The panel states the offset once, so UTC-vs-local never has to be
  re-derived: all platform times are UTC; Poland is UTC+2 in summer.
201 tests passing (1 new). No schema change.


## 3.16 — Clock skew is not freshness · OTHER is not a category

Two live findings from Data Health and the Decision Funnel.
- **Heartbeats read "-1m ago" and scored GREEN.** A timestamp in the
  FUTURE is clock skew, and it silently extends liveness: with a reporter
  clock 30 min fast, a DEAD feed would keep scoring green for 30 minutes
  (Iron Rule 5). `fmt_age` now renders "+9m ahead" instead of a negative
  age, the Data Health macro prints "+9m AHEAD", and a skewed heartbeat is
  flagged amber with "⚠ CLOCK SKEW — liveness cannot be trusted until the
  reporter's clock agrees with UTC".
- **OTHER was 67 of 79 rejections (85%)** — a measurement hole presented
  as a category. The funnel now prints the raw reason texts behind OTHER
  WITH counts (top 8, blank reasons included as "(empty reason field)"),
  so the bucket map is extended from evidence and the brain can be asked
  for a structured `rejected_by` on exactly those cases.
200 tests passing (2 new). No schema change.


## 3.15 — Broker T-Note aliases · full candidate id · WAIT explains itself

The PRE-COUNCIL card went live end to end (captured, joined to the council
by the bot's SC- id, rejected by Scout, funnel counting). Three fixes from
the first real screen:
- **US10Y has a source after all.** The broker lists `UST10Y_U6` (US
  T-Note 10YR CFD). Added `UST10Y`/`UST10YR`/`USTNOTE10Y` -> US10Y, and
  `UST30Y`/`UST30YR`/`USTBOND30Y` -> **US30Y** — deliberately its own
  symbol: the 30-year BOND must never share a row with the US30 Dow
  index. Dated suffixes are stripped first (v3.14), so the quarterly roll
  keeps one row.
- **Full candidate id** in the council reason — it read "id SC-BUY-2"
  because the id was truncated to 8 chars mid-token.
- **A WAIT session call now says where every market stopped**: the first
  blocking gate per symbol, counted ("council rejected 5 · plan expired
  2 · no brain signal 1"), from the same gate trace the funnel uses. No
  gate loosened — an unexplained WAIT just looked like a dead page.
198 tests passing (1 new). No schema change.


## 3.14 — Futures rolls keep one macro row; NO SOURCE ≠ STALE

The brain now serves DXY from the broker's DATED contract (DXY_U6). That
name changes at every roll (U6 -> Z6 -> H7), which would have silently
created a new bias row each quarter and left the macro panel dark again.
- `canonical_symbol` strips a trailing CME month+year suffix
  (`_[FGHJKMNQUVXZ]\d{1,2}`) before alias lookup: DXY_U6, DXY_Z6 and
  DXY_H7 all land on DXY; US30_U6 -> US30, USOIL_Z6 -> OIL. Symbols that
  merely contain an underscore are untouched.
- Macro panel now distinguishes **STALE** (a source exists but has not
  recomputed inside the window) from **NO SOURCE** (nothing observes this
  instrument yet) — US10Y/VIX are a missing feed, not a display fault, and
  neither is ever replaced by a guess.
197 tests passing (1 new). No schema change.


## 3.13 — Macro ticker aliases (DXY / US10Y / VIX / OIL)

The macro panel reads exactly DXY, US10Y, OIL and VIX. A bias pushed under
a TradingView/broker alias (TNX, DX1!, USDX, VIX1!, WTI, CL1!, …) created
a row under that raw name, invisible to the panel, which then honestly
reported "no data" while the data existed. Ingest now canonicalizes those
aliases onto the four panel symbols (the "TVC:" style prefix was already
stripped). If the panel still reads "no data" after this, the feed truly
is not being sent — which is the honest reading, not a display fault.
196 tests passing (1 new). No schema change.


## 3.12 — Asset page: legacy arms merge like everywhere else

Live finding on /asset/GOLD: the table header says "🧠 BSv18 + 🤖 BSv7 are
two arms of one Pine signal, shown as one row", yet 08-11 15:47 (v18
approved 6/6) and 08-11 15:45 (v7 rejected) sat in two rows with identical
entry/SL/TP. Cause: the page still used `pair_signals`, which joins ONLY
on pine_signal_id — every row predating that field became "solo".
- /asset now uses the canonical `group_signals` (pine_signal_id first,
  else the deterministic symbol+direction+entry 30-min window join) — the
  same dedup as /trading, /funnel and /grades.
- The join method is disclosed per row: `~` marks a FALLBACK_ID merge and
  `⚡` marks arms that disagreed; the tooltip names the key used.
- Representative row falls back through canonical → v18 → v7, so an
  opportunity made only of third-source rows cannot blank the row.
195 tests passing (1 new). No schema change.


## 3.11 — Ingest the market engine's fields (trend_strength, council_as_of, source)

The brain now recomputes trend from closed-bar UTC candles and ships
`trend_strength`, `council_as_of` and `source: market_engine`. The platform
was dropping all three, which produced a real freshness violation on the
Radar: `confidence` was only overwritten when supplied, so US100 kept
showing an OLD 77 (and US30/USDJPY a bare 0) beside a trend stamped one
minute ago — a stale number displayed as current.
- `market_bias` gains `trend_strength`, `council_as_of`, `source`.
- Ingest stores all three; `confidence` is now overwritten ONLY when the
  sender actually supplies it (it seeds from trend_strength when empty).
- Radar Score prefers `trend_strength` (recomputed at push time, shares
  the row's as_of) and exposes its source in the tooltip.
- The council verdict renders with its OWN age from `council_as_of` — a
  freshly computed trend can never make a 6-day-old veto look new.
194 tests passing (1 new).

MIGRATION (Postgres — run before restart; SQLite/dev auto-creates):
```sql
ALTER TABLE market_bias ADD COLUMN IF NOT EXISTS trend_strength DOUBLE PRECISION;
ALTER TABLE market_bias ADD COLUMN IF NOT EXISTS council_as_of TIMESTAMPTZ;
ALTER TABLE market_bias ADD COLUMN IF NOT EXISTS source VARCHAR(32) DEFAULT '';
```


## 3.10 — Radar: brain bias and live candles are two columns, not one verdict

Live finding: the Asset Map showed a fresh trend for all 8 assets and the
Autonomous Bot was proposing paper setups on GOLD/EURUSD/US30, while the
Radar rendered those same rows as bare "STALE" with no score — because
every Radar column (Trend/Regime/Score/Zone) came from the BRAIN's bias,
which goes STALE after 24 market-clock hours of no re-computation.
- New **Live market** column, sourced from the platform's own stored
  closed candles: LIVE + structure + VWAP distance, or NO DATA with the
  candle age. Independent of the brain entirely.
- The bias column is now labelled **Brain bias** and keeps the Freshness
  Law untouched — a stale bias stays STALE/INVALID, never neutral.
- Rows sort live-candle markets first: a dead feed never outranks a live
  market on a page used to decide where to look.
- Footer states the two sources explicitly and why a STALE-bias row can
  still show a live market.
193 tests passing (1 new). No schema change.


## 3.9 — Blocked brain signals stop vanishing from the Pine lane

Live finding: Telegram showed two v18 signals (BTCUSD SELL grade D,
SILVER BUY grade B) while /three-lane read "PINE: no valid pending-order
candidate". Both statements were true — the Pine lane lists only plans
that carry levels, i.e. the READY branch of build_plan — but the lane
header says "all valid candidates", so a signal stopped by a gate looked
like a signal never sent.
- /three-lane Pine column now lists **brain signals received but NOT a
  candidate**, each with symbol/direction/grade/system/status/age, its
  levels, and the FIRST GATE that stopped it (from planner.gate_trace),
  ending in the resulting plan status.
- No gate loosened, nothing manufactured: a blocked signal is explicitly
  labelled not a plan and never placeable, with a link to the funnel.
192 tests passing (1 new). No schema change.


## 3.8 — The AI lane could not trade: an ambiguous rule, not an opinion

Live finding: 21 recorded rounds, 21 WAITs. The rationales gave it away —
"bias freshness is STALE ... which per rules invalidates trade setup
regardless of structure". The prompt said candle freshness was the hard
block, but the preceding sentence generalised STALE/UNKNOWN freshness to
"INVALID input", so the model applied it to the BIAS stream too. Since the
brain's bias is usually neutral or stale, the lane was structurally unable
to produce a trade — an experiment that cannot act produces no evidence.
- PROMPT_RULES disambiguated: CANDLE freshness is the ONLY automatic
  block; every other stream is an input to weigh. A neutral/null/STALE
  bias means "no validated direction available" — never an automatic
  WAIT, and never a licence to claim a direction it doesn't support.
  WAIT stays first-class and unpenalised ("never trade merely to be
  active"); the fabricated-level guard and blind protocol are unchanged.
  No production gate touched — the AI lane never gated anything.
- `ai_prompt_version` default bumped to **sessioncall-v2**.
- Research integrity: `head_to_head` now reports `ai_prompt_versions` and
  `ai_protocol_mixed`; /three-lane prints the mix and warns MIXED
  PROTOCOLS when rounds span versions. Two protocols are never one sample.
191 tests passing (1 new). No schema change.


## 3.7 — Candidate→council joins on the bot's minted id, not on price

The bot box now mints ONE id per session candidate (SC-BUY-20260814131138)
and sends it as the artifact's pine_signal_id AND the council payload's
signal_id, so the link needs no price heuristic.
- `candidates.join_key()` + `_by_join_key()`: match Signal.signal_id first
  (unique), then the mirrored raw_payload.pine_signal_id. When a candidate
  carries an id the entry-tolerance path is NEVER used — a same-symbol
  decision at a different price can no longer steal it; unanswered ids
  become NO_RESPONSE with the id named in the reason.
- The 0.2% window join stays for pre-deploy rows only.
- Confirmed unchanged and correct for the bot's new bias heartbeat: bias
  ingest canonicalizes broker names (XAUUSD→GOLD, BTCUSD→BTC, USOIL→OIL)
  and dates staleness from `as_of`, so a re-posted 5-day-old bias still
  reads STALE 5d — the heartbeat cannot fake freshness.
190 tests passing (1 new). No schema change.


## 3.6 — 🟪 PRE-COUNCIL candidate: its own card, its own record, measured

Explicit user decision: the pre-council candidate and the production
Session Call are TWO DIFFERENT EVENTS and must both stay visible. Merging
or hiding either destroys the measurements the comparison exists for.
Hierarchy now recorded end to end:
    CANDIDATE -> v18 COUNCIL -> PRODUCTION CALL -> MT5 STATUS -> OUTCOME
- **New table `session_candidates`** (models/trading.py): immutable
  proposal columns (symbol/direction/entry/sl/tp1/rr/note/payload) plus
  council linkage (PENDING/APPROVED/REJECTED/NO_RESPONSE + signal ref +
  reason) and hypothetical outcome (fixed lab rules, R units). Kept
  SEPARATE from Signal on purpose — a candidate is research, never a
  production order, and is never counted as one.
- **services/candidates.py**: `materialize` (idempotent capture from
  BrainArtifact kind session_call/session_candidate, one row per
  artifact), `link_council` (match on symbol+direction+entry within 0.2%
  inside a 3h window; silence becomes NO_RESPONSE, never approval),
  `evaluate` (candidate's OWN levels scored by ai_analyst._resolve — this
  is what answers "would the rejected candidate have worked?"),
  `funnel_stats` (generated/approved/rejected/no-response/awaiting,
  conversion % with Wilson CI, per-class outcomes, Evidence-Law labels),
  `latest_card`, `refresh`. Wired into the sweeper.
- **Separate 📋 SESSION CANDIDATE card** above the 📌 SESSION CALL on
  /planner, /ai-trading and /session — ALWAYS rendered when a candidate
  exists, including when a production call exists. Shows council verdict,
  hypothetical outcome, and the funnel line. Never described as a call.
- v3.5 "⚠ ALREADY IN THE MARKET — do NOT place it again" protection kept
  and covered by test.
189 tests passing (6 new).

MIGRATION (Postgres — run before restart; SQLite/dev auto-creates):
```sql
CREATE TABLE IF NOT EXISTS session_candidates (
    id SERIAL PRIMARY KEY,
    artifact_id INTEGER UNIQUE REFERENCES brain_artifacts(id),
    source VARCHAR(32) DEFAULT 'session_caller',
    created_at TIMESTAMPTZ DEFAULT now(),
    session VARCHAR(16) DEFAULT '',
    symbol VARCHAR(32) NOT NULL,
    direction VARCHAR(8) NOT NULL,
    entry DOUBLE PRECISION, sl DOUBLE PRECISION,
    tp1 DOUBLE PRECISION, rr DOUBLE PRECISION,
    note VARCHAR(500) DEFAULT '',
    payload JSON DEFAULT '{}',
    council_status VARCHAR(16) DEFAULT 'PENDING',
    council_signal_id INTEGER REFERENCES signals(id),
    council_reason VARCHAR(255) DEFAULT '',
    council_at TIMESTAMPTZ,
    outcome VARCHAR(16) DEFAULT 'PENDING',
    outcome_r DOUBLE PRECISION,
    evaluated_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_session_candidates_created_at ON session_candidates(created_at);
CREATE INDEX IF NOT EXISTS ix_session_candidates_symbol ON session_candidates(symbol);
CREATE INDEX IF NOT EXISTS ix_session_candidates_council_status ON session_candidates(council_status);
```


## 3.5 — The SESSION CALL never invites a second order

Live-data finding: the card showed "BTC SELL LIMIT ... TRIGGERED (position
open) — you review, you place", which reads as an instruction to place a
plan that is ALREADY at the broker. Doubling the risk on a misread is a
real-money failure mode, so the card now branches on lifecycle (MT5 truth,
user-scoped since v3.2): triggered/pending shows "⚠ ALREADY IN THE MARKET
— manage it, do NOT place it again", and the footer says already placed
instead of "you review, you place". Display only; no gate, no execution.
183 tests passing (1 new). No schema change.


## 3.4 — A third source keeps its own identity (session_caller)

Found while answering "why doesn't session_caller appear on the app?".
The 🟪 PRE-COUNCIL lane (v3.3) reads BrainArtifact kind=session_call, but
if a session_caller row ever arrived through the SIGNAL mirror instead it
was silently counted as the **v7 arm** — the PLAT-P0-1 bug one layer up.
- `fingerprint.arm_of()` is now the single arm definition: v18/v7 are the
  two Pine arms; any other non-empty label (session_caller) keeps its own
  arm key; empty stays v7 (legacy rows). `opportunity._arm` delegates to
  it, `lane()` displays it.
- `canonical` falls back to a third-source row, so an opportunity made
  only of third-source rows still has a representative (no None crash).
182 tests passing (1 new). No schema change.


## 3.3 — Session Command multi-lane card + ingest idempotency

Built by a parallel session on claude/brother-bot-forensic-audit-pf9jxw,
reviewed and merged (fast-forward) into the deploy branch here.
- **🎯 SESSION COMMAND** block under the classic SESSION CALL card
  (planner + AI Trading): per-symbol Pine → / Bot → / AI → lines from ONE
  snapshot build per symbol; READY / PAPER / RESEARCH / PRE-COUNCIL
  badges; consensus line is disclosure only — no lane votes on another.
- **Ingest idempotency**: a re-delivered signal with the same
  pine_signal_id + arm + symbol within 48h updates the SAME row under its
  first-seen id; the re-delivery is journaled as an append-only
  `duplicate_ingest` SignalEvent. Arms stay separate rows.
- `ds["_plan"]` private full-plan handle for in-process composers —
  added after the fingerprint, excluded from research_view (blind
  protocol intact).
- Acceptance tests Cases A–H (11 tests): Bot candidate while Pine waits,
  disagreement visible, consensus, double-ingest → one row, 24h silence,
  AI confidence changes nothing, news HIGH blocks all lanes, stale data
  blocks all lanes, one-read-per-symbol fingerprint guarantee.
181 tests passing (11 new). No schema change — deploy is git pull +
rebuild only.


## 3.2 — Forensic audit fixes (platform findings, all verified first)

External combined audit (docs/audits/COMBINED_FORENSIC_AUDIT_2026-08-13.md)
found four platform defects sharing one shape: "a correct design with one
line that doesn't match it." Every finding was re-verified against the code
before fixing. No production gate changed, no schema change.
- **PLAT-P0-1 arm labels**: `Signal.system` now normalized at ingest
  (`normalize_system` — "BSv18"/"BSv18ULTIMATE" → "v18"); `opportunity._arm`
  and `fingerprint.lane` are substring-based so historical raw-labelled
  rows land in the right arm too. Before this, EVERY row was labelled v7,
  `disagreement` could never be True and the two-arm comparison was dead.
  raw_payload keeps the verbatim label (append-only).
- **PLAT-P0-2 one snapshot read**: `build_decision_snapshot` computes ONE
  `scanner.build_snapshot` and threads it into both `build_session_view`
  and `build_plan` (new optional `snap` param on both). Previously two
  reads at two instants meant the AI lane and the production plan could
  disagree about last_close/freshness — the exact failure the module's
  docstring calls impossible.
- **PLAT-P0-3 lifecycle scoping**: the plan's MT5 lifecycle match is now
  scoped to the requesting user's accounts (`build_plan(..., user_id=)`)
  and entry-matched within 0.1%. Another tenant's (or any manual) trade on
  the same symbol+direction can no longer mark a plan "PENDING in MT5 ✓".
  Unscoped calls say "MT5 placement unknown (no user scope)" — never claim.
- **PLAT-P1-1 fingerprint inputs**: snapshot fingerprint now covers
  market + news + freshness + **macro + session**; the exclusion set
  (decision/exposure/history/meta.ts) is documented as intentional.
- **PLAT-P1-2 fallback join**: the FALLBACK opportunity join requires real
  entries on BOTH sides — a levels-less signal attaches to its twin ONLY
  via pine_signal_id, never absorbs into any nearby same-direction signal
  (distinct signals can no longer merge and under-count).
- **PLAT-P2-1 NO_DATA**: lab records with a dead candle feed become
  visible `NO_DATA` after 5 days (same GIVE_UP_AFTER rule as outcomes.py)
  instead of silent eternal PENDING; censoring shown as its own row in
  Three-Lane Performance.
170 tests passing (7 new). Deploy: git pull + rebuild, no migration.
Bot-box findings (7 P0s) belong to the brain/v7 repos — relayed, not
fixed here. Interface fix required there: merge the branch that ships
pine_signal_id to main.


## 3.1 — Three-Lane honesty pass + 🏆 TRIPLE-CHECK shortlist

Advisor corrections applied to /three-lane, plus the user-requested
real-account pending-order shortlist. Display + read-model only: no
production logic, no gate, no schema change.
- Wording fixed: Pine is NOT independent of BSv18/BSv7 (it feeds them);
  subtitle now says "No lane votes for another lane".
- **🟢 Live opportunities — by asset**: one card per active symbol with
  Pine/Bot/AI rows (decision, entry, SL, TP1, status) so disagreement
  is visible at a glance; all-quiet assets hidden honestly.
- **Honest ranking**: never R:R alone — the Bot line shows score,
  structure, and the historical setup class ("HH/HL-BUY: n=7 ·
  exp +0.4R · LOW SAMPLE" or "HISTORICAL EDGE: UNKNOWN — n=0").
- **🧪 Head-to-head rounds** table: per evaluated round, each lane's
  generated call → outcome (±R) with chips 🟢 right / 🔴 wrong /
  ⚪ waited / ⚪ no-fill, and "✅ correctly avoided" when a WAIT lane sat
  out a round another lane lost.
- **Decision GENERATED ≠ outcome STATUS**: performance table split into
  "Decisions generated" (rounds / trade calls / WAIT calls over ALL
  recorded rounds) and "Outcomes (evaluated only)". WAIT is a decision,
  not a missing outcome.
- **Evidence ladder** (stats.evidence_status, locked): EARLY EVIDENCE
  (n<100) → NO EDGE DEMONSTRATED → REQUIRES CONFIRMATION (CI wide) →
  PROMISING → ROBUST EDGE. The UI never declares a winner outside it.
- **🏆 TRIPLE-CHECK shortlist**: production READY plans only, with N/3
  agreement label and ⚠ conflict flag. Entry/SL/TP are ALWAYS the
  validated production plan's levels; Bot/AI agreement is recorded
  evidence for the human decision — never a gate, never a vote, never
  an auto-order. Empty state: "Agreement without a READY plan is never
  an order."
163 tests passing (6 new). No schema change — deploy is git pull +
rebuild only.


## 3.0.1 — Canonical SignalOpportunity: one Pine signal counts ONCE

User architecture decision: BSv18 and BSv7 both receive the same Pine
signal — two Signal rows with one pine_signal_id are ONE opportunity
with two bot responses, never two independent research samples. Raw
rows stay append-only and untouched; only the analytical view dedupes.
- services/opportunity.py: deterministic grouping — pine_signal_id is
  the authoritative key; rows without it join via FALLBACK_ID
  (symbol + direction + matching entry within a 30-min window), marked
  as such, never silently merged or silently split. Canonical
  representative = the leveled arm, v18 preferred; production class =
  APPROVED if ANY arm acted; per-arm verdicts + ⚡ disagreement flag
  (v18 approved / v7 rejected — the interesting case) recorded.
- /funnel research lane: counts opportunities (shows "N raw rows → M
  opportunities · K arm disagreements"), per-arm columns, ID-kind
  column; hypothetical stats (WR/PF/net R classes) no longer inflated
  ~2× by twin rows.
- /trading brain-plan cards: ONE card per opportunity with 🧠 v18 / 🤖 v7
  verdict lanes and an ARMS DISAGREE badge.
- /grades: samples per grade counted per opportunity.
- Comparison structure locked: Pine originates → v18/v7 are responses →
  AI is the only genuinely independent lane. Dashboards must never
  present them as three independent traders.
156 tests passing (4 new). No schema change.


## 3.0 — 🎯 Three-Lane Trade Command (/three-lane)

Pine vs Autonomous Bot vs AI — three independent sources competing with
evidence, all reading ONE frozen DecisionSnapshot per asset. Production
unchanged; nothing on this page executes; the user places every order.
- **🟩 Autonomous Bot lane** (services/autonomous.py, engine auto-v1,
  PAPER/RESEARCH ONLY): independently proposes pending-order candidates
  per asset from the snapshot — no Pine signal required. Deterministic
  disclosed rules: structure pullback with-trend (HH/HL → BUY LIMIT at
  recent_low, LH/LL → SELL LIMIT at recent_high), SL 1 ATR beyond, TP at
  the opposite structural level; hard gates kept in full — candles LIVE,
  news != HIGH, no bias conflict, R:R ≥ 1.0; MIXED structure or any gate
  fail = honest WAIT with reason codes. Every number is a snapshot level
  or fixed ATR arithmetic. Uncapped, ranked by tradeability score.
- **🟦 Pine lane**: every currently valid leveled brain candidate (no
  cap, no invention), status READY/WAIT/NO TRADE + lifecycle
  (READY-not-placed / PENDING in MT5 / TRIGGERED) — the plan-vs-MT5
  pipeline per candidate.
- **🟨 AI lane**: latest recorded blind rounds per symbol with grounding
  verdicts and outcomes (stored research truth, never invented at load).
- **📌 Live pending orders — MT5 truth**: heartbeat-reported pending/open
  rows with source attribution (symbol + direction + entry ≤0.1% match;
  unmatched = manual/unmatched).
- **🔎 Agreement table + ⚡ divergence list** (observation, not voting)
  and **📊 Three-Lane Performance**: lane stats (WR+CI, PF, expectancy,
  net R, max DD, n) under the /research-test fixed rules; no winner
  declared under 100 comparable decisions.
- Rounds now record the third lane from the SAME snapshot (run_round →
  auto_call; evaluate_records scores auto_outcome/auto_r with identical
  rules). New nav entry Three-Lane Command.
- 152 tests passing (3 new: protections + no-invention, one-snapshot
  rounds, page render).

MIGRATION (Postgres prod):
```sql
ALTER TABLE decision_records ADD COLUMN IF NOT EXISTS auto_call JSON DEFAULT '{}';
ALTER TABLE decision_records ADD COLUMN IF NOT EXISTS auto_outcome VARCHAR(16) DEFAULT 'PENDING';
ALTER TABLE decision_records ADD COLUMN IF NOT EXISTS auto_r FLOAT;
```


## 2.9.3 — Gate audit: measure before changing (no gate touched)

User-requested over-filtering audit. NO production gate, threshold or
READY rule changed — the entire pre-existing suite passing unmodified is
the proof. Added pure read-models:
- **Full gate trace per asset** (planner.gate_trace, shown on /funnel):
  every production gate evaluated independently in decision order —
  DATA → NEWS → BRAIN_PLAN → APPROVED → LEVELS → PLAN_FRESH →
  BIAS_CONFLICT — with the first block highlighted, so a rejection reads
  "DATA ✓ NEWS ✓ BRAIN rejected(council) ✗ · LEVELS ✓ …", never just
  "NO TRADE".
- **Gate statistics table** (services/gate_audit.py, on /funnel): last
  7 days of RECORDED production decisions (DecisionRecord bot lane,
  sampled every session batch) counted per reason code with %.
- **Research/observation lane**: every leveled brain signal of the
  window — production classification (APPROVED / BRAIN_REJECTED) plus
  its HYPOTHETICAL outcome under the lab's fixed rules (24h horizon,
  pending-order trigger, same-bar SL-first, R units; PENDING before the
  horizon, never guessed). Aggregated per class with net R and
  Evidence-Law labels — "was the gate right?" becomes a number.
  Nothing here feeds, loosens or bypasses production; the AI is never
  executed (disagreements live in /research-test).
- Audit findings recorded in the session log: news gate = 60min
  pre-event window for affected symbols only (intentional, verified);
  SESSION CALL is the planner's plan by object identity (tested since
  v2.7); v2.9 changed no gate — the plan drought traces to brain-side
  signal flow (expired/rejected), measurable on this page now.
149 tests passing (3 new). No schema change.


## 2.9.2 — bias as_of: staleness from decision time, not post time

The bias push now re-posts decisions within 7 days carrying the TRUE
decision timestamp in `as_of`. Ingest previously stamped post time —
which would dress a 5-day-old bias as fresh (Freshness Law violation).
- /webhooks/brain/bias: `updated_at = as_of` when provided (epoch or
  ISO), post-time fallback when absent. Tested: a 5-day as_of renders
  STALE/INVALID through bias_freshness.
- Also test-confirmed (shipped in 2.9): a pre-release calendar row never
  blocks `actual` — the post-release re-post updates it in place.
- (2.9.1: honest note when legacy-format scenario records are hidden.)
146 tests passing (2 new). No schema change.


## 2.9 — News Scenario Planner final architecture + honest confidence

The complete news experiment, per spec — after this, NO more trading
logic is added to this feature; it collects evidence.
- **Two independent dimensions, never conflated**: ECONOMIC RESULT
  (🔥 HOT / ➖ IN-LINE / 💤 SOFT / UNKNOWN — deterministic actual-vs-
  expected parser with disclosed thresholds; missing data stays UNKNOWN)
  vs MARKET REACTION (🟢 UPSIDE / 🔴 DOWNSIDE / 🟡 RANGE-NO ACCEPTANCE —
  observed from candles). A HOT print never implies a direction; the
  system records what the market actually did.
- **EconomicEvent gains expected / previous / actual** (feed-provided;
  the hourly re-post delivers ACTUAL after release and updates in place).
- **Confirmation = first 2 CLOSED 15m bars, close-beyond only** — an
  intrabar wick can never confirm. bar_1/bar_2 results, confirmation
  count, and INVALIDATED on failed acceptance are all recorded.
- **📡 NEWS EVENT STATE card** on the Planner: event, countdown,
  expected/previous/actual, surprise, FROZEN/LIVE levels, live reaction,
  0/2–2/2 confirmation, scenario status, trading status (NO TRADE /
  PLANNER CHECKING / READY — always sourced from the real Planner).
- Scenario cards rebuilt as reaction conditionals (upside/downside/range)
  with frozen triggers/extensions/reference level + invalidation rule;
  records also capture post-event Planner signals and trades for
  research linkage. Records stay immutable; scored once.
- Aggregate: 2-closed-bar confirmed-break follow-through rate with
  Wilson CI + surprise×reaction cross-counts. Pre-v2.9 records remain
  stored for research but no longer render (format changed).
- **Honest confidence display** (bot relay): a never-set confidence
  renders "—" (the brain intentionally sends nothing when no council
  ran) instead of a fake 0% — macro page, dashboard chips, asset header.
- Tests: 144 passing (DoD list covered: frozen levels, level provenance,
  surprise≠reaction, wick-cannot-confirm, closed-bars-only, stale⇒no
  scenario, UNKNOWN stays, INVALIDATED on failed acceptance, no READY
  from this layer, immutability, deterministic levels).

MIGRATION (Postgres prod):
```sql
ALTER TABLE economic_events ADD COLUMN IF NOT EXISTS expected VARCHAR(32);
ALTER TABLE economic_events ADD COLUMN IF NOT EXISTS previous VARCHAR(32);
ALTER TABLE economic_events ADD COLUMN IF NOT EXISTS actual   VARCHAR(32);
```
Bot-side (optional but recommended): include expected/forecast, previous
and actual fields in push_news.py payloads — the platform stores them
and classifies the economic surprise automatically.


## 2.8.2 — Calendar twin events + USOIL alias

From the live Macro & News page: "German 30-y Bond Auction" stored at
both 09:33 and 09:34 — ForexFactory refines times by minutes between
hourly fetches and dedupe was exact-time.
- Ingest: same title within ±30min = the SAME event — the stored time is
  UPDATED, never twinned. Startup backfill sweeps existing twins
  (keeps the newest time, idempotent).
- SYMBOL_ALIASES: USOIL → OIL, so the stray USOIL alert feeds the OIL
  macro row instead of floating as an unmapped asset.
142 tests passing (1 new). No schema change.


## 2.8.1 — News scenarios: pseudo-replication guard

Live CPI day exposed it: three simultaneous prints (CPI m/m + y/y +
core, all 12:30) produced 12 records for 3 assets — the same market
reaction would have been scored four times, inflating n in the
follow-through aggregate (fake sample size = Evidence Law violation).
- Recording now MERGES simultaneous events into one record per asset
  (titles joined: "CPI m/m + CPI y/y + Core CPI m/m").
- Display and aggregation dedupe by (symbol, event_time), so records
  stored before this fix also collapse to one sample per reaction.
141 tests passing (1 new). No schema change.


## 2.8 — 📰 News Scenario Planner (measured experiment, not decoration)

On the Session Trade Planner page, for GOLD / SILVER / US100 only.
- **Conditional, deterministic, freshness-gated**
  (services/news_scenarios.py): for each upcoming HIGH-impact event
  (≤8h) affecting one of the three assets, HOT (≥1.5 ATR) / IN-LINE
  (0.5–1.5 ATR) / SOFT (<0.5 ATR) conditional paths are built from ONE
  DecisionSnapshot — triggers are the stored recent/session structural
  levels, extensions are trigger ± 1.5·ATR. No invented prices; the
  phrasing layer is deterministic (an AI may rephrase but can never add
  a number). Stale data ⇒ no scenarios, no record.
- **Frozen pre-event, scored after** (new table news_scenarios,
  auto-created): each event×asset set is recorded once with its levels,
  ATR and snapshot fingerprint BEFORE the event; after the fixed 2h
  reaction window (8×15m closed bars) fixed rules classify the actual
  reaction, the trigger break side, and whether the break FOLLOWED
  THROUGH to the stored extension. Assumptions frozen at creation —
  never recomputed, never edited.
- **The edge measurement**: the page aggregates "does a confirmed news
  break follow through to +1.5 ATR?" — follow-through rate with Wilson
  CI and Evidence-Law sample labels. The news-plan earns trust from this
  number or it doesn't.
- Phases: PRE-EVENT = scenario only · REACTION = wait for the first 2
  closed bars · POST-EVENT = evaluation. Only the validated Planner
  produces READY — the section states it on every card.
- Recording + scoring run automatically via the sweeper (idempotent).
- Tests: 140 passing (4 new: determinism + level provenance, stale gate,
  phase logic, record-once/score-once with a seeded HOT reaction).
- (2.7.2, same push earlier: scenario ATR wording fix + sweeper-test
  midnight flake fix.)

MIGRATION: new table news_scenarios auto-creates via init_db on startup.


## 2.7.1 — News symbols canonicalized (live-data audit fix)

Found on the live event clock: the calendar feed sends RAW broker names
in affected_symbols ("XAUUSD, USTEC, BTCUSD…") while every per-symbol
filter and the planner NEWS_HIGH gate match canonical names (GOLD,
US100, BTC…). Result: "Upcoming news for BTC: Nothing scheduled" while
BTCUSD sat on tomorrow's HIGH-impact Core CPI row — and the CPI window
would have been invisible to the news gate. Fixed:
- ingest canonicalizes affected_symbols via canonical_symbol();
- startup backfill gains an idempotent normalization sweep repairing
  already-stored events (mapping_note gains "· symbols canonicalized").
Deploy BEFORE the next high-impact event so the gate sees it.
136 tests passing (1 new). No schema change.


## 2.7 — Unified DecisionSnapshot (architecture, no behavior change)

ONE validated truth → ONE decision context → ONE production decision →
complete recorded evidence. No trading-logic change, no new features.
- **services/decision_snapshot.py**: `build_decision_snapshot(db, symbol,
  user_id?)` COMPOSES the existing truth layer (gated scanner snapshot,
  session view, unified FreshnessStatus, live calendar, gated macro
  biases, stats service, planner decision, MT5 exposure) into one
  authoritative object with sections meta / freshness / market / news /
  macro / history / decision / exposure + a facts fingerprint. It never
  recomputes a number that already has a home; `decision` is verbatim
  `planner.build_plan` — the planner remains the only producer of a
  validated executable setup. `history` is evidence only and can never
  gate (rules #6/#10: BSv18 logic untouched).
- **`research_view(ds)`**: the ONLY projection the AI lane may receive —
  strips decision/exposure/history entirely; output shape is identical to
  the previous ai context, so recorded experiments stay comparable.
- **Blind rounds now share one snapshot**: previously Snapshot A and
  Snapshot B were read seconds apart and could disagree about last_close;
  now one DecisionSnapshot is projected two ways, the bot call carries
  its fingerprint, and A/B share the same instant (`ts` equality tested).
- Audit findings recorded: no remaining template-side recalculation of
  decision-critical numbers (locked by a static regression test);
  exchange-clock/history/macro/correlation are context, not gates.
- Tests: 135 passing (7 new in tests/test_decision_snapshot.py: same
  snapshot → same numbers; stale never valid; UNKNOWN stays UNKNOWN;
  hostile AI cannot move the production decision; Session Call is the
  planner dict by identity; template recalculation lock; one-snapshot
  rounds). No schema change.


## 2.6.1 — AI line on the SESSION CALL card + automatic blind rounds

By user request: the SESSION CALL card now shows what the AI said next to
what the bot says — WITHOUT breaking the blind protocol.
- The AI line displays the latest RECORDED blind round of the current
  session (age-labelled, grounding verdict shown). It is a read of stored
  research, never a live AI call at page render, and it explicitly says
  "research opinion only — it never gates the bot call above".
- The card (bot line + AI line) now rides on FOUR pages: Session Planner,
  AI Trading Command, Session Playbook, and — new — Session Command.
- Automatic sampling: the sweeper records one bounded batch of blind
  rounds per session window (up to 3 assets: READY plans first, then top
  tradeability), so the experiment collects evidence on a fixed schedule
  (~9 rounds/weekday) instead of when someone remembers to click. Guarded
  once-per-session; weekends dormant; failures isolated to the AI lane;
  works without an API key (bot lane + context still record, AI lane
  honestly NOT_CONFIGURED).
- Tests: 128 passing (1 new: once-per-session guard + card AI line on
  /planner and /session). No schema change.


## 2.6 — P2 Research Intelligence + blind AI Session Call experiment

The controlled learning system: every Bot decision, every AI decision and
every outcome becomes recorded evidence. NO LIVE EXECUTION CHANGE — the
platform still never trades, and the AI can never execute, gate, override
freshness, or create a READY plan.
- **Signal fingerprints** (services/fingerprint.py, item 8): the bot's new
  `pine_signal_id` (append-only payload field) is the join key for the two
  arms — BSv18 analysis + BSv7 mechanical are PAIRED posts, not
  duplicates. Asset page now renders them as one two-lane row with a
  deterministic 16-hex content fingerprint per decision.
- **Unified FreshnessStatus** (services/freshness.py, item 10): one
  vocabulary — LIVE / STALE / UNKNOWN / INVALID — over the SAME thresholds
  the gates already enforce (no second truth system). Every AI request
  receives these states explicitly; STALE can never be read as neutral.
- **🎓 /grades** (item 9): does A+ > A > B hold? Decided-signal WR with
  Wilson CIs + full stats from linked closed trades per grade; separation
  claimed ONLY on non-overlapping CIs; honest "ladder does NOT hold" and
  INSUFFICIENT states. Never manually calibrated.
- **🧪 /research-test — AI Comparison Lab** (item 12, the core):
  - Blind protocol: Snapshot A (verified market context, NO bot fields)
    → AI Session Call produced from A alone → Snapshot B (production bot
    call) recorded beside it. Stored in the new `decision_records` table,
    IMMUTABLE (tests enforce byte-identical snapshots after evaluation).
  - The AI picks entry/SL/TP **by name from allowed_levels** — it is
    structurally unable to invent a price; an unknown level name or a
    trade on non-LIVE candles is platform-forced to WAIT and recorded as
    a violation.
  - Grounding checker: every AI fact must trace to a context key with a
    matching value — GROUNDED / UNSUPPORTED / FABRICATED per claim,
    loose-number scan of the rationale, grounding % per decision.
  - Outcomes: fixed rules (24h horizon, pending-order trigger,
    conservative same-bar SL-first, R units) applied identically to both
    lanes; PENDING until the horizon passes; no retrospective editing.
  - Head-to-head: WR+CI, PF, expectancy, net R, max DD, agreement/
    disagreement quadrants — and NO winner declared under 100 comparable
    decisions ("EARLY EVIDENCE" phase labels).
- **🧠 /analyst** (item 11): research-only AI page over the verified
  evidence bundle (session edges, event impact, experiment count),
  bundle shown verbatim, AI narrative grounding-checked, honest NOT
  CONFIGURED state without an API key. (Path is /analyst because
  /research is the existing artifacts page.)
- **🔗 /correlation** (item 13): rolling 5d/20d correlation matrices of
  15m returns + biggest 5d-vs-20d regime shifts; every cell carries n,
  ≥30 overlapping bars required, missing symbols excluded not assumed;
  research-only, correlation ≠ causation stated on-page.
- Config: BB_AI_API_KEY / BB_AI_MODEL / BB_AI_PROMPT_VERSION. Without a
  key the AI lanes are inert and honest; the bot side never notices AI
  failures (isolated lane, tested).
- Tests: 127 passing (9 new in tests/test_p2_ai_lab.py covering the
  spec's required list: blindness, stale/unknown preservation, invented
  price rejection, grounding detection, immutability, fixed outcome
  rules, no-tiny-sample winner, fingerprint pairing, freshness states).

MIGRATION: new table `decision_records` is created automatically by
init_db on startup (Postgres + SQLite). No ALTERs needed.


## 2.5 — P1 Intelligence: Playbook, Transitions, Performance Matrix, Event Impact

Built ON TOP of the validated truth layer (candles → freshness gates →
computed levels); nothing rebuilt, nothing invented. Every historical
number carries n; every small sample says so.
- **stats.py** (P1 items 6+7): Wilson 95% CI on win rate, full honest stat
  block (WR+CI, PF, expectancy, avg win/loss, net incl. commission+swap,
  max drawdown, n) with sample verdicts INSUFFICIENT DATA / LOW SAMPLE /
  MODERATE SAMPLE; `fmt_edge` renders the Evidence-Law display format —
  "70% WR · PF 1.32 · exp +X · n=23 · LOW SAMPLE" — WR is never shown
  alone as "edge".
- **📖 /playbook** (items 1+2): per session — live state (DST clocks),
  today's scheduled events (LIVE calendar), computed typical range % from
  10 days of stored candles (labelled "Historical behavior", with
  session-day counts), your real closed-trade edge, deterministic
  warnings (HIGH events / empty calendar / stale symbols / weekend), and
  the SESSION CALL card. Session-transition tables (ASIA→LONDON→NY):
  prev-session H/L/move %, first-hour accept/reject/break of the prev
  range, volatility ratio, events at the hand-over — computed from
  today's closed candles, section appears only after a hand-over exists.
- **📊 /matrix** (item 3): ASSET × SESSION matrix of your closed trades,
  full stat block per cell, LOW SAMPLE labels, honest empty state.
  Session read from the stored trade field, deterministically backfilled
  from open time when the reporter left it blank.
- **📰 /event-impact** (item 5): event-family × asset historical impact
  from stored closed candles ±1h around PAST events, using the
  deterministic news→asset mapping; avg |move|, signed move, vol ratio,
  n + verdict. Deterministic family keys (lowercase, digits stripped).
  With today's short feed history the matrix honestly shows LOW SAMPLE /
  empty — it earns confidence as the hourly feed accumulates.
- **/funnel** (item 4): every reason code now renders its fixed
  human-readable explanation from a code table (never AI-guessed).
- **/session-analysis** (item 6): "Brother Bot edge" upgraded to the full
  closed-trade stat line; signal-outcome WR kept as a labelled secondary.
- Tests: 118 passing (7 new in tests/test_intel_p1.py — unit, empty-data,
  LOW SAMPLE, reproducibility, page integration). No schema change.
P2 (fingerprints, grade calibration, unified FreshnessStatus, AI Research
Analyst, correlation engine) remains open — next milestone.


## 2.4.1 — Freshness Law reaches the display layer (live-data audit fixes)

Root-caused from a live prod screenshot: v18 bias updates stopped ~16 days
ago, and three display paths still showed that stale bias as if valid
(build_snapshot consumers were already gated; these pages read MarketBias
directly).
- **bias_freshness()** extracted in scanner.py as THE gate for any direct
  MarketBias consumer (same market-clock 24h rule build_snapshot uses).
- **Radar / Watchlist / dashboard market rows**: stale bias now renders
  an amber STALE-nd badge — zone STALE (never BUY/SELL ZONE), score/regime
  hidden; conflict ⚠ only computed against FRESH bias (stale market truth
  is UNKNOWN, not disagreement).
- **Asset page** (/asset/GOLD): stale bias ⇒ STALE header badge + explicit
  "Bias INVALID — check the v18 bias push on the bot box" banner; AI
  score / council decision / risk level hidden; macro context (DXY…)
  passes the same gate. Signal tables now use symbol-aware px precision.
- **Dashboard aggregates**: overall "Market truth", bull/bear counts,
  brain confidence and macro chips computed from FRESH biases only, with
  "N stale (excluded)" disclosed on the tile.
- **News backfill at startup** (idempotent): pre-v2.4 calendar events were
  stored with an EMPTY affected_symbols list, so per-symbol panels said
  "Nothing scheduled" while 74 events existed. On boot, rows with
  mapping_note IS NULL get the deterministic mapping with reason
  "backfilled: …". Fixes "Upcoming news for GOLD: Nothing scheduled".
- Scanner page audited: already safe — every displayed value comes from
  gated build_snapshot; MarketBias only supplies the symbol list.
- Tests: 111 passing (2 new). No schema change (2.4's migration covers it).


## 2.4 — P0 hardening: precision truth, SESSION CALL, auditable news mapping

"Extend and harden what is already working" — no architecture change.
- **P0.3 Symbol-aware display precision** (app/services/precision.py):
  ONE decimals table for the whole platform (GOLD 2, SILVER 3, EURUSD 5,
  USDJPY 3, indices 1, BTC 1, ETH 2 …) exposed as the `px` Jinja filter
  and as `px_round` for phrased text. Applied on Planner, AI Trading
  Command, Trading and Session Command. Kills the level-collapse bug:
  Session Command previously magnitude-rounded FX to 2dp, so EURUSD
  1.1043 and 1.1028 both displayed "1.10". Presentation only — raw
  stored values untouched. Tests prove distinct levels never collapse
  and strings paste cleanly into MT5 (no thousands separators).
- **📌 SESSION CALL card** on /planner and /ai-trading: the one-glance
  call (symbol, order type, entry ❌SL ✅TP, R:R, grade, "best of N
  assets scanned", why-line). Rendered ONLY from the #1 READY plan —
  a confirmed brain entry that survived every gate (THE BIG RULE). No
  READY plan ⇒ the card says WAIT out loud; it never invents a level.
- **P0.1 Deterministic news→asset mapping** (app/services/news_map.py):
  fixed currency + title-keyword rules with a recorded reason
  ("currency EUR → EURUSD", "no rule matched — verify manually").
  Applied at /webhooks/brain/news ingest when the feed omits
  affected_symbols; feed-provided lists are marked "from feed". The
  reason is visible on the Session Command event clock (hover the
  symbols column). Ingest now also accepts the {"events": [...]}
  envelope shape — previously such events were silently dropped, which
  violated the Freshness Law (missing news pretending to be low risk).
- **P0.2 No UI-side recalculation**: brain-plan R:R on /trading was
  computed inside the Jinja template; now computed once server-side
  (single calc engine → template only displays).
- **P0.4 Transition tests**: UK DST-change weekend (Fri GMT pre-open
  08:00 UTC vs Mon BST open 07:00 UTC, Sunday CLOSED), Tokyo no-DST
  invariant, holiday events flag thin liquidity on an ACTIVE market
  (a note — never a fake CLOSED state, never stale data).
- Tests: 109 passing (7 new in tests/test_hardening_v24.py).

MIGRATION (Postgres prod):
```sql
ALTER TABLE economic_events ADD COLUMN IF NOT EXISTS mapping_note VARCHAR(255);
```
(SQLite dev/test: auto-created via init_db on fresh DBs; for an existing
dev DB run the same ALTER without IF NOT EXISTS.)


## 2.3 — Live calendar era: exchange clock, Session Analysis, Decision Funnel

The bot box now posts the ForexFactory calendar hourly to
/webhooks/brain/news — NEWS UNKNOWN flips to live risk levels everywhere
automatically (DB-driven, no restart). App-side close-out of the P1 list:
- **Exchange session clock** (app/services/exchange_clock.py): DST-correct
  via zoneinfo (tzdata pinned), per-exchange cash hours (Tokyo/London/NY),
  states PRE-OPEN (2h, "scenarios only — no active-session claim") →
  ACTIVE (elapsed %) → CLOSING → CLOSED (weekend/holiday reasons); holiday
  awareness from live impact="holiday" events. Display clock only —
  research bucketing keeps the fixed UTC partition for reproducibility.
- **📅 /session-analysis**: per session (ASIA/LONDON/NY) — today's
  scheduled events from the LIVE feed, Brother Bot's real historical
  session edge (decided outcomes, Evidence-Law labelled), today's movers,
  exchange clock strip.
- **🔻 /funnel**: Decision Funnel — live planner gates for the 8 markets
  with deterministic reason codes (DATA_STALE / NEWS_HIGH / BIAS_CONFLICT /
  BRAIN_REJECTED / PLAN_EXPIRED / NO_CONFIRMED_PLAN / NO_SETUP / READY) +
  7-day brain rejection breakdown coded from stored reasons
  (NEWS_GATE / STRUCTURE_GATE / RISK_GATE / COUNCIL_THRESHOLD / …).
  "Bro why no signal?" now has a machine answer.
- Audit tests 5+6 locked: DST-correct NY open (13:30 UTC summer / 14:30
  winter), PRE-OPEN state, weekend closure. No schema change.


## 2.2.2 — 🌍 Session Command Center (/session)

Hard data → analysis engine → writing layer (locked rule: the AI phrases
computed numbers, it never invents a level). Per market: session stats
(change, high/low, ATR, VWAP distance), three conditional scenarios
(bull/range/bear) built ONLY from computed levels (recent swing high/low
± ATR) and ONLY on fresh data; measurable TRADEABILITY 0-100 with every
component shown ("Why this score?"); best-3 "where to look — never what
to buy"; avoid list; session state strip with countdown; event clock that
shows ⚠ NEWS UNKNOWN on an empty calendar (Freshness Law); market brief
phrased from facts. No schema change.


## 2.2.1 — Freshness Law (Priority 0 hardening)

New constitutional law (CLAUDE.md): STALE DATA MUST NEVER BECOME A VALID
POSITIVE SIGNAL.
- **Bias freshness gate** at the source (build_snapshot): MarketBias older
  than BIAS_MAX_AGE_H (24 market-clock hours) is treated as ABSENT — trend,
  score, regime, zone all become None/WAIT. Because the gate lives in the
  snapshot, scanner, planner, AI Trading Command and the thesis engine all
  inherit it at once. A 16-day-old "81% bullish" can never gate a trade
  again; snapshot exposes bias_stale_h for honest display.
- **NEWS_MISSING → UNKNOWN, never LOW**: news_risk returns UNKNOWN on an
  empty calendar; per-symbol news inherits UNKNOWN; UNKNOWN fails
  "news ≤ X" scan conditions by default (NEWS_ORDER fallback).
- Planner why-panels disclose "bias STALE (Xh) — NOT used" and
  "news UNKNOWN — feed missing, verify manually".
No schema change. Remaining audit items (freshness engine unification,
decision funnel, signal fingerprints, grade calibration, CI intervals,
plan TTL per TF, exposure aggregation) are the next milestone's backlog.


## 2.2-core — AI Trading Command (/ai-trading)

The daily decision workspace, first in the nav. Session/data/brain/MT5
state bar; best-3 evidence-ranked setups (or the honest "WAIT is the
correct decision"); pending orders and open trades each run through the
THESIS ENGINE: 🟢 HOLD / 🟡 PROTECT / 🟠 REVIEW / 🔴 TREND FLIP with a
written reason. Locked close/flip policy: TREND FLIP → THESIS REVIEW →
HUMAN DECISION; the platform never reverses, closes, or places an order.
Alerts panel for flips + plan conflicts. No schema change. Deferred to
next session (v2.2 full): AI Research Analyst (NL → experiment spec),
research→scanner auto-presets, Telegram session digest.


## 2.1 — Brother Automated Research Engine + Trading pages

- **⚡ /trading** (v2.0.2): pending orders, open positions, brain-plan cards
  from reported MT5 truth + the permanent signal store; heartbeat freshness.
- **🎯 /planner** (v2.0.3): Session Trade Planner. THE BIG RULE in code:
  entry/SL/TP only from a confirmed brain plan (<12h, approved); otherwise
  WAIT / NO TRADE with written reasons. Order type derived (LIMIT/STOP),
  distance in ATR, lifecycle vs real MT5 orders, risk calculator. No
  execution path.
- **🧠 /research-brief** (v2.1): nightly automated discovery loop. Bounded
  predefined sweep (max 3 ready symbols × sessions+exits families) through
  the full honest pipeline in a daemon thread after 02:00 UTC (gated on
  BB_SWEEPER_ENABLED); morning brief: variants tested/rejected, top
  rejection reasons, verdict — NO NEW ROBUST STRATEGY expected and proud.
  Candidates are RESEARCH CANDIDATES: holdout stays a manual one-shot;
  nothing auto-promotes; nothing ever touches v18/v7. Manual admin trigger
  on the page. New table research_briefs (auto-created by init_db).
- MT5 credentials update-in-place; Master Service Map; service audit doc.


## 2.0.1 — Master Service Map (`/admin/services`)

One page for every service across all three boxes — topology read from the
REAL configs (docker-compose.yml, the v7 repo's sniper-bot.service, the VPS
scheduled task), never guessed:
- Contabo platform stack (app/db/redis/caddy/sweeper), Contabo brains
  (sniper-bot.service v7 + platform mirror, v18 council), Windows VPS
  (BrotherBotReporter per MT5 login, NSSM tombstone: "never reinstall —
  Session 0 cannot attach to desktop MT5").
- Live rows reuse Data Health truths (heartbeats, mirrored stream ages on
  the market clock). Anything without a real signal says NOT MONITORED —
  reachable-over-HTTPS is not a health check (Iron Rule 5).
- Ownership column (v7 ONLY / v18 ONLY / platform / shared), dependencies,
  and per-row actions.
- 🔴 Conflicts computed from live data (duplicate MT5-login registrations,
  multi-source candle feeds) — not from assumptions.
- 🟢 Design guarantees: why the classic bot-vs-bot conflicts (shared signal
  tables, double executors, competing risk managers, duplicate schedulers)
  cannot happen in this architecture. No schema change.

## 1.9 → 2.0 — Strategy Factory + Model Lab

Constitutional objective (now in CLAUDE.md, locked): find statistically
robust, reproducible, OUT-OF-SAMPLE edges, with the ability to conclude
that NO ROBUST EDGE EXISTS. Research only — nothing here executes.

### v1.9 Factory foundation + Experiment Matrix (`/factory`)
- `Experiment` model + `app/services/factory.py`. Predefined variant
  families only (declared before looking, hard cap 24): **sessions**
  (7 slices: all / no-weekend / Asia / London / NY / Asia+London /
  weekend-only) and **exits** (3×3 SL×TP ATR grid). Sequential in-process
  queue; every variant gets the full engine-v2 run + walk-forward + Monte
  Carlo on the SEARCH SLICE. Dedup by strategy hash with explicit
  "duplicate" rejection. Matrix report: trades, PF, OOS PF/WR, DD, MC p5,
  score, per-variant rejection reasons.

### v1.9.1 Robustness Engine + final holdout
- Search runs ONLY on the chronologically first 80%; the newest 20% is the
  FINAL HOLDOUT — spent exactly once per experiment ("Spend the holdout
  shot"), never re-arms, pass or fail. A failed holdout kills the champion
  and says so: that is the system working.
- Documented score: `OOS_PF − 0.01·maxDD − 0.005·max(0,100−trades)`; gates
  first (OOS PF ≥ 1.05, ≥30 trades, no overfit flag, MC p5 ≥ −35%).
- Parameter stability on the exit grid: an isolated peak vs neighbors takes
  a −0.15 penalty and is labeled curve-fitting's signature.

### v1.9.2 Strategy Intelligence
- Champion/challenger from passing variants only; "best of N" selection
  bias printed on every report; **NO ROBUST STRATEGY** is a first-class
  verdict with per-variant reasons.

### v1.9.3 Research Intelligence
- Scanner → Factory pipeline: a preset's conditions seed an experiment,
  forward-return outcomes ride along as evidence (button on
  /scanner/outcomes).
- Condition ablation (pre-ML feature importance): champion OOS PF minus
  each-condition-removed OOS PF; ≤0 ⇒ "adds nothing out-of-sample".
- Cross-market survival: champion re-run on the sibling market
  (BTC↔ETH, GOLD↔SILVER, US100↔US30, EURUSD↔USDJPY); collapse ⇒ suspicion.

### v2.0 Model Lab (`/modellab`)
- `MLModel` registry + `app/services/modellab.py`. P(close higher after H
  bars) from point-in-time features (RSI, ATR%, VWAP dist, volume ratio,
  compression, trend, EMA alignment, time-of-day sin/cos).
- Chronological 70/15/15 with an H-bar EMBARGO between slices; TRAIN-only
  standardization; deterministic full-batch logistic regression (no RNG:
  same fingerprint ⇒ identical weights); metrics always next to the base
  rate; calibration as a reliability table; drift as train-σ z-scores;
  dataset fingerprints.
- Research artifacts only: no path from a model to a signal or executor.

### Migration
Two new tables (`experiments`, `ml_models`) — created automatically by
`init_db` on startup; no manual SQL required. Deploy: pull → rebuild →
verify /factory and /modellab render.

## 1.8.5 — Trust pass (engine v2.1.0)

Responds to the first live Data Health review. No schema changes.

- **Heartbeat dedupe by login**: one MT5 login registered by several
  platform accounts (the seed does this for 52901228) renders as ONE
  liveness tile on the freshest heartbeat, with the duplication disclosed —
  a stale duplicate registration is not a dead reporter.
- **Gap classification**: gaps now carry locations (`largest_gaps`, with
  dates and missing-bar counts) and a recent-window count (`gaps_recent`,
  last 1000 bars). Research verdicts gate on RECENT gaps; ancient thin
  broker history (BTC 1d 2011-2014: ~500 "gaps") is disclosed but no longer
  blocks research on clean recent data. Data Health shows "N (M recent)"
  with the largest holes in the tooltip.
- **Gap-aware SL fills (engine 2.1.0)**: a bar that OPENS beyond the stop
  now fills at the open, not the stop price — losses through gaps can exceed
  -1R, as in reality. TP still never credits gap windfalls. This makes
  results slightly WORSE and strictly more honest; re-run strategies to
  compare (old runs keep engine_version 2.0.0 in their reproducibility
  block).
- **Raw-candle cross-check on the trade audit page**: entry re-derived as
  entry-bar open ± friction, exit checked against the exit bar's range (or
  gap open), independently from stored candles. Any ✗ marks the run
  untrusted with instructions to re-run.
- Test-harness fix: `admin_client` now seeds the DB when a module runs
  standalone.

## 1.8.4 — Data Integrity & Research Ready

### 1. Forming-candle bug (CRITICAL, fix deployed first)
MT5's `copy_rates_from_pos(..., start_pos=0, ...)` position 0 is the
**currently forming bar** — the live reporter loop was pushing a partial
candle every cycle. Upserts self-healed history once bars closed, but
research run mid-bar could read partial values (repainting class).
- **Reporter v1.3.0**: always fetches from position 1 — closed bars only,
  guaranteed by position semantics, no clock arithmetic.
- **Platform ingest guard** (kept even after the reporter fix): a candle
  whose close time (`ts + tf`) hasn't passed is refused. Idempotent upsert
  re-accepts the same bar on the next push after it closes.
- **Research filters**: backtester routes and scanner snapshots run
  `closed_only()` (new, in `market_time.py` beside the canonical
  `TF_MINUTES`/`TF_SECONDS`) — even a forming bar planted directly in the
  DB is invisible to research. Tests prove all three layers.
- Existing stored data self-heals: any stored forming bar is overwritten by
  its closed version on the next reporter cycle. No wipe needed.

### 2-4. Data Health: Research Ready, expected-vs-actual, alive-vs-producing
- Every dataset gets a verdict from the SAME validator the backtester runs:
  🟢 READY / 🟡 LIMITED / GAPS / 🔴 NOT READY, with count, coverage, gaps,
  duplicates, invalid OHLC, source(s). Integrity scans the recent 5000 bars
  per feed, cached 10 min.
- Expected vs actual timing: last closed age, "next close in Xm" (or
  "market closed"), ON SCHEDULE / DELAYED / STALE on the market clock
  (weekend-aware). A 2h-old 4h candle no longer looks stale.
- Liveness (MT5 heartbeats per account, brain webhook) shown separately
  from event streams (signal mirror, v18/v7 decisions) with expected
  frequency — alive ≠ producing. Every warning explains why.

### 5. Scanner Outcome Tracking (research evidence, never execution)
- New `app/services/outcomes.py`: forward move at +15m/+1h/+4h/+1d per
  observation, measured after the fact from closed 15m candles; favorable =
  move in the zone's direction; ATR-normalized R when ATR was captured.
  Market-closed horizons use the frozen last close — never interpolated.
  Outcomes are written once, never recomputed. Runs via the sweeper and
  opportunistically on scanner pages.
- `/scanner/outcomes`: aggregates by scan + zone with per-horizon avg and
  win rate; ⚠ LOW SAMPLE below n=20 (Evidence Law), "building" until ~100.
- Scan history shows +1h/+1d outcomes per row.
- Observation snapshots now also store `last_close` and `atr`
  (point-in-time feature rows for the future Model Lab — stored, not
  trained on).

### 6. Trade-by-trade audit
- Engine stamps `signal_ts`/`exit_ts`/`sl`/`tp` on every trade (append-only).
- `/strategy/runs/{id}/trades/{n}`: condition checklist with actual values
  at the signal bar, prices/R/outcome (ambiguous flagged), reproducibility
  block, and the historical candle window with entry/SL/TP lines — located
  by timestamp so later ingests never shift it. Pre-1.8.4 runs say so
  honestly instead of guessing.

### 7. Research leaderboard
- `/research` ranks strategies by robustness: OOS PF, overfit verdict,
  drawdown, MC 5th percentile, trade count — NEVER raw return. Verdicts:
  🟢 ROBUST (OOS PF ≥1.1, ≥100 trades, no overfit) · 🟡 LOW SAMPLE /
  MARGINAL · 🔴 NO OOS / OVERFIT? / NO EDGE, each with its reason.

### Migration (run before restart)
```sql
ALTER TABLE scan_observations ADD COLUMN IF NOT EXISTS outcomes JSON DEFAULT '{}';
ALTER TABLE scan_observations ADD COLUMN IF NOT EXISTS outcome_status VARCHAR(12) DEFAULT 'pending';
CREATE INDEX IF NOT EXISTS ix_scan_observations_outcome_status ON scan_observations (outcome_status);
```
Then on the Windows VPS: re-download the reporter from the platform
(`/downloads/mt5-reporter.py`) and restart the BrotherBotReporter task —
the closed-bars-only fix lives in the agent.

## 1.8.3 — v7 decision stream repair (the "never" fix)

Root cause chain: the v7 telemetry backfill posts to `/webhooks/brain/signal`
with `system: "BSv7"`. Rows replayed against a pre-1.4 build stored Signals
but no DecisionEvents (the stream didn't exist yet), and later replays were
deduped away ("signal exists, status unchanged"). On top of that, the Data
Health tile filtered `system == "v7"` exactly, so even live-mirrored BSv7
decisions could never light it.

- **System normalization at ingest**: `BSv7` → `v7`, `BSv18*` → `v18` on
  `DecisionEvent.system` (both `/brain/signal` and `/brain/decision`), so
  Decision Lab filters and Data Health tiles always match. `Signal.system`
  and raw payloads stay verbatim (append-only contract untouched).
- **Replay repair**: `/brain/signal` now creates the missing DecisionEvent
  when a replayed signal has none — idempotent (a second replay adds
  nothing). Deleting `.backfill_cursor` on the v7 box and re-running
  `backfill_platform.py` now actually repairs the stream.
- **Historical dates kept**: payloads with `backfill: true` + a parseable
  `ts` (epoch or ISO-8601) stamp the DecisionEvent with its real date, so
  the Decision Lab orders history correctly instead of clumping replays at
  import time. `event_time` is now parsed from epoch seconds too.
- **Tolerant Data Health query**: matches legacy `BSv7`/`BSv18` rows written
  before this release.

Migration (data-only, no schema change) — normalize any pre-1.8.3 rows:

```sql
UPDATE decision_events SET system='v7'  WHERE system LIKE '%v7%'  AND system <> 'v7';
UPDATE decision_events SET system='v18' WHERE system LIKE '%18%' AND system <> 'v18';
```

## 1.8.2 — Broker-server-time candle fix

(Shipped in commit 860d17d; recorded here for completeness.)
- MT5 reporter v1.2 auto-detects the broker's UTC offset from fresh tick
  times (override: `BB_BROKER_UTC_OFFSET`) and corrects every candle/deal
  timestamp before pushing.
- Platform rejects future-dated candles (> now + 3 min) at ingest so a
  misconfigured agent can never contaminate the canonical store again.
- Cleanup applied on prod: `DELETE FROM candles;` then full re-backfill.

## 1.8.1 — Quant Lab full spec (engine v2.0.0)

Executes the complete Quant Lab brief: research uses only information
available at the historical candle, and the research-only boundary stays
structural (no execution path exists from the lab).

Data acquisition & integrity
- **Historical candle backfill**: `python mt5_reporter.py backfill` requests
  up to `BB_BACKFILL_BARS` (default 5000, use 10000) per symbol/timeframe
  from MT5 history and pushes in validated, deduplicated batches. Provenance
  recorded per row (`candles.source` = `mt5:<login>` / `brain`) — broker
  feeds are never silently merged.
- **Data integrity report** before every backtest: count, duplicates,
  invalid OHLC, out-of-order bars, gaps (weekend closures excluded for
  non-crypto), date range, status (CLEAN / GAPS DETECTED / ISSUES).
- **Quality tiers** displayed honestly: <200 🔴 INSUFFICIENT · 200+ 🟡
  MINIMUM · 1000+ 🟢 USABLE · 5000+ 🟢 STRONG. The 200 floor stays.

Engine hardening (v2.0.0)
- **Next-candle-open entries** (conservative default): the signal candle's
  close decides, the next candle's open fills. Never same-bar perfect fills.
- **Costs**: spread + slippage worsen the fill price; commission subtracts
  R per trade. No more frictionless-CFD backtests.
- **Ambiguous bars** (SL and TP inside one bar) resolve conservatively as
  losses, counted and labeled — never the favorable outcome.
- ATR at entry stored on each trade; EMA20/50/200 alignment condition added;
  auto-direction rule displayed (HH/HL→Long · LH/LL→Short · MIXED→none).
- **Automatic no-look-ahead audit** on every run (next-bar fills,
  chronology, exit ordering, dataset bounds, pivot confirmation lag); any
  failure ⇒ BACKTEST INVALID, stats suppressed.

Analytics & research honesty
- New stats: avg win/loss R, largest win/loss, win/loss streaks, avg hold,
  Sortino, recovery factor, long/short counts; separate equity and
  **drawdown curves**; monthly table (R, trades, WR); breakdowns by
  direction and structure-derived regime (+ per-bucket PF).
- **Walk-forward 60/20/20** (TRAIN/VALIDATION/OUT-OF-SAMPLE) with a
  prominent ⚠ POSSIBLE OVERFITTING banner (train-vs-OOS PF and WR deltas).
- **Monte Carlo**: p5/p25/median/p75/p95 returns, median/p95/worst max DD,
  losing-streak distribution, risk of ruin (seeded, reproducible).
- **Strategy hash + versioning**: change one condition → new version, never
  an overwrite. **Reproducibility block** on every run: run id, engine
  version, strategy hash, dataset fingerprint, execution assumption, costs.
- **A-vs-B comparison** page (`/strategy/compare`).
- Central market-time module (sessions + weekend staleness in one place,
  `BB_SESSION_SHIFT_HOURS` as the DST adjustment point).

Schema changes (fresh deploys need nothing; existing DBs):
```sql
ALTER TABLE candles ADD COLUMN source VARCHAR(64) DEFAULT '';
ALTER TABLE strategies ADD COLUMN version INTEGER DEFAULT 1;
ALTER TABLE strategies ADD COLUMN hash VARCHAR(16) DEFAULT '';
```

## 1.7.0 / 1.8.0 — Strategy Lab: Builder + Backtester + Walk-forward + Monte Carlo

**Backtest engine** (`app/services/backtest.py`) on REAL ingested candles:
- No lookahead: swing pivots usable only after confirmation (+3 bars);
  indicators computed strictly from data up to the current bar; day-anchored
  VWAP; conservative same-bar rule (SL before TP).
- Honesty: refuses under 200 candles ("insufficient data"); conditions with
  no per-bar history (bias/score/council/news) are reported IGNORED, never
  silently dropped; results under n=20 trades flagged LOW SAMPLE.
- Entries reuse scanner condition schema (structure, session, RSI, VWAP
  distance, volume ratio, compression); direction auto (structure decides)
  or forced; ATR-multiple SL/TP; compounding risk-% sizing.
- Stats: WR, PF, avg/expectancy R, per-trade Sharpe, net return, max DD,
  equity curve, monthly R, session breakdown, trade list.

**Walk-forward** (v1.8): chronological TRAIN(50%) / VALIDATE(25%) /
FORWARD(25%) segments — VALIDATE and FORWARD decide, never TRAIN — with an
overfitting-risk verdict (LOW/MEDIUM/HIGH) and small-segment inconclusive
flags.

**Monte Carlo** (v1.8): seeded (reproducible) resampling of the observed
trade sequence — expected/worst/best return, probability of loss,
P(DD>10%), expected + p95 max DD, risk of ruin. Refuses under 10 trades.

**Strategy Lab UI** (new sidebar group): `/strategy` builder (available-data
panel shows candle counts and refuses thin markets), one click runs
Backtest + Walk-forward + Monte Carlo together, saved strategies with
re-run, `/strategy/runs` comparison table (WR/PF/net/DD/MC-p5/overfit).
Every run stored (`backtest_runs`) for research.

**Constitutional**: strategies are research artifacts — there is NO
deploy-to-execution surface; the brain/harness remains the only live path.

**Scanner fix**: staleness is now market-hours aware — on weekends,
non-crypto symbols measure candle age against Friday 22:00 UTC instead of
the wall clock (BTC/ETH stay strict). No more weekend-wide exclusions.

New tables only (`strategies`, `backtest_runs`) — created automatically.

## 1.6.0 — Scanner Engine + per-bot settings

**Scanner Engine** (`app/services/scanner.py`) — engine first, page second.
Consumes ONLY the canonical data the rest of the platform uses (MarketBias,
Signal, Candle, EconomicEvent); no private calculation path. Constitutional
rules baked in:
- The scanner detects conditions; it NEVER executes (same law as the Radar:
  plans, never shoots). No execution surface exists.
- Stale data never scans silently: symbols whose candle-derived conditions
  can't be trusted (age > 3 bars) are excluded with the reason shown.
- Every result is explainable: per-condition ✓/✗ with the actual value seen.

Engine capabilities:
- Indicators from stored candles: RSI(14), ATR(14), session VWAP + distance
  in ATR, volume-vs-average, compression, HH/HL / LH/LL swing structure.
- Conditions across Market Truth (trend, regime, score, news, session) and
  candle facts (structure, RSI, VWAP distance, volume, compression) plus
  council approvals (Brain Truth, context only).
- Presets: 🔥 Strong Trend, 🎯 Pullback, 🚀 Breakout, 🧠 Brother A+, 🛑 Avoid.

**Scanner page** (`/scanner`, Workspace group): preset chips, custom
condition builder, saved scans (create/run/delete), excluded-symbols banner,
expandable WHY checklist per match, and non-matches with failure reasons.
Every match is stored as a `ScanObservation` (**scan history** at
`/scanner/history`) — the research dataset for "what happened after the
scanner found it?".

**Per-bot settings**: Bot Settings now selects WHICH bot (v18 Brain / v7
Bot) before configuring — one settings row per (user, bot); audit entries
name the bot. Registration/seed provision both.

Schema changes (fresh deploys need nothing; existing DBs):
```sql
ALTER TABLE bot_settings ADD COLUMN bot VARCHAR(8) DEFAULT 'v18';
ALTER TABLE bot_settings DROP CONSTRAINT IF EXISTS bot_settings_user_id_key;
CREATE UNIQUE INDEX uq_bot_settings_user_bot ON bot_settings (user_id, bot);
INSERT INTO bot_settings (user_id, bot)
  SELECT user_id, 'v7' FROM bot_settings WHERE bot = 'v18'
  ON CONFLICT DO NOTHING;
-- new tables (auto-created): saved_scans, scan_observations
```

## 1.5.1 — Truth & Dashboard Integrity

Every dashboard number is now audited against its source of truth, and the
four truths (Market / Brain / Execution / Account) are never mixed.

- **Drawdown bug fixed**: DD was computed on the cumulative-P/L curve from a
  zero baseline, so a $10 swing on an $11.6k account displayed as 89% —
  drawdown is now % of *account equity* (baseline = balance − recorded P/L).
  With no heartbeat baseline the honest answer is N/A, never a scary number.
  Current DD (with account peak) and historical Max DD shown separately.
- **Sample-size honesty**: win rate flags LOW SAMPLE below n=20 (Evidence
  Law); profit factor / expectancy / avg RR show "N/A — need ≥20 trades"
  instead of misleading blanks or ∞.
- **Realized vs floating**: "Today (realized)" + floating + total shown
  explicitly; weekly/monthly labeled realized.
- **Four-truths header** on Overview: Market truth (bull/neutral/bear counts
  + bias data age), Brain truth (latest decision + council + age +
  CURRENT/HISTORICAL), Execution truth (positions, MT5 online, latency,
  heartbeat age), Account truth (equity, realized, floating, current DD).
- **Radar redesign**: Zone (market state) / Decision (signal lifecycle) /
  Age / Position are separate columns — the radar plans, never shoots. A ⚠
  marks fresh decisions that conflict with the current zone (exposed, not
  reconciled). Bias rows show data age.
- **Signal lifecycle**: CANDIDATE → ACTIVE → EXECUTED → CLOSED, or
  REJECTED / EXPIRED (approved >12h without execution displays as expired).
- **Decision-vs-market banner** on asset pages when the latest council
  decision doesn't match the current bias.
- **Account selector** on Overview: per-account or all-accounts view of
  portfolio, stats, and trades.
- **Data freshness**: bias age, heartbeat age, and CURRENT/HISTORICAL badges
  throughout. Timestamps labeled UTC.

No schema changes.

## 1.4.0 — Milestone 2: brain data integration

The data layer under the workstation shell. One-way remains constitutional:
brains → platform mirror; platform → brains NEVER.

- **Unified decision stream** (`DecisionEvent`): normalized columns for
  querying (system, symbol, status, reason, session, regime, score, gates),
  raw payloads verbatim (append-only). v18 signal-mirror decisions join the
  stream automatically; v7 posts to the new `/webhooks/brain/decision`
  (single or batch; symbol aliases XAUUSD→GOLD etc. normalized on ingest).
- **Decision Lab** (`/decision-lab`): every accept/reject/block with
  expandable gate breakdowns, status counts, top rejection reasons, and
  filters (system, status, symbol, session) — answers "why didn't Brother
  Bot trade here?".
- **Research artifacts**: `/webhooks/brain/artifact` ingests scorecards /
  edge reports / backtests verbatim; browsable under `/research`.
- **Market data ingestion**: `Candle` store (unique symbol/tf/ts, idempotent
  upsert) fed by `/webhooks/brain/candles` (brain secret) or
  `/api/v1/heartbeat/candles` (reporter agent, write-scoped key). MT5
  reporter v1.1 pushes real terminal OHLC with `BB_PUSH_CANDLES=1` +
  `BB_CANDLE_SYMBOLS`. Asset pages render a candle chart from ingested data
  only — hidden until real data exists (no fake charts).
- **Data health** (`/admin/data`): per-feed candle freshness, last-seen ages
  for the v18 mirror, both decision streams and brain webhooks.
- **Strict API-key scopes**: read-only keys can no longer call heartbeat
  endpoints (403); write scope covers the owner's own heartbeats only. No
  key can create/modify signals, settings, risk or other users — those
  surfaces don't exist under key auth (brain ingest is secret-gated).
- Trade reports normalize broker symbols to canonical names on ingest.
- `docs/INTEGRATION_V7.md`: the exact v7 patch (mirror at the reject choke
  point + executed opens), env vars, and a telemetry.jsonl backfill script.

Schema additions (new tables only — created automatically by create_all):
`decision_events`, `candles`, `brain_artifacts`. No column changes.

## 1.3.0 — Trader workstation redesign

The trader-facing app is redesigned from a CMS layout into a quantitative
trading workstation (product philosophy inspired by modern quant platforms;
no third-party branding/UI/code). All existing modules preserved and
re-homed; /admin unchanged and separate. No schema changes.

- **New grouped sidebar IA**: Workspace / AI & Quant / Signals / Execution /
  Portfolio / Account / Settings.
- **Overview command center** (`/dashboard`): session + macro chips top bar
  (DXY, US10Y, OIL, VIX, equity), Market Radar table, Brother AI Brain card
  (overall bias, latest council vote, confidence, main news risk), portfolio,
  open positions, equity curve, notifications.
- **Market Radar** (`/radar`) + **Watchlist** (`/watchlist`): all/enabled
  markets ranked by AI score with trend, regime, council decision, latest
  signal and zone state. Radar states are zones, never entries.
- **Asset analysis** (`/asset/{symbol}`): score gauge, regime, council
  decision, per-member Brother Brain votes, reason + market structure,
  recent signals, macro context, open positions, symbol-filtered news.
- **Macro & News** (`/macro`): macro bias grid, macro alignment gauge,
  economic calendar with countdowns, HIGH/ELEVATED news-risk banner.
- **AI Council** (`/council`): approval stats, per-member approval rates,
  recent decisions with reasons; thresholds mirrored from AI settings.
- **Signal Performance Lab** (`/signal-analytics`): win rate / avg RR
  breakdowns by grade, symbol, direction and system with filters.
- **Trading Calendar** (`/calendar`): month P/L grid, per-day drill-down.
- **Risk Center** (`/risk`): live gauges — daily loss vs limit, drawdown,
  exposure lots, consecutive losses — plus NORMAL/STOPPED status.
- **Onboarding** (`/welcome`): 6-step checklist (MT5 → markets → risk →
  Telegram → demo → live); new users land here until MT5 is connected.
- Seed: operator executor accounts (52901228 v18, 52834417 v7) registered
  under the admin user so reporter heartbeats with an admin API key land.

## Unreleased — Pine v18.9 drop (docs/asset only; no platform code, no schema change)

## Unreleased — Pine v18.10 correctness release (docs/asset only)

## Unreleased — Pine v18.11 execution integrity release (docs/asset only)

## Unreleased — Pine v18.12 full backlog release (docs/asset only)

- Every queued item built: UNKNOWN-symbol hard block, DST-aware sessions
  (default ON, legacy UTC behind toggle), DXY squelch true 1m aggregation via
  security_lower_tf, HH/HL/LH/LL structure state machine (DARK — dashboard +
  appended `struct` field; FEATURE_STRUCT_GATE=false until validated), and
  entry_dist_atr payload evidence + optional max-distance veto (default OFF).
  pine_ver → "18.12"; all payload changes append-only.

- Review round 2 triaged: pullback FREEZE-ON-ARM (re-arm-every-bar verified —
  expiry never aged a live setup, entry/SL/TP drifted), honest pullback grade
  (A only with full HTF align), per-direction signal IDs, explicit news-policy
  input (default OFF = documented v18.5 behaviour). Per EXPLICIT USER DECISION
  Pine no longer blocks signals on quota/daily-PnL — the council/bot is the
  single risk authority; trades_today APPENDED to payloads. Refused with
  arithmetic: pullback RR gate (would delete 100% of a validated engine) and
  v6_spread payload rename (append-only contract). pine_ver → "18.11".

- Triaged the 07-30 external deep review (20 findings): 12 verified-real items
  shipped (confirmed HTF engine via [1]+lookahead_on tuples, DXY-squelch clock +
  placement, display/strategy decouple, pullback invalid-order + whitelist +
  squelch gates, honest daily-loss row, CHoCH rebuilt from proven-dead code,
  active-OB scoring, oil macro de-inflation, session-range freeze, truthful
  alert texts and labels). Reviewer errors documented (no lots field in payload;
  pullback RR is the validated config). Strategy redesigns queued for harness.
  pine_ver → "18.10"; payload fields unchanged. See pine/V18.10_RELEASE_NOTES.md.

- Added `pine/` with the TradingView indicator `BrotherSniperULTIMATE_v18_FINAL_v6.pine`
  updated to v18.9: SPEC Section-A fixes (A1 var-once tables, A2 non-repainting
  NWOG/Midnight capture, A3 extend.right, A4 symbol-detection audit/dedup,
  A5 confirmed-bar latch) plus token-diet removals. Payload contract untouched
  except `pine_ver` → "18.9" (`payload_schema` stays 2).
- `pine/PINE_v18.9_SPEC.md` (with implementation status) and
  `pine/V18.9_RELEASE_NOTES.md` (token ledger + deploy ceremony).
- `pine/V18.10_PLAN.md`: diagnosis of the SCALP-vs-Manual direction conflict,
  gate-chain sleep math, first-move gap, and pending-source display lie, with
  a staged v18.10 plan (display truth → settings → harness → platform).
- P1 display-truth batch folded into the same deploy (Manual Monitor trend-aware
  ties + ⚠CTR tag after the live "SELL 4035→4108" report, per-side Level-src
  labels, ATR distances, dead-arm blanking, forming-range state) plus new
  `pine/BrotherSniper_AssetPulse_v1.pine` — separate session best-asset panel.
- Adversarial review round folded in: `nyCloseY` repaint fix (reuses `dClose2`),
  confirmed-gated FIRED cells (panel + dashboard BOT rows), A2 timeframe
  coverage caveat documented.
- No migration needed; the platform's signal mirror is unaffected (APPEND-only
  contract preserved).

## 1.2.0 — Email-first verification & account recovery

Registration no longer depends on SMS. Email is the primary identity and
verification channel; phone is optional and SMS activates only when a
provider (Twilio) is configured.

- New mailer service (`app/services/mailer.py`): providers `console` (dev),
  `smtp` (any relay), `brevo` (HTTP API, free tier ~300 mails/day).
- Registration: email required, verification code sent by email; phone-only
  registration still possible and verifies by SMS when configured.
- Login accepts **email or phone** in one field; unverified users are routed
  back through verification automatically.
- Account recovery (`/forgot`): emailed code → new password; completing an
  email recovery also marks the address verified.
- Changing the profile email resets verification and re-sends a code;
  duplicate emails rejected.
- Seed users now have emails: `admin@example.com`, `demo@example.com`
  (log in with email or phone).

Schema changes vs 1.1.0 (SQL for existing DBs; fresh deploys need nothing):
```sql
ALTER TABLE otp_codes RENAME COLUMN phone TO destination;
ALTER TABLE otp_codes ALTER COLUMN destination TYPE VARCHAR(255);
ALTER TABLE users ALTER COLUMN phone DROP NOT NULL;
CREATE UNIQUE INDEX ix_users_email ON users (email);
```

## 1.1.0 — Hardening & enterprise pass

Security
- Sliding-window rate limits + 15-min lockout on login, OTP send, register,
  forgot-password (`app/services/ratelimit.py`; Redis-ready interface).
- CSRF origin-check middleware for browser form posts; security headers
  (HSTS in production, nosniff, frame-deny).
- Secret rotation: `BB_OLD_SECRET_KEYS` fallback for sessions and encrypted
  MT5 credentials.

Features
- **Broker Executor Monitor**: MT5/EA versions, trade latency, execution
  queue length, symbol sync, auto-reconnect, last ok/failed order (+reason)
  on the VPS page; reported via `POST /api/v1/heartbeat/vps` and
  `/heartbeat/trade`.
- **AI Decision Replay**: per-signal timeline (original alert verbatim →
  council decision incl. macro/truth-layer → status changes → MT5 execution
  with latency → Telegram fan-out → outcome) on the signal detail page.
- **Background sweeper** (every 60s): bot-offline notifications on stale
  heartbeats, automatic emergency stop on daily-loss/consecutive-loss
  breaches, subscription expiry reminders + wallet auto-renew with downgrade.
- **Finance**: VAT-aware invoices with printable page (browser → PDF),
  payment-provider slots (Stripe/PayPal/Przelewy24 appear when configured),
  provider-aware deposits.
- **Monitoring**: `/metrics` (Prometheus), `/readyz` (DB probe), optional
  Sentry via `BB_SENTRY_DSN`.

Ops
- Dockerfile, docker-compose (app+Postgres+Redis+Caddy auto-HTTPS),
  nightly backup script with retention, GitHub Actions CI,
  `docs/DEPLOYMENT.md` runbook.

Schema changes vs 1.0.0 (SQL for existing DBs; fresh deploys need nothing):
```sql
ALTER TABLE mt5_accounts ADD COLUMN offline_notified BOOLEAN DEFAULT FALSE;
ALTER TABLE vps_status ADD COLUMN mt5_version VARCHAR(32) DEFAULT '';
ALTER TABLE vps_status ADD COLUMN ea_version VARCHAR(32) DEFAULT '';
ALTER TABLE vps_status ADD COLUMN trade_latency_ms FLOAT DEFAULT 0;
ALTER TABLE vps_status ADD COLUMN queue_length INTEGER DEFAULT 0;
ALTER TABLE vps_status ADD COLUMN symbols_synced BOOLEAN DEFAULT FALSE;
ALTER TABLE vps_status ADD COLUMN auto_reconnect BOOLEAN DEFAULT TRUE;
ALTER TABLE vps_status ADD COLUMN last_order_ok_at TIMESTAMPTZ;
ALTER TABLE vps_status ADD COLUMN last_order_fail_at TIMESTAMPTZ;
ALTER TABLE vps_status ADD COLUMN last_order_fail_reason VARCHAR(255) DEFAULT '';
ALTER TABLE invoices ADD COLUMN vat_rate FLOAT DEFAULT 0;
-- new table: signal_events (created automatically by create_all)
```

## 1.0.0 — Initial platform

Full multi-tenant SaaS: public site, phone+OTP auth with TOTP 2FA, one-page
dashboard, MT5/Telegram/SMS management, bot settings, symbols, risk manager
with emergency stop, copier, VPS monitor, signals/journal/analytics,
subscriptions/wallet/affiliate, support, downloads, API keys, audit logs,
admin + super-admin panels, REST API v1, read-only brain signal mirror.
