# Fragment for docs/CHANGELOG.md — integrity (branch `wt-integrity`, built 3 Dec 2026, NOT on the box)

Answers the integrity findings of the 2026-12-03 (00:10 UTC) entry of OPEN_ITEMS. **Nothing here deletes, moves or
rewrites an existing row by itself**: every tool is a dry run until `--apply --yes --actor … --expect N
--backup-file …`; nothing runs at start-up or in the sweeper. No model gained a column or an index.

## What changed

- **DB-07, a login on two account rows.**
  - `services/account_resolve.py` is the one place a reported `account_login` becomes a row
    (`/api/v1/heartbeat/account`, `/api/v1/heartbeat/trade`; both used `.first()` with no order). Rule
    `account-resolve-v1`: the server the report names if a row carries it, then the newest heartbeat (never-heard
    last), then status active, then the lowest id. When more than one row matched: a warning on every call and ONE
    audit row a day (`mt5_login_ambiguous`, actor `system`).
  - `/mt5/add` refuses a second registration of the same (server, login) by the same user ("NOT ADDED — …"),
    audited. Server compared without letter case and outer blanks; both are now stored trimmed. The same login
    under ANOTHER user is not refused; the audit row of the add says so. **Production's double is of that kind**
    (row 4 is user 4, row 5 is user 14, OPEN_ITEMS F1), so this guard alone would not have stopped it.
  - `scripts/dedupe_account_twins.py` (new): per doubled (server, login) it prints every row, the LIVE row, each
    ticket stored under both, which copy would be archived and which are LEFT with the reason, and the open /
    pending rows on the row that is not live. An apply archives only copies under a non-live row whose ticket the
    live row also holds, and only when the kept row loses nothing. No account row is touched; no trade is
    re-pointed. Undo: `scripts.quarantine_seed --restore BATCH`.
- **`event_reactions`.** More than one row per (event, asset, ruleset) is BY DESIGN when a leg became measurable
  later. The fault is the same measurement twice. The recorder now asks the table (not its pass-start snapshot)
  before it writes, and an asset named twice in one event's list is one row. `scripts/dedupe_reaction_twins.py`
  (new) archives a row only when every recorded field equals the row written before it for its key.
  **No unique index on (event_id, asset, ruleset) is offered: it would forbid the superseding row.**
- **`economic_events`.** `/webhooks/brain/news` stored one event twice when a batch carried it twice (the session
  does not autoflush); it flushes per event now. When several rows of a title are within 30 minutes it takes the
  row AT that time, else the first stored — it was the database's choice and could retime a neighbour onto an
  occupied minute.
- **`decision_events`.** `/webhooks/brain/decision` stored an identity once per repeat INSIDE one batch (same
  cause). Fixed. `scripts/dedupe_decision_twins.py` now prints how many twin rows it does NOT cover (rows with no
  identity that share signal_ref, status and event_time).
- **trades.** `services/link_guard.py`: a trade is never linked to a signal of another instrument, on canonical
  names (XAUUSD is GOLD), at both doors (the shipped mapping and a `signal_id` in the report). Refused once on
  that signal's timeline (`attribution_refused`). A signal stored with a blank symbol cannot be compared and is
  not refused. Existing links are not rewritten; `scripts/integrity_report.py` (new, read-only) lists them.
- **signals.** `services/signal_integrity.py`: read-time `integrity_flags` (FUTURE_DATED, SENDER_CLOCK_SKEW,
  STOP_WRONG_SIDE, BLANK_SYMBOL, BLANK_DIRECTION) — derived, never stored, never a reason to refuse a payload.
  `/api/v1/signals` carries the key (append-only). A fire time AHEAD of the platform clock now counts age from
  receipt in `brain_view._plan`, `brain_view._other_plans` and `alignment` ("validated plan"): a plan heard 30 h
  ago with a stamp two hours ahead read "VALID · approved -2.0h ago", counted. It is the v5.124 rule of
  `market_facts.signal_fact`, shared; no threshold moved.
- **`audit_logs`.** The ORM refuses to edit or delete an audit row (`AuditImmutable`).
  `user_admin.delete_user` still clears `user_id` and prefixes the detail on a deleted user's rows: one Core UPDATE
  statement, which mapper events do not see. Reported, not changed.
- **`scripts/integrity_readonly.sql`** (24 result sets + per-label rows, SELECT only, run read-only on PostgreSQL
  16): Q11d knows `closed`; Q11e no longer counts the `mt5` and `NQ-EA` senders (Q11k lists every label); Q03i is
  INFO and Q03i2 counts exact copies; Q03j2 splits decision twins by identity; Q01b shows the optional indexes;
  Q18a-e count candle rows that break the OHLC / grid rules, all time (no constraint is added).

## MIGRATION NOTE

**No ALTER is needed for this release**: no table gained a column, and `create_all` creates nothing new.
Three unique indexes exist ONLY as the last, explicit step of a tool. Each is refused while a row would violate
it and is never created at start-up. In order, after a fresh `scripts/backup.sh`:

1. `uq_mt5_account_user_server_login` — `CREATE UNIQUE INDEX IF NOT EXISTS uq_mt5_account_user_server_login ON
   mt5_accounts (user_id, lower(trim(server)), login)`.
   Dry: `cd /srv/brotherbot && docker compose exec -T app python -m scripts.dedupe_account_twins --create-index user`
2. `uq_mt5_account_server_login` (platform-wide) — `… ON mt5_accounts (lower(trim(server)), login)`. **Refused
   today** while rows 4 and 5 both exist; which row should exist is Shyam's decision (OPEN_ITEMS F1) and no tool
   here merges or removes an account row.
3. `uq_economic_event` — `CREATE UNIQUE INDEX IF NOT EXISTS uq_economic_event ON economic_events (title, currency,
   event_time)`. Dry: `… python -m scripts.dedupe_reaction_twins --create-index events`

Undo of an index: `DROP INDEX <name>;`. Undo of an archive batch: `python -m scripts.quarantine_seed --restore
BATCH --apply --yes --actor <name> --dump-file /backups/<fresh backup>`.

## NOT DONE, on purpose

- Rows 4 and 5 are not merged; row 4's remaining history and its open / pending ghost rows are reported only.
- The 14 wrong-symbol links, the 19 close-before-open rows and the flagged signals are listed, not corrected.
- **Broker open / close times: no column was added.** The reporter does not send them
  (`agents/mt5_reporter/mt5_reporter.py` reads `pos.time` and the deals' `time` only to name the session).
- A fire time skewed but already in the PAST (the 24,161) still dates its row; `plan_history.plan_outcome` still
  computes age from `fired_at` without the clock-ahead rule.
- `dedupe_decision_twins` still deletes with the row's fields in the audit log (its 5.38 form); it was not moved
  to the quarantine archive.
- No database constraint on candles.
