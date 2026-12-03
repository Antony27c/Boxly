# Deploy de Boxly en un VPS con Docker Compose

Boxly en producción: API FastAPI + PostgreSQL + frontend estático (React/Vite)
detrás de Caddy, que emite el HTTPS automáticamente. Todo arranca con
`docker compose up -d`.

## Requisitos del VPS

- Ubuntu 22.04/24.04 (o similar) con ~2 GB de RAM libres.
- Docker Engine + plugin Compose:
  <https://docs.docker.com/engine/install/> (`docker compose version` tiene que responder).
- Un dominio con registro DNS tipo **A** apuntando a la IP pública del VPS.
- Puertos **80** y **443** abiertos (Caddy los usa para HTTP→HTTPS y el desafío ACME).

## Primer deploy, paso a paso

```bash
# 1. Subir el código al VPS (git clone o rsync de la carpeta del proyecto)
cd boxly                 # la carpeta del clon: la raíz donde está docker-compose.yml

# 2. Crear la configuración y completarla
cp .env.prod.example .env
nano .env
```

En `.env` completar como mínimo:

| Variable | Qué poner |
| --- | --- |
| `DOMINIO` | El dominio, sin `https://` (ej. `taller.example.com`) |
| `POSTGRES_PASSWORD` | Clave larga y aleatoria, solo letras y números (`openssl rand -hex 24`); compose arma con ella la `DATABASE_URL` de la API |
| `JWT_SECRET_KEY` | Generar con `openssl rand -hex 32` |
| `MP_ACCESS_TOKEN` | Access Token de **producción** de Mercado Pago |
| `SMTP_*` | Gmail SMTP con contraseña de aplicación |
| `BOXLY_ADMIN_PASSWORD` | Clave del primer administrador |

```bash
# 3. Levantar todo (primera vez tarda: baja imágenes y compila)
docker compose up -d --build

# 4. Verificar
docker compose ps              # db, api, web y caddy "healthy"
docker compose logs -f api     # las migraciones corren solas al arrancar api
docker compose logs -f caddy
```

Cuando el DNS ya propaga, `https://tudominio` sirve el frontend con certificado
válido (Caddy lo emite solo; los puertos 80/443 tienen que estar abiertos).

```bash
# 5. Crear el usuario administrador
#    (usa BOXLY_ADMIN_* del .env; si el usuario ya existe, no hace nada)
docker compose exec api python -m scripts.create_admin

# 6. Mercado Pago → ir a "Webhooks" del panel de desarrollador y registrar:
#    https://tudominio/api/v1/pagos/webhook
```

## Actualizar a una versión nueva

```bash
git pull
docker compose up -d --build    # recrea solo los servicios que cambiaron
docker compose logs -f api      # verificar que las migraciones corrieron bien
```

Las migraciones de Alembic corren automáticamente cada vez que arranca el
servicio `api` (`alembic upgrade head` en su entrypoint).

## Backups

`scripts/backup.sh` genera un dump comprimido de PostgreSQL y un tar del
volumen `uploads` en `./backups/boxly-AAAAMMDD-HHMMSS/`, con un `SHA256SUMS`,
conservando los últimos 14 días (`DIAS_RETENCION` para cambiarlo).

Cron diario, por ejemplo a las 3:00:

```bash
crontab -e
# 0 3 * * *  cd /ruta/al/proyecto && bash scripts/backup.sh >> backups/backup.log 2>&1
```

Un backup que queda solo en el VPS se pierde junto con el VPS, y sin cifrar
expone los datos de todos los talleres. Cifrado y copia externa se activan con
variables del `.env` (o del entorno del cron); sin ellas el backup es local y
sin cifrar, como siempre.

### Cifrado con age

Se cifra con la **clave pública**: la privada no está en el servidor, así que
quien entre al VPS no puede leer los backups.

```bash
sudo apt install age
# En TU computadora (no en el VPS): generar el par de claves.
age-keygen -o boxly-backup.key     # imprime "Public key: age1..."
# Guardar boxly-backup.key en un lugar seguro (gestor de contraseñas).
# Sin ella los backups NO se pueden restaurar.
```

En el `.env` del VPS: `BACKUP_AGE_RECIPIENT=age1...` (la clave pública, o la
ruta a un archivo con varias, una por línea). Los archivos pasan a ser
`db.sql.gz.age` y `uploads.tar.gz.age`; el dump se cifra en el pipe, sin dejar
texto plano en disco.

### Copia fuera del servidor con rclone

```bash
sudo apt install rclone
rclone config        # crear un remoto: Backblaze B2, S3, Google Drive, etc.
```

En el `.env`: `BACKUP_RCLONE_REMOTE=b2:boxly-backups/prod` (remoto y carpeta).
Cada backup se copia a `<remoto>/boxly-AAAAMMDD-HHMMSS/`. La retención del
remoto se configura allá (regla de ciclo de vida del bucket): el script solo
rota los backups locales. Si rclone falla, el script termina con error (el
backup local queda) y se ve en `backups/backup.log`.

## Restaurar un backup

```bash
bash scripts/restore.sh backups/boxly-20260101-030000
# pide confirmación; --yes la salta (para automatizar)

# Backup cifrado: hace falta la clave privada (copiarla al servidor solo para
# restaurar y borrarla después).
BACKUP_AGE_IDENTITY=~/boxly-backup.key bash scripts/restore.sh backups/boxly-20260101-030000

# Backup que está solo en el remoto: bajarlo primero.
rclone copy b2:boxly-backups/prod/boxly-20260101-030000 backups/boxly-20260101-030000
```

**Ojo:** borra la base de datos actual y reemplaza `uploads` antes de cargar
el backup. Hacerlo con la API detenida o aceptar el `restart` final que hace el
script. Antes de borrar nada verifica `SHA256SUMS` y, si está cifrado, que la
clave descifre.

### Prueba de restore (al configurar los backups y después cada tanto)

Un backup que nunca se restauró no está probado. La prueba se hace en **otra
máquina** (una VM descartable o una computadora con Docker), nunca en
producción, porque el restore reemplaza la base:

```bash
# 1. Clonar el proyecto y crear un .env de prueba (otro JWT_SECRET_KEY,
#    MP_ACCESS_TOKEN vacío para no cobrar nada, DOMINIO=localhost).
git clone <repo> boxly-prueba && cd boxly-prueba
cp .env.prod.example .env && nano .env

# 2. Levantar solo la base y la API.
docker compose up -d --build db api

# 3. Bajar el último backup del remoto (o copiarlo con scp) y restaurarlo.
rclone copy b2:boxly-backups/prod/boxly-20260101-030000 backups/boxly-20260101-030000
BACKUP_AGE_IDENTITY=~/boxly-backup.key bash scripts/restore.sh backups/boxly-20260101-030000 --yes

# 4. Comprobar que los datos están y son de la fecha esperada.
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -c "SELECT count(*) AS talleres FROM talleres;" \
  -c "SELECT count(*) AS ordenes, max(fecha_ingreso) AS ultima FROM ordenes;"'
docker compose run --rm --no-deps api sh -c 'find /app/uploads -type f | wc -l'

# 5. Borrar todo al terminar (incluye los volúmenes de la prueba).
docker compose down -v
```

Anotá la fecha de la prueba y cuánto tardó: es el tiempo real de recuperación.

## Logs y diagnóstico

```bash
docker compose logs -f api      # API (uvicorn/gunicorn + migraciones)
docker compose logs -f web      # nginx del frontend
docker compose logs -f caddy    # HTTPS, certificados y enrutado
docker compose logs -f db       # PostgreSQL
docker compose ps               # estado y healthchecks
docker compose exec api python -c "import urllib.request;print(urllib.request.urlopen('http://127.0.0.1:8000/').status)"
```

## Encabezados de seguridad

Los pone Caddy (`Caddyfile`, bloque `(seguridad)`) en todas las respuestas;
nginx (`frontend/nginx.conf`) solo maneja el caché.

| Encabezado | Valor | Por qué |
| --- | --- | --- |
| `Strict-Transport-Security` | `max-age=31536000` | Solo HTTPS por un año. Sin `includeSubDomains` ni `preload` hasta confirmar que todos los subdominios tienen HTTPS. |
| `Content-Security-Policy` | `default-src 'self'` y afines | Todo (bundle, fuentes de `@fontsource`, API, fotos) sale del mismo origen. |
| `X-Frame-Options` y `frame-ancestors 'none'` | `DENY` | Nadie puede embeber Boxly en un iframe (clickjacking). |
| `X-Content-Type-Options` | `nosniff` | El navegador respeta el Content-Type (fotos subidas incluidas). |
| `Referrer-Policy` | `strict-origin-when-cross-origin` | Al salir a Mercado Pago o WhatsApp solo viaja el dominio, no la ruta. |
| `Permissions-Policy` | cámara, micrófono, geolocalización, pagos y USB apagados | La app no los usa. Subir fotos con `<input type="file">` no necesita el permiso de cámara. |

Detalles de la CSP:

- `script-src 'self'` más un hash: el del script inline de `frontend/index.html`
  que aplica el tema oscuro antes del primer pintado (el navegador lo calcula
  con fin de línea LF, aunque el archivo tenga CRLF). **Si se cambia ese
  script, hay que actualizar el hash**: `frontend/src/test/csp.test.js` falla y
  muestra el nuevo.
- `style-src 'self'`: Vite extrae el CSS a archivos y React aplica los
  `style={...}` por CSSOM, que la CSP permite.
- `img-src 'self' data:`: el CSS de Tailwind trae íconos SVG embebidos como `data:`.
- `connect-src 'self'`: la API va al mismo origen (`VITE_API_URL` vacío). Si
  alguna vez se compila con otra URL, sumar ese origen.
- Mercado Pago no se carga dentro de Boxly: el checkout y la suscripción son
  una redirección (`window.location`), que la CSP no restringe. Si se sumara el
  SDK o el Brick de MP, hay que agregar sus orígenes en `script-src`,
  `frame-src` y `connect-src`.

Para revisarlos en producción:

```bash
curl -sI https://tudominio/ | grep -iE "strict|content-security|x-frame|referrer|permissions|nosniff|cache-control"
```

y abrir la consola del navegador: una violación de CSP aparece como un error
`Refused to ...`.

## Versiones de las imágenes

Las imágenes llevan la versión menor fija (`postgres:16.16-alpine`,
`caddy:2.11-alpine`, y `nginx:1.30-alpine` en `frontend/Dockerfile`), para que
un rebuild no cambie de versión sin aviso. Para actualizar: cambiar el tag,
`docker compose up -d --build` y revisar `docker compose ps` y los logs. En
Postgres, subir solo dentro de la misma versión mayor (16.x): cambiar de mayor
necesita `pg_dump` y restore.

Los logs de los contenedores rotan solos (json-file, 5 archivos de 10 MB por
servicio; ver `x-logging` en `docker-compose.yml`).

## Notas

- La API **no** expone puerto público: solo Caddy le habla por la red interna
  de compose. Todo el tráfico entra por `https://DOMINIO`.
- `/api/*` y `/uploads/*` van a `api:8000`; el resto al frontend (`web:80`).
- El frontend se compila con `VITE_API_URL` vacío: las llamadas a la API son
  relativas al mismo origen y las resuelve Caddy. No hace falta tocarla salvo
  que la API viviera en otro dominio.
- `uploads/` vive en el volumen `uploads` de compose: sobrevive a
  `docker compose down` y a rebuilds. `pgdata` guarda la base de datos.
- Mantenimiento ocasional: `docker system prune` y revisar `docker compose ps`.
