import Alert from '@/components/ui/Alert'
import Autocomplete from '@/components/ui/Autocomplete'
import Button from '@/components/ui/Button'
import Field from '@/components/ui/Field'
import Select from '@/components/ui/Select'

/* Alta de una línea en la orden: trabajo (texto libre) o repuesto del
   inventario. El mecánico no carga precio. El estado vive en
   useDetallesOrden (`nuevaLinea`). */
export default function FormularioLinea({ nuevaLinea, esMecanico, bloqueo }) {
  const { datos, errores, guardando, cambiar, agregar, textoRepuesto, setTextoRepuesto } = nuevaLinea
  const { buscarRepuestos, elegirRepuesto, repuestoElegido } = nuevaLinea

  return (
    <form onSubmit={agregar} noValidate className="space-y-4 border-t border-graphite-700 pt-4">
      {bloqueo && <Alert tipo="info">{bloqueo.aviso}</Alert>}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Select
          label="Tipo de línea"
          value={datos.tipo}
          onChange={(e) => cambiar('tipo', e.target.value)}
          disabled={guardando}
          opciones={[
            { valor: 'trabajo', texto: 'Trabajo / mano de obra' },
            { valor: 'repuesto', texto: 'Repuesto del inventario' },
          ]}
        />
        {datos.tipo === 'repuesto' ? (
          <Autocomplete
            label="Repuesto"
            value={textoRepuesto}
            onChange={(texto) => {
              setTextoRepuesto(texto)
              if (datos.repuesto_id) elegirRepuesto(null)
            }}
            onElegir={(opcion) => elegirRepuesto(opcion.repuesto)}
            buscar={buscarRepuestos}
            error={errores.repuesto_id}
            disabled={guardando}
            placeholder="Buscá por nombre o código"
            sinResultados="No hay repuestos con ese nombre."
            ayuda={repuestoElegido ? `Stock disponible: ${repuestoElegido.stock}` : undefined}
          />
        ) : (
          <Field
            label="Trabajo"
            value={datos.descripcion}
            onChange={(e) => cambiar('descripcion', e.target.value)}
            error={errores.descripcion}
            disabled={guardando}
            placeholder="Ej.: Cambio de pastillas de freno"
          />
        )}
        <Field
          label="Cantidad"
          inputMode="numeric"
          value={datos.cantidad}
          onChange={(e) => cambiar('cantidad', e.target.value)}
          error={errores.cantidad}
          disabled={guardando}
        />
        {esMecanico ? null : (
          <Field
            label="Precio unitario"
            inputMode="decimal"
            value={datos.precio_unitario}
            onChange={(e) => cambiar('precio_unitario', e.target.value)}
            error={errores.precio_unitario}
            disabled={guardando}
            ayuda={datos.tipo === 'repuesto' ? 'Se completa solo; podés cambiarlo.' : undefined}
            placeholder="15.000"
          />
        )}
      </div>
      <div className="flex justify-end">
        <Button type="submit" cargando={guardando} disabled={Boolean(bloqueo)} title={bloqueo?.titulo}>
          {guardando ? 'Agregando…' : 'Agregar línea'}
        </Button>
      </div>
    </form>
  )
}
