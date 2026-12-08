# Blocks of 2026-12-08, window R — the box is out of memory; "the Terminal does not update"

Every block here is READ-ONLY. Nothing in this file updates, restarts, deletes or writes a row.
Paste one block, paste its whole output back, then the next step is written from what it shows.

## W1 — one witness for the whole question. Linux box: vmi3221804. Read-only

What it reads, in order: (1) the platform checkout and version, (2) memory by container and the restart
counts, (3) the sweeper's own memory lines and which snapshot computes finished, (4) the database: how many
lane rows the Evidence Lab loads, and WHETHER DATA IS STILL ARRIVING (candles, signals, trades, posts),
(5) the Terminal: its checkout, its version, how many entries its cache holds, whether it can reach the
platform, its last error lines.

It loads nothing heavy: five SQL aggregates in the database container, one `curl` to the Terminal's own health
route, log reads. The database session is set read-only before the first query.

```
cd /srv/brotherbot && echo "== 1. PLATFORM CHECKOUT ==" ; git rev-parse --abbrev-ref HEAD ; git log -1 --format='%h %ci %s' | cut -c1-110 ; echo "uncommitted files: $(git status --porcelain | wc -l)" ; docker compose exec -T app python -c "import app; print('app version', app.__version__)" ; echo "== 2. MEMORY ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; free -m | sed -n 1,3p ; docker stats --no-stream --format '{{.Name}}  {{.MemUsage}}' ; docker inspect -f '{{.Name}} restarts={{.RestartCount}} started={{.State.StartedAt}} oomkilled={{.State.OOMKilled}}' $(docker compose ps -q sweeper) signalmesh-terminal ; echo "== 3. SWEEPER LOG (since its last start) ==" ; docker compose logs --no-log-prefix sweeper 2>&1 | grep -E 'SWEEP MEMORY' | tail -6 | cut -c1-280 ; docker compose logs --no-log-prefix sweeper 2>&1 | grep -E 'snapshot .* (computed in|compute failed)|hit check stages|sweeper process started' | tail -16 | cut -c1-200 ; echo "== 4. DATABASE (read-only session) =="
docker compose exec -T db psql -U brotherbot -d brotherbot -X -q -P pager=off <<'SQL'
set default_transaction_read_only = on;
\echo -- A. lane_observations: rows the Evidence Lab loads as whole objects --
select count(*) as all_rows,
       count(*) filter (where engine not in ('auto-v2','scalp-v2','session-v2','swing-v2') and decision <> 'WAIT' and entry_dist_atr is not null) as lab_rows,
       round(avg(pg_column_size(context)) filter (where decision <> 'WAIT')) as context_bytes,
       round(avg(pg_column_size(macro)) filter (where decision <> 'WAIT')) as macro_bytes,
       pg_size_pretty(pg_total_relation_size('lane_observations')) as table_size
from lane_observations;
\echo -- B. lab rows added per day, last 7 days --
select created_at::date as day, count(*) as lab_rows_added from lane_observations
where created_at > now() - interval '7 days' and engine not in ('auto-v2','scalp-v2','session-v2','swing-v2') and decision <> 'WAIT' and entry_dist_atr is not null
group by 1 order by 1;
\echo -- C. candles: newest bar by timeframe and source (is data still arriving?) --
select tf, source, count(distinct symbol) as symbols, max(ts) as newest_bar, date_trunc('second', now() - max(ts)) as age
from candles where ts > now() - interval '2 days' and tf in ('1m','15m') group by tf, source order by tf, newest_bar desc;
\echo -- D. signals heard, by sender --
select system, count(*) filter (where created_at > now() - interval '24 hours') as last_24h, max(created_at) as newest, date_trunc('second', now() - max(created_at)) as age
from signals where created_at > now() - interval '7 days' group by system order by system;
\echo -- E. trades --
select count(*) as trades, max(open_time) as newest_open, max(updated_at) as newest_update,
       count(*) filter (where signal_id is null and open_time > now() - interval '14 days') as no_signal_14d from trades;
\echo -- F. posts received in the last hour, by door --
select endpoint, count(*) as posts, max(created_at) as newest, min(status_code) as min_status, max(status_code) as max_status
from webhook_logs where created_at > now() - interval '1 hour' group by endpoint order by posts desc limit 10;
\echo -- G. database clock --
select now() as db_now_utc;
SQL
echo "== 5. TERMINAL ==" ; git -C /srv/signalmesh-terminal rev-parse --abbrev-ref HEAD ; git -C /srv/signalmesh-terminal log -1 --format='%h %ci %s' | cut -c1-110 ; curl -s -m 20 -o /tmp/smt_health.json -w 'terminal health route: http=%{http_code} seconds=%{time_total}\n' http://127.0.0.1:8090/api/terminal/health ; docker compose exec -T app python -c "import json,sys; d=json.load(sys.stdin); a=d.get('adapter') or {}; u=d.get('upstream') or {}; print('terminal version', a.get('version'), '| cache', a.get('cache')); print('terminal says the platform is:', {k: u.get(k) for k in ('reachable','ok','state','note')})" < /tmp/smt_health.json ; docker exec signalmesh-terminal python -c "import httpx,time; from signalmesh_terminal.config import get_settings; u=get_settings().signalmesh_url.rstrip('/'); t=time.time(); r=httpx.get(u+'/readyz', timeout=20); print('platform /readyz seen from inside the terminal:', r.status_code, round(time.time()-t,2), 's')" ; echo "terminal error-like log lines, last 60 min: $(docker logs --since 60m signalmesh-terminal 2>&1 | grep -ciE 'error|traceback|timeout|unreachable|exception')" ; docker logs --since 60m signalmesh-terminal 2>&1 | grep -iE 'error|traceback|timeout|unreachable|exception' | sed -E 's/\?[^ "]*//' | tail -6 | cut -c1-220 ; rm -f /tmp/smt_health.json ; echo "== W1 done =="
```

**Correct output:** five headed sections ending in `== W1 done ==`. No password is asked. If `psql` prints
`ERROR: cannot execute ... in a read-only transaction`, that is the guard working and a fault in this block —
paste it.

**How each line is read (written BEFORE the paste, so the reading cannot be bent to fit it):**

- **4A `lab_rows`** — measured here on 8 Dec with made-up rows of the recorder's shape (753 bytes of context):
  one Evidence Lab compute peaks at **12.1 MB per 1,000 lab rows** (45,000 → 633 MB, 90,000 → 1,178 MB,
  180,000 → 2,270 MB; a straight line) and the process keeps over 80 % of the peak afterwards. So
  `lab_rows × 12.1 / 1000` MB is the sweeper's predicted peak from this one snapshot. If that lands between
  about 2,000 and 3,100 MB, the Evidence Lab alone explains the kills. If it lands under 1,000 MB, it does NOT,
  and the cause is something else (then section 3's thread names say what was alive).
  `context_bytes` far from 753 scales the figure.
- **4B** — how fast the figure grows. The table gains rows every closed bar, so the peak rises every day; this
  is why 6 Dec stood at 1.8–2.6 GB and 8 Dec is killed at 3.1 GB with no code change to the lab.
- **4C** — the answer to "the Terminal does not update". `age` of the newest `1m` bar per source: a few minutes
  = data is arriving and the fault is in the Terminal or between it and the platform; hours = the SENDER (the MT5
  reporter on the Windows side, or the crypto feed) stopped, and neither the platform nor the Terminal lost it.
- **4D / 4E / 4F** — the same question for signals, trades and every door: which sender went quiet, and when.
- **5 `cache`** — `entries` is how many answers the Terminal's cache holds. Its cache never removes an entry
  (code read, `adapter/signalmesh_terminal/cache.py`), and five of its study routes put the newest bar's time
  in the key, so a new closed bar makes new entries for ever. Tens of thousands of entries = that is the 4.35 GB.
  A few hundred = it is not, and the Terminal session must look elsewhere.
- **5 `/readyz seen from inside the terminal`** — over 2 s or a failure = the Terminal is waiting on a slow
  platform (the box has no memory left); under 0.5 s = the road is clear.

**What it hides:** the sweeper's log starts at the container's last start (about 45 minutes back); a compute
still running prints no line; `docker stats` is one instant; 4C sees the last two days only; the Terminal's
`entries` counts answers, not bytes.


## W1 WAS AT FAULT — sections 4 and 5 never came back (his paste, 8 Dec 10:56 UTC box clock). Use W2 and W3

W1 was THIRTY lines (a here-document for the SQL). Pasted into a terminal, the lines after the first were typed
ahead while the first was still running, and his paste back shows them printed between the outputs; it stops at the
header of section 4. Likeliest reason, NOT proven: `docker compose exec -T` in section 1 forwards the terminal's
input and swallowed part of the here-document. The stray lines that reached the shell are SQL words; none of them
is a command that can write (each is a syntax error or "command not found" to bash). **Law for this file from here:
ONE PHYSICAL LINE per block, no here-document, and every `docker … exec` that does not need input gets
`< /dev/null`.**

## W2 — the database half again, and the one uncommitted file. Linux box: vmi3221804. Read-only (ONE line)

```
cd /srv/brotherbot && echo "== W2: 1. the uncommitted file ==" ; git status --porcelain | cut -c1-120 ; echo "== W2: 2. disk and swap ==" ; df -h / | tail -1 ; echo "swap devices: $(swapon --show --noheadings | wc -l)" ; echo "== W2: 3. database (the session refuses every write) ==" ; docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off -c "select 'A lane rows' as q, count(*) as all_rows, count(*) filter (where engine not in ('auto-v2','scalp-v2','session-v2','swing-v2') and decision <> 'WAIT' and entry_dist_atr is not null) as lab_rows, round(avg(pg_column_size(context)) filter (where decision <> 'WAIT')) as context_bytes, round(avg(pg_column_size(macro)) filter (where decision <> 'WAIT')) as macro_bytes, pg_size_pretty(pg_total_relation_size('lane_observations')) as table_size from lane_observations" -c "select 'B lab rows per day' as q, created_at::date as day, count(*) as lab_rows_added from lane_observations where created_at > now() - interval '7 days' and engine not in ('auto-v2','scalp-v2','session-v2','swing-v2') and decision <> 'WAIT' and entry_dist_atr is not null group by 2 order by 2" -c "select 'C candles' as q, tf, source, count(distinct symbol) as symbols, max(ts) as newest_bar, date_trunc('second', now() - max(ts)) as age from candles where ts > now() - interval '2 days' and tf in ('1m','15m') group by tf, source order by tf, newest_bar desc" -c "select 'D signals' as q, system, count(*) filter (where created_at > now() - interval '24 hours') as last_24h, max(created_at) as newest, date_trunc('second', now() - max(created_at)) as age from signals where created_at > now() - interval '7 days' group by system order by system" -c "select 'E trades' as q, count(*) as trades, max(open_time) as newest_open, max(updated_at) as newest_update, count(*) filter (where signal_id is null and open_time > now() - interval '14 days') as no_signal_14d from trades" -c "select 'F posts last hour' as q, endpoint, count(*) as posts, max(created_at) as newest, min(status_code) as min_status, max(status_code) as max_status from webhook_logs where created_at > now() - interval '1 hour' group by endpoint order by posts desc limit 10" -c "select 'G clock' as q, now() as db_now_utc, current_setting('default_transaction_read_only') as read_only" < /dev/null ; echo "== W2 done =="
```

**Correct output:** three headed sections ending `== W2 done ==`; the last table reads `read_only | on`.
Tested here on 8 Dec against the real schema (empty tables) with the same SQL.
**Reading rules: the ones written under W1 for 4A–4F, unchanged.** Section 1 prints the NAME of the file git
sees as changed (W1 counted 1; the handoff of the same morning counted 0). Section 2 is what a swap file needs
before its command may be written: free disk, and that no swap exists.

## W3 — the Terminal half again. Linux box: vmi3221804. Read-only (ONE line). PASTE BEFORE ANY TERMINAL RESTART

```
cd /srv/signalmesh-terminal && echo "== W3: 1. terminal checkout ==" ; git rev-parse --abbrev-ref HEAD ; git log -1 --format='%h %ci %s' | cut -c1-110 ; echo "== W3: 2. memory now ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; free -m | sed -n 2p ; docker stats --no-stream --format '{{.Name}}  {{.MemUsage}}' signalmesh-terminal brotherbot-sweeper-1 < /dev/null ; echo "== W3: 3. terminal health ==" ; curl -s -m 20 -o /tmp/smt_health.json -w 'health route: http=%{http_code} seconds=%{time_total}\n' http://127.0.0.1:8090/api/terminal/health ; docker exec -i signalmesh-terminal python -c "import json,sys; d=json.load(sys.stdin); a=d.get('adapter') or {}; u=d.get('upstream') or {}; print('terminal version', a.get('version'), '| cache', a.get('cache')); print('terminal says the platform is:', {k: u.get(k) for k in ('reachable','ok','state','note')})" < /tmp/smt_health.json ; docker exec signalmesh-terminal python -c "import httpx,time; from signalmesh_terminal.config import get_settings; u=get_settings().signalmesh_url.rstrip('/'); t=time.time(); r=httpx.get(u+'/readyz', timeout=20); print('platform /readyz seen from inside the terminal:', r.status_code, round(time.time()-t,2), 's')" < /dev/null ; echo "== W3: 4. terminal log, last 60 min ==" ; echo "error-like lines: $(docker logs --since 60m signalmesh-terminal 2>&1 | grep -ciE 'error|traceback|timeout|unreachable|exception')" ; docker logs --since 60m signalmesh-terminal 2>&1 | grep -iE 'error|traceback|timeout|unreachable|exception' | sed -E 's/\?[^ "]*//' | tail -6 | cut -c1-220 ; rm -f /tmp/smt_health.json ; echo "== W3 done =="
```

**Correct output:** four headed sections ending `== W3 done ==`. `cache` prints `entries`.
**Why before a restart:** a restart empties the cache, and `entries` is the evidence for or against the leak read
in the code. Reading rules: the ones under W1 for section 5, unchanged.

## NOTE FOR THE TERMINAL WINDOW (copy as it is)

From the platform window, 2026-12-08. Nothing in your repository was edited from here.

**Witnessed on the box (Shyam's pastes, 7–8 Dec):** `signalmesh-terminal` uvicorn (`--workers 1`, port 8090) was
OOM-killed by the kernel at 3.0 GB on 7 Dec 22:53 box clock (a platform backfill had taken the memory; the kernel
chose the Terminal), restarted by itself, and stood at **4.35 GB after 12.5 hours** on 8 Dec — about 0.3 GB an hour.
The box has 11.7 GB and no swap. Your container has no memory limit.

**Read in your code (branch `claude/vibrant-albattani-kxhfwv`, head `7675020`, 2.30.1) — NOT measured:**
- `adapter/signalmesh_terminal/cache.py`: `TTLCache._store` never loses an entry. An expired answer is replaced
  only when the SAME key is asked again; nothing sweeps the rest.
- `adapter/signalmesh_terminal/routes.py` puts the newest bar's time in the key: `smc:{sym}:{tf}:{last bar}:{n}`
  (the `/smc` route and the chart-read route, which asks five timeframes a call), `studies:{sym}:{tf}:{last bar}:{n}:{day}`,
  and `swing:` / `zigzag:` / `strategies:` on that same key. Each new closed bar of each symbol and timeframe asked
  for makes new entries, each a whole analysis, and the old ones stay.
- That fits a steady climb. It is a hypothesis until `entries` is read.

**The read that decides it (no login, already in your health route):** `GET /api/terminal/health` →
`adapter.cache.entries`. The platform window's block W1 prints it once. Tens of thousands = this is the memory;
a few hundred = it is not, look elsewhere (the recorder's series, the notifier, the journal reads).

**Asked of you, your decision how:** drop expired entries when writing (or cap the store), and log `entries` and
the process RSS before and after so the fix is measured, not assumed; consider a `mem_limit` on the container so a
leak restarts the Terminal alone and cannot take the box.

**Also yours to answer for Shyam ("terminal not update data"):** W1 section 4C prints the newest candle per
source in the platform's database with its age, and section 5 times the platform from inside your container. If
the platform's bars are minutes old and your screen is not, the stale read is on your side of the line.
