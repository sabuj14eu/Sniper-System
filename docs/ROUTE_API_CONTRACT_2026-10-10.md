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

7. **ASK-ROUTE-3 — ANSWERED by the bot side 2026-10-10 (v7 PR 4): (a) close rows carry `exit_reason`
   TP1/SL/BE/MANUAL/UNVERIFIED/UNKNOWN, `exit_price`, `bars_held`, `bars_tf_min`, `partial_done`,
   `be_done`; (b) the journal arrives verbatim as artifact kind `v7_trades_journal` in batches
   (`hand_over_trades.py --post`), the A-vs-C table is the platform's (built, v5.122); (c) every route
   decides on 15m, `tf` on the record. Original ask kept below.** The second population for the
   exit replay (bot side, v7). Platform v5.120
   replays variant C (NRTR(14, 2.0) regime-flip close on 15m + 3-bar time stop) over the broker's
   closed trades, per arm / route / symbol (`services/exit_replay.py`, `scripts/exit_replay.py`).
   Evidence Authority needs v7's own population to agree before any exit rule moves. Asks, all
   append-only: (a) on the closed-trade record v7 posts (`kind=executor_outcome` / the attribution
   close post), add `exit_reason` (v7's own word: TP1, SL, PARTIAL, BE, MANUAL, …), `bars_held` and
   `exit_price` where missing, so A is read from v7's journal and not only from the reporter; (b) run
   the same rule on `learning/trades.jsonl` on the box and post the per-symbol A-vs-C table (or hand
   the file to the UI side) — the platform's module is importable and pure (`exit_replay.replay_trade`,
   `nrtr_regimes`); (c) tell the UI side if v7's decision bar is not 15m for any route (the replay's
   regime clock follows the decision bar). Nothing is asked of the bot's live management.

8. **ASK-ROUTE-4 — stop and target on the broker row (reporter, Windows box).** 195 of 206 closed
   rows on the platform carry `sl=None, tp=None`. `POST /api/v1/heartbeat/trade` already has the
   fields (`api_v1.py` stores them); the reporter does not fill them. Ask: send the position's SL
   and TP at open and the final values at close, append-only. Until then the exit replay reads the
   ENTRY stop from the attributed decision row (`exec_sl`/`exec_tp`, else `sl`/`tp1`), so coverage
   equals attribution coverage.
9. **ASK-ROUTE-5 — the v7 heartbeat push (v7 box). CLOSED 2026-10-10: stale `PLATFORM_SECRET`, fixed on the box, 200 witnessed. Remaining ask: log non-2xx on the push.** The platform's newest `v7_heartbeat` is from
   2026-09-24 14:04Z. Please read `logs/bot.log` for the platform push result and confirm
   `PLATFORM_URL` / `PLATFORM_SECRET` against the platform's current `BB_BRAIN_WEBHOOK_SECRET`.
   Every route field the contract names arrives through that push; the board is UNKNOWN until it
   does.

## 7. ROUTE C fields (bot side, 2026-10-10 later)

| field | where | values |
|---|---|---|
| `route` | v7 payload and v7_decision record | `independent_bot` |
| `engine` | v7 payload (record: asked, 6.6) | `auto-live-v1` today; registry `V7_INDEPENDENT_ENGINES` |
| `decision_id` | v7 payload; record: under `council_decision_id` today | 16 hex of `engine:SYMBOL:SIDE:bar_ts` |
| `candidate_ts` | v7 payload (record: asked) | epoch of the closed 15m bar that touched the level |
| `pine_dependency` | v7 payload | `NONE` |
| `independent_engines` | v7 heartbeat and `/health` | list of registered engines, e.g. `["auto-live-v1"]` |
| refusal | v7_decision `status=blocked`, reason `source gate: independent_bot refused: …` | engine missing / not registered / pine_dependency / id / candidate stale or future |

UI rule: independent_bot is one population PER ENGINE; it is orthogonal to `source_gate` (trades
in both modes), so a `pine_mirror` and an `independent_bot` fill in the same window is not a
two-routes finding; `pine_mirror` + `council_forward` traded in one window still is.

## 5. Platform implementation status (UI side, v5.116, 2026-10-10)

Built and tested on the platform, against the field names above, before the first live
`route` value exists:

| contract line | where | state |
|---|---|---|
| never pool; n per cell | `app/services/routes.cells` → soak table `#soak-routes-table`, v7 Desk `#v7-routes`, "by source" cut by route first | IMPLEMENTED · TESTED (`tests/test_routes_5115.py`) |
| ROUTE B join on `council_decision_id`, shown as a number | `routes.route_b_join` → `three_way/n`, plus "forwards the brain posted that v7 never answered" | IMPLEMENTED · TESTED |
| heartbeat `source_gate` is the authority, with its window | `routes.gate_state`: MEASURED · NOT REPORTED · STALE/DOWN · NO HEARTBEAT; only MEASURED names a trading route | IMPLEMENTED · TESTED |
| shadow counters, "would have forwarded" | `routes.shadow` from `v7_forward.would_forward` | IMPLEMENTED · TESTED — reads NO ROWS until §6.1 |
| refusals are evidence | `gate_refusals` per cell (reason starting `source gate: `), labelled the control sample | IMPLEMENTED · TESTED |
| `route` absent = UNKNOWN, no backfill | `routes.route_of`; the UNKNOWN cell is its own row; soak dimension says "route absent on all N rows" | IMPLEMENTED · TESTED |
| no button sets the flags; nothing says GO | the desk block has no form/button/input; tests assert the word GO is absent | IMPLEMENTED · TESTED |
| soak board | dimension **7 · routes kept apart** (UNKNOWN → CLEAN / FINDING / CANNOT SEPARATE), findings `forward_without_id`, `forward_unmatched`, `forward_unanswered`, `two_routes_traded`, `gate_invalid_yet_traded` | IMPLEMENTED · TESTED |
| lanes | the Trade Desk lanes read no v7 row today (no pooling exists to undo). Law recorded: any lane-vs-v7 comparison takes the v7 side **per route**, `route` before side and with-trend (`desk.distance_confounders` order) | DOCUMENTED, nothing to build until a lane page reads v7 fills |

Deployment of v5.116 to the box: NOT DONE from this window (no box access). Until deployed, every
route cell on app.signalmesh.dev is absent, not UNKNOWN.

## 6. What the UI side needs from the bot side (asks, append-only, none urgent before deploy)

**Status 2026-10-10 (later), after the bot side's answer:** 6.1 DONE (brain `cfe5737`,
`v7_forward` on the mirror payload, absent stays absent). 6.2 CONFIRMED (status `blocked`,
reason starting exactly `source gate: `). 6.3 CONFIRMED as intended: a malformed id is kept
verbatim, a missing one stays absent, the reason text says which — the platform now counts such
rows as **refused invalid** and files no finding on them (v5.117). 6.4 CONFIRMED. 6.5 no ask.
6.6 DONE in v7 main `e017a2d` (deployed 2026-10-10): independent_bot records carry `engine`,
`candidate_ts`, `independent_decision_id`.

6. **ROUTE C record fields (ASK-ROUTE-2).** The v7 payload from `auto_live.py` carries `route`,
   `engine`, `decision_id`, `candidate_ts`, `pine_dependency`; the v7_decision record the platform
   receives (`core/v7_status.build_decision`) copies `route` and puts the gate's decision_id under
   `council_decision_id` for ANY route, and copies neither `engine` nor `candidate_ts`. Ask: append
   `engine`, `candidate_ts` and `independent_decision_id` (= the candidate id) to the record for
   ROUTE C rows, append-only, so a council-named key never carries an engine id and the platform
   can cut independent_bot by engine from the bot's own word. Until then the independent_bot cell
   reads engine **UNSTATED** (never inferred from `system=AUTOLIVE`), and the reader takes
   `independent_decision_id` first, then `council_decision_id`.

1. **The brain's mirror must append `v7_forward`.** `brain/src/main.py` sets
   `dispatch_result["v7_forward"]` and calls `mirror_decision(..., dispatch_outcome=dispatch_result)`,
   but `platform_mirror.build_platform_payload` never reads it, so the platform receives no forward
   record and the ROUTE B shadow population reads **NO ROWS** here. Ask: add
   `"v7_forward": (dispatch_outcome or {}).get("v7_forward")` (absent stays absent) to the payload.
   The platform reader already accepts the flat key and `signal_raw.v7_forward`.
2. **Confirm the refused copy is journaled.** `bot.py` returns `{"status":"blocked","msg":"source gate: …","route":…}`
   before the strategy filters; `webhook()` records every `blocked`/`skipped` result through
   `record_decision`, so the refusal should reach `/webhooks/brain/decision` with `reason` starting
   `source gate: `. The platform counts exactly that prefix. If the prefix ever changes, say so — the
   control sample depends on it.
3. **`council_decision_id` on the refused forward.** `build_decision` reads `p.get("_council_decision_id")
   or p.get("decision_id")`; under `V7_SOURCE_GATE=pine` the gate sets `out["decision_id"]` from the
   payload, so the refusal carries it — good. Under `council` with an INVALID approval the id may be
   absent or malformed; the platform then files `forward_without_id` as an OPEN finding. If that is
   the intended shape for an invalid approval, tell the UI side and it will label it "invalid
   approval" instead of "missing join key".
4. **Heartbeat `source_gate` cadence.** The gate word is trusted only inside the existing v7
   heartbeat window (2 missed beats = STALE). No change asked; stated so nobody reads a 40-minute-old
   `council` as current.
5. **Fills.** v7 fills reach the platform from the MT5 reporter and join by comment (attribution-v1);
   their route is taken from the traded v7 decision row. `TradeRecord.route` is v7's own journal and
   is not posted here — no ask, just the stated join.


## 8. THE MT5 SENSOR (BSmt5) — Pine's successor on the brain's door (Shyam's decision 2026-10-11)

**Decision, word for word (Shyam, 2026-10-11):** build the MT5 sensor into
the brain's door as Pine's successor. Runs on C:\MT5_sensor (53081172,
investor password, cannot trade). Payload = the Pine contract (system,
signal, direction, signal_id, symbol, tf, entry, sl, tp, tp1, tp2, rr,
grade, plus secret) with `system=BSmt5`, `pine_ver=mt5-sensor-<version>`,
`payload_schema=2`, one post per closed bar, frozen per version. Bot side
opens nginx and the ingress guard for 164.68.126.105, adds BSmt5 to v7's
trust list, keeps it a separate population from v18 Pine rows. Start with
the family v7 trades, SMART_SCALP 15m.

**Platform status (v5.132, built before the first post):** `BSmt5` in any
spelling normalises to the arm `mt5` — a THIRD arm beside `v18` and `v7`,
never the v18 bucket. The sensors line on /v7 and /soak carries an "MT5
sensor" witness with its own clock (NEVER HEARD until the first row, then
HEARD / SILENT after 48 h / CLOCK AHEAD on a future stamp); silence after
the first row is a soak finding (`mt5_silent`), a future stamp is
`mt5_clock_ahead`. The sensor-version table lists `mt5-sensor-<version>`
as its own instrument, so MIXED SENSOR POPULATION is said whenever Pine and
MT5 rows share a page — by design, never pooled. Unknown keys pass through
(append-only); nothing here dispatches.

**The field list the platform needs on every post (the answer to "send me
the field list you emit before the first post" — these are the platform's
requirements; the emitter's list must cover them):**

| key | requirement | why |
|---|---|---|
| `system` | `BSmt5` exactly, never `BSv18` | the arm; one word carries one fact |
| `pine_ver` | `mt5-sensor-<semver>`; bump on EVERY logic change | the frozen-sensor law: a version that changes measures nothing |
| `payload_schema` | `2` | lets a reader refuse a shape it does not know |
| `signal_id` | deterministic: `MT5-<SYMBOL>-<tf>-<bar_ts>-<BUY\|SELL>` | a re-post of the same bar must dedupe (the platform merges by signal_id / pine_signal_id); a random id would double-count |
| `fired_at` | epoch **milliseconds UTC** from `TimeGMT()` — never `TimeCurrent()` (server time, EET/EEST) | the two-witness clock law; the NQ-EA stamps server time and reads CLOCK AHEAD on every page |
| `bar_ts` (new, append) | the CLOSED bar's open time, epoch ms UTC | joins the row to the candle it was born on; lets the platform catch the seasonal server-clock error per bar |
| `symbol` | the platform's canonical name (GOLD, SILVER, US100, US30, GBPUSD, BTC, ETH, XRP …) | the funnel, lanes and exit replay key on it |
| `broker_symbol` (new, append) | the raw MT5 symbol (XAUUSD, US100.cash …) | provenance; the platform never guesses the mapping |
| `tf` | the Pine encoding: `"15"` for 15 m | same reader as Pine |
| `signal` | the family name, `SMART_SCALP` first | the family cut |
| `direction` | `BUY` / `SELL` | — |
| `entry`, `sl`, `tp`, `tp1`, `tp2`, `rr`, `grade` | the Pine meanings, numbers as numbers | the exit replay reads the PRINTED stop on the v7 arm |
| `account` | `53081172` | the sensor's identity line |
| `origin` (new, append) | `mt5_sensor` | so no reader can mistake it for the session caller |
| `secret` | in the body as Pine does | never logged, never echoed |

**One ask back to the bot side (v7):** when v7 acts on a BSmt5 row, its
decision row must carry `sensor_system: BSmt5` (and `BSv18` for Pine rows),
so the platform can cut route × sensor. Today a v7 decision born from the
MT5 sensor would read `pine_mirror` by mechanism and the two sensors would
share a cell — exactly the pooling the decision forbids.

**What the platform will say on the first post:** /v7 and /soak "MT5 sensor
HEARD (0.0h ago · GOLD MT5-… · mt5-sensor-0.1)"; the funnel grows a third
arm; the sensor table reads MIXED SENSOR POPULATION with the new version's
first/last dates; nothing changes a gate.


**Status 2026-10-11 (bot side, relayed):** `sensor_system` is on v7 decision
rows and trade records from v7 main 7bd272c (values as the payload named
itself: BSv18, BSmt5, AUTOLIVE; absent = UNKNOWN). BSmt5 is trusted and
gated like BSv18 in v7; the brain takes it on the council path unchanged.
The door is OPEN for BSmt5 from 164.68.126.105 (nginx has no address list
on /webhook/, the brain's ingress guard lists the VPS). The field list
above is accepted as the contract: `fired_at` from TimeGMT(), `bar_ts` as
the closed bar's open in UTC ms, `signal_id` MT5-<SYMBOL>-<tf>-<bar_ts>-<dir>,
`origin=mt5_sensor`, `tf="15"`, secret in the body so the door can be locked
later without a second change. The first post can go whenever the EA is
ready. **Platform v5.133 reads `sensor_system`:** route cells are
(route, engine, sensor); absent = UNKNOWN, never inferred.
