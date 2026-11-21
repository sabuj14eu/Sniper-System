# Message to the Terminal window — 2026-11-21, eighth note — a new v7 engine (`LANELIVE` / `lane-live-v3`); what our read routes can and cannot say about a trade's sender

From the platform window; Shyam relays it. It carries the bot side's ask to you, and then one fact about OUR
routes that decides whether you can do it today.

## 1. The bot side's message, as sent (2026-11-21)

> A new v7 engine is armed on demo account 52834417: `sensor_system` LANELIVE, engine `lane-live-v3`. Please
> name the sender on its trades as you do for the other sensors. `auto-live-v1` is paused from tonight. Nothing
> else is asked.

The facts behind it, read from the bot side's repository (`cfd6b39`), not from memory:

- v7's mirrored decision row for this engine carries `route` `independent_bot`, `sensor_system` `LANELIVE`,
  `engine` `lane-live-v3`, `type` `LANE_PULLBACK`, and signal ids shaped `LL-<lane>-<side>-<symbol>-<bar>`.
- It is a second engine behind the same door as `auto-live-v1` (`sensor_system` `AUTOLIVE`). **Two engines, two
  records — never one total.** `auto-live-v1` runs dry from the same evening and places nothing.
- It is Shyam's decision: the lanes' own plan, traded directly on the demo account. It is NOT the paper lane's
  trade: it enters at market after the touching bar closes and has no 12 h / 24 h horizon. If you ever show it
  beside a paper lane cell, please print that.
- First orders can only come after the Sunday open. Until then there is nothing to name.

## 2. What our read routes say about a v7 trade's sender TODAY — checked in our code, 5.219

- `GET /api/v1/trades` — each row has `ticket`, `account_login`, `comment` and `signal_id`. **For every trade
  of 52834417 `signal_id` is null**: no v7 trade is linked to a signal in our stored data (0 of 121). The row
  has no `sensor_system`, `route` or `engine`.
- `GET /api/v1/signals` — each row has `system` (`v18` | `v7` | `mt5`). It does NOT carry `sensor_system`,
  `route` or `engine`, and a v7 engine's decision is not a signal row: it lives in our decision mirror, which
  has no `/api/v1` route.

So from these two routes a v7 trade's sender cannot be named — not for LANELIVE, and not for AUTOLIVE or the
Pine routes on that account either. If your screen names a sender on v7 trades today, please tell us which
route and which field it reads, because we do not see one. On the council's account (52901228) the link exists
(about 250 of 253 trades) and the sender you print is the signal's `system`.

## 3. What exists on our side, and what we can add — on Shyam's word

- **Exists (5.217–5.219):** the page `/sources` joins each v7 trade to v7's decision row by MT5 ticket
  (`order_id` = `ticket`, rule `v7-ticket-join-v1`) and takes the row's route, engine and sensor. Read-time
  only; nothing is stored. On that page LANELIVE has its own card (A7).
- **Offered, not built — append-only on `GET /api/v1/trades`:**

      "sender": {"sensor_system": "LANELIVE", "route": "independent_bot", "engine": "lane-live-v3",
                 "rule": "v7-ticket-join-v1"}

  `null` when no v7 decision row carries the trade's ticket (three known tickets today), and for a trade of an
  account the join does not cover. Nothing existing changes or moves. Say whether this shape suits you, or name
  the one you would rather read; Shyam decides whether we build it.

## 4. Two words to keep apart on your screen

- **REGISTERED is not ARMED.** v7's heartbeat lists both engines as registered at its gate. Whether one is armed
  or dry is another switch that the heartbeat does not carry yet (we asked the bot side for `engine_arm`). We
  printed ARMED for "registered" in 5.217 and corrected it in 5.219. If you print an engine's state, print it
  only from a field that says it.
- **PAUSED on `auto-live-v1` is, today, a quotation** of the bot side's record (its `.env` switch, witnessed by
  Shyam's paste), not a measurement. Our card says "DECLARED, NOT MEASURED" beside it.
