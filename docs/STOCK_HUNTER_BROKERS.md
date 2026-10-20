# Interactive Brokers vs Alpaca — for a Poland-resident individual who wants to BUY and SELL US stocks himself, and feed SignalMesh Stock Hunter (investigated 2026-10-20)

One law first (CLAUDE.md Iron Rule 1, plan §2.4): **a broker is a place
Shyam trades by hand. Stock Hunter never places, routes or instructs an
order, on any broker, ever.** What a broker gives Stock Hunter is DATA:
a market-data API and, for IBKR, a scanner. The order side stays human.

Sources read on 2026-10-20 are listed at the end; prices are the last
ones published there and must be checked on the broker's own pages before
an account is opened. Nothing here is advice to open an account.

## The short answer

| | Interactive Brokers (IBKR Ireland for Poland) | Alpaca Securities (Alpaca Markets) |
|---|---|---|
| 1. Eligibility, Poland resident | **Yes.** Polish residents are served by Interactive Brokers Ireland Ltd (Central Bank of Ireland, EU passport). Polish-language onboarding exists. | **Probably, unverified.** Alpaca serves non-US residents in "supported jurisdictions"; its country page says to ask support. Forum reports name Germany, France, Sweden as enabled and the Czech Republic, Belgium as gaps. **Poland is not named anywhere I could find.** Ask support before relying on it. |
| 2. Opening and funding | ID + proof of address, 1–3 days. **No minimum deposit** for a cash account (margin: $2,000). Bank transfer in PLN, EUR or USD; IBKR converts (FX spread small, fixed minimum per conversion). | ID + tax residency, online. **No minimum for an individual account** ("as little as $1"). **Funding is USD only**, through a third-party rail (Rapyd) or an international USD wire; your bank converts PLN→USD at its own rate. ACH does not work with a non-US bank. |
| 3. Commissions and fees, US stocks | **IBKR Pro only** outside the US (Lite is US residents only). Fixed: $0.005/share, $1 minimum per order, max 1 % of trade value. Tiered: from $0.0035/share plus exchange and regulatory pass-throughs. No inactivity fee. Withdrawal: one free per month. | **$0 commission** on US stocks and ETFs. Regulatory fees passed through on sells (SEC fee, FINRA TAF ≤ $5.95/order). Wire withdrawal $25 domestic / $50 international; FX on non-USD payments. The Pattern Day Trader rule applies (4+ day trades in 5 days needs $25k equity). |
| 4. Real-time US market data | **US Securities Snapshot and Futures Value Bundle: $10/month** (non-professional), **waived in any month with ≥ $30 commissions**. Streaming top-of-book per exchange à la carte: NYSE (Network A) $1.50, Nasdaq (Network C) $1.50, Network B $1.50 per month; Nasdaq TotalView depth ~$15. Realistic total for a scanner: $10–15/month, or $0 if you trade enough. | **Basic plan: $0** — IEX real time (IEX-only volume) and the consolidated SIP tape with the last 15 minutes withheld (this is what Stock Hunter runs on today). **Algo Trader Plus: $99/month** — full SIP real time, 10,000 calls/min. |
| 5. Historical candles and live data through the API | Historical bars for every US stock, years back, any size — but under **pacing limits: max 60 historical requests per 10 minutes, no more than ~2,000 bars per request**, and 100 simultaneous real-time "market data lines" on the base subscription (more lines cost more). The API is the TWS/Gateway socket API (a running Java gateway) or the Client Portal Web API (REST, session-based). | REST, key in headers, 200 calls/min on Basic: multi-symbol bars (10,000 per page), 5+ years of history; the latest-trade snapshot is withheld on Basic, so the adapter builds snapshots from bars. Auth, clock and Telegram verified on the box; the data path is the 5.168 build, verified by its next run. |
| 6. Scanning a broad universe of US stocks | **Not through bars**: 60 requests per 10 minutes cannot refresh 1,500 symbols every 5 minutes. IBKR offers instead its **server-side market scanner** (`reqScannerSubscription`: top % gainers, most active, etc., up to 50 results per scan, pre-filtered by price and volume) — exactly the Finviz-style first cut — and then full bars for the ~50 survivors fit inside the pacing limit. A different architecture: the broker pre-filters, Stock Hunter validates. | **Yes, directly**: the whole admitted universe every 5 minutes in ~15 batched calls, as built. |
| 7. Fits the existing Stock Hunter without rebuilding the UI | **Yes, as one more provider adapter** (`stockhunter/provider/ibkr.py`): `tickers`, `market_status`, `aggregates` and a `snapshot_all` fed by the IBKR scanner results. The provider contract, the scanner, the alerts and every page stay as they are; the UI never changes. Cost of the adapter: the IB Gateway must run somewhere (a Windows or Linux process with a login session, 2FA, nightly restarts) — on the box as a container, or on the Windows VPS next to MT5. That operational piece is the real work, not the code. | **Already running** (5.168). |

## What this means for Shyam

- **To trade US stocks by hand from Poland with the least friction and
  the strongest regulation: IBKR Ireland.** EU-regulated, PLN deposits,
  no minimum, no monthly fee, $1 per order. Market data $10/month or free
  when trading. The account also gives the IBKR scanner, which is a good
  "first cut" for Stock Hunter without any cost.
- **Alpaca as a BROKER for a Polish resident is unverified** — Poland is
  not on any list I could read — and funding is USD-only through a
  payments rail. Alpaca as a FREE DATA SOURCE is proven and in use; no
  brokerage account is needed for that (the paper account is enough).
- **Both at once is reasonable:** Alpaca Basic (free) stays the scanner's
  data feed; IBKR is where the human trades. If Shyam wants IBKR's own
  real-time data in Stock Hunter later, that is an adapter, not a rebuild.
- **The price of real time** on either side is the only recurring cost
  worth paying attention to: $10/month at IBKR (waivable), $99/month at
  Alpaca. Nothing is bought without Shyam's word (his rule of 2026-10-20).

## What Stock Hunter will never do on either account

Place, modify or cancel an order; hold account credentials with trading
permission; or call any trading endpoint. The IBKR adapter, if built,
uses read-only market data and the scanner subscription only, and the
package test keeps forbidding order vocabulary.

## Sources (read 2026-10-20)

- IBKR for Poland: brokerchooser.com "Best International Online Brokers in Poland in 2026" (IBKR Ireland serves Polish investors); brokerchooser.com "Interactive Brokers Minimum Deposit" ($0 cash, $2,000 margin); brokerchooser.com "Interactive Brokers Account Opening" (documents, 1–3 days).
- IBKR fees: brokerchooser.com "Interactive Brokers Fees: Full Breakdown for 2026"; brokerage-review.com "IBKR Lite vs Pro in 2026" (Lite US-only; Pro fixed $0.005/share, $1 min, 1 % cap; tiered from $0.0035).
- IBKR market data: ibkb.interactivebrokers.com "Subscription considerations for U.S. market data (Non-Professionals)" ($10 bundle, waived at $30 commissions; Network A/C $1.50 each; snapshot $0.01).
- IBKR API limits: interactivebrokers.com TWS API docs "Pacing Violations" (60 requests per 10 minutes, identical requests within 15 s, 6 per 2 s same contract); NinjaTrader and MultiCharts forum threads (~2,000 bars per request, 5-minute lockout after a violation).
- Alpaca eligibility: alpaca.markets/support "Countries Alpaca is available" (contact support), "Is Alpaca available outside the US" (not every jurisdiction); alpaca.markets/learn "How to open a live trading account as a non-US resident" ($1 minimum, Rapyd, USD only, no ACH, PDT rule applies); forum thread "Alpaca as a non-US citizen" (EU countries enabled, gaps reported).
- Alpaca fees: brokerchooser.com "Alpaca Trading Commissions and Other Fees" ($0 stocks/ETFs; wires $25/$50); forum "Pricing and fees"; alpaca.markets/support "Funding wallets" (FX fee on non-USD).
- Alpaca data plans: docs.alpaca.markets "About Market Data API" (Basic free, IEX real time, SIP latest 15 minutes withheld, 200 calls/min; Algo Trader Plus $99, 10,000 calls/min); verified on the box 2026-10-20 21:06Z: `feed=delayed_sip` → 400 invalid feed; `feed=sip` clipped to now − 16 min is the 5.168 build and is verified by the next run of `scripts/stock_hunter_verify` on the box, not yet.
