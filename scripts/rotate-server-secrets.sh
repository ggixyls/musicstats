#!/bin/bash
# Run manually on the Ubuntu machine, after a successful deployment.
# Changes passwords in the existing DB and Grafana without deleting volumes.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
chmod 600 .env
compose=(docker compose -f compose.deploy.yml)
pg_pass=$(openssl rand -hex 24)
gf_pass=$(openssl rand -hex 24)
replace_secret() {
    local key=$1 value=$2 temp
    temp=$(mktemp .env.XXXXXX)
    awk -v key="$key" -v value="$value" '
        index($0,key "=")==1 {if(!seen) print key "=" value; seen=1; next}
        {print}
        END {if(!seen) print key "=" value}
    ' .env > "$temp"
    mv "$temp" .env
}
# First change the actual role, then synchronize the existing .env.
printf "SELECT format('ALTER ROLE %%I PASSWORD %%L', current_user, '%s') \\gexec\n" "$pg_pass" |
    "${compose[@]}" exec -T db sh -c 'psql -q -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
replace_secret POSTGRES_PASSWORD "$pg_pass"
"${compose[@]}" up -d --no-build --force-recreate db api backup
"${compose[@]}" exec -T grafana grafana cli --homepath /usr/share/grafana \
    --config /etc/grafana/grafana.ini admin reset-admin-password "$gf_pass"
replace_secret GRAFANA_PASSWORD "$gf_pass"
"${compose[@]}" up -d --no-build --force-recreate grafana
"${compose[@]}" up -d --no-build --wait
echo "New secrets stored in ~/musicstats/.env (mode 600). Do not publish this file."
echo "If Grafana was temporarily blocked, allow the normal lockout to expire."
