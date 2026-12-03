# Tests del backend

## Correr la suite

Desde `backend/`, con las dependencias de desarrollo instaladas
(`pip install --require-hashes -r requirements-dev.lock`, que incluye `pytest-xdist`):

```bash
python -m pytest -q -n auto     # en paralelo
python -m pytest -q             # en serie
```

`-n auto` lanza un worker por núcleo. No está en `addopts` a propósito: para
correr un archivo o un test suelto (`python -m pytest tests/test_x.py -k nombre`)
el arranque de los workers cuesta más de lo que se gana.

Para ver qué tarda: `python -m pytest -q -n auto --durations=20`.

## Los dos motores: SQLite y PostgreSQL

La misma suite corre sobre los dos motores y la CI (`.github/workflows/ci.yml`)
los corre a los dos en cada push.

- **SQLite (por defecto):** sin configurar nada. Cada worker usa un archivo
  temporal propio y las claves foráneas están activas, como en Postgres.
- **PostgreSQL:** con `TEST_DATABASE_URL` apuntando a un servidor al que se pueda
  conectar y crear bases. La base de esa URL solo se usa para conectarse: el
  `conftest.py` crea de cero `<base>_test_<worker>` (una por worker de xdist, por
  ejemplo `boxly_test_gw0`), la borra al arrancar y no toca las tablas de la
  base original. Cada conexión de prueba usa `lock_timeout=15s`: una carrera
  mal armada falla en vez de colgar la suite.

```bash
# Postgres descartable en Docker (nombre y puerto propios para no pisar otro)
docker run -d --name boxly-pg-test -e POSTGRES_PASSWORD=postgres -p 55432:5432 postgres:16
export TEST_DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:55432/postgres
python -m pytest -q -n auto
docker rm -f boxly-pg-test
```

En PowerShell, `$env:TEST_DATABASE_URL = "postgresql+psycopg2://..."`.

### Markers: lo que depende del motor

Declarados en `backend/pyproject.toml` y aplicados en `tests/conftest.py`:

- `@pytest.mark.solo_postgres`: el test solo tiene sentido contra Postgres
  (`SELECT ... FOR UPDATE` con threads reales, secuencias). En SQLite se saltea.
- `@pytest.mark.solo_sqlite`: la misma carrera simulada en un solo hilo (dos
  sesiones en un hilo, donde la segunda "espera" un lock de la primera). En
  Postgres esa variante se colgaría para siempre, así que se saltea y la cubre su
  par `solo_postgres` con threads.

Al escribir un test de concurrencia, el par es obligatorio: la variante con
threads para Postgres y la de un solo hilo para SQLite.

### Windows: antivirus que intercepta localhost

En Windows, un antivirus o firewall que inspecciona el tráfico a `localhost`
puede colgar pytest con `-n auto` (los workers no terminan de arrancar) y las
conexiones a Postgres (la suite espera una conexión que nunca llega). Si pasa,
excluir la carpeta del proyecto y `python.exe` del análisis en tiempo real, o,
mejor, correr la suite dentro de un contenedor Linux (`docker run` con el código
montado, o WSL2), donde no hay inspección de localhost.

## Por qué es rápida (tests/conftest.py)

La suite tardaba ~16 minutos en serie (más de 30 con la máquina cargada). Casi
todo el tiempo se iba en las fixtures, no en los tests:

1. **bcrypt a 4 rondas en tests.** Con el costo por defecto (12) cada hash
   tarda ~0,4 s y las fixtures crean muchos usuarios (varias tardaban 4-5 s
   solo en armar los datos). En `conftest.py` se reemplaza `bcrypt.gensalt` por
   una versión que usa 4 rondas. Los hashes siguen siendo bcrypt `$2b$` reales
   y `checkpw` lee las rondas de cada hash, así que los hashes fijos de 12
   rondas (el hash dummy anti-enumeración, el de la librería anterior) se
   verifican igual. La app en ejecución no se toca.
2. **SQLite con el journal en memoria.** Las fixtures hacen
   `drop_all`/`create_all` por test. Con el journal por defecto cada transacción
   crea y borra un archivo `-journal` en disco, lo que en Windows es lento. Con
   `PRAGMA journal_mode=MEMORY` y `synchronous=OFF` el ciclo baja de ~0,23 s a
   ~0,09 s. Transacciones, rollback y bloqueos entre conexiones se comportan
   igual; solo se pierde la recuperación ante un corte de luz, que en una base
   descartable no importa.
3. **pytest-xdist.** Cada worker es un proceso con su propia base (un archivo
   SQLite en `tempfile.mkdtemp()` o, con `TEST_DATABASE_URL`, su propia base de
   Postgres) y su propio rate limiter en memoria de slowapi, así que no
   comparten estado. Los archivos que escriben a disco usan `tmp_path`, que
   xdist ya separa por worker.

## Reglas para tests nuevos

- Escribir archivos solo en `tmp_path` (o monkeypatcheando `UPLOADS_DIR` a
  `tmp_path`), nunca en una ruta fija: dos workers la pisarían.
- Si un test enciende el rate limit, que lo haga con una fixture que lo
  restaure y llame a `limiter.reset()` al entrar y al salir (ver
  `limiter_activo` en `tests/test_auth_seguridad.py`).
- No depender del orden de ejecución: con `-n` cada worker corre un subconjunto
  distinto de tests.
