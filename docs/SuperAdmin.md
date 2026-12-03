# Superadmin y panel del taller: contrato de la API

Este documento nació cuando el superadmin administraba un único taller con rutas
`/api/v1/admin/*`. Con el multi-taller (`docs/Plataforma.md`) esas rutas **se
eliminaron**: la plataforma vive bajo `/api/v1/plataforma/*` (solo superadmin) y lo
que es de un taller, bajo `/api/v1/taller/*` (administrador del taller). Acá queda el
contrato vigente de las cuentas, la auditoría, los datos del taller y el sistema y
respaldo; la fuente de verdad de rutas y esquemas es el OpenAPI (`/docs`, solo en dev).

Rol `superadmin`: es el operador de la plataforma, no tiene taller (`usuarios.taller_id`
es NULL) y **no pasa los controles de rol del personal** (`require_roles` no lo deja
pasar y `ROLES_PERSONAL` no lo incluye). Las rutas de plataforma usan `SuperAdminUser`
(`app/core/dependencies.py`): cualquier otro rol recibe `403`, y sin token `401`. Entra a
los datos de un taller solo con un acceso de soporte que el taller le otorga
(`docs/Plataforma.md`, P2).

Listados paginados: `limit` (1–100, por defecto 20) y `offset`, total en el header
`X-Total-Count`, como el resto de la API (`app/schemas/paginacion.py`).

## B1. Roles y cuentas (`app/api/v1/users`, `app/api/v1/plataforma_talleres`)

Reglas en `/api/v1/users` (las usa el administrador del taller; el detalle está en
`docs/Plataforma.md`, P1):
- El administrador gestiona a todo el personal de su taller, incluidos otros
  administradores. Nadie del taller puede crear ni asignar el rol `superadmin`: `403`
  `"No se puede crear ni asignar el rol superadmin"`. El superadmin se crea con
  `python -m scripts.create_admin --superadmin`.
- No se puede desactivar ni quitar el rol al último administrador activo del taller:
  `409` `"Tiene que quedar al menos un administrador activo en el taller"`.
- Nadie puede desactivarse a sí mismo: `409` `"No podés desactivar tu propio usuario"`.

Rutas del superadmin sobre el personal de un taller:

| Método | Ruta | Respuesta |
| --- | --- | --- |
| POST | `/api/v1/plataforma/usuarios/{id}/restablecer-password` | `{detail}`. La contraseña temporal va **solo por correo** a la persona (el superadmin nunca la ve), sube `token_version` y deja el cambio obligatorio en el primer ingreso. Si el correo no sale: `502` y la clave no cambia. |
| POST | `/api/v1/plataforma/usuarios/{id}/cerrar-sesiones` | `200` `{detail}`. Sube `token_version`. |

Las dos valen solo para personal (administrador, recepción o mecánico); con un cliente
responden `404`.

## B2. Auditoría (`app/core/auditoria.py`, `app/api/v1/admin_auditoria`)

El middleware registra cada `POST/PUT/PATCH/DELETE` bajo `/api/v1` después de
responder: usuario (del JWT, si lo hay), método, ruta, `entidad` (primer segmento
después de `/api/v1/`, por ejemplo `ordenes`), `entidad_id` (primer segmento
numérico de la ruta), código HTTP, IP y el `taller_id` del usuario. En
`POST /api/v1/auth/login` guarda en `usuario_email` el email intentado (nunca la
contraseña), así quedan visibles los intentos fallidos. Un error al registrar nunca
rompe la respuesta. En modo soporte se registra toda request, también los GET.

`AuditoriaResponse`: `id, creado_en, usuario_id, usuario_email, rol, metodo, ruta,
entidad, entidad_id, estado_http, ip, detalle`.

| Método | Ruta | Quién | Respuesta |
| --- | --- | --- | --- |
| GET | `/api/v1/taller/auditoria` | administrador | `list[AuditoriaResponse]` del taller, más nuevo primero. Filtros: `usuario_id`, `metodo`, `entidad`, `desde` y `hasta` (fechas `YYYY-MM-DD`, inclusivas y en días argentinos), `solo_errores` (bool: `estado_http >= 400`). Paginado. |
| GET | `/api/v1/taller/auditoria/exportar` | administrador | `text/csv` con los mismos filtros, sin paginar (tope 10.000 filas). `Content-Disposition: attachment; filename="auditoria-YYYYMMDD.csv"`. |
| GET | `/api/v1/plataforma/auditoria` y `/exportar` | superadmin | Lo mismo, de todos los talleres, con el filtro opcional `taller_id`. |

Los CSV neutralizan las celdas que una planilla leería como fórmula
(`app/core/csv_seguro.py`): un email intentado en el login no puede ejecutar nada.

## B3. Datos del taller (`app/api/v1/taller`)

`TallerResponse`: `nombre, razon_social, cuit, direccion, telefono, email,
sitio_web, hora_apertura, hora_cierre, mensaje_portal, pie_ticket, dias_garantia,
actualizado_en, pago_online`. Cada taller tiene su fila (si falta, se crea con los
valores por defecto).

| Método | Ruta | Quién | Respuesta |
| --- | --- | --- | --- |
| GET | `/api/v1/taller` | cualquier usuario con sesión (también cliente) | `TallerResponse` del taller de la sesión. El superadmin, solo en modo soporte. |
| PUT | `/api/v1/taller` | administrador del taller | actualización parcial (`TallerUpdate`, todos opcionales) → `TallerResponse`. El superadmin recibe `403`. Validaciones `422`: `hora_*` en `HH:MM` con apertura < cierre; `cuit` con 11 dígitos (acepta guiones); `email` válido; `dias_garantia` entre 0 y 3650; `nombre` de 2 a 120 caracteres. |

## B4. Sistema y respaldo (`app/api/v1/sistema`)

| Método | Ruta | Quién | Respuesta |
| --- | --- | --- | --- |
| GET | `/api/v1/plataforma/sistema` | superadmin | estado de la plataforma entera (abajo) |
| GET | `/api/v1/taller/respaldo` | administrador | `application/zip` con un CSV por tabla del **propio taller** (`usuarios, clientes, vehiculos, ordenes, detalles_orden, historial_estado, repuestos, turnos, pagos, horarios_mecanico, configuracion_taller`). Nunca incluye `password_hash`, `token_version` ni columnas con `password`, `token` o `secret` en el nombre. `Content-Disposition: attachment; filename="boxly-respaldo-YYYYMMDD-HHMM.zip"`. |

```json
{
  "version": "0.1.0",
  "entorno": "dev",
  "db": {"motor": "sqlite", "ok": true, "revision": "c4f8a1d2e6b9"},
  "conteos": {"usuarios": 5, "clientes": 40, "vehiculos": 52, "ordenes": 130,
              "ordenes_abiertas": 12, "repuestos": 80, "turnos": 30, "pagos": 70},
  "usuarios_por_rol": {"superadmin": 1, "administrador": 1, "recepcion": 1, "mecanico": 2, "cliente": 30},
  "talleres": {"activo": 2, "suspendido": 0},
  "uploads": {"archivos": 120, "bytes": 3456789},
  "integraciones": {"email": true, "mercadopago": false, "rate_limit": true}
}
```

Los conteos son **agregados de toda la plataforma** (sin datos de clientes). `version`
sale de `APP_VERSION`. `revision` es `null` si no se puede leer `alembic_version`. Las
integraciones dicen solo si están configuradas, nunca el valor de un secreto. `email` usa
el mismo criterio que el envío (`app/core/email.py`): Resend con `RESEND_API_KEY`, Brevo
con `BREVO_API_KEY` y remitente, o SMTP con usuario, contraseña y remitente.

En modo soporte (`docs/Plataforma.md`, P2) las descargas (el respaldo del taller y el CSV
de la auditoría) responden 403 con `codigo: "soporte_sin_descargas"`, y en las
respuestas JSON se enmascaran también `usuario_email` e `ip` de la auditoría,
`destinatario` de las notificaciones y `admin_email` del alta de talleres.

## Frontend

- El menú del superadmin (`src/routes/navegacion.js`) es Talleres (`/plataforma` y
  `/plataforma/talleres/:id`), Planes, Solicitudes, Encuestas y Sistema
  (`/plataforma/sistema`, con la auditoría de la plataforma).
- El administrador de cada taller tiene el "Panel del taller" (`/admin`,
  `src/pages/Admin.jsx`): datos del taller (B3), auditoría (B2) y respaldo (B4), con los
  componentes de `src/components/superadmin/`. La pantalla Usuarios (B1) también es suya.
