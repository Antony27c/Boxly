// ¿La persona pidió menos movimiento? Vale tanto la preferencia de Boxly
// ("Reducir movimiento", clase en <html>) como la del sistema operativo.
export function prefiereMenosMovimiento() {
  if (typeof document !== 'undefined' && document.documentElement.classList.contains('reducir-movimiento')) {
    return true
  }
  return (
    typeof window !== 'undefined' &&
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  )
}
