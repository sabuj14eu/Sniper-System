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

---

# 9 DEC 2026 — window S, continued

## D5 READ-BACK (his paste, read at 2026-12-09 11:18 UTC; the paste carries no clock of its own)

```
 ✔ Container brotherbot-db-1       Healthy                                                                        13.7s
 ✔ Container brotherbot-sweeper-1  Started                                                                        14.4s
 ✔ Container brotherbot-app-1      Started                                                                        14.4s
app 5.268  sweeper 5.268  head 6033070
```

- **The last line is the expected line, word for word.** App and sweeper answer 5.268 from inside their own
  containers; the checkout's head is `6033070` (the merge of pull request 184).
- **WHEN D5 ran: NOT ON THE PASTE.** Between 22:53 UTC on 8 Dec (the merge) and 11:18 UTC on 9 Dec (read here). M1
  below prints each container's uptime, which dates it.
- **NOT SEEN on this paste:** `running 5.267`, the `app log kept: … QueuePool lines in it … slow pages in it` line,
  the sweeper's memory and restart count before the restart, the pull. The chain is joined with `&&`, so the last
  line could not print unless each succeeded — inference from the block's shape, not a witness. M1 part 1 reads the
  kept file again, so 5.267's own counts are not lost.
- **WHAT THIS DOES NOT SAY:** that the Stress Monitor answers, that its FRED names are right, or that the stall
  stayed away overnight. A version line is not a verdict.

## THE TERMINAL WINDOW'S REPLY OF 9 DEC (pasted by Shyam 11:18 UTC) — read against our two notes of 8 Dec and the Stress note

| their point | our question | read |
|---|---|---|
| 1. nothing changed at 18:27; 2.31.0 restarted their container 17:38:55 UTC | note after W15, point 3 | ANSWERED: not theirs, cause not known there. The fall from about 3,000 to about 1,200 candle reads per 10 minutes at 18:27 stays unexplained by a deploy. "What was deployed before 17:00" is not answered in words; their point 3 is the likelier reason no deploy is needed to explain the rate |
| 2. rate never measured; read from code about 2 a second with no browser, more per open chart | "since when 5 a second" | TWO WITNESSES AGREE ON THE FLOOR: 2 a second = 1,200 per 10 minutes; we counted 989–1,289 per 10 minutes from 18:28 to 18:59. The 2,400–3,850 before and after is above that floor: open charts, or their fault of point 3. How much each: NOT KNOWN until their counter (2.31.1) |
| 3. cache fault: an answer slower than its lifetime (1.5 / 5 / 10 / 15 s) was stored already expired and asked again at once; every caller of an expired key asked us | not asked — their own finding | A FEEDBACK LOOP WITH OUR STALL: the slower we answered, the more they asked. It did not cause the stall (the cause was reproduced without any Terminal) but it loaded it. Fixed in their 2.31.1, not merged, not on the box |
| 4. no limit in flight; usually up to 8; worst several tens on a cold cache | note after W15, point 4 | ANSWERED. Several tens at once can take a worker's 15 connections for an instant; 5.267 makes that instant harmless. No pool number is moved on this |
| 5, 6, 7. their list is their own; RETIRED is printed; no bar is interpolated | answer after W12, points 4–6 | AGREED, nothing owed |
| 8. rules a, b, c, d accepted; one call, at most once in 5 minutes; not built; behind a switch until Shyam says 5.268 is on our box | Stress note | ACCEPTED AS WRITTEN. Still owed by them after they build: the version, the first words for GOLD / EURUSD / BTC / US100, the call rate |

- **THE ORDER THIS IMPOSES (said to Shyam):** their 2.31.1 changes how hard they ask us. The overnight proof of
  5.267 must be read (M1) BEFORE 2.31.1 goes on the box — afterwards the heaviest load may never come back and a
  clean night would prove less.
- **"5.268 is on the box" for the Terminal's switch** is said after M1 part 8 shows the route answering with
  words, not on D5's version line.
- **Theirs, not ours:** "the second Block 2 paste" for their memory fix is the Terminal window's own block; this
  window does not hold its text.

## M1 — the morning read: jobs 1, 2, 4 and the Stress Monitor in ONE paste. Linux box: vmi3221804. Read-only (ONE line)

```
cd /srv/brotherbot && echo "== M1: the morning read (jobs 1, 2, 4 and the Stress Monitor) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)  app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null ; echo "-- 1. the kept logs of the old containers --" ; for f in "$HOME/applog-before-5.267.log" "$HOME/applog-before-5.268.log" ; do if [ -s "$f" ] ; then echo "$f: $(wc -l < "$f") lines, from $(head -1 "$f" | cut -c1-19) to $(tail -1 "$f" | cut -c1-19), QueuePool lines $(grep -cF 'QueuePool limit' "$f"), slow pages $(grep -cF 'SLOW PAGE' "$f")" ; else echo "$f: NOT THERE or empty" ; fi ; done ; echo "-- 2. per HOUR since the app started: all requests, GET market/candles, GET market/stress, answers 5xx, QueuePool lines, SLOW PAGE lines --" ; docker compose logs -t --no-log-prefix app 2>&1 < /dev/null | awk '{ b=substr($1,1,13); seen[b]=1; if (match($0,/HTTP\/1\.[01]" [0-9][0-9][0-9]/)) { t[b]++; if (substr($0,RSTART+RLENGTH-3,1)=="5") e[b]++; if (index($0,"GET /api/v1/market/candles")) m[b]++; if (index($0,"GET /api/v1/market/stress")) st[b]++ } if (index($0,"QueuePool limit")) q[b]++; if (index($0,"SLOW PAGE")) { s[b]++; n++; slow[n]=substr($0,1,200) } } END { for (b in seen) printf "%s  all=%d  market_candles=%d  stress=%d  5xx=%d  queuepool=%d  slow=%d\n", b, t[b], m[b], st[b], e[b], q[b], s[b] | "sort"; close("sort"); print "-- 3. slow pages since the app started: " n+0 " in all; the last 12 --"; for (i=(n>12?n-11:1); i<=n; i++) print slow[i] }' ; echo "-- 4. the sweeper --" ; docker stats --no-stream --format '{{.Name}}  {{.MemUsage}}' brotherbot-sweeper-1 brotherbot-app-1 < /dev/null ; docker inspect -f '{{.Name}} started={{.State.StartedAt}} restarts={{.RestartCount}} memory={{.HostConfig.Memory}} memory+swap={{.HostConfig.MemorySwap}}' brotherbot-sweeper-1 < /dev/null ; docker compose logs --no-log-prefix --since 60m sweeper 2>&1 < /dev/null | grep -E 'SWEEP MEMORY' | tail -4 | cut -c1-200 ; echo "-- 5. the broker link, the bars since the cut of 8 Dec 17:56, the incidents --" ; docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off -c "select user_id, internet_ok as mt5_connected_to_broker, mt5_running, latency_ms, updated_at, date_trunc('second', now() - updated_at) as age from vps_status order by updated_at desc nulls last limit 6" -c "select tf, count(distinct symbol) as symbols, max(ts) as newest_bar, date_trunc('second', now() - max(ts)) as age from candles where ts > now() - interval '1 day' and tf in ('1m','15m') group by tf order by tf" -c "select date_trunc('hour', ts) as hour_utc, count(distinct date_trunc('minute', ts)) as minutes_with_a_1m_bar, count(distinct symbol) as symbols from candles where tf = '1m' and ts >= '2026-12-08 17:00+00' group by 1 order by 1" -c "select public_id, severity, status, check_name, left(title, 60) as title, detected_at, resolved_at from incidents where detected_at > now() - interval '12 hours' or resolved_at is null order by detected_at desc limit 12" < /dev/null ; echo "-- 6. STRESS: the pull, in the sweeper's log since it started --" ; docker compose logs -t --no-log-prefix sweeper 2>&1 < /dev/null | grep -E 'stress monitor|stress pull' | tail -4 | cut -c1-200 ; echo "-- 7. STRESS: the pull's receipts and what is stored --" ; docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off -c "select date_trunc('second', created_at) as pulled_at, status_code, payload::jsonb->>'ok' as ok, payload::jsonb->>'series' as asked, payload::jsonb->>'new' as new_rows, left(payload::jsonb->>'failed', 150) as failed from webhook_logs where endpoint = '/stress/sources' order by id desc limit 3" -c "select series, count(*) as rows, min(period) as oldest, max(period) as newest, max(source) as source from macro_observations where series in ('VIXCLS','BAMLH0A0HYM2','SOFR','IORB','DCOILBRENTEU','DCOILWTICO','DGS10') group by series order by series" -c "select symbol, source, count(*) as daily_bars, min(ts)::date as oldest, max(ts) as newest from candles where tf = '1d' and symbol in ('GOLD','EURUSD','BTC','US100') group by symbol, source order by symbol, source" < /dev/null ; echo "-- 8. STRESS: the route, asked from inside the app --" ; docker compose exec -T app python -c "import httpx; from app.config import get_settings as g; r=httpx.get('http://127.0.0.1:8000/api/v1/market/stress?symbols=XAUUSD,XAGUSD,EURUSD,BTCUSD,NAS100,US30,OIL,NOSUCH', headers={'X-Brain-Secret': g().brain_webhook_secret or 'none'}, timeout=40); b=r.json() if r.status_code==200 else {}; print('stress route: http', r.status_code, 'rule', b.get('rule'), '|', b.get('coverage'), '| computed_at', b.get('computed_at')); [print(' ', m['label'].ljust(9), m['display']) or [print('     ', i['key'].ljust(15), 'ADDED' if i['added'] else 'named', i['state'].ljust(19), 'value', i['value'], 'as_of', i['as_of'], 'age_d', i['age_days'], 'pct', i['pct'], 'n', i['n'], 'from', i['history_from'], '|', (i['why'] or '')[:110]) for i in m['indicators'] if i['source']] for m in b.get('modules', [])]; [print('  asset', a['asked'], '->', a['stored_as'], a['module'], '|', a['display']) for a in (b.get('assets') or [])]" < /dev/null ; echo "== M1 done =="
```

**Correct output:** the clock; one line with branch, head and both versions; the containers; part 1 two lines
(one per kept log); part 2 one line per hour; part 3 the slow pages; part 4 four or more lines; part 5 four
tables; parts 6–8 the Stress Monitor (P2's parts 1–3, word for word); `== M1 done ==`.
**Tested here:** shell syntax; the whole line run end to end against a fake `docker` and `git`, a made-up app log
(requests, a 5xx, a QueuePool line, a SLOW PAGE line across three hours — each counted in its hour), a made-up kept
log, and a throwaway Postgres with made-up rows for all seven queries. Part 8's text is P2's, tested on 8 Dec
against a local copy of the app. **NOT tested:** the docker lines themselves.
**What it hides:** part 2 counts per HOUR, so a ten-minute burst is diluted inside its hour (the QueuePool and
slow counts are still exact); part 3 prints the last 12 slow pages only and cuts each at 200 characters; part 4's
sweep lines are the last 4 of the last hour; part 5's hourly table has NO ROW for an hour with no 1m bar at all — a
missing hour is a hole, not a gap in the printing; table 1 shows the six newest reporter rows.
**How to read it, written before the paste:**
1. Line 3: `branch claude/quirky-davinci-8wvfxd  head 6033070  app 5.268  sweeper 5.268`. `app Up N hours` dates D5.
2. Part 1: the 5.268 file = 5.267's whole run (about 20:43 UTC to D5). `QueuePool lines 0` = no stall in that run.
   Slow pages above 0 are named only in the file. The 5.267 file present = the place to look for the 540 refused
   waits (job 5); `NOT THERE` = that search has no source.
3. Parts 2 and 3 are the proof of the stall fix, on 5.268 (which contains 5.267 unchanged): **`queuepool=0` in every
   hour while `market_candles` is in the thousands or tens of thousands** = no stall. ONE hour with `queuepool`
   above 0 = the fix did not hold: a finding, no pool number is moved. A slow page of about 30 s on a small route
   (`/readyz`, a telemetry door) is the stall's shape; 10–20 s on a heavy page with `queuepool=0` is a slow page of
   its own, recorded with its path. Fewer than about 8 hours of lines = not yet a night: say so, do not conclude.
4. Part 4: sweeper memory after N hours with `restarts=0`. About 600–850 MiB after a night = a plateau. Above
   1,500 MiB, or `restarts` above 0 = a finding.
5. Part 5, table 1: a row under 2 minutes old with `mt5_connected_to_broker = t` = that terminal has its broker
   NOW; `f` = still cut. Table 2: newest 1m bar within about 3 minutes = bars arrive. Table 3: hour by hour since 8
   Dec 17:00 — 60 = a whole hour; the hour of 17:00 should say 56 (the cut at 17:56); missing hours and short hours
   after it are the hole the repair dry run must cover, to the hour (the minutes come from the dry run itself).
   Table 4: INC-0071 `resolved_at` filled = the board saw the link come back.
6. Parts 6–8: P2's reading rules, unchanged (in this file, above).

---

## M1 READ-BACK (his paste; box clock 2026-12-09 11:24:32 UTC)

**The paste is in the conversation; its numbers are quoted here in full where they decide something.**

| rule written before the paste | the paste | read |
|---|---|---|
| 1. branch, head, versions; uptime dates D5 | `branch claude/quirky-davinci-8wvfxd  head 6033070  app 5.268  sweeper 5.268`; app and sweeper `Up 35 minutes`; sweeper `started=2026-12-09T10:48:46` | **D5 ran at about 10:48 UTC on 9 Dec**, not on the night of the merge. So 5.267 ran the whole night |
| 2. the kept logs | `applog-before-5.267.log`: 345,647 lines, 8 Dec 16:09:57 → 20:41:21, QueuePool lines 1100, slow pages 474. `applog-before-5.268.log`: 331,870 lines, 8 Dec 20:42:48 → 9 Dec 10:47:29, **QueuePool lines 0, slow pages 2** | **5.267 ran 14 h 05 m without one QueuePool line.** The run before it: 1,100 in 4 h 31 m. The old log IS on the box (job 5's "540 against 23" has its source). The 2 slow pages of the night are named only in the file: NOT SEEN |
| 3. `queuepool=0` every hour with candles in the thousands; fewer than 8 hours = not a night | on 5.268: 10:48–11:00 `market_candles=1198`, 11:00–11:24 `4022`; queuepool 0, 5xx 0; one slow page `14.5s GET /api/v1/macro/scorecard -> 200` at 11:17:21 | 35 minutes on 5.268: not a night for 5.268, and it does not need one (the night is 5.267's, row above). The Terminal asks at about 1,070–1,640 candle reads per 10 minutes NOW — near its floor of 1,200, not the 3,000–3,850 of the stall's evening. **What the night's load was, hour by hour: NOT SEEN** (the kept file's total line rate was 31 % of the evening's) → M2 part 1. The slow page: a heavy page, queuepool 0, a sync route (it holds a thread, not the loop), during a 108 s sweep (ended 11:18:03) — a slow page of its own, one reading |
| 4. sweeper about 600–850 MiB after a night, restarts 0 | 724.3 MiB / 3 GiB; `restarts=0`; `SWEEP MEMORY` 693 → 745 MB; started 10:48:46 | **JOB 4 IS NOT ANSWERED BY THIS PASTE: the sweeper is 35 minutes old.** D5 recreated it; its reading after the night was printed by D5 ABOVE the tail he pasted (NOT SEEN), and `restarts=0` of a new container says nothing about the night. No table keeps the history (`engineering_checks` keeps the last run only). What is seen: it reaches about 745 MB within 35 minutes — yesterday's level (748–816 MB) is reached fast, which is a level and not a slow creep, on one reading |
| 5.1 broker link | user 4 (MT5 52834417) `t`, 343 ms, 1 m 11 s old; user 14 `t`, 54 s old | **52834417 HAS ITS BROKER AGAIN at 11:23 UTC.** Since when: not on this paste. Users 1 and 2: rows of 25 July, they say nothing about today |
| 5.2 newest bars | 1m 11:22 (2 m 40 s), 15m 11:00, 30 symbols each | bars arrive |
| 5.3 hour of 17:00 should say 56; short hours = holes | 60 in EVERY hour from 8 Dec 17:00 to 9 Dec 02:00; **42 in 03:00 and 58 in 04:00 on 9 Dec**; symbols 21 in the 22:00 hour, 29 in 23:00 and 00:00 | **MY RULE WAS WRONG AND THE COLUMN IS WEAKER THAN I SAID:** it counts a minute as present when ANY of 30 symbols has a bar, so 60 does not say each symbol is whole, and 56 was never to be expected unless every symbol lost the minute. Read strictly: from 17:56 on 8 Dec some symbol has a bar in every minute (filled after the reconnect, or never lost by all: NOT KNOWN). **On 9 Dec 18 minutes of the 03:00 hour and 2 of the 04:00 hour have no bar for ANY symbol: a second hole, new.** 21 / 29 symbols at 22:00–00:00: the daily break of some markets is the likely reading, NOT CHECKED |
| 5.4 INC-0071 resolved | not in the table | **MY FILTER HID IT** (12 hours, or open). Every open incident is printed and it is not among them, so it is resolved — when: NOT SEEN. New: **INC-0074 HIGH `terminal has no broker connection` 03:26:34 → 06:05:36 on 9 Dec (a second cut, 2 h 39 m)**, INC-0075 `candle feed slow` 04:46 → 06:05, and **INC-0073 HIGH, OPEN since 02:14:54: `MT5 and the platform hold different candles`** — the outside witness (the daily comparison on the Windows box) found differences. Its counts are in `compare_reports`: NOT READ → M2 |
| 6–7 stress pull | `stress monitor pulled: 5/5 ok, 9984 new, 0 revised` at 10:51:30; receipt 200, `failed {}`; the five own series hold 784 + 2,529 + 1,960 + 2,167 + 2,544 = 9,984 rows | **THE FIVE FRED NAMES ARE RIGHT** (open since the build: closed). Depth: VIXCLS and DCOILBRENTEU from 12 Dec 2016, SOFR from 2018, IORB from 2021; **BAMLH0A0HYM2 only from 11 Dec 2023** (784 rows: what FRED gives of that series), DCOILWTICO and DGS10 from Oct 2023 (the macro registry's own depth). Daily bars: one source each (`mt5:52834417`), GOLD from 1998, EURUSD 1976, BTC 2011, US100 2012 |
| 8 the route | `http 200 rule stress-monitor-v1 \| 10 of 17 indicators measured`; Metals ELEVATED (1 of 3), Forex NORMAL (1 of 2), Bonds NORMAL (2 of 3), Crypto NORMAL (1 of 3), Oil ELEVATED (2 of 3), Equities ELEVATED (3 of 3); `NOSUCH → UNKNOWN`; `stress=0` in part 2 | **THE STRESS MONITOR WORKS ON THE BOX**: 10 of 17 is every indicator that has a source. Nobody calls the route yet (the Terminal's box is not built) |

**What the words rest on (to say whenever they are shown):**
- Metals ELEVATED = gold's own 20-day volatility at its 93.6th percentile since 2017 — the reading the PLATFORM added;
  COMEX and lease rates have no source. Silver gets the module's word: it is gold's reading.
- Equities ELEVATED = credit spreads 3.63 at the 95.1st percentile **of three years only** (n 783) and US100's
  volatility at the 94.6th of ten years; the VIX itself (23.26, 80.9th) is NORMAL.
- Oil ELEVATED = Brent minus WTI 11.56 $ at the 90.7th percentile (the line is 90), n 767, **8 days old** (as of 1
  Dec; the limit for that series is 12). By a hair, on old data.
- Bonds NORMAL with REPO at the 89.5th: half a point under the line.

**FAULT FOUND IN 5.268, MINE — `as_of` of the six volatility readings is one day too old.** The daily bar stamped
`2026-12-07 22:00+00` is the bar that CLOSED at 22:00 UTC on 8 Dec; the engine dates it by the UTC date it opened, so
the route says `as_of 2026-12-07 age_d 2` for a reading 13 hours old. It errs to the stale side (it can say STALE a
day early, never fresh too long), and the percentile and the word are not touched. Fix = date a daily bar by the last
UTC day it traded in (close minus one second), as release 5.269, with tests. NOT BUILT.

## NOTE FOR THE TERMINAL WINDOW — 9 Dec 2026, 11:35 UTC (given to Shyam to carry)

```
FROM THE PLATFORM WINDOW — 9 Dec 2026, 11:35 UTC. Answer to your reply of 9 Dec.
1. 5.268 IS ON THE PLATFORM'S BOX. Witnessed 11:24 UTC from inside the app: GET /api/v1/market/stress answered 200,
   rule stress-monitor-v1, "10 of 17 indicators measured". First pull 10:51 UTC, 5 of 5 sources. You may build the
   small box; switching it on is Shyam's word, after your 2.31.1.
2. First words at 11:24 UTC, to compare with what your box shows:
   XAUUSD ELEVATED (1 of 3 indicators measured) · XAGUSD ELEVATED (1 of 3 indicators measured) ·
   EURUSD NORMAL (1 of 2 indicators measured) · BTCUSD NORMAL (1 of 3 indicators measured) ·
   NAS100 ELEVATED (3 of 3 indicators measured) · US30 ELEVATED (3 of 3 indicators measured) ·
   OIL ELEVATED (2 of 3 indicators measured) · a name we do not know -> UNKNOWN.
   Show `display` as sent (word WITH coverage), never the word alone. Our log counts 0 calls to that route so far.
3. A fault of ours you will see: `as_of` of the six volatility readings is the UTC date the daily bar OPENED, so it
   reads one day too old (2026-12-07 for a bar that closed 8 Dec 22:00 UTC). A fix is coming; no field changes name
   or shape. The FRED readings' `as_of` is right.
4. Your points 1-7: read, nothing more asked. Your floor of 2 reads a second agrees with what we counted from 18:28
   to 18:59 on 8 Dec (989-1,289 per 10 minutes). Today at 11:00-11:24 UTC we count about 1,640 per 10 minutes.
5. Our night: 5.267 ran 14 h 05 m (8 Dec 20:42 -> 9 Dec 10:47 UTC) with 0 QueuePool lines; the run before it had
   1,100 in 4.5 hours. Your 2.31.1 can go on the box when Shyam says: our proof no longer waits for it.
6. Still owed by you after you build the box: your version, the first words you show for GOLD / EURUSD / BTC /
   US100, and how often you call the route.
```

## M2 — the night of 5.267 hour by hour, the incidents and the holes, and what S4's rows say. Linux box: vmi3221804. Read-only (ONE line)

```
cd /srv/brotherbot && echo "== M2: the night of 5.267 hour by hour, the incidents, the holes, and what the rows of S4 say ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; f="$HOME/applog-before-5.268.log" ; echo "-- 1. the run of 5.267, per HOUR, from $f: all requests, GET market/candles, answers 5xx, QueuePool lines, SLOW PAGE lines --" ; if [ -s "$f" ] ; then awk '{ b=substr($1,1,13); seen[b]=1; if (match($0,/HTTP\/1\.[01]" [0-9][0-9][0-9]/)) { t[b]++; if (substr($0,RSTART+RLENGTH-3,1)=="5") e[b]++; if (index($0,"GET /api/v1/market/candles")) m[b]++ } if (index($0,"QueuePool limit")) q[b]++; if (index($0,"SLOW PAGE")) { s[b]++; n++; slow[n]=substr($0,1,200) } } END { for (b in seen) printf "%s  all=%d  market_candles=%d  5xx=%d  queuepool=%d  slow=%d\n", b, t[b], m[b], e[b], q[b], s[b] | "sort"; close("sort"); print "slow pages in this file: " n+0 "; the last 6:"; for (i=(n>6?n-5:1); i<=n; i++) print slow[i] }' "$f" ; else echo "NOT THERE or empty" ; fi ; echo "-- 2. incidents of the last 48 hours and every open one; 3. what the open ones say; 4. the outside witness, newest 6 reports; 5. 1m bars per symbol on 7, 8 and 9 Dec; 6. BTC 1m: every hole since 8 Dec 00:00 UTC --" ; docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off -c "select public_id, severity, status, check_name, service, date_trunc('second', detected_at) as detected, date_trunc('second', resolved_at) as resolved, date_trunc('second', coalesce(resolved_at, now()) - detected_at) as lasted from incidents where detected_at > now() - interval '48 hours' or resolved_at is null order by detected_at" -c "select public_id, left(evidence, 500) as evidence from incidents where resolved_at is null order by detected_at" -c "select id, date_trunc('second', received_at) as received, mt5_login, by_admin, tool_version as tool, left(windows::text, 70) as windows, series, n_match, n_differences as n_diff, n_not_compared as n_not, bars_compared, identical, missing, extra, different, shifted, clock_status as clock, verdict from compare_reports order by id desc limit 6" -c "select symbol, count(*) filter (where ts >= '2026-12-07+00' and ts < '2026-12-08+00') as bars_1m_7dec, count(*) filter (where ts >= '2026-12-08+00' and ts < '2026-12-09+00') as bars_1m_8dec, count(*) filter (where ts >= '2026-12-09+00') as bars_1m_9dec_so_far, count(distinct source) as sources from candles where tf = '1m' and ts >= '2026-12-07+00' group by symbol order by symbol" -c "select prev + interval '1 minute' as first_missing_minute, ts - interval '1 minute' as last_missing_minute, (extract(epoch from ts - prev) / 60)::int - 1 as minutes_missing from (select ts, lag(ts) over (order by ts) as prev from (select distinct ts from candles where symbol = 'BTC' and tf = '1m' and ts >= '2026-12-08+00') d) g where ts - prev > interval '1 minute' order by 1 limit 60" < /dev/null ; echo "-- 7. STOCK HUNTER S4 (group D, regime H). Tables in order: a the runs, b the data they read, c the split, d do the repeated runs agree, e the control H0 (newest run), f the seven scans (newest run, four costs each), g why at the dearest cost, h the verdict words of every row, i the holdout --" ; echo "backtests running: $(docker compose top stockhunter < /dev/null 2>&1 | grep -c stock_hunter_backtest)" ; docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off -c "select date_trunc('second', min(written_at)) as first_written, date_trunc('second', max(written_at)) as last_written, count(*) as rows, count(distinct written_at) as run_stamps, count(distinct cost_pass) as cost_passes, count(distinct variant) as variants_with_h0, string_agg(distinct status, ',') as status, left(git_commit, 10) as code, config_version as config, registry_hash as registry, data_fingerprint->>'hash' as data, left(note, 30) as note from sh_research_runs where regime = 'H' and \"group\" = 'D' group by 8, 9, 10, 11, 12 order by 1" -c "select distinct data_fingerprint->>'hash' as data, data_fingerprint#>>'{calendar,from}' as first_session, data_fingerprint->>'last_session_read' as last_session_read, data_fingerprint#>>'{calendar,sessions}' as sessions, data_fingerprint->>'calendar_holes_n' as calendar_holes, data_fingerprint->>'symbols_read' as symbols_read, data_fingerprint->>'symbols_with_history' as with_history, data_fingerprint->>'eligible_name_days' as eligible_name_days, data_fingerprint->>'capped_before_23x5' as capped_before_23x5 from sh_research_runs where regime = 'H' and \"group\" = 'D'" -c "select distinct left(splits::text, 600) as splits from sh_research_runs where regime = 'H' and \"group\" = 'D'" -c "select count(*) as variant_and_cost_cells, count(*) filter (where k = 1) as same_answer_in_every_run, count(*) filter (where k > 1) as answers_differ, min(runs) as fewest_runs, max(runs) as most_runs from (select cost_pass, variant, count(distinct md5(result::text)) as k, count(*) as runs from sh_research_runs where regime = 'H' and \"group\" = 'D' group by 1, 2) t" -c "select r.cost_pass, r.result#>>'{H0,train,ALL,n}' as train_n, r.result#>>'{H0,train,ALL,win_rate_pct}' as train_win_pct, r.result#>>'{H0,train,ALL,mean_r}' as train_mean_r, '[' || coalesce(r.result#>>'{H0,train,ALL,ci_lo}', 'none') || ', ' || coalesce(r.result#>>'{H0,train,ALL,ci_hi}', 'none') || ']' as train_interval_95, r.result#>>'{H0,train,ALL,profit_factor}' as train_pf, r.result#>>'{H0,validation,ALL,n}' as val_n, r.result#>>'{H0,validation,ALL,win_rate_pct}' as val_win_pct, r.result#>>'{H0,validation,ALL,mean_r}' as val_mean_r, '[' || coalesce(r.result#>>'{H0,validation,ALL,ci_lo}', 'none') || ', ' || coalesce(r.result#>>'{H0,validation,ALL,ci_hi}', 'none') || ']' as val_interval_95, r.result#>>'{H0,validation,ALL,profit_factor}' as val_pf, r.result#>>'{H0,validation,ALL,max_drawdown_r}' as val_max_dd_r, r.result#>>'{H0,validation,ALL,mean_cost_r}' as val_cost_r from sh_research_runs r where r.regime = 'H' and r.\"group\" = 'D' and r.written_at = (select max(x.written_at) from sh_research_runs x where x.regime = 'H' and x.cost_pass = r.cost_pass) and r.variant = 'H0' order by array_position(array['s5_c0','s5_c05','s10_c0','s10_c05'], r.cost_pass::text)" -c "select r.cost_pass, replace(r.variant, '_STANDALONE', '') as scan, r.result#>>'{cells,train,ALL,n}' as train_n, r.result#>>'{cells,train,ALL,mean_r}' as train_mean_r, r.result#>>'{cells,train,ALL,ci_lo}' as train_low, r.result#>>'{cells,validation,ALL,n}' as val_n, r.result#>>'{cells,validation,ALL,win_rate_pct}' as val_win_pct, r.result#>>'{cells,validation,ALL,mean_r}' as val_mean_r, '[' || coalesce(r.result#>>'{cells,validation,ALL,ci_lo}', 'none') || ', ' || coalesce(r.result#>>'{cells,validation,ALL,ci_hi}', 'none') || ']' as val_interval_95, r.result#>>'{cells,validation,ALL,profit_factor}' as val_pf, r.result#>>'{vs_H0,validation,ALL,mean_r}' as val_mean_minus_h0, r.result#>>'{holm_adjusted_p,ALL}' as holm_p, r.result#>>'{verdict,ALL,word}' as verdict from sh_research_runs r where r.regime = 'H' and r.\"group\" = 'D' and r.written_at = (select max(x.written_at) from sh_research_runs x where x.regime = 'H' and x.cost_pass = r.cost_pass) and r.variant <> 'H0' order by r.variant, array_position(array['s5_c0','s5_c05','s10_c0','s10_c05'], r.cost_pass::text)" -c "select replace(r.variant, '_STANDALONE', '') as scan, r.result#>>'{verdict,ALL,word}' as verdict, left(r.result#>>'{verdict,ALL,why}', 110) as why_at_the_dearest_cost, r.result#>>'{cells,validation,ALL,plans}' as val_plans, r.result#>>'{cells,validation,ALL,unfilled}' as val_unfilled, r.result#>>'{cells,validation,ALL,stop_and_target_same_bar}' as val_same_bar, r.result->>'blocked_overlap' as blocked_overlap from sh_research_runs r where r.regime = 'H' and r.\"group\" = 'D' and r.written_at = (select max(x.written_at) from sh_research_runs x where x.regime = 'H' and x.cost_pass = r.cost_pass) and r.variant <> 'H0' and r.cost_pass = 's10_c05' order by r.variant" -c "select coalesce(result#>>'{verdict,ALL,word}', '(control H0: no verdict)') as verdict, count(*) as rows_of_every_run, count(*) filter (where (result::jsonb) ? 'holdout') as rows_with_a_holdout_part from sh_research_runs where regime = 'H' and \"group\" = 'D' group by 1 order by 2 desc" -c "select count(*) as holdout_spends_in_all, count(*) filter (where experiment_id like '%|H|%') as of_regime_h, max(spent_at) as newest from sh_research_holdout_spends" < /dev/null ; echo "== M2 done =="
```

**Correct output:** the clock; part 1 one line per hour of 8 Dec 20:00 → 9 Dec 10:00 and the 2 slow pages; then five
tables (incidents; what the open ones say; six comparison reports; one line per symbol; BTC's holes); part 7 one line
`backtests running: 0` and nine tables; `== M2 done ==`.
**Tested here:** shell syntax; the whole line run end to end against a made-up kept log, a fake `docker`, and a
throwaway Postgres whose tables were created FROM THE MODELS (`incidents`, `compare_reports`, `candles`,
`sh_research_runs`, `sh_research_holdout_spends`), the research rows built with the real `cell`, `holm` and `verdict`
functions in the shape `run_h` writes (three runs × four cost passes × seven scans + H0 = 96 rows), BTC bars with
three holes cut out (each one printed, to the minute). **NOT tested:** the two docker lines themselves; real rows.
**What it hides:** part 1 is per hour (the QueuePool and slow counts are exact) and prints the last 6 slow pages;
table 3 cuts the evidence at 500 characters; table 4 shows six reports; table 5 counts bars, it does not say which
minutes; table 6 lists BTC's holes only (60 at most) — the other 29 symbols' minutes come from the repair tool's dry
run; part 7 prints the ALL cell only (the plan is long-only: BUY is ALL and SELL is empty), not the median, the
scans' drawdown or the by-market-regime cut, and tables e–g read the NEWEST run of each cost pass.
**How to read it, written before the paste:**
1. Part 1: `queuepool=0` in every hour is already known from the total. The column to read is `market_candles`:
   hours at 18,000 or more (3,000 per 10 minutes) = 5.267 held at the load of the stall's evening; hours near 7,000
   (the Terminal's floor) = it held at the load that came, and the proof at the heavy load stays the reproduction of
   8 Dec. Either is said as it is. The two slow pages: about 30 s on a small route = the stall's shape, a finding.
2. Table 2: INC-0071's `resolved` = when the cut of 8 Dec ended; INC-0074 = the cut of 9 Dec.
3. Tables 3 and 4, the outside witness: `missing` = bars MT5 holds and the platform does not (what a repair would
   insert); `different` = same minute, other prices; `extra` = ours only. **`shifted` above 0 or `clock` not AGREE =
   a clock question, not a hole: no repair is planned on it** (A CLOCK NEEDS TWO WITNESSES). `by_admin = f` = the
   board does not judge that row.
4. Table 5: a symbol with fewer bars on 8 Dec than on 7 Dec by N = about N minutes short. A size, not a proof: two
   days are never equal to the minute.
5. Table 6: BTC trades every minute, so every row is a hole. Expected: 8 Dec 09:53–09:58. A row from 17:56 on 8 Dec =
   the cut was never filled; no such row = the reporter filled it after the reconnect. 9 Dec 03:xx and 04:xx.
6. Part 7. a: `rows 96` with `run_stamps 12` = THREE runs of four cost passes (8 rows each: seven scans + the control
   H0), not one run of 24 — group D has seven standalone scans. b: what was read; `capped_before_23x5 true` = no bar
   after the 23/5 start of 6 Dec. d: `answers_differ 0` = the same data and seed gave the same answer each time;
   above 0 = a finding before any verdict is read. e: the control = the same plan on every admitted name, the bar a
   scan must clear. f: the verdict of each scan at each cost. **CANDIDATE** needs n ≥ 20 in train and validation, the
   95 % interval above 0 in both, PF ≥ 1.3 after costs, Holm p < 0.05 across the whole registry (120 tests) AND a
   validation low above H0's mean. **NO EDGE and INCONCLUSIVE are full results.** `val_win_pct` is printed and is
   never a target. i: `holdout_spends` 0 of regime H = the holdout is sealed.
7. Not in the rows, from the code: the universe is today's admitted list, delisted names absent (survivorship bias,
   which flatters every number here, the control included).

---

## M2 READ-BACK (his paste; box clock 2026-12-09 11:31:27 UTC)

**JOB 1 — THE STALL FIX: PROVEN BY HIS RULE** ("every line `queuepool=0` with the Terminal reading in the thousands").

| hours (UTC) | `market_candles` per hour | per 10 minutes | queuepool |
|---|---|---|---|
| 8 Dec 20:42–21:00 | 4,063 in 17 min | about 2,360 | 0 |
| 21:00 / 22:00 / 23:00 | 16,122 / **19,067** / 16,804 | 2,690 / **3,180** / 2,800 | 0 |
| 9 Dec 00:00 → 10:47 (eleven hours) | 6,420 – 7,288 | 1,070 – 1,215 | 0 |

- **Three hours at the load of the stall's evening** (the stall of 18:20 came at 3,000–3,850 per 10 minutes; the
  22:00 hour is over my line of 18,000) **and eleven hours at the Terminal's floor: no QueuePool line in any of
  them.** Before 5.267 the same evening load gave 5 and 11 QueuePool lines within the 17:00 hour.
- **The Terminal's own number is confirmed by ours:** it said its floor is 2 reads a second with no browser = 7,200
  an hour; we counted 6,420–7,288 in every hour from 00:00. The evening's higher rate ended at 00:00 UTC: open
  charts (or its cache fault), as it said.
- The two slow pages: `10.9s GET /live` at 20:53:02 and `14.0s GET /api/v1/news/calendar` at 21:17:19 — both heavy
  pages, both in the loaded hours, neither 30 s, queuepool 0. Not the stall's shape. One `5xx` in the 09:00 hour:
  which route, NOT SEEN.
- **WHAT THE PASTE HIDES:** an hour's average; the heaviest 10 minutes inside 22:00 is not seen.
- **No pool number was moved.**

**JOB 2 — what is broken, counted by the outside witness (report 7, 02:14 UTC on 9 Dec, tool 1.1.1, by an admin's key):**

- 300 series (30 symbols × 1m, 15m, 1h, 4h, 1d × two windows), 295,106 bars compared: **294,927 identical, MISSING
  154, DIFFERENT 25, EXTRA 0, SHIFTED 0, clock AGREE**, 28 series differ. (154 + 25 + 294,927 = 295,106: the counts
  agree with themselves.) **No clock question: these are holes and 25 bars with other prices.** The five reports
  before it (4 → 8 Dec) are all MATCH, 300 of 300, missing 0.
- **So everything the witness found was made on 8 Dec**, and **"BNB 15m of 4–5 Dec" is NOT a hole against MT5:**
  15m is one of the witness's timeframes and three reports whose window held 4–5 Dec say MATCH. What the platform
  lacks there MT5 lacks too. It leaves the repair list unless the dry run says otherwise.
- **BTC, to the minute (it trades every minute):** 8 Dec 09:53–09:57 (5 minutes) and 21:59 (1); **nothing from
  17:56 — the cut of 8 Dec (INC-0071, 17:57:23 → 18:43:34, 46 minutes) was filled by the reporter after the
  reconnect.** BTC's count agrees: 1,434 = 1,440 − 6.
- **9 Dec, new: BTC lacks 03:25 → 04:21, 57 minutes** (INC-0074, 03:26:34 → 06:05:36). The other symbols' counts say
  the same size (FX 634 of 691 minutes so far = 57 short). The cut lasted 2 h 39 m and only its first 57 minutes
  are missing: the reporter sent the last ~100 one-minute bars again when it came back — **read from the two cuts'
  sizes, NOT read in the reporter's code.** The witness has not counted this hole yet (its report was 02:14); the
  report of 10 Dec will, at about 57 × 30 bars.
- **THE REPAIR LIST NOW:** 8 Dec, 1m (and whatever the witness's 28 series name): 154 missing + 25 different. 9 Dec,
  1m, 03:25–04:21: after the day is over (10 Dec). The bars themselves are named only in `compare_daily.txt` on the
  Windows box: NOT READ.
- Per-symbol counts 7 Dec against 8 Dec (VIX −83, ADA −57, DOT −37, AAPL +14, NVDA +188): thin markets, a size and
  not a hole; the witness's 154 for all 300 series is the measure.

**JOB 3 — WHAT S4'S ROWS SAY: NO EDGE. A full result.**

- **The run:** 96 rows = THREE runs (12 stamps, 16:23:39 → 16:47:41 UTC on 8 Dec) × four cost passes × (seven scans +
  the control). **All three gave the same answer in every one of the 32 cells** (`answers_differ 0`). COMPLETE.
  Code stamp `unknown-in-container (app version …)`: the container has no git, so the rows name the version, not a
  commit — config `d019b23500e2`, registry `03fc9c259950`, data `6ee5bc3d3d2e`.
- **The data:** daily bars 30 Nov 2021 → 4 Dec 2026, 1,259 sessions, no calendar hole, 1,724 names read, 1,677 with
  history, 1,277,278 eligible name-days; nothing after the 23/5 start. Train 12 Dec 2022 → 2 May 2025; validation 6
  May 2025 → 19 Feb 2026; **holdout 23 Feb → 4 Dec 2026: sealed, 0 spends.**
- **The plan every row trades** (long only): buy stop above the scan day's high, stop at its low, targets 1 R and
  2 R, filled the next session or not at all, out after 5 sessions.
- **The control (that plan on a sample of every admitted name, no scan): it LOSES.** Validation n 12,631: −0.13 R a
  trade at the cheapest cost, −0.19 R at the dearest, PF 0.80 → 0.72, wins 38 %, the whole 95 % interval under 0.
  Costs alone are 0.08–0.14 R a trade.
- **The seven scans, validation, cheapest → dearest cost:**

| scan | n | mean R a trade | 95 % interval (cheapest) | PF | against the control | word |
|---|---|---|---|---|---|---|
| D1 UPTREND | 16,641 | −0.10 → −0.16 | [−0.162, −0.038] | 0.84 → 0.77 | +0.03 | NO EDGE: loses |
| D2 KNOCKING | 7,783 | −0.09 → −0.14 | [−0.139, −0.040] | 0.85 → 0.76 | +0.04 | NO EDGE: loses |
| D3 QUIET | 2,306 | −0.44 → −0.53 | [−0.583, −0.267] | 0.49 → 0.42 | −0.31 | NO EDGE: loses, worse than no scan |
| D4 TIGHTEST | 0 (train 1) | — | — | — | — | INCONCLUSIVE: it never fired |
| D5 RS | 30,988 | −0.06 → −0.12 | [−0.123, −0.001] | 0.90 → 0.82 | +0.07 | NO EDGE: loses |
| D6 ALARM | 2,691 | −0.01 → −0.04 | [−0.065, +0.042] | 0.97 → 0.90 | +0.12 → +0.15 | NO EDGE: cannot be told from zero |
| D7 SURFERS | 30,026 | −0.13 → −0.19 | [−0.187, −0.065] | 0.80 → 0.72 | 0.00 | NO EDGE: loses, same as no scan |

- **Plainly:** no scan makes this plan pay. Five lose with the whole interval under zero in train AND validation;
  the best, D6 (the breakout alarm), is 0.12–0.15 R better than no scan and still not above zero at any cost; D7 is
  the control. Holm p is 1.0 everywhere. Nothing may spend the holdout. Survivorship (today's list, no delisted
  names) flatters every number, the control included — so the truth is no better than this.
- **What the rows do NOT say:** that the scans are useless as FILTERS. Four of them pick slightly better than no
  scan (+0.03 to +0.15 R). That is a note, one population, with this one plan: a hypothesis, never a rule.
- **TWO THINGS FOUND WHILE READING, neither changed (frozen research code; his decision):**
  1. **The sentence is wrong for five scans.** The rows say `the 95 % interval of net expectancy reaches 0
     (validation [-0.217, -0.093])`. That interval does not reach 0: it is wholly below it. One word, NO EDGE, and
     one sentence carry two facts — "cannot be told from zero" (D6) and "loses, with confidence" (the other five).
     The verdict is right; its reason is worded for the first case only (`stats.verdict`: `ci_lo <= 0`).
  2. **D4 TIGHTEST cannot fire as written.** The code makes it scans 1 AND 2 AND 3 on the same day plus the
     narrowest range of 7. Scan 2 wants the day's volume ABOVE its 20-day average; scan 3 wants it BELOW half its
     50-day average. One trade in 3.4 years of 1,677 names. INCONCLUSIVE here is not "a rare pattern", it is a rule
     that contradicts itself — or my reading of his wording of 5 Nov ("an intersection") is wrong and it meant ANY
     of the three. NOT KNOWN which; a change is a new registered variant, his call.
- **No win-rate target is built.** The win rates are printed (28–44 %) and decide nothing.

**JOB 4:** not in this paste. The sweeper is recreated again by D6 (5.269); a read on the morning of 10 Dec has a
night behind it if nothing restarts it after D6.

---

## D6 — update the box to 5.269 (his word, 9 Dec: "Build and marge then give final update command for box"). Linux box: vmi3221804. RESTARTS app and sweeper (ONE line)

**Witnessed live before this command was written (M1 11:24:32 and M2 11:31:27 UTC, his pastes):** branch
`claude/quirky-davinci-8wvfxd`, head `6033070`, app 5.268, sweeper 5.268, the route answering. The block checks the
branch and the running version again itself and stops if either is not that.

```
cd /srv/brotherbot && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running $v" && { [ "$v" = "5.268" ] || [ "$v" = "5.269" ] ; } && { [ "$v" = "5.269" ] || docker compose logs -t --no-log-prefix app > "$HOME/applog-before-5.269.log" 2>&1 < /dev/null ; } && echo "app log kept: $(wc -l < "$HOME/applog-before-5.269.log") lines in $HOME/applog-before-5.269.log   QueuePool lines in it: $(grep -cF 'QueuePool limit' "$HOME/applog-before-5.269.log")   slow pages in it: $(grep -cF 'SLOW PAGE' "$HOME/applog-before-5.269.log")" && docker stats --no-stream --format '{{.Name}}  {{.MemUsage}}' brotherbot-sweeper-1 < /dev/null && docker inspect -f '{{.Name}} started={{.State.StartedAt}} restarts={{.RestartCount}}' brotherbot-sweeper-1 < /dev/null && git pull --ff-only && grep -q 'VERSION = "5.269"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 60 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && echo "-- the stress route after the update: every as_of of a volatility reading must be one day later than before --" && docker compose exec -T app python -c "import httpx; from app.config import get_settings as g; r=httpx.get('http://127.0.0.1:8000/api/v1/market/stress?symbols=XAUUSD,XAGUSD,EURUSD,BTCUSD,NAS100,US30,OIL,NOSUCH', headers={'X-Brain-Secret': g().brain_webhook_secret or 'none'}, timeout=40); b=r.json() if r.status_code==200 else {}; print('stress route: http', r.status_code, 'rule', b.get('rule'), '|', b.get('coverage'), '| computed_at', b.get('computed_at')); [print(' ', m['label'].ljust(9), m['display']) or [print('     ', i['key'].ljust(15), 'ADDED' if i['added'] else 'named', i['state'].ljust(19), 'value', i['value'], 'as_of', i['as_of'], 'age_d', i['age_days'], 'pct', i['pct'], 'n', i['n'], 'from', i['history_from'], '|', (i['why'] or '')[:110]) for i in m['indicators'] if i['source']] for m in b.get('modules', [])]; [print('  asset', a['asked'], '->', a['stored_as'], a['module'], '|', a['display']) for a in (b.get('assets') or [])]" < /dev/null
```

**It is D5 with the numbers moved** (5.268 → 5.269, the kept log is `applog-before-5.269.log`) **and one read
added at the end**: the stress route asked from inside the app (M1's part 8, the text that ran on the box at 11:24).
**What it does, in order:** refuses on another branch; refuses unless the app runs 5.268 or 5.269; keeps the app's
whole log in `$HOME/applog-before-5.269.log` (not on a second run); prints the sweeper's memory and start time;
`git pull --ff-only`; refuses unless the pull brought 5.269; builds app (no cache) and sweeper; restarts BOTH; waits
60 s; prints the versions; asks the route.
**Correct output:** `running 5.268` · `app log kept: N lines …   QueuePool lines in it: 0   slow pages in it: 1 or
more` · the sweeper's two lines · the pull · the build · three `Started` lines · **`app 5.269  sweeper 5.269  head
<7 characters>`** · `stress route: http 200 … 10 of 17 indicators measured` · and on every line marked `ADDED` from
the candle table (`GOLD_VOL`, `EURUSD_VOL`, `BTC_VOL`, `US100_VOL`) **`as_of 2026-12-08 … age_d 1`** where M1 showed
`2026-12-07 … age_d 2` (after 22:00 UTC today: `2026-12-09 … age_d 0`). `value`, `pct` and `n` of those four lines
must be the SAME numbers as in M1 (1.74357 / 93.6 / 2563 for gold) unless a new daily bar has closed. `YIELD_VOL`,
`WTI_VOL` and the five named readings do not move at all.
**Tested here:** shell syntax; five runs against a fake `docker` and `git` — from 5.268 (every line above printed,
exit 0); a second run on 5.269 (the kept log is not overwritten); on another branch (stops, nothing done); with 5.267
running (stops after `running 5.267`); when the pull brings no 5.269 (stops before the build, the box stays on
5.268). **NOT tested:** the real docker and git.
**What it hides:** the build's own output is long and not read; `sleep 60` is a wait, not a check; the route read
prints only indicators that have a source.
**JOB 4 after this:** the sweeper is new again. The memory read on the morning of 10 Dec has a night behind it if
nothing restarts it before.

---

## D6 READ-BACK (his paste, read 11:57 UTC; the route's own stamp is 11:56:07 UTC) — 5.269 IS ON THE BOX AND THE DATE FAULT IS GONE

- **`app 5.269  sweeper 5.269  head dde4120`** — the expected line, word for word. Pull request 185 merged 11:50 UTC
  on his word ("Build and marge"); `pytest -q` 2878 passed, 50 skipped; CI green.
- **The four candle readings moved one day and nothing else moved:**

| reading | M1 (5.268, 11:24) | D6 (5.269, 11:56) | value / pct / n |
|---|---|---|---|
| GOLD_VOL | `as_of 2026-12-07 age_d 2` | `as_of 2026-12-08 age_d 1` | 1.74357 / 93.6 / 2563 — the same |
| EURUSD_VOL | 2026-12-07, 2 | 2026-12-08, 1 | 0.288345 / 16.6 / 2577 — the same |
| BTC_VOL | 2026-12-07, 2 | 2026-12-08, 1 | 4.325873 / 79.8 / 3263 — the same |
| US100_VOL | 2026-12-07, 2 | 2026-12-08, 1 | 2.26499 / 94.6 / 2565 — the same |

  `history_from` moved with them (2017-01-02 → 2017-01-03): the same bars under the right date. REPO, YIELD_VOL,
  SPREADS, WTI_VOL, VIX, CREDIT_SPREADS: not one character changed. The six module words and the eight asset lines:
  unchanged.
- **NOT SEEN on this paste (the tail only, as with D5):** `running 5.268`, the kept-log line, the sweeper's two
  lines, the pull, the build. The `&&` chain could not reach the last lines unless each succeeded: inference from
  the block's shape, not a witness.
- **The block's own heading was loose** ("every as_of of a volatility reading"): four move, the two FRED-based
  volatility readings do not. Said to him before the paste.
- **JOB 4:** the sweeper was recreated at about 11:55 UTC on 9 Dec. Read it on the morning of 10 Dec.

## THE TERMINAL WINDOW'S ANSWER TO THE NOTE OF 11:35 (pasted by Shyam with D6) — read

| their point | read |
|---|---|
| 1. box BUILT, Terminal 2.32.0 (carries 2.31.1), pull request 63, draft; not merged, not on the box; switched ON by his word | noted. It will show at their next merge + update. 2.31.1 comes with it: our proof of 5.267 is closed, nothing waits |
| 2. built from our code and a fixture; not seen against the real route | honest. The first real answer is their first test (as 5.268's was ours) |
| 3. rules a–d kept; prints `display`, then "as of <as_of> (<n> d old)"; UNKNOWN grey "not measured"; a failed call / 404 / missing name / unknown word → "STRESS: NO ANSWER", the last word not kept | AGREED, and better than asked: no stale word survives a failed call. **One thing to tell them:** an asset's `as_of` is the OLDEST measured reading of its module, and the asset carries no age of ours — their "(n d old)" is their own arithmetic on that date. So US100 reads "as of 2026-12-07" (the VIX and credit spreads) although its own volatility is of 8 Dec, and OIL "as of 2026-12-01" |
| 4. one request for all names, at most once in 5 minutes, only while a page is open | AGREED. Our answer is cached 120 s per worker; at most 200 names a request |
| 5. names sent as theirs (GOLD, SILVER, US100, BTC, EURUSD …) | CHECKED HERE against `stress_monitor.module_of` with the 30 names our candle table holds: all 30 map (8 equities incl. VIX, ANT, AAPL, NVDA; 8 crypto; 11 forex incl. DXY; GOLD, SILVER; OIL). None would read UNKNOWN. A name outside those 30: NOT CHECKED |
| 6. the date prints as sent | 5.269 is on our box since 11:56 UTC: the four candle readings now say 2026-12-08 |
| 7. owed: the first words on their box | still owed. Ours at 11:56 UTC: GOLD ELEVATED (1 of 3), EURUSD NORMAL (1 of 2), BTC NORMAL (1 of 3), US100 ELEVATED (3 of 3) |

**NOTE FOR THE TERMINAL WINDOW — 9 Dec 2026 (given to Shyam):**

```
FROM THE PLATFORM WINDOW — 9 Dec 2026, 11:57 UTC. Answer to your note on 2.32.0.
1. All seven points read; nothing asked back. "STRESS: NO ANSWER" with the last word dropped is the right rule.
2. 5.269 is on our box since 11:56 UTC: the as_of fault is fixed. GOLD_VOL, EURUSD_VOL, BTC_VOL, US100_VOL now say
   as_of 2026-12-08 (were 2026-12-07); no value, percentile or word moved; no field renamed.
3. One thing your "(n d old)" line should know: an asset's as_of is the OLDEST measured reading of its module, and
   the asset carries no age from us. So today US100 / US30 read as_of 2026-12-07 (VIX and credit spreads), OIL
   as_of 2026-12-01 (the oil prices come a week late from their source), GOLD / EURUSD / BTC as_of 2026-12-08.
   That is correct, not a fault: the word is only as fresh as its oldest part.
4. Your names: we ran the 30 names our candle table holds through the mapping; all 30 get a module, none reads
   UNKNOWN (VIX, ANT, AAPL, NVDA -> Equities; DXY -> Forex). A name outside those 30 is not checked.
5. Our words at 11:56 UTC, to hold against your first screen: GOLD ELEVATED (1 of 3 indicators measured) ·
   EURUSD NORMAL (1 of 2 indicators measured) · BTC NORMAL (1 of 3 indicators measured) ·
   US100 ELEVATED (3 of 3 indicators measured). They can change at the next daily close (22:00 UTC).
6. Still owed by you after your update: the first words your box shows for those four.
```

## W16 — the Windows VPS (the box of MT5 52834417, `C:\brotherbot`). PowerShell. Read-only (ONE line). NOT TESTED HERE: this container has no PowerShell

```
$d='C:\brotherbot'; "== W16: before the repair dry run (read-only) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; "-- 1. the tool files --"; foreach($f in 'mt5_repair.py','mt5_compare.py','mt5_reporter.py'){ if(Test-Path "$d\$f"){ $f+'  sha256 '+(Get-FileHash "$d\$f" -Algorithm SHA256).Hash.ToLower()+'  written '+(Get-Item "$d\$f").LastWriteTimeUtc.ToString('yyyy-MM-dd HH:mm')+' UTC' } else { $f+'  NOT THERE' } }; "-- 2. the tasks --"; foreach($t in 'BBRepair','BBCompareDaily'){ $t; schtasks /Query /TN $t /V /FO LIST 2>&1 | Select-String 'Status|Last Run Time|Last Result|Next Run Time|Task To Run' | ForEach-Object { '  '+$_.Line } }; "-- 3. the repair run file as it is now --"; if(Test-Path "$d\repair_run.cmd"){ Get-Content "$d\repair_run.cmd" } else { 'repair_run.cmd NOT THERE' }; "-- 4. the daily comparison: when written, its headings, every series that differs, every bar it names --"; $c="$d\compare_daily.txt"; if(Test-Path $c){ 'written '+(Get-Item $c).LastWriteTimeUtc.ToString('yyyy-MM-dd HH:mm')+' UTC'; $b=Get-Content -Encoding UTF8 $c; $b | Select-String '^mt5_compare|WINDOW:|^series |^bars compared|CLOCK:|OVERALL VERDICT|NOT COMPARED|^report:|^exit code|DIFFERENCES|^\s+(MISSING|EXTRA|DIFFERENT|SHIFTED)\s+(20|\.\.\.)' | ForEach-Object { $_.Line }; 'shown from '+$b.Count+' lines' } else { 'compare_daily.txt NOT THERE' }; "-- 5. terminals --"; Get-Process terminal64 -ErrorAction SilentlyContinue | Select-Object Id,SessionId,Path | Format-Table -AutoSize; "== W16 done =="
```

**Why before any repair command (LIVE BEFORE COMMAND):** README R2 rewrites `repair_run.cmd` and starts the task
`BBRepair`. Which tool files are on that box, whether the task exists and is idle, and what the run file holds now
were last witnessed weeks ago. And the 154 missing and 25 different bars are named only in `compare_daily.txt`.
**It starts nothing, stops nothing and writes nothing.** `Task To Run` is a file path; a task's password is never
shown by a query.
**Built from lines that ran on that box:** the hash and task reads are README's proof line, the file read is
README's D4, the terminal list is WIN1's. **Not run anywhere as one line.** If PowerShell prints a red error, paste
it as it is: that is the test.
**Correct output:** the box's UTC clock · three file lines: `mt5_repair.py  sha256 b9f95354…85ffbf`,
`mt5_compare.py  sha256 3ad38c5c…5ea5e074` (the two this repository holds; another hash = another version of the
tool, and the dry run is not written until that is read), `mt5_reporter.py` with its own hash · `BBRepair` and
`BBCompareDaily` each with Status `Ready`, last run, last result, next run and the `.cmd` it runs · the run file's
lines (the last thing it was told to do) · the comparison file: written about 02:14 UTC on 9 Dec, `mt5_compare
1.1.1`, the window headings, the summary `MISSING 154 … DIFFERENT 25 … SHIFTED 0`, `CLOCK: AGREE`, the verdict, then
28 series lines ending `DIFFERENCES` and under each up to 5 `MISSING` / `DIFFERENT` lines with their UTC minute ·
the terminals · `== W16 done ==`.
**What it hides:** the comparison prints at most 5 bars of a kind per series (`... and N more`), so not all 154 are
named — the dry run names every one; the MT5 / platform price lines under each bar are not shown; MATCH series are
not shown; the file is overwritten by tomorrow's run at about 02:14 UTC.
**How to read it, written before the paste:**
1. Both tool hashes as above and both tasks `Ready` = the dry run can be written for THIS box as README R2 has it.
2. The series that differ: expected all on 8 Dec — 1m bars 09:53–09:57 MISSING and 09:52 DIFFERENT for most
   symbols, some single minutes (21:59), and the same hole seen from 15m / 1h if a higher bar was built short.
   **A differing bar on any day before 8 Dec, or on a 4h / 1d series, is a finding**: the dry run's window is then
   wider than one day, and that is said before it is written.
3. `BNB 15m` in the list with bars of 4–5 Dec = my reading that MT5 lacks them too is wrong.

## W16 WAS PASTED INTO BASH ON THE LINUX BOX (his paste of 9 Dec, with the 5.270 request) — NOTHING RAN

His paste ended `W16 done =="` / `-bash: syntax error near unexpected token '.ToUniversalTime'` at the prompt
`shyam@vmi3221804:/srv/brotherbot$`. W16 is PowerShell for the WINDOWS VPS (the box of MT5 52834417). Bash read the
whole line, refused it at the first PowerShell call and ran none of it: nothing was read, nothing was written.
**W16 is still owed, in PowerShell on the Windows box.** Job 2 waits for it.

## 5.270 — BUILT, NOT MERGED, NOT ON THE BOX (9 Dec 2026, stamped 12:30 UTC at commit)

**His words, in order.** (1) ten points for "BrotherBot 5.270" ending "Please provide tests and a resource-usage
comparison before deployment." (2) a second message narrowing them: "improvements to measurement coverage, not
changes to trading behaviour … Keep the entire monitor DISPLAY ONLY … Please provide tests confirming that the
existing trading engine is unaffected." (3) "I wrote that only for your thinking but i want better so that is not
rules". (4) "But really need combination trading engine that can read all our evidence source".

**Built** (docs/CHANGELOG.md 5.270 has every detail): `SILVER_VOL`; `asset-own-v1` (GOLD and SILVER each read the
shared Metals indicators plus their OWN; other metals UNKNOWN; other modules unchanged); `GOLD_SILVER_RATIO` as a
DESCRIPTIVE reading (no word, in no coverage); measured / missing / completeness on every module and asset;
`freshness` FRESH / AGING / STALE as a NAME for the age (no limit moved); the data cache; the page in three groups.

**NOT built, said to him:** COMEX stocks (investigated, source NOT WITNESSED — block C1 below); a fixed "STALE after
3 days" (it would make Oil UNKNOWN every day); a "confidence" score (completeness only: no word has been measured
against an outcome). **His (4), the combination engine: NOT built.** It is a decision engine, and this repository
may not hold one (Iron Rule 1); the plan that owns it is `docs/V7_SELF_DEPENDENCE_PLAN.md` (Analyze → Train → Shadow
→ v7 consumes). What exists here already: `combined_context` (combined-context-v1, one evidence synthesis per
asset, "not a vote, not a score, not a trade signal") and `evidence_board`. The Stress Monitor is in neither.
Proposed to him as the next step, on his yes: an inventory of every evidence source against the dataset row of the
plan's section 3 — which are recorded at decision time and which are not — before anything is combined.

**The resource comparison** (lab: throwaway Postgres 16, made-up prices at the box's reported row counts; SILVER's
count on the box NOT SEEN, gold's assumed; the box's own numbers NOT SEEN):

| per answer computed (five asked names, all six modules) | 5.269 | 5.270 |
|---|---|---|
| FIRST answer of a worker: SQL statements | 14 | 26 |
| FIRST answer: rows loaded into Python | 23,410 | 25,217 |
| FIRST answer: wall time / CPU time | 1018 ms / 955 ms | 1290 ms / 1190 ms |
| FIRST answer: peak extra memory | 8.2 MB | 12.2 MB |
| EVERY LATER answer (median of 20): SQL statements | 14 | 14 |
| LATER: rows loaded into Python | 23,410 | 12 |
| LATER: wall time / CPU time | 889 ms / 840 ms | 72 ms / 16 ms |
| LATER: peak extra memory | 1.35 MB | 0.16 MB |
| memory still held after 21 answers | 6.7 MB | 11.5 MB |
| coverage | 10 of 17 indicators measured | 11 of 18 indicators measured |

The ten readings both versions hold: identical to the last digit. Scripts: scratchpad `cmp/seed.py`,
`cmp/measure.py` (not in the repository; the method is in the changelog entry).

**Tests:** `tests/test_stress_monitor_5270.py` 47; the two older stress files 69, two registry assertions corrected
with their reason. Full suite: 2925 passed, 50 skipped (505 s).

**What 5.270 does to the box when it is deployed (NOT done; no deploy block is written before his word and a fresh
read of the box):** app and sweeper are recreated (job 4's sweeper reading starts again); Metals reads "of 4";
SILVER shows its own word, or `UNKNOWN (0 of 3 …)` if the box holds fewer than 271 closed daily bars of SILVER
(NOT SEEN); PLATINUM / PALLADIUM / COPPER, if watched, turn UNKNOWN.

## C1 — can the Linux box read CME's silver stocks file? Linux box: vmi3221804. Read-only for the platform; writes ONE file in /tmp (ONE line)

Tested here: `bash -n`, and run once against this container's proxy, which refuses the host — so only the FAILURE
branch was exercised (`fetch: … http=000 bytes=0`, `NO FILE`). The success branch is NOT tested.

```
cd /srv/brotherbot && echo "== C1: can this box read CME's silver stocks file (read-only for the platform; writes ONE file: /tmp/cme_silver_stocks.xls) ==" && date -u '+%Y-%m-%d %H:%M:%S UTC' && f=/tmp/cme_silver_stocks.xls && rm -f "$f" && r=$(curl -sS -L -m 25 -A 'Mozilla/5.0 (X11; Linux x86_64)' -o "$f" -w 'http=%{http_code} bytes=%{size_download} type=%{content_type}' https://www.cmegroup.com/delivery_reports/Silver_stocks.xls 2>&1); echo "fetch: $r"; if [ -s "$f" ]; then echo "first 8 bytes:$(head -c 8 "$f" | od -An -tx1)  (d0 cf 11 e0 a1 b1 1a e1 = an old Excel file)"; echo "lines naming registered or eligible: $(grep -a -c -i -E 'registered|eligible' "$f")"; grep -a -o -i -E '(activity date|report date)[^[:cntrl:]]{0,30}' "$f" | head -3; else echo "NO FILE"; fi; echo "== C1 done =="
```

**What correct output looks like.**
- `fetch: http=200 bytes=<some tens of thousands> type=application/vnd.ms-excel` (or `octet-stream`), then
  `first 8 bytes: d0 cf 11 e0 a1 b1 1a e1`, then `lines naming registered or eligible:` above 0 → the box CAN read
  the file. That proves reach and shape only: the numbers inside are binary and this block does not read them.
- `http=403`, `http=000`, a `curl:` error, or a small file whose first bytes are `3c 21 44 4f` / `3c 68 74 6d`
  (an HTML page) → CME refuses this box. COMEX stays NO_SOURCE and that is the finding.
- The block leaves `/tmp/cme_silver_stocks.xls` on the box (outside the repository; it may be deleted).
- Even on success nothing is wired: a daily pull, an old-Excel reader, and about a year of collected days come
  before a first word. That is a build for his yes, not part of 5.270.

## NOTE FOR THE TERMINAL WINDOW — 9 Dec 2026 (5.270; given to Shyam to carry)

```
FROM THE PLATFORM WINDOW — 9 Dec 2026. Stress Monitor 5.270 is BUILT, NOT merged, NOT on our box.
Nothing of yours has to change for it; read this before you merge your box so the words do not surprise you.

1. No field is renamed or removed. `display` keeps its shape: "WORD (k of n indicators measured)". Keep printing it.
2. WHAT CHANGES IN THE WORDS (Metals only, rule `asset_rule: asset-own-v1`):
   - GOLD reads the Metals shared indicators + gold's own volatility.   "… (k of 3 …)" as before.
   - SILVER reads the shared indicators + SILVER's OWN volatility (new reading SILVER_VOL). It no longer shows
     gold's word. GOLD and SILVER can now show different words on the same day. That is intended.
   - PLATINUM, PALLADIUM, COPPER have no reading of their own: they answer "UNKNOWN (0 of 2 indicators measured)".
     Before, they showed gold's word. UNKNOWN is the true answer; draw it grey as you already do.
   - Every other module answers exactly as in 5.269 (ETH still reads BTC's volatility, GBPUSD EURUSD's).
3. NEW FIELDS you may use or ignore (all appended):
   per asset: `basis` ("own" | "shared" | "module"), `measured_keys`, `missing_keys`, `completeness`
              ({measured, of, pct, fresh, aging, oldest_age_days}).
   per indicator: `freshness` (FRESH = dated today or yesterday · AGING = older, inside its limit · STALE = no word),
                  `descriptive`, `assets`.
   per module: `measured_keys`, `missing_keys`, `completeness`, `descriptive`, `by_asset`, `shared`. Top level: `asset_rule`.
4. A new reading GOLD_SILVER_RATIO is DESCRIPTIVE: state "DESCRIPTIVE", it has a percentile and NO word, and it is
   in no coverage count. Do not colour it and do not treat it as stress.
5. Totals move: Metals is "of 4" (was 3), the whole answer "of 18" (was 17).
6. Call rate: unchanged for you. On our side a repeated answer now loads no history.
7. Whether SILVER_VOL is MEASURED on our box is NOT SEEN yet: it needs 271 closed daily bars of SILVER there.
   If it is not, SILVER answers UNKNOWN (0 of 3), not gold's word.
Still owed by you: the first words on your box for GOLD / EURUSD / BTC / US100 — and now SILVER.
```

## W16 READ-BACK (his paste; the Windows box's clock 2026-12-09 12:33:05 UTC; read 12:36 UTC)

| part | what it says | reading |
|---|---|---|
| 1 tool files | `mt5_repair.py` b9f95354…, `mt5_compare.py` 3ad38c5c…, `mt5_reporter.py` 5a96e41a… | **all three equal the repository's files** (sha256 of the LF files; the reporter is commit `d7edcaa`, 1.12.1, 21 Nov) |
| 2 tasks | `BBRepair` Ready, last run 3 Dec 15:05 (box local time), result 0, runs `repair_run.cmd`; `BBCompareDaily` last run 9 Dec 03:10 local, result 1, next 10 Dec 03:10 | result 1 = the comparison's own exit code for DIFFERENCES FOUND. The box's local clock is one hour ahead of UTC (03:10 local, file written 02:14 UTC) |
| 3 run file | **three `--apply --yes` lines of 3 Dec** (1m 2–8 Nov; 15m BTC/ETH 8 Mar 2026; 15m BTC 9 Mar 2025) and three compare lines | **THE RUN FILE STILL HOLDS THE OLD APPLY.** Starting `BBRepair` as it stands would apply those three windows again. The dry-run line of README R2 rewrites the file and refuses to start when `--apply` is in it; nobody starts the task by hand before that |
| 4 daily comparison | written 02:14 UTC 9 Dec; clock AGREE; window 2–8 Dec; 300 series, 272 MATCH, 28 differ; 295,106 bars, MISSING 154, EXTRA 0, DIFFERENT 25, SHIFTED 0; stored as report 7 | **every named bar is on 8 Dec 2026 between 09:52 and 09:5x UTC, all 1m.** MISSING 09:53–09:57 (some series one or two more, not named: the file prints five per kind); DIFFERENT = the 09:52 bar, the one being formed when the link dropped (stored half-made). No other day, no other timeframe. The 17:57–18:43 gap of INC-0071 is NOT in it: the reporter filled it |
| 5 terminals | five `terminal64`: `MT5_real` (session 1), `MT5_v18` (0), **`MT5_sensor` twice (sessions 1 and 0)**, IC Markets EU (0) | two processes from the one `MT5_sensor` folder. Named, not judged: that side is not this window's. Whether it is intended is NOT KNOWN |

**Only one `WINDOW:` heading was shown** (past 7 days). The file's other window printed no line my filter keeps
(a window with nothing to report), or its heading is worded differently — NOT KNOWN which; the totals line covers
all 300 series either way.

**Job 2 now has its scope:** one UTC day, 8 Dec 2026, timeframe 1m, every symbol (28 series, 154 + 25 bars).
Next: README R2's dry run for `--tfs 1m --from 2026-12-08 --to 2026-12-08` (the guarded line of the README with
this one window), then his word and a fresh backup before any apply. 9 Dec's 57 minutes (03:25–04:21 UTC) are a
second window, after that day is over.

## D7 — update the box to 5.270 (his word, 9 Dec: "Also marge and give final update for box"). Linux box: vmi3221804. RESTARTS app and sweeper (ONE line)

**The live state it stands on:** D6's paste of 11:56 UTC today (`app 5.269  sweeper 5.269  head dde4120`, branch
`claude/quirky-davinci-8wvfxd`). The block reads the branch and the running version itself before it touches
anything and stops if either is not what that paste showed.

**Tested here:** `bash -n`; five runs with a stand-in `docker` / `git` (box on 5.269 → full run; run again on
5.270; wrong branch → stops; unexpected version → stops; a pull that brings no 5.270 → stops before any build);
the two readers at its end were run FOR REAL against the lab Postgres and a local server (lab output: `11 of 18`,
XAGUSD behind SILVER_VOL, PLATINUM UNKNOWN 0 of 2, cost first 1,732 ms / 25,205 rows, then 49 ms / 0 rows).
NOT tested: the real `docker compose build`.

```
cd /srv/brotherbot && echo "== D7: update the box to 5.270 (RESTARTS app and sweeper) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running $v   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.269" ] || [ "$v" = "5.270" ] ; } && f="$HOME/applog-before-5.270.log" && { [ "$v" = "5.270" ] || docker compose logs -t --no-log-prefix app > "$f" 2>&1 < /dev/null ; } && echo "app log of 5.269 kept: $( { wc -l < "$f" ; } 2>/dev/null) lines in $f   QueuePool lines: $(grep -cF "QueuePool limit" "$f" 2>/dev/null)   slow pages: $(grep -cF "SLOW PAGE" "$f" 2>/dev/null)   Traceback lines: $(grep -cF "Traceback" "$f" 2>/dev/null)" && docker stats --no-stream --format '{{.Name}}  {{.MemUsage}}' brotherbot-sweeper-1 < /dev/null && docker inspect -f '{{.Name}} started={{.State.StartedAt}} restarts={{.RestartCount}}' brotherbot-sweeper-1 < /dev/null && git pull --ff-only && grep -q 'VERSION = "5.270"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 60 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- the stress route after the update --" ; docker compose exec -T app python -c "import httpx; from app.config import get_settings as g; r=httpx.get('http://127.0.0.1:8000/api/v1/market/stress?symbols=XAUUSD,XAGUSD,PLATINUM,EURUSD,BTCUSD,NAS100,OIL,NOSUCH', headers={'X-Brain-Secret': g().brain_webhook_secret or 'none'}, timeout=60); b=r.json() if r.status_code==200 else {}; print('stress route: http', r.status_code, 'rule', b.get('rule'), b.get('asset_rule'), '|', b.get('coverage'), '| computed_at', b.get('computed_at')); [print(' ', m['label'].ljust(9), m['display'], '| completeness', m['completeness']['pct'], '% | fresh', m['completeness']['fresh'], 'aging', m['completeness']['aging'], '| missing', ','.join(m['missing_keys']) or 'none') or [print('     ', i['key'].ljust(18), i['state'].ljust(19), 'word', i['word'], 'value', i['value'], 'as_of', i['as_of'], 'age_d', i['age_days'], i['freshness'], 'pct', i['pct'], 'n', i['n'], '|', (i['why'] or '')[:90]) for i in m['indicators'] if i['source']] for m in b.get('modules', [])]; [print('  asset', a['asked'], '->', a['stored_as'], a['module'], a['basis'], '|', a['display'], '| behind it:', ','.join(a['measured_keys']) or 'nothing') for a in (b.get('assets') or [])]" < /dev/null ; echo "-- what one answer costs on this box --" ; docker compose exec -T app python -c "import time; from datetime import datetime, timezone; from app.database import SessionLocal; from app.services import stress_monitor as S; db=SessionLocal(); n=datetime.now(timezone.utc); o=[]; [(lambda t, s0: (S.compute(db, n), o.append((round((time.perf_counter()-t)*1000), S.stats['rows_loaded']-s0['rows_loaded'], S.stats['probes']-s0['probes']))))(time.perf_counter(), dict(S.stats)) for _ in range(3)]; print('cost on this box (ms, rows loaded, probes): first', o[0], 'second', o[1], 'third', o[2]); db.close()" < /dev/null ; echo "Traceback lines since the restart: app $(docker compose logs --since 5m app 2>&1 < /dev/null | grep -cF Traceback)  sweeper $(docker compose logs --since 5m sweeper 2>&1 < /dev/null | grep -cF Traceback)" ; echo "== D7 done ==" ; } || echo "== D7 STOPPED: a check or a step above failed; nothing after it ran =="
```

**What correct output looks like.**
1. `running 5.269   head before dde4120`.
2. `app log of 5.269 kept: … lines` — the hour of 5.269, with its QueuePool / slow page / Traceback counts.
3. the sweeper's memory and `started=2026-12-09T11:5x… restarts=0` (its last reading before this restart).
4. `Fast-forward` (or `Already up to date.`), two builds, `up`.
5. **`app 5.270  sweeper 5.270  head <the merge commit>`.**
6. `stress route: http 200 rule stress-monitor-v1 asset-own-v1 | 11 of 18 indicators measured` — or `10 of 18` if
   the box holds fewer than 271 closed daily bars of SILVER (then `SILVER_VOL … NOT_ENOUGH_HISTORY` or `NO_DATA`
   and `asset XAGUSD … UNKNOWN (0 of 3 …)`: a true answer, not a fault). `Metals … (k of 4 …)`.
   `asset XAUUSD … own | … behind it: GOLD_VOL`; `asset XAGUSD … own | … behind it: SILVER_VOL` (never GOLD_VOL);
   `asset PLATINUM … shared | UNKNOWN (0 of 2 …)`; `GOLD_SILVER_RATIO  DESCRIPTIVE  word None`.
   The ten readings of 5.269 keep their value, pct and n of D6 unless a new bar or observation arrived since.
7. `cost on this box (ms, rows loaded, probes): first (…, about 25,000, 12) second (…, 0, 12) third (…, 0, 12)` —
   the second and third answer load 0 rows. The lab said 1,732 ms then 49 ms; the box's own numbers are what
   this line is for.
8. `Traceback lines since the restart: app 0  sweeper 0`.
9. `== D7 done ==`. If instead `== D7 STOPPED …` prints, nothing after the failed step ran: paste what is there.

**Named:** the block rebuilds and restarts even when the box already runs 5.270 (a second paste restarts again).
The route reader sends the read secret in a header and prints none of it. The 60-second wait is inside.

## NO UPDATE FOR FOUR WEEKS (his word, 9 Dec 2026: "then no error and no update untill 4 weeks")

From D7's witness until **6 Jan 2027** this window proposes NO platform update: no new version, no merge, no
restart. What stays possible, each only on his word: read-only blocks; the candle repair of job 2 (it moves
real rows, so it needs his word and a fresh backup anyway — it is data, not code); a fix for a fault that stops
the system, named to him first. "No error" cannot be promised by anyone; what is done for it: D7 prints the
Traceback counts after the restart, job 4 reads the sweeper on the morning of 10 Dec, and the daily comparison
on the Windows box keeps witnessing the candles every night.

## D7 READ-BACK (his paste; the route's own stamp 2026-12-09 13:00:35 UTC; read 13:03 UTC) — 5.270 IS ON THE BOX

He pasted from the containers' start to the end. The lines before it (the version before, the kept app log's
counts, the sweeper's memory before the restart) were NOT in the paste: NOT SEEN.

| line | what it says | reading |
|---|---|---|
| versions | `app 5.270  sweeper 5.270  head 16eb907` | **the merge commit is on the box** |
| route | http 200, `stress-monitor-v1 asset-own-v1`, **11 of 18** | as written for D7 |
| SILVER_VOL | MEASURED, 3.132066 % per day, pct 93.0, n 2496, as of 8 Dec, FRESH → ELEVATED | **the box holds 2,517 closed daily SILVER bars inside ten years** (n + 21): the NOT SEEN of the build is closed. Silver is measured from its own bars |
| GOLD_VOL | 1.74357 / 93.6 / 2563 | the same three numbers as D6 and M1 |
| EURUSD / BTC / US100 vol | 0.288345 / 16.6 / 2577 · 4.325873 / 79.8 / 3263 · 2.26499 / 94.6 / 2565 | the same as D6 |
| GOLD_SILVER_RATIO | DESCRIPTIVE, 83.355362, pct 56.2, n 2516, `word None` | shown, ranked, no word; not in the 18 |
| assets | XAUUSD `own … behind it: GOLD_VOL`; XAGUSD `own … behind it: SILVER_VOL`; PLATINUM `shared | UNKNOWN (0 of 2 …)`; the others `module` | **asset-own-v1 works on the box.** Gold and silver both read ELEVATED today, each from its own reading (93.6 and 93.0): two measurements that agree, not one copied |
| Oil | SPREADS and WTI_VOL as of 1 Dec, 8 days, AGING (limit 12) | the EIA's weekly posting; inside its limit, named AGING |
| cost | first 5,538 ms / 25,121 rows / 12 probes · second 124 ms / 0 rows · third 159 ms / 0 rows | **the box's own numbers.** The first answer is about four times the lab's (1,290–1,732 ms); a repeated answer loads no row and takes about 0.12–0.16 s. 5.269 on the box was not measured, so "faster than before on the box" is NOT SEEN — the lab's 889 ms per answer is the only before-number |
| errors | `Traceback lines since the restart: app 0  sweeper 0` | none in the first minutes |

The six FRED readings: this file holds no earlier values of them to compare with; NOT COMPARED.
**Job 4 restarts here:** the sweeper was recreated at about 13:00 UTC on 9 Dec.

## HIS QUESTION: "can i open account comex and can get free api?" (9 Dec) — answered

COMEX is CME Group's metals exchange; it has no data account of its own. A **CME Group Login is free**, but what
it unlocks is the shop: CME's API products (DataMine and its APIs) deliver datasets that are **bought**, and an API
ID is made for purchased data. Whether the daily warehouse-stocks reports are sold there at all, and at what
price: NOT FOUND in CME's pages reached today. No free CME API for these numbers was found. The free form is the
one already known: the daily file on CME's website, for a person in a browser. What can settle it is CME's own
answer — the note below, his to send.

```
To: gcc@cmegroup.com
Subject: Permitted automated access to the daily Metals Warehouse Stocks reports (Silver_stocks.xls)

Hello,

I would like to keep a private, non-commercial daily record of COMEX silver warehouse stocks (registered,
eligible, total, received, withdrawn, adjustments) for my own research. It would be displayed only to me
and not redistributed.

Your website tells automated clients that scripted access is not permitted, and I want to respect that.

1. Is there a permitted way to retrieve the daily Silver_stocks.xls report once per business day by program?
2. Is the daily warehouse stocks history available through CME DataMine or another product, and at what cost?
3. If neither, may one request per business day to that file be allowed for a named IP address?

Thank you.
```

## COMEX — "you do what is good" (his word, 9 Dec). WHAT WAS DECIDED HERE, AND WHY

**No build now. The weekly store and the `COLLECTING_HISTORY` state become the first update after the freeze
(6 Jan 2027), unless he says sooner.** The reasons, so that he can overrule them with one word:
1. His own word an hour earlier: no update for four weeks. A new table is the kind of update that word is about.
2. **Nothing is lost by waiting.** The weekly file carries its whole history back to Sep 2023 and can be fetched
   again on any day; today's original is kept. No weekly observation exists only today.
3. The only series that grows with the calendar is the OFFICIAL DAILY one, and code cannot start it: CME refuses
   scripts. It starts when CME answers the note above, or when he saves the daily file by hand in his browser
   (any folder; the platform can read the saved files in January — every saved day counts, a missed day stays
   missed).
4. It would give no stress word either way (his rule: 250 daily observations first).

## W17 — the DRY RUN of the candle repair for 8 Dec 2026, 1m. WINDOWS VPS (the box of MT5 52834417), POWERSHELL, not bash (ONE line)

**NOT TESTED HERE** (no PowerShell in this container). It is the guarded line of the README's proof run
(`agents/mt5_reporter/README.md`, used on 5.247) with one window, and it was checked here only for balanced
quotes and brackets and for a run line without the apply option. It **rewrites `C:\brotherbot\repair_run.cmd`**
(the old file, with its three apply lines of 3 Dec, is first copied to `repair_run_before_W17.cmd`), starts the
task `BBRepair`, waits until it has finished (10 minutes at most) and prints the result. A dry run writes nothing
on the platform: the platform answers what an apply WOULD do.

```
$r='b9f95354125f754011fd11a6b1d1ca56542b0245f1c4c7e3ef12593e3085ffbf'; $c='3ad38c5c43f5c952e6b5b6854f6b982dce7fcf92807ef715987508815ea5e074'; $d='C:\brotherbot'; "== W17: DRY RUN of the candle repair, 8 Dec 2026, 1m (PowerShell, Windows box; changes nothing on the platform) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $t=(schtasks /Query /TN BBRepair /V /FO LIST 2>&1 | Out-String); $hr=(Get-FileHash "$d\mt5_repair.py" -Algorithm SHA256).Hash.ToLower(); $hc=(Get-FileHash "$d\mt5_compare.py" -Algorithm SHA256).Hash.ToLower(); if($t -notmatch 'repair_run\.cmd'){"STOPPED - the task BBRepair was not found, or it does not run repair_run.cmd. Nothing was written."}elseif($t -match '(?m)^Status:\s+Running'){"STOPPED - BBRepair is RUNNING now. Nothing was written. Wait, then paste this line again."}elseif($hr -ne $r -or $hc -ne $c){"STOPPED - a tool file is not the expected one. Nothing was written. repair $hr compare $hc"}else{$o="$d\repair_dry_20261208.txt"; $l=@('set PYTHONIOENCODING=utf-8','"C:\Program Files\Python311\python.exe" C:\brotherbot\mt5_repair.py --service BrotherBotReporter --tfs 1m --from 2026-12-08 --to 2026-12-08 > C:\brotherbot\repair_dry_20261208.txt 2>&1'); Copy-Item "$d\repair_run.cmd" "$d\repair_run_before_W17.cmd" -Force; Remove-Item $o -ErrorAction SilentlyContinue; Set-Content -Encoding ASCII "$d\repair_run.cmd" $l; "== the run file now reads: ONE repair line, no --apply =="; Get-Content "$d\repair_run.cmd"; if((Get-Content "$d\repair_run.cmd" | Out-String) -match '--apply'){"STOPPED - the word --apply is in the run file. NOT started."}else{schtasks /Run /TN BBRepair | Out-Null; "started; waiting until it has finished (10 minutes at most)"; Start-Sleep 5; $n=0; while(((schtasks /Query /TN BBRepair /FO LIST | Out-String) -match 'Running') -and $n -lt 120){Start-Sleep 5; $n++}; schtasks /Query /TN BBRepair /V /FO LIST | Select-String 'Status|Last Result' | ForEach-Object { $_.Line }; if(Test-Path $o){$a=@(Get-Content -Encoding UTF8 $o); "== the dry run output, except: per-series lines ending ALREADY EQUAL, nothing-held lines, broker-clock INFO lines =="; $a | Select-String -NotMatch 'ALREADY EQUAL|nothing held by the platform|INFO broker UTC' | ForEach-Object { $_.Line }; "hidden by this line: ALREADY EQUAL " + @($a | Select-String 'ALREADY EQUAL').Count + ", nothing held " + @($a | Select-String 'nothing held by the platform').Count + ", INFO broker UTC " + @($a | Select-String 'INFO broker UTC').Count + ", of " + $a.Count + " lines"}else{"repair_dry_20261208.txt NOT THERE"}}}; "== W17 done =="
```

**What correct output looks like.**
- `== the run file now reads: ONE repair line, no --apply ==`, then two lines: `set PYTHONIOENCODING=utf-8` and
  the python line ending `--tfs 1m --from 2026-12-08 --to 2026-12-08 > C:\brotherbot\repair_dry_20261208.txt 2>&1`.
- `Status: Ready` and `Last Result: 0` after the wait.
- per series a count line: about five or six bars to ADD (the missing 09:53–09:5x) and one to CHANGE (09:52), on
  the 28 series W16 named; the other series `ALREADY EQUAL` (hidden, and counted in the last line).
- `DRY RUN: nothing was changed. The counts above are what an apply would do.`
- `hidden by this line: ALREADY EQUAL … of … lines`, then `== W17 done ==`.
- Any `STOPPED - …` line: nothing was started; paste it. Any bar on another day, any REMOVE, any SHIFTED: stop
  and paste — that is not what W16 showed.

**After its paste:** his word, a fresh backup on the Linux box (under six hours old), then the apply (README
R3/R4). Not before.

## W17 READ-BACK (his paste; the Windows box's clock 2026-12-09 13:11:42 UTC; read 13:16 UTC) — ALL 30 SERIES REFUSED, NOTHING CHANGED. MY FAULT

| line | what it says | reading |
|---|---|---|
| run file | two lines, the python line ends `--from 2026-12-08 --to 2026-12-08 > …repair_dry_20261208.txt 2>&1` | as written. **The three apply lines of 3 Dec are out of `repair_run.cmd`** (kept in `repair_run_before_W17.cmd`); starting `BBRepair` now runs a dry run and nothing else |
| tools | repair 1.0.2 `b9f95354…`, compare 1.1.1 `3ad38c5c…`, reporter 1.12.1 `5a96e41a…` | the repository's files |
| attached | MT5 52834417, ICMarketsEU-Demo, `America/New_York+7h`, 30 symbols, 1m, 8 Dec 00:00:00–23:59:59 UTC | the right account and window |
| every series | `REFUSED: the window ends 2026-12-08 23:59:59 UTC, inside the last 48 hours: the live edge is the reporter's, and a repair never touches it` | **the platform's own rule**, `app/services/candle_repair.py` line 151: `hi + 60 s > now − 48 h` refuses. It was right to refuse |
| summary | series 30 · refused 30 · rows 0/0/0/0 · `Last Result: 2` | 2 is the tool's exit code for any REFUSED (`mt5_repair.py`, end of `_run`). Nothing was read into a plan, nothing was changed |
| hidden | ALREADY EQUAL 0, nothing held 0, INFO 0, of 45 lines | nothing was hidden |

**The fault is mine.** I wrote W17 from the README and the tool on the Windows side and did not read the
receiver's refusals. The 48-hour rule is written in the first lines of `candle_repair.py`. It cost him one paste.
**The rule is not touched** (a threshold is never moved as a side effect; the live edge is the reporter's).

**When the repair can run (the tool takes whole UTC dates only, `--from/--to YYYY-MM-DD`):**

| window | ends | free from |
|---|---|---|
| 8 Dec | 2026-12-08 23:59:59 | 2026-12-11 00:01 UTC |
| 9 Dec (03:25–04:21 UTC missing) | 2026-12-09 23:59:59 | 2026-12-12 00:01 UTC |
| 8 and 9 Dec as ONE window | 2026-12-09 23:59:59 | **2026-12-12 00:01 UTC** |

**Decided here (his "you do what is good" stands for this):** ONE window for both days, on or after 12 Dec.
One dry run, one backup, one apply instead of two of each. The missing bars stay missing on the platform until
then; that is named in the note for the Terminal window below.

## W18 — the DRY RUN of the candle repair for 8 AND 9 Dec 2026, 1m. WINDOWS VPS (the box of MT5 52834417), POWERSHELL, not bash (ONE line). PASTE ON OR AFTER 12 DEC 2026, 00:01 UTC

W17 word for word (it ran on his box on 9 Dec as written), with four changes: `--to 2026-12-09`, the output file
`repair_dry_20261208_09.txt`, the kept copy `repair_run_before_W18.cmd`, and a first guard that stops with
`STOPPED - too early` before 2026-12-12 00:02 UTC on that box's clock. **The guard is new and NOT TESTED** (no
PowerShell here); checked only for balanced quotes and brackets and for a run line without the apply option.
A dry run writes nothing on the platform.

```
$r='b9f95354125f754011fd11a6b1d1ca56542b0245f1c4c7e3ef12593e3085ffbf'; $c='3ad38c5c43f5c952e6b5b6854f6b982dce7fcf92807ef715987508815ea5e074'; $d='C:\brotherbot'; "== W18: DRY RUN of the candle repair, 8 and 9 Dec 2026, 1m (PowerShell, Windows box; changes nothing on the platform) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $t=(schtasks /Query /TN BBRepair /V /FO LIST 2>&1 | Out-String); $hr=(Get-FileHash "$d\mt5_repair.py" -Algorithm SHA256).Hash.ToLower(); $hc=(Get-FileHash "$d\mt5_compare.py" -Algorithm SHA256).Hash.ToLower(); if((Get-Date).ToUniversalTime() -lt [datetime]'2026-12-12T00:02:00'){"STOPPED - too early. The platform refuses a window that ends inside the last 48 hours; this one is free from 2026-12-12 00:01 UTC. Nothing was written."}elseif($t -notmatch 'repair_run\.cmd'){"STOPPED - the task BBRepair was not found, or it does not run repair_run.cmd. Nothing was written."}elseif($t -match '(?m)^Status:\s+Running'){"STOPPED - BBRepair is RUNNING now. Nothing was written. Wait, then paste this line again."}elseif($hr -ne $r -or $hc -ne $c){"STOPPED - a tool file is not the expected one. Nothing was written. repair $hr compare $hc"}else{$o="$d\repair_dry_20261208_09.txt"; $l=@('set PYTHONIOENCODING=utf-8','"C:\Program Files\Python311\python.exe" C:\brotherbot\mt5_repair.py --service BrotherBotReporter --tfs 1m --from 2026-12-08 --to 2026-12-09 > C:\brotherbot\repair_dry_20261208_09.txt 2>&1'); Copy-Item "$d\repair_run.cmd" "$d\repair_run_before_W18.cmd" -Force; Remove-Item $o -ErrorAction SilentlyContinue; Set-Content -Encoding ASCII "$d\repair_run.cmd" $l; "== the run file now reads: ONE repair line, no --apply =="; Get-Content "$d\repair_run.cmd"; if((Get-Content "$d\repair_run.cmd" | Out-String) -match '--apply'){"STOPPED - the word --apply is in the run file. NOT started."}else{schtasks /Run /TN BBRepair | Out-Null; "started; waiting until it has finished (10 minutes at most)"; Start-Sleep 5; $n=0; while(((schtasks /Query /TN BBRepair /FO LIST | Out-String) -match 'Running') -and $n -lt 120){Start-Sleep 5; $n++}; schtasks /Query /TN BBRepair /V /FO LIST | Select-String 'Status|Last Result' | ForEach-Object { $_.Line }; if(Test-Path $o){$a=@(Get-Content -Encoding UTF8 $o); "== the dry run output, except: per-series lines ending ALREADY EQUAL, nothing-held lines, broker-clock INFO lines =="; $a | Select-String -NotMatch 'ALREADY EQUAL|nothing held by the platform|INFO broker UTC' | ForEach-Object { $_.Line }; "hidden by this line: ALREADY EQUAL " + @($a | Select-String 'ALREADY EQUAL').Count + ", nothing held " + @($a | Select-String 'nothing held by the platform').Count + ", INFO broker UTC " + @($a | Select-String 'INFO broker UTC').Count + ", of " + $a.Count + " lines"}else{"repair_dry_20261208_09.txt NOT THERE"}}}; "== W18 done =="
```

**What correct output looks like.**
- the run file's python line ends `--tfs 1m --from 2026-12-08 --to 2026-12-09 > C:\brotherbot\repair_dry_20261208_09.txt 2>&1`.
- `Status: Ready`, `Last Result: 0`, and **no line with REFUSED**.
- 8 Dec: on the 28 series W16 named, five or six bars to INSERT (09:53–09:5x UTC) and one to OVERWRITE (09:52);
  in all about 154 + 25.
- 9 Dec: bars to INSERT between 03:25 and 04:21 UTC on the symbols that traded then — at most 57 per symbol.
  The exact count per symbol is NOT KNOWN here; the dry run is what says it.
- REMOVE 0. `DRY RUN: nothing was changed.` Then `hidden by this line: …` and `== W18 done ==`.
- Stop and paste on: any `STOPPED`, any REFUSED, any REMOVE above 0, any bar on another day.

**After its paste:** his word, a fresh backup on the Linux box (under six hours old), then the apply (README
R3/R4). Not before.

## HIS WORD OF 9 DEC, 13:11 UTC: "forget sir official. after dowork then tell terminal and then wait 4 weeks"

- **"forget … official" — MY READING: the official CME route is dropped.** The note to gcc@cmegroup.com is no
  longer owed by him. COMEX stays NO_SOURCE. The weekly table is still only a first update after 6 Jan 2027, on
  his word. If he meant something else, this line is wrong and he says so.
- **"after do work":** the one piece of work left is the candle repair, and it cannot run before 12 Dec (above).
- **"then tell terminal":** the note below.
- **"then wait 4 weeks":** the freeze until 6 Jan 2027, as recorded.

## NOTE FOR THE TERMINAL WINDOW — 9 Dec 2026, 13:18 UTC (given to Shyam to carry)

```
FROM THE PLATFORM WINDOW — 9 Dec 2026, 13:18 UTC. Three facts. Nothing of yours has to change.

1. STRESS MONITOR 5.270 IS ON OUR BOX since about 13:00 UTC today (read there: app 5.270, sweeper 5.270,
   head 16eb907, 0 Traceback lines). My note of this morning said "built, not merged": that line is over.
   Its point 7 is answered: SILVER_VOL is MEASURED on our box (pct 93.0, n 2496, as of 8 Dec).
   Read at 13:00 UTC: 11 of 18 measured. GOLD and SILVER both ELEVATED, each from its own reading
   (GOLD_VOL pct 93.6, SILVER_VOL pct 93.0). PLATINUM, PALLADIUM, COPPER: "UNKNOWN (0 of 2 indicators measured)".
   GOLD_SILVER_RATIO: DESCRIPTIVE, 83.36, pct 56.2, no word. Oil's two readings are 8 days old: AGING, still a word.
   Fields and words are as my morning note lists them; nothing was renamed or removed.

2. ONE-MINUTE BARS ARE MISSING ON THE PLATFORM, source mt5:52834417, and stay missing until a repair:
   - 8 Dec 2026: 09:53 to 09:57 UTC missing (one or two more on some series) and the 09:52 bar different from
     MT5, on 28 of the 300 series the daily comparison read: 154 missing, 25 different. All 1m. No other
     timeframe was named.
   - 9 Dec 2026: 03:25 to 04:21 UTC, 57 minutes, read on BTC and in the FX counts; the other symbols NOT READ yet.
   The repair cannot run before 12 Dec 2026, 00:01 UTC: the platform refuses any window that ends inside the
   last 48 hours. Until then draw what the platform sends: a hole is a hole. Do not fill it and do not join
   across it. When the repair is applied I will send one line with the counts.

3. NO PLATFORM UPDATE UNTIL 6 JAN 2027 (Shyam's word of today). 5.270 is what you read for four weeks. The only
   things that can happen on our side: read-only checks, the candle repair above (rows, not code), and a fix
   for a fault that stops the system.

Still owed by you: the first words on your box for GOLD / EURUSD / BTC / US100 / SILVER.
```

## W18 PASTED EARLY (his paste; the Windows box's clock 2026-12-09 13:21:09 UTC) — THE GUARD STOPPED IT, NOTHING WRITTEN

`STOPPED - too early. … Nothing was written.` then `== W18 done ==`. **The new guard's early branch is now
WITNESSED on his box** (it was NOT TESTED here). The run file was not rewritten and the task was not started:
`repair_run.cmd` still holds W17's dry-run line for 8 Dec. The branch after 12 Dec 00:02 UTC is W17's own path,
which ran on 9 Dec. **He says the note of 13:18 UTC was sent to the Terminal window** (his word; their answer NOT SEEN).
Next: the same W18 line, on or after 12 Dec 2026, 00:01 UTC.

## HIS QUESTION OF 9 DEC, ~14:04 UTC: the Terminal's "News · macro" card for SILVER — "do you think this good? our news and macro not good maybe"

His paste: `News risk LOW · calendar CLEAR`, why `next HIGH mapped to SILVER: Federal Funds Rate in 297 min — outside
the window`, a list with `in 296m Federal Funds Rate (high)` … `in 326m FOMC Press Conference (high)`, `DXY neutral ·
LIVE`, `US10Y UNKNOWN · STALE`. **Read in the code, not on the box:**

| what the card shows | where it comes from | finding |
|---|---|---|
| `News risk LOW` | `workspace.news_risk`: the next HIGH **USD** event; ≤ 60 min HIGH, ≤ 240 min ELEVATED, else LOW | **true to its rule and misleading as a word.** On the day of the Fed's decision it says LOW until four hours before. LOW here means "nothing in the next 4 hours", and a reader takes it for "a quiet day". One word, two facts |
| `calendar CLEAR` | `news_state` (`news-state-v1`): BLOCK inside 45 min either side of a HIGH USD event mapped to the symbol | true to its rule. It is a second, different rule beside the first, with a different horizon; the card puts them on one line |
| `297 min` and `296m` for the same event | the reason rounds to the nearest minute (`news_state._event_dict`), the list rounds down (`decision_snapshot`) | **one event, two numbers.** Small, and a reader who checks will stop trusting both |
| `US10Y UNKNOWN · STALE` | `market_bias` row older than 24 market-clock hours (`scanner.bias_freshness`) | **the card is honest; the feed behind it is old.** How old and who sends it: NOT SEEN — block N1 |
| no line for VIX | the card lists only the macro symbols that HAVE a row (`MACRO_SYMBOLS` = DXY, US10Y, VIX) | **a missing reading is shown as nothing.** It should say so. Whether the box has a VIX row: NOT SEEN — block N1 |

What the rules will say later today IF the event stands at 19:00 UTC (computed from the card's minutes and this
container's clock, 14:04 UTC — not read on the box): News risk ELEVATED from 15:00 UTC, HIGH from 18:00 UTC;
calendar BLOCK for SILVER 18:15 → 19:45 UTC, and through the press conference (19:30) until 20:15 UTC.

**Not a fault, a limit of the design:** the news side is a calendar of scheduled events only (no headlines; no
language model on the live path, by law), and the macro side is three trend words.

**Nothing is changed (the freeze). Candidates for after 6 Jan 2027, each on his word:** (1) the day's HIGH events
and the block times said in one line beside the word, so LOW cannot be read as "quiet day"; (2) one rounding for
minutes; (3) a macro symbol with no row shown as `UNKNOWN · NO ROW`; (4) the US10Y sender found and named. The
card itself is the Terminal window's; the words and numbers are ours.

## N1 — what stands behind the News and macro card. Linux box: vmi3221804. Read-only (ONE line)

Tested here against a throwaway Postgres with made-up rows (the five tables printed; a write in the same
read-only session was refused: `cannot execute DELETE in a read-only transaction`). `docker` was a stand-in.

```
cd /srv/brotherbot && echo "== N1: what stands behind the Terminal's News and macro card (read-only) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off -c "select symbol, trend, source, to_char(updated_at at time zone 'UTC', 'YYYY-MM-DD HH24:MI:SS') as updated_at_utc, date_trunc('minute', now() - updated_at) as age from market_bias where symbol in ('DXY','US10Y','VIX') order by symbol" -c "select count(*) as bias_rows, count(*) filter (where now() - updated_at <= interval '24 hours') as newer_than_24h, count(*) filter (where now() - updated_at > interval '24 hours') as older_than_24h from market_bias" -c "select symbol, trend, source, to_char(updated_at at time zone 'UTC', 'YYYY-MM-DD HH24:MI:SS') as updated_at_utc, date_trunc('hour', now() - updated_at) as age from market_bias where now() - updated_at > interval '24 hours' order by updated_at" -c "select to_char(created_at at time zone 'UTC', 'YYYY-MM-DD HH24:MI:SS') as newest_calendar_post_utc, date_trunc('minute', now() - created_at) as age, status_code, payload->>'feed_fetched_at' as feed_fetched_at from webhook_logs where endpoint = '/webhooks/brain/news' order by id desc limit 1" -c "select to_char(event_time at time zone 'UTC', 'DD Mon HH24:MI') as event_utc, round(extract(epoch from event_time - now()) / 60) as in_min, currency, impact, left(title, 34) as title, (affected_symbols::jsonb ? 'SILVER') as silver, (affected_symbols::jsonb ? 'GOLD') as gold from economic_events where event_time >= now() - interval '1 hour' and event_time <= now() + interval '12 hours' and impact in ('high','medium') order by event_time, title" < /dev/null ; echo "== N1 done =="
```

**What correct output looks like.** Five tables, then `== N1 done ==`.
1. the macro rows: DXY with an age of minutes; US10Y with its age (over 24 hours, or the card would not say
   STALE) and its `source`; **VIX present or absent** — absent means the card's silence is a missing row.
2. how many bias rows are newer and older than 24 hours.
3. every bias row older than 24 hours. A row dated 1970-01-01 is not an old opinion: it is a symbol that only
   ever sent a spread (`NEVER_POSTED`).
4. the newest calendar post and its age (over 180 minutes would make the calendar UNKNOWN).
5. HIGH and MEDIUM events from one hour ago to twelve hours ahead, in UTC, with `silver` / `gold` true where the
   event is mapped to them. **The block shows only these two symbols and hides low-impact events.**

## N1 READ-BACK (his paste; box clock 2026-12-09 14:06:55 UTC; read 14:08 UTC). His word with it: "And no one fix this macro news actual" — HE IS RIGHT

| table | what the box says | reading |
|---|---|---|
| macro rows | DXY neutral, `market_engine`, 14:00:05 today, 6 min · **US10Y bullish, `market_engine`, 2026-12-07 22:00:09, 1 day 16 h** · **no VIX row** | DXY is live. US10Y is stale by 40 hours. **VIX has no row at all:** the card's silence is a missing reading |
| counts | 33 rows · 28 newer than 24 h · 5 older | |
| older than 24 h | USA500 (30 Jul), USOIL (12 Aug), XRPUSD (13 Aug): source empty · **OIL neutral, source empty, 2026-12-07 22:00:09** · US10Y the same second | the first three are the retired leftovers named in `engineering.RETIRED_SYMBOLS` (his decision of 3 Sep; nothing deleted). **OIL and US10Y stopped in the SAME second, 7 Dec 22:00:09 UTC:** one cause on the sender's side. The cause: NOT KNOWN here |
| calendar | newest post 13:17:15, fetched 13:17:13, 49 min old, 200 | fresh (limit 180 min) |
| events | BOC 14:45 and 15:30 (CAD, not mapped to silver or gold) · **19:00 UTC: FOMC Economic Projections, FOMC Statement, Federal Funds Rate · 19:30 FOMC Press Conference — all four mapped to SILVER and GOLD** | the times computed from his card stand, now read on the box: News risk ELEVATED from 15:00 UTC, HIGH from 18:00; calendar BLOCK for SILVER and GOLD 18:15 → 20:15 UTC |

**Two statements that disagree (a finding, not judged):** `engineering.RETIRED_SYMBOLS["US10Y"]` says the series
ended 27 Aug and "nothing pushes it"; the box holds a US10Y bias written by `market_engine` on 7 Dec. Since when
it is pushed again and from what (a yield, or a note price under the yield's name): NOT SEEN — bias posts are not
kept in `webhook_logs`, the table holds only the last stamp.

**What the macro part of the card really is today: DXY alone.** US10Y has had no trustworthy feed since 27 Aug
(open in `docs/OPEN_ITEMS.md` since then: "US10Y has not been fed since 2026-08-27"), VIX was never there. He is
right that nobody fixed it.

**Who can fix what.**
- OIL and US10Y stopping, VIX never sent: the sender is the brain's market engine — the brain window. Note below.
- The word LOW, the two roundings, the silent VIX: ours (words and numbers) and the Terminal's (the card).
- **The platform already holds official daily series for both missing readings:** FRED `DGS10` (the ten-year
  yield) and `VIXCLS` (the VIX close), stored for the Stress Monitor. Showing them on the card as dated daily
  READINGS is display-only. Letting them VOTE in a grade is a rule change (`market_map` uses US10Y and DXY as
  macro votes) and needs evidence first. Either is a platform update: the freeze is his word of today.

## NOTE FOR THE BRAIN WINDOW — 9 Dec 2026, 14:08 UTC (given to Shyam to carry)

```
FROM THE PLATFORM WINDOW — 9 Dec 2026, 14:08 UTC. Read on our box at 14:06:55 UTC, table market_bias.
Three questions. We change nothing on our side.

1. OIL: last bias post 2026-12-07 22:00:09 UTC (trend neutral, source empty). 28 other rows are newer than
   24 hours (DXY 14:00:05 today, source market_engine). OIL has read INVALID on the platform since about
   8 Dec 22:00 UTC. Why did it stop?
2. US10Y: last post the SAME second, 2026-12-07 22:00:09 UTC (trend bullish, source market_engine). Our record
   says US10Y ended on 27 Aug and nothing pushes it. Something pushed it on 7 Dec. What is it computed from
   (a yield, or a note price), since when again, and why did it stop with OIL?
3. VIX: no bias row exists on the platform. Was one ever sent? Is it meant to be?

Tonight is the Fed (19:00 UTC statement, 19:30 press conference). The macro part of the Terminal's card is
DXY alone until this is answered.
```

## THE BOT WINDOW'S NOTE B OF 9 DEC (his paste; `brother-developer` · `docs/MESSAGE_TO_UI_SIDE_2026-12-09_B.md`, read on its main branch) — READ. MY WORD "STOPPED" WAS WRONG

| their witness (block Z8 on their box, 14:14:57 UTC) | what it does to what was written here |
|---|---|
| OIL and US10Y are sent every 30 minutes; our door answers `ok, updated 30` | **"stopped in the same second" was my inference from a stamp. Wrong word.** The rows arrive; the stamp is the sender's `as_of`, and it stands still |
| both carry `as_of 2026-12-07T22:00:09` = the brain's decision on the last Pine SMART_SCALP | the equal second is explained: one alert, two rows |
| US10Y is Pine's DAILY read of the yield only; the candle path is off by setting; the `market_engine` label is a leftover | our retirement record (`engineering.RETIRED_SYMBOLS`) is about US10Y's CANDLES; the bias row under the same name is another thing. Two facts under one name |
| VIX: 0 of the last 1207 sends; the code builds none | the card's silence was a row that never existed |
| DXY is computed from the dated `DXY_Z6`; their sender checks no candle age | a risk for the coming days, theirs to fix on Shyam's word; a display-only check on our side is in 5.271 |
| **no Pine alert of any kind since 8 Dec 14:33:11 UTC** | **the main finding, and it is not ours to prove:** it fits "TradingView's alerts ended on 8 Dec" and a quiet day would look the same from their box. Asked of Shyam by them. NOT SEEN here: the platform's own newest mirrored signal |

Both rows stay INVALID. That is the true reading and nothing here changes it.

## HIS WORD WITH IT: "and fix please" — THE FREEZE IS LIFTED FOR THIS ONE FIX (my reading: the display-only fix I had asked about one message earlier)

Asked at 14:08 UTC: "Do you lift the freeze for this one display-only fix now, or does it wait until 6 Jan 2027?"
Answered with the bot window's note and "and fix please". Read as yes, for that fix and nothing wider. The merge
and the restart still need his word, each.

## 5.271 — BUILT, NOT MERGED, NOT ON THE BOX (9 Dec 2026, 14:50 UTC)

What was built and what was not: `docs/CHANGELOG.md`, entry 5.271. In short:
- the calendar sentence (`news-state-v1`, no rule moved): CLEAR names the HIGH events ahead with clock times and
  the block window; BLOCK says until when; two appended keys, `high_events` and `block_windows`;
- `macro-readings-v1`: `GET /api/v1/macro/readings` and a table on `/desk/news-state` — bias state (NO_ROW said
  aloud), the official daily series (FRED DGS10, VIXCLS) with date and age, the platform's own bars, and the
  stamp-against-bars word;
- NOT touched: the snapshot's `news` and `macro` (journaled evidence), the word LOW, every threshold, the Terminal.

Tests: `tests/test_news_macro_card_5271.py`. Full suite: **2942 passed, 50 skipped (9 min 04 s); the first run failed once — the new module imported the Stress Monitor, which that module's guard test forbids; the import was removed and a test holds the limits equal**.
The page was rendered with made-up rows and read as text, and the two routes were read through block D8's own
read step against a local copy of the app.

## NOTE FOR THE TERMINAL WINDOW — 9 Dec 2026 (5.271; given to Shyam to carry)

```
FROM THE PLATFORM WINDOW — 9 Dec 2026. Platform 5.271 is BUILT; not merged, not on our box yet.
Nothing of yours breaks. One thing changes on your card by itself, one thing is offered for you to draw.

1. THE CALENDAR PART CHANGES BY ITSELF. You already print news_state.reason. CLEAR will read, for example:
   "clear now. HIGH ahead for SILVER: FOMC Economic Projections, FOMC Statement, Federal Funds Rate 19:00 UTC;
   FOMC Press Conference 19:30 UTC. BLOCK 18:15 → 20:15 UTC"
   BLOCK keeps its words and ends "· BLOCK until 20:15 UTC". The rule name (news-state-v1), the three states,
   the windows and next_high are unchanged. The sentence no longer carries a minute count, so it cannot
   disagree with your "in 296m" list.
2. TWO KEYS APPENDED to every news-state row (use or ignore):
   high_events: the HIGH events mapped to the symbol in the next 24 h, each in the shape of next_high.
   block_windows: [{from, to, events, titles}], ISO times in UTC, windows merged where they touch.
3. snapshot.news and snapshot.macro are UNCHANGED. Your three macro lines keep their source and meaning.
4. OFFERED — GET /api/v1/macro/readings (same key as /api/v1/news/state). Display only. Shape:
   {rule: "macro-readings-v1", as_of, authority, bias_live, bias_of, rows: [{
      symbol,                                   DXY | US10Y | VIX
      bias:     {state: LIVE|STALE|NEVER_POSTED|NO_ROW, trend (null unless LIVE), stamp, age_h, limit_h, why, clock},
      official: null, or {series, name, unit, source, state: MEASURED|STALE|NO_DATA, value, as_of, previous,
                 previous_as_of, change, age_days, limit_days, freshness: FRESH|AGING|STALE|null, meaning, why},
      own_bars: {tf, state: LIVE|STALE|NONE, newest_bar, age_min, limit_min, source, why},
      witness:  {word: AGREE|DISAGREE|NOT_COMPARED, why} }]}
   official is FRED DGS10 for US10Y and FRED VIXCLS for VIX; DXY has none.
   If you draw it, three rules: (a) an official value is a dated daily close — print it with its date, never
   as "live", never coloured as a trend; (b) STALE or NO_DATA: print the state, not a number without its date;
   (c) a bias state NO_ROW is printed as "NO ROW", not left out; witness DISAGREE on DXY means: do not lean on
   the DXY trend.
5. WHY US10Y IS STALE AND STAYS SO: its bias is Pine's daily read of the yield, and its clock is the last Pine
   SMART_SCALP (7 Dec 22:00:09 UTC). No Pine alert of any kind since 8 Dec 14:33 UTC (bot window, 9 Dec).
   UNKNOWN · STALE is the true reading there. VIX was never sent as a bias.
```

## NOTE FOR THE BRAIN WINDOW — 9 Dec 2026 (answer to their note B; given to Shyam to carry)

```
FROM THE PLATFORM WINDOW — 9 Dec 2026. Answer to your note B (docs/MESSAGE_TO_UI_SIDE_2026-12-09_B.md). Read.

1. My note said OIL and US10Y "stopped". Wrong word: they are sent, and their stamp stands still. Corrected in
   our files. We keep both INVALID, as you ask.
2. Our retirement record for US10Y is about its CANDLES (none since 27 Aug). The bias row under the same name
   is Pine's yield read and is sent. Two facts under one name; now written down on our side.
3. Your DXY warning: platform 5.271 (built, not on the box yet) adds a display-only table that puts our own
   DXY 15m bars beside your stamp and says DISAGREE when the stamp is fresh while our bars stopped. It gates
   nothing and no engine reads it. Its limit: our bars are the same dated contract at the same broker, so it
   catches "the candles ended", not "the price is wrong".
4. The age check in your sender: Shyam's decision. We ask for nothing else.
```

## D8 — update the box to 5.271. Linux box: vmi3221804. RESTARTS app and sweeper (ONE line). ONLY AFTER HIS WORD "merge" AND THE MERGE

D7 with the version, the kept log's name and the read step changed. Tested here in five cases with stand-ins for
`docker`, `git` and `sleep`: running 5.270 (updates), running 5.271 already (re-run, keeps the old log), another
branch (STOPPED), a pull that brings no 5.271 (STOPPED, nothing built), running 5.268 (STOPPED). **The read step
ran for real** against a local copy of the app with made-up rows. The build and the restart themselves cannot be
tested here.

```
cd /srv/brotherbot && echo "== D8: update the box to 5.271 (RESTARTS app and sweeper) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running $v   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.270" ] || [ "$v" = "5.271" ] ; } && f="$HOME/applog-before-5.271.log" && { [ "$v" = "5.271" ] || docker compose logs -t --no-log-prefix app > "$f" 2>&1 < /dev/null ; } && echo "app log of 5.270 kept: $( { wc -l < "$f" ; } 2>/dev/null) lines in $f   QueuePool lines: $(grep -cF "QueuePool limit" "$f" 2>/dev/null)   slow pages: $(grep -cF "SLOW PAGE" "$f" 2>/dev/null)   Traceback lines: $(grep -cF "Traceback" "$f" 2>/dev/null)" && docker stats --no-stream --format '{{.Name}}  {{.MemUsage}}' brotherbot-sweeper-1 < /dev/null && docker inspect -f '{{.Name}} started={{.State.StartedAt}} restarts={{.RestartCount}}' brotherbot-sweeper-1 < /dev/null && git pull --ff-only && grep -q 'VERSION = "5.271"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 60 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- the calendar sentence and the macro readings after the update --" ; docker compose exec -T app python -c "import httpx; from app.config import get_settings as g; h={'X-Brain-Secret': g().brain_webhook_secret or 'none'}; r=httpx.get('http://127.0.0.1:8000/api/v1/news/state?symbols=SILVER,GOLD,USDCAD,BTC', headers=h, timeout=60); b=r.json() if r.status_code==200 else {}; print('news state: http', r.status_code, b.get('rule'), '| calendar post age min', (b.get('calendar') or {}).get('age_min')); [print(' ', x['symbol'].ljust(7), x['state'].ljust(8), x['reason'], '| windows', [(w['from'][5:16], w['to'][5:16], w['events']) for w in x['block_windows']]) for x in b.get('rows', [])]; r=httpx.get('http://127.0.0.1:8000/api/v1/macro/readings', headers=h, timeout=60); m=r.json() if r.status_code==200 else {}; print('macro readings: http', r.status_code, m.get('rule'), '|', m.get('bias_live'), 'of', m.get('bias_of'), 'with a live bias'); [print(' ', x['symbol'].ljust(6), 'bias', x['bias']['state'], x['bias']['trend'], 'age_h', x['bias']['age_h'], '| official', o.get('series'), o.get('value'), 'as_of', o.get('as_of'), 'before', o.get('previous'), o.get('freshness') or o.get('state'), '| own bars', x['own_bars']['state'], x['own_bars']['age_min'], 'min | stamp against bars', x['witness']['word']) for x in m.get('rows', []) for o in [x['official'] or {}]]" < /dev/null ; echo "Traceback lines since the restart: app $(docker compose logs --since 5m app 2>&1 < /dev/null | grep -cF Traceback)  sweeper $(docker compose logs --since 5m sweeper 2>&1 < /dev/null | grep -cF Traceback)" ; echo "== D8 done ==" ; } || echo "== D8 STOPPED: a check or a step above failed; nothing after it ran =="
```

**What correct output looks like.**
- `running 5.270   head before 16eb907` (the box's head since D7) · `app log of 5.270 kept: … lines` · the sweeper's
  memory and `restarts=0` BEFORE the restart (Job 4's last reading of this run).
- `app 5.271  sweeper 5.271  head 429a05f`.
- `news state: http 200 news-state-v1 | calendar post age min <under 180>`, then four rows. Before 18:15 UTC:
  SILVER and GOLD `CLEAR    clear now. HIGH ahead for …: … 19:00 UTC; FOMC Press Conference 19:30 UTC. BLOCK
  18:15 → 20:15 UTC | windows [('12-09T18:15', '12-09T20:15', 4)]`. Between 18:15 and 20:15: `BLOCK … · BLOCK
  until 20:15 UTC`. After 20:15: whatever is next, or `no HIGH event mapped to …`.
- `macro readings: http 200 macro-readings-v1 | 1 of 3 with a live bias`, then: DXY `bias LIVE … own bars LIVE …
  AGREE` · US10Y `bias STALE None … official DGS10 <value> as_of <a date of this week> …` · VIX `bias NO_ROW …
  official VIXCLS <value> …`. **The official values are NOT KNOWN here; the box says them.** `official … NO_DATA`
  would mean the series is not stored under that name: paste it.
- `Traceback lines since the restart: app 0  sweeper 0` and `== D8 done ==`.
- `== D8 STOPPED …`: nothing after the failed step ran; paste everything.

**It restarts the sweeper too**, so that both report one version. Job 4's clock starts again at that minute.

## 5.271 MERGED ON HIS WORD ("merge and give D8 and tell if need anything to do terminal", 9 Dec) — `429a05f`, 15:01 UTC. D8 GIVEN — NOT WITNESSED

Pull request 187 was merged into `claude/quirky-davinci-8wvfxd` as `429a05f` after GitHub's tests passed on its
head `bb14d24` (both runs success, 15:01 UTC). The branch holds `VERSION = "5.271"`. **The box is at 5.270 until
D8's paste is read.** Two expected lines of D8 above were corrected after the merge: the box's head before is
`16eb907`, after it `429a05f`.

**The Terminal: nothing has to be done for the update.** The calendar sentence arrives on their card by itself
(they print `news_state.reason`). Drawing the macro readings is their choice and their work; the note above is
what he carries to them. Nothing on the Terminal's box is restarted or rebuilt by D8.

## D8 READ-BACK (his paste, from the versions line to the end; read 15:07 UTC) — 5.271 IS ON THE BOX

The lines before `app 5.271 …` were not pasted — I had asked only from that line on. So the sweeper's memory and
restart count BEFORE this restart are NOT SEEN: my own ask hid Job 4's last reading of that run.

| line | what it says | reading |
|---|---|---|
| versions | `app 5.271  sweeper 5.271  head 429a05f` | the merge commit is on the box |
| news state | http 200, `news-state-v1`, calendar post 48 min old | fresh |
| SILVER, GOLD, BTC | `CLEAR  clear now. HIGH ahead for …: FOMC Economic Projections, FOMC Statement, Federal Funds Rate 19:00 UTC; FOMC Press Conference 19:30 UTC. BLOCK 18:15 → 20:15 UTC · 1 more window(s) within 24 h`; windows 9 Dec 18:15–20:15 (4 events) and 10 Dec 12:45–14:15 (4 events) | the sentence as built. The second window is tomorrow's (four HIGH events at 13:30 UTC on 10 Dec; their names were not printed by the block). The Fed's events are mapped to BTC too |
| USDCAD | `BLOCK  HIGH BOC Rate Statement (CAD) released 21 min — inside the 30 min window · BLOCK until 16:00 UTC`; window 14:15–16:00, 3 events | BLOCK says until when; the three Canadian events are one merged window |
| DXY | bias LIVE neutral, 0.1 h · own bars LIVE, 20 min · **AGREE** | the stamp and our own bars agree |
| US10Y | bias STALE (41.1 h), no trend · **official DGS10 5.01 as of 2026-12-07, before it 5.01, AGING** · own bars STALE, 149,435 min | the official daily yield is stored and shown with its date. AGING = two days old; the observation for 8 Dec was not stored yet at 15:06 UTC. 149,435 minutes is about 104 days: the last US10Y candle is of 27 Aug, as the retirement record says |
| VIX | bias NO_ROW · **official VIXCLS 23.26 as of 2026-12-07, before it 21.67, AGING** · own bars LIVE, 20 min · NOT_COMPARED | the missing row is said aloud; the official close is shown; our own VIX bars arrive |
| errors | `Traceback lines since the restart: app 0  sweeper 0` | none in the first minutes |

Not verified against an outside source: the values 5.01 and 23.26 themselves (they are what the store holds).
**To polish, not done:** an age of 149,435 minutes should be said in days; the block printed the earlier value
without its date.

**His question with the paste: "but ?US10YSRC ? — RETIRED —"** (a row of the Terminal's list, as pasted). Read:
that row is US10Y as a CANDLE series — no source, no price, RETIRED. It is right and 5.271 did not touch it: no
US10Y candle has arrived since 27 Aug (the 149,435 minutes above). The yield itself is now on the platform page
`/desk/news-state` and at `/api/v1/macro/readings` (5.01 % as of 7 Dec, FRED daily). The Terminal's row can show
it only when the Terminal window draws it. The code of that row is NOT SEEN in the Terminal checkout this session
holds.

**Job 4 restarts here:** app and sweeper were recreated at about 15:05 UTC on 9 Dec.

## NOTE FOR THE TERMINAL WINDOW — DRAW THE MACRO READINGS (asked by Shyam, written 15:36 UTC 9 Dec; replaces the 14:08 note)

His words: "give note for terminal window to draw macro readings. and any update need from you then give me
command sir." Answer to the second half: **no platform update and no command is needed** — the box is at 5.271
(`429a05f`, witnessed 15:06 UTC) and the route the note names is already served. PR 188 holds documents and one
test's race fix; nothing in it changes the box.

```
FROM THE PLATFORM WINDOW — 9 Dec 2026, 15:36 UTC. Platform 5.271 IS ON THE BOX (witnessed 15:06 UTC, head 429a05f).
This replaces my note of 14:08 ("built, not merged"). Nothing of yours breaks. Asked by Shyam: draw the macro readings.

WHAT TO READ: GET /api/v1/macro/readings — same key as /api/v1/news/state. Display only; decide nothing from it.
  {rule: "macro-readings-v1", as_of, authority, bias_live, bias_of, rows: [{
     symbol,                                   DXY | US10Y | VIX
     bias:     {state: LIVE|STALE|NEVER_POSTED|NO_ROW, trend (null unless LIVE), stamp, age_h, limit_h, why, clock},
     official: null, or {series, name, unit, source, state: MEASURED|STALE|NO_DATA, value, as_of, previous,
                previous_as_of, change, age_days, limit_days, freshness: FRESH|AGING|STALE|null, meaning, why},
     own_bars: {tf, state: LIVE|STALE|NONE, newest_bar, age_min, limit_min, source, why},
     witness:  {word: AGREE|DISAGREE|NOT_COMPARED, why} }]}
  official is FRED DGS10 (percent) for US10Y and FRED VIXCLS (index points) for VIX. DXY has none (official = null).

WHAT OUR BOX ANSWERED AT 15:06 UTC (so you can check your drawing against it):
  DXY    bias LIVE neutral (0.1 h)   · official none                              · own bars LIVE 20 min · AGREE
  US10Y  bias STALE (41.1 h, no trend) · official 5.01 % as of 2026-12-07, AGING  · own bars STALE (last bar 27 Aug)
  VIX    bias NO_ROW                 · official 23.26 as of 2026-12-07, AGING     · own bars LIVE 20 min · NOT_COMPARED
  The two official values are what our store holds; nobody here checked them against an outside page.

FIVE DRAWING RULES:
  1. One line per row, three parts kept apart: the bias (sent by the bot), the official daily value, our own bars.
     Never merge them into one word.
  2. An official value is a DATED DAILY CLOSE. Print value + unit + "as of <date>" + freshness word, and the label
     "FRED daily". Never "live", never coloured as a trend, never an arrow. `change` may be printed as a number only.
  3. official.state STALE or NO_DATA: print the state and `why`. No number without its date.
  4. bias.state is printed as it is: STALE stays "STALE" with no trend (trend is null), NO_ROW is printed "NO ROW",
     NEVER_POSTED as "NEVER POSTED". A missing bias is never shown as neutral and never left out.
  5. witness DISAGREE on DXY: print it beside the DXY trend in the warning colour. It means: do not lean on that trend.

YOUR LIST ROW "US10Y · SRC ? · — · RETIRED · —" (Shyam pasted it): RETIRED is right — that row is US10Y as a candle
series and no US10Y candle has reached us since 27 Aug. If you want a number there, it can only be official.value
with its date and the label "FRED daily, not a price feed" — keep the word RETIRED for the candles.

UNCHANGED: snapshot.news, snapshot.macro, news-state-v1 and its three states. Already told at 14:08 and now live:
news_state.reason says clock times ("BLOCK 18:15 → 20:15 UTC"), and each news-state row has two appended keys,
high_events and block_windows [{from, to, events, titles}] (ISO, UTC).

WHY US10Y BIAS STAYS STALE: it is Pine's daily read of the yield and its stamp only moves with a Pine SMART_SCALP
(last one 7 Dec 22:00:09 UTC, bot window's witness). That is a true reading, not a fault of your card.
```

## HIS TWO QUESTIONS OF ABOUT 15:30 UTC — TRADINGVIEW, AND "JPMORGAN DOES IT, WHY CAN WE NOT" (answers as given; nothing built)

- **"tradingview will send now alert but any time will subscription will cancel … really need tradingview
  again?"** Read from the record, not witnessed today: the platform's own work does NOT need TradingView (MT5
  candles, calendar, Stress Monitor, Trade Desk lanes, macro readings from FRED). The brain's council and v7 DO:
  Pine is the only sender whose alerts reach them (bot window, 6 Dec and 9 Dec). The recorded replacement rule is
  the bot window's: EA18 on after about 100 matched fires, TradingView alerts deleted in the same hour, never two
  senders; the Terminal's parity script is not to be used for a number. If the subscription ends first, v18 and
  v7 receive no signal and the US10Y / OIL bias stamps stop moving (they read STALE — the Freshness Law holds).
  **NOT SEEN today:** whether alerts have resumed since 8 Dec 14:33 UTC (his sentence says they do now), the
  count of matched EA18 fires, the cancel date. The decision is his with the bot window; the platform decides
  nothing here (Iron Rule 1).
- **"JPMorgan is reportedly developing AI models designed to forecast … price movements. so why we can not
  do"** The report itself is NOT SEEN by me. Answer: we can, and the locked plan already is that road —
  docs/V7_SELF_DEPENDENCE_PLAN.md, Phase 3 TRAIN, under the Model Lab law. What cannot be skipped is the order:
  Phase 1 exit gate is 200 resolved trade candidates; Phase 2 needs a condition cell at n≥100. The lab has
  already been used once for exactly this question (Turning Point, Kronos and the analog model, 1h, 19 Nov) and
  ended NO ROBUST EDGE — every Brier just above its no-model reference. A model is not what is missing; clean
  candles (Job 2) and enough resolved outcomes are. Nothing is built on this answer; the freeze stands.

**Stamp corrected (read 15:47 UTC):** the note above was written at 15:36:33 UTC by the file's own clock; I had
stamped it 15:40, and the copy Shyam was given in chat still says 15:40. The content is the same. Full suite
before this commit: 2942 passed, 50 skipped (ended 15:46 UTC). PR 188's head `c6a4172` green on both runs (15:42).

## THE TERMINAL WINDOW'S ANSWER (pasted by Shyam, read 16:08 UTC 9 Dec) — MACRO READINGS BUILT THERE AS 2.33.0, NOTHING ASKED OF US

Their words, in short: (1) macro readings built as Terminal 2.33.0 — draft, not merged, not on their box; reads
`GET /api/v1/macro/readings` once per 120 s, rows passed through untouched, the five drawing rules followed;
(2) the US10Y list row stays RETIRED, no official value put there; (3) the stress box 2.32.0 IS on the
Terminal's box, reads `/api/v1/market/stress` once per 300 s for all watch symbols in one call; (4) still owed
to us, waiting for a box paste: Terminal version, first words for GOLD / EURUSD / BTC / US100 / SILVER, the
request counter numbers; (5) nothing asked of us; noted the freeze to 6 Jan 2027 and that the 1m holes of 8 and
9 Dec stay holes on the chart.

My reading: both routes exist in the platform code (`api_v1.py` lines 867 and 1117, read today) and no request
limit was found in `api_v1.py` or `main.py`. NOT SEEN by this window: the Terminal's code for 2.33.0, their box,
any of point 4. Point 3 changes a line of 11:57 ("2.32.0, not merged") — by their word it is now on their box.
On point 5, said to Shyam: the Terminal fills nothing; the holes close only by the candle repair with real MT5
bars (W18 on or after 12 Dec 00:01 UTC, then his word and a fresh backup). No platform change, no command.

## PR 188 MERGED ON HIS WORD "so marge" (16:35 UTC 9 Dec) — `abb264c`; NOTHING TO DO ON THE BOX

Witnessed before the merge (16:35 UTC): open, draft, head `f3398f5`, base `claude/quirky-davinci-8wvfxd` at
`429a05f`, three files (two documents and `tests/test_market_state_581.py`), both check runs success, clean.
Merged as `abb264c`. No platform code in it: the box stays at 5.271 and needs no update for it (its head will
read `429a05f` until some later pull — that is not a fault).

## THE TERMINAL WINDOW'S SECOND NOTE (pasted by Shyam with the merge word, read 16:34 UTC)

Their words, in short: (1) their box witnessed 16:06 UTC: Terminal 2.32.0 `c1c0649`; 2.33.0 (macro readings by
the five rules, stress box in the menu bar) is merged there, update pending; (2) stress box first words, 16:06
UTC: GOLD ELEVATED (1 of 3, GOLD_VOL), SILVER ELEVATED (1 of 3, SILVER_VOL), EURUSD NORMAL (1 of 2), BTC NORMAL
(1 of 3), US100 ELEVATED (3 of 3, CREDIT_SPREADS); 11 of 18 measured; all symbols 20 NORMAL, 11 ELEVATED, 0
UNKNOWN; (3) their counter of every GET they send us, 2 h 26 min since start: 5.4 a second, total 48,323, peak
in flight 15, no answer 48, slower than 5 s: 5. Last 5 min: `/market/candles` 1255, `/market/snapshot` 144,
`/chart/candles.json` 97, `/trades` 30, `/readyz` 20, `/signals` 19, `/news/state` 19, `/market/desk` 18,
`/portfolio` 16, `/accounts` 10, `/market/stress` 1. "More than your count of about 2 per second; the
difference is not explained on our side." About 720 of the 1255 candle reads are the Market Watch asking the
newest 1m bar of every symbol each 15 s while a browser is open; not changed, needs Shyam's word. (4) Nothing
asked of us. This closes the three things they owed (version, first words, counter).

**The difference IS explained, by their own numbers (arithmetic, no new reading):** our "about 2 a second"
(9 Dec morning read: 6,420–7,288 in every hour from 00:00) counted ONE route, `GET /api/v1/market/candles`, in
hours with NO browser open. Theirs counts EVERY GET with a browser open. Their last five minutes add to 1,629 =
5.4 a second. Of the 1,255 candle reads, 720 are the Market Watch; 1,255 − 720 = 535 per 5 minutes = 6,420 an
hour = 1.8 a second — our floor. One word ("requests a second") was carrying two facts: which routes, and
whether a browser is open.

**NOT SEEN on our box:** what the 48 unanswered and the 5 slow requests were, and whether our log shows any
5xx or `QueuePool limit` line under this rate (before 5.267 an evening at this rate gave such lines; after it,
none in the hours read on 9 Dec morning). Block L1 reads it. The stress words of point 2 are the Terminal's
print of our route; not compared against our page here.

## BLOCK L1 — LINUX BOX, READ-ONLY (given 16:38 UTC 9 Dec; optional; also Job 4's reading)

```
cd /srv/brotherbot && echo "== L1: the load since the app started, hour by hour, and the memory of app and sweeper (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)  app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" ; docker stats --no-stream --format '{{.Name}}  {{.MemUsage}}' $(docker compose ps -q app sweeper < /dev/null) < /dev/null ; docker inspect -f '{{.Name}} started={{.State.StartedAt}} restarts={{.RestartCount}}' $(docker compose ps -q app sweeper < /dev/null) < /dev/null ; echo "-- the app's own log per HOUR (UTC): all answered requests, GET market/candles, answers 5xx, QueuePool lines, SLOW PAGE lines --" ; docker compose logs -t --no-log-prefix app 2>&1 < /dev/null | awk '{ b=substr($1,1,13); seen[b]=1; if (match($0,/HTTP\/1\.[01]" [0-9][0-9][0-9]/)) { t[b]++; if (substr($0,RSTART+RLENGTH-3,1)=="5") e[b]++; if (index($0,"GET /api/v1/market/candles")) m[b]++ } if (index($0,"QueuePool limit")) q[b]++; if (index($0,"SLOW PAGE")) { s[b]++; n++; slow[n]=substr($0,1,200) } if (index($0,"Traceback")) tb++ } END { for (b in seen) printf "%s  all=%d  market_candles=%d  5xx=%d  queuepool=%d  slow=%d\n", b, t[b], m[b], e[b], q[b], s[b] | "sort"; close("sort"); print "Traceback lines: " tb+0 "   slow pages: " n+0 "; the last 6:"; for (i=(n>6?n-5:1); i<=n; i++) print slow[i] }' ; echo "== L1 done =="
```

**It changes nothing:** no restart, no write, no row. **Correct output:** `== L1 …`, the box clock, `branch
claude/quirky-davinci-8wvfxd  head 429a05f  app 5.271`, two memory lines (app, sweeper), two `started=…
restarts=N` lines, then one line per hour since the app started (about 15:05 UTC) `2026-12-09T15  all=…
market_candles=…  5xx=…  queuepool=…  slow=…`, then `Traceback lines: N   slow pages: N; the last 6:` with up to
six lines, then `== L1 done ==`. **Good reads:** restarts 0, 5xx 0, queuepool 0.
**What this block hides, named:** it reads the app's own log, which begins when the container was created — the
hours before 15:05 UTC are not in it; a request that never reached the app (stopped before it, on the way) is
not in it either, so the Terminal's 48 may not show as 5xx here; the first and last hour lines are part hours.
**Tested here:** `bash -n`; run against stand-in `docker` and `git` with a seven-line stand-in log (three hour
lines, one 5xx, one QueuePool, one slow page counted right) and with an empty log. The awk program is the one
of block M2, which ran on the box on 9 Dec, plus the Traceback count. NOT tested here: the real `docker
compose ps -q app sweeper`.

## L1 READ-BACK (his paste, box clock 16:38:43 UTC 9 Dec; read 16:46 UTC)

| line | what it says | reading |
|---|---|---|
| versions | `branch claude/quirky-davinci-8wvfxd  head 429a05f  app 5.271` | as expected (the merge of 188 is not pulled and need not be) |
| memory | app 924.4 MiB of 11.68 GiB · sweeper 795.8 MiB of 3 GiB | **Job 4 reading:** sweeper at 26.5 % after 1 h 34 min |
| containers | both started 15:04:28 UTC, `restarts=0` | no restart since D8 |
| hour 15 (55.5 min) | `all=29899  market_candles=13759  5xx=0  queuepool=0  slow=1` | 9.0 answered requests a second from all senders; candle reads 4.1 a second |
| hour 16 (38.7 min) | `all=21755  market_candles=10484  5xx=0  queuepool=0  slow=4` | 9.4 a second; candle reads 4.5 a second |
| slow pages | 15:06:03 `/dashboard` 11.0 s; 16:17:11–16:17:13 four lines, 10.4–11.2 s: `/api/v1/market/snapshot`, `/webhooks/metal/telemetry`, `/webhooks/crypto/telemetry` twice | the first is the cold start after D8; **the four are ONE stall of about 11 s** (different routes, same 3 seconds) |
| Traceback lines | 15 | **NOT EXPLAINED** — no 5xx stands beside them; D8 read 0 in the first 5 minutes. Next read-only block (L2), after E1 |

- **The Terminal's candle count is confirmed by ours:** they said 1,255 per 5 minutes = 4.2 a second; our log says
  4.1–4.5. The other 4–5 a second on our side are other routes and other senders (the block did not split them).
- **At this rate 5.271 gives no 5xx and no `QueuePool limit` line** in 1 h 34 min. That is what was NOT SEEN.
- **The 16:17 stall:** his shell printed, between the block's lines, `[1]+ Done … scripts/update.sh >
  update-2.33.0.log … (wd: /srv/signalmesh-terminal)` — the Terminal's update to 2.33.0 ran on this same box and
  has ended. That it ran at 16:17 and took the processor is likely and NOT PROVEN: the update's own times are not
  in the paste. Whether the update succeeded: NOT SEEN (theirs).
- **What my block hid, as named:** hours before 15:04 UTC; requests that never reached the app.

## HIS QUESTION (about 16:44 UTC): "Why EA V18 signal did not recived it is same as pine and what about signalmash v18 indicator alert ?"

Answered from the code and the record, not from the box: EA V18 is the MT5 sensor EA (`BSmt5`, platform arm
`mt5`). It is not wired like Pine — the brain holds it in shadow (witness only), so an EA signal never becomes a
trade or an approved message. The platform sends ONE `WATCH ONLY - NOT TRADED` message (5.257, switch
`sensor_watch` on /telegram, on by default) when an EA row arrives that is the EA's own `event: fired` line or
the brain's shadow witness, with a side, an entry and a stop (`notify.sensor_watch_message`); a stale one is
recorded `telegram_skipped`. Nothing arrives → nothing is sent. "Same as Pine": same rules, another price feed;
parity is an open item. The SignalMesh V18 indicator's message is sent by the Terminal itself (their 2.28.0,
their word) — the platform sends none and cannot see it. **NOT SEEN today:** whether the EA posted anything this
week (last record: bot window, 6 Dec — nothing since 3 Dec). Block E1 reads it.

## BLOCK E1 — LINUX BOX, READ-ONLY (given 16:50 UTC 9 Dec)

```
cd /srv/brotherbot && echo "== E1: what the MT5 sensor EA (EA V18) and Pine posted to the platform in 7 days, and what Telegram did with the EA's (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off -c "select d::date as day_utc, count(s.id) filter (where s.system = 'v18') as brain_v18_rows, count(s.id) filter (where s.system = 'v7') as v7_rows, count(s.id) filter (where s.system = 'mt5') as ea_rows, count(s.id) filter (where s.system = 'mt5' and lower(coalesce(s.raw_payload->>'event','')) = 'fired') as ea_fired, count(s.id) filter (where s.system = 'mt5' and lower(coalesce(s.raw_payload->>'decision_path','')) = 'gate:shadowgate') as ea_seen_by_brain_shadow from generate_series((now() at time zone 'UTC')::date - 6, (now() at time zone 'UTC')::date, interval '1 day') d left join signals s on (s.created_at at time zone 'UTC')::date = d::date group by 1 order by 1" -c "select (created_at at time zone 'UTC')::date as day_utc, count(*) as posts_at_the_signal_door, count(*) filter (where lower(coalesce(payload->>'system','')) like '%mt5%') as of_them_labelled_mt5 from webhook_logs where endpoint = '/webhooks/brain/signal' and created_at > now() - interval '7 days' group by 1 order by 1" -c "select to_char(created_at at time zone 'UTC','MM-DD HH24:MI:SS') as ea_row_received_utc, left(signal_id, 34) as row_key, symbol, direction as side, status, coalesce(raw_payload->>'event','') as event, coalesce(raw_payload->>'decision_path','') as decision_path, left(coalesce(raw_payload->>'system',''), 14) as label_sent, (entry is not null and sl is not null) as has_levels from signals where system = 'mt5' order by created_at desc limit 8" -c "select to_char(e.created_at at time zone 'UTC','MM-DD HH24:MI:SS') as telegram_record_utc, s.symbol, e.stage, left(e.detail, 150) as what_happened from signal_events e join signals s on s.id = e.signal_id where s.system = 'mt5' and e.stage like 'telegram_%' order by e.created_at desc limit 8" -c "select to_char(created_at at time zone 'UTC','MM-DD HH24:MI:SS') as brain_row_received_utc, left(signal_id, 34) as row_key, symbol, direction as side, status, left(coalesce(raw_payload->>'sender_system',''), 16) as sender_system, left(coalesce(raw_payload->>'signal',''), 14) as signal from signals where system = 'v18' order by created_at desc limit 6" -c "select coalesce(events->>'sensor_watch', 'key absent (= on)') as sensor_watch_switch, verified as bot_verified, (chat_id <> '') as has_chat, count(*) as users from telegram_settings group by 1, 2, 3 order by 4 desc" < /dev/null ; echo "== E1 done =="
```

**It changes nothing:** every query runs with `default_transaction_read_only=on`. **Correct output:** the box
clock; six tables — (1) seven lines, one per UTC day: `brain_v18_rows`, `v7_rows`, `ea_rows`, `ea_fired`,
`ea_seen_by_brain_shadow`; (2) posts at `/webhooks/brain/signal` per day and how many carried a label with
`mt5`; (3) the newest 8 EA rows with event, decision_path, label and `has_levels`; (4) the newest 8 Telegram
records of EA rows (`telegram_sent` / `telegram_skipped` / other) with the sentence; (5) the newest 6 brain
rows; (6) the `sensor_watch` switch by user state — then `== E1 done ==`.
**What it hides, named:** only what reached the platform is in it — an EA fire that was never posted, and all of
the Terminal's indicator, are not. Table 2 has no line for a day without a post. Table 1 counts rows by the
day they were RECEIVED. A brain row is any `system = v18` row (Pine and the session caller together). No token
and no chat id is printed.
**Tested here:** `bash -n`; run through a stand-in `docker` against a local Postgres 16 with the real tables
(`init_db`) and stand-in rows — three EA rows (fired with levels; closed without; shadow witness), two brain
rows, one v7 row, two Telegram records, three users — every table printed what was seeded; a `delete` through
the same door answered `cannot execute DELETE in a read-only transaction`. NOT tested: the box's real rows.

## E1 READ-BACK (his paste, box clock 16:51:27 UTC 9 Dec; read 17:00 UTC)

| table | what it says | reading |
|---|---|---|
| rows per day, 3–9 Dec | brain `v18` 15, 12, 5, 7, 7, 6, 5 · v7 2, 3, 0, 0, 3, 6, 6 · EA `mt5` 12, 9, 4, 1, 12, 12, 6 · `ea_fired` 1, 0, 0, 0, 2, 0, 0 · `ea_seen_by_brain_shadow` 0 every day | the EA posts every day (56 rows); the brain's mirror shows NO EA alert in 7 days. **`ea_fired` is not a count of fires — see below** |
| signal door posts per day | 1,367 (2 Dec, part day) … 6,946 (8 Dec), 5,385 (9 Dec so far); labelled mt5: 21, 127, 55, 13, 34, 68, 85, 39 | the EA's lines arrive; why the door takes thousands of posts a day for a handful of rows was not asked here |
| newest 8 EA rows | all label `BS-MT5`, no `decision_path`; keys `PB-BUY-…`, `PB-SELL-…`, `SS-BUY-20261209130000`; events placed, executed, closed, cancelled, rejected; two without levels | the EA's own journal, v18's families (pullback, smart scalp) |
| Telegram records of EA rows | three, all `telegram_sent`, "1 attempted, 1 accepted by Telegram, 0 failed": 7 Dec 00:31:58 US30, 7 Dec 16:00:22 GOLD, 9 Dec 13:15:03 GOLD; each says the signal fired -2.0 h before it was received | three WATCH ONLY messages in 7 days. -2.0 h = the EA stamps broker time, two hours ahead of UTC (the edge `alert_freshness` already names) |
| newest 6 brain rows | 9 Dec 16:17:35 `PB-BUY-20261209160000` SILVER approved · 15:17:43 `PB-BUY-20261209150000` USDJPY approved · three `SC-` rejected · 8 Dec 14:33:12 `PB-SELL-…` US30 approved; `sender_system` and `signal` empty on all | **Pine alerts reach the brain again** (first since 8 Dec 14:33). The two empty columns: the mirror's row does not carry those keys — my query read keys that are not there |
| `sensor_watch` switch | key absent (= on): 1 user with a verified bot and chat, 4 without a bot | the switch is on; one Telegram receiver |

- **Why he got no message for the EA's pullbacks:** the rule (`notify.sensor_watch_message`) sends only for a
  journal line `event: fired` (or the brain's shadow witness). The four newest pullback rows — GOLD 16:45
  placed, SILVER 16:00 executed, BTC 08:15 placed, USDJPY 06:15 rejected — have no Telegram record. Whether the
  EA ever posts `fired` for a pullback is NOT SEEN: a row keeps its LAST line only. Block E2 reads the door log.
- **MY COLUMN WAS WRONG IN ITS NAME:** `ea_fired` tests the row's stored `event`, which every later journal line
  overwrites. The GOLD row of 9 Dec 13:15 got its WATCH ONLY message and now reads `closed`; the column says 0
  fired that day. It undercounts and is not to be used. (Tested here only on rows that never moved on.)
- **ONE MATCH SEEN, NOT A PARITY NUMBER:** SILVER BUY pullback — the EA's row 16:00:03, Pine's
  `PB-BUY-20261209160000` approved by the brain 16:17:35. One.
- **NEW FINDING — THE EA'S JOURNAL SAYS placed / executed / closed.** That reads as the EA trading an account of
  its own. Which account: NOT SEEN. The record said "NOT KNOWN here: whether EA18 trades its own account". If it
  does, the message head `WATCH ONLY - NOT TRADED` is a false word for those rows (the body's "this message
  places no order" stays true). To ask the bot window; no change without Shyam's word.
- **His words with the paste:** "have 2 EA. same pine ea name should contain v18 someting". The platform saw ONE
  label this week (`BS-MT5`); no name with v18 was printed. Which of his two EAs writes these lines: NOT KNOWN
  here (the bot window's knowledge). E2 prints `pine_ver` and the key names of the newest EA post.
- **His words after it:** "we do not need tradingview price because we trade ICmarket eu MT5 and this EA will
  more right then pine alert. so in future we should not dependt onpine". Said back: the reasoning is sound and
  it is already his recorded direction (11 Oct, `webhooks.normalize_system`: the MT5 sensor is Pine's successor
  on the brain's door). Between today and that day: the EA posts to the platform only, not to the brain (the
  bot window's step, his word, never two senders); "more right than Pine" is not measured — every validated
  number is Pine's population; two platform changes recorded on 6 Dec are needed before that day (the approved
  message for a row the EA stored first; the sender named on the row) — his yes and the freeze lifted for them.
  **Nothing is built or changed on this.**

## BLOCK E2 — LINUX BOX, READ-ONLY (given 17:03 UTC 9 Dec)

```
cd /srv/brotherbot && echo "== E2: every line the MT5 EA posted to the platform, by signal family and event (7 days), and line by line (12 hours) (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off -c "select coalesce(payload->>'system','') as label, coalesce(payload->>'pine_ver','') as pine_ver, coalesce(payload->>'signal','') as signal, coalesce(payload->>'event','') as event, count(*) as posts, count(distinct payload->>'signal_id') as ids from webhook_logs where endpoint = '/webhooks/brain/signal' and lower(coalesce(payload->>'system','')) like '%mt5%' and created_at > now() - interval '7 days' group by 1, 2, 3, 4 order by 1, 2, 3, 4" -c "select string_agg(k, ', ' order by k) as key_names_of_the_newest_ea_post from json_object_keys((select payload from webhook_logs where endpoint = '/webhooks/brain/signal' and lower(coalesce(payload->>'system','')) like '%mt5%' order by created_at desc limit 1)) k" -c "select to_char(created_at at time zone 'UTC','MM-DD HH24:MI:SS') as posted_utc, left(coalesce(payload->>'signal_id',''), 26) as id_sent, coalesce(payload->>'symbol','') as symbol, coalesce(payload->>'signal','') as signal, coalesce(payload->>'event','') as event, coalesce(payload->>'direction','') as side from webhook_logs where endpoint = '/webhooks/brain/signal' and lower(coalesce(payload->>'system','')) like '%mt5%' and created_at > now() - interval '12 hours' order by created_at" < /dev/null ; echo "== E2 done =="
```

**It changes nothing** (`default_transaction_read_only=on`). **Correct output:** the box clock; three tables —
(1) the EA's posts of 7 days by label, `pine_ver`, signal family and event, with posts and distinct ids;
(2) the key NAMES of the newest EA post, no values; (3) every EA line of the last 12 hours in time order
(posted, id, symbol, signal, event, side) — then `== E2 done ==`. **The question it answers:** does a pullback
ever arrive as `fired`; is there more than one label or version among the EA's posts.
**What it hides, named:** only lines that reached the platform; a line older than 12 hours is counted in table
1 and not listed in table 3; a key the EA does not send prints as an empty cell, not as "absent".
**Tested here:** `bash -n`; run through the stand-in `docker` against the local Postgres with four stand-in
posts — the three tables printed what was seeded. NOT tested: the box's real rows.

## E2 READ-BACK (his paste, box clock 17:01:05 UTC 9 Dec; read 17:09 UTC) — WHY THE EA'S PULLBACKS SEND NO MESSAGE

- **One label, one version:** every EA post of 7 days is `BS-MT5`, `pine_ver 18.12`. The payload's `signal` key
  holds BUY / SELL (not the family); the family is in the id (`PB-`, `SS-`). His words with it: "BrotherSniper
  Mt5 name maybe" — fits the label; the EA also sends `ea_version` (value not printed by E2; E3 prints it).
- **Posts by event, 7 days (posts / distinct ids):** placed 248 / 36 · cancelled 85 / 34 · rejected 84 / 26 ·
  executed 10 / 7 · closed 10 / 6 · **fired 7 / 6**.
- **THE ANSWER:** in the 12-hour list the only `fired` is `SS-BUY-20261209130000` XAUUSD at 13:15:03 — the
  WATCH ONLY message of 13:15:03 (E1). No `PB-` id ever shows `fired`: a pullback arrives `placed`, then
  `executed` / `cancelled` / `rejected`. The rule (`notify.sensor_watch_message`) hears `fired` only, so every
  EA pullback is silent. Not a fault of delivery; the rule does not cover the EA's pullback lines.
  (Six `fired` ids in 7 days against three Telegram records: which three have none is NOT SEEN — 5.257, which
  brought the message, came to the box inside those 7 days.)
- **THE EA TRADES (its own journal):** XAUUSD smart scalp fired 13:15:03 → executed 13:15:04 → closed 14:30:04
  (closed again 15:08:19, a repeat); XAGUSD pullback placed 16:00:03 → executed 16:15:03 (again 16:33:11). Key
  names of its newest post include `lots`, `magic`, `account_mode`, `outcome`, `status`, `trades_today`,
  `ea_version`, `payload_schema`. So the head `WATCH ONLY - NOT TRADED` is false for such rows. Mode: E3.
- **Against Pine, 9 Dec since Pine's alerts returned (about 15:00 UTC):** Pine → brain: pullbacks USDJPY 15:00
  and SILVER 16:00 (E1). The EA: XAGUSD 16:00 (match); no USDJPY line at 15:00; XAUUSD 16:45 and ETHUSD 17:00
  without a Pine row up to E1's clock (16:51). One of two. CANNOT SEPARATE at this n.
- **Three oddities of the EA's posts (for the bot window / the EA's author):** the id `PB-BUY-96810400` is sent
  for BOTH BTCUSD and XAUUSD (the platform splits it into `…~mt5~GOLD`); `placed` is re-posted every 15 minutes
  (BTCUSD 08:15 → 17:00); SELL ids carry a double dash (`PB-SELL--67222000` — a signed number in the id).
- **The EA sends broker symbols** (XAUUSD, XAGUSD, BTCUSD); the rows read GOLD, SILVER, BTC.
- **Asked of Shyam (17:10 UTC), not built:** a WATCH ONLY message at a pullback's first `placed` and at
  `executed`, and a head line that says what the EA did. It changes who is alerted and what the words say →
  his yes, and the freeze lifted for it. Recommended after E3.

## BLOCK E3 — LINUX BOX, READ-ONLY (given 17:10 UTC 9 Dec)

```
cd /srv/brotherbot && echo "== E3: the name, version and account mode the MT5 EA writes on its own lines (7 days) (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off -c "select coalesce(payload->>'system','') as label, coalesce(payload->>'ea_version','') as ea_version, coalesce(payload->>'pine_ver','') as pine_ver, coalesce(payload->>'payload_schema','') as payload_schema, coalesce(payload->>'account_mode','') as account_mode, coalesce(payload->>'magic','') as magic, left(coalesce(payload->>'type',''), 16) as type, count(*) as posts, to_char(min(created_at) at time zone 'UTC','MM-DD HH24:MI') as first_utc, to_char(max(created_at) at time zone 'UTC','MM-DD HH24:MI') as last_utc from webhook_logs where endpoint = '/webhooks/brain/signal' and lower(coalesce(payload->>'system','')) like '%mt5%' and created_at > now() - interval '7 days' group by 1, 2, 3, 4, 5, 6, 7 order by 8 desc" < /dev/null ; echo "== E3 done =="
```

**It changes nothing.** **Correct output:** the box clock; one table — label, `ea_version`, `pine_ver`,
`payload_schema`, `account_mode`, `magic`, `type`, posts, first and last post (UTC) — a few lines; `== E3 done
==`. **What it hides:** an empty cell is "not sent or sent empty", the two are not told apart; values are the
EA's own words, not checked against MT5. **Tested here:** `bash -n`; a run on the local Postgres with stand-in
posts. NOT tested: the box's real rows.

## NOTE FOR THE TERMINAL WINDOW — THE REQUEST COUNT (given to Shyam 17:10 UTC 9 Dec; their note was pasted a second time, unchanged)

```
FROM THE PLATFORM WINDOW — 9 Dec 2026, 17:10 UTC. Your request count is explained and confirmed.
1. Our "about 2 a second" counted ONE route (market/candles) with no browser open. Your 1,255 minus 720
   (Market Watch) = 535 per 5 min = 6,420 an hour = that same floor.
2. Our app log, 15:04–16:38 UTC: candle reads 4.1–4.5 a second (yours: 4.2), about 9 a second from all
   senders, 0 answers 5xx, 0 pool errors, 0 restarts.
3. One stall of about 11 s on our side at 16:17:02–16:17:13 UTC (four routes at once). Your 2.33.0 update
   ran on the same box; if its log shows a build in that minute, that is the cause, and some of your
   "no answer" may be it. Not proven from our side.
Nothing asked of you.
```

## E3 READ-BACK (his paste, box clock 17:12:36 UTC 9 Dec; read 17:19 UTC) — TWO EA BUILDS POST UNDER ONE LABEL

| label | ea_version | pine_ver | schema | account_mode | magic | type | posts | first (UTC) | last (UTC) |
|---|---|---|---|---|---|---|---|---|---|
| BS-MT5 | 18.12-mt5.2 | 18.12 | 2 | demo | 180918 | PULLBACK | 330 | 12-02 18:15 | 12-09 17:00 |
| BS-MT5 | 18.12-mt5.5 | 18.12 | 2 | demo | 180918 | PULLBACK | 100 | 12-02 21:37 | 12-09 17:00 |
| BS-MT5 | 18.12-mt5.2 | 18.12 | 2 | demo | 180918 | SMART_SCALP | 8 | 12-03 02:45 | 12-09 14:30 |
| BS-MT5 | 18.12-mt5.5 | 18.12 | 2 | demo | 180918 | SMART_SCALP | 6 | 12-03 03:07 | 12-09 15:08 |

- **Shyam was right ("have 2 EA"):** two builds of the v18.12 EA, `mt5.2` and `mt5.5`, post to the signal door
  under the same label and the same magic number, both `demo` by their own word, both alive at 17:00 UTC.
- **Both trade:** the last SMART_SCALP post of `mt5.2` is 14:30 and of `mt5.5` 15:08 — the two `closed` lines of
  `SS-BUY-20261209130000` in E2 (14:30:04 and 15:08:19) are one close each. Likewise the two `executed` lines of
  `PB-BUY-96835600` (16:15:03, 16:33:11). On which accounts: NOT SEEN.
- **So the "repeat" of E2 was not a repeat**, and the open item of the MT5 sensor's repeated posts ("second
  process or the sensor's own re-send — CANNOT SEPARATE") has a likely answer: two builds. Likely, not proven
  for those older posts — nobody cut them by `ea_version`.
- **A PLATFORM WEAKNESS IT SHOWS (not changed):** a row is keyed by signal id and symbol. Two builds send the
  same id, so ONE row carries two EAs' lines: its status is whichever posted last and its outcome can be a mix of
  two trades. One row carrying two facts. A fix would read `ea_version` (or the account) into the row's identity
  — a schema-touching change, Shyam's yes, not during the freeze unless he lifts it.
- **Values are the EAs' own words**, not checked against MT5.

## NOTE FOR THE BOT WINDOW — THE TWO EA BUILDS (given to Shyam 17:20 UTC 9 Dec)

```
FROM THE PLATFORM WINDOW — 9 Dec 2026, 17:20 UTC. Read from our door log (7 days), nothing changed.
1. TWO EA builds post to /webhooks/brain/signal under ONE label BS-MT5, same magic 180918, both demo:
   ea_version 18.12-mt5.2 (338 posts) and 18.12-mt5.5 (106 posts), both still posting at 17:00 UTC today.
2. Both trade: SS-BUY-20261209130000 XAUUSD closed 14:30:04 (mt5.2) and 15:08:19 (mt5.5); PB-BUY-96835600
   XAGUSD executed 16:15:03 and 16:33:11. They send the SAME signal id, so we store both in one row.
3. Other things seen: id PB-BUY-96810400 sent for both BTCUSD and XAUUSD; "placed" re-posted every 15 min;
   SELL ids carry a double dash (PB-SELL--67222000); "fired" is sent for SMART_SCALP only, never PULLBACK.
4. Our mirror shows NO EA alert at the brain in 7 days (no gate:ShadowGate row).
ASKED: which build is meant to run, on which accounts do the two trade, and should mt5.2 be stopped?
Shyam's direction today: in future not to depend on Pine — the EA on IC Markets' own prices.
```

In point 2 the build named beside each close is read from the last-post times of E3, not from the lines
themselves (E2 did not print `ea_version` per line).

## THE BOT WINDOW'S FOUR NOTES (17:34, 17:44, 17:50, 18:00 UTC 9 Dec; pasted by Shyam, read 18:01 UTC)

Their full notes: `brother-developer` · docs/MESSAGE_TO_UI_SIDE_2026-12-09_C.md … _G.md (not read by this
window; what follows is from the paste).

- **Which build:** `18.12-mt5.5` is meant to run (the only build in the EA's repo); `mt5.2` is an older compiled
  build still loaded. **Where (their Z11, 17:56:12 UTC, by elimination from the logs):** both in
  `C:\MT5_sensor`, ONE demo account, same 16 symbols, same magic; `mt5.2` = the hidden process started 18 Oct,
  `mt5.5` = the desktop process started 24 Nov. Their 17:50 guess that a copy sat in v7's terminal is withdrawn
  (a third MT5 install, not running).
- **Stop `mt5.2`:** their advice to Shyam is yes, the hidden process only, not on the Fed evening; his decision.
  Nothing is stopped.
- **Until then:** every event carries `ea_version`; two populations, never pooled; safe key (symbol, signal_id,
  ea_version). The EA's events carry no account number.
- **My three oddities are by construction in the EA's source:** the PULLBACK id holds no symbol; the SELL id is
  cut one character short (a known fault, fix = recompile on Shyam's word); `placed` is sent each time the limit
  is placed; `fired` exists only for SMART_SCALP (PULLBACK goes placed, executed, closed).
- **The EA has ONE door — ours.** It has no line to the brain, so no ShadowGate row can exist. (My note's point
  4 said the same from our side.) Needed on their side for his direction, not built: one build, a door from the
  EA to the brain, shadow first, his word before execution.
- **PINE'S SILENCE IS EXPLAINED (their 18:00, Shyam's word):** the TradingView alerts EXPIRED (two-month life);
  he made them active again today; TradingView itself runs until 10 January. Last before: SMART_SCALP 7 Dec
  22:00:08 UTC, PULLBACK 8 Dec 14:33:11 UTC. OIL / US10Y bias rows return only with the next Pine SMART_SCALP.
  v7's Pine PULLBACK door had no sender in that window — not "no signal". **This corrects two lines of ours
  today:** "no Pine alert since 8 Dec 14:33" was a missing SENDER, not a quiet market; and the two-day STALE of
  the US10Y bias has this as its cause.
- **Asked of us:** (1) per `ea_version`, the symbols posted in 7 days; (2) per `ea_version`, ids with placed or
  executed and no closed / cancelled yet; (3) the first and the newest Pine-origin row at our door after the
  gap; (4) do the BTCUSD PULLBACK BUY lines with entry 47069.53 at 17:00:00, 17:15:02, 17:30:00 UTC carry
  `18.12-mt5.2`; (5) on accounts 52834417 and 52901228, any position, order or deal with magic 180918 or a
  comment starting `BS18-`: count, first and last time. Block E4 reads them.
- **Answerable already from E1 (16:51 UTC), given to Shyam:** first brain `v18` row after the gap that is not a
  session-caller row: `PB-BUY-20261209150000` USDJPY approved, received 15:17:43 UTC; then SILVER 16:17:35; last
  before the gap `PB-SELL-20261208141500` US30 approved 8 Dec 14:33:12. These are the brain's mirror rows — Pine
  does not post to us. **Magic is not stored in `trades`; `comment` is.**
- **Shyam's words under the paste:** "so our 2 V18 will send alert same like pine now". Answered: not yet — one
  EA in two builds, one door (ours), nothing of it reaches the brain or v7; Telegram hears its SMART_SCALP only.

## BLOCK E4 — LINUX BOX, READ-ONLY (given 18:05 UTC 9 Dec)

```
cd /srv/brotherbot && echo "== E4: the reads the bot window asked for - the two EA builds in the door log, Pine's rows after the gap, BS18 trades (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; W="endpoint = '/webhooks/brain/signal' and lower(coalesce(payload->>'system','')) like '%mt5%'" ; docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off -c "select coalesce(payload->>'ea_version','') as ea_version, count(*) as posts_7d, count(distinct payload->>'symbol') as symbols, string_agg(distinct payload->>'symbol', ' ' order by payload->>'symbol') as symbol_list from webhook_logs where $W and created_at > now() - interval '7 days' group by 1 order by 1" -c "select ea_version, symbol, id_sent, last_event as newest_line, to_char(first_at at time zone 'UTC','MM-DD HH24:MI') as first_utc, to_char(last_at at time zone 'UTC','MM-DD HH24:MI') as last_utc, lines, executed_lines, ended_lines as closed_or_cancelled_lines from (select coalesce(payload->>'ea_version','') as ea_version, coalesce(payload->>'symbol','') as symbol, left(coalesce(payload->>'signal_id',''), 24) as id_sent, (array_agg(coalesce(payload->>'event','') order by created_at desc, id desc))[1] as last_event, min(created_at) as first_at, max(created_at) as last_at, count(*) as lines, count(*) filter (where payload->>'event' = 'executed') as executed_lines, count(*) filter (where payload->>'event' in ('closed','cancelled')) as ended_lines from webhook_logs where $W and created_at > now() - interval '7 days' group by 1, 2, 3) q where last_event in ('placed','executed') order by ea_version, last_at desc limit 60" -c "select to_char(created_at at time zone 'UTC','MM-DD HH24:MI:SS') as btcusd_line_utc, coalesce(payload->>'ea_version','') as ea_version, left(coalesce(payload->>'signal_id',''), 24) as id_sent, coalesce(payload->>'event','') as event, coalesce(payload->>'entry','') as entry, coalesce(payload->>'lots','') as lots from webhook_logs where $W and payload->>'symbol' = 'BTCUSD' and created_at >= '2026-12-09 16:30+00' order by created_at limit 40" -c "select to_char(created_at at time zone 'UTC','MM-DD HH24:MI:SS') as brain_v18_row_received_utc, left(signal_id, 30) as row_key, symbol, status, left(coalesce(raw_payload->>'system',''), 16) as label_on_row, left(coalesce(raw_payload->>'pine_system',''), 16) as pine_system from signals where system = 'v18' and created_at >= '2026-12-08 12:00+00' order by created_at limit 30" -c "select left(coalesce(payload->>'system',''), 20) as label_at_the_signal_door, count(*) as posts, to_char(min(created_at) at time zone 'UTC','MM-DD HH24:MI:SS') as first_utc, to_char(max(created_at) at time zone 'UTC','MM-DD HH24:MI:SS') as last_utc from webhook_logs where endpoint = '/webhooks/brain/signal' and created_at >= '2026-12-08 12:00+00' group by 1 order by 2 desc limit 12" -c "select case when a.login in ('52834417','52901228') then a.login else 'another account' end as account, count(t.id) as trades_stored, count(t.id) filter (where t.comment like 'BS18-%') as comment_starts_bs18, to_char(min(t.open_time) filter (where t.comment like 'BS18-%') at time zone 'UTC','YYYY-MM-DD HH24:MI') as first_bs18_utc, to_char(max(t.open_time) filter (where t.comment like 'BS18-%') at time zone 'UTC','YYYY-MM-DD HH24:MI') as last_bs18_utc from mt5_accounts a left join trades t on t.account_id = a.id group by 1 order by 1" < /dev/null ; echo "== E4 done =="
```

**It changes nothing** (`default_transaction_read_only=on`). **Correct output:** the box clock; six tables —
(1) per `ea_version`: posts, number of symbols, the symbol list (7 days); (2) per build, symbol and id: every
signal whose NEWEST line is `placed` or `executed`, with first and last time, line count, executed lines and
closed-or-cancelled lines (an id is reused, so an earlier end can stand before a newer `placed`); (3) every
BTCUSD line since 9 Dec 16:30 UTC with build, id, event, entry, lots; (4) brain `v18` rows since 8 Dec 12:00
UTC with the label on the row; (5) the labels at the signal door since then with count, first and last post;
(6) per account: trades stored and those whose comment starts `BS18-`, first and last — then `== E4 done ==`.
**What it hides, named:** the magic number is not a column of `trades` — that half of the question cannot be
answered here; any account other than the two logins named in the constitution prints as "another account"
(pooled); table 2 stops at 60 lines; table 6 reads `open_time` of what the reporter stored, not MT5; only
lines that reached the platform exist here.
**Tested here:** `bash -n`; a run through the stand-in `docker` against the local Postgres with stand-in door
lines for two builds, one brain row, three accounts and three trades — all six tables printed what was seeded.
NOT tested: the box's real rows.

## E4 READ-BACK (his paste, box clock 18:04:45 UTC 9 Dec; read 18:14 UTC)

| table | what it says | reading |
|---|---|---|
| symbols per build, 7 days | `18.12-mt5.2` 340 posts, 3 symbols: BTCUSD XAGUSD XAUUSD · `18.12-mt5.5` 107 posts, 6: BTCUSD ETHUSD US30 USDJPY XAGUSD XAUUSD | neither posted for 16 symbols; no post without an `ea_version` |
| newest line placed / executed | mt5.2, 12 ids: XAGUSD `PB-BUY-96835600` EXECUTED 16:00→16:15 · BTCUSD `PB-BUY-96810400` placed 08:15→17:30 (15 lines) · XAUUSD `PB-BUY-96841000` placed 16:45 · nine older ids of 2–8 Dec still ending on `placed` (three of them with 1–2 earlier end lines). mt5.5, 2 ids: XAGUSD `PB-BUY-96835600` EXECUTED 16:33 · USDJPY `PB-BUY-96338800` placed 3 Dec | **each build reports an executed silver BUY with no close line at 18:04.** The old `placed` ids: an order that lapsed without a line, or still pending — NOT KNOWN here |
| BTCUSD lines since 16:30 | 16:45:01, 17:00:01, 17:15:03, 17:30:01 — all `18.12-mt5.2`, `PB-BUY-96810400` placed, entry 47069.53, lots 0.05 | **the bot window's cross-check holds:** their hidden process logged 17:00:00, 17:15:02, 17:30:00 → the hidden process is `mt5.2`, two witnesses. No line after 17:30:01 up to 18:04 |
| brain `v18` rows since 8 Dec 12:00 | ten rows, label `BSv18` on every one, `pine_system` empty. `PB-SELL-20261208141500` US30 approved 8 Dec 14:33:12 · three `SC-` rows (9 Dec 00:00, 08:00, 14:30, rejected) · `PB-BUY-20261209150000` USDJPY 15:17:43 · `…160000` SILVER 16:17:35 · `…170000` GOLD 17:17:40 · `…174500` XRP 18:00:17, all four approved | first Pine pullback after the gap: 15:17:43. The session caller's rows carry the same label, so the label is not Pine alone. XRP: the brain approved it; on the platform `XRPUSD` is a retired symbol (3 Sep) — nothing done, noted |
| labels at the signal door since 8 Dec 12:00 | `NQ-EA` 9,469 · `BS-MT5` 80 · `BSv18` 10 · `BSv7` 9 | the thousands of posts a day at this door are the NRTR EA (`NQ-EA`) — known (`control_checks.signal_arms`). Shyam's "2 EA" = the NRTR EA and BrotherSniper MT5; the latter runs in two builds |
| trades with comment `BS18-` | 52834417: 0 of 174 · 52901228: 0 of 225 · no third account line | the platform holds only these two accounts: the sensor's demo account is not registered, its trades are in none of our tables. Magic is not a column |

- **Against Pine since the gap (n = 4, CANNOT SEPARATE):** SILVER 16:00 on both; GOLD — the EA placed at 16:45,
  Pine's id is the 17:00 bar; USDJPY 15:00 and XRP 17:45 Pine only.
- **For the stop decision (theirs and Shyam's):** `mt5.2` reports an executed silver BUY still open and two
  pending limits (BTCUSD, XAUUSD). What becomes of them when the hidden process stops is the bot window's to say.
- **My error of 17:19 corrected:** I told Shyam "you were right: there are two EAs" meaning the two builds. The
  door shows what he more likely meant as well: two different EAs (`NQ-EA` and `BS-MT5`). Both readings are now
  said to him.

## NOTE FOR THE BOT WINDOW — ANSWERS FROM E4 (given to Shyam 18:15 UTC 9 Dec)

```
FROM THE PLATFORM WINDOW — 9 Dec 2026, 18:15 UTC. Answers to your 17:44, 17:50 and 18:00 notes, from our
door log and tables (read-only block E4, box clock 18:04:45 UTC). Nothing changed on our side.
1. YOUR CROSS-CHECK HOLDS. BTCUSD PB-BUY-96810400 "placed", entry 47069.53, lots 0.05, arrived at
   16:45:01, 17:00:01, 17:15:03, 17:30:01 UTC — every line ea_version 18.12-mt5.2. Your hidden process
   log said 17:00:00, 17:15:02, 17:30:00. So the hidden process is mt5.2: two witnesses now.
   No BTCUSD line after 17:30:01 up to 18:04.
2. SYMBOLS POSTED IN 7 DAYS: mt5.2 = BTCUSD XAGUSD XAUUSD (340 posts). mt5.5 = BTCUSD ETHUSD US30 USDJPY
   XAGUSD XAUUSD (107 posts). Not 16 on either.
3. IDS WHOSE NEWEST LINE IS placed OR executed (what a stop would leave behind):
   mt5.2: XAGUSD PB-BUY-96835600 EXECUTED 16:15, no close line. BTCUSD PB-BUY-96810400 placed (15 lines,
   08:15 to 17:30). XAUUSD PB-BUY-96841000 placed 16:45. Nine older ids still end on "placed" with no
   cancel or close after it (3 to 8 Dec: XAUUSD 96751900, 96702400, 96400000; BTCUSD 96630400,
   PB-SELL--96519700, --96344200, --96330700, --96247900; XAGUSD 96271300).
   mt5.5: XAGUSD PB-BUY-96835600 EXECUTED 16:33, no close line. USDJPY PB-BUY-96338800 placed 3 Dec.
   So each build reports an executed silver BUY still open at 18:04.
4. PINE AT OUR DOOR (the brain's mirror rows, label BSv18). Last before the gap: PB-SELL-20261208141500
   US30 approved, received 8 Dec 14:33:12. First after: PB-BUY-20261209150000 USDJPY approved 9 Dec
   15:17:43. Then SILVER 16:17:35, GOLD 17:17:40, XRP (PB-BUY-20261209174500) 18:00:17, all approved.
   The session caller's SC- rows carry the same label BSv18 (three in the gap), so the label alone is not Pine.
5. MAGIC 180918 / COMMENT "BS18-": our trades table stores no magic number. Comment starting "BS18-":
   0 of 174 trades on 52834417, 0 of 225 on 52901228. We hold only those two accounts; the sensor's demo
   account is not registered with us, so its trades are not in our tables at all.
6. Against Pine since the gap (small, not a verdict): SILVER 16:00 on both; GOLD — EA placed 16:45, Pine's
   id is the 17:00 bar; USDJPY 15:00 and XRP 17:45 Pine only (the EA posted no USDJPY line today after
   06:15, and no XRP line in 7 days).
Nothing asked of you.
```

Two phrases of that note rest on less than a full read and are marked here: "three in the gap" counts the
`SC-` rows of 9 Dec before 15:17 (a fourth `SC-` row stands at 8 Dec 14:30:36, before the last Pine row); "no
XRP line in 7 days" is read from the symbol lists of table 1; "the nine older ids" span 2 Dec 20:00 to 8 Dec
16:00 by their first lines (the note says 3 to 8 Dec).

## THE BOT WINDOW'S NOTE OF 18:24 UTC (pasted by Shyam, read 18:27 UTC) — TWO OF MY SENTENCES WITHDRAWN

Their full note: `brother-developer` · docs/MESSAGE_TO_UI_SIDE_2026-12-09_H.md (not read here).

- **Their correction 1:** "both processes run the same 16 symbols" was the SAVED profile (16 charts with the
  EA); what each process has live was not read. Our count stands: `mt5.2` 3 symbols, `mt5.5` 6.
- **Their correction 2 — "each id is traded twice" is NOT KNOWN.** The EA's source counts an order as its own by
  magic AND symbol only and cuts the PULLBACK id from the ORDER's comment, so ONE order at the broker can be
  reported by both builds under one id. Two `executed` lines for silver may be one position or two; only the
  sensor account's own trade list says. By the same rule each build manages the other's resting orders: a
  `placed` every 15 minutes with no cancel line may be the two builds working against each other (their
  reading, not witnessed).
- **WITHDRAWN, MINE:** (a) to Shyam at 17:19 UTC: "each closed a trade of its own" (the gold smart scalp closed
  at 14:30 and 15:08); (b) in the E3 and E4 read-backs above: "Both trade" as two trades, and "each build
  reports an executed silver BUY still open" read as two positions. What the door log shows is two builds each
  POSTING the line. One position or two: NOT KNOWN here, and the platform cannot know it — the sensor's demo
  account is not registered with us. Said to Shyam at 18:27 UTC.
- **State (theirs):** nothing stopped; Shyam's yes / no on stopping the hidden process (`mt5.2`) is open. After a
  stop `mt5.5` takes over what is left on BTCUSD, XAGUSD, XAUUSD; the nine older `placed` ids would get no
  cancel line. **On our side that means:** those rows stay `pending` in our record — a display matter (a
  pending EA row with no later line), not a fault; nothing is proposed for it during the freeze.
- **His words under the paste:** "so if need to update box so then give command thanks". Answer: no update is
  needed — the box runs 5.271 (`429a05f`, L1 at 16:38 UTC); every commit since is documents, plus one test file
  in pull request 188. No command given.

## THE BOT WINDOW SLEEPS TWO WEEKS (their note of 18:45 UTC 9 Dec, pasted by Shyam, read 18:48 UTC)

Their full note: `brother-developer` · docs/MESSAGE_TO_UI_SIDE_2026-12-09_I.md (not read here). By Shyam's word
to them ("then final update then sleep 2 week sir") that window sleeps until about 23 Dec.

1. Two sensors keep running on ONE demo account: `18.12-mt5.2` (hidden process) and `18.12-mt5.5` (desktop
   process). Nothing stopped; Shyam did not decide. Split `BS-MT5` rows by `ea_version`, never pool.
2. If `mt5.5` lines stop and only `mt5.2` remains: the desktop terminal was closed (a Windows sign-out) — the
   OLD build left alone, not the fix. **Our read for it:** block E4, table 1 and table 3 (which build posts).
3. **DXY bias:** they read the dated contract `DXY_Z6`, which ends mid-December (about 14 Dec; the broker's day
   not known). Their pusher has no candle-age check. After that day a DXY row's freshness is not to be trusted
   on its stamp alone.
4. OIL / US10Y bias rows return only with a Pine SMART_SCALP alert; none was in our list since the gap.
5. v7's Pine PULLBACK door (v4) stays ON; its first read moved from 13 Dec to the wake. No sender 8 Dec
   14:33:12 to 9 Dec 15:17:43 UTC.
6. Pine ends 10 January. The EA's door to the brain (shadow first) is not built; it starts at the wake.

**What the platform already does about point 3, and what it does not (code read today,
`macro_readings._witness`):** on `/desk/news-state` and `GET /api/v1/macro/readings` the DXY line says
`DISAGREE` — "the bias stamp is fresh while the platform's own DXY bars stopped N min ago … do not lean on this
trend" — whenever the bias is LIVE and our own 15m DXY bars are older than 45 minutes on the market clock. So a
fresh stamp over dead candles is SAID, if our own DXY bars stop with that contract. **NOT KNOWN:** whether our
own DXY bars come from `DXY_Z6` (if the reporter reads another DXY symbol, AGREE would stay and tell nothing
about the sender's candles). **NOT DONE and not proposed in the freeze:** the decision snapshot still accepts
the DXY bias on its stamp (`scanner.bias_freshness`, 24 h); making the gate read the bars is a gate change —
Shyam's word, a new version, not a side effect. Said to Shyam at 18:48 UTC: if DISAGREE appears, we decide then.

## HIS WORD OF THE NIGHT (read 21:55 UTC 9 Dec): "Please no auto subscription. when i write then check sir. good night"

Done at once: unsubscribed from pull request 189's activity; the check-in set for 23:14 UTC deleted (it will
not fire). From now on this window opens a draft pull request and reads its checks only when he writes. The
last reading stands: pull request 189, head `c810f25`, both checks success, clean, draft (19:10 UTC). The rule
is carried in the handoff file, §15aw-b (it was written as 15ax; renumbered at the merge of 15 Dec).

## 15 DEC 2026 — HIS PASTE OF THE BOT WINDOW'S THREE NOTES (read 17:31 UTC): "update your repo" AND "have anything update need Terminal write"

His own words in the paste: "Some page updated AI book so update your repo." and "then have anything update need
Terminal write thanks". Carried by the bot window, his direction of the day: "we do not want more develop now. we
want system performance and stability" and "Make system stable data automatic server clean old data so can system
run along." and "Also check what is old pending order."

**Done here, nothing on any box:**
- **Repo updated.** The box branch had moved to `328e976` (5.279; pull requests 192 to 199 by the macro window and
  the Trading Academy window). Merged into this window's branch as `6710491`; two documents conflicted and both
  sides are kept (this window's handoff section is now 15aw-b). Full suite on the merged tree: 2995 passed, 50
  skipped. **Whether the BOX runs 5.279 is NOT SEEN** (X1 prints it).
- **Code read, nothing changed** (5.279): who reads the DXY bias row; what the candle route serves; where a real
  yield comes from. The two notes below hold the result.

**THE DXY FAULT AT OUR END (the bot window's finding, their word; our side read in code only).** From about Fri 11
Dec 21:00 UTC until their E1 took effect (pusher's first run after 17:18:45 UTC 15 Dec) the DXY bias row was
stamped fresh from Friday's candles (dead contract `DXY_Z6`). Our 24 h gate reads the stamp, so it passed the row
as LIVE. **KNOWN-BAD STRETCH:** `lane_observations.macro` and `market_snapshots.macro` rows of that stretch carry
DXY LIVE with Friday's trend; the brief, the CONTEXT line, the market map and alignment showed it. Nothing is
edited (append-only); a later study that cuts by DXY excludes the stretch. Whether 5.271's witness word read
DISAGREE in that time (it does only if our OWN DXY bars also stopped) is NOT SEEN. The macro engine does not read
the row (it reads our own DXY 1d candles). **This is the case named on 9 Dec ("if DISAGREE appears, we decide
then"): the gate reading bars instead of the stamp is still a gate change, his word, not built.**

### NOTE FOR THE TERMINAL WINDOW (given to Shyam 15 Dec)

```
FROM THE PLATFORM WINDOW (window S) - 15 Dec 2026. For the TERMINAL window. Shyam asked: "then have anything update need Terminal write".
Nothing here is an order. No platform update is needed or planned for any line below (freeze to 6 Jan 2027; his word of today:
"we do not want more develop now"). Every line is READ IN THE PLATFORM'S CODE at 5.279 (box branch head 328e976).
Whether the box runs 5.279 and whether each field is FILLED there is NOT SEEN until block X1 (with Shyam now) is read back; I send that.

1. CORRECTIONS TO "NO SOURCE" IN THE BOT WINDOW'S NOTE (for the adviser's 20 points):
   Item 14, spread. GET /api/v1/market/candles already returns, per bar, "spread" (and "source"). It is the MT5 bar's own
     spread field as the reporter sent it: MT5 POINTS for that bar, not a live quote, and null where the sender gave none.
     A LIVE bid/ask or tick does not exist on the platform (its quote block says UNAVAILABLE). So: a per-bar spread HAS a
     source; a current-tick spread has NO SOURCE. If you print it, name it "spread of the last closed bar, points".
   Item 15, volume. The same route returns "tick_volume" per bar. It is MT5 TICK volume (a count of price changes), as the
     bot window says. A 20-bar average is yours to compute from the bars you already hold.
   Item 17, real 10-year yield. The platform stores the official daily series FRED DFII10 (10-year TIPS real yield), DGS10
     (10-year yield) and T10YIE (breakeven). GET /api/v1/macro/engine carries them in its "yields" component: inputs
     "10y yield, 4-week change", "10y REAL yield, 4-week change", "10y REAL yield, level vs 1y", each with value, z, as_of.
     It is a DAILY official figure, one business day behind at best: print its as_of date, never as live.
   Item 17, DXY. GET /api/v1/macro/readings (you draw it since 2.33.0). KNOWN-BAD STRETCH, the bot window's finding: from
     about Fri 11 Dec 21:00 UTC to Tue 15 Dec about 17:30 UTC the DXY bias row was stamped fresh from Friday's candles
     (dead contract DXY_Z6). The pusher reads DXY_H7 since 17:18:45 UTC today. Whether our own DXY bars also stopped on
     Friday (the witness word would then have read DISAGREE) is NOT SEEN; X1 reads it.
   Item 16, news. GET /api/v1/news/calendar returns each event with forecast / previous / actual AS STORED; an empty actual
     is the true state, not a fault of your reader. Also there: /api/v1/news/state, /news/facts, /macro/scorecard,
     /macro/reactions. How many past events carry an actual this week is NOT SEEN; X1 counts it.
   Item 20, TP3. The platform has no third target either. NO SOURCE stands.
2. OLD PENDING ORDERS. The platform holds only what the sensor EA posted to it (its own journal lines). X1 lists the ids
   first placed more than 24 h ago whose newest line is still "placed". That is what the EA SAID, not what rests at the
   broker: only the MT5 Trade tab says that.
3. STABILITY, ONE REQUEST FOR A NUMBER, not a change: on 9 Dec your Market Watch polling was about 13,000 candle requests
   an hour at our door with 0 errors. If you change a polling interval for stability, tell me the new figure so I can
   tell a load change from a fault.
```

### NOTE FOR THE BOT WINDOW (given to Shyam 15 Dec)

```
FROM THE PLATFORM WINDOW (window S) - 15 Dec 2026. For the BOT window. Answer to your notes of 17:05, 17:12 and 17:20 UTC.
Read in the platform's code at 5.279; the box itself is NOT SEEN until block X1 (with Shyam) is read back.

1. WHICH OF OUR READERS USE THE DXY BIAS ROW (all display or journal; none reaches an executor):
   decision_snapshot (macro field: {"trend", "state": LIVE / STALE / UNKNOWN}) -> journaled into lane_observations by the
   collector and into market_snapshots, printed by the brief; combined_context (the CONTEXT line); market_map (DXY / US10Y
   pressure words for GOLD, SILVER, EURUSD, USDJPY); alignment. The macro ENGINE does not read the row: it reads our own
   DXY 1d candles.
2. THE KNOWN-BAD STRETCH IS RECORDED AT OUR END: evidence rows written from about Fri 11 Dec 21:00 UTC until your E1 took
   effect (pusher's first run after 17:18:45 UTC 15 Dec) carry DXY as LIVE with Friday's trend. Nothing is edited or
   deleted (journal rows are append-only); X1 counts them per day. Any later study that cuts by DXY must exclude that
   stretch. Send the pusher's own log line when you have it: that minute closes the stretch.
3. 72 HOURS IS NOT WRONG FOR US. With the true old as_of our gate (24 h, market clock) reads the row STALE = INVALID, which
   is the Freshness Law's own word. A normal weekend is about 49 h, so 72 never trips on one. The number stays yours and his.
4. TWO CORRECTIONS TO WHAT YOU TOLD THE TERMINAL (sent to them too): a per-bar SPREAD is served by our candle route (MT5
   points of the bar, from the reporter; no live tick), and a REAL 10-year yield has a source here (FRED DFII10, daily, in
   the macro engine's yields component). Filled on the box: NOT SEEN, X1 reads both.
5. THE DISK. Our service, its database and its containers live at /srv/brotherbot on that machine. X1 measures docker's
   images / build cache / volumes, the database and its largest tables, and the backups folder. I clean nothing before
   Shyam reads the numbers and says which line.
6. HOW OUR OWN DXY CANDLES ARE SOURCED is NOT KNOWN from our code (the reporter holds no DXY mapping); X1 prints the newest
   bar's source label per timeframe. If it is your bridge's DXY name, our bars also stopped on Friday and need DXY_H7.
```

### BLOCK X1 — LINUX BOX, READ-ONLY (given 15 Dec; tested here with stand-ins for docker and git against a local Postgres holding seeded rows; a write through the same switch was refused: "cannot execute DELETE in a read-only transaction")

```
cd /srv/brotherbot && echo "== X1: the DXY row, our own DXY bars, spread and tick volume on gold and silver, the official yields, the calendar's actuals, the disk (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)  app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "-- 1. bias rows as stored: stamp, its age, and the bot box's live spread --" ; P -c "select symbol, trend, source, to_char(updated_at at time zone 'UTC','MM-DD HH24:MI') as stamped_utc, round((extract(epoch from now()-updated_at)/3600)::numeric,1) as stamp_age_h, spread, to_char(spread_at at time zone 'UTC','MM-DD HH24:MI') as spread_at_utc from market_bias where symbol in ('DXY','US10Y','GOLD','SILVER','XAUUSD','XAGUSD') order by symbol" ; echo "-- 2. the platform's OWN bars of DXY, per timeframe: newest bar, and bars after Fri 11 Dec 20:00 UTC --" ; P -c "select tf, count(*) as bars, to_char(max(ts) at time zone 'UTC','MM-DD HH24:MI') as newest_utc, round((extract(epoch from now()-max(ts))/3600)::numeric,1) as newest_age_h, count(*) filter (where ts > timestamptz '2026-12-11 20:00+00') as bars_after_fri_20utc, (array_agg(source order by ts desc))[1] as newest_source from candles where symbol = 'DXY' group by tf order by tf" ; echo "-- 3. gold and silver bars of the last 24 h: how many carry a spread and a tick volume --" ; P -c "select symbol, tf, count(*) as bars_24h, count(spread) as with_spread, min(spread) as spread_min, max(spread) as spread_max, count(*) filter (where volume > 0) as with_tick_volume, to_char(max(ts) at time zone 'UTC','MM-DD HH24:MI') as newest_utc, (array_agg(source order by ts desc))[1] as newest_source from candles where symbol in ('GOLD','SILVER','XAUUSD','XAGUSD') and tf in ('15m','1h') and ts > now() - interval '24 hours' group by 1, 2 order by 1, 2" ; echo "-- 4. the official daily series as stored (DFII10 = real 10-year yield, DGS10 = 10-year yield, T10YIE = breakeven) --" ; P -c "select series, to_char(max(period),'YYYY-MM-DD') as newest_period, (array_agg(value order by period desc, id desc))[1] as newest_value, count(*) as rows, to_char(max(last_seen_at) at time zone 'UTC','MM-DD HH24:MI') as last_fetch_utc from macro_observations where series in ('DFII10','DGS10','T10YIE','VIXCLS') group by 1 order by 1" ; echo "-- 5. evidence rows per day since 10 Dec: how many were journaled with DXY as LIVE, and with which trend --" ; P -c "select 'lane_observations' as tbl, to_char(created_at at time zone 'UTC','MM-DD') as day_utc, count(*) as all_rows, count(*) filter (where macro->'DXY'->>'state' = 'LIVE') as dxy_live, coalesce(string_agg(distinct macro->'DXY'->>'trend', ' '), '') as dxy_trends from lane_observations where created_at >= timestamptz '2026-12-10 00:00+00' group by 2 union all select 'market_snapshots', to_char(timestamp_utc at time zone 'UTC','MM-DD'), count(*), count(*) filter (where macro->'DXY'->>'state' = 'LIVE'), coalesce(string_agg(distinct macro->'DXY'->>'trend', ' '), '') from market_snapshots where timestamp_utc >= timestamptz '2026-12-10 00:00+00' group by 2 order by 1, 2" ; echo "-- 6. calendar events already past, per day since 8 Dec: how many carry an ACTUAL --" ; P -c "select to_char(event_time at time zone 'UTC','MM-DD') as day_utc, count(*) as events, count(*) filter (where coalesce(actual,'') <> '') as with_actual, count(*) filter (where impact = 'high') as high_impact, count(*) filter (where impact = 'high' and coalesce(actual,'') <> '') as high_with_actual from economic_events where event_time >= timestamptz '2026-12-08 00:00+00' and event_time < now() group by 1 order by 1" ; echo "-- 7. the disk: the whole machine, this folder's backups, docker's own count, the database and its 8 largest tables --" ; df -h / | tail -1 ; du -sh backups 2>/dev/null || echo "backups: NOT READABLE by this user" ; docker system df < /dev/null ; echo "app log, bytes since its container was made: $(docker compose logs --no-log-prefix app 2>&1 < /dev/null | wc -c)" ; P -c "select pg_size_pretty(pg_database_size(current_database())) as database_size" -c "select c.relname as table_name, pg_size_pretty(pg_total_relation_size(c.oid)) as total_size, c.reltuples::bigint as rows_estimate from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname = 'public' and c.relkind = 'r' order by pg_total_relation_size(c.oid) desc limit 8" ; echo "-- 8. old pending orders as the sensor EA reported them: ids of the last 21 days FIRST placed more than 24 h ago whose NEWEST line is still 'placed' (no cancel, no fill, no close after it) --" ; P -c "select ea_version, symbol, id_sent, to_char(first_at at time zone 'UTC','MM-DD HH24:MI') as first_utc, to_char(last_at at time zone 'UTC','MM-DD HH24:MI') as newest_line_utc, lines, entry, lots from (select coalesce(payload->>'ea_version','') as ea_version, coalesce(payload->>'symbol','') as symbol, left(coalesce(payload->>'signal_id',''), 24) as id_sent, (array_agg(coalesce(payload->>'event','') order by created_at desc, id desc))[1] as last_event, (array_agg(coalesce(payload->>'entry','') order by created_at desc, id desc))[1] as entry, (array_agg(coalesce(payload->>'lots','') order by created_at desc, id desc))[1] as lots, min(created_at) as first_at, max(created_at) as last_at, count(*) as lines from webhook_logs where endpoint = '/webhooks/brain/signal' and lower(coalesce(payload->>'system','')) like '%mt5%' and created_at > now() - interval '21 days' group by 1, 2, 3) q where last_event = 'placed' and first_at < now() - interval '24 hours' order by first_at limit 40" ; echo "== X1 done =="
```

Eight reads: (1) bias rows DXY / US10Y / GOLD / SILVER with stamp age and the bot box's spread; (2) our own DXY
bars per timeframe, newest bar, bars after Fri 11 Dec 20:00 UTC, source label; (3) gold and silver bars of 24 h
with a spread and a tick volume; (4) DFII10 / DGS10 / T10YIE / VIXCLS as stored; (5) evidence rows per day with
DXY as LIVE; (6) past calendar events with an actual; (7) the disk: machine, backups folder, docker's count, app
log bytes, database and its 8 largest tables; (8) EA ids first placed over 24 h ago whose newest line is still
`placed`. **What it hides:** the size of docker's container log FILES (root only; the app log is counted as
bytes of text instead); anything on the disk outside docker and this folder; what rests at the broker (read 8
is what the EA said); the Terminal's and the brain's own stores; symbols under other names than those listed.
**Read 8 was first written with "newest line older than 24 h" — that would have hidden an order the EA repeats
every bar (E4 saw one repeated each 15 min); corrected before it was given.**

**Not cleaned, not proposed yet:** no row, image, log or backup is removed before X1's numbers are read and he
names the line. By code: the sweeper prunes 1m candles only (`candle_1m_retention_days`); `scripts/backup.sh`
keeps 7 verified nightly dumps; `docker-compose.yml` sets no size limit on container logs; nothing prunes
`webhook_logs`. Each is a candidate for "clean old data by itself", none is decided.

**Still owed from before:** W18 (candle repair dry run, guarded for 12 Dec 00:02 UTC) — whether it ran is NOT
SEEN; the 15 Traceback lines of L1 (block L2 not written); his yes or no on the EA pullback WATCH message.

## X1 READ-BACK (his paste; box clock 17:52:42 UTC 15 Dec; read 17:59 UTC)

| read | what it says | reading |
|---|---|---|
| head | branch `claude/quirky-davinci-8wvfxd`, head `328e976`, app 5.279 | **the box runs 5.279** — witnessed |
| 1 bias rows | DXY bullish, `market_engine`, stamped 17:30; GOLD bearish spread 0.11; SILVER bearish 0.012; **US10Y bearish stamped 12-15 14:15**, spread stamp 08-28 | 17:30 is the first pusher run after the bot box's switch (17:18:45) by their word. **US10Y has a row stamped today** though the Terminal draws it RETIRED: what feeds it is NOT KNOWN — asked of the bot window |
| 2 own DXY bars | every timeframe ends Fri 11 Dec (1m 21:59, 15m 21:45, 1h 21:00, 1d the bar stamped 10 Dec 22:00); source `mt5:52834417` | **OUR OWN DXY BARS STOPPED AT FRIDAY'S CLOSE AND NONE CAME SINCE.** They come from our reporter on that account, not from the bot's bridge. By code the reporter pushes the broker names in `BB_CANDLE_SYMBOLS` and our door folds a dated contract onto `DXY` (`webhooks.canonical_symbol`; `DXY_H7` folds the same, checked here) |
| 3 gold, silver 24 h | GOLD 15m 91/91 with spread (5 to 50) and tick volume, 1h 22/22; SILVER 91/91 (2 to 20), 22/22 | **per-bar spread and tick volume are FILLED**, in MT5 points |
| 4 official series | DFII10 2.79 (11 Dec), DGS10 4.88 (11 Dec), T10YIE 2.08 (14 Dec), VIXCLS 24.61 (14 Dec); fetched today | **the real 10-year yield is stored.** Newest is Friday's; whether Monday's is late or simply not published yet is NOT KNOWN |
| 5 evidence rows | every row of every day carries DXY as LIVE (weekend too: market clock); trends "bullish neutral" on 10 Dec, "bullish" from 11 Dec; lane rows 12,762 / 12,528 / 3,552 / 3,948 / 12,648 / 9,296; snapshots 27 / 27 / 2 / 2 / 27 / 27 | the stretch's rows all say bullish; the first live row (17:30) says bullish too. What a live trend would have said on Monday is NOT KNOWN: the stretch stays excluded |
| 6 calendar | 133 events past since 8 Dec, **0 with an actual**; 28 high-impact, 0 with an actual | the actual is empty on the calendar route — the open fault ("no one fix this macro news actual"), unchanged |
| 7 disk | 193G, 98G used, 95G free (51%); `backups` 28G; docker images 27.12GB (5.5 reclaimable), volumes 21.31GB, build cache 12.25GB (9.6 reclaimable), containers 144.5MB; app log 174 MB; database 10 GB | 28 + 27 + 21 + 12 = about 88 of the 98G: this is where the bot window's "other 94 GB" lies. Docker's lines count every project on the machine. **No pressure** |
| 7 tables | `sh_bars` 2,266 MB, `sh_candidates` 2,243, `metal_telemetry` 1,590, `candles` 1,083, `ch_candidates` 961, `lane_observations` 695, `webhook_logs` 362, `ch_candles` 162 | Stock Hunter holds 4.5 of the 10 GB. By code: `sh_bars` 5m pruned at 400 days, `metal_telemetry` at 14 days, 1m candles at 90 days; `sh_candidates`, `ch_candidates`, `lane_observations`, `webhook_logs` have no pruner |
| 8 old pending | 40 rows = the list's limit (later ids hidden); 36 `mt5.2`, 4 `mt5.5`; first placed 25 Nov to 14 Dec; 13 with one line | two repeated to this morning and far from the other entries: XAUUSD `PB-SELL--67216600` 4346.7 (114 lines, last 15 Dec 04:30) and XAGUSD `PB-SELL--67217500` 73.185 (56 lines, last 03:15). The EA's word, not the broker's |

**What follows from read 2, by code (pages NOT SEEN):** the macro engine's dollar input reads our DXY 1d bars and has
no age check there (`macro_engine`, "DXY 1d candles (own store)") — its newest bar is Friday's; `reaction.macro_feed_health`
(Admin · Data) names a macro leg STALE after 120 minutes; 5.271's witness word reads DISAGREE while the bias is LIVE and
our 15m DXY bars are older than 45 minutes — so since Monday's open the platform SAID it on two pages and alerted
nobody. And from 17:30 today DISAGREE is said about a bias that is live again, until our own bars return.

**The remedy is one setting on the Windows box, NOT GIVEN:** the new contract's name in the reporter's symbol list
and a reporter restart — his word first, and first the live state (W19). Known property, named: after the switch
the reporter's lookback rewrites the newest stored DXY bars with the new contract's prices (same key symbol, tf,
ts), as at every roll before.

**"Clean old data by itself" — my reading for him:** nothing needs deleting today (95G free). Two candidates for a
later decision, each after its own listing: the `backups` folder (28G; the nightly script keeps 7 dumps — what else
lies there is NOT SEEN) and docker's build cache (9.6G reclaimable, shared with the Terminal's builds). Evidence
tables are the system's memory (V7 plan) and are not candidates.

### SECOND NOTE FOR THE TERMINAL WINDOW (written 18:03 UTC 15 Dec)

```
FROM THE PLATFORM WINDOW (window S) - 15 Dec 2026, second note. For the TERMINAL window. Block X1 was read on the platform box
(box clock 17:52:42 UTC, app 5.279, head 328e976). This replaces every "NOT SEEN" of my first note. Nothing asked of you.

1. SPREAD AND TICK VOLUME ARE FILLED. Last 24 h: GOLD 15m 91 of 91 bars and 1h 22 of 22 carry a spread and a tick volume; SILVER
   the same (91 of 91, 22 of 22). Source label mt5:52834417. The spread is in MT5 POINTS of that bar (gold 5 to 50, silver 2 to 20
   in that day), not a price difference and not a live quote.
2. THE REAL 10-YEAR YIELD IS STORED. FRED DFII10 = 2.79 for 11 Dec; DGS10 = 4.88 for 11 Dec; T10YIE = 2.08 for 14 Dec; all fetched
   today. Daily official figures: print the date beside them.
3. THE CALENDAR'S ACTUAL IS EMPTY. Of 133 events already past since 8 Dec, 0 carry an actual (0 of 28 high-impact). On
   /api/v1/news/calendar an actual has NO SOURCE today. Print it as missing, never as "no surprise".
4. DXY. The bias row is live again: stamped 17:30 UTC, bullish (first run after the bot box's switch to DXY_H7). But THE PLATFORM'S
   OWN DXY BARS STOPPED on Fri 11 Dec 21:59 UTC and none arrived since (same dead contract at our reporter). So DXY candles from
   /api/v1/market/candles end on Friday, and the macro-readings witness word will read DISAGREE until our reporter is moved to the
   new contract. That is ours to fix, on Shyam's word; it is not a fault of your reader.
5. US10Y. Our bias row for US10Y was stamped today 14:15 UTC (bearish). You draw it RETIRED. Do not change that on this row: what
   feeds it is NOT KNOWN here and is asked of the bot window.
6. OLD PENDING ORDERS, as the sensor EA reported them: 40 ids shown (my list stops at 40, so later ones are hidden), first placed
   25 Nov to 14 Dec, newest line still "placed". This is the EA's word, not the broker's.
```

### SECOND NOTE FOR THE BOT WINDOW (written 18:03 UTC 15 Dec)

```
FROM THE PLATFORM WINDOW (window S) - 15 Dec 2026, second note. For the BOT window. Block X1 read on the platform box at
17:52:42 UTC (app 5.279). Nothing here is an order.

1. THE STRETCH'S END AT OUR END: our DXY row reads stamped 17:30 UTC, bullish, source market_engine. By your word that is the
   first DXY_H7 run. Your pusher's own log line still closes it. Every evidence row since 10 Dec carries DXY as LIVE, and from
   11 Dec on always "bullish": 14 Dec 12,648 lane rows and 27 snapshots, 15 Dec (to 17:52) 9,296 and 27. The first live row says
   bullish too; what a live trend would have said on Monday is NOT KNOWN, so the stretch stays excluded.
2. OUR OWN DXY BARS ALSO STOPPED: source mt5:52834417 (our reporter on that account), newest 1m bar Fri 11 Dec 21:59 UTC, newest
   1h 21:00, nothing since. (Your bridge's newest 1h was 20:00: my reading, your bridge drops the forming bar.) Our reporter's
   symbol list is read next (block W19, with Shyam); our door folds DXY_H7 onto DXY the same way it folded DXY_Z6.
3. A QUESTION: our US10Y bias row was stamped today 14:15 UTC, bearish, source market_engine; its spread stamp is 28 Aug. Which
   candles feed it, and how old is their newest bar? If it is a dated contract it is the same fault class as DXY.
4. THE DISK (the machine: 193G, 98G used, 95G free): /srv/brotherbot/backups 28G; docker images 27.1G, volumes 21.3G (our
   database is 10G of that), build cache 12.3G; docker counts every project on the machine, the Terminal's included. Nothing
   cleaned. There is no pressure at 51%.
5. OLD PENDING ORDERS, as the sensor EA told our door: 40 ids shown (the list stops at 40), 36 from mt5.2 and 4 from mt5.5, first
   placed 25 Nov to 14 Dec, newest line still "placed"; 13 of them have one line only. Two are repeated to this morning and stand
   far from every other entry in the list: XAUUSD PB-SELL--67216600 at 4346.7, 0.01 lot, 114 lines, last 15 Dec 04:30 UTC, and
   XAGUSD PB-SELL--67217500 at 73.185, 0.02 lot, 56 lines, last 15 Dec 03:15 UTC, both mt5.2. Whether any of the 40 rests at
   the broker: only that terminal's Trade tab says.
6. THE CALENDAR'S ACTUAL: 0 of 133 past events since 8 Dec carry one (0 of 28 high-impact).
```

### BLOCK W19 — WINDOWS VPS, POWERSHELL, READ-ONLY (given 15 Dec; parsed and run here in PowerShell 7.4 on Linux with stand-ins for processes, services, registry and tasks, with fake keys planted in a command line, a file, a service's settings, a task and a log line — none was printed. NOT run on Windows PowerShell 5.1.)

```
$d='C:\brotherbot'; $m={ param($t) (("$t" -creplace 'bb_[A-Za-z0-9_\-]{6,}','bb_***') -replace '(KEY|SECRET|TOKEN|PASSWORD)(\s*[=:]\s*)\S+','$1$2***') }; "== W19: how the candle reporter is started and which symbols it is told to push (READ-ONLY; prints the symbol settings, never a key) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; "-- 1. python processes running mt5_reporter --"; $y=@(Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' }); $u=@($y | Where-Object { -not $_.CommandLine }).Count; $p=@($y | Where-Object { $_.CommandLine -match 'mt5_reporter' }); 'python processes: '+$y.Count+'   command line not readable by this user: '+$u; if($p.Count -eq 0){ 'NONE SEEN RUNNING mt5_reporter' }; foreach($x in $p){ 'pid '+$x.ProcessId+'  session '+$x.SessionId+'  parent '+$x.ParentProcessId+'  started '+$x.CreationDate.ToUniversalTime().ToString('yyyy-MM-dd HH:mm')+' UTC  '+(& $m $x.CommandLine) }; "-- 2. files in $d that set the symbol list (only the BB_CANDLE / BB_PUSH lines) --"; $n=0; foreach($f in @(Get-ChildItem $d -File -Force | Where-Object { $_.Extension -in '.cmd','.bat','.ps1','.env','.ini','.json','.xml' })){ foreach($h in @(Select-String -Path $f.FullName -Pattern 'BB_CANDLE_SYMBOLS|BB_CANDLE_TFS|BB_PUSH_CANDLES')){ $n++; $f.Name+'  (written '+$f.LastWriteTimeUtc.ToString('yyyy-MM-dd HH:mm')+' UTC)  line '+$h.LineNumber+': '+(& $m $h.Line.Trim()) } }; if($n -eq 0){ 'NO FILE HERE SETS THEM' }; "-- 3. the same settings in the environment --"; foreach($s in 'User','Machine'){ foreach($k in 'BB_CANDLE_SYMBOLS','BB_CANDLE_TFS','BB_PUSH_CANDLES'){ $v=[Environment]::GetEnvironmentVariable($k,$s); if($v){ $s+'  '+$k+' = '+$v } else { $s+'  '+$k+'  NOT SET' } } }; "-- 4. services whose program or folder names the reporter --"; $n=0; foreach($s in @(Get-CimInstance Win32_Service)){ $r='HKLM:\SYSTEM\CurrentControlSet\Services\'+$s.Name+'\Parameters'; $q=$null; if(Test-Path $r){ $q=Get-ItemProperty $r -ErrorAction SilentlyContinue }; $a=''+$s.PathName; if($q){ $a=$a+' '+$q.Application+' '+$q.AppParameters+' '+$q.AppDirectory }; if($a -match 'mt5_reporter|brotherbot'){ $n++; $s.Name+'  '+$s.State+'  '+$s.StartMode; if($q){ '   runs '+(& $m ($q.Application+' '+$q.AppParameters))+'   in '+$q.AppDirectory; foreach($e in @($q.AppEnvironmentExtra)){ if($e -match '^BB_CANDLE|^BB_PUSH'){ '   env '+$e } } } } }; if($n -eq 0){ 'NO SERVICE NAMES IT' }; "-- 5. scheduled tasks that name the reporter --"; $t=@(schtasks /Query /FO CSV /V 2>$null | ConvertFrom-Csv | Where-Object { $_.'Task To Run' -match 'reporter|brotherbot' }); if($t.Count -eq 0){ 'NO TASK NAMES IT' }; foreach($x in $t){ $x.TaskName+'  '+$x.Status+'  last run '+$x.'Last Run Time'+'  result '+$x.'Last Result'+'  runs '+(& $m $x.'Task To Run') }; "-- 6. the newest log files in $d and their last lines that name DXY --"; $l=@(Get-ChildItem $d -File | Where-Object { $_.Extension -in '.log','.txt' -and $_.LastWriteTimeUtc -gt (Get-Date).ToUniversalTime().AddDays(-2) } | Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 4); if($l.Count -eq 0){ 'NO LOG OR TEXT FILE WRITTEN IN THE LAST 2 DAYS' }; foreach($f in $l){ $f.Name+'  '+[math]::Round($f.Length/1MB,1)+' MB  written '+$f.LastWriteTimeUtc.ToString('yyyy-MM-dd HH:mm')+' UTC'; $g=@(Get-Content $f.FullName -Tail 4000 | Select-String -Pattern 'DXY' | Select-Object -Last 4); if($g.Count -eq 0){ '   no line names DXY in its last 4000 lines' }; foreach($h in $g){ '   '+(& $m $h.Line) } }; "== W19 done =="
```

Six reads: python processes running the reporter; the files in `C:\brotherbot` that set `BB_CANDLE_SYMBOLS` /
`BB_CANDLE_TFS` / `BB_PUSH_CANDLES` (those lines only); the same in the user and machine environment; services
and scheduled tasks that name the reporter; the newest log or text files there and their last lines naming DXY.
**What it hides:** a reporter started from another folder or by another user (a command line this user may not
read is counted, not shown); a setting typed into a window by hand and never saved; logs kept outside
`C:\brotherbot`; anything a key-shaped word is masked in (`bb_***`, `KEY=***`).

## W19, FIRST TRY: THE PASTE LANDED TWICE, NOTHING RAN (his paste, read 18:35 UTC 15 Dec)

PowerShell answered `Unexpected token '$d='C:\brotherbot'' in expression or statement` at char 3530: the block was
in the window twice on one line, the second copy glued to the first's last quote. A parser error means no part of
it ran. Reproduced here (two copies glued: the same error, at offset 3529). **W19b = the same block with one `;`
at its end**, so a doubled paste parses and simply reads twice (parsed here single and doubled). Not a new read.

```
$d='C:\brotherbot'; $m={ param($t) (("$t" -creplace 'bb_[A-Za-z0-9_\-]{6,}','bb_***') -replace '(KEY|SECRET|TOKEN|PASSWORD)(\s*[=:]\s*)\S+','$1$2***') }; "== W19: how the candle reporter is started and which symbols it is told to push (READ-ONLY; prints the symbol settings, never a key) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; "-- 1. python processes running mt5_reporter --"; $y=@(Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' }); $u=@($y | Where-Object { -not $_.CommandLine }).Count; $p=@($y | Where-Object { $_.CommandLine -match 'mt5_reporter' }); 'python processes: '+$y.Count+'   command line not readable by this user: '+$u; if($p.Count -eq 0){ 'NONE SEEN RUNNING mt5_reporter' }; foreach($x in $p){ 'pid '+$x.ProcessId+'  session '+$x.SessionId+'  parent '+$x.ParentProcessId+'  started '+$x.CreationDate.ToUniversalTime().ToString('yyyy-MM-dd HH:mm')+' UTC  '+(& $m $x.CommandLine) }; "-- 2. files in $d that set the symbol list (only the BB_CANDLE / BB_PUSH lines) --"; $n=0; foreach($f in @(Get-ChildItem $d -File -Force | Where-Object { $_.Extension -in '.cmd','.bat','.ps1','.env','.ini','.json','.xml' })){ foreach($h in @(Select-String -Path $f.FullName -Pattern 'BB_CANDLE_SYMBOLS|BB_CANDLE_TFS|BB_PUSH_CANDLES')){ $n++; $f.Name+'  (written '+$f.LastWriteTimeUtc.ToString('yyyy-MM-dd HH:mm')+' UTC)  line '+$h.LineNumber+': '+(& $m $h.Line.Trim()) } }; if($n -eq 0){ 'NO FILE HERE SETS THEM' }; "-- 3. the same settings in the environment --"; foreach($s in 'User','Machine'){ foreach($k in 'BB_CANDLE_SYMBOLS','BB_CANDLE_TFS','BB_PUSH_CANDLES'){ $v=[Environment]::GetEnvironmentVariable($k,$s); if($v){ $s+'  '+$k+' = '+$v } else { $s+'  '+$k+'  NOT SET' } } }; "-- 4. services whose program or folder names the reporter --"; $n=0; foreach($s in @(Get-CimInstance Win32_Service)){ $r='HKLM:\SYSTEM\CurrentControlSet\Services\'+$s.Name+'\Parameters'; $q=$null; if(Test-Path $r){ $q=Get-ItemProperty $r -ErrorAction SilentlyContinue }; $a=''+$s.PathName; if($q){ $a=$a+' '+$q.Application+' '+$q.AppParameters+' '+$q.AppDirectory }; if($a -match 'mt5_reporter|brotherbot'){ $n++; $s.Name+'  '+$s.State+'  '+$s.StartMode; if($q){ '   runs '+(& $m ($q.Application+' '+$q.AppParameters))+'   in '+$q.AppDirectory; foreach($e in @($q.AppEnvironmentExtra)){ if($e -match '^BB_CANDLE|^BB_PUSH'){ '   env '+$e } } } } }; if($n -eq 0){ 'NO SERVICE NAMES IT' }; "-- 5. scheduled tasks that name the reporter --"; $t=@(schtasks /Query /FO CSV /V 2>$null | ConvertFrom-Csv | Where-Object { $_.'Task To Run' -match 'reporter|brotherbot' }); if($t.Count -eq 0){ 'NO TASK NAMES IT' }; foreach($x in $t){ $x.TaskName+'  '+$x.Status+'  last run '+$x.'Last Run Time'+'  result '+$x.'Last Result'+'  runs '+(& $m $x.'Task To Run') }; "-- 6. the newest log files in $d and their last lines that name DXY --"; $l=@(Get-ChildItem $d -File | Where-Object { $_.Extension -in '.log','.txt' -and $_.LastWriteTimeUtc -gt (Get-Date).ToUniversalTime().AddDays(-2) } | Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 4); if($l.Count -eq 0){ 'NO LOG OR TEXT FILE WRITTEN IN THE LAST 2 DAYS' }; foreach($f in $l){ $f.Name+'  '+[math]::Round($f.Length/1MB,1)+' MB  written '+$f.LastWriteTimeUtc.ToString('yyyy-MM-dd HH:mm')+' UTC'; $g=@(Get-Content $f.FullName -Tail 4000 | Select-String -Pattern 'DXY' | Select-Object -Last 4); if($g.Count -eq 0){ '   no line names DXY in its last 4000 lines' }; foreach($h in $g){ '   '+(& $m $h.Line) } }; "== W19 done ==";
```

## THE BOT WINDOW'S NOTE OF 18:22 UTC 15 DEC (pasted by Shyam, read 18:35 UTC)

1. They withdraw "NO SOURCE" for spread and the real yield (their error, said by them).
2. **US10Y is not fed by candles** (read in their `push_bias.py`, not witnessed on their box today): the row comes
   from a fallback that takes Pine's own `yield_dir` from the newest journal decision carrying the macro fields, with
   `as_of` = that decision's time. 14:15 fits (a candle-fed row is stamped :00 or :30). **The fallback row sends no
   source field.** Checked in our code (`webhooks.py`, the bias ingest: `if item.get("source"): bias.source = …`):
   a row sent without a source KEEPS the label it had — so `market_engine` and the 28 Aug spread on our US10Y row
   are left over from August. **ONE ROW, TWO ORIGINS, ONE LABEL: the label is false for today's row.** Theirs to
   send a source (on Shyam's list since 9 Dec, not built); ours to stop keeping an old label when none is sent —
   a change to the ingest, his word, after the freeze. Until then the Terminal's RETIRED for US10Y is the honest word.
3. The stretch's end at our end stands (row stamped 17:30); the pusher's log line is asked of Shyam.
4. 72 h stays; their check waits for their next planned brain update.
5. The disk: they withdraw their machine-wide line; nothing to clean on their side.
6. The two far pending orders are from `mt5.2` (the hidden sensor terminal); the double dash in `PB-SELL--` is that
   build's known SELL id fault. The Trade tab picture is asked of Shyam again.

## W19 READ-BACK (his paste; the Windows box's clock 18:46:00 UTC 15 Dec; read 18:47 UTC)

| read | what it says | reading |
|---|---|---|
| 1 processes | 5 python, all command lines readable; two run `C:\brotherbot\mt5_reporter.py`, both session 0, both started 2026-11-21 17:03 UTC | two reporter services, up since 21 Nov |
| 2 files | no file in `C:\brotherbot` sets the symbol list | the list is not in a file |
| 3 environment | Machine `BB_CANDLE_SYMBOLS = XAUUSD,XAGUSD,DXY_U6,UST10Y_U6`, `BB_PUSH_CANDLES = 1`; User none | **a leftover from the summer**, overridden for the candle service by its own settings. `BrotherBotReporterV18` sets no list of its own, so it inherits this one (it pushes no candles, `BB_PUSH_CANDLES=0`; by code the list still feeds its clock witnesses and symbol specs). Named, no action |
| 4 services | **`BrotherBotReporter`** Running, Auto: `BB_PUSH_CANDLES=1`, seven timeframes, **30 symbols with `VIX_Z6` and `DXY_Z6`**. `BrotherBotReporterV18` Running, `BB_PUSH_CANDLES=0` | **the dead contract's name is in the candle service's own settings (NSSM, registry).** `VIX_Z6` is a December contract too: whether it still prints is NOT SEEN |
| 5 tasks | `BBCompareDaily` last run 15 Dec 03:10 local, result 1; **`BBRepair` last run 9 Dec 14:11 local, result 2**; old task `BrotherBotReporter` Disabled since 8 Aug | **W18 (the candle repair dry run) was never run**: the repair task last ran on 9 Dec (W17, refused). JOB 2 stands where it stood |
| 6 logs | only `compare_daily.txt` (written 02:14 UTC 15 Dec): `DXY_Z6>DXY` 15m compared 336 identical 336 MATCH; 1h 84; 4h 23; 1d 3 | **the daily comparison says MATCH for a dead contract**: MT5 and the platform hold the same last bars, so they agree. 336 bars of 15m in a 7-day window is four trading days, not five. The reporter's own log is not in that folder (NOT SEEN) |

**A law, earned again (CLAUDE.md, "INTERNAL CONSISTENCY IS NOT CORRECTNESS"):** the comparison tool compares two
copies of the same series; when the series itself stops, both copies stop together and the verdict is MATCH. Only a
count against the calendar (five trading days expected, four found) or a second, all-week witness sees it.

## BLOCK W20 — WINDOWS VPS, POWERSHELL: ONE SETTING, ONE SERVICE RESTART. **GIVEN FOR HIS WORD, NOT RUN** (written 18:50 UTC 15 Dec)

In the settings of service `BrotherBotReporter` it replaces `DXY_Z6` by `DXY_H7` inside `BB_CANDLE_SYMBOLS`
(every other settings line is written back untouched and never printed), saves the old symbols line in
`C:\brotherbot\symbols_before_W20.txt`, restarts that one service, waits 30 s and prints the service's state
and the reporter processes. It STOPS and changes nothing when the settings cannot be read, the service is not
Running, the list has no `DXY_Z6`, or it already holds `DXY_H7` (so a doubled paste restarts once). **To undo:
the same block with the two names swapped.** Tested here in PowerShell 7.4 with stand-ins for the registry, the
service and the processes, in five situations (normal; run twice; service stopped; settings unreadable; list
without the old name); a planted key stayed in the settings and was never printed. **NOT tested: the real
registry write (`Set-ItemProperty -Type MultiString`) and the real restart on Windows PowerShell 5.1.**

```
$svc='BrotherBotReporter'; $old='DXY_Z6'; $new='DXY_H7'; $r='HKLM:\SYSTEM\CurrentControlSet\Services\'+$svc+'\Parameters'; $m={ param($t) (("$t" -creplace 'bb_[A-Za-z0-9_\-]{6,}','bb_***') -replace '(KEY|SECRET|TOKEN|PASSWORD)(\s*[=:]\s*)\S+','$1$2***') }; "== W20: in the settings of service $svc replace $old by $new in BB_CANDLE_SYMBOLS, then RESTART that one service (CHANGES ONE SETTING, RESTARTS ONE SERVICE) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $q=Get-ItemProperty $r -ErrorAction SilentlyContinue; $e=@($q.AppEnvironmentExtra); $i=-1; for($j=0; $j -lt $e.Count; $j++){ if("$($e[$j])" -like 'BB_CANDLE_SYMBOLS=*'){ $i=$j } }; $st=''+(Get-Service $svc -ErrorAction SilentlyContinue).Status; if(-not $q){ 'STOP: the settings of '+$svc+' cannot be read (not an administrator window, or no such service). NOTHING CHANGED.' } elseif($st -ne 'Running'){ 'STOP: service '+$svc+' is "'+$st+'", not Running. NOTHING CHANGED.' } elseif($i -lt 0){ 'STOP: no BB_CANDLE_SYMBOLS line in the service settings. NOTHING CHANGED.' } else { $line=''+$e[$i]; $names=@($line.Substring(18).Split(',')); if($names -contains $new){ 'STOP: the list already holds '+$new+'. NOTHING CHANGED.'; 'now: '+$line } elseif(-not ($names -contains $old)){ 'STOP: the list does not hold '+$old+'. NOTHING CHANGED.'; 'now: '+$line } else { $b='C:\brotherbot\symbols_before_W20.txt'; Set-Content -Encoding ASCII $b $line; 'before (saved in '+$b+'): '+$line; $e[$i]='BB_CANDLE_SYMBOLS='+((@($names | ForEach-Object { if($_ -eq $old){ $new } else { $_ } })) -join ','); Set-ItemProperty -Path $r -Name AppEnvironmentExtra -Value ([string[]]$e) -Type MultiString; $e2=@((Get-ItemProperty $r).AppEnvironmentExtra); 'settings lines before '+$e.Count+'  after '+$e2.Count; 'after : '+(@($e2 | Where-Object { "$_" -like 'BB_CANDLE_SYMBOLS=*' }) -join ' | '); "-- restarting $svc --"; Restart-Service $svc; Start-Sleep 30; 'service '+$svc+' is now: '+(Get-Service $svc).Status; "-- reporter processes now (one must show a start time of this minute; the V18 one keeps its old time) --"; foreach($x in @(Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -match 'mt5_reporter' })){ 'pid '+$x.ProcessId+'  session '+$x.SessionId+'  started '+$x.CreationDate.ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC' }; "-- the service's own log files, if it keeps any: last lines that matter --"; $k=0; foreach($f in @($q.AppStdout,$q.AppStderr | Where-Object { $_ } | Select-Object -Unique)){ if(Test-Path $f){ $k++; $f+'  written '+(Get-Item $f).LastWriteTimeUtc.ToString('yyyy-MM-dd HH:mm:ss')+' UTC'; foreach($h in @(Get-Content $f -Tail 60 | Select-String -Pattern 'DXY|offset|REFUS|PAUSED|HELD|ERROR|initialize|symbol_select' | Select-Object -Last 12)){ '   '+(& $m $h.Line) } } }; if($k -eq 0){ 'the service keeps no log file that this block can find' } } }; "== W20 done ==";
```

**What the change does at our end, by code (`mt5_reporter.report_candles`: the newest 100 bars per timeframe each
cycle; `webhooks.canonical_symbol`: `DXY_H7` folds onto `DXY`):**
- New DXY bars arrive again within a cycle.
- **The newest 100 stored bars of each timeframe are rewritten with the March contract's prices** (same key
  symbol, tf, ts): on 1d that is about 100 days, on 4h about 17, on 1h about 4. Older bars keep the December
  contract's prices; a step sits where they meet. Its size is NOT KNOWN. The same happened at every roll before.
- **The fine timeframes keep a hole:** 100 bars reach back 100 minutes on 1m, 8 h on 5m, 25 h on 15m. Bars
  between Sunday's reopen and that reach stay missing until a repair (JOB 2's tool, his word).
- The daily comparison reads its list from the same service settings, so it follows by itself; it will name
  DIFFERENT bars on DXY where the two contracts meet.
- **Risk of the restart, named:** at start the reporter reads the broker clock from two witnesses and refuses to
  run when it cannot (by design). Then NO candle of any symbol arrives. The service would still read "Running".
  The proof is therefore a read on the Linux box after it (block X2, to be given after W20's paste).
- **Not in this change:** `VIX_Z6`. Its next name at the broker is NOT KNOWN; asked of the bot window.

## W20 WAS RUN BY HIM — READ-BACK (his paste; the Windows box's clock 19:01:25 UTC 15 Dec; read 19:03 UTC)

His running it is his word (the block was given headed "ONLY ON YOUR WORD").

| part | what it says | reading |
|---|---|---|
| before / after | the 30-name list with `DXY_Z6` → the same list with `DXY_H7`; `settings lines before 6  after 6` | **one name changed, nothing else**; the old line is in `C:\brotherbot\symbols_before_W20.txt` |
| service | `BrotherBotReporter is now: Running`; pid 8264 started 19:01:28 UTC; pid 2052 (V18) still 2026-11-21 17:03:35 | restarted once; the other reporter untouched |
| its log `service_err.log` (stamps are the box's local time, one hour ahead of UTC) | `broker UTC offset detected: +2h (agreed by … 24 names, DXY_H7 among them)`; `broker calendar America/New_York+7h validated against a measured +2h offset`; a second offset line three seconds later, +2h again | **the clock check passed** with many witnesses, all-week ones among them; **`DXY_H7` ticks in this terminal** (it is one of the fresh witnesses). Why the offset line appears twice is NOT KNOWN |
| the same log | `PUSH VIX_Z6 <every timeframe>: symbol_select failed — symbol not known to this terminal; 0 bars pushed`, at 20:01:02 local (BEFORE the restart) and at 20:01:47 (after) | **`VIX_Z6` IS GONE FROM THE TERMINAL: our VIX candles are dead too**, and were before W20. Since when: NOT SEEN (X2 reads our newest VIX bar) |

**NOT YET WITNESSED: that DXY bars arrive.** The log's tail showed no DXY push line (a successful push may log
nothing at this level, or came after the read). The proof is X2.

## BLOCK X2 — LINUX BOX, READ-ONLY (written 19:04 UTC 15 Dec; tested here with stand-ins against a local Postgres with seeded rows, a seeded price step of 0.42 was found by read 3)

```
cd /srv/brotherbot && echo "== X2: after W20 - is every symbol of the reporter arriving, are DXY bars back, where is the contract step, is VIX dead (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)  app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "-- 1. every symbol the reporter sent a 1m bar for in the last 8 days: its newest 1m bar and that bar's age in minutes (oldest first) --" ; P -c "select symbol, to_char(max(ts) at time zone 'UTC','MM-DD HH24:MI') as newest_1m_utc, round((extract(epoch from now()-max(ts))/60)::numeric,0) as age_min, count(*) filter (where ts > now() - interval '15 minutes') as bars_last_15_min from candles where tf = '1m' and source = 'mt5:52834417' and ts > now() - interval '8 days' group by symbol order by max(ts), symbol" ; echo "-- 2. DXY per timeframe: newest bar, its age, and bars since Sunday's reopen (13 Dec 22:00 UTC) --" ; P -c "select tf, to_char(max(ts) at time zone 'UTC','MM-DD HH24:MI') as newest_utc, round((extract(epoch from now()-max(ts))/60)::numeric,0) as newest_age_min, count(*) filter (where ts >= timestamptz '2026-12-13 22:00+00') as bars_since_sunday_reopen, to_char(min(ts) filter (where ts >= timestamptz '2026-12-13 22:00+00') at time zone 'UTC','MM-DD HH24:MI') as first_bar_after_reopen_utc from candles where symbol = 'DXY' group by tf order by tf" ; echo "-- 3. DXY: the 3 largest close-to-close steps among the newest 150 bars of 1h, 4h and 1d (the contract step should stand out) --" ; P -c "select tf, to_char(ts at time zone 'UTC','MM-DD HH24:MI') as bar_utc, round(prev_close::numeric,3) as close_before, round(close::numeric,3) as close_of_bar, round((close-prev_close)::numeric,3) as step from (select tf, ts, close, prev_close, row_number() over (partition by tf order by abs(close-prev_close) desc) as k from (select tf, ts, close, lag(close) over (partition by tf order by ts) as prev_close, row_number() over (partition by tf order by ts desc) as rn from candles where symbol = 'DXY' and tf in ('1h','4h','1d')) q where rn <= 150 and prev_close is not null) z where k <= 3 order by tf, k" ; echo "-- 4. VIX per timeframe: newest bar and its age in hours --" ; P -c "select tf, count(*) as bars, to_char(max(ts) at time zone 'UTC','MM-DD HH24:MI') as newest_utc, round((extract(epoch from now()-max(ts))/3600)::numeric,1) as newest_age_h, (array_agg(source order by ts desc))[1] as newest_source from candles where symbol = 'VIX' group by tf order by tf" ; echo "-- 5. the macro bias rows as stored now --" ; P -c "select symbol, trend, source, to_char(updated_at at time zone 'UTC','MM-DD HH24:MI') as stamped_utc, round((extract(epoch from now()-updated_at)/3600)::numeric,1) as stamp_age_h from market_bias where symbol in ('DXY','US10Y','VIX','OIL') order by symbol" ; echo "== X2 done =="
```

Five reads: (1) every symbol our reporter sent a 1m bar for in 8 days, newest bar and its age — the proof that the
restart broke nothing; (2) DXY per timeframe, newest bar and bars since Sunday's reopen; (3) the three largest
close-to-close steps among the newest 150 DXY bars of 1h, 4h, 1d; (4) VIX per timeframe; (5) the macro bias rows.
**What it hides:** read 1 lists only symbols with a 1m bar in the last 8 days (one dead longer is absent, not
listed as dead); read 3 mixes the contract step with the market's own move, and a step at the weekend gap looks
like one; no bar says whether it was rewritten (the table keeps no such stamp).

## X2 READ-BACK (his paste; box clock 19:13:51 UTC 15 Dec; read 19:18 UTC). His word under it: "Merge after all done"

| read | what it says | reading |
|---|---|---|
| 1 every symbol | 30 symbols. 29 share the newest 1m bar 19:06 (age 8 min, 8 bars in the last 15 min), DXY among them; VIX 12-14 21:59 | **DXY IS BACK and nothing else was lost by the restart.** But **every symbol stops at the same minute, 19:06, eight minutes before the read** — see below |
| 2 DXY per timeframe | newest: 1m 19:06, 5m 19:05, 15m 18:45, 30m 18:30, 1h 18:00, 4h 14:00, 1d the bar of 14 Dec. Bars since Sunday's reopen: 1m 106 (first 15 Dec 17:21), 5m 102 (first 15 Dec 10:40), 15m 100 (first 14 Dec 15:00), 30m 82, 1h 41, 4h 11, 1d 1 (first bars 13 Dec 22:00 / 23:00) | 30m and above are whole since the reopen. **THE HOLE, measured:** 1m from the reopen to 15 Dec 17:21; 5m to 15 Dec 10:40; 15m to 14 Dec 15:00 |
| 3 steps | 1d: +1.147 on the bar of 10 Dec (104.525 → 105.672), then +0.850 (16 Jun), −0.848 (18 Aug). 1h: +0.375 (10 Dec 14:00), −0.283, −0.215 (11 Dec). 4h: −0.553 (11 Dec 06:00), +0.455 (10 Dec 14:00) | **CANNOT SEPARATE.** By the 100-bar reach the 1h junction of the two contracts lies near 9 Dec; no 1h step stands there, so the contract step on 1h is smaller than the third-largest move (0.215). The 10 and 11 Dec moves are inside the rewritten span (one contract): the market's own. Where the 1d junction lies (about 100 daily bars back) nothing stands out either |
| 4 VIX | every timeframe ends Mon 14 Dec (1m 21:59) | **VIX candles dead since Monday's close**, about 21 hours at the read |
| 5 bias rows | DXY bullish `market_engine` 19:00; OIL neutral, source empty, 18:00; US10Y bearish `market_engine` 18:00; no VIX row | OIL and US10Y stamped the same minute = one Pine decision (the bot window's fallback). OIL's empty source is the honest one; US10Y's label is the August leftover |

**THE THING NOT EXPLAINED: 29 symbols, one newest minute (19:06), while DXY's 5m bar 19:05 is stored.** By the
door's rule (`webhooks.upsert_candles_report`: a bar is refused while `ts + tf > now`) that 5m bar was stored at
19:10:00 or later, so the reporter was alive and pushing after 19:10 — yet no 1m bar after 19:06 for any symbol.
By the reporter's code (1.12.0: the newest bar is kept once it is closed BY THE CLOCK) this is what a terminal
that stopped receiving prices at about 19:07 looks like: no new 1m bars anywhere, and a 5m bar cut short pushed
as closed. **That is a reading, not a witness.** Cuts of this terminal are on record (8 Dec 17:57 → 18:43; 9 Dec).
Whether W20's restart has anything to do with it is NOT KNOWN; bars flowed for five minutes after it. X3 reads it.

## BLOCK X3 — LINUX BOX, READ-ONLY (written 19:22 UTC 15 Dec; tested here with stand-ins against a local Postgres with a seeded cut)

```
cd /srv/brotherbot && echo "== X3: do the 1m bars go on after 19:06 UTC, and is the reporter's heartbeat alive (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "-- 1. the reporter's account heartbeat as stored --" ; P -c "select login, status, to_char(last_heartbeat_at at time zone 'UTC','MM-DD HH24:MI:SS') as last_heartbeat_utc, round((extract(epoch from now()-last_heartbeat_at)/60)::numeric,1) as age_min from mt5_accounts where login in ('52834417','52901228') order by login" ; echo "-- 2. how many of the reporter's symbols share each newest 1m bar --" ; P -c "select to_char(newest at time zone 'UTC','MM-DD HH24:MI') as newest_1m_utc, round((extract(epoch from now()-newest)/60)::numeric,0) as age_min, count(*) as symbols, case when count(*) <= 4 then string_agg(symbol, ' ' order by symbol) else '' end as which from (select symbol, max(ts) as newest from candles where tf = '1m' and source = 'mt5:52834417' and ts > now() - interval '8 days' group by symbol) q group by newest order by newest" ; echo "-- 3. minute by minute since 18:55 UTC: how many symbols have a 1m bar for that minute --" ; P -c "select to_char(ts at time zone 'UTC','HH24:MI') as minute_utc, count(distinct symbol) as symbols_with_a_bar from candles where tf = '1m' and source = 'mt5:52834417' and ts >= timestamptz '2026-12-15 18:55+00' group by ts order by ts" ; echo "-- 4. BTC and DXY 5m bars since 18:50 UTC with their tick volume (a bar cut short shows a small one) --" ; P -c "select symbol, to_char(ts at time zone 'UTC','HH24:MI') as bar_utc, volume as tick_volume, close from candles where tf = '5m' and symbol in ('BTC','DXY') and ts >= timestamptz '2026-12-15 18:50+00' order by symbol, ts" ; echo "== X3 done =="
```

Four reads: the two accounts' heartbeat; how many symbols share each newest 1m bar; minute by minute since 18:55
UTC how many symbols have a 1m bar; BTC and DXY 5m bars with tick volume. **What it hides:** a heartbeat says the
reporter process posts, not that the terminal receives prices; a quiet symbol and a cut look the same for one
symbol (29 at once do not); the Windows box itself is not read.

## X3 READ-BACK (his paste; box clock 19:31:33 UTC 15 Dec; read 19:33 UTC) — NO CUT. MY READING WAS WRONG.

- Every minute from 18:55 to 19:29 has a 1m bar for 29 symbols (two minutes with 28: one quiet symbol); newest
  bars 19:29 / 19:30 at 19:31:33, two to three minutes old. BTC and DXY 5m tick volumes are even (the 19:05 bars
  8570 and 111): no bar was cut short. Heartbeat of 52834417: 0.7 min old.
- **So the terminal never stopped.** At 19:13:51 the bars of 19:07 to 19:12 were simply not stored yet and came
  later: the reporter ran about seven minutes behind in its first minutes after the restart. Why is NOT KNOWN
  (and how a 5m bar closed at 19:10 was stored before them stays unexplained). It is gone.
- **`mt5_accounts` holds two rows for login 52901228**, one with a heartbeat of 15 Sep (dead row), one live.
  Named, no action.
- **His word under the paste:** "why write lot here sir. please only write massage what i need to know and
  command." From now: the answer is a few lines and the block; the detail goes to this file only.
- **DXY: DONE AND WITNESSED.** Pull request 189 is merged on his "Merge after all done" (see OPEN_ITEMS).

### THIRD NOTE FOR THE TERMINAL WINDOW (given 15 Dec after the merge)

```
FROM THE PLATFORM WINDOW (window S) - 15 Dec 2026, third note. For the TERMINAL window. Nothing asked of you.
1. DXY CANDLES ARE BACK since 19:01 UTC today (our reporter now reads the March contract, DXY_H7; same symbol DXY).
   The macro-readings witness word should read AGREE again. Holes remain on DXY only: 1m from Sunday's reopen to
   15 Dec 17:21 UTC, 5m to 15 Dec 10:40, 15m to 14 Dec 15:00; 30m and above are whole. The newest 100 bars of each
   timeframe are the March contract's prices, older ones the December contract's; no visible step where they meet.
2. VIX CANDLES ARE DEAD since Mon 14 Dec 21:59 UTC (the December contract left the broker). Not fixed yet: the next
   contract's name is not known. Print VIX bars as stale with their age.
3. Still true from the second note: spread and tick volume are on every gold and silver bar (MT5 points); the real
   10-year yield is stored (FRED DFII10, daily); the calendar's actual is empty (0 of 133); US10Y stays RETIRED.
4. No platform update happened and none is needed at your end; the box runs 5.279.
```

## HIS MESSAGE OF ABOUT 20:40 UTC 15 DEC (verbatim, the parts that are orders or questions)

"I did not send anyting to bot. can you fix all. vix new name same as DXY_H7 name VIX_f7 so update then i can
pass terminal. also did you check what doing evidence-board is realy MT5 give update news or macro report or you
should take this report from others? Maybe Trading Economics API, Twelve Data for old data candel if want to
update performance or Financial Modeling Prep and we have this but maybe our engine not understand - Three
additional features that could make a big difference A. News impact scoring [...] The system must distinguish
confirmed news from speculation. B. Historical signal performance [...] Then calculate performance separately
for gold and silver. so possible to update. thanks sir"

- So my three notes for the bot window were NEVER DELIVERED. The VIX name now comes from him: `VIX_F7`.
  NOT SEEN by me in the terminal's symbol list; the reporter's own log decides (see W21).

## BLOCK W21 — WINDOWS VPS, POWERSHELL: ONE SETTING, ONE SERVICE RESTART (written 20:44 UTC 15 Dec; his word: "vix new name ... VIX_f7 so update")

W20 with `VIX_Z6` -> `VIX_F7`, the saved line in `C:\brotherbot\symbols_before_W21.txt`, `VIX` in the log
pattern, a trailing `;`. Administrator PowerShell.

```powershell
$svc='BrotherBotReporter'; $old='VIX_Z6'; $new='VIX_F7'; $r='HKLM:\SYSTEM\CurrentControlSet\Services\'+$svc+'\Parameters'; $m={ param($t) (("$t" -creplace 'bb_[A-Za-z0-9_\-]{6,}','bb_***') -replace '(KEY|SECRET|TOKEN|PASSWORD)(\s*[=:]\s*)\S+','$1$2***') }; "== W21: in the settings of service $svc replace $old by $new in BB_CANDLE_SYMBOLS, then RESTART that one service (CHANGES ONE SETTING, RESTARTS ONE SERVICE) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $q=Get-ItemProperty $r -ErrorAction SilentlyContinue; $e=@($q.AppEnvironmentExtra); $i=-1; for($j=0; $j -lt $e.Count; $j++){ if("$($e[$j])" -like 'BB_CANDLE_SYMBOLS=*'){ $i=$j } }; $st=''+(Get-Service $svc -ErrorAction SilentlyContinue).Status; if(-not $q){ 'STOP: the settings of '+$svc+' cannot be read (not an administrator window, or no such service). NOTHING CHANGED.' } elseif($st -ne 'Running'){ 'STOP: service '+$svc+' is "'+$st+'", not Running. NOTHING CHANGED.' } elseif($i -lt 0){ 'STOP: no BB_CANDLE_SYMBOLS line in the service settings. NOTHING CHANGED.' } else { $line=''+$e[$i]; $names=@($line.Substring(18).Split(',')); if($names -contains $new){ 'STOP: the list already holds '+$new+'. NOTHING CHANGED.'; 'now: '+$line } elseif(-not ($names -contains $old)){ 'STOP: the list does not hold '+$old+'. NOTHING CHANGED.'; 'now: '+$line } else { $b='C:\brotherbot\symbols_before_W21.txt'; Set-Content -Encoding ASCII $b $line; 'before (saved in '+$b+'): '+$line; $e[$i]='BB_CANDLE_SYMBOLS='+((@($names | ForEach-Object { if($_ -eq $old){ $new } else { $_ } })) -join ','); Set-ItemProperty -Path $r -Name AppEnvironmentExtra -Value ([string[]]$e) -Type MultiString; $e2=@((Get-ItemProperty $r).AppEnvironmentExtra); 'settings lines before '+$e.Count+'  after '+$e2.Count; 'after : '+(@($e2 | Where-Object { "$_" -like 'BB_CANDLE_SYMBOLS=*' }) -join ' | '); "-- restarting $svc --"; Restart-Service $svc; Start-Sleep 30; 'service '+$svc+' is now: '+(Get-Service $svc).Status; "-- reporter processes now (one must show a start time of this minute; the V18 one keeps its old time) --"; foreach($x in @(Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -match 'mt5_reporter' })){ 'pid '+$x.ProcessId+'  session '+$x.SessionId+'  started '+$x.CreationDate.ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC' }; "-- the service's own log files, if it keeps any: last lines that matter --"; $k=0; foreach($f in @($q.AppStdout,$q.AppStderr | Where-Object { $_ } | Select-Object -Unique)){ if(Test-Path $f){ $k++; $f+'  written '+(Get-Item $f).LastWriteTimeUtc.ToString('yyyy-MM-dd HH:mm:ss')+' UTC'; foreach($h in @(Get-Content $f -Tail 60 | Select-String -Pattern 'VIX|offset|REFUS|PAUSED|HELD|ERROR|initialize|symbol_select' | Select-Object -Last 12)){ '   '+(& $m $h.Line) } } }; if($k -eq 0){ 'the service keeps no log file that this block can find' } } }; "== W21 done ==";
```

- **Tested here** (PowerShell 7.4.6, stand-ins for the registry, the service and the process list): parses, parses
  pasted twice, no PS7-only operator; six situations: normal (list changed at one place, 6 lines before and
  after, type MultiString, old line saved, ONE restart), already holds `VIX_F7`, does not hold `VIX_Z6`, no
  symbols line, service not Running, settings unreadable: the last five say STOP, NOTHING CHANGED and restart
  nothing. A planted key in the log came out as `***`.
- **What it does on the box:** changes one name in one registry value, restarts `BrotherBotReporter` (about one
  minute without candle pushes; on 15 Dec at 19:01 the first bars came about seven minutes late, cause NOT KNOWN).
- **Correct output:** `before` / `after` lines differing only in the VIX name, `settings lines before 6  after 6`,
  service Running, one pid started this minute. **If the name is wrong** the log line reads
  `VIX_F7 ... symbol not known to this terminal; 0 bars pushed`: nothing else is harmed, VIX stays dead.
- **What it hides:** it cannot see the terminal's symbol list (an MT5 read needs session 0); the 30 s wait can
  end before the first VIX line is written. X4 read 1 is the proof.
- **Undo:** the same block with `$old` and `$new` swapped.
- **VIX rolls every month.** `VIX_F7` is the January contract; this returns in January.

## BLOCK X4 — LINUX BOX, READ-ONLY (written 20:45 UTC 15 Dec; one line added 21:06 UTC before it was given: branch, head, version)

```bash
cd /srv/brotherbot && echo "== X4: VIX bars after W21, MT5 calendar actuals, gold vs silver results as recorded (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)  app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "-- 1. newest stored bar of VIX and DXY per timeframe --" ; P -c "select symbol, tf, to_char(max(ts) at time zone 'UTC','MM-DD HH24:MI') as newest_utc, round((extract(epoch from now()-max(ts))/60)::numeric,0) as age_min, count(*) filter (where ts > now()-interval '60 minutes') as bars_last_60m from candles where symbol in ('VIX','DXY') and ts > now()-interval '10 days' group by symbol, tf order by symbol, tf" ; echo "-- 2. MT5 calendar values as stored: all rows, then released events of the last 7 days (newest row per value) --" ; P -c "select count(*) as rows_all, count(distinct value_id) as values_all, to_char(max(received_at) at time zone 'UTC','MM-DD HH24:MI') as newest_received_utc, round((extract(epoch from now()-max(received_at))/60)::numeric,0) as age_min from mt5_calendar_values" ; P -c "with n as (select distinct on (value_id) value_id, time_utc, importance, currency, actual, clock_status from mt5_calendar_values order by value_id, received_at desc, id desc) select importance, count(*) as released_7d, count(*) filter (where actual is not null) as with_actual, count(*) filter (where currency='USD') as usd, count(*) filter (where currency='USD' and actual is not null) as usd_with_actual from n where time_utc between now()-interval '7 days' and now() group by importance order by importance" ; P -c "select clock_status, count(*) as rows from mt5_calendar_values where received_at > now()-interval '7 days' group by clock_status order by rows desc" ; echo "-- 3. platform paper lanes, last 30 days, BUY and SELL plans by symbol and outcome (R, best and worst excursion) --" ; P -c "select symbol, outcome, count(*) as n, round(avg(outcome_r)::numeric,2) as avg_r, round(sum(outcome_r)::numeric,1) as sum_r, round(avg(mfe_r)::numeric,2) as avg_mfe_r, round(avg(mae_r)::numeric,2) as avg_mae_r from lane_observations where created_at > now()-interval '30 days' and decision in ('BUY','SELL') and symbol in ('XAUUSD','XAGUSD','GOLD','SILVER') group by symbol, outcome order by symbol, n desc" ; echo "-- 4. real closed trades of the two demo accounts, last 30 days, gold and silver --" ; P -c "select a.login, t.symbol, count(*) as closed, count(*) filter (where t.profit > 0) as won, round(sum(t.profit)::numeric,2) as sum_profit, round(avg(t.rr)::numeric,2) as avg_rr from trades t join mt5_accounts a on a.id = t.account_id where a.login in ('52834417','52901228') and t.status='closed' and t.close_time > now()-interval '30 days' and t.symbol in ('GOLD','SILVER','XAUUSD','XAGUSD') group by a.login, t.symbol order by a.login, t.symbol" ; echo "-- 5. news reactions measured so far for gold and silver (rows, with a validated actual, clean of overlap) --" ; P -c "select asset, count(*) as rows, count(*) filter (where validated) as validated_actual, count(*) filter (where validated and overlap_n = 0) as clean, to_char(max(release_at) at time zone 'UTC','MM-DD') as newest_release from macro_reactions where asset in ('GOLD','SILVER','XAUUSD','XAGUSD') group by asset order by asset" ; echo "== X4 done =="
```

- **Tested here** with the docker stand-in against a local Postgres 16 with seeded rows: read 1 found seeded VIX
  bars, read 2 counted a value whose actual arrived in a later row as ONE value with an actual, reads 3 and 4
  found seeded outcomes (`GOLD` is the stored name, so both spellings are in the filter; my first filter
  `XAU% / XAG%` would have returned nothing and is corrected), a planted `delete` was refused:
  "cannot execute DELETE in a read-only transaction".
- **What it hides:** read 3 is the PLATFORM'S PAPER LANES (a hypothesis generator, never a gate authority) and
  only 30 days; read 4 is profit in account money, not R, and only what the reporter stored; no MFE/MAE exists
  for real trades.

## WHAT THE CODE SAYS TO HIS QUESTIONS (read 20:41 to 20:45 UTC 15 Dec; code, not the box)

- **Evidence board** (`evidence_board.py`, v5.197): a page that only READS other builders. It stores nothing.
  Its summary word comes from released figures only.
- **Where news and macro come from today:** (1) the calendar = ForexFactory's this-week file, posted by the
  brain: title, time, impact, forecast, previous, **never an actual** (`macro_sources.py` head). (2) the actual
  of US releases = FRED / ALFRED official series, pulled by the sweeper every 6 h (`macro_sources`,
  `news_official`). (3) MT5's own calendar = `BBCalendarExport.mq5` -> `mt5_calendar_push.py` ->
  table `mt5_calendar_values` (`mt5_calendar.py`), display and evidence only. (4) headlines = RSS feeds pulled by
  the app every 15 min (`news_pull`, `geo_news`). (5) VIX, real yield, 10-year, breakeven = FRED series.
- **MY X1 READ 7 MEASURED THE WRONG COLUMN.** "0 actuals of 133" counted `economic_events.actual`, the FEED's
  field, which nothing fills BY DESIGN. Whether MT5 delivers actuals is in `mt5_calendar_values`, which no block
  of mine has read. Until X4 read 2: **NOT SEEN.** (The bot window's "0 of 450" is its own witness, not mine.)
- **Outside vendors (his decision, cost NOT KNOWN to me):** a calendar WITH actuals and consensus for all
  currencies is the one thing no free source here gives; Trading Economics or Financial Modeling Prep sell it.
  Not before X4 says whether MT5 already carries it. Twelve Data candles are another venue's prices: never for
  repairing or extending IC Markets candles (a second parallel series under the candle law); usable only as a
  separately-labelled research set. A key would go into the environment's settings, never into chat.
- **Feature A (news impact):** exists as MEASUREMENT, not as a score. `macro_reactions` records for each USD
  release family what GOLD, SILVER, US100, DXY, US10Y did at 5/15/30/60/240 min, with the ladder RECORDED ->
  PRELIMINARY -> VALIDATED -> TRADING-USEFUL; `news_scenarios` gives HOT / IN-LINE / SOFT; `news_facts` keeps the
  textbook rule (hawkish Fed = gold down) as "contextual implication", direction UNKNOWN until measured
  (`VALIDATED_DIRECTIONS` empty, held by a test). What starves it is the actual and consensus, not code.
  **Confirmed versus speculation is NOT built**: headlines carry a source tier and a keyword class only.
- **Feature B (signal performance):** exists for the platform's own lanes: `lane_observations` holds entry, SL,
  TP1/TP2, structure, ATR, bias, news, regime, spread, macro, session, outcome, R, `mfe_r`, `mae_r`, per symbol.
  For REAL trades (`trades`): entry, SL, TP, exit, profit, session; **no MFE/MAE and no market conditions.**
  Gold and silver apart = X4 reads 3 and 4, no build.
- **Any build here needs his word**: the freeze runs to 6 Jan 2027 and his direction of today is "no more
  develop". Nothing was built.

## HIS QUESTION OF ABOUT 20:50 UTC 15 DEC (verbatim) AND WHAT I RECOMMEND — NOT BUILT

"Also this new name come everytime in mt5 vix, oil, dxy this should system auto solve . we can not udate code
like this or we need to make one admin page if name change then i can put in new name sir. think"

- **Where the name lives:** only in the reporter's setting on the Windows box. The platform already strips the
  contract letters at its door (`canonical_symbol`: `DXY_H7` -> DXY, `VIX_F7` -> VIX), so the platform needs
  nothing when a contract rolls.
- **Recommendation: the reporter solves it itself, no admin page.** The setting holds the ROOT (`DXY`, `VIX`);
  at start and once an hour the reporter asks the terminal for every `DXY_*` / `VIX_*` contract and pushes the
  one that is live. An admin page would still be a hand every month, and the platform cannot reach the Windows
  setting, so the reporter would have to fetch its list from the platform: more parts, same hand.
- **What must be decided by evidence before a line is written (NOT KNOWN today):** how "live" is told on this
  broker: expiry date in the symbol's own record, or the freshest tick among the contracts. Two witnesses,
  never one. A wrong pick writes another contract's prices under the same name, so on doubt it must refuse
  and say so, never guess. The price step at each roll stays in the series and must be marked.
- **OIL:** the list holds `XTIUSD` (spot, no contract letters). Which oil name changes for him: NOT KNOWN.
- **This is a build of the reporter (a new version, a restart on the Windows box): his word.** First step would
  be one read-only block on the Windows box listing the contracts the terminal offers with expiry and last tick.

## W21 WAS RUN BY HIM — READ-BACK (his paste; the Windows box's clock 21:02:42 UTC 15 Dec; read 21:04 UTC)

| Line | What it says | Reading |
|---|---|---|
| before / after | the two lists differ at one place: `VIX_Z6` -> `VIX_F7` | the change took; old line saved in `C:\brotherbot\symbols_before_W21.txt` |
| settings lines | before 6, after 6 | nothing else in the value moved |
| service | Running; pid 13364 started 21:02:42 UTC; pid 2052 (V18 reporter) keeps 21 Nov | one restart, the right service |
| log (stamps are local, UTC+1) | the `VIX_Z6 ... symbol not known` lines end at 22:02:24 local, BEFORE the restart; after it: offset +2h agreed, calendar validated | no `VIX_F7 ... symbol not known` line |

- **What this does NOT show:** a stored VIX bar. The log's tail was read about 30 s after the restart; no line
  says VIX_F7 pushed anything, and none says it failed. `VIX_F7` is absent from the list of clock witnesses
  (so is `DXY_H7` in the later two): a witness is a symbol whose tick MOVED between two reads, so absence is not
  evidence either way. **VIX bars: NOT SEEN until X4 read 1.**

## THE TERMINAL WINDOW'S NOTE OF 15 DEC (his paste, about 20:56 UTC) AND HIS WORD TO BUILD

"Terminal 2.35.0 is merged (update pending on the box). No polling interval changed. New 'Evidence Report' tab:
reads only while that tab is open, at most once a minute, about 15 reads for the instrument on screen, most of
them shared with what the chart already holds in its cache. Your usd_rows count is now printed as you send it.
Nothing asked of you." — and, on my question whether to build the reporter so it picks the live contract by
itself: **"yes Build sir because manually monitor make mistake"**.

## THE BUILD — 5.280 / REPORTER 1.13.0 / COMPARE 1.1.2 (built 20:57 to 21:13 UTC 15 Dec; suite 3014 passed, 50 skipped; NOT MERGED, NOT ON ANY BOX)

- **What it is:** CHANGELOG 5.280 and `agents/mt5_reporter/README.md`, section "Dated contracts roll by
  themselves". The setting keeps its name; the reporter moves forward along the chain on proof.
- **The rule in one line:** last tick AND newest 1m bar of the current contract both an hour behind a later
  contract's (or the terminal refuses the name and a later one gives both), the same answer twice in a row,
  forward only, held at start until confirmed, and with no proof the configured name as before.
- **What I could NOT witness (said in the CHANGELOG too):** the live terminal. Whether IC Markets lists the next
  contract before the front one dies, and what a frozen contract's tick reads, are NOT SEEN. Both unknowns fall
  to "stay". The first log lines after the install are the witness.
- **Proof here:** 19 tests against a faked terminal replaying the week (DXY_Z6 frozen, VIX_Z6 gone); each of
  five rules broken on purpose once, a test failed each time (2, 3, 1, 1 and 4 failures).
- **Side effects named:** the next three contracts of each chain appear in the terminal's Market Watch; at a
  restart DXY and VIX bars start one to three minutes after the others; a new file `contract_rolls.log`.
- **Deploy, when he says merge (each step its own block, after a live witness, on his word):**
  1. X4 (given now) is the live witness of the Linux box: branch, head, version.
  2. Linux box: update to 5.280 (restarts app and sweeper) so it serves the two new files.
  3. Windows box: fetch `mt5_reporter.py` and `mt5_compare.py` by hash, keep the old files, restart
     `BrotherBotReporter`, read the `contract` lines. The V18 reporter service is not restarted (its candles are
     off; it keeps 1.12.1 in memory until its own next restart, and will report the new file hash only then).
- **Hashes (LF bytes):** reporter `0cbc25e14d0dd4f721c07ab87de66f5e5801e376ec7db270f8a2f7dfc40b0ed1`, compare `8dc19c3fb135a6e84537459ff5e007eb284f81677a451ec457fddaa7cd45c933`; the files they replace:
  reporter `5a96e41af3358c3ef2b46025cc1ac437b5689b8c63c64f3d8bd2097b3448bc92`, compare
  `3ad38c5c43f5c952e6b5b6854f6b982dce7fcf92807ef715987508815ea5e074`.

## X4 READ-BACK (his paste; box clock 21:17:00 UTC 15 Dec; read 21:18 UTC). His word under it: "if all work done then can merge and give update command thanks"

| Read | What the box says | Reading |
|---|---|---|
| head line | branch `claude/quirky-davinci-8wvfxd`, head `328e976`, app 5.279 | the live witness for D9 |
| 1 VIX | 1m newest 21:14 (3 min old), 57 bars in the last 60 min; 5m 21:10; 15m 21:00; same stamps as DXY | **VIX IS BACK. `VIX_F7` is the right name. W21 proved.** |
| 2 MT5 calendar | 450 rows = 450 values, ALL received by 10 Dec 23:41 UTC (4.9 days ago); every clock AGREE; 243 values released in 7 days, 0 with an actual (USD 60, 0) | the MT5 calendar push delivered ONCE and stopped; no value carries an actual |
| 3 paper lanes, 30 d | GOLD filled 1,268 (SL 864, TP1 258, TIMEOUT 146) sum +294.6R; SILVER filled 1,168 (SL 871, TP1 193, TIMEOUT 104) sum −44.8R; MFE/MAE recorded on every filled row | paper plans, many per hour on the same move: NOT independent trades, a hypothesis only |
| 4 real trades, 30 d | 52834417: GOLD 12 closed, 3 won, −6.02 · SILVER 21, 6 won, +54.49. 52901228: GOLD 4, 2 won, −21.66 · SILVER 8, 5 won, +36.56. `rr` empty on all | three of four cells are under n=20 (luck by the Evidence Law); gold worse than silver in both, consistent with the constitution's note, not a new finding |
| 5 news reactions | GOLD 146 rows, 90 with a validated actual, 51 clean of overlap; SILVER the same; newest 15 Dec | the measurement runs; 51 clean rows across ALL families is far from 100 per family |

- **What read 2 cannot separate:** values released AFTER the last push (10 Dec 23:41) could not have an actual in
  our table whatever MT5 holds. Whether MT5 itself has the actual is still NOT SEEN; what is seen is that the
  push stopped. Whose task runs `mt5_calendar_push.py` on the Windows box: NOT KNOWN to me.
- **The VIX hole (NOT MEASURED, from the reporter's rule of 100 newest bars):** dead from 14 Dec 21:59 UTC; the
  restart at 21:02 UTC 15 Dec re-sent 100 bars per timeframe, so 1m is missing until about 19:25 UTC 15 Dec and
  5m until about 12:45 UTC 15 Dec; 15m and above are whole. Same repair as the DXY hole, his word, JOB 2.
- The paste also shows the Terminal's own update to 2.35.0 finishing in that shell (`/srv/signalmesh-terminal`).
  Not mine; named only because it is in the paste.

## BLOCK D9 — LINUX BOX: UPDATE TO 5.280, RESTARTS APP AND SWEEPER (written 21:19 UTC 15 Dec; given after the merge, on his word "can merge and give update command")

```bash
cd /srv/brotherbot && echo "== D9: update the box to 5.280 (RESTARTS app and sweeper) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running $v   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.279" ] || [ "$v" = "5.280" ] ; } && f="$HOME/applog-before-5.280.log" && { [ "$v" = "5.280" ] || docker compose logs -t --no-log-prefix app > "$f" 2>&1 < /dev/null ; } && echo "app log of 5.279 kept: $( { wc -l < "$f" ; } 2>/dev/null) lines in $f   Traceback lines: $(grep -cF "Traceback" "$f" 2>/dev/null)" && git pull --ff-only && grep -q 'VERSION = "5.280"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 60 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- the two agent files this box now serves (sha256) --" ; docker compose exec -T app python -c "import httpx; [print(' ', n, httpx.get('http://127.0.0.1:8000/downloads/' + n + '.sha256', timeout=30).text.strip()) for n in ('mt5-reporter.py', 'mt5-compare.py')]" < /dev/null ; echo "Traceback lines since the restart: app $(docker compose logs --since 5m app 2>&1 < /dev/null | grep -cF Traceback)  sweeper $(docker compose logs --since 5m sweeper 2>&1 < /dev/null | grep -cF Traceback)" ; echo "== D9 done ==" ; } || echo "== D9 STOPPED: a check or a step above failed; nothing after it ran =="
```

- **Live witness it rests on:** X4, 21:17:00 UTC: branch `claude/quirky-davinci-8wvfxd`, head `328e976`, app 5.279.
- **Tested here** with stand-ins for docker and git and a local copy of the app answering the two hash routes:
  normal (5.279 → 5.280, both hashes printed as below), run again on 5.280, box on another version (STOPPED
  before anything), the pull brings no 5.280 (STOPPED before the build), wrong branch (STOPPED).
- **Correct output:** `running 5.279`, the build, `app 5.280  sweeper 5.280`, then
  `mt5-reporter.py 0cbc25e14d0dd4f721c07ab87de66f5e5801e376ec7db270f8a2f7dfc40b0ed1` and
  `mt5-compare.py 8dc19c3fb135a6e84537459ff5e007eb284f81677a451ec457fddaa7cd45c933`, Traceback 0 and 0,
  `== D9 done ==`.
- **What it does:** keeps the app log of 5.279 in `~/applog-before-5.280.log`, pulls, rebuilds, restarts app and
  sweeper (about two minutes without pages). No schema change, so no database step; the nightly dump is the
  backup. **What it hides:** build output is long; a failed build shows as `D9 STOPPED` with the old containers
  still running.

## BLOCK W22 — WINDOWS VPS, POWERSHELL: TWO FILES REPLACED, ONE SERVICE RESTART (written 21:20 UTC 15 Dec; for AFTER the D9 paste)

```powershell
$svc='BrotherBotReporter'; $d='C:\brotherbot'; $u='https://app.signalmesh.dev/downloads/'; $w=@(@('mt5_reporter.py','mt5-reporter.py','5a96e41af3358c3ef2b46025cc1ac437b5689b8c63c64f3d8bd2097b3448bc92','0cbc25e14d0dd4f721c07ab87de66f5e5801e376ec7db270f8a2f7dfc40b0ed1'),@('mt5_compare.py','mt5-compare.py','3ad38c5c43f5c952e6b5b6854f6b982dce7fcf92807ef715987508815ea5e074','8dc19c3fb135a6e84537459ff5e007eb284f81677a451ec457fddaa7cd45c933')); $m={ param($t) (("$t" -creplace 'bb_[A-Za-z0-9_\-]{6,}','bb_***') -replace '(KEY|SECRET|TOKEN|PASSWORD)(\s*[=:]\s*)\S+','$1$2***') }; $h={ param($p) if(Test-Path $p){ (Get-FileHash $p -Algorithm SHA256).Hash.ToLower() } else { 'MISSING' } }; "== W22: install reporter 1.13.0 and compare 1.1.2 in $d (fetched by hash, old files kept), then RESTART service $svc (REPLACES TWO FILES, RESTARTS ONE SERVICE) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $q=Get-ItemProperty ('HKLM:\SYSTEM\CurrentControlSet\Services\'+$svc+'\Parameters') -ErrorAction SilentlyContinue; $st=''+(Get-Service $svc -ErrorAction SilentlyContinue).Status; $stop=''; $todo=@(); foreach($x in $w){ $p=Join-Path $d $x[0]; $g=& $h $p; if($g -eq $x[3]){ $x[0]+'  already the new file' } elseif($g -eq $x[2]){ $x[0]+'  is the file this block expects to replace'; $todo+=,$x } else { $stop=$x[0]+' on this box is neither the old nor the new file (sha256 '+$g+')' } }; if(-not $q){ $stop='the settings of '+$svc+' cannot be read (not an administrator window, or no such service)' } elseif($st -ne 'Running'){ $stop='service '+$svc+' is "'+$st+'", not Running' }; if((-not $stop) -and $todo.Count -eq 0){ $stop='both files are already the new ones' }; if(-not $stop){ foreach($x in $todo){ $n=(Join-Path $d $x[0])+'.new'; try { Invoke-WebRequest ($u+$x[1]) -OutFile $n -UseBasicParsing -ErrorAction Stop } catch { $stop='the download of '+$x[1]+' failed ('+$_.Exception.Message+')' }; if(-not $stop){ $g=& $h $n; if($g -ne $x[3]){ $stop='the downloaded '+$x[1]+' has sha256 '+$g+', not the expected one (is the Linux box on 5.280?)' } }; if($stop){ break } } }; if($stop){ foreach($x in $w){ Remove-Item ((Join-Path $d $x[0])+'.new') -ErrorAction SilentlyContinue }; 'STOP: '+$stop+'. NOTHING CHANGED.' } else { foreach($x in $todo){ $p=Join-Path $d $x[0]; Copy-Item -Force $p ($p+'.before_W22'); Move-Item -Force ($p+'.new') $p; $x[0]+'  replaced; the old file is kept as '+$x[0]+'.before_W22; sha256 now '+(& $h $p) }; "-- restarting $svc, then waiting 4 minutes for its first contract answers --"; Restart-Service $svc; Start-Sleep 240; 'service '+$svc+' is now: '+(Get-Service $svc).Status; foreach($x in @(Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -match 'mt5_reporter' })){ 'pid '+$x.ProcessId+'  session '+$x.SessionId+'  started '+$x.CreationDate.ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC' }; "-- the service's log: contract lines and anything wrong, newest last (stamps are this box's local time) --"; $k=0; foreach($f in @($q.AppStdout,$q.AppStderr | Where-Object { $_ } | Select-Object -Unique)){ if(Test-Path $f){ $k++; $f+'  written '+(Get-Item $f).LastWriteTimeUtc.ToString('yyyy-MM-dd HH:mm:ss')+' UTC'; foreach($l in @(Get-Content $f -Tail 400 | Select-String -Pattern 'contract|CONTRACT|HELD for|offset detected|REFUS|PAUSED|ERROR|Traceback|symbol_select' | Select-Object -Last 16)){ '   '+(& $m $l.Line) } } }; if($k -eq 0){ 'the service keeps no log file that this block can find' }; 'UNDO: copy the two .before_W22 files back over mt5_reporter.py and mt5_compare.py and restart '+$svc }; "== W22 done ==";
```

- **Tested here** (PowerShell 7.4.6, stand-ins for the registry, the service, the process list and the download;
  real files and real hashes): parses, parses pasted twice, no PS7-only operator. Eight situations: normal (both
  replaced, both old files kept as `.before_W22`, ONE restart), download fails, download is not the file,
  service not Running, settings unreadable, a file on the box that is neither the old nor the new one, both
  already new, one already new: the first six bad ones say STOP, NOTHING CHANGED, leave both files as they were
  and restart nothing. A planted key in the log came out as `***`.
- **Correct output:** two `replaced` lines ending in the two hashes above, service Running, one pid started this
  minute, then log lines `contract DXY (setting DXY_H7, pushing ...)` and `contract VIX (setting VIX_F7, ...)`,
  ending in `confirmed` or `ASSUMED`. A `CONTRACT ROLL` line, an `UNDECIDED` that stays, or a Traceback is to be
  pasted back before anything else.
- **What it does on the box:** replaces `mt5_reporter.py` and `mt5_compare.py`, restarts `BrotherBotReporter`,
  waits four minutes. DXY and VIX bars start one to three minutes after the other symbols. The next three
  contracts of each chain appear in the terminal's Market Watch. **The V18 reporter service is not restarted.**
- **Undo:** printed by the block: copy the two `.before_W22` files back and restart the service.

## MERGED ON HIS WORD (21:23:40 UTC 15 Dec)

Pull request 200 → `claude/quirky-davinci-8wvfxd`, merge commit `28c6b63`; both checks `test` success on head
`f9e436e`. The box is still on 5.279 / `328e976` (X4, 21:17 UTC). D9 given to him next; W22 only after the D9
paste shows the two hashes.

### FOURTH NOTE FOR THE TERMINAL WINDOW (written 21:25 UTC 15 Dec; replaces the third, which he never passed; to be given when the 5.280 deploy is read back)

```
FROM THE PLATFORM WINDOW (window S) - 15 Dec 2026. For the TERMINAL window. Nothing asked of you.
1. DXY CANDLES ARE BACK since 19:01 UTC and VIX CANDLES since 21:02 UTC today (our reporter reads DXY_H7 and
   VIX_F7 now; the symbols stay DXY and VIX). The macro-readings witness word should read AGREE again.
2. HOLES REMAIN, print them as they are: DXY 1m from Sunday's reopen to 15 Dec 17:21 UTC, 5m to 15 Dec 10:40,
   15m to 14 Dec 15:00. VIX 1m from 14 Dec 21:59 to about 15 Dec 19:25, 5m to about 15 Dec 12:45 (the VIX ends
   are not measured). 30m and above are whole on both. The newest 100 bars of each timeframe are the new
   contract's prices, older ones the old contract's.
3. FROM 5.280 THE REPORTER FOLLOWS THE NEXT CONTRACT BY ITSELF (DXY quarterly, VIX monthly). Nothing changes in
   any route or field you read. At a roll expect the same picture as today: a short gap, then 100 bars re-sent.
4. THE CALENDAR'S ACTUAL: the feed carries none by design. MT5's own calendar values reached us once (450 rows,
   10 Dec) and stopped, none with an actual. Keep printing the actual as empty; do not derive one.
5. Still true: spread and tick volume on every gold and silver bar (MT5 points); real 10-year yield stored (FRED
   DFII10, daily); US10Y stays RETIRED. Your 2.35.0 note is read; nothing needed from us.
```

## D9 WAS RUN BY HIM — READ-BACK (his paste, the tail only; read 21:36 UTC 15 Dec). His word above it: "Make it stable that next 1 year can run system without problem ."

| Line | What it says | Reading |
|---|---|---|
| versions | `app 5.280  sweeper 5.280  head 28c6b63` | the Linux box runs the merge of pull request 200 |
| served files | `mt5-reporter.py 0cbc25e1…0b0ed1`, `mt5-compare.py 8dc19c3f…45c933` | both equal the repository's files: the witness W22 rests on |
| Traceback | app 0, sweeper 0 since the restart | clean start |

- **What the paste does not show:** the lines above `app 5.280` (the box clock, `running 5.279`, the kept app log)
  were not pasted. NOT SEEN, and not needed for W22.
- **W22 given to him next** (recorded above, word for word, with its test).

## HIS WORD ON A YEAR (15 Dec, with the D9 paste, read 21:36 UTC) AND WHAT I ANSWERED

"Make it stable that next 1 year can run system without problem ."

- **Said to him:** nobody can promise a year. What can be done is to find, by measurement, everything that fills
  up, expires or needs a hand inside twelve months, and close each on his word.
- **Known today (witnessed or read in code):** contract names (closed by 5.280 once W22 is read back) · disk:
  95 G free on 15 Dec, growth per day NOT MEASURED; `docker-compose.yml` sets no log size limit; each rebuild adds
  build cache (12 G on 15 Dec) · the MT5 calendar push stopped on 10 Dec · the candle holes (DXY, VIX) and JOB 2 ·
  the v7 webhook secret not rotated (his decision, DEMO) · the V18 reporter keeps 1.12.1 in memory.
- **NOT SEEN, to be measured by one read-only block (Y1) after W22:** how fast the database and the backups grow,
  when the web certificate expires and whether its renewal runs, memory and restart counts of the containers,
  what the Windows box does after a reboot.
- **Nothing was changed for this.** Every clean-up that deletes or moves rows needs his word (his standing rule).

## HIS FILE "Economic_calendar.htm" (uploaded 21:41 UTC 15 Dec; read 21:44 UTC). His question: "This only show Mt5 calender so this ok?"

- **What the file is:** an export written by MetaTrader 5 (its own generator tag), 346,236 bytes, UTF-16. One
  table with the columns Time, Currency, Event, Priority, Period, **Actual**, Forecast, Previous; 339 events,
  Monday 14 to Saturday 19 December. Which terminal wrote it and at what minute: NOT KNOWN (not in the file).
- **Counted, not eyeballed:** Monday 42 events, Tuesday 58, Wednesday 88, Thursday 87, Friday 63, Saturday 1.
  **With an Actual: 0 on every day**, the 100 events of Monday and Tuesday included, which were already past
  when he sent it (example: USD `PPI m/m`, High, Tuesday 15:30 terminal time: Actual empty, Forecast 0.4%,
  Previous 0.3%). Forecast is filled on 208 rows, Previous on 269.
- **Reading:** the terminal's calendar itself has the Actual column and it is EMPTY for released events. This
  agrees with the two other witnesses (our table: 450 values, 0 actuals; the bot window: 0 of 450). So the
  earlier NOT SEEN is answered as far as this terminal goes: **MT5 here gives time, forecast and previous, and
  does not give the actual.** Restarting the stopped calendar push would therefore bring no actual.
- **What this cannot say:** whether another terminal or another broker's MT5 fills the column. One file, one
  terminal.
- **Answer given to him:** OK for the timetable, forecast and previous; NOT OK as a source of the actual. US
  actuals already come from FRED (official, minutes to hours after the release; 90 of 146 gold reactions carry a
  validated one). A paid calendar would add: actuals for the other currencies, consensus history, and the actual
  within seconds. His decision; not needed for the system to run.

## W22 WAS RUN BY HIM — READ-BACK (his paste; the Windows box's clock 21:53:50 UTC 15 Dec; read 22:00 UTC). THE 5.280 DEPLOY IS DONE ON BOTH BOXES.

| Line | What it says | Reading |
|---|---|---|
| files | both "is the file this block expects to replace", both `replaced`, sha256 `0cbc25e1…0b0ed1` and `8dc19c3f…45c933` | the box held exactly the old files; it now holds the built ones; old ones kept as `.before_W22` |
| service | Running; pid 3028 started 21:53:53 UTC; pid 2052 (V18 reporter) keeps 21 Nov | one restart, the right service |
| 22:54:04 local | `contract VIX (setting VIX_F7, pushing NOTHING YET): ASSUMED VIX_F7 — the terminal offers no later contract of VIX [VIX_F7: tick 12-15 23:54:03, 1m bar 12-15 23:54:00]`; the same for DXY_H7 | the rule runs on the live terminal; both contracts tick now (server clock = UTC+2) |
| 22:54 and 22:55 | `candle push HELD for VIX_F7 / DXY_H7 this cycle` | held two cycles, as designed |
| 22:56:31 | `VIX_F7 confirmed (ASSUMED)`, `DXY_H7 confirmed (ASSUMED)`, `pushing VIX_F7`, `pushing DXY_H7` | third equal answer: both are pushed again, two and a half minutes after the others |
| clock lines | +2h agreed by 26 or 27 names each cycle, DXY_H7 and VIX_F7 among them | clock fine |

- **A NOT SEEN ANSWERED BY THE LIVE TERMINAL:** today it offers NO later contract of either chain (no `VIX_G7`,
  no `DXY_M7`). So this broker shows one contract at a time, and ASSUMED is the normal state between rolls. At
  a roll the new name must appear; then either the old one is refused (the VIX_Z6 case) or it stays frozen (the
  DXY_Z6 case). Both are in the rule. **A real roll is still NOT SEEN: VIX in January is the witness.**
- **ONE LINE I CANNOT FULLY READ, named:** the first of the 16 lines shown is a line of PROGRAM TEXT
  (`if said != _CONTRACT_SAID.get(sym) or (not confirmed and cycles % 30 == 0):`), before the new process's
  first stamped line (22:53:59). That is how a Python traceback prints a source line; the block showed only the
  last 16 matches, so its header is cut off. **My reading, NOT PROVEN:** the OLD process (1.12.1 in memory) was
  stopped after the file had already been replaced on disk, and its stop message printed line N of the NEW file
  (Python reads the text from disk when it prints). Nothing can fail at that line, and the new process's lines
  after it show no ERROR and no "cycle failed". To be read in full by the Windows half of the year check (Y2).
- **What this paste does not show:** a stored bar. The receiver's proof is Y1 read 1.
- **Undo, if ever needed:** copy the two `.before_W22` files back and restart `BrotherBotReporter`.

### THE NOTE FOR THE TERMINAL WINDOW AS GIVEN TO HIM (22:01 UTC 15 Dec; replaces the third and the fourth, which he never passed)

```
FROM THE PLATFORM WINDOW (window S) - 15 Dec 2026. For the TERMINAL window. Nothing asked of you.
1. DXY CANDLES ARE BACK since 19:01 UTC and VIX CANDLES since 21:02 UTC today (contracts DXY_H7 and VIX_F7; the
   symbols stay DXY and VIX). The macro-readings witness word should read AGREE again.
2. HOLES REMAIN, print them as they are: DXY 1m from Sunday's reopen to 15 Dec 17:21 UTC, 5m to 15 Dec 10:40,
   15m to 14 Dec 15:00. VIX 1m from 14 Dec 21:59 to about 15 Dec 19:25, 5m to about 15 Dec 12:45 (the VIX ends
   are not measured). 30m and above are whole on both. The newest 100 bars of each timeframe are the new
   contract's prices, older ones the old contract's.
3. THE PLATFORM IS 5.280 SINCE TONIGHT and the reporter 1.13.0 since 21:53 UTC: it follows the next DXY / VIX
   contract by itself. No route or field you read changed. At a roll expect a short gap, then 100 bars re-sent.
4. THE CALENDAR'S ACTUAL: the feed carries none, and MT5's own calendar has none either (Shyam's export of today:
   339 events, 0 actuals, 100 of them already released). Keep printing it empty; do not derive one.
5. Still true: spread and tick volume on every gold and silver bar (MT5 points); real 10-year yield stored (FRED
   DFII10, daily); US10Y stays RETIRED. Your 2.35.0 note is read; nothing needed from us.
```

## BLOCK Y1 — LINUX BOX, READ-ONLY: WHAT FILLS UP, EXPIRES OR RESTARTS INSIDE A YEAR (written 22:01 UTC 15 Dec; his word: "Make it stable that next 1 year can run system without problem")

```bash
cd /srv/brotherbot && echo "== Y1: what fills up, expires or restarts inside a year (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)  app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=120000" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "-- 1. DXY and VIX after the reporter's update: newest 1m bar and bars of the last 30 minutes --" ; P -c "select symbol, to_char(max(ts) at time zone 'UTC','MM-DD HH24:MI') as newest_1m_utc, round((extract(epoch from now()-max(ts))/60)::numeric,0) as age_min, count(*) filter (where ts > now()-interval '30 minutes') as bars_last_30m from candles where symbol in ('VIX','DXY','GOLD') and tf = '1m' and ts > now()-interval '2 days' group by symbol order by symbol" ; echo "-- 2. the disk, the nightly dumps (date and size), docker's own count --" ; df -h / | tail -1 ; du -sh backups 2>/dev/null || echo "backups: NOT READABLE by this user" ; ls -l --time-style=+%Y-%m-%d backups/nightly/brotherbot-*.dump 2>/dev/null | awk '{printf "  dump %s  %.2f GB\n", $6, $5/1073741824}' ; docker system df < /dev/null ; echo "-- 3. the database, its 12 largest tables, and the rows each growing table took in the last 7 days --" ; P -c "select pg_size_pretty(pg_database_size(current_database())) as database_size" ; P -c "select c.relname as table_name, pg_size_pretty(pg_total_relation_size(c.oid)) as total_size, pg_total_relation_size(c.oid) as bytes, c.reltuples::bigint as rows_estimate from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname = 'public' and c.relkind = 'r' order by pg_total_relation_size(c.oid) desc limit 12" ; P -c "select 'lane_observations' as table_name, count(*) as rows_7d, to_char(min(created_at) at time zone 'UTC','YYYY-MM-DD') as oldest_in_7d from lane_observations where created_at > now()-interval '7 days' union all select 'webhook_logs', count(*), to_char(min(created_at) at time zone 'UTC','YYYY-MM-DD') from webhook_logs where created_at > now()-interval '7 days' union all select 'sh_candidates', count(*), to_char(min(created_at) at time zone 'UTC','YYYY-MM-DD') from sh_candidates where created_at > now()-interval '7 days' union all select 'ch_candidates', count(*), to_char(min(created_at) at time zone 'UTC','YYYY-MM-DD') from ch_candidates where created_at > now()-interval '7 days' union all select 'sh_bars', count(*), to_char(min(ingested_at) at time zone 'UTC','YYYY-MM-DD') from sh_bars where ingested_at > now()-interval '7 days' union all select 'ch_candles', count(*), to_char(min(ingested_at) at time zone 'UTC','YYYY-MM-DD') from ch_candles where ingested_at > now()-interval '7 days' union all select 'metal_telemetry', count(*), to_char(min(received_at) at time zone 'UTC','YYYY-MM-DD') from metal_telemetry where received_at > now()-interval '7 days' union all select 'market_snapshots', count(*), to_char(min(timestamp_utc) at time zone 'UTC','YYYY-MM-DD') from market_snapshots where timestamp_utc > now()-interval '7 days'" ; P -c "select 'oldest row kept' as what, (select to_char(min(created_at) at time zone 'UTC','YYYY-MM-DD') from webhook_logs) as webhook_logs, (select to_char(min(received_at) at time zone 'UTC','YYYY-MM-DD') from metal_telemetry) as metal_telemetry, (select to_char(min(created_at) at time zone 'UTC','YYYY-MM-DD') from lane_observations) as lane_observations" ; echo "-- 4. the web certificate and what renews it --" ; echo | openssl s_client -servername app.signalmesh.dev -connect app.signalmesh.dev:443 2>/dev/null | openssl x509 -noout -enddate -issuer 2>/dev/null || echo "certificate: NOT READABLE from this box" ; systemctl list-timers --all --no-pager 2>/dev/null | grep -i -E 'certbot|acme|backup|brotherbot' || echo "no timer named certbot, acme, backup or brotherbot" ; echo "scheduled lines in this user's crontab (schedule and first word only): $(crontab -l 2>/dev/null | grep -c -E '^[0-9*@]')" ; crontab -l 2>/dev/null | grep -E '^[0-9*@]' | awk '{ if (substr($1,1,1) == "@") print "  " $1, $2 ; else print "  " $1, $2, $3, $4, $5, $6 }' ; echo "-- 5. the machine and the containers: uptime, memory, restarts, log size limit --" ; uptime ; free -m | sed -n '1,2p' ; docker stats --no-stream --format '  {{.Name}}  mem {{.MemUsage}}  cpu {{.CPUPerc}}' < /dev/null ; for c in $(docker compose ps -q < /dev/null) ; do docker inspect -f '  {{.Name}}  restarts={{.RestartCount}}  started={{.State.StartedAt}}  log={{.HostConfig.LogConfig.Type}} {{.HostConfig.LogConfig.Config}}' "$c" < /dev/null ; f="$(docker inspect -f '{{.LogPath}}' "$c" < /dev/null)" ; echo "     log file size: $( { du -h "$f" 2>/dev/null || echo 'NOT READABLE by this user' ; } | awk '{print $1, $2, $3, $4, $5}')" ; done ; echo "== Y1 done =="
```

- **Tested here** with stand-ins (docker, git, openssl, systemctl, crontab) against a local Postgres 16: every
  read printed; three dump files listed with date and size; a planted `delete` was refused ("cannot execute
  DELETE in a read-only transaction"); a planted crontab with a secret in an environment line, in a command
  argument and after an `@reboot` word printed NONE of the three (my first version printed the third: fixed
  before it was given). A statement that runs over two minutes is cut by the database, not left hanging.
- **What it reads:** 1 the receiver's proof that DXY and VIX bars arrive after W22 · 2 disk, the nightly dumps by
  date and size (their growth is the database's), docker's count · 3 database size, the 12 largest tables, rows
  of the last 7 days in the eight growing tables, the oldest row kept in three of them · 4 the certificate's end
  date and whatever renews it · 5 uptime, memory, restart counts, and whether container logs have a size limit.
- **What it hides:** it opens one outbound connection to our own site to read the certificate; crontab lines are
  cut to the schedule and the first word; log file sizes need root and print NOT READABLE otherwise; read 3 scans
  two large tables once (seconds to a minute). The Windows box is not in it (Y2, later).


## HIS WORDS AND THE BUILD OF 5.281 (22:24 UTC, 15 Dec)

His words, as written: "Build us10Y" with his list on saving tokens ending "save token please"; then, while the
suite ran: "Also brain never send telegram massage for NVDIA, ANT or some forex so need to check there have some
problem . maybe telegram massage not updated all asset with brain plan."

- **5.281:** `webhooks.SYMBOL_ALIASES`: `UST10Y` no longer maps to `US10Y`; `UST10YR`, `USTNOTE10Y` -> `UST10Y`.
  Same table in `mt5_compare.py` (1.1.3, sha256 `e75195d9685d10c1243382fc2df1da9e39f1b50a08237389dc32005e63ee9781`).
  `series_identity.NOTE_PRICE_SYMBOLS`, `macro_readings` key `note_price`, `own_bars` excludes a note-price bar
  under the yield's name, desk page line, retirement record sentence. Tests: `tests/test_note_price_name_5281.py`
  (12), `tests/test_event_reaction.py` moved with the door. Suite: 3026 passed, 50 skipped (22:24 UTC).
- **Telegram reading (brain repo head `dc9f308`, code only, the box NOT SEEN):** one send, after APPROVE and
  dispatch; NVDA is SHADOW by default and returns before it; no per-asset plan message exists in the code read.
- No block was given in this step. Y1 is still the block waiting for his paste.

## MERGED — 5.281 (pull request 201, merge `c0f5fa5`, 22:32:41 UTC 15 Dec, on his word)

His words, as written: "Merge and write for Terminal and also tell him1 year should run this platform without
problem. Next we will collect all data and focus win rate improvement. maybe sort tp, maybe entry near sl
because Now AI era all is intelegent so we need supper thinking". Both `test` checks were success on head
`35a6731` before the merge.

### BLOCK D10 — Linux box, updates to 5.281 (RESTARTS app and sweeper). Given 22:41 UTC; NOT YET PASTED BACK.

```bash
cd /srv/brotherbot && echo "== D10: update the box to 5.281 (RESTARTS app and sweeper) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running $v   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.280" ] || [ "$v" = "5.281" ] ; } && f="$HOME/applog-before-5.281.log" && { [ "$v" = "5.281" ] || docker compose logs -t --no-log-prefix app > "$f" 2>&1 < /dev/null ; } && echo "app log of 5.280 kept: $( { wc -l < "$f" ; } 2>/dev/null) lines in $f   Traceback lines: $(grep -cF "Traceback" "$f" 2>/dev/null)" && git pull --ff-only && grep -q 'VERSION = "5.281"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 60 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- the two agent files this box now serves (sha256) --" ; docker compose exec -T app python -c "import httpx; [print(' ', n, httpx.get('http://127.0.0.1:8000/downloads/' + n + '.sha256', timeout=30).text.strip()) for n in ('mt5-reporter.py', 'mt5-compare.py')]" < /dev/null ; echo "Traceback lines since the restart: app $(docker compose logs --since 5m app 2>&1 < /dev/null | grep -cF Traceback)  sweeper $(docker compose logs --since 5m sweeper 2>&1 < /dev/null | grep -cF Traceback)" ; echo "== D10 done ==" ; } || echo "== D10 STOPPED: a check or a step above failed; nothing after it ran =="
```

- **Correct output:** `running 5.280`, then `app 5.281  sweeper 5.281  head c0f5fa5`, `mt5-reporter.py 0cbc25e1…`
  (unchanged), `mt5-compare.py e75195d9…` (new), `Traceback lines since the restart: app 0  sweeper 0`,
  `== D10 done ==`.
- **Tested** with the docker and git stand-ins and a local server, five situations: normal; run again on 5.281;
  wrong branch (stops before anything); a pull that brings no 5.281 (stops before the build); a box on 5.279
  (stops). It is block D9 with the two version numbers moved.
- **What it hides:** build output is long; `sleep 60` is a wait, not a proof; the two hashes are what the app
  serves from inside its own container.

### THE NOTE FOR THE TERMINAL WINDOW (given to him to pass on)

```
FROM THE PLATFORM WINDOW (S) - 15 Dec 2026, 22:33 UTC

Platform 5.281 is merged (merge c0f5fa5). The box update is pending; until Shyam says it is done, the box answers as 5.280.

1. NEW KEY, append-only. GET /api/v1/macro/readings, the US10Y row only, gains:
   "note_price": {"symbol": "UST10Y", "meaning": "<text>", "bars": {"tf", "state", "newest_bar", "age_min", "limit_min", "source", "why"}}
   bars.state is LIVE, STALE or NONE. This is the 10-year NOTE's PRICE. It moves OPPOSITE to the yield.
   Draw it as its own small line under US10Y with the words "note price". Never as the yield, and no arrow or trend from it.
   It will read NONE until the Windows reporter pushes the note (a later step). Print it as it comes.
2. CHANGED on the same row: own_bars.state for US10Y is now NONE with a "why" (it was STALE with the age of a note-price bar of 27 Aug). Print the why.
3. NOT changed: the word in US10Y's "bias" (LIVE / STALE). It belongs to the bias sender on the bot box.
4. A new candle symbol UST10Y will exist once it is pushed. It is a price series like any other. Do not fold it into US10Y.
5. Shyam's word: this platform must run one year without a problem. So from your side: no new polling, no faster interval, nothing that adds load. note_price comes in the call you already make. (The year check of the box is not finished: block Y1 is given, not read back.)
6. Shyam's next direction, NOT a build order: collect all data, then work on win rate. Ideas he named: a shorter TP, an entry nearer the SL. These wait for evidence from the stored tables. Nothing asked of you for it now.

Nothing else is asked of you.
```

- **His two ideas (shorter TP, entry nearer the SL):** not built, not judged. The paper lanes already store
  `mfe_r` and `mae_r` per filled limit (`lane_observations`), so a read-only block can count what a nearer TP or
  a nearer entry WOULD have done, per symbol and side. By the Evidence Authority law that is a hypothesis, never
  a gate change: only v7's own filled trades may justify one. Offered as the step after the year check.

## D10 READ BACK, THE TERMINAL'S FOUR POINTS, BLOCK W23 (22:51 UTC, 15 Dec)

His paste, the lines asked for: `app 5.281  sweeper 5.281  head c0f5fa5` · `mt5-reporter.py 0cbc25e1…` ·
`mt5-compare.py e75195d9…` · `Traceback lines since the restart: app 0  sweeper 0` · `== D10 done ==`.
**5.281 is on the Linux box.** His words: "D10 done, give Windows command for UST10Y_H7."

The Terminal window's note of 15 Dec, as he passed it: 1 FYI Terminal 2.35.0 is on the box, no polling interval
changed · 2 ASK `/ai/ask.json` should read `chart.terminal_evidence {method_version, as_of, text (max 12,000
chars)}`, give the text to the model as "the Terminal's display read, not a signal", and answer
`terminal_evidence: {read: true, chars: N}` · 3 ASK US10Y: a read route with the daily history of the stored
official 10-year yield (40 values or more, each with its date), or a pushed broker symbol as for DXY · 4 QUESTION
does the live bridge behind `/chart/candles.json` carry bid and ask on the box. Full text:
DESKTOPINTERFACE `docs/MESSAGE_TO_PLATFORM_2026-12-15.md` (NOT READ by this window).

What the code says (repo at `c0f5fa5`):
- **2:** `/ai/ask.json` exists (`app/routers/ai_chart.py`); nothing in `app/` reads `terminal_evidence`. A build. Not
  built: needs his word.
- **3:** no route reads the history of `macro_observations` (`DGS10`); `macro/readings` gives the newest value and
  the one before. A build (small, read-only). Not built: needs his word. The pushed broker symbol is `UST10Y`, the
  NOTE's PRICE: it must NOT fill a yield field.
- **4:** `/chart/candles.json` hands on what the bot box's bridge answers and adds `feed`; the route's own code
  names no bid or ask. What the bridge answers on the box is NOT SEEN: a read-only block can print its keys.

### BLOCK W23 — Windows VPS, administrator PowerShell. CHANGES ONE SETTING, REPLACES ONE FILE, RESTARTS `BrotherBotReporter`. Given 22:51 UTC.

```powershell
$svc='BrotherBotReporter'; $new='UST10Y_H7'; $d='C:\brotherbot'; $u='https://app.signalmesh.dev/downloads/mt5-compare.py'; $cf='mt5_compare.py'; $co='8dc19c3fb135a6e84537459ff5e007eb284f81677a451ec457fddaa7cd45c933'; $cn='e75195d9685d10c1243382fc2df1da9e39f1b50a08237389dc32005e63ee9781'; $r='HKLM:\SYSTEM\CurrentControlSet\Services\'+$svc+'\Parameters'; $m={ param($t) (("$t" -creplace 'bb_[A-Za-z0-9_\-]{6,}','bb_***') -replace '(KEY|SECRET|TOKEN|PASSWORD)(\s*[=:]\s*)\S+','$1$2***') }; $h={ param($x) if(Test-Path $x){ (Get-FileHash $x -Algorithm SHA256).Hash.ToLower() } else { 'MISSING' } }; "== W23: ADD $new to BB_CANDLE_SYMBOLS of service $svc, install compare 1.1.3 by hash, then RESTART that one service (CHANGES ONE SETTING, REPLACES ONE FILE, RESTARTS ONE SERVICE) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $q=Get-ItemProperty $r -ErrorAction SilentlyContinue; $e=@($q.AppEnvironmentExtra); $i=-1; for($j=0; $j -lt $e.Count; $j++){ if("$($e[$j])" -like 'BB_CANDLE_SYMBOLS=*'){ $i=$j } }; $st=''+(Get-Service $svc -ErrorAction SilentlyContinue).Status; $p=Join-Path $d $cf; $g=& $h $p; $stop=''; $doC=$false; $doS=$false; $line=''; $names=@(); if(-not $q){ $stop='the settings of '+$svc+' cannot be read (not an administrator window, or no such service)' } elseif($st -ne 'Running'){ $stop='service '+$svc+' is "'+$st+'", not Running' } elseif($i -lt 0){ $stop='no BB_CANDLE_SYMBOLS line in the service settings' } else { $line=''+$e[$i]; $names=@($line.Substring(18).Split(',') | ForEach-Object { $_.Trim() } | Where-Object { $_ }); if($names -contains $new){ 'the list already holds '+$new+': the setting is left as it is' } else { $doS=$true }; if($g -eq $cn){ $cf+'  already the new file' } elseif($g -eq $co){ $doC=$true; $cf+'  is the file this block expects to replace' } else { $stop=$cf+' on this box is neither the old nor the new file (sha256 '+$g+')' }; if((-not $stop) -and (-not $doC) -and (-not $doS)){ $stop='the name is already in the list and the file is already the new one' } }; if((-not $stop) -and $doC){ try { Invoke-WebRequest $u -OutFile ($p+'.new') -UseBasicParsing -ErrorAction Stop } catch { $stop='the download of mt5-compare.py failed ('+$_.Exception.Message+')' }; if(-not $stop){ $g2=& $h ($p+'.new'); if($g2 -ne $cn){ $stop='the downloaded mt5-compare.py has sha256 '+$g2+', not the expected one (is the Linux box on 5.281?)' } } }; if($stop){ Remove-Item ($p+'.new') -ErrorAction SilentlyContinue; 'STOP: '+$stop+'. NOTHING CHANGED.'; if($line){ 'now: '+$line } } else { if($doC){ Copy-Item -Force $p ($p+'.before_W23'); Move-Item -Force ($p+'.new') $p; $cf+'  replaced; the old file is kept as '+$cf+'.before_W23; sha256 now '+(& $h $p) }; if($doS){ $b=Join-Path $d 'symbols_before_W23.txt'; Set-Content -Encoding ASCII $b $line; 'before (saved in '+$b+'): '+$line; $e[$i]='BB_CANDLE_SYMBOLS='+((@($names)+$new) -join ','); Set-ItemProperty -Path $r -Name AppEnvironmentExtra -Value ([string[]]$e) -Type MultiString; $e2=@((Get-ItemProperty $r).AppEnvironmentExtra); 'settings lines before '+$e.Count+'  after '+$e2.Count; 'after : '+(@($e2 | Where-Object { "$_" -like 'BB_CANDLE_SYMBOLS=*' }) -join ' | '); "-- restarting $svc, then waiting 4 minutes for its first contract answers --"; Restart-Service $svc; Start-Sleep 240; 'service '+$svc+' is now: '+(Get-Service $svc).Status; foreach($x in @(Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -match 'mt5_reporter' })){ 'pid '+$x.ProcessId+'  session '+$x.SessionId+'  started '+$x.CreationDate.ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC' }; $k=0; foreach($f in @($q.AppStdout,$q.AppStderr | Where-Object { $_ } | Select-Object -Unique)){ if(Test-Path $f){ $k++; $f+'  written '+(Get-Item $f).LastWriteTimeUtc.ToString('yyyy-MM-dd HH:mm:ss')+' UTC'; $tl=@(Get-Content $f -Tail 600); '-- log lines that name UST10Y, newest last (stamps are this box local time) --'; $a=@($tl | Select-String -Pattern 'UST10Y' | Select-Object -Last 8); foreach($l in $a){ '   '+(& $m $l.Line) }; if($a.Count -eq 0){ '   NONE: the log does not name UST10Y in its last 600 lines' }; '-- the clock offset line, and anything wrong, in the same lines --'; $a=@($tl | Select-String -Pattern 'REFUS|PAUSED|ERROR|Traceback|symbol_select|offset detected' | Select-Object -Last 8); foreach($l in $a){ '   '+(& $m $l.Line) }; if($a.Count -eq 0){ '   none' } } }; if($k -eq 0){ 'the service keeps no log file that this block can find' }; 'UNDO of the setting: the old line is in '+$b } else { 'no restart: only the compare file changed, and no service runs it' } }; "== W23 done ==";
```

- **Correct output:** `mt5_compare.py  replaced … sha256 now e75195d9…`, `before` / `after :` lines where `after`
  is the same list with `,UST10Y_H7` at the end, `settings lines before 6  after 6`, `service … Running`, a pid
  started this minute, then a log line `contract UST10Y: UST10Y_H7 confirmed`.
- **If the terminal does not offer the name** the UST10Y lines say so (UNDECIDED / HELD, later `symbol_select`):
  nothing else is harmed; the old list is in `C:\brotherbot\symbols_before_W23.txt` and an undo block follows.
- **Tested** in PowerShell 7.4.6 with stand-ins, eleven situations: normal; run again; doubled paste (the second
  run stops); name present and old file (file only, no restart); new file and name absent (setting and restart);
  unknown file; download fails; wrong download; service stopped; settings unreadable; no symbols line. In every
  STOP nothing changed (0 restarts, 6 lines, file hash as before). A planted key in the log printed as `***`.
  Parse check: no PowerShell-7-only operator.
- **What it hides:** it prints only the symbols line of the settings, never the others; it waits 4 minutes; it
  reads the last 600 log lines and shows at most 8 that name UST10Y and 8 that look wrong; the V18 reporter is
  not touched. The name `UST10Y_H7` is the bot side's read of 22 Nov, NOT SEEN by this window.

### HIS TWO MESSAGES WHILE THE SUITE RAN (about 22:55 UTC): THE TERMINAL'S READINESS PAGE

He pasted the Terminal's Readiness page (adapter 2.35.0): Account heartbeat PARTIAL (`••••1228 OFFLINE`, 1 of 2) ·
Broker position reconciliation NOT VERIFIED · V18 account connectivity WARNING (the account rows carry no role) ·
Execution safety gates NOT READY, 6 of 6 NOT BUILT, `can_place false` · Live trading readiness NOT READY. Then, as
written: "Why you did not make all green - NOT BUILT so can make also Execution safety gates — NOT READY 6 of 6
gates NOT BUILT; can_place false this problem so you can make this all green sir?"

Answer given: the six gates are LOCKS of the Terminal, not faults. NOT BUILT means the Terminal cannot place an
order, which is what it is meant to be today (its own word: PHASE_1_TO_5_DISPLAY_ONLY). Turning the words green
without building and testing each gate would be false data; building them makes the Terminal an order sender,
which is his decision, the Terminal window's work, and against nothing-bypasses-the-council unless designed for
it. Not this window's to build. What IS this window's on that page: `••••1228 OFFLINE` (NOT READ yet; a dead
second row of that login is on the open list) and two fields the Terminal says the platform does not send (an
account role; broker-confirmed positions): builds, his word first.

## W23 READ BACK · HIS APPROVAL · THE BUILD OF 5.282 · BLOCK P1 (23:14 UTC, 15 Dec)

**W23, his paste (Windows clock 23:01:48 UTC):** compare replaced, `sha256 now e75195d9…` · `settings lines before
6  after 6` · `after :` = the old list with `,UST10Y_H7` at the end · service Running, new pid 7500 started
23:01:50 UTC (the V18 one, pid 2052, keeps 21 Nov) · log: `contract UST10Y (setting UST10Y_H7, pushing NOTHING
YET): ASSUMED UST10Y_H7 … [tick 12-16 01:02:00, 1m bar 12-16 01:02:00]`, HELD two cycles, then at 00:05:11 local
(23:05:11 UTC) `contract UST10Y: UST10Y_H7 confirmed (ASSUMED)` and `pushing UST10Y_H7`; offset +2h agreed by 30
names, UST10Y_H7 among them. **The terminal offers the name and the reporter pushes it.** One line
`Traceback (most recent call last):` stands between the 00:00:48 and 00:01:57 local lines: the minute of the
restart, as at W22. Its body is not in the paste; reading (the stopped process's last words) still NOT PROVEN.

**His words (about 23:07 UTC), in short as written:** "I do not want anything false sir." Point 1: keep the
existing behaviour. Point 2 `/ai/ask.json` terminal_evidence: "APPROVED TO BUILD" (source, timestamp, direction and
confidence where available; preserve the original evidence and its provenance; do not invent missing values;
read-only and non-executable; unvalidated evidence must not trigger trading signals). Point 3 official US 10-year
yield history: "APPROVED TO BUILD" (FRED DGS10; percent; observation date, retrieval timestamp, source; missing
observations and weekends handled; never substitute UST10Y price). Point 4 bid/ask: "Before making changes,
provide proof" (all keys of the bridge, whether bid and ask exist and are current, whether the platform route
preserves them, timestamp and symbol). Acceptance: one proof block showing the four. "No production deployment
without approval."

**5.282 built, NOT merged, NOT deployed:** see CHANGELOG. `services/ai_chart.py` (reader, label, answer key),
`services/yield_history.py` + `GET /api/v1/macro/yield-history`. What the code already says for point 4:
`services/bridge.fetch_chart_candles` copies `bid`, `ask`, `spread` from the bridge's reply (`body.get(...)`) and
`/chart/candles.json` hands the dict on: the route PRESERVES them; whether the bridge SENDS them is what P1 reads.

### BLOCK P1 — Linux box, READ-ONLY. Given 23:14 UTC; not yet pasted back.

```bash
cd /srv/brotherbot && echo "== P1: the chart bridge (bid and ask), UST10Y, the official yield, the account rows, signals per symbol (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)  app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" ; echo "-- 1 and 2. the chart bridge on the bot box: the raw reply, then what the platform hands on --" ; docker compose exec -T app python -c $'import httpx, datetime as dt\nfrom app.database import SessionLocal\nfrom app.services.bridge_config import resolve\nfrom app.services.bridge import fetch_chart_candles, broker_ticker\nc = resolve(SessionLocal()); url = (c.get("url") or "").rstrip("/"); key = c.get("key") or ""\nprint("bridge address configured:", "yes" if url else "NO", "  key set:", "yes" if key else "NO")\nfor sym in ("GOLD", "EURUSD"):\n    print("--", sym, "asked as", broker_ticker(sym), "at", dt.datetime.now(dt.timezone.utc).strftime("%H:%M:%S UTC"))\n    b = None\n    try:\n        r = httpx.get(url + "/candles", headers=({"X-Bridge-Key": key} if key else {}), params={"symbol": broker_ticker(sym), "tf": "1", "n": 3, "live": 1}, timeout=15)\n        b = r.json()\n        print("   RAW reply http", r.status_code, " type", type(b).__name__)\n    except Exception as e:\n        print("   RAW bridge call failed:", type(e).__name__)\n    if isinstance(b, dict):\n        print("   RAW all keys:", sorted(b.keys()))\n        for k in sorted(b.keys()):\n            if not isinstance(b[k], (list, dict)):\n                print("   >", k, "=", "***" if any(w in k.lower() for w in ("key", "secret", "token", "pass")) else str(b[k])[:60])\n        rows = b.get("candles") if isinstance(b.get("candles"), list) else b.get("rows") if isinstance(b.get("rows"), list) else []\n        print("   bars in reply:", len(rows), "  newest bar:", (str(rows[-1])[:200] if rows else "NONE"))\n        print("   bid key in reply:", "bid" in b, "  ask key in reply:", "ask" in b, "  keys that name a time:", [k for k in sorted(b.keys()) if "time" in k.lower() or k.lower().endswith("ts")] or "NONE")\n    d = fetch_chart_candles(sym, "1", 3, url=url, key=key)\n    print("   PLATFORM VIEW (what /chart/candles.json hands on): state", d.get("state"), " bid", d.get("bid"), " ask", d.get("ask"), " spread", d.get("spread"), " last_ts", d.get("last_ts"), " age_s", d.get("age_s"), " error", (str(d.get("error"))[:90] or "none"))' < /dev/null 2>&1 | grep -v '^Traceback\|^  File \|^    ' | cut -c1-400 ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=60000" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "-- 3. UST10Y (the NOTE's PRICE) as stored, per timeframe --" ; P -c "select tf, count(*) bars, to_char(max(ts) at time zone 'UTC','MM-DD HH24:MI') newest_utc, round(extract(epoch from (now()-max(ts)))/60) age_min, round(min(close)::numeric,3) lowest_close, round(max(close)::numeric,3) highest_close from candles where symbol='UST10Y' group by tf order by min(case tf when '1m' then 1 when '5m' then 2 when '15m' then 3 when '30m' then 4 when '1h' then 5 when '4h' then 6 else 7 end)" ; echo "-- 4. the official YIELD as stored (FRED DGS10, percent) --" ; P -c "select count(distinct period) days_stored, min(period) oldest, max(period) newest, round(min(value)::numeric,2) lowest, round(max(value)::numeric,2) highest, (select round(value::numeric,2) from macro_observations where series='DGS10' order by period desc, first_seen_at desc limit 1) newest_value, to_char(max(last_seen_at) at time zone 'UTC','MM-DD HH24:MI') last_fetch_utc, string_agg(distinct source, ',') sources, count(*) filter (where value >= 20) not_a_yield from macro_observations where series='DGS10'" ; echo "-- 5. what sits under the name US10Y in the candle table, by level (a yield is under 20, a note price is 50 or more) --" ; P -c "select case when close < 20 then 'YIELD level' when close >= 50 then 'NOTE-PRICE level (old, excluded)' else 'UNKNOWN level' end kind, tf, count(*) bars, to_char(max(ts) at time zone 'UTC','YYYY-MM-DD HH24:MI') newest_utc, round(min(close)::numeric,3) lowest, round(max(close)::numeric,3) highest from candles where symbol='US10Y' group by 1,2 order by 1,2" ; echo "-- 6. the MT5 account rows and their last heartbeat --" ; P -c "select id, case when login in ('52834417','52901228') then login else '****'||right(login,4) end login, status, to_char(last_heartbeat_at at time zone 'UTC','YYYY-MM-DD HH24:MI') last_heartbeat_utc, round(extract(epoch from (now()-last_heartbeat_at))/60) age_min from mt5_accounts order by login, id" ; echo "-- 7. signals the platform heard in 14 days, per symbol and system (ok = approved or executed) --" ; P -c "select symbol, system, count(*) heard, count(*) filter (where status in ('approved','executed')) ok, to_char(max(created_at) at time zone 'UTC','MM-DD HH24:MI') newest_utc from signals where created_at > now() - interval '14 days' group by 1,2 order by 1,2 limit 80" ; echo "== P1 done =="
```

- **Reads:** 1-2 the bot box's chart bridge for GOLD and EURUSD, 1-minute, 3 bars: every key of the raw reply,
  every plain value, the newest bar, whether `bid` and `ask` are there, any key that names a time; then what the
  platform's own reader makes of the same call (state, bid, ask, spread, newest bar time, age) · 3 UST10Y bars
  per timeframe · 4 the stored DGS10 (days, range, newest, last fetch, source) · 5 what sits under `US10Y` in the
  candle table by level · 6 the MT5 account rows with their last heartbeat (his question on `••••1228 OFFLINE`)
  · 7 signals heard in 14 days per symbol and system (his Telegram question).
- **Tested** with stand-ins: a fake bridge with bid/ask and a tick time; one without; one that refuses the key;
  no bridge at all; the SQL against the local database; a planted `delete` is refused (`read-only transaction`);
  a planted key in the reply and in the settings never printed (0 hits; a key-like name prints `***`).
- **What it hides:** it makes 4 real calls to the bridge (2 raw, 2 through the platform's reader), display only,
  nothing stored · lines of a Python traceback are cut, only its last line shows · every line is cut at 400
  characters · logins other than the two named in the constitution print as `****` and four digits · it proves
  the bridge and the stored data; it CANNOT prove the two new routes, which are not on the box.

## P1 READ BACK · 5.282 MERGED (`206f231`, 23:46:24 UTC 15 Dec) · BLOCK D11 (23:47 UTC)

His words: "merge and give update command." Both `test` checks were success on head `de84f94` before the merge
(pull request 202).

**P1, his paste (bridge asked at 23:42:11 UTC; the header lines were not in the paste):**
- **1-2 the bridge SENDS bid and ask, and the platform hands them on.** Raw keys: `ask, bid, closed_only, count,
  forming_last, rows, spread, spread_points, status, symbol, tf, utc_normalized`. GOLD (asked as XAUUSD in the
  reply) bid 3699.86 / ask 3699.93 / spread 0.07 / spread_points 7.0; EURUSD bid 1.07607 / ask 1.07608 / spread
  1e-05. Platform view: `state LIVE`, the same bid, ask and spread, `last_ts 23:42:00`, `age_s 11`.
  **The reply carries NO time of its own for bid and ask.** My block printed `keys that name a time:
  ['spread_points']`: that is a FALSE HIT of my own test (the name ends in "ts"); no key names a time. What stands
  for "current": the newest bar is the forming one of the asking minute, 11 s old, and its close equals the bid
  (3699.86; 1.07607). A tick time is NOT SENT, so "current to the second" is NOT PROVEN.
- **3 UST10Y is stored on every timeframe:** 1m 136 bars, newest 23:40 (2 min); 5m 107; 15m 102; 30m 101; 1h 100;
  4h 100; 1d 100 (newest 14 Dec 22:00). Closes 104.2 to 108.9: a note price.
- **4 DGS10:** 790 days stored, 2023-10-16 to 2026-12-14, 3.63 to 5.31, newest value 4.86, last fetch 22:50 UTC,
  sources `FRED,TREASURY`, 0 values at 20 or more. (The 14 Dec value read 4.88 in an earlier read today: a later
  fetch or the other source changed it; which one is NOT KNOWN until the route shows that row's source and
  `revised`.)
- **5 under the name US10Y:** 4,836 old note-price bars (15m 1664, 1h 1319, 4h 1330, 1d 523; newest 27 Aug) and 70
  daily bars at a yield level (4.77 to 5.31, newest 14 Dec). The two are separable by level, as the rule says.
- **6 accounts:** id 3 `52834417` heartbeat 1 min ago · id 5 `52901228` 0 min ago · **id 4 `52901228`, status
  active, last heartbeat 2026-09-15 21:42 (131,159 min).** That dead row is the Terminal's `••••1228 OFFLINE`:
  the V18 account itself reports. Changing row 4 changes a real row: his word first.
- **7 signals in 14 days:** NO signal at all for NVDA, ANT or AAPL from any system. AUDUSD, GBPUSD, USDCAD,
  USDCHF (and LTC, SOL) arrive only from system `NQ-EA`, none from v18. v18 heard: BTC 33, ETH 14, EURUSD 24,
  GOLD 10, OIL 1, SILVER 12, US100 6, US30 9, USDJPY 10, XRP 10. **So the brain sends no Telegram message for
  NVDA / ANT / those pairs because no v18 signal for them ever reaches it** (the brain messages only an approved
  signal). Why the sensor sends none for them is the bot window's question.

### BLOCK D11 — Linux box, updates to 5.282 (RESTARTS app and sweeper). Given 23:47 UTC; PASTED BACK (see below).

```bash
cd /srv/brotherbot && echo "== D11: update the box to 5.282 (RESTARTS app and sweeper) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running $v   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.281" ] || [ "$v" = "5.282" ] ; } && f="$HOME/applog-before-5.282.log" && { [ "$v" = "5.282" ] || docker compose logs -t --no-log-prefix app > "$f" 2>&1 < /dev/null ; } && echo "app log of 5.281 kept: $( { wc -l < "$f" ; } 2>/dev/null) lines in $f   Traceback lines: $(grep -cF "Traceback" "$f" 2>/dev/null)" && git pull --ff-only && grep -q 'VERSION = "5.282"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 60 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- the two agent files this box now serves (sha256) --" ; docker compose exec -T app python -c "import httpx; [print(' ', n, httpx.get('http://127.0.0.1:8000/downloads/' + n + '.sha256', timeout=30).text.strip()) for n in ('mt5-reporter.py', 'mt5-compare.py')]" < /dev/null ; echo "Traceback lines since the restart: app $(docker compose logs --since 5m app 2>&1 < /dev/null | grep -cF Traceback)  sweeper $(docker compose logs --since 5m sweeper 2>&1 < /dev/null | grep -cF Traceback)" ; echo "== D11 done ==" ; } || echo "== D11 STOPPED: a check or a step above failed; nothing after it ran =="
```

- **Correct output:** `running 5.281`, then `app 5.282  sweeper 5.282  head 206f231`, both hashes unchanged
  (`0cbc25e1…`, `e75195d9…`), `Traceback lines since the restart: app 0  sweeper 0`, `== D11 done ==`.
- **Tested** with the stand-ins and a local server, five situations (normal; run again; wrong branch; a pull with
  no 5.282; a box on 5.280). It is D10 with the two version numbers moved (checked by diff).
- **Next:** the acceptance block (the four proofs). The `terminal_evidence` part needs ONE real Ask-AI call with
  his own model key (one call of his daily limit, one row in his chat history): named in that block.

## D11 READ BACK · BLOCK A1, THE ACCEPTANCE OF 5.282 (23:55 UTC, 15 Dec)

**D11, his paste:** `app 5.282  sweeper 5.282  head 206f231` · `mt5-reporter.py 0cbc25e1…` · `mt5-compare.py
e75195d9…` · `Traceback lines since the restart: app 0  sweeper 0` · `== D11 done ==`. **5.282 is on the box.**
Suite on the merged head before this commit: 3041 passed, 50 skipped (23:54 UTC).

### BLOCK A1 — Linux box. PART 1 MAKES ONE REAL ASK-AI CALL AND STORES ONE CHAT TURN; parts 2 to 4 are read-only. Given 23:55 UTC; PASTED BACK (see below).

```bash
cd /srv/brotherbot && echo "== A1: acceptance of 5.282 (part 1 makes ONE real Ask-AI call and stores ONE chat turn; parts 2 to 4 are READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)  app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" ; docker compose exec -T app python -c $'import datetime as dt\nfrom app.database import SessionLocal\nfrom app.models.trading import AIChatTurn, AIModelKey\nfrom app.models.user import User\nfrom app.services import ai_chart as ac\ndb = SessionLocal()\nm = db.query(AIModelKey).filter(AIModelKey.enabled.is_(True), AIModelKey.key_enc != "", AIModelKey.deleted_at.is_(None)).order_by(AIModelKey.last_used_at.desc().nullslast(), AIModelKey.id.desc()).first()\ntext = "ACCEPTANCE TEST OF SIGNALMESH 5.282. This text is not a market reading and holds no market data. If you can read it, begin your answer with the words: REPORT RECEIVED 5282."\nchart = {"terminal_evidence": {"method_version": "acceptance-test-5282", "as_of": dt.datetime.now(dt.timezone.utc).isoformat(), "text": text}}\nif m is None:\n    print("1. NO enabled model with a stored key: the call cannot be made, so READ cannot be proven here")\n    print("   the reader alone says:", ac.te_view(ac.read_terminal_evidence(chart)))\nelse:\n    u = db.get(User, m.user_id)\n    print("1. ONE real Ask-AI call with the stored model:", m.provider, m.model, "  calls today before:", ac.calls_today(db, m.id), "of", m.daily_limit)\n    v = ac.ask(db, u, m, "Acceptance test. Did you receive a Terminal report? Quote its first sentence. Give no trade plan.", "GOLD", "15m", "acceptance-5282", chart)\n    print("   turn", v.get("id"), " status", v.get("status"), " error", (v.get("error") or "none")[:120])\n    print("   terminal_evidence in the answer:", v.get("terminal_evidence"))\n    print("   the model answered:", (v.get("answer") or "")[:300].replace(chr(10), " | "))\n    print("   plan:", v.get("plan"), "  plan_allowed:", v.get("plan_allowed"))\n    t = db.get(AIChatTurn, v.get("id")) if v.get("id") else None\n    k = ((t.context or {}).get("terminal_evidence") or {}) if t else {}\n    print("   stored with the turn: prompt_version", (t.prompt_version if t else None), " method", k.get("method_version"), " as_of", k.get("as_of"), " state", k.get("state"), " chars", k.get("chars"), " read", k.get("read"), " stored text equals the sent text:", k.get("text") == text)\n    print("   calls today after:", ac.calls_today(db, m.id))' < /dev/null 2>&1 | grep -v '^Traceback\|^  File \|^    ' | cut -c1-600 ; docker compose exec -T app python -c $'import httpx, datetime as dt\nfrom app.config import get_settings\nfrom app.database import SessionLocal\nfrom app.models.trading import Candle\nfrom app.services.bridge import fetch_chart_candles\nfrom app.services.bridge_config import resolve\nH = {"X-Brain-Secret": get_settings().brain_webhook_secret}\nB = "http://127.0.0.1:8000/api/v1/macro/"\nr = httpx.get(B + "yield-history", params={"symbol": "US10Y", "days": 90}, headers=H, timeout=30)\nprint("2. GET /api/v1/macro/yield-history?symbol=US10Y&days=90 -> http", r.status_code)\nj = r.json() if r.status_code == 200 else {}\nrows = j.get("rows") or []\nvals = [x["value"] for x in rows]\nprint("   rule", j.get("rule"), " series", j.get("series"), " unit", j.get("unit"), " state", j.get("state"), " count", j.get("count"), " window", j.get("window"))\nprint("   newest", j.get("newest"))\nprint("   lowest", (min(vals) if vals else None), " highest", (max(vals) if vals else None), " refused_not_a_yield", j.get("refused_not_a_yield"), " sources", sorted({x["source"] for x in rows}), " revised rows", sum(1 for x in rows if x["revised"]))\nprint("   weekdays with no observation (listed, never filled):", j.get("no_observation_weekdays"))\nprint("   not published yet:", j.get("not_published_yet"))\nprint("   weekend dates among the rows:", [x["date"] for x in rows if dt.date.fromisoformat(x["date"]).weekday() > 4] or "none")\nfor x in rows[:2] + rows[-3:]:\n    print("   row", x["date"], x["value"], x["unit"], x["source"], " first stored", x["first_seen_at"], " last confirmed", x["last_seen_at"], " revised", x["revised"])\nr2 = httpx.get(B + "yield-history", params={"symbol": "UST10Y"}, headers=H, timeout=30)\nprint("3. the same route asked for the NOTE (symbol=UST10Y) -> http", r2.status_code, r2.text[:150])\nr3 = httpx.get(B + "readings", headers=H, timeout=30)\nus = [x for x in (r3.json().get("rows") or []) if x.get("symbol") == "US10Y"] if r3.status_code == 200 else []\nu = us[0] if us else {}\no = u.get("official") or {}; n = u.get("note_price") or {}; nb = n.get("bars") or {}; ob = u.get("own_bars") or {}\nprint("   macro/readings US10Y -> http", r3.status_code, " official:", o.get("series"), o.get("value"), o.get("unit"), "as of", o.get("as_of"), o.get("state"))\nprint("   macro/readings US10Y own_bars:", ob.get("state"), "-", (ob.get("why") or "")[:160])\nprint("   macro/readings US10Y note_price:", n.get("symbol"), nb.get("state"), " newest bar", nb.get("newest_bar"), " age_min", nb.get("age_min"))\ndb = SessionLocal()\nc = db.query(Candle).filter(Candle.symbol == "UST10Y", Candle.tf == "15m").order_by(Candle.ts.desc()).first()\nprint("   newest stored UST10Y 15m bar:", ((c.close, str(c.ts)) if c else "NONE"), " (a PRICE; the yield rows above are all under 20)")\nk = resolve(db)\nd = fetch_chart_candles("GOLD", "1", 3, url=k["url"], key=k["key"])\nprint("4. the bridge through the platform, GOLD: state", d.get("state"), " symbol", d.get("symbol"), " bid", d.get("bid"), " ask", d.get("ask"), " spread", d.get("spread"), " newest bar", d.get("last_ts"), " age_s", d.get("age_s"), " fetched", d.get("fetched_at"), " error", (str(d.get("error"))[:90] or "none"))' < /dev/null 2>&1 | grep -v '^Traceback\|^  File \|^    ' | cut -c1-600 ; echo "== A1 done =="
```

- **What it proves, one part per point he listed:** 1 a `terminal_evidence` report goes through the real ask
  function to his own stored model and comes back `read: True`, with the stored copy equal to what was sent · 2
  the yield-history route answers on the box with the stored DGS10 rows · 3 the same route refuses `UST10Y`, the
  readings show the yield and the note under their own names, and the newest stored UST10Y bar is a price · 4
  the bridge's bid, ask and spread as the platform hands them on.
- **What part 1 writes and spends, said before he runs it:** one call to his own model provider (one of the
  model's daily limit; the provider bills it), one row in `ai_chat_turns` in thread `acceptance-5282` (it shows
  in his Ask-AI history), one line in the AI ledger, the model's last-used time. The question and the usual chart
  data for GOLD (candles, bias, news) leave the box to that provider, as on every Ask-AI question. The report
  text is a plainly named test sentence, NOT market data. If no enabled model with a key is stored, part 1 says
  so and proves nothing.
- **Correct output:** part 1 `status OK`, `'read': True, 'chars': 172`, an answer that begins with or quotes
  `REPORT RECEIVED 5282`, `plan: None`, `prompt_version chartchat-v1+te1`, `stored text equals the sent text:
  True` · part 2 `http 200`, `series DGS10  unit percent`, `count` about 60, lowest and highest between 3 and 6,
  `refused_not_a_yield 0`, `weekend dates among the rows: none` · part 3 `http 400`, `own_bars: NONE - … is
  note-price`, `note_price: UST10Y LIVE` · part 4 `state LIVE` with bid, ask, spread.
- **Tested** with stand-ins (the real ask function, the real route on a local server, a fake bridge): a provider
  that answers (read True, stored text equal); a provider that refuses (status ERROR, read False, "the provider
  did not answer"); no model stored; bridge down; platform not answering (one error line, nothing invented).
  Planted keys (provider, bridge, brain secret) printed 0 times. **What the stand-in could not test: his real
  provider's answer.** In the refusing case my test sent ONE real request with a planted fake key to the
  provider named in the stand-in row; it answered 401. Named here because it left this machine.
- **What it hides:** traceback lines are cut to their last line; lines are cut at 600 characters; the model's
  answer at 300; it reads the brain secret and the bridge key from the settings to make its calls and never
  prints them.

## A1 READ BACK: POINTS 2, 3, 4 PROVEN ON THE BOX; POINT 1 NOT PROVEN (NO MODEL KEY) · BLOCK A2 · THE NOTE FOR THE TERMINAL (00:00 UTC, 16 Dec)

**His paste of A1 (box clock 23:56:50 UTC 15 Dec, head `206f231`, app 5.282), read against his four acceptance points:**

| his point | what the box printed | verdict |
|---|---|---|
| 1. actual terminal_evidence ingestion | `NO enabled model with a stored key: the call cannot be made`; the reader alone: `read False, chars 172, sent_chars 172, truncated False, state LIVE, age_min 0` | **NOT PROVEN.** The platform read and measured the report; no model was called, so `read: true` was never seen on the box. No chat turn was stored. |
| 2. actual historical US 10Y yield retrieval | `http 200`, `yield-history-v1`, `series DGS10 unit percent state MEASURED count 61`, window 2026-09-16 → 2026-12-15, newest 2026-12-14 = 4.86 FRESH, lowest 4.84, highest 5.31, sources FRED and TREASURY, 0 revised, each row with first stored / last confirmed | **PROVEN** |
| handles missing observations and weekends | `weekdays with no observation: 2026-10-12, 2026-11-11, 2026-11-26` (listed, never filled), `not published yet: 2026-12-15`, `weekend dates among the rows: none` | **PROVEN** (the three dates are weekdays without an observation; WHY they have none is not printed by the block) |
| 3. separation of yield and instrument price | the same route for `UST10Y` → `http 400 no official yield history under 'UST10Y'`; `refused_not_a_yield 0`; `macro/readings` US10Y official `DGS10 4.86 percent`, own_bars `NONE … note-price … excluded, never converted`, note_price `UST10Y LIVE` newest bar 23:30 UTC; newest stored UST10Y 15m close `107.162` | **PROVEN** |
| 4. actual bid/ask from the bridge | GOLD `state LIVE bid 3696.27 ask 3696.32 spread 0.05`, newest bar 23:56:00, age 58 s, fetched 23:56:58 UTC | **PROVEN** (second witness after P1; the bridge sends no tick time, so the age of the quote itself is NOT KNOWN) |

- **Why point 1 failed, as far as it is known:** the block's query (enabled, key stored, not deleted) found no row in
  `ai_model_keys`. Whether the table is empty, or holds rows that are disabled, deleted or keyless, was NOT
  PRINTED by A1 — block A2 prints it (counts and rows, never a key).
- **What point 1 needs:** a model with his own key, added in the Terminal's Ask AI panel (the routes are
  `/ai/models.json`, called by the Terminal on the same site; which button on which screen I have NOT SEEN). The
  key goes into that form only, never into chat. Then A2.
- **In the tests** (stand-in model, `tests/test_terminal_evidence_and_yield_5282.py`) `read` is true and the stored
  text equals the sent text. A test is not the box.

### BLOCK A2 — Linux box. MAKES ONE REAL ASK-AI CALL AND STORES ONE CHAT TURN when a model with a key exists; otherwise read-only. Given 00:00 UTC; PASTED BACK (see below).

```
cd /srv/brotherbot && echo "== A2: acceptance point 1 again (makes ONE real Ask-AI call with your stored model and stores ONE chat turn; nothing else is written) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)  app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" ; docker compose exec -T app python -c $'import datetime as dt\nfrom app.database import SessionLocal\nfrom app.models.trading import AIChatTurn, AIModelKey\nfrom app.models.user import User\nfrom app.services import ai_chart as ac\ndb = SessionLocal()\nR = db.query(AIModelKey).order_by(AIModelKey.id).all()\nprint("0. rows in ai_model_keys:", len(R), " deleted:", sum(1 for x in R if x.deleted_at), " enabled:", sum(1 for x in R if x.enabled and not x.deleted_at), " holding a key:", sum(1 for x in R if x.key_enc and not x.deleted_at), " (no key is printed)")\nfor x in R:\n    print("   row", x.id, x.provider, x.model, " enabled", x.enabled, " key stored", bool(x.key_enc), " deleted", bool(x.deleted_at), " last test:", (x.last_test or "never"), " last used:", str(x.last_used_at)[:16])\nm = db.query(AIModelKey).filter(AIModelKey.enabled.is_(True), AIModelKey.key_enc != "", AIModelKey.deleted_at.is_(None)).order_by(AIModelKey.last_used_at.desc().nullslast(), AIModelKey.id.desc()).first()\ntext = "ACCEPTANCE TEST OF SIGNALMESH 5.282. This text is not a market reading and holds no market data. If you can read it, begin your answer with the words: REPORT RECEIVED 5282."\nchart = {"terminal_evidence": {"method_version": "acceptance-test-5282", "as_of": dt.datetime.now(dt.timezone.utc).isoformat(), "text": text}}\nif m is None:\n    print("1. NO enabled model with a stored key: the call cannot be made, so READ cannot be proven here")\n    print("   the reader alone says:", ac.te_view(ac.read_terminal_evidence(chart)))\nelse:\n    u = db.get(User, m.user_id)\n    print("1. ONE real Ask-AI call with the stored model:", m.provider, m.model, "  calls today before:", ac.calls_today(db, m.id), "of", m.daily_limit)\n    v = ac.ask(db, u, m, "Acceptance test. Did you receive a Terminal report? Quote its first sentence. Give no trade plan.", "GOLD", "15m", "acceptance-5282", chart)\n    print("   turn", v.get("id"), " status", v.get("status"), " error", (v.get("error") or "none")[:120])\n    print("   terminal_evidence in the answer:", v.get("terminal_evidence"))\n    print("   the model answered:", (v.get("answer") or "")[:300].replace(chr(10), " | "))\n    print("   plan:", v.get("plan"), "  plan_allowed:", v.get("plan_allowed"))\n    t = db.get(AIChatTurn, v.get("id")) if v.get("id") else None\n    k = ((t.context or {}).get("terminal_evidence") or {}) if t else {}\n    print("   stored with the turn: prompt_version", (t.prompt_version if t else None), " method", k.get("method_version"), " as_of", k.get("as_of"), " state", k.get("state"), " chars", k.get("chars"), " read", k.get("read"), " stored text equals the sent text:", k.get("text") == text)\n    print("   calls today after:", ac.calls_today(db, m.id))' < /dev/null 2>&1 | grep -v '^Traceback\|^  File \|^    ' | cut -c1-600 ; echo "== A2 done =="
```

- **What it does:** line 0 prints how many rows `ai_model_keys` holds (deleted, enabled, holding a key) and each
  row's id, provider, model name, enabled, key stored yes/no, last test, last use — never a key. Line 1 is A1's
  part 1 unchanged.
- **Correct output:** `holding a key: 1` or more, then `status OK`, `'read': True, 'chars': 172`, an answer that
  begins with or quotes `REPORT RECEIVED 5282`, `plan: None`, `prompt_version chartchat-v1+te1`, `stored text
  equals the sent text: True`.
- **Tested** with the stand-ins: a stored model whose provider answers (read True, text equal, calls 0 → 1); no
  model (line 0 all zeros, line 1 says the call cannot be made). The doubled paste parses and would make TWO calls.
  **What the stand-in could not test: his real provider's answer.**
- **What it hides:** traceback lines are cut to their last line; lines at 600 characters; the answer at 300.
  **What leaves the box:** the question, the 172-character test text and the platform's GOLD 15m context, to his
  own provider, once.
- **My own slip while testing, 00:00 UTC:** I ran the seed script once without its database setting; it created a
  stray `brotherbot.db` in my working copy (ignored by git, never committed). Deleted. Nothing on the box.

### THE NOTE FOR THE TERMINAL WINDOW (`notes/terminal_15dec_f.txt` in the scratchpad, word for word)

```
FROM THE PLATFORM WINDOW - 15 Dec 2026 (23:59 UTC). Platform 5.282 is on the box (head 206f231). Answers to your four points of 15 Dec.

1. FYI, nothing to answer.

2. /ai/ask.json now reads chart.terminal_evidence {method_version, as_of, text}.
   - The answer carries terminal_evidence: {read, chars, sent_chars, truncated, method_version, as_of, age_min, state, why}.
   - read is true ONLY when a model answered the call that held the report. DISABLED, LIMIT or a provider error -> read false, with why.
   - state: LIVE when as_of is 15 min old or less, STALE when older, UNKNOWN when as_of is missing, has no zone, or is more than 2 min ahead of the platform clock. A STALE or UNKNOWN report is still given to the model, labelled so.
   - text is cut at 12,000 characters (truncated true, sent_chars = what you sent).
   - Optional source, direction, confidence are handed on only if you send them; nothing is derived from the text.
   - No terminal_evidence key in the request -> no such key in the answer, as before.
   - The report never changes plan_allowed. Turns that held a report are stored with prompt version chartchat-v1+te1.
   - WITNESSED on the box: the reader (172 chars, LIVE, read false). NOT WITNESSED on the box: a real model reading it - no enabled model with a stored key exists on the box (15 Dec 23:56 UTC). In tests with a stand-in model it reads true.

3. US10Y history: GET /api/v1/macro/yield-history?symbol=US10Y&days=90 (days 1..400; same login as /api/v1/macro/readings).
   - rows oldest first: {date, value, unit "percent", source, first_seen_at, last_seen_at, revised}. Series DGS10 (official 10-year yield).
   - Also: state MEASURED|STALE|NO_DATA, newest {date, value, age_days, freshness}, no_observation_weekdays, not_published_yet, refused_not_a_yield.
   - Weekends and holidays are NOT filled: a day with no observation has no row. Please do not carry a value forward as if published.
   - WITNESSED 15 Dec 23:56 UTC: http 200, 61 rows 2026-09-16 to 2026-12-14, 4.84 to 5.31, newest 4.86 (14 Dec), holes 12 Oct, 11 Nov, 26 Nov, 0 weekend rows.
   - symbol=UST10Y -> http 400. UST10Y is the 10-year NOTE's PRICE (about 107), pushed from MT5 since 15 Dec 23:05 UTC. It is never a yield: please never put it in a yield field. /api/v1/macro/readings US10Y now carries note_price {symbol UST10Y, meaning, bars}.

4. Bid and ask: YES. /chart/candles.json hands on bid, ask, spread from the bot-box bridge. WITNESSED 15 Dec 23:56 UTC: GOLD bid 3696.27 ask 3696.32 spread 0.05, state LIVE.
   - The bridge sends NO tick time. The age of bid/ask is NOT KNOWN from the payload; only the fetch time and the newest bar are.

Nothing asked of you.
```

## A2 READ BACK: THE MODEL TABLE IS EMPTY · HIS WORD ON `mt5_accounts` ID 4 · BLOCK T1 (00:15 UTC, 16 Dec)

- **His paste of A2 (box clock 00:11:16 UTC 16 Dec, head `206f231`, app 5.282):** `rows in ai_model_keys: 0  deleted: 0
  enabled: 0  holding a key: 0`, then `NO enabled model with a stored key`. **Read:** no model was ever added on
  this box (not a disabled or deleted one: none). Acceptance point 1 stays NOT PROVEN. It needs his own key in the
  Terminal's Ask AI panel; nothing this window can do for him, and nothing false will stand in for it.
- **A fact for the records, from the 00:08 UTC suite:** 3040 passed, 51 skipped, one more skip than at 23:54.
  Witnessed alone: `tests/test_honest_words.py:45` skips "under 90 minutes into the UTC day". Not a fault.
- **His word, same message:** "solve this sir mt5_accounts id 4 then any new note for terminal".
- **What the repository already says about it (read now, not remembered):** this is audit item DB-07.
  `scripts/dedupe_account_twins.py` records that on 1 and 3 Dec login …1228 sat on row 4 (last heartbeat 15 Sep)
  and row 5 (the live one) and that **20 broker tickets were stored under BOTH rows** — one deal counted twice by
  every page that sums trades. So "solve id 4" is two things, not one: (a) take row 4 out of use
  (`status inactive`: the page's own Deactivate button on `/mt5`, audited with its actor; the row and its history
  stay), (b) archive the doubled trade copies with the tool that exists (moves real rows; needs a fresh backup
  and its `--expect` number). Neither is run on a document: T1 reads the live state first.
- **What `inactive` changes, read in the code:** the sweeper's offline check and the engineering expected-set read
  only `active` rows. `/api/v1/accounts` still returns the row, with `status: inactive` and `online: false` — so
  whether the Terminal's `••••1228 OFFLINE` goes away depends on the Terminal reading `status`. That is the note
  for the Terminal, to be written after the row is changed, not before.

### BLOCK T1 — Linux box, READ-ONLY (the twin tool's dry run and three reads). Given 00:15 UTC; PASTED BACK (see below).

```
cd /srv/brotherbot && echo "== T1: the two rows of login 52901228 (READ-ONLY: a dry run, nothing changes) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)  app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" ; echo "1. the platform's own twin tool, dry run:" ; docker compose exec -T app python -m scripts.dedupe_account_twins --login 52901228 < /dev/null 2>&1 | cut -c1-300 | head -80 ; docker compose exec -T app python -c $'import datetime as dt\nfrom app.database import SessionLocal\nfrom app.models.trading import CopierLink, MT5Account, Trade\nfrom app.models.user import AuditLog\ndb = SessionLocal()\nnow = dt.datetime.now(dt.timezone.utc)\nR = db.query(MT5Account).filter(MT5Account.login == "52901228").order_by(MT5Account.id).all()\nprint("2. rows carrying login 52901228:", len(R))\nfor a in R:\n    hb = a.last_heartbeat_at\n    if hb is not None and hb.tzinfo is None:\n        hb = hb.replace(tzinfo=dt.timezone.utc)\n    age = "never" if hb is None else str(int((now - hb).total_seconds() // 60)) + " min"\n    cl = db.query(CopierLink).filter((CopierLink.master_account_id == a.id) | (CopierLink.slave_account_id == a.id)).count()\n    q = db.query(Trade).filter(Trade.account_id == a.id)\n    lt = q.order_by(Trade.open_time.desc()).first()\n    print("   row", a.id, " user", a.user_id, " status", a.status, " online", a.is_online, " heartbeat age", age, " is_master", a.is_master, " offline_notified", a.offline_notified, " copier links", cl, " trades", q.count(), " newest trade opened", (str(lt.open_time)[:16] if lt else "none"), " row created", str(a.created_at)[:10])\nA = db.query(AuditLog).filter(AuditLog.action == "mt5_login_ambiguous")\nlast = A.order_by(AuditLog.id.desc()).first()\nprint("3. audit rows mt5_login_ambiguous (one a day while a report meets two rows):", A.count(), " newest:", (str(last.created_at)[:16] if last else "none"))' < /dev/null 2>&1 | grep -v '^Traceback\|^  File \|^    ' | cut -c1-400 ; echo "== T1 done =="
```

- **Correct output:** part 1 names `2 rows · LIVE row #5`, each row with status, last heartbeat and trade counts,
  `tickets under BOTH rows: N`, a line per ticket, `would be archived: N`, `DRY RUN — nothing was changed` · part 2
  one line per row (row 4: `online False`, a heartbeat age of about 131,000 min; `copier links` and `is_master`
  decide whether deactivating is clean) · part 3 the count of ambiguity audit rows.
- **Tested** with stand-ins on a seeded database: two rows with three doubled tickets (3 would be archived); a
  copier link on the dead row (shown); one row only ("No (server, login) is registered on more than one row");
  the tool missing from the image (its error line shows, parts 2 and 3 still print). The database file was
  byte-identical before and after. The doubled paste parses and only prints twice.
- **MY FAULT, FOUND IN THE TEST AND FIXED BEFORE GIVING:** my usual traceback filter drops lines that start with
  four spaces — and the tool prints the row that is NOT live with six. The first version of this block hid the
  very row the block is about. Part 1 now has no such filter (only a cut at 300 characters and 80 lines).
- **What it hides:** part 1 past 80 lines and 300 characters; in parts 2 and 3 traceback lines are cut to their
  last. It prints the login (one of the two the constitutions name), account names, user ids and broker tickets;
  no password, no key.

## T1 READ BACK: THE TWO ROWS BELONG TO TWO DIFFERENT USERS; NOTHING IS DOUBLED · BLOCK T2 (00:25 UTC, 16 Dec)

**His paste of T1 (box clock 00:23:35 UTC 16 Dec, head `206f231`, app 5.282):**

| | row 4 | row 5 |
|---|---|---|
| user | **4** | **14** |
| name | `V18-AI` | `copy` |
| status | active | active |
| last heartbeat | 2026-09-15 21:42 UTC (131,200 min) | 00:22 UTC, online |
| trades | 53 (52 closed, 1 pending), newest opened 26 Aug | 183 (181 closed, 1 pending), newest 15 Dec 01:47 |
| copier links / is_master | 0 / False | 0 / False |
| row created | 2026-08-07 | 2026-09-15 |

- `tickets under BOTH rows: 0`, `would be archived: 0`. **The 20 doubled tickets the tool's own text records for
  1 and 3 Dec are not there now.** Whether an archive run removed them or they were counted otherwise is NOT
  KNOWN from this paste (`quarantined_rows` was not read). So half (b) of the plan — archive — has nothing to do.
- One pending trade sits on the dead row: `trades.id 130`, ticket 1868995872, ETH BUY, pending, last touched not
  recorded. No report will ever close it there. Named, NOT touched; what it should become is his decision.
- `mt5_login_ambiguous` audit rows: 0 — as the code predicts, because the resolver works per user and each user
  holds the login once.
- **THE FINDING THAT CHANGES THE PLAN:** the rows are not one user's duplicate. Row 4 is user 4's registration of
  the login (created 7 Aug); on 15 Sep, the minute row 4 went silent, row 5 was created under user 14 and the
  reporter has fed that one since. `/api/v1/accounts` returns only the asking user's rows. So if the Terminal is
  logged in as user 4 it sees row 4 (OFFLINE) and can NOT see row 5 at all; setting row 4 to `inactive` would
  leave it with no V18 account, and its "V18 account connectivity — WARNING" would be about the wrong thing. If
  it is logged in as user 14 it sees row 5 and row 4 is not its row. **Which user the Terminal's session belongs
  to is NOT KNOWN** — P1 printed the rows without their users, and I read "dead duplicate" into them. That was an
  inference from a missing column; T2 reads it.
- **Nothing is changed.** Deactivating row 4 is held until T2 is read: it may be right, or the real fault may be
  that two users each hold half of one system.

### BLOCK T2 — Linux box, READ-ONLY. Given 00:25 UTC; PASTED BACK (see below).

```
cd /srv/brotherbot && echo "== T2: who owns which account row, and who is logged in (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; docker compose exec -T app python -c $'import datetime as dt\nfrom app.database import SessionLocal\nfrom app.models.trading import MT5Account, Trade\nfrom app.models.user import User, UserSession\ndb = SessionLocal()\nnow = dt.datetime.now(dt.timezone.utc)\ndef age(ts):\n    if ts is None:\n        return "never"\n    if ts.tzinfo is None:\n        ts = ts.replace(tzinfo=dt.timezone.utc)\n    m = int((now - ts).total_seconds() // 60)\n    return str(m) + " min" if m < 2880 else str(m // 1440) + " days"\nR = db.query(MT5Account).order_by(MT5Account.id).all()\nprint("1. every row of mt5_accounts:", len(R), " (login shown by its last 4 digits only)")\nfor a in R:\n    print("   row", a.id, " user", a.user_id, " login ..." + str(a.login)[-4:], " name", repr(a.account_name), " status", a.status, " online", a.is_online, " heartbeat", age(a.last_heartbeat_at), " trades", db.query(Trade).filter(Trade.account_id == a.id).count())\nids = sorted({a.user_id for a in R})\nprint("2. the users who own those rows (no name, no email):")\nfor u in db.query(User).filter(User.id.in_(ids)).order_by(User.id).all():\n    S = db.query(UserSession).filter(UserSession.user_id == u.id, UserSession.revoked.is_(False))\n    last = S.order_by(UserSession.last_seen_at.desc()).first()\n    print("   user", u.id, " role", u.role, " access", u.access_level, " approval", u.approval_status, " suspended", u.is_suspended, " created", str(u.created_at)[:10], " last login", age(u.last_login_at), " open sessions", S.count(), " newest session seen", age(last.last_seen_at if last else None))\nt = db.get(Trade, 130)\nprint("3. trades.id 130:", ("NOT FOUND" if t is None else " ".join(str(x) for x in ("account", t.account_id, "user", t.user_id, "ticket", t.ticket, t.symbol, t.direction, "status", t.status, "opened", str(t.open_time)[:16], "signal link", t.signal_id))))' < /dev/null 2>&1 | grep -v '^Traceback\|^  File \|^    ' | cut -c1-400 ; echo "== T2 done =="
```

- **Correct output:** part 1 every account row with its user, the login's last 4 digits, status, online and
  heartbeat age · part 2 one line per owning user: role, access, last login, open sessions, how long ago the
  newest session was seen (the user with a session seen minutes ago is the one using the site and the Terminal)
  · part 3 the pending trade.
- **Tested** on a seeded database (three rows, one session, the trade present and absent); file byte-identical
  after; the doubled paste parses and only prints twice.
- **What it hides / prints:** no name, no email, no phone, no password; logins by their last 4 digits; account
  names as stored. Traceback lines are cut to their last; lines at 400 characters.

## T2 READ BACK: THE LIVE V18 ACCOUNT REPORTS UNDER A SECOND USER THE OWNER'S LOGIN CANNOT SEE · HIS DECISION ASKED · A NOTE FOR THE TERMINAL (00:35 UTC, 16 Dec)

**His paste of T2 (box clock 00:34:00 UTC 16 Dec):**

| row | user | login | name | status | heartbeat | trades |
|---|---|---|---|---|---|---|
| 3 | 4 | …4417 | `V7-6 Agent` | active | 0 min, online | 190 |
| 4 | 4 | …1228 | `V18-AI` | active | 91 days, offline | 53 |
| 5 | 14 | …1228 | `copy` | active | 0 min, online | 183 |

| user | role | access | created | last login | open sessions | newest session seen |
|---|---|---|---|---|---|---|
| 4 | superadmin | standard | 2026-07-28 | 6 days | 18 | 4 days |
| 14 | user | full | 2026-09-15 | 91 days | 1 | 77 days |

`trades.id 130`: account 4, user 4, ticket 1868995872, ETH BUY, pending, opened 2026-08-19 11:03, no signal link.

- **Read:** since 15 Sep the V18 reporter has reported under user 14 — a user created that day, last logged in 91
  days ago. Its heartbeat and 183 trades are on that user's row 5. User 4, the superadmin who owns V7's row and
  the old V18 row, sees V7 online and V18 silent. The Terminal's page (`••••4417` up, `••••1228 OFFLINE`,
  "PARTIAL") is exactly user 4's two rows and cannot be user 14's view (one row, online) — so the Terminal acts
  as user 4. Two witnesses: his Readiness paste and this one.
- **Not reliable in this paste, named:** "newest session seen" — `deps.py` sets `last_seen_at` on each request,
  but whether a read-only request commits it I have NOT checked. It is not used for the conclusion above.
- **NOT KNOWN:** why user 14 was made and the reporter pointed at its key on 15 Sep (the name `copy` suggests a
  copier test; that is a guess and is labelled one). What else is stored under user 14 (36 columns in the models
  point at a user) was not read.
- **Three ways, his decision (nothing is run):**
  1. **Give the V18 reporter a key of user 4** (Windows: one setting of service `BrotherBotReporterV18`, then a
     restart). Row 4 comes alive, V18 shows online to him and the Terminal, new trades land under user 4. No row
     is moved; undone by putting the old key back. Costs, said plainly: V18's trades from 15 Sep to about a week
     ago stay under user 14 (kept, but not on his pages — the reporter re-sends only `BB_HISTORY_DAYS` = 7 days);
     the restart also loads reporter 1.13.0 into that service, which still runs 1.12.1 in memory; row 5 then goes
     silent and should be set inactive. **My recommendation.**
  2. **Only set row 4 inactive.** The OFFLINE marker may go (if the Terminal reads `status`), and V18 stays
     invisible to him. It tidies the display and leaves the fault. Not recommended.
  3. **Move user 14's row and trades to user 4.** One user, whole history — and a move of real rows across 36
     user-keyed columns, plus the key change of way 1 anyway. Not during the freeze; not recommended.
- **Row 4 is unchanged. `trades.id 130` is unchanged.**

### THE NOTE FOR THE TERMINAL WINDOW (`notes/terminal_16dec_a.txt` in the scratchpad, word for word)

```
FROM THE PLATFORM WINDOW - 16 Dec 2026 (00:35 UTC). About "Account heartbeat PARTIAL - ....1228 OFFLINE" on your Readiness page.

1. Your reading is correct, not a display fault. /api/v1/accounts returns only the rows of the logged-in platform user.
   The platform user your requests act as holds two rows: ....4417 (online) and ....1228 (no heartbeat since 2026-09-15 21:42 UTC).
2. The V18 account itself IS reporting (heartbeat 0 min at 00:34 UTC, 16 Dec) - under a DIFFERENT platform user, created 15 Sep.
   Your session cannot see that row, so for you V18 has no live account. Witnessed on the box 16 Dec 00:23 and 00:34 UTC.
3. Nothing is changed on the platform yet. Which user should own the V18 account is Shyam's decision.
4. Please keep showing OFFLINE as you do. Do not hide the row and do not infer V18 is healthy from anything else.
5. Each row carries "status" (active | inactive | error). If a row is later set to inactive, it means "taken out of use by its owner", not "offline".

Nothing asked of you.
```

## HIS WORD ON THE KEY MOVE · W24 READ · THE KEY MOVE WITHDRAWN BY ME · T3 RUN: ROW 4 IS INACTIVE · THE NOTE FOR THE TERMINAL (00:58 UTC, 16 Dec)

- **His word, 00:44 UTC:** "Move v18 reporter key set then marge and make handsoff sir" (way 1 of the section above).
- **Two things I owed him before that word and gave only after it (00:47 UTC):** (1) the reporter re-sends
  `BB_HISTORY_DAYS` = 7 days of deals, so under a user-4 key about a week of V18 tickets would have sat on rows 4
  AND 5 again; (2) **my "NOT KNOWN why the 20 doubled tickets are gone" was knowable from this repository:**
  OPEN_ITEMS, 3 Dec 14:00 — batch `account-twins-20261203T124702Z-118b56`, 20 rows archived, backup
  `backups/pre-twins-20261203-1329.sql.gz`, "which row should exist stays open". The same file already said
  "Reporter of 52901228 (user 14)". I called row 4 a dead duplicate without reading the repository's own records.

### BLOCK W24 — Windows VPS, READ-ONLY. Given 00:47 UTC; PASTED BACK.

```
$m={ param($x) ((("$x" -creplace 'bb_[A-Za-z0-9_\-]{6,}','bb_***') -replace '(KEY|SECRET|TOKEN|PASSWORD|PWD)(\s*[=:]\s*)\S+','$1$2***') -replace '(-\w*(pass|pwd|key|token|secret)\w*)\s+\S+','$1 ***') }; "== W24: the two reporter services, their settings by NAME, and whether they hold the same key (READ-ONLY; no key is printed) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $k=@{}; foreach($svc in 'BrotherBotReporter','BrotherBotReporterV18'){ $r='HKLM:\SYSTEM\CurrentControlSet\Services\'+$svc+'\Parameters'; $q=Get-ItemProperty $r -ErrorAction SilentlyContinue; '--- '+$svc+'   status '+(Get-Service $svc -ErrorAction SilentlyContinue).Status; if(-not $q){ '   its settings cannot be read (not an administrator window, or no such service)'; continue }; '   program: '+(& $m $q.Application); '   arguments: '+(& $m $q.AppParameters); '   folder: '+$q.AppDirectory+'   log: '+$q.AppStderr; $e=@($q.AppEnvironmentExtra | Where-Object { $_ }); '   settings lines: '+$e.Count; foreach($l in $e){ $s=''+$l; $n=$s.Split('=')[0]; if($n -eq 'BB_API_KEY'){ $v=$s.Substring($n.Length+1); $k[$svc]=$v; '   BB_API_KEY=(hidden)   length '+$v.Length+'   starts with bb_: '+$v.StartsWith('bb_') } else { '   '+(& $m $s) } }; if(-not $k.ContainsKey($svc)){ '   NO BB_API_KEY line in the settings of this service' }; foreach($f in @(([regex]::Matches(''+$q.Application+' '+$q.AppParameters,'[A-Za-z]:\\[^"\s]+\.(bat|cmd|ps1)') | ForEach-Object { $_.Value }))){ if(Test-Path $f){ '   launcher file '+$f+' (first 25 lines, values hidden):'; Get-Content $f -TotalCount 25 | ForEach-Object { '     | '+(& $m $_) } } }; if($q.AppStderr -and (Test-Path $q.AppStderr)){ '   last 4 log lines:'; Get-Content $q.AppStderr -Tail 4 | ForEach-Object { $x=(& $m $_); '     | '+$x.Substring(0,[Math]::Min(200,$x.Length)) } } }; if($k.Count -eq 2){ 'the two services hold the SAME key: '+($k['BrotherBotReporter'] -ceq $k['BrotherBotReporterV18']) } else { 'keys found in the service settings: '+$k.Count+' of 2, so they cannot be compared here' }; 'python processes:'; Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' } | ForEach-Object { '   pid '+$_.ProcessId+'  started '+$_.CreationDate.ToUniversalTime().ToString('yyyy-MM-dd HH:mm')+' UTC  '+(& $m $_.CommandLine) }; "== W24 done ==";
```

- **Tested** in a stand-in PowerShell: different keys; the same key; no key line with a launcher file (that branch
  with a test-only path pattern); settings unreadable. Planted keys and passwords were printed 0 times in every
  case. The doubled paste prints twice. The block holds no Set-, Restart-, Remove- or Copy- command.
- **His paste (Windows clock 00:53:25 UTC):** both services `Running`, program Python 3.11, arguments
  `C:\brotherbot\mt5_reporter.py`. `BrotherBotReporter`: 6 settings lines (URL, key hidden length 46, the IC
  Markets EU terminal, `BB_PUSH_CANDLES=1`, 7 timeframes, 31 symbols ending `UST10Y_H7`), log `service_err.log`.
  `BrotherBotReporterV18`: 5 lines (URL, key hidden length 46, `BB_MT5_PATH=C:\MT5_v18\terminal64.exe`,
  `BB_PUSH_CANDLES=0`, `BB_EXECUTOR_HEALTH_URL=http://127.0.0.1:8080/health`), log `service_err_v18.log`,
  `account heartbeat ok (62 ms)`, offset +2h agreed by 5 names. **`the two services hold the SAME key: False`.**
  Python processes: 4232 and 4036 (`sniper_executor.py`, since 18 Oct), 3228 (uvicorn `src.main:app` on 8080,
  since 20 Oct), 2052 (reporter, 21 Nov), 7500 (reporter, 15 Dec 23:01).

### THE KEY MOVE WITHDRAWN (00:55 UTC), BEFORE ANYTHING WAS CHANGED

Read in the code after his word — it should have been read before the recommendation:

- `api_v1.vps_heartbeat` keeps **ONE `VPSStatus` row PER USER** (`mt5_running`, `internet_ok`, versions, last
  order). `kill_switch.record_health` and `identity_journal.record` are keyed by user too.
- `engineering`'s reporter check judges each user's row. It is the check that saw 52834417 lose its broker on
  8 Dec (`mt5_running=true`, `internet_ok=false`); its own comment names "user 14 MT5 NOT RUNNING".
- One user's key on both reporters = two terminals overwriting one row every minute. V18's `internet_ok=true`
  would cover V7's `false` half the time. The identity journal's own comment calls this "two writers, one row".
- **So the two users are the two reporters' identities, by design.** Row 4 is the registration V18 had before it
  got its own user; it can never receive a heartbeat while that design stands. The honest fix for row 4 is the
  small one: `inactive`. `api_v1.py:398` sets `acc.status = hb.status`, so a heartbeat would revive it by itself.

### BLOCK T3 — Linux box. CHANGES ONE COLUMN OF ONE ROW and writes one audit row. Given 00:55 UTC on his word "solve this sir mt5_accounts id 4"; RUN by him 00:56:49 UTC.

```
cd /srv/brotherbot && echo "== T3: set mt5_accounts row 4 to inactive (CHANGES ONE COLUMN OF ONE ROW and writes one audit row; restarts nothing, deletes nothing) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; docker compose exec -T app python -c $'import datetime as dt\nfrom app.database import SessionLocal\nfrom app.models.trading import CopierLink, MT5Account\nfrom app.models.user import AuditLog\nfrom app.services.audit import audit\ndb = SessionLocal()\nnow = dt.datetime.now(dt.timezone.utc)\ndef age(a):\n    ts = a.last_heartbeat_at\n    if ts is None:\n        return None\n    if ts.tzinfo is None:\n        ts = ts.replace(tzinfo=dt.timezone.utc)\n    return (now - ts).total_seconds() / 60\ndef line(tag, a):\n    g = age(a)\n    print(tag, "row", a.id, " user", a.user_id, " login ..." + str(a.login)[-4:], " name", repr(a.account_name), " status", a.status, " online", a.is_online, " heartbeat", ("never" if g is None else str(int(g)) + " min"))\na = db.get(MT5Account, 4)\nb = db.get(MT5Account, 5)\nstop = ""\nif a is None or b is None:\n    stop = "row 4 or row 5 does not exist"\nelse:\n    line("before:", a)\n    line("before:", b)\n    links = db.query(CopierLink).filter((CopierLink.master_account_id == 4) | (CopierLink.slave_account_id == 4)).count()\n    ga, gb = age(a), age(b)\n    if str(a.login) != "52901228" or str(b.login) != "52901228":\n        stop = "row 4 and row 5 do not both carry login 52901228"\n    elif a.user_id != 4 or b.user_id == 4:\n        stop = "the owners are not as read at 00:34 UTC (row 4 user 4, row 5 another user)"\n    elif a.status != "active":\n        stop = "row 4 is already " + str(a.status)\n    elif ga is not None and ga < 43200:\n        stop = "row 4 had a heartbeat in the last 30 days, so it is not a dead row"\n    elif gb is None or gb > 5:\n        stop = "row 5 is not reporting now, so this is not the moment to retire row 4"\n    elif links:\n        stop = "row 4 holds " + str(links) + " copier link(s)"\nif stop:\n    print("STOP:", stop + ". NOTHING CHANGED.")\nelse:\n    a.status = "inactive"\n    audit(db, "mt5_connect", "deactivate account #4 " + str(a.broker) + "/" + str(a.login) + " (" + str(a.account_name) + ") - block T3: no heartbeat since 15 Sep 2026, the V18 reporter reports to row 5; the row and its trades are kept", user_id=4, actor="owner word 16 Dec, block T3", commit=False)\n    db.commit()\n    db.expire_all()\n    line("after: ", db.get(MT5Account, 4))\n    line("after: ", db.get(MT5Account, 5))\n    r = db.query(AuditLog).order_by(AuditLog.id.desc()).first()\n    print("audit row", r.id, " actor", repr(r.actor), " action", r.action, " detail:", r.detail[:150])\n    print("CHANGED: one column of one row (mt5_accounts id 4 status active -> inactive) and one audit row. To undo: the Activate button of that account on the /mt5 page.")' < /dev/null 2>&1 | grep -v '^Traceback\|^  File \|^    ' | cut -c1-400 ; echo "== T3 done =="
```

- **Tested** on seeded rows: the good case (row 4 inactive, one audit row, trades untouched) and eight refusals —
  already inactive; row 4 heartbeat two days old; row 5 silent three hours; a copier link on row 4; another
  owner; another login; row 5 missing; the doubled paste's second run — each `STOP … NOTHING CHANGED`, checked in
  the database. The undo it names (the Activate button, `dash/mt5.html`) was read in the template.
- **His paste (box clock 00:56:49 UTC):** before — row 4 `status active online False heartbeat 131234 min`, row 5
  `active online True 0 min`; after — row 4 **`status inactive`**, row 5 unchanged; `audit row 532 actor 'owner
  word 16 Dec, block T3' action mt5_connect`; `CHANGED: one column of one row`. **DONE AND WITNESSED.**
- **Not solved by it, said to him:** his login and the Terminal still cannot see V18's live row (user 14's). That
  needs an owner-wide read of account rows — a platform build, NOT built, his word, after the freeze.
  `trades.id 130` (ETH BUY pending since 19 Aug on row 4) is unchanged.

### THE NOTE FOR THE TERMINAL WINDOW (`notes/terminal_16dec_b.txt` in the scratchpad, word for word; it replaces the 00:35 UTC note)

```
FROM THE PLATFORM WINDOW - 16 Dec 2026 (00:58 UTC). About "Account heartbeat PARTIAL - ....1228 OFFLINE". Replaces my note of 00:35 UTC.

1. CHANGED on the platform at 00:56 UTC, 16 Dec: the row ....1228 "V18-AI" that /api/v1/accounts returns to you now has status "inactive" (audited). It has had no heartbeat since 2026-09-15 21:42 UTC and will not get one. Its balance and equity are of that date.
2. ASK: read "status" on each row. inactive = taken out of use by its owner. Please do not count an inactive row as an expected heartbeat and do not show it as OFFLINE: show it as inactive / out of use, or leave it out of the heartbeat gate. "online" stays false for it. If a heartbeat ever arrives for that row, the platform sets its status from the heartbeat by itself.
3. FYI: V18's LIVE account row (same login, heartbeat 0 min at 00:56 UTC) belongs to another platform user - one user per reporter, by design, because the server-status row is per user. /api/v1/accounts returns only your user's rows, so it cannot show you that row. From this route V18's account heartbeat is NOT AVAILABLE to you: please say NOT AVAILABLE, not OK and not OFFLINE. An owner-wide read is not built; Shyam decides.
4. No route changed, no field added. Platform is still 5.282.

Still true from my note of 15 Dec 23:59 UTC: no model key is stored on the box (0 rows), so terminal_evidence.read = true has not been witnessed there.
```

## AFTER THE MERGE (`b0c62ab`, 01:17:17 UTC 16 Dec) · THE TERMINAL'S NOTE OF 16 DEC · Y1 PASTED BACK AND READ (01:36 UTC, 16 Dec)

- **Pull request 203 merged on his word** ("then marge and make handsoff"), both `test` checks success on head
  `98391de` first; merge `b0c62ab`. Documents only. His question after it: "So no need any update platform
  command? i sent terminal massage" — answered: none needed; the box stays on `206f231` / 5.282. **He sent the
  00:58 UTC note to the Terminal.**
- **FROM THE TERMINAL WINDOW, 16 Dec (his paste, as written, shortened only in layout):** Terminal 2.36.0 is
  merged (head `1760c40`), on the box only when Shyam says so. (1) note_price: its own small line under US10Y,
  no arrow, no trend. (2) US10Y own_bars NONE: the why is printed; UST10Y is never folded into US10Y. (3) Ask AI
  prints the `terminal_evidence` answer as it comes; text kept at 12,000 chars or less, `as_of` carries a zone.
  (4) No polling added; ONE new request, `/api/v1/macro/yield-history?symbol=US10Y&days=90`, at most once in 6
  hours (30 min after a failed read), only when a report or an Ask AI question is read. (5) Yield history is
  display only; v18 does not read it. (6) Accounts: `status` is read on each row; inactive = "INACTIVE - out of
  use", left out of the heartbeat count, never OFFLINE; a v18 account that is inactive reads NOT AVAILABLE; an
  account in use without a heartbeat stays OFFLINE. "Nothing asked of you." Its full text
  (DESKTOPINTERFACE `docs/MESSAGE_TO_PLATFORM_2026-12-16.md`) I have NOT READ.
- **Y1 given again on his word** ("give Y1 command again sir"), the text of 22:01 UTC 15 Dec unchanged (compared
  byte for byte with the block recorded above).

**His Y1 paste (uptime line 02:34:11 box local = 01:34 UTC 16 Dec; head `206f231`, app 5.282), read:**

| part | what the box printed | reading |
|---|---|---|
| 1 | DXY, GOLD, VIX newest 1m bar 01:32 UTC, age 2 min; 29 / 29 / 28 bars in 30 min | the three arrive |
| 2 | disk 193G, **100G used, 93G free (52%)**; `backups` 28G; 14 nightly dumps 0.98 GB (2 Dec) → 1.25 GB (15 Dec); docker: images 27.13 GB (5.5 reclaimable), build cache 14.37 GB (11.94 reclaimable), volumes 21.39 GB | the 14 listed dumps sum 15.9 GB, so about 12 GB of `backups` is other files, not listed by the block |
| 3 | database 10 GB; largest: `sh_candidates` 2292 MB, `sh_bars` 2272 MB, `metal_telemetry` 1590 MB, `candles` 1084 MB, `ch_candidates` 962 MB, `lane_observations` 703 MB, `webhook_logs` 365 MB; rows of the last 7 days: sh_bars 999,632 · webhook_logs 201,583 · metal_telemetry 160,710 · sh_candidates 88,432 · lane_observations 69,876 · ch_candles 57,727 · ch_candidates 28,826 · market_snapshots 139; oldest rows kept: webhook_logs 31 Jul, lane_observations 14 Aug, metal_telemetry 7 Oct | nothing has ever been trimmed |
| 4 | certificate ends 21 Feb 2027 (Let's Encrypt); `certbot.timer` last ran 39 min before, next in 17 h; crontab: two `*/5` lines and one nightly `22 23` with `BACKUP_KEEP=14` | a renewal timer runs; that a renewal RELOADS the web server is NOT SEEN |
| 5 | up 58 days; load 3.65 / 3.42 / 2.93 (core count not read); memory 11,960 MB, 7,115 available; app 979 MiB, **sweeper 836 MiB of its 3 GiB** 1 h 45 min after its restart; all six platform containers `restarts=0`; **`log=json-file map[]` on all six**; log file sizes NOT READABLE without root | no container log has a size limit |

**The arithmetic, with its weakness named.** Bytes per row = table size / the planner's row ESTIMATE; the 7-day
row counts are exact.

| table | bytes/row (est.) | GB/week | GB/year |
|---|---|---|---|
| metal_telemetry | 5,153 | 0.77 | 40.1 |
| sh_candidates | 3,626 | 0.30 | 15.5 |
| sh_bars | 237 | 0.22 | 11.5 |
| ch_candidates | 3,974 | 0.11 | 5.5 |
| lane_observations | 1,605 | 0.10 | 5.4 |
| webhook_logs | 334 | 0.06 | 3.3 |
| ch_candles | 291 | 0.02 | 0.8 |
| **sum of the seven** | | **1.58** | **82** |

- `metal_telemetry` shows 50% of its estimated rows in the last 7 days: either its rate has risen sharply or the
  estimate is stale. Without it the sum is 0.81 GB/week. Second witness, independent: the nightly dump grew 0.27
  GB in 13 days compressed; at the present 8:1 (10 GB → 1.25 GB) that is about 1.2 GB/week of database. `candles`
  growth was not measured by Y1.
- The 14 kept dumps grow together: 14 × 0.021 GB = 0.29 GB/day. Database 0.11 to 0.23 GB/day. Together about 0.4
  to 0.5 GB/day against 93 GB free: **the disk is full in roughly six to eight months (June to August 2027) on a
  straight line.** A straight line is my assumption; a rising rate brings it nearer. **The system does not reach
  one year as it stands.**
- **Three findings for the one-year goal, in order:** (1) nothing is ever trimmed and the dumps multiply the
  growth by their count; (2) no container log has a size limit, size unknown; (3) about 17 GB of docker build
  cache and old images is reclaimable — box-wide, and this box also runs containers that are not SignalMesh's
  (`taksunuspa`, `lokaldowoz`, `balispa`), so a prune is not this project's alone to run.
- **Fine as read:** candles arrive; a nightly backup runs and keeps 14; the certificate renews by timer; memory
  has room; no container has restarted by itself.
- **NOT KNOWN:** whether any copy of the backups leaves this disk; container log sizes; whether `lane_observations`
  (the evidence memory — never to be trimmed, V7 plan) is read whole by any page; the sweeper's memory slope
  (one sample).
- **Nothing was changed.** Every fix here deletes rows, restarts containers or touches the whole box: each needs
  his word, one at a time. His earlier word stands as the direction, not as a line: "Make system stable data
  automatic server clean old data so can system run along."


## Y2 PASTED BACK AND READ · MY Y1 LINE ON `metal_telemetry` CORRECTED · 5.283 BUILT, NOT MERGED, NOT DEPLOYED (10:52 UTC, 16 Dec)

**His word (10:4x UTC 16 Dec), to my question "which fix first: a retention plan per table, or the container log
limit?": "do best sir".**

### CORRECTION OF MY OWN Y1 RECORD (the table above, line "metal_telemetry | 5,153 | 0.77 | 40.1")

That line is WRONG and the "sum of the seven 1.58 GB/week, 82 GB/year" with it. I read the code only after writing
it: `metal_analysis.RETENTION_DAYS = 14` prunes `metal_telemetry` per symbol on every ingest, so "50% of its rows
in the last 7 days" is a 14-day window, not a rising rate. Y2 witnessed it (about 21 to 22.5 thousand rows per
symbol, oldest 2 Dec). **The table does not grow.** Law broken, again: read the code before computing from a row
estimate. Rules that already exist in code, read 16 Dec: `metal_telemetry` 14 days; `candles` 1m 90 days
(sweeper); `sh_bars` 5m 400 days (decision of 5 Nov); `ch_candles` 5m 60 days, 15m 180 days. **No rule:**
`sh_candidates`, `ch_candidates`, `lane_observations` (evidence memory: never a candidate), `webhook_logs`.

### BLOCK Y2 — Linux box, READ-ONLY. Given 10:4x UTC on "do best sir"; pasted back 10:46:32 UTC (box clock).

Tested before it was given: `bash -n`; stand-ins for docker/git plus a local Postgres with seeded rows in the
pruned tables and with empty tables; `LAST.json` present and missing (the first version leaked a shell error line
when it was missing: fixed and retested); a doubled paste parses and prints twice. Same read-only wrapper `P` as
Y1. Word for word:

```
cd /srv/brotherbot && echo "== Y2: the backups, the logs and the clean-up rules that already exist (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)  app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=120000" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "-- 1. the nightly backup: its own status file, the off-server copy, and what else lies in backups --" ; echo "LAST.json: $( { { tr -d '\n' < backups/nightly/LAST.json ; } 2>/dev/null || echo NOT READABLE ; } | cut -c1-420)" ; if [ -f backups/offsite.env ] ; then echo "backups/offsite.env: EXISTS (not opened)" ; else echo "backups/offsite.env: does not exist" ; fi ; find backups -type f ! -name 'brotherbot-*.dump' -printf '%s %TY-%Tm-%Td %p\n' 2>/dev/null | sort -rn | awk '{ n++ ; t += $1 ; if (n <= 20) printf "  %7.2f GB  %s  %s\n", $1/1073741824, $2, $3 } END { printf "  files other than nightly dumps: %d, together %.2f GB (the 20 largest are listed)\n", n, t/1073741824 }' ; echo "-- 2. log bytes each container wrote in the last 24 hours --" ; for s in app sweeper db redis stockhunter cryptohunter ; do echo "  $s  $(docker compose logs --since 24h --no-log-prefix "$s" 2>/dev/null < /dev/null | wc -c) bytes" ; done ; echo "-- 3. the clean-up rules that exist: what each table holds now --" ; P -c "select symbol, count(*) as rows_kept, to_char(min(received_at) at time zone 'UTC','YYYY-MM-DD') as oldest, to_char(max(received_at) at time zone 'UTC','MM-DD HH24:MI') as newest_utc from metal_telemetry group by symbol order by 2 desc limit 12" ; P -c "select 'sh_bars 5m (rule: 400 days)' as series, count(*) as rows_now, to_char(min(ts) at time zone 'UTC','YYYY-MM-DD') as oldest, (now()::date - min(ts)::date) as days_held from sh_bars where tf = '5m' union all select 'ch_candles 5m (rule: 60 days)' as series, count(*) as rows_now, to_char(min(open_time) at time zone 'UTC','YYYY-MM-DD') as oldest, (now()::date - min(open_time)::date) as days_held from ch_candles where tf = '5m' union all select 'ch_candles 15m (rule: 180 days)' as series, count(*) as rows_now, to_char(min(open_time) at time zone 'UTC','YYYY-MM-DD') as oldest, (now()::date - min(open_time)::date) as days_held from ch_candles where tf = '15m' union all select 'candles 1m (rule: 90 days)' as series, count(*) as rows_now, to_char(min(ts) at time zone 'UTC','YYYY-MM-DD') as oldest, (now()::date - min(ts)::date) as days_held from candles where tf = '1m' union all select 'sh_candidates (no rule)' as series, count(*) as rows_now, to_char(min(created_at) at time zone 'UTC','YYYY-MM-DD') as oldest, (now()::date - min(created_at)::date) as days_held from sh_candidates where true union all select 'ch_candidates (no rule)' as series, count(*) as rows_now, to_char(min(created_at) at time zone 'UTC','YYYY-MM-DD') as oldest, (now()::date - min(created_at)::date) as days_held from ch_candidates where true union all select 'webhook_logs (no rule)' as series, count(*) as rows_now, to_char(min(created_at) at time zone 'UTC','YYYY-MM-DD') as oldest, (now()::date - min(created_at)::date) as days_held from webhook_logs where true" ; echo "-- 4. the machine --" ; echo "cpu cores: $(nproc)" ; docker stats --no-stream --format '  {{.Name}}  mem {{.MemUsage}}' brotherbot-sweeper-1 brotherbot-app-1 < /dev/null ; docker inspect -f '  {{.Name}}  started={{.State.StartedAt}}' brotherbot-sweeper-1 < /dev/null ; echo "  dangling images: $(docker images -f dangling=true -q < /dev/null | wc -l)" ; echo "== Y2 done =="
```

### Y2 READ BACK (figures from his paste)

| what | read |
|---|---|
| nightly backup receipt `backups/nightly/LAST.json` | ok true; `brotherbot-20261215-2222.dump`, 1,337,656,054 bytes; keep 14; **`"offsite": "NOT CONFIGURED — this backup exists only on the server it backs up"`** |
| `backups/offsite.env` | does not exist |
| other files in `backups/` | 59, together 10.55 GB: hand-made `pre-*` backups of 20 Nov to 3 Dec, 0.7 to 0.99 GB each, among them `pre-twins-20261203-1329.sql.gz`. **These are undo material for changes already made.** |
| container logs, last 24 h (the app container is about 11 h old) | **app 32,692,019 bytes**; sweeper 184,154; db 109,562; redis 0; stockhunter 0; cryptohunter 0 |
| `metal_telemetry` | about 21 to 22.5 thousand rows per symbol, oldest 2 Dec: the 14-day rule works |
| `candles` 1m | 2,375,535 rows, 90 days: rule works |
| `sh_bars` 5m | 8,449,236 rows, 85 days (rule 400: still filling) |
| `ch_candles` | 5m 386,539 rows, 58 days (rule 60); 15m 143,224 rows, 59 days (rule 180: still filling) |
| no rule | `sh_candidates` 679,163 since 20 Oct; `ch_candidates` 259,458 since 21 Oct; `webhook_logs` 1,272,690 since 31 Jul |
| machine | 6 cores; app 1.058 GiB; **sweeper 1.083 GiB of its 3 GiB cap about 11 h after its restart** (Y1: 836 MiB at 1 h 45 m); dangling images 0 |

### THE YEAR, RECOMPUTED (my arithmetic; straight lines; each figure is an estimate from two reads a day apart at most)

- Database: about 40 GB a year — `sh_candidates` about 16, `sh_bars` about 8.8 until it reaches day 400,
  `ch_candidates` about 5.8, `lane_observations` about 5.4, `webhook_logs` about 3.2. About 0.8 GB a week.
- Dumps compress about 8 to 1: one dump is about 6.2 GB in a year. 14 kept is about 87 GB; 7 kept about 44 GB.
- App log about 70 MB a day: about 26 GB in a year with no limit.
- **As it stands: about 237 GB wanted on a 193 GB disk — full around month eight.** With 7 dumps kept, the log
  limit and the build cache cleared: about 146 GB — it fits. **Keeping 14 dumps does not fit the year.**
- **The larger finding is not the disk: NO COPY OF ANY BACKUP LEAVES THIS SERVER.** The receipt says so itself.
  The mechanism exists (`scripts/offsite_pull.ps1` on the Windows VPS through `scripts/offsite_door.py`; audit item
  DB-12; runbook block K in `docs/RUNBOOK_USER_APPROVAL_5223.md`) and was never installed. Keeping fewer dumps on
  the disk before a copy exists elsewhere would make that worse, not better.
- Sweeper memory: two samples only (836 MiB at 1.75 h, 1,109 MiB at about 11 h: about 30 MiB an hour if it is a
  line, the 3 GiB cap in under three days more). The cap plus `restart: unless-stopped` is the designed
  containment (5.236/5.237). A third sample decides whether it is a line or a plateau. NOT KNOWN which.

### THE PLAN (mine; nothing below is run; each step waits for his word; no evidence row is deleted by any of it)

1. **5.283 — a size limit on the app's and the sweeper's log. BUILT in this commit, not merged, not deployed.**
2. Install the off-server copy of the nightly backup (DB-12, block K): a key on the Windows VPS, one restricted
   line on the Linux box, a first run by hand, a scheduled task. His word; it touches both boxes.
3. Only after 2 is witnessed (`backups/nightly/OFFSITE.json` written): `BACKUP_KEEP` 14 → 7 in the crontab line.
4. Clear docker's build cache (about 12 GB reclaimable; cache only, no image a container runs; the box is shared).
5. The 59 hand-made `pre-*` files (10.55 GB): listed for him, removed only by name on his word — undo material.
6. A keeping rule for `sh_candidates`, `ch_candidates`, `webhook_logs`: his decision per table, not proposed here.

### 5.283, WHAT WAS BUILT AND HOW IT WAS CHECKED

`docker-compose.yml`: one shared block `x-bounded-logs` (`json-file`, `max-size: "100m"`, `max-file: "10"`) on `app`
and `sweeper` only — the two containers an update recreates anyway; `db` (0.1 MB a day), `redis` and the hunters
(0 bytes) are left alone so that nothing is recreated that an update would not recreate. At most 1 GB per
container, about two weeks of the app's lines at today's rate. `tests/test_log_limit_5283.py` (5 tests) holds the
limit, its size window, and the list of exactly two services. Version, CHANGELOG heading and the version-marker
test moved to 5.283 together. **Not checked here and NOT KNOWN until the box says it:** that the box's docker
applies the limit — the update block will print `docker inspect -f '{{.HostConfig.LogConfig}}'` of both
containers after the recreate.

### CHECKS ON 5.283 (11:00 UTC, 16 Dec)

Full suite, one process, `.env` and `test_brotherbot.db` removed first: **3046 passed, 50 skipped** in 7 min 28 s
(3041 before, plus the 5 new tests).

### BLOCK D12 — Linux box. RESTARTS app and sweeper. PREPARED 10:53 UTC, NOT GIVEN: it is given only after his "merge".

The D11 block with the versions moved, plus two things: `docker compose config -q` before any build (a compose file
the box's docker refuses stops the block before anything is built), and after the recreate one line that prints
the log setting docker itself holds for both containers. **Correct output:** `app 5.283  sweeper 5.283`, and
`log limit  app {json-file map[max-file:10 max-size:100m]}   sweeper {json-file map[max-file:10 max-size:100m]}`,
Traceback lines `0  0`, last line `== D12 done ==`. If the log limit line reads `map[]` the limit was NOT applied
and that is a finding to paste back, not a pass. Tested against the stand-ins (`fake9/`): 5.282 → 5.283; run again
at 5.283; wrong branch (stops before reading anything); box at 5.281 (stops, nothing built); pull brings no 5.283
(stops, nothing built); compose file refused (stops, nothing built); docker reports no limit (prints `map[]`,
visibly); doubled paste (runs twice, second time rebuilds the same version). The stand-in cannot say whether the
box's docker accepts the setting: only the box can. It saves the outgoing app log to
`$HOME/applog-before-5.283.log` as every update block has. Word for word:

```
cd /srv/brotherbot && echo "== D12: update the box to 5.283 (RESTARTS app and sweeper) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running $v   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.282" ] || [ "$v" = "5.283" ] ; } && f="$HOME/applog-before-5.283.log" && { [ "$v" = "5.283" ] || docker compose logs -t --no-log-prefix app > "$f" 2>&1 < /dev/null ; } && echo "app log of 5.282 kept: $( { wc -l < "$f" ; } 2>/dev/null) lines in $f   Traceback lines: $(grep -cF "Traceback" "$f" 2>/dev/null)" && git pull --ff-only && grep -q 'VERSION = "5.283"' app/version.py && docker compose config -q < /dev/null && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 60 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "log limit  app $(docker inspect -f '{{.HostConfig.LogConfig}}' "$(docker compose ps -q app < /dev/null)" 2>&1)   sweeper $(docker inspect -f '{{.HostConfig.LogConfig}}' "$(docker compose ps -q sweeper < /dev/null)" 2>&1)" ; echo "-- the two agent files this box now serves (sha256) --" ; docker compose exec -T app python -c "import httpx; [print(' ', n, httpx.get('http://127.0.0.1:8000/downloads/' + n + '.sha256', timeout=30).text.strip()) for n in ('mt5-reporter.py', 'mt5-compare.py')]" < /dev/null ; echo "Traceback lines since the restart: app $(docker compose logs --since 5m app 2>&1 < /dev/null | grep -cF Traceback)  sweeper $(docker compose logs --since 5m sweeper 2>&1 < /dev/null | grep -cF Traceback)" ; echo "== D12 done ==" ; } || echo "== D12 STOPPED: a check or a step above failed; nothing after it ran =="
```

## 5.283 MERGED AND ON THE BOX: D12 PASTED BACK (11:19 UTC, 16 Dec)

- **His word 11:0x UTC: "Merge 5.283".** Checks on `851e7f2`: both `test` success (read 11:08:04 UTC). Pull request
  204 merged 11:08:14 UTC, merge commit `5724efd`. Block D12 given 11:1x UTC (text above, unchanged). The live
  state it depends on was his Y2 paste of 10:46:32 UTC (branch, 5.282, `206f231`); the block reads all three again
  itself.
- **His D12 paste (he pasted from the result line on; the block's clock line is NOT in the paste, so the run time
  is NOT SEEN — between 11:10 and 11:18 UTC by this window's clock):**

```
app 5.283  sweeper 5.283  head 5724efd
log limit  app {json-file map[max-file:10 max-size:100m]}   sweeper {json-file map[max-file:10 max-size:100m]}
-- the two agent files this box now serves (sha256) --
  mt5-reporter.py 0cbc25e14d0dd4f721c07ab87de66f5e5801e376ec7db270f8a2f7dfc40b0ed1
  mt5-compare.py e75195d9685d10c1243382fc2df1da9e39f1b50a08237389dc32005e63ee9781
Traceback lines since the restart: app 0  sweeper 0
== D12 done ==
```

- **Read:** both containers run 5.283 at `5724efd`; **docker itself holds the limit on both** (the point the
  stand-in could not prove); both agent hashes equal `sha256sum` of the two files in this repo at `5724efd` and
  equal the D11 paste (the agents did not change); no Traceback line in the first minutes.
- **NOT SEEN:** the kept-log line of the paste (lines and Traceback count of the 5.282 log); a rotation actually
  happening — the first is due when the app's log reaches 100 MB, about a day and a half at 70 MB a day.
- **His question: "any thing for terminal".** Nothing the Terminal must change: 5.283 touches no route or field.
  A note was written for it anyway (`notes/terminal_16dec_c.txt` in the scratchpad), word for word:

```
FROM THE PLATFORM WINDOW (S), 16 Dec 2026, 11:19 UTC.

Platform 5.283 is on the box (head 5724efd, app and sweeper both 5.283, seen in Shyam's paste).

1. What 5.283 is: a size limit on the app's and the sweeper's container log (json-file, 100 MB x 10 files). Nothing else. No route, field, payload, page or number changed. Your requests read exactly as under 5.282.
2. Why: the one-year goal. The app wrote about 70 MB of log a day with no limit.
3. For your side, to read yourself (I did NOT read it): whether the signalmesh-terminal container has a log size limit. Platform containers had none until today.
4. Heads-up, not done, only on Shyam's word: clearing docker's build cache on this box (cache only, no image a container runs). It is box-wide, so your next build would be a full one.
5. Still open on our side: acceptance point 1 of 5.282 (a real model reading terminal_evidence) waits for Shyam adding a model key in your Ask AI panel.

Nothing asked of you.
```

## THE OFF-SERVER BACKUP COPY IS INSTALLED (DB-12): BLOCKS K1 TO K7, ALL PASTED BACK (12:06 UTC, 16 Dec)

**His word (11:3x UTC 16 Dec): "Prepare backup copy"**, to "Shall I prepare the off-server backup copy next (it
touches both boxes)?". Each changing block below was run by him after reading what it changes.

**Read before any block:** `scripts/offsite_door.py`, `scripts/offsite_pull.ps1`, runbook 5223 section M (five
steps), and — late, after K2 — this file's own entry of 24 Nov ("THE BACKUP KEY'S TWO FACTS ARE WITNESSED"), which
already held the Windows box's address by two witnesses and said the bot side's prepare block K was "with Shyam".
**Three statements of mine today were answered by this repo's own records before I made them:** "never installed"
(the Windows half WAS prepared on 24 Nov 23:27 UTC: key, `known_hosts`, script); "password login NOT KNOWN" (L2 of
24 Nov read it as on); "I will keep the address out of the repo" (it has been in these records since November —
and `gh api repos/…` says this repository is PUBLIC; told to him as his decision).

| block | box | changes | pasted back (box clock, UTC) | what it established |
|---|---|---|---|---|
| K1 | Linux | nothing | 11:37:25 | branch `claude/quirky-davinci-8wvfxd`, `5724efd`, app 5.283; door file sha256 `d921c0f3…9e02ca` = this repo's; parses under `/usr/bin/python3` 3.12.3; user `shyam`, `~/.ssh` 700, **no `authorized_keys`**; host key `SHA256:YxQ3n9Zgx1lJiboa02PBEE/KRYLZuea9rEWR+KlJtPg` (unchanged since 24 Nov); `LAST.json` ok, `brotherbot-20261215-2222.dump` 1,337,656,054 bytes, on-disk sha256 equals; `app.signalmesh.dev` resolves to this box's own address; watcher AMBER "exists ONLY on the server it backs up" |
| K2 | Windows | nothing | 11:41:35 | PowerShell 5.1.26100, Administrator; OpenSSH 9.5p2 (ssh, ssh-keygen, ssh-keyscan); C: 75 GB free of 149; `C:\SignalMeshBackups` exists since 24 Nov 23:27 with `known_hosts`, `offsite_pull.ps1` (8,746 bytes), `signalmesh_backup`, `.pub`; inheritance off, Administrators + Administrator; one public address; no task; served script hash `e66599ae…1331f` equals the repo file. `ssh-keyscan` gave NO ANSWER — K3 showed the port is open, so that was the scan tool |
| K3 | Windows | nothing there; one refused login at the Linux box | 11:44:34 | the `.pub` line is one ed25519 key and the private file derives the same key; key file readable by SYSTEM, Administrators, Administrator; `known_hosts` holds our host key; script hash equals; port 22 opens; the call ends `Permission denied (publickey,password)` — the host key was accepted, the key was not yet known |
| K4 | Linux | **creates `/home/shyam/.ssh/authorized_keys`, one line** | 11:48:01 | "one line written", 600, 1 line naming the door, fingerprint `SHA256:1JvOj2aAF0lTFK4DsQ73j+KY/5kCSaPWiB24sAcObOM`; door by hand: `last` → LAST.json, `ls /` → REFUSED |
| K5 | Windows | **copies the dump into `C:\SignalMeshBackups`**; receipt on the Linux box | 11:52:07 and 11:58:04 (doubled paste) | `ls` → exit 2 REFUSED; `last` → ok; pull exit 0 in 353 s, "copied and verified … 1276 MB, sha256 df18caf0…0cb4", "held on VMI3230873, kept 1 of at most 3"; second run 9 s, receipt only. **`offsite_pull.ps1`'s first run on Windows PowerShell 5.1: it works** |
| K6 | Linux | nothing | 12:01:29 | receipt: same file, sha256 and bytes as LAST.json, dump still here; door log 11 lines, 3 refused, one `get … 1337656054 bytes · 334 s`; the Windows box's address in the door log equals the one its adapter printed (two witnesses of `from=`); **watcher `backup_freshness` GREEN 11:59 UTC: "verified here and held on VMI3230873 … (its sha256 matches; that dump is 14 h old)"** |
| K7 | Windows | **creates the scheduled task `SignalMesh off-server backup pull`**, runs it once | 12:04:46 | time zone W. Europe Standard Time; daily 00:10 local = 23:10 UTC today; runs as Administrator, logon type S4U (no password stored), run level Highest; test run 12:04:53 UTC result code 0, two new log lines ("copied and verified", "done … kept 1 of at most 3"); next run 2026-12-16 23:10 UTC |

**What stands now.** One line in `authorized_keys` of user `shyam`: `from="<the Windows box's address>",restrict,
command="/usr/bin/python3 /srv/brotherbot/scripts/offsite_door.py"` and the backup key — three words, no terminal,
no file transfer. One dump on the Windows box, proven by a sha256 computed there. One nightly task. The platform's
own watcher is the standing proof: GREEN only while a receipt names a dump this box still holds with that dump's
sha256, no older than 50 h. **Undo:** delete the task; delete `/home/shyam/.ssh/authorized_keys` (it did not exist
before today).

**NOT SEEN YET, and what it would take:**
- **A night.** The first scheduled run is 23:10 UTC tonight, about 40 minutes after the Linux backup ends
  (22:29:38 UTC last night). Tomorrow's read: the receipt names `brotherbot-20261216-2222.dump`, the watcher is
  GREEN, the Windows folder holds two dumps.
- **The Linux box's time zone.** The Windows task is on local time (00:10, W. Europe). The Linux crontab line is
  `22 23` and the dump is named `-2222` with a UTC finish of 22:29 — consistent with the same zone, NOT READ. If
  the two boxes change clocks on different dates, or one does not change, the task could run BEFORE the backup in
  summer and the copy would be a night behind. Tomorrow's block reads it.
- **Only after a night is witnessed, and on his word:** `BACKUP_KEEP` 14 → 7 in the crontab line.
- **That port forwarding is refused** for this key (`restrict` is documented to do it; my test returned before a
  channel opened).

**How the blocks were tested before they were given.** K1, K4, K6: on a stand-in box with a stand-in user `shyam`.
K4 and the pull script: **end to end through a real `sshd`** (OpenSSH 9.6) and the real door — allowed words
answered, the copy byte-identical, `ls`, no word, `cat authorized_keys`, `sftp` and a wrong `from=` all refused;
the given K4 differs from the tested text only in the address and the key (diffed). K2, K3, K5, K7: in a stand-in
PowerShell 7.4 with stand-ins for the Windows commands — **not under 5.1 and not against the real task commands;
his pastes are that test, and all four ran clean.** Faults found in testing and fixed before giving: K1 printed
nothing for a missing watcher row; K3's label said the private file is "never read" (ssh-keygen reads it to derive
the public half — now "never printed"); a first K7 design ran as SYSTEM, dropped because the key file's owner is
the Administrator account and Windows OpenSSH would likely refuse it under another user (my reading, not tested).

### BLOCK K1 — Linux, READ-ONLY

```
cd /srv/brotherbot && echo "== K1: before the off-server backup copy (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)  app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | tail -1)" ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=120000" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "-- 1 the door file --" ; D=scripts/offsite_door.py ; if [ -f "$D" ] ; then echo "$(stat -c '%A %U:%G %s bytes' "$D")  sha256 $(sha256sum "$D" | cut -c1-64)" ; /usr/bin/python3 -c 'import ast,sys; ast.parse(open("scripts/offsite_door.py").read()); print("parses under /usr/bin/python3", sys.version.split()[0])' 2>&1 | tail -1 ; else echo "NOT THERE: $D" ; fi ; echo "-- 2 the user and its ssh folder --" ; echo "user $(id -un)  home $HOME" ; for p in "$HOME" "$HOME/.ssh" "$HOME/.ssh/authorized_keys" ; do stat -c '%A %U:%G %n' "$p" 2>/dev/null || echo "does not exist: $p" ; done ; A="$HOME/.ssh/authorized_keys" ; if [ -f "$A" ] ; then echo "authorized_keys: $(grep -c . "$A") lines, $(grep -c offsite_door "$A") naming offsite_door" ; awk 'NF { w = $NF ; if (w ~ /^AAAA/) w = "(no comment)" ; print "  line " NR ": " NF " fields, last word: " w }' "$A" | cut -c1-120 ; fi ; echo "-- 3 the host key the Windows box must see --" ; K=/etc/ssh/ssh_host_ed25519_key.pub ; if [ -r "$K" ] ; then cut -d' ' -f1-2 "$K" ; ssh-keygen -lf "$K" | cut -d' ' -f1-2 ; else echo "NOT READABLE: $K" ; fi ; echo "-- 4 sshd: the settings this user can read --" ; for f in /etc/ssh/sshd_config /etc/ssh/sshd_config.d/* ; do [ -e "$f" ] || continue ; if [ -r "$f" ] ; then grep -iE '^[[:space:]]*(Port|ListenAddress|PubkeyAuthentication|AuthorizedKeysFile|AllowUsers|AllowGroups|DenyUsers|DenyGroups|Match|PasswordAuthentication|PermitRootLogin)[[:space:]]' "$f" | sed "s|^|  $f: |" ; else echo "  NOT READABLE: $f" ; fi ; done ; echo "  sockets listening on port 22: $(ss -ltn 2>/dev/null | grep -c ':22 ')" ; echo "-- 5 the last nightly backup, and the file the door would send --" ; N=backups/nightly ; /usr/bin/python3 -c $'import json,os,hashlib\nr="backups/nightly"\ntry:\n    L=json.load(open(r+"/LAST.json"))\nexcept Exception as e:\n    print("LAST.json NOT READABLE:", type(e).__name__); raise SystemExit(0)\nn=os.path.basename(str(L.get("file") or ""))\nprint("LAST.json: ok", L.get("ok"), " file", n, " bytes", L.get("bytes"), " finished", L.get("finished"))\nprint("  offsite word:", str(L.get("offsite"))[:90])\np=r+"/"+n\nif not (n and os.path.isfile(p)):\n    print("  THE NAMED DUMP IS NOT IN", r); raise SystemExit(0)\nh=hashlib.sha256()\nwith open(p,"rb") as f:\n    for c in iter(lambda: f.read(1<<20), b""):\n        h.update(c)\nprint("  on disk:", os.path.getsize(p), "bytes   sha256 equals LAST.json:", h.hexdigest()==str(L.get("sha256") or "").lower())' 2>&1 | cut -c1-200 ; for x in OFFSITE.json offsite_door.log ; do if [ -e "$N/$x" ] ; then echo "  exists: $N/$x  $(stat -c '%s bytes' "$N/$x"), changed $(date -u -r "$N/$x" +'%Y-%m-%d %H:%M UTC')" ; else echo "  does not exist yet: $N/$x" ; fi ; done ; echo "-- 6 the name the Windows box will call --" ; r="$(getent ahostsv4 app.signalmesh.dev 2>/dev/null | awk '{print $1}' | sort -u)" ; mine="$(hostname -I 2>/dev/null)" ; hit=no ; for a in $r ; do case " $mine " in *" $a "*) hit=yes ;; esac ; done ; echo "app.signalmesh.dev resolves to $(echo "$r" | grep -c .) address(es); one of them is this box's own: $hit" ; echo "-- 7 what the platform's watcher says now --" ; w="$(P -Atc "select name || ' · ' || status || ' · ' || to_char(last_run_at at time zone 'UTC','YYYY-MM-DD HH24:MI') || ' UTC · ' || left(detail, 300) from engineering_checks where name = 'backup_freshness'" 2>&1 | cut -c1-420)" ; echo "${w:-NO ROW named backup_freshness}" ; echo "== K1 done =="
```

### BLOCK K2 — Windows, READ-ONLY

```
"== K2: the Windows box before the off-server backup copy (READ-ONLY) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; 'PowerShell '+$PSVersionTable.PSVersion+'   user '+[Environment]::UserName+'   computer '+$env:COMPUTERNAME+'   administrator window: '+$(try{ ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator) }catch{ 'NOT READ' }); '-- 1 the OpenSSH client --'; $o=Join-Path $env:SystemRoot 'System32\OpenSSH'; foreach($x in 'ssh.exe','ssh-keygen.exe','ssh-keyscan.exe'){ '   '+$x+' is there: '+(Test-Path (Join-Path $o $x)) }; if(Test-Path (Join-Path $o 'ssh.exe')){ '   '+((cmd /c ((Join-Path $o 'ssh.exe')+' -V 2>&1') | Out-String).Trim()) }; '-- 2 the disk --'; $d=Get-PSDrive C; '   C: free '+[math]::Floor($d.Free/1GB)+' GB of '+[math]::Floor(($d.Free+$d.Used)/1GB)+' GB'; '-- 3 the folder C:\SignalMeshBackups --'; $b='C:\SignalMeshBackups'; if(Test-Path $b){ $a=Get-Acl $b; '   exists; takes its permissions from the folder above: '+(-not $a.AreAccessRulesProtected); foreach($r in $a.Access){ '   may '+$r.FileSystemRights+': '+$r.IdentityReference }; $fs=@(Get-ChildItem $b -Force); '   files: '+$fs.Count; foreach($f in $fs){ '   '+$f.Name+'   '+$f.Length+' bytes   '+$f.LastWriteTimeUtc.ToString('yyyy-MM-dd HH:mm')+' UTC' } } else { '   does not exist yet' }; '-- 4 the Linux box as this box sees it --'; $want='AAAAC3NzaC1lZDI1NTE5AAAAIKcJ1n7mOmiAqELfDH14Mf9t4Z7SVTmn7lbQMaSsnKqG'; $ks=Join-Path $o 'ssh-keyscan.exe'; if(Test-Path $ks){ $got=@(cmd /c ($ks+' -T 15 -t ed25519 app.signalmesh.dev 2>nul') | Where-Object { $_ -match 'ssh-ed25519' }); if($got.Count -eq 0){ '   NO ANSWER on port 22 of app.signalmesh.dev (closed, filtered, or the name does not lead there from here)' } else { foreach($l in $got){ $p=(''+$l).Trim().Split(' '); '   answered: '+$p[0]+' '+$p[1]+'   its key equals the one the Linux box printed in K1: '+($p[2] -ceq $want) } } } else { '   ssh-keyscan.exe is not here: NOT READ' }; '-- 5 the address of this box --'; $ips=@(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.IPAddress -notmatch '^(127\.|169\.254\.)' }); if($ips.Count -eq 0){ '   NOT READ' }; foreach($ip in $ips){ $q=''+$ip.IPAddress; $priv=($q -match '^(10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[01])\.|100\.(6[4-9]|[7-9][0-9]|1[01][0-9]|12[0-7])\.)'); '   '+$q+'   on '+$ip.InterfaceAlias+'   '+$(if($priv){ 'PRIVATE (not what the Linux box will see)' }else{ 'public' }) }; '-- 6 scheduled tasks that name this backup --'; $ts=@(Get-ScheduledTask -ErrorAction SilentlyContinue | Where-Object { ($_.TaskName+' '+(($_.Actions | ForEach-Object { ''+$_.Execute+' '+$_.Arguments }) -join ' ')) -match 'offsite|SignalMeshBackups|signalmesh_backup' }); '   found: '+$ts.Count; foreach($j in $ts){ '   '+$j.TaskName+'   '+$j.State+'   runs as '+$j.Principal.UserId }; '-- 7 the pull script the platform serves --'; try{ [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $c=(Invoke-WebRequest -UseBasicParsing -TimeoutSec 30 'https://app.signalmesh.dev/downloads/offsite-pull.ps1.sha256').Content; if($c -is [byte[]]){ $c=[Text.Encoding]::ASCII.GetString($c) }; $h=(''+$c).Trim().Split(' ')[0]; '   served sha256 '+$h+'   equals the repository file: '+($h -eq 'e66599ae2e1de03e2fdff1c902a28f315ba905dafb96160eddd154dc1ab1331f') }catch{ '   NOT READ: '+$_.Exception.Message }; '== K2 done ==';
```

### BLOCK K3 — Windows, READ-ONLY there; one refused login attempt at the Linux box

```
"== K3: the backup key made on 24 Nov, and whether this box can reach the door (READ-ONLY here; ONE refused login attempt at the Linux box) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $b='C:\SignalMeshBackups'; $o=Join-Path $env:SystemRoot 'System32\OpenSSH'; $key=Join-Path $b 'signalmesh_backup'; '-- 1 the public half of the key (public by design; the private key is never printed) --'; $pub=@(Get-Content ($key+'.pub') -ErrorAction SilentlyContinue | Where-Object { $_ }); if($pub.Count -ne 1){ '   NOT ONE LINE in signalmesh_backup.pub: '+$pub.Count+' lines' } else { '   '+$pub[0]; '   looks like one ed25519 public key: '+($pub[0] -cmatch '^ssh-ed25519 AAAA[A-Za-z0-9+/=]{60,80}( \S+)?$'); $y=@(cmd /c ((Join-Path $o 'ssh-keygen.exe')+' -y -f '+$key+' 2>&1') | Where-Object { $_ }); if($y.Count -eq 1 -and (''+$y[0]) -like 'ssh-ed25519 *'){ '   the private file gives this same public key: '+((''+$y[0]).Split(' ')[1] -ceq $pub[0].Split(' ')[1]) } else { '   the private file could not be read by ssh-keygen: '+(($y -join ' | ').Substring(0,[Math]::Min(160,($y -join ' | ').Length))) } }; '-- 2 who may read the private file --'; $a=Get-Acl $key -ErrorAction SilentlyContinue; if($a){ '   owner '+$a.Owner+'   takes its permissions from the folder: '+(-not $a.AreAccessRulesProtected); foreach($r in $a.Access){ '   may '+$r.FileSystemRights+': '+$r.IdentityReference } } else { '   NOT READ' }; '-- 3 known_hosts --'; $kh=@(Get-Content (Join-Path $b 'known_hosts') -ErrorAction SilentlyContinue | Where-Object { $_ }); '   lines: '+$kh.Count; foreach($l in $kh){ $p=(''+$l).Trim().Split(' '); '   '+$p[0]+' '+$p[1]+'   key equals the one the Linux box printed in K1: '+($p[2] -ceq 'AAAAC3NzaC1lZDI1NTE5AAAAIKcJ1n7mOmiAqELfDH14Mf9t4Z7SVTmn7lbQMaSsnKqG') }; '-- 4 the pull script held here --'; $hs=(Get-FileHash -Algorithm SHA256 -Path (Join-Path $b 'offsite_pull.ps1') -ErrorAction SilentlyContinue).Hash; '   sha256 equals the file the platform serves today: '+((''+$hs).ToLower() -eq 'e66599ae2e1de03e2fdff1c902a28f315ba905dafb96160eddd154dc1ab1331f'); '-- 5 port 22 of app.signalmesh.dev from here (up to 25 seconds) --'; $tcp=$false; try{ $tcp=[bool](Test-NetConnection 'app.signalmesh.dev' -Port 22 -InformationLevel Quiet -WarningAction SilentlyContinue) }catch{}; '   a connection opens: '+$tcp; '-- 6 one call through the door as it stands today --'; if($tcp){ $out=@(cmd /c ((Join-Path $o 'ssh.exe')+' -n -T -i '+$key+' -o BatchMode=yes -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile='+(Join-Path $b 'known_hosts')+' -o ConnectTimeout=20 shyam@app.signalmesh.dev last 2>&1')); $code=$LASTEXITCODE; '   exit code '+$code; foreach($l in $out){ $s=''+$l; '   | '+$s.Substring(0,[Math]::Min(220,$s.Length)) } } else { '   not tried: no connection opens on port 22' }; '== K3 done ==';
```

### BLOCK K4 — Linux. WRITES one line into `/home/shyam/.ssh/authorized_keys`

```
cd /srv/brotherbot && echo "== K4: let the backup key open ONE door (WRITES one line into the authorized_keys of user shyam) ==" && date -u +'box clock %Y-%m-%d %H:%M:%S UTC' && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ "$(id -un)" = "shyam" ] && [ "$(sha256sum scripts/offsite_door.py | cut -c1-64)" = "d921c0f3faa95c085bf6906c1424fd9e310c3bed9635ba061e509a2b1a9e02ca" ] && [ "$(stat -c '%a' "$HOME/.ssh")" = "700" ] && echo "checks passed: branch, user, door file, folder permissions" && A="$HOME/.ssh/authorized_keys" && K='AAAAC3NzaC1lZDI1NTE5AAAAID3uaJNy56BMLRdof1RNQOP7bDNTYq+CwCYi/Sazpui0' && L='from="164.68.126.105",restrict,command="/usr/bin/python3 /srv/brotherbot/scripts/offsite_door.py" ssh-ed25519 '"$K"' signalmesh-backup' && { if [ -f "$A" ] && grep -qF "$K" "$A" ; then echo "the key is ALREADY in $A: nothing changed" ; else { if [ -f "$A" ] ; then cp -p "$A" "$A.before-backup-key" && echo "copy kept: $A.before-backup-key" ; fi ; } && ( umask 077 ; printf '%s\n' "$L" >> "$A" ) && chmod 600 "$A" && echo "one line written" ; fi ; } && echo "-- the file now --" && stat -c '%A %U:%G %n' "$A" && echo "lines: $(grep -c . "$A")   naming offsite_door: $(grep -c offsite_door "$A")" && ssh-keygen -lf "$A" | cut -d' ' -f1-2 && grep -F "$K" "$A" | sed "s|$K|(the key from K3)|" | cut -c1-220 && echo "-- the door itself, run here by hand (adds two lines to backups/nightly/offsite_door.log) --" && echo "last  -> $(SSH_ORIGINAL_COMMAND=last /usr/bin/python3 scripts/offsite_door.py 2>&1 | tr -d '\n' | cut -c1-150)" && echo "ls /  -> $(SSH_ORIGINAL_COMMAND='ls /' /usr/bin/python3 scripts/offsite_door.py 2>&1 | tr -d '\n' | cut -c1-150)" && echo "== K4 done ==" || echo "== K4 STOPPED: a check or a step above failed; read the last line printed before this one =="
```

### BLOCK K5 — Windows. COPIES the dump; sends the receipt

```
"== K5: the door must refuse a wrong word, then the FIRST pull by hand (COPIES last night's backup, about 1.3 GB, onto this box; about 6 minutes with nothing printed) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $b='C:\SignalMeshBackups'; $key=Join-Path $b 'signalmesh_backup'; $ssh=Join-Path (Join-Path $env:SystemRoot 'System32\OpenSSH') 'ssh.exe'; $base=' -n -T -i '+$key+' -o BatchMode=yes -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile='+(Join-Path $b 'known_hosts')+' -o ConnectTimeout=20 shyam@app.signalmesh.dev '; '-- 1 a word the door must refuse: ls --'; $r1=@(cmd /c ($ssh+$base+'ls 2>&1')); $c1=$LASTEXITCODE; '   exit code '+$c1; foreach($l in $r1){ $s=''+$l; '   | '+$s.Substring(0,[Math]::Min(200,$s.Length)) }; $refused=((($r1 -join ' ') -match 'REFUSED') -and ($c1 -ne 0)); '-- 2 the word last --'; $r2=@(cmd /c ($ssh+$base+'last 2>&1')); $c2=$LASTEXITCODE; $j=($r2 -join ' '); '   exit code '+$c2; '   | '+$j.Substring(0,[Math]::Min(200,$j.Length)); $okLast=(($c2 -eq 0) -and ($j -match '"ok": true') -and ($j -match 'brotherbot-[0-9]{8}-[0-9]{4}\.dump')); if($refused -and $okLast){ '-- 3 the pull (wait: nothing prints until it ends) --'; '   C: free before '+[math]::Floor((Get-PSDrive C).Free/1GB)+' GB'; $t0=Get-Date; $out=@(& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $b 'offsite_pull.ps1') -Remote 'shyam@app.signalmesh.dev' -Key $key 2>&1); $c3=$LASTEXITCODE; '   exit code '+$c3+'   took '+[math]::Round(((Get-Date)-$t0).TotalSeconds)+' s'; foreach($l in $out){ $s=''+$l; '   | '+$s.Substring(0,[Math]::Min(260,$s.Length)) }; '-- 4 the folder now --'; foreach($f in @(Get-ChildItem $b -Force)){ '   '+$f.Name+'   '+$f.Length+' bytes   '+$f.LastWriteTimeUtc.ToString('yyyy-MM-dd HH:mm')+' UTC' }; '   C: free after '+[math]::Floor((Get-PSDrive C).Free/1GB)+' GB' } else { '-- 3 NOT RUN: step 1 must show REFUSED and step 2 must show the last backup. Nothing was copied --' }; '== K5 done ==';
```

### BLOCK K6 — Linux, READ-ONLY

```
cd /srv/brotherbot && echo "== K6: does the platform hold the Windows box's receipt (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)" ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=120000" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "-- 1 the receipt, against last night's backup --" ; /usr/bin/python3 -c $'import json,os\nr="backups/nightly"\ntry:\n    L=json.load(open(r+"/LAST.json")); O=json.load(open(r+"/OFFSITE.json"))\nexcept Exception as e:\n    print("NOT READABLE:", type(e).__name__, str(e)[:120]); raise SystemExit(0)\nprint("receipt: file", O.get("file"), " bytes", O.get("bytes"), " host", O.get("host"), " at", O.get("at"), " keep", O.get("keep"))\nprint("  same file as LAST.json:", O.get("file")==os.path.basename(str(L.get("file"))), "  same sha256:", O.get("sha256")==L.get("sha256"), "  same bytes:", O.get("bytes")==L.get("bytes"))\nprint("  that dump is still in", r+":", os.path.isfile(r+"/"+str(O.get("file"))))' 2>&1 | cut -c1-220 ; echo "-- 2 the door's own log (every call it answered or refused) --" ; if [ -r backups/nightly/offsite_door.log ] ; then echo "lines: $(grep -c . backups/nightly/offsite_door.log)   refused: $(grep -c REFUSED backups/nightly/offsite_door.log)" ; tail -n 12 backups/nightly/offsite_door.log | cut -c1-160 ; else echo "NOT READABLE: backups/nightly/offsite_door.log" ; fi ; echo "-- 3 what the platform's watcher says --" ; w="$(P -Atc "select name || ' · ' || status || ' · ' || to_char(last_run_at at time zone 'UTC','YYYY-MM-DD HH24:MI') || ' UTC · ' || left(detail, 320) from engineering_checks where name = 'backup_freshness'" 2>&1 | cut -c1-440)" ; echo "${w:-NO ROW named backup_freshness}" ; echo "== K6 done =="
```

### BLOCK K7 — Windows. CREATES the scheduled task and runs it once

```
"== K7: the nightly task (CREATES one scheduled task on this box, then runs it once as a test) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $b='C:\SignalMeshBackups'; $key=Join-Path $b 'signalmesh_backup'; $scr=Join-Path $b 'offsite_pull.ps1'; $log=Join-Path $b 'offsite.log'; $name='SignalMesh off-server backup pull'; $me=(''+(whoami)).Trim(); 'this window runs as '+$me+'   time zone of this box: '+[TimeZoneInfo]::Local.Id; $ok=(($me -like '*\administrator') -and (Test-Path $key) -and (Test-Path $scr) -and (Test-Path (Join-Path $b 'known_hosts'))); if(-not $ok){ 'STOPPED: this must be the Administrator window, and the key, the script and known_hosts must be in '+$b+'. Nothing was created' } else { $ex=Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue; if($ex){ '-- 1 the task ALREADY exists: not created again --' } else { '-- 1 creating the task --'; $at=([datetime]::SpecifyKind([datetime]::UtcNow.Date.AddHours(23).AddMinutes(10),[DateTimeKind]::Utc)).ToLocalTime(); $act=New-ScheduledTaskAction -Execute (Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe') -Argument ('-NoProfile -ExecutionPolicy Bypass -File '+$scr+' -Remote shyam@app.signalmesh.dev -Key '+$key); $trg=New-ScheduledTaskTrigger -Daily -At $at; $set=New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 2) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 30) -MultipleInstances IgnoreNew; $pri=New-ScheduledTaskPrincipal -UserId $me -LogonType S4U -RunLevel Highest; try{ Register-ScheduledTask -TaskName $name -Action $act -Trigger $trg -Settings $set -Principal $pri -Description 'Pulls the verified nightly SignalMesh backup from the Linux box and sends a receipt. No password is stored.' -ErrorAction Stop | Out-Null; '   created: every day at '+$at.ToString('HH:mm')+' local time (that is 23:10 UTC today)' }catch{ '   NOT CREATED: '+$_.Exception.Message } }; $tk=Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue; if($tk){ '-- 2 the task as Windows holds it --'; '   state '+$tk.State+'   runs as '+$tk.Principal.UserId+'   logon type '+$tk.Principal.LogonType+'   run level '+$tk.Principal.RunLevel; foreach($g in $tk.Triggers){ '   trigger starts '+$g.StartBoundary+'   every '+$g.DaysInterval+' day(s)' }; foreach($x in $tk.Actions){ '   runs: '+$x.Execute+' '+$x.Arguments }; '-- 3 one run now (the backup is already held, so it only sends the receipt again; up to 2 minutes) --'; $t0=(Get-Date).AddSeconds(-2); $n0=@(Get-Content $log -ErrorAction SilentlyContinue).Count; Start-ScheduledTask -TaskName $name; $inf=$null; foreach($i in 1..40){ Start-Sleep -Seconds 3; $inf=Get-ScheduledTaskInfo -TaskName $name; if(($inf.LastRunTime -gt $t0) -and ((Get-ScheduledTask -TaskName $name).State -ne 'Running')){ break } }; '   last run '+$inf.LastRunTime.ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC   result code '+$inf.LastTaskResult+' (0 means it ended without error)   next run '+$inf.NextRunTime.ToUniversalTime().ToString('yyyy-MM-dd HH:mm')+' UTC'; $new=@(Get-Content $log -ErrorAction SilentlyContinue | Select-Object -Skip $n0); '   new lines in offsite.log: '+$new.Count; foreach($l in $new){ $s=''+$l; '   | '+$s.Substring(0,[Math]::Min(260,$s.Length)) } } }; '== K7 done ==';
```

---

## 16 Dec 2026, 12:22 to 12:42 UTC — PR 205 MERGED · CANDLES ARRIVE IN REAL TIME (C1) · THE OUTSIDE WITNESS IS RED AND ITS 43 SERIES ARE NAMED AND ADD UP (C2, C3)

**His word (12:22 UTC):** "merge 205 and write note for terminal sir also little check candel send realtime no late".

### What was done, from my own notes of the hour (one line each, as written then)

- 12:22 UTC 16 Dec: his word "merge 205 and write note for terminal sir also little check candel send realtime no late". Checks on 834d672 both success (12:21:53); PR 205 merged (see merge commit in git log). Terminal note written: notes/terminal_16dec_d.txt (given in chat). BLOCK C1 GIVEN (Linux READ-ONLY, ~80 s; blk/c1.txt): newest closed 1m bar per symbol read twice 75 s apart + 15m summary + watcher rows candle_freshness, mt5_outside_witness. Tested on a local Postgres with seeded bars: two symbols that receive a new bar during the wait -> "moved on: yes"; stale symbols -> no; empty watcher table -> NO ROW line; database down -> NOT A ROW lines, zero counts, error text shown. The candles table has NO arrival-time column: lateness is read as age of the newest closed bar and as movement between two reads, not as a per-bar delivery delay (said to him).
- C1 PASTED BACK (box clock 12:23:28 UTC 16 Dec; reads at 12:23:31 and 12:24:47): 31 symbols with 1m bars; at read 1 every symbol's newest closed bar was 12:21 (age 150 s); at read 2, 5 symbols held 12:23 (AAPL, ANT, DXY, GBPJPY, UST10Y; age 106 s) and 26 held 12:22 (age 166 s); 31 of 31 under 4 minutes; 31 of 31 moved on inside the 75 s. 15m: 31 of 31 under 32 min (oldest 24 min). candle_freshness GREEN 12:24 (31 current; US10Y retired; UST10Y on the calendar clock). READING (mine): bar 12:22 closed 12:23:00 and was NOT stored 31 s later, bar 12:23 closed 12:24:00 and was stored for 5 of 31 symbols 47 s later -> a closed 1m bar reaches the platform about 30 to 105 s after it closes = the reporter's 60 s loop; ONE sample pair, bounds only.
- FINDING IN C1 part 3: mt5_outside_witness RED 12:24 UTC: MT5 52834417, 43 of 310 series differ, 304,529 bars compared, 285,483 identical, MISSING 12,962, EXTRA 422, DIFFERENT 6,081, SHIFTED 3, clock AGREE. The record of early Dec (OPEN_ITEMS ~2409) had the standing check at 3 of 300, DIFFERENT 1, SHIFTED 18 -> the counts JUMPED. This is stored HISTORY of the past 7 days against MT5, not arrival. Which series: NOT SEEN (the platform stores counts only; names are in the compare tool's own output on the Windows box). MY READING, NOT SEEN: the contracts renamed on 15 Dec (DXY -> DXY_H7, VIX -> its new contract, the new UST10Y series) - MT5 now answers with the new contract's 7 days while the platform holds the old contract's rows for the days before the change (DIFFERENT), and the new series has no rows before 15 Dec (MISSING); 300 -> 310 series = one new symbol x 10.
- BLOCK C2 GIVEN (Linux READ-ONLY; blk/c2.txt): the newest 16 compare_reports rows (counts per run) + total. Tested on local Postgres: empty table -> NO ROWS line; two seeded rows printed newest first.
- C2 PASTED BACK (box clock 12:27:03 UTC 16 Dec): 14 compare_reports rows, 3 Dec to 16 Dec 02:14, all login 52834417, clock AGREE. 4-8 Dec runs: 300 series, 0 differ. 9 Dec run (window 2-8 Dec): 28 differ, MISSING 154, DIFFERENT 25. 10-15 Dec runs: 29 differ, MISSING 1,729, DIFFERENT 45, the SAME numbers six runs in a row (a fixed hole on 8-9 Dec that nothing refilled; the 8 Dec broker cut is on record). 16 Dec run (tool 1.1.3 for the first time, 310 series, window 9-15 Dec): 43 differ, MISSING 12,962, EXTRA 422, DIFFERENT 6,081, SHIFTED 3. THREE THINGS CHANGED BETWEEN THE 15 AND 16 DEC RUNS: tool 1.1.1 -> 1.1.3, 300 -> 310 series (the new UST10Y), and the renamed contracts of 15 Dec. My reading (renames + new series) fits the DATE; it is not separated from the tool change. Which series: NOT SEEN -> block C3.
- BLOCK C3 GIVEN (Windows READ-ONLY; blk/c3.txt): reads C:\brotherbot\compare_daily.txt, prints section headers, the summary lines and every series line that ends in DIFFERENCES. Tested in the stand-in PowerShell on a sample written in the tool's own line format (pair_line, SEP = middle dot): prints the 2 differing series lines and skips the bar-detail lines; file missing -> NOT THERE; doubled paste. NOT TESTED: the real file (its size and exact lines are NOT SEEN); under 5.1.

### The note for the Terminal window, as given 12:22 UTC, word for word

```
FROM THE PLATFORM WINDOW (S), 16 Dec 2026, 12:22 UTC.

1. The nightly backup now has a copy on the second server. The Windows VPS pulls the verified dump from the Linux box every night at 23:10 UTC and sends a receipt. First copy made today, proven by a sha256 computed on the Windows box.
2. What you may see: the platform's watcher backup_freshness reads GREEN ("verified here and held on <the Windows box>"). Before today it read AMBER ("exists ONLY on the server it backs up"). If you show that watcher, AMBER or RED there now means a missed night, not a missing set-up.
3. On the Windows VPS: one scheduled task "SignalMesh off-server backup pull" and one folder C:\SignalMeshBackups (at most 3 dumps, about 1.3 GB each today). The copy takes about 6 minutes and is limited to 4 MB a second on the Linux side. It touches no MT5, EA or bridge file. The bot window should know this too.
4. Platform is 5.283 on the box. No route, field, payload or number changed since my note of 11:18 UTC.
5. Still open on our side: acceptance point 1 of 5.282 (a real model reading terminal_evidence) waits for Shyam adding a model key in your Ask AI panel.

Nothing asked of you.
```

### C3 PASTED BACK (Windows clock 12:29:37 UTC) — his paste, word for word

```
== C3: which series differ in the outside witness's last run (READ-ONLY) ==
2026-12-16 12:29:37 UTC (this box)
file written 2026-12-16 02:14 UTC   99268 bytes
mt5_compare 1.1.3 | sha256 e75195d9685d10c1243382fc2df1da9e39f1b50a08237389dc32005e63ee9781 | C:\brotherbot\mt5_compare.py
READ-ONLY: MT5 is only read; the platform is only asked with GET. --report: ONE POST of this run's counts follows the verdict; no bars.
settings taken from service BrotherBotReporter (names only): BB_API_KEY, BB_CANDLE_SYMBOLS, BB_CANDLE_TFS, BB_MT5_PATH, BB_PLATFORM_URL, BB_PUSH_CANDLES
== CLOCK WITNESS: newest closed 1m bar against three clocks ==
  CLOCK: AGREE  (24/7 BTCUSD AGREE; FX XTIUSD AGREE; reporter detection AGREE)
== SERIES: MT5 against the platform, bar by bar on the UTC open time ==
   VIX_F7>VIX 15m | compared 300 | identical 117 | MISSING 0 | EXTRA 0 | DIFFERENT 183 (max 193.0 points = 1.93) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h]
   VIX_F7>VIX 1h | compared 113 | identical 105 | MISSING 0 | EXTRA 0 | DIFFERENT 8 (max 39.0 points = 0.39) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h]
   DXY_H7>DXY 15m | compared 300 | identical 201 | MISSING 64 | EXTRA 0 | DIFFERENT 35 (max 347.0 points = 0.347) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; tick volume differs on 2 (reported only)]
   UST10Y_H7>UST10Y 1m | compared 300 | identical 281 | MISSING 19 | EXTRA 0 | DIFFERENT 0 | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out]
   UST10Y_H7>UST10Y 15m | compared 300 | identical 112 | MISSING 188 | EXTRA 0 | DIFFERENT 0 | SHIFTED 0 | DIFFERENCES  [server-UTC +2h]
   UST10Y_H7>UST10Y 1h | compared 300 | identical 103 | MISSING 197 | EXTRA 0 | DIFFERENT 0 | SHIFTED 0 | DIFFERENCES  [server-UTC +2h]
   UST10Y_H7>UST10Y 4h | compared 300 | identical 101 | MISSING 199 | EXTRA 0 | DIFFERENT 0 | SHIFTED 0 | DIFFERENCES  [server-UTC +2h,+3h]
   UST10Y_H7>UST10Y 1d | compared 153 | identical 100 | MISSING 53 | EXTRA 0 | DIFFERENT 0 | SHIFTED 0 | DIFFERENCES  [server-UTC +2h,+3h]
== WINDOW: past 7 days 2026-12-09..2026-12-15  (2026-12-09 00:00:00 to 2026-12-15 23:59:59 UTC) ==
   XAUUSD>GOLD 1m | compared 6883 | identical 6825 | MISSING 57 | EXTRA 0 | DIFFERENT 1 (max 37.0 points = 0.37) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out; tick volume differs on 1 (reported only)]
   XAGUSD>SILVER 1m | compared 6893 | identical 6835 | MISSING 57 | EXTRA 0 | DIFFERENT 1 (max 32.0 points = 0.032) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out]
   XTIUSD>OIL 1m | compared 6885 | identical 6828 | MISSING 57 | EXTRA 0 | DIFFERENT 0 | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out; tick volume differs on 1 (reported only)]
   BTCUSD>BTC 1m | compared 10002 | identical 9944 | MISSING 57 | EXTRA 0 | DIFFERENT 1 (max 399.0 points = 3.99) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out; tick volume differs on 11 (reported only)]
   ETHUSD>ETH 1m | compared 10002 | identical 9946 | MISSING 55 | EXTRA 0 | DIFFERENT 1 (max 2.0 points = 0.02) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out; tick volume differs on 2 (reported only)]
   XRPUSD>XRP 1m | compared 9990 | identical 9935 | MISSING 55 | EXTRA 0 | DIFFERENT 0 | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out; tick volume differs on 1 (reported only)]
   LTCUSD>LTC 1m | compared 9989 | identical 9933 | MISSING 55 | EXTRA 0 | DIFFERENT 1 (max 1.0 points = 0.01) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out; tick volume differs on 1 (reported only)]
   SOLUSD>SOL 1m | compared 9993 | identical 9937 | MISSING 55 | EXTRA 0 | DIFFERENT 1 (max 100.0 points = 0.01) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out; tick volume differs on 1 (reported only)]
   ADAUSD>ADA 1m | compared 9157 | identical 9112 | MISSING 44 | EXTRA 0 | DIFFERENT 1 (max 10.0 points = 0.0001) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out]
   BNBUSD>BNB 1m | compared 9985 | identical 9929 | MISSING 55 | EXTRA 0 | DIFFERENT 1 (max 80.0 points = 0.08) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out; tick volume differs on 1 (reported only)]
   DOTUSD>DOT 1m | compared 9132 | identical 9104 | MISSING 28 | EXTRA 0 | DIFFERENT 0 | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out]
   US30 1m | compared 6897 | identical 6840 | MISSING 56 | EXTRA 0 | DIFFERENT 1 (max 250.0 points = 2.5) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out; tick volume differs on 1 (reported only)]
   USTEC>US100 1m | compared 6898 | identical 6841 | MISSING 56 | EXTRA 0 | DIFFERENT 1 (max 70.0 points = 0.7) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out]
   US500 1m | compared 6895 | identical 6838 | MISSING 56 | EXTRA 0 | DIFFERENT 1 (max 20.0 points = 0.2) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out]
   DE40>GER40 1m | compared 6820 | identical 6763 | MISSING 56 | EXTRA 0 | DIFFERENT 1 (max 100.0 points = 1) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out; tick volume differs on 1 (reported only)]
   VIX_F7>VIX 1m | compared 6339 | identical 216 | MISSING 1180 | EXTRA 394 | DIFFERENT 4940 (max 193.0 points = 1.93) | SHIFTED 3 (by -3 h; 0 extra rows beside the series, 3 in place of MT5's own bar) | DIFFERENCES  [server-UTC +2h;
   VIX_F7>VIX 15m | compared 438 | identical 109 | MISSING 0 | EXTRA 23 | DIFFERENT 329 (max 193.0 points = 1.93) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h]
   VIX_F7>VIX 1h | compared 111 | identical 103 | MISSING 0 | EXTRA 5 | DIFFERENT 8 (max 39.0 points = 0.39) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h]
   EURUSD 1m | compared 7190 | identical 7134 | MISSING 56 | EXTRA 0 | DIFFERENT 0 | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out]
   GBPUSD 1m | compared 7166 | identical 7110 | MISSING 56 | EXTRA 0 | DIFFERENT 0 | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out; tick volume differs on 2 (reported only)]
   USDJPY 1m | compared 7190 | identical 7133 | MISSING 56 | EXTRA 0 | DIFFERENT 1 (max 4.0 points = 0.004) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out; tick volume differs on 2 (reported only)]
   AUDUSD 1m | compared 7190 | identical 7134 | MISSING 56 | EXTRA 0 | DIFFERENT 0 | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out]
   USDCAD 1m | compared 7166 | identical 7109 | MISSING 56 | EXTRA 0 | DIFFERENT 1 (max 1.0 points = 1e-05) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out; tick volume differs on 1 (reported only)]
   USDCHF 1m | compared 7185 | identical 7128 | MISSING 56 | EXTRA 0 | DIFFERENT 1 (max 1.0 points = 1e-05) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out]
   NZDUSD 1m | compared 7190 | identical 7134 | MISSING 56 | EXTRA 0 | DIFFERENT 0 | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out]
   EURGBP 1m | compared 7190 | identical 7133 | MISSING 56 | EXTRA 0 | DIFFERENT 1 (max 1.0 points = 1e-05) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out]
   EURJPY 1m | compared 7170 | identical 7113 | MISSING 56 | EXTRA 0 | DIFFERENT 1 (max 5.0 points = 0.005) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out; tick volume differs on 1 (reported only)]
   GBPJPY 1m | compared 7164 | identical 7107 | MISSING 56 | EXTRA 0 | DIFFERENT 1 (max 4.0 points = 0.004) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out; tick volume differs on 1 (reported only)]
   DXY_H7>DXY 1m | compared 6420 | identical 3479 | MISSING 2417 | EXTRA 0 | DIFFERENT 524 (max 351.0 points = 0.351) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out; tick volume differs on 1 (reported only)]
   DXY_H7>DXY 15m | compared 428 | identical 329 | MISSING 64 | EXTRA 0 | DIFFERENT 35 (max 347.0 points = 0.347) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; tick volume differs on 2 (reported only)]
   NVDA.NAS-24>NVDA 1m | compared 6967 | identical 6910 | MISSING 56 | EXTRA 0 | DIFFERENT 1 (max 2.0 points = 0.02) | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out]
   ANT.NAS-24>ANT 1m | compared 6900 | identical 6848 | MISSING 52 | EXTRA 0 | DIFFERENT 0 | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out; tick volume differs on 1 (reported only)]
   UST10Y_H7>UST10Y 1m | compared 6899 | identical 155 | MISSING 6744 | EXTRA 0 | DIFFERENT 0 | SHIFTED 0 | DIFFERENCES  [server-UTC +2h; 5 settling bar(s) left out]
   UST10Y_H7>UST10Y 15m | compared 460 | identical 104 | MISSING 356 | EXTRA 0 | DIFFERENT 0 | SHIFTED 0 | DIFFERENCES  [server-UTC +2h]
   UST10Y_H7>UST10Y 1h | compared 115 | identical 101 | MISSING 14 | EXTRA 0 | DIFFERENT 0 | SHIFTED 0 | DIFFERENCES  [server-UTC +2h]
== SUMMARY ==
series 310 | MATCH 267 | DIFFERENCES 43 | NOT COMPARED 0
bars compared 304529 | identical 285483 | MISSING 12962 | EXTRA 422 | DIFFERENT 6081 | SHIFTED 3
OVERALL VERDICT: DIFFERENCES FOUND: 43 of 310 series differ
report: STORED by the platform as #14 | verdict DIFFERENCES FOUND | this tool's file is the one the platform serves
lines in the file: 1238   series lines with DIFFERENCES printed: 43
== C3 done ==
```

**What my block hid:** every series line is cut at 230 characters, so the tail of the `VIX_F7>VIX 1m` line is not
shown; and the file's other 1,180 or so lines (the per-bar detail with the times) are not printed, so THE DATE AND
HOUR OF EACH HOLE IS NOT SEEN.

### C3 READ — the 43 series, added up by me from the lines above; every total equals the tool's own summary

| group | series | MISSING | EXTRA | DIFFERENT | SHIFTED | what it is |
|---|---|---|---|---|---|---|
| 27 ordinary symbols, 1m only, window 9 to 15 Dec | 27 | 1,467 | 0 | 19 | 0 | ONE HOLE of about 56 one-minute bars on every symbol at once (crypto too, so not a market break): the feed was not arriving for about an hour. A REAL GAP. Its day is NOT SEEN here; the six identical runs of 10 to 15 Dec say 9 Dec. Their 15m, 1h, 4h and 1d series MATCH. |
| UST10Y (new series since 15 Dec), 8 lines | 8 | 7,770 | 0 | 0 | 0 | history from before the series was added was never loaded: about 100 bars per timeframe are there and identical. NOT A FAULT IN A STORED BAR. |
| VIX (tool now reads `VIX_F7`), 5 lines | 5 | 1,180 | 422 | 5,468 | 3 | the stored bars of 9 to 15 Dec came from the contract before the rename; the tool compares them with the new contract. Two contracts, two prices (largest 1.93). |
| DXY (tool now reads `DXY_H7`), 3 lines | 3 | 2,545 | 0 | 594 | 0 | the same, plus a real gap of 2,417 one-minute bars between the old name going quiet and the new name being set. |
| **total** | **43** | **12,962** | **422** | **6,081** | **3** | = the summary line of the tool |

- **MY C2 READING STANDS IN ITS CAUSE AND WAS WRONG IN ITS END:** the jump of 16 Dec is the renamed contracts and the
  new series, to the last bar. But "it wears off by itself within 7 days" is true only of the 7-day window. The
  tool's other window is the newest 300 bars per timeframe, and UST10Y is 199 bars short on 4h and 53 short on 1d:
  **`mt5_outside_witness` stays RED for weeks** unless that history is loaded. A watcher that is red for a known
  reason for weeks hides the next real fault.
- **The compare tool's version change (1.1.1 to 1.1.3) is not needed to explain any line.** That is arithmetic, not a
  test of the tool.
- **NOT DONE, NOT GIVEN:** no repair. `mt5_repair.py` SETS a window to what MT5 holds: it would also overwrite the
  old-contract VIX and DXY bars with the new contract's prices. Whether a stored old-contract bar is wrong is a
  decision, not a fault (a stitched front-month series has a seam at the roll). Filling the MISSING bars only
  (UST10Y's history, DXY's gap, the one-hour hole) is a different act and the tool as written does not offer it:
  read its code before promising anything. Writes rows; his word and a fresh backup first.
- **Today's candles are not touched by any of this** (C1: 31 of 31 symbols in real time).

### BLOCK C1 — Linux, READ-ONLY, word for word

```
cd /srv/brotherbot && echo "== C1: do the candles arrive in real time (READ-ONLY; takes about 80 seconds) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)" ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=120000" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; Q="select symbol || '|' || to_char(max(ts) at time zone 'UTC','DD HH24:MI') || '|' || extract(epoch from (now()-max(ts)))::int from candles where tf='1m' and ts > now() - interval '3 days' group by symbol order by max(ts) desc, symbol" ; a="$(P -Atc "$Q" 2>&1)" ; echo "first read taken $(date -u +%H:%M:%S), waiting 75 seconds" ; sleep 75 ; b="$(P -Atc "$Q" 2>&1)" ; echo "second read taken $(date -u +%H:%M:%S)" ; echo "-- 1 the newest CLOSED 1m bar of every symbol (a bar is named by its opening minute, so 1 to 3 minutes old is real time) --" ; { echo "$a" ; echo "==" ; echo "$b" ; } | awk -F'|' '$0=="=="{s=1;next} NF!=3{print "  NOT A ROW: " substr($0,1,160);next} s==0{t[$1]=$2;g[$1]=$3;next} {n++; adv="no"; if($2!=t[$1]){adv="yes";m++}; if($3<=240)f++; printf "  %-12s newest %s UTC   age %6ds   75 s earlier: %s, age %6ds   moved on: %s\n",$1,$2,$3,(t[$1]==""?"none":t[$1]),g[$1],adv} END{printf "symbols with 1m bars in the last 3 days: %d   newest bar under 4 minutes old: %d   moved on to a newer bar inside the 75 s: %d\n",n,f,m}' ; echo "-- 2 the 15m bars --" ; P -Atc "select 'symbols with 15m bars in the last 3 days: ' || count(*) || '   newest bar under 32 minutes old: ' || count(*) filter (where age <= 1920) || '   oldest: ' || coalesce((array_agg(symbol || ' ' || (age/60) || ' min' order by age desc))[1], 'none') from (select symbol, extract(epoch from (now()-max(ts)))::int as age from candles where tf='15m' and ts > now() - interval '3 days' group by symbol) x" 2>&1 | cut -c1-300 ; echo "-- 3 what the platform's own watchers say --" ; w="$(P -Atc "select name || ' · ' || status || ' · ' || to_char(last_run_at at time zone 'UTC','HH24:MI') || ' UTC · ' || left(detail, 260) from engineering_checks where name in ('candle_freshness','mt5_outside_witness') order by name" 2>&1 | cut -c1-380)" ; echo "${w:-NO ROW for candle_freshness or mt5_outside_witness}" ; echo "== C1 done =="
```

### BLOCK C2 — Linux, READ-ONLY, word for word

```
cd /srv/brotherbot && echo "== C2: the outside witness day by day: when did its counts jump (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=120000" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "received (UTC) | login | tool | series | differ | compared | missing | extra | different | shifted | clock | windows" ; w="$(P -Atc "select to_char(received_at at time zone 'UTC','MM-DD HH24:MI') || ' | ' || mt5_login || ' | ' || tool_version || ' | ' || series || ' | ' || n_differences || ' | ' || bars_compared || ' | ' || missing || ' | ' || extra || ' | ' || different || ' | ' || shifted || ' | ' || clock_status || ' | ' || left(windows::text, 90) from compare_reports order by received_at desc limit 16" 2>&1 | cut -c1-260)" ; echo "${w:-NO ROWS in compare_reports}" ; echo "rows in all: $(P -Atc "select count(*) || '   first ' || coalesce(to_char(min(received_at) at time zone 'UTC','YYYY-MM-DD HH24:MI'),'none') || '   newest ' || coalesce(to_char(max(received_at) at time zone 'UTC','YYYY-MM-DD HH24:MI'),'none') from compare_reports" 2>&1 | cut -c1-160)" ; echo "== C2 done =="
```

### BLOCK C3 — Windows, READ-ONLY, word for word

```
$f='C:\brotherbot\compare_daily.txt'; "== C3: which series differ in the outside witness's last run (READ-ONLY) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; if(-not (Test-Path $f)){ 'NOT THERE: '+$f } else { $i=Get-Item $f; 'file written '+$i.LastWriteTimeUtc.ToString('yyyy-MM-dd HH:mm')+' UTC   '+$i.Length+' bytes'; $n=0; $k=0; foreach($l in (Get-Content $f -Encoding UTF8)){ $k++; $s=((''+$l) -replace '[^\x20-\x7E]+','|'); if(($s -match '^== ') -or ($s -match '^(series |bars compared )') -or ($s -match 'CLOCK:|OVERALL VERDICT|^report:') -or ($k -le 3)){ $s.Substring(0,[Math]::Min(200,$s.Length)) } elseif($s -match 'compared \d+.*MISSING \d+.*DIFFERENCES'){ $n++; '   '+$s.Substring(0,[Math]::Min(230,$s.Length)) } }; 'lines in the file: '+$k+'   series lines with DIFFERENCES printed: '+$n }; '== C3 done ==';
```

---

## 16 Dec 2026, 12:49 to 13:06 UTC — PR 206 MERGED · WHY A HOLE STAYS · 5.284 BUILT: `mt5_fill.py` AND THE RECEIVER'S `only_missing` RULE

**His word (after the C3 read):** "merge 206 and fill missing bars only sir please solve permanetly this bar
problem.thanks"

- **PR 206 merged** on that word, 12:49:20 UTC, `cf118ea`, both checks green, documents only.
- **Root cause, read in the code:** `mt5_reporter.report_candles` calls `_push_rates(symbol, tf, 100)` every
  cycle; nothing else looks back. A silence longer than 100 bars of a timeframe leaves a hole for good; a new
  series starts with 100 bars (C3: UST10Y `identical 100` to `104` on every timeframe). `mt5_repair.py` SETS a
  window (overwrite and remove, archived): there was no fill-only path at all. I had read only its header before;
  its code confirms it.
- **Built (5.284, CHANGELOG top entry; not merged, not deployed):** the ingest takes `only_missing` and then
  stores a bar only where no row is held (enforced at the receiver, race path included); `mt5_fill.py` 1.0.0
  reads as the daily comparison reads, fills a hole only when the stored series beside it equals MT5's on one
  side (4 of the nearest 5 held bars), leaves holes among bars that differ, leaves a range with SHIFTED rows
  whole, never writes without CLOCK AGREE or to a build that does not answer `only_missing: true`, reads each
  bar from MT5 twice, reads the platform back, and lists every filled bar in a CSV.
- **What I expect on his box, said before it is seen:** to fill, about 1,467 (the one-hour hole, 27 series),
  7,770 (UST10Y) and most of DXY's 2,545; to leave, VIX 1m's whole 7-day range (the comparison found 3 SHIFTED
  rows there) and the missing bars standing among old-contract bars. If the dry run says something else, the dry
  run is right and this line is wrong.
- **Checks:** `tests/test_candle_fill_5284.py` 21 passed; full suite 3067 passed, 50 skipped (13:06 UTC); after
  that one test argument changed (a test left a CSV in the repo folder) and the three candle test files were
  re-run, 75 passed. Served sha256 of `mt5-fill.py` read from a local copy of the app:
  `de424ce3034c59e30f52c07e242c5195fbaac28eef2912ae53cb48972286ce06` = the repo file.
- **Blocks:** F1 (Windows, read-only) tested in the stand-in PowerShell with a planted key and password line:
  printed 0 times. D13 tested in the docker stand-in: a normal run, a wrong version pulled, a wrong branch and a
  box on 5.282 (the last three STOP). The stand-in has no app on port 8000, so D13's hash line was checked
  separately against a local copy of the app.
- **The order, each on his word:** merge → D13 (restarts app and sweeper) → F2 fetch the tool and DRY RUN → F3
  apply → F4 put the fill in front of the daily comparison. F2 to F4 are NOT WRITTEN yet: they depend on what F1
  shows.

### BLOCK F1 — Windows, READ-ONLY, word for word

```
$d='C:\brotherbot'; $m={ param($t) (("$t" -creplace 'bb_[A-Za-z0-9_\-]{6,}','bb_***') -replace '(KEY|SECRET|TOKEN|PASSWORD)(\s*[=:]\s*)\S+','$1$2***') }; "== F1: before the fill tool (READ-ONLY) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; "-- 1. the tool files --"; foreach($f in 'mt5_fill.py','mt5_compare.py','mt5_repair.py','mt5_reporter.py'){ if(Test-Path "$d\$f"){ $f+'  sha256 '+(Get-FileHash "$d\$f" -Algorithm SHA256).Hash.ToLower()+'  written '+(Get-Item "$d\$f").LastWriteTimeUtc.ToString('yyyy-MM-dd HH:mm')+' UTC' } else { $f+'  NOT THERE' } }; "-- 2. the two tasks --"; foreach($t in 'BBRepair','BBCompareDaily'){ $t; schtasks /Query /TN $t /V /FO LIST 2>&1 | Select-String 'Status|Last Run Time|Last Result|Next Run Time|Task To Run|Run As User|Logon Mode|Schedule Type|Start Time' | ForEach-Object { '  '+(& $m $_.Line) } }; "-- 3. the two run files (keys masked) --"; foreach($c in 'compare_daily.cmd','repair_run.cmd'){ '['+$c+']'; if(Test-Path "$d\$c"){ Get-Content "$d\$c" | ForEach-Object { '  '+(& $m $_) } } else { '  NOT THERE' } }; "-- 4. python and the terminals --"; 'python311 there: '+(Test-Path 'C:\Program Files\Python311\python.exe'); Get-Process terminal64 -ErrorAction SilentlyContinue | ForEach-Object { '  terminal64 pid '+$_.Id+' session '+$_.SessionId+'  '+$_.Path }; "== F1 done ==";
```

### BLOCK D13 — Linux, RESTARTS app and sweeper, only after the merge, word for word

```
cd /srv/brotherbot && echo "== D13: update the box to 5.284 (RESTARTS app and sweeper) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running $v   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.283" ] || [ "$v" = "5.284" ] ; } && f="$HOME/applog-before-5.284.log" && { [ "$v" = "5.284" ] || docker compose logs -t --no-log-prefix app > "$f" 2>&1 < /dev/null ; } && echo "app log of 5.283 kept: $( { wc -l < "$f" ; } 2>/dev/null) lines in $f   Traceback lines: $(grep -cF "Traceback" "$f" 2>/dev/null)" && git pull --ff-only && grep -q 'VERSION = "5.284"' app/version.py && docker compose config -q < /dev/null && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 60 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "log limit  app $(docker inspect -f '{{.HostConfig.LogConfig}}' "$(docker compose ps -q app < /dev/null)" 2>&1)   sweeper $(docker inspect -f '{{.HostConfig.LogConfig}}' "$(docker compose ps -q sweeper < /dev/null)" 2>&1)" ; echo "-- the three agent files this box now serves (sha256) --" ; docker compose exec -T app python -c "import httpx; [print(' ', n, httpx.get('http://127.0.0.1:8000/downloads/' + n + '.sha256', timeout=30).text.strip()) for n in ('mt5-reporter.py', 'mt5-compare.py', 'mt5-fill.py')]" < /dev/null ; echo "fill-only rule in the running app: $(docker compose exec -T app python -c 'import inspect; from app.routers.webhooks import upsert_candles_report as f; print("only_missing" in inspect.signature(f).parameters)' < /dev/null 2>&1)" ; echo "Traceback lines since the restart: app $(docker compose logs --since 5m app 2>&1 < /dev/null | grep -cF Traceback)  sweeper $(docker compose logs --since 5m sweeper 2>&1 < /dev/null | grep -cF Traceback)" ; echo "== D13 done ==" ; } || echo "== D13 STOPPED: a check or a step above failed; nothing after it ran =="
```

---

## 16 Dec 2026, 13:17 to 14:16 UTC — 5.284 MERGED AND ON THE BOX · 11,484 MISSING BARS FILLED · THE FILL NOW RUNS EVERY NIGHT BEFORE THE COMPARISON (F1 TO F4, D13)

| step | his paste (box clock, UTC) | what it showed |
|---|---|---|
| F1 read-only | 13:17:42 | no `mt5_fill.py`; compare and reporter files = repo; `BBRepair` runs `repair_run.cmd`, `BBCompareDaily` runs `compare_daily.cmd` daily 03:10 local; five `terminal64` processes |
| merge of PR 207 | 13:18:33 | on his word with the F1 paste ("if candel done then marge sir"); `b1d011f`; both checks green on `ba75868` |
| D13 | about 13:27 | app 5.284, sweeper 5.284, head `b1d011f`; served `mt5-fill.py` `de424ce3…ce06` = repo; "fill-only rule in the running app: True"; Traceback 0 / 0 |
| F2 dry run | 13:30:14 | CLOCK AGREE; door OPEN; 155 series, none unread; missing 12,664, to fill 11,484, left 1,180 (VIX 1m, SHIFTED rows) |
| F3 apply | run started 13:45:03 | sent 11,484, filled and read back 11,484, already held 0, refused 0, NOT ACCOUNTED FOR 0; list `C:\brotherbot\fill_list_20261216T134503.csv`, 11,484 rows |
| F4 daily | 13:58:16 | `compare_daily.cmd` = set line, fill line (`--apply --yes`), compare line; test run: fill NOTHING TO FILL; comparison 14:08 UTC: 27 of 310 differ, MISSING 1,180, EXTRA 422, DIFFERENT 6,034, SHIFTED 3; report #15 |

### What stands

- **The first real run of the tool is explained against the comparison to the bar.** Dry run: 27 ordinary 1m series
  1,467 (the sum of C3's 27 lines), DXY 2,417 + 64, UST10Y 6,744 + 356 + 186 + 197 + 53; sum 11,484 = the tool's
  own total. The tool's missing was 12,664 against the comparison's 12,962. The 298 between them: the comparison
  counts a bar that lies in both of its windows twice (DXY 15m 64, UST10Y 1m 19, 15m 188, 1h 14 = 285), and the
  newest-300 windows had moved on 11 hours since the comparison of 02:14 UTC (UST10Y 1h 197 → 186, 4h 199 → 197
  = 13). 285 + 13 = 298. After the apply the comparison's MISSING went from 12,962 to 1,180 = exactly what the
  tool said it left (VIX 1m).
- **27 series still differ, and they are named by arithmetic, not by a paste:** VIX 5 lines and DXY 3 lines (bars
  of the contract before the rename, never touched by a fill) and 19 ordinary symbols with ONE 1m bar each that
  differs from MT5 (C3 printed `DIFFERENT 1` on 19 of the 27). 8 + 19 = 27. The per-series lines of the 14:08
  comparison were hidden by my block: NOT SEEN.
- **My prediction, checked:** "far fewer than 43" was 27; I had not counted that the 19 single DIFFERENT bars keep
  their series on the list. The ordinary holes, VIX 1m left and UST10Y were as said; DXY had no missing bar among
  old-contract bars (I expected some to be left; left 0).
- **The 19 single bars are stored bars that differ from MT5** (C3: at most 0.37 on gold, 3.99 on BTC, 2.5 on
  US30). The fill cannot change them by design. Changing them is `mt5_repair.py`'s job (dry run first, his word,
  fresh backup) and needs the hole's day and hour, which is still NOT SEEN. If the hole was 9 Dec they leave the
  comparison's window in the run of 17 Dec, but the rows stay as they are (1m, pruned at 90 days).
- **`mt5_outside_witness` stays RED for known reasons** until the comparison's windows pass the rename of 15 Dec.
  A NEW missing count after tonight is a new fault.
- **AAPL has no hole while NVDA and ANT have it: NOT KNOWN why.**
- **Seen in F1, not this window's side, named to him:** `C:\MT5_sensor\terminal64.exe` runs twice (session 0 and
  session 1); a terminal folder `C:\MT5_real` is running, what it is logged into NOT SEEN. The reporter's own
  terminal is `C:\Program Files\MetaTrader 5 IC Markets EU\terminal64.exe` (F2), account 52834417.
- **NOT SEEN:** a real night (03:10 local, 17 Dec); how long the fill takes; the F3 lines he did not paste
  (Status, Last Result, the per-series lines). F4 printed `repair_run.cmd holds --apply: False`.
- **Undo:** the 11,484 rows are listed in the CSV above; `compare_daily_before_F4.cmd` is the old daily file.

### How the blocks were tested

F2, F3 and F4 in the stand-in PowerShell with REAL file operations in a temp folder (the path `C:\brotherbot`
substituted) and stand-ins for `schtasks`, `Invoke-WebRequest` and `Start-Sleep`. F2: normal, wrong file fetched,
download fails, task running, task runs another file, compare hash differs. F3: normal, fill file changed, fill
file missing, task running, still running at the limit. F4: normal, pasted again, other content in the run file,
running, fill file changed, run file armed. My harness failed twice before the block ran: its `$global:T` was the
block's `$t`. None of the three had run on the box before he ran them.

### The note for the Terminal window, as given 14:16 UTC, word for word

```
FROM THE PLATFORM WINDOW (S), 16 Dec 2026, 14:16 UTC.

1. Candle holes are filled, and from tonight they fill themselves. Today 11,484 bars that MT5 held and the platform did not were added (sent, stored, read back equal: 11,484 of 11,484). No stored bar was changed.
2. What was filled: one hole of about 56 one-minute bars on 27 symbols (1,467 bars, 1m only); DXY's gap at its new contract name (2,417 on 1m, 64 on 15m); UST10Y's history, which had only about 100 bars per timeframe (1m 6,744; 15m 356; 1h 186; 4h 197; 1d 53). If you cache candles, UST10Y and DXY now return more bars for the past week than they did this morning.
3. What was NOT changed, on purpose: VIX and DXY bars stored before the contract rename of 15 Dec are the earlier contract's prices and stay as stored (a front-month series has a seam at the roll). VIX 1m still has 1,180 missing bars in the past week; the tool left them because the comparison finds shifted rows there. 19 symbols each hold ONE 1m bar that differs from MT5 by a small amount, at the edge of the old hole.
4. Expect the outside witness (mt5_outside_witness) to stay RED: the comparison stored at 14:08 UTC says 27 of 310 series differ, MISSING 1,180, DIFFERENT 6,034 (this morning: 43 series, MISSING 12,962). I have not read the witness row itself since. It is RED for these known reasons until the comparison's windows pass the rename; a NEW missing count after tonight would be a new fault.
5. How it stays fixed: every night at 03:10 Windows time the task BBCompareDaily first runs mt5_fill.py (adds only bars the platform lacks; the platform itself refuses to overwrite), then the comparison. Cause of the holes: the reporter re-sends only its newest 100 bars per series, so a longer silence was never healed.
6. Platform is 5.284 on the box. No route you read changed. One request field was added to the reporter's own candle route (only_missing); it is not yours to send. Candles still arrive in real time (read today 12:24 UTC: on 31 of 31 symbols the newest stored 1m bar was under 3 minutes old).
7. Still open on our side: acceptance point 1 of 5.282 (a real model reading terminal_evidence) waits for Shyam adding a model key in your Ask AI panel.

Nothing asked of you.
```

### F1 PASTED BACK — word for word

```
== F1: before the fill tool (READ-ONLY) ==
2026-12-16 13:17:42 UTC (this box)
-- 1. the tool files --
mt5_fill.py  NOT THERE
mt5_compare.py  sha256 e75195d9685d10c1243382fc2df1da9e39f1b50a08237389dc32005e63ee9781  written 2026-12-15 23:01 UTC
mt5_repair.py  sha256 b9f95354125f754011fd11a6b1d1ca56542b0245f1c4c7e3ef12593e3085ffbf  written 2026-12-03 13:47 UTC
mt5_reporter.py  sha256 0cbc25e14d0dd4f721c07ab87de66f5e5801e376ec7db270f8a2f7dfc40b0ed1  written 2026-12-15 21:53 UTC
-- 2. the two tasks --
BBRepair
  Next Run Time:                        N/A
  Status:                               Ready
  Logon Mode:                           Interactive/Background
  Last Run Time:                        12/9/2026 2:11:42 PM
  Last Result:                          2
  Task To Run:                          C:\brotherbot\repair_run.cmd
  Run As User:                          Administrator
  Schedule Type:                        One Time Only
  Start Time:                           11:59:00 PM
BBCompareDaily
  Next Run Time:                        12/17/2026 3:10:00 AM
  Status:                               Ready
  Logon Mode:                           Interactive/Background
  Last Run Time:                        12/16/2026 3:10:01 AM
  Last Result:                          1
  Task To Run:                          C:\brotherbot\compare_daily.cmd
  Run As User:                          Administrator
  Schedule Type:                        Daily
  Start Time:                           3:10:00 AM
-- 3. the two run files (keys masked) --
[compare_daily.cmd]
  set PYTHONIOENCODING=utf-8
  "C:\Program Files\Python311\python.exe" C:\brotherbot\mt5_compare.py --service BrotherBotReporter --bars 300 --no-named-windows --past-days 7 --report > C:\brotherbot\compare_daily.txt 2>&1
[repair_run.cmd]
  set PYTHONIOENCODING=utf-8
  "C:\Program Files\Python311\python.exe" C:\brotherbot\mt5_repair.py --service BrotherBotReporter --tfs 1m --from 2026-12-08 --to 2026-12-08 > C:\brotherbot\repair_dry_20261208.txt 2>&1
-- 4. python and the terminals --
python311 there: True
  terminal64 pid 1740 session 0  C:\MT5_v18\terminal64.exe
  terminal64 pid 5016 session 0  C:\Program Files\MetaTrader 5 IC Markets EU\terminal64.exe
  terminal64 pid 6204 session 0  C:\MT5_sensor\terminal64.exe
  terminal64 pid 13072 session 1  C:\MT5_real\terminal64.exe
  terminal64 pid 13584 session 1  C:\MT5_sensor\terminal64.exe
== F1 done == if candel done then marge sir
```

### D13 PASTED BACK — word for word (he pasted from the `app` line; two brain-side log lines came with it, not asked, nothing done with them)

```
D13 done, give Windows dry run command. app 5.284  sweeper 5.284  head b1d011f
log limit  app {json-file map[max-file:10 max-size:100m]}   sweeper {json-file map[max-file:10 max-size:100m]}
-- the three agent files this box now serves (sha256) --
  mt5-reporter.py 0cbc25e14d0dd4f721c07ab87de66f5e5801e376ec7db270f8a2f7dfc40b0ed1
  mt5-compare.py e75195d9685d10c1243382fc2df1da9e39f1b50a08237389dc32005e63ee9781
  mt5-fill.py de424ce3034c59e30f52c07e242c5195fbaac28eef2912ae53cb48972286ce06
fill-only rule in the running app: True
Traceback lines since the restart: app 0  sweeper 0
== D13 done ==
shyam@vmi3221804:/srv/brotherbot$ grep -F "DXY" /home/shyam/brain-v2/brain/logs/bias_push.log | tail -n 2 | cut -c1-300
[bias] DXY: served by broker symbol DXY_H7 (DATED CONTRACT — will roll)
[bias] 2026-12-16T13:00:07.870539+00:00 pushed=30 (XAUUSD, XAGUSD, USTEC, US30, EURUSD, USDJPY, BTCUSD, ETHUSD, XRPUSD, NVDA, AUDUSD, GBPUSD, NZDUSD, USDCAD, USDCHF, LTCUSD, AAPL, ANT, ADA, BNB, DOT, SOL, EURGBP, EURJPY, GBPJPY, US500, GER40, DXY, OIL, US10Y) resp={'ok': True, 'updated': 30, 'refuse
shyam@vmi3221804:/srv/brotherbot$
```

### BLOCK F2 — Windows, fetches the tool and DRY RUN, word for word

```
$w='de424ce3034c59e30f52c07e242c5195fbaac28eef2912ae53cb48972286ce06'; $c='e75195d9685d10c1243382fc2df1da9e39f1b50a08237389dc32005e63ee9781'; $d='C:\brotherbot'; "== F2: fetch the fill tool and DRY RUN it (no bar is sent; nothing changes on the platform) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $t=(schtasks /Query /TN BBRepair /V /FO LIST 2>&1 | Out-String); $hc=(Get-FileHash "$d\mt5_compare.py" -Algorithm SHA256).Hash.ToLower(); if($t -notmatch 'repair_run\.cmd'){ "STOPPED - the task BBRepair was not found, or it does not run repair_run.cmd. Nothing was written." } elseif($t -match '(?m)^Status:\s+Running'){ "STOPPED - BBRepair is RUNNING now. Nothing was written. Wait, then paste this line again." } elseif($hc -ne $c){ "STOPPED - mt5_compare.py is not the expected file ($hc). Nothing was written." } else { $f="$d\mt5_fill.py"; $n="$f.new"; Remove-Item $n -ErrorAction SilentlyContinue; try { Invoke-WebRequest 'https://app.signalmesh.dev/downloads/mt5-fill.py' -OutFile $n -UseBasicParsing -ErrorAction Stop } catch { 'download failed: '+$_.Exception.Message }; $got='NOT FETCHED'; if(Test-Path $n){ $got=(Get-FileHash $n -Algorithm SHA256).Hash.ToLower() }; if($got -ne $w){ Remove-Item $n -ErrorAction SilentlyContinue; "STOPPED - the fetched tool is not the expected file ($got). Nothing was saved, nothing was started." } else { Move-Item -Force $n $f; 'mt5_fill.py saved, sha256 matches'; $o="$d\fill_dry.txt"; $l=@('set PYTHONIOENCODING=utf-8','"C:\Program Files\Python311\python.exe" C:\brotherbot\mt5_fill.py --service BrotherBotReporter > C:\brotherbot\fill_dry.txt 2>&1'); Copy-Item "$d\repair_run.cmd" "$d\repair_run_before_F2.cmd" -Force; Remove-Item $o -ErrorAction SilentlyContinue; Set-Content -Encoding ASCII "$d\repair_run.cmd" $l; "== the run file now reads: ONE fill line, no --apply =="; Get-Content "$d\repair_run.cmd"; if((Get-Content "$d\repair_run.cmd" | Out-String) -match '--apply'){ "STOPPED - the word --apply is in the run file. NOT started." } else { schtasks /Run /TN BBRepair | Out-Null; "started; waiting until it has finished (20 minutes at most)"; Start-Sleep 5; $k=0; while(((schtasks /Query /TN BBRepair /FO LIST | Out-String) -match 'Running') -and $k -lt 240){ Start-Sleep 5; $k++ }; schtasks /Query /TN BBRepair /V /FO LIST | Select-String 'Status|Last Result' | ForEach-Object { $_.Line }; if(Test-Path $o){ $a=@(Get-Content -Encoding UTF8 $o); "== the dry run output, every line (cut at 300 characters; other signs shown as |) =="; $a | ForEach-Object { $s=((''+$_) -replace '[^\x20-\x7E]+','|'); $s.Substring(0,[Math]::Min(300,$s.Length)) }; 'lines: '+$a.Count } else { 'fill_dry.txt NOT THERE' } } } }; "== F2 done ==";
```

### F2 PASTED BACK — word for word

```
ount } else { 'fill_dry.txt NOT THERE' } } } }; "== F2 done ==";
== F2: fetch the fill tool and DRY RUN it (no bar is sent; nothing changes on the platform) ==
2026-12-16 13:30:14 UTC (this box)
mt5_fill.py saved, sha256 matches
== the run file now reads: ONE fill line, no --apply ==
set PYTHONIOENCODING=utf-8
"C:\Program Files\Python311\python.exe" C:\brotherbot\mt5_fill.py --service BrotherBotReporter > C:\brotherbot\fill_dry.txt 2>&1
started; waiting until it has finished (20 minutes at most)
Status:                               Ready
Last Result:                          0
== the dry run output, every line (cut at 300 characters; other signs shown as |) ==
mt5_fill 1.0.0 | sha256 de424ce3034c59e30f52c07e242c5195fbaac28eef2912ae53cb48972286ce06 | C:\brotherbot\mt5_fill.py
mt5_compare 1.1.3 | sha256 e75195d9685d10c1243382fc2df1da9e39f1b50a08237389dc32005e63ee9781
MODE: DRY RUN -- no bar is sent
settings taken from service BrotherBotReporter (names only): BB_API_KEY, BB_CANDLE_SYMBOLS, BB_CANDLE_TFS, BB_MT5_PATH, BB_PLATFORM_URL, BB_PUSH_CANDLES
reporter 1.13.0 | sha256 0cbc25e14d0dd4f721c07ab87de66f5e5801e376ec7db270f8a2f7dfc40b0ed1 | C:\brotherbot\mt5_reporter.py
platform https://app.signalmesh.dev | key set (never printed) | BB_MT5_PATH C:\Program Files\MetaTrader 5 IC Markets EU\terminal64.exe
attached to MT5 account 52834417 | server ICMarketsEU-Demo | broker calendar America/New_York+7h
31 symbol(s) | timeframes 1m,15m,1h,4h,1d | the newest 300 closed bars | and 2026-12-09 00:00:00 to 2026-12-15 23:59:59 UTC

== CLOCK WITNESS: newest closed 1m bar against three clocks ==
2026-12-16 14:30:28,481 INFO broker UTC offset detected: +2h (agreed by AAPL.NAS-24, ANT.NAS-24, AUDUSD, BNBUSD, BTCUSD, DE40, ETHUSD, EURGBP, EURJPY, EURUSD, GBPJPY, GBPUSD, LTCUSD, NVDA.NAS-24, NZDUSD, SOLUSD, US30, US500, USDCAD, USDCHF, USDJPY, UST10Y_H7, USTEC, VIX_F7, XAGUSD, XAUUSD, XRPUSD, X
  reporter's own detection: +2h; its calendar America/New_York+7h says +2h -> AGREE
  BTCUSD (24/7, platform BTC)
    MT5 raw server time of the newest closed 1m bar : 2026-12-16 15:29:00
    the reporter's conversion of it (UTC)           : 2026-12-16 13:29:00   -> the calendar applied +2h
    this machine's own UTC clock (third witness)    : 2026-12-16 13:30:28   -> the bar ended 28 s ago
    MT5's newest bar of all (position 0), converted : 2026-12-16 13:30:00   -> opened 28 s before the machine clock
    the live tick against the machine clock         : server is +2.00h from UTC
      pair TICK+MACHINE CLOCK vs REPORTER CALENDAR  : AGREE (+2h both)
      pair CONVERTED BARS vs MACHINE CLOCK          : AGREE (a live market: newest bar opened 28 s ago, newest closed bar ended 28 s ago)
    the platform's newest closed 1m bar (UTC)       : 2026-12-16 13:28:00   -> -60 s from the converted MT5 bar
      pair PLATFORM vs CONVERTED BAR                : AGREE (same bar, or within the push delay)
    => AGREE
  XTIUSD (FX, platform OIL)
    MT5 raw server time of the newest closed 1m bar : 2026-12-16 15:29:00
    the reporter's conversion of it (UTC)           : 2026-12-16 13:29:00   -> the calendar applied +2h
    this machine's own UTC clock (third witness)    : 2026-12-16 13:30:33   -> the bar ended 33 s ago
    MT5's newest bar of all (position 0), converted : 2026-12-16 13:30:00   -> opened 33 s before the machine clock
    the live tick against the machine clock         : server is +2.00h from UTC
      pair TICK+MACHINE CLOCK vs REPORTER CALENDAR  : AGREE (+2h both)
      pair CONVERTED BARS vs MACHINE CLOCK          : AGREE (a live market: newest bar opened 33 s ago, newest closed bar ended 33 s ago)
    the platform's newest closed 1m bar (UTC)       : 2026-12-16 13:28:00   -> -60 s from the converted MT5 bar
      pair PLATFORM vs CONVERTED BAR                : AGREE (same bar, or within the push delay)
    => AGREE
  CLOCK: AGREE  (24/7 BTCUSD AGREE; FX XTIUSD AGREE; reporter detection AGREE)

FILL-ONLY DOOR (one empty POST): OPEN -- this platform build stores a bar only where none is held

== SERIES WITH MISSING BARS (a series with none is counted, not printed) ==
XAUUSD>GOLD 1m | missing 57 | to fill 57 | left 0 | WOULD FILL
XAGUSD>SILVER 1m | missing 57 | to fill 57 | left 0 | WOULD FILL
XTIUSD>OIL 1m | missing 57 | to fill 57 | left 0 | WOULD FILL
BTCUSD>BTC 1m | missing 57 | to fill 57 | left 0 | WOULD FILL
ETHUSD>ETH 1m | missing 55 | to fill 55 | left 0 | WOULD FILL
XRPUSD>XRP 1m | missing 55 | to fill 55 | left 0 | WOULD FILL
LTCUSD>LTC 1m | missing 55 | to fill 55 | left 0 | WOULD FILL
SOLUSD>SOL 1m | missing 55 | to fill 55 | left 0 | WOULD FILL
ADAUSD>ADA 1m | missing 44 | to fill 44 | left 0 | WOULD FILL
BNBUSD>BNB 1m | missing 55 | to fill 55 | left 0 | WOULD FILL
DOTUSD>DOT 1m | missing 28 | to fill 28 | left 0 | WOULD FILL
US30 1m | missing 56 | to fill 56 | left 0 | WOULD FILL
USTEC>US100 1m | missing 56 | to fill 56 | left 0 | WOULD FILL
US500 1m | missing 56 | to fill 56 | left 0 | WOULD FILL
DE40>GER40 1m | missing 56 | to fill 56 | left 0 | WOULD FILL
VIX_F7>VIX 1m | missing 1180 | to fill 0 | left 1180 | NOTHING TO FILL
   left 1180: the comparison finds SHIFTED rows in this range: a clock question first
EURUSD 1m | missing 56 | to fill 56 | left 0 | WOULD FILL
GBPUSD 1m | missing 56 | to fill 56 | left 0 | WOULD FILL
USDJPY 1m | missing 56 | to fill 56 | left 0 | WOULD FILL
AUDUSD 1m | missing 56 | to fill 56 | left 0 | WOULD FILL
USDCAD 1m | missing 56 | to fill 56 | left 0 | WOULD FILL
USDCHF 1m | missing 56 | to fill 56 | left 0 | WOULD FILL
NZDUSD 1m | missing 56 | to fill 56 | left 0 | WOULD FILL
EURGBP 1m | missing 56 | to fill 56 | left 0 | WOULD FILL
EURJPY 1m | missing 56 | to fill 56 | left 0 | WOULD FILL
GBPJPY 1m | missing 56 | to fill 56 | left 0 | WOULD FILL
DXY_H7>DXY 1m | missing 2417 | to fill 2417 | left 0 | WOULD FILL
DXY_H7>DXY 15m | missing 64 | to fill 64 | left 0 | WOULD FILL
NVDA.NAS-24>NVDA 1m | missing 56 | to fill 56 | left 0 | WOULD FILL
ANT.NAS-24>ANT 1m | missing 52 | to fill 52 | left 0 | WOULD FILL
UST10Y_H7>UST10Y 1m | missing 6744 | to fill 6744 | left 0 | WOULD FILL
UST10Y_H7>UST10Y 15m | missing 356 | to fill 356 | left 0 | WOULD FILL
UST10Y_H7>UST10Y 1h | missing 186 | to fill 186 | left 0 | WOULD FILL
UST10Y_H7>UST10Y 4h | missing 197 | to fill 197 | left 0 | WOULD FILL
UST10Y_H7>UST10Y 1d | missing 53 | to fill 53 | left 0 | WOULD FILL

== SUMMARY ==
series 155 | with missing bars 35 | not read 0
bars: missing 12664 | to fill 11484 | left as they are 1180
DRY RUN: no bar was sent. An apply would send the 11484 bar(s) above
VERDICT: DRY RUN COMPLETE
lines: 81
== F2 done ==
```

### BLOCK F3 — Windows, APPLY, word for word

```
$w='de424ce3034c59e30f52c07e242c5195fbaac28eef2912ae53cb48972286ce06'; $c='e75195d9685d10c1243382fc2df1da9e39f1b50a08237389dc32005e63ee9781'; $d='C:\brotherbot'; "== F3: APPLY the fill (ADDS the missing bars to the platform; no held bar is changed) =="; $u=(Get-Date).ToUniversalTime(); $u.ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $s=$u.ToString('yyyyMMddTHHmmss'); $t=(schtasks /Query /TN BBRepair /V /FO LIST 2>&1 | Out-String); $hc=(Get-FileHash "$d\mt5_compare.py" -Algorithm SHA256).Hash.ToLower(); $hf='NOT THERE'; if(Test-Path "$d\mt5_fill.py"){ $hf=(Get-FileHash "$d\mt5_fill.py" -Algorithm SHA256).Hash.ToLower() }; if($t -notmatch 'repair_run\.cmd'){ "STOPPED - the task BBRepair was not found, or it does not run repair_run.cmd. Nothing was written." } elseif($t -match '(?m)^Status:\s+Running'){ "STOPPED - BBRepair is RUNNING now. Nothing was written. Wait, then paste this line again." } elseif($hc -ne $c -or $hf -ne $w){ "STOPPED - a tool file is not the expected one. Nothing was written. fill $hf compare $hc" } else { $o="$d\fill_apply_$s.txt"; $q="$d\fill_list_$s.csv"; $dry=@('set PYTHONIOENCODING=utf-8','"C:\Program Files\Python311\python.exe" C:\brotherbot\mt5_fill.py --service BrotherBotReporter > C:\brotherbot\fill_dry.txt 2>&1'); $l=@('set PYTHONIOENCODING=utf-8',('"C:\Program Files\Python311\python.exe" C:\brotherbot\mt5_fill.py --service BrotherBotReporter --apply --yes --list '+$q+' > '+$o+' 2>&1')); Copy-Item "$d\repair_run.cmd" "$d\repair_run_before_F3.cmd" -Force; Set-Content -Encoding ASCII "$d\repair_run.cmd" $l; "== the run file now reads: ONE fill line WITH --apply --yes =="; Get-Content "$d\repair_run.cmd"; schtasks /Run /TN BBRepair | Out-Null; "started; waiting until it has finished (40 minutes at most)"; Start-Sleep 5; $k=0; while(((schtasks /Query /TN BBRepair /FO LIST | Out-String) -match 'Running') -and $k -lt 480){ Start-Sleep 5; $k++ }; $e=(schtasks /Query /TN BBRepair /V /FO LIST | Out-String); $e -split "`r?`n" | Select-String 'Status|Last Result' | ForEach-Object { $_.Line }; if($e -match '(?m)^Status:\s+Running'){ "STILL RUNNING after 40 minutes: the run file was left as it is. Paste this." } else { Set-Content -Encoding ASCII "$d\repair_run.cmd" $dry; "the run file is back to the DRY line (no --apply): "+(-not ((Get-Content "$d\repair_run.cmd" | Out-String) -match '--apply')) }; if(Test-Path $o){ $a=@(Get-Content -Encoding UTF8 $o); "== the apply output: everything from the FILL-ONLY DOOR line on, plus MODE and CLOCK (cut at 300 characters; other signs shown as |) =="; $on=$false; foreach($x in $a){ $y=((''+$x) -replace '[^\x20-\x7E]+','|'); if($y -match '^FILL-ONLY DOOR'){ $on=$true }; if($on -or ($y -match '^MODE:|^\s+CLOCK:|^STOPPED|^attached')){ $y.Substring(0,[Math]::Min(300,$y.Length)) } }; 'lines in the file: '+$a.Count+'   file: '+$o } else { 'the output file is NOT THERE: '+$o }; if(Test-Path $q){ 'list of filled bars: '+$q+'   rows: '+(@(Get-Content $q).Count-1) } else { 'list of filled bars NOT THERE (nothing was filled, or the run did not finish)' } }; "== F3 done ==";
```

### F3 PASTED BACK — word for word (the summary; he asked whether the full report is needed: no)

```
== SUMMARY ==
series 155 | with missing bars 35 | not read 0
bars: missing 12664 | to fill 11484 | left as they are 1180
sent 11484 | filled and read back 11484 | already held 0 | refused by the value rule 0 | not sent 0 | NOT ACCOUNTED FOR 0
the 11484 filled bar(s) are listed in C:\brotherbot\fill_list_20261216T134503.csv
VERDICT: FILLED
lines in the file: 82   file: C:\brotherbot\fill_apply_20261216T134503.txt
list of filled bars: C:\brotherbot\fill_list_20261216T134503.csv   rows: 11484
== F3 done == do you need full report?
```

### BLOCK F4 — Windows, the daily task, word for word

```
$w='de424ce3034c59e30f52c07e242c5195fbaac28eef2912ae53cb48972286ce06'; $c='e75195d9685d10c1243382fc2df1da9e39f1b50a08237389dc32005e63ee9781'; $d='C:\brotherbot'; "== F4: the daily task fills first, then compares (CHANGES compare_daily.cmd; runs BBCompareDaily once as a test) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $t=(schtasks /Query /TN BBCompareDaily /V /FO LIST 2>&1 | Out-String); $r=(schtasks /Query /TN BBRepair /V /FO LIST 2>&1 | Out-String); $hc=(Get-FileHash "$d\mt5_compare.py" -Algorithm SHA256).Hash.ToLower(); $hf='NOT THERE'; if(Test-Path "$d\mt5_fill.py"){ $hf=(Get-FileHash "$d\mt5_fill.py" -Algorithm SHA256).Hash.ToLower() }; $old=@('set PYTHONIOENCODING=utf-8','"C:\Program Files\Python311\python.exe" C:\brotherbot\mt5_compare.py --service BrotherBotReporter --bars 300 --no-named-windows --past-days 7 --report > C:\brotherbot\compare_daily.txt 2>&1'); $new=@($old[0],'"C:\Program Files\Python311\python.exe" C:\brotherbot\mt5_fill.py --service BrotherBotReporter --apply --yes > C:\brotherbot\fill_daily.txt 2>&1',$old[1]); $cur=@(); if(Test-Path "$d\compare_daily.cmd"){ $cur=@(Get-Content "$d\compare_daily.cmd" | ForEach-Object { (''+$_).Trim() } | Where-Object { $_ -ne '' }) }; $go=$false; 'repair_run.cmd holds --apply: '+[bool]((Get-Content "$d\repair_run.cmd" -ErrorAction SilentlyContinue | Out-String) -match '--apply'); if($t -notmatch 'compare_daily\.cmd'){ "STOPPED - the task BBCompareDaily was not found, or it does not run compare_daily.cmd. Nothing was written." } elseif(($t -match '(?m)^Status:\s+Running') -or ($r -match '(?m)^Status:\s+Running')){ "STOPPED - BBCompareDaily or BBRepair is RUNNING now. Nothing was written. Wait, then paste this line again." } elseif($hc -ne $c -or $hf -ne $w){ "STOPPED - a tool file is not the expected one. Nothing was written. fill $hf compare $hc" } elseif(($cur -join '|') -eq ($new -join '|')){ 'compare_daily.cmd already holds the fill line: not written again'; $go=$true } elseif(($cur -join '|') -ne ($old -join '|')){ "STOPPED - compare_daily.cmd is not the file block F1 showed. Nothing was written. It reads:"; $cur } else { Copy-Item "$d\compare_daily.cmd" "$d\compare_daily_before_F4.cmd" -Force; Set-Content -Encoding ASCII "$d\compare_daily.cmd" $new; 'compare_daily.cmd written (the old one is kept as compare_daily_before_F4.cmd)'; $go=$true }; if($go){ "== compare_daily.cmd now reads =="; Get-Content "$d\compare_daily.cmd"; $fo="$d\fill_daily.txt"; $co="$d\compare_daily.txt"; Remove-Item $fo -ErrorAction SilentlyContinue; schtasks /Run /TN BBCompareDaily | Out-Null; "started the daily task once; waiting until it has finished (40 minutes at most)"; Start-Sleep 5; $k=0; while(((schtasks /Query /TN BBCompareDaily /FO LIST | Out-String) -match 'Running') -and $k -lt 480){ Start-Sleep 5; $k++ }; (schtasks /Query /TN BBCompareDaily /V /FO LIST | Out-String) -split "`r?`n" | Select-String 'Status|Last Run Time|Last Result|Next Run Time' | ForEach-Object { $_.Line }; "== the fill's output (MODE, CLOCK, and everything from the FILL-ONLY DOOR line on) =="; if(Test-Path $fo){ $on=$false; foreach($x in @(Get-Content -Encoding UTF8 $fo)){ $y=((''+$x) -replace '[^\x20-\x7E]+','|'); if($y -match '^FILL-ONLY DOOR'){ $on=$true }; if($on -or ($y -match '^MODE:|^\s+CLOCK:|^STOPPED')){ $y.Substring(0,[Math]::Min(300,$y.Length)) } } } else { 'fill_daily.txt NOT THERE' }; "== the comparison after it (summary lines only) =="; if(Test-Path $co){ 'compare_daily.txt written '+(Get-Item $co).LastWriteTimeUtc.ToString('yyyy-MM-dd HH:mm')+' UTC'; foreach($x in @(Get-Content -Encoding UTF8 $co)){ $y=((''+$x) -replace '[^\x20-\x7E]+','|'); if($y -match '^series |^bars compared |OVERALL VERDICT|^report:|^\s+CLOCK:'){ $y.Substring(0,[Math]::Min(300,$y.Length)) } } } else { 'compare_daily.txt NOT THERE' } }; "== F4 done ==";
```

### F4 PASTED BACK — word for word

```
F4 done, write note for terminal sir == F4: the daily task fills first, then compares (CHANGES compare_daily.cmd; runs BBCompareDaily once as a test) ==
2026-12-16 13:58:16 UTC (this box)
repair_run.cmd holds --apply: False
compare_daily.cmd written (the old one is kept as compare_daily_before_F4.cmd)
== compare_daily.cmd now reads ==
set PYTHONIOENCODING=utf-8
"C:\Program Files\Python311\python.exe" C:\brotherbot\mt5_fill.py --service BrotherBotReporter --apply --yes > C:\brotherbot\fill_daily.txt 2>&1
"C:\Program Files\Python311\python.exe" C:\brotherbot\mt5_compare.py --service BrotherBotReporter --bars 300 --no-named-windows --past-days 7 --report > C:\brotherbot\compare_daily.txt 2>&1
started the daily task once; waiting until it has finished (40 minutes at most)
Next Run Time:                        12/17/2026 3:10:00 AM
Status:                               Ready
Last Run Time:                        12/16/2026 2:58:17 PM
Last Result:                          1
== the fill's output (MODE, CLOCK, and everything from the FILL-ONLY DOOR line on) ==
MODE: APPLY -- bars MT5 holds and the platform does not WILL be added; no held bar is changed
  CLOCK: AGREE  (24/7 BTCUSD AGREE; FX XTIUSD AGREE; reporter detection AGREE)
FILL-ONLY DOOR (one empty POST): OPEN -- this platform build stores a bar only where none is held

== SERIES WITH MISSING BARS (a series with none is counted, not printed) ==
VIX_F7>VIX 1m | missing 1180 | to fill 0 | left 1180 | NOTHING TO FILL
   left 1180: the comparison finds SHIFTED rows in this range: a clock question first

== SUMMARY ==
series 155 | with missing bars 1 | not read 0
bars: missing 1180 | to fill 0 | left as they are 1180
sent 0 | filled and read back 0 | already held 0 | refused by the value rule 0 | not sent 0 | NOT ACCOUNTED FOR 0
VERDICT: NOTHING TO FILL
== the comparison after it (summary lines only) ==
compare_daily.txt written 2026-12-16 14:08 UTC
  CLOCK: AGREE  (24/7 BTCUSD AGREE; FX XTIUSD AGREE; reporter detection AGREE)
series 310 | MATCH 283 | DIFFERENCES 27 | NOT COMPARED 0
bars compared 304544 | identical 297327 | MISSING 1180 | EXTRA 422 | DIFFERENT 6034 | SHIFTED 3
OVERALL VERDICT: DIFFERENCES FOUND: 27 of 310 series differ
report: STORED by the platform as #15 | verdict DIFFERENCES FOUND | this tool's file is the one the platform serves
== F4 done ==
```

---

## 16 Dec 2026, 14:25 to 15:13 UTC — PR 208 OPEN, NOT MERGED · THE TERMINAL'S NOTE · "MAKE SOMETHING THAT NEW WINDOW CAN NOT MAKE MISTAKE": `docs/START_HERE.md`, ITS TEST, BLOCK S0

- **14:25 UTC:** the records above committed (`11c382a`), draft pull request 208, unsubscribed twice (the harness
  subscribed by itself after the first). Both `test` checks green (read 14:37 UTC).
- **14:37 UTC:** he pasted the F4 output a second time, ending "== F4 done == if all done then". The sentence stops
  there. NOT merged: "if all done then" is not the word. Asked in one line.
- **Owed from 14:25 and written here:** after the full suite (3067 passed, 50 skipped, 14:23 UTC) I re-ran, as a
  subset, the 22 test files that name the documents: 232 passed, 1 FAILED,
  `tests/test_control_page_5257.py::test_a_new_ea_signal_sends_one_watch_only_message_and_a_repost_sends_none`.
  The same file alone: 15 passed. In the full suite: passed. So it depends on which files run before it. Cause
  NOT LOOKED FOR. No product fault seen; a test-isolation item (OPEN_ITEMS).
- **His next message carried the Terminal window's note and one order** (word for word below). What the note says
  about us: the platform cut the Terminal's `terminal_evidence` text at 12,000 characters (GOLD sent 12,793, SILVER
  13,225). That is `TE_MAX_CHARS` in `app/services/ai_chart.py`: the text is cut and the turn is stamped
  `truncated` with `sent_chars`. Nothing wrong on this side; nothing changed. Terminal 2.36.0 on the box and
  2.36.1 merged are the Terminal window's words, not a paste we read.

### What was built on his order (no app code, no version change, nothing for the box)

Found first: the handoff a new window is told to read began with September's state, and its section 16 ("paste
this as the first message") described 5.200 and said "subscribe to it and END YOUR TURN", five weeks after he
forbade subscriptions. A window that followed the document would have broken his rule in its first hour.

- `docs/START_HERE.md`, one page (12.8 KB, limit 16 KB): why it exists; the first reply, step by step; his rules
  in his words; fifteen mistakes already made here; the state with who witnessed each line; what is open; block
  S0; the one-sentence first message.
- `tests/test_start_here.py`, 8 tests: the page's version line equals `app/version.py`; the page stays under the
  limit; his rules are on it word for word; it names the box's branch and never says to subscribe; S0 is one
  line, read-only by its own text, with no command that writes, no redirect to a file, and only `select`
  statements through the read-only helper; every repo path it names exists; CLAUDE.md and the handoff's first
  lines point at it and section 16 is marked SUPERSEDED. Shown to bite: seven bad edits (an `rm`, a redirect, an
  `update`, a stale version, the block on two lines, the page grown by 4 KB, a path that does not exist) each
  failed exactly one test. My first deny-list failed the good block: "platform --" contains "rm -"; the check
  now matches whole commands.
- `CLAUDE.md`: a section "NEW WINDOW: START HERE" with four of his rules, because CLAUDE.md is in every window's
  context without anyone pasting anything.
- Handoff: a STOP banner at the top; section 16's heading now says SUPERSEDED, do not paste.

### BLOCK S0 — Linux box, READ-ONLY, word for word (NOT given to him yet; NOT run on the box)

Parts taken from blocks that ran on the box: the version line and Traceback count (D13), the read-only `P()`
helper and the watcher rows (C1), the comparison rows (C2), the backup files (K6). Tested 15:11 UTC in the
stand-in (fake `docker` and `git`, local Postgres 16 with the two tables): empty tables; seeded rows (RED, AMBER
with no run, GREEN counted); database down (each part prints the error, the block goes on); a receipt naming
another dump (False, False). NOT TESTED: `docker compose ps --format` on the box's compose version (the same form
ran there in window R), `df` on the box. LAST.json's keys read from `scripts/backup.sh`, not guessed (my first
draft guessed a key `at`; the file has `finished`).

```
cd /srv/brotherbot && echo "== S0: the live state a new window starts from (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)" ; echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)" ; echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=120000" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "-- 2 the platform's watchers that are not GREEN --" ; w="$(P -Atc "select name || ' · ' || status || ' · ' || coalesce(to_char(last_run_at at time zone 'UTC','MM-DD HH24:MI'),'never') || ' UTC · ' || left(coalesce(detail,''), 200) from engineering_checks where status <> 'GREEN' order by status, name" 2>&1 | cut -c1-300)" ; echo "${w:-no row that is not GREEN (read the count on the next line before believing it)}" ; echo "watcher rows: $(P -Atc "select count(*) || '   GREEN ' || count(*) filter (where status='GREEN') || '   newest run ' || coalesce(to_char(max(last_run_at) at time zone 'UTC','MM-DD HH24:MI'),'none') || ' UTC' from engineering_checks" 2>&1 | cut -c1-160)" ; echo "-- 3 the newest three comparisons of MT5 against the platform --" ; echo "received (UTC) | login | series | differ | compared | missing | extra | different | shifted | clock" ; c="$(P -Atc "select to_char(received_at at time zone 'UTC','MM-DD HH24:MI') || ' | ' || mt5_login || ' | ' || series || ' | ' || n_differences || ' | ' || bars_compared || ' | ' || missing || ' | ' || extra || ' | ' || different || ' | ' || shifted || ' | ' || clock_status from compare_reports order by received_at desc limit 3" 2>&1 | cut -c1-200)" ; echo "${c:-NO ROWS in compare_reports}" ; echo "-- 4 the nightly backup and its off-server receipt --" ; /usr/bin/python3 -c $'import json,os\nr="backups/nightly"\ntry:\n    L=json.load(open(r+"/LAST.json"))\nexcept Exception as e:\n    print("LAST.json NOT READABLE:", type(e).__name__, str(e)[:120]); raise SystemExit(0)\nprint("last backup: file", os.path.basename(str(L.get("file"))), " bytes", L.get("bytes"), " ok", L.get("ok"), " finished", L.get("finished"), " reason", str(L.get("reason"))[:80])\ntry:\n    O=json.load(open(r+"/OFFSITE.json"))\nexcept Exception as e:\n    print("OFFSITE.json NOT READABLE:", type(e).__name__, str(e)[:120]); raise SystemExit(0)\nprint("off-server receipt: file", O.get("file"), " host", O.get("host"), " at", O.get("at"))\nprint("  the receipt names the last backup:", O.get("file")==os.path.basename(str(L.get("file"))), "  same sha256:", O.get("sha256")==L.get("sha256"))' 2>&1 | cut -c1-220 ; echo "-- 5 the last 24 hours --" ; echo "Traceback lines: app $(docker compose logs --since 24h app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 24h sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== S0 done =="
```

### THE TERMINAL WINDOW'S NOTE AND HIS ORDER — word for word

```
From the Terminal window, 16 Dec. Read your notes of 11:18, 12:22 and 14:16 UTC.
1. Your question on logs: the signalmesh-terminal container has had a log limit
   (max-size 20m, max-file 3) since Terminal 2.34.0. Witnessed on the box 15 Dec 21:22 UTC.
2. Terminal 2.36.0 is on the box (witnessed 16 Dec 10:38 UTC, 0 FAIL, 0 restarts).
3. Fault on my side, found in that paste: the terminal_evidence text was 12,793 (GOLD)
   and 13,225 (SILVER) chars, over your 12,000, so its end was cut.
   Terminal 2.36.1 is merged (head 5bfa4b7) and writes it shorter. On the box when Shyam runs it.
4. No polling added, no interval changed.
Nothing asked of you. so make something that new window can not make mistake sir
```

---

## 16 Dec 2026, 15:59 UTC — HIS 15-POINT "FINAL PRODUCTION GO-LIVE AUDIT" REQUEST ("can you give this report sort")

Answered with `docs/GO_LIVE_STATUS_2026-12-16.md`: a status against his 15 sections from evidence already held,
verdict NOT READY, two P0 (a restore never run; SSH password and root login as read 24 Nov). My first draft
named a third, DB-17, and called DB-06 and five more items open: wrong, read from an older register entry; the
entry of 1 Dec 23:35 UTC (DB-17 closed on the box) and CHANGELOG 5.240 corrected it before the report was given. Read for it today (repo only, no box paste): `requirements.txt` (12 lines, none
pinned), `docker-compose.yml` (seven services, each `restart: unless-stopped`), `app/security.py` (scrypt),
`scripts/backup_alert.py` and `app/services/sweeper.py` (the two alert paths found), `app/templates/public/`
(one `legal.html`), OPEN_ITEMS (restore drill "not run", audit register, `security_verify` 66/0 on 5.226, the
one-year read). Not done: any new test on a box, any scan, any load test. His request text is in the session
transcript; it is not copied here (about 9 KB).

---

## 16 Dec 2026, 16:10 to 16:33 UTC — HIS WORD "Start restore drill": REC-01 FIXED IN THE REPO, THE DRILL RUN FOR REAL IN A STAND-IN (DOCKER), BLOCKS R1, R2, R3

His question before it: "So solve the problem then give final pass report that is good idea?" Answered yes, one
item at a time, each with its own proof; some rows cannot become PASS from this window. Then his word above.

### What was found

- **The drill's container path had never run anywhere** (records: "the drill's container lines are untested").
  This container can run a docker daemon, so it ran here for real: a `db` service from the box's own image
  (`postgres:16-alpine`), the platform's real schema (122 tables, made by the app and `scripts.seed`), 9.9 million
  candle rows (1.9 GB), a dump made the way `scripts/backup.sh` makes it.
- **REC-01 (the drill prints FAIL for a good backup) did NOT reproduce in container mode: 4 runs of the unchanged
  script, 4 PASS.** The mechanism is real all the same and is now shown by a test: a `pg_restore` that ends 0
  before `cat` has written its last byte leaves `cat` dead of SIGPIPE, and `pipefail` turns that into exit 141.
  On the script as it was, `tests/test_restore_drill.py` fails 3 of 7; on the fixed script 7 pass. Whether the
  box would have hit it: NOT KNOWN.
- **Found by a hang-up sent in the middle of a restore:** the memory watchdog died and the restore went on
  without it until the step ended. Bash acts on a signal only after the running step; the watchdog's subshell
  had no such delay.

### What was changed (`scripts/restore_drill.sh`; no app code, no version)

1. The dump is the command's own stdin (`pg_restore ... < "$FILE"`), no pipe. The only status is pg_restore's.
2. A watchdog stop before the restore began is printed as ABORTED (exit 4), not as "FAIL — the scratch database
   could not be created".
3. HUP is trapped like INT and TERM, and the watchdog ignores HUP.

### Real runs here (docker 29.9.3, stand-in database)

| run | result |
|---|---|
| unchanged script, small and real schema, 4 times | PASS each time, nothing left behind |
| fixed script, good dump | PASS, counts equal to live, container and volume removed |
| dump cut at 60% | FAIL exit 1, removed |
| watchdog floor above what is free | ABORTED exit 4, removed |
| a container of that name exists | NOT STARTED exit 3, the other container untouched |
| 1.9 GB database through R2 | restored in 68 s, PASS; memory cap 768 MB, 1 CPU |
| hang-up mid-restore, before change 3 | watchdog gone, "interrupted" after the step, removed |
| hang-up mid-restore, after change 3 | watchdog kept writing (14 lines), "interrupted", removed |

NOT TESTED: the box itself (shared with other projects, about 10 GB of database, other disk); how long it takes
there is NOT KNOWN (68 s for 1.9 GB here says little about that box). The PASS line says "every table above is
present with rows" also when a table is empty both live and in the backup (0 and 0): wording left as it was.

### BLOCK R1 — Linux box, READ-ONLY, word for word (given 16:33 UTC)

Tested in the stand-in with real docker. Its "a drill is running" count read 1 once: it had matched my own
tool call, whose text held the script's name; from a clean call it reads 0, and 2 while a drill runs (the
script and its watchdog).

```
cd /srv/brotherbot && echo "== R1: before the restore drill (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC  (%A)' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)  app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)" ; echo "memory available: $(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo) MB (the drill starts only above 900 and stops itself under 350)   load $(cut -d' ' -f1-3 /proc/loadavg)" ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=120000" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "live database: $(P -Atc "select pg_size_pretty(pg_database_size(current_database())) || '  (' || pg_database_size(current_database())/1048576 || ' MB)'" 2>&1 | cut -c1-80)" ; r="$(docker info --format '{{.DockerRootDir}}' 2>/dev/null)" ; echo "disk where docker keeps its data (${r:-NOT READ, /var/lib/docker assumed}): $(df -Ph "${r:-/var/lib/docker}" 2>&1 | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; /usr/bin/python3 -c $'import json,os\nr="backups/nightly"\ntry:\n    L=json.load(open(r+"/LAST.json"))\nexcept Exception as e:\n    print("LAST.json NOT READABLE:", type(e).__name__, str(e)[:120]); raise SystemExit(0)\nf=os.path.basename(str(L.get("file")))\nprint("last backup: file", f, " bytes", L.get("bytes"), " ok", L.get("ok"), " finished", L.get("finished"))\nprint("  that file is on disk:", os.path.isfile(r+"/"+f), " its size:", os.path.getsize(r+"/"+f) if os.path.isfile(r+"/"+f) else "none")\nd=sorted(x for x in os.listdir(r) if x.endswith(".dump"))\nprint("  dumps in", r+":", len(d), " newest by name:", d[-1] if d else "none")' 2>&1 | cut -c1-220 ; echo "database image: $(docker inspect -f '{{.Config.Image}}' "$(docker compose ps -q db < /dev/null)" 2>&1 | cut -c1-80)" ; echo "a container named bb-restore-drill exists: $(docker ps -a --format '{{.Names}}' 2>&1 | grep -cx bb-restore-drill)   a drill is running: $(ps -eo args | grep -c '[b]ash scripts/restore_drill.sh')" ; echo "the drill script on this box feeds the dump without a pipe: $(grep -c 'pg_restore --no-owner --no-acl --exit-on-error -d drill < ' scripts/restore_drill.sh)   (0 = the script before the fix; R2 pulls the fixed one)" ; echo "earlier drill files in backups/drills: $(ls backups/drills 2>/dev/null | wc -l)" ; echo "== R1 done =="
```

### BLOCK R2 — Linux box, PULLS the fixed script and STARTS the drill, word for word (NOT given; needs the merge)

Tested: normal (pull, start, first lines); pasted again while a drill runs (STOPPED); wrong branch (STOPPED);
pull fails (STOPPED); pull brings no fix (STOPPED, no drill). The pull moves the checkout's files (documents,
tests, this script); no container is rebuilt or restarted, so the running app stays what it is.

```
cd /srv/brotherbot && echo "== R2: pull the fixed drill script and START the restore drill (the live database is only read; no service is restarted) ==" && date -u +'box clock %Y-%m-%d %H:%M:%S UTC' && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && [ "$(docker ps -a --format '{{.Names}}' | grep -cx bb-restore-drill)" = "0" ] && [ "$(ps -eo args | grep -c '[b]ash scripts/restore_drill.sh')" = "0" ] && echo "head before $(git rev-parse --short HEAD)" && git pull --ff-only && echo "head now $(git rev-parse --short HEAD)" && [ "$(grep -c 'pg_restore --no-owner --no-acl --exit-on-error -d drill < ' scripts/restore_drill.sh)" = "1" ] && mkdir -p backups/drills && o="backups/drills/run-$(date -u +%Y%m%d-%H%M%S).out" && { DRILL_TABLES="users signals trades candles audit_logs decision_events lane_observations mt5_accounts" nohup setsid bash scripts/restore_drill.sh > "$o" 2>&1 < /dev/null & } && sleep 30 && echo "-- the drill's first lines ($o) --" && cut -c1-200 "$o" && echo "== R2 done: the drill goes on by itself, also if this window closes; R3 reads its result ==" || echo "== R2 STOPPED: a check or a step above failed; if no line starting with [ is printed above, no drill was started =="
```

### BLOCK R3 — Linux box, READ-ONLY, the result, word for word (NOT given)

Tested while a drill ran and after it ended. My first version counted the line "without an error" as an error.

```
cd /srv/brotherbot && echo "== R3: the restore drill's result (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; o="$(ls -t backups/drills/run-*.out 2>/dev/null | head -n 1)" ; l="$(ls -t backups/drills/restore-drill-*.log 2>/dev/null | head -n 1)" ; echo "output file: ${o:-NONE}   log: ${l:-NONE}" ; [ -n "$o" ] && cut -c1-220 "$o" ; echo "-- a drill is running: $(ps -eo args | grep -c '[b]ash scripts/restore_drill.sh')   drill container: $(docker ps -a --format '{{.Names}} {{.Status}}' 2>&1 | grep '^bb-restore-drill' || echo none)   drill volume: $(docker volume ls -q 2>&1 | grep -c '^bb-restore-drill-data$')" ; [ -n "$l" ] && echo "-- memory lines in the log: $(grep -c ' watch ' "$l")   the last one: $(grep ' watch ' "$l" | tail -n 1 | cut -c1-120)" ; [ -n "$l" ] && echo "-- lines of the log that say error (the line 'without an error' is not counted): $(grep -i 'error' "$l" | grep -vc 'without an error')" && grep -i 'error' "$l" | grep -v 'without an error' | head -n 5 | cut -c1-200 ; echo "== R3 done =="
```

---

## 16 Dec 2026, 16:55 to 17:21 UTC — **THE RESTORE DRILL PASSED ON THE BOX**: last night's dump restored in 1,248 s without an error (R1, merge of 208, R2, R3)

| step | box clock (UTC) | what it showed |
|---|---|---|
| R1, his paste | 16:55:52 | branch and 5.284 as expected, head `b1d011f`; memory available 6,987 MB; load 2.99; live database 10,591 MB; docker disk 92 GB free of 193; last backup `brotherbot-20261215-2222.dump`, 1,337,656,054 bytes, ok True, on disk with the same size; 14 dumps; image `postgres:16-alpine`; no drill; old script |
| merge of pull request 208 | 16:57:08 | on his word with the R1 paste ("if done then marge"); both checks green on `3dccf07`; merge `3d742ab`. No file under `app/` differs from `b1d011f` |
| R2 | 16:58:08 by the drill's own first line | his message was "R2 done, give R3."; R2's own output was NOT pasted. That it ran is seen in R3: the output file `run-20261216-165808.out` and the fixed script's behaviour |
| R3, first paste | 17:01:20 | restoring since 16:58:16; container Up 3 minutes; memory available 6,863 MB (lowest 6,761); load 3.80; 0 error lines |
| R3, second paste | 17:20:31 | **restored in 1,248 s without an error; PASS**; container none, volume 0, no drill running; 84 memory lines, lowest 6,709 MB available; load 6.52 at the last memory line; 0 error lines |

### What stands

- **A real backup of production restores.** `brotherbot-20261215-2222.dump` (the nightly dump of 15 Dec, the same
  file the Windows box holds a copy of, sha256 `df18caf0…0cb4` by the K5 paste) was restored into a second
  PostgreSQL of the same image, with no network, in 20 min 48 s on one CPU and 768 MB.
- **It is the database it claims to be.** Rows in the backup beside rows live 19 hours later: users 5 / 5, signals
  34,618 / 35,169, trades 426 / 436, candles 4,251,056 / 4,287,289, audit_logs 501 / 555, decision_events 104,285
  / 107,943, lane_observations 484,611 / 495,295, mt5_accounts 3 / 3. Every table is a little lower in the
  backup or equal, never higher. Newest candle in the backup 22:21 UTC on 15 Dec; the file is dated 22:29.
- **What a PASS proves and what it does not.** It proves: the archive restores without one error, and eight
  tables hold the rows they should. It does not prove: that every one of the 122 tables was compared row by row;
  that the app starts on the restored database; a recovery on a NEW box (image, `.env`, volumes, DNS). The
  1,248 s is the restore step alone, not a recovery time for the whole system.
- **Cost on the box, seen:** load went from about 3.0 before to 3.8 after three minutes and 6.52 at the last
  memory line; memory available never went under 6,709 MB. The number of CPUs is NOT SEEN, so whether 6.5 is
  heavy for this box is NOT KNOWN. Whether candles or the sweeper were slowed during those 21 minutes: NOT LOOKED
  AT. The drill ran in the US session on a Wednesday; he chose the hour.
- **My numbers before the run:** I said the time on the box was NOT KNOWN and that the stand-in's rate (1.9 GB in
  68 s) "says little"; at that rate 10.6 GB would have been about 6 minutes, the box took 21. Disk wanted:
  said 14,792 MB, the drill printed 14,793.
- **REC-01 (audit) is closed:** the tool gave a true verdict on a good production backup. **The go-live blocker
  "a restore has never been proven" is closed**, with the limits above.

### R1 PASTED BACK — word for word

```
== R1: before the restore drill (READ-ONLY) ==
box clock 2026-12-16 16:55:52 UTC  (Wednesday)
branch claude/quirky-davinci-8wvfxd  head b1d011f  app 5.284
memory available: 6987 MB (the drill starts only above 900 and stops itself under 350)   load 2.99 2.89 2.86
live database: 10 GB  (10591 MB)
disk where docker keeps its data (/var/lib/docker): 92G free of 193G, 53% used
last backup: file brotherbot-20261215-2222.dump  bytes 1337656054  ok True  finished 2026-12-15T22:29:38Z
  that file is on disk: True  its size: 1337656054
  dumps in backups/nightly: 14  newest by name: brotherbot-20261215-2222.dump
database image: postgres:16-alpine
a container named bb-restore-drill exists: 0   a drill is running: 0
the drill script on this box feeds the dump without a pipe: 0   (0 = the script before the fix; R2 pulls the fixed one)
earlier drill files in backups/drills: 0
== R1 done == if done then marge
```

### R3 PASTED BACK, 17:01 UTC — word for word

```
== R3: the restore drill's result (READ-ONLY) ==
box clock 2026-12-16 17:01:20 UTC
output file: backups/drills/run-20261216-165808.out   log: backups/drills/restore-drill-20261216-1658.log
[16:58:08] RESTORE DRILL · file backups/nightly/brotherbot-20261215-2222.dump (1275 MB) · log /srv/brotherbot/backups/drills/restore-drill-20261216-1658.log
[16:58:08] memory available: 7005 MB (start needs 900, the watchdog stops the drill under 350) · load 3.05 2.84 2.84
[16:58:09] disk: 93645 MB free under /var/lib/docker; the restore wants about 14793 MB (live database 10591 MB × 1.3 + 1 GB)
[16:58:10] starting bb-restore-drill from postgres:16-alpine — no network, memory 768m, 1 CPU, its own volume
[16:58:16] restoring (this is the long step; the log gains a memory line every 15 s)
-- a drill is running: 2   drill container: bb-restore-drill Up 3 minutes   drill volume: 1
-- memory lines in the log: 13   the last one: [17:01:16] watch · memory available 6863 MB (lowest 6761) · load 3.80
-- lines of the log that say error (the line 'without an error' is not counted): 0
== R3 done ==
```

### R3 PASTED BACK, 17:20 UTC — word for word

```
== R3: the restore drill's result (READ-ONLY) ==
box clock 2026-12-16 17:20:31 UTC
output file: backups/drills/run-20261216-165808.out   log: backups/drills/restore-drill-20261216-1658.log
[16:58:08] RESTORE DRILL · file backups/nightly/brotherbot-20261215-2222.dump (1275 MB) · log /srv/brotherbot/backups/drills/restore-drill-20261216-1658.log
[16:58:08] memory available: 7005 MB (start needs 900, the watchdog stops the drill under 350) · load 3.05 2.84 2.84
[16:58:09] disk: 93645 MB free under /var/lib/docker; the restore wants about 14793 MB (live database 10591 MB × 1.3 + 1 GB)
[16:58:10] starting bb-restore-drill from postgres:16-alpine — no network, memory 768m, 1 CPU, its own volume
[16:58:16] restoring (this is the long step; the log gains a memory line every 15 s)
[17:19:04] restored in 1248 s without an error · lowest memory available during the drill: 6709 MB
  table               in the backup       live now
  users                           5              5
  signals                     34618          35169
  trades                        426            436
  candles                   4251056        4287289
  audit_logs                    501            555
  decision_events            104285         107943
  lane_observations          484611         495295
  mt5_accounts                    3              3
[17:19:20] newest candle in the backup: 2026-12-15 22:21 UTC · the file is dated 2026-12-15 22:29 UTC
[17:19:20] PASS — backups/nightly/brotherbot-20261215-2222.dump restores: every table above is present with rows. The drill's server and volume are being removed.
-- a drill is running: 0   drill container: none   drill volume: 0
-- memory lines in the log: 84   the last one: [17:19:06] watch · memory available 6838 MB (lowest 6709) · load 6.52
-- lines of the log that say error (the line 'without an error' is not counted): 0
== R3 done ==
```

## 16 Dec 2026, 17:36 to 18:18 UTC — **THE SECOND GO-LIVE BLOCKER CLOSED ON THE BOX: SSH PASSWORD LOGIN AND ROOT LOGIN ARE OFF** (H1, H2, H3 read; P1 his key; P2 key on the box; P3 key login witnessed; P4 the change; P3 again after it)

Order he agreed: restore drill (passed), then the SSH read. Everything below is his paste, word for word. No
address was printed by any block; the pastes were searched for an address before they were written here: none.

**What is now true, each with its witness:**

| Fact | Witness |
|---|---|
| Before: `permitrootlogin yes`, `passwordauthentication yes`; 3,768 failed passwords in 24 h (1,460 for root) | H1, 17:40:22 UTC |
| No sign of a break-in: every accepted login of 7 days was shyam, from his address, an earlier address of his, or the backup key | H2 17:44:33, H3 17:47:53, and his answer "Yes, all me" on the card |
| He logged in by PASSWORD himself (no key of his own on the box), so passwords could not simply be turned off | H1 (1 key, `signalmesh-backup`, limited) + H2 |
| His own key made on his PC, fingerprint `SHA256:5BtnD5hlpPttuE8SsHAU1+GXS6ytvLfKf4NU/PchM9U` | P1 paste, 17:58 UTC |
| Its public half added on the box; 2 key lines; old file copied first | P2, 18:01:58 UTC |
| A new window logged in BY THAT KEY | P3 second paste, login 18:11:15 UTC |
| `/etc/ssh/sshd_config.d/00-signalmesh.conf` written, ssh reloaded; the RUNNING server answers `Permission denied (publickey)` | P4, 18:14:32 UTC |
| A fresh login AFTER the change works by key; settings in force `permitrootlogin no`, `passwordauthentication no` | P3 third paste, login 18:16:28 UTC |

**NOT SEEN / NOT KNOWN, said plainly:**
- Tonight's backup pull (23:10 UTC) through the backup key after the change. It is a key login, so it is expected
  to work; it is NOT SEEN until block S0 / his receipt tomorrow.
- The provider's console for the box (the way in if his PC's key file is ever lost). Not seen, not tested.
- Whether his key has a passphrase. Not asked and must not be asked.
- Port 8443 is open outward and held by a `python` process (pid 604853 at 17:44 UTC) that is not the platform's
  and is not in ufw's list. Which program: NOT KNOWN. ufw's default policy: NOT SEEN.
- A reboot is wanted by updates (running kernel 6.8.0-147, 6.8.0-155 installed; the box is up 59 days). His word.
- fail2ban is active; its settings were not read.
- The Windows VPS: his sentence "Linux SSH - from windows cmd and windows VPS - windows google Chrome desktop
  sharing" is read (my reading) as: Linux by SSH from his PC's cmd; the Windows VPS by Chrome Remote Desktop.
  The 7-day log shows no password login from the VPS's address, only the backup key.

**Undo, if it is ever needed (his word; from a window that is already logged in):**
`sudo rm /etc/ssh/sshd_config.d/00-signalmesh.conf && sudo systemctl reload ssh.service`
The copy of the old key file is `/home/shyam/.ssh/authorized_keys.before-p2-20261216-180158`.

**How the blocks were tested here:** H1 to H3 and P3 with stand-in programs (fake `sudo`, `journalctl`,
`systemctl`, `ufw`, `ss`); P2 in a stand-in home folder, 5 cases; **P4 against a REAL sshd in this container set
up like his P3 paste** (Include at line 12, `PermitRootLogin yes` at line 42, `50-cloud-init.conf` yes, the `60-`
file no), 5 cases: a password window REFUSED and nothing written · reload fails → says the old settings are still
in force · real run → `(publickey,password)` before, `(publickey)` after, key login still works, root with a key
refused · second run ALREADY THERE · `sshd -t` fails → UNDONE, file removed. P1 was NOT TESTED (no Windows cmd
here) and was said so; it worked on his PC. NOT TESTED here: systemd's own reload with `ssh.socket` active; it
worked on the box (P4 paste).

**My errors in this stretch:** (1) P3's first paste came from his OLD window (login 16:55:45 by password): I had
written "in that new window" but he ran it where he was. The block answered correctly, `VERDICT: NO`, which is why
the verdict is taken from the box's log line for THIS window's address and source port, never from what was
intended. (2) "when all done sir" and "if done" were not read as the word to merge.

### BLOCK H1 (Linux, read-only) — given 17:36 UTC, word for word

```
cd /srv/brotherbot && echo "== H1: how this box can be logged in to, and what guards it (READ-ONLY; sudo may ask for your password on the terminal, never in chat) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "cpus $(nproc)   $(uptime | sed 's/^ *//' | cut -c1-90)" ; s="$(sudo sshd -T 2>&1)" ; echo "-- 1 sshd, the settings in force --" ; if echo "$s" | grep -qi '^passwordauthentication ' ; then echo "$s" | grep -iE '^(port|passwordauthentication|permitrootlogin|pubkeyauthentication|kbdinteractiveauthentication|permitemptypasswords|maxauthtries|allowusers|allowgroups|authenticationmethods) ' ; else echo "NOT READ: $(echo "$s" | head -n 2 | cut -c1-160)" ; fi ; echo "-- 2 keys that may log in (type and name only; the key and any address are not printed) --" ; for f in /home/shyam/.ssh/authorized_keys /root/.ssh/authorized_keys ; do if k="$(sudo cat "$f" 2>/dev/null)" ; then echo "$f: $(echo "$k" | grep -cE '(ssh-|ecdsa-|sk-)') key line(s)" ; echo "$k" | awk '{ for (i = 1; i <= NF; i++) if ($i ~ /^(ssh-|ecdsa-|sk-)/) { r = ($1 ~ /^(ssh-|ecdsa-|sk-)/) ? "no limits" : "limited (from/command)" ; print "   " $i "  name: " ((i + 2 <= NF) ? $(i + 2) : "none") "  " r ; break } }' | cut -c1-120 ; else echo "$f: NOT READ, or there is no such file" ; fi ; done ; echo "-- 3 login attempts in the last 24 hours (counts only) --" ; j="$(sudo journalctl -u ssh -u sshd --since '24 hours ago' --no-pager 2>&1)" ; echo "log lines read: $(echo "$j" | grep -c .)   failed password: $(echo "$j" | grep -c 'Failed password')   of them for root: $(echo "$j" | grep -c 'Failed password for root')   invalid user: $(echo "$j" | grep -c 'Invalid user')   accepted by password: $(echo "$j" | grep -c 'Accepted password')   accepted by key: $(echo "$j" | grep -c 'Accepted publickey')" ; [ "$(echo "$j" | grep -c .)" -lt 3 ] && echo "   the log said: $(echo "$j" | head -n 1 | cut -c1-140)" ; echo "-- 4 guards --" ; echo "fail2ban: $(systemctl is-active fail2ban 2>&1 | head -n 1)   firewall (ufw): $(sudo ufw status 2>&1 | head -n 1 | cut -c1-60)   automatic security updates: $(systemctl is-enabled unattended-upgrades 2>&1 | head -n 1)   reboot wanted by an update: $( [ -f /var/run/reboot-required ] && echo yes || echo no )" ; echo "-- 5 ports that listen on an address other than this box itself --" ; ss -tlnH 2>&1 | awk '$4 !~ /^(127\.|\[::1\])/ { print $4 }' | sed 's/.*://' | sort -n | uniq | tr '\n' ' ' | cut -c1-200 ; echo ; echo "== H1 done =="
```

### H1 PASTED BACK — word for word

```
done =="
== H1: how this box can be logged in to, and what guards it (READ-ONLY; sudo may ask for your password on the terminal, never in chat) ==
box clock 2026-12-16 17:40:22 UTC
cpus 6   18:40:22 up 59 days,  4:38,  1 user,  load average: 2.12, 2.45, 3.25
[sudo] password for shyam:
-- 1 sshd, the settings in force --
port 22
maxauthtries 6
permitrootlogin yes
pubkeyauthentication yes
passwordauthentication yes
kbdinteractiveauthentication no
permitemptypasswords no
authenticationmethods any
-- 2 keys that may log in (type and name only; the key and any address are not printed) --
/home/shyam/.ssh/authorized_keys: 1 key line(s)
   ssh-ed25519  name: signalmesh-backup  limited (from/command)
/root/.ssh/authorized_keys: 0 key line(s)
-- 3 login attempts in the last 24 hours (counts only) --
log lines read: 17186   failed password: 3768   of them for root: 1460   invalid user: 2213   accepted by password: 10   accepted by key: 11
-- 4 guards --
fail2ban: active   firewall (ufw): Status: active   automatic security updates: enabled   reboot wanted by an update: yes
-- 5 ports that listen on an address other than this box itself --
22 80 443 8443

== H1 done ==
```

### BLOCK H2 (Linux, read-only) — word for word

```
cd /srv/brotherbot && echo "== H2: who was let in during the last 7 days, and what the firewall lets through (READ-ONLY; no address is printed) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; me="${SSH_CLIENT%% *}" ; w="$(sudo cat /home/shyam/.ssh/authorized_keys 2>/dev/null | grep -o 'from="[^"]*"' | head -n 1 | cut -d'"' -f2)" ; echo "this session came in over ssh: $( [ -n "$me" ] && echo yes || echo NO, so no login can be matched to it )   the backup key is limited to an address: $( [ -n "$w" ] && echo yes || echo NOT READ )" ; j="$(sudo journalctl -u ssh -u sshd --since '7 days ago' --no-pager 2>&1)" ; echo "log lines read: $(echo "$j" | grep -c .)   first line dated: $(echo "$j" | grep -m 1 'sshd' | cut -c1-15)" ; echo "-- 1 accepted logins: count x user, method, where from --" ; echo "$j" | awk -v me="$me" -v w="$w" '/Accepted (password|publickey)/ { m = "?"; u = "?"; a = "?"; for (i = 1; i <= NF; i++) if ($i == "Accepted") { m = $(i + 1); u = $(i + 3); a = $(i + 5) } ; src = (me != "" && a == me) ? "from the address of this session" : ((w != "" && index(w, a) > 0) ? "from the address the backup key is limited to" : "from ANOTHER address") ; c[u " by " m " " src]++ ; if (src == "from ANOTHER address") o[a] = 1 } END { n = 0 ; for (k in c) { print "  " c[k] " x " k ; n++ } ; if (n == 0) print "  no accepted login found in the log" ; d = 0 ; for (a in o) d++ ; print "different OTHER addresses: " d }' ; echo "-- 2 the firewall's rules (addresses masked) --" ; sudo ufw status 2>&1 | grep -v '^$' | sed -E 's/[0-9]{1,3}(\.[0-9]{1,3}){3}(\/[0-9]+)?/<address>/g' | head -n 30 | cut -c1-110 ; echo "-- 3 what holds port 8443 --" ; p="$(sudo ss -tlnpH 2>&1 | grep -E ':8443 ' | grep -o 'users:.*' | head -n 2 | cut -c1-100)" ; echo "${p:-NOT READ, or nothing listens on 8443}" ; echo "-- 4 the update that wants a reboot --" ; echo "packages named: $( { cat /var/run/reboot-required.pkgs 2>/dev/null | sort -u | tr '\n' ' ' ; } | cut -c1-200)" ; echo "running kernel: $(uname -r)" ; echo "== H2 done =="
```

### H2 PASTED BACK — word for word

```
== H2: who was let in during the last 7 days, and what the firewall lets through (READ-ONLY; no address is printed) ==
box clock 2026-12-16 17:44:33 UTC
this session came in over ssh: yes   the backup key is limited to an address: yes
log lines read: 129468   first line dated: Dec 09 18:44:47
-- 1 accepted logins: count x user, method, where from --
  14 x shyam by password from the address of this session
  11 x shyam by publickey from the address the backup key is limited to
  7 x shyam by password from ANOTHER address
different OTHER addresses: 1
-- 2 the firewall's rules (addresses masked) --
Status: active
To                         Action      From
--                         ------      ----
Nginx Full                 ALLOW       Anywhere
OpenSSH                    ALLOW       Anywhere
Nginx Full (v6)            ALLOW       Anywhere (v6)
OpenSSH (v6)               ALLOW       Anywhere (v6)
-- 3 what holds port 8443 --
users:(("python",pid=604853,fd=16))
-- 4 the update that wants a reboot --
packages named: dbus libc6 linux-base linux-image-6.8.0-149-generic linux-image-6.8.0-151-generic linux-image-6.8.0-155-generic
running kernel: 6.8.0-147-generic
== H2 done ==
```

### BLOCK H3 (Linux, read-only) — word for word

```
cd /srv/brotherbot && echo "== H3: when the logins from the OTHER address happened (READ-ONLY; no address is printed) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; me="${SSH_CLIENT%% *}" ; w="$(sudo cat /home/shyam/.ssh/authorized_keys 2>/dev/null | grep -o 'from="[^"]*"' | head -n 1 | cut -d'"' -f2)" ; j="$(sudo journalctl --utc -u ssh -u sshd --since '7 days ago' --no-pager 2>&1)" ; echo "log lines read: $(echo "$j" | grep -c .)   accepted logins in them: $(echo "$j" | grep -cE 'Accepted (password|publickey)')" ; echo "-- every accepted login that came from neither this session's address nor the backup key's --" ; echo "$j" | awk -v me="$me" -v w="$w" '/Accepted (password|publickey)/ { m = "?"; u = "?"; a = "?"; for (i = 1; i <= NF; i++) if ($i == "Accepted") { m = $(i + 1); u = $(i + 3); a = $(i + 5) } ; d = $1 " " $2 ; if (me != "" && a == me) { s[d]++ } else if (w != "" && index(w, a) > 0) { b[d]++ } else { n++ ; split(a, x, ".") ; split(me, y, ".") ; h = (a ~ /:/ || me ~ /:/) ? "not comparable (IPv6)" : ((x[1] == y[1] && x[2] == y[2]) ? "yes" : "no") ; print "  " d " " substr($3, 1, 5) " UTC   " u " by " m "   same network as this session (first two numbers equal): " h } } END { if (n == 0) print "  none" ; printf "logins from the address of this session, per day:" ; for (k in s) printf "  %s: %d", k, s[k] ; print "" ; printf "logins with the backup key, per day:" ; for (k in b) printf "  %s: %d", k, b[k] ; print "" }' ; echo "logged in right now: $(who | awk '{print $1}' | sort | uniq -c | tr '\n' ' ')" ; echo "== H3 done =="
```

### H3 PASTED BACK — word for word

```
== H3: when the logins from the OTHER address happened (READ-ONLY; no address is printed) ==
box clock 2026-12-16 17:47:53 UTC
log lines read: 129438   accepted logins in them: 32
-- every accepted login that came from neither this session's address nor the backup key's --
  Dec 09 18:04 UTC   shyam by password   same network as this session (first two numbers equal): yes
  Dec 10 14:47 UTC   shyam by password   same network as this session (first two numbers equal): yes
  Dec 10 15:57 UTC   shyam by password   same network as this session (first two numbers equal): yes
  Dec 10 17:10 UTC   shyam by password   same network as this session (first two numbers equal): yes
  Dec 10 22:31 UTC   shyam by password   same network as this session (first two numbers equal): yes
  Dec 10 23:46 UTC   shyam by password   same network as this session (first two numbers equal): yes
  Dec 11 00:31 UTC   shyam by password   same network as this session (first two numbers equal): yes
logins from the address of this session, per day:  Dec 16: 4  Dec 12: 3  Dec 15: 7
logins with the backup key, per day:  Dec 16: 11
logged in right now:       1 shyam
== H3 done ==
```

His answers: on the card, for the 7 logins from the other address: "Yes, all me". In chat: "Linux SSH - from
windows cmd and windows VPS - windows google Chrome desktop sharing".

### BLOCK P1 (HIS OWN PC, Windows cmd; NOT TESTED here) — word for word

```
(if not exist "%USERPROFILE%\.ssh" mkdir "%USERPROFILE%\.ssh") & (if not exist "%USERPROFILE%\.ssh\id_ed25519" ssh-keygen -t ed25519 -f "%USERPROFILE%\.ssh\id_ed25519" -C shyam-own-pc) & echo == the public key, safe to paste == & type "%USERPROFILE%\.ssh\id_ed25519.pub" & echo == P1 done ==
```

### P1 PASTED BACK — word for word (a public key and a fingerprint are not secrets)

```
Generating public/private ed25519 key pair.
Enter passphrase (empty for no passphrase):
Enter same passphrase again:
Your identification has been saved in C:\Users\sabuj\.ssh\id_ed25519
Your public key has been saved in C:\Users\sabuj\.ssh\id_ed25519.pub
The key fingerprint is:
SHA256:5BtnD5hlpPttuE8SsHAU1+GXS6ytvLfKf4NU/PchM9U shyam-own-pc
The key's randomart image is:
+--[ED25519 256]--+
|        o.o...   |
|       . + ... . |
|      . = o . * .|
|       = O   = =E|
|        S = . = .|
|         * B * .o|
|        . + O = +|
|           * o..o|
|          ..=+oo.|
+----[SHA256]-----+
== the public key, safe to paste ==
ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIEYY38jINZKQFOIWYrk/5J9ukEHK+0U2uYX+LFP0R01Z shyam-own-pc
== P1 done ==c
```

### BLOCK P2 (Linux, WRITES one line to shyam's `authorized_keys`) — word for word

```
cd /srv/brotherbot && echo "== P2: add your own PC's public key for shyam (WRITES one line; nothing is removed) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; K='ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIEYY38jINZKQFOIWYrk/5J9ukEHK+0U2uYX+LFP0R01Z shyam-own-pc' ; f="$HOME/.ssh/authorized_keys" ; if [ "$(id -un)" != shyam ] ; then echo "REFUSED: you are $(id -un), not shyam. Nothing written." ; elif [ ! -f "$f" ] ; then echo "REFUSED: $f is not there. Nothing written." ; elif [ "$(printf '%s\n' "$K" | ssh-keygen -l -f - 2>/dev/null | cut -d' ' -f2)" != 'SHA256:5BtnD5hlpPttuE8SsHAU1+GXS6ytvLfKf4NU/PchM9U' ] ; then echo "REFUSED: the key in this block is not the key of your P1 paste. Nothing written." ; elif grep -qF 'AAAAC3NzaC1lZDI1NTE5AAAAIEYY38jINZKQFOIWYrk/5J9ukEHK+0U2uYX+LFP0R01Z' "$f" ; then echo "ALREADY THERE: nothing written." ; else b="$(grep -c . "$f")" ; c="$f.before-p2-$(date -u +%Y%m%d-%H%M%S)" ; if cp -p "$f" "$c" ; then [ -n "$(tail -c 1 "$f")" ] && echo >> "$f" ; printf '%s\n' "$K" >> "$f" ; echo "WRITTEN. key lines before: $b   after: $(grep -c . "$f")   copy of the old file: $(basename "$c")" ; else echo "REFUSED: could not copy the old file first. Nothing written." ; fi ; fi ; echo "-- the keys in the file now (size, fingerprint, name):" ; ssh-keygen -l -f "$f" 2>&1 | cut -c1-120 ; echo "-- owner and mode (wanted: shyam 600 for the file, shyam 700 for the folder): $(stat -c '%U %a' "$f" 2>&1)   $(stat -c '%U %a' "$HOME/.ssh" 2>&1)" ; echo "== P2 done =="
```

### P2 PASTED BACK — word for word

```
== P2: add your own PC's public key for shyam (WRITES one line; nothing is removed) ==
box clock 2026-12-16 18:01:58 UTC
WRITTEN. key lines before: 1   after: 2   copy of the old file: authorized_keys.before-p2-20261216-180158
-- the keys in the file now (size, fingerprint, name):
256 SHA256:1JvOj2aAF0lTFK4DsQ73j+KY/5kCSaPWiB24sAcObOM signalmesh-backup (ED25519)
256 SHA256:5BtnD5hlpPttuE8SsHAU1+GXS6ytvLfKf4NU/PchM9U shyam-own-pc (ED25519)
-- owner and mode (wanted: shyam 600 for the file, shyam 700 for the folder): shyam 600   shyam 700
== P2 done == when all done sir
```

### BLOCK P3 (Linux, read-only) — word for word; run three times

```
cd /srv/brotherbot && echo "== P3: did THIS login use your own key, and what P4 has to change (READ-ONLY; sudo may ask for your password on the terminal, never in chat) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; me="${SSH_CLIENT%% *}" ; p="$(echo "$SSH_CLIENT" | cut -s -d' ' -f2)" ; j="$(sudo journalctl --utc -u ssh -u sshd --since '6 hours ago' --no-pager 2>&1)" ; l="$(echo "$j" | grep -E 'Accepted (password|publickey) for ' | grep -F " from $me port $p " | tail -n 1)" ; echo "-- 1 this window's own login --" ; if [ -z "$me" ] || [ -z "$p" ] ; then echo "NOT KNOWN: this window does not say where it came from (SSH_CLIENT is empty)" ; elif [ -z "$l" ] ; then echo "NOT FOUND in the log. log lines read: $(echo "$j" | grep -c .)   the log said: $(echo "$j" | head -n 1 | cut -c1-120 | sed -E 's/[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+/ADDRESS/g')" ; else m="$(echo "$l" | sed -E 's/.*Accepted ([a-z]+) for ([^ ]+) from .*/\2 by \1/')" ; fp="$(echo "$l" | grep -o 'SHA256:[^ ]*' | tail -n 1)" ; echo "at $(echo "$l" | awk '{print $1, $2, substr($3, 1, 8)}') UTC: $m   key: ${fp:-none}" ; case "$l" in *"Accepted publickey for shyam "*"SHA256:5BtnD5hlpPttuE8SsHAU1+GXS6ytvLfKf4NU/PchM9U"*) echo "VERDICT: YES - this window logged in with your own PC's key" ;; *"Accepted password for "*) echo "VERDICT: NO - this window logged in with the PASSWORD. P4 must NOT be run." ;; *) echo "VERDICT: NO - a different key or user. P4 must NOT be run." ;; esac ; fi ; echo "-- 2 sshd, the settings in force --" ; s="$(sudo sshd -T 2>&1)" ; if echo "$s" | grep -qi '^passwordauthentication ' ; then echo "$s" | grep -iE '^(passwordauthentication|permitrootlogin|pubkeyauthentication|kbdinteractiveauthentication|usepam|authenticationmethods) ' | tr '\n' ';' ; echo ; else echo "NOT READ: $(echo "$s" | head -n 2 | cut -c1-160)" ; fi ; echo "-- 3 where they are set (file:line; the first file that sets a word wins) --" ; echo "files in /etc/ssh/sshd_config.d: $(ls /etc/ssh/sshd_config.d 2>&1 | tr '\n' ' ')" ; sudo grep -HnEi '^[[:space:]]*(passwordauthentication|permitrootlogin|kbdinteractiveauthentication|challengeresponseauthentication|authenticationmethods|include|match)[[:space:]]' /etc/ssh/sshd_config /etc/ssh/sshd_config.d/*.conf 2>&1 | sed -E 's/[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+/ADDRESS/g' | cut -c1-140 ; echo "-- 4 the service --" ; for u in ssh.service ssh.socket sshd.service ; do printf '%s: %s   ' "$u" "$(systemctl is-active "$u" 2>&1 | head -n 1)" ; done ; echo ; echo "== P3 done =="
```

### P3 PASTED BACK, first time, from the OLD window — word for word

```
done =="
== P3: did THIS login use your own key, and what P4 has to change (READ-ONLY; sudo may ask for your password on the terminal, never in chat) ==
box clock 2026-12-16 18:05:23 UTC
[sudo] password for shyam:
-- 1 this window's own login --
at Dec 16 16:55:45 UTC: shyam by password   key: none
VERDICT: NO - this window logged in with the PASSWORD. P4 must NOT be run.
-- 2 sshd, the settings in force --
usepam yes;permitrootlogin yes;pubkeyauthentication yes;passwordauthentication yes;kbdinteractiveauthentication no;authenticationmethods any;
-- 3 where they are set (file:line; the first file that sets a word wins) --
files in /etc/ssh/sshd_config.d: 50-cloud-init.conf 60-cloudimg-settings.conf
/etc/ssh/sshd_config:12:Include /etc/ssh/sshd_config.d/*.conf
/etc/ssh/sshd_config:42:PermitRootLogin yes
/etc/ssh/sshd_config:71:KbdInteractiveAuthentication no
/etc/ssh/sshd_config.d/50-cloud-init.conf:1:PasswordAuthentication yes
/etc/ssh/sshd_config.d/60-cloudimg-settings.conf:1:PasswordAuthentication no
-- 4 the service --
ssh.service: active   ssh.socket: active   sshd.service: inactive
== P3 done ==
```

### P3 PASTED BACK, second time, from a NEW window, before the change — word for word

```
== P3: did THIS login use your own key, and what P4 has to change (READ-ONLY; sudo may ask for your password on the terminal, never in chat) ==
box clock 2026-12-16 18:11:23 UTC
[sudo] password for shyam:
-- 1 this window's own login --
at Dec 16 18:11:15 UTC: shyam by publickey   key: SHA256:5BtnD5hlpPttuE8SsHAU1+GXS6ytvLfKf4NU/PchM9U
VERDICT: YES - this window logged in with your own PC's key
-- 2 sshd, the settings in force --
usepam yes;permitrootlogin yes;pubkeyauthentication yes;passwordauthentication yes;kbdinteractiveauthentication no;authenticationmethods any;
-- 3 where they are set (file:line; the first file that sets a word wins) --
files in /etc/ssh/sshd_config.d: 50-cloud-init.conf 60-cloudimg-settings.conf
/etc/ssh/sshd_config:12:Include /etc/ssh/sshd_config.d/*.conf
/etc/ssh/sshd_config:42:PermitRootLogin yes
/etc/ssh/sshd_config:71:KbdInteractiveAuthentication no
/etc/ssh/sshd_config.d/50-cloud-init.conf:1:PasswordAuthentication yes
/etc/ssh/sshd_config.d/60-cloudimg-settings.conf:1:PasswordAuthentication no
-- 4 the service --
ssh.service: active   ssh.socket: active   sshd.service: inactive
== P3 done ==
```

### BLOCK P4 (Linux, WRITES one new file and reloads ssh) — word for word

```
cd /srv/brotherbot && echo "== P4: turn OFF password login and root login over SSH (WRITES one new file and reloads ssh; windows that are open stay open) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; D=/etc/ssh/sshd_config.d/00-signalmesh.conf ; me="${SSH_CLIENT%% *}" ; p="$(echo "$SSH_CLIENT" | cut -s -d' ' -f2)" ; l="$(sudo journalctl --utc -u ssh -u sshd --since '6 hours ago' --no-pager 2>&1 | grep -E 'Accepted (password|publickey) for ' | grep -F " from $me port $p " | tail -n 1)" ; probe() { ssh -o BatchMode=yes -o PubkeyAuthentication=no -o PreferredAuthentications=password,keyboard-interactive -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ConnectTimeout=8 shyam@localhost true 2>&1 | tail -n 1 | cut -c1-120 ; } ; case "$l" in *"Accepted publickey for shyam "*"SHA256:5BtnD5hlpPttuE8SsHAU1+GXS6ytvLfKf4NU/PchM9U"*) k=yes ;; *) k=no ;; esac ; if [ -z "$me" ] || [ -z "$p" ] || [ "$k" != yes ] ; then echo "REFUSED: this window did not log in with your own PC's key. Nothing written, nothing reloaded." ; elif sudo test -e "$D" ; then echo "ALREADY THERE: $D exists. Nothing written, nothing reloaded." ; else echo "before: asked for a password login, the server answered: $(probe)" ; printf '%s\n' '# SignalMesh, 16 Dec 2026: no password login and no root login over SSH.' '# Undo: remove this file, then: sudo systemctl reload ssh.service' 'PasswordAuthentication no' 'PermitRootLogin no' | sudo tee "$D" > /dev/null ; sudo chmod 600 "$D" ; t="$(sudo sshd -t 2>&1)" ; tr=$? ; s="$(sudo sshd -T 2>&1)" ; if [ "$tr" != 0 ] || ! echo "$s" | grep -qix 'passwordauthentication no' || ! echo "$s" | grep -qix 'permitrootlogin no' ; then sudo rm -f "$D" ; echo "UNDONE: the new file did not give the wanted settings. It is removed and ssh was NOT reloaded. sshd said: $(echo "$t" | head -n 2 | cut -c1-160)" ; elif r="$(sudo systemctl reload ssh.service 2>&1)" ; then sleep 2 ; echo "WRITTEN and RELOADED." ; else echo "WRITTEN, but the RELOAD FAILED, so the old settings are still in force: $(echo "$r" | head -n 2 | cut -c1-160)" ; fi ; fi ; echo "-- the state now --" ; echo "the new file: $(sudo cat "$D" 2>&1 | grep -v '^#' | tr '\n' ';')" ; echo "settings the files give: $(sudo sshd -T 2>&1 | grep -iE '^(passwordauthentication|permitrootlogin|pubkeyauthentication|kbdinteractiveauthentication) ' | tr '\n' ';')" ; a="$(probe)" ; echo "asked the RUNNING server for a password login, it answered: $a" ; case "$a" in *assword*) echo "VERDICT: passwords are STILL accepted" ;; *"Permission denied (publickey)"*) echo "VERDICT: OFF - the running server accepts a key only" ;; *) echo "VERDICT: NOT KNOWN - the answer is neither of the two expected" ;; esac ; echo "ssh.service: $(systemctl is-active ssh.service 2>&1 | head -n 1)   key lines for shyam (wanted 2): $(grep -c . "$HOME/.ssh/authorized_keys" 2>&1)" ; echo "== P4 done =="
```

### P4 PASTED BACK — word for word

```
this new window - == P4: turn OFF password login and root login over SSH (WRITES one new file and reloads ssh; windows that are open stay open) ==
box clock 2026-12-16 18:14:32 UTC
before: asked for a password login, the server answered: shyam@localhost: Permission denied (publickey,password).
WRITTEN and RELOADED.
-- the state now --
the new file: PasswordAuthentication no;PermitRootLogin no;
settings the files give: permitrootlogin no;pubkeyauthentication yes;passwordauthentication no;kbdinteractiveauthentication no;
asked the RUNNING server for a password login, it answered: shyam@localhost: Permission denied (publickey).
VERDICT: OFF - the running server accepts a key only
ssh.service: active   key lines for shyam (wanted 2): 2
== P4 done == i closed old window sir. heheh
```

### P3 PASTED BACK, third time, from a window opened AFTER the change — word for word (he pasted from part 1 on)

```
-- 1 this window's own login --
at Dec 16 18:16:28 UTC: shyam by publickey   key: SHA256:5BtnD5hlpPttuE8SsHAU1+GXS6ytvLfKf4NU/PchM9U
VERDICT: YES - this window logged in with your own PC's key
-- 2 sshd, the settings in force --
usepam yes;permitrootlogin no;pubkeyauthentication yes;passwordauthentication no;kbdinteractiveauthentication no;authenticationmethods any;
-- 3 where they are set (file:line; the first file that sets a word wins) --
files in /etc/ssh/sshd_config.d: 00-signalmesh.conf 50-cloud-init.conf 60-cloudimg-settings.conf
/etc/ssh/sshd_config:12:Include /etc/ssh/sshd_config.d/*.conf
/etc/ssh/sshd_config:42:PermitRootLogin yes
/etc/ssh/sshd_config:71:KbdInteractiveAuthentication no
/etc/ssh/sshd_config.d/00-signalmesh.conf:3:PasswordAuthentication no
/etc/ssh/sshd_config.d/00-signalmesh.conf:4:PermitRootLogin no
/etc/ssh/sshd_config.d/50-cloud-init.conf:1:PasswordAuthentication yes
/etc/ssh/sshd_config.d/60-cloudimg-settings.conf:1:PasswordAuthentication no
-- 4 the service --
ssh.service: active   ssh.socket: active   sshd.service: inactive
== P3 done == ok?
```

## 16 Dec 2026, 18:31 to 19:01 UTC — HIS WORD "Finish this 2": **PORT 8443 IS HIS OWN BRAIN (FIREWALLED) · THE LINUX BOX WAS REBOOTED ONTO KERNEL 6.8.0-155 AND EVERYTHING CAME BACK BY ITSELF** (Q1, Q2, B1, Q3)

His word, 18:31 UTC: "Finish this 2 then all done then if need to update box or terminal then write and merge sir.
thanks". The two: the reboot wanted by updates, and port 8443's unknown process.

**What is now true, each with its witness:**

| Fact | Witness |
|---|---|
| Port 8443 is `brother-brain.service` (`/home/shyam/brain-v2/brain`, `python -m src.main`, user shyam, enabled at boot). ufw default is deny incoming and no rule names 8443 | Q1, 18:43:44 UTC |
| Nothing on the box was started by hand (`found: 0`); every listening port belongs to a service enabled at boot or to docker | Q1 |
| 19 containers, 13 running, 6 `ai-helper-*` exited, all `restart=unless-stopped`. The box also carries other projects of his (taksunuspa, lokaldowoz, balispa, ai-helper, mariadb, accounting) | Q1 |
| `ssh.socket` active and enabled at boot; `sshd -t` OK; newest kernel 6.8.0-155 has its start image; 0 half-installed packages | Q2, 18:52:05 UTC |
| The reboot was called at 18:55:09 UTC (19:55:09 CET in the broadcast line) after a database checkpoint; before-list of 67 services and 13 containers written | B1 paste, 18:55:02 UTC |
| Last log line before the stop 18:55:23 UTC, first after 18:55:46 UTC: **23 seconds without a log line** | Q3, 19:00:49 UTC |
| Kernel running 6.8.0-155-generic; reboot wanted: no | Q3 |
| SSH settings held through the reboot: `permitrootlogin no`, `passwordauthentication no`; he logged in again by key | Q3; his "yes In." |
| 13 of 13 containers running; 66 of 67 services active; the one that is not is `fwupd.service` (inactive) | Q3 |
| All 14 ports of Q1 listen again | Q3 |
| The platform's database stopped CLEANLY ("database system was shut down at 2026-12-16 18:55:13 UTC") and was ready at 18:56:10 UTC | Q3 |
| app 5.284, sweeper 5.284; newest candle 18:59 UTC (2 min old); 279 candles in the last 10 minutes; 0 Traceback lines | Q3 |
| Watchers 18, GREEN 15, newest run 18:59 UTC. Not GREEN: `shared_signal_ids` AMBER, `mt5_outside_witness` RED (27 of 310 series), `trade_links` RED (3 of 235) — all three were on the record before today | Q3; `docs/OPEN_ITEMS.md` |
| Failed units after the reboot: none (`systemd-networkd-wait-online.service` was failed before it) | Q2, Q3 |

**Reboot recovery, measured for the first time:** reboot called 18:55:09 · last log line 18:55:23 · first log line
of the new start 18:55:46 · database ready 18:56:10 · candles arriving again by 18:59 at the latest (the exact first
minute was NOT READ). From the call to the database ready: about 61 seconds.

**NOT SEEN / NOT KNOWN:**
- `fwupd.service` is Ubuntu's firmware-update helper; it starts on demand and stops when idle (my knowledge of
  Ubuntu, not read on the box). Not treated as a fault.
- `cryptohunter  Up 5 minutes (unhealthy)`: the label is on the record as known and unchanged (the image's health
  check, `docs/OPEN_ITEMS.md`); whether it showed the same in the minutes before the reboot was NOT READ today.
- Whether signals fired between 18:55:09 and the brain's start: NOT LOOKED AT (bot side).
- How the brain, the v7 bot, the Terminal and his other sites judge their own start: NOT READ. Q3 shows only
  "service active" and "container running", which is not health (CLAUDE.md rule 5).
- `brother-scanner-mt5.service` is active and enabled at boot. The brain's CLAUDE.md says an MT5 scanner that
  bypassed the council was retired. What this service does was NOT READ; it is the bot side's. Named to him.
- The database's stop signal and stop time allowance: NOT SEEN (my Q2 line had a wrong field name). The log shows
  the stop was clean.
- The Windows VPS was not rebooted and not read.

**My errors in this stretch (each named to him):**
1. Q2 "package work running now: 1": my pattern counted Ubuntu's permanent `unattended-upgrade-shutdown` waiter
   (most likely; which program NOT SEEN). B1 uses a pattern checked on nine command strings.
2. Q2 "stop signal": a wrong field (`.HostConfig.StopTimeout`; it is `.Config.StopTimeout`) gave a template
   error. Not tested against a real docker before it was given.
3. Q3 "started: 2026-12-16 19:55:39 UTC" is WRONG BY ONE HOUR: `uptime -s` prints the box's wall clock (CET) and
   my line labelled it UTC. The true start is 18:55:39 UTC, as the two log lines beside it show. **Law repeated:
   A TIME IS LABELLED BY THE CLOCK IT WAS READ FROM, NOT BY THE CLOCK THE LINE WANTS.** The stand-in ran in UTC,
   so the test could not see it.
4. The B1 test's "shutdown waiter present" case did not really run (the fake process refused its argument); the
   pattern was then checked on strings instead.

**How the blocks were tested here:** Q1: the who-starts-it function on five cgroup cases, a real run with a
listener on 8443 carrying `--token X` and `--api-key=Y` (both printed `[hidden]`), sudo refused, the by-hand list
with a swapped cgroup file. Q2: stand-in programs, good and bad cases. **B1: a fake reboot command, nine cases**
(ready → list, checkpoint, one reboot call; dump hour, pull hour, fill hour 0210 REFUSED; 00:08 allowed;
ssh.socket off + apt-get running REFUSED; no reboot flag + short uptime + no start image REFUSED; checkpoint
fails → says so, still reboots). Q3: stand-in programs and a local PostgreSQL; one service and one container down
are named; no before-list = NOT COMPARED. A real reboot was NOT TESTED before his.

### BLOCK Q1 (Linux, read-only) — word for word

```
cd /srv/brotherbot && echo "== Q1: what holds port 8443, and what a reboot would and would not bring back (READ-ONLY; sudo may ask for your password on the terminal, never in chat) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "up: $(uptime -p 2>&1)   kernel running: $(uname -r)   newest installed: $(ls /boot/vmlinuz-* 2>/dev/null | sed 's#.*/vmlinuz-##' | sort -V | tail -n 1)   reboot wanted: $([ -f /var/run/reboot-required ] && echo yes || echo no)" ; kind() { g="$(tail -n 1 /proc/$1/cgroup 2>/dev/null)" ; case "$g" in "") echo "NOT READ" ;; *docker-*) c="$(echo "$g" | sed -E 's#.*docker-([0-9a-f]{12}).*#\1#')" ; echo "docker container $(docker ps --no-trunc --format '{{.ID}} {{.Names}}' 2>/dev/null | grep "^$c" | cut -d' ' -f2)" ;; *session-*.scope*) echo "STARTED BY HAND in a login session: a reboot does NOT bring it back" ;; *user@*) echo "user service $(echo "$g" | sed -E 's#.*/([^/]+)$#\1#') (comes back only if lingering is on: $(loginctl show-user "$(ps -o user= -p $1 2>/dev/null)" -p Linger --value 2>/dev/null || echo 'NOT READ'))" ;; *.service*) u="$(echo "$g" | sed -E 's#.*/([^/]+\.service).*#\1#')" ; echo "service $u, at boot: $(systemctl is-enabled "$u" 2>&1 | head -n 1)" ;; *) echo "other: $(echo "$g" | cut -c1-60)" ;; esac ; } ; echo "-- 1 every listening TCP port: port, open to, program, who starts it --" ; L="$(sudo ss -H -ltnp 2>&1)" ; echo "$L" | grep -q '^LISTEN' || echo "  NOT READ: $(echo "$L" | head -n 1 | cut -c1-100)" ; echo "$L" | awk '$1 == "LISTEN" { a = $4 ; n = split(a, x, ":") ; port = x[n] ; sub(/:[0-9]+$/, "", a) ; k = (a ~ /^127\./ || a == "[::1]") ? "this-box-only" : ((a == "0.0.0.0" || a == "[::]" || a == "*") ? "ALL" : "one-address") ; pid = "?" ; nm = "?" ; if (match($0, /pid=[0-9]+/)) pid = substr($0, RSTART + 4, RLENGTH - 4) ; if (match($0, /\(\("[^"]+"/)) nm = substr($0, RSTART + 3, RLENGTH - 4) ; print port, k, nm, pid }' | sort -n -u -k1,1 -k2,2 | while read -r port k nm pid ; do echo "  $port  $k  $nm  ->  $( [ "$pid" = "?" ] && echo 'NOT READ' || kind "$pid")" ; done ; echo "-- 2 port 8443 --" ; for pid in $(echo "$L" | grep -E ':8443 ' | grep -o 'pid=[0-9]*' | cut -d= -f2 | sort -u) ; do echo "  user: $(ps -o user= -p "$pid")   started: $(ps -o lstart= -p "$pid")   started by: $(ps -o comm= -p "$(ps -o ppid= -p "$pid" | tr -d ' ')" 2>/dev/null)" ; echo "  folder: $(sudo readlink /proc/$pid/cwd 2>&1)   program: $(sudo readlink /proc/$pid/exe 2>&1)" ; echo "  command (secrets hidden): $(sudo cat /proc/$pid/cmdline 2>/dev/null | tr '\0' '\n' | head -n 8 | awk '{ w = $0 ; if (h || length(w) > 60 || tolower(w) ~ /(token|key|secret|pass|auth)[^=]*=/) w = "[hidden]" ; h = (tolower($0) ~ /^-+.*(token|key|secret|pass|auth)/ && $0 !~ /=/) ; printf "%s ", w }')" ; echo "  who starts it: $(kind "$pid")" ; done ; echo "  firewall: $(sudo ufw status verbose 2>&1 | grep -i -E '^Default|sudo:' | cut -c1-90)   rules that name 8443: $(sudo ufw status 2>&1 | grep -c 8443)" ; echo "-- 3 programs started BY HAND more than 10 minutes ago (a reboot ends them) --" ; n=0 ; while read -r pid usr age cm ; do case "$cm" in sshd|bash|sh|su|sudo|tmux*|screen|systemd|"(sd-pam)"|sftp-server|dbus-daemon) continue ;; esac ; [ "$age" -gt 600 ] 2>/dev/null || continue ; grep -q 'session-.*\.scope' /proc/$pid/cgroup 2>/dev/null || continue ; n=$((n + 1)) ; [ "$n" -le 15 ] && echo "  $cm  user $usr  running $((age / 3600)) h  folder: $(sudo readlink /proc/$pid/cwd 2>/dev/null)" ; done < <(ps -eo pid=,user=,etimes=,comm=) ; echo "  found: $n" ; echo "-- 4 services: name, now, at boot --" ; for u in docker ssh ufw fail2ban nginx caddy cron ; do printf '  %s: %s / %s' "$u" "$(systemctl is-active "$u" 2>&1 | head -n 1 | cut -c1-24)" "$(systemctl is-enabled "$u" 2>&1 | head -n 1 | cut -c1-24)" ; done ; echo ; for f in /etc/systemd/system/*.service /etc/systemd/system/*.timer ; do [ -f "$f" ] && [ ! -L "$f" ] || continue ; u="$(basename "$f")" ; echo "  $u: $(systemctl is-active "$u" 2>&1 | head -n 1) / $(systemctl is-enabled "$u" 2>&1 | head -n 1)" ; done ; echo "-- 5 containers: name, state, restart rule --" ; for c in $(docker ps -a --format '{{.Names}}' 2>&1 | head -n 30) ; do echo "  $(docker inspect -f '{{.Name}} {{.State.Status}} restart={{.HostConfig.RestartPolicy.Name}}' "$c" 2>&1 | cut -c1-100)" ; done ; echo "-- 6 timetables: lines / lines that run at boot --" ; echo "  shyam: $(crontab -l 2>/dev/null | grep -vcE '^[[:space:]]*(#|$)') / $(crontab -l 2>/dev/null | grep -c '^@reboot')   root: $(sudo crontab -l 2>/dev/null | grep -vcE '^[[:space:]]*(#|$)') / $(sudo crontab -l 2>/dev/null | grep -c '^@reboot')" ; echo "-- 7 in flight now --" ; echo "  a restore drill: $(ps -eo args | grep -c '[b]ash scripts/restore_drill.sh')   a database dump: $(ps -eo comm | grep -c '^pg_dump')   people logged in: $(who | wc -l)" ; echo "== Q1 done =="
```

### Q1 PASTED BACK — word for word (he ended: "i do not know")

```
== Q1: what holds port 8443, and what a reboot would and would not bring back (READ-ONLY; sudo may ask for your password on the terminal, never in chat) ==
box clock 2026-12-16 18:43:44 UTC
up: up 8 weeks, 3 days, 5 hours, 42 minutes   kernel running: 6.8.0-147-generic   newest installed: 6.8.0-155-generic   reboot wanted: yes
-- 1 every listening TCP port: port, open to, program, who starts it --
[sudo] password for shyam:
  22  ALL  sshd  ->  service ssh.service, at boot: disabled
  53  this-box-only  systemd-resolve  ->  service systemd-resolved.service, at boot: enabled
  80  ALL  nginx  ->  service nginx.service, at boot: enabled
  443  ALL  nginx  ->  service nginx.service, at boot: enabled
  3306  this-box-only  mariadbd  ->  service mariadb.service, at boot: enabled
  5000  this-box-only  gunicorn  ->  service sniper-bot.service, at boot: enabled
  5100  this-box-only  docker-proxy  ->  service docker.service, at boot: enabled
  5200  this-box-only  docker-proxy  ->  service docker.service, at boot: enabled
  5310  this-box-only  docker-proxy  ->  service docker.service, at boot: enabled
  6379  this-box-only  redis-server  ->  service redis-server.service, at boot: enabled
  8090  this-box-only  docker-proxy  ->  service docker.service, at boot: enabled
  8100  this-box-only  docker-proxy  ->  service docker.service, at boot: enabled
  8443  ALL  python  ->  service brother-brain.service, at boot: enabled
  9090  this-box-only  python  ->  service brother-dashboard.service, at boot: enabled
-- 2 port 8443 --
  user: shyam   started: Sun Dec 13 06:09:32 2026   started by: systemd
  folder: /home/shyam/brain-v2/brain   program: /usr/bin/python3.12
  command (secrets hidden): /home/shyam/brain-v2/brain/.venv/bin/python -m src.main
  who starts it: service brother-brain.service, at boot: enabled
  firewall: Default: deny (incoming), allow (outgoing), deny (routed)   rules that name 8443: 0
-- 3 programs started BY HAND more than 10 minutes ago (a reboot ends them) --
  found: 0
-- 4 services: name, now, at boot --
  docker: active / enabled  ssh: active / disabled  ufw: active / enabled  fail2ban: active / enabled  nginx: active / enabled  caddy: inactive / not-found  cron: active / enabled
  accounting-queue.service: active / enabled
  accounting-scheduler.service: inactive / static
  analyst-eye.service: active / enabled
  bb-backfill-journal.service: inactive / static
  bb-mirror-outcomes.service: inactive / static
  bb-monthly-outlook.service: inactive / static
  bb-push-bias.service: inactive / static
  bb-push-news.service: inactive / static
  bb-push-yields.service: inactive / static
  bb-weekly-outlook.service: inactive / static
  brother-brain.service: active / enabled
  brother-dashboard.service: active / enabled
  brother-pm-scanner.service: inactive / disabled
  brother-scanner-mt5.service: active / enabled
  brother-watchdog.service: active / enabled
  bs7-scorer.service: inactive / static
  bs7-vote-worker.service: active / enabled
  evidence-layer.service: active / enabled
  pine-relay.service: inactive / disabled
  session-caller.service: inactive / static
  sniper-bot.service: active / enabled
  accounting-scheduler.timer: active / enabled
  bb-backfill-journal.timer: active / enabled
  bb-mirror-outcomes.timer: active / enabled
  bb-monthly-outlook.timer: active / enabled
  bb-push-bias.timer: active / enabled
  bb-push-news.timer: active / enabled
  bb-push-yields.timer: active / enabled
  bb-weekly-outlook.timer: active / enabled
  bs7-scorer.timer: active / enabled
  session-caller.timer: active / enabled
-- 5 containers: name, state, restart rule --
  /signalmesh-terminal running restart=unless-stopped
  /brotherbot-app-1 running restart=unless-stopped
  /brotherbot-sweeper-1 running restart=unless-stopped
  /brotherbot-stockhunter-1 running restart=unless-stopped
  /brotherbot-cryptohunter-1 running restart=unless-stopped
  /taksunuspa-app-1 running restart=unless-stopped
  /ai-helper-ai-helper-1 exited restart=unless-stopped
  /taksunuspa-db-1 running restart=unless-stopped
  /ai-helper-open-webui-1 exited restart=unless-stopped
  /ai-helper-postgres-1 exited restart=unless-stopped
  /ai-helper-qdrant-1 exited restart=unless-stopped
  /ai-helper-n8n-1 exited restart=unless-stopped
  /ai-helper-ollama-1 exited restart=unless-stopped
  /lokaldowoz-app-1 running restart=unless-stopped
  /lokaldowoz-db-1 running restart=unless-stopped
  /lokaldowoz-redis-1 running restart=unless-stopped
  /balispa-balispa-1 running restart=unless-stopped
  /brotherbot-db-1 running restart=unless-stopped
  /brotherbot-redis-1 running restart=unless-stopped
-- 6 timetables: lines / lines that run at boot --
  shyam: 3 / 0   root: 1 / 0
-- 7 in flight now --
  a restore drill: 0   a database dump: 0   people logged in: 2
== Q1 done == i do not know
```

### BLOCK Q2 (Linux, read-only) — word for word

```
cd /srv/brotherbot && echo "== Q2: is the box ready for a reboot (READ-ONLY; sudo may ask for your password on the terminal, never in chat) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "-- 1 will SSH come back by itself --" ; echo "ssh.socket: now $(systemctl is-active ssh.socket 2>&1 | head -n 1) / at boot $(systemctl is-enabled ssh.socket 2>&1 | head -n 1)   port it listens on: $(systemctl show ssh.socket -p Listen --value 2>&1 | grep -oE ':[0-9]+ ' | sort -u | tr -d '\n')" ; t="$(sudo sshd -t 2>&1)" && echo "sshd settings test: OK" || echo "sshd settings test: FAILED: $(echo "$t" | head -n 1 | cut -c1-120)" ; echo "our file: $(sudo cat /etc/ssh/sshd_config.d/00-signalmesh.conf 2>&1 | grep -v '^#' | tr '\n' ';')   key lines for shyam: $(grep -c . "$HOME/.ssh/authorized_keys" 2>&1)" ; echo "-- 2 will the new kernel start --" ; n="$(ls /boot/vmlinuz-* 2>/dev/null | sed 's#.*/vmlinuz-##' | sort -V | tail -n 1)" ; echo "newest kernel: ${n:-NOT FOUND}   its start image is there: $([ -s "/boot/initrd.img-$n" ] && echo yes || echo NO)   free in /boot: $(df -h /boot 2>&1 | tail -n 1 | awk '{print $4}')   free in /: $(df -h / | tail -n 1 | awk '{print $4}')" ; echo "packages half installed (wanted 0): $(dpkg --audit 2>&1 | grep -c .)   package work running now (wanted 0): $(ps -eo comm | grep -cE '^(dpkg|apt|apt-get|unattended-upgr)')" ; echo "-- 3 what is already broken before the reboot --" ; f="$(systemctl --failed --no-legend --plain 2>&1 | awk '{print $1}' | tr '\n' ' ')" ; echo "failed units: ${f:-none}" ; echo "-- 4 the platform's database --" ; echo "stop signal and seconds it is given: $(docker inspect -f '{{.Config.StopSignal}} / {{.HostConfig.StopTimeout}}' brotherbot-db-1 2>&1 | cut -c1-60)   docker keeps containers through its own restart: $(docker info --format '{{.LiveRestoreEnabled}}' 2>&1 | cut -c1-40)" ; echo "running containers: $(docker ps -q 2>/dev/null | wc -l)   active services of yours: $(for f in /etc/systemd/system/*.service ; do [ -f "$f" ] && [ ! -L "$f" ] && systemctl is-active "$(basename "$f")" 2>/dev/null ; done | grep -c '^active')" ; echo "-- 5 in flight now --" ; echo "a restore drill: $(ps -eo args | grep -c '[b]ash scripts/restore_drill.sh')   a database dump: $(ps -eo comm | grep -c '^pg_dump')   people logged in: $(who | wc -l)" ; echo "== Q2 done =="
```

### Q2 PASTED BACK — word for word

```
== Q2: is the box ready for a reboot (READ-ONLY; sudo may ask for your password on the terminal, never in chat) ==
box clock 2026-12-16 18:52:05 UTC
-- 1 will SSH come back by itself --
ssh.socket: now active / at boot enabled   port it listens on: :22
sshd settings test: OK
our file: PasswordAuthentication no;PermitRootLogin no;   key lines for shyam: 2
-- 2 will the new kernel start --
newest kernel: 6.8.0-155-generic   its start image is there: yes   free in /boot: 703M   free in /: 92G
packages half installed (wanted 0): 0   package work running now (wanted 0): 1
-- 3 what is already broken before the reboot --
failed units: systemd-networkd-wait-online.service
-- 4 the platform's database --
stop signal and seconds it is given:
template parsing error: template: :1:38: executing "" at <.H   docker keeps containers through its own restart: false
running containers: 13   active services of yours: 9
-- 5 in flight now --
a restore drill: 0   a database dump: 0   people logged in: 2
== Q2 done ==
```

### BLOCK B1 (Linux, REBOOTS the box) — word for word

```
cd /srv/brotherbot && echo "== B1: REBOOT the Linux box (everything on it stops for some minutes; it refuses when something is not ready) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; hm=$((10#$(date -u +%H%M))) ; n="$(ls /boot/vmlinuz-* 2>/dev/null | sed 's#.*/vmlinuz-##' | sort -V | tail -n 1)" ; why="" ; [ "$(systemctl is-enabled ssh.socket 2>&1 | head -n 1)" = enabled ] || why="$why · ssh.socket is not set to start at boot" ; sudo sshd -t > /dev/null 2>&1 || why="$why · the sshd settings test failed" ; grep -q 'AAAAC3NzaC1lZDI1NTE5AAAAIEYY38jINZKQFOIWYrk/5J9ukEHK+0U2uYX+LFP0R01Z' "$HOME/.ssh/authorized_keys" 2> /dev/null || why="$why · your own key is not in authorized_keys" ; [ -n "$n" ] && [ -s "/boot/initrd.img-$n" ] || why="$why · the newest kernel has no start image" ; [ "$(dpkg --audit 2>&1 | grep -c .)" = 0 ] || why="$why · packages are half installed" ; pk="$(ps -eo args | grep -E '(^|[ /])(dpkg|apt|apt-get|unattended-upgrade|apt\.systemd\.daily)( |$)' | grep -vc grep)" ; [ "$pk" = 0 ] || why="$why · package work is running ($pk)" ; [ "$(ps -eo comm | grep -c '^pg_dump')" = 0 ] || why="$why · a database dump is running" ; [ "$(ps -eo args | grep -c '[b]ash scripts/restore_drill.sh')" = 0 ] || why="$why · a restore drill is running" ; { [ "$hm" -ge 2215 ] && [ "$hm" -le 2240 ] ; } && why="$why · it is the hour of the nightly dump (22:15 to 22:40 UTC)" ; { [ "$hm" -ge 2305 ] && [ "$hm" -le 2330 ] ; } && why="$why · it is the hour of the backup pull (23:05 to 23:30 UTC)" ; { [ "$hm" -ge 205 ] && [ "$hm" -le 245 ] ; } && why="$why · it is the hour of the nightly fill and comparison (02:05 to 02:45 UTC)" ; [ -f /var/run/reboot-required ] || why="$why · no reboot is wanted any more (was it done already?)" ; [ "$(cut -d. -f1 /proc/uptime)" -gt 3600 ] || why="$why · the box started less than an hour ago" ; if [ -n "$why" ] ; then echo "REFUSED, nothing done:$why" ; else b="$HOME/reboot-before-$(date -u +%Y%m%d-%H%M).txt" ; { systemctl list-units --type=service --state=active --no-legend --plain 2> /dev/null | awk '{print "S " $1}' ; docker ps --format 'C {{.Names}}' 2> /dev/null ; } > "$b" ; echo "list of what runs now written to your home folder: $(basename "$b") ($(grep -c '^S ' "$b") services, $(grep -c '^C ' "$b") containers)" ; docker compose exec -T db psql -U brotherbot -d brotherbot -X -q -c 'checkpoint' < /dev/null > /dev/null 2>&1 && echo "platform database: checkpoint done" || echo "platform database: checkpoint NOT done (the reboot is still safe, the start may take longer)" ; sync ; echo "REBOOTING NOW. This window will close by itself. Wait 5 minutes, then log in again." ; sleep 3 ; sudo systemctl reboot ; fi ; echo "== B1 done =="
```

### B1 PASTED BACK — word for word (it arrived after his "yes In.")

```
== B1: REBOOT the Linux box (everything on it stops for some minutes; it refuses when something is not ready) ==
box clock 2026-12-16 18:55:02 UTC
list of what runs now written to your home folder: reboot-before-20261216-1855.txt (67 services, 13 containers)
platform database: checkpoint done
REBOOTING NOW. This window will close by itself. Wait 5 minutes, then log in again.

Broadcast message from root@vmi3221804 on pts/2 (Wed 2026-12-16 19:55:09 CET):

The system will reboot now!

== B1 done ==
```

### BLOCK Q3 (Linux, read-only) — word for word

```
cd /srv/brotherbot && echo "== Q3: the box after the reboot, against the list made before it (READ-ONLY; sudo may ask for your password on the terminal, never in chat) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "started: $(date -u -d "$(uptime -s)" +'%Y-%m-%d %H:%M:%S UTC')   kernel running: $(uname -r)   reboot wanted: $([ -f /var/run/reboot-required ] && echo yes || echo no)" ; echo "last log line before the stop: $(sudo journalctl -b -1 -n 1 -o short-iso --utc --no-pager 2>&1 | tail -n 1 | awk '{print $1}' | cut -c1-25)   first log line after: $(sudo journalctl -b 0 -o short-iso --utc --no-pager 2>&1 | grep -m 1 -E '^[0-9]{4}-' | awk '{print $1}' | cut -c1-25)" ; echo "-- 1 SSH --" ; echo "settings in force: $(sudo sshd -T 2>&1 | grep -iE '^(passwordauthentication|permitrootlogin|pubkeyauthentication) ' | tr '\n' ';')   ssh.socket: $(systemctl is-active ssh.socket 2>&1 | head -n 1) / at boot $(systemctl is-enabled ssh.socket 2>&1 | head -n 1)" ; echo "-- 2 failed units --" ; f="$(systemctl --failed --no-legend --plain 2>&1 | awk '{print $1}' | tr '\n' ' ')" ; echo "${f:-none}" ; echo "-- 3 before and after --" ; b="$(ls -t "$HOME"/reboot-before-*.txt 2>/dev/null | head -n 1)" ; if [ -z "$b" ] ; then echo "NO before-list found in your home folder: this part is NOT COMPARED" ; else echo "list: $(basename "$b")   services in it: $(grep -c '^S ' "$b")   containers in it: $(grep -c '^C ' "$b")" ; x=0 ; for s in $(grep '^S ' "$b" | cut -d' ' -f2) ; do st="$(systemctl is-active "$s" 2>&1 | head -n 1 | cut -c1-30)" ; [ "$st" = active ] || { x=$((x + 1)) ; echo "  service ran before, now: $s = $st" ; } ; done ; echo "services that ran before and do not now: $x" ; y=0 ; for c in $(grep '^C ' "$b" | cut -d' ' -f2) ; do st="$(docker inspect -f '{{.State.Status}}' "$c" 2>&1 | head -n 1 | cut -c1-40)" ; [ "$st" = running ] || { y=$((y + 1)) ; echo "  container ran before, now: $c = $st" ; } ; done ; echo "containers that ran before and do not now: $y   running now: $(docker ps -q 2>/dev/null | wc -l)" ; fi ; echo "-- 4 ports --" ; now="$(sudo ss -H -ltn 2>&1 | awk '$1 == "LISTEN" { n = split($4, x, ":") ; print x[n] }' | sort -n -u | tr '\n' ' ')" ; echo "listening now: ${now:-NOT READ}" ; m="" ; for p in 22 53 80 443 3306 5000 5100 5200 5310 6379 8090 8100 8443 9090 ; do case " $now " in *" $p "*) ;; *) m="$m $p" ;; esac ; done ; echo "of the 14 ports that listened before (Q1), missing now:${m:- none}" ; echo "-- 5 the platform --" ; echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "how the database came up:" ; docker compose logs --since 60m db < /dev/null 2>&1 | grep -aE 'database system was|not properly shut down|automatic recovery|ready to accept connections' | tail -n 4 | cut -c1-170 ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=120000" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "newest candle: $(P -Atc "select to_char(max(ts) at time zone 'UTC','MM-DD HH24:MI') || ' UTC, ' || round(extract(epoch from now() - max(ts)) / 60) || ' min ago   candles of the last 10 minutes: ' || (select count(*) from candles where ts > now() - interval '10 minutes') from candles" 2>&1 | cut -c1-160)" ; echo "watchers: $(P -Atc "select count(*) || '   GREEN ' || count(*) filter (where status='GREEN') || '   newest run ' || coalesce(to_char(max(last_run_at) at time zone 'UTC','MM-DD HH24:MI'),'none') || ' UTC' from engineering_checks" 2>&1 | cut -c1-160)" ; P -Atc "select '  not GREEN: ' || name || ' · ' || status || ' · ' || coalesce(to_char(last_run_at at time zone 'UTC','MM-DD HH24:MI'),'never') || ' UTC · ' || left(coalesce(detail,''), 160) from engineering_checks where status <> 'GREEN' order by status, name" 2>&1 | cut -c1-260 ; echo "Traceback lines in the last 60 minutes: app $(docker compose logs --since 60m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 60m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "== Q3 done =="
```

### Q3 PASTED BACK — word for word (his words first: "Q3 done, write note for terminal and merge sir also give report.")

```
Q3 done, write note for terminal and merge sir also give report. == Q3: the box after the reboot, against the list made before it (READ-ONLY; sudo may ask for your password on the terminal, never in chat) ==
box clock 2026-12-16 19:00:49 UTC
started: 2026-12-16 19:55:39 UTC   kernel running: 6.8.0-155-generic   reboot wanted: no
[sudo] password for shyam:
last log line before the stop: 2026-12-16T18:55:23+00:00   first log line after: 2026-12-16T18:55:46+00:00
-- 1 SSH --
settings in force: permitrootlogin no;pubkeyauthentication yes;passwordauthentication no;   ssh.socket: active / at boot enabled
-- 2 failed units --
none
-- 3 before and after --
list: reboot-before-20261216-1855.txt   services in it: 67   containers in it: 13
  service ran before, now: fwupd.service = inactive
services that ran before and do not now: 1
containers that ran before and do not now: 0   running now: 13
-- 4 ports --
listening now: 22 53 80 443 3306 5000 5100 5200 5310 6379 8090 8100 8443 9090
of the 14 ports that listened before (Q1), missing now: none
-- 5 the platform --
app 5.284  sweeper 5.284
app  Up 5 minutes (healthy)
cryptohunter  Up 5 minutes (unhealthy)
db  Up 5 minutes (healthy)
redis  Up 5 minutes
stockhunter  Up 5 minutes
sweeper  Up 5 minutes
how the database came up:
db-1  | 2026-12-16 18:56:10.273 UTC [29] LOG:  database system was shut down at 2026-12-16 18:55:13 UTC
db-1  | 2026-12-16 18:56:10.337 UTC [1] LOG:  database system is ready to accept connections
newest candle: 12-16 18:59 UTC, 2 min ago   candles of the last 10 minutes: 279
watchers: 18   GREEN 15   newest run 12-16 18:59 UTC
  not GREEN: shared_signal_ids · AMBER · 12-16 18:59 UTC · last 7 days: 7 sender id(s) named more than one signal, each kept as its own row (identity-v1: one signal = arm + id + symbol) · e.g. SS-SELL-20261211154500, SS
  not GREEN: mt5_outside_witness · RED · 12-16 18:59 UTC · DIFFERENCES FOUND — MT5 52834417: DIFFERENCES FOUND — DIFFERENCES FOUND: 27 of 310 series differ · 310 series (283 MATCH, 27 DIFFERENCES, 0 NOT COMPARED), 30454
  not GREEN: trade_links · RED · 12-16 18:59 UTC · 3 of 235 linked trade(s) are joined to a signal of ANOTHER instrument: ticket 1968376617 BTC is on the ETH row SS-SELL-20260928071500; ticket 1982513719 ETH is
Traceback lines in the last 60 minutes: app 0  sweeper 0
== Q3 done ==
```

### THE NOTE FOR THE TERMINAL WINDOW (and two lines for the bot window), given 19:12 UTC — word for word

```
FROM THE PLATFORM WINDOW (S) - 16 Dec 2026, 19:12 UTC. For the Terminal window. Nothing is asked of you.

1. The Linux box was rebooted today at 18:55:09 UTC on Shyam's word (kernel updates; it now runs 6.8.0-155). Seen in his paste of 19:00:49 UTC: 13 of 13 containers run again, signalmesh-terminal among them; all 14 ports listen; the platform's database stopped cleanly and was ready at 18:56:10 UTC; 279 candles arrived in the last 10 minutes.
2. For the Terminal I saw only "container running". Its health after the start I did NOT read; that read is yours. The gap in your log is 18:55:09 to about 18:57 UTC.
3. SSH on the Linux box: password login and root login are OFF since 18:14 UTC. Shyam logs in with his own key. Nothing changes for the Terminal.
4. Platform: still 5.284. No API change, no interval changed. Merged today: documents and the restore-drill script only (pull requests 208 and 209).
5. A real restore of last night's backup PASSED on the box today (17:19 UTC, 1,248 s).
6. NOT SEEN yet: tonight's backup pull and nightly fill, the first after the reboot.

For the bot window: the reboot stopped brother-brain, sniper-bot and the other services for about one minute at 18:55 UTC; all show "active" again. Whether a signal fired in that gap I did not look at. One thing I saw and did not read: brother-scanner-mt5.service is active and starts at boot; your CLAUDE.md says an MT5 scanner was retired.
```

## 16 Dec 2026, 22:25 to 22:52 UTC — THE TERMINAL'S NOTE ON ASK AI AND THE SOL PLANS · 5.285 BUILT (NOT MERGED, NOT DEPLOYED) · NO BLOCK WAS GIVEN

No command went to any box in this stretch. PR 209 was merged at 19:18:35 UTC (`f890feb`).

### What he pasted at about 22:39 UTC — the Terminal's note and his own words, word for word

```
This part is the platform's work, so here is the note. FROM THE TERMINAL WINDOW — 16 Dec 2026, about 22:25 UTC. For the platform window. Shyam's wish; your and his decision. 1. Confirmed by a second model: with the same user key, claude-sonnet-4-6 answers Ask AI in full (it read the 10,559-character Evidence Report); claude-sonnet-5-5 returns "the call failed (ValueError)". This supports my note of 22:10 (answer limit 1,200 with a model that thinks by default). 2. Shyam compared an AI plan on SOL (SELL 54.470, SL 55.090, TP 53.182 / 52.852) with the Session paper plan (SELL LIMIT 56.082, SL 56.734, TP 52.852 / 52.200). Same side, same target area, different entry depth. 3. He asks that the brain plan "learn" from the AI. I told him: no model in the decision path, frozen engines are not edited, and the Terminal is read-only. 4. Proposal for you to weigh: (a) show the recorded AI plan beside the Session plan for the asked asset, display only; (b) one scorecard for AI plans and Session plans (fill rate, TP1 rate, average R, n in each cell); (c) only if the evidence holds, a new versioned Session engine with the near-entry logic as a fixed rule. No rule changes on one case. 5. Nothing is asked of the Terminal by you. so we can stop eat token v18 6 agent bot and . Actually i do not know what setuo can terminal AI work all model and what setup we can train brain and save token. thanks
```

Then: "What is better for develop Brain intelegent and save ai token" · and, after I named the joint scorecard as
the platform's next piece and said it waits for his word: **"that you can do"**. I read that as his word to build
the scorecard. I did NOT read it as his word for the Ask AI fix; that is still asked.

### What I answered (short form of what he was told)

- Ask AI: cause read in the code (limit 1,200; thinking first). Fix proposed, not built.
- Brain intelligence and tokens: learn from the system's own outcomes with a small trained model, not a bigger
  chat model in the decision path. Steps: Collect, Scorecard, Train, Shadow, Use (the master plan's five phases).
  Stopping the v18 council is the bot window's question and needs its own number first.

### What was built: 5.285, `plan-compare-v1` (CHANGELOG 5.285)

| checked | how | result |
|---|---|---|
| the new tests | `tests/test_plan_compare_5285.py` | 9 passed |
| a guard that failed first | `tests/test_ai_chart_5238.py` allows only named files to read `ai_plans` | failed on the new file; the file was added to the list on purpose, and a mirror guard written |
| size | Postgres 16 here, 600,160 stand-in rows through the model | compute 2.0 to 2.2 s; stored 170 KB; second ask 0.007 s, 42 KB answer |
| first ask | same | `COMPUTING`, `lanes` empty; 8 s later `FRESH` |
| on the box | | NOT RUN, NOT MEASURED |

My errors in this stretch: the size test was started four times before it ran (wrong setting name, a driver that
is not installed, a column the stand-in insert left empty); each failed start left a stray `brotherbot.db` file in
the checkout (ignored by git), removed. The test Postgres and its test role were removed afterwards.

### THE NOTE FOR THE TERMINAL WINDOW, given 22:52 UTC — word for word

```
FROM THE PLATFORM WINDOW (S) - 16 Dec 2026, 22:52 UTC. For the Terminal window. Nothing is asked of you.
Your note of about 22:25 UTC is read. Your note of 22:10 was not pasted to me: NOT SEEN.

1. Your proposal (b), one scorecard for AI plans and Session plans, is BUILT as platform 5.285. It is NOT merged and NOT on the box. Until Shyam says merge and deploys it, the route below answers 404.
2. The route: GET /ai/plan-compare.json (same login as /ai/plans.json), optional ?symbol=<platform symbol>. Read-only.
3. It returns "lanes" (one entry per engine, session-v1 first, never pooled) and "models" (one per model, never pooled). Each has "all" and "cuts": six depth rows (entry distance from the last close in ATR at birth: <=0.5, 0.5-1, 1-1.5, 1.5-3, >3, DEPTH UNKNOWN), each with all / by_side / by_alignment. Every cell: plans, waiting, not_scored, resolved, filled, no_fill, fill_pct, tp1, sl, held, n, tp1_rate, avg_r, word.
4. Each model carries "against": per engine, the cells both sides have, side by side, with a verdict. The verdict is CANNOT SEPARATE whenever either side has under 20 finished plans (TP1 + SL). It never names a winner; please do not add one.
5. "lanes_state.state" is COMPUTING on the first ask after a quiet time: then "lanes" is empty and that means NOT KNOWN YET, not zero. Ask once more after some seconds. No polling is needed; the table changes at most every 10 minutes.
6. Show "law" and "differences" with the table. The two populations are not scored by the same rule: AI plans have a 12 h fill window and EXPIRED has no R; lane plans have their engine's horizon and TIMEOUT has an R (separate key avg_r_with_held).
7. Your (a), the AI plan beside the Session plan for one asset, needs nothing new from me: /ai/plans.json "recent" and the lane plan you already draw. Your (c): not before the deciding cell has 20 or more on both sides, and then only as a NEW versioned engine on Shyam's word.
8. Ask AI with claude-sonnet-5-5: the cause is read in the code (answer limit 1,200; the model thinks first; no text is left). The fix is proposed to Shyam and NOT built. Until then use a model that answers, as you found.
```

### Full suite after the build, 22:59 UTC 16 Dec: 3,141 run, **3,091 passed, 0 failed, 50 skipped** (3,082 + the 9 new)

### What he sent while the suite ran (about 22:55 UTC) — a review of one Ask AI answer, word for word

```
Can you think this for addtional check sir Objective
Improve the AI analysis layer without changing Smart Money, existing trading strategies, or execution logic.
P0 — Critical corrections

1. Multi-timeframe consistency
   * Identify bullish/bearish conflicts.
   * Never describe all timeframes as aligned when they disagree.
   * Identify the timestamp of every structural change.
   * Reassess existing trade ideas when new CHoCH/BOS events occur.
2. Price-level validation
   * Validate every FVG upper and lower boundary.
   * Validate order-block boundaries.
   * Correctly identify the first target encountered in the trade direction.
   * Recalculate all R:R values independently.
3. Stop-loss validation
   * Identify whether SL is inside or outside higher-timeframe order blocks.
   * Distinguish execution SL from structural invalidation.
   * Explain the reason for the selected SL.
4. Current-price validation
   * Display latest closed candle timestamp.
   * Display live quote timestamp or explicitly state UNKNOWN.
   * Calculate distance to entry.
   * Detect whether entry has already been touched.
   * Reassess expired or invalidated setups.
5. Strategy provenance
   * Clearly distinguish AI-generated analysis from existing strategy-generated plans.
   * Never combine separate strategies into one confirmation.
   * Display each strategy's independent status and validation history.

P1 — Evidence quality

6. Macro reliability
   * Detect stale DXY bars.
   * Detect disagreement between macro witnesses.
   * Never present stale or disputed macro information as confirmed.
7. Volume reliability
   * Display candle timestamp.
   * Distinguish tick volume from actual traded volume.
   * Avoid comparing different candles as if they were simultaneous.

P2 — AI reporting

8. Every AI report must contain:
   * Confirmed evidence.
   * Conflicting evidence.
   * Unknown or stale evidence.
   * Proposed entry, SL and TP.
   * Independent mathematical validation.
   * Conditions that invalidate the idea.
   * Clear distinction between hypothetical analysis and validated strategy signals.

IMPORTANT:
Display-only changes initially. No changes to order execution, Smart Money rules, existing strategy parameters, or automated trading permissions.
Do not tune parameters or claim profitability improvements without independent testing. would you check I found several genuine problems. Some are important enough that SignalMesh should correct them before you trust its AI trade analysis.
1. Most serious problem: timeframe disagreement
Claude says:
Trend is clean and aligned bearish across every timeframe — weekly, daily, 4h, 1h, 15m.

But the updated SignalMesh Evidence Report says:
Timeframe	Confirmed structure
Weekly	Bearish
Daily	Bearish
4H	Bearish
1H	Bearish
15M	BULLISH
The 15-minute chart produced a bullish CHoCH at 54.062, confirmed at 22:15 UTC. SignalMesh explicitly records the timeframe agreement as CONFLICT. 

My finding: The original Claude analysis was produced at 22:03 UTC, before that 22:15 CHoCH. It wasn't necessarily wrong about the information available at 22:03.

However, its bearish thesis needs reassessment using the updated report.

SignalMesh must distinguish between:
- Original analysis.
- New market developments.
- Whether the original trade thesis remains valid.
2. TP1 contains a factual error
Claude says:
TP1: 53.182 — top of the 15m bullish FVG (53.182–53.372).

This is incorrect.

The actual FVG is:
- Top: 53.372
- Bottom: 53.182
For a SELL, price encounters 53.372 first.

Therefore, 53.182 is the bottom edge, not the top.

SignalMesh's source confirms these boundaries. 

This is a terminology error, not necessarily a bad target price.
3. Stop-loss placement needs improvement
Claude proposes:
- SL: 55.090
- 15m bearish OB: 54.782–55.042
- 1h bearish OB: 55.052–55.452
The problem:

55.090 is inside the 1H bearish order block.

It is above the 15m OB, but it has not cleared the entire 1H OB.

That means the explanation that the stop is clear of the higher-timeframe supply is misleading.

SignalMesh should distinguish:
- Stop above the 15m order block.
- Stop above the entire 1H order block.
- Stop based on ATR.
- Structural invalidation.
These are different concepts. 
4. Current price information is not properly handled
This is another important issue.

The updated report contains:
Measurement	Price
15m last close	54.312
Live bridge bid	54.262
Live bridge ask	54.364
Proposed entry	54.470
The quote's exact tick time is unknown, so it cannot be treated as a guaranteed current price. 

Nevertheless, the proposed entry is now relatively close.

SignalMesh should calculate:
1. Distance between market price and entry.
2. Whether the entry has already been touched.
3. Whether the original setup remains valid.
4. Whether a newer candle invalidated the setup.
The AI must not continue presenting an old WAITING setup as though nothing has changed.
5. DXY confirmation is unreliable
Claude says:
DXY is bullish. Crypto negative.

But SignalMesh's own report says:
- DXY bias: bullish.
- Witness: DISAGREE.
- DXY stored bars: 63 minutes old.
- Maximum permitted age: 45 minutes.
SignalMesh explicitly says not to lean on this trend. 

Problem: Claude treats unreliable macro information as confirmed supporting evidence.

The AI should say DXY confirmation is unavailable or unreliable.
6. Volume interpretation
Claude says:
15m volume is only 0.4x average.

The later report measures 0.6x average on the 22:30 candle. 

These are different timestamps, so this isn't necessarily a calculation error.

But the AI must identify which candle it uses and never present old volume as current volume.

Also, MT5 tick volume measures price changes, not actual traded volume.
7. The biggest architectural problem I found
Look at SignalMesh's section 20.

It contains several independent hypothetical trading plans:
Strategy	Direction	Entry	Status
Zigzag v2	SELL	54.797–54.973	Waiting
Zigzag v2	SELL	54.197–54.514	Entered
Trend Pullback	SELL	54.476–54.514	Waiting
Fib Plan	SELL	54.512	TP1 hit
Break-Retest	SELL	54.547–54.602	Waiting
Smart Money OB	SELL	55.692–56.032	Waiting
These are separate studies, not six confirmations of one trade. They have different rules and validation histories.    Pasted text(1).txt

This is important.

SignalMesh needs to prevent Claude from combining different strategies into one apparently confirmed trade.

The proposed 54.470 entry, 55.090 SL and 53.182/52.852 targets are not an independently validated strategy plan in section 20.

They are Claude's own analytical proposal.

That distinction must remain visible.
8. My review of my previous answer
I also want to correct one thing in my previous response.

I said the bearish idea was logically reasonable.

That was a preliminary assessment, not a validation of the trade.

After reviewing the complete evidence, I would be more cautious because:
- 15M structure has turned bullish.
- DXY confirmation is unreliable.
- The proposed SL sits inside the 1H order block.
- TP1 is incorrectly described.
- The entry is close to the latest reported quote.
- The trade plan has no validated strategy record. what we can improve?
```

and then: "That ai come from sonnet 5.6 from terminal"

**What I saw and did not see.** The AI answer and the Evidence Report it names ("Pasted text(1).txt") were NOT
attached here: NOT SEEN. I read the list on its own words and against the code of the Ask AI door
(`services/ai_chart.py`: the SYSTEM text, `check_plan`, `plan_view`). Which model wrote the answer is on the
stored turn (`ai_chat_turns.model`): NOT SEEN; his word is "sonnet 5.6", the Terminal's note named
`claude-sonnet-4-6` as the model that answers. Nothing was built for this list. Answer given 22:59 UTC (below).

**My reading, given to him 22:59 UTC.** The list is sound and display-only. Three kinds of work:
1. PLATFORM, arithmetic, no model involved (points 2, 3 partly, 4): on every stored AI plan, computed at read
   time from stored candles: R:R to TP1 and TP2 recalculated, risk in ATR, distance from the last closed bar to
   the entry, "entry already touched" since the answer, bars closed since the answer, age. No schema change.
2. PLATFORM, the prompt (points 1, 5, 6, 7, 8): a NEW prompt version with the fixed report sections and the
   hard rules (never "aligned" when the report says CONFLICT; a stale or DISAGREE macro is not support; name the
   candle of a volume number and call it tick volume; separate studies are never counted as confirmations; an
   FVG or order block is named with its top and its bottom). A prompt lowers these errors, it does not end them:
   that is why kind 1 exists. A new prompt version is a new population in the scorecard.
3. TERMINAL (points 1, 2, 3, 5, 6, 7 at the source): its Evidence Report is text to the platform. To check
   "SL inside the 1h order block" or "first target in the trade direction" by arithmetic, the zones must arrive
   as numbers (kind, timeframe, top, bottom, time), and the timeframe table with the time of each change.
Not possible without that: the platform cannot validate an FVG or an order block it does not compute.

## 16 Dec 2026, 23:02 to 23:12 UTC — HIS WORD TO BUILD THE REVIEW CHECKS · 5.286 BUILT · THE NOTE OF 22:52 WAS NOT SENT AND IS REPLACED

His message, word for word: "i did not send to terminal . after you build if you think this good idea then merge
and update then i will send massage to terminal?"

Pull request 210 (draft, 5.285) was opened at 22:59 UTC; the system subscribed to it by itself twice and I
unsubscribed twice. 5.286 went onto the same branch.

| checked | how | result |
|---|---|---|
| the new tests | `tests/test_ai_report_5286.py` | 9 passed |
| his SOL case by arithmetic | SELL 54.470, SL 55.090, TP 53.182 / 52.852 | risk 0.62, R:R 2.08 and 2.61 (1.288 / 0.62, 1.618 / 0.62) |
| a thinking model that uses the whole limit | a stand-in provider answer with no text and stop reason "max_tokens" | "the answer limit (1200 tokens) was used up before any text was written", no ValueError |
| the prompt against a real model | | NOT TESTED (no key here) |

My errors: the first run of the new tests failed 23 ways because two of them used the database without the
fixture that creates it (test order, not the code); one expected number was my own rounding mistake (0.925 is
stored as 0.92, I wrote 0.93).

### THE NOTE FOR THE TERMINAL WINDOW, given 23:12 UTC — word for word (it replaces the note of 22:52 UTC, which he did not send)

```
FROM THE PLATFORM WINDOW (S) - 16 Dec 2026, 23:12 UTC. For the Terminal window. Nothing is asked of you; point 6 is an offer.
Your note of about 22:25 UTC is read. Your note of 22:10 was not pasted to me: NOT SEEN.
Platform 5.285 and 5.286 are built and merged into the box's branch. They are NOT on the box until Shyam runs the update; until then /ai/plan-compare.json answers 404 and nothing below is live.

1. ASK AI WITH A MODEL THAT THINKS FIRST (5.286). The answer limit is 8,000 tokens (was 1,200), the wait 120 s (was 60), the key test 1,024 (was 16). When the limit still cuts an answer: no text -> status ERROR with error "the answer limit (N tokens) was used up before any text was written"; some text -> status OK and a new key "answer_cut" on the turn (a sentence). Please show answer_cut when it is there. If your own request to /ai/ask.json gives up before 120 s, that is now the shorter limit.
2. NEW PROMPT VERSION chartchat-v2 (chartchat-v2+te1 with your report); the turn carries "prompt_version". The model is told to write the parts CONFIRMED / CONFLICTING / UNKNOWN OR STALE / PLAN / THE MATH / WRONG IF / WHAT THIS IS, never to call timeframes aligned unless all are, to name a zone with top and bottom, to say when a stop is inside a higher-timeframe zone, to treat stale or disputed macro as no support, to name the candle of a volume number (tick volume), and to keep the separate studies of your section 20 separate. A prompt lowers these errors; it does not end them.
3. ARITHMETIC BESIDE EVERY AI PLAN (5.286): a new key "math" on the plan in /ai/ask.json, /ai/history.json and /ai/plans.json "recent". Computed by the platform, not by the model: risk, reward_tp1, rr_tp1, reward_tp2, rr_tp2, levels_in_order, targets_in_order, first_target, at_birth {last_close, atr, last_closed_bar, entry_dist, entry_dist_atr, risk_atr, entry_side}, status, entry_touched, plan_age_min, and for a plan still WAITING or OPEN: now {last_closed_bar, last_close, entry_dist, entry_dist_atr, bars_closed_since_plan, live_quote} and "reassess" when bars have closed since. A field that cannot be computed is null with a "why". live_quote is always UNKNOWN here: the platform holds closed candles only; your bridge quote is yours to show, with its time or the word UNKNOWN. Please show "math" beside the model's own numbers so a difference is visible.
4. ONE TABLE FOR AI PLANS AND LANE PLANS (5.285): GET /ai/plan-compare.json (same login as /ai/plans.json), optional ?symbol=<platform symbol>. "lanes" (one entry per engine, session-v1 first) and "models" (one per model and prompt version), each with "all" and "cuts": six depth rows (entry distance from the last close in ATR at birth), each with all / by_side / by_alignment. Every cell: plans, waiting, not_scored, resolved, filled, no_fill, fill_pct, tp1, sl, held, n, tp1_rate, avg_r, word. Each model carries "against": the cells both sides have, side by side, with a verdict: CANNOT SEPARATE whenever either side has under 20 finished plans. It never names a winner; please do not add one. Show "law" and "differences" with it.
5. "lanes_state.state" is COMPUTING on the first ask after a quiet time: "lanes" is then empty and means NOT KNOWN YET, not zero. Ask once more after some seconds; no polling.
6. WHAT I CANNOT CHECK, AND AN OFFER. Shyam's review found a stop called clear of a 1h order block it sits inside, and an FVG bottom called its top. The platform does not compute those zones; your report is text to me. If you send the zones as numbers in chart (kind, timeframe, top, bottom, time of creation, and each timeframe's structure with the time of its last change), I can check a plan's stop and first target against them by arithmetic and show it in "math". Your decision and Shyam's.
```

### Full suite after 5.286, 23:18 UTC 16 Dec: 3,150 run, **3,100 passed, 0 failed, 50 skipped** (3,091 + the 9 new)

### His words while the suite ran (about 23:14 UTC), word for word

"The AI proposes. The Terminal supplies evidence. The platform independently checks the mathematics and data validity.

That is a much stronger architecture than relying on a better AI prompt alone. so you good thinking sir"

### BLOCK Z1 — Linux box `vmi3221804`, READ-ONLY — the live state before the 5.286 update (given 23:2x UTC), word for word

```
cd /srv/brotherbot && echo "== Z1: the live state before the 5.286 update (READ-ONLY; sudo may ask for your password on the terminal, never in chat) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)  files changed by hand: $(git status --porcelain 2>/dev/null | wc -l)" ; echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)" ; echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=120000" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "-- 2 Ask AI questions by model, prompt stamp and status (no question text is read) --" ; a="$(P -Atc "select model || ' · ' || coalesce(nullif(prompt_version,''),'no prompt stamp') || ' · ' || status || ' · ' || count(*) || ' · newest ' || to_char(max(created_at) at time zone 'UTC','MM-DD HH24:MI') || ' UTC' from ai_chat_turns group by model, prompt_version, status order by max(created_at) desc limit 20" 2>&1 | cut -c1-200)" ; echo "${a:-no Ask AI question is stored}" ; echo "-- 3 the newest 5 Ask AI errors (the platform's own words, never the provider's text) --" ; e="$(P -Atc "select to_char(created_at at time zone 'UTC','MM-DD HH24:MI') || ' UTC · ' || model || ' · ' || left(coalesce(error,''),120) from ai_chat_turns where status = 'ERROR' order by id desc limit 5" 2>&1 | cut -c1-220)" ; echo "${e:-no Ask AI error is stored}" ; echo "-- 4 AI plans by model, verdict and outcome --" ; p="$(P -Atc "select model || ' · ' || verdict || ' · ' || outcome || ' · ' || count(*) from ai_plans group by model, verdict, outcome order by model, verdict, outcome limit 40" 2>&1 | cut -c1-200)" ; echo "${p:-no AI plan is stored}" ; echo "-- 5 lane rows the new table will read --" ; echo "lane_observations rows: $(P -Atc "select count(*) || '   with BUY or SELL and an entry: ' || count(*) filter (where decision in ('BUY','SELL') and entry is not null) from lane_observations" 2>&1 | cut -c1-120)" ; echo "-- 6 how long the web server waits for the platform (no line here = the built-in 60 s) --" ; n=0 ; for f in $(sudo grep -rlF 'app.signalmesh.dev' /etc/nginx/sites-enabled /etc/nginx/conf.d 2>/dev/null | head -4) ; do n=$((n+1)) ; echo "file $(basename "$f"):" ; sudo grep -nE 'proxy_(read|send|connect)_timeout|location |proxy_pass' "$f" 2>/dev/null | sed -E 's/[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+/[addr]/g' | cut -c1-140 ; done ; [ "$n" = 0 ] && echo "NOT READ: no web server file names the platform's site (or sudo was refused)" ; echo "set for every site: $(sudo grep -rnE 'proxy_read_timeout' /etc/nginx/nginx.conf 2>/dev/null | cut -c1-120 | tr '\n' ' ')" ; echo "-- 7 room --" ; echo "disk free on /: $(df -h / | awk 'NR==2 {print $4 " of " $2}')   memory available: $(free -m | awk '/^Mem:/ {print $7 " MB"}')" ; echo "== Z1 done =="
```

Correct output: the branch `claude/quirky-davinci-8wvfxd`, app 5.284 and sweeper 5.284, then seven parts and
`== Z1 done ==`. Any numbers are an answer; it is read here.

What the block hides, named: sudo's own error text (a refused sudo shows as "NOT READ" in part 6); lines are cut
at 120 to 220 characters; part 2 shows at most 20 groups, part 4 at most 40; every address in part 6 is printed
as `[addr]`. It reads no question text and no answer text.

Tested here with stand-in programs and the local test database: empty tables (each part says so in words);
seeded rows (three groups, one error line, one plan; the seeded question text is not printed: 0 hits); sudo
refused (NOT READ); no timeout line in the site file and one in nginx.conf; database down (the error is shown in
every part, no number is invented). NOT TESTED: the box's real nginx file layout.

## 16 Dec 2026, 23:27 to 23:36 UTC — PR 210 MERGED · Z1 PASTED BACK · BLOCK D14 (THE 5.286 UPDATE) GIVEN

**Pull request 210 was merged at 23:27:15 UTC 16 Dec** on his word ("after you build if you think this good idea
then merge and update"), merge commit `e6302ed`, both CI runs success on `bc8bc55`. Z1 was given at 23:28 UTC.

### His Z1 paste (box clock 23:32:18 UTC), word for word

```
== Z1: the live state before the 5.286 update (READ-ONLY; sudo may ask for your password on the terminal, never in chat) ==
box clock 2026-12-16 23:32:18 UTC
branch claude/quirky-davinci-8wvfxd  head 3d742ab  files changed by hand: 2
app 5.284  sweeper 5.284
-- 1 the containers --
app  Up 5 hours (healthy)
cryptohunter  Up 5 hours (unhealthy)
db  Up 5 hours (healthy)
redis  Up 5 hours
stockhunter  Up 5 hours
sweeper  Up 5 hours
-- 2 Ask AI questions by model, prompt stamp and status (no question text is read) --
claude-sonnet-4-6 · chartchat-v1+te1 · OK · 1 · newest 12-16 22:03 UTC
claude-sonnet-5-5 · chartchat-v1+te1 · ERROR · 1 · newest 12-16 21:38 UTC
Sonnets · chartchat-v1+te1 · ERROR · 4 · newest 12-16 21:36 UTC
-- 3 the newest 5 Ask AI errors (the platform's own words, never the provider's text) --
12-16 21:38 UTC · claude-sonnet-5-5 · the call failed (ValueError)
12-16 21:36 UTC · Sonnets · the provider answered HTTP 404
12-16 20:48 UTC · Sonnets · the provider answered HTTP 401
12-16 20:46 UTC · Sonnets · the provider answered HTTP 401
12-16 20:46 UTC · Sonnets · the provider answered HTTP 401
-- 4 AI plans by model, verdict and outcome --
claude-sonnet-4-6 · ACCEPTED · WAITING · 1
-- 5 lane rows the new table will read --
lane_observations rows: 498651   with BUY or SELL and an entry: 251294
-- 6 how long the web server waits for the platform (no line here = the built-in 60 s) --
[sudo] password for shyam:
NOT READ: no web server file names the platform's site (or sudo was refused)
set for every site:
-- 7 room --
disk free on /: 91G of 193G   memory available: 7141 MB
== Z1 done == any addtional massage for terminal
```

**Read.**
- Branch and versions as expected: `claude/quirky-davinci-8wvfxd`, head `3d742ab`, app and sweeper 5.284.
- **"files changed by hand: 2" — NEW, not on record. Which two files: NOT SEEN.** D14 prints their names and stops
  if either is a file git tracks.
- The model that wrote his reviewed answer, by the box's own record: **`claude-sonnet-4-6`** (one OK turn,
  22:03 UTC). His "sonnet 5.6" is that. `claude-sonnet-5-5`: one turn, ERROR "the call failed (ValueError)"
  (21:38 UTC) = the fault 5.286 fixes. A model entered under the name "Sonnets": 4 errors, HTTP 401 three times
  (the provider refused the key) and HTTP 404 once (no model of that name). His entries; nothing of ours.
- One AI plan is stored (ACCEPTED, WAITING). The new table will say CANNOT SEPARATE for a long time.
- `lane_observations`: 498,651 rows, 251,294 with a side and an entry: inside the size I tested (600,160).
- **Part 6 NOT READ:** sudo asked for his password on the terminal and got none. How long nginx waits for the
  platform is NOT KNOWN. Consequence if it is the built-in 60 s: an answer that takes longer is cut at the
  browser side while the platform still stores the turn; it then shows in the history.
- `cryptohunter Up 5 hours (unhealthy)`: the label on record, unchanged. Disk 91G free, memory 7,141 MB.
- He asked: "any addtional massage for terminal". Answer: one note, after the update (below, when D14 is back).

### BLOCK D14 — Linux box `vmi3221804` — UPDATES the platform to 5.286 (RESTARTS app and sweeper), given 23:36 UTC, word for word

```
cd /srv/brotherbot && echo "== D14: update the box to 5.286 (RESTARTS app and sweeper) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && t=$((10#$(date -u +%H%M))) && echo "time guard: not 02:00-02:50 UTC (nightly fill) and not 22:15-22:45 UTC (nightly dump)" && { [ "$t" -lt 200 ] || [ "$t" -gt 250 ] ; } && { [ "$t" -lt 2215 ] || [ "$t" -gt 2245 ] ; } && echo "files changed by hand (?? = a file git does not know; anything else stops the update):" && { git status --porcelain | cut -c1-120 ; true ; } && [ -z "$(git status --porcelain | grep -v '^??')" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running $v   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.284" ] || [ "$v" = "5.286" ] ; } && f="$HOME/applog-before-5.286.log" && { [ "$v" = "5.286" ] || docker compose logs -t --no-log-prefix app > "$f" 2>&1 < /dev/null ; } && echo "app log of 5.284 kept: $( { wc -l < "$f" ; } 2>/dev/null) lines in $f   Traceback lines: $(grep -cF "Traceback" "$f" 2>/dev/null)" && git pull --ff-only && grep -q 'VERSION = "5.286"' app/version.py && docker compose config -q < /dev/null && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 60 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- in the running app --" ; docker compose exec -T app python -c "from app.services import ai_chart as c; from app.routers import ai_chart as r; print('prompt', c.PROMPT_VERSION, '  answer limit', c.ANSWER_LIMIT, '  key test', c.KEY_TEST_LIMIT, '  wait', c.ASK_TIMEOUT_S, 's   route in the code:', any(getattr(x, 'path', '') == '/ai/plan-compare.json' for x in r.router.routes))" < /dev/null 2>&1 | cut -c1-200 ; echo "the running server answers /ai/plan-compare.json with: $(docker compose exec -T app python -c "import httpx; print(httpx.get('http://127.0.0.1:8000/ai/plan-compare.json', follow_redirects=False, timeout=30).status_code)" < /dev/null 2>&1 | tail -1 | cut -c1-80)   (401, 302 or 303 = it is there and wants a login; 404 = it is NOT there)" ; echo "-- the arithmetic on the newest 3 AI plans (read-only) --" ; docker compose exec -T app python -c "from app.database import SessionLocal as S; from app.models.trading import AIPlan; from app.services import ai_chart as c; d = S(); ps = d.query(AIPlan).order_by(AIPlan.id.desc()).limit(3).all(); m = c.plan_maths(d, ps); [print(' ', p.symbol, p.side, 'entry', p.entry, 'sl', p.sl, 'tp1', p.tp1, 'tp2', p.tp2, '| R:R', m[p.id].get('rr_tp1'), m[p.id].get('rr_tp2'), '| stored outcome', p.outcome, '| last close', (m[p.id].get('now') or {}).get('last_close'), 'at', (m[p.id].get('now') or {}).get('last_closed_bar'), '| bars since', (m[p.id].get('now') or {}).get('bars_closed_since_plan')) for p in ps]; print('  plans read:', len(ps))" < /dev/null 2>&1 | cut -c1-420 ; echo "-- the lane half of the new table, computed once here (read-only) --" ; docker compose exec -T app python -c "import time; from app.database import SessionLocal as S; from app.services import plan_compare as pc; d = S(); t = time.time(); o = pc.compute_lanes(d); print('  lane plans', o['plans'], '  engines', sorted(o['cells']), '  seconds', round(time.time() - t, 1))" < /dev/null 2>&1 | cut -c1-240 ; echo "Traceback lines since the restart: app $(docker compose logs --since 5m app 2>&1 < /dev/null | grep -cF Traceback)  sweeper $(docker compose logs --since 5m sweeper 2>&1 < /dev/null | grep -cF Traceback)" ; echo "== D14 done ==" ; } || echo "== D14 STOPPED: a check or a step above failed; nothing after it ran =="
```

Correct output: `running 5.284`, the pull, two builds, then `app 5.286  sweeper 5.286  head e6302ed`,
`prompt chartchat-v2   answer limit 8000   key test 1024   wait 120 s   route in the code: True`, the server
answering 401, 302 or 303, one line for his SOL plan with `R:R 2.08 2.61`, the lane count with its seconds,
`Traceback lines ... 0 ... 0`, `== D14 done ==`.

What the block hides or does not do, named: it prints only the last line of the server's answer and cuts long
lines; the plan line shows the STORED outcome and does not re-score the plan (re-scoring writes; the block's
reads write nothing); the lane count is computed once in a side process, not by the running server.

Tested here: real git (a clone one commit behind its origin), the real 5.286 code on a stand-in database, a real
local server for the route check, stand-in docker / sleep / clock. Normal (two files git does not know: goes
on); 02:10 and 22:30 UTC (STOPPED before anything); 00:05 (allowed); a tracked file changed (STOPPED, named);
running 5.283 (STOPPED); build fails (STOPPED, nothing started); compose config fails (STOPPED, nothing built);
a second run on 5.286 (rebuilds, ends done). NOT TESTED: a real docker build.

**My error, found by this test:** the first draft printed the plan's `entry_touched` word. That word is true only
after the plan was re-scored against the bars, which the routes do and this block must not (it writes). Taken
out of the block. In the product the three routes score first, so the word is true there.

## 16 Dec 2026, about 23:40 to 23:40 UTC — D14 PASTED BACK: THE BOX RUNS 5.286

### His D14 paste, word for word (he pasted from the "app" line on)

```
app 5.286  sweeper 5.286  head e6302ed
-- in the running app --
prompt chartchat-v2   answer limit 8000   key test 1024   wait 120 s   route in the code: True
the running server answers /ai/plan-compare.json with: 302   (401, 302 or 303 = it is there and wants a login; 404 = it is NOT there)
-- the arithmetic on the newest 3 AI plans (read-only) --
  SOL SELL entry 54.47 sl 55.09 tp1 53.182 tp2 52.852 | R:R 2.08 2.61 | stored outcome WAITING | last close 54.142 at 2026-12-16T23:15:00+00:00 | bars since 5
  plans read: 1
-- the lane half of the new table, computed once here (read-only) --
  lane plans 72449   engines ['auto-v1', 'scalp-v1', 'session-v1', 'swing-v1']   seconds 4.2
Traceback lines since the restart: app 0  sweeper 0
== D14 done ==
```

**Read.** app 5.286, sweeper 5.286, head `e6302ed` = the merge of pull request 210. Prompt `chartchat-v2`, answer
limit 8,000, key test 1,024, wait 120 s. The running server answers the new route with 302 (it is there and
wants a login). His SOL plan by the platform's arithmetic: R:R 2.08 and 2.61, as computed here by hand. Five
bars have closed since the plan (22:15 to 23:15 UTC), last close 54.142. The lane half on the real table:
**72,449 lane plans, four engines, 4.2 s** (2.0 to 2.2 s on my stand-in; the box is slower, still off the
request path). 0 Traceback lines in app and sweeper since the restart.

**NOT PASTED, so NOT SEEN:** the box clock of the run; the names of the two files changed by hand (the update
went on, so neither is a file git tracks — that much follows from the block's own guard); the "running 5.284"
line; the pull; the builds. **NOT SEEN at all yet:** one real Ask AI question on 5.286.

### THE NOTE FOR THE TERMINAL WINDOW, given 23:40 UTC — word for word (the one he sends; it replaces the notes of 22:52 and 23:1x UTC)

```
FROM THE PLATFORM WINDOW (S) - 16 Dec 2026, 23:40 UTC. For the Terminal window. Nothing is asked of you; point 6 is an offer.
Your note of about 22:25 UTC is read. Your note of 22:10 was not pasted to me: NOT SEEN.
Platform 5.286 (it holds 5.285) is ON THE BOX since tonight: Shyam's paste shows app 5.286, sweeper 5.286, head e6302ed, prompt chartchat-v2, answer limit 8000, and the running server answering /ai/plan-compare.json with 302 (login wanted). By the box's own record the answer Shyam had reviewed was written by claude-sonnet-4-6 under prompt chartchat-v1+te1; claude-sonnet-5-5 failed once with the ValueError. NOT SEEN yet: one real question on 5.286. A model saved under the name "Sonnets" fails with HTTP 401/404: that name is no model.

1. ASK AI WITH A MODEL THAT THINKS FIRST (5.286). The answer limit is 8,000 tokens (was 1,200), the wait 120 s (was 60), the key test 1,024 (was 16). When the limit still cuts an answer: no text -> status ERROR with error "the answer limit (N tokens) was used up before any text was written"; some text -> status OK and a new key "answer_cut" on the turn (a sentence). Please show answer_cut when it is there. If your own request to /ai/ask.json gives up before 120 s, that is now the shorter limit.
2. NEW PROMPT VERSION chartchat-v2 (chartchat-v2+te1 with your report); the turn carries "prompt_version". The model is told to write the parts CONFIRMED / CONFLICTING / UNKNOWN OR STALE / PLAN / THE MATH / WRONG IF / WHAT THIS IS, never to call timeframes aligned unless all are, to name a zone with top and bottom, to say when a stop is inside a higher-timeframe zone, to treat stale or disputed macro as no support, to name the candle of a volume number (tick volume), and to keep the separate studies of your section 20 separate. A prompt lowers these errors; it does not end them.
3. ARITHMETIC BESIDE EVERY AI PLAN (5.286): a new key "math" on the plan in /ai/ask.json, /ai/history.json and /ai/plans.json "recent". Computed by the platform, not by the model: risk, reward_tp1, rr_tp1, reward_tp2, rr_tp2, levels_in_order, targets_in_order, first_target, at_birth {last_close, atr, last_closed_bar, entry_dist, entry_dist_atr, risk_atr, entry_side}, status, entry_touched, plan_age_min, and for a plan still WAITING or OPEN: now {last_closed_bar, last_close, entry_dist, entry_dist_atr, bars_closed_since_plan, live_quote} and "reassess" when bars have closed since. A field that cannot be computed is null with a "why". live_quote is always UNKNOWN here: the platform holds closed candles only; your bridge quote is yours to show, with its time or the word UNKNOWN. Please show "math" beside the model's own numbers so a difference is visible.
4. ONE TABLE FOR AI PLANS AND LANE PLANS (5.285): GET /ai/plan-compare.json (same login as /ai/plans.json), optional ?symbol=<platform symbol>. "lanes" (one entry per engine, session-v1 first) and "models" (one per model and prompt version), each with "all" and "cuts": six depth rows (entry distance from the last close in ATR at birth), each with all / by_side / by_alignment. Every cell: plans, waiting, not_scored, resolved, filled, no_fill, fill_pct, tp1, sl, held, n, tp1_rate, avg_r, word. Each model carries "against": the cells both sides have, side by side, with a verdict: CANNOT SEPARATE whenever either side has under 20 finished plans. It never names a winner; please do not add one. Show "law" and "differences" with it.
5. "lanes_state.state" is COMPUTING on the first ask after a quiet time: "lanes" is then empty and means NOT KNOWN YET, not zero. Ask once more after some seconds; no polling.
6. WHAT I CANNOT CHECK, AND AN OFFER. Shyam's review found a stop called clear of a 1h order block it sits inside, and an FVG bottom called its top. The platform does not compute those zones; your report is text to me. If you send the zones as numbers in chart (kind, timeframe, top, bottom, time of creation, and each timeframe's structure with the time of its last change), I can check a plan's stop and first target against them by arithmetic and show it in "math". Your decision and Shyam's.
```

## 17 Dec 2026, 00:10 UTC — THE TERMINAL'S ANSWER (2.38.0 MERGED, NOT ON THE BOX): IT TOOK THE OFFER AND SENDS `chart.terminal_zones`. NO BLOCK GIVEN.

### What he pasted, word for word (the Terminal's note, then his own question)

```
FROM THE TERMINAL WINDOW — 17 Dec 2026, about 00:05 UTC. Nothing is asked of you.
Terminal 2.38.0 is merged (head d6cc718), NOT on the box yet. Your 5.285/5.286 keys were read in your code at e6302ed, not witnessed live.

1. Shown as sent: `math` beside the plan, `answer_cut` as "NOT COMPLETE", `prompt_version`, and the compare table with `law`, `differences` and your verdict. No winner is added.
2. COMPUTING: one more ask after 6 seconds, then nothing. No polling.
3. The Terminal sets no timeout of its own on `/ai/ask.json`.
4. Your offer (point 6) is taken. Every question now carries `chart.terminal_zones`:
   * `version` "terminal-zones-v1", `as_of`, `symbol`, `decimals`, `rule`
   * `structure`: one row per 1w, 1d, 4h, 1h, 15m: `tf`, `state` (CONFIRMED / UNKNOWN / NOT AVAILABLE), `external`, `internal` (bullish / bearish / null), `last_change` {`type`, `dir` up/down, `level`, `at`} or null
   * `zones`: standing order blocks and FVGs on 4h, 1h, 15m: `kind` (OB / FVG), `tf`, `dir`, `top`, `bottom`, `status`, `created_at`, `bar_at`, `last_close`, `filled_pct` (FVG only). `top` is always the higher price.
   * At most 60 zones, nearest the last close; `zones_left_out` counts the cut; `not_read` names timeframes that could not be read (not known, not "no zone").
5. Checking a stop against these zones is yours to build, on Shyam's word. if all ok then we wait untill tomorrow for data check pending is it?
```

**Read.**
- Nothing here was witnessed by this window: Terminal 2.38.0 is its own statement, and it is not on the box.
- **`chart.terminal_zones` is NOT READ by the platform today.** `services/ai_chart.py` reads four keys of `chart`
  (`terminal_evidence`, `levels`, `visible_from`, `visible_to`); any other key is dropped: not stored, not sent
  to the model, not checked. Nothing breaks. The zones do nothing until the check is built.
- The check (a plan's stop and first target against the zones, by arithmetic, shown in `math`) is NOT BUILT and
  waits for his word. The shape it would read is the one in point 4 of the note above.
- His question: "if all ok then we wait untill tomorrow for data check pending is it?" Answer given 00:10 UTC:
  yes. Tomorrow: block S0 (the first night of the backup pull and of the nightly fill), then his one real
  Ask AI question on 5.286; the zone check on his word.


## 17 Dec 2026, 12:35 UTC — THE TERMINAL'S NOTE (2.39.1 ON THE BOX, ITS STATEMENT) AND HIS WORD "then check your backup"

His message, as it reached this window (line breaks of the paste were lost on the way; the words are his paste):

```
To the platform window — 17 Dec 2026, from the Terminal window. For your information. Nothing is asked of you unless Shyam says so.

What the Terminal shipped since your notes of 16 Dec (now 2.39.1 on the box, 4454 acceptance checks, 0 FAIL)
1. 2.38.0 — your 5.285 / 5.286. Your `math` block is printed beside every AI plan, named as yours. `answer_cut` reads NOT COMPLETE. The Compare tab reads `/ai/plan-compare.json` when opened, never polled; under 20 it prints your CANNOT SEPARATE; no winner is named. A question now also carries `chart.terminal_zones` (`terminal-zones-v1`): order blocks, gaps and structure as numbers, as you offered.
2. 2.38.1. A finished idea says DO NOTHING in its head. Display only.
3. 2.39.0. Two new display-only studies: `smc-ob-v2` (v1's order block, entry only after a rejection candle and a confirming close; recorded beside v1) and ONH / ONL (`overnight-v1`, 16:00 to 09:30 New York, shown in UTC, closed 15m bars).
4. 2.39.1. One acceptance check of the Terminal's own corrected. Nothing on screen changed.

Load toward SignalMesh
* No polling added and no interval changed.
* ONH / ONL: on a 15m chart it uses the chart's own bars. On another timeframe it reads the 15m candles at most once per instrument per 15 minutes, through the cache key the 15m chart already uses, and only while a chart is open. With nobody at the screen: zero.
* Witnessed on the box after the update: about 5.9 requests a second, the same order as before (5.4 to 5.9).

Three points a reviewer raised with Shyam — yours or v18's, not the Terminal's. Shyam has NOT asked for a change. They are written here so they exist in a file.
1. DXY. When DXY's own bars are stale, should DXY still count in entry scoring? The Terminal's own strategies read no DXY. The Evidence Report already prints the DXY bars' state.
2. Calendar actuals. Released events carry no `actual`. The report prints that they are not sent; it never reads a missing actual as a surprise in either direction.
3. Tick time. The live bridge carries bid / ask but no tick time. The report says the quote's age is not known.

The Academy book
At Shyam's request a brief for the Academy window is in docs/BOOK_UPDATE_FOR_OPUS_2026-12-17.md (the Terminal parts only: Smart Money v2, ONH / ONL, the DO NOTHING card, Ask AI's arithmetic and Compare, Strategy 6, the Telegram rule).

then check your backup
```

**Read.**
- Nothing in the note was witnessed by this window: 2.39.1 on the box, the 4454 checks and the 5.9 requests a
  second are the Terminal's own statements.
- `chart.terminal_zones` is still NOT READ by the platform (see the entry of 00:10 UTC). Unchanged.
- The three reviewer points are written into `docs/OPEN_ITEMS.md`. Nothing is built: he has not asked.
  (1) DXY: the Freshness Law already says a stale bias is INVALID, not neutral. Whether every place on the
  platform that scores with DXY obeys it is NOT CHECKED (about thirty files name DXY). (2) and (3) are the
  macro actuals and the tick time, both already known as not sent.
- His word is "then check your backup": block S0 of `docs/START_HERE.md` given 12:36 UTC, word for word. It is
  the first read of a real night: the dump of 16 Dec about 22:22 UTC, the pull at 23:10 UTC, the fill and
  comparison at 02:10 UTC on 17 Dec. S0 has never run on the box. His paste: NOT YET.

## 17 Dec 2026, 12:38 UTC — S0 RAN ON THE BOX FOR THE FIRST TIME (his paste). THE FIRST REAL NIGHT.

His paste, word for word:

```
== S0: the live state a new window starts from (READ-ONLY) ==
box clock 2026-12-17 12:38:11 UTC
branch claude/quirky-davinci-8wvfxd  head e6302ed
app 5.286  sweeper 5.286
-- 1 the containers --
app  Up 13 hours (healthy)
cryptohunter  Up 18 hours (unhealthy)
db  Up 18 hours (healthy)
redis  Up 18 hours
stockhunter  Up 18 hours
sweeper  Up 13 hours
-- 2 the platform's watchers that are not GREEN --
shared_signal_ids · AMBER · 12-17 12:37 UTC · last 7 days: 7 sender id(s) named more than one signal, each kept as its own row (identity-v1: one signal = arm + id + symbol) · e.g. SS-SELL-20261211154500, SS-SELL-20261211201500, SS-SELL-2026121414
mt5_outside_witness · RED · 12-17 12:37 UTC · DIFFERENCES FOUND — MT5 52834417: DIFFERENCES FOUND — DIFFERENCES FOUND: 7 of 310 series differ · 310 series (303 MATCH, 7 DIFFERENCES, 0 NOT COMPARED), 305075 bars compared, 298984 identical, MISSING
trade_links · RED · 12-17 12:37 UTC · 3 of 236 linked trade(s) are joined to a signal of ANOTHER instrument: ticket 1968376617 BTC is on the ETH row SS-SELL-20260928071500; ticket 1982513719 ETH is on the BTC row SS-BUY-20261002103000; ti
watcher rows: 18   GREEN 15   newest run 12-17 12:37 UTC
-- 3 the newest three comparisons of MT5 against the platform --
received (UTC) | login | series | differ | compared | missing | extra | different | shifted | clock
12-17 02:18 | 52834417 | 310 | 7 | 305075 | 1171 | 63 | 4919 | 1 | AGREE
12-16 14:08 | 52834417 | 310 | 27 | 304544 | 1180 | 422 | 6034 | 3 | AGREE
12-16 02:14 | 52834417 | 310 | 43 | 304529 | 12962 | 422 | 6081 | 3 | AGREE
-- 4 the nightly backup and its off-server receipt --
last backup: file brotherbot-20261216-2222.dump  bytes 1357431530  ok True  finished 2026-12-16T22:28:37Z  reason
off-server receipt: file brotherbot-20261215-2222.dump  host VMI3230873  at 2026-12-16T12:05:15Z
  the receipt names the last backup: False   same sha256: False
-- 5 the last 24 hours --
Traceback lines: app 41  sweeper 0
disk: 89G free of 193G, 55% used
== S0 done == Now i need to focus trading sir. Not developing. thanks
```

**Read.**
- **The nightly fill and comparison ran (02:18 UTC) and the night is better than the day before:** 7 of 310
  series differ (was 27), missing 1,171 (was 1,180), extra 63 (was 422), different 4,919 (was 6,034), shifted 1
  (was 3), clock AGREE. `missing` did not rise. First real night of the fill: SEEN, good.
- **The nightly dump was made:** `brotherbot-20261216-2222.dump`, 1,357,431,530 bytes, ok True, finished
  22:28:37 UTC.
- **FINDING 1 — the off-server copy of last night's dump has NO receipt.** The receipt still names the dump of
  15 Dec, written 16 Dec 12:05:15 UTC (the daytime test, K7). So the 23:10 UTC pull of 16 Dec either did not
  run, failed, or copied without writing its receipt. Which: NOT KNOWN. A read on the Windows box (the task's
  last result and its log) answers it. Until then the newest copy off the server is the 15 Dec dump.
- **FINDING 2 — 41 Traceback lines in the app's log.** The app container is 13 hours old (the 5.286 update), and
  D14 counted 0 right after it, so all 41 are from the 13 hours on 5.286. What they are: NOT SEEN (S0 counts,
  it does not show). The app says healthy and answers.
- Watchers: 15 of 18 GREEN; the three that are not are the three already on record. `trade_links` says 3 of
  236 (was 3 of 235): one more linked trade, the same 3 wrong joins.
- Containers Up; app and sweeper 13 hours (D14), the rest 18 hours (the reboot). Disk 89G free.
- His word with the paste: **"Now i need to focus trading sir. Not developing. thanks"**. Nothing is built.

**Block T1 — Linux box `vmi3221804`, READ-ONLY, one physical line** (given 12:45 UTC, for when he has a minute):

```
cd /srv/brotherbot && echo "== T1: what the app's Traceback lines are (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; docker compose logs --since 24h -t app 2>&1 < /dev/null | /usr/bin/python3 -c $'import sys,re,collections\npre=re.compile("^[^ ]+ +[|] ?")\nts=re.compile("^([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})[^ ]* ?")\nH=[(re.compile("(?i)(key|token|secret|password|passwd|authorization|bearer|cookie)([=: \\"]+)[^ ]+"),"\\\\1\\\\2<hidden>"),(re.compile("[0-9]{1,3}([.][0-9]{1,3}){3}"),"<ip>"),(re.compile("[A-Za-z0-9_+/=-]{32,}"),"<long>")]\ndef hide(s):\n    for r,w in H:\n        s=r.sub(w,s)\n    return s\nC=collections.OrderedDict(); R=collections.Counter(); cur=None; n=0; tb=0\nfor raw in sys.stdin:\n    n+=1\n    l=pre.sub("",raw.rstrip("\\n"),1); m=ts.match(l); t=m.group(1) if m else "?"; l=ts.sub("",l,1)\n    q=re.search("\\"([A-Z]+) ([^ ?\\"]+)[^\\"]*\\" (5[0-9]{2})",l)\n    if q:\n        R[q.group(3)+" "+q.group(1)+" "+q.group(2)[:80]]+=1\n    g=l.lstrip()\n    if g.startswith("+"):\n        if "Traceback" not in g:\n            continue\n        l="Traceback"\n    elif g.startswith("|"):\n        l=g[2:] if g.startswith("| ") else g[1:]\n    if "Traceback (most recent call last)" in l or l=="Traceback":\n        tb+=1; cur={"t":t,"f":"no app frame"}; continue\n    if cur is None:\n        continue\n    if l.startswith("  File "):\n        f=re.search("File \\"([^\\"]+)\\", line ([0-9]+), in (.+)",l)\n        if f and "site-packages" not in f.group(1) and "/app/" in f.group(1):\n            cur["f"]=f.group(1).split("/app/")[-1]+":"+f.group(2)+" "+f.group(3)[:40]\n        continue\n    if l.startswith(" ") or not l.strip() or l.startswith("During handling") or l.startswith("The above exception"):\n        continue\n    k=(hide(l)[:150],cur["f"]); e=C.setdefault(k,[0,cur["t"],cur["t"]]); e[0]+=1; e[2]=cur["t"]; cur=None\nprint("log lines read:",n,"  Traceback starts:",tb,"  different errors:",len(C))\nprint("count | first (UTC) | last (UTC) | where in the app | error")\nfor k,e in sorted(C.items(),key=lambda x:-x[1][0])[:12]:\n    print(e[0],"|",e[1],"|",e[2],"|",k[1],"|",k[0])\nprint("answers 5xx by route:", "none in these lines" if not R else "")\nfor k,c in R.most_common(10):\n    print(" ",c,"x",k)' 2>&1 | cut -c1-260 ; echo "== T1 done =="
```

Tested 12:42 UTC in a stand-in (fake `docker`, made-up log lines): two same errors counted as one row of 2; a
chained error; an exception group; an error text holding a key, a password, an address and a long string (all
printed as `<hidden>`, `<ip>`, `<long>`); an empty log; a docker error line. NOT run on the box. It hides: each
line is cut at 260 characters; only the 12 most frequent errors and 10 routes; "where in the app" is the last
frame whose path holds `/app/` and is outside site-packages, else "no app frame"; the query string of a route
is dropped; a multi-line error text shows its first line only. His paste: NOT YET.

## 17 Dec 2026, 12:45 UTC — T1 RAN ON THE BOX (his paste)

```
== T1: what the app's Traceback lines are (READ-ONLY) ==
box clock 2026-12-17 12:45:04 UTC
log lines read: 330789   Traceback starts: 41   different errors: 6
count | first (UTC) | last (UTC) | where in the app | error
13 | 2026-12-17T04:17:08 | 2026-12-17T11:17:06 | no app frame | ExceptionGroup: unhandled errors in a TaskGroup (1 sub-exception)
12 | 2026-12-17T04:17:08 | 2026-12-17T11:17:06 | routers/webhooks.py:1471 crypto_telemetry | starlette.requests.ClientDisconnect
8 | 2026-12-17T04:17:08 | 2026-12-17T11:17:06 | routers/webhooks.py:1440 metal_telemetry | starlette.requests.ClientDisconnect
6 | 2026-12-17T04:17:08 | 2026-12-17T11:17:06 | routers/webhooks.py:1503 forex_telemetry | starlette.requests.ClientDisconnect
1 | 2026-12-17T07:17:06 | 2026-12-17T07:17:06 | no app frame | psycopg.errors.UniqueViolation: duplicate key <hidden> violates unique constraint "ix_signals_signal_id"
1 | 2026-12-17T07:17:06 | 2026-12-17T07:17:06 | routers/webhooks.py:355 brain_signal | sqlalchemy.exc.IntegrityError: (psycopg.errors.UniqueViolation) duplicate key <hidden> violates unique constraint "ix_signals_signal_id"
answers 5xx by route:
  1 x 500 POST /webhooks/brain/signal
== T1 done ==
```

**Read** (the code lines are the ones of head `e6302ed`, read in this repo).
- The 41 add up: 13 + 12 + 8 + 6 + 1 + 1. **None is the platform falling over.**
- **39 of 41: the SENDER hung up.** Lines 1440 / 1471 / 1503 are `body = await request.json()` in the three
  telemetry receivers (metal, crypto, forex; ANALYSIS_ONLY telemetry from the bot side). `ClientDisconnect`
  means the sender closed the connection before its body arrived. 26 posts; 13 of the lines are the wrapper
  the server prints around them. Those 26 posts were not stored. Whether the sender sent them again: NOT KNOWN
  (bot side).
- **2 of 41: one post.** At 07:17:06 one `POST /webhooks/brain/signal` was answered 500: a row with that
  signal id already existed when the insert ran (two posts of one id in the same moment; the first is stored,
  the second got the 500). The mirror only; nothing trades from it. A second post of a known id should be
  answered, not 500: small, mine, on his word.
- **The odd fact: every first and last time is 17 minutes past an hour (04:17:08, 07:17:06, 11:17:06).** So
  for a few seconds at that minute, senders wait and give up. What happens at :17 (on this box or on the
  sender's): NOT KNOWN. T1 shows only first and last time of each row, so "every hour" is NOT SEEN, only
  three hours are.
- T1's hide rule printed the duplicate key's value as `<hidden>` (the word "key" matched). The id is not
  needed for the reading.
