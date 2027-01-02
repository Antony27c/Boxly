import { act, fireEvent, render, renderHook, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import Suscripcion from '@/pages/Suscripcion'
import { ToastProvider } from '@/context/ToastContext'
import useSuscripcion, { reiniciarSuscripcion } from '@/hooks/useSuscripcion'
import { ApiError, api } from '@/lib/api'

const servicio = vi.hoisted(() => ({
  obtener: vi.fn(),
  planes: vi.fn(),
  cambiarPlan: vi.fn(),
  pagos: vi.fn(),
  activarCobro: vi.fn(),
  cancelarCobro: vi.fn(),
}))
vi.mock('@/services/suscripcion', async (importOriginal) => ({
  ...(await importOriginal()),
  suscripcionService: servicio,
}))

const auth = vi.hoisted(() => ({
  value: {
    token: 'tok',
    usuario: { id: 5, nombre: 'Ana', apellido: 'Pérez', email: 'ana@taller.com', rol: 'administrador' },
    autenticado: true,
    cargandoSesion: false,
    logout: vi.fn(),
  },
}))
vi.mock('@/context/AuthContext', () => ({
  useAuth: () => auth.value,
  AuthProvider: ({ children }) => children,
}))

const fetchMock = vi.hoisted(() => vi.fn())
vi.stubGlobal('fetch', fetchMock)

function respuestaJson(datos, { status = 200, headers = {} } = {}) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: new Headers({ 'content-type': 'application/json', ...headers }),
    text: async () => JSON.stringify(datos),
  }
}

const PLANES = [
  {
    codigo: 'esencial',
    nombre: 'Box',
    precio_mensual: 15000,
    max_personal: 3,
    activo: true,
    funciones: ['gestion', 'whatsapp_manual'],
  },
  {
    codigo: 'pro',
    nombre: 'Box Plus',
    precio_mensual: 30000,
    max_personal: 10,
    activo: true,
    funciones: ['gestion', 'whatsapp_manual', 'whatsapp_automatico', 'arca'],
  },
  {
    codigo: 'profesional',
    nombre: 'Box Total',
    precio_mensual: 50000,
    max_personal: null,
    activo: true,
    funciones: [
      'gestion',
      'whatsapp_manual',
      'whatsapp_automatico',
      'arca',
      'recordatorios_service',
      'marca_propia',
    ],
  },
]

function suscripcionCon(estado, extra = {}) {
  return {
    plan: PLANES[0],
    vence_en: '2026-12-23',
    estado,
    dias_para_vencer: estado === 'al_dia' ? 30 : -3,
    cobro_automatico: false,
    personal_activo: 2,
    max_personal: 3,
    proximo_monto: 15000,
    ...extra,
  }
}

const PAGO = {
  id: 1,
  creado_en: '2026-11-20T10:00:00',
  monto: 15000,
  periodo_desde: '2026-11-20',
  periodo_hasta: '2026-12-19',
  medio: 'mercadopago',
  estado: 'aprobado',
  referencia: null,
  registrado_por: 'Mercado Pago',
}

function montar() {
  return render(
    <MemoryRouter>
      <ToastProvider>
        <Suscripcion />
      </ToastProvider>
    </MemoryRouter>,
  )
}

describe('Suscripcion', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    reiniciarSuscripcion()
    fetchMock.mockResolvedValue(respuestaJson({}, { headers: { 'x-total-count': '0' } }))
    servicio.planes.mockResolvedValue(PLANES)
    servicio.pagos.mockResolvedValue([])
    servicio.obtener.mockResolvedValue(suscripcionCon('al_dia'))
    servicio.cambiarPlan.mockResolvedValue(suscripcionCon('pro'))
    servicio.activarCobro.mockResolvedValue({ init_point: '#mp-init' })
    servicio.cancelarCobro.mockResolvedValue(suscripcionCon('al_dia'))
  })

  it('al día muestra el estado grande, el plan actual y los demás planes', async () => {
    montar()

    expect(await screen.findByText('Al día hasta el 23/12')).toBeInTheDocument()
    expect(screen.getByText('Al día')).toBeInTheDocument()
    expect(await screen.findByText('Box')).toBeInTheDocument()
    expect(screen.getAllByText('Plan actual')).toHaveLength(1)
    // Solo los planes que no son el actual ofrecen el cambio.
    expect(screen.getAllByRole('button', { name: 'Pasar a este plan' })).toHaveLength(2)
    expect(screen.getByText(/Personal sin límite/)).toBeInTheDocument()
  })

  it('muestra las funciones del plan actual y las de cada plan, sin etiquetas de "próximamente"', async () => {
    servicio.obtener.mockResolvedValue(
      suscripcionCon('al_dia', { funciones_efectivas: ['gestion', 'whatsapp_manual', 'arca'] }),
    )
    montar()

    const incluye = (await screen.findByText('Incluye tu plan')).parentElement
    // El adicional ARCA entra por funciones_efectivas, aunque el plan no lo traiga.
    expect(within(incluye).getByText('Facturación electrónica ARCA')).toBeInTheDocument()
    expect(incluye).not.toHaveTextContent(/próximamente/i)

    const tarjeta = (await screen.findByRole('heading', { level: 3, name: 'Box Total' })).closest(
      'div.flex-col',
    )
    expect(within(tarjeta).getByText('Personalización de marca')).toBeInTheDocument()
    expect(within(tarjeta).getByText('Gestión del taller')).toBeInTheDocument()
    expect(tarjeta).not.toHaveTextContent(/próximamente/i)
  })

  it('en gracia muestra la frase con el límite para pagar sin cortes', async () => {
    servicio.obtener.mockResolvedValue(
      suscripcionCon('gracia', { vence_en: '2026-11-20', dias_para_vencer: -3 }),
    )
    montar()

    expect(
      await screen.findByText(/Venció hace 3 días: tenés hasta el \d{2}\/\d{2} para pagar sin cortes/),
    ).toBeInTheDocument()
    expect(screen.getByText('En gracia')).toBeInTheDocument()
  })

  it('en gracia usa el fin_gracia del backend cuando viene', async () => {
    servicio.obtener.mockResolvedValue(
      suscripcionCon('gracia', {
        vence_en: '2026-11-20',
        dias_para_vencer: -3,
        fin_gracia: '2026-11-30',
      }),
    )
    montar()

    expect(
      await screen.findByText('Venció hace 3 días: tenés hasta el 30/11 para pagar sin cortes'),
    ).toBeInTheDocument()
  })

  it('una demo vigente dice que es demo, de qué plan y hasta cuándo, y qué pasa al vencer', async () => {
    servicio.obtener.mockResolvedValue(
      suscripcionCon('al_dia', {
        plan: PLANES[1],
        tipo_acceso: 'demo',
        vence_en: '2026-12-07',
        fin_acceso: '2026-12-10',
      }),
    )
    montar()

    expect(await screen.findByText('Demo de Box Plus hasta el 07/12')).toBeInTheDocument()
    expect(screen.getByText('Demo')).toBeInTheDocument()
    expect(screen.queryByText(/Al día hasta/)).not.toBeInTheDocument()
    const aviso = screen.getByRole('alert')
    expect(aviso).toHaveTextContent('La demo termina el 07/12')
    expect(aviso).toHaveTextContent('3 días de solo lectura, hasta el 10/12, para elegir un plan')
    expect(aviso).toHaveTextContent('la cuenta se suspende')
  })

  it('Box Plus lleva la etiqueta "Recomendado"', async () => {
    montar()
    const titulo = await screen.findByRole('heading', { name: 'Box Plus', level: 3 })
    const tarjeta = titulo.closest('div.flex-col')
    expect(within(tarjeta).getByText('Recomendado')).toBeInTheDocument()
    expect(screen.getAllByText('Recomendado')).toHaveLength(1)
  })

  it('bajar de Box Plus a Box lista lo que se pierde, según las funciones del taller', async () => {
    servicio.obtener.mockResolvedValue(
      suscripcionCon('al_dia', {
        plan: PLANES[1],
        personal_activo: 2,
        max_personal: 10,
        funciones_efectivas: ['gestion', 'whatsapp_manual', 'whatsapp_automatico', 'telegram_automatico', 'arca'],
      }),
    )
    montar()

    fireEvent.click((await screen.findAllByRole('button', { name: 'Pasar a este plan' }))[0]) // Box
    const dialogo = await screen.findByRole('dialog')
    expect(within(dialogo).getByText('Con Box dejás de tener:')).toBeInTheDocument()
    const perdidas = within(dialogo).getAllByRole('listitem').map((li) => li.textContent)
    expect(perdidas).toHaveLength(3)
    expect(perdidas.join(' ')).toMatch(/WhatsApp/)
    expect(perdidas.join(' ')).toMatch(/Telegram/)
    expect(perdidas.join(' ')).toMatch(/ARCA/)
    expect(within(dialogo).getByRole('button', { name: 'Cambiar plan' })).toBeEnabled()
  })

  it('un adicional vigente no figura como pérdida', async () => {
    servicio.obtener.mockResolvedValue(
      suscripcionCon('al_dia', {
        plan: PLANES[1],
        max_personal: 10,
        funciones_efectivas: ['gestion', 'whatsapp_manual', 'whatsapp_automatico', 'arca'],
        adicionales: [{ codigo: 'arca', desde: null, hasta: null }],
      }),
    )
    montar()

    fireEvent.click((await screen.findAllByRole('button', { name: 'Pasar a este plan' }))[0]) // Box
    const dialogo = await screen.findByRole('dialog')
    const perdidas = within(dialogo).getAllByRole('listitem').map((li) => li.textContent)
    expect(perdidas).toHaveLength(1)
    expect(perdidas[0]).not.toMatch(/ARCA/)
  })

  it('subir de plan no muestra pérdidas', async () => {
    montar()
    fireEvent.click((await screen.findAllByRole('button', { name: 'Pasar a este plan' }))[0]) // Box Plus
    const dialogo = await screen.findByRole('dialog')
    expect(within(dialogo).queryByText(/dejás de tener/)).not.toBeInTheDocument()
  })

  describe('con la demo', () => {
    const DEMO = (extra) =>
      suscripcionCon('solo_lectura', {
        plan: PLANES[1],
        tipo_acceso: 'demo',
        vence_en: '2026-11-20',
        personal_activo: 2,
        max_personal: 10,
        funciones_efectivas: PLANES[1].funciones,
        ...extra,
      })

    it('Box Plus queda destacado con "Seguí con Box Plus" y Box como opción secundaria', async () => {
      servicio.obtener.mockResolvedValue(DEMO())
      montar()

      const seguir = await screen.findByRole('button', { name: 'Seguí con Box Plus' })
      const tarjetaPro = seguir.closest('[aria-current="true"]')
      expect(tarjetaPro).toBeInTheDocument()
      expect(within(tarjetaPro).getByText('Recomendado')).toBeInTheDocument()
      expect(within(tarjetaPro).getByText('Mantené todo lo que usaste estos 14 días')).toBeInTheDocument()
      expect(screen.getByRole('button', { name: 'Elegir Box' })).toBeInTheDocument()
      expect(screen.queryByText('Plan actual')).not.toBeInTheDocument()
      expect(screen.queryByRole('button', { name: 'Pasar a este plan' })).not.toBeInTheDocument()
    })

    it('"Seguí con Box Plus" activa el cobro sin cambiar el plan', async () => {
      servicio.obtener.mockResolvedValue(DEMO())
      montar()

      fireEvent.click(await screen.findByRole('button', { name: 'Seguí con Box Plus' }))
      fireEvent.click(await screen.findByRole('button', { name: 'Seguir con Box Plus' }))
      await waitFor(() => expect(servicio.activarCobro).toHaveBeenCalledWith('tok', 'ana@taller.com'))
      expect(servicio.cambiarPlan).not.toHaveBeenCalled()
      await waitFor(() => expect(window.location.hash).toBe('#mp-init'))
    })

    it('elegir Box muestra lo que deja de tener y, al confirmar, cambia el plan y activa el cobro', async () => {
      servicio.obtener.mockResolvedValue(DEMO())
      montar()

      fireEvent.click(await screen.findByRole('button', { name: 'Elegir Box' }))
      const dialogo = await screen.findByRole('dialog')
      expect(within(dialogo).getByText('Con Box dejás de tener:')).toBeInTheDocument()
      expect(within(dialogo).getAllByRole('listitem')).toHaveLength(2) // WhatsApp automático y ARCA
      fireEvent.click(within(dialogo).getByRole('button', { name: 'Seguir con Box' }))

      await waitFor(() => expect(servicio.cambiarPlan).toHaveBeenCalledWith('esencial', 'tok'))
      await waitFor(() => expect(servicio.activarCobro).toHaveBeenCalled())
    })

    it('si Mercado Pago rechaza el correo, se corrige ahí mismo y se reintenta', async () => {
      servicio.obtener.mockResolvedValue(DEMO())
      servicio.activarCobro.mockRejectedValueOnce(Object.assign(new Error('Ese correo no es válido.'), { status: 400 }))
      montar()

      fireEvent.click(await screen.findByRole('button', { name: 'Seguí con Box Plus' }))
      const dialogo = await screen.findByRole('dialog')
      fireEvent.click(within(dialogo).getByRole('button', { name: 'Seguir con Box Plus' }))
      expect(await within(dialogo).findByText('Ese correo no es válido.')).toBeInTheDocument()
      fireEvent.change(within(dialogo).getByLabelText('Correo de tu cuenta de Mercado Pago'), {
        target: { value: 'pago@mp.com' },
      })
      fireEvent.click(within(dialogo).getByRole('button', { name: 'Seguir con Box Plus' }))
      await waitFor(() => expect(servicio.activarCobro).toHaveBeenLastCalledWith('tok', 'pago@mp.com'))
    })

    it('con un plan elegido y sin autorizar en Mercado Pago no anuncia ningún cobro', async () => {
      servicio.obtener.mockResolvedValue({ ...DEMO(), plan_proximo: PLANES[0], proximo_monto: 619000 })
      montar()

      expect(await screen.findByText(/^Elegiste .+: falta autorizar el pago$/)).toBeInTheDocument()
      expect(screen.getByText('Ninguno programado')).toBeInTheDocument()
      expect(await screen.findByText('Falta autorizar el pago')).toBeInTheDocument()
      expect(screen.queryByText(/Desde tu próximo pago/)).not.toBeInTheDocument()
      fireEvent.click(screen.getByRole('button', { name: 'Seguí con Box Plus' }))
      expect(await screen.findByText(/si no lo autorizás, no se cobra nada/)).toBeInTheDocument()
    })

    it('si el débito automático no está habilitado lo explica', async () => {
      servicio.obtener.mockResolvedValue(DEMO())
      servicio.activarCobro.mockRejectedValue(Object.assign(new Error('x'), { status: 503 }))
      montar()

      fireEvent.click(await screen.findByRole('button', { name: 'Seguí con Box Plus' }))
      fireEvent.click(await screen.findByRole('button', { name: 'Seguir con Box Plus' }))
      expect(
        (await screen.findAllByText('El débito automático todavía no está habilitado. Escribinos y te ayudamos.')).length,
      ).toBeGreaterThan(0)
    })
  })

  it('un piloto vigente dice "Piloto hasta …" y no muestra el aviso de la demo', async () => {
    servicio.obtener.mockResolvedValue(
      suscripcionCon('al_dia', { tipo_acceso: 'piloto', vence_en: '2027-01-31' }),
    )
    montar()

    expect(await screen.findByText('Piloto hasta el 31/01')).toBeInTheDocument()
    expect(screen.getByText('Piloto')).toBeInTheDocument()
    expect(screen.queryByText(/La demo termina/)).not.toBeInTheDocument()
  })

  it('con el personal por encima del cupo lo marca en alerta', async () => {
    servicio.obtener.mockResolvedValue(
      suscripcionCon('al_dia', { personal_activo: 4, max_personal: 3 }),
    )
    montar()

    expect(await screen.findByText('4 de 3 del personal en uso')).toHaveClass('text-danger')
    expect(screen.getByRole('alert')).toHaveTextContent(
      'El personal activo supera el cupo de tu plan por 1',
    )
  })

  it('con el personal dentro del cupo no muestra aviso', async () => {
    servicio.obtener.mockResolvedValue(
      suscripcionCon('al_dia', { personal_activo: 3, max_personal: 3 }),
    )
    montar()

    expect(await screen.findByText('3 de 3 del personal en uso')).not.toHaveClass('text-danger')
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('suspendida muestra el chip corto y la frase del estado', async () => {
    servicio.obtener.mockResolvedValue(suscripcionCon('suspendida', { dias_para_vencer: -35 }))
    montar()

    expect(await screen.findByText('Suscripción suspendida: venció hace 35 días')).toBeInTheDocument()
    expect(screen.getByText('Suspendida')).toBeInTheDocument()
  })

  it('cambiar de plan pide confirmación y explica que rige desde el próximo pago', async () => {
    montar()

    const botones = await screen.findAllByRole('button', { name: 'Pasar a este plan' })
    fireEvent.click(botones[0]) // Box Plus

    const dialogo = await screen.findByRole('dialog')
    expect(within(dialogo).getByText(/Rige desde tu próximo pago/)).toBeInTheDocument()

    fireEvent.click(within(dialogo).getByRole('button', { name: 'Cambiar plan' }))
    await waitFor(() => expect(servicio.cambiarPlan).toHaveBeenCalledWith('pro', 'tok'))
    await waitFor(() => expect(servicio.obtener).toHaveBeenCalledTimes(2))
  })

  it('el 409 del cambio de plan se muestra dentro de la confirmación', async () => {
    servicio.cambiarPlan.mockRejectedValue(
      new ApiError('Tu personal activo supera el límite de ese plan', 409, 'plan_personal_excedido'),
    )
    montar()

    const botones = await screen.findAllByRole('button', { name: 'Pasar a este plan' })
    fireEvent.click(botones[1]) // Box Total
    const dialogo = await screen.findByRole('dialog')
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Cambiar plan' }))

    expect(await within(dialogo).findByText('Tu personal activo supera el límite de ese plan')).toBeInTheDocument()
  })

  it('el 409 por personal (alguien se sumó mientras tanto) explica cuántos son y qué hacer', async () => {
    servicio.obtener.mockResolvedValue(
      suscripcionCon('al_dia', { plan: PLANES[2], personal_activo: 9, max_personal: null }),
    )
    servicio.cambiarPlan.mockRejectedValue(new ApiError('Otro texto cualquiera', 409, 'plan_personal_excedido'))
    montar()

    const botones = await screen.findAllByRole('button', { name: 'Pasar a este plan' })
    fireEvent.click(botones[1]) // Box Plus
    const dialogo = await screen.findByRole('dialog')
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Cambiar plan' }))

    expect(
      await within(dialogo).findByText(
        /Tenés 9 personas activas en el personal y el plan Box Plus permite hasta 10\. Desactivá/,
      ),
    ).toBeInTheDocument()
  })

  it('bajar a un plan donde no entra el personal se explica antes y no deja confirmar', async () => {
    servicio.obtener.mockResolvedValue(
      suscripcionCon('al_dia', { plan: PLANES[1], personal_activo: 4, max_personal: 10 }),
    )
    montar()

    const botones = await screen.findAllByRole('button', { name: 'Pasar a este plan' })
    fireEvent.click(botones[0]) // Box
    const dialogo = await screen.findByRole('dialog')
    expect(within(dialogo).getByText(/tenés 4 personas activas y Box permite hasta 3/)).toBeInTheDocument()
    expect(within(dialogo).getByRole('button', { name: 'Cambiar plan' })).toBeDisabled()
    expect(servicio.cambiarPlan).not.toHaveBeenCalled()
  })

  it('activar cobro automático redirige al init_point de Mercado Pago', async () => {
    montar()

    fireEvent.click(await screen.findByRole('button', { name: 'Activar cobro automático' }))

    await waitFor(() => expect(servicio.activarCobro).toHaveBeenCalledWith('tok', 'ana@taller.com'))
    // jsdom no navega a URLs reales: con un fragmento se observa el assign.
    await waitFor(() => expect(window.location.hash).toBe('#mp-init'))
  })

  it('un 503 del cobro automático se explica en vez de fallar', async () => {
    servicio.activarCobro.mockRejectedValue(
      Object.assign(new Error('El cobro automático todavía no está configurado'), { status: 503 }),
    )
    montar()

    fireEvent.click(await screen.findByRole('button', { name: 'Activar cobro automático' }))

    expect(
      await screen.findByText(
        'El débito automático todavía no está habilitado. Escribinos y te ayudamos.',
      ),
    ).toBeInTheDocument()
    expect(screen.queryByText(/transferencia/i)).not.toBeInTheDocument()
  })

  it('con cobro automático activo permite cancelarlo con confirmación', async () => {
    servicio.obtener.mockResolvedValue(suscripcionCon('al_dia', { cobro_automatico: true }))
    montar()

    expect(await screen.findByText(/Mercado Pago debita el plan cada mes/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Cancelar cobro automático' }))

    const dialogo = await screen.findByRole('dialog')
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Sí, cancelar' }))
    await waitFor(() => expect(servicio.cancelarCobro).toHaveBeenCalledWith('tok'))
  })

  it('muestra el historial de pagos', async () => {
    servicio.pagos.mockResolvedValue([PAGO])
    montar()

    const tabla = await screen.findByRole('table')
    // "Mercado Pago" sale en la columna del medio y en "registrado por".
    expect(within(tabla).getAllByText('Mercado Pago').length).toBeGreaterThan(0)
    expect(within(tabla).getByText('Aprobado')).toBeInTheDocument()
    expect(within(tabla).getByText(/20\/11 → 19\/12/)).toBeInTheDocument()
    // creado_en llega en UTC sin zona: se muestra en hora de Argentina (10:00 UTC → 07:00).
    expect(within(tabla).getByText('20/11/2026, 07:00')).toBeInTheDocument()
  })

  it('un pago manual sin nombre lo registró Boxly y un cobro sin nombre es automático', async () => {
    servicio.pagos.mockResolvedValue([
      { ...PAGO, id: 2, medio: 'manual', registrado_por: null },
      { ...PAGO, id: 3, estado: 'rechazado', registrado_por: null },
    ])
    montar()

    const tabla = await screen.findByRole('table')
    expect(within(tabla).getByText('Boxly')).toBeInTheDocument()
    expect(within(tabla).getByText('Automático')).toBeInTheDocument()
    expect(within(tabla).getByText('Rechazado')).toBeInTheDocument()
  })

  it('un 409 sin el código de plan muestra el mensaje del servidor tal cual', async () => {
    servicio.obtener.mockResolvedValue(
      suscripcionCon('al_dia', { plan: PLANES[1], personal_activo: 3, max_personal: 10 }),
    )
    servicio.cambiarPlan.mockRejectedValue(new ApiError('El plan cambió mientras tanto', 409))
    montar()

    const botones = await screen.findAllByRole('button', { name: 'Pasar a este plan' })
    fireEvent.click(botones[0]) // Box
    const dialogo = await screen.findByRole('dialog')
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Cambiar plan' }))

    expect(await within(dialogo).findByText('El plan cambió mientras tanto')).toBeInTheDocument()
    expect(within(dialogo).queryByText(/Tenés 3 personas activas/)).not.toBeInTheDocument()
  })

  it('con la suscripción suspendida el 403 del GET la marca suspendida, sin recargar en bucle', async () => {
    servicio.obtener.mockRejectedValue(new ApiError('Cualquier texto', 403, 'suscripcion_suspendida'))
    const { result } = renderHook(() => useSuscripcion())

    await waitFor(() => expect(result.current.suscripcion).toEqual({ estado: 'suspendida' }))
    expect(result.current.error).toBeNull()
    expect(servicio.obtener).toHaveBeenCalledTimes(1)

    // Otro 403 de suspensión (o el del propio GET) no vuelve a pedir la suscripción.
    fetchMock.mockResolvedValue(
      respuestaJson(
        { detail: 'La suscripción del taller está vencida', codigo: 'suscripcion_suspendida' },
        { status: 403 },
      ),
    )
    await act(async () => {
      await api.get('/api/v1/ordenes', 'tok').catch(() => {})
      await api.get('/api/v1/suscripcion', 'tok').catch(() => {})
    })
    expect(servicio.obtener).toHaveBeenCalledTimes(1)
  })

  it('un 403 de suscripción recarga el estado', async () => {
    montar()
    await screen.findByText('Al día hasta el 23/12')
    expect(servicio.obtener).toHaveBeenCalledTimes(1)

    fetchMock.mockResolvedValueOnce(
      respuestaJson(
        { detail: 'El taller está en solo lectura por falta de pago de la suscripción', codigo: 'suscripcion_solo_lectura' },
        { status: 403 },
      ),
    )
    await act(async () => {
      await api.get('/api/v1/ordenes', 'tok').catch(() => {})
    })

    await waitFor(() => expect(servicio.obtener).toHaveBeenCalledTimes(2))
  })

  it('un 403 con código suscripcion_suspendida recarga aunque el texto sea otro', async () => {
    montar()
    await screen.findByText('Al día hasta el 23/12')
    expect(servicio.obtener).toHaveBeenCalledTimes(1)

    fetchMock.mockResolvedValueOnce(
      respuestaJson({ detail: 'Texto nuevo que nadie previó', codigo: 'suscripcion_suspendida' }, { status: 403 }),
    )
    await act(async () => {
      await api.post('/api/v1/ordenes', {}, 'tok').catch(() => {})
    })

    await waitFor(() => expect(servicio.obtener).toHaveBeenCalledTimes(2))
  })

  it('un 403 sin código (permiso común) no recarga aunque el texto hable de la suscripción', async () => {
    montar()
    await screen.findByText('Al día hasta el 23/12')

    fetchMock.mockResolvedValueOnce(
      respuestaJson({ detail: 'La suscripción del taller está vencida' }, { status: 403 }),
    )
    await act(async () => {
      await api.get('/api/v1/ordenes', 'tok').catch(() => {})
    })

    expect(servicio.obtener).toHaveBeenCalledTimes(1)
  })
})
