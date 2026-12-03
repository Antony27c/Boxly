import {
  PATENTE,
  detalleVehiculo,
  normalizarNombre,
  normalizarPatente,
} from './formato'

export const PATENTE_NUEVA = '__patente_nueva__'

/**
 * Sugerencias de la patente (máximo 6) con los autos que devolvió la búsqueda
 * del servidor para ese texto. Se ordenan por patente (sin espacios ni
 * guiones), marca, modelo o apellido/nombre del cliente (sin tildes; el
 * nombre viene en `cliente_nombre`). Si nada coincide y la chapa tiene
 * formato válido, se ofrece cargarla como patente nueva.
 */
export function armarOpcionesPatente({ patente, catalogosListos, vehiculosBase }) {
  const limpia = normalizarPatente(patente)
  if (!catalogosListos || limpia.length < 2) return []
  const texto = normalizarNombre(limpia)
  const hallados = []
  for (const vehiculoBase of vehiculosBase ?? []) {
    if (!vehiculoBase?.patente) continue
    const placa = normalizarPatente(vehiculoBase.patente)
    const cliente = vehiculoBase.cliente_nombre ?? ''
    const nombre = normalizarNombre(
      `${vehiculoBase.marca ?? ''} ${vehiculoBase.modelo ?? ''} ${vehiculoBase.anio ?? ''} ${cliente}`,
    )
    const porPlaca = placa.includes(limpia)
    const porNombre = nombre.includes(texto)
    if (!porPlaca && !porNombre) continue
    // Primero la patente exacta, después la que la contiene y al
    // final las coincidencias por nombre/modelo.
    const puntaje = placa === limpia ? 0 : porPlaca ? 1 : 2
    hallados.push({ vehiculoBase, placa, cliente, puntaje })
  }
  hallados.sort((a, b) => a.puntaje - b.puntaje)
  const opciones = hallados.slice(0, 6).map(({ vehiculoBase, placa, cliente }) => ({
    valor: vehiculoBase.id,
    texto: placa,
    detalle: [detalleVehiculo(vehiculoBase), cliente].filter(Boolean).join(' · '),
    vehiculo: vehiculoBase,
  }))
  if (opciones.length === 0 && PATENTE.test(limpia)) {
    opciones.push({
      valor: PATENTE_NUEVA,
      texto: `Patente nueva: ${limpia} — cargar auto y cliente`,
      patente: limpia,
    })
  }
  return opciones
}
