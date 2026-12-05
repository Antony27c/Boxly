import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ConfirmarEmail from '@/pages/ConfirmarEmail'
import { authService } from '@/services/auth'

const auth = vi.hoisted(() => ({ autenticado: false, logout: vi.fn() }))
vi.mock('@/services/auth', () => ({ authService: { confirmarCambioEmail: vi.fn() } }))
vi.mock('@/context/AuthContext', () => ({ useAuth: () => auth }))

function Ubicacion() {
  const { pathname, search, hash } = useLocation()
  return <p data-testid="url">{`${pathname}${search}${hash}`}</p>
}

function montar(entrada) {
  return render(
    <MemoryRouter initialEntries={[entrada]}>
      <Routes>
        <Route path="/confirmar-email" element={<><ConfirmarEmail /><Ubicacion /></>} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('ConfirmarEmail', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    auth.autenticado = false
    authService.confirmarCambioEmail.mockResolvedValue({ detail: 'Correo actualizado. Iniciá sesión con el correo nuevo.' })
  })

  it('lee el token del fragmento, lo manda por POST una sola vez y lo saca de la URL', async () => {
    montar('/confirmar-email#token=abc.def')

    expect(await screen.findByText(/Correo actualizado/)).toBeInTheDocument()
    expect(authService.confirmarCambioEmail).toHaveBeenCalledTimes(1)
    expect(authService.confirmarCambioEmail).toHaveBeenCalledWith('abc.def')
    await waitFor(() => expect(screen.getByTestId('url')).toHaveTextContent(/^\/confirmar-email$/))
    expect(screen.getByRole('link', { name: 'Iniciar sesión' })).toHaveAttribute('href', '/login')
  })

  it('no lee el token de la query: solo del fragmento', async () => {
    montar('/confirmar-email?token=abc.def')
    expect(await screen.findByText(/Falta el enlace/)).toBeInTheDocument()
    expect(authService.confirmarCambioEmail).not.toHaveBeenCalled()
  })

  it('sin token avisa que falta el enlace', async () => {
    montar('/confirmar-email')
    expect(await screen.findByText(/Falta el enlace de confirmación/)).toBeInTheDocument()
    expect(authService.confirmarCambioEmail).not.toHaveBeenCalled()
  })

  it('enlace vencido, usado o con el correo tomado: muestra el motivo del servidor', async () => {
    authService.confirmarCambioEmail.mockRejectedValue(new Error('El enlace venció o no es válido.'))
    montar('/confirmar-email#token=viejo.token')
    expect(await screen.findByText('El enlace venció o no es válido.')).toBeInTheDocument()
    expect(auth.logout).not.toHaveBeenCalled()
  })

  it('si había una sesión abierta en este navegador, la cierra (el servidor ya cerró todas)', async () => {
    auth.autenticado = true
    montar('/confirmar-email#token=abc.def')
    await screen.findByText(/Correo actualizado/)
    expect(auth.logout).toHaveBeenCalledTimes(1)
  })

  it('sin sesión no intenta cerrar nada', async () => {
    montar('/confirmar-email#token=abc.def')
    await screen.findByText(/Correo actualizado/)
    expect(auth.logout).not.toHaveBeenCalled()
  })
})
