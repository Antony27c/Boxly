import { useState } from 'react'
import { Link } from 'react-router-dom'
import Icono from '@/components/ui/Icono'
import MaquetaHoy from './maquetas/MaquetaHoy'
import '@/styles/tablero-inicio.css'

export default function TableroInicio() {
  const [estado, setEstado] = useState('pendiente')
  const entregado = estado === 'entregado'

  return (
    <section id="tablero" aria-labelledby="tablero-titulo" className="landing-seccion scroll-mt-20">
      <div className="landing-caja grid items-center gap-8 lg:grid-cols-[0.8fr_1.2fr] lg:gap-14">
        <div>
          <h2 id="tablero-titulo" className="landing-titulo max-w-md">
            ¿Qué queda por resolver hoy?
          </h2>
          <p className="landing-bajada">
            Antes de prometer una entrega, podés ver qué autos están listos y qué cobros
            esperan aprobación. El tablero de recepción también te muestra los turnos del día
            y te avisa cuando un repuesto llega al stock mínimo.
          </p>
          <p className="hoy-demo-invitacion">Probá registrar una entrega. El tablero se actualiza en el momento.</p>
          <Link
            to="/boxly/producto#producto"
            className="mt-4 inline-flex min-h-11 items-center gap-2 text-sm font-semibold text-amber-texto underline-offset-4 hover:underline"
          >
            Ver más pantallas de Boxly
            <Icono nombre="flecha" className="h-4 w-4" />
          </Link>
        </div>
        <figure className="min-w-0" data-demo-entrega={estado}>
          <MaquetaHoy
            enColumnas
            entregaRegistrada={entregado}
            renderEntrega={(fila, { pendientes }) => (
              <div className="hoy-demo-operacion">
                <div className="hoy-demo-control">
                  <div>
                    <p className="hoy-demo-etiqueta">Entrega de ejemplo</p>
                    <p className="hoy-demo-vehiculo">{fila.texto}</p>
                  </div>
                  {/* El mismo botón permanece montado al registrar y deshacer. */}
                  <button
                    type="button"
                    className="hoy-demo-boton"
                    aria-label={`${entregado ? 'Deshacer' : 'Registrar'} entrega de ${fila.texto}`}
                    onClick={() => setEstado(entregado ? 'restablecido' : 'entregado')}
                  >
                    {entregado ? (
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="h-4 w-4" aria-hidden="true">
                        <path d="M4 10h10a6 6 0 0 1 0 12M4 10l5-5M4 10l5 5" strokeLinecap="round" strokeLinejoin="round" />
                      </svg>
                    ) : <Icono nombre="check" className="h-4 w-4" />}
                    {entregado ? 'Deshacer entrega' : 'Registrar entrega'}
                  </button>
                </div>
                <p role="status" aria-live="polite" aria-atomic="true" className="sr-only">
                  {estado === 'entregado' && `Entrega registrada: ${fila.texto}, patente ${fila.patente}. Autos listos para entregar: ${pendientes}.`}
                  {estado === 'restablecido' && `Entrega deshecha: ${fila.texto} vuelve a Listos para entregar. Autos listos para entregar: ${pendientes}.`}
                </p>
                {entregado && (
                  <article className="hoy-demo-recibo" aria-label="Registro de entrega de ejemplo">
                    <div className="hoy-demo-recibo-cabecera">
                      <span>BOXLY / TALLER</span>
                      <span>Ejemplo</span>
                    </div>
                    <h3>Entrega registrada</h3>
                    <dl>
                      <div><dt>Vehículo y cliente</dt><dd>{fila.texto}</dd></div>
                      <div><dt>Patente</dt><dd>{fila.patente}</dd></div>
                      <div><dt>Estado</dt><dd className="hoy-demo-sello">Entregado</dd></div>
                    </dl>
                    <p>El auto salió de «Listos para entregar».</p>
                  </article>
                )}
              </div>
            )}
          />
          <figcaption className="mt-2 text-xs text-muted">
            Tablero de recepción con datos de ejemplo.
          </figcaption>
        </figure>
      </div>
    </section>
  )
}