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
