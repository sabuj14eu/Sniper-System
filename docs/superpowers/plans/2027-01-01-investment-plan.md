# Investment Plan (crypto, stocks, MetaTrader) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One page, `/investment`, where a user takes an asset from one of three stored daily sources, chooses a
holding time, sees the data grade and what history did over that time, builds a sized buying plan from his own
numbers, saves it append-only and has it judged later on closed daily bars.

**Architecture:** A new package `investplan/` of pure functions over a list of `Bar` (no database, no network,
no hunter import). One file, `investplan/adapters.py`, is the only place that reads tables (`ch_candles`,
`sh_bars`, `candles`). Two new tables (`ip_plans`, `ip_plan_revisions`). One router, one template.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy 2, Jinja2, pytest. No new dependency.

**Spec:** `docs/superpowers/specs/2027-01-01-investment-plan-design.md`

**Execution:** Native (this session), by Shyam's word "approved for you all no need to ask". One fresh reviewer
on the whole branch at the end.

## Global Constraints

- Closed daily bars only. No read of any signal, candidate or lane table. No order path. No LLM. No HTTP call
  in `investplan/` (the fetch tool lives in `scripts/`).
- `investplan/{rules,quality,history,plan,judge}.py` import only the standard library and each other.
- Every limit is a key of `investplan.rules.RULES`; `RULES_HASH` is stored on every saved revision.
- Words never printed by this page: "top", "bottom", "buy now", "sell now", "edge".
- Labels: n < 20 `LUCK`, 20 to 99 `EARLY`, ≥ 100 `JUDGEABLE`. Grades: `GOOD`, `THIN`, `NOT USABLE`.
- Release 5.321 moves five lines together (`docs/START_HERE.md` §3.9) plus the CHANGELOG migration note.
- Full `pytest -q` (one process, `rm -f .env test_brotherbot.db` first) before the release commit.

## Review Focus

1. A series with fewer than 2 bars, or all bars the same price: every function returns a dict with a reason,
   never an exception and never a division by zero.
2. A holding time longer than the stored history: the table prints n = 0 and LUCK, the plan is still computable.
3. Typed numbers that are not numbers, negative, or a wrong-below price above the last close: the page shows
   the sentence and saves nothing.
4. A saved plan whose asset later has no fresh bars: the judgement says NOT KNOWN SINCE <day>, never OPEN as
   if fine.
5. A second user asking for the first user's plan id: 404 on read and on review.

---

### Task 1: rules and the bar type

**Files:** Create `investplan/__init__.py`, `investplan/rules.py`; Test `tests/test_investplan_rules_5321.py`

**Interfaces — Produces:**
- `Bar(day: date, closed_at: datetime, open, high, low, close: float, money: float | None)` frozen dataclass.
- `RULES: dict`, `RULES_VERSION = "ip-v1"`, `RULES_HASH: str` (first 12 hex of sha256 of the sorted JSON).
- `HOLD_PRESETS = {"1w": 7, "1m": 30, "3m": 90, "6m": 180, "1y": 365}`, `hold_days(preset: str, custom: str) -> int | None` (custom 5..730).
- `label(n: int) -> str`; `MARKETS = ("CRYPTO", "STOCK", "MT5")`.
- RULES keys and values: `min_days_good 1095`, `min_days_thin 365`, `gap_recent_days 400`, `gap_good_pct 0.5`,
  `gap_unusable_pct 5.0`, `crypto_max_age_h 48`, `mt5_max_age_h 100`, `stock_max_sessions_behind 1`,
  `mt5_gap_days 4`, `liq_floor {"CRYPTO": 50_000_000, "STOCK": 20_000_000}`, `liq_good_mult 10`, `liq_bars 30`,
  `jump_down -0.45`, `jump_up 0.80`, `jump_markets ["STOCK", "MT5"]`, `dd_buckets [-0.10, -0.25, -0.50]`,
  `sma_days 200`, `bootstrap_n 2000`, `bootstrap_seed 5321`, `luck_n 20`, `judge_n 100`,
  `cost_pct {"CRYPTO": 0.25, "STOCK": 0.10, "MT5": null}`, `last_step_above_wrong 0.10`, `loss_pct_range [0.5, 50]`,
  `steps_range [1, 5]`, `hold_range [5, 730]`, `stock_history_cap "2026-12-04"`, `stock_after_23x5_witnessed false`.

- [ ] Test: hash is stable for equal RULES and changes when one value changes; `label(19) == "LUCK"`,
  `label(20) == "EARLY"`, `label(100) == "JUDGEABLE"`; `hold_days("1m", "") == 30`, `hold_days("custom", "4") is None`,
  `hold_days("custom", "45") == 45`, `hold_days("custom", "abc") is None`.
- [ ] Implement, run, commit.

### Task 2: data quality

**Files:** Create `investplan/quality.py`; Test `tests/test_investplan_quality_5321.py`

**Interfaces — Produces:**
`grade(bars: list[Bar], market: str, now: datetime, expected_days: list[date] | None = None, sessions_behind: int | None = None, not_witnessed: bool = False) -> dict`
returning `{"grade", "checks": [{"key", "label", "grade", "value", "limit", "note"}], "stop": bool}` with keys
`last_bar`, `history`, `gaps`, `bad_bars`, `liquidity`, `jump`. Grade = worst check. `stop` is True for NOT USABLE.
`expected_days` = the market's calendar from the first to the last bar (CRYPTO and STOCK); None for MT5 (rule
`mt5_gap_days`). MT5 liquidity check has grade `"NOT MEASURED"` and does not lower the grade.

- [ ] Tests (hand-made series): 1200 clean daily crypto bars, fresh → GOOD; 500 bars → THIN with `history` THIN;
  200 bars → NOT USABLE; newest bar 60 h old (crypto) → NOT USABLE; stock `sessions_behind=1` → GOOD, `2` →
  NOT USABLE; stock `not_witnessed=True` → THIN with the words "NOT WITNESSED"; one missing day in the last 400 →
  THIN; a bar with high < low → NOT USABLE; stock with a −50 % day → NOT USABLE naming the day; the same series
  as CRYPTO → not stopped by the jump check; money below the floor → NOT USABLE; money None on CRYPTO → NOT
  USABLE; MT5 money None → liquidity NOT MEASURED and grade unaffected; empty list → NOT USABLE, no exception.
- [ ] Implement, run, commit.

### Task 3: position and history table

**Files:** Create `investplan/history.py`; Test `tests/test_investplan_history_5321.py`

**Interfaces — Produces:**
- `states(bars) -> list[tuple[int, bool] | None]` — per bar, point-in-time `(drawdown bucket 0..3, close >= SMA200)`; None before 200 bars.
- `position(bars, periods_per_year: float) -> dict` — `last_close`, `last_day`, `below_high_pct`, `range_pos` (percent of stored closes at or below the last close), `vs_sma200_pct` or None, `vol_30d`, `vol_1y`.
- `grid(bars, hold_days) -> list[dict]` — independent windows newest first: `{"start_i", "end_i", "start_day", "end_day", "ret", "fall"}`; `ret = close[end]/close[start] - 1`; `fall = min(low[start+1..end])/close[start] - 1`; `start` = the last bar with `day <= end.day - hold_days`; the next window ends at this window's start.
- `table(bars, hold_days, today_state=None) -> dict` — `{"all": row, "state": row | None, "state_words", "diff": {"lo", "hi", "verdict"}, "hold_days", "notes"}`; `row = {"n", "label", "median", "p10", "p90", "share_up", "median_fall", "worst_fall"}` (percentile: linear interpolation between order statistics). `verdict` is `"CANNOT SEPARATE"` unless the state row is not LUCK and the bootstrap interval of (state median − all median) excludes 0, then `"DIFFERENT"`. `today_state` defaults to the last bar's state.
- `BUCKET_WORDS = ["0 to 10 %", "10 to 25 %", "25 to 50 %", "more than 50 %"]` (read as "the close is … under the highest stored close").

- [ ] Tests: a straight line rising 1 % a day for 400 days, H=30 → every window `ret` equal, `share_up == 1.0`,
  `n == 13` windows (399 // 30), no two windows share a day except the boundary bar; point-in-time: `states(bars[:300]) == states(bars)[:300]` and `grid(bars[:300], 30)` equals the part of a grid built to end at bar 299;
  flat series → all returns 0, no exception; `hold_days` 500 on 400 bars → `n == 0`, label LUCK, verdict CANNOT
  SEPARATE; fewer than 200 bars → `state` None with a note; a seeded random walk of 3000 bars gives the same
  `diff` twice (fixed seed); state row n ≤ all row n.
- [ ] Implement, run, commit.

### Task 4: the plan arithmetic

**Files:** Create `investplan/plan.py`; Test `tests/test_investplan_plan_5321.py`

**Interfaces — Produces:**
- `class PlanError(ValueError)`.
- `wrong_below_choices(bars, hold_days) -> list[dict]` — `{"price", "method"}` below the last close, highest first, no duplicates: lowest low of the last H, 2H, 4H days; SMA200; up to 4 weekly pivot lows (weeks of 7 bars from the oldest, pivot = lower than 2 weeks each side).
- `build(last_close, amount, loss_pct, steps, wrong_below, cost_pct, worst_fall=None) -> dict` — `{"steps": [{"n", "price", "money", "units", "share_pct"}], "used", "kept", "loss_at_wrong", "loss_target", "loss_pct_of_amount", "cost", "worst_fall_loss", "worst_fall_times", "formula"}`.
  Rules: step 1 at `last_close`; step i evenly spaced down to `wrong_below + 0.10 × (last_close − wrong_below)`; equal money per step; scale `min(1, amount × loss_pct/100 ÷ full_loss)`; never uses more than `amount`; `cost = used × cost_pct/100` (None when `cost_pct` is None); `worst_fall_loss` = loss of the steps at or above `last_close × (1 + worst_fall)` marked to that price.

- [ ] Tests (hand sums): last 100, amount 1000, loss 5 %, 1 step, wrong below 80 → units 2.5, used 250, kept
  750, loss_at_wrong 50.0; same with wrong below 99 → used 1000 (cap), loss_at_wrong 10.0, loss_pct_of_amount
  1.0; 3 steps, wrong below 70 → prices 100, 86.5, 73 and Σ units × (price − 70) == 50.0 (±1e-6);
  PlanError for amount ≤ 0, loss 0.4 and 51, steps 0 and 6, wrong_below ≥ last_close, wrong_below ≤ 0, NaN;
  `wrong_below_choices` on a V-shaped series returns only prices below the last close.
- [ ] Implement, run, commit.

### Task 5: judging a saved plan

**Files:** Create `investplan/judge.py`; Test `tests/test_investplan_judge_5321.py`

**Interfaces — Produces:**
`judge(steps: list[dict], wrong_below: float, created_day: date, review_day: date, bars_since: list[Bar], fresh: bool) -> dict`
→ `{"state": "OPEN" | "DUE" | "PROVEN WRONG", "steps_reached", "steps_total", "proven_wrong_day", "units", "paid", "value", "result", "result_pct", "known_until", "stale_words"}`.
`bars_since` = closed bars with `day > created_day`. A step n ≥ 2 is reached when a LOW ≤ its price on a day
before or on the proven-wrong day; step 1 is reached at creation. PROVEN WRONG = first daily CLOSE < wrong_below
(value marked to that close). DUE when the last bar's day ≥ `review_day` and not proven wrong. `fresh False` →
`stale_words = "NOT KNOWN SINCE <known_until>"`.

- [ ] Tests: no bars since → OPEN, 1 step reached, result 0; low touches step 2 → 2 reached, paid = sum of the
  two steps' money; close below wrong-below on day 5, step 3 touched on day 7 → 2 reached only, PROVEN WRONG day
  5; last bar past the review day → DUE; `fresh=False` → stale_words set.
- [ ] Implement, run, commit.

### Task 6: tables and adapters

**Files:** Create `investplan/models.py`, `investplan/adapters.py`; Modify `app/models/__init__.py` (one import
line after the `turning_point.models` import); Test `tests/test_investplan_adapters_5321.py`

**Interfaces — Produces:**
- `IpPlan` (`ip_plans`): `id, user_id (index), market, symbol, hold_days, created_at, review_at, state ("OPEN" | "REVIEWED"), current_seq`.
- `IpPlanRevision` (`ip_plan_revisions`, unique `(plan_id, seq)`): `id, plan_id (index), seq, kind ("CREATE" | "REVISE" | "REVIEW"), inputs JSON, steps JSON, research JSON, judgement JSON, rules_hash, data_grade, note Text, reason String(240), actor, created_at`.
- `Series` dataclass: `market, symbol, source, bars, hist_bars, expected_days, sessions_behind, not_witnessed, periods_per_year, notes: list[str]`.
- `load(db, market: str, symbol: str, now: datetime) -> Series`; `choices(db, market: str, limit=400) -> list[str]`.
  CRYPTO: `ch_candles` tf `1d`, `close_time <= now`, money = `quote_volume`, expected = every calendar day.
  STOCK: `sh_bars` tf `1d`, day = New York date of `ts`, closed = the session's close (`stockhunter.clock.session_bounds`), money = `volume × close`, expected = NYSE trading days (`is_trading_day`), `sessions_behind` counted with the calendar against the last COMPLETED session at `now`, `hist_bars` = bars up to `stock_history_cap`, `not_witnessed` when the last bar is after the cap and the rule is False.
  MT5: `candles` tf `1d`, day = `(ts in America/New_York + 7 h).date()`, closed = `ts + 24 h`, money None, expected None.
  Only bars with `closed_at <= now` are returned.

- [ ] Tests (sqlite session from the `client` fixture's database): seeded `ChCandle` rows come back as bars
  with money; a candle whose `close_time` is after `now` is not returned; seeded `ShBar` rows over a weekend give
  `sessions_behind == 0` on Saturday for Friday's bar; stock bars after 2026-12-04 → `not_witnessed` True and
  `hist_bars[-1].day <= date(2026, 12, 4)`; a `Candle` at 22:00 UTC Sunday is the broker's Monday; unknown symbol
  → empty bars, no exception; the two tables exist after `init_db()`.
- [ ] Implement, run, commit.

### Task 7: the page

**Files:** Create `app/routers/investment.py`, `app/templates/dash/investment/index.html`; Modify `app/main.py`
(import and mount beside `crypto_hunter`), `app/templates/dash/_base.html` (a nav group `('INVESTMENT', [('investment','/investment','🧭','Investment Plan')])` before `STOCK HUNTER`), `app/templates/dash/cryptohunter/investment.html` (one link to `/investment`); Test `tests/test_investplan_page_5321.py`

**Interfaces — Consumes:** Tasks 1 to 6. **Produces:** `GET /investment` (`market`, `symbol`, `hold`, `days`,
and for a preview `amount`, `loss_pct`, `steps`, `wrong_below`), `POST /investment/plan` (the same fields plus
`note`; saves revision 1 and one audit row `investplan.create`), `POST /investment/plan/{id}/review` (`note`;
stores the judgement of that moment as a `REVIEW` revision, state `REVIEWED`, audit `investplan.review`).
`research(db, market, symbol, hold_days, now) -> dict` in the router module's helper `investplan/page.py`
builds the dict the template prints (`series`, `quality`, `position`, `table`, `choices`, `rules_hash`).

- [ ] Tests: logged out → redirect to login; page with no asset → 200 and the three markets; unknown asset →
  200, "NOT USABLE", no plan form; GOOD crypto series (seeded 1200 bars) → the table, the plan form, no banned
  word (`top`, `bottom`, `buy now`, `sell now`, `edge` as whole words, case-insensitive) in the rendered page;
  preview with bad numbers → 200 with the sentence, no row saved; save → one `ip_plans` row, one revision with
  `rules_hash`, one audit row with the actor; NOT USABLE asset → POST refuses and saves nothing; second user →
  404 on review; review → a second revision of kind REVIEW.
- [ ] Implement, run, commit.

### Task 8: full crypto daily history tool

**Files:** Create `scripts/investplan_fetch_daily.py`; Test `tests/test_investplan_fetch_5321.py`

**Interfaces — Produces:** `plan_fetch(db, provider, symbols, now, start=datetime(2017,1,1,tzinfo=utc)) -> dict`
(per symbol: served, already stored, would add, first and last day) and `run(db, provider, symbols, now, write: bool) -> dict`
(adds `inserted`, `stored_after`, `matches: inserted == would_add`). CLI: `python -m scripts.investplan_fetch_daily --symbols BTCUSDT,ETHUSDT [--write]`; without `--write` nothing is written and the last line is `DRY RUN — nothing written`. Uses `cryptohunter.history.page_klines` and `cryptohunter.candles.upsert_candles` (insert-only).

- [ ] Tests with a fake provider: dry run writes 0 rows; `--write` adds only the missing days and leaves a
  stored candle's prices untouched; a second `--write` adds 0; the forming day is never stored; a provider error
  on one symbol is reported and the others still run.
- [ ] Implement, run, commit.

### Task 9: guards, records, release 5.321

**Files:** Create `tests/test_investplan_guard_5321.py`, `docs/INVESTMENT_PLAN.md` (what the page is, its
limits, block D1 with what it hides and what the stand-in could not test); Modify `app/version.py`,
`docs/CHANGELOG.md`, `tests/test_crypto_hunter_5185_investment_replay.py:225`, `docs/START_HERE.md`,
`docs/OPEN_ITEMS.md` ("OPEN TODAY" heading and the investment lines).

- [ ] Guard test: walks `investplan/*.py` with `ast`; the five pure modules import only stdlib and
  `investplan`; no file in `investplan/`, `app/routers/investment.py` or the template names a signal, candidate,
  lane, executor, broker-order, `httpx`, `requests`, `urllib` or LLM module; `adapters.py` queries only
  `ChCandle`, `ShBar`, `Candle`.
- [ ] Block D1 (read-only, one physical line, starts with `cd /srv/brotherbot`): counts, first and last day of
  tf `1d` in `ch_candles`, `sh_bars` and `candles`, and the stock daily bars after 2026-12-04. Run it in a
  stand-in (local Postgres, fake `docker`) with empty and seeded tables before it is written down.
- [ ] The five release lines and the CHANGELOG entry with the migration note (two new tables by `create_all`,
  no `ALTER`). Run the document tests, then the FULL `pytest -q`.
- [ ] Commit, push, fresh whole-branch review, fix what it finds, full run again if code changed.
