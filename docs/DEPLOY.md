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
| `MP_WEBHOOK_SECRET` | Secreto de la firma del webhook de pagos; sin él, en producción el webhook responde 401 |
| `BOXLY_MP_ACCESS_TOKEN` y `BOXLY_MP_WEBHOOK_SECRET` | Cuenta de Mercado Pago **de Boxly**, la que cobra las suscripciones de los talleres (sin ellas, el cobro automático responde 503) |
| `SMTP_*` (o `RESEND_API_KEY` / `BREVO_API_KEY`) | Gmail SMTP con contraseña de aplicación, o un proveedor por HTTPS. También envía la clave temporal del alta de talleres y del restablecimiento: sin correo configurado, en producción esas operaciones responden 502 |
| `TELEGRAM_BOT_TOKEN` y `TELEGRAM_BOT_USERNAME` | Opcionales: bot de los avisos por Telegram. Después de cargarlas y levantar la API: `docker compose exec api python -m scripts.telegram_bot webhook` |
| `WHATSAPP_*` | Opcionales: bot de WhatsApp de Boxly (`docs/WhatsApp.md`) |
| `BOXLY_ADMIN_PASSWORD` | Clave del primer administrador (en producción, 12 o más caracteres con letras y números, y no una de ejemplo) |
| `REDIS_URL` | Opcional. Con varios workers, comparte los contadores del rate limit; sin él, cada worker cuenta en su memoria |

La lista completa y comentada está en `.env.prod.example`; las variables que lee la
API están en `backend/app/core/config.py`.

```bash
# 3. Levantar todo (primera vez tarda: baja imágenes y compila)
docker compose up -d --build

# 4. Verificar
docker compose ps              # db, api, web y caddy "healthy"
docker compose logs -f api     # las migraciones corren solas al arrancar api
docker compose logs -f caddy
```

Cada servicio tiene su healthcheck en `docker-compose.yml`, y Compose arranca en
orden (`api` espera a `db` sano; `caddy` espera a `api` y a `web`):

| Servicio | Healthcheck |
| --- | --- |
| `db` | `pg_isready` contra el usuario y la base de `.env` |
| `api` | `GET /` a `127.0.0.1:8000` (el proceso responde; las migraciones ya corrieron). Hasta 60 s de margen al arrancar |
| `web` | `wget` a nginx |
| `caddy` | API de administración de Caddy en `127.0.0.1:2019` |

Para saber si la API llega a la base, `GET /health` (200 con `{estado, db, version}`
o 503): no lo publica Caddy (solo enruta `/api/*` y `/uploads/*`), se consulta desde
adentro con `docker compose exec api python -c "import urllib.request;print(urllib.request.urlopen('http://127.0.0.1:8000/health').status)"`.

Cuando el DNS ya propaga, `https://tudominio` sirve el frontend con certificado
válido (Caddy lo emite solo; los puertos 80/443 tienen que estar abiertos).

```bash
# 5. Crear el usuario administrador
#    (usa BOXLY_ADMIN_* del .env; si el usuario ya existe, no hace nada)
docker compose exec api python -m scripts.create_admin

# 6. Mercado Pago → ir a "Webhooks" del panel de desarrollador y registrar:
#    https://tudominio/api/v1/pagos/webhook
#    (y, en la cuenta de Boxly que cobra las suscripciones, https://tudominio/api/v1/suscripcion/webhook)
```

`create_admin` frena en producción con una clave de ejemplo o débil, y `seed_demo`
no corre con `ENVIRONMENT=prod`: los datos de demo son solo para desarrollo.

## Actualizar a una versión nueva

```bash
git pull
docker compose up -d --build    # recrea solo los servicios que cambiaron
docker compose logs -f api      # verificar que las migraciones corrieron bien
```

Las migraciones de Alembic corren automáticamente cada vez que arranca el
servicio `api` (`alembic upgrade head` en su entrypoint). **Antes de actualizar,
hacer un backup** (`bash scripts/backup.sh`): una migración que aborta deja el
servicio sin arrancar y los cambios de tipo de columna no se deshacen solos.

### Migraciones de la auditoría de diciembre de 2026

Se aplican en este orden. La tercera y la cuarta pueden pedir atención (columna "Ojo"):

| Migración | Qué hace | Ojo |
| --- | --- | --- |
| `b3e6d9f2a4c7` | `talleres.plan_proximo_codigo` (FK a `planes`): el plan que elige el taller rige con el próximo pago | — |
| `a7c2e5f9b130` | Alinea las secuencias de Postgres con el `MAX(id)` de cada tabla (el taller principal se insertó con `id = 1` explícito y el primer alta de taller chocaba con la PK) | No cambia datos; en SQLite no hace nada |
| `c4f8a2d6e913` | Fechas: los instantes (`ordenes`, `historial_estado`, `pagos`, `imagenes_orden`, `notificaciones`, `notificaciones_internas`) pasan a `timestamptz` leyendo lo guardado como UTC; `turnos.fecha_hora` pasa a `timestamp` sin zona (hora de pared del taller); `notificaciones_internas.repuesto_id` queda `ON DELETE SET NULL` | Supone que la sesión de Postgres estaba en UTC al guardar (la zona de la imagen oficial); la API ahora la fija. Reescribe columnas: con muchas filas tarda |
| `d2b7e4a9c615` | Reemplaza el índice único de turnos (`fecha_hora`, `mecanico_id`) por `uq_turnos_taller_fecha_hora` (`taller_id`, `fecha_hora`) donde `estado <> 'cancelado'`: un turno vigente por horario en cada taller | **Aborta** si ya hay dos turnos vigentes en el mismo horario de un taller, y muestra la lista: cancelar o mover uno de cada par a mano y volver a correr `docker compose up -d` |
| `c4f8a1d2e6b9` | `usuarios.debe_cambiar_password` (cambio de clave obligatorio con una clave temporal); las cuentas existentes quedan sin la marca | — |

## Backups

`scripts/backup.sh` genera un dump comprimido de PostgreSQL y un tar del
volumen `uploads` en `./backups/boxly-AAAAMMDD-HHMMSS/`, con un `SHA256SUMS`,
conservando los últimos 14 días (`DIAS_RETENCION` para cambiarlo).

El `pg_dump` va con `pipefail`: si falla, el script corta con error y no deja un
backup vacío con aspecto de bueno.

Cron diario, por ejemplo a las 3:00:

```bash
crontab -e
# 0 3 * * *  cd /ruta/al/proyecto && bash scripts/backup.sh >> backups/backup.log 2>&1
```

Si usás el bot de Telegram, sumá el recordatorio de los turnos de mañana. Va cada hora:
el script solo manda entre las 18 y las 21 de Argentina y una vez por turno.

```bash
# 0 * * * *  cd /ruta/al/proyecto && docker compose exec -T api python -m scripts.recordar_turnos >> backups/recordatorios.log 2>&1
```

Los recordatorios de service van igual (manda entre las 10 y las 13, por Telegram o correo):

```bash
# 5 * * * *  cd /ruta/al/proyecto && docker compose exec -T api python -m scripts.recordar_services >> backups/recordatorios.log 2>&1
```

El recordatorio de los presupuestos sin respuesta (uno solo, un día después de enviarlo, entre
las 10 y las 20):

```bash
# 10 * * * *  cd /ruta/al/proyecto && docker compose exec -T api python -m scripts.recordar_presupuestos >> backups/recordatorios.log 2>&1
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

## Dependencias reproducibles

Las imágenes y la CI instalan desde los locks con hash, no desde los `requirements*.txt`:

- Backend: `requirements.lock` (`pip install --require-hashes -r requirements.lock` en
  `backend/Dockerfile`; `requirements-dev.lock` suma las de desarrollo). Pip rechaza
  un paquete cuyo hash no coincide.
- Frontend: `npm ci` contra `package-lock.json`.

Para cambiar una dependencia del backend: editar `requirements.txt` (o
`requirements-dev.txt`), regenerar los locks con `uv pip compile ... --generate-hashes`
(los comandos están en el README) y `docker build backend` para comprobar que instala.
La CI corre `pip-audit` y `npm audit` en cada push.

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
