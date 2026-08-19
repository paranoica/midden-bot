#!/usr/bin/env bash
# Update Midden on a server. Backs up first, because migrations are forward-only:
# if a new one damages the database there is nothing to roll back to but this copy.
set -euo pipefail

ROOT="${MIDDEN_ROOT:-/opt/midden}"
SERVICE="${MIDDEN_SERVICE:-midden}"
BACKUPS="$ROOT/backups"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"

cd "$ROOT"

PREVIOUS="$(git rev-parse HEAD)"
echo "current revision: $PREVIOUS"

mkdir -p "$BACKUPS"
DB="${MIDDEN_DB_PATH:-$ROOT/data/midden.db}"
if [ -f "$DB" ]; then
  python3 - "$DB" "$BACKUPS/pre-update-$STAMP.db" <<'PY'
import sqlite3, sys
source, target = sqlite3.connect(sys.argv[1]), sqlite3.connect(sys.argv[2])
with target:
    source.backup(target)
source.close(); target.close()
PY
  echo "backup: $BACKUPS/pre-update-$STAMP.db"
else
  echo "no database yet, nothing to back up"
fi

git pull --ff-only
uv sync --locked --no-dev

sudo systemctl restart "$SERVICE"
sleep 6

if journalctl -u "$SERVICE" --since "1 min ago" | grep -q "Run polling"; then
  echo "updated to $(git rev-parse --short HEAD) — polling is up"
  exit 0
fi

echo "FAILED to come up. Rolling back the code:" >&2
journalctl -u "$SERVICE" --since "1 min ago" --no-pager | tail -20 >&2
git reset --hard "$PREVIOUS"
uv sync --locked --no-dev
sudo systemctl restart "$SERVICE"
echo "code rolled back to $PREVIOUS." >&2
echo "If a migration already ran, restore the database too:" >&2
echo "  sudo systemctl stop $SERVICE" >&2
echo "  cp $BACKUPS/pre-update-$STAMP.db $DB && rm -f $DB-wal $DB-shm" >&2
echo "  sudo systemctl start $SERVICE" >&2
exit 1
