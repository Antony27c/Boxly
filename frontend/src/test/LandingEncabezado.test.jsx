import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import Landing from '@/pages/Landing'
import Encabezado from '@/components/landing/Encabezado'
import Raiz from '@/routes/Raiz'

// Las secciones de la landing fetchean datos públicos al montarse; acá solo
// interesa la estructura, así que la API queda colgada (nunca responde) para
// que ninguna sección actualice estado después del render.
vi.mock('@/lib/api', () => {
  const pendiente = () => new Promise(() => {})
  return {
    api: {
      get: vi.fn(pendiente),
      getConTotal: vi.fn(pendiente),
      post: vi.fn(pendiente),
      put: vi.fn(pendiente),
      patch: vi.fn(pendiente),
      delete: vi.fn(pendiente),
    },
    ApiError: class ApiError extends Error {},
  }
})

const authState = vi.hoisted(() => ({ value: {} }))
vi.mock('@/context/AuthContext', () => ({
  useAuth: () => authState.value,
}))

function montarLanding() {
  return render(
    <MemoryRouter>
      <Landing />
    </MemoryRouter>,
  )
}

function RutaProbada() {
  const { pathname, hash } = useLocation()
  return <output aria-label="Ruta pública actual">{pathname}{hash}</output>
}
describe('Landing', () => {
  it('tiene un solo h1 en toda la página', () => {
    montarLanding()
    const titulos = screen.getAllByRole('heading', { level: 1 })
    expect(titulos).toHaveLength(1)
    expect(titulos[0]).toHaveTextContent('Todo el taller')
  })

  it('Inicio muestra el recorrido completo antes de planes y contacto sin visitar otra página', () => {
    render(
      <MemoryRouter initialEntries={['/boxly']}>
        <Landing />
        <RutaProbada />
      </MemoryRouter>,
    )

    const principal = screen.getByRole('main')
    const secciones = ['inicio', 'recorrido', 'tablero', 'planes', 'contacto']
      .map((id) => principal.querySelector(`section#${id}`))
    for (const seccion of secciones) {
      expect(seccion).toBeInTheDocument()
      expect(seccion).toBeVisible()
    }
    for (let indice = 0; indice < secciones.length - 1; indice += 1) {
      // Orden de lectura real: no alcanza con que las secciones existan en otras rutas.
      expect(secciones[indice].compareDocumentPosition(secciones[indice + 1]) & Node.DOCUMENT_POSITION_FOLLOWING)
        .toBe(Node.DOCUMENT_POSITION_FOLLOWING)
    }

    const [propuesta, recorrido, tablero] = secciones
    expect(within(propuesta).getByRole('heading', { level: 1 })).toBeVisible()
    const pasos = within(recorrido.querySelector('ol')).getAllByRole('listitem')
    expect(pasos).toHaveLength(3)
    const titulos = pasos.map((paso) => within(paso).getByRole('heading').textContent)
    expect(titulos).toEqual([
      'Recepción abre la orden',
      'El mecánico registra la reparación',
      'El cliente sabe cuándo retirarlo',
    ])
    expect(within(recorrido).getByRole('img', { name: /taller|mec[aá]nic|auto|veh[ií]culo/i })).toBeVisible()

    expect(within(tablero).getByRole('heading', { level: 2, name: '¿Qué queda por resolver hoy?' })).toBeVisible()
    const vistaHoy = within(tablero).getByRole('figure')
    expect(within(vistaHoy).getByText('Hoy')).toBeInTheDocument()
    expect(within(vistaHoy).getByText('Turnos de hoy')).toBeInTheDocument()
    expect(within(vistaHoy).getByText('Tablero de recepción con datos de ejemplo.')).toBeVisible()

    const verRecorrido = within(propuesta).getByRole('link', { name: 'Ver cómo funciona' })
    expect(verRecorrido).toHaveAttribute('href', '#recorrido')
    fireEvent.click(verRecorrido)
    expect(screen.getByLabelText('Ruta pública actual')).toHaveTextContent(/^\/boxly$/)
    expect(principal.querySelector('#contacto')).toBeVisible()
  })

  it.each([
    ['inicio', 'Inicio', '#contacto'],
    ['producto', 'Producto', '/boxly#contacto'],
    ['planes', 'Planes', '/boxly#contacto'],
  ])('navega a las páginas y marca %s como actual', (pagina, actual, contacto) => {
    render(<Encabezado pagina={pagina} pausada={false} alternarPausa={vi.fn()} />, { wrapper: MemoryRouter })
    const nav = within(screen.getByRole('navigation', { name: 'Secciones' }))
    expect(nav.getByRole('link', { name: 'Inicio' })).toHaveAttribute('href', '/boxly')
    expect(nav.getByRole('link', { name: 'Producto' })).toHaveAttribute('href', '/boxly/producto')
    expect(nav.getByRole('link', { name: 'Planes' })).toHaveAttribute('href', '/boxly/planes')
    expect(nav.getByRole('link', { current: 'page' })).toHaveTextContent(actual)
    for (const cta of screen.getAllByRole('link', { name: 'Pedí una demo' })) {
      expect(cta).toHaveAttribute('href', contacto)
    }
    expect(screen.queryAllByRole('button', { name: 'Pausar las animaciones del taller' }).length > 0)
      .toBe(pagina !== 'inicio')
  })

  it('desde privacidad lleva al formulario de Inicio y no marca ninguna página comercial', () => {
    render(<Encabezado />, { wrapper: MemoryRouter })
    expect(screen.queryByRole('link', { current: 'page' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Pausar las animaciones del taller' })).not.toBeInTheDocument()
    for (const cta of screen.getAllByRole('link', { name: 'Pedí una demo' })) {
      expect(cta).toHaveAttribute('href', '/boxly#contacto')
    }
  })

  it('tiene el link "Saltar al contenido" apuntando a #contenido', () => {
    montarLanding()
    expect(screen.getByRole('link', { name: 'Saltar al contenido' })).toHaveAttribute('href', '#contenido')
    expect(document.getElementById('contenido')).not.toBeNull()
  })

  it('"Pedí una demo" queda a mano también en celular y tablet, sin abrir el menú', () => {
    montarLanding()
    const encabezado = screen.getByRole('navigation', { name: 'Secciones' }).closest('header')
    // Uno para escritorio (lg) y otro compacto para celular y tablet.
    const demos = within(encabezado).getAllByRole('link', { name: 'Pedí una demo' })
    expect(demos).toHaveLength(2)
    demos.forEach((demo) => {
      expect(demo).toHaveAttribute('href', '#contacto')
      expect(demo.className).toContain('whitespace-nowrap')
      expect(demo).not.toHaveClass('hidden')
    })
  })

  it('Inicio va sin engranajes de fondo', () => {
    montarLanding()
    expect(document.querySelector('.landing-fondo')).toBeInTheDocument()
    expect(document.querySelector('.landing-engranajes')).not.toBeInTheDocument()
  })

  it('"Ingresar" apunta a /login', () => {
    montarLanding()
    const enlaces = screen.getAllByRole('link', { name: 'Ingresar' })
    expect(enlaces.length).toBeGreaterThan(0)
    for (const enlace of enlaces) {
      expect(enlace).toHaveAttribute('href', '/login')
    }
  })

  it('el menú móvil abre con el botón y se cierra con Escape', () => {
    montarLanding()
    const boton = screen.getByRole('button', { name: 'Abrir menú' })
    expect(boton).toHaveAttribute('aria-expanded', 'false')

    fireEvent.click(boton)
    expect(boton).toHaveAttribute('aria-expanded', 'true')
    const menu = screen.getByRole('navigation', { name: 'Secciones (menú)' })
    expect(within(menu).getByRole('link', { name: 'Producto' })).toHaveAttribute('href', '/boxly/producto')

    fireEvent.keyDown(document.body, { key: 'Escape' })
    expect(screen.queryByRole('navigation', { name: 'Secciones (menú)' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Abrir menú' })).toHaveFocus()
  })

  it('al elegir una opción del menú móvil este se cierra', () => {
    montarLanding()
    fireEvent.click(screen.getByRole('button', { name: 'Abrir menú' }))
    const menu = screen.getByRole('navigation', { name: 'Secciones (menú)' })
    fireEvent.click(within(menu).getByRole('link', { name: 'Planes' }))
    expect(screen.queryByRole('navigation', { name: 'Secciones (menú)' })).not.toBeInTheDocument()
  })
})

describe('Raiz sin sesión', () => {
  beforeEach(() => {
    authState.value = { autenticado: false, usuario: null, cargandoSesion: false }
  })

  it('muestra la landing en vez de redirigir a /login', () => {
    render(
      <MemoryRouter>
        <Raiz />
      </MemoryRouter>,
    )
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Todo el taller')
    expect(screen.getByRole('link', { name: 'Saltar al contenido' })).toBeInTheDocument()
  })
})
