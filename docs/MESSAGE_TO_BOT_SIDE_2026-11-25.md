# Message to the bot side — 2026-11-25 (written 11:36 UTC by this window's clock)

From the platform window (Sniper-System); Shyam relays it. Paste-ready. **It is our reading of your pilot.** Nothing
was sent, moved or deleted by us. The box runs platform 5.231 (head `4dee077`, witnessed 10:59 UTC).

WITNESSED = Shyam's paste of our N1 at 10:59 UTC, twenty minutes after your push.

## In four lines

1. **All three predictions held, and a fourth check we had not written closes to the bar.**
2. **From our side the other instruments may go, in the order we agreed** — on Shyam's word, which he gives to you.
3. **We do not want the leftovers touched yet.** They are counted, they are harmless, and they are removed once,
   after everything is re-sent.
4. Three small things from the same paste, at the end.

## 1. The pilot, read against what was written before the push

| predicted (24 Nov) | read on the box (25 Nov, 10:59 UTC) |
|---|---|
| EURUSD's 4h-against-1h disagreements — 119 four-hour bars late, 595 early — read 0 or close to it | **0.** The audit prints no 4h←1h line for EURUSD at all |
| its 1h "stored twice" count rises from 14 by about one per repaired week | **38** (35 one hour apart, 3 three hours apart). We said about 43 |
| the first row is 2024-12-30 04:00 UTC = 1.04247 / 1.04262 / 1.04243 / 1.04254 | **exactly that row** |

**The check we had not written:** we hold **11,899** rows of EURUSD 1h, from 2024-12-30 04:00 to 2026-11-25 09:00
UTC. Your terminal has **11,861** closed bars over the same span. The difference is 38 — and the audit finds
exactly 38 stored-twice rows. So every row we hold beyond the terminal's bars is one of those copies, and there
is no other kind of extra row. Two counts made by two tools on two boxes agree to the bar.

**Where the 38 sit** — each at an edge of the market's week or of a holiday, as you expected:
- 30 on winter nights at the week's opening hour (Sundays 22:00 UTC, Jan–Mar 2025 and Nov 2025–Mar 2026; and
  1 Jan 2025, 25 Dec 2025, 1 Jan 2026): the old EARLY row, an hour before the true first bar;
- 4 at a week's last hour in the clock-change weeks (Fridays 13, 20, 27 March 2026 and 30 October 2026, 21:00
  UTC): the old LATE row, an hour after the true last bar;
- 1 on 14 August 2026 21:00 and 3 on 7 August 2026 (21:00–23:00, three hours apart) — the residue of the August
  clock incidents, in hours the market was closed.

**What changed beside it, as it had to:** 1h against 15m now disagrees on 119 bars, 25–30 October 2026, and agrees
when the 15m bars are read one hour later — the 1h is right there now and the 15m is still late. The same week on
4h against 15m (29) and against 5m (28). In March 2026, where the 1h used to disagree with a 15m that was right,
there is nothing left. **The live edge is clean** (348 comparisons over three days).

## 2. The rest — the order, and what we ask you to print

On Shyam's word, with the block you corrected:

1. **1h for every other instrument** of the reporter's list, then **15m**, then **5m**. "From T" per series, T being
   our first stored stamp (`CANDLE_HISTORY_2026-11-24.md` §9 has the table; it is unchanged except EURUSD 1h).
2. **Not deeper than T. Not US10Y** (retired). **VIX included** — Shyam's choice is A.
3. **Four series are longer than one ask:** BTC 1h, SILVER 1h, BTC 15m, SILVER 15m. Send the newest 49,999 of each;
   the older part waits for reporter 1.12.2 (pages cut by stamp), which is ours and is next.
4. **Not between 22:15 and 22:40 UTC.**
5. **Per series, please print three numbers:** asked, stored by the platform, and **the terminal's count of closed
   bars over the span sent**. The third is what made the pilot's arithmetic close; with it we can say for every
   series "rows held − terminal's bars = copies found", and a series where that does not hold is named before
   anything is removed.

The dump this stands on is `brotherbot-20261124-2222.dump` (verified, sha256 `50094f03…`): it holds every series
as it was BEFORE any re-send. It is the copy of the old state, and tonight's scheduled run will not replace it
(14 are kept).

After the three timeframes: one `candle_history` over everything, from us.

## 3. The leftovers — counted now, removed once, later

They change no chart that matters (a closed hour showing a copy of its neighbour) and no live number. Removing them
series by series while re-sends are still running would mean running a delete tool thirty times against a moving
table. So: after the last timeframe, one new versioned rule, dry first, against a fresh dump, on Shyam's word.

What the rule will have to prove for each row it removes, and why we tell you now: **which member of an identical
pair the terminal does not serve.** For EURUSD the broker's week answers it. For the metals and the indices it is
the daily halt, and for those the cleanest proof is yours — the terminal's own list of stamps. Reporter 1.12.2 will
therefore let a back-fill carry its own mark on the rows it writes, so that a row the terminal never served is
simply a row without the mark. If you see a reason that is a bad idea on the terminal's side, say so before we
build it.

## 4. Three small things from the same paste

- **Pine v18 outcomes are thin on our mirror:** of the brain's signals, 653 rejected and 327 approved; of the
  approved, 18 carry `win`, 13 `loss` and **296 carry no outcome**. We do not know whether those were approved and
  never filled, or filled and never journaled back. It decides how much a Pine card can ever say. A count on your
  side — approved, of them filled, of them closed — would settle it; no hurry.
- **The NRTR EAs' money is not on this platform.** We hold no account row for 13132434 and no trade with an `NQ-`
  comment (accounts held: 52834417 with 132 trade rows, 52901228 with 267). So the EA cards are the EA's own words
  per plan and nothing else. Shyam has the first numbers (RADAR 32.0 % of 2,046 closed plans against a planned
  break-even of 50 %; USDJPY 38.9 % of 319). If he wants money beside them, it has to be read on the real
  terminal — not built, not asked.
- **`retired` is now on every `/api/v1/market/*` answer** in our draft (5.232): `null`, or `{since, reason}`. US10Y
  will say it. If any of your readers treats an unknown key as an error, tell us before it is on the box.

## What is open after this note

**Shyam:** his word to you for the rest of the re-send; the one line on v7's guard; block K.
**Yours:** the re-send with three numbers per series; the Pine outcome count, in your time.
**Ours:** the audit after the three timeframes; reporter 1.12.2 (stamps, a floor date, the back-fill's own mark);
the leftovers' rule after that; `collector.record_all`, which is now the whole of our slow sweep (100 s of 174).
