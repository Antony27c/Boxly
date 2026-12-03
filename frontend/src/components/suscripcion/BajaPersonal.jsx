import { useCallback, useState } from 'react'
import Alert from '@/components/ui/Alert'
import Button from '@/components/ui/Button'
import { useAuth } from '@/context/AuthContext'
import useRecurso from '@/hooks/useRecurso'
import { nombreRol, usuariosService } from '@/services/usuarios'

const ROLES_PERSONAL = new Set(['administrador', 'recepcion', 'mecanico'])

/* Baja de personal desde /suscripcion: la salida de un taller con más personal
   que el plan que quiere pagar (p. ej. una demo de Pro vencida que pasa a
   Esencial). El servidor la deja pasar aunque el taller esté en solo lectura o
   suspendido; con el taller suspendido a Usuarios no se llega. */
export default function BajaPersonal({ onBaja }) {
  const { token, usuario } = useAuth()
  const cargar = useCallback(
    (t) => usuariosService.listarPaginado({ solo_activos: true, limit: 100 }, t),
    [],
  )
  const { datos, cargando, recargar } = useRecurso(cargar)
  const [dandoDeBaja, setDandoDeBaja] = useState(null)
  const [error, setError] = useState('')

  const personal = (datos?.items ?? []).filter(
    (u) => u.activo !== false && ROLES_PERSONAL.has(u.rol) && u.id !== usuario?.id,
  )

  async function darDeBaja(persona) {
    setDandoDeBaja(persona.id)
    setError('')
    try {
      await usuariosService.eliminar(persona.id, token)
      await Promise.all([recargar(), onBaja?.()])
    } catch (problema) {
      setError(problema.message)
    } finally {
      setDandoDeBaja(null)
    }
  }

  if (cargando && !datos) return null
  return (
    <div className="space-y-2">
      <p className="font-medium text-ink">Podés desactivar desde acá a quien ya no trabaje en el taller:</p>
      <ul className="divide-y divide-graphite-700 rounded-box border border-graphite-700">
        {personal.map((persona) => (
          <li key={persona.id} className="flex items-center justify-between gap-2 px-3 py-2">
            <span className="text-muted">
              {persona.nombre} {persona.apellido} · {nombreRol(persona.rol)}
            </span>
            <Button
              variante="secundario"
              cargando={dandoDeBaja === persona.id}
              disabled={dandoDeBaja !== null}
              onClick={() => darDeBaja(persona)}
            >
              Desactivar
            </Button>
          </li>
        ))}
      </ul>
      {error && <Alert>{error}</Alert>}
    </div>
  )
}
