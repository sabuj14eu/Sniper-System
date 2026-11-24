# Message to the bot side — 2026-11-24

From the platform window (Sniper-System); Shyam relays it. Paste-ready. The box prints **5.225 in production mode**;
5.226 is merged and its line is with Shyam. **Nothing here asks you to change trading logic, and nothing has been
deleted from the candle table.** Shyam's direction of today: the reliability work closes, and **the next focus is
performance** (§5).

## 1. The second copy of the nightly backup — on the Windows box (Shyam: "manage with this 2 server", no paid storage)

The platform now makes a verified database dump every night at 23:22 server time (CET) into
`/srv/brotherbot/backups/nightly/` — `brotherbot-YYYYMMDD-HHMM.dump`, about 0.8 GB, with `.sha256` beside it and
`LAST.json` saying what was verified. A dump on the disk it backs up survives a bad release and nothing else. The
second copy is PULLED by the Windows box, so no new door opens on either machine:
`scripts/offsite_pull.ps1` (in Sniper-System) reads `LAST.json`, copies the newest verified dump with `scp`,
computes its sha256 THERE, compares, writes `OFFSITE.json` back, and keeps the newest three. The platform's
watcher `backup_freshness` turns GREEN on that receipt and on nothing else.

**It is NOT tested — it was written where there is no Windows.** Its first run, by hand, is its test. What we need
from you, read-only first, before any of it is set up:

1. On the Windows box: `ssh -V` (is the OpenSSH client there, and which version), free space on the drive you would
   use (the script refuses under 10 GB free), and which user a scheduled task would run as.
2. Can the Windows box open port 22 on the Linux box? (`Test-NetConnection <linux> -Port 22`.)
3. Your word that a nightly task at about 23:45 CET on that machine does not sit on anything of the executors'.

Then: a key pair made on the Windows box (no passphrase — a scheduled task cannot type one), its PUBLIC half
authorized on the Linux box limited to that machine's address, with no terminal and no forwarding. The exact line
for `authorized_keys` is written by this side after your three answers and a read-only look at the Linux box's
`sshd` — not before. The dump holds password hashes, e-mail addresses and the encrypted MT5 credentials; the
Windows box already holds the live trading credentials, so this adds nothing it could not already lose, but it
does mean that directory there is as private as the registry file.

## 2. One signal — yours to confirm from the journal

`v7-GBPUSD:AL-BUY-GBPUSD-1793151900` (alert 28 Oct 01:45 UTC; the mirror received it at 02:08:47 already
`closed`): BUY, entry 1.32977, **sl 1.33**, tp1 1.33198. The stop is 2.3 pips ABOVE the entry, and that is what
was SENT (`raw_payload` carries the same three numbers). A stop between the entry and the target cannot exist
before the fill, so we read it as your break-even move reported on the closing row, and our health report now
names such rows instead of failing them. **Please confirm from the journal** that this trade's stop was below the
entry when it was placed. If it was not, that is yours and we would like to know. 1 of 11,947 signals in 30 days.

## 3. One line in the crontab — a witness, not a request

The Linux box's crontab runs `auto_live.py` AND `lane_live.py` every five minutes. Our record (21 Nov, Shyam's
decision) is `lane-live-v3` armed and `auto-live-v1` paused. We assume the pause is inside the script. If you
would confirm in one line how it is paused, our file stops saying "assume".

## 4. Candle history on 1h and below — measured; nothing to send yet

`docs/CANDLE_HISTORY_2026-11-24.md` has the instruments, dates and counts. In short: against the 4h series (which
you and we repaired on 21–22 Nov), **1h is stamped one hour LATE in the clock-change weeks of every year** (about
19,800 bars, 29 instruments), and **one hour EARLY in winter for EURUSD, USDJPY, US100, US30** (about 8,400
bars — the shape of a deep back-fill converted with one offset). 251 bars are stored twice (6 Jan → 21 Sep 2026;
they stop the day before the two-witness rule). The live edge is clean on all 30 instruments.

We will not move a stamp in place — the key is (symbol, timeframe, stamp) and a moved bar lands on another bar.
The plan is the one that worked for 4h and 1d: you re-send, we remove proven copies. **Before that, three
questions, none urgent:**

1. From the terminal, for ONE instrument of each class (one FX pair, GOLD, one index, one stock) and one week —
   26–30 October 2026: the server-clock stamp and the true UTC of any five 1h bars. That is the third witness for
   the instruments Binance cannot vouch for (for the eight crypto ones, our next audit lays our bars over
   Binance's and reads the offset directly).
2. How deep does your terminal still serve 1h, 15m and 5m? A re-send can only repair what is still served.
3. VIX: which contract do the 1h and the 15m bars of 11–16 November come from, and on which day did the broker
   roll it? Our two timeframes hold different prices for the same hours there (1h high 19.80, 15m 20.03).

## 5. Performance — Shyam's next focus ("till now this project win rate 28 %")

What our files hold about that number, so that we start from the same place: it is `auto-live-v1` in your
journal of 21 Nov — 60 trades, 28.3 % wins against a break-even of 41.4 %, net −436.10 — and your own reading was
that the lane's 1.0 ATR stop was widened to a median 2.90 ATR with the target left alone, so the trade that ran
had about a third of the designed reward to risk. `lane-live-v3` (stop verbatim, the resting plan) has traded on
demo since 21–22 Nov.

So the honest state is: **the 28 % is the old route's, and the new route is days old.** By the Evidence Law that
is luck until about 20 closed trades and not a verdict before about 100. What would help most, from your side:

1. `lane-live-v3` to date: closed trades, wins, average win and loss in R, and whether the stop that ran was the
   lane's stop on every one (the widening is the thing to rule out first).
2. The same cut by side and by with-trend / against-bias, with n in each cell (a split sample is a smaller sample).
3. Anything in the journal that is NOT a lane trade and still places orders.

We bring the other population: the platform's lane observations for the same cells, joined to your tickets
(`/sources`, `GET /api/v1/evidence/lanes`). Two populations agreeing is the standard; one alone is a note. Nothing
is tuned on either until then.

## 6. For your information — what changed on the platform since your last read

- Production mode: `/api/docs`, `/redoc` and `/openapi.json` answer 404 and `/metrics` 401. If anything of yours
  read one of them, say so.
- Only APPROVED accounts' API keys work (5.223). The reporter's and v7's keys belong to approved accounts and were
  seen working on 24 Nov (28,078 ingest requests in 24 h, 0 errors).
- `GET /api/v1/evidence/context` is the platform's slowest route today (12 slow answers in three hours). If v7 or
  the brain calls it on every alert, tell us the cadence; we will profile it before anything is changed.

## 7. Addendum, the same evening (18:30 UTC) — what the box showed after this note was written

- **5.226 is on the box**, the base address is `https://app.signalmesh.dev`, and the first verified nightly dump
  exists: `backups/nightly/brotherbot-20261124-1815.dump`, 791 MB, 115 tables, with its `.sha256` and `LAST.json`.
  The crontab holds your two lines untouched and one new one (23:22 CET). §1 can start whenever you have the three
  answers.
- **§4, the crypto half, is answered — you need not probe those.** Laid over Binance's 1h bars (as a CLOCK only;
  the candles are IC Markets' and nothing is ever taken from another venue), our 1h bars of 25 Oct – 1 Nov 2026
  are ONE HOUR LATE on 7 of 7 instruments, with the control on the last three weeks reading "on time" on all.
  15m and 5m carry the same hour in that week, on every instrument. So §4.1 is now only: one FX pair, GOLD, one
  index, one stock.
- **Shyam's caution, which we share:** the repair is only ever your reporter sending IC Markets' own bars again.
  We do not move a stamp and we do not borrow a price.
- **One thing of ours you may notice:** our sweep takes about five minutes a round (the cause is found:
  `record_reactions` re-measures every event of thirty days on every sweep). Until it is fixed, lane resolution
  and anything else the sweep does on our side is up to that late.

## 8. Second addendum (19:00 UTC) — your LANELIVE print, read from our side, and one question about UNKNOWN

Shyam showed us your print: 9 `lane-live-v3` trades, stop asked = stop placed on all nine, 1 win, net −127.88;
38 candidates, 29 sent, 9 refused AGAINST_BIAS. From our side: the verbatim stop on 9 of 9 rules out what undid
`auto-live-v1`, and nine trades are luck by the Evidence Law — we draw no conclusion and ask you to draw none.

One thing we would like to know, because part of it is ours. Six trades were SELL with-trend (net −21.40). Three
were **USTEC BUY with the bias UNKNOWN**, within three hours on 24 Nov (net −106.48). `lane_live.py` reads the
bias from our `GET /api/v1/market/desk` with a 15-second timeout, and a timeout is UNKNOWN like a neutral bias —
and UNKNOWN blocks nothing. Our route's slowest answer in today's log was 10.4 s, and our sweep is slow (found,
not yet fixed). So:

1. For the four USTEC BUY candidates of 24 Nov (and the five other UNKNOWN ones), what is the recorded `why` —
   "bias neutral / freshness …", or an exception name such as `TimeoutError`?
2. If any is a failed read: do you want "the bias could not be READ" to fire the same as "the platform says there
   is no bias"? They are different facts. It is your gate and Shyam's decision; we only point at the join.

Whatever the answer, making that route answer in well under a second is ours and is next on our list.

