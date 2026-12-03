## (fragment: witness) — two standing Engineering checks: `mt5_outside_witness` and `approved_without_ticket`

**SCHEMA: ONE NEW TABLE `compare_reports`, created by `create_all` at startup (`init_db`, on the restart of
`app`; the startup schema guard then measures it). No existing table or column changes, so no ALTER and no
migration command to run.** One new route: `POST /api/v1/heartbeat/compare-report`. No engine changed. Nothing
here sends anything to the brain, a bridge or an executor. Deploy rebuilds `app` and `sweeper` (the tool file
is served from the image; the sweeper runs the checks). Tools: `mt5_compare` **1.1.0** sha256
`d0497a56edbe7be9da0875687bf569fdcf62f0b63f7c0df5f854a56880c0523b` (was 1.0.2 `789cd2f0…479f`); `mt5_repair`
1.0.1 unchanged (`77943cbc…d675`), it imports `mt5_compare` and its tests pass against 1.1.0.

- **Why (five checks of 2 Dec, sections 2 and 5):** every Engineering check compared the platform with itself;
  for weeks the 1m..30m candles of the clock-mismatch weeks sat one hour late and the board stayed green. The
  only outside witness, the MT5 comparison, was run by hand. And nothing said "approved but no ticket".
- **`mt5_compare.py --report` (1.1.0).** Without the flag the tool is as before: nothing but GET. With it, ONE
  POST after the run of the summary only: versions and sha256 of the tool and the reporter, MT5 login, window
  labels, symbols / timeframes / bars asked for, the SUMMARY counts (series, MATCH, DIFFERENCES, NOT COMPARED,
  bars compared, identical, MISSING, EXTRA, DIFFERENT, SHIFTED), clock status, verdict and its sentence, exit
  code, start and finish UTC. No bar. The platform's answer is printed (`report: STORED ... as #n` or `NOT
  STORED (why)`) and never changes the verdict or the exit code. New option `--past-days N`: one rolling window
  of the N whole UTC days before today, after the newest bars (a fixed `--from/--to` goes stale in a daily task).
- **The route.** `api_user_write` (the reporter's key, write scope: the same door as the heartbeats and the
  repair). It inserts one `compare_reports` row and answers what it stored, whether the sender's file is the one
  this deployment serves, and whether the board will judge the row. Append-only: no route updates or deletes.
- **`mt5_outside_witness`.** The newest report per MT5 login, judged only when sent with an ADMIN's key (any
  registered user may hold a write key; theirs is stored, counted and named, never judged). States, never merged:
  MATCH fresh by the served tool with consistent counts = GREEN · DIFFERENCES FOUND = RED with the counts ·
  NOT COMPARABLE = AMBER · older than `WITNESS_STALE_H` = 26 h on the platform's own clock = STALE, AMBER,
  whatever it last said · a MATCH from a file whose sha256 this deployment does not serve = TOOL NOT RECOGNISED,
  AMBER · a MATCH whose own counts are not a match's = INCONSISTENT REPORT, AMBER · no report ever = NEVER
  REPORTED, UNKNOWN. A MATCH says what the tool compared and no more; the detail prints the size.
- **`approved_without_ticket`.** Reads the mirror only. v18: `signals` rows the council approved, against the
  executor's word as `soak._executor_word` reads it, a broker row joined by attribution-v1, or a stored
  attribution. v7: the `decision_events` rows v7 mirrored as accepted / executed / approved, grouped by signal
  id, against `order_id` / `ticket` on any v7 row of that id, an executor-stage refusal, or a stored attribution.
  Window `AWT_WINDOW_H` = 72 h, grace `AWT_GRACE_MIN` = 30 min. Per system: OK · APPROVED WITHOUT TICKET (RED,
  ids named, one incident per system) · NOTHING APPROVED · CANNOT MEASURE (no row of that system reached the
  mirror in the window). The board is UNKNOWN, not green, while either system CANNOT MEASURE.
- **What it cannot say.** A flagged approval means the MIRROR holds no ticket and no refusal for it, not that
  nothing was placed. An approval that never reached the mirror is invisible to it. Whether a ticket is a real
  position is the reporter's trade row (`soak` dimension 1), not this check.
- **NOT RUN / NOT KNOWN.** No Windows run: the tool's `--report` and `--past-days`, the D1-D4 lines of the
  README ("The standing check") and the time the 1m week takes are untested on the box. NOT KNOWN: whether the
  reporter's key on the box belongs to an admin (if not, reports read NOT JUDGED and the board stays NEVER
  REPORTED); whether v7's live rows carry `order_id` on every placement and whether "accepted" always means
  "sent to the bridge" (if not, `approved_without_ticket` will be red on v7 on its first run, and that is a
  reading to bring back, not to tune away); whether session-caller approvals since 1 Dec ("council-only") are
  meant to have no ticket.
- README: W2 and the proof-run line carry the 1.1.0 hash. `docs/RUNBOOK_USER_APPROVAL_5223.md` line 1400 and
  CHANGELOG 5.245 quote the 1.0.2 hash as the history of that deploy and were left as written.
- Tests: `tests/test_outside_witness.py` (25), `tests/test_approved_without_ticket.py` (17);
  `tests/test_mt5_compare_5242.py` now pins "no verb but GET, and the one report POST under its flag".
