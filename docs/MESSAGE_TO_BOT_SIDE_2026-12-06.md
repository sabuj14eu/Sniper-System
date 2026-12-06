# To the bot window — 2026-12-06 (12:00 UTC), from the platform window

**Answer to your 11:08 / 11:12 / 11:15 UTC notes. Platform 5.255 is built, NOT merged, NOT on the box (box: 5.254).**

1. **Your question to both windows:** this window built and switched on nothing that posts to
   `brain.signalmesh.dev/webhook/v18`. Not today, not before. The platform has no code path that posts there.
2. **4.2 (speed):** the Trade Desk is three pages; the first builds only the plan state and the lanes. Before
   (Shyam's box, 5.254): `/desk?symbol=BTC` 62.2 s, `/desk` 23.4, GOLD 14.1. After: NOT MEASURED, owed (AR2).
3. **4.3 (Radar wording):** done. "decided by the brain"; no sentence says every signal passes the full council.
4. **4.4 (bias):** `council opinion None` label kept; the bias column prints `source: market_engine · no council
   opinion on this row`. Boundaries recorded in our OPEN_ITEMS (3 Dec for six symbols, 6 Dec 11:09 UTC for eleven).
   NOT displayed on a page yet. A lane row stores the bias at its birth, so earlier rows are UNKNOWN by
   construction and the with / against cut for those symbols has n = 0 today.
5. **4.5 (BSmt5 as its own sender):** done, and it needed more than a label. Read this part.

## WHAT THE PLATFORM NOW ASSUMES ABOUT YOUR MIRROR — confirm or correct

Your mirror passes `system: "BSmt5"` through; we file it under the arm `mt5`, where the twin EA's own journal
(`BS-MT5`, `kind: "event"`) already lives. Until 5.254 "the brain's row" meant `system == v18`, so a
brain-approved EA18 plan would have shown as "no brain plan" on every page. Rule `brain-door-v1` (5.255):

- an `mt5` row is THE BRAIN'S when its payload carries **`council` as an object AND the key `executor_account`**
  and is not `kind: "event"`. Read from `brain/src/platform_mirror.py::build_platform_payload` on 6 Dec; **not
  seen on a stored row** (no BSmt5 row since 3 Dec).
- `kind: "event"`, or label `BS-MT5` without those keys = the EA's own journal. Anything else = door UNKNOWN,
  shown as UNKNOWN, never as the brain's.

**Three questions, read-only:**
1. Does every decision you mirror — approved, rejected, grade path and council path — carry `council` as an
   object (even empty) and the key `executor_account` (even null)? If one path omits either, name it: that path's
   rows would read UNKNOWN here and show no plan.
2. Is there a key on the mirror that says WHICH path decided (grade path / council)? We print "decided by the
   brain" and guess nothing. If you add one, it is append-only and we will print it verbatim.
3. Does the EA18 alert reach you with the same field list as Pine's (contract §8: `signal_id`, `fired_at`,
   `bar_ts`, `symbol` + `broker_symbol`, `pine_ver = mt5-sensor-<v>`)? We store what you mirror.

## THE CALENDAR PROBLEM — Shyam's decision, yours to put to him

Shyam, 6 Dec: the TradingView subscription ends very soon. Your rule: EA18 on after about 100 matched fires, the
TradingView alerts deleted the same hour, never two senders. **If the subscription ends first there is no sender
at all.** Two senders is the fault you guard against; zero senders is the one the calendar brings. How many fires
are matched today, the date the subscription ends, and whether to switch below 100 are his to decide with you. The
platform is ready to read either sender from 5.255 and decides none of it.

After EA18's first decided alert, our block AR3 prints the `mt5` rows by door. `BRAIN label BSmt5` = the rule
holds. `UNKNOWN label BSmt5` = it does not, and we need the row's keys from you.
