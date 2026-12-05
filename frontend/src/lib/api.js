import { descargarBlob, nombreDeDescarga } from '@/lib/descargas'

/* Origen de la API. Vacío = mismo origen (en dev vite proxea /api). El
   fallback a localhost:8000 es solo para desarrollo: un build de producción
   sin VITE_API_URL llama a su propio origen. */
const BASE_URL = import.meta.env.VITE_API_URL ?? (import.meta.env.DEV ? 'http://localhost:8000' : '')

/* Códigos estables que el backend suma a algunos errores ({detail, codigo}).
   El frontend reconoce los errores por acá y nunca por el texto del detail,
   que se puede reescribir sin aviso. */
export const CODIGOS_ERROR = {
  suscripcionSoloLectura: 'suscripcion_solo_lectura',
  suscripcionSuspendida: 'suscripcion_suspendida',
  limitePersonal: 'limite_personal',
  planPersonalExcedido: 'plan_personal_excedido',
  tallerSuspendido: 'taller_suspendido',
  soporteSoloLectura: 'soporte_solo_lectura',
  soporteSinAcceso: 'soporte_sin_acceso',
  soporteSinDescargas: 'soporte_sin_descargas',
  cambioPasswordObligatorio: 'cambio_password_obligatorio',
}

export class ApiError extends Error {
  constructor(message, status, codigo = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.codigo = codigo
  }
}

/** ¿El error vino del servidor con este código estable? */
export function tieneCodigo(error, codigo) {
  return error instanceof ApiError && error.codigo === codigo
}

let onNoAutorizado = null
export function setUnauthorizedHandler(fn) {
  onNoAutorizado = fn
}

/* Modo soporte (P6): el SoporteContext fija el taller visitado y cada
   request del taller sale con el header X-Taller-Soporte. */
let tallerSoporte = null
export function setTallerSoporte(id) {
  tallerSoporte = id ?? null
}
export function getTallerSoporte() {
  return tallerSoporte
}

/* Cuando el backend responde 403 con el código `soporte_sin_acceso` (el
   taller revocó o venció el acceso), el contexto sale del modo soporte con un
   aviso. */
let onSoportePerdido = null
export function setSoportePerdidoHandler(fn) {
  onSoportePerdido = fn
}

/* Oyentes de los 403: cada uno recibe (error, { ruta, metodo }) y decide si
   le importa por `error.codigo` (por ejemplo, useSuscripcion recarga el
   estado ante un bloqueo por suscripción). Devuelve la desuscripción. */
const oyentesAcceso = new Set()
export function alErrorDeAcceso(handler) {
  oyentesAcceso.add(handler)
  return () => {
    oyentesAcceso.delete(handler)
  }
}

function avisarErrorDeAcceso(error, contexto) {
  for (const handler of [...oyentesAcceso]) {
    try {
      handler(error, contexto)
    } catch {
      // Un oyente roto no tiene que tapar el error original del request.
    }
  }
}

function mensajeSegunEstado(status, detalle) {
  if (detalle) return detalle
  if (status === 401) return 'Tu sesion vencio. Inicia sesion de nuevo.'
  if (status === 403) return 'Tu usuario no tiene permiso para esta acción.'
  if (status === 404) return 'No encontramos el recurso solicitado.'
  if (status >= 500) return 'El servidor no responde. Intentá de nuevo en unos minutos.'
  return 'No pudimos completar la operación.'
}

export function urlArchivo(ruta) {
  if (!ruta || /^(https?:|data:|blob:)/.test(ruta)) return ruta
  return `${BASE_URL}${ruta.startsWith('/') ? '' : '/'}${ruta}`
}

/* Única salida de red del front: todo request (JSON o binario) pasa por acá
   para llevar el token y el header de soporte y manejar 401/403 igual.
   Con `blob: true` la respuesta OK se devuelve como Blob (descargas). */
async function enviar(path, { method = 'GET', body, token, form = false, blob = false } = {}) {
  const headers = {}
  if (token) headers.Authorization = `Bearer ${token}`
  if (tallerSoporte != null) headers['X-Taller-Soporte'] = String(tallerSoporte)

  let payload
  if (body instanceof FormData) {
    payload = body
  } else if (form) {
    headers['Content-Type'] = 'application/x-www-form-urlencoded'
    payload = new URLSearchParams(body).toString()
  } else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }

  let response
  try {
    response = await fetch(`${BASE_URL}${path}`, { method, headers, body: payload })
  } catch {
    throw new ApiError('No hay conexión con el servidor. Intentá de nuevo en unos minutos.', 0)
  }

  if (blob && response.ok) return { datos: await response.blob(), headers: response.headers }

  const texto = await response.text()
  let datos
  try {
    datos = texto ? JSON.parse(texto) : null
  } catch {
    datos = null
  }

  if (!response.ok) {
    const detail = datos?.detail
    let detalle = Array.isArray(detail) ? detail[0]?.msg : detail
    const campo = datos?.errores?.[0]?.campo?.split(' -> ').pop()
    const base = detalle ?? 'Hay un error en los datos enviados'
    if (campo) detalle = `${base}: revisá el campo ${campo}.`
    const codigo = typeof datos?.codigo === 'string' ? datos.codigo : null
    const error = new ApiError(mensajeSegunEstado(response.status, detalle), response.status, codigo)
    if (response.status === 401 && token && onNoAutorizado) onNoAutorizado()
    if (response.status === 403) {
      if (codigo === CODIGOS_ERROR.soporteSinAcceso && onSoportePerdido) onSoportePerdido(detalle)
      avisarErrorDeAcceso(error, { ruta: path, metodo: method })
    }
    throw error
  }

  return { datos, headers: response.headers }
}

async function request(path, opciones = {}) {
  return (await enviar(path, opciones)).datos
}

export const api = {
  get: (path, token) => request(path, { token }),
  /* Para listados paginados: devuelve { items, total } donde total sale del
     header X-Total-Count (o de la cantidad de items si el header no llega). */
  getConTotal: async (path, token) => {
    const { datos, headers } = await enviar(path, { token })
    const items = Array.isArray(datos) ? datos : []
    const total = Number.parseInt(headers.get('x-total-count') ?? '', 10)
    return { items, total: Number.isNaN(total) ? items.length : total }
  },
  post: (path, body, token) => request(path, { method: 'POST', body, token }),
  put: (path, body, token) => request(path, { method: 'PUT', body, token }),
  patch: (path, body, token) => request(path, { method: 'PATCH', body, token }),
  del: (path, token) => request(path, { method: 'DELETE', token }),
  subir: (path, formData, token) => request(path, { method: 'POST', body: formData, token }),
  /* Descarga un archivo del servidor (ZIP, CSV): mismo manejo de errores que
     el resto y el nombre que mande Content-Disposition (o `nombre`). */
  descargar: async (path, token, nombre) => {
    const { datos, headers } = await enviar(path, { token, blob: true })
    descargarBlob(datos, nombreDeDescarga(headers, nombre))
  },
}

export const authApi = {
  login: ({ email, password }) => api.post('/api/v1/auth/login', { email, password }),
  perfil: (token) => api.get('/api/v1/auth/me', token),
  activacionInfo: (token) => api.get(`/api/v1/auth/activacion?token=${encodeURIComponent(token)}`),
  activar: (datos) => api.post('/api/v1/auth/activacion', datos),
}
