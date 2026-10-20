# STOCK HUNTER API — `/api/v1/stocks/*` (v5.162)

Read-only. API-key authentication (`Authorization: Bearer bb_…`, the
READ scope; a key with no permissions at all is enough). Every route is
GET. There is no route that writes, and no route that reaches a scan, a
delivery, an executor or an account.

The FastAPI schema is at `/api/docs` outside production.

## The envelope

Every response starts with:

```json
{
  "rule": "stock_hunter-v1",
  "as_of": "2026-10-20T19:40:12+00:00",
  "data_source": "massive",
  "provider_delay_min": 15,
  "executable": false,
  "system": "stockhunter"
}
```

`provider_delay_min` is the provider's own word about how late its data
is (Starter: 15; a real-time tier: 0). Every `data_ts` in a response is
the END of the last closed bar the row was computed from; freshness is
`LIVE` when `now − data_ts ≤ delay + 5 + 3` minutes, `STALE` when older,
`UNKNOWN` when there is no bar. A STALE row never qualifies.

Pagination: `limit` (≤ 500, universe ≤ 3000) and `offset`; `total` is
the unpaged count.

## Routes

| Route | Returns |
|---|---|
| `GET /health` | `health`: overall `state` (LIVE / STALE / UNKNOWN / IDLE), the calendar witness, per-job heartbeats aged by the platform, provider events of the last 24 h, outbox counts by status, the latest run. A heartbeat read model: it never calls the service. |
| `GET /runs?limit=` | scan runs, newest first: status, tier, counts, witnesses, provider calls and errors, duration. |
| `GET /runs/{run_id}` | one run plus `status_counts` and `top_reject_reasons`. |
| `GET /candidates?run=latest&direction=&family=&status=&min_score=&min_rvol=&min_pct=&min_dollar=&min_rr=&tier=&confirmed_only=&q=&sort=&order=&limit=&offset=` | the ranked table of one run. `status` is a comma list of QUALIFIED, MISSED, CANDIDATE, DUPLICATE_SETUP, REJECTED, STALE_DATA. `sort` ∈ score, rvol, pct_change, dollar_volume, avg_dollar_volume, rr, symbol, data_ts, atr_5m, day_range_atr, price, status, family. |
| `GET /candidates/{run_id}/{symbol}/{family}` | the detail: full evidence (every family's conditions with values and thresholds), levels with the bars they came from, the 5m and daily bars for a chart. |
| `GET /signals?status=&since=&days=&direction=&family=&session_date=&q=&limit=&offset=` | qualified setups and their life. `status` ∈ ACTIVE, COMPLETED, INVALIDATED, EXPIRED. |
| `GET /signals/{signal_id}` | the signal, its evidence at qualification, its events (seq, kind, detail, bar), the caller's own alert rows, its outcome, chart bars. |
| `GET /signals/{signal_id}/outcomes` | MAE / MFE / first touch / horizons from closed bars, or `pending`. |
| `GET /alerts?status=&since=&limit=&offset=` | the caller's OWN delivery ledger (never another user's, never the operator's) and the caller's cap usage for the New York day. |
| `GET /universe?date=&admitted=yes|no&q=&limit=&offset=` | the day's list with the admission numbers and the reason per symbol; `summary.excluded_by` counts the reasons. |
| `GET /config` | the effective thresholds with `validated` flags and labels (`UNTESTED …` until a harness run id exists), and the universe rule. |
| `GET /performance?from=&to=` | per family × direction cells and per direction: n, win rate, profit factor, expectancy (R), max drawdown (R), net R, by kind; each with `evidence_label` (`LUCK — n<20` / `EARLY — judge at ~100` / `SAMPLE OK`). Page level: `validation: "UNVALIDATED RESEARCH …"`, `harness_run`, `holdout`. |

## A candidate row

```json
{
  "run_id": "scan-20261020-193512-a1b2c3", "symbol": "NVDA", "name": "NVIDIA Corp",
  "family": "BREAKOUT_RVOL", "direction": "BUY", "status": "QUALIFIED", "reject_reason": "",
  "session_tier": "REGULAR", "price": 182.4, "data_ts": "2026-10-20T19:20:00+00:00",
  "data_ts_et": "2026-10-20 15:20 ET", "freshness": "LIVE", "age_min": 15.0,
  "pct_change": 4.8, "rvol": 3.4, "rvol_basis": "20d-profile",
  "avg_dollar_volume": 1.9e9, "dollar_volume_today": 2.6e9,
  "atr_5m": 0.62, "atr_1d": 4.1, "day_range_atr": 1.6, "trend_1d": "BULL",
  "confirmed_1h": true, "confirmed_1d": true, "vwap": 180.1,
  "levels": {"entry": 182.55, "sl": 180.9, "tp1": 184.2, "tp2": 185.85, "rr": 2.0, "r": 1.65,
             "from_bars": {"trigger_bar_ts": "…", "atr_1d": 4.1, "daily_bars": 70, "structure_level": 181.2}},
  "score": 92.0, "score_label": "ORDERING ONLY",
  "signal_id": "SH-20261020-NVDA-BREAKOUT_RVOL-BUY-a1b2c3d4",
  "catalyst": "NOT AVAILABLE (provider tier)",
  "evidence": {"family": {"conditions": [{"name": "close above prior 20d high", "value": 182.4, "op": ">", "threshold": 181.95, "passed": true}, "…"]},
               "all_families": ["…"], "bars": {"today_n": 70, "source": "massive"}, "universe": {"…": "…"}}
}
```

## Statuses

Candidate: `QUALIFIED` (passed a family and the validator; alert
eligible in the regular session) · `MISSED` (passed, but the delayed
price has run past the chase guard) · `CANDIDATE` (passed the coarse
filter, failed a family — `reject_reason` names the condition) ·
`DUPLICATE_SETUP` (another family qualified the same symbol and
direction with a higher score) · `REJECTED` (data or level fault, the
sentence is in `reject_reason`) · `STALE_DATA` (last bar too old).

Signal: `ACTIVE` → (`TP1` event) → `COMPLETED` (TP2 or SL from closed
bars) · `INVALIDATED` (closed back through the trigger level) ·
`EXPIRED` (regular session ended). `result_r` is paper, before costs.

Alert: `PENDING` → `SENDING` → `SENT` | `FAILED` (after one send and
three retries) · `UNKNOWN` (crash between send and commit; never
resent) · `CAPPED` (the subscriber's daily cap held it; never sent).

## What this API will never say

A level that was not computed (it says `null`), a price newer than the
provider's delay, a STALE row as QUALIFIED, an alert as SENT without a
Telegram 200, a family as validated without a harness run id, or
anything executable.
