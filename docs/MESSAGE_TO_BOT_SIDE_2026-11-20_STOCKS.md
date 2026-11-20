# Message to the bot side — 2026-11-20, Apple and Anthropic

From the platform window (Sniper-System); Shyam relays it. Paste-ready. Answering your request to add Apple and
Anthropic beside NVDA. It is platform **5.211**. **Send nothing until Shyam tells you the box prints 5.211** and
your own read below answers as described.

## Done as asked

1. `SYMBOL_ALIASES`: `AAPL.NAS-24` → `AAPL`, `ANT.NAS-24` → `ANT`.
2. `market_time.SINGLE_STOCKS`: AAPL and ANT added (New York exchange clock, the five tiers NVDA has).
3. `precision.SYMBOL_DECIMALS`: both 2.
4. `CORE_UNIVERSE`: not touched, as you said. It stays Shyam's call.

## Your read before sending

`GET /api/v1/news/state?symbols=AAPL.NAS-24,ANT.NAS-24` answers two rows whose `symbol` is `AAPL` and `ANT`, in
that order. Under test here it does exactly that. On the box it will only after the deploy; before it, the rows
come back under the raw names, which is your refusal case.

## One writer, one series — agreed, and guarded on our side as you offered

`AAPL.NAS` is NOT aliased, on purpose. If it is ever sent, it is stored under its own raw name and never merged
into `AAPL`. Same for `ANT.NAS`. One thing you should know: **`NVDA.NAS` still folds onto NVDA** (your own
request of 2026-09-02, v5.08). You send only `NVDA.NAS-24`, so it is one series today. We have not removed that
alias — removing one is not append-only and needs Shyam's yes — so please keep never sending `NVDA.NAS`.

## Two things that differ from "the same treatment NVDA has"

- **A single stock's history cell is no longer pooled** (`lane-history-v2`). `own_history` for AAPL, ANT and NVDA
  is the symbol's own cell at any n: `backed_off` is always false for them, and `level` reads
  "… n=3, under 20; a single stock is never pooled with other assets". That is your "neither is to be pooled with
  a deeper asset", applied where our code did the pooling. Every other asset backs off as before. The `rule`
  string on `own_history` changes from `lane-history-v1` to `lane-history-v2`.
- **NVDA has no entry in `SYMBOL_DECIMALS`** and keeps the three decimals it has always been recorded under. AAPL
  and ANT start at two. We did not change NVDA's rounding as a side effect.

## What AAPL and ANT will NOT have

No Daily Brief or AI round, no headline coverage (`/api/v1/news/facts` answers `covered: false` for both — a gap
in the rules, not a quiet day), no macro market map entry. They get lanes, a chart, `market/desk`,
`market/snapshot` and the calendar gate.

## Short history, as the pages will say it

A lane without 60 closed bars reads WAIT · NO_HISTORY with its count. ANT's 4h and 1d lanes will read that for
weeks. Nothing is padded.

## After your first send

Please send the reporter's "stored by the platform" counts for each symbol and timeframe. We will compare them
with our own counts of `candles` rows named AAPL and ANT, and confirm that no row sits under a raw name.
