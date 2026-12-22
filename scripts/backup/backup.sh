#!/usr/bin/env bash
# Dagelijkse, versleutelde MongoDB-back-up van In Limbo (zie docs/BACKUP.md).
# mongodump (in de mongo-container) -> AES-256 versleuteld -> lokaal bewaard
# en geüpload naar Google Drive via rclone.
set -euo pipefail
umask 077

APP_DIR="${APP_DIR:-/opt/In-limbo}"
BACKUP_DIR="${BACKUP_DIR:-$APP_DIR/backups}"
PASS_FILE="${BACKUP_PASS_FILE:-$APP_DIR/.backup-passphrase}"
RCLONE_REMOTE="${RCLONE_REMOTE:-gdrive:inlimbo-backups}"
KEEP_LOCAL_DAYS="${KEEP_LOCAL_DAYS:-14}"
KEEP_REMOTE_DAYS="${KEEP_REMOTE_DAYS:-60}"
# Optioneel: ntfy-topic-URL (bv. https://ntfy.inlimbo.brussels/backup) voor een melding bij fouten.
NTFY_URL="${BACKUP_NTFY_URL:-}"

fail() {
  echo "BACKUP MISLUKT: $1" >&2
  [ -n "$NTFY_URL" ] && curl -fsS -H "Title: In Limbo back-up mislukt" -d "$1" "$NTFY_URL" >/dev/null 2>&1 || true
  exit 1
}
trap 'fail "onverwachte fout op regel $LINENO"' ERR

[ -s "$PASS_FILE" ] || fail "wachtwoordzin-bestand ontbreekt of is leeg: $PASS_FILE"
command -v rclone >/dev/null || fail "rclone is niet geïnstalleerd"
cd "$APP_DIR"

DB_NAME="$(grep -E '^DB_NAME=' .env 2>/dev/null | tail -n1 | cut -d= -f2- | tr -d '"' || true)"
DB_NAME="${DB_NAME:-inlimbo}"

mkdir -p "$BACKUP_DIR"
STAMP="$(date +%Y-%m-%d_%H%M%S)"
OUT="$BACKUP_DIR/${DB_NAME}-${STAMP}.archive.gz.enc"
TMP="$OUT.partial"

# pipefail: faalt mongodump of openssl, dan faalt de hele pijplijn.
docker compose exec -T mongo mongodump --quiet --db "$DB_NAME" --archive --gzip \
  | openssl enc -aes-256-cbc -pbkdf2 -iter 600000 -salt -pass "file:$PASS_FILE" -out "$TMP"
[ "$(stat -c %s "$TMP")" -gt 64 ] || fail "dump is leeg of ongeldig"

# Controle: het bestand moet met de wachtwoordzin volledig te ontsleutelen zijn.
openssl enc -d -aes-256-cbc -pbkdf2 -iter 600000 -pass "file:$PASS_FILE" -in "$TMP" >/dev/null \
  || fail "controle-ontsleuteling mislukt"
mv "$TMP" "$OUT"

rclone copy "$OUT" "$RCLONE_REMOTE" --quiet || fail "upload naar $RCLONE_REMOTE mislukt (lokale kopie staat in $BACKUP_DIR)"

# Opruimen: lokaal en op Drive.
find "$BACKUP_DIR" -name "${DB_NAME}-*.archive.gz.enc*" -mtime "+$KEEP_LOCAL_DAYS" -delete
rclone delete "$RCLONE_REMOTE" --min-age "${KEEP_REMOTE_DAYS}d" --quiet || echo "waarschuwing: opruimen op Drive mislukt" >&2

echo "Back-up klaar: $OUT ($(du -h "$OUT" | cut -f1)), geüpload naar $RCLONE_REMOTE"
