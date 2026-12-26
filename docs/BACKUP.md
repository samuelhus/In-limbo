# MongoDB-back-up

Elke nacht maakt `scripts/backup/backup.sh` een versleutelde dump van de database, bewaart die 14 dagen op de server (`/opt/In-limbo/backups`) en uploadt hem naar Google Drive (60 dagen bewaard). Bij een fout stopt het script met een foutcode en stuurt het optioneel een ntfy-melding.

**Zonder de wachtwoordzin zijn de back-ups onbruikbaar.** Het bestand op de server verdwijnt mee als de server verloren gaat, dus bewaar de zin ook in je wachtwoordmanager.

## Eenmalig instellen (op de server)

1. **rclone installeren:** `sudo apt install rclone` (of volg rclone.org/install).
2. **Wachtwoordzin aanmaken:**
   ```bash
   cd /opt/In-limbo
   openssl rand -base64 32 > .backup-passphrase && chmod 600 .backup-passphrase
   cat .backup-passphrase   # kopieer naar je wachtwoordmanager
   ```
3. **Google Drive koppelen** met `rclone config`:
   - `n` (nieuwe remote), naam `gdrive`, type `drive`.
   - Laat client id en secret leeg, kies scope **`drive.file`** (rclone ziet dan alleen bestanden die het zelf maakt, niet je hele Drive).
   - Op een server zonder browser: antwoord `n` bij "Use web browser" en voer het getoonde commando `rclone authorize "drive"` uit op je eigen computer. Plak het resultaat terug op de server.
   - Test: `rclone mkdir gdrive:inlimbo-backups && rclone lsd gdrive:`
4. **Een eerste back-up maken:** `/opt/In-limbo/scripts/backup/backup.sh`. Controleer dat het bestand in `backups/` staat en in de map `inlimbo-backups` op je Drive.
5. **Elke nacht automatisch:** `crontab -e` en voeg toe (uur is voorbeeld):
   ```
   30 3 * * * /opt/In-limbo/scripts/backup/backup.sh >> /var/log/inlimbo-backup.log 2>&1
   ```
   Optioneel een melding bij fouten: zet vóór het commando `BACKUP_NTFY_URL=https://ntfy.inlimbo.brussels/<topic>`.

Instellingen aanpasbaar via omgevingsvariabelen: `APP_DIR`, `BACKUP_DIR`, `BACKUP_PASS_FILE`, `RCLONE_REMOTE`, `KEEP_LOCAL_DAYS`, `KEEP_REMOTE_DAYS`.

## Terugzetten testen (doe dit minstens één keer)

```bash
cd /opt/In-limbo
scripts/backup/restore.sh backups/<bestand>.archive.gz.enc
```
Dit zet de dump in een aparte database `<naam>_restoretest` en raakt de live database niet aan. Controleer in de mongo-shell of de gegevens er staan:
```bash
docker compose exec mongo mongosh inlimbo_restoretest --eval 'db.users.countDocuments()'
```
Verwijder daarna de testdatabase: `docker compose exec mongo mongosh inlimbo_restoretest --eval 'db.dropDatabase()'`.

## Noodherstel (live database vervangen)

1. Haal het gewenste bestand uit Drive (`rclone copy gdrive:inlimbo-backups/<bestand> backups/`) of gebruik een lokale kopie.
2. Zet de wachtwoordzin terug in `/opt/In-limbo/.backup-passphrase` als de server nieuw is.
3. `scripts/backup/restore.sh backups/<bestand> --apply` en typ de databasenaam ter bevestiging. **Dit overschrijft de live database.**
4. Herstart de backend: `docker compose restart backend`.

## Wat niet in de back-up zit

Foto's en bijlagen staan bij Cloudinary en niet in MongoDB. De volumes van Umami en ntfy zijn niet inbegrepen.
