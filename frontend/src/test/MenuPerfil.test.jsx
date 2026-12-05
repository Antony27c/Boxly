import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import BarraLateral from '@/components/ui/BarraLateral'
import MenuUsuario from '@/components/ui/MenuUsuario'
import { TemaProvider } from '@/context/TemaContext'
import { ROLES_TODOS, menuSegunRol } from '@/routes/navegacion'

const ROLES = ['superadmin', 'administrador', 'recepcion', 'mecanico', 'cliente']

describe('Mi perfil en los menús de todos los roles', () => {
  it('ROLES_TODOS cubre cada rol del sistema', () => {
    for (const rol of ROLES) expect(ROLES_TODOS).toContain(rol)
  })

  it.each(ROLES)('el menú de usuario de %s tiene el link a Mi perfil', (rol) => {
    render(
      <MemoryRouter>
        <TemaProvider>
          <MenuUsuario usuario={{ nombre: 'Ana', apellido: 'G', rol }} rol={rol} onCerrarSesion={vi.fn()} />
        </TemaProvider>
      </MemoryRouter>,
    )
    fireEvent.click(screen.getByRole('button', { name: 'Abrir menú de usuario' }))
    expect(screen.getByRole('menuitem', { name: /Mi perfil/ })).toHaveAttribute('href', '/perfil')
    expect(screen.getByRole('menuitem', { name: /Configuración/ })).toHaveAttribute('href', '/configuracion')
  })

  it.each(ROLES)('la barra lateral de %s tiene el link a Mi perfil', (rol) => {
    render(
      <MemoryRouter>
        <BarraLateral
          usuario={{ nombre: 'Ana', apellido: 'G', rol }}
          rol={rol}
          inicio="/hoy"
          {...menuSegunRol(rol)}
          onCerrarSesion={vi.fn()}
        />
      </MemoryRouter>,
    )
    expect(screen.getByRole('link', { name: /Mi perfil/ })).toHaveAttribute('href', '/perfil')
  })
})
