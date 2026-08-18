# OPEN ITEMS — written down so they don't stay "later" forever

Last reviewed 2026-08-17. Phase 1 is complete **as engineering** on both
sides (see `V7_SELF_DEPENDENCE_PLAN.md` §3 and its status ledger). Nothing
below blocks the Phase-1 dataset; all of it is real.

The rule this file exists for: an item deferred in conversation is an item
forgotten. Anything not in the repo does not exist.

## Platform (this repo)

**PLAT-SEC-1 — rotate the v7 webhook secret.** A v7 webhook secret was
pasted into a chat window weeks ago and has not been rotated since. Status:
**deferred by explicit user decision** — the standing instruction is that
security, passwords and API keys wait until demo development ends, and all
accounts are DEMO. Recorded here so the decision is a *choice* and not an
oversight.
- What it protects: the brain→platform ingest endpoints (`/webhooks/brain/*`),
  which are read-only mirrors — a leaked secret lets someone POST false
  signals/candles/bias into the platform's records. It cannot place a trade
  (Iron Rule 1), but it can poison the evidence tables the whole V7 plan
  depends on.
- Rotation when wanted: set the new value in the platform `.env`
  (`BB_BRAIN_WEBHOOK_SECRET`) and in the bot box's poster config, restart
  both, verify a candle POST returns 200. Never echoed to chat or logs
  (Iron Rule 4). Roughly a five-minute job with a short outage window.
- Do this **before** any real-money account exists, not after.

## Bot box (brain-v2 / v7 — coordinate via the user's brain session)

**BOT-P0-1 — journal outcomes are never filled.** `outcome`, `pnl_net` and
`exit_reason` write `None` and nothing backfills them. Consequence here: the
platform's own outcome tracking (`_resolve`, `collector.resolve_detailed`,
`market_memory.resolve_snapshots`) is unaffected because it scores from
stored candles by fixed rules — but the *broker's* truth about what actually
happened to a real order stays unavailable, so realized fills can never be
compared with our modelled ones. Matters at Phase 4/5, not before.

**BOT-P0-2 — the brain mints its own `signal_id` instead of adopting
Pine's.** The executor's dedupe guard is keyed on the minted id, so it cannot
catch a genuine Pine duplicate.
- Platform compensation already in place: `opportunity.group_signals` treats
  `pine_signal_id` as authoritative and falls back to a deterministic
  join (symbol + direction + entry within 30 minutes), **labelled
  `FALLBACK_ID` on `/funnel` and the asset page** so a joined-by-guess row is
  never mistaken for a joined-by-id row.
- Measurable finish line: when the brain adopts Pine's id, the share of
  `FALLBACK_ID` groups should fall toward zero. That column is the
  acceptance test — no new instrumentation needed.

## Pine provenance (recorded 2026-08-17, from the bot box's audit)

**PINE-1 — two stale copies of the indicator exist.** `pinev18.6` is an
EMPTY repo, and the Pine copy inside `brother-brain-v2` is a stale v18.7
snapshot. The real **v18.12** lives in this repo at `pine/`. Anyone
reading either of the other two will draw conclusions about code that is
not running. The only proof of what is ACTUALLY live is the `pine_ver`
field on the brain journal — grep that, never a repo file. Deleting or
clearly marking the two stale copies is a bot-box housekeeping task.

## Broker instrument facts (probe, 2026-08-17) — read before staging a coin

- **LINKUSD does not exist on this account.** It never resolved even after
  `symbol_select`. Dropped from staging; our alias and 24/7 entries are
  harmless but moot. Do not re-add it without a fresh probe.
- **SOLUSD: `volume_min` 1.0, `volume_step` 1.0** — whole lots only. On a
  small demo account that is a very coarse risk grid: position size cannot
  be tuned, so risk per trade is whatever one lot happens to be.
- **ADAUSD: `volume_min` 100.0** — the minimum position is 100 lots. The
  sizing maths must be checked before this is enabled, bot-side.
- **BTC/ETH controls:** digits 2, tick 0.01, min 0.01 — matches live.
- ⬜ **Still needed from the probe:** the `digits` value for SOLUSD. Our
  display precision (SOL=3) is currently an assumption, and a wrong digit
  count collapses two tradable levels into one displayed price. ADA=5
  is confirmed against the probe.

**Cross-system lesson recorded (bot box, same probe):** the v7 bot renames
`XRPUSD`→`RIPPLE` and `LTCUSD`→`LITECOIN` internally, the bridge had no
entry for either, and unmapped names pass through verbatim — so MT5 was
receiving the literal string `RIPPLE` and rejecting every v7 XRP and LTC
order. Invisible for as long as it ran, because a bad alias looks exactly
like a working symbol until an order is actually attempted. This is the
same failure the platform's canonical-symbol layer exists to prevent, one
hop further down. **Any new instrument must be probed end to end — name
resolves, spec returns, one order attempted — before it is enabled.**

## Deferred: a `/v7` page on the PLATFORM

`docs/HANDOVER_V7_DESK.md` describes it and is still valid, but the work
is **deliberately not started**, for one reason: v7 does not post to the
platform yet (`PLATFORM_URL`/`PLATFORM_SECRET` unset on the v7 box), so
the page would render empty. The bot box already serves a working V7 Desk
at `/api/v7/desk/page`, which covers the need today.

Build the platform page only when BOTH are true: (a) the v7 emitter is
live and `decision_events` shows `system='v7'` rows, and (b) there is a
reason to see v7 beside the Phase-1 evidence — the one thing the bot
dashboard cannot show is "v7 said WAIT here, and this setup class has
done X, n=Y". That is the page's only real justification; without it,
two dashboards showing the same thing is waste.

## How to close an item here

Delete it only when it is *done and verified*, and say where the proof is
(test name, migration, or a live check). Moving an item to "won't do" is a
legitimate outcome; silently dropping it is not.
