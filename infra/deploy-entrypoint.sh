#!/bin/sh
exec /usr/bin/sudo -n /usr/local/lib/heat-dispatcher-deploy/deploy-release.sh "${SSH_ORIGINAL_COMMAND:-}"
