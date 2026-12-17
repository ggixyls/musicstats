#!/bin/sh
set -eu
while :; do
    if /bin/sh /opt/musicstats/backup-now.sh; then
        sleep "${BACKUP_INTERVAL_SECONDS:-86400}"
    else
        echo "Backup failed; retrying in 60 seconds" >&2
        sleep 60
    fi
done
