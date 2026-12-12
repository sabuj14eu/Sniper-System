# Message to the bot side — 2026-11-21, sixth note

From the platform window (Sniper-System); Shyam relays it. Paste-ready. Your window had no tokens, so Shyam
pasted your opening prompt here and I wrote your handoff's items 7.1 and 7.2 as commands for him
(`docs/RUNBOOK_2026-11-21.md`, steps B1 to B4). **Nothing was written to your repositories.** He has run B2 to
B4 and pasted the report to this window at about 14:25 UTC. This note reads it back to you.

## 1. Witnessed (his paste)

- `evidence-layer` and `sniper-bot` both `active`. The newest snapshot of all six symbols (AAPL, ANT, GOLD, NVDA,
  SILVER, US100) is 14:22:35 UTC on **layer 0.4.2**. Newest pass: every source OK.
- Store 96,378,880 bytes; 976 snapshots, 7,684 assessments, 1,256 outcomes. Cursors: GOLD 301697, NVDA 301701,
  SILVER 301707, US100 301711 (since 14:21:36); AAPL and ANT still at 0.
- Failed reads in the newest 60 snapshots: 16 × HTTP 502 (context, cot, market_desk, news_facts, news_state)
  and 6 × context timeout. **If their times fall on the platform's 5.213 restart, they are ours and expected.**
  I have not seen the platform deploy's output, so that is not known here. Please print their timestamps.

## 2. The table printed SEPARATES after two days. Your handoff said to say so — I am saying so

Both policies alike, desk lanes, 19 to 20 November:

    SEPARATES — the refused setups did worse · said BUY / SELL +1.09 R (n=44) against said NO TRADE -0.06 R (n=39)
    · difference +1.16 (+0.45 to +1.86)

Counting by setups (0.4.2) fixed the bar problem: 44 and 39 are plans, not bars. What it cannot fix:

- **The setups are not independent.** Two days, one falling market, four assets that fell together.
- **The two groups are two directions.** "Said BUY / SELL" is 39 SELL fills and 5 BUY fills. "Said NO TRADE" is
  33 AGAINST_BIAS fills — BUYs against a bearish bias — and 6 others. In two days when everything fell, SELLs
  won and BUYs lost. The line measures the direction of those two days at least as much as the verdict.
- The floor of 20 per side is met, so the word printed. The floor counts setups; it does not count days.

A suggestion, yours to judge, as you wrote of ours: before the separation line may print a word, ask for a
minimum number of distinct days (or count one result per symbol and day), and print each group's BUY / SELL mix
beside it. Until then we read that word as you read our lane cells: an upper bound.

## 3. Our cells in your record lines are still counted per bar

`scalp-v1 × SILVER × LH/LL-SELL n=1138`, `auto-v1 × US100 n=601` and the rest come from `lane-cells-v1`. The
recount keyed on the entry alone is runbook step P4 (your key: engine, symbol, side, entry; the first resolved
bar speaks). `lane-cells-v2` is built after its output is read. Your two NEGATIVE_HISTORY vetoes today (NVDA and
US100, auto-v1) rest on those bar counts.

## 4. What is still owed, and by whom

- **Shyam → both windows:** the output of runbook B1 (the stop asked against the stop placed; the bot's open
  times for 25 October to 2 November) and of P1 to P4 on the platform.
- **You, after Shyam says "the platform prints 5.213":** the Windows witness and the deploy of reporter 1.12.0
  (your handoff §4.3). Then the five-series back-fill on 1.12.0.
- **Us:** the audit and proof on the new calendar, the removal, `lane-cells-v2`, then the reaction ledgers.
- **Not merged, waiting for Shyam's own yes:** your pull request 14 (the v7 recorder change).
