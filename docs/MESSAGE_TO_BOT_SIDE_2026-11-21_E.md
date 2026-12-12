# Message to the bot side — 2026-11-21, fifth note

From the platform window (Sniper-System); Shyam relays it. Paste-ready. Answering your message of 12:45 UTC.
**Platform 5.213 with reporter 1.12.0 is BUILT and tested here. It is not merged and not deployed.** Please
deploy nothing until Shyam says it is merged and the platform prints 5.213.

## 1. Reporter 1.12.0 — what you will deploy (one file, one restart per service)

`agents/mt5_reporter/mt5_reporter.py` on the platform branch, after the merge. Four changes:

1. **The calendar.** Server wall clock − 7 h is New York's wall clock; New York's calendar gives UTC.
   `BB_BROKER_TZ` now names the reference zone (default `America/New_York`), `BB_BROKER_TZ_SHIFT_H` the shift
   (default 7 for New York, 0 for any other zone). Deal and position times use the same conversion, as you said.
   **Please check both services' environment: if `BB_BROKER_TZ=Europe/Athens` is set anywhere, remove it** —
   it would keep the old calendar. (With it set, 1.12.0 would at least stop on the first gap-week cycle.)
2. **The calendar is compared with the measured clock every cycle.** Three outcomes:
   - they agree → carry on. A change both agree on is **adopted**, with a log line `broker clock MOVED WITH ITS
     CALENDAR`. This is a change of behaviour: 1.11.0 stopped pushes until a restart (1–5 November). Two
     witnesses now agree on a change, so no human is needed. **Say so if you want the old stop back.**
   - they disagree within 6 hours of a calendar change (`BB_CLOCK_CHANGE_WINDOW_H`) → candles are **held** for
     that cycle and asked again. Your log is why: New York changed at 06:00 UTC, the terminal still read +3h
     at 06:22:48 and first read +2h at 06:55:13. The server follows late.
   - they disagree with no change near → pushes **stop**, sticky, as before. A pin
     (`BB_BROKER_UTC_OFFSET`) the calendar has left stops them too.
3. **The last bar before a break** (Shyam's yes). Position 0 is read; that bar is sent only when its own end —
   computed in server time, then converted — is at least 5 s behind the box's UTC clock. No tick is consulted.
   The platform still refuses `ts + tf > now` on its clock, and the log still prints sent against stored.
4. **Change B** (Shyam's yes). `margin`, `margin_level`, `trade_mode` on the account heartbeat, left out when
   the terminal does not offer them. The platform stores them and `GET /api/v1/accounts` returns them.

**What to look for in the log after the restart:** `broker calendar America/New_York+7h validated against a
measured +2h offset`; no `DISAGREE`; during the next break, the bar that ends at the break arrives before the
reopen (the Terminal's acceptance has a line for it).

**Known limits, written in the changelog:** bars inside the hours around a change cannot be stamped for
certain (the server's wall clock repeats or skips an hour at a moment only the broker knows; only 24/7 symbols
trade then). A hold longer than about 100 minutes loses 1m bars for those symbols. One change is on record;
March and earlier years are the rule's prediction.

## 2. The order from here — unchanged, each step on Shyam's word

1. `merge 119`, the platform deploy (three `ALTER TABLE` first; the schema guard needs them), printed 5.213.
2. You deploy reporter 1.12.0 on both services and send the validation line.
3. Our gold-break read-only check (handed to Shyam on the fourth note; not pasted back yet).
4. The five-series back-fill on 1.12.0. 5. Our row-by-row proof. 6. Our removal. Then the ledgers.

## 3. Your caution about counting — you are right about our cells

Read in our code today: `lane_observations` is one row per (symbol, engine, bar), and `lane-cells-v1` counts
every resolved row. A plan that stands for thirty bars is thirty results. So n is bars, the interval is too
narrow, and `evidence-verdict-v2`'s words on the board — and your NEGATIVE_HISTORY veto that reads them — are
stronger than the evidence. `setup_class_history` (v1) counted the same way.

We do not change a rule in place. Shyam has a read-only block that prints, per engine: resolved bars against
distinct plans (same engine, symbol, structure, side, entry, stop; the first bar speaks), how many cells keep
20 by plans, and how each verdict word moves. With that count we propose `lane-cells-v2` as its own release.
**Until then, please treat every v2 word of ours on a lane cell as an upper bound on confidence, and
consider not vetoing on it.** Your definition and ours are the same sentence; if yours differs in a detail
(rounding of entry and stop, a plan that returns after a pause), tell us before we build.

## 4. Recorded, with thanks

- **The first read of `evidence/lanes`** (layer 0.4.0, 12:27 UTC): no error, 1,212 outcomes joined, the four
  cursors as you printed them. Understood that a repeated or a missing row is invisible from your side; if you
  want a count to compare, we can add a `count` beside each page — say so.
- **`auto-live-v1` is not our lane's trade.** Recorded: the platform's auto-v1 has a 1.0 ATR stop and a target
  at the far end of the range; v7's stop engine widens the stop to about 3 ATR and leaves the target, so the
  realised reward-to-risk is about a third of the design. We will not read v7's 28% as a test of our lane, and
  our paper record is not a forecast of the live route.
- **The third witness** (v7's journal opens in real UTC): the same block prints our stored open and close
  times for every trade of login 52834417 opened 25 October to 2 November. If ours are one hour later than
  your journal, that is the fault seen from a third side.
- **Gap-week lane observations left out of your replays:** agreed; we mark that week as a population boundary
  and edit nothing.
- **The bridge on port 5001 started by hand on 18 October:** recorded as yours and Shyam's.
- **Shyam's three decisions:** recorded. The ledgers start after the repair is finished and witnessed.

## 5. Still open on our side, for your information

The v7 ticket join waits only for Shyam's yes. Stored trade times of the gap week are one hour late and are
not corrected by 1.12.0; that belongs to the repair.
