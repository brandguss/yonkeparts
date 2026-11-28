#!/bin/sh
# Respaldo diario de la base de datos (pg_dump) y de las fotos (media).
# Corre dentro del servicio «backup» de docker-compose. Guarda en ./backups y borra los de más de BACKUP_KEEP_DAYS días.
set -eu

KEEP="${BACKUP_KEEP_DAYS:-14}"
HOUR="${BACKUP_HOUR:-4}"
DEST=/backups

run_backup() {
  stamp=$(date +%Y-%m-%d_%H%M)
  echo "[respaldo] $stamp: base de datos"
  pg_dump --no-owner --format=custom --file="$DEST/db_$stamp.dump"
  echo "[respaldo] $stamp: fotos"
  tar -czf "$DEST/media_$stamp.tar.gz" -C /media .
  find "$DEST" -type f \( -name 'db_*.dump' -o -name 'media_*.tar.gz' \) -mtime +"$KEEP" -delete
  echo "[respaldo] listo; se conservan $KEEP días"
}

mkdir -p "$DEST"
last=""
while true; do
  today=$(date +%Y-%m-%d)
  if [ "$(date +%H)" -ge "$HOUR" ] && [ "$last" != "$today" ]; then
    run_backup || echo "[respaldo] ERROR: revisa la conexión a la base de datos"
    last="$today"
  fi
  sleep 300
done
