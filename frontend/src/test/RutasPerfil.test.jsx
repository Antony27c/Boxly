import { render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from '@/App'

// Prueba la tabla de rutas real de App.jsx: quién entra a /perfil y a /configuracion.
const auth = vi.hoisted(() => ({ usuario: null }))

vi.mock('@/context/AuthContext', () => ({
  AuthProvider: ({ children }) => children,
  useAuth: () => ({
    token: 'tok',
    usuario: auth.usuario,
    autenticado: Boolean(auth.usuario),
    cargandoSesion: false,
  }),
}))
vi.mock('@/context/TemaContext', () => ({ TemaProvider: ({ children }) => children }))
vi.mock('@/context/ToastContext', () => ({ ToastProvider: ({ children }) => children }))
vi.mock('@/context/SoporteContext', () => ({
  SoporteProvider: ({ children }) => children,
  useSoporte: () => ({ activo: false }),
}))
vi.mock('@/routes/GuardiaClave', async () => {
  const { Outlet } = await import('react-router-dom')
  return { default: () => <Outlet /> }
})
vi.mock('@/components/terminos/GuardiaTerminos', async () => {
  const { Outlet } = await import('react-router-dom')
  return { default: () => <Outlet /> }
})
vi.mock('@/components/suscripcion/GuardiaEncuesta', async () => {
  const { Outlet } = await import('react-router-dom')
  return { default: () => <Outlet /> }
})
vi.mock('@/layouts/AppLayout', async () => {
  const { Outlet } = await import('react-router-dom')
  return { default: () => <Outlet /> }
})
vi.mock('@/pages/Perfil', () => ({ default: () => <p>Pantalla Mi perfil</p> }))
vi.mock('@/pages/Configuracion', () => ({ default: () => <p>Pantalla Configuración</p> }))
vi.mock('@/pages/Plataforma', () => ({ default: () => <p>Pantalla Plataforma</p> }))
vi.mock('@/pages/Hoy', () => ({ default: () => <p>Pantalla Hoy</p> }))
vi.mock('@/pages/Portal', () => ({ default: () => <p>Pantalla Portal</p> }))

function abrir(ruta, rol) {
  auth.usuario = rol ? { id: 1, nombre: 'Ana', apellido: 'G', email: 'a@x.com', rol } : null
  window.history.pushState({}, '', ruta)
  return render(<App />)
}

describe('Rutas /perfil y /configuracion', () => {
  beforeEach(() => {
    window.history.pushState({}, '', '/')
  })

  it.each(['superadmin', 'administrador', 'recepcion', 'mecanico', 'cliente'])(
    '%s entra a /perfil y a /configuracion',
    async (rol) => {
      const { unmount } = abrir('/perfil', rol)
      expect(await screen.findByText('Pantalla Mi perfil', {}, { timeout: 5000 })).toBeInTheDocument()
      unmount()
      abrir('/configuracion', rol)
      expect(await screen.findByText('Pantalla Configuración', {}, { timeout: 5000 })).toBeInTheDocument()
    },
  )

  it('sin sesión /perfil manda al login', async () => {
    abrir('/perfil', null)
    await screen.findByRole('button', { name: 'Arrancar' })
    expect(window.location.pathname).toBe('/login')
  })

  it('/confirmar-email es pública (se abre desde el correo)', async () => {
    abrir('/confirmar-email', null)
    expect(await screen.findByText(/Falta el enlace de confirmación/)).toBeInTheDocument()
  })
})
