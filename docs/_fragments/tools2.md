### tools2 — mt5_compare 1.1.1 and mt5_repair 1.0.2 (no schema change, no platform code change)

**mt5_compare 1.1.0 -> 1.1.1 — false SHIFTED.** DOTUSD 1m (3 Dec 2026): compared 8673, identical 8673, yet SHIFTED 15
and the verdict DIFFERENCES. Cause (confirmed): the shift vote skipped only rows in `identical`, which is built from the
compared window; platform rows in the look-up margin that equal MT5's own bar at their own time were still tested
against bars k hours away, and a thin market's flat 1m bars coincide. A platform row that equals MT5's own bar at its
own time (looked up in `m_all`) is now never a shift candidate, wherever it lies. A row with no MT5 bar loaded at its
time cannot be judged right and stays a candidate (the EXTRA ROW case). The real case still found: 64 rows in place
holding MT5's bar one hour earlier (test). sha256 3ad38c5c43f5c952e6b5b6854f6b982dce7fcf92807ef715987508815ea5e074.

**mt5_repair 1.0.1 -> 1.0.2 — the clock-change day is repaired.** 1.0.1 narrowed a window by the whole first/last UTC day
when two MT5 bars shared a UTC time, so the 64 late rows of 8 Mar 2026 (and 9 Mar 2025) were never repaired. Now every
non-doubled bar is sent as on any other day. For a doubled stamp the bar with the LATER server stamp is sent: the live
reporter pushes in MT5's order and `upsert_candles_report` keeps the last word of a batch; mt5_compare is last-wins too.
The line says `DOUBLED STAMP n at <UTC>`. A doubled stamp in the middle of a window is handled the same way (1.0.1 skipped
the series). Dry run default, one POST per series, every guard (--apply --yes --actor --backup-file) unchanged; no
other day behaves differently (regression test). sha256 b9f95354125f754011fd11a6b1d1ca56542b0245f1c4c7e3ef12593e3085ffbf.
Pins updated: agents/mt5_reporter/README.md (W2, repair fetch line, proof-run `$r=`/`$c=`).
