import Alert from '@/components/ui/Alert'
import Button from '@/components/ui/Button'
import Loader from '@/components/ui/Loader'
import useAnimarLista from '@/hooks/useAnimarLista'
import { pesos } from '@/utils/formato'
import FormularioLinea from './FormularioLinea'
import LineaDetalle from './LineaDetalle'
import PresupuestoOrden from './PresupuestoOrden'
import useDetallesOrden from './useDetallesOrden'

/* Líneas de la orden (trabajos y repuestos). El estado y las llamadas viven en
   `useDetallesOrden`; cada línea, en `LineaDetalle`, y el alta, en
   `FormularioLinea`. onCambio: avisa a la página que cambiaron las líneas. */
export default function DetallesOrden({ orden, onCambio, onFoto }) {
  const lineas = useDetallesOrden(orden, onCambio)
  const { editable, verPrecios, bloqueo, detalles, cargando, error, recargar } = lineas
  // Agregar o quitar un repuesto o una tarea no hace saltar el resto de las líneas.
  const listaLineas = useAnimarLista()

  if (cargando && !detalles) return <Loader texto="Cargando líneas…" />

  if (error) {
    return (
      <div className="space-y-4">
        <Alert>{error}</Alert>
        <Button variante="secundario" onClick={recargar}>
          Reintentar
        </Button>
      </div>
    )
  }

  return (
    <div className="space-y-5">
      {lineas.errorApi && <Alert>{lineas.errorApi}</Alert>}

      {(detalles ?? []).length === 0 ? (
        <p className="text-sm text-muted">
          Todavía no hay trabajos ni repuestos cargados en esta orden.
        </p>
      ) : (
        <ul ref={listaLineas} className="space-y-3">
          {detalles.map((item) => (
            <LineaDetalle
              key={item.id}
              orden={orden}
              item={item}
              verPrecios={verPrecios}
              puedeCotizar={lineas.puedeCotizar}
              editable={editable}
              bloqueo={bloqueo}
              guardandoLinea={lineas.nuevaLinea.guardando}
              quitando={lineas.quitando}
              onQuitar={lineas.quitar}
              cotizacion={lineas.cotizacion}
              onFoto={onFoto}
            />
          ))}
        </ul>
      )}

      {verPrecios && (
        <div className="flex justify-between border-t border-graphite-700 pt-3 text-sm">
          <span className="text-muted">
            {lineas.lineasACotizar > 0
              ? `Total parcial · ${lineas.lineasACotizar} a cotizar`
              : 'Total de líneas'}
          </span>
          <span className="font-semibold">{pesos(lineas.totalLineas)}</span>
        </div>
      )}

      {editable && (
        <FormularioLinea nuevaLinea={lineas.nuevaLinea} esMecanico={lineas.esMecanico} bloqueo={bloqueo} />
      )}

      <PresupuestoOrden
        orden={orden}
        lineas={detalles ?? []}
        editable={editable && !bloqueo}
        onCambio={() => {
          recargar()
          onCambio?.()
        }}
      />
    </div>
  )
}
