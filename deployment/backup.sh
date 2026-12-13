#!/bin/sh
# Run from a trusted server account; copy backup off-host after completion.
set -eu
umask 077
cd "$(dirname "$0")/.."
DC=./deployment/dc.sh
DEST=${EGARAGE_BACKUP_DIR:-$HOME/egarage-backups}
mkdir -p "$DEST"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
TARGET=$(mktemp -d "$DEST/$STAMP-XXXXXX")
# Stop writes during backup to align DB and media snapshots. Brief downtime.
"$DC" stop caddy app
trap '"$DC" up -d app caddy >&2 || true' 0
"$DC" exec -T db pg_dump -U postgres -d egarage_project_db -Fc --no-owner --no-privileges > "$TARGET/database.dump"
"$DC" run --rm --no-deps -T app tar -C /app/media -czf - . > "$TARGET/media.tar.gz"
"$DC" exec -T db pg_restore -l < "$TARGET/database.dump" > /dev/null
tar -tzf "$TARGET/media.tar.gz" > /dev/null
(cd "$TARGET" && sha256sum database.dump media.tar.gz > SHA256SUMS)
"$DC" up -d app caddy
trap - 0
printf 'Backup saved to %s (copy securely off-server; contains private data).\n' "$TARGET"
