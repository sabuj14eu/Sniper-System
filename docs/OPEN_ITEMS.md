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

## How to close an item here

Delete it only when it is *done and verified*, and say where the proof is
(test name, migration, or a live check). Moving an item to "won't do" is a
legitimate outcome; silently dropping it is not.
