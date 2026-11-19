# SPEC — the geopolitical and COT reaction ledgers (2026-11-19)

**State: SPEC. Nothing here is built.** Proposed on 2026-11-07 (`docs/OPEN_ITEMS.md`, "ledgers yes/no"); the
answer came on 2026-11-18, taken by the bot-side window on Shyam's delegation: **yes to both, spec first, and
nothing reads them until a cell is validated out of sample.** This is that spec. Building starts on Shyam's word,
one ledger per release (one organ per week).

## 0. What these are for, and what they are not

On 2026-11-07 Shyam asked: "news does not help the system, COT does not help — is that right?" Yes, and it will
stay right for ever unless something measures them. Today `news_facts.VALIDATED_DIRECTIONS = {}` and COT's
`alignment_contribution` is 0, because no record exists of what an asset did after a classified headline or after
a positioning extreme. The bot side's research layer treats both as non-voting for the same reason.

A reaction ledger is that record. It is **a measuring instrument, not a model**: one immutable row per
(event × asset), written after the fact from closed candles, modelled on `macro_reactions` (v5.139), which already
does this for economic releases.

It is NOT a predictor, a probability, a score, a gate or a signal. No lane, planner, council, slot or executor may
import either module (tested by import graph, as COT is today). The successful outcomes are two: a cell is
VALIDATED, or the ledger says **CANNOT SEPARATE / NO ROBUST EFFECT** — and the second is the likelier one.

## 1. Laws both ledgers keep (as code, each with a test)

1. **No look-ahead.** A row's base is the last bar CLOSED at or before the moment the fact was KNOWABLE here (§2.2,
   §3.2). A row is written only after its longest window has closed, plus a settle margin, from closed bars.
2. **Immutable and idempotent.** One row per (event key, asset, ruleset). Never re-measured, never edited. A
   changed classifier or band is a NEW ruleset string and a new population; the two are never pooled.
3. **Born at first sight.** `geo_events` rows are updated in place (confidence and corroboration change as more
   publishers arrive), so the ledger freezes its own copy of the classification AT BIRTH. What was known later is
   not what was known then.
4. **One story is one observation.** Overlapping facts are stored with an `overlap_n` and EXCLUDED from every
   statistic (§2.4, §3.4). Three publishers on one strike are one event, not three.
5. **A horizon that cannot be measured is MISSING, never approximated.** A closed market, a scheduled break (the
   learned feed clock, v5.135), a contract roll inside the window, or too few bars: the horizon is null with its
   reason. A move across a roll is not a move.
6. **Conventions are asserted, not learned.** "Conflict lifts gold" and "extreme net long is a reversal risk" are
   publishers' conventions. The ledger stores the convention's direction beside each row and measures how often
   the market agreed. The convention is written down BEFORE the first row.
7. **Search touches the first 80% of rows in time order; the newest 20% is the holdout, spent once** (Quant Lab
   law). Cell families are predeclared and capped below; "best of N" is printed on every read.
8. **A split sample is a smaller sample.** Every cell prints its own n. Under 20 it reads UNKNOWN; the interval
   test of `evidence-verdict-v2` decides POSITIVE / NEGATIVE / CANNOT SEPARATE at and above 20; ~100 to judge.
9. **Paper evidence is a hypothesis generator.** A validated cell may PROPOSE that a direction be shown; whether
   v7 ever reads it is Shyam's own written decision, never implied by this ledger.

## 2. The geopolitical reaction ledger — `geo-reactions-v1`

### 2.1 Unit and key
One row per (**story** × asset). A story is the cluster `news_facts` already forms for corroboration (same
event type, same affected set, publication inside the corroboration window); its key is the cluster's first
`geo_events.id`. Assets: the story's `affected_symbols`, limited to instruments with stored 15m candles.

### 2.2 The knowable moment
`first_seen_at` = the earliest `fetched_at` in the cluster. RSS is polled every 15 minutes, so a headline was not
knowable here at `published_at`. Both stamps are stored; the base bar is taken at `first_seen_at`; the move
between `published_at` and `first_seen_at` is stored as `already_moved_pct` (how much of the reaction was gone
before this platform could have known).

### 2.3 What a row holds
- **Frozen at birth:** story key, classifier ruleset, event type, severity, event confidence, source count at
  birth, the stated convention's direction for this asset (or NONE), `published_at`, `first_seen_at`, session.
- **Measured after the window:** base close, returns at **60 and 240 minutes** in percent (the two horizons
  decided on 2026-11-07), highest high and lowest low inside 240 minutes, pre-event ATR percent and spread, which
  timeframe served each horizon, `missing` (horizons that could not be measured, with reasons).
- **Confounders, counted not judged:** `overlap_n` (other stories for the same asset inside ±240 min),
  `calendar_in_window` (a high-impact release for the asset inside the window, named), `in_break`,
  `source_count_final` (for later study; never used to re-classify the row).

### 2.4 Cells (predeclared, hard-capped)
`event_type × asset`, and `event_type × severity(HIGH+CRITICAL vs rest) × asset`. Nothing finer. Rows with
`overlap_n > 0` or `calendar_in_window` are stored and excluded. Per cell: n, mean and median at 60/240, hit-rate
against the convention with its Wilson interval, adverse-first share, the interval verdict, search vs holdout.

### 2.5 The ladder (same words as `macro_reactions`)
RECORDED → PRELIMINARY (≥5 clean rows) → VALIDATED (the holdout alone has ≥20 rows, its hit-rate's Wilson lower
bound clears 50%, same sign as search) → TRADING-USEFUL (validated, and the holdout's mean 60-minute move exceeds
twice the pre-event spread). The counts are printed beside every word.

### 2.6 What is knowable in history, and what is not
`geo_events` exists since 2026-09-20 and its rows were updated in place, so **birth-time confidence and source
count cannot be reconstructed.** A backfill may write rows for stored events with those two fields NULL and
`ingest = 'backfill'`; backfill rows may enter SEARCH cells that do not use confidence, and never the holdout.
Forward rows are the evidence of record.

### 2.7 The honest limit
The classifier spots words. "Israel and Iran agree ceasefire" and "Israel strikes Iran" share one. The ledger
therefore measures the classifier and the market together; a flat cell may mean "no effect" or "the class mixes
opposite events", and the ledger cannot tell which. A finer classifier is a new ruleset, not an edit.

## 3. The COT reaction ledger — `cot-reactions-v1`

### 3.1 Unit and key
One row per (**weekly report** × asset), assets = `cot.INSTRUMENTS` (GOLD, SILVER, BTC, ETH — there is no US100
and no DXY market in the stored set, and none is substituted). Key: (instrument, report_date, ruleset).

### 3.2 The knowable moment
The report counts positions on a TUESDAY and is published the FRIDAY after, 15:30 Eastern (holiday weeks later).
For forward rows the knowable moment is the row's own `fetched_at`. For history it is
`cot.scheduled_publication(report_date)`, labelled as scheduled. **Never the Tuesday** — measuring from the report
date is three days of look-ahead.

### 3.3 What a row holds
- **Frozen at birth:** speculative net, its week-on-week change, the percentile over the weeks stored UP TO that
  report (point-in-time, as `cot.history` already ranks it), the band word (EXTREME HIGH / UPPER / MID-RANGE /
  LOWER / EXTREME LOW), the streak word and length (BUILDING / REDUCING / …), the commercial side, open interest,
  dataset id, `fetched_at` or the scheduled stamp, `ingest` (app pull / backfill).
- **Measured after the window:** base close (the last 4h bar closed at or before the knowable moment), returns
  at **+1, +5 and +10 trading days** in percent (+5 is "the next week's move" of the decision), highest high and
  lowest low inside 5 days, ATR percent at base, `missing` with reasons.
- **Confounders:** `roll_in_window` (a dated contract rolled inside the window — then the horizon is MISSING),
  `high_impact_events_n` inside 5 days (counted; too common to exclude, so it is a cut, not a filter).

### 3.4 Cells (predeclared, hard-capped)
1. `band × asset` — the question as asked on 2026-11-07: what does price do the week after an extreme?
2. `side × streak word × asset` — the one inference the research layer's `hypothesis-v1` has written down
   (the speculative side while BUILDING), so the ledger can confirm or refute exactly that.

Weeks overlap by construction at +10 days; statistics at +10 use every second week. Nothing finer than these two
families; "best of 2 families × assets" is disclosed on every read.

### 3.5 What the sample can and cannot say — stated before it is built
260 weeks are stored per contract, so the ledger can be back-built with honest point-in-time inputs. An extreme
band holds about one week in ten per side: roughly **26 rows per asset per extreme in five years**, and a
time-ordered 80/20 split leaves about **5 in the holdout** — under the floor of 20. So on day one every
per-asset extreme cell will read PRELIMINARY at best, and VALIDATED is years of weekly rows away. Pooling GOLD
with SILVER (or BTC with ETH) to reach n would be a new, predeclared hypothesis ("metals react alike"), written
down and disclosed as such — never a quiet rescue. **The likely first verdict is CANNOT SEPARATE, and that is a
result:** it is the measured answer to "COT does not help — is that right?".

## 4. Storage, routes, pages

- **Schema (at build time, one migration note each in the CHANGELOG):** `geo_reactions` and `cot_reactions`, each
  with a UNIQUE (event key, asset, ruleset), append-only by contract, raw birth facts in a JSON column. No existing
  table changes.
- **Recorders** run on the sweeper, after the window plus settle, idempotent, never overlapping; a recorder that
  cannot measure writes the row with `missing` filled, so the absence is visible.
- **Read routes** (GET, `api_or_brain`, builder verbatim with `as_of` and `rule`), so the research layer can
  record the ladder word without recomputing it: `GET /api/v1/news/reactions?asset=` and
  `GET /api/v1/positioning/cot/reactions?asset=`.
- **Pages:** a ledger section on `/news` and on `/external`, each cell with its n first.
- **Nothing reads them.** A VALIDATED cell changes no direction by itself: entering
  `news_facts.VALIDATED_DIRECTIONS`, or lifting COT's `alignment_contribution` from 0, is a separate, explicit,
  logged human decision with its own release.

## 5. Phases and exit gates

| Phase | Work | Exit |
|---|---|---|
| 0 | This spec | Shyam's go, and which ledger first |
| 1 | COT ledger: table, recorder, back-build from the 260 stored weeks, read route, page section | rows = stored weeks × assets; every row's base bar is at or before its knowable moment (tested); cells print n |
| 2 | Geo ledger: table, recorder forward-only, optional labelled backfill, read route, page section | 7 days of forward rows; overlap and break exclusions tested; birth copy proven frozen |
| 3 | Review at ≥20 forward rows in a holdout cell | VALIDATED, or CANNOT SEPARATE, with intervals — both are success |

COT is proposed first: its inputs are append-only and point-in-time already, so the whole history can be measured
the week it ships; the geo ledger's evidence can only accumulate forward.

## 6. Tests the build must carry

No row before its window closes · base bar at or before the knowable moment (property test over random stamps) ·
COT never measured from the Tuesday · the birth copy survives an in-place update of `geo_events` · overlap rows
excluded · a break, a weekend and a roll each produce MISSING, never a number · idempotent re-run writes nothing ·
the percentile uses no later week · holdout rows never enter search · no decider imports either module · every
cell under 20 reads UNKNOWN and prints its n.
