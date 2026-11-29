#!/usr/bin/env bash
set -Eeuo pipefail

if [[ $# != 1 || ! $1 =~ ^release\ ([a-f0-9]{40})$ ]]; then
    echo 'Unsupported deployment command' >&2
    exit 2
fi
revision=${BASH_REMATCH[1]}
helper=$(dirname "$(readlink -f "$0")")/extract-release.py
cd /opt/heat-dispatcher
root=$PWD
umask 077
exec 9>/run/lock/heat-dispatcher-deploy.lock
flock -n 9

stage=$(mktemp -d "$root/state/ci.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
python3 "$helper" "$revision" "$stage"
docker image load -i "$stage/images.tar.gz"
rm "$stage/images.tar.gz"
images=("heat-dispatcher-backend:$revision" "heat-dispatcher-frontend:$revision")
docker image inspect --format '{{.Os}}/{{.Architecture}}' "${images[@]}"

compose=(docker compose -f compose.yaml -f compose.server.yaml --profile app)
{
    sed '/^IMAGE_TAG=/d' .env
    printf 'IMAGE_TAG=%s\n' "$revision"
} > "$stage/.env"
docker compose --project-directory "$root" --env-file "$stage/.env" \
    -f "$stage/compose.yaml" -f "$stage/compose.server.yaml" --profile app config --quiet

ip=$(sed -n 's/^PUBLIC_IP=//p' .env)
domain=$(sed -n 's/^PUBLIC_DOMAIN=//p' .env)
state=$(sed -n 's/^DEPLOY_STATE_DIR=//p' .env)
test -n "$state"
host=${domain:-$ip}
renderer=(python3 "$stage/infra/render-server-nginx.py" "$ip")
if [[ -n $domain ]]; then
    renderer+=(--domain "$domain")
fi
"${renderer[@]}" > "$stage/nginx.conf"
docker run --rm --network none --entrypoint nginx \
    -v "$stage/nginx.conf:/etc/nginx/conf.d/default.conf:ro" \
    -v "$state/letsencrypt:/etc/letsencrypt:ro" "${images[1]}" -t </dev/null

files=(.env compose.yaml compose.server.yaml infra/nginx.conf infra/render-server-nginx.py)
backup=$(mktemp -d "$root/backup/ci.XXXXXXXX")
cp --parents -p "${files[@]}" "$backup/"
cp -p "$state/nginx.conf" "$backup/server-nginx.conf"

migration_snapshot() {
    "${compose[@]}" exec -T postgres sh -ec \
        'psql -X -Atq -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
SELECT app, name FROM django_migrations ORDER BY app, name;
SQL
}

wait_for_ready() {
    local response attempt
    for attempt in {1..20}; do
        if response=$(curl -fsS --noproxy '*' --connect-to "$host:443:127.0.0.1:443" \
            --max-time 12 "https://$host/api/v1/health/ready") \
            && grep -Eq '"status"[[:space:]]*:[[:space:]]*"ok"' <<< "$response"; then
            printf '%s\n' "$response"
            return 0
        fi
        sleep 3
    done
    echo 'Application did not become ready over HTTPS' >&2
    return 1
}

before=$(migration_snapshot)
rollback() {
    local result=$?
    trap - ERR
    if [[ $(migration_snapshot) == "$before" ]]; then
        echo 'Restoring the previous release configuration' >&2
        for file in "${files[@]}"; do
            cp -p "$backup/$file" "$file"
        done
        cat "$backup/server-nginx.conf" > "$state/nginx.conf"
        "${compose[@]}" up -d --no-deps --no-build web worker beat nginx </dev/null
        wait_for_ready
        "${compose[@]}" exec -T nginx nginx -s reload </dev/null
    else
        echo "Migration state changed. Database backup is in $backup. Operator recovery is required." >&2
    fi
    exit "$result"
}

trap rollback ERR
"${compose[@]}" stop web worker beat </dev/null
"${compose[@]}" exec -T postgres sh -ec \
    'pg_dump --format=custom --no-owner --no-acl -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
    </dev/null > "$backup/database.pgcustom"
"${compose[@]}" exec -T postgres pg_restore --list < "$backup/database.pgcustom" >/dev/null

for file in "${files[@]}"; do
    cp "$stage/$file" "$file"
done
cat "$stage/nginx.conf" > "$state/nginx.conf"
"${compose[@]}" run -T --rm --no-deps migrate </dev/null
"${compose[@]}" up -d --no-deps --no-build web worker beat nginx </dev/null
wait_for_ready
"${compose[@]}" exec -T nginx nginx -t </dev/null
"${compose[@]}" exec -T nginx nginx -s reload </dev/null
printf '%s\n' "$revision" > "$state/current-release"
trap - ERR
printf '\nDeployed %s\n' "$revision"
