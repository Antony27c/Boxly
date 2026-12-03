import { useCallback, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { personalExcedido } from '@/components/suscripcion/estados'
import { useAuth } from '@/context/AuthContext'
import usePaginacion from '@/hooks/usePaginacion'
import useRecurso from '@/hooks/useRecurso'
import { esErrorDeLimite, suscripcionService } from '@/services/suscripcion'
import { usuariosService } from '@/services/usuarios'

/**
 * Estado y llamadas de la pantalla de usuarios: filtros, listado (paginado en
 * el servidor o completo si hay filtro), tope de personal del plan, último
 * administrador activo, alta/edición, activar/desactivar y eliminar.
 */
export default function useUsuarios() {
  const { token, usuario: lector } = useAuth()
  // El superadmin solo llega acá en modo soporte, que es de solo lectura:
  // restablecer contraseña y cerrar sesiones se ofrecen en el detalle del
  // taller de la plataforma (PlataformaTaller), no en esta pantalla.
  const esSuperadmin = lector?.rol === 'superadmin'
  const [parametros, setParametros] = useSearchParams()
  const [busqueda, setBusqueda] = useState('')
  const [rolFiltro, setRolFiltro] = useState('')
  const [enEdicion, setEnEdicion] = useState(null)
  const [formularioAbierto, setFormularioAbierto] = useState(false)
  const [aEliminar, setAEliminar] = useState(null)
  const [errorEliminar, setErrorEliminar] = useState('')
  const [eliminando, setEliminando] = useState(false)
  const [aviso, setAviso] = useState('')
  const [errorAccion, setErrorAccion] = useState('')
  const [avisoLimite, setAvisoLimite] = useState('')

  // Con búsqueda o filtro de rol se trabaja con la lista completa (los
  // filtros son del lado del cliente); si no, se pagina en el servidor.
  const modoCompleto = busqueda.trim() !== '' || rolFiltro !== ''
  const paginacion = usePaginacion()
  const { offset, limite, total, setTotal } = paginacion

  const cargarUsuarios = useCallback(
    (t) => {
      if (modoCompleto) return usuariosService.listar(t)
      return usuariosService
        .listarPaginado({ limit: limite, offset }, t)
        .then(({ items, total: cantidad }) => {
          setTotal(cantidad)
          return items
        })
    },
    [modoCompleto, limite, offset, setTotal],
  )
  const { datos: usuarios, cargando, error, recargar } = useRecurso(cargarUsuarios)

  // Tope de personal del plan (docs/Suscripciones.md, S8): si la suscripción no
  // responde (por ejemplo el superadmin, que no tiene taller) no se muestra nada
  // y el servidor sigue siendo la última palabra con su 409.
  const cargarLimite = useCallback((t) => suscripcionService.obtener(t), [])
  const { datos: suscripcion, recargar: recargarLimite } = useRecurso(cargarLimite)

  // Administradores activos del taller: con uno solo, su cuenta no se puede
  // desactivar, eliminar ni pasar a otro rol (P1). Si no se puede saber, no se
  // bloquea nada y el servidor sigue siendo la última palabra con su 409.
  const cargarAdminsActivos = useCallback(
    (t) => usuariosService.contarAdministradoresActivos(t),
    [],
  )
  const { datos: adminsActivos, recargar: recargarAdminsActivos } =
    useRecurso(cargarAdminsActivos)
  const esUltimoAdmin = (usuario) =>
    Boolean(usuario?.activo) &&
    usuario.rol === 'administrador' &&
    typeof adminsActivos === 'number' &&
    adminsActivos <= 1

  const filtrados = useMemo(() => {
    const termino = busqueda.trim().toLowerCase()
    return (usuarios ?? []).filter((usuario) => {
      if (rolFiltro && usuario.rol !== rolFiltro) return false
      if (!termino) return true
      return [usuario.nombre, usuario.apellido, usuario.email]
        .join(' ')
        .toLowerCase()
        .includes(termino)
    })
  }, [usuarios, busqueda, rolFiltro])

  const activos = useMemo(
    () => (usuarios ?? []).filter((usuario) => usuario.activo).length,
    [usuarios],
  )

  // Con la lista completa se puede contar activos; paginado solo se sabe el
  // total que informa el servidor.
  const resumen = modoCompleto
    ? `${activos} ${activos === 1 ? 'usuario activo' : 'usuarios activos'}.`
    : `${total} ${total === 1 ? 'usuario' : 'usuarios'} en total.`

  const tope =
    suscripcion && suscripcion.personal_activo != null
      ? {
          activo: suscripcion.personal_activo,
          maximo: suscripcion.max_personal ?? null,
          plan: suscripcion.plan?.nombre,
        }
      : null
  const limiteAlcanzado = tope?.maximo != null && tope.activo >= tope.maximo
  // Por encima del cupo (por ejemplo, después de bajar de plan): aviso en alerta.
  const sobran = tope ? personalExcedido(tope.activo, tope.maximo) : 0

  // ?nuevo=1 (por ejemplo desde la checklist de primeros pasos) abre el
  // formulario de alta una vez; el efecto de abajo limpia el parámetro.
  const quiereNuevo = parametros.get('nuevo') === '1'
  if (quiereNuevo && !formularioAbierto) {
    setEnEdicion(null)
    setFormularioAbierto(true)
  }
  useEffect(() => {
    if (!quiereNuevo) return
    const proximos = new URLSearchParams(parametros)
    proximos.delete('nuevo')
    setParametros(proximos, { replace: true })
  }, [quiereNuevo, parametros, setParametros])

  function abrirNuevo() {
    setEnEdicion(null)
    setErrorAccion('')
    setAvisoLimite('')
    setFormularioAbierto(true)
  }

  function abrirEdicion(usuario) {
    setEnEdicion(usuario)
    setErrorAccion('')
    setFormularioAbierto(true)
  }

  async function guardar(datosUsuario) {
    try {
      if (enEdicion) {
        await usuariosService.actualizar(enEdicion.id, datosUsuario, token)
        setAviso('Usuario actualizado.')
      } else {
        await usuariosService.crear(datosUsuario, token)
        setAviso('Usuario dado de alta.')
      }
    } catch (problema) {
      // Tope de personal del plan: se muestra a nivel página con el link a los
      // planes; el resto de los errores siguen yendo al formulario.
      if (esErrorDeLimite(problema)) {
        setAvisoLimite(problema.message)
        setFormularioAbierto(false)
        setEnEdicion(null)
        await recargarLimite()
        return
      }
      throw problema
    }
    setFormularioAbierto(false)
    setEnEdicion(null)
    await recargar()
    await recargarLimite()
    await recargarAdminsActivos()
  }

  async function alternarEstado(usuario) {
    setErrorAccion('')
    setAviso('')
    setAvisoLimite('')
    // Reactivar suma personal activo: con el plan lleno no se puede (el servidor
    // también lo rechaza con 409 por si el contador local quedó viejo).
    if (!usuario.activo && limiteAlcanzado) {
      setAvisoLimite('Llegaste al límite de tu plan')
      return
    }
    try {
      await usuariosService.cambiarEstado(usuario.id, !usuario.activo, token)
      setAviso(usuario.activo ? 'Usuario desactivado.' : 'Usuario activado.')
      await recargar()
      await recargarLimite()
      await recargarAdminsActivos()
    } catch (problema) {
      if (esErrorDeLimite(problema)) {
        setAvisoLimite(problema.message)
        await recargarLimite()
      } else {
        setErrorAccion(problema.message)
      }
    }
  }

  function pedirEliminar(usuario) {
    setErrorEliminar('')
    setAEliminar(usuario)
  }

  async function confirmarEliminar() {
    setEliminando(true)
    setErrorEliminar('')
    try {
      await usuariosService.eliminar(aEliminar.id, token)
      setAEliminar(null)
      setAviso('Usuario eliminado.')
      await recargar()
      await recargarLimite()
      await recargarAdminsActivos()
    } catch (problema) {
      setErrorEliminar(problema.message)
    } finally {
      setEliminando(false)
    }
  }

  return {
    lector,
    esSuperadmin,
    filtros: { busqueda, setBusqueda, rolFiltro, setRolFiltro, hayFiltro: Boolean(busqueda || rolFiltro) },
    modoCompleto,
    paginacion,
    usuarios,
    filtrados,
    cargando,
    error,
    recargar,
    resumen,
    cupo: { tope, limiteAlcanzado, sobran },
    esUltimoAdmin,
    aviso,
    errorAccion,
    avisoLimite,
    alternarEstado,
    formulario: {
      abierto: formularioAbierto,
      usuario: enEdicion,
      abrirNuevo,
      abrirEdicion,
      cerrar: () => setFormularioAbierto(false),
      guardar,
    },
    eliminacion: {
      usuario: aEliminar,
      error: errorEliminar,
      procesando: eliminando,
      pedir: pedirEliminar,
      confirmar: confirmarEliminar,
      cerrar: () => setAEliminar(null),
    },
  }
}
