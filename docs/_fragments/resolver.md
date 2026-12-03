## lane-resolve-v2 — A SECOND OUTCOME READING BESIDE THE FROZEN ONE: the fill bar may fill and stop out, it may not take profit

**SCHEMA CHANGE — five nullable columns on `lane_observations`.** `outcome_v2 VARCHAR(16)`, `outcome_r_v2 DOUBLE
PRECISION`, `fill_bar_v2 VARCHAR(32)`, `v2_detail JSON`, `evaluated_v2_at TIMESTAMP WITH TIME ZONE`. No default, no
index, no constraint; no existing column is altered and no row is updated by the migration. **No frozen engine is
changed**: `collector.resolve_detailed`, `collector.resolve_all` and `ai_analyst._resolve` are byte-for-byte what they
were (a test pins the SHA-256 of their source), and every stored `outcome`, `outcome_r`, `ruleset`, `evaluated_at`
stays as written. No gate, threshold, lane entry/exit, reporter or ingest route changes; nothing here can emit a
signal or reach an executor.

**MIGRATION** (order as 5.223: backup -> build -> migrate -> restart -> verify; the migration runs BEFORE the new
code is started, and it can be run again):

    docker compose run --rm --no-deps app python -m scripts.migrate_resolve_v2 --apply

Without `--apply` it only reads and prints the ALTER lines it would run. The same thing by hand is five
`ALTER TABLE lane_observations ADD COLUMN IF NOT EXISTS ...` lines (the startup schema guard prints them when they
are missing). **This command is written from the repository, not from the box: per LIVE BEFORE COMMAND it needs the
read-only witness block first** (branch and head of the checkout, reported version, `\d lane_observations`).
After the restart `/readyz` must read `"schema":"MATCH"`.

- **Why (docs/FIVE_CHECKS_2026-12-02.md, section 3+4, findings 1 and 4).** The frozen resolver credits a
  take-profit on the very bar that fills the limit: BUY entry 100, SL 99, TP 103; one bar O 103.5 H 104 L 100
  C 100.2 -> TP1 +3.0R, although the high came before the fill. One bar's OHLC cannot say which came first. And the
  v1 sweep scores a row at the first sweep after `bar_ts + horizon` with whatever closed candles exist at that
  moment, once.
- **The rule (`app/services/resolve_v2.py`, pure, imports nothing).** The fill bar may fill and may stop out; the
  target counts from the next bar on. Same-bar SL-first stays. When the 1m candles inside the fill bar exist they
  decide it: target on a 1m bar strictly after the fill minute, no stop before -> TP1. `fill_bar_v2` records why:
  `NO_TP_CONFLICT`, `TP_AFTER_FILL_1M`, `NO_TP_AFTER_FILL_1M` (1m shows the target was not reached after the fill),
  `CONSERVATIVE_NO_1M`, `CONSERVATIVE_CANNOT_SEPARATE`. v2 differs from v1 only where v1 took profit on the fill bar
  (property test, 4,000 random series, the frozen function itself as the oracle).
- **One piece of code, not two.** `probe` and `inside_bar` of the read-only replay (5.247) moved to
  `resolve_v2.py`; `scripts/outcome_replay.py` imports them from there. Its tests are unchanged and green, and it
  still writes nothing.
- **The sweep (`app/services/collector_v2.py: resolve_all_v2`, called from `sweeper.run_sweep` in its own
  try-block after the v1 step).** Fills only the five v2 columns, write-once, BUY/SELL rows with an entry only (a
  WAIT stays NULL). It scores a row only when the window's last bar has closed by the clock **and a settle grace of
  2 hours has passed** (`V2_SETTLE_GRACE`; the reporter pushes every 60 s, so two hours covers a restart or a short
  disconnect and is one sixth of the shortest horizon). An empty window is never scored; after v1's own 7 days it
  becomes `NO_DATA` in the v2 columns. At most 300 rows a sweep, oldest first.
- **The first sweeps after the migration read every historical BUY/SELL row** (about 18,000 an hour). Those rows are
  read on the candles held THAT day, which need not be the candles v1 read (later bars, the 5.244 repair).
  `v2_detail.v1_same_candles` is what the frozen rule says on those same candles, so "the rule changed the
  outcome" and "the candles changed" can be told apart on the row.
- **Code ahead of its migration.** Web: the schema guard answers 503 naming the five columns and their ALTERs (as
  for any missing column). Sweeper: the v2 step returns 0 and writes nothing; the frozen recorder and v1 scorer
  keep working, because the model keeps the five columns out of the statements they issue (`deferred`, a NULL
  server default, `eager_defaults` off). Tested on SQLite in the suite and run once by hand on Postgres 16
  (INSERT, v1 scoring, guard DOWN, migration, guard MATCH, v2 read).
- **Display: one page, one added panel.** `/evidence` gains "Lane outcomes, read twice — v1 beside ruleset v2
  (target not counted on the fill bar)": per engine, v1 and v2 win rate and total R **on the same rows** (the rows
  v2 has read), the count of fill-bar take-profits not kept, and the n<20 label. **No headline number on any page
  is changed**: the desk, the verdict board, lane cells, source cards and `/api/v1/evidence/lanes` read v1 exactly
  as before. The v2 columns are NOT published on the API: `api_evidence.LANE_COLUMNS_NOT_PUBLISHED`
  names the five, and the existing test that compares the tape with the model
  (`tests/test_evidence_routes_5202.py`) now reads "published or named as withheld" — one assertion changed, so the
  next unlisted column still fails it. Publishing v2 to the bot box is the owner's decision.
- **Not done, and said.**
  - `session_candidates` and `decision_records` have NO v2 reading. It is not a small symmetric diff: two more
    tables, three lanes on one of them (bot / ai / auto), so eight or more columns, two more sweeps, a second
    migration. The read-only replay already measures all three tables under the conservative rule.
  - `scripts/signal_hit_check.py` and `gate_audit` still use the frozen rule.
  - v2 does not correct MAE / MFE (v1's include the fill bar's whole range); v2 stores neither.
  - A bar that arrives after the 2-hour grace is still not seen: v2 is write-once too. The replay finds those.
  - A `fill_bar_v2` verdict trusts the stored 1m bars as they are; a gap in the 1m series can read
    `CONSERVATIVE_CANNOT_SEPARATE` or `NO_TP_AFTER_FILL_1M` where a complete series would say otherwise. Both are
    the conservative side.
- **NOT KNOWN.** How many stored outcomes v2 reads differently: nothing here ran on the box's rows or candles.
  How long the back-read takes on the box, and what the sweep's duration is while it runs. Whether two hours is
  the right grace for this feed's real outages (it is a declared constant, not a measurement).
- **Files.** New: `app/services/resolve_v2.py`, `app/services/collector_v2.py`, `scripts/migrate_resolve_v2.py`,
  `tests/test_resolve_v2.py`. Changed: `app/models/trading.py` (five columns), `app/services/sweeper.py` (one
  step), `app/services/evidence_lab.py` (one section), `app/templates/dash/evidence.html` (one panel),
  `scripts/outcome_replay.py` (imports the two functions instead of defining them),
  `app/routers/api_evidence.py` (the withheld list), `tests/test_evidence_routes_5202.py` (one assertion).
