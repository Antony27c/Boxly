import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { hoyAR } from '@/lib/fechas'
import Horarios from '@/pages/Horarios'
import { lunesDe, sumarDias } from '@/utils/fechas'

const mecanicos = vi.hoisted(() => ({
  listar: vi.fn(),
  calendario: vi.fn(),
  crearHorario: vi.fn(),
  actualizarHorario: vi.fn(),
  eliminarHorario: vi.fn(),
}))
const clientes = vi.hoisted(() => ({ listar: vi.fn() }))
const sesion = vi.hoisted(() => ({ rol: 'administrador' }))

vi.mock('@/services/mecanicos', async (importOriginal) => ({
  ...(await importOriginal()),
  mecanicosService: mecanicos,
}))
vi.mock('@/services/clientes', () => ({ clientesService: clientes }))
vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({
    token: 'tok',
    usuario: { id: 7, nombre: 'Ana', apellido: 'Gómez', rol: sesion.rol },
    autenticado: true,
    cargandoSesion: false,
  }),
}))

const LUNES = lunesDe(hoyAR())

function calendario() {
  return {
    mecanico: { id: 7, nombre: 'Ana', apellido: 'Gómez' },
    horarios: [
      { id: 1, dia_semana: 0, hora_desde: '13:00', hora_hasta: '17:00' },
      { id: 2, dia_semana: 0, hora_desde: '08:00', hora_hasta: '12:30' },
    ],
    turnos: [
      { id: 4, cliente_id: 3, cliente: { id: 3, nombre: 'Juan', apellido: 'Pérez' }, estado: 'confirmado', motivo: 'Service', fecha_hora: `${LUNES}T09:00:00` },
    ],
    ordenes: [],
  }
}

function montar() {
  return render(
    <MemoryRouter>
      <Horarios />
    </MemoryRouter>,
  )
}

describe('Horarios', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    sesion.rol = 'administrador'
    mecanicos.listar.mockResolvedValue([{ id: 7, nombre: 'Ana', apellido: 'Gómez' }])
    mecanicos.calendario.mockResolvedValue(calendario())
    mecanicos.eliminarHorario.mockResolvedValue(null)
    clientes.listar.mockResolvedValue([{ id: 3, nombre: 'Juan', apellido: 'Pérez' }])
  })

  it('muestra las franjas ordenadas, las horas de la semana y los turnos con el cliente', async () => {
    montar()

    expect(await screen.findByText('Horario semanal · Ana Gómez')).toBeInTheDocument()
    expect(clientes.listar).not.toHaveBeenCalled()
    expect(screen.getByText('8.5 h por semana en 2 franjas')).toBeInTheDocument()
    // El calendario resume las franjas del lunes en orden.
    expect(screen.getByText('08:00–12:30 · 13:00–17:00')).toBeInTheDocument()
    const turno = screen.getByText('Service').closest('li')
    expect(within(turno).getByText('09:00')).toBeInTheDocument()
    expect(turno).toHaveTextContent('Pérez, Juan')
    expect(mecanicos.calendario).toHaveBeenCalledWith(
      7,
      { desde: LUNES, hasta: sumarDias(LUNES, 6) },
      'tok',
    )
  })

  it('cambia de semana y vuelve a la actual', async () => {
    montar()
    await screen.findByText('Horario semanal · Ana Gómez')

    fireEvent.click(screen.getByRole('button', { name: 'Siguiente →' }))
    await waitFor(() =>
      expect(mecanicos.calendario).toHaveBeenLastCalledWith(
        7,
        { desde: sumarDias(LUNES, 7), hasta: sumarDias(LUNES, 13) },
        'tok',
      ),
    )
    fireEvent.click(screen.getByRole('button', { name: 'Esta semana' }))
    await waitFor(() =>
      expect(mecanicos.calendario).toHaveBeenLastCalledWith(
        7,
        { desde: LUNES, hasta: sumarDias(LUNES, 6) },
        'tok',
      ),
    )
  })

  it('el administrador elimina una franja con confirmación', async () => {
    montar()
    await screen.findByText('Horario semanal · Ana Gómez')

    fireEvent.click(screen.getAllByRole('button', { name: 'Eliminar franja' })[0])
    expect(
      await screen.findByText('¿Eliminar la franja del lunes de 08:00 a 12:30?'),
    ).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Eliminar' }))

    expect(await screen.findByText('Franja eliminada.')).toBeInTheDocument()
    expect(mecanicos.eliminarHorario).toHaveBeenCalledWith(7, 2, 'tok')
  })

  it('el mecánico ve su horario sin acciones de edición', async () => {
    sesion.rol = 'mecanico'
    montar()

    expect(await screen.findByRole('heading', { name: 'Mi horario' })).toBeInTheDocument()
    await screen.findByText('Horario semanal · Ana Gómez')
    expect(screen.queryByRole('button', { name: 'Agregar franja' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Eliminar franja' })).not.toBeInTheDocument()
    expect(mecanicos.listar).not.toHaveBeenCalled()
  })
})
