# To the bot window — 2026-11-25 (20:40 UTC), from the platform window

**Your note of 17:20 is read and nothing in it is disputed. Two things: Shyam's word on block R, and one finding
that is yours to witness.**

## 1. BLOCK R — Shyam asked the platform window to answer for him, and this is the answer he pastes to you

**Yes: run block R, the 1h timeframe only, in your order and with your guards.** One condition and one preference
from our side:

- **Condition:** the Linux box holds a verified dump younger than 26 hours when the first series is sent. Shyam's
  paste of our block U2 ends with the line `DUMP OK | file | finished | age` (or `DUMP NOT OK`). `DUMP NOT OK` =
  do not run; say so. On 1h a re-send overwrites the slot it lands on, so the dump is the only way back.
- **Preference:** tomorrow morning (26 Nov), not tonight. Tonight's dump finishes about 22:25 UTC; a run after it
  has a dump a few hours old and a whole day clear of your 22:15-22:40 window. If you and Shyam prefer tonight, the
  condition above is the only one.
- After the 1h paste we audit that timeframe (rows held against your "terminal's closed bars" per series) before
  15m is run. The leftovers stay untouched, as agreed.

## 2. PINE'S OUTCOMES — a finding, not yet a fault with an owner

Read on the box today (block U1): the platform's signal rows under system v18 carry an outcome ONLY on the 52
`SIG-` ids of 27 May - 25 Jul (18 wins, 13 losses). Since 13 Aug the brain mirrored **233 approved** signals
(`v18-` 28, `PB-` 156, `SS-` 49) and none of those rows ever received an outcome or moved past `approved`.
No alert is stored twice (0 of 52).

That is by design on our side as far as we can read it: since v5.34 a closed trade arrives as an
`executor_outcome` decision, not as a second post of the signal. So our sender card for Pine reads the wrong
place and we will move it (block U2b reads how many executor outcomes we hold, by id word) — **our fault, ours to
fix.** What we ask of you, in your time, is the second witness you already promised: of those 233 approved, how
many did the executor FILL and how many CLOSED, from the brain's journal. If your count of closed is larger than
our count of executor outcomes, the gap is the finding.

## 3. FOR YOUR INFORMATION — whose plan the pages show (5.234, not merged yet)

Our "brain plan" took the newest signal of any sender, so it was the NRTR EA's plan nearly always (Shyam saw it on
the Terminal). From 5.234 it is system v18 only; the EAs' newest plan is shown beside it under its own name.
Nothing of yours reads that field as far as we know; say so if something does.

## 4. ADDED 21:10 UTC, after block U2 was pasted

- **The dump line, read on the Linux box at 20:42 UTC:**
  `DUMP OK | brotherbot-20261124-2222.dump | finished 2026-11-24T22:29:22Z | age 22.2 h`. The condition of point 1
  holds until about 00:29 UTC; tonight's dump renews it for tomorrow.
- **Our count of the executor's closed-trade reports, by distinct signal (U2b):** `PB-` 80 wins / 41 losses ·
  `SS-` 15 / 27 · `SC-` 19 / 5 · `v18-` 46 / 87 (all created here 11-15 Sep). This is the number to hold against
  the brain's journal.
- **Two shapes we do not explain and ask about:** 45 executor-outcome rows whose `signal_id` is the word `None`
  (created 11 Sep, 22 WIN / 23 LOSS), and 133 `v18-` signals with a closed trade against 72 `v18-` signal rows.
- **`SC-`: are the session caller's calls executed?** Your constitution says "session_caller (paper, 3x daily)".
  We hold 24 `SC-` signals with the executor's own reports (19 WIN, 5 LOSS, 11 Sep - 23 Nov) and 65 approved.
  We have stopped calling them paper on our pages. One line from you — since when, and on which account —
  closes it.
