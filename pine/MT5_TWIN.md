# The MT5 twin of `BrotherSniperULTIMATE_v18_FINAL_v6.pine`

Shyam, 2026-10-10: "can you make this same for MT5 so I can stop looking at
TradingView … this will auto trade in demo account … also send alert for trade
to SignalMesh".

The port lives with the other MT5 files, in the repository that carries the
MQL5 toolchain (safety scan, surrogate compile, simulated terminal):

**`sabuj14eu/NRTR_BOSS_LearningPanel.mq5` → `BrotherSniperULTIMATE_v18_MT5.mq5`**
(branch `claude/sweet-albattani-1hh9ri`; README section "The Pine twin").

What it is: the Pine (v18.12) line by line in MQL5 — the five tables, the chart
structure, the DST-aware sessions / killzones / news windows, the confirmed
H1 / H4 / D1 engine, the DXY / yield / oil witnesses, the SMART SCALP fire
chain and the PULLBACK arm — plus execution on its own account (magic 180918):
a scalp fire = one market order, a pullback arm = one resting limit order.

What it is NOT, by design:
- not a second signal source for the council or the bots: it never posts to
  `/webhook/v18`; its journal goes to the platform's `/webhooks/brain/signal`
  mirror with `system: BS-MT5` (a label without "18" or "v7", so
  `normalize_system` never folds it into the v18 / v7 streams — Evidence
  Authority: two populations, never merged);
- not a change to the Pine: the sensor on TradingView stays frozen (the
  alert-ceremony rule); the twin is a second instrument reading the same
  rules, so its journal can be compared with the Pine's, never averaged.

The Pine stays here, untouched, as the reference the twin is read against.
