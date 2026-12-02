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
It places nothing, selects no symbol, and sends nothing but GET.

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
$want='789cd2f0f89a310c6aba6ce70c49c8c94521657b7e1270883dc9c10f28ec479f'; $f='C:\brotherbot\mt5_compare.py'; Invoke-WebRequest https://app.signalmesh.dev/downloads/mt5-compare.py -OutFile "$f.new" -UseBasicParsing; $got=(Get-FileHash "$f.new" -Algorithm SHA256).Hash.ToLower(); if($got -eq $want){Move-Item -Force "$f.new" $f; "OK - tool saved, hash matches"}else{Remove-Item "$f.new"; "HASH DIFFERS - nothing saved: $got"}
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
$want='77943cbca96119c351d4020440056a6be953707856a7ede93d97c591c5f7d675'; $f='C:\brotherbot\mt5_repair.py'; Invoke-WebRequest https://app.signalmesh.dev/downloads/mt5-repair.py -OutFile "$f.new" -UseBasicParsing; $got=(Get-FileHash "$f.new" -Algorithm SHA256).Hash.ToLower(); if($got -eq $want){Move-Item -Force "$f.new" $f; "OK - tool saved, hash matches"}else{Remove-Item "$f.new"; "77943cbca96119c351d4020440056a6be953707856a7ede93d97c591c5f7d675 DIFFERS - nothing saved: $got"}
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
$r='77943cbca96119c351d4020440056a6be953707856a7ede93d97c591c5f7d675'; $c='789cd2f0f89a310c6aba6ce70c49c8c94521657b7e1270883dc9c10f28ec479f'; $d='C:\brotherbot'; $t=(schtasks /Query /TN BBRepair /V /FO LIST 2>&1 | Out-String); $hr=(Get-FileHash "$d\mt5_repair.py" -Algorithm SHA256).Hash.ToLower(); $hc=(Get-FileHash "$d\mt5_compare.py" -Algorithm SHA256).Hash.ToLower(); if($t -notmatch 'repair_run\.cmd'){"STOPPED - the task BBRepair was not found, or it does not run repair_run.cmd. Nothing was written."}elseif($t -match '(?m)^Status:\s+Running'){"STOPPED - BBRepair is RUNNING now. Nothing was written. Wait, then paste this line again."}elseif($hr -ne $r -or $hc -ne $c){"STOPPED - a tool file is not the expected one. Nothing was written. repair $hr compare $hc"}else{$py='"C:\Program Files\Python311\python.exe" C:\brotherbot\'; $w=@('2026-10-25 --to 2026-11-01','2026-03-08 --to 2026-03-29','2025-10-26 --to 2025-11-02','2025-03-09 --to 2025-03-30'); $l=@('set PYTHONIOENCODING=utf-8'); foreach($x in $w){$l+=($py+'mt5_repair.py --service BrotherBotReporter --from '+$x+' >> C:\brotherbot\repair_proof.txt 2>&1')}; foreach($x in ($w+'2026-11-02 --to 2026-11-08')){$l+=($py+'mt5_compare.py --service BrotherBotReporter --tfs 1m,5m,15m,30m,1h --from '+$x+' >> C:\brotherbot\compare_proof.txt 2>&1')}; Remove-Item "$d\repair_proof.txt","$d\compare_proof.txt" -ErrorAction SilentlyContinue; Set-Content -Encoding ASCII "$d\repair_run.cmd" $l; "== the run file now reads: 4 repair lines, 5 compare lines, none with --apply =="; Get-Content "$d\repair_run.cmd"; if((Get-Content "$d\repair_run.cmd" | Out-String) -match '--apply'){"STOPPED - the word --apply is in the run file. NOT started."}else{schtasks /Run /TN BBRepair}}
```

Read it (wait while the first line says `Running`; the nine runs take a while):

```powershell
$d='C:\brotherbot'; schtasks /Query /TN BBRepair /FO LIST | Select-String 'Status'; "== REPAIR PROOF: every line except the per-series lines that end ALREADY EQUAL and the nothing-held lines =="; $a=Get-Content -Encoding UTF8 "$d\repair_proof.txt"; $a | Select-String -NotMatch 'ALREADY EQUAL|nothing held by the platform|INFO broker UTC'; "hidden by this line: ALREADY EQUAL " + @($a | Select-String 'ALREADY EQUAL').Count + ", nothing held " + @($a | Select-String 'nothing held by the platform').Count + ", INFO broker UTC " + @($a | Select-String 'INFO broker UTC').Count + ", of " + $a.Count + " lines"; "== COMPARE PROOF: window headings, summaries, verdicts, NOT COMPARED =="; $b=Get-Content -Encoding UTF8 "$d\compare_proof.txt"; $b | Select-String 'WINDOW:|^series |^bars compared|OVERALL VERDICT|NOT COMPARED|STOPPED|CLOCK'; "shown from " + $b.Count + " lines; the per-series lines are NOT shown here"; Get-Process terminal64 | Select-Object Id,SessionId,Path | Format-Table -AutoSize
```

Proof: four `rows:` lines reading `overwrite 0`, `insert 0`, `remove 0`; four `VERDICT: DRY RUN COMPLETE`; no
`REFUSED`. Then five `OVERALL VERDICT` lines from the comparison. **The read line hides** the per-series lines
ending `ALREADY EQUAL`, the `nothing held by the platform` lines and `INFO broker UTC`, and prints how many of
each; of the comparison it shows only headings, summaries, verdicts and `NOT COMPARED` lines. **A dry run of zeros
does not cover** a series the tool SKIPPED (short MT5 history) nor the clock-change day a window was NARROWED by:
those lines are shown, and each is a series or day that stays unproven.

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

## Safety

- Read-only: uses `account_info` / `positions_get` / `history_deals_get`
  only. No order functions are imported or called.
- The investor password entered in the platform UI is encrypted at rest and
  is **not** used by this agent — the agent reads the local terminal.
- If the platform is unreachable, the agent logs and retries; the platform's
  sweeper marks the bot *offline* after 10 minutes of silence and notifies.
