# Opening prompts for the next windows (written 2026-11-11, platform 5.201, terminal 2.4.0)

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
