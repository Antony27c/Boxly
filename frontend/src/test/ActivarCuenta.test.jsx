import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ActivarCuenta from '@/pages/ActivarCuenta'
import { authService } from '@/services/auth'

vi.mock('@/services/auth', () => ({
  authService: { activacionInfo: vi.fn(), activar: vi.fn() },
}))

vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({ login: vi.fn().mockResolvedValue({ rol: 'cliente' }) }),
}))

const CLIENTE = { nombre: 'Juan', apellido: 'Perez', email: 'juan@x.com', dni: '•••••678' }

function Ubicacion() {
  const { pathname, search, hash } = useLocation()
  return <p data-testid="url">{`${pathname}${search}${hash}`}</p>
}

function montar(entrada) {
  return render(
    <MemoryRouter initialEntries={[entrada]}>
      <Routes>
        <Route
          path="/activar"
          element={
            <>
              <ActivarCuenta />
              <Ubicacion />
            </>
          }
        />
        <Route path="*" element={<Ubicacion />} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('ActivarCuenta', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    authService.activacionInfo.mockResolvedValue(CLIENTE)
  })

  it('lee el token del fragmento, lo manda por POST y lo saca de la URL', async () => {
    montar('/activar#token=abc.def')
    expect(await screen.findByText('Juan Perez')).toBeInTheDocument()
    expect(authService.activacionInfo).toHaveBeenCalledWith('abc.def')
    await waitFor(() => expect(screen.getByTestId('url')).toHaveTextContent(/^\/activar$/))
  })

  it('los enlaces viejos con ?token= siguen andando', async () => {
    montar('/activar?token=viejo.tok')
    expect(await screen.findByText('Juan Perez')).toBeInTheDocument()
    expect(authService.activacionInfo).toHaveBeenCalledWith('viejo.tok')
    await waitFor(() => expect(screen.getByTestId('url')).toHaveTextContent(/^\/activar$/))
  })

  it('sin token avisa que falta el enlace', () => {
    montar('/activar')
    expect(screen.getByText(/Falta el enlace de activación/)).toBeInTheDocument()
    expect(authService.activacionInfo).not.toHaveBeenCalled()
  })

  it.each([
    ['/portal/orden/7', '/portal/orden/7'],
    ['https://otro.com', '/portal'],
  ])('después de activar sigue al presupuesto, solo dentro del portal (%s)', async (ir, destino) => {
    montar(`/activar#token=abc&ir=${ir}`)
    fireEvent.change(await screen.findByLabelText('Contraseña'), { target: { value: 'clave1234' } })
    fireEvent.change(screen.getByLabelText('Repetí la contraseña'), { target: { value: 'clave1234' } })
    fireEvent.click(screen.getByLabelText('Confirmo que mis datos son correctos.'))
    fireEvent.click(screen.getByRole('button', { name: 'Activar mi cuenta' }))
    await waitFor(() => expect(screen.getByTestId('url').textContent).toBe(destino))
  })
})
