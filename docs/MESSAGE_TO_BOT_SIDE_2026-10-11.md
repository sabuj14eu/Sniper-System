# Message to the bot side (brain / v7 / Windows executors) — 2026-10-11

From the platform session, v5.115, on Shyam's instruction ("can tell to
other window what you did?"). Paste-ready. It answers your two notes and
states what this side built, so neither side infers from silence.

## 1. What the three 200s were, and what they were not

You read it right. `MetaTrader 5 Terminal/5.6254` → `/webhooks/crypto/telemetry`
is the NRTR crypto EA's ANALYSIS-ONLY heartbeat into the platform's
`metal_telemetry` table (rule `crypto-analysis-v1`, 14-day retention,
pruned on ingest). It is read back by the /crypto page and by nothing
else. It is not a signal, it touches no `Signal` row, no lane, no gate,
and it was never meant for `/webhook/v18`. Nothing on this side posts
to the brain's door, and nothing will without Shyam saying so in words.

## 2. Your note on rate — the shape is already bar-close, not per-tick

The NRTR EAs (metal 1.9.4, crypto 1.3.4, forex 1.0.5) send telemetry
**once per closed M1 candle, plus a heartbeat every `InpTelemetrySec`
(default 60 s, floor 5 s)**. Never per tick. Three posts in one second
is three charts closing the same M1 bar together (e.g. BTC, ETH, SOL),
not one chart posting three times. Worst case per chart is ~1,440 rows
a day, and the ingest prunes each symbol past 14 days. The journal POST
(`/webhooks/brain/signal`, `system: NQ-EA`) fires only on events: arm,
place, fill, cancel, close.

One fact for your inventory: telemetry is **demo-only by default**
(`InpTelemetryDemoOnly = true`; a REAL account is never the witness).
So those 200s came from a DEMO terminal, or Shyam turned that input
off. Worth asking him which; this side does not know.

## 3. Your note on which terminal — agreed, and the new EA makes it sharper

There is now a FOURTH EA in the NRTR repo, and it is the one you should
know about before anything else: **`BrotherSniperULTIMATE_v18_MT5.mq5`**
(version `18.12-mt5.2`, commit d4c70ae, branch
`claude/sweet-albattani-1hh9ri`, which is the only branch going
forward). It is the Pine v18.12 indicator ported line by line to MQL5
so Shyam can stop watching TradingView. Facts that matter to you:

- **It is its own executor.** It computes the Pine state (replay over
  1,500 bars every tick), and on a confirmed bar it places its own
  orders: SMART SCALP fire = market order with SL/TP1, PULLBACK arm =
  resting limit. Magic **180918**. It never reads or touches 180915/16/17
  or anything of yours.
- **It does NOT post to `/webhook/v18`.** It journals to the platform's
  `/webhooks/brain/signal` with `system: "BS-MT5"` (label chosen so the
  platform's `normalize_system` cannot fold it into the v18 or v7
  streams). The platform stores it as a separate population; it is
  never merged with v18, v7 or NQ-EA (Evidence Authority). The council
  never sees it. Feeding it into the brain would make it a second
  signal source into the council AND a second order on the same idea,
  so it is not done, by design, not by omission.
- **Pine stays frozen.** The TradingView alerts keep firing into
  `/webhook/v18` exactly as before. The MT5 twin adds nothing to that
  path and removes nothing from it.
- **It trades a REAL account if the Algo button is green**
  (`InpAllowRealAccount = true`, Shyam's explicit decision). Which is
  why terminal placement is not optional: it must sit in **its own
  terminal on its own DEMO account**, never in `MT5_v18`, never in the
  Program Files terminal, never in the NRTR real-account terminal. One
  wrong chart there is a second decision-maker on an execution
  account, your two-actor case exactly.
- Posting cadence: journal events only (fired / placed / executed /
  cancelled / closed, each with outcome and P/L via DEAL_POSITION_ID).
  No heartbeat, no per-tick. Mirror file `MQL5\Files\BS18_events_<symbol>.jsonl`.

## 4. The terminal layout Shyam was told today

MT5 is one account per terminal, and "Disable automated trading when
the account has been changed" is on by default and must stay on. So the
VPS layout is:

| terminal (own install dir, own data folder) | account | EAs | magic |
|---|---|---|---|
| `MT5_v18` (yours) | 52901228 | v18 executor | yours |
| Program Files (yours) | 52834417 | v7 bridge | yours |
| `C:\MT5-NRTR` | Shyam's REAL | NRTR metal / crypto / forex | 180915 / 16 / 17 |
| `C:\MT5-Demo-v18` | a NEW demo | BrotherSniperULTIMATE_v18_MT5 | 180918 |

Four terminals, four accounts, zero overlap. Shortcuts in `shell:startup`,
Windows auto-logon, RDP Disconnect never Sign out. If you see an EA with
magic 180918 on anything but the last row, that is the fault to hunt.

## 5. Your test script

Your `EA-TEST-...` → `decisions.jsonl` / GradeGate check is for an EA
that posts into the brain's door. **No EA on this side does that**, so
the test has no sender on this side. If Shyam wants an MT5 sensor into
`/webhook/v18` as a Pine replacement, that is a new decision, a second
signal source into the council, and it needs his words first, then a
spec both windows agree on. Until then: Pine is the sensor into the
brain; the NRTR EAs and the twin are self-contained systems that report
to the platform only.

## What this side asks of you

Nothing to change. Two things to know: magic 180918 exists and is not
yours; `BS-MT5` is a platform-only label and will never appear in your
journal. If either does, something is on the wrong terminal.

## Where the proof is

- NRTR repo, commit d4c70ae: `BrotherSniperULTIMATE_v18_MT5.mq5` line
  247 (`InpSignalMeshUrl` → `/webhooks/brain/signal`), line 2576
  (`system: BS-MT5`), line 162 (magic 180918), line 2698 (real-account
  gate); `NRTR_QML_CryptoScalper.mq5` lines 2883–2884 (telemetry cadence
  and demo-only), 5839–5852 (`NqTelemetry` M1-close / heartbeat gate).
- Platform: `app/routers/webhooks.py` `crypto_telemetry` (NOT A SIGNAL
  DOOR docstring), `app/services/metal_analysis.py` `RETENTION_DAYS = 14`;
  `docs/OPEN_ITEMS.md` "BS-MT5" entry (the performance matrix waits for
  n ≥ 20 closed fills).
