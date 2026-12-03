// Clases compartidas por Button y por los Link que se ven como botón.

export const BASE_BOTON =
  'inline-flex items-center justify-center gap-2 rounded-lg px-5 py-2.5 text-sm font-semibold tracking-wide'

export const COLORES_BOTON = {
  primario: 'bg-amber text-sobre-amber hover:bg-amber-soft',
  secundario: 'bg-graphite-600 text-ink hover:bg-graphite-500',
  fantasma: 'bg-transparent text-muted hover:text-ink hover:bg-graphite-700',
  peligro: 'bg-danger text-white hover:bg-danger/85',
}

/* Mismas clases que un Button de esa variante, para un Link que tiene que
   verse como botón (no se deshabilita ni se achica al tocarlo). */
export function clasesBoton(variante = 'primario') {
  return `${BASE_BOTON} transition-colors ${COLORES_BOTON[variante]}`
}
