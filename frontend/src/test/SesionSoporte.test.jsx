import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { useEffect } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AuthProvider, useAuth } from '@/context/AuthContext'
import { SoporteProvider, useSoporte } from '@/context/SoporteContext'
import { ToastProvider } from '@/context/ToastContext'
import { api, getTallerSoporte, setTallerSoporte } from '@/lib/api'
import { tallerService } from '@/services/taller'

const auth = vi.hoisted(() => ({ login: vi.fn(), perfil: vi.fn(), logout: vi.fn(() => Promise.resolve(null)) }))
vi.mock('@/services/auth', () => ({ authService: auth }))

const fetchMock = vi.hoisted(() => vi.fn())
vi.stubGlobal('fetch', fetchMock)

const CLAVE = 'boxly.soporte'
const SUPER = { id: 1, nombre: 'Root', apellido: 'Box', rol: 'superadmin' }

function respuestaJson(datos) {
  return {
    ok: true,
    status: 200,
    headers: new Headers({ 'content-type': 'application/json' }),
    text: async () => JSON.stringify(datos),
  }
}

function headersDe(llamada) {
  return llamada[1].headers
}

// Una pantalla que pide datos en su primer efecto, como cualquier página.
function PantallaQuePide() {
  const { token } = useAuth()
  useEffect(() => {
    api.get('/api/v1/clientes', token).catch(() => {})
  }, [token])
  return null
}

function Sonda() {
  const { autenticado, login, logout } = useAuth()
  const soporte = useSoporte()
  return (
    <div>
      <output data-testid="auth">{autenticado ? 'si' : 'no'}</output>
      <output data-testid="soporte">{soporte.activo ? soporte.taller.nombre : 'no'}</output>
      <button onClick={() => login({ email: 'a@b.c', password: 'x' })}>login</button>
      <button onClick={logout}>logout</button>
      <button onClick={() => soporte.entrar({ id: 7, nombre: 'Taller Siete' })}>entrar-7</button>
      <button onClick={() => soporte.entrar({ id: 8, nombre: 'Taller Ocho' })}>entrar-8</button>
    </div>
  )
}

// Espera a que resuelva el perfil que AuthProvider pide al montar.
async function montar(hijos = null) {
  render(
    <MemoryRouter>
      <ToastProvider>
        <AuthProvider>
          <SoporteProvider>
            <Sonda />
            {hijos}
          </SoporteProvider>
        </AuthProvider>
      </ToastProvider>
    </MemoryRouter>,
  )
  await act(async () => {})
}

describe('sesión y modo soporte', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
    sessionStorage.clear()
    setTallerSoporte(null)
    auth.perfil.mockResolvedValue(SUPER)
    auth.login.mockResolvedValue({ access_token: 'tok-nuevo', usuario: SUPER })
    fetchMock.mockImplementation(async () => respuestaJson({ id: 1, nombre: 'x' }))
  })

  it('F5 en soporte: el primer request de la pantalla ya sale con X-Taller-Soporte', async () => {
    localStorage.setItem('boxly_token', 'tok')
    localStorage.setItem('boxly_usuario', JSON.stringify(SUPER))
    sessionStorage.setItem(
      CLAVE,
      JSON.stringify({ taller: { id: 7, nombre: 'Taller Siete' }, hasta: null }),
    )

    await montar(<PantallaQuePide />)

    expect(screen.getByTestId('soporte')).toHaveTextContent('Taller Siete')
    await waitFor(() => expect(fetchMock).toHaveBeenCalled())
    const pedido = fetchMock.mock.calls.find(([url]) => url.endsWith('/api/v1/clientes'))
    expect(headersDe(pedido)['X-Taller-Soporte']).toBe('7')
  })

  it('logout sale del modo soporte: estado, sessionStorage y header', async () => {
    localStorage.setItem('boxly_token', 'tok')
    localStorage.setItem('boxly_usuario', JSON.stringify(SUPER))
    await montar()

    fireEvent.click(screen.getByRole('button', { name: 'entrar-7' }))
    expect(screen.getByTestId('soporte')).toHaveTextContent('Taller Siete')
    expect(sessionStorage.getItem(CLAVE)).not.toBeNull()

    fireEvent.click(screen.getByRole('button', { name: 'logout' }))

    expect(screen.getByTestId('auth')).toHaveTextContent('no')
    expect(screen.getByTestId('soporte')).toHaveTextContent('no')
    expect(sessionStorage.getItem(CLAVE)).toBeNull()
    expect(getTallerSoporte()).toBeNull()

    await api.get('/api/v1/clientes', 'otro')
    expect(headersDe(fetchMock.mock.calls.at(-1))['X-Taller-Soporte']).toBeUndefined()
  })

  it('logout vacía el caché del taller: el próximo usuario no ve los datos del anterior', async () => {
    localStorage.setItem('boxly_token', 'tok')
    localStorage.setItem('boxly_usuario', JSON.stringify(SUPER))
    await montar()

    fetchMock.mockResolvedValueOnce(respuestaJson({ nombre: 'Taller Viejo', cuit: '20-1' }))
    expect(await tallerService.obtener('tok')).toMatchObject({ nombre: 'Taller Viejo' })

    fireEvent.click(screen.getByRole('button', { name: 'logout' }))
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'login' }))
    })
    await waitFor(() => expect(screen.getByTestId('auth')).toHaveTextContent('si'))

    fetchMock.mockResolvedValueOnce(respuestaJson({ nombre: 'Taller Nuevo', cuit: '30-2' }))
    expect(await tallerService.obtener('tok-nuevo')).toMatchObject({ nombre: 'Taller Nuevo' })
  })

  it('el caché del taller no se reusa al cambiar de taller en soporte', async () => {
    localStorage.setItem('boxly_token', 'tok')
    localStorage.setItem('boxly_usuario', JSON.stringify(SUPER))
    await montar()

    fireEvent.click(screen.getByRole('button', { name: 'entrar-7' }))
    fetchMock.mockResolvedValueOnce(respuestaJson({ nombre: 'Taller Siete' }))
    expect(await tallerService.obtener('tok')).toMatchObject({ nombre: 'Taller Siete' })
    // Mismo contexto: sale del caché, sin otro request.
    const pedidos = fetchMock.mock.calls.length
    expect(await tallerService.obtener('tok')).toMatchObject({ nombre: 'Taller Siete' })
    expect(fetchMock.mock.calls.length).toBe(pedidos)

    fireEvent.click(screen.getByRole('button', { name: 'entrar-8' }))
    fetchMock.mockResolvedValueOnce(respuestaJson({ nombre: 'Taller Ocho' }))
    expect(await tallerService.obtener('tok')).toMatchObject({ nombre: 'Taller Ocho' })
    expect(headersDe(fetchMock.mock.calls.at(-1))['X-Taller-Soporte']).toBe('8')
  })
})
