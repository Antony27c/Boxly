import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { authService } from '@/services/auth'
import { CODIGOS_ERROR, alErrorDeAcceso, setUnauthorizedHandler, tieneCodigo } from '../lib/api'
import { limpiarSesion, marcarSesionVencida, olvidarSesionVencida } from '@/lib/sesion'

const CLAVE_TOKEN = 'boxly_token'
const CLAVE_USUARIO = 'boxly_usuario'
const MAXIMO_DELAY_TIMEOUT = 2 ** 31 - 1

const AuthContext = createContext(null)

function vencimientoDelToken(token) {
  try {
    const base64 = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')
    const { exp } = JSON.parse(atob(base64))
    return exp ? exp * 1000 : null
  } catch {
    return null
  }
}

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem(CLAVE_TOKEN))
  const [usuario, setUsuario] = useState(() => {
    try {
      const guardado = localStorage.getItem(CLAVE_USUARIO)
      return guardado ? JSON.parse(guardado) : null
    } catch {
      localStorage.removeItem(CLAVE_USUARIO)
      return null
    }
  })
  const [cargandoSesion, setCargandoSesion] = useState(Boolean(localStorage.getItem(CLAVE_TOKEN)))
  const recienLogueado = useRef(false)
  // Token vigente para los handlers (401, vencimiento) sin re-suscribirlos.
  const tokenActual = useRef(token)

  const cerrarLocal = useCallback(() => {
    tokenActual.current = null
    localStorage.removeItem(CLAVE_TOKEN)
    localStorage.removeItem(CLAVE_USUARIO)
    setCargandoSesion(false)
    setToken(null)
    setUsuario(null)
    // Modo soporte, cachés de servicios: nada del usuario anterior sobrevive.
    limpiarSesion()
  }, [])

  /* La sesión se cayó sola (venció el JWT o el servidor respondió 401): Login
     avisa por qué volvió a aparecer. Sin token no hay nada que vencer (por
     ejemplo, el 401 de la llamada a /auth/logout después de salir). */
  const sesionVencida = useCallback(() => {
    if (!tokenActual.current) return
    marcarSesionVencida()
    cerrarLocal()
  }, [cerrarLocal])

  useEffect(() => {
    if (!token) return
    if (recienLogueado.current) {
      recienLogueado.current = false
      return
    }
    let vigente = true
    authService
      .perfil(token)
      .then((datos) => {
        if (!vigente) return
        setUsuario(datos)
        localStorage.setItem(CLAVE_USUARIO, JSON.stringify(datos))
      })
      .catch((error) => {
        if (!vigente) return
        // Solo un 401 es sesión inválida. Un 403 (taller con la suscripción
        // suspendida o en solo lectura) no tiene que cerrar la sesión: la
        // pantalla muestra el bloqueo y la persona sigue logueada.
        if (error.status !== 401) return
        sesionVencida()
      })
      .finally(() => {
        if (vigente) setCargandoSesion(false)
      })
    return () => {
      vigente = false
    }
  }, [token, sesionVencida])

  /* Guarda una sesión nueva ({ access_token, usuario }): la del login y la que
     devuelve el cambio de contraseña (el token anterior deja de valer). */
  const actualizarSesion = useCallback((datos) => {
    localStorage.setItem(CLAVE_TOKEN, datos.access_token)
    localStorage.setItem(CLAVE_USUARIO, JSON.stringify(datos.usuario))
    recienLogueado.current = true
    tokenActual.current = datos.access_token
    olvidarSesionVencida()
    setCargandoSesion(false)
    setToken(datos.access_token)
    setUsuario(datos.usuario)
    return datos.usuario
  }, [])

  /* Datos nuevos del usuario con la misma sesión (p. ej. después de editar el perfil). */
  const actualizarUsuario = useCallback((datos) => {
    localStorage.setItem(CLAVE_USUARIO, JSON.stringify(datos))
    setUsuario(datos)
  }, [])

  const login = useCallback(
    async ({ email, password }) => actualizarSesion(await authService.login({ email, password })),
    [actualizarSesion],
  )

  /* Salida pedida por la persona: se cierra local primero (no espera a la red)
     y después se avisa al servidor para que el token deje de valer. Va después
     de limpiarSesion() para que no salga con el header del modo soporte. Si
     la red falla, el token vence solo. */
  const logout = useCallback(() => {
    const token = tokenActual.current
    olvidarSesionVencida()
    cerrarLocal()
    if (token) authService.logout(token).catch(() => {})
  }, [cerrarLocal])

  useEffect(() => {
    setUnauthorizedHandler(sesionVencida)
  }, [sesionVencida])

  /* Si el servidor pide cambiar la clave temporal y el usuario guardado no lo
     sabía (por ejemplo, un reset hecho con la sesión abierta), se marca para
     que GuardiaClave lleve a /cambiar-clave en vez de mostrar 403 sueltos. */
  useEffect(
    () =>
      alErrorDeAcceso((error) => {
        if (!tieneCodigo(error, CODIGOS_ERROR.cambioPasswordObligatorio)) return
        setUsuario((previo) => {
          if (!previo || previo.debe_cambiar_password) return previo
          const marcado = { ...previo, debe_cambiar_password: true }
          localStorage.setItem(CLAVE_USUARIO, JSON.stringify(marcado))
          return marcado
        })
      }),
    [],
  )

  useEffect(() => {
    if (!token) return
    const vence = vencimientoDelToken(token)
    if (!vence) return
    const temporizador = setTimeout(
      sesionVencida,
      Math.min(Math.max(vence - Date.now(), 0), MAXIMO_DELAY_TIMEOUT),
    )
    return () => clearTimeout(temporizador)
  }, [token, sesionVencida])

  const valor = useMemo(
    () => ({
      token,
      usuario,
      autenticado: Boolean(token),
      cargandoSesion,
      login,
      logout,
      actualizarSesion,
      actualizarUsuario,
    }),
    [token, usuario, cargandoSesion, login, logout, actualizarSesion, actualizarUsuario],
  )

  return <AuthContext.Provider value={valor}>{children}</AuthContext.Provider>
}

// El hook queda junto al provider para no romper los imports existentes.
// eslint-disable-next-line react-refresh/only-export-components
export function useAuth() {
  const contexto = useContext(AuthContext)
  if (!contexto) throw new Error('useAuth debe usarse dentro de <AuthProvider>')
  return contexto
}
