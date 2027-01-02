import Icono from '@/components/ui/Icono'
import ConocerPorChat from './ConocerPorChat'
import TallerEnVivo from './TallerEnVivo'

export default function Hero() {
  return (
    <section id="inicio" data-animar-en-vista className="landing-seccion landing-seccion--hero">
      <div className="landing-caja grid items-center gap-8 lg:grid-cols-[1.05fr_1fr] lg:gap-12">
        <div className="portada-mensaje">
          <p className="landing-chip">Sistema de gestión para talleres mecánicos</p>
          <h1 className="mt-5 text-4xl font-bold leading-[1.06] tracking-tight text-ink sm:text-5xl lg:text-[3.4rem]">
            Todo el taller, de la recepción <span className="portada-entrega">a la entrega.</span>
          </h1>
          <p className="landing-bajada mt-5 text-lg">
            Con Boxly, tu equipo ve qué auto entra hoy, qué hay que reparar y
            cuándo está listo para entregar. Tu cliente sigue el avance desde el celular.
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-3">
            <a href="#contacto" className="landing-boton">
              Pedí una demo
              <Icono nombre="flecha" className="h-4 w-4" />
            </a>
            <a href="#recorrido" className="landing-boton landing-boton--secundario">
              Ver cómo funciona
            </a>
          </div>
          <p className="mt-3 text-sm text-muted">
            14 días del plan Box Plus, previa aprobación.
          </p>
          <ConocerPorChat className="mt-7" />
        </div>
        <TallerEnVivo />
      </div>
    </section>
  )
}
