# ROUTE API CONTRACT — bot side ↔ UI side, 2026-10-10

For the UI developer (Sniper-System, app.signalmesh.dev). Append-only, no field renamed or
removed (Iron Rule 2 on both sides). Nothing here asks the platform to route, dispatch or reset
anything (platform Iron Rule 1).

## 1. New fields on records the bot already posts

`POST /webhooks/brain/decision` (kind `v7_decision`, stored verbatim in `raw_payload`):

| field | type | values | present when |
|---|---|---|---|
| `route` | string | `pine_mirror` · `council_forward` · `independent_bot` | every decision evaluated by a v7 that carries the source gate; ABSENT on older bots = UNKNOWN, never default it to pine |
| `council_decision_id` | string, 16 hex | the brain's id of the council verdict | ROUTE B only |
| `status` = `blocked`, `reason` starting `source gate: ` | | the gate refused (mirror under council mode, forward under pine mode, invalid approval, invalid mode, independent_bot) | when refused |
| `status` = `skipped`, `reason` = `duplicate decision_id` | | a council verdict re-forwarded | ROUTE B only |

`POST /webhooks/brain/artifact` (kind `v7_heartbeat`): `source_gate` = `pine` · `council` ·
`invalid` · `UNKNOWN` — the EFFECTIVE backend state read from the bot's environment. Also on
the bot's `/health` as `source_gate`. **Added 2026-10-10 (same day):** `independent_engines`
(list of registered ROUTE C engines, default `["auto-live-v1"]`; `"UNKNOWN"` if unreadable).

ROUTE C rows (`route=independent_bot`) come from the existing engine `auto-live-v1`
(`auto_live.py`, posts `system=AUTOLIVE`, `type=AUTO_PULLBACK`, `engine`, `pine_dependency=NONE`,
`signal_id` `AL-<SIDE>-<SYMBOL>-<bar_ts>`, and since 2026-10-10 `route`, `decision_id`
(16 hex, one per engine/symbol/side/bar) and `candidate_ts`). On the v7 decision record the id
lands in `council_decision_id` as well (the field name is historical; for ROUTE C it is the
candidate's own id, never a council's). **ASK-ROUTE-2 (v5.116) done:** `independent_bot` rows now also carry `engine`, `candidate_ts` and `independent_decision_id` (same value as `council_decision_id`, under its own name). Join ROUTE C fills on it. An `independent_bot` row
whose `reason` starts `source gate: independent_bot refused:` is a refused candidate (engine
not registered, stale bar, malformed id) and is the ROUTE C control sample.

Confirmations given to the UI side on 2026-10-10 (their three questions): (1) yes — a gate
refusal reaches `/webhooks/brain/decision` as `status=blocked` with `reason` starting exactly
`source gate: `; (2) an INVALID approval under council mode carries `council_decision_id` only
when the payload carried a `decision_id` at all (malformed ids are kept verbatim; a missing id
stays absent) — that shape is intended, and the `reason` text names which; (3) yes — the gate
word is trusted only inside the heartbeat's staleness window; outside it is UNKNOWN.

Brain journal / mirror rows (`/webhooks/brain/decision` from the brain, `signal_raw.v7_forward`):
`{mode: off|shadow|live, route: council_forward, forwarded: bool, would_forward: bool,
decision_id, reason, status, response, error}`.

Trade records (v7 `learning/trade_memory`, reaching the platform through the existing
attribution posts): `route`, `council_decision_id`.

## 2. What the UI must do with them

1. **Never pool routes.** Every v7 statistic (soak board, lanes, funnel, scorecards, expectancy,
   PF, drawdown) is shown per route, with n per cell. A pooled number is a finding only when
   each route agrees (Evidence Authority, two populations).
2. **Join ROUTE B** v7 fills to brain decisions on `council_decision_id` ↔ brain `v7_forward.decision_id`,
   and both to the Pine alert on `signal_id`. Show the three-way join rate as a number, not a
   colour.
3. **Show the gate state** from the heartbeat `source_gate`, with its staleness window, as the
   authority for "which route is trading". A toggle in the UI is not proof; a heartbeat older
   than its window is UNKNOWN (Freshness Law).
4. **Shadow counters:** brain rows with `v7_forward.mode=shadow` and `would_forward=true` are
   the ROUTE B shadow population. Count them, show n, label "would have forwarded", never as
   approvals that traded.
5. **Refusals are evidence:** in council mode the mirror's refusals (`source gate: pine_mirror
   refused`) are the control sample. Show them beside the forwards, not as errors.
6. `route` absent = UNKNOWN, shown as such. Do not backfill `pine_mirror` onto old rows.

## 3. What the UI must NOT do

No button that sets `V7_SOURCE_GATE` or `V7_FORWARD_MODE`; both are `.env` decisions on the
boxes, logged in the audit trail by a human. No display may say GO.

## 4. Status

Bot side: implemented and tested in the repos (v7 284 tests, brain 121 + 76), DARK by default.
Not deployed. The UI side can build against this contract now using the field names above; the
first live `route` values arrive after the v7 deploy of this branch.

## 5. ASK-ROUTE-3 (platform v5.119, exit replay's second population) — bot-side answer, 2026-10-10

(a) **Close records now carry the exit in v7's own words.** On the close row v7 posts
(`status=closed`, `outcome{...}`) and on the journal close row (`learning/trades.jsonl`,
`_type=close`): `exit_reason` ∈ `TP1 · SL · BE · MANUAL · UNVERIFIED · UNKNOWN`, `exit_price`
(= `close_price`, under its own name), `bars_held` (whole decision bars), `bars_tf_min` (the bar
the clock follows), `partial_done`, `be_done`. Derivation, from what v7 measured only: the broker
deal's close comment (`tp` → TP1; `sl`/`stop` → BE when v7 had moved the stop to breakeven, else
SL; empty/manual/v7 → MANUAL), no deal found in `/history` → UNVERIFIED, anything else → UNKNOWN.
**PARTIAL is not a final exit:** a partial close rides the row as `partial_done=true` beside the
word for the remainder. Older rows lack the keys (absent = UNKNOWN). Not deployed yet.

(b) **The journal is handed over verbatim, not replayed on the box.** The bridge serves only the
last 120 bars, so v7 cannot run the replay honestly over its history; `hand_over_trades.py`
posts `learning/trades.jsonl` in batches of 200 to `/webhooks/brain/artifact` as kind
`v7_trades_journal` (`title`, `generated_at`, `batch`/`batches`, `rows_in_batch`, `rows_total`,
`account`, `rows`). Dry run by default; `--post` sends; each batch is delivered only when the
receiver answers `ok`. The A-versus-C table per symbol is the platform's to produce from those
rows with its candle store. Run on the box by Shyam after the deploy.

(c) **Decision bar per route: 15m everywhere today.** `pine_mirror` and `council_forward` decide
on the Pine alert's bar (`tf` on the record; BSv18 alerts are 15m); `independent_bot` on
auto-live-v1's `TF_MIN = 15`; the brain's session caller posts `tf = "15"`. The record's `tf`
(and `bars_tf_min` on close rows) is the authority, never an assumption; if a route ever
decides on another bar the field changes with it.
