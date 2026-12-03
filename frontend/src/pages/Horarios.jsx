import { Link } from 'react-router-dom'
import CalendarioSemana from '@/components/mecanicos/CalendarioSemana'
import FormularioHorario from '@/components/mecanicos/FormularioHorario'
import HorarioSemanal from '@/components/mecanicos/HorarioSemanal'
import OrdenesSemana from '@/components/mecanicos/OrdenesSemana'
import useHorarios from '@/components/mecanicos/useHorarios'
import Alert from '@/components/ui/Alert'
import Button from '@/components/ui/Button'
import Confirmacion from '@/components/ui/Confirmacion'
import EncabezadoPagina from '@/components/ui/EncabezadoPagina'
import Loader from '@/components/ui/Loader'
import Modal from '@/components/ui/Modal'
import Select from '@/components/ui/Select'
import Vacio from '@/components/ui/Vacio'
import { DIAS_SEMANA } from '@/services/mecanicos'

// Mismas clases que Button variante="secundario", para usar en un Link.
const BOTON_SECUNDARIO =
  'inline-flex items-center justify-center gap-2 rounded-lg px-5 py-2.5 text-sm font-semibold tracking-wide transition-colors bg-graphite-600 text-ink hover:bg-graphite-500'

/* Horarios de los mecánicos. El estado y las llamadas viven en `useHorarios`;
   el horario semanal, el calendario y las órdenes, en `components/mecanicos/`. */
export default function Horarios() {
  const h = useHorarios()
  const { esAdmin, esMostrador, mecanicos, calendario, edicion, eliminacion } = h
  const aEliminar = eliminacion.franja

  return (
    <div className="animate-bay-in">
      <EncabezadoPagina
        titulo={esMostrador ? 'Horarios de mecánicos' : 'Mi horario'}
        descripcion={
          esAdmin
            ? 'Cargá las franjas de trabajo de cada mecánico y mirá su semana.'
            : 'Franjas de trabajo, turnos y órdenes asignadas en la semana.'
        }
        acciones={
          esMostrador && mecanicos?.length ? (
            <Select
              aria-label="Mecánico"
              className="w-60"
              value={h.mecanicoElegido ?? ''}
              onChange={(e) => h.setMecanicoId(Number(e.target.value))}
              opciones={mecanicos.map((m) => ({ valor: m.id, texto: `${m.apellido}, ${m.nombre}` }))}
            />
          ) : null
        }
      />

      {h.errorMecanicos && (
        <div className="mt-4">
          <Alert>{h.errorMecanicos}</Alert>
        </div>
      )}
      {h.errorClientes && (
        <div className="mt-4">
          <Alert>{h.errorClientes}</Alert>
        </div>
      )}
      {esMostrador && mecanicos?.length === 0 && (
        <div className="mt-6">
          <Vacio
            titulo="Sin mecánicos"
            mensaje="Los turnos se dan por mecánico: primero hay que cargar usuarios con rol Mecánico."
            accion={
              esAdmin ? (
                <Link to="/usuarios" className={BOTON_SECUNDARIO}>
                  Cargar usuarios
                </Link>
              ) : undefined
            }
          />
        </div>
      )}

      {h.aviso && (
        <div className="mt-4">
          <Alert tipo="ok">{h.aviso}</Alert>
        </div>
      )}

      {h.cargando && !calendario ? (
        <Loader texto="Cargando horario…" />
      ) : h.error ? (
        <div className="mt-6 space-y-4">
          <Alert>{h.error}</Alert>
          <Button variante="secundario" onClick={h.recargar}>
            Reintentar
          </Button>
        </div>
      ) : calendario ? (
        <>
          <HorarioSemanal
            nombreMecanico={h.nombreMecanico}
            horarios={h.horarios}
            franjasPorDia={h.franjasPorDia}
            esAdmin={esAdmin}
            edicion={edicion}
            eliminacion={eliminacion}
          />
          <CalendarioSemana
            semana={h.semana}
            hoy={h.hoy}
            franjasPorDia={h.franjasPorDia}
            turnosPorDia={h.turnosPorDia}
            clientesPorId={h.clientesPorId}
          />
          <OrdenesSemana ordenes={calendario.ordenes} />
        </>
      ) : null}

      <Modal
        abierto={Boolean(edicion.franja)}
        titulo={edicion.franja?.id ? 'Editar franja' : 'Nueva franja'}
        descripcion={h.nombreMecanico ? `Horario de ${h.nombreMecanico}.` : undefined}
        onCerrar={edicion.cerrar}
        ancho="max-w-md"
      >
        {edicion.franja && (
          <FormularioHorario horario={edicion.franja} onGuardar={edicion.guardar} onCancelar={edicion.cerrar} />
        )}
      </Modal>

      <Confirmacion
        abierto={Boolean(aEliminar)}
        titulo="Eliminar franja"
        mensaje={
          aEliminar
            ? `¿Eliminar la franja del ${DIAS_SEMANA[aEliminar.dia_semana].toLowerCase()} de ${aEliminar.hora_desde} a ${aEliminar.hora_hasta}?`
            : ''
        }
        error={eliminacion.error}
        procesando={eliminacion.procesando}
        onConfirmar={eliminacion.confirmar}
        onCerrar={eliminacion.cerrar}
      />
    </div>
  )
}
