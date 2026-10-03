#!/bin/sh
# Restores a dump written by backup.sh (NFR-REL-03). Stop the api and worker first:
#
#   docker compose stop api worker
#   docker compose exec backup /backup/restore.sh /backups/pointage-20261127-030000.dump
#   docker compose start api worker
#
# Objects are dropped and recreated; ownership and grants come from the dump.
set -eu

: "${PGHOST:=db}" "${PGUSER:=pointage}" "${PGDATABASE:=pointage}"
export PGHOST PGUSER PGDATABASE

if [ $# -ne 1 ] || [ ! -f "$1" ]; then
  echo "usage: restore.sh <dump file>" >&2
  ls -1t "${BACKUP_DIR:-/backups}"/*.dump 2>/dev/null | head -5 >&2 || true
  exit 2
fi
pg_restore --clean --if-exists --single-transaction --exit-on-error --dbname="$PGDATABASE" "$1"
echo "$(date -Iseconds) restored $1 into $PGDATABASE"
