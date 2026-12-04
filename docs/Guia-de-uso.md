# Guía de uso de Boxly

Manual para quien usa Boxly día a día: dueños de taller, recepción, mecánicos y
clientes. Está pensado para leerse sin saber nada de tecnología.

> Boxly es el sistema donde el taller maneja sus clientes, vehículos, órdenes de
> trabajo, repuestos, turnos y cobros. Cada taller tiene su propio espacio: los
> datos de tus clientes son tuyos.
>
> Dentro de la app, la pantalla **Ayuda** (en el menú de usuario, la
> hamburguesa de arriba a la derecha, o al pie de Configuración) tiene más
> preguntas frecuentes por tema: turnos, cobros, inventario y portal.

## 1. Qué es Boxly y quiénes lo usan

Boxly tiene dos caras:

- **Tu taller**: la aplicación que usás todos los días para trabajar.
- **Boxly, la empresa**: la plataforma que te presta el servicio. El equipo de
  Boxly administra los talleres desde un panel propio, pero **no ve los datos de
  tus clientes** (nombres, teléfonos, patentes, órdenes, pagos) salvo que vos le
  des un acceso de soporte puntual — te explicamos cómo en la sección del
  administrador.

### Los roles

Cada persona del taller tiene un rol, y el rol define qué puede hacer:

| Rol | Qué hace |
| --- | --- |
| **Administrador** | Todo lo del taller, más: alta de personal, métricas del negocio, panel del taller (datos, auditoría, respaldo), acceso de soporte y suscripción. |
| **Recepción** | El mostrador: clientes, vehículos, turnos, órdenes, inventario, horarios y cobros. |
| **Mecánico** | "Mi trabajo": sus órdenes asignadas, cambios de etapa, carga de trabajos y de los repuestos que usó, fotos y su horario. No ve precios ni montos y no propone cobros. |
| **Cliente** | No es del taller: es tu cliente. Entra a su portal para ver el estado de sus autos y, si el taller tiene el cobro online habilitado, pagar online. |

El menú de cada persona solo muestra lo que su rol puede usar. Si algo no
aparece, probablemente no es tu rol: hablalo con el administrador.

## 2. Primer ingreso

### Personal del taller (administrador, recepción, mecánico)

1. Entrás a Boxly con tu **correo** y tu **contraseña**.
2. Si es tu primera vez, te dan una **contraseña temporal**: tu administrador (la
   "Nueva contraseña" que pone en Usuarios) o, si sos el administrador de un taller
   nuevo, Boxly por **correo**. Al entrar con ella, Boxly te muestra "Elegí tu
   contraseña" y **no te deja seguir** hasta que elijas una propia (mínimo 8
   caracteres, con letras y números). Después podés cambiarla cuando quieras en
   **Mi perfil → Contraseña** (menú de arriba a la derecha): al guardarla se cierran tus otras sesiones.
   Todos los campos de contraseña tienen un **ojito** para ver lo que escribís.
3. Si sos **administrador** y es la primera vez que entrás, Boxly te lleva
   primero a leer y aceptar los **Términos y privacidad**. Es una sola vez por
   versión: aceptás con un botón y ya podés usar todo.

### Cliente

1. El taller te carga con tu correo y te manda un correo con un enlace.
2. Abrís el enlace, revisás tus datos, elegís tu contraseña (mínimo 8
   caracteres, letras y números) y confirmás.
3. Después entrás con tu correo y esa contraseña.

> Si perdiste la contraseña no hay recuperación automática: pedile al
> administrador que la restablezca (te queda una temporal y volvés a elegir la
> tuya). Si sos el administrador, escribile a Boxly: te la restablece y la
> temporal te llega solo por correo. Si sos cliente y el enlace no llega o venció,
> hablale al taller: el enlace es de un solo uso y vence a las 72 horas.

## 3. Recepción: el día a día del mostrador

### Clientes y vehículos

- **Clientes → Nuevo cliente**: asistente de tres pasos — datos del cliente
  (nombre, DNI, teléfono; el correo es opcional pero hace falta para invitarlo
  al portal), su vehículo (patente, marca, modelo, año) y qué sigue (recibir el
  auto, darle turno o invitarlo al portal).
- Si el DNI o el teléfono ya existen, Boxly avisa y te deja usar ese cliente en
  vez de cargarlo dos veces.
- **Vehículos**: buscás por patente o modelo, filtrás por cliente y con "Ver
  ficha" ves todos los datos y el historial de órdenes del vehículo (las
  órdenes de ese auto con su fecha, etapa y total).

### Turnos

- **Turnos → Nuevo turno**: cliente, vehículo, fecha, horario y servicio. La
  agenda es de lunes a sábado y cada horario admite un solo vehículo —los
  ocupados no se pueden elegir—.
- Los estados del turno: **pendiente** y **confirmado** (agendado), **en el
  taller** (el auto ya llegó), **completado** y **cancelado**.
- Cuando el cliente llega con turno, la tarjeta tiene **"Recibir auto"**: se
  abre el ingreso con los datos ya cargados y el turno pasa solo a "En el
  taller".

### Recibir un auto y crear la orden

- Si llega **sin turno**: **Órdenes → "Recibir un auto"** (también está en
  Hoy). Escribís la patente y el sistema busca todo solo; si es una patente
  nueva, te pide cargar cliente y vehículo en el mismo paso.
- Contás qué trabajo hay que hacerle (hay sugerencias: Service, Frenos, etc.),
  elegís mecánico y entrega estimada si querés, y confirmás.

### Las líneas "a cotizar"

Cada línea de la orden (trabajo o repuesto) tiene un precio. Cuando el mecánico
carga trabajos, la mano de obra queda **"a cotizar"**: es tu trabajo ponerle
precio. En la página de la orden, pestaña **Trabajo**, cada línea a cotizar
tiene su casillero para ingresar el precio y guardar. Mientras queden líneas a
cotizar, el cobro no se puede emitir.

### Cobrar y entregar

1. Cuando la orden está **Listo**, emitís el cobro desde la pestaña **Cobro**
   de la orden ("Emitir cobro"). Si quedó pendiente, el administrador lo
   aprueba.
2. Con el cobro aprobado, el cliente paga en el local y vos **registrás el
   pago** (ver abajo). Si tu taller tiene el cobro online habilitado, también
   puede pagarlo desde su portal con Mercado Pago.
3. Con el pago registrado o acreditado, la orden queda **Pagada** y el auto se
   entrega: "Cambiar etapa → Entregado".

Con el cobro emitido no se puede emitir otro ni cambiar las líneas de la orden: si
hay que corregir algo, primero **anulá el cobro** y emitilo de nuevo.

Si Mercado Pago le cobró al cliente una orden que ya no puede acreditar el pago
(porque ya estaba pagada, porque anulaste el cobro o porque el monto cambió), la
orden muestra **"Pago a devolver"** con el motivo. Es plata del cliente: tenés que
devolvérsela desde tu cuenta de Mercado Pago.

### Registrar un pago en el local

Cuando el cliente paga en el mostrador (recepción o administrador):

1. En la pestaña **Cobro** de la orden, con el cobro aprobado, tocá
   **"Registrar pago en el local"**.
2. Elegí el **medio de pago**: efectivo, tarjeta, transferencia u otro. El
   monto es el del cobro aprobado.
3. Si querés, anotá una **referencia** (por ejemplo el número de operación o
   de comprobante) y confirmá con **"Registrar pago"**.

La orden queda **Pagada** y dice cómo se pagó (por ejemplo "Pagada en el
taller (efectivo)"). El mecánico no registra pagos.

### Mensajes de WhatsApp

Boxly arma el mensaje y vos lo mandás desde tu WhatsApp: el botón
**WhatsApp** abre WhatsApp (la app o WhatsApp Web) con el texto ya escrito
para el teléfono del cliente. Lo revisás y tocás enviar; Boxly no manda nada
solo.

- **En la orden**: el mensaje cambia según la etapa — auto recibido, trabajos
  a cotizar o auto listo para retirar —, con el enlace al portal.
- **En Turnos**: confirmación del turno si está pendiente y recordatorio si ya
  está confirmado.
- **En Clientes**: un saludo del taller para escribirle lo que necesites.

Lo usan recepción y el administrador. Si el cliente no tiene teléfono o le
falta el código de área, el botón queda apagado y explica por qué: corregí el
teléfono en los datos del cliente.

### Avisos de stock mínimo

Cuando un repuesto baja a su **stock mínimo** o menos (al usarlo en una orden
o al corregir el stock), Boxly deja un aviso dentro de la app para recepción y
el administrador:

- En **Hoy**, arriba de todo, aparece **"Avisos de stock mínimo"** con el
  repuesto, el stock que quedó y la fecha. Tocá **"Entendido"** para marcarlo
  como leído.
- En **Inventario**, un indicador muestra cuántos avisos hay sin leer y abre
  la misma lista.

Hay un solo aviso cada vez que el repuesto cruza el mínimo: cuando ingresás
mercadería y vuelve a superarlo, el próximo cruce avisa de nuevo. Con el
mínimo en 0 no hay avisos. El aviso es solo dentro de Boxly: no llega por
correo ni por WhatsApp. El mecánico no lo ve.

## 4. Mecánico: el trabajo en el taller

- Tu pantalla es **Hoy**, que para vos es **"Mi trabajo"**: solo ves tus órdenes
  abiertas, ordenadas por lo que hay que hacer primero, cada una con el botón de
  la acción que te toca.
- **Cambiar de etapa**: cada paso pide un comentario (mínimo 5 caracteres) que
  queda en el historial y que el cliente ve en su portal como seguimiento. Podés
  adjuntar fotos de la etapa en el mismo paso o desde la pestaña **Fotos**.
- Las etapas: **Ingresado → En diagnóstico → (Esperando repuestos) → Listo →
  Entregado**. Podés pasar a "Esperando repuestos" si falta algo y marcar
  "Listo" cuando terminás.
- **Pestaña Trabajo**: cargás las líneas —trabajos (mano de obra) y repuestos
  del inventario— con cantidad y descripción. **No ves ni cargás precios**: el
  repuesto toma el precio del inventario solo, y la mano de obra queda "a
  cotizar" para que recepción o el administrador la cotice.
- **Sin dinero**: no ves precios, presupuestos, cobros ni pagos, y no proponés
  cobros. De eso se ocupan recepción y el administrador.
- En **Horarios** ves "Mi horario": las franjas que el administrador cargó para
  vos (vos no las editás).

## 5. Administrador: la gestión del taller

Además de todo lo de recepción y lo del panel, el administrador tiene estas
pantallas:

### Usuarios y el límite del plan

- **Usuarios**: alta, edición, desactivación y restablecimiento de contraseña de
  todo el personal del taller. La contraseña que le ponés a otra persona es
  temporal: al entrar tiene que elegir una propia. El último administrador activo
  está protegido: no se puede quedar el taller sin administrador.
- Tu plan tiene un **límite de personal** (usuarios del taller, sin contar
  clientes). Al llegar al límite, el alta se bloquea con el aviso del plan —
  desde ahí te conviene ver la suscripción.

### Dashboard

Métricas del taller: órdenes cerradas, facturado, tiempo promedio de trabajo,
órdenes por mecánico y finanzas, con comparativas por período.

### Panel del taller (`/admin`)

- **Datos del taller**: la configuración del taller.
- **Auditoría**: el registro de quién hizo qué en el taller (altas, cambios,
  cobros), con filtros y exportación a CSV.
- **Respaldo**: descargás un ZIP con todos los datos de tu taller en CSV, para
  tener una copia propia.

### Acceso de soporte

En **Configuración → Acceso de soporte** podés darle a Boxly acceso temporal a
tu taller para que te ayuden:

- Elegís la duración (**1, 4, 24 o 72 horas**) y un motivo, y Boxly entra en
  **modo soporte**: una franja amarilla arriba de todo avisa que está pasando,
  y todo queda **en solo lectura** — no puede cambiar nada.
- Los datos personales que Boxly ve aparecen **enmascarados** (por ejemplo el
  DNI se ve `****5678`).
- Todo lo que mira queda **registrado**: en la misma sección ves el historial de
  accesos y la **actividad de soporte** (qué pantallas y datos consultó).
- Boxly no puede **descargar** nada con datos de tu taller (ni el respaldo ni la
  auditoría en CSV) y no ve las **fotos** de las órdenes.
- Podés **revocar** el acceso cuando quieras, y si vence solo, se corta solo.

> Regla de fondo: Boxly no ve los datos de tus clientes. Solo entra si vos se lo
> permitís, por tiempo limitado y quedando todo registrado.

### Suscripción

En **Suscripción** (`/suscripcion`) ves y manejás tu plan:

- **Estado**: al día, en gracia, solo lectura o suspendida, con la fecha de
  vencimiento y el próximo monto.
- **Planes**: comparación de Esencial, Pro y Profesional (precio por mes,
  funciones y límite de personal). "Pasar a este plan" pide confirmación: el
  plan queda como **próximo plan** y rige, con su precio, desde tu próximo pago
  aprobado (mientras tanto seguís con el actual; elegir de nuevo el plan actual
  cancela el cambio). Si tu personal activo supera el
  límite del plan elegido, Boxly te avisa y no deja hacer el cambio.
- **Cobro automático**: el abono se paga con el débito automático de Mercado
  Pago. Con un botón lo activás y también podés cancelarlo cuando quieras. Si
  todavía no está habilitado, escribinos.
- **Pagos**: historial de lo pagado.

La cuenta de Mercado Pago con la que pagás el abono es aparte de la que usa tu
taller para cobrarles a sus clientes: nunca se mezclan cuentas ni fondos.

#### Qué trae cada plan

Los planes no tienen las mismas funciones: Esencial cubre la gestión diaria y
los superiores suman automatización.

| Plan | Qué trae |
| --- | --- |
| **Esencial** | Clientes, vehículos, turnos, órdenes con fotos, historial de órdenes del vehículo, inventario con avisos de stock mínimo, cobros con registro del pago en el local, métricas básicas, portal del cliente, avisos por email y WhatsApp manual (Boxly arma el mensaje y el taller lo manda desde su teléfono). |
| **Pro** | Todo Esencial, más avisos automáticos por WhatsApp de turnos y estados (*próximamente*) y facturas electrónicas ARCA emitidas desde Boxly (*próximamente*). |
| **Profesional** | Todo Pro, más recordatorios automáticos de service (*próximamente*) y personalización de marca (*próximamente*). |

**Adicional ARCA** (*próximamente*): en Esencial, la facturación electrónica
ARCA se va a poder sumar como adicional mensual. Sirve para emitir la
factura de una reparación con una acción y tu confirmación; no es para cargar
facturas de proveedores ni para facturar sin que nadie intervenga.

#### Demo y piloto

- **Demo**: no hay prueba abierta. Desde la página de Boxly pedís una demo y,
  si Boxly aprueba la solicitud, tu taller usa el **plan Pro durante 14 días**.
- **Piloto**: un acceso sin cargo que Boxly da a talleres elegidos, con el plan
  y la fecha de fin que fija en cada caso. No es gratis para siempre.

Cuando termina la demo no hay días de gracia:

1. Al entrar, el administrador ve **"Gracias por probar Boxly"** con una
   encuesta corta (qué te gustó, qué mejorarías, sugerencias y si pensás
   contratar). Es opcional, se puede saltear y se responde una sola vez.
2. Después pasa a Suscripción para elegir un plan.
3. Durante los **3 días** siguientes al vencimiento el taller queda en **solo
   lectura**. Pasados esos 3 días sin pago queda **suspendido**: nadie ve nada
   y el administrador solo entra a Suscripción para pagar.
4. Si el plan que querés (por ejemplo Esencial) admite menos personal que el que
   tenías en la demo, el administrador puede **dar de baja usuarios** desde
   Usuarios aunque el taller esté en solo lectura o suspendido; crear o
   reactivar sigue bloqueado hasta pagar.

Si pagás un plan en cualquier momento, el taller vuelve a funcionar al instante.

#### Qué pasa si se vence el pago

| Días desde el vencimiento | Estado | Qué pasa |
| --- | --- | --- |
| Hasta el día del vencimiento | **Al día** | Todo normal. |
| Días 1 a 7 | **Gracia** | Todo normal + aviso ámbar para regularizar antes del corte. |
| Días 8 a 30 | **Solo lectura** | El personal y los clientes solo pueden mirar: no se puede registrar nada nuevo. El administrador igual puede entrar a Suscripción para pagar. |
| 31 días o más | **Suspendida** | El taller queda bloqueado: solo el administrador entra, y solo a Suscripción para regularizar. El resto del personal ve un aviso para hablar con el administrador. |

Cuando Mercado Pago aprueba el pago, el estado se actualiza solo. Si una pantalla te responde que el taller está "en solo lectura" o
"suspendido", es esto: regularizá el pago desde Suscripción o escribinos.

## 6. Cliente: el portal

- Entrás con tu correo y la contraseña que elegiste al activar tu cuenta con el
  enlace que te mandó el taller. Podés cambiarla en **Mi perfil → Contraseña**.
- **Mis órdenes**: cada tarjeta muestra la etapa actual, la entrega estimada y
  el total. "Ver seguimiento" te muestra el recorrido completo del trabajo:
  cada etapa, con la descripción y las fotos que subió el taller.
- **Mis vehículos**: el estado de cada auto; si tiene un trabajo en curso te
  lleva directo al seguimiento.
- **Pagar**: si el taller tiene el cobro online habilitado, cuando termina y
  emite el cobro la orden aparece en "Listas para pagar" con el botón
  **Pagar** y el monto. Pagás de forma segura con Mercado Pago; si el pago se
  rechaza podés reintentar. Cuando se acredita, el taller te entrega el auto.
  Si no, pagás en el taller como siempre.

## 7. Mi perfil (todos los roles)

Desde el menú de arriba a la derecha (o la barra lateral), **Mi perfil** lo tiene
cualquier persona con sesión: superadmin, administrador, recepción, mecánico y cliente.

- **Datos personales:** editás tu nombre y apellido (hasta 80 caracteres). El rol no se
  edita acá.
- **Correo:** escribís el correo nuevo y tu contraseña actual. Te mandamos un enlace
  al correo **nuevo**, que vale 60 minutos y se usa una sola vez; también avisamos al
  correo de siempre por si no fuiste vos. Hasta que abras el enlace seguís entrando con
  el correo viejo. Al confirmarlo se cierran todas tus sesiones y entrás de nuevo con el
  correo nuevo. Si sos cliente del portal, el taller pasa a ver ese correo en tu ficha. Si
  el correo nuevo ya tiene cuenta en Boxly no se cambia nada (por seguridad la pantalla
  responde igual y no dice cuál tiene).
- **Contraseña:** como siempre, con el ojito para verla.
- **Sesiones:** "Cerrar sesión en todos los dispositivos" cierra todas tus sesiones,
  **también la de este dispositivo**: vas a tener que entrar de nuevo.
- La apariencia (tema) y la accesibilidad quedan en **Configuración**, también para todos
  los roles.

## 8. Preguntas frecuentes

**¿Boxly puede ver los datos de mis clientes?**
No. Boxly, la empresa, no ve nombres, teléfonos, patentes, órdenes ni pagos de
tus clientes. Solo entra a tu taller si vos le das un **acceso de soporte**
temporal desde Configuración: es solo lectura, los datos personales se ven
enmascarados y todo queda registrado. Vos podés revocarlo cuando quieras.

**¿Qué pasa si no pago la suscripción a tiempo?**
Tenés 7 días de gracia con aviso. Después el taller pasa a **solo lectura**
(podés mirar todo pero no registrar cambios) y, pasados 30 días, queda
**suspendido**: solo el administrador puede entrar, y solo a la pantalla de
Suscripción para pagar. Regularizar el pago te devuelve todo a la normalidad.
Si tu taller está en demo, el esquema es más corto: lo explicamos en la
pregunta siguiente.

**¿Qué pasa cuando termina la demo?**
No hay días de gracia. El administrador ve "Gracias por probar Boxly" con una
encuesta corta y opcional, y después elige un plan en Suscripción. Durante 3
días el taller queda en **solo lectura**; pasados esos 3 días sin pago queda
**suspendido** y solo el administrador entra, a Suscripción, para pagar. Al
pagar, todo vuelve a funcionar al instante.

**¿Hay prueba gratis?**
No hay prueba abierta. Desde la página de Boxly pedís una **demo**: si Boxly
aprueba la solicitud, tu taller usa el plan Pro durante 14 días.

**¿Qué trae cada plan?**
Los planes no tienen las mismas funciones. **Esencial** cubre la gestión
diaria: clientes, vehículos, turnos, órdenes, inventario con avisos de stock
mínimo, cobros con registro del pago en el local, métricas básicas, portal del
cliente y avisos por email y WhatsApp manual. **Pro** suma avisos automáticos
por WhatsApp y facturas electrónicas ARCA (los dos *próximamente*).
**Profesional** suma recordatorios automáticos de service y personalización de
marca (*próximamente*). El detalle está en la
sección Suscripción.

**¿Qué es el adicional ARCA?**
*Próximamente.* Es la facturación electrónica ARCA para emitir la factura de
una reparación desde Boxly, con tu confirmación. Pro y Profesional la van a
incluir; en Esencial se va a poder sumar como adicional mensual.

**¿Qué es un piloto?**
Un acceso sin cargo que Boxly da a talleres elegidos, con el plan y la fecha
de fin que fija en cada caso. No es gratis para siempre: al terminar, elegís un
plan y lo pagás desde Suscripción.

**¿Cómo subo o bajo de plan?**
En **Suscripción** comparás los planes y tocás "Pasar a este plan" en el que
quieras. Te pide confirmación porque el plan nuevo no rige al instante: queda
como próximo plan y empieza con tu próximo pago aprobado. Si tu personal activo supera el límite del plan elegido, Boxly te avisa
cuántos son y no deja hacer el cambio.

**¿Cómo pago la suscripción?**
Con el **débito automático de Mercado Pago**: lo activás desde la pantalla de
Suscripción y Mercado Pago debita el plan cada mes. Si todavía no está
habilitado, escribinos.

**¿Por qué no veo precios ni puedo cobrar siendo mecánico?**
Por diseño: el mecánico hace sus tareas y avisa qué repuestos usó; no ve
precios, presupuestos ni montos, y no propone cobros. El repuesto toma el precio
del inventario automáticamente y la mano de obra queda "a cotizar" para que
recepción o el administrador le ponga precio y cobre. Así la plata queda siempre
en manos del mostrador.

**¿Qué es una línea "a cotizar"?**
Es una línea de la orden sin precio. Recepción o el administrador la cotiza
desde la pestaña Trabajo de la orden. Mientras queden líneas a cotizar no se
puede emitir el cobro.

**¿Cómo le doy acceso a Boxly para que me ayude?**
En **Configuración → Acceso de soporte** elegís la duración (1, 4, 24 o 72
horas) y el motivo. Boxly entra en modo soporte: solo lectura, datos personales
enmascarados y todo registrado en la actividad de soporte que ves ahí mismo.
También podés revocarlo antes.

**¿Qué es el Panel del taller?**
Está en el menú como "Panel del taller" (solo administrador): datos del taller,
auditoría de todo lo que se hizo en el taller y respaldo — un ZIP con tus datos
en CSV para tener copia propia.

**¿Cómo invito a un cliente al portal?**
Cargalo como cliente con su correo y en el alta elegí "Invitarlo al portal" (si
quedó pendiente, en Clientes está "Reenviar correo de verificación"). Le llega
un correo con el enlace para que elija su contraseña.

**¿El cliente puede pagar online?**
Solo si tu taller tiene habilitado el cobro online, que todavía no está
disponible para todos los talleres: en ese caso ve el cobro en su portal y paga
con Mercado Pago. Si no, el cliente paga en el taller como siempre y vos
registrás el pago en la orden con su medio de pago.

**¿Cómo le mando un WhatsApp al cliente?**
Con el botón **WhatsApp** de la orden, del turno o de la tarjeta del cliente:
Boxly arma el mensaje y se abre tu WhatsApp con el texto listo para enviar. Lo
mandás vos desde tu teléfono; los avisos automáticos por WhatsApp todavía no
existen.

**¿Cómo me entero de que se está acabando un repuesto?**
Cuando un repuesto baja a su stock mínimo, aparece un aviso en Hoy (y el
contador en Inventario). Tocá "Entendido" para marcarlo como leído.

**¿Puedo usar Boxly desde el celular?**
Sí, se adapta sola: abajo aparece una barra con las secciones principales y "Más"
para el resto. En la orden, el botón con la acción que te toca queda fijo abajo.

**¿Cuánto personal puedo tener?**
Depende de tu plan: cada plan tiene su límite de usuarios del taller (los
clientes no cuentan). Lo ves en Suscripción, y al llegar al límite el alta de
usuarios se bloquea con el aviso de pasar a un plan mayor.

**¿Qué datos guarda Boxly de mi taller?**
Todo lo del taller: clientes, vehículos, órdenes, repuestos, turnos, pagos y el
registro de acciones. Son datos del taller — podés descargarlos cuando quieras
desde Panel del taller → Respaldo.

**¿Qué pasa si se corta internet o se va la luz?**
Los datos quedan guardados en Boxly, no en tu compu: cuando vuelve la conexión
entrás y seguís donde estabas. Si algo no se guardó, la pantalla te avisa y lo
reintentás.
