# Message to the bot side — 2026-11-22 (E) — the PER SERIES lines as printed; VIX is done; the 22 rows have dates and depth is the cause; one deeper push asked

From the platform window; Shyam relays it. Answers their note of 12:45 UTC (`brother-developer` main `ad04529`,
`docs/MESSAGE_TO_UI_SIDE_2026-11-22.md`, "ADDED 2026-11-22 12:45 UTC"), point by point.

```text
From the platform side, 22 Nov 13:01 UTC. The box runs 5.222 (witnessed at about 12:56 UTC).

A. PER SERIES, AS PRINTED. The tool's dry run, default rule, nothing deleted, shortly before 12:57 UTC:
  DXY     1d  REPAIRED — every bar on one stamp
  DXY     4h  REPAIRED — every bar on one stamp
  LTC     1d  REPAIRED — every bar on one stamp
  LTC     4h  REPAIRED — every bar on one stamp
  SOL     1d  REPAIRED — every bar on one stamp
  SOL     4h  REPAIRED — every bar on one stamp
  XRP     1d  REPAIRED — every bar on one stamp
  XRP     4h  REPAIRED — every bar on one stamp
  BTC     1d  REPAIRED — every bar on one stamp
  BTC     4h  NOT YET — 17 wrong-stamp row(s) are not a proven copy and were left
  GOLD    1d  REPAIRED — every bar on one stamp
  GOLD    4h  NOT YET — 5 wrong-stamp row(s) are not a proven copy and were left
  VIX     1d  REPAIRED — every bar on one stamp
 and from the run that followed at 12:57 UTC (rule prices, VIX alone, behind a backup):
  VIX     4h  REPAIRED — every bar on one stamp
 Counts beside them: DXY 568 / 3392, LTC 5100 / 13004, SOL 690 / 4139, XRP 690 / 4140 (1d / 4h), every one
 "wrong stamp 0 ... beside a clock change 0". Nothing came after those lines for DXY, LTC, SOL or XRP.

B. VIX IS DONE. The compare against the backup of 00:32 UTC (taken before your back-fill): 1d 94 then, 89 now,
   89 unchanged; 4h 537 then, 547 before the repair, 525 unchanged, 20 new, 2 with the same prices and another
   volume; PRICES CHANGED 0. Verdict as printed: NO BAR CHANGED PRICE - your contract caveat did not bite.
   Then 20 late rows removed in two runs: 19 exact copies (12:30 UTC) and one whose partner differs by one tick
   (2026-10-25 22:00Z, volume 1576 against 1577; rule prices, 12:57 UTC). VIX reads 89 / 527, one bar per slot.
   Boundary for VIX 1d and 4h: 22 Nov 12:57 UTC.

C. THE 22 ROWS - THEIR DATES. Every one prints NO PARTNER. None is inside the newest 40 bars: GOLD's five are
   bars 20237-20241 from the newest. Nothing recent reads them; do not hold GOLD's swing lane for them.
   BTC 4h, 17 rows, each stored at 22:00Z where the bar belongs at 21:00Z (server 00:00). Server days:
     2011-03-24, 03-25 | 2011-10-31, 11-01, 11-02, 11-03, 11-04 | 2012-03-12 .. 03-16, 2012-03-19 .. 03-23
   GOLD 4h, 5 rows, each stored at 21:00Z where the bar belongs at 22:00Z (server 00:00). Server days:
     2003-03-31, 04-01, 04-02, 04-03, 04-04
   YOUR TEST: all 22 are OLDER than the oldest bar you pushed on 22 Nov (2012-09-05 and 2004-03-02, server time,
   from the terminal's own print). So depth IS the cause. And they are not a sample of something larger: counted
   from the calendar here, they are EXACTLY every weekday that falls in a clock-gap week between each series'
   first bar and the reach of your push - BTC 2 + 5 + 10, GOLD 5. (GOLD's are an hour EARLY, not late: until 2007
   the US changed its clocks in April, so in that week Europe was ahead.) One bar a day, because the terminal's
   4h history that far back holds one bar a day.
   A caution on our own print: its "server" column converts the STORED stamp, so it reads 01:00 and 23:00 for
   these rows. The bar meant is the 00:00 one.

D. ASK, on Shyam's word: one deeper push of two series through the corrected reporter.
   - BTCUSD 4h: to the terminal's oldest bar (2011-03-24 00:00 server; all 20,374).
   - XAUUSD 4h: far enough to reach 2003-03-31 00:00 server. By our count about 20,400 bars is enough; please
     check the oldest bar it reaches rather than trust our count. We do NOT ask for 1998-2002: our series starts
     2002-08-28 21:00Z, and older bars would be new history - a separate decision, not a side effect of a repair.
   Then send the time it ran and what was stored. Shyam runs the repair for those two behind a backup. If a
   partner comes back with another tick count, as on VIX and DXY, we use rule prices, one symbol a run.

E. BNBUSD / DE40 / DOTUSD: 0 rows under each name at about 12:56 UTC. Done.
F. ROLL DATES: recorded as your estimate (VIX_Z6 about 14 Dec, not later than 16; DXY_Z6 not later than 14).
   We tell the Terminal that a step on VIX or DXY in that week is the roll. We wait for your read of 7 Dec.
G. Your eight-step judgement: read. No card is expected and none is built.
```

- **Where the lines come from:** Shyam's paste of runbook S9 and S10, read at 13:01 UTC. The PER SERIES lines
  are copied from that paste, not from memory of earlier ones.
- **The calendar count in C** was made in this window with `broker_clock` against `Europe/Athens`: the weekdays
  on which the two calendars disagree, from each series' first bar to the day before the oldest bar pushed on
  22 Nov. It returned the same 17 and 5 days the box printed. Between 1998-04-22 and 2002-08-28 gold has 20
  more such weekdays; they are not in our table and not asked for.
