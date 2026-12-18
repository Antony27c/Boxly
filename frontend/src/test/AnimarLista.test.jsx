import { act, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import useAnimarLista from '@/hooks/useAnimarLista'
import { prefiereMenosMovimiento } from '@/lib/movimiento'

const animacion = vi.hoisted(() => ({ habilitar: vi.fn(), opciones: null }))
vi.mock('@formkit/auto-animate/react', () => ({
  useAutoAnimate: (opciones) => {
    animacion.opciones = opciones
    return [() => {}, animacion.habilitar]
  },
}))

function Lista() {
  const ref = useAnimarLista()
  return <ul ref={ref} />
}

describe('useAnimarLista', () => {
  beforeEach(() => vi.clearAllMocks())
  afterEach(() => document.documentElement.classList.remove('reducir-movimiento'))

  it('anima con una curva ease-out corta cuando no se pidió menos movimiento', () => {
    render(<Lista />)
    expect(animacion.habilitar).toHaveBeenLastCalledWith(true)
    expect(animacion.opciones.duration).toBeLessThanOrEqual(250)
  })

  it('se apaga con "Reducir movimiento" de Boxly, también si se activa con la página abierta', async () => {
    render(<Lista />)
    expect(animacion.habilitar).toHaveBeenLastCalledWith(true)

    await act(async () => {
      document.documentElement.classList.add('reducir-movimiento')
      await Promise.resolve()
    })
    expect(animacion.habilitar).toHaveBeenLastCalledWith(false)
  })

  it('prefiereMenosMovimiento lee la clase de Boxly y la preferencia del sistema', () => {
    expect(prefiereMenosMovimiento()).toBe(false)
    document.documentElement.classList.add('reducir-movimiento')
    expect(prefiereMenosMovimiento()).toBe(true)
    document.documentElement.classList.remove('reducir-movimiento')

    const original = window.matchMedia
    window.matchMedia = () => ({ matches: true })
    try {
      expect(prefiereMenosMovimiento()).toBe(true)
    } finally {
      window.matchMedia = original
    }
  })
})
