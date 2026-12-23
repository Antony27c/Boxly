import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import Logo from '@/components/ui/Logo'
import Icono from '@/components/ui/Icono'
import { useTema } from '@/context/TemaContext'
import '@/styles/landing.css'

const PAGINAS = [
  { id: 'inicio', ruta: '/boxly', texto: 'Inicio' },
  { id: 'producto', ruta: '/boxly/producto', texto: 'Producto' },
  { id: 'planes', ruta: '/boxly/planes', texto: 'Planes' },
]

const enlaceSeccion =
  'whitespace-nowrap rounded-md px-3 py-2 text-sm font-medium text-muted transition-colors hover:bg-graphite-700 hover:text-ink'

function EnlacesPaginas({ pagina, cerrarMenu }) {
  return PAGINAS.map(({ id, ruta, texto }) => (
    <Link
      key={id}
      to={ruta}
      onClick={cerrarMenu}
      aria-current={id === pagina ? 'page' : undefined}
      className={`${enlaceSeccion} block aria-[current=page]:bg-amber/15 aria-[current=page]:text-amber-texto`}
    >
      {texto}
    </Link>
  ))
}

function EnlaceDemo({ pagina, children, ...props }) {
  return pagina === 'inicio'
    ? <a href="#contacto" {...props}>{children}</a>
    : <Link to="/boxly#contacto" {...props}>{children}</Link>
}

function BotonMovimiento({ pausada, alternarPausa }) {
  return (
    <button
      type="button"
      aria-label="Pausar las animaciones del taller"
      aria-pressed={pausada}
      onClick={alternarPausa}
      className="grid h-10 w-10 place-items-center rounded-md text-muted hover:bg-graphite-700 hover:text-ink motion-reduce:hidden"
    >
      <svg aria-hidden="true" viewBox="0 0 16 16" width="15" height="15" fill="currentColor">
        <path d={pausada ? 'M4 2.5 13 8l-9 5.5z' : 'M3.5 3h3v10h-3zm6 0h3v10h-3z'} />
      </svg>
    </button>
  )
}

export default function Encabezado({ pagina, pausada, alternarPausa }) {
  const [menuAbierto, setMenuAbierto] = useState(false)
  const botonMenuRef = useRef(null)
  const mostrarPausa = (pagina === 'producto' || pagina === 'planes') && Boolean(alternarPausa)

  // Escape cierra el menú y devuelve el foco al botón que lo abrió.
  useEffect(() => {
    if (!menuAbierto) return undefined
    function alTeclear(evento) {
      if (evento.key !== 'Escape') return
      setMenuAbierto(false)
      botonMenuRef.current?.focus()
    }
    document.addEventListener('keydown', alTeclear)
    return () => document.removeEventListener('keydown', alTeclear)
  }, [menuAbierto])

  function cerrarMenu() {
    setMenuAbierto(false)
  }

  return (
    <header className="sticky top-0 z-40 border-b border-graphite-600/60 bg-graphite-900/85 backdrop-blur">
      <a href="#contenido" className="landing-saltar">
        Saltar al contenido
      </a>

      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6">
        <Link to="/boxly" aria-label="Boxly, volver al inicio" onClick={cerrarMenu} className="shrink-0">
          <Logo tamano="sm" />
        </Link>

        <nav aria-label="Secciones" className="hidden items-center gap-0.5 lg:flex">
          <EnlacesPaginas pagina={pagina} cerrarMenu={cerrarMenu} />
        </nav>

        <div className="hidden shrink-0 items-center gap-2 lg:flex">
          {mostrarPausa && <BotonMovimiento pausada={pausada} alternarPausa={alternarPausa} />}
          <BotonTema />
          <Link
            to="/login"
            className="whitespace-nowrap rounded-md px-3 py-2 text-sm font-semibold text-ink transition-colors hover:bg-graphite-700"
          >
            Ingresar
          </Link>
          <EnlaceDemo pagina={pagina} className="landing-boton whitespace-nowrap !px-4 !py-2 text-sm">
            Pedí una demo
          </EnlaceDemo>
        </div>

        <div className="flex items-center gap-1 lg:hidden">
          <EnlaceDemo
            pagina={pagina}
            onClick={cerrarMenu}
            className="landing-boton mr-1 min-h-10 whitespace-nowrap !px-3 !py-2 !text-sm max-[339px]:!hidden sm:!px-3.5"
          >
            Pedí una demo
          </EnlaceDemo>
          {mostrarPausa && <BotonMovimiento pausada={pausada} alternarPausa={alternarPausa} />}
          <BotonTema />
          <button
            ref={botonMenuRef}
            type="button"
            aria-expanded={menuAbierto}
            aria-controls="menu-landing"
            aria-label={menuAbierto ? 'Cerrar menú' : 'Abrir menú'}
            onClick={() => setMenuAbierto((abierto) => !abierto)}
            className="grid h-10 w-10 place-items-center rounded-md text-ink transition-colors hover:bg-graphite-700"
          >
            <Icono nombre={menuAbierto ? 'cerrar' : 'menu'} className="h-5 w-5" />
          </button>
        </div>
      </div>

      {menuAbierto && (
        <nav
          id="menu-landing"
          aria-label="Secciones (menú)"
          className="border-t border-graphite-600/60 bg-graphite-900/95 px-4 pb-4 pt-2 backdrop-blur lg:hidden"
        >
          <div className="grid gap-1">
            <EnlacesPaginas pagina={pagina} cerrarMenu={cerrarMenu} />
          </div>
          <div className="mt-3 flex flex-col gap-2 border-t border-graphite-600/60 pt-4">
            <Link
              to="/login"
              onClick={cerrarMenu}
              className="landing-boton landing-boton--secundario"
            >
              Ingresar
            </Link>
            <EnlaceDemo pagina={pagina} onClick={cerrarMenu} className="landing-boton">
              Pedí una demo
            </EnlaceDemo>
          </div>
        </nav>
      )}
    </header>
  )
}

// Alterna claro/oscuro. TemaContext envuelve toda la app, también la landing.
function BotonTema() {
  const { oscuro, alternar } = useTema()
  return (
    <button
      type="button"
      onClick={alternar}
      aria-label={oscuro ? 'Cambiar al tema claro' : 'Cambiar al tema oscuro'}
      className="grid h-10 w-10 place-items-center rounded-md text-muted transition-colors hover:bg-graphite-700 hover:text-ink"
    >
      <Icono nombre={oscuro ? 'sol' : 'luna'} className="h-5 w-5" />
    </button>
  )
}
