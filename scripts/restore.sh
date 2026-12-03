#!/usr/bin/env bash
#
# Restaura un backup generado por scripts/backup.sh.
# OJO: reemplaza la base de datos y el contenido de uploads actuales.
#
# Uso:   bash scripts/restore.sh backups/boxly-AAAAMMDD-HHMMSS
#        bash scripts/restore.sh backups/boxly-AAAAMMDD-HHMMSS --yes   (sin confirmar)
#
# Backups cifrados (db.sql.gz.age, uploads.tar.gz.age): hace falta la clave
# privada de age, en un archivo indicado por BACKUP_AGE_IDENTITY:
#        BACKUP_AGE_IDENTITY=~/boxly-backup.key bash scripts/restore.sh backups/boxly-...
# Un backup que está solo en el remoto se baja antes con rclone (ver docs/DEPLOY.md).

set -euo pipefail
cd "$(dirname "$0")/.."

ORIGEN="${1:-}"
if [ -z "$ORIGEN" ]; then
  echo "Uso: $0 <carpeta-del-backup> [--yes]"
  exit 1
fi
SIN_CONFIRMAR="${2:-}"

# Cifrado o no, según los archivos que haya en la carpeta.
EXT=""
[ -f "$ORIGEN/db.sql.gz.age" ] && EXT=".age"
[ -f "$ORIGEN/db.sql.gz$EXT" ] || { echo "No existe $ORIGEN/db.sql.gz$EXT"; exit 1; }
[ -f "$ORIGEN/uploads.tar.gz$EXT" ] || { echo "No existe $ORIGEN/uploads.tar.gz$EXT"; exit 1; }

if [ -n "$EXT" ]; then
  command -v age >/dev/null || { echo "Falta age (apt install age)"; exit 1; }
  [ -f "${BACKUP_AGE_IDENTITY:-}" ] || {
    echo "Backup cifrado: definí BACKUP_AGE_IDENTITY con el archivo de la clave privada de age"
    exit 1
  }
fi

# Backups nuevos traen SHA256SUMS: un archivo corrupto o incompleto se
# detecta antes de borrar nada. Los viejos (sin el archivo) se aceptan igual.
if [ -f "$ORIGEN/SHA256SUMS" ]; then
  (cd "$ORIGEN" && sha256sum -c --quiet SHA256SUMS) || { echo "Las sumas de control no coinciden"; exit 1; }
fi

descifrar() {
  if [ -n "$EXT" ]; then age -d -i "$BACKUP_AGE_IDENTITY" "$1"; else cat "$1"; fi
}

cat <<EOF
Se va a restaurar:
  base de datos <- $ORIGEN/db.sql.gz$EXT      (SE REEMPLAZA la actual)
  uploads       <- $ORIGEN/uploads.tar.gz$EXT (SE REEMPLAZA el contenido actual)

EOF

if [ "$SIN_CONFIRMAR" != "--yes" ]; then
  read -r -p "Escribí 'si' para confirmar: " RESPUESTA
  [ "$RESPUESTA" = "si" ] || { echo "Cancelado."; exit 1; }
fi

# Con age, se prueba descifrar antes de borrar: una clave equivocada no deja
# la base vacía.
if [ -n "$EXT" ]; then
  descifrar "$ORIGEN/db.sql.gz$EXT" | gzip -t || { echo "No se pudo descifrar el backup"; exit 1; }
fi

echo "[restore] Recreando la base de datos…"
docker compose exec -T db sh -c \
  'psql -U "$POSTGRES_USER" -d postgres -v ON_ERROR_STOP=1 \
   -c "DROP DATABASE IF EXISTS \"$POSTGRES_DB\" WITH (FORCE);" \
   -c "CREATE DATABASE \"$POSTGRES_DB\";"'

echo "[restore] Cargando el dump…"
descifrar "$ORIGEN/db.sql.gz$EXT" | gunzip -c | docker compose exec -T db sh -c \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -q'

echo "[restore] Restaurando uploads…"
# /app/uploads es un volumen montado: no se puede borrar el punto de montaje,
# solo su contenido. El tar trae la carpeta uploads/ y se descomprime en /app.
descifrar "$ORIGEN/uploads.tar.gz$EXT" | docker compose run --rm --no-deps -T api sh -c \
  'find /app/uploads -mindepth 1 -delete && tar -xzf - -C /app'

echo "[restore] Reiniciando la API…"
docker compose restart api

echo "[restore] Listo."
