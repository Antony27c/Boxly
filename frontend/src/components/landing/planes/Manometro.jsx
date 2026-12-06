import '@/styles/manometro-planes.css'

const MARCAS = Array.from({ length: 26 }, (_, indice) => {
  const angulo = (-125 + indice * 10) * Math.PI / 180
  const mayor = indice % 5 === 0
  const punto = (radio) => ({
    x: 90 + Math.sin(angulo) * radio,
    y: 84 - Math.cos(angulo) * radio,
  })
  return { indice, mayor, exterior: punto(56), interior: punto(mayor ? 47 : 52), numero: punto(37) }
})

// Instrumento decorativo: la aguja se carga una vez y se estabiliza al entrar.
// Landing controla visibilidad y pausa mediante los dos atributos data-*.
export default function Manometro() {
  return (
    <div className="landing-manometro" data-animar-en-vista data-en-vista="false" aria-hidden="true">
      <svg viewBox="0 0 180 190" fill="none" focusable="false">
        <path className="landing-manometro-conector" d="M81 152h18v17H81zM77 169h26v10H77zM90 179v9" />
        <path className="landing-manometro-rosca" d="M79 158h22M79 163h22M79 174h22" />
        <circle className="landing-manometro-carcasa" cx="90" cy="84" r="72" />
        <circle className="landing-manometro-bisel" cx="90" cy="84" r="67" />
        <circle className="landing-manometro-esfera" cx="90" cy="84" r="62" />
        <path className="landing-manometro-zona" d="M66.4 33.4A56 56 0 0 1 144.1 69.5" />
        <g className="landing-manometro-escala">
          {MARCAS.map(({ indice, mayor, exterior, interior, numero }) => (
            <g key={indice}>
              <path d={`M${exterior.x} ${exterior.y}L${interior.x} ${interior.y}`} strokeWidth={mayor ? 1.5 : 0.8} />
              {mayor && <text x={numero.x} y={numero.y} dominantBaseline="middle" textAnchor="middle">{indice / 2.5}</text>}
            </g>
          ))}
        </g>
        <text className="landing-manometro-unidad" x="90" y="112" textAnchor="middle">bar</text>
        <text className="landing-manometro-leyenda" x="90" y="128" textAnchor="middle">COMPRESOR</text>
        <g className="landing-manometro-aguja">
          <path d="m90 35 2.6 49L90 97l-2.6-13Z" />
          <circle cx="90" cy="84" r="6" />
        </g>
        <circle className="landing-manometro-eje" cx="90" cy="84" r="2.5" />
        <path className="landing-manometro-reflejo" d="M39 65a54 54 0 0 1 50-35" />
      </svg>
    </div>
  )
}