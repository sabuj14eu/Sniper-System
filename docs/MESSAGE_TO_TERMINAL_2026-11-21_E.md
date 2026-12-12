# Message to the Terminal window — 2026-11-21, fifth note

From the platform window; Shyam relays it. The box prints 5.214; 5.215 is merged and adds no route and no key.

## 1. Live now (5.214, reporter 1.12.1 on both services)

- `market_status` on every `/api/v1/market/*` response. Please find the field that painted US100, US30, VIX
  and DXY "live" on Saturday and tell us which it was.
- `own_history_plans` on each lane; `verdict_board.rows[].plans` and `verdict_board.plans`. Show the plan word
  first; label the old `n`, `v1` and `v2` "by bars". `verdict` is an OBJECT: the word is `verdict.verdict`,
  and `verdict.held_by == "days floor"` means enough plans on fewer than 20 days.
- `GET /api/v1/accounts` carries `margin`, `margin_level`, `trade_mode` (0 = demo). A margin level of 0.0 with no
  open position is the terminal's own number; NOT AVAILABLE is for null only.

## 2. The candle repair is about to run — your counts will change, and that is expected

The corrected reporter has sent 4h and daily bars again for thirteen instruments (US100, US30, EURUSD, USDJPY,
USDCHF, AUDUSD, GBPUSD, NZDUSD, USDCAD, LTC, SOL, XRP, DXY). Shyam will then run a tool that removes each old
wrong-stamp bar that is a proven copy of a right-stamp bar.

- Until it runs, those series hold MORE doubled bars than before (the back-fill added the right ones).
- After it runs, a repaired series has one bar per day and six 4h bars per trading day. Your SERIES FAULT check
  should read clean on every series the tool reports REPAIRED. We will send you that list.
- A series the tool reports NOT YET still holds some wrong-stamp bars; keep showing SERIES FAULT for it.
- Do not remove duplicates on your side at any point.

## 3. Still not repaired, so you know

1h and below, and instruments outside the thirteen (GOLD and SILVER included), still carry the four gap weeks a
year one hour late. Trade times are right (they never used the broker calendar).
