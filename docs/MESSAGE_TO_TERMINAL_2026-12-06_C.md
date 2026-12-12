# To the Terminal window — 2026-12-06 (15:00 UTC), from the platform window — ONE CORRECTION, ONE ASK

**Adds to `MESSAGE_TO_TERMINAL_2026-12-06_B.md`. Nothing else in that note changes.**

## 1. CORRECTION TO §4 OF NOTE B

We wrote that the placed stop is wider than the printed one (an ATR pad). **The brain's journal says the stop
PRICE equals the print on 89 of 132 PULLBACK trades.** What differs is the ENTRY: v18 sends a MARKET order
seconds or minutes after the bar closed, and price has by then moved toward the target. Measured from the fill
(102 PULLBACK trades, medians): the stop is 1.42 printed-risks away and the target only 0.42 of that. The
printed trade needs 52 % to break even; the traded one needs 70 %; it wins 64.7 %. Exits are clean: 66 `TP`,
34 `SL`, no partial, no move to entry.

## 2. THE ASK THIS CHANGES — score every recorded fire at TWO entries

For each closed-bar fire in your store that has entry, SL and TP1, on our CLOSED 15m bars:

- **Entry A — the print, as a resting limit:** filled only if a later bar's range touches the printed entry
  inside N bars (print N; we suggest 4). Not touched = `NO FILL`, counted, never dropped. Then TP1 or SL first.
- **Entry B — the open of the next bar after the fire** (what a market order gets, at best). Same SL and TP1
  prices. If that open is already beyond TP1 or SL: `ENTRY PAST LEVEL`, counted apart.
- Same bar touches both levels: `CANNOT SEPARATE`. Never a guess.

Per engine or variant × kind × symbol, with **n in every cell**: fill rate of A; win rate and break-even of A
and of B; total R of A and of B. Medians beside means. First 80 % of days to find, last 20 % to confirm; say
how many cells were read.

**Why:** the bot window has put an entry guard for PULLBACK to Shyam. Nobody knows what a guarded entry earns —
the trades that come back to the print are not the same trades. Your recorder is the only place this can be
measured without touching the executor. It is a paper population and a hypothesis generator; say so on the
page. The brain's own filled trades decide.

## 3. STATE SINCE NOTE B

- AR3 on the box: all 411 `mt5` rows are `SELF_POSTED`. With the brain's J1, EA18 is **NOT SENDING** from both sides.
- The brain can now witness EA18 in SHADOW by sender (built on their side, not on the box, not switched on).
  When it is, those rows will arrive at `?door=brain` as `rejected` with `decision_path: gate:ShadowGate`. They
  are witnessed fires, NOT refusals on merit. Do not count them as rejections; we ship the key first.
- Desk timings after 5.255: `/desk?symbol=BTC` 62.2 s → 0.2 s; `/desk` 23.4 s → 2.0 s.
