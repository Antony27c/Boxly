import Badge from '@/components/ui/Badge'
import { pesos } from '@/utils/formato'

/* Los trabajos de un presupuesto con su precio y sus fotos. `pie(item)` agrega algo
   debajo de cada uno (por ejemplo, los botones para decidir). */
export default function TrabajosPresupuesto({ presupuesto, pie }) {
  return (
    <ul className="divide-y divide-graphite-700">
      {presupuesto.items.map((item) => (
        <li key={item.id} className="py-3 first:pt-0 last:pb-0">
          <div className="flex items-start justify-between gap-3 text-sm">
            <div className="min-w-0">
              <p className="font-medium">{item.descripcion}</p>
              {item.cantidad > 1 && (
                <p className="mt-0.5 text-muted">
                  {item.cantidad}
                  {item.precio_unitario != null && ` × ${pesos(item.precio_unitario)}`}
                </p>
              )}
            </div>
            <div className="flex shrink-0 flex-col items-end gap-1">
              {item.subtotal != null && <span className="font-semibold">{pesos(item.subtotal)}</span>}
              {item.aceptado != null && (
                <Badge tono={item.aceptado ? 'ok' : 'neutro'}>{item.aceptado ? 'Aceptado' : 'No aceptado'}</Badge>
              )}
            </div>
          </div>
          {item.fotos.length > 0 && (
            <ul className="mt-2 flex flex-wrap gap-2">
              {item.fotos.map((foto, indice) => (
                <li key={foto.id}>
                  <a
                    href={foto.url}
                    target="_blank"
                    rel="noreferrer"
                    className="block h-20 w-20 overflow-hidden rounded-box border border-graphite-700"
                  >
                    <img
                      src={foto.url}
                      alt={`Foto ${indice + 1} de ${item.descripcion}`}
                      loading="lazy"
                      className="h-full w-full object-cover"
                    />
                  </a>
                </li>
              ))}
            </ul>
          )}
          {pie && pie(item)}
        </li>
      ))}
    </ul>
  )
}
