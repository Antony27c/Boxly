import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import useBusquedaDebounced from '@/hooks/useBusquedaDebounced'

describe('useBusquedaDebounced', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => vi.useRealTimers())

  it('al montar no dispara alCambiar (no reinicia la página)', () => {
    const alCambiar = vi.fn()
    const { result } = renderHook(() => useBusquedaDebounced('', { alCambiar }))
    act(() => vi.advanceTimersByTime(1000))
    expect(result.current).toBe('')
    expect(alCambiar).not.toHaveBeenCalled()
  })

  it('asienta el texto sin bordes recién cuando se deja de tipear', () => {
    const alCambiar = vi.fn()
    const { result, rerender } = renderHook(
      ({ texto }) => useBusquedaDebounced(texto, { espera: 300, alCambiar }),
      { initialProps: { texto: '' } },
    )
    rerender({ texto: ' an' })
    act(() => vi.advanceTimersByTime(200))
    rerender({ texto: ' ana ' })
    act(() => vi.advanceTimersByTime(200))
    expect(result.current).toBe('')
    act(() => vi.advanceTimersByTime(100))
    expect(result.current).toBe('ana')
    expect(alCambiar).toHaveBeenCalledTimes(1)
  })

  it('solo espacios de más no cuentan como cambio', () => {
    const alCambiar = vi.fn()
    const { rerender } = renderHook(({ texto }) => useBusquedaDebounced(texto, { alCambiar }), {
      initialProps: { texto: 'ana' },
    })
    rerender({ texto: 'ana  ' })
    act(() => vi.advanceTimersByTime(1000))
    expect(alCambiar).not.toHaveBeenCalled()
  })
})
