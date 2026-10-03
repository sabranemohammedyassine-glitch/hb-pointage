#!/bin/sh
# Daily PostgreSQL backup with rotation (NFR-REL-03, DE-JOB-05).
#
#   backup.sh          run forever: one dump a day at $BACKUP_AT (container local time)
#   backup.sh once     one dump now, then exit
#
# Dumps use pg_dump's custom format (compressed, restorable with restore.sh). Dumps
# older than $KEEP_DAYS days are deleted after each successful backup.
set -eu

: "${PGHOST:=db}" "${PGUSER:=pointage}" "${PGDATABASE:=pointage}"
BACKUP_DIR=${BACKUP_DIR:-/backups}
KEEP_DAYS=${KEEP_DAYS:-30}
BACKUP_AT=${BACKUP_AT:-03:00}
export PGHOST PGUSER PGDATABASE

backup_once() {
  file="$BACKUP_DIR/$PGDATABASE-$(date +%Y%m%d-%H%M%S).dump"
  pg_dump --format=custom --file="$file.part"
  mv "$file.part" "$file"
  find "$BACKUP_DIR" -name "$PGDATABASE-*.dump" -type f -mtime +"$KEEP_DAYS" -delete
  echo "$(date -Iseconds) backup written: $file ($(du -h "$file" | cut -f1))"
}

mkdir -p "$BACKUP_DIR"
if [ "${1:-}" = "once" ]; then
  backup_once
  exit 0
fi

echo "$(date -Iseconds) backups every day at $BACKUP_AT into $BACKUP_DIR, kept $KEEP_DAYS days"
while true; do
  if [ "$(date +%H:%M)" = "$BACKUP_AT" ]; then
    backup_once || echo "$(date -Iseconds) backup FAILED" >&2
    sleep 61
  fi
  sleep 30
done
