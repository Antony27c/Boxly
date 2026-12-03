/* Limpiezas al cerrar la sesión: cada módulo con estado atado al usuario
   (modo soporte, cachés de servicios) registra la suya y AuthContext las
   corre en el logout, así el próximo usuario de la pestaña arranca limpio.
   Devuelve la desuscripción. */
const limpiezas = new Set()

export function alCerrarSesion(fn) {
  limpiezas.add(fn)
  return () => {
    limpiezas.delete(fn)
  }
}

export function limpiarSesion() {
  for (const fn of [...limpiezas]) {
    try {
      fn()
    } catch {
      // Una limpieza rota no tiene que frenar a las demás ni al logout.
    }
  }
}

/* Aviso de "tu sesión venció" para la pantalla de login: AuthContext lo marca
   cuando cierra la sesión por vencimiento o por un 401, y Login lo muestra una
   vez. sessionStorage: sobrevive a la navegación a /login pero no a la pestaña. */
const CLAVE_VENCIDA = 'boxly_sesion_vencida'

export function marcarSesionVencida() {
  try {
    sessionStorage.setItem(CLAVE_VENCIDA, '1')
  } catch {
    // Sin storage (modo privado estricto) el aviso no aparece: no es grave.
  }
}

export function haySesionVencida() {
  try {
    return sessionStorage.getItem(CLAVE_VENCIDA) === '1'
  } catch {
    return false
  }
}

export function olvidarSesionVencida() {
  try {
    sessionStorage.removeItem(CLAVE_VENCIDA)
  } catch {
    // Ídem: nada que limpiar.
  }
}
