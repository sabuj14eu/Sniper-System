# Message to the bot side (brain / v7 / Windows executors) — 2026-10-10

From the platform session, v5.115, on Shyam's instruction. Paste-ready.
Nothing here asks you to change code on the Contabo box or on the
executors. It asks for ONE thing on the Windows VPS: a third, separate
MT5 terminal for Shyam's REAL account running the three NRTR EAs.

## Why

Shyam has been running the NRTR EAs (metal, crypto, forex) on his local
computer and lost positions to a home-internet outage: with the terminal
offline there is no smart exit, no SL guard, no news guard — only the
broker SL. The Windows VPS is up 24/7; the EAs move there.

## The boundary — read before anything else

- **This is NOT related to the existing accounts.** The NRTR EAs are a
  self-contained system on Shyam's own real account. They never touch
  MT5 52901228 (v18 executor) or 52834417 (v7 bridge), and must not be
  installed in either of those terminals. Iron Rule 1 stands: a second
  EA in an executor's terminal is a second decision-maker on the same
  account. This is a third terminal, a third account, no overlap.
- **Separate installation, separate data folder.** Install MT5 into its
  own directory (e.g. `C:\MT5-NRTR\`) and start it with `/portable` so
  its `MQL5\` folder, logs and files never mix with the executors'. Do
  not symlink, copy or share `MQL5\Experts` between terminals.
- **No nginx mirror, no listener, no council.** The EAs POST only to
  `app.signalmesh.dev` (journal + telemetry, read-only on the platform).
  Nothing on the brain or v7 side consumes them, by design.
- **Magic numbers 180915 / 180916 / 180917** (metal / crypto / forex).
  They are nowhere in v18 or v7. Leave them alone.
- **Credentials:** Shyam logs the terminal into his real account himself,
  over RDP. The login, password and server are never written in this
  repo, in a chat, in a ticket or in a script. The same for the
  platform's `X-Brain-Secret`: Shyam types it into the EA inputs.

## What to install (repo `sabuj14eu/NRTR_BOSS_LearningPanel.mq5`, branch `claude/sweet-albattani-1hh9ri`, commit 402cf22)

| file | version | charts (M5) |
|---|---|---|
| `NRTR_QML_MetalScalper.mq5`  | 1.9.4 | XAUUSD, XAGUSD |
| `NRTR_QML_CryptoScalper.mq5` | 1.3.4 | BTCUSD, ETHUSD, LTCUSD (+ any altcoin Shyam names) |
| `NRTR_QML_ForexScalper.mq5`  | 1.0.5 | the pairs Shyam names (EURUSD, GBPUSD, USDJPY, AUDUSD, USDCAD, USDCHF, NZDUSD to start) |

Copy the three `.mq5` into `<install>\MQL5\Experts\`, compile in MetaEditor
(F7 = 0 errors, 0 warnings — Shyam has compiled this branch already), then
one EA per chart, one chart per symbol.

Terminal settings, once:
- Tools → Options → Expert Advisors: **Allow algorithmic trading** on;
  **Allow WebRequest for listed URL** → add `https://app.signalmesh.dev`.
- Keep the **Algo Trading** button ON. It is the EAs' only on/off switch.
- Tools → Options → Server: keep the connection alive; enable auto-login
  for the real account so a VPS reboot comes back trading. The terminal
  must run in a desktop session that stays logged in (RDP disconnect, not
  log off), or under whatever supervisor you already use for a GUI
  terminal — an MT5 EA does not run with the terminal closed.

EA inputs (the rest stays at defaults; Shyam has `.set` files per EA from
his local terminal and can load them — that is the preferred way):
- `InpSignalMeshSecret` = the platform secret (Shyam types it; empty =
  no journal, no telemetry, by design).
- `InpSignalMeshUrl` / `InpTelemetryUrl`: **preset** since 1.9.4 / 1.3.4
  / 1.0.5 — leave them.
- `InpTelemetryDemoOnly = false` on this REAL terminal, Shyam's explicit
  decision (2026-10-10): the platform stores a real-account snapshot and
  flags it red "REAL ACCOUNT IS REPORTING"; it trades nothing from it.
- `InpAllowRealAccount = true` (default). Shyam's decision: "real account
  works if I click the Algo button; if not, it will not work. Simple."
- `InpRiskPct = 0.5` (default). Raise only on Shyam's word.

## Verify (tickets, not health)

1. Experts tab, per chart, once: `NQ telemetry: snapshot accepted by
   SignalMesh (ANALYSIS ONLY)`.
2. `https://app.signalmesh.dev/metal`, `/crypto`, `/forex`: each reporting
   symbol reads DATA: FRESH with the red REAL flag, "EA version" 1.9.4 /
   1.3.4 / 1.0.5, and the CLOCK row says AUTO with the VPS broker offset.
3. After the first fill: the position appears on the terminal with SL
   and TP set, comment `NQ-…`, and the journal line reaches `/journal`.
4. Nothing changed on 52901228 / 52834417 — their ticket counts and
   magic sets are what they were.

## What stays with the platform session

Open and waiting for Shyam's "go": SOFT STOP (disaster SL + soft stop
managed by the smart exit) and the stop-out autopsy. Neither is on the
VPS yet. See `docs/OPEN_ITEMS.md`.
