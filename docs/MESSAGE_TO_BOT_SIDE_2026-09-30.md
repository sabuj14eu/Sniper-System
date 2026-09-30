# Message to the bot side (brain / v7 / Windows executors) — 2026-09-30

From the platform session, v5.105. Paste-ready; nothing here asks you to
change code on the Contabo box.

## What changed on the platform

- A new read-only page, `/metal`, shows the NRTR Gold/Silver EA's own panel
  state under `ANALYSIS ONLY — DEMO — NOT A TRADE SIGNAL`.
- A new door, `POST /webhooks/metal/telemetry` (X-Brain-Secret), stores the
  EA's snapshot verbatim in a new table `metal_telemetry`. It touches no
  `Signal`, no lane, no council, no planner, no slot, no executor — tests
  over the import graph enforce it.
- Nothing in the v18 / v7 payload contract, the council, the dispatch or
  the executors changed. The lanes' gates and thresholds are exactly v5.104.

## What the bot side must NOT do

- **Do not mirror `/webhooks/metal/*` in nginx** to the v7 bot or the brain.
  The witness talks to the platform only; there is no consumer of this
  data on your side, by design.
- **Do not feed `metal_telemetry` or `/metal` into the council, v7's
  filters, session_caller or any scorecard.** It is a demo EA's own state,
  not evidence of anything on your populations.
- **Do not run the NRTR EA on 52901228 or 52834417** (the executors' MT5
  terminals). Iron Rule 1: nothing bypasses the council; a second EA on an
  executor's terminal is a second decision-maker on the same account.

## What is needed from your side — only if you own the Windows box

1. A **separate MT5 terminal logged into a fresh DEMO account** on the
   Windows server (not XTB real, not the executors' accounts).
2. Install `NRTR_QML_MetalScalper.mq5` **1.6.0** (repo
   `NRTR_BOSS_LearningPanel.mq5`, branch `claude/modest-meitner-8ma5qm`,
   commit e10f695), F7 = 0 errors — MetaEditor was not available in the
   build box, so F7 is the one check not yet run.
3. Charts XAUUSD M1 and XAGUSD M1, EA inputs:
   `InpTelemetryUrl = https://status.signalmesh.dev/webhooks/metal/telemetry`,
   `InpSignalMeshSecret = <the brain webhook secret>`,
   `InpAllowRealAccount = false`. Allow the URL under Tools → Options →
   Expert Advisors → WebRequest. Algo Trading button OFF (pure witness).
4. Tell the platform side: the broker name and server (for the page's
   "witness" line), and the Experts log line
   `NQ telemetry: snapshot accepted by SignalMesh (ANALYSIS ONLY)`.

## One decision for Shyam, flagged on both sides

The EA authenticates with the **brain webhook secret** (shared). A dedicated
`BB_METAL_WEBHOOK_SECRET` is a one-field change on the platform; say the
word and it ships before the witness leaves DEMO.

## Real money

NO GO. Not this page's call, not the bot side's, not the platform's — a
separate human review after the witness has run long enough (see the
platform's `docs/OPEN_ITEMS.md`, "METAL ANALYSIS"). There is no automatic
DEMO → REAL path anywhere.
