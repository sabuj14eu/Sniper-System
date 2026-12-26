# P1d PROTOCOL — the scanner's own frozen engine on five years of BTC / ETH / SOL

**Written 2026-12-26 20:34 UTC, before any piece of real market data was replayed.** What existed at this minute: the candle
files built from the P1 one-minute grid (`p1/p1d_bars.py`; prices only, no plan, no result), and ONE timing run of one piece on
MADE-UP random-walk candles that printed seconds and nothing else (67.9 s). No real plan, fill or R existed.
Research only, offline, this folder only. Nothing here changes the scanner, a threshold, a gate, a family, production or an executor.

## 1. The question

The box's paper record (his R3 paste, 26 Dec 2026: 1,660 resolved real signals, 22 Oct – 26 Dec 2026, ONE falling market) says: after
cost the scanner loses in the three groups under 500M of 24h volume and gains only at 500M and more, which is BTC / ETH
(net +0.124 R, n 183; inside it PULLBACK_LIMIT +0.243, n 144; SELL +0.207, n 155; BUY negative, n 28). BUY lost in every group
(n 289), but only about 70 signals came in a rising market, so the side cannot be told from the regime.

**Does the Crypto Hunter scanner's OWN frozen engine — its families PULLBACK_LIMIT, BREAKOUT_STOP, RANGE_EDGE_LIMIT exactly as
`cryptohunter/` computes them today, thresholds as committed — show the same result on BTC / ETH / SOL over 2020-09..2025-08,
a period that holds rising, falling and sideways markets?** "NO" and "CANNOT SEPARATE" are answers.

Bias to say aloud: this run selects nothing (one engine, one set of thresholds, no variant), so it adds no "best of N". But the
QUESTION was chosen after seeing the box's paper result, and BTC / ETH / SOL are the pairs every earlier study here used.

## 2. The engine and thresholds, as read

- Repository head `51ba30c3b15c`; `cryptohunter/` unmodified against it (two untracked files of another task are not imported).
- `config/crypto_hunter.yaml` unmodified, sha256 `bbdc7fd681c687ca…`, engine version hash `d832372a4fed`.
- `config/crypto_universe.yaml` is the WORKING-TREE copy (sha256 `4851051efb45b78d…`, version hash `5a06249d61e3`): it carries today's
  exclusion-list addition, not yet committed. The replay reads ONE key of it, `min_quote_volume_24h` = 20,000,000, which is unchanged.
- sha256 (first 16) of the engine files the replay runs: replay `21048457b97e55cc`, families `b02837973f6710f6`, indicators
  `3995c53fc0e991be`, levels `172fd52f4a20e3e1`, costs `e9c208995b5d7c75`, market `9a696fc1fd84606f`, candles `bd6f1f5afe94a4a6`,
  clock `2ace76a28c324e60`, config `5c0763270a2d731a`, models `24de2790ced6ba1f`. The run writes them again at its end and says
  whether a file moved meanwhile (the engine is loaded once, before the first piece).
- What runs is `cryptohunter.replay.replay(db, symbols, start, end, cfg, urule, now, spend_holdout=False)`. Nothing of the engine is
  edited, copied or re-implemented. `p1/p1d_replay.py` WATCHES the call (it keeps every plan object the function builds, with the
  market context and the pair's metrics the function had computed at that step); after every call the function's own summary is
  compared with the same summary of the watched plans and a difference stops the run.

## 3. Periods

- SEARCH 2020-09-01 .. 2025-08-31 only. Reported as TRAIN (plan written before 2023-09-01) and VALIDATE (from 2023-09-01) for
  comparability with P1, though nothing is selected on TRAIN.
- **FINAL HOLDOUT 2025-09 .. 2026-11: NOT READ.** No file after 2025-08 is on disk; the candle store refuses such a row.
- The function's own "newest 20 % = holdout" flag is never spent: `spend_holdout=False` in every call. Each call is given a range of
  which the first 80 % is the piece to be walked; the rest of the range is loaded by the function and not walked.

## 4. Why pieces, and which

One call over five years is not possible: at every 15-minute step the function re-filters every loaded candle and recomputes every
indicator over everything loaded so far, so its cost grows with the square of the range. Measured on made-up candles: 67.9 s for one
piece of the design below. The design (fixed here):

- **Owned days:** consecutive 5-day intervals from 2020-09-12 00:00 UTC. A piece OWNS the plans written inside its 5 days.
- **Walked window of a piece:** 1 day before (lead-in, so that a plan still open at the first owned minute holds its place as it
  would in one long run) + the 5 owned days + 1 day after (run-out, so that every owned plan reaches its end: the longest life is
  4 h to fill + 12 h held). Plans written in the lead-in or the run-out are kept in the files but are NOT counted (the neighbouring
  piece owns them).
- **Range given to the function:** the walked 7 days ÷ 0.8 = 8 days 18 h; the function also loads its own 10 days before the start.
- **Each piece has its own throw-away in-memory database**, filled through the engine's `upsert_candles` (it REFUSES what it would
  refuse live, e.g. a 5m or 15m candle with zero volume) and judged by the engine's `validate_coverage`. A series with a gap or a
  refused candle is GAPPED and the function answers NOT_RUNNABLE by its own rule. Such pieces are counted and named, never patched.
  Known before running: the exchange's ten halts of 2020-11..2021-09 and 2023-03, one zero-volume 5m BTC candle on 2021-01-11, and
  scattered zero-volume 5m SOL candles in 2020-09..2020-12 will cost pieces (a halt costs every piece whose 18.75 loaded days hold it).
- **One call or several:** when every series of a piece is VALIDATED, one call with the three pairs; otherwise one call for
  BTC + ETH (the witnesses) and one for SOL, so that SOL's gaps do not take BTC / ETH with them. The function treats pairs
  independently (a test compares the two ways on made-up candles).
- 362 pieces exist (owned days 2020-09-12 .. 2025-08-27). Not walked at all: 2020-09-01..09-11 (warm-up) and 2025-08-27..08-31.
- **SAMPLE — decided here on cost alone, before any real piece ran:** 362 pieces × 68 s ≈ 6.9 CPU-hours on a 4-core machine shared
  with other work. **This pass runs the EVEN-numbered pieces only (0, 2, 4, … 360): 181 pieces, 905 owned days, every second 5-day
  block of all five years.** The ODD pieces are NOT RUN. If they are run later they are reported as a second sample beside this
  one, not merged into it silently.

## 5. What is counted

A RESOLVED plan = owned, entered (`state` TRIGGERED) and ended COMPLETED (stop or TP2) or EXPIRED (held 12 h / 8 h, marked to the
close), with a result — the engine's own definition. gross R = the engine's `result_r`; cost R = the engine's `cost_r` on the plan;
**net R = gross − cost** (the same arithmetic as the box's paper record). Counted and shown beside, never mixed in: plans not filled
(UNFILLED, INVALIDATED), AMBIGUOUS (entry and stop, or stop and target, inside one 5m candle — the engine claims no result), and
plans still open when the run-out ended.

Statistics per cell: n · mean gross R · mean cost R · mean net R · 95 % interval of the net mean by a cluster bootstrap
(`p1/stats.boot_mean_ci_cluster`, cluster = UTC week of the plan across pairs, 2,000 resamples, seed = [20261226, crc32 of the cell
name]) · median net R · win share (gross R > 0.05, the engine's rule) · total net R · maximum drawdown of the running net R in
time order · TRAIN and VALIDATE n and mean net R.
Label: n < 20 **LUCK — not read**; 20 ≤ n < 100 **THIN**; and by the net interval: wholly above zero **POSITIVE**, wholly below
**NEGATIVE**, otherwise **CANNOT SEPARATE**.
Sensitivity line on the three answer cells: every AMBIGUOUS plan counted as a full stop (−1 R − its cost).

## 6. Tables declared in advance (nothing outside them is a finding)

- T1 pair × family × side (18 cells), and pooled over the three pairs and over BTC + ETH (12 cells).
- T2 the engine's own market regime at the plan (TRENDING_UP / RANGE / TRENDING_DOWN) × family × side, pooled over the three pairs;
  and PULLBACK_LIMIT × side × regime for BTC + ETH pooled and per pair.
- T3 calendar year (2020 … 2025) × family × side, pooled over the three pairs.
- T4 the four liquidity groups by the rolling 24h quote volume at the plan, summed from the stored minutes (under 50M · 50M–100M ·
  100M–500M · 500M and more): all plans, and × family × side.
- T5 session (ASIA / LONDON / NEW_YORK / LATE) × side for PULLBACK_LIMIT, BTC + ETH pooled.
- T6 everything pooled; and per pair.
About 150 cells. At 95 % a few intervals will exclude zero by chance alone; a single cell is a note, a pattern across pairs, years
and the TRAIN / VALIDATE halves is what is read.

## 7. The answer, fixed in advance (three lines)

- **A1 — "sell pullbacks on BTC / ETH pay after cost":** the cell PULLBACK_LIMIT × SELL × BTC + ETH pooled. POSITIVE = the same
  result; NEGATIVE = not the same, the engine lost there; otherwise CANNOT SEPARATE. Its TRENDING_DOWN and RANGE halves are shown beside.
- **A2 — "is BUY weak, or was it the market":** PULLBACK_LIMIT × BUY × TRENDING_UP, three pairs pooled. NEGATIVE = BUY loses even
  in a rising market; POSITIVE = BUY pays in a rising market, so the box's BUY loss was the regime; otherwise CANNOT SEPARATE.
- **A3 — overall:** all resolved plans pooled, and the four liquidity groups.

## 8. Where this replay is NOT the live scanner (every assumption, with its value)

1. **Spread: assumed 5 bps** for every pair and date (`costs.replay_spread_bps` is absent, the function's default). Live reads the
   book. SOL's real spread in 2020–2021 is NOT KNOWN and was probably wider.
2. **No order book in history:** the depth gate, the book-age gate, the book-slippage gate and the walk of the book are skipped;
   slippage is the 5 bps floor. Fees 10 bps a side (the committed assumption; his real tier is NOT KNOWN). So the cost is 30 bps
   round trip for a LIMIT plan and 35 bps for a STOP plan, divided by the stop distance.
3. **Gates the replay applies:** market-context conflict (a plan against the regime, a sudden market move, or high volatility is
   skipped), net reward-to-risk ≥ 1.5, cost ≤ 0.35 R. **Gates of the live scanner the replay does not apply:** A (book), C (a wide
   5m candle against the plan → wait), D (spread, depth), E's room-to-TP1, the 4h-not-against check of gate B, the minimum
   candle counts, the score that picks between two families.
4. **Universe:** a pair is eligible on a UTC day when its PREVIOUS UTC day's quote volume (from the 1d candle) is ≥ 20M. Live uses
   the rolling 24h ticker, the spread, 60 days of history and a cap of 60 pairs.
5. **24h volume inside the metrics** = that previous day's figure. The liquidity groups of T4 use the rolling 24h sum from the
   stored minutes instead (computed here, outside the engine).
6. **Tick size:** price × 0.000001 (live: the exchange's tick).
7. **Candle windows:** live reads fixed windows (4h 15 days · 1h 6 days · 15m 3 days · 5m 2 days). The replay reads everything from
   10 days before the start, growing — here 10 to 17 days over a walked window (11 to 16 over the owned days). EMA50 on 4h is
   therefore seeded differently from live (66 to 96 bars over the owned days against 90). This is the replay's own behaviour; the piece length was chosen so that it stays near the live windows.
8. **Step 15 minutes** (the function's default; live scans every 5 minutes).
9. **One open plan per pair and side** at a time (live: one signal per day / family / side / level).
10. **Fills from 5m candles:** LIMIT needs a trade through the limit by one tick and fills at the limit; STOP fills at the entry, or
    at the open if the candle gapped beyond it; the stop is checked before the targets; entry + stop or stop + target in one candle
    = AMBIGUOUS. A plan is judged only at steps where its pair is eligible and its 5m candle is fresh.
11. **Candles** are built from the exchange's own one-minute klines: a candle with at least one published minute exists (as the
    exchange's own kline does); a candle with none is a gap. Nothing is filled in.
12. **Pieces** (section 4): lead-in and run-out of one day; the plans a piece does not own are discarded.

## 9. What this run cannot say

It is a BACKTEST of the platform's own engine. By EVIDENCE AUTHORITY it is a hypothesis generator: it can agree or disagree with
the box's paper record, it cannot justify a gate, a rule or a trade, and it approves nothing. It says nothing about pairs other
than BTC / ETH / SOL, nothing about the period after 2025-08, and nothing about real fills.

## 10. Amendments (dated; none may follow a look at a result without saying so)

(none at writing)
