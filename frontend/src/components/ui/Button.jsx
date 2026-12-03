import Icono from '@/components/ui/Icono'
import { BASE_BOTON, COLORES_BOTON } from './ButtonClases'

const estilos = {
  primario: `${COLORES_BOTON.primario} disabled:bg-amber/40 disabled:text-sobre-amber/60`,
  secundario: `${COLORES_BOTON.secundario} disabled:opacity-50`,
  fantasma: `${COLORES_BOTON.fantasma} disabled:opacity-50`,
  peligro: `${COLORES_BOTON.peligro} disabled:opacity-50`,
}

export default function Button({
  children,
  variante = 'primario',
  cargando = false,
  icono,
  className = '',
  disabled,
  ...props
}) {
  return (
    <button
      disabled={disabled || cargando}
      className={`${BASE_BOTON} transition motion-safe:active:scale-[0.98] disabled:cursor-not-allowed disabled:transform-none ${estilos[variante]} ${className}`}
      {...props}
    >
      {cargando ? <Spinner /> : icono ? <Icono nombre={icono} className="h-4 w-4" /> : null}
      {children}
    </button>
  )
}

function Spinner() {
  return (
    <svg className="h-4 w-4 animate-spin" viewBox="0 0 24 24" aria-hidden="true">
      <circle
        className="opacity-25"
        cx="12"
        cy="12"
        r="10"
        stroke="currentColor"
        strokeWidth="3"
        fill="none"
      />
      <path
        className="opacity-90"
        fill="currentColor"
        d="M12 2a10 10 0 0 1 10 10h-3a7 7 0 0 0-7-7V2Z"
      />
    </svg>
  )
}
