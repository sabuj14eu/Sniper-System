## indicators fragment — FIVE_CHECKS 2026-12-02, section "3 + 4": items 2, 3, 5, 6, 7, 8, 9 and the known-answer tests

Branch `wt-indicators`, local commits only. No schema change, no migration. No gate, threshold, engine result or
stored value was changed; every correction is a new function BESIDE the old one, a new key BESIDE the old one, or
words on a page. Nothing here was witnessed on the box.

**Known-answer tests (tests only — `tests/test_indicator_known_answers.py`, 18 tests).** ATR, RSI, EMA, VWAP,
compression, volume ratio and the HH/HL / LH/LL classifier now each have hand-computed cases with the arithmetic
in the docstring, for `scanner.py`, `backtest.precompute`, `structure.classify`, `market_state._atr`,
`session_state.atr_series` and both `_ema_series`. They pin what the platform DOES, and say where that is not the
textbook: ATR is the plain mean of the last 14 true ranges (4.0 where Wilder gives 3.78 on the test bars); `rsi` is
the plain mean of the last 14 changes (75.0 where Wilder gives 58.1), and a flat series reads 100.0; the "session"
VWAP is anchored at 00:00 UTC and weights a zero-volume bar 1.0; compression is the population stdev of closes over
their mean; the backtest's first RSI / compression / volume-ratio value is one bar later than the scanner's.

**Item 8 — RSI is not Wilder's.** `scanner.rsi` is read by scan conditions, saved scans, `ScanObservation.snapshot`
and (same arithmetic) the backtest / Strategy Factory / Model Lab feature, so it is unchanged. NEW
`scanner.rsi_wilder` beside it (None for a flat series; display only). The snapshot gains `rsi_wilder` and
`rsi_rule`. `/scanner` prints "RSI simple" and "RSI Wilder" in two columns, and the RSI inputs on `/scanner`,
`/strategy`, `/factory` and the Model Lab feature line say "simple average, not Wilder's".

**Item 6 — NULL volume.** No door in this repository writes one: the model column is NOT NULL (default 0.0) and
`webhooks._apply_candle`, `webhooks._bar_fault` and `candle_repair._parse_bars` all coerce with `float(... or 0)`.
NOT KNOWN: whether the table on the box carries the NOT NULL constraint. `scanner.volume_ratio` and the volume
ratio inside `backtest.precompute` now answer None (UNKNOWN) where a NULL is read instead of raising. For non-NULL
input not one value moves: 300 random series against verbatim copies of the pre-change functions
(`tests/test_null_volume.py`). The VWAP weight (`volume or 1.0`) is not changed.

**Item 7 — the unfinished week on the position card.** `value` and `text` of the "Price ÷ 200-week average" and
"Weekly RSI" rows are unchanged (the Terminal reads them through /api/v1). Each row gains
`includes_unfinished_week`, `closed_weeks_value`, `closed_weeks_text`, `unfinished_note`; mid-week the card prints
"includes the unfinished week (the week of Monday …) — on closed weeks only: …". The week is the ISO week the card
already groups by, so a 24/5 market still reads "unfinished" on a Saturday.

**Item 9 — two words that named something else.** `session_stats.vwap_side` keeps its value; `day_open_side` and
`vwap_side_note` are added (it compares the last close with the day's first open, never with VWAP; no template
prints it). The lanes' entry is the lowest low / highest high of a bar window, not a confirmed swing: the desk and
three-lane pages now print `lane_words.entry_words(candidate)` ("BUY LIMIT at the lowest low of the last 40 closed
15m bars (the window minimum — not a confirmed swing) …"). The engines' own `why` string is byte-for-byte unchanged
(frozen engines; collector stores it), so `/api/v1` and stored `LaneObservation.context.why` still carry the old
words.

**Item 2 — swing ties. NOT WIRED.** `structure.classify` (structure-v1) and the inline copy in
`backtest.precompute` are unchanged; a test documents that a two-bar flat top is counted as two swing highs and
reads MIXED. NEW `structure.classify_v2` (structure-v2): a plateau is one swing, and an equal high is not a lower
high. **It is called by nothing.** Wiring it would make the four lanes build setups where they wait today — a
change to a live gate and to the populations already measured — so it is the owner's decision and, by the
constitution, a new versioned engine, not an edit to auto-v1 / scalp-v1 / session-v1 / swing-v1.

**Item 5 — Sunday evening is not the weekend. NOT WIRED INTO RECORDERS.** `market_time.session_of`
(session-clock-v2) is unchanged and is still what every recorder writes. NEW `session_of_v3` /
`current_session_v3` / `week_closed` (session-clock-v3): WEEKEND is the closed trading week by the predicate
`market_status` already uses (Friday 22:00 UTC to Sunday 22:00 UTC); every other half-hour equals v2 (tested over a
winter and a summer week). Two displays use it: the Workspace SESSION badge, and the clock strip on every page
(which said "CLOSED" for all of Sunday). The 22:00 UTC hours are the platform's existing fixed constants in both
DST seasons; the real turn is 17:00 New York (21:00 UTC in summer) and was not moved here.

**Item 3 — the lanes do not share gates.** The verdict board gains `lane_gates` and the desk page prints, above
the table, each lane's bar window and WAIT codes and what only auto-v1 (NEWS_HIGH, BIAS_CONFLICT, NO_LEVELS) and
only the timeframe lanes (NO_HISTORY, INSTRUMENT_RETIRED, NO_ATR) wait on. A test compares the declared codes with
the reason codes in the engines' source, so the line cannot drift from the code. Display only.

**Found and NOT changed (for the owner):** the clock strip's session words still come from the legacy fixed-UTC
table (New York 13:00–21:00 UTC), not the exchange clocks of session-clock-v2 — one hour off for New York in
summer; only its weekend test was corrected. `/api/v1` session `now` and every recorder still read v2. The
backtest's volume-ratio, RSI and compression series start one bar later than the scanner's.
