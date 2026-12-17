<#
OFF-SITE COPY OF THE NIGHTLY BACKUP (v5.226; reworked in v5.227) - runs on the SECOND server (Windows), once a
night, by Task Scheduler.

WHY IT PULLS. Shyam, 2026-11-24: no paid storage - "manage with this 2 server". A backup that lives only on the
server it backs up survives a bad release and nothing else, so the other machine fetches a copy. It PULLS (this
machine opens the connection, as the reporter already does) so that no new door is opened on either box.

WHAT CHANGED IN 5.227, AND WHY (the bot side read this machine on 24 Nov, 19:43 UTC: OpenSSH 9.5, PowerShell 5.1,
user Administrator, 91 GB free, port 22 open to the Linux box):
  - NO scp. This machine's scp speaks SFTP, and an SFTP key that may also write a receipt may write any file of
    its Linux user. The key is now tied on the Linux side to ONE program (`scripts/offsite_door.py`) that answers
    three words - last, get, receipt - and this script speaks only those, over plain `ssh`.
  - A KNOWN-HOSTS FILE OF ITS OWN ($KnownHosts). A scheduled task cannot answer "are you sure you want to continue
    connecting?". The file is written ONCE, by hand, from a fingerprint read on BOTH boxes; this script refuses to
    start without it and never adds to it.
  - THE RATE IS LIMITED ON THE LINUX SIDE (4 MB a second), because this copy shares the line the orders use.
  - The dump is read as BYTES straight from the process. (PowerShell 5.1's `>` re-encodes a program's output as
    text and would have damaged the file; the sha256 check would have caught it, every night.)

WHAT CHANGED IN 5.289, AND WHY (read on both boxes on 17 Dec 2026, blocks R2 and W1): the first NIGHT of the
task, 16 Dec 23:10 UTC, copied nothing. This machine's ssh.exe answered `last` in full (355 bytes here, 355 bytes
in the door's own log) and then ended with exit -1073741819 (an access violation while it closed its socket:
"close - IO is still pending on closed socket"). The script read that exit code as "LAST.json could not be read"
and stopped; the task does not start again on an exit code. Three runs by hand the same day had exit 0.
  - AN ANSWER IS JUDGED BY ITS OWN CONTENT WHEN ssh.exe ENDS BADLY. `last`: the file is one whole JSON object
    (a cut one does not parse). `get`: the sha256 computed HERE equals the one LAST.json records. `receipt`: the
    door answered "receipt stored". A proven answer is taken, and offsite.log says that ssh ended badly.
  - AN ANSWER THAT IS NOT PROVEN IS ASKED FOR AGAIN, $Tries times in all, $WaitS seconds apart, each failed
    attempt on its own line of offsite.log. Nothing is ever taken on the exit code alone going wrong OR right:
    the sha256 comparison and the door's receipt answer below stay exactly as they were.

WHAT IT DOES, IN ORDER
  1. asks `last`: the newest dump `scripts/backup.sh` VERIFIED on the Linux box, and its sha256.
     If the last run there failed, it copies nothing and exits 1.
  2. asks `get` (skipped when this machine already holds that dump), computes the sha256 HERE, and compares.
     A mismatch deletes the copy and exits 1 - a short or damaged file is never kept under the dump's name.
  3. sends `receipt`: which file this machine holds, its sha256, its size, this machine's name, the time. The
     platform's watcher `backup_freshness` turns GREEN on that receipt and on nothing else - "a push is not
     delivered until the receiver says what it stored".
  4. keeps the newest $Keep dumps here, by COUNT, never by age.

IT REFUSES TO START with under $MinFreeGB GB free: this is the machine the executors run on, and its disk is theirs
first. It touches nothing outside $Dest. It needs only the OpenSSH client Windows ships (ssh).

THE KEY. Made on this machine, no passphrase (a task cannot type one), readable by Administrator only - Windows
OpenSSH refuses a private key other accounts can read. $Dest holds password hashes, e-mail addresses and the
encrypted MT5 credentials: it is as private as the registry file.

THIS FILE IS PLAIN ASCII, ON PURPOSE. Windows PowerShell 5.1 reads a script without a byte-order mark in the
machine's own code page; the long dash this file first carried is three bytes there, and the third is a curly
closing quote that PowerShell accepts as a double quote - it ended five of the strings below and the script would
not have parsed (the bot side read the bytes, 24 Nov). A test refuses any byte above 127 in this file.

IT ARRIVES BY THE PLATFORM'S OWN DOWNLOAD ROUTE, as the reporter does: /downloads/offsite-pull.ps1 and its
.sha256. It holds no secret - the address and the key's path are parameters.

NOT TESTED where it was written (no Windows there): the bot side's prepare block asks PowerShell to PARSE it
without running it, and its first run on the box, by hand, is its test.

  powershell -ExecutionPolicy Bypass -File offsite_pull.ps1 -Remote <user>@<the Linux box> -Key C:\SignalMeshBackups\signalmesh_backup
#>
param(
  [Parameter(Mandatory = $true)][string]$Remote,
  [Parameter(Mandatory = $true)][string]$Key,
  [string]$Dest = "C:\SignalMeshBackups",
  [string]$KnownHosts = "",
  [int]$Keep = 3,
  [int]$MinFreeGB = 10,
  [int]$Tries = 3,
  [int]$WaitS = 20
)
$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $Dest | Out-Null
if (-not $KnownHosts) { $KnownHosts = Join-Path $Dest "known_hosts" }
$Log = Join-Path $Dest "offsite.log"
function Say($text) { $line = "[{0}] {1}" -f (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ"), $text; Add-Content -Path $Log -Value $line; Write-Output $line }
function Fail($text) { Say "FAILED: $text"; exit 1 }

# The full path, not the task's PATH: a scheduled task's PATH is not the console's.
$SshExe = Join-Path $env:SystemRoot "System32\OpenSSH\ssh.exe"
if (-not (Test-Path $SshExe)) { Fail "the OpenSSH client is not at $SshExe" }
if (-not (Test-Path $Key)) { Fail "the key file $Key does not exist" }
if (-not (Test-Path $KnownHosts)) { Fail "$KnownHosts does not exist - the Linux box's host key must be written there once, by hand, from a fingerprint read on both boxes (runbook M3). Nothing was contacted" }

$drive = (Get-Item $Dest).PSDrive
$freeGB = [math]::Floor($drive.Free / 1GB)
if ($freeGB -lt $MinFreeGB) { Fail "only $freeGB GB free on $($drive.Name): - $MinFreeGB GB wanted; nothing was copied" }

# One call through the door. Standard output is copied as BYTES into $OutFile; $InFile, when given, is sent as
# standard input. Returns the exit code and what the other side said on its error stream.
function Invoke-Door([string]$Verb, [string]$OutFile, [string]$InFile = "") {
  $psi = New-Object System.Diagnostics.ProcessStartInfo
  $psi.FileName = $SshExe
  $stdin = if ($InFile) { "" } else { "-n " }
  $psi.Arguments = $stdin + "-T -i `"$Key`" -o BatchMode=yes -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes " +
    "-o `"UserKnownHostsFile=$KnownHosts`" -o ConnectTimeout=20 -o ServerAliveInterval=30 -o ServerAliveCountMax=4 " +
    "$Remote $Verb"
  $psi.UseShellExecute = $false
  $psi.CreateNoWindow = $true
  $psi.RedirectStandardOutput = $true
  $psi.RedirectStandardError = $true
  $psi.RedirectStandardInput = [bool]$InFile
  $p = [System.Diagnostics.Process]::Start($psi)
  $err = $p.StandardError.ReadToEndAsync()
  if ($InFile) {
    $bytes = [System.IO.File]::ReadAllBytes($InFile)
    $p.StandardInput.BaseStream.Write($bytes, 0, $bytes.Length)
    $p.StandardInput.Close()
  }
  $fs = [System.IO.File]::Create($OutFile)
  try { $p.StandardOutput.BaseStream.CopyTo($fs) } finally { $fs.Close() }
  $p.WaitForExit()
  return @{ code = $p.ExitCode; said = ([string]$err.Result).Trim() }
}

# One QUESTION through the door: asked up to $Tries times. $Call makes the call; $Proven says, from the answer's own
# content, whether it arrived whole. Exit 0 is taken as before. A bad exit with a proven answer is taken too, and
# written down (17 Dec 2026: ssh.exe ended with an access violation AFTER `last` had arrived in full). Lines go to
# the log and the screen, never into this function's result.
function Ask-Door([string]$What, [scriptblock]$Call, [scriptblock]$Proven) {
  $r = $null
  foreach ($n in 1..$Tries) {
    $r = & $Call
    if ($r.code -eq 0) { return $r }
    $whole = $false
    try { $whole = [bool](& $Proven) } catch { $whole = $false }
    if ($whole) {
      Say "note: ssh ended with exit $($r.code) on '$What' AFTER its answer had arrived whole ($($r.said)) - the answer is judged by its own content" | Out-Host
      return @{ code = 0; said = $r.said }
    }
    if ($n -lt $Tries) { Say "attempt $n of $Tries for '$What' failed (exit $($r.code)): $($r.said) - asking again in $WaitS s" | Out-Host; Start-Sleep -Seconds $WaitS }
  }
  return $r
}

# 1, what the Linux box verified last
$lastPath = Join-Path $Dest "LAST.json"
$r = Ask-Door "last" { Invoke-Door "last" $lastPath } { $j = Get-Content -Raw $lastPath | ConvertFrom-Json; ($null -ne $j) -and ($null -ne $j.PSObject.Properties['ok']) }
if ($r.code -ne 0) { Fail "LAST.json could not be read from $Remote (exit $($r.code)): $($r.said)" }
$last = Get-Content -Raw $lastPath | ConvertFrom-Json
if (-not $last.ok) { Fail "the last backup run on the Linux box failed ($($last.reason)) - there is nothing verified to copy" }
$name = [System.IO.Path]::GetFileName(([string]$last.file).Replace("/", "\"))
if ($name -notmatch '^brotherbot-[0-9]{8}-[0-9]{4}\.dump$') { Fail "LAST.json names an unexpected file: $name" }
$local = Join-Path $Dest $name

# 2, the copy, proven by its own sha256 computed here
if (-not (Test-Path $local)) {
  $part = "$local.partial"
  $r = Ask-Door "get" { Invoke-Door "get" $part } { (Test-Path $part) -and ((Get-FileHash -Algorithm SHA256 -Path $part).Hash.ToLower() -eq ([string]$last.sha256).ToLower()) }
  if ($r.code -ne 0) { Remove-Item -Force -ErrorAction SilentlyContinue $part; Fail "the dump $name could not be copied (exit $($r.code)): $($r.said)" }
  Move-Item -Force $part $local
}
$sha = (Get-FileHash -Algorithm SHA256 -Path $local).Hash.ToLower()
if ($sha -ne ([string]$last.sha256).ToLower()) { Remove-Item -Force $local; Fail "sha256 of the copy ($sha) is not the one recorded on the Linux box ($($last.sha256)) - the copy was removed" }
$bytes = (Get-Item $local).Length
Say "copied and verified: $name, $([math]::Round($bytes / 1MB)) MB, sha256 $sha"

# 3, the receipt, written where the watcher reads it
$receipt = [ordered]@{ file = $name; sha256 = $sha; bytes = $bytes; host = $env:COMPUTERNAME; at = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ"); keep = $Keep }
$receiptPath = Join-Path $Dest "OFFSITE.json"
[System.IO.File]::WriteAllText($receiptPath, ($receipt | ConvertTo-Json -Compress), (New-Object System.Text.ASCIIEncoding))
$answerPath = Join-Path $Dest "receipt-answer.txt"
$r = Ask-Door "receipt" { Invoke-Door "receipt" $answerPath $receiptPath } { (Test-Path $answerPath) -and ([string](Get-Content -Raw $answerPath) -match '^receipt stored\s*$') }
if ($r.code -ne 0) { Fail "the copy is held here, but the receipt was not taken (exit $($r.code)): $($r.said) - the platform will keep saying the backup is on one server only" }

# 4, retention by count
Get-ChildItem -Path $Dest -Filter "brotherbot-*.dump" | Sort-Object Name -Descending | Select-Object -Skip $Keep | ForEach-Object { Say "retention: removing $($_.Name)"; Remove-Item -Force $_.FullName }
Say "done: $name is held on $env:COMPUTERNAME, kept $((Get-ChildItem -Path $Dest -Filter 'brotherbot-*.dump').Count) of at most $Keep"
