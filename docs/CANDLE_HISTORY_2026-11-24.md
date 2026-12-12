# Candle history — the measurement of 2026-11-24, and the correction plan (NOTHING corrected, NOTHING deleted)

Source: `scripts.candle_history`, run by Shyam on the box at 17:35 UTC (platform 5.225, the tool read from the
5.226 branch; read-only). It read every stored bar on 5m, 15m, 1h and 4h: 30 instruments, 1,346,459 bars, oldest
1998-04-21. US10Y is retired and was not audited. Every number below is from that paste; what the paste could not
show is said in §6.

## 1. Live candles — unaffected

**PASS. 30 of 30 instruments**: no timeframe disagreement, no bar stored twice and no unexplained gap in the last
three days; 7,816 bar comparisons agree. The faults below end on 1 November 2026 or earlier, with one exception
(VIX, 11–16 November, §3.4).

## 2. What is wrong, in one paragraph

263,222 bars were compared with their finer bars; **8,456 disagree (3.2 %)**. 7,056 of them are one fault seen from
two sides: **the 1h series is stamped one hour off the 4h series in particular weeks**, and reading the 1h bars an
hour later or earlier makes them agree. 1,080 are the same fault seen from below (1h against 15m). 320 are not
explained by any whole-hour shift. Separately, **251 bars are stored twice** (1 to 3 hours apart, identical) — the
residue of the reporter's clock incidents of January–August 2026. The 4h and 1d series were repaired on 21–22
November; **1h and below never were** (OPEN_ITEMS, 22 Nov, "1h and below are not repaired") — this is that item,
measured for the first time.

## 3. Affected instruments, timeframes, dates, counts

### 3.1 The clock-change weeks: 1h stamped ONE HOUR LATE against 4h — every instrument, every year held

The broker's clock follows New York (+7 h). Europe changes its clocks on other dates. In the three weeks of March
and the one week of October–November between the two changes, a conversion by the European calendar is an hour
late. Windows in the data: 2026-03-08 → 03-28 and 2026-10-25 → 11-01; 2025-03-09 → 03-29 and 2025-10-26 → 11-02;
2024-03-10 → 03-30 and 2024-10-27 → 11-03; 2023-03-12 → 03-25 and 2023-10-29 → 11-05; and the same weeks of each
earlier year an instrument's 1h history reaches.

| instrument | 4h bars that disagree with their 1h bars | first → last | runs |
|---|---|---|---|
| BTC | 1,078 | 2019-03-11 → 2026-11-01 | 24 |
| SILVER | 852 | 2016-03-23 → 2026-10-30 | 35 |
| ETH | 374 | 2024-10-27 → 2026-11-01 | 5 |
| GOLD | 320 | 2023-10-30 → 2026-10-30 | 13 |
| DXY | 125 | 2025-10-27 → 2026-10-30 | 5 |
| EURUSD, USDJPY | 119 each | within 2024-12-30 → 2026-10-30 | — |
| AUDUSD, EURGBP, EURJPY, GBPJPY, GBPUSD, NZDUSD, USDCAD, USDCHF | 116 each | 2026-03-09 → 2026-10-30 | 4 |
| AAPL, NVDA | 115 each | 2026-03-09 → 2026-10-30 | 4 |
| US100, US30 | 112 each | within 2024-11-26 → 2026-10-30 | — |
| GER40, OIL, US500 | 100 each | 2026-03-09 → 2026-10-30 | 4 |
| BNB, XRP | 43 each | 2026-10-25 → 2026-11-01 | 1 |
| ADA, DOT, LTC, SOL | 42 each | 2026-10-25 → 2026-11-01 | 1 |
| VIX | 27 | 2026-10-26 → 2026-10-30 | 1 |

**4,950 four-hour bars, so about 19,800 one-hour bars** carry the late stamp (four per 4h bar; only bars whose four
1h bars are all stored could be compared, so the true count is somewhat higher). 15m and 5m inside the same weeks
are NOT measured by this run: they agree with 1h there, which is what two series shifted by the same hour do
(§6, step 0).

### 3.2 Winter: 1h stamped ONE HOUR EARLY against 4h — four instruments with a deep 1h history

| instrument | 4h bars | first → last |
|---|---|---|
| EURUSD | 595 | 2024-12-30 → (winter weeks; the eight largest runs printed are 2025-01-05 → 2025-02-07) |
| USDJPY | 595 | the same |
| US100 | 459 | from 2024-11-26 |
| US30 | 457 | from 2024-11-26 |

2,106 four-hour bars, about 8,400 one-hour bars. This is the shape of a deep back-fill converted with ONE offset
for the whole series (the constitution's "a scalar offset cannot convert a multi-year series"): right in summer,
an hour early in winter. The run did not print every run of these four; step 0 does.

### 3.3 The same fault seen from below: 1h against 15m, March 2026

US100 and US30: 320 one-hour bars each, 2026-03-09 → 03-27. USDJPY and EURUSD: 220 each, 2026-03-16 → 03-27. The
15m bars agree when read one hour EARLIER — so in those weeks the 15m series sits with 4h, and 1h is the odd one.

### 3.4 Not explained by an hour's shift — 320 bars

| instrument | bars | where | what is known |
|---|---|---|---|
| VIX 1h against 15m | 50 | 2026-11-12 16:00 → 11-13 21:00 and 11-15 23:00 → 11-16 20:00 | prices differ (1h high 19.80, 15m 20.03): two different tick streams. The dates are the futures contract roll. Which is right is NOT established. |
| VIX 4h against 1h | 7 | 2026-11-11 and 11-12 | the same days |
| US100, US30 4h against 1h | 123 and 125 | not dated by this run | index bars beside the daily break differ in content; not established |
| BTC, ETH, EURUSD, USDJPY, US100, US30 | 14 in all | not dated by this run | isolated |

### 3.5 Bars stored twice — 251, in 23 series, all between 6 January and 21 September 2026

| what | instruments | bars | dates |
|---|---|---|---|
| one 1h bar a day, stored again 1 h later, at the daily break | US100, US30 | 64 each | 2026-01-06 → 2026-08-20 |
| one 1h bar a week, stored again 1 h later, at the Sunday open | EURUSD, USDJPY | 11 each | 2026-01-20 → 2026-08-14 |
| 15m bars stored again 3 h later | EURUSD, US100, US30, USDJPY | 12 each | 2026-08-07 21:00 → 23:45 |
| 1h bars stored again 3 h later | US100, US30 (7 each); EURUSD, USDJPY (3 each) | 20 | 2026-08-03 → 08-07 |
| 15m bars stored again 1 h later | US100, US30 (8 each), DXY (7) | 23 | 2026-08-19 and 08-20, 21:00 |
| 1h bars stored again 1 h later | DXY (3); AUDUSD, GBPUSD, NZDUSD, USDCAD, USDCHF (1 each) | 8 | 2026-08-14 → 08-19, 21:00 |
| 1h bars | VIX | 2 | 2026-09-07 and 09-21 |

Each has a control of zero at 5, 7 and 11 hours. They stop on 20 August — the day before the reporter's clock was
required to have two witnesses (constitution, 2026-08-21). Four bars at or under their control (VIX 15m, DOT 15m)
are not read as copies.

### 3.6 Missing bars

Bars absent between stored bars on 15m, 1h and 4h: 303,869 inside weekend closures, 122,816 inside recurring daily
breaks, 701 at moments shared by three or more instruments, 8,880 isolated.

- **Real feed outages, dated** (many instruments silent at one moment, on a trading day): 2026-06-29 05:15 → 07:00
  UTC (21 instruments on 1h); 2026-06-15 09:15 → 09:30 (8). Crypto only, on Saturdays — an outage or the broker's
  maintenance, not established: 2026-07-25 07:00 → 11:00; 2026-06-27 02:00 → 07:00 and 14:00 → 19:00.
- **Not missing data:** 2026-10-25 01:00 → 02:00 on every crypto — the hour the broker's clock went back; one UTC
  hour that a server-clock history cannot hold twice. 2026-09-07 and 2026-05-25 from 17:00 — US holidays, early
  close. The daily break at 21:00 / 22:00 UTC on every instrument, crypto included.
- **Instruments that trade 24/7:** about 840 bars at shared or isolated moments (BTC about 500 of them, mostly in
  older years). **The first run printed "30,619 bars missing" for them — that figure was the tool's error**: it
  counted this broker's weekend closures of crypto in older years, and its daily break, as lost bars. Corrected in
  the tool; the corrected figure comes with step 0.
- **Instruments that close:** 106 isolated gaps, 8,252 bars; the sixteen newest printed are single 15m bars of VIX
  and the pre-market of AAPL, NVDA and ANT. The rest were not printed; most of the count is expected to be thin
  early broker history, which is NOT verified.

## 4. Corrections required

1. **1h (and, once measured, 15m and 5m) in the clock-change weeks** — about 19,800 one-hour bars, 29 instruments.
2. **1h in winter for EURUSD, USDJPY, US100, US30** — about 8,400 one-hour bars.
3. **251 stored-twice bars** — remove the copy, keep the bar.
4. **VIX, 11–16 November** — 57 bars: decide which tick stream is the contract's.
5. **Bars lost in the dated outages** — restore if the broker still serves them.
6. Nothing for §3.6 "not missing data".

## 5. The plan — each step has its own witness, and none runs without Shyam's word

**Step 0 — measure what this run could not (read-only; runbook K4).** The 5.226 audit adds: every 15m and 5m bar
against 4h directly; a THIRD WITNESS — the same hours on Binance, stamped in UTC by the exchange and already
stored by the Crypto Hunter, laid over our 1h and 4h bars of the October–November 2026 week at −2 … +2 hours, with
a control on the last three weeks that must read "on time"; every run listed (`--runs 60`); the corrected count
of missing bars.

**Step 1 — decide which series is right. Not by this report alone.** A disagreement proves two clocks, not which
one was wrong, and a uniformly wrong series is perfectly self-consistent. The evidence that 4h is right and 1h is
late: 4h and 1d were repaired on 21–22 November against the bot side's own terminal counts and read SEASON_AWARE;
15m sits with 4h in March 2026 (§3.3). It becomes a verdict only if the Binance witness of step 0 says the same
for the eight crypto instruments, and the bot side confirms from its terminal for one instrument of each other
class (one FX pair, one metal, one index, one stock).

**Step 2 — correct by RE-SENDING, never by moving stamps in place.** The candle key is (symbol, timeframe, stamp):
subtracting an hour in place lands on a stamp another bar already holds, and silently replaces a different bar's
prices. The method that was proven on 21–22 November for 4h and 1d: (a) the bot side's reporter (1.12.1, per-bar
clock) sends the affected ranges again, rightly stamped, so a right bar sits beside each wrong one; (b)
`scripts/repair_candle_copies.py` — extended to 1h, 15m and 5m as a NEW versioned rule with its own tests, never
changed in place — runs DRY and prints, per series, the proven copies (identical five values, one hour apart) and
the rows with no partner; (c) a database backup, and its restore drill, are in hand; (d) it is applied on
Shyam's word; (e) `scripts.candle_history` runs again and must print zero for §3.1–3.3.

**Step 3 — the 251 copies:** the same tool, the same order. **Step 4 — VIX:** the bot side names the contract and
its roll date from the terminal; nothing is removed on our reading. **Step 5 — the outages:** in the same
re-send, where the broker still serves the bars (fine timeframes are served for a limited depth).

**What research must know until then:** on 1h and below, the four clock-change weeks of each year are an hour
late, and four instruments' winter 1h history is an hour early. The bot side already leaves gap-week lane
observations out of its replays. Any platform study on 1h bars across those weeks carries the same caveat.

## 6. What this measurement cannot say

- Which of two disagreeing series is right (§5 step 1).
- The extent of the fault on 15m and 5m (they were compared with 1h and 15m, which share it).
- Every run of §3.2 and the dates of the 250 unexplained index bars (the eight largest runs per line were printed).
- Whether an isolated gap in older history is a lost bar or a bar the broker never had.
- Anything about 1m (a quiet minute has no bar; a gap there is not evidence) and about 1d (repaired; not re-read).

## 7. Addendum — the second run (18:26 UTC, platform 5.226 on the box): step 0 is done

**The source of truth is IC Markets' MT5 history** (reporter 52834417) — Shyam's caution of the same evening,
written here as a rule of this plan. The other venue below is used as a CLOCK only: it says in which hour a move
happened. It is never a price source. No bar is written, replaced or repaired from another venue's data; a
correction is only ever IC Markets' own bar, sent again by the reporter.

- **The third witness.** Binance spot, 1h bars stored by the Crypto Hunter, laid over our 1h bars at −2 … +2 hours:

  | instrument | control (last three weeks) | week of 25 Oct – 1 Nov 2026 |
  |---|---|---|
  | ADA, BNB, BTC, ETH, LTC, SOL, XRP — 1h | on time (correlation 1.00; 373–503 bars) | **1 h LATE** (0.99–1.00; read as on time −0.17 … 0.06; 141–172 bars) |
  | the same — 4h | on time (1.00; 92–125 bars) | not testable: the week holds 42 four-hour bars and the tool asked for 48 |

  The control passed on every series, so the method is believed. **1h is one hour late on 7 of 7.** 4h was not read
  directly (the threshold is this side's and will be lowered); it follows from two measured facts together — 1h is
  an hour late against the exchange, and 4h agrees with 1h read an hour later. DOT has no pair on the other venue.
- **15m and 5m, measured against 4h directly:** in the week of 26–30 October 2026 every instrument's 15m and 5m
  bars agree with 4h only when read one hour later (25–42 four-hour bars each). Where 15m history reaches earlier
  clock-change weeks it shows the same (BTC from March 2025, SILVER from March 2024, GOLD from October 2025, ETH
  from March 2026). The exception stands: EURUSD, USDJPY, US100 and US30 15m are right in March 2026, where their
  1h is late (§3.3).
- **Totals of the second run:** 292,383 comparisons, 11,018 disagree (the two new pairs add theirs); 251 stored-twice
  bars, unchanged; the 24/7 instruments' undelivered bars: **736** (not 30,619), with 20,825 bars inside the
  broker's own recurring breaks not counted; live edge 30 of 30 clean, 8,631 comparisons.
- **EURUSD, USDJPY winter runs, now dated:** weekly from 2025-01-05 to 2025-03-07, plus the rest of the 25 winter
  weeks between 2024-12-30 and March 2026; US100 and US30 from 2024-11-26.
- **Still unexplained:** VIX 11–16 November (now 16 four-hour bars against 15m, 12 against 5m); 250 index bars
  beside the daily break; a handful of single bars.
- **Step 1 of the plan is met for the crypto instruments.** For FX, metals, indices and stocks the fault has the
  same dates, the same size and the same direction, and comes from the same reporter rule — but "the same shape"
  is not a witness. The bot side's terminal reading for one instrument of each class (their note §4.1) is still
  owed before a re-send is asked.
- **Three candle stores, never mixed** (Shyam, the same evening: "Stock and crypto hunter read candle from Binance
  only"). Read from the code: the main `candles` table is IC Markets' MT5 feed and is what the Desk, the Terminal,
  the lanes and v7 read — it is the ONLY table this report audits and the only one the clock fault touches. The
  Crypto Hunter keeps its own `ch_candles` from Binance (stamped in UTC by the exchange; not affected). The Stock
  Hunter keeps its own `sh_bars`; its providers in the code are Alpaca and Massive (or the synthetic market when
  no key is set) — there is no Binance provider for it, and which one the box uses is a line of `.env` this side
  has not read. Neither hunter imports the main candle model: they do not read the MT5 table and cannot write it.


## 8. Addendum — the bot side's terminal reading (their note of 24 Nov, W2 block of 19:44 UTC), and a correction to step 2

**Still nothing corrected, nothing deleted, nothing sent.** Written 20:12 UTC by this window's clock.

- **The third witness for the other four classes — met, on their witness.** Three events whose UTC hour is known
  from outside the broker, read on the terminal for the week of 26–30 October 2026: the US cash open (13:30 UTC) is
  the busiest 15m bar at server 16:30 on all five days on USTEC and NVDA.NAS-24; the metals' daily halt
  (21:00–22:00 UTC) is the missing 1h bar at server 00:00 on XAUUSD on all four nights; the currency week's first
  bar is server Monday 00:00 on EURUSD. **Server = UTC + 3 h in that week, on every class** — so a bar the terminal
  stamps S is S − 3 h in UTC, and a bar we hold at S − 2 h is the hour late. With §7's Binance read (7 of 7 crypto
  instruments) step 1 of the plan is met for every class. They gave 25 one-hour bars with their prices (five
  instruments, five days); `scripts.reply_witness` W1 (5.227, read-only) finds each in OUR table by its four prices
  and prints the stamp we hold it under. That read-back is owed (runbook L1); it is ours, and it is the last
  thing before a pilot.
- **How deep the terminal serves (their W2).** An ask above 50,000 bars is refused for a long series, so "50,000"
  means AT LEAST; paging below it is not established. Within one ask: 1h from 2018-06 (metals, indices), 2018-11
  (FX), 2021-02 (BTC, ETH, LTC), and all of the shorter series; 15m from October–November 2024 (metals, indices,
  FX) and June 2025 (crypto); 5m from March 2026 (metals, indices, FX) and June 2026 (crypto). **Not inside one
  ask:** SILVER 1h before June 2018 (§3.1 has SILVER from 2016), BTC 1h before February 2021 (§3.1 has BTC from
  2019), SILVER 15m of March 2024, BTC 15m of March 2025, and 5m of March 2026 except metals and indices from
  12–13 March and FX from 26 March. Those ranges cannot be repaired by one ask; until paging is shown to work
  they keep the caveat of §5's last paragraph.
- **⚠ A CORRECTION TO STEP 2 — on 1h and below a re-sent bar does NOT sit beside the wrong one.** Step 2 was
  written from what happened on 4h and 1d: the right bar landed beside each wrong one and the tool removed proven
  copies. On a fine timeframe an hour's shift lands on another bar's slot (this file says so in step 2's first
  sentence, and `repair_candle_copies` refuses fine timeframes for that reason) — and the consequence was not
  drawn. Read from `webhooks.upsert_candles_report` and `_apply_candle`: a pushed bar whose (symbol, timeframe,
  stamp) already holds a row **overwrites that row's open, high, low, close, volume and spread**. Therefore:
  1. **The re-send IS the repair.** Wherever the late series holds a bar in a slot the true series also uses, the
     reporter's right bar replaces it, in place. No copy is left and no tool is involved.
  2. **It is not reversible from here.** The wrong values are gone when the push lands. So a re-send runs only
     after a verified dump of the same night (`backups/nightly/LAST.json` ok), one series first.
  3. **What stays are LEFTOVERS, and only they are ever removed.** A late row in a slot the true series does not
     use — the hour after a week's last bar, the hour inside a daily halt — is not overwritten. It remains as a
     copy of the right bar one hour away (one hour EARLIER for the late weeks; one hour LATER for the four
     instruments' early winter). These are the same kind of row §3.5 counts today (251, every one at a daily break
     or a week's edge — left behind the same way by live pushes over older history). Expected per repaired week:
     about one per instrument on 1h for an instrument with a weekly close only, about five for one with a daily
     halt; four times that on 15m and twelve times on 5m.
  4. **The rule that removes them is a NEW versioned rule, written after the pilot's paste, never before** — from
     the rows the pilot actually leaves, with a control, dry first, with a backup that names the series, on
     Shyam's word. The existing rules stay as they are (4h and 1d only).
- **The re-send, as asked of the bot side (their note §4.2 asked for depth and order):** depth is per series back
  to OUR first stored bar and no deeper (`reply_witness` W5 prints it; older bars would lengthen series that
  research has already cut — the Strategy Factory finding of 22 Nov); where one ask of 50,000 does not reach it,
  stop at 50,000. Order: (0) L1 pasted and read; (1) the pilot — **EURUSD 1h only**, sent and stored counts
  equal; (2) `scripts.candle_history --symbols EURUSD` — predicted BEFORE the push: its 4h-against-1h
  disagreements (119 late, 595 early in §3.1 and §3.2) read 0 or close to it, and its 1h stored-twice count rises
  from 14 by roughly one per repaired week; (3) on that paste, 1h for the rest, then 15m, then 5m, and one audit
  after the three; (4) the leftovers, as above; (5) VIX last. Not sent: 4h and 1d, anything deeper than W5, US10Y.
- **VIX (their §4.3).** The terminal serves only VIX_Z6 now; the November contract is gone from its catalogue.
  VIX_Z6's highest high in our first window is 20.02 in the hour 13 Nov 16:00 UTC, and 21.57 in the hour 16 Nov
  20:00, on all three of its timeframes. Our "1h 19.80, 15m 20.03" in §3.4 were not dated, so they cannot be laid
  beside those — `reply_witness` W2 prints ours with their bars. Their account of the cause is a DERIVATION, theirs
  and marked as one: from 18 Nov 23:33 UTC the reporter's newest-100-bars push wrote December's bars over
  November's wherever the stamp matched — on 1h back to about 12 Nov, on 15m only 25 hours. **Their remedy
  (VIX_Z6 sent again to 20 July on 1h, 15m and 5m) is NOT asked for yet:** if December's prices differ from the
  front-month bars we hold before the roll, that re-send replaces one contract's history with another's, in
  place. Which series this platform calls VIX is Shyam's choice and 4h / 1d must make the same one. W2 prints
  five of our bars from before the roll for the bot side to lay VIX_Z6's own beside.

## 9. Addendum — our own read-back (runbook L1, pasted by Shyam, 24 Nov evening): the clock is settled; what we hold; the pilot's facts

**Still nothing corrected, nothing deleted, nothing sent.** Written 21:10 UTC by this window's clock, from
`scripts.reply_witness` run on the box from the draft branch (read-only; its last line: "Nothing was written").
The paste's opening lines were cut off: the checkout's branch and head and the version line are NOT witnessed by it.

- **W1 — 25 of 25, one hour late.** Each of the bot side's 25 one-hour bars (EURUSD, GOLD, US100, NVDA, BTC; true
  hours 26 Oct 07:00, 27 Oct 13:00, 28 Oct 00:00, 29 Oct 13:00, 30 Oct 17:00 UTC) was found in our 1h table by its
  four prices, exactly once, at the true hour + 1 h. No "on time", no "not found". **Step 1 of the plan is met from
  both sides and for every class:** three outside events on the terminal, Binance on seven crypto instruments,
  and our own rows.
- **W5 — what we hold on the fine timeframes (count · first stored stamp, UTC as stored), the depth of a re-send:**

  | instrument | 1h | 15m | 5m |
  |---|---|---|---|
  | AAPL | 5,044 · 2026-01-15 12:00 | 5,175 · 2026-09-08 09:30 | 5,521 · 2026-10-28 00:50 |
  | ADA | 5,334 · 2026-04-16 08:00 | 6,331 · 2026-09-19 13:00 | 8,985 · 2026-10-24 09:20 |
  | ANT | 432 · 2026-11-04 14:00 | 1,722 · 2026-11-04 14:15 | 5,119 · 2026-11-04 14:15 |
  | AUDUSD | 5,288 · 2026-01-20 12:00 | 7,716 · 2026-08-04 10:30 | 8,440 · 2026-10-14 12:00 |
  | BNB | 5,334 · 2026-04-15 21:00 | 6,331 · 2026-09-19 11:45 | 8,987 · 2026-10-24 09:30 |
  | BTC | **62,273** · 2019-03-07 15:00 | **69,070** · 2024-11-30 02:00 | 9,971 · 2026-10-20 22:35 |
  | DOT | 5,334 · 2026-04-15 20:00 | 6,331 · 2026-09-19 13:00 | 8,984 · 2026-10-24 09:25 |
  | DXY | 6,076 · 2025-10-17 11:00 | 9,283 · 2026-06-25 10:30 | 8,080 · 2026-10-12 09:20 |
  | ETH | 22,282 · 2024-05-08 12:00 | 29,092 · 2026-01-23 02:45 | 9,971 · 2026-10-20 22:40 |
  | EURGBP | 5,239 · 2026-01-22 11:00 | 5,955 · 2026-08-28 18:45 | 7,865 · 2026-10-16 11:55 |
  | EURJPY | 5,239 · 2026-01-22 11:00 | 5,955 · 2026-08-28 18:45 | 7,864 · 2026-10-16 12:00 |
  | EURUSD | 11,860 · 2024-12-30 04:00 | 17,398 · 2026-03-16 15:00 | 8,440 · 2026-10-14 12:00 |
  | GBPJPY | 5,239 · 2026-01-22 11:00 | 5,955 · 2026-08-28 18:45 | 7,864 · 2026-10-16 12:00 |
  | GBPUSD | 5,288 · 2026-01-20 11:00 | 7,716 · 2026-08-04 10:30 | 8,440 · 2026-10-14 12:00 |
  | GER40 | 5,228 · 2026-01-02 14:00 | 5,908 · 2026-08-26 02:00 | 7,720 · 2026-10-15 14:55 |
  | GOLD | 21,546 · 2023-04-05 00:00 | 26,185 · 2025-10-15 22:30 | 8,296 · 2026-10-13 18:15 |
  | LTC | 5,416 · 2026-04-12 10:00 | 10,359 · 2026-08-08 09:30 | 9,968 · 2026-10-20 22:45 |
  | NVDA | 5,278 · 2025-12-31 09:00 | 6,111 · 2026-08-24 10:00 | 8,309 · 2026-10-13 20:40 |
  | NZDUSD | 5,288 · 2026-01-20 11:00 | 7,716 · 2026-08-04 10:30 | 8,440 · 2026-10-14 12:00 |
  | OIL | 6,149 · 2025-11-10 04:00 | 9,597 · 2026-07-01 05:45 | 8,296 · 2026-10-13 18:15 |
  | SILVER | **61,543** · 2016-03-23 13:00 | **66,172** · 2024-02-07 14:00 | 8,296 · 2026-10-13 18:15 |
  | SOL | 5,416 · 2026-04-12 11:00 | 10,359 · 2026-08-08 09:30 | 9,968 · 2026-10-20 22:45 |
  | US100 | 11,836 · 2024-11-26 09:00 | 17,082 · 2026-03-09 04:30 | 8,296 · 2026-10-13 18:15 |
  | US30 | 11,836 · 2024-11-26 06:00 | 17,082 · 2026-03-09 04:30 | 8,296 · 2026-10-13 18:15 |
  | US500 | 5,229 · 2026-01-08 03:00 | 5,915 · 2026-08-26 08:45 | 7,743 · 2026-10-15 17:50 |
  | USDCAD | 5,288 · 2026-01-20 11:00 | 7,716 · 2026-08-04 10:30 | 8,439 · 2026-10-14 12:00 |
  | USDCHF | 5,288 · 2026-01-20 11:00 | 7,727 · 2026-05-29 18:15 | 8,440 · 2026-10-14 12:00 |
  | USDJPY | 11,860 · 2024-12-30 03:00 | 17,397 · 2026-03-16 12:00 | 8,440 · 2026-10-14 12:00 |
  | VIX | 2,059 · 2026-07-20 07:00 | 5,827 · 2026-08-20 08:00 | 7,265 · 2026-10-15 09:15 |
  | XRP | 5,416 · 2026-04-12 11:00 | 10,360 · 2026-08-08 09:30 | 9,967 · 2026-10-20 22:55 |

  US10Y (retired; 1h and 15m to 27 Aug, no 5m) is not part of any re-send. Every series ends at the live edge
  (1h 24 Nov 19:00, 15m 20:15, 5m 20:30). **Two things this table changes in the plan:** (a) **5m reaches back only
  to mid-October 2026 on every instrument**, so of the clock-change weeks only the one of 25 Oct – 1 Nov exists on
  5m — the March weeks the bot side could not serve on 5m are weeks we do not hold either, and that part of §8's
  "not inside one ask" list is void; (b) the four series in bold are longer than one ask of 50,000 bars. The bot
  side has shown paging works on the terminal (XAGUSD 1h 66,401 bars to 2002; BTCUSD 1h 76,310 to 2011); the
  reporter's `backfill` cannot page yet. That is OUR file: reporter 1.12.2 (a start position, and a floor date so
  "no deeper than we hold" is exact), **built after the pilot, not before** — the pilot's own check compares the
  live reporter with the file we serve, and it needs none of this.
- **The pilot's facts, as given to the bot side:** EURUSD 1h, from our first stored stamp **2024-12-30 04:00 UTC**
  (11,860 bars held). "From T", not one shorter: that slot holds the bar of 05:00 today (winter, an hour early)
  and the push writes the true bar of 04:00 into it — content gained, no leftover. The dump: `LAST.json` ok,
  `brotherbot-20261124-1815.dump`, 830,087,196 bytes, 115 entries; the pilot's own minute reads `LAST.json`
  again, because a verified dump of the same night is the precondition. After it: runbook N1.
- **VIX — laid side by side, and the same.** The bot side read `VIX_Z6`'s own 1h and 15m bars at our five stamps
  (3 Aug, 1 Sep, 1 Oct 14:00; 3 Nov, 10 Nov 15:00 UTC). Ours equal them on 1h at five of five and on 15m at four
  of four (we hold no 15m bar on 3 Aug), on time. In the window of §3.4, 4h and 1h print December's numbers
  (20.02 in the hour 13 Nov 16:00; 1h also 21.57 in the hour 16 Nov 20:00) and 15m and 5m do not (20.27; 23.32).
  So 4h, 1d and 1h are December's; 15m and 5m are December's wherever probed before the roll and another
  contract's in 12–16 November. **§8's worry — that re-sending VIX_Z6 would replace a front-month history — is
  withdrawn: no such history was found.** Why the older fine bars are already December's is NOT established.
  Choice A (the fine timeframes follow 4h and 1d) is then a repair of about a week on two timeframes, and VIX
  can travel in step 3 with the others. Both windows recommend A; it is Shyam's word. (Our tool printed "neither"
  for 4h on the box: it compared the hour's text, and the 4h bar of 14:00 contains 16:00. Corrected in the tool,
  with a test.)

## 10. Addendum — Shyam's word on the pilot and on VIX (24 Nov, 21:40 UTC by this window's clock). NOTHING HAS RUN

- **The pilot has his word** ("so finish 1 to 4 then marge" to this window; "finish 1 to 3" to the bot window). The
  bot side runs it from its own block; it is not written yet on their side. From the terminal at 21:31:48 UTC:
  server minus UTC +2.00 h on three 24/7 ticks; EURUSD 1h from server 2024-12-30 06:00 (04:00 UTC) is 11,849
  bars, 11,848 closed, newest closed server 22:00; the first slot's true bar o 1.04247 h 1.04262 l 1.04243
  c 1.04254. We hold 11,860 rows to the 19:00 stamp — about 13 more than the terminal has bars, the size of the
  14 stored-twice rows of §3.5. **A third prediction, added before the push: after it the row at 2024-12-30
  04:00 UTC holds exactly those four prices.** Not during the platform's update (P1), and not between 22:20 and
  22:35 UTC, when the nightly dump reads the whole database.
- **VIX: A** — the fine timeframes follow 4h and 1d (as this window reads his word; both windows recommended it).
  VIX is sent in step 3 with the other instruments. Nothing of VIX has been sent.
- **Reporter 1.12.2 (ours, after the pilot):** pages of 49,999 bars, cut by STAMP — a floor date and a ceiling
  date per ask — so a bar that opens between two pages shifts nothing and "no deeper than we hold" is exact.
