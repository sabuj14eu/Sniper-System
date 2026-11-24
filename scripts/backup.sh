#!/usr/bin/env bash
# NIGHTLY DATABASE BACKUP (v5.226) — dump, PROVE the file is a readable archive, checksum, copy off the server,
# keep the newest N, and say so when any step fails.
#
# WHY IT WAS REWRITTEN. On 2026-11-24 the box had no backup line in its crontab at all: every backup that existed
# was one Shyam made by hand before a release. The script that stood here dumped and deleted by AGE, checked
# nothing and told nobody. Three things that version would have done wrong, each fixed below:
#   - it deleted by age (`find -mtime +14 -delete`): a job that stops being scheduled, or starts writing broken
#     files, deletes its last good backup on day 15. Retention here is by COUNT of VERIFIED files, so the newest
#     good ones are never removed, however old they get.
#   - it wrote straight to the final name: a dump cut short by a full disk looked like a backup. Here the dump is
#     written to `.partial` and only renamed after it has been read back.
#   - a failure was a line in a log nobody reads. Here a failure writes LAST.json (which the platform's own watcher
#     `backup_freshness` reads — and that watcher also notices the case no script can report: the job not running),
#     and sends the admins a notice through the platform.
#
# WHAT "VERIFIED" MEANS, AND WHAT IT DOES NOT. `pg_restore --list` reads the archive's table of contents: the file
# is a complete custom-format archive and the tables named in REQUIRED_TABLES are in it. It does NOT prove the data
# restores — only a restore proves that (`scripts/restore_drill.sh`, in its own throwaway container).
#
# OFF THE SERVER. A backup on the disk it backs up survives a bad release and nothing else. If `backups/offsite.env`
# exists and sets OFFSITE_REMOTE (an rclone remote, e.g. `b2crypt:signalmesh`), the verified file is copied there
# and the copy's size is read back. Until that file exists LAST.json says offsite "NOT CONFIGURED" and the watcher
# stays AMBER — on purpose: that state is not a pass. The dump holds password hashes, e-mail addresses and the
# encrypted MT5 credentials, so the remote must encrypt (an rclone `crypt` remote does it on this side).
#
# Cron (host): the line is installed by runbook H2, written only after its read-only witness H1 has been read
# (the server's time zone, its free disk and its existing crontab decide the minute and the count):
#   <minute> <hour> * * *  /srv/brotherbot/scripts/backup.sh >> /srv/brotherbot/backups/nightly/backup.log 2>&1
#
# Restore one by hand (NEVER into the live database without Shyam's word — the drill is the place to try it):
#   docker compose exec -T db pg_restore -U brotherbot -d <scratch database> --no-owner < backups/nightly/<file>.dump
#
# Nothing here deletes anything outside backups/nightly/, and never one of the hand-made pre-* files.
set -uo pipefail

cd "$(dirname "$0")/.."
ROOT=$(pwd)
DEST="${BACKUP_DEST:-$ROOT/backups/nightly}"
KEEP="${BACKUP_KEEP:-7}"                         # newest VERIFIED dumps kept on this disk
MIN_RATIO="${BACKUP_MIN_RATIO:-60}"              # a dump under this % of the previous good one is a finding
REQUIRED_TABLES="${BACKUP_REQUIRED_TABLES:-users signals trades candles audit_logs}"
DB_USER="${BACKUP_DB_USER:-brotherbot}"
DB_NAME="${BACKUP_DB_NAME:-brotherbot}"
# How a command reaches the database server / the app. Overridable so the tests can run this file with stand-ins.
DB_EXEC="${BACKUP_DB_EXEC:-docker compose exec -T db}"
APP_EXEC="${BACKUP_APP_EXEC:-docker compose exec -T app}"

mkdir -p "$DEST"
STAMP=$(date -u +%Y%m%d-%H%M)
STARTED=$(date -u +%Y-%m-%dT%H:%M:%SZ)
FILE="$DEST/brotherbot-$STAMP.dump"
PART="$FILE.partial"

say() { echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"; }

json_escape() { printf '%s' "$1" | tr -d '\000-\037' | sed 's/\\/\\\\/g; s/"/\\"/g'; }

write_status() {   # ok(true|false) · reason · file · bytes · sha256 · toc entries · offsite word
  cat > "$DEST/LAST.json.tmp" <<EOF
{"ok": $1, "reason": "$(json_escape "$2")", "file": "$(json_escape "$(basename "${3:-}")")", "bytes": ${4:-0},
 "sha256": "${5:-}", "toc_entries": ${6:-0}, "offsite": "$(json_escape "${7:-NOT ATTEMPTED}")",
 "started": "$STARTED", "finished": "$(date -u +%Y-%m-%dT%H:%M:%SZ)", "keep": $KEEP}
EOF
  mv -f "$DEST/LAST.json.tmp" "$DEST/LAST.json"
}

fail() {           # one reason, written where the watcher reads it, sent to the admins, and a non-zero exit
  say "FAILED: $1"
  rm -f "$PART"
  write_status false "$1" "" 0 "" 0 "NOT ATTEMPTED"
  # The notice goes through the platform. If the platform is what is down, this line fails too — which is why the
  # watcher and LAST.json exist: silence is caught by age, not by this message.
  $APP_EXEC python -m scripts.backup_alert "Nightly database backup FAILED: $1" >/dev/null 2>&1 \
    || say "the failure notice could not be sent through the platform"
  exit 1
}

# One run at a time: a second start while a dump is being written would read and prune a half-made directory.
exec 9> "$DEST/.lock"
flock -n 9 || { say "another backup run holds the lock — this one stops, nothing touched"; exit 0; }

# ── room on the disk, judged before the dump is started ────────────────────────────────────────────────────────
LAST_GOOD=$(ls -t "$DEST"/brotherbot-*.dump 2>/dev/null | head -1)
LAST_BYTES=0
[ -n "$LAST_GOOD" ] && LAST_BYTES=$(stat -c %s "$LAST_GOOD")
FREE_BYTES=$(( $(df -Pk "$DEST" | awk 'NR==2 {print $4}') * 1024 ))
NEED_BYTES=$(( LAST_BYTES * 2 ))
MIN_FREE=$(( ${BACKUP_MIN_FREE_MB:-2048} * 1048576 ))
[ "$NEED_BYTES" -lt "$MIN_FREE" ] && NEED_BYTES=$MIN_FREE       # never start with under 2 GB free
[ "$FREE_BYTES" -lt "$NEED_BYTES" ] && fail "only $(( FREE_BYTES / 1048576 )) MB free in $DEST; $(( NEED_BYTES / 1048576 )) MB wanted before a dump is started"

# ── the dump: custom format (compressed, and pg_restore can list it), at the lowest CPU priority ───────────────
say "dumping $DB_NAME to $(basename "$PART")"
if ! $DB_EXEC nice -n 19 pg_dump -U "$DB_USER" -Fc "$DB_NAME" > "$PART"; then
  fail "pg_dump ended with an error (the partial file was removed)"
fi
BYTES=$(stat -c %s "$PART")
[ "$BYTES" -gt 0 ] || fail "pg_dump wrote an empty file"

# ── the proof it can be read: the archive's own table of contents, and the tables that must be in it ───────────
TOC=$($DB_EXEC pg_restore --list < "$PART" 2>/dev/null) || fail "pg_restore could not read the archive's table of contents — the file is not a complete dump"
ENTRIES=$(grep -c 'TABLE DATA' <<< "$TOC" || true)
for t in $REQUIRED_TABLES; do          # a here-string, not a pipe: `grep -q` leaving early fails a pipe under pipefail
  grep -Eq "TABLE DATA [^ ]+ $t( |$)" <<< "$TOC" || fail "the archive holds no data entry for table '$t'"
done
if [ "$LAST_BYTES" -gt 0 ] && [ $(( BYTES * 100 )) -lt $(( LAST_BYTES * MIN_RATIO )) ]; then
  fail "the dump is $(( BYTES / 1048576 )) MB, under ${MIN_RATIO}% of the previous one ($(( LAST_BYTES / 1048576 )) MB) — kept nothing; the previous backups are untouched"
fi

SHA=$(sha256sum "$PART" | cut -d' ' -f1)
mv -f "$PART" "$FILE"
echo "$SHA  $(basename "$FILE")" > "$FILE.sha256"
say "verified: $(( BYTES / 1048576 )) MB · $ENTRIES tables with data · sha256 $SHA"

# ── off the server ─────────────────────────────────────────────────────────────────────────────────────────────
OFFSITE="NOT CONFIGURED — this backup exists only on the server it backs up"
OFFSITE_ENV="${BACKUP_OFFSITE_ENV:-$ROOT/backups/offsite.env}"
if [ -f "$OFFSITE_ENV" ]; then
  # shellcheck disable=SC1090
  . "$OFFSITE_ENV"
fi
if [ -n "${OFFSITE_REMOTE:-}" ]; then
  RCLONE="${OFFSITE_RCLONE:-rclone}"
  if $RCLONE copyto "$FILE" "$OFFSITE_REMOTE/$(basename "$FILE")" && $RCLONE copyto "$FILE.sha256" "$OFFSITE_REMOTE/$(basename "$FILE").sha256"; then
    # read the copy's size BACK from the remote: "the upload command returned 0" is not "the file is there"
    FAR=$($RCLONE size --json "$OFFSITE_REMOTE/$(basename "$FILE")" 2>/dev/null | sed -n 's/.*"bytes":[ ]*\([0-9]*\).*/\1/p')
    # an encrypting remote reports the plain size through rclone; any other answer is a failed copy
    if [ "${FAR:-0}" = "$BYTES" ]; then
      OFFSITE="OK — copied and its size read back ($BYTES bytes)"
      # the same count is kept off the server as on it
      $RCLONE lsf "$OFFSITE_REMOTE" --include 'brotherbot-*.dump' 2>/dev/null | sort -r | tail -n +$(( KEEP + 1 )) | while read -r old; do
        $RCLONE deletefile "$OFFSITE_REMOTE/$old" && $RCLONE deletefile "$OFFSITE_REMOTE/$old.sha256" 2>/dev/null
      done
    else
      OFFSITE="FAILED — the copy on the remote reads ${FAR:-nothing} bytes, the file is $BYTES"
    fi
  else
    OFFSITE="FAILED — rclone could not copy the file"
  fi
  say "off-site: $OFFSITE"
fi

# ── retention: by COUNT of verified files, newest kept — never by age ──────────────────────────────────────────
ls -t "$DEST"/brotherbot-*.dump 2>/dev/null | tail -n +$(( KEEP + 1 )) | while read -r old; do
  say "retention: removing $(basename "$old") (older than the newest $KEEP verified dumps)"
  rm -f "$old" "$old.sha256"
done

write_status true "" "$FILE" "$BYTES" "$SHA" "$ENTRIES" "$OFFSITE"
case "$OFFSITE" in
  FAILED*) $APP_EXEC python -m scripts.backup_alert "Nightly backup was made and verified, but the OFF-SITE copy failed: $OFFSITE" >/dev/null 2>&1 || true ;;
esac
say "done: $(basename "$FILE") · kept $(ls "$DEST"/brotherbot-*.dump | wc -l) of at most $KEEP · off-site: $OFFSITE"
