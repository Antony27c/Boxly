import logo from '@/assets/logo-boxly.png'

const MEDIDAS = {
  sm: { caja: 'h-8 w-8', texto: 'text-lg' },
  md: { caja: 'h-10 w-10', texto: 'text-2xl' },
  lg: { caja: 'h-14 w-14', texto: 'text-3xl' },
}

// Con `marca` ({ nombre, logo }) muestra la del taller en lugar de la de Boxly.
export default function Logo({ tamano = 'md', marca = null }) {
  const medidas = MEDIDAS[tamano]

  if (marca) {
    return (
      <span className="flex min-w-0 items-center gap-2.5">
        {marca.logo && (
          <img
            src={marca.logo}
            alt=""
            className="h-10 max-w-[5.5rem] shrink-0 rounded-md bg-white object-contain p-1"
          />
        )}
        <span className="min-w-0">
          <span className="line-clamp-2 break-words font-bold leading-tight tracking-tight text-ink">
            {marca.nombre}
          </span>
          <span className="block text-[11px] leading-tight text-muted">con Boxly</span>
        </span>
      </span>
    )
  }

  return (
    <div className="flex items-center gap-2.5">
      <img src={logo} alt="Boxly" className={`${medidas.caja} object-contain`} />
      <span className={`${medidas.texto} font-bold leading-none tracking-tight text-ink`}>
        Boxly
      </span>
    </div>
  )
}
