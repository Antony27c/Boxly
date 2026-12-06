import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import Landing from '@/pages/Landing'

// Recorre todo el texto de la landing (también las respuestas cerradas de las
// preguntas, que están en el DOM) para que no vuelvan la prueba de 30 días ni las
// transferencias para el abono: la oferta es una demo de 14 días y el abono se
// paga con Mercado Pago (docs/Oferta.md). El taller sí puede cobrarle a su
// cliente por transferencia en el local: eso se puede nombrar fuera del abono.
const planes = vi.hoisted(() => ({ respuesta: null }))

vi.mock('@/lib/api', () => {
  const pendiente = () => new Promise(() => {})
  return {
    api: {
      get: vi.fn((ruta) =>
        ruta === '/api/v1/publico/planes' ? planes.respuesta() : pendiente(),
      ),
      getConTotal: vi.fn(pendiente),
      post: vi.fn(pendiente),
      put: vi.fn(pendiente),
      patch: vi.fn(pendiente),
      delete: vi.fn(pendiente),
    },
    ApiError: class ApiError extends Error {},
  }
})

vi.mock('@/context/AuthContext', () => ({ useAuth: () => ({}) }))

const PLANES = [
  { codigo: 'esencial', nombre: 'Box', precio_mensual: '35000.00', max_personal: 3 },
  { codigo: 'pro', nombre: 'Box Plus', precio_mensual: '79000.00', max_personal: 10 },
  { codigo: 'profesional', nombre: 'Box Total', precio_mensual: '169000.00', max_personal: null },
]

// La política del abono se comprueba tanto en los dos formatos de precios
// como en las respuestas de Producto. También se comprueba la oferta sin API.
const DEL_ABONO = /suscripci|abono|\bplan(es)?\b/i

describe.each([
  ['con los planes de la API', () => Promise.resolve(PLANES)],
  ['sin API', () => Promise.reject(new Error('sin conexión'))],
])('Textos de las páginas públicas %s', (_caso, respuesta) => {
  it('mantiene la oferta coherente en Inicio, Producto y Planes', async () => {
    planes.respuesta = respuesta
    const textos = []
    const textosDelAbono = []
    for (const pagina of ['inicio', 'producto', 'planes']) {
      const ruta = pagina === 'inicio' ? '/boxly' : `/boxly/${pagina}`
      const vista = render(
        <MemoryRouter initialEntries={[ruta]}>
          <Landing pagina={pagina} />
        </MemoryRouter>,
      )
      if (pagina === 'producto') {
        expect(document.getElementById('planes')).toBeNull()
        const preguntasSobreAbono = [...document.querySelectorAll('#preguntas button[aria-controls]')]
          .map((boton) => {
            const region = document.getElementById(boton.getAttribute('aria-controls'))
            return `${boton.textContent} ${region.textContent}`
          })
          .filter((texto) => DEL_ABONO.test(texto))
        expect(preguntasSobreAbono.length).toBeGreaterThan(0)
        textosDelAbono.push(...preguntasSobreAbono)
      } else {
        await screen.findAllByText(/\$|Consultanos/)
        const seccion = document.getElementById('planes')
        expect(seccion).toBeInTheDocument()
        for (const plan of PLANES) expect(seccion).toHaveTextContent(plan.nombre)
        textosDelAbono.push(seccion.textContent)
        expect(document.getElementById('preguntas')).toBeNull()
        expect(document.getElementById('funciones')).toBeNull()
        expect(Boolean(document.getElementById('contacto'))).toBe(pagina === 'inicio')
      }
      textos.push(vista.container.textContent)
      vista.unmount()
    }

    const texto = textos.join(' ')
    expect(texto).not.toMatch(/30 días|prueba gratis|probalo gratis/i)
    for (const abono of textosDelAbono) expect(abono).not.toMatch(/transferencia/i)
    // El taller sí puede cobrarle a su cliente por transferencia en el local.
    expect(texto).toMatch(/efectivo, tarjeta, transferencia u otro/)
    expect(texto).toMatch(/14 días del plan Box Plus/)
    expect(texto).toMatch(/Mercado Pago/)
  })
})
