# Crypto Hunter — Binance data access (verified 2026-10-21)

**Scope.** Public SPOT market data only. No account, no API key, no trading, margin, futures, withdrawal or
convert endpoint is called or configured anywhere in `cryptohunter/`. A test walks the package for it
(`tests/test_crypto_hunter_5185.py::test_the_package_imports_nothing_that_trades_and_sends_no_order`).

## Where the facts come from

The official specification is the `binance/binance-spot-api-docs` repository (`rest-api.md`,
`web-socket-streams.md`, `filters.md`), the same text that `developers.binance.com` renders. It was read on
2026-10-21 from the repository (the rendered site and the API hosts are not reachable from the development
container's egress proxy, so **the live connection is verified on the box**, by
`python -m scripts.crypto_hunter_verify` — see §Verification).

## Hosts

| Purpose | Host | Note |
|---|---|---|
| Public market data (default) | `https://data-api.binance.vision` | Binance's named host "for APIs that only send public market data" |
| General REST (fallback) | `https://api.binance.com` | also `api-gcp`, `api1`–`api4` (faster, less stable) |
| WebSocket market data | `wss://data-stream.binance.vision` (or `wss://stream.binance.com:9443`) | 24-hour connection validity; ping every 20 s, pong within 1 min; 1024 streams per connection; 5 incoming messages/s |
| Bulk history archive | `https://data.binance.vision/data/spot/{daily,monthly}/klines/<SYMBOL>/<interval>/` | zip + `.CHECKSUM`; CSV columns = the kline array; **timestamps in microseconds from 2025-01-01** (milliseconds before) |

Settings: `BB_CRYPTOHUNTER_BINANCE_BASE_URL`, `_BINANCE_FALLBACK_URL`, `_BINANCE_WS_URL`.

## Endpoints used, weights, limits

Security type NONE (no key) for all of these. Every response carries `X-MBX-USED-WEIGHT-1M`.

| Endpoint | Weight | Used for |
|---|---|---|
| `GET /api/v3/ping` | 1 | connectivity |
| `GET /api/v3/time` | 1 | the exchange clock — the second clock witness (skew limit `freshness.clock_skew_limit_s`, default 5 s) |
| `GET /api/v3/exchangeInfo?permissions=SPOT` | 20 | symbol discovery: status, `isSpotTradingAllowed`, `PRICE_FILTER.tickSize`, `LOT_SIZE.stepSize`, `NOTIONAL.minNotional` |
| `GET /api/v3/ticker/24hr?symbols=[…]` | 2 (≤20 symbols) · 40 (21–100) · 80 (all) | 24h quote volume, last price, high/low, trade count |
| `GET /api/v3/ticker/bookTicker` | 2 (one) · 4 (many/all) | best bid/ask → live spread in bps |
| `GET /api/v3/depth?limit=100` | 5 (≤100) · 25 (≤500) · 50 (≤1000) · 250 (≤5000) | visible depth within ±0.5 % of mid, imbalance, book-walk slippage |
| `GET /api/v3/klines` | 2 (limit ≤ 1000) | 4h · 1h · 15m · 5m · 1d candles; array = `[openTime, open, high, low, close, volume, closeTime, quoteVolume, trades, takerBuyBase, takerBuyQuote, ignore]` |
| `GET /api/v3/aggTrades` | 4 | recent aggregate trades (`m` = buyer is maker ⇒ the aggressor was a seller) — available in the adapter, not used by a gate |

Hard limit: `REQUEST_WEIGHT` **6000 per minute per IP** (published in `exchangeInfo.rateLimits`). The adapter keeps
a soft budget (`BB_CRYPTOHUNTER_WEIGHT_BUDGET_PER_MIN`, default 3000) and sleeps to the next minute before
exceeding it. **429** ⇒ back off for `Retry-After` seconds (the adapter sleeps, then retries once); **418** ⇒ IP
ban (2 minutes to 3 days) ⇒ the adapter refuses every request locally until `Retry-After` elapses and the
loop records `BANNED`. Budget per 5-minute cycle at 60 pairs: ≈ 60 × 4 × 2 (klines, incremental) + 40
(tickers) + 4 (book tickers) + 5 per depth fetch ≈ 600 weight — a tenth of the limit.

## A listed symbol the `symbols` parameter refuses (found on the box, 2026-10-21)

`exchangeInfo` returned 3,696 symbols, among them spot pairs whose names are not ASCII (`币安人生USDT`, `牛来USDT`).
Binance's own `symbols` parameter accepts only `^\[("[A-Z0-9-_.]{1,20}",?)*\]$`, so a batched ticker request that
contains one of them is answered `400 -1100 Illegal characters found in parameter 'symbols'`. The adapter now checks
every entry against that pattern before a request exists, the universe excludes an offender with the reason, and a
batch the exchange still refuses is recorded and answered through the documented unbatched call (weight 80).
`crypto_hunter_verify --probe-symbols` bisects any future refusal to the smallest refused set.

## Timestamps and candle closure

All exchange times are milliseconds UTC. A kline's `closeTime` is `openTime + interval − 1 ms`; the adapter
stores `close_time = openTime + interval`. **The last element of a klines answer is the forming candle**; the
caller keeps only candles with `close_time ≤ now` (`candles.upsert_candles` counts the dropped forming one). The
loop scans 15 s after a 5m boundary so the exchange has finalised the candle. Every market object carries the
exchange's own stamp and the local receipt time; an age is always "exchange stamp vs box clock", and the box
clock is only trusted after `/api/v3/time` agrees with it.

## Terms and geography

- Binance's API terms (developers.binance.com, "API Terms of Use"): the API is not for price arbitrage,
  high-frequency trading or price exploitation; Binance may restrict or terminate an API connection at any time.
  Crypto Hunter requests ≈ 600 weight per 5 minutes of public data and never trades — well inside ordinary use.
- The `data.binance.vision` datasets are provided under separate "Binance Vision Terms of Use" (NEST EXCHANGE
  LIMITED, ADGM); the bulk archive is optional and not used by the live scanner.
- **Poland / EU.** Binance serves Polish users (Binance Poland is the regulated entity; 2025 announcements limited
  some *products* — futures, loans, stablecoin-yield — for Polish clients). Nothing found restricts **public spot
  market-data reads**, and no account is involved here. US IPs are blocked from the global API (binance.us is a
  different exchange with a different fee schedule). The box's actual access is proven only by the verify run; a
  403/451 from both hosts is recorded as `HTTP_ERROR` and the scan is INCOMPLETE — it is never silent.

## Fees used in the cost model

The cost model assumes the published standard spot rate, **0.10 % maker / 0.10 % taker (VIP 0, no BNB
discount)**, as `costs.maker_fee_bps` / `costs.taker_fee_bps` = 10. The user's actual tier and any BNB discount
are UNKNOWN and every card says so (`costs.fee_label`). Nothing is assumed zero: a missing fee key refuses the
configuration at load.

## WebSocket (optional, off by default)

`BB_CRYPTOHUNTER_WEBSOCKET_ENABLED=false`. REST is the source of truth. `candles.reconcile_ws_candle` defines the
reconciliation rule for a future WS accelerator: a WS-closed candle is UNCONFIRMED until REST serves the same
key; a mismatch is `WS_DISAGREE` and the REST candle is stored. The WS client itself is not shipped in 5.185
(the `websockets` dependency is not in the image).

## Verification (on the box)

    docker compose exec -T cryptohunter python -m scripts.crypto_hunter_verify

Rows: config · real market-data connection (ping + serverTime with both clocks) · two clock witnesses ·
ticker + book freshness (BTCUSDT/ETHUSDT, request time beside the exchange's stamp) · closed-candle freshness
(the newest CLOSED 5m open equals the expected one, the forming candle is counted and dropped) · order-book
snapshot · rate-limit headroom · service health · last scan status · market-data freshness (stored) ·
order-book freshness (stored) · latest signal time · last completed candle · configuration version.
`--scan` runs one cycle now; `--report-7d [--as-of YYYY-MM-DD]` prints the seven-day report.
