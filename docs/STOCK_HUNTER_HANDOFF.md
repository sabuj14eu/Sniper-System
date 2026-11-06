# STOCK HUNTER — DEVELOPER HANDOFF (written 2026-10-21 evening, v5.184; the freeze release)

For the next developer or the next Claude window. Read `CLAUDE.md` (the laws), then this file, then
`docs/STOCK_HUNTER_FREEZE.md` (the observation ledger) and `docs/OPEN_ITEMS.md` (the debts). Stock Hunter is a
**research-only, NON-EXECUTABLE** stock scanner inside the platform repository. It never places, routes or
instructs an order; it has no broker, no MT5, no executor path, and a test walks the package to assert it.

---

## 1. Architecture and entry points

Two processes share one Postgres database and one `.env`:

| Process | Compose service | Entry point | Does |
|---|---|---|---|
| Scanner | `stockhunter` | `python -m stockhunter.run` (`stockhunter/run.py::loop`) | universe once a day from 06:00 NY; a scan on every new closed 5m bar (every 5 min regular, 15 extended); alert delivery every 30 s; outcomes every 15 min; 5m pruning nightly. One loop per box (flock). |
| Platform | `app` | FastAPI `app/main.py` → `app/routers/stocks.py` | read-only pages over the `sh_*` tables (two audited writes: a user's own subscription, the admin config reload). |

Package `stockhunter/`:

- `clock.py` — NYSE calendar, session tiers, **two witnesses** (calendar + provider clock must agree or the run is SKIPPED).
- `provider/` — `alpaca.py` (bars, snapshots, assets, clock, news), `edgar.py` (SEC filings), `synthetic.py`, `fixture.py`; `base.py` contract.
- `universe.py` — admission (liquid US common stocks; `classify_name` keeps funds, warrants, units, preferreds out), 20-day backfill, profiles.
- `scanner.py` — the cycle (§6), `run_scan`, `_cycle`, `_finish`; the run row is `RUNNING` until it finishes.
- `families.py` — metrics from closed bars; the five families; `pullback_retest`.
- `levels.py` — STOP plans (`compute`, chase guard in ATR and in R, target-passed) and LIMIT plans (`compute_limit`).
- `gates.py` — gates A–E (`run_gates`), spread estimate, round-trip cost estimate.
- `catalysts.py` — gate F: Alpaca News + EDGAR facts → class A/B/C/D → ALLOW / FLAG / BLOCK; relevance; the `sh_catalysts` FACT ledger.
- `signals.py` — `open_signal` (one row per setup, frozen levels, revisions as UPDATE events), `advance` (the lifecycle from closed bars), legacy reclassification.
- `alerts.py` — render, `enqueue` (cap, duplicates by unique key, lifecycle kinds), `deliver` (Telegram outbox).
- `outcomes.py` — `compute_for` (MAE/MFE/horizons from the simulated fill; the trade record), `compute_outcomes`.
- `readmodel.py` — every page and API dict (`candidates`, `signals`, `signal_dict`, `trade_card`, `pending_check`, `session_cards`, `performance`, `performance_7d`).
- `models.py` — `sh_universe`, `sh_bars`, `sh_scan_runs`, `sh_candidates`, `sh_signals`, `sh_signal_events`, `sh_alerts`, `sh_outcomes`, `sh_catalysts`, `sh_heartbeats`, `sh_provider_events`, `sh_subscriptions`.
- `settings.py` — `BB_STOCKHUNTER_*` settings (§4); `config.py` — the YAML thresholds, hashed into `config_version`.

Pages (`app/routers/stocks.py`, templates `app/templates/dash/stocks/`): `/stocks` screener · `/stocks/cards` session
cards (PENDING / IN PROGRESS / GONE) · `/stocks/signal/<id>` and `/stocks/signal/<id>/card` · `/stocks/signals` ·
`/stocks/alerts` · `/stocks/performance` (summary + seven-day block) · `/stocks/universe` · `/stocks/runs` ·
`/stocks/settings` · `/admin/stocks`. API: `docs/STOCK_HUNTER_API.md`.

## 2. Deployed version and references

| | |
|---|---|
| On the box now | **v5.191** (witnessed 2026-11-05 by Shyam's message and PR #85's body: the box's checkout is `claude/quirky-davinci-8wvfxd`, 5.191 deployed). **v5.192** = the research harness, merged onto that branch; deploy with the paste in CHANGELOG 5.192 — after the LIVE BEFORE COMMAND witness. |
| The box's branch | `claude/quirky-davinci-8wvfxd` — NOT `claude/brother-bot-trading-platform-58o7gr` any more. The latter carried Stock Hunter 5.162–5.186 and diverged at the 5.185 Signal Feed commit; the research work was developed there as 5.186 and merged onto the box's branch as 5.192 (PR #88). CLAUDE.md's **LIVE BEFORE COMMAND** law exists because of exactly this: witness the branch and version on the box before any deploy line. |
| Releases | 5.162–5.165 service · 5.166–5.174 universe/feed audits · **A** 5.175–5.178 (lifecycle, cap 3, cards) · **B** 5.179–5.182 (gate F catalysts, gates A–E, PULLBACK_RETEST) · **C** 5.183 (fill-based outcomes, frozen plan, seven-day report) · 5.184 freeze |
| Pull requests | #74 (5.181), #75 (5.182), #76 (5.183), the PR of 5.184 — all on `sabuj14eu/Sniper-System` |
| Version source | `app/version.py` must equal the newest `docs/CHANGELOG.md` heading (`tests/test_version_marker_552.py`) |

## 3. Deployment and verification (Linux box vmi3221804, `/srv/brotherbot`)

Deploy = backup → migrate (if the CHANGELOG entry says so) → build → restart → verify. Standard paste (no schema change):

    cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app stockhunter && docker compose up -d app stockhunter && sleep 540 && docker compose exec -T app python -c "import app; print(app.__version__)" && docker compose exec -T stockhunter python -m scripts.stock_hunter_verify

Before a release WITH a schema change: `docker compose exec -T db pg_dump -U brotherbot brotherbot > backups/pre-<version>.sql`,
then the `ALTER TABLE … ADD COLUMN IF NOT EXISTS` paste from the CHANGELOG entry (new TABLES are created by
`init_db()`; new COLUMNS are not — the schema guard takes the app DOWN on a missing column).

Verification rows (`scripts/stock_hunter_verify.py`): service heartbeat, clock witnesses, feed audit (403 on recent
SIP = proof of DELAYED), universe admission + fund-filter audit, history diagnosis, scanner operation (RUNNING-aware)
and stages, run / cards / ledger agreement, snapshot probe. Options: `--scan` (one controlled cycle) ·
`--catalyst-check SMCI,COF` (gate F live) · `--catalyst-probe` · `--report-7d [--as-of YYYY-MM-DD]` · `--telegram-test`
(ONE labelled test message) · `--rebuild-universe` · `--pytest`.

Logs: `docker compose logs --since 2h stockhunter` ("stockhunter loop up" marks a restart; a universe rebuild follows).
Runs and their reasons: `/stocks/runs`. Heartbeats: `sh_heartbeats`.

## 4. Environment variables (names only — values live in `/srv/brotherbot/.env`, never in the repo, logs or chat)

| Variable | Meaning |
|---|---|
| `BB_DATABASE_URL`, `POSTGRES_PASSWORD` | the shared database (set in compose / .env) |
| `BB_STOCKHUNTER_ENABLED` | `true` on the box; the loop idles otherwise |
| `BB_STOCKHUNTER_PROVIDER` | `alpaca` on the box; `synthetic` / `fixture` for development |
| `BB_STOCKHUNTER_ALPACA_KEY`, `BB_STOCKHUNTER_ALPACA_SECRET` | Alpaca Basic (free) plan credentials |
| `BB_STOCKHUNTER_ALPACA_FEED` (`sip`), `_ALPACA_DATA_URL`, `_ALPACA_TRADING_URL` | feed and endpoints; the trading URL is used for `/v2/clock` and `/v2/assets` ONLY (no order endpoint is ever called) |
| `BB_STOCKHUNTER_PROVIDER_DELAY_MIN` (15) | the plan's delay; requests end at now − 16 min |
| `BB_STOCKHUNTER_SEC_USER_AGENT` | `Brother Bot <contact e-mail>` — required by SEC EDGAR; the address lives ONLY here |
| `BB_STOCKHUNTER_TELEGRAM_BOT_TOKEN`, `_TELEGRAM_CHAT_ID` | the operator channel |
| `BB_STOCKHUNTER_NEW_PER_DAY_SCANNER` (3), `_DAILY_CAP` (15), `_ALERTS_REGULAR_SESSION_ONLY` (true), `_ALERT_ON_SYNTHETIC` (false) | alert policy — FROZEN |
| `BB_STOCKHUNTER_MAX_SURVIVORS` (200), `_SCAN_EVERY_MIN_REGULAR` (5), `_SCAN_EVERY_MIN_EXTENDED` (15), `_OUTCOMES_EVERY_MIN` (15), `_DELIVER_EVERY_S` (30) | cadence — FROZEN |
| `BB_STOCKHUNTER_CONFIG_PATH`, `_UNIVERSE_PATH` | the two YAML files (defaults inside the image) |
| `BB_STOCKHUNTER_MASSIVE_API_KEY`, `_FIXTURE_DIR` | unused on the box (alternative provider / test fixtures) |

Secrets are never printed: the verify script prints `configured: yes/no`, never a value.

## 5. Data providers, feed limits, news / EDGAR

- **Alpaca Basic (free)**: consolidated SIP bars **DELAYED ≥ 15 min** (a request for the last 15 min returns 403; the
  verify row records that 403 as the proof); snapshots; `/v2/assets`; `/v2/clock` (open / closed only — it cannot
  name pre/after, the calendar does); `/v1beta1/news` (Benzinga). **No earnings calendar, no fundamentals** on this
  plan. Every row and alert carries `data_label` DELAYED and `data_age_min`.
- **SEC EDGAR** (`provider/edgar.py`): `company_tickers.json` → CIK; `data.sec.gov/submissions/CIK##########.json`;
  ≤ 10 requests/s (0.11 s sleep); User-Agent from `BB_STOCKHUNTER_SEC_USER_AGENT`. An 8-K item 2.02 = an
  earnings RELEASE (a FACT, class C). **Upcoming earnings dates: EARNINGS DATA UNAVAILABLE** — no source is
  approved; nothing is invented; Finnhub is NOT approved; nothing has been purchased.
- Gate F statuses: NEWS VERIFIED / NO VERIFIED CATALYST / NEWS UNAVAILABLE; FILING VERIFIED / NO RELEVANT FILING /
  FILINGS UNAVAILABLE; relevance RELEVANT / ANALYST / IRRELEVANT (roundups and many-ticker lists never make a
  catalyst); tone is interpretation and only FLAGs; unavailable sources → FLAG (CONFLICT_REVIEW) by config, never ALLOW.
- Stock Hunter has **no broker**. Cards show an IC Markets symbol hint (`.NAS` / `.NYSE`, `display.broker_suffix_by_exchange`)
  as information only.

## 6. Scanner stages and gate logic (one cycle, `scanner.py::_cycle`)

1. **Clock** — two witnesses agree or `SKIPPED` ("witnesses disagree …"); market CLOSED → SKIPPED heartbeat.
2. **Universe** — today's admitted list (≈1,760 symbols at 20/20 bars); rebuilt once a day.
3. **Snapshot** — one batched snapshot; the market witness (SPY, QQQ) must be fresh or the run is `STALE`.
4. **Coarse** — |day change| ≥ `min_abs_pct_change` or RVOL ≥ `min_rvol`; sorted by |pct| × RVOL; top `max_survivors` (200) go on — the strip calls them "scanned".
5. **Bars / families / levels** — stored closed 5m bars; metrics; each family's conditions; a STOP or LIMIT plan with its guards → `CANDIDATE` / `REJECTED` / `MISSED` / `STALE_DATA` / `DUPLICATE_SETUP`.
6. **Gates A–E** on every row that would qualify: A data (fresh, labelled, consistent) → `BLOCKED_DATA`; B context (daily trend, SPY witness within ±0.5 %, sector UNKNOWN); C confirmation (closed break ≥ 0.25 ATR5m and the next bar holds) → `WAITING_CONFIRMATION`; D volume/liquidity (RVOL, $-volume ≥ 20 M, spread ESTIMATE ≤ 15 bps); E levels/costs (RR after costs ≥ 1.5, room to TP1 ≥ 0.75 R) → `GATE_FAIL`. Only `READY` rows continue.
7. **Gate F** (batched, news + filings): ALLOW → `QUALIFIED`; FLAG → `CONFLICT_REVIEW`; BLOCK → `EVENT_RISK`. A gate fault flags the rows and never ends the cycle.
8. **Signals and alerts** — one signal per (session, symbol, family, direction, trigger); the decision word READY FOR REVIEW; 3 NEW alerts per day scanner-wide, lifecycle updates of alerted setups never capped, UPDATE never messaged.
9. **Lifecycle advance** for every ACTIVE signal from the bars after its last judged bar; legacy rows reclassified beside their untouched record.

Every verdict, value and threshold is on the candidate row (`evidence.gates`, `evidence.levels`, `evidence.family`) and on the candidate page.

## 7. Signal rules: revision, simulated fill, lifecycle, performance records

- **Saved once, frozen at writing.** A second qualification adds no row and no NEW. A recomputation whose levels moved by more than `update_threshold_r` writes an UPDATE event with the PROPOSED and the FROZEN levels; entry / SL / TP1 / TP2 / qualified_at / created_at never change (5.183).
- **Entry states.** WAITING_FOR_ENTRY → TRIGGERED when a LATER closed bar reaches the entry (STOP: trades through it; LIMIT: trades back to it); fill = entry, or the bar's open if it gapped past; a bar that reaches the entry AND the stop = AMBIGUOUS, no result. INVALIDATED (close back through the trigger before entry) or EXPIRED (window / session end) before entry = UNFILLED, no R. Window: 60 min or the session close.
- **After the entry**: stop first inside a bar; stop AND a target in one 5m bar = AMBIGUOUS; TP1 recorded; TP2 = +RR; SL = −1 R; a close back through the trigger before TP1 = INVALIDATED **marked to the bar close**; session end = EXPIRED marked to the close. These MTM exits are reported APART from TP/SL exits (5.184).
- **Outcomes** (`sh_outcomes`): MAE / MFE and horizons from `triggered_at` / `fill_price`; UNFILLED plans have no excursion; the trade record (`horizons.trade`): entered, fill, gross R, cost R from the gate E ESTIMATE (UNKNOWN on rows older than 5.182 — never invented), net R, time to entry / outcome, final OPEN / UNFILLED / AMBIGUOUS / WIN / LOSS / BREAKEVEN.
- **Seven-day report** (`performance_7d`, page block, `--report-7d`): every number beside its n; resolved apart from open / unfilled / ambiguous; closed-by split; PF and drawdown only at n ≥ 20; PRELIMINARY < 20, EARLY < ~100; synthetic rows excluded; no edge claimed.

## 8. Tests

    /path/to/venv/bin/python -m pytest -q -p no:cacheprovider          # the whole suite before every commit

Stock Hunter files: `tests/test_stock_hunter_5162.py` (service, laws, pages, no-executor walk), `5171` (universe audit),
`5175` (lifecycle, cap, cards), `5179` (gate F), `5182` (gates A–E, LIMIT plans), `5183` (saved once, frozen plan,
restart persistence, outcome kinds, seven-day arithmetic), `5184` (the freeze pins, report keys, exit split, as-of).
Latest full run: **5.184 — 1656 passed** (2026-10-21 evening; 5.183 was 1653 passed).
Tests use a sqlite test database with `SH-TEST-*` ids and `scan-test-*` runs; never production rows.

## 9. Known issues, unfinished work, recovery

- **101 alerts on 2026-10-21** against a cap of 3: the cap shipped at 11:17 ET (5.175); the morning ran under the earlier
  policy. To confirm from the ledger (read-only):
  `docker compose exec -T db psql -U brotherbot -d brotherbot -c "select date_trunc('hour', created_at) h, status, count(distinct signal_id) from sh_alerts where kind='NEW' and cap_day='2026-10-21' group by 1,2 order by 1,2;"`
  Expected: all PENDING/SENT rows before 15:17Z; at most 3 after.
- **Witness disagreement at 15:58 ET (scan-20261021-195820)**: a restart during the session rebuilt the universe and then
  scanned with the clock read before the rebuild. Fixed in 5.184 (`run.py`: each job reads the clock); the refusal itself was correct.
- **After-hours scans mark every row STALE_DATA** (no regular-session bars after 16:00): expected; they count under
  "stale rows" in the report, not as data loss.
- **Earnings calendar**: none (EARNINGS DATA UNAVAILABLE) until a source is approved. **Finnhub**: not approved.
- **Harness**: not run; every threshold is UNTESTED; `validated: true` can only be flipped with a run id.
- **Owed after the observation**: the harness over the ledger (plan §6.10: each gate toggled alone, counts only); the
  "two populations" rule before any threshold moves; Shyam's decision on the IC Markets demo path (a separate,
  evidence-gated executor project — never a code path here).
- **Recovery**: a release is rolled back by checking out the previous tag/commit on the default branch and
  rebuilding; records are never touched. A dead loop restarts with the container (`restart: unless-stopped`); the
  flock prevents two loops. A `RUNNING` run older than 10 minutes is an abandoned cycle (the next cycle proceeds).
  Database backups: `backups/` on the box (`pg_dump` before every schema change).

## 9a. Research (5.192, research-v1 — see docs/STOCK_HUNTER_RESEARCH_DESIGN.md and the registry)

`config/stock_hunter_research.yaml` is the pre-registered hypothesis space (40 variants, hashed into every run).
`stockhunter/research/` runs regime L (the ledger): `python -m scripts.stock_hunter_backtest --plan | --baseline |
--group E | --group B | --variant ID [--cost-pass all] [--spend-holdout]`. Results are `sh_research_runs` rows plus
the printed markdown; the holdout is `sh_research_holdout_spends` (UNIQUE per experiment id). Regime H (groups
A, C, D) is R2 and refuses until the replay engine exists. `python -m scripts.stock_hunter_backfill_daily` pulls
completed daily bars with gaps recorded in `sh_data_manifests`. None of this reads a quote or can emit a
signal; the 5162 package walk covers the directory. The day-eight baseline and the research order are in
FREEZE §7 and design §11.

## 10. The observation (see `docs/STOCK_HUNTER_FREEZE.md`)

START Wednesday 2026-10-22 00:00 New York · END Tuesday 2026-10-28 23:59:59 New York · day eight Wednesday 2026-10-29 after 09:00 New York:

    cd /srv/brotherbot && docker compose exec -T stockhunter python -m scripts.stock_hunter_verify --report-7d --as-of 2026-10-28

and `/stocks/performance?to=2026-10-28`. Resolved, open, unfilled and ambiguous stay separate; synthetic rows never
count; the label will be PRELIMINARY or EARLY by construction; **no edge is claimed**.
