import { Chip, Chips, Ficha, FichaCabecera, FichaSeccion } from '@/components/ui/Ficha'
import Patente from '@/components/ui/Patente'
import { formatearFecha } from '@/lib/fechas'
import { nombreEstado } from '@/services/ordenes'

const TONOS_ORDEN = { listo: 'ok', entregado: 'ok', cancelado: 'peligro', pendiente: 'neutro' }
const ACENTOS_ORDEN = { listo: 'ok', entregado: 'ok', cancelado: 'danger', pendiente: 'neutro' }

/* Órdenes asignadas al mecánico en la semana del calendario. */
export default function OrdenesSemana({ ordenes }) {
  return (
    <section className="mt-8">
      <h2 className="font-semibold">Órdenes asignadas en la semana</h2>
      {ordenes.length === 0 ? (
        <p className="mt-2 text-sm text-muted">No tiene órdenes abiertas ni entregadas en esta semana.</p>
      ) : (
        <ul className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {ordenes.map((orden) => (
            <Ficha key={orden.id} acento={ACENTOS_ORDEN[orden.estado] ?? 'amber'}>
              <FichaCabecera
                antetitulo={orden.vehiculo_marca}
                titulo={orden.vehiculo_modelo}
                aside={orden.vehiculo_patente && <Patente valor={orden.vehiculo_patente} tamano="sm" className="mt-0.5" />}
                className="px-4 pb-3 pt-4 [&_h3]:text-lg"
              >
                <Chips>
                  <Chip mono>{orden.codigo}</Chip>
                  <Chip tono={TONOS_ORDEN[orden.estado] ?? 'ambar'}>{nombreEstado(orden.estado)}</Chip>
                </Chips>
              </FichaCabecera>
              <FichaSeccion className="px-4 py-2 text-xs text-muted">
                Ingresó {formatearFecha(orden.fecha_ingreso)} · Entrega estimada{' '}
                {formatearFecha(orden.fecha_estimada_entrega)}
              </FichaSeccion>
            </Ficha>
          ))}
        </ul>
      )}
    </section>
  )
}
