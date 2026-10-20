# STOCK HUNTER — free market data (investigated 2026-10-20, built as 5.165)

Shyam's decision of 2026-10-20 evening: **no paid data subscription.**
Stock Hunter runs on free data, with the paid adapter kept as the
upgrade path (the provider is one setting; the scanner does not change).

## What was found

| Provider / tier | Cost | What the free tier gives | Verdict |
|---|---|---|---|
| **Alpaca Market Data, Basic plan** | $0 (a free paper account; no deposit) | REST 200 calls/min. Equities: IEX real time (`feed=iex`, IEX-only volume) **and the consolidated SIP tape with the last 15 minutes withheld (`feed=sip`, every request's `end` clipped to now − 16 min — there is NO `delayed_sip` feed value, the host answers `400 invalid feed`, learned 5.168)**; years of history; multi-symbol snapshots and bars (10,000 bars per page). | **CHOSEN.** DELAYED ≥15 min, consolidated volume — the same class of data a paid Starter tier sells. The verification's `feed audit` row proves the classification on every run (5.171). |
| Polygon / Massive, Basic (free) | $0 | 5 calls/min, end-of-day only | no intraday — unusable for a 5-minute scanner |
| Finnhub, free | $0 | ~60 calls/min; real-time US quotes; `/stock/candle` for US tickers reported as premium-only by users | 60/min cannot sweep a universe; candles unverified |
| Tiingo, free | $0 | IEX intraday; 500 requests/hour, 50 symbols/hour | symbol cap too small for a universe |
| Twelve Data, free | $0 | 800 credits/day, 8/min | too few calls |
| Alpha Vantage, free | $0 | 25 requests/day | too few calls |
| yfinance / scraping | $0 | unofficial, no contract, breaks silently | rejected (plan §3) |
| Databento | signup credit | pay-as-you-go afterwards | not a free tier |
| Massive Stocks Starter (paid) | ~$29/mo | consolidated, 15-min delayed, unlimited calls | the UPGRADE path; adapter already built |

Sources read on 2026-10-20: Alpaca's "About Market Data API" (Basic: free,
IEX real time, 15-min delayed SIP, 200 calls/min; historical bars limit
1–10000, `next_page_token`, `5Min`/`1Day`, `adjustment=split`), Alpaca's
snapshot tutorial (multi-symbol `/v2/stocks/snapshots`), an Alpaca forum
thread using `feed='delayed_sip'` and observing quotes ~15 minutes behind,
Alpaca's "Working with /assets" (fields: symbol, name, exchange, tradable,
status, attributes — **no ETF field**), third-party comparisons of free
tiers for Finnhub, Tiingo, Twelve Data, Alpha Vantage and Polygon.

## What the Alpaca adapter does and what it cannot

- **Feed** `sip` by default (`BB_STOCKHUNTER_ALPACA_FEED`). LEARNED ON THE
  BOX (5.168): there is no `delayed_sip` feed value — the data host answers
  `400 invalid feed` — the Basic plan enforces its delay by refusing SIP
  requests that reach into the last 15 minutes. The adapter therefore asks
  for `sip` with every request's `end` clipped to now − 16 min, and builds
  the snapshot from bars (today's partial daily bar for price/volume so
  far and yesterday's for the previous close; closed 5-minute bars for the
  witnesses' real timestamps) because the latest-trade endpoint is withheld.
  Every other symbol's freshness is measured from its OWN closed 5-minute
  bars when it survives the coarse filter, never from the snapshot. `iex`
  = real time, IEX-only volume, and the strip says "IEX only". A rejected
  feed or credential is recorded as AUTH / HTTP_ERROR and shown — nothing
  falls back silently.
- **Credentials** in `APCA-API-KEY-ID` / `APCA-API-SECRET-KEY` headers,
  never on a URL.
- **Rate limit** honoured: the adapter counts calls and sleeps before 190
  per minute. A scan cycle on ~1,500 admitted symbols costs about 15
  snapshot calls (100 symbols each) and 1–4 bar calls (200 symbols each,
  paged by 10,000 bars); the nightly history and profile backfill is
  batched the same way.
- **Clock witness**: Alpaca's `/v2/clock` knows open/closed only. It
  confirms "not regular" and the calendar names the extended tier; it
  still contradicts a calendar that claims REGULAR.
- **No ETF field**: a fund is recognised by its NAME (ETF, Trust, iShares,
  SPDR, Vanguard, ProShares, Direxion, Invesco, Leveraged, 2X/3X, …) and
  the universe row says "name suggests a fund (heuristic)". Some funds
  with plain names may slip through; the row shows the name, so a reader
  can tell.
- **No earnings calendar**: the catalyst column stays NOT AVAILABLE.
- **Daily bars** are stamped by Alpaca at 04:00 New York; the adapter
  re-keys them to the session open so the store has one key per day.

## What Shyam does (free)

1. Create an Alpaca account at alpaca.markets (paper trading; no money).
2. In the paper dashboard, generate an API key: you get a **key** and a
   **secret**.
3. On the box, run the key block in the CHANGELOG (5.165); it asks for
   both, hidden, and writes them itself.

No order is ever placed: Stock Hunter uses only the market-data host and
the read-only clock and assets endpoints; the trading endpoints are not
called, and the package test forbids any order vocabulary.
