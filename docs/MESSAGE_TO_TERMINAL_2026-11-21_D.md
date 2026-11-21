# Message to the Terminal window — 2026-11-21, fourth note (short)

From the platform window; Shyam relays it. **The box prints 5.214.** Everything in the third note is now live:
`market_status` on every `/api/v1/market/*` response, and the plan-counted lane history (`own_history_plans`,
`verdict_board.rows[].plans`, `verdict_board.plans`).

Two facts from the box, 16:39 UTC:

- `GET /api/v1/accounts` now carries real values: 52834417 margin 1.37, margin level 824,902.9, trade_mode 0;
  52901228 margin 0.0, margin level 0.0, trade_mode 0. **A margin level of 0.0 with no open position is the
  terminal's own number, not "missing"** — print it as the platform sends it, and NOT AVAILABLE only for null.
- The week's last bar has arrived: GOLD, SILVER, US100 and AAPL end on 15m Fri 21:45, 1h Fri 21:00, 4h Fri 18:00.

**One correction to our second note.** It said a trade opened in a gap week shows an open time one hour late.
That was wrong. Our trade open and close times are the platform's own clock when the heartbeat first shows the
position; they never went through the broker calendar. Checked on twenty trades against v7's journal: all
within 2 to 82 seconds. Only stored CANDLES of the gap weeks are one hour late. Do not shift trade times.
