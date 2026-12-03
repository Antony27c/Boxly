import { useEffect, useMemo, useRef, useState } from 'react'
import { useAuth } from '@/context/AuthContext'
import { useToast } from '@/context/ToastContext'
import useTaller from '@/hooks/useTaller'
import { tallerService } from '@/services/taller'
import { cambiosEntre, formularioDesde, validarTaller } from './formularioTaller'

/**
 * Estado del formulario de datos del taller: valores, errores por campo, el
 * error del servidor y el guardado parcial (solo los campos que cambiaron).
 */
export default function useConfigTaller() {
  const { token } = useAuth()
  const { avisar } = useToast()
  const { taller, cargando, error, recargar } = useTaller()

  const [form, setForm] = useState(null)
  const [inicial, setInicial] = useState(null)
  const [errores, setErrores] = useState({})
  const [errorApi, setErrorApi] = useState('')
  const [guardando, setGuardando] = useState(false)
  const ultimoTaller = useRef(null)

  // Cuando llega (o se renueva) el taller, el formulario se reinicia con sus
  // valores: es la única fuente de verdad de "cómo estaba guardado".
  useEffect(() => {
    if (!taller || taller === ultimoTaller.current) return
    ultimoTaller.current = taller
    const valores = formularioDesde(taller)
    setForm(valores)
    setInicial({ ...valores })
    setErrores({})
    setErrorApi('')
  }, [taller])

  function cambiar(campo, valor) {
    setForm((previo) => ({ ...previo, [campo]: valor }))
    if (errores[campo]) setErrores((previo) => ({ ...previo, [campo]: undefined }))
    if (errorApi) setErrorApi('')
  }

  const hayCambios = useMemo(
    () => Boolean(form && inicial && Object.keys(cambiosEntre(inicial, form)).length > 0),
    [form, inicial],
  )

  async function enviar(evento) {
    evento.preventDefault()
    if (!form || !inicial) return

    const encontrados = validarTaller(form)
    setErrores(encontrados)
    if (Object.keys(encontrados).length > 0) return

    const cambios = cambiosEntre(inicial, form)
    if (Object.keys(cambios).length === 0) return

    setGuardando(true)
    setErrorApi('')
    try {
      const actualizado = await tallerService.actualizar(cambios, token)
      avisar('Datos del taller guardados.')
      // El formulario queda igual que la respuesta del servidor; el cache del
      // servicio ya tiene los datos nuevos y recargar refresca el estado.
      const valores = formularioDesde(actualizado)
      setForm(valores)
      setInicial({ ...valores })
      ultimoTaller.current = actualizado
      await recargar()
    } catch (problema) {
      setErrorApi(problema.message)
    } finally {
      setGuardando(false)
    }
  }

  // Props comunes de cada input: valor, cambio, error y bloqueo al guardar.
  function campo(nombre) {
    return {
      value: form[nombre],
      onChange: (e) => cambiar(nombre, e.target.value),
      error: errores[nombre],
      disabled: guardando,
    }
  }

  return { taller, cargando, error, recargar, form, errorApi, guardando, hayCambios, enviar, campo }
}
