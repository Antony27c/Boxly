import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import CierreDemo from '@/components/landing/CierreDemo'
import Hero from '@/components/landing/Hero'

describe('Botones para conocer Boxly por chat', () => {
  it.each([
    ['Inicio', <Hero key="h" />],
    ['Producto y Planes', <CierreDemo key="c" otra={{ ruta: '/boxly/planes', texto: 'Ver planes' }} />],
  ])('abren el bot de WhatsApp y el de Telegram en %s', (_pagina, seccion) => {
    render(<MemoryRouter>{seccion}</MemoryRouter>)
    const whatsapp = screen.getByRole('link', { name: 'Ver en WhatsApp' })
    const telegram = screen.getByRole('link', { name: 'Ver en Telegram' })
    expect(whatsapp).toHaveAttribute('href', 'https://wa.me/5493875654168?text=Hola%2C%20tengo%20un%20taller%20y%20quiero%20conocer%20Boxly')
    expect(telegram).toHaveAttribute('href', 'https://t.me/BoxlyAvisosBot?start=demo')
    for (const enlace of [whatsapp, telegram]) expect(enlace).toHaveAttribute('rel', 'noopener noreferrer')
  })
})
