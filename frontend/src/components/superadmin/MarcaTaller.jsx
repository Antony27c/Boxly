import { useRef, useState } from 'react'
import { TAMANO_MAXIMO, TIPOS_IMAGEN } from '@/components/ordenes/ImagenesOrden'
import Alert from '@/components/ui/Alert'
import Button from '@/components/ui/Button'
import Field from '@/components/ui/Field'
import Icono from '@/components/ui/Icono'
import Logo from '@/components/ui/Logo'
import { useAuth } from '@/context/AuthContext'
import { useTema } from '@/context/TemaContext'
import { useToast } from '@/context/ToastContext'
import { urlArchivo } from '@/lib/api'
import { esColor, paleta } from '@/lib/marca'
import { tallerService } from '@/services/taller'

const COLOR_BOXLY = '#c9a227'

/* Logo y color del taller. Se guardan aparte del formulario de datos: así
   subir el logo no toca lo que se esté escribiendo en los otros campos. */
export default function MarcaTaller({ taller }) {
  const { token } = useAuth()
  const { oscuro } = useTema()
  const { avisar } = useToast()
  const archivoRef = useRef(null)
  const [guardada, setGuardada] = useState({ color: taller.marca_color, logo: taller.marca_logo_url })
  const [color, setColor] = useState(taller.marca_color ?? '')
  const [ocupado, setOcupado] = useState('')
  const [error, setError] = useState('')

  const colorValido = esColor(color)
  const elegido = colorValido ? color : (guardada.color ?? COLOR_BOXLY)

  async function ejecutar(accion, pedido, mensaje) {
    setOcupado(accion)
    setError('')
    try {
      const nuevo = await pedido()
      setGuardada({ color: nuevo.marca_color, logo: nuevo.marca_logo_url })
      if (accion === 'color') setColor(nuevo.marca_color ?? '')
      avisar(mensaje)
    } catch (problema) {
      setError(problema.message)
    } finally {
      setOcupado('')
    }
  }

  function subir(evento) {
    const [archivo] = evento.target.files
    evento.target.value = '' // Permite elegir de nuevo el mismo archivo.
    if (!archivo) return
    if (!TIPOS_IMAGEN.split(',').includes(archivo.type) || archivo.size > TAMANO_MAXIMO) {
      setError('El logo tiene que ser JPG, PNG o WebP de hasta 5 MB.')
      return
    }
    ejecutar('logo', () => tallerService.subirLogo(archivo, token), 'Logo guardado.')
  }

  return (
    <section className="rounded-box border border-graphite-600 bg-graphite-800 p-5" aria-labelledby="taller-marca">
      <h2 id="taller-marca" className="flex items-center gap-2 font-semibold">
        <Icono nombre="ajustes" className="h-5 w-5 text-amber-texto" />
        Marca propia
      </h2>
      <p className="mt-1 text-sm text-muted">
        Tu logo y tu color en el portal de tus clientes, los correos que reciben y el ticket de cobro.
      </p>
      {error && (
        <div className="mt-4">
          <Alert>{error}</Alert>
        </div>
      )}

      <div className="mt-4 grid grid-cols-1 gap-6 sm:grid-cols-2">
        <div className="space-y-5">
          <div>
            <p className="text-sm font-medium">Logo</p>
            <p className="mt-1 text-xs text-muted">JPG, PNG o WebP. Queda mejor en PNG con fondo transparente.</p>
            <input
              ref={archivoRef}
              type="file"
              accept={TIPOS_IMAGEN}
              className="hidden"
              aria-label="Archivo del logo"
              onChange={subir}
            />
            <div className="mt-3 flex flex-wrap gap-2">
              <Button
                type="button"
                variante="secundario"
                cargando={ocupado === 'logo'}
                disabled={Boolean(ocupado)}
                onClick={() => archivoRef.current?.click()}
              >
                {guardada.logo ? 'Cambiar logo' : 'Subir logo'}
              </Button>
              {guardada.logo && (
                <Button
                  type="button"
                  variante="fantasma"
                  disabled={Boolean(ocupado)}
                  onClick={() => ejecutar('quitar', () => tallerService.quitarLogo(token), 'Logo quitado.')}
                >
                  Quitar
                </Button>
              )}
            </div>
          </div>

          <div>
            <div className="flex items-end gap-3">
              <input
                type="color"
                aria-label="Elegir color"
                value={elegido.toLowerCase()}
                onChange={(e) => setColor(e.target.value)}
                className="h-11 w-14 shrink-0 cursor-pointer rounded-box border border-graphite-600 bg-graphite-800 p-1"
              />
              <Field
                label="Color"
                placeholder={COLOR_BOXLY}
                maxLength={7}
                value={color}
                onChange={(e) => setColor(e.target.value.trim())}
              />
            </div>
            {color && !colorValido && <p className="mt-1 text-xs text-danger">Usá el formato #rrggbb.</p>}
            <div className="mt-3 flex flex-wrap gap-2">
              <Button
                type="button"
                cargando={ocupado === 'color'}
                disabled={Boolean(ocupado) || !colorValido || color.toLowerCase() === guardada.color}
                onClick={() => ejecutar('color', () => tallerService.cambiarColor(color, token), 'Color guardado.')}
              >
                Guardar color
              </Button>
              {guardada.color && (
                <Button
                  type="button"
                  variante="fantasma"
                  disabled={Boolean(ocupado)}
                  onClick={() => ejecutar('color', () => tallerService.cambiarColor(null, token), 'Volviste al color de Boxly.')}
                >
                  Usar el de Boxly
                </Button>
              )}
            </div>
          </div>
        </div>

        {/* Mismas variables que usa el portal, solo dentro de esta caja. */}
        <div style={paleta(elegido, oscuro)} className="rounded-box border border-graphite-700 bg-graphite-900 p-4">
          <p className="text-xs text-muted">Así lo ve tu cliente</p>
          <div className="mt-3">
            <Logo tamano="sm" marca={{ nombre: taller.nombre, logo: guardada.logo ? urlArchivo(guardada.logo) : null }} />
          </div>
          <p className="mt-4 rounded-box bg-amber/15 px-3 py-2 text-sm font-semibold text-amber-texto">Mis vehículos</p>
          <span className="mt-3 inline-block rounded-box bg-amber px-4 py-2 text-sm font-semibold text-sobre-amber">
            Pagar online
          </span>
          <p className="mt-3 text-xs text-muted">Si hace falta, ajustamos el tono para que los textos se lean bien.</p>
        </div>
      </div>
    </section>
  )
}
