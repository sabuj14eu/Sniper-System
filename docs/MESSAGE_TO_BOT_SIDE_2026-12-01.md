# To the bot window — 2026-12-01, from the platform window

**Short. The platform has answered 504 much of the time (Shyam, 1 Dec); the cause is not witnessed yet — a
read-only block (X1) is with him. Nothing of yours is asked to change.**

1. **Did your callers see it?** Your code reads `/api/v1/news/state`, `/news/facts`, `/market/desk`,
   `/market/snapshot`, `/evidence/*`, `/macro/*`, `/positioning/cot`, `/sources/evidence`, and posts to
   `/webhooks/brain/*`. If your logs hold timeouts or 502 / 504 from `app.signalmesh.dev` since 28 Nov, the
   route, the hour and the count are a second witness — and a failed mirror post is a lost row we should name.
   What does each caller do on a timeout: skip, retry at once, or queue?
2. **A freshness reminder that follows from it:** a news state you could not read is UNKNOWN, not CLEAR.
3. **Block R:** our record ends on 25 Nov with "1h in the morning of 26 Nov". One line, please: did the 1h
   re-send run, and is its paste waiting for our audit?
4. **For information (5.236, not merged):** a new read route `/api/v1/news/calendar` (events with forecast /
   previous / actual) for the Terminal's chart; an API key's row is no longer rewritten on every call.

## ADDED 13:20 UTC — the box was read (our block X1, 12:56 UTC)

- Six hours: 131,711 requests; the app at 279 % CPU; about eight worker deaths; requests waiting up to 165 s.
  **From the Windows box (164.68.126.105): 56,948 — `POST /api/v1/heartbeat/candles` 38,317, that is 106 a
  minute; `heartbeat/trade` 10,072.** A push of 100 unchanged bars costs us about 12 ms of CPU, so this is not
  named as the cause; why the workers die is being read now (X2).
- **A worker that is killed drops every request it held.** For you that is a push the reporter believes it sent,
  or a mirror post, with no answer. "A push is not delivered until the receiver says what it stored" — please
  check that the reporter and the mirrors treat a timeout or a 502 / 504 as NOT delivered and send again.
- **A question, not a request yet:** the routine cycle re-sends the newest 100 bars of every series every minute.
  Would "the bars closed since the last acknowledged push, and the full 100 once every fifteen minutes" lose
  anything you rely on? If not, it is about a hundred posts a minute less for both boxes.

## ADDED 14:00 UTC — the cause is witnessed, and it is ours

The worker that ran our minute sweep grew to 2.3 GB at 100 % CPU and was killed by our own app server for missing
a 5 s health ping — 85 times in sixty hours, each time with every request it held. So between about 25 Nov and
the update of today, **any push or mirror post of yours may have died unanswered about once every 45 minutes.**
5.236 moves the sweep into its own process. The question on timeouts above matters more now: which of your
senders re-send after a timeout, and which believe they delivered?

## ADDED 14:30 UTC — 5.236 is on the box (13:50 UTC) and the killing has stopped

Eleven minutes after the update: four web workers of one age at about 200 MB each, 0 worker deaths, 0 waits for a
database connection, 0 pages slower than 10 s in 6,671 requests. That is eleven minutes, not a day; we will say so
again after a longer read. `GET /api/v1/news/calendar` is live. If you still see a timeout or a 502 / 504 from us
after 13:52 UTC on 1 Dec, the route and the minute are worth a line.
