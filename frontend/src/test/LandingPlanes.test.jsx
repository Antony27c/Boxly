import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import Planes from '@/components/landing/Planes'
import Privacidad from '@/pages/Privacidad'

const servicio = vi.hoisted(() => ({ obtenerPlanesPublicos: vi.fn() }))

vi.mock('@/services/publico', () => ({
  obtenerPlanesPublicos: servicio.obtenerPlanesPublicos,
}))

const PLANES = [
  {
    codigo: 'esencial',
    nombre: 'Box',
    precio_mensual: '35000.00',
    max_personal: 3,
    funciones: ['gestion', 'whatsapp_manual'],
  },
  {
    codigo: 'pro',
    nombre: 'Box Plus',
    precio_mensual: '79000.00',
    max_personal: 10,
    // Cupo de ejemplo para el test: los reales los define el dueño (docs/Oferta.md).
    cupo_facturas_arca: 30,
    funciones: ['gestion', 'whatsapp_manual', 'whatsapp_automatico', 'telegram_automatico', 'arca'],
  },
  {
    codigo: 'profesional',
    nombre: 'Box Total',
    precio_mensual: '169000.00',
    max_personal: null,
    cupo_facturas_arca: null,
    funciones: [
      'gestion',
      'whatsapp_manual',
      'whatsapp_automatico',
      'telegram_automatico',
      'arca',
      'recordatorios_service',
      'marca_propia',
    ],
  },
]

function tarjeta(nombre) {
  return screen.getByRole('heading', { name: nombre }).closest('li')
}

// Ítem de la lista de una tarjeta que contiene el texto.
function item(contenedor, texto) {
  const items = within(contenedor)
    .getAllByRole('listitem')
    .filter((li) => li.textContent.includes(texto))
  expect(items).toHaveLength(1)
  return items[0]
}

// Celda de la tabla comparativa: fila por el nombre de la función, columna por el plan.
function celda(funcion, plan) {
  const tabla = screen.getByRole('table', { name: 'Compará función por función' })
  const columna = within(tabla).getAllByRole('columnheader').findIndex((th) => th.textContent === plan)
  const fila = within(tabla).getByRole('rowheader', { name: funcion }).closest('tr')
  return within(fila).getAllByRole('cell')[columna - 1]
}

function funcionesTabla() {
  return screen.getAllByRole('rowheader').map((th) => th.textContent)
}

async function montar(planes = PLANES) {
  servicio.obtenerPlanesPublicos.mockResolvedValue(planes)
  render(<Planes />, { wrapper: MemoryRouter })
  await screen.findAllByText(/35\.000/)
}

describe('Planes de la landing', () => {
  beforeEach(() => {
    servicio.obtenerPlanesPublicos.mockReset()
  })

  it('muestra cada plan con el precio en pesos, el precio por día y el límite de personal', async () => {
    await montar()

    expect(within(tarjeta('Box Plus')).getByText(/\$\s?79\.000/)).toBeInTheDocument()
    expect(within(tarjeta('Box Total')).getByText(/169\.000/)).toBeInTheDocument()
    // Precio por día: mensual / 30, redondeado a la centena.
    expect(within(tarjeta('Box')).getByText('≈ $ 1.200 por día')).toBeInTheDocument()
    expect(within(tarjeta('Box Plus')).getByText('≈ $ 2.600 por día')).toBeInTheDocument()
    expect(within(tarjeta('Box Total')).getByText('≈ $ 5.600 por día')).toBeInTheDocument()
    item(tarjeta('Box'), 'Hasta 3 personas del equipo')
    item(tarjeta('Box Plus'), 'Hasta 10 personas del equipo')
    item(tarjeta('Box Total'), 'Equipo sin límite')
    expect(screen.queryByText('Consultanos')).not.toBeInTheDocument()
    expect(screen.getByText(/débito automático de Mercado Pago/)).toBeInTheDocument()
    expect(screen.getByText('Precios de referencia, sujetos a cambios.')).toBeInTheDocument()
  })

  it('Box Plus va destacado con su subtítulo, sin cifras inventadas', async () => {
    await montar()

    const pro = tarjeta('Box Plus')
    expect(within(pro).getByText('Recomendado')).toBeInTheDocument()
    expect(pro).toHaveClass('landing-plan--destacado')
    expect(
      within(pro).getByText('Ideal para talleres que facturan y quieren avisar solos a sus clientes'),
    ).toBeInTheDocument()
    expect(within(pro).getByRole('link', { name: 'Quiero el plan Box Plus' })).not.toHaveClass(
      'landing-boton--secundario',
    )
    expect(within(tarjeta('Box')).queryByText('Recomendado')).not.toBeInTheDocument()
    expect(document.getElementById('planes')).not.toHaveTextContent(/más elegido|% de los talleres/i)
  })

  it('cada tarjeta cuenta lo que suma sobre el plan anterior', async () => {
    await montar()

    const esencial = tarjeta('Box')
    item(esencial, 'Clientes, vehículos y turnos')
    item(esencial, 'Mensajes de WhatsApp armados (envío manual)')
    expect(esencial).not.toHaveTextContent(/ARCA|y además|pack|adicional|aparte/i)

    const pro = tarjeta('Box Plus')
    expect(within(pro).getByText('Todo lo de Box, y además:')).toBeInTheDocument()
    item(pro, 'Avisos automáticos por WhatsApp y Telegram')
    item(pro, 'Facturación electrónica ARCA, hasta 30 facturas por mes')
    expect(pro).not.toHaveTextContent('Clientes, vehículos y turnos')

    const profesional = tarjeta('Box Total')
    expect(within(profesional).getByText('Todo lo de Box Plus, y además:')).toBeInTheDocument()
    // Sin cupo en la API: sin número.
    expect(item(profesional, 'Más facturas ARCA por mes')).not.toHaveTextContent(/\d/)
    item(profesional, 'Recordatorios automáticos de service')
    item(profesional, 'Personalización de marca')
  })

  it('si un plan no contiene al anterior no dice "Todo lo de…"', async () => {
    await montar(PLANES.map((plan) => (plan.codigo === 'pro' ? { ...plan, funciones: ['gestion', 'arca'] } : plan)))
    expect(tarjeta('Box Plus')).not.toHaveTextContent('Todo lo de')
    item(tarjeta('Box Plus'), 'Gestión del taller')
  })

  it('la tabla compara todas las funciones, de lo diario a lo avanzado', async () => {
    await montar()

    const posicion = (texto) => funcionesTabla().findIndex((t) => t.includes(texto))
    expect(posicion('Personas del equipo')).toBe(0)
    expect(posicion('Clientes, vehículos y turnos')).toBeLessThan(posicion('WhatsApp armados'))
    expect(posicion('WhatsApp armados')).toBeLessThan(posicion('Avisos automáticos'))
    expect(posicion('Avisos automáticos')).toBeLessThan(posicion('ARCA'))
    expect(posicion('ARCA')).toBeLessThan(posicion('Recordatorios'))
    expect(posicion('Recordatorios')).toBeLessThan(posicion('Personalización de marca'))

    expect(celda(/Personas del equipo/, 'Box')).toHaveTextContent('Hasta 3')
    expect(celda(/Personas del equipo/, 'Box Total')).toHaveTextContent('Sin límite')
    expect(celda(/Clientes, vehículos/, 'Box')).toHaveTextContent('Incluido')
    for (const funcion of [/Avisos automáticos/, /ARCA/, /Recordatorios/, /Personalización/]) {
      expect(celda(funcion, 'Box')).toHaveTextContent('No incluido')
      expect(celda(funcion, 'Box Total')).not.toHaveTextContent('No incluido')
    }
    expect(celda(/Recordatorios/, 'Box Plus')).toHaveTextContent('No incluido')
  })

  it('la tabla muestra los cupos informados de ARCA y avisa cuando falta alguno', async () => {
    await montar()
    expect(celda(/ARCA/, 'Box Plus')).toHaveTextContent('Hasta 30 por mes')
    expect(celda(/ARCA/, 'Box Total')).toHaveTextContent(/^Incluido$/)
    expect(screen.getByText(/Consultanos el cupo mensual antes de contratar/)).toBeInTheDocument()
    expect(screen.getByText(/Los clientes que usan el portal no cuentan como personal/)).toBeInTheDocument()
  })

  it('con todos los cupos informados no pide consultar', async () => {
    await montar(PLANES.map((plan) => (plan.codigo === 'profesional' ? { ...plan, cupo_facturas_arca: 1500 } : plan)))
    item(tarjeta('Box Total'), 'Más facturas ARCA por mes: hasta 1.500 facturas por mes')
    expect(celda(/ARCA/, 'Box Total')).toHaveTextContent('Hasta 1.500 por mes')
    expect(screen.queryByText(/Consultanos el cupo/)).not.toBeInTheDocument()
  })

  it('si la API todavía no manda funciones ni cupos usa las de la oferta, sin números', async () => {
    await montar(
      PLANES.map((plan) => ({ ...plan, funciones: undefined, cupo_facturas_arca: undefined })),
    )
    item(tarjeta('Box Plus'), 'Avisos automáticos por WhatsApp y Telegram')
    expect(item(tarjeta('Box Plus'), 'Facturación electrónica ARCA')).not.toHaveTextContent(/facturas por mes/)
    expect(celda(/ARCA/, 'Box')).toHaveTextContent('No incluido')
  })

  it('el selector recomienda el primer plan que alcanza y lo destaca', async () => {
    await montar()
    const selector = within(screen.getByRole('group', { name: 'Elegí tu plan' }))
    const personas = selector.getByRole('slider', { name: /Cuántos trabajan/ })
    expect(personas).toHaveAttribute('aria-valuetext', '4 personas')
    expect(selector.getByRole('status')).toHaveTextContent(/Te conviene Box Plus, \$\s?79\.000 por mes/)

    fireEvent.change(personas, { target: { value: '2' } })
    expect(selector.getByRole('status')).toHaveTextContent('Te conviene Box')
    expect(within(tarjeta('Box')).getByText('Para tu taller')).toBeInTheDocument()
    expect(screen.queryByText('Recomendado')).not.toBeInTheDocument()

    fireEvent.click(selector.getByRole('checkbox', { name: 'Facturar con ARCA' }))
    expect(selector.getByRole('status')).toHaveTextContent('Te conviene Box Plus')
    fireEvent.click(selector.getByRole('checkbox', { name: 'Usar mi marca' }))
    expect(tarjeta('Box Total')).toHaveClass('landing-plan--destacado')

    fireEvent.click(selector.getByRole('checkbox', { name: 'Usar mi marca' }))
    fireEvent.change(personas, { target: { value: '15' } })
    expect(personas).toHaveAttribute('aria-valuetext', '15 o más personas')
    expect(selector.getByRole('status')).toHaveTextContent('Te conviene Box Total')
  })

  it('si ningún plan alcanza lo dice y no destaca ninguno', async () => {
    await montar(PLANES.slice(0, 2).map((plan) => (plan.codigo === 'pro' ? { ...plan, max_personal: 3, funciones: ['gestion', 'arca'] } : { ...plan, max_personal: 10, funciones: ['gestion'] })))
    const selector = within(screen.getByRole('group', { name: 'Elegí tu plan' }))
    fireEvent.click(selector.getByRole('checkbox', { name: 'Facturar con ARCA' }))
    expect(selector.getByRole('status')).toHaveTextContent('Ningún plan cubre todo eso')
    expect(document.querySelector('.landing-plan--destacado')).toBeNull()
  })

  it('si ningún plan trae descuento anual no hay selector ni precios anuales', async () => {
    await montar()

    expect(screen.queryByRole('group', { name: 'Período de pago' })).not.toBeInTheDocument()
    expect(document.getElementById('planes')).not.toHaveTextContent(/por año|pago anual|Ahorrás/)
  })

  it('con descuento anual muestra el selector y, en Anual, el precio del año y el ahorro', async () => {
    await montar(
      PLANES.map((plan) =>
        plan.codigo === 'esencial' ? plan : { ...plan, descuento_anual_pct: 15 },
      ),
    )

    const grupo = screen.getByRole('group', { name: 'Período de pago' })
    const mensual = within(grupo).getByRole('button', { name: 'Mensual' })
    const anual = within(grupo).getByRole('button', { name: 'Anual' })
    expect(mensual).toHaveAttribute('aria-pressed', 'true')
    expect(within(tarjeta('Box Plus')).getByText('≈ $ 2.600 por día')).toBeInTheDocument()

    fireEvent.click(anual)
    expect(anual).toHaveAttribute('aria-pressed', 'true')
    // 79.000 × 12 = 948.000; con 15 % = 805.800; ahorro 142.200.
    const pro = tarjeta('Box Plus')
    expect(within(pro).getByText(/805\.800/)).toBeInTheDocument()
    expect(within(pro).getByText(/por año \(pago anual\)/)).toBeInTheDocument()
    expect(within(pro).getByText(/Ahorrás \$\s?142\.200 \(15% de descuento\)/)).toBeInTheDocument()
    // Box no trae descuento: sigue mensual, sin inventar un precio anual.
    const esencial = tarjeta('Box')
    expect(within(esencial).getByText(/35\.000/)).toBeInTheDocument()
    expect(within(esencial).getByText('Este plan se paga mes a mes.')).toBeInTheDocument()
    expect(esencial).not.toHaveTextContent(/Ahorrás/)

    fireEvent.click(mensual)
    expect(within(tarjeta('Box Plus')).queryByText(/805\.800/)).not.toBeInTheDocument()
  })

  it('si falla la API muestra los planes sin precio y "Consultanos"', async () => {
    servicio.obtenerPlanesPublicos.mockRejectedValue(new Error('sin conexión'))
    render(<Planes />, { wrapper: MemoryRouter })

    expect(await screen.findAllByText('Consultanos')).toHaveLength(3)
    expect(screen.queryByText(/\$/)).not.toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Box' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Box Plus' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Box Total' })).toBeInTheDocument()
    expect(screen.queryByText(/por día/)).not.toBeInTheDocument()
  })

  it('el detalle tiene H1 y los enlaces de contratación vuelven a Inicio con el plan elegido', async () => {
    await montar()
    expect(screen.getByRole('heading', { level: 1, name: 'Un plan para cada etapa de tu taller' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Quiero el plan Box Plus' })).toHaveAttribute('href', '/boxly#contacto?plan=pro')
    expect(screen.getByRole('link', { name: 'Quiero el plan Box Total' })).toHaveAttribute('href', '/boxly#contacto?plan=profesional')
    expect(document.querySelector('.landing-manometro')).not.toBeNull()
  })

  it('Inicio muestra todas las tarjetas compactas y el enlace al detalle sin repetir el manómetro', async () => {
    servicio.obtenerPlanesPublicos.mockResolvedValue(PLANES)
    render(<Planes resumen />, { wrapper: MemoryRouter })
    await screen.findByText(/35\.000/)
    expect(screen.queryByRole('heading', { level: 1 })).not.toBeInTheDocument()
    for (const plan of PLANES) {
      const card = tarjeta(plan.nombre)
      expect(card).toBeVisible()
      expect(card).toHaveClass('landing-plan--resumen')
      expect(card).not.toHaveClass('landing-revelar')
    }
    expect(within(tarjeta('Box Plus')).getByText('Facturación electrónica ARCA, hasta 30 facturas por mes')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ver todos los detalles de los planes' })).toHaveAttribute('href', '/boxly/planes')
    expect(document.querySelector('.landing-manometro')).toBeNull()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    expect(screen.queryByText('Órdenes con fotos e historial de órdenes del vehículo')).not.toBeInTheDocument()
  })

  it('el resumen conserva el contacto local y precarga el plan elegido', async () => {
    servicio.obtenerPlanesPublicos.mockResolvedValue(PLANES)
    const contacto = document.createElement('section')
    contacto.id = 'contacto'
    contacto.scrollIntoView = vi.fn()
    document.body.appendChild(contacto)
    render(<Planes resumen />, { wrapper: MemoryRouter })
    await screen.findByText(/35\.000/)
    const boton = screen.getByRole('link', { name: 'Quiero el plan Box Plus' })
    expect(boton).toHaveAttribute('href', '#contacto?plan=pro')
    fireEvent.click(boton)
    expect(contacto.scrollIntoView).toHaveBeenCalled()
    expect(window.location.hash).toBe('#contacto?plan=pro')
    contacto.remove()
  })

  it('el resumen toma nombres, precios, personal y funciones de la respuesta actual', async () => {
    servicio.obtenerPlanesPublicos.mockResolvedValue(PLANES.map((plan) => plan.codigo === 'pro'
      ? { ...plan, nombre: 'Equipo', precio_mensual: '91000.00', max_personal: 7, funciones: ['gestion'] }
      : plan))
    render(<Planes resumen />, { wrapper: MemoryRouter })
    const card = (await screen.findByRole('heading', { name: 'Equipo' })).closest('li')
    expect(within(card).getByText(/91\.000/)).toBeInTheDocument()
    expect(within(card).getByText('Hasta 7 personas del equipo')).toBeInTheDocument()
    expect(card).not.toHaveTextContent(/ARCA|WhatsApp|Telegram/)
    expect(screen.getByRole('link', { name: 'Quiero el plan Equipo' })).toHaveAttribute('href', '#contacto?plan=pro')
  })

  it('el resumen ofrece el descuento anual real y no esconde las otras tarjetas al cambiar período', async () => {
    servicio.obtenerPlanesPublicos.mockResolvedValue(PLANES.map((plan) => plan.codigo === 'pro'
      ? { ...plan, descuento_anual_pct: 15 } : plan))
    render(<Planes resumen />, { wrapper: MemoryRouter })
    await screen.findByText(/35\.000/)
    fireEvent.click(screen.getByRole('button', { name: 'Anual' }))
    expect(within(tarjeta('Box Plus')).getByText(/805\.800/)).toBeInTheDocument()
    expect(within(tarjeta('Box')).getByText('Este plan se paga mes a mes.')).toBeInTheDocument()
    expect(tarjeta('Box Total')).toBeVisible()
  })

  it('el resumen mantiene tres opciones sin inventar precios si falla la API', async () => {
    servicio.obtenerPlanesPublicos.mockRejectedValue(new Error('sin conexión'))
    render(<Planes resumen />, { wrapper: MemoryRouter })
    expect(await screen.findAllByText('Consultanos')).toHaveLength(3)
    expect(screen.getAllByRole('heading', { level: 3 })).toHaveLength(3)
    expect(screen.queryByText(/\$/)).not.toBeInTheDocument()
  })
})

describe('Página de privacidad', () => {
  it('muestra el aviso de borrador y el contenido de la ley', () => {
    render(
      <MemoryRouter>
        <Privacidad />
      </MemoryRouter>,
    )
    expect(
      screen.getByRole('heading', { level: 1, name: 'Política de privacidad' }),
    ).toBeInTheDocument()
    expect(
      screen.getByText('Borrador: este texto debe revisarlo un abogado antes de publicarse.'),
    ).toBeInTheDocument()
    expect(screen.getAllByText(/Ley 25\.326/).length).toBeGreaterThan(0)
    expect(screen.getByRole('heading', { name: 'Tus derechos' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Contacto' })).toBeInTheDocument()
  })
})
