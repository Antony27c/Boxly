# Cambios de Boxly

Resumen de la ronda de cambios de la auditoría (desde el 24 de noviembre de 2026), en
lenguaje de producto y agrupado por área. Los detalles técnicos están en el historial de
git y en los documentos de [`docs/`](docs/).

## 2026-12-03

### Seguridad

- Cerrar sesión ahora invalida la sesión también en el servidor, no solo en el navegador.
- Cada persona puede cambiar su propia contraseña desde Configuración, y al hacerlo se cierran sus otras sesiones.
- Quien entra con una contraseña temporal tiene que elegir una propia antes de usar el sistema.
- El administrador de un taller nuevo y el personal al que Boxly le restablece la clave reciben la contraseña temporal solo por correo: nadie la ve en pantalla.
- La invitación al portal del cliente es un enlace de un solo uso que ya no deja el token en la URL que ve el servidor.
- El login suma un límite por correo (además del límite por IP), y con Redis opcional los límites se comparten entre los procesos del servidor.
- Las fotos de las órdenes se entregan con una URL firmada que vence, y solo a quien puede ver la orden.
- Las fotos tienen un tope de tamaño en píxeles que se controla antes de procesarlas.
- En modo soporte Boxly no puede descargar nada con datos del taller (respaldo ni auditoría) y no ve las fotos.
- Los archivos CSV que exporta Boxly ya no pueden ejecutar fórmulas al abrirse en una planilla, ni siquiera con espacios delante.
- El sitio se sirve con encabezados de seguridad (HTTPS obligatorio, política de contenido, anti-embebido).
- Los datos de demo y la creación del administrador inicial se frenan en producción si usan claves de ejemplo o débiles.
- Las dependencias se instalan con hashes verificados y se actualizaron las que tenían vulnerabilidades conocidas (React Router y Vite).

### Pagos y cobros

- Un cobro de Mercado Pago que llega con el monto viejo, con la orden ya pagada o con el cobro anulado queda marcado "a devolver", con el motivo.
- El motivo de la devolución se ve en la orden y se puede registrar para varios pagos a la vez.
- Una vez emitido el cobro, no se puede emitir otro ni cambiar las líneas de la orden hasta anularlo.
- Hay una sola vía para emitir el cobro, y los montos tienen un tope razonable.
- El aviso de Mercado Pago bloquea primero la orden, para que dos avisos a la vez no la dejen en un estado inconsistente.
- El estado del correo de aviso del cobro refleja lo que respondió el proveedor.

### Órdenes y stock

- El tablero de órdenes carga las vigentes (las abiertas más las cerradas con el cobro todavía abierto) y las últimas cerradas; el resto del historial se pide paginado.
- Dos personas trabajando a la vez sobre la misma orden (líneas, estado, cobro) ya no se pisan.
- El código de cada orden nueva se calcula con una sola consulta, en vez de una por orden.
- Se puede borrar un repuesto aunque tenga avisos de stock: los avisos quedan como historial.
- El ajuste de stock se guarda en una sola operación.
- Un turno por horario en cada taller, con o sin mecánico, garantizado por la base de datos.
- La agenda, el calendario y los filtros de fechas usan los días del taller (Argentina), y las fechas se guardan en UTC.

### Suscripciones

- El plan que elige el taller rige con el próximo pago aprobado y no al instante: una demo o un piloto no suben de plan gratis.
- Un cobro de la suscripción con un monto distinto al del plan queda para revisión y no extiende el vencimiento.
- Con la demo vencida, el administrador puede dar de baja personal para entrar en el límite del plan que quiere.
- Con un plan próximo elegido, el límite de personal es el más restrictivo de los dos.

### Frontend

- Los listados de clientes y vehículos buscan en el servidor y no descargan todo para contar o elegir, con búsqueda con espera para no consultar en cada tecla.
- El modo soporte sobrevive a recargar la página, y cerrar sesión lo limpia.
- Las descargas (respaldo, auditoría) pasan por el cliente de la API, con la sesión.
- Pantalla "Elegí tu contraseña" y sección Configuración → Contraseña, con su ayuda.
- Hoy muestra los pagos a devolver; la orden anterior ya no queda en pantalla al abrir otra; el total de las líneas se calcula en un solo lugar.
- Usuarios, horarios, datos del taller y líneas de la orden se reorganizaron en componentes más chicos.

### Infraestructura

- Docker Compose con healthchecks en todos los servicios, versiones fijas de las imágenes y logs con rotación.
- Backups cifrados con age y copiados fuera del servidor con rclone; un `pg_dump` que falla corta el script en vez de dejar un respaldo vacío.
- Los respaldos `.db` locales no entran a git ni a las imágenes de Docker.
- La escritura de auditoría no frena al servidor, y los errores 500 también quedan auditados.
- Migraciones nuevas: plan próximo del taller, secuencias de Postgres alineadas, fechas en UTC, un turno por horario y cambio de clave obligatorio (ver [`docs/DEPLOY.md`](docs/DEPLOY.md#migraciones-de-la-auditoría-de-diciembre-de-2026)).

### Calidad

- La suite de tests corre sobre SQLite y sobre PostgreSQL, con las claves foráneas activas en los dos.
- Las carreras entre procesos se prueban con threads en Postgres, y queda una variante de un solo hilo para SQLite.
- La CI corre las dos suites, `ruff` (frena el build), `pip-audit`, `npm audit` y construye las imágenes de Docker.
- Documentación al día: README, guía de uso, despliegue, modelo de datos y contratos de plataforma y suscripciones.
