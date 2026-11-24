# Message to the Terminal window — 2026-11-24

From the platform window (Sniper-System); Shyam relays it. Paste-ready. The box prints **platform 5.225 in
production mode**; 5.226 is merged and its line is with Shyam. Your acceptance run of today read 4,317 checks,
0 FAIL. **Nothing below is urgent and nothing is broken on your side that we know of.** Shyam's direction of today:
the next focus is performance (§4).

## 1. What changed on the platform that you can meet

- **Production mode.** `/api/docs`, `/redoc` and `/openapi.json` now answer 404; `/metrics` 401; the application
  sends `Strict-Transport-Security`. If the Terminal reads any of the three documents, it must stop.
- **Accounts (5.223).** Only an APPROVED account's session and API key work; a non-admin opens an allow list of
  pages. `/chart/candles.json` and `/chart/levels.json` are on that list — that is what we owe you, and the
  security verification asks both as a standard account on every run.
- **Still open, yours to settle with Shyam:** the Terminal shows its key owner's accounts to every approved user
  who opens it. With five accounts, three of them Shyam's own, it is not a leak today; it becomes one the day a
  stranger is approved.

## 2. Candle history — what your charts show today

`docs/CANDLE_HISTORY_2026-11-24.md` (in Sniper-System) has it in full. For a chart:

- **1d and 4h: repaired** (21–22 Nov), unchanged since.
- **1h (and very likely 15m and 5m) in the clock-change weeks of each year** — three weeks of March, one of
  October–November — are stamped ONE HOUR LATE against 4h. EURUSD, USDJPY, US100 and US30 also carry a winter 1h
  history one hour EARLY. A 1h chart of those weeks, laid beside a 4h chart, is an hour out.
- **The last three days are clean on all 30 instruments.**
- VIX, 11–16 November: the 1h and the 15m series hold different prices for the same hours (the contract roll).

Nothing is being corrected yet; the correction will be a re-send by the bot side and the removal of proven copies,
on Shyam's word. **If you want to say it on the chart** — a quiet label on those ranges, "history before 1 Nov is
being re-verified on this timeframe" — the ranges are the report's §3.1 and §3.2. Your SERIES FAULT reading on 1d
needs no change.

## 3. One question about a slow route

`GET /api/v1/evidence/context?symbol=&lane=` answered slowly twelve times in three hours today. Does the Terminal
call it, and if so how often and for how many symbols at once? We will profile it before changing anything; if
the Terminal asks it per symbol on every refresh, a slower cadence on your side is the cheapest fix there is.

## 4. Performance — what would help Shyam read it in the Terminal

His words today: "till now this project win rate 28 %". Our files say that figure is `auto-live-v1`, 60 trades,
28.3 % wins against a break-even of 41.4 %; that route is paused and `lane-live-v3` has run on demo for a few days.
If the Terminal shows a win rate, three things keep it honest, and the platform already computes all three — please
QUOTE them rather than computing a second truth:

1. **By source, never pooled** — `GET /api/v1/trades` carries `sender`, `sender_state`, `ticket` and `signal_id`;
   the `/sources` cards are the platform's own cut.
2. **With n and the Evidence Law label beside every rate** (under 20 closed trades: "luck"; under about 100:
   "too few to judge").
3. **With the break-even rate beside the win rate** (it depends on the average win and loss in R; a 28 % win rate
   is a loss at 1.4 R and a profit at 3 R).

No change is asked of you until Shyam says which of these he wants on the screen.
