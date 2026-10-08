# 🥇 METAL ANALYSIS — the NRTR Gold/Silver EA as a DEMO data witness (v5.105)

**ANALYSIS ONLY — DEMO — NOT A TRADE SIGNAL.** This page exists so the NRTR
EA's Gold/Silver read can be *seen* inside SignalMesh and, later, analysed
against the platform's own evidence tables. It decides nothing.

```
MT5 DEMO (Windows box, second terminal, Algo Trading OFF)
   ↓
NRTR_QML_MetalScalper 1.6.0  — computes its panel, POSTs a snapshot of it
   ↓  POST /webhooks/metal/telemetry   (X-Brain-Secret)
metal_telemetry table          — verbatim, append-only, 14 days per metal
   ↓  services/metal_analysis  (rule metal-analysis-v1)
/metal                         — the page, every row OBSERVED EA STATE
   ↓
a human, reading
```

Never:

```
NRTR → SignalMesh → trade decision → MT5 execution
```

## The hard boundary (each line is a test in `tests/test_metal_analysis_5105.py`)

| The NRTR data must never… | enforced by |
|---|---|
| create / confirm / modify a trade signal | the door touches no `Signal`; `Signal` count unchanged across an ingest |
| create or modify a gate, enter lane / planner / council / slot / executor logic | no decider module imports `metal_analysis` or `MetalTelemetry`; readers are an explicit allow-list over the whole `app/` tree |
| change a threshold | the module's constants are an explicit list (staleness, skew, retention, size — display hygiene) |
| create SL/TP recommendations | plan rows carry `OBSERVED FROM DEMO EA`; nothing derives a level |
| be used as cross-asset inference / infer a macro relationship | the view takes `(row, symbol, now)` only; no identifier in its code names DXY / OIL / US10Y / war / macro / relationship / effect |
| turn a missing or stale snapshot into a reading | no row → UNKNOWN in every row; old → STALE; EA `fresh: false` → STALE with the EA's reason |
| change an existing lane verdict | the strongest BULLISH snapshot leaves CURRENT BIAS, the alignment sources and the lane chain identical, with opposite macro context on both sides |

## The snapshot (append-only contract; the platform stores it verbatim)

Top level: `system: NQ-EA`, `kind: telemetry`, `mode: ANALYSIS_ONLY`, `label`,
`source`, `ea_version`, `symbol` (broker), `metal` (GOLD / SILVER),
`account_mode` (demo / real), `magic`, `ts_server`, `ts_gmt`,
`server_offset_sec`, `heartbeat_sec`, `ready`, `fresh`, `data_reason`.

Sections: `candles` (state, closed M1/M5/M15 server stamps, `*_age_sec` on the
EA's clock, ATR1/5/15, bid, ask, spread) · `m15` (context, NRTR, EMA) · `m5`
(regime, structure, lookback, reasons, nearest levels) · `m1` (NRTR, trigger,
reasons, forecast + hit stats) · `observed` (banner verdict, near, final,
gate words, switches) · `scalp_row` · `radar` · `ny` · `plans[]` · `account` ·
`record`. See the EA repo README, "SignalMesh telemetry", for the full field
table. Unknown keys pass through; fields are added, never renamed.

## Freshness and clocks

- Age is measured on the **platform's** clock from `received_at`. FRESH ≤ 3
  heartbeats (floor 180 s), else STALE. No snapshot = UNKNOWN.
- The EA's own `fresh: false` wins: STALE with the EA's reason, even if the
  snapshot is seconds old.
- Two clock witnesses: `ts_gmt` (the PC's GMT) against the receipt time.
  Skew is *shown*, never corrected. Bar stamps are shown as the raw server
  stamps the EA sent, labelled "server", never converted. Candle ages arrive
  already computed on the EA's clock, so no cross-clock subtraction happens.
- A REAL-account snapshot is stored (truth is never dropped) and flagged red.

## Deploying the witness (Shyam, Windows box)

1. Second MT5 terminal, **DEMO** login. Never the real account, never the
   executors' terminals.
2. EA 1.6.0 compiled with F7 (0 errors). Charts: XAUUSD M1, XAGUSD M1.
3. Inputs: `InpTelemetryUrl = https://app.signalmesh.dev/webhooks/metal/telemetry`,
   `InpSignalMeshSecret = <brain webhook secret>`, `InpAllowRealAccount = false`,
   `InpTelemetryDemoOnly = true` (default). Allow the URL in
   Tools → Options → Expert Advisors → WebRequest.
4. Leave the Algo Trading button **OFF**: the EA computes and reports,
   sends nothing to the broker. (Turning it on makes the DEMO account trade
   the EA's plans — allowed on DEMO, and then the page's record rows fill.)
5. Proof: Experts log `NQ telemetry: snapshot accepted by SignalMesh
   (ANALYSIS ONLY)`; `/metal` → DATA: FRESH; `webhook_logs` rows with
   endpoint `/webhooks/metal/telemetry`.

## Real money

**NO GO**, and not this page's call. The record rows are the EA's own demo
history with the EA's own labels (`n<20 = luck`, `n<100 = early`); nothing
is validated on this platform's data or out of sample; a demo record is a
hypothesis generator (Evidence Authority). There is no automatic path from
DEMO to REAL. What a later human review would need: `n>=100` per engine per
metal on the EA's side AND agreement from the platform's own outcome tables
(two independent populations), read by a person. See `docs/OPEN_ITEMS.md`.


## 🪙 The crypto board (v5.107, rule `crypto-analysis-v1`)

The same witness pattern for `NRTR_QML_CryptoScalper` (the metal EA's derived
twin): `POST /webhooks/crypto/telemetry` → the same `metal_telemetry` table
under a canonical coin ticker (BTC, ETH, LTC, XRP, SOL …) → `services/crypto_analysis`
(= `metal_analysis.view` + a COIN PROFILE / BTC LEAD section) → `/crypto`, one
tab per coin. The metal and crypto namespaces never meet: each door refuses the
other's asset class (400), and a coin's snapshot says nothing about any other
coin — the EA's own BTC-lead reading is displayed as the EA's word and used by
nothing on the platform. Both boards carry the EA 1.7 **VOLATILITY REGIME /
SPIKE GUARD** rows (DEAD / NORMAL / EXPANSION / EXTREME, the spike read, and
whether the EA's banner is an EXIT WARNING); the platform repeats, never gates.
Tests: `tests/test_crypto_analysis_5107.py`.


## 💱 The forex board (v5.115, rule `forex-analysis-v1`)

The same witness pattern for `NRTR_QML_ForexScalper` (the metal engine with
a forex asset layer): `POST /webhooks/forex/telemetry` → the same
`metal_telemetry` table under the canonical six-letter pair (EURUSD, GBPJPY …)
→ `services/forex_analysis` (= `metal_analysis.view` + PAIR PROFILE + CURRENCY
STRENGTH) → `/forex`, one tab per pair (the seven USD majors always). The three
namespaces never meet: each door refuses the other two asset classes (400). The
EA's currency-strength and witness readings are displayed as the EA's words and
used by nothing on the platform. Tests: `tests/test_forex_analysis_5115.py`.

## The EA asset layer on every board (v5.115)

Metal 1.9.x, crypto 1.3.x and forex 1.0.x send the same layer, and the three
boards show it as eight sections — CLOCK · H4 / H1 CONTEXT + STRUCTURE (BOS /
CHoCH) · WITNESSES · MACRO VOTE · NEWS GUARD (MT5 calendar) · SESSION / WEEK ·
SMART EXIT · PORTFOLIO — every row the EA's own word, UNKNOWN on an older EA.
A witness the EA could not read is repeated as "votes nothing", a calendar that
answered nothing as UNKNOWN; the platform fills neither. Nothing in the layer is
a level, a gate or a threshold of the platform's: `_layer_sections` is display
only, inside the same import-graph boundary as the rest of the module.
