import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { expect, it, vi } from 'vitest'
import Raiz from '@/routes/Raiz'

vi.mock('@/pages/Landing', () => ({ default: () => <p>landing</p> }))
vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({ autenticado: true, usuario: { rol: 'administrador' }, cargandoSesion: false }),
}))

it.each([
  ['/?preapproval_id=abc', 'suscripcion'],
  ['/', 'otra'],
])('%s lleva a %s', (ruta, texto) => {
  render(
    <MemoryRouter initialEntries={[ruta]}>
      <Routes>
        <Route path="/" element={<Raiz />} />
        <Route path="/suscripcion" element={<p>suscripcion</p>} />
        <Route path="*" element={<p>otra</p>} />
      </Routes>
    </MemoryRouter>,
  )
  expect(screen.getByText(texto)).toBeInTheDocument()
})
