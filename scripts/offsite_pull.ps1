<#
OFF-SITE COPY OF THE NIGHTLY BACKUP (v5.226) — runs on the SECOND server (Windows), once a night, by Task Scheduler.

WHY IT PULLS. Shyam, 2026-11-24: no paid storage — "manage with this 2 server". A backup that lives only on the
server it backs up survives a bad release and nothing else, so the other machine fetches a copy. It PULLS (this
machine opens the connection, as the reporter already does) so that no new door is opened on either box.

WHAT IT DOES, IN ORDER
  1. reads LAST.json from the Linux box: the newest dump `scripts/backup.sh` VERIFIED there, and its sha256.
     If the last run there failed, it copies nothing and exits 1.
  2. copies that dump (skipped when this machine already holds it), computes its sha256 HERE, and compares.
     A mismatch deletes the copy and exits 1 — a short or damaged file is never kept under the dump's name.
  3. writes OFFSITE.json back to the Linux box: which file this machine holds, its sha256, its size, this machine's
     name, the time. The platform's watcher `backup_freshness` turns GREEN on that receipt and on nothing else —
     "a push is not delivered until the receiver says what it stored".
  4. keeps the newest $Keep dumps here, by COUNT, never by age.

IT REFUSES TO START with under $MinFreeGB GB free: this is the machine the executors run on, and its disk is theirs
first. It touches nothing outside $Dest. It needs only the OpenSSH client Windows ships (ssh, scp) and a key whose
public half is authorized on the Linux box FOR THE BACKUP DIRECTORY ONLY (the bot-side note says how).

NOT TESTED where it was written (no Windows there): its first run on the box, by hand, is its test.

  powershell -ExecutionPolicy Bypass -File offsite_pull.ps1 -Remote shyam@<the Linux box> -Key C:\Users\<user>\.ssh\signalmesh_backup
#>
param(
  [Parameter(Mandatory = $true)][string]$Remote,
  [Parameter(Mandatory = $true)][string]$Key,
  [string]$RemoteDir = "/srv/brotherbot/backups/nightly",
  [string]$Dest = "C:\SignalMeshBackups",
  [int]$Keep = 3,
  [int]$MinFreeGB = 10
)
$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $Dest | Out-Null
$Log = Join-Path $Dest "offsite.log"
function Say($text) { $line = "[{0}] {1}" -f (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ"), $text; Add-Content -Path $Log -Value $line; Write-Output $line }
function Fail($text) { Say "FAILED: $text"; exit 1 }
$Ssh = @("-i", $Key, "-o", "BatchMode=yes", "-o", "ConnectTimeout=20")

$drive = (Get-Item $Dest).PSDrive
$freeGB = [math]::Floor($drive.Free / 1GB)
if ($freeGB -lt $MinFreeGB) { Fail "only $freeGB GB free on $($drive.Name): — $MinFreeGB GB wanted; nothing was copied" }

# 1 · what the Linux box verified last
$lastPath = Join-Path $Dest "LAST.json"
& scp @Ssh "${Remote}:$RemoteDir/LAST.json" $lastPath
if ($LASTEXITCODE -ne 0) { Fail "LAST.json could not be read from $Remote" }
$last = Get-Content -Raw $lastPath | ConvertFrom-Json
if (-not $last.ok) { Fail "the last backup run on the Linux box failed ($($last.reason)) — there is nothing verified to copy" }
$name = [string]$last.file
if ($name -notmatch '^brotherbot-[0-9]{8}-[0-9]{4}\.dump$') { Fail "LAST.json names an unexpected file: $name" }
$local = Join-Path $Dest $name

# 2 · the copy, proven by its own sha256 computed here
if (-not (Test-Path $local)) {
  $part = "$local.partial"
  & scp @Ssh "${Remote}:$RemoteDir/$name" $part
  if ($LASTEXITCODE -ne 0) { Remove-Item -Force -ErrorAction SilentlyContinue $part; Fail "the dump $name could not be copied" }
  Move-Item -Force $part $local
}
$sha = (Get-FileHash -Algorithm SHA256 -Path $local).Hash.ToLower()
if ($sha -ne ([string]$last.sha256).ToLower()) { Remove-Item -Force $local; Fail "sha256 of the copy ($sha) is not the one recorded on the Linux box ($($last.sha256)) — the copy was removed" }
$bytes = (Get-Item $local).Length
Say "copied and verified: $name · $([math]::Round($bytes / 1MB)) MB · sha256 $sha"

# 3 · the receipt, written where the watcher reads it
$receipt = [ordered]@{ file = $name; sha256 = $sha; bytes = $bytes; host = $env:COMPUTERNAME; at = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ"); keep = $Keep }
$receiptPath = Join-Path $Dest "OFFSITE.json"
($receipt | ConvertTo-Json -Compress) | Set-Content -Path $receiptPath -Encoding ASCII
& scp @Ssh $receiptPath "${Remote}:$RemoteDir/OFFSITE.json"
if ($LASTEXITCODE -ne 0) { Fail "the copy is held here, but the receipt could not be written back — the platform will keep saying the backup is on one server only" }

# 4 · retention by count
Get-ChildItem -Path $Dest -Filter "brotherbot-*.dump" | Sort-Object Name -Descending | Select-Object -Skip $Keep | ForEach-Object { Say "retention: removing $($_.Name)"; Remove-Item -Force $_.FullName }
Say "done: $name is held on $env:COMPUTERNAME · kept $((Get-ChildItem -Path $Dest -Filter 'brotherbot-*.dump').Count) of at most $Keep"
