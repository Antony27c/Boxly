#!/usr/bin/env bash
#
# Backup de Boxly: dump de PostgreSQL + contenido del volumen uploads.
#
# Uso:   bash scripts/backup.sh
# Cron:  0 3 * * *  cd /ruta/al/proyecto && bash scripts/backup.sh >> backups/backup.log 2>&1
#
# Los backups quedan en ./backups/boxly-AAAAMMDD-HHMMSS/ y se conservan
# DIAS_RETENCION días (14 por defecto). backups/latest apunta al más nuevo.
#
# Opcional (variables de entorno o líneas del .env; ver docs/DEPLOY.md):
#   BACKUP_AGE_RECIPIENT  clave pública de age (age1...) o archivo de
#                         destinatarios: cifra los dumps antes de escribirlos
#                         (db.sql.gz.age, uploads.tar.gz.age).
#   BACKUP_RCLONE_REMOTE  remoto de rclone (ej. b2:boxly-backups/prod): copia
#                         cada backup fuera del servidor.
# Sin ninguna de las dos, el backup es el de siempre: local y sin cifrar.

set -euo pipefail
cd "$(dirname "$0")/.."

# Valor de una variable: primero el entorno y si no, su línea en .env. Se lee
# solo esa clave (no se hace `source` del .env: tiene valores con espacios).
config() {
  local valor="${!1:-}"
  if [ -z "$valor" ] && [ -f .env ]; then
    valor="$(grep -E "^$1=" .env | tail -n 1 | cut -d= -f2- | tr -d '\r' || true)"
  fi
  printf '%s' "$valor"
}

DIR_BACKUP="${BACKUP_DIR:-backups}"
DIAS_RETENCION="${DIAS_RETENCION:-14}"
AGE_RECIPIENT="$(config BACKUP_AGE_RECIPIENT)"
RCLONE_REMOTE="$(config BACKUP_RCLONE_REMOTE)"
FECHA="$(date +%Y%m%d-%H%M%S)"
NOMBRE="boxly-$FECHA"
DESTINO="$DIR_BACKUP/$NOMBRE"

EXT=""
if [ -n "$AGE_RECIPIENT" ]; then
  command -v age >/dev/null || { echo "[backup] Falta age (apt install age)"; exit 1; }
  EXT=".age"
  if [ -f "$AGE_RECIPIENT" ]; then AGE_ARGS=(-R "$AGE_RECIPIENT"); else AGE_ARGS=(-r "$AGE_RECIPIENT"); fi
fi
if [ -n "$RCLONE_REMOTE" ]; then
  command -v rclone >/dev/null || { echo "[backup] Falta rclone (https://rclone.org/install/)"; exit 1; }
  [ -n "$AGE_RECIPIENT" ] || echo "[backup] AVISO: se copia fuera del servidor SIN cifrar (definí BACKUP_AGE_RECIPIENT)"
fi

# Con age, el dump se cifra en el pipe: el texto plano nunca toca el disco.
cifrar() {
  if [ -n "$AGE_RECIPIENT" ]; then age "${AGE_ARGS[@]}"; else cat; fi
}

mkdir -p "$DESTINO"

echo "[backup] PostgreSQL -> $DESTINO/db.sql.gz$EXT"
# gzip va de este lado del pipe: dentro del contenedor (sh sin pipefail) un
# pg_dump fallido terminaba igual con estado 0 y un backup vacío. Así el
# `set -o pipefail` de arriba corta el script y no queda un backup roto.
docker compose exec -T db sh -c \
  'exec pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  | gzip | cifrar > "$DESTINO/db.sql.gz$EXT"

echo "[backup] uploads -> $DESTINO/uploads.tar.gz$EXT"
docker compose run --rm --no-deps -T api sh -c \
  'tar -czf - -C /app uploads' | cifrar > "$DESTINO/uploads.tar.gz$EXT"

# Sumas de control: restore.sh las verifica antes de tocar nada.
(cd "$DESTINO" && sha256sum db.sql.gz"$EXT" uploads.tar.gz"$EXT" > SHA256SUMS)

ln -sfn "$NOMBRE" "$DIR_BACKUP/latest"

if [ -n "$RCLONE_REMOTE" ]; then
  echo "[backup] Copiando a $RCLONE_REMOTE/$NOMBRE"
  rclone copy "$DESTINO" "$RCLONE_REMOTE/$NOMBRE"
  # La retención del remoto se maneja allá (regla de ciclo de vida del bucket).
fi

# Rotación local: borra los backups más viejos que DIAS_RETENCION días.
find "$DIR_BACKUP" -mindepth 1 -maxdepth 1 -type d -name 'boxly-*' \
  -mtime "+$DIAS_RETENCION" -exec rm -rf {} +

echo "[backup] Listo: $DESTINO"
du -sh "$DESTINO" 2>/dev/null || true
