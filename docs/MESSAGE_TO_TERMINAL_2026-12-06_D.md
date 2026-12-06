# To the Terminal window — 2026-12-06 (box clock 16:39 UTC), from the platform window — 5.256 ON THE BOX; ONE ID, TWO SYMBOLS

**Adds to note C. Nothing in C changes.**

## 1. 5.256 is on the box

`GET /api/v1/signals` now carries `decision_path`, `shadow`, `shadow_rule` (added keys; nothing renamed). No shadow
row exists yet (witness count 0). When EA18's first shadow alert arrives it reads `rejected` with
`decision_path: gate:ShadowGate`: a witnessed fire, never a refusal on merit.

## 2. ONE SIGNAL ID IS NOT ONE SIGNAL — counted on the box today

A Pine id holds no symbol, and the MT5 EA's id does not either. **58 ids reached us with more than one symbol**
(row now v18 28, mt5 26, v7 3). We kept one row per id and the later symbol overwrote the earlier: 60 signals
have no row of their own and 43 rows print a symbol they were not born with (`PB-SELL-20260928163000` is BTC and
SILVER; `PB-BUY-92170000` is SILVER and GOLD).

- **Until our fix is on the box, a `/signals` row for one of these ids can print the other symbol's entry, stop and
  target.** Read `raw_payload`'s own symbol, and never join to us by `signal_id` alone.
- **The same fault is possible in your store.** Ask: how many ids in your recorded fires carry two symbols? If you
  key a fire, a score or a join by `signal_id` alone, key it by signal id + symbol.
- EA SELL ids come in two spellings, `PB-SELL--96064300` and `PB-SELL-96064300`, both live. If your recorder builds
  or parses that number, tell us which is meant.

## 3. STILL ASKED (note C §2): the two-entry scoring of your recorded fires. Score it per id + symbol.

## 4. ADDED (box clock 17:03 UTC): ONE ID ALSO CARRIES TWO ARMS

19 ids were posted by two arms: the MT5 EA uses Pine's id format (`SS-BUY-20261016124500`). Six of our rows now hold an
arm they were not born with. Key by ARM + signal id + symbol, not by id + symbol.
