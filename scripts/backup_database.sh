#!/usr/bin/env bash
set -euo pipefail

: "${PG_DUMP_URL:?Set PG_DUMP_URL to a PostgreSQL connection URL (do not commit it)}"

if ! command -v pg_dump >/dev/null 2>&1; then
  echo "pg_dump is required. Install the PostgreSQL client tools first." >&2
  exit 1
fi

backup_dir="${BACKUP_DIR:-backups/database}"
mkdir -p "$backup_dir"
timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
output="$backup_dir/paysplit-$timestamp.dump"

pg_dump --format=custom --no-owner --no-acl --file="$output" "$PG_DUMP_URL"
chmod 600 "$output"
echo "Database backup created: $output"
echo "Keep this file outside the repository and verify it by restoring to a separate test database."
