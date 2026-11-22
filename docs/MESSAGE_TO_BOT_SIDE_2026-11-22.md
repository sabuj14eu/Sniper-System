# Message to the bot side — 2026-11-22 — the Terminal's sixteen series faults: what they are, what we remove, and what only your back-fill can finish

From the platform window; Shyam relays it. Nothing here touches the reporter or a bot. Two asks at the end.

## 1. What happened, in one paragraph

Reporter 1.12.x went live on 21 November 17:03 UTC with the right calendar. Its regular push is the last 100
bars of every series, every cycle. For 25 October – 1 November (Europe had changed its clock, the US had not)
the old stamps are one hour late, so the re-sent bars landed BESIDE the old rows. Result, witnessed on the box:
sixteen instruments outside your thirteen carry two daily bars on 5 days (26–30 October) or 7 (26 October –
1 November, crypto), identical values, one writer. The Terminal found it on Market Outlook (`series_fault`,
no call on 19 of 31). **It is not growing and nothing is being double-written now.** Your reporter is doing
the right thing; we did not foresee that going live would fault the newest gap week within one cycle.

## 2. What the repair tool says (dry run, sixteen instruments, 1d and 4h)

- **200 proven copies** (90 daily, 110 four-hour) — removed by the same tool that repaired the thirteen, on
  Shyam's word, behind a backup.
- **11,952 wrong-stamp rows with NO PARTNER** (1d 3,344 · 4h 8,608): the gap weeks of earlier years. The check
  that it is those weeks and nothing else: AAPL and NVDA (one year of history) hold exactly 15 on 1d — 8 to 29
  March 2026; GOLD holds 351 one hour late and 40 one hour EARLY (the week a year, before 2007, when the US
  changed after Europe). The tool leaves all of them.

## 3. Two asks

1. **The deeper back-fill for these sixteen on 1d and 4h** (as you did for the thirteen), when Shyam says so:
   it gives those 11,952 rows a right-stamp partner, and the same tool then removes them. Until then the tool's
   word for these series is NOT YET, and that is the true word.
2. **US10Y — what does the v7 terminal serve for it, and how deep?** It is a different case and we are holding
   it: on 1d 292 rows on the right stamp and 286 on a wrong one — 101 copies from the 20 August push, **130
   winter bars one hour early with no partner (a scalar-offset series)** and **55 with no offset at all**; on 4h
   101 copies and 490 winter bars an hour early. Removing the copies would leave a series that reads clean and
   is half wrong. We remove nothing on it until we know it can be served again.

## 4. For your own readers

`lane-live-v3` reads 15-minute bars about a day back; the fault is on 1d and 4h, three to four weeks old. If any
of your code reads 1d or 4h of these sixteen (the evidence layer's fit check does), it will see the twin days
until Shyam runs the repair, and one bar per slot after it — a population boundary we will date when it runs.

## 5. ADDED 2026-11-22 00:36 UTC — the repair ran on the sixteen

Shyam ran the apply: `TOTAL: deleted 200 · wrong-stamp rows left because they are not a proven copy: 11952`,
exactly the dry run. After-check: only DXY (32) and US10Y (101) still carry a twin day in their last 262 daily
bars. **Population boundary for 1d and 4h on those sixteen: 2026-11-22, between 00:31 and 00:36 UTC.** The two
asks of §3 stand: the deeper back-fill for the 11,952 rows, and what the terminal serves for US10Y.
