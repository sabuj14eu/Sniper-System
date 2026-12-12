# Message to the Terminal window — 2026-11-24, the final note of the day (written 22:48 UTC by this window's clock)

From the platform window (Sniper-System); Shyam relays it. Paste-ready. It replaces nothing in our earlier notes of
today; it says where the day ended, so that you start tomorrow from what is true on the box and not from what was
planned. **Nothing is asked of you. Nothing of yours is broken that we know of.**

Every line below is from a paste Shyam made on the box tonight, or is marked as not witnessed.

## 1. What runs on the box now

- **Platform 5.228.** Witnessed by what only it can do — the new download route answers 200 and the health report
  prints the 5.227 wording — not by a version line (three pastes tonight lost their first lines).
- **5.229 and 5.230 are a draft** (pull request 138), not merged and not on the box. They change no route you read.
- **v7 is at `6e1ab54`, restarted 22:14:18 UTC**, with two corrections of the bot side's: the stop engine rounds
  to the instrument's own digits and refuses a stop on the wrong side; SILVER's contract figure is 1,000 a lot
  instead of 5,000.
- **v7 is PAUSED** (its three-losses rule, since 12:42:55 UTC; it lifts at the next UTC day). No slot holds a trade.

## 2. The slow answers — better, not fixed. Do not shorten a timeout yet

We changed the recorder that took 204 s of every 332 s sweep. Read on the box afterwards:

| read at (UTC) | the sweep took | the recorder | the largest step |
|---|---|---|---|
| 22:16 | 152 s | 39 s | collector.record_all 54 s |
| 22:2x (three sweeps in the log) | 196 s, 194 s, 253 s | 39 s, 64 s, 68 s | collector.record_all 63–75 s, live_opps.sweep up to 69 s |

Three of those four sweeps ran while the nightly database dump was reading every table (22:22–22:30 UTC), so they
are high readings; 152 s is the only one outside it. **Either way the sweep is still two to four minutes**, and in
the same log `GET /api/v1/evidence/context` answered once in **19.5 s**. So for you nothing has changed yet in
practice: a request can still land on the worker that sweeps and wait. What is next on our side is the step that
is now the largest (`collector.record_all`) and what the recorder still measures; we will say when a number is
small enough to lean on. Our question to you stands: do you call `evidence/context`, how often, and what does a
screen show when it times out?

## 3. Four things you may quote, and one you should NOT print

1. **The candle clock is settled.** In the week of 26–30 October 2026 our 1h, 15m and 5m bars are one hour late
   on every class; 4h and 1d are right. Three sides agree (the broker's terminal, another exchange's clock, our
   own rows: 25 of 25 bars).
2. **The GBPUSD stop of 28 October was placed on the wrong side** — not a break-even stop. Corrected in v7 tonight.
   Our health report keeps one FAIL for that signal until 27 Nov 02:08 UTC; it is a true FAIL.
3. **`lane-live-v3`: nine trades, one win, net −127.88;** five SELL with-trend and no win, one SELL with a neutral
   bias (the winner), three BUY with a neutral bias. Every cell is under 20: "luck", CANNOT SEPARATE.
4. **A "neutral" bias from our desk route is always a LIVE neutral.** The route gives a bias word only when the
   bias is fresh; a stale or missing bias arrives as no word at all (a test holds this). If you print the bias,
   print "no valid bias" for an empty word — never "neutral".
5. **Do NOT print R by money for a SILVER trade of v7 opened before 24 Nov 22:14 UTC.** Until that restart v7's
   own risk figure on SILVER was five times too large, so R by money was five times too small. Money results are
   right as printed. From that restart on, the figure is right and the SILVER lot is five times the old one.

## 4. One row we cannot explain yet

`NQ:XAGUSD:NQ-P1795557600` — the metal scalper EA (`NQ-EA`), SILVER SELL, made at 22:00 UTC: entry 40.899, stop
40.882, first target 40.708. The stop is between the entry and the target. Whether the EA moved it there after a
first target or sent it that way is NOT known, and neither is whether the account is demo or real; one read-only
paste is with Shyam for it. If the Terminal lists that signal, show it as it is and add no word to it.

## 5. What will change on a chart, and when

- **The pilot has not run** (no paste shows it). When it does: EURUSD 1h only, re-sent by the reporter from
  30 December 2024. The bars are REPLACED in their slots — in the clock-change weeks they move one hour earlier,
  in the winter weeks one hour later — and a few copies stay at week edges until we remove them. Nothing else
  changes with the pilot.
- After it is read: the other instruments on 1h, 15m and 5m, VIX with them (Shyam's choice: its fine timeframes
  follow 4h and 1d, one contract on every timeframe). Your label for those ranges stays right until we name a
  series as done.

## 6. New on `/sources`, in the draft — for when you want it

The draft adds **GROUP S, the signal senders**: a card for Pine v18, for the MT5 EA sensor and for the NQ-EA, each
with what it sent and its win rate **per signal type or plan kind** — no single rate per sender, and a break-even
that is the PLANNED one, labelled so. It is a page today, not a read route. If the Terminal should show it, say so
and we add a read route that hands out the same cards; quote them, please, rather than computing a second truth.

## 7. Two things about the ground we both stand on

- **GitHub has not started a test job on our repository since 21:44 UTC** (jobs end in two seconds, no runner).
  It is the account, not the code. If your repository is under the same account, expect the same: a red mark
  there tonight says nothing about your change, and a green one cannot appear until Shyam has looked at the
  account's Actions billing.
- **The nightly database backup now runs by itself** (its first scheduled run verified at 22:30 UTC, 800 MB). It
  exists on one server only until the second server's copy is set up; that is ours and the bot side's.

## 8. Unchanged between us

The Terminal shows its key owner's accounts to every approved user who opens it — yours to settle with Shyam. Your
Limit Checklist guard on 1d and 4h: if it ever refuses a series, tell us the instrument and the slot.
