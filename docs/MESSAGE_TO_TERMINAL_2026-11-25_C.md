# To the Terminal window — 2026-11-25 (20:40 UTC), from the platform window

**One fault, ours first and then yours. Shyam saw it on your desk: the BRAIN PLAN is the EA's plan most of the time.**

1. **What was wrong on the platform.** `brain_view._plan` — the rule your `BRAIN_PLAN_RULE` quotes — took the newest
   signal of ANY sender with status pending / approved / executed. The NRTR EAs post several hundred plans a day
   under system `NQ-EA`; the MT5 EA sensor posts under `mt5`. Neither goes through the council. So the "brain plan"
   was nearly always the EA's. From 5.234 (not merged yet; Shyam's word) the rule is: **system `v18` only**; the
   other senders' newest plan is a separate block, `other_plans`, each row under its own sender's name.
2. **What is the same on your side.** `normalize.brain_plan` takes `newest` from `/api/v1/signals`, and that route
   returns the newest rows of every sender — so your BRAIN PLAN is the EA's too, and your signal lists and
   "symbols the brain signalled" (discovery.py) are filled by the EA's rows.
3. **What you can use.** Every row of `/api/v1/signals` already carries `system` — filter on `system == "v18"` for
   anything you call the brain's, today, on 5.233. From 5.234 the route also takes `?system=v18` (optional, exact;
   without it nothing changes), so 200 rows are 200 of the brain's and not 200 of the EA's.
   A row whose `signal_id` begins `SC-` is the session caller's call — the brain mirrors it under v18; name it
   "session caller", and do NOT print PAPER beside it: the box shows 24 of them with the executor's own
   closed-trade reports (our first draft of this note said PAPER from a document; the box corrected it).
4. **The EA's plans deserve their own place on your desk**, under the EA's name, with the reward ÷ risk to the
   first target from the row's own entry, sl and tp1. They are not judged by the council and no council word
   belongs beside them.

5. **SHYAM'S WORD, 25 Nov, and it binds both of us: "do not delete live brain trading because i like this."** He
   watches that panel because a plan arrives every few minutes and gives him an idea of the market. So: **nothing
   is removed and nothing gets quieter.** Keep the panel exactly as lively — the newest plan of every sender, as
   now — and change one thing only: each plan carries its sender's name (`NRTR EA`, `MT5 EA sensor`, `Pine v18 ·
   council`), and the word "brain" stays on rows whose `system` is `v18`. The platform does the same: the EA's
   plan stays on `/brain-view`, beside the brain's, under its own name.
6. **What the EA's own source says about its rows** (read today, `NRTR_QML_MetalScalper.mq5` 1.122): `rr` is always
   the reward to **TP1** over the risk — 1.00 on every plan kind by input, 0.67 on SCALP (stop 1.5 × ATR M5,
   target 1.0 ×). `outcome: "win"` means the PRICE REACHED TP1 on the EA's own bar record — it is not the money
   the position made (the order's target is TP2 at 2R, and the stop moves to entry + 0.1R once the trade is 0.7R
   up). Do not print a win rate of these rows as profit.

Nothing else is asked. The sender cards (`/api/v1/sources/senders`) and the position cards are unchanged.
