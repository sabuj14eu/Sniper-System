### MT5 calendar actuals (display only)

The news feed never carries the released ACTUAL. The MT5 terminal does (MQL5 calendar API; the MetaTrader5
Python package has none). New, append-only, beside the feed:

- `agents/mt5_reporter/mql5/BBCalendarExport.mq5` (MQL5 Service, NOT COMPILED) writes the terminal's calendar for
  [now-3d, now+7d] to `bb_calendar.csv` in the Common files folder every 5 minutes (temp file + move). No network,
  no secret, no trade call. Raw server stamp + `TimeGMT-TimeTradeServer` captured at write time.
- `agents/mt5_reporter/mt5_calendar_push.py` 1.0.0 reads that CSV and POSTs it to the new route; `--dry-run`; refuses a
  file older than 30 min; prints the receiver's own counts (stored / unchanged / rejected / unverified clock).
- `POST /api/v1/calendar/mt5-actuals` (write-scope key). Body `{tool: "mt5_calendar_push", tool_version, rows: [...]}`,
  rows = the CSV rows as strings (`value_id, event_id, time_server, written_server, written_gmt, gmt_offset_s, country,
  currency, event, importance, unit, multiplier, actual, forecast, previous, revised_previous`). Reply:
  `{ok, received, stored, unchanged, rejected, rejected_reasons, unverified_clock, with_actual, stale_file, file_age_s}`.
- `GET /api/v1/news/calendar`: NEW keys only. Per event `mt5_actual` (only when certain: same currency, UTC time
  within 5 min, name agrees with the same m/m-y/y-core-flash qualifiers, exactly one pair); top level `mt5`
  (state NEVER/FRESH/STALE, last push, counts) and `mt5_events` (MT5 values not matched, under their own MT5 name).
  The feed's own `actual` and `news_state` / `news_lens` / every gate are untouched.
- Downloads: `/downloads/mt5-calendar-push.py` and `/downloads/BBCalendarExport.mq5` (+ `.sha256`).
- Clock: the row's own offset is checked against `broker_clock` at the write instant; disagreement -> row stored with
  NO UTC time (clock_status UNVERIFIED) and never shown; across a clock change the calendar converts at the event's
  instant; a stamp inside a change window is undecided.

**MIGRATION NOTE.** New table `mt5_calendar_values`, created by `create_all` on start (like `compare_reports`);
no column is added to an existing table, so there is NO migration script and no ALTER. Order as always: backup ->
deploy -> restart -> verify. Verify: `GET /api/v1/news/calendar` carries `mt5.state` (NEVER until the first push).
Rollback is dropping nothing: the old code ignores the table.

Evidence/tests: `tests/test_mt5_calendar_actuals.py`, `tests/test_mt5_calendar_push.py`.
