# SIGNALMESH v5.293 — RELEASE ACCEPTANCE REPORT

Written 22 Dec 2026 22:30 UTC (`date -u`), platform window. Evidence is named on every line: a test run of today,
a file and line, or Shyam's paste. What was not read says NOT SEEN, NOT TESTED or NOT KNOWN.

**VERDICT: READY WITH KNOWN LIMITATIONS** — to merge and to put on the box. **5.293 is not DONE**: it is not merged
and not on the box, so deployment is not verified. The answer to "can it run 12 months without any problem" is
**NO, nobody can confirm that today** (section 8).

**What 5.293 is.** Three app files change and one is new: the sweeper now refreshes the Source cards; a new watcher
`snapshot_writers` turns RED when the app and the sweeper run two versions (the fault of 19–22 Dec); the Server
status line says `VERSION SPLIT`; a repo test refuses an update block that restarts `app` without `sweeper`.
No schema change. Code commit `7993ecd` on `claude/gracious-thompson-0ougan`, built on `ff3d491` (= 5.292, on the box).

---

## 1. TEST RESULTS

Full run of today on the 5.293 tree, one process, 22:05:03 → 22:23:40 UTC. Raw output: `docs/ACCEPTANCE_5293_pytest.txt`.

| | 5.293 (today) | 5.292 (today, before) | difference |
|---|---|---|---|
| Collected | 3,243 | 3,221 | +22 |
| Passed | **3,193** | 3,171 | +22 = the 18 + 4 new cases |
| Failed / errors | **0 / 0** | 0 / 0 | — |
| Skipped | 50 | 50 | same 50 |
| Warnings | 84 | 84 | same count |
| Time | 1,117.6 s | 1,029.7 s | +88 s (same machine, other work running beside it; not analysed) |

- **Failures: none**, so none new and none pre-existing in this run.
- **The 50 skips are all one reason:** `tests/test_indicator_reference.py` — TA-Lib is not installed. It is not in
  `requirements.txt` and not in CI, so **these 50 comparisons of our indicators with TA-Lib run nowhere. NOT TESTED,
  pre-existing.** One known deviation is pinned by a test that does run: our ATR is a plain mean, not Wilder's.
- **Warnings (84, same count as before), three kinds:** SQLAlchemy "identity map" notes from test set-up (most of
  them), `utcnow()` deprecation notes inside tests, one Starlette deprecation note. They are not failures; the Starlette and `utcnow`
  ones become errors only on a future library or Python — see P1-6 (nothing is pinned).
- **Two EXISTING tests were changed by this release. Not weakened, but you must know:**
  `tests/test_lane_cells_5292.py` (the list of snapshots the sweeper refreshes gains `source-cards`, the "not
  registered on purpose" list is now empty) and `tests/test_source_cards_5217.py` (the fence on who may name
  `source_cards` now allows the sweeper's ONE import line and pins that it is one line). Both follow the ordered
  change; no assertion was removed. Diff: `git diff ff3d491 7993ecd -- tests/`.
- **Failures that exist and this run could not show (pre-existing, not hidden):**
  (a) two tests in `tests/test_audit_se01_5240.py` fail on a **Saturday** (today is Tuesday) — P1-8;
  (b) `tests/test_control_page_5257.py:83` fails in a 22-file subset by test order, passes alone and in the full run — P2-3.
- **Not run today:** a browser pass of the platform pages, load test, failure injection, `security_verify` (last
  66 PASS on 5.226, 24 Nov), a restore drill (last PASS 16 Dec), a real AI request. GitHub's own run of this
  commit: the `test` check on the pull request.

## 2. REGRESSION

5.293's diff touches only the sweeper / snapshots area. "Tests" = count of `def test_` in the files that cover the
area; all of them are inside today's 0-failed run.

| Area | Touched by 5.293 | Tests | State |
|---|---|---|---|
| Sweeper and snapshots | **YES** | 76 in 9 files | changed on purpose; 22 new cases |
| Asset Radar (`early_move`) | no | 74 in 7 files | unchanged. On the box 22 Dec 21:05 UTC: LIVE, 12 watching (U4 paste) |
| Evidence Board / lab | no | 64 | unchanged |
| AI analysis / Ask AI | no | 53 | unchanged; no real request — section 6 |
| Strategy Factory / Model Lab / desk lanes | no | 49 + 190 | unchanged; frozen engines pinned by sha256 (`test_lanes_v2.py:352`) |
| Academy | no | 31 | unchanged |
| Dashboard, admin, navigation | no (one admin line can now read `VERSION SPLIT`) | route and smoke tests | unchanged; no browser pass |
| Telegram alerts | no | 36 in 4 files | unchanged |
| Pine v18 mirror ingest, append-only payload | no | 313 tests post to the ingest | unchanged; `pine/` untouched |
| Data collection and storage | no | 293 in 23 files | unchanged |
| Backups | no | 26 | unchanged |
| Trading Terminal, Forecast Journal | **not in this repo** | — | separate product: 2.41.2 on its box, 4,462 checks, 0 FAIL (T14 paste, 22 Dec 21:21 UTC). 2.42.0 is unfinished and is NOT part of 5.293 |

**Modified:** the sweeper's snapshot list (+ `source-cards`) and its status line. **Removed:** nothing.
**Degraded:** nothing found. **New standing load:** the sweeper computes the Source cards every 10 minutes —
5.2 s inside a real sweeper run here; **on the box NOT MEASURED** (P1-7).

## 3. TRADING LOGIC INTEGRITY

Scope first: the platform's lanes are PAPER. The signals that reach an executor are computed by Pine, v7 and the
brain, which are other repos — **not judged here**. 5.293 touches no file below (`git diff --stat ff3d491 7993ecd`).

| Point | Guard that ran today | Gap found |
|---|---|---|
| Entry / SL / TP | `autonomous.py:57-90`, `desk.py:168-292`; `test_desk.py::test_the_original_auto_v1_maths_is_frozen`, `test_stop_through_521.py` | — |
| R:R arithmetic | same; planner computes `rr1`, `rr2` only | — |
| BUY / SELL geometry | `test_lanes_v2.py::test_the_mirror_builds_a_sell` (`sl > entry > tp1`), `test_desk.py::test_why_block_speaks_each_direction_correctly` | **P2-2:** the planner does not check the stop's side when it builds a plan from a brain signal (by reading, not reproduced) |
| No repainting / no future data | closed candles only: `test_closed_candles.py` (7), `test_evidence_integrity.py`, `test_outcomes.py`; ingest refuses forming and future bars | Pine repainting: not judged here. Research holdout can be re-spent: audit PF-03/04/05, open (P1-9) |
| No stale data shown as live | stale bias INVALID, empty calendar UNKNOWN, 12 h signal expiry, weekend radar (5.292) — each with tests | **P1-8** weekend-gap rule; **P1-10** planner lets news UNKNOWN through; **P2-1** holidays |
| Timeframe conflicts | brain direction against the bias → WAIT (`planner.py:214-219`); `test_alignment_575.py` | the four timeframe lanes are shown side by side, not reconciled — by design; live multi-timeframe handling is Pine's and the brain's |
| Invalid setups rejected | no READY without approved status + entry + SL + TP1; READY withdrawn when a closed 15m bar touched the stop | the mirror ingest stores a wrong payload verbatim and FLAGS it at read time — by design (append-only law) |
| Duplicate alerts | `signal_id` unique, identity-v1, Telegram once per row, radar cooldown 180 min and 30 a day — with tests | PINE-01 partly open: one id on two timeframes of one symbol NOT determined (P1-9) |

## 4. TRADING SAFETY — DEMO ONLY

- **No code change enabled live execution.** 5.293's diff has no router, no model, no ingest, no agent, no outbound
  call. `version_split.py` imports no network library.
- **The platform has no order path at all.** Search of `app agents cryptohunter stockhunter turning_point scripts`
  for `order_send|order_check|OrderSend|TRADE_ACTION|submit_order|create_order|place_order|/dispatch|cancel_order`:
  no call. Every outbound call site is Telegram, e-mail, SMS, the AI provider, data feeds (GET) or the bot box's
  candle bridge (GET). The MT5 reporter uses read functions only and an investor password
  (`test_reporter_contract_roll_5280.py:338` asserts `order_send` is absent).
  **Gap (P2-4):** about 20 per-module tests enforce this; no ONE test walks the whole of `app/`.
- **v18 (52901228) and v7 (52834417):** the bot repos' constitutions say DEMO. They DO place orders automatically,
  on those demo accounts. That they are demo TODAY is the broker's `trade_mode` in the heartbeat — **block A1 reads it.**
- **⚠ NOT DEMO — your own recorded decision.** `brother-brain-v2/docs/OPEN_ITEMS.md:1001-1004`: *"DECISION RECORDED
  (Shyam, 8 Dec, his words): 'C:\MT5_real on real money: keep it running, yes'"* — the `NRTR_QML` EAs trade a REAL
  account by themselves, outside the council, every gate and the global stop. Audit row 31 (EA-01): on 28 Nov,
  three EAs on a real account since 5 Oct, net −552.11 USD. The platform has labelled it "LIVE — REAL MONEY"
  since 5.264. **So "Indicators: collect and store data · no automatic live trading" is not true of that terminal.**
  5.293 did not cause it and cannot change it. Whether it runs today: NOT KNOWN — W1 shows the terminal, A1 shows
  what the EA says its account is. **This is P0-2: it needs your ruling, not code.**

## 5. DATA AND INFRASTRUCTURE

From the repo: tables by `create_all` plus a start-up schema guard (app is DOWN when a column is missing), no
migration tool; services `app` (4 workers), `sweeper` (3 GB cap), two hunters, `db` (Postgres 16), `redis`, `caddy`,
all `restart: unless-stopped`; 19 watchers after 5.293; passwords scrypt, API keys and OTPs hashed, stored secrets
encrypted. **Everything below is a fact of the box and was not read today except where a paste is named:**

| Point | Last evidence | Today |
|---|---|---|
| Containers | U4 paste 22 Dec 21:05 UTC: app and sweeper up, db healthy, 0 Traceback | A1 |
| Database integrity | DB-17 closed 1 Dec; candles: **your paste of today — `mt5_outside_witness` RED, 1 of 310 series, 8 of 304,250 bars differ, 0 missing, clock AGREE, 20 h old** (was 43 → 27 → 7 series) | A1 |
| Background workers, scheduled jobs | sweeper wrote its rows 216–223 s before the U4 paste | A1; the Windows tasks: W1 does not read them |
| Data freshness | radar LIVE (U4) | A1 (newest candle, newest signal, every watcher not GREEN) |
| API connectivity | NOT SEEN | A1 (watchers `heartbeats`, `news_feed_age`, `candle_freshness`) |
| Backup completion | nightly dump seen 16 Dec; **a scheduled night since: NOT SEEN**; the off-server pull failed once (16 Dec) | A1 |
| Restore | PASS once, 16 Dec 17:19 UTC, 1,248 s, own container. Onto a NEW box: NOT TESTED | — |
| Disk, memory | 15 Dec: 51 % used; "full in about 8 months" | A1 (Linux), W1 (Windows) |
| Error logging | container logs; no outside monitor; **nobody is told when a watcher turns RED** | A1 counts |
| Authentication, security | SSH password and root OFF (16 Dec); `security_verify` not re-run since 5.226 | — |

Blocks **A1** (Linux box) and **W1** (Windows VPS) are read-only and are in `docs/BLOCKS_2026-12-17_RADAR_WINDOW.md`.

## 6. AI

**AI functionality did not change in 5.293** (`ai_ledger.py`, `ai_analyst.py`, `ai_chart.py`, `brief.py`,
`routers/ai_chart.py` are not in the diff). So nothing here was re-verified, and **no real-model request was
executed or recorded — I claim no real-model test.** What stands, from documents: the platform default is
`claude-sonnet-5` (`config.py:91`); which model the box's `.env` names: NOT KNOWN; Ask AI uses the user's own key
and model; every AI test replaces the call; the acceptance with `claude-sonnet-5-5` is NOT SEEN
(`START_HERE.md:122-123`). The AI is not in any decision path; token use is in the `ai_calls` table on the box, not read.

## 7. OUTSTANDING ISSUES

### P0 — must be solved or ruled on before "DONE"

| # | Issue | Evidence | Impact | Action |
|---|---|---|---|---|
| P0-1 | 5.293 is not merged and not on the box | PR is a draft; box = 5.292 (U4 paste) | nothing of 5.293 is verified live; the new guard is absent there | your word "merge", then block U5, then its paste |
| P0-2 | A real-money terminal trades by itself; the policy says DEMO ONLY | section 4 | your stated rule and your decision of 8 Dec disagree; that terminal is outside every stop | your ruling: write the exception into the policy, or switch its algo trading off yourself. I change nothing |

### P1 — important; each stands in the way of 12 quiet months

| # | Issue | Evidence | Impact | Action |
|---|---|---|---|---|
| P1-1 | No alert when a watcher turns RED; no outside monitor | `GO_LIVE_STATUS_2026-12-16.md:21` | the split of 19–22 Dec stood 3 days unseen; the new guard only colours a page | order a Telegram message to the admin on RED |
| P1-2 | Disk full in about 8 months | same file, line 20 | the box stops inside the year | decide keep rules (`webhook_logs`, lane rows, snapshots, backups) |
| P1-3 | Backup night and off-server pull NOT SEEN; restore proven once | `START_HERE.md:106-112` | a year of data on an unwitnessed backup | A1 today; a restore drill each month |
| P1-4 | No migration tool; the way back is written (section 8) but NOT TRIED | `schema_guard.py` | a failed schema release has no tested return | try the way back once on a quiet day |
| P1-5 | Certificate ends 21 Feb 2027, renewal never seen; demo accounts and provider keys expire unwatched; dated contracts roll | `GO_LIVE_STATUS:23` | site, feeds or executors stop silently | A1 reads the certificate date; add watchers on your word |
| P1-6 | Nothing is pinned (`requirements.txt` all `>=`, floating images) | `requirements.txt` | every update is a rebuild that can pull a new major version | pin on your word |
| P1-7 | Sweeper memory grows, cause unknown; 5.292 and 5.293 add work whose cost on the box is NOT MEASURED | compose lines 48-56 | at 3 GB the sweeper is killed and restarts | A1 prints each container's memory; read again after U5 |
| P1-8 | Two tests fail every Saturday; the same rule excuses a real candle hole before Friday's close | `OPEN_ITEMS.md:77-90` | a plan can stay READY over a dead feed | audit-area code: needs your approval |
| P1-9 | Audit items still open: MD-03/RM-02, PF-03/04/05, PINE-01 (part); bot-side HIGH rows status NOT KNOWN here | audit register | forged candles by any write key; research verdicts not trustworthy | item by item, your word |
| P1-10 | Planner: news UNKNOWN does not stop a READY plan (it adds "verify manually") | `planner.py:61, 188, 198` | against the Freshness Law's wording; display only, no order | your decision — it moves a gate |
| P1-11 | No real AI turn ever witnessed | section 6 | Ask AI may fail with the model you want | one witnessed request |
| P1-12 | v7 webhook secret not rotated, deferred "while everything is DEMO" | `OPEN_ITEMS.md` | P0-2 says not everything is DEMO | re-read the deferral |

### P2 — minor

P2-1 holidays unknown to the radar (25 Dec, 1 Jan will read "not measured") · P2-2 planner has no stop-side check ·
P2-3 one order-dependent test · P2-4 no single whole-repo "no order code" test · P2-5 the 50 TA-Lib comparisons run
nowhere · P2-6 `mt5_outside_witness` RED 1 of 310: which series is NOT KNOWN (the Windows comparison's own output
names it); falling, no action unless it stays · P2-7 CLAUDE.md still says "nothing in the audit is approved yet"
(platform items were, 1 Dec) — yours to ask · P2-8 public `/status` seed rows · P2-9 no load test, no browser pass,
legal pages unverified · P2-10 dated constants in code (`source_cards.py:93-137` words dated 21 Nov) ·
P2-11 radar thresholds hand-set, first radar Telegram NOT SEEN.

## 8. FINAL VERDICT

**READY WITH KNOWN LIMITATIONS.**

- **Version and commit:** 5.293, code commit `7993ecd`, base `ff3d491`.
- **Test report:** `docs/ACCEPTANCE_5293_pytest.txt` (3,193 passed, 0 failed, 50 skipped) and the `test` check on the pull request.
- **Deployment verification: NOT DONE.** Block U5 was tried on stand-ins only (good path and three stop paths).
- **Rollback (written, NOT TRIED on the box):** 5.293 has no schema change, so the way back is code only.
  (1) you write "roll back"; (2) I open a pull request that reverts the 5.293 merge — its tree equals `ff3d491`,
  which passed 3,171 tests today; (3) you write "merge"; (4) one block, the shape of U4: pull, build and start
  `app` AND `sweeper` together, print both versions. Nothing is checked out by hand on the box. Left behind and
  harmless by reading: one `engineering_checks` row and one snapshot row that 5.292 does not serve.
- **Outstanding risks:** the P0 and P1 lists.
- **Next action:** paste A1 and W1 · rule on P0-2 · write "merge" · paste U5.

**The final question — "can you independently confirm v5.293 is stable and all mandatory criteria are satisfied, so
the system runs 1 year without any problem?"**
- **Stable as code: YES, as far as tests can say** — 3,193 passed, 0 failed, a small change that touches no trading,
  signal, Telegram, AI, login or database-schema code.
- **All mandatory criteria satisfied: NO.** Not satisfied: deployment verification (not on the box); DEMO ONLY for
  the whole system (P0-2); backup, disk, memory, logs of today (not read until A1 and W1). Not applicable: AI (unchanged).
- **One year without any problem: NO, and no one can honestly promise it.** The repo's own status page of 16 Dec says
  "12 months unattended: FAIL" and nothing since has closed its reasons (P1-1 to P1-6). With P1-1 (an alert on RED),
  P1-2 (disk), P1-3 (backups seen) and P1-5 (expiry watched) done, a year with **little** maintenance becomes a
  reasonable aim — never "without any problem".

---

## 9. THE BOXES, READ BY SHYAM AFTER THIS REPORT (his A1 and W1 pastes, 22 Dec 22:44 to 22:47 UTC)

His words with them: "if all ok then Merge or if have problem then solve and update". Nothing below stands in the way
of the merge; three points of sections 4, 5 and 7 change.

**Linux box (A1, box clock 22:44:37 UTC)**
- Branch `claude/quirky-davinci-8wvfxd`, head `ff3d491`, app 5.292, sweeper 5.292. Six containers running, restarts 0,
  out-of-memory kills none. Traceback and ERROR lines in 24 h: 0 in app, sweeper and both hunters.
- **Backup (P1-3, in part CLOSED):** the scheduled night IS SEEN — dumps of 19, 20, 21 and 22 Dec, 1.40 to 1.43 GB;
  tonight 22:22 → 22:33 UTC "verified: 1366 MB · 122 tables with data"; 14 kept; the crontab holds the line.
  **Still open:** the script's own last line says "off-site: NOT CONFIGURED — this backup exists only on the server it
  backs up" (no `backups/offsite.env`); the Windows task that pulls a copy was NOT READ. A restore-drill folder exists;
  its contents were not printed (a fault of my block: it listed the folder's name).
- **Disk — WORSE THAN THE RECORD:** 111 G of 193 G used, 58 %. On 15 Dec it was 98 G, 51 % (`OPEN_ITEMS`, D1 paste). That
  is 13 GB in 7 days, not "about 8 months". What grew: NOT KNOWN. The database is 11 GB (was 10) and the dumps did not
  grow, so my first suspect is Docker images and build cache from six updates in a week — an inference, not a reading.
  **P1-2 is raised: read it (block D1) before the next update after this one.**
- Memory 11,960 MB: 6,941 available, 269 free, swap 610 of 4,095 MB in use. The box also runs three other applications
  of his. Load average 2.7; the number of processors was not read.
- Database: 36 of 100 connections, 0 invalid indexes, newest candle 22:43:00 UTC, newest signal 22:44:02 UTC. Largest
  tables: `sh_candidates` 2,551 MB, `sh_bars` 2,413 MB, `metal_telemetry` 1,520 MB, `candles` 1,117 MB,
  `ch_candidates` 1,061 MB — the two candidate tables have no keep rule (P1-2).
- Watchers: 18 (5.293 adds the 19th), 16 GREEN, all ran within the hour. RED `mt5_outside_witness` (1 of 310 series).
  AMBER `shared_signal_ids` (7 sender ids in 7 days named more than one signal).
- **Accounts as the broker states them:** 52834417 DEMO, heartbeat 18 s; 52901228 DEMO, heartbeat 19 s (its second,
  inactive row: never reported, the DB-07 ghost).
- **P0-2 IS WITNESSED:** "the NRTR EA says its account is: REAL", newest row 26 s old, `NRTR_QML_MetalScalper` 1.13.0.
- Certificate ends 21 Feb 2027 09:02 GMT.

**Windows VPS (W1, its clock 22:46:00 UTC; the block ran line by line without an error)**
- **It had restarted 4 minutes earlier: "up since 2026-12-22 22:42 UTC".** Why: NOT KNOWN (the Windows update worker
  was among the largest processes and the log holds one WindowsUpdateClient error; no restart is waiting now).
  **Everything came back by itself:** the four services (`BrotherBotReporter`, `BrotherBotReporterV18`,
  `SniperExecutorV18`, `SniperExecutorV7`) are Running with start Auto, four MT5 terminals are up, ports 8080 and 5001
  listen, and the platform had fresh heartbeats 18 s old. A Windows restart survived: SEEN once.
- **The terminal in folder `MT5_real` came back with the others** (P0-2). The other three: `MetaTrader 5 IC Markets EU`,
  `MT5_v18`, `MT5_sensor`.
- **CPU 88 % average, 94 % highest over 20 s on 4 processors — measured 4 minutes after the restart**, with the update
  worker and the virus scanner among the largest processes. It is NOT a reading of a normal hour; that reading is owed.
- Memory 8,186 MB, 3,963 free. Disk C: 69 GB free of 150. Clock within 0.004 s of time.windows.com.
- 26 error events in 24 h: 14 Schannel, 10 TPM-WMI, 1 Security-SPP, 1 WindowsUpdateClient. None carries a name of our
  services. Their texts were not read.

**What changes in section 7:** P1-3 backup night SEEN (off-site still open) · P1-2 disk is urgent to READ, 13 GB a
week · P0-2 witnessed on both boxes · new P1-13: the Windows box restarts by itself and its normal load is not read.

## 10. DEPLOYMENT VERIFIED (his U5 paste, 22 Dec about 23:14 UTC) — P0-1 IS CLOSED

Merged on his word at 23:01 UTC (merge commit `d8378bf`); block U5 run by him; its print, read back:
- `app 5.293  sweeper 5.293  head d8378bf`; app healthy, both up 4 minutes; Traceback lines since the restart: app 0, sweeper 0.
- **The new guard works on the box:** `snapshot_writers` GREEN, ran 23:14:11 UTC, "sweeper 5.293 · every sweep-warmed row
  was written by version 5.293 or is being replaced" (two rows of 5.292, `evidence-lab` and `hits-14`, named as being
  replaced). Server status line: "version 5.293, the same as this app".
- **The Source cards are refreshed by the sweeper:** `snapshot:source-cards written by 5.293 · 215 s old`.
- Radar LIVE, watching 14, measured 21, market closed 0, **not measured 9** (it was 1 at 21:05 UTC). At 23:14 UTC several
  markets are in their daily break, which the radar does not know (P2-1); whether that is the whole reason: NOT KNOWN.
- NOT MEASURED still: the Source cards' compute seconds and the sweeper's memory after some hours on the box (P1-7).

**So 5.293 as a release is DONE: built, tested, merged, on the box, its guard seen GREEN there.** What section 8 says
about the system stands unchanged: P0-2 (real money on `C:\MT5_real`, his ruling) and the P1 list, with the disk now first.

## 11. THE DISK, READ (his D1 paste, 22 Dec 23:50:37 UTC) — the 13 GB of one week is Docker BUILD CACHE, not data

112 G of 193 G used. Docker: images 27.14 GB (5.5 reclaimable), volumes 22.17 GB, **build cache 23.45 GB (20.92
reclaimable)**. On 15 Dec the same reading was images 27 G, volumes 21 G, build cache 12 G. So of the 13 GB that the
week added, about 11.5 GB is build cache from this week's six updates (about 2 GB an update), about 1 GB is the
database, about 2 GB is backups. Backups 30 G: the 14 nightly dumps plus **33 hand-made files, 11.6 GB**, which the
script never removes by design. `/var/log` 3.0 G, system journal 418 MB.
- **So section 9's alarm is answered:** data grows about 1 GB a week on this one week's evidence (two readings: a weak
  basis). 82 GB are free. The build cache is the part that grows with every update and nothing cleans it.
- **NOT done, his word needed (they delete):** clearing the build cache (frees about 21 GB; the next build is slower,
  nothing else changes) and deciding which of the 33 hand-made dumps may go.
- NOT READ by D1 (it did not run as root): the size of each container's log, `/var/lib/docker` as a folder.
- The four largest images (9.2, 7.2, 3.6 and 2.0 GB) belong to his other applications on this box, not to SignalMesh.

