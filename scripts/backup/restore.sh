#!/usr/bin/env bash
# Terugzetten van een back-up gemaakt met backup.sh (zie docs/BACKUP.md).
#   restore.sh <bestand.archive.gz.enc>           -> test-herstel naar database "<naam>_restoretest" (veilig)
#   restore.sh <bestand.archive.gz.enc> --apply   -> OVERSCHRIJFT de live database (vraagt bevestiging)
set -euo pipefail
umask 077

FILE="${1:-}"; MODE="${2:-}"
[ -f "$FILE" ] || { echo "Gebruik: $0 <back-upbestand> [--apply]" >&2; exit 1; }
APP_DIR="${APP_DIR:-/opt/In-limbo}"
PASS_FILE="${BACKUP_PASS_FILE:-$APP_DIR/.backup-passphrase}"
[ -s "$PASS_FILE" ] || { echo "Wachtwoordzin-bestand ontbreekt: $PASS_FILE" >&2; exit 1; }
cd "$APP_DIR"

DB_NAME="$(grep -E '^DB_NAME=' .env 2>/dev/null | tail -n1 | cut -d= -f2- | tr -d '"' || true)"
DB_NAME="${DB_NAME:-inlimbo}"

if [ "$MODE" = "--apply" ]; then
  echo "WAARSCHUWING: dit vervangt de live database '$DB_NAME' door de inhoud van $FILE."
  read -r -p "Typ de databasenaam om te bevestigen: " ANSWER
  [ "$ANSWER" = "$DB_NAME" ] || { echo "Afgebroken."; exit 1; }
  ARGS=(--drop --nsInclude "${DB_NAME}.*")
else
  TARGET="${DB_NAME}_restoretest"
  echo "Test-herstel naar database '$TARGET' (live database blijft onaangeroerd)."
  ARGS=(--drop --nsInclude "${DB_NAME}.*" --nsFrom "${DB_NAME}.*" --nsTo "${TARGET}.*")
fi

openssl enc -d -aes-256-cbc -pbkdf2 -iter 600000 -pass "file:$PASS_FILE" -in "$FILE" \
  | docker compose exec -T mongo mongorestore --archive --gzip "${ARGS[@]}"
echo "Herstel klaar."
