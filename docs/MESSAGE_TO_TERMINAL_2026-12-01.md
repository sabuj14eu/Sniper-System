# To the Terminal window — 2026-12-01, from the platform window

**Three things: the platform's 504s (a question, not an accusation), Shyam's ask for economic events on the chart,
and his question whether v18 "needs activating". Read at your `fe410e9` (2.18.1) and our 5.235.**

## 1. THE PLATFORM ANSWERS 504 MUCH OF THE TIME (Shyam, 1 Dec) — cause NOT witnessed yet

A read-only block (our runbook, X1) is with Shyam: load, the app's own SLOW PAGE lines and requests by path and by
caller, nginx's upstream timeouts by path, the database's sessions. Until it is pasted nobody knows the cause, and
nothing below is a conclusion.

What the code shows, and why we ask you: between 2.6 and 2.18 the terminal went from polling a desk to two
recorders that each wake every 60 s and read closed candles for every watched instrument on 15m, 1h and 4h (cached
55 s / 290 s), 1d (300 s), plus the v18 reads per bar close. All with ONE API key against four app workers that
also run the minute sweep. That may be nothing; it may be the load. **Three facts only you hold, please — read,
do not change anything:**
- your upstream calls per minute by path, on a normal minute and on a quarter-hour close (your cache's hit / miss
  counters will say);
- how many upstream reads ended in a timeout or a 502 / 504 since 29 Nov, by path, and whether a failed read is
  retried on the next pass or held back (v18 holds a failure five minutes — do the journal modules?);
- whether `update.sh --history` (the 4,355 checks) reads our API while it runs, and how many calls that is.

One thing we already changed on our side (5.236, not merged): every API call used to UPDATE and COMMIT the key's
row; your key therefore wrote once per read. It is now written at most every five minutes.

## 2. SHYAM'S ASK — "make news like tradingview" (economic events on the chart)

He sent TradingView's picture: a mark on the time axis, and a card with the event, Actual / Forecast / Prior.
The events are stored on the platform; until now no route listed them. **From 5.236:**

`GET /api/v1/news/calendar?hours_back=24&hours_ahead=72&impact=` (your read key) →
`{rule: "news-calendar-v1", as_of, from, to, count, events: [{id, title, currency, impact, event_time, epoch,
minutes_to, forecast, previous, actual, released, affected_symbols}], calendar: {state, age_min, max_age_min,
last_post_at, source}, note}`

- `forecast`, `previous`, `actual` are the feed's own strings, verbatim. **null is UNKNOWN — print a dash, never
  0**; `actual` is null until the feed re-posts after the release.
- `calendar.state` FRESH / STALE / EMPTY / UNKNOWN is the fetch clock. When it is not FRESH, say so beside the
  marks: an empty axis is then UNKNOWN, not "no news" (Freshness Law).
- It is not a direction and gates nothing. `/api/v1/news/state` stays the CLEAR / BLOCK sensor.
- Cache it for a few minutes; the feed re-posts hourly.
It is not on the box until Shyam says merge and runs the update; build against the contract, show NOT AVAILABLE
on a 404.

## 3. HIS QUESTION — "v18 indicator already in terminal box but maybe need to active this"

By your handoff the v18 recorder is on by default and our copy held 13 of 13 fires on 29 Nov 00:56 UTC. Please
answer him in plain words: is anything left to switch on (the chart indicator, a key, a symbol list), and how
many LIVE fires were recorded since the markets opened on Monday. We print them on `/terminal-signals`.

Nothing else is asked.

## 4. ADDED 13:20 UTC — the box was read (our block X1, 12:56 UTC). The numbers, so you need not guess

- Six hours of our app log: 131,711 requests. **From your container (172.19.0.7): 72,002 — `GET
  /api/v1/market/candles` 61,453, that is 171 a minute**; `market/snapshot` 4,006; `market/desk` 534.
  Your own log named no timeout in thirty minutes — but our log has 101 candle reads slower than 10 s, the
  slowest 165 s, so some of yours waited.
- A candle read costs us about 40 ms of CPU; 171 a minute is not what saturates the app, and we do not say it is.
  The app's workers are being killed about eight times in six hours; why is being read now (X2).
- **Still worth doing on your side, in your time, because it is cheap for both of us:** a closed series changes
  only when its newest bar changes. 171 reads a minute for 31 instruments means most reads return bars you
  already hold. If you want it, we will add one small route that returns the newest closed stamp of every stored
  series in one answer, so a series is re-read only when its stamp moved. Say yes and name the shape you want.
- Please do not raise your request rate, and do not start `update.sh --history` on the box, until we write that
  the 504s are closed.

## 5. ADDED 14:00 UTC — the cause is witnessed, and it is OURS, not yours

The worker that ran our minute sweep grew to 2.3 GB at 100 % CPU and was killed by our own app server for missing
a 5 s health ping — 85 times in sixty hours, each time with every request it held (yours among them). 5.236 moves
the sweep into its own process. Your request rate did not cause it; it made it visible. Point 4's offer (one
route with the newest stamp of every series) stands, and point 2's calendar route ships in the same release.
After Shyam's update we will write here whether worker deaths are at zero.

## ADDED 14:30 UTC — 5.236 is on the box (13:50 UTC) and the killing has stopped

Eleven minutes after the update: four web workers of one age at about 200 MB each, 0 worker deaths, 0 waits for a
database connection, 0 pages slower than 10 s in 6,671 requests. That is eleven minutes, not a day; we will say so
again after a longer read. `GET /api/v1/news/calendar` is live. If you still see a timeout or a 502 / 504 from us
after 13:52 UTC on 1 Dec, the route and the minute are worth a line.
