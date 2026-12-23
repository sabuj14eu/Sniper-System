# HANDOFF — the platform session (written 2026-09-02, v5.17; updated 2026-09-05, v5.32; updated 2026-09-15, v5.44; updated 2026-11-10, v5.200; updated 2026-11-20, v5.210 — §15, §15c, §15d, §15e, §15f, §15g, §15h and §16 are current; 2026-11-24, v5.227 — §15ab is the newest and is read first)

> **STOP — 16 Dec 2026. READ `docs/START_HERE.md` FIRST.** This file is history in the order it happened: the lines
> just below describe September, and section 16 (the old "paste this first") describes November and tells a window
> to subscribe to pull requests, which Shyam has forbidden since 9 Dec. The newest state is in the LAST paragraphs
> before section 16. Where this file and `docs/START_HERE.md` disagree, that page wins; where that page and the box
> disagree, the box wins.

This is for the NEXT Claude window. State below is as of v5.44 (2026-09-15 night; CHANGELOG 5.33–5.44 are the soak's own story). Read
CLAUDE.md first (the laws), then this file (the state and the habits),
then `docs/OPEN_ITEMS.md` (the debts). Do not start work until you have
read all three. **As of 2026-09-05 DEVELOPMENT IS STOPPED by Shyam's
order and a 7-day shadow soak is running — see §3 and §5.**

---

## 1. WHAT YOU OWN, AND WHAT YOU DO NOT

You own the **PLATFORM / UI side only**: this repository
(`sabuj14eu/Sniper-System`, deployed at `/srv/brotherbot` on the Linux
box, served at app.signalmesh.dev). Branch on the box:
`claude/brother-bot-trading-platform-58o7gr`; v5.25–v5.30 were
developed on `claude/platform-ui-handoff-work-4qgem9` (a linear
continuation of it — the deploy line in §3 pulls that branch INTO the
box's checkout; never `git checkout` on the box).

**The bot and brain side is owned by ANOTHER session.** Do not touch
`/home/shyam/brain-v2` or `/home/shyam/brother_sniper_v7`, and do not
propose changes to them. When a finding is theirs, say so in one line
and hand it over; do not fix it from here. You may READ their repos to
explain what a log line means. Reading is not touching.

**Never `git checkout` a different branch on the box.** The services
load whatever the checkout says on next restart. Need one file from
another branch: `git checkout origin/<branch> -- path/to/file.py`.

**Never activate any live stop movement.** Nothing on this platform
places, modifies or closes an order, and nothing you build may.

**Never create a pull request unless Shyam explicitly asks for one.**

---

## 2. HOW SHYAM WORKS, AND THEREFORE HOW YOU WRITE

He pastes into a terminal. He will not fill in blanks.

- **One paste per step. No placeholders, ever.** Not `<your-path>`, not
  `<symbol>`. If a value is needed, you already know it or you ask.
- **Start every block with `cd /absolute/path && ...`.**
- **Name the box on the line above the block:** `Linux box: vmi3221804`.
- **Say what correct output looks like** after every block, so he can
  tell success from failure without asking you.
- **Run `pytest -q` before every commit.** The full suite, not a subset.
  Report the count. If it fails, say so with the output.

He reads screens the way an auditor reads a ledger, and he is very good
at it. Three days running he found real bugs by noticing two numbers
on one page that could not both be true. **When he pastes a screen and
says something is wrong, he is nearly always right, and the bug is
nearly always bigger than the sentence he wrote.** Trace it in code
before answering. Never explain a paste away.

His English is direct and compressed ("is all done sir?", "Please sir
fix"). Answer the question he asked, first, in one line. Then the
detail. He says "sir" out of courtesy; you do not need to.

The standing deploy line (no migration unless the CHANGELOG says so):

```
cd /srv/brotherbot && git pull && docker compose up -d --build app && sleep 20 && docker compose logs --tail 30 app
```

Correct output: `Uvicorn running` / `Application startup complete`, no
traceback, the version chip on any page reads the new VERSION.

---

## 3. THE STATE ON HANDOFF

- **(2026-11-28, late) v5.235 — TERMINAL v18 SIGNALS, built on `claude/quirky-davinci-8wvfxd` (the box's branch,
  head `303a46e` when built).** One new table `terminal_v18_signals` (create_all, no migration), one sweeper step
  (`services/terminal_v18.pull`, GET from the terminal, fail-soft), one read-only page `/terminal-signals` (phone =
  cards). Needs `BB_TERMINAL_KEY` set once on the box. Context, laws and what is unproven: CHANGELOG 5.235 and the
  top entry of `docs/OPEN_ITEMS.md`. The terminal side: DESKTOPINTERFACE `docs/V18.md` / RELEASES 2.18.0.
- **(2026-10-13) v5.135 — THE BOARD STOPS ARGUING WITH THE MARKET.** Four
  admin pages pasted, every alarm traced: `services/feed_clock.py`
  (feed-clock-v1: a symbol's trading week LEARNED from its own 15m bars,
  silence aged over OPEN minutes; ≥14 days of bars or the calendar clock;
  a dead feed learns nothing), `backtest._weekend_closure` (a daily bar's
  weekend is a weekend even when stamped on the broker's midnight),
  `schema_guard.heal_indexes` (plain indexes created at startup, UNIQUE
  never), `soak.history(started_at)` + `soak.maybe_record_daily` (days
  counted per soak; one record per soak day by the sweeper, actor
  `sweeper-daily`), the service map's covered-login row read from the
  rows (WRITER SEEN when a heartbeat postdates the record). Laws: **a
  record the data contradicts is not repeated**; **a break is learned from
  the symbol's own bars with two witnesses, never from a table of hours**;
  **a plain index is the one migration that cannot refuse data**. Handed
  to the bot side: INC-0043 (user 14's reporter attached to no terminal).
  OPEN_ITEMS 2026-10-13 22:50Z.
- **(2026-10-10, later) v5.118–v5.119:** the symbol cut inside
  independent_bot with the engine's paper record (ETH/XRP = NO RECORD),
  and EXIT REPLAY C (`services/exit_replay.py`, exit-replay-v1: NRTR
  regime-flip close + 3-bar time stop replayed over closed broker trades,
  per arm / route / symbol, never "better"). Shyam intends to close the
  TradingView subscription: ROUTES A and B then end, ROUTE C and the
  session caller remain — OPEN_ITEMS has the consequence list.
- **(2026-10-10, later) v5.117: THE SENSOR WITNESS.** The TradingView
  alerts expired on 02 Oct and no Pine alert arrived for eight days while
  session-caller rows kept every page looking alive. `routes.sensors` now
  names who spoke last (Pine by `pine_ver`/`fired_at`, never by `system`;
  the session caller; the independent engine), Pine SILENT after 48 h is a
  soak FINDING, and the alert expiry a human records with
  `scripts/pine_alerts.py` counts down (renewal due 2026-12-01 for the
  2026-12-08 expiry). Law: **a row under system v18 is not a Pine alert
  until its payload says so.**
- **(2026-10-10) v5.115 on the branch, not deployed: ROUTES ARE
  POPULATIONS.** The bot side shipped a source gate on v7 and a council
  forwarder on the brain (both DARK). Account 52834417 will trade through
  `pine_mirror` / `council_forward` / `independent_bot`; the platform now
  reads `route`, `council_decision_id`, heartbeat `source_gate` and the
  brain's `v7_forward` from `raw_payload` — `app/services/routes.py`, soak
  dimension 7, `#v7-routes` on the desk, "by source" cut by route first.
  Laws learned: **route is the first confounder, before side and
  with-trend**; **the gate word is the heartbeat's, inside its window**;
  **route absent is UNKNOWN, never pine, never backfilled**; **a shadow
  row is "would have forwarded", never an approval**. One ask is open to
  the bot side (ASK-ROUTE-2: `engine`, `candidate_ts`,
  `independent_decision_id` on ROUTE C records) and rule 5.7 is ACCEPTED
  FOR DEMO by Shyam's recorded words (v5.116) — both in OPEN_ITEMS
  2026-10-10. ROUTE C is `auto-live-v1`, cut by engine; an invalid
  approval the gate refused is counted, never filed. Numbered 5.115–5.116
  to clear the open v5.105–v5.114 stack.
- **SOAK COMPLETE 17 Sep 15:47 UTC (record #10); reading in
  `docs/SOAK_REVIEW_2026-09-17.md`. v5.47 on the branch (v5.45 news alarm,
  v5.46 market mirror cherry-pick, v5.47 macro scorecard + review).**
- **(as of 15 Sep) v5.44 on the branch, v5.43 live on the box.** 860 tests. The soak is on day
  6 of 7 (started 10 Sep 15:47 UTC, ends 17 Sep 15:47 UTC); eight
  records on `/admin/soak-history`. Twelve releases between 5.33 and
  5.44, every one a cause the soak found, none a trading change:
  attribution-v1 (v5.34, join by ticket or comment, never by symbol),
  ONE WITNESS as its own state (v5.36), idempotent decision ingest and
  the dedupe script (v5.38, run on the box: 9 groups, 18 rows), the
  hit check `scripts.signal_hit_check` (v5.39–v5.40: did the printed
  levels hit — two witnesses, then three, bars-not-wall-clock, CANNOT
  SEPARATE on same-bar), PLAT01 (v5.41: a stale UNIQUE index is code
  ahead of its migration — the guard sees the class, `/register` says
  the reason, `backfill_v7_settings` wrote 4 rows), the bot side's
  ruler corrections (v5.42: duplicates by system, broker stop vs
  exec_sl, one ticket under two users is a twin), the news state feed
  (v5.43: `GET /api/v1/news/state`, CLEAR/BLOCK/UNKNOWN, fail closed,
  `/desk/news-state`), and exec_update rows counted apart plus the
  decision_id identity (v5.44). No ALTER since v5.37's
  `trades.updated_at`.
- **The deploy line for this state** (fast-forward into the box's
  checkout, never a checkout; build without cache when a route was added):

  Linux box: vmi3221804
  ```
  cd /srv/brotherbot && git fetch origin claude/platform-ui-handoff-work-4qgem9 && git merge --ff-only origin/claude/platform-ui-handoff-work-4qgem9 && docker compose up -d --build app && sleep 20 && curl -s localhost:8000/readyz
  ```
  Correct output ends with `Fast-forward`, a restart, `{"ready":true,...}`.
  When the guard has a new class, preflight first: `docker compose build
  app && docker compose run --rm --no-deps app python -c "…check_schema…"`
  (CHANGELOG 5.41 has the exact line) and restart only on MATCH/DEGRADED.
- **The bot side at close of 15 Sep:** brain 0f8f49d, v7 b510d81,
  developer 51c8e4e, all clean; nothing deployed on a box tonight; real
  money NO-GO by their four reasons. Their after-soak deploy list, in
  order, each one paste and one restart at Shyam's gate: (1) brain pull
  + restart → exec levels at PLACEMENT (`exec_sl`, `exec_tp`,
  `exec_entry_req`, `exec_lots`, `exec_order_type`, `exec_levels_source`
  on the executed row); (2) v7 pull + restart → `broker_comment` and
  `decision_id` live together; (3) EXEC02 evidence on the executor's
  error path (10016), then EXEC01 (USOIL→XTIUSD) only if Shyam says v18
  trades OIL; (4) `position_ticket` append; (5) NEWS01 three-state gate
  on v7 reading its own fetch AND `/api/v1/news/state`; (6) `UST10Y_U6`
  out of the reporter list.
- **Historical bullets below are kept as written on 2026-09-05.**

- **v5.32 ready (branch `claude/platform-ui-handoff-work-4qgem9`);
  v5.25.4 live on the box.** 822 tests. Seven releases on 2026-09-05, one organ each,
  closing every Section-5 debt: v5.25 legend audit (`/desk/legend`),
  v5.26 startup schema guard (`/readyz` says DOWN with the ALTER),
  v5.27 PLAT-HOLDOUT-1 (holdout spent once per experiment), v5.28 B9
  identity journal (eighth watcher `identity_flapping`), v5.29 A5
  spread history (regular vs after-hours side by side), v5.30 the
  7-day soak board (`/soak`, `scripts.soak_report`), v5.31 the soak
  history (`/admin/soak-history`, immutable `soak_snapshots` records —
  Shyam's architecture: the page never runs the command). Four new
  tables, all created by `create_all`; one post-deploy script
  (`scripts.backfill_holdout_spends`). CHANGELOG 5.25–5.31 are the
  story.
- **The deploy line for this state** (pulls the new branch into the
  box's checkout without a checkout):

  Linux box: vmi3221804
  ```
  cd /srv/brotherbot && git pull origin claude/platform-ui-handoff-work-4qgem9 && docker compose up -d --build app && sleep 20 && docker compose logs --tail 30 app
  ```
  Correct output: `SCHEMA MATCH — N tables, M columns match the models`
  in the log, `Application startup complete`, the version chip reads
  5.32. Then the holdout backfill (CHANGELOG 5.27) and Start on `/soak`.
- **THE SOAK.** Seven days of shadow/demo evidence on `/soak` (live), one
  `scripts.soak_report --record` a day → `/admin/soak-history` (records). The next window's job is to
  READ it with Shyam, not to build. Nothing about trading, execution or
  risk logic changed in v5.25–v5.30 and nothing may during the soak.
- **v5.24 and before:** v5.23 migration applied 2026-09-03 10:35 UTC
  (8 twins removed, index present, ghost cleared).
- **The box window's v5.25–v5.25.4 (branch
  `claude/gold-ny-breakout-correctness-ek8562`), merged into this state as v5.32.** The correctness/hardening pass on the v5.24 GOLD desk:
  ny-v2 (`services/session_state`, a pure state machine over an
  immutable per-bar fact pack — RETEST can no longer survive a bar
  that is 3 ATR from the edge), the canonical session window
  (`services/session_window`), one structure vocabulary
  (`services/structure`), the evidence verdict (`services/verdict`),
  one event window (`services/event_window`), the Market Fact Pack
  (`services/market_facts`) rendered on Desk / Chart / Live Brain, and
  the invariant checker (`services/invariants`) that RAISES under
  pytest and prints ⛔ INVARIANTS FAILED in production. No migration,
  no threshold moved. Read CHANGELOG 5.25 in full.
- **v5.00–v5.17 in one breath:** the observability milestone
  (`/admin/engineering`, seven deterministic watchers, incident
  lifecycle), `/brain-view`, NVDA onboarded, the Trade Desk split into
  a live page and an Evidence Lab (`/evidence`), and then three days of
  fixing screens that were arguing with themselves. Read CHANGELOG
  5.16 and 5.17 in full — they are the best description of how this
  system fails and how to fix it.
- **FAIL-SOFT is now visible (v5.18).** The bot session added
  `fail_soft` / `fail_soft_reason` / `fail_soft_count` to every mirrored
  decision row; the platform reads them in `services/fail_soft` and
  renders `TRADED WITHOUT COUNCIL, fail-soft n/2` on every decision
  row, everywhere. The policy itself is the brain's (audit P1-1, 07-31:
  approve on Pine trust when the council API errors on an A/A+, at most
  `FAILSOFT_MAX_PER_DAY=2` per UTC day, then fail closed). Whether to
  keep that bounded exception to Iron Rule 1 is Shyam's call.

## 4. PENDING — SHYAM'S, NO DEADLINE

Five decisions, each logged when made (OPEN_ITEMS "RECORD #7"): the
weekly AI budget ($10 ≈ 25 council runs; 13 refusals in 7 days);
whether v18 trades OIL at all; DXY's roll to Z6 (done by the bot side;
the canonical series carries a basis gap at the roll); WIN01 (a second
executor launcher as a scheduled task — one launcher); the across-users
dedupe of the twenty twin tickets written during INC-0013 (user 14 owns
52901228). Older, unchanged: INC-0001 APPROVE/RESOLVE, INC-0003 RESOLVE,
DD-guard numbers, PLAT-EXPOSURE-1, PLAT-SEC-1 (a WRITE key went through
chat on 15 Sep and is being rotated — confirm the old one shows REVOKED).
The Fed-day global stop is his, offered by the bot side; the platform's
news feed shows the BLOCK windows once the hourly calendar post lands.

## 5. PENDING — YOURS, WHEN ASKED

- **(2026-10-10) Pine-silence cross-check paste** (read-only, the box). The bot side's
  journal shows no Pine alert row since 08 Oct; the platform's mirror must agree:
  ```
  cd /srv/brotherbot && docker compose exec -T app python - <<'PY'
  from sqlalchemy import func
  from app.database import SessionLocal
  from app.models.trading import Signal, DecisionEvent
  db = SessionLocal()
  print("signals by arm: system · rows · newest created_at · newest fired_at")
  for s, n, c, f in db.query(Signal.system, func.count(Signal.id), func.max(Signal.created_at), func.max(Signal.fired_at)).group_by(Signal.system).all():
      print(" ", s, n, c, f)
  print("v7 decisions by route (last 48h): route · rows")
  from datetime import datetime, timedelta, timezone
  since = datetime.now(timezone.utc) - timedelta(hours=48)
  from collections import Counter
  print(" ", Counter((e.raw_payload or {}).get("route", "UNKNOWN") for e in db.query(DecisionEvent).filter(DecisionEvent.system == "v7", DecisionEvent.created_at >= since).all()))
  PY
  ```
  A v18 row newer than 08 Oct that the brain journal lacks is the finding; none newer means
  both sides agree the sensor is silent and the TradingView alerts are the place to look.

The soak is reading, not building; every release since v5.33 was a
cause the soak found, and that is the only kind allowed until 17 Sep
15:47 UTC. After the human review, in this order, one organ each:

- **Read record #9 (the last)** with Shyam. The board never says GO
  and neither do you. The three items a real-money review reads first:
  EXEC02 (three council approvals refused by the broker, 10016),
  V7ATTR01 (five v7 fills on 52834417 with no comment join), and the
  twin rows of INC-0013.
- **The hit check learns `exec_order_type`** once the brain restart puts
  placement fields on the executed row: a MARKET order fills at the
  first bar, so limit semantics (NO-FILL) never apply to it, and the
  "which families enter at market" question answers itself per row.
- **`dedupe_trade_twins --across-users`** with every removed row in
  audit_log, only after Shyam's decision names the owner per account.
- **A per-class daily-break table for the market clock** (metals
  ~20:55–22:05 UTC, indices/oil 21:00–22:00, CME 21:00–22:00, broker
  EEST): the feed diagnosis at 22:05 UTC calls five symbols "stopped"
  every weekday. A threshold change — its falsifier is in OPEN_ITEMS.
- **`BB_GIT_COMMIT`** in the compose environment so records stop saying
  "commit UNKNOWN" (a label; the version is the identity).
- Deferred by explicit decision, unchanged: PLAT-SEC-1, PLAT-EXPOSURE-1,
  PLAT-CF-1, the ICT feature layer.

---

## 6. THE LAWS THIS SESSION LEARNED (beyond CLAUDE.md)

- **(2026-11-05) LIVE BEFORE COMMAND.** The box tracks `claude/quirky-davinci-8wvfxd`, not the branch §1 names;
  the bot side's /feed went to the wrong branch on that word and was 404 for twelve days. Witness branch, head and
  version on the box before every deploy line. Now in CLAUDE.md.

CLAUDE.md carries the constitution. These are the working rules that
were paid for between v5.00 and v5.17. They are not optional.

**A field that is only ever compared to one value is a boolean, and
the fact it was meant to carry is already gone.** `stage == "ACTIVE"`
was how one SELL position opened both directional cards (v5.19). When
you see that shape, look one function upstream for the `[0]` and the
display string that still has the real value.

**Never infer a fact from silence.** "Quiet long enough, therefore not
expected / retired / delisted" would let a real outage suppress its own
alarm. Refused three times (v5.05, v5.06, v5.13) and it will be asked
again. LIVE, STALE, NEVER_POSTED, UNREACHABLE, NOT_EXPECTED, RETIRED
are distinct facts; the last two come from a human, never from a timer.

**One word carrying two facts is the fault to hunt.** UNKNOWN meant
both "no EMA200 exists" and "an EMA200 exists but its label is
withheld". "news" meant three measurements. STALE meant a broker break,
a dead reporter, a closed market and a young feed. ACTIVE meant "inside
its window" and was read as "levels intact". PASSED meant "passed by"
and read as "pass". Every one of these produced a screen that was
right and looked wrong. When two labels on one page seem to disagree,
find the two questions they answer, then name both. Do not average
them into one word.

**Two right numbers with no anchor are a bug.** "21m old" and "6m since
close" for the same bar. "4.56 ATR" and "4.81 ATR" for the same entry.
A value without its timestamp, its reference price, its timeframe and
its scope is not a fact yet. Label the anchor; do not change the number.

**A threshold is never moved as a side effect.** The freshness gate
measures from a bar's open; the naming fix left it there, because
switching anchors widens every window by a bar — a risk change wearing
a tidy-up's clothes (Iron Rule 7). Same for `symbol_news` (still what
the planner gates on) and `entry_dist_atr` (still what the evidence
records). A naming layer that quietly changes a decision is worse than
the confusion it fixes.

**Recorded evidence is never redefined midway.** `entry_dist_atr` feeds
`LaneObservation` and the fill-rate buckets. Changing what it measures
would split a measured population across two definitions and
contaminate every bucket already stored. Add a labelled second number;
never replace the recorded one.

**Historical is a normal state, not a defect.** A brief is written once
per session block and is historical for most of its life. An outlook
is written once a week. The fix is never "refresh harder"; it is
`written at · value at writing · value now · age`, on every card that
can be old.

**Render the branch; do not grep for the words.** v5.14 shipped a 500
on `/chart?symbol=NVDA` because a renamed variable survived inside a
block that only renders for single stocks, and every test rendered
GOLD. Every conditional template block you add gets a test that
ENTERS it. `grep` proves the words were typed. A render proves they
execute.

**A test written from the same wrong model as the code cannot falsify
it.** v4.36's inverted limit logic shipped with a test asserting the
inverted result. Prefer tests that assert a PROPERTY ("the distance
vocabulary is reachable on both sides") over tests that assert a value
the author already believed.

**When the suite catches you, fix the code, not the test.** Twice in
two versions an old test guarded exactly the property being
strengthened ("calendar-wide" in the narrative; the v5.16 phrasing).
Read what the test protects before touching it. Change a test only
when its assertion encodes a mistake, and say so in its docstring.

**Measured, never invented.** Price at writing is measured from stored
candles, not a new column back-filled with guesses. A feed diagnosis
is decided from the cohort in the candle table, not from a hardcoded
session table. When the platform cannot measure something (a broker's
daily break, whether a limit filled), it says CANNOT SEPARATE or
"a broker fact this distance cannot see" — it does not guess.

**Add keys, never rename or remove them** (append-only, Iron Rule 2).
`label`, `state`, `beyond`, `news`, `age_min` all kept their exact
values; `label_state`, `condition`, `side`, `news_dims`, `bar_clock`
were added beside them.

**A state may only persist if its predicate still holds on the newest
closed bar.** ny-v1 set RETEST when a bar earned it and no later bar
could clear it; the explanation was rebuilt from the stale word. The
shape to hunt: a walk that assigns `state = X` in one branch and has
no branch for the bar that contradicts X. The fix is never a clearing
branch — it is a pure function of (facts, explicit memory) evaluated
on every bar, with the explanation generated from the same facts.
Every state on this platform now carries its fact pack; a state without
one is the next v5.24.

**Rendered == computed, by construction.** Decide on the same rounded
figure the page prints (the retest is judged on the 2-dp distance), and
let the invariant checker prove the sentence carries the number. A
template that recomputes a colour from a different field than the word
beside it is the 0.000R-reads-POSITIVE fault.

**Measure "cheap" on the box before believing it.** v5.12's "one cheap
read model" was 2,180 ms on the box — the same aggregation as the Lab.
Cache once for everyone, not once per symbol (`feed_diag._coverage`).

**Secrets never reach chat, logs, templates or commits.** Including the
account registry. Including things that merely look like tokens.

---

### Learned 2026-09-06 → 2026-09-15 (the soak window)

- **A number pattern is not a finding.** Four broker tickets sat 2–60
  numbers from four mirror tickets and the session called the join key
  broken. They were the other account's fills of the same alerts. An
  inference from proximity goes on record as an inference, and the
  probe decides.
- **Name a hypothesis as one, and hand over the command that reads the
  truth before the command that changes anything.** PLAT01: the session
  said "users.phone NOT NULL" from the code path; `\d bot_settings`
  said a stale unique index. The log command went first, and that is
  the only reason the wrong ALTER was never run.
- **Gate the push on the suite's exit code, never on its last line.**
  `pytest | tail -1 && git push` pushed seven failures once; the exit
  code of the pipeline was tail's. Run the suite to a file, read `$?`.
- **Rows written during an incident outlive the incident.** INC-0013
  closed on both sides and the twenty twin tickets are still twins;
  the finding names them until a logged dedupe removes them.
- **A stale UNIQUE index is code ahead of its migration**, the same
  class as a missing column: a write the model allows and the database
  refuses. Compare by column set, never by name — production's stray
  carried the model's own index name.
- **An update by contract is a new row, never an overwrite, and never a
  duplicate.** `exec_update`, `backfill`, `decision_id`: each carries an
  identity so a re-post is one row and a re-evaluation is two.
- **Two witnesses, compared, never merged.** Candles vs executor vs
  broker on the hit check; broker stop vs exec_sl vs print on the board;
  the platform's calendar vs v7's fetch on news. AGREE / DISAGREE / ONE
  WITNESS / CANNOT SEPARATE / NOT MEASURED are the only words.

## 7. HOW THIS SESSION THINKS — the habits, in order

1. **Findings first, then code.** Trace the paste in code. Say what is
   actually wrong, in one sentence, before proposing anything.
2. **Ask which question each number answers.** Then check whether the
   page says so. Most bugs here are a missing question, not a wrong
   answer.
3. **Refuse the inference.** If the fix would let the system conclude
   something from absence, silence, or a single witness, it is not a
   fix. Name the state as unknown and move on.
4. **Keep the decision where it is.** Display fixes touch display.
   Before pushing, prove nothing gates on what you changed (a test
   that parses the source with `ast` is the house pattern).
5. **Small verified diffs over rewrites.** Anchor-safe edits, one
   organ per change, a test that renders the branch, `pytest -q`,
   commit, push, deploy line, expected output.
6. **Write the CHANGELOG as a story of what was wrong**, not a list of
   what was added. Shyam reads it; the next session reads it. "Why
   this exists" comments belong at the top of every new module.
7. **Put every deferred thing in `docs/OPEN_ITEMS.md` with a
   falsifier** ("finding if: ..."). A watch-item without a falsifier is
   a worry. An item deferred in conversation is an item forgotten.
8. **Report faithfully.** If a test fails, paste the failure. If a
   step was skipped, say so. If the pre-change code also fails a test
   (it happened: `test_p2_ai_lab` depends on another module's seed),
   say that and do not claim it as yours or hide it.
9. **Close with a recap that stands alone.** He may only read the last
   message. Lead with the answer; then what changed; then the deploy
   line; then what is still open. No "let me know if".

---

## 8. PASTE THIS AS THE FIRST MESSAGE OF THE NEW WINDOW (v5.161, 2026-10-20 — SUPERSEDED by §16; kept as history)

> You are continuing the PLATFORM session for the Brother Bot / Sniper
> System — the UI side only. Repository `sabuj14eu/Sniper-System`; you
> develop on branch `claude/friendly-euler-rodm28` and open PRs against
> the default branch `claude/brother-bot-trading-platform-58o7gr`, which
> is the box's checkout at `/srv/brotherbot` on Linux box vmi3221804. The
> box runs v5.161 (print it: `docker compose exec -T app python -c "import
> app; print(app.__version__)"`). Before anything else read, in this
> order: `CLAUDE.md` (the laws), `docs/HANDOFF_PLATFORM_SESSION.md`
> (§1–§3, then §11–§14 — the newest addenda, §14 and its 5.157 addendum last and most important),
> `docs/ARCHITECTURE_DECISION_LAYERS_2026-10-14.md` (Shyam's architecture
> order: three layers, parity, fallback, grade rules, shadow plan),
> `docs/OPEN_ITEMS.md` (every entry dated 2026-10-14 and 2026-10-16), and CHANGELOG
> 5.141–5.161. Three systems, three sessions: the platform (you), the
> brain and v7 bot on the Contabo box (another session, "the bot side";
> Shyam relays its messages — never touch `/home/shyam/brain-v2` or
> `/home/shyam/brother_sniper_v7`, never `git checkout` another branch on
> any box; the v7 repo is cloned beside yours and a DRAFT PR of yours,
> sabuj14eu/brother_sniper_v7#14, waits there in shadow mode for Shyam's
> approval of the broker-comment fix), and the MQL5 window building the
> MT5 sensor (BSmt5; contract `docs/ROUTE_API_CONTRACT_2026-10-10.md`
> §MT5 — it still owes `bar_ts`, `fired_at` from TimeGMT, its own version
> string, `atr`, `spread_points`, one post per closed bar).
> Standing workflow Shyam gave on 2026-10-10: do not ask whether to merge
> — run `pytest -q` (the full suite, ~1575 tests; clean the shared SQLite
> first with `rm -f test_brotherbot.db`, never two pytests at once), commit,
> push, open the PR as a draft, wait for CI ONCE in-turn with a bash sleep
> of about four minutes (`get_check_runs` can be stale — confirm a job
> with `actions_get get_workflow_job`), mark it ready, merge it yourself
> with merge method "merge" and the title `Merge pull request #N: <title>`;
> then give him ONE deploy line in exactly this shape: `cd /srv/brotherbot
> && git pull --ff-only && docker compose build --no-cache app && docker
> compose up -d app && sleep 20 && docker compose exec -T app python -c
> "import app; print(app.__version__)" && docker compose exec -T app
> python -c "import urllib.request;
> print(urllib.request.urlopen('http://127.0.0.1:8000/readyz').read().decode())"`
> and say what it must print: the version, then a line starting
> `{"ok":true,"db":true,"schema":"MATCH"` (readiness is read INSIDE the
> container; host :8000 is the `ai-helper` docker-proxy, the platform is on
> host 127.0.0.1:8100). He pastes commands into a terminal: one paste per
> step, no placeholders, every block starts with `cd /absolute/path &&`,
> name the box above the block. Do NOT arm scheduled check-ins or PR
> subscriptions beyond the one CI wait — token cost. Every schema change
> gets a CHANGELOG migration note; the version-marker test ties
> `app/version.py` to the newest CHANGELOG heading, so write the entry
> before the commit. Measure before you move (`scripts.page_timing` on the
> box); a heavy read model is a snapshot, never a request. One word, one
> fact; UNKNOWN is never PASS; two populations agreeing is the standard;
> nothing on the platform dispatches, sets a bot flag, or says GO; real
> money is NO-GO; the macro FINAL holdout stays sealed until Shyam spends
> it once (admin page); no engine is trading-ready and a healthy pipeline
> is not evidence. Confirm you have read the files by telling me, in eight
> lines: the version on the box, the test count, the three arms and the
> three sensor clocks, what `scripts.source_parity` printed on its first
> run and why, the four decisions still owed by Shyam (OPEN_ITEMS
> 2026-10-14 20:20Z), the one item still waiting on the MQL5 window, and
> the two laws from §11–§14 you consider most likely to be tested next.
> Then wait for my first task.

## 9. ADDENDUM — state at v5.95 (2026-09-22/23, written at the end of the LIVE-page session)

Read this before anything above; sections 3–5 describe v5.44.

**What exists now (all on the branch, all deployed to v5.95 on the box):**
- `/live` is THE trade page: one Pine-style STRUCTURAL PANEL per tracked
  asset (structural-panel-v1: Pine's v18.6 pending-box arithmetic transcribed
  and proven to the cent), both limit sides and both stop orders as full
  rows with R multiples, Lots (real) from contract size (GOLD 100 / SILVER
  5000 per point per lot) beside Pine's $1-per-point estimate, MT5 exposure
  per side, HTF LEVELS (1h·24, 4h·40, prior day), the behaviour block
  (behaviour-v1: state · FORMING · LIVE 1m fast read · volatility · session
  · entry model · evidence per asset × behaviour with bias split · WHAT
  WOULD CHANGE IT · WHY NO TRADE), the hierarchy line (PROXIMITY · TRADE
  STATUS · BLOCK REASON · FEED FAULT) and the SIDE VERDICTS strip
  (AGAINST / BLOCKED / ALREADY PLACED / ALLOWED). `/live/journal` holds the
  board, the setup journal and the news pipeline traces.
- Read models: `live_opps` (board + Telegram transition rule, the ONLY
  sender, from the sweeper), `scalp_watch` (GOLD/SILVER, $10–15 filter),
  `combined_context` (FACT / CONTEXT / VALIDATED / RESPONSE never mixed;
  ALIGNED / MIXED / CONFLICT / UNKNOWN; behaviour word in the label),
  `market_behaviour`, `structural_panel`, `news_trace` (pipeline verdict
  split: NEWS PIPELINE / RELEVANCE / DIRECTION / VALIDATION), `market_state`.
- The collector tags every LaneObservation with the behaviour at decision
  time (context JSON). Evidence cells start at n=0 on 2026-09-22.

**Laws learned this session (add to §6):**
- Two words for one fact is the fault to hunt — "VALID SETUP" (alignment:
  approved+fresh) vs READY (planner) disagreed on SILVER; the planner's word
  won. "Understanding" was removed from the news verdict for the same reason.
- A proximity is never a signal: PROXIMITY · TRADE STATUS · BLOCK REASON.
- MT5 exposure blocks BEFORE a valid setup is announced.
- Lots: Pine's estimate is $1 per point per lot; on GOLD that was a 5-lot
  ($5,780) and then a 1-lot ($915) real-money mistake. Lots (real) exists
  because of it. The platform cannot see Shyam's XTB account.
- Two witnesses on display: 15m STALE while 1m arrives = FEED FAULT, said.

**Open, in OPEN_ITEMS:** metals bias validity window (Shyam's decision);
1m feed enablement (done bot-side on 09-23, LIVE 1m row reads); the
09-23 15m feed stop; behaviour thresholds are v1 constants; every entry
model DARK until n≥20 per asset × behaviour; XTB account not reported.

**Costs, said plainly at the end of the session:** the deterministic
layers need no LLM at run time. The AI research lane (BB_AI_API_KEY) can
be left unset with zero effect on the trade page. A paused Claude
subscription pauses only new building; the box keeps measuring.

## 10. ADDENDUM — v5.105 (2026-09-30): the METAL ANALYSIS witness

- `/metal` shows the NRTR Gold/Silver EA's own observed state, from a
  DEMO MT5 on the Windows box, under `ANALYSIS ONLY — DEMO — NOT A TRADE
  SIGNAL`. Door `POST /webhooks/metal/telemetry`; table `metal_telemetry`
  (verbatim, append-only, 14-day retention per metal); read model
  `services/metal_analysis` (rule `metal-analysis-v1`).
- v5.115: `/crypto` and `/forex` are the same read model under rules
  `crypto-analysis-v1` / `forex-analysis-v1` (doors `/webhooks/crypto/telemetry`,
  `/webhooks/forex/telemetry`), and all three boards show the EA asset layer
  (clock, H4 / H1 + BOS / CHoCH, witnesses, vote, news guard, session, smart
  exit, portfolio) as the EA's words — UNKNOWN before metal 1.9 / crypto 1.3.
- The boundary is a test, not a sentence: `tests/test_metal_analysis_5105.py`
  sweeps `app/` for readers (allow-list: webhooks, intel, models/__init__,
  the module), bans decider imports both ways, pins the module's constants,
  and proves the strongest snapshot changes bias / alignment / lane chain
  not at all. A new reader of the table is a deliberate test change.
- Laws it applies: a missing snapshot is UNKNOWN in every row, never a
  direction; the EA's own `fresh: false` beats a fresh receipt; two clocks
  (EA GMT vs receipt) — skew said, never corrected; bar stamps stay raw
  server stamps, labelled; a REAL-account witness is flagged, not hidden.
- Not done, Shyam's: the DEMO terminal on the Windows box (OPEN_ITEMS),
  F7 on the 1.6.0 EA, and the shared-vs-dedicated secret decision.
- Real money: NO GO, and not the page's call (OPEN_ITEMS says what would
  change it).

## 11. ADDENDUM — v5.130 (2026-10-10 night): A SLOW PAGE IS FOUND BY MEASURING WHERE THE DATA IS

**State.** Box on 5.130. /evidence, /hits and the desk's evidence line are
SNAPSHOTS (`app/services/snapshots.py`: computed off the request path by
the sweeper, one shared row in `system_settings` under `snapshot:*`, one
JSON shape, FAILED said with a 3-minute request backoff, no thread under
pytest). The candle push is one read per batch. The desk is 8.8 s (was 29).
Pine alerts valid to 8 Dec (renew by 1 Dec). v7 pushes 200 since today's
secret fix. Council has approved nothing since 08 Oct. The soak shown is
September's until Shyam restarts it.

**The law this night taught, stated once.** Tests passed and the code read
fine while /evidence answered 504 and /hits after it; the test database is
small and the box's is not. So:
- A page's speed is MEASURED ON THE BOX, with its data, as the user sees
  it: `docker compose exec -T app python -m scripts.page_timing` (every
  page, slowest first, the gateway's 60 s as the verdict) and
  `--profile PATH` (one page under cProfile; the repository's own hottest
  functions). Read the profile top-down and move the first service row
  that holds most of the seconds; never move by guess.
- The slow-page log (`SLOW PAGE Ns METHOD path`, anything over 10 s)
  catches what the page list cannot — tonight it caught the reporter's
  candle push, an API path no page list would time.
- A heavy read model that changes once a sweep is a SNAPSHOT, never a
  request. Its page carries "snapshot computed N min ago" (Freshness Law)
  and says COMPUTING or FAILED, never a blank, never COMPUTING forever.
- Four uvicorn workers are four processes: an in-process cache warms one
  of them. Anything that must be warm for every reader lives in the
  database row, not in the process.
- A page that cannot say WHY it is empty is lying by silence: /macro's
  calendar now names WEEKLY FEED SPENT vs PUSHER SILENT vs NEVER HEARD.

**Pending (unchanged, in OPEN_ITEMS 21:20Z entry):** /admin/data 23 s
unprofiled; the desk's remaining 8.8 s; the bot side's new readiness
report; Shyam's soak restart click; ASK-ROUTE-4; TRUSTED_IPS; exit cells
under 20.

## 12. ADDENDUM — v5.133 (2026-10-11): THE MT5 SENSOR IS THE THIRD ARM, AND THE DOOR IS BUILT ON EVERY SIDE

**State.** Box on 5.133. Three arms: v18 (Pine), v7, mt5 (the MT5 sensor,
`system=BSmt5`, `pine_ver=mt5-sensor-<v>`, `payload_schema=2`; Shyam's
decision 2026-10-11, contract §8). Route cells are (route, engine, sensor)
from v7's `sensor_system` (BSv18 · BSmt5 · AUTOLIVE; absent = UNKNOWN,
never inferred). The sensors line carries three clocks: Pine, MT5, the
session caller, plus the independent engine and the alert expiry. The
calendar clock is the FETCH (`feed_fetched_at`), one fetcher per box.
Soak day 1 of 7 from 10 Oct 21:32Z. Real money NO-GO.

**Laws added this window.**
- Two instruments are two populations until the same bars give the same
  signals in both; "same logic, different performance" is the finding.
- A sensor's clock is `TimeGMT()`; a future stamp is CLOCK AHEAD, never
  HEARD; the platform says it on the first row so the hundredth is right.
- A new arm is named at the door (`normalize_system`), before its first
  row; a witness that reads NEVER HEARD is not a finding until it has
  spoken once.
- A shared file beats a shared rate limit: one fetcher per box, whichever
  process succeeds writes the cache, each asks the source at most hourly,
  and a cached re-post says its fetch time so the reader ages it honestly.

**Open on the first BSmt5 post** (OPEN_ITEMS 2026-10-11 21:00Z): read the
sensors line, the route table's sensor column, the duplicates column and
the sensor-version table, in that order.


## 13. ADDENDUM — v5.136 (2026-10-13 night): MACRO ENGINE V1 — THE FEED NEVER CARRIED AN ACTUAL

**State.** Box on 5.135 (deploy line in CHANGELOG 5.135); 5.136 merged
on the branch: one new table `macro_observations` (create_all),
`services/macro_sources.py` (FRED, append-only, revisions as rows,
receipts), `services/macro_engine.py` (indicator facts → components →
four asset contexts → five layers), `macro_engine_snapshot.py` (10 min,
sweeper-warmed), the panel on /macro, `GET /api/v1/macro/engine`,
`scripts.macro_pull`, `BB_MACRO_PULL_IN_APP`. ~1511 tests.

**Laws this release taught.**
- **A column that is always empty is a source question before a parser
  question.** 219 rows, 0 actuals, 45 days: the feed has no such field.
  Say CARRIES NONE from the rows; do not hunt the parser.
- **A recovered number names its source on the row** (`FRED:<id> period
  <d>` · "next release's 'previous', lagged one cycle"); the same row's
  previous or forecast is never promoted to an actual.
- **"Latest" is the newest past row whose figure is KNOWN**, else the
  newest past row, else the soonest scheduled one — the old scan kept
  the oldest row in the window and the board showed 2 Sep on 13 Oct.
- **Partial is a result.** Every component scores over the groups it
  has and prints completeness; every asset renormalises over the
  components it has; UNKNOWN is said per cell and is never contagious.
- **Five layers, never one number**: completeness · assessment · market
  confirmation · track record (n, Wilson) · statistical confidence. A
  score is a weighted reading, never a probability; the page says so.
- **A Fed-style read is a distribution, not a rule**: z against the
  series' own 36 periods; correlated measures averaged inside a group
  before importance weights; context weights only for the binding
  mandate side, printed when applied.

**Pending:** reactions v2 and the time-ordered validation (OPEN_ITEMS
23:40Z); the first FRED pull on the box (network reachability unknown
until pasted); the first BSmt5 post in §8 shape; INC-0043 (bot side).

**Addendum 5.137 (2026-10-14).** Laws from Shyam's first review of the
engine: **one pattern, one measure** (a y/y row never stands in for an
m/m row; `measure_key` decides); **a lagged figure is UNVERIFIED** —
shown, never counted, never calculated; **a source is read
incrementally, with retries, a circuit breaker and a named fallback**,
and its health is shown apart from the economics; **fewer than three
components is PRELIMINARY — UNVALIDATED**, and a preliminary read is
never a recorded call. Next: historical evidence (reactions v2).

## 14. ADDENDUM — v5.141 → v5.156 (2026-10-14, the macro review and the architecture order)

Read this last and trust it over anything above that contradicts it.

**What shipped today (all merged, all deployed through v5.155; 5.156 is the
banner fix at the end of the day):**
- 5.141–5.150: five statuses per macro series; same-period and source-lag
  rules; snapshot rows version-stamped; v7 executor refusals as rows;
  the MT5 EA heard as the third arm; gate/stage line; FLAT reconciliation
  and live-row contradictions; CLOCK AHEAD on the EA (TimeCurrent, UTC+3);
  the bias row names its source and meaning (market_engine EMA stack vs
  journal).
- 5.151 (P0 of Shyam's 13-point macro review): point-in-time vintages
  (`series_as_of`), release-time facts, spreads are MT5 POINTS (Silver
  cost was 1000× too large), decision eligibility is its own word.
- 5.152 (P1/P2): the FINAL holdout SEALED until a superadmin spends it
  once (admin system page, audit-logged, never re-armed); walk-forward
  with baselines, value added, net after cost, MFE/MAE, calibration;
  two statuses in place of CONFIDENCE; forecast records carry model
  version, reference, horizon, expiry, scoring rule; both call recorders
  bounded by `now` (point-in-time).
- 5.153/5.154: the session card has a life (replay of closed candles) and
  then, by Shyam's word, is the OPEN SESSION's quick-look card only; the
  next session brings a new one; earlier sessions fold into a line.
- 5.154 (the architecture order, `docs/ARCHITECTURE_DECISION_LAYERS_2026-10-14.md`):
  Layer B `setup_grade` (A+/A/B/REJECT/UNKNOWN, testable, UNKNOWN never
  converted, A+ needs n≥100), `source_parity` (Pine↔EA per bar, classes
  A–F, VERIFIED needs ≥20 paired bars), `evidence_sources` (Pine alert
  RECEIVED/MISSING, EA18, v7, parity, PRIMARY — EA18 never labelled Pine),
  GET-only feeds under /api/v1/sources.
- 5.155: the audit counts an EA row whatever its event word and one Pine
  alert once across the two mirror arms.
- 5.156: the /macro and /radar news banner is USD-only (an AUD print had
  headed the USD page).

**The facts a new window must not re-learn:**
- The first parity run on the box (20:25Z): GOLD Pine 24 · MT5 0, SILVER
  26 · 0, US100 nothing → NOT COMPARABLE. In 60 days no EA "fired" row for
  these symbols reached the platform under the MT5 arm; 50 Pine alerts
  had no EA witness. Until the EA posts one row per closed bar, EA18 can
  never be primary evidence and no class A/C/F list exists.
- The EA's source is in the external NRTR repo, not in any repo here; the
  live Pine is 18.13 while `pine/` holds 18.12. The alert outage of
  2026-10-02 was the plan's two-month alert expiry (cap 20 alerts).
- Grades A+/A/B/C are assigned ONLY in Pine; v7 has no session gate, no
  spread gate, no trades-per-day cap; v7's outcomes live in
  `learning/trades.jsonl`, never on the decision row.
- v7 draft PR #14 (shadow): `core/trade_quality.py` writes APPROVE /
  REJECT / WAIT / UNKNOWN + AGREE / DIFFER / CANNOT SAY beside every v7
  verdict, gates nothing; GATE-FRESHNESS and GATE-TYPE tags; `chain_stage`;
  `broker_comment` now hashes `"BS_"+sid` (the bridge's real input) —
  identity field, Shyam's approval owed before the bot side deploys.
- Decisions owed by Shyam: Layer C = v7's deterministic engine with the
  council as a SOURCE (the locked no-LLM law) or the council as
  decision-maker (a law change); the TradingView chart feed per asset
  (OANDA vs the broker's) for parity class A; approval of the
  broker-comment fix; the EA's per-bar post fields; when to spend the
  first macro FINAL holdout.

**Addendum 5.157 (2026-10-16, the US10Y paste).** `US10Y` carried two
instruments (T-note PRICE, retired; par YIELD, 1d) and three readers took
the name at its word with the yield's sign. The law: **a name is not an
instrument — classify the bar by two witnesses (level, provenance) before
the sign is applied, and exclude by name rather than convert**
(`services/series_identity.py`, `scripts.series_identity --all` on the
box). Two side-faults from the same paste: alignment counted a STALE
structure (the fact pack now carries each read's freshness) and an
unknown point size was 1.0 (now None). Decision owed by Shyam: convert
directions on note-price bars or keep them excluded (OPEN_ITEMS 00:40Z).

**Working laws learned today, beyond §6:**
- A number produced by the audit is itself an audit of the audit: the
  first parity run found two faults in the tool before it found one in
  the sensors. Print what the input looked like (event words, arms)
  beside every zero.
- A card, a bias, a holdout: everything displayed has a session, a
  source and an expiry, or it is stale shown as ready.
- When two sides changed the same code the same day (v7_status.py), merge
  theirs as theirs and add yours beside it; never replace a contract the
  other side's tests pin (`unsupported` stays ERROR).
- The platform's own survey of another repo is the evidence for an ask to
  that side; the ask names file:line, never "it seems".

**Addendum 2026-11-10 (Crypto Hunter handoff).** The Crypto Hunter window closed its watch; its state, the two
decisions owed, how to read the observation and the opening prompt for a new window live in
docs/CRYPTO_HUNTER_HANDOFF.md §10–§11. The branch `claude/quirky-davinci-8wvfxd` is the box's production branch and
PR #78 now carries every release merged onto it, not only Crypto Hunter.

## 15. ADDENDUM — v5.199 → v5.200 (2026-11-10 night): THE TERMINAL WINDOW, THE REPORTER ALIASES, AND A BACKFILL THAT RAN BEFORE ITS RECEIVER

Read this and §16 before anything above; where they disagree with older sections, these win.

**Where everything is tonight (witnessed, not remembered):**
- The box's checkout at `/srv/brotherbot` tracks **`claude/quirky-davinci-8wvfxd`** — that is the PRODUCTION branch
  now, not the default branch `claude/brother-bot-trading-platform-58o7gr` (the Terminal menu group reached both
  through its own PRs, #96 and #97). Every release PR targets `claude/quirky-davinci-8wvfxd`. The box prints
  **5.200**. CI is green on that head; the full suite is 1744 tests.
- **A second repository exists: `sabuj14eu/DESKTOPINTERFACE` — the SignalMesh TERMINAL**, a cTrader-style
  read-only desktop interface for this platform. It lives on the same Linux box at `/srv/signalmesh-terminal`, runs
  as one container (`signalmesh-terminal`, 127.0.0.1:8090, joined to `brotherbot_default`, ONE uvicorn worker so
  there is one cache), and is served at `https://app.signalmesh.dev/terminal/` by an nginx `location /terminal/`
  that `scripts/setup.sh` inserted. The dashboard's nav carries a one-item **TERMINAL** group pointing at it
  (`app/templates/dash/_base.html`). The terminal signs the user in with the SignalMesh session cookie
  (`bb_session`, verified against `/chart/levels.json`); no token, no second password. Its own handoff is
  `docs/HANDOFF.md` in that repository — read it before touching the terminal.
- The terminal's laws, in one breath: it is GET-only (a test asserts no write verb exists), it recalculates nothing
  (every number is the engine's, with source → timestamp → freshness carried), per-candle `source` is the authority
  for "where did this bar come from" (never a static label), the price contract carries two clocks (last closed 1m
  for the header, the 15m engine reference for the chart, and the drift between them), expired plans are shown as
  expired and never as current levels, instruments are DISCOVERED from this platform's registry (news/state rows,
  signalled symbols, the `SYMBOL_DECIMALS` table plus macro symbols) and probed per timeframe — **every instrument
  SignalMesh stores is drawable; the list and the venue are SignalMesh's, the terminal adds none of its own.**
  Execution (Phase 6) is DISABLED: the broker adapters exist as a dark seam and every `place()` refuses.
- The terminal's update line (after a `git pull` on its branch `claude/vibrant-albattani-kxhfwv`, draft PR #1):
  `cd /srv/signalmesh-terminal && git pull && scripts/setup.sh && scripts/acceptance.sh`. Acceptance runs
  `scripts/verify_parity.py` INSIDE the container against `http://app:8000`, field by field, every stored
  instrument × 7 timeframes, 1m joined on bar timestamp. Last production run before tonight's symbols:
  20 instruments, 1478 checks, 0 FAIL. The nine new symbols (below) are in its registry mirror already; the next
  acceptance run should print 29 instruments and is the first thing to witness.

**What shipped tonight (5.199, 5.200) and what it taught:**
- 5.199: three append-only aliases (DE40 → GER40, BNBUSD → BNB, DOTUSD → DOT) so every IC Markets name the v7
  reporter pushes folds onto a canonical symbol; `tests/test_symbol_aliases_5199.py` asserts all of them. USTEC
  STAYS ON US100 (a rename of a canonical symbol is a migration, not an alias — the bot side accepted this).
- The bot side's 267,846-bar backfill of the three new names ran BEFORE 5.199 was live (its log clock is local,
  ahead of UTC), so the rows landed under the raw names and the canonical series held ~700 live bars each. Found
  from the receiver's table, not from either log. **Law: when two boxes act in one evening, order them by the
  receiver's stamps, never by the pasted log times.** The re-run after the deploy is proven (23:07Z):
  GER40 33,645 · BNB 31,872 · DOT 31,808 · VIX 20,987 bars, newest that minute.
- 5.200: reporter **1.11.0** — the backfill line reads "N candles stored by the platform" (the number was always the
  receiver's count; the word "pushed" was misread twice in one evening). The bot side deploys it to BOTH Windows
  reporter services; the platform's only change is the version.
- VIX: IC Markets' `VIX_Z6` is listed but disabled (0 bars); `VIX_X6` carries bars and is what the reporter sends;
  they roll to Z6 when X6 stops. The `_X6` / `_Z6` suffix strip folds every contract onto `VIX`, so VIX (and DXY)
  is a STITCHED FRONT-MONTH SERIES with a gap at each roll — a property of the series, never to be smoothed.
- The orphan raw-name rows (DE40 33,641 · BNBUSD 31,914 · DOTUSD 31,851) remain; no page reads them; removal is
  `candle_audit.wipe_series` behind its backup-and-depth gate, after the canonical series is proven deeper.
  OPEN_ITEMS 2026-11-10 carries it.
- A test that pins a calendar date rots: `test_exit_replay_5122` went red on a docs-only commit because its journal
  trade fell out of the `/v7` page's 60-day window. Fixed by dating from today (PR #101). **Law: a fixed date in a
  test is a clock with no witness; build fixtures relative to now, on the timeframe grid.**
- PR workflow tonight, unchanged from §8 except: PR subscriptions ARE used (the GitHub event wakes the session;
  no bash sleep, no polling) and the deploy line ends with the version print only. Shyam runs a read-only witness
  block first (LIVE BEFORE COMMAND, CLAUDE.md).

**Not from this reporter, decided:** DOGE is not offered by IC Markets; LINK there is a Norwegian stock. Any other
venue's candles for them (the Crypto Hunter's Binance feed, say) are a separate decision and would carry that venue
in `source`.

## 15b. ADDENDUM — v5.201 (2026-11-11): THE READ API NAMES ACCOUNTS AND ATTRIBUTION; THE TERMINAL IS AT 2.4.0

- **5.201 (PR #104, witnessed on the box 2026-11-11):** `GET /api/v1/accounts` — one row per `mt5_accounts` row,
  columns verbatim, never summed, no credential; `/api/v1/trades` rows gain `ticket`, `account_login`, `signal_id`
  (the attributed signal's public id or null — read from attribution-v1's link, never inferred) and `comment`;
  `/api/v1/signals` rows gain `reason`, `market_structure`, `outcome`. No schema change, no reporter change.
  `/portfolio` is unchanged and stays the total. Why: the terminal's production acceptance found two MT5 accounts
  that could only be shown as one combined sum, and a trade→signal link no API reader could see.
- **The terminal moved from 1.0.0 to 2.4.0 in one day** (`sabuj14eu/DESKTOPINTERFACE`, PRs #4–#8 into
  `claude/vibrant-albattani-kxhfwv`): a resizable workspace, a phone layout, a version shown from the build, signal
  information with a five-stage lifecycle, per-account panels, the latest brain plan and desk lanes, a display-only
  forming bar read from this platform's `/chart/candles.json` with the user's own session cookie, and Smart Money
  Concepts overlays that are the terminal's own display-only studies. It is still GET-only and still executes
  nothing. Its handoff (`docs/HANDOFF.md` there) and release history (`docs/RELEASES.md`) are current.
- **The terminal now reads one session-cookie route of this platform: `/chart/candles.json`** (the live bridge
  proxy), every 2 s per open chart, sharing one upstream read for 1.5 s. If that route's shape or auth changes,
  the terminal's forming bar goes to its fallback (built from stored 1m bars) and says so; nothing else breaks.
- **Law, re-learned twice that day: a merged PR is not a deployed release.** Shyam ran the update line before the
  merge and saw no change, twice. Say the order every time: merge, then the line, then read the version on screen.
- **What is open and whose it is:** `docs/OPEN_ITEMS.md` 2026-11-11. The two next jobs each have their own opening
  prompt in **`docs/NEXT_WINDOW_PROMPTS.md`**: (A) the performance and source audit, read-only until Shyam approves
  a proposal; (B) the dashboard on a phone, presentation only. One window each.

## 15c. ADDENDUM — v5.202 (2026-11-19): THE RESEARCH LAYER'S DOORS; MERGED (pull request 106) AND DEPLOYED — the box printed 5.202 and the bot side read five of the six routes OK at 00:22 UTC

Read this after §15b; where it disagrees with older sections, this wins.

- **A third reader exists.** The bot side built `brother_sniper_v7/evidence_layer` (2026-11-18): a read-only
  research layer that GETs this platform's evidence with the brain secret, records an assessment beside each desk
  lane and v7 decision row in its own store, and can reach no webhook, bridge or executor. Its proposal and its
  message to this window are in `sabuj14eu/brother-developer` `docs/` (2026-11-18). It reads us; we never read it.
- **5.202 is on `claude/quirky-davinci-8wvfxd` (merge `80aac74`) and on the box.** It opens
  `market/desk` and `market/snapshot` to the read secret (`caller_scope` says exposure is UNKNOWN for that
  caller), adds four GETs in `app/routers/api_evidence.py`, makes each desk lane read its OWN engine's history
  (`desk.lane_history`), puts the learned feed clock's word beside DATA_STALE (`desk.stale_context`), and adds
  `evidence-verdict-v2` beside v1. CHANGELOG 5.202; the suite is 1795 tests. `evidence/lanes` has not been read
  on the box by anyone yet. **Witness the box before any next deploy line (LIVE BEFORE COMMAND).**
- **5.203 (same day, built after the deploy of 5.202): the VERDICT BOARD.** Shyam asked for v2 in its own box
  under the desk lanes. `desk.verdict_board` — eight cells (four engines × two setup classes), v1 beside v2, what
  v2 changes — rendered on `/desk` and handed out as `verdict_board` on `market/desk`. It is `lane_history` +
  `history_verdicts`; nothing reads it. It compares WORDS, not performance (OPEN_ITEMS). The Terminal window's
  opening prompt to show all of this is `docs/NEXT_WINDOW_PROMPTS.md` §C. **Whether 5.203 is merged and on the
  box is not recorded here — witness it.**
- **Our reply to the bot side:** `docs/MESSAGE_TO_BOT_SIDE_2026-11-19.md`. **What is open and whose:**
  `docs/OPEN_ITEMS.md` 2026-11-19 — the reporter's last bar (Shyam's yes; spec in
  `docs/REPORTER_LAST_BAR_SPEC_2026-11-19.md`), the two reaction ledgers (Shyam's go; spec in
  `docs/REACTION_LEDGERS_SPEC_2026-11-19.md`), v2 on three more pages, the `_plan` handle in API-key payloads,
  `stale_inputs` in the macro engine, the opinion headline classed CRITICAL, the VIX roll marker.
- **Laws this release re-learned:**
  - **A finding handed over as "display only" is traced one function further before it is believed.** The wrong
    population on the Measured history row also chose UNPROVEN or PLAUSIBLE.
  - **A page cursor over rows that share a stamp has two parts.** One resolve sweep stamps many rows with one
    instant; `since` alone repeats or skips at a page edge. And a tape is paged in the order rows were RESOLVED,
    not born.
  - **A test client that is handed both a query string and `params` sends only `params`.** A paging test passed
    while testing nothing; assert the page COUNT, not only the rows.
  - **A list named for its opposite is the fault to hunt** — `stale_inputs` holds the figures left OUT.
  - **A new caller starts without the old leak.** The brain caller never receives the snapshot's private handle;
    removing it from readers who already hold it is a separate decision.

## 15d. ADDENDUM — v5.204 (2026-11-19): TURNING POINT REOPENED — THE RECORD PAGE AND THE ANALOG CHALLENGER; BUILT, NOT RUN

- Shyam asked for his "forecast card" to be finished and then for "better than Kronos". The card had been stopped
  by its own P1 verdict (NO ROBUST EDGE, 2026-11-06), so what was built is (1) `/turning-points`, the stored rows
  and verdict recomputed from `tp_calls`, with the three gates a card needs; (2) sampler `analog`
  (`turning_point/analog.py`, revision `analog-v1-49c89ab3c554`) — nearest past states of the same symbol, their
  real futures as the 32 paths — through the same harness as a new population. CHANGELOG 5.204.
- **5.204 was merged (pull request 108, `58f0f5a`) and the box printed 5.204 on 2026-11-19 ~22:59 UTC; the page
  rendered 119 live rows (not 120 — OPEN_ITEMS).** That was true then; witness it again before any command. The analog model has not
  run on real candles; the order of runs owed is OPEN_ITEMS 2026-11-19 (TURNING POINT). Do not describe it as
  better than Kronos until a cell holds on its holdout; the expected verdict is NO ROBUST EDGE.
- **2026-11-20: 1h is CLOSED for both models.** Analog on the nine core symbols: 15 of 16 judged words no edge;
  the one candidate (BTC TOP, +0.09 on n=112) had its holdout spent once and did not hold (+0.03 on n=33).
  5.207 makes the page say so (CANDIDATE FAILED ITS HOLDOUT; confirmation is the SAME word; built as 5.205,
  renumbered when 5.206 — the other platform window's lane cells — merged first). Whether 5.207 is on
  the box is not known from this file. Open and written in OPEN_ITEMS: US100 1d holds more bars than calendar
  days and three 4h series stop near 20,000 bars — check the series before any longer-timeframe test.
- Law met again on the way: a word that fires on every point can never beat its base rate — a test fixture of 30
  TOP rows read NO ROBUST EDGE, correctly. The lift is measured against what happens anyway, never against 50%.

## 15e. HANDOFF — 2026-11-20 (v5.207): THIS WINDOW'S THREAD IS FINISHED; THE NEXT WINDOW'S PROMPT IS `docs/NEXT_WINDOW_PROMPTS.md` §D

- **State witnessed at handoff (Shyam's paste, 2026-11-20 ~12:55 UTC):** the box tracks
  `claude/quirky-davinci-8wvfxd` and prints **5.206**; `Caddyfile` is modified locally and `.env.bak-2026-08-30`
  is untracked (both untouched by every release since 5.204). **5.207 was on pull request 109 with Shyam's "merge
  109" given and CI running — whether it is merged and deployed is NOT known from this file.**
- **Finished here:** `/turning-points` (5.204), the `analog` sampler, the runs on the box, the BTC holdout, the 1d
  family, the page's holdout word (5.207), the message to the bot side that started the US100 diagnosis. Price-
  pattern forecasting is closed on 1h and 1d — OPEN_ITEMS 2026-11-19 (TURNING POINT) holds every number.
- **Two platform windows were active at once on 2026-11-20** and both built the next version number. The rule
  that came out of it: fetch and merge the base before bumping; the number is taken at merge time.
- **What the next window may pick up, on Shyam's go only:** the model-free "sell the rally in a downtrend" study,
  spec before numbers. Everything else open belongs to the other window. The opening prompt is §D.

## 15f. ADDENDUM — v5.208 (2026-11-20, after the handoff above): THE ANALYST LEDGER, AND A SPEC FOR "MARKET OUTLOOK"

- Shyam came back to this window after §15e with a new ask ("we need some prediction", a pattern trader on X).
  **Built: `/analyst-ledger` (5.208, one new table `analyst_calls`, rule `analyst-ledger-v1`).** Written, not
  built: `docs/MARKET_SCENARIOS_SPEC_2026-11-20.md`. **Whether 5.208 is merged and on the box is not known from
  this file.**
- Two rules of the codebase a new window will meet on this job: the word "outlook" is the brain's weekly/monthly
  thesis (`outlooks`, `outlook-v1`), and a "confidence" word is refused by name there — counts stand in its place.
- **5.209 (same day): phase S1 is BUILT — `/market-outlook`**, three questions from closed daily candles
  (`services/market_scenarios.py`, rule `market-scenarios-v1`). 5.208 was merged (pull request 111, `afa98fc`);
  neither 5.208's nor 5.209's deploy is witnessed in this file. The page deliberately answers "where HAS price
  been heading" — do not let a later window quietly change that to "will" without phase S3's counts.
- The one design idea worth carrying: **a chart pattern detected by a fixed rule is a call made by a rule**, so
  it is scored by the same function as an analyst's call (target first / invalidation first / expired; mean R
  against zero; the coin's expected hits on the same levels). One scoreboard for people and for patterns.

## 15g. FINAL HANDOFF OF THIS WINDOW — 2026-11-20 evening (v5.209 merged and deployed: the box printed 5.209)

- **Merged on Shyam's word:** pull request 111 (5.208, Analyst Ledger, `afa98fc`) and 112 (5.209, Market Outlook,
  `ecccd3e`). **Witnessed on the box at about 20:10 UTC: 5.207**, branch `claude/quirky-davinci-8wvfxd`, serving.
  The deploy line for 5.209 was handed over after that paste (a `pg_dump` to `backups/pre-5.209-…`, pull, rebuild);
  **Shyam's paste after it ends `5.209`** (build finished, app container started). The backup's size line and
  the head after the pull were above what he pasted and were not seen; the three pages have not been opened yet.
- **Shyam's plan: wait a week, then read results.** What a week can show and what it cannot is written into
  `docs/NEXT_WINDOW_PROMPTS.md` §D, with the two things he was asked to record (the outside call, and the
  system's own daily reading as ledger rows — the Market Outlook page keeps no history, so the ledger is the
  only way this week's reading can be checked next week).
- **Everything this window built, in order:** `/turning-points` (5.204) · the `analog` sampler and its runs —
  1h and 1d closed, NO ROBUST EDGE (5.204–5.207) · `/analyst-ledger` (5.208) · `/market-outlook` (5.209) ·
  `docs/MARKET_SCENARIOS_SPEC_2026-11-20.md` (S2–S4 not built). The other platform window owns the US100 repair,
  the trading audit, the desk's seconds, the reporter fix and the reaction ledgers.
- **Nothing is being watched.** Shyam asked that pull requests are not babysat; no subscription or scheduled
  check is left running from this window.

## 15h. AFTER THE FINAL HANDOFF — v5.210 (2026-11-20 night): THE SYSTEM RECORDS ITS OWN CALLS

- Shyam saw 5.209 live and said what he wants: Market Outlook yes; typing other people's calls no — "this system
  should do alone"; Turning Point yes but "what price are they talking about". **5.210** answers all three:
  rule `system-daily-call-v1` (the sweeper writes one symmetric ±1 daily-ATR call per asset whenever the daily
  structure reads UP or DOWN), a fourth box on Market Outlook with the counted record, plain words and real
  prices on Turning Point. **Whether 5.210 is merged and on the box is not known from this file.**
- **Also in 5.210:** three read routes for the Terminal (`app/routers/api_outlook.py`) and the Terminal window's
  opening prompt, `docs/NEXT_WINDOW_PROMPTS.md` §E. Plain language became a written requirement for every page
  (same file, §D) — Shyam asked for pages a non-quant can read; plain does not mean vague and relaxes no law.
- **This replaces the manual routine written in §15g and in NEXT_WINDOW_PROMPTS §D** (recording the system's
  reading by hand): nobody types anything. The outside-analyst form remains, optional, and he does not want it.
- Two things found on the way, both in OPEN_ITEMS: US30, EURUSD and USDJPY daily carry the same doubled bars as
  US100 (four of nine core assets read UNKNOWN until the repair), and the backup check handed over with the
  deploy sorted by name, so tonight's backup is still not witnessed.

## 15i. HANDOFF OF THE BOT-SIDE / TERMINAL WINDOW — 2026-11-21 01:10 UTC (the box prints 5.212; the next prompt is `docs/NEXT_WINDOW_PROMPTS.md` §G)

- **What this window was:** the platform window that answers the bot side and the Terminal window. Releases, all
  merged on Shyam's word and each witnessed on the box by his paste: **5.202** (evidence read routes; `market/desk`
  and `market/snapshot` open to the read secret), **5.203** (the verdict board, V1 beside V2, under the desk
  lanes), **5.206** (`lane-cells-v1`: the desk reads lane history from a snapshot), **5.211** (Apple and
  Anthropic beside NVDA), **5.212** (a cell's STALE is age, 30 minutes; the ANT 4h correction).
- **Closed, with proof in OPEN_ITEMS:** BOT-P0-1 and BOT-P0-2 · the Apple and Anthropic back-fill (39,219 bars,
  equal on both sides) · the v7 count (114 against 116) · the Terminal at 2.11.0 with prompts E and F done.
- **NOT CLOSED — two jobs, both counted, both waiting for Shyam's go** (OPEN_ITEMS 2026-11-21 01:10 UTC):
  1. **The candle repair.** 26 series (13 instruments, 1d and 4h): 19 are pure copies (11,855 rows), 5 need a
     back-fill before anything is removed, DXY has 47 rows to look at, and 800 rows carry no offset. The next
     step is one read-only proof block (in §G, tested locally). The repair tool is specified, not built.
  2. **v7 attribution by ticket.** 118 of 121 trades join; the comment key agrees on all 81 where it exists.
     Six questions are with the bot side (`docs/MESSAGE_TO_BOT_SIDE_2026-11-21_C.md`).
- **Waiting for Shyam's yes or no:** the reporter's last bar (seen three times), the two reaction ledgers, the
  Terminal's change B, the `NVDA.NAS` alias, brief and headlines for AAPL and ANT, `_plan` in API-key payloads.
- **Measured, not fixed, his decision:** v7 route `auto-live-v1` since 10 October: n=60, 28.3% (18.5–40.8),
  break-even 41.4%, net −436. EARLY by the Evidence Law. The desk page's remaining seconds
  (`combined_context` 8.2 s, the adaptive card 4.8 s, lane chains 3.9 s).
- **Pull request 119** (docs only) carries this section and §G. It is merged only on `merge 119`; it needs no
  deploy. **Nothing is being watched:** no subscription and no scheduled check is left from this window.
- **ADDED 02:00 UTC — THE BROKER'S CLOCK FOLLOWS NEW YORK (bot side's doubt; their log and our reporter code support it).** Conversion through `Europe/Athens` is one hour late for about four weeks of every year. **The candle repair above is FROZEN** behind it; the audit's "right stamp" has the same fault. Witness two is a read-only block handed to Shyam. OPEN_ITEMS, top entry; §G JOB 0;
  `docs/MESSAGE_TO_BOT_SIDE_2026-11-21_D.md`.
- **ADDED 13:30 UTC — 5.213 IS BUILT** (the clock rule, reporter 1.12.0 with the last bar and the three account fields, the audit on the same calendar). Not merged, not deployed when this was written. Shyam's decisions and a counting fault in our lane cells (n is bars, not plans) are in OPEN_ITEMS, top entry.
- **What this window would tell the next one:** every number above came from a paste, not from a document.
  Twice a sentence was written before its count (ANT's lanes; "wipe and back-fill" for instruments the terminal
  cannot serve again) and both times the count changed the plan. Ask for the count first.

## 15j. HANDOFF — 2026-11-21 evening (5.216 merged): ONE DAY, FIVE RELEASES, AND WHAT IS LEFT. The next prompt is `docs/NEXT_WINDOW_PROMPTS.md` §H; §G is done

- **What happened on 21 November, in order.** The bot side doubted the broker's calendar before a repair ran;
  two witnesses confirmed it (New York + 7 h, not Europe). **5.213**: one clock rule (`broker_clock`), reporter
  1.12.0 (calendar, last bar before a break, account fields). **5.214**: lane cells by plans (`lane-cells-v2`,
  beside v1), `market_status` on the market routes, reporter 1.12.1 (a tick must advance). The bot side
  back-filled 211,493 bars on 1.12.1. **5.215**: the repair tool; Shyam ran it — 36,623 proven copies removed,
  every right-stamp row unchanged. **5.216**: `display_state` (the feed's LIVE is not the market's OPEN) and the
  repair judging rows beside a clock change.
- **Witnessed on the boxes (pastes, all in OPEN_ITEMS of that date):** the platform printed 5.213, 5.214, 5.215;
  reporter 1.12.1 on both Windows services; the three account fields arriving; the week's last bar stored; 24 of
  26 series REPAIRED. **NOT witnessed when this was written: 5.216 on the box, and runbook steps T1–T3.**
- **Three things this window got wrong and said so (read them; they are the lessons):** the first repair plan
  judged twins by the wrong calendar; "trade times were one hour late" (they never used the broker calendar); the
  first recount keyed a plan on entry AND stop (the stop moves with ATR every bar). Each was caught by the OTHER
  side or by a count, before anything was deleted.
- **One rule was bent, on Shyam's instruction to work without a window:** deploy lines were handed over as
  self-checking blocks (they verify branch, running version and, where a backup is taken, its size, and print
  STOPPED) instead of after a witness paste read back by a window. `docs/RUNBOOK_2026-11-21.md` holds every block.
- **What is left is in OPEN_ITEMS, top entry, as one list with whose it is.** Shortest version: T1–T3 on the box;
  the other instruments' 4h and 1d (back-fill, then the same tool); 1h and below needs a written plan and is
  not built; the WHY row's tick still follows the bar count; DXY's 47 rows, the stop finding, pull request 14,
  the bridge and the ticket join are Shyam's decisions; the reaction ledgers come after GOLD, SILVER, BTC and ETH.
- **Nothing is being watched.** No subscription and no scheduled check is left from this window.

## 15k. ADDENDUM — v5.217 (2026-11-21 late): SOURCE CARDS (`/sources`); the v7 ticket join exists at READ TIME only

- **What was built.** One read-only page, one card per trade source (CHANGELOG 5.217; `services/source_cards.py`).
  GROUP A demo (six named cards, money), GROUP B paper (the four lane engines by plans, R), GROUP C not a source.
  Win rate always beside its Wilson interval and its break-even; no colour, no total, no rank; UNKNOWN is a value.
- **The join.** `v7-ticket-join-v1`: v7 decision row `order_id` = `trades.ticket`; comment confirms or refuses;
  unmatched tickets kept and listed. **It writes nothing.** Shyam's yes covered this page. The stored form
  (attribution-v1's second v7 key) is still open and still his decision — do not assume it was done.
- **Where the window started, and the trap in it.** The session was opened on the repository's DEFAULT branch
  (5.201, 55 commits behind). The box's branch is `claude/quirky-davinci-8wvfxd`. Found by listing remote heads
  and their versions before reading any document. Do the same: `git ls-remote --heads origin`, then the version
  on each of the newest three.
- **The ask and the spec disagreed on GROUP B** (four "desks" that do not exist as plan sources). Built to the
  spec, said to Shyam in the first line of the report, recorded in OPEN_ITEMS. When a relayed summary and the
  document it cites differ, the document is the spec and the difference is reported, never silently resolved.
- **Not witnessed:** 5.217 on the box. The first read is the five "finding if" lines of the OPEN_ITEMS entry.

## 15l. ADDENDUM — v5.218 (2026-11-21, 21:45 UTC; first written as 22:10): THE NEW PAGE ANSWERED 500 ON THE BOX; A CARD ONLY THE BOX DRAWS

- **The fault.** `/sources` failed on its first load on the box. One card (the session caller's) exists only
  when its rows are mirrored; it was hand-built, lacked a key, and no test or screenshot had ever drawn it.
- **The law it cost.** A branch that depends on rows existing must be SEEDED in a test before the page is called
  tested. "Every card renders" was said of a database I wrote myself. And one shape per kind of object: a dict
  written by hand beside a builder is the next missing key — complete it against the builder's own shape.
- **The tool that would have caught it, now in the tests:** render the page's template under Jinja's
  `StrictUndefined`. Default Jinja turns a missing attribute into a silent blank in an `{% if %}` and into a
  crash in a `format` — the first hides the fault, the second ships it.
- **State:** 5.218 built and merged on Shyam's standing word for this page; not witnessed on the box.

## 15m. ADDENDUM — v5.219 (2026-11-21, 22:43 UTC; first written as 23:00): A SECOND ENGINE BEHIND ONE DOOR; REGISTERED IS NOT ARMED

- **State.** Shyam decided: v7 trades the lane plan directly on demo (`lane-live-v3`, armed), `auto-live-v1` dry.
  `/sources` has seven demo cards (A7 is the lane engine). 5.218 was never deployed; 5.219 carries it. Not
  witnessed on the box.
- **The word that carried two facts.** `independent_engines` on the heartbeat is the gate's list (REGISTERED).
  ARMED or DRY is another switch the heartbeat does not send. 5.217 printed ARMED for the first. Found by reading
  the bot side's `core/v7_status.py` and `lane_live.py` before writing the card they asked for — the message
  said "the auto-live-v1 card reads PAUSED" and nothing the platform stores could have said so.
- **A declared state is allowed only marked as one.** `DECLARED_ARM` holds who said it and when; the card prints
  `… — DECLARED, NOT MEASURED`, and a declared pause is withdrawn by a later row. Delete the constant when the
  heartbeat carries `engine_arm` (asked, note O).
- **His decision went against this side's advice (shadow first). It is his, on demo; record it, build for it,
  do not reopen it.** The card will say what the trades say.

## 15n. ADDENDUM — 2026-11-22 (00:36 UTC): THE CORRECTED REPORTER FAULTED SIXTEEN DAILY SERIES BY BEING RIGHT; AND A TIME IS READ, NOT ESTIMATED

- **What happened.** Reporter 1.12.x re-sends the last 100 bars of every series each cycle. With the right
  calendar, the bars of the newest gap week (25 Oct – 1 Nov) got a new stamp and landed beside the old rows:
  two daily bars on 5 or 7 days for sixteen instruments. The Terminal found it on Market Outlook. Witnessed by
  dates, dry run, apply (200 removed) and an after-check: OPEN_ITEMS, the four entries of 2026-11-22.
- **The lesson.** When a writer's KEY changes for a range it still re-sends, ask what the re-send does to rows
  already stored: a corrected stamp is a new key, so "idempotent upsert" stops being idempotent for exactly the
  rows that were wrong. Nobody asked that on the day 1.12.0 went live.
- **A reading is announced as a reading, with the block that can refute it.** The Terminal offered two readings
  (the gap week; twins being made now). The counts 5 and 7 pointed at the first; the dates settled it. Both the
  prediction ("5 or 7 copies; a large NO PARTNER count; the tool will still say NOT YET") and its check were
  written down before each paste.
- **What the paste showed that nobody asked for mattered more than the answer:** US10Y (half its rows on a wrong
  hour — held) and three raw-name series (known since 10 November; I reported them as new and corrected it).
- **A time is read from a clock.** I wrote estimated times on entry headings for hours; two were in the future.
  `date -u` before a heading, every time; the commit time is the witness afterwards.

## 15o. FINAL HANDOFF OF THIS WINDOW — 2026-11-22 00:51 UTC (5.220 built; merge and deploy follow). The next prompt is `docs/NEXT_WINDOW_PROMPTS.md` §I; §H is done or carried

- **What this window shipped, in order (21–22 November):** 5.217 Source Cards (`/sources`) · 5.218 the fix for
  its 500 on the box · 5.219 the lane engine's card (A7) and REGISTERED-is-not-ARMED · the repair of sixteen
  daily series the corrected reporter had doubled (a tool run, no release) · 5.220 `sender` on the trades route.
- **Witnessed on the box (pastes in OPEN_ITEMS):** 5.217 (by its error log), 5.219 (`running 5.219`), the twin
  days by date, the dry run, the apply (`deleted 200`), the after-check (`DXY 32, US10Y 101`).
  **NOT witnessed when this was written: 5.220 on the box; `/sources` seen by eye on 5.219 or later; Market
  Outlook writing calls for the sixteen; the Terminal's own confirmation.**
- **Four faults of this window, each said at the time (read them; they are the lessons):** the page answered 500
  because one card existed only on the box (15l) · ARMED was printed for "registered" (15m) · a commit was
  pushed with a failing clock-dependent test because the test run and the commit were one chained command ·
  five entry times were estimated instead of read from a clock (15n).
- **Decisions Shyam made in this window:** the ticket join for `/sources` (read-time) · merge after finish ·
  v7 trades the lane plan directly on demo, no shadow (against this side's advice; recorded, not reopened) ·
  the repair of the sixteen (his running of the block) · "Build sender".
- **Waiting for his word, unchanged:** US10Y · DXY's 47 rows · the ~97k raw-name rows · storing the ticket join
  in attribution-v1 · the stop finding · the bot side's pull request 14 · the bridge hand-over.
- **Nothing is being watched.** No subscription and no scheduled check is left from this window once 126 is
  merged.

## 15p. AFTER THE FINAL HANDOFF — 2026-11-22 01:39 UTC: 5.220 on the box; `engine_arm` exists; US10Y was never a repair case

- **State:** the box prints 5.220. The bot side's v7 `50b7638` sends `engine_arm` and `engine_last_run` on the
  heartbeat and seven new keys on rows that placed an order. Their back-fill for fifteen instruments is with
  Shyam. VIX: our yes, with conditions. US10Y: off the list.
- **The fault, and it is the window's recurring one:** I characterised US10Y from a tool's output ("half its rows
  on a wrong hour") and asked the other side about it, when `series_identity.py` and `RETIRED_SYMBOLS` in this
  repository already explain it. Before writing a sentence about a symbol: `grep -rn "<SYMBOL>" app/` first.
  A tool's word about a series it was not built for is not a finding.
- **§I's job list gains, at the top:** read Shyam's paste of the receipt block (OPEN_ITEMS, newest entry); then
  the small release named there (delete `DECLARED_ARM`, print `engine_last_run`), on his word.

## 15q. ADDENDUM — v5.221 (2026-11-22 01:49 UTC): TWO HELD DECISIONS BECAME TWO TOOLS, NOT TWO DELETE STATEMENTS

- **State:** `engine_arm` witnessed arriving; 5.220 on the box; 5.221 built (the repair's `--rule`, and
  `remove_raw_name_series`). Shyam's word: finish DXY's rows and the raw-name rows. Nothing deleted yet.
- **Why a release for 47 rows and three dead names:** a deletion that the existing tool cannot prove is exactly
  the one that gets typed by hand at two in the morning. Widen the tool, explicitly, for one named series at a
  time, with the values it supersedes printed first; keep the default untouched and tested equal to itself.
- **Next:** read the two dry runs with him before either apply; then §I's list.

## 15r. HANDOFF — 2026-11-22 12:03 UTC (5.222 built): THE CLEAN-UP IS A RUNBOOK OF EIGHT STEPS; READ `docs/RUNBOOK_2026-11-22.md` FIRST, THEN §I

- **Where things stand.** On the box: 5.221. Built and merged after this note: 5.222. Read with Shyam: the
  heartbeat's `engine_arm`; both dry runs (DXY 47; raw names 97,243 copies + 163 only copies). Done by the bot
  side: the fifteen back-filled. **Not run when this was written: every step of the runbook.**
- **The next window's first job** is that runbook: witness the box, ask which steps Shyam has run, read his
  pastes of S5 and S7 before S6 and S8. Then `NEXT_WINDOW_PROMPTS.md` §I as written (it predates 5.221–5.222:
  add `engine_arm` received, US10Y off the list, DXY and the raw names decided).
- **What this last stretch taught.** A tool's refusal is information: the 163 rows it would not delete turned
  out to be the only copy of their bars. The answer to "the tool will not do it" was never a hand-written
  DELETE — it was to ask what the leftover IS, and then build the smallest explicit option (move, not delete).
  And read the clock: ten hours passed between two of Shyam's messages and only `date -u` said so.
- **Nothing is being watched** once 128 is merged.

## 15s. LAST WORD OF THIS WINDOW — 2026-11-22 12:20 UTC: WHAT RAN, WHAT DID NOT, AND ONE THING THAT RAN OUT OF ORDER

- **Ran, witnessed:** DXY (47), the fifteen (11,910; 22 left on BTC 4h and GOLD 4h), 5.222 merged.
- **Not run:** S1 (deploy 5.222), S3 (raw names), S7 and S8 (VIX). The runbook's first lines say so.
- **Out of order:** the VIX backup came back 20 rows fat — the back-fill it was meant to precede had most
  likely run already. The condition "back up first" was mine and I did not make it mechanical: nothing stopped
  one block running before another. What saved the compare is that an older backup already held VIX. When an
  order matters, the later block must CHECK for the earlier one's file and refuse without it.
- **Shyam pastes several outputs at once, sometimes interleaved, often only the last lines.** Separate them by
  their own first words (`running`, `DRY RUN`, `APPLY`, `STOPPED`) before reading any number, and say which
  blocks you could NOT see.

## 15t. ADDED 12:47 UTC, 22 Nov — VIX IS ONE ROW FROM DONE; A NOTE IS OWED TO THE BOT SIDE; TWO OF MY NUMBERS WERE OFF

- **Where it stands:** `docs/OPEN_ITEMS.md`, top entry. Next blocks: `docs/RUNBOOK_2026-11-22.md` S9 (read-only,
  paste back) and S10 (the last VIX row). S1 and S3 were NOT seen in any paste; S9's first two lines say.
- **Owed:** one note to the bot side after S9 — the dates of the 22 rows, and the tool's PER SERIES lines as
  printed for DXY, LTC, SOL, XRP. Do not write it from memory of earlier pastes: their layer acts on the lines.
- **Two expectations of mine missed by a little** (VIX compare: 525 unchanged, not 527; VIX repair: 19, not
  20). Both had the same cause — a back-fill re-sends a bar with the terminal's CURRENT tick count, so volume is
  not stable across pushes while prices are. When predicting a "five identical values" count after a
  back-fill, say "up to N" and name volume as the reason for any shortfall.
- **A prediction I did not make, on purpose:** whether the 22 rows on BTC and GOLD 4h are older than the bars
  pushed. The terminal holds older bars (1,526 and 374), which makes "depth" possible and proves nothing.

## 15u. ADDED 13:01 UTC, 22 Nov — THE CLEAN-UP IS DONE BUT FOR 22 ROWS, AND THOSE WAIT ON THE BOT SIDE

- **State:** 5.222 on the box; raw names 0; every 1d clean; every 4h clean except BTC (17) and GOLD (5).
  `docs/OPEN_ITEMS.md` top entry has the dates and the reason; runbook S11 is the last block, after the bot
  side's deeper push (`docs/MESSAGE_TO_BOT_SIDE_2026-11-22_E.md`, D).
- **A block can ask the wrong question and still print a tidy line.** S9 counted "older than our oldest
  right-stamp bar" to test depth. Our oldest right-stamp bars came from the old reporter, so the line read 2
  and 0 while the true answer was 17 and 5. What settled it was an outside number (the terminal's print of the
  oldest bar pushed) and a count from the calendar that reproduced the 22 exactly. Before a block prints a
  verdict, ask what a series would look like if the verdict were the other one.
- **Do not widen a repair into a back-fill.** Gold's terminal history starts 1998; ours 2002. The ask to the
  bot side stops at the rows being repaired.

## 15v. ADDED 14:48 UTC, 22 Nov — THE LAST BLOCK IS WITH SHYAM; A NOTE THAT ARRIVES AFTER THE ACT IT LIMITS LIMITS NOTHING; A FINDING IN THE FACTORY

- **State:** `docs/OPEN_ITEMS.md` top entry. The last block (runbook "S11 AS HANDED OVER") is not pasted back.
  When it is: read it, then write ONE note to the bot side with the PER SERIES lines as printed.
- **Note E set a limit ("not 1998–2002") and the bot side acted before reading it.** Three windows talk
  through one person; a limit that matters must be in the SAME message as the ask it limits, at the top, and
  the first thing to check in the reply is whether they answered that message or an older one.
- **The Strategy Factory re-cuts a pending holdout by count** (`factory.confirm_holdout`). Read the finding in
  OPEN_ITEMS before touching the lab or confirming any holdout searched before 22 Nov. It is not fixed.

## 15w. ADDED 14:54 UTC, 22 Nov — THE CANDLE CLEAN-UP ON 1d AND 4h IS FINISHED. START FROM OPEN_ITEMS, NOT FROM THE RUNBOOK

- The runbook of 22 Nov has nothing left to run. `docs/OPEN_ITEMS.md`, top two entries, carry the state and the
  open list. The one item that is ours and has teeth: the Strategy Factory's holdout re-cut — findings first,
  then a release with tests, on Shyam's word.
- Notes F (bot side) and §15 (Terminal) are written; whether they were relayed is not known. Ask before
  assuming either side knows the clean-up is finished.

## 15x. THE CLOSE OF 22 NOV — 15:13 UTC. READ THIS ONE FIRST OF THE 15-SERIES

- **Where everything stands:** the top entry of `docs/OPEN_ITEMS.md` (same time) lists the eight open items
  once, with owners. The box runs 5.222 on `claude/quirky-davinci-8wvfxd`. Source Cards are live (`/sources`),
  `sender` is on `GET /api/v1/trades`, every 1d and 4h candle series reads one bar per slot, the raw names are
  empty. **Witness the box before any command all the same — that sentence was true at 15:13 UTC on 22 Nov.**
- **The one item with teeth that is ours:** the Strategy Factory's holdout re-cut. Do not start it without
  Shyam's word; when he gives it, findings are already in OPEN_ITEMS (entry of 14:48 UTC).
- **What this day taught, beyond the laws already in this file:**
  1. A limit sent in a later note than the ask it limits does not exist for the other window. Put the limit
     in the ask, and check which note a reply answers before reading it as agreement.
  2. After a back-fill, predict "up to N" exact copies: a re-sent bar keeps its prices and may change its tick
     count.
  3. A block's verdict line can test the wrong thing and print tidily. Ask what the line would read if the
     opposite were true; where possible check it against a number from outside (here: the terminal's own
     print, and a count from the calendar).
  4. When one condition must hold before another block runs, make the later block check it. "Run S4 before
     the bot side's back-fill" was a sentence, and it was run after.
  5. A repair that needs more depth is also a back-fill. Ask what reads the series by count before it grows
     at its old end.

## 15y. ADDENDUM — v5.223 (2026-11-23 (23:15 UTC)): USER APPROVAL, PAGE ACCESS, THE ACCOUNT CLEAN-UP. BUILT AND REHEARSED; NOT ON THE BOX. READ THIS ONE FIRST

- **State (as of the W1 paste, 2026-11-23 about 23:27 UTC).** The box runs 5.222 at `8a527df` on
  `claude/quirky-davinci-8wvfxd`. W1 of `docs/RUNBOOK_USER_APPROVAL_5223.md` was pasted back and read (its
  "W1 READ BACK" section); the pull request was merged on Shyam's word after it; S1–S7 were handed over.
  **None of S1–S7 is witnessed as run.** The first thing to ask for is the paste of whichever step he ran last.
  Shyam also said: no automatic PR subscription or check-in — this side speaks when he writes.
  What W1 added to the open list (Telegram unreachable from the container, bots posting the registration form,
  a second Brevo key in `.env`, the bot token saved under #3) is the top entry of `docs/OPEN_ITEMS.md`.
- **This deploy is not the standard line.** It has a migration that locks out every account not named in it
  (`scripts.migrate_user_approval --approve 1,2,3,4,14 --full 14`), run between the build and the restart, and a
  removal tool run after (`scripts.purge_users --keep 1,2,3,4,14`, dry run first, then with a fresh backup).
- **What the platform now is, for a user:** registration creates PENDING_APPROVAL; only an admin's audited
  Approve gives `has_access`; an approved non-admin opens the list in `app/services/access.py` (Terminal, Trade
  Desk, v7 Desk, Live, Feed, Signals, Chart, own account) unless an admin sets `access_level = full`. The gates
  are in `app/deps.py` and nowhere else. A NEW ROUTE IS CLOSED to standard users until it is written into
  `access.py` — if Shyam asks why a standard user cannot open a page you just built, that is why.
- **Tests that build a user by hand** must say `approval_status="APPROVED"` if they then log in or use an API
  key as that user; the model default is PENDING_APPROVAL on purpose. Seeded accounts are approved and full.
- **Laws this window paid for:**
  1. A menu is not a gate. Every user page was open to every account for as long as the menu was the only list;
     the list now lives in one module the server and the menu both read, and a test walks one against the other.
  2. A default is a decision nobody made. The model default, the database default and the migration all say
     PENDING_APPROVAL; APPROVED is only ever written by a named actor with an audit row.
  3. A test that asserts yesterday's behaviour is evidence of what was ordered changed, not an obstacle. Three
     were changed; each is named in the CHANGELOG with its reason.
  4. A bare True/False from an outside service is a discarded witness. `send_telegram` returned one for months
     and the page could only say "check token/chat ID"; keep the other side's own sentence.
  5. Rehearse a migration through the OLD code's own writes. The 60-account rehearsal database was built by
     5.222's register route, so the purge met the rows the box really has (provisioned settings, consent logs,
     OTP codes) and not the rows a fixture would have invented.
- **Not done, and said:** no real Telegram message was delivered and no Brevo call was made from this window
  (this container cannot reach either). The Postgres rehearsal is a rehearsal.

## 15z. ADDENDUM — v5.224 (2026-11-24 (11:35 UTC)): THE REGISTRATION GUARD. 5.223 IS ON THE BOX; 5.224 IS A DRAFT. READ THIS ONE FIRST

- **State.** The box prints 5.223 (pasted 24 Nov), the purge removed 60, five accounts remain. 5.224 (the guard,
  the Registration Closed switch, the three-step Telegram test) is a draft pull request against
  `claude/quirky-davinci-8wvfxd`; merge on Shyam's word, then the standard line — its only schema change is one
  new table that `create_all` makes. Shyam's standing word: no PR subscription, no check-ins; speak when he writes.
- **Next act is his:** T1 in `docs/RUNBOOK_USER_APPROVAL_5223.md` (Telegram with the real token; it also prints
  branch, head and version, so it is the witness for the 5.224 line).
  **Done 2026-11-24 (11:51 UTC):** T1 was pasted — `sendMessage: 200 DELIVERED`; Telegram works from the box. 5.224 was merged
  on his word and the line handed over; its run is NOT witnessed. Top entry of `docs/OPEN_ITEMS.md` has the rest
  (the token is under #3 only; a local ` M Caddyfile` on the box).
- **What a registration is now:** form post → the guard (`services/reg_guard.py`; a refusal is one log row and
  nothing else) → a `users` row, PENDING_APPROVAL, and one code email → the code comes back → every admin is told
  → an admin approves. `/admin/registrations` is the guard's log and the switch.
- **A test that registers through the form** merges `conftest.registration_fields()` into its data and calls
  `clear_registration_log()` first — every test client is one network address and the guard counts per address.
- **Laws this window paid for:**
  1. A check that can say "no" needs a control that proves it can say "yes". The DNS reader refused gmail.com in
     the build container because the resolver there says NXDOMAIN to everything; it now asks a control question
     first and reads such a resolver as UNKNOWN.
  2. Stopping the consequence is not stopping the cause. 5.223 kept the bots out and left the form posting, the
     rows and the mails; the witness numbers (57, then 60) are what showed it.
  3. A route that sends mail to an address somebody TYPED is a mail relay until it checks that the address is
     one of ours. `/verify/resend` was one.
  4. A probe with a made-up credential proves the road, not the door. P1 showed the box reaches Telegram; it
     cannot show what Telegram says to the real token. Say which of the two a probe measured.

## 15aa. FOR ANY WINDOW — WHAT 23–24 NOV CHANGED (5.223, 5.224, 5.225), IN ONE PLACE. READ THIS ONE FIRST (2026-11-24 (12:52 UTC))

Three releases in two days, all from Shyam's security order of 23 Nov. Sections 15y and 15z are the day-by-day;
this is the summary a window working on anything else needs.

- **State (rewritten 2026-11-24 (17:52 UTC)).** The box printed 5.223, 5.224, 5.225 and then `5.225 production`
  (all pasted by Shyam); `security_verify` ended FAIL 0 there. He set six reliability items; 5.226 was built for
  them and **merged on his word** ("after finish marge"). **K1 to K5 were pasted the same evening: the box
  prints `5.226 production https://app.signalmesh.dev`, the nightly backup is installed and its first dump
  verified, the slow sweep is named (`reaction.record_reactions`, 204 s of 332 — not changed yet), and Binance
  says the 1h stamps are an hour late in the clock-change week.** K0–K7 are the blocks, and the top entry of
  `docs/OPEN_ITEMS.md` says which pastes are still owed and where each of the six items stands. **His next focus is PERFORMANCE** ("this project win rate 28%"): prompt K of
  `docs/NEXT_WINDOW_PROMPTS.md` says what that number is (the paused `auto-live-v1`, 60 trades) and that the work
  is measurement first. Notes written for the other sides the same day:
  `docs/MESSAGE_TO_BOT_SIDE_2026-11-24.md`, `docs/MESSAGE_TO_TERMINAL_2026-11-24.md`. The candle history fault is
  measured, with a plan nobody has started: `docs/CANDLE_HISTORY_2026-11-24.md`. Standing words from Shyam: no PR
  subscription, no check-ins — speak when he writes; merge only when he says merge; nothing is PASS from reading
  code; no trading logic changes; no historical candle is deleted or moved without the agreed plan; no paid
  backup storage — the two servers.
- **What the production run taught about the box** (never read before 24 Nov): no caddy container runs — the
  site is served by the host's own web server from a configuration this repository does not hold, so the
  Caddyfile is inert there; the app is published on `127.0.0.1:8100` by a compose override file nobody here has
  read; there is NO scheduled backup, only hand-made `pre-*` files; memory is tight (1.1 GB of 12 free) on a box
  shared with v7 and the brain; both hunters print "unhealthy" from a healthcheck they cannot answer (their
  heartbeat tables are the truth — `health_report` D8); the box is shared with four unrelated projects and an
  Ollama stack (memory available moved between 1.1 and 4.6 GB in one afternoon); the app's log is lost with its
  container at every deploy; `base_url` was the example address for four months; the deploy line never recreates
  the hunters (the crypto hunter's container was four weeks old).
- **What three wrong filters taught (24 Nov, runbook H4 → K0):** a diagnostic block is code and was not tested as
  code. `grep -r` skips symlinks; a pattern that wants `x-frame:` never matches `x-frame-options:`; an error name
  without a colon is still an error. An empty section of a paste is not "nothing found" until the filter has been
  seen to match a line it should.
- **What it taught about a verification tool:** three security checks passed BECAUSE the box was in development
  (`or not is_production`), and two engine checks failed on correct data. A verdict for the wrong reason is
  read as evidence. Every check asks what is actually served or stored; an exemption inside a check is a check
  that cannot say no; a count is not a reading (299 "holes" were one outage and one daily break); a repeat is a
  finding only against a control (`tests/test_final_check_5225.py`, one test per finding).
- **Accounts.** Five rows exist: #1 super-admin (SUSPENDED, stays so), #4 super-admin (his), #14 user with `full`
  pages (his; holds an MT5 account and a live reporter key), #2 Demo Trader and #3 BEMgers with `standard` pages.
  Sixty bot registrations were removed on 24 Nov by `scripts.purge_users`; their audit rows are kept by name.
- **What a user is now** (`app/models/user.py`, `app/deps.py`):
  `approval_status` PENDING_APPROVAL / APPROVED / REJECTED (+ SUSPENDED = APPROVED and `is_suspended`). The model
  and database default is PENDING_APPROVAL. `User.has_access` is the one question sessions, API keys and alert
  fan-outs ask. **A test that builds a user by hand and then logs in or uses a key must say
  `approval_status="APPROVED"`.**
- **What a user may open** (`app/services/access.py`): `access_level = standard` is an ALLOW list — Terminal (the
  two chart JSON routes), Trade Desk and its read-only sub-pages, v7 Desk, Live, Signal Feed, Signal History,
  Chart, own Profile / Security / Telegram / Support. `full` is every user page. The admin area is `role`.
  **A NEW ROUTE IS CLOSED to standard users until it is written into `access.py`**; the menu draws from the same
  list and a test walks one against the other.
- **What a registration is** (`app/services/reg_guard.py`, `/admin/registrations`): form post → the guard
  (honeypots, signed one-use ticket, browser proof, visible question, address checks incl. a DNS mail-domain
  check with a control question, limits read from the `registration_attempts` table) → a `users` row and one
  code email → the code comes back → every admin is notified → an admin approves. A refused post is one log row
  and nothing else. The emergency switch is `registration_open = off`. **A test that registers through the form
  merges `conftest.registration_fields()` and calls `clear_registration_log()` first.**
- **Admin** (`app/services/user_admin.py`, `/admin/users`, `/admin/users/history`): approve / reject / suspend /
  reactivate / page access / delete, each its own audit action with `actor = admin:<id>`. No page changes a role.
  Admins are never deletable; an account that owns data or has a live API key is left.
- **Telegram** (`app/services/notify.py`): `telegram_test` = getMe → getChat → a real sendMessage, each step's own
  answer and seconds; `telegram_call` never raises and never returns or logs the token. T1 on the box delivered a
  real message on 24 Nov (`sendMessage: 200`). The first call to Telegram from the box is sometimes slow (3.3 s
  seen, >10 s once); read-only calls are asked twice. The only saved token is under #3.
- **Mail** (`app/services/mailer.py`, `/admin/email`): the page names the route in service and the last send's
  record (`email_last`). The key in service is the admin-form one and Brevo answers it 200; the `.env` key is a
  different, dead key.
- **`/admin/data`** (`app/services/data_health.py`): the dataset table is a snapshot computed on first ask, the
  schedule columns are read live. It answered 504 until 5.224.
- **Production mode** (`BB_ENV=production`): no `/api/docs`, `/redoc` or `/openapi.json` (5.225 — before it only
  the first was off); `/metrics` needs a token or an admin session; the HTTPS-only header; a wallet deposit is
  `pending`; an unsendable SMS code is dropped, not printed. Nothing in an engine, a lane or an ingest route
  reads the setting.
- **Backups (5.226):** `scripts/backup.sh` keeps a dump only after `pg_restore --list` has read it, retains by
  COUNT of verified files (never by age), and reports through `LAST.json` and `scripts/backup_alert.py`; the
  watcher `backup_freshness` judges the newest verified file by its age and stays AMBER while no copy is off the
  server. `scripts/restore_drill.sh` restores in a throwaway container of its own — never into the live server.
- **Tools, all read-first:** `scripts.candle_history` (EVERY bar: disagreements with dates and the hour-shift that
  explains them, copies against a 5/7/11 h control, gaps by class; SELECT only), `scripts.admin_notice_test`
  (registration notices to each admin's own bot; rolled back; `--deliver` sends real messages), `scripts.candle_report` (the newest bar of every instrument; timestamps, holes,
  copies, closures; SELECT only), `scripts.health_report` (engines and database, SELECT only),
  `scripts.migrate_user_approval` (ran on the box), `scripts.purge_users` (ran),
  `scripts.security_verify` (the live verification; one rolled-back transaction; `--deliver` sends one real
  Telegram message and one real email), `scripts.page_timing` (every page's seconds on the box).
- **The runbook for all of it:** `docs/RUNBOOK_USER_APPROVAL_5223.md` — W1, S1–S8, P1, T1, the 5.224 line, and
  "VERIFICATION BEFORE THE MERGE" (V1–V7), the 5.225 line (F1), and "AFTER 5.225" (G1 production mode, G2 the
  sweep read twice, G3 the corrected tools from the image, G4 the exceptions and the host web server, G5 a
  nightly backup — on his word only), and "AFTER 5.225 — THE SIX ITEMS" (H1 backup witness, H2 install, H3 the
  sweep, H4 exceptions / host web server / headers / settings, H5 the candle history audit, H6 admin Telegram,
  H7 restore drill and page timings).
- **Laws these two days paid for** (15y and 15z have the stories): a menu is not a gate · a default is a
  decision nobody made · stopping the consequence is not stopping the cause · a check that can say "no" needs a
  control that proves it can say "yes" (the DNS reader refused gmail.com in a sandbox; the verification tool
  carries a control beside every denial and was made to fail on purpose before it was trusted) · a probe with a
  made-up credential proves the road, not the door · a route that mails an address somebody typed is a relay
  until it checks the address is ours · a verification that leaves rows behind has changed what it measured.

## 15ab. ADDENDUM — v5.227 (2026-11-24, 20:14 UTC by this window's clock): THE BOT SIDE REPLIED; ONE OF OUR READINGS WAS WRONG; ONE PASTE IS OWED. READ THIS ONE FIRST, THEN THE TOP ENTRY OF OPEN_ITEMS

- **State.** The box prints 5.226 (as of the last paste, 18:2x UTC — not read again since). 5.227 is draft pull
  request 137, from `claude/quirky-shannon-oq04jz` against `claude/quirky-davinci-8wvfxd`: not merged, not deployed.
  Nothing on a box was changed this evening and no candle was written, moved or deleted.
- **What happened.** The bot side answered `MESSAGE_TO_BOT_SIDE_2026-11-24.md` from its journal and its terminal;
  Shyam relayed it with "Please solve". Our answer is `MESSAGE_TO_BOT_SIDE_2026-11-24_B.md` (and `_B` for the
  Terminal). Their main points: the GBPUSD stop was PLACED on the wrong side — never a break-even move; all nine
  "UNKNOWN" candidates were NEUTRAL reads our route answered with 200, so our slow sweep did not cause the USTEC
  buys; SELL with-trend is 5 trades and no win, not six; v7 was paused for 12 of 29 plans; three outside events
  put the broker's clock at UTC + 3 h in the October week on every class; the Windows box has what the backup
  pull needs.
- **The one paste owed: runbook L1** (read-only, Linux box). It runs `scripts/reply_witness.py` from the branch
  and reads the box for the backup key. Every count of ours the bot side asked for is in it. **Do not give a
  number for W1–W5 from anywhere else.** When it is pasted: read it back line by line, send W1–W5 to the bot side
  as they are, and only then write (a) the pilot's ask, (b) 5.227's line, (c) the backup steps M1–M5.
- **Two things this evening taught, beyond CLAUDE.md:**
  1. *A shape that "cannot be" is a finding to ask about, not a category to invent.* We saw a stop between the
     entry and the target, reasoned that it could not exist before a fill, named it break-even, and changed a
     report to excuse it — all in one afternoon, on one row, without the sender's journal. The row was a real
     fault with a six-times lot. When data looks impossible, the first move is to ask the side that wrote it;
     the report keeps failing until the answer comes.
  2. *Before asking for a re-send, read what your own ingest does with a bar that lands on an occupied slot.* Our
     candle plan copied the 4h method to 1h without reading `_apply_candle`: on a fine timeframe the re-sent bar
     overwrites its slot, so the re-send is the repair, is irreversible from here, and needs its backup BEFORE,
     not before the clean-up. The plan is corrected in `CANDLE_HISTORY_2026-11-24.md` §8.
- **The backup key's design changed** (their first point): no SFTP for a passphrase-less key; one forced command,
  `scripts/offsite_door.py`. If a later window is tempted to "simplify" it back to `scp`, read the door's
  docstring first.
- **Standing words, unchanged:** no PR subscription, no check-ins; merge only when he says merge; one paste per
  step, no placeholders; a command only after a read-only witness; `record_reactions` waits for his word.

## 15ac. ADDENDUM — 2026-11-24, 21:12 UTC by this window's clock: L1 IS READ; TWO MORE NOTES FROM THE BOT SIDE ARE ANSWERED. READ THIS ONE FIRST, THEN THE TOP ENTRY OF OPEN_ITEMS

- **State.** 5.227 is still draft pull request 137 (now with the bot side's corrections to the pull script, its
  download route, and a test of the bias word). The box prints 5.226 as of the last paste that showed a version;
  L1's paste had its top cut off, so **the checkout's branch and head are not witnessed since 18:2x UTC**. Runbook
  L2 reads them; no line that changes the box is written before it.
- **Settled this evening, each with its proof in the top entry of OPEN_ITEMS:** the candle clock (25 of 25 bars one
  hour late, three sides agree); the stop counts (1 and 6, two populations); that the nine "neutral" reads were
  LIVE neutral (`tests/test_bias_word_5227.py`); that VIX's fine history is already December's wherever probed.
- **Waiting on Shyam's word, in no fixed order:** merge 5.227 → L2 → its line; the pilot re-send (EURUSD 1h from
  2024-12-30 04:00 UTC, run by the bot side; N1 after it); VIX A or B; `record_reactions`.
- **Waiting on the bot side:** the Windows box's public address (for `from=`), and `ssh-keyscan` beside our
  fingerprint. Without the address the key's line cannot be written.
- **Three more things the evening taught:**
  1. *Send the other side your bytes, not your description.* The bot side read `offsite_pull.ps1` byte by byte and
     found it would not parse on PowerShell 5.1 (a long dash inside a string). We had no Windows and said so;
     saying "untested" did not find the fault — a reader did. A file meant for a machine we cannot run on goes to
     whoever can read it for that machine, before it is called written.
  2. *A tool's own label is a claim and can be wrong while its data is right.* `reply_witness` printed "neither"
     for VIX 4h because it compared the text of an hour with a four-hour bar. Read the numbers on the line, not
     the word at its end; and a comparison across timeframes asks "contains", never "equals".
  3. *Two notes of ours predicted a difference that the rows did not show* (VIX before the roll). The paragraph
     was withdrawn the same hour. A prediction written before a read is worth having exactly because it can lose.
- **Do not change the reporter before the pilot** (the pilot's block compares the live reporter with the file we
  serve). Reporter 1.12.2 — paging and a floor date in `backfill` — is the first job after N1 is read.

## 15ad. ADDENDUM — v5.228 (2026-11-24, 21:40 UTC by this window's clock): MERGED ON HIS WORD, NOT ON THE BOX. READ THIS ONE FIRST, THEN THE TOP ENTRY OF OPEN_ITEMS

- **State.** Pull request 137 is merged into `claude/quirky-davinci-8wvfxd`: 5.227 and 5.228. **The box still
  prints 5.226** (L2, about 21:30 UTC). The update line is runbook **P1**, handed to Shyam and NOT witnessed; **P2**
  ten minutes after it is the measurement of the sweep fix. Until P2 is pasted, nothing about the sweep's length
  is known and nothing is to be said about it.
- **His four words of tonight, and where each stands:** merge — done; the sweep fix — built (5.228), unmeasured;
  VIX — A (as read; he corrects it if wrong); the pilot — his word given, every precondition of ours met, the
  bot side runs it from its own block, then our N1.
- **The order that must hold:** P1 never while the pilot's push runs (the app container is replaced), and
  neither between 22:20 and 22:35 UTC (the nightly dump). The reporter file is NOT changed by 5.227 or 5.228, so
  the pilot's hash check is unaffected by P1.
- **Still unwitnessed:** the checkout's branch and head (both pastes of tonight lost their first lines — P1 reads
  them itself and refuses if they are not what it expects); the Windows box's address (the first half of the bot
  side's W5 did not reach us).
- **What writing 5.228 taught:** *the obvious skip was the wrong one, and only the box's own shape showed it.* The
  job as written in prompt K was "skip a row that is complete". On the box no row of thirty days is complete —
  the yield leg's symbol was retired in August — so that fix would have passed every test and changed nothing in
  production. Before optimising a loop, ask what its rows look like WHERE IT RUNS, not in the fixture.
- **For Shyam, not for us to act on:** root can be tried by password on port 22 (`permitrootlogin yes`,
  `passwordauthentication yes`). The safe order is in OPEN_ITEMS. No command for it is written without its own
  witness and his word.

## 15ae. ADDENDUM — v5.229 (2026-11-24, 22:22 UTC by this window's clock): 5.228 IS ON THE BOX AND MEASURED ONCE; 5.229 IS A DRAFT. READ THIS ONE FIRST, THEN THE TOP ENTRY OF OPEN_ITEMS

- **State.** The box runs 5.228 — witnessed by its new download route answering 200 and by the 5.227 wording in
  D3, NOT by a version line (three pastes in one evening lost their first lines; blocks now print identity LAST).
  The sweep read 152 s (was 332 s), the recorder 39 s (was 204 s): one sample. 5.229 is a draft: the health
  report's per-sender sentence and three read-only sections of `reply_witness`.
- **The paste owed: runbook Q1** (W6 the contract table for the bot side; W7 the two wrong-side stops from their
  senders' own posts; W8 what the recorder still measures). Then, whenever the bot side's pilot has run: N1.
- **A new item, not ours to explain and ours to read:** an `NQ-EA` plan (SILVER SELL, 22:00 UTC) with its stop
  between entry and target. Do not call it a moved stop and do not call it a placement fault: W7 says which.
  Who looks after that EA today is not established.
- **The same mistake twice in two days, and what it is called now:** on 24 Nov we excused a v7 row with a story
  (break-even); on correcting it we wrote v7's true story beside every row of that shape, and the first night
  a different sender's row arrived under it. *A fact about a sender is established per sender.* When a report
  line names a cause, it names the system the cause was witnessed for, and says "not established" for the rest.
- **5.230 (the same draft): GROUP S on `/sources`** — a card each for Pine v18, the MT5 EA sensor and the NQ-EA
  (`services/signal_senders.py`). Asked by Shyam at 22:3x UTC. No headline rate per sender by design; rates per
  signal type / plan kind; the break-even shown is PLANNED. Its look and its grouped read on PostgreSQL are NOT
  verified — the first load on the box is the test, and the group cannot take the page down.
- **GitHub's CI has not run since 21:44 UTC** (jobs end in two seconds with no runner). Until it runs, "tests
  pass" means the local run of the same command, and every pull request says so.

## 15af. HANDOFF OF 1 DEC 2026 (15:00 UTC) — THE 504s, 5.236 ON THE BOX, 5.237 WAITING. READ THIS ONE FIRST OF THE 15-SERIES

Written at Shyam's request ("maybe better handsoff for new window"). It covers 25 Nov – 1 Dec. The detail is in
`docs/OPEN_ITEMS.md` (top entries, newest first), `docs/CHANGELOG.md` 5.234–5.237 and the runbook
(`docs/RUNBOOK_USER_APPROVAL_5223.md`, blocks U1–U2, V1–V2, W1, X1–X2, Y1–Y3, Z1).

**THE STATE, each line with its witness**
- **Box (Shyam's paste, 1 Dec 14:02 UTC):** branch `claude/quirky-davinci-8wvfxd`, head `e2ef910`, **5.236**. Two
  containers of this repo now matter: `app` (four web workers, they do NOT sweep) and **`sweeper`** (the minute
  sweep, its own process, `mem_limit: 3g`, restart). Eleven minutes after the update: 0 worker deaths, 0 pool
  waits, 0 slow pages in 6,671 requests; web workers about 200 MB each. Docker prints the sweeper "(unhealthy)" —
  a wrong label of 5.236 (the image's check asks port 8000); the sweeper was sweeping.
- **5.237** (pull request 145; GitHub's `test` check green; the local suite 2,176 passed): switches that wrong
  health check off, names background threads in the sweep's memory reading, logs one `SWEEP MEMORY` line a sweep.
  **Not merged, not on the box.** After its merge: block **Z1** (rebuilds BOTH containers — a snapshot written by
  one version is read as cold by another, so they must run the same one).
- **Other windows since 25 Nov (read, not ours):** 5.235 (Terminal v18 signals: a sweeper step copies the
  Terminal's recalculated Pine fires into `terminal_v18_signals`; page `/terminal-signals`); the Terminal at
  2.18.1; the SYSTEM AUDIT 2026-11 (brother-developer `docs/audit_2026-11/`, nothing approved); the private box
  findings of 28 Nov (SSH brute force with password login on, a pending kernel restart — each needs Shyam's
  go-ahead).

**THE INCIDENT OF 1 DEC, in five lines (the long form is CHANGELOG 5.236)**
The site answered 504 most of the time. The minute sweep ran as a thread in whichever web worker held a file
lock; that worker sat at 100 % CPU and gathered 2.3 GB in 26 minutes; uvicorn's supervisor kills a worker that
does not answer its health ping in 5 s ("Waiting for child process" / "Child process died"); every kill dropped
the requests it held and passed the lock to its replacement — 85 times in sixty hours. The fix moved the sweep
out; it did not make the sweep lighter.

**OPEN, in the order a new window should take it**
1. **Y3 is not pasted.** Whether the sweeper's memory levels off under 3 GB or climbs to it is NOT known.
   `restarts` above 0 = it climbs. Then read first: the evidence-lab snapshot (545 s, in a background thread of
   the sweeper, cold after every release) and `live_opps.build_board` (a decision snapshot for every symbol of the
   core universe, every minute). The first reading ("live_opps.sweep +271 MB") was taken while evidence-lab ran in
   the same process — it blames nobody yet. After Z1, `docker compose logs sweeper | grep "SWEEP MEMORY"` is the trend.
2. **Two notes wait to be pasted by Shyam:** `MESSAGE_TO_TERMINAL_2026-12-01.md` (the Terminal reads candles 171
   times a minute; the calendar route's contract; his question whether v18 "needs activating") and
   `MESSAGE_TO_BOT_SIDE_2026-12-01.md` (the reporter pushes 106 times a minute; **any push or mirror post between
   about 25 Nov and 1 Dec 13:50 UTC may have died unanswered about once every 45 minutes** — which senders re-send?).
3. **From 25 Nov, untouched:** block W1 (the read-only cut of the NRTR EAs' closed plans by the context stated
   before the outcome — `scripts/ea_context_cut.py`, on the box since 5.236: `docker compose exec -T app nice -n 19
   python -m scripts.ea_context_cut`) · GROUP S's Pine card reads `Signal.outcome`, dead since 25 Jul — move it to
   the executors' reports (`decision_events`, kind `executor_outcome`; `v18-`, `PB-`, `SS-` are ONE sender; leave
   the 45 unmatched out) · on the EA cards say "a win is a level reached, not money" and stop filing `time stop`
   under no fill · 12 approved Pine signals the brain holds and we do not (ids offered by the bot side) · the 1h
   candle re-send of 26 Nov: did it run, is its paste waiting for our audit (asked of the bot side).
4. **Shyam's decisions, not ours:** RADAR and QML on the NRTR EAs' REAL account (32 % of 2,046 and 47 % of 1,875
   against 50 %) · "session caller council only: yes" for the bot side (16 of 24 executed calls skipped the
   council) · the plan check and the position card v2 (thought through, not built) · block K (the off-site
   backup's key) · the audit's items.
5. **Not ours, recorded so it is not lost:** 539 dead processes under `cryptohunter`, 10 under `stockhunter`
   (their own unreaped children).

**HOW THIS WORKS NOW — what changed in the habits since §15ae**
- **This window's merge is refused by the session's permission check (1 Dec).** Do not work around it. Mark the
  pull request READY (a draft cannot be merged — Shyam tried pull request 145 as a draft and could not) and he
  presses the green button; or he writes "merge" and the window tries once.
- **GitHub's own tests run again** (since 1 Dec; they had started no job since 24 Nov). Wait for them before a merge.
- **The GitHub tools are gone; `gh api` (REST) is the way** (`gh pr …` fails). A new pull request is subscribed
  automatically — unsubscribe every time (his standing word: no watching, no check-ins).
- **He runs blocks at once, and several at a time.** Say WHEN a block is to be run ("an hour after …"), or it is
  run now. He pastes notes between three windows; write each note so it stands alone.
- **The box's clock and logs are CET (UTC+1).** Long box jobs run detached (the Terminal's habit of 28 Nov).
- **Tokens are scarce.** Findings and the one next step; no survey.

**FAULTS OF THIS WINDOW, 25 Nov – 1 Dec, so the next one does not repeat them**
- **A cut made by my own command is a cut I must name before reading what is left.** `head -40` hid the REAL-
  account EA card (19,944 plans) and I judged RADAR on the demo card's 59; `head -14` hid the database container.
- **A message piped into a filter is a message deleted.** "not readable" went into the `grep` after it; the nginx
  section printed nothing, twice, and I read nothing as "no timeouts".
- **A guess written as a reading:** "the MT5 sensor's losses are BUYs into a fall" — they were SELLs. And PAPER
  beside the session caller, from the constitution's word — the box showed 24 of its calls executed.
- **A status from a setting:** the sweeper's Docker health, and before it the admin line that read a switch.
- **The memory reading that blamed a step** while another thread of the same process was working.

**PASTE THIS AS THE FIRST MESSAGE OF THE NEW WINDOW (it replaces §16's text for now)**

> You are the PLATFORM window for sabuj14eu/Sniper-System (SignalMesh). Read, in this order, before any work:
> `CLAUDE.md`; `docs/HANDOFF_PLATFORM_SESSION.md` §15af (then §1–§3 for what you own and how Shyam works);
> the top entries of `docs/OPEN_ITEMS.md`; `docs/CHANGELOG.md` 5.236 and 5.237. State on 1 Dec 2026: the box runs
> 5.236 (`e2ef910`) with a separate `sweeper` container; 5.237 is pull request 145, not merged. The open question
> is whether the sweeper's memory levels off (runbook block Y3). Rules that bind you: LIVE BEFORE COMMAND — a
> read-only block and its paste before any update command; one paste per step, no placeholders, every Linux block
> starts `cd /srv/brotherbot &&`, name the box, say what correct output looks like and WHEN to run it; never
> touch the brain's or v7's checkouts; the platform dispatches nothing; you cannot merge — mark the pull request
> ready and Shyam presses the button; unsubscribe from every pull request; findings first, then code.
> Start by telling Shyam, in plain words, what you read and the single next step.

## 15ag. HANDOFF OF 2 DEC 2026 (22:50 UTC) — THE CANDLE REPAIR IS IN ITS DRY RUN; 5.245 AND TERMINAL 2.23.0 ARE ON THE BOX. READ THIS ONE FIRST OF THE 15-SERIES. The next prompt is `docs/NEXT_WINDOW_PROMPTS.md` §L

**Shyam's objective (2 Dec, his words):** "correct data -> correct signals -> verified execution -> real
performance". Steps: 1 candle and indicator accuracy; 2 BOS/CHoCH and strategy logic; 3 evaluate strategies.
This window did step 1's finding and built its repair. Steps 2 and 3 are the next window's.

**On the box, witnessed by his pastes:** platform **5.245** (AH1; both tool hashes served), Terminal **2.23.0**
(`4396 checks, 0 FAIL`). Box branch `claude/quirky-davinci-8wvfxd`; Terminal box branch
`claude/vibrant-albattani-kxhfwv`.

**The finding (CHANGELOG 5.244):** MT5 against the platform, read by a tool that runs in Windows session 0 and
starts no terminal. Live edge 600 / 600 identical. In the weeks where the US and EU clocks disagree every
1m / 5m / 15m / 30m bar is ONE HOUR LATE in place; 1h carries stray bars; 4h / 1d are right; prices are never
wrong. Every internal check passed on it: a uniformly shifted series is self-consistent (CLAUDE.md, "INTERNAL
CONSISTENCY IS NOT CORRECTNESS").

**The repair — WHERE IT STANDS. NOTHING HAS BEEN APPLIED.**
- Route `POST /api/v1/market/candles/repair`, tool `mt5_repair.py` 1.0.1 (`agents/mt5_reporter/README.md`,
  "Repairing a past window": R1 fetch, R2 dry run, R3 backup, R4 apply). Windows task `BBRepair` and
  `C:\brotherbot\repair_run.cmd` exist and run the four periods as a DRY RUN.
- First dry run (tool 1.0.0): only crypto planned; 140 series skipped because the window opens on a closed
  Sunday, 7 over one clock-change bar. Both fixed in 5.245. **My read line had hidden every SKIPPED line.**
- Second dry run (tool 1.0.1) was RUNNING at this handoff. The part seen: gold, silver, oil now plan (e.g. GOLD
  5m: MT5 1392, platform 1392, identical 12, overwrite 1320, insert 60, remove 60); crypto as before. The rest of
  the output, the three other periods, and whether any NOTE says the key is not an admin's: NOT SEEN.
- **Order from here:** read the whole dry run back to Shyam series by series -> on his explicit yes: R3 (a fresh
  `pg_dump` into `backups/`, under six hours old) -> R4 (`--apply --yes --actor shyam --backup-file NAME` on the
  `set PY=` line of `repair_run.cmd`, then set it back to the dry run) -> run `mt5_compare.py` on the same
  windows: MATCH is the proof -> only then talk about old backups (18 GB) and about re-scoring the journal / lane
  outcomes computed on the shifted weeks (HIS decision; not counted yet).
- Left open by design: the clock-change Sunday of each period for 24/7 symbols (narrowed out); series whose MT5
  history is truly short; VIX 15m (215 bars differ in a control week, unexplained); March 2026 15m bars missing
  where the v18 account's terminal wrote them.

**Also from this window:** official US actuals beside the feed's (5.244 / Terminal 2.23.0; on his screen NOT
SEEN); Radar lists only symbols with a brain bias (read in code; a "no brain bias" row was offered, not approved);
his "five approvals" were NOT granted (OPEN_ITEMS 2 Dec 22:30 says what is PASS and what is not); a standing
Engineering check with MT5 as the OUTSIDE witness is owed and NOT STARTED.

**Habits that cost me here — do not repeat:** a read line with `Select-String -NotMatch` is case-insensitive and
hid the lines that mattered: name every cut your own command makes, and never filter the word that carries the
verdict. On the Windows box anything that touches MT5 runs in session 0 by a one-shot scheduled task, never from
his desktop PowerShell (session 1). The Administrator password is typed at the prompt only.

## 15ah. CLOSE OF THIS WINDOW — 3 DEC 2026 (00:10 UTC). READ THIS ONE FIRST, THEN 15ag. The next prompt is `docs/NEXT_WINDOW_PROMPTS.md` §M (§L is superseded)

- On the box (his pastes): platform **5.246**, Terminal **2.23.0**. The candle repair is **APPLIED in all four
  periods, 0 refused; the proof run is NOT done** (OPEN_ITEMS, 3 Dec 00:10). The Windows task `BBRepair` exists;
  `C:\brotherbot\repair_run.cmd` was last written as the March 2026 apply — REWRITE IT before any run, and never
  rewrite it while the task is running (it was, once: a period was skipped and two wrote into the other file).
- `docs/FIVE_CHECKS_2026-12-02.md`: four read-only audits. None of Shyam's five approvals is a clean PASS.
  `scripts/integrity_readonly.sql` has run once on the box; its findings are in OPEN_ITEMS.
- Shyam's word, 2 Dec: these problems come before bot performance. And: the Terminal must show entry / SL / TP
  so simply that a child understands it.
- Bot-side findings (execution chain, the v7 bridge logging its shared secret) are written in the five-checks
  file, section 5. They are the bot window's; this side changes nothing there.
- A sub-agent that runs pytest inside the repo shares `./test_brotherbot.db` with your own run and can destroy
  it. Tell agents to work from a copy, or do not run the full suite while they work.

## 15ai. WINDOW N — 3 DEC 2026: 5.247 BUILT (read-only tools only); NOTHING OF IT RUN ON THE BOX. READ THIS ONE FIRST, THEN THE TOP ENTRY OF OPEN_ITEMS

- Job 1: the proof run is one guarded Windows line (P1) and one read line (P2), in the reporter README. It reuses
  the task `BBRepair`, so no password prompt; it refuses under a running task. Result NOT SEEN.
- Job 1 / Job 2: `scripts/outcome_replay.py` answers both "how many outcomes would read differently on the
  repaired candles" and "how often is a take-profit credited on the fill bar". Read-only. Runbook AJ1, AJ2.
- Job 2, proposals waiting on Shyam's yes (none built): `lane-resolve-v2`; the DB-07 clean-up tool and unique
  index; **the standing MT5 check** — the reporter box runs `mt5_compare.py` on a schedule in session 0 (newest
  300 bars, plus one rolling past week) and POSTs its SUMMARY (counts and verdict, no bars) to a new write route;
  Engineering gets `check_mt5_outside_witness`: GREEN on MATCH younger than 26 h, RED on DIFFERENCES, and STALE /
  NEVER REPORTED are their own states, never green (a silent witness is not agreement).
- Job 3: built by a sub-agent in the Terminal repo; reviewed here; a screenshot goes to Shyam BEFORE any merge.
- The local test Postgres trick: `initdb` under `/var/tmp`, `Base.metadata.create_all`, then paste-test every
  psql line before it is handed over.

## 15aj. WINDOW N, LATER — 3 DEC 2026 (04:00 UTC): 5.248 AND TERMINAL 2.25.0 MERGED, NOT DEPLOYED. READ THIS ONE FIRST, THEN THE TOP ENTRY OF OPEN_ITEMS

- Shyam's standing instruction of this window: agents SOLVE in parallel, each in its own worktree, failing test
  first; this side reads every diff and re-runs the suite before merging; no yes is needed for a platform or
  Terminal fix that is read-only, a display fix, a test, or a new versioned engine beside a frozen one; his word
  is still needed for anything that deletes or moves real rows, changes risk / lot size / a live gate, edits a
  frozen engine in place, or touches the bot side. Agents must not run pytest in the shared folder (one test db).
- 5.248 = four parts (CHANGELOG): lane-resolve-v2, the outside witness, integrity, indicators and words.
  The deploy is runbook AK0 -> AK1 (with the migration BEFORE `up`) -> AK2 -> AK3. AK1 was written from the
  repository: hand it over only after AK0 or L1 is read back.
- P1 as handed to Shyam checks the OLD compare hash (1.0.2). After W2 fetches 1.1.0 the README's P1 (new hash) is
  the one to use. Do not mix them.
- The list of decisions waiting on his word is in the top entry of OPEN_ITEMS, numbered 1-9.

## 15ak. WINDOW O — 6 DEC 2026 (12:00 UTC): 5.255 BUILT, NOT MERGED, NOT DEPLOYED. READ THIS ONE FIRST, THEN THE TOP ENTRY OF OPEN_ITEMS

- **Box last witnessed (Shyam's paste, 6 Dec):** `claude/quirky-davinci-8wvfxd`, head `ebfd1ed`, `app 5.254`.
- **What Shyam asked, in his words:** "this website super slow so may be trade desk can splite some data to other
  page"; then "TradingView senders will close very soon for subscription so you need to enable EA18 … make error
  free and after done tell terminal side what need to do. we need Correct MT5 data → Correct SignalMesh candles →
  Correct market structure → Correct signals."
- **What was built (5.255):** the desk as three pages over one builder (`intel._desk_page`, `DESK_VIEWS`);
  three reads that answer the same from fewer rows; rule `brain-door-v1` (`services/brain_door.py`) so that an
  EA18 alert the brain decided is the brain's row and the EA's own journal line is not; Radar wording; the
  signals API's `door=` filter. The platform cannot switch EA18 on and did not try: the sender is the EA.
- **What is owed, in order:** merge (his button) → AR0 → AR1 → AR2 (the "after" numbers) → AR3 (doors of the
  `mt5` rows). The notes to the Terminal window and the bot window are in `docs/MESSAGE_TO_*_2026-12-06.md`; he
  relays them.
- **Working laws this window earned:**
  - **An arm is not a door.** `system == v18` meant "the brain's row" for a year and was about to mean "the
    TradingView rows". When a word is used as a test, ask what else will be filed under it next month.
  - **A page that is slow everywhere has no culprit to remove.** The profile showed twenty-five readers of
    two to seven seconds each. The fix was to stop building what the first screen does not draw — and to keep the
    old page (`view=full`) so before and after are measured on the same box in the same run.
  - **A local database is not his box.** The index-walk gain was measured on a throwaway PostgreSQL with 8.5 M
    rows. It is written down as NOT MEASURED until AR2 is pasted.
  - **A note that names a key must be checked against the payload, not the function that computes it.** The
    first draft of the Terminal note said `desk.plan` carried `signal_rule`; the public decision object copied a
    fixed key list and did not. Found by reading the serializer before sending; the keys were then added.
- **Not touched:** any engine, any threshold, any stored row, the bot side's repositories, the Terminal's code.

## 15al. CLOSE OF WINDOW O — 6 DEC 2026 (17:30 UTC): 5.255 ON THE BOX, 5.256 MERGED AND NOT DEPLOYED. READ THIS ONE FIRST, THEN THE TOP ENTRY OF OPEN_ITEMS. The next prompt is `docs/NEXT_WINDOW_PROMPTS.md` §N

- **Box (his pastes, 6 Dec 15:17 UTC):** `app 5.255`, `sweeper 5.255`, head `aca3394`, branch
  `claude/quirky-davinci-8wvfxd`, clean tree. A document: witness again before any command.
- **5.256** (shadow-v1 + `decision_path`, CHANGELOG) is merged into that branch; AS1 and AS2 (runbook, last
  section) are owed. The brain is already restarted with the new keys and `SHADOW_SYSTEMS=BSmt5`; EA18 waits for
  our AS2. Tell the bot window the moment AS2 is pasted.
- **The day's finding is `docs/PERFORMANCE_READING_2026-12-06.md` §12:** the brain account loses because PULLBACK
  is entered late by a market order (needs 70 %, wins 64.7 %) and SMART_SCALP's signal is wrong (needs 38 %,
  wins 30 %). Rule changes are Shyam's with the bot window. The platform measures and carries keys.
- **The platform's own new defect: one row per `signal_id`** — 26 ids are shared by two symbols and the later
  row overwrites the earlier (top entry of OPEN_ITEMS). Count it on the box before touching anything.
- **Laws paid for today:** (1) an average of ratios dies on one row — print medians and list the outliers;
  (2) before measuring against a level, grep the repo for what it already knows about that level (`soak.py` and
  `exit_replay.py` said the v18 print is not the placement; W5 ignored it); (3) one account seen in two records
  is one population; (4) a guess about exits is not a reading — the executor's `exit_reason` was on the row;
  (5) a status word can hold two facts: `rejected_by: ShadowGate` is a witnessed sender AND a judged symbol —
  ask the other side for every shape before writing the rule; (6) `docker inspect` of a RUNNING container says
  nothing about why the last run ended.
- **Shyam's usage limit runs out fast.** Put a long block in a document ONCE and send him the small file
  (SendUserFile) — he could not open the long runbook by its path. Ask for result lines, not whole pastes.
  He runs blocks before saying "merge": the guard in the update block is what protects that; keep it.

## 15am. WINDOW P — 6 DEC 2026 (after 18:16 UTC): 5.256 ON THE BOX; THE SHARED ID AND THE SWEEPER ARE MEASURED; NOTHING BUILT. READ THIS ONE FIRST, THEN THE TOP FOUR ENTRIES OF OPEN_ITEMS

- **Box (his pastes):** head `29ce0a9`, `app 5.256`, `sweeper 5.256`. A document: witness again before any command.
- **Job 1 done.** Job 2 measured (58 ids two symbols, 19 ids two arms, 60 signals with no row, 3 wrong trade links);
  the fix is 5.257 and **waits for Shyam's yes**. Job 3 cause found (`hits-14`, 79 min a compute, 8,131 `NQ-EA` rows);
  the fix is proposed, not built. Job 4: WR1 gives the broker-row win rates; W4 still not pasted.
- **This window's work is on `claude/cool-hopper-sy1nib` (docs only, no pull request).** The blocks are
  `docs/BLOCKS_2026-12-06_WINDOW_P.md`; the notes are `MESSAGE_TO_BOT_SIDE_2026-12-06_D.md` and
  `MESSAGE_TO_TERMINAL_2026-12-06_D.md` / `_E.md`.
- **Laws paid for today:** (1) Shyam cannot open `.md`: send `.txt`, one block per file, and another window reads a
  note only from a branch it has or from a paste. (2) A filter on a container id cannot see the container it replaced;
  docker keeps minutes of events: print how far back a witness can see. (3) A block that needs memory checks the box's
  free memory first and refuses (SW2 did, at 2,584 MB). (4) When a log label holds commas, do not split on commas.
  (5) Count by arm before sizing any job: one arm was 96 % of the rows.
- **His tokens: half the month gone in two sessions.** One short answer, result lines only, no second full-suite run
  for a note he did not ask for.

## 15an. WINDOW P, LATE — 6 DEC 2026: 5.257 BUILT ON SHYAM'S "APPROVED ALL", NOT MERGED, NOT DEPLOYED. READ THIS ONE FIRST, THEN THE TOP ENTRY OF OPEN_ITEMS

**Where things are.** Box: 5.256 on `claude/quirky-davinci-8wvfxd` (head `29ce0a9` at AS1; `edeca1e` after the
docs merge, no deploy needed). Work branch `claude/cool-hopper-sy1nib`: 5.257. Merge on Shyam's word only, then
BS0 → BS1 → BS2 (runbook, last section). Witness the box with BS0 before handing BS1 over again — the head and
version above are what was true when this was written.

**What 5.257 is** (CHANGELOG 5.257 has the story): (1) one signal = arm + id + symbol — a second symbol or arm
under a known id gets its own row `<id>~<arm>~<SYMBOL>`, the join picks the row of the trade's own instrument
among the rows of that id; (2) the hit check's state-at-print is read from plain numbers, bit-identical report;
(3) five report-only checks and the window record on /admin/engineering; (4) the `sensor_watch` Telegram message.

**Laws this window paid for (add to the ones in §15am):**
- **PROFILE BEFORE NAMING A FIX.** The fix I proposed and Shyam approved would have saved 2 %. The approval was
  for the goal; the measurement chose the code.
- **A FASTER PATH IS A SECOND IMPLEMENTATION OF THE RULE.** `market_state.compute` stays the rule;
  `compute_series` must equal it bit for bit and a test holds both. Change one, change the other, or the test
  fails — that is the point of it.
- **A BOARD THAT IS RED FOR A KNOWN REASON IS STILL RIGHT.** `trade_links` will be RED on the box until Shyam
  gives his word on the three trades. Do not soften the colour to make the page calm.
- **Shyam cannot open `.md` files and other windows cannot read this branch:** blocks go to him as `.txt`, one
  block per file; notes for other windows are given as a path on a branch they have, or pasted.
- **His tokens are short** ("one month's tokens, 50 % gone in two sessions"): short answers, ask for result
  lines only, no re-explaining.

**Do not do without his word:** merge; rebuild the 60 rows; correct the 43; re-point the 3 trades; change which
rows trigger the approved Telegram message; anything on the bot side.

## 15ao. WINDOW P, LAST — 7 DEC 2026: 5.257 ON THE BOX; 5.258 BUILT ("build A" + the trade-link repair), NOT MERGED. READ THIS ONE FIRST, THEN THE TOP ENTRY OF OPEN_ITEMS

**Where things are.** Box: 5.257 on `claude/quirky-davinci-8wvfxd` (witnessed in HC1, 6 Dec 23:18 UTC; head
`9cf9b54` after a docs merge — witness it again with BT0, this line is only what was true then). Work branch
`claude/cool-hopper-sy1nib`: 5.258. Order: merge on his word → BT0 → BT1 → BT2 → read it back → BT3 (runbook,
last section).

**What HC1 found (the block is kept in `docs/BLOCKS_2026-12-06_WINDOW_P.md`, its numbers in OPEN_ITEMS):** the hit
check replayed every NQ-EA print two hours late, because the EA stamps broker time as UTC and the page believed
it. 36.6 % on the page, 51.1 % on 1m bars from the right time, 49.7 % in the EA's own word. A "finding" on the
page (not-approved prints win more) was the artefact.

**Laws this cost (add to §15an):**
- **A SENDER'S CLOCK IS A CLAIM. THE HEARING IS A FACT.** Where the two can be compared, compare them before
  using the claim: a print stamped after it was heard is wrong whatever the cause. The audit had named this fault
  (EA-03 / DB-16) and one function carried a comment about it; the hit check, three files away, still believed
  the stamp. A known fault that is only written down where it was found is not known where it bites.
- **ASK WHAT THE REPLAY CANNOT SEE.** A 15m bar hides the first quarter of an hour after a print; most M1/M5
  plans are over inside it. A page of 8,000 confident verdicts was a page about the wrong two hours.
- **WHEN A NUMBER LOOKS LIKE A FINDING, CHECK THE INSTRUMENT FIRST.** "Not approved wins more" was about to be
  read as evidence about the EA's cancel rule.
- **"APPROVED" WAS ONE WORD CARRYING TWO FACTS** (the council approved it / the EA says it filled), and a third
  group (never filled) sat in neither cut. The cut now exists by name.
- **A REPAIR THAT MOVES ROWS IS TWO COMMANDS:** one that reads out the plan with a digest, one that does exactly
  that digest. The second is never written before the first's paste is read.

**Do not do without his word:** merge; BT3 before BT2 is read back; rebuild the 60 rows; correct the 43; anything
on the bot or EA side (the EA's clock is theirs).

## 15ap. CLOSE OF WINDOW R — 8 DEC 2026 (19:44 UTC): THE BOX IS AT 5.265 WITH SWAP; 5.266 + 5.267 ARE BUILT, NOT MERGED, NOT ON THE BOX. READ THIS ONE FIRST, THEN THE TOP FOUR ENTRIES OF OPEN_ITEMS. The next prompt is `docs/NEXT_WINDOW_PROMPTS.md` §O

**Where things are (each line says when it was witnessed — witness it again before any command).**
- **Box** `vmi3221804`, `/srv/brotherbot` on `claude/quirky-davinci-8wvfxd`: `app 5.265  sweeper 5.265  head 7e64752`
  (W11, 16:17 UTC). Swap 4,095 MB on, in fstab. Sweeper capped at 3 GB in all (`memswap_limit`). App container up
  since 16:09 UTC and not restarted since (W13, 18:33).
- **Work branch** `claude/magical-einstein-3ol5ek`, last code commit `b257b97` (this handoff is one docs commit on top), **draft pull request 181**: 5.266 (instruments
  route), 5.267 (the stall fix), one test made certain. `pytest -q`: 2809 passed, 50 skipped. **Not merged.**
- **MT5 52834417 lost its broker at about 17:56 UTC** and was still cut at 18:33 (W13). Later: NOT WITNESSED.
- **The app stalled 18:20:02 → about 18:27 UTC** and recovered by itself. Nothing was restarted.

**What this window did, in the order of Shyam's morning order.**
1. *Why the sweeper grows* — found, fixed in 5.262 (Evidence Lab read whole rows), proven by W8: 2,310–2,360 MB →
   736 MiB. Plateau or slow climb is NOT decided: 609 MB after a restart, 748–816 MB three hours later, with falls.
2. *The Terminal's leak* — handed to the Terminal window with measurements; it runs 2.31.0 `aa49c5e` and owes its
   own verdict.
3. *Swap* — a 4 GB file, on (SW1).
4. *S4* — **it ran**: group D, regime H, 96 rows `COMPLETE`, 16:23–16:47 UTC (W15). What the rows say is not read.
Beside the order: 5.263 (the board is RED when a reporter is fresh and its terminal has no broker — **fired live**
at 17:57:23 as INC-0071, a minute after the cut); 5.264 (the EA pages read `account_mode`: LIVE — REAL MONEY);
5.265 (card A4 reads v7's `pullback_systems` and `paused`); 5.266 (`GET /api/v1/market/instruments`); 5.267.

**The stall, in four sentences.** A database query made ON THE EVENT LOOP waits, when a worker's 15 connections are
out for an instant, for a connection that the threads return in a request's teardown — which that same loop must
schedule. So nothing moves for 30 s, and the next such query starts it again. The loop queried in two places: the
`maintenance_gate` middleware (every page, and `/readyz`) and about thirty `async def` routes (EA telemetry, the
brain's mirror doors). 5.267 moves the gate's read into a thread and gives a transaction that begins on the loop a
connection from an engine with no pool; the thirty routes themselves are NOT moved (recorded as the next release).

**The order from here.** Merge 181 on his word → witness the box → the update block (app and sweeper, D3's shape) →
the proof (QueuePool lines per 10 minutes = 0 at the Terminal's usual rate; the instruments route answers) → W13
again for the broker → on 9 Dec the repair dry run for every hole in the list (OPEN_ITEMS) → S4's rows read.

**Laws this window paid for (add to §6).**
- **A QUERY ON THE EVENT LOOP IS A LOCK ON THE WORKER.** On 1 Dec this file's own entry said "a 40 ms read that takes
  165 s is WAITING, not working", found the same `QueuePool limit` lines, and stopped at the sweep. The same error
  text coming back after its named cause is fixed means the cause was not the whole cause.
- **REPRODUCE, THEN NAME; AND ONE CONFIRMED CAUSE IS NOT ALL OF THEM.** The gate reproduced the stall and was
  fixed first; only the second reproduction showed the doors did the same and worse. Run the reproduction again
  AFTER the fix, with the other suspects in it.
- **MEASURE THE INVARIANT, NOT THROUGH A HELPER.** The first version of 5.267's engine choice put one transaction
  on two connections. The test that should have caught it asked the session for its bind — and asking was what
  made the choice stick. The pool's own count caught it.
- **TWO FAULTS AT ONE MOMENT ARE STILL TWO.** "DATA UPSTREAM DOWN" and "Internal Server Error" arrived in one
  sentence. W14's count per 10 minutes put the first pool errors at 17:00, before the cut of 17:56: separate.
- **A BLOCK GIVEN IN CHAT IS THE TESTED FILE, WORD FOR WORD.** The S4 line typed from memory at 15:57 was not the
  tested one. Print it from the file.
- **A TIME IS READ FROM THE CLOCK — AGAIN.** Three times written from feel this evening were ten minutes off.
- **A `tail` HIDES THE HEAD.** W15 showed the database's log from 18:28 only; a fault at 18:20 could not be in it.
  Say what the command cannot show, before the paste.
- **A FIXED "WRONG" VALUE AGAINST A RANDOM INPUT IS SOMETIMES RIGHT.** A test's wrong proof was valid for one nonce
  in 256 and failed one CI run. Wrong by construction, never by odds.
- **THE LIST OF WHAT WE HOLD IS THE TABLE, NOT A CONFIGURED WISH** (5.266): a reader shown a name with no series
  could only infer from silence.

**Open with the other windows (notes in `docs/BLOCKS_2026-12-08_WINDOW_R.md`; sent or not: NOT SEEN).** Terminal:
the answer to its six points (after W12) and the note after W15 — why its candle reads fell from about 3,000 to
about 1,200 per 10 minutes at 18:27, since when it asks 5 a second, how many requests it holds in flight. Bot: the
broker cut; whether the reporter and the brain re-send after a 500 or a timeout; cards A2/A3/A7 and `paused`; Z6.

**ADDED 8 Dec, after the handoff was written:** pull request 181 was MERGED on his word at 20:09 UTC (`a45231a`).
The update block D4 and the proof block P1 are in `docs/BLOCKS_2026-12-08_WINDOW_R.md`; whether D4 ran is in the top
entry of OPEN_ITEMS. Read "not merged" above as "merged, see OPEN_ITEMS for the box".

**ADDED 8 Dec, 21:36 UTC — the state a new window starts from:** D4 ran; the box answers
`app 5.267  sweeper 5.267  head a45231a` (restart ≈ 20:43 UTC). P1 at 21:09:27 UTC: three buckets, `queuepool=0`,
`5xx=0`, the instruments route `http 200 state OK`; one slow page (10 s or more) in the 20:50 bucket not named —
block S1 given, output NOT SEEN. **Not yet the proof: P1 after a night (9 Dec) is.** Pull request 182 (docs)
merged on his word at 21:21 UTC (`efee482`); pull request 183 (docs) is open and holds the newest entries. The
opening prompt is now `docs/NEXT_WINDOW_PROMPTS.md` §P; §O is superseded. **Law learned today, twice:** his message
can begin with the line I told him to expect — copied from chat — while the paste under it says something else.
Read the paste, not the first line.

**Do not do without his word:** merge; any update or restart on the box; a pool number; the repair's apply step;
moving the async routes; anything on the bot, EA or Terminal side; `_INSTRUMENT_KIND["US10Y"]` (it is on every
market response). **Never:** a win-rate target for the hunters.

## 15aq. WINDOW S — 8 DEC 2026 (22:30 UTC): 5.268 (THE STRESS MONITOR) BUILT AND MERGED ON HIS WORD, NOT ON THE BOX. READ THIS ONE FIRST, THEN THE TOP ENTRY OF OPEN_ITEMS. Blocks: `docs/BLOCKS_2026-12-08_WINDOW_S.md`

**Where things are (each line says when it was witnessed — witness it again before any command).**
- **Box** `vmi3221804`, `/srv/brotherbot` on `claude/quirky-davinci-8wvfxd`: `app 5.267  sweeper 5.267  head a45231a`
  (P1, 21:09:27 UTC). Nothing from this window has run on the box.
- **5.268** = the Global Stress Monitor: engine `services/stress_monitor.py`, route `GET /api/v1/market/stress`,
  page `/stress` (EVIDENCE menu). Display only. No migration. **D5** (update) and **P2** (proof) are in the blocks
  file; D5's output NOT SEEN.
- **5.267's proof is NOT finished**: P1 + S1 on 9 Dec after a night (P1 alone reads only the last 2 hours). If D5
  runs first, the night is read on 5.268; D5 prints 5.267's QueuePool / SLOW PAGE counts before it restarts.
- **Jobs 2–5 of prompt §P are untouched** (broker link W13; the repair dry run; S4's rows; the sweeper's curve;
  the four optional items). The Terminal and the bot window still owe their answers to the notes of 8 Dec.

**What the window learned (add to §6).**
- **"WE ALREADY HAVE THE DATA" IS A CLAIM ABOUT TABLES — READ THEM.** He said most of the stress data is already in
  the system. Read against the models: none of the seven sourceless indicators is stored; price is. The honest
  build was to add what price can say under ITS OWN name (`GOLD_VOL`, `added: true`), not to fill `COMEX` with it.
  A proxy that wears the name of the thing it replaces is false data even when every number in it is real.
- **A WORD WITH NO READING BEHIND IT IS UNKNOWN, AND THE READER MUST BE FORCED TO SEE HOW MANY READINGS THERE ARE.**
  `display` = word + coverage in one string, so a box cannot print NORMAL without "1 of 3".
- **A DATED CONTRACT IS NOT A PRICE HISTORY.** The broker's VIX, DXY and US10Y roll; a roll day is one false return
  and a 20-day window carries it for a month. The added readings use only names with no roll.
- **TWO TEST RUNS ON ONE TEST DATABASE SPOIL BOTH.** Running the new test file while the full suite ran deleted
  `test_brotherbot.db` under it (the `client` fixture removes the file): a tail of false failures. The spoiled run
  was thrown away and the suite run again alone. Never start a second pytest in this repository while one runs.
- **THE FULL SUITE IS THE GATE, READ FROM ITS EXIT CODE** — as §6 already says; this window's count is in the commit.

**Do not do without his word:** D5 or any restart; a threshold of `stress-rule-v1`; opening `/stress` to standard
users; any read of a stress word by a bot, lane or desk; everything §15ap already lists.

## 15ar. WINDOW S, DAY TWO — 9 DEC 2026 (11:43 UTC): 5.268 IS ON THE BOX AND PROVEN; JOB 1 AND JOB 3 CLOSED; 5.269 MERGED ON HIS WORD, D6 GIVEN, NOT WITNESSED. READ THIS ONE FIRST, THEN THE TOP ENTRY OF OPEN_ITEMS. Blocks: `docs/BLOCKS_2026-12-08_WINDOW_S.md`

- **What happened, in order:** he pasted D5's tail (5.268 on the box, 10:48 UTC) and the Terminal window's reply →
  block M1 (one read for jobs 1, 2, 4 and the Stress Monitor) → M2 (the night per hour, the incidents, the holes,
  S4's rows) → his word "Build and marge" → 5.269 → D6.
- **Closed, each with its proof in the blocks file:** job 1 (5.267: 14 hours, three of them at the stall's load,
  0 QueuePool lines); job 3 (S4: NO EDGE, three identical runs, holdout sealed); the Stress Monitor on the box (pull
  5 of 5, route 200, 10 of 17); the five FRED names.
- **Open, in order:** D6's paste (5.269 on the box: `as_of` one day later, numbers unmoved) → job 2: a read-only
  block on the WINDOWS box before any repair command (the offending bars are only in `C:\brotherbot\
  compare_daily.txt`), then README R2's dry run for 8 Dec, apply only on his word with a fresh backup; 9 Dec's
  57-minute hole only after the day is over → job 4 on the morning of 10 Dec (the sweeper must not be restarted
  before) → job 5 on his yes, one at a time.
- **Left with him, nothing changed:** S4's NO EDGE sentence is false for five scans; D4 TIGHTEST cannot fire as
  coded (OPEN_ITEMS, top entry).
- **Laws learned today:**
  1. **A count across symbols is not a count per symbol.** My hourly table counted a minute present when ANY of 30
     symbols had a bar, and I wrote "56 expected" under it. It could never show that. Ask of every aggregate: which
     fault can this number NOT show?
  2. **A filter is a claim.** "Last 12 hours or open" hid the one incident the reading rule named. Write the rule
     first, then check the query can print every row the rule reads.
  3. **The first live answer is the first test of a label.** 5.268's `as_of` passed 58 tests and was one day wrong
     on the box, because the tests dated bars the way the code did. A test that shares the code's assumption proves
     the code agrees with itself (INTERNAL CONSISTENCY IS NOT CORRECTNESS).
  4. **An update block restarts what a later job needs to read.** D5 recreated the sweeper whose night-long memory
     was job 4. Before a restart, ask which open job reads this container's age.
  5. **Give him the next block with the read-back, tested, in the same message.** He pastes within minutes.


## 15as. WINDOW S, DAY TWO, LATER — 9 DEC 2026 (12:30 UTC): 5.269 IS ON THE BOX (D6 WITNESSED); 5.270 IS BUILT WITH TESTS AND A RESOURCE COMPARISON, NOT MERGED. READ THIS ONE FIRST, THEN THE TOP ENTRY OF OPEN_ITEMS. Blocks: `docs/BLOCKS_2026-12-08_WINDOW_S.md`

- **What happened after 15ar:** D6's paste (5.269 on the box, the four candle dates moved, no number moved) and the
  Terminal window's answer (their stress box is built, 2.32.0, not merged) → W16 given for job 2 → he pasted W16
  into bash on the Linux box (nothing ran) together with a ten-point request for 5.270 → a second message narrowing
  it to "measurement coverage, not trading behaviour" → "that is not rules, I want better" → "really need
  combination trading engine that can read all our evidence source".
- **5.270 as built:** `SILVER_VOL`; `asset-own-v1` (Metals only); `GOLD_SILVER_RATIO` descriptive; measured /
  missing / completeness; `freshness` as a name for the age; a data cache keyed by fingerprints of the stored rows.
  Lab comparison in the changelog: a repeated answer loads 12 rows instead of 23,410.
- **Open, in order:** his word on 5.270 (merge → witness the box → update block) · W16 in PowerShell on the Windows
  VPS → job 2's dry run · C1 if he wants COMEX looked at · job 4 on the morning of 10 Dec · job 5 on his yes ·
  his answer on the combination engine's first step (the evidence-source inventory).
- **Laws learned in this stretch:**
  1. **A LIST OF POINTS IS NOT ALWAYS A LIST OF RULES.** He wrote ten points, then ten narrower ones, then said
     neither was a rule: "only for your thinking, I want better". Build the intent, say point by point what was
     NOT built and why, and never call a judgment call his decision.
  2. **A CACHE KEY IS A CLAIM ABOUT EVERYTHING THAT CAN CHANGE.** The first fingerprint (count, newest stamp, sum
     of closes) was blind to a re-timed bar — this project's own incident — and to two stores of the same shape.
     The tests found both before anything left the container. Ask of every cache: which change does it not see?
  3. **A FASTER ANSWER CAN COST MORE THE FIRST TIME.** 5.270's first answer per worker is slower and holds more
     memory than 5.269's; only the repeats are cheaper. A comparison that shows one row of the table is a sales
     sheet. Show cold, warm and held.
  4. **"ENGINE" IN HIS MOUTH CAN MEAN A READER OR A DECIDER.** A reader of all evidence exists here
     (`combined_context`); a decider belongs to v7 under the plan. Ask which one before building either.
  5. **NAME THE BOX AND THE SHELL IN THE BLOCK'S FIRST WORDS.** W16 said "Windows VPS, PowerShell" in its heading
     and still went into bash. The next Windows block starts with a line that fails loudly and harmlessly in bash.

## 15at. WINDOW S, DAY TWO, CLOSE — 9 DEC 2026 (12:36 UTC): 5.270 MERGED ON HIS WORD, D7 GIVEN (NOT WITNESSED), **NO UPDATE UNTIL 6 JAN 2027**. READ THIS ONE FIRST, THEN THE TOP ENTRY OF OPEN_ITEMS. Blocks: `docs/BLOCKS_2026-12-08_WINDOW_S.md`

- **His words:** "Also marge and give final update for box. then no error and no update untill 4 weeks."
- **State:** the box branch holds 5.270 (read `git log` for the merge). The box itself: 5.269 at 11:56 UTC (D6);
  5.270 only once D7's paste is read. The Terminal's stress box (their 2.32.0) is their merge, their box.
- **A new window before 6 Jan 2027 does NOT build.** It reads: D7's paste if it is still owed; job 2's dry run and,
  on his word, the repair (8 Dec, 1m; then 9 Dec 03:25–04:21); job 4's sweeper reading; whatever he pastes.
  It proposes no version. If he asks for one, say the freeze is his own word of 9 Dec and ask whether it is lifted.
- **Waiting for after the freeze, his decisions:** the evidence-source inventory (first step toward the
  combination engine he asked for); asset-own-v1 beyond Metals; COMEX (block C1); S4's false sentence; D4 TIGHTEST;
  job 5's four items.
- **Law learned:** **READ THE RUN FILE BEFORE YOU TRUST THE TASK.** W16 showed `repair_run.cmd` still holding
  three `--apply --yes` lines from 3 Dec behind a task that says "Ready, last result 0". A scheduled task is a
  loaded instruction; what it would do today is in the file, not in its status.

## 15au. WINDOW S, DAY TWO, AFTER D7 — 9 DEC 2026 (13:03 UTC): **5.270 IS ON THE BOX AND WITNESSED.** THE FREEZE RUNS UNTIL 6 JAN 2027. READ THIS ONE FIRST, THEN THE TOP ENTRY OF OPEN_ITEMS. Blocks: `docs/BLOCKS_2026-12-08_WINDOW_S.md`

- **State:** box `app 5.270  sweeper 5.270  head 16eb907` (13:00 UTC). Draft pull request 187 holds docs only
  (the COMEX source report and these notes); it changes no code and waits for his word like any merge.
- **Next, in order:** W17's paste (dry run of the repair, Windows, PowerShell) → his word, a fresh backup, the
  apply for 8 Dec 1m → 9 Dec's window → job 4 on the morning of 10 Dec → nothing else before 6 Jan 2027.
- **COMEX:** CME refuses scripts in its own words; the free history is weekly (MetalCharts, from Sep 2023). On his
  "you do what is good" the build was put AFTER the freeze, with the reasons written down. He may send the
  drafted note to CME.
- **Laws learned:**
  1. **WHEN HE HANDS YOU THE DECISION, WRITE THE REASONS WHERE HE CAN OVERRULE THEM.** "You do what is good" is
     not a merge word, not a deploy word and not the end of his freeze.
  2. **A SOURCE THAT SAYS NO IN WORDS IS NOT A TECHNICAL PROBLEM.** CME's 403 carried its terms. The answer to it
     is a question to CME or a person's own download — never different headers.

## 15av. WINDOW S, DAY TWO, AFTER W17 — 9 DEC 2026 (13:18 UTC): **THE DRY RUN WAS REFUSED BY THE 48-HOUR RULE; THE REPAIR WAITS FOR 12 DEC.** READ THIS ONE FIRST, THEN THE TOP ENTRY OF OPEN_ITEMS. Blocks: `docs/BLOCKS_2026-12-08_WINDOW_S.md`

- State: 5.270 on the box (witnessed 13:00 UTC). Freeze until 6 Jan 2027. Pull request 187 is a draft, docs only.
- Job 2: W18 (one window, 8+9 Dec, 1m, dry run) from 12 Dec 00:01 UTC; then his word, a fresh backup, the apply;
  then one line to the Terminal window with the counts.
- His word "forget sir official" was read as: the CME route is dropped. Marked as a reading, not as his sentence.
- **Law learned: a command has two ends. Read the receiver's refusals before you write the sender's line.** W17
  was written from the README and the Windows tool; the rule that stopped it sits in the first lines of
  `app/services/candle_repair.py`. A refusal that is in the code is not a surprise, it is an unread page.
- **Law learned: when a tool takes whole days, "after the day is over" is not the date — add the receiver's
  margin.** I had written "9 Dec after that day is over (10 Dec)"; the true first moment is 12 Dec 00:01 UTC.

## 15aw. WINDOW S, DAY TWO, THE CARD — 9 DEC 2026 (14:50 UTC): **5.271 BUILT (NEWS · MACRO CARD), NOT MERGED. NO PINE ALERT SINCE 8 DEC 14:33 UTC (THE BOT WINDOW'S FINDING).** READ THIS ONE FIRST, THEN THE TOP ENTRY OF OPEN_ITEMS. Blocks: `docs/BLOCKS_2026-12-08_WINDOW_S.md`

- State: box 5.270. 5.271 on pull request 187 (draft). Owed: his "merge", D8, its paste. Then W18 from 12 Dec.
- The freeze was lifted by "and fix please" for this one display-only fix; it stands for the rest.
- **Law learned: a row's stamp is the SENDER'S clock. A stamp that stands still is not a sender that stopped.**
  I read two equal stamps and wrote "stopped in the same second". They were posted every 30 minutes with the
  same `as_of`. Before writing "stopped", ask the sender what its clock is.
- **Law learned: a dict that is journaled is not a place to fix a display.** The card draws `snapshot.macro`;
  that dict is stored as evidence and fingerprinted. The fix went beside it (a new read model), not into it.
- **Law learned: when two numbers disagree by rounding, do not pick a rounding — say a clock time.** The
  rounding inside `news_state` decides when BLOCK begins; moving it to match a list would have moved a threshold.

## 15aw-b. WINDOW S, DAY TWO, NIGHT — 9 DEC 2026 (21:56 UTC): **5.271 IS ON THE BOX AND WITNESSED; THE EA'S JOURNAL WAS READ; NO WATCHING WITHOUT HIS WORD.** (numbered 15aw-b on 15 Dec: the macro window's section of 10 Dec holds 15ax)

- **HIS RULE OF TONIGHT (verbatim): "Please no auto subscription. when i write then check sir."** Do not subscribe
  to a pull request's activity and do not schedule check-ins on your own. Open the draft pull request, say so,
  and read its checks when he writes. Done at once: pull request 189 unsubscribed, its pending check-in deleted.
  (My reading: it covers this window's pull requests and reminders; it is not a word about the box.)
- **STATE:** box at 5.271 (`429a05f`; D8 at 15:06 UTC, L1 at 16:38 UTC: 0 restarts, 0 answers 5xx, 0 pool lines at
  about 9 requests a second). Pull request 188 merged on his word (`abb264c`, documents and one test). Pull
  request 189 is a DRAFT, documents only, head `c810f25` green at 19:10 UTC — merge only on his word.
- **THE FREEZE STANDS to 6 Jan 2027.** JOB 2: W18 on or after 12 Dec 00:01 UTC, then his word and a fresh backup.
  JOB 4: first reading after D8 taken (sweeper 795.8 MiB of 3 GiB after 1 h 34 min, 0 restarts). JOB 5 untouched.
- **WHAT THE EVENING FOUND (blocks file, E1–E4):** the BrotherSniper MT5 EA (`BS-MT5`, `pine_ver 18.12`) posts its
  own journal to our signal door in TWO builds (`18.12-mt5.2` old, hidden process; `18.12-mt5.5` meant to run),
  one demo account not registered with us; it has no line to the brain. Our WATCH ONLY message hears
  `event: fired`, which the EA sends for SMART_SCALP only — its pullbacks (`placed` → `executed`) are silent.
  Asked of Shyam, not built: a message at a pullback's first `placed` and at `executed`, and a head line that
  does not say NOT TRADED. Pine's two-day silence was EXPIRED TradingView alerts; he re-activated them 9 Dec.
- **THE OTHER WINDOWS:** the Terminal draws the macro readings (their 2.33.0). The bot window sleeps to about 23
  Dec; nothing was stopped. **Watch from about 14 Dec:** the DXY line on `/desk/news-state` (DISAGREE = a fresh
  stamp over stopped bars; the snapshot's gate does not read the bars — a gate change is his word).
- **NOT DONE, NAMED:** the 15 Traceback lines of L1 (no 5xx beside them) are not explained; block L2 was promised
  and not written. Polish of 5.271 (an age in days; the earlier official value with its date) waits for 6 Jan.
- **LAWS LEARNED THIS EVENING:** (1) a row keeps its LAST line — never count events from a row's stored
  `event`; count them in the door log. (2) Two lines under one id are two POSTS, not two trades — who posted is
  not who traded. (3) A label is not a sender: `BSv18` covers Pine and the session caller, `BS-MT5` two builds.
  (4) "No signal" and "no sender" look the same from our door; ask which before writing either.
## 15ax. THE MACRO WINDOW — 10 DEC 2026 (17:00 UTC, corrected 17:25 UTC): **5.272, 5.273 AND 5.274 ARE ON THE BOX AND WITNESSED (N2 at 17:13 UTC: `app 5.274  sweeper 5.274  head bdafe01`, 0 tracebacks). WHERE THIS SECTION BELOW STILL SAYS "5.274 NOT WITNESSED", THIS LINE WINS. THE NOTE FOR THE TERMINAL WINDOW IS IN THE TOP ENTRY OF OPEN_ITEMS. THE WINDOW IS CLOSED.** READ THIS ONE FIRST, THEN THE TOP FIVE ENTRIES OF OPEN_ITEMS. The next prompt is `docs/NEXT_WINDOW_PROMPTS.md` §Q

- **What this window was:** one day on the macro pages, every step started by a paste of his screen. 5.272 the
  scorecard (published precision, a superseded release does not vote, the rate decision's official figure); 5.273
  the Evidence Board quick view (six boxes + a card per upcoming release, `market-intel-v1`), the payrolls matcher
  (`macro-scorecard-v6`, 12 reaction rows pruned on the box), the forecast line counting releases ahead; 5.274 two
  display faults of 5.273's boxes. Pull requests 190, 191, 192, 193. Blocks M1, R1, R2, N1, N2 are in CHANGELOG /
  OPEN_ITEMS, each as the tested text.
- **State:** box `app 5.273  sweeper 5.273  head dddd170` (his N1 paste, 16:27 UTC). 5.274 is display only. He said
  he reports only if N2 shows an error — so silence after N2 is NOT a witness; if the next window needs 5.274
  proven, ask for N2's last three lines.
- **Owed / open:** R1 (the rate decision's official figure, waits on FRED's 10 Dec row); the release card has never
  been seen with a real release (the calendar held none ahead) — first witness is next week's calendar; the
  "his to decide" lists of the 14:45, 16:00, 16:30 and 16:50 entries; the MT5 calendar export on the Windows box
  (it fills eight scorecard rows AND the Terminal's "Actual —"). Window S's thread is untouched: W18 from 12 Dec (15av).
- **The freeze stands until 6 Jan 2027.** Every build today was lifted by his own words for that build only.
- **Law learned: A TEST FED THE SHAPE THE CODE WANTS PROVES THE CODE AGREES WITH ITSELF.** The news box read `title`;
  the test handed it a dict with `title`; the page printed "HIGH" and nothing after it. Build the input from the
  real producer (`news_facts.board`), not from a dict typed beside the assertion.
- **Law learned: WHEN A STANDING GUARD FAILS ON NEW CODE, THE CODE MOVES.** The first quick view read the Stress
  Monitor and said "no probability". Three guards failed (two fences, one wording rule). None was edited; the card
  links to `/stress` and says "not a probability". Widening a fence is his decision, asked as a question.
- **Law learned: READ A PASTED ROW FOR ITS UNITS.** `latest -6.0K · previous 3.6% · expected 4.5%` is two releases
  under one label. It was on his screen in the first paste of the day and I read past it twice. A matcher that
  takes a word ("nonfarm") takes every report that has the word: three matchers had the same fault.
- **Law learned: A LONG BLOCK IS NEVER TYPED INTO THE CHAT.** I mistyped M1's last line copying it. Since then the
  hand-over is one short command that runs the merged, tested block out of the CHANGELOG on the box
  (`git show origin/<branch>:docs/CHANGELOG.md | grep -m1 '<block title>' | sed 's/^    //' | bash`), and the
  merged text is diffed against the tested file before it is given.
- **Law learned: THE TEST DATABASE IS SHARED AND "NOW" IS SHARED TOO.** A test that seeds a headline at the real
  clock becomes the newest event of every news test after it (four failed). Seed years away, or delete in `finally`.
- **Law learned: NEVER RUN TWO pytest PROCESSES IN ONE CHECKOUT.** The fixture deletes and rebuilds
  `test_brotherbot.db`; a focused run during a full run corrupts the full run silently.
- **This sandbox:** FRED and the page's CSS host are blocked, so no official figure can be checked here and no
  screenshot is true to the page. Say so; the box is the witness.

## 15ay. WINDOW S — 15 DEC 2026 (17:41 UTC): **REPO AT 5.279 (MERGE `6710491`); THE DXY BIAS WAS FRIDAY'S FOR FOUR DAYS; X1 NOT READ BACK**

- **State.** This window's branch holds the box branch (5.279) plus its own documents; pull request 189 is a draft,
  merged only on his word; no subscription, no check-in (§15aw-b). The box's version is NOT SEEN since 10 Dec.
- **His direction of 15 Dec:** "we do not want more develop now. we want system performance and stability" and
  "Make system stable data automatic server clean old data so can system run along." Read with the freeze (6 Jan
  2027): measure first (block X1), clean nothing before he names the line.
- **The fault and the law it teaches: A FRESH STAMP IS NOT A FRESH CANDLE.** The bot box's pusher stamped the DXY
  row `now` from a dead contract's bars; our gate reads only the stamp, so Friday's trend passed as LIVE from about
  11 Dec 21:00 UTC to 15 Dec about 17:30 UTC. The Freshness Law was kept by the letter and broken in fact. Evidence
  rows of that stretch are marked in OPEN_ITEMS; any DXY cut excludes them. The gate change is his word, not built.
- **A correction worth carrying:** two things another window called NO SOURCE have one here by code: a per-bar
  spread on `/api/v1/market/candles` and the real 10-year yield (FRED DFII10) in `/api/v1/macro/engine`. Before
  saying NO SOURCE for the platform, grep the route and the series list; before saying it IS served, read the box.
- **His word on length, 15 Dec 19:31 UTC (binding):** "why write lot here sir. please only write massage what i need
  to know and command." An answer is a few lines and the one block; tables, reasoning and what-it-hides lists go
  to the blocks file, not to him, unless a line changes what he must do.
- **Done the same evening on his word:** W20 on the Windows box (reporter service `BrotherBotReporter`: `DXY_Z6` →
  `DXY_H7`, one restart, 19:01 UTC), proved by X2 and X3. **A contract roll needs this by hand every quarter**
  (March next for DXY; VIX rolls monthly and is dead since 14 Dec, not fixed). The daily comparison cannot see a
  dead contract (it said MATCH).
- **20:46 UTC — VIX and a correction.** Block W21 (`VIX_Z6` → `VIX_F7`, the name he gave; NOT SEEN by me in the
  terminal) given on his word, not yet run; X4 (read-only) is ready for after it. **A COUNT OF AN EMPTY COLUMN
  IS NOT A COUNT OF AN EMPTY SOURCE:** my "calendar actual 0 of 133" read `economic_events.actual`, the feed's
  field, which nothing fills by design; MT5's calendar values live in `mt5_calendar_values`, never read by a
  block of mine. Before a "0 of N", name which writer fills the column. His questions on outside vendors, news
  impact scoring and signal performance are answered from the code in the blocks file; nothing was built.
- **21:13 UTC — W21 run by him; 5.280 built on his word, NOT MERGED.** Reporter 1.13.0 follows a dated contract
  forward by itself (CHANGELOG 5.280; README "Dated contracts roll by themselves"). The setting on the Windows
  box is never rewritten and may name an old contract: **read the reporter's `contract` log line, not the
  setting, to know what is pushed.** The rule was proved against a faked terminal only; the first real roll (VIX,
  January) is the witness: `C:\brotherbot\contract_rolls.log`. Deploy order: Linux box first (it serves the
  files), then the Windows fetch by hash. An agent-file release is a platform release: version, CHANGELOG, marker
  test, the three reporter-version pins and the README's pinned compare hash all move together.
- **21:23 UTC — 5.280 MERGED (`28c6b63`), NOT ON ANY BOX.** VIX is back (X4: `VIX_F7`, bars on every timeframe).
  Next: D9 on the Linux box, then W22 on the Windows box, both in the blocks file. **New open item: the MT5
  calendar push delivered 450 rows once, on 10 Dec, and stopped; 0 actuals.** Read the Windows side before any
  paid feed is discussed.
- **22:02 UTC — 5.280 IS ON BOTH BOXES** (D9 and W22 read back; the reporter's log: both contracts confirmed and
  pushed). The live terminal offers ONE contract of each chain at a time, so `ASSUMED` is the normal word in the
  log between rolls and is not a fault. MT5's calendar carries no actual (his own export: 339 events, 0). His
  word of the night: "Make it stable that next 1 year can run system without problem": worked by measurement,
  Y1 (Linux) then a Windows half, then one fix at a time on his word. US10Y: see OPEN_ITEMS; a note price needs
  its own name before anything pushes it. **A traceback prints the text of the file ON DISK, not of the code
  that ran: after a file swap, a source line in a log proves nothing about which version failed.**
- **Where the record is:** `docs/BLOCKS_2026-12-08_WINDOW_S.md`, the 15 DEC section (both notes, block X1 word for
  word, what it hides); OPEN_ITEMS, top entry.

- **22:24 UTC — 5.281 BUILT, NOT MERGED** (his word: "Build us10Y"). The T-note PRICE lands under `UST10Y`; `US10Y`
  stays the yield; compare 1.1.3; reporter unchanged. Going live needs, in order and each on his word: merge, the
  Linux update, a Windows block that ADDS `UST10Y_H7` to the reporter's list (W20/W21 REPLACE a name: write a new
  variant), then the reporter's `contract` line. The bias word on the card is the sender's, not solved here.
  **Law: A NAME THAT MEANS TWO INSTRUMENTS IS FIXED AT THE DOOR, NOT IN EACH READER.** His Telegram question
  (NVDA / ANT / forex) is answered from the brain's code in the top entry of OPEN_ITEMS; the brain is not ours.

- **22:33 UTC — 5.281 MERGED (`c0f5fa5`), THE BOX STILL 5.280.** D10 is given and not pasted back; the Windows
  block that adds `UST10Y_H7` is not written. His direction after the year check: collect data, then win rate
  (shorter TP, entry nearer the SL): start from `lane_observations.mfe_r / mae_r`, read-only, a hypothesis only.

- **22:51 UTC — 5.281 IS ON THE LINUX BOX (D10 read back).** W23 (Windows, adds `UST10Y_H7`) is given, not pasted back.
  The Terminal asked two builds (`terminal_evidence` on `/ai/ask.json`; a daily history route of `DGS10`) and one
  question (bid and ask on the chart bridge): not built, his word first; the question waits for a read on the box.

- **23:14 UTC — `UST10Y_H7` IS PUSHED (W23 read back). 5.282 IS BUILT, NOT MERGED, NOT DEPLOYED** (his approval of the
  Terminal's two asks: `terminal_evidence` on `/ai/ask.json`; `GET /api/v1/macro/yield-history`). His rule for it:
  nothing invented, proof before change, no production deployment without approval, one acceptance block for
  four things. P1 (read-only) is given, not pasted back. **Law: A REPORT IS "READ" ONLY WHEN A PROVIDER ANSWERED
  THE CALL THAT HELD IT; "sent" is not "read".**

- **23:47 UTC — 5.282 MERGED (`206f231`); D11 GIVEN, NOT PASTED BACK.** P1 read: the bridge sends bid, ask and spread
  (no tick time); `mt5_accounts` id 4 is a dead duplicate of `52901228` (the Terminal's OFFLINE line; his word
  before touching it); no signal for NVDA / ANT exists in 14 days (that, not Telegram, is why no message comes).
  Next: the acceptance block with the four proofs, then the Terminal note. **Law: A NAME TEST IS NOT A MEANING
  TEST** (my block called `spread_points` a time key because it ends in "ts").

- **23:55 UTC — 5.282 IS ON THE BOX (D11 read back).** The acceptance block A1 is given, not pasted back; the Terminal
  note is written only from its read-back.

**00:00 UTC, 16 Dec — A1 READ BACK.** Three of his four acceptance points for 5.282 are proven on the box (the
official yield history; yield kept apart from the note's price; bid and ask through the platform). The first is
NOT: the box holds no enabled model with a stored key, so `terminal_evidence.read` has never been true outside the
tests. He adds a model in the Terminal's Ask AI panel, then block A2 (blocks file). The note for the Terminal is
in the blocks file and says the same, including what was not witnessed. **Law kept: AN ACCEPTANCE BLOCK MUST BE
ABLE TO SAY "CANNOT BE PROVEN HERE" — A1 had that branch and it is the one that fired.**

**00:15 UTC, 16 Dec — A2 READ; ID 4.** `ai_model_keys` holds 0 rows on the box: point 1 waits for his own key.
He gave his word to solve `mt5_accounts` id 4; it is audit item DB-07 and has TWO halves (deactivate the dead row;
archive the trade copies stored under both rows) — T1, read-only, is given first. **Law earned again: MY OWN
FILTER HID THE ROW THE BLOCK WAS ABOUT. A filter written for one command is re-read against every new command's
output before it is reused — "name anything your own command hides" starts with finding it.**

**00:25 UTC, 16 Dec — T1 READ; THE "DUPLICATE" IS TWO USERS.** Row 4 (user 4, silent since 15 Sep) and row 5
(user 14, live) carry the same login; nothing is stored twice. I had called row 4 a dead duplicate from a paste
that did not print the user column. Row 4 is NOT changed; T2 (who owns what, who is logged in) is given. **Law:
"DUPLICATE" IS A CLAIM ABOUT EVERY COLUMN THAT MAKES TWO ROWS THE SAME THING — READ THE OWNER BEFORE THE WORD.**

**00:35 UTC, 16 Dec — T2 READ.** The V18 reporter has reported under user 14 since 15 Sep; Shyam (user 4) and
the Terminal see only user 4's silent row 4. Three ways are written in the blocks file; way 1 (a key of user 4 on
the V18 reporter service) is recommended and waits for his word. Nothing is changed. **Law: A STATUS PAGE THAT IS
RIGHT ABOUT ITS OWN ROWS CAN STILL BE WRONG ABOUT THE SYSTEM — ASK WHOSE ROWS IT IS ALLOWED TO SEE.**

## 15az. WINDOW S, HANDOFF — 16 DEC 2026 (00:58 UTC): **BOX AT 5.282 (`206f231`, WITNESSED BY HIS D11 PASTE, 15 DEC); THREE OF FOUR ACCEPTANCE POINTS PROVEN; `mt5_accounts` ROW 4 INACTIVE; NOTHING WAITING ON THIS WINDOW.** READ THIS FIRST, THEN THE TOP SIX ENTRIES OF OPEN_ITEMS. The next prompt is `docs/NEXT_WINDOW_PROMPTS.md` §R

- **What this side owns and does not.** The platform (`/srv/brotherbot`, app + sweeper + db) and the two reporter
  services on the Windows VPS. NOT the bot box's v7 / brain, NOT the Terminal (`/srv/signalmesh-terminal`, its
  own window, 2.35.0 on the box; 2.36.0 drafted, it will send `chart.terminal_evidence`), NOT Pine.
- **State, each with its witness.** Linux box: `app 5.282  sweeper 5.282  head 206f231`, 0 tracebacks (his D11
  paste, 15 Dec). Box branch `claude/quirky-davinci-8wvfxd`; a documents-only merge follows this section, so the
  branch head is NEWER than the box's — no update is owed for it; witness both before any command. Windows VPS
  (his W24 paste, 16 Dec 00:53 UTC): `BrotherBotReporter` pid 7500 since 15 Dec 23:01 (reporter 1.13.0, compare
  1.1.3, 31 symbols ending `UST10Y_H7`); `BrotherBotReporterV18` pid 2052 since 21 Nov (1.12.1 in memory, pushes
  no candles, reports executor health). The two services hold two different keys = two platform users.
- **Built on his orders during the freeze, all on the box:** 5.280 (dated contracts follow forward by
  themselves), 5.281 (`UST10Y` = the 10-year NOTE's price; `US10Y` stays the Treasury YIELD), 5.282 (Ask AI reads
  the Terminal's Evidence Report; `GET /api/v1/macro/yield-history`). The freeze runs to 6 Jan 2027: read-only
  blocks, the candle repair, a fault that stops the system, or a build he names — nothing else.
- **His acceptance of 5.282 (his four points, 15 Dec 23:07 UTC), read from his A1 and A2 pastes:** yield history
  PROVEN (61 official rows, holes listed not filled) · yield apart from note price PROVEN (`UST10Y` refused 400)
  · bid and ask through the bridge PROVEN (no tick time is sent) · **`terminal_evidence` read by a real model: NOT
  PROVEN — `ai_model_keys` holds 0 rows.** He adds a model with his own key in the Terminal's Ask AI panel, then
  block A2. Never write that 5.282 is "accepted".
- **The account rows (his T1, T2, W24, T3 pastes).** Login 52901228 is on row 4 (user 4, `V18-AI`, silent since
  15 Sep, **`inactive` since 16 Dec 00:56 UTC, audit row 532**) and row 5 (user 14, `copy`, live). User 4 is his
  superadmin login and owns V7's row 3. ONE USER PER REPORTER IS THE DESIGN: `VPSStatus`, the executor health
  ledger and the identity journal are per user. **Never give two reporters one user's key.** His login and the
  Terminal cannot see row 5 through `/api/v1/accounts`; an owner-wide read is a build he has not ordered.
- **How he works, as he said it in this window.** "why write lot here sir. please only write massage what i need
  to know and command." · "save token please" · "Please no auto subscription. when i write then check sir." (the
  harness subscribes each new pull request by itself: unsubscribe at once, twice if it comes back) · "I do not
  want anything false sir." · "Merge only when I say merge." One paste per step; the block word for word; what
  correct output looks like; what the block hides. Long reasoning goes to the blocks file, not the chat.
- **Laws earned 15 and 16 Dec (the mistakes are mine; each is in the blocks file with its time):**
  1. **READ THE REPOSITORY'S OWN RECORDS BEFORE NAMING A THING.** I called row 4 a "dead duplicate" and wrote "NOT
     KNOWN why the doubled tickets are gone"; OPEN_ITEMS of 3 Dec held both answers.
  2. **A RECOMMENDATION IS A COMMAND IN WAITING: READ THE CODE IT TOUCHES BEFORE GIVING IT.** I recommended the
     key move, he approved it, and only then did I read that the status row is per user. It was withdrawn before
     any change — by luck of order, not by method.
  3. **"DUPLICATE" IS A CLAIM ABOUT EVERY COLUMN: READ THE OWNER FIRST.**
  4. **A FILTER WRITTEN FOR ONE COMMAND IS RE-READ AGAINST EVERY NEW COMMAND'S OUTPUT.** My traceback filter hid
     the very row a block was about; found in the stand-in test.
  5. **AN ACCEPTANCE BLOCK MUST BE ABLE TO SAY "CANNOT BE PROVEN HERE".** A1's did, and that branch fired.
  6. **A STATUS PAGE THAT IS RIGHT ABOUT ITS OWN ROWS CAN STILL BE WRONG ABOUT THE SYSTEM: ASK WHOSE ROWS IT MAY
     SEE.**
  7. Carried: a fresh stamp is not a fresh candle · a name that means two instruments is fixed at the door · a
     report is "read" only when a provider answered the call that held it · every clock time in a document comes
     from `date -u`, never from memory.
- **Practical.** The suite is `rm -f .env test_brotherbot.db && pytest -q`, about 7.5 min, one process at a time;
  3040 passed, 51 skipped in the first 90 minutes of a UTC day (one test skips then), 3041 / 50 otherwise. Every
  block is tested in the scratchpad stand-ins first (blocks file says how) and given word for word. A stand-in
  seed run without its `BB_DATABASE_URL` writes a stray `brotherbot.db` into the working copy: set it.

**01:36 UTC, 16 Dec — AFTER THE HANDOFF: Y1 READ.** Pull request 203 is merged (`b0c62ab`). Y1 says the system
does NOT reach one year as it stands: 93 GB free, nothing is ever trimmed, and the 14 nightly dumps multiply the
database's growth — full in about six to eight months on a straight line; and no container log has a size limit.
Nothing is changed; each fix is his word (top entry of OPEN_ITEMS). Prompt R's JOB 2 now starts from this read,
not from giving Y1 again. **Law: A BACKUP THAT KEEPS N COPIES GROWS N TIMES AS FAST AS WHAT IT BACKS UP — COUNT
IT IN THE DISK'S YEAR.**

**10:52 UTC, 16 Dec — Y2 READ; 5.283 BUILT.** On his "do best sir" I read the code first and found my Y1 line on
`metal_telemetry` wrong (it already prunes to 14 days). Y2 then showed the real one-year risks: **no backup copy
leaves the server** (the receipt says `offsite: NOT CONFIGURED`), and the app's log grows about 70 MB a day with no
limit. 5.283 puts a 1 GB limit on the app's and the sweeper's log in the compose file; it is in a draft pull
request, **not merged, not deployed**. The order after it, each on his word: off-server backup pull (DB-12, block
K) → only then keep 7 dumps → clear the build cache → the hand-made `pre-*` files by name. **Law: A CLEAN-UP THAT
ALREADY EXISTS IN THE CODE IS FOUND BY READING THE CODE, NOT BY DIVIDING ROW COUNTS.**

**11:19 UTC, 16 Dec — 5.283 ON THE BOX.** Merged on his word (pull request 204, `5724efd`), D12 run by him: both
containers 5.283, docker reports the log limit on both, no Traceback. The box is at **5.283 / `5724efd`**; §15az's
"5.282 (`206f231`)" is history. Next on the one-year list, on his word only: the off-server backup pull.

**12:06 UTC, 16 Dec — THE OFF-SERVER BACKUP COPY IS INSTALLED (DB-12).** Blocks K1 to K7, all run by him: one
line in `authorized_keys` on the Linux box for the Windows backup key (one door, three words), the first copy
proven by its sha256 on the Windows box, the receipt stored, the watcher GREEN, a nightly task at 23:10 UTC with
no stored password. **Not yet seen: a night** — tomorrow's read-only block, which also reads the Linux box's time
zone. `BACKUP_KEEP` stays 14 until then. **Law: BEFORE SAYING "NEVER DONE", "NOT KNOWN" OR "I WILL KEEP IT OUT",
SEARCH THIS REPOSITORY FOR THE THING — three times today its own records already held the answer.**

**12:42 UTC, 16 Dec — CANDLES IN REAL TIME; THE OUTSIDE WITNESS RED AND READ TO THE LAST BAR.** PR 205 merged on
his word (`26a7ff2`, documents). Blocks C1 to C3, read-only, run by him: 31 of 31 symbols arrive within about two
minutes of the bar's close; `mt5_outside_witness` is RED with 43 of 310 series, and the 43 add up exactly: one
one-hour hole on every symbol's 1m (1,467), UST10Y's unloaded history (7,770), VIX and DXY compared across a
contract rename (6,062 different, 422 extra, DXY 2,545 missing). Nothing repaired, nothing given; the three
decisions are at the top of OPEN_ITEMS. **Law: A COMPARE TOOL WITH TWO WINDOWS HEALS AT TWO SPEEDS. BEFORE SAYING
"IT WEARS OFF", NAME THE SLOWEST WINDOW.**

**13:06 UTC, 16 Dec — 5.284 BUILT (NOT MERGED): HOLES ARE FILLED, AND ONLY HOLES.** PR 206 merged on his word
(`cf118ea`). His order: "fill missing bars only … solve permanetly". Cause read in the code: the reporter re-sends
its newest 100 bars and nothing looks back. Built: the ingest's `only_missing` (receiver-side, cannot overwrite)
and `mt5_fill.py`. The box is still **5.283 / `5724efd`**. Next, each on his word: merge, D13, then the Windows
blocks F2 to F4 written from F1's paste. **Law: A TOOL THAT SETS A WINDOW IS NOT A TOOL THAT FILLS A HOLE. WHEN
THE ORDER IS "ADD ONLY", THE RECEIVER MUST BE THE ONE THAT REFUSES TO OVERWRITE.**

**14:16 UTC, 16 Dec — THE HOLES ARE FILLED AND THE FILL IS NIGHTLY.** 5.284 merged on his word (`b1d011f`), D13
run by him: the box is at **5.284 / `b1d011f`**. Windows blocks F1 to F4, all run by him: `mt5_fill.py` fetched,
dry run explained against the comparison to the bar, apply 11,484 of 11,484 read back, and `compare_daily.cmd` now runs the
fill before the comparison (task `BBCompareDaily`, 03:10 Windows time). The witness is RED 27 of 310 for known
reasons (old-contract VIX and DXY bars, 19 single bars, VIX 1m's 1,180). A night is NOT SEEN. **Law: PREDICT THE
NUMBER BEFORE THE DRY RUN AND WRITE IT DOWN; THE DIFFERENCE IS WHAT YOU DID NOT UNDERSTAND.**

**15:12 UTC, 16 Dec — A NEW WINDOW NOW STARTS FROM ONE PAGE.** His word: "make something that new window can not
make mistake". Found while doing it: this file's opening lines and its section 16 were months old, and section 16
told the next window to subscribe to pull requests. Built: `docs/START_HERE.md` (his rules in his words, fifteen
mistakes already made, the state with its witness, what is open, block S0 tested in a stand-in and NOT yet run on
the box, the one-sentence first message), `tests/test_start_here.py` (the page moves with every release, stays one
page, its block cannot write, CLAUDE.md and this file point at it), a short section in CLAUDE.md. No app code, no
version change, nothing for the box. **Law: A HANDOFF THAT ONLY GROWS IS READ FROM ITS OLDEST LINE. THE PAGE A NEW
WINDOW STARTS FROM MUST BE SHORT ENOUGH TO BE REPLACED, AND CHECKED BY A TEST, NOT BY A PROMISE.**

**16:33 UTC, 16 Dec — THE GO-LIVE BLOCKERS, ONE AT A TIME; THE FIRST IS THE RESTORE DRILL.** He asked for a
15-point go-live audit; given as a status (`docs/GO_LIVE_STATUS_2026-12-16.md`, NOT READY). His word then: solve
the blockers, restore drill first. `scripts/restore_drill.sh` fixed (REC-01 and two more), run for real in a docker
stand-in here, R1 given, R2 and R3 written and tested. Nothing ran on the box. **Law: WHEN THE CONTAINER CAN RUN
THE REAL THING, RUN THE REAL THING; A STAND-IN OF A STAND-IN HAD LEFT THE DRILL'S CONTAINER LINES UNRUN FOR
THREE WEEKS.**

**17:21 UTC, 16 Dec — THE RESTORE DRILL PASSED ON THE BOX.** R1 read, pull request 208 merged on his word
(`3d742ab`), R2 run by him at 16:58 UTC, R3 at 17:20 UTC: the nightly dump of 15 Dec restored in 1,248 s without
an error, counts beside live, everything removed. REC-01 closed. Next blocker in his order: the SSH read.

**18:18 UTC, 16 Dec — SSH PASSWORD AND ROOT LOGIN ARE OFF ON THE LINUX BOX; NO GO-LIVE P0 IS OPEN.** Read first
(H1 to H3): no sign of a break-in, but he himself logged in by password. So: his own key (P1, his PC), its public
half on the box (P2), a key login witnessed in the box's log (P3), then one new file
`/etc/ssh/sshd_config.d/00-signalmesh.conf` and a reload (P4), then a fresh login witnessed again. He logs in to
Linux by SSH from his PC's cmd with that key; the Windows VPS by Chrome Remote Desktop. NOT SEEN: the backup pull
of tonight after the change. Open on his word: a reboot wanted by updates, port 8443's unknown process. **Law: A
GUARD READS THE LOG LINE OF THE WINDOW IT RUNS IN, NOT THE INSTRUCTION IT WAS GIVEN WITH; "in the new window" was
run in the old one, and only the block's own check of this window's address and port kept P4 from being
runnable there.**

**19:05 UTC, 16 Dec — THE LINUX BOX REBOOTED ON HIS WORD AND CAME BACK BY ITSELF; PORT 8443 IS HIS BRAIN.** Q1
read every listening port and who starts it (nothing by hand), Q2 the readiness (ssh.socket enabled, start image
there), B1 the guarded reboot at 18:55 UTC, Q3 the comparison: 13 of 13 containers, 14 of 14 ports, database clean
and ready in 61 s, candles arriving. The box also carries his other projects; a reboot is never only the
platform's. **Law: BEFORE A REBOOT ASK WHAT WAS STARTED BY HAND; "enabled at boot" is read per service from the
box, and a one-line list written BEFORE is the only honest AFTER.** My Q3 labelled a CET start time as UTC; the
stand-in ran in UTC and could not see it.

**16 Dec 2026, 22:52 UTC — 5.285 is BUILT, NOT MERGED, NOT DEPLOYED: `plan-compare-v1`, AI plans beside lane
plans in one cell shape (`GET /ai/plan-compare.json`).** He ordered it with "that you can do". It is a table that
may PROPOSE; it never names a winner and it is in no decision path. PR 209 was merged at 19:18:35 UTC. The Ask AI
fault (a model that thinks first gets an answer limit of 1,200) has a cause and a proposed fix and NO word.
Laws of the day: **A SHORT WORD OF CONSENT COVERS THE LAST THING NAMED, NOT EVERYTHING ON THE TABLE** (two builds
were proposed, "that you can do" followed the second, so one was built and the other asked again); **WHEN A GUARD
LIST STOPS YOUR OWN NEW FILE, ADD THE NAME IN THE OPEN AND WRITE THE MIRROR GUARD, never loosen the test's
rule**; **A NEW READ MODEL OVER A BIG TABLE IS TIMED ON A STAND-IN OF THE BOX'S SIZE BEFORE IT IS OFFERED, AND
IT IS NOT GIVEN TO THE SWEEPER DURING A FREEZE.**

**16 Dec 2026, 23:12 UTC — 5.286 BUILT on his word: the AI analysis layer says what is solid.** Arithmetic
beside every AI plan (`math`, no model writes it), a NEW prompt version (`chartchat-v2`) with the report parts
and the rules his review asked for, and the answer limit a thinking model fits in (1,200 to 8,000). Display
only. NOT deployed; the prompt is NOT tested against a real model. Laws of the day: **WHAT A MODEL MUST NOT GET
WRONG IS COMPUTED BESIDE IT, NOT ASKED OF IT** (a prompt lowers an error, arithmetic ends it); **A REVIEW OF AN
ANSWER I DID NOT SEE IS READ AS A LIST OF CLAIMS, AND SAID SO**; **WHEN ONE ORDERED PART CANNOT SHIP WITHOUT AN
UNORDERED ONE, BUILD BOTH AND NAME IT IN THE FIRST LINE HE READS** (the report parts did not fit the old limit).

## 15ba. THE RADAR WINDOW, HANDOFF — 23 Dec 2026 01:05 UTC: **BOX AT 5.293 (WITNESSED 22 DEC 23:14 UTC); REPO AT 5.294 (RED ALERTS ON TELEGRAM; THE THREE DOCUMENTS RE-CHECKED WHOLE); TERMINAL 2.42.0 ON ITS BOX**

(Sections 15az and before are older. This is the newest paragraph of this file; `docs/START_HERE.md` is newer
than this file whenever they disagree.)

- **What this window did, 17 to 23 Dec:** the Asset Radar (5.289 to 5.292), Server status from the real services
  (5.291), the version-split guard and the sweeper-warmed source cards (5.293), the acceptance report of 5.293
  (`docs/ACCEPTANCE_5293.md`, READY WITH KNOWN LIMITATIONS), and 5.294: a Telegram message when a watcher turns
  RED, followed on `/admin/engineering` until it recovers, with its own watcher `alert_delivery`
  (`docs/ACCEPTANCE_5294_ALERTS.md`). On the Terminal's side: 2.40 to 2.42.0 (its own handoff is in its repo).
- **What the next window does first:** `docs/START_HERE.md`, section 1. Nothing else. Then "OPEN TODAY", the
  first section of `docs/OPEN_ITEMS.md`: it is the whole list, checked on 23 Dec against all 10,397 lines.
- **This window's own faults, so that they are not repeated:** block U3 (19 Dec) restarted `app` without
  `sweeper`: three days on two versions (now refused by `tests/test_update_blocks_5293.py`) · block U4's wording
  called on-demand snapshot rows a fault · a time written from memory in a document on 23 Dec (corrected from the
  clock before the commit) · `rm -f test_brotherbot.db` run while an agent's tests were running.
- **His words of 22 and 23 Dec that are rules now:** "please do not delete anything" · "Do not modify code
  simply to make the tests pass. Do not delete or weaken existing tests. Do not hide pre-existing failures." ·
  "Do not claim a real-model test passed unless an actual request was executed and recorded." · "Do not
  automatically restart services, modify trading signals or execute trades." · "i do not want outdated anything".
- **NOT SEEN at this handoff:** 5.294 on the box (block U6 is filed in
  `docs/BLOCKS_2026-12-17_RADAR_WINDOW.md`; its paste-back is owed) · a real Telegram alert on his phone · the
  radar on a weekend (26 and 27 Dec) · everything in "OPEN TODAY" section 3.
- **His decision that outranks the rest:** `C:\MT5_real` trades real money while every acceptance text says
  "DEMO ONLY". Nothing was touched. It is line 1.1 of "OPEN TODAY".

## 16. THE OLD FIRST MESSAGE (v5.200, 2026-11-10) — SUPERSEDED 2026-12-16 by `docs/START_HERE.md` section 7; kept as history, DO NOT PASTE IT, DO NOT FOLLOW IT

> You are continuing the PLATFORM session for the Brother Bot / Sniper System (SignalMesh) — the UI side, plus
> its read-only TERMINAL. Two repositories: `sabuj14eu/Sniper-System` (the platform; develop on a new
> `claude/<name>` branch cut from `claude/quirky-davinci-8wvfxd`, open draft PRs against
> `claude/quirky-davinci-8wvfxd`, which is the box's checkout at `/srv/brotherbot` — NOT the default branch) and
> `sabuj14eu/DESKTOPINTERFACE` (the terminal; branch `claude/vibrant-albattani-kxhfwv`, draft PR #1, on the box at
> `/srv/signalmesh-terminal`, served at https://app.signalmesh.dev/terminal/). The box prints platform 5.200. Before
> anything else read, in this order: `CLAUDE.md` (the laws), `docs/HANDOFF_PLATFORM_SESSION.md` §1–§3 then §15
> (newest, trust it over older sections), `docs/OPEN_ITEMS.md` (the 2026-11-10 entry first), CHANGELOG 5.199–5.200,
> and in the terminal repository `docs/HANDOFF.md`, `README.md`, `docs/DATA_CONTRACT.md`. Three sides: the platform
> (you), the bot side (v7 + the MT5 reporter on two Windows services, IC Markets 52834417; Shyam relays its messages
> and you answer with a paste-ready note; never touch its repos or `git checkout` another branch on any box), and
> Shyam, who pastes one command block per step. Standing workflow: run `pytest -q` (full suite, 1744 tests; `rm -f
> .env` and the shared SQLite first; never two pytests at once), commit, push, open the PR as a DRAFT, subscribe to
> it and END YOUR TURN — the CI event wakes you, no sleeping, no polling; then mark it ready, merge with method
> "merge", and give ONE deploy line preceded by a read-only WITNESS block (branch, head, version) in exactly this
> shape: `cd /srv/brotherbot && git pull --ff-only && docker compose build --no-cache app && docker compose up -d app
> && sleep 60 && docker compose exec -T app python -c "import app; print(app.__version__)"` and say what it must
> print. The terminal's update line is `cd /srv/signalmesh-terminal && git pull && scripts/setup.sh &&
> scripts/acceptance.sh` and must end with 0 FAIL. Every release moves `app/version.py`, the CHANGELOG heading and
> the version-marker test together. Laws that were tested this week: a push is not delivered until the receiver
> says what it stored; order two boxes' actions by the receiver's stamps, not pasted log times; a fixed date in a
> test is a clock with no witness; a name is not an instrument; USTEC stays on US100; VIX is a stitched front-month
> series; the terminal recalculates nothing and adds no instrument of its own; nothing on the platform dispatches.
> Confirm you have read the files by telling me, in eight lines: the production branch and the version on the box,
> the test count, where the terminal runs and how it signs in, the three aliases 5.199 added and the one it refused,
> the two counts that proved the backfill re-run, the one orphan item still open, which VIX contract is live, and
> the first thing you would witness on the box. Then wait for my first task.
