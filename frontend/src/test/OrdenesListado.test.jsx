import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { LIMITE_CERRADAS, cargarTablero } from '@/components/ordenes/cargaTablero'
import { ordenesService } from '@/services/ordenes'

// El listado de órdenes ya no baja todo el historial: cada pantalla pide su
// alcance (vigentes / cerradas paginadas / las de un vehículo).

const fetchMock = vi.fn()

function respuesta(datos, total) {
  return {
    ok: true,
    status: 200,
    headers: new Headers({
      'content-type': 'application/json',
      ...(total != null ? { 'x-total-count': String(total) } : {}),
    }),
    text: async () => JSON.stringify(datos),
  }
}

function orden(id, estado = 'ingresado') {
  return { id, codigo: `OT-${id}`, estado, fecha_ingreso: '2026-03-01T12:00:00' }
}

function rutas() {
  return fetchMock.mock.calls.map(([url]) => new URL(url, 'http://x').pathname + new URL(url, 'http://x').search)
}

beforeEach(() => {
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('ordenesService.listar', () => {
  it('sin filtros pide todo, como antes', async () => {
    fetchMock.mockResolvedValueOnce(respuesta([orden(1)]))
    const lista = await ordenesService.listar('tok')
    expect(rutas()).toEqual(['/api/v1/ordenes'])
    expect(lista[0].estado).toBe('Ingresado')
  })

  it('manda alcance, vehículo y paginación solo si vienen', async () => {
    fetchMock.mockResolvedValue(respuesta([]))
    await ordenesService.listar('tok', { alcance: 'vigentes' })
    await ordenesService.listar('tok', { vehiculoId: 7, limit: 1 })
    expect(rutas()).toEqual([
      '/api/v1/ordenes?alcance=vigentes',
      '/api/v1/ordenes?vehiculo_id=7&limit=1',
    ])
  })

  it('listarCerradas devuelve la página y el total del header', async () => {
    fetchMock.mockResolvedValueOnce(respuesta([orden(9, 'entregado')], 340))
    const { items, total } = await ordenesService.listarCerradas({ limit: 100 }, 'tok')
    expect(rutas()).toEqual(['/api/v1/ordenes?alcance=cerradas&limit=100'])
    expect(items[0].estado).toBe('Entregado')
    expect(total).toBe(340)
  })
})

describe('tablero de órdenes', () => {
  it('junta las vigentes con las últimas cerradas, sin repetir', async () => {
    fetchMock.mockImplementation(async (url) =>
      String(url).includes('alcance=cerradas')
        ? respuesta([orden(3, 'entregado'), orden(2, 'entregado')], 250)
        : respuesta([orden(5), orden(3, 'entregado')]),
    )

    const { lista, cerradasTotal } = await cargarTablero('tok', null)

    expect(rutas().sort()).toEqual([
      `/api/v1/ordenes?alcance=cerradas&limit=${LIMITE_CERRADAS}`,
      '/api/v1/ordenes?alcance=vigentes',
    ])
    expect(lista.map((o) => o.id)).toEqual([5, 3, 2])
    expect(cerradasTotal).toBe(250)
  })

  it('con ?vehiculo= trae todo el historial de ese auto', async () => {
    fetchMock.mockResolvedValueOnce(respuesta([orden(4), orden(1, 'entregado')]))
    const { lista } = await cargarTablero('tok', '12')
    expect(rutas()).toEqual(['/api/v1/ordenes?vehiculo_id=12'])
    expect(lista).toHaveLength(2)
  })
})
