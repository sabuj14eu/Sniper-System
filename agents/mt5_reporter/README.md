# MT5 Reporter Agent

Windows-side agent that makes an MT5 account **live** in the Brother Bot
platform: balance/equity on the dashboard, open + closed trades in the
journal and analytics, VPS + executor stats on the VPS Monitor page.

It attaches **read-only** to the MT5 terminal already running on the VPS and
POSTs heartbeats to the platform API. It never sends orders and never needs
a trading password.

## Connecting an account (e.g. the v7 account 52834417) — full checklist

**In the platform (browser):**
1. Log in → **MT5 Accounts → Add account**. Enter: broker name, the server
   exactly as the terminal's login window shows it, login `52834417`, the
   **investor (read-only) password**, and a display name. This registers the
   account — it will show *offline* until heartbeats arrive.
2. Go to **API** → *Create key* with permission **read + heartbeat write**.
   Copy the `bb_...` key now (shown once).

**On the Windows VPS that runs that terminal:**
3. Install Python 3.10+ (tick "Add to PATH"), then:
   ```
   pip install MetaTrader5 requests psutil
   ```
4. Copy `mt5_reporter.py` to `C:\brotherbot\` and set the two settings
   (PowerShell, for a test run):
   ```powershell
   $env:BB_PLATFORM_URL = "https://app.yourdomain.com"
   $env:BB_API_KEY = "bb_paste_your_key"
   python C:\brotherbot\mt5_reporter.py
   ```
   Within a minute the account flips to **online** in the platform and the
   dashboard fills with real numbers.
5. Make it permanent with NSSM (same pattern as the executor services):
   ```
   nssm install BrotherBotReporter "C:\Python312\python.exe" "C:\brotherbot\mt5_reporter.py"
   nssm set BrotherBotReporter AppEnvironmentExtra ^
       BB_PLATFORM_URL=https://app.yourdomain.com BB_API_KEY=bb_xxx
   nssm set BrotherBotReporter AppRestartDelay 5000
   ```
   **v1.7.0 — tell the board which commit this file came from.** Write the
   sidecar next to the script at every deploy (the platform's
   `git_production_match` check stays UNKNOWN without it, and an absent
   commit is never guessed):
   ```
   git -C <platform checkout> rev-parse --short=12 HEAD     # on the box you copy FROM
   Set-Content C:\brotherbot\DEPLOYED_COMMIT <that hash>     # on the Windows VPS
   ```
   (or `BB_GIT_COMMIT=<hash>` in the service environment). The heartbeat also
   carries `file_sha256` of the running file, so a stale copy is visible even
   when the label is right.
   ```
   nssm start BrotherBotReporter
   ```

One VPS, one terminal, one reporter. For a second account (e.g. the v18
executor's 52901228), repeat on that machine with its own API key — API keys
belong to the platform user, so both accounts can live under one login.

## Dated contracts roll by themselves (v1.13.0)

`DXY_H7`, `VIX_F7` name ONE contract of a chain. When the broker moves on, the terminal either keeps the old
name with its last quote frozen (DXY_Z6, 11 Dec 2026: four days of Friday's bars, every log line clean) or
drops it (VIX_Z6, 14 Dec 2026: `symbol_select failed`). Since 1.13.0 the name in `BB_CANDLE_SYMBOLS` is a
STARTING POINT: the reporter moves forward along the chain on proof and never rewrites the setting. The
platform strips the contract code at its door, so every contract of a chain arrives as `DXY` / `VIX`.

- **Proof = two witnesses compared between two contracts:** the last tick AND the newest 1m bar of the
  current contract are both at least `BB_ROLL_LAG_S` (one hour) older than a later contract's. Both stamps are
  the terminal's own clock. Two contracts of one product stop together at a break or a weekend, so a closed
  market is never a roll. A name the terminal refuses is left for a later one that gives a tick and a 1m bar.
- **Twice in a row** before anything moves; at start a dated symbol is HELD (no bars) until its first
  confirmed answer, one to three cycles. **Forward only.** One witness alone, or the two disagreeing, decides
  nothing.
- **No proof, no move:** with nothing to compare against the configured name is pushed as before and the log
  says `ASSUMED`. The worst case is the behaviour of 1.12.1.
- **What you read in the log:** `contract DXY (setting DXY_H7, pushing DXY_H7): LIVE DXY_H7 — DXY_H7 and DXY_M7
  both trade ... [DXY_H7: tick ..., 1m bar ... | DXY_M7: ...]` once per change of answer; a roll is
  `CONTRACT ROLL DXY: DXY_H7 -> DXY_M7 — ...` and one line in `contract_rolls.log` beside the script.
- **What a roll does to the series (the same as the hand edit it replaces):** the newest 100 bars of every
  timeframe are re-sent from the new contract, so the price step between two contracts sits 100 bars back on
  each timeframe. `contract_rolls.log` is where a study finds the dates.
- **Side effect on the terminal:** the next three contracts of each chain are added to Market Watch (a quote
  must be asked for to be compared). Nothing else is changed; no order call exists in this file.
- `mt5_reporter.py backfill` and `mt5_compare.py` (1.1.2 and later) use the same rule once, so they read the contract the
  reporter pushes. Off switch: `BB_ROLL_AUTO=0`.

## Historical candle backfill (run once, then whenever you add symbols)

The live push only sends ~100 recent bars per cycle. For the Quant Lab
(backtester needs ≥200, real research wants 2,000–10,000+), run the one-shot
backfill on the VPS:

```powershell
$env:BB_CANDLE_SYMBOLS = "XAUUSD,XAGUSD,USTEC"   # EXACT names from MT5 Market Watch
$env:BB_BACKFILL_BARS = "10000"
python C:\brotherbot\mt5_reporter.py backfill
```

It requests up to BB_BACKFILL_BARS per symbol/timeframe from MT5 history and
pushes them in batches (validated + deduplicated server-side, provenance
recorded as `mt5:<login>`). If MT5 returns fewer bars than requested, raise
*Tools → Options → Charts → Max bars in chart* in the terminal and rerun.
Verify afterwards on **/admin/data** (candle counts + gaps).

## Comparing MT5 with the platform (`mt5_compare.py`, read-only)

`mt5_compare.py` sits in the same folder as `mt5_reporter.py` and imports it,
so it uses the reporter's own settings, key, MT5 path, per-bar time conversion
and closed-bar rule. It reads bars from the terminal, GETs the same bars from
the platform (`/api/v1/market/candles`) and compares them one by one: MISSING,
EXTRA, DIFFERENT (in points), SHIFTED (the same values a whole number of hours
away). A clock block compares the newest 1m bar with this machine's own clock.
It places nothing, selects no symbol, and by default sends nothing but GET. With `--report` (1.1.0) it also
sends ONE POST after the run, holding only its summary: versions and sha256 of the tool and the reporter, the
MT5 login, the window labels, the symbols and timeframes asked for, the counts of the SUMMARY block, the clock
status, the verdict and its sentence, the exit code, start and finish in UTC. No bar and no price leaves the box.

```powershell
python C:\brotherbot\mt5_compare.py --service BrotherBotReporter
python C:\brotherbot\mt5_compare.py --service BrotherBotReporter --from 2026-10-26 --to 2026-10-30 --tfs 15m,1h
```

`--service NAME` takes the `BB_*` settings of that NSSM service from the
registry into the process and prints their names only. Verdict: MATCH /
DIFFERENCES FOUND / NOT COMPARABLE; exit code 0 only for MATCH. The file's
docstring lists every MT5 call it makes and every rule it applies. It is
served, like the reporter, at `/downloads/mt5-compare.py` with its `.sha256`.

### Running it on the VPS (the terminal lives in Windows session 0)

A terminal that a service started runs in Windows **session 0**; a
remote-desktop PowerShell is session 1 or higher. An attach from another
session may start a SECOND copy of the terminal, so since 1.0.1 the tool
refuses it and names both sessions. Run it in session 0 with a one-shot
scheduled task under the service's own account. The account's password is
typed at the Windows prompt (`/RP *`), never into a command or a chat.

**W2 — fetch the tool, keep it only if its hash matches** (PowerShell, one line):

```powershell
$want='e75195d9685d10c1243382fc2df1da9e39f1b50a08237389dc32005e63ee9781'; $f='C:\brotherbot\mt5_compare.py'; Invoke-WebRequest https://app.signalmesh.dev/downloads/mt5-compare.py -OutFile "$f.new" -UseBasicParsing; $got=(Get-FileHash "$f.new" -Algorithm SHA256).Hash.ToLower(); if($got -eq $want){Move-Item -Force "$f.new" $f; "OK - tool saved, hash matches"}else{Remove-Item "$f.new"; "HASH DIFFERS - nothing saved: $got"}
```

**W3a — the short run** (three symbols, 1m + 1h, 100 bars). Four lines, one at a time:

```powershell
Set-Content -Encoding ASCII C:\brotherbot\compare_run.cmd 'set PYTHONIOENCODING=utf-8','"C:\Program Files\Python311\python.exe" C:\brotherbot\mt5_compare.py --service BrotherBotReporter --symbols XAUUSD,BTCUSD,EURUSD --tfs 1m,1h --bars 100 --no-named-windows > C:\brotherbot\compare_out.txt 2>&1'
```

```powershell
schtasks /Create /TN BBCompare /TR C:\brotherbot\compare_run.cmd /SC ONCE /ST 23:59 /RU Administrator /RP * /RL HIGHEST /F
```

```powershell
Remove-Item C:\brotherbot\compare_out.txt -ErrorAction SilentlyContinue; "== terminals before =="; Get-Process terminal64 | Select-Object Id,SessionId,Path | Format-Table -AutoSize; schtasks /Run /TN BBCompare; Start-Sleep 90; schtasks /Query /TN BBCompare /FO LIST | Select-String 'Status|Last Result'; Get-Content -Encoding UTF8 C:\brotherbot\compare_out.txt; "== terminals now =="; Get-Process terminal64 | Select-Object Id,SessionId,Path | Format-Table -AutoSize
```

```powershell
schtasks /Delete /TN BBCompare /F
```

The third line prints the whole result (`Status: Ready` means it has
finished; `Running` means wait and read `compare_out.txt` again). The
two terminal lists (before, now) must be the same. The fourth
line removes the task; leave it out until the last run of the day, and
change only the first line (the options) between runs.

## The standing check (`mt5_compare.py --report`, once a day)

Every other check on the platform's Engineering page compares the platform with itself, and a series that is
wrong everywhere by the same hour passes all of them. This is the one witness from outside: once a day the
comparison runs in session 0 and posts its SUMMARY to the platform (`POST /api/v1/heartbeat/compare-report`,
the reporter's own key, write scope). The Engineering check `mt5_outside_witness` reads the newest report of
each MT5 login: MATCH and fresh is green; DIFFERENCES FOUND is red with the counts; NOT COMPARABLE, a report
older than 26 hours (STALE), a tool file the platform does not serve, and a MATCH whose own counts disagree with
it are each their own amber line; no report ever is NEVER REPORTED, which is not green. The board judges only
reports sent with a key whose owner is an admin; any other is stored and said not to be judged.

It needs `mt5_compare.py` 1.1.1: fetch it first with **W2** above (the hash in W2 is 1.1.1's). The run is the
newest 300 closed bars of every symbol the reporter pushes, on the tool's default timeframes (1m, 15m, 1h, 4h,
1d), plus one rolling window of the seven whole UTC days before today. **NOT RUN anywhere yet: there is no
MetaTrader on Linux, and how long the 1m week takes on this box is NOT MEASURED.**

**D1 — write the run file** (PowerShell, one line):

```powershell
Set-Content -Encoding ASCII C:\brotherbot\compare_daily.cmd 'set PYTHONIOENCODING=utf-8','"C:\Program Files\Python311\python.exe" C:\brotherbot\mt5_compare.py --service BrotherBotReporter --bars 300 --no-named-windows --past-days 7 --report > C:\brotherbot\compare_daily.txt 2>&1'
```

**D2 — create the daily task** (the password is typed at the Windows prompt, never into the line):

```powershell
schtasks /Create /TN BBCompareDaily /TR C:\brotherbot\compare_daily.cmd /SC DAILY /ST 03:10 /RU Administrator /RP * /RL HIGHEST /F
```

**D3 — run it once now, so the first report does not wait for 03:10:**

```powershell
Remove-Item C:\brotherbot\compare_daily.txt -ErrorAction SilentlyContinue; "== terminals before =="; Get-Process terminal64 | Select-Object Id,SessionId,Path | Format-Table -AutoSize; schtasks /Run /TN BBCompareDaily
```

**D4 — read it** (wait while the first line says `Running`; paste this line again until it says `Ready`):

```powershell
schtasks /Query /TN BBCompareDaily /FO LIST | Select-String 'Status|Last Result|Next Run'; $b=Get-Content -Encoding UTF8 C:\brotherbot\compare_daily.txt; $b | Select-String '^mt5_compare|^READ-ONLY|WINDOW:|^series |^bars compared|CLOCK:|OVERALL VERDICT|NOT COMPARED|STOPPED|^report:|^exit code'; "shown from " + $b.Count + " lines; the per-series lines are NOT shown here"; "== terminals now =="; Get-Process terminal64 | Select-Object Id,SessionId,Path | Format-Table -AutoSize
```

Correct output: the first line reads `mt5_compare 1.1.1` with the sha256 of W2; `Status: Ready`; one
`== WINDOW: past 7 days ...` heading; one `series` line and one `bars compared` line; `CLOCK: AGREE`; one
`OVERALL VERDICT:` line; and after it **`report: STORED by the platform as #<number>`** ending
`this tool's file is the one the platform serves`. The two terminal lists (before, now) must be the same.
Then `/admin/engineering` shows the row `mt5_outside_witness` with that verdict within one sweep (or press
"Run checks now"). `report: NOT STORED (...)` names its reason; a report that is not stored leaves the board
at NEVER REPORTED or, after 26 hours, STALE. `NOT JUDGED by the Engineering board` at the end of the report
line means the reporter's key belongs to a user who is not an admin.

**The D4 line hides** every per-series line: it shows headings, the two summary lines, the clock, the verdict,
`NOT COMPARED` lines and the report line, and prints how many lines the file holds. On DIFFERENCES FOUND read
the whole file (`Get-Content -Encoding UTF8 C:\brotherbot\compare_daily.txt`): the offending bars are there
and nowhere else, the platform holds the counts only. A run by hand does not need `--report`; one that carries
it becomes that login's newest report and is what the board then shows. The task stays installed. To remove it:
`schtasks /Delete /TN BBCompareDaily /F` (the board then reads STALE after 26 hours, which is the truth).

## Filling holes (`mt5_fill.py`, dry run unless told otherwise; platform 5.284)

The reporter re-sends the newest 100 closed bars each cycle, so a silence longer than that leaves a hole.
`mt5_fill.py` reads MT5 and the platform as `mt5_compare.py` does and sends ONLY the bars the platform does
not hold, with `only_missing`: the platform stores a bar only where no row is held, so a held bar cannot be
changed by it. A hole is filled only when the stored series beside it equals MT5's on one side; holes among
bars of another contract are left and said so. It writes only when the clock witness says AGREE.

```
"C:\Program Files\Python311\python.exe" C:\brotherbot\mt5_fill.py --service BrotherBotReporter
"C:\Program Files\Python311\python.exe" C:\brotherbot\mt5_fill.py --service BrotherBotReporter --apply --yes
```

It imports `mt5_compare.py` from the same folder. Every filled bar is listed in `mt5_fill_<UTC>.csv`.
Run it through a scheduled task, like the comparison, so that it attaches in the terminal's Windows session.

## Repairing a past window (`mt5_repair.py`, dry run unless told otherwise)

In the weeks where the US and the EU clocks disagree, history written before
reporter 1.12 is stamped one hour late on 1m..30m and carries stray bars on
1h (CHANGELOG 5.244). `mt5_repair.py` reads the window from MT5 and asks the
platform to set its rows to exactly those bars. The platform archives every
row it changes or removes first; nothing is deleted for good.

It runs like the comparison: in Windows session 0, by a one-shot scheduled
task. **The window runs from clock change to clock change**, not Monday to
Friday:

| mismatch period | `--from` | `--to` |
|---|---|---|
| autumn 2026 | 2026-10-25 | 2026-11-01 |
| spring 2026 | 2026-03-08 | 2026-03-29 |
| autumn 2025 | 2025-10-26 | 2025-11-02 |
| spring 2025 | 2025-03-09 | 2025-03-30 |

**R1 — fetch the tool** (PowerShell, one line):

```powershell
$want='b9f95354125f754011fd11a6b1d1ca56542b0245f1c4c7e3ef12593e3085ffbf'; $f='C:\brotherbot\mt5_repair.py'; Invoke-WebRequest https://app.signalmesh.dev/downloads/mt5-repair.py -OutFile "$f.new" -UseBasicParsing; $got=(Get-FileHash "$f.new" -Algorithm SHA256).Hash.ToLower(); if($got -eq $want){Move-Item -Force "$f.new" $f; "OK - tool saved, hash matches"}else{Remove-Item "$f.new"; "HASH DIFFERS - nothing saved: $got"}
```

`mt5_repair.py` imports `mt5_compare.py` from the same folder: fetch BOTH (W2 for the comparison, 1.0.2
or newer) before a run. The read line below hides only the "nothing held by the platform" lines; every other
SKIPPED line and the `series ...` count line of each period must be read (5.244's line hid them all).

**R2 — the dry run of all four periods** (changes nothing). Three lines, one at a time:

```powershell
Set-Content -Encoding ASCII C:\brotherbot\repair_run.cmd 'set PYTHONIOENCODING=utf-8','set PY="C:\Program Files\Python311\python.exe" C:\brotherbot\mt5_repair.py --service BrotherBotReporter','%PY% --from 2026-10-25 --to 2026-11-01 > C:\brotherbot\repair_out.txt 2>&1','%PY% --from 2026-03-08 --to 2026-03-29 >> C:\brotherbot\repair_out.txt 2>&1','%PY% --from 2025-10-26 --to 2025-11-02 >> C:\brotherbot\repair_out.txt 2>&1','%PY% --from 2025-03-09 --to 2025-03-30 >> C:\brotherbot\repair_out.txt 2>&1'
```

```powershell
schtasks /Create /TN BBRepair /TR C:\brotherbot\repair_run.cmd /SC ONCE /ST 23:59 /RU Administrator /RP * /RL HIGHEST /F
```

```powershell
Remove-Item C:\brotherbot\repair_out.txt -ErrorAction SilentlyContinue; schtasks /Run /TN BBRepair
```

Read it (wait while the first line says `Running`):

```powershell
schtasks /Query /TN BBRepair /FO LIST | Select-String 'Status'; Get-Content -Encoding UTF8 C:\brotherbot\repair_out.txt | Select-String -NotMatch 'INFO broker UTC|nothing held by the platform'; Get-Process terminal64 | Select-Object Id,SessionId,Path | Format-Table -AutoSize
```

**R3 / R4 — the apply** is the same run file with
`--apply --yes --actor NAME --backup-file FILE` added to the `set PY=` line,
after a fresh backup on the Linux box (under six hours old; `FILE` is its
name inside `backups/`). Only on the owner's word, after R2 has been read.
To undo: `python -m scripts.quarantine_seed --restore <batch>` on the Linux
box (a dry run; it prints the apply line).

### The proof run (5.247) — after an apply, show that nothing is left to do

One line rewrites the run file as a DRY RUN of the four periods (into `repair_proof.txt`) followed by the
comparison on the same four windows and on 2-8 Nov 2026 (into `compare_proof.txt`), then starts the existing task
`BBRepair`. It refuses when the task is running (the run file was once rewritten under a running task), when the
task does not point at `repair_run.cmd`, and when either tool file is not the expected one. It writes nothing but
those three files.

```powershell
$r='b9f95354125f754011fd11a6b1d1ca56542b0245f1c4c7e3ef12593e3085ffbf'; $c='e75195d9685d10c1243382fc2df1da9e39f1b50a08237389dc32005e63ee9781'; $d='C:\brotherbot'; $t=(schtasks /Query /TN BBRepair /V /FO LIST 2>&1 | Out-String); $hr=(Get-FileHash "$d\mt5_repair.py" -Algorithm SHA256).Hash.ToLower(); $hc=(Get-FileHash "$d\mt5_compare.py" -Algorithm SHA256).Hash.ToLower(); if($t -notmatch 'repair_run\.cmd'){"STOPPED - the task BBRepair was not found, or it does not run repair_run.cmd. Nothing was written."}elseif($t -match '(?m)^Status:\s+Running'){"STOPPED - BBRepair is RUNNING now. Nothing was written. Wait, then paste this line again."}elseif($hr -ne $r -or $hc -ne $c){"STOPPED - a tool file is not the expected one. Nothing was written. repair $hr compare $hc"}else{$py='"C:\Program Files\Python311\python.exe" C:\brotherbot\'; $w=@('2026-10-25 --to 2026-11-01','2026-03-08 --to 2026-03-29','2025-10-26 --to 2025-11-02','2025-03-09 --to 2025-03-30'); $l=@('set PYTHONIOENCODING=utf-8'); foreach($x in $w){$l+=($py+'mt5_repair.py --service BrotherBotReporter --from '+$x+' >> C:\brotherbot\repair_proof.txt 2>&1')}; foreach($x in ($w+'2026-11-02 --to 2026-11-08')){$l+=($py+'mt5_compare.py --service BrotherBotReporter --tfs 1m,5m,15m,30m,1h --from '+$x+' >> C:\brotherbot\compare_proof.txt 2>&1')}; Remove-Item "$d\repair_proof.txt","$d\compare_proof.txt" -ErrorAction SilentlyContinue; Set-Content -Encoding ASCII "$d\repair_run.cmd" $l; "== the run file now reads: 4 repair lines, 5 compare lines, none with --apply =="; Get-Content "$d\repair_run.cmd"; if((Get-Content "$d\repair_run.cmd" | Out-String) -match '--apply'){"STOPPED - the word --apply is in the run file. NOT started."}else{schtasks /Run /TN BBRepair}}
```

Read it (wait while the first line says `Running`; the nine runs take a while):

```powershell
$d='C:\brotherbot'; schtasks /Query /TN BBRepair /FO LIST | Select-String 'Status'; "== REPAIR PROOF: every line except the per-series lines that end ALREADY EQUAL and the nothing-held lines =="; $a=Get-Content -Encoding UTF8 "$d\repair_proof.txt"; $a | Select-String -NotMatch 'ALREADY EQUAL|nothing held by the platform|INFO broker UTC'; "hidden by this line: ALREADY EQUAL " + @($a | Select-String 'ALREADY EQUAL').Count + ", nothing held " + @($a | Select-String 'nothing held by the platform').Count + ", INFO broker UTC " + @($a | Select-String 'INFO broker UTC').Count + ", of " + $a.Count + " lines"; "== COMPARE PROOF: window headings, summaries, verdicts, NOT COMPARED =="; $b=Get-Content -Encoding UTF8 "$d\compare_proof.txt"; $b | Select-String 'WINDOW:|^series |^bars compared|OVERALL VERDICT|NOT COMPARED|STOPPED|CLOCK'; "shown from " + $b.Count + " lines; the per-series lines are NOT shown here"; Get-Process terminal64 | Select-Object Id,SessionId,Path | Format-Table -AutoSize
```

Proof: four `rows:` lines reading `overwrite 0`, `insert 0`, `remove 0`; four `VERDICT: DRY RUN COMPLETE`; no
`REFUSED`. Then five `OVERALL VERDICT` lines from the comparison. **The read line hides** the per-series lines
ending `ALREADY EQUAL`, the `nothing held by the platform` lines and `INFO broker UTC`, and prints how many of
each; of the comparison it shows only headings, summaries, verdicts and `NOT COMPARED` lines. **A dry run of zeros
does not cover** a series the tool SKIPPED (short MT5 history) nor a DOUBLED STAMP (mt5_repair 1.0.2: one UTC time shared by two MT5 bars in a clock-change hour; the bar
with the later server stamp is sent, the line names it): those lines are shown, and each is a series or stamp
that stays unproven. (1.0.1 narrowed the whole clock-change day away instead; a NARROWED line means an old tool.)

## Calendar ACTUALS from MT5 (`mql5/BBCalendarExport.mq5` + `mt5_calendar_push.py`)

The news feed never carries the released ACTUAL. The MetaTrader5 Python package has no calendar API; MQL5 has.
So two small pieces: an MQL5 **Service** writes the terminal's own calendar to a CSV, and a Python tool posts
that CSV to `POST /api/v1/calendar/mt5-actuals` with the reporter's key. The MQL5 file holds no secret, makes no
web request and calls no trade function. The platform stores the values BESIDE the feed (table
`mt5_calendar_values`, append-only) and adds NEW keys to `GET /api/v1/news/calendar` (`mt5_actual` on a matched
event, `mt5_events` for values it could not match with certainty, `mt5` for the state). No gate reads them.

**NOT COMPILED, NOT RUN on MT5 anywhere yet** (no MetaEditor on the box that wrote it). Why a Service, not a
script: it needs no chart and starts with the terminal. Whether the calendar functions answer identically inside
a service on every build is NOT KNOWN: the proof is the Experts line `calendar: N values written`.

**Install, in this order** (on the Windows VPS, logged in as the user that runs the terminal):

1. Get the file: copy `agents/mt5_reporter/mql5/BBCalendarExport.mq5` from the repo, or download
   `https://<platform>/downloads/BBCalendarExport.mq5` (its hash is beside it at `.mq5.sha256`).
2. In MetaTrader 5: **File -> Open Data Folder**, go into `MQL5\Services`, put `BBCalendarExport.mq5` there.
3. Open **MetaEditor** (F4), open the file from the Navigator (Services), press **Compile (F7)**. Read the
   result: it must say `0 errors`. Any error: stop and send the error text back; do not edit it by hand.
4. Back in the terminal, **Navigator -> Services**, right-click the empty area -> **Add Service**, choose
   `BBCalendarExport`, leave the inputs (every 5 minutes, window now-3d .. now+7d, file `bb_calendar.csv`),
   **OK**. Right-click the service -> **Start**.
5. Look at **Toolbox -> Experts**: `BBCalendarExport started: read-only, no network, no trading.` and then
   `calendar: N values written`. `calendar returned 0 values (not synced yet?)` means the terminal is not
   connected or has not loaded its calendar: connect, open **Toolbox -> Calendar** once, wait a minute.
6. Check the file exists: press Win+R, `%APPDATA%\MetaQuotes\Terminal\Common\Files`, look for
   `bb_calendar.csv`. (The COMMON folder belongs to the Windows USER that runs the terminal.)
7. Fetch the push tool beside the reporter (`C:\brotherbot\`), from the repo or
   `https://<platform>/downloads/mt5-calendar-push.py`.
8. Dry run (reads and counts, sends nothing):
   ```powershell
   python C:\brotherbot\mt5_calendar_push.py --service BrotherBotReporter --dry-run
   ```
   A terminal run by NSSM as another account has another `%APPDATA%`: then set `BB_CALENDAR_CSV` to the full
   path of the file in the terminal user's Common folder (in the service settings, or `--file PATH`).
9. Real run, once:
   ```powershell
   python C:\brotherbot\mt5_calendar_push.py --service BrotherBotReporter
   ```
   Correct output ends with `platform says: received N, STORED N, unchanged 0, rejected 0, unverified clock 0`.
   Run it again: `STORED 0, unchanged N` is correct (nothing changed). `unverified clock` above 0 means the
   terminal's own time offset and the platform's broker calendar disagreed: those rows are kept but NOT shown.
10. Make it permanent (same pattern as the reporter), every 5 minutes:
    ```
    nssm install BrotherBotCalendar "C:\Python312\python.exe" "C:\brotherbot\mt5_calendar_push.py" --loop 300
    nssm set BrotherBotCalendar AppEnvironmentExtra BB_PLATFORM_URL=https://app.yourdomain.com BB_API_KEY=bb_xxx BB_CALENDAR_CSV=C:\path\to\bb_calendar.csv
    nssm set BrotherBotCalendar AppRestartDelay 5000
    nssm start BrotherBotCalendar
    ```
    (The key needs write scope: the reporter's own key does.)

**What the platform does with the clock.** MQL5 calendar times are TRADE-SERVER time. The CSV carries the raw
server stamp and `gmt_offset_s` (TimeGMT - TimeTradeServer) read when the file was written. The platform checks
that offset against its broker calendar (New York + 7h) at the write instant; if they disagree the row gets no
UTC time and is not shown. An event on the other side of a clock change from the write instant is converted by
the calendar at the event's own instant (a single number would be an hour wrong); a stamp inside a clock-change
window is undecided, not guessed. DST caveat: this assumes this broker's server follows New York + 7h; on a
broker that does not, every row is UNVERIFIED (loud, not silent).

**Refusals, on purpose.** A CSV older than 30 minutes is not sent (a stopped service must not look live). A
missing column refuses the file whole. An empty cell is never sent as 0.

## Settings (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `BB_PLATFORM_URL` | `http://127.0.0.1:8000` | Platform base URL |
| `BB_API_KEY` | — (required) | API key with heartbeat-write permission |
| `BB_INTERVAL_SECONDS` | `60` | Heartbeat interval |
| `BB_HISTORY_DAYS` | `7` | Closed-trade history window re-synced each cycle |
| `BB_MT5_PATH` | auto | Path to `terminal64.exe` if several terminals installed |
| `BB_BROKER_TZ` | `America/New_York` | The zone whose calendar the broker's server follows (v1.12.0). Leave unset for a server whose day ends at 17:00 New York |
| `BB_BROKER_TZ_SHIFT_H` | `7` for New York, `0` otherwise | Hours the server's wall clock is ahead of that zone's |
| `BB_CLOCK_CHANGE_WINDOW_H` | `6` | Around a calendar change, a disagreement between calendar and terminal HOLDS candles for this long before it STOPS them |
| `BB_LAST_BAR_GRACE_S` | `5` | Seconds after a bar's own end before the newest bar may be sent |
| `BB_BROKER_UTC_OFFSET` | unset | Human pin replacing offset DETECTION only. Bars are always converted through the calendar; a pin the calendar has left stops candle pushes |
| `BB_ROLL_AUTO` | `1` | v1.13.0. `1` = a symbol named with a contract code (`DXY_H7`, `VIX_F7`) is followed FORWARD to the next contract when the terminal proves it dead. `0` = push the configured name only, as before |
| `BB_ROLL_LAG_S` | `3600` | How far BOTH the last tick and the newest 1m bar of a contract must trail a later contract's before it is called dead |

## Safety

- Read-only: uses `account_info` / `positions_get` / `history_deals_get`
  only. No order functions are imported or called.
- The investor password entered in the platform UI is encrypted at rest and
  is **not** used by this agent — the agent reads the local terminal.
- If the platform is unreachable, the agent logs and retries; the platform's
  sweeper marks the bot *offline* after 10 minutes of silence and notifies.
