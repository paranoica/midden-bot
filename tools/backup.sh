#!/usr/bin/env bash
# Back up the one thing that cannot be regenerated: the raw log.
# Everything else in the database is a derivative and can be rebuilt by running the model again.
set -euo pipefail

DEST="${1:-backups}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DB="${MIDDEN_DB_PATH:-data/midden.db}"
EXPORTS="${MIDDEN_EXPORT_DIR:-projects}"

mkdir -p "$DEST"

if [ ! -f "$DB" ]; then
  echo "no database at $DB" >&2
  exit 1
fi

# sqlite3 .backup is the only safe way to copy a live WAL database; cp can catch a torn write.
if command -v sqlite3 >/dev/null 2>&1; then
  sqlite3 "$DB" ".backup '$DEST/midden-$STAMP.db'"
else
  python3 - "$DB" "$DEST/midden-$STAMP.db" <<'PY'
import sqlite3, sys
source = sqlite3.connect(sys.argv[1])
target = sqlite3.connect(sys.argv[2])
with target:
    source.backup(target)
source.close(); target.close()
PY
fi

if [ -d "$EXPORTS" ]; then
  tar -czf "$DEST/exports-$STAMP.tar.gz" "$EXPORTS"
fi

# Voice audio is deliberately NOT included, and there is normally none to include: an audio file is
# deleted as soon as its transcript is stored (decision:audio-retention). What survives on disk is
# the queue of recordings whose transcription failed, and those are retried, not archived.
find "$DEST" -name 'midden-*.db' -mtime +30 -delete
find "$DEST" -name 'exports-*.tar.gz' -mtime +30 -delete

echo "backup written: $DEST/midden-$STAMP.db"
