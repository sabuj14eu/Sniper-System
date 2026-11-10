# CRYPTO HUNTER — deployment, verification, recovery, rollback (v5.185)

## 1. What ships

- `cryptohunter/` (service), `app/routers/crypto_hunter.py` + `crypto_hunter_api.py` (pages, API),
  `app/templates/dash/cryptohunter/*`, `app/templates/admin/crypto_hunter.html`, `config/crypto_hunter.yaml`,
  `config/crypto_universe.yaml`, `scripts/crypto_hunter_verify.py`, compose service `cryptohunter`,
  `tests/test_crypto_hunter_5185*.py`, docs CRYPTO_HUNTER_PLAN / _BINANCE / _HANDOFF.
- Schema: 19 new `ch_*` tables created by `create_all` at app start (`app/models/__init__.py` imports
  `cryptohunter.models`). No existing table changes.

## 2. Configuration (.env — names only; values never in chat or git)

| Key | Default | Meaning |
|---|---|---|
| `BB_CRYPTOHUNTER_ENABLED` | false | the loop runs only when true |
| `BB_CRYPTOHUNTER_PROVIDER` | synthetic | `binance` for the real public feed; `synthetic` = TEST DATA, never alerted |
| `BB_CRYPTOHUNTER_BINANCE_BASE_URL` / `_FALLBACK_URL` | data-api.binance.vision / api.binance.com | public hosts |
| `BB_CRYPTOHUNTER_WEIGHT_BUDGET_PER_MIN` | 3000 | soft budget under the 6000/min limit |
| `BB_CRYPTOHUNTER_TELEGRAM_BOT_TOKEN` / `_CHAT_ID` | empty | the CRYPTO operator channel; when EMPTY and `BB_CRYPTOHUNTER_TELEGRAM_INHERIT` is true (default), Stock Hunter's `BB_STOCKHUNTER_TELEGRAM_*` channel is used (Shyam, 2026-10-22); the verify row names the source |
| `BB_CRYPTOHUNTER_ALERTS_ENABLED` | true | kill switch for every Crypto Hunter alert |
| `BB_CRYPTOHUNTER_NEW_PER_DAY_SCANNER` | 5 | global NEW-setup alert cap per UTC day |
| `BB_CRYPTOHUNTER_DAILY_CAP` | 5 | the ceiling a subscriber can never raise |

No Binance account key exists or is read. Thresholds live in `config/crypto_hunter.yaml` (hashed; every run and
signal records the hash; every moved key is logged to `ch_config_changes`).

## 3. Deploy (backup → migrate → restart → verify)

    cd /srv/brotherbot
    ./scripts/backup.sh                                   # pg_dump to ./backups (the wipe gate reads it)
    git pull --ff-only
    nano .env                                             # the BB_CRYPTOHUNTER_* block from .env.example; start with PROVIDER=synthetic, ENABLED=true
    docker compose build --no-cache app cryptohunter
    docker compose up -d app cryptohunter                 # create_all makes the ch_* tables on app start
    sleep 120
    docker compose exec -T app python -c "import app; print(app.__version__)"      # 5.185
    curl -fsS https://<host>/readyz                                                 # schema state must not be DOWN
    docker compose logs --tail=50 cryptohunter                                      # "cryptohunter loop up: provider=…"
    docker compose exec -T cryptohunter python -m scripts.crypto_hunter_verify      # the paste

Then, once the synthetic cycle is COMPLETE and the pages read TEST DATA, switch to the real feed:

    sed -i 's/^BB_CRYPTOHUNTER_PROVIDER=.*/BB_CRYPTOHUNTER_PROVIDER=binance/' .env
    docker compose up -d cryptohunter
    docker compose exec -T cryptohunter python -m scripts.crypto_hunter_verify --scan

**Nothing is verified until this paste shows PASS on: real market-data connection, two clock witnesses,
ticker + book freshness, closed-candle freshness, order-book snapshot, rate limit headroom, scan now (COMPLETE).**
Record the first COMPLETE real run id and time in docs/CRYPTO_HUNTER_PLAN.md §16 — the observation starts there.

Stock Hunter is not rebuilt, restarted or reconfigured by any of this (`stockhunter` is not in the compose
commands above; its service keeps running).

## 4. Commands (all inside the container; `--once` prints JSON and exits)

| Need | Command |
|---|---|
| health check | `python -m cryptohunter.run --once --job health` |
| data-provider connectivity + freshness | `python -m scripts.crypto_hunter_verify` |
| universe refresh (forced) | `python -m cryptohunter.run --once --job universe --force` |
| one scan | `python -m cryptohunter.run --once --job scan` |
| deliver the outbox once | `python -m cryptohunter.run --once --job deliver` |
| outcomes | `python -m cryptohunter.run --once --job outcomes` |
| historical retrieval | `python -m cryptohunter.run --once --job history --symbols BTCUSDT,ETHUSDT --tfs 5m,15m,1h,4h,1d --days 30` |
| performance report | `python -m cryptohunter.run --once --job report [--as-of 2026-10-28]` |
| replay (backtest) | `python -m cryptohunter.run --once --job replay --symbols BTCUSDT,SOLUSDT --from 2026-09-01T00:00:00+00:00 --to 2026-10-01T00:00:00+00:00 [--spend-holdout]` |
| tests | `pytest -q tests/test_crypto_hunter_5185*.py` (full suite: `pytest -q`) |

Every job writes a heartbeat (start, finish, status, note with the failure reason) to `ch_heartbeats`; every
provider fault to `ch_provider_events`; every scan to `ch_scan_runs` with its reason.

## 5. Operator switches (admin page `/admin/crypto-hunter`)

`scanner_paused=on` (the loop records SKIPPED runs and reads nothing), `alerts_paused=on` (SUPPRESSED rows,
nothing sent). Both need a reason and are audited. "Load tracked YAML as a new version" records a config version
and logs every moved key; a hand-flipped `validated: true` is refused.

## 6. Recovery

- **Service down / loop dead**: `docker compose restart cryptohunter`; the heartbeat ages say when it stopped; a
  SENDING alert older than 2 min becomes UNKNOWN and is never resent.
- **Binance 429**: the adapter backs off per `Retry-After`; the run may be INCOMPLETE; nothing to do but wait.
  **418 (ban)**: recorded `BANNED`; the loop refuses requests until the ban lifts; lower
  `BB_CRYPTOHUNTER_WEIGHT_BUDGET_PER_MIN` if it recurs.
- **403/451 from both hosts**: geo or policy block — recorded `HTTP_ERROR`, runs INCOMPLETE, pages say so. Do not
  route around it; raise it.
- **Clock skew SKIPPED runs**: fix the box clock (`timedatectl`, chrony); the exchange clock is the second witness.
- **Stale witnesses / STALE runs**: the candle feed lags; check `ch_provider_events`; no card is pending meanwhile.
- **Schema DOWN at /readyz**: the guard names the missing column; apply the DDL it prints, restart app.
- **Scan INCOMPLETE with `NumericValueOutOfRange` on `INSERT INTO ch_book_snapshots`** (seen 2026-10-22 10:00Z): the
  column was INTEGER and Binance's `lastUpdateId` is ~1e11. Run `ALTER TABLE ch_book_snapshots ALTER COLUMN
  last_update_id TYPE BIGINT;` (the guard checks presence, not width — the verify row `schema
  ch_book_snapshots.last_update_id` does). Candles backfill on the next COMPLETE scan; nothing was written from stale data.
- **Duplicate-looking signals**: ids are deterministic per (UTC day, pair, family, direction, level); a second row
  for the same setup cannot exist — check the level moved (a REVISION event) before suspecting the key.
- History is never reset by a command; `candles.prune` keeps 60 days of 5m / 180 days of 15m only.

## 7. Rollback

    cd /srv/brotherbot
    docker compose stop cryptohunter                      # the scanner stops; nothing else depends on it
    git checkout <previous tag or commit>                 # e.g. the 5.184 merge
    docker compose build --no-cache app && docker compose up -d app
    # the ch_* tables stay (harmless, unread by 5.184); drop them only from a backup you have verified:
    #   docker compose exec -T db psql -U brotherbot -c "DROP TABLE IF EXISTS ch_… CASCADE"   (list in CHANGELOG 5.185)

Stock Hunter continues unaffected throughout (own container, own tables).

## 8. What is NOT verified in this handoff (read before claiming anything)

- Live Binance reachability, latency, rate-limit headroom and the real universe size from the box — only the
  verify paste proves them.
- Any statistic on real data: there is none until the observation runs; the pages say PRELIMINARY / NO CARD.
- The eight pages and the API are verified on the seeded test database with the synthetic market (tests + the
  smoke run in the PR), not yet on the box.

## 9. State at handoff — 2026-10-22 17:30Z (observation day 1 of 7)

Deployed on the box: 931e527 (verified by its strings on the pages). Pushed, CI green, NOT yet deployed: d8baf35
(fold-away left menu) and the pending-card staleness fix below. Thresholds **d832372a4fed** since 2026-10-22 17:5xZ (was bd8f8057015d; the only change is
`limits.max_new_setups_per_utc_day` 5 → 0 = no limit, Shyam's decision so the review has a sample; UNTESTED, otherwise frozen), universe rule **660bc7d02485** (22 admitted of 730). Operator channel ON, inherited from
`BB_STOCKHUNTER_TELEGRAM_*`.

Defects found and fixed today, all documented in CHANGELOG 5.185: non-ASCII spot symbols (-1100); stablecoin and
tokenized-stock bases admitted; `ch_book_snapshots.last_update_id` INTEGER overflow (migration applied on the box);
book age measured against the cycle clock (negative ages); pending cards judged by the trigger candle's age.

Observation rule (Shyam, 2026-10-22): nothing is reset; every scan, candidate, signal, event, outcome and alert stays
stored; the seven-day report is read at the end (2026-10-28 23:59:59Z, day eight 2026-10-29) and only then is anything
judged — and under n=20 the honest verdict is still LUCK. One resolved signal (UNIUSDT TP2, +2.51 R gross, +2.17 R net
estimate) is a row, not evidence.

Open decisions for Shyam: `UUSDT` (base U, trades at 1.0002) behaves like a stablecoin and is not excluded — add it
under the documented defect-fix procedure or leave it; the "max 4 pending cards" limit is a display cap (best four by
score), not a gate in the scanner (the alert cap of 5 per UTC day is the gate) — say if the scanner should refuse a
sixth waiting plan. Deferred by decision: the investment digest.

Read-only evidence commands (inside the container, no writes):

    docker compose exec -T cryptohunter python -m scripts.crypto_hunter_verify            # health rows, no scan
    docker compose exec -T app python - <<'PY'
    from app.database import SessionLocal
    from cryptohunter.models import ChSignal, ChSignalEvent, ChCandle
    db = SessionLocal(); sid = "<signal id>"
    s = db.query(ChSignal).filter_by(signal_id=sid).one()
    print(s.status, s.entry_state, s.fill_price, s.triggered_at, s.status_candle_ts, s.result_r, s.cost_r, s.book_age_s)
    for e in db.query(ChSignalEvent).filter_by(signal_id=sid).order_by(ChSignalEvent.seq): print(e.seq, e.kind, e.candle_ts, e.detail)
    for c in db.query(ChCandle).filter(ChCandle.symbol == s.symbol, ChCandle.tf == "5m", ChCandle.open_time >= s.qualified_at,
                                       ChCandle.open_time <= s.status_candle_ts).order_by(ChCandle.open_time): print(c.open_time, c.open, c.high, c.low, c.close)
    PY

## 10. HANDOFF — 2026-11-10 (read this first in a new window; §9 above is day-1 history)

**What Crypto Hunter is, in one breath.** A separate, NON-EXECUTABLE research module over Binance SPOT public market
data: its own package `cryptohunter/`, its own tables `ch_*`, its own env prefix `BB_CRYPTOHUNTER_*`, its own pages
under `/crypto-hunter/*`, its own compose service `cryptohunter`. It writes paper plans (pending-order cards), judges
them from CLOSED 5m candles, estimates costs, sends Telegram alerts under a cap, and reports honestly. It never places,
routes or transmits an order; there is no exchange account key anywhere; a test asserts the adapter calls only public
GET market-data paths. Stock Hunter, SignalMesh, webhooks and executors are untouched by it (a test asserts a crypto
scan writes no `sh_*` row).

**Where the truth is.** The box, never a document (CLAUDE.md "LIVE BEFORE COMMAND"). Before any command is handed
over, witness the live state with this read-only block and read the paste back:

    cd /srv/brotherbot && git rev-parse --abbrev-ref HEAD && git rev-parse --short HEAD && git status -sb | head -1 \
      && docker compose exec -T app python -c "import app.version as v; print(v.VERSION)" \
      && docker compose exec -T cryptohunter python -m scripts.crypto_hunter_verify \
      && docker compose logs --tail 30 cryptohunter

The verify output is the health panel: connection, two clock witnesses, ticker/book/candle freshness, order-book
snapshot and the live column type of `ch_book_snapshots.last_update_id` (must be BIGINT), rate-limit headroom,
heartbeats, last scan, stored freshness, latest signal, configuration version (thresholds hash, alerts, operator
channel and its SOURCE, universe rule hash), universe summary ("N admitted of M · excluded by: …"). `--scan` adds one
scan; `--report-7d --as-of YYYY-MM-DD` prints the seven-day report; `--probe-symbols` bisects a refused batch.

**State as last witnessed (2026-10-22 19:4xZ paste, then only CI):**
- Branch on the box: `claude/quirky-davinci-8wvfxd` (the box's production branch; every later release — Signal Feed
  5.186/5.187, Turning Point 5.188–5.194, Stock Hunter research 5.192/5.193, Macro Nowcast 5.195/5.196, Evidence
  Board 5.197/5.198, the Terminal menu group — was merged ONTO it, so PR #78 shows all of that, not only Crypto Hunter).
  Head when this was written: 80fea97 (merge of the base branch; conflict in `_base.html` resolved). Repo version 5.198.
- Thresholds hash **d832372a4fed** since 2026-10-22 17:5xZ (before: bd8f8057015d; the only change is
  `limits.max_new_setups_per_utc_day` 5 → 0 = NO daily setup limit, Shyam's decision so the review has a sample).
  Universe rule hash **660bc7d02485** (22 admitted of 730 at that time). Alert cap 5 NEW-setup alerts per UTC day
  (unchanged, a different rule from the setup limit). Pending cards: best 4 by score on the page (display cap only).
- Operator channel ON, inherited from `BB_STOCKHUNTER_TELEGRAM_*` (same chat as Stock Hunter; every message is
  prefixed CRYPTO HUNTER). Scans every 5 min on a new closed candle, outcomes every 15 min, delivery every 30 s.
- Last numbers seen: 10 plans written on 2026-10-22, 5 alerted, 2 resolved (1 TP2 +2.51 R gross / +2.17 R net
  estimate; 1 SL −1.0 / −1.31). That is a row count, not evidence. Everything since then is on the box, unread.

**The observation and how to read it.** It started at the first COMPLETE real scan (`scan-20261021-225214-bb80ac`,
2026-10-21 22:52Z), was planned for seven days (to 2026-10-28 23:59:59Z) and has simply kept running: nothing is
reset, every scan, candidate, signal, event, outcome and alert is stored. To read it: `/crypto-hunter/performance`
(or `--report-7d --as-of <date>` for any window). Rules that bind the reading: resolved trades are only TRIGGERED
signals that COMPLETED or EXPIRED with a result; UNFILLED, INVALIDATED, AMBIGUOUS and ACTIVE never enter wins, losses
or R; stop/target exits are counted apart from EXPIRED-MTM; costs are ESTIMATES (fees + live spread + slippage) and
net = gross − cost; under n=20 a cell is LUCK, nothing is judged before ~100, and "NO ROBUST STRATEGY" is a valid,
successful verdict. Cut by config version (every signal names its version: bd8f8057015d rows were written under the
5-a-day limit, d832372a4fed rows without it) and by family × direction before believing any pooled number. Plans
across 22 pairs in one regime are correlated: n grows faster than independent evidence does. Thresholds are UNTESTED
until the harness writes a run id; the replay foundation exists (`--once --job replay`, validated coverage only, 80/20
holdout spent once) but has not been run on real history.

**Defects found and fixed on day 1, all in CHANGELOG 5.185 (do not re-fix):** non-ASCII spot symbols refused by the
batched ticker call (-1100); stablecoin (USD1, RLUSD) and tokenized-stock (SPCX/SOXL/SNDK/CRCL, trailing-B spelling)
bases admitted; `ch_book_snapshots.last_update_id` INTEGER overflow on postgres (migration applied on the box);
book age measured against the cycle clock (negative ages passed the gate); pending cards judged by the trigger
candle's age instead of the pair's newest candle. Also: four calendar-dependent test fixtures across the repo were
made season-proof on 2026-11-05 (the base branch went red when the clocks changed); no service code moved.

**Open decisions for Shyam (nothing done until he says):**
1. `UUSDT` (base U, trades at 1.0002, ATR1h 0.00016) behaves like a stablecoin and is not excluded — exclude under the
   documented defect-fix procedure (reason, both hashes, ledger row in CRYPTO_HUNTER_PLAN.md §16) or leave it.
2. "Max 4 pending cards" is a display cap; the scanner does not refuse a fifth waiting plan (the alert cap is the gate).
3. Deferred by decision: the investment digest; the WebSocket accelerator; fundamentals/on-chain data (UNAVAILABLE);
   the bulk archive loader; any MT5 execution path (would be a separate executor under v7/v18 rules, never inside
   Crypto Hunter, and not before a harness verdict).

**How to work on it.** Findings first, then code; small verified diffs; `pytest -q` before every commit (the suite was
1743 passed at 80fea97; two pytest processes must never run at once — they share `./test_brotherbot.db`). A threshold
is never moved as a side effect; a change to `config/crypto_hunter.yaml` or `config/crypto_universe.yaml` changes the
hash, is logged per key in `ch_config_changes` by the next scan, and gets a ledger row in CRYPTO_HUNTER_PLAN.md §16.
Secrets never in chat: the verify script prints the SOURCE of the Telegram channel, never a value. Deploy ceremony:
backup → migrate (only when CHANGELOG names DDL) → `docker compose build --no-cache app cryptohunter && docker compose
up -d app cryptohunter` → verify paste. Shyam has limited tokens: one paste-ready command per step, read the paste
back, and never report something as verified unless the test or the production check actually passed.

## 11. Opening prompt for a new window (paste-ready)

    You are taking over the Crypto Hunter research module in sabuj14eu/Sniper-System. Read, in this order:
    CLAUDE.md (iron rules, LIVE BEFORE COMMAND), docs/CRYPTO_HUNTER_HANDOFF.md §10 (state, decisions, how to read
    the review), docs/CRYPTO_HUNTER_PLAN.md §16 (the ledger), docs/OPEN_ITEMS.md (Crypto Hunter entries). Then ask
    me for the read-only witness block from HANDOFF §10 and read the paste before any command. Research only:
    nothing places an order; no exchange keys; no threshold moves without my decision and a ledger row; Stock
    Hunter, SignalMesh, webhooks and executors are not touched. Report automated test results apart from production
    evidence, label every number with its n, and never claim profitability.
