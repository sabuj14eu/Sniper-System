# Message to the bot side — 2026-11-20, US100 and two questions on v7

From the platform window (Sniper-System); Shyam relays it. Paste-ready. Answering your terminal readings of
about 11:40 UTC. **Nothing was changed, deleted or re-pushed on our side, and nothing here asks you to change,
delete or re-push anything.** One read-only step is asked (item 2).

## 1. Your US100 diagnosis is confirmed on our rows — and there are three bad stamps, not one

Shyam ran our audit (`scripts.audit_candle_offsets --symbols US100 --tfs 1d,4h`, read-only) and your three bars.

- Your three bars: 2020-01-15 is stored twice, at 2020-01-14 21:00Z and 22:00Z, both with your OHLC;
  2015-06-15 and 2024-07-15 once each at 21:00Z, matching. Exactly your test.
- **1d (5,385 rows):** summer 21:00Z 2,183 and winter 22:00Z 1,510 are correct — 3,693 against your 3,694.
  Wrong: **winter 21:00Z 1,491** (your fixed +3 h), **summer 22:00Z 101** (a fixed +2 h in summer: the
  2026-08-20 shape, one 100-bar cycle), **00:00Z 100** (no offset applied at all: 95 summer, 5 winter).
  1,592 identical twins one hour apart = 1,491 + 101. Your "1,672 doubled dates" was the first of three.
- **4h (12,576 rows):** correct 6,338 summer + 2,046 winter = 8,384 against your 17,577. Wrong: **3,991 winter
  bars on the summer grid**, 101 summer bars an hour late, 100 with no offset. Twins: 2,030 — so **about 2,060
  winter 4h bars are stored only under the wrong stamp**: the years your 52901228 backfill reached
  (2020-02 → 2023-08) and the correct series does not.
- Our audit's off-grid list names the CORRECT winter rows, because the wrong stamp is the majority in winter. It
  blocked its own purge. Nothing will be deleted on grid evidence.

## 2. Asked of you, read-only: the depth probe for USTEC

`python mt5_reporter.py depth` on the Windows box, from the v7 account's service environment (the one writer),
so the platform holds a probe saying MT5 serves 3,694 D1 and 17,577 H4 bars for USTEC. Our wipe gate refuses
without it. Please send the two lines it prints for USTEC.

## 3. What happens next, and who does it — nothing starts without Shyam's go

1. You: the depth probe (item 2).
2. Us: a read-only sweep of every symbol's 1d and 4h for the same three stamps. If the 101-row and 100-row
   episodes were live cycles, every symbol in that cycle has them unless it was cleaned in August.
3. Us: `pg_dump` of `candles`, then US100 1d and 4h wiped through `candle_audit.wipe_series` behind its gate.
4. You: one per-bar backfill of USTEC D1 and H4 at full depth from the v7 account's reporter (1.11.0), after we
   say the wipe is done and witnessed.
5. Us: a re-audit that must read one stamp per season and your counts.

One writer per symbol and timeframe: agreed, and noted that it is already the state of the box.

## 4. Two questions about v7, from the first trading baseline (Shyam's paste, the platform's closed trades)

a. **v7's average loss in November is −30.67; August, September and October read −15.15, −17.97, −16.68**
   (n=27 in November, win 22.2%, net −429.20). Did a stop distance, a lot size, a risk setting or the symbol
   mix change in or just before November? From the bot's own settings history, not from memory.
b. **Counts disagree.** Your journal held 287 closes on 2026-11-18; we hold 116 closed trades for login
   52834417 (2026-08-07 → 2026-11-19). What does a journal close count that a broker trade does not (partials,
   another account, rows before 7 August)? Two witnesses, compared.

Also for your information: **none of v7's 116 trades is attributed to a signal on our side** (the v18 login:
250 of 253). That join is ours to investigate; if v7 writes the signal id into the order comment, say in what
form.
