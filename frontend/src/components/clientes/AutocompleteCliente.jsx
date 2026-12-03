import { useCallback, useEffect, useRef, useState } from 'react'
import Autocomplete from '@/components/ui/Autocomplete'
import { useAuth } from '@/context/AuthContext'
import { clientesService, opcionCliente } from '@/services/clientes'

/* Elegir un cliente buscándolo en el servidor (?q=), sin bajar la lista
   completa. `textoInicial` es el nombre del cliente ya elegido; si no viene y
   hay `clienteId`, se pide ese cliente para mostrarlo. `onElegir` recibe el
   cliente elegido, o null cuando se borra o se cambia el texto. */
export default function AutocompleteCliente({
  label = 'Cliente',
  clienteId = '',
  textoInicial = '',
  onElegir,
  error,
  disabled,
  placeholder = 'Buscá por apellido o DNI',
  sinResultados = 'No hay clientes con ese nombre o DNI.',
  className,
}) {
  const { token } = useAuth()
  const [texto, setTexto] = useState(textoInicial)
  const tocado = useRef(false)
  // Solo el cliente con el que se abrió: lo que se elija después ya trae su texto.
  const idInicial = useRef(clienteId)

  useEffect(() => {
    const id = idInicial.current
    if (textoInicial || !id) return
    let vigente = true
    clientesService
      .obtener(id, token)
      .then((cliente) => {
        if (vigente && !tocado.current) setTexto(opcionCliente(cliente).texto)
      })
      .catch(() => {})
    return () => {
      vigente = false
    }
  }, [textoInicial, token])

  const buscar = useCallback((q) => clientesService.buscarOpciones(q, token), [token])

  return (
    <Autocomplete
      label={label}
      value={texto}
      onChange={(valor) => {
        tocado.current = true
        setTexto(valor)
        if (clienteId) onElegir?.(null)
      }}
      onElegir={(opcion) => onElegir?.(opcion.cliente)}
      buscar={buscar}
      error={error}
      disabled={disabled}
      placeholder={placeholder}
      sinResultados={sinResultados}
      className={className}
    />
  )
}
