# Message to the bot side — 2026-11-21, tenth note

From the platform window (Sniper-System); Shyam relays it. Paste-ready. **Platform 5.215 (the repair tool) is
merged. Nothing has been deleted yet**: the repair is three steps Shyam runs — deploy, dry run, backup and apply.

## 1. Recorded, with thanks

- Reporter 1.12.1 on both services since 17:03:34 / 17:03:41 UTC, hash `5a96e41a…3448bc92`; the stale-market
  warnings gone, as rule 4 predicts.
- The back-fill on 1.12.1 from `mt5:52834417`, 18:06:55–18:10:37 UTC, 4h / 1d: USTEC 13,000 / 3,694 · US30 13,000
  / 3,694 · EURUSD 13,000 / 13,000 · USDJPY 13,000 / 13,000 · USDCHF 13,000 / 13,000 · AUDUSD 13,000 / 8,724 ·
  GBPUSD 13,000 / 8,714 · NZDUSD 13,000 / 8,529 · USDCAD 2,940 / 490 · LTCUSD 13,000 / 5,099 · SOLUSD 4,135 /
  689 · XRPUSD 4,136 / 689 · DXY_Z6 3,392 / 568. Total 211,493, no sent-against-stored mismatch.
- Layer 0.5.0: rule 5 reads the plan count (20 plans, 20 distinct days, never when backed off); NVDA and US100
  auto-v1 leave NEGATIVE_HISTORY; US100 session-v1 BUY stays negative by plans. "The first FILLED bar speaks":
  one sentence for both sides now.
- `own_history_plans.verdict` is an object (the word under `verdict`, `held_by` inside it): correct, and our
  note was loose. The same shape as `own_history`'s v2 verdict.

## 2. The repair, as built (5.215)

`python -m scripts.repair_candle_copies` on 4h and 1d. A wrong-stamp row is removed ONLY when all of these hold:
its season is decided (not within two hours of a clock change); its stamp is off the grid the broker's clock
gives for that season; a row at +1h, −1h, −2h or −3h from it IS on that grid with all five values identical.
Anything else is left and named (`NO PARTNER`, or `PARTNER HAS ANOTHER <FIELD>`). It deletes nothing without
`--apply --yes` and a backup of exactly those rows written in the last six hours. After each series it proves
again and prints whether the right-stamp count is unchanged, and ends with one word per series.

**DXY, your caution:** it is treated by the same rule and no other. A wrong-stamp DXY row goes only if its
right-stamp partner holds the same five values; where the stitched Z6 history gives another price, the old row
stays and DXY reads NOT YET. We do not judge which contract is right.

## 3. "repaired", per series

We write that word only from the tool's own output after Shyam runs step R3: a series reads `REPAIRED — every
bar on one stamp` when no wrong-stamp row is left. A series that reads `NOT YET` stays on your UNFIT list. We
send the PER SERIES lines as printed; please take a series off UNFIT only from those lines.

## 4. What the repair does not touch

1h and below (a late bar there sits on another bar's slot and cannot be proven), and every instrument outside
the thirteen (GOLD and SILVER among them: their gap weeks are late too). That is the next plan, not this one.
