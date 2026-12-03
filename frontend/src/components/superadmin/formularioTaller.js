// Reglas del formulario de datos del taller (ConfigTaller): pasar del taller a
// strings para los inputs, calcular qué cambió y validar como el contrato
// (docs/SuperAdmin.md).

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/
const HORA = /^([01]\d|2[0-3]):[0-5]\d$/

export const MAX_MENSAJE_PORTAL = 500
export const MAX_PIE_TICKET = 300

// Campos de texto del formulario (dias_garantia va aparte: es numérico).
const CAMPOS_TEXTO = [
  'nombre',
  'razon_social',
  'cuit',
  'direccion',
  'telefono',
  'email',
  'sitio_web',
  'hora_apertura',
  'hora_cierre',
  'mensaje_portal',
  'pie_ticket',
]
const CAMPOS = [...CAMPOS_TEXTO, 'dias_garantia']

function texto(valor) {
  return valor == null ? '' : String(valor)
}

// El formulario trabaja siempre con strings (lo que hay en el input); el
// servidor recibe null en los opcionales vacíos y número en la garantía.
export function formularioDesde(taller) {
  const valores = Object.fromEntries(CAMPOS_TEXTO.map((campo) => [campo, texto(taller[campo])]))
  valores.dias_garantia = taller.dias_garantia != null ? String(taller.dias_garantia) : ''
  return valores
}

function normalizar(campo, valor) {
  const limpio = valor.trim()
  if (campo === 'dias_garantia') return limpio === '' ? null : Number(limpio)
  return limpio === '' ? null : limpio
}

// El PUT es una actualización parcial: solo viajan los campos que cambiaron.
// El CUIT se compara por dígitos (el servidor acepta guiones) pero se manda
// como lo escribió la persona.
export function cambiosEntre(inicial, form) {
  const cambios = {}
  for (const campo of CAMPOS) {
    const antes =
      campo === 'cuit'
        ? texto(inicial[campo]).replace(/\D/g, '')
        : normalizar(campo, inicial[campo])
    const ahora =
      campo === 'cuit' ? texto(form[campo]).replace(/\D/g, '') : normalizar(campo, form[campo])
    if (antes !== ahora) cambios[campo] = normalizar(campo, form[campo])
  }
  return cambios
}

// Validación del lado del cliente igual a la del contrato (docs/SuperAdmin.md);
// el servidor puede responder 422 igual y su mensaje se muestra arriba.
export function validarTaller(form) {
  const errores = {}

  const nombre = form.nombre.trim()
  if (nombre.length < 2 || nombre.length > 120) {
    errores.nombre = 'El nombre debe tener entre 2 y 120 caracteres.'
  }

  const cuit = form.cuit.trim()
  if (cuit && cuit.replace(/\D/g, '').length !== 11) {
    errores.cuit = 'El CUIT debe tener 11 dígitos.'
  }

  const email = form.email.trim()
  if (email && !EMAIL.test(email)) {
    errores.email = 'El correo no tiene un formato válido.'
  }

  const apertura = form.hora_apertura.trim()
  const cierre = form.hora_cierre.trim()
  if (!apertura) {
    errores.hora_apertura = 'Ingresá el horario de apertura.'
  } else if (!HORA.test(apertura)) {
    errores.hora_apertura = 'Usá el formato HH:MM (por ejemplo 08:30).'
  }
  if (!cierre) {
    errores.hora_cierre = 'Ingresá el horario de cierre.'
  } else if (!HORA.test(cierre)) {
    errores.hora_cierre = 'Usá el formato HH:MM (por ejemplo 18:00).'
  }
  if (!errores.hora_apertura && !errores.hora_cierre && apertura >= cierre) {
    errores.hora_cierre = 'El cierre tiene que ser después de la apertura.'
  }

  const dias = form.dias_garantia.trim()
  if (!/^\d+$/.test(dias) || Number(dias) > 3650) {
    errores.dias_garantia = 'Ingresá un número entero de días entre 0 y 3650.'
  }

  if (form.mensaje_portal.length > MAX_MENSAJE_PORTAL) {
    errores.mensaje_portal = 'Máximo 500 caracteres.'
  }
  if (form.pie_ticket.length > MAX_PIE_TICKET) {
    errores.pie_ticket = 'Máximo 300 caracteres.'
  }

  return errores
}
