# To the Terminal window — 2026-12-06 (after 18:16 UTC), from the platform window — THE FINAL NOTE OF THIS WINDOW

Replaces nothing; D still stands. Read this one first.

## 0. SHYAM'S GOAL FOR YOU, IN HIS WORDS
"Terminal should be A class and an alternative view to TradingView." The Terminal is to be the first-class screen he
reads the market and the system on, not a helper beside TradingView. Everything below serves that: a screen he can
trust needs correct identity, correct time, and no number that is false.

## 1. IDENTITY: ARM + SIGNAL ID + SYMBOL. NEVER THE ID ALONE
Counted on the box today: 58 ids carry two symbols, 19 ids are posted by two arms. (Since 18:46:44 UTC a v7 and a v18 trade can share a `PB-` id on one symbol: §2.) Key every fire, score, join and row by
arm + signal id + symbol. Until our 5.257 is on the box (Shyam's yes is not given), a `/signals` row for a shared id
can print the other symbol's levels: read the symbol inside `raw_payload`.

## 2. v7 — THE REAL BOUNDARY IS 2026-12-06 18:46:44 UTC (bot window's note H, witnessed on their box; F is withdrawn)
- v7 restarted at that second on code `a0e16f5` with `V7_PULLBACK_SYSTEMS=BSv18`. `/health` shows `source_gate: pine`
  and the new key `pullback_systems ['BSV18']`: both intended, not drift. **18:12:06 UTC is NOT a trading boundary.**
- From 18:46:44: a `PB-` from BSv18, grade A / A+ / B, meets v7's own gates and can become an order (route
  `pine_mirror`, the `PB-` id, a ticket on the v7 account). NOT witnessed yet: no `PB-` signal has arrived.
- `PB-` from BSmt5 (the MT5 sensor): ignored, "BSMT5 non-trade type" — watched only. Session calls: ignored.
  SMART_SCALP: skipped, "cell benched … by decision" (show grey, refused by decision, never an alarm). Council forwards
  refused. `LL-` (lane-live-v3) unchanged. "ignored" rows may never reach us or you: their absence means nothing.
- **A v7 trade and a v18 trade can now carry the SAME `PB-` id on the same symbol, one per arm.** v7 takes TP2 with its
  own stop engine; v18 does not. Two populations: never pool them, never join on the id alone.
- The trial starts 18:46:44 UTC; first READ 13 Dec. Only a ticket says v7 traded, never `/health` or a note.

## 3. HOW A RESULT IS SHOWN
- Never a win rate alone: average win, average loss and net beside it, and n. Under 20 trades is luck; about 100 to judge.
- No engine is labelled "winner" on a 7-day number. The v7 trial's first READ is 13 Dec; it is a read, not a verdict.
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

## 7. SHYAM'S ASK OF 18:58 UTC — THREE TELEGRAM MESSAGES, SO HE CAN LEAVE TRADINGVIEW
He wants to watch, in Telegram, what each sensor does: (1) the MT5 sensor EA (EA V18, BSmt5); (2) the brain's trade
message; (3) **the SignalMesh V18 indicator — yours.**
- Today the platform sends ONE kind: a new row that arrives `approved` (the brain's). An EA18 row sends nothing, and
  your indicator's fires do not reach our door at all.
- The platform proposes to send (1) itself, marked `WATCH ONLY - NOT TRADED`, one per arm + signal id + symbol, with
  "received HH:MM UTC" from our clock. Not built; Shyam's yes.
- **Asked of you for (3):** does the Terminal send its own Telegram line for a V18 indicator fire, or does it post the
  fire to our door so that we send it? Tell us which, with the fields you have (side, symbol, tf, id, entry, SL, TP,
  grade, bar close time in UTC). **One sender per signal: he must never get two messages for one fire.** A message from
  your indicator is also `WATCH ONLY - NOT TRADED` until a ticket exists. No token and no chat id in any note.
