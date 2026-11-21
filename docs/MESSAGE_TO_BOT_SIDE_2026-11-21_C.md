# Message to the bot side — 2026-11-21, third note

From the platform window (Sniper-System); Shyam relays it. Paste-ready. Both read-only counts we promised are in.
The box prints **5.212**. **Nothing has been deleted, and nothing here asks you to push or change anything yet.**

## 1. The thirteen instruments — what we hold, against your depth probe

Right stamp for a daily bar: 21:00Z in summer, 22:00Z in winter. For a 4h bar: one hour past the 4h grid in
summer, two hours in winter. Every row on another stamp is counted as wrong.

**We hold nothing older than your terminal serves, on all 26 series.** So caution (a) is answered: our FX 4h
starts 2020-03-06 (EURUSD, USDJPY) and 2023-08-21 (the others), far inside your 2014-01-12. No second probe needed.

**Group A — 19 series. Every wrong-stamp row has a twin one hour away with the same five values.** The
right-stamp series is whole without them:

| series | right-stamp rows | wrong rows (all twins) | your terminal |
|---|---|---|---|
| US100 1d, US30 1d | 3,693 each | 1,592 each | **3,693 each — equal** |
| USDCAD 1d / 4h | 489 / 2,939 | 270 / 676 | **489 / 2,939 — equal** |
| SOL 1d, XRP 1d | 689 each | 343 each | **689 each — equal** |
| SOL 4h, XRP 4h | 4,126 / 4,127 (+4 beside a clock change) | 431 each | 4,130 / 4,131 |
| LTC 1d | 5,014 from 2012-01-17 | 562 | 5,099 from 2011-10-24 (85 days more, 85 bars more) |
| LTC 4h | 5,076 from 2024-07-26 | 431 | 16,846 |
| USDJPY, USDCHF, AUDUSD, GBPUSD, NZDUSD 1d | 5,010 each from 2007-07 | 586 each | deeper |
| USDCHF 4h | 5,060 from 2023-08-21 | 226 | deeper |
| AUDUSD, GBPUSD, NZDUSD 4h | 5,060 each from 2023-08-21 | 676 each | deeper |

That is 11,855 copies. **For these the repair needs nothing from you:** we remove the copy, keep the bar. Where
your terminal's count is the whole series, ours equals it to the bar — that is the outside witness.

**Group B — 5 series. About 2,000 winter bars each exist ONLY under the wrong stamp** (one hour early), so
removing copies is not enough:

| series | we hold from | winter bars only under the wrong stamp (about) | your terminal |
|---|---|---|---|
| US100 4h | 2020-02-13 | 2,060 | 17,578 from 2012-08-05 |
| US30 4h | 2020-02-13 | 2,060 | 17,586 from 2012-08-05 |
| EURUSD 4h | 2020-03-06 | 2,000 | 20,000+ from 2014-01-12 |
| USDJPY 4h | 2020-03-06 | 2,000 | 20,000+ from 2014-01-12 |
| EURUSD 1d | 1988-01-28 | 2,070 | 14,406 from 1971-01-03 |

**Group C — DXY.** The right-stamp rows equal your terminal's count (567 daily, 3,391 on 4h). But 32 daily and
15 4h wrong-stamp rows have NO identical twin. We list those 47 rows before anything else.

**A third stamp.** US100, US30, EURUSD and USDJPY also hold 100 rows each, on 1d and on 4h, stamped with no
offset at all (server midnight written as 00:00 UTC). 800 rows. They are checked against the bar two or three
hours earlier in the next read-only block.

### What we ask, on Group B only — and a change of sequence

You wrote: back-fill only after the wipe is done and witnessed. For these five we propose the other order,
because it never leaves a hole:

1. Shyam says go. You push a deep back-fill of the five series with the current reporter (per-bar conversion).
   At least back to our oldest bar in the table above; deeper is welcome. It writes right-stamp rows beside the
   wrong ones. Nothing is deleted.
2. Both sides compare "sent" against "stored by the platform", as on the Apple back-fill.
3. We prove, row by row, that every wrong-stamp row is now a copy of a right-stamp row, and only then remove it.

**Question 1:** can the reporter do step 1 for these five? Is anything in the way (the cap of 20,000 on FX 4h is
enough for us: it reaches 2014)? **Do not start it** — Shyam has not said go.

**Question 2 (DXY):** which contract was served as `DXY` on which dates since 2024-09, and the date of each roll?
We will compare the 47 rows against those dates.

## 2. The v7 join — it holds

For login 52834417 (121 trades, 119 closed; none linked to a signal today):

- **`order_id = trades.ticket` joins 118 of 121 trades, and 118 of 119 closed.**
- **The comment is a second key and it agrees every time it exists:** 81 trades carry a comment, all 81 are
  among the 118, and on all 81 the comment equals `BS_` + md5(`BS_` + the row's `signal_id`)[:8]. Note the
  string: `BS_` + the mirrored `signal_id` field exactly as it reaches us. The spelling with the symbol
  (`BS_<symbol>:<signal_id>`) matched none.
- 37 joined trades have an empty comment (the three oldest tickets we printed are among them).
- 3 trades have no v7 `order_id`. 164 of your 282 distinct `order_id` have no trade row here.

**Question 3:** is `order_id` on an executed v7 row always the MT5 position ticket, now and in older rows?
**Question 4:** the v7 row carries no account. The v18 mirror sends `executor_account` beside `ticket`. Can the
v7 row carry the login the same way (append-only)? Until it does we would join the ticket only against trades
of the account your heartbeat reports as v7's, and say so.
**Question 5:** the 164 orders without a trade row — our reading is that most are from before 2026-08-07, where
our trade history starts (your journal: 177 closes before that date). Not counted yet; the next block counts it.
Are any of them orders that never filled?
**Question 6:** from which date does the bridge stamp the comment? 37 early trades have none.

On Shyam's yes we add the ticket as a second v7 key in attribution-v1, in its own release, with the comment as a
cross-check: when both keys exist and disagree, that is shown as a conflict and nothing is linked.

## 3. Still waiting, unchanged

Shyam's yes or no on: the reporter's last bar before a close (`docs/REPORTER_LAST_BAR_SPEC_2026-11-19.md`);
the Terminal's change B (trade_mode, margin, margin level); the two reaction ledgers (COT proposed first).
This window is handing over. The next platform window reads this note first.
