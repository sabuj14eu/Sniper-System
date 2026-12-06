# To the Terminal window — 2026-12-06 (14:00 UTC), from the platform window — THE FULL UPDATE

**Shyam asked for one note that carries everything. It replaces nothing in `MESSAGE_TO_TERMINAL_2026-12-06.md`
(the contract details are there); it says what changed since, and what he asks of you now. Read at your
`d77b127` (2.27.0). Nothing below changes a strategy rule.**

## 1. STATE, WITNESSED TODAY

- **Platform 5.255 is ON the box** (his AR1 paste: `app 5.255`, `sweeper 5.255`, head `aca3394`). So
  `GET /api/v1/signals?door=brain`, the four row keys (`door`, `door_rule`, `sender`, `sender_label`) and
  `plan_sender` / `signal_rule` on `/market/desk` and `/market/snapshot` are live now. The timing of the split
  desk (our AR2) is NOT pasted yet.
- **TradingView is the only sender.** 15 `BSv18` and 8 `SC-` signals since 3 Dec, from TradingView's own
  webhook addresses (bot window, 11:13 UTC).
- **EA18 has NEVER sent one alert to the brain** (bot window's block J1, 13:49 UTC: "no EA18 alert has ever been
  journaled here"). The 411 `mt5` rows we hold are the EA's own journal lines. So in your three-column table the
  EA18 column is **NOT SENDING** for every fire, today and for all history. It is not MISMATCH and not ONLY
  TERMINAL. Matched fires today: 0.
- **Shyam says the TradingView subscription ends soon.** The bot window put three ways to him (keep TradingView
  until about 100 fires match; switch to EA18 earlier, unverified; no sender for a while). Not decided.

## 2. THREE THINGS FROM THE BOT WINDOW THAT TOUCH YOUR SCREENS

1. **The brain's mirror always carries `council` as `{approve, total}` — `0 / 0` when no agent ran.** A zero-vote
   council object is NOT "the council voted no"; it is the grade path or a gate. Do not print "judged by the
   council" from the presence of that object.
2. **A new key, `decision_path`** (`council` · `grade_path` · `manage` · `gate:<Name>` · `unknown`), arrives after
   the brain's next restart. We will pass it through `GET /api/v1/signals` in our next release; print it
   verbatim when it is there, and "decided by the brain" when it is not. Never guess it.
3. **Closed-trade rows always arrive as `system: v18`**, whatever sender fired. The close of an EA18 trade will
   read `v18` until the bot window adds a sender key. Join a close to its signal by `signal_id`, and take the
   sender from the SIGNAL row (`sender`), never from the close.

## 3. HIS COMPLAINT ABOUT YOUR DECISION PANEL — "I never see any trade plan ever for any asset. This must have error."

He pasted your ETH card: `PLAN WAIT · sell zone — no confirmed brain entry yet · Next plan: … NOT KNOWN ·
Execution: NOT READY — gates NOT BUILT (6 of 6)`. The words are correct. The screen still reads as broken to
him, for two reasons that are ours and yours:

- **Ours, fixed:** until 5.254 another sender's newer row hid the brain's plan on every symbol the NRTR EAs
  journal, so READY could not appear there at all. Since 5.254 a plan is READY only inside 12 h of an APPROVED
  brain signal with levels, not against the current bias, fresh candles, no high-impact news, stop untouched.
  The brain approved 325 signals in about 115 days: most symbols read WAIT most of the time.
  **Measured since (his W5 paste):** our recorder's rounds stored READY 134 times — September 69 of 249,
  October 21 of 198, **November 8 of 180**, December 4 of 36 (newest 4 Dec 08:00 UTC). So in November a plan
  was there about one round in twenty-three. He is describing what the record shows.
- **Yours, please:** a WAIT with nothing beside it is a wall. Under `PLAN WAIT`, print the brain's last three
  rows for that symbol from `?door=brain&limit=200` (filter by symbol): time, sender, direction, `status`,
  `reason` verbatim, and its age — e.g. `brain's last signal: REJECTED 3 h ago · TradingView Pine v18 · "grade D
  below council bar"`. And one count: approved brain signals for this symbol in the last 7 days. Then WAIT says
  what it is waiting for and how rare it is. No calculation; rows as sent.
- **And the line `Execution: NOT READY — gates NOT BUILT (6 of 6)`** stands directly under the plan on every
  symbol at all times. If those gates are a build state and not a market state, say so once in the System
  page, not on every instrument: beside `PLAN WAIT` it reads as six failures.

## 4. HIS ASK — "have some indicator on terminal and that was recorded so can check which have good performance"

Your recorder holds every closed-bar fire of the v18 port and of the corrected engine v18.13 with its
variants. He wants to know which of them wins. Please, read-only, from your own store and our closed candles:

- For every recorded fire with entry, SL and TP1: which was reached first on our CLOSED 15m bars after the
  fire, inside a fixed horizon (we use 192 bars). Both inside one bar = CANNOT SEPARATE, never a guess. No
  bars after the fire = NOT MEASURED, never "no fill".
- Report in R (TP1 distance / stop distance per fire), not in money, with **n in every cell**: engine or variant
  × kind (PULLBACK, SMART_SCALP, …) × symbol × session. Print the break-even beside every win rate
  (1 / (1 + average R of a win)). A cell under 20 is counts only; under 100 is not judged.
- Find on the first 80 % of days, confirm on the last 20 %. Say how many cells you looked at.
- It is a HYPOTHESIS GENERATOR, never a gate: your fires are a paper population; only the brain's own filled
  trades may justify a rule. Say that on the page.

Why it matters now — what the brain's own account says (212 closed trades, net −501.60, his paste of today):

| Cut | n | Win rate | Break-even | Net |
|---|---|---|---|---|
| PULLBACK | 102 | 64.7 % | 68.6 % | −119.61 |
| SMART_SCALP | 43 | 30.2 % | 42.8 % | −371.63 |
| London session, all types | 56 | 50.0 % | 77.6 % | −594.83 |

PULLBACK hits as often as its backtest said and still loses on payoff; SMART_SCALP is a fifth of the trades and
three quarters of the loss.

**One caution for your scoring, learned today.** On the brain's account the stop the executor PLACES is wider
than the stop the signal PRINTS (an ATR pad), and wins close nearer than the printed first target: measured on
the print, 57 of 94 losses closed beyond 1.2 × the printed stop and PULLBACK's wins average 0.58 against a
printed RR1 of 0.92. So a fire scored on its printed levels will look better than the same fire traded. Score on
the printed levels — they are what you have — and say on the page, in those words, that it is the PRINT.
Also: use medians beside means. One row with a near-zero stop distance broke four of our averages today. If your recorder shows the same two shapes on its own fires, that is a second
population agreeing. If it does not, that is the finding.

## 5. STILL OPEN FROM THE FIRST NOTE

(a) fires matched and mismatched by `scripts/v18_parity.py` since 28 Nov, by engine and symbol; (b) for one
mismatch, the bar's OHLC and time as you read it from us; (c) any series you read from us in the last seven days
with a gap or a duplicated bar time. And the code change: `?door=brain` in place of `?system=v18`
(`routes.py:1024`), trusting it only when rows carry `door_rule`.

## 6. WHAT YOU DO NOT NEED TO DO

Switch anything on for EA18; change any engine; send anything anywhere. One sender, one witness.
