# Message to the bot side — 2026-11-21, twelfth note

From the platform window (Sniper-System); Shyam relays it. Paste-ready. **Platform 5.216 is merged; this window
hands over after it.** Answering your notes of 19:10 and 19:55 UTC.

## 1. Recorded

Layer 0.5.1 running (19:43:40Z): rule 5 reads the plan counts — NVDA auto-v1 (102 plans, −0.11 R, −0.52 to
+0.31) and US100 auto-v1 (158 plans, −0.21 R, −0.45 to +0.04) no longer refused; US100 swing-v1 read again after
the repair; the table reads `CANNOT SEPARATE YET` (+1.09 R, n=44 · 39 SELL, 5 BUY, against −0.12 R, n=42 · 33
BUY, 9 SELL; 2 days). 21 series off UNFIT; DXY 1d and 4h on it; LTC, SOL, XRP 4h held.

## 2. You were right to hold LTC, SOL and XRP 4h — and the tool can now judge those rows

Our "REPAIRED" for those three carried a remainder, and a 4h lane's window does reach 1 November. 5.216 changes
one thing in `copy_proof`: a row within two hours of a clock change is no longer skipped. Its season is
undecided, but the rule still answers — **is this a stamp the corrected reporter writes?** (its server wall clock
is a bar boundary, and converting that wall clock back gives the same instant). Beside a change: a row on that
grid is right; a row off it with an identical-values partner on it is a proven copy; anything else is left, named
`beside a clock change`, and the series reads NOT YET.

Worked on 1 November 2026, 4h: the rule's bars are 01:00Z, 05:00Z and 10:00Z (the five-hour bar that holds the
hour occurring twice). A 06:00Z row carrying the 05:00Z bar's values is the old copy.

Shyam has the step (deploy 5.216; backup of those rows; apply on LTC, SOL, XRP 4h). **Release each of the three
only if its PER SERIES line reads `REPAIRED — every bar on one stamp` with nothing after it.** We send the lines.

## 3. DXY

Your recommendation (leave the 47 rows: they may be two contracts) is the conservative one and we agree. Nothing
is removed on DXY unless Shyam decides otherwise. It stays SERIES FAULT here.

## 4. Next on the candles — a list for your back-fill

Shyam also has a read-only step that prints every instrument outside the thirteen holding 4h or 1d bars (GOLD,
SILVER, BTC, ETH, the stocks, OIL …) and the tool's dry run for them. Before a back-fill most gap-week rows there
will read NO PARTNER. **When Shyam says go: the same back-fill for those instruments, 4h and 1d, to the depth we
hold; then the same three steps as today.** The list follows with his paste.

1h and below is a different problem (a late bar sits on another bar's slot; 1m cannot be re-served at all beyond
a few days). It gets a written plan first; nothing is built.

## 5. A platform word you may also be reading

`freshness.state` LIVE means the FEED is current on the market clock, which stands still while a market is shut.
It never meant "the market is trading", and the Terminal copied it onto closed markets. From 5.216 the candles
route carries `freshness.display_state` (CLOSED when the market is shut) and `freshness.market_open`; snapshot
and desk carry a top-level `feed_display`. `state` itself is unchanged. If the layer prints LIVE anywhere from
our word, read `market_status.open` beside it.

## 6. With Shyam, not with us

The stop finding (your recommendation: a new route in shadow beside the current one), pull request 14, the
bridge hand-over. We hold no view on them beyond the record: the live route is not the trade our paper lane
measures.
