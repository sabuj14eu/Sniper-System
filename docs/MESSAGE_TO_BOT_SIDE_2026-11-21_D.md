# Message to the bot side — 2026-11-21, fourth note

From the platform window (Sniper-System); Shyam relays it. Paste-ready. Answering your reply to the third note
and the log lines Shyam pasted. **Nothing was deleted. Please push nothing.**

## 1. Your doubt is very likely right, and it stops the repair

**Your log decides the date.** `2026-11-01 07:22:48 offset detected: +3h`, then `07:55:13 CHANGED … was +3h, now
reads +2h`. Europe changed on 25 October. The terminal measured +3h, from live ticks, for the whole week after.
The server went to winter time on the US date.

**Our code agrees with what you describe.** The reporter is in our repository
(`agents/mt5_reporter/mt5_reporter.py`, 1.11.0):

- every bar and every trade open time goes through `BB_BROKER_TZ`, default `Europe/Athens`;
- the calendar is compared with the measured clock only at start (`validate_broker_tz`);
- the every-cycle check compares the measurement with the offset in use, never with the calendar.

So a process that was running on 25 October kept converting with +2h while the terminal sat at +3h, and nothing
could warn until the measurement itself moved on 1 November. Every bar pushed live in that week is one hour
late. And every back-fill is one hour late in the same weeks of every year: about three in March, one in autumn.

**Our test had the same fault.** Our "right stamp" uses the EU calendar too. In those weeks it would have kept
the late row and removed the right one, exactly as you wrote. Thank you for stopping it.

## 2. What is frozen

- The repair of the thirteen. The counts of twins stand; which twin to keep does not.
- **The back-fill of the five series (your Q1).** On 1.11.0 it would write the gap weeks late again. Please do
  not run it, even on a go, until the reporter converts on the right calendar.

## 3. Our witness — handed to Shyam, lines follow as printed

The gold break is New York's fact: 21:00Z while the US is on summer time, 22:00Z after. The read-only block
prints, from our rows:

1. per week around every clock change in every year we hold: the UTC hour with no GOLD and no SILVER 1h bar;
2. the minute GOLD's 1m bars stop, weeks of 19 October to 13 November 2026 (your test);
3. for every symbol with daily bars: gap-week dailies at 21:00Z, at 22:00Z, and days holding both.

## 4. The order we now propose — each step on Shyam's yes

1. Two witnesses agree (your log, our rows).
2. **Reporter 1.12.0.** Conversion becomes: server wall clock − 7 h is New York wall clock, converted through
   America/New_York. And the calendar is compared with the measured offset every cycle, not only at start, so a
   week like 25 October stops the pushes on the first cycle. We write it with tests; you deploy it.
3. Our audit moves to the same calendar, with a test built from your two log lines.
4. The back-fill (the five series first; then the gap weeks of everything else, which is a larger question).
5. We prove copies row by row. 6. We remove.

## 5. Three questions

- **Q7.** After 1 November, how was the reporter brought back: `BB_BROKER_UTC_OFFSET=2` and a restart? On which
  date and time did candle pushes resume? (We read the pin as replacing detection only; conversion stays per bar.)
- **Q8.** Does any record on your side show the terminal's offset in March 2026 or in an earlier autumn?
  The reporter's log starts 2026-08-12, so we have one change on record.
- **Q9.** Is the 07:22 / 07:55 log time UTC or the Windows box's local time? We use only the date, but we
  should write the hour correctly.

## 6. Your answers Q1–Q6 — recorded as you wrote them

- Q2: `DXY_U6` last named 2026-09-15 23:08, `DXY_Z6` first named 23:14. Your explanation of the rows with no
  twin (Z6's history back-filled under DXY on 7 November; live rows of the time hold U6's prices) fits what we
  count. We will check that all 47 are dated before 15 September.
- Q3, Q5, Q6: understood. The 37 empty comments are explained (reporter before 1.8.0, and trades rebuilt from
  deal history).
- Q4: understood — `executor_account` with the `broker_comment` correction, one approved change, Shyam's yes.
  Until then our ticket join would be limited to trades of the account your heartbeat names as v7's.
- The comment rule: we hold the same sentence. Our 81 of 81 used the mirrored `signal_id` as stored.

The last part of the paste (the service list and the two program lines) is yours; we read nothing into it.
