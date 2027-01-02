# HANDOFF — the window of 1 to 2 Jan 2027 (Investment Plan: 5.321 to 5.324) and the job it hands on

Written 2027-01-02 10:16 UTC, a Saturday. Read first: `docs/START_HERE.md`, the first section of `docs/OPEN_ITEMS.md`,
`docs/TRADING_TERMINAL_GUARD.md`. Then this page. Every paste of this window is in
`docs/BLOCKS_2027-01-01_INVESTMENT_WINDOW.md`. A document says what was true when it was written: begin with the
read-only block S0 (`docs/START_HERE.md` section 6) and read the paste back.

## 0. Where it stands

- **Linux box `vmi3221804`: 5.324**, head `47ba61d`, branch `claude/quirky-davinci-8wvfxd` (block U35, his paste of
  2 Jan 2027 about 09:29 UTC: app and sweeper 5.324, Traceback 0 and 0, 40 of 40 packages equal).
- **Built in this window, each merged on his word and on the box:** the page `/investment` (5.321), the card of a saved
  plan to its owner's own Telegram (5.322), a card from default numbers and one message when a plan turns DUE, TARGET
  REACHED or PROVEN WRONG (5.323), one message when the price comes near a buying step while the plan still stands
  (5.324). All of it: `docs/INVESTMENT_PLAN.md`. It sends no order.
- **His click owed:** the login he saves plans with (user 4) had NO bot stored on 1 Jan (block T1). Until he saves one
  on `/telegram` and presses Send test message, every message of a plan is skipped. Never ask for the token in chat.
- **NOT SEEN:** a message of a plan in his Telegram; a run of the job in the sweeper's log; a row of kind NEAR.
- **Not GREEN at S0 of 2 Jan 09:11 UTC:** `candle_freshness` RED (eight symbols, cause NOT KNOWN), `mt5_outside_witness`
  RED (3 of 310 series), `shared_signal_ids` AMBER. The backup of 1 Jan: ok, with its off-server copy.
- **His rule until 6 Jan 2027:** no platform update except read-only blocks, a fix for a fault that stops the system,
  or a build he orders by name. The job below is a build he names; WHAT he orders is not known yet (section 1.3).

## 1. THE JOB FOR THE NEW WINDOW: the evidence pages and the trade

### 1.1 His words (2 Jan 2027, 10:13 UTC), word for word

```
Merge 257 and i have another problem need to develop system have 🧾
Evidence Board
🪪
Source Cards
🌡️
Stress Monitor
🌍
Macro & News
📰
News Evidence
📊
Positioning (COT)
🔮
Turning Point (test record)
🧭
Market Outlook
📒
Call Ledger
📜 but signalmash did not understand this record for trade so you can write for new window and also tell this fail and why 50 skiped?
```

The pages he names are the menu group EVIDENCE (`app/templates/dash/_base.html`, lines 54 to 65). The tenth, whose
icon he pasted without its name, is Live Journal. "signalmash" is read as SignalMesh; WHICH part of it he means (the
Trading Terminal's SignalMesh tab, or the platform's own plan) is NOT KNOWN: ask him.

### 1.2 What was read in the code (no box was read; no number was counted)

| Page | Route | Read model |
| --- | --- | --- |
| Evidence Board | `/evidence-board` | `services/evidence_board.py` |
| Source Cards | `/sources` | `services/source_cards.py` |
| Stress Monitor | `/stress` | `services/stress_monitor.py` |
| Macro & News | `/macro` | `routers/workspace.py`, `services/macro_engine.py`, `macro_scorecard.py` |
| News Evidence | `/news` | `routers/intel.py`, `services/news_facts.py` |
| Positioning (COT) | `/external` | `routers/intel.py`, `services/cot.py` |
| Turning Point (test record) | `/turning-points` | `services/turning_point_record.py` |
| Market Outlook | `/market-outlook` | `services/market_scenarios.py`, `services/outlook.py` |
| Call Ledger | `/analyst-ledger` | `services/analyst_ledger.py` |
| Live Journal | `/live/journal` | `routers/intel.py` |

- **His sentence is true, and it is so by design.** What says READY, WAIT or NO TRADE on the platform is
  `planner.build_plan`, alone (`services/decision_snapshot.py`: "the ONLY authority"). It starts from a confirmed
  signal of the brain and passes gates of freshness, bias, news risk from the economic calendar and "stop intact".
  The same file says: "history ... (evidence, NEVER a gate)".
- **BY READING THE IMPORTS, NOT PROVEN BY A RUN:** `evidence_board`, `source_cards`, `stress_monitor`,
  `turning_point_record`, `market_scenarios`, `analyst_ledger` and `cot` are imported by their own pages, by the API
  and, four of them, by the sweeper. Neither the planner, nor the decision snapshot, nor anything under
  `app/services/tt/` imports one of them. An import made inside a function somewhere else could have been missed.
- **The Trading Terminal's SignalMesh tab (5.318)** prints Asset Radar, Market Outlook and the Decision of the main
  Terminal for the chart's symbol, and links to News. It is a page script: display only. It reads none of the other pages.
- **No strategy is connected to an order.** `services/tt/algo.propose` is the gate a strategy's order must pass; no
  code calls it (`tests/test_tt_terminal_5306.py` fails when something does). Orders in the Trading Terminal are his
  own clicks, DEMO only.
- **What the pages say of themselves:** Evidence Board: "an evidence dashboard, not a trading predictor" (his approval
  of 6 Nov 2026). Turning Point: its offline test ended on 6 Nov 2026 with NO ROBUST EDGE. Source Cards: one card per
  trade source, its win rate beside its break-even. Call Ledger: outside analysts' calls, scored by candles.
- His earlier ask of 19 Dec, NOT BUILT (`docs/OPEN_ITEMS.md`, OPEN 6): "we have /sources card and terminal have all
  indicator so possible to see what is performance all those indicator." It is the same direction.

### 1.3 The one question to ask him first (what he orders is NOT KNOWN)

"Understand this record for trade" can mean four different builds. They differ in law and in risk:
1. **SHOW:** the evidence for the chart's symbol inside the Trading Terminal, beside the order ticket. Display only.
2. **ONE READING:** one line per asset made from these records by printed rules (with or against a BUY, and why), shown
   before he trades. Display only, and the line itself must be scored before anyone trusts it.
3. **A FILTER:** that reading may stop or allow a plan or an order. This is a gate: see 1.4.
4. **A STRATEGY:** the records propose orders through `algo.propose`. See 1.4.

### 1.4 The laws that bind this job (all in `CLAUDE.md`)

- **EVIDENCE AUTHORITY:** a record may PROPOSE a rule; only filled trades of the executor may justify one. Two
  independent populations agreeing is the standard. A split sample is a smaller sample: check n in each cell.
- **Evidence Law:** n under 20 is luck, about 100 to judge. "CANNOT SEPARATE" and "NO ROBUST EDGE" are answers.
- **FRESHNESS LAW:** stale or missing evidence is UNKNOWN, never a direction and never "low risk".
- **V7 SELF-DEPENDENCE PLAN** (`docs/V7_SELF_DEPENDENCE_PLAN.md`): Collect, Analyze, Train, Shadow, Controlled
  deployment; no phase skipped. Frozen engines never change in place: new behaviour is a NEW versioned engine.
- **No LLM in any decision path, ever.** A threshold is never moved as a side effect.
- **Iron Rule 1 and its one exception:** order code lives only in the Trading Terminal module, DEMO only. Read
  `docs/TRADING_TERMINAL_GUARD.md` FIRST. His direction to trade from SignalMesh on his REAL account and a menu of
  strategies each with its own Algo switch is NOT built and not allowed by `CLAUDE.md` yet.
- Findings first, then code. Anything of the bot side, and anything that deletes or moves real rows, needs his word.

### 1.5 The first steps

1. Block S0, word for word, and read the paste back.
2. Ask the question of 1.3 in one short message. Build nothing before his answer.
3. A READ-ONLY inventory block, tried on a stand-in first: for each of the ten pages, what it stores, how many records
   have a finished outcome, and how old the newest is. A page with under 20 finished records cannot be judged yet.
4. Then a design on one page for him, with what it is NOT, before any code.

## 2. Two facts about the test suite (he asked: "tell this fail and why 50 skiped"), and what was done the same day

Rewritten 2 Jan 2027 after his next word: "fix the two Saturday tests ... and installing the missing dependencies in
the test environment". Tests and checks only; no product code; nothing for the box. Details: `docs/CHANGELOG.md`, in
the entry of 5.324.

- **The two Saturday tests are fixed.** `tests/test_audit_se01_5240.py` made its bars at the real clock; on a Saturday
  the weekend rule (`terminal_v18._gap_ok`, used by `plan_validity.stop_check`) excused their hole and the plan read
  READY. The file now has one fixed weekday clock. The yearly market close was not the cause (the suite passed on
  Friday 1 Jan; the rule and `market_time` know no holiday).
- **The weekend rule is NOT changed** and is pinned as it is (`test_KNOWN_GAP_the_weekend_rule_as_it_is_today`): a hole
  that begins on a Saturday is excused at once, for every symbol; bars that stop on a Friday read as a hole for 24
  hours and as "the weekend" after them. Changing it is audit-area code: his word first.
- **The 50 skipped tests** (`tests/test_indicator_reference.py`, TA-Lib as a second witness; TA-Lib needs numpy) still
  say "skipped" in the whole suite, by design: that suite runs on the image's packages and nothing else
  (`tests/test_pinned_build_5312.py`). They now RUN in a check of their own, `reference`
  (`requirements-reference.lock`: numpy 2.6.0, TA-Lib 0.8.3): 81 passed, 0 skipped.

## 3. What this window leaves open

- His click on `/telegram` (section 0). After it, the button "Send the card" on the saved plan sends the card.
- Open on his word only: the page `/investment` for standard users; deeper stock and MetaTrader history (both read
  THIN); block D1, never pasted.
- NOT guarded, said in `docs/INVESTMENT_PLAN.md` sections 9 and 10: two sweepers on one database could both send.
