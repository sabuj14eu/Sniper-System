# INVESTMENT PLAN — `/investment` (5.321; the card and its message 5.322; default numbers and the state message 5.323)

Built 1 Jan 2027 on Shyam's order: "Make something that i can trade crypto and stock also with confidently", then
"Keep weekly, Monthly or even if possible flaxible time. but better quality sir.", then "Also you can collect data
from mt5 icmarket eu from windows if need. Think better and approved for you all no need to ask sir."

The design and its reasons: `docs/superpowers/specs/2027-01-01-investment-plan-design.md`. The rules as numbers:
`investplan/rules.py` (version `ip-v4` since 5.324, `ip-v3` in 5.323, `ip-v2` in 5.322, `ip-v1` before; the page prints the fingerprint of the rules it ran on). This page is what
a window reads before it changes any of it.

## 1. What it is, in one paragraph

One page for holding an asset for weeks to months: crypto (Binance spot), US stocks, and the broker's own daily
bars from MetaTrader. It is **research support**. It reads stored CLOSED daily bars, describes where the price
stands in its own history, counts what that history did over the holding time he picked, and does the arithmetic
of a buying plan from HIS numbers. It sends no order, emits no signal, ranks nothing, and says nowhere that a
price has turned: no code can know that. He places every order himself. Since 5.322 a plan is also laid out as a
CARD (entry, SL, TP, duration) and the card of a saved plan is sent to its owner's own Telegram (section 8). "Better quality" was built as **fewer
claims on checked data with the evidence counted**, not as more signals.

## 2. What the page prints, top to bottom

1. **DATA QUALITY** — decides first. Six checks (last closed bar, depth, missing days, unsound bars, liquidity,
   one-day step); the grade is the worst of them: GOOD, THIN or NOT USABLE. NOT USABLE stops the page: nothing
   below it is computed and no plan can be saved. THIN is printed on every part below.
2. **WHERE THE PRICE STANDS** — last close, distance under the highest stored close, share of stored closes at or
   below it, distance from the 200-day average, realised volatility. A description, not a forecast.
3. **WHAT HISTORY DID** over the holding time (1 week, 1 month, 3 months, 6 months, 1 year, or his own 5 to 730
   days) — counted on INDEPENDENT windows of at most that many days (no two share a day), so n is the real amount
   of evidence: median, 10th to
   90th percentile, share that ended higher, median and worst fall inside a window. Under 20 windows the label is
   LUCK, 20 to 99 EARLY, from 100 JUDGEABLE. The same for windows that began in a state like today's, and whether
   those differ from the other windows: DIFFERENT only when both groups have 20 and a bootstrap interval of the
   difference excludes zero; otherwise **CANNOT SEPARATE**, which is an answer. About 1 table in 20 reads
   DIFFERENT by chance alone, and trying many assets and holding times finds those: the page says so under the table.
4. **YOUR PLAN** — his amount, the loss he accepts, 1 to 5 buying steps, and the price below which the plan is
   wrong. The steps are sized so that all of them filled and the price at that level lose what he accepts; never
   more than the amount. Costs are ASSUMED and named. Beside it: what the worst fall of ANY stretch of that many
   days in the stored history would do — looked for from every start day, so it can be deeper than the table's.
5. **YOUR SAVED PLANS** — append-only. A plan is read again on every visit against the bars that CLOSED AFTER THE
   MOMENT IT WAS MADE (the bar forming at that moment counts by its close alone; a bar that closed earlier is not
   evidence about it, however late it was stored): OPEN, DUE (the clock has passed the review day), PROVEN WRONG (a
   daily close under his own level) or NOT KNOWN (the newest stored bar is too old — never shown as OPEN). A review is a new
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
- MetaTrader bars: only rows whose `source` begins `mt5:` are read, from ONE feed (the one with the newest closed
  bar); the page says how many rows of other feeds it left out. Missing days: two or more weekdays missing in a row
  between neighbouring bars (one is read as a holiday; no exchange calendar is held for a broker symbol). Units in
  a plan are units of the instrument, NOT lots: the contract size is NOT KNOWN here. A bar's day is the BROKER's
  day (New York + 7 hours). Spread and the overnight swap are NOT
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
refusing a DELETE; run again after the review changed its depth lines to calendar days. NOT tested: the box itself — no paste of this block has been read yet. It hides: lines are cut
at 120 to 200 characters; only the 6 deepest pairs are listed; the MetaTrader list stops at 40 lines (the count of
all lines is printed under it); a database error is printed in place of the number it replaces.

```
cd /srv/brotherbot && echo "== D1: the daily bars the Investment Plan can read (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=120000" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "-- 1 crypto: ch_candles, tf 1d --" ; echo "$(P -Atc "select count(distinct symbol) || ' pairs | ' || count(*) || ' bars | ' || coalesce(to_char(min(open_time) at time zone 'UTC','YYYY-MM-DD'),'none') || ' .. ' || coalesce(to_char(max(open_time) at time zone 'UTC','YYYY-MM-DD'),'none') from ch_candles where tf='1d'" 2>&1 | cut -c1-200)" ; echo "$(P -Atc "select 'pairs whose bars span 1095+ days (GOOD depth) ' || count(*) filter (where d>=1095) || ' | 365 to 1094 days (THIN) ' || count(*) filter (where d>=365 and d<1095) || ' | under 365 days (NOT USABLE) ' || count(*) filter (where d<365) from (select symbol, max((open_time at time zone 'UTC')::date) - min((open_time at time zone 'UTC')::date) + 1 as d from ch_candles where tf='1d' group by symbol) q" 2>&1 | cut -c1-200)" ; echo "the 6 deepest: pair | bars | first .. last day (UTC)" ; a="$(P -Atc "select symbol || ' | ' || count(*) || ' | ' || to_char(min(open_time) at time zone 'UTC','YYYY-MM-DD') || ' .. ' || to_char(max(open_time) at time zone 'UTC','YYYY-MM-DD') from ch_candles where tf='1d' group by symbol order by count(*) desc, symbol limit 6" 2>&1 | cut -c1-160)" ; echo "${a:-NO ROWS in ch_candles with tf 1d}" ; echo "-- 2 US stocks: sh_bars, tf 1d (session day in New York) --" ; echo "$(P -Atc "select count(distinct symbol) || ' symbols | ' || count(*) || ' bars | ' || coalesce(to_char(min((ts at time zone 'America/New_York')::date),'YYYY-MM-DD'),'none') || ' .. ' || coalesce(to_char(max((ts at time zone 'America/New_York')::date),'YYYY-MM-DD'),'none') from sh_bars where tf='1d'" 2>&1 | cut -c1-200)" ; echo "$(P -Atc "select 'symbols whose bars span 1095+ days (GOOD depth) ' || count(*) filter (where d>=1095) || ' | 365 to 1094 days (THIN) ' || count(*) filter (where d>=365 and d<1095) || ' | under 365 days (NOT USABLE) ' || count(*) filter (where d<365) from (select symbol, max((ts at time zone 'America/New_York')::date) - min((ts at time zone 'America/New_York')::date) + 1 as d from sh_bars where tf='1d' group by symbol) q" 2>&1 | cut -c1-200)" ; echo "$(P -Atc "select 'sessions after 2026-12-04: ' || count(*) || ' bars | ' || count(distinct symbol) || ' symbols | ' || count(distinct (ts at time zone 'America/New_York')::date) || ' session days | newest ' || coalesce(to_char(max((ts at time zone 'America/New_York')::date),'YYYY-MM-DD'),'none') from sh_bars where tf='1d' and (ts at time zone 'America/New_York')::date > date '2026-12-04'" 2>&1 | cut -c1-200)" ; echo "-- 3 candles, tf 1d: symbol | source | bars | first .. last bar start (UTC). The page reads a source that begins mt5: and no other --" ; m="$(P -Atc "select symbol || ' | ' || coalesce(source,'') || ' | ' || count(*) || ' | ' || to_char(min(ts) at time zone 'UTC','YYYY-MM-DD HH24:MI') || ' .. ' || to_char(max(ts) at time zone 'UTC','YYYY-MM-DD HH24:MI') from candles where tf='1d' group by symbol, source order by symbol, source limit 40" 2>&1 | cut -c1-160)" ; echo "${m:-NO ROWS in candles with tf 1d}" ; echo "lines of that list in full: $(P -Atc "select count(*) from (select 1 from candles where tf='1d' group by symbol, source) q" 2>&1 | cut -c1-120) (40 shown at most)" ; echo "-- 4 the plan tables (made at the start of 5.321, not before) --" ; echo "$(P -Atc "select 'ip_plans ' || case when to_regclass('public.ip_plans') is null then 'NOT THERE' else 'THERE, rows ' || (xpath('/row/c/text()', query_to_xml('select count(*) as c from ip_plans', false, true, '')))[1]::text end || ' | ip_plan_revisions ' || case when to_regclass('public.ip_plan_revisions') is null then 'NOT THERE' else 'THERE' end" 2>&1 | cut -c1-160)" ; echo "== D1 done =="
```

Correct output: the first line names D1 and READ-ONLY; part 1 gives pairs and bars (which pairs
the box stores at tf 1d, and how deep, is NOT SEEN: it is what this block is for); part 2's "sessions after
2026-12-04" line is the witness for the stock flag of section 3; part 3 lists every daily series of `candles` with its source (the page reads `mt5:` sources only);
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
SOLUSDT 2,334 of 2,334; a second run added 0. On that history BTCUSDT had 489 independent one-week windows, 114
one-month, 38 three-month and 9 one-year: a one-year holding time is LUCK by count and the page says so.

**Two effects of `--write` outside this page, to know BEFORE the word is given** (found by the review of 1 Jan):
- `/crypto-hunter/investment` reads EVERY stored daily candle of a pair, so its numbers move with the deeper
  history. In the reviewer's trial "now -14.77 % below the highest stored close" became "-76.56 %", and that page's
  own rule (below -60 %: WATCHLIST) can then change a verdict; its weekly zones change too. The numbers become
  those of the pair's whole life instead of its newest 1000 days. No other reader of the hunter was found to change.
- The pair's daily coverage row is re-read and, for BTCUSDT and ETHUSDT, turns from VALIDATED to GAPPED because of
  the one refused candle of 2018-02-08: a red chip on the hunter's coverage page. The tool prints it. It is a true
  statement about the store (one day of 3,424 is missing), and the service would write the same at its next run.

## 6. Schema, update, and what is open

- Two new tables, `ip_plans` and `ip_plan_revisions`, made by `create_all` at the start. No column is added to an
  existing table, so there is no `ALTER` and `schema_guard` has nothing new to miss.
- The update is the usual one (app and sweeper together), written only after a fresh S0 paste: block U32, run 1 Jan
  2027 (section 7; `docs/BLOCKS_2027-01-01_INVESTMENT_WINDOW.md`).
  The history tool runs in the `cryptohunter` container, which is built from the same Dockerfile: it holds the
  tool only after THAT service is rebuilt too. `Dockerfile.turning_point` copies `investplan/` as well.
- Open, each on his word: `--write` of section 5 and for which pairs; deeper stock and
  MetaTrader history (proposed only after a D1 paste shows what is stored); opening the page to standard users.

## 7. On the box: what was witnessed (1 Jan 2027)

Merged on his word ("So if done all then merge sir and give update command for box"): pull request 250, 14:01 UTC,
merge `672afbd`, after both of GitHub's `test` runs on its head ended in success. Block U32 then ran on the Linux box
(his paste, word for word in `docs/BLOCKS_2027-01-01_INVESTMENT_WINDOW.md`):
- app and sweeper 5.321, head `672afbd`; both tables there; 0 plans, 0 revisions; `/investment` answers 302 without a
  login; packages 40 of 40 equal to the lock; Traceback 0 and 0. The image built: the first real build.
- The two switches of the Trading Terminal read ON and ON, as at every update since 30 Dec (his own clicks). An
  update changes neither.
- What the page's own code read on the box's bars, 30 days, one asset a market:
  - Crypto: 105 pairs. BTCUSDT from `binance`: **THIN** (stored daily history), 35 independent windows (EARLY).
  - Stocks: 400 or more (the list stops at 400). AAPL from `alpaca`: **THIN** (last closed daily bar), 65 windows (EARLY).
  - MetaTrader: 32 assets from `mt5:52834417`; no XAUUSD by that name, so the first by name was read. AAPL: **THIN**
    (stored daily history), 14 windows (**LUCK**); liquidity NOT MEASURED.
- So on 1 Jan 2027 nothing that was read is GOOD, and the page says so in its first section. More crypto history
  is the tool of section 5, on his word. More stock or MetaTrader history: not built, not proposed before a D1 paste.
- NOT SEEN: the page in his browser; a saved plan; block D1 (never pasted); which stock bars are old and by how much.
- **The full Binance daily history is in (his H2 paste, 1 Jan 2027, 15:37 to 15:39 UTC; word for word in the blocks
  file).** 105 pairs answered, 0 failed; 86,409 closed days inserted; 4 refused (the candle of 2018-02-08 of BNBUSDT,
  BTCUSDT, ETHUSDT and LTCUSDT, which closes at 00:28); every line MATCHES; coverage VALIDATED for 101 pairs and GAPPED
  for those 4. Before it many pairs held 69 daily candles (the dry run H1, 15:29 UTC). The page on the box after it:
  NOT SEEN. A pair younger than a year still reads NOT USABLE (HYPEUSDT: 99 days), which is the truth about it.

## 8. The card and its message (5.322)

His word, 1 Jan 2027: "when he did got confirmation then should make card entry, sl, tp duration time maybe. also send
this invetment entry to Telegram massage sir. super intelegent system sir", then "Do erything best from your side sir".
Read as: lay the plan out as a card, and send the card of a saved plan to his Telegram. NOT read as a system that
picks assets by itself and sends entries: that was said to him before building, and by the QUANT LAB LAW it needs
out-of-sample proof first. The design: `docs/superpowers/specs/2027-01-01-investment-card-design.md`.

- **ENTRY** — the buying steps of the plan, unchanged. **SL** — his wrong-below price; the card says it is a daily
  CLOSE under it, not a resting stop, and that a gap loses more. **DURATION** — his holding time and the review day.
- **TP** — one of two, and the card says which:
  - from history: the largest rise that at least half of the independent windows of that holding time reached INSIDE
    the window (`RULES["target_reach_share"]`, 0.5), above the last close. It is a rise that happened, picked by
    count, and the card prints the count ("in 57 of 114 independent windows"). Only with 20 windows or more, and only
    when that rise is above the starting close; otherwise the card reads **TP: NOT KNOWN** with the reason of the
    two that applies, and no number is made up.
  - his own: a price he types. The card then says in how many of the windows history rose that far; with fewer than
    20 windows it says they are too few and prints no share. A price above 1000 times the last close is refused.
  A target is a count of the past, not a forecast. The gain at the target is printed twice: with step 1 only (the
  price rises without falling first) and with every step filled.
- **TARGET REACHED** — a saved plan with a target is read against later bars like the wrong-below price: the first
  daily HIGH at or above it (for the bar forming when the plan was made: its close). A day that reaches the target
  AND closes under the wrong-below price reads PROVEN WRONG: a daily bar does not say which came first.
- **The message** — `app/services/investplan_message.py`, the one file of this module that may reach the platform's
  sender (`notify.notify_user`: ONE user id, that user's own verified bot, his own chat). Saving a plan saves it
  FIRST, then sends; what came back is an append-only row of the plan (kind `SEND`: sent, skipped or failed with the
  reason) and an audit row `investplan.message`. "sent" is the Bot API's answer for that message. A sender that
  fails or raises does not undo the plan. The user can switch this message off on the Telegram page
  (`investment_plan`), and can send a card again from the saved plan: not inside one minute of the last one, and a
  card sent again carries the time and what the plan reads that day (OPEN, DUE, PROVEN WRONG, TARGET REACHED, NOT
  KNOWN), because it is the plan as first made. No answer from the Bot API (a timeout) reads **NOT CONFIRMED — it may
  have arrived**, never "not sent". The Bot API call is a blocking call of up to tens of seconds: both handlers hand
  it to the thread pool, so a slow Telegram does not stop the other requests of that worker.
- A plan saved under 5.321 has no target: its card reads "TP: none — this plan was saved before targets existed".
- It is a note to the person who made the plan about his own numbers. It is not a signal: nothing reads it, and no
  account, lane, executor or other user receives anything.
- A message when a saved plan turns DUE, PROVEN WRONG or TARGET REACHED: built in 5.323 on his word (section 9).
- The rules of 5.322 were `ip-v2`. A plan saved under `ip-v1` has no target and is read exactly as before.
- No schema change: the target and the card live in the JSON of the plan's first row, and `SEND` is a new value of
  the existing `kind` column.
- Tried 1 Jan 2027 in the sandbox on Binance's real daily history: BTCUSDT one week, TP +4.9 % (245 of 489 windows,
  JUDGEABLE); one month, TP +12.1 % (57 of 114, JUDGEABLE); three months with his own target +41.7 % (38 windows,
  EARLY); one year: TP NOT KNOWN (9 windows).
- **On the box since 1 Jan 2027 (his U33 paste, word for word in `docs/BLOCKS_2027-01-01_INVESTMENT_WINDOW.md`):** app and
  sweeper 5.322 at `6a7c01b`, rules `ip-v2`, both tables, 0 plans. The card of an example BTCUSDT plan, worked out on
  the box and neither saved nor sent, reads as in the sandbox: TP +12.1 %, "in 57 of 114 independent windows"
  (JUDGEABLE), data GOOD. One user has a verified bot of his own; 0 card messages so far. NOT SEEN: the page in his
  browser, a saved plan, a card in his Telegram.
- An independent review of the change (1 Jan 2027, a second reader with no part in writing it): no critical fault,
  five important ones — the Bot API call on the worker's event loop; a false reason on the card of a 5.321 plan; no
  plan possible on a history that did not rise; a card sent again that read as fresh; two rows able to take one
  number — each fixed with a test that failed first (`tests/test_investplan_card_5322.py`, its last section).
  Its check of the judgement: 20,000 random cases without a target against the 5.321 code, 0 differences.

## 9. A card without typing, and the message when a plan turns (5.323)

His word, 1 Jan 2027: "build the Telegram message when a plan turns DUE or TARGET REACHED" and "make auto card idea with
1000 amount . should not need full details to give." (He had typed 500 in the loss box and got "No plan".)

**The default numbers.** Picking an asset and a holding time is enough: the card appears at once. A field left empty
takes its default and the page names every default in one line; a number he types is his and is never called a default.

| Field | Default | Where it comes from |
| --- | --- | --- |
| Amount | 1000 | his word |
| Loss he accepts | 5 % of the amount | a starting number of this window, NOT his word; the box now says "5 means 5 %, not money" |
| Buying steps | 3 | a starting number of this window, NOT his word |
| Wrong-below price (SL) | from the asset's own history | the fall that at least 9 of 10 independent windows of the holding time did not go under; only about one window in ten fell deeper (`history.floor`) |
| Target (TP) | from the asset's own history | as in 5.322: the rise at least half of the windows reached |

- The default wrong-below price is a fall that HAPPENED, picked by count, exactly as the target is. It describes the past:
  the price was under it inside about one window in ten, and nothing says it holds there. The card's SL line says it is
  a default and gives the count ("103 of 114").
- With fewer than 20 independent windows there is NO default wrong-below price: the box stays empty and the page asks for
  it. No number is made up. (One year on Bitcoin: 9 windows, so he must type it.)
- An empty box stays EMPTY on the page (the default is a hint inside it), so a number is his only when he typed it, and
  changing one number leaves the others named as defaults. The defaults are worked out again at the moment of saving,
  on the bars of that moment, and the saved plan keeps which of its numbers were defaults (`inputs.defaults`).
- The defaults are rules (`auto_amount`, `auto_loss_pct`, `auto_steps`, `auto_keep_share`), so the rules are `ip-v3`.
  A plan saved under `ip-v2` is read exactly as before.
- NOT a recommendation and NOT a selection: the page still picks no asset, and the default numbers are a place to start.

**The message when a saved plan turns.** `app/services/investplan_watch.py`, called by the sweeper at most every 30
minutes on a session of its own. It reads each saved plan against the closed daily bars stored since it was made — the
same judgement the page prints — and tells the plan's OWNER once when it reads DUE, TARGET REACHED or PROVEN WRONG.
PROVEN WRONG was not in his sentence; it is told because a plan that is proven wrong and says nothing would be the
worst silence of the three.

- It sends through the one file of 5.322 (`send_card`): to the user who made the plan, under his own switch
  `investment_plan`, with an in-app notification beside it. The message leads with what happened and the day, then the card.
- ONCE: one message per plan and state. What came back is appended to the plan's history as a row of kind `STATE`
  (no schema change: a new value of the existing column). "sent" and "skipped" end it; "failed" is tried again on a
  later run, three times in all, except "no answer", which may have arrived. The note in the app is written once, with
  the try that ends it. A user with no verified bot gets that note only, and no second message when he verifies one later.
- A state a review already recorded is not told, and DUE is not told for a plan whose review is recorded.
- Freshness: a plan that is not yet due and whose newest bar is too old reads NOT KNOWN and is told nothing. DUE is a
  fact of the clock and is told even then, with the words that the bars are too old and since when. A series that itself
  reads NOT USABLE (an unsound bar, a one-day step that reads as a split, too many missing days) tells nothing, and is
  read again on the next run: a message cannot be taken back.
- NOT guarded, and said here: two sweeper processes on one database could both send (there is one sweeper); if a
  message WAS sent and its row cannot be written, a restart of the sweeper sends it once more; the job tells states,
  not changes, so its first run tells every saved plan that already reads DUE or ended (0 plans on the box on 1 Jan).
- It changes no plan: the state of a plan stays the user's own review. It is not a signal: nothing reads it, and no
  account, lane, executor or other user receives anything.
- How soon: the bars are daily, so a TARGET REACHED or PROVEN WRONG of one day is told after that day's bar has closed
  and been stored, within about half an hour of the next run. It is not a live price alert.
- Bounds: the newest 2,000 plans a run, at most 20 messages a run (the rest on the next run). With no plan saved it is
  one small query every 30 minutes.
- Tried 1 Jan 2027 in the sandbox on Binance's real daily history (3,424 closed bars): the default card of BTCUSDT for
  one month reads SL 35,588.846 (the depth 103 of 114 windows did not go under, -27.9 %), TP 55,334.356 (+12.1 %, 57 of
  114), 304.65 of 1,000.00 used; one week: 441 of 489; three months: 35 of 38 (EARLY); one year: no default (9 windows).
- **On the box since 1 Jan 2027 (his U34 paste, word for word in `docs/BLOCKS_2027-01-01_INVESTMENT_WINDOW.md`):** app and
  sweeper 5.323 at `0bedc92`, rules `ip-v3`, 0 plans. The card with nothing typed, worked out on the box and neither
  saved nor sent, reads as in the sandbox (SL 35,588.846, "103 of 114"; TP 55,334.356, "57 of 114"). The job is in the
  sweeper's own build. The page was seen in his browser the same evening with a default card for SILVER (his paste,
  21:52 UTC). NOT SEEN: a run of the job in the sweeper's log, a saved plan, a message in his Telegram.

## 10. The message when the price comes near a buying step (5.324)

His word, 1 Jan 2027, under his T1 paste, after his first saved plan: "this massage should go when price near plan and
that time also this plan valid then send is it . if now send then we will forget is it?" It was read as the order for
this message. The card at the moment of saving stays as it was.

**What it is.** The sweeper's job of section 9 now also tells the plan's OWNER when the price is at a buying step AFTER
the first (step 1 is at the close the plan was made on, so the card at saving is its message). It looks at the NEWEST
counted daily bar:

| Message | When |
| --- | --- |
| NEAR STEP n | that bar's CLOSE is within one ORDINARY DAY of the asset above the step |
| STEP n REACHED | that bar went to the step (its low; for the bar that was forming when the plan was made, its close) |
| UNDER STEP n | an OLDER bar had reached the step and was not told, and that bar's close is at or under the step |

- **The ordinary day** is the median close-to-close change of the asset's newest closed bars, 90 at most
  (`judge.day_move`; rules `near_window` 90, `near_least` 30, so the rules are `ip-v4`). It scales by itself: on
  1 Jan 2027 it was 1.31 % for BTCUSDT on Binance's real history, so NEAR STEP 2 of his plan (43,175.603) is told at a
  daily close at or under about 43,740. Under 30 changes there is no ordinary day and NEAR is not told: no number is
  made up. REACHED and UNDER need none.
- **Only while the plan still stands:** it reads OPEN — fresh bars, no daily close under the wrong-below price, the
  target not reached, the review day not passed — and he has recorded no review. On old bars the plan reads NOT KNOWN
  and nothing is told: stale data never becomes "the price is near". The message says why the plan still stands.
- **Not "now" (review of this release).** A step that lay within one ordinary day of the plan's own starting close is
  not NEAR before it was reached: that message would go on the first bar, even when the price rose. Such a step is told
  when it is reached. (His plan of 1 Jan is not of this kind: its steps are 12.6 % apart.)
- **An old touch is not news (review of this release).** A low of an older day is not sent today as "REACHED". It is
  told only when the newest close is still near the step (NEAR) or under it (UNDER), and the message gives both days
  ("first reached on ..."). A step that was touched and left again stays untold until the price is back at it.
- **Once per step**, whichever comes first; a step told as NEAR is not told again when it is reached. Steps that come
  together, and have failed equally often, go in one message. Its row in the plan's history is of kind `NEAR` (a new
  value of the existing column, no schema change) and shows what Telegram answered. The rules of section 9 hold for
  it: three tries on a failure, "no answer" not repeated, nothing from a series that reads NOT USABLE, the plan itself
  never changed. What the job remembers of a send is kept per step: one step's fault does not silence the next.
- **"skipped" ends it, as in section 9.** A user with no verified bot gets the note in the app only, and no second
  message for that step when he verifies a bot later. On 1 Jan 2027 the login he saves plans with had NO bot stored
  (block T1). Since 2 Jan 12:46 UTC it has one: the channel the server holds, stored by block T3, test message arrived.
- **It is read from CLOSED daily bars, and it is late by design.** The price at the moment of the message is not read
  anywhere and the message says so ("NOT KNOWN here"). The bar it reads is the newest stored one, which the page's own
  freshness gate allows to be up to 48 hours old for crypto, 100 hours for MetaTrader and one session behind for
  stocks; the message names that bar's day. A step that is neared and left again inside one day is not seen. It is not
  a live price alert, and no intraday price is read (NOT BUILT).
- It is not a signal and sends no order: nothing reads it, and no account, lane, executor or other user receives
  anything. "Nothing was bought for you; whether you buy is yours to decide."
- NOT guarded, as in section 9: two sweepers on one database could both send; a restart after a sent message whose row
  could not be written sends it once more.
- **On the box since 2 Jan 2027 (his U35 paste, word for word in `docs/BLOCKS_2027-01-01_INVESTMENT_WINDOW.md`):** app and
  sweeper 5.324 at `47ba61d`, rules `ip-v4`, 1 plan. His plan as the job read it there, worked out and NOT sent: OPEN,
  steps reached 1 of 3, last counted close 47,381.01 on 1 Jan 2027, ordinary day 1.33 %, NEAR STEP 2 from a daily close
  at or under 43,751.854, NEAR STEP 3 from 37,461.66, "the job would tell now: nothing near". The job with the near
  message is in the sweeper's own build. On 1 Jan the one verified bot was not the plan's owner's; since 2 Jan 12:46 UTC the owner has one (block T3). NOT SEEN:
  a run of the job in the sweeper's log, a row of kind NEAR, a message in his Telegram.
