#!/usr/bin/env bash
# Daily MongoDB backup: gzip archive per run. Intended for cron, e.g.:
#   0 2 * * * /path/to/project_manager/scripts/backup-mongodb.sh >>/var/log/pmdb_backup.log 2>&1
#
# Reads backend/.env for MONGODB_URI and MONGODB_DB (optional overrides below).
# Requires mongodump on PATH (MongoDB Database Tools).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
ENV_FILE="${ENV_FILE:-$REPO_ROOT/backend/.env}"
BACKUP_ROOT="${BACKUP_ROOT:-$REPO_ROOT/backups/mongodb}"
# Remove archives older than this many days (0 = keep all)
RETAIN_DAYS="${RETAIN_DAYS:-30}"

if [[ -f "$ENV_FILE" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "$ENV_FILE"
  set +a
fi

MONGODB_URI="${MONGODB_URI:-mongodb://localhost:27017}"
MONGODB_DB="${MONGODB_DB:-project_manager}"

command -v mongodump >/dev/null 2>&1 || {
  echo "mongodump not found; install MongoDB Database Tools." >&2
  exit 1
}

mkdir -p "$BACKUP_ROOT"
STAMP="$(date +%Y%m%d_%H%M%S)"
ARCHIVE="$BACKUP_ROOT/${MONGODB_DB}_${STAMP}.archive.gz"

mongodump --uri="$MONGODB_URI" --db="$MONGODB_DB" --gzip --archive="$ARCHIVE"
chmod 600 "$ARCHIVE" 2>/dev/null || true
echo "$(date -Is) wrote $ARCHIVE"

if [[ "$RETAIN_DAYS" =~ ^[0-9]+$ ]] && (( RETAIN_DAYS > 0 )); then
  find "$BACKUP_ROOT" -maxdepth 1 -type f -name '*.archive.gz' -mtime "+$RETAIN_DAYS" -print -delete || true
fi
