#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
exec docker compose --env-file "${EGARAGE_ENV_FILE:-$HOME/private/egarage.env}" -f compose.production.yaml "$@"
