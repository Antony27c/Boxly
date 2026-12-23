import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import ProximosServices from '@/components/vehiculos/ProximosServices'

const api = vi.hoisted(() => ({ listar: vi.fn(), crear: vi.fn(), eliminar: vi.fn() }))
vi.mock('@/services/recordatorios', () => ({ recordatoriosService: api }))
vi.mock('@/context/AuthContext', () => ({ useAuth: () => ({ token: 'tok' }) }))
vi.mock('@/lib/fechas', async (original) => ({ ...(await original()), hoyAR: () => '2026-08-31' }))

const ITEM = { id: 4, trabajo: 'Batería', fecha: '2027-01-10', km: 60000, avisado_en: null, canal: null }
const lista = (extra = {}) => ({ disponible: true, contacto: 'email', items: [], ...extra })

describe('Próximos services del vehículo', () => {
  beforeEach(() => {
    api.crear.mockResolvedValue({})
    api.eliminar.mockResolvedValue({})
  })
  afterEach(() => vi.clearAllMocks())

  it('no se muestra si el plan no lo incluye', async () => {
    api.listar.mockResolvedValue({ disponible: false, contacto: null, items: [] })
    const { container } = render(<ProximosServices vehiculoId={3} puedeEditar />)
    await waitFor(() => expect(api.listar).toHaveBeenCalledWith(3, 'tok'))
    expect(container).toBeEmptyDOMElement()
  })

  it('programa a 6 meses y cae en el último día si ese día no existe', async () => {
    api.listar.mockResolvedValue(lista())
    render(<ProximosServices vehiculoId={3} puedeEditar />)
    fireEvent.click(await screen.findByRole('button', { name: 'Programar service' }))
    fireEvent.change(screen.getByLabelText('Qué le toca'), { target: { value: 'Service completo' } })
    fireEvent.click(screen.getByRole('button', { name: 'Programar aviso' }))
    await waitFor(() =>
      expect(api.crear).toHaveBeenCalledWith(3, { trabajo: 'Service completo', fecha: '2027-02-28', km: null }, 'tok'),
    )
    await waitFor(() => expect(screen.queryByLabelText('Qué le toca')).not.toBeInTheDocument())
  })

  it('valida antes de mandar y muestra el error del servidor sin perder lo escrito', async () => {
    api.listar.mockResolvedValue(lista())
    api.crear.mockRejectedValue(new Error('Ese recordatorio ya está programado.'))
    render(<ProximosServices vehiculoId={3} puedeEditar />)
    fireEvent.click(await screen.findByRole('button', { name: 'Programar service' }))
    fireEvent.change(screen.getByLabelText('Cuándo'), { target: { value: 'otra' } })
    fireEvent.click(screen.getByRole('button', { name: 'Programar aviso' }))
    expect(screen.getByText('Escribí qué le toca.')).toBeInTheDocument()
    expect(screen.getByText('Elegí una fecha posterior a hoy.')).toBeInTheDocument()
    expect(api.crear).not.toHaveBeenCalled()

    fireEvent.change(screen.getByLabelText('Qué le toca'), { target: { value: 'Batería' } })
    fireEvent.change(screen.getByLabelText('Fecha'), { target: { value: '2027-01-10' } })
    fireEvent.click(screen.getByRole('button', { name: 'Programar aviso' }))
    expect(await screen.findByText('Ese recordatorio ya está programado.')).toBeInTheDocument()
    expect(screen.getByLabelText('Qué le toca')).toHaveValue('Batería')
  })

  it('lista, avisa si falta contacto y quita', async () => {
    api.listar.mockResolvedValue(lista({ contacto: null, items: [ITEM] }))
    render(<ProximosServices vehiculoId={3} puedeEditar />)
    expect(await screen.findByText('10/01/2027 o a los 60.000 km')).toBeInTheDocument()
    expect(screen.getByText(/no tiene correo ni Telegram/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Quitar Batería' }))
    await waitFor(() => expect(api.eliminar).toHaveBeenCalledWith(3, 4, 'tok'))
  })

  it('el mecánico solo mira', async () => {
    api.listar.mockResolvedValue(lista({ items: [ITEM] }))
    render(<ProximosServices vehiculoId={3} />)
    expect(await screen.findByText('Batería')).toBeInTheDocument()
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
  })
})
