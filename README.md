<p align="center">
  <img src="frontend/src/assets/logo-boxly.png" alt="Logo de Boxly" width="96" />
</p>

<h1 align="center">Boxly</h1>

<p align="center">
  <strong>Sistema de gestión de taller mecánico automotriz</strong><br />
  Todo el taller, de la recepción a la entrega: clientes, vehículos, órdenes de trabajo, repuestos, turnos, cobros y pagos online, con portal para el cliente.
</p>

<p align="center">
  <img src="docs/capturas/ordenes.png" alt="Tablero de órdenes de Boxly: columnas por etapa como boxes del taller y tarjetas con modelo, patente, cliente y mecánico" />
</p>

Repositorio: [github.com/Antony27c/Boxly](https://github.com/Antony27c/Boxly)

## Contenido

- [Funcionalidades](#funcionalidades)
- [Capturas](#capturas)
- [Stack](#stack)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Puesta en marcha](#puesta-en-marcha)
- [Calidad: tests, lint y CI](#calidad-tests-lint-y-ci)
- [Seguridad](#seguridad)
- [Variables de entorno del backend](#variables-de-entorno-del-backend)
- [Integraciones](#integraciones)
- [API](#api)
- [Datos de demo](#datos-de-demo)
- [Despliegue](#despliegue)
- [Equipo](#equipo)

## Funcionalidades

- **Hoy:** la pantalla de inicio de cada rol con lo que hay que hacer en el día: turnos, autos listos para entregar, órdenes sin mecánico, cobros por aprobar y repuestos con stock bajo. Cada fila tiene su acción principal a un toque.
- **Órdenes de trabajo:** tablero por etapas (Pendiente → Ingresado → En diagnóstico → Esperando repuestos → Listo → Entregado, o Cancelado), donde cada columna es un box del taller. Cada orden lleva diagnóstico, repuestos, mano de obra, fotos por etapa e historial, y las cerradas ya no se pueden editar. El tablero trae las órdenes vigentes (abiertas, más las cerradas con el cobro todavía abierto) y las últimas cerradas; el resto del historial se pide aparte con "Ver cerradas", paginado.
- **Ingreso rápido por patente:** "Recibir un auto" busca la patente, sugiere coincidencias y crea la orden en pocos pasos, o recibe el auto desde un turno.
- **Clientes y vehículos:** alta guiada de cliente y vehículo, ficha técnica, libreta de service con el historial de órdenes e invitación por correo al portal. La invitación es un enlace de un solo uso que vence a las 72 horas. Los listados buscan en el servidor (`?q=`), sin bajar todos los clientes o vehículos al navegador.
- **Cobro y pagos online:** el mecánico propone el monto, recepción lo aprueba y el cliente paga desde su portal con Mercado Pago (sandbox). El webhook firmado confirma el pago y hay protección contra el doble cobro. Si Mercado Pago cobra una orden que ya no puede acreditarlo (ya estaba paga, el cobro se anuló o el monto cambió), el pago queda marcado **a devolver** con su motivo (`orden_pagada`, `cobro_anulado` o `monto_distinto`) para que el taller lo reintegre. Emitir un cobro tiene una sola vía: con el cobro emitido no se puede reemitir ni cambiar las líneas hasta anularlo (409 `cobro_emitido`).
- **Inventario:** el stock se muestra como una varilla de aceite con marcas MIN y MAX. Se descuenta solo al cargar repuestos en una orden y se devuelve al cancelar, siempre de forma atómica. Hay avisos de stock bajo (un aviso cada vez que el repuesto cruza el mínimo) e ingresos de mercadería, y un repuesto se puede borrar aunque tenga avisos: quedan como historial.
- **Agenda y turnos:** turnos cada 2 horas, con mecánico opcional y **un solo turno por horario en cada taller** (con o sin mecánico, respaldado por un índice único), más el calendario y los horarios de cada mecánico. Los días y horarios son los del taller (Argentina); los instantes se guardan en UTC.
- **Dashboard:** estética de tablero de auto, con velocímetro de autos en el taller, display de 7 segmentos, combustible, luces testigo para las alertas y termómetro de carga. Muestra balance, facturación, ingresos, ticket promedio y equipo por período, y exporta a CSV.
- **Portal del cliente:** sus vehículos, el seguimiento de cada orden como una ruta con un autito que avanza hasta la bandera de llegada, la línea de tiempo con fotos y el pago online.
- **Roles:** Administrador, Recepción, Mecánico y Cliente (y el Superadmin de la plataforma, que no ve datos de clientes). El mecánico solo ve los clientes, vehículos, turnos y órdenes vinculados a sus trabajos, y no ve ni carga precios.
- **Mi perfil (`/perfil`, todos los roles, también el superadmin):** cada persona edita su nombre y apellido, cambia su correo con confirmación (enlace de un solo uso, de 60 minutos, al correo nuevo; se avisa al viejo y las sesiones se cierran al confirmar), cambia su contraseña (cierra sus otras sesiones) y puede cerrar sesión en todos los dispositivos. Los campos de contraseña tienen un ojito para mostrarla. La apariencia y la accesibilidad quedan en Configuración (también para todos los roles).
- **Claves temporales:** una clave temporal obliga a elegir una propia antes de seguir: la reciben por correo el administrador de un taller nuevo y el personal al que el superadmin le restablece la clave (nadie la ve en pantalla), y también la que un administrador le pone a otra persona. Cerrar sesión invalida el token en el servidor.
- **Suscripción y planes:** el plan que elige el taller rige con el **próximo pago aprobado**, no al instante (queda como `plan_proximo`). Una demo vencida pasa a solo lectura por 3 días y después se suspende; mientras tanto el administrador puede dar de baja personal, que es la salida cuando la demo de Box Plus tenía más gente de la que admite Box.
- **Fotos:** las imágenes de las órdenes se sirven con URL firmada y con vencimiento (`/uploads/s/...`), solo a quien puede ver la orden.
- **Interfaz:** tema claro, oscuro o automático, diseño responsive con barra inferior en celular, preferencias de accesibilidad (reducir movimiento y texto grande), una sección de ayuda con preguntas frecuentes y detalles de taller (patente Mercosur, ilustraciones y texturas) que acompañan al dato sin taparlo.

## Capturas

### Hoy y Dashboard

| Hoy (administrador) | Dashboard |
|---|---|
| ![Pantalla Hoy con turnos del día, autos listos para entregar, órdenes sin mecánico y stock bajo](docs/capturas/hoy.png) | ![Dashboard estilo tablero de auto con balance, facturación, velocímetro del taller y ticket promedio](docs/capturas/dashboard.png) |

### Órdenes

| Detalle de una orden | Tablero en tema claro |
|---|---|
| ![Detalle de la orden OT-DEMO-10 con patente, cliente, mecánico y línea de tiempo por etapa](docs/capturas/orden-detalle.png) | ![Tablero de órdenes en tema claro](docs/capturas/ordenes-claro.png) |

### Vehículos e inventario

| Vehículos | Inventario |
|---|---|
| ![Tarjetas de vehículos con marca, modelo, patente Mercosur, año, color y cliente](docs/capturas/vehiculos.png) | ![Inventario con el stock como varilla de aceite y alertas de stock bajo](docs/capturas/inventario.png) |

### Portal del cliente

| Mis vehículos y órdenes | Seguimiento de una orden |
|---|---|
| ![Portal del cliente con sus vehículos, la orden lista para pagar y el seguimiento como ruta](docs/capturas/portal.png) | ![Seguimiento de la orden con la ruta por etapas, datos del trabajo e historial](docs/capturas/portal-orden.png) |

### Celular y acceso

| Hoy | Órdenes | Portal | Login |
|---|---|---|---|
| ![Pantalla Hoy en celular](docs/capturas/movil-hoy.png) | ![Tablero de órdenes en celular](docs/capturas/movil-ordenes.png) | ![Seguimiento de una orden en el portal desde el celular](docs/capturas/movil-portal-orden.png) | ![Pantalla de inicio de sesión con la ilustración del taller](docs/capturas/login.png) |

## Stack

| Capa | Tecnología |
|------|------------|
| Frontend | React 18 + Vite + Tailwind CSS + React Router (gráficos e ilustraciones en SVG propio, sin librerías extra) |
| Backend | Python 3.12 / FastAPI / SQLAlchemy / Pydantic / Alembic |
| Base de datos | PostgreSQL 16 |
| Autenticación | JWT (PyJWT) + bcrypt, con `token_version` para invalidar sesiones en el servidor |
| Pagos | Mercado Pago (sandbox) |
| Email | Gmail SMTP, o la API HTTPS de Resend o Brevo |
| Tests | pytest sobre SQLite y sobre PostgreSQL (backend) · Vitest + Testing Library (frontend) |
| CI | GitHub Actions |
| Despliegue | VPS con Docker Compose y Caddy (HTTPS automático) |

## Estructura del repositorio

```
Boxly/
├── backend/               # API FastAPI: auth, usuarios, clientes, vehículos, turnos, órdenes,
│   ├── app/               #   repuestos, pagos, portal, catálogo, mecánicos y métricas
│   ├── alembic/           # Migraciones de la base
│   ├── scripts/           # create_admin, seed_demo, seed_catalogo, probar_email y barrer_preapprovals
│   └── tests/             # Tests con pytest
├── frontend/              # Interfaz React + Vite
│   └── src/               # pages, components, services, hooks, context y test
├── docs/
│   ├── DER.md             # Modelo entidad-relación
│   ├── Tests.md           # Cómo correr las suites (SQLite y Postgres)
│   ├── DEPLOY.md          # Guía de despliegue en un VPS
│   ├── Contratos_API_Semana7.md   # Histórico; la fuente de verdad es el OpenAPI
│   └── capturas/          # Imágenes de este README
├── scripts/               # backup.sh y restore.sh de la base
├── docker-compose.yml     # db + api + web + caddy
├── Caddyfile
├── CHANGELOG.md
├── .env.prod.example
└── .github/workflows/ci.yml
```

## Puesta en marcha

Hace falta Python 3.12 y Node 20 (las versiones que usan la CI y los Dockerfiles) y PostgreSQL 16. Para una prueba rápida alcanza con SQLite (`DATABASE_URL=sqlite:///./boxly.db`).

### Backend

Desde `backend/`:

```bash
python -m venv venv
venv\Scripts\activate          # Windows (en Linux/macOS: source venv/bin/activate)
pip install --require-hashes -r requirements-dev.lock   # app + tests (pytest, httpx, ruff)
# solo la app (como en Docker): pip install --require-hashes -r requirements.lock
copy .env.example .env                # Linux/macOS: cp .env.example .env
```

**Dependencias.** `requirements.txt` y `requirements-dev.txt` son la fuente editable (solo
las directas); `requirements.lock` y `requirements-dev.lock` fijan todo, transitivas
incluidas, con hash. Docker y la CI instalan desde los locks. Después de tocar un
`requirements*.txt`, regenerarlos con [uv](https://docs.astral.sh/uv/) (`pip install uv`):

```bash
uv pip compile requirements.txt --universal --python-version 3.12 --generate-hashes -o requirements.lock
uv pip compile requirements-dev.txt --universal --python-version 3.12 --generate-hashes -o requirements-dev.lock
```

Para no tomar versiones recién publicadas, sumar `--exclude-newer <fecha de hace una semana>`. Después de regenerar, correr `pip-audit -r requirements.lock --require-hashes --disable-pip` (es el mismo chequeo que hace la CI).

Ajustar `backend/.env` (ver [las variables](#variables-de-entorno-del-backend)). Crear la base `boxly` en PostgreSQL y luego:

```bash
alembic upgrade head             # crea las tablas
python -m scripts.create_admin   # admin inicial: pide la contraseña por terminal (o BOXLY_ADMIN_PASSWORD)
python -m scripts.seed_demo      # datos de demo (se puede correr varias veces, no duplica)
uvicorn app.main:app --reload
```

La API queda en `http://127.0.0.1:8000`. La documentación interactiva está en `/docs`, **solo cuando `ENVIRONMENT=dev`** (en producción no se expone).

Para cambios de modelo: `alembic revision --autogenerate -m "descripcion del cambio"` y luego `alembic upgrade head`.

### Frontend

Desde `frontend/`:

```bash
npm install
copy .env.example .env          # Linux/macOS: cp .env.example .env
npm run dev
```

`VITE_API_URL` tiene que apuntar al backend (`http://localhost:8000` por defecto). La app queda en `http://localhost:5173`.

**Probar desde el celular o desde otra PC de la red:** `npx vite --mode lan --host`. En ese modo el frontend llama a `/api` en su mismo origen y Vite lo reenvía al backend (`BOXLY_API_PROXY`, por defecto `http://localhost:8000`), así que alcanza con abrir `http://<ip-de-la-pc>:5173` desde el otro dispositivo.

Para entrar, usar los [usuarios de demo](#datos-de-demo) (contraseña `Demo1234`).

## Calidad: tests, lint y CI

| | Comando | Qué cubre |
|---|---|---|
| Backend (SQLite) | `python -m pytest -q -n auto` (desde `backend/`) | Matriz de roles por router, máquina de estados de la orden, pagos (concurrencia, firma del webhook, reembolsos), integridad de datos, rendimiento de listados (N+1), seguridad de auth y config, aislamiento entre talleres y un flujo completo del taller por la API |
| Backend (PostgreSQL) | `TEST_DATABASE_URL=postgresql+psycopg2://usuario:clave@localhost:5432/boxly python -m pytest -q -n auto` | La misma suite contra Postgres: `FOR UPDATE`, claves foráneas, secuencias y el SQL de métricas como en producción. Cada worker usa su propia base `boxly_test_gwN`, que el conftest crea y borra |
| Frontend | `npm test` (desde `frontend/`) | Páginas y componentes con Vitest + Testing Library, incluidos los textos alternativos y `aria-label` de gráficos e ilustraciones |
| Lint | `npm run lint` · `ruff check .` | ESLint en cero en el frontend; ruff en el backend |

Dos markers de pytest separan lo que depende del motor: `solo_postgres` (carreras con threads sobre `FOR UPDATE`, secuencias) se saltea en SQLite, y `solo_sqlite` (la misma carrera simulada en un solo hilo) se saltea en Postgres, donde la cubre su par con threads. Cómo correr cada suite, y los problemas conocidos en Windows, en [`docs/Tests.md`](docs/Tests.md).

En cada push, **GitHub Actions** ([`ci.yml`](.github/workflows/ci.yml)) corre tres trabajos:

- **Backend:** instala desde `requirements-dev.lock`, aplica las migraciones de Alembic sobre PostgreSQL 16, corre pytest **dos veces** (sobre Postgres y sobre SQLite), `ruff check .` (si encuentra algo, frena el build) y `pip-audit` sobre `requirements.lock`.
- **Frontend:** `npm ci`, lint, build, tests y `npm audit --omit=dev --audit-level=high`.
- **Docker:** construye las imágenes del backend y del frontend, así un Dockerfile roto o un lock que no instala se detecta antes de desplegar.

## Seguridad

- **Arranque en producción:** con `ENVIRONMENT=prod` la app no arranca con un `JWT_SECRET_KEY` débil o de ejemplo, con `DEBUG=true` ni con `FRONTEND_URL` o `BACKEND_PUBLIC_URL` sin `https://`, y no expone `/docs` ni `/openapi.json`. Los scripts `seed_demo` (crea cuentas con clave conocida) y `create_admin` (rechaza claves de ejemplo y exige 12 o más caracteres con letras y números) frenan o se endurecen en producción.
- **Encabezados en Caddy:** HSTS, `Content-Security-Policy` (todo del mismo origen, con el hash del único script inline), `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy` y `Permissions-Policy`. Viven en el [`Caddyfile`](Caddyfile) y se explican en [`docs/DEPLOY.md`](docs/DEPLOY.md#encabezados-de-seguridad).
- **Login sin enumeración de usuarios:** los tiempos se igualan y el mensaje es siempre el mismo.
- **Rate limit** (slowapi): 5 por minuto por IP en `POST /auth/login`, `POST /auth/cambiar-password`, `POST /auth/activacion` y `POST /auth/activacion/info`; `POST /auth/cambiar-email/solicitar` 10 por hora por IP y 3 por hora por usuario; `POST /auth/cambiar-email/confirmar` 10 por minuto por IP; y además límites de intentos fallidos en 15 minutos: en el login, **5 por correo y por IP** (quien erra desde una IP no traba la cuenta desde otra) y un tope de **20 por correo** entre todas las IPs, cuenten o no con cuenta ese correo; `POST /auth/cambiar-password` y `POST /auth/cambiar-email/solicitar` comparten un tope de **5 contraseñas actuales incorrectas por usuario**, así un token robado no puede adivinar la clave probando por las dos rutas. Con `REDIS_URL` los contadores se comparten entre los workers de gunicorn; sin ella cada worker cuenta en su memoria, y si Redis se cae la API sigue con la memoria. La IP sale de `X-Forwarded-For` solo cuando la conexión viene del proxy de confianza (`FORWARDED_ALLOW_IPS`).
- **Sesiones:** `POST /auth/logout` invalida los tokens en el servidor, igual que cambiar la contraseña, desactivar al usuario o cerrarle las sesiones (`token_version`). Una clave temporal obliga a cambiarla: mientras tanto la API responde 403 `cambio_password_obligatorio` salvo para el perfil, el cambio de clave y el logout.
- **Invitaciones de un solo uso:** el enlace al portal lleva el token en el fragmento (`#token=`), que el navegador no manda al servidor ni queda en los logs del proxy; la activación lo recibe en el cuerpo de un `POST`. Vence a las 72 horas y, una vez activada la cuenta, no sirve de nuevo.
- **Fotos con URL firmada:** las imágenes de las órdenes no son archivos públicos: la API entrega una URL con firma HMAC y vencimiento (`IMAGENES_URL_TTL_SEGUNDOS`) solo a quien puede ver la orden. Se re-codifican con Pillow (sin EXIF ni GPS) y se limitan los píxeles antes de decodificar.
- **Aislamiento por taller:** cada usuario pertenece a un taller y un filtro automático de la sesión de base solo le deja ver y guardar filas de ese taller. Una matriz de tests cubre cada endpoint con ids de otro taller.
- **Modo soporte** (el superadmin entra a un taller con un acceso temporal que da el administrador): solo lectura, con `dni`, `telefono`, `email`, `direccion`, `cuit`, la IP y los destinatarios enmascarados; sin descargas (el respaldo en ZIP y el CSV de auditoría responden 403 `soporte_sin_descargas`) y con las URLs de fotos en `null`. Todo queda en la auditoría.
- **CSV sin fórmulas:** todos los CSV que exporta Boxly neutralizan las celdas que una planilla leería como fórmula (`=`, `+`, `-`, `@`, también con espacios delante).
- **Permisos por rol** en cada endpoint, cubiertos por una matriz de tests.
- **Pagos:** el webhook de Mercado Pago se valida con la firma `x-signature`, el pago se consulta a la API de MP sin confiar en el cuerpo, y un índice único evita dos pagos pendientes de la misma orden.
- **Datos:** los errores de base devuelven un `409` genérico sin mostrar SQL; restricciones `CHECK`, índices únicos e índices en las claves foráneas aseguran la integridad.
- **Dependencias e imágenes:** instalación con hashes (`--require-hashes`), `pip-audit` y `npm audit` en la CI, e imágenes de Docker con versión menor fija.

## Variables de entorno del backend

Todas se definen en `backend/.env` (partir de `.env.example`; en producción, el `.env` de la raíz que arma `.env.prod.example`). Las sensibles **nunca** se suben al repo. Las tablas siguen a [`backend/app/core/config.py`](backend/app/core/config.py); las pocas que se leen directo del entorno (no están en `Settings`) lo dicen en la descripción.

### Entorno y seguridad

| Variable | Default | Descripción |
|----------|---------|-------------|
| `ENVIRONMENT` | `dev` | `dev` o `prod`. En `prod` la app no arranca sin `JWT_SECRET_KEY` real (≥ 32 caracteres, sin placeholders) y con `DEBUG=true`, y no expone `/docs` ni `/openapi.json`. Si no hay correo configurado, la clave temporal y el enlace de cambio de correo van al log solo con `ENVIRONMENT=dev` **escrito a mano** (variable o `.env`); el `dev` por defecto no cuenta, así un staging sin la variable no loguea secretos y esas operaciones responden 502. |
| `DEBUG` | `false` | Modo debug. Habilita `POST /pagos/{id}/simular` (solo para el administrador) y permite crear pagos sin `MP_ACCESS_TOKEN`. Debe ser `false` en producción. |
| `RATE_LIMIT_ENABLED` | `true` | Rate limiting con slowapi. En `false` se desactiva (por ejemplo, para pruebas). Se lee directo del entorno. Límites: 5/minuto por IP en `POST /auth/login`, `/auth/cambiar-password`, `/auth/activacion` y `/auth/activacion/info` (el cambio de correo tiene los suyos, ver Seguridad), más, en 15 minutos, 5 intentos fallidos por correo y por IP (y 20 por correo en total) en el login, y 5 contraseñas actuales incorrectas por usuario entre `/auth/cambiar-password` y `/auth/cambiar-email/solicitar`; al superarlos responde `429`. |
| `REDIS_URL` | *(vacío)* | Opcional (ej. `redis://redis:6379/0`). Guarda los contadores del rate limit en Redis para que los compartan los workers de gunicorn; vacío = memoria de cada worker, que alcanza en dev. Si Redis se cae, la API sigue con la memoria. Se lee directo del entorno. |
| `FORWARDED_ALLOW_IPS` | `127.0.0.1` | IPs del proxy en las que confía el servidor para leer `X-Forwarded-For` (auditoría y límites por IP). IPs sueltas, no redes CIDR; nunca `*`. Lo lee uvicorn/gunicorn, no la app; en Docker Compose ya viene con la IP fija de Caddy. Ver [`docs/Despliegue.md`](docs/Despliegue.md). |
| `LOG_LEVEL` | `INFO` | Nivel de los logs. Se lee directo del entorno. |
| `JWT_SECRET_KEY` | *(vacío)* | Secreto para firmar los JWT. Generar con `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Obligatorio en producción; en dev, si queda vacío se usa uno inseguro de prueba (con warning en el log). |
| `JWT_ALGORITHM` | `HS256` | Algoritmo de firma del JWT. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Duración del token de acceso. |
| `IMAGENES_URL_TTL_SEGUNDOS` | `3600` | Vida de las URLs firmadas de las fotos de órdenes. Cada URL vale entre una y dos veces este tiempo: el vencimiento se redondea para que la URL no cambie en cada request y el navegador la cachee. |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Orígenes permitidos, separados por coma. |
| `APP_NAME` / `APP_VERSION` | `Boxly API` / `0.1.0` | Título y versión que muestran el OpenAPI y el panel de sistema. |

### Base de datos

| Variable | Default | Descripción |
|----------|---------|-------------|
| `DATABASE_URL` | — | Si está definida, tiene prioridad sobre `POSTGRES_*` (ej. `sqlite:///./boxly.db` para pruebas rápidas). |
| `POSTGRES_USER` | `postgres` | Usuario de PostgreSQL. |
| `POSTGRES_PASSWORD` | — | Contraseña de PostgreSQL. |
| `POSTGRES_HOST` | `localhost` | Host de PostgreSQL. |
| `POSTGRES_PORT` | `5432` | Puerto de PostgreSQL. |
| `POSTGRES_DB` | `boxly` | Nombre de la base. |

### Mercado Pago

| Variable | Default | Descripción |
|----------|---------|-------------|
| `MP_ACCESS_TOKEN` | — | Access Token de **prueba** de la cuenta de desarrollador de Mercado Pago. Sin token (y con `DEBUG=true`) los pagos se simulan en local. |
| `MP_WEBHOOK_SECRET` | — | Secreto para validar la firma `x-signature` de las notificaciones del webhook. Generar con `python -c "import secrets; print(secrets.token_urlsafe(48))"`. |
| `FRONTEND_URL` | `http://localhost:5173` | URL del frontend; Mercado Pago redirige ahí al terminar el pago y es la base de los enlaces de los correos (invitación al portal). En producción tiene que ser `https://`. |
| `BACKEND_PUBLIC_URL` | — | URL pública **https** del backend para el webhook (en local, con ngrok). Vacía = sin notificaciones de MP. |
| `BOXLY_MP_ACCESS_TOKEN` | — | Access Token de la cuenta de Mercado Pago **de Boxly** (distinta de la de los talleres), la que cobra las suscripciones mensuales. Sin token, `POST /suscripcion/cobro-automatico` responde 503; en dev con `DEBUG=true` el cobro se prueba con `POST /suscripcion/simular-cobro`. |
| `BOXLY_MP_WEBHOOK_SECRET` | — | Secreto para validar la firma de los webhooks de esa cuenta (`POST /suscripcion/webhook`). |

### Email (Gmail SMTP)

| Variable | Default | Descripción |
|----------|---------|-------------|
| `SMTP_HOST` | `smtp.gmail.com` | Servidor SMTP. |
| `SMTP_PORT` | `587` | Puerto SMTP (STARTTLS). |
| `SMTP_USER` | — | Cuenta de Gmail que envía los correos. |
| `SMTP_PASSWORD` | — | **App Password** de Google (no la contraseña de la cuenta). Se genera en la cuenta de Google → Seguridad → Verificación en 2 pasos → Contraseñas de aplicaciones. |
| `SMTP_FROM_NAME` | `Boxly Taller Mecánico` | Nombre del remitente. |
| `SOPORTE_EMAIL` | `soporte@boxly.systems` | Casilla de soporte de Boxly. |
| `SOLICITUDES_EMAIL` | vacío | Casilla que recibe un aviso por cada pedido de demo o de plan de la landing. Vacía: van a `SOPORTE_EMAIL`. |
| `SMTP_FROM_EMAIL` | — | Dirección del remitente; si está vacía usa `SMTP_USER`. |
| `SMTP_TLS` | `true` | Conexión cifrada. |
| `RESEND_API_KEY` | — | Opcional. Si está, los correos salen por la API HTTPS de Resend y se ignora el SMTP. El remitente tiene que ser de un dominio verificado en Resend. |
| `BREVO_API_KEY` | — | Opcional. Igual que Resend, con la API de Brevo; el remitente tiene que estar verificado en Brevo. |
| `TELEGRAM_BOT_TOKEN` | — | Opcional. Clave del bot de Telegram de Boxly (@BotFather). Sin ella, los avisos por Telegram no se ofrecen. |
| `TELEGRAM_BOT_USERNAME` | — | Opcional. Usuario del bot, para armar los enlaces del portal. |
| `WHATSAPP_TOKEN`, `WHATSAPP_NUMERO_ID`, `WHATSAPP_APP_SECRET`, `WHATSAPP_VERIFICACION` | — | Opcionales. Bot de WhatsApp de Boxly: [`docs/WhatsApp.md`](docs/WhatsApp.md). Si falta una, no atiende. |

Se usan para: invitación al portal del cliente, aviso de activación de cuenta, notificación de cambio de estado de la orden, aviso de cobro y la **clave temporal** del alta de un taller y del restablecimiento de clave del superadmin (esa clave solo viaja por correo: en producción, si el correo no sale, la operación responde 502 y no cambia nada).

### Solo para demo / scripts

`seed_demo` no corre con `ENVIRONMENT=prod`.

| Variable | Default | Descripción |
|----------|---------|-------------|
| `CLIENTE_PASSWORD_DNI` | `false` | **SOLO DEMO — insegura.** En `true`, un cliente sin cuenta puede entrar con su email y su DNI/CUIT como contraseña (la cuenta se crea en el primer login). Dejar en `false` fuera de una demo. |
| `BOXLY_ADMIN_EMAIL` | `admin@boxly.com` | Email del admin inicial (`scripts/create_admin.py`). |
| `BOXLY_ADMIN_PASSWORD` | — | Contraseña del admin inicial. Si falta, el script la pide por terminal. Con `ENVIRONMENT=prod` rechaza claves de ejemplo y exige 12 o más caracteres con letras y números. |
| `BOXLY_ADMIN_NOMBRE` / `BOXLY_ADMIN_APELLIDO` | `Admin` / `Boxly` | Nombre del admin inicial. |

## Integraciones

### Mercado Pago (sandbox)

1. Crear una aplicación en [Mercado Pago Developers](https://www.mercadopago.com.ar/developers) y copiar el **Access Token de prueba** en `MP_ACCESS_TOKEN`.
2. El cliente paga desde el portal (`/portal/pago`). El backend crea la preferencia con `costo_final` de la orden y Mercado Pago vuelve a `{FRONTEND_URL}/portal/pago/{aprobado|rechazado|pendiente}?pago_id=N`.
3. **Webhook:** Mercado Pago avisa a `{BACKEND_PUBLIC_URL}/api/v1/pagos/webhook`. En local hace falta exponer el backend con ngrok (`ngrok http 8000`) y poner la URL https en `BACKEND_PUBLIC_URL`. El backend consulta el pago a la API de MP (no confía en el cuerpo), valida la firma con `MP_WEBHOOK_SECRET` y actualiza el `Pago`.
4. **Sin token y con `DEBUG=true`** (solo dev): `url_pago` apunta a una pantalla interna y el administrador puede usar `POST /api/v1/pagos/{id}/simular` para aprobar o rechazar el pago a mano. En producción ese endpoint responde `404`.
5. Al volver del checkout, el frontend confirma el resultado con `POST /api/v1/pagos/{id}/confirmar`.

### Email con Gmail

Los correos salen por SMTP de Gmail. Gmail no acepta la contraseña normal: hay que generar una **App Password** (requiere verificación en 2 pasos) y ponerla en `SMTP_PASSWORD`. Si el servidor bloquea el SMTP saliente, con `RESEND_API_KEY` o `BREVO_API_KEY` los correos salen por HTTPS (`python -m scripts.probar_email destinatario@ejemplo.com` manda uno de prueba). Si falta configuración, los avisos quedan registrados como `omitido`/`fallido` en la tabla `notificaciones` sin romper la operación.

**Telegram.** Un solo bot de Boxly manda los avisos de todos los talleres con la función `telegram_automatico`: cambios de estado, cobros y turnos (nuevo, movido, confirmado, cancelado y recordatorio el día anterior, por cron: `docs/DEPLOY.md`). El cliente lo activa desde su portal con un enlace de un solo uso y lo apaga ahí o con `/baja`. Para probarlo en local: `python -m scripts.telegram_bot escuchar`; en el servidor, `python -m scripts.telegram_bot webhook` una sola vez (y de nuevo si cambia la clave).

## API

Base: `http://localhost:8000/api/v1`. Autenticación: `Authorization: Bearer <token>` en todo salvo `POST /auth/login`, `POST /auth/activacion`, `/auth/activacion/info` y `POST /auth/cambiar-email/confirmar`, `GET /publico/*`, `POST /publico/contacto` y los webhooks (`POST /pagos/webhook` y `POST /suscripcion/webhook`, que validan su firma).

La fuente de verdad de rutas, parámetros y esquemas es el OpenAPI: Swagger interactivo en `http://127.0.0.1:8000/docs` (**solo en dev**). [`docs/Contratos_API_Semana7.md`](docs/Contratos_API_Semana7.md) es un documento histórico de la semana 7; los contratos vigentes de plataforma y suscripciones están en [`docs/Plataforma.md`](docs/Plataforma.md) y [`docs/Suscripciones.md`](docs/Suscripciones.md). El rate limit está activo por defecto (`RATE_LIMIT_ENABLED`); al superarlo responde `429`.

Resumen de routers (roles: **A**dministrador, **R**ecepción, **M**ecánico, **C**liente, **S**uperadmin):

| Módulo | Qué expone | Quién accede |
|--------|-----------|--------------|
| `auth` | `POST /login`, `GET /me`, `PATCH /me` (nombre y apellido propios, 1 a 80 caracteres sin espacios de los costados; cualquier otro campo da 422; en modo soporte, 403), `POST /logout` (invalida los tokens en el servidor), `POST /cambiar-password` (contraseña actual + nueva; devuelve un token nuevo), `POST /cambiar-email/solicitar` (`{email_nuevo, password_actual}`: manda el enlace al correo nuevo y avisa al viejo; la respuesta es la misma si el correo ya tiene cuenta, y a ese dueño le llega un aviso) y `POST /cambiar-email/confirmar` (`{token}`, público: cambia el correo, sube `token_version` y, si es un cliente del portal, actualiza el correo de su ficha de cliente), `POST /activacion/info` y `POST /activacion` (con el token del enlace, 5 req/min cada uno). `GET /activacion?token=` queda como obsoleto | Público / autenticado |
| `users` | CRUD de usuarios (la clave que se pone a otra persona es temporal: la obliga a cambiarla) y `GET /users/mecanicos` (para asignar) | A (CRUD) · A+R (mecánicos) |
| `clientes` | CRUD de clientes, `?q=&limit=&offset=` y `POST /clientes/{id}/invitacion` (envía o reenvía el correo de activación del portal; el enlace es `{FRONTEND_URL}/activar#token=...`) | Lectura: personal (el mecánico solo los de sus órdenes) · Escritura y aviso: A+R |
| `vehiculos` | CRUD, `?q=&cliente_id=&limit=&offset=` y `GET /vehiculos/{id}/ordenes` (historial) | Lectura: personal (el mecánico solo los de sus órdenes) · Escritura: A+R |
| `turnos` | CRUD, `PUT /{id}/estado`, grilla cada 2 h, `mecanico_id` opcional y un solo turno vigente por horario en cada taller (si no, 409) | Lectura: personal (el mecánico solo los de sus órdenes) · Escritura: A+R |
| `ordenes` | `GET /ordenes?alcance=vigentes\|cerradas&estado&vehiculo_id&limit&offset` (total en `X-Total-Count`), `GET /estados`, `PATCH` (cambio de estado con comentario), detalles (`PATCH` para cotizar), imágenes, historial, cobro (`/cobro`, `/cobro/aprobar`, `/cobro/anular`), `/pago-local` y notificaciones | Lectura y cambio de estado: personal (mecánico solo las suyas) · Crear/eliminar y cobro: A+R |
| `repuestos` | CRUD, `?q=`, `GET /stock-bajo`, `GET /avisos` y `POST /avisos/{id}/leer`, y `POST /{id}/ingresos` (suma stock) | Lectura: personal · Escritura: A+R |
| `catalogo` | `GET /catalogo/marcas` y `GET /catalogo/modelos` (con `?q=`) | Cualquier usuario autenticado |
| `metricas` | `GET /metricas/mecanicos`, `/finanzas` y `/mejor-mecanico` | A |
| `mecanicos` | Horarios del mecánico (CRUD) y `GET /{id}/calendario` | Lectura: personal (el mecánico solo el suyo) · Escritura de horarios: A |
| `pagos` | `POST /pagos/webhook` (MP), `POST /pagos/ordenes/{id}`, `GET /{id}`, `POST /{id}/confirmar`, `POST /{id}/simular` (solo dev). Cada pago trae `motivo_devolucion` (`orden_pagada`, `cobro_anulado`, `monto_distinto` o `null`) cuando quedó a devolver | Webhook: público · Resto: A+C (cliente solo los suyos) |
| `portal` | `GET /mis-vehiculos`, `GET /mis-ordenes`, `GET /mis-ordenes/{id}` | C |
| `taller` | `GET`/`PUT /taller` (datos del taller), `GET /taller/respaldo` (ZIP de CSV del taller), `GET /taller/auditoria` y `/exportar` | A (cualquiera con sesión puede leer los datos) |
| `soporte` | Accesos de soporte del taller (`/soporte/accesos`, `/revocar`) y `GET /soporte/actividad` | A |
| `suscripcion` | `GET /suscripcion` (con `plan_proximo`), `GET /planes`, `PUT /plan` (elige el plan del próximo período), `GET /pagos`, cobro automático de Mercado Pago (`POST`/`DELETE /cobro-automatico`) y la encuesta de fin de demo | A (lectura: también R y M) |
| `terminos` | `GET /terminos` y `POST /terminos/aceptar` | A (aceptar) |
| `plataforma` | Talleres (alta con clave temporal por correo, suspender, reactivar, plan, adicionales, acceso), `POST /plataforma/usuarios/{id}/restablecer-password` y `/cerrar-sesiones`, planes, sistema, auditoría, solicitudes de contacto y encuestas | S |
| `publico` | `GET /publico/planes` y `POST /publico/contacto` (pedido de demo de la landing) | Público |

Además, `GET /health` (fuera del schema) y `GET /uploads/s/{vence}/{firma}/{ruta}` (fotos de órdenes con URL firmada).

**Errores con código estable.** Algunos 4xx llevan además un `codigo` en el JSON (`{"detail", "codigo"}`) para que el frontend no dependa del texto: `cobro_emitido` (409: el cobro ya está emitido, anularlo antes de reemitir o cambiar las líneas), `orden_pagada`, `cambio_password_obligatorio` (403: hay que elegir una clave propia antes de seguir), `soporte_sin_descargas` (403: en modo soporte no se descarga nada en claro), `soporte_sin_acceso`, `soporte_solo_lectura`, `suscripcion_solo_lectura`, `suscripcion_suspendida`, `taller_suspendido`, `limite_personal` y `plan_personal_excedido`. La lista completa está en [`backend/app/core/errores.py`](backend/app/core/errores.py).

## Datos de demo

`python -m scripts.seed_demo` carga el catálogo de marcas y modelos y datos de demo en **dos talleres**: el taller principal (id 1, el de siempre) y el **Taller Norte** (id 2). Cada uno tiene sus clientes, vehículos, repuestos, órdenes con historial, turnos y horarios; la unicidad de DNI, patente y código es por taller.

| Usuario | Taller | Rol | Para probar |
|---|---|---|---|
| `superadmin@boxly.com` | Plataforma | Superadmin | Panel de control: cuentas, auditoría y respaldo |
| `admin@boxly.com` | Taller principal | Administrador | Todo el sistema |
| `recepcion@boxly.com` | Taller principal | Recepción | Clientes, vehículos, turnos y órdenes |
| `mecanico@boxly.com` | Taller principal | Mecánico (Mario) | Solo sus órdenes y vehículos |
| `mecanico2@boxly.com` | Taller principal | Mecánico (Lucía) | Solo sus órdenes y vehículos |
| `cliente@boxly.com` | Taller principal | Cliente (Juan Perez) | Portal: tiene la orden `OT-DEMO-10` lista para pagar |
| `cliente2@boxly.com` | Taller principal | Cliente (Laura Gomez) | Portal: orden con pago rechazado y reintentado, y una cancelada |
| `admin2@boxly.com` | Taller Norte | Administrador | Solo ve los datos del Taller Norte |
| `recepcion2@boxly.com` | Taller Norte | Recepción | Clientes, vehículos, turnos y órdenes del Taller Norte |
| `mecanico3@boxly.com` | Taller Norte | Mecánico (Memo) | Solo sus órdenes del Taller Norte |
| `cliente3@boxly.com` | Taller Norte | Cliente (Pedro Sosa) | Portal del Taller Norte: orden `OT-NTE-2` lista |

Contraseña de todos: `Demo1234`.

**Multi-taller y privacidad:** cada usuario pertenece a un taller y solo ve los datos de ese taller; el superadmin opera la plataforma y no accede a datos de clientes salvo que el taller le otorgue un acceso de soporte temporal. El contrato completo está en [`docs/Plataforma.md`](docs/Plataforma.md).

Otros scripts: `python -m scripts.create_admin` (admin inicial) y `python -m scripts.seed_catalogo` (solo marcas y modelos). El único seed de datos es `python -m scripts.seed_demo`.

## Despliegue

El deploy es un **VPS con Docker Compose**: PostgreSQL, backend, frontend y Caddy con HTTPS automático, todos con healthcheck y logs con rotación. La guía paso a paso está en [`docs/DEPLOY.md`](docs/DEPLOY.md) (actualización, migraciones, encabezados de seguridad y restauración) y las variables de producción, en [`.env.prod.example`](.env.prod.example). Las notas sobre el proxy y la IP del cliente están en [`docs/Despliegue.md`](docs/Despliegue.md).

**Backups:** `scripts/backup.sh` genera el dump de PostgreSQL y el tar de las fotos con `SHA256SUMS`. Se pueden **cifrar con age** (con la clave pública: la privada no está en el servidor) y **copiar fuera del servidor con rclone**, porque un backup que queda solo en el VPS se pierde con el VPS. `scripts/restore.sh` los restaura verificando antes el checksum. Detalle y prueba de restore en [`docs/DEPLOY.md`](docs/DEPLOY.md#backups).

El backend expone `GET /health` (sin autenticación y fuera del schema de la API). Devuelve `200` con `{estado, db, version}` si la base responde y `503` con `{estado: "degradado", db: "error"}` si falla; es para un monitor que llegue a la API directo (Caddy solo enruta `/api/*` y `/uploads/*` hacia ella). El healthcheck de Docker de la API usa `GET /`, que solo comprueba que el proceso responda.

## Equipo

| Nombre | Rol |
|--------|-----|
| Antony Chocobar | Líder de proyecto / Scrum Master: autenticación, roles y DER |
| Julieta Andrea Cardozo | Frontend: clientes, vehículos, agenda y turnos |
| Gabriel Ulunqui | Backend: órdenes de trabajo y turnos |
| Pablo Romano | Backend y base de datos: PostgreSQL e inventario |

Trabajamos con Scrum adaptado, en sprints de 2 semanas, con un tablero en Trello (Por hacer / En progreso / Hecho).
