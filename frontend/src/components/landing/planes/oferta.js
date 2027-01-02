import { DETALLE_GESTION, etiquetaFuncion, funcionesDePlan, ordenar } from '@/lib/funcionesPlan'
import { formatearMontoAR } from '@/lib/montos'
import { pesos } from '@/utils/formato'

/* Lógica de la sección Planes de la landing (docs/Oferta.md): la lista comparable
   de funciones, el precio por día y el pago anual. Todo sale de
   GET /api/v1/publico/planes; lo que no viene no se muestra (sin números inventados). */

export function textoLimite(maxPersonal) {
  if (maxPersonal == null) return 'Equipo sin límite'
  return maxPersonal === 1 ? 'Hasta 1 persona del equipo' : `Hasta ${maxPersonal} personas del equipo`
}

function numeroValido(valor) {
  if (valor == null || valor === '') return null
  const numero = Number(valor)
  return Number.isFinite(numero) ? numero : null
}

export function precioMensual(plan) {
  const numero = numeroValido(plan?.precio_mensual)
  return numero != null && numero > 0 ? numero : null
}

function textoCupo(cupo) {
  const numero = numeroValido(cupo)
  if (numero == null || !Number.isInteger(numero) || numero < 0) return null
  return `hasta ${numero.toLocaleString('es-AR')} facturas por mes`
}

const AVISOS = ['whatsapp_automatico', 'telegram_automatico']

/* Filas de la comparación, iguales para todas las tarjetas y de lo diario a lo
   avanzado: personal, gestión diaria, WhatsApp manual, avisos automáticos, ARCA,
   recordatorios y marca. Salen de la unión de las funciones de todos los planes. */
function filasDeComparacion(planes) {
  const union = ordenar([...new Set(planes.flatMap((plan) => funcionesDePlan(plan)))])
  const filas = [{ clave: 'personal' }]
  for (const codigo of union) {
    if (codigo === 'gestion') {
      DETALLE_GESTION.forEach((texto) => filas.push({ clave: texto, codigos: ['gestion'], texto }))
    } else if (AVISOS.includes(codigo)) {
      if (!filas.some((fila) => fila.clave === 'avisos')) {
        filas.push({ clave: 'avisos', codigos: AVISOS.filter((c) => union.includes(c)) })
      }
    } else {
      filas.push({ clave: codigo, codigos: [codigo] })
    }
  }
  return filas
}

function textoAvisos(codigos) {
  return codigos.length === 2
    ? 'Avisos automáticos por WhatsApp y Telegram'
    : etiquetaFuncion(codigos[0])
}

/* Ítems de una tarjeta: [{clave, texto, incluido}]. `anterior` es el plan de abajo,
   para decir "Más facturas ARCA por mes" en el plan que agranda el cupo. */
export function itemsComparables(planes, indice) {
  const plan = planes[indice]
  const anterior = indice > 0 ? planes[indice - 1] : null
  const propias = new Set(funcionesDePlan(plan))
  const anteriorTieneArca = anterior != null && funcionesDePlan(anterior).includes('arca')

  return filasDeComparacion(planes).map((fila) => {
    if (fila.clave === 'personal') {
      return { clave: 'personal', texto: textoLimite(plan.max_personal), incluido: true }
    }
    if (fila.clave === 'avisos') {
      const tiene = fila.codigos.filter((codigo) => propias.has(codigo))
      return {
        clave: 'avisos',
        texto: textoAvisos(tiene.length > 0 ? tiene : fila.codigos),
        incluido: tiene.length > 0,
      }
    }
    if (fila.clave === 'arca') {
      const incluido = propias.has('arca')
      const cupo = textoCupo(plan.cupo_facturas_arca)
      let texto = 'Facturación electrónica ARCA'
      if (incluido && anteriorTieneArca) texto = `Más facturas ARCA por mes${cupo ? `: ${cupo}` : ''}`
      else if (incluido && cupo) texto = `${texto}, ${cupo}`
      return { clave: 'arca', texto, incluido }
    }
    return {
      clave: fila.clave,
      texto: fila.texto ?? etiquetaFuncion(fila.clave),
      incluido: fila.codigos.every((codigo) => propias.has(codigo)),
    }
  })
}

// "≈ $ 2.600 por día": el precio mensual dividido 30, redondeado a la centena.
export function textoPorDia(precio) {
  if (precio == null) return null
  const porDia = Math.round(precio / 30 / 100) * 100
  if (porDia <= 0) return null
  return `≈ $ ${formatearMontoAR(porDia)} por día`
}

export function descuentoAnual(plan) {
  const pct = numeroValido(plan?.descuento_anual_pct)
  return pct != null && Number.isInteger(pct) && pct > 0 && pct < 100 ? pct : null
}

export function hayPagoAnual(planes) {
  return planes.some((plan) => descuentoAnual(plan) != null)
}

// Precio del año con el descuento y lo que se ahorra frente a 12 meses; null si no aplica.
export function precioAnual(plan) {
  const mensual = precioMensual(plan)
  const pct = descuentoAnual(plan)
  if (mensual == null || pct == null) return null
  const sinDescuento = mensual * 12
  const total = Math.round(sinDescuento * (1 - pct / 100))
  return {
    total: pesos(total),
    ahorro: pesos(sinDescuento - total),
    pct,
  }
}

// Resumen de la misma comparación: sólo lo incluido, sin repetir las cinco
// filas de gestión ni prometer funciones por el nombre comercial del plan.
export function itemsResumen(planes, indice) {
  const plan = planes[indice]
  const funciones = new Set(funcionesDePlan(plan))
  const comparables = itemsComparables(planes, indice)
  const salida = [comparables.find((item) => item.clave === 'personal')]
  if (funciones.has('gestion')) {
    salida.push({ clave: 'gestion', texto: etiquetaFuncion('gestion'), incluido: true })
  }
  const tieneAvisos = AVISOS.some((codigo) => funciones.has(codigo))
  const detalleGestion = new Set(DETALLE_GESTION)
  for (const item of comparables) {
    if (!item.incluido || item.clave === 'personal' || detalleGestion.has(item.clave)) continue
    if (item.clave === 'whatsapp_manual' && tieneAvisos) continue
    salida.push(item)
  }
  return salida
}

export function subtituloPlan(plan) {
  const funciones = new Set(funcionesDePlan(plan))
  if (plan.codigo === 'esencial' && funciones.has('gestion') && !funciones.has('arca')) {
    return 'Para ordenar la gestión diaria del taller'
  }
  if (plan.codigo === 'pro' && funciones.has('arca') && AVISOS.some((codigo) => funciones.has(codigo))) {
    return 'Ideal para talleres que facturan y quieren avisar solos a sus clientes'
  }
  if (plan.codigo === 'profesional' && ['arca', 'recordatorios_service', 'marca_propia'].every((codigo) => funciones.has(codigo))) {
    return 'El plan más completo, para talleres que crecen'
  }
  return 'Funciones y cupos para tu equipo de trabajo'
}

/* Tarjeta del detalle: el primer plan muestra lo que trae; los siguientes, lo que
   suman sobre el anterior. Si un plan no contiene al anterior, muestra todo lo suyo. */
export function itemsDetalle(planes, indice) {
  const items = itemsResumen(planes, indice)
  const anterior = planes[indice - 1]
  if (!anterior) {
    // Es la base de los demás: acá se cuenta qué incluye la gestión.
    return {
      base: null,
      items: items.flatMap((item) => (
        item.clave === 'gestion' ? DETALLE_GESTION.map((texto) => ({ clave: texto, texto, incluido: true })) : [item]
      )),
    }
  }
  const propias = new Set(funcionesDePlan(planes[indice]))
  const previas = funcionesDePlan(anterior)
  if (!previas.every((codigo) => propias.has(codigo))) return { base: null, items }
  const repetidos = new Set(itemsResumen(planes, indice - 1).map((item) => item.texto))
  return { base: anterior.nombre, items: items.filter((item) => !repetidos.has(item.texto)) }
}

const AYUDA_FUNCIONES = {
  personal: 'Los clientes que usan el portal no cuentan como personal.',
  whatsapp_manual: 'Boxly prepara el mensaje. Una persona del taller lo revisa y lo envía desde su teléfono.',
  avisos: 'Avisos de turnos y de estados de las órdenes, sin que nadie tenga que mandarlos.',
  arca: 'Facturas electrónicas desde una reparación, con confirmación de una persona del taller.',
  presupuesto_partes: 'El cliente acepta unos trabajos y otros no. Si no responde, Boxly se lo recuerda al día siguiente.',
  recordatorios_service: 'Le avisa al cliente cuando se acerca el próximo service.',
  marca_propia: 'La marca del taller en las pantallas que la admiten.',
}

function textoCelda(plan, fila) {
  if (fila.clave === 'personal') return plan.max_personal == null ? 'Sin límite' : `Hasta ${plan.max_personal}`
  if (fila.clave === 'arca') {
    const cupo = numeroValido(plan.cupo_facturas_arca)
    return textoCupo(cupo) ? `Hasta ${cupo.toLocaleString('es-AR')} por mes` : null
  }
  if (fila.clave === 'avisos') {
    const propias = funcionesDePlan(plan)
    const tiene = fila.codigos.filter((codigo) => propias.includes(codigo))
    if (tiene.length < fila.codigos.length) return tiene[0] === 'whatsapp_automatico' ? 'Solo WhatsApp' : 'Solo Telegram'
  }
  return null
}

/* Tabla comparativa: una fila por función con lo que trae cada plan. El texto de la
   celda es opcional; sin él alcanza con el tilde. */
export function filasTabla(planes) {
  const porPlan = planes.map((_, indice) => itemsComparables(planes, indice))
  return filasDeComparacion(planes).map((fila, posicion) => {
    const celdas = planes.map((plan, indice) => {
      const { incluido } = porPlan[indice][posicion]
      return { codigo: plan.codigo, incluido, texto: incluido ? textoCelda(plan, fila) : null }
    })
    const titulos = { personal: 'Personas del equipo', arca: 'Facturación electrónica ARCA' }
    let ayuda = AYUDA_FUNCIONES[fila.clave]
    if (fila.clave === 'arca' && celdas.some((celda) => celda.incluido && !celda.texto)) {
      ayuda = `${ayuda} Consultanos el cupo mensual antes de contratar.`
    }
    return {
      clave: fila.clave,
      titulo: titulos[fila.clave] ?? (fila.clave === 'avisos' ? textoAvisos(fila.codigos) : fila.texto ?? etiquetaFuncion(fila.clave)),
      ayuda,
      celdas,
    }
  })
}

const NECESIDADES = [
  { clave: 'avisos', texto: 'Avisos automáticos a clientes', codigos: AVISOS },
  { clave: 'arca', texto: 'Facturar con ARCA', codigos: ['arca'] },
  { clave: 'recordatorios_service', texto: 'Recordatorios de service', codigos: ['recordatorios_service'] },
  { clave: 'marca_propia', texto: 'Usar mi marca', codigos: ['marca_propia'] },
]

function cubre(plan, clave) {
  const funciones = funcionesDePlan(plan)
  return NECESIDADES.find((item) => item.clave === clave).codigos.some((codigo) => funciones.includes(codigo))
}

// Solo se pregunta por lo que diferencia a los planes: que alguno lo traiga y otro no.
export function necesidadesDe(planes) {
  return NECESIDADES.filter(({ clave }) => {
    const cantidad = planes.filter((plan) => cubre(plan, clave)).length
    return cantidad > 0 && cantidad < planes.length
  })
}

// Tope del selector de personas: algo más que el mayor límite con número.
export function maximoPersonas(planes) {
  const mayor = Math.max(1, ...planes.map((plan) => plan.max_personal ?? 0))
  return planes.some((plan) => plan.max_personal == null) ? mayor + 5 : mayor
}

// El primer plan (vienen de menor a mayor precio) que alcanza para el taller, o null.
export function planParaTaller(planes, personas, necesidades = []) {
  return planes.find((plan) => (
    (plan.max_personal == null || plan.max_personal >= personas)
    && necesidades.every((clave) => cubre(plan, clave))
  )) ?? null
}
