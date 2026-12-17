#!/bin/sh
set -eu
umask 077
export PGUSER="$POSTGRES_USER" PGPASSWORD="$POSTGRES_PASSWORD" PGDATABASE="$POSTGRES_DB"
mkdir -p /backups
stamp=$(date -u +%Y%m%dT%H%M%SZ)-$$
tmp="/backups/musicstats-$stamp.dump.tmp"
trap 'rm -f "$tmp"' EXIT
pg_dump -Fc -f "$tmp"
pg_restore --list "$tmp" >/dev/null
mv "$tmp" "/backups/musicstats-$stamp.dump"
ln -f "/backups/musicstats-$stamp.dump" /backups/latest.dump
find /backups -name 'musicstats-*.dump' -mtime +7 -delete
echo "Backup OK: musicstats-$stamp.dump"
