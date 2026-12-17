#!/bin/sh
# Run only in the backup container. Restore into an isolated temporary database.
set -eu
export PGUSER="$POSTGRES_USER" PGPASSWORD="$POSTGRES_PASSWORD"
target="musicstats_restore_$(date +%s)_$$"
dump=${1:-/backups/latest.dump}
test -s "$dump"
createdb "$target"
trap 'dropdb --if-exists "$target"' EXIT
pg_restore --exit-on-error --no-owner --no-acl -d "$target" "$dump"
psql -v ON_ERROR_STOP=1 -d "$target" -c     'SELECT (SELECT count(*) FROM users) AS users, (SELECT count(*) FROM tracks) AS tracks, (SELECT count(*) FROM listenings) AS listenings;'
echo "RESTORE VERIFIED: $target (temporary database will be removed)"
