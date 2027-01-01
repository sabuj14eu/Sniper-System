# CLAUDE.md — Brother Bot Platform Constitution

Read this before touching anything. This repository is the multi-tenant SaaS
platform (public site, user dashboard, admin) for the Brother Sniper trading
system. The trading brain (v18 council) and the v7 bot live elsewhere; this
platform observes and manages — it never trades (ONE named exception since
5.306: the Trading Terminal, DEMO only, under the Iron Rules below).

**Two kinds of sentence live in this file.** LAWS (the locked sections) change only on
Shyam's decision. STATE sentences (versions, what is open, what runs where) go stale; they
were last checked against the record on **2026-12-23, repo 5.294**, and
`tests/test_docs_current_5294.py` fails when a sentence already proven stale comes back.
The state itself is kept in two places only: `docs/START_HERE.md` (one page) and the FIRST
section of `docs/OPEN_ITEMS.md` ("OPEN TODAY"). Where this file and they disagree, they win;
where they and the box disagree, the box wins.

## IRON RULES — NEVER VIOLATE
1. NOTHING here dispatches signals. The platform receives a **read-only
   mirror** of signals/decisions from the v18 brain for display, journaling
   and analytics. No code path in this repo may send an order, a dispatch, or
   any instruction to an executor. The CMS manages accounts/routing metadata,
   NEVER signals.
2. Payload contract is APPEND-ONLY. The signal mirror stores the raw payload
   verbatim (`Signal.raw_payload`) and never renames/removes fields the brain
   sends (system, signal, direction, signal_id, symbol, tf, entry, sl, tp,
   tp1, tp2, rr, grade). Unknown keys pass through.
3. Never widen risk silently. Risk limits, lot sizes and emergency-stop state
   are explicit user/admin decisions, and every change is written to the
   audit log with its actor.
4. Secrets (.env, tokens, MT5 passwords, API keys) are never committed and
   never printed in logs, templates, or chat. Stored credentials are
   encrypted at rest; API keys and OTPs are stored hashed.
5. Health endpoints lie; only tickets/journal tell the truth. Status displays
   must be driven by reported heartbeats with staleness windows, never by
   "the endpoint returned 200".
6. Every schema change ships with a migration note in docs/CHANGELOG.md.
   Deploys follow: backup -> migrate -> restart -> verify logs.

### THE ONE EXCEPTION TO RULE 1 — THE TRADING TERMINAL (Shyam, 28 Dec 2026, 5.306)
He sent the specification of a trading workspace and wrote "do not worry about old rules sir". The window read that as
his decision that Rule 1 does not stop THIS module, and built it; the reading is his to confirm or take back at the
merge. Rule 1 stands for everything else in this repository, word for word.
- **Where order code may live, and nowhere else:** `app/services/tt/`, `app/routers/trade_terminal.py`,
  `app/models/tt.py`, `agents/terminal_bridge/` (a Windows service of its own; the reporter stays read-only).
- **DEMO only.** The account's mode is what the BROKER reports. Anything but demo is refused on the platform and again
  in the service. Live trading is NOT BUILT and no setting enables it.
- **Two switches, both OFF in a new database:** `trading_terminal` (the pages) and `trading_terminal_execution` (order
  sending). They are rows of the database: an update does not change them. Each change is in the audit log with its actor.
- **The platform never connects to a broker.** It writes an intent; the service fetches it, sends it and reports the
  broker's answer. A page says "confirmed" only from that answer. UNKNOWN is never sent a second time.
- **Nothing blocks a way out** (close, cancel, modify). **Volume is never raised.** NOT KNOWN refuses.
- **Algo OFF stops new strategy orders and nothing else.** No strategy is connected to the gate in 5.306
  (`tests/test_tt_terminal_5306.py` fails when something calls it), and no LLM ever may be.
- The service never touches an MT5 it did not start: `C:\MT5_real`, v7 and v18 are out of its reach by construction.
Read `docs/TRADING_TERMINAL_FEASIBILITY.md` and `docs/TRADING_TERMINAL_CONTRACT.md` before changing any of it.
`docs/TRADING_TERMINAL_ACCEPTANCE.md` keeps SIMULATED-broker proof and REAL-MetaTrader proof apart: nothing is
"verified with the broker" until its section 3 is filled from a report of `agents/terminal_bridge/tt_accept.py`.
**`docs/TRADING_TERMINAL_GUARD.md` is read FIRST by any window that touches this module** (his word, 29 Dec 2026: "make
guard that another window not make mistake"): where it stands, the next step, the NEVER list.
**The switch rule, changed on his word of 29 Dec 2026 ("change rule"; it read "neither switch goes on while a row of
section 3 reads NOT RUN"):** the PAGE switch `trading_terminal` may be ON for WATCHING an account (balance, positions,
quotes), since R1 to R5 and R8 passed on a real MetaTrader that day. ORDER SENDING (`trading_terminal_execution`)
stays OFF until R6 has passed on a demo account of its own, and goes ON only on his word. Nothing is called tested on
MetaTrader while its row reads NOT RUN. His direction in the same message, NOT built and not allowed by this file
yet: to trade from SignalMesh on his REAL account too, and a menu of strategies each with its own Algo ON/OFF.

## LAYOUT
- `app/main.py` — FastAPI app factory; all routers mounted here.
- `app/models/` — SQLAlchemy models (user, trading, billing, platform).
- `app/services/` — business logic (about 165 modules: desk, lanes, lab, radar,
  engineering watchers, watcher alerts, notify, audit, billing ...).
- `app/routers/` — public site, auth, user dashboard modules, admin, API v1,
  and the brain mirror ingest (`webhooks.py`).
- `app/templates/` — Jinja2: `public/`, `dash/`, `admin/` on shared bases.
- `agents/mt5_reporter/` — the files the Windows box runs (reporter, compare,
  fill, repair). Served by sha256; never edited on the box.
- `agents/terminal_bridge/` — the Trading Terminal's execution service for the
  Windows box (5.306; the one exception to Rule 1, see above). Not installed
  anywhere until Shyam says so.
- `investplan/` — the Investment Plan page `/investment` (5.321): research support over stored daily bars. It sends no
  order; since 5.322 the card of a user's OWN saved plan goes to that user's own Telegram, from one file
  (`app/services/investplan_message.py`); since 5.323 a job of the sweeper
  (`app/services/investplan_watch.py`) tells that user once when his plan turns DUE, TARGET REACHED or PROVEN WRONG, and since 5.324 when the price comes near a
  buying step while the plan still stands. Read `docs/INVESTMENT_PLAN.md` first.
- `cryptohunter/`, `stockhunter/`, `turning_point/` — separate containers /
  studies with their own images. `pine/` — the TradingView sensor (see below).
- `scripts/seed.py` — seed plans, symbols, demo admin + demo data. It REFUSES
  a production database since 5.239 (audit DB-17).
- `tests/` — the full suite (3,200+ tests, about 19 minutes; `rm -f .env
  test_brotherbot.db`, then ONE `pytest -q` process). A subset is not a run.
- Schema: there is no migration tool. New TABLES are made by `create_all` at
  start; a new COLUMN needs a hand `ALTER` in the update block, and
  `schema_guard` reports the app DOWN when a column is missing.

## QUANT LAB LAW (locked 2026-08-08, explicit user decision)
The Strategy Factory / Model Lab objective is: **find statistically robust,
reproducible, out-of-sample edges, with the ability to conclude that no
robust edge exists.** "NO ROBUST STRATEGY" is a first-class, successful
outcome. Never build or accept "find the most profitable strategy".
Corollaries, enforced in code — keep them enforced:
- Variant families are predefined and hard-capped; no free-form dredging.
- Search touches only the first 80% of a dataset; the newest 20% is the
  FINAL HOLDOUT, spent exactly once per experiment and never re-armed.
- Verdicts come from OUT-OF-SAMPLE segments; raw return never ranks.
- Selection bias ("best of N") is disclosed on every report.
- Research uses CLOSED candles only; the 200-candle floor never lowers.
- Evidence Law: n<20 is luck, ~100 to judge — labels say so.
- Model Lab artifacts can never emit a signal or reach an executor.
- KNOWN GAPS against this law, open and NOT fixed (each needs Shyam's word):
  `factory.confirm_holdout` re-cuts the holdout by COUNT from the live table
  (found 22 Nov), and audit items PF-03 / PF-04 / PF-05. Until they are
  closed, "enforced in code" is true of the rest, not of these.

## FRESHNESS LAW (locked 2026-08-11, explicit user decision)
STALE DATA MUST NEVER BECOME A VALID POSITIVE SIGNAL.
- STALE BIAS  ≠ neutral — it is INVALID and unused (gate: BIAS_MAX_AGE_H,
  market clock, enforced in build_snapshot so every consumer inherits it).
- MISSING NEWS ≠ low risk — it is UNKNOWN (news_risk returns UNKNOWN on an
  empty calendar; UNKNOWN fails "news ≤ X" conditions by default).
- STALE PLAN ≠ ready (12h signal expiry) · STALE SERVER ≠ healthy
  (heartbeats only) · STALE SIGNAL ≠ current opportunity · UNKNOWN ≠ any
  direction. Every displayed number needs: source → timestamp → freshness
  → authority → meaning → expiry.
- KNOWN BREACH, open and NOT fixed (a gate, his decision): the Trade
  Planner lets news UNKNOWN reach READY with the words "feed missing,
  verify manually" (`app/routers/planner.py`, `ok = news != "HIGH"`).

## A CLOCK NEEDS TWO WITNESSES (locked 2026-08-21, after the incident)
Corollary of the Freshness Law, aimed at INGESTED time rather than
displayed time. On 2026-08-20 the reporter read ONE tick — gold's,
during the metals rollover break — and inferred the broker offset from
it. **A single tick cannot separate "the clock is +3h" from "this
quote is an hour old": both look identical.** It concluded +2h, and
every bar pushed for 25 minutes was stamped an hour late.
- **Timestamps are inferred from ≥2 fresh, independent witnesses, at
  least one of which trades 24/7**, or not inferred at all. Staleness
  is measured by comparing witnesses to each other, never assumed.
- **A wrong clock is not degraded data, it is corrupted data.** Because
  the candle key is (symbol, tf, ts), a shifted bar does NOT overwrite
  the correct one — it creates a second parallel series, and on fine
  timeframes it silently overwrites a different bar's prices instead.
  So the agent REFUSES to run rather than guess (never "assuming 0").
- **A push is not "delivered" until the receiver says what it stored.**
  The reporter logged "5000 candles pushed" while the platform silently
  dropped rows; both ends now report and compare counts.
- **A SCALAR OFFSET CANNOT CONVERT A MULTI-YEAR SERIES.** The broker's
  clock is NEW YORK + 7 HOURS (measured 21 Nov 2026 by two witnesses:
  13 of 13 GOLD weeks and 35 of 35 SILVER weeks in which the US and
  Europe were on different seasons; this sentence said "EET/EEST" until
  23 Dec 2026, which is the same clock EXCEPT in exactly those weeks).
  MT5 returns history in server wall-clock, so the seasonal hour is
  inside the data. Subtracting one number from a deep
  backfill is wrong by an hour for every bar of the opposite season
  even when detection succeeds. Convert PER BAR through the broker's
  (New York) DST calendar, or store the raw server stamp plus its timezone and
  convert at read time.
- **INTERNAL CONSISTENCY IS NOT CORRECTNESS**, and this is the trap
  that outranks the rest: a uniformly-wrong series passes every
  self-consistency test, because the error is uniform. Checking the
  MODE of a distribution is not checking the distribution. Before
  deleting anything on grid evidence, ask what a CORRECT series would
  look like — here it has TWO grids, so the tidy one is the suspect.
See `agents/mt5_reporter.detect_broker_offset`,
`webhooks.upsert_candles_report`, `services/candle_audit.season_check`.

## EVIDENCE AUTHORITY (locked 2026-08-20, both sides agreed)
A number is not a conclusion. Two rules, earned the day the first real
finding appeared:
- **PAPER LANES ARE A HYPOTHESIS GENERATOR, NEVER A GATE AUTHORITY.** The
  platform's own lanes place limits and record what happened to them.
  That population is not v7's: different generator, different capital,
  different cancellation behaviour. A lane statistic may PROPOSE a rule
  change; only v7's own filled trades may justify one. **Two independent
  populations agreeing is the standard.** One of them alone is a note.
- **A SPLIT SAMPLE IS A SMALLER SAMPLE.** Before a bucketed result is
  read as a finding, cut it by the obvious confounders (side, and
  with-trend vs against-bias) and check n IN EACH CELL. 620 pooled can be
  12 in the cell that answers the question. When the deciding cell is
  under the Evidence Law floor the honest verdict is **CANNOT SEPARATE**,
  and refusing to conclude is a first-class outcome exactly as "NO ROBUST
  STRATEGY" is. See `desk.distance_confounders`.

## PINE IS THE SENSOR AND IT STAYS FROZEN (locked 2026-08-20, bot box)
Do NOT propose moving intelligence into Pine. Every Pine save requires
deleting and recreating every alert, so the script that fires is frozen
at alert-creation time — a Pine that changes weekly means a ceremony
every week AND, worse, history that is no longer comparable: you could
never tell whether last month's results came from last month's logic.
**A sensor that keeps changing measures nothing.** Pine emits; the layer
that WATCHES it gets smarter. New intelligence belongs in the evidence
tables and their read models, never in the instrument.
Newer facts (record of 9-15 Dec 2026): his direction is "in future we should
not depend on pine" (the MT5 EA on the broker's own prices), and TradingView
runs to 10 January 2027 by his word. Until he switches it off, Pine stays the
sensor and this law stands.

## V7 SELF-DEPENDENCE MASTER PLAN (locked 2026-08-14)
The long-term destination is documented in **docs/V7_SELF_DEPENDENCE_PLAN.md**
and is binding: the deterministic Trade Desk is the SENSOR, the evidence
tables are the MEMORY, a statistics/ML layer (Phases 2-3, Model Lab laws)
is the PATTERN RECOGNITION, the risk engine stays the GUARDIAN, and v7 on
the bot box remains the DECISION MAKER — self-dependent within hard rules.
Five phases (Collect → Analyze → Train → Shadow → Controlled deployment),
each with exit gates; no phase may be skipped. (ONE recorded exception, his
decision of 21 Nov 2026, not argued again: v7 trades the lane plan directly
on the DEMO account 52834417 with no shadow phase — "no need paper or shadow
sir need to direct trade this all account demo". Its card starts at n = 0
and reads UNPROVEN until 20.) Frozen engines (auto-v1,
scalp/session/swing-v1, _resolve) never change in place — new behavior is
a NEW versioned engine. No LLM in the decision path, ever. Read the plan
before modifying the desk, lanes, lab, or any outcome recorder.

## NEW WINDOW: START HERE (added 2026-12-16 at Shyam's request: "make something that new window can not make mistake")
**docs/START_HERE.md** is ONE page and is read FIRST, before the handoff
below: Shyam's rules in his own words, the mistakes already made here,
the state with who witnessed it, what is open, and the tested read-only
block S0 that a new window gives before anything else. A test
(`tests/test_start_here.py`) fails when a release does not move it, when
it grows past one page, or when its block could write. Four of his rules
are repeated here because this file is always in context: **one block
per step and a short answer · merge only when he writes "merge" · never
subscribe to a pull request and never schedule a check-in (the harness
subscribes by itself: unsubscribe) · NOT SEEN and NOT KNOWN are answers.**

## SESSION HANDOFF (history; read section 2 of it, third)
Reading order for a new window: `docs/START_HERE.md`, then the FIRST section
of `docs/OPEN_ITEMS.md` ("OPEN TODAY"), then section 2 of
**docs/HANDOFF_PLATFORM_SESSION.md** (how Shyam works, and therefore how
commands are written). The rest of that file (about 195 KB) is HISTORY in
the order it happened: its opening lines describe September, and its last
section (16) is marked SUPERSEDED — DO NOT PASTE. It still carries the
working laws learned between v5.00 and v5.17 that this file does not
(never infer from silence; one word carrying two facts is the fault to
hunt; a threshold is never moved as a side effect; render the branch, do
not grep for the words). The paste-ready opening prompt is section 7 of
`docs/START_HERE.md`, nowhere else.

## OPEN ITEMS (read before declaring anything finished)
**docs/OPEN_ITEMS.md** — its FIRST section, "OPEN TODAY", is the only list
that counts: what waits for Shyam's decision, what this window owes, what
is NOT SEEN, what belongs to another window, and what was closed with its
proof. It is rewritten in place at every release (a test fails when a
release does not re-check it). Everything below that section is history,
newest entry first, and says what was true on its own date.
Three facts a window must not get wrong (each in that section):
- **Not everything is DEMO.** v18 (52901228) and v7 (52834417) are DEMO.
  `C:\MT5_real` on the Windows box trades REAL money by its own EAs (his
  word of 8 Dec 2026). Nothing in this repo sends an order to any of them.
- **The v7 webhook secret: CANNOT TELL from documents.** The record says
  "rotated and witnessed" (24 Sep, 10 Oct) AND "un-rotated, deferred while
  all is DEMO" (22 Nov, 22 Dec). Only the fingerprint block run on both
  boxes decides it. The bridge key and the reporter keys are still owed.
- The bot box's two P0s are CLOSED: BOT-P0-1 on 2026-08-19
  (`tests/test_signal_status_vocabulary.py`), BOT-P0-2 on 2026-11-19
  (`engineering.check_fallback_id`, GREEN at 0 of 33). If that share ever
  rises again it is a finding, not history.
An item deferred in conversation is an item forgotten — if it is not in
that file, it does not exist. Delete an entry only when it is done and
verified, and say where the proof is.

## HOW TO WORK HERE
Findings first, then code. Small verified diffs over rewrites. Run
`pytest -q` before every commit. All user-visible money/risk numbers come
from the database, never hardcoded in templates.

## LIVE BEFORE COMMAND (locked 2026-11-05, Shyam's decision)
No deploy, update, restart or "run this" command is handed over on the
strength of a document, a handoff, a chat memory or a previous paste.
Before writing such a command, witness the LIVE state it depends on with a
read-only block and read the paste back: which branch the checkout tracks
and its head, the version the service reports, the route or file the change
touches, the service's own log. On 2026-10-24 the Signal Feed was merged into
the branch the handoff named while the box had moved to another branch; the
deploy printed a version that matched by coincidence and the page stayed 404
for twelve days. A document says what was true when it was written; only the
box says what is true now. Applies to every window and every repo.

## PINE WORKSPACE (memory pointer — read before touching anything in pine/)
`pine/` holds the TradingView side of the system, versioned here so every
session (and every new window) sees the same state:
- `BrotherSniperULTIMATE_v18_FINAL_v6.pine` — the indicator. **THE COPY HERE
  IS v18.12.4 AND IT IS BEHIND:** the record says the sensor on TradingView
  is frozen at 18.13.1, and no 18.13 file or release note was ever put in
  this folder. Do not read this copy as what fires today. (18.12: five
  releases on 2026-07-30/08-01: display truth → correctness → execution
  integrity → full backlog → panel truth.)
- `BrotherSniper_AssetPulse_v1.pine` — separate session best-asset panel
  (own token budget, no alerts, by the D12 separate-script rule).
- `V18.9…V18.12_RELEASE_NOTES.md` — the history up to 18.12: triage verdicts on two
  external reviews, refusals **with arithmetic** (pullback RR gate would delete
  a PF-1.30-1.44-validated engine; payload renames violate append-only),
  token ledger, deploy ceremony.
Pine iron rules mirror this file: alert-payload contract is APPEND-only;
compiled-token ceiling ~80K (comments free, operations cost); evidence before
Pine — new strategy organs ship DARK (`FEATURE_*` flags, default-off inputs)
until the journal validates them; the council/bot is the single risk
authority — Pine never blocks signals on quota/PnL (explicit user decision,
2026-07-30).

## SYSTEM AUDIT 2026-11 (read before changing code — added 2026-11-28 at Shyam's request; state corrected 2026-12-23)
A full read-only audit of the SignalMesh platform, terminal, Pine sensor, v18 and v7 executors exists:
**sabuj14eu/brother-developer · docs/audit_2026-11/ (PR #40) — start with README.md, then 06_MASTER_REPORT.md**. It holds a prioritised defect register (1 CRITICAL, ~30 HIGH, all re-checked by a second model),
the live evidence, the auditor's own errors and the severity disputes. Before changing anything it names, read the entry.
**Approval, as it stands:** on 1 Dec 2026 Shyam approved the PLATFORM's audit items and performance work without an
item-by-item ask ("you have master audit report so solve that … think and do"). Kept all the same: **anything that
deletes or moves real rows, and anything of the bot side, comes to him first**; nothing reaches the box without his command.
**Fixed since** (each with a test): 5.239 — TG-02, DB-02, MD-01, UI-01, RM-01, API-02, RC-10, DB-17 (code);
5.240 — SE-01, TG-01, UI-02, UI-03, RM-05, DB-06; later — DB-17 (the rows), DB-07, REC-01, DB-12 (first half).
**Still open on this repo:** MD-03 / RM-02, PF-03, PF-04, PF-05, PINE-01 (part), DB-12 (off-site copy); never
mentioned again since 1 Dec: DB-18, DB-19, RC-01, RC-03, SE-03 / 04 / 05. The list is kept in "OPEN TODAY".
