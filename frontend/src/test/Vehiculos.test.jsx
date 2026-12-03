import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import Vehiculos from '@/pages/Vehiculos'

const vehiculos = vi.hoisted(() => ({ listar: vi.fn(), listarPaginado: vi.fn() }))
const clientes = vi.hoisted(() => ({
  listar: vi.fn(),
  contar: vi.fn(),
  obtener: vi.fn(),
  buscarOpciones: vi.fn(),
}))
vi.mock('@/services/vehiculos', () => ({ vehiculosService: vehiculos }))
vi.mock('@/services/clientes', async (importOriginal) => ({
  ...(await importOriginal()),
  clientesService: clientes,
}))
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
  cliente_nombre: 'Pérez, Juan',
}))
const JUAN = { id: 1, nombre: 'Juan', apellido: 'Pérez', dni: '30111222' }
const ANA = { id: 2, nombre: 'Ana', apellido: 'Gómez', dni: '30222333' }

function montar(url = '/vehiculos') {
  return render(
    <MemoryRouter initialEntries={[url]}>
      <Vehiculos />
    </MemoryRouter>,
  )
}

const ESPERA = { timeout: 4000 }

describe('Vehiculos', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vehiculos.listarPaginado.mockResolvedValue({ items: PAGINA, total: 45 })
    clientes.contar.mockResolvedValue(2)
    clientes.obtener.mockResolvedValue(JUAN)
    clientes.buscarOpciones.mockResolvedValue([
      { valor: '2', texto: 'Gómez, Ana', detalle: 'DNI 30222333', cliente: ANA },
    ])
  })

  it('pide una página al servidor, muestra el dueño que viene con el vehículo y no baja clientes', async () => {
    montar()
    expect(await screen.findByText('Mostrando 1 a 20 de 45', {}, ESPERA)).toBeInTheDocument()
    expect(vehiculos.listarPaginado).toHaveBeenCalledWith(
      { limit: 20, offset: 0, q: '', cliente_id: '' },
      'tok',
    )
    expect(screen.getAllByText('Pérez, Juan').length).toBeGreaterThan(0)
    expect(clientes.contar).toHaveBeenCalledWith('tok')
    expect(vehiculos.listar).not.toHaveBeenCalled()
    expect(clientes.listar).not.toHaveBeenCalled()

    fireEvent.click(screen.getByRole('button', { name: /siguiente/i }))
    await waitFor(() =>
      expect(vehiculos.listarPaginado).toHaveBeenLastCalledWith(
        { limit: 20, offset: 20, q: '', cliente_id: '' },
        'tok',
      ),
    )
  })

  it('la búsqueda la hace el servidor', async () => {
    montar()
    await screen.findByText('Mostrando 1 a 20 de 45', {}, ESPERA)
    fireEvent.change(screen.getByLabelText('Buscar por patente o modelo'), { target: { value: 'focus' } })
    await waitFor(() =>
      expect(vehiculos.listarPaginado).toHaveBeenLastCalledWith(
        { limit: 20, offset: 0, q: 'focus', cliente_id: '' },
        'tok',
      ),
    )
  })

  it('el filtro de cliente busca en el servidor y filtra por su id', async () => {
    montar()
    await screen.findByText('Mostrando 1 a 20 de 45', {}, ESPERA)
    const selector = screen.getByLabelText('Cliente')
    fireEvent.focus(selector)
    fireEvent.change(selector, { target: { value: 'gom' } })
    fireEvent.click(await screen.findByRole('option', { name: /Gómez, Ana/ }, ESPERA))

    expect(clientes.buscarOpciones).toHaveBeenCalledWith('gom', 'tok')
    await waitFor(() =>
      expect(vehiculos.listarPaginado).toHaveBeenLastCalledWith(
        { limit: 20, offset: 0, q: '', cliente_id: '2' },
        'tok',
      ),
    )
    expect(selector).toHaveValue('Gómez, Ana')
  })

  it('con ?cliente= muestra el nombre de ese cliente pidiéndolo por id', async () => {
    montar('/vehiculos?cliente=1')
    await screen.findByText('Mostrando 1 a 20 de 45', {}, ESPERA)
    expect(vehiculos.listarPaginado).toHaveBeenCalledWith(
      { limit: 20, offset: 0, q: '', cliente_id: '1' },
      'tok',
    )
    await waitFor(() => expect(screen.getByLabelText('Cliente')).toHaveValue('Pérez, Juan'))
    expect(clientes.obtener).toHaveBeenCalledWith('1', 'tok')
  })
})
