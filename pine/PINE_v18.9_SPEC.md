# BrotherSniperULTIMATE v18.9 — SPEC
**Date: 2026-07-28 · Base: v18.8 on Pine v6 (deployed, compiling, alerts recreated)**
**Rule unchanged: nothing ships that isn't a confirmed bug, a validated rule, or pure display truth.**

## ⚠️ IRON RULES
Backup first · every save = DELETE + RECREATE all alerts ("Any alert() function call") · filename + JSON contract unchanged, APPEND-only fields · single ingress brain.signalmesh.dev/webhook/v18 · nothing bypasses the council · judge nothing before ~100 trades · one organ per week.

## TOKEN BUDGET (new hard constraint)
v18.8 compiled at ~79,950 of 80,000. **Every addition needs a removal or a measured budget.**
Lesson learned during the v18.8 diet: Pine charges for OPERATIONS, not string length —
shared constants and hoisted expressions save tokens; helper functions barely do.

---

## SECTION A — REAL FIXES (external review 07-28, triaged)
**A1. Destructive table instantiation.** `f_drawSSPanel()` calls `table.new(...)` on every tick. Convert to a `var table` created once and populated per bar. Highest-value item on this list (runtime cost on every tick of every chart).

**A2. Lookahead leakage on ICT midnight open.** `request.security(..., "D", open, lookahead=barmerge.lookahead_on)` leaks future daily opens into historical bars. Harmless live (no future data exists in realtime) but corrupts any visual backtest. Switch to a non-repainting evaluation.

**A3. `extend=extend.both` → `extend.right`.** Level lines should project forward only; extending left clutters history with dead levels.

**A4. Symbol detection robustness.** Exact-match string checks (`syminfo.ticker == "XAUUSD"`) break across brokers — this account trades OANDA, BITSTAMP, TVC, PURPLETRADING, FOREXCOM, ACTIVTRADES, FX prefixes. Use uppercase + `str.contains()` on ticker/root.

**A5. `saActive` mid-bar latch — LOW priority, display only.** State latches on `ssFireB`/`ssFireS` before bar close, so the panel can show a trade state that never confirmed. The BOTS ARE SAFE: alerts use `alert.freq_once_per_bar_close`, so no unconfirmed signal ever reaches the brain. Fix by gating the latch on `barstate.isconfirmed` (same guard PULLBACK already uses).

## SECTION B — FALSE POSITIVES (do NOT chase)
- **"Incomplete script / syntax error at line 64"** — artifact of a truncated paste. The live script compiles clean in TradingView and has been journaling `pine_ver 18.8` for over a week.
- **"Missing inputs under G_OUTPUT"** — same artifact.

## SECTION C — BY DESIGN (not bugs)
- `FEATURE_SB_PENDING = false`, `FEATURE_BIAS_INFO = false`, `FEATURE_ASSET_PULSE = false`, `FEATURE_BREAKOUT = false` — unvalidated engines ship DARK on purpose. Each turns on only after beating the validated baseline out-of-sample. The last engine that skipped this rule (MT5 scanner) lost 60R and was retired.
- Volume as a score input rather than a hard gate — deliberate; the Truth Layer showed the score is anti-predictive, so adding confirmation gates would make signals LATER, which is the documented disease.

## SECTION D — HARNESS QUEUE (evidence before Pine, always)
Baseline to beat: **STRUCT levels, SL 1.5×ATR, session TP ladder** — validated three times (n≈640, out-of-sample PF 1.30–1.45).

| # | Experiment | Source | Gate |
|---|---|---|---|
| D1 | RSI(2) mean-reversion (RSI2 5/95, 1.5×ATR from SMA5, 200-SMA filter, Asia sweep, 2.0×ATR stop, exit mean/RSI70/20 bars) | external claim of 80% WR | must beat baseline out-of-sample; breakeven at ~0.75 R:R is 57% |
| D2 | USD-lag (DXY moves >0.5%/5 candles, gold hasn't reacted <0.3% → trade catch-up) | metals playbook | DXY_U6 confirmed on the account; quarterly contract roll needs handling |
| D3 | FIB-38 retracement as an additional level source | earlier shootout | promising (validate PF 1.82) but n=62 — rerun weekly, build at PF~1.5+ with n≥100 |
| D4 | Session + weekly VWAP as level sources (currently daily-only) | user + IB EDGE | display already shipped; gate wiring needs evidence |
| D5 | Volume-at-the-tap as a PULLBACK filter (is the level being defended?) | user | does it improve the 62% WR or just cut trade count? |
| D6 | Vol-regime-adaptive stops (1.2×ATR low vol / 1.8×ATR high vol vs flat 1.5) | volatility clustering | flat 1.5 is the incumbent and has won three times |
| D7 | Opening-range TYPE conditional break rates (narrow / average / wide days) | IB EDGE | ORG high/low already computed; needs the statistical layer |
| D8 | "Atypical Day" stand-down (range statistically abnormal → skip or half-size) | IB EDGE | cheapest high-value idea in the batch; test as a filter over the baseline |
| D9 | AMD trap requires close back inside the London range (sweep-and-reject vs real breakout) | review A-list | changes signal behaviour → harness, not a hotfix |
| D10 | Fade-to-50% of range, invalidation one full range beyond | IB EDGE | mean-reversion family; same test rig as D1 |
| D11 | Time-stop on open trades (N bars without working → exit) | RSI2 set | the machine has no time-stop anywhere today |
| D12 | Swing/day-trading variant (H1 bars, H4 trend, D1 bias, stops 2–3×ATR, 5–10 day resolution) | user | SEPARATE script, not a v18 addition — token ceiling + own timeframe/alerts |

## SECTION E — OPEN NON-PINE ITEMS
- Re-anchor the stuck-terminal detector in the dashboard bot_v18 tile (margin-unreachable ≥3 in 24h → red)
- Watch the four-source scoreboard: SMART_SCALP · PULLBACK · SESSION_CALL (judged) · SESSION (paper) — the table that decides whether the council adds or subtracts value
- `dist_ideal` accumulating per SMART_SCALP signal — the column that will decide whether the historian keeps its job
- Roadmap #25 Trade Coach (local Qwen3-8B post-trade autopsy, zero write access)

## DEPLOY CHECKLIST
1. Backup .pine → edit → compile clean (watch the token counter)
2. DELETE + RECREATE all alerts → same URL
3. Verify each type in the brain log + `payload_schema` in decisions.jsonl
4. Confirm v7 mirror delivery
5. Hands off — the soak grades it

*A-items are safe housekeeping. D-items are the future, and each one earns its place in the VALIDATE column or not at all. — end of spec*

---

## IMPLEMENTATION STATUS — 2026-07-30
Section A implemented in `BrotherSniperULTIMATE_v18_FINAL_v6.pine` (this directory):
- **A1 DONE** — all five panels var-once (SS panel, main dash, Structural Brain, Pivot, Manual Monitor).
- **A2 DONE** — NWOG + Midnight now captured from the chart's own 00:00 NY bar; two lookahead securities removed.
- **A3 DONE** — signal lines extend.right.
- **A4 AUDITED** — already compliant in the v6 twin; str.upper calls deduped to the hoisted `ticker_`.
- **A5 DONE** — saActive latch + signal lines gated on `barstate.isconfirmed`.
- Bonus confirmed bug: dead `showORG` input wired to the ORG drawing (levels still latch for PULLBACK).
- Token ledger and deploy ceremony: see `V18.9_RELEASE_NOTES.md`. Net compiled-token delta negative.
- Sections B/C untouched; no D-item entered Pine.
- Adversarial review round (13 agents, 6 lenses, refute-by-default verification) surfaced and fixed:
  `nyCloseY` mixed-pattern repaint (now reuses `dClose2` — 3rd security call freed), A5 residual in the
  SS status cell + dashboard BOT rows (confirmed-gated). A2 coverage on 2H/3H/4H charts documented as
  display truth; first-bar-of-day latch rejected (would show Sunday 17:00 open as "midnight" on FX feeds).
