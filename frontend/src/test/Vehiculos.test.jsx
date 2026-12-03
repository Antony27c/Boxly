import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import Vehiculos from '@/pages/Vehiculos'

const vehiculos = vi.hoisted(() => ({ listar: vi.fn(), listarPaginado: vi.fn() }))
const clientes = vi.hoisted(() => ({ listar: vi.fn() }))
vi.mock('@/services/vehiculos', () => ({ vehiculosService: vehiculos }))
vi.mock('@/services/clientes', () => ({ clientesService: clientes }))
vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({
    token: 'tok',
    usuario: { id: 1, nombre: 'Admin', apellido: 'Sistema', rol: 'administrador' },
    autenticado: true,
    cargandoSesion: false,
  }),
}))

const PAGINA = Array.from({ length: 20 }, (_, i) => ({
  id: i + 1,
  patente: `AA${String(i).padStart(3, '0')}BB`,
  marca: 'Ford',
  modelo: 'Focus',
  cliente_id: 1,
}))

function montar(url = '/vehiculos') {
  return render(
    <MemoryRouter initialEntries={[url]}>
      <Vehiculos />
    </MemoryRouter>,
  )
}

describe('Vehiculos', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vehiculos.listarPaginado.mockResolvedValue({ items: PAGINA, total: 45 })
    clientes.listar.mockResolvedValue([{ id: 1, nombre: 'Juan', apellido: 'Pérez' }])
  })

  it('pide una página al servidor y pagina', async () => {
    montar()
    expect(await screen.findByText('Mostrando 1 a 20 de 45', {}, { timeout: 4000 })).toBeInTheDocument()
    expect(vehiculos.listarPaginado).toHaveBeenCalledWith(
      { limit: 20, offset: 0, q: '', cliente_id: '' },
      'tok',
    )
    expect(vehiculos.listar).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: /siguiente/i }))
    await waitFor(() =>
      expect(vehiculos.listarPaginado).toHaveBeenLastCalledWith(
        { limit: 20, offset: 20, q: '', cliente_id: '' },
        'tok',
      ),
    )
  })

  it('la búsqueda y el filtro por cliente los hace el servidor', async () => {
    montar('/vehiculos?cliente=1')
    await screen.findByText('Mostrando 1 a 20 de 45', {}, { timeout: 4000 })
    fireEvent.change(screen.getByLabelText('Buscar por patente o modelo'), { target: { value: 'focus' } })
    await waitFor(() =>
      expect(vehiculos.listarPaginado).toHaveBeenLastCalledWith(
        { limit: 20, offset: 0, q: 'focus', cliente_id: '1' },
        'tok',
      ),
    )
  })
})
