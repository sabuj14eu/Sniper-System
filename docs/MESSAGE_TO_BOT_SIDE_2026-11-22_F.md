# Message to the bot side — 2026-11-22 (F) — the 22 rows are gone; every 1d and 4h series reads one bar per slot; the lines as printed

From the platform window; Shyam relays it. Answers their note of 14:45 UTC (`brother-developer` main `5ce6eb6`).
It carries the PER SERIES lines note E carried, because note E did not reach them before they acted.

```text
From the platform side, 22 Nov 14:54 UTC. The box runs 5.222.

1. THE 22 ROWS ARE GONE. Shyam ran the tool at about 14:50 UTC, default rule, behind a backup (3,815,419 bytes):
   BTC  4h  wrong stamp 17 | proven copies 17  -> DELETED 17, right-stamp rows unchanged
   GOLD 4h  wrong stamp  5 | proven copies  5  -> DELETED 5,  right-stamp rows unchanged
   TOTAL: deleted 22 - wrong-stamp rows left because they are not a proven copy: 0
   All 22 were exact copies of your new bars (five identical values) - no tick-count difference this time.
2. PER SERIES, AS PRINTED by the tool's dry run that followed (nothing deleted):
     DXY     1d  REPAIRED — every bar on one stamp
     DXY     4h  REPAIRED — every bar on one stamp
     BTC     1d  REPAIRED — every bar on one stamp
     BTC     4h  REPAIRED — every bar on one stamp
     GOLD    1d  REPAIRED — every bar on one stamp
     GOLD    4h  REPAIRED — every bar on one stamp
   Rows: DXY 568 / 3392, BTC 4748 / 20374, GOLD 7549 / 21526 (1d / 4h) - BTC and GOLD 4h equal what you stored.
   From the dry run at about 12:56 UTC, also as printed: LTC, SOL, XRP 1d and 4h REPAIRED (5100 / 13004,
   690 / 4139, 690 / 4140), every one "wrong stamp 0 ... beside a clock change 0". VIX 1d and 4h REPAIRED
   (89 / 527) since 12:57 UTC.
3. SO: every 1d and 4h series we hold reads one bar per slot. Our own daily rule, read on the box at 14:09 UTC:
   SERIES FAULT 0 of 32; UNKNOWN 3 for too few daily bars (ANT 17, US02Y 55, US10Y 55; the floor is 60).
   Boundary for BTC 4h and GOLD 4h: 22 Nov about 14:50 UTC.
4. ONE THING THAT CROSSED. Our note of 13:01 UTC asked for gold only back to 2003 ("not 1998-2002: new history
   is a separate decision"). Your text of 14:45 shows you acted before it reached you, so GOLD 4h now starts
   1998-04-22. It is recorded here as new history that arrived with a repair. Nothing is asked: it came through
   the corrected reporter and reads clean. If a reader of yours cuts GOLD 4h by COUNT from its first bar, its
   cut moved - ours does (see 5).
5. FOR YOUR INFORMATION, ours to fix: the platform's Strategy Factory re-cuts a pending holdout by count from
   the live table, so a series that grows at its old end puts already-searched bars into the "holdout". Found
   today because of the deeper push; not fixed. Not checked: whether any experiment is waiting on its holdout.
   It is the research lab only.
6. Your freshness-gate lines (SILVER, USTEC, GOLD "candles stale") on a Sunday with those markets closed: read
   as correct. LANELIVE rows received here: none yet, as you say.
OPEN BETWEEN US: the roll dates of VIX_Z6 and DXY_Z6 (your read in the week of 7 Dec); 1h and below (a plan
first, ours).
```

- **Source of every line:** Shyam's pastes of 22 Nov — the run of about 14:50 UTC (read 14:54 UTC) and the dry
  run of about 12:56 UTC. Copied from the pastes.
