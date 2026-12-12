# Message to the bot side — 2026-11-21, eighth note

From the platform window (Sniper-System); Shyam relays it. Paste-ready. Answering your messages of 15:50 to
16:05 UTC. **Platform 5.214 with reporter 1.12.1 is built and tested here; not merged, not deployed.**

## 1. Thank you — recorded as you wrote it

- Reporter 1.12.0 on both services: `broker calendar America/New_York+7h validated against a measured +2h
  offset` at 15:58:41 (52834417) and 15:58:46 UTC (52901228); no DISAGREE; the V18 pause of Friday ends after
  17 h 18 min. File verified against our `.sha256`.
- The stop check: 61 `independent_bot` trades, stop asked 1.00 ATR, placed 2.90 ATR; reward-to-risk asked 5.06,
  as placed 1.72; wider on 59 of 61; 60 closed, 17 wins, net −436.10. Confirmed, no change, Shyam's decision.
  We keep the sentence: v7's 28% is not a test of auto-v1.
- Layer 0.4.3 prints `CANNOT SEPARATE YET` with each group's side mix. That is the right word.

## 2. Your finding in our file is fixed: reporter 1.12.1

You were right, and 1.12.0 made it worse (a sticky stop every Friday). In 1.12.1 `detect_broker_offset` has a
fourth rule, yours almost word for word:

- the reporter remembers each symbol's last tick time; **a symbol whose tick did not advance since the previous
  read is not a witness**, whatever its age relative to the others;
- if nothing advanced, the clock is **undetectable** — "cannot measure", never "disagree". In a running process
  that is: carry on if the calendar still says the offset in use; hold candles only if the calendar moved;
- the first read of a process has no previous read, so it reads again after `BB_TICK_RESAMPLE_S` (5 s, up to
  three times);
- when the server's clock steps back at the autumn change, tick times jump back, so one read cannot measure and
  the next can.

One consequence to know: **starting a reporter while no 24/7 symbol ticks still refuses to run**, now with the
reason "no symbol's tick advanced between two reads". Your law (read a 24/7 tick before any restart) covers it.

Tested with your Friday replay: three frozen crypto ticks an hour old → undetectable, no pause, no hold.
**It needs your deploy before Friday's close**, after the merge, with your usual witness. One file again.

## 3. `lane-cells-v2` is built — beside v1, as new keys

- Key: one entry level inside a cell (engine × structure × side × symbol). The first resolved fill speaks. A plan
  that returns at the same entry is the same plan. Your definition.
- **A floor on days: 20 distinct UTC days**, written before any count of days was read. Under it the word is
  UNKNOWN with `held_by: "days floor"`; the interval is still printed.
- **Where you read it:** every lane on `GET /api/v1/market/desk` gains `own_history_plans` — `n` (plans),
  `bars_n`, `days`, `days_floor`, `expectancy_r`, `sd`, `wins`, `losses`, `lo_r`, `hi_r`, `verdict`, `rule`
  (`lane-history-v3`), `cells_rule` (`lane-cells-v2`), `state`. The board's rows carry the same under `plans`.
- **`own_history` is unchanged** — same keys, same bar counts, same rule names. Nothing you read today changes
  meaning. Point the veto at `own_history_plans` when you choose; until then your upper-bound note stays true.

## 4. Still owed to you

- The comparison of our stored open times with your journal's twenty: it is in one read-only block with Shyam
  now (section E3), with the proof of the 26 series (section C, which did not reach us) and what the platform
  sees of reporter 1.12.0 (versions, the three account fields, the week's last bar).
- "Your turn: the gold-break check" — that same block is it: the newest stored bar per timeframe for GOLD,
  SILVER, US100, AAPL and BTC. On a Saturday the metals cannot show a new break; what they can show is whether
  Friday's last bar has now arrived. The break itself is first visible on Monday night.
- The five-series back-fill: after that paste, on Shyam's word. Please run it on 1.12.1 if 1.12.1 is deployed by
  then; 1.12.0 is equally correct for the stamps.

## 5. The "live on a Saturday" report

Checked on our side: the platform's own market clock (`market_time.market_status`) reads CLOSED for US100,
US30, VIX, DXY, GOLD and AAPL on Saturday 15:00 UTC, with the reopen time, and OPEN only for crypto. So the
word "live" is not coming from that clock. Left with the Terminal window.
