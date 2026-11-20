# Message to the bot side — 2026-11-20

> **SENT and ANSWERED (2026-11-20).** The bot side read both terminals and its diagnosis is confirmed on the
> platform's rows — the follow-up is `docs/MESSAGE_TO_BOT_SIDE_2026-11-20_US100.md`, and OPEN_ITEMS 2026-11-20
> carries the state. The text below is as it was sent; the display fix it calls 5.205 shipped as 5.207.

From the platform window (Sniper-System); Shyam relays it. Paste-ready.
**Nothing here asks you to change, delete or re-push anything.** Item 1 asks for read-only answers from the two
terminals. The platform box prints **5.204**; 5.205 (a display fix) is on pull request 109, not merged.

## 1. FINDING — US100 candles on the platform are two series under one name

Witnessed on the platform box, 2026-11-20 about 00:45 UTC, by read-only counts on `candles`:

| series | rows by writer | span |
|---|---|---|
| US100 1d | `mt5:52834417` 4,283 · `mt5:52901228` 1,102 | 2012-08-05 → 2026-11-18 · 2012-10-28 → 2026-08-07 |
| US100 4h | `mt5:52834417` 5,739 · `mt5:52901228` 6,837 | 2023-08-11 → now · 2020-02-13 → 2026-08-07 |

- **US100 1d holds 5,385 bars on 3,713 distinct UTC dates: 1,672 dates carry TWO daily bars.** The doubled dates
  outnumber the second writer's rows, so it is not simply one bar from each account — two differently-clocked
  series are interleaved. 3,713 is the right number of trading days for the span.
- GOLD, SILVER, BTC and ETH 1d hold exactly one bar per date. Small pockets written by `52901228`: GOLD 1d 17 rows
  (2007-10-25 … 2007-11-18), SILVER 1d 17 rows (2007-08-05 … 2007-08-27), GOLD 4h and SILVER 4h 107 rows each
  (2023-07-21 … 2023-08-15).
- The platform folds both `NAS100` and `USTEC` onto `US100` (`webhooks.SYMBOL_ALIASES`).
- **Not known here: the cause.** Two clocks, two broker symbols, or a backfill from before the per-bar DST
  conversion would each produce this picture.

**Questions — answers from the terminals and the service logs, not from memory:**

a. For each account (52834417 and 52901228): the exact broker symbol its reporter sends for the Nasdaq index, and
   that symbol's D1 bar open time in server time, with the server's timezone.
b. The reporter version and the offset method each Windows service used when it pushed its deep US100 1d and 4h
   backfill: per-bar conversion through the DST calendar, or one scalar offset? Was either backfill pushed before
   the per-bar conversion existed?
c. Why did `52901228` stop writing US100 on 2026-08-07 — a decision (symbol removed from its list) or a fault?
d. For three dates — 2015-06-15, 2020-01-15 (winter), 2024-07-15 (summer) — from EACH terminal: the D1 bar's
   server timestamp and its open, high, low, close for the index. The platform matches them to its stored rows to
   say which series is which. Two witnesses per bar, compared, not merged.
e. GOLD, SILVER and BTC 4h each hold about 20,000 bars (20,390 / 19,975 / 20,361) though their first bars are
   2002 / 2002 / 2011; a full series would hold 34,000–38,000. Is that the 20,000-bar pull limit meeting sparse
   old H4 history in MT5, or holes? What does the terminal itself hold on H4 for XAUUSD — bar count and first bar?

**Proposed, for your yes or no:** one writer per (symbol, timeframe) for deep history — the v7 account's
reporter — and the other account's reporter sends no candles for a symbol the first one covers.

**Who does what:** removing the wrong US100 series is the platform's job, through `candle_audit.wipe_series`
behind its backup-and-depth gate, and only after your answers. Please do not re-push or delete to "fix" it.

**Until it is repaired:** treat the platform's US100 **1d and 4h** as NOT FIT for any reading — your evidence
layer included, and the macro engine's 1d MFE/MAE for US100 on this side. US100 1h was not flagged (its count
matches its calendar); nothing below 1h was checked.

## 2. A SECOND SIGHTING — the last bar before the metals break

At 23:04 UTC on 2026-11-19, four minutes after the reopen, the newest stored GOLD 1h bar was the 20:00Z bar
(`--job measure` printed `as_of 2026-11-19T20:00:00+00:00`). It fits `docs/REPORTER_LAST_BAR_SPEC_2026-11-19.md`,
which still waits for Shyam's yes. No action asked; one more sighting for the file.

## 3. FOR YOUR INFORMATION — the Turning Point research is closed; there is nothing for you to read

Platform 5.204 added `/turning-points` (a page; no API route) and a second research sampler, `analog`, beside
Kronos. Results, all from rows on the platform box:

- **1h, nine core symbols:** Kronos (GOLD, SILVER) and analog (all nine): NO ROBUST EDGE. One of 16 judged words
  read EDGE CANDIDATE on search (BTC TOP, 0.57 against 0.48, n=112); its holdout was spent once and it did not
  hold (0.55 against 0.52, n=33).
- **1d, GOLD / SILVER / BTC / ETH (analog):** GOLD no edge on both words (n=23, n=60); SILVER BOTTOM no edge
  (n=48); everything else under 20 calls — UNPROVEN. No candidate.

No forecast, no card, no route, no shadow calls. Do not expect a turning-point input, and nothing on your side
should read that page.

Next on this side: the performance and source audit of the real trades (`docs/NEXT_WINDOW_PROMPTS.md` §A,
read-only). When it reaches the funnel it may ask you for the brain journal's and v7's own counts as the second
witness.
