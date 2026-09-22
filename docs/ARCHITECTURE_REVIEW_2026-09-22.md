# READ-ONLY ARCHITECTURE REVIEW — one Trade Desk, many evidence sources, one executable plan
*Platform v5.74, 2026-09-22. Read from the code on the deploy branch; nothing changed by this document.*

The question: **how does one Trade Desk understand market data, validated
evidence, news, macro and external views together, while only the
validated production plan stays executable?** The answer below is what
exists, where it disagrees with itself, and the smallest set of changes
that gets to the brief's screen without a second engine, a vote, or an
LLM in the path.

## 1. Current architecture
Four processes, one direction of authority.
- **Pine** (TradingView) fires alerts → **brain** (Contabo, v18 council, Ed25519-signed dispatch) → **executor :8080** (MT5 52901228). nginx mirrors the alert to **v7** (mechanical arm) → **bridge :5001** (MT5 52834417).
- **This platform** receives read-only mirrors (`/webhooks/brain/*`: signal, decision, artifact, bridge-config, candles, bias, news, geonews, incident, scenario, outlook) and reporter heartbeats (`/api/v1/heartbeat/*`, trades, candles). It **never dispatches**: no route reaches an executor; tests pin it (`test_the_bias_card_can_never_contain_an_order`, `test_the_news_page_never_shows_an_executable_instruction`, `test_chart_bridge` import guard, `test_kog_cannot_reach_the_current_bias`).
- **One live coupling platform → bot:** v7's NEWS01 gate asks `GET /api/v1/news/state` on every alert (since 16 Sep). UNKNOWN blocks. Watched by `news_feed_age`.

## 2. Current data flow
Candles: MT5 reporters (1.8.0, one per terminal) → `/api/v1/candles` and `/webhooks/brain/candles` → `candles` (closed bars only, per-bar spread; two-witness clock law in the reporter). Live chart: `bridge.py` proxies the bot box's feed to the browser and imports no model, so a forming bar cannot be stored. Bias: brain push → `market_bias` (one mutable row per symbol, aged by `bias_freshness`). Decisions: mirror → `signals` (append-only raw_payload) + `decision_events` (identities for outcome/backfill/exec_update/decision_id). Trades: reporter → `trades`, joined by attribution-v1 (ticket or comment, never symbol). Calendar: brain hourly `push_news.py` → `economic_events`. Geopolitical + crypto headlines: `push_geonews.py` / `push_cryptonews.py` → `/webhooks/brain/geonews` → `geo_events` (one classifier, `geo_news.classify`, consulting `crypto_news` tables). External views: `external.store()` exists; **no ingest route or script exists yet** (5.63 "preparation only").

## 3. Current Trade Desk flow (`/desk`, `desk_view`)
`market_facts` builds ONE immutable fact pack per render (closed bar, ATR, structure per TF, bias with age, event window, evidence verdict, position, signal) → invariants check → the page renders: `_bias_card` (CURRENT BIAS + NEXT EVENT), `_crypto_news_card`, `_external_card` (KOG), `_news_facts` (summary, no headline text since 5.58), the fact pack, the NY session state machine, four lanes (Scalp / Intraday / Session / Swing, all PAPER RESEARCH), trend context, and the **production plan** from `planner.build_plan` — the only READY/WAIT/NO TRADE authority, which refuses on stale candles, a high-impact news window, an expired signal (>12h), or a **brain-direction vs MarketBias conflict**.

## 4. Current News flow
Two feeds, kept apart by design. **Calendar** (`economic_events`): read by `news_lens` (three questions), `news_state` (CLEAR/BLOCK/UNKNOWN for the bots, fail closed at 180 min), `freshness.news_status`, the Brief, `bias_card.next_event`, the macro scorecard and the dated macro call (`MACRO_PREDICTION.md`). **Headlines** (`geo_events`): `news_facts` breaks the chain into event_type · severity · asset_map · market_direction, each free to be UNKNOWN; `bias_card.current_bias` reads the summary and answers with ONE word — but only from `VALIDATED_DIRECTIONS`, which is **empty**, so the word is UNKNOWN for every symbol today, by construction.

## 5. Current market-data flow
Closed candles are the only price the platform asserts; `quote` is UNAVAILABLE everywhere (no bid/ask/tick is stored). Freshness is measured on the **market clock** (`market_reference_time`, weekend-aware) by `bar_clock`; `feed_diag` separates "this symbol behind" from "the feed behind". Structure: `scanner.structure_state` (swing 3) and `structure.classify` (one vocabulary) with `structure_ema` reconciliation. Read-only mirror for keys: `/api/v1/market/{candles,snapshot,desk}`, `/api/v1/outlook`.

## 6. Existing macro/event flow
`economic_events` carries expected/previous/actual when the feed does. `/macro` renders the scorecard (state per row, ±45d/9d window) and the forecast row; `MACRO_PREDICTION.md` defines the dated USD call and how it is scored; `event_reaction` records what price did around each event (the evidence base). `news_state` derives BLOCK windows (30/45 min).

## 7. Where KOG could safely enter
- `external_report` rows via a new **ingest route** (`POST /webhooks/brain/external` or an admin form), with `published_at` = the author's timestamp, `horizon`, `stated_bias`, `levels`, `source`, `symbol`; `external.freshness` already yields FRESH / AGING / STALE FOR INTRADAY / STRUCTURAL / EXPIRED **relative to the horizon** (INTRADAY 8/16/24 h … MONTHLY 168/720/2160 h).
- The desk's `_external_card` (exists) and an **evidence-alignment read model** (does not exist, §19) as one *labelled* source.
- The Evidence Lab as a hypothesis: a KOG scorecard (stated bias vs subsequent measured outcome, by horizon) — the only route by which it could ever earn weight.

## 8. Where KOG must NOT enter
`planner.build_plan`, `decision_snapshot.decision`, `bias_card.current_bias` (pinned by test), `market_bias`, the council mirror, `news_state` (the v7 gate), any lane's levels, the risk engine, MT5. **A KOG report never edits Entry/SL/TP and never changes VALID/INVALID/WAIT.**

## 9. Current bot execution path
Pine alert → brain webhook → council (6 agents; fail-soft bounded to 2/day, named on every row) → signed dispatch → executor → MT5 52901228; nginx mirror → v7 gates (grade, v4 veto, NEWS01 three-state reading its own fetch AND `/api/v1/news/state`) → bridge → MT5 52834417. Executor replies carry ticket and, since 16 Sep, exec levels at placement. Known defects (bot side): three 10016 refusals with no stops journaled on the error path; two OIL sizing_failed (no oil entry); an executor "submitted" reply that reused an existing position (v5.74 names it TICKET SHARED).

## 10. Current planner/council authority
The council decides; the planner renders a **confirmed brain plan** only (never invents an entry from price); the platform displays. The planner's own conflict input is `market_bias` (the brain's push), not the news-derived CURRENT BIAS.

## 11. Current UI components
`desk.html` + partials (`_bias_card`, `_crypto_news_card`, `_external_card`, `_news_facts`, `_fact_pack`, `_desk_macros`, `_session_call`), `/desk/legend` (rendered spec + audit), `/news`, `/external`, `/macro` (+ `_macro_scorecard`), `/desk/news-state`, `/evidence`, `/chart`, `/brain-view`, `/soak`, `/admin/engineering` (9 watchers), `/admin/soak-history`.

## 12. Duplicate / conflicting sources (the findings)
1. **Four things are called "bias".** `market_bias` (brain push; the planner's conflict input), `bias_card.current_bias` (news-validated; always UNKNOWN today), `trend_context` (EMA, context only), `structure` (HH/HL). The brief's "CURRENT BIAS = validated SignalMesh evidence" is not what the card shows: the card shows the NEWS-derived state. One word, four facts.
2. **Five readers of one calendar** with four vocabularies (`news_lens`, `news_state`, `freshness.news_status`, Brief, `bias_card.next_event`).
3. **Three session clocks**: `market_time.SESSIONS` (fixed UTC, ASIA from 21:00), `exchange_clock` (DST-aware exchanges), `session_window` (NY range).
4. **Two structure readers** (scanner swing-3 vs `structure.classify`), reconciled but both rendered.
5. **Two macro "calls"**: the dated USD call and the scorecard's direction rule (different rules, both deterministic; must never be read as one).

## 13. Existing APIs that can be reused
`/api/v1/market/*`, `/api/v1/outlook`, `/api/v1/news/state`, `/api/v1/news/facts`, `/api/v1/macro/scorecard`, `/chart/*.json` (session), `/webhooks/brain/geonews` (headline ingest pattern to copy for external views), `external.store/for_symbol/board`, `news_facts.summary`, `bias_card.current_bias/next_event`, `market_facts`, `build_decision_snapshot`.

## 14. Data freshness problems
The market clock has **no daily-break table** (22:00–22:20 UTC reads five symbols "stopped"); DXY carries a **basis gap** at the Z6 roll; OIL candles exist only since 15 Sep; US10Y is a futures PRICE, not the yield; the calendar is one hourly poster (180-min dependency for v7); KOG needs the AUTHOR's timestamp, never the ingest time.

## 15. Stale-data risks
`market_bias` is one mutable row (age is the only defence); an EXPIRED KOG report must be withheld (already: `test_expired_reports_are_withheld`); a geonews dedupe that over-matches deletes news silently (open item); a v7 gate reading a cached news state (bot side re-asks, by agreement).

## 16. Source-reliability problems
Crypto feeds 9 of 14 healthy; LINK has no working dedicated feed; SEC Litigation 404; Reuters/Polymarket/Kalshi have no route (tier 5 = sentiment only); ForexFactory weekly carries one week; KOG is a single publisher with no route yet and no track record on this platform.

## 17. Recommended data model (additions only, append-only)
`external_report` (exists) + `evidence_alignment` **computed, not stored** (a read model over existing facts), + `external_scorecard` rows (KOG stated bias × horizon × measured outcome from closed candles, write-once, like `event_reaction`). No new "bias" table.

## 18. Recommended UI model (top of `/desk`)
```
GOLD
🧭 CURRENT BIAS     BEARISH   [source: market_bias, 0.3h · validated evidence n=…]
🔎 EVIDENCE         structure BEARISH (1h/4h) · SignalMesh BEARISH (market_bias) ·
                    KOG BULLISH — 4H · 2.1d · STALE FOR INTRADAY · news HIGH/UNKNOWN ·
                    macro next: CPI in 3h
⚠️ ALIGNMENT        MIXED — KOG disagrees with validated market evidence
🎯 PRODUCTION PLAN  entry/SL/TP · VALID / WAIT / NO TRADE (planner) · the only executable plan
```
Rename the news-derived card to **NEWS DIRECTION** so "bias" is one word again.

## 19. Recommended deterministic evidence-combination rules
- Sources: structure (per lane TF), `market_bias` (fresh only), validated evidence (n≥20 directional, else INSUFFICIENT), news direction (validated only), KOG (FRESH/AGING, or STRUCTURAL for Swing only; horizon→lane: 15m→Scalp, 1H→Intraday, 4H→Session/Intraday, W→Swing).
- UNKNOWN never counts. **ALIGNED** = every counted directional source agrees and ≥2 count. **MIXED** = any two disagree, listed by name. **UNKNOWN** = fewer than 2 count. No weights, no votes, no majority, no LLM.
- Alignment **explains**; the planner **decides**. Nothing in alignment edits levels or status.

## 20. Tests required
Import-graph guards (alignment and external never import planner/decision/execution paths); "an EXPIRED or wrong-horizon KOG report cannot appear in a lane"; "MIXED names both disagreeing sources"; "UNKNOWN sources never flip ALIGNED"; legend registry entries for every new word; rendering test that the plan block is unchanged when KOG/news change.

## 21. Migration / deployment risks
One new table for the KOG scorecard (migration note + guard MATCH); a new route (build without cache); every restart is ~20 s of News UNKNOWN for v7; renaming the bias card's word touches the legend audit.

## 22. What Fable should implement (after approval, one organ each)
(1) `evidence_alignment` read model + card; (2) rename the news card to NEWS DIRECTION and bind CURRENT BIAS to the planner's own inputs; (3) KOG ingest route + provenance fields; (4) horizon→lane binding for KOG on the desk; (5) KOG scorecard recorder; (6) the calendar-reader consolidation (one vocabulary); (7) the daily-break table.

## 23. What Fable must NOT change
`planner.build_plan` semantics, `decision_snapshot.decision`, `market_bias` ingest, `news_state` (the v7 gate contract), the council mirror, any lane's level rules, the reporter/candle contract, MT5 authority, the Pine payload contract, any threshold as a side effect.
