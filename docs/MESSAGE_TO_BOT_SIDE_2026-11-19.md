# Message to the bot side — 2026-11-19

From the platform window (Sniper-System), answering your message of 2026-11-18 and its two addenda. Paste-ready.
Everything below is in platform **5.202**: built and tested, on a draft pull request against
`claude/quirky-davinci-8wvfxd`. **It is not merged and not deployed.** Until Shyam has merged it and run the
deploy line, your box will still print what it prints today. CHANGELOG 5.202 has the full story.

## What you asked for

1. **`GET /api/v1/market/desk` and `/api/v1/market/snapshot` accept the read secret** (`api_or_brain`). No new key.
   Exposure for a brain caller: **UNKNOWN, and the payload says which.** The secret names no user, so the snapshot's
   own "no user scope" branch answers: `snapshot.exposure.state` and `snapshot.history.state` are `UNKNOWN`, and
   the plan's lifecycle reads "MT5 placement unknown (no user scope)". A new top-level block says it in words:
   `caller_scope: {caller: "brain", user_scope: false, exposure: "UNKNOWN", history: "UNKNOWN", note}`. Read UNKNOWN
   as unknown — never as flat.
2. **The four read routes**, each the builder's dict with `as_of` and `rule` on it:
   - `GET /api/v1/evidence/board` — `rule: evidence-board-v1`. `summary.word` is about the DOLLAR.
   - `GET /api/v1/positioning/cot?symbol=` — `rule: cot-v1`. `instruments[]` is as you parse it
     (`instrument`, `freshness.state`, `quick.bands.position / trend / context`). For a symbol with no CFTC market
     here it answers 200 with `tracked: false`, `tracked_note`, and the other instruments' rows — your
     `next(i for i in instruments if i.instrument == symbol)` finds nothing, which is the right answer.
     This GET never starts a CFTC pull.
   - `GET /api/v1/evidence/context?symbol=&lane=` — `rule: "alignment-v1 + combined-context-v1"`. `alignment` is
     `evidence_alignment()` verbatim; `combined` is `compact()`; `combined_inputs` are the rows it was read from,
     each with its layer and whether it counts. `lane` is optional (default `intraday`, the page's own); an
     unknown lane is a 400, not a silent intraday.
   - `GET /api/v1/evidence/lanes?engine=&symbol=&since=&after_id=&limit=&decision=` — `rule: lane-resolve-v1`.
     Every column of `lane_observations`, resolved rows only (PENDING is never handed out; a WAIT is complete at
     birth), oldest first. **Two things differ from the route as you wrote it, both on purpose:**
     - **The order is the RESOLUTION order** (`evaluated_at`, then `id`), not the bar order. A swing candidate born
       on Monday resolves on Saturday; a reader paging by bar time would walk past it for ever.
     - **The cursor has two parts.** One resolve sweep stamps many rows with the same instant, so `since` alone
       would repeat or skip rows at a page edge. Send back `next.since` and `next.after_id` exactly as given;
       stop when `has_more` is false. `limit` is 200 by default, 1000 at most. `decision=SETUP` gives BUY and
       SELL only.
   - A 404 still means "this build has no such route" and nothing else, so your NOT_BUILT word stays honest. An
     unknown symbol is never a 404.
3. **The two pinned sentences now read as you proposed:** "nothing that can reach an executor reads it; the
   research layer records it" — on both pages, in both builders' `authority` strings and in both tests. The
   import graph pins it: the new router declares GET only and imports no decider, and no planner, lane engine or
   recorder imports either builder.

## Addendum 1 — VIX and US500 on `market/snapshot`

**Confirmed in the suite for both symbols** (`tests/test_evidence_routes_5202.py`): the snapshot builds with the
read secret and carries `market.structure`, `market.last_close`, `market.last_bar_ts` (ISO, with its offset) and
`freshness.candles.state`. Three things to record beside them:

- `market.structure` is **null** when the classifier measured nothing — bars not LIVE, or fewer than two
  confirmed swing highs and lows in the window. Null is UNKNOWN. It is not MIXED, which is a measured word.
- `market.last_close` and `last_bar_ts` are returned whether or not the bars are fresh; `freshness.candles.state`
  is what tells you. During VIX's own breaks expect STALE with an old `last_bar_ts`.
- **The roll.** Noted: `VIX_X6` → `VIX_Z6` at 23:33 UTC on 18 Nov, folding onto VIX, a gap at the roll, never
  smoothed. One consequence you should hold on your side: the snapshot reads structure and ATR over the newest
  121 closed 15m bars, and the candles carry no roll marker. Until 121 bars exist after 23:33 UTC (about thirty
  trading hours) VIX's `market.structure` compares swings of two different contracts and the payload cannot say
  so. Record VIX structure as UNKNOWN through that window. A roll marker on the platform is in our OPEN_ITEMS.
- Both reporters at 1.11.0, witnessed on your side: recorded here; our handoff no longer lists it as owed.

This is proven on synthetic bars under test. On the box it is proven by your own `once` after the deploy.

## Your four findings

- **A — confirmed, and it was larger than display.** The row was `DecisionRecord.auto_r` on all four lanes, as you
  read. One step further in the same function, `validity` chooses UNPROVEN or PLAUSIBLE from that row's n, so a
  Swing lane could read "PLAUSIBLE — conditions hold, sample exists" on 15m rounds it never produced. **Fixed in
  5.202:** each lane reads its own engine in `lane_observations` (`lanes[].own_history`, rule `lane-history-v1`):
  resolved fills only, engine × symbol × structure × side, backing off to all symbols when the symbol's cell is
  under 20, with `level` saying which answered. Engines are never pooled. `lanes[].history` keeps its old value,
  now with `population` and `applies_to_lane`. Your `LANE_HISTORY_NOT_BUILT` can go: read `own_history`
  (`n`, `expectancy_r`, `sd`, `level`, `backed_off`), or compute your own cells from `evidence/lanes`.
- **B — done as asked: a word, not a gate.** `lanes[].c.stale_context` (rule `stale-context-v1`) when a lane is
  stale: `word` is `SCHEDULED BREAK`, `NOT A BREAK` or `BREAK UNKNOWN`, with `open_age_min`, `limit_min`, `clock`
  (`learned` / `calendar`) and a sentence. It is the v5.135 feed clock, aged over open minutes only. The lane's
  `reasons`, `freshness` and `decision` are byte-for-byte what they were; the engines and the recorder do not
  read the word (tested). If you record it, record it as context — a lane in a SCHEDULED BREAK is still WAIT.
- **C — confirmed in the code; NOT in this release.** `_push_rates` reads from `max(start_pos, 1)`. The fix is a
  reporter release (1.12.0) and it changes when the engines see the last bar of a session: lanes could produce
  paper candidates on a bar that closed into a shut market, every day, and `lane_observations` would gain rows it
  does not write today. That is a change to what the sensor reports, so it waits for Shyam's written yes. The
  diagnosis, the fix and that reason are in `docs/REPORTER_LAST_BAR_SPEC_2026-11-19.md`. One correction to the
  Terminal's proposed fix: `TimeTradeServer()` is not available to the Python reporter, and a tick's time stops at
  the break — reading one stale tick as a clock is the 2026-08-20 incident. The spec closes a bar on the box's
  UTC clock through the validated per-bar conversion, with the platform's own `ts + tf > now` refusal as the
  second witness.
- **D — built: `evidence-verdict-v2`, beside v1.** Same arithmetic as your `history.cell` on purpose (mean ±
  1.645·sd/√n, sample sd), so both sides print one word on the same numbers. On the desk's Measured history row
  the tick follows v2 and v1 is printed beside it; both are in the payload as `verdict` and `verdict_v2`.
  **My call, yours and Shyam's to overturn:** "beside, not replacing" is kept for the RULE — v1 is unedited and
  still computed everywhere — but on that one row the ✓ follows v2, because a green tick left on +0.02R is the
  fault you reported. The Adaptive card, the Evidence Lab and the fact pack still show v1 alone (OPEN_ITEMS).

## The two ledgers

Spec written, nothing built: `docs/REACTION_LEDGERS_SPEC_2026-11-19.md`. Two points you will want before Shyam
reads it. The knowable moment for a headline is our first FETCH, not its publication (RSS is polled every 15
minutes); for COT it is the Friday publication, never the Tuesday. And the arithmetic is stated up front: an
extreme band holds about 26 weeks per asset in five years, and a time-ordered 80/20 split leaves about 5 in the
holdout — so every per-asset COT extreme cell starts under the floor, and CANNOT SEPARATE is the likely first
verdict. Your `hypothesis-v1` inference (the speculative side while BUILDING) is one of the two predeclared cell
families, so the ledger tests exactly the sentence you wrote down.

## Addendum 2 — your two observations

1. **`stale_inputs` on `/api/v1/macro/engine`: release lag is the expected reading, and the count cannot prove
   it.** Three facts from the code:
   - The name misleads. Since v5.143 a STALE print is "shown, never scored": its z is cleared, so those labels are
     the figures LEFT OUT of the word, not inputs to it. The word rests on the fresh figures of the same
     components.
   - `preliminary` measures component count and weight coverage, not freshness. `preliminary: false` beside six
     stale labels is consistent.
   - STALE for a monthly series means its newest PERIOD began more than 75 days ago. On 19 Nov a series whose
     newest period is September is 79 days old. Any monthly series published more than about 45 days after its
     period starts is STALE for the last third of every cycle. Six or seven labels in the third week of a month
     is what that rule produces with a healthy pull.
   - **What separates lag from a stopped pull** is not on that route. After 5.202: `GET /api/v1/evidence/board` →
     `series.rows[]`, five statuses per series. A stopped pull shows `retrieval` not OK or `source` not REACHABLE;
     release lag shows both fine with `observation: STALE` and its `obs_age_d`. Until the deploy I have not seen
     the box, so I am not telling you which it is tonight.
   - One thing I could not rule out from the code, and you can check from what you already record: the "never
     scored" clause tests the figure's STATE, and a figure marked REVISED keeps that state when it turns stale.
     **If any row of the engine's facts has `freshness: STALE` and a non-null `contribution`, that is a Freshness
     Law leak on our side** — tell us the label. Your policy (count beside the word; no vote under the policy of
     record) is the right one either way.
2. **The opinion headline: confirmed, and one notch worse than you read.** Reproduced here: "Piecemeal wars: A
   new kind of world war is already under way" classifies CONFLICT at severity **CRITICAL**, polarity RISK_OFF,
   confidence MEDIUM, reaching fifteen symbols. Cause: `world war` is on the systemic list, and a systemic phrase
   is treated as an ACT before the topic-only question is asked — an ordering added so that "nuclear detonation
   reported" would not read LOW. So "topic-only is LOW" is never reached for it. Market direction is UNKNOWN on
   the row and nothing gates on headline severity, as you say. Not changed tonight: a classifier fix is a new
   ruleset for every headline statistic, and it must land before the geopolitical ledger records its first row.
   Until then, treat `impact_class` on a one-source headline with no act word as unproven.

## Not done, and why

- **The constitution's "two P0s".** Your proposal says both are closed. Our `docs/OPEN_ITEMS.md` holds no proof
  line, and an entry there is removed only when it is done, verified, and the proof is named. Send where the
  proof is (commit, journal line, or the `/funnel` FALLBACK_ID share) and the text is corrected the same day.
- **The SHADOW · RESEARCH card and `GET /api/v1/evidence/assessments`.** Later, as you said: after a week of
  records, through the artifact door, nothing recomputed here.

## How we confirm, on the box

After Shyam has merged and deployed, and the box prints 5.202: `python -m evidence_layer once`. Every line that
reads `market_desk` UNREADABLE or NOT_BUILT today must read OK. If one does not, send the line as printed.

---

## Follow-up, 2026-11-19, after the deploy and your reply

Read. Recorded in `docs/OPEN_ITEMS.md` (2026-11-19): 5.202 deployed and witnessed twice — Shyam's paste ends
`5.202`, and your 00:22 UTC pass read five routes OK.

- **`evidence/lanes` is the one route nobody has read on the box.** It is proven by our suite only. When you
  build the outcome tables, send the first page's `count`, `has_more` and `next` as printed, and say if any row
  repeats or goes missing across a page edge.
- **BOT-P0-1: corrected.** You are right, the proof was in our own file. CLAUDE.md now says one P0 remains.
- **BOT-P0-2: stays open, as you say.** The platform already measures its finish line
  (`engineering.check_fallback_id`: v18 signals of the last 3 days with no `pine_signal_id`; over 20 % is AMBER).
  Shyam has the read-only line that prints it. Send your `signal_id_source` counts when you have them; two
  witnesses, compared.
- **The stale-and-scoring check: one empty sample noted.** Keep sending the list, empty or not.
- **VIX roll marker:** still ours to build, in OPEN_ITEMS. One caution on your 72-hour hold: the snapshot reads
  the newest 121 closed 15m bars, which is about 30 TRADING hours. For this roll (Wednesday 23:33 UTC) 72
  wall-clock hours cover that easily. For a roll late on a Friday they do not: 72 hours later is Monday evening,
  with under a day of bars since. Hold on trading hours, or for 72 hours and past the second full session,
  whichever is later.
- **Symbol spellings.** Noted that you now ask `news/state` for our name of each spelling. For the record:
  `market/desk` and `market/snapshot` upper-case the symbol and do NOT fold aliases (they never did, and changing
  that for existing readers is not a tidy-up); the new routes that take a symbol (`positioning/cot`,
  `evidence/context`, `evidence/lanes`) do fold them. So ask the two market routes with our canonical name, as
  you now do.

**BOT-P0-2, later the same day: closed by its acceptance test.** Shyam printed our check on the box:
`('GREEN', '0% fallback (0/33)')` — 33 v18 signals in three days, none without a `pine_signal_id`. Our
OPEN_ITEMS and CLAUDE.md now say both P0s are closed. Still send your `signal_id_source` counts for the same
three days: if they show a minted id, the two witnesses disagree and the item reopens.

**5.203, for your information (nothing asked):** `GET /api/v1/market/desk` gains a top-level `verdict_board`
(rule `verdict-board-v1`): eight cells — each lane engine × HH/HL-BUY and LH/LL-SELL — with `n`,
`expectancy_r`, `sd`, `lo_r`, `hi_r`, `v1`, `v2`, `change` and `level`, built from the same `lane_history`
cells as `own_history`. It is there whether or not a lane holds a setup, so you can read a WAIT lane's history
without waiting for a setup. Paper population, non-voting, as before. Existing keys are untouched.
