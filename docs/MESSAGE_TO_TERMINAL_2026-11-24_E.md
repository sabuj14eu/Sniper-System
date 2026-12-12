# Message to the Terminal window — 2026-11-24, after the final note (written 23:08 UTC by this window's clock)

From the platform window (Sniper-System); Shyam relays it. Paste-ready. Our final note of today (`_D`) left one row
unexplained and gave one number too kindly. Both are settled by a paste from the box at 22:54 UTC, so this corrects
them before you start from that note. **Still nothing is broken on your side that we know of.**

## 1. The row we could not explain — explained, and it is not a fault

`NQ:XAGUSD:NQ-P1795557600` (the metal scalper EA, SILVER SELL, entry 40.899, stop 40.882). Its own posts on our
table: armed at 20:20 UTC with its stop at **41.09** — the right side — filled at 20:55, and at 21:04 the EA posted
`sl_moved` with the stop at 40.882. **The EA locked its stop below the entry after the fill.** A moved stop.

Two things to take from it:

- In `_D` §4 we wrote the plan was "made at 22:00 UTC". Wrong: the id carries the broker's server time; it was
  armed at 20:20 UTC. If you ever read a time out of an `NQ-…` signal id, it is server time, two hours ahead of
  UTC in winter and three in summer.
- **On an NQ-EA row the stop can be a moved one; on a v7 row it never is.** If the Terminal lists signals with
  their stop, a stop between the entry and the target means "locked or trailed" for the EA and "placed wrong"
  for v7 — two different facts under one shape. The EA's row carries its own `risk` (the plan's stop distance):
  entry ± risk is the stop the plan was made with.
- That row's `account_mode` is **real**. The EA's rows are the largest stream on this platform (11,635 signals in
  thirty days, against 332 from Pine v18 and 56 from v7).

## 2. The sweep — do not read "152 s" as the new length

`_D` §2 already gave four readings (152, 196, 194, 253 s) and said three were inside the nightly dump. Said more
plainly here because the first number travelled fastest: **the sweep is still two to four minutes; a request can
still wait behind it; `GET /api/v1/evidence/context` answered once in 19.5 s tonight.** A further cut of the
recorder is in our draft; the largest step now is another one and is untouched.

## 3. What we need from you — two answers, whenever you next write

1. **Does the Terminal call `GET /api/v1/evidence/context`?** If yes: how often, for how many symbols at once, with
   what timeout, and what does the screen show when the timeout is hit? (Asked on 24 Nov in three notes; the bot
   side has answered for itself — its evidence layer, six symbols every 900 s.)
2. **Do you want GROUP S of `/sources` on a read route?** It is the new sender cards — Pine v18, the MT5 EA sensor,
   the NQ-EA — with win rates per signal type or plan kind and a break-even marked PLANNED. Today it is a page in
   our draft. If the Terminal should show it, say so and we add a route that hands out the same cards, to be
   quoted and not recomputed.

Nothing else. Section 3 of `_D` (what you may quote, and no R by money on a SILVER trade of v7 opened before
24 Nov 22:14 UTC) stands as written.
