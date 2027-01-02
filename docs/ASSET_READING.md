# THE ASSET READING — what 5.325 built, what it rests on, what it cannot do

Rule `asset-reading-v1` · code `app/services/asset_reading.py` · page `/evidence-board` (Quick view) · tests
`tests/test_asset_reading_5325.py` · written 2 Jan 2027 by the platform window.

This is the implementation report Shyam asked for in his text of 2 Jan 2027 ("data-source coverage, test results,
known limitations and failure scenarios"). His text about a "Global Market Intelligence Engine" was sent "for
understanding only"; what he ordered was: "all come to Quick view — six boxes to maybe 10 box and signalmash should
understand trade with this so maybe you can make another test engine".

## 1. What it is, in five lines

1. The Quick view has TEN boxes: the six of `market-intel-v1` (unchanged) and four more: Positioning (COT), Market
   pressure, Price structure (daily), What has been tested.
2. Under them, ONE reading per asset: USD, EURUSD, GBPUSD, USDJPY, GOLD, SILVER, OIL, US100, US500, BTC, ETH.
3. A reading is a score from -2 to +2, or UNKNOWN. It is the sum of TWO witnesses. Everything else is context.
4. The sweeper writes each reading down once per closed daily bar and scores it later: the TEST ENGINE.
5. It is DISPLAY ONLY. No plan, gate, lane, engine, Trading Terminal or executor reads it. A test fails if one does.

## 2. The rule, printed

| witness | source | +1 | -1 | 0 | no witness (UNKNOWN) |
|---|---|---|---|---|---|
| MACRO | `macro-engine-v1`, the word for the asset | SUPPORTIVE | HEADWIND | BALANCED | engine UNKNOWN, PRELIMINARY, not computed, snapshot older than 60 min, or no weights for the asset |
| PRICE | `market_scenarios.daily_read`, closed daily bars | UP | DOWN | NO CLEAR TREND | under 60 bars, newest bar stale, two bars on one date |

- Score = MACRO + PRICE. +2 and -2 need both. The two against each other: 0 and the word CONFLICT. One witness
  only: +1 or -1 and the page names which. No witness: UNKNOWN, which is not 0.
- EURUSD, GBPUSD, USDJPY: the MACRO witness is the DOLLAR's word turned to the pair's side ("dollar leg only"). The
  other currency's economy is not stored here, and the page says so on each of the three rows.
- OIL, US500, BTC, ETH: the engine prints no weights for them. Their MACRO witness is NOT MEASURED; none was
  invented from a neighbour (US500 does not borrow US100's).
- CONTEXT gives no point and only adds a caution line: positioning (CFTC weekly, GOLD SILVER BTC ETH), market
  pressure (the stress module of the asset), news, calendar. A position is not a direction; pressure is not a
  direction; a headline's direction is UNKNOWN on this platform by its own rule.

Why only two witnesses: they are the only two read models here that print a DIRECTION for an asset by a fixed rule.
Adding the others as points would be inventing weights, and the macro engine's own weights are already unvalidated.

## 3. The test engine

- WHEN a row is written: at the first sweeper pass at least 30 minutes after a daily bar closed, one row per asset
  and bar (`asset_readings`, unique on rule, asset, bar). Needs 15 closed daily bars (the ATR's floor).
- WHAT is stored: the score, both witnesses, the context as it read, the bar's close, its 14-bar ATR in percent.
- LATE: written more than 3 hours after the close. The reading could have seen part of the next bar, so the row is
  kept and counted nowhere.
- SCORED ONCE at the close of the next closed daily bar (h1) and of the fifth (h5): move from the row's close.
  FLAT when the move is under 0.25 of the row's ATR; NO CALL when the score was 0 or UNKNOWN; else HIT or MISS.
- THE SCOREBOARD, per asset and horizon: n calls, hits, a Wilson interval, and **what coincidence would have given
  on the same bars** (a coin with the asset's own share of up-moves over the non-flat bars of the record). Cells
  with their own n: bullish, bearish, both witnesses, one witness.
- VERDICTS: NO RECORD · UNPROVEN under 20 calls · ABOVE COINCIDENCE when the whole interval is above it · BELOW
  COINCIDENCE when the whole interval is under it · CANNOT SEPARATE otherwise. Under 100 calls each verdict carries
  "(preliminary: about 100 to judge)". Five-bar windows that overlap are counted once (every fifth bar).
- All four numbers (1 and 5 bars, 0.25 ATR, 3 hours, 30 minutes) were fixed before the first row and are not tuned.
  Changing one is a new rule name, not an edit.

What "coincidence" answers, and what it does not: it answers "is this READING right more often than a reading with
no skill would be on the same bars". It does NOT judge a single event as catalyst or coincidence; nothing here can.

## 4. Data-source coverage of his 17 areas

| # | area | state | what stands behind it here |
|---|---|---|---|
| 1 | Consumer health | MEASURED | box 1 — the scorecard's released figures |
| 2 | Labor market | MEASURED | box 2 — the scorecard's released figures |
| 3 | Inflation | MEASURED | box 3 — the scorecard's released figures |
| 4 | Housing | MEASURED | box 4 — the scorecard's released figures |
| 5 | Manufacturing and services | MEASURED | box 5 — the scorecard's released figures |
| 6 | Federal Reserve and monetary policy | PARTLY | the macro engine's policy and financial-conditions components; no rate-expectation (futures) source is wired |
| 7 | Geopolitical risks and military conflicts | PARTLY | box 6 — the news feed's headlines; direction UNKNOWN on every event; not deduplicated, not marked confirmed |
| 8 | Oil and energy markets | PARTLY | oil's daily bars (price witness) and the pressure box; no supply or inventory source is wired |
| 9 | Treasury yields and real interest rates | PARTLY | inside the macro engine's financial conditions; not a box |
| 10 | Dollar liquidity and DXY | PARTLY | DXY's daily bars and the engine's dollar word; no liquidity series |
| 11 | Global central banks | NO SOURCE | only US data is stored: every dollar pair reads 'dollar leg only' |
| 12 | Gold and Silver ETF flows | NO SOURCE | no free official machine-readable source is wired |
| 13 | Bitcoin and Ethereum ETF flows | NO SOURCE | no free official machine-readable source is wired |
| 14 | Crypto liquidations and derivatives | NO SOURCE | the crypto terminal's page reads funding and open interest in the browser; nothing is stored, so nothing can be scored |
| 15 | Institutional positioning and COT | MEASURED | box 7 — CFTC weekly reports for gold, silver, BTC, ETH; data, never a direction |
| 16 | Equity market sentiment and volatility | PARTLY | box 8 — the pressure words (VIX and credit among them) |
| 17 | Trade policies, tariffs and sanctions | PARTLY | only as headlines in the news feed; no structured source |

The page prints this table from the code (`COVERAGE`), so it cannot drift from this file silently: the test pins
the 17 rows and the four NO SOURCE names. MEASURED means "a stored, dated series feeds a printed rule", not "is right".

## 5. What of his text is NOT built

- Alerts on major events (his section 8). Nothing is sent by this release.
- A transmission model beyond the macro engine's printed weights.
- Separate "confirmed" and "estimate" flows for institutions: there is no flow source (rows 12 to 14).
- Geopolitical events deduplicated and marked confirmed or unverified.
- A per-observation table of previous, expectation and surprise for all 17 areas (it exists for the calendar's USD
  releases, in the six older boxes).
- The reading inside the Trading Terminal's SignalMesh tab. That module has its own guard file and his own rule:
  the plan there is display only. Adding one printed line is a step of its own, on his word.
- Any use of the reading by a trade. That needs a record first, and then his decision.

## 6. Known limitations

1. **The macro witness rests on weights nobody validated** (`macro-engine-v1`). The record will show whether they
   carry anything. Until an asset reads ABOVE COINCIDENCE with about 100 calls, its reading is a hypothesis.
2. **The engine's own 7-day record on the box is probably wrong** for rows scored before 5.325 (section 8). It is
   excluded from box 10 and counted as "misjudged" until those rows are scored again, on his word.
3. Daily bars differ by feed: metals and indices close on the broker's day, crypto at 00:00 UTC. A row is scored on
   its own symbol's bars, so this does not mix clocks; comparing two assets' rows bar by bar would.
4. A hole in the stored daily bars makes "the fifth bar" later in the calendar. The settle bar's time is on the row.
5. US500 and OIL: whether daily bars are stored on the box under those names is NOT SEEN. Without 60 bars the PRICE
   witness is UNKNOWN and with no MACRO witness the reading is UNKNOWN: the page will say so.
6. One year of daily bars gives about 250 rows per asset, and fewer CALLS (FLAT and 0 make none). The five-bar
   horizon gives about 50 independent windows a year: it will read "preliminary" for a long time. That is the
   honest speed of this test, not a fault.
7. Selection: eleven assets and two horizons are 22 scoreboards. One of them above coincidence by luck is expected
   at a 95 % interval. The page says so under the table.
8. The reading is not a probability and carries no size, entry, stop or target.
9. The page's look in a browser was NOT SEEN by the window that built it (the stylesheet comes from a host the
   sandbox cannot reach). The HTML was rendered and read as text.

## 7. Failure scenarios, and what the page does

| what fails | what the page shows | tested |
|---|---|---|
| the new module raises | the six older boxes, the heading "6 boxes", one line with the fault | yes |
| one context source raises (COT, pressure, news, calendar) | that area UNKNOWN on each row, a fault line, witnesses untouched | yes |
| the macro engine has not computed, or its snapshot is over 60 min old | MACRO witness UNKNOWN or STALE with the age; score from PRICE alone, named "price only" | yes |
| under 60 daily bars, or the newest bar is stale, or two bars share a date | PRICE witness UNKNOWN with the read model's own reason | yes |
| both witnesses missing | UNKNOWN, never 0; no row is a call | yes |
| the sweeper's pass raises | logged ("asset reading record failed"), the sweep goes on, the pass runs again in ten minutes | yes |
| the sweeper was down over a close | the row is written LATE and counted nowhere | yes |
| the table is missing | `schema_guard` reports the app DOWN (its rule for every table), not a quiet page | by the existing guard |
| a later daily bar never arrives | the row stays unscored; nothing is guessed | yes |

## 8. The fault found on the way (proven, fixed in code, rows on the box untouched)

`macro_scorecard.score_due` selected every pending row of `macro_predictions` with no rule filter, and
`/macro` calls it before `macro_engine.score_due`. Each `macro-engine-v1:<asset>` call that came due while someone
had the page open was therefore judged by the dollar call's scorer: against DXY's close, with the asset's own
reference price, and with the engine's "UP" read as "not USD_UP", that is as a call for a falling dollar.

Run in a stand-in on the unfixed code, 2 Jan 2027: four engine rows, all four taken by the scorecard's scorer, none
left for the engine's. USD called UP, DXY +2.00 %: MISS. GOLD called UP, "DXY moved -94.90%": HIT.

5.325: the scorecard's scorer filters on its own rule; `macro_engine.misjudged` knows the affected rows by the other
scorer's sentences in `outcome_note`; `track_record` leaves them out and says how many; `rescore_misjudged(db)`
lists what each would be and writes nothing without `apply=True`. How many rows on the box: block U36 prints it.

## 9. Test results

- Full suite, ONE process, Python 3.12 with exactly the packages of `requirements.lock`, 2 Jan 2027, 16:25 to 16:39
  UTC, on the tree of this release: **4262 passed, 0 failed, 50 skipped**. The 50 skipped are in
  `tests/test_indicator_reference.py` (they need `numpy` or `talib`, which the lock does not hold). The run before it
  (16:11 UTC, same tree but for the documents): 4261 passed, 1 failed: the version line of OPEN TODAY, moved since.
- `tests/test_asset_reading_5325.py`: 21 tests. Five older fence tests were changed to name the one new reader.
- Block U36 on a stand-in box (sqlite, a made-up `docker`): from 5.324 exit 0; a second run exit 0 and no second
  row; from 5.323, from another branch, and before the release was on the remote: exit 1 with nothing built. Its
  read-only part changed none of 140 tables. NOT tried: a real Docker build, Postgres, real bars, a browser.
- Not run here: GitHub's own check of the pull request (see the pull request).

## 10. Files

`app/services/asset_reading.py` · `app/models/trading.py` (`AssetReading`) · `app/routers/evidence_board.py` ·
`app/templates/dash/_market_intel.html` · `app/templates/dash/_asset_reading.html` · `app/services/sweeper.py` ·
`app/services/macro_scorecard.py` · `app/services/macro_engine.py` · `tests/test_asset_reading_5325.py` · five fence
tests (one more reader named in each) · `docs/BLOCKS_2027-01-02_EVIDENCE_WINDOW.md` (his S0 paste, block U36).
