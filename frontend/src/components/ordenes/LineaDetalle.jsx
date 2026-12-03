import Badge from '@/components/ui/Badge'
import Button from '@/components/ui/Button'
import Field from '@/components/ui/Field'
import { lineaACotizar } from '@/services/ordenes'
import { pesos } from '@/utils/formato'

/* Una línea de la orden: descripción, precio (si se ve), y las acciones de
   cotizar (con su formulario en línea) y quitar. */
export default function LineaDetalle({
  item,
  verPrecios,
  puedeCotizar,
  editable,
  bloqueo,
  guardandoLinea,
  quitando,
  onQuitar,
  cotizacion,
}) {
  const pendiente = lineaACotizar(item)
  const enCotizacion = cotizacion.cotizando === item.id
  const guardandoPrecio = cotizacion.guardando === item.id

  return (
    <li className="rounded-box border border-graphite-700 p-3 text-sm">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="font-medium">{item.descripcion}</p>
          <p className="mt-0.5 flex flex-wrap items-center gap-x-1.5 gap-y-1 text-muted">
            {item.repuesto_id ? 'Repuesto' : 'Mano de obra'} · {item.cantidad}
            {verPrecios && (pendiente ? ' · precio a definir' : ` × ${pesos(item.precio_unitario)}`)}
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          {verPrecios &&
            (pendiente ? (
              <Badge tono="ambar">A cotizar</Badge>
            ) : (
              <span className="font-medium">{pesos(item.subtotal)}</span>
            ))}
          {puedeCotizar && pendiente && !enCotizacion && (
            <Button variante="fantasma" onClick={() => cotizacion.abrir(item)}>
              Cotizar
            </Button>
          )}
          {editable && (
            <Button
              variante="fantasma"
              cargando={quitando === item.id}
              disabled={guardandoLinea || Boolean(bloqueo)}
              title={bloqueo?.titulo}
              onClick={() => onQuitar(item)}
            >
              Quitar
            </Button>
          )}
        </div>
      </div>
      {enCotizacion && (
        <form
          onSubmit={(evento) => cotizacion.cotizar(evento, item)}
          noValidate
          className="mt-3 flex flex-wrap items-end gap-2 border-t border-graphite-700 pt-3"
        >
          <Field
            label="Precio a cotizar"
            inputMode="decimal"
            value={cotizacion.precio}
            onChange={(e) => cotizacion.setPrecio(e.target.value)}
            disabled={guardandoPrecio}
            placeholder="15.000"
            className="w-full sm:w-44"
          />
          <Button type="submit" cargando={guardandoPrecio}>
            Guardar precio
          </Button>
          <Button
            type="button"
            variante="fantasma"
            onClick={cotizacion.cerrar}
            disabled={guardandoPrecio}
          >
            Cancelar
          </Button>
        </form>
      )}
    </li>
  )
}
