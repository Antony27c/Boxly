// Una herramienta por rol, en el orden de las pestañas: llave del auto, llave combinada,
// calibre y celular.
const HERRAMIENTAS = [
  'M39 71.2a24 24 0 1 1 12 0V132h12v11H51v9h9v12H39ZM45 38a10 10 0 1 0 .01 0Z',
  'M127 25v23h16V25a24 24 0 0 1 2 43v70a21 21 0 1 1-20 0V68a24 24 0 0 1 2-43Zm8 122a9 9 0 1 0 .01 0Z',
  'M213 22h50v12l-26 26v38h26v12l-20 24h-6v42h-14v-42h-10V98h10V60h-10Z',
  'M297 38h36a8 8 0 0 1 8 8v108a8 8 0 0 1-8 8h-36a8 8 0 0 1-8-8V46a8 8 0 0 1 8-8Zm-1 14v88h38V52Zm14 95v5h10v-5Z',
]

/** Espuma de la tapa con las herramientas calzadas; se levanta la del rol elegido. */
export default function HerramientasRol({ activo }) {
  return (
    <svg className="caja-espuma" viewBox="0 0 380 198" aria-hidden="true" focusable="false">
      {HERRAMIENTAS.map((trazo, indice) => (
        <g key={trazo} data-activa={indice === activo}>
          <path className="caja-hueco" d={trazo} fillRule="evenodd" />
          <path className="caja-herramienta" d={trazo} fillRule="evenodd" />
        </g>
      ))}
    </svg>
  )
}
