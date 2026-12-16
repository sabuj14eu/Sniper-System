#!/usr/bin/env bash
# RESTORE DRILL (v5.226) — prove a backup RESTORES, in a throwaway PostgreSQL of its own, with a memory watchdog.
#
#   scripts/restore_drill.sh                      # the newest verified nightly dump, else the newest hand-made .sql.gz
#   scripts/restore_drill.sh backups/<file>       # that file (.dump from scripts/backup.sh, or .sql.gz)
#
# WHY ITS OWN CONTAINER. The first drill written for this box (runbook V5) restored into a scratch database INSIDE
# the production PostgreSQL. That shares the live server's memory, its write-ahead log and its checkpoints with
# 6.7 GB of restore, on a box that had 1.1 GB of memory free and feeds v7 and the brain. This one starts a second
# PostgreSQL from the same image, with NO network, its own volume, a memory cap and one CPU, restores there, counts
# there, and removes the container and the volume whatever happened. The live database is read exactly once, by
# SELECT, for the row counts printed beside the restored ones.
#
# THE WATCHDOG. Every 15 s it writes the host's available memory and load to the log. If available memory falls
# under DRILL_MEM_FLOOR_MB it kills the drill container — the drill is abandoned, production is not squeezed.
# The drill refuses to start under DRILL_MEM_START_MB available, or without room on the disk for the restore.
#
# WHAT A PASS MEANS: the dump restored without one error and the tables that matter hold rows. It is printed with
# the live counts so a reader can see the dump is the database it claims to be (a backup taken before the purge of
# 24 Nov holds 65 users; the live table holds 5).
#
# It never writes to the live database, never restarts a service, and deletes only what it created.
set -uo pipefail

cd "$(dirname "$0")/.."
ROOT=$(pwd)
NAME="${DRILL_NAME:-bb-restore-drill}"
MEM_CAP="${DRILL_MEM_CAP:-768m}"
CPUS="${DRILL_CPUS:-1}"
MEM_START_MB="${DRILL_MEM_START_MB:-900}"
MEM_FLOOR_MB="${DRILL_MEM_FLOOR_MB:-350}"
TABLES="${DRILL_TABLES:-users signals trades candles audit_logs decision_events}"
LIVE_PSQL="${DRILL_LIVE_PSQL:-docker compose exec -T db psql -U brotherbot -d brotherbot}"
DRILL_EXEC="${DRILL_EXEC:-docker exec -i $NAME}"          # how a command reaches the drill's PostgreSQL
NO_CONTAINER="${DRILL_NO_CONTAINER:-0}"                   # tests: restore into a server that already exists
OUT="${DRILL_OUT:-$ROOT/backups/drills}"
mkdir -p "$OUT"
STAMP=$(date -u +%Y%m%d-%H%M)
LOG="$OUT/restore-drill-$STAMP.log"
ABORT="$OUT/.abort-$STAMP"

say() { echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$LOG"; }
mem_avail() { awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo; }

FILE="${1:-}"
if [ -z "$FILE" ]; then
  FILE=$(ls -t backups/nightly/brotherbot-*.dump 2>/dev/null | head -1)
  [ -z "$FILE" ] && FILE=$(ls -t backups/*.sql.gz 2>/dev/null | head -1)
fi
[ -n "$FILE" ] && [ -f "$FILE" ] || { echo "no backup file found (looked in backups/nightly/*.dump and backups/*.sql.gz)"; exit 2; }

WATCH_PID=""
CREATED=0                                                  # only what THIS run created is ever removed
cleanup() {
  [ -n "$WATCH_PID" ] && kill "$WATCH_PID" 2>/dev/null
  if [ "$CREATED" = "1" ]; then
    if [ "$NO_CONTAINER" != "1" ]; then
      docker rm -f "$NAME" >/dev/null 2>&1
      docker volume rm -f "${NAME}-data" >/dev/null 2>&1
    else
      $DRILL_EXEC psql -q -d postgres -c "DROP DATABASE IF EXISTS drill" >/dev/null 2>&1
    fi
  fi
  rm -f "$ABORT" "$OUT/.lowest-$STAMP"
}
trap cleanup EXIT
trap 'say "interrupted"; exit 130' INT TERM HUP

say "RESTORE DRILL · file $FILE ($(( $(stat -c %s "$FILE") / 1048576 )) MB) · log $LOG"

# ── may it start: memory, disk, and no drill already running ───────────────────────────────────────────────────
AVAIL=$(mem_avail)
say "memory available: $AVAIL MB (start needs $MEM_START_MB, the watchdog stops the drill under $MEM_FLOOR_MB) · load $(cut -d' ' -f1-3 /proc/loadavg)"
if [ "$AVAIL" -lt "$MEM_START_MB" ]; then
  say "NOT STARTED — under $MEM_START_MB MB of memory is available. Nothing was done. Try at a quieter hour."
  exit 3
fi
LIVE_BYTES=$($LIVE_PSQL -Atc "SELECT pg_database_size(current_database())" 2>/dev/null | tr -d '[:space:]')
LIVE_BYTES=${LIVE_BYTES:-0}
if [ "$NO_CONTAINER" != "1" ]; then
  if docker ps -a --format '{{.Names}}' | grep -qx "$NAME"; then
    say "NOT STARTED — a container named $NAME already exists (an earlier drill?). Nothing was done."; exit 3
  fi
  DOCKER_ROOT=$(docker info --format '{{.DockerRootDir}}' 2>/dev/null)
  FREE_BYTES=$(( $(df -Pk "${DOCKER_ROOT:-/var/lib/docker}" | awk 'NR==2 {print $4}') * 1024 ))
  NEED_BYTES=$(( LIVE_BYTES * 13 / 10 + 1073741824 ))
  say "disk: $(( FREE_BYTES / 1048576 )) MB free under ${DOCKER_ROOT:-/var/lib/docker}; the restore wants about $(( NEED_BYTES / 1048576 )) MB (live database $(( LIVE_BYTES / 1048576 )) MB × 1.3 + 1 GB)"
  if [ "$FREE_BYTES" -lt "$NEED_BYTES" ]; then
    say "NOT STARTED — not enough free disk for a second copy of the database. Nothing was done."; exit 3
  fi
  IMAGE=$(docker inspect -f '{{.Config.Image}}' "$(docker compose ps -q db)" 2>/dev/null)
  [ -n "$IMAGE" ] || { say "NOT STARTED — the live database container's image could not be read."; exit 3; }
  say "starting $NAME from $IMAGE — no network, memory $MEM_CAP, $CPUS CPU, its own volume"
  docker run -d --name "$NAME" --network none --memory "$MEM_CAP" --memory-swap "$MEM_CAP" --cpus "$CPUS" \
    -e POSTGRES_PASSWORD=drill -v "${NAME}-data:/var/lib/postgresql/data" "$IMAGE" \
    -c fsync=off -c synchronous_commit=off -c full_page_writes=off -c autovacuum=off \
    -c shared_buffers=128MB -c maintenance_work_mem=96MB -c max_wal_size=512MB >/dev/null \
    || { say "NOT STARTED — the drill container could not be started."; exit 3; }
  CREATED=1
  DRILL_EXEC="$DRILL_EXEC env PGUSER=postgres"
  # The image starts a temporary server to initialise, stops it, then starts the real one: wait for the line that
  # ends the first, then for the second to answer.
  for _ in $(seq 1 120); do docker logs "$NAME" 2>&1 | grep -q "PostgreSQL init process complete" && break; sleep 1; done
  READY=0
  for _ in $(seq 1 60); do sleep 1; $DRILL_EXEC psql -Atc "SELECT 1" >/dev/null 2>&1 && { READY=1; break; }; done
  [ "$READY" = "1" ] || { say "NOT STARTED — the drill's PostgreSQL did not come up in time. Its log:"; docker logs --tail 5 "$NAME" 2>&1 | sed 's/^/    /' | tee -a "$LOG"; exit 3; }
else
  CREATED=1
fi

# ── the watchdog ───────────────────────────────────────────────────────────────────────────────────────────────
(
  trap '' HUP                 # a closed terminal must not take the watchdog away while the restore runs on
  LOW=$AVAIL
  while true; do
    A=$(mem_avail); [ "$A" -lt "$LOW" ] && LOW=$A
    echo "[$(date -u +%H:%M:%S)] watch · memory available $A MB (lowest $LOW) · load $(cut -d' ' -f1 /proc/loadavg)" >> "$LOG"
    echo "$LOW" > "$OUT/.lowest-$STAMP"
    if [ "$A" -lt "$MEM_FLOOR_MB" ]; then
      echo "memory available fell to $A MB, under the floor of $MEM_FLOOR_MB MB" > "$ABORT"
      [ "$NO_CONTAINER" != "1" ] && docker kill "$NAME" >/dev/null 2>&1
      exit 0
    fi
    sleep "${DRILL_WATCH_S:-15}"
  done
) &
WATCH_PID=$!

# ── the restore ────────────────────────────────────────────────────────────────────────────────────────────────
$DRILL_EXEC psql -q -d postgres -c "DROP DATABASE IF EXISTS drill" -c "CREATE DATABASE drill" >> "$LOG" 2>&1 \
  || { [ -f "$ABORT" ] && { say "ABORTED by the watchdog before the restore began: $(cat "$ABORT"). NOT a verdict on the backup."; exit 4; }
       say "FAIL — the scratch database could not be created in the drill server"; exit 1; }
# the dump names its owner; a role of that name must exist where it is restored
$DRILL_EXEC psql -q -d postgres -c "DO \$\$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='brotherbot') THEN CREATE ROLE brotherbot; END IF; END \$\$" >> "$LOG" 2>&1
T0=$(date +%s)
say "restoring (this is the long step; the log gains a memory line every ${DRILL_WATCH_S:-15} s)"
case "$FILE" in
  *.sql.gz) nice -n 19 gunzip -c "$FILE" | $DRILL_EXEC psql -q -d drill -v ON_ERROR_STOP=1 >> "$LOG" 2>&1; RC=$? ;;
  # No pipe here (audit REC-01, fixed 16 Dec 2026): with `cat file | pg_restore` under pipefail, a pg_restore that
  # ends 0 before cat has written its last byte leaves cat dead of SIGPIPE (141), and a backup that restored
  # completely was reported FAIL. The file is the command's own stdin, so the only status is pg_restore's.
  *.dump)   nice -n 19 $DRILL_EXEC pg_restore --no-owner --no-acl --exit-on-error -d drill < "$FILE" >> "$LOG" 2>&1; RC=$? ;;
  *)        say "FAIL — $FILE is neither .dump nor .sql.gz"; exit 1 ;;
esac
SECS=$(( $(date +%s) - T0 ))
LOWEST=$(cat "$OUT/.lowest-$STAMP" 2>/dev/null || echo "?")

if [ -f "$ABORT" ]; then
  say "ABORTED by the watchdog after ${SECS} s: $(cat "$ABORT"). The drill container was killed; production was left its memory. NOT a verdict on the backup."
  exit 4
fi
if [ "$RC" -ne 0 ]; then
  say "FAIL — the restore ended with an error after ${SECS} s (exit $RC). The last lines of the log:"
  tail -5 "$LOG" | sed 's/^/    /'
  exit 1
fi
say "restored in ${SECS} s without an error · lowest memory available during the drill: $LOWEST MB"

# ── what is in it, beside what is live now ─────────────────────────────────────────────────────────────────────
BAD=0
printf '  %-18s %14s %14s\n' "table" "in the backup" "live now" | tee -a "$LOG"
for t in $TABLES; do
  D=$($DRILL_EXEC psql -d drill -Atc "SELECT count(*) FROM $t" 2>/dev/null | tr -d '[:space:]')
  L=$($LIVE_PSQL -Atc "SELECT count(*) FROM $t" 2>/dev/null | tr -d '[:space:]')
  printf '  %-18s %14s %14s\n' "$t" "${D:-MISSING}" "${L:-?}" | tee -a "$LOG"
  { [ -z "$D" ] || { [ "$D" = "0" ] && [ "${L:-0}" != "0" ]; }; } && BAD=1
done
NEWEST=$($DRILL_EXEC psql -d drill -Atc "SELECT to_char(max(ts) AT TIME ZONE 'UTC','YYYY-MM-DD HH24:MI') FROM candles" 2>/dev/null | tr -d '\r')
say "newest candle in the backup: ${NEWEST:-none} UTC · the file is dated $(date -u -r "$FILE" '+%Y-%m-%d %H:%M') UTC"
if [ "$BAD" -ne 0 ]; then
  say "FAIL — a table that holds rows live is missing or empty in the restored backup"
  exit 1
fi
say "PASS — $FILE restores: every table above is present with rows. The drill's server and volume are being removed."
exit 0
