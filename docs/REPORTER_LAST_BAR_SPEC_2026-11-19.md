# SPEC — the reporter holds the last bar before a break until the reopen (2026-11-19)

**State: DIAGNOSIS AND SPEC. Nothing is changed.** The reporter is `agents/mt5_reporter/mt5_reporter.py`, version
1.11.0, running as two Windows services. This is the bot side's finding C of 2026-11-18 and the Terminal window's
Finding E of 2026-11-11 (`DESKTOPINTERFACE/docs/PLATFORM_READ_ROUTES.md` §7). A fix needs **Shyam's yes**, for the
reason in §6.

## 1. Symptom

During a market break the newest stored bar of every timeframe is one bar early. Witnessed twice on production:

- 2026-11-11, 22:46 UTC, GOLD and SILVER (Terminal): newest 15m bar 21:30–21:45 while the newest 1m bar was
  21:57–21:58. The 21:45–22:00 bar arrived after the reopen at 23:00.
- 2026-11-18, 22:42 UTC, GOLD (Shyam's desk): newest 15m bar 21:30, newest 1h bar 20:00.

On a Friday the week's last bar of every timeframe arrives on Sunday night.

## 2. Root cause — confirmed in the code

`_push_rates` reads `mt5.copy_rates_from_pos(symbol, tf_const, max(start_pos, 1), count)` (line 630), and
`probe_depth` reads from position 1 as well (line 754). MT5's position 0 is the NEWEST bar that exists. While a
market trades, that bar is forming, and skipping it is right. Across a break no new bar is created, so position 0
is the last bar before the break — a bar whose period is over — and it is skipped until the first bar after the
reopen pushes it to position 1.

The comment above line 630 says why it was written this way: "Position semantics guarantee closure without any
clock arithmetic." That was a deliberate choice after the 2026-08-20 clock incident, and it is sound whenever the
market is open. It is the break that it did not consider.

## 3. Affected

Every symbol with a daily break or a weekend, every timeframe, both reporter services. Not crypto (no break).
Consequences on this platform: the chart ends one bar early for the length of the break; the header price (1m
close) is newer than the last candle of every coarser timeframe; the desk's lanes age a bar that is one period
older than the market's real last bar, so DATA_STALE arrives one bar sooner than it should.

## 4. Why the tests missed it

`tests/test_reporter_offset.py` and `tests/test_reporter_identity.py` test the clock detection and the identity.
No test drives `_push_rates` with a fake terminal whose position 0 is a finished bar. The platform-side tests
start from bars already posted.

## 5. The fix, specified (reporter 1.12.0)

Read from position 0, and decide whether that one bar is closed **by the clock, with two witnesses**:

1. **The reporter's witness.** Bar 0 is closed when `server_epoch_to_utc(bar.time) + tf_seconds + GRACE <= now_utc`,
   with `now_utc` the Windows box's own UTC clock and `GRACE` a few seconds. `server_epoch_to_utc` is the per-bar
   DST conversion that already stamps every bar (v1.5.0), validated every cycle against the offset agreed by ≥2
   fresh symbols of which one trades 24/7. If candle pushes are paused (`CANDLE_PUSH_PAUSED`), nothing is sent,
   as today.
2. **The platform's witness.** `upsert_candles_report` already refuses any bar with `ts + tf > now` on ITS clock
   and counts it in `rejected_forming`. A forming bar sent early by a skewed Windows clock is refused there, and
   the reporter logs the count (it already compares sent against stored).

**Not `TimeTradeServer()`**, which the Terminal's note suggested: the Python MT5 API has no server-clock call, and
the only server time it offers is a tick's — which stops at the start of the break, the exact moment the answer
is needed. One stale tick read as a clock is the 2026-08-20 incident. The box's UTC clock plus the validated
calendar conversion does not depend on a tick.

Bars at position ≥ 1 are unchanged. A bar's values do not change once its period is over, and the next cycle's
re-push is an idempotent upsert, so a bar sent on the clock and sent again by position is one row.

## 6. Why this needs Shyam's yes — it changes WHEN the engines see a bar

The fix is small, and it is not display. The engines would see the last bar of each session about an hour
earlier (two days earlier across a weekend):

- **Lanes.** At 22:00 UTC the 21:45 gold bar would arrive fresh, and for up to 45 minutes a 15m lane could
  produce a paper BUY or SELL on it, inside a closed market. Today that bar arrives at 23:00 already over its
  limit. So the recorder would write candidate rows it does not write today: `lane_observations` would gain a
  population of "born into a break" rows, every day, on every symbol with a break.
- **The Friday bar.** The week's last bar would be on the desk all weekend (the calendar clock freezes over the
  FX weekend), where today the desk shows the bar before it.
- **Recorded evidence is never redefined midway.** Rows before and after the change would differ in a way no
  column records. If the fix ships, the release must stamp its date in the changelog as a population boundary,
  and "born into a break" must be derivable on every row (the learned feed clock can say it at read time).

That is a change to what the sensor reports, on every symbol, for ever. It is right on the merits — the bar is a
closed fact and the platform is the one place that does not have it — and it is exactly the kind of change this
system decides in writing.

## 7. Risks

| Risk | Guard |
|---|---|
| Windows clock ahead → a forming bar sent as closed | the platform refuses `ts + tf > now` on its own clock; the reporter logs `rejected_forming`; the next cycle re-sends the final values |
| Windows clock behind | the bar is sent a few seconds late, by position, exactly as today |
| DST change week | the per-bar conversion already handles it; pushes pause if the measured offset moves |
| A broker that keeps position 0 forming through a break | none known; the rule is the bar's own period, not a guess about the broker |
| The 1d bar (stamped at broker midnight) | same rule, same conversion; covered by a test at the DST boundary |

## 8. Test plan (before any Windows deploy)

Unit tests over `_push_rates` with a fake `mt5` module: position 0 finished → sent; position 0 forming → not
sent; a bar exactly at its close ± GRACE; a break (no bar after position 0 for an hour); a weekend; the autumn
fall-back hour; pushes paused → nothing sent; the platform's `rejected_forming` counted in the log line. Then on
the box, during the next metals break: the Terminal's `scripts/acceptance.sh`, section "candle coverage (GOLD,
SILVER)", must read "The 15m series reaches as far as the closed 1m bars cover".

## 9. Related, also waiting: session hours per symbol (the Terminal's Change D)

The Terminal asked for each symbol's session table from MT5, stored and served, so a closed market can be CALLED
closed with a source. That is a reporter change and a schema change, and is not designed here. Platform 5.202
gives the desk a partial answer without either: the learned feed clock's word beside DATA_STALE (SCHEDULED BREAK
/ NOT A BREAK / BREAK UNKNOWN) — learned from the symbol's own bars, with its limits stated. It does not replace
the broker's own table.
