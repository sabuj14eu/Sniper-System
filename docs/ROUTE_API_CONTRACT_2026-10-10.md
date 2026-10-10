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
the bot's `/health` as `source_gate`.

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
