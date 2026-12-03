import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import Button from '@/components/ui/Button'
import { clasesBoton } from '@/components/ui/ButtonClases'
import { EMAIL } from '@/utils/validation'

describe('Clases compartidas del botón', () => {
  it('el Link con forma de botón usa las mismas clases que antes copiaba cada página', () => {
    expect(clasesBoton('secundario')).toBe(
      'inline-flex items-center justify-center gap-2 rounded-lg px-5 py-2.5 text-sm font-semibold tracking-wide transition-colors bg-graphite-600 text-ink hover:bg-graphite-500',
    )
    expect(clasesBoton()).toContain('bg-amber text-sobre-amber hover:bg-amber-soft')
  })

  it('el Button conserva sus clases', () => {
    render(<Button variante="fantasma">Volver</Button>)
    expect(screen.getByRole('button', { name: 'Volver' }).className).toBe(
      'inline-flex items-center justify-center gap-2 rounded-lg px-5 py-2.5 text-sm font-semibold tracking-wide transition motion-safe:active:scale-[0.98] disabled:cursor-not-allowed disabled:transform-none bg-transparent text-muted hover:text-ink hover:bg-graphite-700 disabled:opacity-50 ',
    )
  })
})

describe('EMAIL compartido', () => {
  it('acepta correos comunes y rechaza los incompletos', () => {
    expect(EMAIL.test('ana@taller.com')).toBe(true)
    expect(EMAIL.test('ana@taller')).toBe(false)
    expect(EMAIL.test('ana taller@x.com')).toBe(false)
  })
})
