# EA events: the NQ-EA journal contract and the performance-matrix page

**Status:** contract live (v5.106), read model live (`/api/v1/ea/performance`),
page not yet built — this document is the brief for it.

## What arrives

The Gold/Silver Expert Advisor `NRTR_QML_MetalScalper` (repo
`NRTR_BOSS_LearningPanel.mq5`) journals **every plan event** as one JSON
object, appended to a local file on the MT5 box
(`MQL5/Files/NQ_events_<symbol>.jsonl`) and POSTed to this platform's
existing mirror endpoint:

    POST /webhooks/brain/signal
    X-Brain-Secret: <the brain webhook secret>
    Content-Type: application/json

Nothing new was added on the ingest side. The endpoint already stores the
raw payload verbatim (Iron Rule 2, append-only), keys rows by `signal_id`
(idempotent: the same plan updates the same row) and writes a
`status_change` event to the timeline on every status change.

One plan = one `signal_id` = `NQ:<broker symbol>:<order comment>`, e.g.
`NQ:XAUUSD:NQ-Q1788220800` (QML M5, keyed by the head's time),
`NQ:XAUUSD:NQ-R1788230400` (radar), `NQ:XAUUSD:NQ-S1788231000` (scalp).

### Fields (APPEND-ONLY: added, never renamed or removed)

| field | meaning |
|---|---|
| `signal_id` | stable per plan, see above |
| `system` | `NQ-EA` (a third stream beside `v18` and `v7`; `normalize_system` keeps it) |
| `ea_version` | the EA's own version string |
| `symbol` | broker symbol as MT5 spells it (`XAUUSD`, `XAGUSD.m` ...); the platform canonicalises to `GOLD` / `SILVER` on ingest and keeps the verbatim value in `raw_payload` |
| `tf` | `1` scalp, `5` M5 plans, `15` swing plans |
| `direction` | `BUY` / `SELL` |
| `entry`, `sl`, `tp1`, `tp2`, `rr` | the plan's levels; `rr` = TP1 distance ÷ risk |
| `grade` | the plan kind (`QML`, `PULLBACK`, `NY TRAP`, `RADAR`, `SCALP`) — reuses the platform's grade column so existing filters see it |
| `status` | platform vocabulary: `pending` (armed / placed), `executed` (filled), `closed` (tp1 / sl / false break), `cancelled` (expired / regime turned / replaced). **Never `approved`**: that word fans out Telegram alerts |
| `outcome` | `win` / `loss` / `open` / `` |
| `fired_at` | epoch seconds of the plan's creation (close of the bar that made it) |
| `ts` | epoch seconds of the event |
| `event` | `armed`, `placed`, `rejected`, `filled`, `tp1`, `sl`, `false_break`, `expired`, `cancelled`, `replaced`, `closed_by_ea`, `scalp_open`, `sl_moved` (the EA moved a stop: the PROFIT LOCK or a missing-SL restore), `hand_managed` (EA 1.10.0: the human changed the SL / TP, the EA stepped back) |
| `plan_kind` | same as grade; `plan_status` the EA's own status text (`WAITING FOR FILL`, `FILLED - RUNNING`, `reached TP1`, `hit SL`, `FALSE BREAK`, `expired unfilled`, `cancelled - regime turned`, `replaced by newer`; scalps: `active`, `reached TP`, `hit SL`, `time stop`) |
| `plan_tf_sec` | 60 / 300 / 900 |
| `level`, `level2` | the structure behind the plan: QML neck / head; pullback swing / impulse extreme; NY trap swept level / sweep extreme; radar level / SL swing |
| `risk` | SL distance in price |
| `account_mode` | `demo` / `real` |
| `magic` | the EA's magic number |
| `regime5`, `ctx15` | M5 regime and M15 context at the event |
| `risk_pct` | the risk input at the event |
| `radar_score` | radar plans only, 0–10 |
| `ticket`, `lot`, `retcode`, `price`, `reason`, `pl` | on broker events (`placed`, `rejected`, `scalp_open`, `closed_by_ea`) |
| `session` | **EA 1.10.0 (2026-10-17), append-only:** `ASIA` / `LONDON` / `NY` / `OFF` from the EA's AUTO clock at the moment the event was recorded. The first per-trade session evidence; the session heatmap in the brief below can now be built from it. Older events have no key = UNKNOWN, never a default |
| `sl`, `tp` on `sl_moved`; `sl`, `tp`, `expected_sl`, `expected_tp` on `hand_managed` | the stop / target the EA set, and on `hand_managed` the pair it expected against the pair it found. `reason` on both names the rule in words (`PROFIT LOCK: ... reached the threshold +0.70R`, `SL MISSING (HAND-MANAGED): ...`, `HAND-MANAGED: ... differ from the EA's ...`). `closed_by_ea.reason` since 1.10.0 starts with the rule: `SMART EXIT (M5 flip)`, `SMART EXIT (M1 turn)`, `STRUCTURAL CUT (InpSmartFlipCutLoss)`, `NEWS:`, `WEEKEND:`, `scalp time stop`, `radar FALSE BREAK` - so a protective exit and an early close can be told apart in the matrix |

The EA queues events the platform does not accept (up to 300) and retries
them in order; the local file is the durable record. A gap in the platform
is therefore recoverable by replaying the file (every line is a valid POST
body) — a small `scripts/replay_ea_journal.py` is the obvious follow-up.

## The read model (live)

`GET /api/v1/ea/performance?days=30&symbol=XAUUSD` (API key, read scope)
returns, per plan kind and also per symbol and per account mode:

    armed, placed, filled, win, loss, false_break, no_fill, running, unknown,
    closed, win_rate (over closed fills), fill_rate (filled / armed),
    avg_rr, evidence ("n<20 = luck" / "n<100 = early" / "n>=100")

`placed` is counted from `WebhookLog` (it is an intermediate event the
final row no longer carries). Outcomes are the EA's own words; the read
model never re-derives an outcome from prices, and it never ranks kinds.
Source: `app/services/ea_performance.py`, tests in
`tests/test_ea_performance_574.py`.

## The page to build (brief)

One dashboard page, **EA Performance**, read-only, fed by the endpoint
above. Its job is to answer "which setup earns its slot?" with the
Evidence Law printed on every cell.

1. **Matrix** (the centre of the page): rows = plan kinds (QML M5,
   PULLBACK M5, NY TRAP, SWING QML, SWING PB, RADAR, SCALP); columns =
   armed · placed · filled · fill % · win · loss · false break · win % ·
   avg RR · evidence. Cells with `n<20 = luck` render grey, never bold;
   `n>=100` is the only state that may render a colour for win %.
2. **Filters**: window (7 / 30 / 90 days), symbol (GOLD / SILVER / all),
   account mode (demo / real / all), direction.
3. **Per-plan drawer**: click a cell → the plans behind it, each with its
   timeline from `signal_events` (armed → placed → filled → tp1 ...),
   levels, the M5 regime and M15 context at arming, and for radar plans
   the score. This is where a false break is inspected: what the score
   said, what the price did.
4. **Session heatmap** (second iteration): armed and win % by server hour,
   per kind. The NY trap is session-bound by design; the others are not,
   and this is where that assumption gets tested.
5. **R-multiple curve** (second iteration): cumulative R over closed fills
   per kind, from `rr` and outcome, with the n on the axis. Not money — the
   lot size is a risk-input decision, not a strategy property.
6. **What the page must not do**: rank kinds under n<20; show a win rate
   without its n; mix demo and real without the split visible; compute an
   outcome from candles when the EA already stated one; offer any button
   that changes a risk input or sends anything to the EA (the platform
   observes, it never trades — Iron Rule 1).

### Is it a good idea?

Yes, and for one reason above the others: the EA's `RECORD` row shows the
record of the **loaded history window** (8 days, per chart). This page is
the only place the record accumulates across restarts, symbols and weeks,
which is what the Evidence Law needs before any kind is promoted or
retired. Two independent populations agreeing is the standard (Evidence
Authority): the EA's own journal and, later, the broker's deal history
via `mt5_reporter` ticket attribution (`SignalAttribution`, v5.34) — the
`ticket` field on `placed` / `scalp_open` events is the join key for that.
