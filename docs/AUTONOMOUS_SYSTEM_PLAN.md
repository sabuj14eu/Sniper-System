# THE AUTONOMOUS SYSTEM — the plan, in the order it is built

Written 2 Jan 2027 by the platform window, on Shyam's words of that day. A window that continues this work reads
this page after `docs/START_HERE.md` and does the NEXT step that is not marked BUILT. It does not ask him to
explain the goal again: the goal is section 1.

## 1. What he asked for, in his words

"I want SignalMesh to become a fully autonomous market intelligence, validation and trading decision system. I do
not want to repeatedly request code modifications for individual features … automatic validation, automatic
strategy selection, automatic risk assessment and automatic trading eligibility. Do not simply build another
dashboard." Three questions: WHY the market moves, WHERE the money goes, WHAT price is doing. "Fundamental evidence
alone must NEVER trigger an order. Price confirmation is mandatory." Stages: under 20 observations INSUFFICIENT
EVIDENCE, trading prohibited; 20 to 99 PROVISIONAL; 100 or more a REVIEW that needs positive expectancy, acceptable
drawdown, statistical confidence and out-of-sample validation. "20 successful observations are not automatically
permission to trade." Risk: 0.5 % of equity a trade, two trades a day, no trade without a stop, never a larger size
to recover a loss. "It must automatically suspend a strategy when its validation or risk conditions deteriorate. It
must never silently resume." Execution: demo, "only within the authorized trading environment".

Asked what the window thought, it answered with the order below; he wrote: "What you think better for signalmash do
that please". That sentence is the order for steps 1 to 3. It is NOT the word for step 4 (see there).

## 2. What was said to him first, and stays true

- No rule here can read a speech or a war into BUY or SELL, and CLAUDE.md forbids an LLM in the decision path. News
  and speeches are a STAND-ASIDE window (no new trade around them), never a direction.
- Several flow sources have no free official feed (Bitcoin and Ethereum ETF flows, whale transactions, exchange
  flows, liquidation history, OPEC+). Each needs a paid feed or scraping: his decision, one by one.
- Flows have no history here. They cannot be replayed, so they cannot make a strategy pass for months.
- Many strategies times many assets means some pass by luck. Every board prints how many would.
- The earlier studies here found 0 robust strategies (P1, P1c; P1d negative). "WAIT" for months is a possible
  honest answer of the whole system, and it is a successful one (CLAUDE.md, QUANT LAB LAW).

## 3. The steps

**STEP 1 — the validation engine, in shadow. BUILT in 5.326, its cost corrected in 5.327 (rule `proving-v2`;
`app/services/proving.py`, page `/proving`).**
Every strategy on every asset gets a state from its own stored record, by printed rules, once an hour: his three
stages, a review of six rules at 100, automatic suspension, recovery only by rule, every change written down. It
reads the paper lanes by plans. A new record is one function in `proving.SOURCES`. No unit is eligible to trade:
paper lanes are never a gate authority (CLAUDE.md, EVIDENCE AUTHORITY). Before it, 5.325 built the reading of each
asset and its own record (`docs/ASSET_READING.md`).
Exit gate: it runs on the box for a week with no fault, and its counts are read with him.

**STEP 2 — what price is doing, and the money that can be measured. NOT BUILT.**
(a) A price engine on closed 15M, 1H, 4H and daily bars, as NEW versioned engines beside the frozen ones: structure
(HH/HL, LH/LL), break of structure, change of character, sweep of a prior high or low, fair value gap, session
high and low, ATR. Each engine writes its candidates with entry, stop and targets to the tape the lanes already
keep, so step 1 judges it with no change. Each is ALSO replayed on stored bars through `services/backtest.py` and
`services/factory.py` (entries at the next open, the newest 20 % spent once) before its forward record counts.
(a2) The v2 lane engines as a SOURCE of their own in `proving.SOURCES`: their results are in `outcome_v2` /
`outcome_r_v2` (lane-resolve-v2), and the setting that records them is off by default. Whether they record on the
box: block U38 prints it.
(b) The free flow sources, as stored, dated series with their own freshness: funding and open interest (Binance
public), gold and silver ETF holdings (the issuers' own files), COT (here already). Context first; a filter only
after (c).
(c) FILTERS: the asset reading, the macro word, a flow series, the news window. A filter is kept only if the
record WITH it beats the record WITHOUT it out of sample; otherwise the system drops it by itself and says so.
Exit gate: at least one engine has a replay report and 100 forward plans, or the answer is NO ROBUST STRATEGY.

**STEP 3 — the decision and the risk, still in shadow. NOT BUILT.**
For each unit that PASSED: BUY, SELL or WAIT with entry, stop, TP1, TP2, R:R and size at 0.5 % of equity; at most
two a day; existing exposure and correlation with open positions; no stop, no trade; size never raised after a
loss. Every decision is recorded with its reasons and its outcome, as if it had been sent. Nothing is sent.
Exit gate: 100 recorded decisions whose shadow result agrees with the record that made the unit pass.

**STEP 4 — demo execution. NOT BUILT, and NOT ALLOWED YET. It needs his word on each of these:**
1. a change of CLAUDE.md: today no strategy is connected to the Trading Terminal's order gate, and a Model Lab
   artifact may never reach an executor;
2. a demo account of its own: v7 (52834417) and v18 (52901228) already trade the two demo accounts, and a third
   trader there would mix three records;
3. rows R6 and R7 of `docs/TRADING_TERMINAL_ACCEPTANCE.md` passed on a real MetaTrader;
4. a second population: the unit's own demo fills must agree with its paper record before it counts as proven.
It goes through `tt/algo.propose` and the Terminal's risk engine, behind a new switch that is OFF in a new
database. Real money is not part of this plan.

## 4. The numbers that are his to change (each change is a new rule name, never an edit)

| number | value | where |
|---|---|---|
| stages | 20 and 100 scored observations | `proving.N_PROVISIONAL`, `N_REVIEW` |
| the part that chooses / the part that confirms | oldest 80 % / newest 20 %, at least 20 | `SEARCH_SHARE`, `TAIL_MIN` |
| cost | the bar's spread in MT5 points x the point size, over the stop; 0 points or unknown = NOT KNOWN; commission is not in the data | `proving.paper_lane_series` |
| confidence | the whole 90 % interval of the net expectancy above zero | `verdict.evidence_verdict_v2` |
| worst fall | 20R inside the newest 200 plans (10 % of an account at 0.5 % a trade). HIS DECISION OWED: it fails every lane that wins about 28 % at 3R, by variance alone (U37 paste: 30R to 55R) | `MAX_DD_R`, `DD_WINDOW` |
| days | plans born on at least 20 different days | `DAYS_FLOOR` |
| a live record | newest result at most 14 days old | `STALE_DAYS` |
| suspension window / recovery | last 30 plans NEGATIVE / 20 new plans, net above zero, review passed again | `RECENT_N`, `RECOVER_N` |
| risk a trade / trades a day | 0.5 % / 2 (step 3) | not built |

## 5. What stays as it is

Every law of CLAUDE.md. The frozen engines. The six boxes of `market-intel-v1` and its five categories. The lanes,
the desk, v7, the brain and the Terminal are not changed by steps 1 to 3: the new parts READ their tapes and write
their own tables.
