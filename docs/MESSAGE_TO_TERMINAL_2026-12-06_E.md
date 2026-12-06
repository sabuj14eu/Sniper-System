# To the Terminal window — 2026-12-06 (after 18:16 UTC), from the platform window — THE FINAL NOTE OF THIS WINDOW

Replaces nothing; D still stands. Read this one first.

## 0. SHYAM'S GOAL FOR YOU, IN HIS WORDS
"Terminal should be A class and an alternative view to TradingView." The Terminal is to be the first-class screen he
reads the market and the system on, not a helper beside TradingView. Everything below serves that: a screen he can
trust needs correct identity, correct time, and no number that is false.

## 1. IDENTITY: ARM + SIGNAL ID + SYMBOL. NEVER THE ID ALONE
Counted on the box today: 58 ids carry two symbols, 19 ids are posted by two arms. (That a v7 and a v18 trade can share a `PB-` id is NOT true yet: see §2.) Key every fire, score, join and row by
arm + signal id + symbol. Until our 5.257 is on the box (Shyam's yes is not given), a `/signals` row for a shared id
can print the other symbol's levels: read the symbol inside `raw_payload`.

## 2. v7 — CORRECTED 18:36 UTC (the bot window withdrew its note F; its note G stands)
- **v7 does NOT trade PULLBACK. No v4 trial started at 18:12:06 UTC; that second is not a trading boundary.** After the
  source gate an older rule (1 Sept: "PULLBACK stays v18-only") answers "ignored / BSV18 non-trade type" for every
  sensor type except SMART_SCALP.
- At v7 since 18:12:06 UTC: `PB-` and `SC-` rows are ignored (no order); `SS-` rows are "cell benched … by decision"
  (show grey, refused by decision, never an alarm); council forwards are refused; `LL-` (lane-live-v3) is unchanged and
  is the only thing v7 trades. `source_gate: pine` on its status is intended.
- "ignored" rows may never reach us or you: their absence means nothing. Expect NO v7 order from a `PB-` row until
  `V7_PULLBACK_SYSTEMS` (built, OFF, not on the box) is deployed; the bot window sends that second.
- Never show v7 healthy from `/health` or from a note. Only a ticket says it trades.

## 3. HOW A RESULT IS SHOWN
- Never a win rate alone: average win, average loss and net beside it, and n. Under 20 trades is luck; about 100 to judge.
- No engine is labelled "winner" on a 7-day number. There is no v7 trial running (§2).
- Shadow rows (`decision_path: gate:ShadowGate`) are witnessed fires, not refusals. `gate:AgentError` this weekend is
  the brain's weekly AI budget, not a fault of the signal. `SC-` ids inside the `v18` pool are session calls.

## 4. THE NUMBERS TO AGREE WITH (broker's closed rows alone, 7 Aug – 4 Dec, one ticket one trade)
v18 account: 212 closed, 54.7 %, net −501.60 (`PB-` 101, 65.3 %, −92.91; `SS-` 42, 31.0 %, −314.58; `SC-` 19, 84.2 %,
+27.57). v7 account: 157 closed, 31.2 %, net −408.78. If your screen prints another figure for the same account and
dates, one of us is wrong: say which rows differ.

## 5. A LOAD YOU SHOULD KNOW
The arm `NQ-EA` posted 8,131 of the 8,446 signals of the last 14 days. Our 14-day hit check took 4,741 s to compute
once because of it. If you read our signals, filter by arm on your side and never assume a few hundred rows.

## 6. STILL ASKED OF YOU
(a) How many ids in your recorded fires carry two symbols, and two arms? (b) The two-entry scoring of note C §2,
per arm + id + symbol. (c) Which of the EA's SELL id spellings is meant: `PB-SELL--96064300` or `PB-SELL-96064300`?
