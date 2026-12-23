import Icono from '@/components/ui/Icono'
import { filasTabla } from './oferta'

// Los roles van explícitos porque en celular las filas pasan a grilla por CSS y algunos
// navegadores dejan de anunciarlas como tabla.
export default function TablaPlanes({ planes, elegido }) {
  return (
    <div className="tabla-planes">
      <h2 id="tabla-planes-titulo" className="landing-titulo">Compará función por función</h2>
      <table role="table" aria-labelledby="tabla-planes-titulo" style={{ '--planes': planes.length }}>
        <thead role="rowgroup">
          <tr role="row">
            <th role="columnheader" scope="col"><span className="sr-only">Función</span></th>
            {planes.map((plan) => (
              <th key={plan.codigo} role="columnheader" scope="col" data-elegido={plan.codigo === elegido}>{plan.nombre}</th>
            ))}
          </tr>
        </thead>
        <tbody role="rowgroup">
          {filasTabla(planes).map((fila) => (
            <tr key={fila.clave} role="row">
              <th role="rowheader" scope="row">
                {fila.titulo}
                {fila.ayuda && <span>{fila.ayuda}</span>}
              </th>
              {fila.celdas.map((celda) => (
                <td key={celda.codigo} role="cell" data-elegido={celda.codigo === elegido} data-incluido={celda.incluido}>
                  {celda.incluido
                    ? celda.texto ?? <><Icono nombre="check" className="h-5 w-5" /><span className="sr-only">Incluido</span></>
                    : <><span aria-hidden="true">–</span><span className="sr-only">No incluido</span></>}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
