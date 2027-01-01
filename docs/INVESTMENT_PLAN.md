# INVESTMENT PLAN — `/investment` (5.321)

Built 1 Jan 2027 on Shyam's order: "Make something that i can trade crypto and stock also with confidently", then
"Keep weekly, Monthly or even if possible flaxible time. but better quality sir.", then "Also you can collect data
from mt5 icmarket eu from windows if need. Think better and approved for you all no need to ask sir."

The design and its reasons: `docs/superpowers/specs/2027-01-01-investment-plan-design.md`. The rules as numbers:
`investplan/rules.py` (version `ip-v1`; the page prints the fingerprint of the rules it ran on). This page is what
a window reads before it changes any of it.

## 1. What it is, in one paragraph

One page for holding an asset for weeks to months: crypto (Binance spot), US stocks, and the broker's own daily
bars from MetaTrader. It is **research support**. It reads stored CLOSED daily bars, describes where the price
stands in its own history, counts what that history did over the holding time he picked, and does the arithmetic
of a buying plan from HIS numbers. It sends no order, emits no signal, ranks nothing, and says nowhere that a
price has turned: no code can know that. He places every order himself. "Better quality" was built as **fewer
claims on checked data with the evidence counted**, not as more signals.

## 2. What the page prints, top to bottom

1. **DATA QUALITY** — decides first. Six checks (last closed bar, depth, missing days, unsound bars, liquidity,
   one-day step); the grade is the worst of them: GOOD, THIN or NOT USABLE. NOT USABLE stops the page: nothing
   below it is computed and no plan can be saved. THIN is printed on every part below.
2. **WHERE THE PRICE STANDS** — last close, distance under the highest stored close, share of stored closes at or
   below it, distance from the 200-day average, realised volatility. A description, not a forecast.
3. **WHAT HISTORY DID** over the holding time (1 week, 1 month, 3 months, 6 months, 1 year, or his own 5 to 730
   days) — counted on INDEPENDENT windows (no two share a day), so n is the real amount of evidence: median, 10th to
   90th percentile, share that ended higher, median and worst fall inside a window. Under 20 windows the label is
   LUCK, 20 to 99 EARLY, from 100 JUDGEABLE. The same for windows that began in a state like today's, and whether
   those differ from the other windows: DIFFERENT only when both groups have 20 and a bootstrap interval of the
   difference excludes zero; otherwise **CANNOT SEPARATE**, which is an answer.
4. **YOUR PLAN** — his amount, the loss he accepts, 1 to 5 buying steps, and the price below which the plan is
   wrong. The steps are sized so that all of them filled and the price at that level lose what he accepts; never
   more than the amount. Costs are ASSUMED and named; what the worst stored fall would do is printed beside it.
5. **YOUR SAVED PLANS** — append-only. A plan is read again on every visit against the closed bars stored since:
   OPEN, DUE (the review day has passed) or PROVEN WRONG (a daily close under his own level). A review is a new
   revision; no revision is ever changed or removed. Each save and each review is in the audit log with its actor.

## 3. What it does NOT do, and what is NOT KNOWN in it

- No order, no signal, no alert, no Telegram message, no scan, no ranking by return, no language model. Held by
  `tests/test_investplan_guard_5321.py`, which reads the source: imports by allow list, writes only to `ip_plans` and
  `ip_plan_revisions`, the adapters read `ch_candles`, `sh_bars` and `candles` at tf `1d` and nothing else.
- Buying plans only. Nothing for selling short.
- Stocks: bars are split-adjusted, NOT dividend-adjusted (price returns); a delisted name is not in the store
  (survivorship); the history table uses bars up to 2026-12-04 only, because what a daily bar means since the
  overnight session began on 6 Dec is NOT WITNESSED (`stock_after_23x5_witnessed` is False; a stock whose newest
  bar is later is capped at THIN). Changing that flag is a decision made on a paste of D1 part 2, not a tidy-up.
- MetaTrader bars: a bar's day is the BROKER's day (New York + 7 hours). Spread and the overnight swap are NOT
  KNOWN and not counted; liquidity is NOT MEASURED. The bars come from the read-only reporter as the platform
  already stores them: nothing new runs on the Windows box for this page.
- Crypto: the service fetches the newest 1000 daily candles of a pair (about 2.7 years) and adds to them day by
  day: THIN by the 3-year rule, and about 33 independent one-month windows. What the box holds: D1 part 1. The full history is fetched by the tool of section 5, on his word only.
- The "state like today" buckets were fixed before looking at any result and are not tuned. The page has NOT been
  judged against outcomes: a saved plan is the first evidence it will ever have, and it starts at n = 0.
- Who may open it: admins and users with full access. It is NOT on the allow list for `standard` users
  (`app/services/access.py`), like both hunters. Opening it to them is his decision.

## 4. Block D1 — Linux box `vmi3221804`, READ-ONLY, one physical line

What the three stores hold for this page, and whether the plan tables exist. Tested 1 Jan 2027 in a stand-in (fake
`docker`, local Postgres 16): empty tables; seeded rows (three pairs, two stocks, three MetaTrader series, one 5m
row that must not be counted); database down; the plan tables missing and present; the same connection options
refusing a DELETE. NOT tested: the box itself — no paste of this block has been read yet. It hides: lines are cut
at 120 to 200 characters; only the 6 deepest pairs are listed; the MetaTrader list stops at 40 lines (the count of
all lines is printed under it); a database error is printed in place of the number it replaces.

```
cd /srv/brotherbot && echo "== D1: the daily bars the Investment Plan can read (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=120000" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "-- 1 crypto: ch_candles, tf 1d --" ; echo "$(P -Atc "select count(distinct symbol) || ' pairs | ' || count(*) || ' bars | ' || coalesce(to_char(min(open_time) at time zone 'UTC','YYYY-MM-DD'),'none') || ' .. ' || coalesce(to_char(max(open_time) at time zone 'UTC','YYYY-MM-DD'),'none') from ch_candles where tf='1d'" 2>&1 | cut -c1-200)" ; echo "$(P -Atc "select 'pairs with 1095+ bars (GOOD depth) ' || count(*) filter (where n>=1095) || ' | 365 to 1094 (THIN) ' || count(*) filter (where n>=365 and n<1095) || ' | under 365 (NOT USABLE) ' || count(*) filter (where n<365) from (select symbol, count(*) n from ch_candles where tf='1d' group by symbol) q" 2>&1 | cut -c1-200)" ; echo "the 6 deepest: pair | bars | first .. last day (UTC)" ; a="$(P -Atc "select symbol || ' | ' || count(*) || ' | ' || to_char(min(open_time) at time zone 'UTC','YYYY-MM-DD') || ' .. ' || to_char(max(open_time) at time zone 'UTC','YYYY-MM-DD') from ch_candles where tf='1d' group by symbol order by count(*) desc, symbol limit 6" 2>&1 | cut -c1-160)" ; echo "${a:-NO ROWS in ch_candles with tf 1d}" ; echo "-- 2 US stocks: sh_bars, tf 1d (session day in New York) --" ; echo "$(P -Atc "select count(distinct symbol) || ' symbols | ' || count(*) || ' bars | ' || coalesce(to_char(min((ts at time zone 'America/New_York')::date),'YYYY-MM-DD'),'none') || ' .. ' || coalesce(to_char(max((ts at time zone 'America/New_York')::date),'YYYY-MM-DD'),'none') from sh_bars where tf='1d'" 2>&1 | cut -c1-200)" ; echo "$(P -Atc "select 'symbols with 1095+ bars (GOOD depth) ' || count(*) filter (where n>=1095) || ' | 365 to 1094 (THIN) ' || count(*) filter (where n>=365 and n<1095) || ' | under 365 (NOT USABLE) ' || count(*) filter (where n<365) from (select symbol, count(*) n from sh_bars where tf='1d' group by symbol) q" 2>&1 | cut -c1-200)" ; echo "$(P -Atc "select 'sessions after 2026-12-04: ' || count(*) || ' bars | ' || count(distinct symbol) || ' symbols | ' || count(distinct (ts at time zone 'America/New_York')::date) || ' session days | newest ' || coalesce(to_char(max((ts at time zone 'America/New_York')::date),'YYYY-MM-DD'),'none') from sh_bars where tf='1d' and (ts at time zone 'America/New_York')::date > date '2026-12-04'" 2>&1 | cut -c1-200)" ; echo "-- 3 MetaTrader: candles, tf 1d: symbol | source | bars | first .. last bar start (UTC) --" ; m="$(P -Atc "select symbol || ' | ' || coalesce(source,'') || ' | ' || count(*) || ' | ' || to_char(min(ts) at time zone 'UTC','YYYY-MM-DD HH24:MI') || ' .. ' || to_char(max(ts) at time zone 'UTC','YYYY-MM-DD HH24:MI') from candles where tf='1d' group by symbol, source order by symbol, source limit 40" 2>&1 | cut -c1-160)" ; echo "${m:-NO ROWS in candles with tf 1d}" ; echo "lines of that list in full: $(P -Atc "select count(*) from (select 1 from candles where tf='1d' group by symbol, source) q" 2>&1 | cut -c1-120) (40 shown at most)" ; echo "-- 4 the plan tables (made at the start of 5.321, not before) --" ; echo "$(P -Atc "select 'ip_plans ' || case when to_regclass('public.ip_plans') is null then 'NOT THERE' else 'THERE, rows ' || (xpath('/row/c/text()', query_to_xml('select count(*) as c from ip_plans', false, true, '')))[1]::text end || ' | ip_plan_revisions ' || case when to_regclass('public.ip_plan_revisions') is null then 'NOT THERE' else 'THERE' end" 2>&1 | cut -c1-160)" ; echo "== D1 done =="
```

Correct output: the first line names D1 and READ-ONLY; part 1 gives pairs and bars (which pairs
the box stores at tf 1d, and how deep, is NOT SEEN: it is what this block is for); part 2's "sessions after
2026-12-04" line is the witness for the stock flag of section 3; part 3 lists each MetaTrader series with its source;
part 4 reads `NOT THERE` twice BEFORE 5.321 is on the box and `THERE` twice after its first start; the last line
is `== D1 done ==`.

## 5. The full daily history of a crypto pair — `scripts/investplan_fetch_daily.py`

A DRY RUN unless `--write` is given; its last line then reads `DRY RUN — nothing written`. With `--write` it
INSERTS the closed days that are not stored and nothing else: a stored candle is never updated or deleted, the
forming day is never stored, a day the exchange did not serve is not invented; it then prints what was inserted
against what it said it would add (`MATCHES` or not). It runs in the `cryptohunter` container, on his word only,
after a fresh S0 and D1. Tried 1 Jan 2027 in the sandbox against Binance's public daily candles (not on the box):
BTCUSDT and ETHUSDT 3,424 closed days served from 2017-08-17, 3,423 stored — the exchange's own candle of
2018-02-08 closes at 00:28 and the hunter's integrity check refuses it, so the page counts one missing day —
SOLUSDT 2,334 of 2,334; a second run added 0. On that history BTCUSDT had 488 independent one-week windows, 114
one-month, 38 three-month and 9 one-year: a one-year holding time is LUCK by count and the page says so.

## 6. Schema, update, and what is open

- Two new tables, `ip_plans` and `ip_plan_revisions`, made by `create_all` at the start. No column is added to an
  existing table, so there is no `ALTER` and `schema_guard` has nothing new to miss.
- The update is the usual one (app and sweeper together), written only after a fresh S0 paste. Not written here.
- Open, each on his word: "merge"; the update; `--write` of section 5 and for which pairs; deeper stock and
  MetaTrader history (proposed only after a D1 paste shows what is stored); opening the page to standard users.
