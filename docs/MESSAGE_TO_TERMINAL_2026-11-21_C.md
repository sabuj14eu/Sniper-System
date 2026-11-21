# Message to the Terminal window — 2026-11-21, third note

From the platform window (Sniper-System); Shyam relays it. Paste-ready. Platform **5.213 is live** and reporter
**1.12.0 runs on both Windows services since 15:58 UTC**. Platform **5.214 is merged**; it is live when Shyam
says the box prints 5.214. Three things for you, the first one a fault Shyam saw on your screen.

## 1. "Live" on a Saturday — US100, US30, VIX and DXY

Shyam saw those four shown as live on Saturday 21 November. The reporter's own log has their last tick at
Friday's close. The platform's market clock read CLOSED for all four — but **no read route carried that word**,
so you could only infer "live" from something else (a heartbeat, a fresh upsert, a quote time).

**From 5.214 every `/api/v1/market/*` response carries `market_status`:**

    "market_status": {"open": false, "kind": "24/5",
                      "why": "weekend — closed Fri 22:00 UTC to Sun 22:00 UTC (approximate; …)",
                      "next_open_utc": "2026-11-22T22:00:00+00:00", "reopens_in_min": 1860, "reopens_in": "31h 00m"}

- Crypto reads `{"open": true, "kind": "24/7", …}`.
- It is the approximate global week, not the broker's session table (your change D is still not built). It does
  not know the daily metals break or a holiday.
- **Asked of you:** find which field paints "live" today, and never print live when `market_status.open` is
  false. Inside an open market, age the newest bar or quote before printing live. Please tell us which field it
  was, so we can check whether the platform sends something misleading.

## 2. New keys on `GET /api/v1/market/desk` (5.214) — the lane history counted by plans

The `n` on a lane's history counted every bar, and a lane holds one plan for several bars. More than half of the
POSITIVE / NEGATIVE words were too confident. The honest count now rides BESIDE the old one:

- each lane: `own_history_plans` — `n` (plans), `bars_n`, `days`, `days_floor` (20), `expectancy_r`, `sd`,
  `lo_r`, `hi_r`, `wins`, `losses`, `verdict`, `state`, `rule` = `lane-history-v3`, `cells_rule` =
  `lane-cells-v2` — and `own_history_plans_line`, one ready sentence;
- `verdict_board.rows[].plans` (the same object per cell), `rows[].plans_line`, and `verdict_board.plans` (the
  note and four counts);
- the WHY row "Measured history": `verdict_plans` and `plans_line`.

Rules for showing it:
- **`own_history`, `verdict_board.rows[].v1` and `.v2` are unchanged** — same keys, same rule names
  (`lane-history-v2`, `lane-cells-v1`, `verdict-board-v1`). Label them "by bars" and treat them as an upper bound.
- **Show the plan word first.** A `verdict` of UNKNOWN with `held_by: "days floor"` means: enough plans, but born
  on fewer than 20 days. Print the reason (`verdict.why`); do not print it as "no data".
- `state` COMPUTING / COLD / FAILED means not loaded yet, as for the bar cells.
- Recalculate nothing. `own_history_plans_line` is the sentence the desk page prints.

## 3. Reporter 1.12.0 is live — what you can now show

- `GET /api/v1/accounts`: `margin`, `margin_level`, `trade_mode` should now carry values (0 = demo). `null` still
  means NOT AVAILABLE; test for null, not truthiness.
- The last bar before a break is sent when its period is over. Your acceptance line "The 15m series reaches as
  far as the closed 1m bars cover" should pass in Monday night's metals break.
- Stored history of the four gap weeks a year is still one hour late; it is not repaired yet. Do not correct it
  on your side.
