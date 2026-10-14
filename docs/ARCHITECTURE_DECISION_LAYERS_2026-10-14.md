# SignalMesh / BrotherSniper — three layers, one decision-maker (proposal + audit, 2026-10-14)

Shyam's architecture order of 2026-10-14, answered. What is BUILT is marked
built with its version; what is a PROPOSAL is marked so; what cannot be
produced from here is said, not papered over. Nothing in this document, in
v5.154 or in the v7 shadow PR changes live-trading behaviour (§8).

## 0. What I think (the honest summary first)

Agree with the whole direction, with three corrections of fact and one
decision you must make:

1. **"V7 intelligent brain including the six-agent AI council" is two
   processes, not one.** The council (LLM, brain-v2, Contabo) and v7 (rules,
   no LLM, bot box) are separate programs with separate executors. The
   locked V7_SELF_DEPENDENCE_PLAN (§5.7) says "no LLM in the decision path,
   ever" for real money, and on DEMO the council may only REMOVE an
   opportunity on ROUTE B. So Layer C below is **v7's deterministic
   decision engine**; the council's verdict is one more Layer-A SOURCE
   (recorded, never the authority). If you want the council to be the final
   decision-maker instead, that is a change to a locked law and needs your
   explicit word — I did not assume it.
2. **The Pine↔EA18 parity audit cannot be completed from these repos.**
   The EA's source is not in any of the four repositories (it lives in the
   external NRTR repo, branch `claude/modest-meitner-8ma5qm`), the live
   Pine is 18.13 while the repo holds 18.12, and TradingView exposes no
   per-bar values outside alert payloads. What CAN be audited now is what
   both sensors POSTED, bar by bar — built in v5.154 (`scripts/source_parity`).
   The full ladder (feed → bars → formulas) needs the two exports in §3.3.
3. **Your missing Pine alerts are most likely the plan, not Pine.** On the
   plan the repo documents, alerts expire after two months (the 2026-10-02
   outage: eight silent days, recreated to 2026-12-08) and the active-alert
   cap is 20. Nothing in Pine fails; the channel does. The fallback in §4
   makes that loss explicit and names what carries the evidence meanwhile.
4. **Decision for you:** whether v7 may ever read the shadow quality
   verdict as a gate. Today it is recorded only (§8). The Phase-4 exit gate
   (≥100 comparable shadow rounds, agreement measured) is the earliest
   point at which that question is even askable.

## 1. Architecture — every source and the v7 decision path (current, as built)

```
LAYER A — SOURCES (each keeps identity · version · timestamp · timeframe · evidence; nothing merged)
┌───────────────────┐ ┌──────────────────┐ ┌───────────────────┐ ┌────────────────────┐ ┌──────────────────────┐
│ Pine V18 (TV)     │ │ EA18 (MT5 53081172)│ │ NQ-EA (NRTR/QML) │ │ v18 council (LLM)  │ │ Macro / calendar /   │
│ BSv18 · 18.13     │ │ BS-MT5 · "18.12"   │ │ NQ-EA · ea_version│ │ decision_id 16hex  │ │ DXY / yields / news  │
│ alert() on close  │ │ posts per bar      │ │ journal per plan  │ │ veto chain, no vote│ │ FRED PIT, reactions  │
└───────┬───────────┘ └────────┬───────────┘ └─────────┬─────────┘ └─────────┬──────────┘ └──────────┬───────────┘
        │ brain mirror           │ /webhooks/brain/signal (verbatim raw_payload, APPEND-ONLY)         │ context only
        ▼                        ▼                     ▼                     ▼                       ▼
┌──────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ PLATFORM (observes, never trades) · signals · decision_events · candles (MT5 reporter, DST per bar) · macro  │
│  LAYER B — QUALITY EVALUATION (v5.154): setup-grade-v1 A+/A/B/REJECT/UNKNOWN per panel side · source-parity-v1│
│  Pine↔EA per bar (A–F classes) · evidence-sources-v1 (Pine RECEIVED/MISSING · EA18 · v7 · parity · PRIMARY)   │
│  · macro engine (PIT vintages, sealed holdout, walk-forward) · structural panels · session quick-look card     │
└───────────────────────────────────────────────────────┬──────────────────────────────────────────────────────┘
                                                        │ read-only feeds: /api/v1/news/state · /sources/* (GET only)
                                                        ▼
┌──────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ LAYER C — v7 DECISION ENGINE (bot box, no LLM) · routes A pine_mirror · B council_forward · C independent_bot │
│  source gate → dedup → type/grade/v4_rr → price/direction/SL → symbol/asset-bench → slot → margin → equity    │
│  guard → news (two witnesses) → EV → AI filter (rules) → SL engine → R:R → freshness → bridge :5001 (ISO-06)  │
│  + SHADOW (this order): trade-quality-v1 APPROVE/REJECT/WAIT/UNKNOWN beside each verdict, AGREE/DIFFER/CANNOT │
│  SAY vs v7 — recorded on every decision row, gates nothing                                                   │
└──────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
        ▲ Ed25519-signed dispatch (v18 executor :8080, 52901228) is the COUNCIL's path, not v7's
```

Facts the diagram rests on (from the survey of all four repos, 2026-10-14):
- Grades A+/A/B/C are assigned ONLY in Pine; neither bot recomputes them.
- v7 has no session gate, no spread gate (spread is telemetry only) and no
  trades-per-day cap; the equity guard's daily/weekly limits are 0.99 (off).
- Every source-gate and freshness refusal was tagged GATE-EQUITY-GUARD by
  a catch-all; `error` verdicts never reached the journal; the broker
  comment the record carried never matched the bridge's. Fixed in the v7
  shadow PR (recording only).
- v7 outcomes live in `learning/trades.jsonl`, never on the decision row
  (join on signal_id); the brain journal has no own decision_id and no
  model version.

## 2. V7 makes the final trade-quality decision — in shadow first (built: v7 PR)

`core/trade_quality.py` (trade-quality-v1) evaluates every payload v7 sees
and writes `quality` + `quality_agreement` on the decision record:

| condition | reads | FAIL → | UNKNOWN when |
|---|---|---|---|
| with structure | Pine `struct` / `trend` vs direction | REJECT | neither word present |
| entry reachable | Pine `entry_dist_atr` ≤ 3.0 | REJECT | absent |
| stop valid | 0.7–2.5 ATR | REJECT | **no ATR in price (Pine sends none)** |
| R:R ≥ 1 (gross) | result/payload `rr` | REJECT | absent |
| spread veto | Pine `v6_spread` (bool) | REJECT | absent; **spread in price unknown to v7** |
| outside a news window | Pine `news_window`, v7 `news_evidence.blocking` | WAIT | both absent |
| sensor grade/score | recorded, never a condition (anti-predictive on the journal) | — | — |

UNKNOWN is never converted; UNKNOWN beats FAIL (nothing is decided on
evidence that cannot be read). Agreement: AGREE / DIFFER / CANNOT SAY
(either side UNKNOWN). It is the Phase-4 shadow population. Two inputs are
owed by the sensors before "stop valid" and net R:R can leave UNKNOWN:
`atr` and `spread_points` on the MT5 sensor's post (the platform already
computes both from the bridge's candles; the EA has them natively).

Not built, on purpose: no gate reads `quality`, no flag, no live change (§8).

## 3. Pine V18 vs EA18 parity — method, what ran, what cannot run here

### 3.1 Built (v5.154): `source_parity` over the rows both sensors posted
Pairing: canonical symbol + timeframe + closed bar (Pine's bar open from
`SS-/PB-yyyyMMddHHmmss`; the EA's `bar_ts`, else the bar that had just
closed at `fired_at`; the EA's +3 h TimeCurrent skew is tried and logged as
class B). Compared: direction, family, entry, SL, TP1, TP2 (5 bp
tolerance), R:R, grade, score, version, feed symbol. Every mismatch is one
log line `{symbol, tf, bar, field, pine, mt5, class, why, versions, feeds}`.

| class | rule in code |
|---|---|
| A data/feed | feed prefixes differ (OANDA:XAUUSD vs broker XAUUSD) and a level differs — cannot be separated from C without OHLC |
| B timing | paired only through a bar shift / +3 h skew |
| C formula | same feed prefix, same version, a level differs > 5 bp |
| D configuration | version strings differ (live Pine 18.13; the EA reports "18.12") |
| E expected | a field one platform never emits (score, vetoes, event) |
| F unexplained | same feed, same version, direction/family/grade differ |

Verdict per symbol: VERIFIED (≥20 paired bars, no A/C/F) · UNVERIFIED ·
DIVERGENT · NOT COMPARABLE · NO DATA. Run on the box:
`docker compose exec -T app python -m scripts.source_parity --days=60`.
**The report for GOLD/SILVER/US100 is whatever that prints on the box; I
have not seen it and will not invent it.** From the survey, two class-D
lines are certain on every pair (version "18.13" vs "18.12") and class B
on every EA row until the EA stamps `TimeGMT()`.

### 3.2 The unexplained list (§9.3)
`scripts/source_parity` prints it (class A/C/F, oldest first). Until the
box runs it the list is UNKNOWN, not empty.

### 3.3 What a full-ladder audit needs (proposal — two exports)
1. **Pine side:** add ONE dark, off-by-default input `exportBars` to the
   indicator that, when on, fires an `alert()` per closed bar for the three
   symbols with `{bar_ts, o, h, l, c, atr14, atrSL, score_buy, score_sell,
   struct, htf_h1, htf_h4, htf_d, session, v1..v6}` — a telemetry alert,
   not a signal (`type:"BAR_EXPORT"`, ignored by both bots by the existing
   type filters). Costs three alerts of the 20. Frozen-sensor law respected:
   the file does not change its trading logic; the alert ceremony still
   applies once.
2. **EA side:** the same record per closed bar from the EA's own buffers
   (`OnTick` on `IsNewBar`), posted as `system:"BS-MT5", type:"BAR_EXPORT"`.
3. The platform pairs the two per `bar_ts`, diffs OHLC first (class A
   decided), then ATR (warm-up/period), then scores (C), then conditions
   (F). Add `scripts/source_parity --bars` once rows exist.
Also required from you: the TradingView chart symbol per asset (OANDA:XAUUSD
or ICMARKETS:XAUUSD?). If it is not the broker's feed, class A is
structural and only the EA sees the bars that fill.

## 4. Pine alert dependencies and the subscription-independent fallback

### 4.1 What depends on TradingView alerts (from the Pine source)
Only three `alert()` sites carry a payload: PULLBACK (buy/sell), SMART_SCALP
(buy/sell), MANUAL_GATE (off by default). Everything else in the script —
ATR, levels, HTF alignment, location gate, scores for the other side,
session stats, the active-signal panel's TP/SL outcome, AssetPulse — is
on-chart only and never leaves TradingView. **Every signal the system has
ever received from Pine came through those alerts.** No Pine computation
"runs independently in MT5/V7": v7 computes only ATR(14) from bridge
candles (when Pine sends none), an SL engine and an R:R check; the
independent engine (auto-live-v1) is its own candidate generator, not Pine.

### 4.2 Limits on the plan (why alerts go missing) — verify your tier
Alert caps and expiry by plan, from current public references: Essential
about 20 active alerts, expiring after 2 months; Plus about 100 (2-month
expiry per one source); Premium about 400, no expiry; Ultimate about 1,000.
Webhooks need any paid plan plus two-factor authentication. The repo's own
note says "alerts expire (two months on this plan)" — that matches
Essential. Three symbols × two scripts × two sides fit under 20 but every
Pine save deletes and recreates all of them, and expiry is silent.
Sources: [crosstrade.io plan guide](https://crosstrade.io/blog/tradingview-plan-for-webhook-alerts),
[tv-hub alert limits 2026](https://www.tv-hub.org/guide/tradingview-alerts-setup),
[supa.is plan comparison 2026](https://supa.is/article/tradingview-essential-vs-plus-vs-premium-which-plan-2026).

### 4.3 The fallback (built: evidence-sources-v1 on /v7 and /api/v1/sources/evidence)
Per symbol, five explicit words, never inferred from silence:
`pine_alert` RECEIVED/MISSING/SILENT/NEVER · `ea18` AVAILABLE/SILENT/NEVER ·
`v7_analysis` · `parity` · `primary` = PINE | "EA18 (labelled EA18, parity
<word>)" | V7 ANALYSIS | NONE. A missing Pine alert is said; an EA18 signal
is never relabelled Pine; parity VERIFIED needs ≥20 paired bars with no
A/C/F. The MT5 sensor already posts to the platform; the brain's door for
it (nginx allow + `BRAIN_TRUSTED_CIDRS`) is the bot side's, still owed.

### 4.4 Subscription-independent options, in order of cost
1. **Keep the current plan, fix the ceremony** (free): record the expiry
   with `scripts/pine_alerts.py` (the /v7 page counts down), renew on
   2026-12-01. Removes the silent-expiry failure; does not remove the
   dependency.
2. **EA18 as the operating sensor** (no TradingView): it is already
   posting; make it carry `signal_id = MT5-<SYM>-<tf>-<bar_ts>-<dir>`,
   `fired_at = TimeGMT()`, `bar_ts`, `pine_ver = mt5-sensor-<semver>`,
   `atr`, `spread_points` (ROUTE_API_CONTRACT §MT5). Then: parity audit for
   ≥20 paired bars per symbol while both run; a family goes to EA18-primary
   only when its verdict is VERIFIED, and the page says EA18 on every row.
   Cost: the NRTR repo work on the bot side; zero subscription.
3. **Platform-side reproduction in Python** of SMART_SCALP/PULLBACK from
   bridge candles (the panels already reproduce the pending box) —
   validated against recorded Pine outputs first, labelled
   `pine-repro-v<n>`; same parity rule before it may be primary.
4. **A higher TradingView plan** only if you want Pine to stay the
   operating sensor for more symbols; it does not remove expiry risk on
   Essential/Plus and does not fix parity. Not recommended before 2 is done.

## 5. Three layers, separated (built on the platform; shadow on v7)
Layer A reports (verbatim rows, per source). Layer B evaluates
(setup-grade-v1 on the platform; trade-quality-v1 in v7's shadow). Layer C
decides (v7 today, by its existing gates; the shadow verdict beside it). A
source disagreement is a condition with its own word ("sources not
contradictory" → UNKNOWN; "no source disagreement" → not an A), never an
automatic REJECT. Macro/news/DXY/yields are context: the macro engine's
agreement and event risk rows say "not a direction for any setup"; UNKNOWN
stays UNKNOWN (v5.152).

## 6. The grade vocabulary — formal, testable (built: `app/services/setup_grade.py`)
Order of evaluation: UNKNOWN → mandatory → A → A+.
- **UNKNOWN**: any mandatory condition unreadable (candles not LIVE,
  structure/news/spread/calendar unknown, account state unknown) or two
  fresh sensors naming opposite directions.
- **REJECT**: a mandatory FAIL on known evidence — against structure; entry
  beyond price or > 3 ATR away; stop outside 0.7–2.5 ATR; round-trip spread
  > 20 % of risk; net R:R to TP1 < 1.0; news HIGH; high-impact release
  inside 1 h; duplicate/opposite position; risk limits breached.
- **B**: every mandatory passes; at least one A condition does not.
- **A**: mandatory + session LONDON/NEW YORK/ASIA + volatility known and not
  EXTREME + net R:R to TP2 ≥ 1.8 + no fresh source disagrees + the setup's
  evidence cell n ≥ 20 with expectancy ≥ 0.
- **A+**: A + evidence cell n ≥ 100, expectancy > 0, Wilson low > 50 % +
  ≥ 2 independent fresh sources agree + spread ≤ 10 % of risk + entry
  within 1 ATR + no release inside 24 h.
Every result prints the thresholds, the condition table, sources
with/against/silent, missing evidence and the invalidation conditions.
Thresholds are versioned defaults; a change is `setup-grade-v2`, never an
edit, never fitted to the final holdout. Shown on /live under each side
verdict with spread-adjusted R to TP1/TP2.

## 7. The audit trail — what exists, what the v7 PR adds, what stays owed
Exists: platform `signals` (verbatim), `decision_events` (verbatim raw
payload: route, sensor_system, gate, news_evidence, decision_id), candles
keyed (symbol, tf, ts), macro predictions with model version / reference /
horizon / expiry / scoring rule (v5.152), sealed holdout (v5.152).
v7 PR adds on every decision row: `stage`, `quality`, `quality_agreement`,
true gate tags for source/freshness/type/symbol/executor refusals, and a
broker comment that matches the bridge. Still owed (bot side): outcome
fields on the decision row (today only in trades.jsonl, joinable on
signal_id), candle refs (`candidate_ts`/`bar_ts`) on route A/B rows, a
model/config version on brain journal rows, MAE/MFE on close rows. Routes
stay separate everywhere (ROUTE_API_CONTRACT §2.1); the macro-validation
laws are untouched.

## 8. Shadow-mode test plan and acceptance criteria
No live behaviour changes in v5.154 or the v7 PR. Acceptance, in order:
1. **Parity**: `scripts/source_parity --days=60` on the box prints ≥ 20
   paired bars per symbol; every A/C/F line has an owner and a class
   decided from the §3.3 exports; VERIFIED on a symbol before EA18 may be
   its primary. Until then the /v7 table must read UNVERIFIED/DIVERGENT.
2. **Evidence states**: on a day with Pine alerts expired, /v7 shows Pine
   MISSING and primary EA18 (labelled) — test `test_architecture_layers_5154`
   pins the words; the box check is the page itself.
3. **Shadow population**: ≥ 100 v7 decision rows carrying `quality` with
   `quality_agreement.word` ≠ CANNOT SAY per route, and the share of
   CANNOT SAY falling below 20 % once the sensor posts `atr` and
   `spread_points`. Read with
   `grep -c '"quality_agreement"' learning/decisions.jsonl` and the
   platform's route cells (never pooled).
4. **Grades**: the distribution of setup-grade-v1 words on /live over 30
   days, with n per word; no A+ may appear while every evidence cell is
   under n=100 (by construction — test pins it).
5. **Nothing moved**: `handle_signal` byte-identical (the PR's diff shows
   only the webhook recording condition); no flag, no env change; the bot's
   `/health` `source_gate` unchanged.
Fail any of 1–5 and the next step is a fix, not a widened gate.

## 9. Deliverables ledger
| # | asked | state |
|---|---|---|
| 1 | architecture diagram | §1, built from the survey |
| 2 | Pine vs EA18 parity report GOLD/SILVER/US100 | tool built (v5.154); numbers come from the box run — not yet seen |
| 3 | unexplained mismatches | printed by the tool (A/C/F); UNKNOWN until run |
| 4 | subscription-independent fallback | §4, evidence states built |
| 5 | formal grading rules | §6, `setup_grade.py`, tests |
| 6 | shadow-mode test plan | §8 |
| 7 | files, tests, deploy, risks | below |

**Files changed (platform v5.154):** `app/services/setup_grade.py` (new),
`app/services/source_parity.py` (new), `app/services/evidence_sources.py`
(new), `scripts/source_parity.py` (new), `app/services/session_cards.py`
(`current`), `app/services/structural_panel.py` (grades), `app/routers/intel.py`
(/live card, /v7 evidence), `app/routers/api_v1.py` (GET /sources/parity,
/sources/evidence), templates `live.html`, `_structural_panel.html`, `v7.html`,
`app/version.py`, docs. **Tests:** `tests/test_architecture_layers_5154.py` (6),
5153 adapted. **v7 PR (shadow):** `core/trade_quality.py` (new),
`core/v7_status.py` (gate tags, stage, quality, broker comment), `bot.py`
(recording condition only), tests `tests/test_trade_quality.py` (5),
`test_broker_comment.py`, `test_v7_status.py`.
**Deploy:** platform one line (CHANGELOG 5.154) then `scripts.source_parity`;
v7 by the bot side's ceremony (backup → py_compile → restart → verify the
newest journal line carries `quality` and `stage`) — **the broker-comment
change needs Shyam's approval first** (identity field; old rows keep the
old value and are not rewritten).
**Remaining risks:** parity unknown until the exports exist (§3.3); the
EA's version string is Pine's, so class D cannot yet separate "same
build" from "different build"; the shadow verdict reads UNKNOWN for stop
and spread until the sensor posts ATR and spread; the TradingView chart
feed may differ from the broker feed (class A by construction); Pine
18.13's source is not in the repo, so any reproduction validates against
recorded outputs only.
