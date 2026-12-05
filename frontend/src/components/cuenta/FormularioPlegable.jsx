import { useEffect, useId, useRef, useState } from 'react'
import Button from '@/components/ui/Button'
import Confirmacion from '@/components/ui/Confirmacion'

/* Formulario sensible que empieza plegado: un botón abre una advertencia y, al
   continuar, se despliega. `children` recibe `{ plegar }` para cancelar o cerrar
   al terminar; al plegar se desmonta el formulario y se pierden campos y errores.
   El foco va al primer campo al desplegar y vuelve al botón al plegar. */
export default function FormularioPlegable({
  textoBoton,
  tituloAdvertencia,
  advertencia,
  children,
}) {
  const idRegion = useId()
  const [advirtiendo, setAdvirtiendo] = useState(false)
  const [abierto, setAbierto] = useState(false)
  const region = useRef(null)
  const raiz = useRef(null)
  const huboApertura = useRef(false)

  useEffect(() => {
    if (abierto) {
      huboApertura.current = true
      region.current?.querySelector('input')?.focus()
    } else if (huboApertura.current) {
      huboApertura.current = false
      raiz.current?.querySelector('[aria-controls]')?.focus()
    }
  }, [abierto])

  function continuar() {
    setAdvirtiendo(false)
    setAbierto(true)
  }

  return (
    <div ref={raiz}>
      <div id={idRegion} ref={region}>
        {abierto && children({ plegar: () => setAbierto(false) })}
      </div>
      {!abierto && (
        <Button
          variante="secundario"
          aria-expanded="false"
          aria-controls={idRegion}
          onClick={() => setAdvirtiendo(true)}
          data-lectura
        >
          {textoBoton}
        </Button>
      )}
      <Confirmacion
        abierto={advirtiendo}
        titulo={tituloAdvertencia}
        mensaje={advertencia}
        textoConfirmar="Continuar"
        peligrosa={false}
        onConfirmar={continuar}
        onCerrar={() => setAdvirtiendo(false)}
      />
    </div>
  )
}
