import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useNavigate } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import OrdenDetalle from '@/pages/OrdenDetalle'
import { ApiError } from '@/lib/api'

const ordenes = vi.hoisted(() => ({
  obtener: vi.fn(),
  historial: vi.fn(),
  imagenes: vi.fn(),
  detalles: vi.fn(),
  emitirCobro: vi.fn(),
  aprobarCobro: vi.fn(),
  anularCobro: vi.fn(),
}))
vi.mock('@/services/ordenes', async (importOriginal) => ({
  ...(await importOriginal()),
  ordenesService: ordenes,
}))
vi.mock('@/services/repuestos', () => ({ repuestosService: { listar: vi.fn().mockResolvedValue([]) } }))
vi.mock('@/hooks/useTaller', () => ({ default: () => ({ taller: null }) }))
// Sin esto el panel "Próximos services" sale a la red de verdad.
vi.mock('@/services/recordatorios', () => ({
  recordatoriosService: { listar: vi.fn().mockResolvedValue({ disponible: false, contacto: null, items: [] }) },
}))
vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({
    token: 'tok',
    usuario: { id: 1, nombre: 'Ana', apellido: 'Paz', rol: 'recepcion' },
    autenticado: true,
    cargandoSesion: false,
  }),
}))

const BASE = {
  estado: 'Listo',
  vehiculo_marca: 'Fiat',
  cliente_nombre: 'García, Ana',
  fecha: '2026-11-10',
  total: 0,
  costo_estimado: 0,
  costo_final: null,
  cobro_estado: null,
  monto_propuesto: null,
  lineas_a_cotizar: 0,
  pagada: false,
}
const ORDEN_7 = { ...BASE, id: 7, codigo: 'ORD-0007', vehiculo_modelo: 'Cronos', vehiculo_patente: 'AB123CD' }
const ORDEN_8 = { ...BASE, id: 8, codigo: 'ORD-0008', vehiculo_modelo: 'Gol', vehiculo_patente: 'CD456EF' }

function IrA({ a }) {
  const navegar = useNavigate()
  return (
    <button type="button" onClick={() => navegar(a)}>
      Ir a {a}
    </button>
  )
}

function montar(url = '/ordenes/7') {
  return render(
    <MemoryRouter initialEntries={[url]}>
      <IrA a="/ordenes/8" />
      <Routes>
        <Route path="/ordenes/:id" element={<OrdenDetalle />} />
      </Routes>
    </MemoryRouter>,
  )
}

function diferido() {
  let resolver
  const promesa = new Promise((r) => {
    resolver = r
  })
  return { promesa, resolver }
}

describe('OrdenDetalle: carreras y modal de cobro', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    ordenes.historial.mockResolvedValue([])
    ordenes.imagenes.mockResolvedValue([])
    ordenes.detalles.mockResolvedValue([])
    ordenes.obtener.mockImplementation(async (id) => (String(id) === '7' ? ORDEN_7 : ORDEN_8))
  })

  it('al pasar a otra orden no muestra la anterior mientras carga', async () => {
    const carga8 = diferido()
    ordenes.obtener.mockImplementation((id) =>
      String(id) === '7' ? Promise.resolve(ORDEN_7) : carga8.promesa,
    )
    montar()
    expect(await screen.findByRole('heading', { level: 2, name: 'Cronos' })).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Ir a /ordenes/8' }))
    expect(screen.queryByRole('heading', { level: 2, name: 'Cronos' })).not.toBeInTheDocument()
    expect(screen.getByText('Cargando orden…')).toBeInTheDocument()

    await act(async () => carga8.resolver(ORDEN_8))
    expect(await screen.findByRole('heading', { level: 2, name: 'Gol' })).toBeInTheDocument()
  })

  it('el cobro abierto de una orden se cierra al pasar a otra', async () => {
    montar('/ordenes/7?accion=1')
    expect(await screen.findByRole('dialog', { name: /Cobro de la orden ORD-0007/ })).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Ir a /ordenes/8' }))
    expect(await screen.findByRole('heading', { level: 2, name: 'Gol' })).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('el modal de cobro no se cierra con Escape mientras emite', async () => {
    const emision = diferido()
    ordenes.emitirCobro.mockReturnValue(emision.promesa)
    montar('/ordenes/7?accion=1')
    const dialogo = await screen.findByRole('dialog', { name: /Cobro de la orden/ })
    fireEvent.change(within(dialogo).getByLabelText('Monto a cobrar'), { target: { value: '15000' } })
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Enviar cobro al cliente' }))
    await waitFor(() => expect(ordenes.emitirCobro).toHaveBeenCalledWith(7, 15000, 'tok'))

    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.getByRole('dialog', { name: /Cobro de la orden/ })).toBeInTheDocument()

    await act(async () => emision.resolver({}))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('el modal muestra la orden recargada, no la copia de cuando se abrió', async () => {
    ordenes.emitirCobro.mockRejectedValue(
      new ApiError('El cobro ya está emitido; anulalo para emitir otro', 409, 'cobro_emitido'),
    )
    montar('/ordenes/7?accion=1')
    const dialogo = await screen.findByRole('dialog', { name: /Cobro de la orden/ })
    // Mientras tanto, otra persona emitió el cobro: la recarga lo trae.
    ordenes.obtener.mockResolvedValue({ ...ORDEN_7, costo_final: '15000.00', cobro_estado: 'aprobado' })
    fireEvent.change(within(dialogo).getByLabelText('Monto a cobrar'), { target: { value: '12000' } })
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Enviar cobro al cliente' }))

    expect(
      await within(dialogo).findByText(/Este cobro ya está emitido y el cliente puede tener el link de pago/),
    ).toBeInTheDocument()
    expect(await within(dialogo).findByText('Enviado al cliente:')).toBeInTheDocument()
    expect(within(dialogo).queryByRole('button', { name: 'Enviar cobro al cliente' })).not.toBeInTheDocument()
    expect(within(dialogo).getByText(/Para cambiar el monto, anulá el cobro/)).toBeInTheDocument()
  })

  it('un 422 al emitir muestra un mensaje claro', async () => {
    ordenes.emitirCobro.mockRejectedValue(new ApiError('Input should be greater than 0', 422))
    montar('/ordenes/7?accion=1')
    const dialogo = await screen.findByRole('dialog', { name: /Cobro de la orden/ })
    fireEvent.change(within(dialogo).getByLabelText('Monto a cobrar'), { target: { value: '100' } })
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Enviar cobro al cliente' }))
    expect(await within(dialogo).findByText('Indicá un monto a cobrar mayor a 0.')).toBeInTheDocument()
  })
})
