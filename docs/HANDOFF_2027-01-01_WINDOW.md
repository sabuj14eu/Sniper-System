# HANDOFF — the window of 31 Dec 2026 to 1 Jan 2027 (Trading Terminal: 5.317 to 5.320) and the job it hands on

Written 2027-01-01 11:38 UTC. His words: "have one big jobs that is investment plan so can you solve that or new window".
He was advised: a new window. This page is for it.
Read first: `docs/START_HERE.md`, the first section of `docs/OPEN_ITEMS.md`, `docs/TRADING_TERMINAL_GUARD.md`. Then
this page. Every line here has its paste in `docs/BLOCKS_2026-12-17_RADAR_WINDOW.md` (search the block's name).
A document says what was true when it was written: begin with the read-only block S0 and read the paste back.

## 0. Where it stands

- **Linux box `vmi3221804`: 5.320**, head `82a8d60`, branch `claude/quirky-davinci-8wvfxd` (U31, his paste of 1 Jan
  2027, about 00:50 UTC). Both Trading Terminal switches ON (his own clicks). One service, one account (52901228, DEMO).
- **Windows box `VMI3230873`: the Terminal's service v1.1.0** (`tt_bridge_core.py` `c37851c3f8f9`) since W-TT24, 31
  Dec 22:54 UTC. It is started by the scheduled task `SignalMesh TT Bridge`. One row in `tt_live` at U31.
- **Built in this window, each merged on his word and on the box:** 5.317 (the chart's live end, the side panel),
  5.318 (the SignalMesh tab prints the main Terminal's radar, outlook and decision), 5.319 (a new account in three
  fields, its steps shown), 5.320 (the ZigZag as MetaTrader draws it, on the chart's own bars).
- **NOT SEEN:** 5.319 and 5.320 on his page; the ZigZag beside his MetaTrader chart (the rule was written from the
  published rule, MetaTrader's file was not open); a second account on his real box; whether the chart is smooth (he
  answers in "2-3 day" from 31 Dec: change nothing in the chart until he does).
- **Not GREEN at S0 of 1 Jan 00:42 UTC:** `candle_freshness` RED (GER40 15m; why NOT KNOWN), `mt5_outside_witness`
  RED (3 of 310 series), `shared_signal_ids` AMBER. The backup of 31 Dec: ok, with its off-server copy.
- **His decisions of this window:** the EA's QML plan in the terminal: NO NEED. Ask AI inside the Trading Terminal:
  unanswered. The main Terminal's sixteen studies on the broker's bars: asked, NOT built, no order by name.
- **A test was corrected on 1 Jan** (`tests/test_closed_candles.py`, a YEAR compare that fails from 00:00 to 00:30
  UTC on 1 January). Whether another test has a fault of that kind at another boundary of the calendar: NOT KNOWN.
- **His rule until 6 Jan 2027:** no platform update except read-only blocks, a fix for a fault that stops the system,
  or a build he orders by name. The investment plan is a build he names; what exactly he orders is NOT KNOWN (below).

## 1. THE JOB FOR THE NEW WINDOW: "investment plan"

What he said, all of it: 27 Dec, "Research support for evaluating assets over months to years findout Top or buttom
and plan for investment" and "investment plan may do next window in future"; 1 Jan, "have one big jobs that is
investment plan". **What he wants in it is NOT KNOWN. Ask him first, one question at a time; do not guess a design.**
In particular NOT KNOWN: crypto only or also stocks, metals, indices; a page of research or amounts of money; which
account, if any.

What exists (read it before proposing anything):
- The page **Crypto Investment Plan**, `/crypto-hunter/investment`: `cryptohunter/investment.py` (143 lines),
  `app/templates/dash/cryptohunter/investment.html`, the routes in `app/routers/crypto_hunter.py`. It is long-term
  RESEARCH support: from stored DAILY candles it shows liquidity, realised volatility, drawdowns, a 200-day
  reference, trailing returns and analytical accumulation zones, a watchlist and thesis revisions. Everything it has
  no data for (supply, unlocks, on-chain activity, adoption) is printed UNAVAILABLE with the reason, not invented.
- `docs/CRYPTO_HUNTER_HANDOFF.md`; `tests/test_crypto_hunter_5185_investment_replay.py`.

The laws that bind it (each is in `CLAUDE.md`):
- **No code can know a top or a bottom.** What can be shown is where a price stands in its own history. He was told
  so on 27 Dec. A page that marks "the bottom" would be false.
- The QUANT LAB LAW: the aim is a robust, out-of-sample edge, and "NO ROBUST STRATEGY" is a first-class outcome. The
  EVIDENCE law: n < 20 is luck, about 100 to judge. The FRESHNESS law: stale or missing data is UNKNOWN, never a
  positive. Closed candles only. No LLM in a decision path.
- **It is not advice and it moves no money.** Nothing in this repository sends an order, with the one named exception
  of the Trading Terminal (DEMO only). `C:\MT5_real` trades REAL money by its own EAs and is never touched.
- An intraday signal never becomes a thesis: the investment code reads no signal table, and a test asserts it.

## 2. How he works (unchanged; section 1 of `docs/START_HERE.md` has it in his words)

One block per step and a short answer. Merge only when he writes "merge". Never subscribe to a pull request (the
harness subscribes by itself: unsubscribe). NOT SEEN and NOT KNOWN are answers. Run the document tests BEFORE a
commit of records: this window pushed twice with the open list a few bytes over its limit.
