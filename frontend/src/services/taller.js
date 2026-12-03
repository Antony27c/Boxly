import { api, getTallerSoporte } from '@/lib/api'
import { alCerrarSesion } from '@/lib/sesion'

const RECURSO = '/api/v1/taller'

// Los datos del taller cambian muy de vez en cuando y los usan varias
// pantallas a la vez (panel de control, ticket de cobro, portal del cliente):
// se piden una sola vez por sesión y quedan en cache a nivel módulo.
// `actualizar` pisa el cache con la respuesta del servidor, así el resto de la
// app ve los datos nuevos sin otra llamada; `obtener(token, true)` fuerza una
// lectura nueva (lo usa `recargar` del hook useTaller).
// El cache es de un contexto (token + taller en soporte): con otro usuario o
// en soporte de otro taller no se reusa, y el logout lo vacía.
let cache = null
let enCurso = null
let version = 0

function contexto(token) {
  return `${token ?? ''}|${getTallerSoporte() ?? ''}`
}

function vaciar() {
  cache = null
  enCurso = null
  version += 1
}

alCerrarSesion(vaciar)

function pedir(token) {
  const mia = ++version
  const clave = contexto(token)
  const promesa = api
    .get(RECURSO, token)
    .then((datos) => {
      // Si mientras tanto hubo una actualización o una lectura más nueva,
      // esta respuesta ya quedó vieja: no pisa el cache.
      if (mia === version) cache = { clave, datos }
      return datos
    })
    .finally(() => {
      if (enCurso?.promesa === promesa) enCurso = null
    })
  enCurso = { clave, promesa }
  return promesa
}

export const tallerService = {
  obtener: (token, forzar = false) => {
    if (!forzar) {
      const clave = contexto(token)
      if (cache?.clave === clave) return Promise.resolve(cache.datos)
      if (enCurso?.clave === clave) return enCurso.promesa
    }
    return pedir(token)
  },

  // Actualización parcial: el llamador manda solo los campos que cambiaron.
  // La respuesta ya es el TallerResponse completo, así que renueva el cache.
  actualizar: (datos, token) => {
    version += 1
    const clave = contexto(token)
    return api.put(RECURSO, datos, token).then((actualizado) => {
      cache = { clave, datos: actualizado }
      return actualizado
    })
  },
}
