#!/bin/sh
set -eu

cd "$(dirname "$0")/.."
state=${DEPLOY_STATE_DIR:-"$PWD/state"}
marker="$state/letsencrypt/.reload-nginx"

docker run --rm \
  -v "$state/letsencrypt:/etc/letsencrypt" \
  -v "$state/acme:/var/www/acme" \
  certbot/certbot:v5.4.0 renew --non-interactive --quiet \
  --deploy-hook 'touch /etc/letsencrypt/.reload-nginx' "$@"

if [ -f "$marker" ]; then
  docker compose -f compose.yaml -f compose.server.yaml --profile app exec -T nginx nginx -t
  docker compose -f compose.yaml -f compose.server.yaml --profile app exec -T nginx nginx -s reload
  rm "$marker"
fi
