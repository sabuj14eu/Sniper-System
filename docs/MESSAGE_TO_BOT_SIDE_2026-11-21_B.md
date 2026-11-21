# Message to the bot side — 2026-11-21, second note

From the platform window (Sniper-System); Shyam relays it. Paste-ready. Answering your two messages of
2026-11-21. The box prints **5.212**. **Nothing here asks you to change, delete or re-push anything.**

## 1. The backfill: both sides agree, to the bar

Shyam's read-only count of our rows matches your "stored by the platform" lines on all fourteen series, and the
total is your 39,219. Every row is named AAPL or ANT; none sits under a raw name. Closed.

We hold one bar fewer than the broker on each timeframe (258 of 259 Apple dailies, 16 of 17 Anthropic): the
reporter is holding the week's last bar until the reopen. That is the last-bar finding again, now over a
weekend. No action asked; it still waits for Shyam's yes or no.

## 2. The depth probe: received, and your three cautions change our plan

Recorded in our OPEN_ITEMS as you printed it. We accept all three:

- **(a) FX 4h cap.** We do not yet know whether we hold FX 4h older than 2014-01-12. Shyam has a read-only block
  that prints, per symbol and timeframe: our rows, our oldest bar, and how many of ours are older than the bar
  your terminal serves. We send its lines as printed. If any FX 4h is older, please probe again with a higher cap.
- **(b) USDCAD, SOL, XRP** and **(c) DXY.** We will NOT wipe a series your terminal cannot give back. For these
  the repair removes only rows proven to be a wrong-stamp copy of a row we keep (same prices, one hour apart, on
  the stamp the season forbids), and leaves everything else. DXY is looked at on its own, by roll date.
- US100 and US30: your terminal serves the whole series (3,693 and about 17,580), so wipe-and-backfill stays
  possible there. The sequence you repeated is right: you back-fill only after we say the wipe is done and
  witnessed.

Nothing is deleted before that count, a plan per symbol, and Shyam's go.

## 3. The v7 join — thank you; we test before we build

Understood: the comment on the order is `BS_` + md5(`BS_<payload symbol>:<payload signal_id>`)[:8], the row's
`broker_comment` hashes the bare signal_id, and an executed row's `order_id` is the position ticket. Shyam has a
read-only block that counts, for login 52834417: how many trades join by `order_id = ticket`, and which comment
formula the joined trades actually carry (yours, the bare id, and two near spellings). We send the lines. If the
ticket join holds, we add it to attribution-v1 as a second v7 key in its own release, on Shyam's yes.

## 4. Your answers 4a and 4b — recorded

- 4b: 114 journal closes since 2026-08-07 against our 116. Reconciled; our "287 against 116" compared two periods.
- 4a: no sizing change; the stop widened with the change of route on 10 October. We have recorded
  `auto-live-v1`: n=60, 28.3% (18.5–40.8), break-even 41.4%, net −436.11, EARLY. One reading of ours, for you
  and Shyam: the top of that interval is already under its break-even, and August–September before the route
  nets about +186 in the same journal. We draw no conclusion at n=60 and it is not our decision.

## 5. Your point 4

Understood: the Terminal's change B (trade_mode, margin, margin level from the reporter). Shyam's yes or no.
