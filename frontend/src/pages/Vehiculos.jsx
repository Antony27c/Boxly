import { useCallback, useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import AltaClienteGuiada from '@/components/clientes/AltaClienteGuiada'
import AutocompleteCliente from '@/components/clientes/AutocompleteCliente'
import Alert from '@/components/ui/Alert'
import Button from '@/components/ui/Button'
import Confirmacion from '@/components/ui/Confirmacion'
import EncabezadoPagina from '@/components/ui/EncabezadoPagina'
import Field from '@/components/ui/Field'
import Loader from '@/components/ui/Loader'
import Modal from '@/components/ui/Modal'
import Paginacion from '@/components/ui/Paginacion'
import Vacio from '@/components/ui/Vacio'
import FormularioVehiculo from '@/components/vehiculos/FormularioVehiculo'
import TarjetaVehiculo from '@/components/vehiculos/TarjetaVehiculo'
import { useAuth } from '@/context/AuthContext'
import { useToast } from '@/context/ToastContext'
import useBusquedaDebounced from '@/hooks/useBusquedaDebounced'
import usePaginacion from '@/hooks/usePaginacion'
import useRecurso from '@/hooks/useRecurso'
import { clientesService } from '@/services/clientes'
import { vehiculosService } from '@/services/vehiculos'

export default function Vehiculos() {
  const { token } = useAuth()
  const { avisar } = useToast()
  const navigate = useNavigate()
  const [parametros, setParametros] = useSearchParams()
  const clienteFiltro = parametros.get('cliente') ?? ''
  const [patente, setPatente] = useState('')
  const [enEdicion, setEnEdicion] = useState(null)
  const [formularioAbierto, setFormularioAbierto] = useState(false)
  const [asistenteAbierto, setAsistenteAbierto] = useState(false)
  const [aEliminar, setAEliminar] = useState(null)
  const [errorEliminar, setErrorEliminar] = useState('')
  const [eliminando, setEliminando] = useState(false)

  // La búsqueda y el filtro por cliente los resuelve el servidor (?q=,
  // ?cliente_id=), paginado: no se baja la lista completa para filtrarla acá.
  const { pagina, setPagina, offset, limite, paginas, desde, hasta, total, setTotal, reiniciar } =
    usePaginacion()
  const termino = useBusquedaDebounced(patente, { alCambiar: reiniciar })

  const cargarVehiculos = useCallback(
    (t) =>
      vehiculosService.listarPaginado(
        { limit: limite, offset, q: termino, cliente_id: clienteFiltro },
        t,
      ),
    [limite, offset, termino, clienteFiltro],
  )
  // Solo hace falta saber si hay clientes (X-Total-Count): los nombres vienen
  // con cada vehículo y el filtro busca en el servidor.
  const contarClientes = useCallback((t) => clientesService.contar(t), [])
  const [nombreFiltro, setNombreFiltro] = useState({ id: '', texto: '' })
  // Se suma al limpiar los filtros para que el selector de cliente vuelva a
  // quedar vacío (mientras se tipea, el selector maneja su propio texto).
  const [reinicioFiltro, setReinicioFiltro] = useState(0)

  const { datos: paginaVehiculos, cargando, error, recargar } = useRecurso(cargarVehiculos)
  const filtrados = paginaVehiculos?.items ?? []
  useEffect(() => {
    if (paginaVehiculos?.total != null) setTotal(paginaVehiculos.total)
  }, [paginaVehiculos, setTotal])
  const {
    datos: cantidadClientes,
    error: errorClientes,
    recargar: recargarClientes,
  } = useRecurso(contarClientes)

  // ?nuevo=1 abre el formulario de vehículo (o el asistente de cliente +
  // vehículo si todavía no hay clientes) una vez que cargaron los clientes;
  // el efecto de abajo limpia el parámetro de la URL.
  const quiereNuevo = parametros.get('nuevo') === '1'
  const clientesListos = cantidadClientes !== null || Boolean(errorClientes)
  if (quiereNuevo && clientesListos && !formularioAbierto && !asistenteAbierto) {
    if (!cantidadClientes) setAsistenteAbierto(true)
    else {
      setEnEdicion(null)
      setFormularioAbierto(true)
    }
  }
  useEffect(() => {
    if (!quiereNuevo || !clientesListos) return
    const proximos = new URLSearchParams(parametros)
    proximos.delete('nuevo')
    setParametros(proximos, { replace: true })
  }, [quiereNuevo, clientesListos, parametros, setParametros])



  function elegirClienteFiltro(cliente) {
    setNombreFiltro(
      cliente ? { id: String(cliente.id), texto: `${cliente.apellido}, ${cliente.nombre}` } : { id: '', texto: '' },
    )
    cambiarCliente(cliente ? String(cliente.id) : '')
  }

  function cambiarCliente(valor) {
    const proximos = new URLSearchParams(parametros)
    if (valor) proximos.set('cliente', valor)
    else proximos.delete('cliente')
    setParametros(proximos, { replace: true })
    reiniciar()
  }

  function abrirNuevo() {
    setEnEdicion(null)
    setFormularioAbierto(true)
  }

  // El asistente avisó que cargó un cliente (con o sin vehículo): refrescar
  // las dos listas y ofrecer el siguiente paso.
  async function alTerminarAsistente({ cliente, vehiculo }) {
    await Promise.all([recargar(), recargarClientes()])
    avisar(
      vehiculo ? 'Cliente y vehículo cargados.' : 'Cliente cargado.',
      vehiculo
        ? undefined
        : {
            accion: {
              texto: 'Agregar vehículo',
              onClick: () => navigate(`/vehiculos?cliente=${cliente.id}&nuevo=1`),
            },
          },
    )
  }

  async function guardar(datosVehiculo) {
    if (enEdicion) {
      await vehiculosService.actualizar(enEdicion.id, datosVehiculo, token)
      avisar('Vehículo actualizado.')
    } else {
      const nuevo = await vehiculosService.crear(datosVehiculo, token)
      avisar(
        'Vehículo dado de alta.',
        nuevo?.id
          ? {
              accion: {
                texto: 'Recibir auto',
                onClick: () => navigate(`/ordenes?ingreso=1&vehiculo=${nuevo.id}`),
              },
            }
          : undefined,
      )
    }
    setFormularioAbierto(false)
    setEnEdicion(null)
    await recargar()
  }

  async function confirmarEliminar() {
    setEliminando(true)
    setErrorEliminar('')
    try {
      await vehiculosService.eliminar(aEliminar.id, token)
      setAEliminar(null)
      avisar('Vehículo eliminado.')
      await recargar()
    } catch (problema) {
      setErrorEliminar(problema.message)
    } finally {
      setEliminando(false)
    }
  }

  const sinClientes = cantidadClientes === 0
  const hayFiltros = patente.trim() !== '' || clienteFiltro !== ''

  return (
    <div className="animate-bay-in">
      <EncabezadoPagina
        titulo="Vehículos"
        descripcion="Ficha técnica de cada unidad, asociada a su cliente."
        acciones={
          <Button onClick={abrirNuevo} disabled={sinClientes}>
            Nuevo vehículo
          </Button>
        }
      />

      {sinClientes && (
        <div className="mt-4">
          <p className="text-sm text-muted">
            Cada vehículo pertenece a un cliente: primero hay que cargarlo.
          </p>
          <Button className="mt-3" onClick={() => setAsistenteAbierto(true)}>
            Cargar cliente y vehículo
          </Button>
        </div>
      )}

      <div className="mt-6 grid gap-4 sm:max-w-2xl sm:grid-cols-2">
        <Field
          label="Buscar por patente o modelo"
          data-lectura
          type="search"
          placeholder="Ej.: AC482KL"
          value={patente}
          onChange={(e) => setPatente(e.target.value)}
        />
        <AutocompleteCliente
          key={reinicioFiltro}
          label="Cliente"
          clienteId={clienteFiltro}
          textoInicial={nombreFiltro.id === clienteFiltro ? nombreFiltro.texto : ''}
          onElegir={elegirClienteFiltro}
          placeholder="Todos los clientes"
        />
      </div>

      {errorClientes && (
        <div className="mt-4">
          <Alert>{errorClientes}</Alert>
        </div>
      )}

      {cargando && !paginaVehiculos ? (
        <Loader texto="Cargando vehículos…" />
      ) : error ? (
        <div className="mt-6 space-y-4">
          <Alert>{error}</Alert>
          <Button variante="secundario" onClick={recargar}>
            Reintentar
          </Button>
        </div>
      ) : filtrados.length === 0 ? (
        <div className="mt-6">
          <Vacio
            titulo={
              sinClientes ? 'Primero hace falta un cliente' : hayFiltros ? 'Sin resultados' : 'Todavía no hay vehículos'
            }
            mensaje={
              sinClientes
                ? 'Los vehículos cuelgan de un cliente. El asistente los carga a los dos juntos, en un par de minutos.'
                : hayFiltros
                  ? 'Ningún vehículo coincide con la búsqueda o el cliente elegido.'
                  : 'Acá va la ficha de cada auto del taller: patente, marca, modelo y de quién es.'
            }
            accion={
              sinClientes ? (
                <Button onClick={() => setAsistenteAbierto(true)}>Cargar cliente y vehículo</Button>
              ) : hayFiltros ? (
                <Button
                  variante="secundario"
                  onClick={() => {
                    setPatente('')
                    cambiarCliente('')
                    setNombreFiltro({ id: '', texto: '' })
                    setReinicioFiltro((n) => n + 1)
                  }}
                >
                  Limpiar filtros
                </Button>
              ) : (
                <Button onClick={abrirNuevo}>Nuevo vehículo</Button>
              )
            }
          />
        </div>
      ) : (
        <ul
          className={`mt-6 grid gap-4 transition-opacity sm:grid-cols-2 xl:grid-cols-3 ${
            cargando ? 'opacity-60' : ''
          }`}
        >
          {filtrados.map((vehiculo) => {
            const cliente = vehiculo.cliente_nombre
            return (
              <TarjetaVehiculo
                key={vehiculo.id}
                vehiculo={vehiculo}
                cliente={cliente}
                onEditar={() => {
                  setEnEdicion(vehiculo)
                  setFormularioAbierto(true)
                }}
                onEliminar={() => {
                  setErrorEliminar('')
                  setAEliminar(vehiculo)
                }}
              />
            )
          })}
        </ul>
      )}

      {paginas > 1 && !error && filtrados.length > 0 && (
        <Paginacion
          className="mt-4"
          pagina={pagina}
          paginas={paginas}
          desde={desde}
          hasta={hasta}
          total={total}
          onPagina={setPagina}
        />
      )}

      <Modal
        abierto={formularioAbierto}
        titulo={enEdicion ? 'Editar vehículo' : 'Nuevo vehículo'}
        descripcion="La patente identifica de forma única a cada unidad del taller."
        onCerrar={() => setFormularioAbierto(false)}
      >
        <FormularioVehiculo
          vehiculo={enEdicion ?? (clienteFiltro ? { cliente_id: clienteFiltro } : null)}
          clienteTexto={
            enEdicion?.cliente_nombre ?? (nombreFiltro.id === clienteFiltro ? nombreFiltro.texto : '')
          }
          onGuardar={guardar}
          onCancelar={() => setFormularioAbierto(false)}
        />
      </Modal>

      <AltaClienteGuiada
        abierto={asistenteAbierto}
        onCerrar={() => setAsistenteAbierto(false)}
        onListo={alTerminarAsistente}
      />

      <Confirmacion
        abierto={Boolean(aEliminar)}
        titulo="Eliminar vehículo"
        mensaje={`¿Eliminar el vehículo ${aEliminar?.patente ?? ''}? También se borran sus turnos.`}
        error={errorEliminar}
        procesando={eliminando}
        onConfirmar={confirmarEliminar}
        onCerrar={() => setAEliminar(null)}
      />
    </div>
  )
}
