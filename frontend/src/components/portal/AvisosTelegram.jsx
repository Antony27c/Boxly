import { useCallback, useEffect, useState } from 'react'
import Alert from '@/components/ui/Alert'
import Badge from '@/components/ui/Badge'
import Button from '@/components/ui/Button'
import { clasesBoton } from '@/components/ui/ButtonClases'
import { useAuth } from '@/context/AuthContext'
import useRecurso from '@/hooks/useRecurso'
import { telegramService } from '@/services/portal'

// "Abrir Telegram" necesita la aplicación instalada. Con Telegram Web, o el celular
// en otra mano, sirve mandarle al bot el mismo mensaje que manda el botón Iniciar.
function MensajeManual({ enlace }) {
  const [copiado, setCopiado] = useState(false)
  const url = new URL(enlace)
  const bot = url.pathname.slice(1)
  const mensaje = `/start ${url.searchParams.get('start')}`

  async function copiar() {
    try {
      await navigator.clipboard.writeText(mensaje)
      setCopiado(true)
    } catch {
      // Sin permiso para copiar, el mensaje se puede seleccionar a mano.
      setCopiado(false)
    }
  }

  return (
    <div className="basis-full border-t border-graphite-700 pt-3 text-sm">
      <p className="text-muted">
        ¿No se abre? Buscá <strong className="text-ink">@{bot}</strong> en tu Telegram y mandale este mensaje:
      </p>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <code className="min-w-0 select-all break-all rounded-box bg-graphite-700 px-3 py-2 font-mono text-xs text-ink">
          {mensaje}
        </code>
        <Button variante="secundario" className="!py-2" onClick={copiar}>
          {copiado ? 'Copiado' : 'Copiar mensaje'}
        </Button>
      </div>
    </div>
  )
}

// Activar es en dos pasos: el navegador bloquea las ventanas que se abren
// después de esperar al servidor, así que el enlace lo toca la persona.
export default function AvisosTelegram() {
  const { token } = useAuth()
  const cargar = useCallback((t) => telegramService.estado(t), [])
  const { datos, recargar } = useRecurso(cargar)
  const [enlace, setEnlace] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const [error, setError] = useState('')

  // Al volver de Telegram, la tarjeta se entera sola de que quedó activado.
  useEffect(() => {
    if (!enlace) return undefined
    const alVolver = () => {
      if (document.visibilityState === 'visible') recargar()
    }
    document.addEventListener('visibilitychange', alVolver)
    window.addEventListener('focus', alVolver)
    return () => {
      document.removeEventListener('visibilitychange', alVolver)
      window.removeEventListener('focus', alVolver)
    }
  }, [enlace, recargar])

  // Si no se pudo consultar, no se muestra nada: el portal funciona igual.
  if (!datos?.disponible) return null

  async function ejecutar(accion) {
    setOcupado(true)
    setError('')
    try {
      await accion()
    } catch (problema) {
      setError(problema.message)
    } finally {
      setOcupado(false)
    }
  }

  const activar = () => ejecutar(async () => setEnlace((await telegramService.crearEnlace(token)).url))
  const desactivar = () =>
    ejecutar(async () => {
      await telegramService.desactivar(token)
      setEnlace('')
      await recargar()
    })

  return (
    <section
      aria-label="Avisos por Telegram"
      className="mt-6 flex flex-wrap items-center justify-between gap-3 rounded-box border border-graphite-700 px-4 py-3"
    >
      <div className="min-w-0 flex-1 basis-60" aria-live="polite">
        <h2 className="flex flex-wrap items-center gap-2 font-semibold">
          Avisos por Telegram
          {datos.vinculado && <Badge tono="ok">Activados</Badge>}
        </h2>
        <p className="text-sm text-muted">
          {datos.vinculado
            ? 'Te escribimos cuando cambia tu auto, un turno o un cobro.'
            : enlace
              ? 'Abrí Telegram y tocá «Iniciar» para terminar. El enlace vale 30 minutos.'
              : 'Enterate en el momento cuando tu auto esté listo. Es gratis y lo desactivás cuando quieras.'}
        </p>
      </div>
      {datos.vinculado ? (
        <Button variante="secundario" cargando={ocupado} onClick={desactivar}>
          Desactivar
        </Button>
      ) : enlace ? (
        <a href={enlace} target="_blank" rel="noopener noreferrer" className={clasesBoton()}>
          Abrir Telegram
        </a>
      ) : (
        <Button cargando={ocupado} onClick={activar}>
          Recibir avisos por Telegram
        </Button>
      )}
      {enlace && !datos.vinculado && <MensajeManual enlace={enlace} />}
      {error && (
        <div className="basis-full">
          <Alert>{error}</Alert>
        </div>
      )}
    </section>
  )
}
