### Indicator check (FIVE_CHECKS check 3) — tests, one new function wired to nothing, honest labels. NO schema change, NO number any engine reads changed.

- `tests/test_indicator_reference.py` (81 cases): every indicator with a standard definition is compared with an
  independent textbook reference written in the test, on a hand-derived 5-bar series and on five seeded 500-bar random
  walks, and with TA-Lib 0.8.3 as a second witness (tests skip without it; TA-Lib is not a dependency).
- Result: EMA (SMA seed), Wilder RSI (`rsi_wilder`, position card), compression, volume ratio, VWAP on the UTC day, the
  swing rule, the market-state measures and the 200-day ratio are IDENTICAL to the reference. `scanner.atr` is a simple
  mean of 14 true ranges (not Wilder: max relative difference 0.15-0.19 on the walks) and `scanner.rsi` is the simple-average
  RSI (max 24-27 RSI points from Wilder's). Both are pinned as `KNOWN_DEVIATION` tests; nothing frozen was changed.
- NEW, beside the old one, wired to nothing: `scanner.atr_wilder` (+ `ATR_RULE`). A test fails if any other file names it.
- Labels (display only, text appended): the market-state card says "ATR14 / ATR100 (simple mean of TR, not Wilder)";
  the chart's event-move line says "range-ATR ... (mean of high-low over the last 14 bars, gaps not counted)" because that
  number (`market_map`) is a mean RANGE, not ATR; the desk / chart ATR(15m) labels carry a hover note.
- `scripts/v2_fence_witness.py` (`python -m scripts.v2_fence_witness`): the live-database witness of the v2-lane fence.
  One transaction; reads every v1 reader; deletes the v2 rows INSIDE it; reads again; ALWAYS rolls back and re-counts.
  Refuses autocommit; a commit inside it is refused. Tested on SQLite only (`tests/test_v2_fence_witness.py`).
- `scripts/integrity_report.py`: heading 2 now says what the condition is (`close_time < open_time`, strictly) and an INFO line
  counts rows with `close_time = open_time`, which the list never contained.
