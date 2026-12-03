import CupoPersonal, { AccionAltaUsuario, LinkPlanes } from '@/components/admin/CupoPersonal'
import FormularioUsuario from '@/components/admin/FormularioUsuario'
import TarjetaUsuario from '@/components/admin/TarjetaUsuario'
import useUsuarios from '@/components/admin/useUsuarios'
import Alert from '@/components/ui/Alert'
import Button from '@/components/ui/Button'
import Confirmacion from '@/components/ui/Confirmacion'
import EncabezadoPagina from '@/components/ui/EncabezadoPagina'
import Field from '@/components/ui/Field'
import Loader from '@/components/ui/Loader'
import Modal from '@/components/ui/Modal'
import Paginacion from '@/components/ui/Paginacion'
import Select from '@/components/ui/Select'
import Vacio from '@/components/ui/Vacio'
import { ROLES_TALLER } from '@/services/usuarios'

/* Usuarios del taller. El estado y las llamadas viven en `useUsuarios`; el tope
   de personal del plan, en `CupoPersonal`. */
export default function Usuarios() {
  const u = useUsuarios()
  const { filtros, filtrados, cargando, error, cupo, formulario, eliminacion, paginacion } = u
  const aEliminar = eliminacion.usuario

  const accionesAlta = (
    <AccionAltaUsuario limiteAlcanzado={cupo.limiteAlcanzado} onNuevo={formulario.abrirNuevo} />
  )

  return (
    <div className="animate-bay-in">
      <EncabezadoPagina
        titulo="Usuarios"
        descripcion={`Usuarios del sistema y permisos de acceso. ${u.resumen}`}
        acciones={accionesAlta}
      />

      <CupoPersonal {...cupo} />

      <div className="mt-6 grid gap-4 sm:max-w-2xl sm:grid-cols-2">
        <Field
          label="Buscar por nombre o correo"
          data-lectura
          type="search"
          placeholder="Ej.: Sofía"
          value={filtros.busqueda}
          onChange={(e) => filtros.setBusqueda(e.target.value)}
        />
        <Select
          label="Rol"
          value={filtros.rolFiltro}
          data-lectura
          onChange={(e) => filtros.setRolFiltro(e.target.value)}
          opciones={[{ valor: '', texto: 'Todos los roles' }, ...ROLES_TALLER]}
        />
      </div>

      {u.aviso && (
        <div className="mt-4">
          <Alert tipo="ok">{u.aviso}</Alert>
        </div>
      )}
      {u.errorAccion && (
        <div className="mt-4">
          <Alert>{u.errorAccion}</Alert>
        </div>
      )}
      {u.avisoLimite && (
        <div className="mt-4">
          <Alert tipo="warning">
            {u.avisoLimite} <LinkPlanes />
          </Alert>
        </div>
      )}

      {cargando && !u.usuarios ? (
        <Loader texto="Cargando usuarios…" />
      ) : error ? (
        <div className="mt-6 space-y-4">
          <Alert>{error}</Alert>
          <Button variante="secundario" onClick={u.recargar}>
            Reintentar
          </Button>
        </div>
      ) : filtrados.length === 0 ? (
        <div className="mt-6">
          <Vacio
            titulo={filtros.hayFiltro ? 'Sin resultados' : 'Todavía no hay usuarios'}
            mensaje={
              filtros.hayFiltro
                ? 'Probá con otro nombre, correo o rol.'
                : 'Desde acá creás los accesos del taller: recepción para el mostrador, mecánicos y administradores.'
            }
            accion={accionesAlta}
          />
        </div>
      ) : (
        <ul
          className={`mt-6 grid gap-4 transition-opacity sm:grid-cols-2 xl:grid-cols-3 ${
            cargando ? 'opacity-60' : ''
          }`}
        >
          {filtrados.map((usuario) => (
            <TarjetaUsuario
              key={usuario.id}
              usuario={usuario}
              esPropio={usuario.id === u.lector?.id}
              // El administrador gestiona todo el personal de su taller, también a
              // otros administradores (P1, docs/Plataforma.md). Solo una cuenta
              // superadmin queda sin acciones: es de Boxly, no del taller.
              soloSuperadmin={!u.esSuperadmin && usuario.rol === 'superadmin'}
              ultimoAdmin={u.esUltimoAdmin(usuario)}
              onEditar={() => formulario.abrirEdicion(usuario)}
              onAlternarEstado={() => u.alternarEstado(usuario)}
              onEliminar={() => eliminacion.pedir(usuario)}
            />
          ))}
        </ul>
      )}

      {!u.modoCompleto && paginacion.paginas > 1 && !error && filtrados.length > 0 && (
        <Paginacion
          className="mt-4"
          pagina={paginacion.pagina}
          paginas={paginacion.paginas}
          desde={paginacion.desde}
          hasta={paginacion.hasta}
          total={paginacion.total}
          onPagina={paginacion.setPagina}
        />
      )}

      <Modal
        abierto={formulario.abierto}
        titulo={formulario.usuario ? 'Editar usuario' : 'Nuevo usuario'}
        descripcion="Los usuarios acceden al sistema con su correo y ven las secciones según su rol."
        onCerrar={formulario.cerrar}
      >
        <FormularioUsuario
          usuario={formulario.usuario}
          ultimoAdmin={u.esUltimoAdmin(formulario.usuario)}
          onGuardar={formulario.guardar}
          onCancelar={formulario.cerrar}
        />
      </Modal>

      <Confirmacion
        abierto={Boolean(aEliminar)}
        titulo="Eliminar usuario"
        mensaje={`¿Eliminar a ${aEliminar?.nombre ?? ''} ${aEliminar?.apellido ?? ''}? Pierde el acceso al sistema.`}
        error={eliminacion.error}
        procesando={eliminacion.procesando}
        onConfirmar={eliminacion.confirmar}
        onCerrar={eliminacion.cerrar}
      />
    </div>
  )
}
