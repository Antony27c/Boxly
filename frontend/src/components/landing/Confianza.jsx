import { Link } from 'react-router-dom'
import AccesoSoporteDemo from '@/components/landing/AccesoSoporteDemo'

// Sección "seguridad" de la landing (tarea L3, docs/Landing.md). Solo dice lo que el
// sistema hace de verdad (docs/Plataforma.md): nada de sellos ni certificaciones.
const PUNTOS = [
  {
    titulo: 'Tus datos son tuyos',
    texto:
      'El taller es el responsable de los datos de sus clientes y Boxly es el encargado del tratamiento: los guardamos para que vos trabajes, no para usarlos nosotros.',
  },
  {
    titulo: 'Boxly no ve los datos de tus clientes',
    texto:
      'Solo entramos si vos nos das un acceso de soporte: dura el tiempo que elegís, es de solo lectura, los datos personales se ven enmascarados y lo podés revocar cuando quieras.',
  },
  {
    titulo: 'Tu respaldo, cuando quieras',
    texto:
      'Desde el panel del taller descargás un archivo con todos tus datos en CSV, para tener tu propia copia.',
  },
  {
    titulo: 'Cada taller, aislado',
    texto:
      'Cada taller tiene su propio espacio. Nadie de otro taller puede ver ni tocar tus clientes, tus órdenes ni tus pagos.',
  },
]

export default function Confianza() {
  return (
    <section
      id="seguridad"
      aria-labelledby="seguridad-titulo"
      className="landing-seccion scroll-mt-20"
    >
      <div className="landing-caja">
        <div className="seguridad-principal">
          <div>
            <h2 id="seguridad-titulo" className="landing-titulo">
              Los datos de tu taller quedan en tu taller
            </h2>
            <p className="landing-bajada">
              Tus clientes te confían su auto y sus datos. Si nos pedís ayuda, vos decidís cuándo
              entramos y por cuánto tiempo.
            </p>
            <p className="landing-bajada">
              <strong className="font-semibold text-ink">Todo queda registrado.</strong> El
              historial de auditoría guarda quién hizo qué en el taller, y cada consulta de
              soporte aparece en tu actividad de soporte.
            </p>
            <Link to="/privacidad" className="producto-enlace">
              Leé la política de privacidad
            </Link>
          </div>
          <AccesoSoporteDemo />
        </div>

        <ul className="seguridad-puntos">
          {PUNTOS.map((punto) => (
            <li key={punto.titulo}>
              <h3>{punto.titulo}</h3>
              <p>{punto.texto}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}
