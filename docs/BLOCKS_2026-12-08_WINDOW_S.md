# BLOCKS — window S, 8 Dec 2026 (after window R). Each block is the tested text; print it from this file, never from memory

Window R's blocks (W1–W15, D1–D4, P1, S1, the notes of 8 Dec) are in `docs/BLOCKS_2026-12-08_WINDOW_R.md`. P1 and S1
there are still the proof of 5.267 and are used unchanged.

## D5 — put 5.268 (the Stress Monitor's engine) on the box. Linux box: vmi3221804. App AND sweeper

```
cd /srv/brotherbot && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running $v" && { [ "$v" = "5.267" ] || [ "$v" = "5.268" ] ; } && { [ "$v" = "5.268" ] || docker compose logs -t --no-log-prefix app > "$HOME/applog-before-5.268.log" 2>&1 < /dev/null ; } && echo "app log kept: $(wc -l < "$HOME/applog-before-5.268.log") lines in $HOME/applog-before-5.268.log   QueuePool lines in it: $(grep -cF 'QueuePool limit' "$HOME/applog-before-5.268.log")   slow pages in it: $(grep -cF 'SLOW PAGE' "$HOME/applog-before-5.268.log")" && docker stats --no-stream --format '{{.Name}}  {{.MemUsage}}' brotherbot-sweeper-1 < /dev/null && docker inspect -f '{{.Name}} started={{.State.StartedAt}} restarts={{.RestartCount}}' brotherbot-sweeper-1 < /dev/null && git pull --ff-only && grep -q 'VERSION = "5.268"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 60 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)"
```

**Correct output:** `running 5.267` → `app log kept: … lines in …/applog-before-5.268.log   QueuePool lines in it: N
slow pages in it: N` → the sweeper's memory line → `started=… restarts=…` → the pull → two builds → app and sweeper
Started → last line `app 5.268  sweeper 5.268  head <the merge commit of 5.268>`.
**It is D4's shape (which ran on this box at about 20:43 UTC) with three things changed:** the version words; the
kept log is written only while the app still runs 5.267, so a second run cannot overwrite it with the new
container's log; and before the restart it prints what the restart would otherwise erase — the number of
`QueuePool limit` and `SLOW PAGE` lines in 5.267's whole run, and the sweeper's memory with its restart count.
**LIVE BEFORE COMMAND:** the block witnesses the box itself before it changes anything and stops if the checkout is
not on `claude/quirky-davinci-8wvfxd`, if the running app answers anything but 5.267 or 5.268, if the pull is not a
fast-forward, or if the pulled file is not 5.268. Last human-read witness: P1, 21:09:27 UTC (`app 5.267  sweeper
5.267  head a45231a`); the branch was last checked by D4 at about 20:43 UTC.
**Tested here:** shell syntax; the whole chain against a fake `docker` and `git` — right branch + 5.267 runs to the
last line; a second run on 5.268 leaves the kept log untouched; wrong branch, a running 5.265, an app that does not
answer, and a pull that does not bring 5.268 each stop before any build. **NOT tested:** the real docker lines.
**What the restart costs:** the app's container log begins again, so P1 and S1 read only the new container from
then on. 5.268 contains 5.267 unchanged; the 5.267 run so far (20:43 → the restart) is counted on D5's own second
line and kept in the file. No migration. Stock Hunter and Crypto Hunter are not rebuilt.

## P2 — the Stress Monitor on the box. Linux box: vmi3221804. Read-only (ONE line). Paste it 15 minutes or more after D5

```
cd /srv/brotherbot && echo "== P2: the Stress Monitor on the box ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" ; docker compose ps --format '{{.Service}}  {{.Status}}' app sweeper < /dev/null ; echo "-- 1. the pull, in the sweeper's log since it started --" ; docker compose logs -t --no-log-prefix sweeper 2>&1 < /dev/null | grep -E 'stress monitor|stress pull' | tail -4 | cut -c1-200 ; echo "-- 2. the pull's receipts and what is stored --" ; docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off -c "select date_trunc('second', created_at) as pulled_at, status_code, payload::jsonb->>'ok' as ok, payload::jsonb->>'series' as asked, payload::jsonb->>'new' as new_rows, left(payload::jsonb->>'failed', 150) as failed from webhook_logs where endpoint = '/stress/sources' order by id desc limit 3" -c "select series, count(*) as rows, min(period) as oldest, max(period) as newest, max(source) as source from macro_observations where series in ('VIXCLS','BAMLH0A0HYM2','SOFR','IORB','DCOILBRENTEU','DCOILWTICO','DGS10') group by series order by series" -c "select symbol, source, count(*) as daily_bars, min(ts)::date as oldest, max(ts) as newest from candles where tf = '1d' and symbol in ('GOLD','EURUSD','BTC','US100') group by symbol, source order by symbol, source" < /dev/null ; echo "-- 3. the route, asked from inside the app --" ; docker compose exec -T app python -c "import httpx; from app.config import get_settings as g; r=httpx.get('http://127.0.0.1:8000/api/v1/market/stress?symbols=XAUUSD,XAGUSD,EURUSD,BTCUSD,NAS100,US30,OIL,NOSUCH', headers={'X-Brain-Secret': g().brain_webhook_secret or 'none'}, timeout=40); b=r.json() if r.status_code==200 else {}; print('stress route: http', r.status_code, 'rule', b.get('rule'), '|', b.get('coverage'), '| computed_at', b.get('computed_at')); [print(' ', m['label'].ljust(9), m['display']) or [print('     ', i['key'].ljust(15), 'ADDED' if i['added'] else 'named', i['state'].ljust(19), 'value', i['value'], 'as_of', i['as_of'], 'age_d', i['age_days'], 'pct', i['pct'], 'n', i['n'], 'from', i['history_from'], '|', (i['why'] or '')[:110]) for i in m['indicators'] if i['source']] for m in b.get('modules', [])]; [print('  asset', a['asked'], '->', a['stored_as'], a['module'], '|', a['display']) for a in (b.get('assets') or [])]" < /dev/null ; echo "== P2 done =="
```

**Correct output:** the clock, the versions, two containers, the pull's log line(s), three small tables, the
route's answer (six module lines, under each its indicators that have a source — `named` or `ADDED` — and eight
asset lines), `== P2 done ==`.
**Tested here:** shell syntax; part 2's three queries on a throwaway Postgres with made-up rows; part 3 run word for
word against a local copy of the app holding made-up series and candles (`http 200`, six modules, eight assets). **NOT
tested:** the docker lines; the FRED ids against FRED (no route to FRED from the build container) — this paste IS
their test. Part 3 reads the read secret inside the container and never prints it.
**What it hides:** part 1 shows the last 4 matching lines only; part 2 the last 3 receipts; an indicator with no
source is not listed under its module (its module line still counts it in "of N"); the third table counts ALL
stored daily bars, the forming one included, and does not show holes — the route's `GAP_IN_WINDOW` and the page's
"hole(s)" line do.
**How to read it, written before the paste:**
1. First line `app 5.268  sweeper 5.268`; both Up.
2. Part 1: a line `stress monitor pulled: 5/5 ok, … new` = every id answered. `4/5` or less = part 2 names the
   series and its HTTP word. NO line at all 15 minutes after the restart = the pull never ran: a finding.
3. Part 2, first table: `status_code 200`, `ok 5`, `asked 5`, `failed {}`. Second table: seven series; `VIXCLS`,
   `SOFR`, `DCOILBRENTEU` with about 2,500 rows from 2016 (ten years kept), `IORB` from 2021-07 (it did not exist
   before), `BAMLH0A0HYM2` about 780 rows if FRED carries only three years, `DCOILWTICO` and `DGS10` about 750 (the
   macro pull keeps three years). A series missing from the table = no row stored: its id or its fetch failed.
   Third table: the daily bars of GOLD, EURUSD, BTC, US100, per feed. ONE feed per name with 300 bars or more and
   `newest` within the last days = the added reading can be measured. TWO feeds for one name = the reading uses the
   one with the newest bar and counts the other; a name missing = no daily series: its reading says NO_DATA.
4. Part 3: `http 200`, up to `10 of 17 indicators measured`. Per module: `<word> (k of 3 …)`, Forex `(k of 2 …)`.
   Lines marked `named` are his indicators, `ADDED` the platform's price readings. Each measured line carries
   `as_of` (1 to 4 days old; oil up to 12), `pct`, `n` of 250 or more. `http 404` = the app is not 5.268.
   `http 401` = the read secret is not set in the container. A `named` line `NO_DATA … HTTP 404` = that FRED id is
   wrong: mine to correct. `STALE` on oil = FRED's weekly posting is older than 12 days: a fact to record, the
   limit is not moved. `GAP_IN_WINDOW` on an `ADDED` line = a hole in that daily series inside its last 20 bars: a
   finding for the candle repair list, and no word is given meanwhile. A module that is UNKNOWN because its only
   reading is NO_DATA, STALE or GAP is the true state, not a fault of the page.
5. The words themselves (NORMAL / ELEVATED / CRITICAL) are read to him plainly with their numbers; none is a
   signal.

## NOTE FOR THE TERMINAL WINDOW — the Stress Monitor's small box (copy as it is). Written 8 Dec 2026, 22:30 UTC

```
FROM THE PLATFORM WINDOW — 8 Dec 2026. Shyam's decision: the platform makes the Stress Monitor's engine, the Terminal draws the small box per asset. The engine is platform 5.268. STATE AT WRITING: merged, NOT yet on the box — until Shyam runs the update the route answers 404. Do not ship the box before he tells you 5.268 is on the box.

1. THE ROUTE. GET /api/v1/market/stress?symbols=XAUUSD,EURUSD,BTCUSD,NAS100 — same host and same read secret (X-Brain-Secret) as /api/v1/market/candles. Read-only. ONE call for all your symbols (at most 200 names), not one call per symbol. The data is daily and changes a few times a day; the server re-reads its store every 120 s. Ask at most once every 5 minutes.

2. WHAT COMES BACK. "modules": six, in this order: METALS, FOREX, BONDS, CRYPTO, OIL, EQUITIES. "assets": one entry per name you asked, in your order:
   asked, stored_as, module, word, text, display, coverage, driver, as_of, why
   word is one of NORMAL, ELEVATED, CRITICAL, UNKNOWN.
   text is Shyam's sentence: "No unusual stress detected." / "Market pressure increasing." / "Exceptional market dislocation." UNKNOWN's text is "Not measured. This is not Normal: ..."
   display is the word WITH its coverage, e.g. "NORMAL (1 of 2 indicators measured)".
   as_of is the date of the oldest reading behind the word (daily data, 1 to 8 days old).
   driver is the indicator that decided the word (e.g. GOLD_VOL). The word belongs to the MODULE: SILVER reads the METALS word, which can be decided by GOLD's volatility alone — show driver in the tooltip.
   Each module also carries "indicators" (value, as_of, pct, n, history_from, source, state, why, added) and "blind" (the indicators with no reading, and why) — for a tooltip or a detail panel. added=true marks a reading the platform added from its own stored prices (20-day realised volatility); it is not one of the indicators Shyam named.
   The same answer is drawn on the platform page /stress (EVIDENCE menu) — your box and that page must agree word for word.

3. FOUR RULES FOR THE BOX — these are the contract, please confirm each:
   a. UNKNOWN IS NOT NORMAL. Give UNKNOWN its own look (grey, "not measured"). It must never share NORMAL's colour or be left blank. Seven of the eleven named indicators have no source (COMEX, lease rates, FX funding, MOVE, funding, liquidations, inventories), so a module can be UNKNOWN for days. That is the true state, not a fault.
   b. PRINT THE COVERAGE WITH THE WORD. Use "display", or print word + "1/3". A NORMAL that stands on one indicator of three must say so on the box itself, not only in a tooltip.
   c. PRINT THE DATE. Show as_of (or its age in days) on the box or its tooltip. This is yesterday's close, not a live alarm. Do not animate it or sound it as an intraday alert.
   d. NO ANSWER IS NOT A WORD. If the call fails, times out, answers 404 or the name is missing from "assets": show "STRESS: NO ANSWER". Never keep the last word on screen without its age, and never fall back to NORMAL.

4. NAMES. Send your own symbol names; "stored_as" is the platform's name for it (XAUUSD -> GOLD, NAS100 -> US100, BTCUSD -> BTC). A name with module null has no stress module (word UNKNOWN, "why" says so) — show it as UNKNOWN, do not hide the box.

5. IT IS A DISPLAY. Not a signal, not a gate, not an input to anything that decides. The thresholds (90th and 99th percentile of each indicator's own stored history) are the platform's choice for a display and are measured against no outcome. Please do not derive anything from it.

6. WHAT WE ASK BACK: (i) the Terminal version that draws the box; (ii) what your box prints for GOLD, EURUSD, BTC and US100 on its first read, word for word; (iii) how often you call the route.

STILL OWED FROM YOUR SIDE (our note after W15 of 8 Dec): what changed on your side at about 18:27 UTC; since when you ask candles about 5 a second; how many requests you hold in flight to us at once.
```

**Why each rule is in the note:** (a) and (d) are the Freshness Law at the reader's end — the engine can say UNKNOWN
and the screen can still paint it green; (b) because "No unusual stress detected" on one indicator of two is true
only with its coverage beside it; (c) because the newest FRED observation is the previous business day's close.
**Sent or not:** given to Shyam in chat with this commit; whether the Terminal window received it — NOT SEEN.
