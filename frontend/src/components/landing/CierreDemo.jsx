import { Link } from 'react-router-dom'
import interior from '@/assets/taller/interior-taller.webp'
import ConocerPorChat from './ConocerPorChat'
import '@/styles/producto.css'

// Final de Producto y de Planes: el formulario de la demo está en Inicio.
export default function CierreDemo({ otra }) {
  return (
    <section aria-labelledby="cierre-titulo" className="cierre-demo">
      <img src={interior} alt="" loading="lazy" decoding="async" />
      <div className="landing-caja">
        <h2 id="cierre-titulo">Probalo con los autos de tu taller</h2>
        <p>14 días del plan Box Plus, previa aprobación.</p>
        <div>
          <Link to="/boxly#contacto" className="landing-boton">Pedí una demo</Link>
          <Link to={otra.ruta} className="landing-boton landing-boton--secundario">{otra.texto}</Link>
        </div>
        <ConocerPorChat className="mt-8" />
      </div>
    </section>
  )
}
