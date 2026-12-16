# Opening prompts for the next windows (written 2026-11-11, platform 5.201, terminal 2.4.0; §C added 2026-11-19, platform 5.203, terminal 2.7.3; §D added 2026-11-20, platform 5.207, last revised for 5.210; §E added 2026-11-20, platform 5.210; §G added 2026-11-21, platform 5.212; §H added 2026-11-21 evening, platform 5.216)

Two separate jobs, two separate windows. Do not give both to one window: the first is a read-only
investigation, the second changes templates, and mixing them makes "what changed?" hard to answer.

State when this was written (witnessed on the box by Shyam's pastes, 2026-11-11):
- Platform: branch `claude/quirky-davinci-8wvfxd` at `/srv/brotherbot`, printing **5.201**
  (`GET /api/v1/accounts`; `/api/v1/trades` rows carry `ticket`, `account_login`, `signal_id`, `comment`).
- Terminal: `sabuj14eu/DESKTOPINTERFACE` branch `claude/vibrant-albattani-kxhfwv`, **2.4.0**, build 42,
  acceptance 29 instruments, 2022 checks, 0 FAIL. Its own handoff is `docs/HANDOFF.md` there.

A document says what was true when it was written; only the box says what is true now (CLAUDE.md,
LIVE BEFORE COMMAND). Each prompt makes the new window witness the state before acting.

---

## A. PERFORMANCE AND SOURCE AUDIT — paste this as the first message of a new window

Shyam's report is "performance is very low win". No figure was measured when this was written; the
window measures first. The objective is deliberately NOT "raise the win rate": the Quant Lab Law forbids
optimising for the most profitable result, and win rate alone can rise while the account loses.

```text
You are starting a SIGNALMESH PERFORMANCE AND SOURCE AUDIT for Shyam.

REPOSITORY AND STATE
- Platform: sabuj14eu/Sniper-System. Production branch on the box is
  claude/quirky-davinci-8wvfxd at /srv/brotherbot (NOT the default branch).
  The box printed 5.201 on 2026-11-11. Cut a new claude/<name> branch from it;
  open draft PRs against it.
- Read first, in this order: CLAUDE.md (the laws), docs/HANDOFF_PLATFORM_SESSION.md
  §1-§3 then the newest sections, docs/OPEN_ITEMS.md, docs/CHANGELOG.md from 5.199 up,
  docs/V7_SELF_DEPENDENCE_PLAN.md, docs/NEXT_WINDOW_PROMPTS.md.
- A read-only terminal exists (sabuj14eu/DESKTOPINTERFACE, 2.4.0, at
  https://app.signalmesh.dev/terminal/). Do not change it in this task.
- New in 5.201 and useful to you: GET /api/v1/accounts returns one row per MT5
  account, and GET /api/v1/trades now returns ticket, account_login and signal_id,
  so a broker trade can be joined to the signal that caused it.

THE PROBLEM, IN SHYAM'S WORDS
"Performance is very low win." That is a report, not yet a measurement.
Your first job is to measure it. Do not assume the cause.

OBJECTIVE
Find out, with evidence, WHY results are poor and WHERE the loss comes from,
then propose changes ranked by evidence. Per the Quant Lab Law the goal is
robust, reproducible, out-of-sample edge. "No robust edge exists in X" is a valid
and useful finding. Never optimise for win rate alone: report win rate together
with expectancy, profit factor, average R, and sample size, because a higher win
rate with smaller winners can lose more.

PHASE 1 - MEASURE (read-only; no code change)
1. Baseline from the database, per account (never mix DEMO and LIVE, never sum
   accounts): closed trades, win rate with confidence interval, profit factor,
   expectancy in R, average win, average loss, max drawdown, by month.
2. The same, split by: system (v18, v7, NQ-EA), strategy/grade (PULLBACK, QML,
   SCALP ...), symbol, timeframe, session, direction, with-bias vs against-bias.
   Check n in EVERY cell. Under 20 is luck; about 100 to judge. A cell too small
   to judge is reported as CANNOT SEPARATE, not as a finding.
3. The funnel: signals generated -> approved -> executed -> filled -> closed.
   How many approved signals never became a trade? How many trades have no
   signal? (trades.signal_id, attribution-v1.) Compare rejected-vs-traded outcomes.
4. Execution quality: intended entry vs actual fill, slippage, spread at entry,
   how often SL is hit before TP1, how often price reached TP1 after stopping out,
   time in trade, break-even and partial-close behaviour.
5. Known open items that corrupt measurement - verify their current state before
   trusting any statistic: journal outcomes never filled; the brain minting its own
   signal_id instead of adopting Pine's (FALLBACK_ID on /funnel).

PHASE 2 - AUDIT EVERY SOURCE (read-only)
For each input, state: source -> timestamp -> freshness -> authority -> is it
actually used in a decision -> what happens when it is stale or missing.
- Candles: MT5 reporter (IC Markets), per symbol and timeframe: gaps, duplicates,
  wrong-clock bars (candle_audit, season_check), stale feeds (DXY and US10Y were
  STALE on 2026-11-11), orphan raw-name series (DE40, BNBUSD, DOTUSD), VIX/DXY
  roll gaps.
- Signals: Pine alerts (frozen sensor - do NOT propose changing Pine), the v18
  brain mirror, v7, NQ-EA. Are payload fields arriving complete? Are any fields the
  gates need missing or defaulted?
- Bias, structure, regime: how old is each when a signal is approved?
- News and macro: calendar freshness, UNKNOWN vs LOW handling, macro scorecard
  coverage, geopolitical facts feed.
- The live bridge, account heartbeats, executor health.
- /sources/evidence and /sources/parity: what do they already say?
Report any place where stale or missing data could have been treated as valid
(Freshness Law), and any number shown without source and timestamp.

PHASE 3 - DIAGNOSE
Rank the causes of loss by measured size, with the evidence for each and the
sample behind it. Separate three kinds of cause:
 (a) data faults (wrong or stale input),
 (b) execution faults (good signal, bad fill or management),
 (c) strategy faults (the signal itself has no edge in that condition).
Say plainly which conclusions are solid, which are suggestive, and which cannot
be decided yet.

PHASE 4 - PROPOSE (do not implement)
For each proposal: what changes, the evidence, expected effect, risk, how it will
be tested out-of-sample, and how it is rolled back. Binding rules:
- Paper lanes may PROPOSE a rule change; only v7's own filled trades may justify
  one. Two independent populations agreeing is the standard.
- Frozen engines never change in place: new behaviour is a NEW versioned engine,
  shipped dark and run in shadow first.
- No threshold is moved as a side effect. No LLM in the decision path.
- Never widen risk silently; risk limits are Shyam's explicit decision.
- Search uses the first 80% of data; the newest 20% is the final holdout, spent once.

HARD LIMITS FOR THIS TASK
- Read-only until Shyam approves a specific proposal. No change to the prediction
  engine, strategies, gates, risk limits, Telegram, the MT5 reporter, the database
  schema or any production behaviour without his explicit yes.
- LIVE BEFORE COMMAND: before handing over any command, have Shyam paste a
  read-only witness block (branch, head, version) and read it back.
- Shyam pastes one command block per step. Keep commands simple; no pasted keys.
- Never print secrets. Never touch the bot side's repositories.

FIRST REPLY
Confirm in eight lines: the production branch and version; the laws that
constrain this task; what you will measure first; which open items could distort
the numbers; what you will NOT change; how you will tell luck from edge; what a
"cannot conclude" result looks like; and the first read-only command block you
need Shyam to run. Then wait.
```

---

## B. MOBILE-FRIENDLY DASHBOARD (app.signalmesh.dev) — paste this as the first message of ANOTHER new window

Found by reading the code on 2026-11-11, not by testing on a phone: `app/templates/dash/_base.html` already
has a viewport meta tag and Tailwind's responsive classes (`md:flex`, the sidebar is `md:w-60`), so below
768 px the whole navigation stacks ABOVE the page content and every wide table overflows. About 108
dashboard templates share that base. The terminal at `/terminal/` already has its own phone layout and is
not part of this job.

```text
You are making the SIGNALMESH DASHBOARD (https://app.signalmesh.dev, repository
sabuj14eu/Sniper-System) usable on a phone, for Shyam.

STATE
- Production branch on the box: claude/quirky-davinci-8wvfxd at /srv/brotherbot
  (NOT the default branch); it printed 5.201 on 2026-11-11. Cut a new claude/<name>
  branch from it; draft PRs against it.
- Read first: CLAUDE.md, docs/HANDOFF_PLATFORM_SESSION.md §1-§3 and the newest
  sections, docs/OPEN_ITEMS.md, docs/NEXT_WINDOW_PROMPTS.md.
- The terminal at /terminal/ (repository sabuj14eu/DESKTOPINTERFACE) already has a
  phone layout. Do not touch it.

SCOPE - PRESENTATION ONLY
Templates and CSS. No route, model, service, query, calculation, gate, threshold,
strategy, Telegram message, reporter or schema change. Every number on every page
must be the same number, from the same source, after your change. If a page needs
a data change to work on a phone, stop and ask.

WHAT IS KNOWN (from reading app/templates/dash/_base.html; verify it)
- viewport meta and Tailwind responsive classes are already there (body md:flex,
  aside md:w-60), so on a phone the full navigation stacks above the content.
- ~108 dashboard templates extend that base; many contain wide tables.

WORK ORDER
1. MEASURE FIRST. Run the app locally with the seed data, open every dashboard
   page at 390 px width in a headless browser, and list per page: horizontal
   overflow, unreadable text, tap targets under 40 px, content hidden behind the
   navigation. Screenshots before any change.
2. The base template: a collapsible navigation (menu button, closed by default on
   a phone, unchanged on desktop), and a safe default so wide tables scroll inside
   their own box instead of widening the page.
3. Then the pages Shyam uses most, in his order - ask him for the list (likely
   desk, brain-view, trading live, funnel, chart, accounts).
4. Desktop must look exactly as before: compare screenshots at 1440 px before and
   after for every page you touched.

VERIFICATION
- pytest -q, full suite, before every commit (rm -f .env and the shared SQLite
  first; never two pytests at once).
- An automated check that no dashboard page scrolls sideways at 390 px, and that
  the page text is identical before and after on a sample of pages (same numbers).
- Before/after screenshots at 390 px and 1440 px, from the running app.

RELEASE RULES
- Every release moves app/version.py, the CHANGELOG heading and the version-marker
  assertion together. No schema change, and say so.
- LIVE BEFORE COMMAND: Shyam pastes a read-only witness block (branch, head,
  version) before you hand over the deploy line; the deploy line ends by printing
  the version.
- Small PRs: the base template first, then pages in groups. One command block
  per step for Shyam.

FIRST REPLY
Confirm in six lines: the production branch and version; that this is
presentation only and what you will not touch; how you will measure the current
state; what you will change first; how desktop is proven unchanged; and the
question you need Shyam to answer (which pages matter most on his phone). Then wait.
```

---

## C. TERMINAL — show the desk's new evidence (platform 5.202 and 5.203) — paste this as the first message of a new window in the Terminal repository

Written 2026-11-19. The platform's Trade Desk gained four things the Terminal's "Desk lanes" box does not show:
each lane's own measured history, the word beside DATA_STALE, the v1 and v2 evidence verdicts, and (5.203) a
verdict board for all four lanes. All of it is already on `GET /api/v1/market/desk`, which the Terminal reads.
The Terminal recalculates nothing, so this job is reshape and display only.

State when this was written: platform 5.202 was witnessed on the box (Shyam's paste and the bot side's read,
2026-11-19 00:22 UTC). **5.203 was built but its merge and deploy were not witnessed here** — the window checks.
Terminal last witnessed at 2.7.3, head `1840995`, on 2026-11-18 (the bot side's paste, not this window's).

```text
You are continuing the SIGNALMESH TERMINAL window for Shyam.

REPOSITORY AND STATE (a document says what was true when written — witness first)
- Terminal: sabuj14eu/DESKTOPINTERFACE. Deployed branch claude/vibrant-albattani-kxhfwv, box checkout
  /srv/signalmesh-terminal, served at https://app.signalmesh.dev/terminal/. Last known version 2.7.3.
  Cut a new claude/<name> branch from the deployed branch; open a draft PR INTO the deployed branch.
- Platform: sabuj14eu/Sniper-System, branch claude/quirky-davinci-8wvfxd at /srv/brotherbot. 5.202 was
  deployed on 2026-11-19. 5.203 adds one key (verdict_board). You do not change the platform.
- Read first, in this order: README.md, docs/DATA_CONTRACT.md, docs/HANDOFF.md, docs/RELEASES.md here;
  then in Sniper-System docs/CHANGELOG.md, the entries 5.202 and 5.203.

BEFORE ANY CODE: ask Shyam to paste this read-only block, and read it back to him.
Linux box: vmi3221804
  cd /srv/signalmesh-terminal && git rev-parse --abbrev-ref HEAD && git log -1 --oneline && cat VERSION && cd /srv/brotherbot && docker compose exec -T app python -c "import app; print(app.__version__)"
Correct: claude/vibrant-albattani-kxhfwv, a head, a terminal version, then the platform version.
If the platform prints 5.202, the verdict_board key does not exist yet: build parts 1-3 below, make part 4
render "NOT AVAILABLE on this platform build", and say so. If it prints 5.203 or later, build all four.

WHAT THE PLATFORM NOW SENDS on GET /api/v1/market/desk?symbol= (all keys are append-only; nothing was removed)
1. desk.lanes[].own_history  (null when the lane holds no BUY/SELL)
   { rule: "lane-history-v1", engine, symbol, key: "LH/LL-SELL", level, backed_off, symbol_n, n,
     expectancy, expectancy_r, sd, wins, losses, verdict, population, authority }
   This is the lane's OWN engine's resolved paper fills. `level` says which cell answered; when
   `backed_off` is true the symbol's own cell was under 20 and the cell is all symbols.
2. desk.lanes[].history keeps its old value and gains `engine: "auto-v1"`, `population` and
   `applies_to_lane`. It is the comparison lab's number, NOT the lane's own, unless applies_to_lane is true.
3. desk.lanes[].validity.checks[] — the check labelled "Measured history" gains:
     verdict     { rule: "evidence-verdict-v1", verdict: POSITIVE|NEGATIVE|UNKNOWN, icon, tone, why, ok, n }
     verdict_v2  { rule: "evidence-verdict-v2", verdict: POSITIVE|NEGATIVE|CANNOT SEPARATE|UNKNOWN,
                   icon, tone, why, ok, n, expectancy_r, sd_r, lo_r, hi_r, level_pct: 90 }  (or null)
     population  (a sentence)
   The check's `ok` already follows v2 when v2 exists. `detail` is the platform's own printed sentence.
4. desk.lanes[].c.stale_context  (present only when the lane or its feed is stale)
   { rule: "stale-context-v1", word: "SCHEDULED BREAK" | "NOT A BREAK" | "BREAK UNKNOWN", of, tf,
     limit_min, open_age_min, clock: "learned"|"calendar"|"fault", in_break_now, note, gate }
   It is a word BESIDE DATA_STALE. The lane is still WAIT and its freshness word is unchanged.
5. verdict_board  (top level, beside `desk`; platform 5.203 and later)
   { rule: "verdict-board-v1", symbol, rows: [8], summary: {...}, rules: {v1, v2, cell}, not, authority }
   or { rule, symbol, rows: [], fault } when it could not be built.
   Each row: { engine, label, tf, key, structure, direction, current, n, symbol_n, backed_off, level,
               expectancy_r, sd, wins, losses, lo_r, hi_r, v1: {...}, v2: {...}, change, change_why }
   `change` is one of: SAME WORD, TICK WITHDRAWN, CROSS WITHDRAWN, DIFFERENT WORD, UNDER THE FLOOR.
   `current` is true on the row that is a lane's live setup. Ignore v1_class / v2_class / change_class:
   they are the platform page's own CSS class names, not data.
   summary: { cells, measured, under_floor, backed_off, v1_positive, v1_negative, v2_positive,
              v2_negative, v2_cannot_separate, ticks_withdrawn, crosses_withdrawn }
6. caller_scope (top level): with your API key it reads { caller: "api_key", user_scope: true }. Nothing
   to show; do not let an unknown top-level key fail a parity check.

THE JOB — four parts, in this order
1. Desk lanes box (web/src/components/TradingPanel.tsx, "Desk lanes"). When a lane carries
   stale_context, print its `word` beside the DATA_STALE reason and its `note` in the tooltip.
   The lane stays WAIT. Do not restyle a stale lane as fresh.
2. The same box: when a lane holds a setup, one line under its levels —
   "own history: n=132 · +0.047R · CANNOT SEPARATE ? · v1 POSITIVE ✓" — taken from own_history and the
   Measured history check's verdict and verdict_v2. Print `level` when backed_off is true. When
   own_history is null print nothing; when n is 0 print UNKNOWN (n=0).
3. Never print desk.lanes[].history as the lane's history unless applies_to_lane is true.
4. A new box, "Evidence verdict — V1 beside V2", rendered from verdict_board: eight rows
   (lane, setup class, n, expectancy, 90% interval, V2, V1, what V2 changes), the row with
   current=true marked, the summary line, and the platform's `not` and `authority` sentences
   printed verbatim. Label it PAPER. On `fault`, print the fault. Where it goes is yours to
   propose (beside the Desk lanes box, or a tab); show Shyam before building if unsure.

YOUR OWN LAWS APPLY, UNCHANGED
- GET-only; adapter/tests/test_read_only.py must stay green.
- Recalculate nothing. Do not compute an interval, a verdict, an expectancy or a break word. Every
  number and word above is the platform's; normalize.py reshapes and names its rule. If a key is absent,
  the display is NOT AVAILABLE, never a default and never a value from another key.
- Freshness is copied, never upgraded. SCHEDULED BREAK does not make a lane LIVE.
- This is PAPER research evidence: a hypothesis generator, never a signal, never an input to a
  decision, never an executable plan. The label travels with it on screen.
- The board compares two WORDS on the same numbers. It does not say which rule performs better. Do not
  title it, or describe it, as a performance comparison.
- Execution stays DISABLED. Nothing in this job touches brokers/ or execution.

WHAT TO TOUCH
adapter/signalmesh_terminal/contract.py (LaneCard gains optional fields; a VerdictBoard model),
normalize.py (lane_cards; a verdict_board reshaper with its RULE string), routes.py (hand it out on the
route the trading panel already reads), web/src/api/types.ts, web/src/components/TradingPanel.tsx,
styles.css, the fixture provider (so tests and the fixture build show all five shapes, including a
stale lane, a backed-off cell, a fault, and an absent verdict_board), adapter tests, docs/DATA_CONTRACT.md,
docs/RELEASES.md, docs/HANDOFF.md, VERSION (2.8.0).
scripts/verify_parity.py: add field-by-field checks that the Terminal's lane history, break word, both
verdict words and every verdict_board cell equal the platform's.

ACCEPTANCE
- Unit tests green, test_read_only green.
- On the box: cd /srv/signalmesh-terminal && git pull && scripts/setup.sh && scripts/acceptance.sh
  must end with 0 FAIL, and its parity section must name the new fields.
- By eye, for one symbol holding a setup and one that is all WAIT: the Terminal's rows match the box
  "🧪 Evidence verdict — V1 beside V2" on https://app.signalmesh.dev/desk?symbol=<that symbol>.

WORKFLOW
Run the full test suite before every commit. Commit, push, open the PR as a DRAFT into the deployed
branch, subscribe to it and end your turn; the CI event wakes you. Merge only on Shyam's word. A merged PR
is not a deployed release: say the order every time — merge, then the update line, then read the version
on screen. Give the update line only after a read-only witness of the box. One paste per step, no
placeholders, every block starts with cd /absolute/path, the box named on the line above, and what
correct output looks like after it.

FIRST REPLY
Confirm you have read the files by telling me, in seven lines: the Terminal's deployed branch and the
version the box prints, the platform version the box prints, the five new shapes on market/desk in your
own words, which of them you may compute yourself (none), what you print when verdict_board is absent,
where you propose to put the new box, and the first thing you will witness. Then wait for my go.
```

---

## D. PLATFORM — continue after the Turning Point research (written 2026-11-20, platform 5.207) — paste this as the first message of a new window

What the window before it did, in one paragraph: Shyam asked for his "forecast card" to be finished. It was the
Turning Point card, stopped on 2026-11-06 by its own skill test. The window built the record page
(`/turning-points`, 5.204), a second research model (`analog`), ran it on the box with Shyam, and closed the
question: **no robust edge on 1h or on 1d, for Kronos or for analog.** The one candidate (BTC TOP) failed its
holdout. On the way it found that US100 daily held more bars than days — since diagnosed with the bot side.
Everything is in `docs/OPEN_ITEMS.md` under 2026-11-19 (TURNING POINT) and 2026-11-20.

```text
You are continuing the PLATFORM session for SignalMesh (Brother Bot / Sniper System) for Shyam.

REPOSITORY AND STATE — WITNESS IT, DO NOT TRUST THIS PARAGRAPH
- Platform: sabuj14eu/Sniper-System. The box's checkout is /srv/brotherbot on branch
  claude/quirky-davinci-8wvfxd (NOT the default branch). On 2026-11-20 about 20:10 UTC it printed 5.207.
  5.208 and 5.209 were then merged (head ecccd3e) and deployed: his paste after the deploy line ends
  "5.209". That was true on 2026-11-20; what the box prints NOW is the first thing you witness, with one
  read-only block (branch, head, printed version, three log lines). Nobody had opened the new pages by
  eye when this was written.
- Cut a new claude/<name> branch from claude/quirky-davinci-8wvfxd; open draft PRs against it.
- ANOTHER PLATFORM WINDOW IS ACTIVE on the same branch (it shipped 5.206, lane cells). Before you bump the
  version or touch docs/CHANGELOG.md, docs/OPEN_ITEMS.md or the version pins in tests, fetch the base and
  merge it into your branch. On 2026-11-20 two windows both built "5.205"-shaped releases; the later one
  had to renumber. The number is taken at merge time, not at build time.
- Read first, in this order: CLAUDE.md (the laws), docs/HANDOFF_PLATFORM_SESSION.md sections 1-3 then 15d
  and 15e, docs/OPEN_ITEMS.md (the two 2026-11-20 / 2026-11-19 entries at the top, whole),
  docs/CHANGELOG.md from 5.204 up, docs/NEXT_WINDOW_PROMPTS.md.

WHAT IS CLOSED — DO NOT REOPEN WITHOUT SHYAM'S WRITTEN DECISION
- Turning Point (forecasting direction from price patterns). Kronos: GOLD and SILVER 1h, no edge.
  Analog (turning_point/analog.py, revision analog-v1-49c89ab3c554): nine core symbols on 1h, 15 of 16
  judged words no edge, the one candidate (BTC TOP) failed its holdout; GOLD/SILVER/BTC/ETH on 1d, no
  candidate. No shadow calls, no card, no API. /turning-points shows the rows and the verdict.
- Asked and decided: (A) splitting the analog's results by market regime — NOT done: the model's four
  inputs already are the regime, and the split leaves cells under 20. (B) other horizons (6/12/24/48
  bars) — only ever as ONE predefined family, each horizon its own question hash, the noise floor raised
  for the number of looks BEFORE any run; not started, not recommended by the evidence.
- A spent holdout never re-arms. BTC 1h analog is spent.

WHAT IS OPEN, AND WHOSE
- The OTHER platform window owns, each waiting for Shyam's go: the US100 1d/4h repair (bot side's depth
  probe first; never --purge on grid evidence), the trading performance audit (first numbers are in
  OPEN_ITEMS 2026-11-20; the cut in R is owed), the rest of the /desk seconds, the reporter last-bar fix,
  the two reaction ledgers. Do not start any of these unless Shyam hands it to you by name.
- OPEN FOR YOU, if Shyam says go — idea C, step two: ONE model-free study of his actual way of trading,
  "sell the rally in an established downtrend" and its mirror "buy the dip in an uptrend".
  SPEC FIRST, NUMBERS SECOND: write the definitions of downtrend, rally, entry bar and outcome in a spec
  file and have Shyam say yes BEFORE any count is read. One definition, no family, no tuning. Stored
  CLOSED candles only; search on the first 80%, the holdout once; scored against the base rate with the
  same noise floor the harness uses (turning_point/skill_test.lift_needed). It can reuse the frozen
  first-touch rule (turning_point/question.py). It is a HYPOTHESIS GENERATOR (Evidence Authority): only
  v7's own filled trades can justify a v7 rule. Note what the first trading baseline says — v7 BUY is
  the losing cell (n=63, PF 0.42) and v7 SELL is not — and do not bend the study's definitions toward
  it: that is a different population, and agreeing with it afterwards is the point.
- Series you may use: 1h on every core symbol (counts match their calendars); 1d on GOLD, SILVER, BTC,
  ETH (one bar per day). NOT US100 1d or 4h until repaired. 4h elsewhere is unexplained (GOLD, SILVER,
  BTC each stop near 20,000 bars) — count bars per year before using it.

HOW SHYAM WORKS
- He pastes ONE command block per step on the box and pastes the output back. Read every paste back
  before the next step. Plain, short English; say the conclusion first.
- LIVE BEFORE COMMAND: no deploy, restart or "run this" block from a document or a memory. A read-only
  witness block first, every time.
- He merges by saying "merge N". Nothing else is a merge instruction.
- He asked that you check on things only when he writes; do not leave pull-request watchers running.

LAWS THIS WINDOW MET AGAIN — carry them
- The lift is measured against what happens anyway, never against 50%. A word that fires on every
  point can never beat its base rate.
- Before a run over many cells, write down how many false candidates noise alone will produce. Sixteen
  judged words gave exactly the one that was predicted.
- A holdout command must be right the first time: all points (--max-points 0), started detached inside
  the container with its output in a file, so a dropped SSH session cannot leave it half spent.
- Count before you guess. "Daily is probably not stored" was wrong (GOLD holds 7,548 daily bars), and
  bars against distinct days is what found the US100 fault.
- One bar per day is internal consistency, not correctness.

BUILT AFTER THE PARAGRAPHS ABOVE WERE WRITTEN (2026-11-20, platform 5.208 and 5.209):
- /analyst-ledger (table analyst_calls, rule analyst-ledger-v1): outside analysts' calls, recorded before
  their outcome, resolved by closed 1h candles, judged on mean R against zero.
- /market-outlook (rule market-scenarios-v1): three questions per asset from closed daily candles — where
  price HAS been heading, the level where it gets interesting, the daily close that proves it wrong. It is
  phase S1 of docs/MARKET_SCENARIOS_SPEC_2026-11-20.md. It stores nothing.
Read that spec whole, and HANDOFF sections 15f and 15g, before proposing anything.

THE WEEK SHYAM IS WAITING FOR (he said: "wait until next week then get some result")
Since 5.210 NOBODY RECORDS ANYTHING BY HAND. He said of the ledger's form: "I do not want to enter what
other people tell … this system should do alone." So the sweeper writes the system's own call per asset
whenever its daily structure reads UP or DOWN (rule system-daily-call-v1: one daily ATR with the trend
against one daily ATR the other way; analyst name "SignalMesh daily"; one at a time; one per daily bar).
Do not ask him to type calls. Whether 5.210 is deployed is part of your witness.
When he comes back, IN THIS ORDER: (a) the witness block; (b) read /analyst-ledger ("Call Ledger") with
him — the SignalMesh daily board and its rows: PENDING, TARGET HIT, INVALIDATED, EXPIRED; whether the
sweeper stored each resolved outcome; that no asset has two pending system rows and no row exists for an
asset whose Market Outlook reads NO CLEAR TREND or UNKNOWN; (c) say what a week CAN show — that calls are
written and resolved correctly, and what happened to a handful — and what it cannot: any verdict. Both
distances are equal, so about half will continue by chance; the board reads UNPROVEN until 20 have
resolved, and it is right to. Do not turn a few results into a conclusion in either direction.
Also carry: US100, US30, EURUSD and USDJPY daily hold doubled bars (the page shows SERIES FAULT and they
get no call) until the other window's candle repair; and tonight's backup was never witnessed
(OPEN_ITEMS 2026-11-20 night).
Then, on his yes only: phase S2 of the spec (the frozen pattern family and its append-only table), which
also makes step 2 above automatic. Phase S3 is where "probably" can honestly come from.

WHAT THE LAST WINDOW BUILT, IN PLAIN WORDS (2026-11-19 and 20; versions 5.204 to 5.210)
- Turning Point (/turning-points): the score of an old exam. Two computer models were asked, on
  hundreds of past moments, "will price fall first or rise first?". Neither did better than guessing,
  on 1-hour or daily candles. So no forecast card was built. The page shows the scores in plain words.
- Market Outlook (/market-outlook): three questions per asset from daily candles — where price has
  been heading, the level where it gets interesting, and the daily close that proves it wrong.
- Call Ledger (/analyst-ledger): the system writes down its own daily-trend call per asset by itself
  and the candles score it. Nobody types anything. An optional form for outside analysts exists; Shyam
  does not want to use it — do not ask him to.
- Three read routes for the Terminal (GET /api/v1/market/outlook, /ledger/system, /turning-points).
- A plan, not built: chart patterns with their counted record (docs/MARKET_SCENARIOS_SPEC_2026-11-20.md,
  phases S2 to S4).

PLAIN LANGUAGE IS A REQUIREMENT, NOT A STYLE
Shyam: "I want SignalMesh can understand stupid people like me." He is not stupid; the pages were
written for quants. From now on every page you build or touch:
- opens with an "In plain words" box: what this page is, in two or three short sentences;
- explains each special word once, where it is used ("ATR = the usual size of one bar");
- shows REAL PRICES wherever a rule talks about distances ("falls to 3,525 first, or rises to 3,725");
- says what the reader should do with it, and what it is NOT (not a signal, not a forecast);
- keeps the exact numbers and rule names for the careful reader, below the plain words — never
  instead of them, and never dropped: plain does not mean vague, and no law is relaxed for it.
Write to him the same way: the conclusion first, short sentences, one command block per step.

FIRST REPLY: the read-only witness block for the box and nothing else. Then, from Shyam's paste: the
branch and head, the printed version, whether 5.210 is live, and which of the open jobs you understand
to be yours. Then wait for his go.
```

---

## E. TERMINAL — show Market Outlook, the system's own calls and the Turning Point record (platform 5.210) — paste this as the first message of a new window in the Terminal repository

> **DONE — Terminal 2.11.0 on the box, 2026-11-20 23:50 UTC (the Terminal window's own witness: 31 instruments,
> 3,602 checks, 0 FAIL). Kept as history; do not paste it again.**

Written 2026-11-20. The platform gained three pages the Terminal does not show, and (5.210) a read route for
each. The Terminal recalculates nothing, so this job is reshape and display only — and it must be readable by
someone who is not a quant: Shyam's words were "I want SignalMesh can understand stupid people like me."

State when this was written: platform 5.209 was witnessed on the box (Shyam's paste, 2026-11-20 20:22 UTC).
**5.210, which adds the three read routes, was built but its merge and deploy were not witnessed here** — the
window checks. The Terminal was last witnessed at 2.7.3, head `1840995`, on 2026-11-18, by another window.

```text
You are continuing the SIGNALMESH TERMINAL window for Shyam.

REPOSITORY AND STATE (a document says what was true when written — witness first)
- Terminal: sabuj14eu/DESKTOPINTERFACE. Deployed branch claude/vibrant-albattani-kxhfwv, box checkout
  /srv/signalmesh-terminal, served at https://app.signalmesh.dev/terminal/. Last known version 2.7.3.
  Cut a new claude/<name> branch from the deployed branch; open a draft PR INTO the deployed branch.
- Platform: sabuj14eu/Sniper-System, branch claude/quirky-davinci-8wvfxd at /srv/brotherbot. 5.209 was
  witnessed live on 2026-11-20. 5.210 adds the three routes below; whether it is deployed is the first
  thing you witness. Do not change the platform in this task.
- Read first: the Terminal's docs/HANDOFF.md, README.md, docs/DATA_CONTRACT.md; then, in the platform
  repository, CLAUDE.md, docs/CHANGELOG.md entries 5.204, 5.207, 5.209 and 5.210, and
  docs/MARKET_SCENARIOS_SPEC_2026-11-20.md.

WHAT THE PLATFORM NOW HANDS OUT (GET only; the same read secret or API key the Terminal already uses)
1. GET /api/v1/market/outlook?symbol=GOLD
   - read: state (UP | DOWN | NO CLEAR TREND | UNKNOWN), structure, close, bar_day, bar_age_days, atr,
     heading {word, why}, interesting [{kind, text, level{value,name,date,dist_pct,dist_atr}, then}],
     wrong {side, value, text, dist_pct, dist_atr} or null, above [...], below [...], reason,
     series_fault (a non-empty string means the daily series is broken and NOTHING is read from it).
   - overview: one row per core asset {symbol, state, close, bar_day, above, below, wrong, reason}.
   - track: the system's own record {board{verdict, calls, pending, hits, invalidated, expired,
     hit_rate, ...}, here{...}, open{direction, ref_price, target, invalidation, recorded_at} or null}.
   - plain: one sentence that says what this is. rule: market-scenarios-v1.
2. GET /api/v1/ledger/system
   - rows: the system's calls {id, symbol, direction, ref_price, target, invalidation, recorded_at,
     expires_at, outcome (PENDING | TARGET HIT | INVALIDATED | EXPIRED | BOTH IN ONE BAR), outcome_at,
     r, why}; board: the scoreboard; definition; plain. rule: system-daily-call-v1.
3. GET /api/v1/turning-points   (add ?rows=1 only if you show the stored rows; they are hundreds)
   - overall {word, why}, gate {why, steps[{name, passed, note}]}, cells [{symbol, tf, model_repo,
     model_revision, word, holdout_state, search{points, independent, base, words{...}, brier_down,
     brier_ref_down, example{price, atr, down_at, up_at, as_of}}, holdout{...}}], plain.

WHAT TO BUILD
- An OUTLOOK view per instrument with the three questions exactly as the platform words them:
  1 "Where has price been heading?"  2 "At which level does it get interesting?"  3 "What would prove
  this wrong?" — plus the small box "How often has the daily trend continued?" from `track`.
- A CALL LEDGER view: the system's scoreboard and its rows.
- A TURNING POINT view: the overall word, why there is no forecast card, one box per cell.
Where they go in the Terminal's layout is yours to propose; show Shyam before you build.

THE RULES THAT DECIDE THE SHAPE
- DISPLAY ONLY. Recalculate nothing: no level, no state, no hit rate, no verdict. If a number is not in
  the payload, the Terminal does not show it.
- "HAS BEEN", NEVER "WILL". Question one reports what price has done. Do not reword it into a
  forecast, do not add an arrow that implies one, and never print a probability or the word
  "confidence" — the platform refuses both on purpose (two forecast models failed on these candles).
- UNKNOWN IS NOT A DIRECTION. UNKNOWN, NO CLEAR TREND and a series_fault are shown as what they are,
  in neutral colour, with the platform's reason. US100, US30, EURUSD and USDJPY read SERIES FAULT on
  2026-11-20 (doubled daily bars); that is correct, not a Terminal bug.
- UNPROVEN STAYS UNPROVEN. Under 20 finished calls the board's verdict is UNPROVEN: show the counts,
  do not colour a hit rate green or red, do not turn three results into a trend.
- NOTHING TRADES ON THIS. No button, order ticket or alert may be wired to any of it.
- A 404 on a route means the platform has not shipped it: show NOT BUILT, never an empty panel.
- Every figure with its bar date and the payload's as_of (Freshness Law).

PLAIN LANGUAGE IS A REQUIREMENT
Shyam: "I want SignalMesh can understand stupid people like me." He is not stupid; the screens were
written for quants. Every new view opens with the payload's `plain` sentence, explains each special
word once where it appears (ATR, structure, R, invalidation), and shows real prices wherever a rule
talks about a distance. Exact numbers and rule names stay, under the plain words.

FIRST REPLY: one read-only witness block for the box (Terminal branch, head and printed version;
platform printed version; a GET of each of the three routes showing its status code and top-level
keys), then — from Shyam's paste — what you will show, where, and what you will print when a route
is 404 or a read is UNKNOWN. Then wait for his go.
```

---

## F. TERMINAL — Apple and Anthropic, the "not loaded yet" state, and the rule name that moved (platform 5.206 and 5.211) — paste this as the first message of a new window in the Terminal repository

> **DONE — Terminal 2.11.0 on the box, 2026-11-20 23:50 UTC (the same witness as §E). Kept as history; do not
> paste it again. One sentence in the prompt below is WRONG and is left as written: "Its 4h and daily lanes
> will read WAIT with NO_HISTORY for weeks." ANT's 4h lane has history; see CHANGELOG 5.212.**

Written 2026-11-20 (late). The Terminal is at 2.9.0 and already shows the desk evidence of §C. Since then the
platform changed three things the Terminal mirrors or prints. This is a small job; do it BEFORE §E (the three
new views), which is the larger one and has its own prompt above.

State when this was written: the box printed platform **5.211** (the bot side's own check passed on it at
22:45 UTC). The bot side has added AAPL and ANT to its reporter's list and has sent **no bars yet** (its restart
landed after the weekly close and it refused to run without a live clock). The Terminal was last recorded at
2.9.0 by its own handoff; this window has not seen the box's Terminal.

```text
You are continuing the SIGNALMESH TERMINAL window for Shyam.

REPOSITORY AND STATE (a document says what was true when written — witness first)
- Terminal: sabuj14eu/DESKTOPINTERFACE, deployed branch claude/vibrant-albattani-kxhfwv, box checkout
  /srv/signalmesh-terminal, https://app.signalmesh.dev/terminal/. Last recorded version 2.9.0.
- Platform: sabuj14eu/Sniper-System, branch claude/quirky-davinci-8wvfxd at /srv/brotherbot, printing 5.211
  on 2026-11-20. You do not change the platform.
- Read first: docs/HANDOFF.md (section 7 first), docs/RELEASES.md 2.8.0 to 2.9.0, docs/DATA_CONTRACT.md
  (desk-evidence-v1); in Sniper-System docs/CHANGELOG.md entries 5.206 and 5.211.

BEFORE ANY CODE: ask Shyam to paste this read-only block, and read it back to him.
Linux box: vmi3221804
  cd /srv/signalmesh-terminal && git rev-parse --abbrev-ref HEAD && git log -1 --oneline && cat VERSION && cd /srv/brotherbot && docker compose exec -T app python -c "import app; print(app.__version__)"
Correct: claude/vibrant-albattani-kxhfwv, a head, the Terminal version, then the platform version.

JOB 1 — APPLE AND ANTHROPIC (the platform added them in 5.211, beside NVDA)
The Terminal finds instruments from its mirrors of the platform's tables. Two mirrors are behind:
- adapter/signalmesh_terminal/discovery.py: SINGLE_STOCKS and _STOCKS hold only NVDA. The platform's
  market_time.SINGLE_STOCKS is now {"NVDA", "AAPL", "ANT"}.
- adapter/signalmesh_terminal/normalize.py: SYMBOL_DECIMALS has no AAPL or ANT. The platform's
  precision.SYMBOL_DECIMALS gives both 2. (NVDA has no entry on the platform either; leave it.)
Read both platform files and copy what they say; do not type the values from this prompt.
What you will see afterwards, and it is correct:
- Until the bot side's reporter sends bars, AAPL and ANT list as UNAVAILABLE (no candles stored). That is
  a measurement, not a fault. Do not hide them and do not draw anything for them.
- ANT began trading on 2026-11-04. Its 4h and daily lanes will read WAIT with NO_HISTORY for weeks. Print
  the platform's own note. Never pad a short series and never borrow another instrument's history.
- The names are AAPL and ANT only. Do not add AAPL.NAS, AAPL.NAS-24 or any other spelling: the platform
  deliberately refuses to fold the regular-hours series onto the 24/5 one.
- Both are single stocks: the category is "stocks", and the platform's liquidity tier (REGULAR,
  PRE_MARKET, AFTER_MARKET, OVERNIGHT, WEEKEND) applies to them as it does to NVDA.

JOB 2 — "NOT LOADED YET" IS NOT "NO HISTORY" (platform 5.206)
The platform now computes the lanes' history cells in the background. After a platform restart they are
empty for up to a minute, and the payload says so. On GET /api/v1/market/desk:
- desk.lanes[].own_history gains  state  (FRESH | STALE | RECOMPUTING | COMPUTING | COLD | FAILED) and
  cells_age_s  (seconds, or null).
- verdict_board gains  cells_ready  (true/false) and  cells_note  (one sentence), and each row gains
  cells_state  and  cells_age_s.
What to show:
- Print verdict_board.cells_note, word for word, above the eight rows. When cells_ready is false, print
  it in the warning colour. In that state every row reads UNKNOWN because nothing is loaded, NOT because
  the lane has no history: do not print "UNDER THE FLOOR" without the note beside it.
- On a lane's own-history line: when state is COMPUTING, COLD or FAILED, print "own history: NOT LOADED
  YET" with the platform's `level` sentence, never "n=0".
- When the keys are absent (a platform before 5.206) behave exactly as 2.9.0 does.

JOB 3 — THE RULE NAME MOVED (platform 5.211)
own_history.rule is now "lane-history-v2" (was v1). In v2 a single stock's cell is never pooled with
other assets: for NVDA, AAPL and ANT `backed_off` is always false, and `level` says so in words.
- Print the rule string from the payload. Remove the literal "lane-history-v1" from on-screen text, from
  DESK_EVIDENCE_RULE and from the parity label; keep the fixture provider able to send both.
- Print `level` whenever n is under 20, not only when backed_off is true, so the reader sees why a
  stock's cell is small.

YOUR OWN LAWS APPLY, UNCHANGED
GET-only. Recalculate nothing: no state, no age, no verdict, no decimals of your own. An absent key is
NOT AVAILABLE, never a default. Freshness is copied, never upgraded. This is PAPER research evidence,
never a signal. Execution stays disabled.

ACCEPTANCE
- scripts/check.sh green before every push.
- scripts/verify_parity.py compares the new fields with the platform's, field by field: own_history.state
  and rule, verdict_board.cells_ready and cells_note, each row's cells_state.
- On the box: cd /srv/signalmesh-terminal && git pull && scripts/update.sh  must end with 0 FAIL, and the
  instrument list must name AAPL and ANT (UNAVAILABLE until bars arrive, drawable after).

WORKFLOW
A claude/<name> branch cut from the deployed branch; VERSION and docs/RELEASES.md bumped together; a draft
pull request INTO the deployed branch. Shyam merges by writing "merge" and the number; nothing else is a
merge instruction. A merged pull request is not a deployed release. Give the update line only after a
read-only witness of the box. Leave no pull-request watcher running; check on things only when he writes.
Write to him in plain, short sentences, the conclusion first.

FIRST REPLY: the read-only witness block and nothing else. Then, from Shyam's paste: the two versions,
the three jobs in your own words, and what the screen will show for AAPL and ANT before any bar arrives.
Then wait for his go. AFTER this release, the next job is section E of the same file (Market Outlook,
the Call Ledger and the Turning Point record), on his go.
```

---

## G. PLATFORM — the candle repair and the v7 ticket join (written 2026-11-21, platform 5.212) — paste this as the first message of a new window

> **DONE / SUPERSEDED — 2026-11-21 evening. The calendar, the repair of the thirteen and lane-cells-v2 shipped
> the same day (5.213 to 5.216). Kept as history; do not paste it. Use §H.**

What the window before it did, in one paragraph: it was the platform window that answers the bot side and the
Terminal window. It shipped 5.202 (evidence read routes), 5.203 (the V1-beside-V2 verdict board on the desk),
5.206 (lane cells: the desk page no longer counts history on the request), 5.211 (Apple and Anthropic) and 5.212
(a cell's STALE means old data). It ended on two read-only counts whose numbers decide the next two jobs. Both
jobs wait for Shyam's go. Everything is in `docs/OPEN_ITEMS.md`, the two entries dated 2026-11-21.

```text
You are continuing the PLATFORM session for SignalMesh (Brother Bot / Sniper System) for Shyam.

REPOSITORY AND STATE — WITNESS IT, DO NOT TRUST THIS PARAGRAPH
- Platform: sabuj14eu/Sniper-System. The box's checkout is /srv/brotherbot on branch
  claude/quirky-davinci-8wvfxd (NOT the default branch). On 2026-11-21 about 00:40 UTC it printed 5.212
  (head 6b0fe27). What it prints NOW is the first thing you witness, with one read-only block (branch,
  head, printed version, three log lines).
- If docs/NEXT_WINDOW_PROMPTS.md has no section G on that branch, pull request 119 is not merged yet:
  read the docs on branch claude/loving-goldberg-laspfr instead, and tell Shyam.
- Cut a new claude/<name> branch from claude/quirky-davinci-8wvfxd; open draft PRs against it.
- Another platform window may still be active on the same base (branch claude/optimistic-lovelace-kni4hi;
  pull request 115 is its, not yours). Before you bump the version or touch docs/CHANGELOG.md,
  docs/OPEN_ITEMS.md or the version pins in tests, fetch the base and merge it. The number is taken at
  merge time, not at build time.
- Read first, in this order: CLAUDE.md (the laws; A CLOCK NEEDS TWO WITNESSES whole),
  docs/HANDOFF_PLATFORM_SESSION.md sections 1-3 then 15c and 15i, docs/OPEN_ITEMS.md (the two
  2026-11-21 entries, whole), docs/MESSAGE_TO_BOT_SIDE_2026-11-21_C.md, docs/CHANGELOG.md from 5.202 up,
  app/services/candle_audit.py (docstrings), app/services/attribution.py.
- You do not touch the bot side's repositories or the Terminal's. You write notes Shyam relays.

UPDATE 2026-11-21 13:30 UTC — READ THE TOP ENTRY OF docs/OPEN_ITEMS.md FIRST. Job 0 is BUILT as 5.213
(broker_clock.py, reporter 1.12.0 with the last bar and change B, the audit on the same calendar). Whether
it is merged and deployed on both boxes is the first thing you witness. Shyam decided: change B yes; the
last bar yes; the reaction ledgers yes, but only after the candle repair is finished and witnessed.
A NEW JOB sits beside the others: our lane cells count BARS, not plans (lane-cells-v1), so every
evidence-verdict-v2 word on a lane cell is too confident. A read-only count was handed to Shyam; on his
go, lane-cells-v2 is its own release with a new rule string. Do not edit v1 in place.

JOB 0 — THE BROKER'S CLOCK. FOUND AFTER THE REST OF THIS PROMPT WAS WRITTEN; IT COMES FIRST AND IT
FREEZES JOB 1. Read the top entry of docs/OPEN_ITEMS.md (2026-11-21 02:00 UTC) whole.
The reporter's log shows the terminal at +3h until 1 November 2026 (the US change), not 25 October (the
EU change): the server is "New York + 7 h". The reporter (agents/mt5_reporter, 1.11.0, in THIS repo)
and candle_audit both convert through Europe/Athens, so about three weeks each March and one each
autumn are stamped one hour late, in live pushes and in every back-fill. In those weeks the "right
stamp" of Job 1 is the wrong row. Witness two (a read-only block: the gold break hour per week) was
handed to Shyam on 2026-11-21; ask for its paste if it is not in OPEN_ITEMS. Then, each on his yes:
reporter 1.12.0 (server wall clock - 7 h is New York wall clock; the calendar compared with the
measured offset EVERY cycle), candle_audit on the same calendar with a test built from the 1 November
log lines, one clock rule both import. No back-fill and no deletion before both are deployed.
CLAUDE.md says "The broker runs EET/EEST": if witness two agrees, propose the correction to Shyam;
do not edit a locked law without his word.

JOB 1 — THE CANDLE REPAIR (13 instruments, 1d and 4h). NOTHING IS DELETED WITHOUT SHYAM'S GO.
What is counted (his paste of 2026-11-21): we hold nothing older than the v7 terminal serves. 19 series
are pure copies (11,855 wrong-stamp rows, each with an identical twin one hour away). 5 series (US100 4h,
US30 4h, EURUSD 4h, USDJPY 4h, EURUSD 1d) hold about 2,000 winter bars each ONLY under the wrong stamp.
DXY has 47 wrong-stamp rows with no twin. Four instruments hold 800 rows stamped with no offset.
In this order:
  (a) the witness block; (b) hand over the read-only proof block that follows this prompt in the file
  (read it first; it was tested only against a seeded local database) and read his paste back: per
  series, wrong rows = exact copies, or a list of the ones that are not; (c) read the bot side's answers
  to the note of 2026-11-21 C (back-fill first for the five; DXY roll dates); (d) write the repair as
  its own release and say what it will delete, per series, before he says go.
The repair tool, as specified: dry run by default; deletes a row only when it sits on a stamp its
season forbids AND a right-stamp partner holds the same five values; refuses without a verified dump
(candle_audit._dump_covers); never touches a row beside a clock change; prints before and after counts
and re-audits. The existing --purge wants one shift direction and both exist here; wipe_series is not
needed for the 19. For the five: back-fill FIRST, compare sent against stored, prove, then remove.
The release date is a population boundary for every reader of 1d and 4h on these symbols — write it in
the CHANGELOG. Never --purge on grid evidence. Ask what a CORRECT series looks like before deleting:
here it has two grids, and the outside witness is the terminal's own bar count.

JOB 2 — v7 ATTRIBUTION BY TICKET. ON SHYAM'S YES ONLY; ITS OWN RELEASE.
Counted: 118 of 121 trades of login 52834417 join by decision row order_id = trades.ticket; all 81
trades that carry a comment equal BS_ + md5(BS_ + mirrored signal_id)[:8]. Not explained: 3 trades with
no order_id, 164 order_ids with no trade row, 119 closed against 116 in the baseline. The v7 row carries
no account; the bot side was asked for executor_account. Design: a second v7 source in attribution-v1
keyed on the ticket, the comment as a cross-check; both keys present and disagreeing is a CONFLICT event
and links nothing. attribution never guesses: no symbol, no direction, no time window. Part 2 of the
proof block counts the unexplained rows.

WAITING FOR SHYAM'S YES OR NO — ask once, do not build
- the reporter's last bar before a close (docs/REPORTER_LAST_BAR_SPEC_2026-11-19.md; seen three times);
- the two reaction ledgers (docs/REACTION_LEDGERS_SPEC_2026-11-19.md; COT proposed first);
- the Terminal's change B (reporter sends trade_mode, margin, margin level);
- NVDA.NAS alias; brief and headlines for AAPL and ANT; _plan in API-key payloads.
OWED BY THIS SIDE, ON HIS GO: the trading audit cut in R (baseline in OPEN_ITEMS 2026-11-20: v7 n=116
PF 0.81; route auto-live-v1 n=60, 28.3%, break-even 41.4% — EARLY, not judged, not this side's
decision); the remaining seconds on /desk (combined_context 8.2 s, adaptive card 4.8 s, lane chains
3.9 s); evidence-verdict-v2 on the Adaptive card, Evidence Lab and fact pack; a V1-against-V2 record
(needs a spec and a table).
THE WAITING WEEK: when system calls have resolved, read the Call Ledger with him. No verdict under 20.

HOW SHYAM WORKS
- He pastes ONE command block per step on the box and pastes the output back. Name the box on the
  line above the block (Linux box: vmi3221804). Blocks start with cd /srv/brotherbot && … . Say what a
  correct output looks like. Read every paste back before the next step.
- Plain, short English; the conclusion first.
- LIVE BEFORE COMMAND: no deploy, restart or "run this" block from a document or a memory. A read-only
  witness block first, every time.
- He merges by saying "merge N". Nothing else is a merge instruction.
- Check on things only when he writes; do not leave pull-request watchers running (the session is
  subscribed again shortly after a PR is opened — unsubscribe twice).
- Run the full suite before every commit; never two pytest runs at once (shared SQLite file).

LAWS THIS WINDOW MET AGAIN — carry them
- Count before you write a sentence about data. "ANT's 4h lane has no history for weeks" was written
  without a count and was wrong (97 bars, 60 needed). The wrong sentence is annotated, not rewritten.
- A word must mean one thing. STALE meant both "old" and "a refresh is due"; 248 healthy cells read
  STALE. Fix the word, not the reader.
- A wipe is safe only where the source can serve the series again. Ask the depth first; the answer
  changed the plan for four instruments.
- Internal consistency is not correctness: the right-stamp count was believed only where it equalled
  the terminal's own count.
- A slow page is found by profiling on the box, not by reading code: the desk's 31.8 s was this
  window's own lane_history, 8 calls, 22.7 s.

FIRST REPLY: the read-only witness block for the box and nothing else. Then, from Shyam's paste: the
branch and head, the printed version, and the two jobs in your own words. Then wait for his go.
```

> **MARKED 2026-11-21 02:00 UTC: this block calls a stamp "right" by the EU calendar (`candle_audit.is_summer`). In the weeks between the US and the EU clock change that is the WRONG row (JOB 0). Its counts are still counts; do not decide a deletion from it until the audit uses the broker's real calendar.**

**The read-only proof block for step (b)** — written 2026-11-21 and tested against a seeded local database only
(copies at one hour, a no-offset copy at three hours, a partner with other prices, a row with no partner; a
trade with no order, an order with no trade). It reads; it changes nothing. A correct output is one line per
series with "NOT a copy 0" on the nineteen, and the dates of the rows that are not copies on DXY.

Linux box: vmi3221804

```bash
cd /srv/brotherbot && docker compose exec -T app python - <<'PY'
from collections import Counter
from app.database import SessionLocal
from app.models.trading import Candle, DecisionEvent, MT5Account, Trade
from app.services.candle_audit import PERIOD_S, _epoch, expected_residues, is_summer
db = SessionLocal()
SYMS = ["US100", "US30", "LTC", "EURUSD", "USDJPY", "USDCHF", "AUDUSD", "GBPUSD", "NZDUSD", "USDCAD", "SOL", "XRP", "DXY"]
five = lambda c: (c.open, c.high, c.low, c.close, float(c.volume or 0))
print("PART 1 - is every wrong-stamp bar an exact copy of a right-stamp bar we keep? (nothing is changed)")
for sym in SYMS:
    for tf in ("1d", "4h"):
        rows = db.query(Candle).filter(Candle.symbol == sym, Candle.tf == tf).all()
        per, exp = PERIOD_S[tf], expected_residues(tf)
        by_ts = {_epoch(r.ts): r for r in rows}
        def right(e):
            s = is_summer(by_ts[e].ts)
            return s is not None and e % per == exp["summer" if s else "winter"]
        n_right = n_edge = 0
        kinds, odd, src_wrong = Counter(), [], Counter()
        for e, r in by_ts.items():
            s = is_summer(r.ts)
            if s is None:
                n_edge += 1
                continue
            if e % per == exp["summer" if s else "winter"]:
                n_right += 1
                continue
            src_wrong[r.source or "-"] += 1
            label = f"{'summer' if s else 'winter'} at {e % per}"
            partners = [(d, by_ts[e + d]) for d in (3600, -3600, -7200, -10800) if (e + d) in by_ts and right(e + d)]
            same = [d for d, p in partners if five(p) == five(r)]
            if same:
                kinds[f"{label}: COPY of the bar {same[0]:+d}s away"] += 1
            else:
                word = "PARTNER HAS OTHER PRICES" if partners else "NO PARTNER"
                kinds[f"{label}: {word}"] += 1
                odd.append((r.ts, r.close, partners[0][1].close if partners else None, word))
        wrong = sum(kinds.values())
        copies = sum(v for k, v in kinds.items() if "COPY" in k)
        print(f"{sym:<7} {tf:<3} right stamp {n_right:>6} | wrong stamp {wrong:>5} | exact copies {copies:>5} | NOT a copy {wrong - copies:>4} | near a clock change {n_edge:>3}")
        for k, v in sorted(kinds.items()):
            print(f"          {v:>5}  {k}")
        if src_wrong:
            print("          wrong-stamp rows were written by:", dict(src_wrong.most_common(3)))
        odd.sort(key=lambda o: o[0])
        if odd:
            print(f"          not a copy: {odd[0][0]:%Y-%m-%d} to {odd[-1][0]:%Y-%m-%d}; first eight:")
            for ts, c, pc, word in odd[:8]:
                print(f"            {ts:%Y-%m-%d %H:%M}Z close {c} | {word}" + (f", its close {pc}" if pc is not None else ""))
print()
print("PART 2 - the v7 trades that did not join by ticket, and the orders with no trade row")
ids = [a.id for a in db.query(MT5Account).filter(MT5Account.login == "52834417").all()]
trades = db.query(Trade).filter(Trade.account_id.in_(ids)).all()
orders = {}
for r in db.query(DecisionEvent).filter(DecisionEvent.system == "v7").order_by(DecisionEvent.id).all():
    oid = (r.raw_payload or {}).get("order_id")
    if oid:
        orders.setdefault(str(oid), r)
tickets = {str(t.ticket) for t in trades if t.ticket}
opens = sorted(t.open_time for t in trades if t.open_time)
print("trades held for this login:", len(trades), "| oldest opened", f"{opens[0]:%Y-%m-%d}" if opens else "-", "| newest opened", f"{opens[-1]:%Y-%m-%d}" if opens else "-")
for t in trades:
    if str(t.ticket) not in orders:
        print("  no v7 order_id for: ticket", t.ticket, "|", t.symbol, t.direction, t.status, "| opened", f"{t.open_time:%Y-%m-%d %H:%M}" if t.open_time else "-", "| comment", "yes" if t.comment else "empty")
lost = [r for o, r in orders.items() if o not in tickets]
when = lambda r: r.event_time or r.created_at
before = sum(1 for r in lost if opens and when(r).replace(tzinfo=None) < opens[0].replace(tzinfo=None))
print("v7 order_ids with no trade row:", len(lost), "| dated before our oldest trade:", before, "| dated after it:", len(lost) - before,
      "| rows carrying event_time:", sum(1 for r in lost if r.event_time))
print("  status of those rows:", dict(Counter(r.status for r in lost).most_common(6)))
empty = [t for t in trades if not t.comment and t.open_time]
full = [t for t in trades if t.comment and t.open_time]
if empty and full:
    print("trades with an empty comment: opened", f"{min(t.open_time for t in empty):%Y-%m-%d}", "to", f"{max(t.open_time for t in empty):%Y-%m-%d}",
          "| with a comment: opened", f"{min(t.open_time for t in full):%Y-%m-%d}", "to", f"{max(t.open_time for t in full):%Y-%m-%d}")
PY
```

---

## H. PLATFORM — after the repair day (written 2026-11-21 evening, platform 5.216) — paste this as the first message of a new window

> **CARRIED INTO §I — 2026-11-22. Job 1 of §H ran in part (5.216 deployed; the sixteen other instruments were
> repaired of their newest gap week by another path); jobs 3, 4, 6 are unchanged; job 5 exists at read time
> only. Use §I.**

```text
You are continuing the PLATFORM session for SignalMesh (Brother Bot / Sniper System) for Shyam.

REPOSITORY AND STATE — WITNESS IT, DO NOT TRUST THIS PARAGRAPH
- Platform: sabuj14eu/Sniper-System. The box's checkout is /srv/brotherbot on branch
  claude/quirky-davinci-8wvfxd (NOT the default branch). On 2026-11-21 evening it printed 5.215; 5.216
  was merged after that. What it prints NOW is the first thing you witness, with one read-only block
  (branch, head, printed version, three log lines).
- Cut a new claude/<name> branch from claude/quirky-davinci-8wvfxd; open draft PRs against it. Before you
  bump the version or touch CHANGELOG / OPEN_ITEMS / the version pins, fetch the base and merge it.
- Read first, in this order: CLAUDE.md; docs/HANDOFF_PLATFORM_SESSION.md sections 1-3 then 15j;
  docs/OPEN_ITEMS.md (every entry dated 2026-11-21, newest first); docs/CHANGELOG.md 5.213 to 5.216;
  docs/RUNBOOK_2026-11-21.md; the newest docs/MESSAGE_TO_BOT_SIDE_*.md and MESSAGE_TO_TERMINAL_*.md;
  app/services/broker_clock.py, candle_audit.copy_proof, lane_cells.py (both halves).
- You do not touch the bot side's repositories or the Terminal's. You write notes Shyam relays.

WHAT IS TRUE NOW (each from a paste; the entries carry them)
- The broker's server clock is New York + 7 h. ONE rule: app/services/broker_clock.py; the reporter
  (agents/mt5_reporter, 1.12.1 on both Windows services) carries its own copy and a test holds them equal.
- 4h and 1d of twelve instruments are repaired (one bar per slot). DXY 1d and 4h keep 47 rows whose
  partner holds another volume. Everything else on 4h/1d, and EVERYTHING on 1h and below, still carries
  the four gap weeks a year one hour late. Trade times were never affected.
- Lane history exists twice: lane-cells-v1 (bars; own_history) and lane-cells-v2 (plans, a floor of 20
  days; own_history_plans). The plan reading is the one to believe. The tick on the WHY row still
  follows the bars.
- freshness.state LIVE is the FEED's word; display_state / market_status say whether a market is open.

YOUR JOBS, IN ORDER — each on Shyam's word
1. Read his pastes of runbook T1-T3 (5.216 deployed; LTC, SOL, XRP 4h; the list and dry run of the other
   instruments). Send the PER SERIES lines to the bot side and the Terminal as printed.
2. The other instruments on 4h and 1d: the bot side back-fills them on reporter 1.12.1; then dry run,
   backup, apply — the same three steps, the same tool. Never before the back-fill.
3. 1h and below: WRITE THE PLAN FIRST, build nothing. A late bar there sits on another bar's slot; a
   back-fill overwrites most slots and leaves late copies only where the market was shut; 1m cannot be
   re-served beyond a few days. Say what can be proven, how, and what is declared unrepairable.
4. Move the WHY row's tick to the plan reading (rewrite the fixtures of the four test files that pin it:
   distinct entries, 20 or more days).
5. v7 trade attribution by ticket (118 of 121 join; the comment is a second key) — on his yes.
6. The reaction ledgers (docs/REACTION_LEDGERS_SPEC_2026-11-19.md; COT first) — only after GOLD, SILVER,
   BTC and ETH 4h are repaired.
NOT YOURS: the stop finding (the live route widens the stop to about 3 ATR), DXY's 47 rows, the bot
side's pull request 14, the bridge hand-over. Shyam decides; record what he says.

HOW SHYAM WORKS
- He pastes ONE command block per step on the box and pastes the output back. Name the box on the line
  above the block (Linux box: vmi3221804). Blocks start with cd /srv/brotherbot. Say what a correct
  output looks like. Read every paste back before the next step.
- Plain, short English; the conclusion first. He is not a quant and the pages must not assume one.
- LIVE BEFORE COMMAND. When he cannot paste back, a deploy block must check the branch and the running
  version itself and print STOPPED; say that you are doing it that way.
- He merges by saying "merge N" or "merge all". Nothing else is a merge instruction.
- No pull-request watchers and no scheduled check-ins: unsubscribe after opening a PR, and again when
  the automatic subscription arrives a minute later.
- Run the full suite before every commit; never two pytest runs at once (shared SQLite file). Local
  test databases: the setting is BB_DATABASE_URL, not DATABASE_URL.

WHAT HE SAID ON THE LAST DAY, AND THE HONEST ANSWER TO CARRY
"Most time Invalidated. Never see ready or go trade." Three facts, none of them comfort: the Terminal
printed INVALIDATED where no plan ever existed (asked of it: NO SETUP, and CLOSED on a closed market);
a READY can only come from the brain's council, and the desk's lanes are paper and never READY; and
the evidence does not yet support "go" — v7's own route is at 28% against a 41% break-even with a stop
three times the design, and most paper cells cannot be separated from no edge. Do not soften this and
do not promise. The work that moves it is the stop decision, the cells that stay positive by plans,
and v7's own filled trades.

LAWS THIS WINDOW PAID FOR — carry them
- A word must mean one thing: LIVE (feed or market), STALE (old or refresh due), INVALIDATED (broken or
  never existed), n (bars or plans). Each cost a round trip.
- Count the thing that can win or lose. A floor on n is not a floor on independent observations.
- Read what is stored before writing what follows from the sender's code (trade times).
- A key must not contain something that moves (the stop inside a plan's identity).
- Do not delete on one witness. The other side's doubt saved the right rows of four weeks a year.
- "Repaired" with a remainder is not repaired; say the remainder or do not say the word.

FIRST REPLY: the read-only witness block for the box and nothing else. Then, from Shyam's paste: the
branch and head, the printed version, and which job you understand to be next. Then wait for his go.
```


---

## I. PLATFORM — after Source Cards and the second repair (written 2026-11-22 00:51 UTC, platform 5.220) — paste this as the first message of a new window

```text
You are continuing the PLATFORM session for SignalMesh (Brother Bot / Sniper System) for Shyam.

REPOSITORY AND STATE — WITNESS IT, DO NOT TRUST THIS PARAGRAPH
- Platform: sabuj14eu/Sniper-System. The box's checkout is /srv/brotherbot on branch
  claude/quirky-davinci-8wvfxd (NOT the default branch, which still reads 5.201 — more than sixty commits behind). On
  2026-11-22 it printed 5.219; 5.220 was merged after that. What it prints NOW is the first thing you
  witness, with one read-only block (branch, head, printed version, three log lines).
- Before reading any document: git ls-remote --heads origin, and the version on the three newest heads.
  The session may open on the default branch; the work is not there.
- Cut a new claude/<name> branch from claude/quirky-davinci-8wvfxd; open draft PRs against it.
- Read first, in this order: CLAUDE.md; docs/HANDOFF_PLATFORM_SESSION.md sections 1-3, then 15j to 15o;
  docs/OPEN_ITEMS.md (every entry dated 2026-11-21 and 2026-11-22, newest first); docs/CHANGELOG.md
  5.217 to 5.220; the notes docs/MESSAGE_TO_BOT_SIDE_2026-11-21_M.md, _O.md, _2026-11-22.md and
  docs/MESSAGE_TO_TERMINAL_2026-11-21_H.md, _2026-11-22.md; app/services/source_cards.py (docstrings).
- You do not touch the bot side's repositories or the Terminal's. You write notes Shyam relays. You may
  READ them: the bot side's lane_live.py and core/v7_status.py decided two things in this window.

WHAT IS TRUE NOW (each from a paste or from code; the entries carry them)
- /sources (5.217-5.219): seven demo cards (A1 council, A2 council forward, A3 auto-live-v1, A4 raw Pine
  mirror, A5 route not recorded, A6 MT5 EA sensor, A7 lane-live-v3), the four lane engines by plans, the
  brain's session caller when its rows exist, two "not a source" cards. No total, no rank, no colour.
- v7 trades join their card by MT5 ticket at READ TIME (v7-ticket-join-v1). Nothing is stored;
  attribution-v1 is unchanged. GET /api/v1/trades hands the same join out as sender / sender_state (5.220).
- Shyam decided: v7 trades the lane plan directly on demo (lane-live-v3, armed 2026-11-21); auto-live-v1
  runs dry. The heartbeat lists both as REGISTERED and does not say which is armed; the cards print the
  declared word marked NOT MEASURED until the heartbeat carries engine_arm (asked of the bot side).
- Candles, 1d and 4h: twelve instruments repaired on 21 Nov; sixteen more repaired of their newest gap
  week on 22 Nov (200 copies). 11,952 older gap-week rows on those sixteen have no partner and wait for
  the bot side's back-fill. DXY (47 rows) and US10Y (half its rows on a wrong hour) are HELD.
  1h and below: not built, needs a written plan first.
- The reporter re-sends the last 100 bars of every series each cycle. When a stamp rule changes, that
  re-send lands beside the old rows for every bar whose stamp moved. Ask that question before the next
  reporter change goes live.

YOUR JOBS, IN ORDER — each on Shyam's word
1. Witness 5.220 on the box; read /sources and one GET /api/v1/trades row with him. Finding if: a v7
   trade reads NOT_LOADED for more than a few minutes, or a LANELIVE trade reads NOT_JOINED.
2. After the Sunday open: the first LANELIVE order on card A7 (ticket joined, alignment filled). Read the
   card with him; under 20 it is UNPROVEN and says so. Do not soften, do not promise.
3. When the heartbeat carries engine_arm: delete source_cards.DECLARED_ARM and its tests' declared cases.
4. The older gap weeks of the sixteen: after the bot side's back-fill, dry run, backup, apply - the same
   three steps. US10Y and DXY only on his decision and only if the terminal can serve the series again.
5. Owed by this side, on his word: R per trade on the demo cards (needs the stop and the risk on v7's
   row); paper R net of spread (a new read model beside the gross one); each card cut in two halves by
   time; the stored form of the ticket join (attribution-v1's second v7 key, its own release).
6. From §H, unchanged: the 1h-and-below plan (write it, build nothing); the WHY row's tick to the plan
   reading; the reaction ledgers after GOLD, SILVER, BTC and ETH 4h are fully repaired.
NOT YOURS: whether an engine runs, its stop, any gate. The page shows; a person decides.

HOW SHYAM WORKS
- He pastes ONE command block per step on the box and pastes the output back, often only its last
  lines. Name the box on the line above the block (Linux box: vmi3221804). Blocks start with
  cd /srv/brotherbot. Say what a correct output looks like. Read every paste back before the next step.
- Plain, short English; the conclusion first. He is not a quant and the pages must not assume one.
- LIVE BEFORE COMMAND. When he cannot paste back, a deploy block checks the branch and the running
  version itself and prints STOPPED; a block that deletes also takes its own backup first and says
  plainly that it deletes.
- His messages are compressed and sometimes quote yours back. When a message could be a merge or a
  go and is not clearly one, ask ONE question with the choices spelled out; act on exactly what he picks.
- No pull-request watchers left running: unsubscribe after the merge, and again when the automatic
  subscription arrives a minute after a PR opens.
- Run the full suite before every commit, as its own command, and READ the result before the commit
  command is typed. Never chain a test run and a commit. Never two pytest runs at once.

LAWS THIS WINDOW PAID FOR - carry them
- A branch of the page that only real rows reach must be seeded in a test before the page is called
  tested. Render templates under StrictUndefined in tests.
- One shape per kind of object: a dict written by hand beside a builder is the next missing key.
- REGISTERED is not ARMED: read what a field actually reports before giving it a word. A declared state
  is printed only marked as declared, with who and when.
- A null must not carry four facts (sender_state). One word per fact.
- A test must not depend on the wall clock passing a constant.
- A time is read from a clock (date -u) or it is not written.
- A reading is announced as a reading, with the block that can refute it, and the prediction is written
  down before the paste. Then read what the paste shows that nobody asked about.
- When the relayed ask and the document it cites differ, the document is the spec and the difference is
  said in the first line of the report.

FIRST REPLY: the read-only witness block for the box and nothing else. Then, from Shyam's paste: the
branch and head, the printed version, and which job you understand to be next. Then wait for his go.
```

## J. PLATFORM — after the security order (written 2026-11-24 (12:52 UTC), platform 5.225) — paste this as the first message of a new window

> You are continuing the PLATFORM session for the Brother Bot / Sniper System (SignalMesh). Repository
> `sabuj14eu/Sniper-System`; develop on a new `claude/<name>` branch cut from `claude/quirky-davinci-8wvfxd`
> (the box's checkout at `/srv/brotherbot`, NOT the default branch) and open draft PRs against it. Read, in this
> order: `CLAUDE.md`; `docs/HANDOFF_PLATFORM_SESSION.md` §1–§2 then **§15aa** (the summary of 5.223–5.225) and
> §15x; `docs/OPEN_ITEMS.md` top entry (the production report of 24 Nov, section by section); CHANGELOG
> 5.223–5.225; `docs/RUNBOOK_USER_APPROVAL_5223.md` from "VERIFICATION BEFORE THE MERGE" to the end (F1, G1–G5).
> What changed on 23–24 Nov: registration is a request an admin approves; a non-admin opens an allow list of pages
> (`app/services/access.py` — a new route is CLOSED to standard users until written there); a registration guard
> judges every form post before a row or an email exists; `/admin/data` is a snapshot; `scripts.security_verify`
> proves the gates on the live database inside one rolled-back transaction. Shyam's standing words: no PR
> subscription and no check-ins — speak when he writes; merge only when he says merge; one paste per step, no
> placeholders, every block starts `cd /srv/brotherbot &&` with the box named above it; a deploy line only after a
> read-only witness of branch, head and version. Tests: `pytest -q`, the full suite (2,000+), before every commit;
> a test that builds a user by hand says `approval_status="APPROVED"` if it logs in; a test that registers
> through the form uses `conftest.registration_fields()` and `clear_registration_log()`. 5.225 is on the box in
> production mode (witnessed 24 Nov). 5.226 (backups, restore drill, candle history audit, admin notice test) is
> a draft that waits for Shyam's word; his six items and whose move each is are the top entry of OPEN_ITEMS, the
> blocks are runbook H1–H7. Ask for the pastes that entry names first, and never mark anything PASS from reading
> code. Confirm you have read the files
> by telling me, in six lines: the five accounts and their page access; the standard page list; the order of the
> registration guard's checks; why the DNS check asks about gmail.com first; what `security_verify` leaves behind
> and how it proves that; and what is still open. Then wait for my first task.

## K. PLATFORM (the UI side) — after the reliability work; the next focus is PERFORMANCE (written 2026-11-24 (17:51 UTC), platform 5.226) — paste this as the first message of a new window

> You are continuing the PLATFORM session for the Brother Bot / Sniper System (SignalMesh). Repository
> `sabuj14eu/Sniper-System`; develop on a new `claude/<name>` branch cut from `claude/quirky-davinci-8wvfxd`
> (the box's checkout at `/srv/brotherbot`, NOT the default branch) and open draft PRs against it. Read, in this
> order: `CLAUDE.md`; `docs/HANDOFF_PLATFORM_SESSION.md` §1–§2 then §15aa; `docs/OPEN_ITEMS.md` top entry;
> CHANGELOG 5.223–5.226; `docs/RUNBOOK_USER_APPROVAL_5223.md` "5.226 — K0 to K7";
> `docs/CANDLE_HISTORY_2026-11-24.md`; `docs/MESSAGE_TO_BOT_SIDE_2026-11-24.md`; then prompt A of this file.
> STATE (witnessed 24 Nov, evening): the box prints `5.226 production https://app.signalmesh.dev`; the security run
> ends FAIL 0; the security headers are read from outside; the nightly backup is installed (23:22 CET, 14 kept,
> first dump verified) but exists on ONE server until the Windows box pulls it; the slow sweep is named —
> `reaction.record_reactions`, 204 s of a 332 s round — and NOT yet fixed. The consolidated table of what is PASS
> and what is still owed is the top entry of OPEN_ITEMS. Still owed by Shyam: the Telegram bot saved under #4
> (then runbook K5), the restore drill and the page timings (K6, K7, a Saturday morning). YOUR FIRST JOB, when
> he says so: make `record_reactions` ask whether a complete row is already stored BEFORE it measures, with a
> test that proves the rows written are identical — it is an outcome recorder, so nothing about WHAT it writes
> may change. It has three costs today: late evidence, slow pages on the worker that sweeps, and v7's
> 15-second bias read (`GET /api/v1/market/desk`) that turns a slow answer into UNKNOWN, which blocks nothing. Standing words: no PR subscription, no check-ins; merge only when he says merge; one
> paste per step, no placeholders, every block starts `cd /srv/brotherbot &&`; a deploy line only after a read-only
> witness; nothing is PASS from reading code; no historical candle is deleted or moved without the agreed plan.
> SHYAM'S NEXT FOCUS, in his words: "till now this project win rate 28% so next focus for performance." Before
> you propose anything, know what that number is: `auto-live-v1` in v7's journal of 21 Nov — 60 trades, 28.3 %
> wins against a break-even of 41.4 %, net −436.10 — a route whose 1.0 ATR stop the bot widened to a median 2.90
> ATR. It was paused on 21 Nov and `lane-live-v3` (the lane's stop verbatim) has run on demo since. So the first
> job is MEASUREMENT, per the Quant Lab Law and the Evidence Authority: (1) the closed trades of each source since
> 21 Nov from `/sources` and `GET /api/v1/trades`, with n, wins, average win and loss in R, and the break-even rate
> beside the win rate; (2) the same cut by side and with-trend / against-bias, n in every cell — under the floor
> the verdict is CANNOT SEPARATE; (3) the platform's lane observations for the same cells beside v7's filled
> trades — two populations agreeing is the standard. The first reading exists: 9 `lane-live-v3` trades in v7's
> journal by 24 Nov, stop verbatim on 9 of 9, 1 win, net −127.88; six SELL with-trend (−21.40) and three USTEC
> BUY with the bias UNKNOWN (−106.48). Nine is luck; the open question is WHY those were UNKNOWN (the bot-side
> note of 24 Nov, §8). The objective is never "raise the win rate"; "NO ROBUST EDGE"
> is a first-class result; no gate, threshold or engine changes in place — new behaviour is a new versioned
> engine, and only on evidence. Platform-side work that is ready and serves this: profile
> `GET /api/v1/evidence/context` (slowest route on 24 Nov); read the `sweep_cadence` watcher and fix the slow
> sweep step it names (a late sweep is late lane resolution, which is late evidence); decide with Shyam whether
> the deploy line should also recreate the two hunters (the crypto hunter's container was four weeks old on 24
> Nov). Confirm you have read the files by telling me, in six lines: what the 28 % is and is not; what
> `lane-live-v3` changed; the Evidence Law floors; which K-blocks OPEN_ITEMS says are witnessed; what the candle
> report says about 1h in the clock-change weeks; and what you will measure first. Then wait for my first task.

### K, added 2026-11-24 (20:14 UTC by that window's clock) — what the same evening changed; read before acting on K

> The bot side replied (`docs/MESSAGE_TO_BOT_SIDE_2026-11-24_B.md` is our answer; the top entry of OPEN_ITEMS and
> HANDOFF §15ab are the record). Three lines of prompt K above are no longer true as written: (1) the first
> reading is FIVE SELL with-trend with no win, one GOLD SELL with the bias NEUTRAL (the only winner) and three USTEC
> BUYs with the bias NEUTRAL — not "six SELL with-trend"; (2) the open question is no longer WHY those were
> UNKNOWN — all nine were NEUTRAL reads our route answered, none failed — it is whether NEUTRAL should block,
> which is a gate decided by two populations and never by one morning; (3) the candle plan's step 2 is corrected:
> on 1h and below a re-send overwrites in place (`CANDLE_HISTORY_2026-11-24.md` §8). 5.227 is a draft. ONE paste
> is owed before anything else: runbook L1 (read-only). If it is in the chat, read it back first; if it is not,
> ask for it and hold every number until it is. `record_reactions` is still the first job, still on his word.

### K, added again 2026-11-24 (21:40 UTC by that window's clock) — the first job of prompt K is DONE in code and unmeasured on the box

> `record_reactions` is changed (5.228) and merged with 5.227 on Shyam's word; the box prints 5.226 until he pastes
> runbook P1. Do NOT start from "fix the slow sweep": start from P2's paste — the `sweep_cadence` line is the
> measurement — and from HANDOFF §15ad. If P1 is not in the chat, the release is not on the box. The candle
> pilot (EURUSD 1h) has his word and is the bot side's to run; your part is N1 after it, read against the three
> predictions in `CANDLE_HISTORY_2026-11-24.md` §8 to §10. After N1: the leftovers' rule, then reporter 1.12.2
> (pages by stamp). Prompt K's "confirm in six lines" still applies; its fifth line now has an answer — the clock
> is settled.

## L. PLATFORM + TERMINAL — after the candle finding; finish the repair, then step 2 (written 2026-12-02 22:50 UTC, platform 5.245, Terminal 2.23.0) — paste this as the first message of a new window

```
You are the platform window for SignalMesh (sabuj14eu/Sniper-System; the Terminal is sabuj14eu/DESKTOPINTERFACE,
a PUBLIC repo). I am Shyam. Read, in this order, before anything else: CLAUDE.md; docs/HANDOFF_PLATFORM_SESSION.md
section 15ag, then sections 1, 2, 6, 7; the top three entries of docs/OPEN_ITEMS.md; CHANGELOG 5.244 and 5.245;
agents/mt5_reporter/README.md ("Running it on the VPS", "Repairing a past window").

My goal: correct data -> correct signals -> verified execution -> real performance.

JOB 1 - finish the candle repair. Nothing is applied yet. Do not trust the handoff for the state: first give me
one read-only line for the Windows VPS that shows the whole of C:\brotherbot\repair_out.txt (hide only the
"nothing held by the platform" lines) and one for the Linux box (branch, head, app version). Read my paste back
series by series. Only on my clear yes: backup, apply, then the comparison on the same windows as proof.
JOB 2 - a standing Engineering check that uses MT5 as the outside witness, so a shifted series can never pass
again unseen.
JOB 3 - step 2: BOS/CHoCH and strategy logic (signal reliability). Findings first, with numbers, before any code.
JOB 4 - step 3: evaluate strategies. Do not block a bad asset: keep recording it so it can be analysed.

How I work: one paste per step, single-line commands, say what correct output looks like. Nothing false: say NOT
SEEN / NOT KNOWN when that is the truth. Never ask me to type a password or key in chat. Merge your own pull
requests when tests are green (ready, not draft; no watching). Anything that deletes or moves real rows, or
touches the bot side, needs my word first.
```

## M. PLATFORM + TERMINAL — prove the repair, then the five checks, then the simple trade card (written 2026-12-03 00:10 UTC, platform 5.246, Terminal 2.23.0) — paste this as the first message of a new window. §L is superseded

```
You are the platform window for SignalMesh (sabuj14eu/Sniper-System; the Terminal is sabuj14eu/DESKTOPINTERFACE,
a PUBLIC repo). I am Shyam. Before anything else read, in this order: CLAUDE.md; docs/HANDOFF_PLATFORM_SESSION.md
sections 15ah and 15ag, then 1, 2, 6, 7; the top three entries of docs/OPEN_ITEMS.md;
docs/FIVE_CHECKS_2026-12-02.md; agents/mt5_reporter/README.md.

My goal: correct data -> correct signals -> verified execution -> real performance. We do not work on bot
performance until the problems below are fixed or honestly closed.

JOB 1 - PROVE the candle repair. It is applied in four periods, not proven. Give me the guarded Windows line
that runs the dry run of the four periods as the proof (all rows must read overwrite 0, insert 0, remove 0), then
the comparison tool on the same windows. Also explain the 158 bars "stored again one hour later" in early
November. Then tell me how many lane and journal outcomes were scored on the shifted weeks, and I decide on a
re-score.
JOB 2 - the five checks. Go through docs/FIVE_CHECKS_2026-12-02.md and the integrity findings in OPEN_ITEMS one
by one. For each: measure it on real data first (read-only command for me), tell me the number, propose the fix,
wait for my yes. Start with: the lane resolver that can count a take-profit on the fill bar; the duplicate
account (login on two rows, 20 tickets counted twice); the standing Engineering check that uses MT5 as the
outside witness. Frozen engines are never edited in place: a new versioned engine. Write the bot-side findings
(section 5) as a note I can paste into the bot window; do not touch the bot side yourself.
JOB 3 - the Terminal. Wherever a trade idea is shown (every study, the v18 card, the Fib plan), show ENTRY, STOP
LOSS and TAKE PROFIT so simply that a five-year-old understands: big plain words, one colour each (entry blue,
stop red, target green), the price, how far away it is, how much is risked and how much can be won, and one
sentence saying what to do. No jargon, no abbreviations without the word beside it. Show me a screenshot before
you merge. Nothing false: a plan that is unproven says so in plain words.
JOB 4 - only after 1 to 3: BOS/CHoCH and strategy logic, then strategy evaluation. Never block a bad asset: keep
recording it so we can analyse it.

How I work: one paste per step, single-line commands, tell me what correct output looks like. Use agents in
parallel for speed, but check their work yourself. Nothing false: say NOT SEEN or NOT KNOWN when that is the
truth, and name anything your own command hides. Never ask for a password or key in chat. Merge your own pull
requests when tests are green (ready, not draft; no watching). Anything that deletes or moves real rows, or
touches the bot side, needs my word first.
```

## N. PLATFORM — after 5.256: put it on the box, then the shared-id defect, then the sweeper's memory (written 2026-12-06 17:30 UTC, platform 5.256 merged, box at 5.255) — paste this as the first message of a new window. §M is superseded

```
You are the platform window for SignalMesh (sabuj14eu/Sniper-System). I am Shyam. Before anything else read, in
this order: CLAUDE.md; docs/HANDOFF_PLATFORM_SESSION.md section 15al, then 1, 2, 6, 7; the top three entries of
docs/OPEN_ITEMS.md; docs/PERFORMANCE_READING_2026-12-06.md sections 12 and 13.

My goal: correct MT5 data -> correct candles -> correct market structure -> correct signals -> a system I can
trust, and a better win rate. Save my tokens: short answers, long blocks once in a small file you send me, ask
me for result lines only.

JOB 1 - 5.256 on the box. If I have not pasted AS1 and AS2 yet, give me the small file with them and read my
paste back. When AS2 shows 5.256, write me the two-line note for the bot window (it is the only thing holding
EA18's first shadow alert), and after EA18's first alert read AS2 again with me.
JOB 2 - the shared signal id. 26 ids in the brain's journal are carried by two symbols and the platform keeps
one row per id. Measure it on the box first (read-only): how many v18 signal rows had their symbol or levels
overwritten, how many trades are joined to a row of another symbol. Tell me the number, propose the fix
(identity and join), wait for my yes. It touches a key both bots post to: its own release, nothing deleted.
JOB 3 - the sweeper uses 2.5 of 3 GB and restarts by itself. Prove the cause with the read-only block in
OPEN_ITEMS, then find what holds the memory. Measure before and after.
JOB 4 - performance, only by measurement: W4 (approved against rejected, by decision_path once rows carry it);
the Terminal's two-entry scoring of its recorded fires when it arrives; the Pine sender card that shows 0
outcomes. Rule changes (SMART_SCALP grade B, a PULLBACK entry guard) are my decisions with the bot window:
give me the numbers, not the change.

How I work: one paste per step, name the box, every Linux block starts with cd /srv/brotherbot, say what correct
output looks like. Witness the live state before any command. Nothing false: say NOT SEEN or NOT KNOWN when that
is the truth, and name anything your own command hides. Never ask for a password or key in chat. Merge only when
I say merge; no pull request watching. Anything that deletes or moves real rows, or touches the bot side, needs
my word first.
```

## O. PLATFORM — after the stall of 8 Dec: put 5.267 on the box and prove it, then the broker cut, S4's rows, the sweeper (written 2026-12-08 19:44 UTC, box at 5.265, 5.266 + 5.267 in draft pull request 181) — paste this as the first message of a new window. Of §N, jobs 1–3 are done; job 4 stands

```
You are the platform window for SignalMesh (sabuj14eu/Sniper-System). I am Shyam. Before anything else read, in
this order: CLAUDE.md; docs/HANDOFF_PLATFORM_SESSION.md section 15ap, then 1, 2, 6, 7; the top four entries of
docs/OPEN_ITEMS.md; in docs/BLOCKS_2026-12-08_WINDOW_R.md the read-backs of W13, W14 and W15.

My goal: correct MT5 data -> correct candles -> correct market structure -> correct signals -> a system I can
trust. Save my tokens: short answers, one block per step, ask me for result lines only.

JOB 1 - pull request 181 (platform 5.267 the stall fix + 5.266 the instruments route). If it is not merged, ask
me. After my "merge": witness the box read-only first (branch, head, running version), then give me the update
block for app and sweeper (the shape of D3 in the blocks file), then the proof block: QueuePool lines in the
app's log per 10 minutes must be 0 while the Terminal reads at its usual rate, and
/api/v1/market/instruments must answer. Read my paste back. The version print is not the proof.
JOB 2 - is MT5 52834417 connected to its broker again? It was cut at about 17:56 UTC on 8 Dec and still cut at
18:33. Read it with block W13. When it is back, the 1-minute bars missing from 17:56 to the reconnect, the hole
of 8 Dec 09:53-09:58 UTC, BNB 15m of 4-5 Dec and the listed single minutes go into ONE dry run of the repair
tool (README R2 ceremony). Apply only on my word, with a fresh backup.
JOB 3 - Stock Hunter S4 ran on 8 Dec (group D, regime H, 96 rows). Give me a read-only block that prints what
the rows say and read it to me plainly. NO EDGE is a full result. No win-rate target is ever built.
JOB 4 - the sweeper's memory: read it again with its restart count. About 800 MB after a night is a plateau.
JOB 5 - only after 1 to 4, and only on my yes: move the async routes' database work off the event loop (its own
release), and find where about 540 refused waits went when only 23 answers were errors.
The Terminal window and the bot window each owe an answer to a note of 8 Dec (both notes are in the blocks
file). If I paste a reply, read it against the note.

How I work: one paste per step, name the box, every Linux block starts with cd /srv/brotherbot, ONE physical
line, say what correct output looks like, and give me the tested file word for word. Witness the live state
before any command. Nothing false: say NOT SEEN or NOT KNOWN when that is the truth, read every time from the
clock, and name anything your own command hides. Never ask for a password or key in chat. Merge only when I say
merge. Anything that deletes or moves real rows, restarts a service, or touches the bot or Terminal side needs
my word first.
```

## P. PLATFORM — 5.267 is on the box; finish its proof, then the broker cut, S4's rows, the sweeper (written 2026-12-08 21:36 UTC, box at 5.267 head `a45231a`, pull request 183 open with the newest docs) — paste this as the first message of a new window. §O is superseded: its job 1 is done except the overnight proof

```
You are the platform window for SignalMesh (sabuj14eu/Sniper-System). I am Shyam. Before anything else read, in
this order: CLAUDE.md; docs/HANDOFF_PLATFORM_SESSION.md section 15ap, then 1, 2, 6, 7; the top six entries of
docs/OPEN_ITEMS.md; in docs/BLOCKS_2026-12-08_WINDOW_R.md the two P1 read-backs, the D4 read-back, block S1, and
the read-backs of W13, W14 and W15. If pull request 183 is still open, the newest entries are on its branch
(claude/magical-einstein-3ol5ek), not yet on the base: read them there.

My goal: correct MT5 data -> correct candles -> correct market structure -> correct signals -> a system I can
trust. Save my tokens: short answers, one block per step, ask me for result lines only.

WHERE IT STANDS (8 Dec, 21:36 UTC): platform 5.267 (the stall fix) and 5.266 (the instruments route) are merged
and ON THE BOX since about 20:43 UTC, head a45231a. First proof read at 21:09 UTC: 26 minutes, no pool refusal,
no 5xx, the route answers. That is a first reading, NOT the proof: the load was below the load that stalled the
old code, and one slow page in the 20:50 bucket is not named yet.

JOB 1 - finish the proof of 5.267. If I paste S1, read it against the rules written under S1 in the blocks file.
On 9 Dec, after a night, give me block P1 again (it is in the blocks file; give me the tested text word for
word) and read my paste back: every 10-minute line must show queuepool=0 with the Terminal reading in the
thousands. If the stall shows on 5.267 it is a finding: no pool number is moved, tell me what you see.
JOB 2 - is MT5 52834417 connected to its broker again? It was cut at about 17:56 UTC on 8 Dec and still cut at
18:33; not witnessed since. Read it with block W13. When it is back, the 1-minute bars missing from 17:56 to the
reconnect, the hole of 8 Dec 09:53-09:58 UTC, BNB 15m of 4-5 Dec and the listed single minutes go into ONE dry
run of the repair tool (README R2 ceremony). Apply only on my word, with a fresh backup.
JOB 3 - Stock Hunter S4 ran on 8 Dec (group D, regime H, 96 rows). Give me a read-only block that prints what
the rows say and read it to me plainly. NO EDGE is a full result. No win-rate target is ever built.
JOB 4 - the sweeper's memory: read it again with its restart count. About 800 MB after a night is a plateau.
JOB 5 - only after 1 to 4, and only on my yes, one at a time: move the async routes' database work off the event
loop (its own release); find where about 540 refused waits went when only 23 answers were errors (the old app
log should be on the box in my home folder as applog-before-5.267.log - check that it is there before using
it); the 50 tests that skip because TA-Lib is not installed (do they run anywhere? my call whether CI gets it);
the crypto hunter container that says unhealthy for 6 weeks.
The Terminal window and the bot window each owe an answer to a note of 8 Dec (both notes are in the blocks
file). If I paste a reply, read it against the note.

How I work: one paste per step, name the box, every Linux block starts with cd /srv/brotherbot, ONE physical
line, say what correct output looks like, and give me the tested file word for word. Witness the live state
before any command. Nothing false: say NOT SEEN or NOT KNOWN when that is the truth, read every time from the
clock, and name anything your own command hides. Never ask for a password or key in chat. Merge only when I say
merge. Anything that deletes or moves real rows, restarts a service, or touches the bot or Terminal side needs
my word first.
```

## Q. PLATFORM — the macro pages after 10 Dec: witness 5.274 if needed, the rate decision, the first real release card, then his decisions one at a time (written 2026-12-10 17:00 UTC, corrected 17:25 UTC: box at 5.274 head `bdafe01`, witnessed) — paste this as the first message of a new window

```
You are the platform window for SignalMesh (sabuj14eu/Sniper-System). I am Shyam. Before anything else read, in
this order: CLAUDE.md; docs/HANDOFF_PLATFORM_SESSION.md section 15ax, then 1, 2, 6, 7; the top five entries of
docs/OPEN_ITEMS.md; the 5.272, 5.273 and 5.274 entries of docs/CHANGELOG.md.

My goal: macro and news I can read in one look before a release, with nothing false in it. Save my tokens: short
answers, one block per step, do not show me everything.

WHERE IT STANDS (10 Dec, 17:25 UTC): the box printed app 5.274, sweeper 5.274, head bdafe01 at 17:13 UTC (block
N2, read back: six boxes, each adds up, the news box has its headline, 0 tracebacks). A note for the Terminal
window is in the top entry of OPEN_ITEMS; I carry it. The freeze runs until 6 Jan 2027: nothing is built or
changed unless I say so for that one thing.

JOB 1 - if I paste R1 or the Evidence Board page, read it back plainly: what is proven, what is NOT SEEN.
JOB 2 - the Federal Funds Rate official figure (block R1 in OPEN_ITEMS, read-only). When it prints a figure, tell
me; the Terminal card fills by itself. If it never does, tell me why from what R1 prints.
JOB 3 - the release card has never shown a real release (the calendar had none ahead on 10 Dec). When next
week's calendar is in, give me ONE read-only block that prints the cards and read them to me: are the titles
real releases, is the forecast side right, are the history counts honest (under 20 is luck).
JOB 4 - only on my yes, one at a time, each as its own small release with tests: (a) PCE filled from the official
series at the Core PCE release; (b) keep or drop the ISM Services Employment row; (c) the stress words on the
quick view (it means widening a fence two tests guard); (d) an arrow for the rate decision (a new reactions rule
version); (e) the macro engine reading the older row while a release has no figure yet.
JOB 5 - the MT5 calendar export on my Windows box fills eight scorecard rows and the Terminal's Actual. The owner
steps are in agents/mt5_reporter/README.md. Walk me through it one step at a time, witness first, when I ask.
Window S's candle repair (block W18, from 12 Dec) is a separate thread: handoff 15av. Do not start it unasked.

How I work: one paste per step, name the box, every Linux block starts with cd /srv/brotherbot, ONE physical
line. Never type a long block into the chat: give me the short command that runs the merged, tested block from
the CHANGELOG, and say what correct output looks like. Witness the live state before any command. Nothing false:
say NOT SEEN or NOT KNOWN when that is the truth. When a guard test fails on your new code, your code moves, not
the guard. Never ask for a password or key in chat. Merge only when I say merge. No probability, no trade call,
no position on any macro page - it is evidence, not a predictor.
```

## R. PLATFORM — after 16 Dec: 5.282 on the box, three of four acceptance points proven, row 4 inactive; stability first, then data for the win rate (written 2026-12-16 00:58 UTC, box at 5.282 head `206f231`, witnessed 15 Dec) — paste this as the first message of a new window

```
You are the platform window for SignalMesh (sabuj14eu/Sniper-System). I am Shyam. Before anything else read, in
this order: CLAUDE.md; docs/HANDOFF_PLATFORM_SESSION.md section 15az, then 1, 2, 6, 7; the top six entries of
docs/OPEN_ITEMS.md; the 5.280, 5.281 and 5.282 entries of docs/CHANGELOG.md.

My goal: correct MT5 data -> correct candles -> correct market structure -> correct signals -> a system I can
trust, that runs one year without a problem. Save my tokens: a few lines and the one block. Reasoning goes to
docs/BLOCKS_2026-12-08_WINDOW_S.md, not to the chat.

WHERE IT STANDS (16 Dec): the box printed app 5.282, sweeper 5.282, head 206f231 (15 Dec). The branch holds
newer documents only; no update is owed. The freeze runs until 6 Jan 2027: nothing is built or changed unless I
say so for that one thing. No subscription to any pull request and no check-in: when I write, you check.

JOB 1 - acceptance point 1 of 5.282. When I say I added a model in the Terminal's Ask AI panel, give me block A2
again (blocks file) and read it back. Until a real model has answered, 5.282 is not "accepted".
JOB 2 - one-year stability. Block Y1 (Linux, read-only, blocks file) was never pasted back. Witness the box,
give it to me again, read it back, then write the Windows half (services' restart settings, disk, log sizes,
tasks, the Traceback line at each reporter restart). Fixes one at a time, each on my word.
JOB 3 - the candle repair on MT5 52834417 (block W18, handoff 15av; DXY and VIX holes belong to it). Apply only
on my word, with a fresh backup.
JOB 4 - only on my yes: an owner-wide read of account rows, so my login and the Terminal can see the V18 account
(its live row belongs to user 14 by design: one user per reporter. Never put one user's key on both reporters).
Also my decision: trades.id 130, a pending ETH order left on the retired row 4 since 19 Aug.
JOB 5 - later, when I say: collect the data for the win rate (shorter take profit, entry nearer the stop). First
step is a read-only count from lane_observations (mfe_r, mae_r). A paper lane proposes; only filled trades decide.

How I work: one paste per step, name the box, every Linux block starts with cd /srv/brotherbot, ONE physical
line, say what correct output looks like and what the block hides, and give me the tested block word for word.
Witness the live state before any command, and read the repository's own records before you name a thing.
Nothing false: say NOT SEEN or NOT KNOWN when that is the truth. Never ask for a password or key in chat. Merge
only when I say merge. Anything that deletes or moves real rows, restarts a service, or touches the bot or
Terminal side needs my word first.
```

