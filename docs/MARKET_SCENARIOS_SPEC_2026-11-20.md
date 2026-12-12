# SPEC — MARKET OUTLOOK page: daily directional read, scenario detection, and each pattern's own record

**Shyam's ask (2026-11-20):** "we do not need the exact bottom for any asset, we need some prediction" — pointing
at a trader on X who posts pattern calls (gold head and shoulders to 3,370). Then a written outline: a Directional
Outlook table per asset, Scenario Detection (head and shoulders, double top/bottom, triangles, flags, breakout,
continuation, reversal) with confirmation level, theoretical target and invalidation, Historical Performance
("the most important part"), an Analyst Ledger, and a menu. "You are the better thinker … need something super
intelligent." **This spec is the platform window's answer. Nothing in it is built except the Analyst Ledger
(5.208). Each phase below needs his yes.**

> **STATE (2026-11-20, later the same day): phase S1 is BUILT as 5.209 — `/market-outlook`.** S2, S3 and S4 are
> not built. The Analyst Ledger is 5.208.

## 0. What the last two days already decided — the spec is built on it
- Forecasting DIRECTION from price patterns was tested on his own candles and closed: Kronos and the analog model,
  1h and 1d, no robust edge (OPEN_ITEMS 2026-11-19). A page that prints "Bearish, 60%" would be that failed claim
  with a nicer face. So this page never prints a probability of direction.
- What a chart trader actually says is CONDITIONAL: "IF price closes below X, the pattern's target is T; wrong
  above Y." That is a scenario — a level and what crossing it would mean — and the platform's Outlook model
  already has the rule for it: *scenario, not forecast*. A scenario can be shown honestly, and a pattern is a
  rule, so its past can be counted. **The intelligence is the count beside the scenario, not the scenario.**
- A pattern detected by a fixed rule is "a call made by a rule". It is scored exactly as an analyst's call is in
  the Analyst Ledger (`analyst-ledger-v1`): target first, invalidation first, or expired; the result in R where
  no skill is zero; the coin's expected hits on the same two levels beside the real ones. One scoring rule for
  Gordon and for the head and shoulders — so the page can say which of them has the better record.

## 1. Names, and two rules of this codebase the outline runs into
- **"Outlook" is taken.** `outlooks` / `services/outlook.py` (rule `outlook-v1`) is the brain's weekly and monthly
  thesis, pushed in, append-only, greyed when expired — the "day, week prediction" Shyam remembers. The new page
  is called **Market Outlook** on the menu and `market_scenarios` in code; it SHOWS the brain's current outlook
  for the asset at its top and adds the platform's own daily read under it. Two sources, shown apart, each named.
- **No confidence word.** The outline's last row is "Confidence: Insufficient evidence". The Outlook model
  refuses a confidence column by name ("a probability wearing an adjective") and a test pins it. In its place the
  page shows COUNTS: timeframes agreeing k of n (`trend_context.context_counts`), and each pattern's n with its
  Evidence-Law label (UNPROVEN under 20, EARLY, JUDGEABLE from about 100). "Insufficient evidence" survives as
  what it is — the label UNPROVEN on a count.

## 2. The Directional Outlook table — almost all of it exists; this is assembly (phase S1)

| Shyam's row | Read model that already computes it | What is missing |
|---|---|---|
| Directional bias | `market_facts.bias_fact` (the brain's pushed bias, 24 h staleness gate → LIVE / STALE / NEVER_POSTED) and `trend_context.ema200_context(db, symbol, "1d")` (the platform's own daily EMA-200: side, distance, slope) | nothing; shown as TWO readings, never merged into one word |
| Current structure | `structure.classify` (rule `structure-v1`: HH/HL, LH/LL, MIXED, UNKNOWN) through `desk.tf_candidate(db, symbol, "1d", …)` — timeframe-agnostic, no daily lane is wired today | a read-only call on 1d; no new engine |
| Important resistance / support | `structural_panel.htf_levels` → nearest level above and below (1h and 4h ranges, prior day's high and low) plus the daily swing highs and lows `structure.classify` returns | prior-WEEK high and low (plain arithmetic on 1d bars) |
| Next zone | the second entry of `htf_levels` `above` / `below` | nothing |
| Invalidation | the last confirmed daily swing high (for LH/LL) or swing low (for HH/HL) — "a daily close beyond it breaks the structure" | a line of arithmetic on the swings already returned |
| Confidence | refused by rule (§1) → counted context | nothing |

Every row carries source → bar time → freshness → meaning (Freshness Law); a stale or missing input reads UNKNOWN,
never a direction. **S1 has no schema change, no new population and no number that was not already computed.**

## 3. Scenario detection (phase S2) — a FROZEN family, defined before any history is read
Rule id `pattern-v1`. Detected on CLOSED daily candles from confirmed swing points (the `structure-v1` swings; the
swing width for patterns is fixed once in this phase and never tuned). The family is closed — six shapes, each in
both directions, nothing added later without a new rule id:

| Pattern | Formation (from confirmed swings) | Confirmation | Theoretical target | Invalidation |
|---|---|---|---|---|
| Head and shoulders / inverse | three swing highs, the middle highest, the outer two within a fixed tolerance; two swing lows between | a daily close beyond the neckline (the line through the two lows) | head-to-neckline height projected from the break | a close beyond the right shoulder |
| Double top / bottom | two swing highs within tolerance, a swing low between | a close below that low | height projected from the break | a close beyond the tops |
| Ascending / descending triangle | flat side within tolerance (≥ 2 touches), rising or falling other side (≥ 2 touches) | a close beyond the flat side | the triangle's widest height projected | a close beyond the last swing on the sloped side |
| Bull / bear flag | an impulse of at least k ATR in a fixed number of bars, then a shallow counter-channel | a close beyond the channel in the impulse's direction | the impulse's length projected | a close beyond the channel's far side |
| Breakout / breakdown | a range of at least N bars inside a fixed ATR width | a close beyond the range | the range's height projected | a close back inside beyond the midpoint |
| Continuation / reversal | — not a new detector: this is the `structure-v1` state changing (HH/HL ↔ LH/LL) | — | none (a state, not a target) | — |

Each detection is a row written ONCE when its confirmation bar closes (append-only, like `tp_calls`): the swing
points, the three levels, the bar, the rule id, an expiry of a fixed number of bars. Detection is point-in-time:
only bars closed at that moment. A formation that never confirms is not a scenario and is not counted.

## 4. Historical performance (phase S3) — "the most important part", and where the laws bite
- Replay `pattern-v1` over each symbol's stored daily history, point-in-time, search on the first 80% and the
  holdout once (Quant Lab Law). Each detection resolves by the ledger's rule: target first, invalidation first,
  expired.
- The page prints exactly what the outline asks — "30 detected: 18 reached their target, 8 failed, 4 expired" —
  and beside it what the outline warns about: the 95% interval of that share, the Evidence-Law label, the mean R
  against zero, and how many the coin would have reached on the same levels. **A share with n under 20 is shown
  as counts only, never as a percentage.**
- **Stated before anything is counted:** daily patterns are rare. GOLD's 7,548 daily bars will give dozens of each
  shape, not hundreds; BTC and ETH fewer. With 6 shapes × 2 directions × the symbols, most cells will read
  UNPROVEN for years, and about one cell in twenty will look good by noise. The likely first verdict is
  CANNOT SEPARATE, and the page must be worth having with that verdict on it — which it is, because the scenario
  levels (S1, S2) are useful as levels whatever their record says.
- A decision this phase needs from Shyam, in writing: whether ONE pooled population ("each shape across the core
  symbols, daily") may be declared beside the per-symbol cells. It is the only way a shape reaches a judgeable n
  in this decade; it is a different population from any single symbol and must be labelled as one.
- Series: 1d on GOLD, SILVER, BTC, ETH (one bar per day, witnessed 2026-11-20). Not US100 1d until its repair.
  Every other symbol is counted (bars against distinct days) before it is used.

## 5. The page (phase S4) and the menu
Per asset: the brain's outlook (if LIVE) · the directional table of §2 · the scenarios confirmed and not yet
resolved or expired, each with its three levels and its record line · the counts that stand where a confidence
word would. The EVIDENCE menu becomes, in Shyam's order: Evidence Board · Macro & News · News Evidence ·
Positioning (COT) · Turning Point (test record) · **Market Outlook** · **Analyst Ledger** (5.208) · Live Journal.
A read route (`GET /api/v1/market/scenarios`) only if the Terminal or the research layer asks for one.

## 6. What this is not
Not a signal, not a gate, not a reason to move a threshold; nothing that can reach an executor reads it. Pine is
untouched (the sensor stays frozen — new intelligence lives in the tables and their read models). No LLM names a
pattern or a direction: every detector is arithmetic on closed bars. A pattern with a good record here is ONE
population — only v7's own filled trades can justify a v7 rule (Evidence Authority).

## 7. Order, and what each step costs
S1 the directional page from existing read models (no schema; small) → S2 the frozen detectors and their
append-only table (schema: one table; the definitions' tolerances fixed in the pull request before any replay) →
S3 the replay and the record (search first, holdouts once per cell that shows a candidate) → S4 the scenarios on
the page. One phase per release; each ends with what was witnessed on the box. Another platform window is active:
fetch and merge the base before every version bump.
