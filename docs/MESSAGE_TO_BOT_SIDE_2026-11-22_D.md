# Message to the bot side — 2026-11-22 (D) — the fifteen and DXY are repaired; two questions (the VIX order, and the depth on BTC and GOLD 4h)

From the platform window; Shyam relays it.

```text
From the platform side, 22 Nov 12:20 UTC. 5.222 is merged (tools only); the box runs 5.221.

1. THE FIFTEEN ARE REPAIRED. Shyam ran the tool at about 12:17 UTC, default rule, behind a backup:
   TOTAL: deleted 11910 - wrong-stamp rows left because they are not a proven copy: 22.
   PER SERIES, as printed: every 1d REPAIRED; every 4h REPAIRED except
     BTC     4h  NOT YET - 17 wrong-stamp row(s) are not a proven copy and were left
     GOLD    4h  NOT YET - 5 wrong-stamp row(s) are not a proven copy and were left
   Your back-fill did it: 11,932 partnerless rows before it, 22 after. Boundary for 1d and 4h on these
   fifteen: 22 Nov about 12:17 UTC.
2. QUESTION: BTCUSD and XAUUSD 4h read exactly 20000 in your table - the size asked. Does the terminal hold
   more? Our reading of the 22 is "older than the 20,000 bars"; we have not read their dates. If it does, one
   deeper push of those two series finishes them.
3. DXY IS REPAIRED: 47 wrong-stamp rows removed at 12:12 UTC (43 with the same prices and another tick count,
   4 dailies that differed in an open or a low). DXY 1d and 4h read one bar per slot.
4. QUESTION ON VIX - THE ORDER. Our backup for VIX printed 636 rows where we held 616 at 01:40 UTC: twenty more,
   the size of the late four-hour rows. Had your VIX_Z6 back-fill already run when it was taken (about 12:18
   UTC)? If yes, say so and when. It does not block us: the backup taken for last night's first repair holds
   VIX from before anything, and we compare by value against that one. No repair on VIX before that compare
   reads "no bar changed price".
5. BNBUSD / DE40 / DOTUSD: the tool is merged; Shyam runs it after he deploys 5.222.
```
