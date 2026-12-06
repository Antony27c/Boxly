import frenos from '@/assets/taller/revision-frenos.jpg'
import neumatico from '@/assets/taller/banda-neumatico.jpg'
import '@/styles/inspeccion-taller.css'

// Foto de frenos de Gustavo Fring, Pexels 6870299. Ambos recursos se sirven con la app.
export default function InspeccionTaller() {
  return (
    <div id="inspeccion-taller" className="inspeccion-galeria scroll-mt-20">
      <figure className="inspeccion-foto inspeccion-frenos" data-animar-en-vista>
        <img src={frenos} alt="Un mecánico revisa el conjunto del disco y la pinza de freno." loading="lazy" decoding="async" width="1280" height="853" />
        <span className="inspeccion-haz" aria-hidden="true" />
        <figcaption>Inspección de frenos</figcaption>
      </figure>
      <figure className="inspeccion-foto inspeccion-neumatico" data-animar-en-vista>
        <img src={neumatico} alt="" loading="lazy" decoding="async" width="960" height="640" />
        <Profundimetro />
        <figcaption>
          Profundidad del dibujo
          <span className="sr-only">. Medición de ejemplo de 6,2 milímetros.</span>
        </figcaption>
      </figure>
    </div>
  )
}

function Profundimetro() {
  return (
    <svg className="inspeccion-instrumento" aria-hidden="true" viewBox="0 0 300 200">
      <defs>
        <linearGradient id="profundimetro-acero">
          <stop stopColor="#858887" />
          <stop offset=".28" stopColor="#ebebe6" />
          <stop offset=".75" stopColor="#b7bab6" />
          <stop offset="1" stopColor="#838684" />
        </linearGradient>
      </defs>
      <g className="inspeccion-medidor">
        {/* El puente se apoya sobre los tacos. Sólo la sonda entra en el surco. */}
        <g className="inspeccion-sonda">
          <rect x="149.4" y="67" width="2" height="38" rx=".8" fill="#cfd0ca" stroke="#4b4c49" strokeWidth=".6" />
        </g>
        <rect x="142" y="15" width="16" height="78" rx="2" fill="url(#profundimetro-acero)" stroke="#555852" />
        <path d="M143 19h5m-5 4h3m-3 4h3m-3 4h5m-5 4h3m-3 4h3" fill="none" stroke="#555852" />
        <rect x="110" y="44" width="80" height="38" rx="5" fill="#393b38" stroke="#1e201e" strokeWidth="1.6" />
        <rect x="115" y="48" width="70" height="24" rx="2" fill="#c4c9b5" stroke="#161a17" />
        <g fill="#252b23" fontFamily="monospace" textAnchor="end">
          <text x="162" y="67" fontSize="18" className="inspeccion-lectura">6,2</text>
          <text x="181" y="66" fontSize="9">mm</text>
        </g>
        <circle cx="119" cy="76.5" r="1.7" fill="#cdab44" />
        <path d="M125 76.5h9m34 0h11" stroke="#96988f" strokeWidth="1.5" />
        <path d="M144 82h12v8h22v6.5h-24v-2h-8v2h-24V90h22z" fill="url(#profundimetro-acero)" stroke="#555852" strokeWidth="1" />
      </g>
    </svg>
  )
}
