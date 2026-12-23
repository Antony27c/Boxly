// Ambos engranajes comparten módulo. Sus radios primitivos suman los 182 puntos
// de distancia entre ejes: 112 para la rueda y 70 para el piñón.
const MODULO = 7

function punto(radio, angulo) {
  return [radio * Math.cos(angulo), radio * Math.sin(angulo)]
    .map((valor) => valor.toFixed(2))
    .join(' ')
}

function perfil(dientes) {
  const radio = (dientes * MODULO) / 2
  const paso = (2 * Math.PI) / dientes
  const pie = radio - 1.25 * MODULO
  const punta = radio + MODULO
  const tramos = []

  for (let i = 0; i < dientes; i++) {
    const eje = i * paso
    const xy = (r, fraccion) => punto(r, eje + fraccion * paso)
    tramos.push(
      (i === 0 ? 'M' : 'L') + xy(pie, -0.43),
      'Q' + xy(pie, -0.36) + ' ' + xy(radio - MODULO / 2, -0.31),
      'Q' + xy(radio, -0.26) + ' ' + xy(punta, -0.13),
      'A' + punta + ' ' + punta + ' 0 0 1 ' + xy(punta, 0.13),
      'Q' + xy(radio, 0.26) + ' ' + xy(radio - MODULO / 2, 0.31),
      'Q' + xy(pie, 0.36) + ' ' + xy(pie, 0.43),
    )
  }
  return tramos.join(' ') + ' Z'
}

const ruedas = [
  { dientes: 32, x: 0, fase: 0, huecos: 6, contorno: perfil(32), vuelta: '64s' },
  { dientes: 20, x: 182, fase: 9, huecos: 5, contorno: perfil(20), vuelta: '40s' },
]

// En Inicio van sin engranajes: giraban detrás del texto y competían con el recorrido.
export default function FondoTaller({ engranajes = true }) {
  return (
    <div className="landing-fondo" aria-hidden="true">
      <div className="landing-chapa chapa-melon" />
      {engranajes && <svg className="landing-engranajes" viewBox="0 0 340 278" fill="none" focusable="false">
        <g transform="translate(228 100) rotate(143.13)">
          {ruedas.map(({ dientes, x, fase, huecos, contorno, vuelta }) => {
            const radio = dientes * MODULO / 2
            return (
              <g key={dientes} transform={`translate(${x} 0) rotate(${fase})`}>
                <g className="landing-rueda" style={{ '--vuelta': vuelta, animationDirection: x ? 'reverse' : 'normal' }}>
                  <path d={contorno} className="landing-rueda-metal" strokeLinejoin="round" />
                  <circle r={radio - 13} />
                  <circle r={radio - 17} strokeDasharray="1 5" />
                  {Array.from({ length: huecos }, (_, i) => (
                    <circle key={i} cx={radio * 0.55} r={radio * 0.14}
                      transform={`rotate(${i * 360 / huecos})`} className="landing-rueda-vaciado" />
                  ))}
                  <circle r={radio * 0.28} />
                  <circle r={radio * 0.19} className="landing-rueda-vaciado" />
                  <path d={`M${radio * 0.74} 0h${radio * 0.10}`} className="landing-marca-calado" />
                </g>
              </g>
            )
          })}
        </g>
      </svg>}
    </div>
  )
}
