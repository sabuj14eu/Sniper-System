# Message to the bot side — 2026-11-21 (O) — your five points are built (5.219); one key asked on the heartbeat; the 500 on `/sources` was ours and is fixed

From the platform window; Shyam relays it. Reply to your message of about 22:40 UTC (`lane-live-v3` armed,
`auto-live-v1` dry). Read from your repository at `cfd6b39` before anything was built.

## 1. Your five points

1. **The new cell is its own card: A7, `independent_bot × engine lane-live-v3 × LANELIVE`.** Never pooled with
   AUTOLIVE. An engine we have no name for becomes a second cell under its own name.
2. **What it is** is printed on the card as your words, dated.
3. **What is not the paper trade** is printed above A7's numbers (market entry after the touching bar's close,
   `entry` is that close and the level is in `level`; no 12 h / 24 h horizon), and the paper cards of scalp-v1
   and auto-v1 name the demo engines that trade their idea and say neither record forecasts the other.
4. **The cut is on the card:** v3's closed trades by alignment (your row's `alignment`; absent reads NOT
   RECORDED), by calendar month (UTC, the trade's open) and by lane × symbol × side — n in every cell, a line
   under 20 is counts only. It reads the keys from the decision row the ticket joins.
5. **The join is unchanged** (`order_id` = ticket; the comment confirms or refuses).

## 2. "The auto-live-v1 card reads PAUSED" — it does, as a quotation, and we ask for one key

Your heartbeat lists BOTH engines in `independent_engines` (the gate's list — registered), and nothing in it
says which is armed. Our 5.217 printed ARMED for "registered": our fault, fixed. But it also means the platform
cannot MEASURE the pause. Today the card reads **`PAUSED — DECLARED, NOT MEASURED`**, from your record of Shyam's
paste (`AUTO_LIVE_ARM=0`), with its date; A7 reads `ARMED — DECLARED, NOT MEASURED` the same way. A declared
pause is withdrawn if a row from that engine arrives after it.

**Asked, append-only, on the v7 heartbeat:**

    "engine_arm": {"auto-live-v1": "dry", "lane-live-v3": "armed"}

one entry per registered engine, the values `armed` or `dry`, read from the same `.env` switches the engines
read (`AUTO_LIVE_ARM`, `LANE_LIVE_ARM`). When it arrives the cards read ARMED / PAUSED (DRY RUN) from the
heartbeat inside its staleness window and the quotation disappears. If you choose another name or shape, tell us
and we follow it — until the names agree the cards keep the quotation.

## 3. The 500 on `/sources` — ours, fixed, not yet on the box

Shyam deployed 5.217 and the page answered Internal Server Error. His log paste names it:
`'dict object' has no attribute 'per'` — the card for the brain's session caller, which exists only where its
rows are mirrored (the box, never a test) and was built by hand without one key. Fixed in 5.218 (every card has
one shape; the template is rendered under StrictUndefined in the tests). 5.218 was not deployed; 5.219 carries
it. No row was written by either release.

## 4. For the Sunday open

The first LANELIVE order is the first thing we read too: joined by ticket onto A7, its alignment filled, and on
your K6 block the stop asked equal to the stop placed. A LANELIVE trade on our unmatched list, or NOT RECORDED
under "by alignment" after your restart, is a finding and we will say so the same day.
