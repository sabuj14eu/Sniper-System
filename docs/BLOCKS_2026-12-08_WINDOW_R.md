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

## W4 — when each container last started, the reporter's posts, the newest bar per symbol. Linux box: vmi3221804. Read-only (ONE line)

```
cd /srv/brotherbot && echo "== W4: 1. containers: when each last started ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; docker inspect -f '{{.Name}} created={{.Created}} started={{.State.StartedAt}} last_stop={{.State.FinishedAt}} last_exit={{.State.ExitCode}} restarts={{.RestartCount}}' signalmesh-terminal brotherbot-sweeper-1 brotherbot-app-1 < /dev/null | cut -c1-220 ; free -m | sed -n 2p ; docker stats --no-stream --format '{{.Name}}  {{.MemUsage}}' signalmesh-terminal brotherbot-sweeper-1 brotherbot-app-1 < /dev/null ; curl -s -m 20 http://127.0.0.1:8090/api/terminal/health | grep -o '"cache":{[^}]*}' ; echo "== W4: 2. kernel kills today (empty = none readable) ==" ; (dmesg -T 2>/dev/null || echo "dmesg NOT readable by this user") | grep -iE 'killed process|NOT readable' | tail -6 | cut -c1-200 ; echo "== W4: 3. the MT5 reporter's posts (/api/v1/heartbeat...) in the app's own log, per 10 minutes: time, route, status, count ==" ; docker compose logs -t --no-log-prefix --since 200m app 2>&1 | grep -E '"POST /api/v1/heartbeat' | awk '{ b=substr($1,12,4) "0"; r="?"; if (match($0,/POST [^ ?"]+/)) r=substr($0,RSTART+5,RLENGTH-5); s="?"; if (match($0,/HTTP\/1\.[01]" [0-9][0-9][0-9]/)) s=substr($0,RSTART+RLENGTH-3,3); c[b " " r " " s]++ } END { for (k in c) print k, c[k] }' | sort ; echo "== W4: 4. newest bar, counted by symbol (how many symbols stop at each minute) ==" ; docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off -c "select tf, newest_bar, count(*) as symbols, min(symbol) as example from (select symbol, tf, max(ts) as newest_bar from candles where ts > now() - interval '1 day' and tf in ('1m','15m','1h') group by symbol, tf) x group by tf, newest_bar order by tf, newest_bar desc limit 18" -c "select now() as db_now_utc" < /dev/null ; echo "== W4 done =="
```

**Read back (his paste, box clock 2026-12-08 11:19:09 UTC):**
- `signalmesh-terminal` stopped 11:03:41 and started 11:03:43 UTC, `restarts` 1 → 2: the process DIED and Docker's
  restart policy brought it back (`last_exit` means nothing while a container runs). Who killed it: NOT SEEN — `dmesg`
  is not readable by this user. Before: 4.546 GiB at 10:56. After: 348.2 MiB / 683 entries at 11:10:16 (W3), 420.7 MiB /
  746 entries at 11:19:09.
- Memory 4,621 MB available (the Terminal's 4.5 GiB came back). Sweeper **2.765 GiB of 3**, restarts 10. app 1.159 GiB.
- The reporter's posts never stopped: about 1,470 `/api/v1/heartbeat/candles` every 10 minutes from 08:00 to 11:19, every
  one answered 200. **So the bars stopped while the posts went on.**
- Newest bar: 1m 09:52 (27 symbols), 09:51 (2), 09:49 (1) · 15m 09:45 (30) · 1h 09:00 (30). Database clock 11:19:17 UTC.

## W5 — what each reporter says about its own MT5 terminal. Linux box: vmi3221804. Read-only (ONE line)

```
cd /srv/brotherbot && echo "== W5: what the reporter says about its MT5 terminal ==" ; docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off -c "select user_id, internet_ok as mt5_connected_to_broker, mt5_running, latency_ms, ea_version, updated_at, date_trunc('second', now() - updated_at) as age from vps_status order by updated_at desc nulls last limit 6" -c "select login, server, status, last_heartbeat_at, date_trunc('second', now() - last_heartbeat_at) as age from mt5_accounts where last_heartbeat_at > now() - interval '7 days' order by last_heartbeat_at desc limit 8" -c "select tf, max(ts) as newest_bar, date_trunc('second', now() - max(ts)) as age from candles where ts > now() - interval '1 day' and tf in ('1m','15m') group by tf order by tf" < /dev/null ; echo "== W5 done =="
```

**Read back (his paste, 2026-12-08 11:22:36 UTC):**

| reporter (platform user) | MT5 login | connected to broker | MT5 running | latency | heartbeat age |
|---|---|---|---|---|---|
| 14 | 52901228 (v18) | **t** | t | 188 ms | 26 s |
| 4 | 52834417 (v7) | **f** | t | 312 ms | 1 min 16 s |

Both `ICMarketsEU-Demo`, both `reporter-1.12.1`, both accounts `active`. The login of each row is matched by the
heartbeat times of the two tables (11:22:10 / 11:21:21 in both); the heartbeat row itself carries no login.
Newest bar 15m 09:45 (1 h 37 min old), 1m 09:52 (1 h 30 min old).
**The cause of "terminal not update data", two witnesses:** the reporter of 52834417 says its terminal is running and
NOT connected to the broker (`vps_status.internet_ok`, which the reporter fills from MT5's own `terminal_info().connected`),
and the candles froze at 09:49–09:52 while that same reporter went on posting. A terminal with no broker connection
returns the bars it already has; the reporter re-sends them every minute and the platform answers 200. Candles are
pushed by this reporter only; the 52901228 reporter is connected and pushes none. **WHY it disconnected: NOT KNOWN** —
that is in the terminal's Journal on the Windows VPS.

## WIN1 — the Windows VPS. PowerShell. Read-only (ONE line). Not tested here; RAN CLEAN on the VPS (his paste, ~11:42 UTC)

```
"== WIN1: 1. MT5 terminals running =="; Get-Process terminal64 -ErrorAction SilentlyContinue | Select-Object Id,SessionId,StartTime,Path | Format-Table -AutoSize; "== WIN1: 2. services =="; Get-Service | Where-Object { $_.Name -match 'Reporter|Sniper|Executor' } | Format-Table Name,Status -AutoSize; "== WIN1: 3. today's Journal of each terminal, last 15 lines =="; Get-ChildItem "$env:APPDATA\MetaQuotes\Terminal\*\logs\$(Get-Date -Format yyyyMMdd).log" -ErrorAction SilentlyContinue | ForEach-Object { "--- " + $_.FullName; Get-Content $_.FullName -Tail 15 }; "== WIN1 done =="
```

**Correct output:** two `terminal64` lines (one per account), the services with `Running`, then one Journal block per
terminal. It starts nothing, stops nothing and writes nothing. The Journal holds login numbers and server names, never a
password. **Section 3 empty** = the terminals keep their data somewhere else (another Windows account, or portable
mode): say so, do not read it as "no errors".
**What to look for in the Journal of 52834417, near 09:53 UTC (the Journal prints the VPS's own clock):**
`connection to ICMarketsEU-Demo lost` followed by nothing = network or broker side · `authorization … failed` /
`Invalid account` = the login was refused (a demo account that expired or was disabled reads like this) ·
no line at all since the morning = the terminal is frozen.

**Read back (his paste; the Journal prints the VPS clock, which is UTC+1 — the loss reads 10:52:20 there and the
candles froze at 09:52 UTC; the last line reads 12:39:33 and this window's clock was 11:43 UTC):**
- **52834417: `connection to ICMarketsEU-Demo lost` 09:52:20 UTC → `authorized … through Access Server UK - Demo`
  11:38:52 UTC (ping 84 ms). 1 h 46 min 32 s.** No `authorization failed` line between: the login was NOT refused, the
  demo has NOT expired. Then `terminal synchronized: 1 positions, 0 orders`, `trading has been enabled`.
  Who or what brought it back: NOT SEEN. Why 106 minutes: NOT KNOWN.
- **The position it carried through the outage:** USTEC sell 1 lot, order #2155083748, filled 09:15:05 UTC at 26695.60;
  stop moved at 09:46:06 UTC from 26724.01 to 26691.00 (below the entry of a sell — past break-even), target 26608.00.
  Still open at the reconnect. For 106 minutes only the broker's own stop and target stood over it.
- The reconnect line of 52834417 names a previous successful authorization today at 10:11:03 (which clock that line
  uses is NOT KNOWN), so this terminal had connected at least once more today than the 15 lines show.
- **52901228 dropped too: lost 05:47:13 UTC, authorized 06:01:55 UTC through `Access Server - NY.01` — 14 min 42 s.**
  Its previous successful authorization (7 Dec 21:57:10) came from a DIFFERENT address than the other terminal's line
  names — an IPv6 one. The addresses are deliberately not copied into this file. Shyam: was that you (phone, home PC)?
- Two terminals, two drops, different minutes, both back by themselves, each through another access server and each
  followed by `scanning network for access points`. That reads as the route between the VPS and the broker's access
  points, NOT as a login fault. It does not separate "the VPS's network" from "the broker's access servers".
- **Five `terminal64` processes, two Journals.** `C:\MT5_v18` (session 0), `C:\Program Files\MetaTrader 5 IC Markets EU`
  (session 0), `C:\MT5_sensor` TWICE (session 0 since 18 Oct and session 1 since 24 Nov — one folder, two processes),
  `C:\MT5_real` (session 1 since 20 Nov). Section 3 printed today's Journal for 52834417 and 52901228 only; the other
  three have no Journal for today in that profile or keep it elsewhere — NOT SEEN, and not "no errors". Which account
  `C:\MT5_real` holds is NOT SEEN; the constitution says ALL DEMO. All four services `Running`.

## W6 — after the reconnect: is the feed back, and what hole did it leave. Linux box: vmi3221804. Read-only (ONE line)

```
cd /srv/brotherbot && echo "== W6: after the reconnect ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off -c "select user_id, internet_ok as mt5_connected_to_broker, mt5_running, latency_ms, date_trunc('second', now() - updated_at) as age from vps_status where updated_at > now() - interval '1 day' order by user_id" -c "select tf, newest_bar, count(*) as symbols, min(symbol) as example from (select symbol, tf, max(ts) as newest_bar from candles where ts > now() - interval '1 day' and tf in ('1m','5m','15m','1h') group by symbol, tf) x group by tf, newest_bar order by tf, newest_bar desc limit 24" -c "select bars_0953_to_1138, first_bar_after_0952, count(*) as symbols, min(symbol) as example from (select symbol, count(*) filter (where ts >= '2026-12-08 09:53+00' and ts < '2026-12-08 11:39+00') as bars_0953_to_1138, min(ts) filter (where ts > '2026-12-08 09:52+00') as first_bar_after_0952 from candles where tf = '1m' and ts >= '2026-12-08 09:00+00' group by symbol) x group by 1, 2 order by 1, 2 limit 30" -c "select tf, count(*) as bars_0945_to_1145, count(distinct symbol) as symbols from candles where tf in ('5m','15m','1h') and ts >= '2026-12-08 09:45+00' and ts < '2026-12-08 11:45+00' group by tf order by tf" < /dev/null ; echo "== W6 done =="
```

**Correct output:** four tables, then `== W6 done ==`. Tested here on a throwaway database with made-up rows.
**How to read it:** table 1 — user 4 must read `t` with an age under two minutes. Table 2 — every timeframe's newest
bar within one bar of the box clock, 30 symbols on it (fewer on a line = those symbols' markets are shut or thin).
Table 3 — the 1-minute hole: a symbol that traded all through has **106** bars from 09:53 to 11:38 and its first bar
after 09:52 is 09:53. The reporter sends the newest 100 bars a cycle, so the expected reading is a first bar near
10:00 and about 99 bars — **a hole of some minutes, per symbol, that only a backfill closes** — and the 09:52 bar
itself (20 seconds of ticks, stored as closed) stays wrong until then. If table 3 reads 106 everywhere, there is
no hole and no backfill is owed. Table 4 — 5m 24 bars, 15m 8, 1h 2 for each symbol that traded all through.

**Read back (his paste, box clock 2026-12-08 11:45:53 UTC):**
- User 4 (52834417): connected `t`, MT5 running, heartbeat 49 s old. **The feed is back.** User 14: `t`, 141 ms.
- Newest closed bar: 1m 11:44 (29 symbols; VIX 11:42), 5m 11:40, 15m 11:30, 1h 10:00 — each the newest bar that can
  be closed at 11:45:53. 5m 720 bars, 15m 240, 1h 30 in 09:45–11:45 for 30 symbols: **5m, 15m and 1h are whole**, and
  the 15m 09:45 and 1h 09:00 bars stored while forming were sent again inside the 100-bar window.
  (My reading rule said "1h 2 per symbol"; it is 1 — the 11:00 bar was still forming. My error, not the data's.)
- **The 1-minute hole, measured:** 19 symbols start again at 09:59 (100 bars to 11:38), 7 at 09:58 (101), DOT at 09:54,
  ADA at 09:55; AAPL (76 bars) and VIX (88) start at 09:53 — thin symbols, their 100 bars reach further back.
  **So 26 symbols miss 09:53 to 09:57 or 09:58 — five or six one-minute bars each, about 150 bars in all** — and the
  09:52 bar of 27 symbols was stored with 20 seconds of ticks in it and is outside what the reporter sends again.
- **`latency_ms` 31,422 for user 4** — that figure is the reporter's stopwatch around its account heartbeat (the MT5
  account read plus one POST to the platform). 31 seconds, once; it was 312 ms at 11:21. NOT EXPLAINED. One reading.
- **The repair, NOT written today on purpose:** `mt5_repair.py` sets a window of whole UTC days to what MT5 holds and
  was built and proven on PAST days. 8 Dec is not over; what it does to a day still being written was never tested.
  On 9 Dec the README's R2 dry run with `--from 2026-12-08 --to 2026-12-08 --tfs 1m` is the tested path: it changes
  nothing and prints what it would set. The apply needs a fresh backup and his word, as always.

## W7 — the witness before 5.262 is deployed. Linux box: vmi3221804. Read-only (ONE line)

```
cd /srv/brotherbot && echo "== W7: before 5.262 ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)  changed-or-untracked files $(git status --porcelain | wc -l)" ; echo "remote head $(git ls-remote origin refs/heads/claude/quirky-davinci-8wvfxd | cut -c1-7)" ; echo "app version $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" ; echo "sweeper version $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)" ; free -m | sed -n 2p ; docker stats --no-stream --format '{{.Name}}  {{.MemUsage}}' brotherbot-sweeper-1 brotherbot-app-1 signalmesh-terminal < /dev/null ; docker inspect -f '{{.Name}} started={{.State.StartedAt}} restarts={{.RestartCount}}' brotherbot-sweeper-1 signalmesh-terminal < /dev/null | cut -c1-110 ; docker compose logs --no-log-prefix --since 40m sweeper 2>&1 < /dev/null | grep -E 'SWEEP MEMORY|snapshot evidence-lab computed' | tail -6 | cut -c1-230 ; echo "== W7 done =="
```

**Correct output:** branch `claude/quirky-davinci-8wvfxd`; head `458be08` (or `094c752` if someone pulled — that
commit is the handoff text only); `remote head` = what a pull would bring; app and sweeper version `5.261`; the
sweeper's memory and its last `SWEEP MEMORY` / `snapshot evidence-lab computed in` lines — the BEFORE of the fix.
The deploy line is written from this paste, after the merge, never before.

**Read back (his paste, box clock 2026-12-08 12:05:09 UTC):** branch `claude/quirky-davinci-8wvfxd`, head `458be08`,
1 untracked file (the `deploy-5.235.log` of W2), remote head `094c752` (before the merge), app and sweeper `5.261`.
4,836 MB available. **Sweeper killed again: restarts 10 → 11, started 11:23:58 UTC; 2.259 GiB of 3 at 12:05.** Its
last six sweeps: 2,359 → 2,308 MB, 37–75 s — **the BEFORE figure of 5.262: about 2,310–2,360 MB after every sweep.**
Terminal **690.7 MiB** (420.7 at 11:19:09): +270 MiB in 46 minutes, 0.35 GiB an hour — the third point on the same line.

## D1 — deploy 5.262 (app AND sweeper). SUPERSEDED BY D2 — NEVER RUN (his word, 13:25 UTC). Handed over 12:17 UTC after W7 and the merge (`5b3a2b5`)

```
cd /srv/brotherbot && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && git pull --ff-only && grep -q 'VERSION = "5.262"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 60 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)"
```

**Correct output:** the last line reads `app 5.262  sweeper 5.262  head 5b3a2b5`. Every step is chained with `&&`: a
failed step stops the line. No migration (5.262 changes no schema). The sweeper image is built second, from the
layers the app's build has just made; that it holds the new code is PROVEN by its own version print, not assumed.
Stock Hunter and Crypto Hunter are not rebuilt and stay on 5.261 — nothing of theirs changed.

## D2 — deploy 5.262 + 5.263 together (app AND sweeper). Linux box: vmi3221804. Handed over 13:52 UTC after the merge (`b73e541`)

```
cd /srv/brotherbot && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && docker compose exec -T app python -c "import app,sys; print('running', app.__version__); sys.exit(0 if app.__version__ in ('5.261','5.263') else 1)" < /dev/null && git pull --ff-only && grep -q 'VERSION = "5.263"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 60 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)"
```

**Correct output:** first `running 5.261`; the last line reads `app 5.263  sweeper 5.263  head b73e541`.
**THE WITNESS IT STANDS ON IS THIN, AND THAT IS WRITTEN HERE ON PURPOSE:** his words were "after togeter marge and give
command". The last paste of the box is W7 of 12:05 UTC; he was asked to paste W7 again before this line and had not
when it was handed over. What the law wants witnessed, the line checks itself before it changes anything: the branch
by name, the RUNNING version (it stops unless the app says 5.261, or 5.263 on a second run), a fast-forward-only
pull, and the version in the file. It does not show WHO else changed the box since 12:05 — only a paste does.
No migration: neither release changes a schema. Stock Hunter and Crypto Hunter stay on 5.261.

**Read back (his paste, ~14:20 UTC):** `brotherbot-sweeper Built` · db Healthy · app Started · sweeper Started ·
**`app 5.263  sweeper 5.263  head b73e541`** — the line's correct output. The paste begins at the end of the build.

## W8 — the AFTER of 5.262 (and 5.263). Linux box: vmi3221804. Read-only (ONE line). Paste about 20 minutes after D2

```
cd /srv/brotherbot && echo "== W8: after 5.262 ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "head $(git rev-parse --short HEAD)  app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)" ; free -m | sed -n 2p ; docker stats --no-stream --format '{{.Name}}  {{.MemUsage}}' brotherbot-sweeper-1 brotherbot-app-1 signalmesh-terminal < /dev/null ; docker inspect -f '{{.Name}} started={{.State.StartedAt}} restarts={{.RestartCount}}' brotherbot-sweeper-1 brotherbot-app-1 signalmesh-terminal < /dev/null | cut -c1-110 ; echo "-- sweeps --" ; docker compose logs --no-log-prefix --since 90m sweeper 2>&1 < /dev/null | grep -E 'SWEEP MEMORY' | tail -6 | cut -c1-230 ; echo "-- snapshots --" ; docker compose logs --no-log-prefix --since 90m sweeper 2>&1 < /dev/null | grep -E 'snapshot (evidence-lab|hits-14) computed' | tail -6 | cut -c1-160 ; echo "-- faults (0 lines = none) --" ; docker compose logs --no-log-prefix --since 90m sweeper 2>&1 < /dev/null | grep -E 'evidence section .* failed|compute failed|warm failed|computed but not stored|Traceback' | tail -6 | cut -c1-200 ; echo "-- terminal cache --" ; curl -s -m 20 http://127.0.0.1:8090/api/terminal/health | grep -o '"cache":{[^}]*}' ; echo "== W8 done =="
```

**Correct output:** `== W8 done ==` at the end; versions 5.263 (5.262 when the block was written, before D2); under `-- faults --` NO line.
**The rule, written before the paste:** the fix is PROVEN on the box if the sweeper stands under about 1 GB after at
least one `snapshot evidence-lab computed in` line and its `SWEEP MEMORY` figures are flat; scratch said 516 MB
high-water and 13 s for the lab alone, and the sweeper also holds hits-14 and the rest, so 600–900 MB is the honest
expectation, NOT a promise. Above 2 GB after an evidence-lab compute = the fix did not do it; say so. An
`evidence section … failed` line = a section reads a column it no longer selects; that is a fault of 5.262 and is
fixed before anything else.

## W8 READ-BACK (his paste, box clock 2026-12-08 14:54:54 UTC) — 5.262 IS PROVEN ON THE BOX BY THE RULE ABOVE

| | Before (W1–W7, this morning) | After (W8) |
|---|---|---|
| sweeper memory | 2,310–2,360 MB after every sweep, killed at its 3 GB cap | **736 MiB**; `SWEEP MEMORY` 737 → 737 → 736 → 729 → 756 → 756 MB |
| sweeper restarts | 11 (last kill 11:23:58 UTC) | **0** since it started 14:08:26 UTC (46 minutes) |
| `evidence-lab` compute | 511–560 s | 156.3 · 151.3 · 157.8 s (three runs: 14:26, 14:39, 14:52 UTC) |
| fault lines | — | **none** (no `evidence section … failed`, no Traceback) |
| box memory available | 894 MB (10:56 UTC) | 5,567 MB — NOT all of it is 5.262: the Terminal process also restarted at 11:03 |
| versions | 5.261 | head `b73e541`, app 5.263, sweeper 5.263 |

- **By the rule written before the paste: PROVEN.** Under 1 GB after three `evidence-lab` computes, figures flat, inside
  the 600–900 MB that was expected. The scratch figure for the lab alone was 516 MB / 13 s; on the box it shares the
  process with hits-14 and the rest and takes about 155 s — slower than scratch, three times faster than before.
- **What 46 minutes cannot say:** a slow creep. The last two sweeps stand 20 MB above the first four (737 → 756 MB,
  the step came with the 14:52 lab run). W10 prints the last three sweeps again; a figure still near 750 MB then is
  flat, a figure that keeps stepping is a finding.
- **The restart was 14:08:26 UTC**, not "about 14:20" as this file said from the time of his paste. Corrected where
  it was stated as a fact (the bot-window addition, the W9 table).
- **The Terminal, fifth measurement:** 1.721 GiB at 14:54:54 UTC, cache entries 1,718. Since 12:05:09 (690.7 MiB):
  +1,072 MiB in 2.83 h = **0.37 GiB an hour**, the same slope a third time; entries +972 since 11:19 = 270 an hour,
  never falling. At this slope it stands at 4.5 GiB about **22:30 UTC tonight** (the 14:30 note said "about 00:00").
  Restarts still 2. Theirs to fix; the line for them is below.

**Line for the Terminal window after W8 (copy as it is):**

```text
Addition from the platform window, 8 Dec 14:55 UTC — your memory, fifth measurement: 1.721 GiB at 14:54:54 UTC, cache entries 1,718 (hits 143,544, misses 108,503). Since 12:05:09 UTC (690.7 MiB) that is +1,072 MiB in 2.83 h = 0.37 GiB an hour, the same slope as before the restart. Entries rose from 746 (11:19 UTC) to 1,718 and never fell. At this slope you are at 4.5 GiB about 22:30 UTC tonight, not 00:00 as the 14:30 note said. One correction to that note: the platform's 5.262 + 5.263 went live at 14:08:26 UTC, not "about 14:20". Our sweeper now stands at 736 MiB (was 2.3 GB): the box has 5.5 GB available at this minute, so you have room today, not a fix.
```

## W10 — before 5.264, before the swap file, before S4. Linux box: vmi3221804. Read-only (ONE line)

```
cd /srv/brotherbot && echo "== W10: before 5.264, before swap, before S4 ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)  uncommitted files: $(git status --short | wc -l)" ; echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)" ; echo "-- memory and swap --" ; free -m | sed -n '1p;2p;3p' ; echo "swap devices: $(sed 1d /proc/swaps | wc -l)" ; echo "swappiness $(cat /proc/sys/vm/swappiness)" ; echo "fstab swap lines: $(grep -c -i swap /etc/fstab)" ; ls -la /swapfile 2>&1 | cut -c1-120 ; echo "root filesystem: $(findmnt -no FSTYPE,SOURCE /)" ; df -h / | sed -n 2p ; echo "-- containers --" ; docker stats --no-stream --format '{{.Name}}  {{.MemUsage}}' < /dev/null ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null ; echo "-- sweeper, last 3 sweeps --" ; docker compose logs --no-log-prefix --since 30m sweeper 2>&1 < /dev/null | grep -E 'SWEEP MEMORY' | tail -3 | cut -c1-120 ; echo "-- hunters: what runs inside --" ; docker compose top stockhunter cryptohunter < /dev/null 2>&1 | cut -c1-200 ; echo "-- EA snapshot table --" ; docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off -c "select pg_size_pretty(pg_total_relation_size('metal_telemetry')) as on_disk, count(*) as snapshots, min(received_at) as oldest, max(received_at) as newest from metal_telemetry;" < /dev/null ; echo "-- terminal cache --" ; curl -s -m 20 http://127.0.0.1:8090/api/terminal/health | grep -o '"cache":{[^}]*}' ; echo "== W10 done =="
```

**Correct output:** `== W10 done ==` at the end. Tested here: the shell syntax, every memory / swap / disk line (on this
machine), the table-size query on a throwaway database. NOT tested here: the docker lines (no docker here) — they are
the same shapes W8 ran clean, except `docker compose top`, which is new.
**How to read it, written before the paste:**
1. `branch claude/quirky-davinci-8wvfxd  head b73e541  uncommitted files: 0`, `app 5.263  sweeper 5.263` = the box is
   where D2 left it and a deploy line for 5.264 can be written against it. Anything else: no deploy line; say what moved.
2. `swap devices: 0`, `fstab swap lines: 0`, `/swapfile` "No such file", root filesystem `ext4`, about 100 GB free =
   a plain 4 GB swap file is the right proposal. A device already there, or a filesystem that is not ext4/xfs = the
   proposal changes; nothing is handed over.
3. Sweeper's last three sweeps near 750 MB = flat a second time. Over 1 GB = a creep; a finding before S4.
4. `docker compose top stockhunter cryptohunter` = what already runs in the hunters. A `stock_hunter_backtest`
   process there = S4 (or something like it) is ALREADY running; a second one is not started.
5. `on_disk` of `metal_telemetry` — the number nobody has read. Only a number; no retention is changed on it.

## W10 READ-BACK (his paste, box clock 2026-12-08 15:16:41 UTC)

| Rule written before the paste | The paste | Reading |
|---|---|---|
| 1. branch, head, 0 uncommitted, 5.263 | `claude/quirky-davinci-8wvfxd`, `b73e541`, app 5.263, sweeper 5.263, **uncommitted files: 1** | the one file is the same count W2 named this morning (`deploy-5.235.log`, untracked); D2 pulled over it. W10 printed the count, not the name — my block's thin spot. The deploy line stops by itself (`--ff-only`) if it is anything that matters |
| 2. no swap, ext4, room | swap devices 0, fstab 0, no `/swapfile`, ext4 on `/dev/sda1`, 107 G free, swappiness 60 | **a plain 4 GB swap file is the right proposal** (SW1 below) |
| 3. sweeper near 750 MB = flat | 785.5 MiB; `SWEEP MEMORY` 803 → 803 → 802 MB | **NOT flat: it steps.** 737 MB (14:44–14:50) → 756 (14:52) → 803 (15:11–15:14): +66 MB in 30 minutes, each step at an Evidence Lab run. Under 1 GB, so by the rule it does not stop S4; over a day at that pace it would reach the 3 GB cap and be restarted. One more reading decides plateau or leak (W11, then tomorrow) |
| 4. what runs in the hunters | stockhunter `python -m stockhunter.run` (up 15 h), cryptohunter `python -m cryptohunter.run` (up **6 weeks**, since 22 Oct, "unhealthy") | **no backtest is running: S4 has still never run.** Crypto Hunter's container was last created on 22 Oct: it runs that day's code, and its "unhealthy" is the false label 5.225 switched off "when the container is next recreated" — it never was. Recreating it is a change of what Crypto Hunter runs: his decision, not handed over |
| 5. `metal_telemetry` on disk | **1,586 MB**, 332,172 snapshots, oldest 7 Oct | 4.8 kB a snapshot. The count is 86 LOWER than W9's 332,258 forty-three minutes earlier, so pruning is at work; whether the table has stopped growing is not shown by two readings |

Also in the paste: 5,441 MB available; app 940 MiB; **Terminal 1.808 GiB**, cache entries 1,794 (sixth measurement — since
12:05:09 UTC that is 0.36 GiB an hour, unchanged); `brotherbot-db-1` 417 MiB; the other projects' containers on this box
(not ours) hold about 570 MiB together.

## THE BOT WINDOW'S NOTES D AND E (brother-developer main `dd0d054`, read ~15:20 UTC)

- **`pullback_systems` is in v7's heartbeat**: v7 main `6becc8f`, live from 15:11:18 UTC; a sorted list of upper-cased
  senders, `[]` = nobody's, `"UNKNOWN"` = could not be read, absent = a bot older than the key ("UNKNOWN, not OFF and
  not ARMED"). `paused: true` beside it = "on, but stopped by the pause". → **5.265** reads it on card A4.
- **Asked of us:** confirm the first heartbeat ROW stored at our door after 15:11:18 UTC carries the key. **NOT YET
  WITNESSED** — W11 below prints it.
- **From the EA source (the design, not the compiled file on the VPS):** the EAs read only our answer's STATUS, never its
  body; the telemetry payload's `label` is fixed text "DEMO" and `account_mode` is the true field (5.264 reads that one);
  a post answered later than 3,000 ms counts as failed and is sent again — that is the 94 repeats later than 5 s. The 23
  repeats INSIDE 5 s are not explained by it; the bot window reads the sensor's own event files (their block Z6).
- "POST failed" is printed at 1, 10 and every 100 failures in a row: few lines can stand for many. Times come with Z6.
- The 05:04 UTC restart was of systemd services on `vmi3221804`; Docker was not among them — agrees with our containers
  staying up.

## D3 — deploy 5.264 + 5.265 together (app AND sweeper). Linux box: vmi3221804. Witness: W10 (15:16:41 UTC)

```
cd /srv/brotherbot && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && docker compose exec -T app python -c "import app,sys; print('running', app.__version__); sys.exit(0 if app.__version__ in ('5.263','5.265') else 1)" < /dev/null && git pull --ff-only && grep -q 'VERSION = "5.265"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 60 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)"
```

**Correct output:** `running 5.263` → the pull → two builds → app and sweeper Started → last line
`app 5.265  sweeper 5.265  head <the merge commit>`. The line is D2's shape with the two version words moved; it stops
by itself if the checkout is on another branch, if the app runs anything but 5.263 (or already 5.265), if the pull is not
a fast-forward, or if the file is not 5.265. No migration. Stock Hunter and Crypto Hunter are NOT rebuilt.
**New in this deploy and not testable here:** `memswap_limit: 3g` on the sweeper in `docker-compose.yml`. If Compose
refused the key, the first `docker compose build` would stop the line before any container is touched; the running
5.263 would stay up and the paste would show the refusal.

## SW1 — the 4 GB swap file (item 3 of his order). Linux box: vmi3221804. NEEDS sudo. His paste is his yes

```
cd / && echo "== SW1: 4 GB swap file ==" ; [ "$(sed 1d /proc/swaps | wc -l)" = "0" ] && [ ! -e /swapfile ] && sudo fallocate -l 4G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile && echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab > /dev/null ; echo "-- after --" ; echo "swap devices: $(sed 1d /proc/swaps | wc -l)" ; cat /proc/swaps ; free -m | sed -n '1p;3p' ; echo "fstab: $(grep -n swap /etc/fstab)" ; ls -la /swapfile 2>&1 ; echo "== SW1 done =="
```

**Correct output:** `-- after --`, `swap devices: 1`, a `/swapfile` line of 4194300 kB in `/proc/swaps`, `Swap: 4095 0 4095`,
`fstab: N:/swapfile none swap sw 0 0`, the file `-rw------- root root 4294967296`. Tested here end to end on a 64 MB
scratch file (fallocate, chmod, mkswap, swapon, the fstab line into a scratch file). It does nothing if a swap device or
`/swapfile` already exists, so a second paste is harmless.
**What it is and is not:** a net under the box — with swap the kernel slows before it kills. It fixes no leak: the
Terminal still grows 0.36 GiB an hour. `swappiness` stays 60 (not touched: its own decision if ever). To undo:
`sudo swapoff /swapfile`, remove the fstab line, delete the file.

## W11 — the AFTER of D3 (and of SW1), and the bot window's question. Linux box: vmi3221804. Read-only (ONE line)

```
cd /srv/brotherbot && echo "== W11: after 5.265 ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "head $(git rev-parse --short HEAD)  app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)" ; free -m | sed -n '1p;2p;3p' ; docker stats --no-stream --format '{{.Name}}  {{.MemUsage}}' brotherbot-sweeper-1 brotherbot-app-1 signalmesh-terminal < /dev/null ; docker inspect -f '{{.Name}} started={{.State.StartedAt}} restarts={{.RestartCount}} memory={{.HostConfig.Memory}} memory+swap={{.HostConfig.MemorySwap}}' brotherbot-sweeper-1 < /dev/null ; echo "-- sweeps --" ; docker compose logs --no-log-prefix --since 60m sweeper 2>&1 < /dev/null | grep -E 'SWEEP MEMORY' | tail -4 | cut -c1-200 ; echo "-- faults (0 lines = none) --" ; docker compose logs --no-log-prefix --since 60m sweeper 2>&1 < /dev/null | grep -E 'evidence section .* failed|compute failed|warm failed|computed but not stored|Traceback' | tail -6 | cut -c1-200 ; echo "-- v7 heartbeat at our door (the bot window's question) --" ; docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off -c "select (select max(created_at) from brain_artifacts where kind in ('v7_heartbeat','v7_status','v7_state') and created_at > '2026-12-08 00:00+00' and not (payload::jsonb ? 'pullback_systems')) as last_row_without_key, (select min(created_at) from brain_artifacts where kind in ('v7_heartbeat','v7_status','v7_state') and created_at > '2026-12-08 00:00+00' and payload::jsonb ? 'pullback_systems') as first_row_with_key;" -c "select created_at as newest_v7_heartbeat, payload::jsonb->'pullback_systems' as pullback_systems, payload::jsonb->>'source_gate' as source_gate, payload::jsonb->>'paused' as paused from brain_artifacts where kind in ('v7_heartbeat','v7_status','v7_state') order by created_at desc limit 1;" < /dev/null ; echo "-- card A4 and the EA pages, as the app reads them now --" ; docker compose exec -T app python -c 'from app.database import SessionLocal; from app.services.routes import gate_state; from app.services.v7_view import status; from app.services import source_cards as sc, metal_analysis as m; db = SessionLocal(); hb = status(db).get("payload") or {}; g = {**gate_state(db), sc.PULLBACK_KEY: hb.get(sc.PULLBACK_KEY, sc.NOT_REPORTED), sc.PAUSE_KEY: hb.get(sc.PAUSE_KEY, sc.NOT_REPORTED)}; w = sc.gate_words({"slot": "A4", "route": "pine_mirror", "engine": ""}, g, {}); print("card A4:", w["state"]); print("  note:", w["state_note"]); print("  " + w["heartbeat"]); rows = [(s, m.latest_row(db, s)) for s in ("GOLD", "BTC", "EURUSD")]; [print("EA page", s, "->", m.account_words(r.account_mode if r else None, has_row=r is not None)["word"]) for s, r in rows]; db.close()' < /dev/null ; echo "-- terminal cache --" ; curl -s -m 20 http://127.0.0.1:8090/api/terminal/health | grep -o '"cache":{[^}]*}' ; echo "== W11 done =="
```

**Correct output:** `== W11 done ==`; versions 5.265; the sweeper line `memory=3221225472 memory+swap=3221225472` (the cap
and the cap-with-swap are the same number: 5.265's compose line arrived); no fault line.
**How to read it, written before the paste:**
1. `first_row_with_key` at or just after 15:11:18 UTC and `last_row_without_key` just before = the bot window's key
   arrives at OUR door. Empty `first_row_with_key` = it does not; card A4 then honestly says NOT REPORTED.
2. `card A4:` — `ARMED` only if the newest heartbeat lists BSV18 and is not paused; the note prints what the heartbeat
   said. Any `GATE OPEN — …` word with a list that names BSV18 would be a fault of 5.265.
3. `EA page GOLD / BTC / EURUSD -> LIVE — REAL MONEY` = 5.264 reads the EAs' own word.
4. Sweeper after its restart: a new curve. Under about 800 MB after the first lab run is where it stood before.
Tested here: shell syntax; the two heartbeat queries on a throwaway database (a row without the key, two with); the
Python line against the test database. NOT tested here: the docker lines.

## D3, SW1, W11 READ-BACK (his paste of ~16:20 UTC; W11's box clock 2026-12-08 16:17:09 UTC)

- **D3 — WITNESSED:** sweeper Built, db Healthy, app and sweeper Started, last line `app 5.265  sweeper 5.265  head
  7e64752`. The paste starts at the end of the build. Compose accepted `memswap_limit` (proof in W11).
- **SW1 — WITNESSED:** `swap devices: 1`, `/swapfile file 4194300 0 -2`, `Swap: 4095 0 4095`, `fstab: 4:/swapfile none
  swap sw 0 0`, the file `-rw------- root root 4294967296` (box wall clock 17:16 = 16:16 UTC). Item 3 of his order is
  done. `swappiness` not touched (60).
- **W11, by the rules written before the paste:**

| Rule | The paste | Reading |
|---|---|---|
| versions 5.265 | head `7e64752`, app 5.265, sweeper 5.265 | ✔ |
| `memory=3221225472 memory+swap=3221225472` | exactly that; started 16:09:56 UTC, restarts 0 | ✔ **the sweeper's cap is 3 GB in all, swap or not** — the one line of 5.265 that could not be tested here works |
| no fault line | none | ✔ |
| 1. the bot window's key at OUR door | `last_row_without_key` 15:08:07 · `first_row_with_key` **15:12:18.978** UTC; newest row 16:16:27: `["BSV18"]`, `pine`, `paused false` | ✔ **the first heartbeat row stored after 15:11:18 UTC carries the key.** No row at all between 15:08:07 and 15:12:18 — the bot's restart |
| 2. `card A4:` | `ARMED` — "source_gate=pine, pullback_systems=['BSV18'], paused=False", heartbeat 60 s old | ✔ the word now rests on both facts |
| 3. EA pages | GOLD, BTC, EURUSD → `LIVE — REAL MONEY` | ✔ 5.264 reads the EAs' own word |
| 4. the sweeper's new curve | 587.6 MiB seven minutes after start; `SWEEP MEMORY` 85 → 624, then 604 → 609 MB | too young to read: one or two lab runs at most. **Plateau or leak stays NOT decided** — read again on 9 Dec |

Also: 5,627 MB available, swap 0 used. App 626 MiB. **Terminal 2.125 GiB**, cache entries 2,071 (seventh measurement:
+0.32 GiB in the last hour, 0.35 GiB an hour since 12:05 UTC — unchanged; 4.5 GiB about 23:00 UTC).

**S4 — NOT WITNESSED.** His message ends "now" and the S4 line — the form with the extra `--plan` call that I had typed
into chat at 15:57 and corrected at ~16:00. No output of it is in the paste, so whether it was started, refused or
finished is NOT KNOWN. Read in the script: `--plan` makes the same `init_db()` call the run itself makes, reads, prints
"nothing written" and returns; inside that line its output is thrown away. So that form runs the same S4 after one
harmless read. Asked for: the output from `== S4:` to `== S4 done ==`.

## S4 — Stock Hunter research run R2, as its OWN command (item 4 of his order). Linux box: vmi3221804. After SW1 and W11

```
cd /srv/brotherbot && echo "== S4: Stock Hunter research run R2 (group D, regime H) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "swap devices: $(sed 1d /proc/swaps | wc -l)  available MB: $(free -m | awk '/^Mem:/{print $7}')  backtests already running: $(docker compose top stockhunter < /dev/null 2>&1 | grep -c stock_hunter_backtest)  stockhunter version: $(docker compose exec -T stockhunter python -c 'import app; print(app.__version__)' < /dev/null)" ; [ "$(sed 1d /proc/swaps | wc -l)" -ge 1 ] && [ "$(free -m | awk '/^Mem:/{print $7}')" -ge 3000 ] && [ "$(docker compose top stockhunter < /dev/null 2>&1 | grep -c stock_hunter_backtest)" = "0" ] && [ "$(docker compose exec -T stockhunter python -c 'import app; print(app.__version__)' < /dev/null)" = "5.261" ] && docker compose exec -T stockhunter python -m scripts.stock_hunter_backtest --group D --regime H --cost-pass all --note "R2 first run" < /dev/null ; echo "exit code $?" ; echo "== S4 done =="
```

**It checks the box itself before it starts** and starts nothing unless all four hold: a swap device exists (his order:
swap first), at least 3,000 MB available, no backtest already running in the container, Stock Hunter on 5.261 (the image
whose script was read: `scripts/stock_hunter_backtest.py` is byte-identical from `458be08` to `b73e541`). The first line
it prints shows the four values. `exit code 1` with nothing after that line = a check refused; nothing ran.
**What it does:** every registered Group D standalone plan over the daily history, all four cost passes, rows written to
the `sh_research_*` tables only. It does NOT spend the final holdout (no `--spend-holdout`). The script stops itself
(NOT RUNNABLE) before holding more than 1,200 MB. How long it takes is NOT known — it has never run. Not chained, not in
the background: the window must stay open until `== S4 done ==`.
**Not a promise:** "NO EDGE" is a full result (Quant Lab Law). No win-rate target exists or is built.

## THE TERMINAL WINDOW'S NOTE OF 17:47 UTC (pasted by Shyam ~17:55 UTC) — six points

Their words, short: (1) Terminal is 2.31.0 `aa49c5e` — cache drops expired entries, `mem_limit 2g`, RSS and entries in
its health route; leak verdict after a second read ~20:45 UTC. (2) newest closed 1m bar was 1.8 min old, then two bars
landed together — "is the reporter pushing about every 2 minutes?" (3) BNB 15m: 95 bars missing in 2 holes inside the
last 300. (4) US10Y: newest 15m bar ~103 days old, no 1m, `market_status open = true`. (5) NAS100, DOGE, LINK, US30Y
listed as instruments, no 1m or 15m bars. (6) 1m holes in the last 300: DOT 17, AAPL 6, VIX 1, ADA 1 — no tick, or lost?

**Read in the platform's code before answering:** `agents/mt5_reporter/mt5_reporter.py` — the loop is work, then
`time.sleep(INTERVAL)` (60 s); `LAST_BAR_GRACE_S` 5; `report_candles` pushes 100 bars per symbol and timeframe each
cycle. `engineering.RETIRED_SYMBOLS["US10Y"]` = 2026-08-27 20:58 UTC (8 Dec minus 103 days). `api_v1._market_meta`
carries `retired` and `market_status` (the calendar). `webhooks` aliases NAS100 → US100. No instruments-list route in
`api_v1`. This morning's W4 paste: 18 `/heartbeat/account` and 1,470 `/heartbeat/candles` per 10 minutes.

**ANSWER FOR THE TERMINAL WINDOW (copy as it is):**

```text
ANSWER TO THE TERMINAL WINDOW — from the platform window, 8 Dec 2026, ~18:00 UTC. Your six points of 17:47 UTC.
What is answered here is read from the platform's code. What needs the box is marked W12 and follows.

1. Noted: 2.31.0 aa49c5e, cache drops expired entries, mem_limit 2g, RSS and entries in /api/terminal/health.
   Our last reading before it: 2.125 GiB, 2,071 entries at 16:17:09 UTC. Your verdict at ~20:45 UTC is yours.

2. THE REPORTER'S RHYTHM — not "every 2 minutes" by design, and not every 60 s either.
   One cycle = all its work (account, positions, trades, then ~100 bars for every symbol and timeframe), THEN
   sleep 60 s. So the period is always longer than a minute. A closed bar is pushed only once it is 5 s past
   its close. Measured this morning (10:50-11:00 UTC): 18 account posts and 1,470 candle posts in 10 minutes
   from the two reporters together. Split not known; if both run alike, about 67 s each.
   What follows for you: the push drifts against the minute, so every few cycles ONE push brings TWO new 1m
   bars, and the newest closed 1m bar can lawfully be one cycle + 5 s behind its close (about 1.2 minutes;
   1.8 minutes from its open time is that same thing). Today's exact period: W12.

3. BNB 15m, 95 bars missing in 2 holes: NOT answerable from code. W12 prints both holes with their times.

4. US10Y IS RETIRED — since 2026-08-27 20:58 UTC, by Shyam's decision (broker contract roll; the name now
   means the Treasury YIELD). Nothing pushes it, on purpose. Every market response carries it:
   "retired": {"since": ..., "reason": ...} (added in 5.232 for you, 25 Nov; null for a live symbol).
   "market_status.open = true" is the CALENDAR's word only (the approximate global week, Fri 22:00 to Sun
   22:00 UTC) — it never says a feed is alive. Asked: when `retired` is not null, print RETIRED and the
   date, and do not print open/closed for it.

5. NAS100, DOGE, LINK, US30Y:
   NAS100 is not a platform series — the ingest writes NAS100 (and USTEC) under US100. Its bars are US100's.
   DOGE, LINK, US30Y: the platform knows the names; whether any bar was ever pushed under them: W12 counts.
   Our API has no "instruments" list route that we could find — where does your list come from? If it is
   your own table, a name there is not a promise of a feed here.

6. 1m HOLES (DOT 17, AAPL 6, VIX 1, ADA 1): the stored series alone cannot tell "no tick" from "lost".
   MT5 makes no 1-minute bar for a minute without a tick. Known LOST today: 09:53-09:58 UTC, 26 symbols,
   5-6 bars each (the broker outage; repair planned 9 Dec). W12 prints each hole's minutes: inside that
   window = lost; elsewhere on a thin symbol = most likely no tick, and only MT5's own history proves it
   (the repair tool's dry run makes that comparison). Asked: do not draw a missing 1m bar as an error
   unless it sits inside a window we name as lost.
```

## W12 — the Terminal window's points that need the box. Linux box: vmi3221804. Read-only (ONE line)

```
cd /srv/brotherbot && echo "== W12: the Terminal window's six points ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "-- 1. the reporters' posts in the app's log, per 10 minutes: time, route, status, count --" ; docker compose logs -t --no-log-prefix --since 40m app 2>&1 < /dev/null | grep -E '"POST /api/v1/heartbeat' | awk '{ b=substr($1,12,4) "0"; r="?"; if (match($0,/POST [^ ?"]+/)) r=substr($0,RSTART+5,RLENGTH-5); s="?"; if (match($0,/HTTP\/1\.[01]" [0-9][0-9][0-9]/)) s=substr($0,RSTART+RLENGTH-3,3); c[b " " r " " s]++ } END { for (k in c) print k, c[k] }' | sort ; echo "-- 2. who pushes bars, and how many symbol+timeframe series each --" ; docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off -c "select source, count(distinct symbol) as symbols, count(distinct symbol || ' ' || tf) as symbol_tf_pairs, string_agg(distinct tf, ' ') as tfs, max(ts) as newest_bar from candles where ts > now() - interval '3 hours' group by source order by 3 desc;" -c "with last as (select symbol, tf, ts, row_number() over (partition by symbol, tf order by ts desc) as rn from candles where ts > now() - interval '6 days' and (symbol, tf) in (('BNB','15m'),('DOT','1m'),('AAPL','1m'),('VIX','1m'),('ADA','1m'))), b as (select symbol, tf, ts, lead(ts) over (partition by symbol, tf order by ts) as nxt from last where rn <= 300) select symbol, tf, ts as last_bar_before_hole, nxt as first_bar_after_hole, (extract(epoch from nxt - ts) / (case tf when '15m' then 900 else 60 end))::int - 1 as bars_missing from b where nxt - ts > (case tf when '15m' then interval '15 minutes' else interval '1 minute' end) order by symbol, tf, ts;" -c "select symbol, tf, count(*) as bars, min(ts) as oldest, max(ts) as newest, max(source) as a_source from candles where symbol in ('US10Y','US30Y','NAS100','US100','DOGE','LINK','BNB') and tf in ('1m','15m','1d') group by symbol, tf order by symbol, tf;" < /dev/null ; echo "== W12 done =="
```

**Correct output:** the post counts per 10 minutes, then three tables, then `== W12 done ==`. Tested here: shell syntax,
the log-counting part on three made-up lines, the three queries on a throwaway database with made-up holes (a 40-bar
hole and two small ones came back exactly). NOT tested here: the docker lines.
**How to read it, written before the paste:**
1. `/api/v1/heartbeat/account` per full 10 minutes = the two reporters' cycles together. 20 = both on 60 s; 18 = about
   67 s each if alike; near 10 = one of them is on about 2 minutes (or silent) — then the Terminal's guess is right.
2. `symbol_tf_pairs` per `source` = how many series each reporter pushes; candle posts per 10 minutes divided by it =
   that reporter's cycles — a second witness for the period.
3. The holes table: a BNB 15m hole inside 8 Dec 09:45–11:45 UTC = the outage; anywhere else = something else, and it
   is a finding (the real terminal's Journal complained about BNBUSD history all day). A 1m hole at 09:53–09:58 UTC =
   the known lost bars; a 1m hole elsewhere = no tick OR lost, NOT separable here.
4. The last table: `US10Y` newest 27 Aug = retired, as recorded. No row at all for DOGE, LINK, US30Y, NAS100 = never
   pushed under that name. `US100` rows = where NAS100's bars are.

## W12 READ-BACK (his paste of ~18:10 UTC; box clock 2026-12-08 18:08:57 UTC)

```
== W12: the Terminal window's six points ==
box clock 2026-12-08 18:08:57 UTC
-- 1. the reporters' posts in the app's log, per 10 minutes: time, route, status, count --
17:20 /api/v1/heartbeat/account 200 1
17:20 /api/v1/heartbeat/candles 200 210
17:20 /api/v1/heartbeat/trade 200 23
17:20 /api/v1/heartbeat/vps 200 1
17:30 /api/v1/heartbeat/account 200 17
17:30 /api/v1/heartbeat/candles 200 1470
17:30 /api/v1/heartbeat/trade 200 226
17:30 /api/v1/heartbeat/vps 200 17
17:40 /api/v1/heartbeat/account 200 17
17:40 /api/v1/heartbeat/candles 200 1449
17:40 /api/v1/heartbeat/trade 200 226
17:40 /api/v1/heartbeat/vps 200 17
17:50 /api/v1/heartbeat/account 200 17
17:50 /api/v1/heartbeat/candles 200 1491
17:50 /api/v1/heartbeat/trade 200 218
17:50 /api/v1/heartbeat/vps 200 17
18:00 /api/v1/heartbeat/account 200 14
18:00 /api/v1/heartbeat/candles 200 1260
18:00 /api/v1/heartbeat/trade 200 196
18:00 /api/v1/heartbeat/vps 200 14
-- 2. who pushes bars, and how many symbol+timeframe series each --
    source    | symbols | symbol_tf_pairs |       tfs        |       newest_bar
--------------+---------+-----------------+------------------+------------------------
 mt5:52834417 |      30 |             150 | 15m 1h 1m 30m 5m | 2026-12-08 17:55:00+00
(1 row)

 symbol | tf  |  last_bar_before_hole  |  first_bar_after_hole  | bars_missing
--------+-----+------------------------+------------------------+--------------
 AAPL   | 1m  | 2026-12-08 12:52:00+00 | 2026-12-08 12:54:00+00 |            1
 AAPL   | 1m  | 2026-12-08 13:15:00+00 | 2026-12-08 13:17:00+00 |            1
 AAPL   | 1m  | 2026-12-08 13:41:00+00 | 2026-12-08 13:43:00+00 |            1
 AAPL   | 1m  | 2026-12-08 14:13:00+00 | 2026-12-08 14:15:00+00 |            1
 ADA    | 1m  | 2026-12-08 13:58:00+00 | 2026-12-08 14:00:00+00 |            1
 BNB    | 15m | 2026-12-04 21:45:00+00 | 2026-12-04 22:45:00+00 |            3
 BNB    | 15m | 2026-12-04 22:45:00+00 | 2026-12-05 22:00:00+00 |           92
 DOT    | 1m  | 2026-12-08 12:43:00+00 | 2026-12-08 12:45:00+00 |            1
 DOT    | 1m  | 2026-12-08 12:45:00+00 | 2026-12-08 12:47:00+00 |            1
 DOT    | 1m  | 2026-12-08 13:08:00+00 | 2026-12-08 13:10:00+00 |            1
 DOT    | 1m  | 2026-12-08 13:17:00+00 | 2026-12-08 13:19:00+00 |            1
 DOT    | 1m  | 2026-12-08 13:25:00+00 | 2026-12-08 13:30:00+00 |            4
 DOT    | 1m  | 2026-12-08 13:43:00+00 | 2026-12-08 13:45:00+00 |            1
 DOT    | 1m  | 2026-12-08 14:09:00+00 | 2026-12-08 14:12:00+00 |            2
 DOT    | 1m  | 2026-12-08 14:25:00+00 | 2026-12-08 14:27:00+00 |            1
 DOT    | 1m  | 2026-12-08 16:40:00+00 | 2026-12-08 16:42:00+00 |            1
 DOT    | 1m  | 2026-12-08 16:58:00+00 | 2026-12-08 17:00:00+00 |            1
 DOT    | 1m  | 2026-12-08 17:06:00+00 | 2026-12-08 17:08:00+00 |            1
 VIX    | 1m  | 2026-12-08 13:19:00+00 | 2026-12-08 13:21:00+00 |            1
(19 rows)

 symbol | tf  | bars  |         oldest         |         newest         |         a_source
--------+-----+-------+------------------------+------------------------+--------------------------
 BNB    | 15m |  7567 | 2026-09-19 11:45:00+00 | 2026-12-08 17:45:00+00 | mt5:52834417
 BNB    | 1d  |  1891 | 2021-06-14 21:00:00+00 | 2026-12-06 22:00:00+00 | mt5:52834417
 BNB    | 1m  | 51009 | 2026-11-02 00:00:00+00 | 2026-12-08 17:55:00+00 | mt5:52834417
 US100  | 15m | 17987 | 2026-03-08 22:00:00+00 | 2026-12-08 17:45:00+00 | mt5:52901228
 US100  | 1d  |  3705 | 2012-08-05 21:00:00+00 | 2026-12-06 22:00:00+00 | mt5:52834417
 US100  | 1m  | 87069 | 2026-09-09 18:09:00+00 | 2026-12-08 17:55:00+00 | mt5:52901228
 US10Y  | 15m |  1664 | 2026-08-03 22:00:00+00 | 2026-08-27 20:30:00+00 | mt5:52834417
 US10Y  | 1d  |   587 | 2025-01-08 21:00:00+00 | 2026-12-04 00:00:00+00 | us-treasury-par-yield-v1
(8 rows)

== W12 done ==
```

**Read against the rules written before the paste:**
1. **Push rhythm — about 61 s, not 2 minutes.** Account posts: 17 per full 10 minutes from both reporters together
   (this morning's count was 18). Candle posts: 1,470 / 1,449 / 1,491 per full 10 minutes, and
   one reporter pushes 150 series, so **9.7–9.9 candle cycles per 10 minutes = one cycle about every 61 s.** The other
   reporter therefore makes about 7 account posts per 10 minutes; it pushed no candle in these 3 hours.
2. **Only `mt5:52834417` pushed a bar in the last 3 hours:** 30 symbols × 5 timeframes (1m 5m 15m 30m 1h) = 150.
3. **BNB 15m — NOT today's outage.** 4 Dec 21:45 → 22:45 UTC (3 bars) and 4 Dec 22:45 → 5 Dec 22:00 UTC (92 bars) =
   the Terminal's 95. Friday 22:00 to Saturday 22:00 UTC. Other crypto have no such hole (the Terminal's own count).
   Broker session break for BNBUSD, or lost bars: **NOT KNOWN** — only MT5's history can say.
4. **The 1m holes — none inside this morning's outage (09:52–11:39 UTC), no two symbols miss the same minute.** DOT 15 bars
   in 11 holes, AAPL 4, ADA 1, VIX 1, all between 12:44 and 17:07 UTC. `report_candles` re-sends the newest 100 bars
   of every series each cycle, so a hole that persists is a minute for which MT5 returned no bar — "no tick" is the
   reading the push design allows; it is ONE witness. Verdict: **CANNOT SEPARATE** until MT5's history is compared
   (repair dry run, 9 Dec). The Terminal counted DOT 17 / AAPL 6 at 17:47; we count 15 / 4 at 18:08 — NOT explained.
5. **Table 3:** US10Y 15m ends 2026-08-27 20:30 (retired, as recorded); US10Y 1d is `us-treasury-par-yield-v1` to
   4 Dec (the yield — a different instrument under one name, series-identity-v1). **No row at all** for DOGE, LINK,
   US30Y, NAS100. US100 has 1m, 15m, 1d. BNB 15m since 19 Sep (7,567), 1m since 2 Nov (51,009).
6. **FINDING NOT ASKED FOR — the newest 1m bar is 17:55:00 at 18:08:57, for BNB (24/7) and US100 alike, while the
   18:00 bucket already holds 1,260 candle posts.** Posts continue, bars stop: the pattern of this morning's broker
   outage. A 15m newest of 17:45 is normal at 18:08; a 1m newest 13 minutes old is not. **ONE witness** — W13 below
   reads the second (`vps_status.internet_ok`, which the reporter fills from MT5's `terminal_info().connected`) and
   whether the board opened its incident. That would be the first live firing of 5.263.

## W13 — "DATA UPSTREAM DOWN": the broker link, or our app? Linux box: vmi3221804. Read-only (ONE line)

Written after W12's finding 6; widened at 18:28 UTC after Shyam wrote (his message reached this window between 18:17 and 18:27 UTC) that the Terminal shows **DATA UPSTREAM DOWN ·
EXEC DISABLED** on our assets and he saw **Internal Server Error** (which page gave that error: NOT SAID).

```
cd /srv/brotherbot && echo "== W13: DATA UPSTREAM DOWN - is it the broker link, or our app? ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "-- 1. our containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null ; echo "-- 2. answers 500-599 from the app in the last 30 minutes: route, status, count --" ; docker compose logs --no-log-prefix --since 30m app 2>&1 < /dev/null | grep -E 'HTTP/1\.[01]" 5[0-9][0-9]' | awk '{ r="?"; if (match($0,/(GET|POST|PUT|DELETE) [^ ?"]+/)) r=substr($0,RSTART,RLENGTH); s="?"; if (match($0,/HTTP\/1\.[01]" [0-9][0-9][0-9]/)) s=substr($0,RSTART+RLENGTH-3,3); c[r " " s]++ } END { n=0; for (k in c) { print k, c[k]; n++ } if (n==0) print "none" }' | sort ; echo "-- 3. error names in the app's log, last 30 minutes --" ; docker compose logs --no-log-prefix --since 30m app 2>&1 < /dev/null | grep -E '^[A-Za-z_.]*(Error|Exception)' | cut -c1-160 | sort | uniq -c | sort -rn | head -8 ; echo "-- 4. the reporters, the bars, the incidents --" ; docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off -c "select user_id, internet_ok as mt5_connected_to_broker, mt5_running, latency_ms, updated_at, date_trunc('second', now() - updated_at) as age from vps_status order by updated_at desc nulls last limit 6" -c "select tf, count(distinct symbol) as symbols, max(ts) as newest_bar, date_trunc('second', now() - max(ts)) as age from candles where ts > now() - interval '1 day' and tf in ('1m','15m') group by tf order by tf" -c "select date_trunc('minute', ts) as minute_utc, count(distinct symbol) as symbols_with_a_1m_bar from candles where tf = '1m' and ts > now() - interval '75 minutes' group by 1 order by 1" -c "select public_id, severity, status, check_name, left(title, 60) as title, detected_at, resolved_at from incidents where detected_at > now() - interval '12 hours' or resolved_at is null order by detected_at desc limit 12" < /dev/null ; echo "== W13 done =="
```

**Correct output:** the box clock, the containers, parts 2 and 3 (each may be `none` / empty), four tables,
`== W13 done ==`. Tested here: shell syntax; parts 2 and 3 on made-up log lines; the four queries on a throwaway
database with made-up rows. NOT tested here: the docker lines.
**How to read it, written before the paste:**
1. Part 1: `app`, `db`, `sweeper` must say `Up`. `Restarting` or a missing `app` = the fault is ours.
2. Part 2: a route with status 500 = OUR app answered Internal Server Error on that route — a fault of ours, and part 3
   names the error. `none` = the app answered no 5xx in 30 minutes; then the Internal Server Error he saw is not from
   this app (the Terminal's own server, or nginx in front).
3. Table 1: a row with `age` under 2 minutes and `mt5_connected_to_broker = f` = that MT5 terminal has no broker NOW:
   the data is down at the Windows side, exactly as this morning. `t` on every fresh row = connected now.
4. Table 2: `1m` newest bar older than about 3 minutes while table 1 is fresh = bars are not arriving.
5. Table 3: symbols with a 1m bar, minute by minute for 75 minutes. A run of missing minutes marks the start and the
   end of a gap to the minute. Minutes with a few symbols less = quiet instruments, not a gap.
6. Table 4: an incident `heartbeat fresh, terminal has no broker connection` detected today = 5.263 fired. No such row
   while table 1 says `f` = 5.263 did NOT fire, and that is a fault of ours to find.

## W13 READ-BACK (his paste; box clock 2026-12-08 18:33:05 UTC) — TWO SEPARATE FAULTS

```
== W13: DATA UPSTREAM DOWN - is it the broker link, or our app? ==
box clock 2026-12-08 18:33:05 UTC
-- 1. our containers --
app  Up 2 hours (healthy)
cryptohunter  Up 6 weeks (unhealthy)
db  Up 7 weeks (healthy)
redis  Up 7 weeks
stockhunter  Up 18 hours
sweeper  Up 2 hours
-- 2. answers 500-599 from the app in the last 30 minutes: route, status, count --
GET /chart/levels.json 500 2
GET /desk 500 1
GET /readyz 500 18
POST /api/v1/heartbeat/trade 500 2
-- 3. error names in the app's log, last 30 minutes --
    547 sqlalchemy.exc.TimeoutError: QueuePool limit of size 5 overflow 10 reached, connection timed out, timeout 30.00 (Background on this error at: https://sqlalche.m
-- 4. the reporters, the bars, the incidents --
 user_id | mt5_connected_to_broker | mt5_running | latency_ms |          updated_at           |        age
---------+-------------------------+-------------+------------+-------------------------------+-------------------
      14 | t                       | t           |        204 | 2026-12-08 18:32:48.614448+00 | 00:00:28
       4 | f                       | t           |        328 | 2026-12-08 18:32:16.684867+00 | 00:01:00
       2 | t                       | t           |         18 | 2026-07-25 17:51:22.904937+00 | 136 days 00:41:54
       1 | t                       | t           |         18 | 2026-07-25 17:51:22.766493+00 | 136 days 00:41:54
       3 | f                       | f           |          0 |                               |
(5 rows)

 tf  | symbols |       newest_bar       |   age
-----+---------+------------------------+----------
 15m |      30 | 2026-12-08 17:45:00+00 | 00:48:17
 1m  |      30 | 2026-12-08 17:55:00+00 | 00:38:17
(2 rows)

       minute_utc       | symbols_with_a_1m_bar
------------------------+-----------------------
 2026-12-08 17:19:00+00 |                    30
 2026-12-08 17:20:00+00 |                    30
 2026-12-08 17:21:00+00 |                    30
 2026-12-08 17:22:00+00 |                    30
 2026-12-08 17:23:00+00 |                    30
 2026-12-08 17:24:00+00 |                    30
 2026-12-08 17:25:00+00 |                    30
 2026-12-08 17:26:00+00 |                    30
 2026-12-08 17:27:00+00 |                    30
 2026-12-08 17:28:00+00 |                    30
 2026-12-08 17:29:00+00 |                    30
 2026-12-08 17:30:00+00 |                    30
 2026-12-08 17:31:00+00 |                    30
 2026-12-08 17:32:00+00 |                    30
 2026-12-08 17:33:00+00 |                    30
 2026-12-08 17:34:00+00 |                    30
 2026-12-08 17:35:00+00 |                    30
 2026-12-08 17:36:00+00 |                    30
 2026-12-08 17:37:00+00 |                    30
 2026-12-08 17:38:00+00 |                    30
 2026-12-08 17:39:00+00 |                    30
 2026-12-08 17:40:00+00 |                    30
 2026-12-08 17:41:00+00 |                    30
 2026-12-08 17:42:00+00 |                    30
 2026-12-08 17:43:00+00 |                    30
 2026-12-08 17:44:00+00 |                    30
 2026-12-08 17:45:00+00 |                    30
 2026-12-08 17:46:00+00 |                    30
 2026-12-08 17:47:00+00 |                    30
 2026-12-08 17:48:00+00 |                    30
 2026-12-08 17:49:00+00 |                    30
 2026-12-08 17:50:00+00 |                    30
 2026-12-08 17:51:00+00 |                    30
 2026-12-08 17:52:00+00 |                    30
 2026-12-08 17:53:00+00 |                    30
 2026-12-08 17:54:00+00 |                    30
 2026-12-08 17:55:00+00 |                    28
(37 rows)

 public_id | severity |  status  |    check_name    |                       title                        |          detected_at          |          resolved_at
-----------+----------+----------+------------------+----------------------------------------------------+-------------------------------+-------------------------------
 INC-0071  | HIGH     | OPEN     | heartbeats       | heartbeat fresh, terminal has no broker connection | 2026-12-08 17:57:23.38497+00  |
 INC-0070  | MED      | RESOLVED | candle_freshness | candle feed slow                                   | 2026-12-08 11:18:15.857271+00 | 2026-12-08 11:41:30.619455+00
(2 rows)

== W13 done ==
```

**Read against the rules written before the paste:**
1. **Containers:** app, db, sweeper Up. (`cryptohunter … unhealthy` is the false label of 5.225, recorded before.)
2. **FAULT ONE, OURS — the app runs out of database connections.** 547 lines of `sqlalchemy.exc.TimeoutError:
   QueuePool limit of size 5 overflow 10 reached, connection timed out, timeout 30.00` in 30 minutes. Answers 500:
   `/readyz` 18, `/chart/levels.json` 2, `/desk` 1, `POST /api/v1/heartbeat/trade` 2. **This is the Internal Server
   Error he saw.** WHY it runs out, and WHEN it began (with the outage, or before): **NOT KNOWN** — W11 at 16:17 UTC
   printed no fault line, so it began after that. Two reporter trade posts were REFUSED with 500; whether the reporter
   sent them again: NOT KNOWN.
3. **FAULT TWO, THE WINDOWS SIDE — CONFIRMED by two witnesses: 52834417's terminal has no broker.** `user 4`:
   `mt5_connected_to_broker = f`, `mt5_running = t`, row 1 minute old. All 30 symbols have a 1m bar through 17:54;
   28 at 17:55; none after. At 18:33 the newest 1m bar is 38 minutes old. **The cut is at about 17:56 UTC.**
4. **5.263 FIRED LIVE, its first time:** `INC-0071 HIGH OPEN heartbeats — heartbeat fresh, terminal has no broker
   connection`, detected 17:57:23 UTC, about a minute after the cut. (This morning's outage got only INC-0070
   `candle feed slow`, MED, at 11:18 — 86 minutes late. That was the gap 5.263 closed.)
5. `user 14` (the other terminal): connected, 28 s old.

**From the code, not from the box (read after the paste):** the app runs 4 workers (`Dockerfile`), each with
SQLAlchemy's default pool (`database.py` sets none): 5 + 10 overflow = 15 connections a worker, 60 in all, and a
request that cannot get one waits 30 s and then fails with exactly this error. The `maintenance_gate` middleware
opens a session ON THE EVENT LOOP for every page that is not `/admin`, `/api/`, `/static`, `/webhooks`: when a
worker's pool is empty, that call blocks the whole worker for up to 30 s. That explains how a shortage becomes a
stall; it does NOT say what holds the 15 connections. No number is changed on this reading.

## W14 — why the app runs out of database connections. Linux box: vmi3221804. Read-only (ONE line)

```
cd /srv/brotherbot && echo "== W14: why the app runs out of database connections ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "-- 1. QueuePool errors in the app's log per 10 minutes, last 4 hours (when did it start) --" ; docker compose logs -t --no-log-prefix --since 4h app 2>&1 < /dev/null | grep 'QueuePool limit' | awk '{ print substr($1,12,4) "0" }' | sort | uniq -c ; echo "-- 2. requests per route in the last 10 minutes, top 15 --" ; docker compose logs --no-log-prefix --since 10m app 2>&1 < /dev/null | awk '{ if (match($0,/"(GET|POST|PUT|DELETE) [^ ?"]+/)) { r=substr($0,RSTART+1,RLENGTH-1); s="?"; if (match($0,/HTTP\/1\.[01]" [0-9][0-9][0-9]/)) s=substr($0,RSTART+RLENGTH-3,3); c[r " " s]++ } } END { for (k in c) print c[k], k }' | sort -rn | head -15 ; echo "-- 3. the database's own view of its connections --" ; docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off -c "select client_addr, state, count(*) as connections, max(date_trunc('second', now() - state_change)) as longest_in_state, max(date_trunc('second', now() - xact_start)) as oldest_transaction from pg_stat_activity where datname = current_database() and pid <> pg_backend_pid() group by client_addr, state order by client_addr, state" -c "select pid, client_addr, state, wait_event_type as wait, date_trunc('second', now() - xact_start) as xact_age, date_trunc('second', now() - query_start) as query_age, left(regexp_replace(query, '\s+', ' ', 'g'), 120) as query_start_of_text from pg_stat_activity where datname = current_database() and pid <> pg_backend_pid() and state <> 'idle' order by xact_start nulls last limit 15" -c "select (select count(*) from pg_stat_activity) as connections_all_databases, (select setting from pg_settings where name = 'max_connections') as max_connections, (select count(*) from pg_locks where not granted) as locks_waiting" < /dev/null ; echo "-- 4. containers: memory and processor now --" ; docker stats --no-stream --format '{{.Name}}  {{.CPUPerc}}  {{.MemUsage}}' < /dev/null | grep -E 'brotherbot' ; echo "== W14 done =="
```

**Correct output:** the box clock, four parts, `== W14 done ==`. Tested here: shell syntax; parts 1 and 2 on made-up
log lines; the three queries on a throwaway database with two held-open sessions. NOT tested: the docker lines; the
container names in part 4 (if they do not contain `brotherbot`, part 4 prints nothing — that is not a finding).
**How to read it, written before the paste:**
1. Part 1: the first 10-minute bucket with errors is when it began. At or after 17:50 = it began with the outage
   (then the question is what the outage changes in our load). Earlier = it has nothing to do with the outage.
2. Part 2: the routes asked most in 10 minutes. `heartbeat/candles` near 1,470 and `heartbeat/trade` near 226 are
   normal. A market or page route in the hundreds or thousands = a reader is hammering us (the Terminal retrying).
3. Part 3, first table: connections per client and state. `idle in transaction` with an old `oldest_transaction` =
   our code holds a connection while doing something that is not the database (the classic cause). Many `active`
   with a long `longest_in_state` = slow queries. Second table: the start of each such query — it names the code
   path. Third: connections against the server's own maximum, and locks waiting.
4. Part 4: memory and processor of our containers now.

## W14 READ-BACK (his paste; box clock 2026-12-08 18:48:32 UTC) — ONE BURST AT 18:20–18:29, OVER; NOT CAUSED BY THE OUTAGE

```
== W14: why the app runs out of database connections ==
box clock 2026-12-08 18:48:32 UTC
-- 1. QueuePool errors in the app's log per 10 minutes, last 4 hours (when did it start) --
      5 17:00
     11 17:20
   1073 18:20
-- 2. requests per route in the last 10 minutes, top 15 --
1470 POST /api/v1/heartbeat/candles 200
1260 GET /api/v1/market/candles 200
226 POST /api/v1/heartbeat/trade 200
70 POST /webhooks/crypto/telemetry 200
66 POST /webhooks/forex/telemetry 200
53 POST /webhooks/brain/signal 200
38 GET /readyz 200
20 POST /webhooks/metal/telemetry 200
17 POST /api/v1/heartbeat/vps 200
17 POST /api/v1/heartbeat/account 200
9 GET /api/v1/news/state 200
6 POST /webhooks/brain/scenario 200
6 GET /api/v1/positioning/cot 200
6 GET /api/v1/news/facts 200
6 GET /api/v1/market/desk 200
-- 3. the database's own view of its connections --
 client_addr | state | connections | longest_in_state | oldest_transaction
-------------+-------+-------------+------------------+--------------------
 172.19.0.3  | idle  |          20 | 00:00:20         |
 172.19.0.5  | idle  |           1 | 00:00:23         |
 172.19.0.6  | idle  |           5 | 00:00:47         |
 172.19.0.8  | idle  |           1 | 00:00:10         |
(4 rows)

 pid | client_addr | state | wait | xact_age | query_age | query_start_of_text
-----+-------------+-------+------+----------+-----------+---------------------
(0 rows)

 connections_all_databases | max_connections | locks_waiting
---------------------------+-----------------+---------------
                        33 | 100             |             0
(1 row)

-- 4. containers: memory and processor now --
brotherbot-sweeper-1  0.01%  746.9MiB / 3GiB
brotherbot-app-1  5.09%  1.104GiB / 11.68GiB
brotherbot-stockhunter-1  0.00%  349.5MiB / 11.68GiB
brotherbot-cryptohunter-1  0.00%  210.6MiB / 11.68GiB
brotherbot-db-1  1.60%  384.8MiB / 11.68GiB
brotherbot-redis-1  0.84%  3.223MiB / 11.68GiB
== W14 done ==
```

**Read against the rules written before the paste:**
1. **When:** lines with `QueuePool limit` per 10 minutes — 5 at 17:00, 11 at 17:20, **1,073 at 18:20**, none in 18:30
   or 18:40. (W13 counted 547 at 18:33 with a narrower pattern: each fault writes about two such lines.) **The two
   small bursts are BEFORE the broker cut of 17:56, so the shortage is not caused by the outage.** What the outage
   may add to it is not shown either way.
2. **Who asks, 18:38–18:48:** `POST heartbeat/candles` 1,470 and `heartbeat/trade` 226 (the reporter, normal);
   **`GET /api/v1/market/candles` 1,260 = about 2 a second — a reader, by its routes the Terminal.** Its rate before
   and during the burst is NOT in this paste. No 5xx in the top 15; `/readyz` 38 of 38 are 200.
3. **The database now:** 33 connections of 100; 20 idle from one client, 5 from another, 1 and 1; nothing active,
   nothing `idle in transaction`, no lock waiting. The pool is healthy at 18:48. **pg_stat_activity cannot say what
   held the connections at 18:20** — the rule "idle in transaction = our code holds one" found nothing to read.
4. **Containers:** app 1.1 GiB at 5 % processor; sweeper 747 MiB of 3 GiB (2 h 39 m after D3: 609 → 747; the plateau
   question stays for 9 Dec); db 385 MiB.
**Verdict: a burst, over by itself, cause NOT KNOWN.** Nothing was restarted. W14b was written to the repo but never
given in chat; W15 below carries its reading and replaces it.

## W15 — the minutes around the burst, from the app's own log. Linux box: vmi3221804. Read-only (ONE line)

```
cd /srv/brotherbot && echo "== W15: what happened in the app between 18:15 and 18:32 UTC ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "-- 1. per 10 minutes, last 2 hours: time, all requests, GET market/candles, answers 5xx, QueuePool lines, SLOW PAGE lines --" ; docker compose logs -t --no-log-prefix --since 2h app 2>&1 < /dev/null | awk '{ b=substr($1,12,4) "0"; seen[b]=1; if (match($0,/HTTP\/1\.[01]" [0-9][0-9][0-9]/)) { t[b]++; if (substr($0,RSTART+RLENGTH-3,1)=="5") e[b]++; if (index($0,"GET /api/v1/market/candles")) m[b]++ } if (index($0,"QueuePool limit")) q[b]++; if (index($0,"SLOW PAGE")) s[b]++ } END { for (b in seen) printf "%s  all=%d  market_candles=%d  5xx=%d  queuepool=%d  slow=%d\n", b, t[b], m[b], e[b], q[b], s[b] }' | sort ; echo "-- 2. the same per MINUTE, 18:15 to 18:32 --" ; docker compose logs -t --no-log-prefix --since 2h app 2>&1 < /dev/null | awk '{ b=substr($1,12,5); if (b < "18:15" || b > "18:32") next; seen[b]=1; if (match($0,/HTTP\/1\.[01]" [0-9][0-9][0-9]/)) { t[b]++; if (substr($0,RSTART+RLENGTH-3,1)=="5") e[b]++; if (index($0,"GET /api/v1/market/candles")) m[b]++ } if (index($0,"QueuePool limit")) q[b]++; if (index($0,"SLOW PAGE")) s[b]++ } END { for (b in seen) printf "%s  all=%d  market_candles=%d  5xx=%d  queuepool=%d  slow=%d\n", b, t[b], m[b], e[b], q[b], s[b] }' | sort ; echo "-- 3. the first 30 SLOW PAGE lines from 18:10 on, in time order --" ; docker compose logs -t --no-log-prefix --since 2h app 2>&1 < /dev/null | awk '{ if (substr($1,12,5) >= "18:10" && match($0,/SLOW PAGE [0-9.]+s [A-Z]+ [^ ]+ -> [0-9]+/)) print substr($1,12,8), substr($0,RSTART,RLENGTH) }' | head -30 ; echo "-- 4. the sweeper's sweeps, last 75 minutes: time, seconds, memory --" ; docker compose logs -t --no-log-prefix --since 75m sweeper 2>&1 < /dev/null | awk '{ if (match($0,/(SWEEP MEMORY|SLOW SWEEP).*/)) print substr($1,12,8), substr($0,RSTART,90) }' | tail -45 ; echo "-- 5. the database's own log, last 75 minutes: faults, checkpoints, autovacuum --" ; docker compose logs -t --no-log-prefix --since 75m db 2>&1 < /dev/null | grep -E 'FATAL|ERROR|PANIC|checkpoint|autovacuum|too many' | cut -c12-190 | tail -14 ; echo "-- 6. Stock Hunter: a backtest running now, and research rows written in the last day --" ; echo "backtests running: $(docker compose top stockhunter < /dev/null 2>&1 | grep -c stock_hunter_backtest)" ; docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off -c "select \"group\", regime, cost_pass, status, count(*) as rows, min(written_at) as first_written, max(written_at) as last_written from sh_research_runs where written_at > now() - interval '1 day' group by 1, 2, 3, 4 order by 6" < /dev/null ; echo "== W15 done =="
```

**Correct output:** six parts, `== W15 done ==`. Tested here: shell syntax; parts 1–5 on made-up log lines; the query
of part 6 on a throwaway table. NOT tested: the docker lines. **It reads 2 hours of log: paste before about 20:15 UTC
or the 18:20 minutes are outside its window.**
**How to read it, written before the paste:**
1. Part 1: `market_candles` per 10 minutes. About the same in 18:20 as in 18:10 and 18:40 = the Terminal did not
   cause the burst by asking more. Several times higher in 18:20 (or in 17:00 and 17:20) = a reader's burst did.
2. Part 2: the minute `queuepool` first rises, and what `all` and `market_candles` did in the minute BEFORE it. A
   minute where `all` drops while `queuepool` rises = the workers were stalled, not flooded.
3. Part 3: the FIRST slow pages. A page slow before the first QueuePool minute, or far above 30 s, is a suspect; a
   page at about 30 s with `-> 500` is a victim (it waited 30 s for a connection and was refused).
4. Part 4: a sweep much longer than its neighbours at 18:20 = the database itself was slow then (the sweeper has its
   own pool; it shares only the database with the app).
5. Part 5: a checkpoint or an autovacuum on a big table at 18:20, or a FATAL / `too many` line.
6. Part 6: `backtests running` 1, or research rows written about 18:20 = S4 was working the database at that time.
   Rows of today = S4 RAN (item 4 of his order); no row of today and 0 running = it did not run or wrote nothing.

## D4 — put 5.267 (with 5.266) on the box. Linux box: vmi3221804. Given in chat 20:10 UTC, after the merge `a45231a`

```
cd /srv/brotherbot && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && docker compose exec -T app python -c "import app,sys; print('running', app.__version__); sys.exit(0 if app.__version__ in ('5.265','5.267') else 1)" < /dev/null && docker compose logs -t --no-log-prefix app > "$HOME/applog-before-5.267.log" 2>&1 < /dev/null && echo "app log kept: $(wc -l < "$HOME/applog-before-5.267.log") lines in $HOME/applog-before-5.267.log" && git pull --ff-only && grep -q 'VERSION = "5.267"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 60 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)"
```

**Correct output:** `running 5.265`, `app log kept: … lines in …/applog-before-5.267.log`, the pull, two builds, and
the last line `app 5.267  sweeper 5.267  head a45231a`. It is D3's shape (which ran on this box at 16:09 UTC) with
ONE step added: the app container's whole log is written to a file in the home folder before the container is
replaced — the tracebacks of the 18:20 stall live only in that container, and "about 540 refused waits, 23 answers
5xx" is still unexplained. Tested here: shell syntax. NOT tested: the docker lines, the size of that log file
(four hours of the app's log; tens of MB expected). The file may hold request paths and tracebacks: it stays on the
box and is never pasted whole.
**LIVE BEFORE COMMAND:** the block refuses to go on unless the checkout is on `claude/quirky-davinci-8wvfxd` and the
running app says 5.265 (or 5.267, for a second run). The box's head was last witnessed at 16:17 UTC (`7e64752`);
`git pull --ff-only` refuses if the checkout has moved any other way.

## P1 — the proof after D4. Linux box: vmi3221804. Read-only (ONE line). Paste it 20 minutes or more after D4

```
cd /srv/brotherbot && echo "== P1: is 5.267 doing its work ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" ; echo "-- 1. our containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null ; echo "-- 2. per 10 minutes since the app started: all requests, GET market/candles, answers 5xx, QueuePool lines, SLOW PAGE lines --" ; docker compose logs -t --no-log-prefix --since 2h app 2>&1 < /dev/null | awk '{ b=substr($1,12,4) "0"; seen[b]=1; if (match($0,/HTTP\/1\.[01]" [0-9][0-9][0-9]/)) { t[b]++; if (substr($0,RSTART+RLENGTH-3,1)=="5") e[b]++; if (index($0,"GET /api/v1/market/candles")) m[b]++ } if (index($0,"QueuePool limit")) q[b]++; if (index($0,"SLOW PAGE")) s[b]++ } END { for (b in seen) printf "%s  all=%d  market_candles=%d  5xx=%d  queuepool=%d  slow=%d\n", b, t[b], m[b], e[b], q[b], s[b] }' | sort ; echo "-- 3. the new route, asked from inside the app --" ; docker compose exec -T app python -c "import time, httpx; from app.config import get_settings as g; h={'X-Brain-Secret': g().brain_webhook_secret or 'none'}; u='http://127.0.0.1:8000/api/v1/market/instruments?names=NAS100,DOGE,LINK,US30Y,US10Y,BNBUSD'; b={}; r=None; exec(\"for i in range(5):\n    r=httpx.get(u, headers=h, timeout=40); b=r.json() if r.status_code==200 else {}\n    if b.get('state')=='OK' or r.status_code!=200: break\n    time.sleep(8)\"); print('instruments route: http', r.status_code, 'state', b.get('state'), 'count', b.get('count'), 'age_s', b.get('age_s')); [print('  ', x['asked'], '->', x['stored_as'], 'held', x['held'], ' '.join(x['timeframes']), 'RETIRED' if x['retired'] else '') for x in (b.get('lookup') or [])]" < /dev/null ; echo "-- 4. the database's connections now --" ; docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off -c "select client_addr, state, count(*) as connections, max(date_trunc('second', now() - state_change)) as longest_in_state from pg_stat_activity where datname = current_database() and pid <> pg_backend_pid() group by client_addr, state order by client_addr, state" -c "select (select count(*) from pg_stat_activity) as connections_all_databases, (select setting from pg_settings where name = 'max_connections') as max_connections" < /dev/null ; echo "== P1 done =="
```

**Correct output:** versions, containers, a line per 10 minutes, the route's answer with six names, two small
tables, `== P1 done ==`. Tested here: shell syntax; part 2 is W15's part 1 word for word; part 3 run for real
against a local copy of the app (first answer COMPUTING, then `http 200 state OK` and the six names); part 4's
queries are W14's. NOT tested: the docker lines. Part 3 reads the read secret inside the container and never prints it.
**How to read it, written before the paste:**
1. First line `app 5.267  sweeper 5.267  head a45231a`; `app`, `db`, `sweeper` Up.
2. Part 2: **`queuepool=0` and `slow=0` in every line while `market_candles` is in the hundreds or thousands** = no
   stall since the restart. ONE line with `queuepool` above 0 = 5.267 did not cure it; that is a finding, not noise.
   A clean 20 minutes is NOT yet the proof — before the fix three buckets in eight were dirty — so the same block is
   read again on 9 Dec; a clean night with the Terminal reading is the proof.
3. Part 3: `http 200 state OK`, `NAS100 -> US100 held True`, `DOGE`, `LINK`, `US30Y` `held False`, `US10Y … RETIRED`,
   `BNBUSD -> BNB held True`. `http 401` = the read secret is not set in the container (then the route is proven by
   the Terminal's own call instead). `state COMPUTING` after five tries = the count over the candle table takes
   longer than 32 s on the box — a finding for 5.266.
4. Part 4: connections per client. More clients or a few more connections than at 18:48 (33 of 100) is expected
   (door posts now open and close their own); anything near 100 is a finding.

## P1 READ-BACK, SECOND PASTE (box clock 2026-12-08 21:09:27 UTC) — 26 MINUTES ON 5.267: NO POOL REFUSAL, NO 5xx, ONE SLOW PAGE NOT YET NAMED

```
== P1: is 5.267 doing its work ==
box clock 2026-12-08 21:09:27 UTC
app 5.267  sweeper 5.267  head a45231a
-- 1. our containers --
app  Up 26 minutes (healthy)
cryptohunter  Up 6 weeks (unhealthy)
db  Up 7 weeks (healthy)
redis  Up 7 weeks
stockhunter  Up 21 hours
sweeper  Up 26 minutes
-- 2. per 10 minutes since the app started: all requests, GET market/candles, answers 5xx, QueuePool lines, SLOW PAGE lines --
20:40  all=3962  market_candles=1733  5xx=0  queuepool=0  slow=0
20:50  all=5122  market_candles=2330  5xx=0  queuepool=0  slow=1
21:00  all=5446  market_candles=2708  5xx=0  queuepool=0  slow=0
-- 3. the new route, asked from inside the app --
instruments route: http 200 state OK count 32 age_s 6
   NAS100 -> US100 held True 1m 5m 15m 30m 1h 4h 1d
   DOGE -> DOGE held False
   LINK -> LINK held False
   US30Y -> US30Y held False
   US10Y -> US10Y held True 15m 1h 4h 1d RETIRED
   BNBUSD -> BNB held True 1m 5m 15m 30m 1h 4h 1d
-- 4. the database's connections now --
 client_addr |        state        | connections | longest_in_state
-------------+---------------------+-------------+------------------
 172.19.0.3  | idle                |          20 | 00:00:03
 172.19.0.5  | idle                |           1 | 00:00:08
 172.19.0.6  | idle                |           4 | 00:01:05
 172.19.0.6  | idle in transaction |           1 | 00:00:00
 172.19.0.8  | idle in transaction |           1 | 00:00:00
(5 rows)

 connections_all_databases | max_connections
---------------------------+-----------------
                        33 | 100
(1 row)

== P1 done ==
```

- **Versions and restart:** `app 5.267  sweeper 5.267  head a45231a`; app and sweeper `Up 26 minutes` at 21:09:27,
  so both started at about **20:43 UTC**. The log begins at the 20:40 bucket — it is the new container's own log,
  so every line in part 2 is 5.267.
- **Part 2, the stall's signature:** `queuepool=0` and `5xx=0` in all three buckets, with 1,733 / 2,330 / 2,708
  candle reads from the Terminal. On 5.265 the same block showed 11 QueuePool lines and 27 slow pages at 20:00.
- **NOT CLEAN BY THE RULE WRITTEN BEFORE THE PASTE:** the rule said `slow=0` in every line; the 20:50 bucket has
  `slow=1`. One page took 10 s or more (`SLOW_PAGE_S = 10.0`, `app/main.py`). Which page and how long: NOT SEEN — S1 below prints it. A
  stall line on the old code was 30.6–33.0 s (the pool timeout) and came with QueuePool lines; here there are none.
  That makes a heavy page the likelier reading, and it stays a guess until S1 names it.
- **NOT YET TESTED AT THE HEAVIEST LOAD:** the stall bucket on 5.265 carried 3,850 candle reads; the most seen on
  5.267 is 2,708. And 5.265 was clean in 14 of 21 buckets. Three clean buckets are a first reading, not the proof.
  The proof is this block after a night (9 Dec).
- **Part 3, the route (5.266):** `http 200 state OK count 32 age_s 6`; the six names answer as written before the
  paste — NAS100 → US100 held, DOGE / LINK / US30Y not held, US10Y held on 15m 1h 4h 1d and RETIRED, BNBUSD → BNB
  held. First live witness of the route.
- **Part 4:** 33 of 100 connections; two `idle in transaction` at 00:00:00 (work in progress at the instant of
  asking, not a held transaction).
- **ALSO ON THE PASTE, not new:** `cryptohunter  Up 6 weeks (unhealthy)` — the container of 22 Oct, already an open
  item; `stockhunter  Up 21 hours`.

## S1 — name the slow page(s) since the restart. Linux box: vmi3221804. Read-only (ONE line). Written 21:11 UTC, given in chat in the same turn

```
cd /srv/brotherbot && echo "== S1: every slow page since the app started ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; docker compose ps --format '{{.Service}}  {{.Status}}' app < /dev/null ; docker compose logs -t --no-log-prefix app 2>&1 < /dev/null | grep -F "SLOW PAGE" | cut -c1-220 ; echo "slow pages in all: $(docker compose logs -t --no-log-prefix app 2>&1 < /dev/null | grep -cF 'SLOW PAGE')   QueuePool lines in all: $(docker compose logs -t --no-log-prefix app 2>&1 < /dev/null | grep -cF 'QueuePool limit')" ; echo "== S1 done =="
```

Tested here: syntax; the `grep`/`cut`/count parts on made-up log lines (one request line, one SLOW PAGE line, one
QueuePool line → the one SLOW PAGE line printed, counts 1 and 1). Not tested here: docker.
**Reading rules, written before the paste:** a line of about 30 s on a path that only reads a small row
(`/readyz`, a telemetry door) = the stall's shape, a finding against 5.267. A line of 10–20 s on a heavy page
(`/desk`, a chart, an admin report) with `QueuePool lines in all: 0` = a slow page of its own, not the stall; it is
recorded with its path and left for its own look. Anything else: say what it is, do not fit it to either.

## D4 READ-BACK (his paste, read at 2026-12-08 20:49 UTC; the paste carries no clock of its own)

```
[+] Building 1/1
 ✔ brotherbot-sweeper  Built                                                                                       0.0s
[+] Running 3/3
 ✔ Container brotherbot-db-1       Healthy                                                                         5.0s
 ✔ Container brotherbot-app-1      Started                                                                         5.5s
 ✔ Container brotherbot-sweeper-1  Started                                                                         5.6s
app 5.267  sweeper 5.267  head a45231a
```

- **The last line is the expected line, word for word.** App and sweeper both answer 5.267 from inside their own
  containers; the checkout's head is `a45231a` (the merge of pull request 181). Both containers were started again.
- **WHEN:** not on the paste. Between the first P1 (20:24:14 UTC, still 5.265) and 20:49 UTC, when it was read here.
  The second P1 prints each container's uptime, which dates the restart.
- **NOT SEEN on this paste:** the lines above the build tail — the branch check, `running 5.265`, the
  `app log kept: N lines` line, the pull. The chain is joined with `&&`, so the last line could not print unless
  each of them succeeded; that is inference from the block's shape, not a witness. Whether
  `$HOME/applog-before-5.267.log` holds the old log is read from the file itself when it is needed.
- **WHAT THIS DOES NOT SAY:** that the stall is gone. A version line is not a verdict. That is P1's job: 20 minutes
  after the restart at the Terminal's rate, then again after a night.

## P1 READ-BACK, FIRST PASTE (box clock 2026-12-08 20:24:14 UTC) — RUN BEFORE D4: THE BOX IS STILL ON 5.265. THE "BEFORE" PICTURE

His message opened with the words `app 5.267  sweeper 5.267  head a45231a give me update command after` and then
this paste. The paste itself says 5.265: the first words are the EXPECTED line from chat, not a line the box printed.
D4 was given a second time at 20:27 UTC, word for word from its tested file. **D4's output: NOT SEEN.**

```
== P1: is 5.267 doing its work ==
box clock 2026-12-08 20:24:14 UTC
app 5.265  sweeper 5.265  head 7e64752
-- 1. our containers --
app  Up 4 hours (healthy)
cryptohunter  Up 6 weeks (unhealthy)
db  Up 7 weeks (healthy)
redis  Up 7 weeks
stockhunter  Up 20 hours
sweeper  Up 4 hours
-- 2. per 10 minutes since the app started: all requests, GET market/candles, answers 5xx, QueuePool lines, SLOW PAGE lines --
18:20  all=1610  market_candles=647  5xx=5  queuepool=345  slow=177
18:30  all=2975  market_candles=989  5xx=0  queuepool=0  slow=0
18:40  all=3313  market_candles=1289  5xx=0  queuepool=0  slow=1
18:50  all=3379  market_candles=1337  5xx=0  queuepool=0  slow=0
19:00  all=5747  market_candles=3185  5xx=0  queuepool=0  slow=0
19:10  all=5622  market_candles=2681  5xx=0  queuepool=0  slow=0
19:20  all=5583  market_candles=2727  5xx=0  queuepool=0  slow=0
19:30  all=5626  market_candles=2852  5xx=0  queuepool=0  slow=0
19:40  all=5534  market_candles=2540  5xx=0  queuepool=0  slow=0
19:50  all=5714  market_candles=2721  5xx=0  queuepool=0  slow=0
20:00  all=6384  market_candles=3850  5xx=1  queuepool=11  slow=27
20:10  all=5426  market_candles=2404  5xx=0  queuepool=0  slow=2
20:20  all=2256  market_candles=1088  5xx=0  queuepool=0  slow=0
-- 3. the new route, asked from inside the app --
instruments route: http 404 state None count None age_s None
-- 4. the database's connections now --
 client_addr | state | connections | longest_in_state
-------------+-------+-------------+------------------
 172.19.0.3  | idle  |          20 | 00:00:23
 172.19.0.5  | idle  |           1 | 00:00:10
 172.19.0.6  | idle  |           5 | 00:00:56
 172.19.0.8  | idle  |           1 | 00:00:24
(4 rows)

 connections_all_databases | max_connections
---------------------------+-----------------
                        33 | 100
(1 row)

== P1 done ==
```

**Read against the rules written before the paste:**
1. `app 5.265  sweeper 5.265  head 7e64752`, app and sweeper `Up 4 hours` = **D4 has not run.** (That line is also the
   fresh read-only witness D4 depends on: the head and the version are what D4 expects.)
2. **The stall came back on the old code at 20:00–20:09 UTC:** `queuepool=11  slow=27  5xx=1`, in the bucket with the
   most candle reads of the evening (`market_candles=3850`). Small, like 17:00 and 17:20. So the dirty buckets
   known on 5.265 are 17:00, 17:10, 17:20, 17:40, 18:20, 20:00 and 20:10 (2 slow) — 7 of the 21 between 16:59 and
   20:24. That is the rate 5.267 has to beat.
3. **The Terminal's candle reads went back up at 19:00:** 989–1,337 per 10 minutes from 18:30 to 18:59, then
   2,404–3,850. Why it fell at 18:27 and rose at 19:00 is theirs to say (the note after W15 asks).
4. Part 3: `http 404` — the route does not exist in 5.265. **My reading rules had no line for 404**; it means "the
   old code answers", nothing else.
5. Part 4: 33 connections of 100, all idle — the same picture as 18:48.
6. The `18:20` line (`all=1610 … queuepool=345`) is a PARTIAL bucket: the 2-hour window opened at 18:24. W15 has the
   whole one (2,273 / 1,073).

## W15 READ-BACK (his paste; box clock 2026-12-08 18:59:24 UTC) — THE STALL, MINUTE BY MINUTE; S4 RAN

```
== W15: what happened in the app between 18:15 and 18:32 UTC ==
box clock 2026-12-08 18:59:24 UTC
-- 1. per 10 minutes, last 2 hours: time, all requests, GET market/candles, answers 5xx, QueuePool lines, SLOW PAGE lines --
16:50  all=246  market_candles=68  5xx=0  queuepool=0  slow=0
17:00  all=5542  market_candles=3044  5xx=1  queuepool=5  slow=8
17:10  all=5650  market_candles=3112  5xx=0  queuepool=0  slow=17
17:20  all=6347  market_candles=3572  5xx=1  queuepool=11  slow=11
17:30  all=6250  market_candles=3477  5xx=0  queuepool=0  slow=0
17:40  all=6675  market_candles=3461  5xx=0  queuepool=0  slow=1
17:50  all=5474  market_candles=2674  5xx=0  queuepool=0  slow=0
18:00  all=6410  market_candles=3700  5xx=0  queuepool=0  slow=0
18:10  all=5630  market_candles=2772  5xx=0  queuepool=0  slow=0
18:20  all=2273  market_candles=1227  5xx=23  queuepool=1073  slow=407
18:30  all=2975  market_candles=989  5xx=0  queuepool=0  slow=0
18:40  all=3313  market_candles=1289  5xx=0  queuepool=0  slow=1
18:50  all=3310  market_candles=1282  5xx=0  queuepool=0  slow=0
-- 2. the same per MINUTE, 18:15 to 18:32 --
18:15  all=663  market_candles=300  5xx=0  queuepool=0  slow=0
18:16  all=590  market_candles=252  5xx=0  queuepool=0  slow=0
18:17  all=392  market_candles=254  5xx=0  queuepool=0  slow=0
18:18  all=489  market_candles=152  5xx=0  queuepool=0  slow=0
18:19  all=740  market_candles=374  5xx=0  queuepool=0  slow=0
18:20  all=481  market_candles=456  5xx=0  queuepool=28  slow=29
18:21  all=48  market_candles=41  5xx=5  queuepool=180  slow=62
18:22  all=48  market_candles=43  5xx=4  queuepool=146  slow=60
18:23  all=55  market_candles=33  5xx=6  queuepool=322  slow=69
18:24  all=195  market_candles=52  5xx=3  queuepool=156  slow=47
18:25  all=305  market_candles=218  5xx=3  queuepool=69  slow=53
18:26  all=321  market_candles=166  5xx=2  queuepool=106  slow=71
18:27  all=173  market_candles=64  5xx=0  queuepool=66  slow=16
18:28  all=312  market_candles=84  5xx=0  queuepool=0  slow=0
18:29  all=335  market_candles=70  5xx=0  queuepool=0  slow=0
18:30  all=165  market_candles=5  5xx=0  queuepool=0  slow=0
18:31  all=234  market_candles=84  5xx=0  queuepool=0  slow=0
18:32  all=548  market_candles=281  5xx=0  queuepool=0  slow=0
-- 3. the first 30 SLOW PAGE lines from 18:10 on, in time order --
18:20:33 SLOW PAGE 31.3s GET /api/v1/market/candles -> 200
18:20:33 SLOW PAGE 31.0s GET /api/v1/market/candles -> 200
18:20:33 SLOW PAGE 31.4s GET /api/v1/market/candles -> 200
18:20:33 SLOW PAGE 30.9s GET /api/v1/market/candles -> 200
18:20:34 SLOW PAGE 32.2s GET /api/v1/market/candles -> 200
18:20:34 SLOW PAGE 31.7s POST /webhooks/crypto/telemetry -> 200
18:20:34 SLOW PAGE 32.0s GET /api/v1/market/candles -> 200
18:20:34 SLOW PAGE 32.1s GET /api/v1/market/candles -> 200
18:20:34 SLOW PAGE 32.3s GET /api/v1/market/candles -> 200
18:20:34 SLOW PAGE 31.9s GET /api/v1/market/candles -> 200
18:20:34 SLOW PAGE 32.0s GET /api/v1/market/candles -> 200
18:20:34 SLOW PAGE 30.8s GET /api/v1/market/candles -> 200
18:20:34 SLOW PAGE 31.9s GET /api/v1/market/candles -> 200
18:20:34 SLOW PAGE 30.7s GET /api/v1/market/candles -> 200
18:20:34 SLOW PAGE 30.7s GET /api/v1/market/candles -> 200
18:20:35 SLOW PAGE 30.6s GET /api/v1/market/candles -> 200
18:20:37 SLOW PAGE 32.3s GET /api/v1/market/candles -> 200
18:20:37 SLOW PAGE 33.0s GET /api/v1/market/candles -> 200
18:20:37 SLOW PAGE 31.8s GET /api/v1/market/candles -> 200
18:20:38 SLOW PAGE 32.9s GET /api/v1/market/candles -> 200
18:20:38 SLOW PAGE 31.9s GET /api/v1/market/candles -> 200
18:20:38 SLOW PAGE 31.6s GET /api/v1/market/candles -> 200
18:20:39 SLOW PAGE 32.6s GET /api/v1/market/snapshot -> 200
18:20:46 SLOW PAGE 30.6s GET /api/v1/market/candles -> 200
18:20:46 SLOW PAGE 30.7s GET /api/v1/market/candles -> 200
18:20:46 SLOW PAGE 30.3s GET /api/v1/market/candles -> 200
18:20:46 SLOW PAGE 30.8s GET /api/v1/market/candles -> 200
18:20:46 SLOW PAGE 30.8s GET /api/v1/market/candles -> 200
18:20:47 SLOW PAGE 30.5s GET /api/v1/market/candles -> 200
18:21:04 SLOW PAGE 61.1s POST /webhooks/crypto/telemetry -> 200
-- 4. the sweeper's sweeps, last 75 minutes: time, seconds, memory --
17:44:49 SWEEP MEMORY 37 s · 748 MB -> 748 MB · gained: nothing over 1 MB
17:46:56 SWEEP MEMORY 67 s · 748 MB -> 751 MB · gained: live_opps.sweep +3 MB
17:48:41 SWEEP MEMORY 44 s · 751 MB -> 751 MB · gained: nothing over 1 MB
17:50:50 SWEEP MEMORY 70 s · 751 MB -> 751 MB · gained: nothing over 1 MB
17:52:27 SWEEP MEMORY 36 s · 751 MB -> 751 MB · gained: nothing over 1 MB
17:54:00 SWEEP MEMORY 33 s · 751 MB -> 751 MB · gained: nothing over 1 MB
17:55:52 SWEEP MEMORY 52 s · 751 MB -> 754 MB · gained: snapshots.warm_all [while hits-14 ran] +3 M
17:57:34 SWEEP MEMORY 42 s · 764 MB -> 764 MB · gained: nothing over 1 MB
17:59:18 SWEEP MEMORY 44 s · 764 MB -> 764 MB · gained: nothing over 1 MB
18:01:43 SWEEP MEMORY 84 s · 764 MB -> 764 MB · gained: nothing over 1 MB
18:03:42 SWEEP MEMORY 60 s · 764 MB -> 764 MB · gained: nothing over 1 MB
18:05:28 SWEEP MEMORY 46 s · 764 MB -> 764 MB · gained: nothing over 1 MB
18:07:20 SWEEP MEMORY 52 s · 764 MB -> 777 MB · gained: engineering.run_checks [while hits-14 ran]
18:08:58 SWEEP MEMORY 37 s · 786 MB -> 786 MB · gained: nothing over 1 MB
18:10:42 SWEEP MEMORY 44 s · 786 MB -> 786 MB · gained: nothing over 1 MB
18:12:26 SWEEP MEMORY 45 s · 786 MB -> 786 MB · gained: nothing over 1 MB
18:14:07 SWEEP MEMORY 40 s · 786 MB -> 786 MB · gained: nothing over 1 MB
18:16:07 SWEEP MEMORY 60 s · 786 MB -> 786 MB · gained: nothing over 1 MB
18:18:42 SWEEP MEMORY 95 s · 786 MB -> 799 MB · gained: engineering.run_checks [while hits-14 ran]
18:20:27 SWEEP MEMORY 46 s · 804 MB -> 804 MB · gained: nothing over 1 MB
18:22:19 SWEEP MEMORY 52 s · 804 MB -> 804 MB · gained: nothing over 1 MB
18:24:11 SWEEP MEMORY 52 s · 804 MB -> 804 MB · gained: nothing over 1 MB
18:25:49 SWEEP MEMORY 38 s · 804 MB -> 804 MB · gained: nothing over 1 MB
18:27:38 SWEEP MEMORY 48 s · 804 MB -> 804 MB · gained: nothing over 1 MB
18:29:18 SWEEP MEMORY 40 s · 804 MB -> 804 MB · gained: nothing over 1 MB
18:31:05 SWEEP MEMORY 47 s · 804 MB -> 804 MB · gained: nothing over 1 MB
18:32:35 SWEEP MEMORY 30 s · 790 MB -> 790 MB · gained: nothing over 1 MB
18:34:13 SWEEP MEMORY 38 s · 790 MB -> 790 MB · gained: nothing over 1 MB
18:35:41 SWEEP MEMORY 28 s · 790 MB -> 790 MB · gained: nothing over 1 MB
18:37:09 SWEEP MEMORY 28 s · 790 MB -> 790 MB · gained: nothing over 1 MB
18:38:44 SWEEP MEMORY 35 s · 790 MB -> 790 MB · gained: nothing over 1 MB
18:40:12 SWEEP MEMORY 28 s · 790 MB -> 790 MB · gained: nothing over 1 MB
18:41:43 SWEEP MEMORY 31 s · 790 MB -> 790 MB · gained: nothing over 1 MB
18:43:53 SWEEP MEMORY 70 s · 790 MB -> 790 MB · gained: nothing over 1 MB
18:46:06 SWEEP MEMORY 74 s · 767 MB -> 767 MB · gained: nothing over 1 MB
18:48:05 SWEEP MEMORY 59 s · 767 MB -> 767 MB · gained: nothing over 1 MB
18:49:47 SWEEP MEMORY 41 s · 767 MB -> 767 MB · gained: nothing over 1 MB
18:51:39 SWEEP MEMORY 52 s · 767 MB -> 767 MB · gained: nothing over 1 MB
18:53:18 SWEEP MEMORY 40 s · 767 MB -> 767 MB · gained: nothing over 1 MB
18:55:06 SWEEP MEMORY 48 s · 767 MB -> 794 MB · gained: snapshots.warm_all [while hits-14 ran] +26
18:56:52 SWEEP MEMORY 46 s · 816 MB -> 816 MB · gained: nothing over 1 MB
18:58:26 SWEEP MEMORY 34 s · 816 MB -> 816 MB · gained: nothing over 1 MB
-- 5. the database's own log, last 75 minutes: faults, checkpoints, autovacuum --
18:28:31.013325368Z 2026-12-08 18:28:31.012 UTC [28] LOG:  checkpoint starting: time
18:28:32.256666902Z 2026-12-08 18:28:32.254 UTC [28] LOG:  checkpoint complete: wrote 10 buffers (0.1%); 0 WAL file(s) added, 0 removed, 1 recycled; write=0.917 s, sync=0.299 s, t
18:33:31.346851439Z 2026-12-08 18:33:31.342 UTC [28] LOG:  checkpoint starting: time
18:33:39.896736096Z 2026-12-08 18:33:39.896 UTC [28] LOG:  checkpoint complete: wrote 57 buffers (0.3%); 0 WAL file(s) added, 0 removed, 0 recycled; write=8.258 s, sync=0.258 s, t
18:38:32.002707193Z 2026-12-08 18:38:31.991 UTC [28] LOG:  checkpoint starting: time
18:38:32.233727778Z 2026-12-08 18:38:32.231 UTC [28] LOG:  checkpoint complete: wrote 2 buffers (0.0%); 0 WAL file(s) added, 0 removed, 2 recycled; write=0.016 s, sync=0.130 s, to
18:43:31.337603119Z 2026-12-08 18:43:31.333 UTC [28] LOG:  checkpoint starting: time
18:43:52.263759808Z 2026-12-08 18:43:52.262 UTC [28] LOG:  checkpoint complete: wrote 6 buffers (0.0%); 0 WAL file(s) added, 0 removed, 0 recycled; write=20.635 s, sync=0.262 s, t
18:48:31.360434016Z 2026-12-08 18:48:31.358 UTC [28] LOG:  checkpoint starting: time
18:48:44.734057166Z 2026-12-08 18:48:44.733 UTC [28] LOG:  checkpoint complete: wrote 128 buffers (0.8%); 0 WAL file(s) added, 0 removed, 1 recycled; write=13.202 s, sync=0.099 s,
18:53:31.814207685Z 2026-12-08 18:53:31.812 UTC [28] LOG:  checkpoint starting: time
18:53:35.493580934Z 2026-12-08 18:53:35.492 UTC [28] LOG:  checkpoint complete: wrote 38 buffers (0.2%); 0 WAL file(s) added, 0 removed, 1 recycled; write=3.574 s, sync=0.063 s, t
18:58:31.542142501Z 2026-12-08 18:58:31.541 UTC [28] LOG:  checkpoint starting: time
18:58:34.756749539Z 2026-12-08 18:58:34.755 UTC [28] LOG:  checkpoint complete: wrote 33 buffers (0.2%); 0 WAL file(s) added, 0 removed, 1 recycled; write=3.123 s, sync=0.068 s, t
-- 6. Stock Hunter: a backtest running now, and research rows written in the last day --
backtests running: 0
 group | regime | cost_pass |  status  | rows |         first_written         |         last_written
-------+--------+-----------+----------+------+-------------------------------+-------------------------------
 D     | H      | s5_c0     | COMPLETE |   24 | 2026-12-08 16:23:39.207799+00 | 2026-12-08 16:46:18.355553+00
 D     | H      | s5_c05    | COMPLETE |   24 | 2026-12-08 16:24:05.870292+00 | 2026-12-08 16:46:45.079605+00
 D     | H      | s10_c0    | COMPLETE |   24 | 2026-12-08 16:24:32.374448+00 | 2026-12-08 16:47:13.53514+00
 D     | H      | s10_c05   | COMPLETE |   24 | 2026-12-08 16:24:59.318127+00 | 2026-12-08 16:47:41.352338+00
(4 rows)

== W15 done ==
```

**Read against the rules written before the paste:**
1. **The Terminal did not ask MORE in the burst — it had been asking much all along.** `market_candles` per 10
   minutes: 2,674–3,700 from 17:00 to 18:19 (about 5 a second; the log window opens at 16:59, so "since when" is NOT
   KNOWN), 1,227 in the burst, **989–1,289 since 18:28**. On 1 Dec it was 171 a minute (1,710 per 10). What halved it
   at 18:27 is theirs to say.
2. **The onset is 18:20:02, and the workers were STALLED, not flooded** (rule 2): all answers per minute 392–740 before,
   then **48, 48, 55** at 18:21–18:23 with four workers, back to 312 at 18:28. `queuepool` per minute 28 → 180 → 146
   → 322 → 156 → 69 → 106 → 66 → 0.
3. **The first slow pages are VICTIMS, all of one kind:** 22 requests finish inside 18:20:33–18:20:38, each after
   30.6–33.0 s, each answered 200. A request that itself waited 30 s for a connection is refused (500); these were
   answered, so they waited somewhere else — for a worker that answered nobody for 30 s. `POST
   /webhooks/crypto/telemetry` 31.7 s, then 61.1 s (two stalls in a row). No page is slow BEFORE 18:20:33.
4. **The database was not slow:** the sweeper's sweeps through the burst took 46, 52, 52, 38, 48 s — its usual 28–95.
5. **The database's log:** only checkpoints, small. THIN SPOT OF THE BLOCK: `tail -14` shows 18:28 onwards only, so a
   FATAL line at 18:20 would not be in this paste. Not read.
6. **S4 RAN AND COMPLETED** — item 4 of his order of this morning: group D, regime H, four cost passes × 24 rows = 96
   rows, all `COMPLETE`, written 16:23:39 → 16:47:41 UTC; no backtest running now. It ended 93 minutes before the
   burst: not its cause. What the rows SAY (the verdicts) is not read yet.
7. **Also in the paste:** small stalls before the big one — slow lines 8 / 17 / 11 / 1 in 17:00 / 17:10 / 17:20 / 17:40,
   with 5 and 11 QueuePool lines. The sweeper's memory 748 → 816 MB in 75 minutes, with falls (804 → 790 → 767).
8. **NOT explained:** 1,073 QueuePool lines are about 540 refused waits, but only 23 answers 5xx are in the access
   log. Where the other waits' answers went (callers that had hung up, or an error caught and answered 200) is not
   read. If any were caught and answered 200, that is a second fault.

**THE CAUSE — reproduced here on a throwaway Postgres with the box's own numbers (pool 5 + 10, one worker):**

| the load | before 5.267 | with 5.267 |
|---|---|---|
| 60 ordinary requests, each holding a session 0.3 s | 2.1 s, 60 × 200 | 2.1 s, 60 × 200 |
| the same + ONE `GET /readyz` after 0.15 s | **31.9 s**; `/readyz` 500; 16 of the 60 → 500; 17 QueuePool lines | 2.1 s, all 200 |
| the same 60 + 30 posts to an `async` route that queries, 0.05 s apart | **over 120 s, three runs**: 5–15 of 90 answered 200, the rest 500 or the caller gave up at 120 s | 2.2–2.4 s, all 200 |

A query made ON THE EVENT LOOP waits, when the worker's 15 connections are all out, for one to come back. The
threads give a connection back in a request's teardown — and the teardown is scheduled by the loop that is
waiting. So nothing moves until the pool's 30 s timeout, the worker answers nobody meanwhile, and the next such
query starts it again. Two places query on the loop: the `maintenance_gate` middleware (every ordinary page and
`/readyz`, which Docker asks every 30 s) and about thirty `async def` routes — the three EA telemetry doors (156
posts per 10 minutes), `/webhooks/brain/signal` (53) among them. What empties the 15 for an instant: a batch of
the Terminal's candle reads. The same error text is in the 1 Dec entries (13 and 52 lines), read then as the
sweep's doing.

## NOTE FOR THE TERMINAL WINDOW — after W15 (copy as it is)

```
FROM THE PLATFORM WINDOW — 8 Dec 2026, read on the box 18:59:24 UTC (block W15)
1. Our API stalled from 18:20:02 to about 18:27 UTC. Our fault: a database call on the event loop waiting for a connection only that loop could free. Cause reproduced, fix built (platform 5.267), NOT yet on the box. In those minutes we answered about 50 requests a minute instead of about 600.
2. Separately, MT5 52834417 has no broker since about 17:56 UTC (its reporter says so; no 1m bar after 17:55). Still so at 18:33. So your DATA UPSTREAM DOWN has two causes tonight: stale bars from 17:56, and our stall 18:20-18:27.
3. Your GET /api/v1/market/candles, counted in our log: 2,674 to 3,700 per 10 minutes from 16:59 to 18:19 (about 5 a second); 989 to 1,289 per 10 minutes since 18:28. On 1 Dec it was 171 a minute. Question: what changed on your side at about 18:27, and what was deployed before 17:00?
4. Question: how many requests do you hold in flight to us at once, at most? Your batches are what empties a worker's 15 connections for an instant. 5.267 makes that instant harmless, but please tell us the number and the steady rate you intend.
5. As told before: 5.266 adds GET /api/v1/market/instruments (?names=A,B,C). Also not yet on the box.
```

## NOTE FOR THE BOT WINDOW — after W13 and W15 (copy as it is)

```
FROM THE PLATFORM WINDOW — 8 Dec 2026, read on the box 18:33:05 and 18:59:24 UTC (blocks W13, W15)
1. MT5 52834417 has no broker since about 17:56 UTC: its reporter posts internet_ok=false with MT5 running; all 30 symbols have a 1m bar through 17:54, none after 17:55. Platform incident INC-0071 opened 17:57:23 UTC. Still so at 18:33. v7 cannot manage a position on that terminal until it is back. Reconnecting is at the Windows terminal (Shyam).
2. Our app stalled 18:20:02 to about 18:27 UTC (our fault, fix built as 5.267, not yet on the box). Two POST /api/v1/heartbeat/trade got 500 from us, and posts to /webhooks/brain/signal and the EA telemetry doors waited 30 to 60 s. Question: does the reporter send a trade post again after a 500 or a timeout? Does the brain send a mirror post again? If not, tell us which ids went out in those minutes and we compare.
```

## W14b — SUPERSEDED BY W15 (never given in chat; kept as the record). Which pages are slow. Linux box: vmi3221804. Read-only (ONE line)

```
cd /srv/brotherbot && echo "== W14b: which pages took 10 s or more in the last 90 minutes (the app's own SLOW PAGE lines) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "-- count, longest seconds, method and path --" ; docker compose logs --no-log-prefix --since 90m app 2>&1 < /dev/null | awk '{ if (match($0,/SLOW PAGE [0-9.]+s [A-Z]+ [^ ]+/)) { split(substr($0,RSTART,RLENGTH),a," "); k=a[4] " " a[5]; s=a[3]+0; c[k]++; if (s>m[k]) m[k]=s } } END { n=0; for (k in c) { printf "%d  %.1f  %s\n", c[k], m[k], k; n++ } if (n==0) print "none" }' | sort -rn | head -20 ; echo "-- SLOW PAGE lines per 10 minutes, last 4 hours --" ; docker compose logs -t --no-log-prefix --since 4h app 2>&1 < /dev/null | grep 'SLOW PAGE' | awk '{ print substr($1,12,4) "0" }' | sort | uniq -c ; echo "== W14b done =="
```

**Correct output:** count, longest seconds, method and path per slow page (or `none`), then the lines per 10 minutes.
Tested here on made-up lines. A request that waited 30 s for a connection shows here as about 30 s — so a page at
30.x s is a VICTIM of the shortage; a page well above 30 s, or one slow BEFORE the errors began, is a suspect.

## ANSWER FOR THE TERMINAL WINDOW — after W12 (copy as it is)

```
FROM THE PLATFORM WINDOW — 8 Dec 2026, read on the box 18:08:57 UTC (block W12), answers your note of 17:47 UTC
2. Push rhythm: about 61 s, not 2 minutes. 1,449 to 1,491 candle posts per 10 minutes over 150 series (30 symbols x 5 timeframes) = 9.7 to 9.9 cycles. Two 1m bars landing together = one cycle crossing a minute edge.
3. BNB 15m: both holes are one stretch. 4 Dec 21:45 -> 22:45 UTC (3 bars) and 4 Dec 22:45 -> 5 Dec 22:00 UTC (92 bars) = 95. Friday 22:00 to Saturday 22:00 UTC. Not today's outage. Broker break for BNBUSD or lost bars: NOT KNOWN; only MT5's own history can say.
4. US10Y: retired 2026-08-27 20:58 UTC. Every market response carries it in `retired`; `market_status` is the calendar only and never knew a symbol. Its 15m series ends 27 Aug 20:30. Its 1d bars (to 4 Dec) come from another source (us-treasury-par-yield-v1) and are the YIELD, a different instrument.
5. DOGE, LINK, US30Y, NAS100: no row at all, any of 1m / 15m / 1d. NAS100 is an ingest alias: its bars are under US100 (1m, 15m, 1d present).
6. 1m holes in our last 300 bars (all 8 Dec, UTC): DOT 15 bars in 11 holes (12:44, 12:46, 13:09, 13:18, 13:26-13:29, 13:44, 14:10-14:11, 14:26, 16:41, 16:59, 17:07); AAPL 4 (12:53, 13:16, 13:42, 14:14); ADA 1 (13:59); VIX 1 (13:20). None is inside a known outage, and no two symbols miss the same minute. The reporter re-sends the newest 100 bars of every series each cycle, so a hole that stays is a minute MT5 had no bar for when asked: "no tick" as far as our side can see. Second witness = MT5's history (repair dry run, 9 Dec). Your DOT 17 / AAPL 6 against our 15 / 4: windows 20 minutes apart; the difference is NOT explained.
7. NEW, not yet confirmed: at 18:08:57 the newest 1m bar was 17:55:00 (BNB and US100 alike) while candle posts went on at the normal rate. That is this morning's outage pattern (posts continue, bars stop). ONE witness so far; block W13 reads the second (the reporter's own `internet_ok`).
8. NEW route, in platform 5.266 (built, NOT yet on the box): GET /api/v1/market/instruments — every name we hold bars for, per timeframe and source, with `retired`, `market_status` and the alias map. `?names=NAS100,DOGE,LINK` answers your own list name by name: `held` true / false, `stored_as`, `is_alias`. A name absent from the list has NO series here. Same key as the other market routes.
```

## W9 — what the bot window asked us to count (notes A–C of 8 Dec). Linux box: vmi3221804. Read-only (ONE line)

```
cd /srv/brotherbot && echo "== W9: what the bot window asked us to count ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on" db psql -U brotherbot -d brotherbot -X -q -P pager=off -c "select payload->>'system' as sender, count(*) as posts_3d, count(distinct coalesce(payload->>'signal_id','') || '|' || coalesce(payload->>'symbol','') || '|' || coalesce(payload->>'status','')) as distinct_id_symbol_status from webhook_logs where endpoint = '/webhooks/brain/signal' and created_at > now() - interval '3 days' group by 1 order by 2 desc limit 12" -c "select sender, count(*) as same_post_again_within_5s, min(created_at) as first_seen, max(created_at) as last_seen from (select payload->>'system' as sender, created_at, lag(created_at) over (partition by payload->>'system', payload->>'signal_id', payload->>'symbol', payload->>'status' order by created_at) as prev from webhook_logs where endpoint = '/webhooks/brain/signal' and created_at > now() - interval '3 days') x where prev is not null and created_at - prev < interval '5 seconds' group by 1 order by 2 desc limit 12" -c "select source as ea, account_mode, count(*) as snapshots_kept, max(received_at) as newest, date_trunc('second', now() - max(received_at)) as age from metal_telemetry group by 1, 2 order by 1, 2" -c "select endpoint, to_char(date_trunc('hour', created_at), 'DD HH24') as day_hour_utc, count(*) as stored from webhook_logs where source = 'nrtr-ea' and created_at > now() - interval '14 hours' group by 1, 2 order by 1, 2" -c "select bars_0751_to_0811, count(*) as symbols, min(symbol) as example from (select symbol, count(*) filter (where ts >= '2026-12-08 07:51+00' and ts <= '2026-12-08 08:11+00') as bars_0751_to_0811 from candles where tf = '1m' and ts >= '2026-12-08 07:00+00' and ts < '2026-12-08 09:00+00' group by symbol) x group by 1 order by 1" -c "select created_at as newest_v7_heartbeat, (select string_agg(k, ', ' order by k) from json_object_keys(payload) k) as its_keys_names_only from brain_artifacts where kind = 'v7_heartbeat' order by created_at desc limit 1" < /dev/null ; echo "-- telemetry posts in the app's own log since it started: route, status, count --" ; docker compose logs --no-log-prefix app 2>&1 < /dev/null | grep -E '"POST /webhooks/(metal|crypto|forex)/telemetry' | awk '{ r="?"; if (match($0,/POST [^ ?"]+/)) r=substr($0,RSTART+5,RLENGTH-5); s="?"; if (match($0,/HTTP\/1\.[01]" [0-9][0-9][0-9]/)) s=substr($0,RSTART+RLENGTH-3,3); c[r " " s]++ } END { for (k in c) print k, c[k] }' | sort ; echo "== W9 done =="
```

**Correct output:** six tables, the telemetry routes with their status counts, then `== W9 done ==`. The SQL was
tested here on a throwaway database with made-up rows; the log line's `awk` on three made-up lines.
**How to read it, written before the paste:**
1. `sender` / `posts_3d` — every post at the signal door in three days, by the sender's own `system` word.
2. `same_post_again_within_5s` — the same sender, id, symbol AND status arriving again inside five seconds. **A row
   for the MT5 sensor here = the doubled `C:\MT5_sensor` reaches us twice; no row = it does not** (in three days; a
   sensor that fired nothing proves nothing — table 1 says how many posts it made).
3. `ea` / `account_mode` — what each NRTR EA itself says it runs on. `real` = the pages' "ANALYSIS ONLY — DEMO"
   header is false for it today, and 5.264 reads this word. `age` far over a minute = that EA's posts are not arriving.
4. NRTR telemetry stored per hour: an hour missing or thin beside its neighbours = the EA's "POST failed" lines.
5. `bars_0751_to_0811` — 21 for a symbol that traded all through = the first outage's hole was healed by the re-push.
6. The key NAMES of v7's newest heartbeat (no values). `pullback_systems` among them = card A4 can READ the v4 switch.
The last section counts what the app answered to the EAs since the app started: anything but 200 is a refusal of ours.

## W9 READ-BACK (his paste, box clock 2026-12-08 14:33:39 UTC)

| Table | What the paste says | Read by the rule written above |
|---|---|---|
| 1 senders, 3 days | NQ-EA 9,472 posts (3,375 distinct id+symbol+status) · BS-MT5 160 (43) · BSv18 21 (21) · BSv7 8 (8) | the MT5 sensor posted; Pine's two senders post each event once |
| 2 same post again within 5 s | NQ-EA 2,567 · BS-MT5 23 (first 6 Dec 02:01:27, last 8 Dec 13:02:49 UTC) | **the row exists: the same MT5-sensor post did reach us again inside 5 s, 23 times.** WHY is not in the paste — see below |
| 3 EA account mode | Crypto **real** 152,423 kept, newest 17 s · Forex **real** 136,910, 37 s · Metal **real** 42,793, 38 s · demo: 126 + 6 kept, newest 10 Oct | all three EAs run on real money and are arriving; the pages' fixed "DEMO" is false → **5.264** |
| 4 telemetry stored per hour, 8 Dec | no hour missing 00–14 UTC. Crypto 420–472 an hour, forex 391–474, metal 123–143 (hour 00 about half: the app restarted 00:20; hour 14 was 33 minutes old) | no hole the size of an outage. Forex 08–11 UTC is 391–409 beside 431–474 — thinner, cause NOT known |
| 5 bars 07:51–08:11 | 21 of 21 for 27 symbols · 18 for 2 (example ADA) · 14 for 1 (AAPL) | **the first outage's 1-minute hole is healed for 27 symbols.** ADA-type and AAPL: whether they print every minute at that hour is NOT known |
| 6 v7 heartbeat keys | 28 key names; `source_gate`, `engine_arm`, `independent_engines`, `trade_mode` are there; **`pullback_systems` is NOT** | card A4 cannot read the v4 switch today. Asked of the bot window (below) |
| app log since restart | crypto 200 ×177 · forex 200 ×156 · metal 200 ×50 | since the restart (14:08:26 UTC by W8; written here as "~14:20" until W8 gave the time) our door refused no telemetry post. Before it the log went with the old container: NOT SEEN |

**Table 2, said straight.** My rule said "a row = the doubled sensor reaches us twice". The row is there, so the same
post does arrive again. But the paste carries a second sender nobody has called doubled (NQ-EA) with the same
pattern at a higher share (2,567 of 9,472 = 27 %; BS-MT5 23 of 160 = 14 %), and a sensor that sent EVERY event twice
would show near half its posts as "again" (about 80 of 160), not 23. Also 160 posts make only 43 distinct
id+symbol+status: 117 repeats, of which 94 arrive LATER than 5 s — a re-send habit of the sensor itself would look
exactly like that. **Verdict: repeats PROVEN, cause CANNOT SEPARATE from this side** (second process vs the sensor's
own re-send). By the door's code a repeat does not make a second Signal row (one row per id; `duplicate_ingest` is
recorded) — that is code read, not counted on the box. My rule was too simple; that is my error, not the paste's.

**Not measured:** the size of `metal_telemetry` (332,126 kept rows with a whole JSON snapshot each).

## ADDITION FOR THE BOT WINDOW — after W9 (copy as it is)

```text
ADDITION FOR THE BOT WINDOW — from the platform window, 8 Dec 2026, after W9 (box clock 14:33 UTC).
Answers to what your notes A, B, C asked us to count. Nothing on the VPS or in your repos was touched from here.

1. ASKED OF YOU (small, append-only): put `pullback_systems` in v7's heartbeat.
   The newest v7 heartbeat (14:31:58 UTC) has 28 keys. `source_gate`, `engine_arm`, `independent_engines`,
   `trade_mode` are there; `pullback_systems` is not. So the platform's Sources card "v7 · raw Pine mirror" can
   only read `source_gate`, and it said ARMED from 05:04 to 13:18 UTC today while your v4 switch was empty.
   When the key is in the heartbeat (same value /health gives), tell us the commit and the time it went live;
   the card will then READ it. We will not type your ON/OFF times into the platform by hand.

2. THE DOUBLED C:\MT5_sensor — counted at our signal door, three days:
     BS-MT5: 160 posts, 43 distinct (id + symbol + status); the same post again within 5 s: 23 times
             (first 6 Dec 02:01:27 UTC, last 8 Dec 13:02:49 UTC).
     NQ-EA (for comparison): 9,472 posts, 3,375 distinct; again within 5 s: 2,567 times.
   So repeats are real, but we cannot say the second process is the cause: a sensor sending every event twice
   would repeat about 80 of 160, not 23, and 94 of its repeats come later than 5 s. Verdict here: CANNOT SEPARATE.
   What would separate it is on your side: does the sensor re-send the same status by design, and does each of
   the two processes send? (By our door's code a repeat makes no second signal row. Read, not counted.)
   Nothing is asked to be stopped.

3. THE NRTR EAs ON C:\MT5_real — what they tell us about themselves:
     CryptoScalper  account_mode real   152,423 snapshots kept   newest 17 s old
     ForexScalper   account_mode real   136,910                   newest 37 s old
     MetalScalper   account_mode real    42,793                   newest 38 s old
   (demo snapshots: 132 kept, the newest from 10 Oct.) All three are arriving. Our three pages said "DEMO" in a
   fixed header; release 5.264 (built, not merged, not on the box) makes them say LIVE — REAL MONEY from the EA's
   own word, as Shyam decided.
   Two things we could not see, if you know them:
     a) does the EA read the BODY of our answer, or only the HTTP status? (We kept the answer's `label` key
        exactly as it was and only added a key, in case it does.)
     b) does the EA's own payload still carry label "ANALYSIS ONLY - DEMO" on the real account?

4. "NQ telemetry: POST failed" IN THE REAL TERMINAL'S LOG — not a refusal of ours, as far as we can see:
   every hour of 8 Dec has stored snapshots (crypto 420-472 an hour, forex 391-474, metal 123-143), and since
   the app's restart at 14:08:26 UTC every telemetry post was answered 200 (177 + 156 + 50). The app's log
   before 14:08 is gone with the old container, so earlier refusals are NOT SEEN, not excluded. Forex is a
   little thinner 08-11 UTC (391-409). To match them we need only the TIMES of a few "POST failed" lines from
   the Experts log (UTC or VPS clock, say which). No payloads, no account details.

5. THE FIRST OUTAGE (07:51-08:11 UTC): its 1-minute hole is healed, 27 symbols have 21 of 21 bars.
   The second outage's hole (09:53-09:58 UTC, 26 symbols, 5-6 bars each) is still open; repair is planned from
   9 Dec with mt5_repair.py, dry run first, apply only on Shyam's word with a fresh backup.

6. YOUR ALARM IS LOUD NOW: 5.262 + 5.263 are on the box since 14:08:26 UTC. When a reporter says "MT5
   running, not connected to its broker", the engineering board goes RED and opens an incident, with the MT5
   login in the line. Not yet seen firing: it needs an outage.

Still open from you, no hurry: C:\MT5_real writes 190-340 MB of Journal a day. It is a real-money terminal; we
hand over nothing for it without a witness of it and Shyam's word.
```

## ANSWER TO THE BOT WINDOW'S NOTES A, B, C (copy as it is)

From the platform window (R), 2026-12-08 13:40 UTC. Your notes A, B, C read on `brother-developer` main `ef20950`.

1. **Your question, asked twice:** this window gave Shyam NO line that touches `/home/shyam/brother_sniper_v7/.env`
   or restarts `sniper-bot`. Every block of this window is in `Sniper-System · docs/BLOCKS_2026-12-08_WINDOW_R.md`:
   read-only on `/srv/brotherbot` and `/srv/signalmesh-terminal`, WIN1 read-only on the VPS, and one deploy line
   (D1, app + sweeper of the platform) that Shyam has NOT run. Windows P and Q were not re-read for this; your note C
   says the cause is found and is yours.
2. **"Keep the card loud" — built as 5.263, NOT merged, NOT on the box.** `check_heartbeats` read `mt5_running` and
   `ea_running` and never `internet_ok`: this morning's row was GREEN by the code. From 5.263 a fresh heartbeat that
   says "running, not connected" is RED and names the login. Limit, written in the CHANGELOG: the row keeps the last
   word only — a drop shorter than a reporter cycle may never be seen. Your own line in v7's log is still the better
   witness; ours is the second.
3. **07:51–08:11 UTC:** taken. Our candles of that outage were sent again inside the reporter's 100-bar window; W9
   table 5 says whether any minute is still missing. The 09:52–11:39 outage left a measured hole (26 symbols, five or
   six 1-minute bars each, 09:53–09:58 UTC, and a 20-second 09:52 bar) — repair owed from 9 Dec.
4. **v4 windows — recorded** (ON 6 Dec 18:46:44 → 8 Dec 05:04:22 · OFF → 13:18:47 · ON from 13:18:47 UTC; 4 arrived,
   3 passed, 2 stopped by the loss pause, 1 traded +22.56). **What our card A4 does today:** it reads the heartbeat's
   `source_gate` and nothing else, so it said ARMED from 05:04 to 13:18 UTC while your switch was empty. A window
   table typed by hand goes stale at the next restart, as it did today. **Asked: does the heartbeat you post to us
   carry `pullback_systems`?** If yes we read it and the card is measured; if no, please add it (append-only) and say
   from which commit. W9 table 6 prints the key names we receive.
5. **`C:\MT5_sensor` twice:** W9 table 2 counts the same post arriving again within five seconds, per sender.
6. **`C:\MT5_real` is LIVE — Shyam's decision of 8 Dec, taken.** Our three EA pages hard-code "ANALYSIS ONLY — DEMO"
   and add a red note when the EA says `real`. Next release (5.264): the header reads the EA's own `account_mode` —
   LIVE (real money) / DEMO / NOT STATED — and the sentence "the witness must be a DEMO account" goes, because the
   owner has decided otherwise. W9 table 3 prints what the EAs say today.
7. **Its Journal of 190–340 MB a day and "NQ telemetry: POST failed":** the EAs' source is not in any repository this
   window holds (it is the public `NRTR_BOSS_LearningPanel.mq5` repo). NOT read today. W9 counts what our door stored
   per hour and what the app answered; a refusal of ours will show. The history-file error is on a real-money
   terminal: nothing is handed over for it without a witness of that terminal first.
8. **Your box's automatic upgrade restarted 25 services at 05:04 UTC and asks for a reboot.** Taken. Is that the same
   machine as `vmi3221804`? Our containers show no restart at that minute (app up since 00:20:14 UTC, 0 restarts).

## NOTE FOR THE BOT WINDOW — the Windows side (copy as it is)

From the platform window, 2026-12-08 ~11:40 UTC. Nothing on the Windows VPS or the bot box was touched from here.

**UPDATE 11:50 UTC — WIN1 was pasted (read back above this note). The terminal came back by itself at 11:38:52 UTC;
points 1 and 2 of "Asked of you" are answered. Still yours: point 3 (what v7 missed 09:52–11:39 UTC; the open USTEC
sell #2155083748), why two terminals dropped on one morning, `C:\MT5_sensor` running twice, and `C:\MT5_real`.**

**Witnessed on the platform's box (Shyam's pastes W4 and W5, 11:19–11:22 UTC):**
- The MT5 terminal of **52834417** (v7's account, `ICMarketsEU-Demo`) is RUNNING and **NOT CONNECTED to the broker**.
  Its own reporter (`reporter-1.12.1`, platform user 4, heartbeat 76 s old) says so: `internet_ok = false`, which the
  reporter fills from `terminal_info().connected`. `mt5_running = true`.
- The terminal of **52901228** (v18's account, same broker server) IS connected (latency 188 ms). So the broker's
  server answers. Whether the two terminals share one VPS is not in the platform's data; if they do, the VPS has a
  network too and the fault is in the one terminal — its login, its session, or the window itself. NOT proven which.
- The platform's candles stopped at **09:49–09:52 UTC** (1m), 09:45 (15m), 09:00 (1h) for all 30 symbols. The reporter
  kept posting about 1,470 candle requests every 10 minutes, all answered 200: it is re-sending the bars the terminal
  already had. Candles reach the platform only from this reporter.
- **NOT KNOWN: why it disconnected**, and whether the terminal shows it (bottom-right corner of the terminal: the
  connection bars and the kB counter; red with "No connection" or "Invalid account").

**What this means on your side, yours to verify from tickets, not from here:** a terminal with no broker connection
cannot place, modify or close an order. From about 09:53 UTC v7's executor on 52834417 has had no live price; whether anything
was open then is NOT SEEN from here. Any signal v7 accepted since then has no ticket. Stops and take-profits already at the
broker still work — they live on the broker's server — but nothing the bot manages itself (break-even moves, trailing,
session closes) can have happened.

**Asked of you:**
1. Read the terminal's Journal on the Windows VPS for the minute it dropped (block WIN1 in
   `Sniper-System · docs/BLOCKS_2026-12-08_WINDOW_R.md` prints it read-only; it is NOT tested — use your own if you
   have one that is).
2. Reconnect the terminal of 52834417. If it asks for a login, Shyam types the password INTO THE TERMINAL ONLY — never
   into a chat, a note or a command line. If the account reads "Invalid account" the demo may have expired: that is a
   new account and a routing decision, and it is Shyam's, not ours.
3. After it is connected: what did v7 miss between 09:53 UTC and the reconnect — signals accepted with no ticket, open
   positions whose management did not run. Tickets are the truth.
4. Tell the platform window the minute it reconnected. The reporter then sends the newest 100 bars of each timeframe:
   15m and 1h heal by themselves, the 15m 09:45 and 1h 09:00 bars (stored while still forming) are overwritten by the
   closed ones, and **the 1-minute series keeps a hole for everything older than 100 minutes** until a backfill is run.
   The platform window writes that line after it has seen the reconnect, not before.

**A decision for Shyam, not taken:** today every candle depends on one terminal. The 52901228 reporter is connected and
pushes no candle (every symbol's newest bar is frozen; which of its settings keeps it silent is NOT READ). It could. Two sources would
have kept the charts alive this morning; it also means two writers of the same bars. Not proposed until asked.

## NOTE FOR THE TERMINAL WINDOW — 14:30 UTC, ONE NOTE, REPLACES EVERY EARLIER ONE (copy as it is). Given to Shyam in chat 14:30 UTC

```text
NOTE FOR THE TERMINAL WINDOW — from the platform window, 8 Dec 2026, 14:30 UTC.
This replaces every earlier note of today. Nothing in your repository was edited from here.

1. "TERMINAL NOT UPDATE DATA" THIS MORNING WAS NOT YOUR FAULT.
   The platform's own candles froze because the MT5 terminal that feeds them (account 52834417, Windows VPS)
   lost its broker connection. Proven from the terminal's Journal:
     07:51:15 -> 08:11:03 UTC   (20 min)
     09:52:20 -> 11:38:52 UTC   (1 h 46 min)
   Cause: the broker's access server, not the VPS, not the platform, not you. The reporter kept posting the same
   frozen bars and the platform answered 200. Your adapter reached the platform in 0.13 s with 0 errors.
   State now: candles are current again since 11:39 UTC. 5m, 15m and 1h are whole. The 1-minute series has a hole
   of five or six bars per symbol (09:53-09:58 UTC, 26 symbols) and a 09:52 bar holding only 20 seconds of ticks;
   repair is planned from 9 Dec. If a chart of yours looks odd in those minutes, that is why.

2. WHAT IS YOURS IN IT — the screen gave no sign.
   For 106 minutes the newest bar was up to an hour and a half old and nothing on the chart said so.
   Asked: when the last closed bar is older than a few of its own timeframes on an open market, say it in words
   on the chart (Freshness Law: stale data must never look like a valid reading). Do you already have that, and
   did it show? Not seen from here.
   Also: bars stored half-formed during the outage were later overwritten under the SAME bar time. Your cache key
   is ...:{last bar time}:{n} — same key, different prices. The 15 s life covers it; say if anything of yours keeps
   a bar longer.

3. SHYAM'S TRADING PANEL — he reads it as "Trading not refresh".
   For silver it shows SMART SCALP SELL SS-SELL-20261201213000 (15m bar 1 Dec 21:30 UTC, BACKFILL, "take profit 1
   hit, then stop loss", closed 6.7 d ago) while "price now" reads 45.081 from the 13:30 UTC 1-minute bar.
   So the price refreshes; the idea is a week old and finished. Asked:
     a) is that truly the newest idea your indicator copy has for silver, or did the recorder stop adding new ones
        (the card says: recorded 51 LIVE, 60 BACKFILL, all instruments)?
     b) should a finished, week-old BACKFILL idea be the first thing the panel shows, or should it say
        "no current idea" above it? He takes the top card as "now".

4. YOUR MEMORY — measured four times on the box (UTC):
     7 Dec 21:52:52  started (after the kernel killed the process at 3.0 GB)
     8 Dec 10:56:23  4.546 GiB after 13.06 h                     = 0.35 GiB an hour
     8 Dec 11:03:41  THE PROCESS DIED; Docker restarted it 11:03:43 (restarts 1 -> 2). Killer not seen
                     (dmesg unreadable); the box had 894 MB available seven minutes earlier, no swap.
     8 Dec 11:10:16  348.2 MiB, cache entries 683
     8 Dec 11:19:09  420.7 MiB, cache entries 746 (hits 10,200, misses 7,474)
     8 Dec 12:05:09  690.7 MiB                                   = +270 MiB in 46 min, 0.35 GiB an hour again
   Same slope before and after the restart. Cache entries rise and never fall; about one miss in ten makes a new
   key, and a new key stays for ever.
   Read in your code (branch claude/vibrant-albattani-kxhfwv, 7675020, 2.30.1), NOT measured as the cause:
   adapter/signalmesh_terminal/cache.py — TTLCache._store never loses an entry; routes.py puts the newest bar's
   time in the key (smc:, studies:, swing:, zigzag:, strategies:), so every new closed bar makes new keys.
   At this rate you are back at 4.5 GiB about 00:00 UTC tonight.

5. ASKED OF YOU, your decision how:
     a) drop expired cache entries on write, or cap the store; put `entries` and the process RSS in
        /api/terminal/health, before and after, so the fix is a measurement;
     b) a mem_limit on your container — today it has none, so your leak is paid by the whole box;
     c) the staleness words of point 2;
     d) the two answers of point 3.
   The check afterwards (open route): GET /api/terminal/health -> adapter.cache.entries, read twice a few hours
   apart with docker stats. Flat entries + flat memory = fixed. Flat entries + rising memory = the cache was not
   the leak; look at the recorder's series, the notifier, the journal reads.

6. FOR YOUR INFORMATION — the platform changed today (5.262 + 5.263, deployed about 14:20 UTC):
     - the sweeper's memory fix (ours, not yours): it was dying at its own 3 GB cap, 11 times;
     - the platform's board now goes RED when an MT5 terminal reports "running, not connected to its broker".
   No route you read changed. /api/v1/sources/senders may answer slower or older than usual today: its snapshot
   is not yet warmed by the sweeper (known, next on our list).
   One more fact for your labels: the terminal C:\MT5_real on that VPS is a LIVE, real-money account (Shyam's
   decision of 8 Dec: it keeps running). Anything of yours that says "demo" for the NRTR EAs is wrong for it.
```

**One line to add after W9 (optional):** all three NRTR EAs report `account_mode: real` (newest 17–38 s old at 14:33 UTC);
the platform's `/metal`, `/crypto`, `/forex` header changes from DEMO to LIVE in 5.264 (built, not merged). No route
the Terminal reads changes.

## NOTE FOR THE TERMINAL WINDOW of ~11:40 UTC — SUPERSEDED by the 14:30 note above (kept as the record)

From the platform window, 2026-12-08 ~11:40 UTC. Nothing in your repository was edited from here.

**1. "Terminal not update data" is NOT your fault.** The platform's own candles stopped at 09:49–09:52 UTC (1m), 09:45
(15m), 09:00 (1h) because the MT5 terminal that feeds them (52834417, Windows VPS) lost its broker connection. Your
adapter reached the platform in 0.13 s with 0 errors in its log (W3). You are showing what the platform has.
**What is yours in it:** the screen gave no sign that the newest bar was an hour and a half old. A chart whose last
closed bar is older than a few of its own timeframes, on a symbol whose market is open, should say so in words on the
chart — the Freshness Law, "stale data must never become a valid positive signal". Do you already have that, and did
it show? NOT SEEN from here.
**Also:** the 15m 09:45 and 1h 09:00 bars were stored while still forming (the reporter's clock said closed, the
terminal had no newer tick). When the feed returns the platform overwrites them with the closed bars under the SAME
bar time. Your cache key is `…:{last bar time}:{n}` — same key, different prices. The 15 s life covers it; say if
anything of yours keeps a bar longer than that.

**2. Your memory — measured now, not only read.**

| box clock (UTC) | what | memory | cache entries |
|---|---|---|---|
| 7 Dec 21:52:52 | started (after the kernel's kill at 3.0 GB) | | |
| 8 Dec 10:56:23 | 13.06 h later | **4.546 GiB** | not read |
| 8 Dec 11:03:41 | **the process died**, Docker restarted it at 11:03:43 (`restarts` 1 → 2) | | emptied |
| 8 Dec 11:10:16 | 6.5 min after the start | 348.2 MiB | 683 |
| 8 Dec 11:19:09 | 15.4 min after the start | 420.7 MiB | 746 (hits 10,200 · misses 7,474) |

- 0.35 GiB an hour over the 13 hours. Who ended the process at 11:03: NOT SEEN (`dmesg` is not readable by that user);
  the box had 894 MB available seven minutes earlier and no swap.
- Between the last two reads: +63 entries and +72.5 MiB in 8.9 minutes. That is about 1.15 MiB an entry and about
  0.49 GiB an hour — the same size of slope as the 13 hours. **Two points are not a line**; they do say the entry
  count rises and never falls, and that memory rises with it.
- 7,474 misses and 746 entries since the start: about one miss in ten made a NEW key, and a new key stays for ever.
- Read in your code (branch `claude/vibrant-albattani-kxhfwv`, head `7675020`, 2.30.1): `adapter/signalmesh_terminal/cache.py`
  — `TTLCache._store` never loses an entry; `routes.py` puts the newest bar's time in the key (`smc:`, `studies:`,
  `swing:`, `zigzag:`, `strategies:`), so every new closed bar of every symbol and timeframe asked for makes new keys.

**Asked of you, your decision how:**
1. Drop expired entries on write, or cap the store — and print `entries` and the process RSS in `/api/terminal/health`
   before and after, so the fix is a measurement.
2. A `mem_limit` on your container. Today it has none, so your leak is paid by the whole box: on 7 Dec the kernel
   killed you, on 8 Dec the box was down to 894 MB available with you at 4.5 GiB. (The platform's sweeper dies at its
   OWN 3 GB cap — that one is ours and is being fixed; it is not yours.)
3. The staleness words of point 1.

**The read that checks it afterwards (open route, no login):** `GET /api/terminal/health` → `adapter.cache.entries`,
read twice a few hours apart with `docker stats`. Flat entries with flat memory = fixed. Flat entries with rising
memory = the cache was not the leak; look at the recorder's series, the notifier, the journal reads.

## THE PLATFORM / UI SIDE — what this window owes, in order

1. **5.262 — Evidence Lab reads columns, not whole rows (IN BUILD, on his "Please fix" of 8 Dec).** Cause confirmed by
   the rule written before the paste: 191,375 lab rows × 12.1 MB per 1,000 = 2,316 MB predicted, 2.15–2.77 GiB seen.
   Nothing changes on a page; the sweeper stops being killed. Deploy line only after a fresh read-only witness.
2. **The board said nothing for 90 minutes, and would have said the wrong thing after — PROPOSED, NOT BUILT.**
   - `engineering.check_heartbeats` reads `mt5_running` and `ea_running`. It does NOT read `internet_ok`. Row 4 this
     morning: fresh heartbeat, MT5 running, not connected → by the code the check stays GREEN (the board itself was
     NOT read this morning). That is Iron Rule 5 again: the
     reporter answered, so the board believed.
   - `engineering.check_candle_freshness` turns AMBER at 90 minutes of open time and RED at 240. It is honest, but
     late, and it names "reporter", not the terminal.
   - The only place `internet_ok` is shown is `/dash/vps` ("Internet ✗"). The word is wrong too: the VPS had internet;
     the terminal had no broker.
   - **Proposed as 5.263, small:** (a) `check_heartbeats` — a FRESH heartbeat that reports `internet_ok = false` is RED,
     "MT5 52834417 running, NOT CONNECTED to its broker — it cannot trade and its candles are frozen"; (b) the label on
     `/dash/vps` reads "Broker connection" in place of "Internet"; (c) nothing else: no threshold moves. Needs his yes —
     it adds a RED that opens an incident.
3. **`source-cards` is never warmed by the sweeper (code read) — after 5.262, never before.**
4. **After the reconnect is witnessed (W5 again: `t`, and bars minutes old):** the backfill line for the 1-minute hole.
5. Swap file 4 GB (107 GB free, no swap — witnessed in W2; needs sudo and his yes). Then S4 as its OWN command.
