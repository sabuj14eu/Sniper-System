# Blocks of the radar window, 17 Dec 2026

Each block is word for word what Shyam was given. R1, R2, R3 and W1 are READ-ONLY; U1 and W2 write. R1 and R2 were run here first against
stand-in commands and files (no file changed; addresses and tokens hidden). W1 was parsed and run under PowerShell
7.4.6 on Linux with stand-ins for the task and the event log; it has NOT run on Windows PowerShell 5.1 before his
paste. Block S0 is in `docs/START_HERE.md`. What each paste showed is in the first entry of `docs/OPEN_ITEMS.md`.

## BLOCK R1 — Linux box. READ-ONLY (pasted back 17:42:14 UTC)

```
cd /srv/brotherbot && echo "== R1: the lines of S0 that were not green, read closer (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)" ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=120000" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; M() { sed -E 's#bot[0-9]+:[A-Za-z0-9_-]+#bot<hidden>#g; s#://[^@/ ]+@#://<hidden>@#g; s#((key|token|secret|password|signature)=)[^& "]+#\1<hidden>#gI' ; } ; echo "-- 1 the app's Tracebacks of the last 24 hours: when, where in our code, what --" ; docker compose logs --since 24h -t --no-log-prefix app 2>&1 < /dev/null | awk '{t=substr($0,1,19); l=substr($0,index($0," ")+1)} l ~ /^Traceback/ {n=80; print "at " t " UTC"; next} n>0 {n--; if (l ~ /^  File "/) {if (l !~ /site-packages|\/usr\/l/) print substr(l,1,170)} else if (l ~ /^[A-Za-z_][A-Za-z0-9_.]*(: |$)/ && l !~ /^(INFO|WARNING|DEBUG)/) {print "  = " substr(l,1,220); n=0}}' | M | tail -n 70 ; echo "-- 2 the trade-link repair: THE PLAN ONLY, nothing is changed --" ; docker compose exec -T app python -m scripts.repair_trade_links < /dev/null 2>&1 | cut -c1-420 | head -n 30 ; echo "-- 3 the crypto hunter's container --" ; c="$(docker compose ps -q cryptohunter < /dev/null 2>/dev/null)" ; a="$(docker compose ps -q app < /dev/null 2>/dev/null)" ; echo "created $(docker inspect -f '{{.Created}}' "$c" 2>&1 | cut -c1-19)  started $(docker inspect -f '{{.State.StartedAt}}' "$c" 2>&1 | cut -c1-19)  health $(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}no check{{end}}' "$c" 2>&1 | cut -c1-30)" ; echo "its image $(docker inspect -f '{{.Image}}' "$c" 2>&1 | cut -c8-19)  the app's image $(docker inspect -f '{{.Image}}' "$a" 2>&1 | cut -c8-19)  code inside $(docker compose exec -T cryptohunter python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | tail -n 1 | cut -c1-60)" ; echo "switches inside: enabled=$(docker compose exec -T cryptohunter printenv BB_CRYPTOHUNTER_ENABLED < /dev/null 2>&1 | cut -c1-12) provider=$(docker compose exec -T cryptohunter printenv BB_CRYPTOHUNTER_PROVIDER < /dev/null 2>&1 | cut -c1-12)   in .env now: $(grep -E '^BB_CRYPTOHUNTER_(ENABLED|PROVIDER)=' .env 2>&1 | cut -c1-48 | tr '\n' ' ')" ; echo "its heartbeats, last 24 hours (job · status · runs · newest):" ; h="$(P -Atc "select job || ' · ' || status || ' · ' || count(*) || ' · ' || to_char(max(started_at) at time zone 'UTC','MM-DD HH24:MI') || ' UTC' from ch_heartbeats where started_at > now() - interval '24 hours' group by job, status order by job, status" 2>&1 | cut -c1-160)" ; echo "${h:-NO heartbeat row in 24 hours}" ; echo "its last log lines:" ; docker compose logs --tail 5 --no-log-prefix cryptohunter 2>&1 < /dev/null | M | cut -c1-180 ; echo "-- 4 the off-server backup pull of last night --" ; if [ -r backups/nightly/offsite_door.log ] ; then echo "the door's last calls (address hidden):" ; tail -n 8 backups/nightly/offsite_door.log | awk '{$2="<address>"; print}' | cut -c1-170 ; else echo "NOT READABLE: backups/nightly/offsite_door.log" ; fi ; j="$(journalctl -u ssh -S '2026-12-16 23:00:00 UTC' -U '2026-12-17 00:00:00 UTC' --no-pager 2>&1)" ; echo "ssh on 16 Dec 23:00 to 24:00 UTC: journal lines $(printf '%s\n' "$j" | grep -c .)   key logins of shyam $(printf '%s\n' "$j" | grep -c 'Accepted publickey for shyam')   refused for shyam $(printf '%s\n' "$j" | grep -cE '(Failed|closed|denied|not allowed).*shyam')" ; echo "== R1 done =="
```

## BLOCK R2 — Linux box. READ-ONLY (pasted back after R1)

```
cd /srv/brotherbot && echo "== R2: the Tracebacks of 15:17 UTC read to their end, and the backup door's own record (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)   time zone of this box: $(timedatectl show -p Timezone --value 2>&1 | cut -c1-40)" ; M() { sed -E 's#\?[^ "]*#?<query hidden>#g; s#[0-9]{1,3}(\.[0-9]{1,3}){3}(:[0-9]+)?#<address>#g; s#bot[0-9]+:[A-Za-z0-9_-]+#bot<hidden>#g; s#://[^@/ ]+@#://<hidden>@#g; s#((key|token|secret|password|signature)=)[^& "]+#\1<hidden>#gI' ; } ; echo "-- 1 app log 15:16 to 15:19 UTC: our own frames below main.py, every error line, every 5xx answer --" ; docker compose logs --since 24h -t --no-log-prefix app 2>&1 < /dev/null | awk '{t=substr($0,1,19); l=substr($0,index($0," ")+1)} t < "2026-12-17T15:16:00" || t > "2026-12-17T15:19:00" {next} {s=l; sub(/^ *[|] /,"",s)} s ~ /Traceback/ {print "at " t " UTC  " substr(s,1,60); next} s ~ /^ *File "\/srv\/brotherbot/ {if (s !~ /app\/main.py/) print substr(s,1,170); next} s ~ /^[A-Za-z_][A-Za-z0-9_.]*(: |$)/ && s !~ /^(INFO|DEBUG)/ {print "  = " substr(s,1,240); next} l ~ /" 5[0-9][0-9]( |$)/ || l ~ / (WARNING|ERROR|CRITICAL) / {print "  > " substr(l,1,200)}' | M | tail -n 80 ; echo "-- 2 the backup door: every copy it ever finished, and every call since last night's backup --" ; d=backups/nightly/offsite_door.log ; if [ -r "$d" ] ; then echo "copies finished (get lines): $(grep -c ' get: ' "$d")" ; grep ' get: ' "$d" | tail -n 4 | awk '{$2="<address>"; print}' | cut -c1-170 ; echo "calls since 16 Dec 22:00 UTC:" ; awk 'substr($1,2,13) >= "2026-12-16T22" {$2="<address>"; print}' "$d" | tail -n 12 | cut -c1-170 ; else echo "NOT READABLE: $d" ; fi ; echo "a door still running now: $(pgrep -fc 'offsite_door.py' 2>/dev/null)   unfinished files here: $(ls backups/nightly 2>/dev/null | grep -c partial)" ; echo "== R2 done =="
```

## BLOCK W1 — Windows box, Administrator PowerShell. READ-ONLY (pasted back 18:04:02 UTC; it ran on 5.1 without an error)

```
"== W1: last night's off-server backup pull, as this box recorded it (READ-ONLY) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $b='C:\SignalMeshBackups'; $log=Join-Path $b 'offsite.log'; $name='SignalMesh off-server backup pull'; '-- 1 the task --'; $tk=Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue; if(-not $tk){ '   NO TASK named '+$name } else { $inf=Get-ScheduledTaskInfo -TaskName $name; '   state '+$tk.State+'   last run '+$inf.LastRunTime.ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC   result code '+$inf.LastTaskResult+' (0 means it ended without error)   next run '+$inf.NextRunTime.ToUniversalTime().ToString('yyyy-MM-dd HH:mm')+' UTC   missed runs '+$inf.NumberOfMissedRuns }; '-- 2 the last lines of offsite.log (addresses hidden) --'; if(Test-Path $log){ $all=@(Get-Content $log); '   lines: '+$all.Count; foreach($l in ($all | Select-Object -Last 14)){ $s=(''+$l) -replace '\d{1,3}(\.\d{1,3}){3}','<address>'; '   | '+$s.Substring(0,[Math]::Min(300,$s.Length)) } } else { '   NOT THERE: '+$log }; '-- 3 the files held here (name, bytes, written UTC) --'; foreach($f in (Get-ChildItem -Path $b -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '\.dump|\.partial|\.json$|\.txt$|\.log$' } | Sort-Object LastWriteTimeUtc)){ '   '+$f.Name+'   '+$f.Length+'   '+$f.LastWriteTimeUtc.ToString('yyyy-MM-dd HH:mm:ss') }; '-- 4 room and leftovers --'; $d=(Get-Item $b -ErrorAction SilentlyContinue).PSDrive; if($d){ '   free on '+$d.Name+': '+[math]::Floor($d.Free/1GB)+' GB   ssh.exe running now: '+@(Get-Process ssh -ErrorAction SilentlyContinue).Count } else { '   NOT THERE: '+$b }; '-- 5 what the Task Scheduler recorded for this task in the last 30 hours --'; try{ $ev=@(Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-TaskScheduler/Operational'; StartTime=(Get-Date).AddHours(-30)} -ErrorAction Stop | Where-Object { $_.Message -like ('*'+$name+'*') } | Sort-Object TimeCreated | Select-Object -Last 12); foreach($e in $ev){ $m=((''+$e.Message) -replace '\s+',' '); '   '+$e.TimeCreated.ToUniversalTime().ToString('MM-dd HH:mm:ss')+' UTC  id '+$e.Id+'  '+$m.Substring(0,[Math]::Min(170,$m.Length)) }; if($ev.Count -eq 0){ '   no event names the task (its history may be switched off)' } }catch{ '   NOT READABLE: '+$_.Exception.Message }; '== W1 done ==';
```

## BLOCK U1 — Linux box (pasted back about 18:37 UTC: `== U1 done ==`). WRITES: updates to 5.289, restarts app and sweeper, recreates cryptohunter, corrects three trade links

```
cd /srv/brotherbot && echo "== U1: update the box to 5.289 (RESTARTS app and sweeper, RECREATES cryptohunter), then correct the three trade links ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running $v   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.288" ] || [ "$v" = "5.289" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.289"' app/version.py && grep -q 'function Ask-Door' scripts/offsite_pull.ps1 && docker compose build --no-cache app && docker compose build sweeper cryptohunter && docker compose up -d app sweeper cryptohunter && sleep 90 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  cryptohunter $(docker compose exec -T cryptohunter python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the three trade links: plan bc5b7d4e69, refused if a row changed since it was read --" ; docker compose exec -T app python -m scripts.repair_trade_links --apply bc5b7d4e69 --actor shyam < /dev/null 2>&1 | cut -c1-300 | head -n 14 ; echo "-- 3 the radar's first reading --" ; docker compose exec -T app python -c $'from collections import Counter\nfrom app.database import SessionLocal\nfrom app.services import early_move as E\ndb = SessionLocal()\ntry:\n    v = E.view(db)\n    print("radar", v.get("radar_state"), " as of", v.get("as_of"), " age s", v.get("snap_age_s"), " measured", v.get("measured"), " unknown", len(v.get("unknown") or []), " attention", len(v.get("attention") or []), " telegram today", v.get("alerts_today"))\n    print("states:", dict(Counter(a.get("state") for a in v.get("assets") or [])))\n    print("attention:", ", ".join(str(x) for x in (v.get("attention") or [])[:12]) or "none")\nfinally:\n    db.close()' < /dev/null 2>&1 | cut -c1-300 | tail -n 6 ; echo "-- 4 the crypto hunter's first lines after the recreate --" ; docker compose logs --since 3m --no-log-prefix cryptohunter 2>&1 < /dev/null | tail -n 3 | cut -c1-170 ; echo "Traceback lines since the restart: app $(docker compose logs --since 3m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 3m sweeper 2>&1 < /dev/null | grep -acF Traceback)  cryptohunter $(docker compose logs --since 3m cryptohunter 2>&1 < /dev/null | grep -acF Traceback)" ; echo "== U1 done ==" ; } || echo "== U1 STOPPED: a check or a step above failed; nothing after it ran =="
```

## BLOCK R3 — Linux box. READ-ONLY (pasted back 18:45:26 UTC)

```
cd /srv/brotherbot && echo "== R3: the radar after the update, the watchers, and the Terminal's live state (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)  app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-40)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-40)" ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=120000" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "-- 1 the radar as the sweeper stored it --" ; P -Atc "select value from system_settings where key = 'snapshot:early-move'" 2>&1 | /usr/bin/python3 -c $'import json,sys,time,collections\nt=sys.stdin.read().strip()\nif not t:\n    print("NO ROW snapshot:early-move: the sweeper has not stored a radar yet"); raise SystemExit(0)\ntry:\n    d=json.loads(t)\nexcept Exception as e:\n    print("NOT READABLE:", type(e).__name__, t[:160]); raise SystemExit(0)\nv=d.get("value") or {}\nprint("stored", int(time.time()-float(d.get("at") or 0)), "s ago by version", d.get("version"), " as of", v.get("as_of"), " measured", v.get("measured"), " unknown", len(v.get("unknown") or []), " attention", len(v.get("attention") or []))\nprint("states:", dict(collections.Counter(a.get("state") for a in v.get("assets") or [])))\nprint("attention:", ", ".join(map(str,(v.get("attention") or [])[:12])) or "none")\nprint("unknown, first 8:", "; ".join(str(u.get("symbol"))+" ("+str(u.get("reason"))[:60]+")" for u in (v.get("unknown") or [])[:8]) or "none")' 2>&1 | cut -c1-400 ; P -Atc "select value from system_settings where key = 'early_move:memory'" 2>&1 | /usr/bin/python3 -c $'import json,sys\nt=sys.stdin.read().strip()\nif not t:\n    print("NO ROW early_move:memory: no pass has been reconciled yet"); raise SystemExit(0)\ntry:\n    m=json.loads(t)\nexcept Exception as e:\n    print("NOT READABLE:", type(e).__name__, t[:160]); raise SystemExit(0)\nprint("memory: assets", len(m.get("symbols") or {}), " changes kept", len(m.get("feed") or []), " telegram sent today", m.get("sent_today"), " last pass", m.get("last_as_of"))' 2>&1 | cut -c1-300 ; echo "the three doors without a login (302 302 401 = there and guarded, 404 = not there): $(docker compose exec -T app python -c $'import urllib.request,urllib.error\nclass N(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self,*a,**k):\n        return None\no=urllib.request.build_opener(N)\nout=[]\nfor p in ("/early-move","/early-move.json","/api/v1/market/early-move"):\n    try:\n        c=o.open("http://127.0.0.1:8000"+p,timeout=15).status\n    except urllib.error.HTTPError as e:\n        c=e.code\n    except Exception as e:\n        c=type(e).__name__\n    out.append(str(c))\nprint(" ".join(out))' < /dev/null 2>&1 | tail -n 1 | cut -c1-80)" ; echo "sweeper lines that name the radar, since the restart:" ; docker compose logs --since 60m --no-log-prefix sweeper 2>&1 < /dev/null | grep -ai 'early.move\|asset radar' | tail -n 5 | cut -c1-220 ; echo "sweeps since the restart: $(docker compose logs --since 60m --no-log-prefix sweeper 2>&1 < /dev/null | grep -ac 'SWEEP MEMORY')   newest: $(docker compose logs --since 60m --no-log-prefix sweeper 2>&1 < /dev/null | grep -a 'SWEEP MEMORY' | tail -n 1 | cut -c1-200)" ; echo "Traceback lines since the restart: app $(docker compose logs --since 60m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 60m sweeper 2>&1 < /dev/null | grep -acF Traceback)  cryptohunter $(docker compose logs --since 60m cryptohunter 2>&1 < /dev/null | grep -acF Traceback)" ; echo "-- 2 the watchers that are not GREEN --" ; w="$(P -Atc "select name || ' · ' || status || ' · ' || coalesce(to_char(last_run_at at time zone 'UTC','MM-DD HH24:MI'),'never') || ' UTC · ' || left(coalesce(detail,''), 130) from engineering_checks where status <> 'GREEN' order by status, name" 2>&1 | cut -c1-230)" ; echo "${w:-no row that is not GREEN}" ; echo "watcher rows: $(P -Atc "select count(*) || '   GREEN ' || count(*) filter (where status='GREEN') || '   newest run ' || coalesce(to_char(max(last_run_at) at time zone 'UTC','MM-DD HH24:MI'),'none') || ' UTC' from engineering_checks" 2>&1 | cut -c1-160)" ; echo "-- 3 the Terminal on this box --" ; if [ -d /srv/signalmesh-terminal/.git ] ; then ( cd /srv/signalmesh-terminal && echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)  changed files $(GIT_OPTIONAL_LOCKS=0 git status --porcelain 2>/dev/null | wc -l)  VERSION file $(tr -d ' \n' < VERSION 2>/dev/null)" ) ; else echo "NOT THERE: /srv/signalmesh-terminal" ; fi ; echo "running terminal: $(curl -s --max-time 5 http://127.0.0.1:8090/api/terminal/health 2>/dev/null | /usr/bin/python3 -c 'import json,sys; b=json.load(sys.stdin)["build"]; print(b.get("version",""), (b.get("commit") or "")[:7])' 2>&1 | tail -n 1 | cut -c1-80)" ; echo "== R3 done =="
```

## BLOCK W2 — Windows box, Administrator PowerShell. CHANGES `offsite_pull.ps1` (old file kept), runs the task once (pasted back 18:52:49 UTC; ended 19:05:42 UTC)

Tried here under PowerShell 7.4.6 with stand-ins, seven cases; on the box PowerShell 5.1.26100 ran it without an error.

```
"== W2: fetch the corrected backup pull script, check it, put it in place, run the task once (CHANGES offsite_pull.ps1; the old file is kept) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $b='C:\SignalMeshBackups'; $scr=Join-Path $b 'offsite_pull.ps1'; $new=$scr+'.new'; $log=Join-Path $b 'offsite.log'; $name='SignalMesh off-server backup pull'; $old='e66599ae2e1de03e2fdff1c902a28f315ba905dafb96160eddd154dc1ab1331f'; $want='284cf6db868511071148a432ed6812252f44191e51e0d2c074762c31a3f47c43'; $stop=''; $tk=Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue; $have='NOT THERE'; if(Test-Path $scr){ $have=(Get-FileHash $scr -Algorithm SHA256).Hash.ToLower() }; if(-not $tk){ $stop='the task '+$name+' is not on this box' } elseif((''+$tk.State) -eq 'Running'){ $stop='the task is RUNNING now; wait, then paste this again' } elseif(($have -ne $old) -and ($have -ne $want)){ $stop='offsite_pull.ps1 on this box is neither the old nor the new file (sha256 '+$have+')' }; if((-not $stop) -and ($have -ne $want)){ Remove-Item $new -ErrorAction SilentlyContinue; try{ Invoke-WebRequest 'https://app.signalmesh.dev/downloads/offsite-pull.ps1' -OutFile $new -UseBasicParsing -ErrorAction Stop }catch{ $stop='the download failed ('+$_.Exception.Message+')' }; if(-not $stop){ $got=(Get-FileHash $new -Algorithm SHA256).Hash.ToLower(); if($got -ne $want){ $stop='the fetched file has sha256 '+$got+', not the expected one (is the Linux box on 5.289?)' } }; if(-not $stop){ $tok=$null; $errs=$null; [void][System.Management.Automation.Language.Parser]::ParseFile($new,[ref]$tok,[ref]$errs); if(@($errs).Count -gt 0){ $stop='PowerShell '+$PSVersionTable.PSVersion+' cannot read the new file: '+@($errs)[0].Message } }; if($stop){ Remove-Item $new -ErrorAction SilentlyContinue } else { Copy-Item -Force $scr (Join-Path $b 'offsite_pull_before_W2.ps1'); Move-Item -Force $new $scr; '-- 1 offsite_pull.ps1 replaced; PowerShell '+$PSVersionTable.PSVersion+' read the new file without an error; the old file is kept as offsite_pull_before_W2.ps1 --' } } elseif(-not $stop){ '-- 1 offsite_pull.ps1 is already the new file: not fetched again --' }; if($stop){ 'STOPPED: '+$stop+'. NOTHING CHANGED and the task was not started.' } else { '-- 2 one run of the task now (it copies the newest backup: up to 15 minutes, please wait) --'; $t0=(Get-Date).AddSeconds(-2); $n0=@(Get-Content $log -ErrorAction SilentlyContinue).Count; Start-ScheduledTask -TaskName $name; $inf=$null; foreach($i in 1..300){ Start-Sleep -Seconds 3; $inf=Get-ScheduledTaskInfo -TaskName $name; if(($inf.LastRunTime -gt $t0) -and ((''+(Get-ScheduledTask -TaskName $name).State) -ne 'Running')){ break } }; '   state now '+(Get-ScheduledTask -TaskName $name).State+'   last run '+$inf.LastRunTime.ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC   result code '+$inf.LastTaskResult+' (0 means it ended without error)'; $fresh=@(Get-Content $log -ErrorAction SilentlyContinue | Select-Object -Skip $n0); '   new lines in offsite.log: '+$fresh.Count; foreach($l in $fresh){ $s=(''+$l) -replace '\d{1,3}(\.\d{1,3}){3}','<address>'; '   | '+$s.Substring(0,[Math]::Min(300,$s.Length)) }; '-- 3 the backups held here (name, bytes, written UTC) --'; foreach($f in (Get-ChildItem -Path $b -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '\.dump|\.partial|OFFSITE\.json' } | Sort-Object LastWriteTimeUtc)){ '   '+$f.Name+'   '+$f.Length+'   '+$f.LastWriteTimeUtc.ToString('yyyy-MM-dd HH:mm:ss') } }; '== W2 done ==';
```

## BLOCK U2 — Linux box (pasted back about 20:45 UTC: `== U2 done ==`). WRITES: updates to 5.290, restarts app and sweeper

Given WITHOUT an S0 before it, on his word "merge both and give command · using credit": the block reads the
branch, the running version and the head itself and stops before the pull if they differ. Tried here against
stand-in commands (good path, wrong branch, older running version, a failing build).

```bash
cd /srv/brotherbot && echo "== U2: update the box to 5.290 (RESTARTS app and sweeper; nothing else) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running $v   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.289" ] || [ "$v" = "5.290" ] ; } && git pull --ff-only && git merge-base --is-ancestor f1943cd HEAD && grep -q 'VERSION = "5.290"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 180 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the radar after the restart (early stages must come before MOVING) --" ; docker compose exec -T app python -c $'from collections import Counter\nfrom app.database import SessionLocal\nfrom app.services import early_move as E\ndb = SessionLocal()\ntry:\n    s = E.strip(db)\n    rows = s.get("attention") or []\n    print("radar", s.get("radar_state"), " as of", s.get("as_of"), " age s", s.get("snap_age_s"), " measured", s.get("measured"), " not measured", s.get("unknown"), " watching", s.get("watching"), " changes kept", len(s.get("feed") or []))\n    print("states:", dict(Counter(r.get("state") for r in rows)))\n    print("order:", ", ".join(str(r.get("symbol")) + " " + str(r.get("state")) for r in rows[:14]) or "none")\nfinally:\n    db.close()' < /dev/null 2>&1 | cut -c1-400 | tail -n 6 ; echo "Traceback lines since the restart: app $(docker compose logs --since 4m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 4m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "== U2 done ==" ; } || echo "== U2 STOPPED: a check or a step above failed; nothing after it ran =="
```

## BLOCK U3 — Linux box (pasted back 19 Dec 2026 between 23:16 and 23:43 UTC: `== U3 done ==`, app 5.291, head `991cd13`). WRITES: updates to 5.291, restarts `app` only

Given WITHOUT an S0 before it (the box was last witnessed on 17 Dec), on his word "so can merge if done all work":
the block reads the branch and the running version itself and stops before the pull if they differ. Tried here
against stand-in commands (good path, wrong branch, box on 5.289, a failing build). Its part 2 prints the
Server status panel as the app builds it: read True, 8 live, 5 no signal, 0 bad of 13.

```bash
cd /srv/brotherbot && echo "== U3: update the box to 5.291 (RESTARTS app only; nothing else) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running $v   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.290" ] || [ "$v" = "5.291" ] ; } && git pull --ff-only && git merge-base --is-ancestor 991cd13 HEAD && grep -q 'VERSION = "5.291"' app/version.py && docker compose build --no-cache app && docker compose up -d app && sleep 90 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the Server status panel as the app builds it now --" ; docker compose exec -T app python -c $'from app.database import SessionLocal\nfrom app.routers.admin import _services_panel\ndb = SessionLocal()\ntry:\n    p = _services_panel(db)\n    print("panel read", p["read"], " live signal", p["up"], " no signal / quiet / record", p["no_signal"], " down / stale / never", p["bad"], " of", p["total"], str(p["why"])[:120])\n    for r in p["rows"]:\n        print("  ", str(r["kind"]).ljust(9), str(r["status"])[:16].ljust(16), str(r["name"])[:60])\nfinally:\n    db.close()' < /dev/null 2>&1 | cut -c1-200 | tail -n 22 ; echo "Traceback lines since the restart: app $(docker compose logs --since 3m app 2>&1 < /dev/null | grep -acF Traceback)" ; echo "== U3 done ==" ; } || echo "== U3 STOPPED: a check or a step above failed; nothing after it ran =="
```

## BLOCK T12 — the TERMINAL's box, READ-ONLY (given 22 Dec 2026 about 19:25 UTC; pasted back: NOT YET). Filed here until the Terminal's next commit

His words: "i did not get any massage Strategy 7". It prints the terminal side of the six acceptance FAIL lines of the
2.41.1 update, Strategy 7's journal rows with their origin and lag (only a LIVE call seen within one bar of its close is
sent to Telegram, and on a 1m bar that is 60 seconds), what the study says for the last two sessions, and the notifier's
counts since the restart. With the container's own key, never printed. Tried here against a stand-in terminal.

```bash
cd /srv/signalmesh-terminal && echo "== T12: the 6 FAIL lines in full, and Strategy 7 on 21 and 22 Dec (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "-- 1 the terminal side of the 6 FAIL lines --" ; grep -aE '^ *FAIL' update-2.41.1.log 2>/dev/null | sed -E "s/^ *FAIL ([A-Z0-9]+) .*computed ([0-9a-z ]+) ago.*terminal=/\\1 engine \\2 | terminal=/" | cut -c1-150 | head -n 6 ; docker compose exec -T terminal python -c $'import json,os,urllib.request\nk=os.environ.get("SMT_SIGNALMESH_API_KEY") or ""\nif not k:\n    print("NO KEY in the container (SMT_SIGNALMESH_API_KEY is empty): not asked"); raise SystemExit(0)\ndef ask(path):\n    return json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8090"+path,headers={"X-Terminal-Key":k}),timeout=120))\nprint("-- 2 Strategy 7 in the journal (LIVE = recorded on its own bar; only a LIVE call seen within one bar of its close is sent) --")\ntry:\n    rows=ask("/api/terminal/journal?module=sweep-ifvg&limit=200").get("rows") or []\n    print("rows:",len(rows)," LIVE:",sum(1 for r in rows if r.get("origin")=="LIVE")," BACKFILL:",sum(1 for r in rows if r.get("origin")=="BACKFILL"))\n    for r in rows[:10]:\n        print("  bar",str(r.get("made_bar_close_utc"))[:19],r.get("symbol"),r.get("timeframe"),r.get("direction"),r.get("origin"),"lag",r.get("lag_bars"),"recorded",str(r.get("recorded_at"))[:19],"|",str(r.get("result"))[:40])\nexcept Exception as e:\n    print("journal: NO ANSWER",type(e).__name__,str(e)[:120])\nprint("-- 3 what the study says for the last two sessions --")\nfor sym in ("US100","US30","US500"):\n    for tf in ("1m","5m"):\n        try:\n            s=(ask("/api/terminal/studies?symbol=%s&tf=%s"%(sym,tf)).get("strategies") or {}).get("sweep-ifvg")\n        except Exception as e:\n            print(sym,tf,"NO ANSWER",type(e).__name__,str(e)[:100]); continue\n        if not s:\n            print(sym,tf,"NOT IN THE ANSWER"); continue\n        days=(s.get("days") or [])[-2:]\n        print(sym,tf,"state",s.get("state"),"plans",len(s.get("plans") or []),"" if days else "| "+str(s.get("note") or "")[:120])\n        for d in days:\n            print("    ",d.get("day"),str(d.get("result"))[:150])\nprint("-- 4 Telegram since the terminal restarted (counts start at 0 on every restart) --")\ntry:\n    t=ask("/api/terminal/system").get("telegram") or {}\n    print("state",t.get("state"),"worker",t.get("worker"),"sends sweep-ifvg:","sweep-ifvg" in (t.get("journal_modules") or []),"counts",json.dumps(t.get("counts")))\n    for n in [n for n in (t.get("recent") or []) if n.get("sender") in ("sweep-ifvg","us-index-open")][:5]:\n        print("  ",str(n.get("at"))[:19],n.get("sender"),n.get("symbol"),n.get("tf"),n.get("state"),str(n.get("detail"))[:90])\nexcept Exception as e:\n    print("system: NO ANSWER",type(e).__name__,str(e)[:120])' < /dev/null 2>&1 | cut -c1-210 | tail -n 46 ; echo "== T12 done =="
```

The Terminal's blocks T1 to T11 (17 to 22 Dec) are in `DESKTOPINTERFACE`, `docs/BLOCKS_2026-12-17_RADAR.md`.

## BLOCK U4 — WRITES (given 22 Dec 2026 about 20:50 UTC; pasted back about 21:05 UTC: app 5.292, sweeper 5.292, head `ff3d491`, `== U4 done ==`; its line "each must be written by the running version" is WRONG for on-demand rows — OPEN_ITEMS 22 Dec 21:55): updates the box to 5.292 and restarts app AND sweeper together

It reads the branch and the running version itself and stops if the branch is not `claude/quirky-davinci-8wvfxd` or the app is neither
5.291 nor 5.292; after the pull it must contain `af88ad3` (the last code commit of 5.292). The box was last witnessed on 19 Dec (U3);
this block is the witness of today. It prints app and sweeper versions before and after, the containers, the radar's counts (with
"market closed") and WHO WROTE each snapshot row — after it, every row must say 5.292. Tried here against stand-ins: good path,
wrong branch, a box on 5.290, a failing build. Run it BEFORE the Terminal's T13.

```bash
cd /srv/brotherbot && echo "== U4: update the box to 5.292 (RESTARTS app AND sweeper together; nothing else) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.291" ] || [ "$v" = "5.292" ] ; } && git pull --ff-only && git merge-base --is-ancestor af88ad3 HEAD && grep -q 'VERSION = "5.292"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the radar and who wrote each snapshot --" ; docker compose exec -T app python -c $'import json,time\nfrom app.database import SessionLocal\nfrom app.models.platform import SystemSetting\nfrom app.services import early_move as E\ndb = SessionLocal()\ntry:\n    s = E.strip(db)\n    print("radar", s.get("radar_state"), " watching", s.get("watching"), " measured", s.get("measured"), " market closed", s.get("closed"), " not measured", (s.get("unknown") or 0) - (s.get("closed") or 0))\n    print("snapshot rows (each must be written by the running version; lane cells under about 700 s once the sweeper has swept):")\n    for r in db.query(SystemSetting).filter(SystemSetting.key.like("snapshot:%")).order_by(SystemSetting.key).all():\n        try:\n            d = json.loads(r.value)\n            print("  ", str(r.key).ljust(30), "written by", d.get("version"), "·", int(time.time() - float(d["at"])), "s old")\n        except Exception as e:\n            print("  ", r.key, "NOT READABLE", type(e).__name__)\nfinally:\n    db.close()' < /dev/null 2>&1 | cut -c1-200 | tail -n 16 ; echo "Traceback lines since the restart: app $(docker compose logs --since 5m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 5m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "== U4 done ==" ; } || echo "== U4 STOPPED: a check or a step above failed; nothing after it ran =="
```

## BLOCK U5 — WRITES (filed 22 Dec 2026 22:35 UTC; given 22 Dec about 23:05 UTC after his word "if all ok then Merge" and his A1 paste of 22:44 UTC: head `ff3d491`, app 5.292, sweeper 5.292; pasted back about 23:14 UTC: app 5.293, sweeper 5.293, head `d8378bf`, guard GREEN, `== U5 done ==`)

Updates the box from 5.292 to 5.293. It RESTARTS `app` AND `sweeper` together and nothing else. It reads the branch,
the running version and the head itself and stops when one is not what it expects. Tried on stand-ins: the good
path, a wrong branch, a box on 5.291, a build that fails. Its "guard row exists" line was not exercised there.
No schema change, so no ALTER. The way back is in `docs/ACCEPTANCE_5293.md`, section 8.

```bash
cd /srv/brotherbot && echo "== U5: update the box to 5.293 (RESTARTS app AND sweeper together; nothing else) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.292" ] || [ "$v" = "5.293" ] ; } && git pull --ff-only && git merge-base --is-ancestor 7993ecdb9ea7c27ab86e8ec7e9becc8738f55451 HEAD && grep -q 'VERSION = "5.293"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the radar, the new guard, and who wrote each snapshot --" ; docker compose exec -T app python -c $'import json,time\nfrom app.database import SessionLocal\nfrom app.models.platform import EngineeringCheck, SystemSetting\nfrom app.services import early_move as E\nfrom app.services.sweeper import process_status\ndb = SessionLocal()\ntry:\n    s = E.strip(db)\n    print("radar", s.get("radar_state"), " watching", s.get("watching"), " measured", s.get("measured"), " market closed", s.get("closed"), " not measured", (s.get("unknown") or 0) - (s.get("closed") or 0))\n    print("sweeper line on Server status:", " | ".join(str(x) for x in process_status(db))[:330])\n    r = db.query(EngineeringCheck).filter_by(name="snapshot_writers").first()\n    print("guard snapshot_writers:", "NO ROW YET (the sweeper writes it on its first sweep)" if r is None else str(r.status) + " | ran " + str(r.last_run_at)[:19] + " | " + str(r.detail or "")[:420])\n    print("snapshot rows (source-cards, lane-cells and the other sweeper rows turn to the new version within about 10 minutes; instruments, data-health, plan-compare keep an older version: normal):")\n    for r in db.query(SystemSetting).filter(SystemSetting.key.like("snapshot:%")).order_by(SystemSetting.key).all():\n        try:\n            d = json.loads(r.value)\n            print("  ", str(r.key).ljust(30), "written by", d.get("version"), "·", int(time.time() - float(d["at"])), "s old")\n        except Exception as e:\n            print("  ", r.key, "NOT READABLE", type(e).__name__)\nfinally:\n    db.close()' < /dev/null 2>&1 | cut -c1-460 | tail -n 20 ; echo "Traceback lines since the restart: app $(docker compose logs --since 5m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 5m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "== U5 done ==" ; } || echo "== U5 STOPPED: a check or a step above failed; nothing after it ran =="
```

## BLOCK A1 — READ-ONLY (filed 22 Dec 2026 22:35 UTC, for `docs/ACCEPTANCE_5293.md`; pasted back 22:44 UTC, read in that file's section 9; its restore-drill line prints only the folder's name: a fault of the block)

The Linux box for the acceptance report: machine, containers, backups, logs (counts only), every watcher that is
not GREEN, the database's size, and what the broker says each account is (DEMO or REAL MONEY; a login other than
52834417 and 52901228 is printed as its last three digits). It writes nothing and restarts nothing. Tried on
stand-ins (SQLite, so the four Postgres questions read NOT READ there; the four were tried apart on a Postgres 16).

```bash
cd /srv/brotherbot && echo "== A1: the box for the 5.293 acceptance report (READ-ONLY: nothing is written, restarted or deleted) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)  app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | tail -n 1 | cut -c1-20)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | tail -n 1 | cut -c1-20)" ; echo "-- 1 machine --" ; uptime | cut -c1-110 ; df -h / /srv 2>/dev/null | awk 'NR==1 || !seen[$1]++' | cut -c1-110 ; free -m | sed -n '1,3p' | cut -c1-110 ; echo "-- 2 containers (state · restarts · out-of-memory kill) --" ; for c in $(docker compose ps -q < /dev/null 2>/dev/null) ; do docker inspect -f '{{.Name}}  {{.State.Status}}  health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}  restarts={{.RestartCount}}  oom={{.State.OOMKilled}}  started={{.State.StartedAt}}' "$c" 2>&1 | cut -c1-170 ; done ; docker stats --no-stream --format '{{.Name}}  cpu {{.CPUPerc}}  mem {{.MemUsage}}' < /dev/null 2>&1 | head -n 12 | cut -c1-110 ; echo "-- 3 backups --" ; echo "files in backups/nightly: $(ls -1 backups/nightly/*.dump 2>/dev/null | wc -l)" ; ls -lt --time-style='+%Y-%m-%d %H:%M' backups/nightly/*.dump 2>/dev/null | head -n 4 | awk '{print "  " $6, $7, $5 " bytes", $8}' | cut -c1-140 ; echo "last lines of the backup log:" ; tail -n 4 backups/nightly/backup.log 2>&1 | cut -c1-200 ; echo "off-site settings file present: $([ -f backups/offsite.env ] && echo yes || echo NO)" ; echo "backup line in the crontab: $(crontab -l 2>/dev/null | grep -c 'scripts/backup.sh')" ; echo "restore drill log (newest): $(ls -1t backups/*drill* backups/nightly/*drill* 2>/dev/null | head -n 1)" ; echo "-- 4 logs, last 24 h (counts only) --" ; for s in app sweeper cryptohunter stockhunter ; do echo "$s: Traceback $(docker compose logs --since 24h $s 2>&1 < /dev/null | grep -acF Traceback)  ERROR $(docker compose logs --since 24h $s 2>&1 < /dev/null | grep -acE ' ERROR |CRITICAL')" ; done ; echo "-- 5 the platform's own watchers and the database --" ; docker compose exec -T app python -c $'import json,time\nfrom datetime import datetime, timezone\nfrom sqlalchemy import text\nfrom app.database import SessionLocal\nfrom app.models.platform import EngineeringCheck\ndb = SessionLocal()\ntry:\n    rows = db.query(EngineeringCheck).all()\n    c = {}\n    for r in rows: c[str(r.status)] = c.get(str(r.status), 0) + 1\n    print("engineering board:", len(rows), "watchers ·", " · ".join(k + " " + str(v) for k, v in sorted(c.items())))\n    now = datetime.now(timezone.utc)\n    for r in sorted(rows, key=lambda r: str(r.name)):\n        if str(r.status) != "GREEN":\n            print("   ", str(r.status).ljust(7), str(r.name).ljust(28), "ran", str(r.last_run_at)[:16], "|", str(r.detail or "").replace(chr(10), " ")[:150])\n    old = [str(r.name) for r in rows if r.last_run_at is None or (now - (r.last_run_at if r.last_run_at.tzinfo else r.last_run_at.replace(tzinfo=timezone.utc))).total_seconds() > 3600]\n    print("watchers that have not run in the last hour:", len(old), ", ".join(old[:12]))\n    for name, q in (("database size", "select pg_size_pretty(pg_database_size(current_database()))"),\n                    ("connections in use / allowed", "select cast((select count(*) from pg_stat_activity) as text) || $$ / $$ || current_setting($$max_connections$$)"),\n                    ("invalid indexes", "select count(*) from pg_index where not indisvalid"), ("newest candle", "select max(ts) from candles"), ("newest signal", "select max(created_at) from signals"),\n                    ("five largest tables", "select string_agg(t, $$ · $$) from (select relname || $$ $$ || pg_size_pretty(pg_total_relation_size(relid)) as t from pg_catalog.pg_statio_user_tables order by pg_total_relation_size(relid) desc limit 5) x")):\n        try:\n            print(name + ":", db.execute(text(q)).scalar())\n        except Exception as e:\n            db.rollback(); print(name + ": NOT READ", type(e).__name__, str(e)[:90])\n    try:\n        from app.models.trading import MT5Account, MetalTelemetry\n        word = {0: "DEMO", 1: "CONTEST", 2: "REAL MONEY", None: "NOT REPORTED"}\n        print("accounts as the broker states them (trade_mode from the reporter):")\n        for a in db.query(MT5Account).order_by(MT5Account.id).all():\n            lg = str(a.login); lg = lg if lg in ("52834417", "52901228") else "***" + lg[-3:]\n            hb = a.last_heartbeat_at; hb = hb if hb is None or hb.tzinfo else hb.replace(tzinfo=timezone.utc)\n            print("    row", a.id, "login", lg, "|", word.get(a.trade_mode, str(a.trade_mode)), "| status", a.status, "| heartbeat", "never" if hb is None else str(int((now - hb).total_seconds())) + " s ago")\n        m = db.query(MetalTelemetry).order_by(MetalTelemetry.id.desc()).first()\n        if m is None:\n            print("the NRTR EA: no telemetry row")\n        else:\n            ra = m.received_at if m.received_at.tzinfo else m.received_at.replace(tzinfo=timezone.utc)\n            print("the NRTR EA says its account is:", (m.account_mode or "NOT STATED").upper(), "| newest row", int((now - ra).total_seconds()), "s ago |", m.source, m.ea_version)\n    except Exception as e:\n        db.rollback(); print("accounts: NOT READ", type(e).__name__, str(e)[:120])\nfinally:\n    db.close()' < /dev/null 2>&1 | cut -c1-260 | tail -n 60 ; echo "-- 6 the public address --" ; echo "certificate of app.signalmesh.dev ends: $(echo | openssl s_client -servername app.signalmesh.dev -connect app.signalmesh.dev:443 2>/dev/null | openssl x509 -noout -enddate 2>/dev/null | cut -c1-60)" ; echo "== A1 done =="
```

## BLOCK W1 — READ-ONLY, WINDOWS VPS, PowerShell (filed 22 Dec 2026 22:35 UTC; pasted back 22:46 UTC, every line ran)

CPU over 20 seconds, memory, disks, the services, the MT5 terminals with the folder each runs from, ports 8080 and
5001, the clock against time.windows.com, the errors in the Windows event log of 24 hours. It changes nothing.
**NOT TRIED: there is no PowerShell in the workshop.** If a line prints red, paste it as it is.

```powershell
Write-Output "== W1: Windows VPS health for the acceptance report (READ-ONLY: nothing is changed, stopped or restarted) =="
(Get-Date).ToUniversalTime().ToString("yyyy-MM-dd HH:mm:ss") + " UTC (this machine's clock)"
$os = Get-CimInstance Win32_OperatingSystem
"up since " + $os.LastBootUpTime.ToUniversalTime().ToString("yyyy-MM-dd HH:mm") + " UTC = " + [int]((Get-Date) - $os.LastBootUpTime).TotalDays + " days | " + $os.Caption
"memory: total " + [int]($os.TotalVisibleMemorySize/1024) + " MB | free " + [int]($os.FreePhysicalMemory/1024) + " MB | page file " + ((Get-CimInstance Win32_PageFileUsage | ForEach-Object { "" + $_.CurrentUsage + " of " + $_.AllocatedBaseSize + " MB (peak " + $_.PeakUsage + ")" }) -join ", ")
$cpu = 1..10 | ForEach-Object { (Get-CimInstance Win32_Processor | Measure-Object LoadPercentage -Average).Average; Start-Sleep -Seconds 2 }
"cpu over 20 s: average " + [int]($cpu | Measure-Object -Average).Average + " % | highest " + ($cpu | Measure-Object -Maximum).Maximum + " % | " + (Get-CimInstance Win32_ComputerSystem).NumberOfLogicalProcessors + " logical processors"
Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3" | ForEach-Object { "disk " + $_.DeviceID + " free " + [int]($_.FreeSpace/1GB) + " GB of " + [int]($_.Size/1GB) + " GB" }
"-- services (names with Sniper, Executor, Reporter, MT5, Bridge) --"
Get-CimInstance Win32_Service | Where-Object { $_.Name -match "Sniper|Executor|Reporter|MT5|Bridge" } | ForEach-Object { $_.Name + " | " + $_.State + " | start " + $_.StartMode + " | exit code " + $_.ExitCode }
"-- MT5 terminals and Python processes --"
Get-Process terminal64, python, pythonw, nssm -ErrorAction SilentlyContinue | Sort-Object WorkingSet64 -Descending | ForEach-Object { $_.ProcessName + " id " + $_.Id + " | folder " + $(if ($_.Path) { Split-Path (Split-Path $_.Path -Parent) -Leaf } else { "NOT READ" }) + " | memory " + [int]($_.WorkingSet64/1MB) + " MB | cpu " + [int]$_.CPU + " s | handles " + $_.HandleCount + " | started " + $(if ($_.StartTime) { $_.StartTime.ToUniversalTime().ToString("yyyy-MM-dd HH:mm") + " UTC" } else { "NOT READ" }) }
"-- the 6 largest processes by memory --"
Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object -First 6 | ForEach-Object { $_.ProcessName + " | " + [int]($_.WorkingSet64/1MB) + " MB" }
"-- listening on 8080 (v18 executor) and 5001 (v7 bridge) --"
foreach ($p in 8080, 5001) { $c = Get-NetTCPConnection -State Listen -LocalPort $p -ErrorAction SilentlyContinue | Select-Object -First 1; if ($c) { "port " + $p + ": listening, process " + (Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue).ProcessName } else { "port " + $p + ": NOTHING LISTENING" } }
"-- clock against time.windows.com (the offset should be well under 1 s) --"
w32tm /stripchart /computer:time.windows.com /samples:3 /dataonly 2>&1 | Select-Object -Last 3
"-- errors in the Windows event log, last 24 h --"
$ev = Get-WinEvent -FilterHashtable @{ LogName = "System", "Application"; Level = 1, 2; StartTime = (Get-Date).AddHours(-24) } -ErrorAction SilentlyContinue
"critical and error events: " + @($ev | Where-Object { $_ }).Count
$ev | Group-Object ProviderName | Sort-Object Count -Descending | Select-Object -First 5 | ForEach-Object { "  " + $_.Count + " x " + $_.Name }
"restart waiting (Windows Update): " + ((Test-Path "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired") -or (Test-Path "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending"))
"== W1 done =="
```

## BLOCK D1 — READ-ONLY (given 22 Dec 2026 about 23:50 UTC; pasted back 23:50:37 UTC, read in `docs/ACCEPTANCE_5293.md` section 11; its container-log sizes and `/var/lib/docker` came back empty: not run as root): what fills the Linux box's disk

The disk went from 98 G (15 Dec) to 111 G (22 Dec). Docker's own totals, the largest images, the backups folder, the
largest folders, the container logs. It deletes nothing. Tried on stand-ins (the Docker lines are not answered there).

```bash
cd /srv/brotherbot && echo "== D1: what fills the disk (READ-ONLY: nothing is deleted, written or restarted) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; df -h / | cut -c1-110 ; echo "-- 1 Docker (images, containers, volumes, build cache) --" ; docker system df < /dev/null 2>&1 | cut -c1-110 ; echo "images not used by any container (dangling): $(docker images -f dangling=true -q < /dev/null 2>/dev/null | wc -l)" ; echo "the 12 largest images:" ; docker images --format '{{.Size}}  {{.Repository}}:{{.Tag}}  made {{.CreatedSince}}' < /dev/null 2>&1 | sort -hr | head -n 12 | cut -c1-120 ; echo "-- 2 backups --" ; du -sh backups backups/nightly backups/drills 2>/dev/null | cut -c1-110 ; echo "files in backups/ that are not the nightly ones: $(find backups -maxdepth 1 -type f 2>/dev/null | wc -l) · their size: $(find backups -maxdepth 1 -type f -printf '%s\n' 2>/dev/null | awk '{s+=$1} END {printf "%.1f GB", s/1073741824}')" ; echo "-- 3 folders --" ; du -xsh /srv/* /home/* /var/lib/docker /var/log /root /opt /tmp 2>/dev/null | sort -hr | head -n 14 | cut -c1-110 ; echo "system journal: $(journalctl --disk-usage 2>/dev/null | cut -c1-90)" ; echo "-- 4 container logs --" ; for c in $(docker ps -q < /dev/null 2>/dev/null) ; do p=$(docker inspect -f '{{.LogPath}}' "$c" 2>/dev/null) ; echo "$(du -sh "$p" 2>/dev/null | cut -f1)  $(docker inspect -f '{{.Name}}' "$c" 2>/dev/null)" ; done | sort -hr | head -n 8 | cut -c1-110 ; echo "== D1 done =="
```

## BLOCK U6 — WRITES (filed 23 Dec 2026 01:05 UTC; given 23 Dec 01:40 UTC after his word "AFTER FINISH THEN MARGE AND HANDSOFF SIR" and the merge `c86dea7`; pasted back 23 Dec about 10:07 UTC: app 5.294, sweeper 5.294, head `c86dea7`, `== U6 done ==`)

Updates the box from 5.293 to 5.294 (Telegram alert when a watcher turns RED). It RESTARTS `app` AND `sweeper`
together and nothing else. It reads the branch and the running version itself and stops when one is not what it
expects; after the pull it stops unless `app/version.py` says 5.294. Two NEW tables are made by the app at start:
no ALTER. Tried on a stand-in (fake `docker` and `git`, a SQLite database with the new tables and one RED
watcher): the good path, a box on 5.291, a wrong branch, a build that fails, a pull that did not bring 5.294.
NOT tried there: Postgres, a real restart, a real Telegram send. It hides: lines cut at 470 characters, at most
40 lines of part 2, Traceback as a count.

Correct output: `app 5.294  sweeper 5.294`; `watchers 20`; `alert_delivery` is GREEN with `1 recipient(s)` when
his ADMIN account has a tested Telegram bot, or RED with the words `NO RECIPIENT` when it has none (then he saves
one on `/telegram` and nothing else is wrong); `mt5_outside_witness` RED and `shared_signal_ids` AMBER are the
standing rows; an alert row for `mt5_outside_witness`, and with a recipient a message `OPEN SENT`; Traceback
0 and 0; `alert step failed: 0`; the last line `== U6 done ==`. Then, on the page `/admin/engineering`, the button
**Send test message to my Telegram**: that is the real delivery, and only his phone can witness it.

```bash
cd /srv/brotherbot && echo "== U6: update the box to 5.294 (RESTARTS app AND sweeper together; nothing else) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.293" ] || [ "$v" = "5.294" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.294"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the watchers and the RED alerts --" ; docker compose exec -T app python -c $'import json,time\nfrom collections import Counter\nfrom app.database import SessionLocal\nfrom app.models.platform import AlertMessage, EngineeringCheck, SystemSetting, WatcherAlert\nfrom app.services import watcher_alerts as W\ndb = SessionLocal()\ntry:\n    rows = db.query(EngineeringCheck).order_by(EngineeringCheck.name).all()\n    c = Counter(r.status for r in rows)\n    print("watchers", len(rows), "·", "  ".join(k + " " + str(c[k]) for k in ("GREEN", "AMBER", "RED", "UNKNOWN") if c[k]))\n    for r in rows:\n        if r.status != "GREEN" or r.name in ("alert_delivery", "snapshot_writers"):\n            print("  ", r.name, "|", r.status, "| ran", str(r.last_run_at)[:19], "|", str(r.detail or "")[:330])\n    print("admins who can be told on Telegram:", len(W.recipients(db)), "of", len(W.admins(db)), "admin(s)")\n    s = db.query(SystemSetting).filter_by(key=W.STATE_KEY).first()\n    print("the alert step reports:", "NO ROW YET" if s is None else str(s.value)[:300])\n    print("table watcher_alerts", db.query(WatcherAlert).count(), "rows · table alert_messages", db.query(AlertMessage).count(), "rows")\n    for a in db.query(WatcherAlert).order_by(WatcherAlert.id.desc()).limit(8).all():\n        print("   alert", a.id, a.watcher, a.state, "| RED since", str(a.opened_at)[:16], "| incident", a.incident_public_id or "none", "| reminders", a.reminders or 0, "| acknowledged", "yes" if a.acked_at else "no")\n    for m in db.query(AlertMessage).order_by(AlertMessage.id.desc()).limit(8).all():\n        print("   message", m.id, m.kind, m.state, "| tries", m.attempts or 0, "|", str(m.created_at)[:16], "|", str(m.last_error or "")[:120])\nfinally:\n    db.close()' < /dev/null 2>&1 | cut -c1-470 | tail -n 40 ; echo "Traceback lines since the restart: app $(docker compose logs --since 5m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 5m sweeper 2>&1 < /dev/null | grep -acF Traceback)   alert step failed: $(docker compose logs --since 5m sweeper 2>&1 < /dev/null | grep -acF 'alert step failed')" ; echo "== U6 done ==" ; }
```

### U6 — his paste, word for word (read 2026-12-23 10:13 UTC; it began at the line after the build; his words with it: "so all done")

```text
app 5.294  sweeper 5.294  head c86dea7
-- 1 the containers --
app  Up 4 minutes (healthy)
cryptohunter  Up 5 days
db  Up 6 days (healthy)
redis  Up 6 days
stockhunter  Up 6 days
sweeper  Up 4 minutes
-- 2 the watchers and the RED alerts --
watchers 20 · GREEN 16  AMBER 1  RED 2  UNKNOWN 1
   alert_delivery | RED | ran 2026-12-23 10:06:54 | NO RECIPIENT: 1 admin(s) may open the platform and none has a verified Telegram bot with a chat id and Telegram switched on. An admin saves and tests a bot on /telegram. Until then a RED watcher is told to nobody · 0 recipient(s) · alert step: no report · 24 h: 0 sent, 0 failed, 0 pending · open alerts 0
   mt5_outside_witness | RED | ran 2026-12-23 10:06:35 | DIFFERENCES FOUND — MT5 52834417: DIFFERENCES FOUND — DIFFERENCES FOUND: 1 of 310 series differ · 310 series (309 MATCH, 1 DIFFERENCES, 0 NOT COMPARED), 304088 bars compared, 304080 identical, MISSING 0, EXTRA 0, DIFFERENT 8, SHIFTED 0, clock AGREE · windows newest, past 7 days 2026-12-16..2026-12-22 · tool 1.1.3 (the file this
   shared_signal_ids | AMBER | ran 2026-12-23 10:06:53 | last 7 days: 7 sender id(s) named more than one signal, each kept as its own row (identity-v1: one signal = arm + id + symbol) · e.g. SS-SELL-20261218133000, SS-SELL-20261218171500, SS-SELL-20261221150000 · BEFORE 5.257: 43 row(s) print a symbol they were not born with (mt5 15, v18 27, v7 1) — overwritten in place and NOT rebuil
   snapshot_writers | GREEN | ran 2026-12-23 10:06:54 | sweeper 5.294 · every sweep-warmed row was written by version 5.294 or is being replaced, and is inside its promise: early-move 58 s, evidence-lab still the row of 5.293 from before the restart (8 min old), being replaced · this process has been computing it for 28 s, hits-14 still the row of 5.293 from before the restart (6 min
   sweep_cadence | UNKNOWN | ran 2026-12-23 10:06:27 | no sweep has been timed in this process yet (the first sweep after a start is the one running now)
admins who can be told on Telegram: 0 of 1 admin(s)
the alert step reports: {"at": "2026-12-23T10:06:54+00:00", "version": "5.294", "evaluated": 20, "open": 2, "pending": 0, "failed_24h": 0, "sent_24h": 0, "recipients": 0, "interval_s": null, "fault": ""}
table watcher_alerts 2 rows · table alert_messages 0 rows
   alert 2 mt5_outside_witness OPEN | RED since 2026-12-23 10:06 | incident INC-0073 | reminders 0 | acknowledged no
   alert 1 alert_delivery OPEN | RED since 2026-12-23 10:06 | incident none | reminders 0 | acknowledged no
Traceback lines since the restart: app 0  sweeper 0   alert step failed: 0
== U6 done ==
```

Read back against "Correct output":
- As written: both versions, the head, 20 watchers, the two standing rows, `snapshot_writers` GREEN, Traceback
  0 and 0, `alert step failed: 0`, the last line. The two new tables exist on Postgres.
- `alert_delivery` RED with NO RECIPIENT: the second of the two outcomes the block named. 0 of 1 admin has a
  verified Telegram bot, so NO message was sent (`alert_messages` 0 rows). The answer to "all done" is: the
  release is on the box and working; the alert reaches nobody until he saves and tests a bot on `/telegram`.
- NOT named in "Correct output", a fault of the block's note: `sweep_cadence` UNKNOWN. Its own words say why
  (no sweep timed yet in a process 27 s into its first sweep). Whether it turned GREEN after: NOT SEEN.
- Two things the paste shows about the first sweep: `alert_delivery` wrote "alert step: no report" and "open
  alerts 0" because the watchers run BEFORE the alert step, whose first report (same second) says `open 2`;
  and `interval_s` is null until a second pass. Neither is a fault.
- NOT SEEN: the block's first lines (the clock, "running app … head before"), the pull and the build; a real
  Telegram message; anything after the fourth minute.

## BLOCK D2 — READ-ONLY (filed 2026-12-23 22:14 UTC after his words "you can take telegram env and can read automatic" and "MT5 online 2/3 why?"; pasted back, box clock 23 Dec 22:37:13 UTC, every line ran)

Prints, for the app and the sweeper, whether five Telegram names are SET or EMPTY (never a value), and every row
of `mt5_accounts` with its status, ONLINE or OFFLINE and the age of its last heartbeat. It writes nothing and
restarts nothing. Logins other than 52834417 and 52901228 are masked. Tried on a stand-in (fake `docker` and
`git`, SQLite, four account rows; with and without the names set). NOT tried: Postgres. It hides: lines cut at
240 characters, at most 30 lines.

What decides what: `BB_STOCKHUNTER_TELEGRAM_BOT_TOKEN` and `_CHAT_ID` both SET in the sweeper (or the
`BB_ALERT_TELEGRAM_` pair) → 5.295 will send there. Both pairs EMPTY → 5.295 changes nothing and he saves a bot
on `/telegram`. Rows: one OFFLINE row of 52901228 with a heartbeat months old beside an ONLINE one → "2/3" is the
old twin row (id 4 in the record of 3 Dec), and nothing is down.

```bash
cd /srv/brotherbot && echo "== D2: the Telegram names in the environment, and the MT5 account rows (READ-ONLY) ==" ; date -u "+box clock %Y-%m-%d %H:%M:%S UTC" ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)  app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)" ; echo "-- 0 the same names in the sweeper (it is the sweeper that sends) --" ; docker compose exec -T sweeper python -c $'import os\nfor n in ("BB_ALERT_TELEGRAM_BOT_TOKEN", "BB_ALERT_TELEGRAM_CHAT_ID", "BB_STOCKHUNTER_TELEGRAM_BOT_TOKEN", "BB_STOCKHUNTER_TELEGRAM_CHAT_ID"):\n    print("  ", n, "SET" if (os.environ.get(n) or "").strip() else "EMPTY")' < /dev/null 2>&1 | cut -c1-200 ; docker compose exec -T app python -c $'import os\nfrom datetime import datetime, timezone\nprint("-- 1 the Telegram names in this container (SET or EMPTY; the values are never printed) --")\nfor n in ("BB_ALERT_TELEGRAM_BOT_TOKEN", "BB_ALERT_TELEGRAM_CHAT_ID", "BB_ALERT_TELEGRAM_INHERIT", "BB_STOCKHUNTER_TELEGRAM_BOT_TOKEN", "BB_STOCKHUNTER_TELEGRAM_CHAT_ID"):\n    print("  ", n, "SET" if (os.environ.get(n) or "").strip() else "EMPTY")\nfrom app.database import SessionLocal\nfrom app.models.trading import MT5Account\ndb = SessionLocal()\ntry:\n    now = datetime.now(timezone.utc)\n    rows = db.query(MT5Account).order_by(MT5Account.id).all()\n    print("-- 2 the MT5 account rows (online = a heartbeat under 5 minutes old; status is a switch somebody set) --")\n    print("rows", len(rows), "· online", sum(1 for a in rows if a.is_online), "of", len(rows))\n    for a in rows:\n        login = str(a.login or "")\n        shown = login if login in ("52834417", "52901228") else "****" + login[-3:]\n        hb = a.last_heartbeat_at\n        if hb is not None and hb.tzinfo is None:\n            hb = hb.replace(tzinfo=timezone.utc)\n        age = "NEVER" if hb is None else str(int((now - hb).total_seconds())) + " s ago (" + str(hb)[:19] + " UTC)"\n        print("   row", a.id, "| user", a.user_id, "| login", shown, "|", str(a.account_name or "")[:24], "| status", a.status, "|", "ONLINE" if a.is_online else "OFFLINE", "| last heartbeat", age)\nfinally:\n    db.close()' < /dev/null 2>&1 | cut -c1-240 | tail -n 30 ; echo "== D2 done =="
```

### D2 — his paste, word for word (read 2026-12-23 22:38 UTC; his words with it: "if done then merge and give update command thanks")

```text
== D2: the Telegram names in the environment, and the MT5 account rows (READ-ONLY) ==
box clock 2026-12-23 22:37:13 UTC
branch claude/quirky-davinci-8wvfxd  head c86dea7  app 5.294  sweeper 5.294
-- 0 the same names in the sweeper (it is the sweeper that sends) --
   BB_ALERT_TELEGRAM_BOT_TOKEN EMPTY
   BB_ALERT_TELEGRAM_CHAT_ID EMPTY
   BB_STOCKHUNTER_TELEGRAM_BOT_TOKEN SET
   BB_STOCKHUNTER_TELEGRAM_CHAT_ID SET
-- 1 the Telegram names in this container (SET or EMPTY; the values are never printed) --
   BB_ALERT_TELEGRAM_BOT_TOKEN EMPTY
   BB_ALERT_TELEGRAM_CHAT_ID EMPTY
   BB_ALERT_TELEGRAM_INHERIT EMPTY
   BB_STOCKHUNTER_TELEGRAM_BOT_TOKEN SET
   BB_STOCKHUNTER_TELEGRAM_CHAT_ID SET
-- 2 the MT5 account rows (online = a heartbeat under 5 minutes old; status is a switch somebody set) --
rows 3 · online 2 of 3
   row 3 | user 4 | login 52834417 | V7-6 Agent | status active | ONLINE | last heartbeat 7 s ago (2026-12-23 22:37:12 UTC)
   row 4 | user 4 | login 52901228 | V18-AI | status inactive | OFFLINE | last heartbeat 8556875 s ago (2026-09-15 21:42:44 UTC)
   row 5 | user 14 | login 52901228 | copy | status active | ONLINE | last heartbeat 7 s ago (2026-12-23 22:37:12 UTC)
== D2 done ==
```

Read back:
- The box: branch `claude/quirky-davinci-8wvfxd`, head `c86dea7`, app and sweeper 5.294. What U7 expects.
- Stock Hunter's pair is SET in the sweeper and in the app; the alert's own pair is EMPTY; the inherit switch is
  EMPTY, which is its default (true). So 5.295 will send the RED alerts to Stock Hunter's chat.
- "MT5 online 2/3": three rows. Row 3 (52834417) and row 5 (52901228, named `copy`, user 14) are ONLINE, 7 s.
  Row 4 (52901228, named `V18-AI`, user 4) is the old twin: `inactive`, last heartbeat 15 Sep. The page's
  "V18-AI … inactive" is row 4. Nothing is down. Row 4 was left as it is: whether it should exist is his word.
- NOT SEEN here: who reads Stock Hunter's chat; the balance shown beside row 4 (a stored number, as old as its
  last report; not read by this block).

## BLOCK U7 — WRITES (filed 2026-12-23 22:14 UTC; given 2026-12-23 22:38 UTC after his D2 paste and his words "if done then merge and give update command"; pasted back 23 Dec about 23:19 UTC: app 5.295, sweeper 5.295, head `46270d9`, `== U7 done ==`)

Updates the box from 5.294 to 5.295 (the RED alert takes the server's own Telegram channel while no admin has a
bot). It RESTARTS `app` AND `sweeper` together and nothing else. It reads the branch and the running version
itself and stops when one is not what it expects; after the pull it stops unless `app/version.py` says 5.295.
No schema change. Tried on the stand-in: the good path with and without a channel, a box on 5.293, a wrong
branch, a build that fails, a pull that did not bring 5.295. NOT tried there: Postgres, a real restart, a real
Telegram send. It hides: lines cut at 470 characters, at most 44 lines of part 2, Traceback as a count.

Correct output: `app 5.295  sweeper 5.295`; `watchers 20`; the line `the server channel: from BB_…` and
`told now: 1 recipient(s)`; `mt5_outside_witness` RED and `shared_signal_ids` AMBER are the standing rows;
`sweep_cadence` may read UNKNOWN (the first sweep after a start is still running); Traceback 0 and 0;
`alert step failed: 0`; the last line `== U7 done ==`. `alert_delivery` and the messages depend on WHEN the
first sweep ends: before it, `alert_delivery` still shows the old RED row and no message; after it, GREEN and a
message `OPEN SENT | to the server channel` for `mt5_outside_witness`. Then the button **Send test message to my
Telegram**: only his phone can witness the delivery.

```bash
cd /srv/brotherbot && echo "== U7: update the box to 5.295 (RESTARTS app AND sweeper together; nothing else) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.294" ] || [ "$v" = "5.295" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.295"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the watchers, the channel and the RED alerts --" ; docker compose exec -T app python -c $'import json,time\nfrom collections import Counter\nfrom app.database import SessionLocal\nfrom app.models.platform import AlertMessage, EngineeringCheck, SystemSetting, WatcherAlert\nfrom app.services import watcher_alerts as W\ndb = SessionLocal()\ntry:\n    rows = db.query(EngineeringCheck).order_by(EngineeringCheck.name).all()\n    c = Counter(r.status for r in rows)\n    print("watchers", len(rows), "·", "  ".join(k + " " + str(c[k]) for k in ("GREEN", "AMBER", "RED", "UNKNOWN") if c[k]))\n    for r in rows:\n        if r.status != "GREEN" or r.name in ("alert_delivery", "snapshot_writers"):\n            print("  ", r.name, "|", r.status, "| ran", str(r.last_run_at)[:19], "|", str(r.detail or "")[:330])\n    ch = W.operator_channel()\n    print("admins with a bot of their own:", len(W.recipients(db)), "of", len(W.admins(db)), "· the server channel:", "NONE in the environment" if ch is None else "from " + ch.source, "· told now:", len(W.audience(db)), "recipient(s)")\n    s = db.query(SystemSetting).filter_by(key=W.STATE_KEY).first()\n    print("the alert step reports:", "NO ROW YET" if s is None else str(s.value)[:300])\n    print("table watcher_alerts", db.query(WatcherAlert).count(), "rows · table alert_messages", db.query(AlertMessage).count(), "rows")\n    for a in db.query(WatcherAlert).order_by(WatcherAlert.id.desc()).limit(8).all():\n        print("   alert", a.id, a.watcher, a.state, "| RED since", str(a.opened_at)[:16], "| incident", a.incident_public_id or "none", "| reminders", a.reminders or 0, "| acknowledged", "yes" if a.acked_at else "no")\n    for m in db.query(AlertMessage).order_by(AlertMessage.id.desc()).limit(8).all():\n        print("   message", m.id, m.kind, m.state, "| to", "the server channel" if m.user_id == W.CHANNEL_ID else "admin " + str(m.user_id), "| tries", m.attempts or 0, "|", str(m.created_at)[:16], "|", str(m.last_error or "")[:120])\nfinally:\n    db.close()' < /dev/null 2>&1 | cut -c1-470 | tail -n 44 ; echo "Traceback lines since the restart: app $(docker compose logs --since 5m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 5m sweeper 2>&1 < /dev/null | grep -acF Traceback)   alert step failed: $(docker compose logs --since 5m sweeper 2>&1 < /dev/null | grep -acF 'alert step failed')" ; echo "== U7 done ==" ; }
```

### U7 — his paste, word for word (read 2026-12-23 23:22 UTC; it began at the line after the build), and the first real Telegram message

```text
app 5.295  sweeper 5.295  head 46270d9
-- 1 the containers --
app  Up 4 minutes (healthy)
cryptohunter  Up 6 days
db  Up 7 days (healthy)
redis  Up 7 days
stockhunter  Up 7 days
sweeper  Up 4 minutes
-- 2 the watchers, the channel and the RED alerts --
watchers 20 · GREEN 17  AMBER 1  RED 1  UNKNOWN 1
   alert_delivery | GREEN | ran 2026-12-23 23:18:50 | 1 recipient(s): the server's own Telegram channel, from BB_STOCKHUNTER_TELEGRAM_* (the same chat as Stock Hunter) — no admin has a bot of their own · alert step ran 4 min ago · 24 h: 0 sent, 0 failed, 0 pending · open alerts 2
   mt5_outside_witness | RED | ran 2026-12-23 23:18:30 | DIFFERENCES FOUND — MT5 52834417: DIFFERENCES FOUND — DIFFERENCES FOUND: 1 of 310 series differ · 310 series (309 MATCH, 1 DIFFERENCES, 0 NOT COMPARED), 304088 bars compared, 304080 identical, MISSING 0, EXTRA 0, DIFFERENT 8, SHIFTED 0, clock AGREE · windows newest, past 7 days 2026-12-16..2026-12-22 · tool 1.1.3 (the file this
   shared_signal_ids | AMBER | ran 2026-12-23 23:18:48 | last 7 days: 7 sender id(s) named more than one signal, each kept as its own row (identity-v1: one signal = arm + id + symbol) · e.g. SS-SELL-20261218133000, SS-SELL-20261218171500, SS-SELL-20261221150000 · BEFORE 5.257: 43 row(s) print a symbol they were not born with (mt5 15, v18 27, v7 1) — overwritten in place and NOT rebuil
   snapshot_writers | GREEN | ran 2026-12-23 23:18:50 | sweeper 5.295 · every sweep-warmed row was written by version 5.295 or is being replaced, and is inside its promise: early-move still the row of 5.294 from before the restart (6 min old), being replaced · this process has been computing it for 40 s, evidence-lab still the row of 5.294 from before the restart (13 min old), being
   sweep_cadence | UNKNOWN | ran 2026-12-23 23:18:11 | no sweep has been timed in this process yet (the first sweep after a start is the one running now)
admins with a bot of their own: 0 of 1 · the server channel: from BB_STOCKHUNTER_TELEGRAM_* (the same chat as Stock Hunter) · told now: 1 recipient(s)
the alert step reports: {"at": "2026-12-23T23:18:50+00:00", "version": "5.295", "evaluated": 20, "open": 2, "pending": 0, "failed_24h": 0, "sent_24h": 2, "recipients": 1, "interval_s": 281.7, "fault": ""}
table watcher_alerts 2 rows · table alert_messages 2 rows
   alert 2 mt5_outside_witness OPEN | RED since 2026-12-23 10:06 | incident INC-0073 | reminders 0 | acknowledged no
   alert 1 alert_delivery OPEN | RED since 2026-12-23 10:06 | incident none | reminders 0 | acknowledged no
   message 2 DAILY SENT | to the server channel | tries 1 | 2026-12-23 23:18 |
   message 1 OPEN SENT | to the server channel | tries 1 | 2026-12-23 23:18 |
Traceback lines since the restart: app 0  sweeper 0   alert step failed: 0
== U7 done ==
```

Read back against "Correct output": as written — both versions, the head `46270d9`, 20 watchers, the channel line
with `1 recipient(s)`, the two standing rows, `sweep_cadence` UNKNOWN (named beforehand this time), Traceback 0
and 0, `alert step failed: 0`, `message 1 OPEN SENT | to the server channel`.

**A REAL TELEGRAM MESSAGE: SEEN.** He pasted two messages from his Telegram, stamped 24/12/2026 00:18 (his
clock, CET = 23:18 UTC), sent by the bot his chat names "v7 Sniper Bot" (the bot of Stock Hunter's pair; the
name is Telegram's, not this platform's): (1) "🔴 RED — mt5_outside_witness", with "RED since 2026-12-23 10:06
UTC: nobody could be told then (no recipient).", component, reason, "Detected: 2026-12-23 10:06 UTC · 11:06
CET", "Incident: INC-0073, open 14 d 21 h", still running, what to do, occurrence, page; (2) the daily message.
`alert_delivery` turned GREEN: 5.295 did what it was built for.

Faults of the DAILY message's wording, seen in his paste, mine (5.294), NOT fixed: it begins with 🔴 though it
reports that the layer is alive; under "Open RED alerts: 2" it lists `alert_delivery — GREEN now` (an episode
waiting for its second non-RED read); it says "0 sent · 0 failed · 1 waiting" because its text is written before
the pass sends anything. And every alert arrives under a bot named after v7, which it has nothing to do with.

NOT SEEN: a reminder, a recovery message, the **Send test** press, `sweep_cadence` after its first sweep.

## BLOCK W3 — READ-ONLY, WINDOWS VPS, PowerShell (filed 2026-12-23 23:22 UTC after his words "so can you make it green ? if red alert come then how to solve this?"; pasted back, box clock 23 Dec 23:28:16 UTC, every line ran — the PowerShell line worked as written)

Prints, from the newest daily comparison's own file, its summary lines and then the series that differ with
their bars (MT5's values and the platform's). It reads one file and writes nothing. The filter was tried on
lines made the way `mt5_compare.py` makes them (Python, here). NOT tried: PowerShell itself — there is none in
this workshop. It hides: every MATCH series, lines cut at 230 characters, at most 45 lines; the tool itself
prints 5 bars of a series and then "... and N more".

Why it is asked: the platform holds the COUNTS only (1 of 310 series, 8 bars DIFFERENT); which series and
which bars has been NOT SEEN since 9 Dec (OPEN TODAY 3.4). The count fell 43 → 27 → 7 → 1 over four runs as the
seven-day window moved past the 15 Dec contract rename, so the row may turn GREEN by itself at the next run
(about 02:14 UTC). No limit is moved and no candle is written to make it GREEN.

```powershell
$f='C:\brotherbot\compare_daily.txt'; "== W3: which series and which bars differ in the newest daily comparison (READ-ONLY) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC now'; 'file written '+(Get-Item $f).LastWriteTimeUtc.ToString('yyyy-MM-dd HH:mm:ss')+' UTC'; $b=Get-Content -Encoding UTF8 $f; $b | Select-String '^mt5_compare|WINDOW:|^series |^bars compared|CLOCK:|OVERALL VERDICT|^report:' | ForEach-Object { $_.Line.Substring(0,[Math]::Min(230,$_.Line.Length)) }; "-- the series that differ, and their bars (the tool prints 5 bars of a series, then how many more) --"; $b | Select-String '(MISSING|EXTRA|DIFFERENT|SHIFTED) +[1-9]|^ +(MT5|platform) +[O-]|and \d+ more' | Where-Object { $_.Line -notmatch '^bars compared' } | Select-Object -First 45 | ForEach-Object { $_.Line.Substring(0,[Math]::Min(230,$_.Line.Length)) }; "shown from "+$b.Count+" lines"; "== W3 done =="
```

### W3 — his paste, word for word (read 2026-12-23 23:39 UTC; his words with it: "Automatic, no risk because again i see then check then ask you that too much")

```text
== W3: which series and which bars differ in the newest daily comparison (READ-ONLY) ==
2026-12-23 23:28:16 UTC now
file written 2026-12-23 02:20:09 UTC
mt5_compare 1.1.3 · sha256 e75195d9685d10c1243382fc2df1da9e39f1b50a08237389dc32005e63ee9781 · C:\brotherbot\mt5_compare.py
  CLOCK: AGREE  (24/7 BTCUSD AGREE; FX XTIUSD AGREE; reporter detection AGREE)
== WINDOW: past 7 days 2026-12-16..2026-12-22  (2026-12-16 00:00:00 to 2026-12-22 23:59:59 UTC) ==
series 310 · MATCH 309 · DIFFERENCES 1 · NOT COMPARED 0
bars compared 304088 · identical 304080 · MISSING 0 · EXTRA 0 · DIFFERENT 8 · SHIFTED 0
OVERALL VERDICT: DIFFERENCES FOUND: 1 of 310 series differ
report: STORED by the platform as #22 · verdict DIFFERENCES FOUND · this tool's file is the one the platform serves
-- the series that differ, and their bars (the tool prints 5 bars of a series, then how many more) --
VIX_F7>VIX 1h · compared 228 · identical 220 · MISSING 0 · EXTRA 0 · DIFFERENT 8 (max 39.0 points = 0.39) · SHIFTED 0 · DIFFERENCES  [server-UTC +2h]
    DIFFERENT 2026-12-09 05:00:00 UTC (25.0 points on l)
              MT5      O 21.73 H 21.73 L 21.73 C 21.73 V 1   [server 2026-12-09 07:00:00]
              platform O 21.61 H 21.63 L 21.48 C 21.53 V 468
    DIFFERENT 2026-12-09 06:00:00 UTC (22.0 points on o)
              MT5      O 21.74 H 21.8 L 21.7 C 21.73 V 331   [server 2026-12-09 08:00:00]
              platform O 21.52 H 21.63 L 21.48 C 21.53 V 481
    DIFFERENT 2026-12-09 07:00:00 UTC (28.0 points on l)
              MT5      O 21.74 H 21.75 L 21.56 C 21.62 V 363   [server 2026-12-09 09:00:00]
              platform O 21.54 H 21.56 L 21.28 C 21.38 V 634
    DIFFERENT 2026-12-09 08:00:00 UTC (25.0 points on o)
              MT5      O 21.63 H 21.71 L 21.58 C 21.59 V 454   [server 2026-12-09 10:00:00]
              platform O 21.38 H 21.54 L 21.34 C 21.37 V 706
    DIFFERENT 2026-12-09 09:00:00 UTC (24.0 points on l)
              MT5      O 21.59 H 21.78 L 21.58 C 21.73 V 441   [server 2026-12-09 11:00:00]
              platform O 21.38 H 21.62 L 21.34 C 21.52 V 714
    DIFFERENT ... and 3 more (use --csv for all)
shown from 389 lines
== W3 done ==
```

Read back:
- FACT: one series, VIX 1h (MT5 symbol `VIX_F7`), `compared 228`, 8 bars DIFFERENT, the first at 9 Dec 05:00 UTC;
  the 5 shown are 05:00 to 09:00, 3 more are not shown. The platform's values are 0.2 to 0.25 BELOW MT5's.
  MT5's 05:00 bar is flat with volume 1. Clock AGREE, MISSING 0, SHIFTED 0. The file is the run of 23 Dec 02:20.
- MY READING, not proven: MT5's history of this contract begins at that flat bar; for those hours the platform
  holds the bars of the contract before the rename (a steady gap, far more ticks). A roll seam, not a feed fault.
- MY ARITHMETIC, not seen: `compared 228` is every hourly bar MT5 holds of the contract, under the 300 the tool
  asks for, so these 8 do not leave tonight; they leave when MT5 holds more than 300, about 30 Dec.
- A FAULT OF MINE the same hour: before this paste I wrote that the row "may turn GREEN by itself at the next
  run (about 02:14 UTC)". The paste says otherwise.
- Nothing was written. Leaving the bars or overwriting them from MT5 is his decision (OPEN TODAY 3.4).

## BLOCK U8 — WRITES (filed 2026-12-23 23:39 UTC; given 2026-12-24 12:55 UTC, after his word "merge" of 24 Dec and the merge; pasted back 24 Dec, about 13:27 UTC)

Updates the box from 5.295 to 5.296 (the alert says where a RED is going; words only). It RESTARTS `app` AND
`sweeper` together and nothing else. It reads the branch and the running version itself and stops when one is
not what it expects; after the pull it stops unless `app/version.py` says 5.296. No schema change. Tried on the
stand-in: the good path, a box on 5.294, a wrong branch, a build that fails, a pull that did not bring 5.296.
NOT tried there: Postgres, a real restart, a real Telegram send. It hides: lines cut at 470 characters, at most
46 lines of part 2, Traceback as a count.

Correct output: `app 5.296  sweeper 5.296`; `watchers 20`; the channel line with `told now: 1 recipient(s)`; a
line `outlook of mt5_outside_witness | …` (MAY CLEAR BY ITSELF while the stored counts read 43 → 27 → 7 → 1; NOT
KNOWN once a report repeats 1); `sweep_cadence` may read UNKNOWN; Traceback 0 and 0; `alert step failed: 0`;
the last line `== U8 done ==`. After the first sweep ends: one `message … UPDATE SENT | to the server channel`,
and on his Telegram "STILL RED, GETTING BETTER" or "STILL RED, NEW EVIDENCE" with the lines Outlook and Evidence.

```bash
cd /srv/brotherbot && echo "== U8: update the box to 5.296 (RESTARTS app AND sweeper together; nothing else) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.295" ] || [ "$v" = "5.296" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.296"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the watchers, the channel and the RED alerts --" ; docker compose exec -T app python -c $'import json,time\nfrom collections import Counter\nfrom app.database import SessionLocal\nfrom app.models.platform import AlertMessage, EngineeringCheck, SystemSetting, WatcherAlert\nfrom app.services import watcher_alerts as W\ndb = SessionLocal()\ntry:\n    rows = db.query(EngineeringCheck).order_by(EngineeringCheck.name).all()\n    c = Counter(r.status for r in rows)\n    print("watchers", len(rows), "·", "  ".join(k + " " + str(c[k]) for k in ("GREEN", "AMBER", "RED", "UNKNOWN") if c[k]))\n    for r in rows:\n        if r.status != "GREEN" or r.name in ("alert_delivery", "snapshot_writers"):\n            print("  ", r.name, "|", r.status, "| ran", str(r.last_run_at)[:19], "|", str(r.detail or "")[:330])\n    ch = W.operator_channel()\n    print("admins with a bot of their own:", len(W.recipients(db)), "of", len(W.admins(db)), "· the server channel:", "NONE in the environment" if ch is None else "from " + ch.source, "· told now:", len(W.audience(db)), "recipient(s)")\n    s = db.query(SystemSetting).filter_by(key=W.STATE_KEY).first()\n    print("the alert step reports:", "NO ROW YET" if s is None else str(s.value)[:300])\n    print("table watcher_alerts", db.query(WatcherAlert).count(), "rows · table alert_messages", db.query(AlertMessage).count(), "rows")\n    for name in sorted(W.DIAGNOSERS):\n        o = W.outlook(db, name, W.utcnow())\n        print("outlook of", name, "|", "NO READING (not RED in its newest report, or nothing stored)" if o is None else o["text"][:300] + " | " + o["evidence"])\n    for a in db.query(WatcherAlert).order_by(WatcherAlert.id.desc()).limit(8).all():\n        print("   alert", a.id, a.watcher, a.state, "| RED since", str(a.opened_at)[:16], "| incident", a.incident_public_id or "none", "| reminders", a.reminders or 0, "| acknowledged", "yes" if a.acked_at else "no")\n    for m in db.query(AlertMessage).order_by(AlertMessage.id.desc()).limit(8).all():\n        print("   message", m.id, m.kind, m.state, "| to", "the server channel" if m.user_id == W.CHANNEL_ID else "admin " + str(m.user_id), "| tries", m.attempts or 0, "|", str(m.created_at)[:16], "|", str(m.last_error or "")[:120])\nfinally:\n    db.close()' < /dev/null 2>&1 | cut -c1-470 | tail -n 46 ; echo "Traceback lines since the restart: app $(docker compose logs --since 5m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 5m sweeper 2>&1 < /dev/null | grep -acF Traceback)   alert step failed: $(docker compose logs --since 5m sweeper 2>&1 < /dev/null | grep -acF 'alert step failed')" ; echo "== U8 done ==" ; }
```

## BLOCK C0 — READ-ONLY (Care, another window's build in its own repository; given 24 Dec about 00:36 UTC, extended 00:41; pasted back, box clock 24 Dec 00:45:25 UTC)

His words with the paste: "care system did not finish yet but you can make live. what i need to add
https://dash.cloudflare.com/ tell me step by step also my sisgnalmash should not have any problem."

```bash
echo "== C0: is the box free for Care (READ-ONLY) =="; date -u +"%F %T UTC"; echo "-- port 5300 (expect: free) --"; if command -v ss >/dev/null; then ss -ltn | grep -E ':5300\b' || echo free; else echo "NOT KNOWN: ss is not installed"; fi; echo "-- who serves 80 and 443 --"; systemctl is-active nginx 2>&1; docker ps --format '{{.Names}} {{.Ports}}' | grep -E ':(80|443)->' || echo "no container publishes 80 or 443"; echo "-- compose projects (expect: no care) --"; docker compose ls; echo "-- nginx sites (expect: no care file) --"; ls /etc/nginx/sites-enabled/ 2>&1; echo "-- /srv/care (expect: No such file) --"; ls -ld /srv/care 2>&1; echo "-- DNS --"; getent hosts care.signalmesh.dev >/dev/null && echo "DNS record exists" || echo "no DNS record yet"; echo "-- can the platform checkout still pull, now its repository is private --"; git -C /srv/brotherbot remote get-url origin | sed -E 's#(://)[^@/]*@#\1***@#; s#(github\.com[:/]).*#\1...#'; GIT_TERMINAL_PROMPT=0 timeout 25 git -C /srv/brotherbot ls-remote --heads origin claude/quirky-davinci-8wvfxd >/dev/null 2>&1 && echo "PULL WORKS" || echo "PULL REFUSED"; echo "-- disk, memory --"; df -h /srv | tail -1; free -m | sed -n 2p; echo "== C0 done =="
```

```text
== C0: is the box free for Care (READ-ONLY) ==
2026-12-24 00:45:25 UTC
-- port 5300 (expect: free) --
free
-- who serves 80 and 443 --
active
no container publishes 80 or 443
-- compose projects (expect: no care) --
NAME                  STATUS              CONFIG FILES
balispa               running(1)          /home/shyam/balispa/docker-compose.yml
brotherbot            running(6)          /srv/brotherbot/docker-compose.yml,/srv/brotherbot/docker-compose.override.yml
lokaldowoz            running(3)          /home/shyam/LokalnyDowoz-project/lokaldowoz/docker-compose.yml
signalmesh-terminal   running(1)          /srv/signalmesh-terminal/docker-compose.yml
taksunuspa            running(2)          /home/shyam/taksunuspa/docker-compose.yml
-- nginx sites (expect: no care file) --
00-lokalnydowoz.pl      balispa               chat.signalmesh.dev  sniper
account.signalmesh.dev  brain.signalmesh.dev  default              status.signalmesh.dev
ai.signalmesh.dev       brotherbot            shop.signalmesh.dev
-- /srv/care (expect: No such file) --
ls: cannot access '/srv/care': No such file or directory
-- DNS --
no DNS record yet
-- can the platform checkout still pull, now its repository is private --
git@github.com:...
PULL WORKS
-- disk, memory --
/dev/sda1       193G  113G   81G  59% /
Mem:           11960        4827        3023         233        4665        7132
== C0 done ==
```

Read back (2026-12-24 01:12 UTC):
- Port 5300 free; nginx on the host serves 80 and 443 and no container publishes them (so this box's override
  leaves Caddy out, as the Care runbook assumed); no compose project `care`, no nginx file for it, no `/srv/care`,
  no DNS record.
- **This repository went private on 24 Dec and the box still pulls:** the checkout's address is the SSH form and
  `ls-remote` answered — `PULL WORKS`. U8 is not blocked by the change.
- Memory available 7132 MB of 11960; disk 81 G free. The Care containers used about 210 MB together at rest in
  my container (web 79, db 67, worker 58, redis 7, backup 1): MEASURED THERE, not on the box.
- Seen for the first time in a paste of this window: a compose project `signalmesh-terminal` and `taksunuspa`
  on this same box. Nothing was changed.

## BLOCK K1 — WRITES only under /srv/care (filed 2026-12-24 01:12 UTC; given the same hour; pasted back, box clock 24 Dec 11:21:49 UTC)

Makes the three folders and a read-only deploy key for the private Care repository and prints the PUBLIC half
(a public key is not a secret). It stops when `/srv/care` exists. It touches no container, no nginx file, no
other project. Tried in my container: the folder part and the stop on a second run. NOT tried: the key line
(`ssh-keygen` is not installed there) and `sudo` asking for a password.

```bash
echo "== K1: folders and a read-only key for Care (WRITES only under /srv/care) =="; date -u +"%F %T UTC"; if [ -e /srv/care ]; then echo "STOP: /srv/care already exists, nothing done"; else sudo mkdir -p /srv/care/media /srv/care/backups /srv/care/.ssh && sudo chown -R "$(id -un):$(id -gn)" /srv/care && sudo chown 10001:10001 /srv/care/media && chmod 700 /srv/care/backups /srv/care/.ssh && ssh-keygen -q -t ed25519 -N '' -C care-deploy -f /srv/care/.ssh/care_deploy && ls -ld /srv/care /srv/care/media /srv/care/backups && echo "-- the PUBLIC key: this one line goes into GitHub --" && cat /srv/care/.ssh/care_deploy.pub; fi; echo "== K1 done =="
```

### K1 — his paste (read 2026-12-24 11:23 UTC)

```text
== K1: folders and a read-only key for Care (WRITES only under /srv/care) ==
2026-12-24 11:21:49 UTC
[sudo] password for shyam:
drwxr-xr-x 5 shyam shyam 4096 Dec 24 12:21 /srv/care
drwx------ 2 shyam shyam 4096 Dec 24 12:21 /srv/care/backups
drwxr-xr-x 2 10001 10001 4096 Dec 24 12:21 /srv/care/media
-- the PUBLIC key: this one line goes into GitHub --
ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIPfsbW1wSpWv4qwkJBJnefIRtVD30PZamStwVPRdjcBW care-deploy
== K1 done ==
```

Read back: every line as expected (the key line, not tried here, worked). With it he pasted the Cloudflare row:
`care.signalmesh.dev`, type A, DNS only, TTL Auto — the record exists by his paste; resolving it from the box is
NOT SEEN. Whether the public key was added in GitHub as a deploy key: NOT SAID; K2 asks GitHub itself and stops
if it is refused.

## BLOCK K2 — WRITES only under /srv/care, starts nothing (filed 2026-12-24 11:23 UTC; given the same hour; paste-back: NOT YET)

Asks GitHub whether the deploy key is accepted and stops if not; asks him for the sign-in e-mail on the terminal
(so the address is in no chat and no document); clones the Care branch; writes `.env` (mode 600) with three
generated secrets, and copies the platform's own Brevo key and sender address from `/srv/brotherbot/.env`
without printing them. It prints SET or EMPTY for each name, never a value, and says whether the head is
`17ab94a`, the version checked here. It starts no container and touches no other project. Tried on a stand-in:
key refused, a bad e-mail, the good path, a second run (stops), no secret in the output. NOT tried: a real SSH
clone from GitHub, the box's real `.env`.

Correct output: `head 17ab94a = the version that was checked`; SECRET_KEY, POSTGRES_PASSWORD, ADMIN_EMAIL,
TELEGRAM_WEBHOOK_SECRET `SET`; BREVO_API_KEY `SET` if the platform mails through Brevo (EMPTY = nobody can sign
in to Care until a key is put there); the Telegram, Twilio and WhatsApp names `EMPTY` for now; `compose file
reads OK`; `== K2 done ==`.

```bash
echo "== K2: clone Care and write its settings file (WRITES only under /srv/care; starts nothing) =="; date -u +"%F %T UTC"; WANT=17ab94a; K='ssh -i /srv/care/.ssh/care_deploy -o IdentitiesOnly=yes -o BatchMode=yes'; if [ -e /srv/care/app ]; then echo "STOP: /srv/care/app already exists, nothing done"; elif ! GIT_SSH_COMMAND="$K" timeout 40 git ls-remote git@github.com:sabuj14eu/care.git claude/nifty-ptolemy-tzxhw0 >/dev/null 2>&1; then echo "STOP: GitHub refused the key. Add the public key under sabuj14eu/care - Settings - Deploy keys, then run this again"; else read -r -p "Your e-mail for signing in to Care: " ADMIN; case "$ADMIN" in *@*.*) GIT_SSH_COMMAND="$K" git clone -q git@github.com:sabuj14eu/care.git /srv/care/app && cd /srv/care/app && git config core.sshCommand "$K" && cp .env.example .env && chmod 600 .env && B=$(grep -E '^BB_BREVO_API_KEY=' /srv/brotherbot/.env 2>/dev/null | head -1 | cut -d= -f2- | tr -d '"\r ') ; F=$(grep -E '^BB_EMAIL_FROM=' /srv/brotherbot/.env 2>/dev/null | head -1 | cut -d= -f2- | tr -d '"\r' | sed -E 's/.*<([^>]+)>.*/\1/' | tr -d ' '); sed -i "s|^SECRET_KEY=.*|SECRET_KEY=$(openssl rand -hex 32)|; s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$(openssl rand -hex 24)|; s|^TELEGRAM_WEBHOOK_SECRET=.*|TELEGRAM_WEBHOOK_SECRET=$(openssl rand -hex 24)|; s|^ADMIN_EMAIL=.*|ADMIN_EMAIL=$ADMIN|; s|^BREVO_API_KEY=.*|BREVO_API_KEY=$B|" .env; case "$F" in *@*) sed -i "s|^MAIL_FROM=.*|MAIL_FROM=$F|" .env;; esac; echo "-- the checkout --"; git status -sb | head -1; H=$(git rev-parse --short HEAD); [ "$H" = "$WANT" ] && echo "head $H = the version that was checked" || echo "ATTENTION: head $H is NOT the checked version $WANT"; echo "-- the settings file (SET or EMPTY, never a value) --"; ls -l .env | cut -d' ' -f1,3,4; for n in SECRET_KEY POSTGRES_PASSWORD ADMIN_EMAIL BREVO_API_KEY MAIL_FROM TELEGRAM_BOT_TOKEN TELEGRAM_BOT_USERNAME TELEGRAM_WEBHOOK_SECRET TWILIO_ACCOUNT_SID TWILIO_AUTH_TOKEN TWILIO_FROM_NUMBER WHATSAPP_TOKEN; do grep -qE "^$n=.+" .env && echo "$n SET" || echo "$n EMPTY"; done; docker compose config -q && echo "compose file reads OK";; *) echo "STOP: that is not an e-mail address, nothing done";; esac; fi; echo "== K2 done =="
```

### K2 — what happened (read 2026-12-24 11:32 UTC): A FAULT IN MY BLOCK, found by his paste

He ran K2 twice (box clock 11:27:12 and 11:31:11 UTC); both times: `STOP: GitHub refused the key. …`. Between
the runs he added the deploy key in GitHub (his paste: "care-deploy · SHA256:Skd8QwUlb2EvZy5VLlP4cxIMxjqeMmqYmMKHVtmohCQ ·
Never used — Read-only"; I computed the same fingerprint from the K1 public key). Then the read-only K2a
(`ssh -i /srv/care/.ssh/care_deploy -o IdentitiesOnly=yes -o BatchMode=yes -T git@github.com`), 11:31:39 UTC:

```text
-rw------- 1 shyam shyam 399 Dec 24 12:21 care_deploy
-rw-r--r-- 1 shyam shyam  93 Dec 24 12:21 care_deploy.pub
Hi sabuj14eu/Sniper-System! You've successfully authenticated, but GitHub does not provide shell access.
```

FACT: with the Care key named on the command line, GitHub greeted the PLATFORM's key. So the box's own SSH
settings (its config file or its agent: NOT SEEN which) offer the platform's key first, and that key cannot read
the Care repository. My K2 said "GitHub refused the key" — WRONG WORDS: GitHub was never shown the Care key.
`-i` adds a key; it does not make it the only one. Nothing was written by either run.

## BLOCK K2, second form (filed 2026-12-24 11:32 UTC; given the same hour; paste-back: NOT YET)

The same block with SSH told to read no settings file and no agent (`-F /dev/null`, `IdentityAgent=none`), so
only the Care key is offered; the same command is stored as the checkout's `core.sshCommand` for later pulls.
When GitHub still does not open the repository it prints SSH's own two last lines instead of a guess. Tried on
the stand-in as before. NOT tried: the SSH flags themselves (no `ssh` in my container).

```bash
echo "== K2 (second form): clone Care and write its settings file (WRITES only under /srv/care; starts nothing) =="; date -u +"%F %T UTC"; WANT=17ab94a; K='ssh -F /dev/null -i /srv/care/.ssh/care_deploy -o IdentitiesOnly=yes -o IdentityAgent=none -o BatchMode=yes'; if [ -e /srv/care/app ]; then echo "STOP: /srv/care/app already exists, nothing done"; elif ! GIT_SSH_COMMAND="$K" timeout 40 git ls-remote git@github.com:sabuj14eu/care.git claude/nifty-ptolemy-tzxhw0 >/dev/null 2>&1; then echo "STOP: with the Care key alone GitHub did not open the Care repository. It says:"; $K -T git@github.com 2>&1 | tail -2 | cut -c1-160; else read -r -p "Your e-mail for signing in to Care: " ADMIN; case "$ADMIN" in *@*.*) GIT_SSH_COMMAND="$K" git clone -q git@github.com:sabuj14eu/care.git /srv/care/app && cd /srv/care/app && git config core.sshCommand "$K" && cp .env.example .env && chmod 600 .env && B=$(grep -E '^BB_BREVO_API_KEY=' /srv/brotherbot/.env 2>/dev/null | head -1 | cut -d= -f2- | tr -d '"\r ') ; F=$(grep -E '^BB_EMAIL_FROM=' /srv/brotherbot/.env 2>/dev/null | head -1 | cut -d= -f2- | tr -d '"\r' | sed -E 's/.*<([^>]+)>.*/\1/' | tr -d ' '); sed -i "s|^SECRET_KEY=.*|SECRET_KEY=$(openssl rand -hex 32)|; s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$(openssl rand -hex 24)|; s|^TELEGRAM_WEBHOOK_SECRET=.*|TELEGRAM_WEBHOOK_SECRET=$(openssl rand -hex 24)|; s|^ADMIN_EMAIL=.*|ADMIN_EMAIL=$ADMIN|; s|^BREVO_API_KEY=.*|BREVO_API_KEY=$B|" .env; case "$F" in *@*) sed -i "s|^MAIL_FROM=.*|MAIL_FROM=$F|" .env;; esac; echo "-- the checkout --"; git status -sb | head -1; H=$(git rev-parse --short HEAD); [ "$H" = "$WANT" ] && echo "head $H = the version that was checked" || echo "ATTENTION: head $H is NOT the checked version $WANT"; echo "-- the settings file (SET or EMPTY, never a value) --"; ls -l .env | cut -d' ' -f1,3,4; for n in SECRET_KEY POSTGRES_PASSWORD ADMIN_EMAIL BREVO_API_KEY MAIL_FROM TELEGRAM_BOT_TOKEN TELEGRAM_BOT_USERNAME TELEGRAM_WEBHOOK_SECRET TWILIO_ACCOUNT_SID TWILIO_AUTH_TOKEN TWILIO_FROM_NUMBER WHATSAPP_TOKEN; do grep -qE "^$n=.+" .env && echo "$n SET" || echo "$n EMPTY"; done; docker compose config -q && echo "compose file reads OK";; *) echo "STOP: that is not an e-mail address, nothing done";; esac; fi; echo "== K2 done =="
```

### K2, second form — his paste (box clock 24 Dec 11:32:57 UTC; read 2026-12-24 11:34 UTC; his words: "crazy sir")

```text
STOP: with the Care key alone GitHub did not open the Care repository. It says:
Hi sabuj14eu/Sniper-System! You've successfully authenticated, but GitHub does not provide shell access.
```

FACT: with no SSH settings file, no agent and only the Care key offered, GitHub still greets "Sniper-System".
MY SECOND WRONG DIAGNOSIS in a row: "the box's SSH offered the platform's key first" (the section above) is NOT
shown by this paste and is most likely false. READING NOW, not proven until he looks: GitHub names the
repository a deploy key belongs to, and a deploy key belongs to exactly one — so the Care key sits on the
`Sniper-System` repository's deploy-key page, not on `care`'s (he had been in that repository's settings the
same night to make it private). Asked of him: look at both pages; move the key. Nothing was written on the box.

## BLOCK K2c — READ-ONLY (given 24 Dec about 11:38 UTC after a fourth identical stop at 11:37:40; pasted back, box clock 11:39:37 UTC)

```bash
echo "== K2c: which key SSH offers and which key GitHub accepts (READ-ONLY) =="; date -u +"%F %T UTC"; echo "-- the Care key on the box (public half, then private half: the two must be equal) --"; ssh-keygen -lf /srv/care/.ssh/care_deploy.pub; ssh-keygen -lf /srv/care/.ssh/care_deploy; echo "-- what SSH does with the Care key alone --"; timeout 40 ssh -v -F /dev/null -i /srv/care/.ssh/care_deploy -o IdentitiesOnly=yes -o IdentityAgent=none -o BatchMode=yes -T git@github.com 2>&1 | grep -E "identity file|Offering public key|Server accepts key|Authenticated to|^Hi |Permission denied" | cut -c1-170; echo "-- does that key open each repository --"; for r in care Sniper-System; do GIT_SSH_COMMAND='ssh -F /dev/null -i /srv/care/.ssh/care_deploy -o IdentitiesOnly=yes -o IdentityAgent=none -o BatchMode=yes' timeout 40 git ls-remote git@github.com:sabuj14eu/$r.git HEAD >/dev/null 2>&1 && echo "$r: OPENS" || echo "$r: refused"; done; echo "== K2c done =="
```

```text
256 SHA256:Skd8QwUlb2EvZy5VLlP4cxIMxjqeMmqYmMKHVtmohCQ care-deploy (ED25519)
256 SHA256:Skd8QwUlb2EvZy5VLlP4cxIMxjqeMmqYmMKHVtmohCQ care-deploy (ED25519)
debug1: Offering public key: /srv/care/.ssh/care_deploy ED25519 SHA256:Skd8QwUlb2EvZy5VLlP4cxIMxjqeMmqYmMKHVtmohCQ explicit
debug1: Server accepts key: /srv/care/.ssh/care_deploy ED25519 SHA256:Skd8QwUlb2EvZy5VLlP4cxIMxjqeMmqYmMKHVtmohCQ explicit
Hi sabuj14eu/Sniper-System! You've successfully authenticated, but GitHub does not provide shell access.
care: refused
Sniper-System: OPENS
```

SEEN (2026-12-24 11:40 UTC): the Care key itself is offered and accepted, it OPENS `Sniper-System` and is refused by
`care`. So the key is saved as a deploy key of THIS repository, not of `care`. His words with it: "only one ssh
key i set and allow mark" — read as: one key added, and "Allow write access" ticked (his earlier paste of the
page said "Read-only": which is true now is NOT SEEN). If it is ticked, a key that lives on the Care folder can
write to the trading platform's repository until it is deleted there. Asked: delete it on this repository's
page, add it on `care`'s page without write access, run K2 (second form) again. The platform's own pull does
not use this key (it worked at 00:45 UTC, eleven hours before the key existed).

### K2, second form — fifth run, his paste (box clock 24 Dec 11:44:29 UTC; read 2026-12-24 11:47 UTC)

```text
-- the checkout --
## claude/nifty-ptolemy-tzxhw0...origin/claude/nifty-ptolemy-tzxhw0
head 17ab94a = the version that was checked
-- the settings file (SET or EMPTY, never a value) --
-rw------- shyam shyam
SECRET_KEY SET
POSTGRES_PASSWORD SET
ADMIN_EMAIL SET
BREVO_API_KEY SET
MAIL_FROM SET
TELEGRAM_BOT_TOKEN EMPTY
TELEGRAM_BOT_USERNAME EMPTY
TELEGRAM_WEBHOOK_SECRET SET
TWILIO_ACCOUNT_SID EMPTY
TWILIO_AUTH_TOKEN EMPTY
TWILIO_FROM_NUMBER EMPTY
WHATSAPP_TOKEN EMPTY
compose file reads OK
== K2 done ==
```

Read back: every line as the block said. So the key now opens `care` (he moved it). Care is cloned at
`17ab94a` in `/srv/care/app`; its settings file exists, mode 600; the Brevo key was copied from the platform's
file (so the platform mails through Brevo: SEEN by this). Nothing is running. Whether the key was DELETED from
this repository: NOT SEEN — K3 asks GitHub and says so. (The prompt line with his address is left out here.)

## BLOCK K3 — WRITES: builds and starts the compose project `care` (filed 2026-12-24 11:47 UTC; given the same hour; pasted back, box clock 24 Dec 11:48:28 UTC)

It stops unless the checkout is at `17ab94a` and port 5300 is free. It asks GitHub whether the Care key still
opens this repository. It lists the other compose projects before and after. Then `docker compose up -d --build`
in `/srv/care/app` only, waits up to two minutes for the worker's first tick, and prints the six services, the
migrations, the login page's code on the box itself, `/healthz`, Traceback counts and memory. No nginx file, no
certificate, no other project. Every profile starts in DEMO, and there is none yet: nothing can be sent to anybody.
Tried in my container on the scratch copy (cached image): all lines. NOT tried: a cold build on the box, the
key line over real SSH (its three answers were tried with a stand-in `git`).

```bash
echo "== K3: build and start Care (compose project care only; no other project is touched) =="; date -u +"%F %T UTC"; if ! cd /srv/care/app 2>/dev/null; then echo "STOP: /srv/care/app is not there"; elif [ "$(git rev-parse --short HEAD)" != "17ab94a" ]; then echo "STOP: head is $(git rev-parse --short HEAD), not the checked 17ab94a"; elif ss -ltn | grep -qE ':5300\b' && ! docker compose ls | grep -q '^care '; then echo "STOP: port 5300 is taken by something else"; else echo "-- the Care key and the trading repository (expect: refused) --"; E=$(GIT_SSH_COMMAND="$(git config core.sshCommand)" timeout 40 git ls-remote git@github.com:sabuj14eu/Sniper-System.git HEAD 2>&1 >/dev/null) && echo "STILL OPENS Sniper-System: delete care-deploy on that repository" || { echo "$E" | grep -qiE "not found|access rights|denied" && echo "refused, as it should be" || echo "NOT KNOWN: $(echo "$E" | tail -1 | cut -c1-120)"; }; echo "-- the other projects BEFORE --"; docker compose ls | grep -v '^care ' | awk '{print $1, $2}'; echo "-- build and start (a few minutes) --"; docker compose up -d --build --quiet-pull 2>&1 | tail -n 12 | cut -c1-150; echo "-- waiting for the worker's first tick --"; for i in $(seq 1 24); do curl -s -m 5 http://127.0.0.1:5300/healthz | grep -q '"worker_ok":true' && break; sleep 5; done; docker compose ps -a --format '{{.Service}}  {{.Status}}'; echo "-- migrate --"; docker compose logs --no-log-prefix --tail 4 migrate 2>&1 | sed -E 's/(admin: ).*/\1(set)/' | cut -c1-150; echo "-- worker --"; docker compose logs --no-log-prefix --tail 3 worker 2>&1 | cut -c1-150; echo "-- answers on the box itself --"; curl -s -m 10 -o /dev/null -w 'login=%{http_code}\n' http://127.0.0.1:5300/login; curl -s -m 10 http://127.0.0.1:5300/healthz; echo; echo "Traceback lines: web $(docker compose logs web 2>&1 | grep -c Traceback)  worker $(docker compose logs worker 2>&1 | grep -c Traceback)"; echo "-- the other projects AFTER (must equal BEFORE) --"; docker compose ls | grep -v '^care ' | awk '{print $1, $2}'; free -m | sed -n 2p; fi; echo "== K3 done =="
```

### K3 — his paste, the lines that carry facts (read 2026-12-24 11:52 UTC)

```text
-- the Care key and the trading repository (expect: refused) --
refused, as it should be
-- the other projects BEFORE --
balispa running(1) · brotherbot running(6) · lokaldowoz running(3) · signalmesh-terminal running(1) · taksunuspa running(2)
backup  Up 16 seconds · db  Up 27 seconds (healthy) · migrate  Exited (0) 9 seconds ago · redis  Up 27 seconds (healthy) · web  Up 8 seconds · worker  Up 8 seconds
INFO  [alembic.runtime.migration] Running upgrade  -> 0001, initial schema
INFO  [alembic.runtime.migration] Running upgrade 0001 -> 0002, Family profiles: …
policies ok; admin: (set)
2026-12-24 11:49:59,489 INFO care.worker worker started
login=200
{"worker_ok":true,"worker_age_s":7}
Traceback lines: web 0  worker 0
-- the other projects AFTER (must equal BEFORE) --
balispa running(1) · brotherbot running(6) · lokaldowoz running(3) · signalmesh-terminal running(1) · taksunuspa running(2)
Mem:           11960        5490        1614         254        5432        6469
```

Read back: every line as the block said. Care RUNS on the box (port 5300, loopback only) at `17ab94a`; the
Care key no longer opens this repository; the five other projects read the same before and after; memory
available 6469 MB (7132 before). Not reachable from outside yet: no nginx file, no certificate.

## BLOCK K4 — WRITES one nginx file and asks for a certificate (filed 2026-12-24 11:52 UTC; given the same hour; pasted back, box clock 24 Dec 11:56:56 UTC)

It stops, having done nothing, when: a Care nginx file exists · certbot is missing · the name has no DNS answer
on the box or points elsewhere · Care does not answer on 5300. Then it copies the repository's HTTP-only nginx
file, runs `nginx -t`, and **when that fails takes the file out again and does not reload**; when it passes:
reload, certbot for this one name, `nginx -t` again. It asks two existing sites for their status code before
and after. Tried on a stand-in: no DNS, a foreign address, `nginx -t` failing (file removed, no reload), the
good path, a second run. NOT tried: real nginx, real certbot, `sudo` on the box.

```bash
echo "== K4: web address and certificate for Care (WRITES one nginx file; reloads nginx only after nginx -t passes) =="; date -u +"%F %T UTC"; N=care.signalmesh.dev; A=$(getent hosts $N | awk '{print $1}' | head -1); if [ -e /etc/nginx/sites-enabled/$N ] || [ -e /etc/nginx/sites-available/$N ]; then echo "STOP: an nginx file for $N already exists, nothing done"; elif ! command -v certbot >/dev/null; then echo "STOP: certbot is not installed, nothing done"; elif [ -z "$A" ]; then echo "STOP: $N has no DNS answer on this box yet, nothing done"; elif ! ip -4 -o addr show scope global | grep -q " $A/"; then echo "STOP: $N does not point to this box's own address, nothing done"; elif ! curl -s -m 10 http://127.0.0.1:5300/healthz | grep -q '"worker_ok":true'; then echo "STOP: Care does not answer on port 5300, nothing done"; else P() { for h in status.signalmesh.dev brain.signalmesh.dev; do printf '%s=%s ' $h "$(curl -s -m 10 -o /dev/null -w '%{http_code}' https://$h/)"; done; echo; }; echo "-- two existing sites BEFORE --"; P; sudo cp /srv/care/app/deploy/nginx/$N.conf /etc/nginx/sites-available/$N && sudo ln -s /etc/nginx/sites-available/$N /etc/nginx/sites-enabled/$N; if ! sudo nginx -t 2>&1 | tail -n 2 | tee /dev/stderr | grep -q "test is successful"; then sudo rm -f /etc/nginx/sites-enabled/$N /etc/nginx/sites-available/$N; echo "STOP: nginx -t failed; the Care file was taken out again and nginx was NOT reloaded. nginx -t now:"; sudo nginx -t 2>&1 | tail -n 1; else sudo systemctl reload nginx; echo "-- plain http through nginx (expect 200) --"; curl -s -m 10 -o /dev/null -w 'http login=%{http_code}\n' http://$N/login; echo "-- certificate --"; sudo certbot --nginx -d $N --redirect -n 2>&1 | tail -n 6 | cut -c1-160; sudo nginx -t 2>&1 | tail -n 1; systemctl is-active nginx; echo "-- https (expect 200 and worker_ok true) --"; curl -s -m 15 -o /dev/null -w 'https login=%{http_code}\n' https://$N/login; curl -s -m 15 https://$N/healthz; echo; curl -s -m 10 -o /dev/null -w 'http now=%{http_code} (expect 301)\n' http://$N/login; echo "-- two existing sites AFTER (must equal BEFORE) --"; P; fi; unset -f P; fi; echo "== K4 done =="
```

### K4 — his paste (read 2026-12-24 12:01 UTC; his words: "so all work done sir")

```text
-- two existing sites BEFORE --
status.signalmesh.dev=200 brain.signalmesh.dev=404
nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
nginx: configuration file /etc/nginx/nginx.conf test is successful
-- plain http through nginx (expect 200) --
http login=404
-- certificate --
(the last six lines of certbot: its donation notice only)
nginx: configuration file /etc/nginx/nginx.conf test is successful
active
-- https (expect 200 and worker_ok true) --
https login=200
{"worker_ok":true,"worker_age_s":5}
http now=301 (expect 301)
-- two existing sites AFTER (must equal BEFORE) --
status.signalmesh.dev=200 brain.signalmesh.dev=404
```

Read back: `care.signalmesh.dev` answers over HTTPS with a certificate `curl` accepts (it was not told to skip
the check), `/healthz` says the worker ticks, plain HTTP redirects, nginx tests clean and is active, and the two
other sites read the same before and after.
- ONE LINE NOT AS EXPECTED: `http login=404` right after the reload, where the block said 200. Cause NOT KNOWN;
  my reading: the request was sent in the same second as the reload and an old nginx worker answered it from
  another site. A fault of the block (no pause after the reload). Seconds later the same address answered 301
  and 200 over HTTPS.
- A FAULT OF THE BLOCK: six lines of certbot were too few; they show its notice, not its success line. The
  certificate is shown by the HTTPS answer instead.
- NOT "all work done": nobody has signed in yet (the first real e-mail of this system: NOT SEEN), no Telegram
  bot, no family profile, nothing live.

## BLOCK K5 — WRITES two lines of Care's settings file and restarts Care only (filed 2026-12-24 12:01 UTC; given the same hour; pasted back 24 Dec about 12:31 UTC)

He pastes the token of a NEW bot at a hidden prompt, so it is in no chat and no document. The block stops,
having done nothing, when: a token is already set · the text is not a token · the token is found in a trading
project's settings file · Telegram does not accept it · the bot already has a webhook elsewhere (so another
program uses it). Then it writes the token and the username Telegram reports, restarts Care, registers the
webhook and prints what Telegram says. The token is passed to `curl` on standard input, never on a command line.
Tried on a stand-in: every stop, the good path, a second run, and that the token is in no output line.
NOT tried: the real Telegram API, a real restart.

```bash
echo "== K5: connect a NEW Telegram bot to Care (WRITES two lines of /srv/care/app/.env; restarts Care only) =="; date -u +"%F %T UTC"; if ! cd /srv/care/app 2>/dev/null; then echo "STOP: /srv/care/app is not there"; elif grep -qE '^TELEGRAM_BOT_TOKEN=.+' .env; then echo "STOP: a bot token is already set, nothing done"; else read -r -s -p "Paste the token of the NEW bot (it stays hidden), then Enter: " T; echo; if ! [[ "$T" =~ ^[0-9]{6,}:[A-Za-z0-9_-]{30,}$ ]]; then echo "STOP: that does not look like a bot token, nothing done"; elif cat /srv/brotherbot/.env /home/shyam/brain-v2/.env /home/shyam/brain-v2/brain/.env /home/shyam/brother_sniper_v7/.env 2>/dev/null | grep -qF -f <(printf '%s\n' "$T"); then echo "STOP: this token is already used by a trading project. Care needs a bot of its own, nothing done"; else M=$(curl -s -m 15 -K - <<< "url = https://api.telegram.org/bot$T/getMe"); U=$(echo "$M" | grep -o '"username":"[^"]*"' | cut -d'"' -f4); W=$(curl -s -m 15 -K - <<< "url = https://api.telegram.org/bot$T/getWebhookInfo" | grep -o '"url":"[^"]*"' | cut -d'"' -f4); if ! echo "$M" | grep -q '"ok":true' || [ -z "$U" ]; then echo "STOP: Telegram does not accept this token, nothing done"; elif [ -n "$W" ]; then echo "STOP: bot @$U already has a webhook somewhere else, so another program uses it. Nothing done"; else echo "Telegram knows this bot as @$U"; sed -i "s|^TELEGRAM_BOT_TOKEN=.*|TELEGRAM_BOT_TOKEN=$T|; s|^TELEGRAM_BOT_USERNAME=.*|TELEGRAM_BOT_USERNAME=$U|" .env; for n in TELEGRAM_BOT_TOKEN TELEGRAM_BOT_USERNAME TELEGRAM_WEBHOOK_SECRET; do grep -qE "^$n=.+" .env && echo "$n SET" || echo "$n EMPTY"; done; echo "-- restart Care with the new settings --"; docker compose up -d 2>&1 | tail -n 4 | cut -c1-120; for i in $(seq 1 24); do sleep 5; curl -s -m 5 http://127.0.0.1:5300/healthz | grep -q '"worker_ok":true' && break; done; docker compose ps -a --format '{{.Service}}  {{.Status}}'; echo "-- register the webhook --"; docker compose exec -T web python -m app.cli telegram-webhook 2>&1 | tail -n 2 | cut -c1-160; echo "-- what Telegram says now --"; curl -s -m 15 -K - <<< "url = https://api.telegram.org/bot$T/getWebhookInfo" | grep -oE '"(url|pending_update_count|last_error_message)":("[^"]*"|[0-9]+)'; echo "-- Care --"; curl -s -m 10 https://care.signalmesh.dev/healthz; echo; echo "Traceback lines: web $(docker compose logs web 2>&1 | grep -c Traceback)  worker $(docker compose logs worker 2>&1 | grep -c Traceback)"; fi; fi; unset T M; fi; echo "== K5 done =="
```

### K5 — his paste (read 2026-12-24 12:33 UTC)

```text
Telegram knows this bot as @DattaFamilycarebot
TELEGRAM_BOT_TOKEN SET · TELEGRAM_BOT_USERNAME SET · TELEGRAM_WEBHOOK_SECRET SET
backup  Up 41 minutes · db  Up 41 minutes (healthy) · migrate  Exited (0) 6 seconds ago · redis  Up 41 minutes (healthy) · web  Up 6 seconds · worker  Up 6 seconds
webhook set for @DattaFamilycarebot -> https://care.signalmesh.dev/webhooks/telegram
"url":"https://care.signalmesh.dev/webhooks/telegram"
"pending_update_count":0
{"worker_ok":true,"worker_age_s":3}
Traceback lines: web 0  worker 0
```

Read back: every line as the block said; the first real call of this system to Telegram's service worked
(getMe, setWebhook, getWebhookInfo). A message TO a person: NOT SEEN (no phone is paired).
With it, his words: the sign-in page said the code is on its way, "Code - never come maybe that api expired".
So the system's first real e-mail did NOT arrive. Cause: NOT KNOWN — K6 reads it.

## BLOCK K6 — READ-ONLY, sends nothing (filed 2026-12-24 12:33 UTC; given the same hour; pasted back, box clock 24 Dec 12:35:02 UTC)

Prints: the sender address; the Brevo key's length and prefix and whether it equals the platform's (never the
key); which provider the platform itself mails through; Brevo's own answer to the key (`/v3/account`: status
code and error words only) and its list of allowed senders; Care's log lines about mail and sign-in. The key
goes to `curl` on standard input. Tried on a stand-in (a refused key, a sender list, no secret in the output).
NOT tried: Brevo itself (my network does not reach it).

```bash
echo "== K6: why the sign-in code did not come (READ-ONLY; sends nothing) =="; date -u +"%F %T UTC"; if ! cd /srv/care/app 2>/dev/null; then echo "STOP: /srv/care/app is not there"; else B=$(grep -E '^BREVO_API_KEY=' .env | cut -d= -f2-); PB=$(grep -E '^BB_BREVO_API_KEY=' /srv/brotherbot/.env 2>/dev/null | head -1 | cut -d= -f2- | tr -d '"\r '); echo "-- settings (no secret is printed) --"; echo "Care sends from: $(grep -E '^MAIL_FROM=' .env | cut -d= -f2-)"; echo "Care's Brevo key: length ${#B}, starts with xkeysib-: $(case "$B" in xkeysib-*) echo yes;; *) echo NO;; esac), same as the platform's: $([ -n "$B" ] && [ "$B" = "$PB" ] && echo yes || echo NO)"; echo "the platform mails through: $(grep -E '^BB_EMAIL_PROVIDER=' /srv/brotherbot/.env 2>/dev/null | cut -d= -f2- | tr -d '"\r' || true)"; echo "the platform sends from: $(grep -E '^BB_EMAIL_FROM=' /srv/brotherbot/.env 2>/dev/null | cut -d= -f2- | tr -d '"\r')"; Q() { printf 'url = "https://api.brevo.com/v3/%s"\nheader = "api-key: %s"\nheader = "accept: application/json"\n' "$1" "$B" | curl -s -m 20 -K - -w '\nHTTP %{http_code}\n'; }; echo "-- does Brevo accept the key --"; Q account | grep -oE '^HTTP [0-9]+|"(code|message)":"[^"]*"' | cut -c1-200; echo "-- the senders Brevo allows --"; Q senders | grep -oE '^HTTP [0-9]+|"email":"[^"]*"|"active":(true|false)|"(code|message)":"[^"]*"' | paste -sd' ' | cut -c1-400; echo "-- what Care logged about mail and sign-in since its last restart --"; docker compose logs --no-log-prefix web 2>&1 | grep -iE "OTP mail failed|care.email|brevo|/login|Traceback" | tail -n 8 | cut -c1-260; echo "(lines above: $(docker compose logs web 2>&1 | grep -ciE 'OTP mail failed'))  <- count of 'OTP mail failed'"; unset -f Q; unset B PB; fi; echo "== K6 done =="
```

### K6 — his paste (read 2026-12-24 12:39 UTC; his address and the caller's address left out)

```text
Care sends from: (his own address)
Care's Brevo key: length 467, starts with xkeysib-: yes, same as the platform's: yes
the platform mails through: brevo
the platform sends from: Brother Bot <(his own address)>
-- does Brevo accept the key --
"message":"Key not found" · "code":"unauthorized" · HTTP 401
-- what Care logged about mail and sign-in since its last restart --
2026-12-24 12:31:33,734 ERROR care.auth OTP mail failed: brevo HTTP 401: {"message":"Key not found","code":"unauthorized"}
```

And from Brevo's own key page (his paste): key "brotherbot" — Full access, Active, no expiry, last used
24 November 2026, ends `3Slb14`; key "brother" — Deactivated, last used 30 August 2026.

Read back:
- FACT: Brevo refuses what Care holds, and what Care holds is 467 characters long. A Brevo key is about 89.
- MY READING, not proven until K7: the platform's line carries more than the key (a comment or other text
  after it), and my K2 copied the whole line and deleted its spaces. **A fault of K2**: "everything after `=`"
  is not "the value". The platform itself may read its line correctly; whether ITS mail works is NOT SEEN
  (Brevo: last used 24 Nov).
- NOT "the api expired" by Brevo's page: an active key exists.

## BLOCK K7 — WRITES one line of Care's settings file and restarts Care, only when Brevo accepts the key (filed 2026-12-24 12:39 UTC; given the same hour; pasted back, box clock 24 Dec 12:40:16 UTC)

Reads the platform's line, prints its SHAPE (length, spaces, a `#`), takes the first word, says whether it ends
like the active key on Brevo's page, and asks Brevo. Only on HTTP 200 it writes that word as Care's key, lists
the allowed senders and restarts Care. On anything else it writes nothing. The platform's file is only read.
Tried on a stand-in: a line with a comment, a quoted line, a dead key; no secret in the output. NOT tried:
Brevo itself.

```bash
echo "== K7: give Care the clean Brevo key (WRITES one line of /srv/care/app/.env and restarts Care, only if Brevo accepts the key) =="; date -u +"%F %T UTC"; if ! cd /srv/care/app 2>/dev/null; then echo "STOP: /srv/care/app is not there"; else R=$(grep -E '^BB_BREVO_API_KEY=' /srv/brotherbot/.env | head -1 | cut -d= -f2- | tr -d '\r'); C=$(printf '%s' "$R" | sed -E 's/^[[:space:]]*"?//; s/[[:space:]"].*$//'); echo "-- the platform's line (shape only, no secret) --"; echo "whole value: ${#R} characters, spaces in it: $(printf '%s' "$R" | tr -cd ' ' | wc -c), a # in it: $(case "$R" in *'#'*) echo yes;; *) echo no;; esac)"; echo "first word of it: ${#C} characters, starts with xkeysib-: $(case "$C" in xkeysib-*) echo yes;; *) echo NO;; esac), ends like the ACTIVE key on Brevo's page (3Slb14): $(case "$C" in *3Slb14) echo yes;; *) echo NO;; esac)"; H=$(printf 'url = "https://api.brevo.com/v3/account"\nheader = "api-key: %s"\nheader = "accept: application/json"\n' "$C" | curl -s -m 20 -K - -o /dev/null -w '%{http_code}'); echo "Brevo's answer to that first word: HTTP $H"; if [ "$H" != "200" ]; then echo "STOP: Brevo does not accept it either. Nothing written. A new key is needed in Brevo"; else sed -i "s|^BREVO_API_KEY=.*|BREVO_API_KEY=$C|" .env; echo "Care's key now: length $(grep -E '^BREVO_API_KEY=' .env | cut -d= -f2- | tr -d '\n' | wc -c)"; echo "-- the senders Brevo allows (Care sends from $(grep -E '^MAIL_FROM=' .env | cut -d= -f2-)) --"; printf 'url = "https://api.brevo.com/v3/senders"\nheader = "api-key: %s"\nheader = "accept: application/json"\n' "$C" | curl -s -m 20 -K - | grep -oE '"email":"[^"]*"|"active":(true|false)' | paste -sd' ' | cut -c1-300; echo "-- restart Care --"; docker compose up -d 2>&1 | tail -n 3 | cut -c1-120; for i in $(seq 1 24); do sleep 5; curl -s -m 5 http://127.0.0.1:5300/healthz | grep -q '"worker_ok":true' && break; done; docker compose ps -a --format '{{.Service}}  {{.Status}}'; curl -s -m 10 https://care.signalmesh.dev/healthz; echo; fi; unset R C; fi; echo "== K7 done =="
```

### K7 — his paste (read 2026-12-24 12:42 UTC)

```text
whole value: 467 characters, spaces in it: 0, a # in it: no
first word of it: 467 characters, starts with xkeysib-: yes, ends like the ACTIVE key on Brevo's page (3Slb14): yes
Brevo's answer to that first word: HTTP 401
STOP: Brevo does not accept it either. Nothing written. A new key is needed in Brevo
```

Read back: **MY READING WAS WRONG AGAIN.** K2 copied the platform's value faithfully: the value in
`/srv/brotherbot/.env` itself is 467 characters with no space and no `#`, begins `xkeysib-`, ends like the
active key, and Brevo answers 401 to it. What the 378 extra characters are: NOT KNOWN (not looked at: it is a
secret's line). K7's own last sentence ("A new key is needed") was a guess too: found in the code only
afterwards — `mailer.active_route()` takes the admin form's DATABASE row before `.env`, so the key the platform
really mails with may not be this line at all.

## BLOCK K8 — reads the platform, WRITES Care's settings file only when Brevo accepts the key (filed 2026-12-24 12:42 UTC; given the same hour; pasted back 24 Dec, read 2026-12-24 12:50 UTC)

Asks the platform's own code which mail route it uses (`mailer.active_route()`, never the key) and for its
record of the last mail (`mailer.last_send()`, recipient masked by the platform); takes the key that route
really uses (`mailer.active_brevo_key()`, into a shell variable, never printed) and asks Brevo. On HTTP 200 it
writes that key and the route's sender address into Care's file and restarts Care. Otherwise it asks him for a
NEW key at a hidden prompt, asks Brevo again, and writes only on 200. The platform is only read. Tried on a
stand-in that runs this repository's real `mailer` code: key accepted · refused then a good key pasted ·
refused and a bad key pasted (nothing written) · no secret in the output. NOT tried: Brevo itself, the box's
database row.

```bash
echo "== K8: the Brevo key the platform REALLY uses, for Care (reads the platform; WRITES Care's .env only if Brevo accepts the key) =="; date -u +"%F %T UTC"; if ! cd /srv/care/app 2>/dev/null; then echo "STOP: /srv/care/app is not there"; else echo "-- how the platform itself mails (no key is printed) --"; (cd /srv/brotherbot && docker compose exec -T app python -c $'import json\nfrom app.services import mailer\nprint("route:", json.dumps(mailer.active_route()))\nprint("its last mail:", json.dumps(mailer.last_send())[:300])' < /dev/null 2>&1 | tail -n 2 | cut -c1-360); C=$(cd /srv/brotherbot && docker compose exec -T app python -c $'from app.services import mailer\nprint(mailer.active_brevo_key(), end="")' < /dev/null 2>/dev/null | tr -d '\r\n '); F=$(cd /srv/brotherbot && docker compose exec -T app python -c $'from app.services import mailer\nprint(mailer.active_route().get("from", ""), end="")' < /dev/null 2>/dev/null | tr -d '\r' | sed -E 's/.*<([^>]+)>.*/\1/' | tr -d ' '); A() { printf 'url = "https://api.brevo.com/v3/account"\nheader = "api-key: %s"\nheader = "accept: application/json"\n' "$1" | curl -s -m 20 -K - -o /dev/null -w '%{http_code}'; }; H=000; [ -n "$C" ] && H=$(A "$C"); echo "the key the platform uses: ${#C} characters · Brevo's answer to it: HTTP $H"; if [ "$H" != "200" ]; then echo "The platform has no key Brevo accepts. Make a NEW key in Brevo (SMTP & API - API keys - Generate), then:"; read -r -s -p "Paste the new Brevo key (it stays hidden), then Enter: " C; echo; C=$(printf '%s' "$C" | tr -d '\r\n '); H=000; [ -n "$C" ] && H=$(A "$C"); echo "the pasted key: ${#C} characters · Brevo's answer to it: HTTP $H"; fi; if [ "$H" != "200" ]; then echo "STOP: Brevo does not accept that key. Nothing written"; else sed -i "s|^BREVO_API_KEY=.*|BREVO_API_KEY=$C|" .env; case "$F" in *@*) sed -i "s|^MAIL_FROM=.*|MAIL_FROM=$F|" .env;; esac; echo "Care's key now: length $(grep -E '^BREVO_API_KEY=' .env | cut -d= -f2- | tr -d '\n' | wc -c) · Care sends from: $(grep -E '^MAIL_FROM=' .env | cut -d= -f2-)"; echo "-- the senders Brevo allows --"; printf 'url = "https://api.brevo.com/v3/senders"\nheader = "api-key: %s"\nheader = "accept: application/json"\n' "$C" | curl -s -m 20 -K - | grep -oE '"email":"[^"]*"|"active":(true|false)' | paste -sd' ' | cut -c1-300; echo "-- restart Care --"; docker compose up -d 2>&1 | tail -n 3 | cut -c1-120; for i in $(seq 1 24); do sleep 5; curl -s -m 5 http://127.0.0.1:5300/healthz | grep -q '"worker_ok":true' && break; done; docker compose ps -a --format '{{.Service}}  {{.Status}}'; curl -s -m 10 https://care.signalmesh.dev/healthz; echo; fi; unset C F; unset -f A; fi; echo "== K8 done =="
```

### K8 — his paste (read 2026-12-24 12:50 UTC; his words: "Now working. so all work done? … so Trading platform email also work and platform work done")

```text
its last mail: {"at": "2026-11-24T13:29:38+00:00", "ok": true, "via": "brevo · admin form (database)", "to": "sa…@gmail.com", "subject": "SignalMesh verification email", "detail": "Brevo accepted the mail (HTTP 201)"}
the key the platform uses: 89 characters · Brevo's answer to it: HTTP 200
Care's key now: length 89 · Care sends from: (his own address)
-- the senders Brevo allows --
(his own address) "active":true (twice)
backup  Up 56 minutes · db  Up 56 minutes (healthy) · migrate  Exited (0) 7 seconds ago · redis  Up 56 minutes (healthy) · web  Up 7 seconds · worker  Up 7 seconds
{"worker_ok":true,"worker_age_s":4}
```

(The `route:` line was not in his paste; the `via` of the last mail says the same: the admin form's database row.)

Read back:
- THE PLATFORM mails through the key in its DATABASE (admin form), 89 characters, and Brevo accepts that key
  today (HTTP 200). Its last recorded mail: 24 Nov 13:29 UTC, accepted. A mail since then: none recorded, so a
  delivered mail of December is NOT SEEN — but the route and the key are sound.
- The 467-character `BB_BREVO_API_KEY` line in the box's `.env` is NOT USED while the database row exists. It
  is a dead value that misled K2. Left as it is: nothing of the platform was changed.
- CARE now holds the working key; his words "Now working": the sign-in code arrived (his word, not a paste).

### U8 — his paste (read 2026-12-24 13:43 UTC; it begins at the line after the wait: the first lines, the pull and the build were not pasted)

```text
app 5.296  sweeper 5.296  head d014c3b
-- 1 the containers --
app  Up 4 minutes (healthy)
cryptohunter  Up 6 days
db  Up 7 days (healthy)
redis  Up 7 days
stockhunter  Up 7 days
sweeper  Up 4 minutes
-- 2 the watchers, the channel and the RED alerts --
watchers 20 · GREEN 16  AMBER 1  RED 2  UNKNOWN 1
   alert_delivery | GREEN | ran 2026-12-24 13:24:32 | 1 recipient(s): the server's own Telegram channel, from BB_STOCKHUNTER_TELEGRAM_* (the same chat as Stock Hunter) — no admin has a bot of their own · alert step ran 2 min ago · 24 h: 4 sent, 0 failed, 0 pending · open alerts 2
   candle_freshness | RED | ran 2026-12-24 13:24:12 | no 15m candles: GER40 5h · retired: US10Y (retired 2026-08-27 20:58 UTC)
   mt5_outside_witness | RED | ran 2026-12-24 13:24:15 | DIFFERENCES FOUND — MT5 52834417: DIFFERENCES FOUND — DIFFERENCES FOUND: 1 of 310 series differ · 310 series (309 MATCH, 1 DIFFERENCES, 0 NOT COMPARED), 303789 bars compared, 303781 identical, MISSING 0, EXTRA 0, DIFFERENT 8, SHIFTED 0, clock AGREE · windows newest, past 7 days 2026-12-17..2026-12-23 · tool 1.1.3 (the file this
   shared_signal_ids | AMBER | ran 2026-12-24 13:24:31 | last 7 days: 7 sender id(s) named more than one signal, each kept as its own row (identity-v1: one signal = arm + id + symbol) · e.g. SS-SELL-20261218133000, SS-SELL-20261218171500, SS-SELL-20261221150000 · BEFORE 5.257: 43 row(s) print a symbol they were not born with (mt5 15, v18 27, v7 1) — overwritten in place and NOT rebuil
   snapshot_writers | GREEN | ran 2026-12-24 13:24:32 | sweeper 5.296 · every sweep-warmed row was written by version 5.296 or is being replaced, and is inside its promise: early-move 73 s, evidence-lab still the row of 5.295 from before the restart (3 min old), being replaced · this process has been computing it for 25 s, hits-14 still the row of 5.295 from before the restart (7 min
   sweep_cadence | UNKNOWN | ran 2026-12-24 13:24:07 | no sweep has been timed in this process yet (the first sweep after a start is the one running now)
admins with a bot of their own: 0 of 1 · the server channel: from BB_STOCKHUNTER_TELEGRAM_* (the same chat as Stock Hunter) · told now: 1 recipient(s)
the alert step reports: {"at": "2026-12-24T13:24:33+00:00", "version": "5.296", "evaluated": 20, "open": 2, "pending": 0, "failed_24h": 0, "sent_24h": 5, "recipients": 1, "interval_s": 136.4, "fault": ""}
table watcher_alerts 3 rows · table alert_messages 5 rows
outlook of mt5_outside_witness | NOT KNOWN — series that differ over the last 5 report(s): 3 → 3 → 1 → 1 → 1. Too few reports, or no steady fall, to expect anything. The next daily report is expected about 02:19 UTC on 25 Dec. Read from the stored counts, not from the bars: which bars differ is only in the tool's own file on the Wi | comparison report #23 (1 of 310 series, DIFFERENT 8, MISSING 0, EXTRA 0, SHIFTED 0)
   alert 3 candle_freshness OPEN | RED since 2026-12-24 02:48 | incident INC-0107 | reminders 0 | acknowledged no
   alert 2 mt5_outside_witness OPEN | RED since 2026-12-23 10:06 | incident INC-0073 | reminders 0 | acknowledged no
   alert 1 alert_delivery RECOVERED | RED since 2026-12-23 10:06 | incident none | reminders 0 | acknowledged no
   message 5 UPDATE SENT | to the server channel | tries 1 | 2026-12-24 13:24 |
   message 4 DAILY SENT | to the server channel | tries 1 | 2026-12-24 06:01 |
   message 3 OPEN SENT | to the server channel | tries 1 | 2026-12-24 02:48 |
   message 2 DAILY SENT | to the server channel | tries 1 | 2026-12-23 23:18 |
   message 1 OPEN SENT | to the server channel | tries 1 | 2026-12-23 23:18 |
Traceback lines since the restart: app 0  sweeper 0   alert step failed: 0
== U8 done ==
```

Read back against what was written before the run:
- AS WRITTEN: app and sweeper 5.296, head `d014c3b` (the merge of pull request 222); 20 watchers; the channel
  line, 1 recipient; `sweep_cadence` UNKNOWN (first sweep); `snapshot_writers` GREEN; Traceback 0 and 0;
  `alert step failed: 0`; one `message 5 UPDATE SENT` — the first message of 5.296 left for his Telegram (its
  text on his phone: NOT SEEN, not pasted). The hunters were not recreated (known, "OPEN TODAY" 1.53).
- DIFFERENT FROM MY PREDICTION: I wrote the counts would read 43 → 27 → 7 → 1 and the outlook MAY CLEAR BY
  ITSELF. The box says 3 → 3 → 1 → 1 → 1 and NOT KNOWN. The verdict is the honest one (a repeated 1 is no
  fall). Why the five stored reports of this login are not the four I named: NOT KNOWN — I took 43, 27, 7 from
  earlier pastes without reading which login and which rows (`by_admin`) they were; the function reads the
  newest five rows of ONE login.
- **A FINDING, not in any earlier paste: a SECOND RED.** `candle_freshness`: "no 15m candles: GER40 5h", alert 3
  OPEN since 24 Dec 02:48 UTC, incident INC-0107; the OPEN message was sent at 02:48. From the code: the age is
  counted in OPEN minutes of the feed clock and capped at 300, so "5h" means "five open hours or more", not
  "since 08:24". Cause: NOT KNOWN from this paste. My reading, not proven: 24 Dec, the German exchange does not
  trade, the broker sends no GER40 bars, and the platform has no holiday calendar (`feed_clock` holds none;
  "OPEN TODAY" 1.4, his decision). If so: more symbols join on 25 Dec and it clears when they trade again
  (GER40: Monday 28 Dec). If it is still RED after GER40 has traded on 28 Dec, it is a real fault.
  The newest GER40 bar itself was NOT READ.

## BLOCK U9 — WRITES (filed 2026-12-25 22:18 UTC, after his S0 paste of 25 Dec, box clock 22:14:16 UTC, and his word "So if done then Merge")

What his S0 paste showed: branch `claude/quirky-davinci-8wvfxd`, head `d014c3b`, app 5.296 sweeper 5.296, six
containers Up, 20 watchers with 17 GREEN (`shared_signal_ids` AMBER and `mt5_outside_witness` RED are the standing
rows; `candle_freshness` RED "no 15m candles: AAPL 5h, ANT 5h, AUDUSD 5h, DXY 6h, EURGBP 5h, EURJPY 5h, EURUSD 5h,
GBPJPY 5h": 25 December, the day the note above expected more symbols), the newest comparison `missing 0`, the
off-server receipt naming the backup of 24 Dec 22:22 with the same sha256, Traceback 0 and 0, 80G free.

Updates the box from 5.296 to 5.297 (the Crypto Hunter terminal: one page, four GET routes, one vendored chart
library; no schema change, no new table, no new column). It RESTARTS `app` AND `sweeper` together and nothing else;
the `cryptohunter` container is NOT rebuilt (no scanner module changed; the two new files are read by `app` only).
It reads the branch and the running version itself and stops when one is not what it expects; after the pull it
stops unless `app/version.py` says 5.297. Part 2 only reads. Tried on the stand-in (fake `docker`, `git` and
`sleep`; part 2 run for real against this tree on a local port with the synthetic scratch database): the good
path, a box already on 5.297, a wrong branch, a box on 5.295, a pull that did not bring 5.297, a build that
fails; in the four wrong cases nothing was built or started. NOT tried there: Postgres, a real build, a real
restart, real Binance candles. It hides: lines cut at 330 characters, at most 40 lines of part 2, Traceback as
a count.

Correct output: `app 5.297  sweeper 5.297`; the four terminal routes `-> 302 to /login?next=…` (a 404 means the
running image is not 5.297); the chart library `-> 200  163684 bytes sha256 c7dda807…f23540`; `watchers 20` with
the same rows that are not GREEN as in his S0 paste; the two `binance.vision` addresses; for BTCUSDT, ETHUSDT and
SOLUSDT a line whose `source` is `binance`, `test data False`, `LIVE` (a pair the scanner does not store reads
`drawn 0 | source NONE | … UNKNOWN`: that is an answer, not a fault); Traceback 0 and 0; the last line
`== U9 done ==`. What the block cannot show: the page in his browser, and the live price, which his browser
reads from Binance by itself.

```bash
cd /srv/brotherbot && echo "== U9: update the box to 5.297 (RESTARTS app AND sweeper together; nothing else) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.296" ] || [ "$v" = "5.297" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.297"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the terminal's routes asked WITHOUT a login, the watchers, and what the terminal reads (READ-ONLY) --" ; docker compose exec -T app python -c $'import hashlib, urllib.error, urllib.request\nfrom collections import Counter\nfrom datetime import datetime, timezone\nfrom app.database import SessionLocal\nfrom app.models.platform import EngineeringCheck\nfrom cryptohunter.models import ChCandle\nfrom cryptohunter.terminal import chart, live_addresses, smc\nclass NoRedirect(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\nop = urllib.request.build_opener(NoRedirect)\nfor path in ("/crypto-hunter/terminal", "/crypto-hunter/terminal/data?symbol=BTCUSDT", "/crypto-hunter/terminal/smc?symbol=BTCUSDT&tf=15m", "/crypto-hunter/terminal/watchlist", "/static/vendor/lightweight-charts-4.2.3.standalone.production.js"):\n    try:\n        r = op.open("http://127.0.0.1:8000" + path, timeout=30)\n        code, body, loc = r.status, r.read(), ""\n    except urllib.error.HTTPError as e:\n        code, body, loc = e.code, b"", str(e.headers.get("location") or "")\n    except Exception as e:\n        code, body, loc = "NOT READ " + type(e).__name__, b"", str(e)[:80]\n    print("  GET", path, "->", code, ("to " + loc) if loc else "", (str(len(body)) + " bytes sha256 " + hashlib.sha256(body).hexdigest()) if path.endswith(".js") else "")\ndb = SessionLocal()\ntry:\n    rows = db.query(EngineeringCheck).order_by(EngineeringCheck.name).all()\n    c = Counter(r.status for r in rows)\n    print("watchers", len(rows), "·", "  ".join(k + " " + str(c[k]) for k in ("GREEN", "AMBER", "RED", "UNKNOWN") if c[k]))\n    for r in rows:\n        if r.status != "GREEN":\n            print("  ", r.name, "|", r.status, "| ran", str(r.last_run_at)[:19], "|", str(r.detail or "")[:200])\n    now = datetime.now(timezone.utc)\n    ws, rest = live_addresses()\n    print("addresses the page hands to the browser for the live price: stream", ws or "NONE", "· candles", rest or "NONE")\n    for sym in ("BTCUSDT", "ETHUSDT", "SOLUSDT"):\n        ch = chart(db, sym, "15m", now, 300)\n        s = smc(db, sym, "15m", now, 300)\n        f = ch.get("freshness") or {}\n        print("  ", sym, "15m | stored rows", db.query(ChCandle).filter_by(symbol=sym, tf="15m").count(), "| drawn", ch["n"], "| source", ch["source"] or "NONE", "| test data", ch["test_data"], "| last close", str(ch.get("last_close"))[:16], "|", f.get("state"), "age", f.get("age_min"), "min | gaps", ch["gaps"], "| RSI points", len(ch["rsi"]), "| VWAP points", len(ch["lines"]["vwap"]), "| smart money", s.get("state"), "on", s.get("bars_used"), "bars")\nfinally:\n    db.close()' < /dev/null 2>&1 | cut -c1-330 | tail -n 40 ; echo "Traceback lines since the restart: app $(docker compose logs --since 5m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 5m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "== U9 done ==" ; }
```

**HIS U9 PASTE (25 Dec 2026, read back the same evening): DONE, as the block said.** `app 5.297  sweeper 5.297
head 9412873`; app and sweeper `Up 4 minutes`; the four terminal routes `-> 302 to /login?next=…`; the library
`-> 200  163684 bytes sha256 c7dda807…f23540`; `watchers 20 · GREEN 16  AMBER 1  RED 2  UNKNOWN 1` (the three
standing rows of his S0, and `sweep_cadence` UNKNOWN "no sweep has been timed in this process yet": a process four
minutes old, read again at the next S0); addresses `wss://data-stream.binance.vision` and
`https://data-api.binance.vision`; BTCUSDT, ETHUSDT, SOLUSDT on 15m: stored 6526, drawn 300, `source binance`,
test data False, last close 2026-12-25T22:30, LIVE age 8.9 min, gaps 0, RSI 300, VWAP 300, smart money OK; Traceback
0 and 0; `== U9 done ==`. With it his screenshot of the page: ETHUSDT 15m, `● LIVE`, bid and ask from the Binance
public stream. So the live price is SEEN working with real data, in his browser.

## BLOCK U10 — WRITES (filed 2026-12-25 23:48 UTC, after his S0 paste of 25 Dec, box clock 23:46:57 UTC, and his word "all done then merge sir")

What his S0 paste showed: branch `claude/quirky-davinci-8wvfxd`, head `9412873`, app 5.297 sweeper 5.297, six
containers Up (app and sweeper "About an hour"), 20 watchers with 17 GREEN (`shared_signal_ids` AMBER,
`mt5_outside_witness` RED and `candle_freshness` RED for the same eight symbols on the holiday: the three rows of
his S0 before U9), the newest comparison `missing 0`, the off-server receipt naming the backup of 25 Dec 22:22 with
the same sha256, Traceback 0 and 0, 80G free.

Updates the box from 5.297 to 5.298 (the Crypto Hunter terminal: panes, studies, Market Watch table, phone layout,
ribbon, the faults he reported; no schema change, no new table, no new column, nothing to add to `.env`). It RESTARTS
`app` AND `sweeper` together and nothing else; the `cryptohunter` container is NOT rebuilt (the scanner reads none of
the changed lines: `cryptohunter/terminal.py` is read by `app` only, and the one new settings key has a default).
It reads the branch and the running version itself and stops when one is not what it expects; after the pull it
stops unless `app/version.py` says 5.298. Part 2 only reads. Tried on the stand-in (fake `docker`, `git` and
`sleep`; part 2 run for real against this tree on a local port with the synthetic scratch database): the good
path, a box already on 5.298, a wrong branch, a box on 5.296, a pull that did not bring 5.298, a build that
fails; in the four wrong cases nothing was started (in the last one a build was called and failed). NOT tried
there: Postgres, a real build, a real restart, real Binance candles. It hides: lines cut at 330 characters, at
most 44 lines of part 2, Traceback as a count.

Correct output: `app 5.298  sweeper 5.298`; the five terminal routes `-> 302 to /login?next=…` (a 404 means the
running image is not 5.298); the chart library `-> 200  199981 bytes sha256 c46c8cf0…f48cbd`; `watchers 20` with
the same rows that are not GREEN as in his S0 paste (`sweep_cadence` UNKNOWN right after a start is the first
sweep, as after U9); the three addresses (`data-stream.binance.vision`, `data-api.binance.vision`,
`fapi.binance.com`); for BTCUSDT, ETHUSDT and SOLUSDT a line whose `source` is `binance`, `test data False`,
`LIVE`, and under it a `studies:` line with BB, MACD and delta bars above 0, `ribbon UP` or `DOWN` and
`tested False`; Traceback 0 and 0; the last line `== U10 done ==`. What the block cannot show: the page in his
browser, the live price, and funding / open interest, which his browser reads from Binance by itself.

```bash
cd /srv/brotherbot && echo "== U10: update the box to 5.298 (RESTARTS app AND sweeper together; nothing else) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.297" ] || [ "$v" = "5.298" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.298"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the terminal's routes asked WITHOUT a login, the watchers, and what the terminal reads (READ-ONLY) --" ; docker compose exec -T app python -c $'import hashlib, urllib.error, urllib.request\nfrom collections import Counter\nfrom datetime import datetime, timezone\nfrom app.database import SessionLocal\nfrom app.models.platform import EngineeringCheck\nfrom cryptohunter.models import ChCandle\nfrom cryptohunter.terminal import chart, live_addresses, pending_states, perp_address, smc\nclass NoRedirect(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\nop = urllib.request.build_opener(NoRedirect)\nfor path in ("/crypto-hunter/terminal", "/crypto-hunter/terminal/data?symbol=BTCUSDT", "/crypto-hunter/terminal/smc?symbol=BTCUSDT&tf=15m", "/crypto-hunter/terminal/watchlist", "/crypto-hunter/terminal/strip", "/static/vendor/lightweight-charts-5.4.0.standalone.production.js"):\n    try:\n        r = op.open("http://127.0.0.1:8000" + path, timeout=30)\n        code, body, loc = r.status, r.read(), ""\n    except urllib.error.HTTPError as e:\n        code, body, loc = e.code, b"", str(e.headers.get("location") or "")\n    except Exception as e:\n        code, body, loc = "NOT READ " + type(e).__name__, b"", str(e)[:80]\n    print("  GET", path, "->", code, ("to " + loc) if loc else "", (str(len(body)) + " bytes sha256 " + hashlib.sha256(body).hexdigest()) if path.endswith(".js") else "")\ndb = SessionLocal()\ntry:\n    rows = db.query(EngineeringCheck).order_by(EngineeringCheck.name).all()\n    c = Counter(r.status for r in rows)\n    print("watchers", len(rows), "·", "  ".join(k + " " + str(c[k]) for k in ("GREEN", "AMBER", "RED", "UNKNOWN") if c[k]))\n    for r in rows:\n        if r.status != "GREEN":\n            print("  ", r.name, "|", r.status, "| ran", str(r.last_run_at)[:19], "|", str(r.detail or "")[:200])\n    now = datetime.now(timezone.utc)\n    ws, rest = live_addresses()\n    print("addresses the page hands to the browser: stream", ws or "NONE", "· candles", rest or "NONE", "· perpetual", perp_address() or "NONE")\n    for sym in ("BTCUSDT", "ETHUSDT", "SOLUSDT"):\n        ch = chart(db, sym, "15m", now, 300)\n        s = smc(db, sym, "15m", now, 300)\n        f = ch.get("freshness") or {}\n        print("  ", sym, "15m | stored rows", db.query(ChCandle).filter_by(symbol=sym, tf="15m").count(), "| drawn", ch["n"], "| source", ch["source"] or "NONE", "| test data", ch["test_data"], "| last close", str(ch.get("last_close"))[:16], "|", f.get("state"), "age", f.get("age_min"), "min | gaps", ch["gaps"], "| RSI points", len(ch["rsi"]), "| VWAP points", len(ch["lines"]["vwap"]), "| smart money", s.get("state"), "on", s.get("bars_used"), "bars")\n        rb = ch["ribbon"]\n        pe = pending_states(db, sym, now)\n        print("      studies: BB", len(ch["bb"]["mid"]), "| MACD", len(ch["macd"]["macd"]), "| delta bars", ch["taker_bars"], "| ribbon", rb["state"], "turns", len(rb["turns"]), "unlabelled", rb["unlabelled"], "tested", rb["tested"], "| signals judged for pending", len(pe["signals"]), "pending now", sum(1 for v in pe["signals"].values() if v["valid"]), "| scan ok", (pe["run"] or {}).get("ok"))\nfinally:\n    db.close()' < /dev/null 2>&1 | cut -c1-330 | tail -n 44 ; echo "Traceback lines since the restart: app $(docker compose logs --since 5m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 5m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "== U10 done ==" ; }
```

**HIS U10 PASTE (read 26 Dec 2026, just after 00:00 UTC; the block ran about 23:50 to 23:58 UTC on 25 Dec): DONE, as
the block said.** `app 5.298  sweeper 5.298  head 0c44f03`; app and sweeper `Up 4 minutes`; the five terminal routes
`-> 302 to /login?next=…`; the library `-> 200  199981 bytes sha256 c46c8cf0…f48cbd`; `watchers 20 · GREEN 16
AMBER 1  RED 2  UNKNOWN 1` (the three standing rows of his S0, and `sweep_cadence` UNKNOWN "no sweep has been timed
in this process yet": a process four minutes old, read again at the next S0); the three addresses
(`data-stream.binance.vision`, `data-api.binance.vision`, `fapi.binance.com`); BTCUSDT, ETHUSDT, SOLUSDT on 15m:
stored 6531, drawn 300, `source binance`, test data False, last close 2026-12-25T23:45, LIVE age 11.6 min, gaps 0,
smart money OK; studies BB 300, MACD 300, delta bars 300; ribbon BTC UP 4 turns, ETH UP 6, SOL DOWN 7, unlabelled 0,
`tested False`; signals judged for pending 14 / 7 / 3 with pending now 0 / 3 / 0, scan ok True; Traceback 0 and 0;
`== U10 done ==`. His paste began at the `app 5.298` line: the lines before it (the block's first echo, the running
version before, the pull, the build) were NOT pasted and are NOT SEEN. NOT SEEN either: the page in his browser at
5.298, the ribbon on real candles, funding and open interest from real Binance, a real phone.

## BLOCK U11 — WRITES (filed 2026-12-26 18:58 UTC; given 26 Dec about 18:35 UTC, after his S0 paste of 26 Dec, box clock 18:32:56 UTC, and his word "merge and give me update server command sir")

Updates the box from 5.298 to 5.299: pull, build, restart of app AND sweeper together, then a read-only part. It
stops before anything is started when the checkout is not on `claude/quirky-davinci-8wvfxd`, when the running
version is not 5.298 or 5.299, or when the pull does not bring 5.299. Tried on a stand-in (fake docker / git, the
read-only part for real against this tree with synthetic rows): the good path, a box already on 5.299, a wrong
branch, a box on 5.297, a pull that did not bring 5.299, a build that fails; in the wrong cases nothing was
started. NOT tried there: Postgres, a real build, a real restart, real Binance candles.

**HIS S0 PASTE BEFORE IT (box clock 2026-12-26 18:32:56 UTC):** branch `claude/quirky-davinci-8wvfxd`, head `0c44f03`,
app 5.298 / sweeper 5.298, six containers Up, watchers 20 / 17 GREEN (`shared_signal_ids` AMBER,
`mt5_outside_witness` RED, `candle_freshness` RED for eight symbols — my reading: closed markets, Christmas and the
weekend), newest comparison missing 0, last backup `brotherbot-20261225-2222.dump` with its off-server receipt and
the same sha256, Traceback 0 and 0, 80G free.

```bash
cd /srv/brotherbot && echo "== U11: update the box to 5.299 (RESTARTS app AND sweeper together; nothing else) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.298" ] || [ "$v" = "5.299" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.299"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the terminal's routes asked WITHOUT a login, the watchers, and what the new panels read (READ-ONLY) --" ; docker compose exec -T app python -c $'import hashlib, urllib.error, urllib.request\nfrom collections import Counter\nfrom datetime import datetime, timezone\nfrom app.database import SessionLocal\nfrom app.models.platform import EngineeringCheck\nfrom cryptohunter.terminal import chart, live_addresses, perp_address\nfrom cryptohunter.terminal_panels import overview, performance_panel\nfrom cryptohunter.terminal_studies import studies\nclass NoRedirect(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\nop = urllib.request.build_opener(NoRedirect)\nfor path in ("/crypto-hunter/terminal", "/crypto-hunter/terminal/data?symbol=BTCUSDT", "/crypto-hunter/terminal/smc?symbol=BTCUSDT&tf=15m", "/crypto-hunter/terminal/watchlist", "/crypto-hunter/terminal/strip", "/crypto-hunter/terminal/studies?symbol=BTCUSDT&tf=15m&spec=rsi:14", "/crypto-hunter/terminal/overview?symbol=BTCUSDT", "/crypto-hunter/terminal/performance?symbol=BTCUSDT", "/static/vendor/lightweight-charts-5.4.0.standalone.production.js"):\n    try:\n        r = op.open("http://127.0.0.1:8000" + path, timeout=30)\n        code, body, loc = r.status, r.read(), ""\n    except urllib.error.HTTPError as e:\n        code, body, loc = e.code, b"", str(e.headers.get("location") or "")\n    except Exception as e:\n        code, body, loc = "NOT READ " + type(e).__name__, b"", str(e)[:80]\n    print("  GET", path, "->", code, ("to " + loc) if loc else "", (str(len(body)) + " bytes sha256 " + hashlib.sha256(body).hexdigest()) if path.endswith(".js") else "")\ndb = SessionLocal()\ntry:\n    rows = db.query(EngineeringCheck).order_by(EngineeringCheck.name).all()\n    c = Counter(r.status for r in rows)\n    print("watchers", len(rows), "·", "  ".join(k + " " + str(c[k]) for k in ("GREEN", "AMBER", "RED", "UNKNOWN") if c[k]))\n    for r in rows:\n        if r.status != "GREEN":\n            print("  ", r.name, "|", r.status, "| ran", str(r.last_run_at)[:19], "|", str(r.detail or "")[:200])\n    now = datetime.now(timezone.utc)\n    ws, rest = live_addresses()\n    print("addresses the page hands to the browser: stream", ws or "NONE", "· candles", rest or "NONE", "· perpetual", perp_address() or "NONE")\n    for sym in ("BTCUSDT", "ETHUSDT", "SOLUSDT"):\n        ch = chart(db, sym, "15m", now, 300)\n        f = ch.get("freshness") or {}\n        print("  ", sym, "15m | drawn", ch["n"], "| source", ch["source"] or "NONE", "| test data", ch["test_data"], "| last close", str(ch.get("last_close"))[:16], "|", f.get("state"), "age", f.get("age_min"), "min | gaps", ch["gaps"])\n        st = studies(db, sym, "15m", now, 300, "ma:ema:34;supertrend:10:3;ichimoku:9:26:52;adx:14;rsi:900")\n        print("      my studies: same bars as the chart", st["times"] == [x["time"] for x in ch["candles"]], "| tested", st["tested"], "|", " · ".join(i["key"] + " " + (("REFUSED: " + i["error"]) if i.get("error") else (str(max(sum(1 for v in p["values"] if v is not None) for p in i["plots"])) + " points")) for i in st["items"]))\n        ov = overview(db, sym, now)\n        print("      details:", " · ".join(x["tf"] + " " + str((x.get("freshness") or {}).get("state")) + " " + str(x.get("close")) for x in ov["rows"]), "| change", " · ".join(s["label"] + " " + ((str(s["pct"]) + "%") if s["pct"] is not None else "NOT SHOWN") for s in ov["spans"]))\n    pf = performance_panel(db, now, "BTCUSDT")\n    t = pf["total"]\n    print("performance panel: resolved", t["n"], "| mean R", t.get("mean_r"), "| label", t.get("label"), "| curve points", len(pf["curve"]), "| cells", len(pf["cells"]), "| BTCUSDT resolved", (pf.get("pair") or {}).get("n"), "| synthetic excluded", pf["synthetic_excluded"])\nfinally:\n    db.close()' < /dev/null 2>&1 | cut -c1-330 | tail -n 60 ; echo "Traceback lines since the restart: app $(docker compose logs --since 5m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 5m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "== U11 done ==" ; }
```

**HIS U11 PASTE (read 26 Dec 2026 about 18:45 UTC): DONE, as the block said.** `app 5.299  sweeper 5.299  head
8db9557`; app and sweeper `Up 4 minutes`; the eight terminal routes `-> 302 to /login?next=…`; the library `199981
bytes sha256 c46c8cf0…f48cbd`; `watchers 20 · GREEN 16 AMBER 1 RED 2 UNKNOWN 1` (the three standing rows of his S0,
and `sweep_cadence` UNKNOWN: the first sweep of a new process); the three addresses; BTCUSDT, ETHUSDT, SOLUSDT on
15m drawn 300, `source binance`, test data False, last close 2026-12-26T18:30, LIVE age 12.9 min, gaps 0; my
studies "same bars as the chart True | tested False", `rsi:900 REFUSED: n must be between 2 and 100`; `performance
panel: resolved 1660 | mean R 0.05 | label SAMPLE OK | curve points 1660 | cells 6 | BTCUSDT resolved 86 | synthetic
excluded True`; Traceback 0 and 0; `== U11 done ==`. His paste began at the `app 5.299` line: the lines before it
are NOT SEEN. NOT SEEN either: the page in his browser, a real phone, the funding and open-interest panes.

## BLOCK R1 — READ-ONLY (filed 2026-12-26 18:58 UTC, for his question "why Terminal displays only 6–7 assets sir? binance have lot.")

Prints the newest list of pairs the scanner built (how many considered, how many ADMITTED), the reasons pairs were
left out grouped (numbers shown as #), the 25 pairs with the most 24h volume with what the rule said of each, and
the five rule lines of `config/crypto_universe.yaml` and the scanner's own cap in `config/crypto_hunter.yaml` on the box. Every query runs in a read-only transaction with a
120 s limit. Tried here against a local Postgres 16 with six made-up rows through a fake `docker` (the output was
right; a DELETE through the same options was refused: "cannot execute DELETE in a read-only transaction") and
against an empty table (headers only). NOT tried: the box, its real table (if a column is named differently there,
a section prints the database's own error line and the others still print). It hides: lines cut at 160 to 200
characters, only 12 reason groups and 25 pairs.

```bash
cd /srv/brotherbot && echo "== R1: why Market Watch lists few pairs (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=120000" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "-- 1 the newest list of pairs the scanner built --" ; P -Atc "select 'snapshot ' || snapshot_id || ' · built ' || to_char(max(built_at) at time zone 'UTC','MM-DD HH24:MI') || ' UTC · pairs considered ' || count(*) || ' · ADMITTED ' || count(*) filter (where admitted) || ' · rule ' || max(rule) || ' ' || max(rule_version) from ch_universe where snapshot_id = (select snapshot_id from ch_universe order by built_at desc, id desc limit 1) group by snapshot_id" 2>&1 | cut -c1-200 ; echo "-- 2 why pairs were left out (numbers shown as #) --" ; P -Atc "select count(*) || ' × ' || r from (select regexp_replace(reason, '[0-9]+(\.[0-9]+)?', '#', 'g') as r from ch_universe where snapshot_id = (select snapshot_id from ch_universe order by built_at desc, id desc limit 1)) t group by r order by count(*) desc, r limit 12" 2>&1 | cut -c1-160 ; echo "-- 3 the 25 pairs with the most 24h volume and what the rule said --" ; P -Atc "select symbol || ' · 24h ' || coalesce(round((quote_volume_24h / 1e6)::numeric, 1)::text, '?') || 'M USDT · spread ' || coalesce(spread_bps::text, '?') || ' bps · ' || case when admitted then 'ADMITTED' else left(reason, 70) end from ch_universe where snapshot_id = (select snapshot_id from ch_universe order by built_at desc, id desc limit 1) and quote_volume_24h is not null order by quote_volume_24h desc limit 25" 2>&1 | cut -c1-160 ; echo "-- 4 the rule on the box --" ; grep -E "^(min_quote_volume_24h|max_spread_bps|min_history_days|max_universe|max_data_age_min):" config/crypto_universe.yaml | cut -c1-120 ; grep -E "^ *max_universe:" config/crypto_hunter.yaml | cut -c1-120 ; echo "== R1 done =="
```

**HIS R1 PASTE (box clock 2026-12-26 19:38:25 UTC), with his words "First discover which rule is responsible.
Otherwise, we might fill Market Watch with illiquid assets and generate poor-quality signals. our main terget
improvment performance sir."** Newest list `uni-20261226-154035`, built 15:40 UTC (the list is rebuilt every 6 h):
763 pairs considered, **6 ADMITTED** (BTCUSDT 785.2M, ETHUSDT 380.8M, SOLUSDT 120.8M, ZECUSDT 69.5M, XRPUSDT 50.6M,
BNBUSDT 27.3M USDT in 24 h). Left out: **518 by the 24h volume floor ("below 20M")**, 222 "status BREAK — not
TRADING", 17 by the name rules (leveraged tokens, stablecoin / fiat / wrapped twins, tokenized stocks, 2 outside
the symbol pattern). No pair in the paste was left out by the spread rule or the history rule: the volume check
comes first, so those two were not reached. The first pair under the floor: DOGEUSDT 18.7M. The rule lines on the
box are the repository's (20M, 10 bps, 60 days, 15 min, 60 and 60). **The rule responsible: `min_quote_volume_24h:
20000000`, on a Saturday after Christmas with BTCUSDT at 785M.** NOT changed; no threshold is moved as a side
effect. NOT KNOWN from this paste: whether 6 is usual or a holiday low (block R2).

## BLOCK R2 — READ-ONLY (filed 2026-12-26 19:44 UTC, after his R1 paste)

Prints (1) for each of the last 35 days how many lists were built, the fewest and the most pairs ADMITTED, and
BTCUSDT's 24h volume as the yardstick; (2) the paper results of real (not synthetic) resolved signals, grouped by
the 24h volume the pair had in the scan that first wrote the signal: under 50M, 50M to 100M, 100M to 500M, 500M and
more; (3) the same by pair, the 25 with the most results. "Resolved" is the Performance page's own rule (entered,
COMPLETED or EXPIRED, a result in R). Every query runs in a read-only transaction with a 120 s limit. Tried here
against a local Postgres 16 with made-up rows through a fake `docker` (the three sections were right: the synthetic
row, the unfilled row and the open row were left out, a 60-day-old list was left out; a DELETE through the same
options was refused). NOT tried: the box, its real tables. It hides: lines cut at 160 characters, 25 pairs. What it
cannot show: how a pair BELOW the floor would have done — no signal was ever written for one. A paper result is a
hypothesis, never a gate authority (EVIDENCE AUTHORITY); cells under n = 20 are luck.

```bash
cd /srv/brotherbot && echo "== R2: is 6 pairs usual, and how did pairs of each size do on paper (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=120000" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "-- 1 pairs admitted, day by day (35 days) --" ; P -Atc "select d || ' · lists built ' || count(*) || ' · admitted min ' || min(adm) || ' max ' || max(adm) || ' · BTCUSDT 24h ' || coalesce(round((avg(btc) / 1e6)::numeric, 0)::text, '?') || 'M' from (select snapshot_id, to_char(max(built_at) at time zone 'UTC', 'YYYY-MM-DD Dy') as d, count(*) filter (where admitted) as adm, max(quote_volume_24h) filter (where symbol = 'BTCUSDT') as btc from ch_universe where built_at > now() - interval '35 days' group by snapshot_id) t group by d order by d" 2>&1 | cut -c1-160 ; echo "-- 2 paper results by the 24h volume the pair had when the signal was written --" ; P -Atc "select b || ' · resolved ' || count(*) || ' · mean R ' || round(avg(result_r)::numeric, 3) || ' · wins ' || round(100.0 * count(*) filter (where result_r > 0.05) / count(*), 0) || ' pct' from (select s.result_r, case when c.quote_volume_24h is null then '5 volume not stored' when c.quote_volume_24h < 5e7 then '1 under 50M' when c.quote_volume_24h < 1e8 then '2 50M to 100M' when c.quote_volume_24h < 5e8 then '3 100M to 500M' else '4 500M and more' end as b from ch_signals s left join ch_candidates c on c.run_id = s.first_run_id and c.symbol = s.symbol and c.family = s.family where s.entry_state = 'TRIGGERED' and s.status in ('COMPLETED', 'EXPIRED') and s.result_r is not null and s.data_source <> 'synthetic') t group by b order by b" 2>&1 | cut -c1-160 ; echo "-- 3 paper results by pair (25 with the most results) --" ; P -Atc "select symbol || ' · resolved ' || count(*) || ' · mean R ' || round(avg(result_r)::numeric, 3) || ' · ' || min(utc_day) || ' to ' || max(utc_day) from ch_signals where entry_state = 'TRIGGERED' and status in ('COMPLETED', 'EXPIRED') and result_r is not null and data_source <> 'synthetic' group by symbol order by count(*) desc, symbol limit 25" 2>&1 | cut -c1-160 ; echo "== R2 done =="
```

**HIS R2 PASTE (box clock 2026-12-26 19:55:07 UTC).** (1) 36 days, 21 Nov to 26 Dec, three or four lists a day:
ADMITTED mostly 9 to 22 pairs; the most 33 on 5 Dec (BTCUSDT 7,036M that day); the fewest before today 8 on
29 Nov; 26 Dec: min 6, max 12. **So 6 is a holiday low, not the usual.** (2) Resolved real signals by the 24h volume
of the pair when the signal was written: under 50M n 716, mean R +0.066, wins 35 pct · 50M to 100M n 311, −0.050,
32 pct · 100M to 500M n 450, −0.038, 31 pct · 500M and more n 183, +0.369, 44 pct. The four add up to 1,660, the
Performance panel's number in his U11 paste. (His paste has one empty line before the first group; no row is
missing by the sum. Why the line is there: NOT KNOWN.) (3) By pair, the 25 with the most results: ZEC 193 +0.004 ·
NEAR 171 +0.021 · UNI 129 −0.076 · ETH 122 +0.249 · ENA 116 −0.143 · SOL 113 −0.029 · XRP 107 +0.079 · BTC 86 +0.321
· DOGE 81 +0.114 · NVDAB 78 +0.214 · HYPE 72 −0.116 · SUI 67 −0.133 · BNB 60 −0.269 · LINK 46 −0.116 · WLD 35 +0.509
· ADA 27 +0.039 · LTC 21 −0.023 · MUB 20 +0.050 · MSTRB 17 +0.822 · TAO 16 +0.194 · PUMP 13 +1.262 · INJ 10 −0.281 ·
ARB 8 −0.469 · AVAX 8 +0.081 · SKHYB 6 +1.917. **FOUND in it: tokenized-stock pairs are still admitted** (NVDABUSDT
to 24 Dec, MUBUSDT, MSTRBUSDT, SKHYBUSDT): his rule of 21 Oct excludes tokenized stocks, the list in
`config/crypto_universe.yaml` names four other bases only. NOT changed: his word. These numbers are R before cost,
paper, pooled: a hypothesis, not a finding (EVIDENCE AUTHORITY).
**His words with the paste:** layers "Core Markets: BTC, ETH and other highly liquid markets · Active Markets: SOL,
XRP and qualifying altcoins · Early Movers: detect unusual volume, volatility and price acceleration", and "Break
down the four liquidity groups by: 1. Strategy family. 2. BUY versus SELL. 3. BTC/ETH versus altcoins. 4. Market
direction: bullish, bearish and sideways. 5. Signal timeframe. 6. Month and market regime. Show resolved count,
average R, median R, win rate, total R and maximum drawdown. maybe need improvement what you think."

## BLOCK R3 — READ-ONLY (filed 2026-12-26 20:08 UTC, for his breakdown)

Runs Python inside the `app` container; on Postgres its first statement is `SET TRANSACTION READ ONLY`; it holds no
add, commit or delete and ends with a rollback. For each of the four liquidity groups: all, by family, by side,
BTC/ETH against the other pairs, by the market direction the scan stored (`market_regime`), with or against the
pair's own 4h trend, side × market direction, by session, by month; then month × market direction over all groups.
Each line: n, average R, median R, win rate (R above 0.05, the Performance page's rule), total R, maximum drawdown of
the running sum in time order, average net R after the cost estimate (from the outcome row), and LUCK under n 20 /
small under n 100. **Signal timeframe is NOT a stored dimension** (every signal is triggered by a closed 5m candle;
the family sets the rest): the block says so and prints by session instead. Tried here through a fake `docker` on a
throw-away sqlite file with 140 made-up signals (a synthetic one, an open one, an unfilled one and one without a
result were left out: 136; the groups added up; the file's checksum was the same before and after). NOT tried: the
box, Postgres. It hides: lines cut at 175 characters.

```bash
cd /srv/brotherbot && echo "== R3: paper results of the four liquidity groups, cut six ways (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; docker compose exec -T app python -c $'from collections import defaultdict\nfrom statistics import median\nfrom sqlalchemy import text\nfrom app.database import SessionLocal\nfrom cryptohunter.models import ChCandidate, ChOutcome, ChSignal\ndb = SessionLocal()\nif db.bind.dialect.name == "postgresql":\n    db.execute(text("SET TRANSACTION READ ONLY"))\nsigs = (db.query(ChSignal).filter(ChSignal.data_source != "synthetic", ChSignal.entry_state == "TRIGGERED", ChSignal.status.in_(("COMPLETED", "EXPIRED")), ChSignal.result_r.isnot(None))\n        .order_by(ChSignal.created_at, ChSignal.id).all())\nvol = {(c[0], c[1], c[2]): c[3] for c in db.query(ChCandidate.run_id, ChCandidate.symbol, ChCandidate.family, ChCandidate.quote_volume_24h).filter(ChCandidate.signal_id.in_([s.signal_id for s in sigs])).all()}\nnet = {o[0]: ((o[1] or {}).get("trade") or {}).get("net_r") for o in db.query(ChOutcome.signal_id, ChOutcome.horizons).all()}\ndef liq(s):\n    v = vol.get((s.first_run_id, s.symbol, s.family))\n    return "? volume not stored" if v is None else "1 under 50M" if v < 5e7 else "2 50M-100M" if v < 1e8 else "3 100M-500M" if v < 5e8 else "4 500M+"\ndef side(s):\n    t = (s.trend_4h or "").upper()\n    if t not in ("UP", "DOWN"):\n        return "4h trend " + (t or "not stored")\n    return "WITH the 4h trend" if (s.direction == "BUY") == (t == "UP") else "AGAINST the 4h trend"\ndef line(label, rows):\n    rs = [s.result_r for s in rows]\n    n = len(rs)\n    cum = peak = dd = 0.0\n    for r in rs:\n        cum += r\n        peak = max(peak, cum)\n        dd = min(dd, cum - peak)\n    ns = [net.get(s.signal_id) for s in rows]\n    ns = [x for x in ns if x is not None]\n    flag = "  LUCK n<20" if n < 20 else "  small n<100" if n < 100 else ""\n    print("  %-44s n %4d | avg %+.3f | median %+.3f | win %3.0f%% | total %+8.1fR | maxDD %7.1fR | net avg %s%s" % (\n        label[:44], n, sum(rs) / n, median(rs), 100.0 * sum(1 for r in rs if r > 0.05) / n, sum(rs), dd, ("%+.3f (n %d)" % (sum(ns) / len(ns), len(ns))) if ns else "NOT STORED", flag))\ndef table(title, key):\n    print("--", title, "--")\n    cells = defaultdict(list)\n    for s in sigs:\n        cells[(liq(s), str(key(s)))].append(s)\n    for k in sorted(cells):\n        line(k[0] + " · " + k[1], cells[k])\nprint("resolved real signals:", len(sigs), "| R as the Performance page counts it | net = after the cost estimate | a win is R above 0.05 | maxDD = deepest fall of the running sum, in time order")\nprint("PAPER results: a hypothesis, never a gate authority. A cell under n 20 is luck; judge from about 100.")\nif sigs:\n    table("0 the four liquidity groups", lambda s: "all")\n    table("1 by strategy family", lambda s: s.family)\n    table("2 by side", lambda s: s.direction)\n    table("3 BTC/ETH against the other pairs", lambda s: "BTC/ETH" if s.symbol in ("BTCUSDT", "ETHUSDT") else "other pairs")\n    table("4a by the market direction the scan stored", lambda s: s.market_regime or "not stored")\n    table("4b with or against the 4h trend of the pair itself", side)\n    table("4c side x market direction", lambda s: s.direction + " in " + (s.market_regime or "not stored"))\n    print("-- 5 signal timeframe: NOT A STORED DIMENSION (every signal is triggered by a closed 5m candle; the family sets the rest). By session instead --")\n    table("5 by session", lambda s: s.session or "not stored")\n    table("6a by month", lambda s: s.utc_day.strftime("%Y-%m"))\n    print("-- 6b month x market direction (all liquidity groups together) --")\n    cells = defaultdict(list)\n    for s in sigs:\n        cells[(s.utc_day.strftime("%Y-%m"), s.market_regime or "not stored")].append(s)\n    for k in sorted(cells):\n        line(k[0] + " · " + k[1], cells[k])\ndb.rollback()\ndb.close()' < /dev/null 2>&1 | cut -c1-175 ; echo "== R3 done =="
```

**HIS R3 PASTE (box clock 2026-12-26 20:13:45 UTC), with his words "yes add them to the exclusion list sir and
https://osiristrader.com/market check can get full market overview then you select what you want. think sir."**
Resolved real signals 1660. Each line: n | average R | win | total R | max drawdown | average NET R after the cost
estimate (the median is −1.000 in almost every cell and is left out here).
- **The four groups:** under 50M 716 | +0.066 | 35 % | +47.4 | −58.2 | net −0.176 · 50M-100M 311 | −0.050 | 32 % |
  −15.4 | −42.0 | net −0.278 · 100M-500M 450 | −0.038 | 31 % | −17.3 | −51.5 | net −0.256 · 500M+ 183 | +0.369 | 44 % |
  +67.6 | −15.9 | net +0.124.
- **Family:** PULLBACK_LIMIT 612 net −0.199 · 254 net −0.252 · 369 net −0.279 · 144 net +0.243 (the four groups in
  order); BREAKOUT_STOP 86 −0.054 · 55 −0.453 · 76 −0.127 · 37 −0.261; RANGE_EDGE_LIMIT 18 · 2 · 5 · 2 (luck).
- **Side:** BUY 140 net −0.337 · 36 −0.438 · 85 −0.537 · 28 −0.334; SELL 576 −0.136 · 275 −0.257 · 365 −0.190 ·
  155 +0.207.
- **BTC/ETH:** 500M+ 176 net +0.076 (7 other pairs there: luck); 100M-500M 32 net −0.247. Every other cell is "other
  pairs".
- **Market direction stored by the scan:** TRENDING_DOWN 412 −0.180 · 190 −0.325 · 290 −0.184 · 118 +0.244; RANGE
  280 −0.141 · 119 −0.200 · 131 −0.335 · 50 +0.060; TRENDING_UP 24 · 2 · 29 · 15 = 70 signals in all, every cell
  negative.
- **Pair's own 4h trend:** BEAR 550 −0.168 · 269 −0.259 · 349 −0.185 · 153 +0.227; BULL 140 −0.338 · 27 −0.549 ·
  77 −0.510 · 22 −0.578; FLAT 26 +0.542 · 15 · 24 −0.470 · 8.
- **Session, 500M+ only:** ASIA 55 net +0.448 · LONDON 42 +0.257 · LATE 20 +0.126 · NEW_YORK 66 −0.231 (each under
  100). Elsewhere only under-50M LATE (58, +0.063) is above zero.
- **Month:** 500M+ 2026-10 n 8 · 2026-11 75 net +0.149 · 2026-12 100 net +0.130. Month × direction, all groups:
  the only cell above zero after cost is 2026-12 TRENDING_DOWN (305, +0.035).
**READ BACK TO HIM:** after cost the scanner loses in the three groups under 500M (n 1,477, each cell above 300) and
is positive only at 500M+, which is BTC / ETH, PULLBACK_LIMIT, SELL. The whole sample is one falling market: BUY lost
in every group (n 289) but only 70 signals came in TRENDING_UP, so side and regime CANNOT be separated. PAPER: a
hypothesis, never a gate authority; no gate, floor or family was changed. Asked of the record next: the scanner's own
frozen families replayed offline on 2020-09..2025-08 (P1d).
**osiristrader.com/market:** refused by this window's network, then allowed by him on the approval card; SEEN
26 Dec about 20:20 UTC in a headless browser (title "Crypto Futures Market Overview"; USDT perpetuals of Binance,
Bybit, OKX, Bitget: Bitcoin, 24h futures volume against yesterday, breadth, average change, a fear-and-greed
composite, BTC dominance by futures volume, liquidations, open interest, long / short, funding, top gainers / losers,
volume leaders, most volatile, funding extremes, trade surge, unusual volume, buy pressure). Tokenized stocks and FX
(FOXCONN, BYD, IONQ, PFE, CIFR, GEV, USDJPY, CSCO …) filled its trade-surge, unusual-volume and buy-pressure lists.
Nothing of it was copied. What was selected, and what was not, is CHANGELOG 5.301 §4.

## BLOCK D1 — READ-ONLY (filed 2026-12-26 21:22 UTC): block S0 word for word, with a sixth section, Stock Hunter's stored data

His words of 26 Dec: "Merge and give final update for box and check data store and auto delete only for stockhunter
other wise server will full. thanks". Pull request 228 was merged on that word (head `91cc5cf`, 5.301). An update
block is not written from a paste that is hours old (LIVE BEFORE COMMAND), so this block comes first. Sections 1 to 5
are S0 of `docs/START_HERE.md`; section 6 reads, through the same read-only `P`: the database size and the share of
the `sh_` tables, the eight largest `sh_` tables, `sh_candidates` (rows, oldest, older than 60 days, of those never a
signal, rows with a signal), `sh_bars` by timeframe with first and last day, `sh_heartbeats` (rows, older than
30 days). Section 6 was tried here through the fake `docker` on a local Postgres 16 with made-up rows; sections 1 to
5 are S0 as tested before. NOT tried: the box. On the box the two counts over `sh_candidates` and `sh_bars` read the
whole table: some seconds each, statement timeout 120 s.

```bash
cd /srv/brotherbot && echo "== S0: the live state a new window starts from (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)" ; echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)" ; echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=120000" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "-- 2 the platform's watchers that are not GREEN --" ; w="$(P -Atc "select name || ' · ' || status || ' · ' || coalesce(to_char(last_run_at at time zone 'UTC','MM-DD HH24:MI'),'never') || ' UTC · ' || left(coalesce(detail,''), 200) from engineering_checks where status <> 'GREEN' order by status, name" 2>&1 | cut -c1-300)" ; echo "${w:-no row that is not GREEN (read the count on the next line before believing it)}" ; echo "watcher rows: $(P -Atc "select count(*) || '   GREEN ' || count(*) filter (where status='GREEN') || '   newest run ' || coalesce(to_char(max(last_run_at) at time zone 'UTC','MM-DD HH24:MI'),'none') || ' UTC' from engineering_checks" 2>&1 | cut -c1-160)" ; echo "-- 3 the newest three comparisons of MT5 against the platform --" ; echo "received (UTC) | login | series | differ | compared | missing | extra | different | shifted | clock" ; c="$(P -Atc "select to_char(received_at at time zone 'UTC','MM-DD HH24:MI') || ' | ' || mt5_login || ' | ' || series || ' | ' || n_differences || ' | ' || bars_compared || ' | ' || missing || ' | ' || extra || ' | ' || different || ' | ' || shifted || ' | ' || clock_status from compare_reports order by received_at desc limit 3" 2>&1 | cut -c1-200)" ; echo "${c:-NO ROWS in compare_reports}" ; echo "-- 4 the nightly backup and its off-server receipt --" ; /usr/bin/python3 -c $'import json,os\nr="backups/nightly"\ntry:\n    L=json.load(open(r+"/LAST.json"))\nexcept Exception as e:\n    print("LAST.json NOT READABLE:", type(e).__name__, str(e)[:120]); raise SystemExit(0)\nprint("last backup: file", os.path.basename(str(L.get("file"))), " bytes", L.get("bytes"), " ok", L.get("ok"), " finished", L.get("finished"), " reason", str(L.get("reason"))[:80])\ntry:\n    O=json.load(open(r+"/OFFSITE.json"))\nexcept Exception as e:\n    print("OFFSITE.json NOT READABLE:", type(e).__name__, str(e)[:120]); raise SystemExit(0)\nprint("off-server receipt: file", O.get("file"), " host", O.get("host"), " at", O.get("at"))\nprint("  the receipt names the last backup:", O.get("file")==os.path.basename(str(L.get("file"))), "  same sha256:", O.get("sha256")==L.get("sha256"))' 2>&1 | cut -c1-220 ; echo "-- 5 the last 24 hours --" ; echo "Traceback lines: app $(docker compose logs --since 24h app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 24h sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "-- 6 Stock Hunter's stored data (for its auto-delete) --" ; P -Atc "select 'database ' || pg_size_pretty(pg_database_size(current_database())) || ' · all sh_ tables ' || pg_size_pretty(sum(pg_total_relation_size(c.oid))) from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname = 'public' and c.relkind = 'r' and c.relname like 'sh\_%'" 2>&1 | cut -c1-160 ; P -Atc "select c.relname || ' · ' || pg_size_pretty(pg_total_relation_size(c.oid)) || ' · about ' || c.reltuples::bigint || ' rows' from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname = 'public' and c.relkind = 'r' and c.relname like 'sh\_%' order by pg_total_relation_size(c.oid) desc limit 8" 2>&1 | cut -c1-160 ; echo "sh_candidates: $(P -Atc "select count(*) || ' rows · oldest ' || coalesce(min(created_at)::date::text, 'none') || ' · older than 60 days ' || count(*) filter (where created_at < now() - interval '60 days') || ' · of those never a signal ' || count(*) filter (where created_at < now() - interval '60 days' and signal_id is null) || ' · rows with a signal, kept for good ' || count(*) filter (where signal_id is not null) from sh_candidates" 2>&1 | cut -c1-220)" ; echo "sh_bars by timeframe:" ; P -Atc "select tf || ' · ' || count(*) || ' rows · ' || min(ts)::date || ' to ' || max(ts)::date from sh_bars group by tf order by tf" 2>&1 | cut -c1-160 ; echo "sh_heartbeats: $(P -Atc "select count(*) || ' rows · older than 30 days ' || count(*) filter (where started_at < now() - interval '30 days') from sh_heartbeats" 2>&1 | cut -c1-160)" ; echo "== S0 done =="
```

**HIS D1 PASTE (box clock 2026-12-26 21:28:27 UTC).** Branch `claude/quirky-davinci-8wvfxd`, head `8db9557`, app 5.299
/ sweeper 5.299. Containers: app and sweeper Up 3 hours, **cryptohunter Up 9 days**, stockhunter, db, redis Up 10 days
(so cryptohunter runs the image of 17 Dec; by `git diff 851e7f2..91cc5cf -- cryptohunter/ config/` the only changes to
what its loop runs since then are 5.301's: the three study tables, the `studies` job, the four exclusions; the
terminal read models are not run by the loop). Watchers 20, GREEN 17: `shared_signal_ids` AMBER, `candle_freshness`
RED (AAPL, FX, DXY: 5 h without a 15m candle — my reading: a Saturday), `mt5_outside_witness` RED (1 of 310 series,
8 bars different, the same on 24, 25 and 26 Dec). Backup `brotherbot-20261225-2222.dump` ok True with its off-server
receipt and the same sha256. Traceback 0 and 0. **Disk 80G free of 193G, 59 % used** (93G free on 15 Dec: 13 GB in
eleven days while the database grew 10 → 11 GB; what took the rest is NOT READ — images, build cache, dumps and
container logs are the candidates of 15 Dec). **Section 6:** database 11 GB, all `sh_` tables 5,433 MB:
`sh_candidates` 2,634 MB · `sh_bars` 2,455 MB · `sh_universe` 181 MB · `sh_volume_profiles` 55 MB · `sh_heartbeats`
41 MB · `sh_signals` 25 MB · `sh_scan_runs` 10 MB · `sh_catalysts` 8 MB. `sh_candidates`: 794,484 rows, oldest
20 Oct; older than 60 days 76,860, of those never a signal 76,118; rows with a signal 5,922. `sh_bars`: 1d 2,407,392
rows (2021-11-30 to 2026-12-24); 5m 9,293,165 rows (2026-09-22 to 2026-12-24). `sh_heartbeats` 180,070 rows, 98,172
older than 30 days (his line reads `sh_heartbeats::` with two colons; why: NOT KNOWN). **Read:** 5.302 would delete
76,118 candidate rows and 98,172 heartbeats on its first evening (under its daily limit) and then hold
`sh_candidates` near its present size; **the table that will grow most is `sh_bars` 5m**: 9.3 M rows in 13.5 weeks,
kept 400 days by his decision of 5 Nov, so about 39 M rows (roughly 10 GB) by November 2027.

## BLOCK U12 — WRITES (filed 2026-12-26 21:37 UTC; given 26 Dec after his D1 paste above and his word "Merge and give final update for box")

Updates the box from 5.299 to 5.301: pull, build, restart of app, sweeper AND cryptohunter, a wait of six minutes,
then a read-only part. `stockhunter`, `db`, `redis` are not touched. It stops before anything is started when the
checkout is not on `claude/quirky-davinci-8wvfxd`, when the running app is not 5.299 or 5.301, or when the pull does
not bring 5.301 (so it also stops if 5.302 is merged first). The start creates three new tables by `create_all`; no
existing row is changed. Tried on a stand-in (fake docker / git; the read-only part for real against this tree with
synthetic rows and a stand-in server on port 8000): the good path, a wrong branch, a box on 5.297, a pull that
brought 5.302, a build that fails — in the four wrong cases nothing was started. NOT tried: Postgres, a real build,
a real restart, real Binance candles. Correct output ends `== U12 done ==`, with `app 5.301  sweeper 5.301
cryptohunter 5.301`, six routes `-> 302 to /login`, `heartbeat studies | COMPLETE`, three study-state rows
(BTCUSDT, ETHUSDT, SOLUSDT) and `plans 0`. Said to him: not between 22:15 and 22:45 UTC (the nightly backup).

```bash
cd /srv/brotherbot && echo "== U12: update the box to 5.301 (RESTARTS app, sweeper AND cryptohunter; stockhunter is not touched) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  cryptohunter $(docker compose exec -T cryptohunter python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.299" ] || [ "$v" = "5.301" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.301"' app/version.py && docker compose build --no-cache app && docker compose build sweeper cryptohunter && docker compose up -d app sweeper cryptohunter && sleep 360 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  cryptohunter $(docker compose exec -T cryptohunter python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the terminal routes asked WITHOUT a login, and the watchers (READ-ONLY) --" ; docker compose exec -T app python -c $'import urllib.error, urllib.request\nfrom collections import Counter\nfrom datetime import datetime, timezone\nfrom sqlalchemy import func\nfrom app.database import SessionLocal\nfrom app.models.platform import EngineeringCheck\nfrom cryptohunter.config import load_universe_rule\nfrom cryptohunter.models import ChHeartbeat, ChStudyPivot, ChStudyPlan, ChStudyState\nfrom cryptohunter.terminal_market import market\nfrom cryptohunter.terminal_research import research\nfrom cryptohunter.terminal_zigzag import zigzag\nclass NoRedirect(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\nop = urllib.request.build_opener(NoRedirect)\nfor path in ("/crypto-hunter/terminal", "/crypto-hunter/terminal/data?symbol=BTCUSDT", "/crypto-hunter/terminal/volume?symbol=BTCUSDT&tf=15m", "/crypto-hunter/terminal/research?symbol=BTCUSDT&tf=15m", "/crypto-hunter/terminal/market", "/crypto-hunter/terminal/zigzag?symbol=BTCUSDT&tf=15m"):\n    try:\n        r = op.open("http://127.0.0.1:8000" + path, timeout=30)\n        code, loc = r.status, ""\n    except urllib.error.HTTPError as e:\n        code, loc = e.code, str(e.headers.get("location") or "")\n    except Exception as e:\n        code, loc = "NOT READ " + type(e).__name__, str(e)[:80]\n    print("  GET", path, "->", code, ("to " + loc) if loc else "")\ndb = SessionLocal()\ntry:\n    now = datetime.now(timezone.utc)\n    rows = db.query(EngineeringCheck).order_by(EngineeringCheck.name).all()\n    c = Counter(r.status for r in rows)\n    print("watchers", len(rows), "|", "  ".join(k + " " + str(c[k]) for k in ("GREEN", "AMBER", "RED", "UNKNOWN") if c[k]))\n    for r in rows:\n        if r.status != "GREEN":\n            print("  ", r.name, "|", r.status, "| ran", str(r.last_run_at)[:19], "|", str(r.detail or "")[:160])\n    print("-- 3 the cryptohunter service after its restart --")\n    for job in ("scan", "deliver", "outcomes", "studies"):\n        h = db.query(ChHeartbeat).filter_by(job=job).order_by(ChHeartbeat.started_at.desc()).first()\n        print("  heartbeat", job, "|", "NONE YET" if h is None else (h.status + " | started " + str(h.started_at)[:19] + " | " + str(h.counts)[:230] + ((" | " + h.note) if h.note else "")))\n    print("  study tables: state", db.query(func.count(ChStudyState.id)).scalar(), "| pivots", db.query(func.count(ChStudyPivot.id)).scalar(), "| plans", db.query(func.count(ChStudyPlan.id)).scalar(), "(0 plans is right at the first run: plans are forward only)")\n    for st in db.query(ChStudyState).order_by(ChStudyState.symbol).all():\n        print("    ", st.symbol, st.tf, "| first run", str(st.first_run_at)[:19], "| read through", str(st.processed_through)[:16], "| seeded bars", st.seeded_bars, "pivots", st.seeded_pivots, "| source", st.data_source, "|", st.note[:110])\n    listed = load_universe_rule()["exclude_bases_tokenized_stocks"]\n    print("  tokenized-stock list in this image:", len(listed), "bases | the four new ones in it:", all(x in listed for x in ("NVDAB", "MUB", "MSTRB", "SKHYB")))\n    print("-- 4 what the new screens read --")\n    t = research("BTCUSDT", "15m")\n    print("  Tester BTCUSDT 15m: tested", t.get("tested"), "| SPOT", (t.get("markets") or {}).get("SPOT", {}).get("counts"), "|", (t.get("error") or "no error")[:120])\n    m = market(db, now, 5, "", "", 5, 6.0)\n    sn = m.get("snapshot") or {}\n    print("  Market overview: list", sn.get("state"), "| age h", sn.get("age_h"), "| pairs by layer", m.get("counts"), "|", str(m.get("error") or "no error")[:120])\n    for sym in ("BTCUSDT", "XRPUSDT"):\n        z = zigzag(db, sym, "15m", now, 300)\n        print("  ZigZag", sym, "15m:", (z.get("error") or ("pivots " + str(len(z.get("pivots") or [])) + " | open plans " + str(len(z.get("plans_open") or [])) + " | recorder " + str((z.get("recorder") or {}).get("state")) + " | executable " + str(z.get("executable"))))[:200])\nfinally:\n    db.close()' < /dev/null 2>&1 | cut -c1-330 | tail -n 60 ; echo "Traceback lines since the restart: app $(docker compose logs --since 8m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 8m sweeper 2>&1 < /dev/null | grep -acF Traceback)  cryptohunter $(docker compose logs --since 8m cryptohunter 2>&1 < /dev/null | grep -acF Traceback)" ; echo "== U12 done ==" ; }
```

**HIS U12 PASTE (read 26 Dec 2026 about 21:57 UTC): DONE, as the block said.** `app 5.301  sweeper 5.301
cryptohunter 5.301  head 91cc5cf`; app, sweeper, cryptohunter `Up 6 minutes`, stockhunter / db / redis Up 10 days;
the six terminal routes `-> 302 to /login?next=…`; watchers 20 · GREEN 17 AMBER 1 RED 2 (the three standing rows of
D1). Cryptohunter: `scan` COMPLETE at 21:50:24 (universe 763, admitted 6, evaluated 6); `deliver` COMPLETE; `outcomes`
COMPLETE (computed 33); **`studies` COMPLETE at 21:50:39 — enabled True, pairs 3, plans written 0**; study tables
`state 3 | pivots 1234 | plans 0`; BTCUSDT / ETHUSDT / SOLUSDT 15m first run 21:48:10, each seeded from 4,000 stored
closed Binance bars (2026-11-15 05:45Z to 2026-12-26 21:30Z), pivots 209 / 408 / 256; the four new exclusions in the
image True. Tester BTCUSDT 15m: tested True, SPOT ROBUST 0 / NOT ROBUST 9. Market overview: list LIST, age 0.06 h,
CORE 1, ACTIVE 5, NOT SCANNED 514, EXCLUDED 243, UNUSUAL 29, total 763. ZigZag BTCUSDT 15m: pivots 11, open plans 0,
recorder LIVE, executable False; XRPUSDT: NOT RECORDED. Traceback 0 / 0 / 0. `== U12 done ==`. His paste began at the
container lines of `up`: the lines before are NOT SEEN. NOT SEEN either: the page in his browser.

## BLOCK U13 — WRITES (filed 2026-12-26 22:00 UTC; given after his U12 paste above and his words "if all done then marge and finish work. why lot fail?")

Pull request 229 (5.302) was merged on that word. U13 updates the box from 5.301 to 5.302: pull, build, restart of
app, sweeper AND stockhunter, a wait of four minutes, then a read-only part. `cryptohunter`, `db`, `redis` are not
touched. It stops before anything is started when the checkout is not on `claude/quirky-davinci-8wvfxd`, when the
running app is not 5.301 or 5.302, or when the pull does not bring 5.302. **After it, `stockhunter` deletes rows by
the rule of 5.302 at the first loop turn after 21:00 New York (02:00 UTC), every day:** by his D1 paste about 76,000
`sh_candidates` rows and 98,000 heartbeats the first time. Said to him: run it after 22:45 UTC, so the nightly dump
of 22:22 UTC is finished and holds those rows. Tried on a stand-in (fake docker / git; the read-only part for real
against this tree, sqlite, made-up rows): the good path, a wrong branch, a box on 5.299, a pull that did not bring
5.302, a build that fails — in the four wrong cases nothing was started. NOT tried: Postgres, a real build, a real
restart, the clean-up on the box's tables. The read-only part reads the settings as the APP container sees them; if
`.env` gives `stockhunter` other values, the service's own `retention` heartbeat is what counts. Correct output ends
`== U13 done ==`, with `app 5.302  sweeper 5.302  stockhunter 5.302` and `heartbeat retention | NONE YET` before
21:00 New York.

```bash
cd /srv/brotherbot && echo "== U13: update the box to 5.302 (RESTARTS app, sweeper AND stockhunter; cryptohunter is not touched) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  stockhunter $(docker compose exec -T stockhunter python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.301" ] || [ "$v" = "5.302" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.302"' app/version.py && docker compose build --no-cache app && docker compose build sweeper stockhunter && docker compose up -d app sweeper stockhunter && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  stockhunter $(docker compose exec -T stockhunter python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 Stock Hunter after its restart, and what waits for the clean-up (READ-ONLY) --" ; docker compose exec -T app python -c $'from datetime import datetime, timedelta, timezone\nfrom zoneinfo import ZoneInfo\nfrom sqlalchemy import func\nfrom app.database import SessionLocal\nfrom stockhunter.models import ShCandidate, ShHeartbeat, ShScanRun, ShSignal\nfrom stockhunter.retention import MAX_ROWS_PER_DAY, RULE\nfrom stockhunter.settings import get_sh_settings\ns = get_sh_settings()\nnow = datetime.now(timezone.utc)\nprint("  rule", RULE, "| candidates kept", s.candidates_retention_days, "days | heartbeats kept", s.heartbeats_retention_days, "days | 5m bars kept", s.bars_5m_retention_days, "days | at most", MAX_ROWS_PER_DAY, "candidate rows an evening")\nprint("  New York time now", now.astimezone(ZoneInfo("America/New_York")).strftime("%a %H:%M"), "| the clean-up runs once a day, at the first loop turn after 21:00 New York")\ndb = SessionLocal()\ntry:\n    for job in ("scan", "deliver", "outcomes", "retention"):\n        h = db.query(ShHeartbeat).filter_by(job=job).order_by(ShHeartbeat.started_at.desc()).first()\n        print("  heartbeat", job, "|", ("NONE YET (right before the first 21:00 New York)" if job == "retention" else "NONE YET") if h is None else (h.status + " | started " + str(h.started_at)[:19] + " | " + str(h.counts)[:200] + ((" | " + h.note) if h.note else "")))\n    cut = now - timedelta(days=s.candidates_retention_days)\n    old_runs = db.query(ShScanRun.run_id).filter(ShScanRun.started_at < cut)\n    print("  sh_candidates:", db.query(func.count(ShCandidate.id)).scalar(), "rows | waiting for the clean-up (old run, never a signal)", db.query(func.count(ShCandidate.id)).filter(ShCandidate.run_id.in_(old_runs), ShCandidate.signal_id.is_(None)).scalar(), "| with a signal, kept", db.query(func.count(ShCandidate.id)).filter(ShCandidate.signal_id.isnot(None)).scalar())\n    print("  sh_heartbeats:", db.query(func.count(ShHeartbeat.id)).scalar(), "rows | older than", s.heartbeats_retention_days, "days", db.query(func.count(ShHeartbeat.id)).filter(ShHeartbeat.started_at < now - timedelta(days=s.heartbeats_retention_days)).scalar())\n    print("  sh_signals:", db.query(func.count(ShSignal.id)).scalar(), "rows (the clean-up never touches them: this number must not fall)")\nfinally:\n    db.close()' < /dev/null 2>&1 | cut -c1-330 | tail -n 30 ; echo "Traceback lines since the restart: app $(docker compose logs --since 6m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 6m sweeper 2>&1 < /dev/null | grep -acF Traceback)  stockhunter $(docker compose logs --since 6m stockhunter 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== U13 done ==" ; }
```

**HIS U13 PASTE (read 26 Dec 2026 about 22:15 UTC): DONE, as the block said.** `app 5.302  sweeper 5.302  stockhunter
5.302  head 2134bf4`; app, sweeper, stockhunter `Up 4 minutes`, cryptohunter Up 24 minutes, db / redis Up 10 days.
Rule `stock_hunter-retention-v1`: candidates 60 days, heartbeats 30 days, 5m bars 400 days, at most 250,000 rows an
evening. New York time Sat 17:12 (so he ran it about 22:08 UTC, before the 22:45 I named; the nightly dump of 22:22
is NOT SEEN — S0 tomorrow shows it). Heartbeats: `scan` SKIPPED "market closed (weekend)"; `deliver` COMPLETE;
`outcomes` COMPLETE (computed 219); **`retention` NONE YET**. `sh_candidates` 794,484 rows, 76,718 waiting for the
clean-up, 5,922 with a signal; `sh_heartbeats` 180,155 rows, 98,257 older than 30 days; `sh_signals` 4,600.
Traceback 0 / 0 / 0. Disk 79G free of 193G, 60 % used. `== U13 done ==`. **NOT SEEN: the first clean-up itself (02:00
UTC 27 Dec).** His paste began at the `app 5.302` line.

## BLOCK Y3 — READ-ONLY (filed 2026-12-26 22:22 UTC; his words after the U13 paste: "i want this system can run without hand minimum 1 year sir")

He asked the same on 15 Dec ("Make it stable that next 1 year can run system without problem"); Y1 and Y2 were read
on 16 Dec (`docs/OPEN_ITEMS.md`, entries of 16 Dec). Since then: the log limit (5.283), 7 dumps kept with an
off-server copy, the Stock Hunter rule (5.302). Still open from that read, each his word: about 17 GB of docker build
cache and unused images (more after four builds today); the 59 hand-made `pre-*` files (10.55 GB, undo material);
rules for `ch_candidates` and `webhook_logs`; the Windows half. Y3 is block Y1 word for word without its section 1
(DXY / VIX), plus one line that counts the `pre-*` files, the nightly folder and the number of dumps kept. Y1 ran on
the box on 16 Dec; the new line was tried here on made-up files; `bash -n` passes. NOT tried: Y3 as a whole on the
box. It opens one outbound connection to our own site to read the certificate.

```bash
cd /srv/brotherbot && echo "== Y3: one year without hands - what fills up, expires or restarts (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)  app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=120000" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; echo "-- 2. the disk, the nightly dumps (date and size), docker's own count --" ; df -h / | tail -1 ; du -sh backups 2>/dev/null || echo "backups: NOT READABLE by this user" ; ls -l --time-style=+%Y-%m-%d backups/nightly/brotherbot-*.dump 2>/dev/null | awk '{printf "  dump %s  %.2f GB\n", $6, $5/1073741824}' ; echo "  hand-made pre-* files in backups: $(ls backups 2>/dev/null | grep -c "^pre-")   nightly folder: $(du -sh backups/nightly 2>/dev/null | cut -f1)   kept by the backup: $(grep -o '"keep": *[0-9]*' backups/nightly/LAST.json 2>/dev/null)" ; docker system df < /dev/null ; echo "-- 3. the database, its 12 largest tables, and the rows each growing table took in the last 7 days --" ; P -c "select pg_size_pretty(pg_database_size(current_database())) as database_size" ; P -c "select c.relname as table_name, pg_size_pretty(pg_total_relation_size(c.oid)) as total_size, pg_total_relation_size(c.oid) as bytes, c.reltuples::bigint as rows_estimate from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname = 'public' and c.relkind = 'r' order by pg_total_relation_size(c.oid) desc limit 12" ; P -c "select 'lane_observations' as table_name, count(*) as rows_7d, to_char(min(created_at) at time zone 'UTC','YYYY-MM-DD') as oldest_in_7d from lane_observations where created_at > now()-interval '7 days' union all select 'webhook_logs', count(*), to_char(min(created_at) at time zone 'UTC','YYYY-MM-DD') from webhook_logs where created_at > now()-interval '7 days' union all select 'sh_candidates', count(*), to_char(min(created_at) at time zone 'UTC','YYYY-MM-DD') from sh_candidates where created_at > now()-interval '7 days' union all select 'ch_candidates', count(*), to_char(min(created_at) at time zone 'UTC','YYYY-MM-DD') from ch_candidates where created_at > now()-interval '7 days' union all select 'sh_bars', count(*), to_char(min(ingested_at) at time zone 'UTC','YYYY-MM-DD') from sh_bars where ingested_at > now()-interval '7 days' union all select 'ch_candles', count(*), to_char(min(ingested_at) at time zone 'UTC','YYYY-MM-DD') from ch_candles where ingested_at > now()-interval '7 days' union all select 'metal_telemetry', count(*), to_char(min(received_at) at time zone 'UTC','YYYY-MM-DD') from metal_telemetry where received_at > now()-interval '7 days' union all select 'market_snapshots', count(*), to_char(min(timestamp_utc) at time zone 'UTC','YYYY-MM-DD') from market_snapshots where timestamp_utc > now()-interval '7 days'" ; P -c "select 'oldest row kept' as what, (select to_char(min(created_at) at time zone 'UTC','YYYY-MM-DD') from webhook_logs) as webhook_logs, (select to_char(min(received_at) at time zone 'UTC','YYYY-MM-DD') from metal_telemetry) as metal_telemetry, (select to_char(min(created_at) at time zone 'UTC','YYYY-MM-DD') from lane_observations) as lane_observations" ; echo "-- 4. the web certificate and what renews it --" ; echo | openssl s_client -servername app.signalmesh.dev -connect app.signalmesh.dev:443 2>/dev/null | openssl x509 -noout -enddate -issuer 2>/dev/null || echo "certificate: NOT READABLE from this box" ; systemctl list-timers --all --no-pager 2>/dev/null | grep -i -E 'certbot|acme|backup|brotherbot' || echo "no timer named certbot, acme, backup or brotherbot" ; echo "scheduled lines in this user's crontab (schedule and first word only): $(crontab -l 2>/dev/null | grep -c -E '^[0-9*@]')" ; crontab -l 2>/dev/null | grep -E '^[0-9*@]' | awk '{ if (substr($1,1,1) == "@") print "  " $1, $2 ; else print "  " $1, $2, $3, $4, $5, $6 }' ; echo "-- 5. the machine and the containers: uptime, memory, restarts, log size limit --" ; uptime ; free -m | sed -n '1,2p' ; docker stats --no-stream --format '  {{.Name}}  mem {{.MemUsage}}  cpu {{.CPUPerc}}' < /dev/null ; for c in $(docker compose ps -q < /dev/null) ; do docker inspect -f '  {{.Name}}  restarts={{.RestartCount}}  started={{.State.StartedAt}}  log={{.HostConfig.LogConfig.Type}} {{.HostConfig.LogConfig.Config}}' "$c" < /dev/null ; f="$(docker inspect -f '{{.LogPath}}' "$c" < /dev/null)" ; echo "     log file size: $( { du -h "$f" 2>/dev/null || echo 'NOT READABLE by this user' ; } | awk '{print $1, $2, $3, $4, $5}')" ; done ; echo "== Y3 done =="
```

**HIS Y3 PASTE (box clock 2026-12-26 22:25:15 UTC), read.** Branch `claude/quirky-davinci-8wvfxd`, head `2134bf4`,
app 5.302.
- **Disk:** 193G, 115G used, 79G free (60 %). `backups` 30G: the nightly folder 19G with 14 dumps (12 Dec 1.21 GB
  to 25 Dec 1.37 GB; the crontab line carries `BACKUP_KEEP=14`, so the script's default of 7 is not what runs), and
  15 hand-made `pre-*` files (59 on 16 Dec; who removed 44 and when: NOT KNOWN to this window).
- **Docker:** images 27.01 GB (5.527 GB reclaimable), volumes 22.57 GB, **build cache 24.57 GB, 22.56 GB
  reclaimable** (about 17 GB of cache and unused images on 15 Dec).
- **Database 11 GB.** `sh_candidates` 2,634 MB · `sh_bars` 2,455 · `metal_telemetry` 1,480 · `ch_candidates` 1,135 ·
  `candles` 1,127 · `lane_observations` 855 · `webhook_logs` 445 · `ch_candles` 184 · `sh_universe` 181 ·
  `decision_events` 152 · `signal_events` 149 · `quarantined_rows` 141. Rows of the last 7 days: `webhook_logs`
  181,753 · `metal_telemetry` 163,509 · `lane_observations` 63,616 · `sh_candidates` 61,911 · `sh_bars` 491,781 ·
  `ch_candles` 48,143 · `ch_candidates` 25,996 · `market_snapshots` 139. Oldest row: `webhook_logs` 31 Jul,
  `lane_observations` 14 Aug, `metal_telemetry` 7 Oct (its row count, 318,292, is two weeks of rows, so the 14-day
  rule works; why a row of 7 Oct is still there: NOT KNOWN).
- **Certificate** ends 21 Feb 2027; `certbot.timer` ran 9 minutes before the paste. Crontab: three lines (two every
  5 minutes, the backup at 23:22 box time = 22:22 UTC).
- **Machine:** up 10 days 3:30 (so it rebooted on 16 Dec and db / redis came back by themselves at 18:56:06 UTC:
  a reboot is survived); load 7.59 while the nightly dump ran and three containers were 17 minutes old (db 165 %,
  sweeper 160 %, app 69 % CPU). Memory 11,960 MB, 6,499 available. Sweeper 705.9 MiB of 3 GiB at 17 minutes (836
  MiB at 1 h 45 and 1,083 MiB at 11 h on 15-16 Dec): **the slope over days is still NOT KNOWN.** Restarts 0 on all
  six. Log limit on app and sweeper only (`max-size 100m`, `max-file 10`); cryptohunter, stockhunter, db, redis
  have none (measured 16 Dec: 0 to 0.1 MB a day). The Terminal's container: 1.177 GiB of 2 GiB (not this window's).

**Correction of my own sentence of 22:20 UTC ("full in about two to three months"): WRONG as a forecast.** The 14 GB
that went between 15 and 26 Dec are mostly the build cache of about twenty releases (17 → 24.6 GB) and images, plus
dumps that grew with the database and 1 GB of database. In a year without hands there is no build.

**The year, straight line, my arithmetic (weak points: one holiday week of rows; other projects on the box not
counted; no build assumed).** Database growth a year: `ch_candidates` about 5.5 GB (962 → 1,135 MB in 11 days),
`lane_observations` about 5 GB (703 → 855), `webhook_logs` about 2.7 GB (365 → 445), `sh_bars` about 6.5 GB more
until its 400 days are full, `candles` about 1.4 GB, the rest about 2 GB; `sh_candidates` stops near its size
(5.302), `metal_telemetry` and `ch_candles` are held by their rules. Database about 34 GB in December 2027. A dump
is about one eighth of the database: 14 dumps of about 4.2 GB = about 59 GB (19 today).
- As it stands: 115 + 23 (database) + 40 (dumps) + 2 (logs) = **about 180 GB of 193 GB.** It fits by 13 GB, and
  every build adds 1 to 2 GB.
- With the build cache cleared (−22.5) and 7 dumps kept (−30 at the year's end): **about 125 GB, 65 %.**
- With a rule for `ch_candidates` and `webhook_logs` as well: about 8 GB less again.

## BLOCK C1 — WRITES TO DOCKER'S CACHE ONLY (filed 2026-12-26 22:29 UTC; given after his Y3 paste)

`docker builder prune -af` (all unused build cache: 22.56 GB by his paste) and `docker image prune -f` (images with
no tag and no container only — NOT `-a`: the 5.5 GB of unused tagged images may belong to the other projects). No
container, volume, database row or backup file is touched; nothing restarts. The box is shared: the other projects'
build cache goes too, and the next build of any project is slower once. Tried here with a fake `docker` (the flow
and the lines print); `bash -n` passes. NOT tried: a real docker. Correct output ends `== C1 done ==`.

```bash
cd /srv/brotherbot && echo "== C1: clear docker's build cache and dangling images (DELETES build cache only; no container, volume, database row or backup file) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; echo "disk before: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; docker system df < /dev/null ; echo "-- build cache --" ; docker builder prune -af < /dev/null 2>&1 | tail -n 1 ; echo "-- images that no tag and no container uses --" ; docker image prune -f < /dev/null 2>&1 | tail -n 1 ; echo "-- after --" ; docker system df < /dev/null ; echo "containers of this project still up: $(docker compose ps --format '{{.Service}}' < /dev/null 2>&1 | tr '\n' ' ')" ; echo "disk after: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== C1 done =="
```

**HIS C1 PASTE (box clock 2026-12-26 22:31:13 UTC): DONE.** Before: 78G free, build cache 24.57 GB (22.56 GB
reclaimable). `docker builder prune` printed `Total:  24.57GB` (the whole cache, not only the 22.56 GB counted as
reclaimable); `docker image prune` reclaimed 0B. After: build cache 0 B; images 27.01 GB, containers and volumes
unchanged; the six containers of this project up; **100G free of 193G, 49 % used.** His words with it: "Do Both if
no error happend." — to my question whether 7 nightly dumps should be kept instead of 14 and whether the auto-delete
should be built for Crypto Hunter's candidates and the webhook log.

## BLOCK K7 — WRITES ONE WORD IN THE CRONTAB (filed 2026-12-26 22:40 UTC; his word above)

`BACKUP_KEEP=14` becomes `BACKUP_KEEP=7` on the backup's line (his Y3 paste showed `22 23 * * * BACKUP_KEEP=14`). It
keeps the crontab as it was in a file in the home folder (mode 600, not printed), builds the new one beside it,
installs it only when it has the same number of lines, exactly one `BACKUP_KEEP=7`, and differs from the old one in
one line. It deletes no file: the next nightly run (22:22 UTC) removes the oldest dumps down to 7 after its own dump
is verified, and prunes the off-server folder to the same count (`scripts/backup.sh`). Why 14 was kept: until an
off-server copy existed (record of 16 Dec); the receipt of 25 Dec shows one. Tried here with a stand-in `crontab`:
the good path (one line changed, 4 lines before and after), a second run (NOT CHANGED), two matching lines (NOT
CHANGED), an install that is refused (old crontab still there), and a crontab holding secret words (none printed).
**My first version piped `crontab -l` into `crontab -` and my stand-in emptied the crontab: rewritten before it was
given** (a real crontab reads its input first, but the block no longer depends on that). NOT tried: the box. Correct
output ends `== K7 done ==` with `CHANGED:` and `with BACKUP_KEEP=7: 1`.

**HIS K7 PASTE (box clock 2026-12-26 22:42:19 UTC): DONE.** One line with `BACKUP_KEEP=14` before, 3 lines; `CHANGED:
one line differs, the same number of lines`; the old crontab kept in his home folder; now 3 lines, `BACKUP_KEEP=7`
on one, `=14` on none, 3 scheduled lines (`22 23 * * * BACKUP_KEEP=7`). 14 dumps on the disk (the run of 27 Dec 22:22
UTC removes 7: NOT SEEN yet). Disk 101G free of 193G, 49 % used.

```bash
cd /srv/brotherbot && echo "== K7: keep 7 nightly dumps instead of 14 (CHANGES ONE WORD in this user's crontab; deletes no file itself) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; n="$(crontab -l 2>/dev/null | grep -c 'BACKUP_KEEP=14')" ; echo "crontab lines with BACKUP_KEEP=14 before: $n   all lines before: $(crontab -l 2>/dev/null | wc -l)" ; if [ "$n" = "1" ] ; then f="$HOME/crontab-before-keep7-$(date -u +%Y%m%d-%H%M%S).txt" ; ( umask 077 ; crontab -l > "$f" && sed 's/BACKUP_KEEP=14/BACKUP_KEEP=7/' "$f" > "$f.new" ) && [ -s "$f" ] && [ "$(wc -l < "$f")" = "$(wc -l < "$f.new")" ] && [ "$(grep -c 'BACKUP_KEEP=7' "$f.new")" = "1" ] && [ "$(diff "$f" "$f.new" | grep -c '^[<>]')" = "2" ] && crontab "$f.new" && echo "CHANGED: one line differs, the same number of lines. The crontab as it was is kept in $f (not printed)" || echo "NOT CHANGED: the new crontab did not pass its check; the old one is still installed" ; else echo "NOT CHANGED: this block changes it only when exactly one line has BACKUP_KEEP=14" ; fi ; echo "now: all lines: $(crontab -l 2>/dev/null | wc -l)   with BACKUP_KEEP=7: $(crontab -l 2>/dev/null | grep -c 'BACKUP_KEEP=7')   with BACKUP_KEEP=14: $(crontab -l 2>/dev/null | grep -c 'BACKUP_KEEP=14')   scheduled lines: $(crontab -l 2>/dev/null | grep -c -E '^[0-9*@]')" ; crontab -l 2>/dev/null | grep -E '^[0-9*@]' | awk '{ if (substr($1,1,1) == "@") print "  " $1, $2 ; else print "  " $1, $2, $3, $4, $5, $6 }' ; echo "dumps on the disk now: $(ls backups/nightly/brotherbot-*.dump 2>/dev/null | wc -l) (the next nightly run, 22:22 UTC, removes the oldest down to 7 after its own dump is verified)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== K7 done =="
```

## BLOCK U15 — WRITES (filed 2026-12-26 23:27 UTC; for 5.303 + 5.304, to be given only after his "merge")

It replaces block U14, which was written for 5.303 alone and was never given. His words of 26 Dec for 5.304: "Build any
asset view only and show what indicator exitis . no store or nothing modifying old anything. as like trading view so i
can see any asset in phone." and "even gold silver any binace asset".

Updates the box from 5.302 to 5.304: pull, build, restart of app, sweeper AND cryptohunter, a wait of six minutes, then
three read-only parts. `stockhunter`, `db`, `redis` are not touched. It stops before anything is started when the
checkout is not on `claude/quirky-davinci-8wvfxd`, when the running app is not 5.302 / 5.303 / 5.304, or when the pull
does not bring 5.304. **After it the two keeping rules of 5.303 run at once:** Crypto Hunter's at its first loop turn
(any hour from 02:00 UTC on), the webhook log's at the first sweep, 20,000 rows every ten minutes until done (about half
a day). Part 3 asks the new page's three addresses without a login (a redirect to the login is the right answer) and
reads Binance SPOT from the box: the list with its gold symbols and three charts (BTCUSDT, PAXGUSDT, XAUTUSDT) — about
130 request weight, nothing stored. **A line `NOT READ` there means Binance did not answer the box: an answer about the
page, not a fault of the update.** The page is SPOT ONLY: no futures address is asked (rule of 5.298). Tried on a
stand-in (fake docker / git; the read-only parts for real against this tree): the good path, a wrong branch, a box on
5.301, a pull that did not bring 5.304, a build that fails — in the four wrong cases nothing was started. NOT tried:
Postgres for the read-only parts, a real build, a real restart. Correct output ends `== U15 done ==`. LIVE BEFORE
COMMAND: it is handed over only against a paste of the same hour.

```bash
cd /srv/brotherbot && echo "== U15: update the box to 5.304 (RESTARTS app, sweeper AND cryptohunter; stockhunter is not touched) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  cryptohunter $(docker compose exec -T cryptohunter python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.302" ] || [ "$v" = "5.303" ] || [ "$v" = "5.304" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.304"' app/version.py && docker compose build --no-cache app && docker compose build sweeper cryptohunter && docker compose up -d app sweeper cryptohunter && sleep 360 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  cryptohunter $(docker compose exec -T cryptohunter python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the two new keeping rules: what they are set to, what they did, what still waits (READ-ONLY) --" ; docker compose exec -T app python -c $'from datetime import datetime, timedelta, timezone\nfrom sqlalchemy import func\nfrom app.config import get_settings\nfrom app.database import SessionLocal\nfrom app.models.platform import WebhookLog\nfrom app.services.keeping import MAX_ROWS_PER_RUN, TELEMETRY_ENDPOINTS\nfrom cryptohunter.models import ChCandidate, ChHeartbeat, ChScanRun, ChSignal\nfrom cryptohunter.settings import get_ch_settings\ns = get_ch_settings()\ndays = int(get_settings().webhook_telemetry_receipts_retention_days)\nnow = datetime.now(timezone.utc)\nprint("  Crypto Hunter: candidates kept", s.candidates_retention_days, "days | heartbeats kept", s.heartbeats_retention_days, "days | 5m candles", s.candles_5m_retention_days, "| 15m candles", s.candles_15m_retention_days)\nprint("  webhook log: telemetry receipts kept", days, "days | at most", MAX_ROWS_PER_RUN, "rows a run, every 10 minutes until done, then once a day")\ndb = SessionLocal()\ntry:\n    for job in ("scan", "studies", "retention"):\n        h = db.query(ChHeartbeat).filter_by(job=job).order_by(ChHeartbeat.started_at.desc()).first()\n        print("  heartbeat", job, "|", "NONE YET" if h is None else (h.status + " | started " + str(h.started_at)[:19] + " | " + str(h.counts)[:230] + ((" | " + h.note) if h.note else "")))\n    cut = now - timedelta(days=s.candidates_retention_days)\n    old_runs = db.query(ChScanRun.run_id).filter(ChScanRun.started_at < cut)\n    print("  ch_candidates:", db.query(func.count(ChCandidate.id)).scalar(), "rows | still waiting (old run, never a signal)", db.query(func.count(ChCandidate.id)).filter(ChCandidate.run_id.in_(old_runs), ChCandidate.signal_id.is_(None)).scalar(), "| with a signal, kept", db.query(func.count(ChCandidate.id)).filter(ChCandidate.signal_id.isnot(None)).scalar(), "| ch_signals", db.query(func.count(ChSignal.id)).scalar(), "(must not fall)")\n    print("  ch_heartbeats:", db.query(func.count(ChHeartbeat.id)).scalar(), "rows | older than", s.heartbeats_retention_days, "days", db.query(func.count(ChHeartbeat.id)).filter(ChHeartbeat.started_at < now - timedelta(days=s.heartbeats_retention_days)).scalar())\n    print("  webhook_logs by endpoint (rows | oldest | newest):")\n    for ep, n, lo, hi in db.query(WebhookLog.endpoint, func.count(WebhookLog.id), func.min(WebhookLog.created_at), func.max(WebhookLog.created_at)).group_by(WebhookLog.endpoint).order_by(func.count(WebhookLog.id).desc()).limit(14).all():\n        print("    ", ("DELETED AFTER " + str(days) + " DAYS" if ep in TELEMETRY_ENDPOINTS else "kept for good       "), "|", str(ep)[:40], "|", n, "|", str(lo)[:10], "|", str(hi)[:16])\n    print("  telemetry receipts still older than", days, "days:", db.query(func.count(WebhookLog.id)).filter(WebhookLog.endpoint.in_(TELEMETRY_ENDPOINTS), WebhookLog.created_at < now - timedelta(days=days)).scalar(), "(falls by up to", MAX_ROWS_PER_RUN, "every 10 minutes; 3 or fewer when done)")\nfinally:\n    db.close()' < /dev/null 2>&1 | cut -c1-330 | tail -n 40 ; echo "-- 3 the any-asset chart page: is it there, and does THIS box reach Binance spot (READ-ONLY; asks Binance public data, stores nothing) --" ; docker compose exec -T app python -c $'import http.client\nfrom datetime import datetime, timezone\nfrom app.services.asset_viewer import market_list, view\nfrom app.services.asset_viewer_feed import get_feed\nfor path in ("/crypto-hunter/viewer", "/crypto-hunter/viewer/data?symbol=BTCUSDT", "/crypto-hunter/viewer/list"):\n    try:\n        c = http.client.HTTPConnection("127.0.0.1", 8000, timeout=10)\n        c.request("GET", path)\n        r = c.getresponse()\n        print("  page", path, "| HTTP", r.status, "| to", r.getheader("location"), "| (a redirect to the login = the page is there and closed to a stranger)")\n        c.close()\n    except Exception as exc:\n        print("  page", path, "| NOT REACHED:", type(exc).__name__)\nf = get_feed()\nfor mk in ("spot",):\n    l = market_list(f, mk, datetime.now(timezone.utc))\n    gs = [r["s"] for r in l["rows"] if r["s"][:3] in ("XAU", "XAG") or r["s"][:4] == "PAXG"]\n    print("  list", mk, "|", ("NOT READ: " + str(l.get("kind")) + " " + str(l.get("error"))[:110]) if l.get("error") else (str(l["n"]) + " symbols trading | gold and silver symbols: " + " ".join(gs[:14])))\nfor mk, sy in (("spot", "BTCUSDT"), ("spot", "PAXGUSDT"), ("spot", "XAUTUSDT")):\n    d = view(f, mk, sy, "15m", datetime.now(timezone.utc))\n    if d.get("error"):\n        print("  chart", mk, sy, "| NOT READ:", d.get("kind"), str(d.get("error"))[:110])\n    else:\n        c, p = d["chart"], d["plan"]\n        print("  chart", mk, sy, "|", c["n"], "closed 15m bars |", c["freshness"]["state"], "| last close", c["candles"][-1]["close"], "| tick", d["info"]["tick"], "| rules:", " ; ".join(i["family"][:8] + " " + i["state"] + " " + str(i["met"]) + "/" + str(i["of"]) for i in p["items"]))\nprint("  questions asked of Binance by this check:", f.calls, "| nothing was stored")' < /dev/null 2>&1 | cut -c1-330 | tail -n 14 ; echo "Traceback lines since the restart: app $(docker compose logs --since 8m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 8m sweeper 2>&1 < /dev/null | grep -acF Traceback)  cryptohunter $(docker compose logs --since 8m cryptohunter 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== U15 done ==" ; }
```

### His U15 paste (27 Dec 2026; the heartbeats in it are of 05:13-05:19 UTC) — 5.304 IS ON THE BOX

Given against his S0 paste of 27 Dec 00:19:35 UTC (branch `claude/quirky-davinci-8wvfxd`, head `2134bf4`, app 5.302,
sweeper 5.302, backup and off-server receipt the same file and sha256, Traceback 0 and 0, 101G free), after his word
"Give update command and merge sir" (pull request 230, merge `6885b17`). The lines of his paste that carry a fact:

```
app 5.304  sweeper 5.304  cryptohunter 5.304  head 6885b17
app  Up 6 minutes (healthy) · cryptohunter  Up 6 minutes · sweeper  Up 6 minutes · stockhunter  Up 7 hours
heartbeat retention | COMPLETE | started 2026-12-27 05:13:39 | candidates: rule crypto_hunter-retention-v1, days 60, deleted 516, runs 39, more False
ch_candidates: 275628 rows | still waiting (old run, never a signal) 14 | with a signal, kept 18053 | ch_signals 2946
ch_heartbeats: 91015 rows | older than 30 days 12
webhook_logs: crypto telemetry 367781 · forex telemetry 325572 · metal telemetry 102207 (oldest of each 2026-11-23) · brain/signal 197307, kept for good
telemetry receipts still older than 30 days: 101473
page /crypto-hunter/viewer, /data, /list | HTTP 302 | to /login
list spot | 3158 symbols trading | gold symbols XAUT*, PAXG* | no XAG
chart spot BTCUSDT / PAXGUSDT / XAUTUSDT | 300 closed 15m bars | LIVE | tick 0.01 | every rule NO_PLAN
questions asked of Binance by this check: 22 | nothing was stored
Traceback lines since the restart: app 0  sweeper 0  cryptohunter 0 · disk: 100G free of 193G, 49% used
== U15 done ==
```

What it does NOT show: the page on his phone; the telemetry count after the sweeps (101,473 at the paste, six minutes
after the restart); why 12 heartbeat rows older than 30 days remain (the rule keeps each job's newest row; the line of
the paste that would say it is cut at 330 characters) — NOT KNOWN; Stock Hunter's first clean-up — NOT SEEN.

## BLOCK U16 — WRITES (filed 2026-12-27 11:55 UTC; for 5.305, to be given only after his "merge" and a paste of the same hour)

Updates the box from 5.304 to 5.305: pull, build, restart of app, sweeper AND cryptohunter (so the three report one
version; `stockhunter`, `db`, `redis` are not touched), a wait of six minutes, then two read-only parts. It stops before
anything is started when the checkout is not on `claude/quirky-davinci-8wvfxd`, when the running app is not 5.304 /
5.305, or when the pull does not bring 5.305. Part 2 answers his words "Zig zag till now did not drow line entry, sl and
tp1 or tp2": for each pair the recorder's first run, its newest six pivots (seeded from history or LIVE), the plans
stored, and the recorder's own counters summed since the first run (setups, why a setup was not written, plans written).
It also reads how many telemetry receipts older than 30 days are left (101,473 at the U15 paste). 5.305 also keeps an
ended ZigZag plan's lines on the terminal chart for 48 hours (screen only): the part shows which plans are stored. Tried on a stand-in
(fake docker / git; part 2 for real against this tree on a sqlite file with made-up rows): the good path, a wrong branch,
a box on 5.303, a pull that did not bring 5.305, a build that fails — in the four wrong cases nothing was started. NOT
tried: Postgres for part 2, a real build, a real restart. Correct output ends `== U16 done ==`.

```bash
cd /srv/brotherbot && echo "== U16: update the box to 5.305 (RESTARTS app, sweeper AND cryptohunter; stockhunter is not touched) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  cryptohunter $(docker compose exec -T cryptohunter python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.304" ] || [ "$v" = "5.305" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.305"' app/version.py && docker compose build --no-cache app && docker compose build sweeper cryptohunter && docker compose up -d app sweeper cryptohunter && sleep 360 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  cryptohunter $(docker compose exec -T cryptohunter python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the ZigZag recorder: why no entry / SL / TP line was drawn yet, and the webhook log clean-up (READ-ONLY) --" ; docker compose exec -T app python -c $'from sqlalchemy import func\nfrom app.database import SessionLocal\nfrom cryptohunter import study_zigzag as zz\nfrom cryptohunter.models import ChHeartbeat, ChStudyPivot, ChStudyPlan, ChStudyState\ndb = SessionLocal()\ntry:\n    print("  the rule: a plan is written only for an HH that follows an HL (BUY) or an LL that follows an LH (SELL), confirmed AFTER the first run, price not already through the zone, bar", zz.ZZ_WARMUP, "or later of its run,", zz.ZZ_MIN_PIVOTS_BEFORE, "pivots before it")\n    states = db.query(ChStudyState).filter_by(study=zz.STUDY).order_by(ChStudyState.symbol).all()\n    if not states:\n        print("  NO ROW in ch_study_state: the recorder has not run")\n    for st in states:\n        q = db.query(ChStudyPivot).filter_by(study=zz.STUDY, symbol=st.symbol)\n        live = q.filter(ChStudyPivot.seeded.is_(False), ChStudyPivot.kind != "E")\n        labels = dict(db.query(ChStudyPivot.label, func.count(ChStudyPivot.id)).filter_by(study=zz.STUDY, symbol=st.symbol).filter(ChStudyPivot.seeded.is_(False), ChStudyPivot.kind != "E").group_by(ChStudyPivot.label).all())\n        print("  " + st.symbol, "| reversal", zz.VARIANTS.get(st.symbol), "x ATR | first run", str(st.first_run_at)[:16], "| read through", str(st.processed_through)[:16], "| runs", st.segments, "| seeded pivots", st.seeded_pivots, "| LIVE pivots", live.count(), labels)\n        for p in q.filter(ChStudyPivot.kind != "E").order_by(ChStudyPivot.confirmed_at.desc(), ChStudyPivot.id.desc()).limit(6).all()[::-1]:\n            print("      pivot", str(p.pivot_time)[5:16], p.kind, (p.label or "-").ljust(2), "| price", p.price, "| confirmed", str(p.confirmed_at)[5:16], "|", "seeded (history)" if p.seeded else "LIVE", "| bar", p.bar_index, "| pivots before", p.n_before)\n        plans = dict(db.query(ChStudyPlan.status, func.count(ChStudyPlan.id)).filter_by(study=zz.STUDY, symbol=st.symbol).group_by(ChStudyPlan.status).all())\n        print("      plans stored:", plans or "NONE")\n        for pl in db.query(ChStudyPlan).filter_by(study=zz.STUDY, symbol=st.symbol).order_by(ChStudyPlan.created_at_bar.desc()).limit(3).all():\n            print("      plan", pl.plan_id, "|", pl.direction, "| entry", pl.entry, "SL", pl.sl, "TP1", pl.tp1, "TP2", pl.tp2, "|", pl.status, "|", (pl.status_reason or "")[:90])\n    if states:\n        first = min(s.first_run_at for s in states)\n        keys = ("bars", "pivots", "breaks", "setups", "setups_before_first_run", "setups_price_passed", "setups_in_warmup", "plans_written", "plans_not_worth_the_cost", "plans_finished")\n        tot, runs, bad = dict.fromkeys(keys, 0), 0, 0\n        for h in db.query(ChHeartbeat).filter(ChHeartbeat.job == "studies", ChHeartbeat.started_at >= first).all():\n            runs += 1\n            bad += 0 if h.status == "COMPLETE" else 1\n            for k in keys:\n                v = (h.counts or {}).get(k)\n                tot[k] += v if isinstance(v, int) else 0\n        print("  the recorder since its first run (" + str(first)[:16] + "):", runs, "runs,", bad, "not COMPLETE | " + " | ".join(k + " " + str(tot[k]) for k in keys))\n        print("  how to read it: setups 0 = no HH-after-HL / LL-after-LH was confirmed live yet (nothing to draw); setups_price_passed / setups_in_warmup = seen and not written, by the rule; plans_written above 0 with no line on the chart = a fault")\nfinally:\n    db.close()\nfrom datetime import datetime, timedelta, timezone\nfrom app.config import get_settings\nfrom app.models.platform import WebhookLog\nfrom app.services.keeping import TELEMETRY_ENDPOINTS\ndays = int(get_settings().webhook_telemetry_receipts_retention_days)\nd2 = SessionLocal()\ntry:\n    print("  webhook log: telemetry receipts older than", days, "days:", d2.query(func.count(WebhookLog.id)).filter(WebhookLog.endpoint.in_(TELEMETRY_ENDPOINTS), WebhookLog.created_at < datetime.now(timezone.utc) - timedelta(days=days)).scalar(), "(101473 at the U15 paste; 3 or fewer = the first clean-up is done)")\nfinally:\n    d2.close()' < /dev/null 2>&1 | cut -c1-330 | tail -n 60 ; echo "Traceback lines since the restart: app $(docker compose logs --since 8m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 8m sweeper 2>&1 < /dev/null | grep -acF Traceback)  cryptohunter $(docker compose logs --since 8m cryptohunter 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== U16 done ==" ; }
```

### His U16 paste (27 Dec 2026, about 13:05 UTC; the recorder had read through 12:45) — 5.305 IS ON THE BOX

Given against his S0 paste of 27 Dec 12:50:44 UTC (branch `claude/quirky-davinci-8wvfxd`, head `6885b17`, app 5.304,
sweeper 5.304, backup and off-server receipt the same file and sha256, Traceback 0 and 0, 100G free; its last line was
cut off in the copy), after his word "now merge and give final update" (pull request 231, merge `2466bf0`). The lines
of his paste that carry a fact:

```
app 5.305  sweeper 5.305  cryptohunter 5.305  head 2466bf0
app  Up 6 minutes (healthy) · cryptohunter  Up 6 minutes · sweeper  Up 6 minutes · stockhunter  Up 15 hours
BTCUSDT | reversal 3.0 x ATR | first run 2026-12-26 21:48 | read through 2026-12-27 12:45 | runs 1 | seeded pivots 209 | LIVE pivots 4 {HH 1, HL 2, LH 1}
    pivot 12-27 11:45 H HH | price 50228.04 | confirmed 12-27 12:30 | LIVE
    plan zz-BTCUSDT-15m-202612271230-B-271145 | BUY | entry 49685.11 SL 49060.57 TP1 50228.04 TP2 50523.39 | ENTRY_HIT (5m candle closed 12:35Z)
ETHUSDT | reversal 1.5 x ATR | first run 2026-12-26 21:48 | LIVE pivots 9 {HH 3, HL 2, LH 2, LL 2}
    plans stored: NOT_WORTH_THE_COST 1 (cost 0.3983 R above 0.35 R), WAITING_FOR_ENTRY 2 (one with cost UNKNOWN: no spread stored)
SOLUSDT | reversal 2.5 x ATR | first run 2026-12-26 21:48 | LIVE pivots 2 {LL 2} | plans stored: NONE
the recorder since its first run: 188 runs, 0 not COMPLETE | setups 275 | setups_before_first_run 271 | setups_price_passed 0 | setups_in_warmup 0 | plans_written 3 | plans_not_worth_the_cost 1 | plans_finished 0
webhook log: telemetry receipts older than 30 days: 45 (101473 at the U15 paste)
Traceback lines since the restart: app 0  sweeper 0  cryptohunter 0 · disk: 100G free of 193G, 49% used
== U16 done ==
```

What it says: the recorder works by its rule. 275 setups, 271 of them in the seeded history (never a plan), 4 live: 3
written and 1 not worth the cost. BTCUSDT had no live setup before the HH confirmed at 12:30 UTC on 27 Dec — 42 minutes
after his screenshot of 11:48 — and the replay on real bars from this window named the same pivot and the same four
prices. The webhook log's first clean-up is done (45 rows is a few minutes of receipts crossing the 30-day line).
What it does NOT show: the lines on his screen, the grey lines of an ended plan (no plan had ended yet), his phone.

## BLOCK U17 — WRITES (filed 2026-12-29 00:26 UTC; for 5.306, to be given only after his "merge" and a paste of the same hour)

Linux box `vmi3221804`. Updates the box to 5.306 (the Trading Terminal): pulls, builds `app` and `sweeper`, starts both,
waits four minutes, then reads. It does NOT touch cryptohunter, stockhunter, the database's existing tables, the Windows
box or any MetaTrader. Nine new `tt_` tables are made by `app` at its start. It stops before anything is built when the
branch is not `claude/quirky-davinci-8wvfxd`, when the running version is neither 5.305 nor 5.306, or when the pull does
not bring 5.306. Part 2 is read-only: the nine tables, the two switches (both OFF is correct), the row counts (0 0 0),
and what the three pages answer without a login (302 or 303; a 404 would mean the route is not there).
Since 29 Dec 11:48 UTC it also prints the hash of each of the five files the Windows box will fetch (`NOT SERVED` would
mean the Windows step cannot start) and the web framework's version in the new build (`requirements.txt` does not pin
it, so every `--no-cache` build takes the newest; here it was fastapi 0.170.1). The stand-in cases were run again.
**After this block the Trading Terminal is OFF and nothing on the box behaves differently.** Switching it on is an admin's
click on the Terminal Accounts page; the Windows service is a separate step that needs his word.
Tried on a stand-in (fake docker / git / sleep; part 2 for real against this tree on a sqlite file, with the real app
answering on port 8000): the good path, a wrong branch, a box on 5.303, a pull that did not bring 5.306, a pull that
fails, a build that fails — in the five wrong cases nothing was started — and a second run on a box already on 5.306.
NOT tried: Postgres for part 2, a real build, a real restart. What it hides: `cut -c1-330` shortens a long line, and
`2>&1 | tail -n 20` would show only the last 20 lines of a Python error. Correct output ends `== U17 done ==`.

```bash
cd /srv/brotherbot && echo "== U17: update the box to 5.306 (RESTARTS app and sweeper; cryptohunter and stockhunter are not touched; the Trading Terminal stays OFF) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.305" ] || [ "$v" = "5.306" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.306"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --" ; docker compose exec -T app python -c $'import urllib.request, urllib.error\nfrom sqlalchemy import func, inspect\nfrom app.database import SessionLocal, engine\nfrom app.models.tt import TTAccount, TTBridge, TTCommand\nfrom app.services.tt import core\nnames = sorted(t for t in inspect(engine).get_table_names() if t.startswith("tt_"))\nprint("  tables:", len(names), "of 9 |", " ".join(names))\ndb = SessionLocal()\ntry:\n    f = core.flags(db)\n    print("  switches: trading_terminal", "ON" if f["module"] else "OFF", "| trading_terminal_execution", "ON" if f["execution"] else "OFF", "| both OFF is correct after this update")\n    print("  rows: execution services", db.query(func.count(TTBridge.id)).scalar(), "| accounts", db.query(func.count(TTAccount.id)).scalar(), "| commands", db.query(func.count(TTCommand.id)).scalar(), "| 0 0 0 before the first use")\nfinally:\n    db.close()\nclass N(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\no = urllib.request.build_opener(N)\nout = []\nfor p in ("/trading-terminal", "/trading-terminal/accounts", "/trading-terminal/strategies", "/trading-terminal/state.json"):\n    try:\n        c = o.open("http://127.0.0.1:8000" + p, timeout=15).status\n    except urllib.error.HTTPError as e:\n        c = e.code\n    except Exception as e:\n        c = type(e).__name__\n    out.append(p + " " + str(c))\nprint("  without a login (302 or 303 = sent to the login page; 404 = the route is not there):", " | ".join(out))\ndl = []\nfor n in ("tt-accept.py", "tt-bridge.py", "tt-bridge-core.py", "tt-fake-mt5.py", "tt-requirements.txt"):\n    try:\n        h = o.open("http://127.0.0.1:8000/downloads/" + n + ".sha256", timeout=15).read().decode().strip()\n    except Exception as e:\n        h = type(e).__name__\n    dl.append(n + " " + (h[:12] if len(h) == 64 else "NOT SERVED (" + h[:20] + ")"))\nprint("  files for the Windows box, each with its hash:", " | ".join(dl))\nimport fastapi, starlette\nprint("  web framework in this build: fastapi", fastapi.__version__, "starlette", starlette.__version__)' < /dev/null 2>&1 | cut -c1-330 | tail -n 22 ; echo "Traceback lines since the restart: app $(docker compose logs --since 6m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 6m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== U17 done ==" ; }
```

### His S0 paste before it (box clock 29 Dec 2026 13:21:31 UTC) and his word "merge"

Branch `claude/quirky-davinci-8wvfxd`, head `2466bf0`, app and sweeper 5.305, six containers up, 18 of 20 watchers GREEN
(`shared_signal_ids` AMBER, `mt5_outside_witness` RED 3 of 310), backup and receipt agree, **Traceback lines: app 16** =
the 8 refused NQ-EA posts of that 24 hours in his L2 paste, two lines each. Pull request 233 was merged at 13:27 UTC
(`8f02938`; the tree is the tree of `c3c6e3f`, the head the full run and the document tests were made on).

### His U17 paste (29 Dec 2026, received about 13:37 UTC; its first lines with the box clock were not pasted) — 5.306 IS ON THE BOX

```
app 5.306  sweeper 5.306  head 8f02938
app  Up 4 minutes (healthy)   cryptohunter  Up 2 days   db  Up 12 days (healthy)   redis  Up 12 days   stockhunter  Up 2 days   sweeper  Up 4 minutes
  tables: 9 of 9 | tt_accounts tt_bars tt_bridges tt_commands tt_deals tt_events tt_hist_orders tt_state tt_strategies
  switches: trading_terminal OFF | trading_terminal_execution OFF
  rows: execution services 0 | accounts 0 | commands 0
  /trading-terminal 302 | /trading-terminal/accounts 302 | /trading-terminal/strategies 302 | /trading-terminal/state.json 302
  tt-accept.py 7e6260f96942 | tt-bridge.py ee82f40059d8 | tt-bridge-core.py eab1288bf987 | tt-fake-mt5.py c4cf301ff761 | tt-requirements.txt 0c33071a62c6
  web framework in this build: fastapi 0.170.2 starlette 1.11.2
Traceback lines since the restart: app 0  sweeper 0
disk: 108G free of 193G, 45% used
== U17 done ==
```

Read back: every line is the one that was promised. The five hashes are the hashes of the files of this tree. Cryptohunter
and stockhunter were not restarted. **The build took fastapi 0.170.2 and starlette 1.11.2; this tree was tested on
0.170.1 and 1.7.0.** The four pages answering 302 says the routes are there on the newer pair; that
`scripts/page_timing.py` sees every page there is NOT SEEN. Whether the mirror still refuses a post is NOT SEEN: six
minutes are not a witness, the next S0 is. His words with the paste: "overall infrastructure health is not fully
GREEN" (true: the same two watchers as before the update, neither made by it) and "terminal till now not updated is
it?" (true: the main Terminal is DESKTOPINTERFACE draft 83, not merged, not on its box), then "real MetaTrader test on
Windows come next". He was handed W-TT0.

## BLOCK L1 — Linux, READ-ONLY (filed 2026-12-29 11:23 UTC; his S0 paste of 29 Dec 11:03 UTC read "Traceback lines: app 14")

Every paste before it read 0. An update makes a new `app` container and the old container's log goes with it, so the
14 lines are read BEFORE block U17 or not at all. It prints, per kind of error: how many, the error's own last line
(150 characters), and the last file of ours it passed. Correct output ends `== L1 done ==`.
**What it hides:** anything after 150 characters of an error line; kinds beyond the twelve most frequent; a bot token,
a password inside an address and any unbroken run of 28 or more letters and digits are replaced by `<hidden>` (so a
long harmless name is hidden too). Tried on a stand-in (a made-up log holding a Telegram token and a database
password: neither was printed). NOT tried on the box.

```
cd /srv/brotherbot && echo "== L1: the Traceback lines of the app, last 36 hours (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; L="$(docker compose logs --since 36h --no-log-prefix -t app 2>&1 < /dev/null)" ; echo "log lines read: $(printf '%s\n' "$L" | grep -ac '')   Traceback lines: $(printf '%s\n' "$L" | grep -acF Traceback)" ; echo "-- 1 each kind: how many, its last line, the last file of ours it passed --" ; printf '%s\n' "$L" | sed -E 's/^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:.]+Z? //' | awk '/Traceback \(most recent call last\)/{t=1;f="(no file of ours)";next} t&&/^ +File "\/app\//{f=$2" "$3" "$4" "$5" "$6;next} t&&/^[A-Za-z_][A-Za-z0-9_.]*(:|$)/{print substr($0,1,150)"   <=   "f;t=0}' | sed -E 's#(bot)[0-9]+:[A-Za-z0-9_-]+#\1<hidden>#g; s#[A-Za-z0-9_-]{28,}#<hidden>#g; s#(://)[^/@ ]+@#\1<hidden>@#g' | sort | uniq -c | sort -rn | head -n 12 | cut -c1-260 ; echo "-- 2 when: the hour (UTC) of each Traceback line --" ; printf '%s\n' "$L" | grep -aF Traceback | grep -aoE '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}' | sort | uniq -c | tr '\n' ';' ; echo ; echo "== L1 done =="
```

### His L1 paste (box clock 29 Dec 2026 12:18:09 UTC) — ONE FAULT, NINE TIMES: TWO POSTS UNDER ONE NEW ID AT THE SAME MOMENT

```
log lines read: 935633   Traceback lines: 18
      9 sqlalchemy.exc.IntegrityError: (psycopg.errors.UniqueViolation) duplicate key value violates unique constraint "ix_signals_signal_id"   <=   (no file of ours)
      9 psycopg.errors.UniqueViolation: duplicate key value violates unique constraint "ix_signals_signal_id"   <=   (no file of ours)
      2 2026-12-28T02;      2 2026-12-28T10;      4 2026-12-28T19;      4 2026-12-28T20;      2 2026-12-28T22;      2 2026-12-29T05;      2 2026-12-29T06;
```

Read back: 18 lines are 9 errors (each error prints two "Traceback" lines, the database's and the library's), in seven
hours of two days. 14 at 11:03, 18 at 12:18 over a window 12 hours longer: NOT KNOWN whether any is new since 11:03.
**"(no file of ours)" is THIS BLOCK'S FAULT, not a fact:** it looked for files under `/app/` and the container keeps the
code under `/srv/brotherbot/`. The block above is left as it was run; a next one must look for `/srv/brotherbot/`.
The cause was found in the code and REPRODUCED here, not read from the paste: `signals.signal_id` is written in one
place (`webhooks.brain_signal`), the app runs four workers, and two posts under an id not stored yet both read "not
there" and both insert. On a scratch PostgreSQL 16 with four workers the code of this branch before the fix answered
183 of 420 simultaneous posts with this same error, kept none of their payloads, and left signals with no row of
their own. With the fix: 1,050 of 1,050 answered 200, 1,050 door-log rows, every row there, 453 posts took the second
read, no error line. What the nine cost ON THE BOX is NOT KNOWN: block L2.

## BLOCK L2 — Linux, READ-ONLY (filed 2026-12-29 12:51 UTC; which posts were refused, and does each have a row today)

The error line names the post it refused: id, arm, symbol, side, status, time. L2 reads those from the app's log of
the last 72 hours and asks the table, read-only (`default_transaction_read_only=on`), whether a row holds that id for
that arm and symbol today. **`row …`** = that signal has its row (the refused post was a second delivery; what it
would have changed, a status for instance, is shown beside what the row says today). **`NO ROW for this arm and
symbol`** = a signal the platform never stored: only its sender still has it (the bot side; re-sending is that
window's and his decision). Run it BEFORE block U17: the update takes this log away. Correct output ends `== L2 done ==`.
**What it hides:** a post whose id, arm or symbol holds a character outside letters, digits and `_ . : ~ + -` is only
counted ("lines this block could not read"); a line cut at 240 characters; a row whose key was cut at 64 characters
is not found (never seen on the box). It prints signal ids, arms, symbols, sides and statuses: no price, no payload,
no account. Tried on a stand-in (PostgreSQL 16, refused posts made with the old code: 25 found, 6 with a row, 19
without; an empty log; a hostile line: counted, not run; a DELETE through its door: refused). NOT tried on the box.

```
cd /srv/brotherbot && echo "== L2: the posts the mirror refused as a duplicate id, and whether each has a row today (READ-ONLY) ==" ; date -u +'box clock %Y-%m-%d %H:%M:%S UTC' ; P() { docker compose exec -T -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=120000" db psql -U brotherbot -d brotherbot -X -q -P pager=off "$@" < /dev/null ; } ; R="$(docker compose logs --since 72h --no-log-prefix app 2>&1 < /dev/null | grep -a "^\[parameters: {.signal_id.: " | awk 'function g(k,   r){ if (match($0, "\047" k "\047: \047[^\047]*\047")) { r=substr($0,RSTART,RLENGTH); sub("^\047" k "\047: \047","",r); sub("\047$","",r); return r } return "?" } function t(   r,a,n){ if (!match($0, "\047created_at\047: datetime[.]datetime[(][0-9, ]+")) return "?"; r=substr($0,RSTART,RLENGTH); sub("^.*[(]","",r); n=split(r,a,/, */); return sprintf("%02d-%02d %02d:%02d:%02d", a[2], a[3], a[4], (n>4?a[5]:0), (n>5?a[6]:0)) } { i=g("signal_id"); a=g("system"); s=g("symbol"); d=g("direction"); st=g("status"); if (i !~ /^[A-Za-z0-9_.:~+-]+$/ || a !~ /^[A-Za-z0-9_.-]*$/ || s !~ /^[A-Za-z0-9_.!#-]*$/ || d !~ /^[A-Za-z]*$/ || st !~ /^[A-Za-z_]*$/) { print "UNREAD" ; next } printf "(\047%s\047,\047%s\047,\047%s\047,\047%s\047,\047%s\047,\047%s\047)\n", i, a, s, d, st, t() }' | sort -u)" ; N="$(printf '%s\n' "$R" | grep -c '^(')" ; echo "refused posts found in the log of the last 72 hours: $N   lines this block could not read: $(printf '%s\n' "$R" | grep -c '^UNREAD')" ; echo "-- each: when · id as sent · arm · symbol · side · status as sent  =>  what the table holds today --" ; if [ "$N" -gt 0 ]; then V="$(printf '%s\n' "$R" | grep '^(' | paste -sd, -)" ; P -Atc "select v.t || ' · ' || v.id || ' · ' || v.arm || ' · ' || v.sym || ' · ' || v.dir || ' · ' || v.st || '  =>  ' || case when n.own = 0 then 'NO ROW for this arm and symbol (rows under this id: ' || n.allr || ')' else 'row ' || n.k || ' · status today ' || n.st || ' · stored ' || n.at end from (values $V) v(id,arm,sym,dir,st,t) cross join lateral (select count(*) filter (where s.system = v.arm and s.symbol = v.sym) own, count(*) allr, min(s.signal_id) filter (where s.system = v.arm and s.symbol = v.sym) k, min(s.status) filter (where s.system = v.arm and s.symbol = v.sym) st, to_char(min(s.created_at) filter (where s.system = v.arm and s.symbol = v.sym) at time zone 'UTC', 'MM-DD HH24:MI:SS') at from signals s where s.signal_id = v.id or left(s.signal_id, length(v.id) + 1) = v.id || '~') n order by v.t, v.id, v.arm, v.sym" 2>&1 | cut -c1-240 ; echo "-- in all --" ; P -Atc "select 'with a row today: ' || count(*) filter (where n.own > 0) || '   with NO row for their arm and symbol: ' || count(*) filter (where n.own = 0) from (values $V) v(id,arm,sym,dir,st,t) cross join lateral (select count(*) filter (where s.system = v.arm and s.symbol = v.sym) own from signals s where s.signal_id = v.id or left(s.signal_id, length(v.id) + 1) = v.id || '~') n" 2>&1 | cut -c1-200 ; else echo "(none)" ; fi ; echo "== L2 done =="
```

### His L2 paste (box clock 29 Dec 2026 13:11:06 UTC) — 11 REFUSED, ALL ONE ARM (NQ-EA), EVERY ONE HAS ITS ROW: NO SIGNAL IS MISSING

```
refused posts found in the log of the last 72 hours: 11   lines this block could not read: 0
12-27 21:50:05 · NQ:SOLUSD:NQ-R1798415100 · NQ-EA · SOL · SELL · pending  =>  row NQ:SOLUSD:NQ-R1798415100 · status today closed · stored 12-27 21:50:05
12-28 02:31:06 · NQ:XAUUSD:NQ-S1798432200 · NQ-EA · GOLD · SELL · pending  =>  row NQ:XAUUSD:NQ-S1798432200 · status today closed · stored 12-28 02:31:06
12-28 10:17:07 · NQ:BNBUSD:NQ-S1798460160 · NQ-EA · BNB · BUY · pending  =>  row NQ:BNBUSD:NQ-S1798460160 · status today closed · stored 12-28 10:17:05
12-28 19:15:07 · NQ:ETHUSD:NQ-P1798491300 · NQ-EA · ETH · SELL · pending  =>  row NQ:ETHUSD:NQ-P1798491300 · status today closed · stored 12-28 19:15:07
12-28 19:15:09 · NQ:XAGUSD:NQ-R1798492200 · NQ-EA · SILVER · BUY · pending  =>  row NQ:XAGUSD:NQ-R1798492200 · status today closed · stored 12-28 19:15:09
12-28 20:20:06 · NQ:BTCUSD:NQ-P1798495200 · NQ-EA · BTC · BUY · pending  =>  row NQ:BTCUSD:NQ-P1798495200 · status today closed · stored 12-28 20:20:06
12-28 20:24:05 · NQ:USDCAD:NQ-S1798496580 · NQ-EA · USDCAD · SELL · pending  =>  row NQ:USDCAD:NQ-S1798496580 · status today cancelled · stored 12-28 20:24:05
12-28 22:25:07 · NQ:LTCUSD:NQ-S1798503840 · NQ-EA · LTC · BUY · pending  =>  row NQ:LTCUSD:NQ-S1798503840 · status today closed · stored 12-28 22:25:07
12-29 05:00:09 · NQ:XAGUSD:NQ-L1798524000 · NQ-EA · SILVER · BUY · pending  =>  row NQ:XAGUSD:NQ-L1798524000 · status today closed · stored 12-29 05:00:09
12-29 06:55:05 · NQ:LTCUSD:NQ-Q1798530900 · NQ-EA · LTC · BUY · pending  =>  row NQ:LTCUSD:NQ-Q1798530900 · status today closed · stored 12-29 06:55:05
12-29 13:00:09 · NQ:XAGUSD:NQ-S1798556340 · NQ-EA · SILVER · SELL · pending  =>  row NQ:XAGUSD:NQ-S1798556340 · status today closed · stored 12-29 13:00:09
with a row today: 11   with NO row for their arm and symbol: 0
```

Read back. 11, not 9: one is older than L1's 36 hours (27 Dec 21:50) and one is NEW (29 Dec 13:00:09, after L1): the
fault goes on until 5.306 is on the box. **Every one is the arm NQ-EA and every one has its row, same arm, same
symbol: no signal is missing and nothing is to be sent again.** Each time the SAME sender posted the SAME id twice at
the same moment; the second copy was refused. What was lost is that second copy's line in the door log (11 lines)
and whatever it carried that the first did not: **NOT KNOWN**, its payload was kept nowhere. `ea_performance` reads
that door log for NQ-EA: whether a count there is short by these lines is NOT KNOWN. WHY the EA's sender posts an id
twice at once is NOT KNOWN and is not this repository's (the EA and its sender are the bot / Windows side).
One line is not "the same instant": BNB, refused 10:17:07, stored 10:17:05. The first post's transaction was still
open two seconds later. NOT KNOWN why it took that long. The fix covers it all the same (the loser waits for the
winner's commit, then reads again). No v7 and no v18 post is among the eleven.

## BLOCK W-TT0 — Windows, READ-ONLY (filed 2026-12-29 11:23 UTC; for the Trading Terminal's real-MetaTrader test, given only after the update)

What is on the Windows box before anything of the Trading Terminal goes there: Python and its packages, room, the
MetaTrader terminals running now (listed, not touched), the folder `C:\SignalMeshTerminal`, the services, whether the
platform's `/downloads/tt-accept.py.sha256` answers from there (404 until the box runs 5.306), the stop file.
Correct output ends `== W-TT0 done ==`. It changes nothing; the one setting it makes (TLS 1.2) lasts for that window.
**What it hides:** the reporter service's parameters and environment are NOT read (keys live there), only the path of
its python; a terminal started by another Windows user shows no folder without an administrator window.
Tried in PowerShell 7 on a stand-in with made-up answers for the Windows-only commands. NOT tried in Windows
PowerShell 5.1 and NOT tried on the box.

```
"== W-TT0: the Windows box before the Trading Terminal test (READ-ONLY) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; 'PowerShell '+$PSVersionTable.PSVersion+'   administrator window: '+$(try{ ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator) }catch{ 'NOT READ' }); '-- 1 Python --'; $py=Get-Command python -ErrorAction SilentlyContinue; if($py){ '   python on the PATH: '+$py.Source; '   '+((cmd /c 'python --version 2>&1' | Out-String).Trim()); foreach($m in 'MetaTrader5','cryptography','pywin32','numpy'){ $v=(cmd /c ('python -c "import importlib.metadata as m; print(m.version('''+$m+'''))" 2>nul') | Out-String).Trim(); '   '+$m+': '+$(if($v){ $v }else{ 'NOT INSTALLED for this python' }) } } else { '   python is not on the PATH of this window: NOT READ' }; $ra=$(try{ (Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Services\BrotherBotReporter\Parameters' -Name Application -ErrorAction Stop).Application }catch{ 'NOT READ' }); '   python the reporter service runs: '+$ra; '-- 2 room --'; $d=Get-PSDrive C; '   C: free '+[math]::Floor($d.Free/1GB)+' GB of '+[math]::Floor(($d.Free+$d.Used)/1GB)+' GB'; $os=$(try{ Get-CimInstance Win32_OperatingSystem -ErrorAction Stop }catch{ $null }); if($os){ '   memory free '+[math]::Floor($os.FreePhysicalMemory/1024)+' MB of '+[math]::Floor($os.TotalVisibleMemorySize/1024)+' MB   processors '+$env:NUMBER_OF_PROCESSORS } else { '   memory: NOT READ' }; '-- 3 MetaTrader terminals running now (nothing is touched) --'; $ts=@(Get-Process terminal64 -ErrorAction SilentlyContinue); '   running: '+$ts.Count; foreach($t in $ts){ '   '+$(if($t.Path){ Split-Path $t.Path }else{ 'folder NOT READ (needs an administrator window)' })+'   '+[math]::Floor($t.WorkingSet64/1MB)+' MB' }; '-- 4 the folder C:\SignalMeshTerminal --'; $b='C:\SignalMeshTerminal'; if(Test-Path $b){ foreach($f in @(Get-ChildItem $b -Force)){ '   '+$f.Name+$(if($f.PSIsContainer){ '\' }else{ '   '+$f.Length+' bytes' }) }; '   clean template terminal is there: '+(Test-Path (Join-Path $b 'mt5_template\terminal64.exe')) } else { '   does not exist yet' }; '-- 5 services --'; $sv=@(Get-Service -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '^(Sniper|BrotherBot|SignalMesh)' }); if($sv.Count -eq 0){ '   none named Sniper*, BrotherBot* or SignalMesh*' }; foreach($s in $sv){ '   '+$s.Name+'   '+$s.Status }; '   nssm on the PATH: '+[bool](Get-Command nssm -ErrorAction SilentlyContinue); '-- 6 the platform as this box sees it --'; try{ [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12 }catch{}; foreach($n in 'mt5-reporter.py.sha256','tt-accept.py.sha256','tt-bridge.py.sha256'){ $u='https://app.signalmesh.dev/downloads/'+$n; try{ $r=Invoke-WebRequest -Uri $u -UseBasicParsing -TimeoutSec 20; $x=(''+$r.Content).Trim(); '   '+$n+'   answer '+[int]$r.StatusCode+'   '+$(if($x -match '^[0-9a-f]{64}$'){ 'sha256 '+$x.Substring(0,12)+'...' }else{ 'NOT A HASH ('+$x.Length+' characters)' }) }catch{ $c=$(try{ [int]$_.Exception.Response.StatusCode }catch{ 0 }); '   '+$n+'   '+$(if($c){ 'answer '+$c }else{ 'NO ANSWER' }) } }; '-- 7 the stop file --'; '   C:\brotherbot\GLOBAL_STOP is there: '+(Test-Path 'C:\brotherbot\GLOBAL_STOP'); "== W-TT0 done =="
```

### His W-TT0 paste (Windows box clock 29 Dec 2026 13:41:26 UTC)

```
PowerShell 5.1.26100.34029   administrator window: True
   python on the PATH: C:\Program Files\Python311\python.exe   Python 3.11.9
   MetaTrader5: 5.0.5735   cryptography: 48.0.0   pywin32: NOT INSTALLED for this python   numpy: 2.4.4
   python the reporter service runs: C:\Program Files\Python311\python.exe
   C: free 73 GB of 149 GB   memory free 4208 MB of 8186 MB   processors 4
   running: 4 | C:\Program Files\MetaTrader 5 IC Markets EU 560 MB | C:\MT5_v18 217 MB | C:\MT5_sensor 51 MB | C:\MT5_real 276 MB
   C:\SignalMeshTerminal: does not exist yet
   BrotherBotReporter Running | BrotherBotReporterV18 Running | SniperExecutorV18 Running | SniperExecutorV7 Running | nssm on the PATH: True
   mt5-reporter.py.sha256 200 0cbc25e14d0d... | tt-accept.py.sha256 200 7e6260f96942... | tt-bridge.py.sha256 200 ee82f40059d8...
   C:\brotherbot\GLOBAL_STOP is there: False
```

Read back. The block ran in Windows PowerShell 5.1 as written. The python on the PATH is the SAME python the reporter
service runs, and it already holds everything the acceptance tool needs (`MetaTrader5`, and `cryptography` for the
service later): **nothing is to be installed, so nothing of the reporter's python changes.** `pywin32` is absent: the
service's key would be a plain file with narrowed permissions (README); not needed for the acceptance run. Four
terminals run, one of them `C:\MT5_real` (real money): the tool starts a FIFTH, from its own copy, and its own guard
refuses any terminal that names another folder. 4.2 GB of memory is free; the largest terminal there holds 560 MB.
Which account the terminal in `C:\Program Files\MetaTrader 5 IC Markets EU` is logged in to is NOT SEEN. The two
hashes the Windows box read from the platform are this tree's.

## BLOCK W-TT1 — Windows, WRITES TWO NEW FOLDERS (filed 2026-12-29 13:47 UTC; against his W-TT0 paste of 13:41 UTC)

Makes `C:\SignalMeshTerminal\bridge`, fetches the five files from the platform into a side folder, and puts them in
place only when ALL five match three ways: the file's own sha256, the hash the platform serves beside it, and the hash
written in this block (the ones in his U17 paste). Then it runs `tt_accept.py --simulated` once: the tool on the
MADE-UP broker, with this Windows and this python, about one minute. **It starts no MetaTrader, connects to none, and
ends none** (in simulated mode the MetaTrader5 package is not even imported; the tool's process-ending call is by
exact path inside its own folder, where nothing runs). It installs nothing. It writes `C:\SignalMeshTerminal\bridge`
(five files and python's `__pycache__`) and `C:\SignalMeshTerminal\accept_sim` (the simulated report and log).
Correct output: five `MATCH`, `all five match: in place`, R1 R2 R3 R4 R5 R8 `PASS`, R6 R7 `NOT RUN`,
`== ACCEPT done: 6 PASS, 0 FAIL, 2 NOT RUN, 0 NOT KNOWN - SIMULATED BROKER - NOT REAL ==`, `exit code 0`,
`terminals running now: 4` (the same four), `== W-TT1 done ==`.
**What it hides:** of the tool's about 160 lines only the start line, the eight results, the two `order_send` counts and
the end line are shown (the whole report is the newest `accept_report_*.txt` in `accept_sim`); characters outside
plain ASCII are shown as `-`. **A PASS here says the tool runs on this box. It says nothing about a broker.**
Tried in PowerShell 7 on a stand-in (the real app serving the files; good run; second run; one wrong hash and a
platform that does not answer: nothing put in place, the tool not run). NOT tried in Windows PowerShell 5.1.

```
"== W-TT1: fetch the five Trading Terminal files, check every hash, try the tool on the MADE-UP broker (WRITES two new folders under C:\SignalMeshTerminal; starts no MetaTrader, touches no MetaTrader) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $root='C:\SignalMeshTerminal'; $b=Join-Path $root 'bridge'; $u='https://app.signalmesh.dev/downloads/'; $list=@(@('tt-accept.py','tt_accept.py','7e6260f9694269380de224f48d934a9f7d6234b89b9d06e42e62ac256f418d55'),@('tt-bridge.py','tt_bridge.py','ee82f40059d8c82156d9271834cd93fa252c1b1a74c70aca53d978cf0e112036'),@('tt-bridge-core.py','tt_bridge_core.py','eab1288bf987d12070e8008f918fac6eaa50c01e41df4c799c5ef73bf1f1442c'),@('tt-fake-mt5.py','fake_mt5.py','c4cf301ff761e8fc6001a66428ea6820ac40bbd133b653fe4dd3aaec754d1a17'),@('tt-requirements.txt','requirements.txt','0c33071a62c6802ad249bbeceb605002c49965119650b33d4bb4cc31897516ba')); try{ [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12 }catch{}; '-- 1 the folder --'; if(Test-Path $b){ '   '+$b+' was already there with '+@(Get-ChildItem $b -Force).Count+' item(s)' } else { New-Item -ItemType Directory -Force $b | Out-Null; '   made '+$b }; '-- 2 the five files: fetched beside the folder first, put in place only when ALL five match --'; $t=Join-Path $b '_incoming'; if(Test-Path $t){ Remove-Item -Recurse -Force $t }; New-Item -ItemType Directory -Force $t | Out-Null; $ok=$true; foreach($w in $list){ $p=Join-Path $t $w[1]; try{ Invoke-WebRequest -Uri ($u+$w[0]) -UseBasicParsing -TimeoutSec 60 -OutFile $p; $g=(Get-FileHash -Algorithm SHA256 -Path $p).Hash.ToLower(); $s=(''+(Invoke-WebRequest -Uri ($u+$w[0]+'.sha256') -UseBasicParsing -TimeoutSec 20).Content).Trim().ToLower(); $m=(($g -eq $w[2]) -and ($s -eq $w[2])); '   '+$w[1]+'   '+(Get-Item $p).Length+' bytes   sha256 '+$g.Substring(0,12)+'...   '+$(if($m){ 'MATCH' }else{ 'DOES NOT MATCH (file '+$g.Substring(0,12)+' platform '+$(if($s.Length -ge 12){ $s.Substring(0,12) }else{ 'no hash' })+' expected '+$w[2].Substring(0,12)+')' }); if(-not $m){ $ok=$false } }catch{ '   '+$w[1]+'   NOT FETCHED: '+$_.Exception.Message; $ok=$false } }; if($ok){ foreach($w in $list){ Move-Item -Force (Join-Path $t $w[1]) (Join-Path $b $w[1]) }; Remove-Item -Recurse -Force $t; '   all five match: in place in '+$b; '-- 3 the tool on the MADE-UP broker (about one minute; no MetaTrader is started) --'; $work=Join-Path $root 'accept_sim'; $o=@(cmd /c ('python '+(Join-Path $b 'tt_accept.py')+' --simulated --server SIMULATED-Demo --work '+$work+' < NUL 2>&1')); $code=$LASTEXITCODE; $show=@($o | Where-Object { $_ -match '^== ACCEPT|^\s+R[1-8] .*: (PASS|FAIL|NOT RUN|NOT KNOWN)\s*$|order_send calls' }); if(@($o | Where-Object { $_ -match '^== ACCEPT done' }).Count -eq 0){ '   THE TOOL DID NOT FINISH. Its last lines:'; $show=@($o | Select-Object -Last 15) }; foreach($l in $show){ '   '+((''+$l) -replace '[^\x20-\x7E]+','-') }; '   exit code '+$code+' (0 = no FAIL)   lines printed by the tool: '+$o.Count; '   terminals running now: '+@(Get-Process terminal64 -ErrorAction SilentlyContinue).Count } else { Remove-Item -Recurse -Force $t; '   NOT ALL MATCH: nothing was put in place and the tool was not run' }; '-- 4 what is under '+$root+' now --'; foreach($f in @(Get-ChildItem $root -Force)){ '   '+$f.Name+$(if($f.PSIsContainer){ '\   '+@(Get-ChildItem $f.FullName -Force).Count+' item(s)' }else{ '   '+$f.Length+' bytes' }) }; "== W-TT1 done =="
```

### His W-TT1 paste (Windows box clock 29 Dec 2026 14:39:23 UTC) — THE FIVE FILES ARE ON THE WINDOWS BOX; THE TOOL RUNS THERE (MADE-UP BROKER)

```
   made C:\SignalMeshTerminal\bridge
   tt_accept.py 106600 bytes 7e6260f96942... MATCH | tt_bridge.py 36365 bytes ee82f40059d8... MATCH | tt_bridge_core.py 73062 bytes eab1288bf987... MATCH
   fake_mt5.py 40463 bytes c4cf301ff761... MATCH | requirements.txt 226 bytes 0c33071a62c6... MATCH | all five match: in place
   == ACCEPT start 2026-12-29 14:39:28 UTC - SIMULATED BROKER - NOT REAL ==
   R1 PASS | R2 PASS | R3 PASS | R4 PASS | R5 PASS | R6 NOT RUN | R7 NOT RUN | R8 PASS
   order_send calls stopped by this tool's wall: 0 | order_send calls that reached the terminal: 0
   == ACCEPT done: 6 PASS, 0 FAIL, 2 NOT RUN, 0 NOT KNOWN - SIMULATED BROKER - NOT REAL ==
   exit code 0   lines printed by the tool: 163   terminals running now: 4
   accept_sim\ 5 item(s) | bridge\ 6 item(s)
```

Read back: every line is the promised one; byte counts and hashes are this tree's; the same four terminals run. The
block ran in Windows PowerShell 5.1 as written. **This is a SIMULATED run: it shows that the tool runs with that
Windows and that python. It is evidence of no broker and fills nothing in section 3 of the acceptance record.**

## BLOCK W-TT2 — Windows, READ-ONLY (filed 2026-12-29 16:08 UTC; the template MetaTrader, after he made it by hand)

The template is made by HIM, by hand (the broker's installer, folder changed to `C:\SignalMeshTerminal\mt5_template`;
started once with `/portable`; no login; "Allow algorithmic trading" ticked; closed). W-TT2 then reads: is
`terminal64.exe` there, did a `/portable` start leave `Config\common.ini`, is a login remembered in it (yes / no; the
number is never printed), its `[Experts]` lines, the size of `accounts.dat` (content not read), the server names
beginning `ICMarkets` that can be read as text in `Config`, whether a terminal still runs from the template (must be
0), the other terminals, the stop file. Correct output ends `== W-TT2 done ==`.
**What it hides / cannot tell:** which `[Experts]` line is the tick "Allow algorithmic trading" is NOT KNOWN here (the
lines are printed as they are; the tool's own R2 reads the terminal's answer `trade_allowed`, and that is the
witness); server names may not be readable as text (`NONE READ` is then not a fault); only 20 names are shown.
Tried in PowerShell 7 on a stand-in folder (clean; a remembered login with the option off; never started portable;
no folder). NOT tried in Windows PowerShell 5.1 and never on a real MetaTrader folder: its file formats are ASSUMED
(`common.ini` as UTF-16 text with `[Common] Login=` and `[Experts]`).

```
"== W-TT2: the template MetaTrader before the real test (READ-ONLY) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $t='C:\SignalMeshTerminal\mt5_template'; $exe=Join-Path $t 'terminal64.exe'; function RT($p){ $b=[IO.File]::ReadAllBytes($p); if($b.Length -ge 2 -and (($b[0] -eq 255 -and $b[1] -eq 254) -or $b[1] -eq 0)){ ([Text.Encoding]::Unicode.GetString($b)).TrimStart([char]65279) } else { [Text.Encoding]::Default.GetString($b) } }; '-- 1 the folder --'; if(-not (Test-Path $t)){ '   '+$t+' DOES NOT EXIST: the template is not made yet' } elseif(-not (Test-Path $exe)){ '   '+$t+' is there but terminal64.exe is NOT in it: '+@(Get-ChildItem $t -Force).Count+' item(s)' } else { $v=$(try{ (Get-Item $exe).VersionInfo }catch{ $null }); '   terminal64.exe is there   '+[math]::Floor((Get-Item $exe).Length/1MB)+' MB   version '+$(if($v -and $v.ProductVersion){ ''+$v.ProductVersion+'   '+$v.CompanyName }else{ 'NOT READ' }); '   folders in it: '+((@(Get-ChildItem $t -Directory -Force | ForEach-Object { $_.Name }) | Sort-Object) -join ' '); '-- 2 was it started once with /portable (then its own Config folder holds common.ini) --'; $ci=Join-Path $t 'Config\common.ini'; if(Test-Path $ci){ $x=RT $ci; $sec=''; $login='no line'; $srv='no line'; $ex=@(); foreach($l in ($x -split "`r?`n")){ $l=$l.Trim(); if($l -match '^\[(.+)\]$'){ $sec=$Matches[1] } elseif($sec -eq 'Common' -and $l -match '^Login=(.*)$'){ $login=$(if($Matches[1].Trim() -match '^[1-9]'){ 'YES, a login is remembered (the number is not printed)' }else{ 'no' }) } elseif($sec -eq 'Common' -and $l -match '^Server=(.*)$'){ $srv=$Matches[1].Trim() } elseif($sec -eq 'Experts' -and $l -match '^[A-Za-z]+=[-0-9]+$'){ $ex+=$l } }; '   common.ini is there   changed '+(Get-Item $ci).LastWriteTimeUtc.ToString('yyyy-MM-dd HH:mm')+' UTC'; '   an account is remembered in it: '+$login+'   server line: '+$(if($srv){ $srv }else{ '(empty)' }); '   its [Experts] lines: '+$(if($ex.Count){ $ex -join '  ' }else{ 'NONE READ' }) } else { '   NO Config\common.ini inside the template: it was not started with /portable yet, or not closed since' }; $ad=Join-Path $t 'Config\accounts.dat'; '   Config\accounts.dat: '+$(if(Test-Path $ad){ ''+(Get-Item $ad).Length+' bytes (its content is not read)' }else{ 'not there' }); '-- 3 the broker server names the template knows (names beginning ICMarkets, read as text from Config) --'; $names=@(); foreach($f in @(Get-ChildItem (Join-Path $t 'Config') -File -Force -ErrorAction SilentlyContinue | Where-Object { $_.Length -lt 4000000 })){ $by=[IO.File]::ReadAllBytes($f.FullName); foreach($s in ([Text.Encoding]::Unicode.GetString($by)),$(if($by.Length -gt 1){ [Text.Encoding]::Unicode.GetString($by,1,$by.Length-1) }else{ '' }),([Text.Encoding]::Default.GetString($by))){ foreach($m in [regex]::Matches($s,'ICMarkets[A-Za-z0-9]{0,20}(-[A-Za-z0-9]{1,12}){1,3}')){ $names+=$m.Value } } }; $names=@($names | Sort-Object -Unique); '   '+$(if($names.Count){ ($names | Select-Object -First 20) -join '   ' }else{ 'NONE READ' }); '-- 4 is it closed --'; '   terminals running FROM THE TEMPLATE now: '+@(Get-Process terminal64 -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.ToLower().StartsWith($t.ToLower()+'\') }).Count+' (must be 0)' }; '-- 5 the other terminals and the stop file --'; foreach($p in @(Get-Process terminal64 -ErrorAction SilentlyContinue)){ '   '+$(if($p.Path){ Split-Path $p.Path }else{ 'folder NOT READ' }) }; '   C:\brotherbot\GLOBAL_STOP is there: '+(Test-Path 'C:\brotherbot\GLOBAL_STOP'); "== W-TT2 done =="
```

### His W-TT2 paste (Windows box clock 29 Dec 2026 16:12:46 UTC) — THE TEMPLATE IS NOT MADE

`C:\SignalMeshTerminal\mt5_template DOES NOT EXIST: the template is not made yet`; the same four terminals; no stop
file. He pasted it with no word. WHY the six hand steps were not done is NOT KNOWN (not read, no installer at hand,
or he wants a block: he works by one paste per step). He was given both ways: the hand steps again, or W-TT3 first.

## BLOCK W-TT3 — Windows, READ-ONLY (filed 2026-12-29 16:14 UTC; only if he wants the template made by a block)

A template could be COPIED from a MetaTrader already on the box instead of installed by hand. That must not be
designed on a guess: a copy that takes `Profiles` along takes charts with their Expert Advisors along, and a copy
that takes `Config` along takes a remembered account along. W-TT3 lists, for each folder a terminal runs from, the
names of its folders and files and the names, sizes and dates in its own `Config`; the data folders under AppData
with the install each belongs to (`origin.txt`, a path) and whether `servers.dat` is there; and installer files in
Downloads and on the Desktop. Names and sizes only: no file is opened but `origin.txt`. Ends `== W-TT3 done ==`.
Tried in PowerShell 7 on a stand-in. NOT tried in Windows PowerShell 5.1 or on a real MetaTrader folder.

```
"== W-TT3: what the MetaTrader folders on this box hold, names and sizes only (READ-ONLY; no file is opened except origin.txt, which holds a folder path) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; function RT0($p){ $y=[IO.File]::ReadAllBytes($p); if($y.Length -ge 2 -and $y[1] -eq 0 -or ($y.Length -ge 2 -and $y[0] -eq 255)){ [Text.Encoding]::Unicode.GetString($y) } else { [Text.Encoding]::Default.GetString($y) } }; $dirs=@(Get-Process terminal64 -ErrorAction SilentlyContinue | Where-Object { $_.Path } | ForEach-Object { Split-Path $_.Path } | Sort-Object -Unique); '-- 1 each folder a terminal runs from --'; foreach($d in $dirs){ '   '+$d; '      folders: '+((@(Get-ChildItem $d -Directory -Force -ErrorAction SilentlyContinue | ForEach-Object { $_.Name }) | Sort-Object) -join ' '); '      files: '+((@(Get-ChildItem $d -File -Force -ErrorAction SilentlyContinue | Sort-Object Name | ForEach-Object { $_.Name+' '+[math]::Ceiling($_.Length/1KB)+'K' })) -join ' | '); $c=Join-Path $d 'Config'; '      its own Config: '+$(if(Test-Path $c){ (@(Get-ChildItem $c -File -Force -ErrorAction SilentlyContinue | Sort-Object Name | ForEach-Object { $_.Name+' '+[math]::Ceiling($_.Length/1KB)+'K '+$_.LastWriteTimeUtc.ToString('MM-dd') })) -join ' | ' }else{ 'no Config folder here (its data is elsewhere)' }) }; '-- 2 the data folders under AppData (each belongs to one install) --'; $a=Join-Path $env:APPDATA 'MetaQuotes\Terminal'; if(Test-Path $a){ foreach($f in @(Get-ChildItem $a -Directory -Force -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '^[0-9A-Fa-f]{32}$' })){ $o=Join-Path $f.FullName 'origin.txt'; $sd=Join-Path $f.FullName 'config\servers.dat'; '   '+$f.Name.Substring(0,8)+'...   belongs to: '+$(if(Test-Path $o){ ((RT0 $o) -replace '[^\x20-\x7E]','').Trim() }else{ 'no origin.txt' })+'   servers.dat: '+$(if(Test-Path $sd){ ''+[math]::Ceiling((Get-Item $sd).Length/1KB)+'K' }else{ 'not there' }) } } else { '   no folder '+$a }; '-- 3 MetaTrader installers in Downloads and on the Desktop (names only) --'; $n=0; foreach($w in 'Downloads','Desktop'){ foreach($f in @(Get-ChildItem (Join-Path $env:USERPROFILE $w) -File -Filter *.exe -ErrorAction SilentlyContinue | Where-Object { $_.Name -match 'mt5|metatrader|icmarkets' })){ $n++; '   '+$w+'\'+$f.Name+'   '+[math]::Ceiling($f.Length/1KB)+'K   '+$f.LastWriteTimeUtc.ToString('yyyy-MM-dd') } }; if($n -eq 0){ '   none found' }; "== W-TT3 done =="
```

### His W-TT3 paste (Windows box clock 29 Dec 2026 16:15:53 UTC) — and his words "i want completed sir."

What the four folders hold (names only, shortened here; nothing of it is secret, no account number is in it):
- `C:\Program Files\MetaTrader 5 IC Markets EU`: folders `Bases Config Profiles Sounds`; files `terminal64.exe` 118282K,
  `MetaEditor64.exe`, `metatester64.exe`, `Terminal.ico`, `uninstall.exe`; its own Config: `servers.dat` 13K and
  `terminal.lic` 13K, both of 04-14. No `accounts.dat`, no `common.ini`, no `MQL5`, no `logs`. **It is the installer's own
  output, untouched since 14 April: its data lives under AppData (`4B1CE69F…`).**
- `C:\MT5_real`, `C:\MT5_sensor`: used in place (`accounts.dat`, `common.ini`, `terminal.ini` of 28-29 Dec, `MQL5`, `logs`,
  bot folders). `C:\MT5_v18`: `common.ini` of 06-02 in place, data under AppData (`A717D7A7…`).
- All four `terminal64.exe` are the same size. Six data folders under AppData; installers of 14 April in Downloads.

Read back: a template can be a COPY of the Program Files folder, and of that folder only. It holds no account, no
settings, no Expert Advisor folder. Never copy from `C:\MT5_real`, `C:\MT5_sensor` or `C:\MT5_v18`.

## BLOCK W-TT4 — Windows, WRITES ONE NEW FOLDER (filed 2026-12-29 16:19 UTC; against his W-TT3 paste)

Makes `C:\SignalMeshTerminal\mt5_template` as a copy of `C:\Program Files\MetaTrader 5 IC Markets EU`. Before it copies
it checks the source again and REFUSES (copies nothing) when: `terminal64.exe` is missing; the source's own Config
holds `accounts.dat`, `common.ini` or `terminal.ini`; the source holds `MQL5`, `logs` or `Tester`; a chart file in its
Profiles carries `<expert>`; the template already exists. The copy is `robocopy /E`: it never deletes and never
writes to the source. It starts, stops and changes no MetaTrader.
Then the option "Allow algorithmic trading": the block reads the `[Experts]` lines (numeric flags only: no login, no
password, no address can pass the pattern) from the settings of THIS install under AppData — the terminal the v7
executor trades through, so its flags are the ones that allow a program to trade — and writes them as the template's
`Config\common.ini`. **Whether MetaTrader takes them from there is NOT KNOWN: the acceptance run's own R2 line
(`trade_allowed yes / no`) is the witness. If it says no, the tick is made once by hand in the template.**
Correct output: `clean: yes`, `robocopy answer` below 8, the template with the source's file count and size,
`terminal64.exe … size of the source: True`, `written: …` (or `NOT WRITTEN`, which is not a failure of the copy),
`an account file in it: False`, server names beginning `ICMarkets` (or `NONE READ`), `running: 4   from the
template: 0`, `== W-TT4 done ==`.
**What it hides:** file names of the copy; the settings file it reads is never printed except those flag lines.
Tried in PowerShell 7 on a stand-in (good run; second run refused; an account file and an Expert Advisor chart in the
source refused, nothing copied; no settings to read: NOT WRITTEN). NOT tried in Windows PowerShell 5.1; `robocopy`
itself was a stand-in here.

```
"== W-TT4: make the template MetaTrader by COPY (WRITES one new folder, C:\SignalMeshTerminal\mt5_template; only READS the install in Program Files; starts, stops and changes no MetaTrader) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $src='C:\Program Files\MetaTrader 5 IC Markets EU'; $t='C:\SignalMeshTerminal\mt5_template'; $ad=Join-Path (Join-Path $env:APPDATA 'MetaQuotes') 'Terminal'; function RT($p){ $y=[IO.File]::ReadAllBytes($p); if($y.Length -ge 2 -and (($y[0] -eq 255 -and $y[1] -eq 254) -or $y[1] -eq 0)){ ([Text.Encoding]::Unicode.GetString($y)).TrimStart([char]65279) } else { [Text.Encoding]::Default.GetString($y) } }; function EX($p){ $o=@(); $sec=''; foreach($l in ((RT $p) -split "`r?`n")){ $l=$l.Trim(); if($l -match '^\[(.+)\]$'){ $sec=$Matches[1] } elseif($sec -eq 'Experts' -and $l -match '^[A-Za-z]+=[-0-9]+$'){ $o+=$l } }; $o }; function SZ($d){ $f=@(Get-ChildItem $d -Recurse -File -Force -ErrorAction SilentlyContinue); ''+$f.Count+' files, '+[math]::Round((($f | Measure-Object Length -Sum).Sum)/1MB)+' MB' }; '-- 1 the source must be a clean install (its own Config holds no account and no settings; no Expert Advisor on a chart) --'; $bad=@(); $sc=Join-Path $src 'Config'; if(-not (Test-Path (Join-Path $src 'terminal64.exe'))){ $bad+='terminal64.exe is not in the source folder' }; foreach($n in 'accounts.dat','common.ini','terminal.ini'){ if(Test-Path (Join-Path $sc $n)){ $bad+=('the source Config holds '+$n) } }; foreach($n in 'MQL5','logs','Tester'){ if(Test-Path (Join-Path $src $n)){ $bad+=('the source holds a folder '+$n) } }; $chr=@(Get-ChildItem (Join-Path $src 'Profiles') -Recurse -File -Filter *.chr -Force -ErrorAction SilentlyContinue); $ea=0; foreach($f in $chr){ if((RT $f.FullName) -match '<expert>'){ $ea++ } }; '   source: '+$src+'   '+(SZ $src); '   its Config: '+((@(Get-ChildItem $sc -File -Force -ErrorAction SilentlyContinue | Sort-Object Name | ForEach-Object { $_.Name })) -join ' '); '   chart files in its Profiles: '+$chr.Count+'   with an Expert Advisor attached: '+$ea; if($ea -gt 0){ $bad+='a chart with an Expert Advisor is in the source Profiles' }; if(Test-Path $t){ $bad+=($t+' already exists') }; if(-not (Test-Path (Split-Path $t))){ $bad+=((Split-Path $t)+' does not exist (run W-TT1 first)') }; if($bad.Count){ foreach($x in $bad){ '   REFUSED: '+$x }; '   NOTHING WAS COPIED' } else { '   clean: yes'; '-- 2 the copy (the source is only read) --'; robocopy $src $t /E /R:1 /W:1 /NFL /NDL /NJH /NJS /NP | Out-Null; $rc=$LASTEXITCODE; '   robocopy answer '+$rc+' (below 8 = copied)   template: '+(SZ $t); $same=((Get-Item (Join-Path $src 'terminal64.exe')).Length -eq $(if(Test-Path (Join-Path $t 'terminal64.exe')){ (Get-Item (Join-Path $t 'terminal64.exe')).Length }else{ -1 })); '   terminal64.exe in the template has the size of the source: '+$same; '-- 3 the option "Allow algorithmic trading": the [Experts] lines of this install''s own settings are written into the template --'; $own=$null; foreach($f in @(Get-ChildItem $ad -Directory -Force -ErrorAction SilentlyContinue)){ $o=Join-Path $f.FullName 'origin.txt'; if((Test-Path $o) -and (((RT $o) -replace '[^\x20-\x7E]','').Trim().ToLower() -eq $src.ToLower())){ $own=Join-Path (Join-Path $f.FullName 'config') 'common.ini' } }; $ex=@(); if($own -and (Test-Path $own)){ $ex=@(EX $own) }; if($ex.Count){ [IO.File]::WriteAllText((Join-Path (Join-Path $t 'Config') 'common.ini'), "[Experts]`r`n"+($ex -join "`r`n")+"`r`n", [Text.Encoding]::Unicode); '   written: '+($ex -join '  ') } else { '   NOT WRITTEN: no [Experts] lines could be read from this install''s settings' }; '-- 4 the template as it is now --'; $tc=Join-Path $t 'Config'; '   folders: '+((@(Get-ChildItem $t -Directory -Force | ForEach-Object { $_.Name }) | Sort-Object) -join ' '); '   its Config: '+((@(Get-ChildItem $tc -File -Force -ErrorAction SilentlyContinue | Sort-Object Name | ForEach-Object { $_.Name+' '+[math]::Ceiling($_.Length/1KB)+'K' })) -join ' | '); '   an account file in it: '+(Test-Path (Join-Path $tc 'accounts.dat'))+' (must be False)'; $names=@(); foreach($f in @(Get-ChildItem $tc -File -Force -ErrorAction SilentlyContinue | Where-Object { $_.Length -lt 4000000 })){ $by=[IO.File]::ReadAllBytes($f.FullName); foreach($s in ([Text.Encoding]::Unicode.GetString($by)),$(if($by.Length -gt 1){ [Text.Encoding]::Unicode.GetString($by,1,$by.Length-1) }else{ '' }),([Text.Encoding]::Default.GetString($by))){ foreach($m in [regex]::Matches($s,'ICMarkets[A-Za-z0-9]{0,20}(-[A-Za-z0-9]{1,12}){1,3}')){ $names+=$m.Value } } }; $names=@($names | Sort-Object -Unique); '   server names readable in it: '+$(if($names.Count){ ($names | Select-Object -First 20) -join '   ' }else{ 'NONE READ' }) }; '-- 5 the terminals running now --'; $all=@(Get-Process terminal64 -ErrorAction SilentlyContinue); '   running: '+$all.Count+'   from the template: '+@($all | Where-Object { $_.Path -and $_.Path.ToLower().StartsWith($t.ToLower()) }).Count+' (must be 0)'; "== W-TT4 done =="
```

### His W-TT4 paste (Windows box clock 29 Dec 2026 16:22:08 UTC) — THE TEMPLATE IS MADE

With it his words: "If all done them make guard that another window not make mistake."

```
-- 1 --  source: C:\Program Files\MetaTrader 5 IC Markets EU   579 files, 255 MB
         its Config: servers.dat terminal.lic
         chart files in its Profiles: 16   with an Expert Advisor attached: 0
         clean: yes
-- 2 --  robocopy answer 1 (below 8 = copied)   template: 579 files, 255 MB
         terminal64.exe in the template has the size of the source: True
-- 3 --  written: AllowDllImport=0  Enabled=1  Account=0  Profile=0  Chart=0  Api=0  WebRequest=0
-- 4 --  folders: Bases Config Profiles Sounds
         its Config: common.ini 1K | servers.dat 13K | terminal.lic 13K
         an account file in it: False (must be False)
         server names readable in it: NONE READ
-- 5 --  running: 4   from the template: 0 (must be 0)
== W-TT4 done ==
```

Read back (2026-12-29 16:25 UTC). The copy is whole (579 of 579 files, the same size), holds no account file and no Expert Advisor
chart; the four terminals were not touched. `Enabled=1` was written. **Two things it does not show:** whether
MetaTrader reads that line as "Allow algorithmic trading" (NOT KNOWN: the real run's R2 line says it; W-TT2's
part 3 printed nothing here because W-TT2 was not run again), and the broker's server names (`NONE READ`: the
installer's `servers.dat` is not plain text) — so the server name is the one his own demo account shows, typed by
him. It is not "all done": every REAL MetaTrader test is NOT RUN. The guard he asked for is
`docs/TRADING_TERMINAL_GUARD.md` with `tests/test_tt_guard_5306.py`.

### The next step — HIS OWN console window on the Windows box (not a block: the tool asks for a login and a password)

`cd C:\SignalMeshTerminal\bridge` then `python tt_accept.py --server <the server name his demo account shows>`.
Read-only: no `--orders`. The login and the password are typed into that window and never into chat. He pastes the
report; section 3 of `docs/TRADING_TERMINAL_ACCEPTANCE.md` is filled from it.

### His first REAL `tt_accept.py` report (Windows box, 29 Dec 2026 17:13:15 to 17:17:24 UTC) — R3 FAIL, AND WHY

Before it he asked: "what i expect have one button login mt5 account ... not like command." Answered from the code: the
Account Manager page (`/trading-terminal/accounts`) has that form and a Connect button; the command is the one-time
proof. He then ran the command exactly as handed: `--server "SERVER-NAME"`. **The placeholder was this window's.**
With the report his words: "i give username and password then mt5 terminal open and ask server and i also give -
ICMarketsEU-Demo" (typed into the MetaTrader window that opened, not into the tool).

```
== ACCEPT start 2026-12-29 17:13:15 UTC — REAL MT5 ==      This run: READ ONLY. Login *****532.
R1 environment: PASS — Python 3.11.9, Windows, MetaTrader5 package 5.0.5735, mode REAL MT5
R2 own terminal: NOT KNOWN — the terminal started, but the login was refused, so the terminal could not be read
    copied by the supervisor's own code to <work>\accounts\1: 581 files, 267.5 MB, 51.8 s; marker file present: yes
    path guard (ensure_inside): passed
    first start failed: initialize failed: (-10005, 'IPC timeout'). One more try after the Worker's own wait.
    initialize (path = our copy, portable): 2 attempt(s); the last returned FALSE in 40.6 s
R3 authentication: FAIL — login *****532 was REFUSED: initialize failed: (-6, 'Terminal: Authorization failed')
R4 R5 R6 R7: NOT RUN — the Worker never connected to this run's own terminal
R8 secrets: PASS — password hits: 0 (2 files under <work>; MetaTrader's own 1131 files: 0)
initialize calls: 2; every one was for the terminal copy inside the work folder: yes
the terminal copy after the run: NOT REMOVED (files in use?)
order_check stopped by the wall: 0   order_send stopped by the wall: 0   order_send that reached the terminal: 0
== ACCEPT done: 2 PASS, 1 FAIL, 4 NOT RUN, 1 NOT KNOWN — REAL MT5 ==
```

Read back (2026-12-29 17:20 UTC). The tool did what it is for: it started only its own copy, sent nothing, kept the password out of
every file, and said FAIL where it failed. The FAIL is no finding about the broker: a server named `SERVER-NAME` does
not exist. NOT KNOWN from this report: whether the login he typed by hand into the window went through; whether a
terminal from the copy still runs (the tool's next run stops its own by exact path and wipes the copy before it
copies again — `Supervisor._wipe`); whether "Allow algorithmic trading" took in the copy. The first start of a fresh
copy took longer than the 60 s the Worker waits (`IPC timeout`), the second try answered: seen once, not a rule.
The full login is in his paste and is NOT written here: only 52834417 and 52901228 are ever written.

### The next step — the same run, with the server name he gave

`cd C:\SignalMeshTerminal\bridge; python tt_accept.py --server "ICMarketsEU-Demo"` in his own window. Nothing is typed
into the MetaTrader window that opens.

### His second REAL report (Windows box, 29 Dec 2026 17:24:29 to 17:24:39 UTC) — R2 FAIL: THE TOOL'S OWN LEFTOVER

Run with `--server "ICMarketsEU-Demo"`. He pasted it without a word.

```
R1 environment: PASS
R2 own terminal: FAIL — the folder <work>\accounts\1 exists and was not made by this tool: nothing was touched
R3 R4 R5 R6 R7: NOT RUN — the Worker never connected to this run's own terminal
R8 secrets: PASS — password hits: 0 (4 files under <work>; MetaTrader's own files in the copy: 1 searched, 1 skipped)
initialize calls: 0     order_check stopped: 0   order_send stopped: 0   order_send that reached the terminal: 0
the terminal copy after the run: NOT REMOVED (files in use?)
== ACCEPT done: 2 PASS, 1 FAIL, 5 NOT RUN, 0 NOT KNOWN — REAL MT5 ==
```

Read back (2026-12-29 17:29 UTC). **This window had told him "the tool's next run stops and removes its own copy by itself". That
was wrong.** `Supervisor._wipe` returns at once when the marker is missing, and run 1's first removal had taken the
marker and left what was locked (2 files; one over 32 MB or in use, most likely `terminal64.exe` itself: NOT SEEN).
The refusal is the tool being right about a folder without its marker; the fault is how the folder got that way.
Whether a terminal from the copy still runs: NOT KNOWN from the report — W-TT5 asks before it removes.

## BLOCK W-TT5 — Windows, DELETES ONE FOLDER OF THE TOOL'S OWN (filed 2026-12-29 17:29 UTC; against his report of 17:24 UTC)

Removes `C:\SignalMeshTerminal\accept\accounts` (the leftover of the test run; the tool's report itself says "delete
<work>\accounts by hand"), and ONLY when no `terminal64.exe` runs from under `C:\SignalMeshTerminal`. It stops no
process: if one runs from there it says so and deletes nothing. The reports beside the folder stay.
Correct output: `running: 4   from C:\SignalMeshTerminal: 0`, `files left: 2` (or a few) with their names, `the marker
of the tool in it: False`, `removed: True`, `terminals running: 4`, and the NEXT line with the test command.
**What it hides:** digits runs of six or more in the names (a folder may be named after the login); names past twelve.
Tried in PowerShell 7 on a stand-in: no folder; two leftover files (removed); a process of ours running (NOT REMOVED,
nothing deleted). NOT tried in Windows PowerShell 5.1. The guard's test was widened for exactly this removal, by name.

```
"== W-TT5: remove the test run's leftover terminal copy (DELETES one folder of this tool's own, C:\SignalMeshTerminal\accept\accounts, and only when no MetaTrader runs from C:\SignalMeshTerminal; stops nothing) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $w='C:\SignalMeshTerminal\accept\accounts'; $root='c:\signalmeshterminal\'; '-- 1 the terminals running now --'; $all=@(Get-Process terminal64 -ErrorAction SilentlyContinue); $mine=@($all | Where-Object { $_.Path -and $_.Path.ToLower().StartsWith($root) }); '   running: '+$all.Count+'   from C:\SignalMeshTerminal: '+$mine.Count; foreach($p in $mine){ '      '+$p.Path }; '-- 2 what is left in the folder --'; $gone=$false; if(-not (Test-Path $w)){ '   the folder is not there: nothing to remove'; $gone=$true } else { $f=@(Get-ChildItem $w -Recurse -File -Force -ErrorAction SilentlyContinue); '   files left: '+$f.Count+', '+[math]::Round((($f | Measure-Object Length -Sum).Sum)/1MB)+' MB'; foreach($x in @($f | Select-Object -First 12)){ '      '+(($x.FullName.Substring($w.Length)) -replace '\d{6,}','*****')+'   '+[math]::Ceiling($x.Length/1KB)+'K' }; '   the marker of the tool in it: '+(Test-Path (Join-Path (Join-Path $w '1') '.signalmesh_tt_account')); if($mine.Count){ '   NOT REMOVED: a MetaTrader still runs from this tool''s folder. Nothing was deleted.' } else { Remove-Item -Recurse -Force $w -ErrorAction SilentlyContinue; $gone=-not (Test-Path $w); '   removed: '+$gone; if(-not $gone){ foreach($x in @(Get-ChildItem $w -Recurse -File -Force -ErrorAction SilentlyContinue | Select-Object -First 5)){ '      still there (in use?): '+(($x.FullName.Substring($w.Length)) -replace '\d{6,}','*****') } } } }; '-- 3 after --'; '   terminals running: '+@(Get-Process terminal64 -ErrorAction SilentlyContinue).Count+' (the same number as in part 1)'; if($gone){ '   NEXT, in this window:   cd C:\SignalMeshTerminal\bridge; python tt_accept.py --server "ICMarketsEU-Demo"' } else { '   NEXT: paste this output; do not run the test yet' }; "== W-TT5 done =="
```

### His W-TT5 paste (Windows box clock 29 Dec 2026 17:30:51 UTC) — THE LEFTOVER IS REMOVED

`running: 4   from C:\SignalMeshTerminal: 0` · `files left: 2, 67 MB`: `\1\MetaEditor64.exe 68864K`,
`\1\logs\metaeditor.log 45K` · `the marker of the tool in it: False` · `removed: True` · `terminals running: 4`.
Read back (2026-12-29 17:31 UTC). The block ran right in Windows PowerShell 5.1. **The window's guess was wrong again in one detail:**
what had been locked was not `terminal64.exe` but `MetaEditor64.exe` — a fresh terminal starts MetaEditor from its own
folder (its log is there), and `stop_terminal_process` ends `terminal64.exe` only. By 17:30 it had ended by itself.
So the fix owed is: marker last, MetaEditor of our own folder ended too, the stop waited for. He ran the block and
pasted it, one paste per step; the test command is the next step.

### His third REAL report (Windows box, 29 Dec 2026 17:33:57 to 17:34:58 UTC) — LOGIN REFUSED, and "crazy sir"

```
R1 environment: PASS
R2 own terminal: NOT KNOWN — the terminal started, but the login was refused, so the terminal could not be read
    copied by the supervisor's own code to <work>\accounts\1: 581 files, 267.5 MB, 6.1 s; marker file present: yes
    initialize (path = our copy, portable): 1 attempt(s); the last returned FALSE in 8.5 s
R3 authentication: FAIL — login *****532 was REFUSED: initialize failed: (-6, 'Terminal: Authorization failed')
R4 R5 R6 R7: NOT RUN          R8 secrets: PASS — password hits: 0
initialize calls: 1; every one was for the terminal copy inside the work folder: yes
the terminal copy after the run: NOT REMOVED (files in use?)       order_send that reached the terminal: 0
== ACCEPT done: 2 PASS, 1 FAIL, 4 NOT RUN, 1 NOT KNOWN — REAL MT5 ==
```

Read back (2026-12-29 17:39 UTC). Three runs, three stops, and he is right to be angry: the first two were this window's and the
tool's. This one is a refusal by the terminal, and the report cannot say why. Three causes fit and it is NOT KNOWN
which (acceptance record): the password as it arrived (Ctrl+V does not paste into Python's hidden prompt on Windows:
`getpass` reads with `msvcrt.getwch`, key by key), the account's own data, or a fresh copy that does not know the
server. No fourth guess is handed as a fix. Asked of him: how the password was entered, and what the broker's own
message for this account says (platform, server) — never the password. Owed in the tool: the copy's journal lines
in the report on a refused login; a control character in a password asked again; the `_wipe` fault.

### His answer (2026-12-29 17:42 UTC): the broker's data for the demo account — and the password, in chat

He wrote the account's platform (MT5 Demo), the server (`ICMarketsEU-Demo`), the currency (USD) and the PASSWORD, with
"do it it is demo account sir. do not worry this password." **The password is not written here or anywhere in this
repository, and it is put into no block.** This window cannot log in from where it runs (no MetaTrader, no route to
the broker or to his Windows box), so "do it" is not something it can do; he was told so plainly. He was advised that
the password is now in a chat record and can be changed after the tests; a demo account, his choice.
What the answer settles: the platform and the server name are the ones the runs used, so of the three causes of run 3
the account's own data is the least likely. How the password was entered he did not say. Next: W-TT5 again (the
leftover), then the same run with the password pasted by the RIGHT MOUSE BUTTON — one variable changed. If that run
is refused too, the entry is ruled out and what is left is the fresh copy not knowing the server.

### His second W-TT5 paste (Windows box clock 29 Dec 2026 17:43:47 UTC) — and "give direct command with that user id and password. easy"

`running: 4   from C:\SignalMeshTerminal: 0` · `files left: 2` (`MetaEditor64.exe`, `metaeditor.log`) · `removed: True`.
Read back (2026-12-29 17:45 UTC). The leftover of run 3 is gone; the same two files as after run 1, so the fault repeats as described.
His request was declined, with the reasons: the tool takes no password as an argument (his own conditions of 29 Dec:
credentials never in logs); a command holding it is saved by PowerShell in its history file on that box and is
readable in the process list while it runs; and the report's line "the password was typed at the keyboard; it was
never an argument" would then be false. The easy way that keeps all of that true: the printed command, the login
typed, the password by the right mouse button.

### His fourth REAL report, the SUMMARY only (Windows box, report of 17:54:19, finished 17:54:30 UTC) — "same so what will do?"

`R1 PASS · R2 FAIL · R3 to R7 NOT RUN · R8 PASS · initialize calls: 0 · NOT REMOVED · 2 PASS, 1 FAIL, 5 NOT RUN`.
Read back (2026-12-29 17:57 UTC). Ten seconds and no `initialize`: the run stopped in R2 before anything was started. The R2 line
itself is not in his paste, so its reason is NOT SEEN; the shape is that of run 2 (the leftover folder). But W-TT5
had removed the folder at 17:43:47 — so a run that he did not paste lies between 17:43 and 17:54, and what its R3
said (the run with the password by the right mouse button?) is NOT KNOWN. The reports are on the box and say it.

## BLOCK W-TT6 — Windows, READS THE REPORTS, DELETES ONE FOLDER OF THE TOOL'S OWN (filed 2026-12-29 17:57 UTC)

Part 1 prints, for every `accept_report_*.txt` in `C:\SignalMeshTerminal\accept`, the lines of R2 and R3 (the tool wrote
them scrubbed: no password, the login masked; runs of six or more digits are masked once more). Parts 2 to 4 are
W-TT5: the leftover `accounts` folder goes only when no `terminal64.exe` runs from under `C:\SignalMeshTerminal`.
It ends with "Do not run the test again yet": with the 5.306 tool every run leaves the folder behind.
Correct output: `reports: 5` (or the number there is), each with its R2 and R3 lines; `running: 4   from
C:\SignalMeshTerminal: 0`; `removed: True`; `== W-TT6 done ==`.
**What it hides:** R1 and R4 to R8 of every report and the SUMMARY; file names past six in the leftover.
Tried in PowerShell 7 on a stand-in (two reports and a leftover; then no folder). NOT tried in Windows PowerShell 5.1.

```
"== W-TT6: what every test report on this box says in R2 and R3, then remove the test run's leftover copy (READS the reports; DELETES one folder of this tool's own, C:\SignalMeshTerminal\accept\accounts, and only when no MetaTrader runs from C:\SignalMeshTerminal; stops nothing) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $a='C:\SignalMeshTerminal\accept'; $w='C:\SignalMeshTerminal\accept\accounts'; $root='c:\signalmeshterminal\'; '-- 1 the reports (the tool wrote them; the password is in none, the login is masked) --'; $reps=@(Get-ChildItem $a -File -Filter 'accept_report_*.txt' -ErrorAction SilentlyContinue | Sort-Object Name); '   reports: '+$reps.Count; foreach($r in $reps){ '   '+$r.Name; $on=$false; foreach($l in @(Get-Content $r.FullName -Encoding UTF8 -ErrorAction SilentlyContinue)){ if($l -match '^SUMMARY'){ break }; if($l -match '^R[1-8] '){ $on=($l -match '^R[23] ') }; if($on -and $l.Trim()){ '      '+(($l.TrimEnd() -replace '\d{6,}','*****')) } } }; '-- 2 the terminals running now --'; $all=@(Get-Process terminal64 -ErrorAction SilentlyContinue); $mine=@($all | Where-Object { $_.Path -and $_.Path.ToLower().StartsWith($root) }); '   running: '+$all.Count+'   from C:\SignalMeshTerminal: '+$mine.Count; foreach($p in $mine){ '      '+$p.Path }; '-- 3 the leftover folder --'; $gone=$false; if(-not (Test-Path $w)){ '   the folder is not there: nothing to remove'; $gone=$true } else { $f=@(Get-ChildItem $w -Recurse -File -Force -ErrorAction SilentlyContinue); '   files left: '+$f.Count+', '+[math]::Round((($f | Measure-Object Length -Sum).Sum)/1MB)+' MB'; foreach($x in @($f | Select-Object -First 6)){ '      '+(($x.FullName.Substring($w.Length)) -replace '\d{6,}','*****')+'   '+[math]::Ceiling($x.Length/1KB)+'K' }; if($mine.Count){ '   NOT REMOVED: a MetaTrader still runs from this tool''s folder. Nothing was deleted.' } else { Remove-Item -Recurse -Force $w -ErrorAction SilentlyContinue; $gone=-not (Test-Path $w); '   removed: '+$gone } }; '-- 4 after --'; '   terminals running: '+@(Get-Process terminal64 -ErrorAction SilentlyContinue).Count+' (the same number as in part 2)'; '   NEXT: paste this output. Do not run the test again yet.'; "== W-TT6 done =="
```

### His W-TT6 paste (Windows box clock 29 Dec 2026 17:59:47 UTC) — FIVE REPORTS, THREE REFUSED LOGINS, and his own finding

```
reports: 5
17:13:15  R2 NOT KNOWN (copy 51.8 s; IPC timeout, then FALSE in 40.6 s)   R3 FAIL  (-6 Authorization failed)   [placeholder server]
17:24:29  R2 FAIL  the folder <work>\accounts\1 exists and was not made by this tool                         R3 NOT RUN
17:33:57  R2 NOT KNOWN (copy 6.1 s; 1 attempt, FALSE in 8.5 s)            R3 FAIL  (-6 Authorization failed)
17:51:20  R2 NOT KNOWN (copy 3.7 s; 1 attempt, FALSE in 9.2 s)            R3 FAIL  (-6 Authorization failed)
17:54:19  R2 FAIL  the folder <work>\accounts\1 exists and was not made by this tool                         R3 NOT RUN
running: 4   from C:\SignalMeshTerminal: 0      files left: 2 (MetaEditor64.exe, metaeditor.log)      removed: True
```

With it his words: "maybe this account problem because i locally loging but till now not show balance 200 usd so
maybe open another new account."
Read back (2026-12-29 18:01 UTC). The block ran right in Windows PowerShell 5.1. The run he had not pasted is 17:51:20: the login
refused a third time, in 9.2 s (how the password was entered in it he did not say). **His own observation is the
first evidence from OUTSIDE the tool:** his own MetaTrader, with the same account, does not show the balance either.
Two independent places failing on one account points at the account, not at the tool or the copy — likely, not
proven: NOT SEEN what his own MetaTrader printed. His proposal (a new demo account) is the cheapest test there is,
and it was taken: a new MT5 demo account at IC Markets EU, FIRST seen working with its balance in his own MetaTrader
on his own computer (never in a terminal of the Windows box), THEN one run of the tool. The leftover is cleared.

### His word (2026-12-29 18:24 UTC): "52901228 can check. 3 demo account have so we can use this account for test."

Taken, for the READ-ONLY run only. It is the better test: 52901228 is known to work (v18 trades it every day), so
one run separates the two suspects — accepted: the tool and its copy are sound and the other demo account was the
fault; refused: the fault is in the copy or the tool. What the tool does with a bot account, from its code
(`BOT_LOGINS`): it logs in from ITS OWN terminal copy, R3 says "this is the account the v18 bot trades: this run only
looks at it", and the wall refuses every order for it ("this account is traded by a bot") — also with `--orders`,
which is not used. `C:\MT5_v18` and the service SniperExecutorV18 are not touched by anything in it.
**Said to him as NOT SEEN on his box:** that the v18 terminal stays connected while a second terminal is logged into
the same account. MetaTrader allows one account in several terminals; here it has not been watched. The server name
`ICMarketsEU-Demo` for this account is from the record of 8 Dec ("same broker server"), not from a paste of today.
The full suite of 5.307 alone: 3758 passed, 50 skipped, 0 failed (672 s); committed `41a14c2`, pushed, NOT merged.
(The first full run of 5.307 was spoiled by this window starting a second pytest beside it; the second found one
version pin in `tests/test_crypto_hunter_5185_investment_replay.py`, moved to 5.307; the third is the one counted.)

### His report of 18:44:51 UTC (login 52901228, read-only) — R2 FAIL on the leftover again; then "maybe handsoff and try new window sir"

`R1 PASS · R2 FAIL — the folder <work>\accounts\1 exists and was not made by this tool · R3 to R7 NOT RUN · R8 PASS ·
initialize calls: 0 · 14 files under <work>`. Read back (2026-12-29 18:46 UTC). The login of 52901228 was NOT tried: the run stopped
on the leftover of a run made after W-TT6 (14 files under `<work>` against 5 reports at 17:59: runs this window has
NOT SEEN). So the question "the account or the copy" is still open. The loop (a run leaves a folder, the next run
refuses it) is the 5.306 tool's and ends with 5.307; until then one paste does both steps: W-TT7.
His wish for a new window is his to decide. What a new window needs is on the work branch only (draft 234, NOT
merged): `docs/TRADING_TERMINAL_GUARD.md`, this record, 5.307.

## BLOCK W-TT7 — Windows, DELETES ONE FOLDER OF THE TOOL'S OWN, THEN STARTS THE READ-ONLY TEST (filed 2026-12-29 18:46 UTC)

W-TT5's clean-up and the test in ONE paste, so that no run meets a leftover: the folder
`C:\SignalMeshTerminal\accept\accounts` goes only when no `terminal64.exe` runs from under `C:\SignalMeshTerminal`;
only then `tt_accept.py --server "ICMarketsEU-Demo"` starts in the same window (read-only: no `--orders`). The tool
asks for the login and the password there; neither is in the block.
Correct output: `terminals running: 4   from C:\SignalMeshTerminal: 0`, `removed: True` (or "not there"), then the
tool's own lines and its report, then `== W-TT7 done ==`.
**What it hides:** the names of the leftover files (W-TT5 and W-TT6 showed them: `MetaEditor64.exe` and its log).
Tried in PowerShell 7 on a stand-in with a stand-in for the tool (leftover present; no folder). NOT tried in Windows
PowerShell 5.1.

```
"== W-TT7: clear the test run's leftover copy, then start the READ-ONLY test in this window (DELETES one folder of this tool's own, C:\SignalMeshTerminal\accept\accounts, and only when no MetaTrader runs from C:\SignalMeshTerminal; stops nothing; the test asks for the login and the password here) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $w='C:\SignalMeshTerminal\accept\accounts'; $root='c:\signalmeshterminal\'; $all=@(Get-Process terminal64 -ErrorAction SilentlyContinue); $mine=@($all | Where-Object { $_.Path -and $_.Path.ToLower().StartsWith($root) }); '-- 1 terminals running: '+$all.Count+'   from C:\SignalMeshTerminal: '+$mine.Count+' --'; $gone=$false; if(-not (Test-Path $w)){ '-- 2 the leftover folder is not there: nothing to remove --'; $gone=$true } else { $f=@(Get-ChildItem $w -Recurse -File -Force -ErrorAction SilentlyContinue); if($mine.Count){ '-- 2 NOT REMOVED: a MetaTrader still runs from this tool''s folder. Nothing was deleted. --' } else { Remove-Item -Recurse -Force $w -ErrorAction SilentlyContinue; $gone=-not (Test-Path $w); '-- 2 files left: '+$f.Count+'   removed: '+$gone+' --' } }; if($gone){ '-- 3 the test starts now: type the login, then the password with the RIGHT MOUSE BUTTON (not Ctrl+V), Enter --'; Set-Location 'C:\SignalMeshTerminal\bridge'; python tt_accept.py --server "ICMarketsEU-Demo" } else { '-- 3 the test was NOT started: paste this output --' }; "== W-TT7 done =="
```

### His W-TT7 paste (Windows box clock 29 Dec 2026 18:48:54 UTC) — the clean-up worked; the test refused at the password line

`terminals running: 4   from C:\SignalMeshTerminal: 0` · `files left: 2   removed: True` · login 52901228 typed ·
`MT5 password (...): tt_accept: REFUSED - no login or password was typed. Nothing was started and nothing was sent.`
With it: "so problem solved? wow". Read back (2026-12-29 18:50 UTC): NOT solved, and said so. W-TT7 ran right in Windows PowerShell
5.1 and the leftover is gone. The tool then stopped itself at the password line: that message is its answer to an
end-of-input or to Ctrl+C at the prompt (`except (EOFError, KeyboardInterrupt)`); which of the two, and which key he
pressed, is NOT KNOWN. Nothing was copied or started, so there is no new leftover. The login of 52901228 is still
NOT tried. Next: W-TT7 again; the password by the right mouse button, or typed by hand if that does not paste.

### His second W-TT7 paste (Windows box, 29 Dec 2026 18:50:31; the run 18:50:56 to 18:51:58 UTC) — 52901228 REFUSED TOO

```
-- 2 the leftover folder is not there: nothing to remove --
R1 environment: PASS
R2 own terminal: NOT KNOWN — copied ... 581 files, 267.5 MB, 3.7 s; initialize: 1 attempt(s); FALSE in 8.9 s
R3 authentication: FAIL — login 52901228 was REFUSED: initialize failed: (-6, 'Terminal: Authorization failed')
R4 R5 R6 R7: NOT RUN          R8 secrets: PASS — password hits: 0 (16 files)
initialize calls: 1 (the copy)     NOT REMOVED (files in use?)     order_send that reached the terminal: 0
== ACCEPT done: 2 PASS, 1 FAIL, 4 NOT RUN, 1 NOT KNOWN — REAL MT5 ==
```

With it: "Maybe need to think something else sir". Read back (2026-12-29 18:59 UTC). He is right. **An account that v18 trades every
day is refused in 8.9 s exactly as the new one was in 8.5 and 9.2 s.** So "the other demo account is broken" does not
explain it; what the two share is this tool's fresh terminal copy (or a password that did not arrive, twice: it
cannot be excluded from here). What differs from a terminal that works: the copy has never been started before
(every copy starts MetaEditor, his first run showed a window asking for a server), it is portable, and its
`servers.dat` is the installer's of April. **Which of these it is, is NOT KNOWN, and no fix is handed on a guess.**
MetaTrader's journal says it. 5.306 deletes the journal; 5.307 reads it — and, added now, asks the terminal to
close first, because a terminal ended by force may never write it. This window's own shortcut is on the list of
suspects: block W-TT4 made the template by copy and left out "start it once by hand", which the README asks for.
Next: his "merge" for 234 (5.307), the Linux update, then ONE Windows paste that fetches 5.307 and runs the test.

### His S0 paste (Linux box, 29 Dec 2026 19:27:51 UTC) and his word — "if done then merge sir"

```
branch claude/quirky-davinci-8wvfxd  head 8f02938        app 5.306  sweeper 5.306
app Up 6 hours (healthy) · cryptohunter Up 2 days · db Up 13 days (healthy) · redis · stockhunter · sweeper Up 6 hours
not GREEN: shared_signal_ids AMBER · mt5_outside_witness RED (3 of 310 series differ)   watcher rows: 20   GREEN 18
compare: 12-29 02:20 | 52834417 | 310 | 3 | 265088 | 0 | 0 | 10 | 0 | AGREE   (differ 1, 2, 3 and different 8, 9, 10 on three nights)
backup brotherbot-20261228-2222.dump ok True; the receipt names it: True, same sha256: True
Traceback lines: app 0  sweeper 0        disk: 108G free of 193G, 45% used
```

Read back (2026-12-29 19:30 UTC). The box is where the record says: the right branch, head `8f02938`, 5.306 on both, every container
up, the two standing rows and no third, the backup with its receipt. **Traceback 0 and 0: the duplicate-id errors of
this morning are not in the last 24 hours' count any more** (the count hides the text; the fix of 5.306 is the
likely reason, NOT SEEN as cause). One thing grows and is not this window's: `mt5_outside_witness` differs on 1, then
2, then 3 series in three nights (`different` 8, 9, 10; missing 0; clock AGREE). It is the bot account's history
against the platform's bars, older than the Trading Terminal; it is in OPEN TODAY and needs a look of its own.
**The word:** the question put to him was "Do you write merge for pull request 234"; he answered with this paste and
"if done then merge sir". The work asked for was done (5.307 tested: 3760 passed alone) and the paste is clean, so it
was read as the word and **pull request 234 was merged at 19:29:02 UTC: merge commit `01bce24` on
`claude/quirky-davinci-8wvfxd`.** Nothing on a box changed by that.

## BLOCK U18 — WRITES (filed 2026-12-29 19:30 UTC; for 5.307, against his S0 paste of 19:27 UTC)

Linux box `vmi3221804`. Updates the box to 5.307: pulls, builds `app` and `sweeper`, starts both, waits four minutes,
then reads. 5.307 changes two files that only the Windows box runs (`tt_accept.py`, `tt_bridge.py`) and documents:
no page, table, switch or setting changes, and the platform's own behaviour is the same. The restart is needed
because the platform serves those two files, with their hashes, from its image. It does NOT touch cryptohunter,
stockhunter, the database, the Windows box or any MetaTrader. It stops before anything is built when the branch is
not `claude/quirky-davinci-8wvfxd`, when the running version is neither 5.306 nor 5.307, or when the pull does not
bring 5.307. Part 2 is read-only, as in U17.
Tried on a stand-in at 19:29 UTC (fake docker / git / sleep; part 2 for real against this tree on a sqlite file, with
the real app answering on port 8000): the good path, a wrong branch, a box on 5.305, a pull that did not bring
5.307, a pull that fails, a build that fails — in the five wrong cases nothing was started — and a second run on a
box already on 5.307. NOT tried: Postgres for part 2, a real build, a real restart. What it hides: `cut -c1-330`
shortens a long line; `tail -n 22` would show only the end of a Python error; Traceback is a count of six minutes.
**Correct output:** `app 5.307  sweeper 5.307`; both containers Up; tables 9 of 9; both switches OFF; rows 0 0 0; the
four pages 302 or 303; the files line reads `tt-accept.py 6d5520ed4558 | tt-bridge.py fcd0d561ad3c` (the other three
as in U17: `eab1288bf987`, `c4cf301ff761`, `0c33071a62c6`); Traceback 0 and 0; the last line `== U18 done ==`.

```bash
cd /srv/brotherbot && echo "== U18: update the box to 5.307 (RESTARTS app and sweeper; cryptohunter and stockhunter are not touched; the Trading Terminal stays OFF) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.306" ] || [ "$v" = "5.307" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.307"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --" ; docker compose exec -T app python -c $'import urllib.request, urllib.error\nfrom sqlalchemy import func, inspect\nfrom app.database import SessionLocal, engine\nfrom app.models.tt import TTAccount, TTBridge, TTCommand\nfrom app.services.tt import core\nnames = sorted(t for t in inspect(engine).get_table_names() if t.startswith("tt_"))\nprint("  tables:", len(names), "of 9 |", " ".join(names))\ndb = SessionLocal()\ntry:\n    f = core.flags(db)\n    print("  switches: trading_terminal", "ON" if f["module"] else "OFF", "| trading_terminal_execution", "ON" if f["execution"] else "OFF", "| both OFF is correct after this update")\n    print("  rows: execution services", db.query(func.count(TTBridge.id)).scalar(), "| accounts", db.query(func.count(TTAccount.id)).scalar(), "| commands", db.query(func.count(TTCommand.id)).scalar(), "| 0 0 0 before the first use")\nfinally:\n    db.close()\nclass N(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\no = urllib.request.build_opener(N)\nout = []\nfor p in ("/trading-terminal", "/trading-terminal/accounts", "/trading-terminal/strategies", "/trading-terminal/state.json"):\n    try:\n        c = o.open("http://127.0.0.1:8000" + p, timeout=15).status\n    except urllib.error.HTTPError as e:\n        c = e.code\n    except Exception as e:\n        c = type(e).__name__\n    out.append(p + " " + str(c))\nprint("  without a login (302 or 303 = sent to the login page; 404 = the route is not there):", " | ".join(out))\ndl = []\nfor n in ("tt-accept.py", "tt-bridge.py", "tt-bridge-core.py", "tt-fake-mt5.py", "tt-requirements.txt"):\n    try:\n        h = o.open("http://127.0.0.1:8000/downloads/" + n + ".sha256", timeout=15).read().decode().strip()\n    except Exception as e:\n        h = type(e).__name__\n    dl.append(n + " " + (h[:12] if len(h) == 64 else "NOT SERVED (" + h[:20] + ")"))\nprint("  files for the Windows box, each with its hash:", " | ".join(dl))\nimport fastapi, starlette\nprint("  web framework in this build: fastapi", fastapi.__version__, "starlette", starlette.__version__)' < /dev/null 2>&1 | cut -c1-330 | tail -n 22 ; echo "Traceback lines since the restart: app $(docker compose logs --since 6m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 6m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== U18 done ==" ; }
```

### His U18 paste (Linux box, 29 Dec 2026; pasted from the line after the wait, so the block's own clock line is NOT SEEN: between 19:31 and 19:39 UTC)

```
app 5.307  sweeper 5.307  head 01bce24
app Up 4 minutes (healthy) · cryptohunter Up 2 days · db Up 13 days (healthy) · redis · stockhunter · sweeper Up 4 minutes
tables: 9 of 9      switches: trading_terminal OFF | trading_terminal_execution OFF      rows: 0 | 0 | 0
without a login: /trading-terminal 302 | /accounts 302 | /strategies 302 | /state.json 302
files: tt-accept.py 6d5520ed4558 | tt-bridge.py fcd0d561ad3c | tt-bridge-core.py eab1288bf987 | tt-fake-mt5.py c4cf301ff761 | tt-requirements.txt 0c33071a62c6
web framework in this build: fastapi 0.170.3 starlette 1.11.2
Traceback lines since the restart: app 0  sweeper 0        disk: 108G free of 193G, 45% used        == U18 done ==
```

Read back (2026-12-29 19:41 UTC). **5.307 runs on the Linux box**, head `01bce24` (the merge commit), both on the same version, both
switches OFF, nothing in the three tables, the four pages behind the login, the five hashes exactly the ones this
repository has (the two new ones and the three unchanged). Traceback 0 and 0 in six minutes. What the paste does not
show: the lines before the wait (the version before, the pull, the build) — NOT SEEN, and not needed for the result.
**One thing moved that nobody chose:** the build took fastapi 0.170.3 and starlette 1.11.2; the suite ran on 0.170.1
and 1.7.0. `requirements.txt` pins neither (his decision, in OPEN TODAY). The pages answer; more is NOT KNOWN.

## BLOCK W-TT8 — Windows, WRITES FIVE FILES, DELETES THE OLD LEFTOVER, STARTS THE READ-ONLY TEST (filed 2026-12-29 19:41 UTC; against his U18 paste)

One paste instead of three. (1) Fetches the five files of 5.307 into a side folder and puts them into
`C:\SignalMeshTerminal\bridge` only when ALL five match three ways (the file, the hash the platform serves, the hash
written here — the ones of his U18 paste). (2) Clears `C:\SignalMeshTerminal\accept\accounts`, the copy the 5.306 run
of 18:50 left (the new tool refuses a folder that carries no marker), and only when no MetaTrader runs from
`C:\SignalMeshTerminal`. (3) Starts `tt_accept.py --server "ICMarketsEU-Demo"` in the same window: READ-ONLY, no
`--orders`; login 52901228 by his word; the password at the hidden line with the right mouse button or by typing.
It stops nothing, installs nothing, and touches no other MetaTrader. When a file does not match, nothing is put in
place, nothing is deleted and the test is not started.
**Correct output:** five `MATCH`, `all five match: in place`, `-- 3 ... removed: True`, then the tool's own report.
Either R3 PASS (then R1 to R5 and R8 are the first real proof), or R3 FAIL **with lines "the terminal copy was asked
to close ..." and "MetaTrader's own journal in the terminal copy ..."** — those lines are what this run is for.
At the end `the terminal copy after the run: removed` (the 5.307 wipe; if it says NOT REMOVED, that is a finding).
Tried in PowerShell 7 on a stand-in at 19:41 UTC (the real app serving the files; a stand-in `python`): the good path
with a leftover, a second run without one, one wrong hash, a platform that does not answer, a terminal of ours
running — in the last three the test was not started, and in the two fetch failures nothing was put in place or
deleted. NOT tried: Windows PowerShell 5.1, a real MetaTrader, and everything 5.307 does on Windows.

```
"== W-TT8: fetch the Trading Terminal files of 5.307, check every hash, clear the old run's leftover copy, then start the READ-ONLY test in this window (WRITES five files in C:\SignalMeshTerminal\bridge; DELETES one folder of this tool's own, C:\SignalMeshTerminal\accept\accounts, and only when no MetaTrader runs from C:\SignalMeshTerminal; stops nothing; the test asks for the login and the password here) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $b='C:\SignalMeshTerminal\bridge'; $u='https://app.signalmesh.dev/downloads/'; $list=@(@('tt-accept.py','tt_accept.py','6d5520ed4558f75f2e3897b7ad4123bfd103a4c813f207be35f3fb5da056f310'),@('tt-bridge.py','tt_bridge.py','fcd0d561ad3c8262cc11d0e7535591aa3a51b7aff7e9a876013085e70f44e029'),@('tt-bridge-core.py','tt_bridge_core.py','eab1288bf987d12070e8008f918fac6eaa50c01e41df4c799c5ef73bf1f1442c'),@('tt-fake-mt5.py','fake_mt5.py','c4cf301ff761e8fc6001a66428ea6820ac40bbd133b653fe4dd3aaec754d1a17'),@('tt-requirements.txt','requirements.txt','0c33071a62c6802ad249bbeceb605002c49965119650b33d4bb4cc31897516ba')); try{ [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12 }catch{}; '-- 1 the five files: fetched beside the folder first, put in place only when ALL five match --'; $t=Join-Path $b '_incoming'; if(Test-Path $t){ Remove-Item -Recurse -Force $t }; New-Item -ItemType Directory -Force $t | Out-Null; $ok=$true; foreach($e in $list){ $p=Join-Path $t $e[1]; try{ Invoke-WebRequest -Uri ($u+$e[0]) -UseBasicParsing -TimeoutSec 60 -OutFile $p; $g=(Get-FileHash -Algorithm SHA256 -Path $p).Hash.ToLower(); $s=(''+(Invoke-WebRequest -Uri ($u+$e[0]+'.sha256') -UseBasicParsing -TimeoutSec 20).Content).Trim().ToLower(); $m=(($g -eq $e[2]) -and ($s -eq $e[2])); '   '+$e[1]+'   '+(Get-Item $p).Length+' bytes   sha256 '+$g.Substring(0,12)+'...   '+$(if($m){ 'MATCH' }else{ 'DOES NOT MATCH (file '+$g.Substring(0,12)+' platform '+$(if($s.Length -ge 12){ $s.Substring(0,12) }else{ 'no hash' })+' expected '+$e[2].Substring(0,12)+')' }); if(-not $m){ $ok=$false } }catch{ '   '+$e[1]+'   NOT FETCHED: '+$_.Exception.Message; $ok=$false } }; if($ok){ foreach($e in $list){ Move-Item -Force (Join-Path $t $e[1]) (Join-Path $b $e[1]) }; Remove-Item -Recurse -Force $t; '   all five match: in place in '+$b } else { Remove-Item -Recurse -Force $t; '   NOT ALL MATCH: nothing was put in place; the old files stay as they were' }; $w='C:\SignalMeshTerminal\accept\accounts'; $root='c:\signalmeshterminal\'; $all=@(Get-Process terminal64 -ErrorAction SilentlyContinue); $mine=@($all | Where-Object { $_.Path -and $_.Path.ToLower().StartsWith($root) }); '-- 2 terminals running: '+$all.Count+'   from C:\SignalMeshTerminal: '+$mine.Count+' --'; $gone=$false; if(-not $ok){ '-- 3 the leftover folder was not looked at: nothing was deleted --' } elseif(-not (Test-Path $w)){ '-- 3 the leftover folder is not there: nothing to remove --'; $gone=$true } else { $f=@(Get-ChildItem $w -Recurse -File -Force -ErrorAction SilentlyContinue); if($mine.Count){ '-- 3 NOT REMOVED: a MetaTrader still runs from this tool''s folder. Nothing was deleted. --' } else { Remove-Item -Recurse -Force $w -ErrorAction SilentlyContinue; $gone=-not (Test-Path $w); '-- 3 files left by the old run: '+$f.Count+'   removed: '+$gone+' --' } }; if($ok -and $gone){ '-- 4 the test starts now: type the login, then the password with the RIGHT MOUSE BUTTON (not Ctrl+V), Enter. Do not click in the MetaTrader window that opens. --'; Set-Location $b; python tt_accept.py --server "ICMarketsEU-Demo" } else { '-- 4 the test was NOT started: paste this output --' }; "== W-TT8 done =="
```

### His W-TT8 paste (Windows box, 29 Dec 2026; the run 19:49:08 to 19:50:54 UTC) — THE END OF THE REPORT ONLY

```
    R1 environment: PASS            R2 own terminal: NOT KNOWN        R3 authentication: FAIL
    R4 R5 R6 R7: NOT RUN            R8 secrets: PASS
    initialize calls: 1; every one was for the terminal copy inside the work folder: yes
    the terminal copy after the run: removed (the supervisor's own wipe: only a folder with this bridge's marker)
order_send calls that reached the terminal: 0
finished 2026-12-29 19:50:54 UTC; report file: <work>\accept_report_20261229-194908.txt
== ACCEPT done: 2 PASS, 1 FAIL, 4 NOT RUN, 1 NOT KNOWN — REAL MT5 ==
== W-TT8 done ==
```

With it: "ok handsoff sir". Read back (2026-12-29 19:53 UTC). The paste starts at the SUMMARY, so what this run was made for is
**NOT SEEN: the body of R3 (did the terminal close by itself; MetaTrader's journal lines), the five MATCH lines, the
leftover's removal, and which login was typed.** That the report exists and the tool ran says the fetch and the
clean-up passed (the block starts the tool only then) — an inference, not a reading. What IS seen:
- **R3 FAIL again: the fifth refusal.** ONE `initialize`, 0 orders, R8 PASS.
- **`the terminal copy after the run: removed`.** The first run on a real Windows in which the tool removed its own
  copy: the wipe of 5.307 worked once on the real thing (5.306 said NOT REMOVED in every run).
The reason is on the Windows box, in `C:\SignalMeshTerminal\accept\accept_report_20261229-194908.txt`. Block W-TT9
reads it. He asked for the handoff, so W-TT9 is the next window's first Windows step (or this one's, on his paste).

## BLOCK W-TT9 — Windows, READ-ONLY (filed 2026-12-29 19:53 UTC; against his W-TT8 paste)

Prints steps R2 and R3 of the newest `accept_report_*.txt` in `C:\SignalMeshTerminal\accept`, word for word. It reads
one text file this tool wrote; it starts nothing, changes nothing, deletes nothing. The report holds no password (R8
PASS says so of this very report) and masks long numbers in the journal lines; the login 52901228 may appear.
**Correct output:** the file `accept_report_20261229-194908.txt` (or a newer one if he ran the test again), then
`R2 own terminal: ...` and `R3 authentication: FAIL - login ... was REFUSED ...` with, under R3, a line "the terminal
copy was asked to close ..." and "MetaTrader's own journal in the terminal copy ..." and its lines. **Read those
lines before proposing anything.** If R3 says the journal is NOT KNOWN or holds no such line, that is the answer too.
**What it hides:** everything outside R2 and R3 (R1, R8, the summary); characters outside plain ASCII become `-`.
Tried in PowerShell 7 on a stand-in at 19:53 UTC: a report in the tool's own layout, a report cut short (it prints
the last 60 lines and says so), a folder with no report. NOT tried in Windows PowerShell 5.1.

```
"== W-TT9: read steps R2 and R3 of the newest test report word for word (READ-ONLY: reads one text file of this tool's own; starts nothing, changes nothing) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $d='C:\SignalMeshTerminal\accept'; $r=@(Get-ChildItem $d -Filter 'accept_report_*.txt' -ErrorAction SilentlyContinue | Sort-Object Name | Select-Object -Last 1); if(-not $r.Count){ '-- NO REPORT FILE in '+$d+' --' } else { $l=@(Get-Content $r[0].FullName -Encoding UTF8); '-- '+$r[0].Name+'   '+$r[0].Length+' bytes   '+$l.Count+' lines   written '+$r[0].LastWriteTimeUtc.ToString('yyyy-MM-dd HH:mm:ss')+' UTC --'; $a=-1; $z=-1; for($i=0; $i -lt $l.Count; $i++){ if($a -lt 0 -and $l[$i] -match '^R2 '){ $a=$i }; if($a -ge 0 -and $z -lt 0 -and $l[$i] -match '^R4 '){ $z=$i } }; if($a -lt 0 -or $z -lt 0){ '-- R2 or R4 NOT FOUND in it: the last 60 lines instead --'; $part=@($l | Select-Object -Last 60) } else { $part=@($l[$a..($z-1)]) }; foreach($x in $part){ ((''+$x) -replace '[^\x20-\x7E]+','-') }; '-- shown: '+$part.Count+' of '+$l.Count+' lines (characters outside plain ASCII are shown as -) --' }; "== W-TT9 done =="
```

### His W-TT9 paste (Windows box, 29 Dec 2026 19:56:26 UTC) — THE REASON, IN METATRADER'S OWN WORDS

```
-- accept_report_20261229-194908.txt   4846 bytes   80 lines   written 2026-12-29 19:50:54 UTC --
R2 own terminal: NOT KNOWN - the terminal started, but the login was refused, so the terminal could not be read
    copied ... 581 files, 267.5 MB, 38.6 s; marker file present: yes
    initialize (path = our copy, portable): 1 attempt(s); the last returned FALSE in 9.4 s
R3 authentication: FAIL - login 52901228 was REFUSED: initialize failed: (-6, 'Terminal: Authorization failed')
    the terminal copy was asked to close before it was ended, so that it writes its journal: it did NOT close
      by itself (a dialog may have been open)
    MetaTrader's own journal ...: 13 new line(s) since the copy was made; the last 3 that mention ...:
        DG 0 20:49:55.857 Terminal Windows Server 2025 build 26100 on KVM, 4 x AMD EPYC ..., GMT+1
        RJ 2 20:49:57.635 Network '*****': authorization on ICMarketsEU-Demo failed (Service is not available)
        PO 2 20:50:01.214 Network '*****': authorization on ICMarketsEU-Demo failed (Service is not available)
```

With it: "merge for new window sir". Read back (2026-12-29 19:57 UTC).
- **The login typed was 52901228** (now SEEN), read-only, ONE `initialize`, FALSE in 9.4 s.
- **MetaTrader says why, twice: `authorization on ICMarketsEU-Demo failed (Service is not available)`.** The terminal
  copy knew the server by name, reached for it, and was answered "Service is not available" — at 20:49:57 and again
  at 20:50:01 of its own clock (GMT+1: 19:49:57 and 19:50:01 UTC).
- **What that rules out and what it does not.** It is not the wording of a refused password or of an unknown account;
  this window believes those read "Invalid account" (its own tests are written with that wording — a belief, NOT
  verified on this broker). So the five refusals were most likely never about what was typed. What "Service is not
  available" means on IC Markets' side is NOT KNOWN: the access points in the copy's `servers.dat` (the installer's,
  of April, 13K against 39K in an install that works), a first start that was never completed, or something the
  server decides. The first of the three lines is not about the login at all: the word "Server" in "Windows Server"
  matched the filter — a small fault of the tool, noted.
- **A dialog was open:** the terminal did NOT close when asked. A fresh copy opens with a window that waits for an
  answer (his first run: "mt5 terminal open and ask server"). The journal reached the file all the same.
- **Not shown:** the other 10 of the 13 new lines. They went with the copy. The tool shows only the lines that match.
**Proposed, NOT done, each needs his word (it touches the Terminal side):** (1) the tool prints ALL new journal
lines on a refusal, not only the matching ones (a code change, a version of its own); (2) the template gets the
server list of an install that works — `config\servers.dat` copied from the data folder of the Program Files install
(read from there, written only into `C:\SignalMeshTerminal\mt5_template`); this window believes that file holds
access points and no account, NOT verified; then ONE read-only run. One change, one run, the journal read each time.

## A NEW WINDOW — what it read before it wrote anything (written 2026-12-29 20:19 UTC)

He opened it with screenshots of another product's "Connect a broker" (IC Markets there is connected through cTrader:
its own words, "as your broker lists them on cTrader") and asked whether SignalMesh can do the same. Answered: that
route opens cTrader accounts only; all his accounts are MetaTrader 5 (his word), so the MetaTrader path is the one.
Told to him as well: Algo ON/OFF of the Trading Terminal does not switch v7 or v18, and the platform does not refuse
a hand order on a bot account today (only the test tool does). His words then: "I do not know so make what is better
professional and no error sir. thanks more than 6h try last window solve this problem." Read as his word for the
step below; NOT as "merge".

**What the record already held and nobody had put together (his W-TT3 and W-TT4 pastes):** the template is a copy
of `C:\Program Files\MetaTrader 5 IC Markets EU`, and that install is the terminal the v7 executor trades through
every day (W-TT4 says so of its settings). W-TT3: all four `terminal64.exe` are the same size; W-TT4: the template's
has the size of the source. So the test copy runs THE SAME PROGRAM as a terminal that logs in daily, on the same
box, to the same broker. What differs is the data beside it: the copy starts with the installer's `servers.dat`
(13K, of 14 April), the working terminal keeps its own under AppData (39K). An old build is therefore not the
suspect, and the server list is the first thing to change.
**"Service is not available":** this window believes it is MetaQuotes' GENERAL answer "the service cannot be given"
and that a wrong password reads "Invalid account" and an old program "old version" — from memory of MetaQuotes'
list of answers, NOT verified today (the one forum thread with these words could not be opened from here). It fits
a server list that leads to an access point which no longer serves this server. It proves nothing.
**Order chosen, and why:** the server list first (ONE Windows paste, no release), the tool's "print ALL journal
lines" after. The 10 lines not shown on 29 Dec matched none of authoriz / login / connect / server / failed /
invalid, so they hold no line about the connection; printing them needs a release (merge, U-block, fetch) and would
not have answered more. That change is still owed before the service is installed.

## BLOCK W-TT10 — Windows, WRITES ONE FILE IN THE TEMPLATE, KEEPS THE OLD ONE, STARTS THE READ-ONLY TEST (filed 2026-12-29 20:19 UTC)

One change, one run. (1) Looks, and REFUSES (writes nothing, starts nothing) unless: the template holds
`terminal64.exe`; exactly ONE data folder under AppData names the install in Program Files in its `origin.txt`;
that folder's `config\servers.dat` can be read, reads the same twice one second apart, and is 1 KB or more; no
MetaTrader runs from `C:\SignalMeshTerminal`; `tt_accept.py` in the bridge folder is the file of 5.307 by sha256.
(2) Keeps the template's own list as `C:\SignalMeshTerminal\kept\servers.dat.installer` (never overwritten once it
is there), then writes the bytes it read as `C:\SignalMeshTerminal\mt5_template\Config\servers.dat` and checks them
by sha256; when the write went wrong it puts the installer's list back. (3) Only then starts
`tt_accept.py --server "ICMarketsEU-Demo"` in the same window: READ-ONLY; login 52901228 by his word of
18:24 UTC (the same account as the last run, so that the server list is the only thing that changed); the password
at the hidden line. (4) Prints steps R2 and R3 of THIS run's report word for word, so that one paste carries the
reason whatever part of the window he copies.
**What it touches of another MetaTrader: it READS two files** (`origin.txt` and `config\servers.dat`) in the data
folder of the Program Files install, opened for reading with sharing left open so that the running terminal is not
disturbed. It writes nothing there, stops nothing, starts no terminal itself, installs nothing, deletes nothing.
**NOT verified: that `servers.dat` holds servers and access points and no account** (this window's belief; accounts
live in `accounts.dat`, which is never read and whose absence from the template the block prints). To undo: copy
`kept\servers.dat.installer` back over the template's `Config\servers.dat`.
**Correct output:** `data folders of the install in Program Files: 1`; the list that works near 39K and the
template's near 13K with different sha256; `from C:\SignalMeshTerminal: 0`; `tt_accept.py is the file of 5.307:
True`; `-- 2 the installer's list is kept: True ... the template now holds the list that works: True`; `an account
file in the template: False`; then the tool's own report and `-- 4 steps R2 and R3 ...`. **R3 PASS** = the first
real login (then R1 to R5 and R8 are the first real proof; R2 says `trade_allowed`). **R3 FAIL** = the server list
was not it: the journal lines under R3 are read before anything else is proposed; no second run.
**What it hides:** the data folder's name; every file's content (sizes, times and the first 12 characters of a
sha256 only); the report outside R2 and R3 in part 4 (the tool prints the whole report above it); characters
outside plain ASCII in part 4 become `-`.
Tried in PowerShell 7.4.6 on a stand-in, 19 cases: the good run; a second run (nothing written, test started); no
data folder and two data folders of that install (refused); `origin.txt` as plain text instead of UTF-16; no
`servers.dat` there; one under 1 KB; a terminal of ours running (refused) and three other terminals running (not
refused); a changed `tt_accept.py` and none (refused); no template; a template list that cannot be written (the
test is NOT started, the installer's list stays); a `kept` folder that cannot be made (nothing written); a kept
file that is already there (not overwritten); a template without a list; a leftover copy; a test that writes no
report, and one beside an old report (part 4 says NO REPORT FILE of this run). In every refusal no file changed
(sha256 of the whole tree before and after). NOT tried: Windows PowerShell 5.1, a real MetaTrader, a `servers.dat`
that a running terminal holds open, and the real `python`.

```
"== W-TT10: the template MetaTrader gets the server list of the MetaTrader that works on this box, then the READ-ONLY test starts in this window (READS servers.dat in the data folder of the install in Program Files; WRITES that one file into C:\SignalMeshTerminal\mt5_template\Config and keeps the installer's own in C:\SignalMeshTerminal\kept; deletes nothing, stops nothing; the test asks for the login and the password here) =="; $t0=(Get-Date).ToUniversalTime(); $t0.ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $src='C:\Program Files\MetaTrader 5 IC Markets EU'; $t='C:\SignalMeshTerminal\mt5_template'; $b='C:\SignalMeshTerminal\bridge'; $k='C:\SignalMeshTerminal\kept'; $d='C:\SignalMeshTerminal\accept'; $root='c:\signalmeshterminal\'; $want='6d5520ed4558f75f2e3897b7ad4123bfd103a4c813f207be35f3fb5da056f310'; $ad=Join-Path (Join-Path $env:APPDATA 'MetaQuotes') 'Terminal'; function RB($p){ $fs=[IO.File]::Open($p,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::ReadWrite); try{ $ms=New-Object IO.MemoryStream; $fs.CopyTo($ms); ,$ms.ToArray() } finally { $fs.Close() } }; function HB($y){ $h=[Security.Cryptography.SHA256]::Create(); ([BitConverter]::ToString($h.ComputeHash($y))).Replace('-','').ToLower() }; function HF($p){ try{ HB (RB $p) }catch{ 'NOT-READABLE' } }; function LN($p){ $i=Get-Item $p; ''+$i.Length+' bytes   changed '+$i.LastWriteTimeUtc.ToString('yyyy-MM-dd HH:mm')+' UTC   sha256 '+(HF $p).Substring(0,12)+'...' }; '-- 1 what must be true before anything is written --'; $bad=@(); $tc=Join-Path $t 'Config'; $td=Join-Path $tc 'servers.dat'; $kp=Join-Path $k 'servers.dat.installer'; if(-not (Test-Path (Join-Path $t 'terminal64.exe'))){ $bad+='the template is not there (no terminal64.exe in '+$t+')' }; function OT($p){ try{ $y=RB $p; $(if($y.Length -ge 2 -and (($y[0] -eq 255 -and $y[1] -eq 254) -or $y[1] -eq 0)){ [Text.Encoding]::Unicode.GetString($y) }else{ [Text.Encoding]::Default.GetString($y) }) }catch{ '' } }; $own=@(); foreach($f in @(Get-ChildItem $ad -Directory -Force -ErrorAction SilentlyContinue)){ $o=Join-Path $f.FullName 'origin.txt'; if((Test-Path $o) -and (((OT $o) -replace '[^\x20-\x7E]','').Trim().ToLower() -eq $src.ToLower())){ $own+=$f.FullName } }; '   data folders of the install in Program Files: '+$own.Count+' (must be 1)'; $sb=$null; $sd=$null; if($own.Count -ne 1){ $bad+='the data folder of the install in Program Files was not found exactly once' } else { $sd=Join-Path (Join-Path $own[0] 'config') 'servers.dat'; if(-not (Test-Path $sd)){ $bad+='that data folder holds no servers.dat' } else { try{ $sb=RB $sd; Start-Sleep -Seconds 1; if((HB $sb) -ne (HB (RB $sd))){ $sb=$null; $bad+='its servers.dat changed while it was read: run the block again' } elseif($sb.Length -lt 1024){ $sb=$null; $bad+='its servers.dat is under 1 KB' } }catch{ $sb=$null; $bad+='its servers.dat could not be read: '+$_.Exception.Message } } }; if($sb){ '   the server list that works: '+(LN $sd) }; if(Test-Path $td){ '   the template''s server list now: '+(LN $td) } else { '   the template has no servers.dat now' }; $all=@(Get-Process terminal64 -ErrorAction SilentlyContinue); $mine=@($all | Where-Object { $_.Path -and $_.Path.ToLower().StartsWith($root) }); '   terminals running: '+$all.Count+'   from C:\SignalMeshTerminal: '+$mine.Count+' (must be 0)'; if($mine.Count){ $bad+='a MetaTrader runs from C:\SignalMeshTerminal' }; $ht=$(if(Test-Path (Join-Path $b 'tt_accept.py')){ HF (Join-Path $b 'tt_accept.py') }else{ 'NOT-THERE' }); '   tt_accept.py is the file of 5.307: '+($ht -eq $want); if($ht -ne $want){ $bad+='tt_accept.py in '+$b+' is not the file of 5.307 ('+$ht.Substring(0,9)+')' }; '   a terminal copy left by an earlier test: '+(Test-Path (Join-Path $d 'accounts'))+' (the tool removes its own)'; $done=$false; if($bad.Count){ foreach($x in $bad){ '   REFUSED: '+$x }; '-- 2 NOTHING WAS WRITTEN --' } else { $hs=HB $sb; if((Test-Path $td) -and ((HF $td) -eq $hs)){ $done=$true; '-- 2 the template already holds that server list: nothing was written --' } else { New-Item -ItemType Directory -Force $k -ErrorAction SilentlyContinue | Out-Null; if((Test-Path $td) -and -not (Test-Path $kp)){ try{ [IO.File]::WriteAllBytes($kp,(RB $td)) }catch{ '   keeping the installer''s list failed: '+$_.Exception.Message } }; if((Test-Path $td) -and ((-not (Test-Path $kp)) -or ((HF $kp) -eq 'NOT-READABLE'))){ '-- 2 NOT WRITTEN: the installer''s own list could not be kept first --' } else { try{ [IO.File]::WriteAllBytes($td,$sb) }catch{ '   the write failed: '+$_.Exception.Message }; $done=((Test-Path $td) -and ((HF $td) -eq $hs)); if((-not $done) -and (Test-Path $kp) -and ((-not (Test-Path $td)) -or ((HF $td) -ne (HF $kp)))){ try{ [IO.File]::WriteAllBytes($td,(RB $kp)); '   the installer''s list was put back' }catch{ '   the installer''s list could NOT be put back: '+$_.Exception.Message } }; '-- 2 the installer''s list is kept: '+(Test-Path $kp)+' ('+$kp+')   the template now holds the list that works: '+$done+' --' } } }; if(Test-Path $td){ '   the template''s server list after step 2: '+(LN $td) }; '   an account file in the template: '+(Test-Path (Join-Path $tc 'accounts.dat'))+' (must be False)'; if($done){ '-- 3 the test starts now: type the login 52901228, then the password with the RIGHT MOUSE BUTTON (not Ctrl+V), Enter. Do not click in the MetaTrader window that opens. --'; Set-Location $b; python tt_accept.py --server "ICMarketsEU-Demo"; $r=@(Get-ChildItem $d -Filter 'accept_report_*.txt' -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTimeUtc -ge $t0 } | Sort-Object Name | Select-Object -Last 1); if(-not $r.Count){ '-- 4 NO REPORT FILE was written by this run in '+$d+' --' } else { $l=@(Get-Content $r[0].FullName -Encoding UTF8); '-- 4 steps R2 and R3 of this run''s report, word for word: '+$r[0].Name+'   '+$l.Count+' lines --'; $a=-1; $z=-1; for($i=0; $i -lt $l.Count; $i++){ if($a -lt 0 -and $l[$i] -match '^R2 '){ $a=$i }; if($a -ge 0 -and $z -lt 0 -and $l[$i] -match '^R4 '){ $z=$i } }; if($a -lt 0 -or $z -lt 0){ '   R2 or R4 NOT FOUND in it: the last 60 lines instead'; $part=@($l | Select-Object -Last 60) } else { $part=@($l[$a..($z-1)]) }; foreach($x in $part){ ((''+$x) -replace '[^\x20-\x7E]+','-') }; '   shown: '+$part.Count+' of '+$l.Count+' lines (characters outside plain ASCII are shown as -)' } } else { '-- 3 the test was NOT started: paste this output --' }; "== W-TT10 done =="
```

### His W-TT10 paste (Windows box, 29 Dec 2026 20:31:27 UTC; the run 20:32:11 to 20:33:13 UTC) — WORD FOR WORD

```
== W-TT10: the template MetaTrader gets the server list of the MetaTrader that works on this box, then the READ-ONLY test starts in this window (READS servers.dat in the data folder of the install in Program Files; WRITES that one file into C:\SignalMeshTerminal\mt5_template\Config and keeps the installer's own in C:\SignalMeshTerminal\kept; deletes nothing, stops nothing; the test asks for the login and the password here) ==
2026-12-29 20:31:27 UTC (this box)
-- 1 what must be true before anything is written --
   data folders of the install in Program Files: 1 (must be 1)
   the server list that works: 39164 bytes   changed 2026-12-29 14:49 UTC   sha256 f048e4203402...
   the template's server list now: 12424 bytes   changed 2026-04-14 12:42 UTC   sha256 6df4d1ebddfc...
   terminals running: 4   from C:\SignalMeshTerminal: 0 (must be 0)
   tt_accept.py is the file of 5.307: True
   a terminal copy left by an earlier test: True (the tool removes its own)
-- 2 the installer's list is kept: True (C:\SignalMeshTerminal\kept\servers.dat.installer)   the template now holds the list that works: True --
   the template's server list after step 2: 39164 bytes   changed 2026-12-29 20:31 UTC   sha256 f048e4203402...
   an account file in the template: False (must be False)
-- 3 the test starts now: type the login 52901228, then the password with the RIGHT MOUSE BUTTON (not Ctrl+V), Enter. Do not click in the MetaTrader window that opens. --
MT5 login (the account number): 52901228
MT5 password (it is not shown and not stored):
== ACCEPT start 2026-12-29 20:32:11 UTC — REAL MT5 ==

R1 environment ...

R2 own terminal ...
   copying the template (this can take a minute) ...
   starting the terminal copy and logging in (up to 60 s) ...

R8 secrets ...
SignalMesh Trading Terminal bridge 1.0.0 - acceptance run (tt_accept.py)
This run: READ ONLY: no order may be sent. Login 52901228. Lifecycle symbol ETHUSD.
Everything below was observed in this run, on this machine, beside a real MetaTrader 5 terminal that this tool
  started from its own copy.
PASS = seen and correct. FAIL = seen and wrong. NOT RUN = not tried, with the reason. NOT KNOWN = tried, and
  it could not be told. NOT RUN and NOT KNOWN are answers; they are never a PASS.
Order of work: R1 R2 R3 R4 R6 R7 R5 R8. Times are UTC from this PC's clock, unless a line says 'server clock'.

R1 environment: PASS — Python 3.11.9, Windows, MetaTrader5 package 5.0.5735, mode REAL MT5
    at 2026-12-29 20:32:11 UTC
    Python 3.11.9 (64bit) on Windows 10
    MetaTrader5 package: 5.0.5735
    cryptography package: present
    bridge code: tt_bridge_core 1.0.0; the Worker's max_lot in this run: 0.1
    MODE: REAL MT5

R2 own terminal: FAIL — the Worker is not connected: status error: the terminal did not answer as this login
  (next try in 30 s)
    at 2026-12-29 20:32:11 UTC
    template: found (terminal64.exe is there); terminals running from it now: 0
    copied by the supervisor's own code to <work>\accounts\1: 581 files, 267.5 MB, 4.4 s; marker file present:
      yes
    path guard (ensure_inside): passed for <work>\accounts\1\terminal64.exe
    initialize (path = our copy, portable): 1 attempt(s); the last returned TRUE in 12.4 s

R3 authentication: NOT RUN — the terminal is not connected
    at 2026-12-29 20:32:29 UTC

R4 market data: NOT RUN — the Worker never connected to this run's own terminal, so this step could not start

R5 disconnect and automatic reconnection: NOT RUN — the Worker never connected to this run's own terminal, so
  this step could not start

R6 DEMO order lifecycle: NOT RUN — the Worker never connected to this run's own terminal, so this step could
  not start

R7 live account, monitoring only: NOT RUN — the Worker never connected to this run's own terminal, so this
  step could not start

R8 secrets: PASS — password hits: 0 (in 20 files under <work> and in the text of this report)
    at 2026-12-29 20:32:31 UTC
    files this tool and the Worker wrote under <work> (journal, worker log, reports, also of earlier runs): 20
      searched, 0 not readable; files holding the password: 0
    for information, not part of the verdict - MetaTrader's own files in the terminal copy: 1068 searched, 2
      skipped (over 32 MB or in use); files holding the password as plain text: 0
        searched as UTF-8 and as UTF-16 text. The password was typed at the keyboard; it was never an
          argument, a variable of the environment or a file.
    the text of this report: the password appears 0 times; before the last filter it appeared 0 times (both
      must be 0)

SUMMARY
    R1 environment: PASS
    R2 own terminal: FAIL
    R3 authentication: NOT RUN
    R4 market data: NOT RUN
    R5 disconnect and automatic reconnection: NOT RUN
    R6 DEMO order lifecycle: NOT RUN
    R7 live account, monitoring only: NOT RUN
    R8 secrets: PASS
    initialize calls: 1; every one was for the terminal copy inside the work folder: yes
    the terminal copy after the run: removed (the supervisor's own wipe: only a folder with this bridge's
      marker)
    order_check calls stopped by this tool's wall: 0
    order_send calls stopped by this tool's wall: 0
order_send calls that reached the terminal: 0
finished 2026-12-29 20:33:13 UTC; report file: <work>\accept_report_20261229-203211.txt
== ACCEPT done: 2 PASS, 1 FAIL, 5 NOT RUN, 0 NOT KNOWN — REAL MT5 ==

report file: C:\SignalMeshTerminal\accept\accept_report_20261229-203211.txt
-- 4 steps R2 and R3 of this run's report, word for word: accept_report_20261229-203211.txt   68 lines --
R2 own terminal: FAIL - the Worker is not connected: status error: the terminal did not answer as this login
  (next try in 30 s)
    at 2026-12-29 20:32:11 UTC
    template: found (terminal64.exe is there); terminals running from it now: 0
    copied by the supervisor's own code to <work>\accounts\1: 581 files, 267.5 MB, 4.4 s; marker file present:
      yes
    path guard (ensure_inside): passed for <work>\accounts\1\terminal64.exe
    initialize (path = our copy, portable): 1 attempt(s); the last returned TRUE in 12.4 s

R3 authentication: NOT RUN - the terminal is not connected
    at 2026-12-29 20:32:29 UTC

   shown: 12 of 68 lines (characters outside plain ASCII are shown as -)
== W-TT10 done ==
```

Read back (2026-12-29 20:43 UTC).
- **SEEN — the block did what it said.** One data folder; the list that works 39164 bytes (`f048e4203402`), the
  template's 12424 (`6df4d1ebddfc`); 4 terminals running, 0 from our folder; the installer's list is kept in
  `C:\SignalMeshTerminal\kept\servers.dat.installer`; the template holds the 39164-byte list. Undo: copy the kept file back.
- **SEEN — `initialize` returned TRUE, in 12.4 s. The first time.** Five earlier runs: FALSE, `-6`. ONE thing was
  changed between the run of 19:49 and this one (the server list), and the answer changed. That the old list was the
  cause of "Service is not available" is the reading that fits; a broker fault that ended by itself in those 43
  minutes is not excluded.
- **NOT SEEN — a login.** R3 is NOT RUN. The run stopped in the Worker, on the line after `initialize`: "the
  terminal did not answer as this login". That sentence is written for TWO cases — `account_info()` gave nothing, or
  it gave another login — and the report does not say which. MetaTrader's journal was read only after a REFUSED
  login, so it was not read, and it went with the copy. **Which of the two it was: NOT KNOWN, and nothing on the box
  can tell now.** R2 20:32:11 + copy 4.4 s + start 12.4 s = 20:32:28; R3 is stamped 20:32:29: the account was read
  once, within a second of the start.
- R1 PASS, R8 PASS (password in 0 files), 0 `order_check`, 0 `order_send`, the copy removed by the tool's own wipe.
- **Both faults are the tool's, and 5.308 is the answer (a draft; CHANGELOG):** it reads the account for up to 15 s,
  says which of the two cases it was, and puts ALL of MetaTrader's journal lines of the run into R2. Next: his
  "merge", S0, an update block for the Linux box, then a Windows block that fetches the two changed files by hash
  and runs the read-only test once more. Nothing of that is handed before its own witness.

### His S0 paste (Linux box, 29 Dec 2026 20:58:22 UTC) — with it NO word of his own: "merge" was NOT written

```
== S0: the live state a new window starts from (READ-ONLY) ==
box clock 2026-12-29 20:58:22 UTC
branch claude/quirky-davinci-8wvfxd  head 01bce24
app 5.307  sweeper 5.307
-- 1 the containers --
app  Up About an hour (healthy)
cryptohunter  Up 2 days
db  Up 13 days (healthy)
redis  Up 13 days
stockhunter  Up 2 days
sweeper  Up About an hour
-- 2 the platform's watchers that are not GREEN --
shared_signal_ids · AMBER · 12-29 20:57 UTC · last 7 days: 3 sender id(s) named more than one signal, each kept as its own row (identity-v1: one signal = arm + id + symbol) · e.g. PB-BUY-20261227133000, PB-SELL-20261228194500, SS-SELL-20261228103
mt5_outside_witness · RED · 12-29 20:57 UTC · DIFFERENCES FOUND — MT5 52834417: DIFFERENCES FOUND — DIFFERENCES FOUND: 3 of 310 series differ · 310 series (307 MATCH, 3 DIFFERENCES, 0 NOT COMPARED), 265088 bars compared, 265078 identical, MISSING
watcher rows: 20   GREEN 18   newest run 12-29 20:57 UTC
-- 3 the newest three comparisons of MT5 against the platform --
received (UTC) | login | series | differ | compared | missing | extra | different | shifted | clock
12-29 02:20 | 52834417 | 310 | 3 | 265088 | 0 | 0 | 10 | 0 | AGREE
12-28 02:22 | 52834417 | 310 | 2 | 265015 | 0 | 0 | 9 | 0 | AGREE
12-27 02:20 | 52834417 | 310 | 1 | 265052 | 0 | 0 | 8 | 0 | AGREE
-- 4 the nightly backup and its off-server receipt --
last backup: file brotherbot-20261228-2222.dump  bytes 1408751296  ok True  finished 2026-12-28T22:43:08Z  reason
off-server receipt: file brotherbot-20261228-2222.dump  host VMI3230873  at 2026-12-28T23:19:22Z
  the receipt names the last backup: True   same sha256: True
-- 5 the last 24 hours --
Traceback lines: app 0  sweeper 0
disk: 108G free of 193G, 45% used
== S0 done ==
```

Read back (2026-12-29 20:59 UTC). Branch `claude/quirky-davinci-8wvfxd`, head `01bce24`, app and sweeper both 5.307, six containers
Up, Traceback 0 and 0 in 24 hours, disk 45%. The two rows that are not GREEN are the two standing ones:
`shared_signal_ids` AMBER and `mt5_outside_witness` RED (3 of 310 series; 1, 2, 3 on three nights — still open, not
looked at by this window, not touched by 5.308). **The nightly dump of 28 Dec has its off-server receipt: the same
file name and the same sha256** (on 22 Dec this was NOT KNOWN). Nothing in this paste stops the update. The paste
came without the word "merge": pull request 236 is NOT merged, and block U19 below is NOT handed until it is.

## BLOCK U19 — WRITES (filed 2026-12-29 20:59 UTC; for 5.308, against his S0 paste of 20:58 UTC)

Linux box `vmi3221804`. Updates the box to 5.308: pulls, builds `app` and `sweeper`, starts both, waits four minutes,
then reads. 5.308 changes two files that only the Windows box runs (`tt_accept.py`, `tt_bridge_core.py`) and
documents: no page, table, switch or setting changes, and the platform's own behaviour is the same. The restart is
needed because the platform serves those two files, with their hashes, from its image. It does NOT touch
cryptohunter, stockhunter, the database, the Windows box or any MetaTrader. It stops before anything is built when
the branch is not `claude/quirky-davinci-8wvfxd`, when the running version is neither 5.307 nor 5.308, or when the
pull does not bring 5.308 (so: run before the merge, it changes nothing). Part 2 is read-only, as in U18. It is
U18's line with the two version numbers moved; nothing else differs.
Tried on a stand-in at 20:59 UTC (fake docker / git / sleep / df; part 2 for real against this tree on a sqlite
file, with the real app answering on port 8000): the good path, a wrong branch, a box on 5.306, a pull that did not
bring 5.308, a pull that fails, a build that fails — in the five wrong cases nothing was started — and a second run
on a box already on 5.308. NOT tried: Postgres for part 2, a real build, a real restart. What it hides: `cut -c1-330`
shortens a long line; `tail -n 22` would show only the end of a Python error; Traceback is a count of six minutes.
**Correct output:** `app 5.308  sweeper 5.308`; both containers Up; tables 9 of 9; both switches OFF; rows 0 0 0; the
four pages 302 or 303; the files line reads `tt-accept.py 0a46610acb13` and `tt-bridge-core.py efeeccae2987` (the
other three as in U18: `fcd0d561ad3c`, `c4cf301ff761`, `0c33071a62c6`); Traceback 0 and 0; the last line
`== U19 done ==`.

```bash
cd /srv/brotherbot && echo "== U19: update the box to 5.308 (RESTARTS app and sweeper; cryptohunter and stockhunter are not touched; the Trading Terminal stays OFF) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.307" ] || [ "$v" = "5.308" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.308"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --" ; docker compose exec -T app python -c $'import urllib.request, urllib.error\nfrom sqlalchemy import func, inspect\nfrom app.database import SessionLocal, engine\nfrom app.models.tt import TTAccount, TTBridge, TTCommand\nfrom app.services.tt import core\nnames = sorted(t for t in inspect(engine).get_table_names() if t.startswith("tt_"))\nprint("  tables:", len(names), "of 9 |", " ".join(names))\ndb = SessionLocal()\ntry:\n    f = core.flags(db)\n    print("  switches: trading_terminal", "ON" if f["module"] else "OFF", "| trading_terminal_execution", "ON" if f["execution"] else "OFF", "| both OFF is correct after this update")\n    print("  rows: execution services", db.query(func.count(TTBridge.id)).scalar(), "| accounts", db.query(func.count(TTAccount.id)).scalar(), "| commands", db.query(func.count(TTCommand.id)).scalar(), "| 0 0 0 before the first use")\nfinally:\n    db.close()\nclass N(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\no = urllib.request.build_opener(N)\nout = []\nfor p in ("/trading-terminal", "/trading-terminal/accounts", "/trading-terminal/strategies", "/trading-terminal/state.json"):\n    try:\n        c = o.open("http://127.0.0.1:8000" + p, timeout=15).status\n    except urllib.error.HTTPError as e:\n        c = e.code\n    except Exception as e:\n        c = type(e).__name__\n    out.append(p + " " + str(c))\nprint("  without a login (302 or 303 = sent to the login page; 404 = the route is not there):", " | ".join(out))\ndl = []\nfor n in ("tt-accept.py", "tt-bridge.py", "tt-bridge-core.py", "tt-fake-mt5.py", "tt-requirements.txt"):\n    try:\n        h = o.open("http://127.0.0.1:8000/downloads/" + n + ".sha256", timeout=15).read().decode().strip()\n    except Exception as e:\n        h = type(e).__name__\n    dl.append(n + " " + (h[:12] if len(h) == 64 else "NOT SERVED (" + h[:20] + ")"))\nprint("  files for the Windows box, each with its hash:", " | ".join(dl))\nimport fastapi, starlette\nprint("  web framework in this build: fastapi", fastapi.__version__, "starlette", starlette.__version__)' < /dev/null 2>&1 | cut -c1-330 | tail -n 22 ; echo "Traceback lines since the restart: app $(docker compose logs --since 6m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 6m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== U19 done ==" ; }
```

### His words of 29 Dec 2026, after the S0 read-back: "So all done?", then "merge and give update box command then all work done"

"merge" was written: pull request 236 was merged at 21:10 UTC (merge commit `c893296`; the merged tree is the tested
one, byte for byte) and block U19 was handed at 21:11 UTC, against his S0 paste of 20:58 UTC. He was told twice that
it is NOT all done after the update: the Windows read-only test comes next. Also told: GitHub's own check did not
run on this or the earlier merges ("recent account payments have failed or your spending limit needs to be
increased"), so the only test proof is the suite run in the build container.

### His U19 paste (Linux box, 29 Dec 2026; pasted from the line after the wait, so the block's own clock line is NOT SEEN: between 21:11 and 21:25 UTC)

With it: "this will real test for signalmash work sir."

```
app 5.308  sweeper 5.308  head c893296
-- 1 the containers --
app  Up 4 minutes (healthy)
cryptohunter  Up 2 days
db  Up 13 days (healthy)
redis  Up 13 days
stockhunter  Up 2 days
sweeper  Up 4 minutes
-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --
  tables: 9 of 9 | tt_accounts tt_bars tt_bridges tt_commands tt_deals tt_events tt_hist_orders tt_state tt_strategies
  switches: trading_terminal OFF | trading_terminal_execution OFF | both OFF is correct after this update
  rows: execution services 0 | accounts 0 | commands 0 | 0 0 0 before the first use
  without a login (302 or 303 = sent to the login page; 404 = the route is not there): /trading-terminal 302 | /trading-terminal/accounts 302 | /trading-terminal/strategies 302 | /trading-terminal/state.json 302
  files for the Windows box, each with its hash: tt-accept.py 0a46610acb13 | tt-bridge.py fcd0d561ad3c | tt-bridge-core.py efeeccae2987 | tt-fake-mt5.py c4cf301ff761 | tt-requirements.txt 0c33071a62c6
  web framework in this build: fastapi 0.170.3 starlette 1.11.2
Traceback lines since the restart: app 0  sweeper 0
disk: 108G free of 193G, 45% used
== U19 done ==
```

Read back (2026-12-29 21:28 UTC). **5.308 runs on the Linux box**, head `c893296` (the merge commit), app and sweeper on the same
version, both switches OFF, nothing in the three tables, the four pages behind the login, and the five hashes are
exactly the ones of this repository: the two new ones (`0a46610acb13`, `efeeccae2987`) and the three unchanged.
Traceback 0 and 0 in six minutes. NOT SEEN: the lines before the wait (the version before, the pull, the build);
not needed for the result. fastapi 0.170.3 / starlette 1.11.2 as in U18 (the pin is still his decision).
His question: yes — the next block is the real test of the one thing that has never passed, a login to a real
MetaTrader by SignalMesh's own tool. It is read-only: it proves reading, not trading.

## BLOCK W-TT11 — Windows, WRITES FIVE FILES, STARTS THE READ-ONLY TEST (filed 2026-12-29 21:28 UTC; against his U19 paste)

One paste. (1) Fetches the five files of 5.308 into the side folder `_incoming` and puts them into
`C:\SignalMeshTerminal\bridge` only when ALL five match three ways (the file, the hash the platform serves, the hash
written here — the ones of his U19 paste). (2) Looks, and refuses the test when one is wrong: the template is there;
its `servers.dat` is still the list block W-TT10 put there (39164 bytes, sha256 beginning `f048e4203402`); the
template holds no account file; no MetaTrader runs from `C:\SignalMeshTerminal`. (3) Starts
`tt_accept.py --server "ICMarketsEU-Demo"` in the same window: READ-ONLY, no order flag; login 52901228 by his
word; the password at the hidden line with the right mouse button or by typing. (4) Prints steps R2 and R3 of the
report file of THIS run, word for word. It stops nothing, installs nothing, removes nothing but its own side folder,
and touches no MetaTrader but the copy the test makes for itself. It is W-TT8's fetch and W-TT10's steps 3 and 4,
with the new hashes; a leftover copy is left to the tool (it removes its own since 5.307).
**Correct output:** five `MATCH`; `all five match: in place`; step 2 with `True`, `False`, `0`; then the tool's own
report. **Either** R2 PASS with a line `the account answered as this login at read N` and R3 PASS (the login
accepted, the broker says DEMO) — then R1 to R5 and R8 are the first real proof — **or** R2 FAIL with WHICH case it
was (`account_info gave no answer in N reads over S s (last_error …)`, `no account is logged in`, or `another
account`) and under it MetaTrader's own journal lines of the run. Both are answers; the second is not a blind stop
any more. At the end `the terminal copy after the run: removed`.
Tried in PowerShell 7 on a stand-in at 21:26 UTC (the real app of 5.308 serving the files; a stand-in `python` that
writes a report in the 5.308 wording), fourteen situations: the good path; a second run; a leftover copy; a stale
`_incoming`; other terminals running but none of ours; one wrong hash; a platform that does not answer; a terminal of
ours running; the installer's old server list back in the template; no server list; an account file in the
template; no template; no report written; only an old report there. In the two fetch failures nothing was put in
place; in every refusal the test was not started; nothing was removed but `_incoming`.
NOT tried: Windows PowerShell 5.1, a real MetaTrader, and everything 5.308 does on Windows.
**What it hides:** when the five files match they ARE put in place even if step 2 then refuses the test; the server
list is compared by the first 12 characters of its hash (all his paste gave); step 4 shows characters outside plain
ASCII as `-` and only R2 and R3 (the tool's own output above it is whole).

```
"== W-TT11: fetch the Trading Terminal files of 5.308, check every hash, then start the READ-ONLY test in this window (WRITES five files in C:\SignalMeshTerminal\bridge; removes only its own side folder _incoming; stops nothing; touches no MetaTrader but the copy the test makes for itself; the test asks for the login and the password here) =="; $t0=(Get-Date).ToUniversalTime(); $t0.ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $b='C:\SignalMeshTerminal\bridge'; $tp='C:\SignalMeshTerminal\mt5_template'; $d='C:\SignalMeshTerminal\accept'; $root='c:\signalmeshterminal\'; $u='https://app.signalmesh.dev/downloads/'; $want='f048e4203402'; $list=@(@('tt-accept.py','tt_accept.py','0a46610acb13d86fa8816e59aecfd7047314ec923c089900272467ffd222587a'),@('tt-bridge.py','tt_bridge.py','fcd0d561ad3c8262cc11d0e7535591aa3a51b7aff7e9a876013085e70f44e029'),@('tt-bridge-core.py','tt_bridge_core.py','efeeccae29874858d27e9dcd79cb8251cf35dea58752ecaac729622f524f83b3'),@('tt-fake-mt5.py','fake_mt5.py','c4cf301ff761e8fc6001a66428ea6820ac40bbd133b653fe4dd3aaec754d1a17'),@('tt-requirements.txt','requirements.txt','0c33071a62c6802ad249bbeceb605002c49965119650b33d4bb4cc31897516ba')); function RB($p){ $fs=[IO.File]::Open($p,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::ReadWrite); try{ $ms=New-Object IO.MemoryStream; $fs.CopyTo($ms); ,$ms.ToArray() } finally { $fs.Close() } }; function HB($y){ $h=[Security.Cryptography.SHA256]::Create(); ([BitConverter]::ToString($h.ComputeHash($y))).Replace('-','').ToLower() }; function HF($p){ try{ HB (RB $p) }catch{ 'NOT-READABLE' } }; function LN($p){ $i=Get-Item $p; ''+$i.Length+' bytes   changed '+$i.LastWriteTimeUtc.ToString('yyyy-MM-dd HH:mm')+' UTC   sha256 '+(HF $p).Substring(0,12)+'...' }; try{ [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12 }catch{}; '-- 1 the five files: fetched beside the folder first, put in place only when ALL five match --'; $t=Join-Path $b '_incoming'; if(Test-Path $t){ Remove-Item -Recurse -Force $t }; New-Item -ItemType Directory -Force $t | Out-Null; $ok=$true; foreach($e in $list){ $p=Join-Path $t $e[1]; try{ Invoke-WebRequest -Uri ($u+$e[0]) -UseBasicParsing -TimeoutSec 60 -OutFile $p; $g=(Get-FileHash -Algorithm SHA256 -Path $p).Hash.ToLower(); $s=(''+(Invoke-WebRequest -Uri ($u+$e[0]+'.sha256') -UseBasicParsing -TimeoutSec 20).Content).Trim().ToLower(); $m=(($g -eq $e[2]) -and ($s -eq $e[2])); '   '+$e[1]+'   '+(Get-Item $p).Length+' bytes   sha256 '+$g.Substring(0,12)+'...   '+$(if($m){ 'MATCH' }else{ 'DOES NOT MATCH (file '+$g.Substring(0,12)+' platform '+$(if($s.Length -ge 12){ $s.Substring(0,12) }else{ 'no hash' })+' expected '+$e[2].Substring(0,12)+')' }); if(-not $m){ $ok=$false } }catch{ '   '+$e[1]+'   NOT FETCHED: '+$_.Exception.Message; $ok=$false } }; if($ok){ foreach($e in $list){ Move-Item -Force (Join-Path $t $e[1]) (Join-Path $b $e[1]) }; Remove-Item -Recurse -Force $t; '   all five match: in place in '+$b } else { Remove-Item -Recurse -Force $t; '   NOT ALL MATCH: nothing was put in place; the old files stay as they were' }; '-- 2 what must be true before the test starts --'; $bad=@(); if(-not $ok){ $bad+='the five files are not all in place' }; if(-not (Test-Path (Join-Path $tp 'terminal64.exe'))){ $bad+='the template is not there (no terminal64.exe in '+$tp+')' }; $tc=Join-Path $tp 'Config'; $td=Join-Path $tc 'servers.dat'; $hl=$(if(Test-Path $td){ HF $td }else{ 'NOT-THERE' }); $lg=$hl.StartsWith($want); '   the template''s server list: '+$(if(Test-Path $td){ LN $td }else{ 'NOT THERE' })+'   it is the list block W-TT10 put there: '+$lg; if(-not $lg){ $bad+='the template''s server list is not the one block W-TT10 put there ('+$want+')' }; $ac=Test-Path (Join-Path $tc 'accounts.dat'); '   an account file in the template: '+$ac+' (must be False)'; if($ac){ $bad+='the template holds an account file' }; $all=@(Get-Process terminal64 -ErrorAction SilentlyContinue); $mine=@($all | Where-Object { $_.Path -and $_.Path.ToLower().StartsWith($root) }); '   terminals running: '+$all.Count+'   from C:\SignalMeshTerminal: '+$mine.Count+' (must be 0)'; if($mine.Count){ $bad+='a MetaTrader runs from C:\SignalMeshTerminal' }; '   a terminal copy left by an earlier test: '+(Test-Path (Join-Path $d 'accounts'))+' (the tool removes its own)'; if($bad.Count){ foreach($x in $bad){ '   REFUSED: '+$x }; '-- 3 the test was NOT started: paste this output --' } else { '-- 3 the test starts now: type the login 52901228, then the password with the RIGHT MOUSE BUTTON (not Ctrl+V), Enter. Do not click in the MetaTrader window that opens. --'; Set-Location $b; python tt_accept.py --server "ICMarketsEU-Demo"; $r=@(Get-ChildItem $d -Filter 'accept_report_*.txt' -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTimeUtc -ge $t0 } | Sort-Object Name | Select-Object -Last 1); if(-not $r.Count){ '-- 4 NO REPORT FILE was written by this run in '+$d+' --' } else { $l=@(Get-Content $r[0].FullName -Encoding UTF8); '-- 4 steps R2 and R3 of this run''s report, word for word: '+$r[0].Name+'   '+$l.Count+' lines --'; $a=-1; $z=-1; for($i=0; $i -lt $l.Count; $i++){ if($a -lt 0 -and $l[$i] -match '^R2 '){ $a=$i }; if($a -ge 0 -and $z -lt 0 -and $l[$i] -match '^R4 '){ $z=$i } }; if($a -lt 0 -or $z -lt 0){ '   R2 or R4 NOT FOUND in it: the last 60 lines instead'; $part=@($l | Select-Object -Last 60) } else { $part=@($l[$a..($z-1)]) }; foreach($x in $part){ ((''+$x) -replace '[^\x20-\x7E]+','-') }; '   shown: '+$part.Count+' of '+$l.Count+' lines (characters outside plain ASCII are shown as -)' } }; "== W-TT11 done =="
```

### His W-TT11 paste (Windows box, 29 Dec 2026 22:07:46 UTC; the run 22:09:04 to 22:11:11 UTC) — WORD FOR WORD — THE FIRST REAL LOGIN

```
== W-TT11: fetch the Trading Terminal files of 5.308, check every hash, then start the READ-ONLY test in this window (WRITES five files in C:\SignalMeshTerminal\bridge; removes only its own side folder _incoming; stops nothing; touches no MetaTrader but the copy the test makes for itself; the test asks for the login and the password here) ==
2026-12-29 22:07:46 UTC (this box)
-- 1 the five files: fetched beside the folder first, put in place only when ALL five match --
   tt_accept.py   119772 bytes   sha256 0a46610acb13...   MATCH
   tt_bridge.py   41621 bytes   sha256 fcd0d561ad3c...   MATCH
   tt_bridge_core.py   76110 bytes   sha256 efeeccae2987...   MATCH
   fake_mt5.py   40463 bytes   sha256 c4cf301ff761...   MATCH
   requirements.txt   226 bytes   sha256 0c33071a62c6...   MATCH
   all five match: in place in C:\SignalMeshTerminal\bridge
-- 2 what must be true before the test starts --
   the template's server list: 39164 bytes   changed 2026-12-29 20:31 UTC   sha256 f048e4203402...   it is the list block W-TT10 put there: True
   an account file in the template: False (must be False)
   terminals running: 4   from C:\SignalMeshTerminal: 0 (must be 0)
   a terminal copy left by an earlier test: True (the tool removes its own)
-- 3 the test starts now: type the login 52901228, then the password with the RIGHT MOUSE BUTTON (not Ctrl+V), Enter. Do not click in the MetaTrader window that opens. --
MT5 login (the account number): 52901228
MT5 password (it is not shown and not stored):
== ACCEPT start 2026-12-29 22:09:04 UTC — REAL MT5 ==

R1 environment ...

R2 own terminal ...
   copying the template (this can take a minute) ...
   starting the terminal copy and logging in (up to 60 s) ...

R4 market data ...
   waiting up to 20 s for a new tick on every symbol
..................
   reading bars for 8 symbols x 6 timeframes
.................................................
R6 DEMO order lifecycle ...

R7 live account, monitoring only ...

R5 disconnect and automatic reconnection ...
   ending our terminal; the Worker must log in again by itself (about a minute)
..........
   the platform stand-in says 'disconnected' ...

R8 secrets ...
SignalMesh Trading Terminal bridge 1.0.0 - acceptance run (tt_accept.py)
This run: READ ONLY: no order may be sent. Login 52901228. Lifecycle symbol ETHUSD.
Everything below was observed in this run, on this machine, beside a real MetaTrader 5 terminal that this tool
  started from its own copy.
PASS = seen and correct. FAIL = seen and wrong. NOT RUN = not tried, with the reason. NOT KNOWN = tried, and
  it could not be told. NOT RUN and NOT KNOWN are answers; they are never a PASS.
Order of work: R1 R2 R3 R4 R6 R7 R5 R8. Times are UTC from this PC's clock, unless a line says 'server clock'.

R1 environment: PASS — Python 3.11.9, Windows, MetaTrader5 package 5.0.5735, mode REAL MT5
    at 2026-12-29 22:09:04 UTC
    Python 3.11.9 (64bit) on Windows 10
    MetaTrader5 package: 5.0.5735
    cryptography package: present
    bridge code: tt_bridge_core 1.0.0; the Worker's max_lot in this run: 0.1
    MODE: REAL MT5

R2 own terminal: PASS — our own copy started in 9.2 s, build 6410, connected, trade_allowed yes, the folder it
  names is ours
    at 2026-12-29 22:09:04 UTC
    template: found (terminal64.exe is there); terminals running from it now: 0
    copied by the supervisor's own code to <work>\accounts\1: 581 files, 267.5 MB, 4.8 s; marker file present:
      yes
    path guard (ensure_inside): passed for <work>\accounts\1\terminal64.exe
    initialize (path = our copy, portable): 1 attempt(s); the last returned TRUE in 9.2 s
    the account answered as this login at read 1 (no wait)
    terminal version 500, build 6410, released 12 Dec 2026
    terminal_info: connected yes; name MetaTrader 5 IC Markets EU; company IC Markets (EU) Ltd
    trade_allowed (the option 'Allow algorithmic trading'): yes; tradeapi_disabled: NO
    ping_last as the terminal gives it: 10000000; the Worker reports ping_ms 10000.0
    which terminal answered: it says it runs from <work>\accounts\1; this account's own folder is
      <work>\accounts\1; the same folder: yes
        the Worker's own guard accepted it (status connected). Another folder, or no answer, disconnects.
    terminal64.exe processes running from our copy now: 1

R3 authentication: PASS — login 52901228 accepted; the broker says DEMO; server ICMarketsEU-Demo
    at 2026-12-29 22:09:20 UTC
    login 52901228: ACCEPTED by the broker (the terminal answers as this login)
    server as the broker reports it: ICMarketsEU-Demo (typed: ICMarketsEU-Demo)
    company as the broker reports it: IC Markets (EU) Ltd
    +--------------------------------------------------------------+
    |        THE BROKER SAYS THIS ACCOUNT IS:  >>> DEMO <<<        |
    +--------------------------------------------------------------+
        (trade_mode as the broker gave it: 0; 0 DEMO, 1 CONTEST, 2 REAL. Anything else, or nothing, is NOT
          KNOWN, and NOT KNOWN is not DEMO.)
    currency USD; leverage 30; balance read: yes (the figure is not printed)
    account trade_allowed: yes; trade_expert: yes
    discovery: MetaTrader gives a program NO list of a broker's servers and no list of a person's accounts.
      What CAN be known:
        - the server name that was typed, ICMarketsEU-Demo, was accepted by the broker's login.
        - other server names in the copy's config folder: NOT KNOWN (none readable as text)
    this is the account the v18 bot trades: this run only looks at it.

R4 market data: PASS — account read: yes; 8 of 9 symbols found; new ticks on 6; bars on M1 and H1 for 8
  symbols
    at 2026-12-29 22:09:20 UTC
    Everything below came through the Worker's own state message: it is what the platform would get.
    account read: yes; positions read: yes; pending orders read: yes; balance read: yes (currency USD)
    the broker lists 7682 symbol names in all. The nine names the platform watches:
    symbol   found         bid         ask     age_s spread_pt digits vol_min vol_step stops fill
    XAUUSD   yes       3542.71     3543.11      19.9        40      2    0.01     0.01     0    2
    XAGUSD   yes        41.177      41.216      19.9        39      3    0.01     0.01     0    2
    EURUSD   yes       1.06241     1.06259 NOT KNOWN        18      5    0.01     0.01     0    2
    GBPUSD   yes       1.27297     1.27361 NOT KNOWN        64      5    0.01     0.01     0    2
    USDJPY   yes       162.655     162.775       0.0       120      3    0.01     0.01     0    2
    US100    NO    names at this broker with the same letters: UK100 (names only: nothing was chosen)
    US500    yes       7390.30     7391.00      19.9        70      2     0.1      0.1     0    2
    US30     yes      50464.20    50465.20      19.9       100      2     0.1      0.1     0    2
    ETHUSD   yes       1535.87     1538.77       0.0       290      2    0.01     0.01     0    2
        age_s is counted by the Worker from the moment IT saw the quote change. Until then it is NOT KNOWN:
          the first quote after a login may be hours old.
        fill is the symbol's filling_mode bitmask as the broker gives it (1 FOK, 2 IOC, 3 both, 0 neither).
    no new tick in 21 s (market closed?): EURUSD, GBPUSD
    bars (300 asked per timeframe). Bar times are the broker's SERVER clock exactly as MetaTrader gave them.
      They are NOT UTC and nothing here shifts them.
    symbol      M1    M5   M15    H1    H4    D1   newest M1 bar (server clock)   newest H1 bar (server clock)
    XAUUSD     300   300   300   300   300   300   2026-12-29 23:58:00            2026-12-29 23:00:00
    XAGUSD     300   300   300   300   300   300   2026-12-29 23:58:00            2026-12-29 23:00:00
    EURUSD     300   300   300   300   300   300   2026-12-30 00:09:00            2026-12-30 00:00:00
    GBPUSD     300   300   300   300   300   300   2026-12-30 00:09:00            2026-12-30 00:00:00
    USDJPY     300   300   300   300   300   300   2026-12-30 00:09:00            2026-12-30 00:00:00
    US500      300   300   300   300   300   300   2026-12-29 23:59:00            2026-12-29 23:00:00
    US30       300   300   300   300   300   300   2026-12-29 23:59:00            2026-12-29 23:00:00
    ETHUSD     300   300   300   300   300   300   2026-12-30 00:09:00            2026-12-30 00:00:00
    broker clock: the Worker's server_now is 1798589393 = 2026-12-30 00:09:53 on the broker's server clock
      (the newest tick second of the watched symbols).
        symbols whose newest tick carries that second (within 2 s): ETHUSD (24/7)
        server clock minus this PC's UTC clock: +7199 s (about +2.0 h), seen by 1 symbol(s) with a NEW tick,
          one of them 24/7. One witness cannot tell a clock from an old quote: with fewer than two the offset
          is NOT KNOWN.

R5 disconnect and automatic reconnection: PASS — (a) connected again by itself after 38.0 s and 1 initialize
  attempt(s); (b) the Worker ended, dropped the password, and no terminal64.exe of ours runs
    at 2026-12-29 22:09:54 UTC
    Run after R6 and R7, because its second part ends the terminal. Only OUR terminal copy is touched: it is
      matched by its whole path, inside the work folder.
    (a) the terminal process is ended while the Worker keeps stepping (tt_bridge.stop_terminal_process, exact
      path)
        terminal64.exe processes from our copy: before 1, right after the stop 0, at the end 1
        status sequence the Worker went through: +0.0 s connected -> +1.5 s lost (the terminal does not
          answer) -> +3.5 s lost (the terminal stopped answering (next try in 30 s)) -> +33.5 s connecting ->
          +37.7 s connected
        initialize attempts after the stop: 1; time to the first fresh state (with the account in it): 38.0 s
    (b) the platform stand-in answers desired = disconnected
        the Worker ended: yes; it dropped its password reference: yes; shutdown() calls on the terminal link:
          1
        terminal64.exe processes from our copy after stop_terminal_process: 0
        this tool keeps its own copy of the password in memory until the R8 search is done, then drops it.
          Python cannot erase a string; it is gone when this program ends.

R6 DEMO order lifecycle: NOT RUN — --orders was not asked: this was a run without orders
    at 2026-12-29 22:09:54 UTC

R7 live account, monitoring only: NOT RUN — --live-monitor was not asked
    at 2026-12-29 22:09:54 UTC

R8 secrets: PASS — password hits: 0 (in 22 files under <work> and in the text of this report)
    at 2026-12-29 22:10:36 UTC
    files this tool and the Worker wrote under <work> (journal, worker log, reports, also of earlier runs): 22
      searched, 0 not readable; files holding the password: 0
    for information, not part of the verdict - MetaTrader's own files in the terminal copy: 1266 searched, 2
      skipped (over 32 MB or in use); files holding the password as plain text: 0
        searched as UTF-8 and as UTF-16 text. The password was typed at the keyboard; it was never an
          argument, a variable of the environment or a file.
    the text of this report: the password appears 0 times; before the last filter it appeared 0 times (both
      must be 0)

SUMMARY
    R1 environment: PASS
    R2 own terminal: PASS
    R3 authentication: PASS
    R4 market data: PASS
    R5 disconnect and automatic reconnection: PASS
    R6 DEMO order lifecycle: NOT RUN
    R7 live account, monitoring only: NOT RUN
    R8 secrets: PASS
    initialize calls: 2; every one was for the terminal copy inside the work folder: yes
    the terminal copy after the run: removed (the supervisor's own wipe: only a folder with this bridge's
      marker)
    order_check calls stopped by this tool's wall: 0
    order_send calls stopped by this tool's wall: 0
order_send calls that reached the terminal: 0
finished 2026-12-29 22:11:11 UTC; report file: <work>\accept_report_20261229-220904.txt
== ACCEPT done: 6 PASS, 0 FAIL, 2 NOT RUN, 0 NOT KNOWN — REAL MT5 ==

report file: C:\SignalMeshTerminal\accept\accept_report_20261229-220904.txt
-- 4 steps R2 and R3 of this run's report, word for word: accept_report_20261229-220904.txt   144 lines --
R2 own terminal: PASS - our own copy started in 9.2 s, build 6410, connected, trade_allowed yes, the folder it
  names is ours
    at 2026-12-29 22:09:04 UTC
    template: found (terminal64.exe is there); terminals running from it now: 0
    copied by the supervisor's own code to <work>\accounts\1: 581 files, 267.5 MB, 4.8 s; marker file present:
      yes
    path guard (ensure_inside): passed for <work>\accounts\1\terminal64.exe
    initialize (path = our copy, portable): 1 attempt(s); the last returned TRUE in 9.2 s
    the account answered as this login at read 1 (no wait)
    terminal version 500, build 6410, released 12 Dec 2026
    terminal_info: connected yes; name MetaTrader 5 IC Markets EU; company IC Markets (EU) Ltd
    trade_allowed (the option 'Allow algorithmic trading'): yes; tradeapi_disabled: NO
    ping_last as the terminal gives it: 10000000; the Worker reports ping_ms 10000.0
    which terminal answered: it says it runs from <work>\accounts\1; this account's own folder is
      <work>\accounts\1; the same folder: yes
        the Worker's own guard accepted it (status connected). Another folder, or no answer, disconnects.
    terminal64.exe processes running from our copy now: 1

R3 authentication: PASS - login 52901228 accepted; the broker says DEMO; server ICMarketsEU-Demo
    at 2026-12-29 22:09:20 UTC
    login 52901228: ACCEPTED by the broker (the terminal answers as this login)
    server as the broker reports it: ICMarketsEU-Demo (typed: ICMarketsEU-Demo)
    company as the broker reports it: IC Markets (EU) Ltd
    +--------------------------------------------------------------+
    |        THE BROKER SAYS THIS ACCOUNT IS:  >>> DEMO <<<        |
    +--------------------------------------------------------------+
        (trade_mode as the broker gave it: 0; 0 DEMO, 1 CONTEST, 2 REAL. Anything else, or nothing, is NOT
          KNOWN, and NOT KNOWN is not DEMO.)
    currency USD; leverage 30; balance read: yes (the figure is not printed)
    account trade_allowed: yes; trade_expert: yes
    discovery: MetaTrader gives a program NO list of a broker's servers and no list of a person's accounts.
      What CAN be known:
        - the server name that was typed, ICMarketsEU-Demo, was accepted by the broker's login.
        - other server names in the copy's config folder: NOT KNOWN (none readable as text)
    this is the account the v18 bot trades: this run only looks at it.

   shown: 36 of 144 lines (characters outside plain ASCII are shown as -)
== W-TT11 done ==
```

Read back (2026-12-29 22:13 UTC). **6 PASS, 0 FAIL, 2 NOT RUN — REAL MT5.** Report `accept_report_20261229-220904.txt`.
- **SEEN — the first real login by SignalMesh's own tool.** R3 PASS: login 52901228 ACCEPTED, server
  `ICMarketsEU-Demo`, company IC Markets (EU) Ltd, **the broker says DEMO** (`trade_mode` 0). R2 PASS: our own copy
  started in 9.2 s, build 6410, and names OUR folder; `trade_allowed yes` (the `[Experts]` lines written into the
  template were taken: step 2 of the guard's list is not needed). R4 PASS: account, positions, pending orders and
  balance read; 8 of 9 symbols; bars 300 of 300 on six timeframes for all 8. R5 PASS: our terminal was ended, the
  Worker was connected again by itself after 38.0 s with ONE new `initialize`; then it ended, dropped the password,
  and no terminal of ours ran. R8 PASS: the password in 0 files. 0 `order_check`, 0 `order_send`. The copy removed.
- **The five files of 5.308 are on the Windows box**, each by three hashes.
- **`the account answered as this login at read 1 (no wait)`.** So the stop of 20:32 UTC did not come back, and the
  new wait was not needed in this run. **Why the account did not answer at 20:32 is still NOT KNOWN**: one run with a
  fault, one without, the same template. It may come back; the tool now says which case it is and shows the journal.
- **NOT RUN, and therefore NOT proven: R6 (orders) and R7 (a live account, read-only).** This run proves LOGIN and
  READING on a real MetaTrader. It proves nothing about sending an order. Both switches stay OFF.
- **Findings in the report, none fixed, each a line of OPEN TODAY:**
  1. **`US100` is not a symbol name at this broker** (`found NO`; the tool names `UK100` only because the letters
     are alike, and chose nothing). The platform watches the name US100; which name IC Markets EU gives the Nasdaq
     index is NOT SEEN in this report. Until a mapping exists the Trading Terminal has no quote, chart or order for it.
  2. **`ping_last` read 10000000 and the Worker reported `ping_ms 10000.0`.** Ten seconds is not a ping; this window
     believes it is a first-read placeholder of the terminal. NOT KNOWN. A page must not show it as a real ping.
  3. EURUSD and GBPUSD: no new tick in 21 s. The run was at 00:09 of the broker's clock — the daily break of the
     currency pairs; expected, not proven. Their `age_s` reads NOT KNOWN, as it must.
  4. Broker clock minus this PC's UTC: about +2.0 h, by ONE witness (ETHUSD). The tool itself says: with fewer than
     two the offset is NOT KNOWN. (It agrees with New York + 7 h in winter; agreement is not a second witness.)
  5. A fault of THIS block's wording: step 2 printed `a terminal copy left by an earlier test: True`. It tests the
     folder `accept\accounts`, which stays (empty) after the tool removes its copy `accounts\1`. It was not a
     leftover copy. The next block tests `accounts\1`.

### His words after the first real login (29 Dec 2026, between 22:22 and 22:47 UTC) — TWO DECISIONS

1. "US100 work in platform it is name in USTEC so do not need to touch this first give update for account login in
   terminal . have some problem terminal and platform asset name."
2. Asked whether the page switch may go ON before the order test (the written rule said no): "change rule because i
   see all time signalmash terminal so when i need to trade then i need to go mt5 and my local computer mt5 sometime
   freeze but signalmash work so keep signalmash i can trade to my real account if i connect next time also i need
   one menu list that similer like how ea work . different EA algo on or off that working. i think you understand plan."

Read (2026-12-29 22:49 UTC), and what was done with it:
- **`US100` is `USTEC` at IC Markets EU** (his word; the report of 22:09 only said the name US100 is not there). He
  says the platform already handles it and it is NOT to be touched now. So the Trading Terminal shows no US100 until
  a later decision; that is known and accepted. "Some problem terminal and platform asset name": his note that
  names differ between the main Terminal and the platform. NOT looked at by this window.
- **The switch rule is changed, on his word, in `CLAUDE.md` and in the guard:** the page switch may be ON for
  watching; order sending stays OFF until R6 has passed, and then on his word. This window asked about the page
  switch only and reads "change rule" as the answer to that question, no wider.
- **His direction, recorded, NOT built:** to trade by hand from SignalMesh because his own computer's MetaTrader
  sometimes freezes; later on his REAL account; and one menu like MetaTrader's Expert Advisors, each strategy with
  its own Algo ON/OFF. Live trading is NOT BUILT and `CLAUDE.md` still says DEMO only: a real account needs its own
  build, R7 first, and his word for that law by name. The Strategy Manager page exists with permissions per
  strategy; no strategy is connected to it.
- **Found while writing this:** `CLAUDE.md` said "both OFF after an update". The switches are rows of the database
  and no start-up code resets them; an update leaves them as they are. The sentence is corrected. The update blocks'
  words "both OFF is correct after this update" were true only because nobody had switched one on.
- **Next: account login in the terminal, view only.** Step 1 is his click on the Account Manager page.

### His paste of the Account Manager page after step 1 (29 Dec 2026, the page's own clock 23:04:20 UTC) — the page switch is ON

Step 1 was a click, not a command: "Switch the terminal ON" on the Account Manager page. His paste, word for word:

```
Account Manager
Connect a broker account to the SignalMesh Trading Terminal, and see what the broker and the execution service say about it.

Trading Terminal ON
Order sending OFF
admin
Switch the terminal OFF
Switch order sending ON
Read 23:04:20 UTC (server clock) · read again every 3 seconds
Accounts
BROKER SAYS is read from the broker after login. It, and not the label you chose, decides what the terminal allows.

Account	Server · login	Broker says · you said	Connection	Last sync	Execution service · password	Actions
No account is connected yet. Use "Connect an account" below.
Connect an account
The password is locked in this browser before anything is sent. This website never receives it in a form it can read.

No execution service is enrolled and confirmed yet, so nothing can hold a password. An admin enrols one below.
```

Read back: **`Trading Terminal ON`, `Order sending OFF`**, read by the page at 23:04:20 UTC of the server's clock. No
account, no execution service: correct, nothing has been enrolled. No `SIMULATED` mark in his paste: no simulated
service is enrolled on the box. The audit-log row of the switch: NOT SEEN (not asked for). The paste ends at the
line about the execution service; the rest of the page is NOT SEEN.

## BLOCK W-TT12 — Windows, WRITES config.json AND bridge_key.pem (filed 2026-12-29 23:06 UTC; against his page paste of 23:04 UTC)

One paste. Step 2 of the account login: the execution service makes its settings file and its OWN key and prints
the key's fingerprint, which the Account Manager page will be compared with. (1) Looks: the two program files in
`C:\SignalMeshTerminal\bridge` are the files of 5.308 (the hashes of his U19 paste), whether `config.json`,
`bridge_key.pem` or `token.txt` are already there, how many terminals run, whether the stop file is there.
(2) Only when both files match: `python tt_bridge.py init --platform https://app.signalmesh.dev --name windows-box-1`
(the program's own command; it keeps a settings file or a key that is already there and never replaces one).
(3) Prints `config.json`. (4) Prints the fingerprint. It starts no service and no MetaTrader, stops nothing,
installs nothing, removes nothing, and sends nothing to the platform; it asks for no account, password or token.
**Correct output:** two `True`; `False False False` on a first run; `wrote ...config.json`; `wrote
...bridge_key.pem:` with HOW the key is protected (DPAPI, or plain with narrowed permissions when pywin32 is not
there); a fingerprint of eight groups of four; `init ended with code 0`; the settings with the platform's address
and `max_lot 1.0`; the same fingerprint again with its full form; `True`, then `False`.
**What it hides:** it prints the fingerprint, never the key; it does not show who may read `bridge_key.pem` beyond
the program's own sentence; it does not try whether the platform can be reached (the service does that when it
starts); `Set-Location` leaves his window in the bridge folder; a Python package that is missing shows as Python's
own error and `init ended with code 1`.
**Tried on a stand-in** (PowerShell 7.4.6 with the real `tt_bridge.py`; Windows PowerShell 5.1 NOT tried; the
key's protection on Windows NOT tried: the stand-in is not Windows): a first run (the two files and two empty
folders appear, nothing else changes); a second run (both kept, the same fingerprint, nothing changes); a program
file of another release and a missing program file (REFUSED, nothing written); a terminal of ours running beside a
bot's (counted, not touched); no Python (the error shows, nothing written).

```
"== W-TT12: the execution service makes its settings file and its own key, and prints the key's fingerprint (WRITES config.json, bridge_key.pem and two empty folders in C:\SignalMeshTerminal\bridge; starts no service and no MetaTrader, stops nothing, sends nothing to the platform; no account, no password, no token) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $b='C:\SignalMeshTerminal\bridge'; $root='c:\signalmeshterminal\'; $list=@(@('tt_bridge.py','fcd0d561ad3c8262cc11d0e7535591aa3a51b7aff7e9a876013085e70f44e029'),@('tt_bridge_core.py','efeeccae29874858d27e9dcd79cb8251cf35dea58752ecaac729622f524f83b3')); '-- 1 what is there before anything is written --'; $bad=@(); foreach($e in $list){ $p=Join-Path $b $e[0]; $g=$(if(Test-Path $p){ (Get-FileHash -Algorithm SHA256 -Path $p).Hash.ToLower() }else{ 'NOT-THERE' }); '   '+$e[0]+' is the file of 5.308: '+($g -eq $e[1]); if($g -ne $e[1]){ $bad+=$e[0]+' is not the file of 5.308 ('+$g.Substring(0,9)+')' } }; $cf=Join-Path $b 'config.json'; $kf=Join-Path $b 'bridge_key.pem'; $tf=Join-Path $b 'token.txt'; '   config.json already there: '+(Test-Path $cf)+'   bridge_key.pem already there: '+(Test-Path $kf)+'   token.txt already there: '+(Test-Path $tf)+' (False False False on a first run; what is there is kept, never replaced)'; $all=@(Get-Process terminal64 -ErrorAction SilentlyContinue); $mine=@($all | Where-Object { $_.Path -and $_.Path.ToLower().StartsWith($root) }); '   terminals running: '+$all.Count+'   from C:\SignalMeshTerminal: '+$mine.Count; '   the stop file C:\brotherbot\GLOBAL_STOP: folder there '+(Test-Path 'C:\brotherbot')+'   file there '+(Test-Path 'C:\brotherbot\GLOBAL_STOP')+' (a file there = the service refuses every new order)'; if($bad.Count){ foreach($x in $bad){ '   REFUSED: '+$x }; '-- 2 NOTHING WAS WRITTEN --' } else { '-- 2 init (the program''s own words) --'; Set-Location $b; python tt_bridge.py init --platform https://app.signalmesh.dev --name windows-box-1; '   init ended with code '+$LASTEXITCODE; '-- 3 config.json as it is now (it holds no password, no token and no key) --'; if(Test-Path $cf){ Get-Content $cf | ForEach-Object { '   '+$_ } } else { '   config.json is NOT THERE' }; '-- 4 the fingerprint of this service''s key (not a secret: it is compared with the Account Manager page later) --'; python tt_bridge.py fingerprint; '   bridge_key.pem there: '+(Test-Path $kf)+'   token.txt there: '+(Test-Path $tf)+' (True, then False: no token yet)' }; "== W-TT12 done =="
```

### His W-TT12 paste (Windows box, 29 Dec 2026 23:17:11 UTC) — WORD FOR WORD — the service has its settings and its key

```
== W-TT12: the execution service makes its settings file and its own key, and prints the key's fingerprint (WRITES config.json, bridge_key.pem and two empty folders in C:\SignalMeshTerminal\bridge; starts no service and no MetaTrader, stops nothing, sends nothing to the platform; no account, no password, no token) ==
2026-12-29 23:17:11 UTC (this box)
-- 1 what is there before anything is written --
   tt_bridge.py is the file of 5.308: True
   tt_bridge_core.py is the file of 5.308: True
   config.json already there: False   bridge_key.pem already there: False   token.txt already there: False (False False False on a first run; what is there is kept, never replaced)
   terminals running: 4   from C:\SignalMeshTerminal: 0
   the stop file C:\brotherbot\GLOBAL_STOP: folder there True   file there False (a file there = the service refuses every new order)
-- 2 init (the program's own words) --
wrote C:\SignalMeshTerminal\bridge\config.json
wrote C:\SignalMeshTerminal\bridge\bridge_key.pem: plain PEM; file permissions narrowed to Administrator with icacls (pywin32 is not installed, so no DPAPI)
Bridge key fingerprint (compare with the Account Manager page before confirming):
  3da0 8589 f98c 2dad 1fa3 1b39 0167 2838
Token: set the environment variable TT_BRIDGE_TOKEN, or put the token alone in C:\SignalMeshTerminal\bridge\token.txt
   init ended with code 0
-- 3 config.json as it is now (it holds no password, no token and no key) --
   {
     "platform": "https://app.signalmesh.dev",
     "name": "windows-box-1",
     "terminals_dir": "C:\\SignalMeshTerminal\\accounts",
     "template_dir": "C:\\SignalMeshTerminal\\mt5_template",
     "max_lot": 1.0,
     "global_stop_file": "C:\\brotherbot\\GLOBAL_STOP",
     "wipe_terminal_on_disconnect": true
   }
-- 4 the fingerprint of this service's key (not a secret: it is compared with the Account Manager page later) --
3da0 8589 f98c 2dad 1fa3 1b39 0167 2838
(full: 3da08589f98c2dad1fa31b3901672838a9fad0ca76cfddbfc982111eeb827737)
   bridge_key.pem there: True   token.txt there: False (True, then False: no token yet)
== W-TT12 done ==
```

Read back:
- Both program files are the files of 5.308. A first run: nothing was there before. `init ended with code 0`.
- **The key's fingerprint, printed by the Windows box itself: `3da0 8589 f98c 2dad 1fa3 1b39 0167 2838`.** It is the
  one the Account Manager page must show before "Confirm key". Not a secret.
- **The key is a plain file, not DPAPI:** pywin32 is not installed, so `bridge_key.pem` IS the key; the program
  narrowed it to the Windows user `Administrator`. Whoever can read as that user can read it. DPAPI needs
  `pip install pywin32`, which needs his word. Told to him.
- Four terminals run on the box, none from `C:\SignalMeshTerminal`: his own (which ones: NOT SEEN, not asked). Not
  touched.
- The stop file is NOT there, its folder is: the service will not refuse new orders for that reason. With order
  sending OFF on the platform nothing is sent anyway.
- NOT SEEN: whether the platform can be reached from the box by this program (it has not started).

## BLOCK W-TT13 — Windows, ASKS FOR THE TOKEN AT A HIDDEN LINE, WRITES token.txt (filed 2026-12-29 23:19 UTC; against his W-TT12 paste)

One paste, together with one thing done on the Account Manager page. Step 3 of the account login. On the page an
admin presses "New execution service", names it `windows-box-1` and presses "Enrol and make a token": the token is
shown ONCE, with a "Copy" button. The block waits at a hidden line for that token and writes it, alone, into
`C:\SignalMeshTerminal\bridge\token.txt` (plain ASCII, no byte-order mark: the service reads the file as it is),
then narrows who may read the file to the Windows user, as the program did with the key. It refuses, writing
nothing, when W-TT12's two files are not there, when `token.txt` is already there (kept, never replaced), and when
what was pasted is not shaped like a token (`ttb_`, 47 characters, letters, digits, `_` and `-` only). It prints no
part of the token, never the token's own text in a refusal either. It starts no service and no MetaTrader, stops
nothing, removes nothing, sends nothing.
**Correct output:** `True True False`; the hidden line; `token.txt holds what was pasted: True   bytes: 47`;
`only Administrator may read it now: True`.
**What it hides:** it cannot know that the token is the RIGHT one (only the service's first start says: the
platform answers it or refuses it); a shape check passes any text of that shape; leading and trailing blanks are
cut off without a word; `icacls` printing nothing is read from its exit code only.
**Tried on a stand-in** (PowerShell 7.4.6; the hidden line replaced by a stand-in that returns a SecureString;
`icacls` replaced by a stub; Windows PowerShell 5.1 NOT tried): a good token (the file equals it byte for byte, 47
bytes, the service's own way of reading gives it back); blanks around it; `token.txt` already there; the key
missing; nothing pasted; the dialog's sentence pasted with the token; a cut-off token; a password-like text;
`icacls` failing. In all nine: no part of the token in the output.

```
"== W-TT13: the token of the execution service goes into token.txt (ASKS for the token at a hidden line; WRITES token.txt in C:\SignalMeshTerminal\bridge and narrows who may read it; prints no part of the token; starts no service and no MetaTrader, stops nothing, sends nothing) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $b='C:\SignalMeshTerminal\bridge'; $cf=Join-Path $b 'config.json'; $kf=Join-Path $b 'bridge_key.pem'; $tf=Join-Path $b 'token.txt'; '-- 1 what is there --'; '   config.json there: '+(Test-Path $cf)+'   bridge_key.pem there: '+(Test-Path $kf)+'   token.txt already there: '+(Test-Path $tf)+' (True True False is correct)'; if(-not ((Test-Path $cf) -and (Test-Path $kf))){ '   REFUSED: block W-TT12 has not made the settings and the key here'; '-- 2 NOTHING WAS ASKED, NOTHING WAS WRITTEN --' } elseif(Test-Path $tf){ '   token.txt is already there: KEPT as it is, never replaced by this block ('+(Get-Item $tf).Length+' bytes)'; '-- 2 NOTHING WAS ASKED, NOTHING WAS WRITTEN --' } else { '-- 2 the token (it is not shown while you paste it) --'; $s=Read-Host -AsSecureString '   paste the token here, then press Enter'; $t=([System.Net.NetworkCredential]::new('',$s)).Password.Trim(); $why=@(); if($t.Length -eq 0){ $why+='nothing was pasted' } else { if(-not $t.StartsWith('ttb_')){ $why+='it does not begin with ttb_' }; if($t.Length -ne 47){ $why+='it is '+$t.Length+' characters long, a token is 47' }; if($t -notmatch '^[A-Za-z0-9_-]+$'){ $why+='it holds a character no token has (a space, a line break or other text)' } }; if($why.Count){ foreach($x in $why){ '   REFUSED: '+$x }; '-- 3 NOTHING WAS WRITTEN --' } else { [IO.File]::WriteAllText($tf,$t,(New-Object System.Text.ASCIIEncoding)); $back=[IO.File]::ReadAllText($tf); '-- 3 written --'; '   token.txt holds what was pasted: '+($back -ceq $t)+'   bytes: '+(Get-Item $tf).Length+' (True and 47)'; $null=icacls $tf /inheritance:r /grant:r ($env:USERNAME+':F'); '   only '+$env:USERNAME+' may read it now: '+($LASTEXITCODE -eq 0) }; $t=$null; $s=$null; $back=$null }; "== W-TT13 done =="
```

### His W-TT13 paste (Windows box, 29 Dec 2026 23:34:58 UTC) — WORD FOR WORD — the token is in token.txt

```
== W-TT13: the token of the execution service goes into token.txt (ASKS for the token at a hidden line; WRITES token.txt in C:\SignalMeshTerminal\bridge and narrows who may read it; prints no part of the token; starts no service and no MetaTrader, stops nothing, sends nothing) ==
2026-12-29 23:34:58 UTC (this box)
-- 1 what is there --
   config.json there: True   bridge_key.pem there: True   token.txt already there: False (True True False is correct)
-- 2 the token (it is not shown while you paste it) --
   paste the token here, then press Enter: ***********************************************
-- 3 written --
   token.txt holds what was pasted: True   bytes: 47 (True and 47)
   only Administrator may read it now: True
== W-TT13 done ==
```

Read back: the file holds what was pasted, 47 bytes, readable by `Administrator` only. The hidden line showed 47
stars: Windows PowerShell shows one star per character (the stand-in showed nothing; the block said "it is not
shown", which was true of the token and wrong about the stars). Whether it is the RIGHT token: NOT KNOWN until the
service starts.

### His words and his paste of the page's service table (29 Dec 2026, about 23:40 UTC): "Why so complicated sir?"

```
Execution services (bridges)
New execution service
Your broker password is locked in this browser to the key of the execution service — a Windows program that runs MetaTrader 5. This website stores only the locked form and cannot open it.

Name	Online	Version · host	Key fingerprint	Key status	Accounts	Admin
windows-box-1	
offline
never seen
—
—
—
NO KEY RECEIVED YET
the service has not started with its token yet
0	
Revoke
The fingerprint is the first 32 characters of the SHA-256 of the service's public key. A key is used only after an admin has compared it with the one the service printed on its own screen.
```

Read back: `windows-box-1` is enrolled; `offline`, `never seen`, `NO KEY RECEIVED YET`: correct, the service has not
started. His question answered in the chat in three lines: the key and the token are there so that the website can
never read his broker password and no other program can pose as his Windows box; it is done once; two actions are
left (start, confirm), then the account.

## BLOCK W-TT14 — Windows, STARTS THE EXECUTION SERVICE BY HAND IN ITS OWN WINDOW (filed 2026-12-29 23:42 UTC; against his W-TT13 paste and his page paste)

One paste in a NEW PowerShell window that stays open. Step 4 of the account login. (1) Looks, and refuses to start
when one is wrong: the two program files are the files of 5.308; `config.json`, `bridge_key.pem` and `token.txt`
are there; no `python.exe` on the box already runs `tt_bridge.py`. (2) `python tt_bridge.py run`, in the
foreground: the program's own words follow. It is the program started by hand, NOT a Windows service: Ctrl+C or
closing the window ends it, and it does not come back after a restart of the box. It talks to the platform only;
with no account on the page it starts no MetaTrader; order sending is OFF on the platform. It stops nothing,
installs nothing, removes nothing.
**Correct output:** five `True`; `0`; then `SignalMesh TT bridge 1.0.0 starting. Key fingerprint: 3da0 8589 f98c
2dad 1fa3 1b39 0167 2838` and a WARNING `hello: key status is 'awaiting_confirmation'` with the same fingerprint.
Then, on the page, the row reads `online`, the fingerprint, `AWAITING CONFIRMATION`; he compares, presses "Confirm
key", types the fingerprint from the WINDOW. Within one minute the window says `hello: bridge windows-box-1, key
confirmed`. Other first lines and what they mean: `401 (token unknown or revoked)` = the token in the file is not
the one of this row; `module is off on the platform (404)` = the page switch is off; `platform: hello:
ConnectionError` = the box cannot reach the platform.
**What it hides:** the times in the service's lines are the box's own clock, not UTC by promise; after Ctrl+C
PowerShell ends the whole line, so the done line and the exit code do NOT appear (they appear only when the
program ends by itself); the check for a running service sees `python.exe` only (a service started with another
program name would not be seen).
**Tried on a stand-in:** the block in PowerShell 7.4.6 in four situations (good: the service starts and says its
words; no token, already running, a program file of another release: REFUSED, nothing started). The service's
words themselves were read from the REAL program run against the REAL platform application started here
(`/tmp/.../wtt14/e2e.py`, not in the repository): module off (404, waits), an unknown token (401), the right token
(`awaiting_confirmation`, then a wrong fingerprint refused by the platform, the right one confirmed, and `key
confirmed` at the next hello 60 s later), platform unreachable. The token was in no output and in no log. Windows
PowerShell 5.1 and Windows itself NOT tried.

```
"== W-TT14: STARTS the execution service by hand in THIS window (it runs until Ctrl+C or until this window is closed; it talks to the platform only; with no account on the page it starts no MetaTrader; it stops nothing, installs nothing and removes nothing) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $b='C:\SignalMeshTerminal\bridge'; $list=@(@('tt_bridge.py','fcd0d561ad3c8262cc11d0e7535591aa3a51b7aff7e9a876013085e70f44e029'),@('tt_bridge_core.py','efeeccae29874858d27e9dcd79cb8251cf35dea58752ecaac729622f524f83b3')); '-- 1 what is there --'; $bad=@(); foreach($e in $list){ $p=Join-Path $b $e[0]; $g=$(if(Test-Path $p){ (Get-FileHash -Algorithm SHA256 -Path $p).Hash.ToLower() }else{ 'NOT-THERE' }); '   '+$e[0]+' is the file of 5.308: '+($g -eq $e[1]); if($g -ne $e[1]){ $bad+=$e[0]+' is not the file of 5.308' } }; foreach($n in @('config.json','bridge_key.pem','token.txt')){ $there=Test-Path (Join-Path $b $n); '   '+$n+' there: '+$there; if(-not $there){ $bad+=$n+' is not there' } }; $run=@(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -and $_.CommandLine -like '*tt_bridge.py*' }); '   the service already running on this box: '+$run.Count+' (0 is correct)'; if($run.Count){ $bad+='the service is already running: a second one is not started' }; if($bad.Count){ foreach($x in $bad){ '   REFUSED: '+$x }; '-- 2 NOTHING WAS STARTED --' } else { '-- 2 the service''s own words from here on; LEAVE THIS WINDOW OPEN (Ctrl+C or closing it ends the service) --'; Set-Location $b; python tt_bridge.py run; '   the service ended with code '+$LASTEXITCODE }; "== W-TT14 done =="
```

### His W-TT14 pastes (Windows box, 29 Dec 2026 23:44:07 UTC and after) — WORD FOR WORD — the service runs, its key is confirmed

```
2026-12-29 23:44:07 UTC (this box)
-- 1 what is there --
   tt_bridge.py is the file of 5.308: True
   tt_bridge_core.py is the file of 5.308: True
   config.json there: True
   bridge_key.pem there: True
   token.txt there: True
   the service already running on this box: 0 (0 is correct)
-- 2 the service's own words from here on; LEAVE THIS WINDOW OPEN (Ctrl+C or closing it ends the service) --
2026-12-30 00:44:08,984 INFO tt_bridge SignalMesh TT bridge 1.0.0 starting. Key fingerprint: 3da0 8589 f98c 2dad 1fa3 1b39 0167 2838
2026-12-30 00:44:11,485 WARNING tt_bridge hello: key status is 'awaiting_confirmation'. No password is sealed to this bridge until an admin has compared this fingerprint on the Account Manager page:  3da0 8589 f98c 2dad 1fa3 1b39 0167 2838
```

Then, after he confirmed the key on the page:

```
2026-12-30 00:54:33,700 INFO tt_bridge hello: bridge windows-box-1, key confirmed
```

Read back: the service started by hand at 23:44:08 UTC and the platform answered it (so the token is the right
one). The fingerprint is the one W-TT12 printed. **The box's own clock is UTC + 1 h** (00:44 on the box at 23:44
UTC). The key was confirmed by him on the page before 23:54:33 UTC; the page's row: NOT SEEN (not pasted).

### His word, between those pastes (29 Dec 2026, about 23:47 UTC): auto start

"if windows vps restarts then this service will auto start next time this also need to solve"

Read: his word that the execution service is to run as a Windows service that starts by itself. NOT done. The
README's own list says a terminal started from a service has no desktop and that this was never tried: it is to be
tested, not assumed. First a read-only look at the box (which service tool is there, which Windows user the bots'
services run as), then the install on its own step.

### His paste after step 5, the account added on the page (30 Dec 2026, box clock 00:57:37 = 23:57:37 UTC) — NO STATE ARRIVED

The service's window:

```
2026-12-30 00:57:37,864 INFO tt_bridge account 1: terminal folder made from the template
2026-12-30 00:57:37,923 INFO tt_bridge account 1: worker started (credential revision 1)
```

The Trading Terminal page (his paste, word for word, the menu links shortened to their words):

```
Order sending is switched off on this server. You can watch; nothing can be placed.
No state has ever arrived for this account. Connect it in the Account Manager.
SignalMesh Terminal
IC Markets EU 52901228 · 52901228 · NOT KNOWN
NOT KNOWN
— NEVER
ALGO OFF
Algo OFF stops new automated orders only. It closes nothing, cancels nothing and changes no stop.
Sell  Buy  New Order  EMERGENCY STOP
XAUUSD  M1 M5 M15 M30 H1 H4 D1 W1  Indicators  Line  Trend  Box  Delete  Clear all
Account Manager · Strategy Manager · Main Terminal · Dashboard
```

and his words: "And middle window ask to bridge for xauusd m15 bars. nothing has arrived yet".

Read back (2026-12-30 00:02 UTC):
- The account is on the platform (id 1), the service made the terminal copy and started a worker.
- **No state has arrived** at the time of his paste. How long after 23:57:37 UTC he read the page: NOT KNOWN.
  A worker posts its first state only AFTER its login attempt has ended, and that attempt may take a minute. So
  "still logging in" and "stuck or failed" look the same from this paste. The worker's own lines go to the same
  window (its stderr) and to `logs\worker_1.log`; he pasted none, so it had written none by then.
- The account's row on the Account Manager page: NOT SEEN.
- Nothing was changed by this window in answer. Evidence first: block W-TT15, read-only.

## BLOCK W-TT15 — Windows, READ-ONLY (filed 2026-12-30 00:02 UTC; against his paste after step 5)

One paste in ANOTHER PowerShell window (the service's window stays as it is). It reads and prints: (1) how many
`python.exe` run `tt_bridge.py` as supervisor and as worker, how many terminals run and which of them come from
`C:\SignalMeshTerminal` (path, start time, window title); (2) the last 12 lines of `logs\supervisor.log` and the
last 40 of every `logs\worker_*.log`; (3) for every terminal copy under `accounts\`: whether `terminal64.exe` and
an account file are there, and the last 30 lines of the copy's own newest journal. It writes nothing, starts
nothing, stops nothing, removes nothing.
**Correct output when all is well:** `1 supervisor, 1 worker`; one terminal from our folder; a worker log; a
journal with `authorized on ICMarketsEU-Demo`. Anything else is the evidence asked for.
**What it hides:** every IPv4 address in a printed line is replaced by `[ip]`; only the LAST lines are shown;
the journal read is the copy's newest file only; the service's logs are already filtered by the program (no
password, no token); a worker line written to the window but not to the file would not be seen (the program writes
both).
**Tried on a stand-in** (PowerShell 7.4.6; processes replaced by stand-ins; a journal in UTF-16 as MetaTrader
writes it; Windows PowerShell 5.1 NOT tried): all there with a worker line; an empty worker log; no worker log;
nothing there at all. In all four nothing on disk changed, and an address in the journal came out as `[ip]`.

```
"== W-TT15: READ-ONLY look at the execution service after the account was added (reads processes, the service's own logs and the journal of OUR terminal copy; writes nothing, starts nothing, stops nothing; addresses are printed as [ip]) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC   '+(Get-Date).ToString('HH:mm:ss')+' on this box''s own clock'; $sm='C:\SignalMeshTerminal'; $root='c:\signalmeshterminal\'; $b=Join-Path $sm 'bridge'; $ac=Join-Path $sm 'accounts'; function Show($p,$n,$enc){ if(Test-Path $p){ $f=Get-Item $p; '   '+$f.Name+'   '+$f.Length+' bytes   last written '+$f.LastWriteTime.ToString('HH:mm:ss'); $l=@(Get-Content -Path $p -Encoding $enc -Tail $n -ErrorAction SilentlyContinue); if($l.Count -eq 0){ '      (no line)' }; foreach($x in $l){ '      '+($x -replace '\b\d{1,3}(\.\d{1,3}){3}\b','[ip]') } } else { '   '+$p+' is NOT THERE' } }; '-- 1 processes --'; $py=@(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -and $_.CommandLine -like '*tt_bridge.py*' }); '   service processes: '+@($py | Where-Object { $_.CommandLine -like '* run*' }).Count+' supervisor, '+@($py | Where-Object { $_.CommandLine -like '* worker *' }).Count+' worker (1 and 1 is correct)'; $all=@(Get-Process terminal64 -ErrorAction SilentlyContinue); $mine=@($all | Where-Object { $_.Path -and $_.Path.ToLower().StartsWith($root) }); '   terminals running: '+$all.Count+'   from C:\SignalMeshTerminal: '+$mine.Count+' (1 is correct)'; foreach($m in $mine){ '      '+$m.Path+'   started '+$m.StartTime.ToString('HH:mm:ss')+'   window: '+$(if($m.MainWindowTitle){ $m.MainWindowTitle -replace '\b\d{1,3}(\.\d{1,3}){3}\b','[ip]' }else{ 'none' }) }; '-- 2 the service''s own logs (no password and no token is ever written there) --'; Show (Join-Path $b 'logs\supervisor.log') 12 'UTF8'; $wl=@(Get-ChildItem -Path (Join-Path $b 'logs') -Filter 'worker_*.log' -ErrorAction SilentlyContinue); if($wl.Count -eq 0){ '   no worker log is there' }; foreach($w in $wl){ Show $w.FullName 40 'UTF8' }; '-- 3 our terminal copies and their own journal --'; $dirs=@(Get-ChildItem -Path $ac -Directory -ErrorAction SilentlyContinue); if($dirs.Count -eq 0){ '   no terminal copy is in '+$ac }; foreach($d in $dirs){ '   copy '+$d.Name+':   terminal64.exe there '+(Test-Path (Join-Path $d.FullName 'terminal64.exe'))+'   accounts.dat there '+(Test-Path (Join-Path $d.FullName 'Config\accounts.dat')); $j=@(Get-ChildItem -Path (Join-Path $d.FullName 'logs') -Filter '*.log' -ErrorAction SilentlyContinue | Sort-Object LastWriteTime | Select-Object -Last 1); if($j.Count){ Show $j[0].FullName 30 'Unicode' } else { '   the copy has no journal yet' } }; "== W-TT15 done =="
```

### His W-TT15 paste (Windows box, 30 Dec 2026 00:12:47 UTC) — WORD FOR WORD — THE WORKER STANDS STILL, NO TERMINAL WAS EVER STARTED

```
W-TT15: READ-ONLY look at the execution service after the account was added (reads processes, the service's own logs and the journal of OUR terminal copy; writes nothing, starts nothing, stops nothing; addresses are printed as [ip]) ==
2026-12-30 00:12:47 UTC   01:12:47 on this box's own clock
-- 1 processes --
   service processes: 1 supervisor, 1 worker (1 and 1 is correct)
   terminals running: 4   from C:\SignalMeshTerminal: 0 (1 is correct)
-- 2 the service's own logs (no password and no token is ever written there) --
   supervisor.log   638 bytes   last written 00:57:37
      2026-12-30 00:44:08,984 INFO tt_bridge SignalMesh TT bridge 1.0.0 starting. Key fingerprint: 3da0 8589 f98c 2dad 1fa3 1b39 0167 2838
      2026-12-30 00:44:11,485 WARNING tt_bridge hello: key status is 'awaiting_confirmation'. No password is sealed to this bridge until an admin has compared this fingerprint on the Account Manager page:  3da0 8589 f98c 2dad 1fa3 1b39 0167 2838
      2026-12-30 00:54:33,700 INFO tt_bridge hello: bridge windows-box-1, key confirmed
      2026-12-30 00:57:37,864 INFO tt_bridge account 1: terminal folder made from the template
      2026-12-30 00:57:37,923 INFO tt_bridge account 1: worker started (credential revision 1)
   worker_1.log   0 bytes   last written 00:57:38
      (no line)
-- 3 our terminal copies and their own journal --
   copy 1:   terminal64.exe there True   accounts.dat there False
   the copy has no journal yet
== W-TT15 done ==
```

and his words after it: "you can take candel data from exiting brige from terminal".

Read back:
- **The worker has been alive for 15 minutes (23:57:38 to 00:12:47 UTC) and has done nothing:** its log was made
  (0 bytes) one second after it started and never written; **no terminal runs from our folder and the copy has no
  journal, so MetaTrader was never started**; the supervisor has no "worker ended" line. This is not a slow login
  (a login attempt ends by itself within about two minutes and writes a line either way). It stands still.
- Where: between the making of its log file and the start of the terminal. In `run_worker` that is: the lock, the
  thread that waits on its STDIN, `import MetaTrader5`, the platform client, `Worker._connect` up to
  `mt5.initialize`. In block W-TT11 the SAME `initialize`, called by the acceptance tool in its own process (no
  pipe on STDIN, no thread waiting on it), started the terminal in 9.2 s.
- **A SUSPICION, not a finding:** on Windows, while one thread waits in a read on a pipe that is the process's
  STDIN, another call on that same handle waits behind it; a package that sets up its own C runtime when it loads
  asks about the standard handles and would never return. The worker starts its STDIN thread BEFORE it imports
  MetaTrader5. The README's own list of things never tried on Windows names this thread (item 12). NOT PROVEN:
  no stack of the standing worker has been seen.
- His words about candles: the platform already has candles from the reporter's bridge, and the Trading
  Terminal's chart asks the execution service for its bars instead. Using the platform's own candles there is a
  possible change, NOT made (it does not give balance, positions or orders, which need the login that stands
  still). Recorded as his idea.
- Nothing changed by this window. The standing worker is left as it is (it holds the password in memory, has no
  terminal, sends nothing).

## BLOCK W-TT16 — Windows, A PROBE: where does a worker-like Python stand still? (filed 2026-12-30 00:16 UTC; against his W-TT15 paste)

One paste in the SECOND PowerShell window. It starts one small Python program that twice starts a child the way
the service starts a worker (a pipe on STDIN, a pipe on STDOUT, one line sent down first). Run B, the control:
nothing waits on STDIN. Run A, as the worker: a thread waits on STDIN first. Each child then says one word after
each step: `import numpy`, `import MetaTrader5`, `initialize` on a terminal path that does NOT exist (inside
`C:\SignalMeshTerminal\accept`; it must fail at once and starts nothing), END. A child that says nothing for 20 s
prints the Python stack of every thread and ends itself; the probe ends its own child after 30 s whatever happens.
No MetaTrader is started, no account, no password, no token, no call to the platform; nothing is written; the
service and its standing worker are not touched.
**How it reads:** B goes through and A stops = the suspicion is right, and the stack names the line. Both go
through = the suspicion is WRONG for these steps and the stop is later (the real `initialize`). B stops too = it
is not the STDIN thread.
**What it hides:** the probe travels as one base64 text inside the command (its plain text is below, word for
word); the child's stack goes to the window by STDERR; `initialize` on a path that does not exist does not
exercise the real start of a terminal; a stop inside C code shows only the Python line that called it.
**Tried on a stand-in** (PowerShell 7.4.6, Linux; the MetaTrader5 package replaced by two stand-ins; Windows NOT
tried): a package that loads (both runs go through, END) and a package that never returns when a thread exists
(run A: the stack after 20 s names the import line, exit code 1, RESULT says after which word it stopped).
The probe's plain text is in the section after this one.

```
"== W-TT16: a PROBE of this box's Python, to find where the worker stands still (starts two small Python programs of its own, each ended within 30 s; they import the MetaTrader5 package and ask it for a terminal at a path that does not exist; no MetaTrader is started, no account, no password, no platform; writes nothing, stops nothing but its own two programs) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; '-- 1 the probe (its text is in the record of the repository, word for word) --'; python -c "import base64;exec(base64.b64decode('aW1wb3J0IHN1YnByb2Nlc3MsIHN5cywgdGhyZWFkaW5nLCB0aW1lCkNISUxEID0gcicnJwppbXBvcnQgc3lzLCB0aHJlYWRpbmcsIGZhdWx0aGFuZGxlciwgdGltZQpmYXVsdGhhbmRsZXIuZHVtcF90cmFjZWJhY2tfbGF0ZXIoMjAsIGV4aXQ9VHJ1ZSwgZmlsZT1zeXMuc3RkZXJyKQpkZWYgc2F5KHMpOgogICAgc3lzLnN0ZG91dC53cml0ZShzICsgIlxuIik7IHN5cy5zdGRvdXQuZmx1c2goKQpzeXMuc3RkaW4ucmVhZGxpbmUoKQppZiBzeXMuYXJndlsxXSA9PSAiQSI6CiAgICB0aHJlYWRpbmcuVGhyZWFkKHRhcmdldD1zeXMuc3RkaW4ucmVhZCwgZGFlbW9uPVRydWUpLnN0YXJ0KCkKICAgIHRpbWUuc2xlZXAoMC41KQogICAgc2F5KCJhIHRocmVhZCBub3cgd2FpdHMgb24gc3RkaW4sIGFzIHRoZSB3b3JrZXIncyBkb2VzIikKZWxzZToKICAgIHNheSgibm8gdGhyZWFkIHdhaXRzIG9uIHN0ZGluIikKaW1wb3J0IG51bXB5CnNheSgibnVtcHkgaW1wb3J0ZWQgIiArIG51bXB5Ll9fdmVyc2lvbl9fKQppbXBvcnQgTWV0YVRyYWRlcjUgYXMgbXQ1CnNheSgiTWV0YVRyYWRlcjUgaW1wb3J0ZWQgIiArIHN0cihtdDUuX192ZXJzaW9uX18pKQpvayA9IG10NS5pbml0aWFsaXplKHBhdGg9c3lzLmFyZ3ZbMl0sIHBvcnRhYmxlPVRydWUsIHRpbWVvdXQ9NTAwMCkKc2F5KCJpbml0aWFsaXplIG9uIGEgcGF0aCB0aGF0IGRvZXMgbm90IGV4aXN0IHJldHVybmVkICIgKyBzdHIob2spICsgIiAiICsgc3RyKG10NS5sYXN0X2Vycm9yKCkpKQptdDUuc2h1dGRvd24oKQpmYXVsdGhhbmRsZXIuY2FuY2VsX2R1bXBfdHJhY2ViYWNrX2xhdGVyKCkKc2F5KCJFTkQiKQp0aW1lLnNsZWVwKDIpCicnJwpOT1BBVEggPSByIkM6XFNpZ25hbE1lc2hUZXJtaW5hbFxhY2NlcHRcbm9fc3VjaF9jb3B5XHRlcm1pbmFsNjQuZXhlIgpwcmludCgiICAgcHl0aG9uICIgKyBzeXMudmVyc2lvbi5zcGxpdCgpWzBdICsgIiBhdCAiICsgc3lzLmV4ZWN1dGFibGUpCmZvciBuYW1lLCB3b3JkcyBpbiAoKCJCIiwgInRoZSBDT05UUk9MOiBub3RoaW5nIHdhaXRzIG9uIHN0ZGluIiksICgiQSIsICJhcyB0aGUgd29ya2VyOiBhIHRocmVhZCB3YWl0cyBvbiBzdGRpbiB3aGlsZSB0aGUgcGFja2FnZXMgYXJlIGltcG9ydGVkIikpOgogICAgcHJpbnQoIiAgIC0tLSBydW4gIiArIG5hbWUgKyAiICgiICsgd29yZHMgKyAiKSAtLS0iKTsgc3lzLnN0ZG91dC5mbHVzaCgpCiAgICBwID0gc3VicHJvY2Vzcy5Qb3Blbihbc3lzLmV4ZWN1dGFibGUsICItYyIsIENISUxELCBuYW1lLCBOT1BBVEhdLCBzdGRpbj1zdWJwcm9jZXNzLlBJUEUsIHN0ZG91dD1zdWJwcm9jZXNzLlBJUEUsIHRleHQ9VHJ1ZSwgZW5jb2Rpbmc9InV0Zi04IikKICAgIHQwID0gdGltZS50aW1lKCk7IHAuc3RkaW4ud3JpdGUoInt9XG4iKTsgcC5zdGRpbi5mbHVzaCgpOyBzZWVuID0gW10KICAgIGRlZiByZWFkKHA9cCwgc2Vlbj1zZWVuLCB0MD10MCk6CiAgICAgICAgZm9yIGxpbmUgaW4gcC5zdGRvdXQ6CiAgICAgICAgICAgIHNlZW4uYXBwZW5kKGxpbmUuc3RyaXAoKSk7IHByaW50KCIgICAgICAlNS4xZiBzICAlcyIgJSAodGltZS50aW1lKCkgLSB0MCwgbGluZS5zdHJpcCgpKSk7IHN5cy5zdGRvdXQuZmx1c2goKQogICAgICAgICAgICBpZiBsaW5lLnN0cmlwKCkgPT0gIkVORCI6CiAgICAgICAgICAgICAgICBwLnN0ZGluLmNsb3NlKCkKICAgIHRoID0gdGhyZWFkaW5nLlRocmVhZCh0YXJnZXQ9cmVhZCwgZGFlbW9uPVRydWUpOyB0aC5zdGFydCgpCiAgICB0cnk6CiAgICAgICAgY29kZSA9IHAud2FpdCh0aW1lb3V0PTMwKTsgaG93ID0gImVuZGVkIGJ5IGl0c2VsZiIKICAgIGV4Y2VwdCBzdWJwcm9jZXNzLlRpbWVvdXRFeHBpcmVkOgogICAgICAgIHAua2lsbCgpOyBjb2RlID0gcC53YWl0KCk7IGhvdyA9ICJLSUxMRUQgYnkgdGhpcyBwcm9iZSBhZnRlciAzMCBzICh0aGUgcHJvYmUncyBvd24gY2hpbGQsIG5vdGhpbmcgZWxzZSkiCiAgICB0aC5qb2luKHRpbWVvdXQ9MykKICAgIGxhc3QgPSBzZWVuWy0xXSBpZiBzZWVuIGVsc2UgIm5vdGhpbmciCiAgICBwcmludCgiICAgICAgcnVuICVzICVzIGFmdGVyICUuMWYgcyB3aXRoIGNvZGUgJXM7IGl0cyBsYXN0IHdvcmQ6ICVzIiAlIChuYW1lLCBob3csIHRpbWUudGltZSgpIC0gdDAsIGNvZGUsIGxhc3QpKQogICAgcHJpbnQoIiAgICAgIHJ1biAlcyBSRVNVTFQ6ICVzIiAlIChuYW1lLCAid2VudCB0aHJvdWdoIiBpZiAiRU5EIiBpbiBzZWVuIGVsc2UgIlNUT1BQRUQgYWZ0ZXI6ICIgKyBsYXN0KSk7IHN5cy5zdGRvdXQuZmx1c2goKQo='))"; '   the probe ended with code '+$LASTEXITCODE; '-- 2 afterwards --'; $root='c:\signalmeshterminal\'; $py=@(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -and $_.CommandLine -like '*tt_bridge.py*' }); '   service processes: '+@($py | Where-Object { $_.CommandLine -like '* run*' }).Count+' supervisor, '+@($py | Where-Object { $_.CommandLine -like '* worker *' }).Count+' worker (not touched)'; $all=@(Get-Process terminal64 -ErrorAction SilentlyContinue); '   terminals running: '+$all.Count+'   from C:\SignalMeshTerminal: '+@($all | Where-Object { $_.Path -and $_.Path.ToLower().StartsWith($root) }).Count+'   folder accept\no_such_copy there: '+(Test-Path 'C:\SignalMeshTerminal\accept\no_such_copy'); "== W-TT16 done =="
```

### The probe of block W-TT16, word for word (what the base64 text in its command holds)

```python
import subprocess, sys, threading, time
CHILD = r'''
import sys, threading, faulthandler, time
faulthandler.dump_traceback_later(20, exit=True, file=sys.stderr)
def say(s):
    sys.stdout.write(s + "\n"); sys.stdout.flush()
sys.stdin.readline()
if sys.argv[1] == "A":
    threading.Thread(target=sys.stdin.read, daemon=True).start()
    time.sleep(0.5)
    say("a thread now waits on stdin, as the worker's does")
else:
    say("no thread waits on stdin")
import numpy
say("numpy imported " + numpy.__version__)
import MetaTrader5 as mt5
say("MetaTrader5 imported " + str(mt5.__version__))
ok = mt5.initialize(path=sys.argv[2], portable=True, timeout=5000)
say("initialize on a path that does not exist returned " + str(ok) + " " + str(mt5.last_error()))
mt5.shutdown()
faulthandler.cancel_dump_traceback_later()
say("END")
time.sleep(2)
'''
NOPATH = r"C:\SignalMeshTerminal\accept\no_such_copy\terminal64.exe"
print("   python " + sys.version.split()[0] + " at " + sys.executable)
for name, words in (("B", "the CONTROL: nothing waits on stdin"), ("A", "as the worker: a thread waits on stdin while the packages are imported")):
    print("   --- run " + name + " (" + words + ") ---"); sys.stdout.flush()
    p = subprocess.Popen([sys.executable, "-c", CHILD, name, NOPATH], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    t0 = time.time(); p.stdin.write("{}\n"); p.stdin.flush(); seen = []
    def read(p=p, seen=seen, t0=t0):
        for line in p.stdout:
            seen.append(line.strip()); print("      %5.1f s  %s" % (time.time() - t0, line.strip())); sys.stdout.flush()
            if line.strip() == "END":
                p.stdin.close()
    th = threading.Thread(target=read, daemon=True); th.start()
    try:
        code = p.wait(timeout=30); how = "ended by itself"
    except subprocess.TimeoutExpired:
        p.kill(); code = p.wait(); how = "KILLED by this probe after 30 s (the probe's own child, nothing else)"
    th.join(timeout=3)
    last = seen[-1] if seen else "nothing"
    print("      run %s %s after %.1f s with code %s; its last word: %s" % (name, how, time.time() - t0, code, last))
    print("      run %s RESULT: %s" % (name, "went through" if "END" in seen else "STOPPED after: " + last)); sys.stdout.flush()
```

### His W-TT16 paste (Windows box, 30 Dec 2026 00:27:44 UTC) — WORD FOR WORD — THE CAUSE IS PROVEN

His words before it: "we can not take this login information to our main terminal or main terminal only for
analysis? so what is future plan? Maybe we making something twin?"

```
== W-TT16: a PROBE of this box's Python, to find where the worker stands still (starts two small Python programs of its own, each ended within 30 s; they import the MetaTrader5 package and ask it for a terminal at a path that does not exist; no MetaTrader is started, no account, no password, no platform; writes nothing, stops nothing but its own two programs) ==
2026-12-30 00:27:44 UTC (this box)
-- 1 the probe (its text is in the record of the repository, word for word) --
   python 3.11.9 at C:\Program Files\Python311\python.exe
   --- run B (the CONTROL: nothing waits on stdin) ---
        0.2 s  no thread waits on stdin
        0.9 s  numpy imported 2.4.4
        0.9 s  MetaTrader5 imported 5.0.5735
        0.9 s  initialize on a path that does not exist returned False (-10003, "IPC initialize failed, Process create failed 'C:\\SignalMeshTerminal\\accept\\no_such_copy\\terminal64.exe'")
        0.9 s  END
      run B ended by itself after 3.0 s with code 0; its last word: END
      run B RESULT: went through
   --- run A (as the worker: a thread waits on stdin while the packages are imported) ---
        0.6 s  a thread now waits on stdin, as the worker's does
Timeout (0:00:20)!
Thread 0x000019cc (most recent call first):
  File "C:\Program Files\Python311\Lib\threading.py", line 982 in run
  File "C:\Program Files\Python311\Lib\threading.py", line 1045 in _bootstrap_inner
  File "C:\Program Files\Python311\Lib\threading.py", line 1002 in _bootstrap

Thread 0x00001bac (most recent call first):
  File "<frozen importlib._bootstrap>", line 241 in _call_with_frames_removed
  File "<frozen importlib._bootstrap_external>", line 1233 in create_module
  File "<frozen importlib._bootstrap>", line 573 in module_from_spec
  File "<frozen importlib._bootstrap>", line 676 in _load_unlocked
  File "<frozen importlib._bootstrap>", line 1147 in _find_and_load_unlocked
  File "<frozen importlib._bootstrap>", line 1176 in _find_and_load
  File "<frozen importlib._bootstrap>", line 241 in _call_with_frames_removed
  File "<frozen importlib._bootstrap>", line 1232 in _handle_fromlist
  File "C:\Users\Administrator\AppData\Roaming\Python\Python311\site-packages\numpy\_core\multiarray.py", line 11 in <module>
  File "<frozen importlib._bootstrap>", line 241 in _call_with_frames_removed
  File "<frozen importlib._bootstrap_external>", line 940 in exec_module
  File "<frozen importlib._bootstrap>", line 690 in _load_unlocked
  File "<frozen importlib._bootstrap>", line 1147 in _find_and_load_unlocked
  File "<frozen importlib._bootstrap>", line 1176 in _find_and_load
  File "<frozen importlib._bootstrap>", line 241 in _call_with_frames_removed
  File "<frozen importlib._bootstrap>", line 1232 in _handle_fromlist
  File "C:\Users\Administrator\AppData\Roaming\Python\Python311\site-packages\numpy\_core\__init__.py", line 24 in <module>
  File "<frozen importlib._bootstrap>", line 241 in _call_with_frames_removed
  File "<frozen importlib._bootstrap_external>", line 940 in exec_module
  File "<frozen importlib._bootstrap>", line 690 in _load_unlocked
  File "<frozen importlib._bootstrap>", line 1147 in _find_and_load_unlocked
  File "<frozen importlib._bootstrap>", line 1176 in _find_and_load
  File "<frozen importlib._bootstrap>", line 241 in _call_with_frames_removed
  File "<frozen importlib._bootstrap>", line 1126 in _find_and_load_unlocked
  File "<frozen importlib._bootstrap>", line 1176 in _find_and_load
  File "C:\Users\Administrator\AppData\Roaming\Python\Python311\site-packages\numpy\__config__.py", line 4 in <module>
  File "<frozen importlib._bootstrap>", line 241 in _call_with_frames_removed
  File "<frozen importlib._bootstrap_external>", line 940 in exec_module
  File "<frozen importlib._bootstrap>", line 690 in _load_unlocked
  File "<frozen importlib._bootstrap>", line 1147 in _find_and_load_unlocked
  File "<frozen importlib._bootstrap>", line 1176 in _find_and_load
  File "C:\Users\Administrator\AppData\Roaming\Python\Python311\site-packages\numpy\__init__.py", line 125 in <module>
  File "<frozen importlib._bootstrap>", line 241 in _call_with_frames_removed
  File "<frozen importlib._bootstrap_external>", line 940 in exec_module
  File "<frozen importlib._bootstrap>", line 690 in _load_unlocked
  File "<frozen importlib._bootstrap>", line 1147 in _find_and_load_unlocked
  File "<frozen importlib._bootstrap>", line 1176 in _find_and_load
  File "<string>", line 13 in <module>
      run A KILLED by this probe after 30 s (the probe's own child, nothing else) after 30.0 s with code 1; its last word: a thread now waits on stdin, as the worker's does
      run A RESULT: STOPPED after: a thread now waits on stdin, as the worker's does
   the probe ended with code 0
-- 2 afterwards --
   service processes: 1 supervisor, 1 worker (not touched)
   terminals running: 4   from C:\SignalMeshTerminal: 0   folder accept\no_such_copy there: False
== W-TT16 done ==
```

Read back — **THE CAUSE, PROVEN ON THE BOX:**
- Run B (nothing waits on STDIN): numpy and MetaTrader5 load in 0.9 s; `initialize` on a path that does not exist
  fails at once with -10003, as it must. Went through.
- Run A (a thread waits on STDIN, as the worker's does): **it never gets past `import numpy`.** The stack: the main
  thread stands in `create_module`, which is Python loading a compiled module (numpy's `_multiarray_umath`), called
  from `numpy\_core\multiarray.py` line 11; the other thread stands in its read of STDIN. So a load of compiled
  code waits for ever behind a read that is pending on the STDIN pipe. `import MetaTrader5` begins with numpy.
- The worker in the service does exactly run A: `run_worker` starts `watch_stdin` (a thread in `sys.stdin.read()`)
  and THEN imports MetaTrader5. Its log is empty because it never returned from that import. The acceptance tool
  has no such thread, which is why W-TT11 passed and the service does not.
- Also seen: even the stack printer's own exit did not end run A (the probe had to end it at 30 s). A worker in
  this state cannot end itself.
- **Why no test caught it:** every test of the service runs on Linux, where a pending read blocks nothing; the
  README's list of things never tried on Windows named this thread (item 12).
- **The fix, NOT made yet:** on Windows the worker must never wait in a read on STDIN. It ASKS about the pipe
  twice a second (`PeekNamedPipe`: returns at once, leaves nothing pending) and stops when the pipe is closed.
  Before it goes into a release it is tried on the box by block W-TT17: the same function, word for word.
- Python on the box: 3.11.9, numpy 2.4.4, MetaTrader5 5.0.5735.

His question, answered in the chat: the main Terminal is the analysis screen today; the Trading Terminal is one
login service and one set of account data, not a second engine; the same account data CAN be shown in the main
Terminal (the TRADE button of pull request 83 is the first link) and that is the recommended direction, his to
decide, after the login works. NOT built.

## BLOCK W-TT17 — Windows, A PROBE OF THE FIX (filed 2026-12-30 00:31 UTC; against his W-TT16 paste)

One paste in the SECOND PowerShell window. It starts ONE child the way the service starts a worker (pipes on STDIN
and STDOUT, one line sent first). The child runs the new watcher — the function `watch_supervisor` exactly as it
is to go into `tt_bridge.py` — then imports numpy and MetaTrader5, asks for a terminal at a path that does not
exist, says whether "stop" was seen while the pipe is still open (must be False), and says READY. Three seconds
later the probe closes the pipe, as the supervisor does to stop a worker; the child must notice within about a
second and end by itself. No MetaTrader is started, no account, no password, no call to the platform; nothing is
written; the service and its standing worker are not touched.
**Correct output:** the words after each step within about a second; `False (False is correct)`; `READY`; the
pipe closed; `the closed pipe was noticed: True`; `noticed 0.x s after the pipe was closed`; `run C RESULT: THE
FIX WORKS HERE`.
**What it hides:** the probe travels compressed and coded inside the command (plain text in the next section);
a path that does not exist does not exercise the real start of a terminal; it proves the watcher, not the whole
worker (that is proven when the account shows its state).
**Tried on a stand-in** (Linux, where the watcher takes its other branch, the read: went through, noticed at
once). The Windows branch was run here with a stand-in for `PeekNamedPipe`: a closed pipe sets stop without an
error; any other failure sets stop and reports; an open pipe does not set stop; STDIN is never read. The real
`PeekNamedPipe` on a real pipe: NOT tried, that is what this block is for.

```
"== W-TT17: a PROBE of the FIX on this box's Python (starts one small Python program of its own, ended within 45 s; it imports the MetaTrader5 package and asks it for a terminal at a path that does not exist; no MetaTrader is started, no account, no password, no platform; writes nothing, stops nothing but its own program) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; '-- 1 the probe (its text is in the record of the repository, word for word) --'; python -c "import base64,zlib;exec(zlib.decompress(base64.b64decode('eNqdV21v47gR/u5fwaoIIl0dwdnbHFoHLpBNfE2wuThIfEiLJNDSMm2rlklBpKO41/vv9wxJyXLiXA/1h6yW5LzwmZlnhtmqUKVhej0pSpUKrbtMb/DHLErBp5mc4zNbic755dX1BRuw8vDwsDMr1YolyWxt1qVIEpY5JVxKZbjJlNQdv6T26JvxdW4WXE5zUXrtVqHZFNivlZ3JTZed8zznkxwHWjLxdL0qElPyVEx4ukxybkQZfup1mXjNzGBcrgWMZLkYwHKszVSUZdSZihnTfBPqqN9h+Pk9tTZxVWZGhJr9hQVPMohO23uzfK0XYdTxS5mM6R55JgUWb8/uhjfj5HZ0fZ3cA5xefNLpWEtJkRUiKYRYhlaqT/eJ2NHfmys9Pj53afHZuRMEwZlesodMTlWlGZ/AOEATjBSxh6vx5ejnMfMYssz02S2U3/CVmN7SiVIgFhKCwFymArGYslzwF6EZgrIgoUJIEo5hypr0QCdVJnmRtZdW+iUtjV1xmONubi2eC5MoPXPL7m4xYS1VGEVWwnnCcr6aTHm/Vh/vuBs6+S7rRR6wipt0keh1IcqXTKsSqlXR36ZNPHwR0iCZGjS77LsuqxxefTZRKmf/ZTdKkrP0T9d68+5HMem/j8IbWVaoPE+gd5YrQDpgO6H+QLWSCVJNlW31X7gWw9dUFFQWsEXa3xizaUEfTSbcC8O+EQDfWLUQ0ubBFhqW5kojroiqZpUql6I81Ox+fHF1w44Y9qeZ0P1t8vjjkw3SRot8RjsSSCrGrUGngknxgr9Iuzx7sdoh7igB38AAxkqhCxR3hpuxGQxlJu5YFSPZZO7NyAeNrfgGYc0gKRm3qQuEnJ8xe1ggaeplqPbJSSesNfIcBQ2XNgz5C89SYOq2hStgJFOdnmQGNxTIc2hDmlD6c1aAHvhcOI1a4Mi6IBCYqiQ7Z+VaEvswrrHIEOgp6kcv29WnDTTxctqqBUD7zdeJBBFtvnnkXN6LKQtJsIZjol677PseuxAp+9T79EMfbnnAOQFtcTw+YatMro0AUZJ7uZpbg2JVGOT5T8LwccmnTZDgVWnENIrZvWosAcSz+6/Di7fcYaqM+AD3TxWhI7UB5jE789uETWqp29qcEB5LXMOpQVhcLjin+4zytiUDtcL63MrPuWKrtTZEPIRxXKe1o5hZXbTk8TbtbSb6jQH6RiwpvoMBC6RpJEljXfKNlCk3/Z2C3PJ0GDUbwhYha2pxV6TgWne28qqIkS4taRfczjtz8IkI5f1VaqrBXd72gq3WyhaBRZFMZjqxVt9raXnSOEg5Hzqacrv+hl9KtRSSWHZoyajTviP7A78/7+WbqY0y0qFLFIP7znHfzj5kqZ6wtgMS2gY3pgyx3mUBQmiJMuh6AvzTgB33/martiZRMkHIWFi9X3RmwIZ3d6O75Mvd6OvwJrm9uh129pEwmXK4tMLZoW+oeNNWsLNdGduvECUGpwdv+xKopZzrgW1PXdZMBVGXLSu780tQexD0fRNkuACNHsHD2fj80vnPAowbmHhEKKI4SSjZMUhhAmE1OPaEBmYNdnuQi6Jfu2zKxUpJO/hEseUGuhCYLda5EEWIsQQDDDnAa26WqiK2uPdVbu/wlikoGnR4O0FYZptlr1EQddoU6JTbTz9CIF3IfbuE64G0NDIjSRq5LaedUL6szIlT0l7fUUVI4NSOsqijqMBoOZOZycCo/xFhwc3Cjn6Ix8vj8TM189JQO/azIUGDWw9Oer2eB2YrTi2GOodZOJqbKjdC0XAJTmtYvvZJLSMbtraPOdfGZyEi1KElvVhjoKxk6A3aRAR3Sk8CuyWHfm7JGTWgTUZ9D/2x39jYYQtnPvyR59oKpKosRWooRtbS3fDs4l/4z1zRHLOljuNP0e5YDUJPRZ7sna69LvLSs4H1r+IWG6TNdOsdDHmfCO59Lg1vLvBJL4mb0e3Z+JLeFcF5/+k+m0ue/yT0YixKdESeP/GUWOVJKtQgCjFVxebJ+M0fPsfiVQSdosxQwwFR3MYsED/rCRLAZ0qsixwXjh57z9YvRLU+Afl0bXMjaqk5OjqixoURoc74fqsHHuq6ilrDgqsgKpl6GqDCyYAElH3wpiAm2j684lsKcvi46xZq/ihFtdv3F4re4vXs5+BBWxpEaJcps9+tG/Fav4yETBUR3SBYm9nRXxEI0yNKJL6gPyGcLfxbx72Mgl9+de+ietlf4NQl8IA9Pp/WaUH/sQO9a7+uCdCMQ08mmgQLj0Kr60OIdrFRZkWtNuYFzYRhRXabyOB3cBIf4ymHDx2wA0Ro6zjGX4NnYBXtx7vVjyo7WbjS2G23Ld78frfr7vci9IPyRGzncj95gWS7RG5v2qllFKNsKTbTYLT3Lv/jIvRzuNdotRS04mXPvAHANQpdZWbxu3UdRDar3W7/Y0D8cXbgcOEzVOkWClLoVOy5p9tAdX5wXVBxu2XvNmj63m2Bpzi7bYP1tIakpweXJ7+6BXw+wfGFohQMgB/8b55JQccPNq1iGjux4WuRlTUaRbwEQ1Pa7prYKv56dX2NuRya7ZPNJYsD6PMJsNqm0KF7mqRoCbhU3XYFmD0KAEP8b5XJxnekJzUaIhHUy+PR8TMF1pYkSWBwdvJtgqRR1hLbQR0iHy/KA3eBA33qHiGkG8kJZveVtqB8fl9uJNW1xyPqMopIwFI8lbt1x77G5Cb8w0nXZxRJpB4xR1XriT5Q9H/1Utsv91ugbv/eSmt4eye2D+G74f3P1+MGvGB8OWQ/Xv2TPYzuMHddDu+GfVZh+KTMVuv5wj1af68S7SBN+Lrw3ozG7B+j0UXfRdI1YBeGvWX0G9SMWu8=')))"; '   the probe ended with code '+$LASTEXITCODE; '-- 2 afterwards --'; $root='c:\signalmeshterminal\'; $py=@(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -and $_.CommandLine -like '*tt_bridge.py*' }); '   service processes: '+@($py | Where-Object { $_.CommandLine -like '* run*' }).Count+' supervisor, '+@($py | Where-Object { $_.CommandLine -like '* worker *' }).Count+' worker (not touched)'; $all=@(Get-Process terminal64 -ErrorAction SilentlyContinue); '   terminals running: '+$all.Count+'   from C:\SignalMeshTerminal: '+@($all | Where-Object { $_.Path -and $_.Path.ToLower().StartsWith($root) }).Count; "== W-TT17 done =="
```

### The probe of block W-TT17, word for word (what the coded text in its command holds, once decoded and unpacked)

```python
import subprocess, sys, threading, time
CHILD = r'''
from __future__ import annotations
import os, sys, threading, faulthandler, time
from typing import Any, Callable
faulthandler.dump_traceback_later(20, exit=True, file=sys.stderr)
def say(s):
    sys.stdout.write(s + "\n"); sys.stdout.flush()
sys.stdin.readline()
PARENT_POLL_S = 0.5


def _pipe_peek(stdin: Any) -> Callable[[], Any]:
    """Ask Windows about the pipe WITHOUT reading it: PeekNamedPipe returns at once and leaves nothing pending."""
    import _winapi
    import msvcrt
    handle = msvcrt.get_osfhandle(stdin.fileno())
    return lambda: _winapi.PeekNamedPipe(handle, 0)


def watch_supervisor(stop: threading.Event, stdin: Any, *, windows: bool | None = None,
                     peek: Callable[[], Any] | None = None, poll_s: float = PARENT_POLL_S,
                     on_error: Callable[[BaseException], None] | None = None) -> None:
    """Set `stop` when the supervisor closes this worker's STDIN - or dies: the pipe closes by itself then, so a
    worker never outlives the process that is responsible for it.

    On Windows NO thread may wait in a read on STDIN. While a read is pending on that pipe, every other call on the
    same handle waits behind it, and a package that sets up its own C runtime as it loads asks about the standard
    handles: `import numpy` never returned (the Windows box, 30 Dec 2026: a worker alive for 15 minutes, its log
    empty, MetaTrader never started). So Windows is ASKED about the pipe twice a second instead. A pipe that cannot
    be asked about ends the worker: one that cannot see its supervisor go must not run.
    """
    if windows is None:
        windows = os.name == "nt"
    if not windows:
        try:
            stdin.read()
        except Exception:
            pass
        stop.set()
        return
    try:
        if peek is None:
            peek = _pipe_peek(stdin)
        while not stop.is_set():
            peek()
            stop.wait(poll_s)
    except BrokenPipeError:
        pass                                    # the supervisor closed its end, or is gone
    except Exception as exc:
        if getattr(exc, "winerror", None) != 109 and on_error is not None:     # 109 = ERROR_BROKEN_PIPE
            on_error(exc)
    stop.set()

stop = threading.Event()
threading.Thread(target=watch_supervisor, args=(stop, sys.stdin), kwargs={"on_error": lambda e: say("WATCH ERROR " + type(e).__name__ + " winerror " + str(getattr(e, "winerror", None)))}, daemon=True).start()
time.sleep(0.5)
say("a thread now ASKS about stdin twice a second and reads nothing (the fix)")
import numpy
say("numpy imported " + numpy.__version__)
import MetaTrader5 as mt5
say("MetaTrader5 imported " + str(mt5.__version__))
ok = mt5.initialize(path=sys.argv[1], portable=True, timeout=5000)
say("initialize on a path that does not exist returned " + str(ok) + " " + str(mt5.last_error()))
mt5.shutdown()
say("stop seen while the supervisor's pipe is still open: " + str(stop.is_set()) + " (False is correct)")
say("READY")
got = stop.wait(12)
faulthandler.cancel_dump_traceback_later()
say("the closed pipe was noticed: " + str(got) + " (True is correct)")
say("END")
'''
NOPATH = r"C:\SignalMeshTerminal\accept\no_such_copy\terminal64.exe"
print("   python " + sys.version.split()[0] + " at " + sys.executable)
print("   --- run C (the fix: the worker's thread asks about stdin and never reads it) ---"); sys.stdout.flush()
p = subprocess.Popen([sys.executable, "-c", CHILD, NOPATH], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
t0 = time.time(); p.stdin.write("{}\n"); p.stdin.flush(); seen = []; closed = []
def read():
    for line in p.stdout:
        w = line.strip(); seen.append(w); print("      %5.1f s  %s" % (time.time() - t0, w)); sys.stdout.flush()
        if w == "READY":
            time.sleep(3)
            print("      %5.1f s  (the probe closes the pipe now, as the supervisor does to stop a worker)" % (time.time() - t0)); sys.stdout.flush()
            closed.append(time.time()); p.stdin.close()
        if w.startswith("the closed pipe was noticed") and closed:
            print("      noticed %.1f s after the pipe was closed" % (time.time() - closed[0])); sys.stdout.flush()
th = threading.Thread(target=read, daemon=True); th.start()
try:
    code = p.wait(timeout=45); how = "ended by itself"
except subprocess.TimeoutExpired:
    p.kill(); code = p.wait(); how = "KILLED by this probe after 45 s (the probe's own child, nothing else)"
th.join(timeout=3)
last = seen[-1] if seen else "nothing"
print("      run C %s after %.1f s with code %s; its last word: %s" % (how, time.time() - t0, code, last))
good = "END" in seen and any(w.startswith("the closed pipe was noticed: True") for w in seen) and any(w.startswith("stop seen while the supervisor's pipe is still open: False") for w in seen) and not any(w.startswith("WATCH ERROR") for w in seen)
print("      run C RESULT: %s" % ("THE FIX WORKS HERE: went through, and the closed pipe was noticed" if good else "NOT GOOD: after: " + last)); sys.stdout.flush()
```

### His W-TT17 paste (Windows box, 30 Dec 2026 00:42:16 UTC) — WORD FOR WORD — THE FIX WORKS ON THE BOX

```
== W-TT17: a PROBE of the FIX on this box's Python (starts one small Python program of its own, ended within 45 s; it imports the MetaTrader5 package and asks it for a terminal at a path that does not exist; no MetaTrader is started, no account, no password, no platform; writes nothing, stops nothing but its own program) ==
2026-12-30 00:42:16 UTC (this box)
-- 1 the probe (its text is in the record of the repository, word for word) --
   python 3.11.9 at C:\Program Files\Python311\python.exe
   --- run C (the fix: the worker's thread asks about stdin and never reads it) ---
        0.7 s  a thread now ASKS about stdin twice a second and reads nothing (the fix)
        1.3 s  numpy imported 2.4.4
        1.3 s  MetaTrader5 imported 5.0.5735
        1.3 s  initialize on a path that does not exist returned False (-10003, "IPC initialize failed, Process create failed 'C:\\SignalMeshTerminal\\accept\\no_such_copy\\terminal64.exe'")
        1.3 s  stop seen while the supervisor's pipe is still open: False (False is correct)
        1.3 s  READY
        4.3 s  (the probe closes the pipe now, as the supervisor does to stop a worker)
        4.7 s  the closed pipe was noticed: True (True is correct)
      noticed 0.4 s after the pipe was closed
        4.7 s  END
      run C ended by itself after 4.8 s with code 0; its last word: END
      run C RESULT: THE FIX WORKS HERE: went through, and the closed pipe was noticed
   the probe ended with code 0
-- 2 afterwards --
   service processes: 1 supervisor, 1 worker (not touched)
   terminals running: 4   from C:\SignalMeshTerminal: 0
== W-TT17 done ==
```

His words after it: "that is our target thanks" — quoting this window's sentence "The same account data can be shown
inside the main Terminal, so you work in one place. That is the direction I recommend." — "Noted for plan."

Read back:
- With the new watcher running, numpy and MetaTrader5 loaded in 1.3 s (run A of W-TT16 never got past numpy);
  "stop" was not seen while the pipe was open; the closed pipe was noticed 0.4 s after it was closed; the child
  ended by itself with code 0. **The watcher is proven on the box. The whole worker beside a real MetaTrader is
  NOT.**
- The standing worker of the 5.308 service is still there (1 supervisor, 1 worker), untouched.
- **His decision, recorded:** the account data inside the MAIN Terminal, one place to work, is the target. NOT
  built. It is in the guard's section 3.
- Done on this: release 5.309 (`tt_bridge.watch_supervisor`, six tests, the changelog). A draft, in pull request
  237 with the records since 5.308. Nothing merged, nothing on a box.

## BLOCK U20 — WRITES (filed 2026-12-30 00:51 UTC; for 5.309; NOT to be handed before an S0 paste of the same hour and his word "merge")

Linux box `vmi3221804`. Updates the box to 5.309: pulls, builds `app` and `sweeper`, starts both, waits four minutes,
then reads. 5.309 changes ONE file that only the Windows box runs (`tt_bridge.py`) and documents: no page, table,
switch or setting changes, and the platform's own behaviour is the same. The restart is needed because the platform
serves that file, with its hash, from its image. It does NOT touch cryptohunter, stockhunter, the database, the
Windows box or any MetaTrader. **While app restarts, the execution service on the Windows box cannot reach the
platform; it waits and asks again by itself** (its window shows `platform: ...` lines for that time). It stops
before anything is built when the branch is not `claude/quirky-davinci-8wvfxd`, when the running version is neither
5.308 nor 5.309, or when the pull does not bring 5.309 (so: run before the merge, it changes nothing). Part 2 is
read-only. It is U19's line with the two version numbers moved and two phrases of part 2 changed, because the box
is no longer as it was: the page switch is ON by his click and there is one service and one account, and an update
changes none of that (`CLAUDE.md` said "both OFF after an update" until 29 Dec; that was never what the code does).
Tried on a stand-in at 00:51 UTC (fake docker / git / sleep / df; part 2 for real against the 5.309 tree on a
sqlite file with the page switch ON, one service and one account, the real app answering on port 8000): the good
path, a wrong branch, a box on 5.307, a pull that did not bring 5.309, a pull that fails, a build that fails — in
the five wrong cases nothing was started — and a second run on a box already on 5.309. NOT tried: Postgres for
part 2, a real build, a real restart. What it hides: `cut -c1-330` shortens a long line; `tail -n 22` would show
only the end of a Python error; Traceback is a count of six minutes.
**Correct output:** `app 5.309  sweeper 5.309`; both containers Up; tables 9 of 9; `trading_terminal ON`,
`trading_terminal_execution OFF`; rows 1 1 0; the four pages 302 or 303; the files line reads
`tt-bridge.py 01aad078bee7` (the other four as in U19: `0a46610acb13`, `efeeccae2987`, `c4cf301ff761`,
`0c33071a62c6`); Traceback 0 and 0; the last line `== U20 done ==`.

```bash
cd /srv/brotherbot && echo "== U20: update the box to 5.309 (RESTARTS app and sweeper; cryptohunter and stockhunter are not touched; the two switches of the Trading Terminal are not changed) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.308" ] || [ "$v" = "5.309" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.309"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --" ; docker compose exec -T app python -c $'import urllib.request, urllib.error\nfrom sqlalchemy import func, inspect\nfrom app.database import SessionLocal, engine\nfrom app.models.tt import TTAccount, TTBridge, TTCommand\nfrom app.services.tt import core\nnames = sorted(t for t in inspect(engine).get_table_names() if t.startswith("tt_"))\nprint("  tables:", len(names), "of 9 |", " ".join(names))\ndb = SessionLocal()\ntry:\n    f = core.flags(db)\n    print("  switches: trading_terminal", "ON" if f["module"] else "OFF", "| trading_terminal_execution", "ON" if f["execution"] else "OFF", "| the pages ON and order sending OFF is correct: an update changes neither")\n    print("  rows: execution services", db.query(func.count(TTBridge.id)).scalar(), "| accounts", db.query(func.count(TTAccount.id)).scalar(), "| commands", db.query(func.count(TTCommand.id)).scalar(), "| 1 1 0 is correct today")\nfinally:\n    db.close()\nclass N(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\no = urllib.request.build_opener(N)\nout = []\nfor p in ("/trading-terminal", "/trading-terminal/accounts", "/trading-terminal/strategies", "/trading-terminal/state.json"):\n    try:\n        c = o.open("http://127.0.0.1:8000" + p, timeout=15).status\n    except urllib.error.HTTPError as e:\n        c = e.code\n    except Exception as e:\n        c = type(e).__name__\n    out.append(p + " " + str(c))\nprint("  without a login (302 or 303 = sent to the login page; 404 = the route is not there):", " | ".join(out))\ndl = []\nfor n in ("tt-accept.py", "tt-bridge.py", "tt-bridge-core.py", "tt-fake-mt5.py", "tt-requirements.txt"):\n    try:\n        h = o.open("http://127.0.0.1:8000/downloads/" + n + ".sha256", timeout=15).read().decode().strip()\n    except Exception as e:\n        h = type(e).__name__\n    dl.append(n + " " + (h[:12] if len(h) == 64 else "NOT SERVED (" + h[:20] + ")"))\nprint("  files for the Windows box, each with its hash:", " | ".join(dl))\nimport fastapi, starlette\nprint("  web framework in this build: fastapi", fastapi.__version__, "starlette", starlette.__version__)' < /dev/null 2>&1 | cut -c1-330 | tail -n 22 ; echo "Traceback lines since the restart: app $(docker compose logs --since 6m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 6m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== U20 done ==" ; }
```

### His S0 paste before the merge (Linux box, 30 Dec 2026 01:08:32 UTC) — WORD FOR WORD

He pasted it twice: the first time without its first three lines, the second time whole. The whole one:

```
== S0: the live state a new window starts from (READ-ONLY) ==
box clock 2026-12-30 01:08:32 UTC
branch claude/quirky-davinci-8wvfxd  head c893296
app 5.308  sweeper 5.308
-- 1 the containers --
app  Up 4 hours (healthy)
cryptohunter  Up 2 days
db  Up 13 days (healthy)
redis  Up 13 days
stockhunter  Up 3 days
sweeper  Up 4 hours
-- 2 the platform's watchers that are not GREEN --
shared_signal_ids · AMBER · 12-30 01:08 UTC · last 7 days: 3 sender id(s) named more than one signal, each kept as its own row (identity-v1: one signal = arm + id + symbol) · e.g. PB-BUY-20261227133000, PB-SELL-20261228194500, SS-SELL-20261228103
mt5_outside_witness · RED · 12-30 01:08 UTC · DIFFERENCES FOUND — MT5 52834417: DIFFERENCES FOUND — DIFFERENCES FOUND: 3 of 310 series differ · 310 series (307 MATCH, 3 DIFFERENCES, 0 NOT COMPARED), 265088 bars compared, 265078 identical, MISSING
watcher rows: 20   GREEN 18   newest run 12-30 01:08 UTC
-- 3 the newest three comparisons of MT5 against the platform --
received (UTC) | login | series | differ | compared | missing | extra | different | shifted | clock
12-29 02:20 | 52834417 | 310 | 3 | 265088 | 0 | 0 | 10 | 0 | AGREE
12-28 02:22 | 52834417 | 310 | 2 | 265015 | 0 | 0 | 9 | 0 | AGREE
12-27 02:20 | 52834417 | 310 | 1 | 265052 | 0 | 0 | 8 | 0 | AGREE
-- 4 the nightly backup and its off-server receipt --
last backup: file brotherbot-20261229-2222.dump  bytes 1409825706  ok True  finished 2026-12-29T22:40:59Z  reason
off-server receipt: file brotherbot-20261229-2222.dump  host VMI3230873  at 2026-12-29T23:20:22Z
  the receipt names the last backup: True   same sha256: True
-- 5 the last 24 hours --
Traceback lines: app 0  sweeper 0
disk: 108G free of 193G, 45% used
== S0 done ==
```

Read back: the branch the update block expects, head `c893296`, app and sweeper 5.308, six containers Up. Not
GREEN: the same two rows as on 29 Dec (`shared_signal_ids` AMBER, `mt5_outside_witness` RED at 3 of 310 series),
neither made by this work. Last night's backup ok, and its off-server receipt names the same file and sha256.
Traceback 0 and 0.

### The merge of pull request 237 (5.309) — his words, WORD FOR WORD

"Asked the bridge for XAUUSD M1 bars. Nothing has arrived yet. do if done then merge"

This window had asked twice for the word "merge" and not merged on the two pastes alone. Read here as: the work is
done, merge. Pull request 237 merged at 01:12 UTC, 30 Dec 2026: merge commit `5e6b7a6`, its tree identical to the
tested head `6494c9f` (`git diff` empty). The first sentence is the chart's own message on the page: nothing
arrives while the worker stands still.

### His U20 paste (Linux box, 30 Dec 2026, between 01:13 and 01:24 UTC) — WORD FOR WORD — THE BOX IS ON 5.309

The lines before these (the heading, the clock, the versions before, the pull, the build) were NOT pasted.

```
app 5.309  sweeper 5.309  head 5e6b7a6
-- 1 the containers --
app  Up 4 minutes (healthy)
cryptohunter  Up 2 days
db  Up 13 days (healthy)
redis  Up 13 days
stockhunter  Up 3 days
sweeper  Up 4 minutes
-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --
  tables: 9 of 9 | tt_accounts tt_bars tt_bridges tt_commands tt_deals tt_events tt_hist_orders tt_state tt_strategies
  switches: trading_terminal ON | trading_terminal_execution OFF | the pages ON and order sending OFF is correct: an update changes neither
  rows: execution services 1 | accounts 1 | commands 0 | 1 1 0 is correct today
  without a login (302 or 303 = sent to the login page; 404 = the route is not there): /trading-terminal 302 | /trading-terminal/accounts 302 | /trading-terminal/strategies 302 | /trading-terminal/state.json 302
  files for the Windows box, each with its hash: tt-accept.py 0a46610acb13 | tt-bridge.py 01aad078bee7 | tt-bridge-core.py efeeccae2987 | tt-fake-mt5.py c4cf301ff761 | tt-requirements.txt 0c33071a62c6
  web framework in this build: fastapi 0.170.4 starlette 1.11.2
Traceback lines since the restart: app 0  sweeper 0
disk: 108G free of 193G, 45% used
== U20 done ==
```

Read back:
- `app 5.309  sweeper 5.309  head 5e6b7a6`: the merge commit. Both containers Up 4 minutes; the other four untouched.
- 9 of 9 tables; `trading_terminal ON`, `trading_terminal_execution OFF`; 1 service, 1 account, 0 commands: an
  update changed neither switch, as written.
- `tt-bridge.py 01aad078bee7`: the platform serves the new file. The other four hashes are those of 5.308.
- Traceback 0 and 0.
- NOT SEEN: the time of the run and the versions before it (those lines were not pasted).
- Noticed, not changed: `fastapi 0.170.4` here, `0.170.3` in U19 the evening before. `requirements.txt` says
  `fastapi>=0.111`, so each build without a cache takes the newest one. Nothing failed; it is a release that
  nobody chose.

## BLOCK W-TT18 — WRITES (filed 2026-12-30 01:26 UTC; needs U20 on the box: DONE)

Windows box `VMI3230873`, a PowerShell window. Fetches `tt_bridge.py` of 5.309 from the platform and puts it in
`C:\SignalMeshTerminal\bridge` only when the file, the platform's hash and the hash written in this block are the
same; checks that `tt_bridge_core.py` is the unchanged file of 5.308 and that `config.json`, the key and `token.txt`
are there; then starts the service in this window, as W-TT14 did. **It stops nothing: he presses Ctrl+C in the
window of the OLD service first** and waits for its line `stopping` (the supervisor then gives its worker 10 s and
ends it; the stuck worker of 5.308 is expected to need that). While a service process is still seen the block
refuses and fetches nothing. The service itself starts MetaTrader, as OUR copy `C:\SignalMeshTerminal\accounts\1`,
for the account on the page; order sending is OFF on the platform, so nothing can be placed.
Tried on a stand-in (PowerShell 7.4.6 on Linux; the real service files, made-up `Get-CimInstance` and
`Invoke-WebRequest`, the 5.308 file in the folder first): the good path (file replaced, service started, ended by
the stand-in after 4 s); the old service still running (refused, nothing fetched); the file changed on the way; the
platform's hash different; no connection; no `token.txt` — in the last four nothing was started, and in the three
fetch cases the old file stayed. NOT tried: Windows PowerShell 5.1; the real download; the real worker beside a
real MetaTrader (that is what this step is for).
What it hides: only `python.exe` processes whose command line names `tt_bridge.py` are counted; a hash is shown by
its first 12 characters; after `-- 4` the words are the service's own.
**Correct output:** `service processes still running: 0`; `tt_bridge.py ... sha256 01aad078bee7...   MATCH`; five
lines `True`; then the service: `starting. Key fingerprint: 3da0 8589 f98c 2dad 1fa3 1b39 0167 2838`,
`hello: bridge windows-box-1, key confirmed`, `account 1: worker started (credential revision 1)`, and NO line
`worker ended`. The window stays open. The proof is on the page: the account shows its state (LIVE, DEMO).

```powershell
"== W-TT18: fetch tt_bridge.py of 5.309 by its hash, then START the execution service again in THIS window (press Ctrl+C in the service's window FIRST and wait for its line 'stopping'; WRITES one file in C:\SignalMeshTerminal\bridge; removes only its own side folder _incoming; stops nothing; the service starts MetaTrader only as OUR copy for the account on the page; order sending is OFF on the platform) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $b='C:\SignalMeshTerminal\bridge'; $u='https://app.signalmesh.dev/downloads/'; $list=@(,@('tt-bridge.py','tt_bridge.py','01aad078bee76872393cb6a1090c83d393a5741f860edb0b3c0951a9a6285622')); $core='efeeccae29874858d27e9dcd79cb8251cf35dea58752ecaac729622f524f83b3'; try{ [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12 }catch{}; '-- 1 the old service must have ended --'; $run=@(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -and $_.CommandLine -like '*tt_bridge.py*' }); '   service processes still running: '+$run.Count+' (0 is correct)'; if($run.Count){ '   REFUSED: the old service still runs. Press Ctrl+C in ITS window, wait for its line stopping (up to 15 s), then paste this block again.'; '-- 2 NOTHING WAS FETCHED, NOTHING WAS STARTED --' } else { '-- 2 the file: fetched beside the folder first, put in place only when it matches three ways --'; $t=Join-Path $b '_incoming'; if(Test-Path $t){ Remove-Item -Recurse -Force $t }; New-Item -ItemType Directory -Force $t | Out-Null; $ok=$true; foreach($e in $list){ $p=Join-Path $t $e[1]; try{ Invoke-WebRequest -Uri ($u+$e[0]) -UseBasicParsing -TimeoutSec 60 -OutFile $p; $g=(Get-FileHash -Algorithm SHA256 -Path $p).Hash.ToLower(); $s=(''+(Invoke-WebRequest -Uri ($u+$e[0]+'.sha256') -UseBasicParsing -TimeoutSec 20).Content).Trim().ToLower(); $m=(($g -eq $e[2]) -and ($s -eq $e[2])); '   '+$e[1]+'   '+(Get-Item $p).Length+' bytes   sha256 '+$g.Substring(0,12)+'...   '+$(if($m){ 'MATCH' }else{ 'DOES NOT MATCH (file '+$g.Substring(0,12)+' platform '+$(if($s.Length -ge 12){ $s.Substring(0,12) }else{ 'no hash' })+' expected '+$e[2].Substring(0,12)+')' }); if(-not $m){ $ok=$false } }catch{ '   '+$e[1]+'   NOT FETCHED: '+$_.Exception.Message; $ok=$false } }; if($ok){ foreach($e in $list){ Move-Item -Force (Join-Path $t $e[1]) (Join-Path $b $e[1]) }; Remove-Item -Recurse -Force $t; '   it matches: in place in '+$b } else { Remove-Item -Recurse -Force $t; '   NO MATCH: nothing was put in place; the old file stays as it was' }; '-- 3 what is there now --'; $bad=@(); foreach($e in @(@('tt_bridge.py',$list[0][2],'5.309'),@('tt_bridge_core.py',$core,'5.308, unchanged'))){ $p=Join-Path $b $e[0]; $g=$(if(Test-Path $p){ (Get-FileHash -Algorithm SHA256 -Path $p).Hash.ToLower() }else{ 'NOT-THERE' }); '   '+$e[0]+' is the file of '+$e[2]+': '+($g -eq $e[1]); if($g -ne $e[1]){ $bad+=$e[0]+' is not the file of '+$e[2] } }; foreach($n in @('config.json','bridge_key.pem','token.txt')){ $there=Test-Path (Join-Path $b $n); '   '+$n+' there: '+$there; if(-not $there){ $bad+=$n+' is not there' } }; if($bad.Count){ foreach($x in $bad){ '   REFUSED: '+$x }; '-- 4 NOTHING WAS STARTED --' } else { '-- 4 the service''s own words from here on; LEAVE THIS WINDOW OPEN (Ctrl+C or closing it ends the service) --'; Set-Location $b; python tt_bridge.py run; '   the service ended with code '+$LASTEXITCODE } }; "== W-TT18 done =="
```

### His first W-TT18 paste (Windows box, 30 Dec 2026 01:37:47 UTC) — WORD FOR WORD — REFUSED, as it should

```
== W-TT18: fetch tt_bridge.py of 5.309 by its hash, then START the execution service again in THIS window (press Ctrl+C in the service's window FIRST and wait for its line 'stopping'; WRITES one file in C:\SignalMeshTerminal\bridge; removes only its own side folder _incoming; stops nothing; the service starts MetaTrader only as OUR copy for the account on the page; order sending is OFF on the platform) ==
2026-12-30 01:37:47 UTC (this box)
-- 1 the old service must have ended --
   service processes still running: 2 (0 is correct)
   REFUSED: the old service still runs. Press Ctrl+C in ITS window, wait for its line stopping (up to 15 s), then paste this block again.
-- 2 NOTHING WAS FETCHED, NOTHING WAS STARTED --
== W-TT18 done ==
```

Read back: the old service (supervisor and its worker) was still there, so nothing was fetched or started.

### The last lines of the OLD service's window, pasted after his Ctrl+C — WORD FOR WORD (the box's clock is UTC+1)

```
2026-12-30 02:19:01,478 WARNING tt_bridge platform: sync: HTTP 502
2026-12-30 02:19:06,487 WARNING tt_bridge platform: sync: HTTP 502
2026-12-30 02:19:11,501 WARNING tt_bridge platform: sync: HTTP 502
2026-12-30 02:19:16,520 WARNING tt_bridge platform: sync: HTTP 502
2026-12-30 02:19:21,545 WARNING tt_bridge platform: hello: HTTP 502
2026-12-30 02:19:26,560 WARNING tt_bridge platform: hello: HTTP 502
2026-12-30 02:38:50,431 INFO tt_bridge stopping
Traceback (most recent call last):
  File "C:\Users\Administrator\AppData\Roaming\Python\Python311\site-packages\numpy\__init__.py", line 125, in <module>
    from numpy.__config__ import show_config
  File "C:\Users\Administrator\AppData\Roaming\Python\Python311\site-packages\numpy\__config__.py", line 4, in <module>
    from numpy._core._multiarray_umath import (
  File "C:\Users\Administrator\AppData\Roaming\Python\Python311\site-packages\numpy\_core\__init__.py", line 24, in <module>
    from . import multiarray
  File "C:\Users\Administrator\AppData\Roaming\Python\Python311\site-packages\numpy\_core\multiarray.py", line 11, in <module>
    from . import _multiarray_umath, overrides
KeyboardInterrupt
2026-12-30 02:38:50,666 ERROR tt_bridge.worker account 1: pip install MetaTrader5  (the bridge runs on the Windows box beside the terminals)
PS C:\SignalMeshTerminal\bridge>
```

Read back:
- 02:19 on the box is 01:19 UTC: the platform restarting in U20. The service said so and asked again, as written.
- 02:38:50 (01:38:50 UTC): `stopping`. **The REAL worker of 5.308 was standing in `numpy\_core\multiarray.py`
  line 11 after 101 minutes, the line the probe of W-TT16 named.** The cause is now seen in the worker itself.
- **A wrong word of the program, noticed, NOT changed:** the worker answers ANY failed import of MetaTrader5 with
  "pip install MetaTrader5", here an import that was interrupted. The package is installed (W-TT16: 5.0.5735).
  He was told not to run that command.

### His second W-TT18 paste (Windows box, 30 Dec 2026 01:40:19 UTC) — WORD FOR WORD — THE ACCOUNT IS CONNECTED THROUGH THE SERVICE

```
== W-TT18: fetch tt_bridge.py of 5.309 by its hash, then START the execution service again in THIS window (press Ctrl+C in the service's window FIRST and wait for its line 'stopping'; WRITES one file in C:\SignalMeshTerminal\bridge; removes only its own side folder _incoming; stops nothing; the service starts MetaTrader only as OUR copy for the account on the page; order sending is OFF on the platform) ==
2026-12-30 01:40:19 UTC (this box)
-- 1 the old service must have ended --
   service processes still running: 0 (0 is correct)
-- 2 the file: fetched beside the folder first, put in place only when it matches three ways --
   tt_bridge.py   43697 bytes   sha256 01aad078bee7...   MATCH
   it matches: in place in C:\SignalMeshTerminal\bridge
-- 3 what is there now --
   tt_bridge.py is the file of 5.309: True
   tt_bridge_core.py is the file of 5.308, unchanged: True
   config.json there: True
   bridge_key.pem there: True
   token.txt there: True
-- 4 the service's own words from here on; LEAVE THIS WINDOW OPEN (Ctrl+C or closing it ends the service) --
2026-12-30 02:40:21,618 INFO tt_bridge SignalMesh TT bridge 1.0.0 starting. Key fingerprint: 3da0 8589 f98c 2dad 1fa3 1b39 0167 2838
2026-12-30 02:40:23,514 INFO tt_bridge hello: bridge windows-box-1, key confirmed
2026-12-30 02:40:23,721 INFO tt_bridge account 1: worker started (credential revision 1)
2026-12-30 02:40:37,126 INFO tt_bridge.worker account 1: connected. yes terminal active. Balance:5,308.50 USD
Equity:5,308.50 USD
Margin:0.00 USD
Free margin:5,308.50 USD
Margin level:—
```

Read back:
- The file of 5.309 is in place by three matching hashes; the core file is the unchanged one of 5.308.
- The worker was started at 02:40:23 and said `account 1: connected` at 02:40:37 (01:40:37 UTC): **14 seconds.
  The whole worker beside a real MetaTrader, first time.** Under 5.308 it never got that far in 101 minutes.
- After `connected.` the words are his ("yes terminal active.") and what the page shows him: balance 5,308.50 USD,
  equity the same, margin 0.00, free margin the same, margin level a dash (no position).
- **NOT SEEN in this paste:** the page's own badges (LIVE, DEMO), the positions and orders tables, the chart's
  bars, the terminal count on the box, the polite stop of the new worker, a reconnect, hours of running beside
  the v18 bot on the same account.
- The service runs BY HAND in that window. Closing it, or a restart of the box, ends it. Auto start: owed.

### His words after the account showed (30 Dec 2026, about 01:52 and 01:55 UTC) — WORD FOR WORD

To the question whether the look at the box for auto start may be given:

```
auto start and only show balance but not Positions0
Pending Orders0
Order History
Deals
Account History
Exposure
Journal
Orders sent
```

Then the Market Watch of the page, ending in his words "this only market watch":

```
Market Watch
Symbol
Bid
Ask
Sprd
Age
XAUUSD ▲
3555.93
3555.98
5
0 s
×
XAGUSD ▲
41.342
41.347
5
0 s
×
EURUSD ▼
1.06271
1.06272
1
1 s
×
GBPUSD ▲
1.27278
1.27280
2
0 s
×
USDJPY ▲
162.733
162.734
1
0 s
×
US100
—
—
—
—
×
US500 ▲
7402.80
7403.50
70
7 s
×
US30 ▲
50504.10
50505.80
170
3 s
×
ETHUSD ▲
1538.63
1541.53
290
 this only market watch
```

Read back: "auto start" is his word to go on with it. Quotes arrive (age 0 to 7 s). `US100` has no quote: the broker
names it `USTEC` (known since W-TT11). The lower tabs he names show him nothing; why was NOT KNOWN from here.

## BLOCK TT-L1 — Linux, READ-ONLY (filed 2026-12-30 10:25 UTC; handed 01:56 UTC against his words above)

Linux box `vmi3221804`. Prints what the platform holds for each Trading Terminal account: the link, when each part
of the state last arrived, how many rows of deals, history orders, chart bars, commands and journal there are, and
the lines of the app's log for the service's door that are not 200. It reads through the app's own models in the
`app` container and never commits. No password, token or ticket number is printed.
Tried on a stand-in (the 5.309 tree, a sqlite file, fake docker): an account with no state row; an account with
state, one deal, bars and a journal row. NOT tried: Postgres. What it hides: `cut -c1-300`; the newest 8 journal
rows only; a deal's time as a day.

```bash
cd /srv/brotherbot && echo "== TT-L1: what the platform holds for the Trading Terminal account (READ-ONLY; writes nothing; no password, no token, no ticket number is printed) ==" ; date -u "+%Y-%m-%d %H:%M:%S UTC" ; echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-40)" ; docker compose exec -T app python -c $'from datetime import datetime, timezone\nfrom sqlalchemy import func\nfrom app.database import SessionLocal\nfrom app.models.tt import TTAccount, TTBars, TTCommand, TTDeal, TTEvent, TTHistOrder, TTState\nfrom app.services.tt import core\nnow = datetime.now(timezone.utc)\ndef age(t):\n    if t is None:\n        return "NEVER"\n    if t.tzinfo is None:\n        t = t.replace(tzinfo=timezone.utc)\n    return str(int((now - t).total_seconds())) + " s ago"\ndef n(x):\n    return "NONE" if x is None else str(len(x))\ndef day(s):\n    return "-" if not s else datetime.fromtimestamp(int(s), tz=timezone.utc).strftime("%Y-%m-%d")\ndb = SessionLocal()\ntry:\n    f = core.flags(db)\n    print("  switches: pages", "ON" if f["module"] else "OFF", "| order sending", "ON" if f["execution"] else "OFF")\n    for a in db.query(TTAccount).order_by(TTAccount.id):\n        print("  account", a.id, "login", a.login, "| wanted", a.desired, "| link", a.conn_status, ("(" + a.conn_detail[:80] + ")") if a.conn_detail else "", "| broker says trade_mode", a.broker_trade_mode, "(0 = DEMO) | newest state", age(a.last_sync_at), "| a browser looked", age(a.viewed_at))\n        s = db.get(TTState, a.id)\n        if s is None:\n            print("    tt_state: NO ROW (no state ever arrived)")\n            continue\n        acc = s.account or {}\n        print("    account part", age(s.account_at), "| balance", acc.get("balance"), acc.get("currency"), "| equity", acc.get("equity"), "| margin", acc.get("margin"))\n        print("    positions", n(s.positions), "arrived", age(s.positions_at), "| pending orders", n(s.orders), "arrived", age(s.orders_at))\n        print("    quotes", n(s.quotes), "arrived", age(s.quotes_at), "| symbol rules", n(s.symbols), "| names the broker offers", n(s.all_symbols), "| terminal", {k: (s.terminal or {}).get(k) for k in ("connected", "trade_allowed")})\n        print("    history last ARRIVED", age(s.history_at), "(NEVER = the history of the broker was never read)")\n        for label, m, col in (("deals", TTDeal, TTDeal.time), ("history orders", TTHistOrder, TTHistOrder.time_setup)):\n            c, lo, hi = db.query(func.count(m.id), func.min(col), func.max(col)).filter(m.account_id == a.id).one()\n            print("    rows of", label + ":", c, "| oldest", day(lo), "| newest", day(hi))\n        bars = db.query(TTBars).filter_by(account_id=a.id).all()\n        print("    chart bars:", " | ".join(b.symbol + " " + b.tf + " " + str(len(b.bars or [])) + " bars, " + age(b.updated_at) for b in bars) or "NO ROW (no bars ever arrived)")\n        print("    commands (orders sent from the page):", db.query(func.count(TTCommand.id)).filter(TTCommand.account_id == a.id).scalar())\n        ev = db.query(TTEvent).filter(TTEvent.account_id == a.id).order_by(TTEvent.id.desc()).limit(8).all()\n        print("    journal rows:", db.query(func.count(TTEvent.id)).filter(TTEvent.account_id == a.id).scalar(), "| the newest 8:")\n        for e in ev:\n            print("     ", e.at.strftime("%m-%d %H:%M:%S"), e.kind, "|", (e.detail or "")[:110])\nfinally:\n    db.close()' < /dev/null 2>&1 | cut -c1-300 | tail -n 40 ; echo "-- the log of app, last 20 minutes: lines of the door of the service that are not 200 --" ; docker compose logs --since 20m app 2>&1 < /dev/null | grep -a "webhooks/tt/bridge" | grep -av " 200" | tail -n 6 | cut -c1-220 ; echo "Traceback lines in 20 minutes: app $(docker compose logs --since 20m app 2>&1 < /dev/null | grep -acF Traceback)" ; echo "== TT-L1 done =="
```

### His TT-L1 paste (Linux box, 30 Dec 2026 10:09:57 UTC) — WORD FOR WORD (the heading line was not pasted)

```
2026-12-30 10:09:57 UTC
app 5.309
  switches: pages ON | order sending OFF
  account 1 login 52901228 | wanted connected | link connected  | broker says trade_mode 0 (0 = DEMO) | newest state 0 s ago | a browser looked 29632 s ago
    account part 0 s ago | balance 5308.5 USD | equity 5308.5 | margin 0.0
    positions 0 arrived 0 s ago | pending orders 0 arrived 0 s ago
    quotes 8 arrived 0 s ago | symbol rules 8 | names the broker offers 7682 | terminal {'connected': None, 'trade_allowed': True}
    history last ARRIVED 4 s ago (NEVER = the history of the broker was never read)
    rows of deals: 0 | oldest - | newest -
    rows of history orders: 0 | oldest - | newest -
    chart bars: XAUUSD M1 500 bars, 30381 s ago | XAGUSD M5 500 bars, 29599 s ago | XAGUSD M1 500 bars, 30354 s ago | XAGUSD M15 500 bars, 30345 s ago | XAUUSD M5 500 bars, 29671 s ago
    commands (orders sent from the page): 0
    journal rows: 4 | the newest 8:
      12-30 01:40:38 link.reconciled | account, 0 position(s) and 0 pending order(s) read together from the broker
      12-30 01:40:38 account.mode | the broker says this account is DEMO
      12-30 01:40:38 link.connected |
      12-29 23:56:59 account.added | IC Markets EU 52901228 on ICMarketsEU-Demo, said to be demo; the password is stored locked to execution servic
-- the log of app, last 20 minutes: lines of the door of the service that are not 200 --
Traceback lines in 20 minutes: app 0
== TT-L1 done ==
```

Read back:
- **Connected since 01:40:38 UTC and still connected at 10:09:57: eight and a half hours beside the v18 bot on the
  same account**, with no second `link.connected` row. DEMO by the broker's word. State 0 s old.
- Positions 0 and pending orders 0 agree with margin 0.0. Quotes for 8 of the 9 watched names (the ninth is US100).
- The chart worked: 500 bars each for five series, last while a browser looked (about 01:43 to 01:56 UTC). Bars
  are fetched only while a page is open.
- **THE FAULT: history ARRIVES (4 s ago) and holds 0 deals and 0 history orders.** MetaTrader answered with an
  empty list, not with an error. An account with a balance of 5,308.50 has at least the deal that put money on it.
- Noticed: `terminal connected: None` (the page's word for that field is NOT KNOWN); `trade_allowed: True` is the
  terminal's own Algo Trading button, and order sending is OFF on the platform.

## BLOCK W-TT19 — Windows, READ-ONLY: a PROBE of the history, and a look for auto start (filed 2026-12-30 10:25 UTC; handed 10:13 UTC against his TT-L1 paste)

Windows box `VMI3230873`, a NEW PowerShell window (not the service's). Part 2 runs one small Python program that
JOINS the MetaTrader already running in `C:\SignalMeshTerminal\accounts\1` (no login and no password are given: it
is refused unless exactly one such terminal and one worker run, so it can start nothing), checks that the program
that answered lies in our folder and is the account on the page, counts deals and history orders four ways, and
lets go. Parts 4 and 5 read which services, startup items and scheduled tasks bring programs back after a restart;
of a service only its program and folder are read, never its arguments.
Tried on a stand-in: the probe against a made-up MetaTrader5 package in five situations (rows every way; no rows;
rows only without UTC-marked times; no join; a terminal outside our folder), the whole block on PowerShell 7.4.6
with made-up process, service, registry and task lists in two (terminal and worker there; neither there: NOT RUN).
NOT tried: Windows PowerShell 5.1; a second program joined to a MetaTrader that the worker is joined to.
What it hides: no ticket; a deal's time as a day; a service's program path cut at 90 characters.

```powershell
"== W-TT19: READ-ONLY. (1) a PROBE of the account's HISTORY: one small Python program joins the MetaTrader that already runs in OUR folder, counts its deals and history orders four ways and lets go (no login, no password, no order; it starts no terminal and closes none). (2) a look at how programs come back after a restart of this box (services, startup folders, tasks). Writes nothing, stops nothing but its own program =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $root='c:\signalmeshterminal\'; $exe='c:\signalmeshterminal\accounts\1\terminal64.exe'; function PY { @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -and $_.CommandLine -like '*tt_bridge.py*' }) }; function TM { @(Get-Process terminal64 -ErrorAction SilentlyContinue) }; '-- 1 before --'; $py=PY; $sup=@($py | Where-Object { $_.CommandLine -like '* run*' }).Count; $wrk=@($py | Where-Object { $_.CommandLine -like '* worker *' }).Count; $all=TM; $mine=@($all | Where-Object { $_.Path -and $_.Path.ToLower() -eq $exe }).Count; '   service processes: '+$sup+' supervisor, '+$wrk+' worker   terminals running: '+$all.Count+'   the one of account 1 in our folder: '+$mine; '-- 2 the history probe (its text is in the record of the repository, word for word) --'; if(($mine -eq 1) -and ($wrk -eq 1)){ python -c "import base64,zlib;exec(zlib.decompress(base64.b64decode('eNqdVm1vGjkQ/s6vGFmK5E3ICmjSNpw4KSVId1JepIRIrUKEDGvAh9dGtgklbf/7zXiXlz2itjqEWDO2Z555e2ZVvrAugF/7OgSVyzpkIkhagfCQhVrvcw864Fi3PXhQUyP0jfSzvnS5wvVAjMd2aYIfNAehlL0/S+VXyWp3j/cPeJON24OBjzdzvLk5NdhdHTRZLZMT8GLNj0XSrgF+Fk6ZwBktgdXhWNRhopd+1um7pUxqwa2Lc6rAfyOD6DuRSXdOuPNwXpNfx3IRoBcfyhqSy+ISWWL7VxCJzsDYACNZqpRZG+2G9UJymaTDoRG5HA6TPyhU6KAK/F1Ss3P0EI2lyqighFavki9EmHUwanUgNWKkZcRchNcuQ6fVwE9SiyD+scrIDMJMwiYy+EcEENpJka3BLY0HZcAuHUysRrQEa2St5nae1IExUBNAHFJ7GaFo4cNQOmcdT5IabpJbdl56vgF/thfDoOogVOnJBsZQmYnlaIGEZa5KWZEgdBOv+OD4FCMZ8El6GMkZ4UrAOnqk2q6kK2+hGx5v0aHUB+GCX6kw41QrSZkarLwOwVE+Ir+1BkvRZBVLgixpO1WmMJVAByvtvHXRaLZaH9kuyRTYhbNTJ/IyrsYjGgy5VvKNwBI+1PgdVCAAdL30HbCCojYxlXSSgMaTgWpomNtMorQCsLJDflC+eAPdu+rd3CWs8LjMEI+hiY6i5rILtn7c3vUBgwT93v3N37eX1xRbkvX/6sFlt3v3eNtvk5qZMlPIrZOEniqI7VfseWHR2BVioHJM6adMzTKMUZqFKHtFtClK4s4Vyj++P2s04j8nzFRSEp+2EDm7BLhoIHVEGsEorcQ6Pr10L2pMXDL3wB/73dNcuDlVPBrxCcYFDW4YJ504m8eNIPIFJ5inpPYYrlDrawfxJL+6cALvKueT+h7KT3soF1pg9rUdU8eRit/G8rsYqra7mEllMBStRvP8l+Z5caqJ3/9n7qpqDrlvNbOaEjK2JiNrzTMkog8NTGsdiGvfUPUcf1cqQ2uYcCrhKJlg9WkxkhoVIxlRGxVVsataJDoqkeetgO4Qh9JhzmbKB+vWw0wK7YfBBqGpk6tibKZ9oXXYpG8cLuV0eq9tIrFtGG7/4xDXpk2R2+oRVcLJkeTg8AtNsEhBDIPjiytViqUGdtRu8VikYe5IqDABmCVMAncxxEmxq6XhLjm0RUQQ2a/zViAiNbhDdyoZcpXtn0zAAx+dUB7bkrz878yrXMC8pmKxkCbjtJs6iZWMHm4Rl9x/gqo2IXvZc5bYLJYOnSAeZfAdWEpzEBkwJFtOLHzaoQ1EOT4OZk7luklhRkSL/YCqGnHk4C/VWkaFVijZWcfWRy1a5KNMgG//pLH8lkFwTrlJ7El29OX0KD89ythO41xhN6HObz8qlb5nvRpwemH41mgD+/T4hZoQVw+962tctkh4eX152+2xHym6V3URk7I3Re6Q+O9ZtYYilKf5M1qIy6hjHsNyAs3tUWUuaAT5Zc6bEWscgxheDLqHPztQ4brqGIrUXhQbDZdipE7FiwRnV57SScUdPEGMpYvJpdnqqZEx+Lj11HhO4tw0clWRnzbLDVUMWmqyDV2zeoRN27iM3hXIqKEORmWBLcISxIJT5D1Cg/Ga0KuNLlmBWtnPliGzK8OTg5eGEbUqumfBTqpvaLzyTwUv9WTzvjLWFhuJhvu/N/Fbcg==')))"; '   the probe ended with code '+$LASTEXITCODE } else { '   NOT RUN: it joins only a terminal that already runs for account 1 with its worker (wanted 1 and 1). Nothing was started.' }; '-- 3 afterwards --'; $py=PY; $all=TM; '   service processes: '+@($py | Where-Object { $_.CommandLine -like '* run*' }).Count+' supervisor, '+@($py | Where-Object { $_.CommandLine -like '* worker *' }).Count+' worker (not touched)   terminals running: '+$all.Count+'   from C:\SignalMeshTerminal: '+@($all | Where-Object { $_.Path -and $_.Path.ToLower().StartsWith($root) }).Count; '-- 4 services that look like ours or the bots'' (name | state | start | runs as | program) --'; try{ $sv=@(Get-CimInstance Win32_Service -ErrorAction Stop | Where-Object { (''+$_.Name+' '+$_.PathName) -match 'nssm|python|sniper|signalmesh|brother' }); if(-not $sv.Count){ '   none found' }; foreach($s in $sv){ $pn=''+$s.PathName; '   '+$s.Name+' | '+$s.State+' | '+$s.StartMode+' | '+$s.StartName+' | '+$pn.Substring(0,[Math]::Min(90,$pn.Length)); $k='HKLM:\SYSTEM\CurrentControlSet\Services\'+$s.Name+'\Parameters'; $q=Get-ItemProperty -Path $k -ErrorAction SilentlyContinue; if($q -and $q.Application){ '      it runs: '+$q.Application+'   in: '+$q.AppDirectory } } }catch{ '   NOT READABLE: '+$_.Exception.Message }; $n=Get-Command nssm -ErrorAction SilentlyContinue; '   nssm on the PATH: '+$(if($n){ ''+$n.Source }else{ 'no' }); '-- 5 what starts when Windows starts or a user logs on --'; try{ $w=Get-ItemProperty -Path 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon' -ErrorAction Stop; '   Windows logs a user on by itself after a restart (AutoAdminLogon): '+$(if(''+$w.AutoAdminLogon -eq '1'){ 'YES, as '+$w.DefaultUserName }else{ 'no' }) }catch{ '   AutoAdminLogon NOT READABLE' }; foreach($f in @('Startup','CommonStartup')){ $d=[Environment]::GetFolderPath($f); if($d -and (Test-Path $d)){ $it=@(Get-ChildItem $d -ErrorAction SilentlyContinue | Where-Object { $_.Name -ne 'desktop.ini' }); '   '+$f+' folder: '+$it.Count+' item(s)'+$(if($it.Count){ ': '+(($it | ForEach-Object { $_.Name }) -join ' | ') }else{ '' }) } else { '   '+$f+' folder: not there' } }; try{ $tk=@(Get-ScheduledTask -ErrorAction Stop | Where-Object { $_.TaskPath -notlike '\Microsoft\*' }); '   scheduled tasks outside \Microsoft\: '+$tk.Count; foreach($t in $tk){ $tr=(@($t.Triggers | ForEach-Object { $_.CimClass.CimClassName -replace 'MSFT_Task','' -replace 'Trigger','' }) -join ','); $ex=@($t.Actions | ForEach-Object { ''+$_.Execute })[0]; '      '+$t.TaskName+' | '+$t.State+' | when: '+$tr+' | as '+$t.Principal.UserId+' | '+$(if($ex){ Split-Path -Leaf $ex }else{ '-' }) } }catch{ '   scheduled tasks NOT READABLE: '+$_.Exception.Message }; "== W-TT19 done =="
```

### The probe of block W-TT19, word for word

```python
import sys, time, datetime as dt
EXE = r"C:\SignalMeshTerminal\accounts\1\terminal64.exe"
OURS = "c:\\signalmeshterminal\\accounts\\1"
def say(*a):
    print("     ", *a, flush=True)
try:
    import MetaTrader5 as mt5
except Exception as e:
    say("MetaTrader5 could not be imported:", type(e).__name__); sys.exit(3)
ok = mt5.initialize(path=EXE, portable=True, timeout=20000)
say("joined the terminal that already runs in our folder:", bool(ok), "" if ok else mt5.last_error())
if not ok:
    sys.exit(4)
try:
    ti, ai = mt5.terminal_info(), mt5.account_info()
    path = str(getattr(ti, "path", "") or "").lower()
    ours = path.startswith(OURS)
    same = ai is not None and str(getattr(ai, "login", "")) == "52901228"
    say("the program that answered lies in our folder:", ours, "| it is the account on the page:", same, "| trade_mode", getattr(ai, "trade_mode", None), "(0 = DEMO)")
    if not (ours and same):
        say("NOT OUR TERMINAL or NOT THE ACCOUNT: nothing more is read"); sys.exit(5)
    now = time.time()
    utc = dt.timezone.utc
    D = 86400
    ranges = [
        ("A  90 days, the way the service asks (UTC-marked times)", dt.datetime.fromtimestamp(now - 90 * D, tz=utc), dt.datetime.fromtimestamp(now + 3 * D, tz=utc)),
        ("B  90 days, plain local times", dt.datetime.fromtimestamp(now - 90 * D), dt.datetime.fromtimestamp(now + 3 * D)),
        ("C  since 2015, plain local times", dt.datetime(2015, 1, 1), dt.datetime.fromtimestamp(now + 3 * D)),
        ("D  since 2015, as whole seconds", 1420070400, int(now + 3 * D)),
    ]
    widest = None
    for label, a, b in ranges:
        out = []
        for name in ("history_deals_total", "history_deals_get", "history_orders_total", "history_orders_get"):
            try:
                r = getattr(mt5, name)(a, b)
                v = "None " + str(mt5.last_error()) if r is None else (r if isinstance(r, int) else len(r))
                if name == "history_deals_get" and r:
                    widest = r
            except Exception as e:
                v = "raised " + type(e).__name__
            out.append(name.replace("history_", "") + " " + str(v))
        say(label + ":", " | ".join(out))
    if widest:
        ts = sorted(int(getattr(d, "time", 0) or 0) for d in widest)
        day = lambda s: dt.datetime.fromtimestamp(s, tz=utc).strftime("%Y-%m-%d")
        kinds = {}
        for d in widest:
            k = {0: "BUY", 1: "SELL", 2: "BALANCE"}.get(getattr(d, "type", None), "OTHER")
            kinds[k] = kinds.get(k, 0) + 1
        in90 = sum(1 for s in ts if s >= now - 90 * D)
        say("the widest read that gave rows:", len(ts), "deals | oldest", day(ts[0]), "| newest", day(ts[-1]), "| in the last 90 days", in90, "|", kinds)
    else:
        say("NO read gave a single deal")
finally:
    mt5.shutdown()
    say("the probe let go of the terminal (the terminal itself is not closed)")
```

### His W-TT19 paste (Windows box, 30 Dec 2026 10:21:55 UTC) — WORD FOR WORD

```
== W-TT19: READ-ONLY. (1) a PROBE of the account's HISTORY: one small Python program joins the MetaTrader that already runs in OUR folder, counts its deals and history orders four ways and lets go (no login, no password, no order; it starts no terminal and closes none). (2) a look at how programs come back after a restart of this box (services, startup folders, tasks). Writes nothing, stops nothing but its own program ==
2026-12-30 10:21:55 UTC (this box)
-- 1 before --
   service processes: 1 supervisor, 1 worker   terminals running: 5   the one of account 1 in our folder: 1
-- 2 the history probe (its text is in the record of the repository, word for word) --
      joined the terminal that already runs in our folder: True
      the program that answered lies in our folder: True | it is the account on the page: True | trade_mode 0 (0 = DEMO)
      A  90 days, the way the service asks (UTC-marked times): deals_total 0 | deals_get 0 | orders_total 0 | orders_get 0
      B  90 days, plain local times: deals_total 0 | deals_get 0 | orders_total 0 | orders_get 0
      C  since 2015, plain local times: deals_total 0 | deals_get 0 | orders_total 0 | orders_get 0
      D  since 2015, as whole seconds: deals_total 0 | deals_get 0 | orders_total 0 | orders_get 0
      NO read gave a single deal
      the probe let go of the terminal (the terminal itself is not closed)
   the probe ended with code 0
-- 3 afterwards --
   service processes: 1 supervisor, 1 worker (not touched)   terminals running: 5   from C:\SignalMeshTerminal: 1
-- 4 services that look like ours or the bots' (name | state | start | runs as | program) --
   BrotherBotReporter | Running | Auto | .\Administrator | C:\windows\system32\nssm.exe
      it runs: C:\Program Files\Python311\python.exe   in: C:\brotherbot
   BrotherBotReporterV18 | Running | Auto | .\Administrator | C:\windows\system32\nssm.exe
      it runs: C:\Program Files\Python311\python.exe   in: C:\brotherbot
   cloudbase-init | Stopped | Auto | .\cloudbase-init | "C:\Program Files\Cloudbase Solutions\Cloudbase-Init\bin\OpenStackService.exe" cloudbase-i
   SniperExecutorV18 | Running | Auto | .\Administrator | C:\nssm-2.24\win64\nssm.exe
      it runs: C:\Program Files\Python311\python.exe   in: C:\brother_v18\executor_ic_markets
   SniperExecutorV7 | Running | Auto | .\Administrator | C:\nssm-2.24\win64\nssm.exe
      it runs: C:\Program Files\Python311\python.exe   in: C:\Users\Administrator
   nssm on the PATH: C:\windows\system32\nssm.exe
-- 5 what starts when Windows starts or a user logs on --
   Windows logs a user on by itself after a restart (AutoAdminLogon): YES, as Administrator
   Startup folder: 1 item(s): start_executor.bat
   CommonStartup folder: 0 item(s)
   scheduled tasks outside \Microsoft\: 13
      BBCompareDaily | Ready | when: Daily | as Administrator | compare_daily.cmd
      BBRepair | Ready | when: Time | as Administrator | repair_run.cmd
      BrotherBotReporter | Disabled | when: Logon | as Administrator | run_reporter.bat
      BrotherV18Executor | Disabled | when: Logon | as Administrator | start_v18_cold.bat
      MicrosoftEdgeUpdateTaskMachineCore{DC669CDB-D9F9-4903-89DD-129E401151E1} | Ready | when: Logon,Daily | as SYSTEM | MicrosoftEdgeUpdate.exe
      MicrosoftEdgeUpdateTaskMachineUA{1BF6AE57-B527-48AC-971A-EC609EF554C7} | Ready | when: Daily | as SYSTEM | MicrosoftEdgeUpdate.exe
      MT5_real keepalive | Ready | when: Logon,Time | as Administrator | powershell.exe
      MT5_sensor keepalive | Ready | when: Boot,Time | as Administrator | powershell.exe
      SignalMesh off-server backup pull | Ready | when: Daily | as Administrator | powershell.exe
      SniperExecutor | Disabled | when: Boot | as SYSTEM | py.exe
      GoogleUpdaterTaskSystem160.0.8193.0{0F3BADB7-A82F-4155-AA5C-14629DE20066} | Ready | when: Logon,Daily | as SYSTEM | updater.exe"
      RunPlatformExperienceHelper_Daily | Ready | when: Daily | as Administrator | platform_experience_helper.exe"
      RunPlatformExperienceHelper_Metrics | Ready | when: Time | as Administrator | platform_experience_helper.exe"
== W-TT19 done == if you update USTEC then can update. before i think automatic come all signalmash asset here.
```

His words are the end of the last line: "if you update USTEC then can update. before i think automatic come all
signalmash asset here."

Read back:
- **History: 0 every way, since 2015 too, totals too.** The terminal that answered is ours and the account is the
  one on the page. So it is not the form of the dates and not the 90 days: OUR MetaTrader copy gives the package no
  history at all. **Why: NOT KNOWN.** One thing read on the MetaQuotes forum (not proven here): what the package
  gets can depend on the period chosen in the terminal's History tab. The service's read is not the fault's place.
- A second program joined the terminal while the worker was joined: worker and terminal were still there after it.
- **Auto start, what this box already does:** four NSSM services (two reporters, two executors), all Automatic,
  all as `.\Administrator`, all the same Python. Windows logs Administrator on by itself after a restart. Tasks at
  logon and at boot keep two of his MetaTraders running. So both ways exist here: a service as Administrator, and a
  task at the logon of Administrator. Ours has only ever run in his desktop session (by hand, 8.5 hours).
- **His word on USTEC:** the name may be put right now ("if you update USTEC then can update"), and he had expected
  all assets of SignalMesh in the Market Watch by themselves. NOT built yet.

### The History test by hand, his words (30 Dec 2026, about 10:55 UTC) — WORD FOR WORD

Asked: in OUR MetaTrader window (File, Open Data Folder shows `C:\SignalMeshTerminal\accounts\1`), choose "All
History" in the History tab, and say whether trades show there and whether Deals fills on the page.

```
yes that is ours.  old history did not come. i just trade manually Time (server)	Kind	Symbol	Volume	Price in	Price out	Profit	Commission	Swap	Net	Balance after	Position	Strategy
12-30 12:53:51	position	XAUUSD	0.12	3546.84	3546.48	+4.32	-0.84	0.00	+3.48	5,311.98	2202831342	outside the terminal and this appear.
```

Read back:
- **The history read WORKS.** A trade he made by hand (not from SignalMesh: the page says "outside the terminal")
  is on the page's Account History: XAUUSD 0.12, profit +4.32, commission -0.84, net +3.48, balance after 5,311.98.
  5,308.50 + 3.48 = 5,311.98. Server time 12:53:51 is 10:53:51 UTC.
- **Old history does not come, in our MetaTrader's own History tab either.** So the empty lists of W-TT19 were the
  terminal's true answer: this new copy is given no history from before it first logged in. Why the broker's side
  gives none: NOT KNOWN. It is not the service's read and not the platform. The tabs fill from 30 Dec onwards.
- Where he placed the trade (which of his MetaTraders): NOT SAID. It was a trade on the v18 bot's demo account.

## BLOCK W-TT20 — Windows, WRITES ONE SCHEDULED TASK: auto start at logon (filed 2026-12-30 11:10 UTC; handed 10:56 UTC on his word "auto start", against his W-TT19 paste)

Windows box `VMI3230873`, a new PowerShell window. Registers the task `SignalMesh TT Bridge`: at the logon of the
Windows user who pastes it, after 30 s, run `python tt_bridge.py run` in `C:\SignalMeshTerminal\bridge`, in that
user's desktop session (logon type Interactive: no password is asked or stored), with no time limit, three restarts
one minute apart after a failure, and never a second copy. It refuses when Python or one of the five files is
missing or `tt_bridge.py` is not the file of 5.309. It starts nothing and stops nothing.
**Why a task at logon and not a Windows service:** the service has only ever run in his desktop session (by hand,
10 hours); W-TT19 showed that this box logs Administrator on by itself after a restart and that two of his own
MetaTraders are kept running by tasks at logon and at boot. A MetaTrader started from a Windows service has no
desktop and was never tried. The key file is narrowed to Administrator, so the task runs as that user.
Tried on a stand-in (PowerShell 7.4.6, made-up task commands that keep what they are given): the good path; a task
of that name already there; "Access is denied" on writing; no `token.txt`; an older `tt_bridge.py` — in the last
three nothing was written. NOT tried: the real `Register-ScheduledTask` and its companions; Windows PowerShell 5.1.
What it hides: nothing of the task but its XML details; it does not run the task.

```powershell
"== W-TT20: AUTO START. WRITES ONE scheduled task, 'SignalMesh TT Bridge': when this Windows user logs on, wait 30 s, then run the execution service in a window (this box logs the user on by itself after a restart). It starts nothing now and stops nothing; the service that runs by hand is not touched; no password is asked or stored =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $b='C:\SignalMeshTerminal\bridge'; $tn='SignalMesh TT Bridge'; $want='01aad078bee76872393cb6a1090c83d393a5741f860edb0b3c0951a9a6285622'; $who=$env:USERDOMAIN+'\'+$env:USERNAME; '-- 1 what the task would run --'; $bad=@(); $c=Get-Command python -ErrorAction SilentlyContinue; $py=$(if($c){ ''+$c.Source }else{ '' }); '   python: '+$(if($py){ $py }else{ 'NOT FOUND' }); if(-not $py){ $bad+='python is not found' }; $f=Join-Path $b 'tt_bridge.py'; $g=$(if(Test-Path $f){ (Get-FileHash -Algorithm SHA256 -Path $f).Hash.ToLower() }else{ 'NOT-THERE' }); '   tt_bridge.py is the file of 5.309: '+($g -eq $want); if($g -ne $want){ $bad+='tt_bridge.py is not the file of 5.309' }; foreach($n in @('tt_bridge_core.py','config.json','bridge_key.pem','token.txt')){ $there=Test-Path (Join-Path $b $n); '   '+$n+' there: '+$there; if(-not $there){ $bad+=$n+' is not there' } }; '   the Windows user it will run as (the one who is pasting this): '+$who; if($bad.Count){ foreach($x in $bad){ '   REFUSED: '+$x }; '-- 2 NOTHING WAS WRITTEN --' } else { '-- 2 the task --'; try{ $old=@(Get-ScheduledTask -TaskName $tn -ErrorAction SilentlyContinue).Count; '   a task of this name was there before: '+($old -gt 0)+$(if($old){ ' (it is written anew)' }else{ '' }); $a=New-ScheduledTaskAction -Execute $py -Argument 'tt_bridge.py run' -WorkingDirectory $b; $t=New-ScheduledTaskTrigger -AtLogOn -User $who; $t.Delay='PT30S'; $s=New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1); $p=New-ScheduledTaskPrincipal -UserId $who -LogonType Interactive -RunLevel Highest; Register-ScheduledTask -TaskName $tn -Action $a -Trigger $t -Settings $s -Principal $p -Description 'SignalMesh Trading Terminal: the execution service, started when this user logs on (block W-TT20)' -Force | Out-Null; '   written' }catch{ '   NOT WRITTEN: '+$_.Exception.Message }; '-- 3 read back from Windows --'; try{ $k=Get-ScheduledTask -TaskName $tn -ErrorAction Stop; $ka=@($k.Actions)[0]; $kt=@($k.Triggers)[0]; '   state: '+$k.State+'   runs as: '+$k.Principal.UserId+'   logon type: '+$k.Principal.LogonType+'   run level: '+$k.Principal.RunLevel; '   when: '+(''+$kt.CimClass.CimClassName -replace 'MSFT_Task','' -replace 'Trigger','')+' of '+$kt.UserId+'   wait first: '+$kt.Delay+'   enabled: '+$kt.Enabled; '   runs: '+$ka.Execute+' '+$ka.Arguments+'   in: '+$ka.WorkingDirectory; '   time limit: '+$k.Settings.ExecutionTimeLimit+' (PT0S = none)   restarts after a failure: '+$k.Settings.RestartCount+' every '+$k.Settings.RestartInterval+'   a second copy at once: '+$k.Settings.MultipleInstances }catch{ '   THE TASK IS NOT THERE: '+$_.Exception.Message } }; '-- 4 now --'; $run=@(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -and $_.CommandLine -like '*tt_bridge.py*' }); '   service processes running now: '+$run.Count+' (not touched; the task starts nothing until the next logon)'; "== W-TT20 done =="
```

### His W-TT20 paste (Windows box, 30 Dec 2026 11:07:43 UTC) — WORD FOR WORD — THE TASK IS WRITTEN

```
== W-TT20: AUTO START. WRITES ONE scheduled task, 'SignalMesh TT Bridge': when this Windows user logs on, wait 30 s, then run the execution service in a window (this box logs the user on by itself after a restart). It starts nothing now and stops nothing; the service that runs by hand is not touched; no password is asked or stored ==
2026-12-30 11:07:43 UTC (this box)
-- 1 what the task would run --
   python: C:\Program Files\Python311\python.exe
   tt_bridge.py is the file of 5.309: True
   tt_bridge_core.py there: True
   config.json there: True
   bridge_key.pem there: True
   token.txt there: True
   the Windows user it will run as (the one who is pasting this): VMI3230873\Administrator
-- 2 the task --
   a task of this name was there before: False
   written
-- 3 read back from Windows --
   state: Ready   runs as: Administrator   logon type: Interactive   run level: Highest
   when: Logon of VMI3230873\Administrator   wait first: PT30S   enabled: True
   runs: C:\Program Files\Python311\python.exe tt_bridge.py run   in: C:\SignalMeshTerminal\bridge
   time limit: PT0S (PT0S = none)   restarts after a failure: 3 every PT1M   a second copy at once: IgnoreNew
-- 4 now --
   service processes running now: 2 (not touched; the task starts nothing until the next logon)
== W-TT20 done ==
```

Read back:
- The task is there as written: Ready, at the logon of Administrator, 30 s wait, in his session, no time limit.
- **NOT PROVEN: that it starts the service.** The task has never run. That is seen at the next restart of the box,
  or when the task is run once by hand after the service in the window has been stopped. Until then "auto start"
  is written, not witnessed.
- The service that runs by hand since 01:40 UTC was not touched (2 processes).

### His first order from the page (30 Dec 2026, between 11:08 and 11:25 UTC) — WORD FOR WORD — NOTHING WAS PLACED

It came while 5.310 was being built. Nobody asked for it.

```
New Order✕
Symbol
Bid
40.885
10 pts · 0 s
Ask
40.895
Type
SELLBUY
VolumeSize by risk %
Volume (lots)
−+
Stop LossTake ProfitDeviation (points)
Now click the chart to set the Stop Loss price (or type it).
Entry40.884
Volume0.01 lots
Stop distance4.116
Risk if the stop is hit41.16 USD · 0.78%
Reward at the target8.84 USD
Reward : risk0.21 : 1
Margin40.90 USD · used after 0.8%
Spread10 pts · 0.025%
Quote age0 s
Volume the risk % gives0.00 lots

* The checks accept this order as it stands now.

NOT EXECUTED — nothing was placed
NOT EXECUTED · guard ORDER_CHECK · order_check gave no answer: (-2, 'Unnamed arguments not allowed') (order #2)
Clear i just try but no order made from terminal. i make on
```

Read back:
- **Order sending is ON, by his own click** ("i make on"). Proof without a paste: the refusal carries the guard
  `ORDER_CHECK`, which only the Windows service gives, and the platform hands a command to the service only while
  `trading_terminal_execution` is ON. When he clicked: NOT SEEN (the audit log has it). This window did not switch it.
  The law of 29 Dec says it stays OFF until R6 has passed on a demo account of its own; R6 is NOT RUN. The switch
  is his, and so is the law: he is told, and it is not touched from here.
- The account is 52901228, DEMO, the v18 bot's own. The symbol is not in the paste (a price of 40.885: NOT SAID).
  Order #1: NOT SEEN.
- **Nothing was placed**: the service asked MetaTrader to check the order and got no answer, so it never sent it.
- **Why, read from MetaTrader's own program file** (package `MetaTrader5` 5.0.6231 for Python 3.11 on Windows, taken
  from PyPI, unpacked and READ with a disassembler, never run; `order_check` starts at 0xe980 of
  `_core.cp311-win_amd64.pyd`): when a keywords dictionary is handed over and the number of unnamed arguments is
  not 0, it writes error -2 with the text "Unnamed arguments not allowed" and returns nothing. When no dictionary
  is handed over, it wants exactly one unnamed argument, the request. `order_send` (0xec70) is built the same way.
  Our `Worker._safe` called `fn(*args, **kwargs)`; with no named arguments that is an EMPTY dictionary, and Python
  hands an empty dictionary to a built-in function of this kind (tried here on a real built-in, Python 3.13:
  `f(req)` hands none, `f(*args, **{})` hands one; Python 3.11 on his box: by its answer above).
- Which version of the package his box holds: NOT SEEN (the text of his refusal is the text in 5.0.6231).
- The fix and its tests are in `docs/CHANGELOG.md` 5.310, part 1. The service file `tt_bridge_core.py` changes
  (v1.0.1, sha256 `024bb9ae973f…`), so the Windows box needs it: block W-TT21 below, after U21.

## BLOCK U21 — WRITES (filed 2026-12-30 11:32 UTC; for 5.310; NOT to be handed before an S0 paste of the same hour and his word "merge")

Linux box `vmi3221804`. Updates the box to 5.310: pulls, builds `app` and `sweeper`, starts both, waits four minutes,
then reads. 5.310 changes the Market Watch of the Trading Terminal (the broker's names; the platform's assets) and
ONE file that only the Windows box runs (`tt_bridge_core.py`), which the platform serves with its hash. No table, no
column, no switch, no setting. It does NOT touch cryptohunter, stockhunter, the database, the Windows box or any
MetaTrader. **While app restarts, the execution service on the Windows box cannot reach the platform; it waits and
asks again by itself.** It stops before anything is built when the branch is not `claude/quirky-davinci-8wvfxd`, when
the running version is neither 5.309 nor 5.310, or when the pull does not bring 5.310. Part 2 is read-only. It is
U20's line with the two version numbers moved, the words after the switches changed (order sending is no longer
known to be OFF: it prints what stands), and two lines added that print each account's Market Watch as 5.310 makes it.
Tried on a stand-in at 11:32 UTC (fake docker / git / sleep / df; part 2 for real against the 5.310 tree on a sqlite
file with the page switch ON, one service, one account whose broker list holds USTEC and not US100, the real app
answering on port 8000): the good path printed `USTEC` in the list and no `US100`, five files with
`tt-bridge-core.py 024bb9ae973f`, pages 302, started app and sweeper; wrong branch, box on 5.308, a pull that brings
nothing, a pull that fails, a build that fails: nothing was started; already on 5.310: builds and starts again.
NOT tried: real docker, the real box, Postgres.
What it hides: the build's own output is shown as it comes; `cut -c1-520` and `tail -n 26` cut part 2 (a Market
Watch of 32 names is about 270 characters); the Traceback count is of the last 6 minutes only.
Correct output: `app 5.310  sweeper 5.310`, tables 9 of 9, `trading_terminal ON`, `trading_terminal_execution` as he
left it, a Market Watch line with `USTEC` and without `US100`, four pages 302, `tt-bridge-core.py 024bb9ae973f`,
Traceback 0 and 0, `== U21 done ==`.

```bash
cd /srv/brotherbot && echo "== U21: update the box to 5.310 (RESTARTS app and sweeper; cryptohunter and stockhunter are not touched; the two switches of the Trading Terminal are not changed) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.309" ] || [ "$v" = "5.310" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.310"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --" ; docker compose exec -T app python -c $'import urllib.request, urllib.error\nfrom sqlalchemy import func, inspect\nfrom app.database import SessionLocal, engine\nfrom app.models.tt import TTAccount, TTBridge, TTCommand\nfrom app.services.tt import core\nnames = sorted(t for t in inspect(engine).get_table_names() if t.startswith("tt_"))\nprint("  tables:", len(names), "of 9 |", " ".join(names))\ndb = SessionLocal()\ntry:\n    f = core.flags(db)\n    print("  switches: trading_terminal", "ON" if f["module"] else "OFF", "| trading_terminal_execution", "ON" if f["execution"] else "OFF", "| an update changes neither: each stands as it was last clicked")\n    print("  rows: execution services", db.query(func.count(TTBridge.id)).scalar(), "| accounts", db.query(func.count(TTAccount.id)).scalar(), "| commands", db.query(func.count(TTCommand.id)).scalar())\n    from app.models.tt import TTState\n    from app.services.tt import watch as W\n    for a in db.query(TTAccount).order_by(TTAccount.id):\n        o = W.watch_for(db, a, db.get(TTState, a.id))\n        print("  Market Watch of account", a.id, "(5.310):", len(o["watch"]), "names, automatic", o["auto"], "|", " ".join(o["watch"]))\n        print("    platform assets this broker offers under no known name:", " ".join(o["not_offered"]) or "none")\nfinally:\n    db.close()\nclass N(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\no = urllib.request.build_opener(N)\nout = []\nfor p in ("/trading-terminal", "/trading-terminal/accounts", "/trading-terminal/strategies", "/trading-terminal/state.json"):\n    try:\n        c = o.open("http://127.0.0.1:8000" + p, timeout=15).status\n    except urllib.error.HTTPError as e:\n        c = e.code\n    except Exception as e:\n        c = type(e).__name__\n    out.append(p + " " + str(c))\nprint("  without a login (302 or 303 = sent to the login page; 404 = the route is not there):", " | ".join(out))\ndl = []\nfor n in ("tt-accept.py", "tt-bridge.py", "tt-bridge-core.py", "tt-fake-mt5.py", "tt-requirements.txt"):\n    try:\n        h = o.open("http://127.0.0.1:8000/downloads/" + n + ".sha256", timeout=15).read().decode().strip()\n    except Exception as e:\n        h = type(e).__name__\n    dl.append(n + " " + (h[:12] if len(h) == 64 else "NOT SERVED (" + h[:20] + ")"))\nprint("  files for the Windows box, each with its hash:", " | ".join(dl))\nimport fastapi, starlette\nprint("  web framework in this build: fastapi", fastapi.__version__, "starlette", starlette.__version__)' < /dev/null 2>&1 | cut -c1-520 | tail -n 26 ; echo "Traceback lines since the restart: app $(docker compose logs --since 6m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 6m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== U21 done ==" ; }
```

## BLOCK W-TT21 — Windows, WRITES ONE FILE and STARTS the service by hand (filed 2026-12-30 11:32 UTC; NOT to be handed before his U21 paste shows `tt-bridge-core.py 024bb9ae973f`)

Windows box `VMI3230873`, a new PowerShell window, AFTER he pressed Ctrl+C in the window where the service runs. It
is W-TT18's line for the other file: fetches `tt_bridge_core.py` of 5.310 beside the folder, puts it in place only
when the file, the platform's hash and the hash written here agree, checks that `tt_bridge.py` is still the file of
5.309 and that the key, the config and the token are there, then starts the service in that window. It refuses and
fetches nothing while a service process still runs. It does not read or change the order switch.
**With order sending ON on the platform, the service started here SENDS the next order from the page to the broker
(account 52901228, DEMO, the v18 bot's own).**
Tried on a stand-in at 11:31 UTC (PowerShell 7.4.6, made-up process list and fetch; the real service file started
and ended after 4 s): good (file replaced, `SignalMesh TT bridge 1.0.1 starting`); the old service still running;
a file changed on the way; the platform not reachable; no `token.txt` — in the last four nothing was started, and
in the first three of those the old file stayed. NOT tried: Windows PowerShell 5.1, the real fetch.
What it hides: nothing of the service's own lines. Correct output: `MATCH`, five `True`, then the service's lines
`SignalMesh TT bridge 1.0.1 starting`, `key confirmed`, `account 1: worker started`, `account 1: connected`.

```powershell
"== W-TT21: fetch tt_bridge_core.py of 5.310 by its hash, then START the execution service again in THIS window (press Ctrl+C in the service's window FIRST and wait for its line 'stopping'; WRITES one file in C:\SignalMeshTerminal\bridge; removes only its own side folder _incoming; stops nothing; the service starts MetaTrader only as OUR copy for the account on the page; it does not read or change the order switch of the platform) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $b='C:\SignalMeshTerminal\bridge'; $u='https://app.signalmesh.dev/downloads/'; $list=@(,@('tt-bridge-core.py','tt_bridge_core.py','024bb9ae973f232ffb5a104e5174a00ddd4e84769a9742d937a0e661dff39cb0')); $main='01aad078bee76872393cb6a1090c83d393a5741f860edb0b3c0951a9a6285622'; try{ [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12 }catch{}; '-- 1 the old service must have ended --'; $run=@(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -and $_.CommandLine -like '*tt_bridge.py*' }); '   service processes still running: '+$run.Count+' (0 is correct)'; if($run.Count){ '   REFUSED: the old service still runs. Press Ctrl+C in ITS window, wait for its line stopping (up to 15 s), then paste this block again.'; '-- 2 NOTHING WAS FETCHED, NOTHING WAS STARTED --' } else { '-- 2 the file: fetched beside the folder first, put in place only when it matches three ways --'; $t=Join-Path $b '_incoming'; if(Test-Path $t){ Remove-Item -Recurse -Force $t }; New-Item -ItemType Directory -Force $t | Out-Null; $ok=$true; foreach($e in $list){ $p=Join-Path $t $e[1]; try{ Invoke-WebRequest -Uri ($u+$e[0]) -UseBasicParsing -TimeoutSec 60 -OutFile $p; $g=(Get-FileHash -Algorithm SHA256 -Path $p).Hash.ToLower(); $s=(''+(Invoke-WebRequest -Uri ($u+$e[0]+'.sha256') -UseBasicParsing -TimeoutSec 20).Content).Trim().ToLower(); $m=(($g -eq $e[2]) -and ($s -eq $e[2])); '   '+$e[1]+'   '+(Get-Item $p).Length+' bytes   sha256 '+$g.Substring(0,12)+'...   '+$(if($m){ 'MATCH' }else{ 'DOES NOT MATCH (file '+$g.Substring(0,12)+' platform '+$(if($s.Length -ge 12){ $s.Substring(0,12) }else{ 'no hash' })+' expected '+$e[2].Substring(0,12)+')' }); if(-not $m){ $ok=$false } }catch{ '   '+$e[1]+'   NOT FETCHED: '+$_.Exception.Message; $ok=$false } }; if($ok){ foreach($e in $list){ Move-Item -Force (Join-Path $t $e[1]) (Join-Path $b $e[1]) }; Remove-Item -Recurse -Force $t; '   it matches: in place in '+$b } else { Remove-Item -Recurse -Force $t; '   NO MATCH: nothing was put in place; the old file stays as it was' }; '-- 3 what is there now --'; $bad=@(); foreach($e in @(@('tt_bridge_core.py',$list[0][2],'5.310'),@('tt_bridge.py',$main,'5.309, unchanged'))){ $p=Join-Path $b $e[0]; $g=$(if(Test-Path $p){ (Get-FileHash -Algorithm SHA256 -Path $p).Hash.ToLower() }else{ 'NOT-THERE' }); '   '+$e[0]+' is the file of '+$e[2]+': '+($g -eq $e[1]); if($g -ne $e[1]){ $bad+=$e[0]+' is not the file of '+$e[2] } }; foreach($n in @('config.json','bridge_key.pem','token.txt')){ $there=Test-Path (Join-Path $b $n); '   '+$n+' there: '+$there; if(-not $there){ $bad+=$n+' is not there' } }; if($bad.Count){ foreach($x in $bad){ '   REFUSED: '+$x }; '-- 4 NOTHING WAS STARTED --' } else { '-- 4 the service''s own words from here on; LEAVE THIS WINDOW OPEN (Ctrl+C or closing it ends the service) --'; Set-Location $b; python tt_bridge.py run; '   the service ended with code '+$LASTEXITCODE } }; "== W-TT21 done =="
```

### His two questions while 5.310 was tested (30 Dec 2026, about 11:40 UTC) — WORD FOR WORD

```
Why it is very hard synchronized real data to terminal. this terminal should not store data in signalmash is it?
So 2 times copy history so signalmash spece will dead quick
```

Answered: the Trading Terminal keeps a MIRROR (the browser cannot reach MetaTrader: MetaTrader -> our service ->
the platform -> the browser). `tt_state` is one row per account, overwritten; `tt_bars` one row per account, symbol
and timeframe (the last 500 bars), overwritten; `tt_deals` and `tt_hist_orders` one row per ticket, never twice.
Quotes are not kept as history. Disk on his paste of that day: 108G free of 193G.

### His S0 paste (Linux box, 30 Dec 2026 11:59:38 UTC) and the merge of pull request 238 — WORD FOR WORD

```
== S0: the live state a new window starts from (READ-ONLY) ==
box clock 2026-12-30 11:59:38 UTC
branch claude/quirky-davinci-8wvfxd  head 5e6b7a6
app 5.309  sweeper 5.309
-- 1 the containers --
app  Up 11 hours (healthy)
cryptohunter  Up 2 days
db  Up 13 days (healthy)
redis  Up 13 days
stockhunter  Up 3 days
sweeper  Up 11 hours
-- 2 the platform's watchers that are not GREEN --
shared_signal_ids · AMBER · 12-30 11:57 UTC · last 7 days: 4 sender id(s) named more than one signal, each kept as its own row (identity-v1: one signal = arm + id + symbol) · e.g. PB-SELL--98605000, PB-SELL-20261228194500, SS-SELL-20261228103000
mt5_outside_witness · RED · 12-30 11:57 UTC · DIFFERENCES FOUND — MT5 52834417: DIFFERENCES FOUND — DIFFERENCES FOUND: 2 of 310 series differ · 310 series (308 MATCH, 2 DIFFERENCES, 0 NOT COMPARED), 264740 bars compared, 264738 identical, MISSING
watcher rows: 20   GREEN 18   newest run 12-30 11:57 UTC
-- 3 the newest three comparisons of MT5 against the platform --
received (UTC) | login | series | differ | compared | missing | extra | different | shifted | clock
12-30 02:21 | 52834417 | 310 | 2 | 264740 | 0 | 0 | 2 | 0 | AGREE
12-29 02:20 | 52834417 | 310 | 3 | 265088 | 0 | 0 | 10 | 0 | AGREE
12-28 02:22 | 52834417 | 310 | 2 | 265015 | 0 | 0 | 9 | 0 | AGREE
-- 4 the nightly backup and its off-server receipt --
last backup: file brotherbot-20261229-2222.dump  bytes 1409825706  ok True  finished 2026-12-29T22:40:59Z  reason
off-server receipt: file brotherbot-20261229-2222.dump  host VMI3230873  at 2026-12-29T23:20:22Z
  the receipt names the last backup: True   same sha256: True
-- 5 the last 24 hours --
Traceback lines: app 0  sweeper 0
disk: 108G free of 193G, 45% used
== S0 done == if all done then merge and give update command for box sir
```

Read back:
- Branch `claude/quirky-davinci-8wvfxd`, head `5e6b7a6`, app and sweeper 5.309, six containers Up, the two standing
  rows only (`mt5_outside_witness` RED, now 2 of 310 series; `shared_signal_ids` AMBER), the backup of 29 Dec with
  its off-server receipt (True, True), Traceback 0 and 0, disk 108G free.
- **His word, in the same message: "if all done then merge and give update command for box sir".** Pull request
  238 was marked ready and merged at 12:12 UTC with the tested head `11d0b6a` named in the call: merge commit
  `45ee8f7`, its tree identical to the tested one (`8ecf237`). U21 was handed at 12:13 UTC.

### U21, the FIRST run (30 Dec 2026, started about 12:15 UTC) — his paste, WORD FOR WORD — IT NEVER FINISHED

```
=> [ 4/16] RUN pip install --no-cache-dir -r requirements.txt                                                    54.2s
 => => # Downloading pycparser-3.12-py3-none-any.whl (62 kB)
 => => # Installing collected packages: websockets, uvloop, tzdata, typing-extensions, pyyaml, python-multipart, python
 => => # -dotenv, PyJWT, pygments, pycparser, psycopg-binary, pluggy, packaging, MarkupSafe, iniconfig, idna, httptools
 => => # , h11, click, certifi, annotated-types, annotated-doc, uvicorn, typing-inspection, sqlalchemy, pytest, pydanti
 => => # c-core, psycopg, opentelemetry-api, jinja2, httpcore, cffi, anyio, watchfiles, starlette, pydantic, httpx, cry
 => => # ptography, pydantic-settings, fastapi

30 min till now no response
```

Read back: the build stood at its package step after 54 seconds. Whether it still ran or the window had frozen
could not be told from this. S1 below was written for a second window.

## BLOCK S1 — Linux, READ-ONLY (filed 2026-12-30 15:46 UTC; handed 12:58 UTC against the paste above)

Linux box `vmi3221804`, a SECOND window. Reads the branch, the head, the version in the files, the version that
runs, the containers, any build process with its running time, load, memory and disk. Tried on a stand-in (fake
docker and git; the process line checked against a real process). NOT tried: the box. What it hides: lines cut
at 150 characters; part 2 lists only build, pip and wait processes.

```bash
cd /srv/brotherbot && echo "== S1: is the build still running? (READ-ONLY; run it in a SECOND window and leave the first window as it is) ==" ; date -u "+%Y-%m-%d %H:%M:%S UTC" ; echo "branch $(git rev-parse --abbrev-ref HEAD)  head $(git rev-parse --short HEAD)  the files say $(grep -o 'VERSION = "[0-9.]*"' app/version.py)" ; echo "running now: app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-60)" ; echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 build processes: pid, running for, cpu %, memory %, command (no line = no build is running) --" ; ps -eo pid,etime,pcpu,pmem,args | grep -E "compose (build|up)|buildx|pip install|sleep 240" | grep -v grep | cut -c1-150 ; echo "-- 3 the machine --" ; uptime ; free -m | sed -n 1,3p ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== S1 done =="
```

### His S1 paste (30 Dec 2026 13:20:43 UTC) — WORD FOR WORD — THE WHOLE MACHINE HAD RESTARTED

```
== S1: is the build still running? (READ-ONLY; run it in a SECOND window and leave the first window as it is) ==
2026-12-30 13:20:43 UTC
branch claude/quirky-davinci-8wvfxd  head 45ee8f7  the files say VERSION = "5.310"
running now: app 5.309  sweeper 5.309
-- 1 the containers --
app  Up About an hour (healthy)
cryptohunter  Up About an hour
db  Up About an hour (healthy)
redis  Up About an hour
stockhunter  Up About an hour
sweeper  Up About an hour
-- 2 build processes: pid, running for, cpu %, memory %, command (no line = no build is running) --
-- 3 the machine --
 14:20:49 up  1:03,  1 user,  load average: 6.03, 5.42, 4.64
               total        used        free      shared  buff/cache   available
Mem:           11960        4652        4626         251        3225        7308
Swap:           4095           0        4095
disk: 108G free of 193G, 45% used
== S1 done == another window till now runing
```

Read back:
- **The machine is "up 1:03" and EVERY container reads "Up About an hour"**, the database and redis too (13 days
  in the S0 of 11:59). The Linux machine restarted at about 12:17 UTC, about a minute into the build. The first
  window showed a frozen picture: its connection died with the machine.
- No build process. The files are 5.310, the running code is 5.309: **the update did not happen.**
- Load 6.03, 5.42, 4.64. Memory 7.3 GB available of 11.9, no swap in use.

## BLOCK S2 — Linux, READ-ONLY (filed 2026-12-30 15:46 UTC; handed 13:25 UTC against the S1 paste)

Linux box. Reads when the machine started, the starts it remembers, the last lines of the system log before the
restart, any memory-killer or kernel-fault line, the restarts on record, and what is busy now. Login lines and any
line with "password", "token" or "secret" are left out on purpose; part 5 shows program names, not arguments.
Tried on a stand-in with made-up system logs and once with none. NOT tried: the box. Lines are cut at 220.

```bash
cd /srv/brotherbot && echo "== S2: why did the box restart, and what is busy now? (READ-ONLY) ==" ; date -u "+%Y-%m-%d %H:%M:%S UTC" ; echo "up since $(uptime -s) (the box's own clock)   processors: $(nproc)" ; echo "-- 1 the starts this machine remembers (newest last) --" ; journalctl --list-boots --no-pager 2>&1 | tail -n 4 | cut -c1-160 ; echo "-- 2 the last 25 lines written BEFORE the restart (login lines are left out) --" ; journalctl -b -1 -n 60 --no-pager -o short-iso 2>&1 | grep -viE "sshd|password|token|secret" | tail -n 25 | cut -c1-220 ; echo "-- 3 memory killer or kernel fault before the restart (no line = none was written) --" ; journalctl -b -1 -k --no-pager -o short-iso 2>&1 | grep -iE "out of memory|oom-kill|killed process|panic|hung task|soft lockup|I/O error" | tail -n 8 | cut -c1-220 ; echo "-- 4 restarts and shutdowns on record (newest first) --" ; last -x -F 2>&1 | grep -E "^(reboot|shutdown)" | head -n 4 | cut -c1-120 ; echo "-- 5 what is busy now: containers, then processes (cpu %, memory %, running for, user, program) --" ; docker stats --no-stream --format '{{.Name}}  cpu {{.CPUPerc}}  memory {{.MemUsage}}' < /dev/null 2>&1 | cut -c1-120 ; ps -eo pcpu,pmem,etime,user,comm --sort=-pcpu | head -n 9 ; echo "== S2 done =="
```

### His S2 paste (30 Dec 2026 13:31:44 UTC) — WORD FOR WORD — THE MACHINE STOPPED DEAD; WHY IS NOT KNOWN

```
== S2: why did the box restart, and what is busy now? (READ-ONLY) ==
2026-12-30 13:31:44 UTC
up since 2026-12-30 13:17:16 (the box's own clock)   processors: 6
-- 1 the starts this machine remembers (newest last) --
 -3 e1def75fb2db4d5ba11354454688be8c Wed 2026-09-23 05:48:05 CEST Sun 2026-10-18 14:38:58 CEST
 -2 7d23b5ba217d4e8895f7bdc3ce0db7fe Sun 2026-10-18 15:01:50 CEST Wed 2026-12-16 19:55:22 CET
 -1 e9491a8f74af41218e9319e1b869bc5d Wed 2026-12-16 19:55:51 CET  Wed 2026-12-30 13:16:25 CET
  0 ade6e9bcc050427aafdad088cd8ad264 Wed 2026-12-30 13:18:26 CET  Wed 2026-12-30 14:31:20 CET
-- 2 the last 25 lines written BEFORE the restart (login lines are left out) --
2026-12-30T13:09:58+01:00 vmi3221804 python3[1292028]:   [shadow    ] US30|?|NEW_YORK|TREND            n=  1 sep=  -15.42 lift=  -15.42 trust=0.222
2026-12-30T13:09:58+01:00 vmi3221804 python3[1292028]:   [shadow    ] EURUSD|?|LONDON|TREND            n=  1 sep=  -18.26 lift=  -18.26 trust=0.213
2026-12-30T13:09:58+01:00 vmi3221804 python3[1292028]:   [shadow    ] USTEC|?|LONDON|TREND             n=  2 sep=  -13.22 lift=  -26.44 trust=0.2
2026-12-30T13:09:58+01:00 vmi3221804 python3[1292028]:   [shadow    ] US30|?|ASIAN|RANGE               n=  2 sep=  -15.43 lift=  -30.86 trust=0.189
2026-12-30T13:09:58+01:00 vmi3221804 python3[1292028]:   [shadow    ] USTEC|?|ASIAN|TREND              n=  1 sep=  -32.02 lift=  -32.02 trust=0.201
2026-12-30T13:09:58+01:00 vmi3221804 python3[1292028]:   [shadow    ] BITCOIN|?|NEW_YORK|TREND         n=  2 sep=  -17.33 lift=  -34.66 trust=0.265
2026-12-30T13:09:58+01:00 vmi3221804 python3[1292028]:   [shadow    ] US30|?|ASIAN|TREND               n=  1 sep=  -37.62 lift=  -37.62 trust=0.2
2026-12-30T13:09:58+01:00 vmi3221804 python3[1292028]:   [shadow    ] USDJPY|?|NEW_YORK|TREND          n=  3 sep=  -42.77 lift=  -46.95 trust=0.167
2026-12-30T13:09:58+01:00 vmi3221804 python3[1292028]: wrote /home/shyam/brother_sniper_v7/learning/brain_scorecard.json
2026-12-30T13:10:22+01:00 vmi3221804 brother-brain[927667]: INFO:     127.0.0.1:44112 - "GET /health HTTP/1.1" 200 OK
2026-12-30T13:10:52+01:00 vmi3221804 brother-brain[927667]: INFO:     127.0.0.1:44320 - "GET /health HTTP/1.1" 200 OK
2026-12-30T13:11:22+01:00 vmi3221804 brother-brain[927667]: INFO:     127.0.0.1:51900 - "GET /health HTTP/1.1" 200 OK
2026-12-30T13:11:52+01:00 vmi3221804 brother-brain[927667]: INFO:     127.0.0.1:55284 - "GET /health HTTP/1.1" 200 OK
2026-12-30T13:12:22+01:00 vmi3221804 brother-brain[927667]: INFO:     127.0.0.1:49102 - "GET /health HTTP/1.1" 200 OK
2026-12-30T13:12:47+01:00 vmi3221804 gunicorn[927736]: 2026-12-30 13:12:47,896 [INFO] [MON] alive — 0 open trades
2026-12-30T13:12:52+01:00 vmi3221804 brother-brain[927667]: INFO:     127.0.0.1:60540 - "GET /health HTTP/1.1" 200 OK
2026-12-30T13:13:23+01:00 vmi3221804 brother-brain[927667]: INFO:     127.0.0.1:48896 - "GET /health HTTP/1.1" 200 OK
2026-12-30T13:13:54+01:00 vmi3221804 brother-brain[927667]: INFO:     127.0.0.1:59826 - "GET /health HTTP/1.1" 200 OK
2026-12-30T13:14:25+01:00 vmi3221804 brother-brain[927667]: INFO:     127.0.0.1:57084 - "GET /health HTTP/1.1" 200 OK
2026-12-30T13:14:55+01:00 vmi3221804 brother-brain[927667]: INFO:     127.0.0.1:55476 - "GET /health HTTP/1.1" 200 OK
2026-12-30T13:15:14+01:00 vmi3221804 python3[927640]: 2026-12-30T12:15:13.980903+00:00 ETHUSD BUY score=10 posted=False
2026-12-30T13:15:14+01:00 vmi3221804 python[927638]: [2026-12-30T12:15:14.639683+00:00] cycle done: analyzed=12 skipped_full_slot=0 equity=$11203
2026-12-30T13:15:25+01:00 vmi3221804 brother-brain[927667]: INFO:     127.0.0.1:45938 - "GET /health HTTP/1.1" 200 OK
2026-12-30T13:15:55+01:00 vmi3221804 brother-brain[927667]: INFO:     127.0.0.1:50558 - "GET /health HTTP/1.1" 200 OK
2026-12-30T13:16:25+01:00 vmi3221804 brother-brain[927667]: INFO:     127.0.0.1:54614 - "GET /health HTTP/1.1" 200 OK
-- 3 memory killer or kernel fault before the restart (no line = none was written) --
-- 4 restarts and shutdowns on record (newest first) --
reboot   system boot  6.8.0-155-generi Wed Dec 30 13:17:35 2026   still running
reboot   system boot  6.8.0-155-generi Wed Dec 16 19:55:45 2026   still running
shutdown system down  6.8.0-147-generi Wed Dec 16 19:55:22 2026 - Wed Dec 16 19:55:45 2026  (00:00)
reboot   system boot  6.8.0-147-generi Sun Oct 18 15:01:47 2026 - Wed Dec 16 19:55:22 2026 (59+05:53)
-- 5 what is busy now: containers, then processes (cpu %, memory %, running for, user, program) --
brotherbot-app-1  cpu 89.80%  memory 873.3MiB / 11.68GiB
brotherbot-sweeper-1  cpu 109.75%  memory 796.4MiB / 3GiB
brotherbot-cryptohunter-1  cpu 3.71%  memory 154.5MiB / 11.68GiB
brotherbot-stockhunter-1  cpu 0.00%  memory 347.9MiB / 11.68GiB
care-worker-1  cpu 0.00%  memory 78.83MiB / 11.68GiB
care-web-1  cpu 1.28%  memory 77.82MiB / 11.68GiB
care-backup-1  cpu 0.00%  memory 740KiB / 11.68GiB
care-db-1  cpu 6.64%  memory 25.35MiB / 11.68GiB
care-redis-1  cpu 11.08%  memory 8.039MiB / 11.68GiB
signalmesh-terminal  cpu 123.50%  memory 385.2MiB / 2GiB
taksunuspa-app-1  cpu 0.07%  memory 218MiB / 11.68GiB
taksunuspa-db-1  cpu 0.00%  memory 37.83MiB / 11.68GiB
lokaldowoz-app-1  cpu 0.01%  memory 199.8MiB / 512MiB
lokaldowoz-db-1  cpu 0.00%  memory 36.96MiB / 512MiB
lokaldowoz-redis-1  cpu 24.13%  memory 3.578MiB / 128MiB
balispa-balispa-1  cpu 0.01%  memory 106.6MiB / 256MiB
brotherbot-db-1  cpu 51.66%  memory 372.3MiB / 11.68GiB
brotherbot-redis-1  cpu 2.55%  memory 6.648MiB / 11.68GiB
%CPU %MEM     ELAPSED USER     COMMAND
88.2  0.0       00:00 shyam    head
64.7  0.0       00:00 shyam    ps
53.3  6.8    01:10:41 shyam    python
44.0  3.2    01:11:05 shyam    uvicorn
27.4  1.6       00:39 70       postgres
20.7  1.9    01:10:31 shyam    python3.12
18.7  2.0    01:10:31 shyam    python3.12
12.7  2.0    01:10:31 shyam    python3.12
== S2 done ==
```

Read back:
- **No shutdown was written.** The system log of the run before ends at 13:16:25 (box clock, UTC+1) with an
  ordinary line; the next start is 13:17:35. `last -x` has no shutdown record for today (16 Dec has one: that was
  a restart on purpose, with a new kernel). No memory-killer and no kernel-fault line; a machine that dies hard
  often cannot write one, so this does not clear the build.
- **Why: NOT KNOWN.** The same build ran on 29 Dec and at 01:20 UTC this day without it.
- This machine also holds the v18 brain, the v7 bot (its own line at 12:12:47 UTC: `0 open trades`), `care`,
  `taksunuspa`, `lokaldowoz`, `balispa` and the main Terminal. All of them stopped with it. Whether the brain and
  the bot came back correctly: NOT LOOKED AT from here (their own windows).
- Busy 70 minutes after the start: app 90%, sweeper 110%, the main Terminal 123%, the database 52%, on 6
  processors. Whether that is catch-up: NOT KNOWN.
- He was told: wait, and look in the provider's panel. He was asked whether to run U21 again.

### The first window, at last (his paste after S2) — WORD FOR WORD

```
=> [ 4/16] RUN pip install --no-cache-dir -r requirements.txt                                                    54.2s
 => => # Downloading pycparser-3.12-py3-none-any.whl (62 kB)
 => => # Installing collected packages: websockets, uvloop, tzdata, typing-extensions, pyyaml, python-multipart, python
 => => # -dotenv, PyJWT, pygments, pycparser, psycopg-binary, pluggy, packaging, MarkupSafe, iniconfig, idna, httptools
 => => # , h11, click, certifi, annotated-types, annotated-doc, uvicorn, typing-inspection, sqlalchemy, pytest, pydanti
 => => # c-core, psycopg, opentelemetry-api, jinja2, httpcore, cffi, anyio, watchfiles, starlette, pydantic, httpx, cry
 => => # ptography, pydantic-settings, fastapi
client_loop: send disconnect: Connection reset

C:\Users\sabuj>
```

Read back: `Connection reset`: the line to the machine was cut, which fits the stop at 12:17 UTC.

### U21, the SECOND run, by his own choice (his paste of about 14:35 UTC) — WORD FOR WORD — THE BOX IS ON 5.310

```
app 5.310  sweeper 5.310  head 45ee8f7
-- 1 the containers --
app  Up 4 minutes (healthy)
cryptohunter  Up 2 hours
db  Up 2 hours (healthy)
redis  Up 2 hours
stockhunter  Up 2 hours
sweeper  Up 4 minutes
-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --
  tables: 9 of 9 | tt_accounts tt_bars tt_bridges tt_commands tt_deals tt_events tt_hist_orders tt_state tt_strategies
  switches: trading_terminal ON | trading_terminal_execution ON | an update changes neither: each stands as it was last clicked
  rows: execution services 1 | accounts 1 | commands 4
  Market Watch of account 1 (5.310): 28 names, automatic True | XAUUSD XAGUSD EURUSD GBPUSD USDJPY USTEC US500 US30 ETHUSD AAPL.NAS-24 ADAUSD ANT.NAS-24 AUDUSD BNBUSD BTCUSD DOTUSD EURGBP EURJPY GBPJPY DE40 LTCUSD NVDA.NAS-24 NZDUSD XTIUSD SOLUSD USDCAD USDCHF XRPUSD
    platform assets this broker offers under no known name: DXY US02Y US10Y UST10Y VIX
  without a login (302 or 303 = sent to the login page; 404 = the route is not there): /trading-terminal 302 | /trading-terminal/accounts 302 | /trading-terminal/strategies 302 | /trading-terminal/state.json 302
  files for the Windows box, each with its hash: tt-accept.py 0a46610acb13 | tt-bridge.py 01aad078bee7 | tt-bridge-core.py 024bb9ae973f | tt-fake-mt5.py c4cf301ff761 | tt-requirements.txt 0c33071a62c6
  web framework in this build: fastapi 0.170.6 starlette 1.11.2
Traceback lines since the restart: app 0  sweeper 0
disk: 108G free of 193G, 45% used
== U21 done ==
```

Read back:
- The first lines (the date, the pull, the build) are NOT in the paste: NOT SEEN. When he started it: NOT SAID.
- `app 5.310  sweeper 5.310  head 45ee8f7`; app and sweeper "Up 4 minutes", the others "Up 2 hours" (since the stop
  of 12:17); tables 9 of 9; **`trading_terminal ON | trading_terminal_execution ON`**; rows 1, 1, **commands 4**
  (four order attempts, all before the fix reached the Windows box; what became of each: NOT SEEN).
- **The Market Watch as 5.310 makes it: 28 names, automatic, `USTEC` and no `US100`.** Platform assets this broker
  offers under no known name: DXY, US02Y, US10Y, UST10Y, VIX.
- Pages 302; `tt-bridge-core.py 024bb9ae973f`; Traceback 0 and 0.
- **This build took fastapi 0.170.6 and starlette 1.11.2** (`requirements.txt` does not pin them; the suite ran
  on 0.170.3). Noticed, not changed.

### His W-TT21 paste (Windows box, 30 Dec 2026 15:21:52 UTC), with the service's lines before it — WORD FOR WORD — REFUSED, NOTHING CHANGED

```
2026-12-30 15:30:03,264 WARNING tt_bridge.worker account 1: state not delivered (PlatformError)
2026-12-30 15:30:07,423 WARNING tt_bridge.worker account 1: state not delivered (PlatformError)
2026-12-30 15:30:07,501 WARNING tt_bridge platform: sync: HTTP 502
2026-12-30 15:30:11,567 WARNING tt_bridge.worker account 1: state not delivered (PlatformError)
2026-12-30 15:30:12,738 WARNING tt_bridge platform: sync: HTTP 502
2026-12-30 15:30:15,719 WARNING tt_bridge.worker account 1: state not delivered (PlatformError)
2026-12-30 15:30:17,774 WARNING tt_bridge platform: hello: HTTP 502
2026-12-30 15:30:20,029 WARNING tt_bridge.worker account 1: state not delivered (PlatformError)
2026-12-30 15:30:22,802 WARNING tt_bridge platform: hello: HTTP 502
2026-12-30 15:30:24,192 WARNING tt_bridge.worker account 1: state not delivered (PlatformError)
2026-12-30 15:30:27,817 WARNING tt_bridge platform: hello: HTTP 502
2026-12-30 15:30:28,225 WARNING tt_bridge.worker account 1: state not delivered (PlatformError)
2026-12-30 15:30:32,286 WARNING tt_bridge.worker account 1: state not delivered (PlatformError)
2026-12-30 15:30:32,841 WARNING tt_bridge platform: hello: HTTP 502
2026-12-30 15:30:36,496 WARNING tt_bridge.worker account 1: state not delivered (PlatformError)
2026-12-30 15:30:37,883 WARNING tt_bridge platform: hello: HTTP 502
2026-12-30 15:30:40,530 WARNING tt_bridge.worker account 1: state not delivered (PlatformError)
2026-12-30 15:30:42,928 WARNING tt_bridge platform: hello: HTTP 502
2026-12-30 15:30:44,611 WARNING tt_bridge.worker account 1: state not delivered (PlatformError)
2026-12-30 15:30:47,942 WARNING tt_bridge platform: hello: HTTP 502
2026-12-30 15:30:48,648 WARNING tt_bridge.worker account 1: state not delivered (PlatformError) . windows vps restarted. == W-TT21: fetch tt_bridge_core.py of 5.310 by its hash, then START the execution service again in THIS window (press Ctrl+C in the service's window FIRST and wait for its line 'stopping'; WRITES one file in C:\SignalMeshTerminal\bridge; removes only its own side folder _incoming; stops nothing; the service starts MetaTrader only as OUR copy for the account on the page; it does not read or change the order switch of the platform) ==
2026-12-30 15:21:52 UTC (this box)
-- 1 the old service must have ended --
   service processes still running: 2 (0 is correct)
   REFUSED: the old service still runs. Press Ctrl+C in ITS window, wait for its line stopping (up to 15 s), then paste this block again.
-- 2 NOTHING WAS FETCHED, NOTHING WAS STARTED --
== W-TT21 done == need to fix this cmd will run inside system do not need to cmd screen in deshktop.
```

Read back:
- The lines of 15:30 (the box's clock, 14:30 UTC) are the service while the Linux box restarted for U21: HTTP 502,
  state not delivered. It kept asking, as it should.
- **"windows vps restarted."** The Windows box had restarted too (W-TT22 below reads when).
- W-TT21 found 2 service processes and refused: nothing fetched, nothing started. Correct. Nobody had started
  that service by hand after the restart: the task of W-TT20 had.
- **His word: "need to fix this cmd will run inside system do not need to cmd screen in deshktop."** The service
  is to run without a console window on the desktop.

## BLOCK W-TT22 — Windows, WRITES ONE FILE, CHANGES THE TASK'S ACTION, STARTS THE TASK (filed 2026-12-30 15:46 UTC; handed 15:30 UTC on his word above, BEFORE it was filed here, and he was told so)

Windows box `VMI3230873`, after Ctrl+C in the service's window. W-TT21's fetch, word for word (the file is put in
place only when three hashes agree), then: the task `SignalMesh TT Bridge` keeps its trigger, its user and its
settings and gets a new action, `powershell.exe -NoProfile -WindowStyle Hidden -Command "& '<python>' tt_bridge.py
run"` in the same folder; the task is started; the service's words are read from `logs\supervisor.log` and
`logs\worker_1.log` (only lines written after the start), for up to 60 s.
**Why a hidden PowerShell and not `pythonw.exe` or a Windows service:** the service is a console program that was
only ever seen to work with a console and in his desktop session. Under `pythonw.exe` the worker has no error
stream and its log lines would go into the pipe that carries its status to the supervisor (`setup_logging`:
`console or sys.stdout`); that needs a change of code and a Windows test. A Windows service has no desktop for
MetaTrader (never tried). A hidden console changes nothing the service can see.
It refuses and changes nothing while a service process runs. If the task cannot be changed, it says so and starts
the task as it was (with its window), so the service is not left down.
Tried on a stand-in (PowerShell 7.4.6, made-up task, process and fetch commands): good; the service still running;
the platform not reachable; no task; the task cannot be changed; the task starts nothing; the worker does not
connect. NOT tried: the real task commands, a real hidden window, Windows PowerShell 5.1.
What it hides: log lines over 200 characters are cut; the last 6 new lines of each log only.
**To stop the service now there is no window: Task Scheduler, `SignalMesh TT Bridge`, End.** That ends it hard; a
polite stop without a window is NOT BUILT.

```powershell
"== W-TT22: the order fix AND the service WITHOUT a window (press Ctrl+C in the black window where the service runs FIRST and wait for its line stopping; WRITES one file in C:\SignalMeshTerminal\bridge; CHANGES what the task SignalMesh TT Bridge runs: the same service, behind a hidden window; STARTS that task; removes only its own side folder _incoming; stops nothing; it does not read or change the order switch of the platform) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $b='C:\SignalMeshTerminal\bridge'; $u='https://app.signalmesh.dev/downloads/'; $tn='SignalMesh TT Bridge'; $list=@(,@('tt-bridge-core.py','tt_bridge_core.py','024bb9ae973f232ffb5a104e5174a00ddd4e84769a9742d937a0e661dff39cb0')); $main='01aad078bee76872393cb6a1090c83d393a5741f860edb0b3c0951a9a6285622'; try{ [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12 }catch{}; function Svc { @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -and $_.CommandLine -like '*tt_bridge.py*' }) }; '-- 1 this box and the task, as they are --'; try{ '   Windows started: '+(Get-CimInstance Win32_OperatingSystem -ErrorAction Stop).LastBootUpTime.ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC' }catch{ '   Windows started: NOT READ' }; try{ $ti=Get-ScheduledTaskInfo -TaskName $tn -ErrorAction Stop; '   the task last ran: '+$ti.LastRunTime+' (this box''s clock)   its result code: '+$ti.LastTaskResult+' (267009 = it is running, 0 = it ended well, 267011 = it never ran)' }catch{ '   the task: NOT READ: '+$_.Exception.Message }; $run=Svc; '   service processes running: '+$run.Count+' (0 is correct)'; if($run.Count){ '   REFUSED: the service still runs. Press Ctrl+C in the black window where its lines run, wait for its line stopping (up to 15 s), then paste this block again.'; '-- 2 NOTHING WAS FETCHED, NOTHING WAS CHANGED, NOTHING WAS STARTED --' } else { '-- 2 the file: fetched beside the folder first, put in place only when it matches three ways --'; $t=Join-Path $b '_incoming'; if(Test-Path $t){ Remove-Item -Recurse -Force $t }; New-Item -ItemType Directory -Force $t | Out-Null; $ok=$true; foreach($e in $list){ $p=Join-Path $t $e[1]; try{ Invoke-WebRequest -Uri ($u+$e[0]) -UseBasicParsing -TimeoutSec 60 -OutFile $p; $g=(Get-FileHash -Algorithm SHA256 -Path $p).Hash.ToLower(); $s=(''+(Invoke-WebRequest -Uri ($u+$e[0]+'.sha256') -UseBasicParsing -TimeoutSec 20).Content).Trim().ToLower(); $m=(($g -eq $e[2]) -and ($s -eq $e[2])); '   '+$e[1]+'   '+(Get-Item $p).Length+' bytes   sha256 '+$g.Substring(0,12)+'...   '+$(if($m){ 'MATCH' }else{ 'DOES NOT MATCH (file '+$g.Substring(0,12)+' platform '+$(if($s.Length -ge 12){ $s.Substring(0,12) }else{ 'no hash' })+' expected '+$e[2].Substring(0,12)+')' }); if(-not $m){ $ok=$false } }catch{ '   '+$e[1]+'   NOT FETCHED: '+$_.Exception.Message; $ok=$false } }; if($ok){ foreach($e in $list){ Move-Item -Force (Join-Path $t $e[1]) (Join-Path $b $e[1]) }; Remove-Item -Recurse -Force $t; '   it matches: in place in '+$b } else { Remove-Item -Recurse -Force $t; '   NO MATCH: nothing was put in place; the old file stays as it was' }; '-- 3 what is there now --'; $bad=@(); $c=Get-Command python -ErrorAction SilentlyContinue; $py=$(if($c){ ''+$c.Source }else{ '' }); '   python: '+$(if($py){ $py }else{ 'NOT FOUND' }); if(-not $py){ $bad+='python is not found' }; foreach($e in @(@('tt_bridge_core.py',$list[0][2],'5.310'),@('tt_bridge.py',$main,'5.309, unchanged'))){ $p=Join-Path $b $e[0]; $g=$(if(Test-Path $p){ (Get-FileHash -Algorithm SHA256 -Path $p).Hash.ToLower() }else{ 'NOT-THERE' }); '   '+$e[0]+' is the file of '+$e[2]+': '+($g -eq $e[1]); if($g -ne $e[1]){ $bad+=$e[0]+' is not the file of '+$e[2] } }; foreach($n in @('config.json','bridge_key.pem','token.txt')){ $there=Test-Path (Join-Path $b $n); '   '+$n+' there: '+$there; if(-not $there){ $bad+=$n+' is not there' } }; try{ $k=Get-ScheduledTask -TaskName $tn -ErrorAction Stop; '   the task is there: True' }catch{ $k=$null; '   the task is there: False'; $bad+='the task '+$tn+' is not there (block W-TT20 writes it)' }; if($bad.Count){ foreach($x in $bad){ '   REFUSED: '+$x }; '-- 4 NOTHING WAS CHANGED, NOTHING WAS STARTED: THE SERVICE IS NOT RUNNING --' } else { '-- 4 the task: the same service behind a hidden window --'; try{ $a=New-ScheduledTaskAction -Execute 'powershell.exe' -Argument ('-NoProfile -WindowStyle Hidden -Command "& '''+$py+''' tt_bridge.py run"') -WorkingDirectory $b; Set-ScheduledTask -TaskName $tn -Action $a -ErrorAction Stop | Out-Null; '   changed' }catch{ '   NOT CHANGED: '+$_.Exception.Message+' (the task stays as it was: the service will start WITH its window)' }; try{ $ka=@((Get-ScheduledTask -TaskName $tn -ErrorAction Stop).Actions)[0]; '   it runs: '+$ka.Execute+' '+$ka.Arguments+'   in: '+$ka.WorkingDirectory }catch{ '   NOT READ BACK: '+$_.Exception.Message }; '-- 5 the service is started by its task; its words are read from its log files (up to 60 s) --'; $lf=@{}; foreach($f in @('supervisor.log','worker_1.log')){ $lp=Join-Path $b ('logs\'+$f); $lf[$f]=$(if(Test-Path $lp){ @(Get-Content -Path $lp -ErrorAction SilentlyContinue).Count }else{ 0 }) }; function Fresh($f){ $lp=Join-Path $b ('logs\'+$f); if(Test-Path $lp){ $all=@(Get-Content -Path $lp -ErrorAction SilentlyContinue); if($all.Count -ge $lf[$f]){ @($all | Select-Object -Skip $lf[$f]) }else{ $all } }else{ @() } }; try{ Start-ScheduledTask -TaskName $tn -ErrorAction Stop; '   the task was asked to start' }catch{ '   NOT STARTED: '+$_.Exception.Message }; $n=0; $seen=$false; while($n -lt 20 -and -not $seen){ Start-Sleep -Seconds 3; $n++; $seen=[bool](@(Fresh 'worker_1.log') -match ': connected') }; '   service processes running: '+(Svc).Count+' (2 is correct: the service and one worker)'; foreach($f in @('supervisor.log','worker_1.log')){ $nl=@(Fresh $f); '   -- '+$f+': '+$nl.Count+' new lines since the start; the last 6 --'; $nl | Select-Object -Last 6 | ForEach-Object { '   '+$(if($_.Length -gt 200){ $_.Substring(0,200) }else{ $_ }) } }; '   the worker said connected: '+$seen } }; "== W-TT22 done =="
```

### His W-TT22 paste (Windows box, 30 Dec 2026 15:42:12 UTC) — WORD FOR WORD — THE FIX IS ON THE BOX; THE SERVICE RUNS WITHOUT A WINDOW

```
I did not restart vps. i try to loging but not loging Croma then i try to login remote desktop then it work.  after ctrl+c cmd exit. after w-tt22 all closed then open suceccfully maybe. == W-TT22: the order fix AND the service WITHOUT a window (press Ctrl+C in the black window where the service runs FIRST and wait for its line stopping; WRITES one file in C:\SignalMeshTerminal\bridge; CHANGES what the task SignalMesh TT Bridge runs: the same service, behind a hidden window; STARTS that task; removes only its own side folder _incoming; stops nothing; it does not read or change the order switch of the platform) ==
2026-12-30 15:42:12 UTC (this box)
-- 1 this box and the task, as they are --
   Windows started: 2026-12-30 13:37:34 UTC
   the task last ran: 12/30/2026 14:45:53 (this box's clock)   its result code: 0 (267009 = it is running, 0 = it ended well, 267011 = it never ran)
   service processes running: 0 (0 is correct)
-- 2 the file: fetched beside the folder first, put in place only when it matches three ways --
   tt_bridge_core.py   76515 bytes   sha256 024bb9ae973f...   MATCH
   it matches: in place in C:\SignalMeshTerminal\bridge
-- 3 what is there now --
   python: C:\Program Files\Python311\python.exe
   tt_bridge_core.py is the file of 5.310: True
   tt_bridge.py is the file of 5.309, unchanged: True
   config.json there: True
   bridge_key.pem there: True
   token.txt there: True
   the task is there: True
-- 4 the task: the same service behind a hidden window --
   changed
   it runs: powershell.exe -NoProfile -WindowStyle Hidden -Command "& 'C:\Program Files\Python311\python.exe' tt_bridge.py run"   in: C:\SignalMeshTerminal\bridge
-- 5 the service is started by its task; its words are read from its log files (up to 60 s) --
   the task was asked to start
   service processes running: 2 (2 is correct: the service and one worker)
   -- supervisor.log: 3 new lines since the start; the last 6 --
   2026-12-30 16:42:22,930 INFO tt_bridge SignalMesh TT bridge 1.0.1 starting. Key fingerprint: 3da0 8589 f98c 2dad 1fa3 1b39 0167 2838
   2026-12-30 16:42:25,227 INFO tt_bridge hello: bridge windows-box-1, key confirmed
   2026-12-30 16:42:25,298 INFO tt_bridge account 1: worker started (credential revision 1)
   -- worker_1.log: 1 new lines since the start; the last 6 --
   2026-12-30 16:42:42,396 INFO tt_bridge.worker account 1: connected
   the worker said connected: True
== W-TT22 done ==
```

Read back:
- **"I did not restart vps."** `Windows started: 2026-12-30 13:37:34 UTC`. So on 30 Dec BOTH machines stopped by
  themselves: the Linux box at about 12:17 UTC (no shutdown written) and the Windows box before 13:37 UTC. Both
  carry host names of the same form (`vmi...`). **Why: NOT KNOWN; it points to the provider, and that is a pointer,
  not a finding.**
- The task last ran at 14:45:53 (the box's clock; 13:45:53 UTC), eight minutes after Windows started, and ended
  with code 0 when he pressed Ctrl+C. **AUTO START IS SEEN: after an unplanned restart the service came back by its
  task.** Which logon started it, the box's own automatic one or his remote-desktop login (he could not get in
  by the browser and then did by remote desktop): NOT KNOWN. If it was his login, the service waits for a person.
- `tt_bridge_core.py` of 5.310 in place: MATCH, then all True. The task: `changed`, and it reads back as the hidden
  PowerShell line.
- Started by the task: 2 processes; `SignalMesh TT bridge 1.0.1 starting` at 15:42:22 UTC, `key confirmed`,
  `account 1: worker started`, **`account 1: connected` 20 seconds later.**
- His words on what he saw: after Ctrl+C the window closed; after W-TT22 "all closed then open suceccfully maybe".
  Whether a black window stays on the desktop: NOT SAID.
- **NOT SEEN: an order passing the check on his MetaTrader.** Order sending is ON; the next order from the page
  goes to the broker.

### His word for the handoff, and his list for the chart (30 Dec 2026, about 16:15 and 16:25 UTC) — WORD FOR WORD

```
Ok then make handsoff sir and write for new window.
```

Done: `docs/HANDOFF_2026-12-30_WINDOW.md` (commit `f32a908`). While its test run was going he wrote:

```
1. Timestamp synchronization: Verify broker time, browser time, candle timestamps and latest closed-bar detection. Investigate the apparent difference between the chart time and current local time.

Also verify:

* BOS/CHoCH detection against historical candle data.
* Swing high/low confirmation without repainting.
* FVG creation, mitigation and invalidation.
* Liquidity sweep detection.
* Historical chart consistency when switching timeframes.
* Live price synchronization with the broker. need to final also here not show supoort registent indicator.
```

and, with a screenshot of the Trading Terminal page (XAGUSD M5; Bollinger, tick volume, MACD, swings, BOS / CHoCH,
gaps and sweeps ticked; the Indicators menu open; the time axis from 11:00 to 18:20; "AS OF 3 s ago"):

```
Also screen sometime dancing Hahah.
```

Read back:
- **"here" is the Trading Terminal page** (the screenshot shows it). Its menu has swings, BOS / CHoCH, gaps, order
  blocks and sweeps under the heading "untested", and NO Support / Resistance. The main Terminal has one of its own.
- **The time:** the axis is the broker's clock, unchanged, as in MetaTrader. The screenshot carries no UTC clock, so
  the difference cannot be measured from it: NOT SEEN. TT-L2 below measures it on the box.
- **"dancing":** reproduced on the stand-in and fixed in 5.311 (CHANGELOG, part 1). Whether it is the only thing that
  moves on his screen: NOT KNOWN until he looks at 5.311.
- The studies were checked on real candles of another market (CHANGELOG 5.311, part 4). His broker's bars: TT-L2.

## BLOCK TT-L2 — Linux, READ-ONLY (filed 2026-12-30 16:51 UTC; NOT yet handed when this was written)

Linux box `vmi3221804`. For each Trading Terminal account it prints: (1) the broker's clock against UTC, by every
quote that changed 5 s ago or less (each is a witness; how many trade all week); fewer than two, or two that
disagree: NOT KNOWN; (2) every stored row of chart bars: how many, from when to when, times off the timeframe's
grid, out of order, steps that are not one bar, a high or low that cannot be, and whether the last bar is forming by
the newest quote; (3) for a symbol with two timeframes stored: the small bars added up against the big bar, whole
closed bars only; (4) the bars against the platform's own candles of the same symbol (another program stores those,
in UTC): how many are equal at a shift of 0, 1, 2, 3 and 4 hours. It reads through the app's own models in the `app`
container and never commits. No login, password or token is printed.
**Before he runs it:** on the page, open two timeframes of one symbol (M5 then M15 of XAUUSD), or part 3 has nothing
to compare. Bars are kept only for a chart that was opened.
Tried on a stand-in (the 5.311 tree, a sqlite file, the made-up docker of U21): real Binance candles put in as the
broker's bars two hours ahead and as platform candles in UTC: all equal at +2 h and at no other shift; a second
symbol with three bars changed on purpose: found in parts 3 and 4; the stand-in's own made-up bars: DIFFERENT in
part 3 (the made-up broker draws each timeframe by itself; that is the stand-in, not the code); an account with no
state and no bars: NOT KNOWN and NOTHING TO COMPARE. NOT tried: Postgres, his rows. What it hides: `cut -c1-420`
(part 4's last shifts can be cut); the first difference only; D1 and W1 are left out of parts 3 and 4.
**What a difference in part 4 would NOT prove:** the platform's candles come from another program and can come from
another feed; equal bars prove the same prices and the clock shift; unequal bars prove only that the two differ.

```bash
cd /srv/brotherbot && echo "== TT-L2: the Trading Terminal chart against the clock and against the platform candles (READ-ONLY; writes nothing; no password, no token, no login is printed) ==" ; date -u "+%Y-%m-%d %H:%M:%S UTC" ; echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null 2>&1 | cut -c1-40)" ; docker compose exec -T app python -c $'from datetime import datetime, timezone\nfrom app.database import SessionLocal\nfrom app.models.tt import TTAccount, TTBars, TTState\nfrom app.models.trading import Candle\nfrom app.routers.webhooks import SYMBOL_ALIASES\nSEC = {"M1": 60, "M5": 300, "M15": 900, "M30": 1800, "H1": 3600, "H4": 14400, "D1": 86400}\nPTF = {"M1": "1m", "M5": "5m", "M15": "15m", "M30": "30m", "H1": "1h", "H4": "4h", "D1": "1d"}\nALWAYS = ("BTC", "ETH", "SOL", "XRP", "LTC", "ADA", "BNB", "DOT")\nnow = datetime.now(timezone.utc)\ndef ts(t):\n    if t is None:\n        return None\n    if t.tzinfo is None:\n        t = t.replace(tzinfo=timezone.utc)\n    return t.timestamp()\ndef hm(sec):\n    return datetime.fromtimestamp(sec, timezone.utc).strftime("%m-%d %H:%M")\ndef same(a, b):\n    return all(abs(x - y) <= 1e-9 * max(1.0, abs(x)) for x, y in zip(a, b))\ndb = SessionLocal()\ntry:\n    accs = db.query(TTAccount).order_by(TTAccount.id).all()\n    print("accounts:", len(accs))\n    for acc in accs:\n        print("-- account id", acc.id, "--")\n        st = db.query(TTState).filter_by(account_id=acc.id).first()\n        quotes = (st.quotes or {}) if st else {}\n        qat = ts(st.quotes_at) if st else None\n        print("1 THE BROKER CLOCK, by the quotes (a witness = a quote that changed 5 s ago or less)")\n        print("   quotes stored:", len(quotes), "  arrived:", "NEVER" if qat is None else str(int(now.timestamp() - qat)) + " s ago")\n        votes = {}\n        newest = None\n        for sym, q in sorted(quotes.items()):\n            t, age = q.get("time"), q.get("age_s")\n            if isinstance(t, (int, float)) and (newest is None or t > newest):\n                newest = t\n            if qat is None or not isinstance(t, (int, float)) or not isinstance(age, (int, float)) or age > 5:\n                continue\n            half = round((t - (qat - age)) / 1800.0) / 2.0\n            votes.setdefault(half, []).append(sym)\n        for half in sorted(votes):\n            names = votes[half]\n            print("   broker clock = UTC %+.1f h: %d witnesses, %d of them trade all week (%s)" % (half, len(names), len([s for s in names if s.upper().startswith(ALWAYS)]), " ".join(names[:6])))\n        fresh = sum(len(v) for v in votes.values())\n        if fresh < 2 or len(votes) != 1:\n            print("   VERDICT: NOT KNOWN (" + ("fewer than two fresh witnesses" if fresh < 2 else "the witnesses disagree") + ")")\n        else:\n            print("   VERDICT: UTC %+.1f h by %d witnesses that agree" % (list(votes)[0], fresh))\n        rows = db.query(TTBars).filter_by(account_id=acc.id).order_by(TTBars.symbol, TTBars.tf).all()\n        print("2 THE BARS AS STORED (times are the broker clock; one row per symbol and timeframe)")\n        store = {}\n        for r in rows:\n            b = [x for x in (r.bars or []) if isinstance(x, list) and len(x) >= 5]\n            step = SEC.get(r.tf)\n            if not b or not step:\n                print("   %-12s %-3s no bars" % (r.symbol, r.tf))\n                continue\n            t = [int(x[0]) for x in b]\n            offgrid = len([x for x in t if x % step]) if r.tf != "W1" else 0\n            order = len([i for i in range(1, len(t)) if t[i] <= t[i - 1]])\n            holes = len([i for i in range(1, len(t)) if t[i] - t[i - 1] != step])\n            bad = len([x for x in b if not (x[3] <= min(x[1], x[4]) and x[2] >= max(x[1], x[4]))])\n            last = "NOT KNOWN (no quote time)" if newest is None else ("FORMING" if newest - t[-1] < step else "CLOSED %d s ago by the newest quote" % (newest - t[-1] - step))\n            print("   %-12s %-3s %3d bars  %s .. %s  off the grid %d  out of order %d  steps that are not one bar %d  high/low wrong %d  stored %s s ago  last bar: %s" % (r.symbol, r.tf, len(b), hm(t[0]), hm(t[-1]), offgrid, order, holes, bad, "?" if ts(r.updated_at) is None else int(now.timestamp() - ts(r.updated_at)), last))\n            store.setdefault(r.symbol, {})[r.tf] = b\n        print("3 TIMEFRAMES AGAINST EACH OTHER (small bars added up = the big bar; whole closed bars only)")\n        pairs = 0\n        for sym in sorted(store):\n            tfs = sorted(store[sym], key=lambda k: SEC[k])\n            for i in range(len(tfs)):\n                for j in range(i + 1, len(tfs)):\n                    lo, hi = tfs[i], tfs[j]\n                    n = SEC[hi] // SEC[lo]\n                    groups = {}\n                    for x in store[sym][lo][:-1]:\n                        groups.setdefault(int(x[0]) - int(x[0]) % SEC[hi], []).append(x)\n                    eq, ne, first = 0, 0, ""\n                    for big in store[sym][hi][:-1]:\n                        g = groups.get(int(big[0]))\n                        if not g or len(g) != n:\n                            continue\n                        made = (g[0][1], max(x[2] for x in g), min(x[3] for x in g), g[-1][4])\n                        if same(made, big[1:5]):\n                            eq += 1\n                        else:\n                            ne += 1\n                            first = first or " first: %s %s made %s stored %s" % (hi, hm(int(big[0])), made, tuple(big[1:5]))\n                    pairs += 1\n                    print("   %-12s %s into %s: %d bars compared, %d equal, %d DIFFERENT%s" % (sym, lo, hi, eq + ne, eq, ne, first[:150]))\n        if not pairs:\n            print("   NOTHING TO COMPARE: no symbol has two timeframes stored (open a second timeframe of one symbol on the page, then run this again)")\n        print("4 AGAINST THE PLATFORM CANDLES OF THE SAME SYMBOL (stored in UTC by another program): which clock shift makes them equal")\n        done = 0\n        for sym in sorted(store):\n            canon = SYMBOL_ALIASES.get(sym.upper(), sym.upper())\n            for tf in sorted(store[sym], key=lambda k: SEC[k]):\n                if tf not in PTF or tf == "D1":\n                    continue\n                b = store[sym][tf][:-1]\n                lo = datetime.fromtimestamp(int(b[0][0]) - 6 * 3600, timezone.utc) if b else now\n                cs = {}\n                for c in db.query(Candle).filter(Candle.symbol == canon, Candle.tf == PTF[tf], Candle.ts >= lo).all():\n                    cs[int(ts(c.ts))] = (c.open, c.high, c.low, c.close)\n                if not b or not cs:\n                    print("   %-12s %-3s platform symbol %s: %d platform candles in this window: NOTHING TO COMPARE" % (sym, tf, canon, len(cs)))\n                    continue\n                out = []\n                for shift in (0, 1, 2, 3, 4):\n                    both = [(x, cs[int(x[0]) - shift * 3600]) for x in b if int(x[0]) - shift * 3600 in cs]\n                    exact = len([1 for x, c in both if same(tuple(x[1:5]), c)])\n                    near = sorted(abs(x[4] - c[3]) for x, c in both)\n                    out.append("%+d h: %d of %d equal%s" % (shift, exact, len(both), "" if not near else ", middle close gap %.6g" % near[len(near) // 2]))\n                done += 1\n                print("   %-12s %-3s vs %s %s | %s" % (sym, tf, canon, PTF[tf], " | ".join(out)))\n        if not done:\n            print("   NOTHING COMPARED")\nfinally:\n    db.close()' < /dev/null 2>&1 | cut -c1-420 ; echo "== TT-L2 done =="
```

### His TT-L2 paste (Linux box, 30 Dec 2026 17:05:11 UTC; filed 2026-12-30 17:07 UTC) — WORD FOR WORD — THE BROKER'S CLOCK IS UTC + 2 h; 1333 OF 1333 BARS AGREE ACROSS TIMEFRAMES; 3992 OF 3992 BARS EQUAL THE PLATFORM'S CANDLES

TT-L2 was handed at 17:03 UTC with the closing message of 5.311. He ran it two minutes later.

```
== TT-L2: the Trading Terminal chart against the clock and against the platform candles (READ-ONLY; writes nothing; no password, no token, no login is printed) ==
2026-12-30 17:05:11 UTC
app 5.310
accounts: 1
-- account id 1 --
1 THE BROKER CLOCK, by the quotes (a witness = a quote that changed 5 s ago or less)
   quotes stored: 28   arrived: 0 s ago
   broker clock = UTC +2.0 h: 26 witnesses, 6 of them trade all week (AAPL.NAS-24 ANT.NAS-24 AUDUSD BNBUSD BTCUSD DE40)
   VERDICT: UTC +2.0 h by 26 witnesses that agree
2 THE BARS AS STORED (times are the broker clock; one row per symbol and timeframe)
   XAGUSD       D1  500 bars  01-23 00:00 .. 12-30 00:00  off the grid 0  out of order 0  steps that are not one bar 103  high/low wrong 0  stored 5602 s ago  last bar: FORMING
   XAGUSD       H1  500 bars  11-27 19:00 .. 12-30 17:00  off the grid 0  out of order 0  steps that are not one bar 22  high/low wrong 0  stored 5649 s ago  last bar: CLOSED 3930 s ago by the newest quote
   XAGUSD       H4  500 bars  09-03 12:00 .. 12-30 16:00  off the grid 0  out of order 0  steps that are not one bar 17  high/low wrong 0  stored 5623 s ago  last bar: FORMING
   XAGUSD       M1  500 bars  12-30 09:11 .. 12-30 17:30  off the grid 0  out of order 0  steps that are not one bar 0  high/low wrong 0  stored 5677 s ago  last bar: CLOSED 5670 s ago by the newest quote
   XAGUSD       M15 500 bars  12-22 04:30 .. 12-30 17:30  off the grid 0  out of order 0  steps that are not one bar 5  high/low wrong 0  stored 5664 s ago  last bar: CLOSED 4830 s ago by the newest quote
   XAGUSD       M30 500 bars  12-14 18:00 .. 12-30 17:30  off the grid 0  out of order 0  steps that are not one bar 11  high/low wrong 0  stored 5641 s ago  last bar: CLOSED 3930 s ago by the newest quote
   XAGUSD       M5  500 bars  12-28 23:05 .. 12-30 18:40  off the grid 0  out of order 0  steps that are not one bar 2  high/low wrong 0  stored 1350 s ago  last bar: CLOSED 1230 s ago by the newest quote
   XAGUSD       W1  no bars
   XAUUSD       M1  500 bars  12-30 05:03 .. 12-30 13:22  off the grid 0  out of order 0  steps that are not one bar 0  high/low wrong 0  stored 20567 s ago  last bar: CLOSED 20550 s ago by the newest quote
   XAUUSD       M5  500 bars  12-28 08:20 .. 12-30 03:55  off the grid 0  out of order 0  steps that are not one bar 2  high/low wrong 0  stored 54584 s ago  last bar: CLOSED 54330 s ago by the newest quote
3 TIMEFRAMES AGAINST EACH OTHER (small bars added up = the big bar; whole closed bars only)
   XAGUSD       M1 into M5: 99 bars compared, 99 equal, 0 DIFFERENT
   XAGUSD       M1 into M15: 33 bars compared, 33 equal, 0 DIFFERENT
   XAGUSD       M1 into M30: 16 bars compared, 16 equal, 0 DIFFERENT
   XAGUSD       M1 into H1: 7 bars compared, 7 equal, 0 DIFFERENT
   XAGUSD       M1 into H4: 1 bars compared, 1 equal, 0 DIFFERENT
   XAGUSD       M1 into D1: 0 bars compared, 0 equal, 0 DIFFERENT
   XAGUSD       M5 into M15: 161 bars compared, 161 equal, 0 DIFFERENT
   XAGUSD       M5 into M30: 80 bars compared, 80 equal, 0 DIFFERENT
   XAGUSD       M5 into H1: 39 bars compared, 39 equal, 0 DIFFERENT
   XAGUSD       M5 into H4: 8 bars compared, 8 equal, 0 DIFFERENT
   XAGUSD       M5 into D1: 0 bars compared, 0 equal, 0 DIFFERENT
   XAGUSD       M15 into M30: 249 bars compared, 249 equal, 0 DIFFERENT
   XAGUSD       M15 into H1: 123 bars compared, 123 equal, 0 DIFFERENT
   XAGUSD       M15 into H4: 26 bars compared, 26 equal, 0 DIFFERENT
   XAGUSD       M15 into D1: 0 bars compared, 0 equal, 0 DIFFERENT
   XAGUSD       M30 into H1: 249 bars compared, 249 equal, 0 DIFFERENT
   XAGUSD       M30 into H4: 53 bars compared, 53 equal, 0 DIFFERENT
   XAGUSD       M30 into D1: 0 bars compared, 0 equal, 0 DIFFERENT
   XAGUSD       H1 into H4: 107 bars compared, 107 equal, 0 DIFFERENT
   XAGUSD       H1 into D1: 0 bars compared, 0 equal, 0 DIFFERENT
   XAGUSD       H4 into D1: 82 bars compared, 82 equal, 0 DIFFERENT
   XAUUSD       M1 into M5: 0 bars compared, 0 equal, 0 DIFFERENT
4 AGAINST THE PLATFORM CANDLES OF THE SAME SYMBOL (stored in UTC by another program): which clock shift makes them equal
   XAGUSD       M1  vs SILVER 1m | +0 h: 0 of 474 equal, middle close gap 0.273 | +1 h: 0 of 499 equal, middle close gap 0.156 | +2 h: 499 of 499 equal, middle close gap 0 | +3 h: 0 of 499 equal, middle close gap 0.146 | +4 h: 0 of 499 equal, middle close gap 0.259
   XAGUSD       M5  vs SILVER 5m | +0 h: 0 of 468 equal, middle close gap 0.208 | +1 h: 0 of 469 equal, middle close gap 0.132 | +2 h: 499 of 499 equal, middle close gap 0 | +3 h: 0 of 475 equal, middle close gap 0.13 | +4 h: 0 of 475 equal, middle close gap 0.201
   XAGUSD       M15 vs SILVER 15m | +0 h: 0 of 473 equal, middle close gap 0.177 | +1 h: 0 of 479 equal, middle close gap 0.116 | +2 h: 499 of 499 equal, middle close gap 0 | +3 h: 0 of 479 equal, middle close gap 0.116 | +4 h: 0 of 475 equal, middle close gap 0.177
   XAGUSD       M30 vs SILVER 30m | +0 h: 0 of 472 equal, middle close gap 0.179 | +1 h: 0 of 477 equal, middle close gap 0.121 | +2 h: 499 of 499 equal, middle close gap 0 | +3 h: 0 of 477 equal, middle close gap 0.121 | +4 h: 0 of 473 equal, middle close gap 0.179
   XAGUSD       H1  vs SILVER 1h | +0 h: 0 of 472 equal, middle close gap 0.212 | +1 h: 0 of 477 equal, middle close gap 0.14 | +2 h: 499 of 499 equal, middle close gap 0 | +3 h: 0 of 477 equal, middle close gap 0.14 | +4 h: 0 of 472 equal, middle close gap 0.211
   XAGUSD       H4  vs SILVER 4h | +0 h: 0 of 0 equal | +1 h: 0 of 0 equal | +2 h: 250 of 250 equal, middle close gap 0 | +3 h: 249 of 249 equal, middle close gap 0 | +4 h: 0 of 0 equal
   XAUUSD       M1  vs GOLD 1m | +0 h: 0 of 499 equal, middle close gap 11.48 | +1 h: 0 of 499 equal, middle close gap 5.64 | +2 h: 499 of 499 equal, middle close gap 0 | +3 h: 0 of 499 equal, middle close gap 4.4 | +4 h: 0 of 499 equal, middle close gap 10.16
   XAUUSD       M5  vs GOLD 5m | +0 h: 0 of 475 equal, middle close gap 5.49 | +1 h: 0 of 475 equal, middle close gap 3.96 | +2 h: 499 of 499 equal, middle close gap 0 | +3 h: 0 of 475 equal, middle close gap 3.91 | +4 h: 0 of 475 equal, middle close gap 5.56
== TT-L2 done ==
```

Read back:
- `app 5.310`: the box as U21 left it. One account.
- **1 THE CLOCK: UTC + 2.0 h, by 26 quotes that had changed within 5 s, 6 of them of markets that trade all week;
  none disagreed.** 2 of the 28 quotes had not changed within 5 s (which two: not printed).
- **A second, independent witness of the same clock, part 4:** the broker's bars equal the platform's own candles
  (stored in UTC by another program) at a shift of + 2 h and at NO other: 499 of 499 on XAGUSD M1, M5, M15, M30, H1
  and on XAUUSD M1, M5. **On H4, whose 500 bars go back to 3 Sep: 250 of 250 at + 2 h AND 249 of 249 at + 3 h.** That
  is the seasonal hour inside the data (the broker's clock is New York + 7 h: UTC + 3 in the summer, UTC + 2 now),
  as CLAUDE.md says; this block did not look for it and found it. In all: 3992 bars compared, 3992 equal, to the
  last digit. So the chart's time axis reads two hours ahead of UTC today, exactly as MetaTrader does.
- **2 THE BARS:** 10 rows of 500. Off the grid 0, out of order 0, a high or low that cannot be 0, in every row.
  "Steps that are not one bar": D1 103, H1 22, H4 17, M30 11, M15 5, M5 2, M1 0. The block COUNTED them and did not
  list them: the numbers fit weekends and a daily break of silver (H1: 22 in 33 days; H4: 17 in 17 weeks), and that
  is a fit, not a proof.
- **The newest bar:** in each of the 10 rows the last bar's time is the bar that was FORMING at the moment the row
  was stored, by the + 2 h clock (worked out here from `stored … s ago`: XAGUSD M5 stored 16:42:41 UTC = 18:42:41 on
  the broker's clock, last bar 18:40; XAUUSD M5 stored 01:55:27 UTC, last bar 03:55; the other eight the same way).
  "CLOSED … s ago" in the paste is the AGE OF THE ROW: bars are stored only while a chart of that symbol and
  timeframe is open (XAGUSD M5 was 22 minutes old, the other XAGUSD rows 93 minutes, XAUUSD M5 15 hours).
- **3 TIMEFRAMES:** XAGUSD, seven timeframes stored: 16 pairs with bars to compare, **1333 big bars made from the
  small ones, 1333 equal, 0 different.** Into D1 from M1 to H1: 0 compared (no day held every small bar; with a
  daily break that is expected, not shown). XAUUSD M1 into M5: 0 compared, the two rows are of different hours.
- **Faults of the block itself, named:** (a) `XAGUSD W1 no bars` is FALSE WORDING: the block has no W1 in its table
  and prints "no bars" for a timeframe it does not read; whether W1 bars are stored: NOT SEEN. (b) it prints month
  and day without the year (the D1 row starts 23 Jan 2025, not 2026: 500 daily bars). (c) gaps are counted, not
  listed. (d) "CLOSED" reads like a fault and is the row's age.
- **NOT SEEN by this block:** the LIVE bid and ask against MetaTrader's own window in the same second (it compares
  closed bars; the quotes had arrived 0 s before). Symbols other than XAGUSD and XAUUSD. Anything of 5.311: the box
  runs 5.310.
- **Seen in the code while reading this, not watched in a browser:** on a change of timeframe the page first draws
  the stored row, however old (marked amber "bars as of …"), and the fresh bars about two seconds later. With rows
  93 minutes old that is a visible jump of its own. Not changed.

### His word "Merge 5.311" (30 Dec 2026, after the TT-L2 answer) and the merge — filed 2026-12-30 17:26 UTC

His message, word for word: `Merge 5.311`.
- Before: pull request 239 open, a draft, base `claude/quirky-davinci-8wvfxd` at `45ee8f7`, head `f79a5be` = the
  commit whose full suite read 3807 passed, 50 skipped, 0 failed.
- Marked ready and merged at 17:20:10 UTC with the head's full sha: merge commit `05114d5`. The tree of the merge
  commit equals the tree of the tested head (`79fad2f772a7...`, read from git, both).
- Nothing on a box was changed by this. The box runs 5.310 until U22.

### His S0 paste (Linux box, 30 Dec 2026 17:23:48 UTC; filed 2026-12-30 17:26 UTC) — WORD FOR WORD — THE BOX IS WHERE U21 LEFT IT

S0 (docs/START_HERE.md, section 6) was handed at 17:22 UTC, after the merge, because an update command needs the
live state of the same hour.

```
== S0: the live state a new window starts from (READ-ONLY) ==
box clock 2026-12-30 17:23:48 UTC
branch claude/quirky-davinci-8wvfxd  head 45ee8f7
app 5.310  sweeper 5.310
-- 1 the containers --
app  Up 3 hours (healthy)
cryptohunter  Up 5 hours
db  Up 5 hours (healthy)
redis  Up 5 hours
stockhunter  Up 5 hours
sweeper  Up 3 hours
-- 2 the platform's watchers that are not GREEN --
shared_signal_ids · AMBER · 12-30 17:23 UTC · last 7 days: 5 sender id(s) named more than one signal, each kept as its own row (identity-v1: one signal = arm + id + symbol) · e.g. PB-SELL-20261228194500, PB-SELL-20261230143000, SS-SELL-2026122810
mt5_outside_witness · RED · 12-30 17:22 UTC · DIFFERENCES FOUND — MT5 52834417: DIFFERENCES FOUND — DIFFERENCES FOUND: 2 of 310 series differ · 310 series (308 MATCH, 2 DIFFERENCES, 0 NOT COMPARED), 264740 bars compared, 264738 identical, MISSING
watcher rows: 20   GREEN 18   newest run 12-30 17:23 UTC
-- 3 the newest three comparisons of MT5 against the platform --
received (UTC) | login | series | differ | compared | missing | extra | different | shifted | clock
12-30 02:21 | 52834417 | 310 | 2 | 264740 | 0 | 0 | 2 | 0 | AGREE
12-29 02:20 | 52834417 | 310 | 3 | 265088 | 0 | 0 | 10 | 0 | AGREE
12-28 02:22 | 52834417 | 310 | 2 | 265015 | 0 | 0 | 9 | 0 | AGREE
-- 4 the nightly backup and its off-server receipt --
last backup: file brotherbot-20261229-2222.dump  bytes 1409825706  ok True  finished 2026-12-29T22:40:59Z  reason
off-server receipt: file brotherbot-20261229-2222.dump  host VMI3230873  at 2026-12-29T23:20:22Z
  the receipt names the last backup: True   same sha256: True
-- 5 the last 24 hours --
Traceback lines: app 0  sweeper 0
disk: 108G free of 193G, 45% used
== S0 done ==
```

Read back:
- Branch `claude/quirky-davinci-8wvfxd`, head `45ee8f7` (the merge of 5.310): one commit of ours behind, as it must
  be before U22. `app 5.310  sweeper 5.310`.
- Six containers, all Up. `app` and `sweeper` 3 hours (U21's second run, 14:0x UTC); `db`, `redis`, `cryptohunter`,
  `stockhunter` 5 hours: that is the box's own stop of about 12:17 UTC, cause still NOT KNOWN.
- Watchers: 20 rows, 18 GREEN, newest run 17:23. The two standing rows and no other: `shared_signal_ids` AMBER
  (5 sender ids in 7 days) and `mt5_outside_witness` RED (2 of 310 series differ; 264,738 of 264,740 bars
  identical; the line is cut at 300 characters, the rest NOT SEEN).
- Comparisons: 30 Dec 02:21, 2 series differ, missing 0 (29 Dec: 3; 28 Dec: 2). Clock AGREE on all three.
- Backup: `brotherbot-20261229-2222.dump`, 1.41 GB, ok True; the off-server receipt names the same file with the
  same sha256 (host VMI3230873, 23:20 UTC). Tonight's backup has not run yet (it is 17:23).
- Traceback lines in 24 hours: app 0, sweeper 0 (the containers are 3 hours old; `logs --since 24h` reads only
  what these containers wrote). Disk 108G free of 193G.
- No build of another window is visible here; S0 does not look for one (it reads `docker compose ps`, not `ps`).

## BLOCK U22 — WRITES (filed 2026-12-30 17:26 UTC; for 5.311; handed after the S0 paste of 17:23 UTC and his word "Merge 5.311")

Linux box `vmi3221804`. Updates the box to 5.311: pulls, builds `app` and `sweeper`, starts both, waits four minutes,
then reads. 5.311 changes the PAGE of the Trading Terminal only (four files under `app/templates/dash/tt/`): the
passing notices no longer push the page, a Support / Resistance study, three clocks under the chart. No table, no
column, no switch, no setting, no file for the Windows box (the five hashes stay as they are). It does NOT touch
cryptohunter, stockhunter, the database, the Windows box or any MetaTrader. **While app restarts, the execution
service on the Windows box cannot reach the platform; it waits and asks again by itself (seen at U21).** It stops
before anything is built when the branch is not `claude/quirky-davinci-8wvfxd`, when the running version is neither
5.310 nor 5.311, or when the pull does not bring 5.311. Part 2 is read-only. It is U21's line with the two version
numbers moved and U21's two Market Watch lines replaced by ONE line that reads three files of the build and says
whether each holds the text 5.311 put there.
Tried on a stand-in at 17:21 UTC (fake docker / git / sleep / df; part 2 for real against the 5.311 tree on a sqlite
file, the real app answering on port 8000): the good path printed `True | ... True | ... True`, pages 302, five
files with `tt-bridge-core.py 024bb9ae973f`, started app and sweeper; already on 5.311: builds and starts again;
box on 5.309, wrong branch, a pull that brings nothing, a pull that fails, a build that fails: nothing was started.
The same three checks against the 5.310 tree print `False False False`. **The first try showed a fault of mine: a
quote inside the new line broke the Python (a SyntaxError where the line should be); the text looked for was changed
to one without a quote, and the seven cases were run again.**
NOT tried: real docker, the real box, Postgres.
What it hides: the build's own output is shown as it comes; `cut -c1-520` and `tail -n 26` cut part 2; the Traceback
count is of the last 6 minutes only; the three `True` say the FILES of the build hold the new text, not that his
browser shows it (a browser can keep the old page until it is reloaded).
Correct output: `running app 5.310  sweeper 5.310   head before 45ee8f7`, the pull, two builds, then
`app 5.311  sweeper 5.311  head 05114d5`, tables 9 of 9, `trading_terminal ON`, `trading_terminal_execution` as he
left it, `the page of 5.311 in this build: ... True | ... True | ... True`, four pages 302,
`tt-bridge-core.py 024bb9ae973f`, Traceback 0 and 0, `== U22 done ==`.

```bash
cd /srv/brotherbot && echo "== U22: update the box to 5.311 (RESTARTS app and sweeper; cryptohunter and stockhunter are not touched; the two switches of the Trading Terminal are not changed) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.310" ] || [ "$v" = "5.311" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.311"' app/version.py && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --" ; docker compose exec -T app python -c $'import urllib.request, urllib.error\nfrom sqlalchemy import func, inspect\nfrom app.database import SessionLocal, engine\nfrom app.models.tt import TTAccount, TTBridge, TTCommand\nfrom app.services.tt import core\nnames = sorted(t for t in inspect(engine).get_table_names() if t.startswith("tt_"))\nprint("  tables:", len(names), "of 9 |", " ".join(names))\ndb = SessionLocal()\ntry:\n    f = core.flags(db)\n    print("  switches: trading_terminal", "ON" if f["module"] else "OFF", "| trading_terminal_execution", "ON" if f["execution"] else "OFF", "| an update changes neither: each stands as it was last clicked")\n    print("  rows: execution services", db.query(func.count(TTBridge.id)).scalar(), "| accounts", db.query(func.count(TTAccount.id)).scalar(), "| commands", db.query(func.count(TTCommand.id)).scalar())\n    import os, app as A\n    d = os.path.join(os.path.dirname(A.__file__), "templates", "dash", "tt")\n    def has(name, text):\n        try:\n            return text in open(os.path.join(d, name), encoding="utf-8").read()\n        except Exception as e:\n            return type(e).__name__\n    print("  the page of 5.311 in this build: notices drawn over the statistics line", has("terminal.html", "#statrow > .bn"), "| Support / Resistance study", has("_tt_indicators.js", "    sr: function"), "| three clocks", has("_tt_chart.js", "function clocks()"))\nfinally:\n    db.close()\nclass N(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\no = urllib.request.build_opener(N)\nout = []\nfor p in ("/trading-terminal", "/trading-terminal/accounts", "/trading-terminal/strategies", "/trading-terminal/state.json"):\n    try:\n        c = o.open("http://127.0.0.1:8000" + p, timeout=15).status\n    except urllib.error.HTTPError as e:\n        c = e.code\n    except Exception as e:\n        c = type(e).__name__\n    out.append(p + " " + str(c))\nprint("  without a login (302 or 303 = sent to the login page; 404 = the route is not there):", " | ".join(out))\ndl = []\nfor n in ("tt-accept.py", "tt-bridge.py", "tt-bridge-core.py", "tt-fake-mt5.py", "tt-requirements.txt"):\n    try:\n        h = o.open("http://127.0.0.1:8000/downloads/" + n + ".sha256", timeout=15).read().decode().strip()\n    except Exception as e:\n        h = type(e).__name__\n    dl.append(n + " " + (h[:12] if len(h) == 64 else "NOT SERVED (" + h[:20] + ")"))\nprint("  files for the Windows box, each with its hash:", " | ".join(dl))\nimport fastapi, starlette\nprint("  web framework in this build: fastapi", fastapi.__version__, "starlette", starlette.__version__)' < /dev/null 2>&1 | cut -c1-520 | tail -n 26 ; echo "Traceback lines since the restart: app $(docker compose logs --since 6m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 6m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== U22 done ==" ; }
```

### His U22 paste (Linux box, 30 Dec 2026, after 17:39 UTC; filed 2026-12-30 18:03 UTC) — WORD FOR WORD — ✅ 5.311 IS ON THE BOX — and his words about the phone

U22 was handed at 17:39 UTC. His message, whole (the paste begins at the line after the wait; the block's first
lines, with its own date, the pull and the two builds, are NOT in it):

```
app 5.311  sweeper 5.311  head 05114d5
-- 1 the containers --
app  Up 4 minutes (healthy)
cryptohunter  Up 5 hours
db  Up 5 hours (healthy)
redis  Up 5 hours
stockhunter  Up 5 hours
sweeper  Up 4 minutes
-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --
  tables: 9 of 9 | tt_accounts tt_bars tt_bridges tt_commands tt_deals tt_events tt_hist_orders tt_state tt_strategies
  switches: trading_terminal ON | trading_terminal_execution ON | an update changes neither: each stands as it was last clicked
  rows: execution services 1 | accounts 1 | commands 4
  the page of 5.311 in this build: notices drawn over the statistics line True | Support / Resistance study True | three clocks True
  without a login (302 or 303 = sent to the login page; 404 = the route is not there): /trading-terminal 302 | /trading-terminal/accounts 302 | /trading-terminal/strategies 302 | /trading-terminal/state.json 302
  files for the Windows box, each with its hash: tt-accept.py 0a46610acb13 | tt-bridge.py 01aad078bee7 | tt-bridge-core.py 024bb9ae973f | tt-fake-mt5.py c4cf301ff761 | tt-requirements.txt 0c33071a62c6
  web framework in this build: fastapi 0.170.7 starlette 1.11.2
Traceback lines since the restart: app 0  sweeper 0
disk: 107G free of 193G, 45% used
== U22 done == this terminal not good for mobile sir. not show like tradingview stule.
```

Read back:
- `app 5.311  sweeper 5.311  head 05114d5`: the merge of pull request 239. `app` and `sweeper` Up 4 minutes;
  `db`, `redis`, `cryptohunter`, `stockhunter` Up 5 hours: not touched.
- Tables 9 of 9. `trading_terminal ON`, `trading_terminal_execution ON`: both as he left them. One service, one
  account, 4 commands (the same 4 as before U22; this block does not read what became of them).
- **`the page of 5.311 in this build: ... True | ... True | ... True`: the build holds the new page.** That is the
  FILES of the build; his browser showing it: NOT SEEN (he has not said).
- Four pages 302. The five files for the Windows box keep their hashes (`tt-bridge-core.py 024bb9ae973f`).
- **`fastapi 0.170.7 starlette 1.11.2`.** The test suite here runs fastapi 0.170.3 with starlette 1.7.0;
  `requirements.txt` says `fastapi>=0.111`, so every build takes the newest (U21 took 0.170.6). The pages answer and
  the logs are clean, and that is all that is seen: this build runs a web framework that no test here has run.
  Pinning it is his word; it stays in "OPEN TODAY".
- Traceback 0 and 0 (the last 6 minutes only). Disk 107G free of 193G.
- NOT in the paste, so NOT SEEN: the line `running app ... head before ...`, the pull's own output, the builds.

**His words at the end of the same message, word for word: "this terminal not good for mobile sir. not show like
tradingview stule."** Read as: the Trading Terminal PAGE on his phone (the page this paste is about), and as an order
to make it usable there (a build asked for by naming the fault, as "screen sometime dancing" was). The reading is
his to take back. Measured before anything was changed, in a browser on the stand-in (made-up broker): on a
390 x 664 screen the toolbar stood 184 px high and the chart 150 px; on its side (750 x 342) the chart began 91 px
above the bottom edge; an open position's buttons (SL / TP, Close, Partial) began 888 px from the left on a 390 px
screen. Built: 5.312 (CHANGELOG), a DRAFT. Nothing on a box was changed for it.


### His seven points on 5.312 (30 Dec 2026, after 18:10 UTC; filed 2026-12-30 18:54 UTC) — WORD FOR WORD — ⚠️ TWO OF THE SEVEN CANNOT BE DONE FROM A WINDOW: NOT MERGED

His message, whole:

```
Please complete these tasks before merging:

1. Pin FastAPI and Starlette dependencies. Production and test environments must use identical versions. Generate a lockfile and rerun the complete test suite.
2. Test 5.312 on real Android Chrome and iPhone Safari, in portrait and landscape. Stand-in Chromium testing is not sufficient for final mobile acceptance.
3. Display actual live BID and ASK prices on the Sell and Buy buttons, including spread.
4. Make History and Deals responsive on mobile. Avoid horizontal scrolling where possible.
5. Test actual broker-connected order workflows, including New Order, Modify, Cancel, Close and Partial Close.
6. Verify that DEMO/LIVE status, EMERGENCY STOP and existing safety switches behave correctly on all four views.
7. Verify reconnection, duplicate-order prevention and position-state synchronization.

Also EMERGENCY STOP-  sort name ES what you think sir. all this are information to think better. if all ok then Merge and give for update box
```

Read back, point by point (the long form is CHANGELOG 5.312, sections 5 to 9):
1. **Pin, lockfile, the complete suite: DONE.** `fastapi==0.170.7`, `starlette==1.11.2` (what his box's build of
   30 Dec took and runs, by his U22 paste); `requirements.lock`, 40 packages with hashes; the Dockerfile and CI
   install it; `tests/test_pinned_build_5312.py` fails when the tests run on other versions. **A REAL IMAGE WAS BUILT
   from the repository's own Dockerfile in this window** (a container engine was started here; the base image
   `python:3.12-slim`, digest `sha256:df5f432e…`, was given this sandbox's proxy certificate and nothing else):
   pip 25.0.1 took the lock with `--require-hashes`; inside the image: `app 5.312 | python 3.12.16 | fastapi 0.170.7
   starlette 1.11.2 | 40 of 40 packages equal the lock | beside the lock: ['pip']`. The complete suite was run in an
   environment made from the lock (Python 3.12.3) AND inside that built image; the counts are in the commit message.
   NOT tried: his box's own docker, compose and Postgres. NOT pinned: the base image itself (today it holds Python
   3.12.16; tomorrow's may not), postgres / redis / caddy, the research image.
2. **Real Android Chrome and iPhone Safari: NOT DONE. A window cannot.** This container has one browser engine
   (Chromium) and no phone; a phone reaches only what is on his box, and 5.312 is on no box before a merge and an
   update. He is right that the stand-in is not acceptance. The list for his two phones is below (P1 to P10).
3. **Bid and ask on Sell and Buy, with the spread: DONE.**
4. **History and Deals on a phone: DONE**, and the four other lists with them.
5. **Broker-connected workflows: SIMULATED ONLY.** New Order (market, pending), Modify (SL / TP; a pending order's
   price), Cancel, Close, Partial Close, each from the phone page and confirmed by the MADE-UP broker. On a real
   MetaTrader: NOT RUN. It is R6, on a demo account of its own; 52901228 is the v18 bot's account.
6. **DEMO / LIVE, EMERGENCY STOP, the switches on all four views: shown on the stand-in.**
7. **Reconnection, duplicates, position sync: shown on the stand-in;** the weak place is named below.
- **"ES":** my opinion, as he asked for it: not ES. Two letters do not tell a tired man what the button does, and ES
  is the traders' name of a futures contract. **E-STOP** is on the phone's top row; the full words stay on the
  Account view, on a desktop, in the question that confirms it and in the red banner. One word to change if he wants ES.
- **"if all ok then Merge":** all is NOT ok by his own list (2 and 5). **Nothing was merged.**

**The phone check on the stand-in** (the real app on the lock's versions, the real service on its own Python, a
MADE-UP broker; Chromium given the screen and touch of an iPhone 13 and a Pixel 7, upright and on the side:
390 x 664, 412 x 839, 750 x 342, 863 x 360). 58 checks on each, **58 of 58 passed on all four, 0 console errors**:
- prices: Sell = the bid and Buy = the ask of the chart's symbol, equal to its Market Watch row; the spread in points;
- on each of the four views: DEMO, the LIVE link and the stop are on the screen and can be pressed;
- a tap on EURUSD in the watchlist brought its chart; a market BUY 0.02 with a stop, **Send pressed three times in
  one instant: ONE order, ONE position of 0.02**; the same request sent again with the same client id returned the
  first order and placed nothing;
- the position as a card with no sideways scrolling; take profit set from the card (the broker held it, the card
  showed it); partial close 0.01 of 0.02; a pending BUY LIMIT placed, its price changed, then cancelled;
- emergency stop pressed on the chart view: the question says EMERGENCY STOP in full; the red banner on all four
  views; Sell / Buy / New Order greyed and the ticket refuses with the reason; the SERVER refuses a new order sent past
  the page; **Close still closes with the stop ON**; released from the banner;
- the stand-in's order-sending switch OFF: the notice on all four views, buttons greyed, the server stores nothing;
- Order History, Deals, Account History, Journal, Orders sent, Exposure: cards, no sideways scrolling, no figure off
  the screen or cut;
- a position opened from another screen was a card here 0.3 s later and left 2 s after it was closed there;
- the service stopped: `▲ STALE 11 s`; the prices on Sell and Buy dimmed and `stale 10 s` in place of the spread;
  nothing on the chart view moved; a new order refused ("the order could not be delivered now, and it is never
  delivered late"); the service started: LIVE again within seconds, with no reload; prices of now; no client id twice.
**Slips of mine on the way, all in the CHECK, each corrected and the whole run again:** a wrong field name; a
match on "emergency" that missed "EMERGENCY"; a made-up stop price the risk rule refused (rightly); Exposure read
when nothing was open; one read of the Trade tab's number before the page's own next reading (now waits up to 5 s).
One fault of the PAGE found by looking at the picture and corrected: with the link stale the buttons said
`stale 0 s` (the quote's own age); they now add the time since the service last reported.
**What this does not show:** Safari, Android Chrome, a real finger, a phone's own bars and notch; a real broker.
**Weak, named:** the made-up broker keeps its positions in memory, so after the service's restart the comparison
"cards = the broker's list" compared nothing with nothing.

**FOR HIS TWO PHONES (Android Chrome, iPhone Safari), each upright and on its side — NOT RUN. Only after 5.312 is
on the box.** Reload the page once first.
- P1 `app.signalmesh.dev/trading-terminal`: a bar at the bottom says Watchlist · Chart · Trade · Account.
- P2 On each of the four: DEMO, LIVE and the red E-STOP are at the top (EMERGENCY STOP in full on Account).
- P3 Chart: Sell carries a price, Buy a slightly higher one, the spread between; they move like MetaTrader's.
- P4 Watchlist: a tap on a symbol brings its chart.
- P5 Trade, with a position open: a card with SL / TP · Close · Partial; nothing to scroll sideways.
- P6 Trade → Order History and Deals: cards; nothing to scroll sideways.
- P7 The phone on its side: one toolbar row, the chart, and ONE row at the bottom with the bar and Sell · Buy.
- P8 Upright again: as before.
- P9 New Order: the ticket opens over the whole screen and closes again (send nothing).
- P10 Nothing is under the phone's own bars (the notch, the home line, Safari's address bar).
What comes back: for each phone, the P that failed, with a picture.

## BLOCK U23 — WRITES (filed 2026-12-30 18:54 UTC; for 5.312; when filed it was NOT handed: there was no merge word. HANDED 19:28 UTC after his word "Merge" and the S0 paste of 19:26; run by him: 5.312 is on the box, see the end of this file)

Linux box `vmi3221804`. Updates the box to 5.312: pulls, builds `app` and `sweeper`, starts both, waits four minutes,
then reads. 5.312 changes the PAGE of the Trading Terminal (four files under `app/templates/dash/tt/`) and **what the
image installs: `requirements.lock` with `--require-hashes` instead of "the newest of today"**. No table, no column,
no switch, no setting, no file for the Windows box (the five hashes stay). It does NOT touch cryptohunter,
stockhunter, the database, the Windows box or any MetaTrader. **While app restarts, the execution service on the
Windows box cannot reach the platform; it waits and asks again by itself (seen at U21 and U22).** It stops before
anything is built when the branch is not `claude/quirky-davinci-8wvfxd`, when the running version is neither 5.311
nor 5.312, when the pull does not bring 5.312, or when the Dockerfile it brought does not install the lock. **When
pip refuses the lock, the build fails and nothing is started: 5.311 keeps running.** Part 2 is read-only. It is
U22's line with the version numbers moved, one check before the build, the page line of 5.312, and the "web
framework" line replaced by a comparison of EVERY installed package with the lock.
Tried on a stand-in at 18:41 UTC (fake docker / git / sleep / df; part 2 for real against the 5.312 tree on a sqlite
file, the real app on port 8000, Python and packages made from the lock): the good path printed the four `True`,
pages 302, five files with `tt-bridge-core.py 024bb9ae973f`, `40 of 40 equal | none differs | running: fastapi
0.170.7 starlette 1.11.2`, started app and sweeper; already on 5.312: builds and starts again; box on 5.310, wrong
branch, a pull that brings nothing, a pull that fails, a build that fails, a Dockerfile that does not install the
lock: nothing was started. With Python NOT made from the lock the line read `20 of 40 equal | differ: …` and named
them (cut at 260 characters). The four page checks against the 5.311 tree: 0 0 0 0.
The same comparison was run for real inside the image built here (see point 1 above): 40 of 40.
NOT tried: his box's docker and compose, Postgres, the whole block against a real container.
What it hides: the build's own output is shown as it comes; `cut -c1-520` and `tail -n 26` cut part 2; the list of
packages that differ is cut at 260 characters; the Traceback count is of the last 6 minutes only; the four `True`
say the FILES of the build hold the new text, not that his phone shows it (a browser keeps the old page until it
is reloaded).
Correct output: `running app 5.311  sweeper 5.311   head before 05114d5`, the pull, `requirements.lock: 40 packages
at one version each`, two builds, then `app 5.312  sweeper 5.312  head` and the merge's seven characters, tables 9 of
9, `trading_terminal ON`, `trading_terminal_execution` as he left it, `the page of 5.312 in this build: … True | …
True | … True | … True`, four pages 302, `tt-bridge-core.py 024bb9ae973f`, `40 of 40 equal | none differs | running:
fastapi 0.170.7 starlette 1.11.2`, Traceback 0 and 0, `== U23 done ==`.

```bash
cd /srv/brotherbot && echo "== U23: update the box to 5.312 (RESTARTS app and sweeper; cryptohunter and stockhunter are not touched; the two switches of the Trading Terminal are not changed; the image now installs requirements.lock) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.311" ] || [ "$v" = "5.312" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.312"' app/version.py && grep -qF 'pip install --no-cache-dir --require-hashes -r requirements.lock' Dockerfile && echo "requirements.lock: $(grep -c '==' requirements.lock) packages at one version each; the image installs these and no other" && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --" ; docker compose exec -T app python -c $'import urllib.request, urllib.error\nfrom sqlalchemy import func, inspect\nfrom app.database import SessionLocal, engine\nfrom app.models.tt import TTAccount, TTBridge, TTCommand\nfrom app.services.tt import core\nnames = sorted(t for t in inspect(engine).get_table_names() if t.startswith("tt_"))\nprint("  tables:", len(names), "of 9 |", " ".join(names))\ndb = SessionLocal()\ntry:\n    f = core.flags(db)\n    print("  switches: trading_terminal", "ON" if f["module"] else "OFF", "| trading_terminal_execution", "ON" if f["execution"] else "OFF", "| an update changes neither: each stands as it was last clicked")\n    print("  rows: execution services", db.query(func.count(TTBridge.id)).scalar(), "| accounts", db.query(func.count(TTAccount.id)).scalar(), "| commands", db.query(func.count(TTCommand.id)).scalar())\n    import os, app as A\n    d = os.path.join(os.path.dirname(A.__file__), "templates", "dash", "tt")\n    def has(name, text):\n        try:\n            return text in open(os.path.join(d, name), encoding="utf-8").read()\n        except Exception as e:\n            return type(e).__name__\n    print("  the page of 5.312 in this build: four views on a phone", has("terminal.html", "#mnav { display: none; }"), "| bid and ask on Sell and Buy", has("_tt_panels.js", "q-sell-px"), "| every list as cards on a phone", has("terminal.html", "body[data-mv] #tabbody table tr { display: grid"), "| E-STOP on a phone", has("_tt_panels.js", "function emgName(on)"))\nfinally:\n    db.close()\nclass N(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\no = urllib.request.build_opener(N)\nout = []\nfor p in ("/trading-terminal", "/trading-terminal/accounts", "/trading-terminal/strategies", "/trading-terminal/state.json"):\n    try:\n        c = o.open("http://127.0.0.1:8000" + p, timeout=15).status\n    except urllib.error.HTTPError as e:\n        c = e.code\n    except Exception as e:\n        c = type(e).__name__\n    out.append(p + " " + str(c))\nprint("  without a login (302 or 303 = sent to the login page; 404 = the route is not there):", " | ".join(out))\ndl = []\nfor n in ("tt-accept.py", "tt-bridge.py", "tt-bridge-core.py", "tt-fake-mt5.py", "tt-requirements.txt"):\n    try:\n        h = o.open("http://127.0.0.1:8000/downloads/" + n + ".sha256", timeout=15).read().decode().strip()\n    except Exception as e:\n        h = type(e).__name__\n    dl.append(n + " " + (h[:12] if len(h) == 64 else "NOT SERVED (" + h[:20] + ")"))\nprint("  files for the Windows box, each with its hash:", " | ".join(dl))\nimport fastapi, starlette\nfrom importlib import metadata\nlock, err = {}, ""\ntry:\n    for l in open("/srv/brotherbot/requirements.lock", encoding="utf-8"):\n        if "==" in l and l[:1].isalnum():\n            n, v = l.split()[0].split("==")\n            lock[n] = v\nexcept Exception as e:\n    err = type(e).__name__\nbad = []\nfor n, v in sorted(lock.items()):\n    try:\n        h = metadata.version(n)\n    except Exception:\n        h = "NOT INSTALLED"\n    if h != v:\n        bad.append(n + " " + h + " (lock " + v + ")")\nprint("  packages of this build against requirements.lock:", ("the lock could not be read: " + err) if not lock else str(len(lock) - len(bad)) + " of " + str(len(lock)) + " equal", "| differ: " + ", ".join(bad)[:260] if bad else "| none differs" if lock else "", "| running: fastapi", fastapi.__version__, "starlette", starlette.__version__)' < /dev/null 2>&1 | cut -c1-520 | tail -n 26 ; echo "Traceback lines since the restart: app $(docker compose logs --since 6m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 6m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== U23 done ==" ; }
```

### His two messages of the same evening: a written market reading from the Terminal (30 Dec 2026, about 18:45 and 18:50 UTC; filed 2026-12-30 18:54 UTC) — WORD FOR WORD — ASKED, NOT BUILT

They came while the seven points were being worked. The first, whole:

```
Please 1. What the market is telling us
Your data shows:
Indicator	Reading	Interpretation
Weekly	Bearish BOS DN	Bigger trend bearish
Daily	Bearish CHoCH DN	Daily weakness
4H	Bearish CHoCH UP	Transition / mixed
1H	Bullish BOS UP	Buyers controlling hourly structure
15m	Bullish HH/HL	Short-term bullish
RSI	45.5	Weak momentum
MACD	Down	Selling pressure
Buy conditions	5/6	Bullish advantage
Sell conditions	1/6	Weak sell confirmation
Important: Bullish structure does not mean price must rise immediately.
2. Important levels
Level	Price	Meaning
ONH	42.812	Overnight liquidity
Bearish OB	42.717–42.853	Strong resistance
Bullish FVG	41.498–41.583	Lower support zone
Bullish OB	42.359–42.460	Immediate support
Resistance	42.457	Immediate hurdle
Support	42.415	Immediate support
Inducement low	42.200	Potential liquidity sweep
ONL	41.666	Overnight liquidity
Current price: 42.390

Price is sitting inside the bullish order block.
3. My trading plan
I'm not a financial advisor. These are conditional technical setups, not guaranteed trades.
Scenario A: BUY (preferred)
Wait for buyers to defend the bullish order block.
Parameter	Price
Entry	42.460
SL	42.340
TP1	42.600
TP2	42.747
Condition:
- 15m candle closes above 42.457.
- Retest holds 42.415–42.460.
- Buyers return.
Do not enter before confirmation.
Scenario B: SELL
If the bullish order block fails:
Parameter	Price
Entry	42.330
SL	42.470
TP1	42.200
TP2	41.950
Condition:
- 15m candle closes below 42.350.
- Retest fails.
- Bearish momentum confirms.
This would invalidate the active upward Fibonacci setup.
4. Fibonacci: Important observation
Your upward Fibonacci extension:
Level	Price
0.618	43.018
1.0	43.431
1.272	43.725
1.618	44.099
The upward projection remains valid while price does not close below 42.350.

This is a hypothetical projection, not a prediction.
5. Daily forecast: 43.618 / 40.701
Your forecast engine says:
- ADR: 2.098
- Used: 55%
- Room upward: 1.189
- Room downward: 1.728
Remember: these are calculated boundaries, not expected targets.

The engine correctly reports confidence UNKNOWN. Fourteen live observations are insufficient to establish reliability.
6. My final decision
WAIT at 42.390.

I particularly want to see whether 42.350 holds.
- Above 42.457 with a successful retest → BUY opportunity.
- Below 42.350 with a failed retest → SELL opportunity. if possible to get like this information from terminal
```

The second, whole:

```
1. SELL — preferred if resistance rejects

* Entry zone: 42.68–42.78
* SL: 42.94
* TP1: 42.40
* TP2: 42.15

Only consider SELL after a 15-minute bearish rejection. No blind sell limit.
2. BUY — only on confirmed breakout

* Wait for a 15-minute candle close above 42.80.
* Entry: retest of 42.75–42.80 holding as support.
* SL: 42.58
* TP1: 43.05
* TP2: 43.30 i do not understand  - 1. Only consider SELL after a 15-minute bearish rejection 2.  only on confirmed breakout
* Wait for a 15-minute candle close above 42.80 like this  can display
```

Read back:
- The text is a market reading somebody (a chat assistant, by its wording "I'm not a financial advisor") wrote from
  numbers of a chart: the structure on five timeframes, RSI, MACD, "buy conditions 5/6", named levels, two conditional
  set-ups with entry, stop and two targets, a Fibonacci projection, a daily range forecast, and a decision ("WAIT").
  The instrument is not named in it; 42.39 is where XAGUSD traded. Which screen the numbers were read from: NOT KNOWN.
- **His question: can the Terminal give this itself, and can "wait for a 15-minute candle close above 42.80" be
  SHOWN.** Answer given to him: yes, both, as a new build on his word; not in 5.312.
- What the main Terminal's own files already hold, by a search of `app/templates/dash/cryptohunter/` (names only, not
  run): BOS / CHoCH, HH / HL, order blocks, FVG, inducement, ADR, RSI, MACD, a Fibonacci drawing. NOT found there by
  these names: ONH / ONL, "buy conditions n/6", a daily forecast with "room". Not searched further.
- **What the law of this repository puts on such a panel:** no LLM writes it (no LLM in the decision path): it is
  fixed rules over numbers the Terminal already computed, the same on every reload; every number with its source, its
  time and its age, and a stale one is not used (Freshness Law); a set-up is a CONDITION with a state (WAITING ·
  CONFIRMED by the close of a 15-minute bar · INVALID), never an order: it sends nothing; "preferred" and "final
  decision" need evidence the rules do not have (his own text: "confidence UNKNOWN. Fourteen live observations are
  insufficient"), so the panel would say UNPROVEN until n says otherwise; CLOSED candles only.
- The two phrases he did not understand, as answered: a **15-minute bearish rejection** = price goes up into the
  zone and ONE 15-minute candle FINISHES back below it (sellers pushed it back); until that candle has closed there
  is no sell, and no sell order is left waiting in advance ("no blind sell limit"). A **confirmed breakout** = a
  15-minute candle CLOSES above the level (a touch is not enough); then price comes back to the level and holds
  above it; only then the buy.
- Not built: his own word stands ("we do not want more develop now. we want system performance and stability")
  until he orders it by name. In OPEN TODAY (first line) and in the handoff, 6d.

### His word "Merge", the merge of 5.312, his S0 paste and his U23 paste (30 Dec 2026, 19:20 to about 19:40 UTC; filed 2026-12-30 19:41 UTC) — WORD FOR WORD — ✅ 5.312 IS ON THE BOX

After the report on his seven points (two of them not done: his real phones, a real broker) and the question
whether to merge so that his phones can test it, his message, whole: "thanks sir Merge".

**The merge.** Before it: pull request 240's head was `6ba6eb8` (the commit the complete suite ran on), the
production branch stood at `05114d5` and was an ancestor of it. 240 was taken out of draft and merged with that
exact head: merge commit `18e6022`, 19:22 UTC; its tree equals the tested head's tree; `VERSION = "5.312"` in it.

**His S0 paste** (block S0 handed at 19:23 UTC), whole:

```
== S0: the live state a new window starts from (READ-ONLY) ==
box clock 2026-12-30 19:26:57 UTC
branch claude/quirky-davinci-8wvfxd  head 05114d5
app 5.311  sweeper 5.311
-- 1 the containers --
app  Up 2 hours (healthy)
cryptohunter  Up 7 hours
db  Up 7 hours (healthy)
redis  Up 7 hours
stockhunter  Up 7 hours
sweeper  Up 2 hours
-- 2 the platform's watchers that are not GREEN --
shared_signal_ids · AMBER · 12-30 19:26 UTC · last 7 days: 5 sender id(s) named more than one signal, each kept as its own row (identity-v1: one signal = arm + id + symbol) · e.g. PB-SELL-20261228194500, PB-SELL-20261230143000, SS-SELL-2026122810
mt5_outside_witness · RED · 12-30 19:26 UTC · DIFFERENCES FOUND — MT5 52834417: DIFFERENCES FOUND — DIFFERENCES FOUND: 2 of 310 series differ · 310 series (308 MATCH, 2 DIFFERENCES, 0 NOT COMPARED), 264740 bars compared, 264738 identical, MISSING
watcher rows: 20   GREEN 18   newest run 12-30 19:26 UTC
-- 3 the newest three comparisons of MT5 against the platform --
received (UTC) | login | series | differ | compared | missing | extra | different | shifted | clock
12-30 02:21 | 52834417 | 310 | 2 | 264740 | 0 | 0 | 2 | 0 | AGREE
12-29 02:20 | 52834417 | 310 | 3 | 265088 | 0 | 0 | 10 | 0 | AGREE
12-28 02:22 | 52834417 | 310 | 2 | 265015 | 0 | 0 | 9 | 0 | AGREE
-- 4 the nightly backup and its off-server receipt --
last backup: file brotherbot-20261229-2222.dump  bytes 1409825706  ok True  finished 2026-12-29T22:40:59Z  reason
off-server receipt: file brotherbot-20261229-2222.dump  host VMI3230873  at 2026-12-29T23:20:22Z
  the receipt names the last backup: True   same sha256: True
-- 5 the last 24 hours --
Traceback lines: app 0  sweeper 0
disk: 107G free of 193G, 45% used
== S0 done ==
```

Read back: branch right, head `05114d5`, app and sweeper 5.311, six containers Up; watchers 18 of 20 GREEN, the two
not GREEN the standing ones (`shared_signal_ids` AMBER; `mt5_outside_witness` RED, 2 of 310 series; the newest
comparison is of 02:21 that morning); the backup of 29 Dec 22:22 ok with a matching off-server receipt (today's
nightly had not run yet; 5.312 changes no table); Traceback 0 and 0 in 24 hours; 107G free.

**U23 was handed at 19:28 UTC**, word for word from this file (the filed block equals the tried file: checked).
**His U23 paste**, whole (it begins at the line after the wait; the block's first lines, with its own date, the
pull, the lock line and the two builds, are NOT in it):

```
app 5.312  sweeper 5.312  head 18e6022
-- 1 the containers --
app  Up 4 minutes (healthy)
cryptohunter  Up 7 hours
db  Up 7 hours (healthy)
redis  Up 7 hours
stockhunter  Up 7 hours
sweeper  Up 4 minutes
-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --
  tables: 9 of 9 | tt_accounts tt_bars tt_bridges tt_commands tt_deals tt_events tt_hist_orders tt_state tt_strategies
  switches: trading_terminal ON | trading_terminal_execution ON | an update changes neither: each stands as it was last clicked
  rows: execution services 1 | accounts 1 | commands 4
  the page of 5.312 in this build: four views on a phone True | bid and ask on Sell and Buy True | every list as cards on a phone True | E-STOP on a phone True
  without a login (302 or 303 = sent to the login page; 404 = the route is not there): /trading-terminal 302 | /trading-terminal/accounts 302 | /trading-terminal/strategies 302 | /trading-terminal/state.json 302
  files for the Windows box, each with its hash: tt-accept.py 0a46610acb13 | tt-bridge.py 01aad078bee7 | tt-bridge-core.py 024bb9ae973f | tt-fake-mt5.py c4cf301ff761 | tt-requirements.txt 0c33071a62c6
  packages of this build against requirements.lock: 40 of 40 equal | none differs | running: fastapi 0.170.7 starlette 1.11.2
Traceback lines since the restart: app 0  sweeper 0
disk: 107G free of 193G, 45% used
== U23 done ==
```

Read back:
- **`app 5.312  sweeper 5.312  head 18e6022`**: the merge commit runs. app and sweeper Up 4 minutes, app healthy;
  cryptohunter, stockhunter, db, redis Up 7 hours: not touched.
- Tables 9 of 9. `trading_terminal ON | trading_terminal_execution ON`: as he left them. 1 service, 1 account, 4
  commands: the same counts as at U22, so nothing was sent meanwhile.
- The page of 5.312: four `True`. Four pages 302. The five files for the Windows box keep their hashes
  (`tt-bridge-core.py 024bb9ae973f`): nothing to do on the Windows box.
- **`40 of 40 equal | none differs | running: fastapi 0.170.7 starlette 1.11.2`: the first build of his box from the
  lock, and every package is the one the suite ran on.** His point 1 is closed on the box itself.
- Traceback 0 and 0 since the restart; 107G free.
- **NOT SEEN:** the first lines of the block (the build's own output); whether the execution service on the Windows
  box reconnected after the restart (the page's LIVE pill says it; the block does not read it); **his phones:
  P1 to P10 above are still NOT RUN**, and a phone keeps the old page until it is reloaded. Orders on a real
  MetaTrader from this page: still NOT RUN (R6).

### His message after 5.312 was on the box, with a picture of his iPhone (30 Dec 2026, about 20:00 UTC; filed 2026-12-30 20:25 UTC) — WORD FOR WORD

```
Yes all done sir so now handsoff? or will you update DXY_H7, VIX _F7 but you did not update what i wrote last massage for helping note and if possible to make one SMC indicator buy or sell all time show with sl , tp and entry and it should update every time so anytime possble to trade. thanks if you do not want then can write for new window. this is first time i like this terminal nearly one year after.
```

And, while the work on it ran:

```
Also do not see tradingview style News circle.
```

Read back:
- **The picture (iPhone, Safari, `app.signalmesh.dev`, upright, the Chart view, XAGUSD M15, 20:57 on the phone's
  clock): the page of 5.312 on a REAL phone.** DEMO, LIVE, E-STOP on the top row; Sell 40.408, 13 pts, Buy 40.421 on
  the buttons; the bottom bar with four views; equity 5,317.28 USD; "Last 30 days · closed 56 · win rate 44.6% (25
  of 56) · profit factor 0.43"; the structure studies drawn. So P1 of the phone list is SEEN on iPhone Safari
  upright. **NOT SEEN: landscape, Android Chrome, the other three views, any order from a phone.** Two things look
  wrong in it and are cosmetic: the legend's lines lie over the S/R labels at the top of the chart, and the clock
  line takes two lines.
- "handsoff?": no hand-off was made; the work went on in this window.
- **"will you update DXY_H7, VIX _F7"**: the broker's names for the platform's DXY and VIX. These are DATED futures
  contracts (H7 = March 2027, F7 = January 2027): a name written into the code would be wrong after its month. Built
  in 5.313 as a rule instead: the contract is taken from the broker's OWN symbol list. That his broker's list holds
  exactly these two names is HIS word; no paste has shown the list (block U24 prints it).
- **"what i wrote last massage for helping note"**: the written market reading of the evening (filed above).
  Built in 5.313 as the note "Plan and reading", for the timeframe on the chart only. NOT in it: several timeframes
  side by side, RSI / MACD lines, overnight high / low, the daily forecast, Fibonacci, "buy conditions n of 6".
- **"one SMC indicator buy or sell all time show with sl , tp and entry and it should update every time so anytime
  possble to trade"**: built in 5.313 as the PLAN study, with ONE difference from his words that he must know:
  **it does not say buy or sell at every moment.** It shows a BUY plan and a SELL plan, each with entry, SL and two
  targets, and each with a state. When no bar has confirmed a break it says WAIT and names the two levels a bar
  must CLOSE beyond. A plan that names a side at every moment would be false whenever the bars have confirmed
  nothing ("I do not want anything false sir"). It updates with every read of the bars (2 seconds while LIVE).
  It is UNTESTED (n = 0), it is display, and it is not connected to Algo or to any order.
- "if you do not want then can write for new window": not needed.
- "this is first time i like this terminal nearly one year after": his word on the page of 5.312.
- **"Also do not see tradingview style News circle."**: the Trading Terminal page had none. Built in 5.313 from the
  platform's own calendar table, placed by the broker-clock rule, only for a broker that rule was measured on.

### 5.313 on the stand-in (filed 2026-12-30 20:25 UTC) — SIMULATED, not his MetaTrader

The real app on the lock's packages, the real execution service, a MADE-UP broker (prices invented; its clock is
real UTC + 2 hours), Chromium on a desktop size and with an iPhone 13 profile. Five calendar events were put into
the stand-in's table by hand, named STAND-IN.
- The legend read `PLAN WAIT · BUY if a bar closes above 2663.28 · SELL if a bar closes below 2636.37 · untested`
  on M15, M5 and M30, with one dotted line at each level; on H1 it read `BUY IN PLAY · entry 2663.47 · SL 2631.87 ·
  TP1 2684.53 · TP2 2701.39 · untested`, with the entry and SL lines drawn and the SELL level dotted.
- The note opened from PLAN and read the four parts; 0 console errors on both sizes.
- With the account's server as the broker reported it (`SIMULATED`): the note said the clock is NOT KNOWN and no
  circle was drawn, although the events were listed. With the stand-in told to treat that server as a known clock:
  four circles above the clock line (orange, grey, red, red), and the note said a live quote agrees with the rule.
- NOT tried on the stand-in: the button that fills a ticket from a CONFIRMED plan (no plan was CONFIRMED on the
  made-up prices while it was looked at; the state is covered by the node tests, the button by reading its code);
  a real phone; a quote that disagrees with the clock rule in a browser (covered by a node test).

## BLOCK U24 — WRITES (filed 2026-12-30 20:25 UTC; for 5.313; NOT handed: there is no merge word, and no S0 of the same hour; HANDED 21:07 UTC after his word and his S0 paste of 21:01 UTC, see the end of this file)

Linux box `vmi3221804`. Updates the box to 5.313: pulls, builds `app` and `sweeper`, starts both, waits four minutes,
then reads. 5.313 changes the Trading Terminal only: its page (four files changed and one new under
`app/templates/dash/tt/`), `app/services/tt/watch.py`, the new `app/services/tt/news.py` and one read-only route.
No table, no column, no switch, no setting, no package, no file for the Windows box (the five hashes stay). It does
NOT touch cryptohunter, stockhunter, the database, the Windows box or any MetaTrader. **While app restarts, the
execution service on the Windows box cannot reach the platform; it waits and asks again by itself (seen at U21 and
U22).** It stops before anything is built when the branch is not `claude/quirky-davinci-8wvfxd`, when the running
version is neither 5.312 nor 5.313, when the pull does not bring 5.313, or when the Dockerfile does not install the
lock. Part 2 is read-only. It is U23's line with the version numbers moved, the page line of 5.313, a fifth page
(`news.json`), and one new line: **how many names the broker's own list holds, which of them are of the dollar
index and the VIX, and what the Market Watch would name for DXY and VIX.**
Tried on a stand-in at 20:25 UTC (fake docker / git / sleep / df; part 2 for real against the 5.313 tree on a copy of
the stand-in's sqlite file, the real app on port 8000, Python and packages made from the lock): the good path
printed the four `True`, five pages 302, the five files with `tt-bridge-core.py 024bb9ae973f`, `40 of 40 equal |
none differs`, started app and sweeper; already on 5.313: builds and starts again; box on 5.311, wrong branch, a
pull that brings nothing, a pull that fails, a build that fails, a Dockerfile that does not install the lock:
nothing was started. The contract line read `the broker lists 9 names | … none (or the service has not sent its
list since its last login) | … DXY -> None | VIX -> None` on the made-up broker, and, after `DXY_H7 VIX_F7 VIX_G7
UST10Y_H7` were written into the copy's list by hand, `the broker lists 13 names | … DXY_H7 VIX_F7 VIX_G7 | … DXY
-> DXY_H7 | VIX -> VIX_F7`. The four page checks against the tree of 5.312 (`18e6022`): 0 0 0 0.
NOT tried: his box's docker and compose, Postgres, the whole block against a real container.
What it hides: the build's own output is shown as it comes; `cut -c1-520` and `tail -n 26` cut part 2 (the
contract line is cut at 520 characters: a long list of names loses its end); the Traceback count is of the last 6
minutes only; the four `True` say the FILES of the build hold the new text, not that his browser shows it (a
browser keeps the old page until it is reloaded); `DXY -> None` can mean "the broker has no such contract" or "the
service has not sent its list since its last login": the count of names beside it tells the two apart (0 names =
no list yet).
Correct output: `running app 5.312  sweeper 5.312   head before 18e6022`, the pull, `requirements.lock: 40 packages
at one version each`, two builds, then `app 5.313  sweeper 5.313  head` and the merge's seven characters, tables 9 of
9, the two switches as he left them, `the page of 5.313 in this build: … True | … True | … True | … True`, the
contract line, five pages 302, `tt-bridge-core.py 024bb9ae973f`, `40 of 40 equal | none differs | running: fastapi
0.170.7 starlette 1.11.2`, Traceback 0 and 0, `== U24 done ==`.

```bash
cd /srv/brotherbot && echo "== U24: update the box to 5.313 (RESTARTS app and sweeper; cryptohunter and stockhunter are not touched; the two switches of the Trading Terminal are not changed; no file for the Windows box changes) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.312" ] || [ "$v" = "5.313" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.313"' app/version.py && grep -qF 'pip install --no-cache-dir --require-hashes -r requirements.lock' Dockerfile && echo "requirements.lock: $(grep -c '==' requirements.lock) packages at one version each; the image installs these and no other" && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --" ; docker compose exec -T app python -c $'import urllib.request, urllib.error\nfrom sqlalchemy import func, inspect\nfrom app.database import SessionLocal, engine\nfrom app.models.tt import TTAccount, TTBridge, TTCommand\nfrom app.services.tt import core\nnames = sorted(t for t in inspect(engine).get_table_names() if t.startswith("tt_"))\nprint("  tables:", len(names), "of 9 |", " ".join(names))\ndb = SessionLocal()\ntry:\n    f = core.flags(db)\n    print("  switches: trading_terminal", "ON" if f["module"] else "OFF", "| trading_terminal_execution", "ON" if f["execution"] else "OFF", "| an update changes neither: each stands as it was last clicked")\n    print("  rows: execution services", db.query(func.count(TTBridge.id)).scalar(), "| accounts", db.query(func.count(TTAccount.id)).scalar(), "| commands", db.query(func.count(TTCommand.id)).scalar())\n    import os, app as A\n    d = os.path.join(os.path.dirname(A.__file__), "templates", "dash", "tt")\n    def has(name, text):\n        try:\n            return text in open(os.path.join(d, name), encoding="utf-8").read()\n        except Exception as e:\n            return type(e).__name__\n    print("  the page of 5.313 in this build: the plan study", has("_tt_indicators.js", "plan: function (b, n, k, s)"), "| the note and the news circles", has("_tt_plan.js", "function newsPaint(ctx, w, h)"), "| the page includes the file", has("terminal.html", "dash/tt/_tt_plan.js"), "| plan and news ON until switched off", has("_tt_chart.js", "plan: {on: true, sl: 1.5, tp1: 1, tp2: 1.8}, news: {on: true}"))\n    from app.services.tt import watch\n    from app.models.tt import TTState\n    every = set()\n    for s in db.query(TTState).all():\n        every |= set(str(x) for x in (s.all_symbols or []))\n    near = sorted(x for x in every if x.upper().startswith(("DXY", "VIX", "USDX")))\n    print("  dated contracts: the broker lists", len(every), "names | of the dollar index and the VIX:", " ".join(near) if near else "none (or the service has not sent its list since its last login)", "| the Market Watch would name DXY ->", watch.broker_name("DXY", every), "| VIX ->", watch.broker_name("VIX", every))\nfinally:\n    db.close()\nclass N(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\no = urllib.request.build_opener(N)\nout = []\nfor p in ("/trading-terminal", "/trading-terminal/accounts", "/trading-terminal/strategies", "/trading-terminal/state.json", "/trading-terminal/news.json"):\n    try:\n        c = o.open("http://127.0.0.1:8000" + p, timeout=15).status\n    except urllib.error.HTTPError as e:\n        c = e.code\n    except Exception as e:\n        c = type(e).__name__\n    out.append(p + " " + str(c))\nprint("  without a login (302 or 303 = sent to the login page; 404 = the route is not there):", " | ".join(out))\ndl = []\nfor n in ("tt-accept.py", "tt-bridge.py", "tt-bridge-core.py", "tt-fake-mt5.py", "tt-requirements.txt"):\n    try:\n        h = o.open("http://127.0.0.1:8000/downloads/" + n + ".sha256", timeout=15).read().decode().strip()\n    except Exception as e:\n        h = type(e).__name__\n    dl.append(n + " " + (h[:12] if len(h) == 64 else "NOT SERVED (" + h[:20] + ")"))\nprint("  files for the Windows box, each with its hash:", " | ".join(dl))\nimport fastapi, starlette\nfrom importlib import metadata\nlock, err = {}, ""\ntry:\n    for l in open("/srv/brotherbot/requirements.lock", encoding="utf-8"):\n        if "==" in l and l[:1].isalnum():\n            n, v = l.split()[0].split("==")\n            lock[n] = v\nexcept Exception as e:\n    err = type(e).__name__\nbad = []\nfor n, v in sorted(lock.items()):\n    try:\n        h = metadata.version(n)\n    except Exception:\n        h = "NOT INSTALLED"\n    if h != v:\n        bad.append(n + " " + h + " (lock " + v + ")")\nprint("  packages of this build against requirements.lock:", ("the lock could not be read: " + err) if not lock else str(len(lock) - len(bad)) + " of " + str(len(lock)) + " equal", "| differ: " + ", ".join(bad)[:260] if bad else "| none differs" if lock else "", "| running: fastapi", fastapi.__version__, "starlette", starlette.__version__)' < /dev/null 2>&1 | cut -c1-520 | tail -n 26 ; echo "Traceback lines since the restart: app $(docker compose logs --since 6m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 6m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== U24 done ==" ; }
```

### His note on the contract names, while 5.313 was being committed (30 Dec 2026; filed 2026-12-30 20:45 UTC) — WORD FOR WORD — A NOTE, his word: "just keep in note"

```
DXY_H7 VIX_F7 VIX_G7 contact alwasy change broker name so it should automatically update new contact name sir. just keep in note
```

Read back:
- He names three contracts (`DXY_H7 VIX_F7 VIX_G7`: the same three the stand-in's line of U24 printed) and says the
  broker's contract name always changes, so the new name must come by itself.
- **That is how 5.313 is built**: no contract name is written in the code. The name is taken from the broker's own
  symbol list each time the Market Watch is made, the nearest month first, the next month from the 15th.
- **Two limits, kept here as he asked, NOT built:**
  1. The execution service sends the broker's symbol list ONCE PER LOGIN (`tt_bridge_core.py`,
     `_sent_all_symbols`). A contract the broker adds later is seen only after the service's next login (a
     reconnect, or a restart of the Windows box). To make that automatic the service must send the list again by
     itself (once a day, say): a change to a file of the Windows box, so a release, new hashes and a W-TT block.
     On his word only.
  2. A Market Watch he has EDITED by hand is his and is never changed: a contract in it stays until he changes
     it. Whether his list is edited: NOT SEEN (the page says "SignalMesh assets, by this broker's names" under an
     unedited list).
- Full suite of 5.313: 3862 passed, 50 skipped, 0 failed (783 s, lockfile environment), commit `d55b952`.

### His answer on 5.313, with a sample picture (30 Dec 2026; filed 2026-12-30 20:52 UTC) — WORD FOR WORD — the picture's extras: ASKED AS "IF YOU WANT", NOT BUILT

```
that is all good. sample addtional picture if you want to update then ok if not then give final update command for box sir
```

Read back:
- "that is all good": his word on what 5.313 was said to be (he has NOT seen it on his own bars: it is on no box).
- **He did not write the word "merge".** His rule is "Merge only when I say merge", so nothing was merged on this
  message. He was handed S0 (read-only) and asked to write the word with the paste: no extra step for him, because
  S0 of the same hour is needed before U24 in any case.
- **The picture** (a TradingView chart of another indicator, a downtrend; small labels are hard to read and are
  given as read): three big tags on the right edge, `SL 41.9467` (red), `E 40.4877` (orange), `TP1 38.5305` (green),
  with a red shaded box between the entry and the stop; a badge `▼ DOWNTREND LH / LL`; marks `CHoCH ↓`, `BOS ↓`,
  `OB`, "Liq Sweep Buy-Side", "Real Move Ride it!"; levels `R 43.01`, `R 42.96`, `S 41.47`, `PDH 42.96`,
  `PDL 40.97`, and a ladder that reads like `R1 42.43`, `S1 40.45`, `S2 39.72`, `S3 38.48`; coloured columns
  behind the bars (sessions, by their look); two moving-average lines.
- **What 5.313 already draws of it:** the plan's entry, SL, TP1 and TP2 as lines with their prices on the axis;
  BOS / CHoCH, sweeps, order blocks, swings, support / resistance (each a study in the Indicators menu).
- **What it does not draw:** the three big coloured tags, the shaded risk box, a trend badge on the chart, the
  previous day's high and low, the R1 / S1 ladder, session columns, a "Real Move" mark.
- **Decision of this window, his to change:** 5.313 is NOT changed for the picture. It passed the full suite as it
  is, and its plan has not yet been seen on his real bars; the look comes after that, as a small release of its own
  (tags `E` / `SL` / `TP`, the shaded box, the trend badge, the previous day's high and low from the bars on the
  chart). A "Real Move" mark and a pivot ladder need a written rule first: none is in this repository.

### His S0 paste and his word to merge 5.313 (30 Dec 2026, 21:01 UTC; filed 2026-12-30 21:07 UTC) — WORD FOR WORD

```
== S0: the live state a new window starts from (READ-ONLY) ==
box clock 2026-12-30 21:01:32 UTC
branch claude/quirky-davinci-8wvfxd  head 18e6022
app 5.312  sweeper 5.312
-- 1 the containers --
app  Up About an hour (healthy)
cryptohunter  Up 9 hours
db  Up 9 hours (healthy)
redis  Up 9 hours
stockhunter  Up 9 hours
sweeper  Up About an hour
-- 2 the platform's watchers that are not GREEN --
shared_signal_ids · AMBER · 12-30 21:01 UTC · last 7 days: 6 sender id(s) named more than one signal, each kept as its own row (identity-v1: one signal = arm + id + symbol) · e.g. PB-SELL-20261228194500, PB-SELL-20261230143000, SS-SELL-2026122810
mt5_outside_witness · RED · 12-30 21:01 UTC · DIFFERENCES FOUND — MT5 52834417: DIFFERENCES FOUND — DIFFERENCES FOUND: 2 of 310 series differ · 310 series (308 MATCH, 2 DIFFERENCES, 0 NOT COMPARED), 264740 bars compared, 264738 identical, MISSING
watcher rows: 20   GREEN 18   newest run 12-30 21:01 UTC
-- 3 the newest three comparisons of MT5 against the platform --
received (UTC) | login | series | differ | compared | missing | extra | different | shifted | clock
12-30 02:21 | 52834417 | 310 | 2 | 264740 | 0 | 0 | 2 | 0 | AGREE
12-29 02:20 | 52834417 | 310 | 3 | 265088 | 0 | 0 | 10 | 0 | AGREE
12-28 02:22 | 52834417 | 310 | 2 | 265015 | 0 | 0 | 9 | 0 | AGREE
-- 4 the nightly backup and its off-server receipt --
last backup: file brotherbot-20261229-2222.dump  bytes 1409825706  ok True  finished 2026-12-29T22:40:59Z  reason
off-server receipt: file brotherbot-20261229-2222.dump  host VMI3230873  at 2026-12-29T23:20:22Z
  the receipt names the last backup: True   same sha256: True
-- 5 the last 24 hours --
Traceback lines: app 0  sweeper 0
disk: 107G free of 193G, 45% used
== S0 done == you have permition merge sir
```

Read back:
- **"you have permition merge sir": the word.** Pull request 241 was merged at 21:06 UTC, merge commit `0090e61`
  (parents `18e6022` and `d3d51a6`). The tree of the merge is the tree of `d3d51a6`, the commit the full suite ran
  on a second time just before: 3862 passed, 50 skipped, 0 failed (750 s, lockfile environment).
- Box clock 21:01:32 UTC. Branch `claude/quirky-davinci-8wvfxd`, head `18e6022`, app 5.312, sweeper 5.312: what
  U24 expects to find.
- Six containers Up; app and sweeper "About an hour" (U23), the other four 9 hours.
- Watchers 20, GREEN 18. The two that are not GREEN are the standing ones: `shared_signal_ids` AMBER,
  `mt5_outside_witness` RED (2 of 310 series differ, 264738 of 264740 bars identical). Neither is of this release.
- The newest comparison is of 30 Dec 02:21 UTC, clock AGREE.
- Backup of 29 Dec 22:22 ok True, the off-server receipt names it, same sha256. **The backup of 30 Dec is not due
  yet at 21:01 (it runs after 22:00): the newest backup is 22 hours old. U24 changes no table and no row.**
- Traceback 0 and 0 in 24 hours; 107G free.
- Block U24 was handed at 21:07 UTC, word for word from this file. Its result: NOT SEEN until he pastes it.

### His U24 paste: 5.313 IS ON THE BOX (30 Dec 2026, between 21:09 and 21:18 UTC: the block's own clock line was not pasted; filed 2026-12-30 21:18 UTC) — WORD FOR WORD, from the line he pasted first

```
app 5.313  sweeper 5.313  head 0090e61
-- 1 the containers --
app  Up 4 minutes (healthy)
cryptohunter  Up 9 hours
db  Up 9 hours (healthy)
redis  Up 9 hours
stockhunter  Up 9 hours
sweeper  Up 4 minutes
-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --
  tables: 9 of 9 | tt_accounts tt_bars tt_bridges tt_commands tt_deals tt_events tt_hist_orders tt_state tt_strategies
  switches: trading_terminal ON | trading_terminal_execution ON | an update changes neither: each stands as it was last clicked
  rows: execution services 1 | accounts 1 | commands 4
  the page of 5.313 in this build: the plan study True | the note and the news circles True | the page includes the file True | plan and news ON until switched off True
  dated contracts: the broker lists 7682 names | of the dollar index and the VIX: DXYZ.NYSE-24 DXY_H7 DXY_Z6 VIX_F7 | the Market Watch would name DXY -> DXY_H7 | VIX -> VIX_F7
  without a login (302 or 303 = sent to the login page; 404 = the route is not there): /trading-terminal 302 | /trading-terminal/accounts 302 | /trading-terminal/strategies 302 | /trading-terminal/state.json 302 | /trading-terminal/news.json 302
  files for the Windows box, each with its hash: tt-accept.py 0a46610acb13 | tt-bridge.py 01aad078bee7 | tt-bridge-core.py 024bb9ae973f | tt-fake-mt5.py c4cf301ff761 | tt-requirements.txt 0c33071a62c6
  packages of this build against requirements.lock: 40 of 40 equal | none differs | running: fastapi 0.170.7 starlette 1.11.2
Traceback lines since the restart: app 0  sweeper 0
disk: 107G free of 193G, 45% used
== U24 done ==
```

Read back:
- **`app 5.313  sweeper 5.313  head 0090e61`**: the merge commit runs. app and sweeper Up 4 minutes, app healthy;
  cryptohunter, stockhunter, db, redis Up 9 hours: not touched.
- Tables 9 of 9. Both switches ON, as he left them. 1 service, 1 account, 4 commands: the same counts as at U23.
- The page of 5.313: four `True`. Five pages 302, `news.json` among them. The five files for the Windows box keep
  their hashes (`tt-bridge-core.py 024bb9ae973f`): nothing to do on the Windows box.
- **The contract line, the first sight of his broker's own list: 7682 names.** Of the dollar index and the VIX:
  `DXYZ.NYSE-24 DXY_H7 DXY_Z6 VIX_F7`. **The Market Watch would name `DXY -> DXY_H7` and `VIX -> VIX_F7`: the two
  names he wrote.** `DXY_Z6` (December 2026) is on the list too and is passed over because the 15th of its month is
  behind us; `DXYZ.NYSE-24` is a share, not a contract of DXY, and is not taken. `VIX_G7` is NOT on the list today:
  when the broker adds it, the service sees it only at its next login (the limit he asked to keep in the note).
- `40 of 40 equal | none differs | running: fastapi 0.170.7 starlette 1.11.2`. Traceback 0 and 0. 107G free.
- **NOT SEEN:** the block's first lines (the pull and the build); the PAGE in his browser (a browser keeps the old
  page until it is reloaded): the plan line on his broker's bars, the note, the news circles, and `DXY_H7` /
  `VIX_F7` in his Market Watch (they come by themselves only if he never edited that list); whether the calendar
  holds rows for his symbols; whether the execution service reconnected after the restart (the LIVE pill says it).
  **The plan's results: none exist. It is UNTESTED.**

### After U24: his answer and four asks (30 Dec 2026, about 21:22 UTC; filed 2026-12-30 21:47 UTC) — WORD FOR WORD

```
ee the PLAN line on the chart and DXY_H7 / VIX_F7 in the Market Watch, sir? yes all ok But how to set SL , TP did you have plan update rej, Fib and ZigZag line or swing and elite wave if you do this then i think i do not need to go old terminal . i like this terminal. News ball come but no news show how in tradingview news ball click. Market Watch can make group. everyday evening MT5 my local computer connection problem but this terminal work.
```

Read back:
- **"yes all ok": the page of 5.313 is SEEN by him** (the PLAN line, `DXY_H7` / `VIX_F7` in the Market Watch).
- "how to set SL , TP": answered by his next two pastes (below) and built as 5.314 section 1 and 2.
- "rej, Fib and ZigZag line or swing and elite wave": ZigZag and Fibonacci BUILT (5.314). Swings: there since 5.311
  (HH/HL/LH/LL). "rej" (rejection): the Sweeps study marks a wick beyond a swing level that closes back; a mark at
  Support / Resistance is NOT built (needs a written rule). **"elite wave" (Elliott wave): NOT built**, and he was
  told why: no one rule gives one count from the bars.
- "News ball come but no news show": BUILT (a click or tap opens the events).
- "Market Watch can make group": BUILT, by the broker's own folders.
- "everyday evening MT5 my local computer connection problem but this terminal work": his word; NOT SEEN here.

### His paste of a refused ticket (mid-turn, about 21:30 UTC) — WORD FOR WORD

```
New Order✕
Symbol
Bid
3523.29
5 pts · 1 s
Ask
3523.34
Type
SELLBUY
VolumeSize by risk %
Volume (lots)
−+
Stop LossTake ProfitDeviation (points)
Now click the chart to set the Stop Loss price (or type it).
Entry3523.34
Volume0.02 lots
Stop distance3482.34
Risk if the stop is hit6,964.68 USD · 131.20%
Reward at the target6,960.68 USD
Reward : risk1.00 : 1
Margin352.33 USD · used after 6.6%
Spread5 pts · 0.001%
Quote age1 s
Volume the risk % gives0.00 lots

* The server refused the preview.
* For a BUY the take profit must be above 3523.29000.
* This order risks 131.20 % of equity (6964.68 USD); the limit is 1 %.

BUY 0.02 XAUUSD at market
```

Read back:
- Gold at 3523.29 / 3523.34, BUY 0.02 at market. **Stop distance 3482.34 means the Stop Loss field held 41.00
  (3523.34 − 3482.34); the reward 6,960.68 USD at 2 USD per 1.00 of price means the Take Profit field held 43.00.**
  Worked out from his numbers; the two fields themselves are not in the paste.
- **The server refused it**: the take profit is below a BUY's price, and the risk is 131.20 % against a limit of
  1 %. Nothing was sent. The guard did its work.

### His next message: the cause (mid-turn, about 21:33 UTC) — WORD FOR WORD

```
New Order this order should automatic slect current asset page deffalt is it? i am silver chart but new order show gold so you understand sir
```

Read back:
- **He was on the silver chart and the ticket said gold.** 41 and 43 are silver's prices. This is a FAULT of the page:
  an open ticket kept its symbol when the chart went to another one.
- Reproduced in a browser on the stand-in at 21:38 UTC, before any fix: ticket opened on XAUUSD, XAGUSD clicked in
  the Market Watch, chart XAGUSD, ticket still XAUUSD; SL 41 and TP 43 typed gave "Stop distance 2620.86" and "For a
  BUY the take profit must be above 2661.74000" (the stand-in's made-up gold): his pattern. After the fix, the same
  run: the ticket is on XAGUSD and empty. Pressing "New Order" again always took the chart's symbol, before and after.

### His paste: THE FIRST ORDER FROM THE PAGE CONFIRMED BY THE BROKER (mid-turn, about 21:39 UTC) — WORD FOR WORD

```
Symbol	Ticket	Time (server)	Type	Volume	Open price	S / L	T / P	Current	Swap	Profit	Strategy / comment	
XAGUSD	2204090369	12-30 23:37:34	BUY ▲	0.01	40.474	38.000	43.000	40.463	0.00	−0.11	SM37	. CONFIRMED by the broker: ticket 2204090369 at 40.474
Volume 0.01. CONFIRMED by the broker · order 2204090369 · deal 1773617720 · 0.01 at 40.474 · no slippage against the price you saw (order #37) here work but my mt5 terminal stale market so i am not wrong do this terminal sir. thanks
```

Read back:
- **BUY 0.01 XAGUSD at 40.474, Stop Loss 38.000, Take Profit 43.000, ticket 2204090369, deal 1773617720, the page's
  order #37, comment SM37, "CONFIRMED by the broker", "no slippage against the price you saw".** Server time
  23:37:34 is 21:37:34 UTC by the clock rule; this window's clock read 21:40 when the paste arrived: they agree.
- **This is the first time an order passing on his MetaTrader is SEEN, and it is seen in HIS PASTE OF THE PAGE**
  (the Positions row and the ticket's line). The page says "confirmed" only from the broker's answer.
  NOT SEEN: MetaTrader's own window ("my mt5 terminal stale market"), the service's journal, a modify or a close
  from the page on the real broker.
- **R6 stays NOT RUN**: one order by hand is not the complete lifecycle on a demo account of its own. R7 NOT RUN.
- The account on the page is 52901228, the v18 bot's DEMO account: the position stands among the bot's own. How
  v18's own numbers treat a position it did not open: NOT KNOWN.
- "so i am not wrong do this terminal": his word. The page worked while his own MetaTrader was stale.

### 5.314 on the stand-ins (30 Dec 2026, 21:38 to 21:47 UTC)
Real app on the lock packages, real service, a MADE-UP broker (clock UTC+2, folders "Simulated\Metals" and so on).
- His fault reproduced before the fix and gone after it (above).
- Ticket, Chromium desktop: distances 15 and 30 on a BUY gave SL 2646.27 / TP 2691.27 from the ask 2661.27; SELL
  turned them to 2676.00 / 2631.00; a typed SL price 2700 kept its price; BUY LIMIT at 2600 gave TP 2630.00; SL
  distance 12.5 gave 2587.50; an emptied distance emptied its price; SL 41 gave the amber sentence "98.4% away";
  choosing EURUSD in the ticket took the chart to EURUSD.
- Market Watch: four groups with their counts; one closed and opened; "Groups" off gave the flat list.
- ZigZag and Fibonacci switched on in the Indicators menu: drawn, legend "ZigZag Fib untested · closed bars".
- A news circle opened by a click (desktop) and by a tap (iPhone 13 profile): two STAND-IN events with their values.
- 0 console errors in every run. NOT tried: his MetaTrader's bars and folders, a real phone.

## BLOCK U25 — WRITES (filed 2026-12-30 21:47 UTC; for 5.314; NOT handed: 5.314 is a draft, there is no merge word)

Linux box `vmi3221804`. It RESTARTS `app` and `sweeper`. Derived from U24: versions moved, the page line reads the
five things of 5.314, one new line prints the broker's folders the Market Watch would group by.

```bash
cd /srv/brotherbot && echo "== U25: update the box to 5.314 (RESTARTS app and sweeper; cryptohunter and stockhunter are not touched; the two switches of the Trading Terminal are not changed; no file for the Windows box changes) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.313" ] || [ "$v" = "5.314" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.314"' app/version.py && grep -qF 'pip install --no-cache-dir --require-hashes -r requirements.lock' Dockerfile && echo "requirements.lock: $(grep -c '==' requirements.lock) packages at one version each; the image installs these and no other" && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --" ; docker compose exec -T app python -c $'import urllib.request, urllib.error\nfrom sqlalchemy import func, inspect\nfrom app.database import SessionLocal, engine\nfrom app.models.tt import TTAccount, TTBridge, TTCommand\nfrom app.services.tt import core\nnames = sorted(t for t in inspect(engine).get_table_names() if t.startswith("tt_"))\nprint("  tables:", len(names), "of 9 |", " ".join(names))\ndb = SessionLocal()\ntry:\n    f = core.flags(db)\n    print("  switches: trading_terminal", "ON" if f["module"] else "OFF", "| trading_terminal_execution", "ON" if f["execution"] else "OFF", "| an update changes neither: each stands as it was last clicked")\n    print("  rows: execution services", db.query(func.count(TTBridge.id)).scalar(), "| accounts", db.query(func.count(TTAccount.id)).scalar(), "| commands", db.query(func.count(TTCommand.id)).scalar())\n    import os, app as A\n    d = os.path.join(os.path.dirname(A.__file__), "templates", "dash", "tt")\n    def has(name, text):\n        try:\n            return text in open(os.path.join(d, name), encoding="utf-8").read()\n        except Exception as e:\n            return type(e).__name__\n    print("  the page of 5.314 in this build: the ticket follows the chart", has("_tt_ticket.js", "function ticketFollow()"), "| a level as a distance", has("_tt_ticket.js", "function ticketLevels(src)"), "| ZigZag and Fibonacci", has("_tt_indicators.js", "zigzag: function (swings)"), "| a click on a news circle", has("_tt_plan.js", "function newsClick(x, y)"), "| Market Watch groups", has("_tt_plan.js", "function mwOrder(list, pathOf, on, closed)"))\n    from app.services.tt import watch\n    from app.models.tt import TTState\n    every = set()\n    for s in db.query(TTState).all():\n        every |= set(str(x) for x in (s.all_symbols or []))\n    near = sorted(x for x in every if x.upper().startswith(("DXY", "VIX", "USDX")))\n    print("  dated contracts: the broker lists", len(every), "names | of the dollar index and the VIX:", " ".join(near) if near else "none (or the service has not sent its list since its last login)", "| the Market Watch would name DXY ->", watch.broker_name("DXY", every), "| VIX ->", watch.broker_name("VIX", every))\n    sp = {}\n    for s in db.query(TTState).all():\n        sp.update(s.symbols or {})\n    fold = sorted(set(str(v.get("path") or "").rpartition(chr(92))[0] for v in sp.values() if isinstance(v, dict)) - {""})\n    print("  Market Watch groups: the service sent the rules of", len(sp), "symbols |", sum(1 for v in sp.values() if isinstance(v, dict) and v.get("path")), "of them with a folder of the broker | folders:", " ; ".join(fold) if fold else "none")\nfinally:\n    db.close()\nclass N(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\no = urllib.request.build_opener(N)\nout = []\nfor p in ("/trading-terminal", "/trading-terminal/accounts", "/trading-terminal/strategies", "/trading-terminal/state.json", "/trading-terminal/news.json"):\n    try:\n        c = o.open("http://127.0.0.1:8000" + p, timeout=15).status\n    except urllib.error.HTTPError as e:\n        c = e.code\n    except Exception as e:\n        c = type(e).__name__\n    out.append(p + " " + str(c))\nprint("  without a login (302 or 303 = sent to the login page; 404 = the route is not there):", " | ".join(out))\ndl = []\nfor n in ("tt-accept.py", "tt-bridge.py", "tt-bridge-core.py", "tt-fake-mt5.py", "tt-requirements.txt"):\n    try:\n        h = o.open("http://127.0.0.1:8000/downloads/" + n + ".sha256", timeout=15).read().decode().strip()\n    except Exception as e:\n        h = type(e).__name__\n    dl.append(n + " " + (h[:12] if len(h) == 64 else "NOT SERVED (" + h[:20] + ")"))\nprint("  files for the Windows box, each with its hash:", " | ".join(dl))\nimport fastapi, starlette\nfrom importlib import metadata\nlock, err = {}, ""\ntry:\n    for l in open("/srv/brotherbot/requirements.lock", encoding="utf-8"):\n        if "==" in l and l[:1].isalnum():\n            n, v = l.split()[0].split("==")\n            lock[n] = v\nexcept Exception as e:\n    err = type(e).__name__\nbad = []\nfor n, v in sorted(lock.items()):\n    try:\n        h = metadata.version(n)\n    except Exception:\n        h = "NOT INSTALLED"\n    if h != v:\n        bad.append(n + " " + h + " (lock " + v + ")")\nprint("  packages of this build against requirements.lock:", ("the lock could not be read: " + err) if not lock else str(len(lock) - len(bad)) + " of " + str(len(lock)) + " equal", "| differ: " + ", ".join(bad)[:260] if bad else "| none differs" if lock else "", "| running: fastapi", fastapi.__version__, "starlette", starlette.__version__)' < /dev/null 2>&1 | cut -c1-520 | tail -n 28 ; echo "Traceback lines since the restart: app $(docker compose logs --since 6m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 6m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== U25 done ==" ; }
```

Tried on the stand-in (fake docker and git, the real tree at 5.314, the real Python of the lock, a stand-in database):
- good path: `running app 5.313`, pull, two builds, `app 5.314  sweeper 5.314`, the page line with five `True`, the
  contract line, `Market Watch groups: the service sent the rules of 9 symbols | 9 of them with a folder of the
  broker | folders: Simulated\Crypto ; ...`, five pages 302, `tt-bridge-core.py 024bb9ae973f`, `40 of 40 equal`,
  `== U25 done ==`; app and sweeper started.
- already on 5.314: builds again and passes. Box on 5.312, wrong branch, pull brings nothing, pull fails, build
  fails, Dockerfile without the lock: nothing started. A Python that is not the lock's: `20 of 40 equal | differ:`.
- NOT tried: his box's docker, compose and Postgres. What it hides: lines cut at 520 characters; Tracebacks of the
  last 6 minutes only; `0 symbols` on the groups line means the service has not sent its rules, not "no folders".

### His next ask, while 5.314's suite ran (30 Dec 2026, about 21:52 UTC; filed 2026-12-30 22:02 UTC) — WORD FOR WORD

```
All those indicator when select then should show entry (Valid, waiting,) sl, tp sir other wishe this will nothing help me also need zigzag line confirmation every line try to advance if possible thanks
```

Read back:
- **He wants every selected indicator to show an entry with its state (valid, waiting), a Stop Loss and a Take
  Profit; "otherwise this will nothing help me".** And a ZigZag that marks each line as confirmed, "advanced".
- NOT built in 5.314: 5.314 holds the fix of the wrong-symbol ticket and was already under its full suite. It is a
  release of its own (5.315) and waits for 5.314's merge, because this window has one branch.
- What it means, said to him: each such entry is a RULE written by this window (as the PLAN of 5.313 is one rule on
  structure breaks). "Valid" can only mean "the rule's condition is met on closed bars", never "this trade wins".
  Every one of them starts UNTESTED, n = 0. Nothing of it may be wired to Algo or to an order.
- The full suite on 5.314's tree (before this entry and one changelog line were written): 3891 passed, 50 skipped,
  0 failed (715 s), lockfile environment.

### His word to merge 5.314 (30 Dec 2026, about 22:10 UTC; filed 2026-12-30 22:11 UTC) — WORD FOR WORD

```
Shall I merge 5.314 now, so I can give the box command and then build 5.315?- yes sir
```

Read back:
- He quoted this window's question, which holds the word "merge" and the number 5.314, and answered "yes sir".
  Taken as his word to merge 5.314, and nothing more: it is not a word for 5.315's merge, and not a word for the box.
- Pull request 242 was merged at 22:11 UTC, merge commit `154154a` (parents `0090e61` and `1aa222f`). The tree of
  the merge is the tree of `1aa222f`. The full suite ran on that tree's code before two lines of documents were
  written (3891 passed, 0 failed); the document tests ran after them (106 passed).
- **Block U25 is NOT handed yet.** The last S0 is of 21:01 UTC, more than an hour old. Block S0 was given first.

### His S0 paste before U25, with a remark on the rules (30 Dec 2026, 22:18 UTC; filed 2026-12-30 22:20 UTC) — WORD FOR WORD

```
I think rule should different as different asset is it sir.== S0: the live state a new window starts from (READ-ONLY) ==
box clock 2026-12-30 22:18:45 UTC
branch claude/quirky-davinci-8wvfxd  head 0090e61
app 5.313  sweeper 5.313
-- 1 the containers --
app  Up About an hour (healthy)
cryptohunter  Up 10 hours
db  Up 10 hours (healthy)
redis  Up 10 hours
stockhunter  Up 10 hours
sweeper  Up About an hour
-- 2 the platform's watchers that are not GREEN --
shared_signal_ids · AMBER · 12-30 22:15 UTC · last 7 days: 6 sender id(s) named more than one signal, each kept as its own row (identity-v1: one signal = arm + id + symbol) · e.g. PB-SELL-20261228194500, PB-SELL-20261230143000, SS-SELL-2026122810
mt5_outside_witness · RED · 12-30 22:15 UTC · DIFFERENCES FOUND — MT5 52834417: DIFFERENCES FOUND — DIFFERENCES FOUND: 2 of 310 series differ · 310 series (308 MATCH, 2 DIFFERENCES, 0 NOT COMPARED), 264740 bars compared, 264738 identical, MISSING
watcher rows: 20   GREEN 18   newest run 12-30 22:15 UTC
-- 3 the newest three comparisons of MT5 against the platform --
received (UTC) | login | series | differ | compared | missing | extra | different | shifted | clock
12-30 02:21 | 52834417 | 310 | 2 | 264740 | 0 | 0 | 2 | 0 | AGREE
12-29 02:20 | 52834417 | 310 | 3 | 265088 | 0 | 0 | 10 | 0 | AGREE
12-28 02:22 | 52834417 | 310 | 2 | 265015 | 0 | 0 | 9 | 0 | AGREE
-- 4 the nightly backup and its off-server receipt --
last backup: file brotherbot-20261229-2222.dump  bytes 1409825706  ok True  finished 2026-12-29T22:40:59Z  reason
off-server receipt: file brotherbot-20261229-2222.dump  host VMI3230873  at 2026-12-29T23:20:22Z
  the receipt names the last backup: True   same sha256: True
-- 5 the last 24 hours --
Traceback lines: app 0  sweeper 0
disk: 107G free of 193G, 45% used
== S0 done ==
```

Read back:
- **"I think rule should different as different asset is it sir."** His remark on the entries asked for 5.315: a
  rule should differ by asset. Answered: yes in principle, and the system's own record says assets behave
  differently; but this window holds NO measured rule per asset, and different numbers chosen by feel would be
  made-up numbers. What can be built without inventing: one rule shape whose sizes come from each asset's own ATR
  (so the distances already differ by asset), and settings kept PER SYMBOL so he can set each asset himself.
  Rules that are different in kind per asset need evidence per asset first. NOT built; noted for 5.315.
- Box clock 22:18:45 UTC. Branch `claude/quirky-davinci-8wvfxd`, head `0090e61`, app 5.313, sweeper 5.313: what
  U25 expects to find. Six containers Up. Watchers 20, GREEN 18; the two not GREEN are the standing ones.
- **The backup of 30 Dec had not started at 22:18** (the newest is of 29 Dec 22:22, finished 22:40:59). By its file
  name it starts at 22:22 from the host's cron. Read from `scripts/backup.sh`: the dump goes through the `db`
  container, which U25 does not touch; the `app` container is used only to send a FAILURE notice. He was told to
  start U25 after 22:45 UTC so the build does not run beside the dump.
- Traceback 0 and 0 in 24 hours; 107G free.
- Block U25 was handed at 22:20 UTC, word for word from this file (checked byte for byte against the tried text).
  Its result: NOT SEEN until he pastes it.

### His U25 paste: 5.314 IS ON THE BOX (30 Dec 2026, started 23:00:03 UTC; filed 2026-12-30 23:09 UTC) — WORD FOR WORD

```
== U25: update the box to 5.314 (RESTARTS app and sweeper; cryptohunter and stockhunter are not touched; the two switches of the Trading Terminal are not changed; no file for the Windows box changes) ==
2026-12-30 23:00:03 UTC
running app 5.313  sweeper 5.313   head before 0090e61
remote: Enumerating objects: 100, done.
remote: Counting objects: 100% (85/85), done.
remote: Compressing objects: 100% (23/23), done.
remote: Total 56 (delta 52), reused 36 (delta 33), pack-reused 0 (from 0)
Unpacking objects: 100% (56/56), 33.62 KiB | 12.00 KiB/s, done.
From github.com:sabuj14eu/Sniper-System
   0090e61..154154a  claude/quirky-davinci-8wvfxd      -> origin/claude/quirky-davinci-8wvfxd
   20f5e1e..5d5bcd6  claude/eloquent-heisenberg-gg9niu -> origin/claude/eloquent-heisenberg-gg9niu
Updating 0090e61..154154a
Fast-forwardapp 5.314  sweeper 5.314  head 154154a
-- 1 the containers --
app  Up 4 minutes (healthy)
cryptohunter  Up 11 hours
db  Up 11 hours (healthy)
redis  Up 11 hours
stockhunter  Up 11 hours
sweeper  Up 4 minutes
-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --
  tables: 9 of 9 | tt_accounts tt_bars tt_bridges tt_commands tt_deals tt_events tt_hist_orders tt_state tt_strategies
  switches: trading_terminal ON | trading_terminal_execution ON | an update changes neither: each stands as it was last clicked
  rows: execution services 1 | accounts 1 | commands 5
  the page of 5.314 in this build: the ticket follows the chart True | a level as a distance True | ZigZag and Fibonacci True | a click on a news circle True | Market Watch groups True
  dated contracts: the broker lists 7682 names | of the dollar index and the VIX: DXYZ.NYSE-24 DXY_H7 DXY_Z6 VIX_F7 | the Market Watch would name DXY -> DXY_H7 | VIX -> VIX_F7
  Market Watch groups: the service sent the rules of 31 symbols | 31 of them with a folder of the broker | folders: Bonds CFDs ; Commodities\Energies\Energies Spot ; Commodities\Metals ; Crypto ; Forex\Majors ; Forex\Minors ; Indices\Indices Futures ; Indices\Indices Spot\Major Spot Indices ; Stock CFD's\Nasdaq\24HR NAS
  without a login (302 or 303 = sent to the login page; 404 = the route is not there): /trading-terminal 302 | /trading-terminal/accounts 302 | /trading-terminal/strategies 302 | /trading-terminal/state.json 302 | /trading-terminal/news.json 302
  files for the Windows box, each with its hash: tt-accept.py 0a46610acb13 | tt-bridge.py 01aad078bee7 | tt-bridge-core.py 024bb9ae973f | tt-fake-mt5.py c4cf301ff761 | tt-requirements.txt 0c33071a62c6
  packages of this build against requirements.lock: 40 of 40 equal | none differs | running: fastapi 0.170.7 starlette 1.11.2
Traceback lines since the restart: app 0  sweeper 0
disk: 107G free of 193G, 45% used
== U25 done ==
```

Read back:
- Started 23:00:03 UTC, 41 minutes after his S0 (22:18): within the hour. `running app 5.313  sweeper 5.313   head
  before 0090e61`, the pull `0090e61..154154a`, then **`app 5.314  sweeper 5.314  head 154154a`**: the merge commit
  runs. The lines between "Fast-forward" and "app 5.314" (the files, the two builds) are not in his paste.
- app and sweeper Up 4 minutes, app healthy; the other four Up 11 hours: not touched.
- Tables 9 of 9; both switches ON as he left them; 1 service, 1 account, **commands 5** (4 at U24: his order of
  21:37 UTC is the fifth row. The page called it "order #37": that number is the row's id, not a count. Why the ids
  have gaps: NOT examined.)
- The page of 5.314: five `True`. Five pages 302. The five files for the Windows box keep their hashes.
- Dated contracts: as at U24 (7682 names; `DXY_H7`, `VIX_F7`).
- **Market Watch groups, the first sight of his broker's own folders: the service sent the rules of 31 symbols, all
  31 with a folder.** `Bonds CFDs`, `Commodities\Energies\Energies Spot`, `Commodities\Metals`, `Crypto`,
  `Forex\Majors`, `Forex\Minors`, `Indices\Indices Futures`, `Indices\Indices Spot\Major Spot Indices`,
  `Stock CFD's\Nasdaq\24HR NAS` and then the line is CUT at 520 characters: more folders may follow, NOT SEEN.
- `40 of 40 equal | none differs`. Traceback 0 and 0 in the 6 minutes read. 107G free.
- **NOT SEEN:** the page in his browser after a reload (the groups, the ticket following the chart, the distance
  boxes, a news circle opened); tonight's backup (due 22:22) and its off-server receipt (about 23:20, minutes after
  this restart): the next S0 shows both.

## 5.315 ON THE STAND-IN (filed 2026-12-30 23:28 UTC) — a DRAFT, pull request 243; NOT merged, NOT on the box

What was built against his two messages above ("All those indicator when select then should show entry (Valid,
waiting,) sl, tp ..." and "I think rule should different as different asset is it sir."): the 5.315 entry of
`docs/CHANGELOG.md`. What was SEEN, all on the stand-in (the real app on the lock packages, the real service, a
MADE-UP broker; `v315.js` in this window's scratch folder), desktop 1440 x 860 and the iPhone 13 profile:
- With Fair Value Gaps, Order Blocks, Liquidity Sweeps, ZigZag and Fibonacci switched on beside the Plan, the tab
  "Setups" held six lines: the Plan's two sides NOT CONFIRMED, `Fair value gap SELL VALID 2642.67`, `Order block
  BUY TP2 2646.91`, `Liquidity sweep BUY WAITING 2636.37`, `Fibonacci 0.618 BUY VALID 2646.67`, each with S / L, TP1
  and TP2. The legend: `ZIGZAG last HIGH 2663.42 confirmed (5 bars ago) · forming down to 2636.40, NOT confirmed`
  and `SETUPS FVG SELL VALID ... · SWEEP BUY WAITING ... · FIB BUY VALID ... · 1 over · untested`.
- "Show" on the gap's line turned to "Hide" and its four lines stood on the chart; on another symbol nothing was
  shown (a first run kept the mark across symbols: found here, fixed, tested).
- SL 3 typed for XAUUSD: every stop of XAUUSD moved (2655.91 -> 2669.15 on the gap's line), `(its own)`; EURUSD
  stayed at 1.5 `(the default)`; back on XAUUSD the 3 was still there; "Default" took it away.
- "Ticket": 1 button enabled (the WAITING sweep), 5 disabled. The ticket read `XAUUSD BUY_LIMIT 2636.37 SL 2623.21
  TP 2645.15 vol 0.01`. The only request that was not a read: `POST /trading-terminal/order/preview`, the ticket's
  own preview, as for a ticket typed by hand. No order was sent (order sending is OFF on the stand-in as well).
- Order Blocks switched off: its line left the list (5 lines). 0 console errors on both sizes.
- **A rule this window had wrong and corrected before anything left the scratch folder:** the Plan's "MISSED"
  (TP1 reached with no retest) was first asked of the setups too; a level price has LEFT starts beyond TP1 more
  often than not, so three of four lines read MISSED. A setup now WAITS for its level; the Plan keeps its rule.
- NOT tried: his MetaTrader's bars, a real phone, an order from a ticket filled by a setup on a real broker.
- **Every rule here is UNTESTED (n = 0). VALID means the rule's condition is met, never that the trade wins.**

## BLOCK U26 — WRITES (filed 2026-12-30 23:28 UTC; for 5.315; NOT handed: 5.315 is a draft, there is no merge word, and no S0 of the same hour)

Linux box `vmi3221804`. It RESTARTS `app` and `sweeper`. Derived from U25: versions moved (it accepts a running
5.314 or 5.315; the pull must bring 5.315) and the page line reads five things of 5.315.

```bash
cd /srv/brotherbot && echo "== U26: update the box to 5.315 (RESTARTS app and sweeper; cryptohunter and stockhunter are not touched; the two switches of the Trading Terminal are not changed; no file for the Windows box changes) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.314" ] || [ "$v" = "5.315" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.315"' app/version.py && grep -qF 'pip install --no-cache-dir --require-hashes -r requirements.lock' Dockerfile && echo "requirements.lock: $(grep -c '==' requirements.lock) packages at one version each; the image installs these and no other" && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --" ; docker compose exec -T app python -c $'import urllib.request, urllib.error\nfrom sqlalchemy import func, inspect\nfrom app.database import SessionLocal, engine\nfrom app.models.tt import TTAccount, TTBridge, TTCommand\nfrom app.services.tt import core\nnames = sorted(t for t in inspect(engine).get_table_names() if t.startswith("tt_"))\nprint("  tables:", len(names), "of 9 |", " ".join(names))\ndb = SessionLocal()\ntry:\n    f = core.flags(db)\n    print("  switches: trading_terminal", "ON" if f["module"] else "OFF", "| trading_terminal_execution", "ON" if f["execution"] else "OFF", "| an update changes neither: each stands as it was last clicked")\n    print("  rows: execution services", db.query(func.count(TTBridge.id)).scalar(), "| accounts", db.query(func.count(TTAccount.id)).scalar(), "| commands", db.query(func.count(TTCommand.id)).scalar())\n    import os, app as A\n    d = os.path.join(os.path.dirname(A.__file__), "templates", "dash", "tt")\n    def has(name, text):\n        try:\n            return text in open(os.path.join(d, name), encoding="utf-8").read()\n        except Exception as e:\n            return type(e).__name__\n    print("  the page of 5.315 in this build: the Setups tab", has("_tt_tabs.js", "COLS.setups = ["), "| one rule for the four studies", has("_tt_indicators.js", "setups: function (b, n, k, s)"), "| the walk", has("_tt_indicators.js", "walk: function (b, from, m, p, miss)"), "| the forming leg of the ZigZag", has("_tt_indicators.js", "zigzagLive: function (b, zz)"), "| multiples per symbol", has("_tt_plan.js", "function planKSet(key, v)"))\n    from app.services.tt import watch\n    from app.models.tt import TTState\n    every = set()\n    for s in db.query(TTState).all():\n        every |= set(str(x) for x in (s.all_symbols or []))\n    near = sorted(x for x in every if x.upper().startswith(("DXY", "VIX", "USDX")))\n    print("  dated contracts: the broker lists", len(every), "names | of the dollar index and the VIX:", " ".join(near) if near else "none (or the service has not sent its list since its last login)", "| the Market Watch would name DXY ->", watch.broker_name("DXY", every), "| VIX ->", watch.broker_name("VIX", every))\n    sp = {}\n    for s in db.query(TTState).all():\n        sp.update(s.symbols or {})\n    fold = sorted(set(str(v.get("path") or "").rpartition(chr(92))[0] for v in sp.values() if isinstance(v, dict)) - {""})\n    print("  Market Watch groups: the service sent the rules of", len(sp), "symbols |", sum(1 for v in sp.values() if isinstance(v, dict) and v.get("path")), "of them with a folder of the broker | folders:", " ; ".join(fold) if fold else "none")\nfinally:\n    db.close()\nclass N(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\no = urllib.request.build_opener(N)\nout = []\nfor p in ("/trading-terminal", "/trading-terminal/accounts", "/trading-terminal/strategies", "/trading-terminal/state.json", "/trading-terminal/news.json"):\n    try:\n        c = o.open("http://127.0.0.1:8000" + p, timeout=15).status\n    except urllib.error.HTTPError as e:\n        c = e.code\n    except Exception as e:\n        c = type(e).__name__\n    out.append(p + " " + str(c))\nprint("  without a login (302 or 303 = sent to the login page; 404 = the route is not there):", " | ".join(out))\ndl = []\nfor n in ("tt-accept.py", "tt-bridge.py", "tt-bridge-core.py", "tt-fake-mt5.py", "tt-requirements.txt"):\n    try:\n        h = o.open("http://127.0.0.1:8000/downloads/" + n + ".sha256", timeout=15).read().decode().strip()\n    except Exception as e:\n        h = type(e).__name__\n    dl.append(n + " " + (h[:12] if len(h) == 64 else "NOT SERVED (" + h[:20] + ")"))\nprint("  files for the Windows box, each with its hash:", " | ".join(dl))\nimport fastapi, starlette\nfrom importlib import metadata\nlock, err = {}, ""\ntry:\n    for l in open("/srv/brotherbot/requirements.lock", encoding="utf-8"):\n        if "==" in l and l[:1].isalnum():\n            n, v = l.split()[0].split("==")\n            lock[n] = v\nexcept Exception as e:\n    err = type(e).__name__\nbad = []\nfor n, v in sorted(lock.items()):\n    try:\n        h = metadata.version(n)\n    except Exception:\n        h = "NOT INSTALLED"\n    if h != v:\n        bad.append(n + " " + h + " (lock " + v + ")")\nprint("  packages of this build against requirements.lock:", ("the lock could not be read: " + err) if not lock else str(len(lock) - len(bad)) + " of " + str(len(lock)) + " equal", "| differ: " + ", ".join(bad)[:260] if bad else "| none differs" if lock else "", "| running: fastapi", fastapi.__version__, "starlette", starlette.__version__)' < /dev/null 2>&1 | cut -c1-520 | tail -n 28 ; echo "Traceback lines since the restart: app $(docker compose logs --since 6m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 6m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== U26 done ==" ; }
```

Tried on the stand-in (fake docker and git, the real tree at 5.315, the real Python of the lock, a stand-in database):
- good path: `running app 5.314`, pull, two builds, `app 5.315  sweeper 5.315`, `the page of 5.315 in this build:
  the Setups tab True | one rule for the four studies True | the walk True | the forming leg of the ZigZag True |
  multiples per symbol True`, the contract line, the groups line, five pages 302, `tt-bridge-core.py 024bb9ae973f`,
  `40 of 40 equal`, `== U26 done ==`; app and sweeper started.
- already on 5.315: builds again and passes. Box on 5.313, wrong branch, pull brings nothing, pull fails, build
  fails, Dockerfile without the lock: nothing started. A Python that is not the lock's: `20 of 40 equal | differ:`.
- NOT tried: his box's docker, compose and Postgres. What it hides: lines cut at 520 characters; Tracebacks of the
  last 6 minutes only; the build's own lines are not in what he is asked to paste back.

### His question after 5.315 was reported as a draft (30 Dec 2026; filed 2026-12-30 23:50 UTC) — WORD FOR WORD

```
Should it better thiniking if we keep flaxible if algo on then can trade this or that or brain indicator is that possible mean show all indicator display what you did that is right but for algo on we do not have access which one we can trade or not. what you think sir
```

Read back:
- **He finds the display of 5.315 right, and asks for the next thing:** a way to choose WHICH setup (or the brain's
  indicator) Algo may trade when Algo is ON. It is his direction of 29 Dec again (a menu of strategies, each with
  its own Algo ON / OFF), now with the setups as the strategies. He asks what this window thinks.
- It is a QUESTION, not an order. Nothing was built on it. No merge word is in it: 5.315 stays a draft.
- What stands in the way, said to him: CLAUDE.md does not allow it yet (his word changes that); every setup is
  UNTESTED (n = 0); the one connected account is the v18 bot's DEMO account; R6 is NOT RUN; and the brain's council
  holds language models, which the law keeps out of the Terminal's gate for good.

### His merge word for 5.315 (30 Dec 2026, before 23:52 UTC; filed 2026-12-30 23:53 UTC) — WORD FOR WORD

```
Merge 5.315
```

Read back:
- **The merge word, for 5.315 and nothing else.** It came as the answer to "Shall I merge 5.315 first and then build
  the results counter, sir?"; it names the merge only, so the results counter is NOT taken as ordered.
- Done: pull request 243 made ready and merged at its tested head `95e549a` at 23:52:54 UTC by this window's clock,
  merge `4239e59`; the merged tree equals the tested tree (checked). The box's branch
  `claude/quirky-davinci-8wvfxd` now holds 5.315; **the box itself still runs 5.314.**
- Block U26 is NOT handed with this: his last S0 paste is of 22:18 UTC. He is given S0 first.

### His S0 paste for U26 (box clock 2026-12-30 23:56:14 UTC; filed 2026-12-30 23:57 UTC) — WORD FOR WORD

```
== S0: the live state a new window starts from (READ-ONLY) ==
box clock 2026-12-30 23:56:14 UTC
branch claude/quirky-davinci-8wvfxd  head 154154a
app 5.314  sweeper 5.314
-- 1 the containers --
app  Up 53 minutes (healthy)
cryptohunter  Up 12 hours
db  Up 12 hours (healthy)
redis  Up 12 hours
stockhunter  Up 12 hours
sweeper  Up 53 minutes
-- 2 the platform's watchers that are not GREEN --
shared_signal_ids · AMBER · 12-30 23:54 UTC · last 7 days: 6 sender id(s) named more than one signal, each kept as its own row (identity-v1: one signal = arm + id + symbol) · e.g. PB-SELL-20261228194500, PB-SELL-20261230143000, SS-SELL-2026122810
mt5_outside_witness · RED · 12-30 23:54 UTC · DIFFERENCES FOUND — MT5 52834417: DIFFERENCES FOUND — DIFFERENCES FOUND: 2 of 310 series differ · 310 series (308 MATCH, 2 DIFFERENCES, 0 NOT COMPARED), 264740 bars compared, 264738 identical, MISSING
watcher rows: 20   GREEN 18   newest run 12-30 23:54 UTC
-- 3 the newest three comparisons of MT5 against the platform --
received (UTC) | login | series | differ | compared | missing | extra | different | shifted | clock
12-30 02:21 | 52834417 | 310 | 2 | 264740 | 0 | 0 | 2 | 0 | AGREE
12-29 02:20 | 52834417 | 310 | 3 | 265088 | 0 | 0 | 10 | 0 | AGREE
12-28 02:22 | 52834417 | 310 | 2 | 265015 | 0 | 0 | 9 | 0 | AGREE
-- 4 the nightly backup and its off-server receipt --
last backup: file brotherbot-20261230-2222.dump  bytes 1411798537  ok True  finished 2026-12-30T22:39:22Z  reason
off-server receipt: file brotherbot-20261230-2222.dump  host VMI3230873  at 2026-12-30T23:20:13Z
  the receipt names the last backup: True   same sha256: True
-- 5 the last 24 hours --
Traceback lines: app 0  sweeper 0
disk: 107G free of 193G, 45% used
== S0 done ==
```

Read back:
- Branch `claude/quirky-davinci-8wvfxd`, head `154154a`, app 5.314, sweeper 5.314: the state U26 starts from. `app`
  and `sweeper` up 53 minutes (U25's restart); the other four up 12 hours (since the box came back on 30 Dec).
- **Tonight's backup is SEEN:** `brotherbot-20261230-2222.dump`, 1,411,798,537 bytes, ok True, finished 22:39:22 UTC;
  the off-server receipt at 23:20:13 UTC names the same file with the same sha256. U25's restart at 23:00 fell
  between the dump and the receipt and broke neither.
- Watchers 20, GREEN 18: the same two as before (`shared_signal_ids` AMBER, `mt5_outside_witness` RED, 2 of 310
  series). Neither is new and neither is made by 5.314. No newer comparison than 30 Dec 02:21 UTC.
- Traceback lines 0 and 0 in 24 hours. Disk 107G free of 193G.
- What the block hides: a watcher line is cut at 300 characters; the count of Tracebacks is of the containers' logs
  only.
- **U26 HANDED against this paste, at 2026-12-30 23:57 UTC** (the same hour). GitHub's `claude/quirky-davinci-8wvfxd` is at
  `4239e59` with `VERSION = "5.315"`; `154154a` is its ancestor (a fast-forward pull); between the two heads no file
  under `agents/`, `app/models`, `app/services`, `app/routers`, no `requirements.lock`, no `Dockerfile` changed.

### His U26 paste (filed 2026-12-31 00:05 UTC) — WORD FOR WORD. 5.315 IS ON THE BOX.

```
app 5.315  sweeper 5.315  head 4239e59
-- 1 the containers --
app  Up 4 minutes (healthy)
cryptohunter  Up 12 hours
db  Up 12 hours (healthy)
redis  Up 12 hours
stockhunter  Up 12 hours
sweeper  Up 4 minutes
-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --
  tables: 9 of 9 | tt_accounts tt_bars tt_bridges tt_commands tt_deals tt_events tt_hist_orders tt_state tt_strategies
  switches: trading_terminal ON | trading_terminal_execution ON | an update changes neither: each stands as it was last clicked
  rows: execution services 1 | accounts 1 | commands 6
  the page of 5.315 in this build: the Setups tab True | one rule for the four studies True | the walk True | the forming leg of the ZigZag True | multiples per symbol True
  dated contracts: the broker lists 7682 names | of the dollar index and the VIX: DXYZ.NYSE-24 DXY_H7 DXY_Z6 VIX_F7 | the Market Watch would name DXY -> DXY_H7 | VIX -> VIX_F7
  Market Watch groups: the service sent the rules of 31 symbols | 31 of them with a folder of the broker | folders: Bonds CFDs ; Commodities\Energies\Energies Spot ; Commodities\Metals ; Crypto ; Forex\Majors ; Forex\Minors ; Indices\Indices Futures ; Indices\Indices Spot\Major Spot Indices ; Stock CFD's\Nasdaq\24HR NAS
  without a login (302 or 303 = sent to the login page; 404 = the route is not there): /trading-terminal 302 | /trading-terminal/accounts 302 | /trading-terminal/strategies 302 | /trading-terminal/state.json 302 | /trading-terminal/news.json 302
  files for the Windows box, each with its hash: tt-accept.py 0a46610acb13 | tt-bridge.py 01aad078bee7 | tt-bridge-core.py 024bb9ae973f | tt-fake-mt5.py c4cf301ff761 | tt-requirements.txt 0c33071a62c6
  packages of this build against requirements.lock: 40 of 40 equal | none differs | running: fastapi 0.170.7 starlette 1.11.2
Traceback lines since the restart: app 0  sweeper 0
disk: 107G free of 193G, 45% used
== U26 done ==
```

Read back:
- **`app 5.315  sweeper 5.315  head 4239e59`**: the box runs 5.315. The page line reads five `True`.
- The paste starts at that line: the block's first lines (its own clock, `running app ...`, the pull, the two
  builds) are NOT in it. So WHEN it ran is not read from the box: after his S0 of 23:56 UTC on 30 Dec and before
  this was filed. `app` and `sweeper` up 4 minutes, the other four untouched (up 12 hours).
- Both switches ON as he left them. One service, one account. **Commands 6; U25's paste said 5.** One more order
  was stored by the page between the two pastes; which one and how it ended: NOT examined, NOT SEEN.
- The five files for the Windows box keep their hashes (`tt-bridge-core.py 024bb9ae973f`). 40 of 40 packages equal
  the lock. Traceback lines 0 and 0 since the restart. Disk 107G free.
- What the block hides: the folders line is cut at 520 characters; Tracebacks of the last 6 minutes only.
- NOT SEEN: the page of 5.315 in his browser, on his MetaTrader's bars.

### His picture of the page of 5.315 (sent with no words; the page's own clock reads UTC 00:11:13 on 31 Dec 2026; filed 2026-12-31 00:12 UTC)

A screenshot, not text: it is read back here in words and is not kept in the repository. What it shows:
- **The page of 5.315 on his broker's bars: SEEN.** `IC Markets EU 52901228`, DEMO, LIVE; XAGUSD M5; bars as of
  18 s; server 02:11:12, UTC 00:11:13, his computer 01:11:13.
- The legend: `ZIGZAG last LOW 40.348 confirmed (3 bars ago) · forming up to 40.441, NOT confirmed`;
  `SETUPS FVG SELL VALID 40.404 · OB SELL VALID 40.402 · SWEEP BUY VALID 40.401 · FIB SELL TP1 40.428 · untested`;
  `PLAN SELL IN PLAY · entry 40.401 · SL 40.476 · TP1 40.351 · TP2 40.311 · untested`. The tab reads `Setups 6`;
  the Positions tab is the one open, so the tab's rows are NOT in the picture.
- **The setups disagree with each other** (three SELL lines and one BUY line VALID near 40.40 at once). The page
  shows each rule as it is; none is tested; which one is worth anything is what a count of results would say.
- The ZigZag's ticks on its points and the dashed forming leg with its question mark are drawn. Fibonacci levels,
  the Plan's lines, S/R boxes and FVG boxes are drawn. The Market Watch stands under his broker's folders
  (`Commodities › Metals (2)`, `Forex › Majors (6)`, `Indices › Indices Spot › Major Spot Indices (4)`,
  `Crypto (8)`, `Stock CFD's › Nasdaq › 24HR NAS (3)`, `Indices › Indices Futures (2)`); `DE40` reads stale 2 h.
- One position: XAGUSD ticket 2204090369, BUY 0.01 at 40.474, S/L 38.000, **T/P 40.570** (his paste of 30 Dec said
  43.000: the target was changed since, which fits the sixth command of U26's paste; by whom and how: NOT SEEN),
  current 40.435, profit -0.39.
- **The button reads ALGO ON.** When it was switched on: NOT SEEN. No strategy is connected to the gate, so it
  sends nothing today (`tests/test_tt_terminal_5306.py`).
- The New Order ticket is open on XAGUSD (the chart's symbol), BUY at market, 0.01, no stop typed, with the two
  new boxes "price | or distance". In red: "The server refused the preview. An order needs a stop loss (your
  setting). Without one its risk cannot be measured." That is the server's own rule (`risk.py`, NO_SL) on a ticket
  with no stop; nothing was sent. The words read like a fault on a ticket nobody has finished typing: said to him.
- The account's line: closed 57, win rate 43.9 % (25 of 57), profit factor 0.43, "n = 57: enough to look at, not
  to judge". It is the v18 bot's DEMO account; these are that account's trades, not the Terminal's setups.
- NOT in the picture: the Setups tab's rows, "Show", "Ticket", the symbol's own multiples; a phone.

## HIS MESSAGE OF 31 DEC 2026 (after the picture): NO COUNTER; ONE INDICATOR NAMED SIGNALMESH (filed 2026-12-31 00:45 UTC)

Word for word: "No need build counter if possible you can build smc indicator because we have this counter indicator
for main app report so if you really intelegent then you should read all apps and main terminal indicator performance
then make new one indicator with only signalmash name indicator sir"

Read back:
- **No counter.** The one offered ("Shall I build the results counter for the setups (no orders), sir?") is NOT built.
  His reason: the main app already reports results.
- **An order to build, by name:** ONE new indicator, called SignalMesh, made after reading how the indicators and
  signals of all the apps and of the main Terminal have performed. It falls under "a build he orders by name".
- Nothing in it asks for Algo, an order, the box or a merge. Built as 5.316, a DRAFT on pull request 244.

### What was read, and what it says (the long form is section 1 of the 5.316 entry in `docs/CHANGELOG.md`)
Two searches over the four repositories and the main Terminal's deployed branch, then the main sources re-read by
this window: `docs/PERFORMANCE_READING_2026-12-06.md` (§1, §3, §12), `research/crypto_p1/reports/p1c_summary.md`,
`brother_sniper_v7/docs/OPEN_ITEMS.md` (6 Dec K1; 22 Nov eight-step study), `brother-brain-v2/docs/OPEN_ITEMS.md`
(the backtest is not the trade), audit 2026-11 phase 5, and the sensor's own PULLBACK code in `pine/`.
- Nothing is proven: no trade source is above its own break-even on a judgeable sample.
- The SMC parts he named (order block, sweep, break-and-retest) were tested once, on crypto, and every one was
  NOT ROBUST after cost; a Fair Value Gap retest was never tested; the main Terminal's order-block plans have no
  counted result. An "SMC indicator" made of them would dress up what the record found negative.
- The one signal whose direction was right more often than not is the PULLBACK with the trend (64.7 %, n 102; 66.7 %,
  n 132), and its measured fault is the LATE ENTRY (a market order after the bar).
- Against it, and written down: its old backtest tested another trade and was never re-run; on crypto the same
  family was NOT ROBUST; and nobody has measured a limit at the printed entry.
- **Therefore:** the indicator is the pullback rule with the entry named in advance as a limit. It is UNTESTED.

### 5.316 on the stand-in (a MADE-UP broker; recorded 2026-12-31 00:36 UTC)
- Desktop 1440 x 860 and an iPhone 13 profile. Before it is switched on: no SIGNALMESH line. The menu row: one tick
  box, 0 number inputs.
- XAUUSD: M5 `shown on M15, M30 and H1` · M15 `BUY WAITING · entry 2637.65 · SL 2623.02 · TP1 2646.52 · TP2 2653.61 ·
  needs 62 % wins · now H1 UP · swings UP · Asia · untested` · M30 `SELL VALID … needs 48 % wins` · H1 `SELL VALID …`
  · H4 `shown on M15, M30 and H1`. EURUSD M15 `SELL WAITING … Asia`; XAGUSD M15 `BUY TP1 …`.
- The chip opened the Setups tab (`Setups 3`); its first line: `SignalMesh (trend pullback) ¦ BUY ▲ ¦ WAITING ¦
  2637.65 ¦ 2623.02 ¦ 2646.52 ¦ 2653.61 ¦ 7.49 above ¦ 12-31 02:15:00 ¦ now H1 UP, swings UP; armed in Asia; needs
  62 % wins at TP1`. "Ticket" filled `XAUUSD BUY_LIMIT 2637.65 SL 2623.02 TP 2646.52 vol 0.01`; the only request that
  was not a GET: `POST /trading-terminal/order/preview`. Console errors: 0, both profiles.
- **Two faults found here and corrected before the commit:** (1) the first run showed `BUY TP1 … Formed 12-28 01:00`:
  a plan three days old still held the place, so no new plan could show; now the next one may arm from the bar after
  TP1. (2) the first draft converted every bar with one number of "now"; the server now gives the clock per season
  and each bar is looked up.
- NOT tried: his broker's bars, a real phone, a real order from its ticket.

## BLOCK U27 — WRITES (filed 2026-12-31 00:45 UTC; for 5.316; NOT handed: 5.316 is a draft, there is no merge word, and no S0 of the same hour)

Linux box `vmi3221804`. It RESTARTS `app` and `sweeper`. Derived from U26: versions moved (it accepts a running
5.315 or 5.316; the pull must bring 5.316), the page line reads five things of 5.316, and one line is new: the
broker-clock rows the page is given, and for how many accounts the clock is known (on his box it must read `1 of 1`,
or the indicator will say NOT KNOWN there).

```bash
cd /srv/brotherbot && echo "== U27: update the box to 5.316 (RESTARTS app and sweeper; cryptohunter and stockhunter are not touched; the two switches of the Trading Terminal are not changed; no file for the Windows box changes) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.315" ] || [ "$v" = "5.316" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.316"' app/version.py && grep -qF 'pip install --no-cache-dir --require-hashes -r requirements.lock' Dockerfile && echo "requirements.lock: $(grep -c '==' requirements.lock) packages at one version each; the image installs these and no other" && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --" ; docker compose exec -T app python -c $'import urllib.request, urllib.error\nfrom sqlalchemy import func, inspect\nfrom app.database import SessionLocal, engine\nfrom app.models.tt import TTAccount, TTBridge, TTCommand\nfrom app.services.tt import core\nnames = sorted(t for t in inspect(engine).get_table_names() if t.startswith("tt_"))\nprint("  tables:", len(names), "of 9 |", " ".join(names))\ndb = SessionLocal()\ntry:\n    f = core.flags(db)\n    print("  switches: trading_terminal", "ON" if f["module"] else "OFF", "| trading_terminal_execution", "ON" if f["execution"] else "OFF", "| an update changes neither: each stands as it was last clicked")\n    print("  rows: execution services", db.query(func.count(TTBridge.id)).scalar(), "| accounts", db.query(func.count(TTAccount.id)).scalar(), "| commands", db.query(func.count(TTCommand.id)).scalar())\n    import os, app as A\n    d = os.path.join(os.path.dirname(A.__file__), "templates", "dash", "tt")\n    def has(name, text):\n        try:\n            return text in open(os.path.join(d, name), encoding="utf-8").read()\n        except Exception as e:\n            return type(e).__name__\n    print("  the page of 5.316 in this build: the SignalMesh rule", has("_tt_indicators.js", "signalmesh: function (b, tfSec, off)"), "| its legend", has("_tt_plan.js", "function smLegend()"), "| its lines", has("_tt_plan.js", "function smLines(put)"), "| its line in the Setups tab", has("_tt_plan.js", "SignalMesh (trend pullback)"), "| OFF until switched on", has("_tt_chart.js", "sm: {on: false}"))\n    from datetime import datetime, timezone\n    from app.services.tt import news\n    accs = db.query(TTAccount).all()\n    print("  the broker clock: rows the page is given for the last 45 days", news.clock_offsets(datetime.now(timezone.utc)), "| accounts whose clock is known:", sum(1 for a in accs if news.clock_known(a)), "of", len(accs))\n    from app.services.tt import watch\n    from app.models.tt import TTState\n    every = set()\n    for s in db.query(TTState).all():\n        every |= set(str(x) for x in (s.all_symbols or []))\n    near = sorted(x for x in every if x.upper().startswith(("DXY", "VIX", "USDX")))\n    print("  dated contracts: the broker lists", len(every), "names | of the dollar index and the VIX:", " ".join(near) if near else "none (or the service has not sent its list since its last login)", "| the Market Watch would name DXY ->", watch.broker_name("DXY", every), "| VIX ->", watch.broker_name("VIX", every))\n    sp = {}\n    for s in db.query(TTState).all():\n        sp.update(s.symbols or {})\n    fold = sorted(set(str(v.get("path") or "").rpartition(chr(92))[0] for v in sp.values() if isinstance(v, dict)) - {""})\n    print("  Market Watch groups: the service sent the rules of", len(sp), "symbols |", sum(1 for v in sp.values() if isinstance(v, dict) and v.get("path")), "of them with a folder of the broker | folders:", " ; ".join(fold) if fold else "none")\nfinally:\n    db.close()\nclass N(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\no = urllib.request.build_opener(N)\nout = []\nfor p in ("/trading-terminal", "/trading-terminal/accounts", "/trading-terminal/strategies", "/trading-terminal/state.json", "/trading-terminal/news.json"):\n    try:\n        c = o.open("http://127.0.0.1:8000" + p, timeout=15).status\n    except urllib.error.HTTPError as e:\n        c = e.code\n    except Exception as e:\n        c = type(e).__name__\n    out.append(p + " " + str(c))\nprint("  without a login (302 or 303 = sent to the login page; 404 = the route is not there):", " | ".join(out))\ndl = []\nfor n in ("tt-accept.py", "tt-bridge.py", "tt-bridge-core.py", "tt-fake-mt5.py", "tt-requirements.txt"):\n    try:\n        h = o.open("http://127.0.0.1:8000/downloads/" + n + ".sha256", timeout=15).read().decode().strip()\n    except Exception as e:\n        h = type(e).__name__\n    dl.append(n + " " + (h[:12] if len(h) == 64 else "NOT SERVED (" + h[:20] + ")"))\nprint("  files for the Windows box, each with its hash:", " | ".join(dl))\nimport fastapi, starlette\nfrom importlib import metadata\nlock, err = {}, ""\ntry:\n    for l in open("/srv/brotherbot/requirements.lock", encoding="utf-8"):\n        if "==" in l and l[:1].isalnum():\n            n, v = l.split()[0].split("==")\n            lock[n] = v\nexcept Exception as e:\n    err = type(e).__name__\nbad = []\nfor n, v in sorted(lock.items()):\n    try:\n        h = metadata.version(n)\n    except Exception:\n        h = "NOT INSTALLED"\n    if h != v:\n        bad.append(n + " " + h + " (lock " + v + ")")\nprint("  packages of this build against requirements.lock:", ("the lock could not be read: " + err) if not lock else str(len(lock) - len(bad)) + " of " + str(len(lock)) + " equal", "| differ: " + ", ".join(bad)[:260] if bad else "| none differs" if lock else "", "| running: fastapi", fastapi.__version__, "starlette", starlette.__version__)' < /dev/null 2>&1 | cut -c1-520 | tail -n 28 ; echo "Traceback lines since the restart: app $(docker compose logs --since 6m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 6m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== U27 done ==" ; }
```

Tried on the stand-in (fake docker and git, the real tree at 5.316, the real Python of the lock, a stand-in database):
- good path: `running app 5.315`, pull, two builds, `app 5.316  sweeper 5.316`, `the page of 5.316 in this build:
  the SignalMesh rule True | its legend True | its lines True | its line in the Setups tab True | OFF until switched
  on True`, `the broker clock: rows the page is given for the last 45 days [[None, 7200]] | accounts whose clock is
  known: 0 of 1` (the stand-in's account is not his broker's), five pages 302, `tt-bridge-core.py 024bb9ae973f`,
  `40 of 40 equal`, `== U27 done ==`, app and sweeper started.
- already on 5.316: rebuilds and restarts, same lines. A box on 5.314, the wrong branch, a pull that brings nothing,
  a pull that fails, a build that fails, a Dockerfile without the lock: nothing started (exit not 0, no `done` line).
- a Python that is not the lock's: `20 of 40 equal | differ:` and the names.

## HIS WORD "Merge 5.316" AND THE MERGE (filed 2026-12-31 06:58 UTC)

Word for word: "Merge 5.316"

- Before: pull request 244 open, draft, head `d132047` (the tested commit), base `claude/quirky-davinci-8wvfxd` at
  `4239e59`, an ancestor of the head. The test that had skipped itself by the hour (`tests/test_honest_words.py`)
  was run on the same tree at 06:56 UTC: 6 passed.
- Merged 2026-12-31 06:56:46 UTC, merge commit `47c0ec4`. The merged tree equals the tested tree: True.
- **5.316 is NOT on the box.** Block U27 is not handed: it waits for an S0 paste of the same hour (LIVE BEFORE
  COMMAND). The S0 block was given to him with this answer.

## HIS S0 PASTE OF 31 DEC 2026, 09:18 UTC, AND U27 HANDED (filed 2026-12-31 09:20 UTC)

Word for word:

```
== S0: the live state a new window starts from (READ-ONLY) ==
box clock 2026-12-31 09:18:02 UTC
branch claude/quirky-davinci-8wvfxd  head 4239e59
app 5.315  sweeper 5.315
-- 1 the containers --
app  Up 9 hours (healthy)
cryptohunter  Up 21 hours
db  Up 21 hours (healthy)
redis  Up 21 hours
stockhunter  Up 21 hours
sweeper  Up 9 hours
-- 2 the platform's watchers that are not GREEN --
shared_signal_ids · AMBER · 12-31 09:16 UTC · last 7 days: 6 sender id(s) named more than one signal, each kept as its own row (identity-v1: one signal = arm + id + symbol) · e.g. PB-SELL-20261228194500, PB-SELL-20261230143000, SS-SELL-2026122810
candle_freshness · RED · 12-31 09:16 UTC · no 15m candles: GER40 5h · retired: US10Y (retired 2026-08-27 20:58 UTC)
mt5_outside_witness · RED · 12-31 09:16 UTC · DIFFERENCES FOUND — MT5 52834417: DIFFERENCES FOUND — DIFFERENCES FOUND: 3 of 310 series differ · 310 series (307 MATCH, 3 DIFFERENCES, 0 NOT COMPARED), 264456 bars compared, 264453 identical, MISSING
watcher rows: 20   GREEN 17   newest run 12-31 09:16 UTC
-- 3 the newest three comparisons of MT5 against the platform --
received (UTC) | login | series | differ | compared | missing | extra | different | shifted | clock
12-31 02:21 | 52834417 | 310 | 3 | 264456 | 0 | 0 | 3 | 0 | AGREE
12-30 02:21 | 52834417 | 310 | 2 | 264740 | 0 | 0 | 2 | 0 | AGREE
12-29 02:20 | 52834417 | 310 | 3 | 265088 | 0 | 0 | 10 | 0 | AGREE
-- 4 the nightly backup and its off-server receipt --
last backup: file brotherbot-20261230-2222.dump  bytes 1411798537  ok True  finished 2026-12-30T22:39:22Z  reason
off-server receipt: file brotherbot-20261230-2222.dump  host VMI3230873  at 2026-12-30T23:20:13Z
  the receipt names the last backup: True   same sha256: True
-- 5 the last 24 hours --
Traceback lines: app 0  sweeper 0
disk: 106G free of 193G, 46% used
== S0 done ==
```

Read back:
- The box is where U27 expects it: branch `claude/quirky-davinci-8wvfxd`, head `4239e59`, app 5.315, sweeper 5.315.
  The production branch is at `47c0ec4` (5.316), a fast-forward of the box's head; between the two, no file under
  `agents/`, no Dockerfile, no lock and no compose file changes.
- Backup: last night's (`brotherbot-20261230-2222.dump`, ok, off-server receipt with the same sha256). Tonight's is
  not due before 22:22 UTC. 5.316 has no migration.
- Watchers 20, GREEN 17. **NEW since the S0 of 30 Dec 23:56: `candle_freshness` RED, "no 15m candles: GER40 5h".**
  Why: NOT KNOWN from this paste. 31 Dec is a day the German exchange may be closed; that is a guess, not a
  reading. `mt5_outside_witness` RED, 3 of 310 series differ (2 the night before; 3 bars different, 0 missing, the
  clock AGREES); which series: NOT SEEN. `shared_signal_ids` AMBER as before. None of the three is touched by 5.316.
- Traceback 0 / 0 in 24 hours; disk 106G free.
- **U27 handed** with this answer (09:20 UTC, the same hour as the paste), word for word as filed above.

## HIS U27 PASTE OF 31 DEC 2026 (filed 2026-12-31 10:00 UTC): 5.316 IS ON THE BOX

Word for word (the block's first lines, with its own clock, were not in the paste):

```
app 5.316  sweeper 5.316  head 47c0ec4
-- 1 the containers --
app  Up 4 minutes (healthy)
cryptohunter  Up 21 hours
db  Up 21 hours (healthy)
redis  Up 21 hours
stockhunter  Up 21 hours
sweeper  Up 4 minutes
-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --
  tables: 9 of 9 | tt_accounts tt_bars tt_bridges tt_commands tt_deals tt_events tt_hist_orders tt_state tt_strategies
  switches: trading_terminal ON | trading_terminal_execution ON | an update changes neither: each stands as it was last clicked
  rows: execution services 1 | accounts 1 | commands 6
  the page of 5.316 in this build: the SignalMesh rule True | its legend True | its lines True | its line in the Setups tab True | OFF until switched on True
  the broker clock: rows the page is given for the last 45 days [[None, 7200]] | accounts whose clock is known: 1 of 1
  dated contracts: the broker lists 7682 names | of the dollar index and the VIX: DXYZ.NYSE-24 DXY_H7 DXY_Z6 VIX_F7 | the Market Watch would name DXY -> DXY_H7 | VIX -> VIX_F7
  Market Watch groups: the service sent the rules of 31 symbols | 31 of them with a folder of the broker | folders: Bonds CFDs ; Commodities\Energies\Energies Spot ; Commodities\Metals ; Crypto ; Forex\Majors ; Forex\Minors ; Indices\Indices Futures ; Indices\Indices Spot\Major Spot Indices ; Stock CFD's\Nasdaq\24HR NAS
  without a login (302 or 303 = sent to the login page; 404 = the route is not there): /trading-terminal 302 | /trading-terminal/accounts 302 | /trading-terminal/strategies 302 | /trading-terminal/state.json 302 | /trading-terminal/news.json 302
  files for the Windows box, each with its hash: tt-accept.py 0a46610acb13 | tt-bridge.py 01aad078bee7 | tt-bridge-core.py 024bb9ae973f | tt-fake-mt5.py c4cf301ff761 | tt-requirements.txt 0c33071a62c6
  packages of this build against requirements.lock: 40 of 40 equal | none differs | running: fastapi 0.170.7 starlette 1.11.2
Traceback lines since the restart: app 0  sweeper 0
disk: 106G free of 193G, 46% used
== U27 done == so all done now handsoff is it sir
```

Read back:
- **5.316 runs:** app 5.316, sweeper 5.316, head `47c0ec4`; both restarted ("Up 4 minutes"), the other four
  containers untouched ("Up 21 hours"). When the block ran: NOT SEEN (between 09:20 and 09:58 UTC).
- Five `True` on the page line. **The broker's clock is known for his account (1 of 1)**, one row `[None, 7200]`:
  no season change in the last 45 days, the broker is two hours ahead of UTC now. The indicator can give plans there.
- Both switches ON, unchanged. Commands 6, unchanged since U26. The five hashes unchanged. 40 of 40. Traceback 0 / 0.
- **NOT SEEN: the indicator on his broker's bars.** It is OFF until he ticks it in the Indicators menu.
- His words after the paste: "so all done now handsoff is it sir". Read as: is everything done, and is it time for
  the handoff. Answered yes; section 0 of `docs/HANDOFF_2026-12-30_WINDOW.md` written the same hour.

## HIS WORD OF 31 DEC 2026, AFTER U27: "Merge and write for new window. thanks make good" (filed 2026-12-31 10:15 UTC)

Word for word: "Merge and write for new window. thanks make good"

Read back:
- **Merge:** the answer to "Shall I merge the records (pull request 245, documents only), sir?". Pull request 245
  is merged on this word once the full suite has passed on its last commit. No code is in it.
- **Write for new window:** `docs/START_HERE.md` sections 4 (state) and 5 (open) rewritten to 31 Dec: they had stood
  at 24 Dec (5.296, "nothing in this repo sends an order", "nothing is pinned", an off-server copy "NOT
  CONFIGURED"), each of which a later paste had overtaken. Every line there names its paste. Section 0 of
  `docs/HANDOFF_2026-12-30_WINDOW.md` is the closing state of this window.
- **Make good:** nothing else is changed. No block is owed to him. The first message for a new window is section 7
  of `docs/START_HERE.md`, given to him again with the answer.


## HIS WORD OF 31 DEC 2026 TO A NEW WINDOW: "our chart is not smoothly run. sleep, jump" (filed 2026-12-31 20:29 UTC)

Word for word (after the closing note of the window before, which he pasted first, and with four pictures of another
terminal's side panel: its tabs Symbol, DoM, News, Calendar; a new-order form with Market / Limit / Stop / Stop-limit,
large Sell and Buy prices, spread, high, low, quantity, stop loss and take profit; a depth of market; a calendar with
impact bars and Actual / Consensus / Previous):

"And our chart is not smoothly run. sleep, jump so can you update solve and update Fable style best terminal."

Read back:
- **"not smoothly run. sleep, jump":** the chart of `/trading-terminal` stands still and then goes to the price in
  one step. Measured on a stand before anything was changed (5.316; the numbers and the cause are section 1 of the
  5.317 entry in `docs/CHANGELOG.md`): the forming candle changed once in 2.0 s, once in 4.0 s when a reading fell
  between two of the service's messages; the page itself was idle. His own chart was not measured: NOT SEEN.
- **"update solve":** read as a build ordered by name. Built as 5.317, a DRAFT. After, on the same stand with the
  real service code 1.1.0 on the made-up broker: once in 0.25 s (longest 0.74 s in 60 s), no whole-series redraw.
  With the service as it runs on his box today (1.0.1): about once in 1.25 s.
- **"Fable style best terminal" with the pictures:** read as: make the Terminal look and work like the pictures.
  Built of it: a side panel with prices, depth of market and calendar. NOT built: a News list of its own (**corrected 21:10 UTC: this
  line said "the platform has no source of headlines"; that was FALSE, the platform has `/news`; see the entry below**),
  a new-order form inside the panel (the ticket stays the one place
  an order is made; the panel's Sell and Buy open it). The reading is his to correct.
- **No block was handed with the answer but S0** (read-only). U28 and W-TT23 are filed below, NOT handed: 5.317 is a
  draft, there is no merge word, and no paste of the same hour.
- This window subscribed to nothing and scheduled nothing.

## HIS WORD OF 31 DEC 2026, AFTER THE DRAFT: "just link show here is good idea sir?" (filed 2026-12-31 21:10 UTC)

Word for word: "From signalmash bring this ASSET RADAR , Outlook, ◨ Decision
⬓ Toolbox and Decision
✦ Ask AI just link show here is good idea sir? So no need to make double anything is it? Please do not make error and false sir. if you found any problem then solve please."

Read back:
- **Where the five are (read in the code, not on a box):** all five are on the top bar of the main Terminal
  (`DESKTOPINTERFACE`, branch of 2.42.0: the Asset Radar row, the buttons "Outlook", "◨ Decision", "⬓ Toolbox",
  and the tab "✦ Ask AI"). Asset Radar and Market Outlook are also pages of this platform (`/early-move`,
  `/market-outlook`). Decision, Toolbox and Ask AI exist in the main Terminal only.
- **"just link ... no need to make double":** yes. Built into the draft 5.317: a tab "SignalMesh" in the side
  panel with six links (Asset Radar, Market Outlook, News, Decision, Toolbox, Ask AI), each in a new tab. Nothing
  is read or computed twice.
- **The limit, said to him:** the main Terminal reads nothing from a link, so the three links to it open it as he
  left it; they cannot open it on the Trading Terminal's symbol or on one part. That needs a change in the main
  Terminal's repository (another window; NOT done).
- **"if you found any problem then solve":** one found, this window's own. It had written "the platform has no
  source of headlines". FALSE: `app/services/geo_news.py` and the page `/news` exist since 5.58 (the test run's own
  log showed the two publishers' addresses being asked). Corrected in the CHANGELOG, in the pull request and in the
  line above; News is now a link in the same tab. No other fault was found in the draft by this reading.
- No block was handed. Nothing is merged.

## BLOCK U28 — WRITES (filed 2026-12-31 20:29 UTC; for 5.317; NOT handed: 5.317 is a draft, there is no merge word, and no S0 of the same hour)

Linux box `vmi3221804`. It RESTARTS `app` and `sweeper`. Derived from U27: versions moved (it accepts a running
5.316 or 5.317; the pull must bring 5.317); the tables line reads `10 of 10` (new: `tt_live`, made at the start by
`create_all`); the page line reads five things of 5.317; one line is new (the pace of the chart's small messages and
the rows of `tt_live`); `/trading-terminal/live.json` is asked without a login beside the other five. **The hash of
`tt-bridge-core.py` must read `c37851c3f8f9`**: W-TT23 fetches the file by that hash, and is not handed before a
paste of this block shows it.

```bash
cd /srv/brotherbot && echo "== U28: update the box to 5.317 (RESTARTS app and sweeper; cryptohunter and stockhunter are not touched; the two switches of the Trading Terminal are not changed; ONE new table, tt_live, is made at the start and no row of another table is touched; ONE file for the Windows box changes, tt-bridge-core.py: this block only SERVES it, the Windows box takes it later with W-TT23 on his word) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.316" ] || [ "$v" = "5.317" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.317"' app/version.py && grep -qF 'pip install --no-cache-dir --require-hashes -r requirements.lock' Dockerfile && echo "requirements.lock: $(grep -c '==' requirements.lock) packages at one version each; the image installs these and no other" && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --" ; docker compose exec -T app python -c $'import urllib.request, urllib.error\nfrom sqlalchemy import func, inspect\nfrom app.database import SessionLocal, engine\nfrom app.models.tt import TTAccount, TTBridge, TTCommand\nfrom app.services.tt import core\nnames = sorted(t for t in inspect(engine).get_table_names() if t.startswith("tt_"))\nprint("  tables:", len(names), "of 10 |", " ".join(names))\ndb = SessionLocal()\ntry:\n    f = core.flags(db)\n    print("  switches: trading_terminal", "ON" if f["module"] else "OFF", "| trading_terminal_execution", "ON" if f["execution"] else "OFF", "| an update changes neither: each stands as it was last clicked")\n    print("  rows: execution services", db.query(func.count(TTBridge.id)).scalar(), "| accounts", db.query(func.count(TTAccount.id)).scalar(), "| commands", db.query(func.count(TTCommand.id)).scalar())\n    import os, app as A\n    d = os.path.join(os.path.dirname(A.__file__), "templates", "dash", "tt")\n    def has(name, text):\n        try:\n            return text in open(os.path.join(d, name), encoding="utf-8").read()\n        except Exception as e:\n            return type(e).__name__\n    print("  the page of 5.317 in this build: the live end of the chart", has("_tt_chart.js", "function liveApply(d)"), "| bars laid over by time", has("_tt_chart.js", "function barAt(b, t)"), "| the side panel", has("_tt_side.js", "function sideInit()"), "| on the page", has("terminal.html", "_tt_side.js"), "| the SignalMesh rule still there", has("_tt_indicators.js", "signalmesh: function (b, tfSec, off)"))\n    from app.services.tt import live\n    from app.models.tt import TTLive\n    print("  the chart\'s small messages: the pace the service is told", live.TICK_S, "s | a small message counts as live for", live.LIVE_FRESH_S, "s | rows in tt_live:", db.query(func.count(TTLive.account_id)).scalar(), "(a row is written only while a browser has a chart open AND the Windows service is 1.1.0; until then the chart moves about once a second, by the state message)")\n    from datetime import datetime, timezone\n    from app.services.tt import news\n    accs = db.query(TTAccount).all()\n    print("  the broker clock: rows the page is given for the last 45 days", news.clock_offsets(datetime.now(timezone.utc)), "| accounts whose clock is known:", sum(1 for a in accs if news.clock_known(a)), "of", len(accs))\n    from app.services.tt import watch\n    from app.models.tt import TTState\n    every = set()\n    for s in db.query(TTState).all():\n        every |= set(str(x) for x in (s.all_symbols or []))\n    near = sorted(x for x in every if x.upper().startswith(("DXY", "VIX", "USDX")))\n    print("  dated contracts: the broker lists", len(every), "names | of the dollar index and the VIX:", " ".join(near) if near else "none (or the service has not sent its list since its last login)", "| the Market Watch would name DXY ->", watch.broker_name("DXY", every), "| VIX ->", watch.broker_name("VIX", every))\n    sp = {}\n    for s in db.query(TTState).all():\n        sp.update(s.symbols or {})\n    fold = sorted(set(str(v.get("path") or "").rpartition(chr(92))[0] for v in sp.values() if isinstance(v, dict)) - {""})\n    print("  Market Watch groups: the service sent the rules of", len(sp), "symbols |", sum(1 for v in sp.values() if isinstance(v, dict) and v.get("path")), "of them with a folder of the broker | folders:", " ; ".join(fold) if fold else "none")\nfinally:\n    db.close()\nclass N(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\no = urllib.request.build_opener(N)\nout = []\nfor p in ("/trading-terminal", "/trading-terminal/accounts", "/trading-terminal/strategies", "/trading-terminal/state.json", "/trading-terminal/news.json", "/trading-terminal/live.json"):\n    try:\n        c = o.open("http://127.0.0.1:8000" + p, timeout=15).status\n    except urllib.error.HTTPError as e:\n        c = e.code\n    except Exception as e:\n        c = type(e).__name__\n    out.append(p + " " + str(c))\nprint("  without a login (302 or 303 = sent to the login page; 404 = the route is not there):", " | ".join(out))\ndl = []\nfor n in ("tt-accept.py", "tt-bridge.py", "tt-bridge-core.py", "tt-fake-mt5.py", "tt-requirements.txt"):\n    try:\n        h = o.open("http://127.0.0.1:8000/downloads/" + n + ".sha256", timeout=15).read().decode().strip()\n    except Exception as e:\n        h = type(e).__name__\n    dl.append(n + " " + (h[:12] if len(h) == 64 else "NOT SERVED (" + h[:20] + ")"))\nprint("  files for the Windows box, each with its hash:", " | ".join(dl))\nimport fastapi, starlette\nfrom importlib import metadata\nlock, err = {}, ""\ntry:\n    for l in open("/srv/brotherbot/requirements.lock", encoding="utf-8"):\n        if "==" in l and l[:1].isalnum():\n            n, v = l.split()[0].split("==")\n            lock[n] = v\nexcept Exception as e:\n    err = type(e).__name__\nbad = []\nfor n, v in sorted(lock.items()):\n    try:\n        h = metadata.version(n)\n    except Exception:\n        h = "NOT INSTALLED"\n    if h != v:\n        bad.append(n + " " + h + " (lock " + v + ")")\nprint("  packages of this build against requirements.lock:", ("the lock could not be read: " + err) if not lock else str(len(lock) - len(bad)) + " of " + str(len(lock)) + " equal", "| differ: " + ", ".join(bad)[:260] if bad else "| none differs" if lock else "", "| running: fastapi", fastapi.__version__, "starlette", starlette.__version__)' < /dev/null 2>&1 | cut -c1-520 | tail -n 30 ; echo "Traceback lines since the restart: app $(docker compose logs --since 6m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 6m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== U28 done ==" ; }
```

Tried on the stand-in (made-up docker and git on the PATH, the real tree at 5.317 behind `/srv/brotherbot`, the real
Python of the lock, a stand-in database with one account fed by the real service code on the made-up broker):
- good path: `running app 5.316`, pull, two builds, `app 5.317  sweeper 5.317`, `tables: 10 of 10 | ... tt_live ...`,
  `the page of 5.317 in this build: the live end of the chart True | bars laid over by time True | the side panel
  True | on the page True | the SignalMesh rule still there True`, `the pace the service is told 0.25 s | ... rows
  in tt_live: 0`, six pages 302, `tt-bridge-core.py c37851c3f8f9`, `40 of 40 equal`, `== U28 done ==`, app and
  sweeper started. (`accounts whose clock is known: 0 of 1`: the stand-in's account is not his broker's.)
- already on 5.317: rebuilds and restarts, same lines. A box on 5.315, the wrong branch, a pull that brings
  nothing new, a pull that fails, a build that fails: nothing started (exit not 0, no `done` line).
- What it hides: each line of part 2 is cut at 520 characters and the last 30 lines are shown.

## BLOCK W-TT23 — Windows, WRITES ONE FILE and STARTS THE TASK (filed 2026-12-31 20:29 UTC; NOT handed: it needs his word, 5.317 on the Linux box, and a U28 paste that shows `tt-bridge-core.py c37851c3f8f9`)

Windows box `VMI3230873`. It puts `tt_bridge_core.py` of 5.317 (service v1.1.0: the chart's small messages) in
`C:\SignalMeshTerminal\bridge` and starts the task `SignalMesh TT Bridge` as it is. Derived from W-TT22: the fetch
word for word (the file is put in place only when three hashes agree), the new hash, and part 4 only READS the
task's action (W-TT22 changed it; this block changes nothing of the task).
**The service has no window since W-TT22, so he has to END it by hand first: Task Scheduler, `SignalMesh TT
Bridge`, End.** The block stops nothing; while a service process runs it refuses and changes nothing.
**What ending it means, and what is not known:** while the service is down the page says the link is STALE and no
order can be sent from the page; positions and their stop loss and take profit stay at the broker. The copy of
MetaTrader the service started may stay open; the service finds it again at its start (seen on 30 Dec after
Ctrl+C). **An End by Task Scheduler has never been done on his box: NOT SEEN.** If the fetch does not match,
nothing is put in place and the service stays DOWN until he starts the task (Task Scheduler, Run): the block says so.
**Why he might not want it at all:** without it the chart of 5.317 already moves with every state message (about
once a second in place of once in 2 to 4). With it: four times a second, and the depth of market if his broker's
terminal gives one (NOT KNOWN). v1.1.0 has never run beside a real MetaTrader.
Tried on a stand-in (PowerShell 7.4.6 on Linux; made-up task, process and fetch commands; the block word for word
but its folder and the `logs\` separator): good (file in place, `bridge 1.1.0 starting`, `connected`); the service
still running; the platform not reachable; a wrong file; a platform that still serves the old hash; no task; the
task cannot be started; the task starts nothing; the worker does not connect; no python; no key file. NOT tried:
the real task commands, Windows PowerShell 5.1, a real End of the hidden service.
What it hides: log lines over 200 characters are cut; the last 6 new lines of each log only.

```powershell
"== W-TT23: the service file of 5.317, v1.1.0: the chart's small messages (END the task SignalMesh TT Bridge in Task Scheduler FIRST: this block stops nothing; WRITES one file in C:\SignalMeshTerminal\bridge; STARTS that task as it is; removes only its own side folder _incoming; it does not read or change the order switch of the platform; no order is sent by it) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $b='C:\SignalMeshTerminal\bridge'; $u='https://app.signalmesh.dev/downloads/'; $tn='SignalMesh TT Bridge'; $list=@(,@('tt-bridge-core.py','tt_bridge_core.py','c37851c3f8f910086a9d2147ba90e28e98a6614e7f1a62c1228472382b208556')); $main='01aad078bee76872393cb6a1090c83d393a5741f860edb0b3c0951a9a6285622'; try{ [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12 }catch{}; function Svc { @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -and $_.CommandLine -like '*tt_bridge.py*' }) }; '-- 1 this box and the task, as they are --'; try{ '   Windows started: '+(Get-CimInstance Win32_OperatingSystem -ErrorAction Stop).LastBootUpTime.ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC' }catch{ '   Windows started: NOT READ' }; try{ $ti=Get-ScheduledTaskInfo -TaskName $tn -ErrorAction Stop; '   the task last ran: '+$ti.LastRunTime+' (this box''s clock)   its result code: '+$ti.LastTaskResult+' (267009 = it is running, 0 = it ended well, 267011 = it never ran)' }catch{ '   the task: NOT READ: '+$_.Exception.Message }; $run=Svc; '   service processes running: '+$run.Count+' (0 is correct)'; if($run.Count){ '   REFUSED: the service still runs. Open Task Scheduler, choose the task '+$tn+', press End, wait 10 s, then paste this block again.'; '-- 2 NOTHING WAS FETCHED, NOTHING WAS CHANGED, NOTHING WAS STARTED --' } else { '-- 2 the file: fetched beside the folder first, put in place only when it matches three ways --'; $t=Join-Path $b '_incoming'; if(Test-Path $t){ Remove-Item -Recurse -Force $t }; New-Item -ItemType Directory -Force $t | Out-Null; $ok=$true; foreach($e in $list){ $p=Join-Path $t $e[1]; try{ Invoke-WebRequest -Uri ($u+$e[0]) -UseBasicParsing -TimeoutSec 60 -OutFile $p; $g=(Get-FileHash -Algorithm SHA256 -Path $p).Hash.ToLower(); $s=(''+(Invoke-WebRequest -Uri ($u+$e[0]+'.sha256') -UseBasicParsing -TimeoutSec 20).Content).Trim().ToLower(); $m=(($g -eq $e[2]) -and ($s -eq $e[2])); '   '+$e[1]+'   '+(Get-Item $p).Length+' bytes   sha256 '+$g.Substring(0,12)+'...   '+$(if($m){ 'MATCH' }else{ 'DOES NOT MATCH (file '+$g.Substring(0,12)+' platform '+$(if($s.Length -ge 12){ $s.Substring(0,12) }else{ 'no hash' })+' expected '+$e[2].Substring(0,12)+')' }); if(-not $m){ $ok=$false } }catch{ '   '+$e[1]+'   NOT FETCHED: '+$_.Exception.Message; $ok=$false } }; if($ok){ foreach($e in $list){ Move-Item -Force (Join-Path $t $e[1]) (Join-Path $b $e[1]) }; Remove-Item -Recurse -Force $t; '   it matches: in place in '+$b } else { Remove-Item -Recurse -Force $t; '   NO MATCH: nothing was put in place; the old file stays as it was' }; '-- 3 what is there now --'; $bad=@(); $c=Get-Command python -ErrorAction SilentlyContinue; $py=$(if($c){ ''+$c.Source }else{ '' }); '   python: '+$(if($py){ $py }else{ 'NOT FOUND' }); if(-not $py){ $bad+='python is not found' }; foreach($e in @(@('tt_bridge_core.py',$list[0][2],'5.317'),@('tt_bridge.py',$main,'5.309, unchanged'))){ $p=Join-Path $b $e[0]; $g=$(if(Test-Path $p){ (Get-FileHash -Algorithm SHA256 -Path $p).Hash.ToLower() }else{ 'NOT-THERE' }); '   '+$e[0]+' is the file of '+$e[2]+': '+($g -eq $e[1]); if($g -ne $e[1]){ $bad+=$e[0]+' is not the file of '+$e[2] } }; foreach($n in @('config.json','bridge_key.pem','token.txt')){ $there=Test-Path (Join-Path $b $n); '   '+$n+' there: '+$there; if(-not $there){ $bad+=$n+' is not there' } }; try{ $k=Get-ScheduledTask -TaskName $tn -ErrorAction Stop; '   the task is there: True' }catch{ $k=$null; '   the task is there: False'; $bad+='the task '+$tn+' is not there (block W-TT20 writes it)' }; if($bad.Count){ foreach($x in $bad){ '   REFUSED: '+$x }; '-- 4 NOTHING WAS CHANGED, NOTHING WAS STARTED: THE SERVICE IS NOT RUNNING --' } else { '-- 4 the task, as it is (this block does not change it) --'; try{ $ka=@((Get-ScheduledTask -TaskName $tn -ErrorAction Stop).Actions)[0]; '   it runs: '+$ka.Execute+' '+$ka.Arguments+'   in: '+$ka.WorkingDirectory }catch{ '   NOT READ: '+$_.Exception.Message }; '-- 5 the service is started by its task; its words are read from its log files (up to 60 s) --'; $lf=@{}; foreach($f in @('supervisor.log','worker_1.log')){ $lp=Join-Path $b ('logs\'+$f); $lf[$f]=$(if(Test-Path $lp){ @(Get-Content -Path $lp -ErrorAction SilentlyContinue).Count }else{ 0 }) }; function Fresh($f){ $lp=Join-Path $b ('logs\'+$f); if(Test-Path $lp){ $all=@(Get-Content -Path $lp -ErrorAction SilentlyContinue); if($all.Count -ge $lf[$f]){ @($all | Select-Object -Skip $lf[$f]) }else{ $all } }else{ @() } }; try{ Start-ScheduledTask -TaskName $tn -ErrorAction Stop; '   the task was asked to start' }catch{ '   NOT STARTED: '+$_.Exception.Message }; $n=0; $seen=$false; while($n -lt 20 -and -not $seen){ Start-Sleep -Seconds 3; $n++; $seen=[bool](@(Fresh 'worker_1.log') -match ': connected') }; '   service processes running: '+(Svc).Count+' (2 is correct: the service and one worker)'; foreach($f in @('supervisor.log','worker_1.log')){ $nl=@(Fresh $f); '   -- '+$f+': '+$nl.Count+' new lines since the start; the last 6 --'; $nl | Select-Object -Last 6 | ForEach-Object { '   '+$(if($_.Length -gt 200){ $_.Substring(0,200) }else{ $_ }) } }; '   the service names its version: '+$(if(@(Fresh 'supervisor.log') -match 'bridge 1\.1\.0 starting'){ '1.1.0' }else{ 'NOT SEEN in the new lines' }); '   the worker said connected: '+$seen } }; "== W-TT23 done =="
```

## HIS WORD "Yes Merge and give update box command" AND THE MERGE (filed 2026-12-31 21:31 UTC)

Word for word: "Yes Merge and give update box command"

- Before: pull request 246 open, draft, head `0a45414` (the tested commit: 3994 passed, 0 failed, 50 skipped, full
  suite on a clean Python holding exactly the locked packages, ended 21:20 UTC), base
  `claude/quirky-davinci-8wvfxd` at `017b841`, an ancestor of the head.
- Merged 2026-12-31 21:29:37 UTC, merge commit `bc29ccc`. The merged tree equals the tested tree: True.
- **5.317 is NOT on the box.** "give update box command": block U28 is NOT handed with this answer. It waits for an
  S0 paste of the same hour (LIVE BEFORE COMMAND); the S0 block was given to him with this answer and he was told so.
- W-TT23 (the Windows service file) is NOT handed and was not asked for: "update box" is read as the Linux box.
  The reading is his to correct.

## HIS S0 PASTE OF 31 DEC 2026, 21:32 UTC, AND U28 HANDED (filed 2026-12-31 21:35 UTC)

Word for word:

```
== S0: the live state a new window starts from (READ-ONLY) ==
box clock 2026-12-31 21:32:12 UTC
branch claude/quirky-davinci-8wvfxd  head 47c0ec4
app 5.316  sweeper 5.316
-- 1 the containers --
app  Up 12 hours (healthy)
cryptohunter  Up 33 hours
db  Up 33 hours (healthy)
redis  Up 33 hours
stockhunter  Up 33 hours
sweeper  Up 12 hours
-- 2 the platform's watchers that are not GREEN --
shared_signal_ids · AMBER · 12-31 21:30 UTC · last 7 days: 6 sender id(s) named more than one signal, each kept as its own row (identity-v1: one signal = arm + id + symbol) · e.g. PB-SELL-20261228194500, PB-SELL-20261230143000, SS-SELL-2026122810
candle_freshness · RED · 12-31 21:30 UTC · no 15m candles: GER40 5h · retired: US10Y (retired 2026-08-27 20:58 UTC)
mt5_outside_witness · RED · 12-31 21:30 UTC · DIFFERENCES FOUND — MT5 52834417: DIFFERENCES FOUND — DIFFERENCES FOUND: 3 of 310 series differ · 310 series (307 MATCH, 3 DIFFERENCES, 0 NOT COMPARED), 264456 bars compared, 264453 identical, MISSING
watcher rows: 20   GREEN 17   newest run 12-31 21:30 UTC
-- 3 the newest three comparisons of MT5 against the platform --
received (UTC) | login | series | differ | compared | missing | extra | different | shifted | clock
12-31 02:21 | 52834417 | 310 | 3 | 264456 | 0 | 0 | 3 | 0 | AGREE
12-30 02:21 | 52834417 | 310 | 2 | 264740 | 0 | 0 | 2 | 0 | AGREE
12-29 02:20 | 52834417 | 310 | 3 | 265088 | 0 | 0 | 10 | 0 | AGREE
-- 4 the nightly backup and its off-server receipt --
last backup: file brotherbot-20261230-2222.dump  bytes 1411798537  ok True  finished 2026-12-30T22:39:22Z  reason
off-server receipt: file brotherbot-20261230-2222.dump  host VMI3230873  at 2026-12-30T23:20:13Z
  the receipt names the last backup: True   same sha256: True
-- 5 the last 24 hours --
Traceback lines: app 0  sweeper 0
disk: 106G free of 193G, 46% used
== S0 done ==
```

Read back:
- Branch `claude/quirky-davinci-8wvfxd`, head `47c0ec4`, app 5.316 and sweeper 5.316, both up 12 hours: the box is
  where U27 left it, one merge behind the branch (`bc29ccc`, 5.317). Every container Up.
- Watchers 20, GREEN 17: the same three rows as the S0 of 09:18 UTC (`shared_signal_ids` AMBER, `candle_freshness`
  RED "GER40 5h", `mt5_outside_witness` RED 3 of 310). Nothing new. None is touched by 5.317.
- Backup of 30 Dec ok, the off-server receipt names it with the same sha256. **Tonight's backup has not run yet**
  (the file name says it starts at 22:22 UTC and the last one took 17 minutes). U28 does not touch the database
  container; he was told to run it before 22:15 UTC or after 22:45 UTC, so that a build and a dump do not share the disk.
- Traceback 0 / 0 in 24 hours; disk 106G free.
- **U28 handed** with this answer (21:35 UTC, the same hour as the paste), word for word as filed above.

## THIS WINDOW'S FAULT: U28 WAS HANDED WITHOUT ITS LAST THREE CHARACTERS (filed 2026-12-31 21:41 UTC)

His paste, word for word (the end of the block, then the shell's waiting prompts): `" $5 " used"}')" ; echo "== U28 done =="`
followed by four lines `>`, and his words: "code problem".

- **The fault:** the block in the answer ended `echo "== U28 done =="`. The filed and tried block ends
  `echo "== U28 done ==" ; }`: the answer lost the last three characters (` ; }`), which close the group opened
  before `-- 1 the containers --`. The block was typed into the answer; it was not compared with the file after.
- **What the box did:** nothing. The shell had read an unfinished command and waited (`>`); no part of a command
  runs before the whole command is read. Nothing was pulled, built or started. (Reasoned from how the shell reads a
  command; the box's own state after it: NOT SEEN until his next paste.)
- **The way out, tried on the stand-in before it was said (21:38 UTC):** the block as pasted, four empty lines, then
  one line `}`: reads as one complete command and runs as U28 does (`app 5.317  sweeper 5.317`, `tables: 10 of 10`,
  `== U28 done ==`, exit 0). He was told: type `}` and press Enter; or Ctrl+C to leave without running anything.
- **The rule for the next window:** a block in an answer is compared with the filed line, first and last 40
  characters and its length, after the answer is written and before it is sent.

## HIS U28 PASTE OF 31 DEC 2026: THE BOX RUNS 5.317 (filed 2026-12-31 21:52 UTC)

He typed `}` at the waiting prompt and the block ran. His paste, word for word, from where it begins (the lines
before `[+] Building 1/1` were not pasted: the start time of the block and the "running ... head before" line are
NOT SEEN):

```
[+] Building 1/1
 ✔ brotherbot-sweeper  Built                                                                                       0.0s
[+] Running 3/3
 ✔ Container brotherbot-db-1       Healthy                                                                        19.5s
 ✔ Container brotherbot-app-1      Started                                                                        21.9s
 ✔ Container brotherbot-sweeper-1  Started                                                                        22.0s
app 5.317  sweeper 5.317  head bc29ccc
-- 1 the containers --
app  Up 4 minutes (healthy)
cryptohunter  Up 33 hours
db  Up 33 hours (healthy)
redis  Up 33 hours
stockhunter  Up 33 hours
sweeper  Up 4 minutes
-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --
  tables: 10 of 10 | tt_accounts tt_bars tt_bridges tt_commands tt_deals tt_events tt_hist_orders tt_live tt_state tt_strategies
  switches: trading_terminal ON | trading_terminal_execution ON | an update changes neither: each stands as it was last clicked
  rows: execution services 1 | accounts 1 | commands 6
  the page of 5.317 in this build: the live end of the chart True | bars laid over by time True | the side panel True | on the page True | the SignalMesh rule still there True
  the chart's small messages: the pace the service is told 0.25 s | a small message counts as live for 3.0 s | rows in tt_live: 0 (a row is written only while a browser has a chart open AND the Windows service is 1.1.0; until then the chart moves about once a second, by the state message)
  the broker clock: rows the page is given for the last 45 days [[None, 7200]] | accounts whose clock is known: 1 of 1
  dated contracts: the broker lists 7682 names | of the dollar index and the VIX: DXYZ.NYSE-24 DXY_H7 DXY_Z6 VIX_F7 | the Market Watch would name DXY -> DXY_H7 | VIX -> VIX_F7
  Market Watch groups: the service sent the rules of 31 symbols | 31 of them with a folder of the broker | folders: Bonds CFDs ; Commodities\Energies\Energies Spot ; Commodities\Metals ; Crypto ; Forex\Majors ; Forex\Minors ; Indices\Indices Futures ; Indices\Indices Spot\Major Spot Indices ; Stock CFD's\Nasdaq\24HR NAS
  without a login (302 or 303 = sent to the login page; 404 = the route is not there): /trading-terminal 302 | /trading-terminal/accounts 302 | /trading-terminal/strategies 302 | /trading-terminal/state.json 302 | /trading-terminal/news.json 302 | /trading-terminal/live.json 302
  files for the Windows box, each with its hash: tt-accept.py 0a46610acb13 | tt-bridge.py 01aad078bee7 | tt-bridge-core.py c37851c3f8f9 | tt-fake-mt5.py c4cf301ff761 | tt-requirements.txt 0c33071a62c6
  packages of this build against requirements.lock: 40 of 40 equal | none differs | running: fastapi 0.170.7 starlette 1.11.2
Traceback lines since the restart: app 0  sweeper 0
disk: 106G free of 193G, 46% used
== U28 done ==
```

Read back:
- **app 5.317 AND sweeper 5.317, head `bc29ccc`** (the merge of pull request 246), both up 4 minutes, app healthy.
  cryptohunter, stockhunter, redis, db: up 33 hours, not restarted. The `db` line under "Running" says Healthy: it
  was waited for, not restarted.
- `tables: 10 of 10`, `tt_live` among them: the new table was made at the start. No other table was touched by this
  release. Rows: services 1, accounts 1, commands 6 (6 in the U27 paste too: no command was written in between).
- Both switches ON, as he left them by his own clicks; the update changed neither.
- The page of 5.317 is in the build (five True). Six routes answer 302 without a login, `live.json` among them.
- `tt-bridge-core.py c37851c3f8f9` is served: v1.1.0 is ready for the Windows box. It is NOT on the Windows box:
  the service there is still 1.0.1 (`024bb9ae973f`, last read in W-TT22). `rows in tt_live: 0` agrees with that.
- `40 of 40 equal`; Traceback 0 and 0 since the restart; disk 106G free.
- The time of the restart: NOT SEEN in the paste; by "Up 4 minutes" and the hour of his message, about 21:45 UTC,
  before the nightly backup (22:22 UTC).
- **NOT SEEN:** his chart on the page after this update. Until W-TT23 the chart's newest end comes from the state
  message (about once a second). W-TT23: NOT handed, on his word only.

## HIS WORD: "So this not possible to show here? you have permittion take data from terminl window or platform" (filed 2026-12-31 22:05 UTC)

He pasted the text of the SignalMesh tab of 5.317 as his page shows it (the six links and the sentence "These three
are parts of ONE page. The link opens the main Terminal as you left it: the symbol and the part are chosen there, not
from here.") and wrote after it, word for word: "So this not possible to show here? you have permittion take data
from terminl window or platform". While the work ran he also wrote: "which termina data candel real?"

Read back:
- **His paste shows the tab on his page**: 5.317 is on the box and the tab is seen by him. (His chart: still NOT SEEN.)
- **"not possible to show here?"**: it is possible for the three parts that answer for one symbol. Built as the draft
  5.318: Asset Radar, Market Outlook and Decision are printed in the tab for the chart's symbol. The page's browser
  READS the main Terminal's own answers (same site, same login, GET); nothing is calculated twice and the main
  Terminal's repository is not touched. Read only, as his leave says ("take data").
- **Left as links, said to him:** Toolbox (sixteen tabs), News, and Ask AI. Ask AI can be built on the platform's own
  door, but it puts an AI chat on the page where orders are sent and spends his model's calls: asked of him by name.
- **"which termina data candel real?"** answered: both are real and they are two things. The Trading Terminal's chart
  is the broker's own bars read live from MetaTrader on his demo account, the forming candle included: the price an
  order gets. The main Terminal's are SignalMesh's stored candles: also from MetaTrader, a stored copy of CLOSED
  candles, so it can be behind (his S0 of 21:32 UTC: 264453 of 264456 bars identical, 3 series differ; GER40 no
  15m candles for 5 h). The new tab says on the page that its words are about SignalMesh's candles.
- Nothing is merged. No block was handed.

## BLOCK U29 — WRITES (filed 2026-12-31 22:05 UTC; for 5.318; NOT handed: 5.318 is a draft, there is no merge word, and no S0 of the same hour)

Linux box `vmi3221804`. It RESTARTS `app` and `sweeper`. Derived from U28: versions moved (it accepts a running
5.317 or 5.318; the pull must bring 5.318); no table is new (`10 of 10` as before); the page line reads two things
of 5.318 first; ONE line is new, on the host: the main Terminal's data door is asked ONCE without a login
(`curl`, 15 s at most, a GET) and the number is printed. `401` = the door is at that address and wants the login,
which is what the tab needs; any other number is read before the tab is believed. `tt-bridge-core.py` must still
read `c37851c3f8f9`.

```bash
cd /srv/brotherbot && echo "== U29: update the box to 5.318 (RESTARTS app and sweeper; cryptohunter and stockhunter are not touched; the two switches of the Trading Terminal are not changed; NO table and NO row is touched; NO file for the Windows box changes; new on the page: the SignalMesh tab READS the main Terminal from the browser, the platform itself asks it nothing) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.317" ] || [ "$v" = "5.318" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.318"' app/version.py && grep -qF 'pip install --no-cache-dir --require-hashes -r requirements.lock' Dockerfile && echo "requirements.lock: $(grep -c '==' requirements.lock) packages at one version each; the image installs these and no other" && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --" ; docker compose exec -T app python -c $'import urllib.request, urllib.error\nfrom sqlalchemy import func, inspect\nfrom app.database import SessionLocal, engine\nfrom app.models.tt import TTAccount, TTBridge, TTCommand\nfrom app.services.tt import core\nnames = sorted(t for t in inspect(engine).get_table_names() if t.startswith("tt_"))\nprint("  tables:", len(names), "of 10 |", " ".join(names))\ndb = SessionLocal()\ntry:\n    f = core.flags(db)\n    print("  switches: trading_terminal", "ON" if f["module"] else "OFF", "| trading_terminal_execution", "ON" if f["execution"] else "OFF", "| an update changes neither: each stands as it was last clicked")\n    print("  rows: execution services", db.query(func.count(TTBridge.id)).scalar(), "| accounts", db.query(func.count(TTAccount.id)).scalar(), "| commands", db.query(func.count(TTCommand.id)).scalar())\n    import os, app as A\n    d = os.path.join(os.path.dirname(A.__file__), "templates", "dash", "tt")\n    def has(name, text):\n        try:\n            return text in open(os.path.join(d, name), encoding="utf-8").read()\n        except Exception as e:\n            return type(e).__name__\n    print("  the page of 5.318 in this build: the SignalMesh tab that reads the main Terminal", has("_tt_side.js", "function smLoad(force)"), "| its three boxes on the page", has("terminal.html", "sm-decision-box"), "| the live end of the chart", has("_tt_chart.js", "function liveApply(d)"), "| the side panel", has("_tt_side.js", "function sideInit()"), "| the SignalMesh rule still there", has("_tt_indicators.js", "signalmesh: function (b, tfSec, off)"))\n    from app.services.tt import live\n    from app.models.tt import TTLive\n    print("  the chart\'s small messages: the pace the service is told", live.TICK_S, "s | a small message counts as live for", live.LIVE_FRESH_S, "s | rows in tt_live:", db.query(func.count(TTLive.account_id)).scalar(), "(a row is written only while a browser has a chart open AND the Windows service is 1.1.0; until then the chart moves about once a second, by the state message)")\n    from datetime import datetime, timezone\n    from app.services.tt import news\n    accs = db.query(TTAccount).all()\n    print("  the broker clock: rows the page is given for the last 45 days", news.clock_offsets(datetime.now(timezone.utc)), "| accounts whose clock is known:", sum(1 for a in accs if news.clock_known(a)), "of", len(accs))\n    from app.services.tt import watch\n    from app.models.tt import TTState\n    every = set()\n    for s in db.query(TTState).all():\n        every |= set(str(x) for x in (s.all_symbols or []))\n    near = sorted(x for x in every if x.upper().startswith(("DXY", "VIX", "USDX")))\n    print("  dated contracts: the broker lists", len(every), "names | of the dollar index and the VIX:", " ".join(near) if near else "none (or the service has not sent its list since its last login)", "| the Market Watch would name DXY ->", watch.broker_name("DXY", every), "| VIX ->", watch.broker_name("VIX", every))\n    sp = {}\n    for s in db.query(TTState).all():\n        sp.update(s.symbols or {})\n    fold = sorted(set(str(v.get("path") or "").rpartition(chr(92))[0] for v in sp.values() if isinstance(v, dict)) - {""})\n    print("  Market Watch groups: the service sent the rules of", len(sp), "symbols |", sum(1 for v in sp.values() if isinstance(v, dict) and v.get("path")), "of them with a folder of the broker | folders:", " ; ".join(fold) if fold else "none")\nfinally:\n    db.close()\nclass N(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\no = urllib.request.build_opener(N)\nout = []\nfor p in ("/trading-terminal", "/trading-terminal/accounts", "/trading-terminal/strategies", "/trading-terminal/state.json", "/trading-terminal/news.json", "/trading-terminal/live.json"):\n    try:\n        c = o.open("http://127.0.0.1:8000" + p, timeout=15).status\n    except urllib.error.HTTPError as e:\n        c = e.code\n    except Exception as e:\n        c = type(e).__name__\n    out.append(p + " " + str(c))\nprint("  without a login (302 or 303 = sent to the login page; 404 = the route is not there):", " | ".join(out))\ndl = []\nfor n in ("tt-accept.py", "tt-bridge.py", "tt-bridge-core.py", "tt-fake-mt5.py", "tt-requirements.txt"):\n    try:\n        h = o.open("http://127.0.0.1:8000/downloads/" + n + ".sha256", timeout=15).read().decode().strip()\n    except Exception as e:\n        h = type(e).__name__\n    dl.append(n + " " + (h[:12] if len(h) == 64 else "NOT SERVED (" + h[:20] + ")"))\nprint("  files for the Windows box, each with its hash:", " | ".join(dl))\nimport fastapi, starlette\nfrom importlib import metadata\nlock, err = {}, ""\ntry:\n    for l in open("/srv/brotherbot/requirements.lock", encoding="utf-8"):\n        if "==" in l and l[:1].isalnum():\n            n, v = l.split()[0].split("==")\n            lock[n] = v\nexcept Exception as e:\n    err = type(e).__name__\nbad = []\nfor n, v in sorted(lock.items()):\n    try:\n        h = metadata.version(n)\n    except Exception:\n        h = "NOT INSTALLED"\n    if h != v:\n        bad.append(n + " " + h + " (lock " + v + ")")\nprint("  packages of this build against requirements.lock:", ("the lock could not be read: " + err) if not lock else str(len(lock) - len(bad)) + " of " + str(len(lock)) + " equal", "| differ: " + ", ".join(bad)[:260] if bad else "| none differs" if lock else "", "| running: fastapi", fastapi.__version__, "starlette", starlette.__version__)' < /dev/null 2>&1 | cut -c1-520 | tail -n 30 ; echo "Traceback lines since the restart: app $(docker compose logs --since 6m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 6m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "the main Terminal's data door, asked from this box WITHOUT a login (401 = it is there and wants the login; anything else = read it before believing the tab): $(curl -s -o /dev/null -m 15 -w '%{http_code}' https://app.signalmesh.dev/terminal/api/terminal/early-move < /dev/null 2>/dev/null)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== U29 done ==" ; }
```

Tried on the stand-in before filing (2026-12-31 22:04 UTC; the platform's real tree behind a made-up `docker`,
`git` and `curl`): a running 5.317 → pull, two builds, start, `app 5.318  sweeper 5.318`, `tables: 10 of 10`, the page
line five `True`, the door line `401` (the stand-in's own answer: the real door is NOT SEEN), `== U29 done ==`,
exit 0; a running 5.318 → the same, to the done line; a running 5.316, a wrong branch, a failed pull, a failed
build → stops, nothing started, exit 1.

It hides: lines of part 2 are cut at 520 characters and only the last 30 are shown; Traceback is a count, not the
lines; the door line shows a number only, and the address in it is the one the handoff names.

## HIS WORD "Merge 247" AND THE MERGE (filed 2026-12-31 22:22 UTC)

Word for word: "Merge 247"

- Before: pull request 247 open, draft, head `97e569a` (the tested commit: 4016 passed, 0 failed, 50 skipped, full
  suite ended 22:18 UTC), base `claude/quirky-davinci-8wvfxd` at `bc29ccc`, an ancestor of the head.
- Merged 2026-12-31 22:21:59 UTC, merge commit `073d418`. The merged tree equals the tested tree: True.
- **5.318 is NOT on the box.** U29 is NOT handed with this answer: it waits for an S0 paste of the same hour. The S0
  block was given to him with this answer. He was told the nightly backup starts about 22:22 UTC (by its file name;
  the last one took 17 minutes) and that U29 comes after S0 shows tonight's backup finished.

## HIS S0 PASTE OF 31 DEC 2026, 22:24 UTC, AND U29 HANDED (filed 2026-12-31 22:26 UTC)

Word for word:

```
== S0: the live state a new window starts from (READ-ONLY) ==
box clock 2026-12-31 22:24:53 UTC
branch claude/quirky-davinci-8wvfxd  head bc29ccc
app 5.317  sweeper 5.317
-- 1 the containers --
app  Up 39 minutes (healthy)
cryptohunter  Up 34 hours
db  Up 34 hours (healthy)
redis  Up 34 hours
stockhunter  Up 34 hours
sweeper  Up 39 minutes
-- 2 the platform's watchers that are not GREEN --
shared_signal_ids · AMBER · 12-31 22:21 UTC · last 7 days: 6 sender id(s) named more than one signal, each kept as its own row (identity-v1: one signal = arm + id + symbol) · e.g. PB-SELL-20261228194500, PB-SELL-20261230143000, SS-SELL-2026122810
sweep_cadence · AMBER · 12-31 22:21 UTC · the previous sweep took 183 s · where: collector_v2.resolve_all_v2 69 s, collector.record_all 32 s, live_opps.sweep 22 s, engineering.run_checks 18 s · memory of the sweeping process 770 MB -> 770 MB
candle_freshness · RED · 12-31 22:21 UTC · no 15m candles: GER40 5h · retired: US10Y (retired 2026-08-27 20:58 UTC)
mt5_outside_witness · RED · 12-31 22:21 UTC · DIFFERENCES FOUND — MT5 52834417: DIFFERENCES FOUND — DIFFERENCES FOUND: 3 of 310 series differ · 310 series (307 MATCH, 3 DIFFERENCES, 0 NOT COMPARED), 264456 bars compared, 264453 identical, MISSING
watcher rows: 20   GREEN 16   newest run 12-31 22:21 UTC
-- 3 the newest three comparisons of MT5 against the platform --
received (UTC) | login | series | differ | compared | missing | extra | different | shifted | clock
12-31 02:21 | 52834417 | 310 | 3 | 264456 | 0 | 0 | 3 | 0 | AGREE
12-30 02:21 | 52834417 | 310 | 2 | 264740 | 0 | 0 | 2 | 0 | AGREE
12-29 02:20 | 52834417 | 310 | 3 | 265088 | 0 | 0 | 10 | 0 | AGREE
-- 4 the nightly backup and its off-server receipt --
last backup: file brotherbot-20261230-2222.dump  bytes 1411798537  ok True  finished 2026-12-30T22:39:22Z  reason
off-server receipt: file brotherbot-20261230-2222.dump  host VMI3230873  at 2026-12-30T23:20:13Z
  the receipt names the last backup: True   same sha256: True
-- 5 the last 24 hours --
Traceback lines: app 0  sweeper 0
disk: 106G free of 193G, 46% used
== S0 done ==
```

Read back:
- Branch `claude/quirky-davinci-8wvfxd`, head `bc29ccc`, app 5.317 and sweeper 5.317, both up 39 minutes (the restart
  of U28 was therefore at about 21:45 UTC): the box is where U28 left it, one merge behind the branch (`073d418`,
  5.318). Every container Up. Traceback 0 / 0 in 24 hours; disk 106G free.
- Watchers 20, GREEN 16 (17 at 21:32). **One is NEW: `sweep_cadence` AMBER, "the previous sweep took 183 s"**
  (`collector_v2.resolve_all_v2` 69 s, `collector.record_all` 32 s). It is ONE sweep, read 36 minutes after a restart.
  Why it was slow: NOT KNOWN. 5.318 changes no Python and nothing the sweeper runs. He was told; the next paste shows
  whether it stays. The other three rows are the ones of 21:32.
- **Tonight's backup had not finished at 22:24** (the last file is still the one of 30 Dec; its name says the run starts
  at 22:22 and last night's ended 22:39). U29 does not touch the database container. He was told to run U29 at
  22:45 UTC or later.
- **U29 handed** with this answer, word for word as filed above (the block in the answer was compared with the filed
  line: its first and last 40 characters and its length).

## HIS U29 PASTE OF 31 DEC 2026: THE BOX RUNS 5.318 (filed 2026-12-31 22:36 UTC)

His paste, word for word, from where it begins (the lines before `app 5.318` were not pasted: the start time of the
block and the "running ... head before" line are NOT SEEN), and his words after its last line: "did i make mistake
take informatiom from signalmash terminl"

```
app 5.318  sweeper 5.318  head 073d418
-- 1 the containers --
app  Up 4 minutes (healthy)
cryptohunter  Up 34 hours
db  Up 34 hours (healthy)
redis  Up 34 hours
stockhunter  Up 34 hours
sweeper  Up 4 minutes
-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --
  tables: 10 of 10 | tt_accounts tt_bars tt_bridges tt_commands tt_deals tt_events tt_hist_orders tt_live tt_state tt_strategies
  switches: trading_terminal ON | trading_terminal_execution ON | an update changes neither: each stands as it was last clicked
  rows: execution services 1 | accounts 1 | commands 6
  the page of 5.318 in this build: the SignalMesh tab that reads the main Terminal True | its three boxes on the page True | the live end of the chart True | the side panel True | the SignalMesh rule still there True
  the chart's small messages: the pace the service is told 0.25 s | a small message counts as live for 3.0 s | rows in tt_live: 0 (a row is written only while a browser has a chart open AND the Windows service is 1.1.0; until then the chart moves about once a second, by the state message)
  the broker clock: rows the page is given for the last 45 days [[None, 7200]] | accounts whose clock is known: 1 of 1
  dated contracts: the broker lists 7682 names | of the dollar index and the VIX: DXYZ.NYSE-24 DXY_H7 DXY_Z6 VIX_F7 | the Market Watch would name DXY -> DXY_H7 | VIX -> VIX_F7
  Market Watch groups: the service sent the rules of 31 symbols | 31 of them with a folder of the broker | folders: Bonds CFDs ; Commodities\Energies\Energies Spot ; Commodities\Metals ; Crypto ; Forex\Majors ; Forex\Minors ; Indices\Indices Futures ; Indices\Indices Spot\Major Spot Indices ; Stock CFD's\Nasdaq\24HR NAS
  without a login (302 or 303 = sent to the login page; 404 = the route is not there): /trading-terminal 302 | /trading-terminal/accounts 302 | /trading-terminal/strategies 302 | /trading-terminal/state.json 302 | /trading-terminal/news.json 302 | /trading-terminal/live.json 302
  files for the Windows box, each with its hash: tt-accept.py 0a46610acb13 | tt-bridge.py 01aad078bee7 | tt-bridge-core.py c37851c3f8f9 | tt-fake-mt5.py c4cf301ff761 | tt-requirements.txt 0c33071a62c6
  packages of this build against requirements.lock: 40 of 40 equal | none differs | running: fastapi 0.170.7 starlette 1.11.2
Traceback lines since the restart: app 0  sweeper 0
the main Terminal's data door, asked from this box WITHOUT a login (401 = it is there and wants the login; anything else = read it before believing the tab): 401
disk: 105G free of 193G, 46% used
== U29 done ==
```

Read back:
- **app 5.318 AND sweeper 5.318, head `073d418`** (the merge of pull request 247), both up 4 minutes, app healthy.
  cryptohunter, stockhunter, redis, db: up 34 hours, not restarted.
- `tables: 10 of 10`, the same ten: no table was made or touched. Rows: services 1, accounts 1, commands 6 (6 in the
  U28 paste too: no command was written in between). Both switches ON, as he left them.
- The page of 5.318 is in the build (five True). Six routes answer 302 without a login. `tt-bridge-core.py
  c37851c3f8f9` unchanged. `40 of 40 equal`. Traceback 0 and 0 since the restart. Disk 105G free.
- **The main Terminal's data door answered `401` from the box**: it IS at `/terminal/api/terminal/...` on the site and
  it asks for the login. That is what the tab needs. What it answers WITH a login, on his page: NOT SEEN.
- **He ran it BEFORE 22:45 UTC.** The time of the restart is NOT SEEN in the paste, but the paste was here by 22:36
  UTC with both containers "Up 4 minutes": the restart was at about 22:31, while tonight's backup (22:22 start by its
  file name) was most likely still running. He had been asked to wait until 22:45. U29 does not touch the database
  container, so the dump is not expected to be harmed; **whether tonight's backup ended ok is NOT SEEN.** He was told,
  and asked for an S0 paste after 23:25 UTC (the off-server receipt came at 23:20 last night).
- `sweep_cadence` (AMBER at 22:21): NOT SEEN again; U29 does not print the watchers.
- **His question "did i make mistake take informatiom from signalmash terminl"**, answered: no. It is the way that
  builds nothing twice, it only reads, and it changes nothing in the main Terminal. Three limits were said to him:
  the tab shows nothing when the main Terminal does not answer (it says NOT READ); its words are about SignalMesh's
  stored candles, not this broker's live price; and its rules are display only and unproven (the radar's thresholds are
  hand-set, the outlook's record reads UNPROVEN), so a word in the tab is not a reason for an order.

## HIS PAGE PASTE OF THE SIGNALMESH TAB AND HIS WORDS "ok give windows command and pending work sir" (filed 2026-12-31 22:43 UTC)

He pasted the text of the tab from his own page, with these words after its last line: "ok give windows command
and pending work sir". While it was being read he wrote: "Also need to make easy way new account connect."

Read back:
- **The tab of 5.318 is SEEN on his page with real answers** (this closes "on his page NOT SEEN"). Head: "SignalMesh
  for ETH (this chart: ETHUSD) · the main Terminal was asked 29 s ago. Display only." Asset Radar: "Radar LIVE · its
  reading was 2 min old when read · measured 8 · not measured 22", three rows (DOT, ADA, SOL), and "ETH is not on the
  attention list now". Market Outlook: "UP so far", the three levels, "Its record here: UNPROVEN — 9 call(s)". Decision:
  "PLAN WAIT", "Gates: 3 of 7 pass", "Its candles: LIVE, newest closed 24 min old". No line said RECORDED TEST DATA and
  none said NOT READ. The numbers are the main Terminal's own; this window has not checked them against anything.
- **"give windows command"** is read as his word for the Windows service file v1.1.0 (the only Windows step owed).
  The conditions filed with W-TT23 are met: his word; 5.317 or later on the Linux box (5.318); a paste that shows
  `tt-bridge-core.py c37851c3f8f9` (his U29 paste of this hour).
- **"pending work"**: he was given the short list (the backup of tonight NOT SEEN; this Windows step; Ask AI inside
  the Trading Terminal; pull request 248; the RED GER40 candles; no platform update until 6 Jan but what he orders).
- **"easy way new account connect"**: read, NOT built in this answer. What was found and said to him: the page
  `/trading-terminal/accounts` already has the form "Connect an account" (broker, login, password, server, label,
  demo or live, execution service); the password is locked in his browser and the service makes the account's own
  MetaTrader from the template by itself. A SECOND account has never been connected on his box: NOT SEEN. He was
  asked which step was hard, because nothing is built on a guess.

## BLOCK W-TT24 — Windows, WRITES ONE FILE, KEEPS THE OLD ONE, STARTS THE TASK (filed 2026-12-31 22:43 UTC; handed with this answer on his word above)

Windows box `VMI3230873`. It is W-TT23 (never handed) word for word, with ONE addition: before the new file is moved
into place, the file that is there is copied beside it as `tt_bridge_core.before-1.1.0.txt` (only when it is not
already the new file, so a second run does not overwrite the way back with the new file). Why: v1.1.0 has never run
beside a real MetaTrader, and without the copy the way back would be a new fetch of a file the platform no longer
serves. Putting the old file back is its own block, written only if it is needed.
Everything said under W-TT23 holds: **he ENDS the task `SignalMesh TT Bridge` in Task Scheduler first**; the block
stops nothing and refuses while a service process runs; while the service is down the page says STALE and no order
can be sent from the page; positions and their stop loss and take profit stay at the broker.
Tried on the same stand-in (PowerShell 7.4.6 on Linux; made-up task, process and fetch commands; the block word for
word but its folder and the `logs\` separator): good (file in place, the old file kept and holding the old text,
`1.1.0`, connected); the block a SECOND time on the same box (the kept file still holds the OLD text); the service
still running; the platform not reachable; a wrong file; a platform that still serves the old hash (in these four
nothing is put in place and no copy is made); no task; the task cannot be started; the task starts nothing; the
worker does not connect; no python; no key file. NOT tried: the real task commands, Windows PowerShell 5.1, a real
End of the hidden service.
What it hides: log lines over 200 characters are cut; the last 6 new lines of each log only.

```powershell
"== W-TT24: the service file of 5.317, v1.1.0: the chart's small messages (END the task SignalMesh TT Bridge in Task Scheduler FIRST: this block stops nothing; WRITES one file in C:\SignalMeshTerminal\bridge and keeps the file that was there beside it as tt_bridge_core.before-1.1.0.txt; STARTS that task as it is; removes only its own side folder _incoming; it does not read or change the order switch of the platform; no order is sent by it) =="; (Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC (this box)'; $b='C:\SignalMeshTerminal\bridge'; $u='https://app.signalmesh.dev/downloads/'; $tn='SignalMesh TT Bridge'; $list=@(,@('tt-bridge-core.py','tt_bridge_core.py','c37851c3f8f910086a9d2147ba90e28e98a6614e7f1a62c1228472382b208556')); $main='01aad078bee76872393cb6a1090c83d393a5741f860edb0b3c0951a9a6285622'; try{ [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12 }catch{}; function Svc { @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -and $_.CommandLine -like '*tt_bridge.py*' }) }; '-- 1 this box and the task, as they are --'; try{ '   Windows started: '+(Get-CimInstance Win32_OperatingSystem -ErrorAction Stop).LastBootUpTime.ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss')+' UTC' }catch{ '   Windows started: NOT READ' }; try{ $ti=Get-ScheduledTaskInfo -TaskName $tn -ErrorAction Stop; '   the task last ran: '+$ti.LastRunTime+' (this box''s clock)   its result code: '+$ti.LastTaskResult+' (267009 = it is running, 0 = it ended well, 267011 = it never ran)' }catch{ '   the task: NOT READ: '+$_.Exception.Message }; $run=Svc; '   service processes running: '+$run.Count+' (0 is correct)'; if($run.Count){ '   REFUSED: the service still runs. Open Task Scheduler, choose the task '+$tn+', press End, wait 10 s, then paste this block again.'; '-- 2 NOTHING WAS FETCHED, NOTHING WAS CHANGED, NOTHING WAS STARTED --' } else { '-- 2 the file: fetched beside the folder first, put in place only when it matches three ways --'; $t=Join-Path $b '_incoming'; if(Test-Path $t){ Remove-Item -Recurse -Force $t }; New-Item -ItemType Directory -Force $t | Out-Null; $ok=$true; foreach($e in $list){ $p=Join-Path $t $e[1]; try{ Invoke-WebRequest -Uri ($u+$e[0]) -UseBasicParsing -TimeoutSec 60 -OutFile $p; $g=(Get-FileHash -Algorithm SHA256 -Path $p).Hash.ToLower(); $s=(''+(Invoke-WebRequest -Uri ($u+$e[0]+'.sha256') -UseBasicParsing -TimeoutSec 20).Content).Trim().ToLower(); $m=(($g -eq $e[2]) -and ($s -eq $e[2])); '   '+$e[1]+'   '+(Get-Item $p).Length+' bytes   sha256 '+$g.Substring(0,12)+'...   '+$(if($m){ 'MATCH' }else{ 'DOES NOT MATCH (file '+$g.Substring(0,12)+' platform '+$(if($s.Length -ge 12){ $s.Substring(0,12) }else{ 'no hash' })+' expected '+$e[2].Substring(0,12)+')' }); if(-not $m){ $ok=$false } }catch{ '   '+$e[1]+'   NOT FETCHED: '+$_.Exception.Message; $ok=$false } }; if($ok){ foreach($e in $list){ $cur=Join-Path $b $e[1]; if((Test-Path $cur) -and ((Get-FileHash -Algorithm SHA256 -Path $cur).Hash.ToLower() -ne $e[2])){ Copy-Item -Force $cur (Join-Path $b 'tt_bridge_core.before-1.1.0.txt'); '   the file that was there is kept beside it as tt_bridge_core.before-1.1.0.txt (the way back)' }; Move-Item -Force (Join-Path $t $e[1]) (Join-Path $b $e[1]) }; Remove-Item -Recurse -Force $t; '   it matches: in place in '+$b } else { Remove-Item -Recurse -Force $t; '   NO MATCH: nothing was put in place; the old file stays as it was' }; '-- 3 what is there now --'; $bad=@(); $c=Get-Command python -ErrorAction SilentlyContinue; $py=$(if($c){ ''+$c.Source }else{ '' }); '   python: '+$(if($py){ $py }else{ 'NOT FOUND' }); if(-not $py){ $bad+='python is not found' }; foreach($e in @(@('tt_bridge_core.py',$list[0][2],'5.317'),@('tt_bridge.py',$main,'5.309, unchanged'))){ $p=Join-Path $b $e[0]; $g=$(if(Test-Path $p){ (Get-FileHash -Algorithm SHA256 -Path $p).Hash.ToLower() }else{ 'NOT-THERE' }); '   '+$e[0]+' is the file of '+$e[2]+': '+($g -eq $e[1]); if($g -ne $e[1]){ $bad+=$e[0]+' is not the file of '+$e[2] } }; foreach($n in @('config.json','bridge_key.pem','token.txt')){ $there=Test-Path (Join-Path $b $n); '   '+$n+' there: '+$there; if(-not $there){ $bad+=$n+' is not there' } }; try{ $k=Get-ScheduledTask -TaskName $tn -ErrorAction Stop; '   the task is there: True' }catch{ $k=$null; '   the task is there: False'; $bad+='the task '+$tn+' is not there (block W-TT20 writes it)' }; if($bad.Count){ foreach($x in $bad){ '   REFUSED: '+$x }; '-- 4 NOTHING WAS CHANGED, NOTHING WAS STARTED: THE SERVICE IS NOT RUNNING --' } else { '-- 4 the task, as it is (this block does not change it) --'; try{ $ka=@((Get-ScheduledTask -TaskName $tn -ErrorAction Stop).Actions)[0]; '   it runs: '+$ka.Execute+' '+$ka.Arguments+'   in: '+$ka.WorkingDirectory }catch{ '   NOT READ: '+$_.Exception.Message }; '-- 5 the service is started by its task; its words are read from its log files (up to 60 s) --'; $lf=@{}; foreach($f in @('supervisor.log','worker_1.log')){ $lp=Join-Path $b ('logs\'+$f); $lf[$f]=$(if(Test-Path $lp){ @(Get-Content -Path $lp -ErrorAction SilentlyContinue).Count }else{ 0 }) }; function Fresh($f){ $lp=Join-Path $b ('logs\'+$f); if(Test-Path $lp){ $all=@(Get-Content -Path $lp -ErrorAction SilentlyContinue); if($all.Count -ge $lf[$f]){ @($all | Select-Object -Skip $lf[$f]) }else{ $all } }else{ @() } }; try{ Start-ScheduledTask -TaskName $tn -ErrorAction Stop; '   the task was asked to start' }catch{ '   NOT STARTED: '+$_.Exception.Message }; $n=0; $seen=$false; while($n -lt 20 -and -not $seen){ Start-Sleep -Seconds 3; $n++; $seen=[bool](@(Fresh 'worker_1.log') -match ': connected') }; '   service processes running: '+(Svc).Count+' (2 is correct: the service and one worker)'; foreach($f in @('supervisor.log','worker_1.log')){ $nl=@(Fresh $f); '   -- '+$f+': '+$nl.Count+' new lines since the start; the last 6 --'; $nl | Select-Object -Last 6 | ForEach-Object { '   '+$(if($_.Length -gt 200){ $_.Substring(0,200) }else{ $_ }) } }; '   the service names its version: '+$(if(@(Fresh 'supervisor.log') -match 'bridge 1\.1\.0 starting'){ '1.1.0' }else{ 'NOT SEEN in the new lines' }); '   the worker said connected: '+$seen } }; "== W-TT24 done =="
```

## HIS FIRST W-TT24 PASTE: REFUSED, THE SERVICE STILL RAN (filed 2026-12-31 22:46 UTC)

Word for word, after the block's own heading line:

```
2026-12-31 22:46:20 UTC (this box)
-- 1 this box and the task, as they are --
   Windows started: 2026-12-30 13:37:34 UTC
   the task last ran: 12/30/2026 16:42:20 (this box's clock)   its result code: 267009 (267009 = it is running, 0 = it ended well, 267011 = it never ran)
   service processes running: 2 (0 is correct)
   REFUSED: the service still runs. Open Task Scheduler, choose the task SignalMesh TT Bridge, press End, wait 10 s, then paste this block again.
-- 2 NOTHING WAS FETCHED, NOTHING WAS CHANGED, NOTHING WAS STARTED --
== W-TT24 done ==
```

Read back: the task was not ended before the paste; the block refused as built. Nothing was fetched, written or
started; the service (2 processes, running since 30 Dec 16:42 by the box's clock) still runs v1.0.1. The block ran
on his real PowerShell without an error up to the refusal (part 1 is now SEEN on real Windows; parts 2 to 5 are
not). He was given the clicks for the End, one by one, and asked to paste the same block again.

## HIS SECOND W-TT24 PASTE: SERVICE v1.1.0 RUNS ON THE WINDOWS BOX, CONNECTED (filed 2026-12-31 22:55 UTC)

Word for word, after the block's own heading line:

```
2026-12-31 22:54:00 UTC (this box)
-- 1 this box and the task, as they are --
   Windows started: 2026-12-30 13:37:34 UTC
   the task last ran: 12/30/2026 16:42:20 (this box's clock)   its result code: 267014 (267009 = it is running, 0 = it ended well, 267011 = it never ran)
   service processes running: 0 (0 is correct)
-- 2 the file: fetched beside the folder first, put in place only when it matches three ways --
   tt_bridge_core.py   85122 bytes   sha256 c37851c3f8f9...   MATCH
   the file that was there is kept beside it as tt_bridge_core.before-1.1.0.txt (the way back)
   it matches: in place in C:\SignalMeshTerminal\bridge
-- 3 what is there now --
   python: C:\Program Files\Python311\python.exe
   tt_bridge_core.py is the file of 5.317: True
   tt_bridge.py is the file of 5.309, unchanged: True
   config.json there: True
   bridge_key.pem there: True
   token.txt there: True
   the task is there: True
-- 4 the task, as it is (this block does not change it) --
   it runs: powershell.exe -NoProfile -WindowStyle Hidden -Command "& 'C:\Program Files\Python311\python.exe' tt_bridge.py run"   in: C:\SignalMeshTerminal\bridge
-- 5 the service is started by its task; its words are read from its log files (up to 60 s) --
   the task was asked to start
   service processes running: 2 (2 is correct: the service and one worker)
   -- supervisor.log: 3 new lines since the start; the last 6 --
   2026-12-31 23:54:08,581 INFO tt_bridge SignalMesh TT bridge 1.1.0 starting. Key fingerprint: 3da0 8589 f98c 2dad 1fa3 1b39 0167 2838
   2026-12-31 23:54:11,628 INFO tt_bridge hello: bridge windows-box-1, key confirmed
   2026-12-31 23:54:11,770 INFO tt_bridge account 1: worker started (credential revision 1)
   -- worker_1.log: 1 new lines since the start; the last 6 --
   2026-12-31 23:54:18,059 INFO tt_bridge.worker account 1: connected
   the service names its version: 1.1.0
   the worker said connected: True
== W-TT24 done ==
```

Read back:
- **The End from Task Scheduler worked** (first time SEEN on his box): 0 service processes, the task's result code
  267014. The block's legend does not name that code; by Windows' own table it is "the last run was ended by the
  user". That is this window's reading from memory, not printed by the box.
- **The file of v1.1.0 is in place** (85122 bytes, `c37851c3f8f9`, the three hashes agreed) and the file that was
  there is kept as `tt_bridge_core.before-1.1.0.txt`. `tt_bridge.py` unchanged. The task was not changed.
- **The service says `1.1.0 starting`, the platform confirmed its key, the worker of account 1 said `connected`** 10
  seconds after the start. The log's clock (23:54) is the box's own, one hour ahead of UTC (22:54 on the first line).
  **v1.1.0 has now run beside a real MetaTrader up to "connected".** The service was down from his End (between
  22:46 and 22:54 UTC) to 22:54:18 UTC.
- The whole block has now run on real Windows PowerShell without an error (the version of PowerShell: NOT SEEN).
- **NOT SEEN:** a small message arriving at the platform (`rows in tt_live`), the chart moving four times a second on
  his page, the depth of market, an order sent through v1.1.0, and the service's log after its first 10 seconds.

## HIS SCREENSHOT OF THE PAGE AFTER W-TT24 AND HIS WORDS "Now market quite only crypto" (filed 2026-12-31 22:59 UTC)

A screenshot of `/trading-terminal` (BTCUSD, M5), with the words: "Now market quite only crypto".

Read from the picture:
- Account "IC Markets EU 52901228", DEMO, the pill LIVE, "AS OF 0 s ago". Foot of the chart: "bars as of 1 s ago ·
  newest quote 00:58:24 server · UTC 22:58:23 · this computer 23:58:23". So 4 minutes after the start of v1.1.0 the
  page is fed and fresh.
- Market Watch: the crypto rows show an age of 0 s to 24 s; metals, forex, indices and stock rows show a dash for
  the age. His reading "the market is quiet, only crypto" fits (the evening of 31 Dec). Whether those markets are
  closed for the holiday is not printed on the page: NOT KNOWN from the picture.
- **Depth of market, now known for one symbol:** the DoM tab says "The broker's terminal gave no depth of market for
  BTCUSD." Other symbols: NOT SEEN.
- One open position (XAUUSD BUY 0.02, comment `v18-pinetrust-B`): the v18 bot's, on its demo account. Not this
  window's and not touched.
- **A still picture cannot show whether the chart moves smoothly.** That, and the small messages arriving at the
  platform (`rows in tt_live`), stay NOT SEEN. He was asked to say it in words.

## HIS WORDS "need time 2-3 day ... so now go for next" AND RELEASE 5.319, A DRAFT (filed 2026-12-31 23:17 UTC)

Word for word: "need time 2-3 day for understand chart is smooth so now go for next. Still owed: one S0 paste after
23:25 UTC for tonight's backup, and which step of connecting a new account is hard for you." (The second sentence is
this window's own line, quoted back by him.)

Read back:
- The chart's smoothness after W-TT24: his answer comes in 2 to 3 days. Until then NOT SEEN, and nothing is changed
  in the chart.
- "go for next" is read as: go on with the two things named. The S0 paste is his to run (asked again with this
  answer). The easy way to connect an account is this window's to do, and he did not say which step is hard.
- So the way was TRIED first, on a stand (the real page, the real service v1.1.0, the repository's made-up
  MetaTrader; the stand's copy of the made-up broker was changed to take any login and to refuse the password
  "wrong", nothing in the repository). Found: the form works; two accounts connect side by side; a second account
  needs no Windows step. Found clumsy: seven fields side by side; after Connect only "watch the Connection column";
  no way to the form from the terminal but a small link. Those three were changed: release 5.319 (CHANGELOG).
- One fault of this window in its own first draft, found by the stand before any commit: a tick beside "The broker
  says this account is NOT KNOWN". Fixed; a test holds it.
- The stand's processes (platform, service, workers) were started by this window and are stopped.

## BLOCK U30 — Linux box, update to 5.319 (filed 2026-12-31 23:17 UTC; NOT handed: 5.319 is a draft; it needs his "merge" and an S0 paste of the same hour)

U29 word for word but: the version it accepts (5.318 or 5.319) and requires (5.319), its heading, and its page line,
which now also reads two facts of 5.319 from the build (`function connectSteps(a)` in `accounts.html`;
`/accounts#connect` in `_tt_panels.js`). It RESTARTS app and sweeper. No table, no row, no switch, no file of the
Windows box. Tried on the stand-in (made-up `docker`, `git`, `sleep`, `curl`; the real tree's Python on the stand's
database): running 5.318 and running 5.319 go to `== U30 done ==`; running 5.317, another branch, a failed pull, a
failed build stop with nothing started.
Correct: `app 5.319  sweeper 5.319`; `tables: 10 of 10`; both switches as he left them; the page line with seven
`True`; six pages `302`; `tt-bridge-core.py c37851c3f8f9`; `40 of 40 equal`; Traceback 0 and 0; the door line `401`;
`== U30 done ==`.
What it hides: the lines of part 2 are cut at 520 characters and only the last 30 are shown; Traceback is a count;
the door line is a number only.

```bash
cd /srv/brotherbot && echo "== U30: update the box to 5.319 (RESTARTS app and sweeper; cryptohunter and stockhunter are not touched; the two switches of the Trading Terminal are not changed; NO table and NO row is touched; NO file for the Windows box changes; NO Python of the platform changes; new on the Account Manager page: three fields to connect an account, and its steps shown after Connect) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.318" ] || [ "$v" = "5.319" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.319"' app/version.py && grep -qF 'pip install --no-cache-dir --require-hashes -r requirements.lock' Dockerfile && echo "requirements.lock: $(grep -c '==' requirements.lock) packages at one version each; the image installs these and no other" && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --" ; docker compose exec -T app python -c $'import urllib.request, urllib.error\nfrom sqlalchemy import func, inspect\nfrom app.database import SessionLocal, engine\nfrom app.models.tt import TTAccount, TTBridge, TTCommand\nfrom app.services.tt import core\nnames = sorted(t for t in inspect(engine).get_table_names() if t.startswith("tt_"))\nprint("  tables:", len(names), "of 10 |", " ".join(names))\ndb = SessionLocal()\ntry:\n    f = core.flags(db)\n    print("  switches: trading_terminal", "ON" if f["module"] else "OFF", "| trading_terminal_execution", "ON" if f["execution"] else "OFF", "| an update changes neither: each stands as it was last clicked")\n    print("  rows: execution services", db.query(func.count(TTBridge.id)).scalar(), "| accounts", db.query(func.count(TTAccount.id)).scalar(), "| commands", db.query(func.count(TTCommand.id)).scalar())\n    import os, app as A\n    d = os.path.join(os.path.dirname(A.__file__), "templates", "dash", "tt")\n    def has(name, text):\n        try:\n            return text in open(os.path.join(d, name), encoding="utf-8").read()\n        except Exception as e:\n            return type(e).__name__\n    print("  the pages of 5.319 in this build: the steps after Connect", has("accounts.html", "function connectSteps(a)"), "| the way from the account chooser to the form", has("_tt_panels.js", "/accounts#connect"), "| the SignalMesh tab that reads the main Terminal", has("_tt_side.js", "function smLoad(force)"), "| its three boxes on the page", has("terminal.html", "sm-decision-box"), "| the live end of the chart", has("_tt_chart.js", "function liveApply(d)"), "| the side panel", has("_tt_side.js", "function sideInit()"), "| the SignalMesh rule still there", has("_tt_indicators.js", "signalmesh: function (b, tfSec, off)"))\n    from app.services.tt import live\n    from app.models.tt import TTLive\n    print("  the chart\'s small messages: the pace the service is told", live.TICK_S, "s | a small message counts as live for", live.LIVE_FRESH_S, "s | rows in tt_live:", db.query(func.count(TTLive.account_id)).scalar(), "(a row is written only while a browser has a chart open AND the Windows service is 1.1.0; until then the chart moves about once a second, by the state message)")\n    from datetime import datetime, timezone\n    from app.services.tt import news\n    accs = db.query(TTAccount).all()\n    print("  the broker clock: rows the page is given for the last 45 days", news.clock_offsets(datetime.now(timezone.utc)), "| accounts whose clock is known:", sum(1 for a in accs if news.clock_known(a)), "of", len(accs))\n    from app.services.tt import watch\n    from app.models.tt import TTState\n    every = set()\n    for s in db.query(TTState).all():\n        every |= set(str(x) for x in (s.all_symbols or []))\n    near = sorted(x for x in every if x.upper().startswith(("DXY", "VIX", "USDX")))\n    print("  dated contracts: the broker lists", len(every), "names | of the dollar index and the VIX:", " ".join(near) if near else "none (or the service has not sent its list since its last login)", "| the Market Watch would name DXY ->", watch.broker_name("DXY", every), "| VIX ->", watch.broker_name("VIX", every))\n    sp = {}\n    for s in db.query(TTState).all():\n        sp.update(s.symbols or {})\n    fold = sorted(set(str(v.get("path") or "").rpartition(chr(92))[0] for v in sp.values() if isinstance(v, dict)) - {""})\n    print("  Market Watch groups: the service sent the rules of", len(sp), "symbols |", sum(1 for v in sp.values() if isinstance(v, dict) and v.get("path")), "of them with a folder of the broker | folders:", " ; ".join(fold) if fold else "none")\nfinally:\n    db.close()\nclass N(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\no = urllib.request.build_opener(N)\nout = []\nfor p in ("/trading-terminal", "/trading-terminal/accounts", "/trading-terminal/strategies", "/trading-terminal/state.json", "/trading-terminal/news.json", "/trading-terminal/live.json"):\n    try:\n        c = o.open("http://127.0.0.1:8000" + p, timeout=15).status\n    except urllib.error.HTTPError as e:\n        c = e.code\n    except Exception as e:\n        c = type(e).__name__\n    out.append(p + " " + str(c))\nprint("  without a login (302 or 303 = sent to the login page; 404 = the route is not there):", " | ".join(out))\ndl = []\nfor n in ("tt-accept.py", "tt-bridge.py", "tt-bridge-core.py", "tt-fake-mt5.py", "tt-requirements.txt"):\n    try:\n        h = o.open("http://127.0.0.1:8000/downloads/" + n + ".sha256", timeout=15).read().decode().strip()\n    except Exception as e:\n        h = type(e).__name__\n    dl.append(n + " " + (h[:12] if len(h) == 64 else "NOT SERVED (" + h[:20] + ")"))\nprint("  files for the Windows box, each with its hash:", " | ".join(dl))\nimport fastapi, starlette\nfrom importlib import metadata\nlock, err = {}, ""\ntry:\n    for l in open("/srv/brotherbot/requirements.lock", encoding="utf-8"):\n        if "==" in l and l[:1].isalnum():\n            n, v = l.split()[0].split("==")\n            lock[n] = v\nexcept Exception as e:\n    err = type(e).__name__\nbad = []\nfor n, v in sorted(lock.items()):\n    try:\n        h = metadata.version(n)\n    except Exception:\n        h = "NOT INSTALLED"\n    if h != v:\n        bad.append(n + " " + h + " (lock " + v + ")")\nprint("  packages of this build against requirements.lock:", ("the lock could not be read: " + err) if not lock else str(len(lock) - len(bad)) + " of " + str(len(lock)) + " equal", "| differ: " + ", ".join(bad)[:260] if bad else "| none differs" if lock else "", "| running: fastapi", fastapi.__version__, "starlette", starlette.__version__)' < /dev/null 2>&1 | cut -c1-520 | tail -n 30 ; echo "Traceback lines since the restart: app $(docker compose logs --since 6m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 6m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "the main Terminal's data door, asked from this box WITHOUT a login (401 = it is there and wants the login; anything else = read it before believing the tab): $(curl -s -o /dev/null -m 15 -w '%{http_code}' https://app.signalmesh.dev/terminal/api/terminal/early-move < /dev/null 2>/dev/null)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== U30 done ==" ; }
```

## HIS S0 PASTE OF 31 DEC 2026, 23:21 UTC: TONIGHT'S BACKUP ENDED OK (filed 2026-12-31 23:29 UTC)

Word for word:

```
== S0: the live state a new window starts from (READ-ONLY) ==
box clock 2026-12-31 23:21:18 UTC
branch claude/quirky-davinci-8wvfxd  head 073d418
app 5.318  sweeper 5.318
-- 1 the containers --
app  Up 50 minutes (healthy)
cryptohunter  Up 35 hours
db  Up 35 hours (healthy)
redis  Up 35 hours
stockhunter  Up 35 hours
sweeper  Up 50 minutes
-- 2 the platform's watchers that are not GREEN --
shared_signal_ids · AMBER · 12-31 23:19 UTC · last 7 days: 6 sender id(s) named more than one signal, each kept as its own row (identity-v1: one signal = arm + id + symbol) · e.g. PB-SELL-20261228194500, PB-SELL-20261230143000, SS-SELL-2026122810
candle_freshness · RED · 12-31 23:19 UTC · no 15m candles: GER40 5h · retired: US10Y (retired 2026-08-27 20:58 UTC)
mt5_outside_witness · RED · 12-31 23:19 UTC · DIFFERENCES FOUND — MT5 52834417: DIFFERENCES FOUND — DIFFERENCES FOUND: 3 of 310 series differ · 310 series (307 MATCH, 3 DIFFERENCES, 0 NOT COMPARED), 264456 bars compared, 264453 identical, MISSING
watcher rows: 20   GREEN 17   newest run 12-31 23:19 UTC
-- 3 the newest three comparisons of MT5 against the platform --
received (UTC) | login | series | differ | compared | missing | extra | different | shifted | clock
12-31 02:21 | 52834417 | 310 | 3 | 264456 | 0 | 0 | 3 | 0 | AGREE
12-30 02:21 | 52834417 | 310 | 2 | 264740 | 0 | 0 | 2 | 0 | AGREE
12-29 02:20 | 52834417 | 310 | 3 | 265088 | 0 | 0 | 10 | 0 | AGREE
-- 4 the nightly backup and its off-server receipt --
last backup: file brotherbot-20261231-2222.dump  bytes 1430581997  ok True  finished 2026-12-31T22:41:55Z  reason
off-server receipt: file brotherbot-20261231-2222.dump  host VMI3230873  at 2026-12-31T23:20:13Z
  the receipt names the last backup: True   same sha256: True
-- 5 the last 24 hours --
Traceback lines: app 0  sweeper 0
disk: 106G free of 193G, 46% used
== S0 done ==
```

Read back:
- **Tonight's backup: `brotherbot-20261231-2222.dump`, `ok True`, finished 22:41:55 UTC, 1,430,581,997 bytes** (last
  night 1,411,798,537). The restart of U29 was 50 minutes before 23:21, so at about 22:31: INSIDE the backup's run
  (22:22 to 22:41). The backup ended ok all the same. "ok" is the backup's own record; a restore of this file was
  not tried.
- **The off-server receipt names the same file, same sha256, at 23:20:13 UTC.** This closes "backup of 31 Dec NOT
  SEEN".
- **`sweep_cadence` is GREEN again** (it is not in the list; 17 of 20 GREEN, as at 21:32). The AMBER of 22:21 was one
  sweep of 183 s, 36 minutes after a restart; why that one was slow stays NOT KNOWN.
- The three rows that are not GREEN are the three of 21:32, word for word. App and sweeper 5.318, head `073d418`,
  Traceback 0 / 0, disk 106G free.
- It is NOT an S0 for U30: 5.319 is a draft, and U30 waits for his "merge" and an S0 of that hour.

## THE FULL SUITE FOR 5.319 (filed 2026-12-31 23:29 UTC)

One `pytest -q` process, a clean Python holding exactly `requirements.lock`, after `rm -f .env test_brotherbot.db`,
ended 31 Dec 2026 23:29 UTC: **4038 passed, 0 failed, 50 skipped** (616 s). Run on the tree committed as `76fc6a5`;
nothing in the tree changed while it ran (his S0 paste above was filed after it ended). 4016 of 5.318 plus the 22 of
`tests/test_tt_connect_5319.py`.

## HIS WORDS "Udate this problem sir. Can you add this to this terminal ?" WITH THE MAIN TERMINAL'S LIST OF STUDIES (filed 2026-12-31 23:34 UTC)

Word for word: "Udate this problem sir. Can you add this to this terminal ?" and under it the main Terminal's menu:
Smart Money (all parts + plan); under "US indices" Strategy 6 (US index open) and Strategy 7 (Sweep + iFVG); under
"Pattern studies" Fibonacci extension, Anchored VWAP, Wolfe wave, Elliott wave, Volume profile, Swing setups, ZigZag,
Strategy 1 to 5, Strategy 5 v2, ONH / ONL.

Read back, and what was found by READING the main Terminal's repository (`DESKTOPINTERFACE`, branch
`claude/vibrant-albattani-kxhfwv`, head `ae89d33`; nothing there was changed):
- **"Udate this problem" is NOT read as "merge".** It may mean "update the box with 5.319", but his rule is "merge
  only when I write merge". Nothing was merged. He was told the word that does it.
- The list is `PATTERN_STUDIES` of `web/src/patterns.ts` (16 studies) plus Smart Money. **All of it is calculated on
  the main Terminal's server** (`adapter/signalmesh_terminal/studies.py` 613 lines, `strategies.py` 1077, `smc.py`
  398, with swing setups, zigzag, fib plan, overnight) and comes out of TWO data doors: `/api/terminal/studies?symbol=
  &tf=` and `/api/terminal/smc?symbol=&tf=`. They are of the same kind as the three doors the tab of 5.318 reads.
- So it CAN be added without calculating anything a second time: the browser reads those two doors for the chart's
  asset and timeframe. What would have to be written here is the SHOWING (the main Terminal's own is about 870 lines:
  `patterns.ts` 392, `PatternReport.tsx` 239, `smc.ts` 237).
- Limits found: the studies are made from SignalMesh's stored CLOSED bars, not from this broker's live bars (the
  answer names the source of its candles; for which assets that source is another market than this broker was NOT
  checked, and a first draft of this line said "Binance for crypto" without a witness: withdrawn); Smart Money exists on 5m and
  above only; Strategy 6 and 7 exist for US100 / US30 / US500 only; the times are UTC and the chart here runs on the
  broker's clock; every study is display only and by the Guard never goes into a ticket, Algo or an order.
- What the Trading Terminal draws by itself today (its own code, on the broker's bars): structure (HH/HL/LH/LL, BOS /
  CHoCH), FVG, order blocks, sweeps, S/R, ZigZag, VWAP, Supertrend, Bollinger, MACD, its own setups and plan. So
  ZigZag and parts of Smart Money would stand twice on one chart, from two different sets of bars, unless said apart.
- **NOT built.** It is a build of its own (the next release), and he asked a question, not an order by name. He was
  asked for the order.

## HIS PICTURE OF A METATRADER CHART AND "this ZigZag line not work as like mt5", AND RELEASE 5.320, A DRAFT (filed 2026-12-31 23:51 UTC)

Word for word, with one picture: "HH and HH this ZigZag line not work as like mt5 - zigzag colour line because this
one is my lovely indicator jus look. this picture sould be addtional so alwasyy show trade . this all indicator should
this terminal wishe not store candel sir."

The picture, read back: a MetaTrader chart, prices 3566 to 3589 (which symbol and timeframe: NOT SEEN, the picture
does not show them). On it: a line in two colours, blue up and red down, through the large turns; labels HH, HL, LH,
LL; "CHoCH ▲ R 3577.07", "CHoCH ▼ S 3574.09", "BREAK ▲ R 3581.31"; "QML SELL LIMIT SL 3581.90", "QML SELL LIMIT
3578.81", "QML SELL LIMIT TP1 3575.72"; "ASIA HIGH broken 3579.39", "NY LOW 3565.19", "VWAP 3563.68", "NEXT ▲"; rows
of dots and crosses; small up and down arrows; two band lines. In his hand, in red: circles round the top HH and round
two LL, "BUY" at the first LL, "TP / SELL" at a HH.

Read as three things:
1. the terminal's ZigZag line does not look like MetaTrader's "ZigZag Color" line, which he likes: make it so;
2. what the picture shows should be an ADDITIONAL study of the terminal that always shows the trade (entry, SL, TP);
3. every indicator should be calculated in this terminal on its own bars, not from stored candles. This answers the
   limit he was told an hour before ("the studies are made from SignalMesh's stored closed bars").
That 2 means his EA's picture is this window's reading.

Found by reading (nothing changed anywhere):
- The picture is his EA plus one MetaTrader indicator. His EA's repository (`NRTR_BOSS_LearningPanel.mq5`, private; it
  was attached to this session READ ONLY for this) holds `NRTR_QML_MetalScalper.mq5`, 10,342 lines: it writes HH / HL
  / LH / LL with `InpSwingStrength = 3`, the BREAK and CHoCH marks, the session levels, VWAP, "NEXT" and the QML plan.
  It draws NO ZigZag line. So the blue and red line is MetaTrader's own "ZigZag Color" example on the same chart.
- The terminal's ZigZag of 5.314 runs through every swing of `IND.sw.n` bars (3): many small legs. MetaTrader's takes
  the extreme of Depth 12 bars: few large legs. That is the difference he sees. It is not a fault of 5.314; it is
  another rule.
- Every study of the Trading Terminal is ALREADY calculated in the browser from the chart's bars, which are the
  broker's. Only the SignalMesh tab (5.318) and what he asked for an hour before read the main Terminal.

Built, release 5.320 (a draft): the study "ZigZag as MetaTrader draws it (ZigZag Color)", Depth 12 / Deviation 5 /
Backstep 3, blue up, red down, HH / LH / HL / LL at its turns, ON until switched off; the newest turn dashed with a
question mark and never called final. The CHANGELOG entry has the rest.

NOT built, and said to him:
- **A trade from the ZigZag.** "BUY at the LL" is known only after price has left the low; the line redraws its last
  point. No rule was invented.
- **His EA's picture as a study** and **the main Terminal's sixteen studies on the broker's bars.** Each its own
  release.

NOT SEEN: the line beside his MetaTrader chart (MetaTrader's file was not open here; the rule is the published one);
his page.

## BLOCK U31 — Linux box, update to 5.320 (filed 2026-12-31 23:51 UTC; NOT handed: 5.320 is a draft and he has not written "merge")

Takes the box from 5.318, 5.319 or 5.320 to 5.320. It is U30 with the version moved and two checks more in the page
line (nine `True`). It RESTARTS app and sweeper. Tried on the stand-in: good from 5.318, 5.319 and 5.320 (`== U31 done
==`, exit 0); from 5.317, from another branch, with a failed pull and with a failed build it stops with exit 1 and
starts nothing. Before it: an S0 paste of the same hour. U30 is not needed when U31 is run.

```
cd /srv/brotherbot && echo "== U31: update the box to 5.320 (RESTARTS app and sweeper; cryptohunter and stockhunter are not touched; the two switches of the Trading Terminal are not changed; NO table and NO row is touched; NO file for the Windows box changes; NO Python of the platform changes; new on the chart: the ZigZag as MetaTrader draws it; new on the Account Manager page: three fields to connect an account, and its steps shown after Connect) ==" && date -u "+%Y-%m-%d %H:%M:%S UTC" && [ "$(git rev-parse --abbrev-ref HEAD)" = "claude/quirky-davinci-8wvfxd" ] && v="$(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)" && echo "running app $v  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)   head before $(git rev-parse --short HEAD)" && { [ "$v" = "5.318" ] || [ "$v" = "5.319" ] || [ "$v" = "5.320" ] ; } && git pull --ff-only && grep -q 'VERSION = "5.320"' app/version.py && grep -qF 'pip install --no-cache-dir --require-hashes -r requirements.lock' Dockerfile && echo "requirements.lock: $(grep -c '==' requirements.lock) packages at one version each; the image installs these and no other" && docker compose build --no-cache app && docker compose build sweeper && docker compose up -d app sweeper && sleep 240 && echo "app $(docker compose exec -T app python -c 'import app; print(app.__version__)' < /dev/null)  sweeper $(docker compose exec -T sweeper python -c 'import app; print(app.__version__)' < /dev/null)  head $(git rev-parse --short HEAD)" && { echo "-- 1 the containers --" ; docker compose ps --format '{{.Service}}  {{.Status}}' < /dev/null 2>&1 | cut -c1-120 ; echo "-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --" ; docker compose exec -T app python -c $'import urllib.request, urllib.error\nfrom sqlalchemy import func, inspect\nfrom app.database import SessionLocal, engine\nfrom app.models.tt import TTAccount, TTBridge, TTCommand\nfrom app.services.tt import core\nnames = sorted(t for t in inspect(engine).get_table_names() if t.startswith("tt_"))\nprint("  tables:", len(names), "of 10 |", " ".join(names))\ndb = SessionLocal()\ntry:\n    f = core.flags(db)\n    print("  switches: trading_terminal", "ON" if f["module"] else "OFF", "| trading_terminal_execution", "ON" if f["execution"] else "OFF", "| an update changes neither: each stands as it was last clicked")\n    print("  rows: execution services", db.query(func.count(TTBridge.id)).scalar(), "| accounts", db.query(func.count(TTAccount.id)).scalar(), "| commands", db.query(func.count(TTCommand.id)).scalar())\n    import os, app as A\n    d = os.path.join(os.path.dirname(A.__file__), "templates", "dash", "tt")\n    def has(name, text):\n        try:\n            return text in open(os.path.join(d, name), encoding="utf-8").read()\n        except Exception as e:\n            return type(e).__name__\n    print("  the pages of 5.320 in this build: the ZigZag as MetaTrader draws it", has("_tt_indicators.js", "zigzagMT: function (b, depth, dev, back, point)"), "| its words under the chart", has("_tt_plan.js", "function zzmLegend()"), "| the steps after Connect", has("accounts.html", "function connectSteps(a)"), "| the way from the account chooser to the form", has("_tt_panels.js", "/accounts#connect"), "| the SignalMesh tab that reads the main Terminal", has("_tt_side.js", "function smLoad(force)"), "| its three boxes on the page", has("terminal.html", "sm-decision-box"), "| the live end of the chart", has("_tt_chart.js", "function liveApply(d)"), "| the side panel", has("_tt_side.js", "function sideInit()"), "| the SignalMesh rule still there", has("_tt_indicators.js", "signalmesh: function (b, tfSec, off)"))\n    from app.services.tt import live\n    from app.models.tt import TTLive\n    print("  the chart\'s small messages: the pace the service is told", live.TICK_S, "s | a small message counts as live for", live.LIVE_FRESH_S, "s | rows in tt_live:", db.query(func.count(TTLive.account_id)).scalar(), "(a row is written only while a browser has a chart open AND the Windows service is 1.1.0; until then the chart moves about once a second, by the state message)")\n    from datetime import datetime, timezone\n    from app.services.tt import news\n    accs = db.query(TTAccount).all()\n    print("  the broker clock: rows the page is given for the last 45 days", news.clock_offsets(datetime.now(timezone.utc)), "| accounts whose clock is known:", sum(1 for a in accs if news.clock_known(a)), "of", len(accs))\n    from app.services.tt import watch\n    from app.models.tt import TTState\n    every = set()\n    for s in db.query(TTState).all():\n        every |= set(str(x) for x in (s.all_symbols or []))\n    near = sorted(x for x in every if x.upper().startswith(("DXY", "VIX", "USDX")))\n    print("  dated contracts: the broker lists", len(every), "names | of the dollar index and the VIX:", " ".join(near) if near else "none (or the service has not sent its list since its last login)", "| the Market Watch would name DXY ->", watch.broker_name("DXY", every), "| VIX ->", watch.broker_name("VIX", every))\n    sp = {}\n    for s in db.query(TTState).all():\n        sp.update(s.symbols or {})\n    fold = sorted(set(str(v.get("path") or "").rpartition(chr(92))[0] for v in sp.values() if isinstance(v, dict)) - {""})\n    print("  Market Watch groups: the service sent the rules of", len(sp), "symbols |", sum(1 for v in sp.values() if isinstance(v, dict) and v.get("path")), "of them with a folder of the broker | folders:", " ; ".join(fold) if fold else "none")\nfinally:\n    db.close()\nclass N(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, *a, **k):\n        return None\no = urllib.request.build_opener(N)\nout = []\nfor p in ("/trading-terminal", "/trading-terminal/accounts", "/trading-terminal/strategies", "/trading-terminal/state.json", "/trading-terminal/news.json", "/trading-terminal/live.json"):\n    try:\n        c = o.open("http://127.0.0.1:8000" + p, timeout=15).status\n    except urllib.error.HTTPError as e:\n        c = e.code\n    except Exception as e:\n        c = type(e).__name__\n    out.append(p + " " + str(c))\nprint("  without a login (302 or 303 = sent to the login page; 404 = the route is not there):", " | ".join(out))\ndl = []\nfor n in ("tt-accept.py", "tt-bridge.py", "tt-bridge-core.py", "tt-fake-mt5.py", "tt-requirements.txt"):\n    try:\n        h = o.open("http://127.0.0.1:8000/downloads/" + n + ".sha256", timeout=15).read().decode().strip()\n    except Exception as e:\n        h = type(e).__name__\n    dl.append(n + " " + (h[:12] if len(h) == 64 else "NOT SERVED (" + h[:20] + ")"))\nprint("  files for the Windows box, each with its hash:", " | ".join(dl))\nimport fastapi, starlette\nfrom importlib import metadata\nlock, err = {}, ""\ntry:\n    for l in open("/srv/brotherbot/requirements.lock", encoding="utf-8"):\n        if "==" in l and l[:1].isalnum():\n            n, v = l.split()[0].split("==")\n            lock[n] = v\nexcept Exception as e:\n    err = type(e).__name__\nbad = []\nfor n, v in sorted(lock.items()):\n    try:\n        h = metadata.version(n)\n    except Exception:\n        h = "NOT INSTALLED"\n    if h != v:\n        bad.append(n + " " + h + " (lock " + v + ")")\nprint("  packages of this build against requirements.lock:", ("the lock could not be read: " + err) if not lock else str(len(lock) - len(bad)) + " of " + str(len(lock)) + " equal", "| differ: " + ", ".join(bad)[:260] if bad else "| none differs" if lock else "", "| running: fastapi", fastapi.__version__, "starlette", starlette.__version__)' < /dev/null 2>&1 | cut -c1-520 | tail -n 30 ; echo "Traceback lines since the restart: app $(docker compose logs --since 6m app 2>&1 < /dev/null | grep -acF Traceback)  sweeper $(docker compose logs --since 6m sweeper 2>&1 < /dev/null | grep -acF Traceback)" ; echo "the main Terminal's data door, asked from this box WITHOUT a login (401 = it is there and wants the login; anything else = read it before believing the tab): $(curl -s -o /dev/null -m 15 -w '%{http_code}' https://app.signalmesh.dev/terminal/api/terminal/early-move < /dev/null 2>/dev/null)" ; echo "disk: $(df -h / | tail -n 1 | awk '{print $4 " free of " $2 ", " $5 " used"}')" ; echo "== U31 done ==" ; }
```

## THE FULL SUITE FOR 5.320 (filed 2027-01-01 00:03 UTC)

One `pytest -q` process, a clean Python holding exactly `requirements.lock`, after `rm -f .env test_brotherbot.db`,
started 31 Dec 2026 23:52 UTC, ended 1 Jan 2027 00:02 UTC: **4053 passed, 0 failed, 50 skipped** (609 s). 4038 of
5.319 plus the 15 of `tests/test_tt_zigzag_5320.py`. Nothing in the tree changed while it ran; this section and one
sentence of the CHANGELOG were written after it ended.

## HIS WORD "Merge 248", AND WHY IT WAS NOT MERGED AT ONCE (filed 2027-01-01 00:18 UTC)

Word for word: "Merge 248". Witnessed before anything: pull request 248 open, a draft, head `0c1d1d5`, base
`claude/quirky-davinci-8wvfxd` at `073d418`, 15 files, mergeable; GitHub's own test run on the head still running.
- It was waited for. It ended 1 Jan 2027 00:16 UTC with **1 failed, 4051 passed, 51 skipped**:
  `tests/test_closed_candles.py::test_backtest_route_never_sees_forming_candle`, `assert '2027' in '2026-12-31'`.
- Root cause, found before any change: the test's "sanity" line compares the YEAR of the newest closed 15m bar with
  the year of a bar that opened one minute ago. The newest closed bar is 30 minutes old, so from 00:00 to 00:30 UTC on
  1 January the years differ. GitHub ran it at 00:05:52. Run here at 00:17:33 it failed the same way. The file is not
  in pull request 248 and was last changed at 5.142. The product's answer (the dataset ends 2026-12-31, before the
  forming bar) was right.
- This window's own full suite had passed because it started at 23:52 on 31 Dec and ran this test before midnight.
- Fixed in the test only: the line now asks that the two moments are at most two days apart; the strict check under
  it is unchanged. Red at 00:17:33, green at 00:17:46, both inside the same half hour. No test was skipped, switched
  off or set aside.
- Whether another test has a fault of this kind at another boundary of the calendar: NOT KNOWN.
- The full suite again, one process, a clean Python holding exactly `requirements.lock`, 1 Jan 2027 00:18 to 00:27
  UTC (so the corrected test ran inside the half hour in which it had failed): **4052 passed, 0 failed, 51 skipped.**
  One pass fewer and one skip more than at 23:52: `tests/test_honest_words.py` skips itself, in its own words, "under
  90 minutes into the UTC day". (Written 2027-01-01 00:28 UTC, after the run ended.)

## PULL REQUEST 248 MERGED ON HIS WORD (filed 2027-01-01 00:38 UTC)

After the corrected test was pushed (`def468b`), GitHub's own run on it ended in success (both jobs). Pull request
248 was then marked ready and merged at that commit: **1 Jan 2027 00:38:30 UTC, merge `82a8d60`**, into
`claude/quirky-davinci-8wvfxd`. Read back from the branch: `VERSION = "5.320"`; the merged tree equals the tested one.
It carries 5.319 (connect form), 5.320 (MetaTrader's ZigZag), the corrected test and the records.
**The box still runs 5.318.** Block S0 was handed to him; U31 is handed only after his S0 paste has been read.

## HIS S0 PASTE OF 1 JAN 2027, 00:42 UTC, READ BACK; U31 HANDED (filed 2027-01-01 00:43 UTC)

Word for word:

```
== S0: the live state a new window starts from (READ-ONLY) ==
box clock 2027-01-01 00:42:10 UTC
branch claude/quirky-davinci-8wvfxd  head 073d418
app 5.318  sweeper 5.318
-- 1 the containers --
app  Up 2 hours (healthy)
cryptohunter  Up 36 hours
db  Up 36 hours (healthy)
redis  Up 36 hours
stockhunter  Up 36 hours
sweeper  Up 2 hours
-- 2 the platform's watchers that are not GREEN --
shared_signal_ids · AMBER · 01-01 00:41 UTC · last 7 days: 6 sender id(s) named more than one signal, each kept as its own row (identity-v1: one signal = arm + id + symbol) · e.g. PB-SELL-20261228194500, PB-SELL-20261230143000, SS-SELL-2026122810
candle_freshness · RED · 01-01 00:41 UTC · no 15m candles: GER40 5h · retired: US10Y (retired 2026-08-27 20:58 UTC)
mt5_outside_witness · RED · 01-01 00:41 UTC · DIFFERENCES FOUND — MT5 52834417: DIFFERENCES FOUND — DIFFERENCES FOUND: 3 of 310 series differ · 310 series (307 MATCH, 3 DIFFERENCES, 0 NOT COMPARED), 264456 bars compared, 264453 identical, MISSING
watcher rows: 20   GREEN 17   newest run 01-01 00:41 UTC
-- 3 the newest three comparisons of MT5 against the platform --
received (UTC) | login | series | differ | compared | missing | extra | different | shifted | clock
12-31 02:21 | 52834417 | 310 | 3 | 264456 | 0 | 0 | 3 | 0 | AGREE
12-30 02:21 | 52834417 | 310 | 2 | 264740 | 0 | 0 | 2 | 0 | AGREE
12-29 02:20 | 52834417 | 310 | 3 | 265088 | 0 | 0 | 10 | 0 | AGREE
-- 4 the nightly backup and its off-server receipt --
last backup: file brotherbot-20261231-2222.dump  bytes 1430581997  ok True  finished 2026-12-31T22:41:55Z  reason
off-server receipt: file brotherbot-20261231-2222.dump  host VMI3230873  at 2026-12-31T23:20:13Z
  the receipt names the last backup: True   same sha256: True
-- 5 the last 24 hours --
Traceback lines: app 0  sweeper 0
disk: 106G free of 193G, 46% used
== S0 done ==
```

Read back: the branch U31 asks for, head `073d418` (the merge of 247; the pull will bring `82a8d60`), app and sweeper
5.318 (a version U31 accepts), every container Up, the same three rows not GREEN as at 23:21, the backup of 31 Dec ok
with its off-server copy, Traceback 0 / 0, disk 106G free. The nightly backup starts at 22:22 UTC: 00:42 is far from
it. "GER40 5h" reads 5 h at every paste since 09:18 on 31 Dec: the watcher's own words, not understood; NOT KNOWN why.

U31 was handed word for word from the filed line (8,338 characters, one line; the filed line, the copy in the merged
branch and the file tried on the stand-in are equal).

## HIS U31 PASTE: THE LINUX BOX RUNS 5.320 (filed 2027-01-01 00:51 UTC)

Pasted after his S0 of 00:42 UTC on 1 Jan 2027; the hour of the paste itself is not in it (it begins at the line
after the build, so the block's first lines, with its clock and "head before", were NOT pasted). Word for word:

```
app 5.320  sweeper 5.320  head 82a8d60
-- 1 the containers --
app  Up 4 minutes (healthy)
cryptohunter  Up 36 hours
db  Up 37 hours (healthy)
redis  Up 36 hours
stockhunter  Up 37 hours
sweeper  Up 4 minutes
-- 2 the Trading Terminal: its tables, its two switches, its pages (READ-ONLY) --
  tables: 10 of 10 | tt_accounts tt_bars tt_bridges tt_commands tt_deals tt_events tt_hist_orders tt_live tt_state tt_strategies
  switches: trading_terminal ON | trading_terminal_execution ON | an update changes neither: each stands as it was last clicked
  rows: execution services 1 | accounts 1 | commands 6
  the pages of 5.320 in this build: the ZigZag as MetaTrader draws it True | its words under the chart True | the steps after Connect True | the way from the account chooser to the form True | the SignalMesh tab that reads the main Terminal True | its three boxes on the page True | the live end of the chart True | the side panel True | the SignalMesh rule still there True
  the chart's small messages: the pace the service is told 0.25 s | a small message counts as live for 3.0 s | rows in tt_live: 1 (a row is written only while a browser has a chart open AND the Windows service is 1.1.0; until then the chart moves about once a second, by the state message)
  the broker clock: rows the page is given for the last 45 days [[None, 7200]] | accounts whose clock is known: 1 of 1
  dated contracts: the broker lists 7683 names | of the dollar index and the VIX: DXYZ.NYSE-24 DXY_H7 DXY_Z6 VIX_F7 | the Market Watch would name DXY -> DXY_H7 | VIX -> VIX_F7
  Market Watch groups: the service sent the rules of 31 symbols | 31 of them with a folder of the broker | folders: Bonds CFDs ; Commodities\Energies\Energies Spot ; Commodities\Metals ; Crypto ; Forex\Majors ; Forex\Minors ; Indices\Indices Futures ; Indices\Indices Spot\Major Spot Indices ; Stock CFD's\Nasdaq\24HR NAS
  without a login (302 or 303 = sent to the login page; 404 = the route is not there): /trading-terminal 302 | /trading-terminal/accounts 302 | /trading-terminal/strategies 302 | /trading-terminal/state.json 302 | /trading-terminal/news.json 302 | /trading-terminal/live.json 302
  files for the Windows box, each with its hash: tt-accept.py 0a46610acb13 | tt-bridge.py 01aad078bee7 | tt-bridge-core.py c37851c3f8f9 | tt-fake-mt5.py c4cf301ff761 | tt-requirements.txt 0c33071a62c6
  packages of this build against requirements.lock: 40 of 40 equal | none differs | running: fastapi 0.170.7 starlette 1.11.2
Traceback lines since the restart: app 0  sweeper 0
the main Terminal's data door, asked from this box WITHOUT a login (401 = it is there and wants the login; anything else = read it before believing the tab): 401
disk: 105G free of 193G, 46% used
== U31 done ==
```

Read back:
- **App 5.320, sweeper 5.320, head `82a8d60`**, both up 4 minutes; the other containers were not restarted.
- Tables 10 of 10; both switches ON as he left them; one service, one account, 6 commands: as at U29, nothing added.
- The page line: nine `True`. Six pages 302. The five files for the Windows box carry the hashes of U29
  (`tt-bridge-core.py c37851c3f8f9`): no file for the Windows box changed. 40 of 40 packages equal.
- Traceback 0 / 0 since the restart. The main Terminal's door 401. Disk 105G free.
- **NEW: `rows in tt_live: 1`.** At U29 it was 0. A row is written only when the Windows service v1.1.0 sends its
  small message while a browser has a chart open, so v1.1.0's small messages HAVE arrived at least once. How old the
  row is, and how often they arrive: NOT SEEN (the block prints a count only).
- NOT SEEN: the ZigZag and the connect form on his page; the line beside his MetaTrader chart.

## HIS WORDS "No need sir. If you have any better plan then can do ..." (filed 2027-01-01 11:14 UTC)

Word for word, in answer to "Shall I build your EA's QML plan (entry, SL, TP) into the Trading Terminal next?": "No
need sir. If you have any better plan then can do .also tell some advice how can i trade 2027 and fix login issuse for
new account.  is that right"

Read as: (1) the EA's QML plan is NOT to be built into the terminal; (2) a better plan may be proposed; (3) he asks for
advice on how to trade in 2027; (4) "fix login issue for new account, is that right" is read as a QUESTION: was the
trouble with a new account's login fixed. That reading is this window's; it may be an order to fix a fault he met.

Answered:
- Nothing was built. No fault in the login of a new account was ever found: on the stand two accounts connected before
  5.319 was written; 5.319 made the form shorter and prints the broker's own answer. On his box the count of accounts
  is still 1 (his U31 paste), so no second account has been tried there. If he met a fault he was asked for the words
  the page printed under "Connect".
- The plan proposed: build nothing more for some days; look (the chart, the ZigZag beside MetaTrader, one second DEMO
  account through the new form), then decide by what was seen.
- The advice for 2027 was taken from his own record (the evidence lines of the system's constitution), said as HIS
  measured numbers of their dates, not measured again today, and with no promise of profit.

## HIS WORDS "have one big jobs that is investment plan so can you solve that or new window" (filed 2027-01-01 11:38 UTC)

Word for word: "have one big jobs that is investment plan so can you solve that or new window". Before it, also on 1
Jan: "New account connect only done no need again Execution services (bridges) create is it? last time you end tt
bridges in vps it also no problem is it". Answered to the second: yes to both (one service serves many accounts and
makes each account's MetaTrader folder from the template by itself, read in `tt_bridge.py`; the task he ended was
started again by W-TT24, his own paste); whether the service runs at this minute: NOT SEEN.

Answered to the first: a NEW WINDOW is advised. This window is long and was already summarised once; the investment
page belongs to Crypto Hunter, with its own handoff; and what he wants in the plan is NOT KNOWN and must be asked
before anything is designed. `docs/HANDOFF_2027-01-01_WINDOW.md` was written for that window and
`docs/START_HERE.md` points to it. Nothing was built.
